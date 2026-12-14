"""Static configuration: endpoints, journal registry, search vocabularies,
scoring weights, gazetteers and report settings.

Everything a user is likely to tune lives here. Two vocabularies exist on
purpose:

* ``TOPIC_LEXICON`` -- regex fragments used to *score* every record locally
  (broad, high recall).
* ``SEARCH_TERMS`` -- Lucene-friendly terms sent to repository search APIs
  (narrower, high precision; a repository cannot be harvested whole, so the
  query itself must discriminate).
"""

from __future__ import annotations

# --------------------------------------------------------------------------- #
# API endpoints and per-host courtesy intervals (seconds)
# --------------------------------------------------------------------------- #
OPENALEX_BASE = "https://api.openalex.org"
CROSSREF_BASE = "https://api.crossref.org"
EUROPEPMC_BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
DATACITE_BASE = "https://api.datacite.org"
DRYAD_BASE = "https://datadryad.org/api/v2"
ZENODO_BASE = "https://zenodo.org/api"
GBIF_BASE = "https://api.gbif.org/v1"
HUGGINGFACE_BASE = "https://huggingface.co"

MIN_INTERVAL = {
    "api.openalex.org": 0.12,
    "api.crossref.org": 0.20,
    "www.ebi.ac.uk": 0.25,
    "api.datacite.org": 0.30,
    "datadryad.org": 1.50,       # Dryad rate-limits aggressively (429)
    "zenodo.org": 1.30,        # unauthenticated Zenodo: 60 requests/minute, 25 results/page
    "api.gbif.org": 0.20,
    "huggingface.co": 0.35,
}
DEFAULT_MIN_INTERVAL = 0.30

# --------------------------------------------------------------------------- #
# Journal registry.
#
# ISSNs are resolved against OpenAlex at runtime and the resolved name is
# printed, so a wrong entry fails loudly. ``verified`` = confirmed against an
# authoritative listing; ``unverified`` = from memory -- run
# ``python -m scidata_miner journals --verify`` before trusting them.
# --------------------------------------------------------------------------- #
DATA_JOURNALS: dict[str, dict] = {
    "scientific-data":           {"issn": "2052-4463", "start": 2014, "verified": True,
                                  "note": "Nature; Data Descriptors, all fields"},
    "essd":                      {"issn": "1866-3516", "start": 2009, "verified": True,
                                  "note": "Earth System Science Data; climate/EO grids"},
    "data-in-brief":             {"issn": "2352-3409", "start": 2014, "verified": True,
                                  "note": "Elsevier; very large, all fields"},
    "gigascience":               {"issn": "2047-217X", "start": 2012, "verified": True,
                                  "note": "Data Notes; genomics-heavy"},
    "biodiversity-data-journal": {"issn": "1314-2828", "start": 2013, "verified": True,
                                  "note": "Pensoft; occurrence and taxonomic datasets"},
    "data-mdpi":                 {"issn": "2306-5729", "start": 2016, "verified": True,
                                  "note": "MDPI Data; data descriptors"},
    "geoscience-data-journal":   {"issn": "2049-6060", "start": 2012, "verified": True,
                                  "note": "RMetS/Wiley; climate and geoscience"},
    "gigabyte":                  {"issn": "2709-4715", "start": 2020, "verified": False,
                                  "note": "GigaScience Press; short data releases"},
    "big-earth-data":            {"issn": "2096-4471", "start": 2017, "verified": False,
                                  "note": "Taylor & Francis; EO and geospatial"},
    "data-science-journal":      {"issn": "1683-1470", "start": 2002, "verified": False,
                                  "note": "CODATA"},
    "check-list":                {"issn": "1809-127X", "start": 2005, "verified": False,
                                  "note": "Journal of Biodiversity Data; species lists"},
    "bmc-research-notes":        {"issn": "1756-0500", "start": 2008, "verified": False,
                                  "note": "Data Notes; large, biomedical-heavy"},
    "environmental-data-science": {"issn": "2634-4602", "start": 2022, "verified": False,
                                  "note": "Cambridge"},
}

