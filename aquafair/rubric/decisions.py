"""Decision log for concepts that are NOT scored.

EXCLUDED  concepts left out of AquaFAIR, each with its reason
PENDING   concepts under review: neither scored nor excluded yet

The MCP tool explain_item and --list-items read these, so "why isn't X in
AquaFAIR?" always has an answer."""

from __future__ import annotations

EXCLUDED: dict[str, str] = {
    "life_stage": "Sample description: the farm records the stage more precisely as water phase, "
                  "stocking date, cohort, body size and age or hatching date (AquaFAIR fields); ISO 12877 "
                  "also has the smoltification status (FHA305, p. 21). Scored as the MIxS/FAANG term in Layer 2.",
    "photoperiod": "Rearing condition that FAANG requires for teleosts; neither ISO 12877 nor the ASC "
                   "standard records it, so the production side is not shown. Not scored.",
    "euthanasia": "Sample handling, known to whoever takes the sample; for fish sampled at harvest "
                  "ISO 12877 records the killing method (FPR316, p. 34). FAANG term, not scored.",
    "sex": "Determined per fish when it is sampled; salmon are commonly farmed as mixed-sex stock "
           "(Leclercq et al. 2010). The sex composition and ploidy of a stock is counted for the stock "
           "genetic type (ISO 12877 FBR206). Individual sex is scored in Layer 2.",
    "tissue": "Describes the sample; known to whoever takes it, also on the farm, and not held in the "
              "farm's production records (ISO 12877 has no such element). Scored in Layer 2.",
    # decided 2026-12-16 (Mike): pending concepts resolved
    "depth": "MIxS Water (mandatory): sampling depth. Too specific for a minimum standard; it describes "
             "the sampling, not the production context (decided 2026-12-16).",
    "specimen_collection_protocol": "FAANG specimen (mandatory): how the sample was taken. Sample "
                                    "description, treated like tissue (decided 2026-12-16); scored in "
                                    "Layer 2 as collection method, which MIxS also defines (3.4.0).",
    "material": "FAANG material / NCBI sample type (specimen, pool, cell culture): sample description, "
                "treated like tissue (decided 2026-12-16).",
    "organization": "GDST farm operator: covered by farm / site identity, which accepts the operator's "
                    "name (decided 2026-12-16).",
    "fallowing_dates": "ASC 3.1.1: farm-specific; not needed by either side to interpret a sample, and "
                       "the stocking date marks the start of a cycle (decided 2026-12-16).",
    "viral_load": "Under review: read as parasite load for now, because records give parasites and viruses separately; "
                  "most samples have a load of zero for one of them, so it may become its own conditional field.",
    "lot_quantity": "GDST Weight / Quantity: the traded amount in kg or tonnes, not the number of fish "
                    "(GDST 1.2 p. 25). Hard to record and measure consistently, it neither bridges research "
                    "and production nor adds to the reuse of a public sample; the population size that "
                    "mortality counts need is part of the mortality minimum, and biomass is covered by "
                    "stocking density. Relevant for internal company data only (decided 2026-12-16).",
    "body_size_split": "Splitting body size into mass and length is a refinement for precision scoring; "
                       "the Layer 3 minimum (any weight or length) is already met by either (decided 2026-12-16).",
    "vaccination": "Covered as a type of treatment (ASC v1.5 8.12 records vaccination); decided 2026-11-19.",
    "gonad_type": "Research-only (FAANG teleost, mandatory): part of the sex / maturity concept; "
                  "kept as the FAANG term, not scored. Research-core question pending (see PENDING).",
    "maturity_state": "Research-only (FAANG teleost, mandatory): part of the sex / maturity concept; "
                      "kept as the FAANG term, not scored. Research-core question pending (see PENDING).",
    "hatching": "FAANG teleost (mandatory), pre- or post-hatching: always 'post' for farmed fish, so it "
                "carries no information for aquaculture reuse.",
    "reproductive_strategy": "FAANG teleost (mandatory), gonochoric / hermaphrodite: a property of the "
                             "species, not of the sample; derivable from the taxon.",
    "seq_meth": "MIxS MIMS (mandatory), sequencing method: run / experiment metadata, outside the sample "
                "scope.",
    "record_identifiers": "material, project, project_name, samp_name, derived_from (FAANG / MIxS "
                          "mandatory): identify and link the record, not the fish; covered by Layer 1 "
                          "(identifier, links).",
    "production_unit_id": "Removed 2026-12-01 (was crosswalk #4, 5 Nov): farm / site identity already "
                          "carries what a reuser needs, and internal unit IDs (cage, tank, pen) can be "
                          "sensitive for producers. In the corpus no record gave a unit together with a "
                          "site. A site given with its unit (e.g. 'LetSea Tank: Tiger') is to score higher "
                          "for farm / site identity in fine scoring.",
    "mixs_lot_number": "MIxS Food extensions lot_number (considered 2026-12-15): identifies a manufactured food "
                       "product, not a group of live fish, so it does not count for batch / cohort.",
    "mixs_animal_group_size": "MIxS Food-animal animal_group_size (considered 2026-12-15): number of animals kept "
                              "together, not a density; no AquaFAIR concept needs it.",
    "escapes": "Production-only (ASC 3.4): not needed to interpret a sample.",
    "certification": "Production-only (GDST, chain of custody, welfare policy): not needed to interpret a "
                     "sample.",
    "product_form": "Production-only (post-harvest processing): outside the sample scope.",
    "farm_environmental_impact": "ASC v1.5 Criterion 2.1 benthic indices (Appendix I-1), redox / sulfide, nutrients, BOD, energy, "
                                 "GHG, copper, wildlife interactions: measure the farm's impact on its "
                                 "environment, not the sampled fish.",
}
PENDING: dict[str, str] = {
    "research_core": "Should AquaFAIR reuse the FAANG-mandatory research fields (tissue, sex, life stage, "
                     "gonad type, maturity, photoperiod, euthanasia) unchanged, although they fail the "
                     "production side of the two-sided test? Provisional answer (2026-12-16): no; those that "
                     "describe the fish are scored in Layer 2.",
}
