"""Building blocks of the rubric: the Item type, the field() and check() builders,
Draft MD
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from ..model import (FAIL, MISSING_FROM_RECORD, MISSING_FROM_STANDARD, NA, PASS,
                     UNREADABLE_BY_TOOL, Outcome, Record, is_placeholder)
from ..validators import Validator, v_present

TIERS = ("essential", "important", "useful")

TOPICS = {
    # Layer 3 (and Layer 2 where the same idea applies)
    "identity": "What, where and when: species, location, sampling date, origin",
    "farm_structure": "Where the fish was held: site, unit, system, cohort, hatchery, stocking",
    "husbandry": "How the fish was raised: diet, feeding, density, strain, size",
    "environment": "Water conditions: temperature, salinity, oxygen",
    "health": "Population and animal health: mortality, parasites, health status, treatments",
    "organism": "Research description of the animal: life stage, age, sex, tissue, health status",
    # Layer 1: the four FAIR letters
    "findable": "FAIR F", "accessible": "FAIR A", "interoperable": "FAIR I", "reusable": "FAIR R",
}

FIT_FAILURE_CLASS = {
    "full": MISSING_FROM_RECORD,
    "partial": MISSING_FROM_RECORD,
    "none": MISSING_FROM_STANDARD,
}


@dataclass
class Item:
    """One rubric item and its full decision record."""
    id: str
    label: str
    layer: str                       # generic | specific | aquafair
    principle: str                   # FAIR principle it supports (F1, I2, R1.3 ...)
    tier: str                        # essential | important | useful
    rationale: str                   # why it matters for reuse
    evaluate: Callable[[Record], Outcome]
    standards: tuple[str, ...] = ()  # research standards that have a term for it
    conditional: bool = False        # only applies to some records
    aliases: tuple[str, ...] = ()    # attribute names that count for this field
    source: str = ""                 # where the requirement comes from (crosswalk / literature)
    fit: str = "none"                # research-standard fit: full | partial | none
    topic: str = ""                  # interpretation group (TOPICS)
    open_point: str = ""             # unresolved question about this item, if an
    minimum: str = ""
    examples: Optional[dict] = None

    def __post_init__(self):
        assert self.tier in TIERS, f"{self.id}: unknown tier {self.tier}"
        assert not self.topic or self.topic in TOPICS, f"{self.id}: unknown topic {self.topic}"
        assert self.fit in FIT_FAILURE_CLASS, f"{self.id}: unknown fit {self.fit}"


def field(id, label, layer, principle, aliases, rationale, *,
          validator: Validator = v_present, standards=(), tier="important",
          applies: Optional[Callable[[Record], bool]] = None,
          fit: Optional[str] = None, topic: str = "", source: str = "",
          open_point: str = "", minimum: str = "", examples: Optional[dict] = None,
          empty_values: tuple[str, ...] = (),
          borrowed: Optional[dict[str, Callable[[str], bool]]] = None) -> Item:

    fit = fit or ("full" if standards else "none")
    empty = {e.strip().lower() for e in empty_values}

    def is_empty(text: str) -> bool:

        return is_placeholder(text) or text.strip().lower() in empty

    def evaluate(r: Record) -> Outcome:
        if applies is not None and not applies(r):
            return Outcome(NA, "condition for this field not met")
        found = [(n, v) for n, v in r.candidates(aliases, borrowed) if not is_empty(v.text)]
        if not found:
            name, val = r.get(aliases)
            note = f"placeholder '{val.text}'" if val is not None else "not in record"
            return Outcome(FAIL, note, FIT_FAILURE_CLASS[fit], name, val.text if val else None)

        first_fail = None
        for name, val in found:
            ok, note = validator(val, r)
            if ok is True:
                return Outcome(PASS, note, None, name, val.text)
            if first_fail is None:
                cls = UNREADABLE_BY_TOOL if ok is None else MISSING_FROM_RECORD
                first_fail = Outcome(FAIL, note, cls, name, val.text)
        return first_fail

    return Item(id, label, layer, principle, tier, rationale, evaluate, tuple(standards),
                conditional=applies is not None, aliases=tuple(aliases), source=source,
                fit=fit, topic=topic, open_point=open_point, minimum=minimum,
                examples=examples)


def check(id, label, principle, rationale, fn: Callable[[Record], Outcome], *,
          tier="important", topic: str = "", source: str = "", layer: str = "generic") -> Item:
    return Item(id, label, layer, principle, tier, rationale, fn, topic=topic, source=source)
