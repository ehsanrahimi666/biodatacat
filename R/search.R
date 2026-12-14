#' Search the catalogue
#'
#' Finds datasets by taxon group, part of a group, topic, scientific name, DOI
#' or free text, and ranks them.
#'
#' A query is read in this order:
#'
#' * **Names listed by [bd_groups()]**. Group names (for example "birds",
#'   "bees", "fish", "plants", or "vertebrates" for several groups) return the
#'   datasets tagged with the group. Names of a part of a group (for example
#'   "seabirds", "bumblebees", "bats", "corals", "conifers" or "crops") return
#'   the datasets of the group whose title or description mentions that part
#'   (`narrow = FALSE` returns the whole group). Topics ("invasive species",
#'   "endangered species", "endemic species", "migratory species",
#'   "pollination", "fisheries", "aquaculture", "wildlife trade") are searched
#'   in all entries. The words are matched by patterns, so they can also match
#'   other meanings of a word; matches in the title are more reliable than
#'   matches in the description, which rank lower.
#' * **DOIs** (`10.` followed by a prefix and a suffix, with or without a
#'   `doi.org` address or `doi:`) return the entries with that DOI as dataset
#'   DOI, version or part, or as the DOI of a related article; see [bd_doi()].
#' * **Scientific names with `gbif = TRUE`**. A capitalised genus, species or
#'   subspecies name is resolved with the GBIF species API (an internet
#'   connection is needed). If GBIF matches it exactly, the name, its accepted
#'   name and its synonyms are searched as whole names, and with `related =
#'   TRUE` the datasets of the catalogue group of the taxon are added at a lower
#'   rank, because they may include it without naming it (see [bd_taxon()]).
#'   Without `gbif = TRUE`, or when GBIF finds no exact match, a scientific name
#'   is searched as free text.
#' * **Free text** follows a simple syntax: words must all appear (in any
#'   order and without regard to case; singular and plural forms are matched);
#'   `"quoted phrases"` must appear as written; `OR` (in capitals) between two
#'   terms accepts either; a term preceded by `-` must not appear; `*` at the
#'   end of a word matches any ending (`pollinat*`). With `regex = TRUE` the
#'   query is a Perl-compatible regular expression instead.
#'
#' Several queries can be given at once: `combine = "any"` returns the entries
#' found by any of them and `combine = "all"` those found by all of them (for
#' example `c("bees", "pesticide*")`).
#'
#' Results are ranked: 1, curated resources (web resources and the library
#' list), whatever the way they were found; 2, datasets that name the group in
#' the title or through a scientific name, and name, text and DOI matches in
#' the title; 3, datasets that name the group only in their subjects, and name
#' and text matches only in the description; 4, datasets of related groups
#' (broader or narrower groups, or the group of a searched taxon); 5, journal
#' supplementary files, literature extracts (tables, figures and taxonomic
#' treatments extracted from articles), series with one DOI per sample,
#' station, site, specimen, object, file, month or taxon page, copies of
#' datasets republished by another archive, and records of the machine-learning
#' platforms Hugging Face Hub, Kaggle and IEEE DataPort. Within a rank, datasets with more
#' citations and downloads, then newer datasets, come first; see [bd_sort()]
#' for other orders.
#'
#' @param query One or more character strings.
#' @param data A catalogue data frame, by default [bd_catalogue()]; it needs
#'   the columns `title`, `groups`, `tier`, `supplement` and `record_class` and
#'   the columns named in `fields`.
#' @param related Logical. Also return datasets of related groups: broader
#'   groups that may contain the requested group, narrower groups within it,
#'   or the group of a taxon resolved with GBIF.
#' @param narrow Logical. Narrow the names of a part of a group (such as
#'   "seabirds") to the datasets that mention that part; `FALSE` returns the
#'   whole group.
#' @param fields Columns searched by free text, names of parts of groups,
#'   topics and scientific names: by default `title` and `description`; use
#'   `"title"` alone for fewer, more precise results, or add others such as
#'   `creators` or `repository`.
#' @param combine With several queries, "any" or "all".
#' @param regex Logical. Read free-text queries as regular expressions.
#' @param gbif Logical. Resolve scientific names with the GBIF species API and
#'   search their synonyms too.
#' @param sort Order of the results: "rank" (default), "newest", "oldest",
#'   "citations", "downloads" or "title"; see [bd_sort()].
#' @return A data frame of matching entries with added `match` (how the entry
#'   was found: "group", "subgroup" (a part of a group named in the title or
#'   description), "related group", "species" (a scientific name resolved with
#'   GBIF, or a species listed by [bd_groups()]), "taxon group" (the group of a
#'   taxon resolved with GBIF), "text" or "DOI"), `in_title` (whether the name
#'   or text was found in the title) and `rank` columns, and a `query` column
#'   when several queries are given.
#' @references GBIF Secretariat (2023). GBIF Backbone Taxonomy. Checklist dataset
#'   \doi{10.15468/39omei}.
#' @examples
#' cat <- bd_catalogue()
#' birds <- bd_search("birds", data = cat)
#' seabirds <- bd_search("seabirds", data = cat)
#' bumblebee <- bd_search("Bombus terrestris", data = cat)
#' nets <- bd_search('"pollination network*" OR "plant-pollinator"', data = cat)
#' bees_pesticides <- bd_search(c("bees", "pesticide*"), combine = "all", data = cat)
#' @export
bd_search <- function(query, data = bd_catalogue(), related = TRUE, narrow = TRUE,
                      fields = c("title", "description"), combine = c("any", "all"),
                      regex = FALSE, gbif = FALSE, sort = "rank") {
  if (!is.character(query) || length(query) < 1L || anyNA(query) || !all(nzchar(trimws(query)))) {
    stop("`query` must be one or more non-empty character strings.", call. = FALSE)
  }
  if (!is.character(fields) || !length(fields)) stop("`fields` must name at least one column.", call. = FALSE)
  combine <- match.arg(combine)
  check_columns(data, unique(c("title", "groups", "tier", "supplement", "record_class", fields)), "bd_search()")
  idx <- search_index(data, fields)
  hits <- lapply(query, function(q) search_one(q, data, idx, related, narrow, regex, gbif))
  n <- nrow(data)
  if (length(hits) == 1L) {
    match <- hits[[1]]$match
    in_title <- hits[[1]]$in_title
    keep <- match != ""
  } else {
    found <- matrix(vapply(hits, function(h) h$match != "", logical(n)), nrow = n)
    keep <- if (combine == "any") rowSums(found) > 0 else rowSums(found) == length(query)
    order_of <- c("DOI", "group", "subgroup", "species", "text", "taxon group", "related group")
    match <- rep("", n)
    for (lab in rev(order_of)) for (h in hits) match[h$match == lab] <- lab
    in_title <- Reduce(`|`, lapply(hits, function(h) h$in_title & h$match != ""))
    which_q <- rep("", n)
    for (i in seq_along(query)) {
      f <- found[, i] & keep
      which_q[f] <- ifelse(nzchar(which_q[f]), paste(which_q[f], query[i], sep = "; "), query[i])
    }
  }
  if (!any(keep)) message("No datasets for ", paste0("'", query, "'", collapse = " / "), " in this catalogue release.")
  out <- data[keep, , drop = FALSE]
  out$match <- match[keep]
  out$in_title <- in_title[keep]
  if (length(query) > 1L) out$query <- which_q[keep]
  bd_sort(bd_rank(out), by = sort)
}

