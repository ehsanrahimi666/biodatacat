# Taxon group names understood by the search

Common and scientific group names (aliases) mapped to the catalogue's
groups (several groups separated by "\|" for names such as
"vertebrates"), with the related groups included when `related = TRUE`
in
[`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md),
and text patterns for species.

## Usage

``` r
bd_groups()
```

## Value

A data frame with columns `alias`, `group`, `related` and `pattern`.

## Examples

``` r
head(bd_groups())
#>      alias   group     related pattern
#> 1  mammals mammals multi_taxon    <NA>
#> 2   mammal mammals multi_taxon    <NA>
#> 3 mammalia mammals multi_taxon    <NA>
#> 4  rodents mammals multi_taxon    <NA>
#> 5     bats mammals multi_taxon    <NA>
#> 6 primates mammals multi_taxon    <NA>
```
