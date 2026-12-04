## List datasets whose planting-to-harvest season exceeds 365 days in the
## corrected SF-001 candidate (eligible rows only: valid coordinates, accepted
## planting date, harvest on or after planting, not on the ERA date-hold list).
## Run from the repo root after audit/build.R:  Rscript climate/qc/long_seasons.R
library(data.table)
m <- as.data.table(readRDS(file.path(Sys.getenv("SF001_INPUTS", "downloaded_data/sf001-issue94"), "sf001-review.rds")))
h <- attr(m, "era_date_holds")
held <- as.integer(h$merged_row[h$table == "Data.Out"])
iso <- function(x) grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", as.character(x))
e <- m[is.finite(latitude) & is.finite(longitude) & !(latitude == 0 & longitude == 0) &
       iso(planting_date) & iso(harvest_date) & !(source == "era" & source_row %in% held)]
e[, days := as.integer(as.Date(as.character(harvest_date)) - as.Date(as.character(planting_date)))]
e <- e[days >= 0]
uri_col <- intersect(c("uri"), names(e))
out <- e[, .(eligible_rows = .N, long_rows = sum(days > 365), pct_long = round(100 * mean(days > 365), 1),
             median_days = as.numeric(median(days)), max_days = max(days),
             crops = paste(sort(unique(crop)), collapse = "; "),
             countries = paste(sort(unique(country)), collapse = "; "),
             example_planting = planting_date[which.max(days)], example_harvest = harvest_date[which.max(days)]),
         by = c("source", "dataset_id", uri_col)][long_rows > 0][order(source, -long_rows)]
fwrite(out, "climate/qc/long_seasons_by_dataset.csv")
cat("datasets with seasons > 365 days:\n"); print(out[, .(datasets = .N, long_rows = sum(long_rows)), by = source])
cat("\nlength of long seasons (days):\n"); print(quantile(e$days[e$days > 365], c(0, .25, .5, .75, .9, 1)))
cat("\ncrops in long seasons:\n"); print(head(e[days > 365, .N, by = crop][order(-N)], 15))
print(out[, .(source, dataset_id, long_rows, pct_long, median_days, max_days, crops)], nrows = 80)
