# Changelog

## biodatacat 0.2.0

- [`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md)
  recognises names of parts of groups (such as seabirds, bats,
  bumblebees, corals, conifers or crops) and topics searched in all
  entries (such as invasive or endangered species, pollination and
  fisheries), 242 names in all
  ([`bd_groups()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_groups.md));
  DOIs in any common form; scientific names resolved with the GBIF
  species API when `gbif = TRUE` (synonyms and the taxon’s group are
  added for exact matches); and free text with phrases, `OR`,
  exclusions, wildcards and singular or plural forms. Several queries
  can be combined with `any` or `all`, and `fields` sets the searched
  columns (for example titles only).
- New functions:
  [`bd_doi()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_doi.md)
  (entries of a dataset or article DOI),
  [`bd_taxon()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_taxon.md)
  (GBIF Backbone lookup),
  [`bd_sort()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_sort.md),
  [`bd_summary()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_summary.md),
  [`bd_browse()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_browse.md)
  (HTML table with links),
  [`bd_open()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_open.md),
  [`bd_export()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_export.md)
  (CSV, tab-separated, RIS or BibTeX) and
  [`bd_app()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_app.md)
  (interactive app, needs shiny).
- [`bd_filter()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_filter.md)
  also filters by taxon group, repository, licence, open licence, record
  class, creator, citations, downloads, DOI presence and documented data
  problems, and drops entries matching `exclude`. Arguments are checked,
  and functions give clear errors for missing columns and invalid
  regular expressions and accept empty results.
- [`bd_live()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_live.md)
  also searches GBIF datasets (`source = "gbif"`), searches characters
  with a special meaning in the query syntax as written, and returns the
  records of one source when the other cannot be reached.
- [`bd_download()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_download.md)
  fetches catalogue release 1.0.1 by default
  (<https://doi.org/10.5281/zenodo.25175188>);
  [`bd_releases()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_releases.md)
  lists both releases.
- The repository holds the code of the scidata_miner pipeline
  (`data-raw/scidata_miner`).

## biodatacat 0.1.0

- First release. Reads catalogue release 1.0.0
  (<https://doi.org/10.5281/zenodo.25124249>), which
  [`bd_download()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_download.md)
  fetches from Zenodo, checks against its MD5 checksum and caches.
- Searches by taxon group (common and scientific names, with broader and
  related groups), species name or free text, with ranked results.
- Filters by data type, realm, continent or ocean, extent, access route,
  publication years, source tier, core set and journal supplements.
- Exports RIS and BibTeX records;
  [`bd_live()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_live.md)
  queries DataCite for dataset records published after a release.
