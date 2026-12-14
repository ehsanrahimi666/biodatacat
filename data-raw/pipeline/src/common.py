"""Shared rules for the catalogue: exclusion, taxon group, data type, realm and region classification.

All patterns and constants come from config/catalogue.yaml. Imported by src/build_full.py and
src/curate_web.py.
"""
from __future__ import annotations

import csv
import gzip
import html
import pathlib
import re
import unicodedata

import pycountry
import pycountry_convert
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
CL = CFG["classification"]


def rx(pattern: str, flags: int = re.IGNORECASE) -> re.Pattern:
    return re.compile(pattern, flags)


FALSE_POS = [rx(p) for p in CL["false_positive_patterns"]]
BINOMIAL_FALSE_POS = rx(CL["binomial_false_positives"])   # medical names that are also species binomials
EXCL = {k: rx(v) for k, v in CL["exclusion_title_patterns"].items()}
PLANT_DATA = rx(CL["plant_data_terms"])
INDEX_PRODUCTS = rx(CL["index_products"])
WILD_RODENT = rx(CL["wild_rodent_context"])
MICE = rx(r"\b(mice|rats?)\b")
WILDLIFE_IMAGERY = rx(CL["wildlife_imagery_context"])
ENGINEERING_SOIL = rx(CL["engineering_soil_terms"])
ANIMAL_GROUPS = ["mammals", "birds", "reptiles", "amphibians", "fishes", "bees", "butterflies_moths", "beetles",
                 "other_insects", "arachnids", "crustaceans", "molluscs", "cnidarians", "other_invertebrates"]
CANCER_CRAB = rx(CL["cancer_crab"])
ULTRASOUND = rx(r"\bultrasound\b")
ULTRASOUND_ECOLOGY = rx(CL["ultrasound_ecology"])
COVID = rx(r"\b(covid-?19|sars-cov-2)\b")
COVID_LAB = rx(CL["covid_laboratory_or_people"])
COVID_ECOLOGY = rx(CL["covid_ecology"])
MOLECULAR_POPULATION = rx(CL["molecular_population_terms"])
MOLECULAR_STRONG = rx(CL["molecular_strong"])
BIOLOGICAL_DATA = rx(CL["biological_data_terms"])
HOMONYM_RESCUE = rx(CL["homonym_rescue"])
HOMONYM_RESCUE_EXCLUDE = rx(CL["homonym_rescue_exclude"])
GROUP = {k: rx(v) for k, v in CL["group_patterns"].items()}
DTYPE = {k: rx(v) for k, v in CL["data_type_patterns"].items()}
REALM = {k: rx(v) for k, v in CL["realm_patterns"].items()}
GLOBAL = rx(CL["extent_patterns"]["global"])
MISLEADING = rx(CFG["regions"]["misleading_phrases"])
CONT_WORDS = {
    "Africa": rx(r"\b(africa|african|afrotropic\w*)\b"), "Asia": rx(r"\b(asia|asian|indo-?malay\w*|oriental region)\b"),
    "Europe": rx(r"\b(europe|european|palae?arctic)\b"), "North America": rx(r"\b(north america\w*|nearctic)\b"),
    "South America": rx(r"\b(south america\w*|neotropic\w*|latin america\w*|amazon\w*)\b"),
    "Oceania": rx(r"\b(oceania|australasia\w*|pacific islands)\b"), "Antarctica": rx(r"\b(antarctic\w*)\b"),
}
OCEANS = rx(CFG["regions"]["oceans"], 0)
CONTINENT_NAMES = {"AF": "Africa", "AS": "Asia", "EU": "Europe", "NA": "North America", "SA": "South America",
                   "OC": "Oceania", "AN": "Antarctica"}
