# Search the catalogue in an interactive app

Starts a Shiny app in the browser: type a group name, a scientific name,
a DOI or free text (with the syntax of
[`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md)),
narrow the results with the filters, open the datasets, and download the
results as CSV or as citation records (RIS or BibTeX). Scientific names
can be resolved with the GBIF species API to add their synonyms
(internet connection needed). The app uses the cached catalogue release
(see
[`bd_download()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_download.md))
or, without one, the example subset. Needs the shiny package.

## Usage

``` r
bd_app(data = bd_catalogue(), launch = interactive(), ...)
```

## Arguments

- data:

  A catalogue data frame, by default
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- launch:

  Logical. Start the app; with `FALSE`, the app object is returned
  without starting it.

- ...:

  Further arguments passed to
  [`shiny::runApp()`](https://rdrr.io/pkg/shiny/man/runApp.html).

## Value

The app object (invisibly when started).

## Examples

``` r
if (FALSE) { # \dontrun{
bd_app()
} # }
```
