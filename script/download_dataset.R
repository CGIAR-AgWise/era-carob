# Default to the verified public snapshot. Explicit URL/checksum pairs still work.
era_carob_snapshot <- "https://huggingface.co/datasets/CGIAR-SFP/era-carob/resolve/131821c7db9f474a36194bb24a6392670be2ecbf"
era_carob_checksums <- c(
  "era-carob-climate.parquet" = "065c91e42f3aaf5dcd3606f674f31914f3568776076ca2664130372659f09501",
  "era-carob-daily.parquet" = "a33cd7232f0af7f0ae9431339f3342b578369ab24a14b1f5d5e7449fee4d1837",
  "era-carob-history.parquet" = "fba7e39fe47bcf9c73285830cc7f4f369b9e45394be628548e9ba9e19b50d6ad",
  "climate.parquet" = "75c1b7d6463ed9628480843efa758c8c9c49a181ea78a8bb9b1388f160111b96"
)

download_era_carob <- function(url = paste(era_carob_snapshot, filename, sep = "/"),
                               sha256 = era_carob_checksums[[filename]], dest = "era-carob-data",
                               filename = "era-carob-climate.parquet") {
  stopifnot(length(url) == 1L, startsWith(url, "https://"),
            length(sha256) == 1L, grepl("^[[:xdigit:]]{64}$", sha256),
            filename %in% names(era_carob_checksums))
  folder <- file.path(dest, tolower(sha256))
  dir.create(folder, showWarnings=FALSE, recursive=TRUE)
  path <- file.path(folder, filename)
  matches <- function(file) identical(digest::digest(file=file, algo="sha256"), tolower(sha256))
  if (file.exists(path) && matches(path)) return(path)
  staged <- tempfile(tmpdir=folder)
  on.exit(unlink(staged))
  old_timeout <- options(timeout = max(1800, getOption("timeout")))
  on.exit(options(old_timeout), add = TRUE)
  status <- utils::download.file(url, staged, mode="wb", method="libcurl")
  if (status != 0L || !matches(staged)) stop("Download failed SHA-256 verification")
  if (!file.rename(staged, path)) stop("Could not save ", path)
  path
}
