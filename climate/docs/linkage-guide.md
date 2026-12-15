# The ERA–Carob dataset with seasonal weather

[Repository overview](https://github.com/CGIAR-Sustainable-Farming/era-carob) · [Agronomic schema and field dictionary](../../docs/SF-003.md) · [Producer workflow](../README.md)

## Find the latest ERA–Carob dataset

Start with the [public ERA–Carob dataset on Hugging Face](https://huggingface.co/datasets/CGIAR-SFP/era-carob). Download **era-carob-climate.parquet** for 357,270 agronomic observations with seasonal weather already attached where available. No account or manual join is required. The examples use the **11 December 2026** snapshot. The dataset card lists current files, source licences and citations.

| File | Download | Choose it for |
|---|---:|---|
| [era-carob-climate.parquet](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/era-carob-climate.parquet) | 9.72 MB | Outcomes, management and eleven linked weather variables |
| [era-carob-daily.parquet](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/era-carob-daily.parquet) | 7.21 MB | Daily weather in trial and preplanting windows at 2,097 coordinates |
| [era-carob-history.parquet](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/era-carob-history.parquet) | 842.73 MB | Daily history at 7,501 coordinates for site-specific baselines |
| [climate.parquet](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/climate.parquet) | 1.76 MB | Reproduce the linkage and inspect feature windows, grids and providers |

All four downloads are pinned to the same revision. [SHA-256 manifest](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/SHA256SUMS).

## Download the dataset from R

From the repository root, run the following in R. The helper caches each file and checks its SHA-256 before returning the path.

```r
# Install once
install.packages(c("arrow", "digest", "dplyr"), repos = "https://cloud.r-project.org")

# From the repository checkout
source("script/download_dataset.R")
dataset_path <- download_era_carob()
observations <- arrow::read_parquet(dataset_path)
```

Each row contains the original agronomic fields and eleven weather columns. Missing weather is `NA`; zero rainfall is a recorded estimate. Preview the first rows with selected fields:

```r
head(observations[c("source", "source_row", "crop", "yield", "season_precip_total", "season_tmax_mean")])
```

[Explore the combined dataset in R Colab](https://colab.research.google.com/github/CGIAR-Sustainable-Farming/era-carob/blob/main/climate/colab/join_observation_climate.ipynb) · [See how the project extracts weather in Python Colab](https://colab.research.google.com/github/CGIAR-Sustainable-Farming/era-carob/blob/main/climate/colab/extract_site_season.ipynb)

## Look up daily rain and temperature

Open `era-carob-daily.parquet` from the same Hugging Face snapshot. Each row identifies a site by latitude and longitude and a calendar day. Rainfall (`rain_mm`) is in mm/day. Minimum and maximum air temperature (`tmin_c`, `tmax_c`) are in °C. Null values indicate missing estimates. A zero is a returned rainfall estimate of zero. The Parquet footer records the matching observation file SHA-256 and both provider IDs.

```r
obs <- observations[observations$source == "era" & observations$source_row == 6964L, ]
stopifnot(nrow(obs) == 1L)
days <- arrow::open_dataset(download_era_carob(filename = "era-carob-daily.parquet"))
weather <- days |>
  dplyr::filter(latitude == !!obs$latitude, longitude == !!obs$longitude,
                date >= !!(as.Date(obs$planting_date) - 30),
                date <= !!as.Date(obs$harvest_date)) |>
  dplyr::collect() |>
  dplyr::arrange(date)
head(weather)
```

**Time coverage.** The producer requests the union of the 30-day preplanting and planting-to-harvest windows at each distinct coordinate pair among observations with at least one linked seasonal feature. A gap between trials can therefore have no rows. An observation without linked seasonal weather has no observation lookup in this companion. These are trial-period provider estimates. The 1991–2020 baseline used to classify seasons is a different product. The daily builder samples each provider’s native grid at the trial coordinates. To audit agreement with a previous seasonal extraction, compare sums, extremes and daily completeness over the identical dates. [Daily build instructions](../README.md#daily-weather)

## Calculate a site climate baseline

Use `era-carob-history.parquet` for historical comparisons. Join by the exact latitude and longitude in the matching observation Parquet. Sites sharing coordinates share a weather history. The trial-window companion remains available for smaller downloads. The historical file uses the same fields and units, with 32-bit weather values and 64-bit coordinates. It includes days between trials and coordinates without linked trial weather.

Coverage begins on 2 January 1950 for daily minimum and maximum temperature and 1 January 1981 for rainfall. This snapshot ends on 31 December 2025. Provider masks can leave values missing over water or outside the CHIRPS footprint. A calculation needs complete daily coverage for the variable and window being compared. [CHIRPS v3 daily rainfall](https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHC_CHIRPS_V3_DAILY_RNL) · [ERA5-Land daily temperature](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_DAILY_AGGR)

This optional step downloads the 843 MB history once. For the May–August trial above, the example computes a 1991–2020 rainfall reference using the same calendar window each year. Check the number of complete seasons before calculating an anomaly. For a window that crosses New Year, carry the end date into the following year and declare how leap days are handled.

```r
history_path <- download_era_carob(filename = "era-carob-history.parquet")
# Use the stored field types. Some R Arrow versions interpret the custom
# rainfall provenance metadata as R attributes during column selection.
fields <- arrow::ParquetFileReader$create(history_path)$GetSchema()$fields
history <- arrow::open_dataset(history_path, schema = arrow::schema(fields))
site_days <- history |>
  dplyr::filter(latitude == !!obs$latitude, longitude == !!obs$longitude,
                date >= as.Date("1991-01-01"), date <= as.Date("2020-12-31")) |>
  dplyr::select(date, rain_mm) |>
  dplyr::collect()
years <- 1991:2020
season_mm <- vapply(years, function(y) {
  window <- seq(as.Date(sprintf("%d-05-11", y)),
                as.Date(sprintf("%d-08-31", y)), by = "day")
  sum(site_days$rain_mm[match(window, site_days$date)])
}, numeric(1))
complete_seasons <- sum(is.finite(season_mm))
if (complete_seasons == length(years)) {
  reference_mm <- mean(season_mm)
  anomaly_mm <- obs$season_precip_total - reference_mm
  print(c(complete_seasons = complete_seasons, reference_mm = reference_mm, anomaly_mm = anomaly_mm))
}
```

For ERA source row 6964, all 30 reference seasons are complete. The 11 May–31 August reference averages **721.63 mm** at 7.783° N, 8.601° E. The linked 2003 trial value is **751.11 mm**, or **29.48 mm above** that reference.

## From a published trial to a climate exposure

The question this linkage answers is “What weather did the grid estimate at this location while this crop was growing?” The trial supplies the location and crop calendar. The CGIAR Climate Data Toolkit supplies a common way to query weather products and summarise them over that calendar. ERA here means **Evidence for Resilient Agriculture**, the source of agronomic observations. **ERA5-Land** is a separate ECMWF weather product used for trials from both ERA and Carob.

For example, two ERA maize observations in Nigeria (source rows 6964 and 6966 in the corrected archive) share a location at 7.783° N, 8.601° E and dates from 11 May through 31 August 2003. The extractor requests one 113-day season and rainfall for the preceding 11 April through 10 May. The resulting values go back to both observations. Counting those two rows as two independent weather histories would double-count this exposure.

### Where the ERA planting day comes from

The transformation reads the management event attached to each ERA outcome in `Data.Out`. Where `PD.Plant.Variable` identifies planting, it takes the recorded start (`PD.Plant.Start`). Transplanting has a separate field. The merge preserves the pre-screen planting text as `planting_date_raw`. For these data, “raw” means the value in the **corrected archive**, after its source dates were decoded. The original tokens and correction statuses are in the archive’s date audit. [Field mapping](../../script/era_field_sources.csv) · [Date provenance](../../docs/SF-003.md#date-origin-precision-and-source-holds)

To populate `planting_date`, the text must round-trip as a valid YYYY-MM-DD and its year must match the single season year encoded in the outcome’s `Time` field. A numeric cycle suffix such as `2003.2` supplies the year 2003. It does not supply a planting day. Year 9999, a month alone, and conflicting years fail the screen. A written start of a planting range may still have less agronomic precision than its day-formatted value suggests. Cross-year seasons are possible when harvest follows planting in the next year. A season indexed by harvest year can lose a valid planting day under the year-match rule, so ambiguous season conventions require source review. Carob dates come from its own records. The ERA-specific year check applies to ERA. [Screen implementation](../../script/pinned.R) · [Merge](../../script/era_carob_merge.R)

Of 110,277 retained ERA rows, 70,161 have raw planting text and 40,655 pass the planting-day screen. Of those accepted rows, 1,237 lack coordinates. Eligibility also requires a usable harvest date and the source-hold check. The archive retains 900 unresolved **field findings** across several tables. Eight outcome rows have an accepted planting date but a held harvest date. The validator rejects climate features for held ERA outcomes using the original candidate and its complete hold ledger. [Date counts](../../report/audit/date_snapshot.json) · [Hold policy](../../docs/SF-003.md#date-origin-precision-and-source-holds)

### What the toolkit does

Namita Joshi’s integration calls `evaluate_hazards` with an explicit site, planting and harvest day, and a paired source. Earth Engine serves the CHIRPS v3 RNL daily rainfall and ERA5-Land daily temperature grids. The toolkit summarises the requested days. A second call, `fetch_climate_data`, retrieves daily preplanting rainfall. The handoff keeps physical quantities such as millimetres of rain and days above temperature thresholds. It omits the toolkit’s crop-specific stress ratings and water-balance estimates. For crops outside its seven parameterised classes the runner uses “Maize” to access the generic weather statistics. The agronomic observation keeps its own crop identity. [Toolkit documentation](https://cgiar-climate-data-hub.github.io/climate-toolkit/) · [Namita’s extraction workflow](../run_climate.py) · [Handoff feature selection](../build_handoff.py)

## How a season gets its weather

1. Start with the ERA–Carob candidate built from the corrected ERA archive (`2026-11-23-issue94`) and the pinned Carob archive. An ERA observation is a retained outcome from `Data.Out`. A Carob observation is a row of its agronomy table. Each keeps its original row number within its own source. [Candidate build](../../audit/build.R) · [Archive pins](../../audit/inputs.json) · [Agronomic field dictionary](../../report/field_dictionary.csv)
2. Select observations with valid coordinates, an accepted planting day and a harvest day on or after planting. The preparation script screens ERA outcome rows with unresolved source-date holds and excludes recorded non-cassava seasons longer than 365 days. It groups observations by latitude, longitude, crop, planting date and harvest date. Each group gets one site-season ID. Local outputs include the season list (`site_seasons.csv`), the observation-to-season mapping (`row_keys.csv`) and exclusion counts by source and reason (`excluded.csv`). [Site preparation](../prepare_sites.R)
3. For each site-season, the full run selects planting dates from 1 February 1981 onward. Namita Joshi’s workflow uses CGIAR Climate Data Toolkit 0.1.0 to request daily CHIRPS v3 rainfall and ERA5-Land temperatures through Google Earth Engine. It requests the recorded planting-to-harvest interval explicitly and makes a separate rainfall request for the preceding 30 days. All observations in the same site-season share these weather estimates, including observations from different treatments. Rainfall measures precipitation at the grid cell. Irrigation status is available separately in the site-season table. [Extraction code](../run_climate.py) · [Namita’s methods and coverage report](climate_report.Rmd)
4. The handoff builder reads successful extraction results, checks the returned season dates against the request, and distributes each finite feature value to its observations using `row_keys.csv`. Missing features produce absent rows in the long table. The observation can therefore have any number of features from zero to eleven. Use the same build and extraction run for all files. Site-season numbers are assigned in group order and can change between builds. [Handoff builder](../build_handoff.py)

The project then matches each estimate back to its original observation using both source and source row. Each feature becomes a numeric column. A row without a match stays in the dataset with missing weather.

## Strengths, biases and appropriate uses

| Evidence | What it supports | Where interpretation can fail |
|---|---|---|
| **Seasonal rainfall** | CHIRPS v3 combines satellite estimates and rain gauges on a common 0.05° grid. It gives a consistent seasonal exposure across trials with uneven access to rain gauges. | Local storms and variation within a grid cell can produce different rainfall at the plot. Gauge coverage varies. The RNL product uses ERA5 to distribute five-day rainfall totals across individual days. Rain-day counts and dry-spell boundaries depend on that estimated sequence. Check daily timing against local gauges where a conclusion depends on a particular dry spell. [CHIRPS producer documentation](https://www.chc.ucsb.edu/data/chirps3) |
| **Temperature and heat** | ERA5-Land gives comparable daily near-surface air-temperature estimates across sites. Mean daily maxima describe sustained exposure, while NTx35 counts threshold days. | A roughly 0.1° sampled grid can miss elevation, shade and canopy differences within a trial. A small error near 35 °C can change the heat-day count even when the seasonal mean is close. Check site elevation and local station data for heat-sensitive analyses. [ECMWF documentation](https://confluence.ecmwf.int/spaces/CKB/pages/140385202/ERA5-Land+data+documentation) · [Copernicus daily statistics](https://cds.climate.copernicus.eu/datasets/derived-era5-land-daily-statistics) |
| **Coverage and selection** | Explicit dates, source keys and season windows let users audit which observations received a feature. Namita’s report counts at least one feature for 10,978 of 110,277 ERA rows (10.0%) and 83,866 of 246,993 Carob rows (34.0%). | Studies reporting precise dates and coordinates are preferentially represented. Date rules, pre-1981 coverage and different reporting practices can shift the mix of countries, crops and study years. Compare retained, linked and complete-feature counts by source, country, crop and year before generalising. [Coverage report](climate_report.Rmd) · [Coverage checker](../../audit/check_climate.R) |
| **Agronomic meaning** | A shared calendar gives a common seasonal exposure for treatments grown together. It supports descriptive comparisons across seasons. | Rainfall alone cannot establish plant water stress. Irrigation, soils, cultivar and growth stage affect response. Season totals can conceal drought at flowering. Observations sharing a grid or site-season have correlated exposure. For yield analyses identify treatment arms and experimental units, allow for clustering and check management differences. [Yield comparison method](../hazard_yield.R) |

**Weather completeness and hazard labels.** A finite season summary can be calculated from an incomplete daily series. Verify the expected dates, one daily record per date, and nonmissing precipitation and temperatures before interpreting totals, zero counts or extremes. The separate hazard classifier compares the trial with a site-specific 1991–2020 baseline using the same start and duration. Its current implementation can count missing baseline rainfall as zero and missing temperature as a day below the heat threshold. Missing trial metrics can leave all hazard flags false and yield “normal”. Cross-year windows also have fewer usable reference years near the end of the baseline. Treat labels with incomplete trial or baseline weather as unknown and check the underlying daily series before using the yield contrasts. [Baseline extraction](../run_baseline.py) · [Classification rules](../classify_seasons.py)

**Reproducing a linkage.** Record the input pins, toolkit version, provider, point, dates and grid identifier. Start a fresh extraction directory when changing the candidate or site list: sequential site-season IDs can be reassigned while the runner reuses successful cached files by ID. Validate the handoff against the original RDS and compare representative values with the provider grid or station observations. The repository checker verifies keys, dates, units and feature windows. Weather accuracy and daily completeness require those additional checks. [Extraction and cache logic](../run_climate.py) · [Handoff checker](../../audit/check_climate.R)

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

## How the project builds the combined file

The production command `python climate/build_handoff.py` builds the intermediate weather table, validates it against the original candidate, and writes the combined Parquet beside the candidate. The Parquet file preserves observation order and stores cross-language provenance in its `era_carob` schema metadata. Parse this JSON for archive pins, all ERA date holds, feature rules and input checksums. The grouped coverage JSON uses zlib compression and base64 encoding in `climate_metadata.coverage_zlib_base64`. Producers also receive the plain coverage CSV. Retain the intermediate Parquet for grid cells, windows and provider versions. [Build code](../build_handoff.py) · [Validation and merge](../../audit/check_climate.R)

For maintainers with the complete handoff already in hand, run this final step from the repository root:

```sh
export SF001_INPUTS="${SF001_INPUTS:-downloaded_data/sf001-issue94}"
Rscript audit/check_climate.R "$SF001_INPUTS/sf001-review.rds" \
  climate/data/climate.parquet climate/feature_windows.csv climate/data/coverage.csv \
  "$SF001_INPUTS/era-carob-climate.parquet"
```

## Producer reference: the 13 columns of the intermediate climate.parquet

| Column | Type | Meaning and use |
|---|---|---|
| `source` | Text | Source of the agronomic observation, either `era` or `carob`. First part of the observation key. |
| `source_row` | Integer | One-based row number in that source’s pinned input table. Second part of the observation key. The same number can occur in both sources. |
| `latitude` | Number | Latitude of the trial point in decimal degrees, positive north. |
| `longitude` | Number | Longitude of the trial point in decimal degrees, positive east. |
| `planting_date` | Date | Accepted planting day for this observation, written as YYYY-MM-DD. Anchors both climate windows. |
| `window_start` | Date | First day included in this feature, written as YYYY-MM-DD. |
| `window_end` | Date | Last day included in this feature, written as YYYY-MM-DD. |
| `variable` | Text | Feature name from the 11-variable dictionary above. Identifies which summary the row contains. |
| `units` | Text | Unit for this value, stored as `mm`, `days` or `degC`. |
| `value` | Number | Numeric summary for this observation, variable and window. Counts are whole days even when stored as decimals. |
| `grid_id` | Text | Cell label calculated by the builder from the point and provider’s grid spacing (0.05° for CHIRPS, 0.1° for ERA5-Land). Several sites may share a cell. |
| `provider_version` | Text | Identifies the climate product, Earth Engine source and toolkit version used for this feature. ERA5-Land is the weather product even when the observation source is Carob. |
| `site_season_id` | Text | Run-local group identifier, e.g. `ss00001`. Links to `site_seasons.csv` for crop, dates and irrigation context. |


## Crop model inputs and citation

The appended features describe rainfall, temperature and calendar windows. The agronomic table includes source-reported soil data with uneven coverage. A checked raw toolkit record contains texture and bulk density, plus water-balance estimates derived with pedotransfer functions and crop defaults. The toolkit configuration uses ISRIC SoilGrids for coarse fragments and OpenLandMap for sand, clay and bulk density. It also uses HWSD for rooting-depth context. The merged observation table has 107,186 rows with source-reported clay, 104,551 with pH, 71,166 with organic carbon and 9,908 with bulk density. These fields do not provide a validated soil profile by depth. Daily solar radiation is missing from the daily weather product. DSSAT requires daily radiation alongside rainfall and minimum and maximum temperature. Wind and humidity matter for some evapotranspiration methods. Check layer depths, hydraulic properties, cultivar and management before using a trial in a simulation. [DSSAT minimum inputs](https://dssat.net/data/minimum-data/) · [ISRIC SoilGrids](https://isric.org/explore/soilgrids)

The proposed Alliance route is to submit the four Parquet files as one versioned dataset through TIP for curation in Harvard Dataverse. Hugging Face serves the original files. The SFP catalogue can cite the archival dataset DOI once assigned. Record both the dataset DOI and its Dataverse version. Cite the versioned Zenodo software DOI as a related identifier, the GitHub commit for source inspection, and the original ERA, Carob and weather source identifiers for provenance.
