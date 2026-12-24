from __future__ import annotations
""""claude generated file fetcher"""
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from .model import Record, Value, is_placeholder, norm

def _add(attrs: dict, names: dict, name: str, value: Value) -> None:
    key = norm(name)
    attrs.setdefault(key, []).append(value)
    names.setdefault(key, name)


def load_ebi_json(data: dict) -> Record:
    attrs, names = {}, {}
    for name, entries in (data.get("characteristics") or {}).items():
        for e in entries:
            terms = [t for t in (e.get("ontologyTerms") or []) if t]
            _add(attrs, names, name, Value(str(e.get("text", "")), e.get("unit"), terms))

    def first(key):
        vs = attrs.get(key)
        return vs[0].text if vs else None

    links = [r.get("target") for r in data.get("relationships") or [] if r.get("target")]
    links += [r.get("url") for r in data.get("externalReferences") or [] if r.get("url")]
    owner = None
    if data.get("organization"):
        owner = data["organization"][0].get("Name") or data["organization"][0].get("name")
    elif data.get("domain"):
        owner = data["domain"]

    owner = owner or first("insdc_center_name") or first("center_name")
    return Record(
        accession=data.get("accession"),
        source_format="ebi_json",
        attributes=attrs,
        original_names=names,
        organism=first("organism"),
        taxid=str(data["taxId"]) if data.get("taxId") else None,
        package=first("checklist") or first("ena_checklist"),
        owner=owner,
        release_date=data.get("release") or first("ena_first_public"),
        update_date=data.get("update"),
        license=first("license") or first("data_use_conditions"),
        title=first("title") or first("sample_title") or data.get("name"),   # EBI shows name as title
        description=first("description") or first("sample_description"),
        contact=((data.get("contact") or [{}])[0].get("Name") if data.get("contact") else None),
        keywords=first("keywords") or first("keyword"),
        links=links,
    )


def load_ncbi_xml(root: ET.Element) -> Record:
    bs = root if root.tag == "BioSample" else root.find(".//BioSample")
    if bs is None:
        raise ValueError("No <BioSample> element found")
    return load_ncbi_biosample(bs)


# NCBI standard names that are wrong for these submitter names: the value is kept only
# under the submitter's own name. "material" (FAANG sample type: specimen from organism,
# pool of specimens ...) is mapped by NCBI to env_medium (2026-12-01).
WRONG_HARMONIZATION = {"material"}

# NCBI <Ids> entries that point to the archived data of the sample (I3 links).
DATA_ARCHIVES = {"SRA", "GEO", "EST", "GSS"}


def load_ncbi_biosample(bs: ET.Element) -> Record:
    attrs, names = {}, {}
    for a in bs.findall("./Attributes/Attribute"):
        if a.get("attribute_name") and norm(a.get("attribute_name")) in WRONG_HARMONIZATION:
            _add(attrs, names, a.get("attribute_name"), Value((a.text or "").strip(), a.get("unit")))
            continue
        name = a.get("harmonized_name") or a.get("attribute_name") or ""
        val = Value((a.text or "").strip(), a.get("unit"))
        _add(attrs, names, name, val)
        # also index the submitter's own name so aliases on either side match. The SAME
        # Value object is stored under both names, so counts can tell it is one attribute.
        if a.get("attribute_name") and a.get("harmonized_name") \
                and norm(a.get("attribute_name")) != norm(a.get("harmonized_name")):
            _add(attrs, names, a.get("attribute_name"), val)

    org = bs.find("./Description/Organism")
    links = []
    for l in bs.findall("./Links/Link"):
        target = l.get("label") or (l.text or "").strip()
        if target:
            links.append(f"{l.get('target', l.get('type', 'link'))}:{target}")
    # Cross-references to the data archives (SRA run sample, GEO, EST, GSS) are qualified
    # links from the sample to its data, kept by NCBI under <Ids> (added in 3.3.0).
    for i in bs.findall("./Ids/Id"):
        if i.get("db") in DATA_ARCHIVES and (i.text or "").strip():
            links.append(f"{i.get('db').lower()}:{i.text.strip()}")
    owner_el = bs.find("./Owner/Name")
    pkg = bs.find("./Package")
    title = (bs.findtext("./Description/Title") or "").strip() or None
    comment = bs.find("./Description/Comment")
    description = " ".join("".join(comment.itertext()).split()) if comment is not None else ""
    first_name = (bs.findtext("./Owner/Contacts/Contact/Name/First") or "").strip()
    last_name = (bs.findtext("./Owner/Contacts/Contact/Name/Last") or "").strip()
    contact = " ".join(n for n in (first_name, last_name) if n) or None
    return Record(
        accession=bs.get("accession"),
        source_format="ncbi_xml",
        attributes=attrs,
        original_names=names,
        organism=org.get("taxonomy_name") if org is not None else None,
        taxid=org.get("taxonomy_id") if org is not None else None,
        package=(pkg.text or "").strip() if pkg is not None else None,
        owner=(owner_el.text or "").strip() if owner_el is not None else None,
        release_date=bs.get("publication_date"),
        update_date=bs.get("last_update"),
        license=None,
        title=title,
        description=description or None,
        contact=contact,
        links=links,
    )


