
<!-- README.md is generated from README.Rmd. Edit README.Rmd and knit it. -->

# biodatacat <img src="man/figures/logo.png" align="right" height="139" alt="biodatacat logo" />

<!-- badges: start -->

[![R-CMD-check](https://github.com/ehsanrahimi666/biodatacat/actions/workflows/R-CMD-check.yaml/badge.svg)](https://github.com/ehsanrahimi666/biodatacat/actions/workflows/R-CMD-check.yaml)
[![pkgdown](https://github.com/ehsanrahimi666/biodatacat/actions/workflows/pkgdown.yaml/badge.svg)](https://ehsanrahimi666.github.io/biodatacat/)
[![version](https://img.shields.io/badge/version-0.2.0-3D405B)](https://github.com/ehsanrahimi666/biodatacat/releases)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25175188.svg)](https://doi.org/10.5281/zenodo.25175188)
[![license](https://img.shields.io/badge/license-MIT-E07A5F)](https://opensource.org/license/mit)
<!-- badges: end -->

**Search a global catalogue of biodiversity datasets**

biodatacat finds datasets about living organisms in a catalogue of
362,018 entries: datasets held in data repositories, datasets described
in data journals and articles, and the databases, atlases and monitoring
programmes that publish data on their own websites. Each entry gives a
link (a DOI for most entries) and basic metadata: taxon groups, data
types, realms, continents or oceans, extent, licence and access route. A
search by group (“bees”, “fishes”, “fungi”), part of a group
(“seabirds”, “bumblebees”, “conifers”), topic (“invasive species”,
“pollination”), scientific name, DOI or free text returns a ranked table
that can be narrowed, sorted, summarised, browsed, exported and cited,
or explored in an interactive app.

GBIF and OBIS are listed once, as resources; their occurrence datasets
and copies of their records are not listed one by one. Remote-sensing
products, environmental layers and DOIs of single specimens are outside
the scope of the catalogue.

<img src="man/figures/workflow.png" alt="The biodatacat workflow" width="100%" />

|                          |                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
|--------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Catalogue**            | 362,018 entries from repositories registered with DataCite, data journals, articles with data statements and further dataset sources searched by the scidata_miner pipeline, a library of global ecology datasets, and websites of databases and monitoring programmes; 140,778 entries form the core set                                                                                                                                                                                                                                                                                              |
| **Search**               | 53 names (common and scientific) of 21 taxon and functional groups, 177 names of parts of groups (such as seabirds, bats, bumblebees, corals, conifers or crops), 9 topics searched in all entries (such as invasive or endangered species) and 3 names of one species (the monarch butterfly), 242 names in all; DOIs of datasets and of related articles; scientific names, with synonyms and the taxon’s group from the GBIF Backbone Taxonomy on request; free text with phrases, `OR`, exclusions, wildcards and singular or plural forms; several queries combined; titles only or other columns |
| **Filters**              | Taxon group, data type, realm, continent or ocean, extent, access route, licence, repository, creator, publication years, citations and downloads, record class, source tier, core set, journal supplements and documented data problems                                                                                                                                                                                                                                                                                                                                                               |
| **Outputs**              | Ranked or sorted data frames, summaries and counts by any column, a browsable HTML table with links, CSV files, and RIS and BibTeX records for EndNote, Zotero and Mendeley                                                                                                                                                                                                                                                                                                                                                                                                                            |
| **App**                  | `bd_app()`: the same search and filters in an interactive app (needs shiny)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| **Beyond the catalogue** | `bd_live()` queries DataCite for datasets that a catalogue release does not hold (such as datasets registered after it) and GBIF for occurrence, checklist and sampling-event datasets                                                                                                                                                                                                                                                                                                                                                                                                                 |
| **Data**                 | The full catalogue is a Zenodo release (CC BY 4.0) that `bd_download()` fetches once and caches; an example subset of 5,655 entries ships with the package                                                                                                                                                                                                                                                                                                                                                                                                                                             |

## Installation

biodatacat needs R (\>= 4.1) and the jsonlite package; the app needs
shiny. It contains no compiled code.

``` r
install.packages("remotes")
remotes::install_github("ehsanrahimi666/biodatacat")
```

## Quick start

Download the full catalogue once (about 60 MB); later sessions read the
cached copy.

``` r
library(biodatacat)
bd_download()
catalogue <- bd_catalogue()
```

Without the download, `bd_catalogue()` reads the example subset shipped
with the package. The examples below use that subset, so their counts
are small.

``` r
bees <- bd_search("bees")
nrow(bees)
#> [1] 1336
table(bees$match)
#> 
#>         group related group 
#>           382           954
```

Results are ranked: curated resources (databases, atlases and library
datasets) first, then datasets tagged with the group, then datasets of
broader or related groups (for bees: pollinators, other insects and
multi-taxon datasets); journal supplements, literature extracts, items
of series, republished copies and machine-learning platform records come
last. Names of parts of a group return the entries of the group that
mention them:

``` r
bumblebees <- bd_search("bumblebees")
table(bumblebees$match)
#> 
#> related group      subgroup 
#>             4            69
```

``` r
traits <- bd_filter(bees, type = "traits", supplements = FALSE, years = c(2015, 2026))
knitr::kable(data.frame(title = substr(traits$title, 1, 70), year = traits$year,
                        repository = substr(traits$repository, 1, 25))[1:5, ])
```

| title                                                                  | year | repository |
|:-----------------------------------------------------------------------|-----:|:-----------|
| A novel method to measure hairiness in bees and other insect pollinato | 2020 | Dryad      |
| Data from: Urban bumblebees are smaller and more phenotypically divers | 2019 | Dryad      |
| Data from: Intraspecific variation in worker body size makes North Ame | 2019 | Dryad      |
| Local adaptation across a complex bioclimatic landscape in two montane | 2020 | Dryad      |
| Data from: Altitudinal flower size variation correlates with local pol | 2015 | Dryad      |

``` r
bd_count(traits, by = "regions")
#>         regions entries
#> 1        Europe      17
#> 2 South America       9
#> 3 North America       8
#> 4        Africa       5
#> 5          Asia       3
#> 6       Oceania       2
#> 7       Pacific       2
```

``` r
bd_cite(traits, format = "ris", file = "bee_traits.ris")   # import into EndNote or Zotero
```

A scientific name is searched in titles and descriptions; with
`gbif = TRUE` it is resolved with the GBIF species API, its synonyms are
searched too, and datasets of its group are added at a lower rank:

``` r
monarch <- head(bd_search("Danaus plexippus"), 6)
knitr::kable(data.frame(title = substr(monarch$title, 1, 70), tier = monarch$tier))
```

| title                                                                  | tier         |
|:-----------------------------------------------------------------------|:-------------|
| Data and analysis from: Two centuries of monarch butterfly collections | A_repository |
| Data from: Why are monarch butterflies declining in the West? Understa | A_repository |
| Data for: Spatial risk assessment of eastern monarch butterfly road mo | A_repository |
| Data from: Monarch butterfly and milkweed declines substantially preda | A_repository |
| Data from: Serial founder effects and genetic differentiation during w | A_repository |
| Data from: Population genetics of overwintering monarch butterflies, D | A_repository |

``` r
bumblebee <- bd_search("Bombus terrestris", gbif = TRUE)
```

Free text accepts phrases, alternatives, exclusions and wildcards,
matches singular and plural forms, and several queries can be combined:

``` r
nets <- bd_search('"pollination network*" OR "plant-pollinator"')
bees_pesticides <- bd_search(c("bees", "pesticide*"), combine = "all")
c(nrow(nets), nrow(bees_pesticides))
#> [1] 97 10
```

A summary describes any set of entries, and `bd_browse()` opens it as a
table with links in the web browser:

``` r
bd_summary(bees, top = 4)
#> 1,336 entries (736 in the core set), published 1945-2026
#> 
#> Tier: A_repository (1,042), A_miner (197), B_web (84), L_library (13)
#> 
#> Taxon groups: other_insects (536), bees (382), vascular_plants (341), pollinators (330)
#> 
#> Data types: interactions (382), abundance_monitoring (295), unclassified (277), physiology_behaviour (275)
#> 
#> Realms: not stated (959), terrestrial (291), marine (68), freshwater (51)
#> 
#> Continents and oceans: Europe (135), South America (86), North America (75), Asia (64)
#> 
#> Repositories and hosts: Figshare (344), Dryad (262), Zenodo (176), Mendeley Data (30)
#> 
#> Decades: 1940s (1), 1970s (1), 1990s (1), 2000s (11), 2010s (321), 2020s (904), not stated (97)
#> 
#> Access: open_download (971), see link (340), data_request (7), view_online (7)
#> 
#> Licences: CC BY (any) (532), CC0 (351), not stated (348), other (56)
```

A DOI finds a dataset, one of its versions or parts, or the datasets of
an article:

``` r
bd_doi("10.1111/ecog.01994")[, c("doi", "doi_role")]
#>                   doi        doi_role
#> 1 10.5061/dryad.ck32j related article
```

``` r
bd_browse(bees)                       # HTML table with links
bd_export(bees, "bees.csv")           # or .ris or .bib for reference managers
bd_app()                              # interactive app
```

Datasets that the catalogue release does not hold, and datasets
published through GBIF, are found with live queries; these records have
not been screened.

``` r
new <- bd_live("Danaus plexippus", n = 100, source = c("datacite", "gbif"))
```

## What an entry contains

| Column                                                              | Content                                                                                                                                                                                                                                                                                                                |
|---------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `tier`                                                              | Source: `A_repository` (DataCite repositories), `A_miner` (datasets found by the scidata_miner pipeline in data journals, articles with data statements, Dryad, Zenodo, DataCite and the Hugging Face Hub), `L_library` (library of global ecology datasets) or `B_web` (databases, atlases and monitoring programmes) |
| `entry_id`, `title`, `link`, `doi`, `year`, `year_flag`, `creators` | Identification and link (DOI address or web address); `entry_id` stays the same for a dataset across releases; `year_flag` marks implausible publication years                                                                                                                                                         |
| `repository`, `publisher`, `client`                                 | Repository or host, publisher and DataCite client                                                                                                                                                                                                                                                                      |
| `member_dois`, `n_records`, `sources`                               | DOIs of the records merged into the entry (versions, copies and parts; for scidata_miner entries also the dataset DOIs named in a data statement), the number of records, and the sources that list the entry                                                                                                          |
| `related_paper_dois`                                                | DOIs of related articles                                                                                                                                                                                                                                                                                               |
| `citations`, `views`, `downloads`                                   | Counts reported by DataCite                                                                                                                                                                                                                                                                                            |
| `groups`, `group_basis`                                             | Taxon groups and how they were assigned: title, scientific name, curation or subject keywords                                                                                                                                                                                                                          |
| `data_types`, `realms`, `extent`, `regions`                         | Data types, marine, freshwater or terrestrial realm, extent class and continents or oceans named                                                                                                                                                                                                                       |
| `licence_class`, `access_route`, `known_issue`                      | Licence group, access route (for example open download, embargoed, restricted, closed, on request, under conditions, registration, or see link when the source gives none) and documented data problems                                                                                                                |
| `record_class`, `core`, `supplement`                                | Dataset, literature extract, item of a series with one DOI per sample, station, site, specimen, object, file, month or taxon page, republished copy, or machine-learning platform record (Hugging Face Hub, Kaggle, IEEE DataPort); core set; journal supplementary file                                               |
| `description`                                                       | First 400 characters of the description given by the source                                                                                                                                                                                                                                                            |

The example subset shipped with the package omits `n_records`,
`publisher`, `client` and `views`.

The core set holds datasets whose taxon group is named in the title, by
a scientific name or through curation, without journal supplements,
literature extracts, items of series with one DOI per sample, station,
site, specimen, object, file, month or taxon page, republished copies
and machine-learning platform records. `bd_filter(x, core = TRUE)` keeps
it. In a random sample of 340 entries, assessed from titles and
descriptions by two separate automated assessments, 72% of core-set
entries (95% interval 66% to 78%) but 30% of the entries matched to a
group only through subject keywords were datasets about organisms, so
check entries outside the core set before use.

## Main functions

| Task                       | Functions                                                             |
|----------------------------|-----------------------------------------------------------------------|
| Catalogue                  | `bd_download()` `bd_releases()` `bd_catalogue()` `bd_set_catalogue()` |
| Search                     | `bd_search()` `bd_groups()` `bd_doi()` `bd_taxon()`                   |
| Narrow, sort and summarise | `bd_filter()` `bd_sort()` `bd_count()` `bd_summary()`                 |
| Browse and export          | `bd_browse()` `bd_open()` `bd_export()` `bd_cite()` `bd_app()`        |
| Beyond the catalogue       | `bd_live()`                                                           |

Full documentation: <https://ehsanrahimi666.github.io/biodatacat/>.

## Citation

    Rahimi E, Jung C (2026). _biodatacat: Search a Global Catalogue of
    Biodiversity Datasets_. R package version 0.2.0,
    <https://github.com/ehsanrahimi666/biodatacat>.

    Rahimi E, Jung C (2026). "A global catalogue of biodiversity datasets."
    doi:10.5281/zenodo.25175188 <https://doi.org/10.5281/zenodo.25175188>,
    Version 1.0.1, <https://doi.org/10.5281/zenodo.25175188>.

## Licence

The package is released under the MIT licence. The catalogue is released
under CC BY 4.0 on Zenodo (<https://doi.org/10.5281/zenodo.25175188>).
