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
#> [1] 5655   27
bd_count(catalogue, by = "tier")
#>           tier entries
#> 1 A_repository    4994
#> 2      A_miner     414
#> 3        B_web     229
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
figures and treatments extracted from articles), from series with one
DOI per item (a wood sample, station, site, specimen, object, file,
month or taxon page), from copies of agency datasets republished by
another archive and from records of the machine-learning platforms
Hugging Face Hub, Kaggle and IEEE DataPort. `core` is `TRUE` for
datasets whose group is named in the title, by a scientific name or
through curation, other than journal supplements and the classes above.
`known_issue` names documented data problems of a dataset, such as
misplaced coordinates.

## Searching by group

[`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md)
recognises the names listed by
[`bd_groups()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_groups.md):
taxon groups in common or scientific form, parts of groups and topics.

``` r

head(bd_groups()[, c("alias", "group", "related")], 4)
#>      alias   group     related
#> 1  mammals mammals multi_taxon
#> 2   mammal mammals multi_taxon
#> 3 mammalia mammals multi_taxon
#> 4  rodents mammals multi_taxon
fish <- bd_search("fishes")
table(fish$match)
#> 
#>         group related group 
#>           379           320
```

With `related = TRUE` (the default), a search also returns datasets of
broader and related groups, ranked after the datasets of the group
itself. Curated resources (databases, atlases and the library datasets)
rank first, and journal supplements, literature extracts, items of
series, republished copies and machine-learning platform records rank
last.

Names of parts of a group, such as “seabirds”, “bats”, “bumblebees”,
“corals”, “conifers” or “crops”, return the datasets of the group whose
title or description mentions that part (`match` is “subgroup”);
`narrow = FALSE` returns the whole group. Topics such as “invasive
species”, “endangered species”, “pollination” or “fisheries” are
searched in all entries. These names are matched by patterns, which can
also match other meanings of a word; matches in the title (`in_title`)
are more reliable than matches in the description, which rank lower, and
`fields = "title"` searches titles only.

``` r

seabirds <- bd_search("seabirds")
table(seabirds$match)
#> 
#> related group      subgroup 
#>             1            35
invasive <- bd_search("invasive species")
nrow(invasive)
#> [1] 122
```

## Scientific names and DOIs

Without a GBIF lookup, a scientific name is searched as free text: both
words must appear in the title or description.

``` r

bd_search("Apis mellifera")[, c("title", "tier", "year")] |>
  transform(title = short(title)) |>
  head(5)
#>                                                          title         tier
#> 1 Data from: Honey bees (Apis mellifera) modify plant-polli... A_repository
#> 2 Data from: Identification of two odorant receptors tuned ... A_repository
#> 3 Data for: Negative but antagonistic effects of neonicotin... A_repository
#> 4 First observation of Tropilaelaps mercedesae (Mesostigmat... A_repository
#> 5 Data from: A quantitative study of worker reproduction in... A_repository
#>   year
#> 1 2025
#> 2 2025
#> 3 2023
#> 4 2025
#> 5 2010
```

With `gbif = TRUE` (an internet connection is needed), a capitalised
genus, species or subspecies name is resolved with the GBIF species API.
If GBIF matches it exactly, the name, its accepted name and its synonyms
are searched as whole names, and the datasets of its catalogue group are
added at a lower rank (`match` is “taxon group”), because they may
include the species without naming it; otherwise the query is searched
as free text.
[`bd_taxon()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_taxon.md)
returns the lookup itself.

``` r

bd_taxon("Bombus terrestris")
bumblebee <- bd_search("Bombus terrestris", gbif = TRUE)
```

A DOI finds the entry of a dataset, of one of its versions or parts, or
the datasets of an article;
[`bd_doi()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_doi.md)
does the same for several DOIs and says how each entry was found.

``` r

x <- catalogue[!is.na(catalogue$related_paper_dois), ][1, ]
article <- strsplit(x$related_paper_dois, ";")[[1]][1]
bd_doi(article)[, c("entry_id", "doi_query", "doi_role")]
#>     entry_id                 doi_query        doi_role
#> 1 BDC-000033 10.1016/j.dsr.2011.02.004 related article
```

## Free text

Any other query is searched in titles and descriptions. Words must all
appear, in any order and without regard to case (singular and plural
forms match each other); `"quoted phrases"` must appear as written; `OR`
(in capitals) between two terms accepts either; a term preceded by `-`
must not appear; and `*` at the end of a word matches any ending.
`regex = TRUE` reads the query as a regular expression instead, and
`fields` adds other columns, such as `creators`.

``` r

nets <- bd_search('"pollination network*" OR "plant-pollinator"')
nrow(nets)
#> [1] 97
nrow(bd_search("bees -honey*"))
#> [1] 522
```

Several queries are combined with `combine = "any"` (the default) or
`"all"`; the `query` column says which queries found each entry:

