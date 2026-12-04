## Build the merged ERA × Carob table with Cedric's scripts (unchanged) and save
## it for the climate work, so later steps don't have to rebuild it.
##
## Run from the repo root:  Rscript climate/build_merged.R
## Outputs (climate/data/ is git-ignored):
##   climate/data/merged.rds           the full merged table
##   climate/data/sites_dates.csv      one row per merged row: location, crop and dates

source("script/era_carob.R")
source("script/era_carob_merge.R")

dir.create("climate/data", showWarnings = FALSE, recursive = TRUE)
saveRDS(merged, "climate/data/merged.rds")

cols <- c("source", "dataset_id", "country", "location", "latitude", "longitude",
          "crop", "planting_date", "harvest_date")
write.csv(merged[, intersect(cols, names(merged))], "climate/data/sites_dates.csv", row.names = FALSE)

cat("merged:", nrow(merged), "rows x", ncol(merged), "columns\n")