#' Stop with a clear message when columns are missing
#' @noRd
check_columns <- function(data, cols, fun) {
  miss <- setdiff(cols, names(data))
  if (length(miss)) {
    stop(fun, " needs the column(s) ", paste(miss, collapse = ", "), ", which the data do not have.", call. = FALSE)
  }
}

#' Stop with a clear message when a regular expression does not compile
#' @noRd
check_regex <- function(pattern, arg) {
  ok <- tryCatch({
    grepl(pattern, "", perl = TRUE)
    TRUE
  }, warning = function(w) conditionMessage(w), error = function(e) conditionMessage(e))
  if (!isTRUE(ok)) stop("`", arg, "` is not a valid regular expression: ", ok, call. = FALSE)
  invisible(TRUE)
}

#' Character vector with missing values as empty strings
#' @noRd
chr <- function(v) {
  v <- as.character(v)
  v[is.na(v)] <- ""
  v
}

#' Text searched by a query
#' @noRd
search_text <- function(data, fields) {
  if (!nrow(data)) return(character(0))
  parts <- lapply(fields, function(f) chr(data[[f]]))
  do.call(paste, c(parts, sep = " \n "))
}

#' Search index of a catalogue: text, lower-case text, titles and groups, kept for the last catalogue searched
#'
#' The index is reused only when the searched columns are identical to those it was built from.
#' @noRd
search_index <- function(data, fields) {
  cols <- unique(c(fields, "title", "groups"))
  key <- lapply(cols, function(cn) data[[cn]])
  idx <- .bd_cache$index
  if (!is.null(idx) && identical(idx$fields, fields) && identical(idx$key, key)) return(idx)
  text <- search_text(data, fields)
  idx <- list(fields = fields, key = key, text = text, low = tolower(text), title = chr(data$title),
              groups = if (nrow(data)) paste0(";", chr(data$groups), ";") else character(0))
  .bd_cache$index <- idx
  idx
}

