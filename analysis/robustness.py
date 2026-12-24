"""Robustness checks for the corpus results (added 2026-12-15, rubric v2.1.2).

1. Between-layer rank correlation (Spearman) of record scores: does the generic score
   track domain content?
2. Farm-evidence subset: the main run treats records of unknown origin as farmed
   (AquaFAIR is an aquaculture standard). This check recomputes the key Layer 3 numbers
   only for records with evidence of farming: origin read as farmed or experimental, or a
   farm keyword in an attribute value or the sample title. Records that mention wild /
   river and no farm keyword are counted separately.

Usage (from the repo root):
    python analysis/robustness.py results/corpus_scores.csv data/corpus results/robustness
"""

from __future__ import annotations

import csv
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aquafair.loaders import iter_records          # noqa: E402
from aquafair.rubric.aquafair import origin_of     # noqa: E402
from sensitivity import spearman                   # noqa: E402

FARM = re.compile(r"farm|aquacult|hatchery|net.?pen|sea.?cage|\bcage|recirculat|\bras\b|"
                  r"broodstock|smolt|\btank", re.I)
WILD = re.compile(r"\bwild\b(?! ?type)|\briver\b", re.I)
# The six farm-level fields: farm site, production system, stocking date, cohort,
# mortality, parasite load (the "no production field" share of the thesis).
FARM_FIELDS = ["farm_site_id", "production_system", "stocking_date", "batch_cohort_id",
               "mortality", "parasite_load"]


def evidence(corpus_dir):
    """accession -> 'farm' | 'wild' | 'unknown'."""
    origin = {}
    for f in sorted(glob.glob(os.path.join(corpus_dir, "*.xml"))):
        for r in iter_records(f):
            origin[r.accession] = origin_of(r)
    out = {}
    for f in sorted(glob.glob(os.path.join(corpus_dir, "*.xml"))):
        for bs in ET.parse(f).getroot().iter("BioSample"):
            acc = next((i.text for i in bs.iter("Id") if i.get("db") == "BioSample"), None)
            if acc is None:
                acc = bs.get("accession")
            text = " | ".join((a.text or "") for a in bs.iter("Attribute"))
            text += " | " + " ".join((t.text or "") for t in bs.iter("Title"))
            o = origin.get(acc) or origin.get(bs.get("accession"))
            if o in ("farmed", "experimental") or FARM.search(text):
                out[bs.get("accession") or acc] = "farm"
            elif o == "wild" or WILD.search(text):
                out[bs.get("accession") or acc] = "wild"
            else:
                out[bs.get("accession") or acc] = "unknown"
    return out


def summary(rows, label):
    n = len(rows)
    sc = sorted(float(r["score_aquafair"]) for r in rows)
    mean, median = sum(sc) / n, sc[n // 2] if n % 2 else (sc[n // 2 - 1] + sc[n // 2]) / 2
    none = sum(all(r[f"aquafair:{f}"] != "pass" for f in FARM_FIELDS) for r in rows)
    fails = [v for r in rows for k, v in r.items() if k.startswith("aquafair:") and v.startswith("fail")]
    mfs = sum(v == "fail:missing-from-standard" for v in fails)
    lines = [f"== {label}: {n:,} records ==",
             f"  Layer 3 mean {mean:.1%}, median {median:.1%}",
             f"  none of the six farm-level fields: {none:,} ({none/n:.1%})",
             f"  missing from standard: {mfs:,} of {len(fails):,} failed items ({mfs/len(fails):.1%})"]
    for f in FARM_FIELDS + ["hatchery_origin", "treatments", "stocking_density"]:
        st = [r[f"aquafair:{f}"] for r in rows]
        app = [s for s in st if s != "not_applicable"]
        p = sum(s == "pass" for s in app)
        lines.append(f"  {f:<18} pass {p:>6,} / {len(app):>6,} ({p/len(app) if app else 0:.1%})")
    return lines


def main(csv_path, corpus_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    version = rows[0].get("rubric_version", "?")
    lines = [f"Robustness checks on {len(rows):,} records (results from rubric v{version})", ""]
    sc = {l: [float(r[f"score_{l}"]) for r in rows] for l in ("generic", "specific", "aquafair")}
    lines.append("Between-layer Spearman rank correlation of record scores (tier weights):")
    for a, b in [("generic", "specific"), ("generic", "aquafair"), ("specific", "aquafair")]:
        lines.append(f"  {a} vs {b}: {spearman(sc[a], sc[b]):.3f}")
    lines.append("")
    ev = evidence(corpus_dir)
    groups = {"farm": [], "wild": [], "unknown": []}
    missing = 0
    for r in rows:
        g = ev.get(r["accession"])
        if g is None:
            missing += 1
            continue
        groups[g].append(r)
    lines.append("Origin evidence: " + ", ".join(f"{k} {len(v):,}" for k, v in groups.items())
                 + (f", not matched {missing}" if missing else ""))
    lines.append("")
    lines += summary(rows, "All records (main result)") + [""]
    lines += summary(groups["farm"], "Records with farm evidence") + [""]
    lines += summary(groups["unknown"], "Records with unknown origin")
    Path(out_dir, "robustness.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "results/robustness")
