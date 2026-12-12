#' Search the catalogue by taxon group, species or free text
#'
#' A query that names a taxon group (for example "birds", "bees", "fish" or
#' "plants") returns every dataset tagged with that group; [bd_groups()] lists
#' the names understood, some of which cover several groups ("vertebrates",
#' "animals"). A species listed there (for example "Danaus plexippus") is
#' searched in titles and descriptions. Any other query is matched literally,
#' ignoring case, against titles and descriptions (as a regular expression with
#' `regex = TRUE`).
#'
#' Results are ranked: 1, curated resources (web resources and library list);
#' 2, datasets that name the group in the title or through a scientific name;
#' 3, datasets that name it only in their subjects; 4, datasets of related
#' groups (for example multi-taxon datasets for birds, or pollinators for bees);
#' 5, journal supplementary files, literature extracts (tables, figures and
#' taxonomic treatments extracted from articles into the Biodiversity Literature
#' Repository) and series with one DOI per sample, station, fossil site,
#' specimen or file.
#' Within a rank, datasets with more citations and downloads, then newer
#' datasets, come first.
#'
#' @param query A single character string.
#' @param data A catalogue data frame, by default [bd_catalogue()].
#' @param related Logical. Also return datasets of related groups: broader
#'   groups that may contain the requested group, or narrower groups within it.
#' @param regex Logical. Match a free-text query as a regular expression
#'   instead of literally.
#' @return A data frame of matching entries with added `rank` and `match`
#'   columns.
#' @examples
#' birds <- bd_search("birds")
#' monarch <- bd_search("Danaus plexippus")
#' @export
bd_search <- function(query, data = bd_catalogue(), related = TRUE, regex = FALSE) {
  if (!is.character(query) || length(query) != 1L || !nzchar(trimws(query))) {
    stop("`query` must be a single non-empty character string.", call. = FALSE)
  }
  dict <- bd_groups()
  q <- tolower(trimws(query))
  row <- dict[tolower(dict$alias) == q, , drop = FALSE]
  text <- paste(data$title, data$description)
  if (nrow(row) > 0 && !is.na(row$pattern[1]) && nzchar(row$pattern[1])) {
    keep <- grepl(row$pattern[1], text, ignore.case = TRUE)
    match <- ifelse(keep, "text", NA_character_)
  } else if (nrow(row) > 0) {
    groups <- strsplit(ifelse(is.na(data$groups), "", data$groups), ";", fixed = TRUE)
    targets <- strsplit(row$group[1], "|", fixed = TRUE)[[1]]
    direct <- vapply(groups, function(g) any(targets %in% g), logical(1))
    rel <- if (related && !is.na(row$related[1]) && nzchar(row$related[1])) {
      strsplit(row$related[1], "|", fixed = TRUE)[[1]]
    } else {
      character(0)
    }
    via <- vapply(groups, function(g) any(g %in% rel), logical(1)) & !direct
    keep <- direct | via
    match <- ifelse(direct, "group", ifelse(via, "related group", NA_character_))
    if (!any(keep)) message("No datasets for '", query, "' in this catalogue release.")
  } else {
    keep <- if (regex) {
      grepl(query, text, ignore.case = TRUE, perl = TRUE)
    } else {
      grepl(tolower(trimws(query)), tolower(text), fixed = TRUE)
    }
    match <- ifelse(keep, "text", NA_character_)
  }
  out <- data[keep, , drop = FALSE]
  out$match <- match[keep]
  bd_rank(out)
}

#' Rank catalogue entries
#'
#' @param x A catalogue data frame with a `match` column.
#' @return `x` ordered by rank, with a `rank` column.
#' @keywords internal
#' @noRd
bd_rank <- function(x) {
  if (nrow(x) == 0) {
    x$rank <- integer(0)
    return(x)
  }
  basis <- if ("group_basis" %in% names(x)) x$group_basis else rep("", nrow(x))
  rank <- ifelse(x$tier %in% c("B_web", "L_library"), 1L,
          ifelse(x$supplement | x$record_class != "dataset", 5L,
          ifelse(x$match == "related group", 4L,
          ifelse(basis == "subjects", 3L, 2L))))
  use <- rowSums(cbind(as_num(x$citations), as_num(x$downloads)), na.rm = TRUE)
  year <- as_num(x$year)
  x$rank <- rank
  x[order(rank, -use, -ifelse(is.na(year), 0, year)), , drop = FALSE]
}
