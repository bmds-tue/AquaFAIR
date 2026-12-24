"""Rubric content: Layer 1 checks and the hygiene of every item's decision record."""

from aquafair.loaders import finish, load_flat
from aquafair.model import FAIL, PASS, Record
from aquafair.rubric import EXCLUDED, LAYERS, PENDING, TOPICS, all_items
from aquafair.rubric.generic import _g_standard, _g_vocab


def test_repository_taxid_does_not_count_for_i2():
    # NCBI assigns a taxonomy ID to every record; it is not the submitter's ontology term
    rec = finish(Record(None, "t", {}, {}, organism="Salmo salar", taxid="8030"))
    assert _g_vocab(rec).status == FAIL


def test_ena_checklist_counts_for_r13():
    assert _g_standard(load_flat([("package", "Generic.1.0"), ("ENA-CHECKLIST", "ERC000024")], "t")).status == PASS
    assert _g_standard(load_flat([("package", "Generic.1.0"), ("ENA-CHECKLIST", "ERC000011:1.3")], "t")).status == FAIL


def test_project_checklist_is_not_a_community_standard():
    # Decided 2026-12-08: the HoloFood checklist (ERC000052) is project-bound and undocumented
    out = _g_standard(load_flat([("package", "Generic.1.0"), ("ENA-CHECKLIST", "ERC000052")], "t"))
    assert out.status == FAIL and "project checklist" in out.detail


def test_generic_package_is_not_a_community_standard():
    for pkg in ("Generic.1.0", "Model.organism.animal.1.0", "ERC000011", "ERC000011:1.3"):
        assert _g_standard(load_flat([("package", pkg)], "t")).status == FAIL, pkg


def test_item_ids_are_unique():
    ids = [i.id for i in all_items()]
    assert len(ids) == len(set(ids))


def test_every_item_has_rationale_source_and_topic():
    for i in all_items():
        assert i.rationale, i.id
        assert i.source, f"{i.id} has no source"
        assert i.topic in TOPICS, f"{i.id} has no valid topic"


def test_aquafair_topics_are_balanced():
    # With tier weights no topic should carry more than a third of Layer 3 (checked 2026-11-27)
    from aquafair.weights import weight_of
    total = sum(weight_of(i) for i in LAYERS["aquafair"])
    for t in {i.topic for i in LAYERS["aquafair"]}:
        share = sum(weight_of(i) for i in LAYERS["aquafair"] if i.topic == t) / total
        assert share <= 1 / 3, f"topic {t} carries {share:.0%}"


def test_excluded_concepts_have_reasons_and_are_not_aquafair_items():
    # excluded from AquaFAIR; research-only ones (sex, tissue ...) stay in Layer 2
    ids = {i.id for i in LAYERS["aquafair"]}
    for key, why in EXCLUDED.items():
        assert why and key not in ids


def test_pending_concepts_are_not_scored_and_not_excluded():
    ids = {i.id for i in all_items()}
    for key, question in PENDING.items():
        assert question and key not in ids and key not in EXCLUDED


def test_layer2_follows_the_formal_rule():
    """v3.2.0: Layer 2 = concepts defined by both MIxS (core + Host-associated) and FAANG
    (organism + specimen + teleost); tier = required by both / one / neither."""
    from aquafair.rubric.specific import ITEMS as L2
    assert len(L2) == 17                                    # 3.4.0: + collection method, sample amount, parentage
    assert all(set(i.standards) == {"MIxS", "FAANG"} for i in L2)
    tiers = [i.tier for i in L2]
    assert (tiers.count("essential"), tiers.count("important"), tiers.count("useful")) == (2, 9, 6)