# --------------------------------------------------------------------------- #
# Record types that are never datasets (dropped before scoring)
# --------------------------------------------------------------------------- #
EXCLUDED_TYPES = frozenset({
    "erratum", "correction", "retraction", "editorial", "paratext",
    "letter", "comment", "news", "book-chapter",
})

# --------------------------------------------------------------------------- #
# Topic lexicon for local scoring (regex fragments; compiled with \b and re.I)
# --------------------------------------------------------------------------- #
TOPIC_LEXICON: dict[str, list[str]] = {
    "pollination": [
        r"pollinat\w*", r"honey ?bees?", r"apis mellifera", r"bumble ?bees?",
        r"bombus", r"stingless bees?", r"solitary bees?", r"wild bees?",
        r"hover ?fl(?:y|ies)", r"syrphid\w*", r"flower[- ]visit\w*",
        r"floral resources?", r"nectar", r"pollen (?:load|transport|deposition|transfer|flow|diet|collect\w*|forag\w*)",
        r"apiar\w*",
        r"beekeep\w*", r"apicultur\w*", r"hives?", r"colony collapse",
        r"pollen limitation", r"crop pollination", r"plant[- ]pollinator",
        r"anthophil\w*", r"osmia", r"megachil\w*", r"andrena",
    ],
    "insect_ecology": [
        r"insects?", r"arthropods?", r"entomolog\w*", r"moths?", r"butterfl(?:y|ies)",
        r"lepidoptera\w*", r"coleoptera\w*", r"hymenoptera\w*", r"diptera\w*",
        r"orthoptera\w*", r"hemiptera\w*", r"odonata", r"beetles?",
        r"malaise traps?", r"pan traps?", r"light traps?", r"pitfall traps?",
        r"insect biomass", r"insect decline", r"pest\w*", r"aphids?",
        r"invertebrates?", r"natural enem(?:y|ies)", r"biological control",
    ],
    "biodiversity": [
        r"biodiversity", r"species richness", r"occurrence records?",
        r"species inventor\w*", r"taxonom\w*", r"gbif", r"checklists?",
        r"red list", r"iucn", r"community composition", r"functional traits?",
        r"abundance data", r"species list", r"macroecolog\w*",
        r"conservation", r"endemi\w*", r"phylogen\w*", r"species occurrence",
        r"biological records?", r"citizen science",
    ],
    "agroecology": [
        r"agro-?ecolog\w*", r"agroforestr\w*", r"croplands?", r"crop yields?",
        r"agricultur\w*", r"farmlands?", r"farming systems?", r"cover crops?",
        r"irrigation", r"pesticides?", r"fertili[sz]\w*", r"livestock",
        r"field margins?", r"hedgerows?", r"crop rotation", r"tillage",
        r"orchards?", r"paddy", r"food security", r"yield gap", r"crop types?",
        r"neonicotinoid\w*",
    ],
    "remote_sensing": [
        r"remote sensing", r"satellite\w*", r"sentinel-?[12345]", r"landsat",
        r"modis", r"viirs", r"planetscope", r"harmonized landsat",
        r"uavs?", r"drones?", r"unmanned aerial", r"hyperspectral",
        r"multispectral", r"lidar", r"synthetic aperture radar",
        r"ndvi", r"reflectance", r"land ?cover", r"land ?use",
        r"earth observation", r"google earth engine", r"time[- ]series imagery",
    ],
    "gis": [
        r"gis\b", r"geospatial", r"geographic information", r"rasters?",
        r"shapefiles?", r"geodatabases?", r"spatial resolution", r"gridded",
        r"geo-?referenced", r"cartograph\w*", r"spatially explicit",
        r"digital elevation model", r"\bdem\b", r"map(?:ping|s)?\b",
        r"\d+ ?(?:m|km) resolution",
    ],
    "climate": [
        r"climate change", r"climatic", r"global warming", r"temperature",
        r"precipitation", r"droughts?", r"heat ?waves?", r"cmip[56]",
        r"era5", r"worldclim", r"chelsa", r"bioclimatic", r"climate projections?",
        r"extreme weather", r"phenolog\w*", r"growing degree days?",
        r"evapotranspiration", r"climate scenarios?",
    ],
    "sdm": [
        r"species distribution model\w*", r"\bsdms?\b", r"maxent",
        r"ecological niche model\w*", r"\benms?\b", r"habitat suitability",
        r"range shifts?", r"bioclim", r"presence-only", r"pseudo-?absence",
        r"niche model\w*", r"potential distribution",
    ],
    "ecology_general": [
        r"ecosystems?", r"habitats?", r"vegetation", r"forests?", r"grasslands?",
        r"wetlands?", r"soils?", r"food webs?", r"ecological networks?",
        r"biomass", r"carbon stocks?", r"ecosystem services?", r"land degradation",
        r"restoration ecology", r"landscape ecolog\w*", r"fragmentation",
    ],
}