# Organism terms that do not override the environmental-layer exclusion (they also name land-cover classes).
WEAK_PLANT_TERMS = rx(r"\b(trees?|vegetation|forests?|plants?|flora)\b")
BINOMIAL = re.compile(r"\b([A-Z][a-z]{2,})\s([a-z]{3,})\b")
BASIS_ORDER = {"title": 0, "scientific name": 1, "subjects": 2}
GENUS_SP = re.compile(r"\b([A-Z][a-z]{2,})\s(?:spp?)(?:\.|\b)")
STOP = set(CL["binomial_stop_words"])
GROUP_LIST = list(CL["group_patterns"])
# Marine organisms and habitats that place a bare "Mediterranean" in the sea
MARINE_LIFE = rx(r"\b(seagrass\w*|posidonia|fish\w*|plankton\w*|benth\w*|cetaceans?|dolphins?|whales?|sharks?|turtles?|"
                 r"sponges?|corals?|lagoons?|seaweeds?|macroalgae)\b")


def _country_pattern() -> tuple[re.Pattern, dict[str, str]]:
    skip = set(CFG["regions"]["ambiguous_country_names"])
    names: dict[str, str] = {}
    for c in pycountry.countries:
        try:
            cont = CONTINENT_NAMES[pycountry_convert.country_alpha2_to_continent_code(c.alpha_2)]
        except (KeyError, TypeError):
            continue
        for n in {c.name, getattr(c, "common_name", None)} - {None}:
            short = n.split(",")[0].strip()
            if short not in skip and len(short) > 3:
                names[short] = cont
    for alias, cont in {"USA": "North America", "United States": "North America", "UK": "Europe",
                        "Great Britain": "Europe", "England": "Europe", "Scotland": "Europe", "Wales": "Europe",
                        "Russia": "Europe", "South Korea": "Asia", "Korea": "Asia", "Vietnam": "Asia",
                        "Iran": "Asia", "Bolivia": "South America", "Venezuela": "South America",
                        "Tanzania": "Africa", "Borneo": "Asia", "Madagascar": "Africa", "Hawaii": "Oceania",
                        "New Guinea": "Oceania", "Tibet": "Asia", "Siberia": "Asia"}.items():
        names[alias] = cont
    pat = re.compile(r"\b(" + "|".join(sorted(map(re.escape, names), key=len, reverse=True)) + r")\b")
    return pat, names


COUNTRY_RX, COUNTRY_CONT = _country_pattern()


class NameIndex:
    """Species binomials and genera that belong to one catalogue group."""

    def __init__(self, species: dict[str, str] | None = None, genus: dict[str, str] | None = None):
        self.species = species or {}
        self.genus = genus or {}


