"""Field discovery: which attribute names count for which field.
Aliases added or removed in the corpus attribute review of 2026-12-01 (rubric 2.0.0)."""

import pytest

from aquafair.loaders import finish, load_flat
from aquafair.model import FAIL, MISSING_FROM_RECORD, MISSING_FROM_STANDARD, PASS, UNREADABLE_BY_TOOL
from aquafair.rubric import LAYERS
from aquafair.validators import v_water_phase
from aquafair.model import Value

ITEMS = {(l, i.id): i for l, items in LAYERS.items() for i in items}


def outcome(layer, field_id, attrs):
    rec = finish(load_flat(list(attrs.items()), "test"))
    return ITEMS[(layer, field_id)].evaluate(rec)


# attribute name as found in the corpus, example value, field it must be found by
@pytest.mark.parametrize("attr, value, layer, field_id", [
    ("host_storage_container_temperature", "12.76", "aquafair", "water_temperature"),
    ("host_storage_container_temperature", "12.76", "specific", "temperature"),
    ("acclimation_condition", "warm, 15 C, 3 weeks", "aquafair", "water_temperature"),
    ("host_storage_container", "LetSea Tank: Mars", "aquafair", "farm_site_id"),
    ("biomaterial_provider", "Tor Gjoen", "aquafair", "hatchery_origin"),
    ("cultivar", "AquaGen", "aquafair", "strain"),
    ("breeding_history", "SalmoBreed Year-Class 2015", "aquafair", "strain"),
    ("isolation_source", "aquaculture", "aquafair", "origin"),
    ("population", "farmed", "aquafair", "origin"),
    ("source", "wild", "aquafair", "origin"),
    ("ecotype", "Farmed", "aquafair", "origin"),
    ("birth_date", "2015-YC", "aquafair", "batch_cohort_id"),
    ("disease_stage", "3dpi", "aquafair", "health_status"),
    ("host_disease", "Red skin disease mild", "aquafair", "health_status"),
    ("compound", "Exposed with lufenuron", "aquafair", "treatments"),
    ("agent", "Control", "aquafair", "treatments"),
    ("water_stage", "Seawater", "aquafair", "water_phase"),
    ("environmental_stress", "salt water", "aquafair", "water_phase"),
])
def test_new_alias_is_found(attr, value, layer, field_id):
    o = outcome(layer, field_id, {attr: value})
    assert o.matched_attribute == attr, o.detail


@pytest.mark.parametrize("attr, value, field_id", [
    ("sampling_site", "Under Louse", "farm_site_id"),
    ("generation", "F1", "batch_cohort_id"),
    ("isolate", "S3_liver41", "origin"),
])
def test_removed_alias_is_not_found(attr, value, field_id):
    o = outcome("aquafair", field_id, {attr: value})
    assert o.matched_attribute is None


@pytest.mark.parametrize("value", ["warm", "cold", "LT", "10C", "12.76"])
def test_water_temperature_counts_any_recorded_value(value):
    assert outcome("aquafair", "water_temperature", {"temperature": value}).status == PASS


@pytest.mark.parametrize("value, phase", [
    ("Seawater", "sea"), ("Fresh water", "fresh"), ("brackish", "brackish"),
    ("0.0", "fresh"), ("12", "brackish"), ("34.5", "sea"),
])
def test_water_phase_from_words_and_salinity(value, phase):
    ok, note = v_water_phase(Value(value), None)
    assert ok is True and note.startswith(f"-> {phase}")


def test_water_phase_unreadable_value_is_found_but_not_interpretable():
    o = outcome("aquafair", "water_phase", {"environmental_stress": "hypoxia, 1 hour"})
    assert o.status == FAIL and o.failure_class == UNREADABLE_BY_TOOL


def test_origin_condition_uses_the_same_aliases_as_the_origin_field():
    """Wild fish found via a new origin alias makes farm fields not applicable."""
    o = outcome("aquafair", "stocking_date", {"population": "wild"})
    assert o.status == "not_applicable"