TOPIC_LABELS: dict[str, str] = {
    "pollination": "Pollination and pollinators",
    "insect_ecology": "Insect and arthropod ecology",
    "biodiversity": "Biodiversity and species occurrence",
    "agroecology": "Agroecology and agricultural landscapes",
    "sdm": "Species distribution modelling",
    "remote_sensing": "Remote sensing and Earth observation",
    "climate": "Climate and climate change",
    "gis": "GIS and geospatial products",
    "ecology_general": "General ecology and ecosystems",
}

TOPIC_WEIGHTS: dict[str, float] = {
    "pollination": 1.60, "insect_ecology": 1.35, "sdm": 1.30, "biodiversity": 1.20,
    "agroecology": 1.15, "remote_sensing": 1.00, "climate": 0.95, "gis": 0.80,
    "ecology_general": 0.70,
}
CORE_TOPICS = frozenset({"pollination", "insect_ecology", "biodiversity",
                         "agroecology", "sdm"})
TARGET_OPENALEX_FIELDS = frozenset({
    "Agricultural and Biological Sciences", "Environmental Science",
    "Earth and Planetary Sciences",
})

# --------------------------------------------------------------------------- #
# Search terms sent to repository APIs (Lucene-ish: phrases in quotes, * wildcard).
# Narrower than the lexicon on purpose -- "temperature" alone would return
# half of Zenodo.
# --------------------------------------------------------------------------- #
SEARCH_TERMS: dict[str, list[str]] = {
    "pollination": [
        'pollinat*', '"wild bee"', '"wild bees"', 'bumblebee*', 'bombus',
        '"apis mellifera"', 'honeybee*', '"honey bee"', 'hoverfl*', 'syrphid*',
        '"plant-pollinator"', '"flower visitor"', '"pollen limitation"',
        '"floral resource"', 'beekeep*',
    ],
    "insect_ecology": [
        '"insect biomass"', '"insect decline"', '"insect abundance"',
        '"insect monitoring"', '"malaise trap"', '"pitfall trap"',
        '"light trap"', '"arthropod community"', '"arthropod abundance"',
        'lepidoptera', 'butterfly monitoring', '"moth trap"', 'carabid*',
    ],
    "biodiversity": [
        '"species occurrence"', '"occurrence records"', '"biodiversity data"',
        '"species richness"', '"functional traits"', '"trait database"',
        '"species checklist"', '"biodiversity monitoring"', '"community composition"',
        '"citizen science" biodiversity',
    ],
    "agroecology": [
        'agroecolog*', '"crop type map"', '"cropland map"', '"agricultural landscape"',
        '"field boundaries"', 'agroforestry', '"pesticide use"', '"crop yield" dataset',
        '"farmland biodiversity"', '"cover crop"',
    ],
    "sdm": [
        '"species distribution model"', '"species distribution models"',
        '"habitat suitability"', '"ecological niche model"', 'maxent',
        '"range shift"', '"bioclimatic variables"',
    ],
    "remote_sensing": [
        '"land cover" dataset', '"crop type" sentinel', '"vegetation index" time series',
        '"landsat" ecology', '"sentinel-2" vegetation', '"drone imagery" vegetation',
        'lidar forest structure', '"phenology" satellite',
    ],
    "climate": [
        '"bioclimatic" dataset', '"climate data" ecology', '"downscaled climate"',
        '"microclimate" dataset', '"climate change" biodiversity dataset',
        '"phenology" climate dataset',
    ],
    "gis": [
        '"gridded" biodiversity', '"geospatial" biodiversity', '"habitat map"',
        '"land use map" ecology', '"spatial dataset" ecology',
    ],
    "ecology_general": [
        '"ecosystem services" dataset', '"vegetation survey"', '"forest inventory" dataset',
        '"grassland" biodiversity dataset', '"ecological network" dataset',
        '"food web" dataset', '"long-term ecological"',
    ],
}

