"""Extract *where the data actually lives* from abstracts and full text.

A relevance-ranked bibliography is only half the job. What you need in order to
reuse a dataset is its repository DOI or accession, which the abstract usually
omits and the *Data Records* section always contains.
"""

from __future__ import annotations

import re

from .config import REPO_DOI_PREFIXES, REPO_URL_PATTERNS

# Deliberately conservative: DOIs terminate on whitespace or closing punctuation.
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"'<>)\]]+)", re.IGNORECASE)
URL_RES = {name: re.compile(pat, re.IGNORECASE) for name, pat in REPO_URL_PATTERNS.items()}

ACCESSION_RES = {
    "NCBI BioProject": re.compile(r"\bPRJ[EDN][A-Z]\d+\b"),
    "NCBI SRA": re.compile(r"\bSR[APRSX]\d{6,}\b"),
    "GEO": re.compile(r"\bGSE\d{3,}\b"),
    "ArrayExpress": re.compile(r"\bE-[A-Z]{4}-\d+\b"),
}

_TRAILING = ".,;:)]}'\""


def _clean_doi(doi: str) -> str:
    while doi and doi[-1] in _TRAILING:
        doi = doi[:-1]
    return doi.lower()


def extract_dataset_links(text: str, exclude_dois: set[str] | None = None
                          ) -> tuple[list[str], list[str]]:
    """Return ``(links, repositories)`` found in ``text``.

    ``exclude_dois`` should contain the article's own DOI so the paper does not
    report itself as its own dataset.
    """
    if not text:
        return [], []
    exclude = {d.lower() for d in (exclude_dois or set())}

    links: list[str] = []
    repos: list[str] = []

    for match in DOI_RE.findall(text):
        doi = _clean_doi(match)
        if not doi or doi in exclude:
            continue
        prefix = doi.split("/", 1)[0]
        repo = REPO_DOI_PREFIXES.get(prefix)
        if repo:
            links.append(f"https://doi.org/{doi}")
            repos.append(repo)

    for name, rx in URL_RES.items():
        for match in rx.findall(text):
            url = match if match.startswith("http") else f"https://{match}"
            url = url.rstrip(_TRAILING)
            links.append(url)
            repos.append(name)

    for name, rx in ACCESSION_RES.items():
        for match in rx.findall(text):
            links.append(match if isinstance(match, str) else str(match))
            repos.append(name)

    # Preserve order, drop duplicates.
    links = list(dict.fromkeys(links))
    repos = list(dict.fromkeys(repos))
    return links, repos
