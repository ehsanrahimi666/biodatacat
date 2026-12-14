"""One-line "what does this dataset provide" descriptions, rule-based.

No language model is involved, so the line is an *extraction*, not an
interpretation: the data kind is classified from vocabulary, the key sentence
is the abstract sentence that most resembles a dataset description, and the
tail collects concrete facts the text states outright (taxa, extent, years,
resolution, size). When the abstract is vague the line will be vague too;
``data_kind`` is the more reliable of the two fields.
"""

from __future__ import annotations

import re
from typing import Sequence

from .config import SCOPE_PATTERNS
from .records import Record

# --------------------------------------------------------------------------- #
# Kind of data -- first match wins, so order is from specific to generic
# --------------------------------------------------------------------------- #
DATA_KIND_RULES: list[tuple[str, str]] = [
    ("annotated images", r"annotated images?|bounding[- ]box|segmentation masks?|labell?ed images?|image dataset|"
                         r"training images?|object detection|(?:semantic|instance) segmentation"),
    ("video", r"\bvideos?\b|video footage|video clips?|time-?lapse"),
    ("audio / acoustic recordings", r"\baudio\b|acoustic|bioacoustic|sound recordings?|spectrograms?|passive acoustic"),
    ("point cloud / LiDAR", r"point clouds?|\blidar\b|laser scanning|\buls\b|\btls\b"),
    ("images / photographs", r"\bimages?\b|photographs?|\bphotos?\b|camera[- ]traps?|micrographs?|orthomosaics?"),
    ("interaction network", r"interaction networks?|\w+[- ]\w+ interactions?|species interactions?|"
                            r"interaction (?:data|records?|datasets?)|food webs?|visitation (?:data|records?)|"
                            r"pollination networks?|bipartite"),
    ("trait database", r"trait (?:database|dataset|data)|functional traits?|morphological traits?|life[- ]history traits?"),
    ("species checklist / taxonomy", r"checklists?|species lists?|taxonomic (?:list|catalogue|inventory)|nomenclatur\w*"),
    ("species occurrence records", r"occurrence records?|occurrences|presence(?:-only)? records?|observations? of|sightings|"
                                   r"specimen records?|sampling[- ]event|distribution records?|collection records?"),
    ("gridded raster / map product", r"gridded|\brasters?\b|\d+(?:\.\d+)? ?(?:m|km|arc-?sec\w*) (?:spatial )?resolution|"
                                     r"land ?cover maps?|global maps?|\bmosaics?\b|\btiles\b|geotiff|netcdf|\bmaps? of\b"),
    ("vector / GIS layers", r"shapefiles?|\bpolygons?\b|vector (?:data|layers?)|field boundar\w*|geodatabase|geopackage|"
                            r"\bkml\b|geojson"),
    ("time series", r"time[- ]series|daily (?:data|records|observations|values)|monthly (?:data|records|means)|"
                    r"hourly|long-?term monitoring|continuous (?:recording|measurements)"),
    ("model outputs / projections", r"projections?|predicted (?:maps?|distributions?)|habitat suitability maps?|"
                                    r"simulat(?:ed|ion) outputs?|scenario\w*|ensemble"),
    ("software / code", r"\bR package\b|python (?:package|library)|software|toolbox|pipeline code|source code"),
    ("literature-compiled database", r"compiled from (?:the )?(?:published )?literature|meta-?analy\w*|"
                                     r"literature (?:search|review|synthesis)|brings together data from|synthesi[sz]ed database|"
                                     r"\d[\d,]* (?:studies|publications|papers|sources|articles)"),
    ("field measurements (tabular)", r"measurements?|survey data|plot[- ]level|field data|samples? (?:were )?collected|"
                                     r"\bcounts?\b|abundance data|biomass data|experimental data|questionnaire"),
    ("map / spatial product", r"\bmapp?(?:ing|ed|s)?\b"),
    ("database (tabular)", r"\bdatabase\b|\bdata ?bases\b"),
    ("dataset (tabular, type unspecified)", r"\bdata ?sets?\b|\bdata\b"),
]
KIND_RE = [(k, re.compile(rx, re.IGNORECASE)) for k, rx in DATA_KIND_RULES]

# Repository / source metadata beats text when it is unambiguous
GBIF_TYPE_KIND = {"occurrence": "species occurrence records", "checklist": "species checklist / taxonomy",
                  "sampling_event": "species occurrence records (sampling events)", "metadata": "metadata record"}

