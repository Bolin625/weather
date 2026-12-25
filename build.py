"""抓取中央氣象署開放資料，產生靜態網頁 site/index.html"""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

API = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/"
TAIPEI = timezone(timedelta(hours=8))


def fetch(dataset, key):
    query = urllib.parse.urlencode({"Authorization": key, "format": "JSON"})
    with urllib.request.urlopen(f"{API}{dataset}?{query}", timeout=30) as res:
        return json.load(res)["records"]


def short(t):
    """'2026-12-25 18:00:00' 或 '2026-12-25T18:00:00+08:00' -> '12/25 18:00'"""
    return f"{t[5:7]}/{t[8:10]} {t[11:16]}"


def parse_36h(records):
    """F-C0032-001：各縣市今明 36 小時預報"""
    cities = {}
    for loc in records["location"]:
        elements = {e["elementName"]: e["time"] for e in loc["weatherElement"]}
        rows = []
        for i, period in enumerate(elements["Wx"]):
            value = lambda name: elements[name][i]["parameter"]["parameterName"]
            rows.append((short(period["startTime"]), value("Wx"), value("MinT"),
                         value("MaxT"), value("PoP")))
        cities[loc["locationName"]] = rows
    return cities


def parse_week(records):
    """F-D0047-091：各縣市未來一週預報（每 12 小時）"""
    cities = {}
    for loc in records["Locations"][0]["Location"]:
        data = {}
        for element in loc["WeatherElement"]:
            for t in element["Time"]:
                start = t.get("StartTime")
                if start:
                    data.setdefault(start, {}).update(t["ElementValue"][0])
        rows = [(short(s), v["Weather"], v["MinTemperature"], v["MaxTemperature"],
                 v.get("ProbabilityOfPrecipitation", "-"))
                for s, v in sorted(data.items()) if "Weather" in v]
        if not rows:
            raise ValueError("一週預報沒有資料，API 格式可能改了")
        cities[loc["LocationName"]] = rows
    return cities


def table(title, rows):
    body = "".join(
        f"<tr><td>{escape(t)}</td><td>{escape(wx)}</td>"
        f"<td>{escape(lo)}–{escape(hi)}°C</td>"
        f"<td>{escape(pop) + '%' if pop.isdigit() else '–'}</td></tr>"
        for t, wx, lo, hi, pop in rows)
    return (f"<h2>{title}</h2><table><tr><th>開始時間</th><th>天氣</th>"
            f"<th>氣溫</th><th>降雨機率</th></tr>{body}</table>")


def render(short_term, week):
    options = "".join(f"<option>{escape(c)}</option>" for c in short_term)
    sections = ""
    for i, (city, rows) in enumerate(short_term.items()):
        extra = table("一週預報", week[city]) if city in week else "<p>一週預報暫時無法取得。</p>"
        sections += (f'<section data-city="{escape(city)}"{"" if i == 0 else " hidden"}>'
                     f'{table("今明 36 小時", rows)}{extra}</section>')
    updated = datetime.now(TAIPEI).strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>台灣天氣預報</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ font-family: system-ui, sans-serif; max-width: 720px; margin: auto; padding: 16px; }}
select {{ font: inherit; padding: 8px; }}
table {{ width: 100%; border-collapse: collapse; }}
th, td {{ padding: 8px 4px; border-bottom: 1px solid #8884; text-align: left; }}
footer {{ margin-top: 24px; font-size: .8rem; opacity: .7; }}
</style>
</head>
<body>
<h1>台灣天氣預報</h1>
<label>縣市：<select id="city">{options}</select></label>
{sections}
<footer>資料來源：中央氣象署開放資料平臺｜網頁更新時間：{updated}（台北時間）</footer>
<script>
const select = document.getElementById("city");
function show() {{
  document.querySelectorAll("section").forEach(s => s.hidden = s.dataset.city !== select.value);
}}
select.addEventListener("change", show);
show();
</script>
</body>
</html>"""


def main():
    key = os.environ.get("CWA_API_KEY")
    if not key:
        sys.exit("請先設定環境變數 CWA_API_KEY")
    short_term = parse_36h(fetch("F-C0032-001", key))
    if not short_term:
        sys.exit("36 小時預報沒有資料")
    try:
        week = parse_week(fetch("F-D0047-091", key))
    except Exception as err:
        print(f"::warning::一週預報讀取失敗：{type(err).__name__}: {err}")
        week = {}
    Path("site").mkdir(exist_ok=True)
    Path("site/index.html").write_text(render(short_term, week), encoding="utf-8")
    print(f"完成：{len(short_term)} 個縣市")


if __name__ == "__main__":
    main()
