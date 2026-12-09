# Hadoop token use — estimate scaled from HBase (A16 / O12)

> **Caution (2026-12-09, A16):** the HBase "tokens" this estimate scales from are each agent's *final context size* (what
> the Agent tool reports as `totalTokens`), not tokens consumed; measured consumption is far larger (HBase phase 2
> wave 1: [`OOM-exp/hbase/token-usage.md`](../../OOM-exp/hbase/token-usage.md)). Do not cite these numbers as cost. **Not used in the paper** (owner, 2026-12-09: no token counts in the paper; TODO O12).

*Written 2026-12-09 for `paper/TODO-ATC27.md` A16 (owner decision O12, 2026-12-09).* The Hadoop port logged no token
counts ([`portability-log.md`](portability-log.md): "Token counts are not recoverable"). The owner decided to
**estimate** them from HBase's measured per-unit usage scaled by Hadoop's workload, order of magnitude only.
This file is an estimate, not a measurement. Treat every number here as "about".

## 1. Method

For each stage: **Hadoop estimate = HBase per-unit rate × Hadoop unit count.**

- **Rates** come from [`../hbase/portability-log.md`](../hbase/portability-log.md) (the "Effort" column, sub-agent totals).
  Where HBase has several measurements (stage 3: 11 batches; stage 4: 28 cases), the central rate is the **median**
  and low/high come from the spread (min–max for stage 3, 10th–90th percentile for stage 4, so one outlier does not set
  the range). Where HBase has only **one aggregate** (stage-2 anchors, stage-2 banding, stage-5 reads, stage-5 triage),
  low/high are **½× and 2×** the central value.
- **Counts** are counted from Hadoop's data files (§2), not taken from prose.
- **Not counted, for either system:** the coordinating session's own tokens (filing, commits, queue handling, CodeQL
  stage 1, playbook ports by hand). The HBase log does not record them either. So the estimate covers agent work only.
- **Phase 2** has no HBase measurement (§4), so its rates are borrowed from the closest phase-1 stage and are weaker.

## 2. Hadoop workload counts (from the data)

