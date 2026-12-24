"""Layer 3: the AquaFAIR fields.
Version 3.4.0 RELEASE
MD
"""
from __future__ import annotations

from typing import Optional

from ..model import Record, is_placeholder
from ..validators import (GENETIC_TYPE_BORROWED, v_age, v_genetic_type,
                          ORIGIN_BORROWED, WATER_PHASE_BORROWED, SAMPLING_DATE_ALIASES,
                          ORIGIN_ALIASES, PRODUCTION_SYSTEM_ALIASES, PRODUCTION_SYSTEMS,
                          SITE_ALIASES, v_date, v_measured, v_mortality, v_origin, v_parasite,
                          v_present, v_stocking_date, v_strain, v_taxon, v_treatment,
                          v_vocab, v_water_phase)
from .common import Item, field



def origin_of(r: Record) -> Optional[str]:
    """First interpretable origin among all values, so the condition always agrees
    with the origin field which also checks every value """ #fixed 2026-12-01-USA
    for _, v in r.candidates(ORIGIN_ALIASES, ORIGIN_BORROWED):
        ok, note = v_origin(v, r)
        if ok:
            return note.split("-> ")[1]
    return None


def _farmed_or_experimental(r: Record) -> bool:
    """Farm and husbandry fields apply to farmed and experimental fish. Unknown origin
    counts as applicable: AquaFAIR is an aquaculture standard (decided 2026-11-05)."""
    return origin_of(r) != "wild"


def _farmed_only(r: Record) -> bool:
    return origin_of(r) in ("farmed", None)


def _parasite_relevant(r: Record) -> bool:
    """Conditional (crosswalk #7): only where a monitored parasite exists for the species
    and environment. Approximation until a species/environment list exists: farmed or
    experimental fish not in a closed system."""
    if not _farmed_or_experimental(r):
        return False
    systems = [v.text.lower() for _, v in r.candidates(PRODUCTION_SYSTEM_ALIASES)]
    return not any(s in t for t in systems for s in ["ras", "recirculat", "closed"])


# --- Fields ------------------------------------------------------------------

