"""Core data types and constants shared by every part of the scorer.

Nothing in here knows about specific fields or weights."""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field
from typing import Callable, Optional

# Item statuses
PASS, FAIL, NA, NEEDS_TOOL = "pass", "fail", "not_applicable", "needs_tool"

# Failure classes:
MISSING_FROM_RECORD = "missing-from-record"
MISSING_FROM_STANDARD = "missing-from-standard"
UNREADABLE_BY_TOOL = "unreadable-by-tool"

# Values that are pointless... Placeholders
PLACEHOLDERS = {
    "", "-", "--", ".", "na", "n/a", "n.a.", "nan", "none", "null", "unknown",
    "missing", "not collected", "not applicable", "not provided", "not available",
    "not recorded", "not determined", "restricted access", "unspecified",
    "missing: not collected", "missing: not provided", "missing: not applicable",
    "missing: restricted access", "missing: control sample",
    "missing: sample group", "missing: synthetic construct",
    "missing: lab stock", "missing: third party data",
}


@dataclass
class Value:
    text: str
    unit: Optional[str] = None
    ontology_terms: list[str] = dc_field(default_factory=list)
    injected: bool = False


@dataclass
class Record:
    accession: Optional[str]
    source_format: str
    attributes: dict[str, list[Value]]          # keys are normalised attribute names
    original_names: dict[str, str]              # normalised -> name as written in the record
    organism: Optional[str] = None
    taxid: Optional[str] = None
    package: Optional[str] = None               # NCBI package / EBI checklist
    owner: Optional[str] = None
    release_date: Optional[str] = None
    update_date: Optional[str] = None
    license: Optional[str] = None
    title: Optional[str] = None                 # sample title (NCBI Description/Title)
    description: Optional[str] = None           # free-text summary (NCBI Description/Comment)
    contact: Optional[str] = None               # contact person, if the repository shows one
    keywords: Optional[str] = None              # no BioSample element; only a free attribute
    links: list[str] = dc_field(default_factory=list)   # BioProject, SRA, external refs

    def get(self, aliases: list[str]) -> tuple[Optional[str], Optional[Value]]:
        fallback: tuple[Optional[str], Optional[Value]] = (None, None)
        for a in aliases:
            key = norm(a)
            for val in self.attributes.get(key, []):
                name = self.original_names.get(key, key)
                if not is_placeholder(val.text):
                    return name, val
                if fallback[1] is None:
                    fallback = (name, val)
        return fallback


    def submitted_values(self) -> list[Value]:
        seen, out = set(), []
        for vs in self.attributes.values():
            for v in vs:
                if v.injected or id(v) in seen:
                    continue
                seen.add(id(v))
                out.append(v)
        return out

    def candidates(self, aliases: list[str],
                   borrowed: Optional[dict[str, "Callable[[str], bool]"]] = None
                   ) -> list[tuple[str, Value]]:
        out = []
        for a in aliases:
            key = norm(a)
            for val in self.attributes.get(key, []):
                if not is_placeholder(val.text):
                    out.append((self.original_names.get(key, key), val))
        for a, accepts in (borrowed or {}).items():
            key = norm(a)
            for val in self.attributes.get(key, []):
                if not is_placeholder(val.text) and accepts(val.text):
                    out.append((self.original_names.get(key, key), val))
        return out


def norm(name: str) -> str:
    """'Geographic Location (Country)' -> 'geographic_location_country'"""
    name = name.strip().lower()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def is_placeholder(text: Optional[str]) -> bool:
    return text is None or text.strip().lower() in PLACEHOLDERS



@dataclass
class Outcome:
    status: str
    detail: str = ""
    failure_class: Optional[str] = None
    matched_attribute: Optional[str] = None
    value: Optional[str] = None
