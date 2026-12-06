# Export observation windows from the verified combined product for its daily companion.
args <- commandArgs(TRUE)
stopifnot(length(args) == 2L)
x <- readRDS(args[1])
meta <- attr(x, "climate_metadata")
features <- as.character(meta$rules$variable)
stopifnot(identical(features, data.table::fread("climate/feature_windows.csv")$variable),
          all(features %in% names(x)), length(meta$input_sha256) == 3L)
linked <- Reduce(`|`, lapply(features, function(f) !is.na(x[[f]])))
cols <- c("source", "source_row", "latitude", "longitude", "planting_date", "harvest_date")
rows <- as.data.frame(x)[linked, cols, drop=FALSE]
stopifnot(nrow(rows) > 0L, !anyNA(rows), !anyDuplicated(rows[c("source", "source_row")]))
data.table::fwrite(rows, args[2])