#' Entries tagged with any of the groups
#' @noRd
in_groups <- function(idx, gs) {
  out <- rep(FALSE, length(idx$groups))
  for (g in gs) out <- out | grepl(paste0(";", g, ";"), idx$groups, fixed = TRUE)
  out
}

#' Regular-expression match on a subset of rows (others FALSE), with Unicode word characters
#' @noRd
grepl_on <- function(pattern, x, rows) {
  out <- rep(FALSE, length(x))
  if (any(rows)) out[rows] <- grepl(paste0("(*UCP)", pattern), x[rows], ignore.case = TRUE, perl = TRUE)
  out
}

#' Search one query
#'
#' @return A list with `match` (label or "") and `in_title` (logical), one value per catalogue row.
#' @noRd
search_one <- function(q, data, idx, related, narrow, regex, gbif) {
  n <- nrow(data)
  all_rows <- rep(TRUE, n)
  label <- function(keep, lab) ifelse(keep, lab, "")
  q <- trimws(q)
  if (regex) {
    check_regex(q, "query")
    hit <- grepl_on(q, idx$text, all_rows)
    return(list(match = label(hit, "text"), in_title = grepl_on(q, idx$title, hit)))
  }
  dict <- bd_groups()
  row <- dict[tolower(dict$alias) == tolower(q), , drop = FALSE]
  if (nrow(row) > 0) {
    row <- row[1, ]
    if (!is.na(row$pattern) && nzchar(row$pattern)) {
      hit <- grepl_on(row$pattern, idx$text, all_rows)
      return(list(match = label(hit, "species"), in_title = grepl_on(row$pattern, idx$title, hit)))
    }
    return(group_hits(row, idx, related, narrow))
  }
  if (is_doi(q)) {
    check_columns(data, "doi", "bd_search()")
    d <- doi_match(normalise_doi(q), data)
    return(list(match = label(d != "", "DOI"), in_title = d != ""))
  }
  if (gbif && looks_scientific(q)) {
    tx <- taxon_hits(q, idx, related)
    if (!is.null(tx)) return(tx)
  }
  pq <- parse_query(q)
  hit <- eval_query(pq, idx$text, idx$low)
  list(match = label(hit, "text"), in_title = hit & eval_query(pq, idx$title, any_term = TRUE, rows = hit))
}

#' Entries of a group, optionally narrowed by text
#' @noRd
group_hits <- function(row, idx, related, narrow) {
  n <- length(idx$groups)
  targets <- strsplit(row$group, "|", fixed = TRUE)[[1]]
  rel <- if (related && !is.na(row$related) && nzchar(row$related)) strsplit(row$related, "|", fixed = TRUE)[[1]] else character(0)
  all_entries <- identical(targets, "*")
  direct <- if (all_entries) rep(TRUE, n) else in_groups(idx, targets)
  via <- in_groups(idx, rel) & !direct
  pat <- if (!is.na(row$narrow)) row$narrow else ""
  narrowed <- nzchar(pat) && (narrow || all_entries)
  t_hit <- rep(FALSE, n)
  if (narrowed) {
    hit <- grepl_on(pat, idx$text, direct | via)
    direct <- direct & hit
    via <- via & hit
    t_hit <- grepl_on(pat, idx$title, hit)
  }
  match <- ifelse(direct, if (all_entries) "text" else if (narrowed) "subgroup" else "group",
                  ifelse(via, "related group", ""))
  list(match = match, in_title = t_hit & match != "")
}

#' Does a query look like a scientific name (genus, species or subspecies)?
#' @noRd
looks_scientific <- function(q) grepl("^[A-Z][a-z-]+( (x |\u00d7 )?[a-z-]{2,}){0,2}$", q)

