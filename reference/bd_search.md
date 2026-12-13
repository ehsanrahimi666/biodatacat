# Search the catalogue by taxon group, species or free text

A query that names a taxon group (for example "birds", "bees", "fish" or
"plants") returns every dataset tagged with that group;
[`bd_groups()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_groups.md)
lists the names understood, some of which cover several groups
("vertebrates", "animals"). A species listed there (for example "Danaus
plexippus") is searched in titles and descriptions. Any other query is
matched literally, ignoring case, against titles and descriptions (as a
regular expression with `regex = TRUE`).

## Usage

``` r
bd_search(query, data = bd_catalogue(), related = TRUE, regex = FALSE)
```

## Arguments

- query:

  A single character string.

- data:

  A catalogue data frame, by default
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- related:

  Logical. Also return datasets of related groups: broader groups that
  may contain the requested group, or narrower groups within it.

- regex:

  Logical. Match a free-text query as a regular expression instead of
  literally.

## Value

A data frame of matching entries with added `rank` and `match` columns.

## Details

Results are ranked: 1, curated resources (web resources and library
list); 2, datasets that name the group in the title or through a
scientific name; 3, datasets that name it only in their subjects; 4,
datasets of related groups (for example multi-taxon datasets for birds,
or pollinators for bees); 5, journal supplementary files, literature
extracts (tables, figures and taxonomic treatments extracted from
articles into the Biodiversity Literature Repository) and series with
one DOI per sample, station, fossil site, specimen or file. Within a
rank, datasets with more citations and downloads, then newer datasets,
come first.

## Examples

``` r
birds <- bd_search("birds")
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
monarch <- bd_search("Danaus plexippus")
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
```
