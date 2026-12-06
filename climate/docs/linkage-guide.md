# Linking climate data to ERA–Carob observations

Use `climate/data/climate.csv` to attach gridded rainfall and temperature summaries to the observations in `sf001-review.rds`. Each climate record gives **one value for one variable for one original observation**. Join the two files using **both `source` and `source_row`** from the same build. For a table with one row per observation, first turn the selected climate variables into columns, as in the example below.

[Run the example in Google Colab](https://colab.research.google.com/github/peetmate/era-carob/blob/b3cbe24cb14cfd8441dc4477f376f1fcdde547cc/climate/colab/join_observation_climate.ipynb), or [view the R notebook](../colab/join_observation_climate.ipynb). Start with the built-in observations, then switch to your own candidate and climate handoff.

## How a season gets its weather

1. Start with the ERA–Carob candidate built from the corrected ERA archive (`2026-11-23-issue94`) and the pinned Carob archive. An ERA observation is a retained outcome from `Data.Out`. A Carob observation is a row of its agronomy table. Each keeps its original row number within its own source. [Candidate build](../../audit/build.R) · [Archive pins](../../audit/inputs.json) · [Agronomic field dictionary](../../report/field_dictionary.csv)
2. Select observations with valid coordinates, an accepted planting day and a harvest day on or after planting. The preparation script screens ERA outcome rows with unresolved source-date holds and excludes recorded non-cassava seasons longer than 365 days. It groups observations by latitude, longitude, crop, planting date and harvest date. Each group gets one site-season ID. Local outputs include the season list (`site_seasons.csv`), the observation-to-season mapping (`row_keys.csv`) and exclusion counts by source and reason (`excluded.csv`). [Site preparation](../prepare_sites.R)
3. For each site-season, the full run selects planting dates from 1 February 1981 onward. Namita Joshi’s workflow uses CGIAR Climate Data Toolkit 0.1.0 to request daily CHIRPS v3 rainfall and ERA5-Land temperatures through Google Earth Engine. It requests the recorded planting-to-harvest interval explicitly and makes a separate rainfall request for the preceding 30 days. All observations in the same site-season share these weather estimates, including observations from different treatments. Rainfall measures precipitation at the grid cell. Irrigation status is available separately in the site-season table. [Extraction code](../run_climate.py) · [Namita’s methods and coverage report](climate_report.Rmd)
4. The handoff builder reads successful extraction results, checks the returned season dates against the request, and distributes each finite feature value to its observations using `row_keys.csv`. Missing features produce absent rows in the long table. The observation can therefore have any number of features from zero to eleven. Use the same build and extraction run for all files. Site-season numbers are assigned in group order and can change between builds. [Handoff builder](../build_handoff.py)

## Dictionary for climate.csv

| Column | Type | Meaning and use |
|---|---|---|
| `source` | Text | Source of the agronomic observation, either `era` or `carob`. First part of the observation key. |
| `source_row` | Integer | One-based row number in that source’s pinned input table. Second part of the observation key. The same number can occur in both sources. |
| `latitude` | Number | Latitude of the trial point in decimal degrees, positive north. |
| `longitude` | Number | Longitude of the trial point in decimal degrees, positive east. |
| `planting_date` | Date | Accepted planting day for this observation, written as YYYY-MM-DD. Anchors both climate windows. |
| `window_start` | Date | First day included in this feature, written as YYYY-MM-DD. |
| `window_end` | Date | Last day included in this feature, written as YYYY-MM-DD. |
| `variable` | Text | Feature name from the table below. Identifies which summary the row contains. |
| `units` | Text | Unit for this value, stored as `mm`, `days` or `degC`. |
| `value` | Number | Numeric summary for this observation, variable and window. Counts are whole days even when stored as decimals. |
| `grid_id` | Text | Cell label calculated by the builder from the point and provider’s grid spacing (0.05° for CHIRPS, 0.1° for ERA5-Land). Several sites may share a cell. |
| `provider_version` | Text | Identifies the climate product, Earth Engine source and toolkit version used for this feature. ERA5-Land is the weather product even when the observation source is Carob. |
| `site_season_id` | Text | Run-local group identifier, e.g. `ss00001`. Links to `site_seasons.csv` for crop, dates and irrigation context. |

## Dictionary for the 11 climate variables

The ten `season_` variables cover planting day through harvest day, including both dates. The preplanting window covers planting day minus 30 through planting day minus 1, inclusive. The deployed thresholds and units below correspond to the [locked toolkit version](../uv.lock) and [machine-readable window definitions](../feature_windows.csv).

| Variable | Unit | Provider | Definition |
|---|---|---|---|
| `season_precip_total` | mm | CHIRPS v3 | Sum of daily rainfall during the season. |
| `season_rainy_days` | days | CHIRPS v3 | Count of days with at least 1 mm of rain. |
| `season_dry_days_NDD` | days | CHIRPS v3 | Count of days with less than 1 mm of rain, whether consecutive or isolated. |
| `season_max_dry_spell` | days | CHIRPS v3 | Length of the longest spell of at least seven consecutive days with less than 1 mm per day. Zero if the toolkit detects no qualifying spell. |
| `season_tavg_mean` | degC | ERA5-Land | Mean across the season of each day’s midpoint temperature, calculated as (daily maximum + daily minimum) / 2. |
| `season_tmax_mean` | degC | ERA5-Land | Mean of daily maximum temperatures. |
| `season_tmin_mean` | degC | ERA5-Land | Mean of daily minimum temperatures. |
| `season_tmax_max` | degC | ERA5-Land | Highest daily maximum temperature during the season. |
| `season_heat_days_NTx35` | days | ERA5-Land | Count of days with maximum temperature at or above 35 °C. |
| `season_heat_days_NTx40` | days | ERA5-Land | Count of days with maximum temperature at or above 40 °C. These days also count toward NTx35. |
| `preplanting_precip_total_30d` | mm | CHIRPS v3 | Sum of rainfall in the 30 days before planting. The builder requires 30 returned records with nonmissing rainfall. |

## Example: attach rainfall and temperature to each observation

Run from the repository root with the local candidate and climate handoff from the same run. First validate the full handoff against the original RDS, including its input pins and ERA date-hold ledger. The checker writes per-variable coverage by source, country, crop and planting year. Supply the actual RDS path if your cache is elsewhere. [Handoff checker](../../audit/check_climate.R)

```sh
export SF001_INPUTS="${SF001_INPUTS:-downloaded_data/sf001-issue94}"
Rscript audit/check_climate.R "$SF001_INPUTS/sf001-review.rds" \
  climate/data/climate.csv climate/feature_windows.csv climate/data/coverage.csv
```

After the check succeeds, this R example adds two columns. A left join preserves all agronomic rows, including those with no weather. An observation with rainfall alone gets a rainfall value and `NA` for temperature. The uniqueness checks catch duplicate keys before reshaping can aggregate them.

```r
library(data.table)
cache <- Sys.getenv("SF001_INPUTS", "downloaded_data/sf001-issue94")
obs <- as.data.table(readRDS(file.path(cache, "sf001-review.rds")))
weather <- fread("climate/data/climate.csv")
key_cols <- c("source", "source_row")
features <- c("season_precip_total", "season_tmax_mean")
selected <- weather[variable %in% features, .(source, source_row, variable, value)]

stopifnot(!anyDuplicated(obs, by = key_cols),
          !anyDuplicated(selected, by = c(key_cols, "variable")),
          !any(features %in% names(obs)))
enriched <- copy(obs)
for (feature in features) {
  vals <- selected[variable == feature]
  enriched[, (feature) := NA_real_]
  enriched[vals, on = key_cols, (feature) := i.value]
}
stopifnot(identical(enriched[, ..key_cols], obs[, ..key_cols]))
enriched[, .(observations = .N,
             with_rain = sum(!is.na(season_precip_total)),
             with_both = sum(complete.cases(season_precip_total, season_tmax_mean))),
         by = source]
```

Count coverage for the variables your analysis needs. Namita’s December report counts 94,844 observations with **at least one** climate feature across 9,096 site-seasons. Several observations can share the same weather series. A finite total or day count also leaves open how many daily provider values were missing. Check daily coverage before interpreting a zero. The dry, wet, hot and normal labels discussed in the report are derived separately in `season_hazard.csv`. [Report](climate_report.Rmd) · [Season classification](../classify_seasons.py)
