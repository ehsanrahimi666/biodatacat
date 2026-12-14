#' Load the dataset catalogue
#'
#' Reads a catalogue release (one row per dataset). The full release is
#' downloaded once with [bd_download()] (or registered from a local copy with
#' [bd_set_catalogue()]) and read from the user cache afterwards. Without a
#' cached release, the example subset shipped with the package is read and a
#' message says so.
#'
#' @param path Optional path to a catalogue CSV file (plain or gzip-compressed).
#' @return A data frame with one row per dataset. Columns include `entry_id`,
#'   `tier`, `title`, `link`, `doi`, `repository`, `year`, `groups`,
#'   `group_basis`, `data_types`, `realms`, `extent`, `regions`,
#'   `licence_class`, `access_route`, `supplement`, `record_class`, `core` and
#'   `description`.
#' @examples
#' cat <- bd_catalogue()
#' nrow(cat)
#' @export
bd_catalogue <- function(path = NULL) {
  if (is.null(path)) {
    cached <- file.path(tools::R_user_dir("biodatacat", "cache"), "catalogue.csv.gz")
    if (file.exists(cached)) {
      path <- cached
    } else {
      path <- system.file("extdata", "catalogue_example.csv.gz", package = "biodatacat", mustWork = TRUE)
      message("Reading the example subset shipped with the package; download the full catalogue once with bd_download().")
    }
  }
  x <- utils::read.csv(path, stringsAsFactors = FALSE, na.strings = "", encoding = "UTF-8")
  x$supplement <- x$supplement %in% c(TRUE, "TRUE", "True")
  if ("core" %in% names(x)) x$core <- x$core %in% c(TRUE, "TRUE", "True")
  if (!"record_class" %in% names(x)) x$record_class <- "dataset"
  x$record_class[is.na(x$record_class)] <- "dataset"
  x
}

#' Register a full catalogue release
#'
#' Copies a catalogue file, or downloads it from a URL, into the user cache so
#' that [bd_catalogue()] reads it by default. [bd_download()] does the same for
#' the releases deposited on Zenodo and checks their checksums; it replaces a
#' registered file that does not match a release.
#'
#' @param source Path or URL of the catalogue release (`catalogue.csv.gz`).
#' @return The path of the cached file, invisibly.
#' @examples
#' \dontrun{
#' bd_set_catalogue("catalogue.csv.gz")
#' }
#' @export
bd_set_catalogue <- function(source) {
  dir <- tools::R_user_dir("biodatacat", "cache")
  dir.create(dir, recursive = TRUE, showWarnings = FALSE)
  dest <- file.path(dir, "catalogue.csv.gz")
  if (grepl("^https?://", source)) {
    utils::download.file(source, dest, mode = "wb", quiet = TRUE)
  } else {
    if (!file.exists(source)) stop("File not found: ", source, call. = FALSE)
    file.copy(source, dest, overwrite = TRUE)
  }
  writeLines(c(unname(tools::md5sum(dest)), "registered copy", source), file.path(dir, "release.txt"))
  invisible(dest)
}

#' Names understood by the search
#'
#' Common and scientific names of taxon groups, parts of groups and topics
#' (aliases) mapped to the catalogue's groups (several groups separated by "|"
#' for names such as "vertebrates"; "*" for topics searched in all entries),
#' with the related groups included when `related = TRUE` in [bd_search()],
#' text patterns for single species (`pattern`) and text patterns that narrow a
#' group to the entries mentioning a part of it (`narrow`), such as seabirds
#' among birds. Patterns are Perl-compatible regular expressions matched
#' without regard to case against titles and descriptions.
#'
#' @return A data frame with columns `alias`, `group`, `related`, `pattern` and
#'   `narrow`.
#' @examples
#' head(bd_groups())
#' @export
bd_groups <- function() {
  path <- system.file("extdata", "groups.csv", package = "biodatacat", mustWork = TRUE)
  utils::read.csv(path, stringsAsFactors = FALSE, na.strings = "")
}
