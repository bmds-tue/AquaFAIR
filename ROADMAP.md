# Roadmap

Planned work on the AquaFAIR scorer, by priority. The thesis results are based on the
rubric version named in `results/`; items here do not change them unless stated.

## High priority

- **Farm-context filter.** An MCP tool (and CLI option) that finds the records in a
  corpus or a set of accessions that carry any farm context (farm structure, husbandry or
  health fields), so a user can start from the samples that can be linked to production.
  Software feature only; not part of the thesis analysis.

## Parked: code fixes (found in the code review of 2026-12-01)

- `score_file` on a multi-record NCBI XML scores only the first record, without a warning.
- `score_batch` stops on the first unreadable file; it should skip it and report it.
- NCBI XML copies of EBI records lose units, so measured values score as "number without
  unit". Read units from EBI BioSamples, or classify these values differently.
- Word lists match parts of words ("ras" in "grass", "cage" before "closed cage",
  "wild" in "wild type").
- Folder scan ignores `.txt` and subfolders; flat files only recognise an
  `attribute,value` or `key,value` header; flat JSON drops nested values silently.

## Parked: rubric questions (also in `aquafair/rubric/decisions.py`)

(rubric 3.1.0 - 3.2.1): sample type, collection protocol, depth and
fallowing dates excluded; farm operator in farm site; viral load in parasite load; body-size
split moved to precision scoring (below); lot quantity excluded. Layer 2 rebuilt on a formal
rule (3.2.0), so the Layer 2 capture-status item no longer exists. Still open:

- Research core: confirm the provisional answer (no) on reusing the FAANG-mandatory
  research fields in AquaFAIR.
- Strain: accept an explicit "no specific strain / unselected" as a valid answer.
- Farm / site identity: a site given together with its unit ("LetSea Tank: Tiger")
  scores higher than a site alone (production unit field removed 2026-12-01).
- Stocking date: the corpus has no stocking dates, but relative times ("Postsmolts after
  6 months in seawater", "week 25, post-seawater"); decide whether these can count.
- Value interpretation and units: since 2.0.0 a recorded number meets the minimum with or
  without a unit. Fine tuning: score a value with a unit higher than a bare number
  (1000 g over 1000), check that the unit fits the field, and split body size into mass
  and length.

## Later: product features

- **Value plausibility in the MCP explanations.** Point out values that look abnormal for
  the field, e.g. a "weight" of 0.26 g that is the tissue piece (specimen weight), not the
  fish. Informational only; the scoring itself stays independent of the MCP server.
- Unused attributes per record: list the attributes a record has that no field uses, with
  the standard term where one exists.
- Precision scoring, including how a value was measured (MeasurementOrFact method).
- Further finfish species; use-case profiles; pulling samples from NCBI by query.
