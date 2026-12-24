"""Value checks. Each validator takes (value, record) and returns (ok, note):

True  -> the value meets the field minimum
False > the value is there but does not meet the minimum  -> missing-from-record
None ->  the value cannot be interpreted                   -> unreadable-by-tool
"""

from __future__ import annotations

import re
from typing import Callable, Optional

from .model import Record, Value, is_placeholder

Validator = Callable[[Value, Record], tuple[Optional[bool], str]]

NUM_RE = re.compile(r"^\s*[-+]?\d+(?:[.,]\d+)?")
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?([T ]\d{2}:\d{2}(:\d{2})?Z?)?(/\d{4}(-\d{2}(-\d{2})?)?)?$")
LATLON_RE = re.compile(r"^\s*-?\d+(\.\d+)?\s*[NS]?\s*[ ,;]\s*-?\d+(\.\d+)?\s*[EW]?\s*$", re.I)
BINOMIAL_RE = re.compile(r"^[A-Z][a-z]+ [a-z]+")
ONTOLOGY_RE = re.compile(r"(ENVO|UBERON|PATO|NCBITaxon|EFO|OBI|FOODON|BTO|CL)[:_]\d+", re.I)


def v_present(v: Value, r: Record):
    return True, ""


def v_numeric(v: Value, r: Record):
    if NUM_RE.match(v.text):
        has_unit = bool(v.unit) or bool(re.search(r"[a-zA-Z%°‰]", v.text))
        return True, "" if has_unit else "number without unit"
    return None, f"'{v.text}' is not a number"


def v_date(v: Value, r: Record):
    if DATE_RE.match(v.text.strip()):
        return True, ""
    return None, f"'{v.text}' is not an ISO 8601 date"


def v_latlon(v: Value, r: Record):
    if LATLON_RE.match(v.text):
        return True, ""
    return None, f"'{v.text}' is not a 'lat lon' pair"


def v_ontology(v: Value, r: Record):
    if v.ontology_terms or ONTOLOGY_RE.search(v.text):
        return True, ""
    return True, "free text, no ontology term"   # passes the min noted for I2


def v_taxon(v: Value, r: Record):
    t = v.text.strip()
    if t.isdigit() or t.lower().startswith("ncbitaxon") or BINOMIAL_RE.match(t):
        return True, ""
    return None, f"'{t}' is not a taxon name or ID"


def v_vocab(allowed: dict[str, list[str]]) -> Validator:
    """Controlled vocabulary. allowed = {canonical: [synonyms]}"""
    def _v(v: Value, r: Record):
        t = v.text.strip().lower()
        for canon, syns in allowed.items():
            if t == canon or any(s in t for s in syns):
                return True, f"-> {canon}"
        return None, f"'{v.text}' not in vocabulary {sorted(allowed)}"
    return _v

# Important
PRODUCTION_SYSTEMS = {
    "sea_cage": ["sea cage", "net pen", "net-pen", "netpen", "open cage", "marine cage", "cage"],
    "closed_containment": ["closed containment", "semi-closed", "closed cage"],
    "ras": ["ras", "recirculat"],
    "flow_through": ["flow-through", "flow through", "raceway"],
    "pond": ["pond", "earthen"],
    "tank": ["tank", "circular", "rectangular"],
    "hatchery": ["hatchery"],
}

FARMED_STATUS = {
    "farmed": ["farmed", "farm", "aquaculture", "captive", "cultured", "reared", "hatchery"],
    "wild": ["wild", "abducted", "caught"],
}


YES = {"yes", "y", "true", "1", "treated", "exposed", "infected", "challenged"}
NO = {"no", "n", "false", "0", "untreated", "control", "con", "ctrl", "unexposed", "uninfected", "naive", "mock"}


def v_treatment(v: Value, r: Record):
    t = v.text.strip().lower()
    if t in YES:
        return True, "yes"
    if t in NO or t.startswith("control") or t.startswith("untreated"):
        return True, "no"
    return True, "described (implies yes)"


