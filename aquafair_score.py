#!/usr/bin/env python3
"""Command line for the AquaFAIR scorer. Contains no scoring logic: it only reads
arguments and calls the aquafair package.

    python aquafair_score.py examples/ebi_farmed_salmon.json
    python aquafair_score.py examples/ncbi_generic.xml --format json
    python aquafair_score.py data/corpus --batch results/corpus_scores.csv
    python aquafair_score.py --accession SAMN54903037
    python aquafair_score.py --list-items
    python aquafair_score.py --explain mortality
    python aquafair_score.py --check-aliases taxid8030_attribute_counts.csv
"""

from __future__ import annotations

import argparse
import json
import sys

import aquafair as af
from aquafair import weights


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Score BioSample metadata against the AquaFAIR layers.")
    p.add_argument("file", nargs="*", help="record file(s) or folder(s) (.json EBI/flat, .xml NCBI, .csv/.tsv)")
    p.add_argument("--accession", metavar="ACC",help="score one BioSample by accession (local corpus, then EBI, then NCBI)")
    p.add_argument("--corpus", default="data/corpus", help="local corpus folder searched first")
    p.add_argument("--batch", metavar="OUT_CSV", help="score every record, write one CSV row per record")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--layers", default="repository,generic,specific,aquafair", help="comma-separated subset of: repository,generic,specific,aquafair")
    p.add_argument("--weights", help="JSON file {item_id: weight} overriding the rubric weights")
    p.add_argument("--equal-weights", action="store_true", help="ignore tiers, weight every item 1")
    p.add_argument("--no-explain", action="store_true", help="skip the 'why it matters' section")
    p.add_argument("--list-items", action="store_true", help="print the rubric and exit")
    p.add_argument("--explain", metavar="ITEM", help="explain one item or excluded concept and exit")
    p.add_argument("--check-aliases", metavar="COUNTS_CSV", help="compare rubric aliases with an attribute-counts CSV and exit")
    p.add_argument("--version", action="version", version=f"AquaFAIR rubric {af.RUBRIC_VERSION}")
    a = p.parse_args(argv)

    if a.equal_weights:
        weights.USE_TIER_WEIGHTS = False
    if a.weights:
        af.load_weights(a.weights)
    if a.list_items:
        print(af.list_items())
        return 0
    if a.explain:
        print(json.dumps(af.explain(a.explain), indent=2, ensure_ascii=False))
        return 0
    if a.check_aliases:
        print(af.alias_coverage(a.check_aliases))
        return 0
    if a.accession:
        from aquafair.fetch import find_record
        try:
            rec, source, notes = find_record(a.accession, a.corpus)
        except LookupError as e:
            print(e)
            return 1
        print(f"Record found in: {source}" + (f" ({'; '.join(notes)})" if notes else "") + "\n")
        res = af.score_record(rec, [l.strip() for l in a.layers.split(",") if l.strip()])
        print(json.dumps(res, indent=2, ensure_ascii=False) if a.format == "json"
              else af.format_text(res, explain=not a.no_explain))
        return 0
    if not a.file:
        p.error("a record file or --accession is required")
    layers = [l.strip() for l in a.layers.split(",") if l.strip()]

    if a.batch:
        summary = af.score_batch(a.file, a.batch, layers)
        print(json.dumps(summary, indent=2) if a.format == "json" else af.format_batch(summary))
        if a.format != "json":
            print(f"Per-record results written to {a.batch}")
        return 0

    res = af.score_file(a.file[0], layers)
    print(json.dumps(res, indent=2, ensure_ascii=False) if a.format == "json"
          else af.format_text(res, explain=not a.no_explain))
    return 0


if __name__ == "__main__":
    sys.exit(main())
