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
#'   "Pacific", "Indian Ocean", "Arctic Ocean", "Southern Ocean",
#'   "Mediterranean".
#' @param extent Extents to keep: "global", "multi-continent", "regional",
#'   "not stated" (curated resources may also be "continental" or "national").
#' @param access Access routes to keep, e.g. "open_download", "see link",
#'   "restricted", "conditions", "embargoed", "data_request".
#' @param years Numeric vector of length 2: first and last publication year.
#' @param tier Catalogue tiers to keep: "A_repository", "A_miner", "L_library",
#'   "B_web".
#' @param supplements Logical. Keep journal supplementary files?
#' @param core Logical. If `TRUE`, keep only the core set: datasets whose
#'   organism group is named in the title, by a scientific name or by curation,
#'   excluding journal supplements, literature extracts, series with one DOI
#'   per item (sample, station, site, specimen, object, file, month or taxon
#'   page), republished copies and machine-learning platform records.
#' @param text Optional regular expression matched against titles and
#'   descriptions; entries that match are kept.
#' @param exclude Optional regular expression matched against titles and
#'   descriptions; entries that match are dropped.
#' @param group Catalogue groups to keep (any of them), e.g. "birds",
#'   "vascular_plants"; see `unique(unlist(strsplit(bd_catalogue()$groups, ";")))`.
#' @param repository Repositories or hosts to keep, matched as regular
#'   expressions without regard to case (e.g. "zenodo|dryad").
#' @param licence Licence classes to keep: "CC0", "CC BY (any)",
#'   "CC BY-NC (any)", "OGL", "other", "not stated".
#' @param open_licence Logical. If `TRUE`, keep entries under CC0, CC BY or the
#'   Open Government Licence.
#' @param record_class Record classes to keep: "dataset", "literature extract",
#'   "single-sample series", "item series", "station series",
#'   "fossil site record", "republished copy", "machine-learning platform record".
#' @param creator Optional regular expression matched against the creators,
#'   e.g. a surname.
#' @param min_citations,min_downloads Minimum numbers of citations or downloads
#'   reported by DataCite.
#' @param has_doi Logical. If `TRUE`, keep entries with a DOI; if `FALSE`,
#'   entries without one.
#' @param known_issues Logical. If `FALSE`, drop entries with a documented data
#'   problem (column `known_issue`).
#' @return The filtered data frame.
#' @examples
#' x <- bd_search("fish", data = bd_catalogue())
#' marine_traits <- bd_filter(x, type = "traits", realm = "marine", supplements = FALSE)
#' recent_open <- bd_filter(x, years = c(2020, 2026), open_licence = TRUE, core = TRUE)
#' @export
bd_filter <- function(x, type = NULL, realm = NULL, region = NULL, extent = NULL, access = NULL,
                      years = NULL, tier = NULL, supplements = TRUE, core = FALSE, text = NULL,
                      exclude = NULL, group = NULL, repository = NULL, licence = NULL, open_licence = FALSE,
                      record_class = NULL, creator = NULL, min_citations = NULL, min_downloads = NULL,
                      has_doi = NULL, known_issues = TRUE) {
  if (!is.data.frame(x)) stop("`x` must be a data frame from bd_search(), bd_filter() or bd_catalogue().", call. = FALSE)
  values <- list(type = type, realm = realm, region = region, extent = extent, access = access, tier = tier,
                 text = text, exclude = exclude, group = group, repository = repository, licence = licence,
                 record_class = record_class, creator = creator)
  for (nm in names(values)) {
    v <- values[[nm]]
    if (!is.null(v) && (!is.character(v) || !length(v) || anyNA(v))) {
      stop("`", nm, "` must be NULL or a character vector without missing values.", call. = FALSE)
    }
  }
  flags <- list(supplements = supplements, core = core, open_licence = open_licence, known_issues = known_issues)
  for (nm in names(flags)) {
    if (!is.logical(flags[[nm]]) || length(flags[[nm]]) != 1L || is.na(flags[[nm]])) {
      stop("`", nm, "` must be TRUE or FALSE.", call. = FALSE)
    }
  }
  if (!is.null(has_doi) && (!is.logical(has_doi) || length(has_doi) != 1L || is.na(has_doi))) {
    stop("`has_doi` must be NULL, TRUE or FALSE.", call. = FALSE)
  }
  for (nm in c("min_citations", "min_downloads")) {
    v <- get(nm)
    if (!is.null(v) && (!is.numeric(v) || length(v) != 1L || is.na(v))) stop("`", nm, "` must be NULL or one number.", call. = FALSE)
  }
  if (!is.null(years) && (!is.numeric(years) || length(years) != 2L || anyNA(years))) {
    stop("`years` must be two numbers: the first and the last publication year.", call. = FALSE)
  }
  for (nm in c("text", "exclude", "repository", "creator")) {
    if (!is.null(values[[nm]])) check_regex(paste(values[[nm]], collapse = "|"), nm)
  }
  needed <- c(type = "data_types", realm = "realms", region = "regions", group = "groups", extent = "extent",
              access = "access_route", tier = "tier", licence = "licence_class", open_licence = "licence_class",
              record_class = "record_class", repository = "repository", creator = "creators", years = "year",
              min_citations = "citations", min_downloads = "downloads", has_doi = "doi", core = "core",
              text = "title", exclude = "title")
  used <- c(Filter(Negate(is.null), list(type = type, realm = realm, region = region, group = group, extent = extent,
                                         access = access, tier = tier, licence = licence, record_class = record_class,
                                         repository = repository, creator = creator, years = years,
                                         min_citations = min_citations, min_downloads = min_downloads,
                                         has_doi = has_doi, text = text, exclude = exclude)),
            if (open_licence) list(open_licence = TRUE), if (core) list(core = TRUE))
  check_columns(x, unique(unname(needed[names(used)])), "bd_filter()")
  n <- nrow(x)
  keep <- rep(TRUE, n)
  col <- function(name) if (name %in% names(x)) x[[name]] else rep(NA, n)
  has_any <- function(name, wanted) {
    v <- paste0(";", chr(col(name)), ";")
    out <- rep(FALSE, n)
    for (w in wanted) out <- out | grepl(paste0(";", w, ";"), v, fixed = TRUE)
    out
  }
  txt <- if (!is.null(text) || !is.null(exclude)) {
    paste(chr(col("title")), chr(col("description")), sep = " \n ")
  }
  if (!is.null(type)) keep <- keep & has_any("data_types", type)
  if (!is.null(realm)) keep <- keep & has_any("realms", realm)
  if (!is.null(region)) keep <- keep & has_any("regions", region)
  if (!is.null(group)) keep <- keep & has_any("groups", group)
  if (!is.null(extent)) keep <- keep & chr(col("extent")) %in% extent
  if (!is.null(access)) keep <- keep & chr(col("access_route")) %in% access
  if (!is.null(tier)) keep <- keep & chr(col("tier")) %in% tier
  if (!is.null(licence)) keep <- keep & chr(col("licence_class")) %in% licence
  if (open_licence) keep <- keep & chr(col("licence_class")) %in% c("CC0", "CC BY (any)", "OGL")
  if (!is.null(record_class)) keep <- keep & chr(col("record_class")) %in% record_class
  if (!is.null(repository)) {
    host <- paste(chr(col("repository")), chr(col("publisher")))
    keep <- keep & grepl(paste(repository, collapse = "|"), host, ignore.case = TRUE, perl = TRUE)
  }
  if (!is.null(creator)) keep <- keep & grepl(paste(creator, collapse = "|"), chr(col("creators")), ignore.case = TRUE, perl = TRUE)
  if (!is.null(years)) {
    y <- as_num(col("year"))
    keep <- keep & !is.na(y) & y >= min(years) & y <= max(years)
  }
  if (!is.null(min_citations)) keep <- keep & !is.na(as_num(col("citations"))) & as_num(col("citations")) >= min_citations
  if (!is.null(min_downloads)) keep <- keep & !is.na(as_num(col("downloads"))) & as_num(col("downloads")) >= min_downloads
  if (!is.null(has_doi)) {
    d <- nzchar(chr(col("doi")))
    keep <- keep & if (has_doi) d else !d
  }
  if (!known_issues) keep <- keep & !nzchar(chr(col("known_issue")))
  if (!supplements) keep <- keep & !(col("supplement") %in% TRUE)
  if (core) keep <- keep & (col("core") %in% TRUE)
  if (!is.null(text)) keep <- keep & grepl(paste(text, collapse = "|"), txt, ignore.case = TRUE, perl = TRUE)
  if (!is.null(exclude)) keep <- keep & !grepl(paste(exclude, collapse = "|"), txt, ignore.case = TRUE, perl = TRUE)
  out <- x[keep, , drop = FALSE]
  rownames(out) <- NULL
  out
}

