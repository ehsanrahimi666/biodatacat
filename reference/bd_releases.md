# Catalogue releases available for download

Lists the catalogue releases deposited on Zenodo, with the DOI, the
download address, the size and the MD5 checksum of each release file.

## Usage

``` r
bd_releases()
```

## Value

A data frame with one row per release and the columns `version`, `date`,
`doi`, `url`, `file`, `bytes`, `md5`, `entries` (number of entries) and
`core_entries` (entries of the core set).

## Examples

``` r
bd_releases()
#>   version       date                     doi
#> 1   1.0.0 2026-12-14 10.5281/zenodo.25124249
#> 2   1.0.1 2026-12-19 10.5281/zenodo.25175188
#>                                                                     url
#> 1 https://zenodo.org/records/25124249/files/catalogue.csv.gz?download=1
#> 2 https://zenodo.org/records/25175188/files/catalogue.csv.gz?download=1
#>               file    bytes                              md5 entries
#> 1 catalogue.csv.gz 61264813 dd8616ea2b46b50640cab83c44997105  372755
#> 2 catalogue.csv.gz 60306255 2dadcc6b1167705ef007a23626f89faa  362018
#>   core_entries
#> 1       147917
#> 2       140778
```
