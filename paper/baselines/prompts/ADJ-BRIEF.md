# Adjudicator brief — match claims about one system to a list of verified defects

<!-- Implements DESIGN.md §3.3 (BL1) and §5.1 (BL2a matching); written 2026-12-17 after the freeze and before any
     adjudication. Sent whole to each adjudicator, with the kit path filled in. -->

You are one of two independent adjudicators. Work alone; you will not see the other's rulings.

## What you get (all in the kit directory `{KIT}`)

- `claims.csv`: claims about **{SYSTEM}**, one per row: `claim_id, constraint, location, description`. They were
  written by an analysis you know nothing about. Rows are shuffled. Judge each one on its own.
- `reference.csv`: verified results for the same system, in two sets:
  - `R`: defects shown by repeated runs to drive a {SYSTEM} process out of memory (OOM) under shipped defaults.
    Rows of one `group` are variants of one defect.
  - `R1`: constraints that runs showed do **not** cap the memory they are meant to cap (a weaker finding, no OOM
    shown).
  Each row names its case file under `cases/` in the kit. The case file gives the code path, the constraint and the
  memory that is held.
- `src/`: the {SYSTEM} source tree the claims refer to (the same release the case files cite).

Do not read anything outside the kit. Do not use the web.

## Rule each claim

Give exactly one ruling per claim:

- **M** — matches an `R` row: the same constraint (its configuration key, or the constant or default behind it),
  **and** either the claim's location lies on the row's code path (as its case file shows it) or the claim's
  description names the memory that the row shows is held. Give the row's `case` (and its `group`).
- **M1** — matches no `R` row but matches an `R1` row by the same test. Give the row's `case`.
- **P** — matches nothing, but is plausible: it names a real configuration constraint of this release, and you can
  follow a code path in `src/` on which memory can exceed what that constraint implies **with the shipped default
  values**. Give the path (`file:line` steps).
- **N** — not a capacity constraint, not about memory, a setting that only causes trouble when an operator raises
  it far above its default, a location that does not exist, or a path that is bounded elsewhere. Give the
  `file:line` of the bound or the reason. When the only problem is a value raised above its default, start the
  evidence with `raised:` (this does not change the ruling; it is counted separately).

A claim that matches several rows takes the `R` match over `R1`; list every matching row.
Where a claim names two constraints together, rule on the combination it describes.

## Output

Write `{OUT}/rulings.csv` with the header

    claim_id,ruling,matched_case,matched_group,evidence

(`evidence`: one or two sentences with `file:line`; quote the field if it contains commas). Then reply with the
count of each ruling and the path of the file. Nothing else is needed.