ITEMS: list[Item] = [
    # 1-7: decided 23 Oct / 5 Nov
    field("species", "Species", "aquafair", "F2",
          ["organism", "scientific_name", "species", "host_taxid", "host", "taxid",
           "arrayexpress_species"],
          "Baseline for any reuse; without it nothing else in the record can be interpreted.",
          validator=v_taxon, standards=("MIxS", "FAANG"), fit="full", tier="essential",
          minimum='A taxon name (binomial) or an NCBI taxonomy ID. Gate: if it fails, the layer is not interpretable.',
          examples={"pass": "SAMEA123467189: organism = 'Salmo salar'",
                    "fail": "illustrative (every corpus record passes): organism = 'fish' -> unreadable-by-tool"},
          topic='identity',
          source='Crosswalk #1 (23 Oct): GDST, ASC KDE, ISO 12877; reuses MIxS Host-associated host_taxid / FAANG organism'),
    field("sampling_location", "Sampling location", "aquafair", "R1.2",
          ["geo_loc_name", "geographic_location", "geographic_location_country_and_or_sea",
           "country", "lat_lon", "location", "geographic_location_region_and_locality",
           "region_and_locality", "farm_location"],
          "Spatial epidemiology, environment and disease-zone analyses need where the fish was held.",
          standards=("MIxS", "FAANG"), fit="full", tier="essential",
          open_point="Minimum granularity (country vs region) to confirm.",
          minimum='Any location value: country, region, place or coordinates (granularity not yet scored).',
          examples={"pass": "SAMN53186340: geo_loc_name = 'Norway'",
                    "fail": "SAMN63642953: geo_loc_name = 'not applicable' -> missing-from-record (placeholder)"},
          topic='identity',
          source='Crosswalk #2 (23 Oct): GDST location KDEs, ASC farm location; MIxS core geo_loc_name'),
    field("farm_site_id", "Farm / site identity", "aquafair", "R1.2",
          SITE_ALIASES,
          "Links the sample to site-level production records and shows which samples are not "
          "independent.",
          standards=("FAANG",), fit="partial", tier="important", applies=_farmed_or_experimental,
          minimum="Any identifier or name of the farm or site, alone or with its unit ('LetSea Tank: Tiger'). Farmed and experimental fish only.",
          examples={"pass": "SAMEA9068818: host storage container = 'LetSea Tank: Tiger'",
                    "fail": 'SAMN53186340: no site attribute -> missing-from-record'},
          topic='farm_structure',
          source='Crosswalk #3 (23 Oct): ISO 12877 business/unit IDs, GDST location ID, ASC; Zhou et al. 2025; extends FAANG birth_location'),
    field("stocking_date", "Stocking date (current unit / phase)", "aquafair", "R1",
          ["stocking_date", "sea_transfer_date", "transfer_date", "date_stocked", "put_to_sea_date"],
          "Time since stocking is a key exposure covariate; life stage is too coarse for this.",
          validator=v_stocking_date, fit="none", tier="important", applies=_farmed_or_experimental,
          minimum='ISO 8601 date with at least the month (YYYY-MM), earlier than the sampling date. Farmed and experimental fish only.',
          examples={"pass": "illustrative (no corpus record passes): stocking_date = '2022-04', sampled 2022-11-03",
                    "fail": 'SAMN53186340: no stocking date -> missing-from-standard'},
          topic='farm_structure',
          source='Crosswalk #5 (5 Nov): Zhou et al. 2025; Oliveira et al. 2024 (stocking month reported to the Norwegian Directorate of Fisheries); ASC v1.5 Appendix VI stocking count; ISO 12877 FFF204 date of receipt at the fish farm (DIN ISO 12877:2019 p.24, checked 2026-12-16); generalised from sea transfer'),
    field("mortality", "Mortality (rate and window)", "aquafair", "R1",
          ["mortality", "mortality_rate", "cumulative_mortality", "mortality_percent"],
          "Shows whether a sample comes from a healthy population or an outbreak; the data exists "
          "on farms, the standard is missing.",
          validator=v_mortality, fit="none", tier="important", applies=_farmed_or_experimental,
          minimum='A value as % (or a count with stock size), a time window as ISO 8601 duration or date range, and a reference level (unit, cohort, site ...).',
          examples={"pass": "illustrative (no corpus record passes): mortality = '2.1 % P30D cohort'",
                    "fail": 'SAMN53186340: no mortality -> missing-from-standard'},
          topic='health',
          source='Crosswalk #6 (5 Nov): Zhou et al. 2025; ASC v1.5 5.1.4 and Appendix VI (mortality count and rate by cause); Oliveira et al. 2024; MeasurementOrFact pattern'),
    field("parasite_load", "Parasite load (conditional)", "aquafair", "R1",
          ["parasite_load", "sea_lice", "lice_count", "lice_per_fish", "parasite_count", "louse_state",
           # v3.1.0 (2026-12-16): pathogens such as viruses count as parasites (viral load folded in)
           "pathogen_load", "viral_load", "virus_load", "viral_titer"],
          "Parasite pressure confounds immune, stress and microbiome data.",
          validator=v_parasite, standards=("MIxS",), fit="partial", tier="useful", applies=_parasite_relevant,
          minimum='Parasite or pathogen taxon (viruses included), a number, a metric (mean per fish, prevalence %, titre) and a date or period. Only where a monitored parasite exists (not wild, not closed / RAS).',
          examples={"pass": "illustrative (no corpus record passes): parasite_load = 'Lepeophtheirus salmonis 0.4 per fish', sampled 2021-06",
                    "fail": "SAMN40551217: louse_state = 'Ctr' -> unreadable-by-tool (no number)"},
          topic='health',
          source='Crosswalk #7 (5 Nov): ASC Salmon and Cod Standard v1.5 3.1.7 on-farm sea lice sampling (Appendix III-2; weekly counts reported in Appendix VI); generalised from sea lice; MIxS Host-associated host_symbiont names a parasitic symbiont taxon but no load (fit partial, decided 2026-12-15)'),
    # 8-22: decided 19 Nov
    field("origin", "Origin (wild / farmed / experimental)", "aquafair", "R1",
          ORIGIN_ALIASES,
          "Decides which other fields apply, and confounds genetics and phenotype studies.",
          validator=v_origin, standards=("MIxS", "FAANG"), fit="partial", tier="essential",
          borrowed=ORIGIN_BORROWED,        # strain = "wild" is an origin (2026-12-01)
          minimum="Wild, farmed or experimental, as a word or a recognisable description ('Domesticated diploid', 'aquaculture facilities').",
          examples={"pass": "SAMEA5956810: strain = 'wild' -> wild (read from the strain attribute)",
                    "fail": "SAMN10845811: fish_source = 'Source B' -> unreadable-by-tool"},
          topic='identity',
          source='Crosswalk #8 (19 Nov): FAANG origin; GDST broodstock source; Zhou et al. 2025; extends MIxS Host-associated samp_capt_status'),
    field("production_system", "Production system", "aquafair", "I2",
          PRODUCTION_SYSTEM_ALIASES,
          "Net-pen, RAS, flow-through and pond fish live in different conditions; FAANG only "
          "separates open and closed.",
          validator=v_vocab(PRODUCTION_SYSTEMS), standards=("FAANG",), fit="partial",
          tier="important", applies=_farmed_or_experimental,
          minimum='One of: sea cage, closed containment, RAS, flow-through, pond, tank, hatchery. Farmed and experimental fish only.',
          examples={"pass": "SAMEA9253178: water rearing system = 'Closed water system (recirculatory)' -> RAS",
                    "fail": 'SAMN53186340: no production system -> missing-from-record'},
          topic='farm_structure',
          source='Crosswalk #9 (19 Nov): GDST farming method; ASC per-system standards; Brattelid & Smith 2000; extends FAANG water rearing system; related MIxS Food-animal animal_housing (terrestrial terms only)'),
    field("batch_cohort_id", "Batch / cohort", "aquafair", "R1.2",
          ["batch_id", "cohort_id", "batch", "cohort", "year_class", "birth_date"],
          # "generation" removed 2026-12-01: a generation can come from several batches (19 Nov)
          "Fish stocked together share a history; separates cohort effects from treatment effects.",
          fit="none", tier="useful", applies=_farmed_or_experimental,
          minimum='Any batch, cohort or year-class identifier. Farmed and experimental fish only.',
          examples={"pass": "SAMN13320028: birth_date = '2015-YC' (year class)",
                    "fail": "SAMN10574514: birth_date = 'missing' -> missing-from-standard (placeholder)"},
          topic='farm_structure',
          source='Crosswalk #10 (19 Nov): split from production unit (5 Nov); carries the stocking date; GDST 1.2 linking KDE (batch / lot); ISO 12877 trade-unit IDs FFF301/FFF320 (the only must elements, checked 2026-12-16); MIxS lot_number not counted: it identifies a manufactured food product (decided 2026-12-15)'),
    field("hatchery_origin", "Hatchery / provider", "aquafair", "R1.2",
          ["hatchery_origin", "hatchery", "hatchery_id", "hatchery_name", "smolt_origin",
           "juvenile_origin", "birth_location", "sample_time_hatchery_ids",
           "biomaterial_provider"],
          # "biosourceprovider" moved to Layer 1 provenance 2026-12-01 (project names)
          "Early-life conditions affect later disease and growth.",
          standards=("FAANG",), fit="partial", tier="useful", applies=_farmed_only,
          minimum='Any hatchery, juvenile origin or provider of the fish. Farmed fish (or unknown origin) only.',
          examples={"pass": "SAMN12531997: birth_location = 'Maine, USA'",
                    "fail": "SAMN34153919: birth_location = 'not applicable' -> missing-from-record (placeholder)"},
          topic='farm_structure',
          source='Crosswalk #11 (19 Nov): GDST hatching event; ASC v1.5 Section 8 (smolt supplier documentation); extends FAANG birth_location'),
    field("strain", "Strain / genetic line", "aquafair", "R1",
          ["strain", "breed", "host_breed", "experimental_strain_id", "genetic_background",
           "genetic_line", "cultivar", "breeding_history"],
          "Genetic background is a core covariate in growth and disease studies.",
          validator=v_strain, standards=("MIxS", "FAANG"), fit="full", tier="important",
          open_point="Fine tuning: accept an explicit 'no specific strain / unselected' as a valid answer.",
          minimum="A named strain, breeding line or population. Not the species name, not an origin word ('wild', 'farmed'; counted for origin), not a ploidy word ('Triploid'; counted for genetic type) and not 'wild type' (a genotype).",
          examples={"pass": "SAMN22882843: breed = 'Aquagen'",
                    "fail": "SAMEA5956810: strain = 'wild' -> missing-from-record (an origin, not a strain)"},
          topic='husbandry',
          source='Crosswalk #12 (19 Nov; important since 1 Dec): FAANG breed / experimental strain id; MIxS Host-associated host_genotype; Zhou et al. 2025; Skaala et al. 2005 (J Fish Biol 67: 118-128, genetic differences between domesticated strains and wild stocks); ISO 12877 FBR207 genetic ID (p. 17)'),
    # 23-24: added 2026-12-16 (v3.0.0): both pass the two-sided test with evidence
    field("genetic_type", "Stock genetic type (ploidy, sex composition)", "aquafair", "R1",
          ["ploidy", "genetic_type", "genetic_characteristics", "stock_genetic_type",
           "sex_composition", "stock_type"],
          "Triploid and diploid salmon differ in physiology, deformities, temperature tolerance and "
          "nutritional needs, and single-sex stocks differ from mixed ones; the stock's genetic type "
          "is a covariate the farm already records.",
          validator=v_genetic_type, standards=("FAANG",), fit="partial", tier="important",
          applies=_farmed_or_experimental, borrowed=GENETIC_TYPE_BORROWED,
          minimum="A ploidy or sex-composition term for the stock: diploid, triploid, double haploid, isogenic, all-female, mixed-sex. Farmed and experimental fish only.",
          examples={"pass": "SAMN02768547: ploidy = 'double haploid' -> double_haploid",
                    "fail": "SAMN53186340: no ploidy or sex composition -> missing-from-record"},
          topic='husbandry',
          source='Added 2026-12-16 (v3.0.0): ISO 12877 FBR206 genetic characteristics of the batch, e.g. all-female, mixed-sex, triploid (p. 17, may); ASC v1.5 allows triploid or all-female fish (pp. 36, 38); Howard et al. 2023 (Animals 13: 3352, diploid vs triploid physiology); Hvas et al. 2025 (Sci Rep, triploids more vulnerable at large size); extends FAANG teleost origin (diploid / double-haploid / isogenic only); related MIxS ploidy (eukaryote genome checklist only)'),
    field("age_hatch_date", "Age / fertilisation or hatching date", "aquafair", "R1",
          ["fertilisation_date", "fertilization_date", "hatching_date", "hatch_date",
           "date_of_hatch", "spawning_date", "birth_date", "time_post_fertilisation",
           "time_post_fertilization", "animal_age_at_collection", "age", "host_age", "fish_age",
           "age_at_sampling"],
          "Age changes almost every physiological measurement; the farm records the fertilisation "
          "and hatching date of each batch, and FAANG requires the time post fertilisation.",
          validator=v_age, standards=("MIxS", "FAANG"), fit="full", tier="important",
          minimum="A fertilisation or hatching date (ISO 8601), or an age as a number; a time unit (hours, days, months, years, degree-days) is noted, not yet required. A life stage ('juvenile') or a year class does not count.",
          examples={"pass": "SAMD02049510: age = '1 Year'",
                    "fail": "SAMN63295937: age = 'juvenile' -> missing-from-record (a life stage, not an age)"},
          topic='husbandry',
          source='Added 2026-12-16 (v3.0.0): ISO 12877 FBR205 fertilisation date (p. 17, should) and FHA304 hatching date (p. 21, may); FAANG teleost time_post_fertilisation (mandatory), FAANG organism birth_date, MIxS Host-associated host_age; replaces the excluded concept age and the pending concept time post-fertilisation'),
    field("body_size", "Body weight / length", "aquafair", "R1",
          ["host_tot_mass", "host_length", "sampling_weight", "body_weight", "fish_weight",
           "weight", "weight_g", "mass", "total_length", "fork_length",  # specimen_weight = sample (3.4.0)
           "standard_length", "length", "length_cm"],
          "Size is the main growth phenotype and a covariate for almost every measurement.",
          validator=v_measured, standards=("MIxS", "FAANG"), fit="full", tier="important",
          minimum='A recorded number for weight or length. The unit is noted, not yet required.',
          examples={"pass": "SAMEA5949294: mass = '20'",
                    "fail": "SAMEA5937199: body weight = '+/- 20' -> unreadable-by-tool (not a number)"},
          topic='husbandry',
          source='Crosswalk #13 (19 Nov): FAANG sampling weight / lengths; MIxS Host-associated host_tot_mass / host_length; Zhou et al. 2025'),
    field("stocking_density", "Stocking density / biomass", "aquafair", "R1",
          ["stocking_density", "fish_density", "biomass_density", "post_hatching_animal_density"],
          "Density is a welfare and stress covariate recorded by every farm.",
          validator=v_measured, standards=("FAANG",), fit="full", tier="important",
          applies=_farmed_or_experimental,
          minimum='A recorded number. The unit is noted, not yet required. Farmed and experimental fish only.',
          examples={"pass": "SAMEA9253178: post-hatching animal density = '0.011'",
                    "fail": 'SAMN53186340: no density -> missing-from-record'},
          topic='husbandry',
          source='Crosswalk #14 (19 Nov): FAANG post-hatching animal density; Brattelid & Smith 2000'),
    field("diet_feed", "Diet / feed type", "aquafair", "R1",
          ["diet", "host_diet", "feed", "feed_type", "diet_treatment", "host_diet_treatment",
           "subject_diet", "dietary_group"],
          "Feed type and composition is a main production and experimental variable.",
          standards=("MIxS", "FAANG"), fit="full", tier="important", applies=_farmed_or_experimental,
          minimum='Any description of the feed or diet. Farmed and experimental fish only.',
          examples={"pass": "SAMEA9068818: host_diet = 'Fermented algae meal (added in in oil coating)'",
                    "fail": "SAMEA112472063: host_diet = 'NA' -> missing-from-record (placeholder)"},
          topic='husbandry',
          source='Crosswalk #15 (19 Nov): ASC 4.1.1 feed traceability; GDST feed mill; ISO 12877 FFF317 feed product, batch and amount (p. 26); Brattelid & Smith 2000'),
    field("feeding_regime", "Feeding regime / fasting", "aquafair", "R1",
          ["feeding_regime", "food_restriction", "fasted_status", "host_last_meal", "feeding_time"],
          "Feeding schedule and fasting affect transcriptomics and the gut microbiota; meta-analyses of "
          "public salmonid data name feeding frequency as a factor of importance that could not be "
          "analysed because studies did not report it (Cao et al. 2024, p. 1614).",
          standards=("MIxS", "FAANG"), fit="full", tier="important", applies=_farmed_or_experimental,
          minimum='Any feeding schedule or fasting information. Farmed and experimental fish only.',
          examples={"pass": "SAMEA9253178: food restriction = '24.0'",
                    "fail": 'SAMN53186340: no feeding regime -> missing-from-record'},
          topic='husbandry',
          source='Crosswalk #16 (19 Nov): FAANG food restriction / fasted status; MIxS Host-associated host_last_meal; Brattelid & Smith 2000; ISO 12877 FFF312; tier useful -> important 2026-12-16 (v2.3.0): Cao et al. 2024 p. 1614 (feeding frequency among the factors of interest and importance dropped for lack of reporting)'),
    field("water_temperature", "Water temperature", "aquafair", "R1",
          ["temp", "temperature", "water_temperature", "rearing_temperature",
           "post_hatching_water_temperature_average", "average_water_temperature",
           "host_storage_container_temperature", "acclimation_condition"],
          "Temperature tells a lot about the fish's environment and drives growth and disease.",
          # Minimum changed 2026-12-01: a recorded temperature counts, as a number or as a
          # class ("warm", "cold", "10C"); number + unit is no longer required here.
          validator=v_present, standards=("MIxS", "FAANG"), fit="full", tier="essential",
          minimum="Any recorded temperature, as a number or a class ('warm', '10C').",
          examples={"pass": "SAMEA9069006: host storage container temperature = '12.76'",
                    "fail": "SAMEA112472063: host storage container temperature = 'NA' -> missing-from-record (placeholder)"},
          topic='environment',
          source='Crosswalk #17 (19 Nov): MIxS Water / Host-associated temp; FAANG water temperature average; Zhou et al. 2025; Brattelid & Smith 2000; FAANG post-hatching_water_temperature_average meets the minimum (fit full, decided 2026-12-15); ASC v1.5 Appendix I-4'),
    field("water_salinity", "Salinity", "aquafair", "R1",
          ["salinity", "water_salinity", "average_water_salinity"],
          "Salinity separates freshwater and seawater phases and describes the environment.",
          validator=v_measured, standards=("MIxS", "FAANG"), fit="full", tier="essential",
          minimum='A recorded number. The unit is noted, not yet required.',
          examples={"pass": "SAMEA9253178: average water salinity = '0.0'",
                    "fail": "SAMN26733223: salinity = 'Seawater' -> unreadable-by-tool (counts for water phase instead)"},
          topic='environment',
          source='Crosswalk #18 (19 Nov): MIxS Water / Host-associated salinity; FAANG average water salinity; Brattelid & Smith 2000; FAANG average_water_salinity meets the minimum (fit full, decided 2026-12-15); ASC v1.5 Appendix I-4'),
    field("dissolved_oxygen", "Dissolved oxygen", "aquafair", "R1",
          ["diss_oxygen", "dissolved_oxygen", "oxygen", "average_water_oxygen"],
          "Oxygen is a welfare and stress indicator, and the water parameter most strongly associated "
          "with the fish skin microbiota in a meta-analysis of public data (Bell et al. 2024, p. 4); "
          "it could not be analysed in salmonid gut data because studies did not report it "
          "(Cao et al. 2024, p. 1614).",
          validator=v_measured, standards=("MIxS", "FAANG"), fit="full", tier="important",
          applies=_farmed_or_experimental,
          minimum='A recorded number. The unit is noted, not yet required. Farmed and experimental fish only.',
          examples={"pass": "SAMEA9253178: average water oxygen = '8.07'",
                    "fail": 'SAMN53186340: no oxygen value -> missing-from-record'},
          topic='environment',
          source='Crosswalk #19 (19 Nov): MIxS Water diss_oxygen; FAANG average water oxygen; ASC 2.2.1; FAANG average_water_oxygen meets the minimum (fit full, decided 2026-12-15); ASC v1.5 2.2.1 / Appendix I-4; tier useful -> important 2026-12-16 (v2.3.0): Bell et al. 2024 p. 4 (strongest water correlate), Cao et al. 2024 p. 1614 (factor of interest and importance, dropped for lack of reporting)'),
    field("water_phase", "Water phase (fresh / brackish / sea water)", "aquafair", "R1",
          ["water_phase", "water_stage", "water_type", "salinity", "water_salinity",
           "average_water_salinity", "environmental_stress"],
          "Freshwater and seawater phases change physiology, disease exposure and gene "
          "expression; a reuser must know which one a sample comes from.",
          validator=v_water_phase, standards=("MIxS", "FAANG"), fit="partial", tier="important",
          borrowed=WATER_PHASE_BORROWED,   # life stage "freshwater stage" (2026-12-01)
          open_point="",
          minimum='Fresh, brackish or sea water, as a word (also inside the life stage) or as a salinity number (Venice System: < 0.5 fresh, 0.5-30 brackish, >= 30 sea).',
          examples={"pass": "SAMEA5956814: dev_stage = 'freshwater' -> fresh",
                    "fail": "SAMN08139113: environmental stress = 'hypoxia, 1 hour' -> unreadable-by-tool"},
          topic='environment',
          source='Decided 1 Dec 2026 (corpus attribute review); derivable from MIxS / FAANG salinity; '
                 'numbers classified by the Venice System (1958); ASC v1.5 Section 8 separates freshwater smolt production from sea grow-out'),
    field("health_status", "Health status", "aquafair", "R1",
          ["health_status", "health_state", "host_disease_stat", "host_disease_status",
           "disease_status", "disease", "health_status_at_collection", "subject_disease_status",
           "host_health_state", "disease_stage", "host_disease"],
          "Disease state of the sampled animal changes how every measurement is read.",
          standards=("MIxS", "FAANG"), fit="full", tier="important",
          minimum='Any health or disease state of the sampled animal.',
          examples={"pass": "SAMEA9069006: host disease status = 'Wounded:-'",
                    "fail": "SAMN18437165: health_state = 'missing' -> missing-from-record (placeholder)"},
          topic='health',
          source='Crosswalk #20 (19 Nov): MIxS Host-associated host_disease_stat; FAANG health status; ASC Principle 5; Zhou et al. 2025; FAANG health_status / health_status_at_collection meet the minimum (fit full, decided 2026-12-15)'),
    field("treatments", "Treatments (yes / no)", "aquafair", "R1",
          ["treatment", "treatments", "host_treatment", "experimental_treatment", "chem_administration",
           "medication", "medication_history", "vaccination", "vaccination_history",
           "treatment_history", "stimulus", "stress_treatment", "lps_exposure", "infect", "infection",
           "in_vivo_infection", "challenge", "egg_traitment", "compound", "agent"],
          "Treatments confound stress, immune and microbiome data; a yes/no is enough because "
          "details can be sensitive.",
          validator=v_treatment, standards=("MIxS",), fit="partial", tier="important",
          applies=_farmed_or_experimental,
          open_point="How much companies are willing to disclose about treatments (19 Nov).",
          minimum='Yes / no on whether a treatment was applied; a description also counts (implies yes). Farmed and experimental fish only.',
          examples={"pass": "SAMN63295928: treatment = 'Control' -> no",
                    "fail": "SAMN13268820: treatment = 'missing' -> missing-from-record (placeholder)"},
          topic='health',
          source='Crosswalk #21 (19 Nov): ASC 5.2 therapeutic treatments; MIxS Water / Host-associated chem_administration; MIxS Food-animal animal_am (antimicrobials only); Zhou et al. 2025; yes/no minimum decided 19 Nov'),
    field("sampling_date", "Sampling date", "aquafair", "R1.2",
          SAMPLING_DATE_ALIASES,
          "Baseline; season and year change almost every biological variable, and the stocking-date "
          "check needs it.",
          validator=v_date, standards=("MIxS", "FAANG"), fit="full", tier="essential",
          minimum='ISO 8601 date: YYYY, YYYY-MM or YYYY-MM-DD, or a range.',
          examples={"pass": "SAMN44485387: collection_date = '2021'",
                    "fail": "SAMEA104483987: collection_date = '25/01/16' -> unreadable-by-tool (not ISO 8601)"},
          topic='identity',
          source='Crosswalk #22 (19 Nov): MIxS core collection_date; FAANG specimen collection date; GDST harvest date (ISO 12877 has no sampling date, only receipt/dispatch and packing dates; removed 2026-12-16)'),
]
