# Experiments — functionality and flowchart

*Written 2026-11-17; redesigned the same day (owner).* What `capacity-enforcement-exp` (phase 1) and
`OOM-exp` (phase 2) do and how they hand work to each other, with one flowchart. The method of each step
stays in the file each row points to; this page is the map. In prose: [`README.md`](README.md).

> **Rule ([`CLAUDE.md`](CLAUDE.md), 2026-11-17, widened 2026-11-23):** whenever a commit under `experiments/` changes
> the design (a step, agent, playbook, list, vocabulary or hand-off) **or a result number** of either experiment, update
> this page in the same commit: tables and chart plus a change-log line for design; arrow labels and §5.1 for numbers.

## 1. The two experiments

**Phase 1, [`capacity-enforcement-exp/`](capacity-enforcement-exp/README.md)** (Targets 1 + 2; Cassandra
5.0.9, Hadoop 3.4.2, and HBase 2.6.7 since 2026-12-07). It finds the **resource constraints** that are supposed to cap a node's memory or
disk and checks whether usage follows each one (stages 1–4), then reads every filed case for **clues that
could lead to OOM** and writes them as **OOM candidates** (stage 5).
[`entry-restriction-exp/`](entry-restriction-exp/README.md) is a paused phase-1 supplement.

**Phase 2, [`OOM-exp/`](OOM-exp/README.md)** (Target 3; Cassandra, Hadoop since 2026-12-03, and HBase prepared 2026-12-09 with wave 1 approved). An **OOM agent** picks
candidates (and earlier cases worth a retry), writes a case file with a design that should lead to OOM
(stage 1), then a fresh OOM-agent session runs that design and concludes **true positive**, **false
positive** or **retry** (stage 2). Every true positive is then checked read-only against Apache JIRA (stage 3-a) and
for whether an ordinary client could trigger it (stage 3-b).
Only default constraints are considered (rule 2026-11-23).

## 2. Phase 1 — functionality

| Step | What it does | Where |
|---|---|---|
| Stage 1 — CodeQL | Narrows `if` statements structurally to a worklist (no keyword list) | [`stage1-codeql-preprocessing/`](capacity-enforcement-exp/stage1-codeql-preprocessing/README.md) |
| Stage 2 — AI banding | Ranks rows A/B/C/D by name only; rules nothing out | [`stage2-ai-preprocessing/`](capacity-enforcement-exp/stage2-ai-preprocessing/README.md) |
| Stage 3 — autonomous agent | Target only, isolated source copy: traces the constraint, estimates, designs unit + cluster tiers (a non-config variant skips config-type constraints) | [`playbook-autonomous.md`](capacity-enforcement-exp/stage3-ai-deep-read/playbook-autonomous.md), [`playbook-non-config-autonomous.md`](capacity-enforcement-exp/stage3-ai-deep-read/playbook-non-config-autonomous.md) |
| Stage 3 — guided agent | Target + the three rules, enforcement patterns, test-design method | [`playbook-guided.md`](capacity-enforcement-exp/stage3-ai-deep-read/playbook-guided.md) |
| Stage 3 — verdict files | `_INDEX.md`, `predicted-negative/positive.md`, `undetermined.md` | `capacity-enforcement-exp/<system>/stage3-ai-deep-read/` |
| Stage 4 — runtime verification | Design audit, frozen predictions **and frozen analysis scripts** (known-answer inputs + an end-to-end pre-freeze run; a later script change runs beside the frozen one and is an owner call), runs, verdict, outcome class (TP / FP / TN / FN / undetermined); readings through the shared [`measure-lib`](measure-lib/README.md) (HBase from 2026-12-08); feedback amends the case file | [`stage4-runtime-verification/`](capacity-enforcement-exp/stage4-runtime-verification/README.md) |
| Phase 1 retry list | Per system: cases whose stage-4 doubt is unresolved (undetermined, weak with a settleable tier, or a verdict that hinged on a design defect); retry rows `open` → `picked` → `closed`, plus rows waiting for an owner ruling and owner-only rows | `<system>/stage4-runtime-verification/retry-list.md` |
| Stage 4-R — redesign agent | A fresh agent per retry row (never a stage-3 agent) writes the attempt-N design (`results/<stem>--attempt-N-design.md`); stage 4 runs it; the latest attempt's class becomes the case's class; stage-3 estimate unchanged; attempt 3+ needs the owner | [`redesign-playbook.md`](capacity-enforcement-exp/stage4-runtime-verification/redesign-playbook.md) |
| JIRA OOM report | Per system: analysis of the project's JIRA OOM reports (cause patterns, by-design closures); read only | [`jira-mining.md`](capacity-enforcement-exp/stage5-oom-clue-find/jira-mining.md), `<system>/stage5-oom-clue-find/jira-oom-report.md` |
| OOM clue patterns | System-agnostic `CP-<n>` patterns from the JIRA reports and phase-2 true positives | [`oom-clue-patterns.md`](capacity-enforcement-exp/stage5-oom-clue-find/oom-clue-patterns.md) |
| Stage 5 — autonomous agent | Reads one case file (+ stage-4 results), finds clues in its own words; never sees patterns, JIRA or phase 2 | [stage-5 `playbook-autonomous.md`](capacity-enforcement-exp/stage5-oom-clue-find/playbook-autonomous.md) |
| Stage 5 — guided agent | The same, checking each OOM clue pattern | [stage-5 `playbook-guided.md`](capacity-enforcement-exp/stage5-oom-clue-find/playbook-guided.md) |
| Phase 1 OOM candidate list | One row per candidate (`OC-<n>`), agent, patterns, Status written back by phase 2; plus `coverage.csv` | `<system>/stage5-oom-clue-find/phase1-oom-candidates.md` |

## 3. Phase 2 — functionality

| Step | What it does | Where |
|---|---|---|
| Stage 1 — pick and design (OOM agent) | Picks from the candidate list and the retry list (JIRA prior-art check, skips recorded); writes the case file: the phase-1 case file, a frozen design solution, conclusion `pending` | [`oom-agent-playbook.md`](OOM-exp/oom-agent-playbook.md), [`_TEMPLATE-case.md`](OOM-exp/_TEMPLATE-case.md) |
| Technique notes | Convergence (custom / default), combo, bypass: shapes for a design | [`custom-convergence`](OOM-exp/custom-convergence-playbook.md), [`default-convergence`](OOM-exp/default-convergence-playbook.md), [`combo`](OOM-exp/combo-playbook.md), [`bypass`](OOM-exp/bypass-playbook.md) |
| Stage 2 — verify (fresh OOM agent) | Runs the frozen design, records harness and runs, adds the conclusion | oom-agent playbook, [`verification-protocol.md`](OOM-exp/verification-protocol.md) |
| Verdict | **true positive** (OOM, V1–V7 met) / **false positive** (a valid design cannot reach OOM, or OOM only with a non-default constraint) / **retry** | oom-agent playbook "False positive or retry" |
| Scope rule (2026-11-23) | Default constraints only: stage 1 skips a candidate that needs a non-default constraint; budgets follow V7; control/intervention arms may change one | [`verification-protocol.md`](OOM-exp/verification-protocol.md) "Default constraints only" |
| Stage 3-a — JIRA check (fresh session, 2026-11-23) | Each true positive checked read-only against Apache JIRA: match level, issue state, fix in the pinned version, documented source; one label per case | oom-agent playbook, `OOM-exp/<system>/stage3-jira-check/` |
| Stage 3-b — client trigger check (fresh session, 2026-11-23) | Each true positive checked against a client threat model (authenticated non-admin user, native protocol only): lowest privilege, conditions outside the client's control, blast radius; optional confirm runs | oom-agent playbook, `OOM-exp/<system>/stage3b-client-trigger/` |
| Phase 2 retry list | Cases worth another try, with what a better design should change | `OOM-exp/<system>/phase2-retry-list.md` |
| Case index | Every case with its verdict, phase-1 case file, stage 3-a JIRA label and stage 3-b client label | [`OOM-exp/cassandra/cases/_INDEX.md`](OOM-exp/cassandra/cases/_INDEX.md) |

## 4. Links between the experiments

| Link | Direction | Where |
|---|---|---|
| Stage 5 writes OOM candidates; the OOM agent picks from them | phase 1 → 2 | candidate list |
| Stage 2 writes each candidate's verdict back (per-agent true-positive rate) | phase 2 → 1 | candidate list Status |
| A true positive whose shape no pattern covers becomes a new clue pattern | phase 2 → 1 | `oom-clue-patterns.md` |
| A new holder a stage-2 run revealed but did not claim becomes a candidate row (owner-approved, Agent `phase-2 (<ID>)`) | phase 2 → 1 | candidate list |
| Each phase-2 case names its phase-1 case file | phase 2 → 1 | case file §1, `_INDEX.md` |
| A holder a phase-1 stage-4 run recorded beyond its verdict becomes a candidate row (owner-approved, Agent `stage-4 (o<order>)`; from 2026-12-09, first HBase OC-460–463) | stage 4 → candidate list | candidate list |

## 5. Flowchart

Each box holds the step name and, where work is left, a second line **left: …** (from the "+ left" terms of 5.1; never in-progress counts); what each step does is in sections 2–4. Arrow labels carry the **current numbers** as
**Cassandra/Hadoop** (for example `295/26`), as of 2026-12-09, with a third number for **HBase** (`…/…/HBase`) only on
the arrows HBase has reached (started 2026-12-07; an arrow with two numbers has no HBase work yet); **–** = not started for that system. The full breakdown
with sources is in 5.1. **Node markers** (open work, details in 5.2): **orange border** = work at this step waits on an
owner decision; **dashed border** = not started for Hadoop. Solid arrows: the main path. Dotted arrows:
write-back and feedback. Cylinders: lists and files that one step writes and another reads.

```mermaid
flowchart TD
  classDef store fill:#e3eefc,stroke:#3a6fb0,color:#222
  classDef verdict fill:#e2f4e2,stroke:#3a8a3a,color:#222
  classDef owner stroke:#d97706,stroke-width:3px
  classDef storeOwner fill:#e3eefc,stroke:#d97706,stroke-width:3px,color:#222
  classDef hadoopPending stroke-dasharray:6 4

  subgraph P1["Phase 1: capacity-enforcement-exp"]
    S1["Stage 1: CodeQL"]
    S2["Stage 2: AI banding"]
    S3A["Stage 3: autonomous agent<br/>left: 8,355/19,604/10,329"]
    S3G["Stage 3: guided agent"]
    CF[("Phase-1 case files")]
    S4["Stage 4: runtime verification<br/>left: not run 43/0/47"]
    P1RL[("Phase 1 retry list")]
    S4R["Stage 4-R: redesign agent<br/>left: open 25/3/7"]
    JR[("JIRA OOM reports")]
    CPAT[("OOM clue patterns")]
    S5A["Stage 5: autonomous agent<br/>left: 0/1/0"]
    S5G["Stage 5: guided agent<br/>left: 0/1/0"]
    CL[("Phase 1 OOM candidate list")]
  end

  subgraph P2["Phase 2: OOM-exp"]
    RL[("Phase 2 retry list")]
    O1["Stage 1: OOM agent, pick and design<br/>left: open candidates 220/26/249, open retries 2/0/1"]
    CASE[("Phase-2 case files")]
    O2["Stage 2: OOM agent, verify"]
    TP["True positive"]
    FP["False positive"]
    RT["Retry"]
    O3["Stage 3-a: JIRA check"]
    JC[("Stage 3-a JIRA check files")]
    O3B["Stage 3-b: client trigger check<br/>left: confirm runs 4/11"]
    CT[("Stage 3-b client trigger files")]
  end

  S1 -->|"11,228/19,674/10,441 units"| S2
  S2 -->|"units read: 2,860/70/112"| S3A
  S2 -->|"targets: 29/–"| S3G
  S3A -->|"case files: 315/66/112"| CF
  S3G -->|"case files: 29/–"| CF
  CF -->|"run: 301/66/65 (of 344/66/112)"| S4
  S4 -.->|"TP 133/42/55, TN 112/10/3, FN 13/0/0"| CF
  S4 -.->|"rows: 48/20/11 = open 25/3/7, waiting for a ruling 15/11/0, owner only 8/6/0, closed 0/0/4"| P1RL
  P1RL -->|"open 25/3, picked 0/0"| S4R
  S4R -->|"attempt-N designs: 0/0/2"| S4
  JR -->|"issues kept: 246/368; 16 patterns"| CPAT
  CF -->|"files read: 344/65/112"| S5A
  CF -->|"files read: 344/65/112"| S5G
  CPAT --> S5G
  S5A -->|"candidates: 323/117/174"| CL
  S5G -->|"candidates: 350/145/285"| CL

  S4 -.->|"new holder (owner): 0/0/4"| CL
  CL -->|"candidates: 740/270/463, open 220/26/234, picked 0/0/0, true positive 102/19/10"| O1
  RL -->|"retry rows: 26/0/1, open 2/0/1, deferred 1/0/0, picked again 0/0/0"| O1
  O1 --> CASE
  CASE -->|"cases: 82/19/11"| O2
  O2 -->|"55/19/10"| TP
  O2 -->|"4/0/0"| FP
  O2 -->|"23/0/1"| RT
  RT --> RL
  O2 -.->|verdict| CL
  O2 -.->|new holder| CL
  TP -.->|new pattern| CPAT
  TP -->|"checked: 56/19/10 (55 + R15-B)"| O3
  O3 -->|"known 25/15/7, fixed upstream 1/0/0, documented 5/0/0, new 25/4/3"| JC
  TP -->|"checked: 56/19/10 (55 + R15-B)"| O3B
  O3B -->|"alone 39/14/7, conditional 16/5/3, admin 1/0/0; confirmed 35/2/4"| CT

  class CF,JR,CPAT,CL,RL,P1RL,CASE,JC,CT store
  class S4,O2,O3,O3B owner
  class S3G hadoopPending
  class TP verdict
```

