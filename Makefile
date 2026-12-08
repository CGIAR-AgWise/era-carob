# Producer entry points. Run from the repository root.
SF001_INPUTS ?= downloaded_data/sf001-issue94
export SF001_INPUTS
CLIMATE_HANDOFF ?= climate/data/climate.parquet

.PHONY: candidate dataset
candidate:
	python3 audit/prepare.py "$(SF001_INPUTS)"
	Rscript audit/build.R

dataset:
	@test -f "$(SF001_INPUTS)/sf001-review.rds" || { echo 'Build the corrected observation candidate with make candidate first.'; exit 1; }
	@test -f "$(CLIMATE_HANDOFF)" || { echo 'Supply the matching production climate.parquet via CLIMATE_HANDOFF. See climate/README.md.'; exit 1; }
	Rscript audit/check_climate.R "$(SF001_INPUTS)/sf001-review.rds" "$(CLIMATE_HANDOFF)" climate/feature_windows.csv "$(SF001_INPUTS)/climate-coverage.csv" "$(SF001_INPUTS)/era-carob-climate.parquet"

# Extract daily provider values for the combined observation Parquet.
.PHONY: daily
daily:
	@test -n "$(GCP_PROJECT_ID)" || { echo 'Set GCP_PROJECT_ID to your registered Earth Engine project.'; exit 1; }
	uv run --project climate python climate/daily_parquet.py "$(SF001_INPUTS)/era-carob-climate.parquet" --project "$(GCP_PROJECT_ID)"
