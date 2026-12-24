"""The scoring engine on the example records."""

import pytest
from conftest import EX, FARMED, NCBI, WILD, item

from aquafair.loaders import load_flat
from aquafair.model import FAIL, MISSING_FROM_RECORD, MISSING_FROM_STANDARD, NA, NEEDS_TOOL, PASS, UNREADABLE_BY_TOOL
from aquafair.rubric import RUBRIC_VERSION
from aquafair.scoring import score_batch, score_file, score_record

# Regression values (tier weights). Rubric 2.0.0: AquaFAIR gains water_phase (important,
# weight 2; the farmed example passes it) and strain goes from useful (1) to important (2),
# which no example passes; production_unit_id (weight 1, not applicable to the wild example)
# is removed. Before (1.0.0 - 1.1.3): 35/43, 5/42, 12/23.
# Rubric 2.3.0: dissolved oxygen and feeding regime useful (1) -> important (2); both fail in the
# farmed and NCBI examples (+2 possible points each) and do not apply to the wild example.
# Before (2.0.0 - 2.2.0): 37/45, 5/44, 12/26.
# Rubric 3.0.0: genetic_type and age_hatch_date added (both important, weight 2). No example passes
# either: +4 possible points for the farmed and NCBI examples; for the wild example genetic type does
# not apply and age adds +2. Before (2.3.0): 37/47, 5/46, 12/26.
# Rubric 3.2.0: Layer 2 rebuilt on the formal rule (14 items, max 26 points). Farmed passes location,
# date (3 each), life stage, tissue, temperature, salinity, weight (2 each), diet, health (1 each) = 18;
# NCBI passes sex, life stage, tissue = 6; wild passes location, date, tissue = 8. Before: 24/33, 7/33, 11/33.
# Rubric 3.3.0: Layer 1 split into 1a "repository" (F1, F2-01M-2 essential 3; R1.2-01M-1 important 2;
# max 8) and 1b "generic" (F2-01M-3, R1.1, R1.3 essential 3; I2, I3 important 2; max 13). Farmed: all
# repository items; generic fails only F2-01M-3 (no summary, no keywords) = 10. NCBI: all repository items;
# generic passes only I3 (BioProject link) = 2. Wild (flat CSV, accession only): F1 = 3; generic 0.
# Before (3.2.2, one Layer 1 of 17 points): 17/17, 7/17, 3/17.
# Rubric 3.4.0: Layer 2 + collection method (important, 2), sample amount and parentage (useful, 1 each):
# max 26 -> 30; no example has them, so 18/30, 6/30, 8/30.
@pytest.mark.parametrize("path, expected", [
    (FARMED, {"repository": 8 / 8, "generic": 10 / 13, "specific": 18 / 30, "aquafair": 37 / 51}),
    (NCBI, {"repository": 8 / 8, "generic": 2 / 13, "specific": 6 / 30, "aquafair": 5 / 50}),
    (WILD, {"repository": 3 / 8, "generic": 0 / 13, "specific": 8 / 30, "aquafair": 12 / 28}),
])
def test_example_scores(path, expected):
    res = score_file(path)
    for layer, score in expected.items():
        assert res["layers"][layer]["score"] == pytest.approx(score, abs=1e-4), layer


def test_result_carries_rubric_version():
    assert score_file(FARMED)["rubric_version"] == RUBRIC_VERSION


def test_maturity_level_and_topics_reported():
    L = score_file(FARMED)["layers"]["aquafair"]
    assert L["maturity_level"] == 1                      # essentials pass, some important fail
    assert set(L["topics"]) == {"identity", "farm_structure", "husbandry", "environment", "health"}
    assert L["topics"]["identity"]["score"] == 1.0


def test_missing_species_makes_the_layer_not_interpretable():
    res = score_record(load_flat([("geo_loc_name", "Norway"), ("collection_date", "2023-01-01")], "t"),
                       ["aquafair"])
    L = res["layers"]["aquafair"]
    assert not L["interpretable"] and L["failed_gates"] == ["species"]
    assert L["score"] == 0.0 and L["maturity_level"] == 0


def test_placeholder_counts_as_missing_from_record():
    sex = item(score_file(FARMED), "specific", "sex")   # value is "not collected"
    assert sex["status"] == FAIL and sex["failure_class"] == MISSING_FROM_RECORD


def test_field_without_standard_term_is_missing_from_standard():
    assert item(score_file(FARMED), "aquafair", "batch_cohort_id")["failure_class"] == MISSING_FROM_STANDARD


def test_unparseable_value_is_unreadable_by_tool():
    assert item(score_file(NCBI), "specific", "collection_date")["failure_class"] == UNREADABLE_BY_TOOL


def test_failure_class_follows_crosswalk_fit():
    res = score_file(NCBI)
    assert item(res, "aquafair", "stocking_date")["failure_class"] == MISSING_FROM_STANDARD  # fit none
    assert item(res, "aquafair", "farm_site_id")["failure_class"] == MISSING_FROM_RECORD     # fit partial


def test_fuji_only_checks_are_left_out_of_the_score():
    res = score_file(FARMED)
    gen = res["layers"]["repository"]
    assert item(res, "repository", "FsF-F4-01M")["status"] == NEEDS_TOOL
    scored = [i for i in gen["items"] if i["status"] in (PASS, FAIL)]
    assert len(scored) == 3                                  # 5 repository checks minus F4 and A1.1
    assert gen["max_points"] == sum(i["weight"] for i in scored)


def test_farm_fields_not_applicable_for_wild_fish():
    res = score_file(WILD)
    for fid in ("farm_site_id", "stocking_date", "mortality", "parasite_load"):
        assert item(res, "aquafair", fid)["status"] == NA, fid


def test_batch_scores_folder_and_writes_csv(tmp_path):
    out = tmp_path / "scores.csv"
    summary = score_batch([EX], out)
    assert summary["records"] == 3
    lines = out.read_text().splitlines()
    assert len(lines) == 4                                   # header + 3 records
    assert lines[0].startswith("rubric_version,accession")
    assert "level_aquafair" in lines[0]
    assert sum(summary["layers"]["aquafair"]["maturity_levels"].values()) == 3


def test_batch_skips_duplicate_accessions():
    summary = score_batch([FARMED, FARMED])
    assert summary["records"] == 1 and summary["duplicates_skipped"] == 1
