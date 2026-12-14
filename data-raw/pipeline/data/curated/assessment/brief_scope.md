# Assessment of records about biodiversity datasets, step 1: scope

You assess each row of `input_scope.csv` (in this folder) against the scope definition below, from the fields of the
row (title, description, subject keywords, repository, year and link) and your general knowledge of the resource. Do
not open the links or search the web. Work alone: do not read any file other than the files of this folder named in
these instructions.

## Scope

A dataset is in scope when its records describe living organisms: taxa and checklists, traits, interactions,
distributions and range maps, abundance and monitoring, movement, behaviour and physiology, population genetics, DNA
barcodes and eDNA surveys, and images or sound of organisms. Research data products built from occurrence records,
such as range maps, checklists and distribution models, are in scope, and so are field, farm and aquaculture data on
cultivated and domesticated organisms. Out of scope are occurrence records published through GBIF or OBIS, whether as
registered datasets or as downloads, exports and other copies of their records; satellite, airborne and drone imagery
and the products derived from it, hyperspectral and multispectral measurements, LiDAR data, environmental layers (land
cover, land use, climate, soil, vegetation indices, gridded crop yields) and climate proxies; national production and
price statistics; genomes, transcriptomes and gene-expression, proteome, metabolome, microbiome and metagenome data;
clinical, laboratory-animal, feed, food and chemistry records; software-only records, articles, theses and other text
documents; DOIs of single specimens, strains or result tables; and data about anything other than organisms, such as
people, economies, physics, astronomy, engineering, materials or art.

A row is IN SCOPE when it is a dataset (or a data resource such as a database, atlas or monitoring programme) that is in
scope by this definition, and OUT OF SCOPE otherwise.

## Output

Write `output_scope_X.csv` (X is the letter given to you) in this folder: UTF-8, comma-separated, quoted where needed,
one row per row of `input_scope.csv`, in the same order, with exactly these columns:

- `row_id`: copied from `input_scope.csv`.
- `in_scope`: `Y`, `N` or `U` (unsure: the fields do not allow a decision).
- `out_of_scope_reason`: only when `in_scope` is `N`, one of: `not data`, `GBIF or OBIS occurrence records`, `single specimen, strain or result table`, `remote sensing or environmental layer`, `molecular`, `clinical, laboratory-animal or chemistry`, `not about organisms`, `other`.
- `organisms`: the organisms the data cover, in a few words (empty when not in scope).
- `evidence`: one short sentence saying which field supports the decision (for example "Title: ...").

Check that the file has one row per input row and that every `in_scope` value is Y, N or U. Write this file before you
open the files of step 2, and do not change it afterwards.
