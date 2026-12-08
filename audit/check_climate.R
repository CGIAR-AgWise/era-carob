# Validate a proposed climate handoff against the corrected source keys.
# Rscript audit/check_climate.R sf001-review.rds climate.csv feature_windows.csv coverage.csv
args <- commandArgs(TRUE)
if (!(length(args) %in% 4:5))
  stop("Usage: Rscript audit/check_climate.R candidate.rds climate.parquet feature_windows.csv coverage.csv [enriched.parquet]")
if (anyDuplicated(normalizePath(args, mustWork=FALSE))) stop("Use distinct input and output paths")
candidate <- readRDS(args[1])
m <- data.table::as.data.table(candidate)
if (endsWith(args[2], ".parquet")) {
  v <- data.table::as.data.table(arrow::read_parquet(args[2]))
  for (field in c("planting_date", "window_start", "window_end"))
    data.table::set(v, j=field, value=as.character(v[[field]]))
} else {
  v <- data.table::fread(args[2],colClasses=c(planting_date="character",window_start="character",window_end="character"))
}
keys <- c("source","source_row")
required <- c(keys,"latitude","longitude","planting_date","window_start","window_end","variable","units","value","grid_id","provider_version")
stopifnot(nrow(v)>0,all(required %in% names(v)),all(complete.cases(v[,..required])),
          all(sapply(v[,..required],function(x) all(nzchar(trimws(as.character(x)))))),
          !anyDuplicated(v[,c(keys,"variable","window_start","window_end"),with=FALSE]),
          !anyDuplicated(m[,..keys]),all(is.finite(v$value)))
v <- v[,..required]
source("script/date_holds.R")
check_climate_date_holds(candidate,v)
# Each feature has a named, agreed inclusive window. The two bounds may use
# different anchors (e.g. planting through harvest) and signed day offsets.
rules <- data.table::fread(args[3])
fields <- c("variable","units","provider_version","start_anchor","start_days","end_anchor","end_days")
stopifnot(nrow(rules)>0,all(fields %in% names(rules)),all(complete.cases(rules[,..fields])),
          !anyDuplicated(rules$variable),all(v$variable %in% rules$variable),
          all(rules$start_anchor %in% c("planting","harvest")),all(rules$end_anchor %in% c("planting","harvest")),
          all(is.finite(rules$start_days) & rules$start_days==trunc(rules$start_days)),
          all(is.finite(rules$end_days) & rules$end_days==trunc(rules$end_days)))
target <- m[,.(source,source_row,latitude,longitude,planting_date,harvest_date,country,crop)]
matched <- merge(v,target,by=keys,all.x=TRUE,suffixes=c("","_source"))
day <- function(x) {
  d <- as.Date(ifelse(grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}$",x),x,NA_character_),format="%Y-%m-%d")
  stopifnot(!anyNA(d),all(format(d,"%Y-%m-%d")==x));d
}
stopifnot(nrow(matched)==nrow(v),!anyNA(matched$latitude_source),!anyNA(matched$longitude_source),
          all(abs(matched$latitude-matched$latitude_source)<1e-7),
          all(abs(matched$longitude-matched$longitude_source)<1e-7),
          all(abs(matched$latitude)<=90 & abs(matched$longitude)<=180),
          all(matched$latitude!=0 | matched$longitude!=0),
          all(day(matched$planting_date)==day(as.character(matched$planting_date_source))),
          all(day(matched$window_start)<=day(matched$window_end)))
rule <- rules[match(matched$variable,rules$variable)]
stopifnot(all(matched$units==rule$units),all(matched$provider_version==rule$provider_version))
expected_day <- function(anchor,offset) {
  text <- ifelse(anchor=="planting",as.character(matched$planting_date_source),as.character(matched$harvest_date))
  day(text) + offset
}
if (!all(day(matched$window_start)==expected_day(rule$start_anchor,rule$start_days)) ||
    !all(day(matched$window_end)==expected_day(rule$end_anchor,rule$end_days))) {
  stop("Climate feature window differs from the specified source season")
}
# Denominator deliberately includes all retained rows. A match for one variable
# does not imply a full predictor vector or a scientifically valid weather value.
target[,year:=substr(as.character(planting_date),1,4)]
groups <- c("source","country","crop","year")
den <- target[,.(retained=.N),by=groups]
coverage <- data.table::rbindlist(lapply(sort(rules$variable),function(feature) {
  linked <- unique(v[variable==feature,..keys])
  n <- merge(target,linked,by=keys)[,.(matched=.N),by=groups]
  q <- merge(den,n,by=groups,all.x=TRUE)
  q[is.na(matched),matched:=0L]
  q[,variable:=feature]
  q
}))
data.table::fwrite(coverage,args[4])

# Optional producer output. Use the same validated values already in memory.
if (length(args) == 5L) {
  current <- jsonlite::fromJSON("audit/inputs.json", simplifyVector=FALSE)
  stopifnot(identical(attr(candidate, "input_archives"), current))
  validate_date_hold_ledger(attr(candidate, "era_date_holds"),
                            jsonlite::fromJSON("audit/date-holds.json", simplifyVector=FALSE))
  stopifnot(identical(rules, data.table::fread("climate/feature_windows.csv")),
            !any(rules$variable %in% names(m)),
            !anyDuplicated(v, by=c(keys, "variable")))
  for (feature in rules$variable) {
    values <- v[variable == feature, .(source, source_row, value)]
    m[, (feature) := NA_real_]
    m[values, on=keys, (feature) := i.value]
  }
  stopifnot(identical(attr(m, "input_archives"), current),
            identical(attr(m, "era_date_holds"), attr(candidate, "era_date_holds")))
  data.table::setattr(m, "climate_metadata", list(
    rules=rules, coverage=coverage,
    input_sha256=setNames(vapply(args[1:3], digest::digest, character(1),
                                 algo="sha256", file=TRUE), c("candidate", "weather", "rules"))))
  staged <- tempfile(tmpdir=dirname(args[5]))
  if (endsWith(args[5], ".parquet")) {
    # Store language-independent provenance, including every held field and coverage row.
    meta <- attr(m, "climate_metadata")
    meta$input_sha256 <- as.list(meta$input_sha256)
    provenance <- list(input_archives=current, era_date_holds=attr(m, "era_date_holds"),
                       climate_metadata=meta)
    # Compress the bulky grouped coverage ledger separately to keep remote footer reads small.
    coverage_json <- jsonlite::toJSON(meta$coverage, dataframe="rows", na="null", digits=NA)
    provenance$climate_metadata$coverage <- NULL
    provenance$climate_metadata$coverage_zlib_base64 <- jsonlite::base64_enc(
      memCompress(charToRaw(as.character(coverage_json)), type="gzip"))
    json <- jsonlite::toJSON(provenance, dataframe="rows", auto_unbox=TRUE, na="null", digits=NA)
    tab <- arrow::Table$create(as.data.frame(lapply(m, identity), check.names=FALSE))
    tab <- tab$ReplaceSchemaMetadata(list(era_carob=as.character(json)))
    arrow::write_parquet(tab, staged, compression="zstd", compression_level=9L, chunk_size=65536L)
  } else if (endsWith(args[5], ".rds")) {
    saveRDS(m, staged)
  } else stop("Expected a .parquet or .rds output")
  if (!file.rename(staged, args[5])) {
    unlink(staged)
    stop("Could not install the enriched dataset at ", args[5])
  }
  message("Wrote ", nrow(m), " observations and ", length(rules$variable),
          " weather columns to ", args[5])
}
