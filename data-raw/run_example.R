# Example workflow of the biodatacat package on the full catalogue release.
# Inputs:  data/derived/catalogue.csv.gz (full release)
# Outputs: output/full/package_example.csv (steps, code and number of entries returned),
#          output/full/example_marine_fish_movement.ris (citations of the final selection)
# Run from the project folder: Rscript package/run_example.R

library(biodatacat)

catalogue <- bd_catalogue("data/derived/catalogue.csv.gz")
fish <- bd_search("fish", data = catalogue)
fish_direct <- fish[fish$match == "group", ]
marine <- bd_filter(fish_direct, realm = "marine", core = TRUE)
moving <- bd_filter(marine, type = "movement_tracking", years = c(2015, 2026))
bd_cite(moving, format = "ris", file = "output/full/example_marine_fish_movement.ris")

steps <- data.frame(
  step = c("Search a group", "Keep the group itself", "Keep marine datasets of the core set", "Filter data type and years", "Export citations"),
  code = c('bd_search("fish")', 'subset(x, match == "group")', 'bd_filter(x, realm = "marine", core = TRUE)',
           'bd_filter(x, type = "movement_tracking", years = c(2015, 2026))', 'bd_cite(x, "ris", file = ...)'),
  result = c(sprintf("%s entries", format(nrow(fish), big.mark = ",")),
             sprintf("%s entries", format(nrow(fish_direct), big.mark = ",")),
             sprintf("%s entries", format(nrow(marine), big.mark = ",")),
             sprintf("%s entries", format(nrow(moving), big.mark = ",")),
             sprintf("%s RIS records", format(nrow(moving), big.mark = ",")))
)
write.csv(steps, "output/full/package_example.csv", row.names = FALSE)
print(steps)
