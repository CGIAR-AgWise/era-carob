# Convert an archived production handoff while preserving its parsed values and order.
args <- commandArgs(TRUE)
stopifnot(length(args) == 2L, !file.exists(args[2]))
dates <- c("planting_date", "window_start", "window_end")
x <- data.table::fread(args[1], colClasses = list(character = dates))
for (field in dates) {
  parsed <- as.Date(x[[field]])
  stopifnot(identical(as.character(parsed), x[[field]]))
  data.table::set(x, j = field, value = parsed)
}
staged <- tempfile(tmpdir = dirname(args[2]))
arrow::write_parquet(x, staged, compression = "zstd", compression_level = 9L, chunk_size = 65536L)
check <- arrow::read_parquet(staged)
stopifnot(identical(names(x), names(check)), all(vapply(names(x), function(k) identical(x[[k]], check[[k]]), logical(1))))
stopifnot(file.rename(staged, args[2]))
