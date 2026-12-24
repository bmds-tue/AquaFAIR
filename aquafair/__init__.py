"""AquaFAIR:
    model.py        data types and constants
    loaders.py      read EBI JSON, NCBI XML, flat files
    validators.py   value checks (dates, numbers + units, mortality, ...)
    rubric/         WHAT is scored: one entry per field with its full decision record
    weights.py      how much each item counts; gates; maturity levels
    scoring.py      HOW it is scored: the engine
    report.py       text output, rubric listing, explanations

The command line: aquafair_score.py
MCP server: server.py   only call!!!
"""

from .loaders import iter_records, load_file
from .report import alias_coverage, explain, format_batch, format_text, list_items
from .rubric import EXCLUDED, LAYERS, PENDING, RUBRIC_VERSION, all_items, find_item
from .scoring import score_batch, score_file, score_record
from .weights import load_weights

__all__ = ["RUBRIC_VERSION", "LAYERS", "EXCLUDED", "PENDING", "all_items", "find_item",
           "load_file", "iter_records", "score_record", "score_file", "score_batch",
           "load_weights", "format_text", "format_batch", "list_items", "explain", "alias_coverage"]
