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
  text = NULL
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
  "Pacific", "Mediterranean".

- extent:

  Extents to keep: "global", "multi-continent", "regional", "not stated"
  (curated resources may also be "continental" or "national").

- access:

  Access routes to keep, e.g. "open_download", "data_request",
  "registration", "licence_form", "view_online", "conditions".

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
  excluding journal supplements, literature extracts and series with one
  DOI per item (sample, station, fossil site, specimen or file).

- text:

  Optional regular expression matched against titles and descriptions.

## Value

The filtered data frame.

## Examples

``` r
x <- bd_search("fish")
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
marine_traits <- bd_filter(x, type = "traits", realm = "marine", supplements = FALSE)
```
