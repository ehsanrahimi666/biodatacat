"""Build the global catalogue of biodiversity datasets (all living organisms).

What it does
    1. Streams the DataCite harvest (data/raw_full), removes out-of-scope records (config/catalogue.yaml),
       assigns taxon groups (common names, and scientific names through the GBIF Backbone species names),
       data types, realms and regions, and merges versions, copies, parts and identical titles so that each
       dataset is one entry.
    2. Adds datasets from the scidata_miner records that the harvest missed (data papers, papers with data
       statements, machine-learning datasets).
    3. Adds the library datasets (with reviewed decisions and DOI corrections) and the web resources that the
       automatic sources do not contain, and removes any entry that shares a DOI with an earlier one.
    4. Writes coverage checks, summary and gap tables, the data audit and lineage (the validation sample is drawn by
       labelling_sample(), called from src/validation_assess.py).
Inputs
    config/catalogue.yaml; data/raw_full/*.jsonl.gz; data/derived/genus_groups.csv, species_groups.csv.gz and
    species_per_group.csv (src/taxonomy.py); data/inputs/miner_records.csv.gz and library_list.csv
    (src/inputs.py); data/inputs/entry_ids_previous.csv.gz (identifiers of the previous release, src/previous_ids.py);
    data/curated/web_resources_all.csv, web_corrections.csv, library_review.csv, library_doi_corrections.csv and
    known_issues.csv
Outputs
    data/derived/catalogue.csv.gz, data/derived/screened_out.csv.gz (each harvested record removed by the
    screening, with its rule), output/full/*.csv, logs/data_audit_full.md, logs/data_lineage_full.csv
Run
    python src/build_full.py
"""
from __future__ import annotations

import collections
import datetime as dt
import gzip
import hashlib
import json
import pathlib
import re
import sys
import unicodedata

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import common as C  # noqa: E402

ROOT = C.ROOT
CFG = C.CFG
BM, DC, D = CFG["benchmarks"], CFG["datacite"], CFG["deduplication"]
OUT = ROOT / "output" / "full"
TODAY = dt.date.today().isoformat()
# A DOI in free text. SICI DOIs of older journal articles hold brackets and a semicolon
# (10.1672/0277-5212(2007)27[1:WSOFFV]2.0.CO;2) and are matched whole; the semicolon is written as %3B in the
# catalogue, where semicolons separate the values of a column.
DOI_RX = re.compile(r"10\.\d{4,9}/\d{4}-\d{3}[\dx]\(\d{4}\)[^\s;,|\"'<>]*?\]2\.0\.co;2(?:-[0-9a-z])?"
                    r"|10\.\d{4,9}/(?:[^\s;,|\"'<>\]\)(\u2026#]|\([^\s()<>]*\))+", re.IGNORECASE)
# A SICI DOI cut before its end ('10.1672/0277-5212(2007)27', '10.1890/1540-9295(2007)5[365:angoce]2.0'): an ISSN
# and year in brackets without the closing '...]2.0.co;2'; DOIs of prefixes that end with an ISSN, year and number
# (doi_issn_year_prefixes in the configuration) are complete
TRUNCATED_SICI = re.compile(r"^(?!" + "|".join(re.escape(p) for p in D["doi_issn_year_prefixes"]) + r")"
                            r"10\.\d{4,9}/\d{4}-\d{3}[\dx]\(\d{4}\)(?!.*(\]|>|%5d)2\.\d\.co)", re.IGNORECASE)
IS_DOI = re.compile(r"^10\.\d{4,9}/\S+$")
REPO_NAMES = {"cern.zenodo": "Zenodo", "dryad.dryad": "Dryad", "figshare.ars": "Figshare",
              "bl.mendeley": "Mendeley Data", "pangaea.repository": "PANGAEA", "edi.edi": "Environmental Data Initiative",
              "bl.nerc": "NERC EDS", "usda.usda": "USDA Ag Data Commons", "gdcc.harvard-dv": "Harvard Dataverse"}
TITLE_PREFIX = re.compile(r"^(data from|data and code (from|for)|datasets? (for|from|of)|data for|supporting data (for|from)|"
                          r"supplementary (material|data|information) (from|for)|replication data for|metadata "
                          r"(record )?for)\s*:?\s*", re.I)
TITLE_SUFFIX = re.compile(r"\s*(\[(superseded|deprecated|old version|retracted)\]|\(?\bv(ersion)?\.?\s?\d+(\.\d+)*\)?\.?|"
                          r"[.:,-]?\s*\(?data ?set\)?)$", re.I)
ACRONYM = re.compile(r"^[A-Za-z0-9-]{2,15}\s*[:\u2013\u2014-]\s+(?=\S.{24,})")
ITEM_OF_ARTICLE = re.compile(CFG["classification"]["literature_extract"]["item"], re.I)
TREATMENT_TITLE = re.compile(CFG["classification"]["literature_extract"]["treatment"], re.I)
SINGLE_SAMPLE = re.compile(CFG["classification"]["single_sample_series"], re.I)
STATION = CFG["classification"]["station_series"]
STATION_TITLE = re.compile(STATION["title"], re.I)
FOSSIL_SITE = re.compile(CFG["classification"]["fossil_site_record"], re.I)
MICROFOSSIL = re.compile(CFG["classification"]["fossil_microfossil"], re.I)
LIVING = re.compile(CFG["classification"]["living_assemblage"], re.I)
FILE_EXT = re.compile(r"\.(docx?|xlsx?|csv|txt|pdf|zip|rds|rdata|r|py|tiff?|jpe?g|png|nc|shp|json|xml)$", re.I)
DATAVERSE = D["dataverse_clients"]
IPT_TYPES = set(DC["ipt_resource_types"])
REPUBLISHERS = set(D["republisher_clients"])
TEXT_TYPES = {re.sub(r"[^a-z]", "", t.lower()) for t in DC["text_resource_types"]}
TEXT_TYPE_DATA_CLIENTS = set(DC["text_type_data_clients"])
PARENT_OF: dict[str, str] = {}
SUPPLEMENT_ANYWHERE = re.compile(r"\bsupplement(al|ary) (material|information|data|files?|tables?)\s+(for|of|to)\b|"
                                 r"\bsupplement(al|ary)[ _](tables?|figures?|fig\.?|materials?|data|files?|information)[ _]?s?\d+\b", re.I)
SUPPLEMENT_TITLE = re.compile(r"^\(?(supplement(?!ation|ed\b|ing\b|(al|ary)[ _](feed\w*|food|irrigation|light\w*|nutrition|"
                              r"sampl\w*|surveys?|grasshoppers?|plantings?|watering|stocking|monitoring))|"
                              r"supporting information|additional file|moesm\d+|appendix|table s\d|"
                              r"figure s\d|fig\.? s\d|s\d+ (table|fig\.?|figure|file|data|dataset|appendix|text|video|movie)\b|"
                              r"data[_ ]sheet|"
                              r"movie s\d|video s\d|(table|figure|fig\.?)\s*[a-z]?\d+[a-z]?(?![a-z0-9]))", re.I)
# "Supplemental grasshopper sampling" and similar titles describe extra fieldwork, not supplementary files
NOT_SUPPLEMENT = re.compile(r"\bsupplement(al|ary) (?!(materials?|data|information|files?|tables?|figures?|text)\b)[\w ]{0,40}?"
                            r"\b(sampl\w*|surveys?|feed\w*|plantings?|irrigation|watering|stocking|monitoring)\b", re.I)
SUPPLEMENT_END = re.compile(r"\((supplementary |supplemental )?(table|figure|fig\.?|appendix)\s*s?[a-z]?\d+[a-z]?\)\s*$", re.I)
SUPPLEMENT_CLIENTS = set(DC["supplement_clients"])
EXCLUDED_CREATORS = {c.casefold() for c in DC["exclude_creators"]}
# Series of records of clients that also hold research datasets (publisher or title)
CLIENT_SERIES = {c: {"publishers": {p.casefold() for p in v.get("publishers", [])},
                     "titles": re.compile(v["titles"], re.I) if v.get("titles") else None}
                 for c, v in DC["exclude_client_records"].items()}
# Clients excluded because their resource is listed once, or because they mint one DOI per specimen or strain
LISTED_ONCE = {c for c, why in DC["exclude_clients"].items() if re.search(r"listed once|web resources|one DOI per", why)}
OBJECT_TITLES = re.compile(DC["exclude_object_titles"], re.I)
OBJECT_DESCRIPTIONS = re.compile(DC["exclude_object_descriptions"], re.I)
TEXT_CREATORS = re.compile(DC["text_creators"], re.I)
TAXON_PAGE_ONLY = set(DC["taxon_page_only_clients"])
ML_PLATFORM_CLIENTS = set(DC["ml_platform_clients"])
ML_PLATFORM = "machine-learning platform record"
MONTHS = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|"
                    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b")
IGNORED_SUBJECT = re.compile(DC["ignored_subjects"], re.I)
COPY_CREATORS = re.compile(D["republisher_copy_creators"], re.I)
SELF_DEPOSIT_SOCIAL = re.compile(D["self_deposit_social_terms"], re.I)
# A title that is a scientific name only (genus, epithet, authorship and infraspecific names), as the pages of a flora
_NAME_TOKEN = r"\(?[A-ZÀ-Þ][A-Za-zÀ-ɏ.'’-]*\)?"
_AUTHOR = rf"(?: {_NAME_TOKEN}(?:,? (?:&|ex|et|in|and|al\.?\)?|{_NAME_TOKEN}))*(?:, \d{{4}})?)?(?: (?:s\.\s?l\.|s\.\s?str\.|auct\.|agg\.))?"
TAXON_PAGE = re.compile(rf"^([A-Z][a-z]+) (?:× ?)?([a-z][a-z-]+){_AUTHOR}(?: (?:subsp|ssp|var|f)\. [a-z][a-z-]+{_AUTHOR})*$")
FLOW: list[dict] = []
LINEAGE: list[dict] = []
# DOIs of DataCite records removed by the screening (excluded clients, resource types and uploaders, IPT records and
# occurrence downloads, text records, title rules and social-science records); scidata_miner records whose dataset
# is one of them are removed too (the dataset itself is out of scope or listed once).
SCREENED_OUT: set[str] = set()
# Normalised titles of the DataCite records removed as out of scope by their content (museum objects, excluded series,
# title rules, files of excluded datasets, social-science records): scidata_miner records with the same title describe
# the same dataset and are removed too. Records removed by client, as text records or because their resource is listed
# once are not used: an article or data paper can share the title of a thesis or of a record of an excluded client.
SCREENED_TITLES: set[str] = set()
# One row per harvested record removed by the screening: DOI, client, rule and title (data/derived/screened_out.csv.gz)
SCREEN_LOG: list[tuple] = []
# DOIs that other records name as their parent: the concept DOI of versions (IsVersionOf, HasVersion, version suffixes),
# the collection of a part (IsPartOf) and the dataset of a Dataverse file
PARENT_DOIS: set[str] = set()
# DOIs of versions that a newer version of the same dataset replaces (the source of IsPreviousVersionOf and the target
# of IsNewVersionOf): ranked after the newer versions when the record that represents a dataset is chosen
SUPERSEDED: set[str] = set()


