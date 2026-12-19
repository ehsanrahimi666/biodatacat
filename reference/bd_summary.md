# Summarise a set of catalogue entries

Counts the entries of a search or of the whole catalogue by tier, taxon
group, data type, realm, continent or ocean, repository, decade, access
route and licence.

## Usage

``` r
bd_summary(x, top = 8)
```

## Arguments

- x:

  A data frame from
  [`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md),
  [`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
  or
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- top:

  Number of values shown for each column when printed (all decades are
  shown, in time order).

## Value

An object of class `bd_summary`: a list with the number of entries
(`entries`), the number in the core set (`core`), the range of
publication years (`years`, without years flagged as implausible in
`year_flag`) and one count table per column (`tables`).

## Examples

``` r
bd_summary(bd_search("amphibians", data = bd_catalogue()))
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
#> 611 entries (318 in the core set), published 1979-2026
#> 
#> Tier: A_repository (502), B_web (72), A_miner (37)
#> 
#> Taxon groups: multi_taxon (320), amphibians (291), reptiles (45), vascular_plants (23), fungi_lichens (20), mammals (19), birds (16), fishes (12)
#> 
#> Data types: unclassified (162), distribution_ranges (121), abundance_monitoring (117), physiology_behaviour (112), traits (99), interactions (86), images_sound (55), pathogens_parasites (53)
#> 
#> Realms: not stated (431), terrestrial (88), freshwater (63), marine (63)
#> 
#> Continents and oceans: Europe (50), South America (42), North America (41), Asia (37), Oceania (27), Africa (19), North Sea (5), Pacific (4)
#> 
#> Repositories and hosts: Figshare (172), Zenodo (97), Dryad (75), U.S. Geological Survey (23), Mendeley Data (17), PANGAEA (15), Universität Hamburg (14), Environmental Data Initiative (13)
#> 
#> Decades: 1970s (1), 1990s (1), 2000s (10), 2010s (156), 2020s (371), not stated (72)
#> 
#> Access: open_download (442), see link (140), restricted (9), data_request (7), view_online (5), embargoed (4), conditions (2), registration (2)
#> 
#> Licences: CC BY (any) (279), not stated (161), CC0 (119), other (42), CC BY-NC (any) (9), OGL (1)
```
