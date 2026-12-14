# Global catalogue of biodiversity datasets

One row per dataset that names living organisms (versions, copies, parts and identical titles merged), with a link
and basic metadata: taxon groups, data types, realms, regions, licence, access route and source. Occurrence
records published through GBIF or OBIS (both listed once as resources) and copies of them, single specimens,
remote-sensing products, environmental layers, climate proxies, software, and molecular, clinical and chemistry
records are excluded. The specification, with the full scope definition, is config/catalogue.yaml.

## Sources
- DataCite dataset and collection records whose title or subject keywords name an organism group
  (data/raw_full/datacite_*.jsonl.gz; harvested with src/harvest_full.py on 11 December 2026 UTC; queries in
  logs/harvest_query.txt).
- The scidata_miner harvest of data journals, repositories and articles with data statements
  (data/inputs/miner_records.csv.gz, written by src/inputs.py without abstracts; the modification times of the
  pipeline's output files, which date the harvest, are in data/inputs/miner_stage_files.csv). The pipeline that harvested
  these records is in the folder scidata_miner of code.zip (data-raw/scidata_miner in the biodatacat repository);
  its README.md describes how to run it.
- A library of global ecology datasets (data/inputs/library_list.csv, written by src/inputs.py), with the
  reviewed decisions in data/curated/library_review.csv and DOI corrections in
  data/curated/library_doi_corrections.csv.
- Web resources from the re3data registry, a curated list and web searches
  (data/curated/web_resources_all.csv, built by src/curate_web.py; tag corrections in
  data/curated/web_corrections.csv).
- Datasets with documented data problems (data/curated/known_issues.csv).
- The validation sample (data/curated/validation_sample.csv, keyed by DOI or link) and its two independent
  assessments against the scope definition from titles and descriptions (data/curated/validation_assessment_a.csv
  and validation_assessment_b.csv), and the sample of harvested records removed by the screening
  (data/curated/recall_sample.csv) with the two assessments of these records (recall_assessment_a.csv and
  recall_assessment_b.csv). The files of the two assessments (instructions of the scope and group steps, which
  contain the scope definition of config/catalogue.yaml, the records shown and the outputs) are in
  data/curated/assessment, and the keys that link each row to its record are in data/curated/assessment_keys;
  both are written and read by src/assessment_files.py.
- The DOI prefixes of the excluded DataCite clients (data/curated/excluded_client_prefixes.csv, from the DataCite
  API on 15 December 2026), used to remove scidata_miner records of these clients.
- The identifiers of the entries of the previous release (data/inputs/entry_ids_previous.csv.gz, written by
  src/previous_ids.py from catalogue.csv.gz of release 1.0.0), so that entries keep their identifiers.
- GBIF Backbone Taxonomy of 2023-08-28 (https://doi.org/10.15468/39omei), downloaded by src/taxonomy.py
  from the dated URL in the configuration and checked against data/external/backbone_simple.sha256.

## Run
Python 3.13 with the packages in requirements.txt (pip install -r requirements.txt); R 4.3 or later with
jsonlite for the package example (R CMD INSTALL package/biodatacat_0.2.0.tar.gz). Place the
datacite_*.jsonl.gz files of the release in data/raw_full. src/taxonomy.py downloads the GBIF Backbone file
(about 490 MB) on the first run. LIBRARY_ROOT (the library folder) is needed only to copy the library list and
the scidata_miner records again (python run_all.py --inputs). logs/environment.txt lists the versions of
Python, R and the packages that produced the release.

    python run_all.py              # rebuild from the saved harvest and web table
    python run_all.py --harvest    # new harvest and link checks, then rebuild
    python src/reproduce.py DIR    # rebuild in the empty folder DIR and compare all outputs
    python src/assessment_files.py prepare    # draw both validation samples and write the files of the assessments
    python src/assessment_files.py merge      # labels of each assessment from its outputs (data/curated/assessment)
    python src/validation_summary.py LABELLED.csv    # in-scope shares from a sample labelled by hand with the form

run_all.py and src/reproduce.py do not repeat the two assessments: src/validation_assess.py computes the
estimates from the saved assessment files in data/curated.

## Outputs
- data/derived/catalogue.csv.gz: the catalogue (fields described in the README.md of the data deposit).
- data/derived/screened_out.csv.gz: each harvested record removed by the screening, with the rule that removed it.
- output/full/: screening counts (flow_table.csv), coverage checks, summary tables of the core set,
  entry sets by tier, the validation sample with its assessment (validation_entries.csv) and the in-scope shares
  estimated from it (validation_estimates.csv), the assessed removed records (recall_entries.csv) and the
  estimated number of removed records in scope (recall_estimates.csv), and the sample as a workbook (labelling_sample.xlsx) with a
  form for labelling it by hand (validation_sample.html).
- output/figures/: figures (600 dpi PNG and PDF).
- package/: source archive of the R package biodatacat, which searches the catalogue
  (https://github.com/ehsanrahimi666/biodatacat), and run_example.R, the search example of the description.
- release/: data and code files for deposit (src/release.py).
- logs/: harvest log and queries, data audit, data lineage, recount and reproducibility checks, and the
  software environment (src/environment.py).
