"""Fetch every site's 1991-2020 daily climate, so each trial season can be
compared with its own site's normal for the same time of year.

Why not the toolkit here: the toolkit's fetchers work one site at a time.
For 30 years they took about 400 s per site (notebook cell and the toolkit's
many-site fetcher alike, once the main run shared Earth Engine), i.e. more
than a week for 2,098 sites. This script reads the SAME Earth Engine assets
and bands the toolkit uses (climate_toolkit/fetch_data/.../config.yaml):
  rainfall  UCSB-CHC/CHIRPS/V3/DAILY_RNL  precipitation       5566 m
  Tmax      ECMWF/ERA5_LAND/DAILY_AGGR    temperature_2m_max  11132 m (K -> C)
but samples all sites in one request per month (360 months x 2 sources,
about 1.5 h). Checked against the toolkit for 20 sites: rainfall agrees to
0.005 mm, Tmax to 0.01 C on average.

Output: climate/data/baseline/YYYYMM.csv  (latitude, longitude, date,
precipitation, max_temperature), reused on rerun.

Run from the repo root:
  uv run --project climate python climate/run_baseline.py
"""

import time
from pathlib import Path

import ee
import pandas as pd

ee.Initialize(project="era-carob-climate")

SITES = Path("climate/data/site_seasons.csv")
OUT = Path("climate/data/baseline")
SOURCES = {  # toolkit name: (asset, band, scale m, output column)
    "chirps_v3_daily_rnl": ("UCSB-CHC/CHIRPS/V3/DAILY_RNL", "precipitation", 5566, "precipitation"),
    "agera_5": ("ECMWF/ERA5_LAND/DAILY_AGGR", "temperature_2m_max", 11132, "max_temperature"),
}


def sample_month(fc, asset, band, scale, start, end) -> pd.DataFrame:
    img = ee.ImageCollection(asset).filterDate(start, end).select(band).toBands()
    for attempt in range(4):
        try:
            res = img.reduceRegions(collection=fc, reducer=ee.Reducer.first(), scale=scale).getInfo()
            break
        except ee.EEException:
            if attempt == 3:
                raise
            time.sleep(10 * (attempt + 1))
    d = pd.DataFrame([f["properties"] for f in res["features"]])
    d = d.melt(id_vars=["latitude", "longitude"], var_name="band", value_name="value")
    d["date"] = pd.to_datetime(d["band"].str[:8], format="%Y%m%d")
    return d.drop(columns="band")


def main():
    locs = pd.read_csv(SITES)[["latitude", "longitude"]].drop_duplicates()
    fc = ee.FeatureCollection([
        ee.Feature(ee.Geometry.Point([r.longitude, r.latitude]),
                   {"latitude": r.latitude, "longitude": r.longitude})
        for r in locs.itertuples()])
    OUT.mkdir(parents=True, exist_ok=True)
    months = pd.date_range("1991-01-01", "2020-12-01", freq="MS")
    for k, m0 in enumerate(months, 1):
        out = OUT / f"{m0:%Y%m}.csv"
        if out.exists():
            continue
        t0 = time.time()
        start, end = m0.strftime("%Y-%m-%d"), (m0 + pd.offsets.MonthBegin(1)).strftime("%Y-%m-%d")
        parts = []
        for asset, band, scale, col in SOURCES.values():
            d = sample_month(fc, asset, band, scale, start, end).rename(columns={"value": col})
            parts.append(d.set_index(["latitude", "longitude", "date"]))
        d = pd.concat(parts, axis=1).reset_index()
        d["max_temperature"] = d["max_temperature"] - 273.15
        d.to_csv(out, index=False)
        print(f"[{k}/{len(months)}] {m0:%Y-%m}: {len(d)} rows ({time.time() - t0:.0f} s)", flush=True)


if __name__ == "__main__":
    main()
