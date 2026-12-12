# A18 step 1 — fix-pattern analysis

TODO item A18 ([`paper/TODO-ATC27.md`](../TODO-ATC27.md)). Question: can the fixes for the phase-2 true positives be
grouped into a few patterns, and how many root causes does one principle cover? The principle: **charge memory where
and as it is actually held, against one node-wide budget** (patterns P1–P4). Results are in
[`coverage.md`](coverage.md). Every number there is generated; none is typed by hand.

## Sources

- **True positives and root-cause groups**: `paper/upstream-report/candidates.py` (which parses the three
  `experiments/OOM-exp/<system>/cases/_INDEX.md` through `paper/results.py`); groups = its `ROOT` table, and a case
  outside `ROOT` forms its own group.
- **Fix material per group** (from `extract.py`):
  - the V4 intervention arms and run rows of the case files;
  - the patch and diff files under each case's `harness/`;
  - the stage 3-a file (the upstream fix, for `known-fixed*` labels);
  - the "Suggested fix" text of the upstream-report drafts.
- **Configuration-only interventions** (a changed limit or thread count) show causality only. They are recorded as
  `config_only` and never counted as fixes.

## Method

1. **Extract** (`extract.py`): builds `raw.jsonl` and `raw.md`, and with `--bundles DIR` writes one evidence bundle per
   group. It makes no judgments.
2. **Freeze the codebook** (`CODEBOOK.md`): patterns P1–P7, the `ledger` judgment, boundary rules B1–B8 and the two
   coverage counts. It was frozen by sha256 and committed (`0883acede`) before any labelling. Changes after the freeze
   go to its "Revisions" section.
3. **Label**: one fresh agent per group applies the codebook and cites file:line for each label. A second set of fresh
   agents relabels a seeded sample of 24 groups (`sample.py`, seed 20261211, stratified by system) without seeing the
   first labels. Agents worked read-only. The session copied their output into `labels.jsonl` and `relabels.jsonl`.
4. **Owner rulings** (`rulings.md`): the owner rules every disagreement of the sample; `score.py` applies the rulings
   to the first labels (which stay unchanged in `labels.jsonl`). Agreement is computed before the rulings.
5. **Fix arms** (`fix-arms/<group>/`, option A, owner 2026-12-11): a recorded P1–P4 fix that was never tested is run
   as a frozen arm FX under the case's own frozen workload (design, diff and sha256 committed before the runs; results
   copied in by the session). `score.py` adds each `fx-result.json` as a fix source.
6. **Score** (`score.py`): writes `coverage.md`. It contains:
   - the coverage counts by system and by mechanism class, reported two ways (tested only, and any evidence);
   - primary pattern × mechanism class × system;
   - fix sources by evidence tier;
   - the groups the principle does not cover, with the labeller's reason;
   - agreement between the two labellers (raw and Cohen's κ), with every disagreement listed for the owner.

## Owner rulings

- **2026-12-10:** P5 (count limits only) and P6 (other local fixes) are not counted as covered; they are listed
  separately. The sample relabel is done by independent agents of the A18 session.
- **2026-12-11:**
  - Release-on-end-of-life fixes get their own pattern, P7, reported separately.
  - Coverage is reported both ways (tested only, and any evidence).
  - A `known-fixed (incomplete)` upstream fix keeps its pattern but gets tier T-.
  - The agreement sample is 24 groups.
  - All seven sample disagreements were ruled as the session recommended (`rulings.md`). Codebook revision R1 corrects
    the P4 example for Hadoop U6; no label changes.

## Regenerate

```sh
python3 paper/fix-patterns/extract.py --bundles ~/a18/bundles   # raw.jsonl, raw.md, bundles
python3 paper/fix-patterns/sample.py                             # the agreement sample
python3 paper/fix-patterns/score.py                              # coverage.md from labels.jsonl / relabels.jsonl
```

Relabelling needs new agent runs (the prompt is in `labelling-prompt.md`). Then run
`score.py --import RESULT.json` on the run's output.