ISO_DURATION_RE = re.compile(r"\bP(?=\d|T\d)(\d+Y)?(\d+M)?(\d+W)?(\d+D)?(T(\d+H)?(\d+M)?(\d+S)?)?\b")
DATE_RANGE_RE = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?\s*/\s*\d{4}(-\d{2}(-\d{2})?)?")
REFERENCE_LEVELS = ("unit", "cohort", "tank", "cage", "pen", "pond", "site", "population", "batch")


def _has_unit(v: Value) -> bool:
    return bool(v.unit) or bool(re.search(r"[a-zA-Z%°‰µ]", NUM_RE.sub("", v.text, count=1)))

# change logic later
def v_measured(v: Value, r: Record):
    if not NUM_RE.match(v.text):
        return None, f"'{v.text}' is not a number"
    if not _has_unit(v):
        return True, "number without unit (accepted; unit to be added for a clean record)"
    return True, ""


def v_stocking_date(v: Value, r: Record):
    t = v.text.strip()
    if not DATE_RE.match(t):
        return None, f"'{t}' is not an ISO 8601 date"
    if len(t) < 7:
        return False, "needs at least month precision (YYYY-MM)"
    _, cd = r.get(SAMPLING_DATE_ALIASES)
    if cd and DATE_RE.match(cd.text.strip()) and len(cd.text.strip()) >= 7:
        if t[:10] > cd.text.strip()[:10]:
            return False, f"stocking date {t} is after the sampling date {cd.text.strip()}"
    return True, ""


def v_mortality(v: Value, r: Record):
    t = v.text
    if not NUM_RE.match(t):
        return None, f"'{v.text}' has no numeric value"
    _, per = r.get(["mortality_period", "mortality_time_window", "mortality_window", "mortality_interval"])
    _, lvl = r.get(["mortality_reference_level", "mortality_level", "mortality_reference"])
    window_text = t + " " + (per.text if per and not is_placeholder(per.text) else "")
    level_text = (t + " " + (lvl.text if lvl and not is_placeholder(lvl.text) else "")).lower()

    is_pct = "%" in t or "percent" in t.lower() or (v.unit and "%" in v.unit)
    if not is_pct:
        _, stock = r.get(["stock_size", "number_of_fish", "fish_count", "population_size"])
        if stock is None or is_placeholder(stock.text):
            return False, "count without stock size"
    if not (ISO_DURATION_RE.search(window_text) or DATE_RANGE_RE.search(window_text)):
        if re.search(r"(day|week|month|year|cycle|daily|weekly|monthly)", window_text, re.I):
            return None, "time window stated in words, not as ISO 8601 duration or date range"
        return False, "value without time window"
    if not any(k in level_text for k in REFERENCE_LEVELS):
        return False, "no reference level (unit / cohort)"
    return True, ""


def v_parasite(v: Value, r: Record):
    t = v.text
    num = re.search(r"\d+(?:[.,]\d+)?", t)
    if not num:
        return None, f"'{t}' has no numeric value"
    _, tax = r.get(["parasite_taxon", "parasite_species", "parasite"])
    has_taxon = bool(re.search(r"\b[A-Z][a-z]+ [a-z]{3,}\b", t)) or \
        (tax is not None and not is_placeholder(tax.text))
    has_metric = bool(re.search(r"per fish|/fish|mean|prevalence|%|abundance|intensity", t, re.I))
    _, d = r.get(["parasite_count_date", "parasite_date", "collection_date"])
    if not has_taxon:
        return False, "value without parasite taxon"
    if not has_metric:
        return False, "value without metric (mean per fish, prevalence %)"
    if d is None or is_placeholder(d.text):
        return False, "no date or period"
    return True, ""


ORIGIN = {
    "wild": ["wild", "caught", "natural population"],
    "experimental": ["experiment", "laboratory", "lab ", "lab-", "research facility", "research station"],
    "farmed": ["farm", "aquaculture", "cultur", "reared", "domestic", "bred", "breeding",
               "hatchery", "commercial", "captive"],
}


