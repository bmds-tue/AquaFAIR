#!/usr/bin/env python3
"""MCP server: exposes the AquaFAIR scorer to MCP clients such as Claude Desktop.

Contains no scoring logic: every tool calls the aquafair package.

Tools
    score_file(path)            score a local record file
    score_accession(accession)  find a record (local corpus, EBI, NCBI) and score it
    score_batch(path)           score every record in a file or folder
    list_rubric()               all items with weights, tiers, topics, sources, decisions
    explain_item(item_id)       one item, or why a concept is not (yet) in AquaFAIR

Run:  python server.py   (stdio)
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import aquafair as af
from aquafair.fetch import find_record

try:
    from mcp.server.mcpserver import MCPServer as _Server   # mcp >= 2
except ImportError:
    from mcp.server.fastmcp import FastMCP as _Server       # mcp 1.x

HERE = Path(__file__).resolve().parent
CORPUS = HERE / "data" / "corpus"           # local corpus, searched first
ALL_LAYERS = "repository,generic,specific,aquafair"

if (HERE / "weights.json").exists():
    af.load_weights(HERE / "weights.json")

mcp = _Server(
    "aquafair",
    instructions=(
        "Scores aquaculture BioSample metadata in three layers: generic FAIR checks, "
        "aquaculture fields from existing standards (MIxS, FAANG), and the AquaFAIR fields "
        "that link research samples to production. Each layer reports a weighted score, a "
        "maturity level (0-3) and sub-scores per topic; layers are never merged.\n\n"
        "Audience: assume the reader is a data provider checking their own record, not the "
        "author of the rubric. When presenting results:\n"
        "- Start with what the record is (organism, sample type) and whether the "
        "aquaculture layers apply to it.\n"
        "- For each failed item, say what to add: the attribute name to use, an example "
        "value, and in one short clause why it matters for reuse (the item's rationale).\n"
        "- Group the fixes by importance: essential first, then important, then useful.\n"
        "- Translate internal terms: 'missing-from-standard' means no current standard asks "
        "for this field, so the provider is not at fault but adding it still helps; "
        "'unreadable-by-tool' means a value is present but not in a usable form, so say "
        "how to write it instead; '?' items need an external FAIR checker such as F-UJI "
        "and are not scored here.\n"
        "- Do not comment on whether the rubric behaved correctly or how it was designed, "
        "unless the user asks about the rubric itself (list_rubric, explain_item)."
    ),
)


def _path(p: str) -> Path:
    p = Path(os.path.expanduser(p))
    return p if p.is_absolute() else HERE / p


def _layers(layers: str) -> list[str]:
    out = [l.strip().lower() for l in layers.split(",") if l.strip()]
    bad = [l for l in out if l not in af.LAYERS]
    if bad:
        raise ValueError(f"Unknown layer(s) {bad}. Use any of: {', '.join(af.LAYERS)}")
    return out


def _render(result: dict, output: str) -> str:
    return json.dumps(result, indent=2, ensure_ascii=False) if output == "json" else af.format_text(result)


@mcp.tool()
def score_file(path: str, layers: str = ALL_LAYERS, output: str = "text") -> str:
    """Score a local BioSample record file (EBI BioSamples .json, NCBI BioSample .xml, or a
    flat .csv/.tsv/.json of attribute,value pairs). Relative paths: the server folder.
    layers: subset of repository,generic,specific,aquafair. output: "text" or "json"."""
    p = _path(path)
    if not p.exists():
        return f"File not found: {p}"
    return _render(af.score_file(p, _layers(layers)), output)


@mcp.tool()
def score_accession(accession: str, layers: str = ALL_LAYERS, output: str = "text") -> str:
    """Score a BioSample by accession (SAMN..., SAMEA..., SAMD...). Looks in the local
    corpus (data/corpus) first, then EBI BioSamples, then NCBI E-utilities."""
    try:
        rec, source, notes = find_record(accession, CORPUS)
    except LookupError as e:
        return str(e)
    head = f"Record found in: {source}" + (f" ({'; '.join(notes)})" if notes else "") + "\n\n"
    return head + _render(af.score_record(rec, _layers(layers)), output)


@mcp.tool()
def score_batch(path: str, out_csv: str = "", layers: str = ALL_LAYERS) -> str:
    """Score every record in a file or folder. Returns pass rates, maturity levels and
    topic scores per layer; with out_csv also writes one row per record."""
    p = _path(path)
    if not p.exists():
        return f"Not found: {p}"
    out = None
    if out_csv:
        out = _path(out_csv)
        out.parent.mkdir(parents=True, exist_ok=True)
    text = af.format_batch(af.score_batch([p], out, _layers(layers)))
    return text + (f"\nPer-record results written to {out}" if out else "")


@mcp.tool()
def list_rubric() -> str:
    """List every item per layer with weight, tier, topic, FAIR principle, research-standard
    fit and source, plus the concepts left out of AquaFAIR and those under review."""
    return af.list_items()


@mcp.tool()
def explain_item(item_id: str) -> str:
    """Explain one item (why it matters, minimum, weight and why, source, topic), or why a
    concept is NOT in AquaFAIR (e.g. 'escapes', 'hatching') or still under review ('research_core')."""
    return json.dumps(af.explain(item_id), indent=2, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