#' Count catalogue entries by a column
#'
#' @param x A catalogue data frame.
#' @param by Column to count by; multi-valued columns ("groups", "data_types",
#'   "realms", "regions") are split at semicolons, so an entry counts once in
#'   each of its values. "decade" counts by decade of publication.
#' @return A data frame with the values of `by` and the number of entries,
#'   largest first (decades in time order).
#' @examples
#' bd_count(bd_search("birds", data = bd_catalogue()), "data_types")
#' @export
bd_count <- function(x, by = "groups") {
  if (!is.character(by) || length(by) != 1L || is.na(by)) stop("`by` must be one column name.", call. = FALSE)
  if (identical(by, "decade")) {
    check_columns(x, "year", "bd_count()")
    y <- as_num(x$year)
    d <- ifelse(is.na(y), "not stated", paste0(floor(y / 10) * 10, "s"))
    tab <- table(d)
    out <- data.frame(decade = names(tab), entries = as.integer(tab), stringsAsFactors = FALSE)
    first_year <- suppressWarnings(as.numeric(sub("s$", "", out$decade)))
    out <- out[order(is.na(first_year), first_year), , drop = FALSE]
    rownames(out) <- NULL
    return(out)
  }
  check_columns(x, by, "bd_count()")
  v <- unlist(strsplit(chr(x[[by]]), ";", fixed = TRUE))
  v <- trimws(v[nzchar(trimws(v))])
  tab <- sort(table(v), decreasing = TRUE)
  out <- data.frame(value = names(tab), entries = as.integer(tab), stringsAsFactors = FALSE)
  names(out)[1] <- by
  out
}