def v_origin(v: Value, r: Record):
    t = v.text.strip().lower()
    for canon, syns in ORIGIN.items():           # checked  wild caught
        if t == canon or any(s in t for s in syns):
            return True, f"-> {canon}"
    return None, f"'{v.text}' is not wild / farmed / experimental"



GENETIC_TYPES = {
    "triploid": ["triploid", "3n"],
    "double_haploid": ["double haploid", "double-haploid", "doubled haploid"],
    "isogenic": ["isogenic", "clonal line"],
    "diploid": ["diploid", "2n"],
    "all_female": ["all female", "all-female", "allfemale", "monosex female", "female only"],
    "mixed_sex": ["mixed sex", "mixed-sex"],
}
GENETIC_TYPE_RE = re.compile(r"\b(triploid|diploid|double[- ]?haploid|doubled haploid|isogenic|"
                             r"all[- ]?female|monosex|mixed[- ]sex)\b", re.I)


def is_genetic_type_word(text: str) -> bool:
    return bool(GENETIC_TYPE_RE.search(text))


def v_genetic_type(v: Value, r: Record):
    t = v.text.strip().lower()
    for canon, syns in GENETIC_TYPES.items():      # triploid before diploid
        if any(re.search(r"\b" + re.escape(s) + r"\b", t) for s in syns):
            return True, f"-> {canon}"
    return None, f"'{v.text}' is not a ploidy or sex-composition term"


AGE_UNIT_RE = re.compile(r"(hour|hpf|hph|\bh\b|day|dpf|dph|\bd\b|week|wk|month|\bmo\b|year|yr|"
                         r"\by\b|degree.?days?|\bdd\b|°d)", re.I)
STAGE_WORDS = {"juvenile", "adult", "fry", "parr", "smolt", "post-smolt", "postsmolt", "alevin",
               "egg", "embryo", "larva", "larvae", "fingerling", "grilse", "kelt", "broodstock",
               "presmolt", "pre-smolt", "subadult", "sub-adult", "immature", "mature"}


NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
                "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12"}


def v_age(v: Value, r: Record):
    t = v.text.strip()
    tl = t.lower()
    t = re.sub(r"^(~|ca\.?|approx\.?|approximately|about)\s*", "", t, flags=re.I)
    first = t.split(" ", 1)[0].lower()
    if first in NUMBER_WORDS:
        t = NUMBER_WORDS[first] + t[len(first):]
    if re.search(r"\byc\b|year.?class", tl):
        return False, f"'{t}' is a year class (counted for batch / cohort), not an age or date"
    if (DATE_RE.match(t) and not NUM_RE.fullmatch(t)) or re.fullmatch(r"(19|20)\d{2}", t):
        return True, "date"
    if NUM_RE.match(t):
        if AGE_UNIT_RE.search(t) or (v.unit and AGE_UNIT_RE.search(v.unit)):
            return True, "age with time unit"
        return True, "number without time unit (accepted; unit to be added for a clean record)"
    if tl in STAGE_WORDS or tl.rstrip("s") in STAGE_WORDS:
        return False, f"'{t}' is a life stage, not an age or date"
    return None, f"'{t}' is neither a date nor an age"


JUNK_STRAINS = {"eukaryotic", "eukaryote", "animal", "fish"}
ORIGIN_WORDS = {"wild", "wild caught", "wild-caught", "farmed", "farm", "domesticated",
                "domestic", "cultured", "hatchery", "hatchery reared", "aquaculture", "captive"}
GENOTYPE_WORDS = {"wild type", "wild-type", "wildtype", "wt"}
GENETIC_TYPE_WORDS = {"triploid", "diploid", "double haploid", "double-haploid", "doubled haploid",
                      "isogenic", "all female", "all-female", "mixed sex", "mixed-sex", "2n", "3n"}


