# Count catalogue entries by a column

Count catalogue entries by a column

## Usage

``` r
bd_count(x, by = "groups")
```

## Arguments

- x:

  A catalogue data frame.

- by:

  Column to count by; multi-valued columns ("groups", "data_types",
  "realms", "regions") are split at semicolons, so an entry counts once
  in each of its values. "decade" counts by decade of publication.

## Value

A data frame with the values of `by` and the number of entries, largest
first (decades in time order).

## Examples

``` r
bd_count(bd_search("birds", data = bd_catalogue()), "data_types")
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
#>              data_types entries
#> 1  abundance_monitoring     176
#> 2          unclassified     151
#> 3  physiology_behaviour     137
#> 4          interactions     122
#> 5   distribution_ranges     120
#> 6                traits      84
#> 7          images_sound      74
#> 8     movement_tracking      62
#> 9   pathogens_parasites      52
#> 10              genetic      37
#> 11  checklists_taxonomy      28
#> 12            phylogeny      28
```
