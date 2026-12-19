# Load the dataset catalogue

Reads a catalogue release (one row per dataset). The full release is
downloaded once with
[`bd_download()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_download.md)
(or registered from a local copy with
[`bd_set_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_set_catalogue.md))
and read from the user cache afterwards. Without a cached release, the
example subset shipped with the package is read and a message says so.

## Usage

``` r
bd_catalogue(path = NULL)
```

## Arguments

- path:

  Optional path to a catalogue CSV file (plain or gzip-compressed).

## Value

A data frame with one row per dataset. Columns include `entry_id`,
`tier`, `title`, `link`, `doi`, `repository`, `year`, `groups`,
`group_basis`, `data_types`, `realms`, `extent`, `regions`,
`licence_class`, `access_route`, `supplement`, `record_class`, `core`
and `description`.

## Examples

``` r
cat <- bd_catalogue()
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
nrow(cat)
#> [1] 5655
```
