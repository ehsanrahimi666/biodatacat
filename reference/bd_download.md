# Download the full catalogue

Downloads a catalogue release from Zenodo into the user cache, checks
the MD5 checksum of the file and makes the release the default for
[`bd_catalogue()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_catalogue.md).
The full catalogue is needed once per release; later sessions read the
cached copy. A cached file whose checksum does not match the release is
downloaded again.

## Usage

``` r
bd_download(version = NULL, force = FALSE, quiet = FALSE)
```

## Arguments

- version:

  Release version, as listed by
  [`bd_releases()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_releases.md);
  the latest release by default.

- force:

  Download again even when the release is already cached.

- quiet:

  Suppress progress messages.

## Value

The path of the cached catalogue file, invisibly.

## Examples

``` r
if (FALSE) { # \dontrun{
bd_download()
cat <- bd_catalogue()
nrow(cat)
} # }
```
