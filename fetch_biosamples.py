#!/usr/bin/env python3
"""
fetch_biosamples.py - corpus builder, step 1 of the AquaFAIR pipeline.

Downloads all NCBI BioSample records for one organism, keeps the raw XML,
and writes summary tables: one row per sample, plus counts of the
submission packages and attribute names in use.

Needs Python 3.9+ and nothing else (standard library only).

Smoke test (20 records, a few seconds; separate folder so it does not
mix with the real corpus):
    python3 fetch_biosamples.py --email you@example.org --max 20 --out data_test

Full run for Salmo salar (about 28,000 records, several minutes):
    python3 fetch_biosamples.py --email you@example.org

Re-parse files already downloaded, without contacting NCBI:
    python3 fetch_biosamples.py --offline

NCBI asks every script to identify itself with an e-mail address. An API
key is optional and raises the rate limit: set NCBI_API_KEY in the shell.
"""

import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TOOL = "aquafair-corpus-builder"

# Values that occupy a field without saying anything. Compared in lower case.
PLACEHOLDERS = {
    "", "missing", "not collected", "not applicable", "not provided",
    "not available", "not determined", "unknown", "n/a", "na", "none",
    "null", "-", "restricted access",
}


# ---------------------------------------------------------------- network

def http_get(url, params, tries=4):
    """GET with retries. Returns the response body as bytes."""
    full = url + "?" + urllib.parse.urlencode(params)
    last = None
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(full, timeout=120) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError) as err:
            last = err
            wait = 2 ** attempt
            print(f"  request failed ({err}); retry {attempt}/{tries} in {wait}s",
                  file=sys.stderr)
            time.sleep(wait)
    raise SystemExit(f"NCBI could not be reached after {tries} tries: {last}")


def common_params(email):
    params = {"tool": TOOL, "email": email}
    key = os.environ.get("NCBI_API_KEY")
    if key:
        params["api_key"] = key
    return params


def search(term, email):
    """Run the search on NCBI's history server. Returns (count, webenv, key)."""
    params = {"db": "biosample", "term": term, "usehistory": "y",
              "retmax": 0, "retmode": "json", **common_params(email)}
    body = json.loads(http_get(f"{EUTILS}/esearch.fcgi", params))
    result = body["esearchresult"]
    if "ERROR" in result:
        raise SystemExit(f"NCBI search error: {result['ERROR']}")
    return int(result["count"]), result["webenv"], result["querykey"]


def fetch_batch(webenv, query_key, start, size, email):
    params = {"db": "biosample", "WebEnv": webenv, "query_key": query_key,
              "retstart": start, "retmax": size, "retmode": "xml",
              **common_params(email)}
    return http_get(f"{EUTILS}/efetch.fcgi", params)


# ---------------------------------------------------------------- parsing

def text_of(node):
    return (node.text or "").strip() if node is not None else ""


def parse_samples(xml_bytes):
    """Yield one dict per <BioSample> in an efetch response."""
    root = ET.fromstring(xml_bytes)
    for bs in root.iter("BioSample"):
        sample_name = ""
        for ident in bs.findall("./Ids/Id"):
            if ident.get("db_label") == "Sample name":
                sample_name = text_of(ident)

        package = bs.find("Package")
        organism = bs.find("./Description/Organism")

        names, placeholders = [], 0
        for attr in bs.findall("./Attributes/Attribute"):
            # harmonized_name is NCBI's normalised field name; fall back to
            # whatever the submitter typed when NCBI did not recognise it.
            name = attr.get("harmonized_name") or attr.get("attribute_name") or ""
            names.append(name)
            if text_of(attr).lower() in PLACEHOLDERS:
                placeholders += 1

        bioprojects = [link.get("label") or text_of(link)
                       for link in bs.findall("./Links/Link")
                       if link.get("target") == "bioproject"]

        yield {
            "accession": bs.get("accession", ""),
            "ncbi_id": bs.get("id", ""),
            "sample_name": sample_name,
            "organism": organism.get("taxonomy_name", "") if organism is not None else "",
            "taxonomy_id": organism.get("taxonomy_id", "") if organism is not None else "",
            "package": text_of(package),
            "package_display": package.get("display_name", "") if package is not None else "",
            "model": "; ".join(text_of(m) for m in bs.findall("./Models/Model")),
            "n_attributes": len(names),
            "n_placeholder_values": placeholders,
            "bioproject": "; ".join(bioprojects),
            "owner": text_of(bs.find("./Owner/Name")),
            "submission_date": (bs.get("submission_date") or "")[:10],
            "attribute_names": "; ".join(names),
        }


# ---------------------------------------------------------------- output

