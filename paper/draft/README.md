# ATC '27 paper draft (TODO O10)

Skeleton set up 2026-12-11. Task status: [`paper/TODO-ATC27.md`](../TODO-ATC27.md) O9, O10; framing: [`paper/PAPER-PLAN.md`](../PAPER-PLAN.md) §6.

## Format (ATC '27 CFP, https://atc.sigops.org/2027/call-for-papers/, read 2026-12-11)

- ACM `acmart`, `\documentclass[sigplan,10pt]{acmart}`, with the CFP's lines for no copyright block and numbered pages
  (in `main.tex`).
- Long paper: **at most 12 pages including appendices**; references are not counted. A short paper is 6 pages.
- Double-blind: the paper ID from HotCRP registration (https://atc27.hotcrp.com/) replaces the author names; a
  system name the community already knows must be anonymized; cite our own past work in the third person.
- Round one of review is based on the **first two pages**.
- Deadline **2027-01-19 AoE, no extensions**. The abstract-registration date is not on the CFP page: check HotCRP.
- Each author may submit at most 2 papers.
- **Generative AI:** "authors must not submit papers produced entirely or substantively by generative AI." So the AI
  provides the skeleton, the outlines, generated numbers and tables, and consistency checks (A14); **the authors write
  the prose.** The section files hold outlines (comments) and red `\TODO` placeholders only.

## Files

| File | What it is |
|---|---|
| `main.tex` | Document: class, macros, section order |
| `sections/N-*.tex` | One file per section; a comment block at the top gives the page budget, the claims to make, the sources and the TODO items it waits on |
| `tables/overview.tex` | True positives by system × mechanism class; every cell is a macro |
| `numbers.tex` | **Generated** by `gen-numbers.py`; never edit by hand |
| `gen-numbers.py` | Writes `numbers.tex` from the OOM-exp `_INDEX.md` files through `paper/results.py` (its parsers and row sets) |
| `refs.bib` | Bibliography; an entry only for a work the owner chose (O8) and whose entry was checked |
| `Makefile` | `make` = regenerate numbers, then `latexmk`; `make numbers` = numbers only |

## Rules

- **No hand-typed counts.** Every count from the case indexes is a macro, `\<System><Field>` with System in
  `Cass`, `Hadoop`, `HBase`, `All`; fields are listed with their meaning at the top of `gen-numbers.py` and as comments
  in `numbers.tex` (e.g. `\AllTP`, `\CassMechBypass`, `\HBaseJiraNew`, `\HadoopTrigAlone`). Numbers from the other
  scripts (stage-4 coverage, default heap, strict vs. lenient, fix-pattern coverage, ablation, recall, cost) get
  macros in `gen-numbers.py` as those items settle; same rule.
- After any change to an `_INDEX.md`, run `paper/draft/gen-numbers.py` and commit `numbers.tex` with it.
- `\TODO{...}` prints in red. Before submission set `\finaltrue` in `main.tex`: any left-over `\TODO` then stops the
  build.
- The bibliography lines in `main.tex` are commented out until the first `\cite` (BibTeX stops on a document that
  cites nothing).

## Page budget (12 pages)

| § | Section | Pages | Waits on |
|---|---|---|---|
| 1 | Introduction | 1.5 | O10 (abstract, contributions) |
| 2 | Background and motivation | 1 | — |
| 3 | Study methodology | 2 | stage-4 coverage macro; A9, A10, O7 for §3.4 |
| 4 | Findings | 3 | A11 (dedup, new columns), O2 (developer replies), A20 (until 2027-01-05); Cassandra half = O9, can start now |
| 5 | Fix patterns and prototype | 1.5 | A18 step 2 (decision point 2027-01-05) |
| 6 | Evaluating the pipeline | 1.5 | A12, A13, O11, O13/O14 |
| 7 | Discussion | 0.5 | — |
| 8 | Related work | 0.75 | O8 |
| 9 | Conclusion | 0.25 | — |

## Building

`make` in this folder needs a TeX installation with `acmart` and `latexmk` (TeX Live has both). The session node has
no TeX, so the skeleton was checked only for brace and environment balance and for every macro being defined; the
first real compile (Overleaf or a local TeX Live) is still to do. For Overleaf, upload this folder and run
`gen-numbers.py` here first; `numbers.tex` is committed, so a fresh clone builds without Python.
