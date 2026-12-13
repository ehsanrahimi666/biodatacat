# Getting started with biodatacat

biodatacat searches a catalogue of datasets about living organisms. Each
row of the catalogue is one dataset (versions, copies and parts of a
dataset are merged into one entry) with a persistent link and basic
metadata. This vignette shows a search from start to finish.

## The catalogue

The full catalogue is a release on Zenodo.
[`bd_releases()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_releases.md)
lists the releases with their DOI, size and checksum, and
[`bd_download()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_download.md)
downloads one into the user cache:

``` r

library(biodatacat)
bd_releases()
bd_download()        # once per release
catalogue <- bd_catalogue()
```

The examples below run on the subset shipped with the package, which
[`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md)
reads when no release has been downloaded.

``` r

library(biodatacat)
catalogue <- bd_catalogue()
dim(catalogue)
#> [1] 5654   27
bd_count(catalogue, by = "tier")
#>           tier entries
#> 1 A_repository    4985
#> 2      A_miner     418
#> 3        B_web     233
#> 4    L_library      18
```

Entries come from four sources (`tier`):

- `A_repository`: dataset records of repositories registered with
  DataCite, such as Zenodo, Dryad, PANGAEA and figshare;
- `A_miner`: datasets found by the scidata_miner pipeline in data
  journals, articles with data statements, Dryad, Zenodo, DataCite and
  the Hugging Face Hub;
- `L_library`: a library of global ecology datasets;
- `B_web`: databases, atlases and monitoring programmes that publish
  data on their own websites.

Three columns qualify an entry. `group_basis` says how its taxon groups
were assigned (title, scientific name, curation or subject keywords).
`record_class` separates datasets from literature extracts (tables,
figures and treatments extracted from articles) and from series with one
DOI per item (a wood sample, station, fossil site, specimen or file).
`core` is `TRUE` for datasets whose group is named in the title, by a
scientific name or through curation, other than journal supplements and
the extracts and series above. `known_issue` names documented data
problems of a dataset, such as misplaced coordinates.

## Searching by group, species or text

[`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md)
recognises the group names listed by
[`bd_groups()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_groups.md),
in common or scientific form:

``` r

head(bd_groups(), 4)
#>      alias   group     related pattern
#> 1  mammals mammals multi_taxon    <NA>
#> 2   mammal mammals multi_taxon    <NA>
#> 3 mammalia mammals multi_taxon    <NA>
#> 4  rodents mammals multi_taxon    <NA>
fish <- bd_search("fishes")
table(fish$match)
#> 
#>         group related group 
#>           390           323
```

With `related = TRUE` (the default), a search also returns datasets of
broader and related groups, ranked after the datasets of the group
itself. Any query that is not a group name is matched as text against
titles and descriptions, so species names work directly:

``` r

bd_search("Apis mellifera")[, c("title", "tier", "year")] |>
  transform(title = short(title)) |>
  head(5)
#>                                                             title         tier
#> 1289 Data from: Neonicotinoids and ectoparasitic mites synergi... A_repository
#> 3463 Agricultural intensification impairs behavioral abilities... A_repository
#> 2524 Data from: Honey bees are the most abundant visitors to A... A_repository
#> 2813 Data from: Quantifying the impact of crop coverings on ho... A_repository
#> 941  Data from: Honey bee (Apis mellifera) sociability and nes... A_repository
#>      year
#> 1289 2019
#> 3463 2025
#> 2524 2022
#> 2813 2023
#> 941  2018
```

## Narrowing the results

[`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
keeps the entries that meet every condition given:

``` r

marine <- bd_filter(fish, realm = "marine", core = TRUE)
nrow(marine)
#> [1] 150
recent <- bd_filter(marine, years = c(2015, 2026))
bd_count(recent, by = "data_types")
#>              data_types entries
#> 1  abundance_monitoring      38
#> 2          interactions      21
#> 3   distribution_ranges      18
#> 4  physiology_behaviour      17
#> 5                traits      15
#> 6               genetic      11
#> 7          images_sound      11
#> 8          unclassified       9
#> 9     movement_tracking       6
#> 10  pathogens_parasites       4
#> 11  checklists_taxonomy       2
#> 12            phylogeny       1
```

The filters are `type` (data types), `realm`, `region` (continents and
oceans), `extent`, `access` (access routes, such as “open_download” or
“data_request”), `years`, `tier`, `supplements`, `core` and `text` (a
regular expression on titles and descriptions).

## Exporting citations

[`bd_cite()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_cite.md)
writes one RIS or BibTeX record per entry:

``` r

ris <- bd_cite(head(recent, 2), format = "ris")
cat(head(ris, 12), sep = "\n")
#> TY  - DATA
#> TI  - Underwater Species Dataset (NR) from Video: Seals, Dolphins, Sea Turtles, Octopus, Seahorse, Sharks, Whales
#> AU  - P, Naveen
#> PY  - 2024
#> PB  - Mendeley Data
#> DO  - 10.17632/4tp83br92z
#> UR  - https://doi.org/10.17632/4tp83br92z
#> ER  - 
#> TY  - DATA
#> TI  - Shark captures near west-central Florida by Coastal Marine Education and Research Academy
#> AU  - Mullins, Lindsay
#> PY  - 2022
```

With `file = "fish.ris"` the records are written to a file that EndNote,
Zotero and Mendeley import.

## Datasets published after a release

[`bd_live()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_live.md)
queries the DataCite REST API for dataset records that match a query,
drops those already in the catalogue and those of excluded clients, and
returns the rest. These records have not been screened for scope.

``` r

new <- bd_live("Danaus plexippus", n = 100)
```
