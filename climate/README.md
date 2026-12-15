# Weather in the merged ERA–Carob dataset

Open the prepared `era-carob-climate.parquet` with `arrow::read_parquet()`. Each original observation has eleven weather columns for its site and season. Missing estimates are `NA`. The [dataset guide](docs/linkage-guide.md) explains the variables, units, coverage and limitations. Get all four original Parquet files from [CGIAR-SFP on Hugging Face](https://huggingface.co/datasets/CGIAR-SFP/era-carob). Zenodo will archive the software.

[Climate linkage report](https://cgiar-sustainable-farming.github.io/era-carob/climate/docs/climate_report.html) · [Repository overview](../README.md#start-here) · [Schema and dictionaries](../docs/SF-003.md) · [R reader example](colab/join_observation_climate.ipynb)

## Producer workflow

The root Makefile exposes the two build stages. Run `make candidate` to prepare the agronomic table. Download the [production handoff](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/climate.parquet), then run `make dataset CLIMATE_HANDOFF=/path/to/climate.parquet`. The following commands are for producers generating that handoff from Earth Engine. The [one-season Python tutorial](colab/extract_site_season.ipynb) illustrates this step. Earlier training notebooks and execution logs under `colab/` document toolkit exploration.

From the repository root, build the corrected candidate following the [input instructions](../README.md#build-and-inspect-the-candidate). Use a fresh extraction directory when changing site lists. Generate the keys and weather once for the project:

```sh
export SF001_INPUTS="$PWD/downloaded_data/sf001-issue94"
Rscript climate/prepare_sites.R
uv run --project climate python climate/run_climate.py
uv run --project climate python climate/build_handoff.py
```

For a legacy production CSV, run `Rscript climate/convert_handoff.R /path/to/climate.csv climate/data/climate.parquet` once. The converter checks all values and the order of every row before saving. Install the R arrow package for the current producer and reader.

The extractor needs access to the configured Earth Engine project. The last command uses the validated climate handoff to write `$SF001_INPUTS/era-carob-climate.parquet`. For an existing complete `climate.parquet`, maintainers can skip extraction and run the final R command in the [guide](docs/linkage-guide.md#how-the-project-builds-the-combined-file). Retain the long handoff and coverage files with the run evidence. Hazard labels and yield comparisons are separate exploratory outputs.

## Daily weather

Readers can [download trial-window daily weather](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/era-carob-daily.parquet) or use the separate [daily history](https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf/era-carob-history.parquet) for baselines. The [worked lookup](docs/linkage-guide.md#look-up-daily-rain-and-temperature) uses one trial’s coordinates and dates.

To regenerate trial-window weather after building the combined Parquet, authenticate Earth Engine and run `make daily GCP_PROJECT_ID=your-registered-project`. Distribute the resulting `era-carob-daily.parquet` with that exact observation Parquet. This additional provider extraction covers the site windows of observations with linked seasonal weather. Its metadata records the observation Parquet checksum. Filter daily rows by coordinates and the observation window.
