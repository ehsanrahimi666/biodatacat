# Look up a taxon in the GBIF Backbone Taxonomy

Resolves scientific names with the GBIF species API: the matched name,
its rank and status, the accepted name of a synonym, the higher
classification, the catalogue group of the taxon and, optionally, its
synonyms.
[`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md)
uses it with `gbif = TRUE`. An internet connection is needed.

## Usage

``` r
bd_taxon(name, synonyms = TRUE)
```

## Arguments

- name:

  One or more scientific names.

- synonyms:

  Logical. Also return the synonyms of the accepted name.

## Value

A data frame with one row per name: `query`, `matched_name`,
`canonical_name`, `accepted_name`, `rank`, `status`, `match_type`
("EXACT", "FUZZY", "HIGHERRANK" or "NONE"), `confidence`, `kingdom`,
`phylum`, `class`, `order`, `family`, `genus`, `group` and `synonyms`
(separated by "; ").

## Details

The catalogue group follows the rules used to build the catalogue: bees
by family (Apidae, Megachilidae, Halictidae, Andrenidae, Colletidae,
Melittidae, Stenotritidae), butterflies and moths (Lepidoptera) and
beetles (Coleoptera) by order, other insects by class, vertebrate groups
by class, crustaceans by class, molluscs and cnidarians by phylum, other
animals as other invertebrates, vascular plants (Tracheophyta),
bryophytes, algae and protists (Chromista, Protozoa, Chlorophyta,
Rhodophyta, Charophyta) and fungi. Bacteria and archaea are given the
group "microorganisms".

## References

GBIF Secretariat (2023). GBIF Backbone Taxonomy. Checklist dataset
[doi:10.15468/39omei](https://doi.org/10.15468/39omei) . Names are
resolved against the current backbone of the GBIF API.

## Examples

``` r
if (FALSE) { # \dontrun{
bd_taxon(c("Bombus terrestris", "Danaus plexippus"))
} # }
```
