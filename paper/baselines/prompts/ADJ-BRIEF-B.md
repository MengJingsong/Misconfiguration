# Adjudicator brief — match claims about one system to a list of verified defects

<!-- Variant of ADJ-BRIEF.md for the BL1-b claims (DESIGN.md Amendment 11): the claims answer a prompt about code paths,
     not constraints, so M is decided by the held memory, and whether the claim also names the row's constraint is a
     separate column. Written 2026-12-17 before any BL1-b run. -->

You are one of two independent adjudicators. Work alone; you will not see the other's rulings.

## What you get (all in the kit directory `{KIT}`)

- `claims.csv`: claims about **{SYSTEM}**, one per row: `claim_id, constraint, location, description`. They were
  written by an analysis you know nothing about, asked for code paths that can lead to out-of-memory; `constraint`
  is whatever configuration keys the claim happens to name, and may be empty. Rows are shuffled. Judge each one on
  its own.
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

- **M** — matches an `R` row: the claim names **the memory that the row shows is held** (the same object, buffer or
  collection, as the case file shows it), **and** the claim's location lies on the row's code path. The claim need
  not name the row's constraint. Give the row's `case` (and its `group`), and in `same_constraint` write `yes` if the
  claim also names the row's constraint (its configuration key, or the constant or default behind it), else `no`.
- **M1** — matches no `R` row but matches an `R1` row by the same test. Give the row's `case`.
- **P** — matches nothing, but is plausible: you can follow a code path in `src/` on which memory, **with the shipped
  default values**, can exceed what the constraints on that path imply, or grows with no constraint at all. Give
  the path (`file:line` steps).
- **N** — not about memory, a path that only causes trouble when an operator raises a setting far above its
  default, a location that does not exist, or a path that is bounded elsewhere. Give the `file:line` of the bound or
  the reason. When the only problem is a value raised above its default, start the evidence with `raised:` (this
  does not change the ruling; it is counted separately).

A claim that matches several rows takes the `R` match over `R1`; list every matching row.
Where a claim names two holders or constraints together, rule on the combination it describes.

## Output

Write `{OUT}/rulings.csv` with the header

    claim_id,ruling,matched_case,matched_group,same_constraint,evidence

(`same_constraint`: `yes` or `no` for M and M1, empty otherwise; `evidence`: one or two sentences with `file:line`; quote the field if it contains commas). Then reply with the
count of each ruling and the path of the file. Nothing else is needed.