# --------------------------------------------------------------------------- #
# Facts stated in the text
# --------------------------------------------------------------------------- #
TAXA = [
    r"honey ?bees?", r"bumble ?bees?", r"wild bees?", r"stingless bees?", r"solitary bees?", r"\bbees\b",
    r"hover ?fl(?:y|ies)", r"syrphids?", r"butterfl(?:y|ies)", r"moths?", r"beetles?", r"carabids?", r"\bants\b",
    r"spiders?", r"dragonfl(?:y|ies)", r"mosquito(?:es)?", r"aphids?", r"grasshoppers?", r"pollinators?",
    r"insects?", r"arthropods?", r"invertebrates?", r"\bbirds?\b", r"\bbats?\b", r"mammals?", r"amphibians?",
    r"reptiles?", r"\bfish(?:es)?\b", r"corals?", r"\bplants?\b", r"\btrees?\b", r"grass(?:es)?", r"crops?",
    r"wheat", r"maize", r"\brice\b", r"soybean", r"orchards?", r"vineyards?", r"forests?", r"grasslands?",
    r"wetlands?", r"soils?", r"fungi", r"lichens?", r"phytoplankton", r"zooplankton", r"macroinvertebrates?",
    r"weeds?", r"vegetation",
]
TAXA_RE = [re.compile(rf"\b(?:{t})\b", re.IGNORECASE) for t in TAXA]

PLACE_RE = [re.compile(rf"\b(?:{p})\b", re.IGNORECASE)
            for scope in ("continental", "national") for p in SCOPE_PATTERNS[scope]
            if not p.startswith(("nationwide", "national", "country", "pan-", "eu-", "conterminous", "contiguous"))]
GLOBAL_RE = re.compile(r"\b(?:global\w*|world-?wide|all continents)\b", re.IGNORECASE)

YEAR_RANGE_RE = re.compile(r"\b((?:19|20)\d{2})\s*(?:–|-|to|and|through)\s*((?:19|20)\d{2})\b")
RESOLUTION_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(?:-|\s)?(m|km|cm|arc-?sec(?:ond)?s?|arc-?min(?:ute)?s?|°|degrees?)\b"
    r"(?:\s*(?:x|×)\s*\d+(?:\.\d+)?\s*(?:m|km)?)?\s*(?:spatial\s+)?(?:resolution|grid|pixels?|cells?)",
    re.IGNORECASE)
SIZE_RE = re.compile(
    r"\b(\d{1,3}(?:[,.]\d{3})+|\d+(?:\.\d+)?)\s*(million|thousand|billion|k|M)?\s*"
    r"(images?|photos?|photographs?|records?|occurrences?|observations?|specimens?|samples?|sites?|plots?|"
    r"species|individuals?|hours?|recordings?|clips?|videos?|files?|tiles?|scenes?|points?|polygons?|"
    r"stations?|transects?|surveys?|colonies|nests?|trees|interactions?|networks?|annotations?|"
    r"bounding boxes|labels?|measurements?)\b", re.IGNORECASE)

STRONG_RE = re.compile(
    r"\b(?:here,? we|we (?:present|provide|describe|compiled?|release|introduce|report|constructed|assembled|created|"
    r"built|generated|developed|make available|collated|curated)|"
    r"this (?:dataset|database|data ?set|data paper|data descriptor|collection|catalogue|atlas|inventory)|"
    r"(?:dataset|database|data ?set|collection|catalogue|inventory|atlas|repository|resource) "
    r"(?:brings|gathers|contains|comprises|consists|provides|covers|includes|presents|holds|spans|documents|"
    r"integrates|combines|offers)|is (?:made )?available|are (?:made )?available|deposited in|accessible (?:through|via|at))\b",
    re.IGNORECASE)
NOUN_RE = re.compile(r"\b(?:datasets?|databases?|data ?sets?|data paper|collection|catalogue|inventory|atlas|corpus|"
                     r"time series|records)\b", re.IGNORECASE)
WEAK_RE = re.compile(r"\b(?:comprises|comprising|contains|containing|consists of|compiled|collected|covering|spanning|"
                     r"includes|including)\b", re.IGNORECASE)
ANTI_RE = re.compile(r"\b(however|although|results? (?:show|indicate|suggest)|we found|significantly|revealed|"
                     r"in conclusion|we discuss|pairwise|it is widely|it is crucial)\b", re.IGNORECASE)
SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")


