# Stage 4-R — redesign for a retry (phase 1)

*Created 2026-12-07 (Jingsong; design agreed in the session of that day).* Phase 1's answer to a stage-4 case that ends
with an **unresolved doubt that only a new verification design can settle**. It mirrors phase 2's retry list
([`../../OOM-exp/cassandra/phase2-retry-list.md`](../../OOM-exp/cassandra/phase2-retry-list.md)), with one difference:
the redesign is done by a **fresh stage 4-R agent**, never by the stage-3 agents, which stay blind (target only) so that
their estimates keep measuring what an agent finds from the code alone.

Flow: **stage 4 verdict → retry list (`open`) → stage 4-R writes the attempt-N design → stage 4 runs it by its normal
protocol ([`README.md`](README.md)) → the retry row is closed with the attempt-N class.**

## 1. The retry list

One file per system: `<system>/stage4-runtime-verification/retry-list.md`. Three parts:

| Part | Holds | A row enters when |
|---|---|---|
| **Retry rows** (status `open` / `picked` / `closed`) | cases that need a new design | the case meets the entry rule below |
| **Waiting for an owner ruling** | cases an owner ruling could settle now, but that need a redesign if the ruling is rejected | the doubt is both a reading question and a design weakness; it moves to the retry rows (status `open`) only when the owner rejects the ruling |
| (not listed) | doubts that are only about interpretation, counting or labels, where a new run would not change anything | they stay in the owner-decision list (`experiments/FLOWCHART.md` §5.2, Stage 4 row) |

**Entry rule** (agreed 2026-12-07). A case goes on the retry rows if, after its stage-4 verdict:

- its outcome class is **undetermined**; or
- its class is **weak** and a better design could plausibly settle the tier that did not settle (or disagrees); or
- its verdict **hinged on a design defect**: a frozen band or threshold set wrong, an instrument or harness artefact, a
  missed byte source, noise from a shared JVM, a workload too small to reach the limit, a missing or non-binding control.

A case whose weakness no feasible design can remove (for example, the cluster tier refuted an extra clause of the claim
that is simply false) is **not** listed; say so in the case's results file.

**Row columns:** case (→ case file) · class before · entered (date) · why retry (the doubt, citing the results file §) ·
what attempt N must change · status. **Status:** `open` → `picked (date)` → `closed (date) → <attempt-N class>`
([results](…)), or back to `open` with a new reason if attempt N also fails to settle (needs the owner's approval for
attempt N+1, recorded in the row).

## 2. Who picks a row

The person or session running that system's stage 4 picks `open` rows in table order, alongside new case files from
stage 3. The stage-3 queue order is never changed by the retry list.

## 3. The stage 4-R agent

A **fresh** AI session per retry row, in the repository (it is not isolated, like a stage-4 session).

**Reads:** the case file; the results file of every earlier attempt (and their raw excerpts); the retry row; the
stage-4 [`README.md`](README.md); the system's `case-notes.md` and environment file; the pinned source.

**Writes** one file: `<system>/stage4-runtime-verification/results/<stem>--attempt-N-design.md` (N = 2, 3, …;
attempt 1 is the case file's own design). Its sections:

1. **Header:** case file, attempt N, the retry row's reason, the stage-3 estimate quoted unchanged.
2. **What changes and why:** each change tied to the doubt that sank attempt N−1 (cite its results §).
3. **Calibration from earlier attempts:** every earlier reading the design uses (to size a workload, set a noise floor,
   a fixed offset), cited. Earlier readings may calibrate; they never decide.
4. **The design** in the case file's own format: for an autonomous file B1 (the claim, unchanged) and the unit and
   cluster tiers B2/B3 with steps, prediction (f) and conclusions table (g); for a guided file §9a–§9e.
   Every plausible outcome has a row, including the one that sank attempt N−1.
5. **Runnable as written:** harness and environment, workload arithmetic, the commands.

**Rules.**

- **The stage-3 estimate is never changed**, and the claim tested stays the case's claim. If the doubt is that the claim
  itself is mis-stated, stop: that is feedback to stage 3 and an owner decision, not a retry.
- **Predictions are frozen before any attempt-N reading.** Bands come from source arithmetic, from cited earlier
  readings (calibration), or from a calibration arm run inside attempt N whose rule is fixed in the design before it runs.
- The deciding readings must be **new** (attempt N), never re-read from an earlier attempt.

## 4. Stage 4 runs attempt N

Unchanged protocol ([`README.md`](README.md) "The run protocol"): step 0 audit of the attempt-N design, freeze (the
design file's sha256, recorded in the results file), harness, run 1 at both tiers, self-check, verdict. Results go to
`results/<stem>--attempt-N.md` from [`_TEMPLATE.md`](_TEMPLATE.md); raw excerpts under `results/<stem>/attempt-N/`.
The attempt-1 results file is never edited except for a pointer to the later attempt.

## 5. How attempt N is counted

- The **latest attempt's class becomes the case's class** (as a settled cluster tier already replaces a weak class).
  `_INDEX.md` keeps the history in the cell, for example `true positive (attempt 2; attempt 1 undetermined)`.
- `experiments/FLOWCHART.md` §5.1 counts cases by their current class and adds "of which settled at attempt ≥ 2".
- **Limit:** attempt 2 by default; attempt 3 or later needs the owner's approval, recorded in the retry row.
