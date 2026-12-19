# Find catalogue entries by DOI

Looks up DOIs among the dataset DOIs of the catalogue, the DOIs of their
versions, copies and parts, and the DOIs of related articles, so that
the datasets of a published article can be found from the article's DOI.

## Usage

``` r
bd_doi(doi, data = bd_catalogue())
```

## Arguments

- doi:

  One or more DOIs, with or without a `https://doi.org/`, `doi.org/` or
  `doi:` prefix; DOIs are compared without regard to case.

- data:

  A catalogue data frame, by default
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

## Value

A data frame of the matching entries with `doi_query` (the DOI looked
up) and `doi_role` ("dataset", "version or part" or "related article")
added; an entry found by several DOIs appears once per DOI.

## Examples

``` r
cat <- bd_catalogue()
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
bd_doi(cat$doi[1], data = cat)
#>     entry_id         tier                                              title
#> 1 BDC-000033 A_repository Lists of seamounts and knolls in different formats
#>                                     link                    doi
#> 1 https://doi.org/10.1594/pangaea.757564 10.1594/pangaea.757564
#>                                                                                   member_dois
#> 1 10.1594/pangaea.757561;10.1594/pangaea.757562;10.1594/pangaea.757563;10.1594/pangaea.757564
#>          related_paper_dois repository year year_flag
#> 1 10.1016/j.dsr.2011.02.004    PANGAEA 2011        NA
#>                                            creators            groups
#> 1 Yesson, Chris; Clark, Malcolm R; Taylor, M et al. cnidarians;fishes
#>   group_basis          data_types realms extent regions licence_class
#> 1    subjects distribution_ranges marine global  Europe   CC BY (any)
#>    access_route supplement record_class  core  sources citations downloads
#> 1 open_download      FALSE      dataset FALSE datacite         2         0
#>   known_issue
#> 1        <NA>
#>                                                                                                                                                                                                                                                                                                                                                                                                        description
#> 1 Seamounts and knolls are 'undersea mountains', the former rising more than 1000 m from the sea floor. These features provide important habitats for aquatic predators, demersal deep-sea fish and benthic invertebrates. However most seamounts have not been surveyed and their numbers and locations are not well known. Previous efforts to locate and quantify seamounts have used relatively coarse bathyme
#>                doi_query doi_role
#> 1 10.1594/pangaea.757564  dataset
```
