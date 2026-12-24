"""Shared test setup. Tests use only the synthetic records in examples/."""

from pathlib import Path

import pytest

from aquafair import weights

EX = Path(__file__).resolve().parent.parent / "examples"
FARMED = EX / "ebi_farmed_salmon.json"
NCBI = EX / "ncbi_generic.xml"
WILD = EX / "flat_wild.csv"


def item(result, layer, item_id):
    """One item's result from a scored record."""
    return next(i for i in result["layers"][layer]["items"] if i["id"] == item_id)


@pytest.fixture(autouse=True)
def default_weights():
    """Every test starts with the rubric's default weights."""
    weights.WEIGHTS.clear()
    weights.USE_TIER_WEIGHTS = True
    yield
    weights.WEIGHTS.clear()
    weights.USE_TIER_WEIGHTS = True