Notes on the chart:

- **Stage 5 never chases a clue** and phase-1 agents never read phase-2 results; the only phase-2 signal
  that reaches phase 1 is a new clue pattern, which only the guided agent reads.
- Per-system progress (what has run, when, on which nodes) is in 5.1 and 5.2; it is not repeated here.

### 5.1 Results snapshot (as of 2026-12-09)

Each step is written as **in = out + … + left**, Cassandra and Hadoop separately, and every sum closes. Counts are
recomputed from the data files named (where a README or handoff states an older count, the data file wins); refreshed
in the same commit as any result change (rule in [`CLAUDE.md`](CLAUDE.md)). Paths are under
`capacity-enforcement-exp/` unless they start with `OOM-exp/` or `codeql-queries/`.

#### Phase 1 — `capacity-enforcement-exp`

**Stage 1, CodeQL: result rows → units** (`codeql-queries/results/<sys>/`, gitignored; unit ids from
`codeql-queries/scripts/make-stage2-batches.py`). Narrowed rows are one unit each; helper-guarded rows collapse to one
unit per helper; enforcement rows to one per comparison/call key, verdict rows to one per verdict method; capacity-set
rows are one unit each.

| Query | Cassandra rows → units | Hadoop rows → units | HBase rows → units (2026-12-07) |
|---|---|---|---|
| NarrowedIfStatements | 4,489 → 4,489 | 9,269 → 9,269 | 4,861 → 4,861 |
| HelperGuardedIfStatements | 1,099 → 300 | 1,573 → 415 | 1,671 → 326 |
| EnforcementPlaces, comparison or call | 4,212 → 3,482 | 4,481 → 3,677 | 2,546 → 2,129 |
| EnforcementPlaces, verdict | 1,340 → 465 | 2,251 → 1,194 | 1,089 → 473 |
| CapacitySetPlaces | 2,492 → 2,492 | 5,119 → 5,119 | 2,652 → 2,652 |
| **Total** (`if` corpus + extension) | **13,632 → 11,228** (4,789 + 6,439) | **22,693 → 19,674** (9,684 + 9,990) | **12,819 → 10,441** (5,187 + 5,254) |

**Stage 2, banding** (`<sys>/stage2-ai-preprocessing/bands.csv`): units = A + B + C + D.

| | A | B | C | D | Units |
|---|---|---|---|---|---|
| Cassandra `if` corpus / extension | 134 / 90 | 174 / 124 | 94 / 307 | 4,387 / 5,918 | 4,789 / 6,439 |
| **Cassandra** | 224 | 298 | 401 | 10,305 | **11,228** |
| Hadoop `if` corpus / extension | 90 / 110 | 170 / 272 | 489 / 615 | 8,935 / 8,993 | 9,684 / 9,990 |
| **Hadoop** | 200 | 442 | 1,104 | 17,928 | **19,674** |
| HBase `if` corpus / extension (2026-12-07) | 57 / 73 | 90 / 117 | 213 / 336 | 4,827 / 4,728 | 5,187 / 5,254 |
| **HBase** | 130 | 207 | 549 | 9,555 | **10,441** |

**Stage 3, deep read — units** (Cassandra: `cassandra/stage3-ai-deep-read/` set CSVs, band-D progress CSVs,
`band-d-noncfg-processed.md`; Hadoop: `hadoop/status.py`, the two `queue.csv`).

- **Cassandra: 11,228 = read 2,860 + already a case target, not re-read 13 + queued, not read 2,437 + not queued 5,918.**
  - read 2,860 = `if` A–C 402 (pre-existing targets 65, set A 168, set B 169) + band-D set B 2,193 + band-D set A helpers
    30 + extension orders 1–239 except the existing cases at 75, 149, 153 and 190 (235 rows);
  - read 2,860 = became a case target **393** (65 + 163 + 27 + 88 + 50) + judged not a case **2,467** (set A config-type skips
    5, set B judged without write-up 169, band-D helpers 3, band-D set B refused 2,105, extension covered 185);
  - extension 235 = band A batch 1 (orders 1–53: 10 written up + 43 covered) + batch 1 of 2026-11-24 (orders 54–134 less
    75: 20 written up + 60 covered) + batch 2 of 2026-11-24 (orders 135–239 less 149, 153, 190: 20 written up + 82 covered);
  - not re-read 13 = 6 extension anchors (not in `writeup-set-ext.csv`) + 7 extension rows already a case target;
  - queued, not read 2,437 = band-D set A 2,164 + extension band C 273 (orders 240 on); not queued = extension band D 5,918.
