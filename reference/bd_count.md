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
  in each of its values.

## Value

A data frame with the values of `by` and the number of entries, largest
first.

## Examples

``` r
bd_count(bd_search("birds"), "data_types")
#> Reading the example subset shipped with the package; download the full catalogue once with bd_download().
#>              data_types entries
#> 1          unclassified     192
#> 2  abundance_monitoring     173
#> 3          interactions     113
#> 4  physiology_behaviour     107
#> 5   distribution_ranges     105
#> 6          images_sound      90
#> 7                traits      76
#> 8     movement_tracking      66
#> 9   pathogens_parasites      49
#> 10            phylogeny      31
#> 11              genetic      27
#> 12  checklists_taxonomy      20
```