# Repository / data-availability signals used by the any-journal channel:
# a paper is only interesting if it says where its data is.
DATA_SIGNAL_TERMS = [
    'dryad', 'zenodo', 'figshare', 'pangaea', 'gbif', 'dataverse', 'github',
    '"open science framework"', '"data availability"', '"supplementary data"',
    '"data are available"', '"data is available"', '"deposited in"',
]

# --------------------------------------------------------------------------- #
# Spatial-scope gazetteer
# --------------------------------------------------------------------------- #
SCOPE_PATTERNS: dict[str, list[str]] = {
    "global": [
        r"global\w*", r"world-?wide", r"the world", r"planetary",
        r"all continents", r"pan-?tropical", r"circumpolar",
        r"\d{2,3}\+? countries", r"across countries", r"international",
    ],
    "continental": [
        r"pan-?european", r"eu-?wide", r"europe(?:an)?\b", r"africa(?:n)?\b",
        r"asia(?:n)?\b", r"north america\w*", r"south america\w*",
        r"latin america\w*", r"oceania", r"australasia", r"amazon basin",
        r"mediterranean basin", r"sub-?saharan", r"arctic", r"antarctic",
        r"conterminous united states", r"contiguous us", r"neotropic\w*",
        r"palearctic", r"nearctic",
    ],
    "national": [
        r"nationwide", r"national[- ]scale", r"country-?wide",
        r"china", r"india", r"brazil", r"united states", r"\busa\b", r"canada",
        r"mexico", r"germany", r"france", r"spain", r"italy", r"poland",
        r"united kingdom", r"\buk\b", r"netherlands", r"sweden", r"finland",
        r"norway", r"denmark", r"switzerland", r"austria", r"portugal",
        r"greece", r"turkey", r"iran", r"iraq", r"japan", r"south korea",
        r"republic of korea", r"korea", r"indonesia", r"vietnam", r"thailand",
        r"philippines", r"pakistan", r"bangladesh", r"nigeria", r"kenya",
        r"ethiopia", r"south africa", r"tanzania", r"ghana", r"morocco",
        r"egypt", r"argentina", r"chile", r"colombia", r"peru", r"australia",
        r"new zealand", r"russia", r"ukraine", r"czech", r"romania", r"belgium",
        r"ireland", r"hungary", r"malaysia", r"costa rica", r"ecuador",
    ],
    "local": [
        r"field experiments?", r"study sites?", r"experimental plots?",
        r"watersheds?", r"catchments?", r"a single (?:site|field|farm)",
        r"long-?term (?:research )?site", r"\bcity of\b", r"campus",
    ],
}
# Let plain country names also match their adjectival forms (Brazil -> Brazilian).
import re as _re
SCOPE_PATTERNS["national"] = [p + r"\w*" if _re.fullmatch(r"[a-z ]{4,}", p) else p
                              for p in SCOPE_PATTERNS["national"]]
SCOPE_PRIORITY = ("global", "continental", "national", "local")
SCOPE_WEIGHT = {"global": 1.0, "continental": 0.75, "national": 0.5,
                "local": 0.2, "unknown": 0.35}

