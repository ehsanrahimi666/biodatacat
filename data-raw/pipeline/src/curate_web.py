"""Compile web resources (databases, monitoring programmes, portals) that hold biodiversity data.

What it does
    1. Queries the re3data registry of research data repositories with the search words in
       config/catalogue.yaml, reads each repository record, and keeps resources about living organisms
       (multidisciplinary repositories, molecular, clinical and Earth-science resources excluded).
    2. Checks the links of the curated candidate list (data/curated/web_candidates.csv) with an HTTP
       request and keeps those that respond.
    3. Adds the resources found by web searches for bees, butterflies and the monarch butterfly
       (data/curated/web_resources.csv).
    Each entry records how its link was verified (registry record, HTTP response or search result).
Inputs
    config/catalogue.yaml; data/curated/web_candidates.csv; data/curated/web_resources.csv
Outputs
    data/curated/re3data_records.jsonl.gz   raw registry records used
    data/curated/web_resources_all.csv      tier B resources for the catalogue
    logs/web_curation_log.csv               candidates whose links failed the check
Run
    python src/curate_web.py
"""
from __future__ import annotations

import datetime as dt
import gzip
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

WC = C.CFG["web_curation"]
TODAY = dt.date.today().isoformat()
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; biodiversity-dataset-catalogue/0.2)"}
TAG = lambda t: re.compile(rf"<r3d:{t}[^>]*>(.*?)</r3d:{t}>", re.S)  # noqa: E731
GENERIC = C.rx(WC["generic_repository_pattern"])
EXCLUDE = C.rx(WC["exclude_pattern"])
BIO = C.rx(r"\b(biodiversity|species|taxonom\w*|ecolog\w*|organisms?|wildlife|fauna|flora|botan\w*|zoolog\w*)\b")
MOLECULAR_MEDICAL = C.rx(r"\b(gwas|genome-wide|genotyp\w*|carbohydrates?|glycans?|enzymes?|metabolites?|human|health|medic\w*|diseases?|patients?|drugs?|cells?|molecular|biochemi\w*|crops? (yield|production)|livestock|veterinary)\b")


def fetch(url: str, tries: int = 3) -> str:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=WC["verify_timeout_s"]) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))
    return ""


def re3data_records() -> list[dict]:
    cache = C.ROOT / "data" / "curated" / "re3data_records.jsonl.gz"
    if cache.exists():  # registry records saved by an earlier run of this script
        with gzip.open(cache, "rt", encoding="utf-8") as fh:
            return [json.loads(line) for line in fh]
    ids: dict[str, str] = {}
    for q in WC["re3data_queries"]:
        xml = fetch(f"{WC['re3data_api']}/repositories?query={urllib.parse.quote(q)}")
        for rid, doi in re.findall(r"<id>(r3d\d+)</id>\s*<doi>([^<]*)</doi>", xml):
            ids[rid] = doi
        time.sleep(0.3)
    recs = []
    with gzip.open(C.ROOT / "data" / "curated" / "re3data_records.jsonl.gz", "wt", encoding="utf-8") as fh:
        for rid, doi in sorted(ids.items()):
            try:
                x = fetch(f"{WC['re3data_api']}/repository/{rid}")
            except Exception:
                continue
            get = lambda t: [html.unescape(re.sub(r"\s+", " ", v)).strip() for v in TAG(t).findall(x)]  # noqa: E731
            rec = {"id": rid, "registry_doi": doi, "name": (get("repositoryName") or [""])[0],
                   "url": (get("repositoryURL") or [""])[0], "description": " ".join(get("description"))[:1500],
                   "subjects": get("subject"), "keywords": get("keyword"), "access": get("dataAccessType"),
                   "licence": get("dataLicenseName"), "type": get("type")}
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            recs.append(rec)
            time.sleep(0.2)
    return recs


def keep_re3data(r: dict) -> bool:
    """Keep resources whose name, description and keywords are mainly about organisms."""
    if GENERIC.search(r["name"]) or not r["url"] or EXCLUDE.search(r["name"]):
        return False
    text = " ".join([r["name"], r["description"], " ".join(r["keywords"])])
    good = len(BIO.findall(text)) + sum(len(C.GROUP[g].findall(text)) for g in C.GROUP_LIST if g != "multi_taxon")
    bad = len(EXCLUDE.findall(text)) + len(MOLECULAR_MEDICAL.findall(text))
    return good >= 2 and good > bad


