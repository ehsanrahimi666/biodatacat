# scidata_miner

Python pipeline that harvests dataset records from data journals and data repositories, finds articles in other
journals that state where their data are deposited, removes genomic, molecular, biomedical and chemistry records,
scores the remaining records against topic vocabularies and writes them to `out/master.csv`, with summaries in Word
and Excel files.

The records of its run of 9-10 September 2026 form the scidata_miner tier (`A_miner`) of the global catalogue of
biodiversity datasets. The catalogue pipeline in `data-raw/pipeline` of this repository reads `out/master.csv`
through `src/inputs.py`, without abstracts.

## Run

```bash
pip install -r requirements.txt
export SCIDATA_MINER_MAILTO=name@example.org   # contact address sent to the APIs (OpenAlex and Crossref polite pool)

python run_pipeline.py --self-test         # offline installation check (a few seconds)
python run_pipeline.py --verify-journals   # shows what each journal ISSN resolves to
python run_pipeline.py                     # all stages, publication years 2016-2026
```

No API key is required. Each stage writes one file in `out/` and is skipped when that file exists, so an interrupted
run resumes; `--stage report` rebuilds only the summaries (offline, without the contact address) and `--redo <stage>`
repeats a stage. An optional
Zenodo personal access token in the environment variable `ZENODO_TOKEN` raises the Zenodo page size from 25 to 100
records; it is sent as a request header and is not written to the cache or the logs.

## Stages

1. **Data journals**: whole-journal harvest through OpenAlex, Crossref and Europe PMC, merged on DOI; errata are
   dropped and the Data Records sections are searched for repository DOIs. The journals are listed in
   `config.DATA_JOURNALS`.
2. **Repositories**: Dryad, GBIF, DataCite (which covers Zenodo, figshare, PANGAEA, Dataverse, OSF, the NASA DAACs
   and other repositories) and Zenodo, searched with the terms in `config.SEARCH_TERMS` for each topic. The article
   behind each Dryad, Zenodo and DataCite record is resolved through OpenAlex.
3. **Deep learning**: Hugging Face Hub and the repositories, searched with `config.DL_SEARCH_TERMS` (image, video,
   audio, point-cloud and spectral datasets with labels, boxes, masks or benchmark splits).
4. **Articles in other journals**: Europe PMC full-text search for topic vocabulary together with a data-availability
   statement; the data availability statements are read from the open-access full text. The Europe PMC data-links
   service can add the datasets linked to each article (`USE_DATALINKS` in `run_pipeline.py`, off by default and in
   the catalogue run).
5. **Report**: merge, exclude, score, link articles and datasets, and write the outputs.

## Outputs

| File | Content |
|---|---|
| `master.csv`, `master.jsonl` | Every catalogued record with all columns. |
| `master.xlsx` | The same records in Excel, up to 60,000 rows (selected and most useful records first). |
| `excluded.csv` | Genomic, molecular, biomedical and chemistry records that were removed, with the reason. |
| `summary_report.docx` | Flow of records (harvested, excluded, relevant, linked), one section per topic, keyword tables, repositories, articles with data and methods. |
| `summary_deep_learning.docx` | The same for datasets ready for deep learning, with modality and annotation. |
| `summary_by_topic.xlsx`, `summary_deep_learning.xlsx` | The 200 highest-scoring records per topic, one sheet each. |
| `topics/<topic>.xlsx`, `topics/<topic>.csv`, `topics/<topic>.docx` | Every retained record that matches a topic, with tables by scope, source, data kind and year. |
| `journal_<name>.jsonl`, `repositories.jsonl`, `dl_datasets.jsonl`, `articles_with_data.jsonl` | Stage files (resume points). |

## What each record provides (`data_kind`, `data_summary`)

Both columns are rule-based. `data_kind` is classified from vocabulary (annotated images, species occurrence records,
interaction network, trait database, gridded raster, time series, literature-compiled database and others; GBIF and
Hugging Face metadata are used directly). `data_summary` is the abstract sentence that most resembles a dataset
description, followed by the taxa, extent, years, resolution and size that the text states.

## Exclusions

A record is removed when its title matches a genomic or molecular marker (genome, transcriptome, RNA-seq,
metabarcoding, eDNA, microbiome and others), a biomedical or clinical marker (patients, MRI, cancer and others) or a
chemistry marker (SMILES, docking, drug and others), or when such vocabulary dominates the abstract (at least three
hits and at least as many as the hits of the core topics). Removed records are listed in `excluded.csv` with the
reason. `EXCLUDE_CATEGORIES = ()` in `config.py` keeps them.

## Scoring columns

`relevance` (lexicon of 9 topics), `selected`, `spatial_scope` (gazetteer, title first), `dl_ready`, `dl_modality`,
`dl_annotation`, `dl_score`, `usefulness` (0.40 relevance + 0.25 scope + 0.15 impact + 0.10 link + 0.10 recency; used
for ranking only), `dataset_doi`, `dataset_links`, `dataset_repositories` and `article_doi`.

## Diagnostics

`python -m scidata_miner inspect out/journal_scientific-data.jsonl` prints the field coverage of a stage file
(abstracts, OpenAlex fields, keywords, PMCIDs, links, types, sources and relevance bands).

## Limitations

- Screening is lexical, so relevant records can be missed and irrelevant ones kept.
- Spatial scope and readiness for deep learning are heuristics; both are exported as columns.
- Europe PMC covers the PubMed subset of the literature; articles whose only data are supplementary files on a
  publisher's site are not found.
- Dataset links are candidates and are not resolved or licence-checked.

## Tests

```bash
pytest tests -q   # 51 offline tests, including an end-to-end run against a simulated network
```
