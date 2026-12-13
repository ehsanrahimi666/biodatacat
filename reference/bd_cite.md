# Export citations for catalogue entries

Writes one RIS (for EndNote, Zotero and Mendeley) or BibTeX record per
entry. Creators are taken from the `creators` column, as "Surname,
Given" or "Given Surname", separated by semicolons; a trailing "et al."
becomes "and others" in BibTeX. RIS and BibTeX records give personal
names as "Surname, Given": "Given Surname" and "Surname Initials" (such
as "Bellis GA") are inverted, and a name that already contains a comma
is kept as it is. Titles (Dr, Prof., Professor, Mr, Mrs, Ms, Miss) are
removed. Lower-case name particles (such as "van der" or "de"),
capitalised pairs (such as "Van Der" or "De La") and Ter, Ten, Von, Dos
or Della are kept with the surname, as is the word before a final
Junior, Filho, Neto or Sobrinho; a final Jr, Sr, II, III or IV follows
the given names. Names of organisations, research sites and roles (with
words such as museum, university, survey, LTER, reserve or Principal
Investigator, or ending in an acronym in parentheses) are kept whole: in
RIS they end with a comma, which EndNote reads as a corporate author,
and in BibTeX they are enclosed in braces.

## Usage

``` r
bd_cite(x, format = c("ris", "bibtex"), file = NULL)
```

## Arguments

- x:

  A data frame of catalogue entries.

- format:

  "ris" or "bibtex".

- file:

  Optional file path. If given, the records are written there and the
  path is returned invisibly; otherwise the records are returned as a
  character vector.

## Value

A character vector of citation lines, or the file path (invisibly).

## Details

Names are converted by rules on their words, so check the creators of
the records you cite. An organisation that names none of these words can
be inverted; a personal name of more than four words (particles aside)
is kept whole; a single capitalised particle such as De, Da, Le or Van
is not attached to the surname; a surname written first in capitals
(such as "ZHU Mengyao") is read as a given name; and a name that
contains a comma, including an organisation name, is kept as it is
without the corporate-author marking. LaTeX special characters in BibTeX
titles and names are escaped.

## Examples

``` r
x <- head(bd_search("bees"), 3)
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
cat(bd_cite(x, "ris"), sep = "\n")
#> TY  - DATA
#> TI  - EuPPollNet v1.3.0 — European plant–pollinator networks
#> DO  - 10.1111/geb.70000
#> UR  - https://doi.org/10.1111/geb.70000
#> ER  - 
#> TY  - DATA
#> TI  - Global pollination network compilation (Doré et al. 2020; Parra et al.)
#> DO  - 10.1111/gcb.15474
#> UR  - https://doi.org/10.1111/gcb.15474
#> ER  - 
#> TY  - DATA
#> TI  - Kashmir Himalaya plant–pollinator meta-network (Flora 2022)
#> DO  - 10.1016/j.flora.2022.152197
#> UR  - https://doi.org/10.1016/j.flora.2022.152197
#> ER  - 
```