def screen_out(r: dict, reason: str, out_of_scope: bool = True) -> None:
    """Record a harvested record removed by the screening."""
    SCREEN_LOG.append((r["doi"], r["client"], reason, plain_title(r["title"] or "")))
    if reason != "no organism group in title or subjects":
        SCREENED_OUT.add(r["doi"])
    if out_of_scope:
        nt = norm_title(r["title"] or "")
        if len(nt) >= 25:
            SCREENED_TITLES.add(nt)


def log_step(source: str, step: str, n_in: int, n_out: int, note: str = "") -> None:
    FLOW.append({"source": source, "step": step, "in": n_in, "out": n_out, "removed": n_in - n_out, "note": note})
    print(f"[{source}] {step}: {n_in} -> {n_out}", flush=True)


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


DOI_SHAPE = re.compile(r"^10\.\d{4,9}/[^\s&#?]+$")


def clean_doi(s) -> str:
    """A DOI taken from a related identifier, without a query or fragment after it, without the '(0123456789()'
    added by some publisher pages, and without unbalanced closing brackets or punctuation at the end. A DOI that
    still holds an HTML entity or a space fails DOI_SHAPE."""
    d = dashes(norm_doi(s))
    d = re.split(r"[?#]", d, maxsplit=1)[0]
    d = d.replace("(0123456789()", "")
    while d and (d[-1] in ".,;:" or (d[-1] == ")" and d.count("(") < d.count(")"))):
        d = d[:-1]
    return d


def norm_doi(s) -> str:
    s = str(s or "").strip().lower()
    s = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", s)
    return s.rstrip(".")


def dois_in(*texts) -> set[str]:
    """DOIs in free text, with the semicolon of SICI DOIs written as %3B. Parentheses are part of a DOI when they are
    balanced (10.1016/s2542-5196(24)00021-4); a fragment (#...) ends it; SICI DOIs cut before their end are left out."""
    found = {norm_doi(m).replace(";", "%3B") for t in texts for m in DOI_RX.findall(str(t or ""))}
    return {d for d in found if not TRUNCATED_SICI.match(d)}


LANDING_PAGES = [(re.compile(r"zenodo\.org/records?/(\d+)", re.I), "10.5281/zenodo.{0}"),
                 (re.compile(r"data\.mendeley\.com/datasets/([a-z0-9]+)/(\d+)", re.I), "10.17632/{0}.{1}"),
                 (re.compile(r"figshare\.com/articles/(?:[^\s?#]*/)?(\d{5,})(?:/\d+)?(?=[/?#\s;|]|$)", re.I),
                  "10.6084/m9.figshare.{0}")]


def landing_dois(*texts) -> set[str]:
    """DOIs of Zenodo, Mendeley Data and Figshare records given by the address of their landing page."""
    return {f.format(*m.groups()).lower() for t in texts for rxp, f in LANDING_PAGES for m in rxp.finditer(str(t or ""))}


def version_base(client: str, doi: str) -> str:
    """DOI of the dataset of a version DOI (the DOI without its version suffix), or the DOI itself."""
    pattern = D["version_suffixes"].get(client, D["version_suffixes"]["*"])
    return re.sub(pattern, "", doi)


def version_number(client: str, doi: str) -> int:
    """Number of the version suffix of a DOI (0 without one): the newest version ranks first."""
    if version_base(client, doi) == doi:
        return 0
    m = re.search(r"(\d+)$", doi)
    return int(m.group(1)) if m else 0


def plain_title(t: str) -> str:
    """Title without markup, character entities (also when escaped more than once) and line breaks."""
    return C.strip_markup(t)


def norm_title(t: str) -> str:
    """Title key for matching: plain text, lower case, without prefixes such as 'Data from', a leading acronym,
    file extensions, version labels and a trailing 'dataset'."""
    t = FILE_EXT.sub("", plain_title(t))
    t = TITLE_PREFIX.sub("", t)
    t = ACRONYM.sub("", t)
    for _ in range(2):
        t = TITLE_SUFFIX.sub("", t).strip()
    t = re.sub(r"[^a-z0-9 ]+", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()


def demojibake(s: str) -> str:
    """Text whose UTF-8 bytes were read as Latin-1 ('PÃ¶yry'), repaired ('Pöyry'); other text unchanged."""
    if re.search("[\u00c2\u00c3][\u0080-\u00bf]", s):
        try:
            return s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    return s


def first_surname(creators: list) -> str:
    """Surname of the first creator without accents: 'Surname, Given', 'Surname A.B.' or 'Given Surname'. Commas,
    semicolons and full stops around the name are ignored (', Rota'), and letters of any script are kept (names in
    Chinese or Cyrillic characters)."""
    if not creators:
        return ""
    c = unicodedata.normalize("NFKD", demojibake(str(creators[0]))).strip(" ,;.")
    c = "".join(ch for ch in c if not unicodedata.combining(ch))
    parts = c.split()
    if "," in c:
        s = c.split(",")[0]
    elif len(parts) >= 2 and re.fullmatch(r"([A-Z]\.?-?){1,4}", parts[-1]):
        s = parts[0]
    else:
        s = parts[-1] if parts else ""
    return re.sub(r"[\W\d_]", "", s.lower())


def first_name_words(creators: list) -> str:
    """Words of the first creator's name in alphabetical order, without accents and initials: 'Souvairan Pierre' and
    'Souvairan, Pierre' give the same key, so that name-order variants of one person are matched."""
    if not creators:
        return ""
    c = unicodedata.normalize("NFKD", demojibake(str(creators[0]))).lower()
    c = "".join(ch for ch in c if not unicodedata.combining(ch))
    words = sorted({w for w in re.findall(r"[^\W\d_]+", c) if len(w) >= 2})
    return " ".join(words) if len(words) >= 2 else ""


def record_class(client: str, title: str) -> str:
    """Record class: literature extract, station series, fossil site record, single-sample series or dataset."""
    lit = CFG["classification"]["literature_extract"]
    if client in lit["clients"] and (ITEM_OF_ARTICLE.match(title) or TREATMENT_TITLE.search(title)):
        return "literature extract"
    if client in STATION["clients"] and STATION_TITLE.search(title):
        return "station series"
    if FOSSIL_SITE.search(title) or (MICROFOSSIL.search(title) and not LIVING.search(title)):
        return "fossil site record"
    if SINGLE_SAMPLE.search(title):
        return "single-sample series"
    return "dataset"


def access_route(rights: list) -> str:
    """Access route of a repository record from its rights statements (COAR access rights, licences and
    repository statements such as PANGAEA's restricted-access notice)."""
    s = " ".join(str(x) for x in (rights or []) if x).lower()
    if "closedaccess" in s or "closed access" in s:
        return "closed"
    if "restrictedaccess" in s or "restricted access" in s or "access is restricted" in s:
        return "restricted"
    if "embargoedaccess" in s or "embargoed access" in s:
        return "embargoed"
    if "contact principal investigator" in s or "gain access" in s:
        return "data_request"
    if C.licence_class(rights) in ("CC0", "CC BY (any)", "CC BY-NC (any)", "OGL") or "openaccess" in s or "open access" in s:
        return "open_download"
    if any(k in s for k in ("constraints", "custom terms", "subject to", "terms and conditions", "conditions")):
        return "conditions"
    return "see link"


def publication_year(year, client: str):
    """Years of clients that record the Thai Buddhist era are converted to the common era."""
    y = pd.to_numeric(year, errors="coerce")
    if client in CFG["buddhist_era_clients"] and pd.notna(y) and y > CFG["release_year"]:
        return int(y) - 543
    return year


# --------------------------------------------------------------------------------------------- #
# 1. DataCite harvest
# --------------------------------------------------------------------------------------------- #
def read_datacite(genus_groups: dict[str, str]) -> pd.DataFrame:
    seen: set[str] = set()
    counts = collections.Counter()
    rows = []
    excluded_by_title: set[str] = set()
    for path in sorted((ROOT / "data" / "raw_full").glob("datacite_*.jsonl.gz")):
        LINEAGE.append({"output": "(input)", "inputs": f"data/raw_full/{path.name}", "script": "src/harvest_full.py",
                        "sha256": sha256(path)})
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                doi = r["doi"]
                if doi in seen:
                    counts["duplicate DOI across partitions"] += 1
                    continue
                seen.add(doi)
                counts["harvested"] += 1
                title = r["title"] or ""
                if r["resource_type"] in DC["exclude_resource_types"] or r["client"] in DC["exclude_clients"] or r["client"].startswith(tuple(DC["exclude_client_prefixes"])):
                    counts["specimen-level or excluded client"] += 1
                    policy = r["client"] in LISTED_ONCE or r["client"].startswith(tuple(DC["exclude_client_prefixes"]))
                    screen_out(r, "digital specimen" if r["resource_type"] in DC["exclude_resource_types"]
                               else ("excluded client (listed once)" if policy else "excluded client"), False)
                    continue
                series = CLIENT_SERIES.get(r["client"])
                if series and ((r["publisher"] or "").strip().casefold() in series["publishers"]
                               or (series["titles"] and series["titles"].search(plain_title(title)))):
                    counts["specimen-level or excluded client"] += 1
                    screen_out(r, "excluded series of a client")
                    continue
                if (any(str(c).strip().casefold() in EXCLUDED_CREATORS for c in r["creators"] or [])
                        or OBJECT_TITLES.search(title) or OBJECT_DESCRIPTIONS.search(r["description"] or "")):
                    counts["3D models, scans and photographs of museum objects"] += 1
                    screen_out(r, "museum objects")
                    continue
                rtype = (r["resource_type"] or "").strip().lower()
                if rtype in IPT_TYPES and (rtype != "metadata" or re.search(DC["ipt_metadata_clients"], r["client"])):
                    counts["published through a GBIF IPT"] += 1
                    screen_out(r, "published through a GBIF IPT", False)
                    continue
                text_type = re.sub(r"[^a-z]", "", rtype) in TEXT_TYPES and r["client"] not in TEXT_TYPE_DATA_CLIENTS
                if (text_type or any(p in title.lower() for p in DC["text_title_patterns"])
                        or any(TEXT_CREATORS.search(str(c).strip()) for c in r["creators"] or [])
                        or (r["client"] in TAXON_PAGE_ONLY
                            and not TAXON_PAGE.match(re.sub(r"\s+", " ", plain_title(title)).strip()))):
                    counts["theses, reports and other text records"] += 1
                    screen_out(r, "text records", False)
                    continue
                if any(p in title.lower() for p in DC["exclude_title_patterns"]):
                    counts["occurrence download"] += 1
                    screen_out(r, "occurrence download", False)
                    continue
                if C.occurrence_copy(title):
                    counts["copies of GBIF or OBIS occurrence records"] += 1
                    screen_out(r, "copy of GBIF or OBIS records")
                    continue
                reason = C.exclusion_reason(title, genus_groups)
                if reason:
                    counts[f"excluded: {reason}"] += 1
                    excluded_by_title.add(doi)
                    screen_out(r, f"excluded: {reason}")
                    continue
                subjects = "; ".join(s for s in r["subjects"] if not IGNORED_SUBJECT.match(str(s).strip()))
                groups, basis = C.taxon_groups(title, subjects, genus_groups)
                if not groups:
                    counts["no organism group in title or subjects"] += 1
                    screen_out(r, "no organism group in title or subjects", False)
                    continue
                desc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r["description"] or ""))
                text = f"{title} {subjects} {desc}"
                extent, regs = C.regions(f"{title} {subjects} {' '.join(r['places'])} {desc[:600]}", scope=f"{title} {subjects}")
                publisher = r["publisher"] or ""
                rows.append({
                    "doi": doi, "client": r["client"], "publisher": publisher, "title": title,
                    "creators": r["creators"], "n_creators": r["n_creators"], "year": publication_year(r["year"], r["client"]),
                    "subjects": subjects[:500], "description": desc[:400], "related": r["related"],
                    "registered": r["registered"] or "", "citations": r["citations"], "views": r["views"],
                    "downloads": r["downloads"], "rights": r["rights"], "resource_type_general": r["resource_type_general"],
                    "groups": groups, "group_basis": basis, "data_types": C.data_types(text), "realms": C.realms(text),
                    "extent": extent, "regions": regs,
                    "supplement": bool((SUPPLEMENT_TITLE.match(plain_title(title)) or SUPPLEMENT_ANYWHERE.search(plain_title(title))
                                        or SUPPLEMENT_END.search(plain_title(title))
                                        or ITEM_OF_ARTICLE.match(plain_title(title)))
                                       and not NOT_SUPPLEMENT.search(plain_title(title)))
                                  or (r["client"] == "figshare.ars" and publisher.lower() != "figshare")
                                  or r["client"] in SUPPLEMENT_CLIENTS,
                    "record_class": ML_PLATFORM if r["client"] in ML_PLATFORM_CLIENTS else record_class(r["client"], plain_title(title)),
                })
    # Files of Dataverse datasets share the screening decision on their dataset's title.
    files_out = [r["client"] in DATAVERSE and r["doi"].count("/") == DATAVERSE[r["client"]] + 1
                 and r["doi"].rsplit("/", 1)[0] in excluded_by_title for r in rows]
    counts["file of a dataset excluded by its title"] = int(sum(files_out))
    for r, out in zip(rows, files_out):
        if out:
            screen_out(r, "file of a dataset excluded by its title")
    rows = [r for r, out in zip(rows, files_out) if not out]

    # Versions of a Figshare, Mendeley Data or Zenodo record share the screening decision on the title of the record
    # of the dataset (the DOI without the version suffix, or the Zenodo concept DOI), which carries the latest metadata.
    def version_parent(r: dict) -> str:
        base = version_base(r["client"], r["doi"])
        if base != r["doi"]:
            return base
        if r["client"] == "cern.zenodo":
            for x in r["related"]:
                if x.get("relation") == "IsVersionOf" and (x.get("id_type") or "").upper() == "DOI":
                    return norm_doi(x.get("id"))
        return ""

    versions_out = [version_parent(r) in excluded_by_title for r in rows]
    counts["version of a dataset excluded by its title"] = int(sum(versions_out))
    for r, out in zip(rows, versions_out):
        if out:
            screen_out(r, "version of a dataset excluded by its title")
    rows = [r for r, out in zip(rows, versions_out) if not out]
    order = ["duplicate DOI across partitions", "harvested", "specimen-level or excluded client",
             "3D models, scans and photographs of museum objects",
             "published through a GBIF IPT", "theses, reports and other text records", "occurrence download",
             "copies of GBIF or OBIS occurrence records"]
    order += [f"excluded: {r}" for r in ("spam", "molecular", "biomedical", "chemistry", "astronomy", "software", "engineering",
                                         "remote sensing", "paleoclimate proxy", "collector attribution",
                                         "environmental layer")]
    order += ["no organism group in title or subjects", "file of a dataset excluded by its title",
              "version of a dataset excluded by its title"]
    for k in [k for k in order if k in counts] + [k for k in counts if k not in order]:  # in the order the rules apply
        FLOW.append({"source": "DataCite", "step": k, "in": "", "out": "", "removed": counts[k], "note": ""})
    print(dict(counts), flush=True)
    return pd.DataFrame(rows)


