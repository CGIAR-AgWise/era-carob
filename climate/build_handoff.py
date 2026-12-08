"""Turn the toolkit's raw results into the SF-001 climate hand-off files that
audit/check_climate.R validates (see audit/RELEASE.md, "Climate handoff").

Run from the repo root after climate/run_climate.py:
  uv run --project climate python climate/build_handoff.py
The CLI also validates the handoff and writes era-carob-climate.parquet beside the
source candidate in SF001_INPUTS (default downloaded_data/sf001-issue94).

Outputs:
  climate/feature_windows.csv   one row per variable: units, provider, window rule (committed)
  climate/data/climate.parquet      one row per source row x variable (the hand-off)
  climate/data/climate_runs.csv    per site-season: crop, toolkit crop used, warnings
"""

import json
import math
import os
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

TK = "climate-toolkit 0.1.0"
CHIRPS = f"CHIRPS v3 daily (chirps_v3_daily_rnl, GEE); {TK}"
AGERA = f"ERA5-Land daily aggregates (agera_5 = ECMWF/ERA5_LAND/DAILY_AGGR, GEE); {TK}"
WB = f"Toolkit soil water balance: CHIRPS v3 rain + ERA5-Land temperature, SoilGrids/HWSD soil; {TK}"
PRE = 30

# variable, units, provider, where the value is in the toolkit output, window
FEATURES = [
    ("season_precip_total", "mm", CHIRPS, "total_precipitation_mm", "season"),
    ("season_rainy_days", "days", CHIRPS, "rainy_days", "season"),
    ("season_dry_days_NDD", "days", CHIRPS, "NDD", "season"),
    ("season_max_dry_spell", "days", CHIRPS, "dry_spell_statistics.max_dry_spell_length_days", "season"),
    ("season_tavg_mean", "degC", AGERA, "mean_temperature_c", "season"),
    ("season_tmax_mean", "degC", AGERA, "mean_tmax_c", "season"),
    ("season_tmin_mean", "degC", AGERA, "mean_tmin_c", "season"),
    ("season_tmax_max", "degC", AGERA, "max_tmax_c", "season"),
    ("season_heat_days_NTx35", "days", AGERA, "NTx35", "season"),
    ("season_heat_days_NTx40", "days", AGERA, "NTx40", "season"),
    ("preplanting_precip_total_30d", "mm", CHIRPS, None, "pre"),
]
# Not exported (decision 2026-11-29): the toolkit's stress ratings and its
# water-balance outputs (NDWS, NDWL0, WRSI). They depend on crop thresholds and
# crop parameters the toolkit only has for 7 crops, and assume rainfed fields.
WINDOWS = {"season": ("planting", 0, "harvest", 0), "pre": ("planting", -PRE, "planting", -1)}
RES = {CHIRPS: 0.05, AGERA: 0.1}  # native grid spacing in degrees; water balance uses both


def grid_id(provider, lat, lon):
    """Cell index on the provider's native grid (row/col from -90/-180)."""
    if provider == WB:
        return f"{grid_id(CHIRPS, lat, lon)}+{grid_id(AGERA, lat, lon)}"
    r = RES[provider]
    name = "chirps0.05" if provider == CHIRPS else "era5land0.1"
    if provider == AGERA:  # ERA5-Land cell centres sit on multiples of 0.1
        return f"{name}:r{round((lat + 90) / r)}c{round((lon + 180) / r)}"
    return f"{name}:r{math.floor((lat + 90) / r)}c{math.floor((lon + 180) / r)}"  # CHIRPS edges on 0.05


def dig(d, path):
    for k in path.split("."):
        d = (d or {}).get(k)
    return d


def main():
    fw = pd.DataFrame([{"variable": v, "units": u, "provider_version": p,
                        "start_anchor": WINDOWS[w][0], "start_days": WINDOWS[w][1],
                        "end_anchor": WINDOWS[w][2], "end_days": WINDOWS[w][3]} for v, u, p, _, w in FEATURES])
    fw.to_csv("climate/feature_windows.csv", index=False)

    keys = pd.read_csv("climate/data/row_keys.csv")
    values, meta = [], []
    for f in sorted(Path("climate/data/raw").glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec.get("status") != "ok":
            continue
        h = rec["hazards"]
        # The toolkit must have used exactly our planting -> harvest window.
        si = h["season_info"]
        assert si["method"] == "user_provided" and si["onset_date"] == rec["planting_date"] \
            and si["cessation_date"] == rec["harvest_date"], f"{f.name}: season window not as requested"
        p, hv = date.fromisoformat(rec["planting_date"]), date.fromisoformat(rec["harvest_date"])
        pre = pd.DataFrame(rec["pre_planting"])
        for v, u, prov, path, w in FEATURES:
            if w == "pre":
                val = pre["precipitation"].sum(min_count=PRE) if len(pre) == PRE else None
                start, end = p - timedelta(days=PRE), p - timedelta(days=1)
            else:
                val = dig(h["season_statistics"], path)
                start, end = p, hv
            if val is None or not math.isfinite(float(val)):
                continue
            values.append({"site_season_id": rec["site_season_id"], "variable": v, "units": u, "value": float(val),
                           "window_start": start.isoformat(), "window_end": end.isoformat(),
                           "grid_id": grid_id(prov, rec["latitude"], rec["longitude"]), "provider_version": prov})
        meta.append({"site_season_id": rec["site_season_id"], "crop": rec["crop"],
                     "toolkit_crop_used": h.get("crop"),
                     "warnings": "; ".join(dig(h, "water_balance_methodology.warnings") or [])})

    v = pd.DataFrame(values)
    ss = pd.read_csv("climate/data/site_seasons.csv", dtype={"planting_date": str})
    out = (v.merge(keys, on="site_season_id")
            .merge(ss[["site_season_id", "latitude", "longitude", "planting_date"]], on="site_season_id"))
    cols = ["source", "source_row", "latitude", "longitude", "planting_date", "window_start", "window_end",
            "variable", "units", "value", "grid_id", "provider_version", "site_season_id"]
    for field in ("planting_date", "window_start", "window_end"):
        out[field] = pd.to_datetime(out[field], format="%Y-%m-%d").dt.date
    # Match the legacy converter’s physical schema, including an integer observation key.
    row_keys = out["source_row"].astype("int32")
    if not row_keys.eq(out["source_row"]).all():
        raise ValueError("source_row must fit a signed 32-bit integer")
    out["source_row"] = row_keys
    out[cols].to_parquet("climate/data/climate.parquet", index=False, compression="zstd",
                         compression_level=9, row_group_size=65536)
    pd.DataFrame(meta).to_csv("climate/data/climate_runs.csv", index=False)
    print(f"site-seasons: {v.site_season_id.nunique()} | variables: {v.variable.nunique()} | "
          f"hand-off rows: {len(out)} ({out[['source', 'source_row']].drop_duplicates().shape[0]} source rows)")


if __name__ == "__main__":
    cache = Path(os.environ.get("SF001_INPUTS", "downloaded_data/sf001-issue94"))
    candidate = cache / "sf001-review.rds"
    if not candidate.is_file():
        raise SystemExit(f"Missing corrected candidate: {candidate}. Set SF001_INPUTS to its directory.")
    main()
    subprocess.run([
        "Rscript", "audit/check_climate.R", str(candidate), "climate/data/climate.parquet",
        "climate/feature_windows.csv", "climate/data/coverage.csv", str(cache / "era-carob-climate.parquet"),
    ], check=True)