def test_a_valid_value_under_a_later_alias_wins():
    """strain = 'Atlantic salmon' names the species (fails), breed = 'Mowi' is a line (passes)."""
    o = outcome("aquafair", "strain", {"strain": "Atlantic salmon", "breed": "Mowi"})
    assert o.status == PASS and o.matched_attribute == "breed"


def test_if_no_value_passes_the_first_one_is_reported():
    o = outcome("aquafair", "origin", {"origin": "Tromso", "population": "landlocked"})
    assert o.status == FAIL and o.matched_attribute == "origin"


@pytest.mark.parametrize("attr, value", [("ecotype", "1SW"), ("ecotype", "Norway"),
                                         ("isolation_source", "Distal intestine")])
def test_mixed_fields_only_count_for_origin_when_they_name_one(attr, value):
    assert outcome("aquafair", "origin", {attr: value}).matched_attribute is None


def test_source_provider_is_not_hatchery_origin():
    rec = finish(load_flat([("biosourceprovider", "AQUAMAX EU PROJECT"),
                            ("collection_date", "2004-05-01")], "test"))
    assert ITEMS[("aquafair", "hatchery_origin")].evaluate(rec).matched_attribute is None


def test_provenance_is_any_prov_dc_element_from_the_repository():
    """3.3.0: F-UJI R1.2-01M-1 passes with any PROV-DC element; in a BioSample the repository
    supplies them (institution, publication and update dates), so the item is Layer 1a."""
    rec = finish(load_flat([("owner", "Example University")], "test"))
    prov = ITEMS[("repository", "FsF-R1.2-01M-1")].evaluate(rec)
    assert prov.status == PASS and "creator (institution)" in prov.detail
    assert ITEMS[("repository", "FsF-R1.2-01M-1")].evaluate(finish(load_flat([("x", "y")], "t"))).status == FAIL


def test_strain_is_important():
    assert ITEMS[("aquafair", "strain")].tier == "important"


@pytest.mark.parametrize("value", ["1000", "1000 g", "313.4"])
def test_a_recorded_number_meets_the_minimum_with_or_without_unit(value):
    assert outcome("aquafair", "body_size", {"sampling_weight": value}).status == PASS


def test_a_word_in_a_numeric_field_is_found_but_not_interpretable():
    o = outcome("aquafair", "body_size", {"sampling_weight": "large"})
    assert o.status == FAIL and o.failure_class == UNREADABLE_BY_TOOL


# v3.2.0: the ENVO terms and pH are no longer Layer 2 items (formal rule), so their discovery tests were removed.


def test_zero_salinity_is_still_a_value():
    assert outcome("aquafair", "water_phase", {"average_water_salinity": "0.0"}).status == PASS




def test_origin_condition_reads_every_value():
    """Field and condition agree even if the first origin value cannot be read."""
    from aquafair.rubric.aquafair import origin_of
    rec = finish(load_flat([("isolation_source", "Distal intestine"), ("population", "wild")], "t"))
    assert origin_of(rec) == "wild"
    assert outcome("aquafair", "stocking_date",
                   {"isolation_source": "Distal intestine", "population": "wild"}).status == "not_applicable"


def _ncbi(extra_desc="", ids="", links=""):
    import xml.etree.ElementTree as ET
    from aquafair.loaders import load_ncbi_biosample
    bs = ET.fromstring(f'<BioSample accession="SAMN1" publication_date="2024-01-01"><Ids>'
                       f'<Id db="BioSample" is_primary="1">SAMN1</Id>{ids}</Ids><Description>{extra_desc}'
                       f'<Organism taxonomy_id="8030" taxonomy_name="Salmo salar"/></Description>'
                       f'<Owner><Name>Example University</Name></Owner><Links>{links}</Links></BioSample>')
    return finish(load_ncbi_biosample(bs))