def cluster(df: pd.DataFrame) -> pd.DataFrame:
    """Union-find over DOIs: versions, copies, parts of collections and identical titles."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    dois = set(df["doi"])
    part_clients = set(D["part_merge_clients"])
    for doi, client, related in zip(df["doi"], df["client"], df["related"]):
        find(doi)
        if client in DATAVERSE and doi.count("/") == DATAVERSE[client] + 1:
            PARENT_OF[doi] = doi.rsplit("/", 1)[0]
            union(doi, PARENT_OF[doi])
            PARENT_DOIS.add(PARENT_OF[doi])
        base = version_base(client, doi)
        if base != doi:
            union(doi, base)
            PARENT_DOIS.add(base)
        for r in related:
            if (r.get("id_type") or "").upper() != "DOI":
                continue
            tgt = norm_doi(r.get("id"))
            rel = r.get("relation")
            if rel in D["version_relations"]:
                union(doi, tgt)
                if rel == "IsVersionOf":
                    PARENT_DOIS.add(tgt)
                elif rel == "HasVersion":
                    PARENT_DOIS.add(doi)
                elif rel == "IsPreviousVersionOf":
                    SUPERSEDED.add(doi)
                elif rel == "IsNewVersionOf":
                    SUPERSEDED.add(tgt)
            elif rel in D["copy_relations"] and tgt in dois:
                union(doi, tgt)
            elif rel == D["part_relation"] and client in part_clients and tgt in dois:
                union(doi, tgt)
                PARENT_DOIS.add(tgt)
    keyed = collections.defaultdict(list)
    for doi, title, creators, year, client in zip(df["doi"], df["title"], df["creators"], df["year"], df["client"]):
        nt, fs, names = norm_title(title), first_surname(creators), first_name_words(creators)
        if len(nt) >= 15 and fs:
            keyed[(nt, fs)].append((int(year) if str(year).isdigit() else 0, doi, client))
        if len(nt) >= 15 and names:
            keyed[(nt, "words:" + names)].append((int(year) if str(year).isdigit() else 0, doi, client))
    for members in keyed.values():
        for _, d, _ in members[1:]:
            union(members[0][1], d)
    # Copies held by archives that republish records of other repositories (e.g. ICPSR copies of agency datasets):
    # identical normalised title of at least 25 characters, in any year (some copies are registered years later).
    republishers = set(D["republisher_clients"])
    by_title = collections.defaultdict(list)
    for doi, title, year, client in zip(df["doi"], df["title"], df["year"], df["client"]):
        nt = norm_title(title)
        if len(nt) >= 25:
            by_title[nt].append((int(year) if str(year).isdigit() else 0, doi, client))
    for nt_key, members in by_title.items():
        copies = [m for m in members if m[2] in republishers]
        originals = [m for m in members if m[2] not in republishers]
        for y, d, _ in copies:
            near = originals
            if near:
                union(near[0][1], d)
    return df.assign(cluster=[find(d) for d in df["doi"]])


def item_series(entries: pd.DataFrame, names) -> pd.Series:
    """Entries that are items of a title series with one DOI per item (sample, site, station, specimen, file or taxon).

    Titles are reduced to a template in which every token that contains a digit (and, when configured, every month
    name) is replaced; a template shared by at
    least `min_digit_template` entries of one repository client marks a series. Titles that share the text before
    their first colon or bar in at least `min_prefix` entries of one client also form a series (except clients and
    generic prefixes listed in the configuration). Titles that are a scientific name only (a species of the GBIF
    Backbone, or a genus of one group, with its authorship) in at least `taxon_page_min` entries of one client are the
    pages of a flora or fauna, one DOI per taxon. Supplements and other record classes are left as they are."""
    cfg = CFG["classification"]["item_series"]
    cand = (entries["record_class"] == "dataset") & ~entries["supplement"].astype(bool)
    plain = entries["title"].map(plain_title).str.lower()
    if cfg.get("month_names_as_digits"):
        plain_d = plain.map(lambda t: MONTHS.sub("#", t))
    else:
        plain_d = plain
    digit = plain_d.map(lambda t: re.sub(r"\s+", " ", re.sub(r"\S*\d\S*", "#", t)).strip())
    has_digit = plain.str.contains(r"\d", regex=True)
    key1 = entries["client"] + "|" + digit
    n1 = key1[cand & has_digit].value_counts()
    mark = cand & has_digit & key1.map(n1).fillna(0).ge(cfg["min_digit_template"])
    generic = set(cfg["generic_prefixes"])
    prefix = plain.map(lambda t: TITLE_PREFIX.sub("", t)).str.extract(r"^([^:|]{3,80}?)\s*[:|]\s*\S", expand=False).fillna("")
    prefix = prefix.str.strip()
    ok = cand & (prefix != "") & ~prefix.isin(generic) & ~entries["client"].isin(cfg["prefix_exclude_clients"])
    key2 = entries["client"] + "|" + prefix
    n2 = key2[ok].value_counts()
    mark |= ok & key2.map(n2).fillna(0).ge(cfg["min_prefix"])
    for pattern in cfg.get("title_patterns", []):
        rx_ = re.compile(pattern)
        mark |= cand & plain.map(lambda t: bool(rx_.search(t)))

    def taxon_page(t: str) -> bool:
        m = TAXON_PAGE.match(t)
        return bool(m) and f"{m.group(1)} {m.group(2)}" in names.species

    page = (cand & ~entries["client"].isin(cfg["taxon_page_exclude_clients"])
            & entries["title"].map(lambda t: taxon_page(re.sub(r"\s+", " ", plain_title(t)).strip())))
    n3 = entries.loc[page, "client"].value_counts()
    mark |= page & entries["client"].map(n3).fillna(0).ge(cfg["taxon_page_min"])
    return mark


def aggregate(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, g in df.groupby("cluster", sort=False):
        recs = g.to_dict("records")
        clients = {r["client"] for r in recs}
        members = {r["doi"] for r in recs}

        def rank(r):
            is_copy = (r["client"] == "cern.zenodo" and "dryad.dryad" in clients) or (
                r["client"] in REPUBLISHERS and bool(clients - REPUBLISHERS))
            # a member that no other record names as its parent ranks after one that is named (versions after
            # their concept record, parts after their collection)
            is_part = r["doi"] not in PARENT_DOIS and bool(PARENT_DOIS & members)
            return (is_copy, is_part, r["doi"] in SUPERSEDED, -version_number(r["client"], r["doi"]),
                    r["resource_type_general"] != "Collection",
                    str(r["registered"]))
        rep = min(recs, key=rank)
        best = min(C.BASIS_ORDER.get(r["group_basis"], 9) for r in recs)
        strong = [r for r in recs if C.BASIS_ORDER.get(r["group_basis"], 9) == best]
        groups = sorted({x for r in strong for x in r["groups"]} - ({"multi_taxon"} if any(
            x != "multi_taxon" for r in strong for x in r["groups"]) else set()))
        basis = strong[0]["group_basis"]
        regions = sorted({x for r in recs for x in r["regions"]})
        conts = [x for x in regions if x in C.CONTINENT_NAMES.values()]
        extent = ("global" if any(r["extent"] == "global" for r in recs) else "multi-continent" if len(conts) > 1
                  else "regional" if regions else "not stated")
        papers = sorted({norm_doi(x.get("id")).replace(";", "%3B") for r in recs for x in r["related"]
                         if x.get("relation") in D["paper_relations"] and (x.get("id_type") or "").upper() == "DOI"
                         and not norm_doi(x.get("id")).startswith(tuple(D["data_doi_prefixes"]))
                         and not TRUNCATED_SICI.match(norm_doi(x.get("id")))} - set(members))
        def num(v):
            v = pd.to_numeric(pd.Series(v), errors="coerce")
            return float(v.max()) if v.notna().any() else np.nan
        doi = rep["doi"]
        if doi in PARENT_OF and PARENT_OF[doi] not in members and PARENT_OF[doi] not in SCREENED_OUT:
            doi = PARENT_OF[doi]
        # A record of a republisher that is not merged with an original: a copy of an agency dataset (kept, outside the
        # core set) or social-science data of the archive (removed in main()). Deposits of researchers (openICPSR) are
        # screened like other repository records unless their title names social-science or economic topics.
        republished = rep["client"] in REPUBLISHERS and not (clients - REPUBLISHERS)
        self_deposit = (rep["doi"].startswith(tuple(D["self_deposit_prefixes"]))
                        and not SELF_DEPOSIT_SOCIAL.search(plain_title(rep["title"] or "")))
        copy_of_agency = republished and bool(COPY_CREATORS.search("; ".join(str(c) for c in rep["creators"] or [])))
        rows.append({
            "tier": "A_repository", "title": rep["title"], "link": f"https://doi.org/{doi}", "doi": doi,
            "member_dois": ";".join(sorted(members)), "n_records": len(recs),
            "repository": REPO_NAMES.get(rep["client"], rep["publisher"]), "publisher": rep["publisher"],
            "client": rep["client"], "year": rep["year"],
            "creators": "; ".join(rep["creators"]) + (" et al." if rep["n_creators"] > len(rep["creators"]) else ""),
            "groups": ";".join(groups), "group_basis": basis,
            "data_types": ";".join(sorted({x for r in recs for x in r["data_types"]} - {"unclassified"}) or ["unclassified"]),
            "realms": ";".join(sorted({x for r in recs for x in r["realms"]} - {"not stated"}) or ["not stated"]),
            "extent": extent, "regions": ";".join(regions),
            "licence_class": C.licence_class(rep["rights"]), "access_route": access_route(rep["rights"]),
            "supplement": rep["supplement"],
            "record_class": "republished copy" if copy_of_agency else rep["record_class"],
            "social_science_archive": republished and not copy_of_agency and not self_deposit,
            "related_paper_dois": ";".join(papers), "sources": "datacite",
            "citations": num([r["citations"] for r in recs]), "views": num([r["views"] for r in recs]),
            "downloads": num([r["downloads"] for r in recs]), "description": rep["description"],
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------------- #
# 2. scidata_miner catalogue
# --------------------------------------------------------------------------------------------- #
GBIF_DOI = "10.15468/"
# Web addresses that are not the data of a data paper: code repositories and pages of the GBIF website (GBIF datasets
# and downloads are removed before links are chosen).
NON_DATA_LINK = re.compile(r"//(www\.)?(github\.com|gitlab\.com|bitbucket\.org|sourceforge\.net|gbif\.org)/", re.I)


def base_doi(doi: str) -> str:
    """Concept DOI of a Figshare or Mendeley Data version DOI."""
    if doi.startswith("10.6084/"):
        return re.sub(D["version_suffixes"]["figshare.ars"], "", doi)
    if doi.startswith("10.17632/"):
        return re.sub(D["version_suffixes"]["bl.mendeley"], "", doi)
    return doi


def miner_creators(authors: str) -> str:
    """First three authors as 'Name; Name; Name et al.', from a JSON list or a semicolon-separated string."""
    a = str(authors or "").strip()
    try:
        names = json.loads(a) if a.startswith("[") else [x.strip() for x in a.split(";")]
    except ValueError:
        names = [x.strip().strip('"[]') for x in a.strip("[]").split('", "')]
    names = [str(x).strip() for x in names if str(x).strip()]
    return "; ".join(names[:3]) + (" et al." if len(names) > 3 else "")


def miner_entries(doi_map: dict[str, int], names, repo_titles: set[str]) -> tuple[pd.DataFrame, dict, set]:
    """Entries from the scidata_miner records that are not repository entries already.

    A record matches a repository entry when it shares a DOI or its normalised title (at least 25 characters) with
    one. In Europe PMC articles, a dataset DOI cited by more than one article is a reused dataset; such articles are
    keyed and linked by their own DOI. Records without a usable link are not added."""
    path = ROOT / BM["miner_master"]
    LINEAGE.append({"output": "(input)", "inputs": BM["miner_master"], "script": "src/inputs.py", "sha256": sha256(path)})
    m = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    src, n = "scidata_miner", len(m)
    m = m[~((m["source"] == "gbif") | (m["dataset_repositories"].str.strip() == "GBIF"))]
    log_step(src, "remove GBIF-registered datasets", n, len(m))
    n = len(m)
    m = m[~m["excluded_reason"].astype(bool)]
    reasons = m["title"].map(lambda t: C.exclusion_reason(t, names))
    m = m[reasons == ""]
    log_step(src, "remove molecular, biomedical, chemistry, software, remote-sensing and environmental-layer records", n,
             len(m))
    n = len(m)
    copies = m["title"].map(C.occurrence_copy)
    objects = (m["title"] + " " + m["data_summary"]).map(lambda t: bool(OBJECT_DESCRIPTIONS.search(t)))
    m = m[~copies & ~objects]
    log_step(src, "remove copies of GBIF or OBIS occurrence records and collections of 3D models of objects", n, len(m))
    n = len(m)
    m = m[~m["data_kind"].isin(BM["miner_excluded_data_kinds"]) & ~m["type"].isin(BM["miner_excluded_types"])]
    log_step(src, "remove LiDAR and point-cloud records and literature reviews", n, len(m))
    n = len(m)
    prof = [C.taxon_groups(t, k, names) for t, k in zip(m["title"], m["keywords"])]
    m = m.assign(groups=[p[0] for p in prof], group_basis=[p[1] for p in prof])
    m = m[m["groups"].map(len) > 0]
    log_step(src, "keep records naming organisms in title or keywords", n, len(m))

    def first_doi(v) -> str:
        """First value of a field when it is a DOI. Values are separated by '|' or ';', but the ';2' that ends a SICI
        DOI is part of the DOI (written as %3B). A fragment (#...) is cut off; a DOI with unbalanced parentheses, a
        SICI DOI cut before its end or a DOI with thousands separators (10.5281/zenodo.17,474,004) is not used."""
        d = norm_doi(re.split(r";(?!\d(?:-[0-9a-z])?(?:$|[;|\s]))|\|", str(v))[0]).split("#")[0]
        if (not IS_DOI.match(d) or d.count("(") != d.count(")") or TRUNCATED_SICI.match(d)
                or re.search(r"\d,\d{3}", d)):
            return ""
        return base_doi(d.replace(";", "%3B"))

    m = m.assign(ddoi=m["dataset_doi"].map(first_doi), adoi=m["article_doi"].map(first_doi), rdoi=m["doi"].map(first_doi))
    n = len(m)
    gbif = (m["ddoi"].str.startswith(GBIF_DOI) | m["rdoi"].str.startswith(GBIF_DOI)
            | m["dataset_url"].str.contains(r"gbif\.org/(?:dataset|occurrence)", regex=True))
    m = m[~gbif]
    log_step(src, "remove GBIF datasets and downloads (GBIF listed once)", n, len(m))
    n = len(m)
    prefixes = tuple(BM["miner_excluded_doi_prefixes"])
    client_prefixes = tuple(f"{p}/" for ps in pd.read_csv(ROOT / BM["miner_excluded_client_prefixes"], dtype=str)["prefixes"]
                            for p in ps.split(";"))
    screened = [bool({d, r} & SCREENED_OUT) or d.startswith(prefixes) or r.startswith(prefixes)
                for d, r in zip(m["ddoi"], m["rdoi"])]
    m = m[[not s for s in screened]]
    log_step(src, "remove records whose dataset is a DataCite record removed by the screening, a FAIRsharing record "
                  "or an archaeological record", n, len(m))
    n = len(m)
    of_client = [d.startswith(client_prefixes) or r.startswith(client_prefixes) for d, r in zip(m["ddoi"], m["rdoi"])]
    m = m[[not x for x in of_client]]
    log_step(src, "remove records whose DOI belongs to an excluded DataCite client (data/curated/"
                  "excluded_client_prefixes.csv)", n, len(m))
    n = len(m)
    same_title = m["title"].map(norm_title).isin(SCREENED_TITLES)
    m = m[~same_title]
    log_step(src, "remove records whose normalised title (at least 25 characters) is that of a DataCite record removed "
                  "as out of scope", n, len(m))
    n = len(m)
    hub = m["source"].isin(BM["miner_ml_hub_sources"])
    hub_text = (m["title"] + " " + m["dataset_url"].str.replace(r"^https?://[^/]+/(datasets/)?", "", regex=True)
                ).str.replace(r"[-_/.]+", " ", regex=True)
    junk_rx = re.compile(BM["miner_ml_hub_exclude"], re.I)
    junk = hub & hub_text.map(lambda t: bool(junk_rx.search(t)))
    m = m[~junk]
    log_step(src, "remove machine-learning hub records of tests, benchmarks, language-model data, sequences, synthetic "
                  "copies, country statistics, robotics, question-answer and chat data, mathematics and text corpora",
             n, len(m))
    epmc = m["source"] == "europepmc-any"
    shared = m.loc[epmc & (m["ddoi"] != ""), "ddoi"].value_counts()
    reused = epmc & m["ddoi"].isin(shared[shared > 1].index)
    reused_dois = set(m.loc[reused, "ddoi"])
    m.loc[reused, "ddoi"] = ""
    m = m.assign(all_dois=[(dois_in(a, b, c, d) | landing_dois(u, d)) - (reused_dois if ru else set())
                           for a, b, c, d, u, ru in
                           zip(m["doi"], m["dataset_doi"], m["article_doi"], m["dataset_links"], m["dataset_url"], reused)])
    m = m.assign(key=[(ad or rd or norm_title(t)) if ep else (dd or ad or rd or norm_title(t))
                      for dd, ad, rd, t, ep in zip(m["ddoi"], m["adoi"], m["rdoi"], m["title"], epmc)])
    base_keys = {base_doi(k) for k in doi_map}
    by_doi = [bool(ds & doi_map.keys()) or bool({base_doi(d) for d in ds} & base_keys) for ds in m["all_dois"]]
    by_title = [len(nt) >= 25 and nt in repo_titles for nt in m["title"].map(norm_title)]
    m = m.assign(matched=[a or b for a, b in zip(by_doi, by_title)])
    matched_keys = set(m.loc[m["matched"], "key"])
    m["matched"] = m["key"].isin(matched_keys)
    title_only = [t and not d for d, t in zip(by_doi, by_title)]
    stats = {"miner_records_about_organisms": int(m["key"].nunique()),
             "miner_records_matched_to_datacite_entries": len(matched_keys),
             "miner_records_matched_by_title_only": int(m.loc[title_only, "key"].nunique()),
             "miner_articles_citing_reused_datasets": int(reused.sum())}
    miner_dois = set().union(*m.loc[m["matched"], "all_dois"]) if m["matched"].any() else set()
    new = m[~m["matched"]].drop_duplicates("key")
    nt = new["title"].map(norm_title)
    dup_title = nt.duplicated() & (nt.str.len() >= 20)
    stats["miner_records_repeating_a_title"] = int(dup_title.sum())
    new = new[~dup_title]
    rows, no_link = [], 0
    private = re.compile(BM["miner_private_links"], re.I)
    usable = lambda u: u.startswith("http") and not NON_DATA_LINK.search(u) and not private.search(u)
    for _, r in new.iterrows():
        raw_ds = str(r["dataset_doi"]).split(";")[0].split("|")[0].strip()
        url = r["dataset_url"] if usable(r["dataset_url"]) else ""
        link = ((f"https://doi.org/{r['ddoi']}" if r["ddoi"] else "")
                or url
                or (raw_ds if usable(raw_ds) else "")
                or (f"https://doi.org/{r['adoi'] or r['rdoi']}" if (r["adoi"] or r["rdoi"]) else "")
                or (r["oa_url"] if r["oa_url"].startswith("http") and not private.search(r["oa_url"]) else ""))
        if not link:
            no_link += 1
            continue
        text = " ".join([r["title"], r["keywords"], r["data_kind"], r["data_summary"]])
        extent, regs = C.regions(f"{r['title']} {r['keywords']} {r['geo_locations']}", scope=f"{r['title']} {r['keywords']}")
        year = pd.to_numeric(r["publication_year"], errors="coerce")
        rows.append({
            "tier": "A_miner", "title": r["title"], "link": link, "doi": r["ddoi"] or r["adoi"] or r["rdoi"],
            # DOIs linked by the record that the screening removed (inputs such as satellite products) are not members
            "member_dois": ";".join(sorted(r["all_dois"] - (SCREENED_OUT - {r["ddoi"] or r["adoi"] or r["rdoi"]}))),
            "n_records": 1,
            "repository": r["dataset_repositories"] or r["repository"] or r["journal"], "publisher": r["journal"],
            "client": "", "year": str(int(year)) if pd.notna(year) else "", "creators": miner_creators(r["authors"]),
            "groups": ";".join(r["groups"]), "group_basis": r["group_basis"], "data_types": ";".join(C.data_types(text)),
            "realms": ";".join(C.realms(text)), "extent": extent, "regions": ";".join(regs),
            "licence_class": C.licence_class([r["license"]]),
            "access_route": {"restricted access": "restricted", "closed access": "closed"}.get(r["license"].strip().lower(), "see link"),
            "supplement": r["source"] == "europepmc-any" or bool((SUPPLEMENT_TITLE.match(plain_title(r["title"]))
                                                                   or SUPPLEMENT_ANYWHERE.search(plain_title(r["title"]))
                                                                   or SUPPLEMENT_END.search(plain_title(r["title"])))
                                                                  and not NOT_SUPPLEMENT.search(plain_title(r["title"]))),
            "record_class": (ML_PLATFORM if r["source"] in BM["miner_ml_hub_sources"]
                             else record_class("", plain_title(r["title"]))),
            "related_paper_dois": r["adoi"],
            "sources": f"miner:{r['source']}", "citations": pd.to_numeric(r["cited_by_count"], errors="coerce"),
            "views": np.nan, "downloads": pd.to_numeric(r["download_count"], errors="coerce"),
            "description": (r["data_summary"] or r["data_kind"])[:400],
        })
    stats["miner_records_without_link"] = no_link
    log_step(src, "add records not in the repository tier, with a link and a title not seen before",
             int(new.shape[0] + dup_title.sum()), len(rows), "repeated titles and records without a link removed")
    return pd.DataFrame(rows), stats, miner_dois


# --------------------------------------------------------------------------------------------- #
# 3. Library catalogue and web resources
# --------------------------------------------------------------------------------------------- #
def build_doi_map(cat: pd.DataFrame) -> dict[str, int]:
    out: dict[str, int] = {}
    for i, (members, papers) in enumerate(zip(cat["member_dois"], cat["related_paper_dois"])):
        for d in str(members).split(";") + str(papers).split(";"):
            if d and d != "nan":
                out.setdefault(norm_doi(d), i)
    return out


DASHES = re.compile("[\u2010-\u2015\u2212]")
WORKING_NOTE = re.compile(r"\b(extracted|folders?|your|files?|csv|header|downloaded|verify|lines|rows|\d+ columns|results note)\b|_paper_", re.I)


def dashes(t: str) -> str:
    return DASHES.sub("-", str(t or ""))


def library_entries(cat: pd.DataFrame, doi_map: dict[str, int], web_names: set[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Match the library datasets to catalogue entries and add the unmatched ones that have a link.

    data/curated/library_review.csv records reviewed decisions: datasets outside the scope (exclude), duplicate
    listings of one dataset (same_as: identifiers pooled under the first listing), matches that name a different
    dataset (reject_match) and datasets already listed among the web resources (web_resource).
    """
    path = ROOT / BM["library_catalogue"]
    LINEAGE.append({"output": "(input)", "inputs": BM["library_catalogue"], "script": "src/inputs.py", "sha256": sha256(path)})
    lib = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    fixes = pd.read_csv(ROOT / BM["library_doi_corrections"], dtype=str, keep_default_na=False)
    wrong = {norm_doi(w): norm_doi(c) for w, c in zip(fixes["wrong_doi"], fixes["corrected_doi"])}
    review_path = ROOT / BM["library_review"]
    LINEAGE.append({"output": "(input)", "inputs": BM["library_review"], "script": "", "sha256": sha256(review_path)})
    review = pd.read_csv(review_path, dtype=str, keep_default_na=False)
    log_step("library", "library datasets in the input list", len(lib), len(lib),
             "own analyses and climate and land-cover layers left out by src/inputs.py")

    def seed(prefix: str) -> int:
        idx = lib.index[lib["dataset"].str.startswith(prefix)]
        if len(idx) != 1:
            raise ValueError(f"library review prefix matches {len(idx)} datasets: {prefix}")
        return idx[0]

    actions = {}
    for _, a in review.iterrows():
        actions.setdefault(seed(a["prefix"]), []).append((a["action"], a["target"]))
    n = len(lib)
    lib = lib.drop(index=[i for i, acts in actions.items() if any(x == "exclude" for x, _ in acts)])
    log_step("library", "remove reviewed datasets outside the scope", n, len(lib), "data/curated/library_review.csv")
    aliases = {}
    for i, acts in actions.items():
        for x, target in acts:
            if x == "same_as":
                aliases.setdefault(seed(target), []).append(lib.loc[i])
    n = len(lib)
    lib = lib.drop(index=[i for i, acts in actions.items() if any(x == "same_as" for x, _ in acts)])
    log_step("library", "pool duplicate listings of one dataset", n, len(lib), "data/curated/library_review.csv")
    titles = cat["title"].fillna("").map(dashes)
    rec, rows = [], []
    for i, r in lib.iterrows():
        listings = [r] + aliases.get(i, [])
        acts = actions.get(i, [])
        ds = set()
        for x in listings:
            ds |= {wrong.get(d, d) for d in dois_in(x["doi"], x["reference"], x["where_to_get_data"])}
        ds -= {""}
        hit = sorted({doi_map[d] for d in ds if d in doi_map})
        method = "DOI" if hit else ""
        reviewed = [norm_doi(t) for x, t in acts if x == "match_doi"]
        if reviewed:
            missing = [d for d in reviewed if d not in doi_map]
            if missing:
                raise ValueError(f"library review names DOIs that are not entries: {missing}")
            hit, method = sorted({doi_map[d] for d in reviewed}), "review"
        if not hit and not reviewed:
            for x in listings:
                full = re.split(r" [—–-] |[(\[/:,]", dashes(x["dataset"]))[0].strip()
                first = full.split()[0] if full.split() else ""
                for name in [y for y in dict.fromkeys([full, first])
                             if len(y) >= 5 and (y == full or re.search(r"[a-z][A-Z]|^[A-Z]{4,}", y))]:
                    pat = re.compile(r"\b" + re.escape(name) + r"\b", re.I)
                    hit = sorted(titles.index[titles.map(lambda t: bool(pat.search(t)))].tolist())[:3]
                    if hit:
                        method = "name"
                        break
                if hit:
                    break
        rejected = any(x == "reject_match" for x, _ in acts) and not reviewed
        matched_titles = " | ".join(cat.loc[k, "title"][:80] for k in hit[:2])
        if rejected:
            hit, method = [], ""
            ds = {d for d in ds if d not in doi_map}
        web_target = next((t for x, t in acts if x == "web_resource"), "")
        if web_target and web_target not in web_names:
            raise ValueError(f"library review names a web resource that is not listed: {web_target}")
        rec.append({"topic": r["topic"], "dataset": r["dataset"], "dois": ";".join(sorted(ds)), "found": bool(hit),
                    "method": method, "found_in": ";".join(sorted({cat.loc[k, "tier"] for k in hit})),
                    "matched_titles": matched_titles, "review": ";".join(sorted({x for x, _ in acts})),
                    "listings": len(listings)})
        if hit or web_target:
            continue
        link = ""
        for x in listings:
            for url in re.findall(r"https?://\S+", x["where_to_get_data"]):
                url = url.rstrip(".,;)")
                if not any(w and w in url.lower() for w in wrong):
                    link = url
                    break
            if link:
                break
        if not link and ds:
            link = f"https://doi.org/{sorted(ds)[0]}"
        if not link:
            continue
        text = " ".join([r["dataset"], r["coverage"], r["key_variables"]])
        groups, basis = C.taxon_groups(r["dataset"] + " " + r["coverage"], r["key_variables"], {})
        extent, regs = C.regions(text)
        link_doi = norm_doi(link.split("doi.org/", 1)[1]) if "doi.org/" in link else ""
        main_doi = link_doi if link_doi in ds else (sorted(ds)[0] if ds else "")
        rows.append({"tier": "L_library", "title": r["dataset"], "link": link, "doi": main_doi,
                     "member_dois": ";".join(sorted(ds)), "n_records": len(listings), "repository": "", "publisher": "",
                     "client": "", "year": "", "creators": "", "groups": ";".join(groups) or "multi_taxon",
                     "group_basis": "curated", "data_types": ";".join(C.data_types(text)),
                     "realms": ";".join(C.realms(text)), "extent": extent, "regions": ";".join(regs),
                     "licence_class": "not stated", "access_route": "see link", "supplement": False,
                     "record_class": "dataset", "related_paper_dois": "", "sources": "library", "citations": np.nan,
                     "views": np.nan, "downloads": np.nan,
                     "description": "" if WORKING_NOTE.search(r["coverage"]) else r["coverage"][:400]})
    rec = pd.DataFrame(rec)
    log_step("library", "library datasets with a link added as entries", int((~rec["found"]).sum()), len(rows),
             "datasets without a link, or with a link to another item, are not added")
    return rec, pd.DataFrame(rows)


WEB_DUPLICATES: list[str] = []


def norm_name(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", dashes(t).lower())).strip()


def web_entries(cat: pd.DataFrame, doi_map: dict[str, int]) -> tuple[pd.DataFrame, pd.DataFrame]:
    path = ROOT / BM["curated_web"]
    LINEAGE.append({"output": "(input)", "inputs": BM["curated_web"], "script": "src/curate_web.py", "sha256": sha256(path)})
    for name in (BM["web_corrections"], "data/curated/re3data_records.jsonl.gz"):
        LINEAGE.append({"output": "(input)", "inputs": name, "script": "src/curate_web.py" if "re3data" in name else "",
                        "sha256": sha256(ROOT / name)})
    web = C.web_resources_table()
    order = {"curated": 0, "web_search": 1, "re3data": 2}
    web = web.assign(_o=web["source"].map(order).fillna(3), _n=web["entry_name"].map(norm_name))
    dup = web.sort_values("_o", kind="stable")["_n"].duplicated().reindex(web.index)
    dup |= web["entry_name"].isin(BM["web_listed_twice"])   # the same resource under another name
    WEB_DUPLICATES.extend(web.loc[dup, "entry_name"].tolist())
    web = web.drop(index=web.index[dup])
    rec, rows = [], []
    titles = {}
    for i, t in enumerate(cat["title"]):
        titles.setdefault(norm_name(t), i)
    for _, r in web.iterrows():
        d = norm_doi(r["doi"])
        hit = doi_map.get(d) if d else None
        by_name = titles.get(r["_n"]) if hit is None and len(r["_n"]) >= 8 else None
        found = hit if hit is not None else by_name
        inactive = ((r["notes"] or "").lstrip().startswith(BM["web_inactive_marker"])
                    or r["entry_name"] in BM["web_offline"])
        # A record with the same name is a namesake (a copy, a description or another item named after the resource),
        # not the resource itself: the resource is added with its own address.
        rec.append({"entry_name": r["entry_name"], "source": r["source"], "doi": d,
                    "found_by_automatic_sources": hit is not None,
                    "found_by": "DOI" if hit is not None else ("name" if by_name is not None else ""),
                    "found_in": cat.loc[found, "tier"] if found is not None else "",
                    "inactive": inactive,
                    "out_of_scope": BM["web_excluded"].get(r["entry_name"], ""),
                    "out_of_scope_class": BM["web_excluded_class"].get(r["entry_name"], ""),
                    "outcome": ("inactive" if inactive else
                                "out of scope" if r["entry_name"] in BM["web_excluded"] else
                                "already an entry" if hit is not None else "added")})
        if rec[-1]["outcome"] == "added":
            rows.append({"tier": "B_web", "title": r["entry_name"], "link": r["link"], "doi": d, "member_dois": d,
                         "n_records": 1, "repository": r["host"], "publisher": r["host"], "client": "", "year": "",
                         "creators": "", "groups": r["groups"], "group_basis": "curated", "data_types": r["data_types"],
                         "realms": r["realm"], "extent": r["extent"], "regions": r["regions"],
                         "licence_class": "not stated" if not r["licence"] else C.licence_class([r["licence"]]),
                         "access_route": r["access_route"] if r["access_route"] not in ("", "unknown") else "see link",
                         "supplement": False, "record_class": "dataset",
                         "related_paper_dois": "",
                         "sources": f"web:{r['source']}", "citations": np.nan, "views": np.nan, "downloads": np.nan,
                         "description": (r["notes"] or "")[:400]})
    return pd.DataFrame(rec), pd.DataFrame(rows)


def entry_ids(cat: pd.DataFrame) -> tuple[list[str], int]:
    """Entry identifiers kept across releases.

    An entry keeps the identifier of the entry of the previous release (BM['previous_release_ids']) with the same DOI,
    or with the same link when neither has a DOI; then an entry still without one takes the identifier of a previous
    entry whose DOI is one of its member DOIs (a merged dataset or another representative record), then that of a
    previous entry one of whose member DOIs is its DOI or one of its member DOIs (a merged dataset that was split),
    and a library or web entry takes the identifier of the previous library or web entry with the same name. An
    identifier is given to one entry only. Other entries are numbered
    after the highest identifier of the previous release, in catalogue order; identifiers of removed entries are not
    reused. Returns the identifiers and the number kept from the previous release."""
    path = ROOT / BM["previous_release_ids"]
    LINEAGE.append({"output": "(input)", "inputs": BM["previous_release_ids"], "script": "", "sha256": sha256(path)})
    prev = pd.read_csv(path, dtype=str, keep_default_na=False)
    key = lambda d, l: norm_doi(d) if d else str(l).strip().lower()
    by_key, by_name, by_member = {}, {}, {}
    for i, d, l, t, ms in zip(prev["entry_id"], prev["doi"], prev["link"], prev["title"], prev["member_dois"]):
        by_key.setdefault(key(d, l), i)
        for x in (y for y in str(ms).split(";") if y):
            by_member.setdefault(norm_doi(x), i)
        if t:
            by_name.setdefault(norm_name(t), i)
    top = max(int(x.split("-")[1]) for x in prev["entry_id"])
    used: set[str] = set()
    ids: list = [None] * len(cat)

    def take(j: int, i) -> bool:
        if i and i not in used:
            ids[j] = i
            used.add(i)
            return True
        return False

    for j, (d, l) in enumerate(zip(cat["doi"].fillna(""), cat["link"].fillna(""))):
        take(j, by_key.get(key(d, l)))
    for j, members in enumerate(cat["member_dois"].fillna("")):
        if ids[j] is None:
            for d in (x for x in str(members).split(";") if x):
                if take(j, by_key.get(norm_doi(d))):
                    break
    for j, (d, members) in enumerate(zip(cat["doi"].fillna(""), cat["member_dois"].fillna(""))):
        if ids[j] is None:
            for x in [d] + [y for y in str(members).split(";") if y]:
                if x and take(j, by_member.get(norm_doi(x))):
                    break
    for j, (tier, title) in enumerate(zip(cat["tier"], cat["title"])):
        if ids[j] is None and tier in ("B_web", "L_library"):
            take(j, by_name.get(norm_name(title)))
    kept = sum(x is not None for x in ids)
    for j in range(len(ids)):
        if ids[j] is None:
            top += 1
            ids[j] = f"BDC-{top:06d}"
    return ids, kept


def known_issue_flags(cat: pd.DataFrame) -> pd.Series:
    """Documented data problems (data/curated/known_issues.csv) of the datasets an entry links to, by DOI."""
    path = ROOT / BM["known_issues"]
    LINEAGE.append({"output": "(input)", "inputs": BM["known_issues"], "script": "", "sha256": sha256(path)})
    issues = pd.read_csv(path, dtype=str, keep_default_na=False)
    by_doi = {norm_doi(d): row["issue"] for _, row in issues.iterrows() for d in row["dois"].split(";") if d.strip()}
    out = []
    for doi, members in zip(cat["doi"].fillna(""), cat["member_dois"].fillna("")):
        ds = {norm_doi(x) for x in [doi] + members.split(";") if x}
        out.append(" | ".join(sorted({by_doi[d] for d in ds if d in by_doi})))
    return pd.Series(out, index=cat.index)


# --------------------------------------------------------------------------------------------- #
# 4. Outputs
# --------------------------------------------------------------------------------------------- #
def explode(cat: pd.DataFrame, col: str, name: str) -> pd.DataFrame:
    return cat.assign(**{name: cat[col].fillna("").str.split(";")}).explode(name).reset_index(drop=True)


def labelling_sample(cat: pd.DataFrame) -> pd.DataFrame:
    """Stratified sample of the sizes in the configuration: repository entries of the core set, repository entries
    matched through subjects only, scidata_miner entries, library and web entries (all if fewer). Within each stratum the entries with the
    smallest SHA-256 hash of the configured seed and the entry's DOI (or link) are drawn, so that the draw is uniform
    and changes only where entries enter or leave a stratum; shortfalls are filled from the other repository entries."""
    cfg = CFG["labelling_sample"]
    key = cat["doi"].where(cat["doi"] != "", cat["link"])
    rank = key.map(lambda k: hashlib.sha256(f"{cfg['seed']}|{k}".encode("utf-8")).hexdigest())
    a = cat[cat["tier"] == "A_repository"]
    z = cfg["sizes"]
    plan = [(a[a["core"]], z["repository_core"]),
            (a[(a["group_basis"] == "subjects") & (a["record_class"] == "dataset")], z["repository_subjects"]),
            (cat[cat["tier"] == "A_miner"], z["data_papers"]), (cat[cat["tier"] == "L_library"], z["library"]),
            (cat[cat["tier"] == "B_web"], z["web"])]
    parts = []
    for sub, k in plan:
        k = min(k, len(sub))
        if k:
            parts.append(sub.loc[rank[sub.index].sort_values().index[:k]])
    s = pd.concat(parts)
    short = cfg["n"] - len(s)
    if short > 0:
        rest = a.drop(index=s.index.intersection(a.index))
        s = pd.concat([s, rest.loc[rank[rest.index].sort_values().index[:short]]])
    s = s[["entry_id", "tier", "group_basis", "core", "title", "link", "repository", "year", "groups", "data_types", "realms",
           "description"]].copy()
    for f in ("in_scope_Y_N", "correct_groups_Y_N", "correct_group_if_wrong", "main_data_type", "remote_sensing_Y_N",
              "duplicate_of_entry_id"):
        s[f] = ""
    return s


def validation_sample(cat: pd.DataFrame) -> pd.DataFrame:
    """The validation sample saved in data/curated/validation_sample.csv (drawn with labelling_sample()),
    matched to the catalogue by DOI, or by link for entries without a DOI. The saved sample is reused so that
    the validation does not depend on the random stream. Saved entries that are no longer in the catalogue are left
    out, which makes the sample differ from a new draw (validation_sample_matches_draw = 0). Without a saved
    sample, the sample is drawn with labelling_sample()."""
    path = ROOT / "data" / "curated" / "validation_sample.csv"
    if not path.exists():
        return labelling_sample(cat)
    saved = pd.read_csv(path, dtype=str, keep_default_na=False)
    key = cat["doi"].where(cat["doi"] != "", cat["link"])
    index = pd.Series(cat.index, index=key)
    if not index.index.is_unique:
        index = index[~index.index.duplicated(keep=False)]
    want = saved["doi"].where(saved["doi"] != "", saved["link"])
    missing = [k for k in want if k not in index.index]
    if missing:  # recorded through validation_sample_matches_draw = 0; the sample must then be drawn again
        print(f"validation sample: {len(missing)} saved entries not found in the catalogue, e.g. {missing[:3]}", flush=True)
        want = want[~want.isin(missing)]
    s = cat.loc[index.loc[want].to_numpy(), ["entry_id", "tier", "group_basis", "core", "title", "link", "repository",
                                             "year", "groups", "data_types", "realms", "description"]].copy()
    for f in ("in_scope_Y_N", "correct_groups_Y_N", "correct_group_if_wrong", "main_data_type", "remote_sensing_Y_N",
              "duplicate_of_entry_id"):
        s[f] = ""
    return s


def clean_text(s: str) -> str:
    """Text decoded from HTML entities and markup, repaired for mojibake, with whitespace collapsed."""
    return re.sub(r"\s+", " ", C.fix_mojibake(C.strip_markup(s))).strip()


ET_AL = re.compile(r"[\s,]*\bet\.?\s*al\b\.?", re.I)
INITIALS_AFTER = re.compile(r"\s*,\s*[A-Z][\w.\- ]{0,12}$")
# A capital accented letter inside a lower-case word comes from title-casing an encoded entity (Mu&Ntilde;Oz).
CASED_ENTITY = re.compile(r"(?<=[a-z])([\u00c0-\u00d6\u00d8-\u00de])([A-Z]?)")


def clean_creators(s: str) -> str:
    """First three creators as 'Name; Name; Name et al.'. The list is decoded from entities and markup before it is
    split at semicolons. In a name, 'et al.' and the text after it are removed (initials after a comma are kept),
    capitals produced by title-casing an encoded letter are lowered, repeated commas are reduced, and names without
    letters are dropped; 'et al.' is added once when more creators exist."""
    etal, names = False, []
    for n in clean_text(s).split(";"):
        m = ET_AL.search(n)
        if m:
            etal = True
            rest = n[m.end():]
            n = n[:m.start()] + (rest if INITIALS_AFTER.fullmatch(rest) else "")
        n = CASED_ENTITY.sub(lambda x: x.group(1).lower() + x.group(2).lower(), n)
        n = re.sub(r"\s*,(\s*,)+", ",", n).strip(" ,")
        if re.search(r"[^\W\d_]", n):
            names.append(n)
    if len(names) > 3:
        names, etal = names[:3], True
    return "; ".join(names) + (" et al." if etal and names else "")


def tidy(cat: pd.DataFrame) -> pd.DataFrame:
    """Final clean-up: titles, descriptions and creators decoded and repaired, realms in alphabetical order, the entry
    DOI listed among the member DOIs of entries from other tiers than A_repository (whose member DOIs are their
    records), and multi_taxon dropped where a taxonomic group is also assigned."""
    cat = cat.copy()
    for col in ("title", "description", "creators", "realms", "groups", "doi", "member_dois"):
        cat[col] = cat[col].fillna("").astype(str).replace("nan", "")
    # hyphens typed as Unicode dashes (U+2010 to U+2015, U+2212) in links and DOIs
    for col in ("link", "doi", "member_dois"):
        cat[col] = cat[col].fillna("").astype(str).map(dashes)
    cat["title"] = cat["title"].map(lambda t: re.sub(r"\s+", " ", C.fix_mojibake(plain_title(t))).strip())
    cat["description"] = cat["description"].map(clean_text)
    cat["creators"] = cat["creators"].map(clean_creators)
    cat["realms"] = cat["realms"].map(lambda r: ";".join(sorted({x for x in str(r).split(";") if x})))

    def members(doi, m, tier):
        ms = [x for x in str(m).split(";") if x and x != "nan"]
        return ";".join(([doi] if doi and doi not in ms and tier != "A_repository" else []) + ms)

    cat["member_dois"] = [members(d, m, t) for d, m, t in
                          zip(cat["doi"].fillna(""), cat["member_dois"].fillna(""), cat["tier"])]

    def groups(g):
        gs = [x for x in str(g).split(";") if x]
        if "multi_taxon" in gs and any(x not in ("multi_taxon", "pollinators") for x in gs):
            gs = [x for x in gs if x != "multi_taxon"]
        return ";".join(gs)

    cat["groups"] = cat["groups"].map(groups)
    def related(p, m):
        own = set(str(m).split(";"))
        out = []
        for x in str(p).split(";"):
            d = clean_doi(x)
            if DOI_SHAPE.match(d) and d not in own and d not in out:
                out.append(d)
        return ";".join(out)

    # only DOIs: related identifiers typed as DOIs can hold numbers, placeholders, web addresses or text after the DOI
    cat["related_paper_dois"] = [related(p, m) for p, m in zip(cat["related_paper_dois"].fillna(""), cat["member_dois"])]
    return cat


def write_outputs(cat, lib_rec, web_rec, stats, species) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    der = ROOT / "data" / "derived"
    cat.to_csv(der / "catalogue.csv.gz", index=False, encoding="utf-8", compression="gzip")
    flow = pd.DataFrame(FLOW)
    flow.to_csv(OUT / "flow_table.csv", index=False)
    lib_rec.to_csv(OUT / "coverage_library.csv", index=False)
    web_rec.to_csv(OUT / "coverage_web.csv", index=False)
    pd.DataFrame([{"measure": k, "value": v} for k, v in stats.items()]).to_csv(OUT / "benchmark_summary.csv", index=False)

    full = cat
    entry_set = np.select([full["record_class"] != "dataset", full["group_basis"] == "subjects",
                           full["supplement"].astype(bool)],
                          [full["record_class"], "subjects only", "supplement"], "core")
    pd.crosstab(full["tier"], entry_set).to_csv(OUT / "sets_by_tier.csv")
    cat = cat[cat["core"]]
    g = explode(cat, "groups", "group")
    by_group = g.groupby("group").agg(entries=("entry_id", "nunique"),
                                      repository=("tier", lambda t: int((t == "A_repository").sum())),
                                      miner=("tier", lambda t: int((t == "A_miner").sum())),
                                      library=("tier", lambda t: int((t == "L_library").sum())),
                                      web=("tier", lambda t: int((t == "B_web").sum())),
                                      supplements=("supplement", "sum")).reset_index()
    by_group = by_group.merge(species, how="left", on="group")
    by_group["entries_per_1000_species"] = by_group["entries"] / by_group["accepted_species_in_backbone"] * 1000
    by_group.to_csv(OUT / "gap_by_group.csv", index=False)
    gt = explode(g, "data_types", "data_type")
    pd.crosstab(gt["group"], gt["data_type"]).to_csv(OUT / "group_by_data_type.csv")
    gr = explode(g, "realms", "realm")
    pd.crosstab(gr["group"], gr["realm"]).to_csv(OUT / "group_by_realm.csv")
    greg = explode(g, "regions", "region")
    greg = greg[greg["region"].isin(["Africa", "Asia", "Europe", "North America", "South America", "Oceania", "Antarctica"])]
    pd.crosstab(greg["group"], greg["region"]).to_csv(OUT / "group_by_continent.csv")
    conts = ["Africa", "Asia", "Europe", "North America", "South America", "Oceania", "Antarctica"]
    cr = explode(cat, "regions", "region")
    cr[cr["region"].isin(conts)].groupby("region")["entry_id"].nunique().reindex(conts, fill_value=0).rename(
        "entries").rename_axis("continent").reset_index().to_csv(OUT / "entries_by_continent.csv", index=False)
    rr = explode(cat, "realms", "realm")
    rr.groupby("realm")["entry_id"].nunique().rename("entries").reset_index().to_csv(OUT / "entries_by_realm.csv",
                                                                                     index=False)
    cat["extent"].value_counts().rename_axis("extent").reset_index(name="entries").to_csv(OUT / "extent.csv", index=False)
    yr = pd.to_numeric(g["year"], errors="coerce")
    g.assign(y=yr)[(yr >= 1990) & (yr <= 2026)].groupby(["y", "group"]).size().unstack(fill_value=0).to_csv(OUT / "year_by_group.csv")
    pd.crosstab(cat["repository"].where(cat["repository"].isin(cat["repository"].value_counts().head(20).index), "other"),
                cat["tier"]).to_csv(OUT / "repository_by_tier.csv")
    pd.crosstab(cat["licence_class"], cat["tier"]).to_csv(OUT / "licence_by_tier.csv")
    pd.crosstab(cat["access_route"], cat["tier"]).to_csv(OUT / "access_by_tier.csv")
    LINEAGE.append({"output": "data/derived/catalogue.csv.gz", "inputs": "see above", "script": "src/build_full.py",
                    "sha256": sha256(der / "catalogue.csv.gz")})
    pd.DataFrame(LINEAGE).assign(date=TODAY).to_csv(ROOT / "logs" / "data_lineage_full.csv", index=False)
    audit = ["# Data audit (full catalogue)", "", f"Run date: {TODAY}", "",
             "| source | step | in | out | removed | note |", "|---|---|---|---|---|---|"]
    audit += [f"| {f['source']} | {f['step']} | {f['in']} | {f['out']} | {f['removed']} | {f['note']} |" for f in FLOW]
    audit += ["", "## Entries by tier", ""] + [f"- {k}: {v}" for k, v in full["tier"].value_counts().items()]
    audit += ["", "## Core-set entries by tier", ""] + [f"- {k}: {v}" for k, v in cat["tier"].value_counts().items()]
    audit += ["", "## Benchmarks and checks", ""] + [f"- {k}: {v}" for k, v in stats.items()]
    flagged = cat[cat["known_issue"] != ""]
    audit += ["", "## Entries that link to datasets with documented data problems (data/curated/known_issues.csv)", "",
              f"- {len(flagged)} entries"]
    audit += [f"  - {t} ({k})" for t, k in zip(flagged["title"].head(15), flagged["known_issue"].head(15))]
    (ROOT / "logs" / "data_audit_full.md").write_text("\n".join(audit) + "\n", encoding="utf-8")


def main() -> None:
    names = C.load_genus_groups()
    species = pd.read_csv(ROOT / "data" / "derived" / "species_per_group.csv")
    raw = read_datacite(names)
    log_step("DataCite", "records about organisms after exclusions", len(raw), len(raw))
    clustered = cluster(raw)
    entries = aggregate(clustered)
    log_step("DataCite", "merge versions, copies, parts and identical titles", len(raw), len(entries))
    n = len(entries)
    social = entries["social_science_archive"].astype(bool)
    for members, client, title in zip(entries.loc[social, "member_dois"], entries.loc[social, "client"],
                                      entries.loc[social, "title"]):
        for d in str(members).split(";"):
            if d:
                screen_out({"doi": d, "client": client, "title": title}, "social-science records of a republisher")
    note = {"A_repository": int(social.sum()), "A_repository records": int(entries.loc[social, "n_records"].sum())}
    entries = entries[~social].drop(columns="social_science_archive").reset_index(drop=True)
    log_step("DataCite", "remove social-science records of an archive that republishes datasets (copies of agency "
                         "datasets are kept)", n, len(entries), str(note))
    series = item_series(entries, names)
    entries.loc[series, "record_class"] = "item series"
    del raw, clustered
    cat = entries
    doi_map = build_doi_map(cat)
    repo_titles = {t for t in cat["title"].map(norm_title) if len(t) >= 25}
    miner_new, stats, miner_dois = miner_entries(doi_map, names, repo_titles)
    stats["datacite_entries"] = len(entries)
    stats["datacite_entries_also_in_miner"] = int(sum(
        bool(set(str(m).split(";") + str(p).split(";")) & miner_dois)
        for m, p in zip(entries["member_dois"], entries["related_paper_dois"])))
    in_miner = [bool(set(str(m).split(";") + str(p).split(";")) & miner_dois)
                for m, p in zip(entries["member_dois"], entries["related_paper_dois"])]
    cat.loc[in_miner, "sources"] = "datacite;scidata_miner"
    stats["miner_entries_added"] = len(miner_new)
    cat = pd.concat([cat, miner_new], ignore_index=True)
    doi_map = build_doi_map(cat)
    web_names = set(pd.read_csv(ROOT / BM["curated_web"], dtype=str, keep_default_na=False)["entry_name"])
    lib_rec, lib_new = library_entries(cat, doi_map, web_names)
    cat = pd.concat([cat, lib_new], ignore_index=True)
    doi_map = build_doi_map(cat)
    web_rec, web_new = web_entries(cat, doi_map)
    cat = pd.concat([cat, web_new], ignore_index=True)
    seen, keep = set(), []
    for doi, members in zip(cat["doi"].fillna(""), cat["member_dois"].fillna("")):
        ds = {norm_doi(x) for x in [doi] + str(members).split(";") if x and x != "nan"}
        keep.append(not (ds & seen))
        seen |= ds
    gone = cat.loc[[not k for k in keep]]
    dropped = gone["tier"].value_counts().to_dict()
    dropped["A_repository records"] = int(pd.to_numeric(gone.loc[gone["tier"] == "A_repository", "n_records"]).sum())
    log_step("all tiers", "remove entries that share a DOI with an earlier entry", len(cat), int(sum(keep)), str(dropped))
    cat = cat[keep].reset_index(drop=True)
    cat = tidy(cat)
    untitled = cat["title"].str.strip() == ""
    gone = cat.loc[untitled]
    for _, e in gone[gone["tier"] == "A_repository"].iterrows():
        for d in e["member_dois"].split(";"):
            if d:
                SCREEN_LOG.append((d, e["client"], "record without a title", ""))
    dropped = gone["tier"].value_counts().to_dict()
    dropped["A_repository records"] = int(pd.to_numeric(gone.loc[gone["tier"] == "A_repository", "n_records"]).sum())
    log_step("all tiers", "remove entries without a title", len(cat), int((~untitled).sum()), str(dropped))
    cat = cat[~untitled].reset_index(drop=True)
    stats["datacite_entries"] = int((cat["tier"] == "A_repository").sum())
    stats["datacite_entries_also_in_miner"] = int(((cat["tier"] == "A_repository")
                                                   & cat["sources"].str.contains("scidata_miner")).sum())
    stats.update({"entries_sharing_a_doi_removed": int(len(keep) - sum(keep)), "untitled_entries_removed": int(untitled.sum()),
                  "web_resources_listed_twice": len(WEB_DUPLICATES),
                  "web_found_by_name": int((web_rec["found_by"] == "name").sum()),
                  "web_found_by_doi": int((web_rec["found_by"] == "DOI").sum()),
                  "library_seeds": len(lib_rec), "library_found": int(lib_rec["found"].sum()),
                  "library_found_by_doi": int((lib_rec["method"] == "DOI").sum()),
                  "library_found_by_name_only": int((lib_rec["method"] == "name").sum()),
                  "library_found_by_review": int((lib_rec["method"] == "review").sum()),
                  "web_resources": len(web_rec),
                  "web_found_by_automatic_sources": int(web_rec["found_by_automatic_sources"].sum()),
                  "web_resources_inactive": int(web_rec["inactive"].sum()),
                  "web_resources_out_of_scope": int((web_rec["outcome"] == "out of scope").sum()),
                  "web_resources_already_entries": int((web_rec["outcome"] == "already an entry").sum()),
                  "web_resources_added": int((web_rec["outcome"] == "added").sum())})
    ids, stats["entry_ids_kept_from_previous_release"] = entry_ids(cat)
    cat.insert(0, "entry_id", ids)
    cat["known_issue"] = known_issue_flags(cat)
    yr = pd.to_numeric(cat["year"], errors="coerce")
    cat["year_flag"] = np.where((yr > CFG["release_year"]) | (yr < 1700), "implausible year", "")
    cat["core"] = (cat["record_class"] == "dataset") & (cat["group_basis"] != "subjects") & ~cat["supplement"].astype(bool)
    cat["title"] = cat["title"].map(plain_title)
    for col in ("citations", "views", "downloads", "n_records"):
        cat[col] = pd.to_numeric(cat[col], errors="coerce").round().astype("Int64")
    stats["core_entries"] = int(cat["core"].sum())
    stats["literature_extracts"] = int((cat["record_class"] == "literature extract").sum())
    stats["single_sample_series"] = int((cat["record_class"] == "single-sample series").sum())
    stats["station_series"] = int((cat["record_class"] == "station series").sum())
    stats["fossil_site_records"] = int((cat["record_class"] == "fossil site record").sum())
    stats["item_series"] = int((cat["record_class"] == "item series").sum())
    stats["republished_copies"] = int((cat["record_class"] == "republished copy").sum())
    stats["machine_learning_platform_records"] = int((cat["record_class"] == ML_PLATFORM).sum())
    stats["subject_only_entries"] = int(((cat["group_basis"] == "subjects") & (cat["record_class"] == "dataset")).sum())
    stats["supplements_outside_core"] = int((cat["supplement"].astype(bool) & (cat["record_class"] == "dataset")
                                             & (cat["group_basis"] != "subjects")).sum())
    stats["implausible_years"] = int((cat["year_flag"] != "").sum())
    stats["entries_total"] = len(cat)
    log = pd.DataFrame(SCREEN_LOG, columns=["doi", "client", "reason", "title"]).drop_duplicates("doi")
    # Records that named no organism group but were listed through the scidata_miner tier (whose keywords name one)
    # are catalogue members, not removed records.
    listed = {norm_doi(x) for d, ms in zip(cat["doi"].fillna(""), cat["member_dois"].fillna(""))
              for x in [d] + str(ms).split(";") if x and x != "nan"}
    relisted = log["doi"].map(norm_doi).isin(listed)
    stats["screened_records_listed_through_other_sources"] = int(relisted.sum())
    log = log[~relisted]
    log.to_csv(ROOT / "data" / "derived" / "screened_out.csv.gz", index=False, encoding="utf-8",
               compression={"method": "gzip", "mtime": 0})
    stats["harvested_records_screened_out"] = len(log)
    write_outputs(cat, lib_rec, web_rec, stats, species)
    log["reason"].value_counts().rename_axis("reason").reset_index(name="records").to_csv(
        OUT / "screened_out_by_reason.csv", index=False)
    print("entries by tier:", cat["tier"].value_counts().to_dict(), flush=True)
    print("benchmarks:", stats, flush=True)


if __name__ == "__main__":
    main()
