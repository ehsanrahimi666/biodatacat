# Search DataCite and GBIF for datasets not in the catalogue

Queries live sources for datasets that a catalogue release does not
hold:

## Usage

``` r
bd_live(query, n = 100, data = bd_catalogue(), source = "datacite")
```

## Arguments

- query:

  Search words, e.g. "Danaus plexippus". For DataCite, a query with
  spaces is searched as a phrase.

- n:

  Maximum number of records to request from each source (at most 1000
  for DataCite and 300 for GBIF).

- data:

  A catalogue data frame used to drop known records, by default
  [`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).

- source:

  One or both of "datacite" and "gbif".

## Value

A data frame with `source`, `doi`, `title`, `year`, `publisher`,
`client` (the DataCite client or the GBIF dataset type), `link` and
`status` ("unchecked").

## Details

- `"datacite"`: the DataCite REST API, for dataset and collection
  records whose title, subjects or description contain the query,
  without the DataCite clients that were excluded from the catalogue
  (GBIF, registries that mint one DOI per specimen, strain or result
  table, and repositories of other subjects; see
  `inst/extdata/excluded_clients.csv`). These include datasets
  registered after a catalogue release, datasets that its harvest
  queries did not reach and records that its selection rules left out.

- `"gbif"`: the GBIF dataset search, for occurrence, checklist,
  sampling-event and metadata datasets published through GBIF, which the
  catalogue lists only as one resource.

Records already in the catalogue (by DOI) are dropped. Returned records
have not been screened and are flagged as "unchecked". Characters with a
special meaning in the DataCite query syntax are searched as written. If
a source cannot be reached, a warning is given and the records of the
other source are returned.

## Examples

``` r
if (FALSE) { # \dontrun{
new <- bd_live("Danaus plexippus", n = 50)
gbif <- bd_live("Danaus plexippus", source = "gbif")
} # }
```