def test_ncbi_default_title_counts_as_missing():
    rec = _ncbi("<Title>Model organism or animal sample from Salmo salar</Title>")
    assert ITEMS[("repository", "FsF-F2-01M-2")].evaluate(rec).status == PASS     # citation: a title exists
    o = ITEMS[("generic", "FsF-F2-01M-3")].evaluate(rec)
    assert o.status == FAIL and "NCBI default" in o.detail and o.failure_class == MISSING_FROM_RECORD


def test_tissue_named_title_is_informative():
    rec = _ncbi("<Title>Head kidney sample from Salmo salar</Title>")
    assert "title informative" in ITEMS[("generic", "FsF-F2-01M-3")].evaluate(rec).detail


def test_keywords_alone_missing_is_a_gap_of_the_repository_format():
    rec = _ncbi("<Title>Gut microbiome of farmed salmon</Title><Comment><Paragraph>Fish from two farms."
                "</Paragraph></Comment>")
    o = ITEMS[("generic", "FsF-F2-01M-3")].evaluate(rec)
    assert o.status == FAIL and o.failure_class == MISSING_FROM_STANDARD and "summary given" in o.detail


def test_missing_licence_is_a_gap_of_the_repository_format():
    o = ITEMS[("generic", "FsF-R1.1-01M")].evaluate(_ncbi("<Title>t</Title>"))
    assert o.status == FAIL and o.failure_class == MISSING_FROM_STANDARD


def test_sra_id_counts_as_a_link_to_the_data():
    rec = _ncbi("<Title>t</Title>", ids='<Id db="SRA">SRS1</Id><Id db_label="Sample name">fish 1</Id>')
    o = ITEMS[("generic", "FsF-I3-01M")].evaluate(rec)
    assert o.status == PASS and "sra:SRS1" in o.detail and "fish 1" not in o.detail


def test_contact_person_is_noted_but_not_required():
    rec = _ncbi("<Title>t</Title>")
    assert ITEMS[("repository", "FsF-F2-01M-2")].evaluate(rec).status == PASS


@pytest.mark.parametrize("value", ["wild", "Wild", "farmed", "wild type", "Wild-type"])
def test_origin_and_genotype_words_are_not_a_strain(value):
    assert outcome("aquafair", "strain", {"strain": value}).status == FAIL


def test_strain_wild_counts_as_origin_and_makes_farm_fields_not_applicable():
    o = outcome("aquafair", "origin", {"strain": "wild"})
    assert o.status == PASS and o.matched_attribute == "strain"
    assert outcome("aquafair", "stocking_date", {"strain": "wild"}).status == "not_applicable"


def test_a_real_strain_is_not_read_as_origin():
    o = outcome("aquafair", "origin", {"strain": "AquaGen"})
    assert o.matched_attribute is None                 # not reported as an unreadable origin


@pytest.mark.parametrize("stage, phase", [("freshwater stage", "fresh"), ("saltwater stage", "sea"),
                                          ("marine adult", "sea")])
def test_life_stage_with_a_water_phase_word_counts_for_water_phase(stage, phase):
    o = outcome("aquafair", "water_phase", {"dev_stage": stage})
    assert o.status == PASS and o.detail.startswith(f"-> {phase}")


def test_a_plain_life_stage_is_not_read_as_water_phase():
    assert outcome("aquafair", "water_phase", {"dev_stage": "smolt"}).matched_attribute is None


# added 2026-12-15 (v2.2.0): ENVO environment terms that name the water phase
@pytest.mark.parametrize("attr, value, phase", [("env_medium", "Seawater", "sea"),
                                                ("env_broad_scale", "Freshwater", "fresh")])
def test_envo_term_with_a_water_phase_word_counts_for_water_phase(attr, value, phase):
    o = outcome("aquafair", "water_phase", {attr: value})
    assert o.status == PASS and o.detail.startswith(f"-> {phase}")


def test_a_plain_envo_term_is_not_read_as_water_phase():
    assert outcome("aquafair", "water_phase", {"env_medium": "fish intestine"}).matched_attribute is None
