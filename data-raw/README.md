# Code that builds the catalogue

`pipeline/` holds the Python code that builds the catalogue read by biodatacat:
the DataCite harvest, the screening and classification rules
(`pipeline/config/catalogue.yaml`), the merging of versions, copies and parts,
the matching of the library datasets and web resources, the summary tables and
figures, and the release files. The same code is archived with each catalogue
release on Zenodo (all releases: <https://doi.org/10.5281/zenodo.25124248>), together with
the saved DataCite harvest that it reads.

To rebuild a release, unpack the code archive of the Zenodo record (it also
holds `data/inputs/`, the library list and the scidata_miner records that the
build reads), place the harvest files of the record in `data/raw_full/`,
install the Python packages listed in `requirements.txt` and run

    python run_all.py              # rebuild from the saved harvest
    python run_all.py --harvest    # new DataCite harvest, then rebuild
    python src/reproduce.py DIR    # rebuild in the empty folder DIR and compare all outputs

`scidata_miner/` holds the Python pipeline that harvested data journals,
repositories and articles with data statements; the records of its run of
9-10 September 2026 are the scidata_miner tier (`A_miner`) of the catalogue,
read by `pipeline/src/inputs.py` from its `out/master.csv`. Its own README
describes how to run it. The same code is in `code.zip` of each catalogue
release from 1.0.1.

Other scripts in this folder:

- `groups.py` writes `inst/extdata/groups.csv`, the names understood by
  `bd_search()` with their groups and text patterns.
- `package_figures.py` draws the logo and the workflow figure in `man/figures/`.
- `releases.py` writes `inst/extdata/releases.csv`, the table of releases read
  by `bd_releases()` and `bd_download()`.
- `run_example.R` repeats the search example of the catalogue description on the
  full release.

`inst/extdata/catalogue_example.csv.gz` (the example subset) and
`inst/extdata/excluded_clients.csv` are written by `pipeline/src/package_data.py`.
