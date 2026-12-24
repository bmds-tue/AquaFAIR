"""Crosswalk figure: the 24 AquaFAIR fields with their requirement (tier and weight), the
values their minimum allows (slot range) and their coverage in the research standards
(MIxS 7.0.1, FAANG sample and teleost rules) and production standards (GDST 1.2, ASC Salmon
and Cod Standard v1.5, ISO 12877:2011). Layout after the consensus-field figure of
Mauer et al. (2026, Sci Data 13:242), as suggested by Prof. Nahnsen.

Data: analysis/crosswalk.csv (coverage: 2 = term fits / requirement matches, 1 = related term /
close, 0 = none; role: reuse / extend / new). Tier and conditional flag are read from the rubric
(aquafair/rubric), so the figure cannot drift from the code. The slot range is assigned below from
each field's minimum (aquafair/rubric/aquafair.py).

Usage: python analysis/make_crosswalk_figure.py analysis/crosswalk.csv results/figures
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from aquafair.rubric import LAYERS

INK, INK2, LINE = "#1a1a1a", "#5b5b5b", "#c8c8c8"
# coverage (one hue, as in Mauer et al.)
FULL, PART, NONE_FILL = "#257de0", "#a9cdf5", "#ffffff"
# requirement: ordinal -> one hue, dark = higher weight; the weight is printed in the cell
TIER = {"essential": ("#b5361c", 3, "white"), "important": ("#f47230", 2, "white"),
        "useful": ("#f9b48f", 1, INK)}
# slot range: categorical (validated: no FAIL; letters give the secondary encoding)
SLOT = {"controlled": ("#f2a600", "C", "Controlled vocabulary"),
        "date": ("#6a4ce2", "D", "Date (ISO 8601)"),
        "number": ("#008a17", "N", "Number"),
        "text": ("#ee7fac", "T", "Free text / identifier"),
        "structured": ("#8a8a8a", "S", "Structured (value + context)")}
TOPIC = {"identity": "#24405a", "farm structure": "#7a4a2a", "husbandry": "#2f6b3a",
         "environment": "#2a6f8f", "health": "#8a2f4a"}
# csv field -> (rubric item id, slot range from the field's minimum)
FIELDS = {
    "Species": ("species", "controlled"),               # binomial or NCBI taxonomy ID
    "Sampling location": ("sampling_location", "text"),
    "Origin": ("origin", "controlled"),                 # wild / farmed / experimental
    "Sampling date": ("sampling_date", "date"),
    "Farm / site identity": ("farm_site_id", "text"),
    "Stocking date": ("stocking_date", "date"),
    "Production system": ("production_system", "controlled"),
    "Batch / cohort": ("batch_cohort_id", "text"),
    "Hatchery / provider": ("hatchery_origin", "text"),
    "Strain / genetic line": ("strain", "text"),
    "Stock genetic type": ("genetic_type", "controlled"),
    "Age / hatching date": ("age_hatch_date", "date"),  # date, or an age as a number
    "Body weight / length": ("body_size", "number"),
    "Stocking density": ("stocking_density", "number"),
    "Diet / feed type": ("diet_feed", "text"),
    "Feeding regime": ("feeding_regime", "text"),
    "Water temperature": ("water_temperature", "number"),  # a class ('cold') also counts
    "Salinity": ("water_salinity", "number"),
    "Dissolved oxygen": ("dissolved_oxygen", "number"),
    "Water phase": ("water_phase", "controlled"),       # fresh / brackish / sea water
    "Mortality": ("mortality", "structured"),           # value + time window + reference
    "Parasite load": ("parasite_load", "structured"),   # taxon + number + metric + date
    "Health status": ("health_status", "text"),
    "Treatments": ("treatments", "controlled"),         # yes / no
}
# one recognised attribute name per field (a MIxS / FAANG term where one exists), as a rough guide
TERM = {"Species": "host_taxid", "Sampling location": "geo_loc_name", "Origin": "origin",
        "Sampling date": "collection_date", "Farm / site identity": "farm_site_id",
        "Stocking date": "stocking_date", "Production system": "water_rearing_system",
        "Batch / cohort": "cohort_id", "Hatchery / provider": "hatchery_origin",
        "Strain / genetic line": "breed", "Stock genetic type": "ploidy",
        "Age / hatching date": "hatching_date", "Body weight / length": "host_tot_mass",
        "Stocking density": "stocking_density", "Diet / feed type": "host_diet",
        "Feeding regime": "food_restriction", "Water temperature": "temp", "Salinity": "salinity",
        "Dissolved oxygen": "diss_oxygen", "Water phase": "water_phase", "Mortality": "mortality_rate",
        "Parasite load": "parasite_load", "Health status": "host_disease_stat",
        "Treatments": "chem_administration"}
# AquaFAIR role: ordinal (reuse -> extend -> new), one hue
ROLEC = {"reuse": ("#b8e6dc", "R", INK, "reuse (term suffices)"),
         "extend": ("#00a383", "E", "white", "extend (term too coarse)"),
         "new": ("#005c4b", "+", "white", "new field")}
COLS = [("mixs", "MIxS"), ("faang", "FAANG"), ("gdst", "GDST"), ("asc", "ASC"), ("iso", "ISO 12877")]
ROLE = {"reuse": "reuse", "extend": "extend", "new": "new field"}


def main(src, out_dir):
    items = {i.id: i for i in LAYERS["aquafair"]}
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    assert {r["field"] for r in rows} == set(FIELDS), "crosswalk.csv and FIELDS differ"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.5})

    # x positions (cell units): topic bar | requirement | slot range || research || production
    X_TOPIC, X_REQ, X_SLOT = 0.0, 0.9, 1.9
    X_STD = [3.25, 4.25, 5.6, 6.6, 7.6]
    X_ROLE, X_NAME = 8.95, 10.2
    gap = 0.45
    groups = []
    for r in rows:
        if not groups or groups[-1][0] != r["topic"]:
            groups.append([r["topic"], []])
        groups[-1][1].append(r)
    height = len(rows) + gap * (len(groups) - 1)
    fig, ax = plt.subplots(figsize=(6.3, 0.24 * height + 2.6))

    def cell(x, y, face, edge="white", hatch=None):
        ax.add_patch(Rectangle((x + 0.05, -y - 0.93), 0.9, 0.86, facecolor=face, edgecolor=edge,
                               linewidth=0.6, hatch=hatch))

    y = 0.0
    for topic, members in groups:
        y0 = y
        for r in members:
            item = items[FIELDS[r["field"]][0]]
            tface, weight, tink = TIER[item.tier]
            cell(X_REQ, y, tface)
            ax.text(X_REQ + 0.5, -y - 0.5, str(weight), ha="center", va="center", color=tink,
                    fontsize=6.5, fontweight="bold")
            sface, sletter, _ = SLOT[FIELDS[r["field"]][1]]
            cell(X_SLOT, y, sface)
            ax.text(X_SLOT + 0.5, -y - 0.5, sletter, ha="center", va="center", color="white",
                    fontsize=6.5, fontweight="bold")
            for x, (key, _) in zip(X_STD, COLS):
                v = int(r[key])
                cell(x, y, FULL if v == 2 else PART if v == 1 else NONE_FILL,
                     edge="white" if v else LINE, hatch="////" if v == 1 else None)
            rface, rletter, rink, _ = ROLEC[r["role"]]
            cell(X_ROLE, y, rface)
            ax.text(X_ROLE + 0.5, -y - 0.5, rletter, ha="center", va="center", color=rink,
                    fontsize=6, fontweight="bold")
            name = r["field"] + (" (C)" if item.conditional else "")
            t = ax.text(X_NAME, -y - 0.5, name, ha="left", va="center", color=INK, fontsize=6)
            ax.annotate(TERM[r["field"]], xycoords=t, xy=(1, 0.5), xytext=(3, 0),
                        textcoords="offset points", ha="left", va="center", color=INK2,
                        fontsize=4.8, family="DejaVu Sans Mono")
            y += 1
        # topic bar with its name, as the class bar in Mauer et al.
        ax.add_patch(Rectangle((X_TOPIC + 0.05, -y + 0.07), 0.62, (y - y0) - 0.14,
                               facecolor=TOPIC[topic], edgecolor="none"))
        ax.text(X_TOPIC + 0.36, -(y0 + y) / 2, topic.capitalize(), rotation=90, ha="center",
                va="center", color="white", fontsize=5.0, fontweight="bold")
        y += gap

    # rotated column headers
    for x, label in [(X_TOPIC + 0.0, "Topic"), (X_REQ, "Requirement"), (X_SLOT, "Slot range")] + \
            [(x, lab) for x, (_, lab) in zip(X_STD, COLS)] + [(X_ROLE, "AquaFAIR")]:
        ax.text(x + 0.5, 0.25, label, rotation=90, ha="center", va="bottom", color=INK,
                fontweight="bold")
    for x0, x1, lab, col in [(X_STD[0], X_STD[1] + 1, "Research", "#008a17"),
                             (X_STD[2], X_STD[4] + 1, "Production", "#c0392b")]:
        ax.plot([x0 + 0.1, x1 - 0.1], [5.4, 5.4], color=col, linewidth=0.8)
        ax.text((x0 + x1) / 2, 5.6, lab, ha="center", va="bottom", color=col, fontsize=6.5,
                fontweight="bold")
    ax.text(X_NAME, 0.25, "Field and a recognised attribute name", ha="left", va="bottom",
            color=INK, fontweight="bold")

    # legend: three groups side by side
    ly = -y - 0.9

    def legend(x0, title, entries):
        ax.text(x0, ly, title, ha="left", va="center", color=INK, fontweight="bold", fontsize=6)
        for i, (face, edge, hatch, letter, ink, text) in enumerate(entries):
            yy = ly - 1.0 - i * 0.95
            ax.add_patch(Rectangle((x0, yy - 0.4), 0.6, 0.8, facecolor=face, edgecolor=edge,
                                   linewidth=0.6, hatch=hatch))
            if letter:
                ax.text(x0 + 0.3, yy, letter, ha="center", va="center", color=ink, fontsize=5.5,
                        fontweight="bold")
            ax.text(x0 + 0.8, yy, text, ha="left", va="center", color=INK2, fontsize=5.8)

    legend(0.0, "Requirement (weight)",
           [(TIER[t][0], "white", None, str(TIER[t][1]), TIER[t][2], t.capitalize())
            for t in ("essential", "important", "useful")])
    legend(3.35, "Slot range (minimum)",
           [(f, "white", None, l, "white", txt) for f, l, txt in SLOT.values()])
    legend(7.15, "Coverage",
           [(FULL, "white", None, "", INK, "term fits / matches"),
            (PART, "white", "////", "", INK, "related term, too coarse"),
            (NONE_FILL, LINE, None, "", INK, "no term / not required")])
    legend(11.25, "AquaFAIR role", [(f, "white", None, l, ink, txt) for f, l, ink, txt in ROLEC.values()])
    ax.text(0.0, ly - 6.3, "(C) conditional: not scored for wild fish (Section 3.5).",
            ha="left", va="center", color=INK2, fontsize=5.8)

    ax.set_xlim(-0.1, 14.3)
    ax.set_ylim(ly - 6.9, 6.6)
    ax.axis("off")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "fig_crosswalk.pdf", bbox_inches="tight")
    fig.savefig(out / "fig_crosswalk.png", dpi=200, bbox_inches="tight")
    print("written", out / "fig_crosswalk.pdf")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "results/figures")