# --------------------------------------------------------------------------- #
# Dataset-location extraction
# --------------------------------------------------------------------------- #
REPO_DOI_PREFIXES: dict[str, str] = {
    "10.5281": "Zenodo", "10.5061": "Dryad", "10.6084": "figshare",
    "10.1594": "PANGAEA", "10.7910": "Harvard Dataverse", "10.17632": "Mendeley Data",
    "10.17605": "OSF", "10.15468": "GBIF", "10.24381": "Copernicus CDS",
    "10.5067": "NASA DAAC", "10.3334": "ORNL DAAC", "10.25919": "CSIRO DAP",
    "10.4121": "4TU.ResearchData", "10.5066": "USGS ScienceBase",
    "10.6073": "EDI (LTER)", "10.25378": "Australian repositories",
    "10.48364": "figshare (institutional)", "10.5445": "KITopen",
    "10.34894": "DataverseNL",
}
REPO_URL_PATTERNS: dict[str, str] = {
    "Zenodo": r"zenodo\.org/(?:record|records|doi)/[^\s\"'<>)]+",
    "Dryad": r"datadryad\.org/[^\s\"'<>)]+",
    "figshare": r"figshare\.com/[^\s\"'<>)]+",
    "PANGAEA": r"(?:doi\.)?pangaea\.de/[^\s\"'<>)]+",
    "GBIF": r"gbif\.org/[^\s\"'<>)]+",
    "Dataverse": r"dataverse\.[^\s\"'<>)]+",
    "OSF": r"osf\.io/[^\s\"'<>)]+",
    "Mendeley Data": r"data\.mendeley\.com/[^\s\"'<>)]+",
    "GitHub": r"github\.com/[^\s\"'<>)]+",
    "Google Earth Engine": r"(?:code\.earthengine\.google\.com|developers\.google\.com/earth-engine)[^\s\"'<>)]*",
    "Kaggle": r"kaggle\.com/[^\s\"'<>)]+",
    "Hugging Face": r"huggingface\.co/[^\s\"'<>)]+",
}
SEQUENCE_REPOS = frozenset({"NCBI SRA", "NCBI BioProject", "GEO", "ArrayExpress"})
DATA_SECTION_TITLES = (
    "data records", "data availability", "data and code availability",
    "code availability", "availability of data", "usage notes", "data accessibility",
)

