#' Browse search results in a web browser
#'
#' Writes the entries to a self-contained HTML page with a link for every
#' dataset, a box that filters the rows as you type and columns that sort when
#' their header is clicked, and opens it in the default browser.
#'
#' @param x A data frame from [bd_search()], [bd_filter()] or [bd_catalogue()].
#' @param file Path of the HTML file; by default a temporary file.
#' @param max Maximum number of entries written (the first ones in the current
#'   order).
#' @param open Logical. Open the page in the browser.
#' @return The path of the HTML file, invisibly.
#' @examples
#' f <- bd_browse(bd_search("bats", data = bd_catalogue()), open = FALSE)
#' file.exists(f)
#' @export
bd_browse <- function(x, file = NULL, max = 2000, open = interactive()) {
  if (is.null(file)) file <- tempfile("biodatacat_", fileext = ".html")
  shown <- utils::head(x, max)
  esc <- function(s) {
    s <- ifelse(is.na(s), "", as.character(s))
    s <- gsub("&", "&amp;", s, fixed = TRUE)
    s <- gsub("<", "&lt;", s, fixed = TRUE)
    s <- gsub(">", "&gt;", s, fixed = TRUE)
    gsub("\"", "&quot;", s, fixed = TRUE)
  }
  col <- function(name) if (name %in% names(shown)) shown[[name]] else rep(NA, nrow(shown))
  link <- ifelse(grepl("^https?://", col("link")), col("link"), "")
  title <- ifelse(nzchar(link), paste0('<a href="', esc(link), '" target="_blank" rel="noopener">', esc(col("title")), "</a>"),
                  esc(col("title")))
  cells <- cbind(title, esc(col("year")), esc(gsub(";", ", ", col("groups"))), esc(gsub(";", ", ", col("data_types"))),
                 esc(gsub(";", ", ", col("realms"))), esc(gsub(";", ", ", col("regions"))), esc(col("repository")),
                 esc(col("access_route")), esc(col("licence_class")), ifelse(col("core") %in% TRUE, "yes", ""))
  head <- c("Title", "Year", "Groups", "Data types", "Realms", "Continents and oceans", "Repository or host",
            "Access", "Licence", "Core")
  rows <- apply(cells, 1, function(r) paste0("<tr>", paste0("<td>", r, "</td>", collapse = ""), "</tr>"))
  note <- if (nrow(x) > max) paste0(" (the first ", format(max, big.mark = ","), " of ", format(nrow(x), big.mark = ","), ")") else ""
  html <- c("<!DOCTYPE html>", "<html lang=\"en\"><head><meta charset=\"utf-8\">",
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
            "<title>biodatacat search results</title>",
            "<style>",
            "body{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;margin:1.5rem;color:#222;}",
            "h1{font-size:1.25rem;margin:0 0 .5rem 0;} p{margin:.25rem 0 1rem 0;color:#555;}",
            "input{width:100%;max-width:32rem;padding:.45rem .6rem;font-size:1rem;border:1px solid #bbb;border-radius:4px;}",
            "table{border-collapse:collapse;width:100%;margin-top:1rem;font-size:.88rem;}",
            "th{position:sticky;top:0;background:#3D405B;color:#fff;text-align:left;padding:.45rem;cursor:pointer;}",
            "td{border-bottom:1px solid #e4e4e4;padding:.4rem;vertical-align:top;}",
            "tr:nth-child(even) td{background:#f7f7f9;} a{color:#3D5A80;}",
            "</style></head><body>",
            paste0("<h1>Catalogue entries", note, "</h1>"),
            paste0("<p>", format(nrow(shown), big.mark = ","), " entries. Type to filter the rows; click a column header to sort.</p>"),
            "<input id=\"q\" type=\"search\" placeholder=\"Filter rows\" oninput=\"filt()\">",
            "<table id=\"t\"><thead><tr>", paste0("<th onclick=\"srt(", seq_along(head) - 1, ")\">", head, "</th>", collapse = ""),
            "</tr></thead><tbody>", rows, "</tbody></table>",
            "<script>",
            "function filt(){var q=document.getElementById('q').value.toLowerCase();",
            "document.querySelectorAll('#t tbody tr').forEach(function(r){r.style.display=r.textContent.toLowerCase().indexOf(q)>-1?'':'none';});}",
            "var dir={};function srt(c){var b=document.querySelector('#t tbody');var rs=Array.from(b.rows);dir[c]=!dir[c];",
            "rs.sort(function(a,e){var x=a.cells[c].textContent,y=e.cells[c].textContent;var nx=parseFloat(x),ny=parseFloat(y);",
            "var r=(!isNaN(nx)&&!isNaN(ny))?nx-ny:x.localeCompare(y);return dir[c]?r:-r;});rs.forEach(function(r){b.appendChild(r);});}",
            "</script></body></html>")
  writeLines(enc2utf8(html), file, useBytes = TRUE)
  if (open) utils::browseURL(file)
  invisible(file)
}

#' Open the links of catalogue entries
#'
#' Opens the dataset links (DOI addresses or web pages) of selected entries in
#' the default browser.
#'
#' @param x A data frame from [bd_search()], [bd_filter()] or [bd_catalogue()].
#' @param rows Row numbers of the entries to open.
#' @param max Maximum number of pages opened at once.
#' @return The links, invisibly.
#' @examples
#' \dontrun{
#' bd_open(bd_search("bats"), rows = 1:3)
#' }
#' @export
bd_open <- function(x, rows = 1, max = 10) {
  rows <- rows[rows >= 1 & rows <= nrow(x)]
  if (length(rows) > max) stop("Asked to open ", length(rows), " pages; raise `max` to open more than ", max, ".", call. = FALSE)
  links <- x$link[rows]
  links <- links[!is.na(links) & grepl("^https?://", links)]
  for (l in links) utils::browseURL(l)
  invisible(links)
}

#' Export catalogue entries
#'
#' Writes entries to a CSV or tab-separated file (UTF-8), or to a citation file
#' for reference managers (RIS or BibTeX, through [bd_cite()]). The format is
#' taken from the file extension unless given.
#'
#' @param x A data frame from [bd_search()], [bd_filter()] or [bd_catalogue()].
#' @param file Path of the file to write.
#' @param format "csv", "tsv", "ris" or "bibtex"; by default from the extension
#'   of `file` (".csv", ".tsv" or ".txt", ".ris", ".bib").
#' @return The path of the file, invisibly.
#' @examples
#' f <- tempfile(fileext = ".csv")
#' bd_export(bd_search("orchids", data = bd_catalogue()), f)
#' @export
bd_export <- function(x, file, format = NULL) {
  if (is.null(format)) {
    ext <- tolower(tools::file_ext(file))
    format <- switch(ext, csv = "csv", tsv = "tsv", txt = "tsv", ris = "ris", bib = "bibtex",
                     stop("Give `format`: the extension of `file` is not .csv, .tsv, .txt, .ris or .bib.", call. = FALSE))
  }
  format <- match.arg(format, c("csv", "tsv", "ris", "bibtex"))
  if (format %in% c("ris", "bibtex")) {
    bd_cite(x, format = format, file = file)
  } else {
    utils::write.table(x, file, sep = if (format == "csv") "," else "\t", row.names = FALSE, na = "",
                       qmethod = "double", fileEncoding = "UTF-8")
  }
  invisible(file)
}
