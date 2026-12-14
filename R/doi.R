#' Find catalogue entries by DOI
#'
#' Looks up DOIs among the dataset DOIs of the catalogue, the DOIs of their
#' versions, copies and parts, and the DOIs of related articles, so that the
#' datasets of a published article can be found from the article's DOI.
#'
#' @param doi One or more DOIs, with or without a `https://doi.org/`,
#'   `doi.org/` or `doi:` prefix; DOIs are compared without regard to case.
#' @param data A catalogue data frame, by default [bd_catalogue()].
#' @return A data frame of the matching entries with `doi_query` (the DOI
#'   looked up) and `doi_role` ("dataset", "version or part" or "related
#'   article") added; an entry found by several DOIs appears once per DOI.
#' @examples
#' cat <- bd_catalogue()
#' bd_doi(cat$doi[1], data = cat)
#' @export
bd_doi <- function(doi, data = bd_catalogue()) {
  if (!is.character(doi) || length(doi) < 1L || anyNA(doi)) stop("`doi` must be one or more DOIs.", call. = FALSE)
  bad <- doi[!is_doi(doi)]
  if (length(bad)) stop("Not a DOI: ", paste0("'", bad, "'", collapse = ", "), call. = FALSE)
  check_columns(data, "doi", "bd_doi()")
  parts <- lapply(unique(normalise_doi(doi)), function(d) {
    role <- doi_match(d, data)
    keep <- role != ""
    if (!any(keep)) return(NULL)
    out <- data[keep, , drop = FALSE]
    out$doi_query <- d
    out$doi_role <- c(doi = "dataset", member = "version or part", article = "related article")[role[keep]]
    out
  })
  parts <- parts[!vapply(parts, is.null, logical(1))]
  if (!length(parts)) {
    message("None of the DOIs is in this catalogue release.")
    out <- data[0, , drop = FALSE]
    out$doi_query <- character(0)
    out$doi_role <- character(0)
    return(out)
  }
  out <- do.call(rbind, parts)
  rownames(out) <- NULL
  out
}

#' Is a string a DOI?
#' @noRd
is_doi <- function(q) grepl("^10\\.[0-9]{4,9}/\\S+$", normalise_doi(q))

#' DOI without prefix, URL encoding or trailing punctuation, in lower case
#' @noRd
normalise_doi <- function(x) {
  x <- trimws(x)
  x <- sub("^(https?://)?(dx\\.)?doi\\.org/|^doi:\\s*", "", x, ignore.case = TRUE)
  enc <- grepl("%[0-9A-Fa-f]{2}", x)
  x[enc] <- vapply(x[enc], utils::URLdecode, character(1), USE.NAMES = FALSE)
  tolower(sub("[.,;:]+$", "", x))
}

#' Role of a DOI in each catalogue entry: "doi", "member", "article" or ""
#' @noRd
doi_match <- function(d, data) {
  in_list <- function(col) {
    out <- rep(FALSE, nrow(data))
    if (!col %in% names(data)) return(out)
    v <- tolower(chr(data[[col]]))
    cand <- which(grepl(d, v, fixed = TRUE))
    if (length(cand)) {
      out[cand] <- vapply(strsplit(tolower(v[cand]), ";", fixed = TRUE), function(s) d %in% trimws(s), logical(1))
    }
    out
  }
  own <- tolower(chr(data$doi)) == d
  ifelse(own, "doi", ifelse(in_list("member_dois"), "member", ifelse(in_list("related_paper_dois"), "article", "")))
}
