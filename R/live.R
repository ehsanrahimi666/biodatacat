#' Search DataCite and GBIF for datasets not in the catalogue
#'
#' Queries live sources for datasets that a catalogue release does not hold:
#'
#' * `"datacite"`: the DataCite REST API, for dataset and collection records
#'   whose title, subjects or description contain the query, without the
#'   DataCite clients that were excluded from the catalogue (GBIF, registries
#'   that mint one DOI per specimen, strain or result table, and repositories of
#'   other subjects; see `inst/extdata/excluded_clients.csv`). These include
#'   datasets registered after a catalogue release, datasets that its harvest
#'   queries did not reach and records that its selection rules left out.
#' * `"gbif"`: the GBIF dataset search, for occurrence, checklist, sampling-event
#'   and metadata datasets published through GBIF, which the catalogue lists
#'   only as one resource.
#'
#' Records already in the catalogue (by DOI) are dropped. Returned records have
#' not been screened and are flagged as "unchecked". Characters with a special
#' meaning in the DataCite query syntax are searched as written. If a source
#' cannot be reached, a warning is given and the records of the other source
#' are returned.
#'
#' @param query Search words, e.g. "Danaus plexippus". For DataCite, a query
#'   with spaces is searched as a phrase.
#' @param n Maximum number of records to request from each source (at most
#'   1000 for DataCite and 300 for GBIF).
#' @param data A catalogue data frame used to drop known records, by default
#'   [bd_catalogue()].
#' @param source One or both of "datacite" and "gbif".
#' @return A data frame with `source`, `doi`, `title`, `year`, `publisher`,
#'   `client` (the DataCite client or the GBIF dataset type), `link` and
#'   `status` ("unchecked").
#' @examples
#' \dontrun{
#' new <- bd_live("Danaus plexippus", n = 50)
#' gbif <- bd_live("Danaus plexippus", source = "gbif")
#' }
#' @export
bd_live <- function(query, n = 100, data = bd_catalogue(), source = "datacite") {
  if (!is.character(query) || length(query) != 1L || is.na(query) || !nzchar(trimws(query))) {
    stop("`query` must be a single non-empty character string.", call. = FALSE)
  }
  if (!is.numeric(n) || length(n) != 1L || is.na(n) || n < 1) stop("`n` must be a positive number.", call. = FALSE)
  source <- match.arg(source, c("datacite", "gbif"), several.ok = TRUE)
  check_columns(data, "doi", "bd_live()")
  fetch <- list(datacite = live_datacite, gbif = live_gbif)
  parts <- lapply(source, function(src) {
    tryCatch(fetch[[src]](query, n), error = function(e) {
      warning("No records from ", src, ": ", conditionMessage(e), call. = FALSE)
      live_empty()
    })
  })
  out <- do.call(rbind, parts)
  members <- if ("member_dois" %in% names(data)) chr(data$member_dois) else rep("", nrow(data))
  known <- tolower(trimws(unlist(strsplit(paste(members, chr(data$doi), sep = ";"), ";", fixed = TRUE))))
  out <- out[is.na(out$doi) | !out$doi %in% known, , drop = FALSE]
  rownames(out) <- NULL
  out
}

#' Read JSON from a web API, allowing slow responses
#' @noRd
get_json <- function(url, simplify = FALSE) {
  old <- options(timeout = max(300, getOption("timeout")))
  on.exit(options(old))
  tmp <- tempfile(fileext = ".json")
  on.exit(unlink(tmp), add = TRUE)
  utils::download.file(url, tmp, quiet = TRUE, mode = "wb")
  jsonlite::fromJSON(tmp, simplifyVector = simplify)
}

#' Escape characters with a special meaning in Lucene and Elasticsearch query strings
#' @noRd
lucene_escape <- function(s) gsub('([+\\-!(){}\\[\\]^"~*?:\\\\/&|<>=])', "\\\\\\1", s, perl = TRUE)

#' Empty result of a live search
#' @noRd
live_empty <- function() {
  data.frame(source = character(0), doi = character(0), title = character(0), year = integer(0),
             publisher = character(0), client = character(0), link = character(0), status = character(0),
             stringsAsFactors = FALSE)
}

#' DataCite part of bd_live()
#' @noRd
live_datacite <- function(query, n) {
  term <- lucene_escape(gsub("\\s+", " ", trimws(query)))
  if (grepl(" ", term)) term <- paste0('"', term, '"')
  clients <- utils::read.csv(system.file("extdata", "excluded_clients.csv", package = "biodatacat"),
                             stringsAsFactors = FALSE)
  prefixes <- sub("\\*$", "", clients$client_id[grepl("\\*$", clients$client_id)])
  excluded <- paste(clients$client_id[!grepl("\\*$", clients$client_id)], collapse = " OR ")
  q <- sprintf("(titles.title:(%1$s) OR subjects.subject:(%1$s) OR descriptions.description:(%1$s)) AND NOT client_id:(%2$s)",
               term, excluded)
  url <- paste0("https://api.datacite.org/dois?resource-type-id=dataset,collection&page%5Bsize%5D=",
                min(as.integer(n), 1000L), "&query=", utils::URLencode(q, reserved = TRUE))
  res <- get_json(url)
  recs <- res$data
  if (length(recs) == 0) return(live_empty())
  pick <- function(r) {
    a <- r$attributes
    pub <- a$publisher
    if (is.list(pub)) pub <- pub$name
    data.frame(source = "datacite", doi = tolower(a$doi),
               title = if (length(a$titles) && !is.null(a$titles[[1]]$title)) a$titles[[1]]$title else NA_character_,
               year = if (is.null(a$publicationYear)) NA_integer_ else as.integer(a$publicationYear),
               publisher = if (is.null(pub)) NA_character_ else pub,
               client = if (is.null(r$relationships$client$data$id)) NA_character_ else r$relationships$client$data$id,
               link = paste0("https://doi.org/", tolower(a$doi)), status = "unchecked", stringsAsFactors = FALSE)
  }
  out <- do.call(rbind, lapply(recs, pick))
  node <- if (length(prefixes)) {
    vapply(out$client, function(cl) any(startsWith(cl, prefixes)), logical(1)) & !is.na(out$client)
  } else {
    rep(FALSE, nrow(out))
  }
  out[!node, , drop = FALSE]
}

#' GBIF part of bd_live()
#' @noRd
live_gbif <- function(query, n) {
  url <- paste0("https://api.gbif.org/v1/dataset/search?limit=", min(as.integer(n), 300L), "&q=",
                utils::URLencode(trimws(query), reserved = TRUE))
  res <- get_json(url)
  recs <- res$results
  if (length(recs) == 0) return(live_empty())
  val <- function(r, k) if (is.null(r[[k]])) NA_character_ else as.character(r[[k]])
  out <- do.call(rbind, lapply(recs, function(r) {
    pub <- val(r, "publicationDate")
    data.frame(source = "gbif", doi = tolower(val(r, "doi")), title = val(r, "title"),
               year = suppressWarnings(as.integer(substr(pub, 1, 4))), publisher = val(r, "publishingOrganizationTitle"),
               client = tolower(val(r, "type")), link = paste0("https://www.gbif.org/dataset/", val(r, "key")),
               status = "unchecked", stringsAsFactors = FALSE)
  }))
  out
}
