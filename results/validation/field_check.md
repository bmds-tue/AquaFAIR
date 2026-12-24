# Manual check of field detection (Layer 3), 15 NOV 2026, rubric v2.1.2

Sample: 50 random records (seed 20261215), listed with all attributes and tool outcomes in
`sample_50.txt` (regenerate with `python analysis/validation_sample.py data/corpus results/validation`).
Each of the 22 AquaFAIR fields was compared with a reading of the record's attributes
(1,100 field decisions). Checked by reading the attributes against each field's minimum.

## Result
- Tool passes excluding species (always given): 76. Clear false positives: 5. Precision 71/76 = 93.4 %.
- Information present but missed by the tool (clear false negatives): 4. Recall 71/75 = 94.7 %.
- All 1,100 decisions: 9 clear disagreements (99.2 % agreement; dominated by correct fails).

## Disagreements
| Record | Field | Tool | Reading | Cause |
|---|---|---|---|---|
| 1 SAMN40250133 | strain | pass | strain = 'RVF20171SW_217' is an individual ID | ID-like values accepted as strain |
| 16 SAMN18168904 | hatchery | pass | biomaterial_provider = 'sasa_0093' is a code, not a hatchery | biomaterial_provider alias |
| 24 SAMN18168819 | hatchery | pass | biomaterial_provider = 'sasa_0008' | biomaterial_provider alias |
| 36 SAMN40889613 | hatchery | pass | biomaterial_provider = '77-ETN-23' | biomaterial_provider alias |
| 20 SAMN48058100 | treatments | pass | treatment = 'wild' describes the origin | origin value in treatment |
| 20 SAMN48058100 | origin | fail | 'wild' given under treatment | origin not borrowed from treatment |
| 39 SAMN12531964 | origin | fail | breeding_method = 'Aquaculture' | breeding_method not an origin alias |
| 43 SAMN12531993 | origin | fail | breeding_method = 'Aquaculture' | same |
| 40 SAMEA117983887 | water phase | fail | env_medium / env_broad_scale = 'Seawater' | ENVO medium not read for water phase |

Borderline (not counted): HoloFood 'host diet treatment' (3 records) not read as a treatment;
'Year Group3' in anonymized_name (cohort); 'Solbergstrand' locality (research station as site).

## Corpus-wide follow-up
- Hatchery origin: 1,458 of 1,817 passes come from biomaterial_provider. Its values are mostly
  people, labs, anglers and agencies ('Local indigenous anglers' 298, 'Tor Gjøen' 203,
  'Local outfitter' 120, ...); only a few name a hatchery or breeding company (AquaGen Trondheim 32,
  Nofima Sunndalsøra 24, Hendrix Genetics hatchery 18). The hatchery pass rate (6.5 %) is inflated.
- Origin: 80 records state breeding_method = 'Aquaculture' and fail origin.
- Errors go in both directions, so scores are not a strict lower bound.

## Decisions (Mike, 15 Nov 2026, 19:30) and result under the agreed rules
Principle: for measuring the gap, the tool reads the current NCBI data and matches it as well as
possible; the standard itself sets the guidelines for future records, and the MCP server explains
what a record lacks and how to improve it.
- D4 hatchery / juvenile origin: biomaterial_provider stays. It is not a hatchery, but it names the
  provider of the fish (a hatchery, a company or a person), and the field's minimum is "any hatchery,
  juvenile origin or provider of the fish". The three code values are counted as correct passes.
  Text must describe the field as provider / juvenile origin, not only hatchery.
- D5 origin: no change. Information under a wrong attribute name (breeding_method = 'Aquaculture',
  'wild' under treatment) is a record error (missing from record), not a recognition error.
  'wild' is not a treatment: its pass for treatments remains a false positive of the tool.
- D6 water phase: applied in v2.2.0 (ENVO terms naming fresh, brackish or sea water); 341 records
  gain the field (Freshwater 175, Seawater 133, 'sea water' 20, 'point of entry to freshwater' 13).
- D7 strain: ID-like values stay accepted for now; to be rejected in a later version (precision).

Under these rules (v2.2.0): passes excluding species 77, false positives 2 (treatment = 'wild';
strain ID, accepted for now) -> precision 75/77 = 97.4 %; missed information 0 of 75 present under
recognised names -> recall 100 %. Strict reading (all nine disagreements of the first table):
precision 93.4 %, recall 94.7 %.
