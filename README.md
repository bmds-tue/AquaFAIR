# AquaFAIR scoring rubric

Scores aquaculture **BioSample metadata records** against three layers and explains
what is missing and why it matters for reuse. Software part of the Bachelor's thesis
*The FAIRification of Aquaculture Data*
(University of Tübingen, supervised by Prof. Dr. Sven Nahnsen, QBiC).

**Naming:** *AquaFAIR* is this software. The standard it implements in Layer 3 is
*AquaFAIR-Finfish*, the proposed production-context standard for farmed finfish.
The rubric (`aquafair/rubric/`) defines its fields, so further standards (for example
for shellfish or algae) can be added as their own rubric.

> **Status:** rubric v3.4.0, baseline for farmed *Salmo salar*. Weights and the
> failure-class rule are provisional. The records in `examples/` are synthetic test
> data, not real samples.

## The three layers

| Layer | What it checks | Based on |
|---|---|---|
| **1a Repository** | What the repository supplies for every record: identifier (F1), core citation metadata (F2 test 2), indexing (F4), protocol (A1.1), provenance elements (R1.2 test 1) | FAIRsFAIR metrics v0.8 as implemented in F-UJI 4.0.1 |
| **1b Generic** | The basic description FAIR asks of any record, added by the depositor: core descriptive metadata (F2 test 3: informative title, summary, keywords), vocabularies (I2), links incl. SRA/GEO IDs (I3), licence (R1.1), declared standard (R1.3) | FAIRsFAIR metrics v0.8 as implemented in F-UJI 4.0.1 |
| **Specific** | The research baseline: the 17 concepts that both MIxS (core + Host-associated) and FAANG (organism + specimen + teleost) define for a fish sample (concepts that cannot apply to a fish left out); tier = required by both / one / neither | MIxS 7.0.1, FAANG sample rules |
| **AquaFAIR-Finfish** | 24 fields: the production context a reuser needs and producers record; 13 reuse MIxS/FAANG terms, 8 extend them, 3 are new | The AquaFAIR-Finfish crosswalk (proposed) |

Each layer gets its own result; layers are never merged into one number.

**Per item:** `pass`, `fail`, `not_applicable` (condition not met, e.g. farm fields for
wild fish) or `needs_tool` (only F-UJI can judge it: F4, A1.1). Every `fail` gets a
failure class:

| Class | Meaning |
|---|---|
| `missing-from-record` | A standard has a term, but the record left it out (or wrote a placeholder like "not collected") |
| `missing-from-standard` | The governing standard has no term for it: in Layer 3 no research standard (the gap AquaFAIR fills), in Layer 1b the repository's record format (keywords, licence) |
| `unreadable-by-tool` | A value is there but cannot be interpreted (e.g. "June 2021" instead of an ISO date) |

Which "missing" class applies follows the crosswalk's research-standard fit
(`fit=full/partial/none` on each field).

**Per layer:**

- **Weighted score** = weighted points passed / weighted points of applicable items.
  Weights come from each item's tier (essential 3, important 2, useful 1); see
  `aquafair/weights.py`. The sensitivity analysis also reports equal and steep weights.
- **Maturity level** (after the RDA FAIR Data Maturity Model), independent of weights:
  0 = an essential item fails; 1 = all essential pass; 2 = + all important; 3 = + all useful.
- **Topic sub-scores**: identity, farm structure, husbandry, environment, health
  (Layer 3), to see *where* a record is weak.
- **Gate**: without a valid species the AquaFAIR layer is flagged *not interpretable*,
  scores 0 and stays at maturity level 0.

## Setup

Requires Python 3.10 or newer (`brew install python@3.12` on macOS).

```bash
bash setup.sh            # creates .venv and installs dependencies
source .venv/bin/activate
pytest                   # all tests should pass
```

## Usage

```bash
# one record (EBI BioSamples JSON, NCBI BioSample XML, or attribute,value CSV)
python aquafair_score.py examples/ebi_farmed_salmon.json
python aquafair_score.py examples/ncbi_generic.xml --format json

# one record by accession: local corpus (data/corpus) first, then EBI, then NCBI
python aquafair_score.py --accession SAMN54903037

# many records: files or folders; an NCBI BioSampleSet XML holds hundreds per file
python aquafair_score.py data/corpus --batch results/corpus_scores.csv

# the rubric: every item with weight, tier, topic, source; excluded and pending concepts
python aquafair_score.py --list-items
python aquafair_score.py --explain mortality       # one item, or e.g. --explain escapes

# weights
python aquafair_score.py examples/ebi_farmed_salmon.json --equal-weights
python aquafair_score.py examples/ebi_farmed_salmon.json --weights weights.json

# which corpus attribute names the rubric recognises
python aquafair_score.py --check-aliases taxid8030_attribute_counts.csv

# thesis material from a batch result
python analysis/make_figures.py results/corpus_scores.csv results/figures
python analysis/sensitivity.py results/corpus_scores.csv results/sensitivity
python analysis/robustness.py results/corpus_scores.csv data/corpus results/robustness
python analysis/make_crosswalk_figure.py analysis/crosswalk.csv results/figures
```

