"""Find a BioSample record by accession. The only module that touches the network.
claude generated file fetcher
Sources, tried in order:
    1. local   the downloaded corpus (data/corpus by default): offline, and the same
               data the thesis results are based on
    2. ebi     EBI BioSamples JSON (mirrors NCBI SAMN accessions)
    3. ncbi    NCBI E-utilities efetch (BioSample XML), if EBI fails
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

from .loaders import finish, load_ebi_json, load_ncbi_biosample
from .model import Record

EBI_URL = "https://www.ebi.ac.uk/biosamples/samples/{acc}.json"
NCBI_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=biosample&id={acc}"
TIMEOUT = 30


def find_local(accession: str, corpus_dir: str | Path) -> Optional[Record]:
    """Search the NCBI batch XMLs of a local corpus for one accession."""
    folder = Path(corpus_dir)
    if not folder.is_dir():
        return None
    needle = f'accession="{accession}"'.encode()
    for f in sorted(folder.glob("*.xml")):
        if needle not in f.read_bytes():          # cheap text check before parsing
            continue
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag == "BioSample" and el.get("accession") == accession:
                return finish(load_ncbi_biosample(el))
            if el.tag == "BioSample":
                el.clear()
    return None


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "aquafair-scorer"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


def fetch_ebi(accession: str) -> Record:
    return finish(load_ebi_json(json.loads(_get(EBI_URL.format(acc=accession)))))


def fetch_ncbi(accession: str) -> Record:
    root = ET.fromstring(_get(NCBI_URL.format(acc=accession)))
    bs = root if root.tag == "BioSample" else root.find(".//BioSample")
    if bs is None:
        raise LookupError("NCBI returned no BioSample")
    return finish(load_ncbi_biosample(bs))


def find_record(accession: str, corpus_dir: Optional[str | Path] = None) -> tuple[Record, str, list[str]]:
    """Returns (record, source used, notes on sources that failed).
    Raises LookupError if no source has the record."""
    acc = accession.strip()
    notes: list[str] = []
    if corpus_dir:
        rec = find_local(acc, corpus_dir)
        if rec:
            return rec, f"local corpus ({corpus_dir})", notes
        notes.append("not in the local corpus")
    for name, fn in (("EBI BioSamples", fetch_ebi), ("NCBI E-utilities", fetch_ncbi)):
        try:
            return fn(acc), name, notes
        except urllib.error.HTTPError as e:
            notes.append(f"{name}: HTTP {e.code}")
        except (urllib.error.URLError, TimeoutError) as e:
            notes.append(f"{name}: unreachable ({getattr(e, 'reason', e)})")
        except (LookupError, ValueError, ET.ParseError) as e:
            notes.append(f"{name}: {e}")
    raise LookupError(f"{acc} not found. " + "; ".join(notes))