def _clean_sentence(s: str, max_chars: int) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^(?:abstract|background|summary)[:.]?\s*", "", s, flags=re.IGNORECASE)
    if len(s) > max_chars:
        s = s[:max_chars].rsplit(" ", 1)[0] + " …"
    return s


def _sentence_score(sentence: str, index: int) -> float:
    return (2.0 * len(STRONG_RE.findall(sentence)) + 1.0 * min(2, len(NOUN_RE.findall(sentence)))
            + 0.5 * len(WEAK_RE.findall(sentence)) + 0.5 * min(2, len(SIZE_RE.findall(sentence)))
            - 1.5 * len(ANTI_RE.findall(sentence)) - 0.15 * index)


def key_sentence(abstract: str | None, max_chars: int = 170) -> str:
    """The abstract sentence that most resembles a description of the data."""
    if not abstract:
        return ""
    sentences = [x for x in SENT_SPLIT_RE.split(abstract) if len(x.split()) >= 5]
    if not sentences:
        return _clean_sentence(abstract, max_chars)
    best, best_score = sentences[0], -99.0
    for i, x in enumerate(sentences[:14]):
        sc = _sentence_score(x, i)
        if sc > best_score:
            best, best_score = x, sc
    return _clean_sentence(best, max_chars)


def data_kind(rec: Record) -> str:
    if rec.source == "gbif" and rec.type:
        return GBIF_TYPE_KIND.get(rec.type.lower(), "species occurrence records")
    if rec.source == "huggingface":
        for kw in rec.keywords:
            if kw.startswith("modality:"):
                m = kw.split(":", 1)[1]
                return {"image": "annotated images", "audio": "audio / acoustic recordings", "video": "video",
                        "tabular": "tabular data", "text": "text corpus", "geospatial": "gridded raster / map product"
                        }.get(m, m)
    text = rec.search_text
    title = rec.title or ""
    generic = ("database (tabular)", "dataset (tabular, type unspecified)", "map / spatial product")
    for kind, rx in KIND_RE:                   # title first: it is written to say what the thing is
        if kind not in generic and rx.search(title):
            return kind
    for kind, rx in KIND_RE:                   # then the abstract, specific rules before generic ones
        if rx.search(text):
            return kind
    return "dataset (type not stated)"


def _facts(rec: Record) -> list[str]:
    text = rec.search_text
    title = rec.title or ""
    facts: list[str] = []

    taxa = []
    for rx in TAXA_RE:
        m = rx.search(title) or rx.search(text)
        if m:
            t = m.group(0).lower()
            if t not in taxa:
                taxa.append(t)
        if len(taxa) >= 3:
            break
    if taxa:
        facts.append(", ".join(taxa))

    places = []
    if GLOBAL_RE.search(title) or rec.spatial_scope == "global":
        places.append("global")
    for rx in PLACE_RE:
        m = rx.search(title) or rx.search(text)
        if m:
            p = m.group(0)
            p = p[0].upper() + p[1:]
            if p.lower() not in {x.lower() for x in places}:
                places.append(p)
        if len(places) >= 2:
            break
    if places:
        facts.append("/".join(places))

    m = YEAR_RANGE_RE.search(text)
    if m and int(m.group(1)) <= int(m.group(2)):
        facts.append(f"{m.group(1)}–{m.group(2)}")

    m = RESOLUTION_RE.search(text)
    if m:
        facts.append(f"{m.group(1)} {m.group(2)}")

    sizes = []
    for m in SIZE_RE.finditer(text):
        num, mult, unit = m.group(1), m.group(2), m.group(3)
        if mult:
            num = f"{num} {mult}"
        sizes.append(f"{num} {unit.lower()}")
        if len(sizes) >= 2:
            break
    if not sizes and rec.record_count:
        sizes.append(f"{rec.record_count:,} records")
    facts.extend(sizes)
    return facts


def describe(rec: Record, max_chars: int = 300) -> tuple[str, str]:
    """Return ``(data_kind, one_line_summary)``."""
    kind = data_kind(rec)
    sentence = key_sentence(rec.abstract)
    facts = _facts(rec)
    tail = " · ".join(facts)
    line = kind
    if sentence:
        line += ": " + sentence
    if tail:
        line += f" [{tail}]"
    if len(line) > max_chars:
        line = line[:max_chars].rsplit(" ", 1)[0] + " …"
    return kind, line


def annotate_descriptions(records: Sequence[Record]) -> None:
    for rec in records:
        rec.data_kind, rec.data_summary = describe(rec)
