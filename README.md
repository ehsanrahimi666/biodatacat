
<!-- README.md is generated from README.Rmd. Edit README.Rmd and knit it. -->

# biodatacat <img src="man/figures/logo.png" align="right" height="139" alt="biodatacat logo" />

<!-- badges: start -->

[![R-CMD-check](https://github.com/ehsanrahimi666/biodatacat/actions/workflows/R-CMD-check.yaml/badge.svg)](https://github.com/ehsanrahimi666/biodatacat/actions/workflows/R-CMD-check.yaml)
[![pkgdown](https://github.com/ehsanrahimi666/biodatacat/actions/workflows/pkgdown.yaml/badge.svg)](https://ehsanrahimi666.github.io/biodatacat/)
[![version](https://img.shields.io/badge/version-0.1.0-3D405B)](https://github.com/ehsanrahimi666/biodatacat/releases)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25124249.svg)](https://doi.org/10.5281/zenodo.25124249)
[![license](https://img.shields.io/badge/license-MIT-E07A5F)](https://opensource.org/license/mit)
<!-- badges: end -->

**Search a global catalogue of biodiversity datasets**

biodatacat finds datasets about living organisms in a catalogue of
372,755 entries: datasets held in data repositories, datasets described
in data journals and articles, and the databases, atlases and monitoring
programmes that publish data on their own websites. Each entry gives a
link (a DOI for most entries) and basic metadata: taxon groups, data
types, realms, continents or oceans, extent, licence and access route. A
search by group (“bees”, “fishes”, “fungi”), by species or by free text
returns a ranked table that can be narrowed, counted and exported as
citations.

Occurrence datasets published through GBIF and OBIS are listed once, as
resources, rather than one by one. Remote-sensing products and
environmental layers are outside the scope of the catalogue.

<img src="man/figures/workflow.png" alt="The biodatacat workflow" width="100%" />

|                  |                                                                                                                                                                                                                                                                                                           |
|------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| **Catalogue**    | 372,755 entries from repositories registered with DataCite, data journals, articles with data statements and further dataset sources searched by the scidata_miner pipeline, a library of global ecology datasets, and websites of databases and monitoring programmes; 147,917 entries form the core set |
| **Search**       | 138 group names (common and scientific) for 21 taxon and functional groups, 3 names of the monarch butterfly, other species names and free text; broader and related groups on request                                                                                                                    |
| **Filters**      | Data type, realm, continent or ocean, extent, access route, publication years, source tier, core set and journal supplements                                                                                                                                                                              |
| **Outputs**      | Ranked data frames, counts by any column, RIS and BibTeX records for EndNote, Zotero and Mendeley                                                                                                                                                                                                         |
| **New datasets** | `bd_live()` queries DataCite for dataset records published after a catalogue release                                                                                                                                                                                                                      |
| **Data**         | The full catalogue is a Zenodo release (CC BY 4.0) that `bd_download()` fetches once and caches; an example subset of 5,654 entries ships with the package                                                                                                                                                |

## Installation

biodatacat needs R (\>= 4.1) and the jsonlite package. It contains no
compiled code.

``` r
install.packages("remotes")
remotes::install_github("ehsanrahimi666/biodatacat")
```

## Quick start

Download the full catalogue once (about 61 MB); later sessions read the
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
#> [1] 1327
table(bees$match)
#> 
#>         group related group 
#>           387           940
```

Entries tagged with the group come first, followed by entries of broader
or related groups (for bees: pollinators, other insects and multi-taxon
datasets). Queries that are not group names, such as species names, are
matched as text.

``` r
traits <- bd_filter(bees, type = "traits", supplements = FALSE, years = c(2015, 2026))
knitr::kable(data.frame(title = substr(traits$title, 1, 70), year = traits$year,
                        repository = substr(traits$repository, 1, 25))[1:5, ])
```

| title                                                                  | year | repository |
|:-----------------------------------------------------------------------|-----:|:-----------|
| Vegetation complexity and nesting resource availability predict bee di | 2022 | Dryad      |
| Data from: Experimental warming in the field delays phenology and redu | 2019 | Dryad      |
| Monitoring the birds and the bees: Environmental DNA metabarcoding of  | 2023 | Dryad      |
| Data from: Nectar quality changes the ecological costs of chemically d | 2019 | Dryad      |
| Data from: A novel protocol for studying bee cognition in the wild     | 2018 | Dryad      |

``` r
bd_count(traits, by = "regions")
#>         regions entries
#> 1        Europe      11
#> 2 North America       8
#> 3        Africa       6
#> 4          Asia       4
#> 5 South America       4
#> 6       Oceania       2
#> 7       Pacific       1
```

``` r
bd_cite(traits, format = "ris", file = "bee_traits.ris")   # import into EndNote or Zotero
```

A species name or any other text is matched against titles and
descriptions:

``` r
monarch <- head(bd_search("Danaus plexippus"), 6)
knitr::kable(data.frame(title = substr(monarch$title, 1, 70), tier = monarch$tier))
```

| title                                                                  | tier         |
|:-----------------------------------------------------------------------|:-------------|
| Data and analysis from: Two centuries of monarch butterfly collections | A_repository |
| Data from: Why are monarch butterflies declining in the West? Understa | A_repository |
| Data from: Stepwise evolution of resistance to toxic cardenolides via  | A_repository |
| Data for: Spatial risk assessment of eastern monarch butterfly road mo | A_repository |
| Data from: Monarch butterfly and milkweed declines substantially preda | A_repository |
| Data from: Serial founder effects and genetic differentiation during w | A_repository |

Datasets registered after the catalogue release are found with a live
query of DataCite; these records have not been screened.

``` r
new <- bd_live("Danaus plexippus", n = 100)
```

## What an entry contains

| Column                                         | Content                                                                                                                                                                                                                                                                                                                |
|------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `tier`                                         | Source: `A_repository` (DataCite repositories), `A_miner` (datasets found by the scidata_miner pipeline in data journals, articles with data statements, Dryad, Zenodo, DataCite and the Hugging Face Hub), `L_library` (library of global ecology datasets) or `B_web` (databases, atlases and monitoring programmes) |
| `title`, `link`, `doi`, `year`, `creators`     | Identification and link (DOI address or web address)                                                                                                                                                                                                                                                                   |
| `groups`, `group_basis`                        | Taxon groups and how they were assigned: title, scientific name, curation or subject keywords                                                                                                                                                                                                                          |
| `data_types`, `realms`, `extent`, `regions`    | Data types, marine, freshwater or terrestrial realm, extent class and continents or oceans named                                                                                                                                                                                                                       |
| `licence_class`, `access_route`, `known_issue` | Licence group, access route (for example open download, embargoed, restricted, closed, on request, under conditions, registration, or see link when the source gives none) and documented data problems                                                                                                                |
| `record_class`, `core`, `supplement`           | Dataset, literature extract, or item of a series with one DOI per sample, station, fossil site, specimen or file; core set; journal supplementary file                                                                                                                                                                 |

The core set holds datasets whose taxon group is named in the title, by
a scientific name or through curation, without journal supplements,
literature extracts and items of series with one DOI per sample,
station, site, specimen or file. `bd_filter(x, core = TRUE)` keeps it.
In an assessment of a random sample of 340 entries from titles and
descriptions, 74% of core-set entries (95% interval 68% to 80%) but 35%
of the entries matched to a group only through subject keywords were
datasets about organisms, so check entries outside the core set before
use.

## Main functions

| Task                 | Functions                                                             |
|----------------------|-----------------------------------------------------------------------|
| Catalogue            | `bd_download()` `bd_releases()` `bd_catalogue()` `bd_set_catalogue()` |
| Search               | `bd_search()` `bd_groups()`                                           |
| Narrow and summarise | `bd_filter()` `bd_count()`                                            |
| Export and updates   | `bd_cite()` `bd_live()`                                               |

Full documentation: <https://ehsanrahimi666.github.io/biodatacat/>.

## Citation

    Rahimi E, Jung C (2026). _biodatacat: Search a Global Catalogue of
    Biodiversity Datasets_. R package version 0.1.0,
    <https://github.com/ehsanrahimi666/biodatacat>.

    Rahimi E, Jung C (2026). "A global catalogue of biodiversity datasets."
    doi:10.5281/zenodo.25124249 <https://doi.org/10.5281/zenodo.25124249>,
    Version 1.0.0, <https://doi.org/10.5281/zenodo.25124249>.

## Licence

The package is released under the MIT licence. The catalogue is released
under CC BY 4.0 on Zenodo (<https://doi.org/10.5281/zenodo.25124249>).
