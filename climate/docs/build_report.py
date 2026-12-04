"""Build climate/docs/climate_linkage.html: the process and the climate results
in one self-contained page (data embedded, opens from disk).

Run from the repo root after run_climate.py and build_handoff.py:
  uv run --project climate python climate/docs/build_report.py
It re-runs audit/check_climate.R so the page records the current check result.
"""

import json
import subprocess
from datetime import date
from pathlib import Path

import pandas as pd

D = Path("climate/data")
RSCRIPT = r"C:\Program Files\R\R-4.4.1\bin\Rscript.exe"
CANDIDATE = "downloaded_data/sf001-issue94/sf001-review.rds"

# 1. Re-run the SF-001 hand-off check and keep its result
chk = subprocess.run([RSCRIPT, "audit/check_climate.R", CANDIDATE, str(D / "climate.csv"),
                      "climate/feature_windows.csv", str(D / "coverage.csv")],
                     capture_output=True, text=True)
check = {"passed": chk.returncode == 0,
         "message": "\n".join(l for l in (chk.stderr or "").splitlines()
                              if "built under" not in l and not l.startswith("Warning"))[-600:]}

# 2. Funnel counts
excluded = pd.read_csv(D / "excluded.csv")
keys = pd.read_csv(D / "row_keys.csv")
ss = pd.read_csv(D / "site_seasons.csv", dtype={"planting_date": str, "harvest_date": str})
eligible = keys.groupby("source").size()
total = excluded.groupby("source")["N"].sum().add(eligible, fill_value=0)
subset = pd.read_csv(D / "subset.csv")
logs = pd.concat([pd.read_csv(f) for f in D.glob("run_log_shard*of4.csv")]) if list(D.glob("run_log_shard*of4.csv")) else pd.DataFrame()
logs = logs[logs.site_season_id.isin(subset.site_season_id)] if len(logs) else logs

# 3. Results: one record per site-season in the subset
c = pd.read_csv(D / "climate.csv")
c = c[c.site_season_id.isin(subset.site_season_id)]
wide = c.drop_duplicates(["site_season_id", "variable"]).pivot(index="site_season_id", columns="variable", values="value")
runs = pd.read_csv(D / "climate_runs.csv").set_index("site_season_id")
res = ss.set_index("site_season_id").join(wide, how="inner").join(runs[["toolkit_crop_used"]])
res["crop"] = res["crop"].fillna("(no crop recorded)")
res = res.reset_index()
fw = pd.read_csv("climate/feature_windows.csv")

data = {
    "built": date.today().isoformat(),
    "check": check,
    "funnel": {
        "total": {k: int(v) for k, v in total.items()},
        "eligible": {k: int(v) for k, v in eligible.items()},
        "excluded": excluded.to_dict(orient="records"),
        "site_seasons": int(len(ss)),
        "site_seasons_by_irrigation": ss.irrigation.value_counts().to_dict(),
        "subset": int(len(subset)),
        "subset_ok": int((logs.status == "ok").sum()) if len(logs) else int(len(res)),
        "subset_failed": logs[logs.status != "ok"].to_dict(orient="records") if len(logs) else [],
        "median_seconds": float(logs.seconds.median()) if len(logs) else None,
        "handoff_rows": int(len(c)),
        "handoff_source_rows": int(c[["source", "source_row"]].drop_duplicates().shape[0]),
        "handoff_by_source": c[["source", "source_row"]].drop_duplicates().groupby("source").size().to_dict(),
    },
    "features": fw.to_dict(orient="records"),
    "results": json.loads(res.to_json(orient="records")),
}

html = Path("climate/docs/template.html").read_text(encoding="utf-8")
html = html.replace("/*__DATA__*/null", json.dumps(data, default=str))
Path("climate/docs/climate_linkage.html").write_text(html, encoding="utf-8")
print(f"wrote climate/docs/climate_linkage.html | {len(res)} site-seasons | check passed: {check['passed']}")
