"""Weighting logic:
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

from .model import FAIL, PASS
from .rubric.common import TIERS, Item
USE_TIER_WEIGHTS = True
TIER_WEIGHTS = {"essential": 3.0, "important": 2.0, "useful": 1.0}
TIER_REASONS = {
    "essential": "needed to interpret the sample at all; a record without it cannot be reused",
    "important": "needed for most reuse questions (growth, health, environment)",
    "useful": "adds context for specific reuse questions",
}
DEFAULT_WEIGHT = 1.0

RUBRIC_WEIGHTS: dict[str, tuple[float, str]] = {}
WEIGHTS: dict[str, float] = {}

# Gates per layer: item id -> reason
GATES: dict[str, dict[str, str]] = {
    "aquafair": {"species": "Without a valid species nothing else in the record can be "
                            "interpreted (decided 2026-11-27)."},
}


def weight_of(item: Item) -> float:
    if item.id in WEIGHTS:
        return WEIGHTS[item.id]
    if item.id in RUBRIC_WEIGHTS:
        return RUBRIC_WEIGHTS[item.id][0]
    if USE_TIER_WEIGHTS:
        return TIER_WEIGHTS.get(item.tier, DEFAULT_WEIGHT)
    return DEFAULT_WEIGHT

LAYER1_TIER_REASONS = {
    "essential": "the RDA FAIR Data Maturity Model rates the corresponding indicator essential",
    "important": "the RDA FAIR Data Maturity Model rates the corresponding indicator important",
    "useful": "the RDA FAIR Data Maturity Model rates the corresponding indicator useful",
}
LAYER2_TIER_REASONS = {
    "essential": "required by both MIxS and FAANG",
    "important": "required by one of MIxS and FAANG",
    "useful": "defined by both MIxS and FAANG, required by neither",
}


def weight_reason(item: Item) -> str:
    if item.id in WEIGHTS:
        return "user override (weights file)"
    if item.id in RUBRIC_WEIGHTS:
        return RUBRIC_WEIGHTS[item.id][1]
    if USE_TIER_WEIGHTS:
        reasons = (LAYER2_TIER_REASONS if item.layer == "specific"
                   else LAYER1_TIER_REASONS if item.layer in ("repository", "generic") else TIER_REASONS)
        return f"tier {item.tier}: {reasons.get(item.tier, '')}"
    return "equal weights"


def load_weights(path: str | Path) -> None:
    for k, v in json.loads(Path(path).read_text()).items():
        WEIGHTS[k] = float(v)


@contextmanager
def use_scheme(scheme: str):
    global USE_TIER_WEIGHTS
    saved_flag, saved_user = USE_TIER_WEIGHTS, dict(WEIGHTS)
    USE_TIER_WEIGHTS = scheme == "tier"
    WEIGHTS.clear()
    try:
        yield
    finally:
        USE_TIER_WEIGHTS = saved_flag
        WEIGHTS.clear()
        WEIGHTS.update(saved_user)


def failed_gates(layer: str, statuses: dict[str, str]) -> list[str]:
    return [g for g in GATES.get(layer, {}) if statuses.get(g) not in (None, PASS)]


def maturity_level(tier_status: list[tuple[str, str]]) -> int:
    level = 0
    for tier in TIERS:
        if any(t == tier and s == FAIL for t, s in tier_status):
            break
        level += 1
    return level
