# Use the distribution URL and SHA-256 from the versioned SFP Data Hub record.
download_era_carob <- function(url, sha256, dest = "era-carob-data",
                               filename = "era-carob-climate.parquet") {
  stopifnot(length(url) == 1L, startsWith(url, "https://"),
            length(sha256) == 1L, grepl("^[[:xdigit:]]{64}$", sha256),
            filename %in% c("era-carob-climate.parquet", "era-carob-daily.parquet", "climate.parquet"))
  folder <- file.path(dest, tolower(sha256))
  dir.create(folder, showWarnings=FALSE, recursive=TRUE)
  path <- file.path(folder, filename)
  matches <- function(file) identical(digest::digest(file=file, algo="sha256"), tolower(sha256))
  if (file.exists(path) && matches(path)) return(path)
  staged <- tempfile(tmpdir=folder)
  on.exit(unlink(staged))
  status <- utils::download.file(url, staged, mode="wb", method="libcurl")
  if (status != 0L || !matches(staged)) stop("Download failed SHA-256 verification")
  if (!file.rename(staged, path)) stop("Could not save ", path)
  path
}
