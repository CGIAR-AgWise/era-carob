"""Build climate/docs/walkthrough.html: every chunk of the four climate scripts,
with a plain-language explanation beside the exact code (sliced from the files
by line number, so the page always shows the real code).

Run from the repo root after editing a script, and update the line ranges below
if chunks move:  python climate/docs/build_walkthrough.py
"""

from __future__ import annotations

import html
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLIMATE = HERE.parent

# (start_line, end_line, title, explanation-html, example-html or "")
CHUNKS: dict[str, list[tuple[int, int, str, str, str]]] = {
    "pyproject.toml": [
        (1, 10, "Install the toolkit (the Colab <code>%pip install</code> step)",
         "In Colab you install in a cell: <code>%pip install -q climate-toolkit</code>. Here the toolkit is listed "
         "as a dependency of the <code>climate/</code> folder, pinned to version 0.1.0 (the same version the "
         "notebooks print). Running <code>uv sync --project climate</code> once installs it, with pandas and "
         "pyarrow, into <code>climate/.venv</code>. Every <code>uv run --project climate ...</code> command then "
         "uses that environment, so there's no install cell to repeat.",
         "Colab: <code>%pip install -q climate-toolkit</code><br>Here: <code>uv sync --project climate</code> "
         "(once)"),
    ],
    "01_export_seasons.R": [
        (16, 21, "Load packages and the merged data",
         "Loads <code>dplyr</code>. If <code>merged</code> isn't already in your R session, it runs Cedric's two "
         "scripts first (<code>era_carob.R</code> then <code>era_carob_merge.R</code>) to build it.",
         ""),
        (23, 29, "Set the output folder and the season-length limits",
         "All outputs go to <code>climate/data/</code>. A planting-to-harvest gap shorter than 30 days or longer "
         "than 400 days is treated as a data error, not a real season.",
         ""),
        (35, 44, "Turn date text into real dates",
         "Accepts only full dates written <code>YYYY-MM-DD</code>. Anything partial (<code>2015</code>, "
         "<code>2015-03</code>) or missing becomes NA, because the agreed rule is exact dates only.<br><br>"
         "It also catches one possible upstream problem. <code>era_carob.R</code> line 140 strips the date type from "
         "the ERA columns. If they had been R dates, they'd now be numbers such as <code>17532</code> (days since "
         "1 Jan 1970). This turns those back into dates and counts how many it fixed.",
         "<code>\"2019-03-15\"</code> → 15 Mar 2019<br><code>\"17970\"</code> → 15 Mar 2019 (counted)<br>"
         "<code>\"2019-03\"</code> → NA<br><code>\"2019\"</code> → NA"),
        (46, 53, "Parse dates, coordinates and season length for every row",
         "Runs the date parser on planting and harvest dates, prints how many day-count dates were fixed, "
         "turns latitude/longitude into numbers, and computes season length in days (harvest − planting).",
         ""),
        (55, 64, "Give every row a status",
         "Checks each row in order and stops at the first problem. Only rows that pass every check get "
         "<code>ok</code> and move on. The others keep a reason code, so we can see exactly why they were left out.",
         "No coordinates → <code>no_valid_coords</code><br>Planting 2019-03-15, harvest 2019-04-01 (17 days) → "
         "<code>season_too_short</code><br>Planting 2019-03-15, harvest 2019-07-20 → <code>ok</code>"),
        (66, 72, "Write the date-completeness report",
         "Counts rows per status, separately for ERA and Carob, with percentages. Saved as "
         "<code>date_completeness.csv</code> and printed. This is the first thing to look at after a run: "
         "it shows how many rows the exact-dates rule keeps.",
         ""),
        (74, 92, "Collapse to unique site-seasons",
         "Keeps the <code>ok</code> rows and rounds coordinates to 4 decimals (about 11 m). Rows sharing the same "
         "location + planting date + harvest date are one season, because they need the same climate. Many rows "
         "(treatments, reps, outcomes) share one season. For each season it records the crops, whether it came "
         "from ERA or Carob, how many rows it covers, and an ID like <code>S000001</code>.",
         "12 rows of a maize trial at one site with the same dates → <b>1</b> season, "
         "<code>n_rows = 12</code>"),
        (94, 97, "Print a summary",
         "Prints how many rows have usable seasons, how many unique seasons and locations there are, and the "
         "range of planting dates. That range decides which climate sources can cover the data.",
         ""),
    ],
    "02_fetch_climate.py": [
        (32, 37, "Settings",
         "The download starts 30 days before planting, so the pre-planting window is covered. Three daily variables "
         "are fetched: rainfall, maximum temperature and minimum temperature. Requests are clipped to the earliest "
         "date each source has (1981).",
         ""),
        (40, 49, "Download one location",
         "Calls the toolkit for one point and one date range.<br><b>nasa_power</b>: one call, no login needed (what "
         "we use now).<br><b>paired</b>: two calls, CHIRPS v3 for rainfall and ERA5-Land for temperature, joined "
         "by date. Needs Earth Engine.",
         ""),
        (53, 63, "Import the toolkit, read the options, log in if needed",
         "Line 58 is the Colab <code>import climate_toolkit as ct</code> cell. <code>--source</code> picks the data "
         "source. <code>--limit 20</code> processes only the first 20 locations, for testing. For "
         "<code>paired</code> it connects to Earth Engine with your project ID, the same as the Colab "
         "<code>ee.Initialize(project=GCP_PROJECT_ID)</code> cell. The browser sign-in "
         "(<code>ee.Authenticate()</code>) is done once in the terminal with <code>earthengine authenticate</code>.",
         ""),
        (65, 72, "Work out each location's date range",
         "The toolkit can't take a different date range per site, so we group seasons by location. For each one "
         "we take the earliest planting and the latest harvest. That gives one download per location instead of "
         "one per season.",
         "One site with seasons in 2015, 2016 and 2017 → one download from 30 days before the 2015 planting to "
         "the 2017 harvest"),
        (74, 81, "Prepare the output folder and the log",
         "Daily data goes to <code>climate/data/daily/&lt;source&gt;/</code>, one file per location. Every attempt "
         "is recorded in <code>fetch_log.csv</code>: dates, ok/error, rows, seconds and the error message.",
         ""),
        (83, 92, "Loop over locations, skipping finished ones",
         "If a location's file already exists, it's skipped. So if the run stops halfway, re-running continues "
         "where it left off. If a location's whole range falls before the source starts (1981), that's logged "
         "and it moves on.",
         ""),
        (93, 101, "Download, save, log",
         "Downloads the location's data and saves it. If the download fails, it logs the error and carries on, "
         "so one bad location doesn't stop thousands of others. Prints progress as it goes.",
         "<code>[1/2] -1.2860,36.8170 2019-02-13..2020-02-10 (5.6s)</code>"),
    ],
    "03_season_indices.py": [
        (37, 42, "Definitions (the thresholds we agreed)",
         "A day with at least 1 mm is a <b>rainy day</b>, anything less is a <b>dry day</b>. Hot days are counted "
         "above 30 °C and 35 °C. Growing degree days use a base of 10 °C for all crops. If less than 90% of a "
         "window's days have data, its numbers are left blank rather than calculated from gaps.",
         ""),
        (45, 53, "Match our crop names to the toolkit's 7 crops",
         "The toolkit's hazard check only knows these 7 crops. This maps the merged data's crop names onto "
         "them. <code>common bean</code> → Beans, <code>pearl millet</code> → Millet. Any other crop gets no "
         "hazard check.",
         ""),
        (56, 61, "Longest run (for dry spells)",
         "A small helper that counts the longest run of consecutive days meeting a condition. Here that's the "
         "longest dry spell.",
         "rain: 0, 0, 5, 0, 0, 0, 2 → longest dry run = <b>3</b> days"),
        (64, 87, "Calculate the numbers for one window",
         "Given a slice of daily data, it first checks coverage. Then it calculates rainfall total, rainy days and "
         "mean Tmax/Tmin. For the <b>season</b> window it also adds mean temperature, longest dry spell, days above "
         "30 °C and 35 °C, and growing degree days. For the 30-day <b>pre-planting</b> window it keeps just the "
         "basics, prefixed <code>pre_</code>.<br><br><b>GDD</b> = the sum over days of (mean temperature − 10), "
         "counting 0 on days below 10 °C.",
         "Test season S000001 (Nairobi, 15 Mar – 20 Jul 2019): rain 146.4 mm, 36 rainy days, longest dry spell "
         "24 days, Tmax 28.3 °C, 37 days &gt; 30 °C, GDD 1500"),
        (90, 109, "Cut each season out of the location's daily data",
         "For each location, opens its daily file once. For each of its seasons, it slices out <b>planting → "
         "harvest</b> (both days included) and the <b>30 days before planting</b> (planting day not included), "
         "then runs the window calculation on both. The result is one row per season.",
         "Planting 15 Mar → pre-planting window 13 Feb – 14 Mar, season 15 Mar – 20 Jul (128 days)"),
        (112, 116, "Look up the toolkit crop",
         "Uses the mapping above to find the toolkit crop for a crop name, or nothing if the toolkit doesn't "
         "support it.",
         ""),
        (119, 136, "Hazards: set up and resume",
         "Only runs with <code>--hazards</code>. Picks the data source for the toolkit. Then it reads which season × "
         "crop pairs are already done, so a re-run continues instead of starting over. Each call takes about 17 "
         "seconds, so this matters.",
         ""),
        (138, 162, "Hazards: one toolkit call per season × crop",
         "For every supported crop in every season, it asks the toolkit's hazard check to use exactly that "
         "season's planting and harvest dates. It keeps the season statistics (dry days NDD, water-stress days "
         "NDWS, waterlogged days NDWL0, heat days NTx35/40, WRSI and so on) plus the toolkit's stress rating for "
         "each. Errors are recorded and it moves on. Each result is saved straight away.",
         "S000001 maize: NDD 92 (<i>extreme_stress</i>), NTx35 0 (<i>no_stress</i>), WRSI 14.0"),
        (164, 165, "Hazards: write the table",
         "Turns all saved hazard results into <code>season_hazards.csv</code>, one row per season × crop.",
         ""),
        (168, 179, "Run it",
         "Reads the seasons, calculates the season numbers, saves <code>season_climate.csv</code> and prints how "
         "many seasons got climate. Then it runs hazards if asked.",
         "<code>season_climate.csv: 3 of 3 seasons</code>"),
    ],
    "04_join_climate.R": [
        (12, 23, "Load the data",
         "Loads <code>merged</code> (building it if needed), the season list from step 1 and the season climate "
         "from step 3.",
         ""),
        (26, 34, "Same date parser as step 1",
         "Repeated from step 1 on purpose. The join only works if dates are read exactly the same way both times.",
         ""),
        (36, 43, "Find each row's season",
         "For every row in <code>merged</code>, it rebuilds the same location + planting + harvest key and looks up "
         "the matching season ID. Rows that didn't pass step 1 find no match and stay blank.",
         ""),
        (45, 47, "Add the climate columns",
         "Attaches the season numbers to every row by season ID. All 12 rows of that maize trial get the same "
         "climate values.",
         ""),
        (49, 55, "Add the hazard columns",
         "If hazards were run, it adds them too. They match on season <b>and</b> crop, because hazards depend on "
         "the crop. Hazard columns are prefixed <code>hz_</code> (e.g. <code>hz_NDD</code>) so they don't get "
         "mixed up with our own columns.",
         ""),
        (57, 59, "Report and save",
         "Prints how many rows got climate and saves the full table as <code>merged_climate.parquet</code>.",
         ""),
    ],
}

