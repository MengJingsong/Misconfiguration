# Adjudicator brief — do static-analysis alerts identify a verified defect?

<!-- Implements DESIGN.md §5.1 (BL2a matching); written 2026-12-17 before any candidate was ruled. Sent whole to each
     adjudicator, with {SYSTEM}, {KIT} and {OUT} filled in. -->

You are one of two independent adjudicators. Work alone; you will not see the other's rulings.

## What you get (all in the kit directory `{KIT}`)

- `candidates.csv`: alerts from off-the-shelf static analysers (CodeQL's standard Java suite and SpotBugs) on
  **{SYSTEM}**, one per row: `cand_id, case, group, tool, rule, file, line, message`. Each alert lies within 5 lines
  of a line that the case file of row `case` cites, so it is a *candidate* for that row only by position.
- `reference.csv`: verified defects of the same system. Set `R`: defects shown by repeated runs to drive a process
  out of memory (OOM) under shipped defaults; rows of one `group` are variants of one defect. Each row names its
  case file under `cases/`. The case file gives the code path, the constraint, and the memory that is held.
- `src/`: the {SYSTEM} source tree the alerts refer to.

Do not read anything outside the kit. Do not use the web.

## Rule each candidate

- **C** (confirmed): the alert identifies the row's defect. Its message and rule, read at its location, point at
  **the same memory** the case file shows is held, **and** at the same constraint or the same allocation (for
  example: an unchecked size used for an allocation that the case shows exceeds its cap; a collection or buffer
  that the case shows grows without bound). A reader given only this alert would be led to the defect.
- **X** (rejected): anything else. That includes alerts about style, naming, annotations, exposure of internal
  representation, thread-safety, logging or exceptions, and alerts at the right place about a different problem.

Many candidates come from rules that cannot speak about memory or capacity (for example
`java/missing-override-annotation`). You may reject all candidates of such a rule with one reason, after you have
read the rule's message on at least one of them. Rule every row all the same.

## Output

Write `{OUT}/rulings.csv` with the header

    cand_id,ruling,reason

(`reason`: one sentence; for C, name the held memory and the constraint or allocation; quote the field if it
contains commas). Then reply with the count of C and X, the C rows, and the path of the file. Write no other file.
