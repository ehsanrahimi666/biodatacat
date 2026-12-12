#' Narrow a set of catalogue entries
#'
#' Keeps the entries that meet every condition given; conditions left `NULL`
#' are not applied.
#'
#' @param x A data frame from [bd_search()] or [bd_catalogue()].
#' @param type Data types to keep (an entry is kept if it has any of them):
#'   "traits", "interactions", "distribution_ranges", "abundance_monitoring",
#'   "movement_tracking", "images_sound", "genetic", "phylogeny",
#'   "physiology_behaviour", "pathogens_parasites", "checklists_taxonomy".
#' @param realm Realms to keep: "marine", "freshwater", "terrestrial",
#'   "not stated".
#' @param region Continents or oceans to keep, e.g. "Africa", "Asia", "Europe",
#'   "North America", "South America", "Oceania", "Antarctica", "Atlantic",
#'   "Pacific", "Mediterranean".
#' @param extent Extents to keep: "global", "multi-continent", "regional",
#'   "not stated" (curated resources may also be "continental" or "national").
#' @param access Access routes to keep, e.g. "open_download", "data_request",
#'   "registration", "licence_form", "view_online", "conditions".
#' @param years Numeric vector of length 2: first and last publication year.
#' @param tier Catalogue tiers to keep: "A_repository", "A_miner", "L_library",
#'   "B_web".
#' @param supplements Logical. Keep journal supplementary files?
#' @param core Logical. If `TRUE`, keep only the core set: datasets whose
#'   organism group is named in the title, by a scientific name or by curation,
#'   excluding journal supplements, literature extracts and series with one DOI
#'   per item (sample, station, fossil site, specimen or file).
#' @param text Optional regular expression matched against titles and
#'   descriptions.
#' @return The filtered data frame.
#' @examples
#' x <- bd_search("fish")
#' marine_traits <- bd_filter(x, type = "traits", realm = "marine", supplements = FALSE)
#' @export
bd_filter <- function(x, type = NULL, realm = NULL, region = NULL, extent = NULL, access = NULL,
                      years = NULL, tier = NULL, supplements = TRUE, core = FALSE, text = NULL) {
  keep <- rep(TRUE, nrow(x))
  has_any <- function(col, wanted) {
    vals <- strsplit(ifelse(is.na(col), "", col), ";", fixed = TRUE)
    vapply(vals, function(v) any(v %in% wanted), logical(1))
  }
  if (!is.null(type)) keep <- keep & has_any(x$data_types, type)
  if (!is.null(realm)) keep <- keep & has_any(x$realms, realm)
  if (!is.null(region)) keep <- keep & has_any(x$regions, region)
  if (!is.null(extent)) keep <- keep & x$extent %in% extent
  if (!is.null(access)) keep <- keep & x$access_route %in% access
  if (!is.null(tier)) keep <- keep & x$tier %in% tier
  if (!is.null(years)) {
    if (length(years) != 2) stop("`years` must have length 2.", call. = FALSE)
    y <- as_num(x$year)
    keep <- keep & !is.na(y) & y >= years[1] & y <= years[2]
  }
  if (!supplements) keep <- keep & !x$supplement
  if (isTRUE(core)) keep <- keep & x$core
  if (!is.null(text)) keep <- keep & grepl(text, paste(x$title, x$description), ignore.case = TRUE)
  x[keep, , drop = FALSE]
}

#' Count catalogue entries by a column
#'
#' @param x A catalogue data frame.
#' @param by Column to count by; multi-valued columns ("groups", "data_types",
#'   "realms", "regions") are split at semicolons, so an entry counts once in
#'   each of its values.
#' @return A data frame with the values of `by` and the number of entries,
#'   largest first.
#' @examples
#' bd_count(bd_search("birds"), "data_types")
#' @export
bd_count <- function(x, by = "groups") {
  if (!by %in% names(x)) stop("Column `", by, "` not found.", call. = FALSE)
  v <- unlist(strsplit(ifelse(is.na(x[[by]]), "", as.character(x[[by]])), ";", fixed = TRUE))
  v <- v[nzchar(v)]
  tab <- sort(table(v), decreasing = TRUE)
  out <- data.frame(value = names(tab), entries = as.integer(tab), stringsAsFactors = FALSE)
  names(out)[1] <- by
  out
}
