"""CLIMATE LINKAGE — STEP 2: fetch daily climate per unique location.

The toolkit's multi-site fetch applies ONE date range to every site, so we
fetch per location over the span that location needs (earliest planting minus
the pre-planting window → latest harvest) and slice per season in step 3.

Sources (--source):
  nasa_power  No Earth Engine needed. Prototype default while GEE is set up.
  paired      CHIRPS v3 daily precipitation + ERA5-Land temperature (the
              toolkit's "agera_5", which is ERA5-Land DAILY_AGGR, not AgERA5).
              Needs GCP_PROJECT_ID and `earthengine authenticate`.

Resumable: a location already in the cache is skipped. Failures are logged to
climate/data/fetch_log.csv and the run continues.

Usage (from the repo root):
  uv run --project climate python climate/02_fetch_climate.py --source nasa_power
  uv run --project climate python climate/02_fetch_climate.py --source paired --limit 20
"""

from __future__ import annotations

import argparse
import csv
import os
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

DATA = Path("climate/data")
PRE_PLANTING_DAYS = 30  # must match 03_season_indices.py
VARIABLES = ["precipitation", "max_temperature", "min_temperature"]

# Earliest date each source covers; requests are clipped to it.
SOURCE_START = {"nasa_power": date(1981, 1, 1), "paired": date(1981, 1, 1)}


def fetch_location(ct, source: str, lat: float, lon: float, start: date, end: date) -> pd.DataFrame:
    kw = dict(location_coord=(lat, lon), date_from=start, date_to=end, verbose=False,
              cache_dir=str(DATA / "toolkit_cache"))
    if source == "nasa_power":
        return ct.fetch_climate_data(source="nasa_power", variables=VARIABLES, **kw)
    if source == "paired":
        rain = ct.fetch_climate_data(source="chirps_v3_daily_rnl", variables=["precipitation"], **kw)
        temp = ct.fetch_climate_data(source="agera_5", variables=VARIABLES[1:], **kw)
        return rain.merge(temp, on="date", how="outer")
    raise ValueError(f"Unknown source {source!r}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="nasa_power", choices=["nasa_power", "paired"])
    ap.add_argument("--limit", type=int, default=None, help="only the first N locations (testing)")
    args = ap.parse_args()

    import climate_toolkit as ct

    if args.source == "paired":
        import ee

        ee.Initialize(project=os.environ["GCP_PROJECT_ID"])

    seasons = pd.read_csv(DATA / "site_seasons.csv", parse_dates=["planting_date", "harvest_date"])
    locs = (
        seasons.groupby(["latitude", "longitude"])
        .agg(first_planting=("planting_date", "min"), last_harvest=("harvest_date", "max"))
        .reset_index()
    )
    if args.limit:
        locs = locs.head(args.limit)

    out_dir = DATA / "daily" / args.source
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = DATA / "fetch_log.csv"
    new_log = not log_path.exists()
    with open(log_path, "a", newline="") as fh:
        log = csv.writer(fh)
        if new_log:
            log.writerow(["source", "latitude", "longitude", "date_from", "date_to", "status", "rows", "seconds", "message"])

        for i, r in enumerate(locs.itertuples(index=False), 1):
            path = out_dir / f"{r.latitude:.4f}_{r.longitude:.4f}.parquet"
            if path.exists():
                continue
            start = max((r.first_planting - timedelta(days=PRE_PLANTING_DAYS)).date(), SOURCE_START[args.source])
            end = r.last_harvest.date()
            t0 = time.time()
            if end < start:
                log.writerow([args.source, r.latitude, r.longitude, start, end, "before_source_coverage", 0, 0, ""])
                continue
            try:
                df = fetch_location(ct, args.source, r.latitude, r.longitude, start, end)
                df["date"] = pd.to_datetime(df["date"])
                df.to_parquet(path, index=False)
                log.writerow([args.source, r.latitude, r.longitude, start, end, "ok", len(df), round(time.time() - t0, 1), ""])
            except Exception as exc:  # keep going; failures are reviewed from the log
                log.writerow([args.source, r.latitude, r.longitude, start, end, "error", 0, round(time.time() - t0, 1), str(exc)[:300]])
            fh.flush()
            print(f"[{i}/{len(locs)}] {r.latitude:.4f},{r.longitude:.4f} {start}..{end} ({time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
