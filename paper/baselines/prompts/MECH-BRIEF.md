# Rater brief: does a claim state the mechanism of the defect it was matched to?

<!-- Implements DESIGN.md §9 Amendment 14; written 2026-12-18 before any rating. Sent whole to each rater, with the
     kit path filled in. -->

You are one of several independent raters. Work alone. You will not see anyone else's ratings.

## What you get (all in the kit directory `{KIT}`)

- `{PAIRS}`: one row per **pair**:
  - a claim about **{SYSTEM}**: `claim_id, constraint, location, description`, written by an analysis you know
    nothing about;
  - one verified defect that the claim has already been matched to: `case, group, title, case_file,
    phase1_case_file`.

  Rows are shuffled. One claim can appear in several rows, once for each defect it was matched to. Rate each row on
  its own.
- `cases/`: the case files. A case file states the defect: the code path, the configuration constraint, the memory
  that is held or grows, and why the constraint does not bound it. These were shown by repeated runs to drive a
  {SYSTEM} process out of memory under shipped defaults.
- `src/`: the {SYSTEM} source tree that the claims and case files cite.

Do not read anything outside the kit. Do not use the web. Keep any scratch files inside `{OUT}/.work/`.

## The question

For each pair, read the case file first, then answer one question about the claim: **does the claim's own text
state the mechanism that the case file shows?**

The mechanism has two parts:

1. **The held memory.** The claim names the memory that the case file shows is held, or says how that memory
   grows. For example: per-message buffers on an internode queue, cells of a whole row in a sorted set, or
   one array sized by a count read from the wire.
2. **Why the constraint does not bound it.** The claim says how the constraint fails to cap that memory:
   - the memory bypasses the constraint (it is not counted, or it takes a path the constraint does not see);
   - the constraint counts the wrong unit (items rather than bytes, or one buffer rather than all of them);
   - the memory is unbounded, or the cap is off at the shipped defaults;
   - the constraint is applied too late (after the memory is already allocated).

Rate the pair:

- **yes**: the claim states both parts in a way that fits the case file. The wording can differ, and it can be
  short. It must be the case file's mechanism, not a different one at the same place.
- **partly**: the claim states one of the two parts in a way that fits the case file, but not the other.
- **no**: the claim states neither part. This covers a claim that gives only the setting, its default and a
  location, and a claim that names a risk only when an operator sets a non-default value. It also covers a
  claim that describes a different held memory or a different failure from the one in the case file.

Rules:

- Judge only what the claim's text says. Do not credit the claim with what you can work out from `src/` or the
  case file. Use those only to check whether what the claim says fits.
- A `file:line` in the claim counts toward part 1 only when the claim also says, in words, what memory that line
  holds. A location alone is not a mechanism.
- The fact that the claim was matched to this defect is given. Do not re-judge the match. If you think the match
  is wrong, rate the mechanism as above (usually **no**) and say so in the evidence.

## Output

Write `{OUT}/ratings.csv`, one row for every row of `{PAIRS}`, with the header

    pair_id,rating,evidence

- `rating` is `yes`, `partly` or `no`.
- `evidence` is one or two sentences. Quote the claim's words that carry each part. For **partly** and **no**,
  name the part that is missing. Quote the field if it contains commas.

Then reply with the count of each rating and the path of the file. Nothing else is needed.
