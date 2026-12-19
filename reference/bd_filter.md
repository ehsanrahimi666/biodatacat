# Narrow a set of catalogue entries

Keeps the entries that meet every condition given; conditions left
`NULL` are not applied.

## Usage

``` r
bd_filter(
  x,
  type = NULL,
  realm = NULL,
  region = NULL,
  extent = NULL,
  access = NULL,
  years = NULL,
  tier = NULL,
  supplements = TRUE,
  core = FALSE,
  text = NULL,
  exclude = NULL,
  group = NULL,
  repository = NULL,
  licence = NULL,
  open_licence = FALSE,
  record_class = NULL,
  creator = NULL,
  min_citations = NULL,
  min_downloads = NULL,
  has_doi = NULL,
  known_issues = TRUE
)
```

## Arguments

- x:

  A data frame from
  [`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md)
  or
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- type:

  Data types to keep (an entry is kept if it has any of them): "traits",
  "interactions", "distribution_ranges", "abundance_monitoring",
  "movement_tracking", "images_sound", "genetic", "phylogeny",
  "physiology_behaviour", "pathogens_parasites", "checklists_taxonomy".

- realm:

  Realms to keep: "marine", "freshwater", "terrestrial", "not stated".

- region:

  Continents or oceans to keep, e.g. "Africa", "Asia", "Europe", "North
  America", "South America", "Oceania", "Antarctica", "Atlantic",
  "Pacific", "Indian Ocean", "Arctic Ocean", "Southern Ocean",
  "Mediterranean".

- extent:

  Extents to keep: "global", "multi-continent", "regional", "not stated"
  (curated resources may also be "continental" or "national").

- access:

  Access routes to keep, e.g. "open_download", "see link", "restricted",
  "conditions", "embargoed", "data_request".

- years:

  Numeric vector of length 2: first and last publication year.

- tier:

  Catalogue tiers to keep: "A_repository", "A_miner", "L_library",
  "B_web".

- supplements:

  Logical. Keep journal supplementary files?

- core:

  Logical. If `TRUE`, keep only the core set: datasets whose organism
  group is named in the title, by a scientific name or by curation,
  excluding journal supplements, literature extracts, series with one
  DOI per item (sample, station, site, specimen, object, file, month or
  taxon page), republished copies and machine-learning platform records.

- text:

  Optional regular expression matched against titles and descriptions;
  entries that match are kept.

- exclude:

  Optional regular expression matched against titles and descriptions;
  entries that match are dropped.

- group:

  Catalogue groups to keep (any of them), e.g. "birds",
  "vascular_plants"; see
  `unique(unlist(strsplit(bd_catalogue()$groups, ";")))`.

- repository:

  Repositories or hosts to keep, matched as regular expressions without
  regard to case (e.g. "zenodo\|dryad").

- licence:

  Licence classes to keep: "CC0", "CC BY (any)", "CC BY-NC (any)",
  "OGL", "other", "not stated".

- open_licence:

  Logical. If `TRUE`, keep entries under CC0, CC BY or the Open
  Government Licence.

- record_class:

  Record classes to keep: "dataset", "literature extract",
  "single-sample series", "item series", "station series", "fossil site
  record", "republished copy", "machine-learning platform record".

- creator:

  Optional regular expression matched against the creators, e.g. a
  surname.

- min_citations, min_downloads:

  Minimum numbers of citations or downloads reported by DataCite.

- has_doi:

  Logical. If `TRUE`, keep entries with a DOI; if `FALSE`, entries
  without one.

- known_issues:

  Logical. If `FALSE`, drop entries with a documented data problem
  (column `known_issue`).

## Value

The filtered data frame.

## Examples

``` r
x <- bd_search("fish", data = bd_catalogue())
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
marine_traits <- bd_filter(x, type = "traits", realm = "marine", supplements = FALSE)
recent_open <- bd_filter(x, years = c(2020, 2026), open_licence = TRUE, core = TRUE)
```
