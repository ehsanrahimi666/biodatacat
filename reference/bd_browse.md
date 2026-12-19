# Browse search results in a web browser

Writes the entries to a self-contained HTML page with a link for every
dataset, a box that filters the rows as you type and columns that sort
when their header is clicked, and opens it in the default browser.

## Usage

``` r
bd_browse(x, file = NULL, max = 2000, open = interactive())
```

## Arguments

- x:

  A data frame from
  [`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md),
  [`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
  or
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- file:

  Path of the HTML file; by default a temporary file.

- max:

  Maximum number of entries written (the first ones in the current
  order).

- open:

  Logical. Open the page in the browser.

## Value

The path of the HTML file, invisibly.

## Examples

``` r
f <- bd_browse(bd_search("bats", data = bd_catalogue()), open = FALSE)
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
file.exists(f)
#> [1] TRUE
```