def write_counts(path, counter, header, total):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        out = csv.writer(fh)
        out.writerow([header, "samples", "percent"])
        for value, n in counter.most_common():
            out.writerow([value, n, f"{100 * n / total:.2f}"])


def summarise(rows, out_dir, label):
    if not rows:
        raise SystemExit("No samples were parsed, so there is nothing to summarise.")
    total = len(rows)

    fields = list(rows[0].keys())
    samples_csv = out_dir / f"{label}_samples.csv"
    with open(samples_csv, "w", newline="", encoding="utf-8") as fh:
        out = csv.DictWriter(fh, fieldnames=fields)
        out.writeheader()
        out.writerows(rows)

    packages = Counter(r["package"] or "(none recorded)" for r in rows)
    attributes = Counter()
    for r in rows:
        # set(): count each field once per sample, even if repeated
        attributes.update(set(filter(None, r["attribute_names"].split("; "))))

    write_counts(out_dir / f"{label}_package_counts.csv", packages, "package", total)
    write_counts(out_dir / f"{label}_attribute_counts.csv", attributes, "attribute", total)

    mixs = sum(n for p, n in packages.items() if p.upper().startswith(("MIGS", "MIMS", "MIMARKS", "MISAG", "MIMAG", "MIUVIG", "MIXS")))
    print(f"\n{total} samples parsed")
    print(f"MIxS-family packages: {mixs} ({100 * mixs / total:.1f}%)\n")
    print("Packages")
    for value, n in packages.most_common(15):
        print(f"  {n:>7}  {100 * n / total:5.1f}%  {value}")
    print("\nMost used attributes (share of samples that carry the field)")
    for value, n in attributes.most_common(25):
        print(f"  {n:>7}  {100 * n / total:5.1f}%  {value}")
    print(f"\nTables written to {out_dir}/")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", help="your e-mail address, required by NCBI")
    ap.add_argument("--taxid", default="8030", help="NCBI taxonomy id (default 8030, Salmo salar)")
    ap.add_argument("--max", type=int, default=0, help="stop after this many records (0 = all)")
    ap.add_argument("--batch", type=int, default=500, help="records per request (default 500)")
    ap.add_argument("--out", default="data", help="output folder (default ./data)")
    ap.add_argument("--offline", action="store_true", help="only re-parse files already downloaded")
    args = ap.parse_args()

    label = f"taxid{args.taxid}"
    out_dir = Path(args.out)
    raw_dir = out_dir / "raw" / label
    raw_dir.mkdir(parents=True, exist_ok=True)

    if not args.offline:
        if not args.email:
            ap.error("--email is required unless you use --offline")
        term = f"txid{args.taxid}[Organism:exp]"
        count, webenv, query_key = search(term, args.email)
        wanted = min(count, args.max) if args.max else count
        print(f"NCBI reports {count} BioSample records for {term}; fetching {wanted}")

        pause = 0.11 if os.environ.get("NCBI_API_KEY") else 0.35
        for start in range(0, wanted, args.batch):
            size = min(args.batch, wanted - start)
            target = raw_dir / f"batch_{start:07d}.xml"
            if target.exists():
                print(f"  {start:>7}  already on disk, skipped")
                continue
            body = fetch_batch(webenv, query_key, start, size, args.email)
            try:
                got = sum(1 for _ in parse_samples(body))
            except ET.ParseError as err:
                raise SystemExit(f"Batch at {start} is not valid XML ({err}). "
                                 "Run the same command again to resume.")
            if got == 0:
                raise SystemExit(f"Batch at {start} came back empty. "
                                 "Run the same command again to resume.")
            target.write_bytes(body)
            print(f"  {start:>7}  {got} records saved")
            time.sleep(pause)

        # Provenance: what was asked, when, and how much came back.
        (out_dir / f"{label}_retrieval.json").write_text(json.dumps({
            "database": "NCBI BioSample",
            "query": term,
            "records_reported_by_ncbi": count,
            "records_requested": wanted,
            "retrieved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "batch_size": args.batch,
            "tool": TOOL,
        }, indent=2), encoding="utf-8")

    rows, seen = [], set()
    for path in sorted(raw_dir.glob("batch_*.xml")):
        for row in parse_samples(path.read_bytes()):
            if row["accession"] not in seen:      # guard against overlap on resume
                seen.add(row["accession"])
                rows.append(row)
    summarise(rows, out_dir, label)

    if not args.offline and len(rows) != wanted:
        print(f"\nWARNING: {wanted} records requested but {len(rows)} unique "
              "samples parsed. NCBI's result list may have changed between "
              "runs; delete the raw folder and fetch again for a clean corpus.",
              file=sys.stderr)


if __name__ == "__main__":
    main()