def access_route(access: list[str]) -> str:
    a = {x.lower() for x in access}
    if "open" in a:
        return "open_download"
    if "restricted" in a:
        return "data_request"
    if "embargoed" in a:
        return "embargoed"
    if "closed" in a:
        return "view_online"
    return "unknown"


def main() -> None:
    rows = []
    recs = re3data_records()
    kept = [r for r in recs if keep_re3data(r)]
    for r in kept:
        rows.append({"entry_name": r["name"], "link": r["url"], "host": r["name"], **C.re3data_tags(r),
                     "access_route": access_route(r["access"]), "licence": "; ".join(r["licence"][:3]),
                     "doi": "", "verification": f"re3data record {r['registry_doi']}", "date_checked": TODAY,
                     "notes": r["description"][:300], "source": "re3data"})
    cand = pd.read_csv(C.ROOT / WC["curated_candidates"], dtype=str, keep_default_na=False)
    failed = []
    known_hosts = {urllib.parse.urlparse(r["link"]).netloc.lower().removeprefix("www.") for r in rows}
    for _, c in cand.iterrows():
        check = f"HTTP response {TODAY}"
        try:
            fetch(c["link"], tries=1)
            ok = True
        except urllib.error.HTTPError as e:
            # 401/403/429: the server answered but refused automated access; the host exists.
            ok, err = e.code in (401, 403, 429), f"HTTP {e.code}"
            check = f"server answered HTTP {e.code} (automated access refused) {TODAY}"
        except Exception as e:  # no answer from the server
            ok, err = False, str(e)[:120]
        if not ok:
            failed.append({"entry_name": c["entry_name"], "link": c["link"], "error": err})
            continue
        host = urllib.parse.urlparse(c["link"]).netloc.lower().removeprefix("www.")
        rows.append({"entry_name": c["entry_name"], "link": c["link"], "host": c["host"], "groups": c["groups"],
                     "data_types": c["data_types"], "realm": c["realm"], "extent": c["extent"], "regions": "",
                     "access_route": c["access_route"], "licence": "", "doi": "",
                     "verification": check + ("; also in re3data" if host in known_hosts else ""),
                     "date_checked": TODAY, "notes": c["notes"], "source": "curated"})
        time.sleep(0.3)
    searched = pd.read_csv(C.ROOT / "data" / "curated" / "web_resources.csv", dtype=str, keep_default_na=False)
    group_map = {"butterflies": "butterflies_moths", "bees": "bees"}
    for _, p in searched.iterrows():
        rows.append({"entry_name": p["entry_name"], "link": p["link"], "host": p["host"],
                     "groups": ";".join(group_map.get(g, g) for g in p["groups"].split(";")),
                     "data_types": p["data_types"].replace("distribution", "distribution_ranges"),
                     "realm": "not stated", "extent": p["extent"], "regions": "", "access_route": p["access_route"],
                     "licence": "", "doi": p["doi"], "verification": f"search result {p['evidence_url']}",
                     "date_checked": p["date_checked"], "notes": p["notes"], "source": "web_search"})
    out = pd.DataFrame(rows)
    out["host_key"] = out["link"].map(lambda u: urllib.parse.urlparse(u).netloc.lower().removeprefix("www.")
                                      + urllib.parse.urlparse(u).path.rstrip("/").lower())
    n0 = len(out)
    out = out.sort_values("source", key=lambda s: s.map({"web_search": 0, "curated": 1, "re3data": 2})).drop_duplicates("host_key")
    out = out.drop(columns="host_key")
    out.to_csv(C.ROOT / "data" / "curated" / "web_resources_all.csv", index=False, encoding="utf-8")
    pd.DataFrame(failed).to_csv(C.ROOT / "logs" / "web_curation_log.csv", index=False)
    print(f"re3data records read: {len(recs)}; kept: {len(kept)}; candidates verified: "
          f"{len(cand) - len(failed)} of {len(cand)}; entries before/after link dedup: {n0}/{len(out)}")


if __name__ == "__main__":
    main()
