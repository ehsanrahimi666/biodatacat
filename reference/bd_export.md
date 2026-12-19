# Export catalogue entries

Writes entries to a CSV or tab-separated file (UTF-8), or to a citation
file for reference managers (RIS or BibTeX, through
[`bd_cite()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_cite.md)).
The format is taken from the file extension unless given.

## Usage

``` r
bd_export(x, file, format = NULL)
```

## Arguments

- x:

  A data frame from
  [`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md),
  [`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
  or
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- file:

  Path of the file to write.

- format:

  "csv", "tsv", "ris" or "bibtex"; by default from the extension of
  `file` (".csv", ".tsv" or ".txt", ".ris", ".bib").

## Value

The path of the file, invisibly.

## Examples

``` r
f <- tempfile(fileext = ".csv")
bd_export(bd_search("orchids", data = bd_catalogue()), f)
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
```
