#' Search DataCite for datasets not yet in the catalogue
#'
#' Queries the DataCite REST API for dataset and collection records whose title, subjects or
#' description contain the query, excludes the DataCite clients that were
#' excluded from the catalogue (GBIF, registries that mint one DOI per specimen,
#' strain or result table, and repositories of other subjects; see
#' `inst/extdata/excluded_clients.csv`), and drops records already in the
#' catalogue, such as datasets registered after a catalogue release. Returned
#' records have not been screened and are flagged as such.
#'
#' @param query Search words, e.g. "Danaus plexippus". A query with spaces is
#'   searched as a phrase.
#' @param n Maximum number of records to request (at most 1000).
#' @param data A catalogue data frame used to drop known records, by default
#'   [bd_catalogue()].
#' @return A data frame with `doi`, `title`, `year`, `publisher`, `client`,
#'   `link` and `status` ("unchecked"). Records of GBIF node clients are
#'   dropped as well.
#' @examples
#' \dontrun{
#' new <- bd_live("Danaus plexippus", n = 50)
#' }
#' @export
bd_live <- function(query, n = 100, data = bd_catalogue()) {
  if (!is.character(query) || length(query) != 1L || !nzchar(trimws(query))) {
    stop("`query` must be a single non-empty character string.", call. = FALSE)
  }
  term <- if (grepl(" ", trimws(query))) paste0('"', trimws(query), '"') else trimws(query)
  clients <- utils::read.csv(system.file("extdata", "excluded_clients.csv", package = "biodatacat"),
                             stringsAsFactors = FALSE)
  prefixes <- sub("\\*$", "", clients$client_id[grepl("\\*$", clients$client_id)])
  excluded <- paste(clients$client_id[!grepl("\\*$", clients$client_id)], collapse = " OR ")
  q <- sprintf("(titles.title:(%1$s) OR subjects.subject:(%1$s) OR descriptions.description:(%1$s)) AND NOT client_id:(%2$s)", term, excluded)
  url <- paste0("https://api.datacite.org/dois?resource-type-id=dataset,collection&page%5Bsize%5D=",
                min(as.integer(n), 1000L), "&query=", utils::URLencode(q, reserved = TRUE))
  res <- jsonlite::fromJSON(url, simplifyVector = FALSE)
  recs <- res$data
  empty <- data.frame(doi = character(0), title = character(0), year = integer(0),
                      publisher = character(0), client = character(0), link = character(0),
                      status = character(0))
  if (length(recs) == 0) return(empty)
  pick <- function(r) {
    a <- r$attributes
    pub <- a$publisher
    if (is.list(pub)) pub <- pub$name
    data.frame(doi = tolower(a$doi),
               title = if (length(a$titles)) a$titles[[1]]$title else NA_character_,
               year = if (is.null(a$publicationYear)) NA_integer_ else as.integer(a$publicationYear),
               publisher = if (is.null(pub)) NA_character_ else pub,
               client = if (is.null(r$relationships$client$data$id)) NA_character_ else r$relationships$client$data$id,
               link = paste0("https://doi.org/", tolower(a$doi)),
               status = "unchecked")
  }
  out <- do.call(rbind, lapply(recs, pick))
  known <- tolower(unlist(strsplit(paste(data$member_dois, data$doi, sep = ";"), ";", fixed = TRUE)))
  node <- if (length(prefixes)) {
    vapply(out$client, function(cl) any(startsWith(cl, prefixes)), logical(1)) & !is.na(out$client)
  } else {
    rep(FALSE, nrow(out))
  }
  out[!out$doi %in% known & !node, , drop = FALSE]
}
