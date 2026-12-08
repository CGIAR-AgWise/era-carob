# Weather in the merged ERA–Carob dataset

Open the prepared `era-carob-climate.rds` with `readRDS()`. Each original observation has eleven weather columns for its site and season. Missing estimates are `NA`. The [dataset guide](docs/linkage-guide.md) explains the variables, units, coverage and limitations. The full observational data file requires an approved distribution location.

[Climate linkage report](https://cgiar-agwise.github.io/era-carob/climate/docs/climate_report.html) · [Repository overview](../README.md#start-here) · [Schema and dictionaries](../docs/SF-003.md) · [R reader example](colab/join_observation_climate.ipynb)

## Producer workflow

The root Makefile exposes the two build stages. Run `make candidate` to prepare the agronomic table. If the original production handoff is available, run `make dataset CLIMATE_HANDOFF=/path/to/climate.csv`. The following commands are for producers generating that handoff from Earth Engine. The [one-season Python tutorial](colab/extract_site_season.ipynb) illustrates this step. Earlier training notebooks and execution logs under `colab/` document toolkit exploration.

From the repository root, build the corrected candidate following the [input instructions](../README.md#build-and-inspect-the-candidate). Use a fresh extraction directory when changing site lists. Generate the keys and weather once for the project:

```sh
export SF001_INPUTS="$PWD/downloaded_data/sf001-issue94"
Rscript climate/prepare_sites.R
uv run --project climate python climate/run_climate.py
uv run --project climate python climate/build_handoff.py
```

The extractor needs access to the configured Earth Engine project. The last command uses the validated climate handoff to write `$SF001_INPUTS/era-carob-climate.rds`. For an existing complete `climate.csv`, maintainers can skip extraction and run the final R command in the [guide](docs/linkage-guide.md#how-the-project-builds-the-combined-file). Retain the long handoff and coverage files with the run evidence. Hazard labels and yield comparisons are separate exploratory outputs.

## Daily weather

After building the combined RDS, authenticate Earth Engine and run `make daily GCP_PROJECT_ID=your-registered-project`. Distribute the resulting `era-carob-daily.sqlite` with that exact RDS. This additional provider extraction covers the site windows of observations with linked seasonal weather. Its metadata records the RDS checksum. The database can be queried offline by site or observation.