## MCP server

`server.py` exposes the scorer to MCP clients such as Claude Desktop.

| Tool | Does |
|---|---|
| `score_file` | Score a local record file |
| `score_accession` | Find a record by accession (local corpus, then EBI, then NCBI) and score it |
| `score_batch` | Score every record in a file or folder, optionally write a CSV |
| `list_rubric` | All items with weights, tiers, topics, sources; excluded and pending concepts |
| `explain_item` | One item (why it matters, weight and why, source), or why a concept is not in AquaFAIR |

Test it with the MCP Inspector: `npx @modelcontextprotocol/inspector .venv/bin/python server.py`.
For Claude Desktop, add to `~/Library/Application Support/Claude/claude_desktop_config.json`
(absolute paths), then restart Claude Desktop:

```json
"mcpServers": {
  "aquafair": {
    "command": "/absolute/path/to/repo/.venv/bin/python",
    "args": ["/absolute/path/to/repo/server.py"]
  }
}
```

## Repository structure

```
aquafair/                 the package (scoring code, see below)
aquafair_score.py         command line (no logic)
server.py                 MCP server (no logic)
fetch_biosamples.py       corpus builder: downloads all BioSamples of one species from NCBI
weights.json              empty weight override (example for --weights)
tests/                    one test file per module
examples/                 synthetic test records
analysis/                 thesis analyses: figures, sensitivity, robustness, validation sample,
                          crosswalk figure (crosswalk.csv = coded crosswalk for Figure 6.1)
results/                  outputs of the rubric v3.4.0 corpus run (28,410 records)
  corpus_scores.csv       one row per record: scores, levels, every item's result
  corpus_summary.txt      layer means, medians, maturity, failure classes
  figures/                thesis figures and LaTeX table
  sensitivity/            weight sensitivity (equal / tier / steep)
  robustness/             farm-evidence subset
  fuji/                   F-UJI reports (EBI and NCBI landing page, 8 Dec 2026)
  validation/             manual checks of field detection (50 records; 10-record check)
Thesis/                   LaTeX source of the thesis and the current PDF draft
docs/                     how the project developed: review log, crosswalk with all
                          reasoning, decisions, source checks (start at docs/README.md)
data/corpus/              raw NCBI XML (not in Git; fetch again with fetch_biosamples.py)
```

### The package

```
aquafair/
  model.py                data types and constants (Record, Value, statuses, failure classes)
  loaders.py              read EBI JSON, NCBI XML, flat CSV/JSON
  fetch.py                find a record by accession: local corpus, EBI, NCBI (only network code)
  validators.py           value checks: dates, numbers + units, mortality, parasites, origin ...
  rubric/                 WHAT is scored
    common.py             Item, field(), check(); tiers, topics, fit -> failure class
    generic.py            Layer 1 checks (1a repository, 1b generic)
    specific.py           Layer 2 fields
    aquafair.py           Layer 3 fields
    decisions.py          concepts left out (with reason) and under review
    __init__.py           RUBRIC_VERSION, LAYERS
  weights.py              HOW MUCH each item counts; gates; maturity levels
  scoring.py              HOW it is scored: the engine
  report.py               text output, rubric listing, explanations
```

### Rules

1. **One place per decision.** Everything about a field lives in its one `field(...)`
   entry: aliases, minimum (validator), tier, topic, rationale, source, fit, open point.
   Concepts that are not scored live in `rubric/decisions.py`, each with its reason.
2. **Dependencies point one way:** model → loaders / validators → rubric → weights →
   scoring → report → command line / MCP. The rubric holds no scoring logic, the engine
   names no fields, and the entry points hold no logic.
3. **Every change is versioned and tested.** Bump `RUBRIC_VERSION` (MAJOR: AquaFAIR fields or
   minimums; MINOR: aliases, validators, weights, outputs, the Layer 2 baseline; PATCH: wording, fixes), run `pytest`,
   and update expected values in `tests/` only if the change was intended.

### Adding a field

1. Add a `field(...)` entry to `aquafair/rubric/aquafair.py` (or `specific.py`) with its
   tier, topic, rationale and source.
2. Only if it needs a new kind of check: add a validator to `aquafair/validators.py`
   and a test for it in `tests/test_validators.py`.
3. Bump `RUBRIC_VERSION`, run `pytest`, add the field to `analysis/crosswalk.csv` and the
   crosswalk in `docs/crosswalk/`, and log the decision in `docs/thesis-review-log.md`.

## Roadmap

Planned features and parked fixes, by priority: see `ROADMAP.md`.

## Licence and citation

MIT, see `LICENSE`. To cite, use `CITATION.cff` (GitHub shows a "Cite this repository" button).
