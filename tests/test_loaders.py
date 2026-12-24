"""Reading EBI JSON, NCBI XML and flat files."""

from conftest import FARMED, NCBI, WILD

from aquafair.loaders import finish, iter_records, load_file, load_flat


def test_loads_all_three_formats():
    assert load_file(FARMED).source_format == "ebi_json"
    assert load_file(NCBI).source_format == "ncbi_xml"
    assert load_file(WILD).source_format == "flat_csv"


def test_ncbi_organism_is_visible_as_attribute():
    rec = load_file(NCBI)
    assert rec.organism == "Salmo salar"
    assert rec.get(["organism"])[1].text == "Salmo salar"


def test_separate_lat_and_lon_are_combined():
    rec = finish(load_flat([("geographic location (latitude)", "60.1"),
                            ("geographic location (longitude)", "5.2")], "test"))
    assert rec.get(["lat_lon"])[1].text == "60.1 5.2"


def test_iter_records_reads_every_record_in_a_file():
    assert len(list(iter_records(NCBI))) == 1


def test_placeholder_does_not_hide_a_real_value_under_a_later_alias():
    rec = load_flat([("geo_loc_name", "not collected"), ("country", "Norway")], "test")
    assert rec.get(["geo_loc_name", "country"]) == ("country", rec.attributes["country"][0])


def test_placeholder_is_returned_when_no_alias_has_a_real_value():
    rec = load_flat([("geo_loc_name", "not collected")], "test")
    name, val = rec.get(["geo_loc_name", "country"])
    assert name == "geo_loc_name" and val.text == "not collected"
