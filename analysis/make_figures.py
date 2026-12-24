"""Figures and a LaTeX summary table from a batch result CSV.

Usage (from the repo root):
    python analysis/make_figures.py results/corpus_scores.csv results/figures

Writes fig_aquafair_fields, fig_generic_specific, fig_score_distribution (.png and .pdf)
and table_layer_summary.tex. Needs matplotlib (requirements-dev.txt).
"""
import csv, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from aquafair import rubric as af
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

rows = list(csv.DictReader(open(sys.argv[1])))
out = sys.argv[2]
import os; os.makedirs(out, exist_ok=True)
N = len(rows)
VERSION = rows[0]["rubric_version"]   # the rubric that produced the CSV
PARASITE_NA = sum(r["aquafair:parasite_load"] == "not_applicable" for r in rows)

def rate(layer, iid):
    vals = [r[f"{layer}:{iid}"] for r in rows]
    app = [v for v in vals if v in ("pass",) or v.startswith("fail")]
    return (sum(v == "pass" for v in app) / len(app) * 100) if app else None, len(app)

SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
FIT = {"full": ("#2a78d6", "Reuse (full term in MIxS/FAANG)"),
       "partial": ("#eb6834", "Extend (partial term)"),
       "none": ("#1baf7a", "New (no research term)")}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK})

def hbar(items, title, fname, legend=None, note=None, groups=None, subtitle=None):
    """items: (label, value, color, group_key). Sorted by group order, then value (desc, top first)."""
    order = {g: i for i, g in enumerate(groups or [])}
    items = sorted(items, key=lambda x: (order.get(x[3], 0), -x[1]))[::-1]
    fig, ax = plt.subplots(figsize=(7.2, 0.27 * len(items) + 1.6), facecolor=SURF)
    ax.set_facecolor(SURF)
    y = list(range(len(items)))
    ax.barh(y, [v for _, v, _, _ in items], height=0.62, color=[c for _, _, c, _ in items],
            edgecolor=SURF, linewidth=1)
    for i, (_, v, c, _) in enumerate(items):          # values below 0.5 %: marker so the category stays visible
        if v < 0.5:
            ax.plot([0.6], [i], marker="o", markersize=5, color=c, clip_on=False, zorder=3)
    ax.set_yticks(y); ax.set_yticklabels([l for l, _, _, _ in items])
    ax.set_xlim(0, 108); ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.xaxis.grid(True, color=GRID, linewidth=0.6); ax.set_axisbelow(True)
    for sp in ("top", "right", "left"): ax.spines[sp].set_visible(False)
    ax.tick_params(axis="y", length=0)
    for i, (_, v, _, _) in enumerate(items):
        ax.text(max(v, 0.6) + 1.5, i, (f"{v:.1f} %" if v < 10 else f"{v:.0f} %"), va="center",
                fontsize=8, color=INK2)
    if groups:                                          # thin separators between groups
        keys = [g for _, _, _, g in items]
        for i in range(1, len(keys)):
            if keys[i] != keys[i - 1]:
                ax.axhline(i - 0.5, color=GRID, linewidth=1.2)
    fig.suptitle(title, x=0.01, y=0.995, ha="left", fontsize=10.5, color=INK, fontweight="bold")
    if subtitle:
        fig.text(0.01, 0.965 - 0.0 , subtitle, ha="left", va="top", fontsize=8.5, color=INK2)
    ax.set_xlabel("Records meeting the minimum (of records where it applies)")
    if legend:
        handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c, _ in legend]
        ax.legend(handles, [t for _, t in legend], loc="lower right", frameon=False, fontsize=8)
    if note:
        fig.text(0.01, 0.005, note, fontsize=7.5, color=INK2)
    fig.tight_layout(rect=(0, 0.03 if note else 0, 1, 0.94))
    for ext in ("png", "pdf"):
        fig.savefig(f"{out}/{fname}.{ext}", dpi=200, facecolor=SURF)
    plt.close(fig)

# Figure 1: AquaFAIR fields by fit
items = []
for it in af.AQUAFAIR_ITEMS:
    v, _ = rate("aquafair", it.id)
    items.append((it.label, v, FIT[it.fit][0], it.fit))
hbar(items, "AquaFAIR fields in the Salmo salar BioSample corpus", "fig_aquafair_fields",
     subtitle=f"Share of records meeting each field minimum, grouped by research-standard coverage (n = {N:,})",
     legend=[FIT[k] for k in ("full", "partial", "none")], groups=["full", "partial", "none"],
     note=f"Rubric v{VERSION}. Dots mark fields below 0.5 %. Parasite load not applicable for {PARASITE_NA} records (wild fish and closed systems).")

