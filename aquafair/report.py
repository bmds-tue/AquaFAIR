"""Human-readable output: single-record reports, batch summaries, the rubric listing,
item explanations and the alias check. No scoring logic in here. no brain either ahhhh i don't want to do this"""

from __future__ import annotations

import csv
from pathlib import Path

from . import weights
from .model import FAIL, NA, NEEDS_TOOL, PASS, norm
from .rubric import (EXCLUDED, FIT_FAILURE_CLASS, LAYERS, PENDING, RUBRIC_VERSION, TOPICS,
                     find_item)

SYMBOL = {PASS: "✔", FAIL: "✘", NA: "–", NEEDS_TOOL: "?"}
GATE_MESSAGE = {
    "species": ("No species name or taxon ID could be read from this record, so the "
                "aquaculture checks in this layer do not apply. AquaFAIR is built for "
                "finfish aquaculture samples; if this is one, add the scientific name "
                "(e.g. 'Salmo salar') or its NCBI taxon ID (e.g. 8030)."),
}
LEVEL_TEXT = {0: "Level 0 (an essential item fails)", 1: "Level 1 (all essential pass)",
              2: "Level 2 (essential + important pass)", 3: "Level 3 (all items pass)"}


def _pct(x) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def format_text(res: dict, explain: bool = True) -> str:
    """Report for one scored record."""
    out = [f"Record {res['accession'] or '(no accession)'}  |  {res['organism'] or '?'}  |  "
           f"package: {res['package'] or 'none'}  |  read as {res['source_format']}  |  "
           f"rubric v{res['rubric_version']}", ""]
    for layer, L in res["layers"].items():
        out.append(f"== {layer.upper()}  {_pct(L['score'])}  ({L['points']:g}/{L['max_points']:g} "
                   f"weighted points)  {LEVEL_TEXT[L['maturity_level']]} ==")
        if not L["interpretable"]:
            for g in L["failed_gates"]:
                out.append(f"  !! {GATE_MESSAGE.get(g, f'{g} is missing, so this layer cannot be applied.')}")
        for i in L["items"]:
            line = f"  {SYMBOL[i['status']]} {i['label']:<42} [{i['principle']}]"
            if i["status"] == FAIL:
                line += f"  {i['failure_class']}"
            if i["detail"]:
                line += f"  - {i['detail']}"
            out.append(line)
        if len(L["topics"]) > 1:
            out.append("  by topic: " + ", ".join(f"{t} {_pct(T['score'])}" for t, T in L["topics"].items()))
        if L["failure_classes"]:
            out.append("  failures: " + ", ".join(f"{k} x{v}" for k, v in L["failure_classes"].items()))
        out.append("")
    if any(i["status"] == NEEDS_TOOL for L in res["layers"].values() for i in L["items"]):
        out.append("? = needs an external FAIR checker (e.g. F-UJI); not scored here.")
        out.append("")

    if explain:
        missing = [(layer, i) for layer, L in res["layers"].items() for i in L["items"] if i["status"] == FAIL]
        if missing:
            out.append("== WHAT TO ADD AND WHY IT MATTERS ==")
            for layer, i in missing:
                out.append(f"  [{layer}] {i['label']}: {i['rationale']}")
    return "\n".join(out)


def format_batch(summary: dict) -> str:
    """Summary for a batch run."""
    out = [f"Rubric v{summary['rubric_version']} ({summary['weights']} weights): "
           f"{summary['records']} records from {summary['files']} file(s)"
           + (f", {summary['duplicates_skipped']} duplicates skipped" if summary["duplicates_skipped"] else ""), ""]
    for l, L in summary["layers"].items():
        fc = ", ".join(f"{k} x{v}" for k, v in L["failure_classes"].items())
        out.append(f"== {l.upper()}  mean {_pct(L['mean'])}, median {_pct(L['median'])}  ({fc}) ==")
        out.append("  maturity levels: " + ", ".join(f"L{k} {v}" for k, v in L["maturity_levels"].items())
                   + (f";  not interpretable: {L['not_interpretable']}" if L["not_interpretable"] else ""))
        if len(L["topics"]) > 1:
            out.append("  topics (mean): " + ", ".join(f"{t} {_pct(v)}" for t, v in L["topics"].items()))
        for it in summary["items"]:
            if it["layer"] != l:
                continue
            app = it[PASS] + it[FAIL]
            rate = f"{it['pass_rate_applicable']:.1%}" if app else "  n/a"
            extra = (f"  n/a {it[NA]}" if it[NA] else "") + (f"  needs_tool {it[NEEDS_TOOL]}" if it[NEEDS_TOOL] else "")
            out.append(f"  {it['id']:<20} pass {it[PASS]:>6} / {app:<6} {rate:>7}{extra}")
        out.append("")
    return "\n".join(out)


