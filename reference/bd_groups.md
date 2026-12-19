# Names understood by the search

Common and scientific names of taxon groups, parts of groups and topics
(aliases) mapped to the catalogue's groups (several groups separated by
"\|" for names such as "vertebrates"; "\*" for topics searched in all
entries), with the related groups included when `related = TRUE` in
[`bd_search()`](https://ehsanrahimi666.github.io/biodatacat/reference/bd_search.md),
text patterns for single species (`pattern`) and text patterns that
narrow a group to the entries mentioning a part of it (`narrow`), such
as seabirds among birds. Patterns are Perl-compatible regular
expressions matched without regard to case against titles and
descriptions.

## Usage

``` r
bd_groups()
```

## Value

A data frame with columns `alias`, `group`, `related`, `pattern` and
`narrow`.

## Examples

``` r
head(bd_groups())
#>      alias   group     related pattern
#> 1  mammals mammals multi_taxon    <NA>
#> 2   mammal mammals multi_taxon    <NA>
#> 3 mammalia mammals multi_taxon    <NA>
#> 4  rodents mammals multi_taxon    <NA>
#> 5     bats mammals multi_taxon    <NA>
#> 6 primates mammals multi_taxon    <NA>
#>                                                                                                                                                                                                                                                             narrow
#> 1                                                                                                                                                                                                                                                             <NA>
#> 2                                                                                                                                                                                                                                                             <NA>
#> 3                                                                                                                                                                                                                                                             <NA>
#> 4 \\b(rodents?|rodentia|mice|mouse|rats?|voles?|squirrels?|gerbils?|hamsters?|lemmings?|chipmunks?|marmots?|beavers?|porcupines?|capybaras?|jerboas?|dormice|dormouse|muskrats?|gophers?|agoutis?|chinchillas?|guinea pigs?|murid\\w*|cricetid\\w*|sciurid\\w*)\\b
#> 5                                                                                                                                   \\b((?-i:(?!BATS?\\b))bats?|chiroptera\\w*|flying fox(es)?|pipistrell\\w*|myotis|rhinolophus|vespertilion\\w*|pteropod\\w*)\\b
#> 6                                                  \\b(primates?|monkeys?|apes?|lemurs?|chimpanzees?|gorillas?|orang-?utans?|macaques?|baboons?|gibbons?|marmosets?|tamarins?|capuchins?|colobus|galagos?|loris(es)?|tarsiers?|bonobos?|macaca|pan troglodytes)\\b
```
