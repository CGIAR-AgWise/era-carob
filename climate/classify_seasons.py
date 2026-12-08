"""Label each trial season dry / wet / hot / normal against its own site's
1991-2020 climate for the same time of year.

For each site-season, the planting-to-harvest window (same start day, same
length) is laid over every year 1991-2020 of the site's baseline
(run_baseline.py). In each year we compute what the toolkit reports for the
trial season, with the toolkit's own definitions (calculate_hazards/hazards.py):
  rain    total rainfall (mm)
  spell   longest run of days < 1 mm, counted only if >= 7 days, else 0
  heat    days with Tmax >= 35 C
The trial season's toolkit values (climate.parquet) are then ranked against those
29-30 years:
  dry  rainfall below the site's 20th percentile, or longest dry spell above
       its 80th percentile
  wet  rainfall above the 80th percentile
  hot  more days >= 35 C than in 80% of years
  normal  none of these
Writes climate/data/season_hazard.csv.

Run from the repo root (after run_baseline.py and build_handoff.py):
  uv run --project climate python climate/classify_seasons.py
"""

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("climate/data")
LOW, HIGH = 0.2, 0.8
MIN_SPELL = 7

ss = pd.read_csv(D / "site_seasons.csv", dtype={"planting_date": str, "harvest_date": str})
clim = pd.read_parquet(D / "climate.parquet", columns=["site_season_id", "variable", "value"])
trial = (clim[clim.variable.isin(["season_precip_total", "season_max_dry_spell", "season_heat_days_NTx35"])]
         .drop_duplicates(["site_season_id", "variable"])
         .pivot(index="site_season_id", columns="variable", values="value"))
base = pd.concat([pd.read_csv(f, parse_dates=["date"]) for f in sorted((D / "baseline").glob("[0-9]*.csv"))])
base = base.sort_values(["latitude", "longitude", "date"])


def dry_run_lengths(p: np.ndarray) -> np.ndarray:
    """Length of the run of dry days ending on each day (0 on wet days)."""
    out = np.zeros(len(p), dtype=int)
    run = 0
    for i, dry in enumerate(p < 1.0):
        run = run + 1 if dry else 0
        out[i] = run
    return out


rows = []
for (lat, lon), b in base.groupby(["latitude", "longitude"]):
    b = b.set_index("date")
    day0 = b.index[0]
    p = b["precipitation"].to_numpy()
    t = b["max_temperature"].to_numpy()
    csum = np.concatenate([[0], np.nancumsum(p)])
    hot = np.concatenate([[0], np.cumsum(np.nan_to_num(t) >= 35)])
    runs = dry_run_lengths(np.nan_to_num(p, nan=99))
    for s in ss[(ss.latitude == lat) & (ss.longitude == lon)].itertuples():
        if s.site_season_id not in trial.index:
            continue
        pl = date.fromisoformat(s.planting_date)
        n = int(s.season_days) + 1  # toolkit window is inclusive of both ends
        yr_rain, yr_spell, yr_heat = [], [], []
        for y in range(1991, 2021):
            try:
                start = date(y, pl.month, pl.day)
            except ValueError:  # 29 Feb
                start = date(y, 2, 28)
            i = (pd.Timestamp(start) - day0).days
            if i < 0 or i + n > len(p):
                continue
            yr_rain.append(csum[i + n] - csum[i])
            yr_heat.append(hot[i + n] - hot[i])
            m = int(np.minimum(runs[i:i + n], np.arange(1, n + 1)).max())
            yr_spell.append(m if m >= MIN_SPELL else 0)
        if len(yr_rain) < 20:
            continue
        yr_rain, yr_spell, yr_heat = map(np.array, (yr_rain, yr_spell, yr_heat))
        v = trial.loc[s.site_season_id]
        rain, spell, heat = v["season_precip_total"], v["season_max_dry_spell"], v["season_heat_days_NTx35"]
        r = {
            "site_season_id": s.site_season_id, "baseline_years": len(yr_rain),
            "rain_mm": rain, "rain_normal_median": float(np.median(yr_rain)),
            "rain_share_years_drier": float((yr_rain < rain).mean()),
            "spell_days": spell, "spell_normal_median": float(np.median(yr_spell)),
            "spell_share_years_shorter": float((yr_spell < spell).mean()),
            "heat_days": heat, "heat_normal_median": float(np.median(yr_heat)),
            "heat_share_years_fewer": float((yr_heat < heat).mean()),
        }
        r["dry"] = (float((yr_rain > rain).mean()) >= HIGH) or (r["spell_share_years_shorter"] >= HIGH)
        r["wet"] = r["rain_share_years_drier"] >= HIGH
        r["hot"] = r["heat_share_years_fewer"] >= HIGH
        labels = [k for k in ("dry", "wet", "hot") if r[k]]
        r["season_type"] = " & ".join(labels) if labels else "normal"
        rows.append(r)

out = pd.DataFrame(rows)
out.to_csv(D / "season_hazard.csv", index=False)
print(f"classified {len(out)} site-seasons")
print(out.season_type.value_counts().to_string())