def list_items(sources: bool = True) -> str:
    """The whole rubric: items, weights, tiers, topics, sources, gates, decisions."""
    wmode = "tier-based" if weights.USE_TIER_WEIGHTS else "equal"
    out = [f"AquaFAIR rubric v{RUBRIC_VERSION}  (weights: {wmode}; "
           f"partial fit counts as {FIT_FAILURE_CLASS['partial']})", ""]
    for layer, items in LAYERS.items():
        out.append(f"== {layer.upper()} ({len(items)} items) ==")
        for i in items:
            std = ",".join(i.standards) or "none"
            cond = " conditional" if i.conditional else ""
            gate = " GATE" if i.id in weights.GATES.get(layer, {}) else ""
            # Research-standard fit only means something for Layers 2 and 3 (3.3.0: hidden for Layer 1)
            fit = "" if layer in LAYER1 else f"fit={i.fit:<7} standards={std}"
            out.append(f"  {i.id:<20} w={weights.weight_of(i):<4g} {i.tier:<10} {i.topic:<15} [{i.principle}] "
                       f"{fit}{cond}{gate}  {i.label}")
            if i.minimum:
                out.append(f"  {'':<20} minimum: {i.minimum}")
            if sources and i.source:
                out.append(f"  {'':<20} source: {i.source}")
            if i.open_point:
                out.append(f"  {'':<20} OPEN: {i.open_point}")
        out.append("")
    out.append(f"== NOT IN AQUAFAIR ({len(EXCLUDED)} concepts) ==")
    out += [f"  {k:<26} {why}" for k, why in EXCLUDED.items()]
    out += ["", f"== UNDER REVIEW ({len(PENDING)}; not scored) =="]
    out += [f"  {k:<26} {why}" for k, why in PENDING.items()]
    return "\n".join(out)


LAYER1 = {"repository": "the repository, for every record it accepts (Layer 1a)",
          "generic": "the depositor (Layer 1b)"}


def explain(item_id: str) -> dict: # CLAUDE WHY DATA NO GOOD -> Michal people just dont give data -> Michael Sad
    key = item_id.strip().lower()
    i = find_item(key)
    if i:
        out = {
            "id": i.id, "label": i.label, "layer": i.layer, "topic": i.topic,
            "topic_meaning": TOPICS.get(i.topic, ""), "fair_principle": i.principle,
            "tier": i.tier, "weight": weights.weight_of(i), "weight_reason": weights.weight_reason(i),
            "gate": i.id in weights.GATES.get(i.layer, {}), "conditional": i.conditional,
            "research_standard_fit": i.fit,
            "standards_with_a_term": list(i.standards) or "none (new AquaFAIR field)",
            "why_it_matters": i.rationale, "source": i.source or "not recorded",
            "minimum": i.minimum or None, "examples": i.examples or None,
            "open_point": i.open_point or None, "accepted_attribute_names": list(i.aliases),
            "rubric_version": RUBRIC_VERSION,
        }
        if i.layer in LAYER1:
            for k in ("research_standard_fit", "standards_with_a_term", "accepted_attribute_names"):
                out.pop(k)
            out["provided_by"] = LAYER1[i.layer]
        return out
    if key in EXCLUDED:
        return {"id": key, "in_aquafair": False, "reason": EXCLUDED[key], "rubric_version": RUBRIC_VERSION}
    if key in PENDING:
        return {"id": key, "in_aquafair": "under review", "question": PENDING[key],
                "rubric_version": RUBRIC_VERSION}
    return {"id": key, "error": "unknown item; see list_items()"}


def alias_coverage(counts_csv: str | Path, top: int = 60) -> str:
    used: dict[str, list[str]] = {}
    for items in LAYERS.values():
        for it in items:
            for a in it.aliases:
                used.setdefault(norm(a), []).append(it.id)
    rows = list(csv.DictReader(Path(counts_csv).read_text(encoding="utf-8-sig").splitlines()))
    hit = [r for r in rows if norm(r["attribute"]) in used]
    miss = [r for r in rows if norm(r["attribute"]) not in used]
    out = [f"Recognised {len(hit)} of {len(rows)} attribute names", "", "MATCHED:"]
    out += [f"  {int(r['samples']):>7}  {r['attribute']:<45} -> {', '.join(used[norm(r['attribute'])])}" for r in hit]
    out += ["", f"MOST COMMON UNMATCHED (top {top}):"]
    out += [f"  {int(r['samples']):>7}  {r['attribute']}" for r in sorted(miss, key=lambda r: -int(r["samples"]))[:top]]
    return "\n".join(out)