# --------------------------------------------------------------------------- #
# Usefulness score weights (documented in the report's methods section)
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# HARD EXCLUSIONS. Records matching these are removed from the catalogue and
# written to out/excluded.csv with the reason, so the count can be reported.
# "title": a single hit in the title excludes. "text": hits anywhere count
# toward a dominance test (see exclusion.py). Set EXCLUDE_CATEGORIES to ()
# to keep everything.
# --------------------------------------------------------------------------- #
EXCLUSION_LEXICON: dict[str, dict[str, list[str]]] = {
    "genomics_molecular": {
        "title": [
            r"genome assembl\w*", r"chromosome-?level", r"chromosome-?scale", r"de novo assembl\w*",
            r"reference genomes?", r"whole[- ]genomes?", r"genome sequenc\w*", r"genomes?\b",
            r"transcriptom\w*", r"metagenom\w*", r"mitogenomes?", r"mitochondrial genomes?",
            r"rna-?seq", r"proteom\w*", r"methylom\w*", r"metabolom\w*", r"single-?cell",
            r"dna barcod\w*", r"metabarcod\w*", r"edna", r"environmental dna", r"amplicon",
            r"16s rrna", r"18s rrna", r"\bits\b sequenc\w*", r"microbiom\w*", r"phylogenom\w*",
            r"population genomic\w*", r"genotyp\w*", r"snp (?:array|panel|data)", r"gene expression",
            r"genetic (?:diversity|structure|variation|map)", r"crispr", r"chip-?seq", r"atac-?seq",
            r"long-?read sequenc\w*", r"nanopore", r"pacbio", r"illumina",
        ],
        "text": [
            r"genome\w*", r"transcriptom\w*", r"rna-?seq", r"sequencing", r"sequenced", r"reads",
            r"assembl(?:y|ies)", r"annotation of genes", r"genes?\b", r"loci", r"alleles?", r"snps?\b",
            r"microsatellites?", r"barcod\w*", r"metabarcod\w*", r"amplicon", r"pcr\b", r"qpcr",
            r"primers?\b", r"phylogenom\w*", r"proteom\w*", r"metabolom\w*", r"methylation",
            r"expression profil\w*", r"microbiom\w*", r"bioproject", r"\bsra\b", r"genbank",
        ],
    },
    "biomedical_clinical": {
        "title": [
            r"patients?", r"clinical", r"hospital\w*", r"\bmri\b", r"\beeg\b", r"\becg\b", r"\bfmri\b",
            r"cancer", r"tumou?rs?", r"carcinoma", r"cohort study", r"electronic health record\w*",
            r"covid-?19", r"sars-cov-2", r"human (?:brain|heart|blood|subjects?|participants?)",
            r"radiograph\w*", r"ct scans?", r"ultrasound", r"histopatholog\w*", r"psychiatr\w*",
        ],
        "text": [r"patients?", r"clinical", r"hospital\w*", r"diagnos(?:is|ed) with", r"human participants",
                 r"cohort study", r"treatment group", r"placebo", r"physician", r"tumou?r", r"\bmri\b",
                 r"\beeg\b", r"\becg\b"],
    },
    "chemistry_molecular": {
        "title": [
            r"small molecules?", r"molecular (?:dynamics|docking|structure|simulation|descriptor\w*)",
            r"\bsmiles\b", r"drug\w*", r"pharmac\w*", r"protein structures?", r"crystal structures?",
            r"compound librar\w*", r"chemical (?:structure|space|compound)s?", r"ligand\w*",
            r"cheminformatic\w*", r"quantum chemi\w*", r"\bdft\b", r"binding affinit\w*",
        ],
        "text": [r"small molecules?", r"organic (?:molecules?|compounds?)", r"chemical compounds?",
                 r"molecular (?:docking|dynamics|structures?|descriptors?)", r"ligands?", r"docking",
                 r"\bsmiles\b", r"inchi", r"pharmacolog\w*", r"crystallograph\w*", r"drug-?like"],
    },
}
EXCLUDE_CATEGORIES = ("genomics_molecular", "biomedical_clinical", "chemistry_molecular")
EXCLUSION_TEXT_MIN_HITS = 3     # text-only exclusion needs >= this many hits ...
EXCLUSION_DOMINANCE = 1.0       # ... and hits >= DOMINANCE x (core-topic hits)

USEFULNESS_WEIGHTS = {
    "relevance": 0.40, "scope": 0.25, "impact": 0.15, "has_link": 0.10,
    "recency": 0.10,
}
IMPACT_SATURATION = 200   # citations/downloads at which impact = 1.0
RECENCY_RANGE = (2016, 2026)

