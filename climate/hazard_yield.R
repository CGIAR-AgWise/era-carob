## Compare yields in hazard seasons with normal seasons of the same experiment.
## Run from the repo root after classify_seasons.py:
##   Rscript climate/hazard_yield.R
##
## Experiment = source x dataset x site (lat, lon) x crop.
## Arm        = treatment x variety x N rate within an experiment (reps averaged).
## For each hazard season of an experiment, each arm's yield is divided by the
## same arm's mean yield in that experiment's normal seasons. The season's
## result is the median over arms that appear in both. Arms only present in one
## kind of season are not used, so a change of treatments between years does
## not show up as a climate effect.
##
## Writes climate/data/hazard_yield.csv  one row per experiment x hazard season
##        climate/data/season_yield.csv  one row per experiment x season (for charts)
suppressPackageStartupMessages(library(data.table))

cache <- Sys.getenv("SF001_INPUTS", "downloaded_data/sf001-issue94")
m <- readRDS(file.path(cache, "sf001-review.rds"))
m <- data.table(source = m$source, source_row = m$source_row, dataset_id = m$dataset_id,
                treatment = m$treatment, variety = m$variety, N_fertilizer = m$N_fertilizer,
                control = m$control_T, yield = m$yield)
keys <- fread("climate/data/row_keys.csv")
ss <- fread("climate/data/site_seasons.csv", colClasses = list(character = c("planting_date", "harvest_date")))
hz <- fread("climate/data/season_hazard.csv")

x <- merge(keys, m, by = c("source", "source_row"))[is.finite(yield) & yield > 0]
x <- merge(x, ss[, .(site_season_id, latitude, longitude, crop, country, planting_date, irrigation)],
           by = "site_season_id")
x <- merge(x, hz[, .(site_season_id, season_type)], by = "site_season_id")
x[, crop := fifelse(is.na(crop) | crop == "", "(no crop recorded)", crop)]
x[, experiment := paste(source, dataset_id, latitude, longitude, crop, sep = "|")]
x[, arm := paste(treatment, variety, N_fertilizer, sep = "|")]

## One yield per arm and season (mean over reps / plots).
arm <- x[, .(yield = mean(yield), control = any(control %in% TRUE)),
         by = .(experiment, source, dataset_id, country, crop, latitude, longitude,
                site_season_id, planting_date, irrigation, season_type, arm)]

normal <- arm[season_type == "normal", .(normal_yield = mean(yield), normal_seasons = uniqueN(site_season_id)),
              by = .(experiment, arm)]
hazard <- merge(arm[season_type != "normal"], normal, by = c("experiment", "arm"))
hazard[, ratio := yield / normal_yield]

res <- hazard[, .(yield_pct_of_normal = 100 * median(ratio), arms = .N,
                  control_pct_of_normal = if (any(control)) 100 * median(ratio[control]) else NA_real_,
                  normal_seasons = max(normal_seasons)),
              by = .(experiment, source, dataset_id, country, crop, latitude, longitude,
                     site_season_id, planting_date, irrigation, season_type)]
fwrite(res[order(experiment, planting_date)], "climate/data/hazard_yield.csv")

## Season-level yields for the experiment charts: median over arms in each season.
sy <- arm[, .(yield = median(yield), arms = .N),
          by = .(experiment, source, dataset_id, country, crop, latitude, longitude,
                 site_season_id, planting_date, irrigation, season_type)]
fwrite(sy[experiment %in% res$experiment][order(experiment, planting_date)], "climate/data/season_yield.csv")

cat("experiments with a hazard and a normal season:", uniqueN(res$experiment),
    "| papers/datasets:", uniqueN(res$dataset_id), "| hazard seasons:", nrow(res), "\n")
print(res[, .(seasons = .N, median_pct = round(median(yield_pct_of_normal))), by = season_type][order(-seasons)])