# Figure 2: Layer 1 + 2
L1, L2 = "#6250d6", "#2a78d6"
items = []
for part, layer, its in (("1a", "repository", af.REPOSITORY_ITEMS), ("1b", "generic", af.GENERIC_ITEMS)):
    for it in its:
        v, n = rate(layer, it.id)
        if v is not None:
            short = it.id.replace('FsF-', '').replace('-01MD', '').replace('-01M', '').replace('-01D', '')
            items.append((f"{part} {short}  {it.label}", v, L1, layer))
for it in af.SPECIFIC_ITEMS:
    v, _ = rate("specific", it.id)
    items.append((it.label, v, L2, "specific"))
hbar(items, "Generic FAIR checks and research-standard fields", "fig_generic_specific",
     subtitle=f"Share of Salmo salar BioSample records passing each check (n = {N:,})", groups=["repository", "generic", "specific"],
     legend=[(L1, "Layer 1: FAIRsFAIR metric (1a repository, 1b depositor)"), (L2, "Layer 2: MIxS / FAANG field")],
     note="F4 and A1.1 need an F-UJI run and are not shown.")

# Figure 3: score distribution per layer
fig, ax = plt.subplots(figsize=(7.2, 3.0), facecolor=SURF); ax.set_facecolor(SURF)
cols = {"repository": L1, "generic": L1, "specific": L2, "aquafair": "#1baf7a"}
names = {"repository": "Layer 1a Repository", "generic": "Layer 1b Generic", "specific": "Layer 2 Specific",
         "aquafair": "Layer 3 AquaFAIR"}
data = [[float(r["score_" + l]) * 100 for r in rows if r["score_" + l]] for l in cols]
bp = ax.boxplot(data, orientation="horizontal", widths=0.5, patch_artist=True, showfliers=False,
                medianprops=dict(color=INK, linewidth=1.5), whiskerprops=dict(color=INK2),
                capprops=dict(color=INK2))
for patch, c in zip(bp["boxes"], cols.values()):
    patch.set_facecolor(c); patch.set_alpha(0.85); patch.set_edgecolor(SURF)
ax.set_yticklabels([names[l] for l in cols])
ax.set_xlim(0, 100); ax.set_xticks([0, 25, 50, 75, 100]); ax.set_xticklabels(["0 %", "25 %", "50 %", "75 %", "100 %"])
ax.xaxis.grid(True, color=GRID, linewidth=0.6); ax.set_axisbelow(True)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0)
for i, d in enumerate(data, 1):
    d = sorted(d); med = d[len(d) // 2]
    ax.text(102, i, f"median {med:.0f} %, max {d[-1]:.0f} %", va="center", fontsize=8, color=INK2, clip_on=False)
ax.set_title(f"Record scores per layer (weighted, n = {N:,})", loc="left", fontsize=10.5, color=INK, pad=10, fontweight="bold")
fig.tight_layout(rect=(0, 0, 0.82, 1))
for ext in ("png", "pdf"):
    fig.savefig(f"{out}/fig_score_distribution.{ext}", dpi=200, facecolor=SURF)
plt.close(fig)

# LaTeX table: layer summary + failure classes
fc = {l: collections.Counter() for l in cols}
for r in rows:
    for k, v in r.items():
        if ":" in k and v.startswith("fail:"):
            fc[k.split(":")[0]][v[5:]] += 1
def stats(l):
    d = sorted(float(r["score_" + l]) * 100 for r in rows if r["score_" + l])
    return sum(d) / len(d), d[len(d) // 2], d[-1]
with open(f"{out}/table_layer_summary.tex", "w") as f:
    f.write("% Generated by make_figures.py from corpus_scores.csv (rubric v" + af.RUBRIC_VERSION + ")\n")
    f.write("\\begin{tabular}{lrrrrrr}\n\\toprule\n")
    f.write("Layer & Mean & Median & Max & Missing from record & Missing from standard & Unreadable \\\\\n\\midrule\n")
    for l in cols:
        m, md, mx = stats(l)
        c = fc[l]
        num = lambda x: f"{x:,}".replace(",", "{,}")
        f.write(f"{names[l]} & {m:.0f}\\,\\% & {md:.0f}\\,\\% & {mx:.0f}\\,\\% & "
                f"{num(c['missing-from-record'])} & {num(c['missing-from-standard'])} & "
                f"{num(c['unreadable-by-tool'])} \\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n")
print("done", N)