# --------------------------------------------------------------------------- #
# Deep-learning-ready datasets: modality + (annotation or ML framing).
# --------------------------------------------------------------------------- #
DL_LEXICON: dict[str, list[str]] = {
    "modality_image": [
        r"images?\b", r"photographs?", r"photos?\b", r"camera[- ]traps?", r"image dataset",
        r"pictures?", r"micrographs?", r"scans?\b", r"orthomosaics?", r"tiles?\b", r"chips?\b",
        r"uav imagery", r"drone imagery", r"aerial imagery", r"satellite imagery", r"frames?\b",
    ],
    "modality_video": [r"videos?\b", r"footage", r"video clips?", r"recordings? of .{0,30}behavio",
                       r"time-?lapse", r"tracking data"],
    "modality_audio": [r"audio", r"acoustic\w*", r"bioacoustic\w*", r"sound recordings?", r"soundscapes?",
                       r"spectrograms?", r"vocali[sz]ations?", r"calls?\b recordings?", r"passive acoustic"],
    "modality_pointcloud": [r"point clouds?", r"lidar", r"laser scanning", r"\btls\b", r"\bals\b", r"\buls\b"],
    "modality_spectral": [r"hyperspectral", r"multispectral", r"spectral (?:signatures?|librar\w*)",
                          r"reflectance spectra", r"sentinel-?2 (?:time series|patches|chips)"],
    "annotation": [
        r"annotat\w*", r"label(?:l)?ed", r"labels?\b", r"bounding[- ]box\w*", r"segmentation masks?",
        r"(?:semantic|instance|panoptic) segmentation", r"object detection", r"ground[- ]truth",
        r"keypoints?", r"polygons?\b", r"\bcoco\b", r"\byolo\w*", r"pascal voc", r"class labels?",
        r"train(?:ing)?[/ ,]+(?:validation|val)[/ ,]+test", r"test split", r"benchmark",
        r"expert-?verified", r"crowd-?sourced labels?",
    ],
    "ml_framing": [
        r"deep learning", r"machine learning", r"neural networks?", r"convolutional", r"\bcnn\w*",
        r"transformers?\b", r"computer vision", r"classif(?:ier|ication) model", r"baseline models?",
        r"\bmap\b", r"f1[- ]score", r"detection model", r"foundation model", r"self-?supervised",
        r"few-?shot", r"pre-?trained", r"fine-?tun\w*", r"vision transformer", r"\bvit\b",
    ],
}
DL_ANNOTATION_LABELS = {
    r"annotat\w*": "annotated", r"label(?:l)?ed": "labelled", r"labels?\b": "labels",
    r"bounding[- ]box\w*": "bounding boxes", r"segmentation masks?": "segmentation masks",
    r"(?:semantic|instance|panoptic) segmentation": "segmentation", r"object detection": "object detection",
    r"ground[- ]truth": "ground truth", r"keypoints?": "keypoints", r"polygons?\b": "polygons",
    r"\bcoco\b": "COCO format", r"\byolo\w*": "YOLO", r"pascal voc": "Pascal VOC", r"class labels?": "class labels",
    r"train(?:ing)?[/ ,]+(?:validation|val)[/ ,]+test": "train/val/test split", r"test split": "test split",
    r"benchmark": "benchmark", r"expert-?verified": "expert-verified", r"crowd-?sourced labels?": "crowd-sourced labels",
}
DL_MODALITY_LABELS = {"modality_image": "image", "modality_video": "video", "modality_audio": "audio",
                      "modality_pointcloud": "point cloud/LiDAR", "modality_spectral": "spectral"}

# Hugging Face's search matches the *repository name* (substring), not the
# description, so multi-word phrases return nothing. Single tokens only.
HF_SEARCH_TERMS: dict[str, list[str]] = {
    "pollination": ["bee", "bees", "pollinator", "pollination", "honeybee", "bumblebee", "beehive"],
    "insect_ecology": ["insect", "insects", "moth", "butterfly", "beetle", "pest", "pests", "arthropod",
                       "mosquito", "ant-", "lepidoptera", "entomology"],
    "biodiversity": ["wildlife", "camera-trap", "cameratrap", "camera_trap", "species", "bird", "birds",
                     "bioacoustic", "bioacoustics", "animal", "animals", "inaturalist", "biodiversity",
                     "fauna", "flora", "mammal", "fish", "reptile", "amphibian"],
    "agroecology": ["crop", "crops", "weed", "weeds", "agriculture", "agricultural", "agri", "farm",
                    "plant-disease", "plantdisease", "plant_disease", "leaf", "fruit", "orchard", "field-boundary",
                    "cropland", "rice", "wheat", "maize", "soybean"],
    "sdm": ["species-distribution", "geolifeclef", "habitat", "occurrence"],
    "remote_sensing": ["satellite", "sentinel", "sentinel-2", "landsat", "eurosat", "landcover", "land-cover",
                       "land_cover", "aerial", "uav", "drone", "hyperspectral", "lidar", "remote-sensing",
                       "remote_sensing", "earth-observation", "bigearthnet", "sar"],
    "climate": ["phenology", "phenocam", "weather", "cloud", "climate", "flood", "wildfire", "drought"],
    "gis": ["building", "buildings", "road", "roads", "geospatial", "openstreetmap", "osm", "map"],
    "ecology_general": ["forest", "tree", "trees", "vegetation", "plant", "plants", "coral", "grassland",
                        "wetland", "soil", "canopy", "deforestation", "mangrove"],
}