def is_origin_word(text: str) -> bool:
    return text.strip().lower() in ORIGIN_WORDS


def v_strain(v: Value, r: Record):
    t = v.text.strip().lower()
    names = {(r.organism or "").lower()}
    _, cn = r.get(["common_name", "commonname", "host_common_name"])
    if cn:
        names.add(cn.text.strip().lower())
    names |= {"atlantic salmon", "salmo salar"}
    if t in names or t in JUNK_STRAINS:
        return False, f"'{v.text}' names the species, not a strain or line"
    if t in ORIGIN_WORDS:
        return False, f"'{v.text}' is an origin, not a strain or line (counted for origin)"
    if t in GENOTYPE_WORDS:
        return False, f"'{v.text}' describes the genotype (not genetically modified), not a strain or line"
    if t in GENETIC_TYPE_WORDS:
        return False, f"'{v.text}' is a ploidy or sex composition, not a strain or line (counted for genetic type)"
    return True, ""


#
SITE_ALIASES = ["farm_id", "site_id", "farm_site_id", "farm", "site", "farm_name", "locality_id",
                "farm_location", "host_storage_container",
                "farm_operator", "farm_company", "farm_owner"]
ORIGIN_ALIASES = ["origin", "samp_capt_status", "farmed_or_wild", "farmed_status", "fish_origin",
                  "fish_source", "sample_capture_status",
                  # added 2026-12-01 from the corpus attribute review
                  "population", "source"]
SAMPLING_DATE_ALIASES = ["collection_date", "sampling_date", "date_collected",
                         "specimen_collection_date"]
PRODUCTION_SYSTEM_ALIASES = ["production_system", "rearing_system", "culture_system",
                             "farming_system", "holding_system", "water_rearing_system"]


# Water phase
# Venice System (1958): fresh < 0.5, brackish 0.5-30, sea >= 30 (ppt / PSU).
WATER_PHASES = {
    "fresh": ["freshwater", "fresh water", "fresh-water", "fresh"],
    "brackish": ["brackish"],
    "sea": ["seawater", "sea water", "sea-water", "saltwater", "salt water", "salt-water",
            "marine", "ocean"],
}


def is_water_phase_word(text: str) -> bool:
    """A water-phase word inside another field's value, e.g. life stage
    "freshwater stage" or "marine adult". Words only, no numbers."""
    t = text.strip().lower()
    return any(s in t for syns in WATER_PHASES.values() for s in syns)



def _names_an_origin(text: str) -> bool:
    return v_origin(Value(text), None)[0] is True


GENETIC_TYPE_BORROWED = {"strain": is_genetic_type_word, "breed": is_genetic_type_word,
                         "origin": is_genetic_type_word, "genetic_background": is_genetic_type_word,
                         "group": is_genetic_type_word}
ORIGIN_BORROWED = {"strain": is_origin_word, "breed": is_origin_word,
                   "ecotype": _names_an_origin, "isolation_source": _names_an_origin}
WATER_PHASE_BORROWED = {"dev_stage": is_water_phase_word, "developmental_stage": is_water_phase_word,
                        "life_stage": is_water_phase_word, "host_life_stage": is_water_phase_word,
                        # added 2026-12-15 (v2.2.0, field check): ENVO environment terms such as
                        # "Seawater" or "Freshwater" state the water phase of the fish
                        "env_broad_scale": is_water_phase_word, "env_local_scale": is_water_phase_word,
                        "env_medium": is_water_phase_word}


def v_water_phase(v: Value, r: Record):
    t = v.text.strip().lower()
    m = NUM_RE.match(t)
    if m:
        x = float(m.group().replace(",", "."))
        phase = "fresh" if x < 0.5 else "brackish" if x < 30 else "sea"
        return True, f"-> {phase} (salinity {x}, Venice System)"
    for canon, syns in WATER_PHASES.items():
        if any(s in t for s in syns):
            return True, f"-> {canon}"
    return None, f"'{v.text}' is not fresh / brackish / sea water"



