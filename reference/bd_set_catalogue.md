# Register a full catalogue release

Copies a catalogue file, or downloads it from a URL, into the user cache
so that
[`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md)
reads it by default.
[`bd_download()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_download.md)
does the same for the releases deposited on Zenodo and checks their
checksums; it replaces a registered file that does not match a release.

## Usage

``` r
bd_set_catalogue(source)
```

## Arguments

- source:

  Path or URL of the catalogue release (`catalogue.csv.gz`).

## Value

The path of the cached file, invisibly.

## Examples

``` r
if (FALSE) { # \dontrun{
bd_set_catalogue("catalogue.csv.gz")
} # }
```
