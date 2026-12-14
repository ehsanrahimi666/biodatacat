"""Assemble the files of a catalogue release for deposit in a data repository.

Data files: the catalogue, the web resources with their verification (with the reviewed tag corrections applied),
the screening counts, the coverage checks, the harvested DataCite records, a README that describes every field and a
manifest with the size and checksums of every file. Code files (code.zip): the scripts, the configuration, the curated
tables, the inputs, the Natural Earth boundaries, the build logs and the R package source archive.
Inputs
    data/derived/catalogue.csv.gz, data/raw_full/datacite_*.jsonl.gz, data/curated/*.csv, data/inputs/*,
    data/external/*, output/full/*.csv, logs/*, package/biodatacat_*.tar.gz
Outputs
    release/data/* (the files to deposit, including code.zip and MANIFEST.csv), release/code/* (content of code.zip)
Run
    python src/release.py
"""
import hashlib
import pathlib
import shutil
import sys
import zipfile

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
MIT = """MIT License

Copyright (c) 2026 Ehsan Rahimi and Chuleui Jung

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""
CC_BY = """The data files of this release are licensed under the Creative Commons Attribution 4.0 International licence
(CC BY 4.0): https://creativecommons.org/licenses/by/4.0/legalcode

Copyright (c) 2026 Ehsan Rahimi and Chuleui Jung
"""
REL = ROOT / "release"
RELEASE = {"version": "1.0.1", "doi": "10.5281/zenodo.25175188"}
FIELDS = [
    ("entry_id", "Identifier of the entry (BDC-000001 ...). An entry keeps the identifier of the same dataset in the "
                 "previous release (same DOI or link, a shared member DOI, or for library and web entries the same "
                 "name); "
                 "new entries are numbered after the highest identifier of that release, and identifiers of removed "
                 "entries are not reused."),
    ("tier", "Source of the entry: A_repository (DataCite repository datasets), A_miner (datasets found by the "
             "scidata_miner pipeline in data journals, articles with data statements, Dryad, Zenodo, DataCite and the "
             "Hugging Face Hub, that are not entries of the DataCite tier; some carry DOIs of excluded DataCite "
             "clients, whose other records are out of scope), L_library (library of global ecology datasets) or B_web "
             "(databases, atlases and monitoring programmes)."),
    ("title", "Title of the dataset or resource."),
    ("link", "Link: DOI address (https://doi.org/...) of the dataset, or its web address; for A_miner entries whose "
             "data statement names no dataset DOI or usable dataset address (data in the article, or in a code repository "
             "such as GitHub without a recorded address), the DOI address or another web address of the article."),
    ("doi", "DOI of the representative record; for files of a Dataverse dataset, the DOI of that dataset."),
    ("member_dois", "DOIs of the records merged into the entry (versions, copies and parts), separated by semicolons; "
                    "for A_miner entries, the DOI of the article or dataset record and the dataset DOIs named in its "
                    "data statement, which can include source datasets that the study used; for library and web entries, "
                    "the DOI of the entry."),
    ("n_records", "Number of records merged into the entry."),
    ("repository", "Repository or host."),
    ("publisher", "Publisher as given in the metadata."),
    ("client", "DataCite client of the representative record."),
    ("year", "Publication year; for republished copies, the year of the copy."),
    ("creators", "First three creators, separated by semicolons ('et al.' when there are more), decoded from "
                 "character entities; names without letters are left out."),
    ("groups", "Taxon groups, separated by semicolons."),
    ("group_basis", "Basis of the group assignment: title, scientific name, subjects or curated. A title that names "
                    "organisms only by generic terms (such as species, biodiversity or plankton) counts as title, also "
                    "when the groups come from the subjects."),
    ("data_types", "Data types, separated by semicolons ('unclassified' when no data type is recognised)."),
    ("realms", "Marine, freshwater or terrestrial, separated by semicolons ('not stated' when no realm is named)."),
    ("extent", "Extent class: global (the title or subjects call the data global, worldwide or of the world; for "
               "re3data web resources, the registry description), "
               "multi-continent (two or more continents named, directly or through countries), regional (one continent, "
               "or oceans without a second continent), continental and national (web resources only, set by hand: one "
               "continent, one country) or not stated."),
    ("regions", "Continents or oceans named, separated by semicolons: for DataCite entries in the title, subjects, "
                "places and the first 600 characters of the description; for scidata_miner entries in the title, "
                "keywords and places; for library and web entries in their curated record or re3data registry record. "
                "Continents are also read from country names. Ocean and country names are read only when written with an initial capital "
                "(as Atlantic, Indian Ocean or Kenya), so titles or phrases in capitals give none, except USA and UK "
                "(continent names are read in any case). Phrases such as Atlantic Forest, New South Wales or African "
                "elephant are ignored, and ambiguous country names (Georgia, Turkey, Chad, Jordan, Guinea, Niger, "
                "Dominica, Mali, Oman, Togo) are not read. Ocean names are also read from species names such as Atlantic "
                "salmon or Pacific oyster "
                "and from regional names such as Mid-Atlantic or 'Pacific islands' with a lower-case second word. "
                "'Mediterranean' counts as the sea only with a marine term or one of a list of words for aquatic life "
                "(words beginning with fish, plankton or benth, corals, seagrass, turtles, lagoons and others), which can "
                "come from a "
                "subject such as 'Agriculture, forestry and fisheries'."),
    ("licence_class", "Licence group: CC0, CC BY (any), CC BY-NC (any), OGL, other or not stated (rights that give only "
                      "an access statement count as not stated)."),
    ("access_route", "Access route: for repository records from their rights statements (open_download, embargoed, "
                     "restricted, closed, data_request or conditions; 'see link' when the statements give no route); "
                     "for web resources open_download, registration, data_request, licence_form, view_online, "
                     "conditions or 'see link'; for other entries the route stated by the source (restricted or closed) or "
                     "'see link'."),
    ("supplement", "True for supplementary files and supporting information, tables or figures of a single "
                   "article, and for articles found through Europe PMC that hold the data of one study."),
    ("record_class", "dataset; literature extract (tables, figures, appendices and taxonomic treatments extracted "
                     "from articles into the Biodiversity Literature Repository); single-sample series (tree-ring "
                     "series of single wood samples, one DOI each); station series (Environmental Data Initiative "
                     "records with one DOI per station, taxon and variable); fossil site record (fossil pollen "
                     "and microfossil records of sediment cores and drilling sites, one DOI per core or site); item "
                     "series (items of a title series with one DOI per sample, site, station, specimen, object, file, "
                     "month or taxon page, and numbered parts of a dataset); republished copy (copies of datasets of US agencies "
                     "published by ICPSR, which republishes datasets of other archives; the original can also be an "
                     "entry); or machine-learning platform record (records of Kaggle, IEEE DataPort and the Hugging "
                     "Face Hub, which include derived and test sets and copies of data published elsewhere)."),
    ("related_paper_dois", "DOIs of related works named in the metadata of repository records, mostly articles that the "
                           "dataset supplements; some are other datasets. DOIs already in member_dois are not repeated, so "
                           "the article DOI of an A_miner entry is in member_dois. The semicolon inside SICI DOIs of "
                           "older articles (...2.0.CO;2) is written as %3b (lower case, as all DOIs here) in this "
                           "column and in member_dois, because semicolons separate the values of these columns. SICI DOIs "
                           "that the source metadata cut before their end are left out."),
    ("sources", "Sources that list the entry."),
    ("citations", "Citation count reported by DataCite or the source."),
    ("views", "View count reported by DataCite."),
    ("downloads", "Download count reported by DataCite or the source."),
    ("description", "For A_repository entries, the first 400 characters of the description of the DataCite record. For "
                    "A_miner entries, the summary written by scidata_miner: the data type and keywords, and for records "
                    "of Zenodo, Dryad and DataCite (metadata released under CC0) the opening of the dataset description; "
                    "for other sources only the data type and keywords. Empty for library and web entries without a "
                    "description."),
    ("known_issue", "Documented data problem of the dataset (data/curated/known_issues.csv in code.zip)."),
    ("year_flag", "'implausible year' for publication years after the release year or before 1700."),
    ("core", "True for entries of the core set: groups named in the title, by a scientific name or through curation, "
             "excluding supplements, literature extracts, the four kinds of series, republished copies and "
             "machine-learning platform records."),
]


def web_table() -> pd.DataFrame:
    web = C.web_resources_table()
    # Only the links of the curated resources were requested on the date given; other rows keep their source record.
    web.loc[web["source"] != "curated", "date_checked"] = ""
    return web


def digest(path: pathlib.Path, algorithm: str) -> str:
    h = hashlib.new(algorithm)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


def zip_folder(folder: pathlib.Path, dest: pathlib.Path) -> None:
    """Zip a folder with fixed timestamps and sorted names, so that the same files give the same archive."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(p for p in folder.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(str(pathlib.PurePosixPath("code") / f.relative_to(folder).as_posix()),
                                   date_time=(2026, 12, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, f.read_bytes())


