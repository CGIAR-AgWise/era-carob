# Climate linkage (ERA × Carob)

Attaches season-matched climate to the merged ERA × Carob data, using the
[CGIAR Climate Data Toolkit](https://cgiar-climate-data-hub.github.io/climate-toolkit/)
(`climate-toolkit` 0.1.0). This folder is separate from `script/` so the
existing ERA → Carob pipeline is not changed.

A *season* is the window from `planting_date` to `harvest_date` at one location.

## Run order (from the repo root)

| Step | Script | What it does | Output (`climate/data/`, git-ignored) |
|---|---|---|---|
| 1 | `01_export_seasons.R` | Unique site-seasons from `merged` (rows with full dates only) | `site_seasons.csv`, `date_completeness.csv` |
| 2 | `02_fetch_climate.py` | Daily climate per unique location, over the span it needs | `daily/<source>/*.parquet`, `fetch_log.csv` |
| 3 | `03_season_indices.py` | Season + pre-planting indices; `--hazards` adds toolkit hazards | `season_climate.csv`, `season_hazards.csv` |
| 4 | `04_join_climate.R` | Joins climate back onto `merged` | `merged_climate.parquet` |

```bash
Rscript climate/01_export_seasons.R
uv run --project climate python climate/02_fetch_climate.py --source nasa_power
uv run --project climate python climate/03_season_indices.py --source nasa_power [--hazards]
Rscript climate/04_join_climate.R
```

## Decisions

| Decision | Choice |
|---|---|
| Rows in scope | All merged rows (ERA + Carob) |
| Missing or partial dates | **Exact dates only.** Both dates must be full `YYYY-MM-DD`, with a season of 30–400 days. Other rows get NA climate. `date_completeness.csv` records why each row was excluded. |
| Climate source | Prototype: `nasa_power` (no Earth Engine). Target: `paired` = CHIRPS v3 daily rainfall + ERA5-Land temperature. |
| Indices | Core season summary, pre-planting window (30 days), toolkit hazards (7 crops only) |

## Indices (`season_climate.csv`)

Thresholds are set at the top of `03_season_indices.py`.

| Column | Definition |
|---|---|
| `coverage` | Share of season days with data. If below 0.9, the indices are left NA. |
| `rain_total_mm`, `rainy_days` | Season rainfall; days with ≥ 1 mm |
| `max_dry_spell_days` | Longest run of consecutive days with < 1 mm |
| `tmax_mean`, `tmin_mean`, `tmean_mean` | Season means (°C); `tmean` = (Tmax + Tmin) / 2 |
| `days_tmax_gt30`, `days_tmax_gt35` | Days with Tmax above 30 / 35 °C |
| `gdd` | Growing degree days, base 10 °C (generic, not crop-specific) |
| `pre_*` | Rainfall, rainy days and Tmax/Tmin means for the 30 days before planting |

Hazards (`season_hazards.csv`, joined as `hz_*`) come from `ct.evaluate_hazards`,
run with `season_start`/`season_end` set to the planting and harvest dates. The
toolkit only supports beans, cassava, groundnuts, maize, millet, rice and sorghum.

## Earth Engine setup (needed for `--source paired`)

1. Register a noncommercial Cloud project at https://code.earthengine.google.com/register
2. Run `uv run --project climate earthengine authenticate`
3. Set `GCP_PROJECT_ID=<your-project-id>` in your environment

Toolkit feedback is collected in [`toolkit_feedback.txt`](toolkit_feedback.txt).