| Item | Count | Counted from |
|---|---|---|
| Stage-2 units banded | **19,674** (9,684 `if` rows/helpers of 2026-11-04 + 9,990 extension units of 2026-11-11; kinds: row 9,269, helper 415, enforcement 3,677, capacity-set 5,119, verdict 1,194) | `stage2-ai-preprocessing/bands.csv` (rows; `kind`, `date` columns) |
| Stage-2 batches | 101 batch labels in `bands.csv` (50 + 51); the stage-2 README/portability log say 49 + 50 batches; plus **7 batches re-run** (01–07, gate failure) ≈ 1,380 more units | `bands.csv` `batch` column; `portability-log.md` row `d2310fdb7` |
| Stage-2 anchor sets | 1 (18 `if` anchors) + 2 extension anchors | `stage2-ai-preprocessing/anchors.md`; portability log |
| Stage-3 case files | **66**: 65 from the A–C queue (Jingsong, orders 1–65) + 1 from the band-D recheck queue (Yang, `D 2`) | `stage3-ai-deep-read/_INDEX.md` §1 (66 rows; one row per case file, Queue order 1–65 and D2); `cases/` holds 66 files; `queue-abc.csv` has 65 rows with an estimate |
| Stage-3 band-D rechecks without a case file | 4 (queue-d orders 1, 3, 4, 5; recheck stayed D) | `queue-d.csv` `recheck` column (5 filled: 4 × D, 1 × A) |
| Stage-4 cases run | **66 / 66** (`paper/stage4-coverage.py`: hadoop 66 run, 0 not run); 66 results files | `stage4-runtime-verification/results/*.md` |
| Stage-4 interrupted or repeated attempts | ≈ 11 cases whose results file records an interrupted first attempt (6 of them name the API usage limit) | `grep` of `results/*.md` for "interrupted", "usage limit", "attempt1-interrupted", "first/second worker" |
| Stage-5 reads | **130** (65 case files × autonomous + guided; Yang's D2 has no stage-5 read) | `stage5-oom-clue-find/coverage.csv` (130 rows, 65 distinct case files) |
| Stage-5 candidate rows | 270 (`hadoop:OC-1`..`OC-270`) | `stage5-oom-clue-find/phase1-oom-candidates.md` (270 distinct `OC-` ids) |
| Stage-5 triage agent runs | 4: triage of OC-1–187 (2026-12-03), OC-188–262 (2026-12-06), malicious-user re-triage (8 rows, 2026-12-07), interface analysis (2026-12-07) | `stage5-oom-clue-find/runs/` |
| Phase-2 cases | **19**, all true positive; 0 false positive; 0 retry (`phase2-retry-list.md` empty) | `experiments/OOM-exp/hadoop/cases/_INDEX.md` (19 rows); 19 case folders |
| Phase-2 stage 3-a / 3-b files | 19 / 19 | `OOM-exp/hadoop/stage3-jira-check/*.md`, `stage3b-client-trigger/*.md` |
| Phase-2 3-b confirm runs | 2 cases (U34, B32; owner-asked) | `stage3b-client-trigger/README.md`, `logs/` |
| Phase-2 Kerberos re-runs | 3 arms (C1, B32, C5) + the kit setup on `pc26` | `experiments/OOM-exp/hadoop/kerberos/` |

Not estimated (no HBase analogue): the Hadoop JIRA OOM survey (961 issues, `stage5-oom-clue-find/jira-oom-survey.csv`).

## 3. Phase 1 — per-stage estimate

Tokens in millions (M). HBase source rows are the "When" cells of `../hbase/portability-log.md`.

| Stage | HBase rate (central; range) | HBase source rows | Hadoop count | Low | Central | High |
|---|---|---|---|---|---|---|
| 2 — anchors | 0.23 M per anchor set (one measurement) | 10:20–10:30 (1 agent, 18 anchors) | 1 set | 0.12 | 0.23 | 0.46 |
| 2 — banding | 0.111 M per 1,000 units (1.16 M / 10,441 units, 53 batches; one measurement) | 10:30–11:00 | ≈ 21,050 units (19,674 + ≈ 1,380 re-run) | 1.2 | 2.3 | 4.7 |
| 3 — deep read | 0.147 M per case file (median of 11 batches; 0.138–0.175) | batches 1–11, 11:15–16:21 (1.38–1.85 M per 10–12 files; 16.9 M for 112 files) | 66 case files + 4 short rechecks (counted at half a file centrally, full at high, zero at low) | 9.1 | 10.0 | 12.3 |
| 4 — runtime verification | 0.30 M per case (median of 28 recorded cases; p10–p90 0.25–0.35, min–max 0.14–0.36); the second session's 4.16 M for 16 runs (orders 52–65 + 2 attempt-2 runs) gives 0.26 M | 23:08 (order 2) … 08:16 (order 30); 17:55–00:50 session row | 66 cases + ≈ 11 interrupted attempts (half a case centrally, full at high, zero at low) | 16.5 | 21.5 | 27.7 |
| 5 — OOM clue reads | 0.134 M per read (≈ 30 M / 224 complete reads; one aggregate) | 23:02–00:58 (236 runs incl. 12 killed) | 130 reads | 8.7 | 17.4 | 34.8 |
| 5 — triage | 3.8 k per candidate row (1.76 M / 459 rows, 7 agents; one aggregate). Cross-check per agent: 0.25 M × 4 = 1.0 M | 01:00–01:24 | 270 rows | 0.5 | 1.0 | 2.1 |
| **Phase 1 total** | | | | **36** | **≈ 52** | **82** |

Sanity check: HBase's own recorded phase-1 agent tokens are ≈ 63 M (0.23 + 1.16 + 16.9 stage 3 + ≈ 12.5 stage 4 for the
42 recorded of 65 cases + ≈ 30 + 1.76), for 112 case files but only 65 stage-4 cases. Hadoop has fewer case files (66)
but all of them went through stage 4, so ≈ 50 M is the expected size.

**Stated error for phase 1: ±2×** (≈ 25–100 M). The table's low/high show only the spread of HBase's measured rates;
the systematic reasons in §5 are larger than that spread.

## 4. Phase 2 — bracket (weaker)

