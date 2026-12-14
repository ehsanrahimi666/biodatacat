# Assessment of records about biodiversity datasets, step 2: taxon groups

Each row of `input_groups.csv` (in this folder) is an entry of a catalogue of biodiversity datasets with the taxon
groups that the catalogue's rules assigned (column `groups`). Judge whether these groups are right, from the fields of
the row and your general knowledge of the resource. Do not open the links or search the web, and do not change the
output of step 1.

Write `output_groups_X.csv` (X is the letter given to you) in this folder: UTF-8, comma-separated, quoted where needed,
one row per row of `input_groups.csv`, in the same order, with exactly these columns:

- `row_id`: copied from `input_groups.csv`.
- `groups_check`: `Y` if `groups` lists the organism groups the dataset covers, `P` if it is partly right (a group
  missing or one too many), `N` if it is wrong, or `NA` if the record holds no data on organisms.
- `groups_should_be`: when `groups_check` is `P` or `N`, the right groups, separated by semicolons, from:
  mammals, birds, reptiles, amphibians, fishes, bees, butterflies_moths, beetles, other_insects, arachnids, crustaceans, molluscs, cnidarians, other_invertebrates, vascular_plants, bryophytes, algae_protists, fungi_lichens, microorganisms, pollinators, multi_taxon.
- `evidence`: one short sentence saying which field supports the decision.

Check that the file has one row per input row.
