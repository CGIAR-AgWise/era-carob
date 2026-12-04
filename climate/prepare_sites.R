## Build the site-season list for the climate linkage from the corrected SF-001
## candidate (audit/build.R output). Run from the repo root:
##   Rscript climate/prepare_sites.R
## Outputs (climate/data/ is git-ignored):
##   climate/data/site_seasons.csv   one row per unique site-season (what the toolkit is run on)
##   climate/data/row_keys.csv       source, source_row -> site_season_id (to join results back)
##   climate/data/excluded.csv       eligible-looking rows left out, with the reason
library(data.table)

cache <- Sys.getenv("SF001_INPUTS", "downloaded_data/sf001-issue94")
m <- as.data.table(readRDS(file.path(cache, "sf001-review.rds")))

## Rows on Pete's ERA source-date hold list are rejected by audit/check_climate.R.
h <- attr(m, "era_date_holds")
held <- as.integer(h$merged_row[h$table == "Data.Out"])

day <- function(x) {
  x <- as.character(x)
  as.Date(ifelse(grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", x), x, NA_character_), format = "%Y-%m-%d")
}
m[, `:=`(pd = day(planting_date), hd = day(harvest_date))]
m[, coord_ok := is.finite(latitude) & is.finite(longitude) & abs(latitude) <= 90 &
      abs(longitude) <= 180 & !(latitude == 0 & longitude == 0)]
m[, season_days := as.integer(hd - pd)]

m[, reason := fifelse(!coord_ok, "no valid coordinates",
              fifelse(is.na(pd), "no accepted planting date",
              fifelse(is.na(hd), "no harvest date",
              fifelse(season_days < 0, "harvest before planting",
              fifelse(source == "era" & source_row %in% held, "ERA source-date hold",
              ## Long seasons are plausible for cassava (12-18 month cycle); for other
              ## crops a season over a year is a date error (issue #7).
              fifelse(season_days > 365 & crop != "cassava", "season > 365 days (non-cassava)",
                      NA_character_))))))]

## Toolkit crop classes with built-in thresholds (evaluate_hazards).
toolkit <- c("common bean" = "Beans", "bean" = "Beans", "maize" = "Maize",
             "pearl millet" = "Millet", "finger millet" = "Millet", "millet" = "Millet",
             "groundnut" = "Groundnuts", "sorghum" = "Sorghum", "cassava" = "Cassava", "rice" = "Rice")

e <- m[is.na(reason)]
e[, toolkit_crop := unname(toolkit[tolower(crop)])]
e[, site_season_id := sprintf("ss%05d", .GRP),
  by = .(latitude, longitude, planting_date, harvest_date, crop)]

ss <- unique(e[, .(site_season_id, latitude, longitude, planting_date = as.character(pd),
                   harvest_date = as.character(hd), season_days, crop, toolkit_crop,
                   country, sources = source)])
ss <- ss[, .(sources = paste(sort(unique(sources)), collapse = ";"), n_rows = .N),
         by = setdiff(names(ss), "sources")]
## n_rows above counts duplicate site-season lines; replace with the true row count.
ss[, n_rows := NULL]
ss <- merge(ss, e[, .(n_rows = .N), by = site_season_id], by = "site_season_id")
## Irrigation flag carried alongside climate (rainfall at irrigated sites is not
## the water the crop received). ERA mostly records irrigation only when present.
irr <- e[, .(irrigation = {
  v <- unique(as.character(irrigated))
  if (all(is.na(v))) "unknown" else if (identical(sort(na.omit(v)), "TRUE")) "irrigated"
  else if (identical(sort(na.omit(v)), "FALSE")) "rainfed" else "mixed"
}), by = site_season_id]
ss <- merge(ss, irr, by = "site_season_id")

dir.create("climate/data", showWarnings = FALSE, recursive = TRUE)
fwrite(ss[order(site_season_id)], "climate/data/site_seasons.csv")
fwrite(e[, .(source, source_row, site_season_id)], "climate/data/row_keys.csv")
fwrite(m[!is.na(reason), .N, by = .(source, reason)][order(source, -N)], "climate/data/excluded.csv")

cat("eligible rows:", nrow(e), "| site-seasons:", nrow(ss),
    "| with toolkit crop class:", sum(!is.na(ss$toolkit_crop)), "\n")
print(m[!is.na(reason), .N, by = .(source, reason)][order(source, -N)])
