# Order catalogue entries

Order catalogue entries

## Usage

``` r
bd_sort(
  x,
  by = c("rank", "newest", "oldest", "citations", "downloads", "title")
)
```

## Arguments

- x:

  A data frame from
  [`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md),
  [`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
  or
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- by:

  "rank" (rank, then citations and downloads, then newest; entries
  without a rank get one from their tier and record class), "newest",
  "oldest", "citations", "downloads" or "title". Entries without a year,
  citations or downloads come last.

## Value

`x` in the requested order.

## Examples

``` r
x <- bd_search("bats", data = bd_catalogue())
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
head(bd_sort(x, "newest")$year)
#> [1] 2026 2026 2026 2026 2026 2026
```