INTRO = {
    "pyproject.toml": ("Setup", "Install the toolkit", "same toolkit and version as the Colab notebooks"),
    "01_export_seasons.R": ("R", "Find the seasons", "merged table → list of unique seasons + completeness report"),
    "02_fetch_climate.py": ("Python", "Download climate", "season list → one daily climate file per location"),
    "03_season_indices.py": ("Python", "Summarise each season", "daily files → numbers per season (+ hazards)"),
    "04_join_climate.R": ("R", "Join back", "season numbers → merged table with climate columns"),
}


COLAB_MAP = """
<div class="map">
<h3>Colab cell → where the same thing happens here</h3>
<div class="tw"><table>
<tr><th>Colab notebook</th><th>Toolkit call</th><th>Here</th></tr>
<tr><td>Session 1 · Install</td><td><code>%pip install -q climate-toolkit</code></td><td><code>pyproject.toml</code> + <code>uv sync</code></td></tr>
<tr><td>Session 1 · Install</td><td><code>import climate_toolkit as ct</code></td><td>step 2 line 58 · step 3 line 120</td></tr>
<tr><td>Session 1 · Set up Earth Engine</td><td><code>ee.Authenticate()</code> / <code>ee.Initialize(project=...)</code></td><td><code>earthengine authenticate</code> once · step 2 lines 60–63 · step 3 lines 122–125</td></tr>
<tr><td>Session 1 · NASA POWER example</td><td><code>ct.fetch_climate_data(source="nasa_power", location_coord, variables, date_from, date_to)</code></td><td>step 2 lines 43–44 (the same call, once per location)</td></tr>
<tr><td>Session 2 · Module 1 (CHIRPS v3 + AgERA5 default pairing)</td><td><code>ct.fetch_climate_data(source="chirps_v3_daily_rnl" / "agera_5", ...)</code></td><td>step 2 lines 45–48 (<code>--source paired</code>)</td></tr>
<tr><td>Session 2 · Module 3</td><td><code>ct.evaluate_hazards(crop_name, location_coord, date_from, date_to, ...)</code></td><td>step 3 lines 146–149, adding <code>season_start</code>/<code>season_end</code> = planting/harvest</td></tr>
</table></div>
<h3>Colab functions not used, and why</h3>
<div class="tw"><table>
<tr><th>Function</th><th>Why not</th></tr>
<tr><td><code>analyze_climate_statistics</code></td><td>Its season is either detected automatically or fixed to the same calendar dates every year (<code>fixed_season="03-01:05-31"</code>). We need each trial's actual planting and harvest dates.</td></tr>
<tr><td><code>run_pipeline</code></td><td>Chains the functions above for a handful of sites over the same years. It has the same limitation and is too slow for thousands of sites.</td></tr>
<tr><td><code>compare_climate_periods</code></td><td>Compares one year with a baseline. Useful later if we add anomalies, but not part of the agreed indices.</td></tr>
<tr><td><code>compare_climate_sources</code>, <code>download_station_data</code>, <code>compare_station_to_grids</code></td><td>For choosing or checking a data source. Could be used once to justify the CHIRPS + ERA5-Land choice, but not per season.</td></tr>
</table></div>
</div>
"""


