"""The scoring engine:
rubric/,
weights and gates from:  weights.py
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

from . import weights
from .loaders import iter_records, load_file
from .model import FAIL, NA, NEEDS_TOOL, PASS, Record
from .rubric import LAYERS, RUBRIC_VERSION

STATUSES = (PASS, FAIL, NA, NEEDS_TOOL)


def _ratio(got: float, possible: float) -> Optional[float]:
    return round(got / possible, 4) if possible else None


def score_layer(rec: Record, layer: str) -> dict:
    items_out = []
    for item in LAYERS[layer]:
        o = item.evaluate(rec)
        items_out.append({
            "id": item.id, "label": item.label, "principle": item.principle,
            "tier": item.tier, "topic": item.topic, "weight": weights.weight_of(item),
            "status": o.status, "failure_class": o.failure_class,
            "matched_attribute": o.matched_attribute, "value": o.value, "detail": o.detail,
            "rationale": item.rationale, "source": item.source, "standards": list(item.standards),
        })

    scored = [i for i in items_out if i["status"] in (PASS, FAIL)]
    got = sum(i["weight"] for i in scored if i["status"] == PASS)
    possible = sum(i["weight"] for i in scored)

    topics: dict[str, dict] = {}
    for i in scored:
        t = topics.setdefault(i["topic"] or "other", {"points": 0.0, "max_points": 0.0})
        t["max_points"] += i["weight"]
        t["points"] += i["weight"] if i["status"] == PASS else 0
    for t in topics.values():
        t["score"] = _ratio(t["points"], t["max_points"])

    gates = weights.failed_gates(layer, {i["id"]: i["status"] for i in items_out})
    level = 0 if gates else weights.maturity_level([(i["tier"], i["status"]) for i in items_out])

    fclasses: dict[str, int] = {}
    for i in items_out:
        if i["status"] == FAIL and i["failure_class"]:
            fclasses[i["failure_class"]] = fclasses.get(i["failure_class"], 0) + 1

    return {
        "score": 0.0 if gates else _ratio(got, possible),
        "points": 0.0 if gates else got,
        "max_points": possible,
        "interpretable": not gates,
        "failed_gates": gates,
        "maturity_level": level,
        "topics": topics,
        "counts": {s: sum(1 for i in items_out if i["status"] == s) for s in STATUSES},
        "failure_classes": fclasses,
        "items": items_out,
    }


def score_record(rec: Record, layers: Optional[list[str]] = None) -> dict:
    return {
        "rubric_version": RUBRIC_VERSION,
        "accession": rec.accession,
        "organism": rec.organism,
        "source_format": rec.source_format,
        "package": rec.package,
        "layers": {l: score_layer(rec, l) for l in (layers or list(LAYERS))},
    }


def score_file(path: str | Path, layers: Optional[list[str]] = None) -> dict:
    return score_record(load_file(path), layers)


def _files(paths) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in (".xml", ".json", ".csv", ".tsv"))
        else:
            files.append(p)
    return files


def _mean(xs):
    return round(sum(xs) / len(xs), 4) if xs else None


def _median(xs):
    if not xs:
        return None
    xs = sorted(xs)
    m = len(xs) // 2
    return round(xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2, 4)


def score_batch(paths, out_csv: Optional[str | Path] = None,
                layers: Optional[list[str]] = None) -> dict:
    layers = layers or list(LAYERS)
    files = _files(paths)
    item_ids = [(l, i.id) for l in layers for i in LAYERS[l]]
    header = (["rubric_version", "accession", "organism", "package", "source_file"]
              + [f"score_{l}" for l in layers] + [f"level_{l}" for l in layers]
              + [f"{l}:{iid}" for l, iid in item_ids])

    rows, seen, dupes = [], set(), 0
    tally = {k: dict.fromkeys(STATUSES, 0) for k in item_ids}
    fclass = {l: {} for l in layers}
    scores = {l: [] for l in layers}
    levels = {l: {} for l in layers}
    topic_scores = {l: {} for l in layers}
    not_interpretable = dict.fromkeys(layers, 0)

    for f in files:
        for rec in iter_records(f):
            if rec.accession and rec.accession in seen:
                dupes += 1
                continue
            seen.add(rec.accession)
            res = score_record(rec, layers)
            row = [RUBRIC_VERSION, rec.accession, rec.organism, rec.package, f.name]
            for l in layers:
                L = res["layers"][l]
                row.append("" if L["score"] is None else L["score"])
                if L["score"] is not None:
                    scores[l].append(L["score"])
                levels[l][L["maturity_level"]] = levels[l].get(L["maturity_level"], 0) + 1
                not_interpretable[l] += not L["interpretable"]
                for t, T in L["topics"].items():
                    if T["score"] is not None:
                        topic_scores[l].setdefault(t, []).append(T["score"])
                for k, v in L["failure_classes"].items():
                    fclass[l][k] = fclass[l].get(k, 0) + v
            row += [res["layers"][l]["maturity_level"] for l in layers]
            for l in layers:
                for it in res["layers"][l]["items"]:
                    tally[(l, it["id"])][it["status"]] += 1
                    row.append(it["status"] if it["status"] != FAIL else f"fail:{it['failure_class']}")
            rows.append(row)

    if out_csv:
        with open(out_csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows(rows)

    return {
        "rubric_version": RUBRIC_VERSION,
        "weights": "tier" if weights.USE_TIER_WEIGHTS else "equal",
        "files": len(files),
        "records": len(rows),
        "duplicates_skipped": dupes,
        "layers": {l: {"mean": _mean(scores[l]), "median": _median(scores[l]),
                       "maturity_levels": dict(sorted(levels[l].items())),
                       "not_interpretable": not_interpretable[l],
                       "topics": {t: _mean(v) for t, v in topic_scores[l].items()},
                       "failure_classes": fclass[l]} for l in layers},
        "items": [{"layer": l, "id": iid, **tally[(l, iid)],
                   "pass_rate_applicable": round(tally[(l, iid)][PASS] /
                                                 max(1, tally[(l, iid)][PASS] + tally[(l, iid)][FAIL]), 4)}
                  for l, iid in item_ids],
    }
