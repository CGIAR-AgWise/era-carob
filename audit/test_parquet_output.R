# Exercise the production writer with an isolated source-hold contract and real feature rules.
library(data.table)
root <- getwd()
work <- tempfile()
dir.create(work)
local({
  on.exit({setwd(root); unlink(work, recursive=TRUE)})
  setwd(work)
  for (folder in c("audit", "script", "climate")) dir.create(folder)
  for (file in c("audit/check_climate.R", "script/date_holds.R", "audit/inputs.json",
                 "audit/inputs-historical.json", "climate/feature_windows.csv"))
    stopifnot(file.copy(file.path(root,file), file))
  source("script/date_holds.R")
  holds <- data.table(table="Data.Out", field="harvest", source_row="3", merged_row="3",
                      B.Code="fixture", raw="unknown", date=NA_character_, status="held")
  contract <- jsonlite::fromJSON(file.path(root,"audit/date-holds.json"))
  contract$rows <- 1L
  contract$canonical_sha256 <- date_hold_fingerprint(holds)
  jsonlite::write_json(contract, "audit/date-holds.json", auto_unbox=TRUE)
  candidate <- data.table(source="era", source_row=1:3, latitude=1, longitude=2, country="Kenya",
                          crop="maize", planting_date="2020-03-01", harvest_date="2020-06-10")
  pins <- jsonlite::fromJSON("audit/inputs.json", simplifyVector=FALSE)
  setattr(candidate, "input_archives", pins)
  setattr(candidate, "era_date_holds", holds)
  saveRDS(candidate, "candidate.rds")
  rules <- fread("climate/feature_windows.csv")
  weather <- candidate[1, .(source, source_row, latitude, longitude, planting_date=as.Date(planting_date),
                            window_start=as.Date(planting_date), window_end=as.Date(harvest_date),
                            variable=rules$variable[1], units=rules$units[1], value=0,
                            grid_id="sample", provider_version=rules$provider_version[1])]
  arrow::write_parquet(weather, "climate.parquet", compression="zstd")
  args <- c("audit/check_climate.R","candidate.rds","climate.parquet","climate/feature_windows.csv",
            "coverage.csv","merged.parquet")
  stopifnot(system2("Rscript", args)==0L)
  x <- arrow::read_parquet("merged.parquet")
  meta <- jsonlite::fromJSON(arrow::ParquetFileReader$create("merged.parquet")$GetSchema()$metadata$era_carob)
  coverage <- jsonlite::fromJSON(rawToChar(memDecompress(jsonlite::base64_dec(meta$climate_metadata$coverage_zlib_base64),"gzip")))
  stopifnot(identical(names(x),c(names(candidate),rules$variable)), identical(x$source_row,1:3),
            identical(x[[rules$variable[1]]], c(0, NA_real_, NA_real_)),
            identical(meta$climate_metadata$rules$variable,rules$variable),
            identical(meta$era_date_holds$merged_row,"3"),
            identical(meta$climate_metadata$input_sha256$weather,
                      digest::digest(file="climate.parquet",algo="sha256")),
            sum(coverage$matched)==1L)
})
