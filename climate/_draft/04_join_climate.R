## CLIMATE LINKAGE — STEP 4: join season climate back onto the merged data
#
# Joins climate/data/season_climate.csv (and season_hazards.csv if present) onto
# `merged` by site-season: rounded latitude/longitude + full planting/harvest
# dates, i.e. the same key built in 01_export_seasons.R. Rows without a usable
# season keep NA climate columns. Hazards are crop-specific, so they join on
# season_id + crop.
#
# Requires `merged` in the environment (see 01_export_seasons.R).
# Output: climate/data/merged_climate.parquet

library(dplyr)
library(arrow)

if (!exists("merged")) {
  source("script/era_carob.R")
  source("script/era_carob_merge.R")
}

dir_data <- "climate/data"
seasons <- read.csv(file.path(dir_data, "site_seasons.csv"), colClasses = c(
  planting_date = "Date", harvest_date = "Date"))
clim <- read.csv(file.path(dir_data, "season_climate.csv"))

# Same parsing as step 1, so keys match exactly
parse_full_date <- function(x) {
  x <- trimws(as.character(x))
  iso <- grepl("^\\d{4}-\\d{2}-\\d{2}$", x)
  daycount <- grepl("^\\d{4,5}$", x) & suppressWarnings(as.numeric(x)) > 3000
  out <- rep(as.Date(NA), length(x))
  out[iso] <- as.Date(x[iso], format = "%Y-%m-%d")
  out[daycount] <- as.Date(as.numeric(x[daycount]), origin = "1970-01-01")
  out
}

key <- data.frame(
  latitude = round(suppressWarnings(as.numeric(merged$latitude)), 4),
  longitude = round(suppressWarnings(as.numeric(merged$longitude)), 4),
  planting_date = parse_full_date(merged$planting_date),
  harvest_date = parse_full_date(merged$harvest_date)
) %>%
  left_join(select(seasons, season_id, latitude, longitude, planting_date, harvest_date),
            by = c("latitude", "longitude", "planting_date", "harvest_date"))

merged_climate <- merged
merged_climate$season_id <- key$season_id
merged_climate <- left_join(merged_climate, clim, by = "season_id")

hz_path <- file.path(dir_data, "season_hazards.csv")
if (file.exists(hz_path)) {
  hz <- read.csv(hz_path) %>% select(-any_of(c("toolkit_crop", "climate_source")))
  names(hz)[!names(hz) %in% c("season_id", "crop")] <-
    paste0("hz_", names(hz)[!names(hz) %in% c("season_id", "crop")])
  merged_climate <- left_join(merged_climate, hz, by = c("season_id", "crop"))
}

cat("Rows with season climate:", sum(!is.na(merged_climate$rain_total_mm)),
    "of", nrow(merged_climate), "\n")
arrow::write_parquet(merged_climate, file.path(dir_data, "merged_climate.parquet"))
