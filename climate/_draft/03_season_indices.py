"""CLIMATE LINKAGE — STEP 3: per-season climate indices (+ optional toolkit hazards).

For each site-season in climate/data/site_seasons.csv, slices the cached daily
series (step 2) to:
  * the season window   planting_date .. harvest_date (inclusive)
  * the pre-planting    PRE_PLANTING_DAYS before planting (exclusive of planting)
and computes the core summary below.

--hazards additionally runs ct.evaluate_hazards with season_start/season_end =
planting/harvest for every (season, crop) whose crop the toolkit supports. The
toolkit re-fetches climate for each call (it cannot take our cached series), so
this is slow; it is resumable and appends to season_hazards.csv.

Outputs:
  climate/data/season_climate.csv   one row per season_id
  climate/data/season_hazards.csv   one row per (season_id, crop)   [--hazards]

Usage (from the repo root):
  uv run --project climate python climate/03_season_indices.py --source nasa_power
  uv run --project climate python climate/03_season_indices.py --source nasa_power --hazards
"""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path("climate/data")

# Index definitions — agreed defaults, change here only.
PRE_PLANTING_DAYS = 30  # must match 02_fetch_climate.py
RAIN_DAY_MM = 1.0  # a day with >= this is a rainy day; below it is dry
HOT_DAY_C = (30.0, 35.0)  # Tmax thresholds counted
GDD_BASE_C = 10.0  # generic base; crop-specific bases are a later refinement
MIN_COVERAGE = 0.9  # share of window days with data; below -> indices set NA

# Carob crop name (regex) -> toolkit crop. Toolkit supports only these seven.
HAZARD_CROPS = {
    r"^maize$": "Maize",
    r"bean": "Beans",
    r"^cassava$": "Cassava",
    r"groundnut|peanut": "Groundnuts",
    r"millet": "Millet",
    r"^rice$": "Rice",
    r"^sorghum$": "Sorghum",
}


def max_run(mask: np.ndarray) -> int:
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def window_indices(w: pd.DataFrame, n_days: int, prefix: str = "") -> dict:
    p = w["precipitation"].to_numpy(dtype=float)
    tx = w["max_temperature"].to_numpy(dtype=float)
    tn = w["min_temperature"].to_numpy(dtype=float)
    tm = (tx + tn) / 2
    coverage = np.isfinite(p).sum() / n_days if n_days else 0.0
    out = {f"{prefix}coverage": round(coverage, 3)}
    if coverage < MIN_COVERAGE:
        return out
    out |= {
        f"{prefix}rain_total_mm": round(np.nansum(p), 1),
        f"{prefix}rainy_days": int((p >= RAIN_DAY_MM).sum()),
        f"{prefix}tmax_mean": round(np.nanmean(tx), 2),
        f"{prefix}tmin_mean": round(np.nanmean(tn), 2),
    }
    if prefix:  # pre-planting: a short window, keep it to the basics
        return out
    out |= {
        "tmean_mean": round(np.nanmean(tm), 2),
        "max_dry_spell_days": max_run(p < RAIN_DAY_MM),
        **{f"days_tmax_gt{int(t)}": int((tx > t).sum()) for t in HOT_DAY_C},
        "gdd": round(np.nansum(np.clip(tm - GDD_BASE_C, 0, None)), 0),
    }
    return out


def season_climate(seasons: pd.DataFrame, source: str) -> pd.DataFrame:
    rows = []
    for (lat, lon), grp in seasons.groupby(["latitude", "longitude"]):
        path = DATA / "daily" / source / f"{lat:.4f}_{lon:.4f}.parquet"
        if not path.exists():
            continue
        daily = pd.read_parquet(path).set_index("date").sort_index()
        for s in grp.itertuples(index=False):
            season = daily.loc[s.planting_date : s.harvest_date]
            pre_start = s.planting_date - timedelta(days=PRE_PLANTING_DAYS)
            pre = daily.loc[pre_start : s.planting_date - timedelta(days=1)]
            n_season = (s.harvest_date - s.planting_date).days + 1
            rows.append({
                "season_id": s.season_id,
                "climate_source": source,
                "season_length_days": n_season,
                **window_indices(season, n_season),
                **window_indices(pre, PRE_PLANTING_DAYS, prefix="pre_"),
            })
    return pd.DataFrame(rows)


def toolkit_crop(crop: str) -> str | None:
    for pat, name in HAZARD_CROPS.items():
        if re.search(pat, crop.strip().lower()):
            return name
    return None


def season_hazards(seasons: pd.DataFrame, source: str) -> None:
    import climate_toolkit as ct

    if source == "paired":
        import ee

        ee.Initialize(project=os.environ["GCP_PROJECT_ID"])
        src = dict(source="paired", precip_source="chirps_v3_daily_rnl", temp_source="agera_5")
    else:
        src = dict(source=source)

    # Append-only JSON lines (rows differ in which stats the toolkit returns),
    # flattened to CSV at the end.
    log = DATA / "season_hazards.jsonl"
    done = set()
    if log.exists():
        prev = pd.read_json(log, lines=True)
        done = set(zip(prev.season_id, prev.crop))

    for s in seasons.itertuples(index=False):
        for crop in str(s.crops).split(";"):
            tk = toolkit_crop(crop)
            if tk is None or (s.season_id, crop) in done:
                continue
            start, end = s.planting_date.strftime("%Y-%m-%d"), s.harvest_date.strftime("%Y-%m-%d")
            row = {"season_id": s.season_id, "crop": crop, "toolkit_crop": tk, "climate_source": source}
            try:
                res = ct.evaluate_hazards(
                    crop_name=tk, location_coord=(s.latitude, s.longitude),
                    date_from=start, date_to=end, season_start=start, season_end=end, **src,
                )
                if "error" in res:
                    row["error"] = str(res["error"])[:300]
                else:
                    block = (res.get("assessments") or [res])[0]
                    stats = block.get("season_statistics") or {}
                    row |= {k: v for k, v in stats.items() if np.isscalar(v)}
                    for k, v in (block.get("hazard_evaluation") or {}).items():
                        if isinstance(v, dict) and "status" in v:
                            row[f"{k}_status"] = v["status"]
            except Exception as exc:
                row["error"] = str(exc)[:300]
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, default=str) + "\n")

    if log.exists():
        pd.read_json(log, lines=True).to_csv(DATA / "season_hazards.csv", index=False)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="nasa_power", choices=["nasa_power", "paired"])
    ap.add_argument("--hazards", action="store_true")
    args = ap.parse_args()

    seasons = pd.read_csv(DATA / "site_seasons.csv", parse_dates=["planting_date", "harvest_date"])
    clim = season_climate(seasons, args.source)
    clim.to_csv(DATA / "season_climate.csv", index=False)
    print(f"season_climate.csv: {len(clim)} of {len(seasons)} seasons")
    if args.hazards:
        season_hazards(seasons, args.source)


if __name__ == "__main__":
    main()
