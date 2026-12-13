# Search DataCite for datasets not yet in the catalogue

Queries the DataCite REST API for dataset and collection records whose
title, subjects or description contain the query, excludes the DataCite
clients that were excluded from the catalogue (GBIF, registries that
mint one DOI per specimen, strain or result table, and repositories of
other subjects; see `inst/extdata/excluded_clients.csv`), and drops
records already in the catalogue, such as datasets registered after a
catalogue release. Returned records have not been screened and are
flagged as such.

## Usage

``` r
bd_live(query, n = 100, data = bd_catalogue())
```

## Arguments

- query:

  Search words, e.g. "Danaus plexippus". A query with spaces is searched
  as a phrase.

- n:

  Maximum number of records to request (at most 1000).

- data:

  A catalogue data frame used to drop known records, by default
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

## Value

A data frame with `doi`, `title`, `year`, `publisher`, `client`, `link`
and `status` ("unchecked"). Records of GBIF node clients are dropped as
well.

## Examples

``` r
if (FALSE) { # \dontrun{
new <- bd_live("Danaus plexippus", n = 50)
} # }
```
