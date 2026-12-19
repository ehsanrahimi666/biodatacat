# Search the catalogue

Finds datasets by taxon group, part of a group, topic, scientific name,
DOI or free text, and ranks them.

## Usage

``` r
bd_search(
  query,
  data = bd_catalogue(),
  related = TRUE,
  narrow = TRUE,
  fields = c("title", "description"),
  combine = c("any", "all"),
  regex = FALSE,
  gbif = FALSE,
  sort = "rank"
)
```

## Arguments

- query:

  One or more character strings.

- data:

  A catalogue data frame, by default
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md);
  it needs the columns `title`, `groups`, `tier`, `supplement` and
  `record_class` and the columns named in `fields`.

- related:

  Logical. Also return datasets of related groups: broader groups that
  may contain the requested group, narrower groups within it, or the
  group of a taxon resolved with GBIF.

- narrow:

  Logical. Narrow the names of a part of a group (such as "seabirds") to
  the datasets that mention that part; `FALSE` returns the whole group.

- fields:

  Columns searched by free text, names of parts of groups, topics and
  scientific names: by default `title` and `description`; use `"title"`
  alone for fewer, more precise results, or add others such as
  `creators` or `repository`.

- combine:

  With several queries, "any" or "all".

- regex:

  Logical. Read free-text queries as regular expressions.

- gbif:

  Logical. Resolve scientific names with the GBIF species API and search
  their synonyms too.

- sort:

  Order of the results: "rank" (default), "newest", "oldest",
  "citations", "downloads" or "title"; see
  [`bd_sort()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_sort.md).

## Value

A data frame of matching entries with added `match` (how the entry was
found: "group", "subgroup" (a part of a group named in the title or
description), "related group", "species" (a scientific name resolved
with GBIF, or a species listed by
[`bd_groups()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_groups.md)),
"taxon group" (the group of a taxon resolved with GBIF), "text" or
"DOI"), `in_title` (whether the name or text was found in the title) and
`rank` columns, and a `query` column when several queries are given.

## Details

A query is read in this order:

- **Names listed by
  [`bd_groups()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_groups.md)**.
  Group names (for example "birds", "bees", "fish", "plants", or
  "vertebrates" for several groups) return the datasets tagged with the
  group. Names of a part of a group (for example "seabirds",
  "bumblebees", "bats", "corals", "conifers" or "crops") return the
  datasets of the group whose title or description mentions that part
  (`narrow = FALSE` returns the whole group). Topics ("invasive
  species", "endangered species", "endemic species", "migratory
  species", "pollination", "fisheries", "aquaculture", "wildlife trade")
  are searched in all entries. The words are matched by patterns, so
  they can also match other meanings of a word; matches in the title are
  more reliable than matches in the description, which rank lower.

- **DOIs** (`10.` followed by a prefix and a suffix, with or without a
  `doi.org` address or `doi:`) return the entries with that DOI as
  dataset DOI, version or part, or as the DOI of a related article; see
  [`bd_doi()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_doi.md).

- **Scientific names with `gbif = TRUE`**. A capitalised genus, species
  or subspecies name is resolved with the GBIF species API (an internet
  connection is needed). If GBIF matches it exactly, the name, its
  accepted name and its synonyms are searched as whole names, and with
  `related = TRUE` the datasets of the catalogue group of the taxon are
  added at a lower rank, because they may include it without naming it
  (see
  [`bd_taxon()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_taxon.md)).
  Without `gbif = TRUE`, or when GBIF finds no exact match, a scientific
  name is searched as free text.

- **Free text** follows a simple syntax: words must all appear (in any
  order and without regard to case; singular and plural forms are
  matched); `"quoted phrases"` must appear as written; `OR` (in
  capitals) between two terms accepts either; a term preceded by `-`
  must not appear; `*` at the end of a word matches any ending
  (`pollinat*`). With `regex = TRUE` the query is a Perl-compatible
  regular expression instead.

Several queries can be given at once: `combine = "any"` returns the
entries found by any of them and `combine = "all"` those found by all of
them (for example `c("bees", "pesticide*")`).

Results are ranked: 1, curated resources (web resources and the library
list), whatever the way they were found; 2, datasets that name the group
in the title or through a scientific name, and name, text and DOI
matches in the title; 3, datasets that name the group only in their
subjects, and name and text matches only in the description; 4, datasets
of related groups (broader or narrower groups, or the group of a
searched taxon); 5, journal supplementary files, literature extracts
(tables, figures and taxonomic treatments extracted from articles),
series with one DOI per sample, station, site, specimen, object, file,
month or taxon page, copies of datasets republished by another archive,
and records of the machine-learning platforms Hugging Face Hub, Kaggle
and IEEE DataPort. Within a rank, datasets with more citations and
downloads, then newer datasets, come first; see
[`bd_sort()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_sort.md)
for other orders.

## References

GBIF Secretariat (2023). GBIF Backbone Taxonomy. Checklist dataset
[doi:10.15468/39omei](https://doi.org/10.15468/39omei) .

## Examples

``` r
cat <- bd_catalogue()
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
birds <- bd_search("birds", data = cat)
seabirds <- bd_search("seabirds", data = cat)
bumblebee <- bd_search("Bombus terrestris", data = cat)
nets <- bd_search('"pollination network*" OR "plant-pollinator"', data = cat)
bees_pesticides <- bd_search(c("bees", "pesticide*"), combine = "all", data = cat)
```