#' Summarise a set of catalogue entries
#'
#' Counts the entries of a search or of the whole catalogue by tier, taxon
#' group, data type, realm, continent or ocean, repository, decade, access
#' route and licence.
#'
#' @param x A data frame from [bd_search()], [bd_filter()] or [bd_catalogue()].
#' @param top Number of values shown for each column when printed (all
#'   decades are shown, in time order).
#' @return An object of class `bd_summary`: a list with the number of entries
#'   (`entries`), the number in the core set (`core`), the range of
#'   publication years (`years`, without years flagged as implausible in
#'   `year_flag`) and one count table per column (`tables`).
#' @examples
#' bd_summary(bd_search("amphibians", data = bd_catalogue()))
#' @export
bd_summary <- function(x, top = 8) {
  cols <- c("tier", "groups", "data_types", "realms", "regions", "repository", "decade", "access_route",
            "licence_class")
  if (!is.data.frame(x)) stop("`x` must be a data frame from bd_search(), bd_filter() or bd_catalogue().", call. = FALSE)
  cols <- cols[(cols == "decade" & "year" %in% names(x)) | cols %in% names(x)]
  tables <- lapply(cols, function(cn) bd_count(x, cn))
  names(tables) <- cols
  y <- as_num(x$year)
  if ("year_flag" %in% names(x)) y[nzchar(chr(x$year_flag))] <- NA
  structure(list(entries = nrow(x), core = if ("core" %in% names(x)) sum(x$core %in% TRUE) else NA_integer_,
                 years = if (any(!is.na(y))) range(y, na.rm = TRUE) else c(NA, NA), tables = tables, top = top),
            class = "bd_summary")
}

#' @export
print.bd_summary <- function(x, ...) {
  num <- function(v) format(v, big.mark = ",", trim = TRUE)
  cat(num(x$entries), " entries",
      if (!is.na(x$core)) paste0(" (", num(x$core), " in the core set)"),
      if (!anyNA(x$years)) paste0(", published ", x$years[1], "-", x$years[2]), "\n", sep = "")
  labels <- c(tier = "Tier", groups = "Taxon groups", data_types = "Data types", realms = "Realms",
              regions = "Continents and oceans", repository = "Repositories and hosts", decade = "Decades",
              access_route = "Access", licence_class = "Licences")
  for (nm in names(x$tables)) {
    t <- x$tables[[nm]]
    if (!nrow(t)) next
    if (nm != "decade") t <- utils::head(t, x$top)
    cat("\n", labels[[nm]], ": ", paste0(t[[1]], " (", num(t$entries), ")", collapse = ", "), "\n", sep = "")
  }
  invisible(x)
}
