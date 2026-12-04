"""Run the CGIAR Climate Data Toolkit on ERA x Carob site-seasons.

The toolkit calls are the Session 2 Colab notebook cells, unchanged except for
their inputs:
  - setup (cells 4 and 6): imports and Earth Engine sign-in, project era-carob-climate
  - Module 3 (cell 26): ct.evaluate_hazards(...) with crop, site and dates from our
    data. We also pass season_start/season_end (documented parameters) so the
    season is exactly planting -> harvest instead of being auto-detected.
    Only raw values are kept (decision 2026-11-29): no stress ratings and no
    water-balance outputs, because the toolkit only has thresholds for 7 crops.
  - Module 1 (cell 13): ct.fetch_climate_data(...) for the 30 days before planting.

Raw results are saved per site-season in climate/data/raw/ and reused on rerun.

Run from the repo root:
  uv run --project climate python climate/run_climate.py --sample 10   # test
  uv run --project climate python climate/run_climate.py               # all
"""

import argparse
import json
import time
import traceback
from datetime import date, timedelta
from pathlib import Path

# --- Session 2, cell 4: import libraries --------------------------------------
import climate_toolkit as ct
import os
import ee
import pandas as pd

# --- Session 2, cell 6: Earth Engine ------------------------------------------
GCP_PROJECT_ID = "era-carob-climate"
ee.Authenticate()
os.environ["GCP_PROJECT_ID"] = GCP_PROJECT_ID
ee.Initialize(project=GCP_PROJECT_ID)
print(f"Earth Engine connected using project: {GCP_PROJECT_ID}")

# --- our inputs -----------------------------------------------------------------
PRECIP_SOURCE = "chirps_v3_daily_rnl"  # starts 1981
TEMP_SOURCE = "agera_5"
PRE_PLANTING_DAYS = 30
SITES = Path("climate/data/site_seasons.csv")
RAW = Path("climate/data/raw")


def pick_sample(ss: pd.DataFrame, n: int) -> pd.DataFrame:
    """A small, varied test set: one site-season per toolkit crop, ERA rows, and one wheat."""
    ss = ss[ss["planting_date"] >= "1981-02-01"]  # CHIRPS coverage incl. pre-planting window
    picks = [g.sample(1, random_state=1) for _, g in ss.dropna(subset=["toolkit_crop"]).groupby("toolkit_crop")]
    era = ss[ss["sources"].str.contains("era")].dropna(subset=["toolkit_crop"])
    picks.append(era.sample(min(2, len(era)), random_state=2))
    picks.append(ss[ss["crop"] == "wheat"].sample(1, random_state=3))
    out = pd.concat(picks).drop_duplicates("site_season_id")
    return out.head(n)


def pick_subset(ss: pd.DataFrame, n: int) -> pd.DataFrame:
    """A spread-out subset of about n site-seasons: sampled across crop x source
    groups in proportion to the square root of their size, so small groups appear
    and large ones (wheat, Carob) don't dominate. Deterministic (fixed seed)."""
    ss = ss[ss["planting_date"] >= "1981-02-01"].copy()
    ss["src"] = ss["sources"].str.contains("era").map({True: "era", False: "carob"})
    ss["crop_group"] = ss["crop"].fillna("(no crop recorded)")
    groups = ss.groupby(["crop_group", "src"])
    weight = groups.size() ** 0.5
    quota = (weight / weight.sum() * n).round().clip(lower=1).astype(int)
    parts = [g.sample(min(len(g), quota[k]), random_state=7) for k, g in groups]
    return pd.concat(parts).sort_values("site_season_id")


def run_one(r) -> dict:
    site = (float(r.latitude), float(r.longitude))
    # We keep only raw climate values (rain, temperature, dry/heat day counts),
    # which do not depend on the crop. The toolkit still requires one of its 7
    # crops, so crops it doesn't know are run as "Maize"; the crop-dependent
    # outputs (stress ratings, water balance) are dropped in build_handoff.py.
    crop = r.toolkit_crop if isinstance(r.toolkit_crop, str) else "Maize"
    planting = date.fromisoformat(r.planting_date)

    # --- Session 2, cell 26 (Module 3), inputs changed -------------------------
    hazards = ct.evaluate_hazards(
        crop_name=crop,
        location_coord=site,
        date_from=r.planting_date, date_to=r.harvest_date,
        season_start=r.planting_date, season_end=r.harvest_date,
        source="paired", precip_source=PRECIP_SOURCE, temp_source=TEMP_SOURCE,
        ee_project_id=GCP_PROJECT_ID,
    )

    # --- Session 2, cell 13 (Module 1), inputs changed -------------------------
    pre = ct.fetch_climate_data(
        location_coord=site,
        date_from=planting - timedelta(days=PRE_PLANTING_DAYS),
        date_to=planting - timedelta(days=1),
        variables=["precipitation"],
        source=PRECIP_SOURCE,
    )
    return {"toolkit_crop_used": crop, "hazards": hazards, "pre_planting": pre.to_dict(orient="records")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=0, help="run a small test set of N site-seasons")
    ap.add_argument("--subset", type=int, default=0, help="run a spread-out subset of about N site-seasons")
    ap.add_argument("--shard", default="1/1", help="i/n: run every n-th site-season starting at i (parallel runs)")
    args = ap.parse_args()

    ss = pd.read_csv(SITES, dtype={"planting_date": str, "harvest_date": str})
    if args.sample:
        todo = pick_sample(ss, args.sample)
    elif args.subset:
        todo = pick_subset(ss, args.subset)
        todo[["site_season_id"]].to_csv(RAW.parent / "subset.csv", index=False)
    else:
        todo = ss[ss["planting_date"] >= "1981-02-01"]  # CHIRPS starts 1981 (incl. 30-day pre-planting window)
    shard, n = (int(x) for x in args.shard.split("/"))
    todo = todo.iloc[shard - 1::n]
    RAW.mkdir(parents=True, exist_ok=True)
    log = []
    for i, r in enumerate(todo.itertuples(), 1):
        out = RAW / f"{r.site_season_id}.json"
        if out.exists() and json.loads(out.read_text(encoding="utf-8")).get("status") == "ok":
            continue  # done; failed runs (e.g. dropped connection) are retried
        t0 = time.time()
        rec = {"site_season_id": r.site_season_id, "crop": r.crop, "toolkit_crop": r.toolkit_crop,
               "latitude": r.latitude, "longitude": r.longitude,
               "planting_date": r.planting_date, "harvest_date": r.harvest_date}
        try:
            rec.update(run_one(r))
            rec["status"] = "error" if "error" in rec["hazards"] else "ok"
        except Exception as e:  # keep going; record what failed
            rec.update(status="exception", error=repr(e), traceback=traceback.format_exc())
        rec["seconds"] = round(time.time() - t0, 1)
        out.write_text(json.dumps(rec, default=str, indent=1), encoding="utf-8")
        log.append({k: rec.get(k) for k in ("site_season_id", "crop", "planting_date", "status", "seconds", "error")})
        print(f"[{i}/{len(todo)}] {r.site_season_id} {r.crop} {r.planting_date}: {rec['status']} ({rec['seconds']} s)", flush=True)
        # one log line per site-season, written as we go (safe with parallel shards)
        line = pd.DataFrame([log[-1]])
        logf = RAW.parent / f"run_log_shard{shard}of{n}.csv"
        line.to_csv(logf, mode="a", index=False, header=not logf.exists())


if __name__ == "__main__":
    main()
