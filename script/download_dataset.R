# Download data assets from the newest stable GitHub release carrying the RDS.
download_era_carob <- function(dest = "era-carob-data", daily = FALSE, tag = NULL) {
  api <- "https://api.github.com/repos/CGIAR-AgWise/era-carob/releases"
  dataset <- "era-carob-climate.rds"
  wanted <- if (daily) c(dataset, "era-carob-daily.sqlite") else dataset
  page <- 1L
  matches <- list()
  repeat {
    batch <- jsonlite::fromJSON(sprintf("%s?per_page=100&page=%d", api, page),
                                simplifyVector = FALSE)
    for (release in batch) {
      names_in_release <- vapply(release$assets, "[[", character(1), "name")
      if (!release$draft && !release$prerelease && dataset %in% names_in_release &&
          (is.null(tag) || identical(tag, release$tag_name))) {
        matches <- c(matches, list(release))
      }
    }
    if (length(batch) < 100L) break
    page <- page + 1L
  }
  if (!length(matches)) {
    stop("No matching stable GitHub release has an era-carob-climate.rds asset. ",
         "Check https://github.com/CGIAR-AgWise/era-carob/releases for an external data record or try the Colab demo.",
         call. = FALSE)
  }
  dates <- vapply(matches, "[[", character(1), "published_at")
  release <- matches[[order(dates, decreasing = TRUE)[1L]]]
  assets <- release$assets
  names(assets) <- vapply(assets, "[[", character(1), "name")
  if (!all(wanted %in% names(assets))) {
    stop("Release ", release$tag_name, " has no matching daily companion. Use daily = FALSE for just the RDS.")
  }
  folder <- file.path(dest, paste0("release-", release$id))
  dir.create(folder, recursive = TRUE, showWarnings = FALSE)
  paths <- setNames(file.path(folder, wanted), wanted)
  for (name in wanted) {
    asset <- assets[[name]]
    staged <- tempfile(tmpdir = folder)
    on.exit(unlink(staged), add = TRUE)
    status <- utils::download.file(asset$browser_download_url, staged, mode = "wb", method = "libcurl")
    if (status != 0L || file.size(staged) != asset$size) stop("Incomplete download: ", name)
    if (!is.null(asset$digest) && startsWith(asset$digest, "sha256:")) {
      actual <- digest::digest(file = staged, algo = "sha256")
      if (!identical(paste0("sha256:", actual), asset$digest)) stop("Checksum mismatch: ", name)
    }
    if (!file.rename(staged, paths[[name]])) stop("Could not save ", paths[[name]])
  }
  message("Downloaded ", release$tag_name, " from ", release$html_url)
  list(tag = release$tag_name, release_url = release$html_url, files = paths)
}