def harvest_files() -> list[pathlib.Path]:
    """The DataCite harvest files, checked against the checksums recorded by the last build."""
    lineage = pd.read_csv(ROOT / "logs" / "data_lineage_full.csv", dtype=str, keep_default_na=False)
    recorded = {pathlib.Path(r["inputs"]).name: r["sha256"] for _, r in lineage.iterrows()
                if r["output"] == "(input)" and r["inputs"].startswith("data/raw_full/")}
    files = sorted((ROOT / "data" / "raw_full").glob("datacite_*.jsonl.gz"))
    if sorted(f.name for f in files) != sorted(recorded):
        raise ValueError("harvest files differ from the inputs of the last build")
    for f in files:
        if digest(f, "sha256") != recorded[f.name]:
            raise ValueError(f"{f.name} changed after the last build")
    return files


def main() -> None:
    if REL.exists():
        shutil.rmtree(REL)
    data, code = REL / "data", REL / "code"
    data.mkdir(parents=True)
    code.mkdir()
    cat = pd.read_csv(ROOT / "data" / "derived" / "catalogue.csv.gz", dtype=str, keep_default_na=False)
    missing = [c for c, _ in FIELDS if c not in cat.columns]
    extra = [c for c in cat.columns if c not in dict(FIELDS)]
    if missing or extra:
        raise ValueError(f"field list does not match the catalogue: missing {missing}, undocumented {extra}")
    shutil.copy2(ROOT / "data" / "derived" / "catalogue.csv.gz", data / "catalogue.csv.gz")
    web = web_table()
    web.to_csv(data / "web_resources.csv", index=False, encoding="utf-8")
    shutil.copy2(ROOT / "output" / "full" / "flow_table.csv", data / "screening_counts.csv")
    shutil.copy2(ROOT / "output" / "full" / "coverage_library.csv", data / "library_coverage.csv")
    cov = pd.read_csv(ROOT / "output" / "full" / "coverage_web.csv", dtype=str, keep_default_na=False)
    cov["source"] = cov["source"].replace({"pilot": "web_search"})
    cov.to_csv(data / "web_coverage.csv", index=False, encoding="utf-8")
    shutil.copy2(ROOT / "data" / "derived" / "screened_out.csv.gz", data / "screened_out.csv.gz")
    lines = ["# Global catalogue of biodiversity datasets: data files", "",
             f"Release {RELEASE['version']}, DOI {RELEASE['doi']}.", "",
             " ".join(C.CFG["scope"]["definition"].split()) + " "
             "Entries are selected by rules: DataCite records by client, record type, title "
             "and subjects; scidata_miner records by source (GBIF records are removed), by the data labels of that pipeline, "
             "by title and by an organism group named in the title or keywords; web resources by rules on re3data "
             "registry records and by review; library datasets by folder and by review (the rules are in "
             "config/catalogue.yaml and the scripts in src/, in code.zip). Remote-sensing data, environmental layers and climate proxies are "
             "recognised mostly by words in titles, so records that describe them in other words, such as reflectance "
             "spectra, terrestrial laser scans, point clouds or aerial photography, can remain, and some core-set "
             "entries hold only environmental measurements made at sites named after organisms or habitats, such as "
             "coral reefs. Titles that use tree in computing or medical senses that the rules do not list, such as "
             "B+-trees, LSM-trees or coronary trees, are assigned to plants; satellite and drone products named in "
             "spellings that the rules miss, such as PlanetScope, WorldView or UAVs, can remain; and Movebank tracking "
             "packages whose titles mention remote sensing or satellite images were removed. The core column marks the entries whose group is named in the title, by a scientific name or "
             "through curation and which are not supplements of single articles or in one of the flagged record "
             "classes. Links of web resources taken from re3data are given as recorded in the registry; some of these "
             "sites refuse automated requests or return server errors.", "",
             f"catalogue.csv.gz: {len(cat):,} entries, one per dataset (UTF-8, comma-separated, gzip-compressed).",
             "web_resources.csv: databases, atlases and monitoring programmes with link verification.",
             "screening_counts.csv: records removed and kept at each screening and merging step.",
             "screened_out.csv.gz: each harvested DataCite record removed by the screening, with the rule that removed it.",
             "library_coverage.csv, web_coverage.csv: whether each library dataset and web resource was found by the "
             "automatic sources.",
             "datacite_*.jsonl.gz: the DataCite records harvested for this release, one JSON record per line, by "
             "publication-year partition.",
             "code.zip: code, configuration and inputs that build the catalogue (see below).",
             "MANIFEST.csv: size, MD5 and SHA-256 checksum of every file.",
             "LICENSE: the CC BY 4.0 licence of the data files; the code in code.zip carries its own MIT licence "
             "(LICENSE in code.zip).", "",
             "Licence: Creative Commons Attribution 4.0 International (CC BY 4.0). Descriptions of repository records come "
             "from DataCite, Zenodo and Dryad metadata, which are released under CC0.", "",
             "The R package biodatacat (https://github.com/ehsanrahimi666/biodatacat) downloads this file and searches "
             "it by taxon group, part of a group, topic, scientific name, DOI or text.", "",
             "Code files: code.zip holds the scripts, configuration and curated tables that build the catalogue, the "
             "summary tables that the scripts write (output/full, from which the counts of the data descriptor are taken), the "
             "source of the R package, and the scidata_miner pipeline (folder scidata_miner) that harvested data journals, "
             "repositories and articles with data statements; its data/inputs folder holds the library list, the scidata_miner records "
             "(without abstracts), the modification times of the scidata_miner output files (miner_stage_files.csv) and "
             "the identifiers of the entries of release 1.0.0 (entry_ids_previous.csv.gz, written by "
             "src/previous_ids.py from catalogue.csv.gz of https://doi.org/10.5281/zenodo.25124249) that the scripts "
             "read. The datacite_*.jsonl.gz files are the DataCite records "
             "harvested on 11 December 2026 (UTC); place them in data/raw_full of the unzipped code folder and run "
             "python run_all.py to rebuild the catalogue (instructions in README.md of code.zip).", "",
             "## Fields of catalogue.csv.gz", ""]
    lines += [f"- {c}: {d}" for c, d in FIELDS]
    added = int((cov["outcome"] == "added").sum())
    lines += ["", "## Columns of the other tables", "",
              f"web_resources.csv lists all {len(web):,} web resources considered, including resources listed twice; "
              f"{added:,} became catalogue entries, and web_coverage.csv gives the outcome of each. Columns: entry_name, "
              "link, host, groups, data_types, realm, extent and regions (as assigned to the resource; the catalogue "
              "sorts realms and drops multi_taxon beside a taxonomic group); access_route (as curated; "
              "the catalogue writes 'see link' for 'unknown' and empty values); licence (licence names given by the registry "
              "or the provider; the catalogue groups them in licence_class); doi "
              "(when the resource has one); verification (the re3data record, the HTTP response used to check the link, or the "
              "search result that gave the link); "
              "date_checked (date of the link check of curated resources); notes; source (curated, web_search or "
              "re3data).", "",
              "datacite_*.jsonl.gz: one JSON object per DataCite record with the fields doi; client (DataCite client "
              "identifier); url (landing page); resource_type_general and resource_type; title (first title); creators (the "
              "first ten creator names) and n_creators (number of creators); publisher; year (publication year); subjects "
              "(subject keywords); description (first description, cut at 1,500 characters); rights (rights statements); "
              "related (related identifiers with relation type, identifier and identifier type); version; registered "
              "(registration date); citations, views and downloads (counts reported by DataCite); and places (geographic "
              "locations).", "",
              "screening_counts.csv: source (DataCite, scidata_miner, library or all tiers), step, in and out "
              "(records or entries before and after the step, given for steps that change a total), removed and note. "
              "For the DataCite rows, removed gives the records removed by each rule, listed in the order in which the "
              "rules are applied (each record is counted at the first rule that removes it); the row 'harvested' gives the "
              "number of DOIs harvested and 'records about organisms after exclusions' the number retained.", "",
              "screened_out.csv.gz: doi, client (DataCite client identifier), reason (the first rule that removed the "
              "record: an excluded client, a client resource listed once, an excluded series of a client's records, "
              "museum objects, text records, a record published through a GBIF IPT, an occurrence download, a copy of GBIF "
              "or OBIS records named in its title, a digital "
              "specimen, an exclusion rule on the title, no organism group in title or subjects, a file of a dataset "
              "excluded by its title, a version of a dataset excluded by its title, social-science records of a republisher, or a record without a title) and title. "
              "Records that named no organism group but were added to the catalogue through the data papers and "
              "harvested datasets are not listed.", "",
              "library_coverage.csv: topic (folder of the library), dataset, dois (DOIs listed for it), found (True or "
              "False), method (DOI, name or review), found_in (tiers of the entries found), matched_titles (titles of "
              "the entries found), review (the decision of the manual review) and listings (number of library listings "
              "of the dataset).", "",
              "web_coverage.csv: entry_name, source and doi of each web resource; found_by_automatic_sources (True or "
              "False: True when the resource itself was found by DOI) and found_by (DOI, or name when only records "
              "of the same name were found, such as copies or descriptions of the resource); found_in (tiers of the "
              "entries found); inactive (True for resources marked offline, closed or moved in re3data or in the "
              "curated list); out_of_scope (reason, when out of scope); out_of_scope_class (subject class of the "
              "reason); outcome (added, already an entry, inactive or out of scope)."]
    (data / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    skip = shutil.ignore_patterns("__pycache__", "harvest.py", "build.py", "build_manuscript.py", "manuscript_docx.py",
                                  "pilot.yaml")
    for d in ["src", "config"]:
        shutil.copytree(ROOT / d, code / d, ignore=skip)
    shutil.copytree(ROOT / "data" / "inputs", code / "data" / "inputs")
    (code / "data" / "external" / "naturalearth").mkdir(parents=True)
    shutil.copy2(ROOT / "data" / "external" / "backbone_simple.sha256", code / "data" / "external")
    for f in (ROOT / "data" / "external" / "naturalearth").glob("*.zip"):
        shutil.copy2(f, code / "data" / "external" / "naturalearth" / f.name)
    (code / "data" / "raw_full").mkdir()
    (code / "data" / "raw_full" / "README.md").write_text(
        "Place the datacite_*.jsonl.gz files of the release in this folder before running run_all.py.\n", encoding="utf-8")
    (code / "logs").mkdir()
    for f in ["harvest_full_log.csv", "harvest_query.txt", "data_audit_full.md", "data_lineage_full.csv",
              "recount.csv", "reproducibility_check.csv", "environment.txt"]:
        shutil.copy2(ROOT / "logs" / f, code / "logs" / f)
    (code / "output" / "full").mkdir(parents=True)
    for f in sorted((ROOT / "output" / "full").glob("*.csv")):
        shutil.copy2(f, code / "output" / "full" / f.name)
    (code / "LICENSE").write_text(MIT, encoding="utf-8")
    (data / "LICENSE").write_text(CC_BY, encoding="utf-8")
    (code / "package").mkdir()
    shutil.copy2(ROOT / "package" / "run_example.R", code / "package" / "run_example.R")
    shutil.copytree(ROOT / "data" / "curated", code / "data" / "curated")
    for f in ["README.md", "requirements.txt", "run_all.py"]:
        shutil.copy2(ROOT / f, code / f)
    for f in (ROOT / "package").glob("biodatacat_*.tar.gz"):
        shutil.copy2(f, code / "package" / f.name)
    shutil.copytree(ROOT / "scidata_miner", code / "scidata_miner",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "out", ".cache"))
    for f in harvest_files():
        shutil.copy2(f, data / f.name)
    zip_folder(code, data / "code.zip")
    rows = [{"file": f.name, "bytes": f.stat().st_size, "md5": digest(f, "md5"), "sha256": digest(f, "sha256")}
            for f in sorted(data.iterdir()) if f.is_file()]
    pd.DataFrame(rows).to_csv(data / "MANIFEST.csv", index=False)
    for r in rows:
        print(f"{r['file']}\t{r['bytes'] / 1e6:.2f} MB\t{r['md5']}")


if __name__ == "__main__":
    main()
