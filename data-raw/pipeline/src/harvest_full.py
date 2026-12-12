"""Harvest DataCite records of datasets about living organisms (all groups).

What it does
    Sends one field-restricted query (title and subjects; all search terms in config/catalogue.yaml OR-ed),
    excludes the clients in harvest_exclude_clients (other excluded clients are removed when the catalogue
    is built), and splits the harvest into publication-year
    partitions that are downloaded in parallel with cursor pagination. Keeps the metadata used downstream.
Inputs
    config/catalogue.yaml
Outputs
    data/raw_full/datacite_<from>_<to>.jsonl.gz   one JSON object per DOI
    logs/harvest_full_log.csv                    partition, date, records written, API total
    logs/harvest_query.txt                       query of every partition
Run
    python src/harvest_full.py              (from the project folder)
    python src/harvest_full.py --test       (first page of one partition, written to the temporary folder)
    python src/harvest_full.py --queries    (write logs/harvest_query.txt only)
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import pathlib
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config" / "catalogue.yaml").read_text(encoding="utf-8"))
DC = CFG["datacite"]
HEADERS = {"User-Agent": "biodiversity-dataset-catalogue/0.2"}
OUT = ROOT / "data" / "raw_full"
LOCK = threading.Lock()


def get_json(url: str, tries: int = 6) -> dict:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=180) as r:
                return json.load(r)
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(min(60, 3 * 2 ** attempt))
    raise RuntimeError("unreachable")


def build_query(year_from, year_to) -> str:
    terms = sorted({t for group in DC["search_terms"].values() for t in group})
    joined = " OR ".join(terms)
    fields = " OR ".join(f"{f}:({joined})" for f in DC["fields"])
    years = f"publicationYear:[{year_from} TO {year_to}]"
    clients = " OR ".join(DC["harvest_exclude_clients"])
    return f"({fields}) AND {years} AND NOT client_id:({clients})"


def slim(rec: dict) -> dict:
    a = rec["attributes"]
    desc = [d.get("description", "") for d in a.get("descriptions") or [] if d.get("description")]
    pub = a.get("publisher")
    return {
        "doi": (a.get("doi") or "").lower(),
        "client": rec.get("relationships", {}).get("client", {}).get("data", {}).get("id"),
        "url": a.get("url"),
        "resource_type_general": (a.get("types") or {}).get("resourceTypeGeneral"),
        "resource_type": (a.get("types") or {}).get("resourceType"),
        "title": ((a.get("titles") or [{}])[0] or {}).get("title", "") or "",
        "creators": [c.get("name", "") for c in (a.get("creators") or [])][:10],
        "n_creators": len(a.get("creators") or []),
        "publisher": pub.get("name") if isinstance(pub, dict) else pub,
        "year": a.get("publicationYear"),
        "subjects": [s.get("subject", "") for s in (a.get("subjects") or []) if s.get("subject")][:40],
        "description": " ".join(desc)[: DC["description_chars"]],
        "rights": [r.get("rights") or r.get("rightsIdentifier") or r.get("rightsUri") for r in (a.get("rightsList") or [])],
        "related": [{"relation": r.get("relationType"), "id": r.get("relatedIdentifier"),
                     "id_type": r.get("relatedIdentifierType")} for r in (a.get("relatedIdentifiers") or [])][:60],
        "version": a.get("version"),
        "registered": a.get("registered"),
        "citations": a.get("citationCount"),
        "views": a.get("viewCount"),
        "downloads": a.get("downloadCount"),
        "places": [g.get("geoLocationPlace") for g in (a.get("geoLocations") or []) if g.get("geoLocationPlace")][:20],
    }


def harvest(part, test: bool = False) -> tuple[str, int, int]:
    y0, y1 = part
    query = build_query(y0, y1)
    params = {"query": query, "resource-type-id": ",".join(DC["resource_types"]),
              "page[size]": DC["page_size"], "page[cursor]": 1}
    url = DC["api"] + "?" + urllib.parse.urlencode(params)
    name = f"{y0}_{y1}".replace("*", "x")
    out = (pathlib.Path(tempfile.gettempdir()) if test else OUT) / f"datacite_{name}.jsonl.gz"
    n, total = 0, None
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        while url:
            page = get_json(url)
            total = page["meta"]["total"] if total is None else total
            empty_tries = 0
            # The API occasionally returns an empty page before the end; retry the same cursor.
            while not page.get("data") and n < total and empty_tries < 6:
                empty_tries += 1
                time.sleep(10 * empty_tries)
                page = get_json(url)
            for rec in page.get("data", []):
                fh.write(json.dumps(slim(rec), ensure_ascii=False) + "\n")
                n += 1
            nxt = page.get("links", {}).get("next")
            url = None if (test or not nxt or not page.get("data")) else nxt
            time.sleep(DC["min_interval_s"])
    with LOCK:
        print(f"partition {name}: {n} records (API total {total})", flush=True)
    return name, n, total


def write_queries(parts) -> None:
    """Write the query of every partition to logs/harvest_query.txt."""
    with (ROOT / "logs" / "harvest_query.txt").open("w", encoding="utf-8") as fh:
        fh.write(f"DataCite REST API: {DC['api']}; resource types: {', '.join(DC['resource_types'])}\n")
        for a, b in parts:
            fh.write(f"\npartition {a}-{b}\n{build_query(a, b)}\n")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    parts = [tuple(p) for p in DC["year_partitions"]]
    if "--queries" in sys.argv:
        write_queries(parts)
        return
    if "--parts" in sys.argv:
        # e.g. --parts 2015-2015,2016-2016 harvests only these partitions (log written per partition set)
        spec = sys.argv[sys.argv.index("--parts") + 1]
        parts = [tuple(x if x == "*" else int(x) for x in p.split("-")) for p in spec.split(",")]
    if "--test" in sys.argv:
        print(harvest(parts[2], test=True))
        return
    write_queries(parts)
    with ThreadPoolExecutor(max_workers=DC["parallel_streams"]) as ex:
        results = list(ex.map(harvest, parts))
    log = ROOT / "logs" / "harvest_full_log.csv"
    stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    new_log = not log.exists()
    with log.open("a", newline="", encoding="utf-8") as lf:
        w = csv.writer(lf)
        if new_log:
            w.writerow(["date_utc", "partition", "records_written", "api_total"])
        for name, n, total in results:
            w.writerow([stamp, name, n, total])
    print("total records:", sum(r[1] for r in results))


if __name__ == "__main__":
    main()
