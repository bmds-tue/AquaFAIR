"""Layer 1: generic FAIR checks, built on the FAIRsFAIR metrics v0.8 as F-UJI implements
them (fuji_server/yaml/metrics_v0.8.yaml; F-UJI 4.0.1). Split by who provides the information
(rubric 3.3.0):
"""

from __future__ import annotations

import re

from ..model import (FAIL, MISSING_FROM_RECORD, MISSING_FROM_STANDARD, NEEDS_TOOL, PASS,
                     UNREADABLE_BY_TOOL, Outcome, Record, is_placeholder)
from ..validators import ONTOLOGY_RE
from .common import Item, check

ACCESSION_RE = re.compile(r"^(SAM[NEAD][A-Z]?\d+|ERS\d+|SRS\d+|DRS\d+)$")


def _g_identifier(r: Record) -> Outcome:
    if r.accession and ACCESSION_RE.match(r.accession):
        return Outcome(PASS, f"{r.accession} is a BioSample accession", value=r.accession)
    if r.accession:
        return Outcome(FAIL, f"'{r.accession}' is not a known accession pattern", UNREADABLE_BY_TOOL)
    return Outcome(FAIL, "no accession in record", MISSING_FROM_RECORD)


DEFAULT_TITLE_PREFIXES = ("", "model organism or animal ", "mimarks specimen ", "mimarks survey related ",
                          "migs eukaryotic ", "migs bacteria ", "migs virus ", "mims environmental/metagenome ",
                          "generic ", "invertebrate ", "plant ", "microbe ", "human ")


def is_default_title(title: str, organism: str | None) -> bool:
    t = " ".join(title.lower().split())
    org = (organism or "").lower()
    return any(t == f"{p}sample from {org}" for p in DEFAULT_TITLE_PREFIXES) if org else \
        bool(re.fullmatch(r"(.+ )?sample from .+", t)) and t.startswith(tuple(p for p in DEFAULT_TITLE_PREFIXES if p) + ("sample from",))


def _g_citation(r: Record) -> Outcome:
    """F2-01M-2: core data citation metadata (creator, title, identifier, publication date,
    publisher, object type). Publisher and object type are the repository and 'sample' by
    definition of a BioSample record; the creator is the submitting institution (an
    additional contact person is noted, never required; decided 2026-12-16)."""
    have = {"identifier": bool(r.accession), "creator (institution)": bool(r.owner),
            "title": bool(r.title), "publication date": bool(r.release_date)}
    missing = [k for k, ok in have.items() if not ok]
    who = r.owner or ""
    if r.contact:
        who += f"; contact {r.contact}"
    if not missing:
        return Outcome(PASS, f"creator {who}; title, identifier, publication date given; "
                             "publisher and object type by the repository")
    return Outcome(FAIL, "missing: " + ", ".join(missing), MISSING_FROM_RECORD)


def _g_descriptive(r: Record) -> Outcome:
    title_ok = bool(r.title) and not is_default_title(r.title, r.organism)
    desc_ok = bool(r.description) and not is_placeholder(r.description)
    kw_ok = bool(r.keywords) and not is_placeholder(r.keywords)
    parts = [f"title {'informative' if title_ok else ('NCBI default' if r.title else 'missing')}",
             f"summary {'given' if desc_ok else 'missing'}",
             f"keywords {'given' if kw_ok else 'missing (no BioSample element)'}"]
    detail = "; ".join(parts)
    if title_ok and desc_ok and kw_ok:
        return Outcome(PASS, detail)
    if title_ok and desc_ok:
        return Outcome(FAIL, detail, MISSING_FROM_STANDARD)
    return Outcome(FAIL, detail, MISSING_FROM_RECORD)


def _g_vocab(r: Record) -> Outcome:
    total = with_terms = 0
    for v in r.submitted_values():                  # each attribute once (2026-12-01)
        if is_placeholder(v.text):
            continue
        total += 1
        if v.ontology_terms or ONTOLOGY_RE.search(v.text):
            with_terms += 1
    share = with_terms / total if total else 0
    detail = f"{with_terms}/{total} values carry an ontology term ({share:.0%})"
    return Outcome(PASS if with_terms >= 1 else FAIL, detail,
                   None if with_terms else MISSING_FROM_RECORD)


def _g_links(r: Record) -> Outcome:
    if r.links:
        return Outcome(PASS, f"{len(r.links)} link(s): {', '.join(r.links[:3])}")
    return Outcome(FAIL, "no link to BioProject, sequence data (SRA, GEO) or other record",
                   MISSING_FROM_RECORD)


def _g_license(r: Record) -> Outcome:
    if r.license and not is_placeholder(r.license):
        return Outcome(PASS, r.license, value=r.license)
    # BioSample has no licence element and NCBI no licence attribute (attribute list checked
    # 2026-12-16), so a missing licence is a gap of the repository format (3.3.0).
    return Outcome(FAIL, "no licence or usage condition (BioSample has no licence element)",
                   MISSING_FROM_STANDARD)


def _g_provenance(r: Record) -> Outcome:
    have = [n for n, v in [("creator (institution)", r.owner), ("publication date", r.release_date),
                            ("modified date", r.update_date)] if v]
    if have:
        return Outcome(PASS, "PROV-DC elements: " + ", ".join(have))
    return Outcome(FAIL, "no PROV-DC element (creator, publication or modified date)", MISSING_FROM_RECORD)


GENERIC_PACKAGE_RE = re.compile(r"generic|model[ .]organism|^sample$|^ena default|^erc000011(:|$)", re.I)