**HBase's phase-2 (wave-1) token use is not recorded.** `experiments/OOM-exp/hbase/` (`wave1-plan.md`, `README.md`,
`node-requirements.md`, the 11 case folders, `stage3-jira-check/`, `stage3b-client-trigger/`) gives agent structure ("a
fresh agent per stage per case", up to 6 at once; wave 1: 10 true positives, 1 retry) but no token or per-agent cost
figure. The HBase portability log ends with phase-1 stage 4. No other phase-2 token figure exists in the repo. So there is
**no measured per-case phase-2 rate**, and none is invented here. Instead, each phase-2 stage is bracketed by the closest
measured phase-1 stage:

| Phase-2 stage (per case) | Closest measured analogue | Low | Central | High | Why |
|---|---|---|---|---|---|
| Stage 1 — pick and design (one agent, source reading, frozen design) | stage-3 case file, 0.138–0.175 M | 0.14 | 0.15 | 0.18 | same kind of work: read source, write a frozen prediction |
| Stage 2 — verify (one agent, runs on a node) | stage-4 case, 0.25–0.36 M, **× 1–3** (central 2) | 0.25 | 0.60 | 1.08 | phase-2 runs are longer: many arms, 3/3 repeats per arm, several heap sizes, heap dumps; B32's stage-2 agent hit the 5-hour usage limit mid-run (`cases/DataTransfer.vintPrefixed--…/PROGRESS.md`) |
| Stage 3-a — JIRA check (one agent) | stage-5 read, 0.134 M, ½–2× | 0.07 | 0.13 | 0.27 | read-only search and reading, one report |
| Stage 3-b — client trigger (one agent) | stage-5 read, 0.134 M, ½–2× | 0.07 | 0.13 | 0.27 | read-only source analysis, one report |
| **Per case** | | **0.53** | **1.0** | **1.8** | |

| Phase-2 item | Count | Low | Central | High |
|---|---|---|---|---|
| Cases (stages 1, 2, 3-a, 3-b) | 19 | 10.1 | 19.2 | 34.2 |
| 3-b confirm runs (stage-4 case rate) | 2 | 0.5 | 0.6 | 0.7 |
| Kerberos: kit setup (stage-4 case rate) + 3 arms (stage 1 + stage 2 rates each) | 1 + 3 | 1.4 | 2.6 | 4.1 |
| **Phase 2 total** | | **12** | **≈ 22** | **39** |

The phase-2 triage (2026-12-03, 2026-12-06, re-triage, interfaces) is counted once, under phase-1 stage-5 triage (where
the HBase log puts it). **Stated error for phase 2: ±3×** (≈ 7–65 M); it rests on analogues, not on a phase-2 measurement.

## 5. Why the estimate could be off

- **Hadoop's earlier stage-4 protocol differed.** Hadoop's cases (2026-11-06 to 2026-12-06) ran before the method
  changes made in HBase's second stage-4 session (analysis scripts frozen with the design, known-answer inputs, the shared
  `measure-lib`, attempt-N briefs). Hadoop workers wrote more ad hoc harness code, which may cost more; but they also had
  fewer prescribed checks, which may cost less. The direction is unknown.
- **Case complexity.** Hadoop's cluster tiers often need several daemons (HDFS + YARN + MapReduce jobs, NodeManager
  localisation, JobHistory); HBase's often ran standalone or pseudo-distributed. Hadoop stage-4 cases may be costlier
  per case than HBase's median.
- **Retries and interrupted attempts.** ≈ 11 Hadoop stage-4 cases record an interrupted first attempt; how far each got
  before it stopped is not recorded, so it is counted as half a case (0 at low, 1 at high). Stage-2 batches 01–07 were
  re-run. Phase 2 had no retries or false positives, so the phase-2 count is clean, but stage-2 agents were sometimes
  resumed after a stop.
- **Sessions that hit usage limits.** A worker stopped at the limit and resumed (or re-launched fresh) re-reads its
  context; HBase's rates include some of this (orders 5, 6; the stage-5 wave killed at 00:20) but Hadoop had more such
  stops (6 stage-4 results files name the usage limit).
- **Stage-5 reads differ.** HBase's reads ran before its stage-4 results existed (owner decision); Hadoop's readers had
  the stage-4 results in their case files, so they had more to read per read.
- **Single aggregates.** Four of the six phase-1 rates rest on one HBase run each (½–2× applied).
- **Coordinator tokens are excluded** for both systems (§1); the real total is higher by the coordinating sessions' use.
- **Phase 2** has no measured rate at all; its stage-2 multiplier (1–3× a stage-4 case) is a judgement from run length.

## 6. Paragraph for the paper

Hadoop's port did not log tokens; scaled from HBase's measured per-unit cost (stage-3 case files, stage-4 cases,
stage-5 reads and the stage-2 banding rate) and Hadoop's counted workload (19,674 banded units, 66 case files, all 66
verified at runtime, 130 clue reads), we estimate Hadoop's phase 1 at about 50 M tokens (within a factor of two,
25–100 M). Phase 2, whose HBase cost was not recorded either, is bracketed from the closest phase-1 stages at about
20 M tokens for its 19 verified cases and three Kerberos re-runs (within a factor of three). These are order-of-magnitude
estimates, not measurements.
