"""Weights, gates and maturity levels."""

import json

from conftest import FARMED

from aquafair import weights
from aquafair.model import FAIL, NA, PASS
from aquafair.rubric import AQUAFAIR_ITEMS
from aquafair.scoring import score_file


def w(item_id):
    return weights.weight_of(next(i for i in AQUAFAIR_ITEMS if i.id == item_id))


def test_tier_weights_and_rubric_exception():
    assert w("species") == 3                # essential
    assert w("diet_feed") == 2              # important
    assert w("feeding_regime") == 2         # important since 2026-12-16 (was useful)
    assert w("strain") == 2                 # important since 2026-12-01 (was useful)


def test_equal_scheme():
    with weights.use_scheme("equal"):
        assert {weights.weight_of(i) for i in AQUAFAIR_ITEMS} == {1.0}
    assert w("species") == 3                # back to tiers afterwards


def test_user_override_changes_the_score():
    before = score_file(FARMED)["layers"]["aquafair"]["score"]
    weights.WEIGHTS["batch_cohort_id"] = 0.5
    assert score_file(FARMED)["layers"]["aquafair"]["score"] > before


def test_weights_file(tmp_path):
    wf = tmp_path / "w.json"
    wf.write_text(json.dumps({"species": 5}))
    weights.load_weights(wf)
    assert w("species") == 5


def test_every_weight_has_a_reason():
    for i in AQUAFAIR_ITEMS:
        assert weights.weight_reason(i)


def test_maturity_levels():
    E, I, U = "essential", "important", "useful"
    assert weights.maturity_level([(E, FAIL), (I, PASS)]) == 0
    assert weights.maturity_level([(E, PASS), (I, FAIL), (U, PASS)]) == 1
    assert weights.maturity_level([(E, PASS), (I, PASS), (U, FAIL)]) == 2
    assert weights.maturity_level([(E, PASS), (I, NA), (U, PASS)]) == 3   # n/a is ignored


def test_species_is_a_gate():
    assert weights.failed_gates("aquafair", {"species": FAIL}) == ["species"]
    assert weights.failed_gates("aquafair", {"species": PASS}) == []
    assert weights.failed_gates("generic", {"species": FAIL}) == []