def load_genus_groups() -> NameIndex:
    """Binomials and genera with one group (from src/taxonomy.py). Genera shared with another group or with
    taxa outside the groups (for example bacteria) are left out."""
    genus = {}
    with (ROOT / "data" / "derived" / "genus_groups.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["ambiguous"] == "False":
                genus[row["genus"]] = row["groups"]
    with gzip.open(ROOT / "data" / "derived" / "species_groups.csv.gz", "rt", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        next(reader)
        species = dict(reader)
    return NameIndex(species, genus)


# Inline elements join their text without a space, as a browser renders them; other elements separate words.
INLINE_TAG = re.compile(r"</?(?:a|abbr|b|bdi|bdo|cite|code|del|dfn|em|font|i|ins|kbd|mark|q|s|samp|small|span|strike|"
                        r"strong|sub|sup|tt|u|var|wbr)\b[^<>]*>", re.I)
ANY_TAG = re.compile(r"</?[a-z][a-z0-9]*\b[^<>]*>", re.I)
# Three or more words in capitals: a title, or a quoted title, written in capitals only.
CAPS_RUN = re.compile(r"\b[A-Z][A-Z'\u2019-]+(?:[\s\"'\u2018\u201c(]+[A-Z][A-Z'\u2019-]+){2,}\b")


def strip_markup(text: str) -> str:
    """Text decoded from character entities (also when escaped more than once), without markup and with whitespace
    collapsed."""
    t = str(text or "")
    for _ in range(12):
        u = html.unescape(t)
        if u == t:
            break
        t = u
    t = ANY_TAG.sub(" ", INLINE_TAG.sub("", t))
    return re.sub(r"\s+", " ", t).strip()


def clean(text: str, homonyms: bool = True) -> str:
    """Text for matching: without markup, in Unicode compatibility form (superscript digits as digits), and without
    homonyms. Words in capitals only are matched in lower case when the whole text, or a run of three or more words,
    is in capitals, so that case-sensitive homonyms (such as FISH, a laboratory method, or BATS, an ocean time series)
    are not removed from titles written in capitals."""
    text = unicodedata.normalize("NFKC", strip_markup(text))
    text = re.sub("[\u2010\u2011\u2012]", "-", text)   # Unicode hyphens as ASCII hyphens (Sentinel\u20102)
    # replacement characters and "?" left by lost encodings inside a word do not split it (Fern\ufffdndez)
    text = re.sub(r"(?<=\w)(?:\ufffd+|\?+)(?=\w)", "", text)
    if not re.search(r"[a-z]", text):
        text = text.lower()
    else:
        text = CAPS_RUN.sub(lambda m: m.group(0).lower(), text)
    if homonyms:
        for p in FALSE_POS:
            text = p.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def scientific_groups(text: str, names) -> list[str]:
    """Groups of the species binomials (accepted names or synonyms) and of the genera followed by sp. or spp. in a
    text, from the GBIF Backbone."""
    if names is None:
        return []
    text = BINOMIAL_FALSE_POS.sub(" ", strip_markup(text))
    species, genus = getattr(names, "species", {}), getattr(names, "genus", {})
    hits = []
    for m in BINOMIAL.finditer(text):
        if m.group(1).lower() in STOP or m.group(2) in STOP:
            continue
        hits.append(species.get(f"{m.group(1)} {m.group(2)}"))
    hits += [genus.get(m.group(1)) for m in GENUS_SP.finditer(text)]
    return [g for g in hits if g]


INSECT_GROUPS = {"bees", "butterflies_moths", "beetles", "other_insects", "pollinators"}


def strip_binomials(text: str, names) -> str:
    """Text in which the species binomials of the GBIF Backbone that belong to one group (names, when given) are
    replaced by a neutral word when their words would name an unrelated group, so that a scientific name such as
    Anemone nemorosa (a plant) or Rhizostoma octopus (a jellyfish) is not read as the common name of a sea anemone or
    an octopus."""
    text = strip_markup(text)
    species = getattr(names, "species", {}) if names is not None else {}
    if not species:
        return text

    def related(a: str, b: str) -> bool:
        return a == b or (a in INSECT_GROUPS and b in INSECT_GROUPS)

    def repl(m: re.Match) -> str:
        if m.group(1).lower() in STOP or m.group(2) in STOP:
            return m.group(0)
        own = species.get(f"{m.group(1)} {m.group(2)}")
        if not own:
            return m.group(0)
        named = [g for g in GROUP_LIST if g != "multi_taxon" and GROUP[g].search(m.group(0).lower())]
        if not named or all(related(g, own) for g in named):
            return m.group(0)
        return " binomial "

    return BINOMIAL.sub(repl, text)


OCCURRENCE_COPY = {k: rx(v) for k, v in CFG["datacite"]["occurrence_copy_titles"].items()}


def occurrence_copy(title: str) -> bool:
    """True when a title describes a copy of GBIF or OBIS occurrence records (a cleaned, filtered or regional extract)
    and names no product built from the records (maps, models, checklists, analyses, metrics) and no other source."""
    t = clean(title)
    return bool(OCCURRENCE_COPY["source"].search(t) and OCCURRENCE_COPY["records"].search(t)
                and not OCCURRENCE_COPY["keep"].search(t))


def exclusion_reason(title: str, names=None) -> str:
    """Reason to exclude a record from its title, or '' to keep it. A satellite counts as remote sensing unless the
    title names tracking or tags, and a drone unless the title names honeybees; astronomical objects and observations
    count unless the title names an organism group; coral geochemistry counts as a
    climate proxy unless the title names coral biology; mice count as a laboratory subject unless the title names a
    field context (and so do rats). Genomic words count as molecular unless the title names population genetics, DNA barcodes or eDNA
    and no genome, transcriptome, gene-expression or microbiome term; the crab genus Cancer, ultrasound of animal
    hearing and calls, and COVID-19 in field studies of lockdowns or of wild animals that name an organism group and
    no laboratory or human-subject term do not count as medical.
    Environmental layers are kept when the title names an organism group other than trees, vegetation, forests,
    plants or flora, a species of the GBIF Backbone (names, when given), or those plant words together with
    community, trait, growth, diversity or demographic terms."""
    t = clean(title)
    if EXCL["spam"].search(t):
        return "spam"
    if EXCL["molecular"].search(t) and (MOLECULAR_STRONG.search(t) or not MOLECULAR_POPULATION.search(t)):
        return "molecular"
    if EXCL["biomedical"].search(t):
        # words that are not medical in these titles: the crab genus Cancer, ultrasound of animal hearing and calls,
        # COVID-19 in field studies of named organisms, and mice in field contexts
        tb = CANCER_CRAB.sub(" ", t)
        if ULTRASOUND_ECOLOGY.search(tb):
            tb = ULTRASOUND.sub(" ", tb)
        if (COVID.search(tb) and COVID_ECOLOGY.search(tb) and not COVID_LAB.search(tb)
                and any(GROUP[g].search(tb) for g in GROUP_LIST)):
            tb = COVID.sub(" ", tb)
        if WILD_RODENT.search(tb):
            tb = MICE.sub(" ", tb)
        if EXCL["biomedical"].search(tb):
            return "biomedical"
    if EXCL["chemistry"].search(t):
        return "chemistry"
    if ((EXCL["astronomy"].search(t) or EXCL["astronomy"].search(strip_markup(title)))
            and not any(GROUP[g].search(t) for g in GROUP_LIST)):
        return "astronomy"
    if EXCL["software"].search(t):
        return "software"
    if EXCL["engineering"].search(t):
        # soil amendments (biochar, compost, fertilisers) in experiments with named organisms are not engineering
        soil_only = bool(ENGINEERING_SOIL.search(t)) and not EXCL["engineering"].search(ENGINEERING_SOIL.sub(" ", t))
        if not (soil_only and (any(GROUP[g].search(t) for g in GROUP_LIST) or scientific_groups(title, names))):
            return "engineering"
    if (EXCL["remote_sensing_platform"].search(t)
            or EXCL["satellite_products"].search(t)
            or (EXCL["satellite_imagery"].search(t) and not EXCL["telemetry_terms"].search(t))
            or (EXCL["drone_terms"].search(t) and not EXCL["honeybee_context"].search(t))):
        # imagery used to survey, count or detect named animals is data on organisms (images of organisms)
        animals = (any(GROUP[g].search(t) for g in ANIMAL_GROUPS)
                   or bool(set(scientific_groups(title, names)) & set(ANIMAL_GROUPS)))
        if not (WILDLIFE_IMAGERY.search(t) and animals):
            return "remote sensing"
    if EXCL["paleoclimate_proxies"].search(t) or (EXCL["coral_proxies"].search(t)
                                                  and not EXCL["coral_biology"].search(t)):
        return "paleoclimate proxy"
    if EXCL["collector_attribution"].search(t):
        return "collector attribution"
    if EXCL["environment_layers"].search(t):
        strong = [g for g in GROUP_LIST if GROUP[g].search(WEAK_PLANT_TERMS.sub(" ", t))]
        plant_data = bool(WEAK_PLANT_TERMS.search(t) and PLANT_DATA.search(t) and not INDEX_PRODUCTS.search(t))
        if not strong and not plant_data and not scientific_groups(title, names):
            return "environmental layer"
    return ""


def re3data_tags(r: dict) -> dict[str, str]:
    """Taxon groups, data types, realm, extent and regions of a re3data registry record, from its name, keywords
    and description."""
    text = " ".join([r["name"], r["description"], " ".join(r["keywords"])])
    groups, _ = taxon_groups(r["name"] + " " + " ".join(r["keywords"]), r["description"], {})
    extent, regs = regions(text)
    return {"groups": ";".join(groups) or "multi_taxon", "data_types": ";".join(data_types(text)),
            "realm": ";".join(realms(text)), "extent": extent, "regions": ";".join(regs)}


def web_resources_table():
    """The curated web resources (data/curated/web_resources_all.csv) with the reviewed corrections
    (data/curated/web_corrections.csv) applied. Tags of re3data resources are derived again from their saved registry
    records (data/curated/re3data_records.jsonl.gz) with the current rules, except fields corrected by hand."""
    import json
    import pandas as pd
    bm = CFG["benchmarks"]
    web = pd.read_csv(ROOT / bm["curated_web"], dtype=str, keep_default_na=False, encoding="utf-8")
    fixes = pd.read_csv(ROOT / bm["web_corrections"], dtype=str, keep_default_na=False)
    for _, f in fixes.iterrows():
        idx = web.index[web["entry_name"] == f["entry_name"]]
        if len(idx) != 1 or web.at[idx[0], f["field"]] != f["old"]:
            raise ValueError(f"web correction does not match the curated table: {f['entry_name']} / {f['field']}")
        web.at[idx[0], f["field"]] = f["new"]
    with gzip.open(ROOT / "data" / "curated" / "re3data_records.jsonl.gz", "rt", encoding="utf-8") as fh:
        registry = {r["name"]: r for r in map(json.loads, fh)}
    corrected = set(zip(fixes["entry_name"], fixes["field"]))
    for i in web.index[web["source"] == "re3data"]:
        rec = registry.get(web.at[i, "entry_name"])
        for field, value in (re3data_tags(rec).items() if rec else []):
            if (web.at[i, "entry_name"], field) not in corrected:
                web.at[i, field] = value
    web["source"] = web["source"].replace({"pilot": "web_search"})
    return web


def taxon_groups(title: str, subjects: str, names) -> tuple[list[str], str]:
    """Groups named in the title or subjects and the basis of the match (title, scientific name or subjects).
    Common names are not matched in species binomials whose words would name an unrelated group; binomials count
    through the GBIF Backbone.

    Scientific names count when a genus and epithet form a species name (accepted or synonym) of one group in the
    GBIF Backbone, or when a genus of one group is followed by "sp." or "spp."."""
    t, s = clean(strip_binomials(title, names)), clean(strip_binomials(subjects, names))
    found: dict[str, str] = {}
    for g in GROUP_LIST:
        if GROUP[g].search(t):
            found.setdefault(g, "title")
    for g in scientific_groups(f"{title} . {subjects}", names):
        found.setdefault(g, "scientific name")
    for g in GROUP_LIST:
        if GROUP[g].search(s):
            found.setdefault(g, "subjects")
    # a title whose only organism word is part of a homonym (a wildlife refuge, Shark River, species-specific) still
    # names organisms when it names biological data, such as biomass, phenology or population densities, and no
    # medical, laboratory or industrial term
    raw = clean(title, homonyms=False)
    if (not found and HOMONYM_RESCUE.search(raw) and BIOLOGICAL_DATA.search(t)
            and not HOMONYM_RESCUE_EXCLUDE.search(raw)):
        found["multi_taxon"] = "title"
    groups = [g for g in found if g != "multi_taxon"] or list(found)
    basis = min((found[g] for g in groups), key=BASIS_ORDER.get) if groups else ""
    # a title that names organisms only by generic terms (species, biodiversity, plankton) is a title match even when
    # the groups come from the subjects
    if basis == "subjects" and found.get("multi_taxon") == "title":
        basis = "title"
    return groups, basis


def data_types(text: str) -> list[str]:
    t = clean(text)
    return [k for k, p in DTYPE.items() if p.search(t)] or ["unclassified"]


def realms(text: str) -> list[str]:
    t = clean(text)
    return [k for k, p in REALM.items() if p.search(t)] or ["not stated"]


def regions(text: str, scope: str | None = None) -> tuple[str, list[str]]:
    """Extent class and continents or oceans named (countries are used only to infer continents).

    A global extent is read from `scope` (titles and subjects) when it is given, otherwise from `text`."""
    t = MISLEADING.sub(" ", clean(text))
    found = {c for c, p in CONT_WORDS.items() if p.search(t)}
    found |= {COUNTRY_CONT[m.group(1)] for m in COUNTRY_RX.finditer(t)}
    oceans = {m.group(1) for m in OCEANS.finditer(t)}
    if "Mediterranean" in oceans and not (REALM["marine"].search(t) or MARINE_LIFE.search(t)):
        oceans.discard("Mediterranean")  # Mediterranean climate, biome or region on land
    oceans = sorted(oceans)
    if GLOBAL.search(t if scope is None else MISLEADING.sub(" ", clean(scope))):
        extent = "global"
    elif len(found) > 1:
        extent = "multi-continent"
    elif found or oceans:
        extent = "regional"
    else:
        extent = "not stated"
    return extent, sorted(found) + oceans


# Statements that name no licence: missing values and access statements (open, restricted, closed or embargoed access).
NO_LICENCE = (r"(not ?specified|unspecified|unknown|none|n/?a|(open|restricted|closed|embargoed) access|"
              r"(info:eu-repo/semantics/(open|restricted|closed|embargoed)access\s*)+)")


def licence_class(rights) -> str:
    """Licence group of a list of rights statements (names, identifiers or URLs)."""
    s = " ".join(str(r) for r in (rights or []) if r).lower()
    if not s or re.fullmatch(r"[\d.;,\s]+", s) or re.fullmatch(NO_LICENCE, s.strip()):
        return "not stated"
    if any(k in s for k in ("cc0", "cc-zero", "cc zero", "creative commons zero", "publicdomain", "public domain")):
        return "CC0"
    if any(k in s for k in ("by-nc", "noncommercial", "non-commercial", "non commercial", "cc-nc")):
        return "CC BY-NC (any)"
    if any(k in s for k in ("cc-by", "cc by", "creativecommons.org/licenses/by", "attribution")):
        return "CC BY (any)"
    if "open government" in s or "ogl" in s:
        return "OGL"
    if re.search(r"licen[cs](e|ing) (not specified|unknown|not stated)|no licen[cs]e|^unknown\b", s):
        return "not stated"
    return "other"


MOJIBAKE = re.compile("[\u00c2\u00c3\u00e2][\u0080-\u00bf\u20ac\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\u017d\u2018\u2019\u201c\u201d\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\u017e\u0178]")


def fix_mojibake(s: str) -> str:
    """Repair UTF-8 text that was decoded as Windows-1252 or Latin-1 (e.g. 'fishersÂ´' -> 'fishers´'). The text is
    changed only when the round trip succeeds and removes such character pairs."""
    if not s or not MOJIBAKE.search(s):
        return s
    for enc in ("cp1252", "latin-1"):
        try:
            fixed = s.encode(enc).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        if len(MOJIBAKE.findall(fixed)) < len(MOJIBAKE.findall(s)):
            return fixed
    words = s.split(" ")
    if len(words) > 1:
        return " ".join(fix_mojibake(w) for w in words)
    return s
