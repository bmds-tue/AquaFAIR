"""Every AquaFAIR field follows the metric template of Wilkinson et al. 2018 (Sci Data
5:180118, Table 1): name, principle, why, what must be provided, how it is measured,
what a valid result is, which records it applies to, and examples of success and failure.
The documented examples are checked against the real corpus records."""

import re
from pathlib import Path

import pytest

from aquafair.fetch import find_local
from aquafair.rubric import LAYERS

CORPUS = Path(__file__).resolve().parent.parent / "data" / "corpus"
ITEMS = LAYERS["aquafair"]


@pytest.mark.parametrize("item", ITEMS, ids=lambda i: i.id)
def test_every_field_has_the_full_template(item):
    assert item.label and item.principle and item.rationale and item.aliases
    assert item.minimum, "what is a valid result?"
    assert item.examples and item.examples.get("pass") and item.examples.get("fail")
    assert item.source


def _real_examples():
    for item in ITEMS:
        for kind, text in item.examples.items():
            m = re.match(r"(SAM[NEA]\d+):", text)
            if m:
                yield item, kind, m.group(1), text


@pytest.mark.skipif(not CORPUS.is_dir(), reason="corpus not downloaded (data/ is not in git)")
@pytest.mark.parametrize("item, kind, accession, text", list(_real_examples()),
                         ids=lambda x: x if isinstance(x, str) and x.startswith("SAM") else None)
def test_documented_example_matches_the_real_record(item, kind, accession, text):
    rec = find_local(accession, CORPUS)
    assert rec is not None, f"{accession} not in the corpus"
    o = item.evaluate(rec)
    if kind == "pass":
        assert o.status == "pass", (item.id, o.detail)
    else:
        assert o.status == "fail", (item.id, o.status)
        cls = re.search(r"-> (missing-from-record|missing-from-standard|unreadable-by-tool)", text)
        if cls:
            assert o.failure_class == cls.group(1), (item.id, o.failure_class)
