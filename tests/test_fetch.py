"""Finding a record by accession in a local corpus (no network)."""

import shutil

from conftest import NCBI

from aquafair.fetch import find_local


def test_find_local_in_corpus_folder(tmp_path):
    shutil.copy(NCBI, tmp_path / "batch_0000000.xml")
    rec = find_local("SAMN00000002", tmp_path)
    assert rec is not None and rec.accession == "SAMN00000002" and rec.organism == "Salmo salar"
    assert find_local("SAMN99999999", tmp_path) is None


def test_missing_corpus_folder_is_not_an_error(tmp_path):
    assert find_local("SAMN00000002", tmp_path / "nope") is None
