"""Offline tests: every network call is mocked, so the suite is deterministic."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scidata_miner.extract import extract_dataset_links
from scidata_miner.pipeline import load_jsonl, save_jsonl, score, summarise, to_dataframe, cross_link
from scidata_miner.records import (
    Paper,
    clean_text,
    merge_all,
    normalise_doi,
    reconstruct_abstract,
)
from scidata_miner.scoring import classify_scope, keep, score_text
from scidata_miner.sources import crossref, datacite, dryad, europepmc, gbif, huggingface, openalex, zenodo

# --------------------------------------------------------------------------- #
# fixtures
# --------------------------------------------------------------------------- #
OPENALEX_WORK = {
    "id": "https://openalex.org/W123",
    "doi": "https://doi.org/10.1038/S41597-024-00001-2",
    "display_name": "A global dataset of wild bee occurrences and crop pollination",
    "publication_year": 2024,
    "publication_date": "2024-03-11",
    "type": "article",
    "language": "en",
    "cited_by_count": 12,
    "abstract_inverted_index": {
        "We": [0], "present": [1], "a": [2], "global": [3], "dataset": [4],
        "of": [5], "wild": [6], "bee": [7], "occurrences": [8],
        "compiled": [9], "from": [10], "GBIF": [11], "and": [12],
        "national": [13], "pollinator": [14], "monitoring": [15],
        "schemes": [16], "across": [17], "48": [18], "countries.": [19],
    },
    "authorships": [{"author": {"display_name": "A. Researcher"}}],
    "primary_location": {"source": {"display_name": "Scientific Data"},
                         "landing_page_url": "https://www.nature.com/articles/x"},
    "best_oa_location": {"pdf_url": "https://example.org/x.pdf"},
    "open_access": {"oa_url": "https://example.org/x"},
    "topics": [{"display_name": "Pollination ecology",
                "field": {"display_name": "Agricultural and Biological Sciences"}}],
    "ids": {"pmid": "https://pubmed.ncbi.nlm.nih.gov/38000000",
            "pmcid": "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10000001"},
}

CROSSREF_ITEM = {
    "DOI": "10.1038/s41597-024-00001-2",
    "title": ["A global dataset of wild bee occurrences and crop pollination"],
    "abstract": "<jats:p>Abstract We present a <jats:italic>global</jats:italic> "
                "dataset of wild bee occurrences.</jats:p>",
    "published": {"date-parts": [[2024, 3, 11]]},
    "container-title": ["Scientific Data"],
    "type": "journal-article",
    "author": [{"given": "A.", "family": "Researcher"}],
}

EUROPEPMC_ITEM = {
    "doi": "10.1038/s41597-024-00001-2",
    "title": "A global dataset of wild bee occurrences and crop pollination",
    "abstractText": "We present a global dataset of wild bee occurrences.",
    "pmid": "38000000",
    "pmcid": "PMC10000001",
    "pubYear": "2024",
    "firstPublicationDate": "2024-03-11",
    "journalInfo": {"journal": {"title": "Scientific Data"}},
    "meshHeadingList": {"meshHeading": [{"descriptorName": "Bees"}]},
}

FULLTEXT_XML = """<article><body>
<sec><title>Background</title><p>Pollinators matter.</p></sec>
<sec><title>Data Records</title><p>The dataset is deposited in Zenodo
(https://doi.org/10.5281/zenodo.7654321) and mirrored on figshare at
https://figshare.com/articles/dataset/12345. Sequences: PRJNA123456.</p></sec>
</body></article>"""


# --------------------------------------------------------------------------- #
# records
# --------------------------------------------------------------------------- #
def test_normalise_doi():
    assert normalise_doi("https://doi.org/10.1038/S41597") == "10.1038/s41597"
    assert normalise_doi("doi:10.1038/X.") == "10.1038/x"
    assert normalise_doi(None) is None


def test_clean_text_strips_jats_and_label():
    out = clean_text(CROSSREF_ITEM["abstract"])
    assert out.startswith("We present a global dataset")
    assert "<" not in out


def test_reconstruct_abstract_order():
    text = reconstruct_abstract(OPENALEX_WORK["abstract_inverted_index"])
    assert text.startswith("We present a global dataset of wild bee occurrences")
    assert text.endswith("48 countries.")


def test_reconstruct_abstract_empty():
    assert reconstruct_abstract(None) is None
    assert reconstruct_abstract({}) is None


# --------------------------------------------------------------------------- #
# source adapters
# --------------------------------------------------------------------------- #
def test_openalex_mapping():
    p = openalex.to_paper(OPENALEX_WORK)
    assert p.doi == "10.1038/s41597-024-00001-2"
    assert p.pmcid == "PMC10000001"
    assert p.pmid == "38000000"
    assert p.openalex_fields == ["Agricultural and Biological Sciences"]
    assert p.journal == "Scientific Data"


def test_crossref_mapping():
    p = crossref.to_paper(CROSSREF_ITEM)
    assert p.publication_date == "2024-03-11"
    assert p.publication_year == 2024
    assert p.authors == ["A. Researcher"]


def test_europepmc_mapping():
    p = europepmc.to_paper(EUROPEPMC_ITEM)
    assert p.mesh_terms == ["Bees"]
    assert p.doi == "10.1038/s41597-024-00001-2"


def test_merge_prefers_primary_and_unions_lists():
    a = openalex.to_paper(OPENALEX_WORK)
    a.abstract = None                       # simulate a missing OpenAlex abstract
    b = crossref.to_paper(CROSSREF_ITEM)
    c = europepmc.to_paper(EUROPEPMC_ITEM)
    merged = merge_all([a], [b], [c])
    assert len(merged) == 1                 # deduplicated on DOI
    paper = next(iter(merged.values()))
    assert paper.abstract.startswith("We present")   # backfilled from Crossref
    assert set(paper.sources) == {"openalex", "crossref", "europepmc"}
    assert paper.mesh_terms == ["Bees"]


# --------------------------------------------------------------------------- #
# scoring
# --------------------------------------------------------------------------- #
def test_score_text_detects_core_topics():
    hits, relevance, matched, n_core = score_text(
        "A global dataset of wild bee pollinator occurrences from GBIF across "
        "croplands, derived from Sentinel-2 remote sensing and WorldClim."
    )
    assert "pollination" in matched
    assert n_core >= 1
    assert 0 < relevance <= 1


def test_score_text_rejects_unrelated():
    hits, relevance, matched, n_core = score_text(
        "A dataset of magnetic resonance images of the human brain in patients "
        "with epilepsy, acquired at 3 Tesla."
    )
    assert n_core == 0
    assert relevance < 0.12


def test_relevance_saturates():
    _, low, _, _ = score_text("bee " * 3 + "pollinator")
    _, high, _, _ = score_text("bee " * 300 + "pollinator")
    assert high - low < 0.15, "repetition must not dominate the score"


@pytest.mark.parametrize("text,expected", [
    ("A global dataset covering all continents", "global"),
    ("A pan-European monitoring dataset", "continental"),
    ("A nationwide survey in Germany", "national"),
    ("Measurements from three experimental plots", "local"),
    ("A dataset of things", "unknown"),
])
def test_classify_scope(text, expected):
    assert classify_scope(text) == expected


def test_keep_rule():
    p = openalex.to_paper(OPENALEX_WORK)
    score([p])
    assert keep(p) is True
    q = Paper(title="MRI of the human brain", abstract="Epilepsy patients at 3T.")
    score([q])
    assert keep(q) is False


# --------------------------------------------------------------------------- #
# dataset-link extraction
# --------------------------------------------------------------------------- #
def test_extract_from_fulltext():
    sections = europepmc.extract_data_sections(FULLTEXT_XML)
    assert any("data records" in k for k in sections)
    links, repos = extract_dataset_links(" ".join(sections.values()),
                                         exclude_dois={"10.1038/s41597-024-00001-2"})
    assert "https://doi.org/10.5281/zenodo.7654321" in links
    assert "Zenodo" in repos and "figshare" in repos
    assert "PRJNA123456" in links


def test_extract_excludes_own_doi():
    text = "This article (https://doi.org/10.5281/zenodo.1) describes data."
    links, _ = extract_dataset_links(text, exclude_dois={"10.5281/zenodo.1"})
    assert links == []


def test_extract_ignores_non_repository_dois():
    links, repos = extract_dataset_links("See 10.1016/j.ecolind.2020.106000 for context.")
    assert links == [] and repos == []


# --------------------------------------------------------------------------- #
# pipeline I/O
# --------------------------------------------------------------------------- #
def test_jsonl_roundtrip(tmp_path: Path):
    papers = [openalex.to_paper(OPENALEX_WORK)]
    score(papers)
    path = save_jsonl(papers, tmp_path / "x.jsonl")
    back = load_jsonl(path)
    assert back[0].doi == papers[0].doi
    assert back[0].matched_topics == papers[0].matched_topics


def test_dataframe_and_summary():
    papers = [openalex.to_paper(OPENALEX_WORK)]
    selected = score(papers)
    df = to_dataframe(selected)
    assert list(df.columns)[:3] == ["key", "kind", "source"]
    assert "records total" in summarise(selected)


# --------------------------------------------------------------------------- #
# paginated harvest against a fake session
# --------------------------------------------------------------------------- #
class FakeSession:
    """Minimal stand-in for PoliteSession covering the two-page cursor path."""

    mailto = "test@example.org"

    def __init__(self):
        self.calls = 0

    def get_json(self, url, params=None):
        if "/sources/" in url:
            return {"id": "https://openalex.org/S1", "display_name": "Scientific Data",
                    "works_count": 2}
        self.calls += 1
        if self.calls == 1:
            return {"results": [OPENALEX_WORK], "meta": {"next_cursor": "abc"}}
        if self.calls == 2:
            second = dict(OPENALEX_WORK, id="https://openalex.org/W124",
                          doi="10.1038/s41597-024-00002-3")
            return {"results": [second], "meta": {"next_cursor": None}}
        return {"results": [], "meta": {"next_cursor": None}}


def test_openalex_cursor_pagination():
    session = FakeSession()
    source, papers = openalex.harvest(session, "2052-4463")
    assert source["display_name"] == "Scientific Data"
    assert len(papers) == 2
    assert {p.doi for p in papers} == {"10.1038/s41597-024-00001-2",
                                       "10.1038/s41597-024-00002-3"}


def test_max_records_stops_early():
    session = FakeSession()
    works = list(openalex.iter_works(session, "https://openalex.org/S1",
                                     max_records=1))
    assert len(works) == 1


# --------------------------------------------------------------------------- #
# v2: repository adapters, any-journal channel, cross-linking, report
# --------------------------------------------------------------------------- #
DRYAD_ITEM = {
    "identifier": "doi:10.5061/dryad.q2bvq83xx",
    "title": "Bumblebee foraging under neonicotinoid exposure across German farmland",
    "abstract": "<p>Bombus terrestris colonies in agricultural landscapes nationwide in Germany.</p>",
    "authors": [{"firstName": "A", "lastName": "Author"}],
    "keywords": ["pollination", "pesticides"],
    "relatedWorks": [{"relationship": "article", "identifierType": "DOI",
                      "identifier": "https://doi.org/10.1111/1365-2664.13000"}],
    "publicationDate": "2021-05-04", "license": "https://creativecommons.org/publicdomain/zero/1.0/",
    "locations": [{"place": "Germany"}],
}
ZENODO_HIT = {
    "doi": "10.5281/zenodo.7654321", "conceptdoi": "10.5281/zenodo.7654320",
    "metadata": {"title": "Wild bee occurrences compilation", "description": "Global wild bee occurrence data.",
                 "publication_date": "2023-02-01", "resource_type": {"type": "dataset"},
                 "creators": [{"name": "Someone"}], "keywords": ["bees"],
                 "license": {"id": "cc-by-4.0"},
                 "related_identifiers": [{"identifier": "10.1038/s41597-023-0001", "scheme": "doi",
                                          "relation": "isSupplementTo"}]},
    "stats": {"unique_downloads": 250}, "links": {"self_html": "https://zenodo.org/records/7654321"},
}
GBIF_ITEM = {"key": "abcd-1234", "doi": "10.15468/dl.xyz", "title": "Pollinator observations of Chile",
             "description": "Bee and hoverfly occurrences.", "type": "OCCURRENCE", "created": "2022-07-01T00:00:00",
             "publishingOrganizationTitle": "Universidad de Chile", "recordCount": 12000,
             "license": "http://creativecommons.org/licenses/by/4.0/legalcode", "keywords": ["pollination"]}
DATACITE_ITEM = {"attributes": {
    "doi": "10.1594/PANGAEA.912345", "titles": [{"title": "Insect biomass Malaise trap time series Germany"}],
    "descriptions": [{"description": "Weekly insect biomass 2016-2020 nationwide."}],
    "publisher": "PANGAEA", "publicationYear": 2021, "types": {"resourceTypeGeneral": "Dataset"},
    "creators": [{"name": "X"}], "subjects": [{"subject": "insect decline"}],
    "relatedIdentifiers": [{"relatedIdentifier": "10.1371/journal.pone.0185809", "relatedIdentifierType": "DOI",
                            "relationType": "IsSupplementTo"}],
    "geoLocations": [{"geoLocationPlace": "Germany"}], "rightsList": [{"rightsIdentifier": "CC-BY-4.0"}],
    "citationCount": 12, "url": "https://doi.pangaea.de/10.1594/PANGAEA.912345"}}
EPMC_ANY = {"doi": "10.1111/1365-2664.13000", "title": "Landscape pesticide load reduces bumblebee colony growth",
            "abstractText": "Bombus colonies across farmland; data are archived in Dryad.", "pmid": "31000000",
            "pmcid": "PMC7000000", "pubYear": "2020", "pubType": "research-article", "hasData": "Y",
            "hasSuppl": "N", "journalInfo": {"journal": {"title": "Journal of Applied Ecology"}}}


def test_dryad_mapping():
    r = dryad.to_record(DRYAD_ITEM)
    assert r.dataset_doi == "10.5061/dryad.q2bvq83xx"
    assert r.article_doi == "10.1111/1365-2664.13000"
    assert r.repository == "Dryad" and r.kind == "repository_dataset"
    assert "<p>" not in r.abstract


def test_zenodo_mapping():
    r = zenodo.to_record(ZENODO_HIT)
    assert r.dataset_doi == "10.5281/zenodo.7654321"
    assert r.article_doi == "10.1038/s41597-023-0001"
    assert r.download_count == 250 and r.license == "cc-by-4.0"


def test_gbif_mapping():
    r = gbif.to_record(GBIF_ITEM)
    assert r.repository == "GBIF" and r.record_count == 12000
    assert r.dataset_url == "https://www.gbif.org/dataset/abcd-1234"


def test_datacite_mapping_prefix_and_relations():
    r = datacite.to_record(DATACITE_ITEM)
    assert r.repository == "PANGAEA"
    assert r.article_doi == "10.1371/journal.pone.0185809"
    assert r.geo_locations == ["Germany"]
    assert r.license == "CC-BY-4.0"


def test_europepmc_any_journal_mapping_and_query():
    r = europepmc.to_paper(EPMC_ANY, source="europepmc-any", kind="article_with_data")
    assert r.kind == "article_with_data" and r.journal == "Journal of Applied Ecology"
    assert "epmc:hasData" in r.term_hits and "epmc:hasSuppl" not in r.term_hits
    q = europepmc.build_any_journal_query(["pollinat*", '"wild bee"'], 2016, 2026)
    assert "PUB_YEAR:[2016 TO 2026]" in q and "dryad" in q and "HAS_DATA:y" in q


def test_datalinks_walker():
    class S:
        mailto = "t@e.org"
        def get_json(self, url, params=None, max_retries=None):
            assert "/MED/31000000/datalinks" in url, "documented form is MED/{pmid}"
            return {"dataLinkList": {"Category": [{"Name": "Data Citations", "Section": [
                {"Linklist": {"Link": [{"Target": {"Identifier": {"ID": "10.5061/dryad.x", "IDScheme": "DOI"},
                                                    "URL": "https://doi.org/10.5061/dryad.x"},
                                         "Provider": {"Name": "Scholix"}}]}}]}]}}
    links = europepmc.fetch_datalinks(S(), "31000000", "PMC1")
    assert links and links[0]["url"] == "https://doi.org/10.5061/dryad.x"
    assert links[0]["provider"] == "Scholix"


def test_cross_link_paper_and_dataset():
    paper = openalex.to_paper(OPENALEX_WORK)
    paper.dataset_links = ["https://doi.org/10.5281/zenodo.7654321"]
    ds = zenodo.to_record(ZENODO_HIT)
    n = cross_link([paper, ds])
    assert n == 1 and ds.key in paper.linked_keys and paper.key in ds.linked_keys
    assert paper.dataset_doi == "10.5281/zenodo.7654321"


def test_usefulness_prefers_global_linked_recent():
    a = dryad.to_record(DRYAD_ITEM)                   # national, 2021
    b = zenodo.to_record(ZENODO_HIT)                  # global, 2023, downloads
    score([a, b])
    assert b.usefulness > a.usefulness


def test_type_filter_drops_errata():
    from scidata_miner.config import EXCLUDED_TYPES
    assert "erratum" in EXCLUDED_TYPES and "data-paper" not in EXCLUDED_TYPES


def test_report_builds(tmp_path: Path):
    from scidata_miner.report import build_report, build_summary_xlsx
    recs = [openalex.to_paper(OPENALEX_WORK, "scientific-data"), dryad.to_record(DRYAD_ITEM),
            zenodo.to_record(ZENODO_HIT), gbif.to_record(GBIF_ITEM), datacite.to_record(DATACITE_ITEM)]
    score(recs)
    cross_link(recs)
    p = build_report(recs, tmp_path / "r.docx", run_meta={"from_year": 2016, "to_year": 2026,
                                                           "journals": ["scientific-data"], "repositories": ["dryad"]})
    assert p.exists() and p.stat().st_size > 10000
    x = build_summary_xlsx(recs, tmp_path / "s.xlsx")
    assert x.exists()


def test_exclusion_title_rule_and_dominance():
    from scidata_miner.exclusion import exclusion_reason
    from scidata_miner.records import Record
    from scidata_miner.scoring import annotate
    g = Record(doi="10.1/g", title="Chromosome-level genome assembly of the honey bee Apis mellifera",
               abstract="We present a reference genome.", publication_year=2024)
    m = Record(doi="10.1/m", title="MRI scans of the human brain in epilepsy patients",
               abstract="3T images from 120 patients.", publication_year=2022)
    c = Record(doi="10.1/c", title="ApisTox: small molecules toxic to honey bees",
               abstract="A cheminformatics benchmark of compounds with SMILES.", publication_year=2025)
    e = Record(doi="10.1/e", title="Honey bee colony survey across Europe",
               abstract="Apis mellifera colony losses from 2,000 apiaries; species were confirmed by DNA "
                        "barcoding where morphology was ambiguous. Deposited in Zenodo.", publication_year=2024)
    d = Record(doi="10.1/d", title="Bee samples from Iowa farms",
               abstract="Reads were sequenced on Illumina; genes and loci were annotated; the assembly and "
                        "SNPs are in GenBank and the SRA BioProject.", publication_year=2024)
    annotate([g, m, c, e, d])
    assert exclusion_reason(g) == "genomics_molecular:title"
    assert exclusion_reason(m) == "biomedical_clinical:title"
    assert exclusion_reason(c) == "chemistry_molecular:title"
    assert exclusion_reason(e) is None, "one incidental barcoding mention must not exclude an ecology dataset"
    assert exclusion_reason(d) == "genomics_molecular:dominance"


def test_score_sets_excluded_and_unselects():
    from scidata_miner.records import Record
    g = Record(doi="10.1/g", title="Transcriptome of the bumblebee Bombus terrestris", abstract="RNA-seq.",
               publication_year=2024)
    score([g])
    assert g.excluded_reason and not g.selected


def test_dl_classifier():
    from scidata_miner.records import Record
    a = Record(doi="10.1/a", title="An annotated image dataset of insects on flowers",
               abstract="12,000 images with bounding boxes in COCO format; train/val/test splits; a YOLO baseline.")
    b = Record(doi="10.1/b", title="Wild bee occurrence records for Europe",
               abstract="Tabular occurrence records from GBIF.")
    c = Record(doi="hf:x/y", title="bee sounds", abstract=None, keywords=["modality:audio", "task_categories:audio-classification"])
    score([a, b, c])
    assert a.dl_ready and "image" in a.dl_modality and a.dl_annotation
    assert not b.dl_ready
    assert c.dl_ready and "audio" in c.dl_modality


HF_ITEM = {"id": "lab/insect-detect", "author": "lab", "downloads": 1234, "likes": 7, "createdAt": "2024-05-01T00:00:00.000Z",
           "tags": ["task_categories:object-detection", "modality:image", "license:cc-by-4.0", "size_categories:10K<n<100K"],
           "cardData": {"pretty_name": "Insect Detect"}, "private": False}


def test_huggingface_mapping_and_card():
    r = huggingface.to_record(HF_ITEM)
    assert r.repository == "Hugging Face" and r.dataset_url.endswith("/datasets/lab/insect-detect")
    assert r.license == "cc-by-4.0" and r.download_count == 1234 and r.publication_year == 2024

    class S:
        mailto = "t@e.org"
        def get_text(self, url, params=None, accept=None, max_retries=None):
            return "---\nlicense: cc-by-4.0\n---\n# Insect Detect\nAnnotated **images** of insects with [labels](x)."
    card = huggingface.fetch_card(S(), "lab/insect-detect")
    assert card.startswith("Insect Detect") and "**" not in card and "labels" in card


# --------------------------------------------------------------------------- #
# End-to-end: every stage against a fake network, both Word reports produced
# --------------------------------------------------------------------------- #
class FakeNet:
    """Serves canned payloads for every endpoint the pipeline touches."""
    mailto = "t@e.org"

    def __init__(self):
        self.calls = []

    def stats(self):
        return f"{len(self.calls)} fake requests"

    def get_json(self, url, params=None, max_retries=None):
        self.calls.append(url)
        p = params or {}
        if "openalex.org/sources" in url:
            return {"id": "https://openalex.org/S1", "display_name": "Scientific Data", "works_count": 2}
        if "openalex.org/works" in url:
            if "doi:" in p.get("filter", ""):          # resolve_dois
                return {"results": [dict(OPENALEX_WORK, doi="10.1111/1365-2664.13000",
                                         display_name="Landscape pesticide load reduces bumblebee colony growth")],
                        "meta": {"next_cursor": None}}
            if p.get("cursor") == "*":
                genome = dict(OPENALEX_WORK, id="https://openalex.org/W9", doi="10.1038/s41597-024-00009-9",
                              display_name="Chromosome-level genome assembly of the honey bee",
                              abstract_inverted_index={"Reads": [0], "in": [1], "SRA.": [2]})
                erratum = dict(OPENALEX_WORK, id="https://openalex.org/W8", doi="10.1038/s41597-024-00008-8", type="erratum")
                return {"results": [OPENALEX_WORK, genome, erratum], "meta": {"next_cursor": None}}
            return {"results": [], "meta": {"next_cursor": None}}
        if "crossref.org" in url:
            return {"message": {"items": [CROSSREF_ITEM], "next-cursor": None}}
        if "europepmc/webservices/rest/search" in url:
            q = p.get("query", "")
            if "ISSN" in q:
                return {"resultList": {"result": [EUROPEPMC_ITEM]}, "nextCursorMark": "*"}
            return {"resultList": {"result": [EPMC_ANY]}, "nextCursorMark": "*"}
        if "/datalinks" in url:
            return {"dataLinkList": {"Category": [{"Name": "Data Citations", "Section": [
                {"Linklist": {"Link": [{"Target": {"Identifier": {"ID": "10.5061/dryad.q2bvq83xx", "IDScheme": "DOI"},
                                                    "URL": "https://doi.org/10.5061/dryad.q2bvq83xx"},
                                         "Provider": {"Name": "Scholix"}}]}}]}]}}
        if "datadryad.org" in url:
            return {"_embedded": {"stash:datasets": [DRYAD_ITEM]}, "total": 1}
        if "zenodo.org" in url:
            return {"hits": {"hits": [ZENODO_HIT], "total": 1}}
        if "gbif.org" in url:
            return {"results": [GBIF_ITEM], "endOfRecords": True}
        if "datacite.org" in url:
            return {"data": [DATACITE_ITEM], "links": {}}
        if "huggingface.co/api/datasets" in url:
            return [HF_ITEM]
        raise AssertionError(f"unexpected URL {url}")

    def get_text(self, url, params=None, accept=None, max_retries=None):
        self.calls.append(url)
        if "fullTextXML" in url:
            return FULLTEXT_XML
        if "README.md" in url:
            return "# Insect Detect\nAnnotated images of insects with bounding boxes for object detection."
        return None


def test_end_to_end_all_stages_produce_both_reports(tmp_path: Path):
    from scidata_miner.pipeline import (attach_articles, build_master, enrich_with_datalinks,
                                        enrich_with_fulltext, export, harvest_any_journal,
                                        harvest_dl_datasets, harvest_journal, harvest_repositories,
                                        save_jsonl, score)
    from scidata_miner.report import build_report, build_summary_xlsx
    net = FakeNet()
    files = []

    meta, recs = harvest_journal(net, "scientific-data", from_date="2016-01-01", to_date="2026-12-31")
    assert meta["display_name"] == "Scientific Data"
    assert all(r.type != "erratum" for r in recs), "errata must be dropped at harvest"
    score(recs); enrich_with_fulltext(net, recs)
    files.append(save_jsonl(recs, tmp_path / "journal_scientific-data.jsonl"))

    recs = harvest_repositories(net, ["dryad", "zenodo", "gbif", "datacite"], ["pollination"], 2016, 2026, 50)
    attach_articles(net, recs); score(recs)
    assert any(r.article_title for r in recs), "repository datasets must get their article title attached"
    files.append(save_jsonl(recs, tmp_path / "repositories.jsonl"))

    recs = harvest_dl_datasets(net, ["huggingface", "zenodo"], ["pollination", "insect_ecology"], 2016, 2026, 50)
    score(recs)
    assert any(r.source == "huggingface" and r.dl_ready for r in recs)
    files.append(save_jsonl(recs, tmp_path / "dl_datasets.jsonl"))

    recs = harvest_any_journal(net, ["pollination"], 2016, 2026, max_records=50)
    score(recs); enrich_with_datalinks(net, recs)
    assert recs and recs[0].kind == "article_with_data" and recs[0].dataset_links
    files.append(save_jsonl(recs, tmp_path / "articles_with_data.jsonl"))

    master, excluded = build_master(files)
    assert excluded and all(r.excluded_reason for r in excluded), "genome paper must be excluded"
    assert all(not r.excluded_reason for r in master)
    kinds = {r.kind for r in master}
    assert kinds == {"data_paper", "repository_dataset", "article_with_data"}
    export(master, tmp_path, "master"); export(excluded, tmp_path, "excluded", xlsx=False)
    meta = {"from_year": 2016, "to_year": 2026, "journals": ["scientific-data"], "repositories": ["dryad"],
            "n_harvested": len(master) + len(excluded)}
    a = build_report(master, tmp_path / "summary_report.docx", run_meta=meta, excluded=excluded)
    b = build_report(master, tmp_path / "summary_deep_learning.docx", run_meta=meta, excluded=excluded, mode="dl")
    build_summary_xlsx(master, tmp_path / "s.xlsx"); build_summary_xlsx(master, tmp_path / "d.xlsx", mode="dl")
    assert a.exists() and b.exists() and (tmp_path / "excluded.csv").exists()
    # the excluded audit file names the reason
    assert "genomics_molecular:title" in (tmp_path / "excluded.csv").read_text(encoding="utf-8")


def test_circuit_breaker_opens_after_consecutive_failures(monkeypatch):
    """A dead host must cost seconds, not days: after BREAKER_THRESHOLD failures
    the session refuses further calls to that host without touching the network."""
    import scidata_miner.net as net
    from scidata_miner.net import HostUnavailable, PoliteSession

    class Resp:
        status_code = 500
        headers = {}
        text = "boom"

    session = PoliteSession("t@e.org", cache_dir=None, use_cache=False, max_retries=0)
    monkeypatch.setattr(session.session, "get", lambda *a, **k: Resp())
    monkeypatch.setattr(net.time, "sleep", lambda s: None)
    for _ in range(net.BREAKER_THRESHOLD):
        with pytest.raises(RuntimeError):
            session.get_json("https://www.ebi.ac.uk/europepmc/webservices/rest/MED/1/datalinks")
    with pytest.raises(HostUnavailable):
        session.get_json("https://www.ebi.ac.uk/europepmc/webservices/rest/MED/2/datalinks")
    assert session.n_requests == net.BREAKER_THRESHOLD


def test_datalinks_stage_stops_on_open_breaker():
    from scidata_miner.net import HostUnavailable
    from scidata_miner.pipeline import enrich_with_datalinks
    from scidata_miner.records import Record

    class Dead:
        mailto = "t@e.org"
        def get_json(self, url, params=None, max_retries=None):
            raise HostUnavailable("open")
    recs = [Record(doi=f"10.1/{i}", kind="article_with_data", pmid=str(i), selected=True) for i in range(50)]
    n = enrich_with_datalinks(Dead(), recs)
    assert n == 0


def test_zenodo_variant_ladder_falls_through_on_400():
    import scidata_miner.sources.zenodo as z
    z._working_variant = None
    seen = []

    class S:
        mailto = "t@e.org"
        def get_json(self, url, params=None, max_retries=None):
            seen.append(dict(params))
            if params.get("sort") == "newest":
                raise RuntimeError("HTTP 400 for ... :: invalid sort")
            return {"hits": {"hits": [ZENODO_HIT], "total": 1}}
    recs = z.search(S(), ['"wild bee"', "bombus"], 2016, 2026, max_records=10)
    assert len(recs) == 1
    assert seen[0].get("sort") == "newest" and seen[1].get("sort") == "bestmatch"
    assert z._working_variant == {"type": "dataset", "sort": "bestmatch"}
    z._working_variant = None


def test_huggingface_uses_single_tokens_per_topic():
    calls = []

    class S:
        mailto = "t@e.org"
        def get_json(self, url, params=None, max_retries=None):
            calls.append(params["search"])
            return [HF_ITEM]
        def get_text(self, url, params=None, accept=None, max_retries=None):
            return None
    huggingface.search(S(), ['"bee detection"', '"pollinator" images'], 2016, 2026, topic="pollination")
    assert "bee" in calls and all(" " not in c for c in calls), "HF search must be single tokens"


def test_zenodo_page_size_depends_on_token():
    import scidata_miner.sources.zenodo as z
    from scidata_miner.net import PoliteSession
    anon = PoliteSession("t@e.org", cache_dir=None, use_cache=False)
    assert z.page_size(anon) == 25
    anon.set_token("zenodo.org", "abc")
    assert z.page_size(anon) == 100
    assert "Authorization" in anon.host_headers["zenodo.org"]


def test_zenodo_stops_ladder_on_size_error():
    import scidata_miner.sources.zenodo as z
    z._working_variant = None
    calls = []

    class S:
        mailto = "t@e.org"
        host_headers = {}
        def get_json(self, url, params=None, max_retries=None):
            calls.append(params)
            raise RuntimeError('HTTP 400 :: {"errors": [{"field": "size", "messages": ["Page size cannot be greater than 25"]}]}')
    with pytest.raises(RuntimeError):
        list(z.iter_records(S(), "bees", max_records=10))
    assert len(calls) == 1, "a page-size rejection must not cycle through every variant"
    assert calls[0]["size"] == 25
    z._working_variant = None


def test_describe_extracts_kind_sentence_and_facts():
    from scidata_miner.describe import describe
    from scidata_miner.records import Record
    r = Record(doi="10.1/x", title="A global dataset of wild bee occurrences",
               abstract="Pollinators are declining worldwide. However, data remain scattered. Here we present a "
                        "database comprising 1.2 million occurrence records for 2,083 wild bee species collected "
                        "between 1990 and 2020 across Europe.", spatial_scope="global")
    kind, line = describe(r)
    assert kind == "species occurrence records"
    assert line.startswith("species occurrence records: Here we present a database")
    assert "1990–2020" in line and "Europe" in line and "wild bee" in line


def test_describe_gbif_and_huggingface_use_metadata():
    from scidata_miner.describe import data_kind
    from scidata_miner.records import Record
    assert data_kind(Record(source="gbif", type="checklist", title="x")) == "species checklist / taxonomy"
    assert data_kind(Record(source="huggingface", title="x", keywords=["modality:audio"])) == "audio / acoustic recordings"


def test_topic_outputs_no_relevance_filter(tmp_path: Path):
    from scidata_miner.records import Record
    from scidata_miner.topic_report import build_all_topic_outputs, topic_members
    recs = [
        Record(doi="10.1/a", source="scientific-data", title="Wild bee occurrences of Europe",
               abstract="Occurrence records of bees.", publication_year=2022),
        Record(doi="10.1/b", source="dryad", title="Soil moisture plots", abstract="A single mention of pollen load "
               "in a soil study.", publication_year=2021),
        Record(doi="10.1/g", source="scientific-data", title="Genome assembly of a bee", abstract="Reads.", publication_year=2024),
    ]
    score(recs)
    members = topic_members(recs, "pollination")
    keys = {r.doi for r in members}
    assert "10.1/a" in keys and "10.1/b" in keys, "low-relevance records must still be in the topic file"
    assert "10.1/g" not in keys, "excluded genome record must not be in the topic file"
    written = build_all_topic_outputs(recs, tmp_path, topics=["pollination"], run_meta={"from_year": 2016, "to_year": 2026})
    assert (tmp_path / "pollination.xlsx").exists() and (tmp_path / "pollination.docx").exists()
    assert (tmp_path / "pollination.csv").exists()
    import pandas as pd
    df = pd.read_excel(tmp_path / "pollination.xlsx", sheet_name="records")
    assert set(df["doi"]) == {"10.1/a", "10.1/b"}
    assert "data_summary" in df.columns and df["data_summary"].notna().all()


def test_excel_safe_removes_control_characters(tmp_path: Path):
    import pandas as pd
    from scidata_miner.pipeline import excel_safe_df, export
    from scidata_miner.records import Record
    bad = "Public Biodiversity Data\x0b A collection\x1f of datasets"
    df = excel_safe_df(pd.DataFrame({"x": [bad]}))
    assert "\x0b" not in df["x"][0] and "\x1f" not in df["x"][0]
    r = Record(doi="10.1/x", title="t", abstract=bad, source="datacite", publication_year=2024)
    score([r])
    files = export([r], tmp_path, "m")                 # must not raise and must produce the xlsx
    assert any(f.suffix == ".xlsx" for f in files)


def test_non_paper_title_filter():
    from scidata_miner.pipeline import is_non_paper
    from scidata_miner.records import Record
    assert is_non_paper(Record(title="Publisher Correction: A global bee dataset"))
    assert is_non_paper(Record(title="Author Correction: something"))
    assert is_non_paper(Record(title="Erratum to: A dataset"))
    assert not is_non_paper(Record(title="A dataset of corrections applied to weather stations"))
    assert is_non_paper(Record(title="Fine paper", type="erratum"))


def test_breaker_wait_retries_once(monkeypatch):
    from scidata_miner import pipeline
    from scidata_miner.net import HostUnavailable
    calls = {"n": 0}

    class S:
        def breaker_remaining(self, host):
            return 1.0
    def fn(session, terms, fy, ty, **kw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise HostUnavailable("open")
        return ["ok"]
    monkeypatch.setattr(pipeline.time, "sleep", lambda s: None)
    out = pipeline._call_with_breaker_wait(S(), fn, "zenodo", "pollination", [], 2016, 2026, {})
    assert out == ["ok"] and calls["n"] == 2