- **Hadoop: 19,674 = read 70 + queued, not read 10,611 (Yang 8,930, Jingsong 1,681) + not queued 8,993** (extension band D).
  Read 70 = became a case 66 (Yang 1, Jingsong 65: queue orders 1–65) + not a case 4 (Yang's rechecks that stayed in band D).
- **HBase: 10,441 = read 112 + queued, not read 774 (Jingsong, bands A–C incl. 18 anchors; from order 131) + not queued 9,555**
  (band D; `hbase/status.py`, `hbase/stage3-ai-deep-read/jingsong/queue.csv`, 2026-12-07). Read 112 = became a case 112 (orders 1–112).

**Stage 3 — case files** (`<sys>/stage3-ai-deep-read/_INDEX.md` §1; §2's "58" is stale).

| Cassandra source | Files | Guided | Positive / negative / undetermined |
|---|---|---|---|
| Before the two-set job (2026-10-22) | 58 | 29 | 42 / 16 / 0 |
| Set A, autonomous write-ups | 125 | 0 | 22 / 103 / 0 |
| Set A, non-config agent | 27 | 0 | 13 / 14 / 0 |
| Band-D set A helpers, non-config job | 27 | 0 | 0 / 27 / 0 |
| Band-D set B, advisor run | 57 | 0 | 50 / 0 / 7 |
| Extension, band A batch 1 | 10 | 0 | 10 / 0 / 0 |
| Extension, batch 1 of 2026-11-24 (orders 54–134) | 20 | 0 | 13 / 7 / 0 |
| Extension, batch 2 of 2026-11-24 (orders 135–239) | 20 | 0 | 9 / 11 / 0 |
| **Total** | **344** (autonomous 315 + guided 29) | **29** | **159 / 178 / 7** |

Hadoop: **66** case files = autonomous 66 = positive 54 + negative 11 + undetermined 1 (Yang 1 negative; Jingsong 65 = batch of 2026-11-06
3 + 2, batch 1 of 2026-11-24 (orders 6–25) 15 + 5, batch 2 of 2026-11-24 (orders 26–45) 18 + 2, batch of 2026-12-03 (orders 46–65, complete) 18 + 1 + undetermined 1).

HBase: **112** case files = autonomous 112 = positive 103 + negative 9 (Jingsong, all band A: batch 1 of 2026-12-07, orders 1–10, client-side, 9 + 1; batch 2, orders 11–20, client request/RPC caps, space quota, SASL frame, replication-peer file, RPC buffer pool, 9 + 1; batch 3, orders 21–30, ZStandard dictionary size, procedure-WAL slots, on-heap block caches (LRU, AdaptiveLRU), 9 + 1; batch 4, orders 31–40, on-heap block caches (LRU, TinyLFU) and BucketCache, 10 + 0; batch 5, orders 41–50, RPC server call queues, request frame and outbound-byte caps, 10 + 0; batch 6, orders 51–60, RPC call-queue count/byte caps, master local region flush, MOB file cache, master fatal-report buffer, 10 + 0; batch 7, orders 61–70, space quotas and the memstore MSLAB chunk pool, 7 + 3; batch 8, orders 71–80, memstore flush/blocking sizes, in-memory flush, cell size, free-heap floor, MSLAB max allocation, 8 + 2; batch 9, orders 81–90, scanner result-size caps and global memstore high/low marks, 9 + 1; batch 10, orders 91–100, global memstore marks in off-heap mode, scanner result-size and row-size caps, 10 + 0; batch 11, orders 101–112, row-size cap, store-file list file, replication read-ahead buffers, WAL-split buffer, 12 + 0); stage 4 not run yet (environment ready on pc75, pc99 since 2026-12-07).

**Stage 4, runtime verification** (`_INDEX.md` outcome column, `stage4-runtime-verification/results/`).

- **Cassandra: 344 = run 301 + not run 43.**
  - run 301 = TP 133 + FP 0 + TN 112 + FN 13 + undetermined 13 + weak 30 (TP 16, TN 13, FN 1). Undetermined-estimate rule
    of 2026-12-07 (an `undetermined` estimate counts as negative once the effect is settled): FN 13 includes 5 and TN 112
    includes 1 (`memtable_cleanup_threshold`) from an undetermined estimate; `hints_PAGE_SIZE` stays undetermined (unit tier
    not settled). Tier rule of 2026-12-07 (
    a tier settles only with Confirmed or Refuted: `internode_application_send_queue_capacity`,
    `native_transport_max_request_data_in_flight(_per_ip)`, `max_compaction_flush_memory_in_mb` and `cdc_total_space`
    (C 202) true positive → weak true positive; `prepared_statements_cache_size` false negative → undetermined); 57 and 64 (weak true positive)
    ran in the 2026-11-25 node session, filed 2026-11-29; 70 (false negative: per-IP bypass by reconnecting) and 145 (true
    negative) ran 2026-11-29, then 137 (true positive), 167 (true negative), 158, 169, 172, 173, 180, 202 (true positive), 208 (true negative); 181 (true negative, ran 2026-11-29 on `pc72`, stage 5 and filing 2026-12-02); 219 (false negative by owner ruling 2026-12-03: the guardrail with a UDF bypass; rerun 2026-12-02 on `ms0611`), 205 (true positive, `ms0604`), 212 (false negative by owner ruling 2026-12-03: the hints-file cache drop counts as caps only on some paths; `pc72`), 235 (true negative: cluster attempt 2 with the owner-ruled drain design, 2026-12-03, `ms0617`), 207 (true positive per case: P1 and P3 cap, P3 with a superuser/LWT bypass, P2 true negative; `ms0625`), 239 (weak true negative by owner ruling 2026-12-03: cluster Partial; `ms0611`), 237 (true negative, `ms0604`), 238 (true negative, `pc72`), 236 (true negative; unit `ms0611`, cluster rerun `ms0617`);
  - not run 43 = `none`-type cases awaiting the owner's decision 29 + cases with a constraint type but no stage-4 run
    recorded 14; extension batch 2 of 2026-11-24 is complete (the 2026-11-29 session stopped at the usage limit before
    finishing 205, 207, 212, 219; they were rerun fresh on 2026-12-02 with 235–239).
- **Hadoop: 66 = run 66 + waiting 0**; run 66 = TP 42 + TN 10 + undetermined 5 + weak 9 (TP 7, TN 1, FN 1: H 54, undetermined estimate counted as negative, 2026-12-07). Orders 32–44 ran in the
  2026-11-25 node session and were filed 2026-11-29: true positive 10, weak true positive 2 (37, 43), true negative 1 (39);
  order 45 ran 2026-11-29 on `pc82`: true negative (owner call on the effect wording); order 46 ran 2026-12-03 on `pc91`: true positive; order 47 on `pc72`: weak true positive (cluster Not confirmed: failing tasks retried 4× and short tasks escape the kill at default intervals); order 48 on `pc82`: true positive (directory/archive bypass); order 49 on `pc75`: true positive (archives counted compressed); order 50 on `pc72`: weak true negative (cluster missed one band by the NodeManager `.crc` files); order 51 on `pc91`: undetermined (the cap held at both tiers; a heap-ratio band and the g−1 group count missed); order 52 on `pc82`: undetermined (cluster Confirmed — caps; unit repetition check missed in a shared JVM); order 53 on `pc72`: weak true positive (cluster did not settle: lifetime peak vs one baseline reading); order 54 on `pc75`: undetermined (estimate `undetermined`; unit caps only while merging keeps pace, cluster paced band missed); order 56 on `pc82`: true positive (move-pending entries bypass the cap); order 55 on `pc72` (run 2026-12-03, evaluated 2026-12-05): true positive; order 57 on `pc75` (cluster 2026-12-03, unit 2026-12-05 after amendments A5/A6): true positive (counts events, not bytes); order 58 on `pc82` (2026-12-05): true positive (stored record capped, RM heap follows the message; cluster heap-ratio band missed — owner call); order 59 on `pc91` (2026-12-05): undetermined (cluster Confirmed — caps; unit heap ratio 4.64 below the frozen 5–13 band — owner call); order 61 on `pc72` (2026-12-05): true positive (free-space floor held within 83 MiB; enforced by node UNHEALTHY and container kill); order 63 on `pc72` (2026-12-05): true positive (log dir stops at L + one check interval; −109 kill); order 60 on `pc75` (2026-12-05): undetermined (cluster Confirmed — caps; unit per-entry size 96.3 B just past the frozen 96 B band edge — owner call); order 62 on `pc82` (2026-12-05/06): weak true positive (unit Confirmed — caps; cluster NM heap bands missed by a retained heartbeat copy — owner call); order 64 on `pc72` (2026-12-05): true positive (total-limit kill, overshoot ≤ 3.4 MB; at the defaults it can fire only with ≥ 11 log dirs); order 65 on `pc82` (2026-12-06): weak true positive (unit Confirmed — caps only on some paths, boundary exact; cluster bands counted 2 writes per app, the RM makes 3 — owner call).
- **HBase: 112 = run 65 + not run 47** (orders 66–112; 2026-12-08 23:25; owner stopped new cases for HBase phase 2, the six running finish); run 65 (Jingsong; orders 1–41
  2026-12-07 23:08 to 2026-12-08 13:20 on `pc75`, `pc99`, `pc72`; orders 42–65 from 2026-12-08 17:55, also on `pc82`,
  `pc85`, `pc89`, `pc91`) = TP 55 + weak TP 3 (1 `hbase.client.write.buffer`, 30 `hfile.block.cache.size` setMaxSize-2, 33
  `hbase.tinylfu.max.block.size`) + TN 3 (2, 23, 64) + weak TN 1 (14) + undetermined 3 (3, 16, 26: heap or instrument artefacts);
  TP 48 includes 42 and 45 settled at attempt 2 (attempt 1 weak TP and undetermined) and 43, 44, 46 by owner rulings of
  2026-12-08 on post-reading corrections (strict reading: weak TP; PAPER-PLAN §6.1), and 54, 56 by owner rulings of 2026-12-08 on a second freeze / post-reading heap change with every arm re-run (strict reading: weak TP);
  owner calls and upstream/doc candidates in `hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md` and `case-notes.md`.
- **Phase 1 retry list** (created 2026-12-07; `<system>/stage4-runtime-verification/retry-list.md`): **Cassandra 48 =
  open 25 + waiting for an owner ruling 15 + owner ruling only 8; Hadoop 20 = open 3 (H 3, 13, 47) + waiting 11 + owner
  only 6; HBase 11 = open 7 (orders 1, 3, 14, 16, 26, 30, 33) + closed 4 (44, 46 by owner ruling; 42, 45 at attempt 2 → true positive; 2026-12-08)**; picked 0/0/0, closed 0/0/4; settled at attempt ≥ 2: 0/0/2. Not listed: C 239 and two weak true positives whose
  cluster found a real bypass (no design would change them). The undetermined-estimate rule resolved 6 owner-only rows
  and moved `hints_PAGE_SIZE` to open (2026-12-07).

**JIRA OOM report** (`<sys>/stage5-oom-clue-find/jira-oom-survey.csv`).

- **Cassandra: 604 = kept 246 + excluded 358**; kept 246 = Fixed 120 + open 45 + by design or invalid 45 + duplicate or
  cannot reproduce 36.
- **Hadoop: 961 = kept 368 + excluded 593**; kept 368 = Fixed 201 + unresolved 97 + by design or invalid 35 + duplicate or
  cannot reproduce 35.

**OOM clue patterns** (`stage5-oom-clue-find/oom-clue-patterns.md`): **16** = from Cassandra's report only 13 (CP-1–7,
9–14) + from Hadoop's only 2 (CP-15, CP-16) + from both 1 (CP-8) + added by phase 2 0.

**Stage 5, clue find** (`<sys>/stage5-oom-clue-find/coverage.csv`, `phase1-oom-candidates.md`).

- **Cassandra:** case files read 344 of 344 by each agent (coverage.csv has 689 rows = 344 + 344 + 1 placeholder row); files with
  at least one candidate: autonomous 214, guided 231.
- **Candidates 740** (OC-1–740), agent × Status:

| Agent \ Status | Open | Picked (phase-2 stage 1) | True positive | Covered | Retry | Skipped | Total |
|---|---|---|---|---|---|---|---|
| Autonomous | 87 | 0 | 43 | 124 | 0 | 69 | 323 |
| Guided | 115 | 0 | 29 | 121 | 1 | 84 | 350 |
| Legacy (migrated lists) | 17 | 0 | 27 | 5 | 1 | 12 | 62 |
| Phase-2 | 1 | 0 | 3 | 0 | 1 | 0 | 5 |
| **Total** | **220** | **0** | **102** | **250** | **3** | **165** | **740** |

  Covered 250 = by a true positive 216 + by a retry later re-tested as a true positive 16 (B14 → R13 7, B18 → R21 4,
  B11 → R12 2, U6 → R15 2, U5 → R14 1) + by a retry still retry 9 (B7 6, R8 3) + by a false positive 9 (B1 6, C3 3).
  Skipped 165 (triage lists of 2026-11-18 and 2026-11-20 closed, 2026-11-24) = needs a non-default constraint 82 + disk-only
  or too slow 33 + duplicate of a case 31 + needs corrupt input 4 (disk- or peer-side) + duplicate of an open row 3 (OC-511 → OC-417; OC-93, OC-512 → OC-86 by the interface analysis of 2026-12-07 (`*/stage5-oom-clue-find/runs/interfaces-2026-12-07.md`, owner rule "reachable interfaces"); re-triage of 2026-12-07 under the malicious-user rule (`*/stage5-oom-clue-find/runs/retriage-2026-12-07-malicious-user.md`, applied 2026-12-07, owner)) + overshoot of one item already capped 6 + small 4 + a
  caveat, not a memory mechanism 2. Wave 7 wrote back the 23 picked rows: true positive 22 (B27 12, B25 2, B26 2, B29 2,
  R24 2, B28 1, U17 1) + retry 1 (U16, OC-578); OC-479 moved from retry (B22) to true positive (R24); OC-5 stays true
  positive (B8; R23). Open 223 includes OC-86 (forged internode `READ_RSP`/mutation lengths, network peer; re-opened by the interface analysis of 2026-12-07 (`*/stage5-oom-clue-find/runs/interfaces-2026-12-07.md`, owner rule "reachable interfaces")), the phase-2 rows OC-738–740 (internode declared counts; per-forged-peer handlers kept; forged gossip state, dedicated cluster only) from the same analysis, and OC-417 (forged paging-state row mark, login role; re-opened by the re-triage of 2026-12-07 under the malicious-user rule (`*/stage5-oom-clue-find/runs/retriage-2026-12-07-malicious-user.md`, applied 2026-12-07, owner)). Retry 3 = OC-2 (B7), OC-140 (U6), OC-578 (U16).
- **Hadoop:** case files read 65 of 66 by each agent (Jingsong's orders 1–65; coverage.csv has 130 rows);
  not read 1 = Yang's 1 of 2026-11-06; files with at least one candidate: autonomous 55, guided 59.
  **Candidates 270** (`hadoop:OC-1`–`OC-270`) = autonomous 117 + guided 145 + phase-2 8 (OC-263–265, from the U4 and C7 designs, 2026-12-06; OC-266, from the S1 design, 2026-12-07; OC-267, the IPC Responder's retained response trees, from S1's post-verdict diagnostic A4, 2026-12-07; OC-268 forged fsimage loaded at the next NameNode start (counts only with stable reproduction) and OC-269 DataNode op header with no size cap, from the interface analysis of 2026-12-07 (`*/stage5-oom-clue-find/runs/interfaces-2026-12-07.md`, owner rule "reachable interfaces"); OC-270 completed applications keep the AM launch context, from U12's §4, owner-approved) = open 26 + picked 0 + true positive 19 (OC-270 → B33, 2026-12-08; OC-267 → U31, 2026-12-07; OC-268 → U34, 2026-12-08, owner rule "every restart fails, 3/3" met; OC-269 → B32, 2026-12-08; OC-266, S1's, is also picked again as B30 at stage 1, owner 2026-12-07; OC-25 → C1, OC-145 → U2, 2026-12-05; OC-24 → U3, OC-33 → C5, OC-28 → U6, 2026-12-06; OC-124 → U4, OC-183 → B8, OC-151 → C7, OC-141 → B9, OC-184 → B10, OC-266 → S1 (which also stacks OC-141), OC-238 and OC-237 → U11, OC-198 → U12, 2026-12-07; OC-251 → B13, 2026-12-08) + skipped 173 + duplicate 51 + closed (covered by C1) 1. Skipped 173 = NFS gateway out of scope 44 (owner 2026-12-03) + duplicate of C1 or U2 2 (OC-27, OC-147) + the triage of 2026-12-03's proposed skips 92 (`hadoop/stage5-oom-clue-find/runs/triage-2026-12-03.md`, applied 2026-12-06, owner: feature off or non-default constraint 59 (OC-22 re-opened and OC-100 its duplicate by the re-triage of 2026-12-07 under the malicious-user rule (`*/stage5-oom-clue-find/runs/retriage-2026-12-07-malicious-user.md`, applied 2026-12-07, owner)), corrupt input 4, too slow 13, overshoot of one capped item 2, small 9, by design 3) + the triage of 2026-12-06's proposed skips 37 (`runs/triage-2026-12-06.md`, OC-188–262, applied 2026-12-06, owner: feature off or non-default constraint 21, disk-only or too slow 2, overshoot of one capped item 2, small or self-limited 12 (OC-213 moved here from corrupt input by the re-triage: only the submitter's own AM, owner rule 2026-12-07; OC-216 its duplicate)); duplicate 51 = rows of an open holder group (26 from the 2026-12-03 triage's §1, 23 from the 2026-12-06 triage's §1, OC-188/189 of OC-185 among them) + 2 from the re-triage of 2026-12-07 (OC-100 → OC-22, OC-216 → OC-213); closed 1 = OC-126 (covered by C1). Open 33 = one row per distinct holder: OC-1–187 13 (incl. OC-22, re-opened 2026-12-07) + OC-188–262 14 (ranked in the 2026-12-06 triage; ranks 1–2, OC-238 and OC-198, are wave-1 ranks 11–12; the 4 JobHistory-server holders OC-224, OC-202, OC-226, OC-225 are in scope, owner 2026-12-06) + OC-263–265 3 and OC-268–270 3 (phase-2 rows, not triaged).
- **HBase** (2026-12-08, before stage 4 by owner decision 2026-12-07; `hbase/stage5-oom-clue-find/`): case files read 112 of 112 by
  each agent (coverage.csv has 224 rows); files with at least one candidate: autonomous 100, guided 111.
  **Candidates 459** (`hbase:OC-1`–`OC-459`) = autonomous 174 + guided 285 = open 256 + skipped 203. The triage of 2026-12-08
  (`hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md`) groups them into 82 holders (84 before off-heap variants were merged, owner
  ruling 7); applied 2026-12-08 after the owner's rulings on 8 of its 9 calls: skipped 203 rows (52 holders: feature off by default 103,
  peer groups not reopened 14, capacity changed from default 14, attacker's own process 40, overshoot of a capped item 12, needs an RS
  crash first 12 (WAL split, ruling 6), small 3, operator/disk input 3, too slow 2); open 256 rows (30 holders: 21 need no ruling, 9 open
  on a ruling: MOB/BASIC compaction, bulk load, replication peers OC-419/OC-420 reopened, victim clients OC-7/OC-66 as malicious user);
  client type 19 holders malicious, 11 careless; wave-1 top 10 unchanged (OC-288, 232, 219, 196, 181, 314, 411, 243, 309, 176); the
  FIFO-scheduler call is still open. **Added 2026-12-09** (owner-approved, from stage-4 findings, Agent `stage-4 (o<order>)`): OC-460
  (o56, new holder, wave-1 rank 11), OC-462 (o50, new holder, wave 2), OC-461 (o48, OC-176's group), OC-463 (o51, OC-196's group):
  **candidates 463 = open 260 (32 holders) + skipped 203.** Wave 1 approved 2026-12-09: the top 10 + OC-460
  (`OOM-exp/hbase/wave1-plan.md`). **Phase-2 stage 1 (2026-12-09):** picked 11 (OC-288 → B1, OC-232 → B2, OC-219 → B3,
  OC-196 → B4, OC-181 → U5, OC-314 → B6, OC-411 → C7, OC-243 → S8, OC-309 → B9, OC-176 → C10, OC-460 → B11): **candidates 463 = open 234 + picked 0 + retry 1 (OC-176 C10) + true positive 10 (OC-288 B1, OC-314 B6, OC-219 B3, OC-181 U5, OC-232 B2, OC-309 B9, OC-411 C7, OC-243 S8, OC-196 B4, OC-460 B11) + closed 15 (covered by B3 1, S8 4, B4 10; owner 2026-12-09) + skipped 203.**

#### Phase 2 — `OOM-exp` (Cassandra; Hadoop started 2026-12-03; HBase started 2026-12-09)

**Inputs:** candidates 740 (open 220, picked 0, above). **Retry list** (`OOM-exp/cassandra/phase2-retry-list.md`): **26
rows = closed 23 + picked again 0 + open 2 + deferred 1** (open: U16, R25, both 2026-11-24; deferred: B31, larger heaps, retried only if more instances are needed, owner 2026-12-08). Closed 23 = re-tried → true positive 9 (+ B22 →
R24) + a true positive re-opened → true positive 1 (B8 → R23) + re-tried → retry again 7 (+ R19 → R25) + re-tried → split
(U6 → R15) 1 + covered by the default re-tests (R2–R4) 3 + C3 false positive 1 + disk-paused skip 1.

**Stages 1–2, verdicts** (`OOM-exp/cassandra/cases/_INDEX.md`; verdicts matched with and without bold).

- **Hadoop** (`OOM-exp/hadoop/cases/_INDEX.md`, started 2026-12-03): **case files 19 = verified 19 + at stage 1–2 0**; verified 19 = true positive 19 + false positive 0 + retry 0 (2026-12-08: **B33** (OC-270, renamed from U33 on 2026-12-08; bypass · accounting mismatch: each completed or killed application keeps its whole AM launch context in the stale PB `proto` after YARN-65's `clearUnusedFields`, ≈ 181.6 MB per app against a count-only cap of 1,000 apps; one job submitter alone, no queuing: RM OOM at k = 8 completed apps at 2 GiB 3/3, k = 137 at the JVM-default 30.0 GiB 3/3 (2 OOM, 1 service loss ≈ 37 min of full GC); rebuilding the proto at completion removes it) **true positive**; **B32** (OC-269, renamed from U32 on 2026-12-08; bypass · late check; first filed as unprotected accumulation: raw TCP connections to the DataNode port 9866, with no NameNode and no user, trickle never-finished op headers that the DataNode keeps whole (shaded protobuf, no size limit, no SASL or block token first): k = 15 connections at 2 GiB 3/3 (xceiver, accept-loop and block-pool OOMs, other users' writes fail), k = 183–185 at the JVM-default 30.0 GiB 3/3; a 64 KiB header cap removes it) **true positive**; **U34** (OC-268, unprotected accumulation: an unauthenticated client learns the storage info and txid from a 403 and a 409, uploads a 127-B fsimage declaring 2³¹ − 1 `SECRET_MANAGER` keys to `/imagetransfer`, and every later NameNode start fails with `Requested array size exceeds VM limit`, exit 1: 9/9 starts at 2 GiB and 9/9 at the JVM-default 30.0 GiB; controls 0/27; validating counts on upload removes it) **true positive**; stage 2 of 2026-12-06: U3 (OC-24, RM halt on a claimed token length) **true positive**; C5 (OC-33, DataNode declared-size packet buffer per trickling write) **true positive**; U6 (OC-28, NameNode `responseQueue` × a client that never reads: OOM at k ≈ 2,068 queued calls at 2 GiB, ≈ 31,320 at the default heap, RPC service dead or NameNode exit) **true positive**; U4 (OC-124, `setAcl` entry names interned forever in `SerialNumberManager.USER`: caught handler OOM at k = 17 calls at 2 GiB, 278–307 at the default heap; after a restart, edit replay restores the table and the next call kills the NameNode) **true positive**; B8 (OC-183, NodeManager shuffle `IndexCache` × variant map-ID keys charged 24 B but holding 8,289 B each, the first Hadoop bypass true positive: NodeManager OOM and exit at 1–3 GiB, boundary (3, 3.5] GiB, ≈ 3.65 GB pinned at larger heaps) **true positive**; C7 (OC-151, user xattrs on many files outside every count and quota, ≈ 527 KB per file: NameNode OOM at k ≈ 3,420 files at 2 GiB, ≈ 46,514 at the default heap, then exit or RPC dead; quotas and snapshots do not stop it) **true positive**; B9 (OC-141, concat-built file of 2^20 blocks bypasses `max-blocks-per-file`; 10 whole-file `getBlockLocations` callers ≈ 1.40 GB each: caught handler OOM at 2–16 GiB, NameNode exit in 1 of 3 2-GiB runs, no OOM at the default heap — boundary (16, 30.0] GiB) **true positive**; B10 (OC-184, shuffle index loaded into the heap before the cap check, and an `int` counter that wraps: caught OOM per fetch at 2 GiB to the default heap; one 2 GiB entry wraps the counter, the cache fills the heap and the NodeManager exits at 4 GiB 3/3 and 8 GiB) **true positive**; stage 2 of 2026-12-07: S1 (OC-266 stacked on OC-141's holder, the first Hadoop combo: 10 handlers × `getBatchedListing` of 100 paths, each with its own `dfs.ls.limit` location budget, × a concat-built 49,152-block file: NameNode OOM at 453–557 s at the default 30.0 GiB heap 3/3, no call answered; each layer removed gives no OOM 0/9, 2 calls narrowly; one location budget per call (I1) fixes it; 5 owner calls in its §4) **true positive**; U11 (OC-238, with OC-237 as arm A-LIST: a job submitter's kill messages of any length kept twice per killed app until 1,000 newer apps complete: ResourceManager OOM and exit 255 at k = 28 kills at 2 GiB 3/3, 371–446 at the default heap 3/3; also by REST as the unauthenticated `dr.who`, the AM unregister path and 16 concurrent app-list calls; a 64 Ki-character cap fixes it) **true positive**; U12 (OC-198, each queued app's whole AM launch context kept, ≈ 181.5 MB of heap per 16 MiB request: ResourceManager OOM at k = 8 queued apps at 2 GiB 3/3, 136–137 at the default heap 3/3; killed apps keep it too (new holder OC-270); the Router's 1 MB context check run in the RM fixes it) **true positive**; B13 (OC-251, a job submitter's container fills its own log dir with `*stderr*`-named files and exits 1; the NodeManager lists them and joins every name into the exit message before the 10,000-character diagnostics cap: NodeManager OOM at 800k files 3/3 at 2 GiB (exit 255 in 2), controls 0/3, pattern `stderr` (I3) 0/3; the kept-array bypass part is measured but stays candidate, its trim fix held 2/3) **true positive** (2026-12-08); B30 (OC-266 standalone, S1's batched-listing layer on legal 10,000-block files, no concat: 10 calls × 100 files of 10,000 blocks, each path with its own `dfs.ls.limit` budget, 1,000,000 `LocatedBlock`s per call: NameNode caught handler OOM at 8 GiB 3/3 in the first wave (130–160 s, no call answered); 2/4/12/16 GiB OOM, no OOM at the default 30.0 GiB heap; boundary (12, 16] GiB for its own holder, (16, 30.0] GiB by the pre-registered rule; one path per call, 2 calls, one budget per call (I1) 0/3 each) **true positive**; U31 (OC-267, found by S1's post-verdict diagnostic A4: the IPC Responder keeps the whole response of each kept-open connection's last Responder-written call, `RpcCall.rv` on the write-selector key's attachment, a regression of HADOOP-8986 through HDFS-13665; any user, `getBlockLocations` on a legal 10,000-block file, a slow-reading client keeping connections open: 7.28 MiB per connection, NameNode caught handler OOM at the default 30.0 GiB heap 3/3 at k = 3,209–3,212 connections (2 GiB 209, 8 GiB 847); 0.7·k connections, close after each answer and `rv = null` after the write (I1) 0/3 each; the stock client kept 75 of 300 on loopback) **true positive**); C1 and U2, both `deployment`, stage 2
  finished 2026-12-05, 3-a/3-b checked 2026-12-06 (below): C1 (`hadoop:OC-25`, NameNode RPC reader buffers × stalled connections:
  NameNode OOM and exit at k = 15 at 2 GiB, ≈ 206–209 at the shipped default heap) and U2 (`hadoop:OC-145`, per-handler
  audit builders retained after denied concats: handler OOM at call 3 at 2 GiB, 10–14 at the default heap; caught by
  `ipc.Server`, NameNode stays up with the heap pinned — a caught OOM counts, owner 2026-12-06).
  **Hadoop stage 3-a / 3-b** (`OOM-exp/hadoop/stage3-jira-check/`, `stage3b-client-trigger/`, started 2026-12-06): checked
  19 of 19 (C1, U2 2026-12-06; the other 17 2026-12-08; the third batch of 2026-12-08: B32 3-a known-fixed (incomplete), partial HDFS-10312 (owner 2026-12-08), 3-b alone · unauthenticated client; B33 3-a known-fixed (incomplete), exact YARN-65, 3-b alone · job submitter; U34 3-a known-open, partial HDFS-3346 (owner 2026-12-08), 3-b given NameNode restart · unauthenticated client; the breakdown that follows covers the first 16): 3-a new 4 (U2, U3, U4, C5) + known-open 4 (U6 exact HADOOP-18389;
  B8, B10 partial MAPREDUCE-7277; U11 partial YARN-1551) + known-fixed (incomplete) 7 (C1; C7 partial HDFS-2006/HDFS-8900;
  B9, S1, B30 partial HDFS-5788; U12 partial YARN-65; B13 partial YARN-8609) + U31 (exact HADOOP-8986, fixed in 2.0.3 and regressed through HDFS-13665's `RpcCall.rv`: filed as known-fixed (incomplete), on the merits a regression; owner call) = 8; mentioned 12 = exact 2 + partial 10;
  documented 0; 3-b alone 11 = unauthenticated client 3 (C1, C5, U11 by code: REST as `dr.who`) + any user name 6 (U2, U4,
  U6, C7, S1, U31) + job submitter 3 (U3, B10, U12); given a condition 4 (heap boundary: B8 NodeManager ≤ 3 GiB, B9 and B30
  NameNode ≤ 16 GiB, B13 NodeManager ≤ 2 GiB); confirm runs 0 (recommended: C5 T-noNN, U4 WebHDFS as
  `dr.who`, B8 and B10 victim jobs, U11 A-REST-full, U12 T-self-def, B13 T1-2G with a victim job, B30 R3-def optional, U31 ST-net). **Kerberos arms** (W2, TODO A7; 2026-12-09, `pc26`, MiniKdc, `OOM-exp/hadoop/kerberos/`): C1 pre-auth under Kerberos 3/3 (k = 15, NameNode exit); B32 SASL step-1 OOM with no credential 5/6 strict, 5/5 lenient (owner call 1 accepted 2026-12-09), DataNode exit 6/6; C5 any user name 3/3 (k = 116), no-credential peer refused 1/1; 3-b levels unchanged.
  Retry list: 0 rows.
- **HBase** (`OOM-exp/hbase/cases/_INDEX.md`, wave 1 started 2026-12-09): **case files 11 = verified 11 + at stage 1–2 0**; verified 11 = true positive 10 + retry 1 (**C10**, OC-176, 2026-12-09: stalled 256 MiB partial frames exhaust Netty direct memory, caught `OutOfDirectMemoryError` 3/3 at 2 GiB and at the shipped 30 GiB with the RS up, but another user stays ≥ 94 % successful, so ruling 1 is not met; retry row: fill pooled free space completely, victim operations that need new direct memory); true positive 10 (**B1**, OC-288, 2026-12-09: one stock-client Append of k equal-column one-byte deltas on a ≈ 10 MiB cell builds k merged copies, RS heap OOM and `kill -9` 3/3 at 2 GiB and 3/3 at the shipped default 30 GiB; **B6**, OC-314, 2026-12-09: a connection header without VersionInfo skips the 100 MiB multi cap, one ≈ 24 KB multi of 2,400 Gets kills a 2 GiB RS 4/4, 30 multis of 1,900 Gets the default 30 GiB heap 3/3; B1 3-a `new`, 3-b alone · unauthenticated network client [table writer] (confirmed 2026-12-09: WRITE-only 3/3, READ-only 0/3); B6 3-a `known-fixed (incomplete)` (HBASE-14946 exact), 3-b alone · unauthenticated network client [table reader]; **B3**, OC-219, 2026-12-09: a connection header naming `DefaultCodec` makes the event loop inflate a ≈ 2 MB request cell block (zlib bomb) to 2 GiB + 1 MiB, charged at its compressed size, RS heap OOM and `kill -9` 3/3 at 2 GiB with one request and 3/3 at the shipped default 30 GiB with 32 concurrent connections, HMaster killed the same way; 3-a `new`, 3-b alone · unauthenticated network client [any authenticated principal, no grant]; **U5**, OC-181, 2026-12-09: a client that never reads its socket makes the RS keep every response, each pinning a 66,560-B buffer while Netty counts ≈ 252 B (watermarks ship off), RS heap OOM and `kill -9` 3/3 at 2 GiB and 3/3 at the shipped default 30 GiB; 3-a `known-fixed (incomplete)` (HBASE-27947 exact, opt-in fix ships off), 3-b alone · unauthenticated network client [no grant on meta's RS; table reader elsewhere]; **B2**, OC-232, 2026-12-09: one forged ≈ 256 MiB `reportRSFatalError` is copied ≈ 8× on the HMaster heap before the 1 MiB buffer evicts it, HMaster heap OOM and `kill -9` 3/3 at 2 GiB; boundary 3 GiB (one connection) / 6 GiB (four), the shipped default 30 GiB survives; 3-a `new`, 3-b given HMaster heap ≤ 6 GiB · unauthenticated network client [any authenticated principal, no grant]; **B9**, OC-309, 2026-12-09: after the multi cap trips, every further action gets its own stringified refusal pair (832 B), one stock-client batch Get of 2.5 M actions kills a 2 GiB RS 3/3, boundary 4 GiB; at 8 GiB and the shipped default 30 GiB GC service loss and a ZooKeeper-expiry abort, no OOM; 3-a `known-open` (HBASE-17433 exact), 3-b given RegionServer heap ≤ 4 GiB · unauthenticated network client [any authenticated principal, no grant]; **C7**, OC-411, 2026-12-09: `hbase.table.max.rowsize` is per call, never summed, and each whole-row Get of a legal ≈ 1 GiB row holds ≈ 2 × row, so 2 concurrent stock-client Gets kill a 2 GiB RS 3/3 and 30 kill the shipped default 30 GiB 3/3 (boundary 17–20); careless client; 3-a `known-wontfix / by design` (HBASE-26122 exact), 3-b alone · unauthenticated network client [table writer + reader]; **S8**, OC-243, 2026-12-09: each store that receives a write pins an uncharged 2 MiB MSLAB chunk while the memstore counter charges only the cell, so one 50-B Put per store kills a 2 GiB RS at ≈ 965 stores 3/3 and the shipped default 30 GiB at ≈ 15,076 stores (6,100 regions × 3 families) 3/3, no flush ever triggers; careless client; 3-a `known-wontfix / by design` (HBASE-21436 exact; documented in the reference guide), 3-b alone · unauthenticated network client [table creator]; **B4**, OC-196, 2026-12-09: the RS and HMaster parse a request's protobuf param on the Netty event loop before dispatch, and repeated empty `QualifierValue`s expand 30× (2 wire bytes → 60 B heap) while the 1 GiB call-queue cap sees nothing during the parse, so one unauthenticated raw-RPC 128 MB `Mutate` kills a 2 GiB RS 5/5 and a 2 GiB HMaster 3/3, RS 4 GiB and 16 GiB 1/1; at the shipped default 30 GiB no RS OOM 0/6 but the RS is lost 6/6 (full-GC thrash, then a ZooKeeper-expiry or YouAreDead abort) and the HMaster exits on OOM 1/3, on ZooKeeper expiry otherwise; 3-b given RegionServer heap ≤ 16 GiB · unauthenticated network client [any authenticated principal, no grant]; 3-a `known-fixed (incomplete)` (HBASE-5190, HBASE-3813 partial; no issue on the amplification); **B11**, OC-460, 2026-12-09: every 3 s the RS heartbeat renders each running call's protobuf param as escaped `TextFormat` text (13.3× a binary Put) that the 1 GiB call-queue cap never counts, so one stock-client 96 MiB put kills a 2 GiB RS 3/3, and 4 concurrent 255 MiB puts kill the shipped default 30 GiB 3/3 once memstore and block cache hold their shipped capacities (Mixed; plain boundary ≈ 16 GiB, 1/3); 3-b alone · unauthenticated network client [table writer; table creator at the shipped heap]; 3-a `known-open` (HBASE-30092 exact, fix unmerged))
  (designs frozen 2026-12-09: B1 OC-288, B2 OC-232, B3 OC-219, B4 OC-196, U5 OC-181, B6 OC-314, C7 OC-411, S8 OC-243, B9 OC-309, C10 OC-176, B11 OC-460;
  stage 2 running for U5 on `pc89`, B2 on `pc91`, S8 on `pc72`, B3 on `pc82`, B4 on `pc85`, C7 on `pc75`). Retry list: 0 rows.

- **Case files 82 = verified 82 + at stage 2 0** (2026-12-08, the reachable-interface cases, owner rule 2026-12-07: **U18** (OC-86, duplicates OC-93/OC-512) **true positive** — a forged internode peer with no credentials sends one 26 B `READ_RSP` frame declaring a digest length and `ByteBufferUtil.read` runs `new byte[L]` before reading: "Requested array size exceeds VM limit" then the shipped kill -9, 3/3 at 2 GiB and at the shipped 31,744 MiB heap, 1/1 at 8 GiB; the 1.9 GiB heap-space form fails at 2,032 MiB and survives at 2,048 MiB (owner call); controls and the length-check fix 0/3; 3-a/3-b checked 2026-12-08; **B30** (OC-738) **true positive** — the same forged peer sends one 27 B `READ_RSP` frame whose `FORWARD_TO` header parameter declares a count that `ForwardingInfo` allocates before the size check and the reserves: n = 2²⁸ → `Java heap space` and kill -9 3/3 at 2 GiB (fails up to 3,200 MiB), n = 2³¹ − 1 → VM-limit kill -9 3/3 at 2 GiB and at the shipped 31,744 MiB heap; the per-peer counters never count it; controls 0/3 each, refusing a count above the bytes left removes it 3/3; 3-a/3-b checked 2026-12-08; **B31** (OC-739) **true positive** — handshake-only connections from one unauthenticated host, each claiming a new address or port, leave a per-peer handler set (≈ 14 KB, 14 MBeans) that is released only for gossip members: `Java heap space` and kill -9 3/3 at 2,048 MiB at ≈ 144,530 claimed peers; forged addresses never contacted; controls alive 3/3, releasing non-gossip peers at their last close removes it; not reached at 8 GiB in 1 h (a per-handshake `Collections.min` over all peers slows the attack as 1/N); 3-a/3-b checked 2026-12-08). Earlier: **Case files 79 = verified 79 + at stage 1 0.** Wave 7 (the owner-approved batch of 2026-11-24, filed 2026-11-25) gave
  all 10 a verdict: from the candidate list 7 (B25, B26, B27, B28, B29, U17 true positive; U16 retry) + from the retry
  list 3 (R23, R24 true positive; R25 retry).
- **Index rows 84 = history rows 5 + cases 79.** History → successor: R1 → R1-V, R6 → R6-V, C1 run 3 / reopen /
  multiplicity → C1 run 4.
- **Verified cases 79 = true positive 52 + false positive 4 + retry 23** (R15 counted as retry: its condition A is a retry, its
  condition B a true positive).
  - true positive 52 = `deployment` 50 + `diagnostic` 2 (C1, B8); R23's `deployment` is proposed, pending the owner's
    review of the archive restore and the slow data volume as an external fault;
  - false positive 4 = R6-V, C3, R9, B1;
  - retry 23 = re-tried → true positive 9 (U1 → R7, B11 → R12, B14 → R13, U5 → R14, R10 → R18, R16 → R21, R15-A → R20,
    R17 → R22, B22 → R24) + re-tried → retry again 7 (B7 → R8, R5 → R10, R8 → R11, B18 → R16, U11 → R17, R11 → R19,
    R19 → R25) + re-tried → split 1 (U6 → R15) + covered by the default re-tests 3 (R2–R4) + disk-paused skip 1 + **open,
    not yet re-tried 2** (U16, R25).

**Stage 3-a, JIRA check** (`OOM-exp/cassandra/stage3-jira-check/`).

- **Checked 53 = true positives 52 + R15-B** (R15's condition B; R15 counts as a retry). 30 on 2026-11-23 + 15 on
  2026-11-24 (B9, B10, B12, B13, B15, C4–C8, U2–U4, R7, R15-B; missed on 2026-11-23 by a counting error) + wave 7's 8
  (R23, R24, U17, B25–B29).
- **Checked 53 = known-open 12 + known-fixed (not in 5.0.9) 5 (U10, B20, R21, U2, U4) + known-fixed (incomplete) 7 (B8, R14,
  B10, B15, C7, R23, R24) + documented only 5 (R1-V, R18, U12, C4, U3) + new 24.** Mentioned in JIRA (exact or partial match)
  = 23 (exact 11 + partial 12); not mentioned but fixed incidentally 1 (R21). Chart: known 23 + fixed upstream 1 +
  documented 5 + new 24.

**Stage 3-b, client trigger** (`OOM-exp/cassandra/stage3b-client-trigger/`).

- **Checked 53** (as 3-a: 30 on 2026-11-23, 15 + wave 7's 8 on 2026-11-24).
- **Checked 53 = user alone 36 + given an outside condition 16 + admin only 1** (R18).
  - alone 36 = pre-auth 4 (B19, U2, B9, B13) + login role without grants 6 (R13, R20, R15-B, B12, U17, B28) + data role 19 +
    DDL role 7 (C9, U8, B20, U14, C4, C6, C8);
  - outside condition 16 = a node or replica event 7 (B23, B6, B8, B15, C5, R23, B29) + a small node or an operator memory
    budget below the resolved one 5 (C1, S1, U13, R1-V, R7) + an operator-run repair 1 (C7) + an operator-run profileload 2
    (B25, B26) + no other traffic on the coordinator 1 (R24).
- **Confirm runs: 53 = run 39 + not run 14; run 39 = confirmed 35 + partly 4** (R13, U7, U14, R24); run 39 = 23 on
  2026-11-23 + 16 on 2026-11-24 (B9, B10, B12, B13, C4, C6, C8, U2, U3, U4, R15-B; R24, U17, B27, B28, B29); not run 14 =
  judged low value on 2026-11-23 7 + not worthwhile 6 (B15, C5, C7, R7, R23, B25) + recommended, not run 1 (B26).

### 5.2 Open work (as of 2026-12-09)

What is left at each step, from the "+ left" terms of 5.1 and the open items in the handoffs. Numbers are
**Cassandra/Hadoop** where both apply. **Waiting on**: **owner** = a decision only the owner can make (orange border in
the chart); **queue** = ordinary work for whoever runs that queue; **node** = a broken node or environment. Refreshed with
5.1 (rule in [`CLAUDE.md`](CLAUDE.md)).

**Phase 1 — `capacity-enforcement-exp`**

| Step | What is left | Waiting on | Tracked in |
|---|---|---|---|
| Stage 1 — CodeQL | nothing; optional: numeric `switch` case labels are not matched | — | `stage1-codeql-preprocessing/README.md` |
| Stage 2 — banding | nothing | — | `bands.csv` |
| Stage 3 — deep read | **Paused until the ATC '27 deadline for Jingsong's queues (owner, 2026-12-08; Yang's queue is Yang's call); the guided agent is not pushed further.** Queued, not read **2,437/10,611/774** (C: band-D set A 2,164, extension band C 273 from order 240; H: Yang 8,930, Jingsong 1,681: from order 66; HBase: Jingsong's A–C queue, from order 131); not queued **5,918/8,993/9,555** (extension band D; HBase band D); judged but not written up 169/– (set B); unresolved unit 1/–; notes backlog (stage-3 notes not applied to filed cases, `undetermined.md` §2 re-audit, `predicted-negative.md` §10 band-D lines); filer's calls of 2026-11-24 open to overrule (Cassandra extension: orders 100, 125 counted new, 70 and 122 typed `not-a-case`, builder/JMX arguments typed `query parameter`; batch 2: 207 (one verdict per place, P2 negative) counted positive, 145 typed `not-a-case`, 236–239 `scaling_parameters` typed `mixed ×2`) | **queue** (Jingsong: band-D set A, extension, Hadoop queue; Yang: set B write-ups, Hadoop queue); **owner**: whether to queue extension band D; the 2026-11-24 filer's calls | set CSVs, `hadoop/<name>/queue.csv`, `HANDOFF.md` "Open follow-ups", `HANDOFF-Jingsong.md` 2026-11-24 |
| Stage 4 — runtime verification | not run **43/0/47** (HBase: orders 66–112; none running on 2026-12-08 23:25, then no new case: owner stopped new cases so the nodes go to HBase phase 2 (TODO A1/A5); 65 filed (orders 1–65); from 2026-12-09 HBase phase 1 is frozen too (calls reported strict + lenient, not ruled; 58: design changed after readings, strict weak TP) with owner calls listed and ruled in `hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md`): C 29 `none`-type + 14 with no run recorded, **0 waiting** (filed 2026-12-02: 181, 236, 237, 238 true negative, 205 and 207 true positive, 235 true negative (cluster attempt 2, amended drain design, owner), 239 weak true negative, 212 and 219 false negative (owner rulings 2026-12-03); C 205 run 2 done 2026-12-03 (agrees with run 1; the vector bypass also seen on real heap), H 0 waiting (order 45 ran 2026-11-29: true negative); 2026-11-29: the stopped session's finished runs filed (C 57, 64; H 32–44), its 4 stale node locks cleared; undetermined **13/5** (C `prepared_statements_cache_size` since the tier rule of 2026-12-07; H 3, 51, 52, 59, 60; rerun list in the handoff; C 133: each tier missed one frozen control threshold; C 116: unit Partly confirmed — caps, cluster Not confirmed); owner's calls: H 10's effect (filed `does not cap`, could read `caps only on some paths`, which would make it a false negative); H 14 (filed true positive under B3f's noise allowance; strict reading weak true positive); **H 37** (weak true positive; cluster Confirmed — caps, so true positive, if OU or the live histogram total is accepted as the heap measure); **H 43** (weak true positive; true positive if C4's maxSize miss is accepted as instrument timing); **C 70** (filed false negative under "a bypass counts as caps"; `does not cap` would make it true negative); **C 145** (true negative of a `not-a-case` file: count it in the TN tally or report separately); **C 158** (unit tier restarted after defect D1 — incremental-backup hard links counted twice — rather than filed Not confirmed); **C 169** (the audit moved the memory-bound refutation line from 3.7e9 to 4.0e9 B from source arithmetic before any reading); **C 173** (true positive on the constant, though the targeted guard at line 131 is redundant and never fires; the cap is the clamp at 124 and the throw at 152–153); **H 54** ((1) accept the steady-state paced peaks, which equal the trigger batches, as the paced reading → cluster Confirmed — caps only on some paths, agreeing with the unit tier; (2) ruled 2026-12-07: an `undetermined` estimate counts as negative → weak false negative now, false negative if (1) is accepted); **H 53** (cluster Not confirmed only through the agent's own audit amendment comparing a lifetime peak with one baseline reading; like for like it is K5 Confirmed — caps → true positive; taken literally, weak true positive (cluster disagrees)); **H 52** (undetermined: cluster Confirmed — caps; the unit repetition check (< 1 MB) missed by 10–13 MB because all arms ran in one surefire JVM; if accepted as a shared-JVM artefact → true positive; one boundary OOM attempt is inferred from `ExitUtil.halt`, not logged); **H 51** (undetermined: the cap held, but the unit heap ratio R1 = 11.96 missed its frozen band 7–11 (instrument offsets of several MB) and maps could create g−1 groups, not g (the input-format counter group counts against the limit); if both are accepted → true positive); **H 50** (cluster missed one frozen band by 4.87 MB: the NodeManager `.crc` file per localized file was not allowed for; if accepted as an audit error → cluster Confirmed, true negative); **H 48** (unit tier restarted once after a prediction mistake and a harness defect, both amended; read strictly attempt 1 fits no row → undetermined; filed true positive); **H 47** (cluster Not confirmed — weak true positive; if the default-interval arm C4 (peak 12.17 GB, 2.53× the unlimited control) decides the cluster effect, `does not cap` → weak TP (cluster disagrees) or false positive); **C 202** (cluster Partial only from the 4 KiB disk block per `_cdc.idx` file in B3f's "D ≤ A after flush"; an override to Confirmed keeps the class TP); **C 208** (whether the tombstone arm added at the audit counts toward the `config ×4` tally); **C 172** (cluster verdict from attempt 2, after a client-heartbeat fix made once attempt-1 readings existed; otherwise weak true positive); **H 45** (filed true negative, `does not cap` fixed before any reading in A4; reading the merge-phase reload as a bypass gives `caps only on some paths` and a false negative); C 116 (weak true positive if the unit tier's Partly confirmed settles the effect, true positive if the 0.16 MiB heap miss is also accepted); C 115's cluster band miss | **owner**: the `none`-type design (29 cases); the H 10, H 14, H 37, H 43, H 45, H 47, H 48, H 50–54, H 57–60, H 62, H 65, C 70, C 115, C 116, C 145, C 158, C 169, C 172, C 173, C 202, C 208 calls (H 57: accept A6, made after attempt-2 readings; H 58: cluster heap-ratio band missed by a fourth copy → strictly weak TP; H 59: count the never-shrunk `warnings` table → TP; H 60: 96.3 B vs the 96 B band edge → TP; H 62: count the NM's retained heartbeat copy → TP; H 65: count the RM's third (launch-time) write → TP); **queue**: reruns | `_INDEX.md` §1 (both systems), `hadoop/stage4-runtime-verification/case-notes.md`, `HANDOFF-Jingsong.md` 2026-11-29, `HANDOFF.md` |
| Stage 4-R — retry list | **Phase 1 of all three systems frozen until the ATC '27 deadline (owner; Cassandra and Hadoop 2026-12-08, HBase 2026-12-09): no retries run, owner calls not ruled one by one but reported as strict + lenient counts (PAPER-PLAN §6.1); calls that changed a band or verdict mapping after readings are flagged separately for the owner.** Open **25/3/7** (picked 0/0/0; HBase orders 1, 3, 14, 16, 26, 30, 33; HBase closed 4: 44, 46 by owner ruling, 42, 45 at attempt 2); waiting for an owner ruling **15/11** (a rejected ruling moves the row to open); owner ruling only 8/6 (listed with the stage-4 owner calls above) | **queue** (open rows, by the person running that system's stage 4); **owner** (waiting rows; attempt 3+) | `<system>/stage4-runtime-verification/retry-list.md` |
| JIRA OOM report | nothing | — | `jira-oom-report.md` |
| OOM clue patterns | nothing | — | `oom-clue-patterns.md` |
| Stage 5 — clue find | case files not yet read **0/1/0** (C: none; H: Yang's 1 of 2026-11-06; HBase: all 112 read 2026-12-08) | **queue** (after their stage 4) | `coverage.csv` |
| Candidate list | open **220/26/234** (HBase 2026-12-09: picked 11 for wave 1 (B1–B4, U5, B6, C7, S8, B9, C10, B11; all but C10 true positive, C10 retry); 15 duplicates closed as covered by B3, S8, B4 (owner rulings, 2026-12-09); + OC-460–463 from stage 4, wave 1 = top 10 + OC-460 approved, `OOM-exp/hbase/wave1-plan.md`; C: OC-738, OC-739 true positives B30, B31; H: OC-268, OC-269, OC-270 true positives U34, B32, B33, 2026-12-08; HBase: 256 open (30 holders), 203 skipped (52 holders), triage applied 2026-12-08 after the owner rulings; the FIFO-scheduler call is still open (§4.1 of `hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md`), and so are the OC-418/OC-422 replication-quota groups (kept skipped; may join OC-419); C: OC-417 and OC-86 re-opened, OC-738–740 added 2026-12-07; H: OC-22 re-opened, OC-268–270 added, OC-267 picked as U31, OC-238/OC-237 and OC-198 closed as true positives U11 and U12, 2026-12-07; OC-251 as B13, 2026-12-08; earlier: one row per distinct holder after the triages of 2026-12-03 and 2026-12-06, both applied 2026-12-06: 20 of OC-1–187, of which wave 1 = ranks 3–10, + 14 of OC-188–262 (JobHistory server in scope, owner 2026-12-06) + 3 phase-2 rows OC-263–265; 2026-11-29/12-02: C OC-644–737 from 64, 70, 145, 137, 167, 169, 172, 173, 180, 202, 208, 181, 219, 205, 207, 239, 237, 238, 236; C rows not yet checked for holders already in the list); picked, at phase-2 stage 1 0/8 (wave 7 wrote back all 23 on 2026-11-25); the 2026-11-18 / 2026-11-20 triage lists and B18's rows are closed (2026-11-24) | **queue** (OOM agent picks); **owner** (HBase triage) | `phase1-oom-candidates.md`, `hadoop/stage5-oom-clue-find/runs/triage-2026-12-06.md`, `hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md` |

**Phase 2 — `OOM-exp`** (Cassandra; Hadoop started 2026-12-03)

| Step | What is left | Waiting on | Tracked in |
|---|---|---|---|
| Stages 1–2 — design, verify | **HBase (2026-12-09):** wave 1 (11 candidates, `OOM-exp/hbase/wave1-plan.md`): designs frozen 11, all of wave 1 (B1–B4, U5, B6, C7, S8, B9, C10, B11); verdicts 11 (B1, B6, B3, U5, B2, B9, C7, S8, B4, B11 true positive, C10 retry, 2026-12-09; B2's, B9's and B4's heap boundaries below the shipped default; B11 at the default heap Mixed); stage 2 running 0: all of wave 1 verified. **Hadoop (2026-12-03):** wave 1 = triage ranks 1–10 of 2026-12-03 + ranks 11–12 (OC-238, OC-198; top two of the 2026-12-06 triage, owner 2026-12-06); C1 (OC-25) and U2 (OC-145) **true positive** (2026-12-05); stage 2 of 2026-12-06: U3 (OC-24, RM halt on a claimed token length) **true positive**; C5 (OC-33, DataNode declared-size packet buffer per trickling write) **true positive**; U6 (OC-28, NameNode `responseQueue` × a non-reading client) **true positive**; U4 (OC-124, `setAcl` names interned forever) **true positive** (2026-12-07); B8 (OC-183, shuffle `IndexCache` variant keys, bypass) **true positive** (2026-12-07); C7 (OC-151, user xattrs outside counts and quotas) **true positive** (2026-12-07); B9 (OC-141, concat-built file × whole located-block responses, bypass) **true positive** (2026-12-07); B10 (OC-184, index loaded before the cap check + counter wrap, bypass) **true positive** (2026-12-07); S1 (OC-266, `getBatchedListing` per-path location budget × concat-built file × handlers, stacked combo) **true positive** (2026-12-07; owner calls answered 2026-12-07); U11 (OC-238 + OC-237 as an arm, RM keeps kill messages) **true positive** (2026-12-07); U12 (OC-198, RM keeps queued AM launch contexts) **true positive** (2026-12-07); B30 (OC-266 standalone, legal files, heap boundary (12, 16] GiB) **true positive** (2026-12-07); U31 (OC-267, Responder-retained response trees, from S1's A4) **true positive** (2026-12-08); the owner rulings of 2026-12-06 apply to all of them (a caught OOM counts; a refused single allocation counts; a job submitter's crafted tokens and planted index files are in scope; a heap boundary below the JVM default is named, not disqualifying; C7, B9 and U6 as designed; `hadoop/node-requirements.md`); ranks 11–12 designed and verified as U11 and U12; B13 (OC-251, NodeManager stderr-glob names listed and joined into the exit message before the diagnostics cap: OOM at 800k files 3/3 at 2 GiB, I3 0/3) **true positive** (2026-12-08; its kept-array bypass part stays candidate, I2 held 2/3). **Cassandra:** cases at stage 1 or 2 **0** (wave 7 filed 2026-11-25: 8 true positive, 2 retry); open retries **2** (U16: a control that stays abort-free, or an owner ruling that the intervention arm serves as the matched control; R25: fixed rate and total from its diagnostics, smoothness judged on sends); owner rulings **6** (B19 T2's form, B21 failed I-2G intervention, U13 deployment vs diagnostic, U15 "not corrupt input", B15 proposed status, R23 proposed `deployment` with the archive restore and the slow data volume as an external fault); optional follow-ups 4 (R21 unclaimed lead, R22 512 MiB service-loss arm, R20 2 GiB matched set, B6 status caveat) | **owner**: the 6 rulings, U16's control ruling, a new batch (Cassandra); **queue**: the 2 retries, follow-ups (Cassandra); Hadoop: stage 3-a/3-b for U31, B30's boundary call, stage 2 for B13 (running) | `cassandra/phase2-retry-list.md`, `cases/_INDEX.md`, `HANDOFF.md` waves |
| Stage 3-a — JIRA check | true positives not checked **0/0/0** (HBase: B1, B6, B3, U5, B2, B9, C7, S8, B4, B11 checked 2026-12-09: B11 `known-open` (HBASE-30092 exact, Patch Available, PR #8489 unmerged on every branch; not documented); B4 `known-fixed (incomplete)` (partial only: HBASE-5190, the call-queue byte cap charges wire bytes after the parse; HBASE-3813, sizing the parsed param discussed, only a count limit committed; HBASE-11223; no issue on the ≈30× parse amplification; not documented); S8 `known-wontfix / by design` (HBASE-21436 exact, closed Incomplete unfixed; reference guide warns of the OOME); C7 `known-wontfix / by design` (HBASE-26122 exact, Won't Fix: an opt-in Get size limit committed and reverted, closed in favour of the 1 GiB row cap); B9 `known-open` (HBASE-17433 exact, open; HBASE-19715 exact, Cannot Reproduce, fix never committed); B2 `new` (related only: HBASE-19402 open, no sender check; HBASE-4275; HBASE-18517; HBASE-30092); U5 `known-fixed (incomplete)` (HBASE-27947 exact, opt-in watermarks ship 0 and count Netty's pending bytes; HBASE-20303 exact, open; `known-fixed (incomplete)` kept, owner 2026-12-09); B3 `new` (related only: HBASE-15212, HBASE-14598, HBASE-26604; 0 hits for a decompression bomb; `RELEASENOTES.md:9244` overstates the request cap); B1 `new` (related only: HBASE-13073 Not A Problem, HBASE-12948, HBASE-22274/24401/18043, HBASE-30092); B6 `known-fixed (incomplete)` (HBASE-14946 exact, its cap exempts clients without version ≥ 1.2 by design; HBASE-17408 partial; release notes only); U18, B30, B31 and B32, B33, U34 checked 2026-12-08; owner rulings 2026-12-08: CASSANDRA-3017, HDFS-10312 and HDFS-3346 partial, so B30 and B32 `known-fixed (incomplete)` and U34 `known-open`; U19, U20, U32, U33 renamed B30–B33 (bypass); still open: U18 CASSANDRA-14433 exact?, B31 opt-in internode authenticators as by design?; the other 16 checked, 14 of them 2026-12-08; U31: keep `known-fixed (incomplete)` or add a `regression` label (owner); owner flags on 2026-12-08 labels (partial vs related): U11 (YARN-1551 → new), U12 (YARN-65 → new if judged on the pending arm), B13 (YARN-8609 → new), B30 (moves with S1 and B9), U3 (HADOOP-8507 partial → known-fixed (incomplete)), C5 (HDFS-47 partial → by design), C7 (by design), B8/B10 (MAPREDUCE-7277 related → new), B9 (HDFS-5788 related → known-open), S1 (HDFS-5788 related → new); C1 `known-fixed (incomplete)`, owner flag on the label; U2 `new`); not ruled: C9, R1-V labels (as filed); flagged for the owner on 2026-11-24: B10 (`new` if CASSANDRA-20052 is rated related), C7 (by design or known-open), C8 (CASSANDRA-20752 borderline partial); flagged from wave 7: R24 (`new` if CASSANDRA-15907 is rated related), B27 (known-open via 21091), B28 (known-open via 13157), B29 (by design via 19018, or known-fixed (incomplete) via 15907); U4 and R14 ruled 2026-11-24 (an opt-in fix counts) | **owner**: the 7 flags; **queue** | `stage3-jira-check/README.md` |
| Stage 3-b — client trigger | true positives not analysed **0/0/0** (HBase: B1, B6, B3, U5, B2, B9, C7, S8, B4, B11 analysed 2026-12-09; B11 alone · unauthenticated network client [table writer; table creator at the shipped heap; no grant, given heap ≲ 5 GiB or blocked memstore updates: the call is rendered before prePut] (confirmed 2026-12-09 at 2 GiB: W-only 3/3, no grant 3/3 with every Put denied), careless form one wide-row Put at ≤ 2 GiB; B4 given RegionServer heap ≤ 16 GiB · unauthenticated network client [any authenticated principal, no grant], param parsed before every permission check, RegionServer and HMaster lost alone without OOM at the shipped heap; S8 alone · unauthenticated network client [table creator], all RegionServers at once via a round-robin pre-split table; C7 alone · unauthenticated network client [table writer + reader], concurrency is attacker-chosen volume, careless form plausible; B9 given RegionServer heap ≤ 4 GiB · unauthenticated network client [any authenticated principal, no grant, by code: missing-family or denied Gets trip the cap], RegionServer lost alone without OOM at the shipped heap; B2 given HMaster heap ≤ 6 GiB · unauthenticated network client [any authenticated principal, no grant] (masterregion ACL `*` as shipped, so ruling 8's "RegionServer principal" example holds only with a narrowed ACL); B1, B6, B3, U5 all alone · unauthenticated network client, secured [table writer] (B1, no READ needed), [table reader] (B6, VersionInfo optional after SASL) and [any authenticated principal, no grant] (B3, inflation before every permission check; added to ruling 8 as ruling 9, owner 2026-12-09), [any authenticated principal, no grant] against the RegionServer carrying `hbase:meta`, table reader elsewhere (U5), RegionServer killed; U18, B30, B31 and B32, B33, U34 analysed 2026-12-08; owner rulings 2026-12-08: the port reach is the position of the level `network peer (no credentials)`, not a condition (U18, B30, B31; how an attacker gets it to be explained in the case files); B31 larger heaps on the retry list (deferred); U34 `/imagetransfer` counts as reachable without credentials (a malicious client reaches it anonymously); B33 stays job submitter until a run shows REST; still open: U34 restart as the condition; run 2026-12-08 (pc85/pc91, from a second host): U34 N-net 3/3 starts exit 1, B32-net OOM at 2 GiB (k = 15, block pool kept over the LAN) and at the shipped 30 GiB (k = 173; the unknown-field variant wedged the DataNode, declared dead), B32-sec OOM with block tokens on and inside SASL step 1 under encrypted transfer (no KDC) — both labels confirmed; confirm runs recommended: U18/B30/B31 (peer on another host, tenant under auth, 2-node), B32-net, B32-sec, B33 T-self-def, B33 A-REST-ENV, U34 N-net; the other 16 analysed, 14 of them 2026-12-08; U31 alone · any user name, ST-net confirm run and whether nofile ≥ ≈ 3,300 is a condition (owner); owner: approve confirm runs C1 Kerberos arm, C5 T-noNN, U4 WebHDFS as `dr.who`, B8 and B10 victim jobs, U11 A-REST-full (accept `dr.who` by code or keep job submitter), U12 T-self-def, B13 T1-2G with a victim job, B30 R3-def (optional); heap boundary as condition or budget also for B13, B30; rule whether a world-writable home or `/tmp` belongs to "any user name" (U4, C7, S1, B9), whether a heap boundary is a 3-b condition (B8, B9), and the `simple`-auth superuser fallback with no user name (U6, code only)); confirm runs not run: B26 (recommended, cheap: its login-role path is code reading only); confirm: U14 one more run (OOM 1 of 2), R24's victim effect (why 20 ops/s of other traffic prevents the OOM), repetition across nodes (all cases), B21 ring-wide fan-out, B20/U14 cluster-wide reach, B28 multi-node `system_traces` path, B27 `system_traces` no-grants path, B29 rolling restart; 7 cases of 2026-11-23 and 6 others not confirm-run (low value or outside condition decides) | **owner**: approve B26's confirm run; **queue** | `stage3b-client-trigger/README.md` |
| Nodes (both experiments) | stale locks and orphaned runs from the 02:30 interrupt were cleared on 2026-11-24 at 09:15 (owner); stale locks from the 15:00 stop were cleared at 15:00; wave 7 left every node unlocked with no processes, small logs under `/mydata/s4/<case>` and `/mydata/s4/3b-<ID>`; larger leftovers: pc82 `/mydata/s4/b27` (≈ 49 GB, 10 hprofs, B27 attempt 1, deletable), pc91 `/mydata/s4/b26` 1.3 GB, pc82 `/mydata/s4/r24` ≈ 0.9 GB, pc72 `/mydata/s4/3b-R24` 693 MB, pc91 `/mydata/s4/b27` 508 MB; **2026-11-25:** `pc99`'s stale lock (`jingsong-o70-stage4`) is gone; the phase-1 stage-4 runs (deferred run and chunk 1) left small logs in `/mydata/jingsong-cass-s4/o<order>` and `/mydata/jingsong-s4/<stem>-run1` on `pc72`, `pc75`, `pc82`, `pc91`, `ms0625`, `ms0640`; the 2026-11-25 node session runs the remaining phase-1 stage-4 cases; **2026-12-02:** the 2026-11-29 session (stopped by the usage limit) left stale locks on `pc91` (c212), `pc82` (c205), `pc75` (c207), `pc99` (c219) and the o212 Cassandra JVM running on `pc91`; these four nodes are left for the owner to clear (killing and unlocking was refused by the permission check), and the 2026-12-02 runs use `pc72` and the m400s; the 2026-11-29 locks and the `pc91` JVM were cleared on 2026-12-03 (owner); **2026-12-05:** the 2026-12-03 session stopped at the usage limit and left stale locks on all five Hadoop nodes (`pc99` C1, `pc91` U2, `pc72` H55, `pc75` H57, `pc82` H58), dead driver PID files on `pc72`/`pc75` and ≈ 15 GB of run data (no processes); C1, U2, H55, H57, H58 are interrupted (`HANDOFF-Jingsong.md` "Next session"); the locks and dead PID files were cleared on 2026-12-05 (owner) and the runs restarted; **2026-12-06:** all 5 restarted runs finished and were filed; nothing is running and no lock is held on any Hadoop node (`pc72`, `pc75`, `pc82`, `pc91`, `pc99`); OOM-exp evidence left: `pc99:/mydata/jingsong-oom/C1/` 4.1 GB, `pc91:/mydata/jingsong-oom/U2/` 7.8 GB | **owner**: delete wave-7 node data and the C1/U2 evidence | `HANDOFF.md`, `HANDOFF-Jingsong.md` 2026-11-25 and "Next session" (2026-12-06) |

## 6. Change log of this page

| Date | Change |
|---|---|
| 2026-11-17 | Written: both experiments, linking functionality through the 2026-11-17 rulings (agent queues rows, autonomous OOM leads, recheck sweep, back-link updates the guided agent, lead-list status, rescan claims) |
| 2026-11-17 | Flowchart reduced to step names; descriptions stay in sections 2–4 (owner) |
| 2026-11-17 | **Redesign (owner):** the 2026-11-16/17 linking machinery and phase 2's lead sources removed; phase 1 gains stage 5 (OOM clue find: JIRA OOM reports → clue patterns; autonomous and guided agents → candidate list); phase 2 becomes the OOM agent's two stages with true positive / false positive / retry and a retry list; data-flow tracing dropped |
| 2026-11-18 | Candidate list status vocabulary gains `closed: covered by <case ID> (<verdict>)` (owner); no step or arrow changed |
| 2026-11-20 | New lead source (owner): stage 2 may propose a holder its runs revealed but did not claim; with approval it becomes a candidate row with Agent `phase-2 (<case ID>)` (first: OC-578 from R12). §4 row and a dotted `new holder` arrow O2 → CL added |
| 2026-11-23 | Phase 2 gains **stage 3, JIRA check** (owner): every true positive checked read-only against Apache JIRA; new chart nodes O3 and JC; case index gains a JIRA column. Scope rule (owner): default constraints only, an OOM needing a non-default constraint is a false positive and stage 1 skips such candidates (verdict row and new scope row) |
| 2026-11-23 | Stage 3 split (owner): the JIRA check becomes **3-a**; new **3-b, client trigger check** (could an ordinary authenticated user trigger the OOM and affect other users); chart nodes O3B and CT; case index gains a Client column |
| 2026-11-23 | Stage 3-b privilege levels gain `login role, no grants` (between pre-auth and data role), from the confirm runs; no step or arrow changed |
| 2026-11-23 | Result numbers added (owner): arrow labels in the chart and a results snapshot (5.1) for both phases, refreshed with each batch's results; Hadoop note corrected (its JIRA report exists, stage 5 not started) |
| 2026-11-23 | Arrow-label format (owner): numbers written as Cassandra/Hadoop with a legend, – = not started; phase-2 counts corrected (44 true positives, not 30; stage 3 covered 30 of them) |
| 2026-11-23 | Rule widened (owner): result-number changes in either experiment also update this page in the same commit; pointers added to the root `CLAUDE.md` batch-commit step and Hadoop `PROCEDURE.md` |
| 2026-11-23 | §5.1 rewritten as splits that close (owner): each step as in = out + … + left, per system; corrections: phase-2 cases 69, open retries 2, Cassandra units read 2,678, pattern origins 13 + 2 + 1 |
| 2026-11-24 | Open work shown (owner): new §5.2 (what is left per step, waiting on owner / queue / node) and node markers in the chart (orange border = waits on an owner decision; dashed = not started for Hadoop) |
| 2026-11-24 | Chart boxes show what is left (owner): step name plus a second line `left: …` (Cassandra/Hadoop) from the 5.1 "+ left" terms; `<br/>` is the only markup allowed in labels; §5.2 node and U4 rows brought up to date |
| 2026-12-03 | Phase 2 for Hadoop prepared (owner): the default deployment is the shipped 3.4.2 defaults with `simple` auth (daemon heap set per arm as a recorded budget); stage 3-b privilege levels for Hadoop are unauthenticated client / any user name / job submitter / admin; stage 3-a uses JIRA HADOOP, HDFS, YARN, MAPREDUCE and a local git-history clone ([`OOM-exp/hadoop/node-requirements.md`](OOM-exp/hadoop/node-requirements.md)). No step or arrow changed |
| 2026-12-03 | Hadoop default deployment (owner): the MapReduce shuffle service counts as cluster bring-up; the NFS gateway is an optional daemon, out of scope (its candidates `skipped: optional daemon`). No step or arrow changed |
| 2026-12-07 | Paper numbers (owner): `paper/results.py` computes the paper's result tables from the `OOM-exp` `_INDEX.md` files; a commit that changes a phase-2 result number also refreshes PAPER-PLAN §3/§4/§7 from it (rule in [`CLAUDE.md`](CLAUDE.md)); no step or arrow changed |
| 2026-12-07 | **HBase added as the third system** (owner): phase 1 for HBase 2.6.7 (`capacity-enforcement-exp/hbase/`, CodeQL pack `codeql-queries/hbase/`, scope = 16 modules of the default deployment; REST and Thrift gateways out of scope as optional daemons); arrow labels gain a third number (HBase) where HBase has started; same steps and arrows, no method change |
| 2026-12-07 | HBase stage-4 environment (owner's next step): HBase 2.6.7 built against Hadoop 3 (`-Dhadoop.profile=3.0`, as recorded for HBase) on `pc75` and `pc99`, shipped defaults (no `-Xmx`: JVM default 30 GiB), standalone and pseudo-distributed smoke-tested ([`capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/environment.md`](capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/environment.md)); no step or arrow changed |
| 2026-12-07 | Phase-2 scope rule (owner): **malicious users are in scope** — a malformed or abnormal request (e.g. one path named 100 times in a call, a declared length far above the data, a hand-written file in the user's own directories) through any interface the user's role reaches is a valid trigger, not "corrupt input"; input only an operator, a disk fault or a peer can produce stays out (`OOM-exp/README.md`). Rows skipped as "needs corrupt input" are re-triaged under it. No step or arrow changed |
| 2026-12-07 | Hadoop phase-1 folders merged (Jingsong): `hadoop/stage3-ai-deep-read/{jingsong,yang}/` and `hadoop/stage4-runtime-verification/{jingsong,yang}/` became one folder per stage (one `_INDEX.md`, shared `cases/`, `results/`, `harness/`, `case-notes.md`); the two queues stay separate files (`queue-abc.csv`, Jingsong; `queue-d.csv`, Yang) and the node environments stay per person (`environment-jingsong.md`, `environment-yang.md`); `jingsong` and `yang` remain as links to the merged folder so older paths resolve. No step, list or result number changed. |
| 2026-12-07 | **Phase 1 retry list and stage 4-R** (Jingsong, agreed in session): after stage 4, a case with an unresolved doubt goes on `<system>/stage4-runtime-verification/retry-list.md`; a fresh stage 4-R agent writes the attempt-N design and stage 4 runs it ([`redesign-playbook.md`](capacity-enforcement-exp/stage4-runtime-verification/redesign-playbook.md)); new chart nodes P1RL and S4R. **Tier rule** (user): a tier settles only with Confirmed or Refuted; six Cassandra cases reclassified (5 TP → weak TP, 1 FN → undetermined) |
| 2026-12-07 | Phase-2 scope rules (owner): **harm to others only** — an OOM of only the attacker's own AM, task, container or client is not a positive (stage 1 skips it as self-limited); **reachable interfaces** — an interface reachable without credentials at shipped defaults (e.g. Cassandra's internode port, Hadoop's image servlet under `simple` auth) is in scope if it lets a malicious user OOM another node; stage 3-b gains the level "network peer (no credentials)". The re-triage of 2026-12-07 applied: H OC-22 re-opened (OC-100 its duplicate), OC-213 self-limited (OC-216 its duplicate); C OC-417 re-opened (OC-511 its duplicate); C OC-86/93/512's internode path under review. No step or arrow changed |
| 2026-12-07 | **Undetermined-estimate rule** (user): stage 4 is the truth; an `undetermined` stage-3 estimate counts as `negative` once the effect is settled (caps → false negative, does not cap → true negative; weak when only the unit tier settles). Cassandra: 5 cases → false negative, 1 → true negative; Hadoop H 54 → weak false negative; the estimate stays as filed |
| 2026-12-07 | Reachable-interface analysis applied (owner answers relayed by session misconfiguration-ab): H OC-268 (forged fsimage upload, NameNode OOM at the next start; counts only with stable reproduction), OC-269 (DataNode op header, no size cap), OC-270 (U12's completed-app holder); C OC-86 re-opened as the row of record for the internode `ByteBufferUtil.read` allocation (OC-93, OC-512 its duplicates), OC-738–740 added (OC-740 only on a dedicated cluster). No step or arrow changed |
| 2026-12-08 | Stage 3-b privilege levels gain `network peer (no credentials)` (Cassandra; the level of the owner rule of 2026-12-07 for reachable interfaces), written with its network position (e.g. "TCP to storage_port 7000") as part of the level, not as a condition (U18, B30, B31, owner call open); `paper/results.py` counts it; no step or arrow changed |
| 2026-12-08 | Owner rulings: U19, U20 (Cassandra) and U32, U33 (Hadoop) renamed B30, B31, B32, B33 and counted as bypass (late check or accounting/release defect, not a missing control); CASSANDRA-3017, HDFS-10312 and HDFS-3346 rated partial; the Cassandra retry list gains a `deferred` status (B31 at larger heaps, retried only if more instances are needed). Arrow labels and §5.1/§5.2 updated. |
| 2026-12-08 | Owner rule "malicious and careless clients" (OOM-exp): every phase-2 case file states the client type it was judged under (header row `Client type`: malicious = input no ordinary user would send, aimed at hurting other users' service; careless = a legitimate workload or ordinary mistake hitting a corner case); added to the README scope rules, `oom-agent-playbook.md` (stage 1 fills it, stage 2 checks it) and `_TEMPLATE-case.md`; applied to all 106 case files (Cassandra 87: malicious 37, careless 50; true positives 56 = 29 / 27; Hadoop 19: all malicious). U18, B30, B31 case and 3-b files explain how an attacker reaches storage_port 7000 (the position of the level `network peer (no credentials)`). |
| 2026-12-08 | HBase triage applied after the owner's rulings (direct-memory OOM counts if other users' service suffers; `addReplicationPeer` input, MOB/BASIC in-memory compaction and bulk-loaded HFiles are attacker input; a wide row OOMing another user's client counts as a malicious user; WAL split after an RS crash does not count; off-heap variants merged; HBase stage 3-b records the open default and the secured-cluster role): 256 open / 203 skipped; arrow labels and §5.1/§5.2 updated. |
| 2026-12-08 | HBase stage 4: orders 1–41 filed (TP 32, weak TP 3, TN 2, weak TN 1, undetermined 3; retry list 7 open); `pc72` added as a third HBase stage-4 node (owner); stage-4 arrows gain the HBase number. |
| 2026-12-08 | Stage 4 (HBase first; pipeline review items 3, 8, 9 and change 7): **analysis scripts are frozen with the design** (known-answer inputs per verdict branch incl. an all-NA sample, an end-to-end run on a real pre-freeze instcheck, sha256 in the results file; a change after a reading runs beside the frozen script and becomes an owner call); **owner calls record the strict literal outcome next to the accepted correction**, and the paper reports strict and lenient counts (PAPER-PLAN §6.1); retry attempts use a stage 4-R + stage 4 brief per row (42, 45 attempt 2); readings use the shared `experiments/measure-lib/` (validated on known answers, a Hadoop NameNode and an HBase RegionServer); HBase stage 4 runs on 7 nodes (pc82, pc85, pc89, pc91 added), up to 6 workers. No step or arrow changed. |
| 2026-12-08 | ATC '27 schedule (owner, `paper/TODO-ATC27.md`): until the deadline phase 1 only closes out — Jingsong's stage-3 queues paused (Yang's is Yang's call), the guided stage-3 agent not pushed further, Cassandra and Hadoop stage 4-R frozen with open owner calls reported as strict + lenient counts; HBase phase 2 wave 1 does not wait for the rest of HBase stage 4 and has node priority over it. Chart notes that repeated 5.1 removed. No step, arrow or result number changed. |
| 2026-12-09 | **New lead source and HBase phase 2 prepared** (owner, 2026-12-09): a holder a phase-1 stage-4 run recorded beyond its verdict may become a candidate row with the owner's approval (Agent `stage-4 (o<order>)`; needed for HBase, whose stage 5 ran before stage 4); new §4 row and dotted arrow S4 → CL; first rows `hbase:OC-460`–`OC-463`. `OOM-exp/hbase/` created (README, `node-requirements.md`: shipped 2.6.7 defaults, open `simple` auth, two-level stage 3-b; `wave1-plan.md`: top 10 + OC-460, ≤ 6 at once; empty `_INDEX.md` and retry list). HBase stage 4 starts no new cases; its nodes go to phase 2 (owner). |
| 2026-12-09 | Phase-1 freeze widened to HBase (owner): HBase stage-4 owner calls (from orders 58, 59, 62–65 on) are no longer ruled one by one and no stage 4-R retries run; the paper reports strict (literal) and lenient (the correction the call proposes, no owner acceptance needed) counts; a call that changed a band or verdict mapping after readings is flagged separately for the owner and listed separately in the paper; phase-2 owner calls are still ruled one by one. HBase phase-2 endpoint rules carried over from Hadoop (caught OOM, refused single allocation, heap boundary below the default) confirmed. No step or arrow changed. |
