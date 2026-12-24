"""Value checks: each returns True (meets the minimum), False (does not) or None (unreadable)."""

import pytest

from aquafair.loaders import load_flat
from aquafair.model import Value
from aquafair.validators import (v_mortality, v_origin, v_parasite, v_stocking_date, v_strain,
                                 v_treatment)


def rec(*pairs):
    return load_flat(list(pairs), "test")


@pytest.mark.parametrize("text, ok", [
    ("1.8 % P30D cohort", True),
    ("2 % 2023-01-01/2023-01-31 per unit", True),
    ("1.8 % per month cohort", None),   # window in words: not machine-readable
    ("1.8 % P30D", False),              # no reference level
    ("2 % cohort", False),              # no time window
    ("4 P30D cohort", False),           # count without stock size
    ("high", None),                     # not a number
])
def test_mortality_minimum(text, ok):
    assert v_mortality(Value(text), rec())[0] is ok


@pytest.mark.parametrize("text, note", [
    ("yes", "yes"), ("Control", "no"), ("Con", "no"), ("LPS 10 ug", "described (implies yes)"),
])
def test_treatment_yes_no(text, note):
    ok, got = v_treatment(Value(text), rec())
    assert ok is True and got == note


@pytest.mark.parametrize("text, ok", [
    ("Lepeophtheirus salmonis 0.3 adult females per fish", True),
    ("0.3 per fish", False),                 # no parasite taxon
    ("Lepeophtheirus salmonis 0.3", False),  # no metric
])
def test_parasite_minimum(text, ok):
    assert v_parasite(Value(text), rec(("collection_date", "2023-09-14")))[0] is ok


def test_stocking_date_must_be_before_sampling():
    r = rec(("collection_date", "2023-03-01"))
    assert v_stocking_date(Value("2023-04"), r)[0] is False
    assert v_stocking_date(Value("2023"), r)[0] is False      # needs month precision
    assert v_stocking_date(Value("2022-11"), r)[0] is True


@pytest.mark.parametrize("text, canon", [
    ("farmed", "farmed"), ("wild caught", "wild"), ("Mowi AS hatchery", "farmed"),
    ("laboratory reared", "experimental"),
])
def test_origin_values(text, canon):
    ok, note = v_origin(Value(text), rec())
    assert ok and note.endswith(canon)


def test_strain_that_names_the_species_fails():
    r = rec(("organism", "Salmo salar"))
    assert v_strain(Value("Atlantic salmon"), r)[0] is False
    assert v_strain(Value("Aquagen"), r)[0] is True


# --- v3.0.0: stock genetic type and age / hatching date -------------------------

def test_genetic_type_terms():
    from aquafair.validators import v_genetic_type
    assert v_genetic_type(Value("triploid"), None) == (True, "-> triploid")
    assert v_genetic_type(Value("Domesticated diploid"), None) == (True, "-> diploid")
    assert v_genetic_type(Value("all-female"), None)[0] is True
    assert v_genetic_type(Value("Aquagen"), None)[0] is None


def test_strain_rejects_ploidy_only():
    r = rec(("organism", "Salmo salar"))
    ok, note = v_strain(Value("Triploid"), r)
    assert ok is False and "genetic type" in note


def test_age_values():
    from aquafair.validators import v_age
    assert v_age(Value("2019-05-01"), None) == (True, "date")
    assert v_age(Value("2017"), None) == (True, "date")
    assert v_age(Value("2 years"), None) == (True, "age with time unit")
    assert v_age(Value("360"), None)[0] is True
    assert v_age(Value("juvenile"), None)[0] is False
    assert v_age(Value("2015-YC"), None)[0] is False
    assert v_age(Value("not sure"), None)[0] is None


def test_age_words_and_approximations():
    from aquafair.validators import v_age
    assert v_age(Value("one year"), None)[0] is True
    assert v_age(Value("~ 7-8 months"), None)[0] is True
    assert v_age(Value("smolts"), None)[0] is False