def highlight(line: str, lang: str) -> str:
    esc = html.escape(line)
    marker = "#"
    idx = esc.find(marker)
    # Treat '#' as a comment only when it is not inside a string or a format spec.
    if idx != -1 and esc[:idx].count("&quot;") % 2 == 0 and esc[:idx].count("'") % 2 == 0:
        return esc[:idx] + f'<span class="c">{esc[idx:]}</span>'
    return esc


def render() -> str:
    nav, body = [], []
    for k, (fname, chunks) in enumerate(CHUNKS.items()):
        lang, title, flow = INTRO[fname]
        anchor = f"s{k}"
        nav.append(f'<a href="#{anchor}"><span class="n">{k}</span><b>{title}</b><span class="f">{fname}</span></a>')
        lines = (CLIMATE / fname).read_text(encoding="utf-8").splitlines()
        rows = []
        for j, (a, b, ctitle, expl, example) in enumerate(chunks, 1):
            code = "\n".join(
                f'<span class="ln">{i:>3}</span>{highlight(lines[i - 1], lang)}' for i in range(a, b + 1)
            )
            ex = f'<div class="ex"><div class="exl">Example</div>{example}</div>' if example else ""
            rows.append(
                f'<div class="chunk"><div class="text"><div class="ct"><span class="cn">{k}.{j}</span>{ctitle}</div>'
                f'<p>{expl}</p>{ex}</div><div class="code"><pre><code>{code}</code></pre></div></div>'
            )
        body.append(
            f'<section id="{anchor}"><div class="sh"><span class="big">{k}</span><div><h2>{title}</h2>'
            f'<div class="meta"><code>{fname}</code> · {lang} · {flow}</div></div></div>{"".join(rows)}'
            f'{COLAB_MAP if k == 0 else ""}</section>'
        )
    return TEMPLATE.replace("__NAV__", "".join(nav)).replace("__BODY__", "".join(body))


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Climate Linkage Walkthrough</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Public+Sans:wght@400;600;700&family=JetBrains+Mono:wght@400;600&display=swap">
<style>
:root {
  --bg: #f6f8f7; --surface: #ffffff; --fg: #1d2a2a; --muted: #5d6e6c; --line: #d6dfdd;
  --accent: #2f6f9f; --code-bg: #f0f4f3; --comment: #7b8b88; --ex-bg: #eef5f0; --ex-line: #3c8a5a;
  --sans: "Public Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  --mono: "JetBrains Mono", ui-monospace, Consolas, monospace;
}
@media (prefers-color-scheme: dark) { :root {
  --bg: #131a1a; --surface: #1b2424; --fg: #e3ecea; --muted: #9aaba8; --line: #2e3b3a;
  --accent: #6aaee0; --code-bg: #162020; --comment: #74857f; --ex-bg: #1c2c22; --ex-line: #6cc48f; color-scheme: dark } }
body { margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.6 var(--sans);
  padding: 28px max(16px, env(safe-area-inset-right, 0px)) 64px max(16px, env(safe-area-inset-left, 0px)); }
.wrap { max-width: 1180px; margin: 0 auto; display: grid; gap: 36px; }
h1, h2 { margin: 0; line-height: 1.25; text-wrap: balance; }
h1 { font-size: 1.8rem; }
h2 { font-size: 1.3rem; }
p { margin: 0; }
code { font-family: var(--mono); font-size: .85em; }
header { display: grid; gap: 8px; }
header p { color: var(--muted); max-width: 75ch; }
nav { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; position: sticky; top: 0; z-index: 5;
  background: var(--bg); padding-block: 10px; }
nav a { display: grid; grid-template-columns: auto 1fr; column-gap: 8px; text-decoration: none; color: var(--fg);
  background: var(--surface); border: 1px solid var(--line); border-radius: 8px; padding: 8px 12px; min-width: 0; }
nav a:hover, nav a:focus-visible { border-color: var(--accent); outline: none; }
nav .n { grid-row: span 2; font: 600 1.1rem var(--mono); color: var(--accent); align-self: center; }
nav .f { font: .75rem var(--mono); color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 760px) { nav { grid-template-columns: repeat(2, minmax(0, 1fr)); position: static; } }
section { display: grid; gap: 14px; scroll-margin-top: 90px; }
.sh { display: flex; gap: 14px; align-items: center; border-bottom: 2px solid var(--line); padding-bottom: 10px; }
.big { font: 600 2rem var(--mono); color: var(--accent); line-height: 1; }
.meta { color: var(--muted); font-size: .88rem; }
.chunk { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: 18px; padding-block: 12px;
  border-bottom: 1px solid var(--line); }
.chunk:last-child { border-bottom: 0; }
@media (max-width: 860px) { .chunk { grid-template-columns: 1fr; } }
.text { display: grid; gap: 8px; align-content: start; min-width: 0; }
.ct { font-weight: 700; display: flex; gap: 8px; align-items: baseline; }
.cn { font: 600 .8rem var(--mono); color: var(--muted); }
.ex { background: var(--ex-bg); border-left: 3px solid var(--ex-line); padding: 8px 12px; font-size: .88rem; border-radius: 0 6px 6px 0; }
.exl { font-size: .68rem; letter-spacing: .08em; text-transform: uppercase; font-weight: 700; color: var(--ex-line); }
.code { min-width: 0; }
pre { margin: 0; background: var(--code-bg); border: 1px solid var(--line); border-radius: 6px; padding: 10px 12px;
  overflow-x: auto; font: 12.5px/1.55 var(--mono); }
pre code { font-size: inherit; }
.ln { display: inline-block; width: 2.6em; color: var(--muted); opacity: .6; user-select: none; }
.c { color: var(--comment); font-style: italic; }
footer { color: var(--muted); font-size: .82rem; }
.map { display: grid; gap: 10px; padding-top: 8px; }
.map h3 { margin: 6px 0 0; font-size: 1rem; }
.tw { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: .87rem; }
th, td { text-align: left; padding: 7px 12px 7px 0; border-bottom: 1px solid var(--line); vertical-align: top; }
th { font-size: .7rem; letter-spacing: .07em; text-transform: uppercase; color: var(--muted); }
nav { grid-template-columns: repeat(5, minmax(0, 1fr)); }
@media (max-width: 760px) { nav { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1>Climate Linkage Walkthrough</h1>
  <p>Each script in <code>climate/</code>, chunk by chunk. The left side says what the chunk does in plain terms; the right side is the exact code from the file, with line numbers. Examples use the three made-up test seasons (real 2019 NASA POWER data).</p>
</header>
<nav>__NAV__</nav>
__BODY__
<footer>Generated by <code>climate/docs/build_walkthrough.py</code> from the scripts in <code>climate/</code>. Re-run it after changing a script.</footer>
</div>
</body>
</html>
"""

if __name__ == "__main__":
    out = HERE / "walkthrough.html"
    out.write_text(render(), encoding="utf-8")
    print(f"wrote {out}")
