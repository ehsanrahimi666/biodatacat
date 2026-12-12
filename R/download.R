#' Catalogue releases available for download
#'
#' Lists the catalogue releases deposited on Zenodo, with the DOI, the
#' download address, the size and the MD5 checksum of each release file.
#'
#' @return A data frame with one row per release and the columns `version`,
#'   `date`, `doi`, `url`, `file`, `bytes`, `md5`, `entries` (number of
#'   entries) and `core_entries` (entries of the core set).
#' @examples
#' bd_releases()
#' @export
bd_releases <- function() {
  path <- system.file("extdata", "releases.csv", package = "biodatacat", mustWork = TRUE)
  utils::read.csv(path, stringsAsFactors = FALSE, colClasses = "character")
}

#' Download the full catalogue
#'
#' Downloads a catalogue release from Zenodo into the user cache, checks the
#' MD5 checksum of the file and makes the release the default for
#' [bd_catalogue()]. The full catalogue is needed once per release; later
#' sessions read the cached copy. A cached file whose checksum does not match
#' the release is downloaded again.
#'
#' @param version Release version, as listed by [bd_releases()]; the latest
#'   release by default.
#' @param force Download again even when the release is already cached.
#' @param quiet Suppress progress messages.
#' @return The path of the cached catalogue file, invisibly.
#' @examples
#' \dontrun{
#' bd_download()
#' cat <- bd_catalogue()
#' nrow(cat)
#' }
#' @export
bd_download <- function(version = NULL, force = FALSE, quiet = FALSE) {
  rel <- bd_releases()
  if (is.null(version)) version <- rel$version[nrow(rel)]
  r <- rel[rel$version == version, , drop = FALSE]
  if (nrow(r) != 1) stop("Unknown release: ", version, call. = FALSE)
  dir <- tools::R_user_dir("biodatacat", "cache")
  dir.create(dir, recursive = TRUE, showWarnings = FALSE)
  dest <- file.path(dir, "catalogue.csv.gz")
  stamp <- file.path(dir, "release.txt")
  if (!force && file.exists(dest) && identical(unname(tools::md5sum(dest)), r$md5)) {
    if (!quiet) message("Release ", version, " is already cached.")
    return(invisible(dest))
  }
  tmp <- tempfile(fileext = ".csv.gz")
  on.exit(unlink(tmp), add = TRUE)
  old <- options(timeout = max(900, getOption("timeout")))
  on.exit(options(old), add = TRUE)
  if (!quiet) {
    message("Downloading catalogue release ", version, " (",
            round(as.numeric(r$bytes) / 1e6), " MB) from ", r$url)
  }
  utils::download.file(r$url, tmp, mode = "wb", quiet = quiet)
  if (!identical(unname(tools::md5sum(tmp)), r$md5)) {
    stop("The downloaded file does not match the release checksum; try again.", call. = FALSE)
  }
  file.copy(tmp, dest, overwrite = TRUE)
  writeLines(c(r$md5, version, r$doi), stamp)
  if (!quiet) message("Cached at ", dest)
  invisible(dest)
}
