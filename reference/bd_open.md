# Open the links of catalogue entries

Opens the dataset links (DOI addresses or web pages) of selected entries
in the default browser.

## Usage

``` r
bd_open(x, rows = 1, max = 10)
```

## Arguments

- x:

  A data frame from
  [`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md),
  [`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
  or
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- rows:

  Row numbers of the entries to open.

- max:

  Maximum number of pages opened at once.

## Value

The links, invisibly.

## Examples

``` r
if (FALSE) { # \dontrun{
bd_open(bd_search("bats"), rows = 1:3)
} # }
```
