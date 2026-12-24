"""The AquaFAIR rubric: what is scored.
"""

from __future__ import annotations

from typing import Optional

from . import aquafair, generic, specific
from .common import FIT_FAILURE_CLASS, TIERS, TOPICS, Item
from .decisions import EXCLUDED, PENDING

"Claude Version tracking fo fine tuning"
RUBRIC_VERSION = "3.4.0"  # 3.4.0 (2026-12-16): Layer 2 formal rule applied completely: collection method /
#   protocol (important: FAANG mandatory), sample amount and parentage (useful) added; concepts that cannot
#   apply to a fish (gravidity, gestation) left out with that reason. specimen_weight (the weight of the
#   sample) no longer counts as body weight (no pass count changes). MINOR: Layer 2 baseline changes,
#   Layers 1 and 3 scores unchanged.
# 3.3.0 (2026-12-16): Layer 1 split by who provides the information, built on
#   the FAIRsFAIR metrics v0.8 as F-UJI implements them: Layer 1a "repository" (identifier, core citation
#   metadata F2-01M-2, indexing, protocol, provenance elements R1.2-01M-1) and Layer 1b "generic" (core
#   descriptive metadata F2-01M-3 = informative title + summary + keywords, vocabularies, links, licence,
#   declared standard). F2 no longer uses the own threshold of 10 attributes; NCBI default titles count as
#   missing; links include data archive IDs (SRA, GEO); a missing licence or keyword element is
#   missing-from-standard (no BioSample element). Tiers follow the RDA priorities (R1.1 essential).
#   MINOR for the AquaFAIR rubric (Layers 2 and 3 unchanged); Layer 1 scores not comparable.
# 3.2.2 (2026-12-16): audit fixes, wording only: hatchery label "Hatchery / provider"
#   (as in the thesis); strain minimum names ploidy words; sources completed (strain ISO FBR207, diet ISO
#   FFF317, F2 threshold) and an unverified strain source removed; vaccination reason; Layer 2 weight
#   reasons state the formal rule. PATCH: scores unchanged.
# 3.2.1 (2026-12-16): lot quantity excluded (was pending); only the research
#   core remains under review. PATCH: explanations only, scores unchanged.
# 3.2.0 (2026-12-16): Layer 2 rebuilt on a formal rule: the concepts that both
#   MIxS (core + Host-associated) and FAANG (organism + specimen + teleost) define for a fish sample, 14 items;
#   tier by how many standards require the concept (both / one / neither). Removed: lat_lon, three ENVO terms,
#   dissolved oxygen, pH, capture status. Added: body weight, body length, feeding, health status, strain.
#   Layer 1 and Layer 3 unchanged. MINOR for the AquaFAIR rubric (Layer 3 untouched); Layer 2 scores not
#   comparable with earlier versions.
# 3.1.0 (2026-12-16): pending concepts decided: depth, specimen collection
#   protocol, sample type, fallowing dates excluded; farm operator folded into farm site (aliases
#   farm_operator, farm_company, farm_owner); viral load folded into parasite load (aliases viral_load,
#   pathogen_load ...); body-size split deferred to precision scoring. Pending: research core, lot quantity.
#   Explanation texts aligned with the thesis. MINOR: aliases widened, pass counts unchanged.
# 3.0.0 (2026-12-16): two fields added (22 -> 24), both important:
#   genetic_type (stock ploidy and sex composition; ISO 12877 FBR206) and age_hatch_date (age, or the
#   fertilisation or hatching date; ISO 12877 FBR205 / FHA304, FAANG time_post_fertilisation). Values that
#   state only a ploidy ('Triploid') no longer pass strain. Age leaves the excluded concepts and time
#   post-fertilisation the pending ones. MAJOR: fields added, scores not comparable with 2.x.
# 2.3.0 (2026-12-16): dissolved oxygen and feeding regime useful -> important
#   (weight 1 -> 2), sourced from two meta-analyses of public salmonid data (Cao et al. 2024 p. 1614;
#   Bell et al. 2024 p. 4). MINOR: weights change, fields and minimums unchanged.
# 2.2.0 (2026-12-15): water phase also read from ENVO environment terms
#   (env_broad_scale, env_local_scale, env_medium) when they name fresh, brackish or sea water (manual
#   field check of 50 records). MINOR: borrowed values widened.
# 2.1.2: 2.1.2 (2026-12-15): research-standard fit corrected after checking MIxS 7.0.1 and
#   the FAANG teleost rulesets: parasite load none -> partial (MIxS host_symbiont); water temperature, salinity,
#   dissolved oxygen and health status partial -> full (FAANG teleost / organism terms). Only the failure class
#   of parasite load changes; scores unchanged.
# 2.1.1 (2026-12-15): Layer 1 IDs aligned with F-UJI metric v0.8 output; ASC sources
#   checked against ASC Salmon and Cod Standard v1.5 (ASC-STD-010, 13 Oct 2025). Scores unchanged.
# 2.1.0 (2026-12-08): project checklists no longer pass R1.3

REPOSITORY_ITEMS: list[Item] = generic.REPOSITORY_ITEMS
GENERIC_ITEMS: list[Item] = generic.GENERIC_ITEMS
SPECIFIC_ITEMS: list[Item] = specific.ITEMS
AQUAFAIR_ITEMS: list[Item] = aquafair.ITEMS

LAYERS: dict[str, list[Item]] = {
    "repository": REPOSITORY_ITEMS,
    "generic": GENERIC_ITEMS,
    "specific": SPECIFIC_ITEMS,
    "aquafair": AQUAFAIR_ITEMS,
}


def all_items() -> list[Item]:
    return [i for items in LAYERS.values() for i in items]


def find_item(item_id: str, layer: Optional[str] = None) -> Optional[Item]:
    key = item_id.strip().lower()
    for lname, items in LAYERS.items():
        if layer and lname != layer:
            continue
        for i in items:
            if i.id.lower() == key:
                return i
    return None


__all__ = ["RUBRIC_VERSION", "LAYERS", "REPOSITORY_ITEMS", "GENERIC_ITEMS", "SPECIFIC_ITEMS", "AQUAFAIR_ITEMS",
           "EXCLUDED", "PENDING", "TIERS", "TOPICS", "FIT_FAILURE_CLASS", "Item",
           "all_items", "find_item"]