def load_flat(pairs: list[tuple[str, str]], fmt: str) -> Record:
    attrs, names = {}, {}
    for k, v in pairs:
        _add(attrs, names, k, Value(str(v)))
    rec = Record(accession=None, source_format=fmt, attributes=attrs, original_names=names)
    # Pull record-level metadata out of well-known keys, if present.
    for key, attr in [("accession", "accession"), ("organism", "organism"),
                      ("taxid", "taxid"), ("package", "package"), ("owner", "owner"),
                      ("license", "license"), ("release_date", "release_date"),
                      ("title", "title"), ("description", "description"),
                      ("keywords", "keywords")]:
        _, v = rec.get([key])
        if v and not is_placeholder(v.text):
            setattr(rec, attr, v.text)
    _, v = rec.get(["bioproject", "bioproject_accession", "project"])
    if v and not is_placeholder(v.text):
        rec.links.append(v.text)
    return rec


def finish(rec: Record) -> Record:
    """Make record-level organism/taxid visible as attributes (NCBI keeps them
    in <Description>, not <Attributes>), so attribute-based fields can see them."""
    if rec.organism and "organism" not in rec.attributes:
        _add(rec.attributes, rec.original_names, "organism", Value(rec.organism, injected=True))
    if "lat_lon" not in rec.attributes:
        _, lat = rec.get(["geographic_location_latitude", "latitude", "lat"])
        _, lon = rec.get(["geographic_location_longitude", "longitude", "lon"])
        if lat and lon and not is_placeholder(lat.text) and not is_placeholder(lon.text):
            _add(rec.attributes, rec.original_names, "lat_lon", Value(f"{lat.text} {lon.text}"))
    if not rec.package:
        _, v = rec.get(["ena_checklist", "checklist", "package"])
        rec.package = v.text if v and not is_placeholder(v.text) else None
    if not rec.owner:
        _, v = rec.get(["insdc_center_name", "center_name", "owner"])
        rec.owner = v.text if v and not is_placeholder(v.text) else None
    if not rec.release_date:
        _, v = rec.get(["insdc_first_public", "ena_first_public", "release_date"])
        rec.release_date = v.text if v and not is_placeholder(v.text) else None
    for attr, aliases in [("title", ["sample_title", "title"]),
                          ("description", ["sample_description", "description"]),
                          ("license", ["license", "licence", "data_use_conditions"]),
                          ("keywords", ["keywords", "keyword"])]:
        if not getattr(rec, attr):
            _, v = rec.get(aliases)
            setattr(rec, attr, v.text if v and not is_placeholder(v.text) else None)
    if rec.taxid and "taxid" not in rec.attributes:
        _add(rec.attributes, rec.original_names, "taxid",
             Value(rec.taxid, ontology_terms=[f"NCBITaxon:{rec.taxid}"], injected=True))
    return rec


def load_file(path: str | Path) -> Record:
    """First record in a file."""
    return finish(_load_file(path))


def iter_records(path: str | Path):
    """All records in a file. NCBI BioSampleSet XML can hold many; other formats hold one."""
    path = Path(path)
    if path.suffix.lower() == ".xml":
        for _, el in ET.iterparse(path, events=("end",)):
            if el.tag == "BioSample":
                yield finish(load_ncbi_biosample(el))
                el.clear()
    else:
        yield load_file(path)


def _load_file(path: str | Path) -> Record:
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    suffix = path.suffix.lower()

    if suffix == ".xml" or text.lstrip().startswith("<"):
        return load_ncbi_xml(ET.fromstring(text))

    if suffix == ".json" or text.lstrip().startswith("{"):
        data = json.loads(text)
        if "characteristics" in data:
            return load_ebi_json(data)
        return load_flat([(k, v) for k, v in data.items() if not isinstance(v, (dict, list))],
                         "flat_json")

    if suffix in (".csv", ".tsv", ".txt"):
        delim = "\t" if suffix == ".tsv" or "\t" in text.splitlines()[0] else ","
        rows = list(csv.reader(text.splitlines(), delimiter=delim))
        if rows and [c.strip().lower() for c in rows[0][:2]] in (["attribute", "value"], ["key", "value"]):
            rows = rows[1:]
        return load_flat([(r[0], r[1]) for r in rows if len(r) >= 2], "flat_csv")

    raise ValueError(f"Don't know how to read {path.name}")