``` r

bees_pesticides <- bd_search(c("bees", "pesticide*"), combine = "all")
nrow(bees_pesticides)
#> [1] 10
```

## Narrowing, sorting and summarising

[`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
keeps the entries that meet every condition given:

``` r

marine <- bd_filter(fish, realm = "marine", core = TRUE)
nrow(marine)
#> [1] 159
recent <- bd_filter(marine, years = c(2015, 2026), open_licence = TRUE)
bd_count(recent, by = "data_types")
#>              data_types entries
#> 1  abundance_monitoring      28
#> 2   distribution_ranges      19
#> 3  physiology_behaviour      16
#> 4          interactions      14
#> 5          unclassified      12
#> 6          images_sound      11
#> 7                traits      10
#> 8               genetic       9
#> 9     movement_tracking       9
#> 10  pathogens_parasites       6
#> 11  checklists_taxonomy       2
#> 12            phylogeny       1
```

The filters are `type` (data types), `realm`, `region` (continents and
oceans), `group`, `extent`, `access` (access routes, such as
“open_download”), `licence` and `open_licence`, `repository` (for
example “zenodo\|dryad”), `creator`, `years`, `min_citations`,
`min_downloads`, `has_doi`, `record_class`, `tier`, `supplements`,
`core`, `known_issues` (`FALSE` drops entries with documented data
problems), `text` (entries must match) and `exclude` (entries must not
match), the last two being regular expressions on titles and
descriptions.

[`bd_sort()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_sort.md)
orders entries by rank, year, citations, downloads or title, and
[`bd_summary()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_summary.md)
describes a set of entries:

``` r

head(bd_sort(recent, "newest")$year)
#> [1] 2026 2026 2026 2026 2026 2026
bd_summary(fish, top = 4)
#> 699 entries (360 in the core set), published 1979-2026
#> 
#> Tier: A_repository (578), B_web (87), A_miner (34)
#> 
#> Taxon groups: fishes (379), multi_taxon (320), cnidarians (64), other_invertebrates (54)
#> 
#> Data types: abundance_monitoring (204), unclassified (182), physiology_behaviour (127), distribution_ranges (113)
#> 
#> Realms: not stated (330), marine (266), freshwater (89), terrestrial (67)
#> 
#> Continents and oceans: Europe (51), North America (45), Pacific (38), South America (38)
#> 
#> Repositories and hosts: Figshare (176), Zenodo (111), Dryad (55), PANGAEA (51)
#> 
#> Decades: 1970s (1), 1990s (14), 2000s (21), 2010s (202), 2020s (374), not stated (87)
#> 
#> Access: open_download (503), see link (151), conditions (22), data_request (7)
#> 
#> Licences: CC BY (any) (325), not stated (189), CC0 (111), other (53)
```

## Browsing and exporting

[`bd_browse()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_browse.md)
writes the entries to an HTML table with a link for every dataset, a
filter box and sortable columns, and opens it in the web browser;
[`bd_open()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_open.md)
opens the links of selected entries;
[`bd_export()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_export.md)
writes a CSV, tab-separated, RIS or BibTeX file;
[`bd_app()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_app.md)
starts an interactive app with the same search and filters (it needs the
shiny package).

``` r

bd_browse(recent)
bd_open(recent, rows = 1:3)
bd_export(recent, "fish.csv")
bd_app()
```

[`bd_cite()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_cite.md)
writes one RIS or BibTeX record per entry:

``` r

ris <- bd_cite(head(recent, 2), format = "ris")
cat(head(ris, 12), sep = "\n")
#> TY  - DATA
#> TI  - Data from: Eelgrass (Zostera marina) food web structure in different environmental settings
#> AU  - Thormar, Jonas
#> AU  - Hasler-Sheetal, Harald
#> AU  - Baden, Susanne
#> PY  - 2016
#> PB  - Dryad
#> DO  - 10.5061/dryad.4jr00
#> UR  - https://doi.org/10.5061/dryad.4jr00
#> ER  - 
#> TY  - DATA
#> TI  - Data from: No deep diving: evidence of predation on epipelagic fish for a stem beaked whale from the late Miocene of Peru
```

With `file = "fish.ris"` the records are written to a file that EndNote,
Zotero and Mendeley import.

## Datasets outside the catalogue

[`bd_live()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_live.md)
queries the DataCite REST API for dataset records that match a query and
drops those already in the catalogue and those of excluded clients. It
finds datasets registered after a release, datasets that the harvest
queries of the catalogue did not reach and records that its selection
rules left out. With `source = "gbif"` it searches the datasets
published through GBIF (occurrence, checklist and sampling-event
datasets), which the catalogue lists only as one resource. These records
have not been screened for scope.

``` r

new <- bd_live("Danaus plexippus", n = 100, source = c("datacite", "gbif"))
```
