# Producer entry points. Run from the repository root.
SF001_INPUTS ?= downloaded_data/sf001-issue94
export SF001_INPUTS
CLIMATE_HANDOFF ?= climate/data/climate.csv

.PHONY: candidate dataset
candidate:
	python3 audit/prepare.py "$(SF001_INPUTS)"
	Rscript audit/build.R

dataset:
	@test -f "$(SF001_INPUTS)/sf001-review.rds" || { echo 'Build the corrected observation candidate with make candidate first.'; exit 1; }
	@test -f "$(CLIMATE_HANDOFF)" || { echo 'Supply the matching production climate.csv via CLIMATE_HANDOFF. See climate/README.md.'; exit 1; }
	Rscript audit/check_climate.R "$(SF001_INPUTS)/sf001-review.rds" "$(CLIMATE_HANDOFF)" climate/feature_windows.csv "$(SF001_INPUTS)/climate-coverage.csv" "$(SF001_INPUTS)/era-carob-climate.rds"
