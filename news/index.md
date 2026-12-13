# Changelog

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
