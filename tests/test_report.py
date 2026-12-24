"""Text output, rubric listing and explanations."""

from conftest import FARMED

from aquafair.report import explain, format_text, list_items
from aquafair.scoring import score_file


def test_report_shows_level_and_topics():
    text = format_text(score_file(FARMED))
    assert "Level 1" in text and "by topic:" in text and "WHAT TO ADD" in text


def test_list_items_shows_decisions_and_gate():
    text = list_items()
    assert "NOT IN AQUAFAIR" in text and "UNDER REVIEW" in text and "GATE" in text


def test_explain_item_excluded_and_pending():
    assert explain("mortality")["weight"] == 2 and explain("mortality")["source"]
    assert explain("production_unit_id")["in_aquafair"] is False     # removed 2026-12-01
    assert explain("escapes")["in_aquafair"] is False
    assert explain("depth")["in_aquafair"] is False                  # excluded 2026-12-16 (v3.1.0)
    assert explain("lot_quantity")["in_aquafair"] is False           # excluded 2026-12-16 (v3.2.1)
    assert explain("research_core")["in_aquafair"] == "under review"
    assert "error" in explain("nonsense")


def test_failed_species_gate_is_explained_for_the_data_provider():
    from aquafair import report
    res = {"accession": "X", "organism": "soil metagenome", "package": None, "source_format": "flat",
           "rubric_version": "test",
           "layers": {"aquafair": {"score": 0.0, "points": 0, "max_points": 43, "maturity_level": 0,
                                   "interpretable": False, "failed_gates": ["species"], "items": [],
                                   "topics": {}, "failure_classes": {}}}}
    text = report.format_text(res)
    assert "No species name or taxon ID" in text and "gate" not in text.lower()