PROJECT_CHECKLISTS = {"ERC000052": "HoloFood checklist (EU project; reuses MIxS host-associated "
                                   "terms, but project-bound)"}


def _g_standard(r: Record) -> Outcome:
    """R1.3: the record declares a community standard. Checks the NCBI package and, for
    ENA-mirrored records, the ENA checklist; the more specific one counts."""
    declared = []
    if r.package:
        declared.append(r.package.strip())
    _, ena = r.get(["ena_checklist", "checklist"])
    if ena and not is_placeholder(ena.text) and ena.text.strip() not in declared:
        declared.append(ena.text.strip())
    if not declared:
        return Outcome(FAIL, "no package or checklist declared", MISSING_FROM_RECORD)
    specific = [d for d in declared if not GENERIC_PACKAGE_RE.search(d)]
    if not specific:
        return Outcome(FAIL, "only generic: " + ", ".join(declared), MISSING_FROM_RECORD,
                       value=declared[0])
    d = specific[0]
    note = PROJECT_CHECKLISTS.get(d.split(":")[0].upper())
    if note:
        return Outcome(FAIL, f"{d}: project checklist, not a community standard ({note})",
                       MISSING_FROM_RECORD, value=d)
    return Outcome(PASS, d, value=d)


def _needs_fuji(label: str):
    return lambda r: Outcome(NEEDS_TOOL, f"{label}: needs an external FAIR checker such as F-UJI; not scored here", UNREADABLE_BY_TOOL)


SRC = "FAIRsFAIR metrics v0.8 (Huber 2025) as implemented in F-UJI 4.0.1, fuji_server/yaml/metrics_v0.8.yaml"

REPOSITORY_ITEMS: list[Item] = [
    check("FsF-F1-02MD", "Persistent, unique identifier", "F1",
          "Without a stable ID nobody can cite the sample or link data back to it.",
          _g_identifier, tier="essential", layer="repository", topic="findable",
          source=f"{SRC}: FsF-F1-02MD (a persistent identifier is also globally unique, FsF-F1-01MD); "
                 "RDA-F1-01M essential; assigned by the repository"),
    check("FsF-F2-01M-2", "Core citation metadata", "F2",
          "Creator, title, identifier, publication date, publisher and object type let the sample be cited and found.",
          _g_citation, tier="essential", layer="repository", topic="findable",
          source=f"{SRC}: test FsF-F2-01M-2 (all of creator, title, object_identifier, publication_date, "
                 "publisher, object_type); RDA-F2-01M essential; supplied by the repository (creator = "
                 "submitting institution)"),
    check("FsF-F4-01M", "Metadata is indexed / searchable", "F4",
          "Records that search engines and catalogues do not harvest are not findable.",
          _needs_fuji("F4"), tier="essential", layer="repository", topic="findable",
          source=f"{SRC}: FsF-F4-01M; RDA-F4-01M essential (only assessable by F-UJI)"),
    check("FsF-A1.1-01MD", "Retrievable via standard protocol", "A1.1",
          "A record must be retrievable by machines over a standard protocol.",
          _needs_fuji("A1.1"), tier="essential", layer="repository", topic="accessible",
          source=f"{SRC}: FsF-A1.1-01MD (retrievability itself is FsF-A1-02MD); RDA-A1.1-01M essential "
                 "(only assessable by F-UJI)"),
    check("FsF-R1.2-01M-1", "Provenance elements (who, when)", "R1.2",
          "Who submitted the sample and when tells a reuser where it comes from.",
          _g_provenance, tier="important", layer="repository", topic="reusable",
          source=f"{SRC}: test FsF-R1.2-01M-1 (any element mapped to PROV via PROV-DC); RDA-R1.2-01M "
                 "important; supplied by the repository"),
]

GENERIC_ITEMS: list[Item] = [
    check("FsF-F2-01M-3", "Core descriptive metadata", "F2",
          "An informative title, a summary and keywords let a reuser find the sample by its content.",
          _g_descriptive, tier="essential", layer="generic", topic="findable",
          source=f"{SRC}: test FsF-F2-01M-3 (citation metadata plus summary and keywords, all required); "
                 "RDA-F2-01M essential. An NCBI default title ('<package> sample from <organism>') counts "
                 "as missing (own decision)"),
    check("FsF-I2-01M", "Uses FAIR vocabularies / ontologies", "I2",
          "Free text cannot be joined across datasets; ontology terms can.",
          _g_vocab, layer="generic", topic="interoperable",
          source=f"{SRC}: FsF-I2-01M; RDA-I2-01M important"),
    check("FsF-I3-01M", "Qualified links to related records", "I3",
          "Links to the project and to the sequence data connect the sample to its data and context.",
          _g_links, layer="generic", topic="interoperable",
          source=f"{SRC}: FsF-I3-01M; RDA-I3-01M important; BioProject links and data archive IDs (SRA, GEO, EST, GSS)"),
    check("FsF-R1.1-01M", "Licence / usage conditions", "R1.1",
          "Reusers need to know if they are allowed to reuse the data.",
          _g_license, tier="essential", layer="generic", topic="reusable",
          source=f"{SRC}: FsF-R1.1-01M (licence in an appropriate metadata element); RDA-R1.1-01M essential"),
    check("FsF-R1.3-01M", "Community standard declared", "R1.3",
          "A declared checklist tells a reuser which fields to expect and how they are defined.",
          _g_standard, tier="essential", layer="generic", topic="reusable",
          source=f"{SRC}: FsF-R1.3-01M; RDA-R1.3-01M essential"),
]

ITEMS: list[Item] = REPOSITORY_ITEMS + GENERIC_ITEMS
