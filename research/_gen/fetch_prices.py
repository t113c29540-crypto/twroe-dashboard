# -*- coding: utf-8 -*-
"""抓取看板 66 檔台股收盤與成交量 -> prices.json。

序列（每筆 [日期, 收盤, 成交量(張)]，成交量為期間加總）：
  d 每日近 180 個交易日 / w 每週近 156 期 / m 每月近 72 期 /
  q 每季近 24 期 / y 每年。資料源 FinMind TaiwanStockPrice，
Trading_Volume 單位為股，換算為張（/1000）。命中率過低時不覆寫舊檔。
"""
import datetime
import json
import os
import time
import urllib.parse
import urllib.request

GEN = os.path.dirname(os.path.abspath(__file__))
CODES = {
    "5904": "寶雅", "2707": "晶華", "2912": "統一超", "8083": "瑞穎",
    "3034": "聯詠", "9910": "豐泰", "5903": "全家", "1580": "新麥",
    "1476": "儒鴻", "2330": "台積電", "5274": "信驊", "5287": "數字",
    "8446": "華研", "8416": "實威", "1232": "大統益", "6146": "耕興",
    "8109": "博大", "3045": "台灣大", "2395": "研華", "2385": "群光",
    "6803": "崑鼎", "2404": "漢唐", "3611": "鼎翰", "6263": "普萊德",
    "1477": "聚陽", "3130": "一零四", "2383": "台光電", "8210": "勤誠",
    "9917": "中保科", "6281": "全國電", "2308": "台達電", "8422": "可寧衛",
    "2207": "和泰車", "1537": "廣隆", "2059": "川湖", "8299": "群聯",
    "3213": "茂訊", "6206": "飛捷", "1773": "勝一", "5434": "崇越",
    "9941": "裕融", "9942": "茂順", "3529": "力旺", "3563": "牧德",
    "1590": "亞德客-KY", "5234": "達興材料", "2640": "大車隊", "3293": "鈊象",
    "1565": "精華", "8114": "振樺電", "5536": "聖暉", "1707": "葡萄王",
    "6202": "盛群", "1723": "中碳", "3008": "大立光", "3023": "信邦",
    "1227": "佳格", "9921": "巨大", "9914": "美利達", "1215": "卜蜂",
    "2454": "聯發科", "1216": "統一", "2474": "可成", "2049": "上銀",
    "6505": "台塑化", "2412": "中華電",
}
FINMIND = "https://api.finmindtrade.com/api/v4/data"
DAILY_N = 180


def fm(code, start, end):
    q = urllib.parse.urlencode({"dataset": "TaiwanStockPrice", "data_id": code,
                                "start_date": start, "end_date": end})
    req = urllib.request.Request(FINMIND + "?" + q,
                                 headers={"User-Agent": "twroe-dashboard"})
    token = os.environ.get("FINMIND_TOKEN", "")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("data", [])


def lots(row):
    return round((row.get("Trading_Volume") or 0) / 1000)


def agg(rows, keyfn):
    """同期取最後一筆收盤，成交量加總。"""
    out = {}
    for r in rows:
        k = keyfn(r["date"])
        if k in out:
            out[k][0] = r["date"]
            out[k][1] = r["close"]
            out[k][2] += lots(r)
        else:
            out[k] = [r["date"], r["close"], lots(r)]
    return [out[k] for k in sorted(out)]


def main():
    today = datetime.date.today()
    start = (today - datetime.timedelta(days=365 * 6)).isoformat()
    end = today.isoformat()
    stocks, latest_date = {}, ""
    for code, name in CODES.items():
        try:
            rows = [r for r in fm(code, start, end) if r.get("close")]
        except Exception as e:
            print("! ", code, repr(e)[:80])
            continue
        if len(rows) < 20:
            print("! 資料不足", code, len(rows))
            continue
        rows.sort(key=lambda r: r["date"])
        last, prev = rows[-1], rows[-2]
        latest_date = max(latest_date, last["date"])

        def wk(d):
            y, w, _ = datetime.date.fromisoformat(d).isocalendar()
            return f"{y}-W{w:02d}"

        stocks[code] = {
            "name": name, "price": last["close"], "prev": prev["close"],
            "date": last["date"],
            "chgPct": round((last["close"] / prev["close"] - 1) * 100, 2)
                      if prev["close"] else None,
            "volume": lots(last),
            "d": [[r["date"], r["close"], lots(r)] for r in rows[-DAILY_N:]],
            "w": agg(rows, wk)[-156:],
            "m": agg(rows, lambda d: d[:7])[-72:],
            "q": agg(rows, lambda d: d[:4] + "Q" + str((int(d[5:7]) - 1) // 3 + 1))[-24:],
            "y": agg(rows, lambda d: d[:4]),
        }
        time.sleep(0.2)
    print(f"命中 {len(stocks)}/{len(CODES)}，最新日期 {latest_date}")
    if len(stocks) < len(CODES) * 0.8:
        print("✗ 命中率過低，不覆寫 prices.json")
        raise SystemExit(1)
    out = {"date": latest_date, "source": "FinMind TaiwanStockPrice",
           "count": len(stocks), "volumeUnit": "張", "stocks": stocks}
    p = os.path.join(GEN, "prices.json")
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, p)
    print("✓ prices.json 已更新", latest_date)


if __name__ == "__main__":
    main()
