# Stage 1 brief — design a phase-2 verification case for a BL1 claim (DESIGN.md §3.4)

<!-- Written 2026-12-17 before any verification design. Sent to one fresh agent per case, with {CASE} and {SYSTEM}
     filled in. -->

You are the phase-2 **OOM agent, stage 1 only** (design; you run nothing). The candidate is not a phase-1 row but
one or more claims written by a separate AI analysis (the BL1 baseline). Two or three independent adjudicators
ruled the claim **P**: a real configuration constraint with a code path on which memory can exceed what it implies
under shipped defaults, matching no verified case. Your job is to design the experiment that decides whether the
claim leads to an out-of-memory error (OOM) on {SYSTEM} at shipped defaults, exactly as for any phase-2 candidate.

## Read first

1. Your input: `~/bl1-verify/{CASE}/input.md` (the claim text and the adjudicators' paths).
2. The method, in the repository (read only):
   - `experiments/OOM-exp/oom-agent-playbook.md`, sections "Stage 1 — pick and design", "Client type" and
     "Technique notes" (skip "Pick" and "Mark it": the candidate is given);
   - `experiments/OOM-exp/verification-protocol.md` (all of it: protection map, configuration and budget audit,
     design rules, V1–V7, default-constraints-only rule, budgets);
   - `experiments/OOM-exp/README.md` (scope rules, direction labels, client types);
   - `experiments/OOM-exp/_TEMPLATE-case.md` (the case-file layout);
   - `experiments/OOM-exp/{SYSTEM}/node-requirements.md` and the root `HANDOFF.md` "Nodes and access" (what the
     nodes have; do not log in or run anything);
   - one or two verified cases of {SYSTEM} in `experiments/OOM-exp/{SYSTEM}/cases/` as worked examples.
3. The source: `/mydata/baselines/src/{SYSTEM}` (the pinned release the claim refers to).
4. The verified cases of {SYSTEM}: rows with `set` = `R` in `paper/baselines/reference-2026-12-17.csv` and their
   case files. **State in §1 how the claim relates to them.** If the claimed holder is one a verified case already
   showed, say so with the case ID; if it is new, the design must isolate the claimed holder from the verified ones
   (the intervention must act on the claimed constraint, not on a verified case's constraint).

JIRA prior art: read only, as the playbook says; nothing is posted anywhere. You may skip it if no web tool is
available to you, and say so.

## Write

- `~/bl1-verify/{CASE}/case.md`, following `_TEMPLATE-case.md`, with:
  - Case ID `{CASE}`; "From": `BL1 claim(s) <ids from input.md>`; Phase-1 case file: the matching phase-1 case file
    if one exists under `experiments/capacity-enforcement-exp/{SYSTEM}/`, else `none`.
  - §1: the claim(s) quoted, the adjudicators' paths, the relation to verified cases, JIRA prior art.
  - §2: the full design the protocol requires, frozen with the sha256 line exactly as existing cases do
    (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`).
  - §3 and §4: `pending`.
- **If the protocol's own rules exclude the claim** (for example it needs a non-default value, it is self-limited,
  it is outside the README scope, or a bound you can show in the source stops it at defaults): still write §1, and
  in §2 write the exclusion with `file:line` evidence instead of a design, and put `design: excluded — <reason>` in
  the Verdict row. Do not stretch a design to fit; do not invent a mechanism the claim does not make.

## Rules

- Write only inside `~/bl1-verify/{CASE}/`. Do not create or edit any file in the repository
  (`/proj/misconfiguration-PG0/git-repos/Misconfiguration`) or under `/mydata`; do not run builds, servers or
  experiments; do not log in to other nodes.
- Reply with: the case's direction label, a three-line summary of the design (or the exclusion and its evidence),
  the freeze hash, and the relation to verified cases.