#' Entries naming a taxon resolved exactly by GBIF, and entries of its group
#'
#' @return The search result, or NULL when GBIF finds no exact match (the query is then searched as text).
#' @noRd
taxon_hits <- function(q, idx, related) {
  tx <- tryCatch(bd_taxon(q), error = function(e) {
    message("The GBIF species API could not be reached (", conditionMessage(e), "); '", q, "' is searched as text.")
    NULL
  })
  if (is.null(tx)) return(NULL)
  if (!nrow(tx) || is.na(tx$match_type[1]) || tx$match_type[1] != "EXACT") {
    message("GBIF found no exact match for '", q, "'; it is searched as text.")
    return(NULL)
  }
  syn <- if (is.na(tx$synonyms[1])) character(0) else strsplit(tx$synonyms[1], "; ", fixed = TRUE)[[1]]
  names <- unique(c(q, tx$canonical_name[1], tx$accepted_name[1], syn))
  names <- names[!is.na(names) & nzchar(names)]
  grp <- tx$group[1]
  cand <- rep(FALSE, length(idx$low))
  for (nm in unique(tolower(sub(" .*", "", names)))) cand <- cand | grepl(nm, idx$low, fixed = TRUE)
  pat <- paste0("\\b(", paste(escape_regex(names), collapse = "|"), ")\\b")
  hit <- grepl_on(pat, idx$text, cand)
  in_title <- grepl_on(pat, idx$title, hit)
  of_group <- if (related && !is.na(grp)) in_groups(idx, grp) & !hit else rep(FALSE, length(hit))
  list(match = ifelse(hit, "species", ifelse(of_group, "taxon group", "")), in_title = in_title)
}

#' Escape regular-expression characters
#' @noRd
escape_regex <- function(x) gsub("([][{}()+*^$|\\\\?.])", "\\\\\\1", x)

#' Parse the free-text query syntax
#'
#' @return A list with `clauses` (a list of named character vectors of alternative regular expressions, all clauses
#'   required; names are literal stems used to skip rows) and `exclude` (regular expressions that must not match).
#' @noRd
parse_query <- function(q) {
  tokens <- regmatches(q, gregexpr('-?"[^"]+"|\\S+', q))[[1]]
  if (length(tokens) > 50) stop("The query has more than 50 terms; split it into several queries.", call. = FALSE)
  clauses <- list()
  exclude <- character(0)
  join_next <- FALSE
  for (tk in tokens) {
    if (tk == "OR") {
      join_next <- length(clauses) > 0
      next
    }
    neg <- startsWith(tk, "-") && nchar(tk) > 1
    if (neg) tk <- substring(tk, 2)
    rx <- term_regex(tk)
    if (is.null(rx)) next
    first <- strsplit(trimws(gsub('"', "", tk)), "\\s+")[[1]][1]
    names(rx) <- tolower(stem_of(sub("\\*+$", "", first)))
    if (neg) {
      exclude <- c(exclude, rx)
    } else if (join_next) {
      clauses[[length(clauses)]] <- c(clauses[[length(clauses)]], rx)
    } else {
      clauses[[length(clauses) + 1L]] <- rx
    }
    join_next <- FALSE
  }
  list(clauses = clauses, exclude = exclude)
}

#' Shortest literal part shared by the singular and plural forms of a word
#' @noRd
stem_of <- function(w) {
  n <- nchar(w)
  if (grepl("ies$", w, ignore.case = TRUE) && n > 4) return(substring(w, 1, n - 3))
  if (grepl("[^aeiou]y$", w, ignore.case = TRUE)) return(substring(w, 1, n - 1))
  if (grepl("es$", w, ignore.case = TRUE) && n > 3) return(substring(w, 1, n - 2))
  if (grepl("[^su]s$", w, ignore.case = TRUE) && n > 3) return(substring(w, 1, n - 1))
  w
}

#' Regular expression of a word with its singular and plural forms
#' @noRd
word_forms <- function(w) {
  e <- function(s) escape_regex(s)
  n <- nchar(w)
  if (grepl("ies$", w, ignore.case = TRUE) && n > 4) return(paste0(e(substring(w, 1, n - 3)), "(y|ies)"))
  if (grepl("[^aeiou]y$", w, ignore.case = TRUE)) return(paste0(e(substring(w, 1, n - 1)), "(y|ies)"))
  if (grepl("es$", w, ignore.case = TRUE) && n > 3) {
    return(paste0("(", e(substring(w, 1, n - 2)), "|", e(substring(w, 1, n - 1)), ")(s|es)?"))
  }
  if (grepl("[^su]s$", w, ignore.case = TRUE) && n > 3) return(paste0(e(substring(w, 1, n - 1)), "(s|es)?"))
  paste0(e(w), "(s|es)?")
}

#' Regular expression of one search term
#' @noRd
term_regex <- function(tk) {
  phrase <- grepl('^".*"$', tk)
  tk <- gsub('^"|"$', "", tk)
  if (!nzchar(trimws(tk))) return(NULL)
  words <- strsplit(trimws(tk), "\\s+")[[1]]
  one <- function(w, last) {
    wild <- endsWith(w, "*")
    w <- sub("\\*+$", "", w)
    if (!nzchar(w)) return(if (wild) "\\w+" else NULL)
    if (wild) return(paste0(escape_regex(w), "\\w*"))
    if (!last) return(escape_regex(w))
    word_forms(w)
  }
  parts <- unlist(lapply(seq_along(words), function(i) one(words[i], i == length(words))))
  if (!length(parts)) return(NULL)
  body <- paste(parts, collapse = if (phrase) "[\\s-]+" else "\\s+")
  paste0("(?<![\\w])", body, "(?![\\w])")
}

