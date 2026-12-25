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


def icon(wx):
    for word, symbol in (("雷", "⛈️"), ("雪", "❄️"), ("雨", "🌧️"), ("霧", "🌫️")):
        if word in wx:
            return symbol
    if "晴" in wx:
        return "🌤️" if "雲" in wx else "☀️"
    return "⛅" if wx.startswith("多雲") else "☁️"


def label(t):
    """'12/25 18:00' -> '12/25 晚上'"""
    name = {"00": "凌晨", "06": "白天", "12": "下午", "18": "晚上"}.get(t[6:8], t[6:])
    return f"{t[:5]} {name}"


def rain(pop):
    return f"💧 {pop}%" if pop.isdigit() else "💧 –"


def cards(rows):
    out = ""
    for i, (t, wx, lo, hi, pop) in enumerate(rows):
        out += (f'<div class="card{" now" if i == 0 else ""}"><div class="when">{escape(label(t))}</div>'
                f'<div class="icon">{icon(wx)}</div>'
                f'<div class="temp">{escape(lo)}–{escape(hi)}°</div>'
                f'<div>{escape(wx)}</div><div class="rain">{rain(pop)}</div></div>')
    return f'<div class="cards">{out}</div>'


def week_list(rows):
    out = "".join(
        f'<li><span>{escape(label(t))}</span><span>{icon(wx)}</span><span>{escape(wx)}</span>'
        f'<span class="rain">{rain(pop)}</span><b>{escape(lo)}–{escape(hi)}°</b></li>'
        for t, wx, lo, hi, pop in rows)
    return f'<h2>一週預報</h2><ul>{out}</ul>'


def render(short_term, week):
    options = "".join(f"<option>{escape(c)}</option>" for c in short_term)
    sections = ""
    for i, (city, rows) in enumerate(short_term.items()):
        extra = week_list(week[city]) if city in week else "<p>一週預報暫時無法取得。</p>"
        sections += (f'<section data-city="{escape(city)}"{"" if i == 0 else " hidden"}>'
                     f'<h2>今明 36 小時</h2>{cards(rows)}{extra}</section>')
    updated = datetime.now(TAIPEI).strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>台灣天氣預報</title>
<style>
:root {{ color-scheme: light dark; --bg: #eef5fc; --card: #fff; --text: #182838; --rain: #1769c2; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg: #0f1722; --card: #1b2838; --text: #e8f0f8; --rain: #7cbcff; }} }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--text); font-family: system-ui, "Noto Sans TC", sans-serif; }}
header {{ background: linear-gradient(135deg, #1565c0, #42a5f5); color: #fff; padding: 32px 16px; text-align: center; }}
h1 {{ margin: 0 0 16px; }}
select {{ font: inherit; padding: 10px 20px; border-radius: 99px; border: 0; background: #fff; color: #182838; }}
main {{ max-width: 760px; margin: auto; padding: 8px 16px; }}
h2 {{ font-size: 1.1rem; margin-top: 24px; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }}
.card, ul {{ background: var(--card); border-radius: 18px; box-shadow: 0 4px 16px #0001; }}
.card {{ padding: 18px; text-align: center; }}
.now {{ outline: 2px solid #42a5f5; }}
.icon {{ font-size: 3.2rem; margin: 8px 0; }}
.temp {{ font-size: 1.6rem; font-weight: 700; }}
.rain {{ color: var(--rain); }}
ul {{ list-style: none; padding: 4px 16px; margin: 0; }}
li {{ display: grid; grid-template-columns: 6.5em 2em 1fr 4.5em 4.5em; gap: 8px; align-items: center; padding: 12px 0; }}
li + li {{ border-top: 1px solid #8883; }}
li b {{ text-align: right; }}
@media (max-width: 480px) {{ .now {{ grid-column: 1 / -1; }} li {{ font-size: .85rem; gap: 4px; }} }}
footer {{ text-align: center; font-size: .8rem; opacity: .7; padding: 24px 16px; }}
</style>
</head>
<body>
<header>
<h1>🌦️ 台灣天氣預報</h1>
<select id="city" aria-label="選擇縣市">{options}</select>
</header>
<main>{sections}</main>
<footer>資料來源：中央氣象署開放資料平臺<br>網頁更新時間：{updated}（台北時間）</footer>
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
