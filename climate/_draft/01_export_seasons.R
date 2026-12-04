## CLIMATE LINKAGE — STEP 1: export site-seasons from the merged ERA × Carob data
#
# Builds one row per unique site-season (latitude, longitude, planting_date,
# harvest_date) for the climate fetch. Only rows with FULL planting and harvest
# dates (YYYY-MM-DD) are kept — partial or missing dates are not imputed
# (team decision, Nov 2026). A date-completeness report is written alongside so
# we know how many rows are dropped and why.
#
# Requires `merged` in the environment: run script/era_carob.R then
# script/era_carob_merge.R first (or source them below).
#
# Outputs (climate/data/ is git-ignored):
#   climate/data/site_seasons.csv      — unique site-seasons (+ crops, row counts)
#   climate/data/date_completeness.csv — why rows did/didn't make it

library(dplyr)

if (!exists("merged")) {
  source("script/era_carob.R")
  source("script/era_carob_merge.R")
}

out_dir <- "climate/data"
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)

# Plausible season length (days, planting → harvest). Outside this range the
# pair is treated as a data error rather than a season.
MIN_SEASON_DAYS <- 30
MAX_SEASON_DAYS <- 400

# Parse a date column to Date, keeping only full YYYY-MM-DD values.
# era_carob.R unclass()es the ERA date columns; if they arrived as Date objects
# they are now day counts since 1970 stored as text (e.g. "17532"). Recover
# those explicitly so they are not silently lost, and count them.
parse_full_date <- function(x) {
  x <- trimws(as.character(x))
  iso <- grepl("^\\d{4}-\\d{2}-\\d{2}$", x)
  daycount <- grepl("^\\d{4,5}$", x) & suppressWarnings(as.numeric(x)) > 3000
  out <- rep(as.Date(NA), length(x))
  out[iso] <- as.Date(x[iso], format = "%Y-%m-%d")
  out[daycount] <- as.Date(as.numeric(x[daycount]), origin = "1970-01-01")
  attr(out, "n_daycount") <- sum(daycount, na.rm = TRUE)
  out
}

pd <- parse_full_date(merged$planting_date)
hd <- parse_full_date(merged$harvest_date)
cat("Day-count dates recovered — planting:", attr(pd, "n_daycount"),
    "| harvest:", attr(hd, "n_daycount"), "\n")

lat <- suppressWarnings(as.numeric(merged$latitude))
lon <- suppressWarnings(as.numeric(merged$longitude))
len <- as.numeric(hd - pd)

status <- case_when(
  is.na(lat) | is.na(lon) | abs(lat) > 90 | abs(lon) > 180 ~ "no_valid_coords",
  is.na(merged$planting_date) & is.na(merged$harvest_date) ~ "no_dates",
  is.na(pd) & is.na(hd) ~ "both_dates_partial",
  is.na(pd) ~ "planting_missing_or_partial",
  is.na(hd) ~ "harvest_missing_or_partial",
  len < MIN_SEASON_DAYS ~ "season_too_short",
  len > MAX_SEASON_DAYS ~ "season_too_long",
  TRUE ~ "ok"
)

completeness <- data.frame(source = merged$source, status = status) %>%
  count(source, status, name = "n_rows") %>%
  group_by(source) %>%
  mutate(pct = round(100 * n_rows / sum(n_rows), 1)) %>%
  ungroup()
write.csv(completeness, file.path(out_dir, "date_completeness.csv"), row.names = FALSE)
print(completeness, n = Inf)

keep <- status == "ok"
seasons <- data.frame(
  latitude = round(lat[keep], 4),
  longitude = round(lon[keep], 4),
  planting_date = pd[keep],
  harvest_date = hd[keep],
  crop = merged$crop[keep],
  source = merged$source[keep]
) %>%
  group_by(latitude, longitude, planting_date, harvest_date) %>%
  summarise(
    crops = paste(sort(unique(na.omit(crop))), collapse = ";"),
    sources = paste(sort(unique(source)), collapse = ";"),
    n_rows = n(),
    .groups = "drop"
  ) %>%
  mutate(season_id = sprintf("S%06d", row_number()))

write.csv(seasons, file.path(out_dir, "site_seasons.csv"), row.names = FALSE)

cat("\nRows with usable seasons:", sum(keep), "of", nrow(merged), "\n")
cat("Unique site-seasons:     ", nrow(seasons), "\n")
cat("Unique locations:        ", nrow(distinct(seasons, latitude, longitude)), "\n")
cat("Planting date range:     ", format(range(seasons$planting_date)), "\n")
