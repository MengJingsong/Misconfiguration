# Human audit of the BL1 adjudication (DESIGN.md §9, Amendment 12 (c))

30 final rulings drawn by `tools/draw12.py audit` (seed 20261218): 10 each of final M, P and N, from all kits
(r1–r3, E = r4–r10, B = BL1-b, D = BL1-d). The order of H01–H30 is shuffled; the AI rulings are not shown.

## What to do (owner)

1. Open `sheet.csv`. Each row is one claim: `system`, `rule`, `constraint`, `location`, `description`.
2. Rule each one blind, with the rule its `rule` column names:
   - `original (ADJ-BRIEF)`: [`prompts/ADJ-BRIEF.md`](../../prompts/ADJ-BRIEF.md), section "Rule each claim";
   - `holder (ADJ-BRIEF-B)`: [`prompts/ADJ-BRIEF-B.md`](../../prompts/ADJ-BRIEF-B.md) (M by the held memory and a
     location on the row's path; the constraint need not match).
   The reference rows are the system's `R` and `R1` rows in [`reference-2026-12-17.csv`](../../reference-2026-12-17.csv)
   (`case_file` names each row's case file); the source is `/mydata/baselines/src/<system>`.
3. Fill `your_ruling` (M, M1, P or N), `matched_case` (for M or M1: every matching row, `;`-separated) and
   `evidence` (one line). Save as `sheet-owner.csv` in this folder.
4. **Do not open `key.csv`** until the sheet is done; it holds the AI's final rulings.

Scoring (agreement and Cohen κ on the ruling; agreement on matched rows for M) goes to `results/human-audit.md`.