# Sent to repositories for the DL track (per topic).
DL_SEARCH_TERMS: dict[str, list[str]] = {
    "pollination": ['"bee detection"', '"pollinator" images', '"bee" video dataset', '"honey bee" images',
                    '"bumblebee" video', '"flower visitor" images', '"bee" annotated dataset',
                    '"pollinator" camera', '"bee" tracking dataset', '"beehive" images'],
    "insect_ecology": ['"insect" image dataset', '"insect detection"', '"camera trap" insect',
                       '"moth" images dataset', '"insect" annotated images', '"insect" sounds dataset',
                       '"insect" bioacoustic', '"insect classification" images', '"pest" image dataset',
                       '"butterfly" images dataset', '"beetle" images dataset', '"insect" video'],
    "biodiversity": ['"camera trap" dataset', '"species classification" images', '"wildlife" images annotated',
                     '"bioacoustics" dataset', '"bird sound" dataset', '"animal detection" dataset',
                     '"biodiversity" image benchmark', '"species identification" images',
                     '"iNaturalist" images', '"wildlife" video dataset'],
    "agroecology": ['"crop" images dataset', '"weed detection" dataset', '"plant disease" images',
                    '"field boundary" segmentation', '"crop type" labels', '"crop" classification benchmark',
                    '"agricultural" images annotated', '"fruit detection" dataset', '"orchard" images'],
    "sdm": ['"species distribution" deep learning', 'GeoLifeCLEF', '"habitat" images dataset',
            '"species occurrence" images'],
    "remote_sensing": ['"semantic segmentation" satellite dataset', '"land cover" benchmark dataset',
                       '"drone" segmentation dataset', '"UAV" images annotated', '"hyperspectral" benchmark',
                       '"sentinel-2" dataset deep learning', '"aerial imagery" annotated',
                       '"remote sensing" benchmark', '"tree" detection aerial', '"tree crown" dataset'],
    "climate": ['"phenocam" dataset', '"phenology" images dataset', '"cloud" images dataset',
                '"weather" images dataset', '"snow cover" images'],
    "gis": ['"building footprint" segmentation', '"road" segmentation dataset', '"land use" images annotated'],
    "ecology_general": ['"vegetation" images dataset', '"tree" segmentation lidar', '"forest" point cloud dataset',
                        '"plant" images dataset', '"leaf" images dataset', '"tree species" images',
                        '"vegetation" segmentation drone', '"coral" images dataset'],
}

SEMANTIC_QUERIES: list[str] = [
    "A global dataset of pollinator occurrences, bee abundance and plant-pollinator interactions.",
    "A large-scale dataset of insect monitoring, arthropod biomass or species occurrence records.",
    "A gridded remote sensing product of land cover, crop type or vegetation phenology.",
    "A geospatial dataset of agricultural land use, crop distribution or agroecosystem structure.",
    "A climate dataset of temperature, precipitation or bioclimatic variables for ecological modelling.",
    "A biodiversity dataset of species distributions, functional traits or community composition.",
]

# --------------------------------------------------------------------------- #
# Export schema and report settings
# --------------------------------------------------------------------------- #
EXPORT_COLUMNS = [
    "key", "kind", "source", "title", "data_kind", "data_summary", "journal", "publication_year", "type",
    "usefulness", "relevance", "dl_ready", "dl_modality", "dl_annotation", "dl_score", "n_core_topics", "matched_topics", "spatial_scope",
    "repository", "dataset_doi", "dataset_url", "article_doi", "dataset_links",
    "dataset_repositories", "n_dataset_links", "impact", "license", "record_count",
    "openalex_fields", "keywords", "excluded_reason", "pmcid", "oa_url", "openalex_id", "doi", "abstract",
]
REPORT_TOP_N = 25          # rows per table in the main Word summary
TOPIC_REPORT_TOP_N = 100   # rows per table in the per-topic Word files
REPORT_TITLE_CHARS = 95    # title truncation in tables
