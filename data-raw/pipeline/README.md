# Global catalogue of biodiversity datasets

One row per dataset about living organisms (versions, copies, parts and identical titles merged), with a link
and basic metadata: taxon groups, data types, realms, regions, licence, access route and source. Occurrence
datasets registered with GBIF or OBIS (both listed once as resources), remote-sensing products,
environmental layers, climate proxies, software, and molecular, clinical and chemistry records are excluded.
The specification is config/catalogue.yaml.

## Sources
- DataCite dataset and collection records whose title or subject keywords name an organism group
  (data/raw_full/datacite_*.jsonl.gz; harvested with src/harvest_full.py on 11 December 2026 UTC; queries in
  logs/harvest_query.txt).
- The scidata_miner harvest of data journals, repositories and articles with data statements
  (data/inputs/miner_records.csv.gz, written by src/inputs.py without abstracts).
- A library of global ecology datasets (data/inputs/library_list.csv, written by src/inputs.py), with the
  reviewed decisions in data/curated/library_review.csv and DOI corrections in
  data/curated/library_doi_corrections.csv.
- Web resources from the re3data registry, a curated list and web searches
  (data/curated/web_resources_all.csv, built by src/curate_web.py; tag corrections in
  data/curated/web_corrections.csv).
- Datasets with documented data problems (data/curated/known_issues.csv).
- The validation sample (data/curated/validation_sample.csv, keyed by DOI or link) and its
  assessment against the scope definition from titles and descriptions (data/curated/validation_assessment.csv).
- GBIF Backbone Taxonomy of 2023-08-28 (https://doi.org/10.15468/39omei), downloaded by src/taxonomy.py
  from the dated URL in the configuration and checked against data/external/backbone_simple.sha256.

## Run
Python 3.13 with the packages in requirements.txt (pip install -r requirements.txt); R 4.3 or later with
jsonlite for the package example (R CMD INSTALL package/biodatacat_0.1.0.tar.gz). Place the
datacite_*.jsonl.gz files of the release in data/raw_full. src/taxonomy.py downloads the GBIF Backbone file
(about 490 MB) on the first run. LIBRARY_ROOT (the library folder) is needed only to copy the library list and
the scidata_miner records again (python run_all.py --inputs). logs/environment.txt lists the versions of
Python, R and the packages that produced the release.

    python run_all.py              # rebuild from the saved harvest and web table
    python run_all.py --harvest    # new harvest and link checks, then rebuild
    python src/reproduce.py DIR    # rebuild in the empty folder DIR and compare all outputs
    python src/validation_summary.py LABELLED.csv    # in-scope shares from a sample labelled by hand with the form

## Outputs
- data/derived/catalogue.csv.gz: the catalogue (fields described in the README.md of the data deposit).
- output/full/: screening counts (flow_table.csv), coverage checks, summary tables of the core set,
  entry sets by tier, the validation sample with its assessment (validation_entries.csv) and the in-scope shares
  estimated from it (validation_estimates.csv), and the sample as a workbook (labelling_sample.xlsx) with a
  form for labelling it by hand (validation_sample.html).
- output/figures/: figures (600 dpi PNG and PDF).
- package/: source archive of the R package biodatacat, which searches the catalogue
  (https://github.com/ehsanrahimi666/biodatacat), and run_example.R, the search example of the description.
- release/: data and code files for deposit (src/release.py).
- logs/: harvest log and queries, data audit, data lineage, recount and reproducibility checks, and the
  software environment (src/environment.py).