#' Evaluate a parsed query
#'
#' @param low Lower-case copy of `text`, used to skip rows that cannot match (each term's first word must occur).
#' @param any_term With `TRUE`, an entry passes if any required clause matches (used to tell title matches).
#' @param rows Rows to evaluate (others are FALSE).
#' @noRd
eval_query <- function(pq, text, low = NULL, any_term = FALSE, rows = NULL) {
  n <- length(text)
  if (is.null(rows)) rows <- rep(TRUE, n)
  if (!length(pq$clauses) || !n) return(rep(FALSE, n))
  cand <- rows
  if (!is.null(low) && !any_term) {
    for (alts in pq$clauses) {
      stems <- names(alts)
      if (any(is.na(stems) | !nzchar(stems))) next
      ok <- rep(FALSE, n)
      for (st in unique(stems)) ok <- ok | grepl(st, low, fixed = TRUE)
      cand <- cand & ok
    }
  }
  m <- matrix(vapply(pq$clauses, function(alts) grepl_on(paste0("(", paste(alts, collapse = ")|("), ")"), text, cand),
                     logical(n)), nrow = n)
  keep <- if (any_term) rowSums(m) > 0 else rowSums(m) == ncol(m)
  for (ex in pq$exclude) keep <- keep & !grepl_on(ex, text, keep)
  keep
}

#' Rank catalogue entries
#'
#' @param x A catalogue data frame with `match` and `in_title` columns.
#' @return `x` with a `rank` column.
#' @noRd
bd_rank <- function(x) {
  if (nrow(x) == 0) {
    x$rank <- integer(0)
    return(x)
  }
  basis <- if ("group_basis" %in% names(x)) chr(x$group_basis) else rep("", nrow(x))
  in_title <- if ("in_title" %in% names(x)) x$in_title else rep(TRUE, nrow(x))
  textlike <- x$match %in% c("species", "text", "subgroup")
  x$rank <- ifelse(x$tier %in% c("B_web", "L_library"), 1L,
            ifelse(x$supplement %in% TRUE | chr(x$record_class) != "dataset", 5L,
            ifelse(x$match %in% c("related group", "taxon group"), 4L,
            ifelse((x$match == "group" & basis == "subjects" & !in_title) | (textlike & !in_title), 3L, 2L))))
  x
}

#' Order catalogue entries
#'
#' @param x A data frame from [bd_search()], [bd_filter()] or [bd_catalogue()].
#' @param by "rank" (rank, then citations and downloads, then newest; entries
#'   without a rank get one from their tier and record class), "newest",
#'   "oldest", "citations", "downloads" or "title". Entries without a year,
#'   citations or downloads come last.
#' @return `x` in the requested order.
#' @examples
#' x <- bd_search("bats", data = bd_catalogue())
#' head(bd_sort(x, "newest")$year)
#' @export
bd_sort <- function(x, by = c("rank", "newest", "oldest", "citations", "downloads", "title")) {
  by <- match.arg(by)
  if (nrow(x) == 0) return(x)
  col <- function(name) if (name %in% names(x)) x[[name]] else rep(NA, nrow(x))
  year <- as_num(col("year"))
  use <- rowSums(cbind(as_num(col("citations")), as_num(col("downloads"))), na.rm = TRUE)
  ord <- switch(by,
    rank = {
      r <- if ("rank" %in% names(x)) x$rank else ifelse(col("tier") %in% c("B_web", "L_library"), 1L,
                                                        ifelse(col("supplement") %in% TRUE | chr(col("record_class")) != "dataset", 5L, 2L))
      order(r, -use, -ifelse(is.na(year), 0, year))
    },
    newest = order(-ifelse(is.na(year), -Inf, year), -use),
    oldest = order(ifelse(is.na(year), Inf, year), -use),
    citations = order(-ifelse(is.na(as_num(col("citations"))), -1, as_num(col("citations"))), -use),
    downloads = order(-ifelse(is.na(as_num(col("downloads"))), -1, as_num(col("downloads"))), -use),
    title = order(tolower(chr(col("title")))))
  out <- x[ord, , drop = FALSE]
  rownames(out) <- NULL
  out
}
