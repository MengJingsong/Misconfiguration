# Capacity-Enforcement Exp — Handoff

> **当前状态 / Current status (2026-12-09):** 本文件是操作说明，其中的状态记录可能已过时。当前进度看 [`paper/TODO-ATC27.md`](paper/TODO-ATC27.md)，结果数字看 [`paper/results.py`](paper/results.py)，各步产出看 [`experiments/FLOWCHART.md`](experiments/FLOWCHART.md) §5。
> This file is a how-to; status notes in it may be stale. Current progress: `paper/TODO-ATC27.md`; numbers: `paper/results.py`; per-step output: `experiments/FLOWCHART.md` §5.

> Named `if-check-exp` until 2026-11-11. Paths in this file use the new name; case files, results
> and logs written before the rename keep the old one (the `experiments/if-check-exp` symlink was
> removed on 2026-11-16: read that path as `experiments/capacity-enforcement-exp`).

For a new session picking up `capacity-enforcement-exp` work. Read this first, then
[`experiments/capacity-enforcement-exp/README.md`](experiments/capacity-enforcement-exp/README.md) for the full format spec.
The paused sibling experiment has its own brief at
[`experiments/entry-restriction-exp/HANDOFF.md`](experiments/entry-restriction-exp/HANDOFF.md).

## Which handoff file to use (read first)

**Always check this file first.** It holds the notes common to everyone; personal instructions
and progress live in a per-person file. Work out who you are (ask if unclear), then:

| If you are | Also read | Leave your personal handoff notes in |
|---|---|---|
| **Jingsong Meng** | [`HANDOFF-Jingsong.md`](HANDOFF-Jingsong.md) | `HANDOFF-Jingsong.md` |
| **Yang Wang** | [`HANDOFF-Yang.md`](HANDOFF-Yang.md) | `HANDOFF-Yang.md` |

- **Common notes** (shared background, decisions in force, lessons, nodes, follow-ups that concern
  both people) go in this file, `HANDOFF.md`.
- **Personal notes** (your set's job, progress, batch log, your nodes) go only in your own file.
  Do not edit the other person's file.

**Cleaned up 2026-10-23.** The dated batch logs, per-case run narratives and old node notes were
removed; every closed case's detail is in its case file and results file. The full previous
version is in git: `git show d40ee0c:HANDOFF.md` (older: `git show 2e9cf7b:HANDOFF.md`).

**Project context:** the three project-wide targets are in the repo-root [`README.md`](README.md) §0.
The running plan and findings live in two Google Docs —
[*Meeting Summary*](https://docs.google.com/document/d/1tldFFEk28qtQD0QdsnC2Br-BisTyOUp8OCwG1SZ_6Jk/edit)
and [*Progress Report*](https://docs.google.com/document/d/1gMRFwaTvgahSiRi10ad_Y3CLDkxyF1QTYkAhZ4be4x8/edit).

> **2026-12-08:** Jingsong's current state and the decisions waiting on the owner (HBase stage 4 orders 42–112,
> HBase phase 2, Cassandra and Hadoop confirm runs, open rulings) are in [`HANDOFF-Jingsong.md`](HANDOFF-Jingsong.md),
> "Next session — start here (written 2026-12-08)".

## Latest state and next steps (2026-11-25 ≈ 09:30 EST) — start here

**Numbers.** [`experiments/FLOWCHART.md`](experiments/FLOWCHART.md) §5 is current (as of 2026-11-25): the chart's arrow labels
and box `left:` lines, the §5.1 splits (each step as in = out + left, all closing) and the §5.2 open work with what each
item waits on. Headline (Cassandra/Hadoop): phase-1 case files 344/46, stage 4 run 276/23, stage-5 candidates 636/98
(open 117/98); OOM-exp 79 cases → **52 true positive**, 4 false positive, 23 retry; stage 3-a: 23 known in JIRA, 24 new;
stage 3-b: 36 triggerable by an ordinary user alone (4 pre-auth, 6 any login without grants), 35 confirmed by runs.

**What the 2026-11-23/24 sessions added** (details in the sections below and in `HANDOFF-Jingsong.md`):
- OOM-exp stage 3 split into **3-a (JIRA check)** and **3-b (client trigger check)**; the scope rule **default constraints
  only**; owner rulings (B8/B10/B15/C7/R14 `known-fixed (incomplete)`, an opt-in fix counts, R21/U4 `known-fixed`); wave 7
  (8 true positive incl. R23 = B8 at deployment level, U17 = the vector-literal path; R25, U16 retry).
- Phase 1 as Jingsong: Cassandra extension batches 1–2 (40 case files), Hadoop orders 6–45 (40 case files, stage 4 on the
  newly built pc nodes, first Hadoop stage-5 candidates); `make-writeup-set-ext.py --screen` (covered-constraint screen).
- FLOWCHART rules (experiments/CLAUDE.md): update it with every design **or result-number** change; numbers as
  Cassandra/Hadoop; boxes carry a `left:` line.

**Next work, ready to run** (nodes all idle, no locks, 2026-11-25 09:30):
1. Phase-1 stage 4 (+ stage 5): Cassandra extension 25 waiting (orders 57, 64, 70, 116, 125, 137–239 of batch 2), Hadoop
   (Jingsong) 23 waiting (6, 14, 22, 26–45). See `HANDOFF-Jingsong.md` "Next session".
2. Phase-1 stage 3 next batches: Cassandra extension rows after order 415 (100 left in A–C), Hadoop from order 46.
3. OOM-exp next batch from the 117 open candidates; the 2 open retries (U16, R25 — R25 has a concrete redesign in its row).
4. One stage-3-b confirm run left (see `OOM-exp/cassandra/stage3b-client-trigger/README.md`).

**Waiting on the owner:** the `none`-type stage-4 design (29 Cassandra cases); rulings B19 (T2's form), B21 (failed I-2G
intervention), U13 (deployment vs diagnostic), U15 ("not corrupt input"), B15 (proposed status), R23 (`deployment` for a
point-in-time restore onto a 100 ms dm-delay data volume); stage-3-a flags B10, C7, C8; whether to queue the extension's
band D (5,918/8,993 units); deleting B27's first-attempt data on `pc82:/mydata/s4/b27/` (≈ 49 GB, 10 hprofs; B27 is a true
positive from its clean run on pc91).

**How the 2026-11-24 runs were operated (reuse this):**
- **Node lock:** every node run takes `mkdir /mydata/s4/NODE-LOCK` (owner line inside) and removes it at the end; a run
  that finds it held waits ≤ 60 min, then reports blocked.
- **Usage limit:** two runs hit the 5-hour API limit (≈ 9 M subagent tokens in ≈ 1 h at 16 agents). Keep **≤ 3–5 agents
  at once** for node work.
- **Stopping agents does not stop their node jobs.** Detached drivers (nohup/setsid `batch.sh`, `arm.sh`, harness loops,
  Cassandra/Hadoop daemons, local `rsync`/`ssh` loops) keep running and restarting arms. After any stop or limit hit,
  check every node and this machine with `ps -u $(id -un) -o pid=,args= | awk '/pattern/ && !/awk/'` (not `pgrep -f`, whose
  pattern also matches the checking shell), kill by PID, remove stale locks. Agents are now told to record a detached
  driver's PID (`/mydata/s4/DRIVER-<who>.pid`) and stop it themselves.
- **Local node** of these sessions: `node0.jason92-327358` (40 cores, 251 GiB; `/mydata` root-owned, not writable). Outside
  the repo on it: source copies `~/cassandra-5.0.9`, `~/hadoop-3.4.2`; stage-3 kits `~/writeup-ext/`, `~/writeup-hadoop/`
  (playbook + template copies; `out/o<order>/` holds stage-3/4 outputs and drafts); Cassandra git history for 3-a
  `~/jira-s3/cassandra-history.git`; R25 evidence `/mydata/r25-evidence/`.
- **Hadoop stage 4** needs the x86 build from `hadoop/stage4-runtime-verification/setup-node.sh` (done 2026-11-24 on
  pc91, pc82, pc72, pc75, pc99); Cassandra stage 4 runs on any node (`/mydata/s4/cassandra-base`).

## Redesign of the two experiments (2026-11-17)

Owner's redesign; map and flowchart in [`experiments/FLOWCHART.md`](experiments/FLOWCHART.md), relations in
[`experiments/README.md`](experiments/README.md).

- **Phase 1 gains stage 5 — OOM clue find**
  ([`stage5-oom-clue-find/README.md`](experiments/capacity-enforcement-exp/stage5-oom-clue-find/README.md)): an
  autonomous agent (no patterns) and a guided agent (with
  [`oom-clue-patterns.md`](experiments/capacity-enforcement-exp/stage5-oom-clue-find/oom-clue-patterns.md), 14
  patterns CP-1…CP-14 built from the Cassandra
  [JIRA OOM report](experiments/capacity-enforcement-exp/cassandra/stage5-oom-clue-find/jira-oom-report.md) and
  the phase-2 true positives) read filed case files and write OOM candidates to
  `<system>/stage5-oom-clue-find/phase1-oom-candidates.md`. Stage 3 is back to its 2026-11-12 form.
- **Phase 2 is one OOM agent in two stages**
  ([`OOM-exp/oom-agent-playbook.md`](experiments/OOM-exp/oom-agent-playbook.md)): stage 1 picks from the
  candidate list and [`phase2-retry-list.md`](experiments/OOM-exp/cassandra/phase2-retry-list.md) and writes a
  case file with a frozen design; stage 2 (a fresh session) runs it: **true positive / false positive / retry**.
- **Retired** (in git before this change): guided §3.2/§5/§8a OOM-lead parts, autonomous section E and
  Recheck mode, `recheck-blind.md`, the budget ledger, the OOM lead list, stage-4 rescan claims, the
  back-link playbook and `phase-links/`, the queuing playbook, phase 2's JIRA and data-flow lead sources
  (data-flow tracing dropped; JIRA mining moved to phase 1 stage 5), `pattern-leads.md`,
  `phase1-bypass-leads.md`; the campaign plan is history. Recheck sections already appended to case files
  stay as history; the stage-5 autonomous agent skips them.
- **Migrated:** Cassandra candidate list OC-1…OC-62 (agent `legacy`: 148 old lead rows merged to 59, plus
  B9, C5, B4): 7 true positive, 2 retry, 2 skipped, 51 open. OOM-exp's 17 cases: 7 true positive (B6, C1, C2,
  S1, S2, B8, R1-V), 2 false positive (B1, R6-V), 8 retry (B7, C3, R2–R5, U1, the disk case) — verdict and
  phase-1 case file per case in `OOM-exp/cassandra/cases/_INDEX.md`.

**Waves 1–3 (2026-11-17 22:55 → 2026-11-18 10:30 EST, owner-approved):**
- Stage 5 swept all 304 Cassandra case files with both agents: 251 autonomous and 264 guided candidates
  (OC-63…OC-577; full text in `stage5-oom-clue-find/runs/wave{1,2,3}.md`; advisory triage of OC-63…412 in
  `runs/triage-2026-11-18.md`). Hadoop JIRA OOM report built; CP-15, CP-16 and the CP-8 rewording added.
- Phase 2, 17 cases: **14 true positive** (B10, U2, U3, U4, R7, C5, B9, C4, C6, B12, C7, B13, C8; B15 accepted by the owner
  on 2026-11-18), **3 retry** (R8, B11, B14). All verdicts are judged by
  their own stage-2 agent; the owner decided no independent review is needed (2026-11-18). 128 open stage-5
  candidates that repeat an existing case were closed as `covered by <case>` (owner, from the triage). None of the tested candidates came from the new
  stage-5 agents (all were legacy rows or retries), so no per-agent true-positive rate exists yet.
- The UMass x86 allocation `jason92-326528` went unreachable at ≈ 04:04 on 2026-11-18; the owner replaced it with
  `jason92-326665` (see "Nodes and access"). The owner then deleted all run data on the ten nodes and `pc96` (only
  `/mydata/s4/cassandra-base` remained); wave 4's leftovers are listed under wave 4 below.

**Wave 4 (2026-11-18 13:38 → 19:40 EST, owner-approved; done).** The first phase-2 cases built from **stage-5**
candidates: 11 cases, each testing the mechanism shared by a cluster of candidates from the triage
(`stage5-oom-clue-find/runs/triage-2026-11-18.md`), with the verdict written to **every row of the cluster** (51 rows).
Run as workflow `oom-pipeline-wave4.js` (design → verify per case, deadline 18:07); the owner suspended it at 16:08
with U5–U7 mid-run, and fresh stage-2 agents resumed those three at 18:20 from their frozen designs and work
directories (deadline 20:20). All designs were frozen with sha256 and checked by their stage-2 agent; none needed a
container budget.

| Case | Node | Cluster (primary first) | Verdict | Deciding result |
|---|---|---|---|---|
| U5 | `ms0617` | OC-412, OC-351, OC-352, OC-365, OC-276 | retry | IN × IN key product: PK form OOM 3/3 at 2 GiB, but the deciding CK form spirals in G1 (request-thread OOM 2/5 < 3); CK OOM 3/3 at 8 GiB without control/intervention |
| U6 | `ms0604` | OC-409, OC-140, OC-278, OC-285, OC-410 | retry | 16 MiB unlexable query: one error message per character (92 % of heap), but GC service loss 3/3, OOM 0/3; PREPARE-marker arm OOM 3/3 |
| U7 | `ms0625` | OC-366 | **true positive** | prepared `UPDATE … k IN ? AND c IN ?` (176 KB) builds 4×10^7 rows on the NTR thread: OOM 3/3 at 2 GiB (DELETE 3/3); controls 0/3; guardrail rejects |
| B16 | `ms0611` | OC-282, OC-158, OC-161, OC-162, OC-295, OC-48 | **true positive** | 99,998 range markers with 12 KB bounds pass `tombstone_failure_threshold`: one read OOMs 3/3 at 2 GiB in `LocalDataResponse.build` |
| U8 | `ms0640` | OC-407 | **true positive** | SELECT JSON splits a vector cell into one ByteBuffer per element: OOM 3/3 at 2 GiB |
| U9 | `pc91` | OC-277, OC-63, OC-122, OC-280 | **true positive** | BIG row index with 64 KiB clustering keys ≈ 2× the data: one major compaction OOMs 3/3 at 2 and 4 GiB |
| U10 | `pc82` | OC-322, OC-298, OC-299, OC-309…OC-318, OC-321, OC-44 | **true positive** | unpaged `count(v)` over ≈ 1 GiB is one sub-read: OOM 3/3 at 2 GiB; paging on 0/3 (overlaps U4) |
| B17 | `pc72` | OC-320 | **true positive** | `pk IN (…) ORDER BY ck LIMIT 10` refuses paging and reads every partition whole: OOM 3/3 at 2 GiB; without ORDER BY 0/3 |
| B18 | `pc75` | OC-323, OC-257, OC-266, OC-367, OC-373, OC-41, OC-46 | retry | memtable counter at 216–382 % of the limit under hot-partition CAS contention, T OOM 3/3, but control and intervention also OOM (re-send backlog) |
| C9 | `pc99` | OC-303 | **true positive** (`deployment`, owner ruling) | 256 KiB direct read-ahead buffer per sstable per range scan: 40 scans over 2,000 sstables → direct OOM 3/3 |
| U11 | `pc96` | OC-206, OC-200, OC-201, OC-202, OC-368 | retry | RangeTombstoneList copied per write: real, uncounted, GC thrash, but OOM 0/6; service loss only 1/1 at 512 MiB |

- **Result:** 7 true positive (U7, U8, U9, U10, B16, B17, C9), 4 retry (U5, U6, B18, U11), 0 false positive. None needs
  a new CP pattern. Filed: cluster rows in `phase1-oom-candidates.md` (`true positive (<ID>)` / `retry (<ID>)`),
  the 4 retries in `OOM-exp/cassandra/phase2-retry-list.md`, 11 rows in `OOM-exp/cassandra/cases/_INDEX.md`.
- **First true-positive rates per stage-5 agent (rows tested / true positive):** autonomous 29 / 17, guided 18 / 10,
  legacy 4 / 2. Read with care: rows of one cluster share one verdict, and U10's cluster alone is 12 autonomous rows.
  By cluster primary (one row per case), all 11 came from the new agents: guided 8 primaries / 5 true positive
  (U7, U8, U10, B17, C9), autonomous 3 / 2 (B16, U9).
- **Owner rulings (2026-11-18):** C9 is labelled `deployment` (stage 2 filed `diagnostic` because compaction was
  paused to hold 2,000 sstables; an sstable backlog counts as a deployment state). U5 stays `retry` under the frozen
  "OOM on the request thread" rule (4/5 runs threw OOM inside the window, 2/5 on the request thread).
- **Node data:** all eleven `/mydata/s4/<id>-w4` folders were deleted on 2026-11-20 (owner).

**Wave 5 (2026-11-20 10:30 EST → 2026-11-21 ≈ 00:00, owner-approved): the 9 open retry rows, plus the OC-413…577 triage.**
Run with the Agent tool (not a workflow): one fresh stage-1 design agent and one fresh stage-2 verify agent per case.
Three verify agents (R10, R15, R17) were cut by the API usage limit at ≈ 13:00; their node-side runs had already
finished, and they wrote up at ≈ 21:30 with a dated clock-shift amendment (deadline 03:30).
- **Triage:** `stage5-oom-clue-find/runs/triage-2026-11-20.md` (advisory, statuses unchanged) places all 165 rows of
  OC-413…577: top 5 (OC-533 LZ4 declared-length allocation, OC-504 legacy 2i build page, OC-565 unpaged vector top-K,
  OC-509 range-read fan-out, OC-479 RFP raw responses), 94 covered, 29 not reachable at defaults, 14 too slow, 23 other.

| Case | Retry of | Node | Verdict | Deciding result |
|---|---|---|---|---|
| R9 | C3 | (`pc72`, not run) | **false positive** (owner) | ceiling screen: retention ≤ 246 MiB reachable, ≤ 438 MiB with every default pool at cap; owner closed C3 without the optional run |
| R10 | R5 | `pc99` | retry | owner-approved container 2,048 / heap 1,024: T killed 3/3 but before the compaction; control and intervention also killed (memcg `file_mapped` 170 MiB ate the headroom) |
| R11 | R8 / B7 | `ms0611`+`ms0617`+`ms0625` | retry | S2 backlog and B7 gap both reproduced on the RF=3 ring, but the pending-count gate does not fix the burst; 5-arm calibration cap hit, no counted arm |
| R12 | B11 (+ OC-445) | `ms0640` | **true positive** | slow-query monitor alone keeps whole 16 MB commands + 32 MB hex names past its 50-op cap: OOM 5/5 at 2 GiB (monitor-attributed 3/5 after A-4 added 2 runs), 3/3 at 8 GiB; controls 0/3 |
| R13 | B14 | `ms0604` | **true positive** | v5 tiny-value batch decodes ≈ 10× its wire bytes past the in-flight limit: OOM 3/3 at 2 GiB in decode; never-writes control and 16 MiB limit 0/3; fails to 8 GiB |
| R14 | U5 | `pc91` | **true positive** | CK IN × IN product at a ×1.5 growth step: OOM 3/3 at 8 GiB on the request thread (strict count 3/3 too); fails to 28 GiB |
| R15 | U6 | `pc82` | **B true positive · A retry** | B: 8.4 M-marker PREPARE OOMs 3/3 at 2 GiB in the parse before the 65,535 check; A: trigger frame takes ≈ 218 s to arrive under thrash, 0/3 in the 180 s hold, 3/3 at 4 GiB without controls |
| R16 | B18 | `pc75` | retry | gated client works and T OOMs 3/3, but `concurrent_writes: 4` also OOMs: holder is the stale `BTree.Updater.updateF` pinning flushed memtables (new, release defect) |
| R17 | U11 | `pc96` | retry | thrash never entered at ≤ 8 GiB (commit-log cap flushes at ≈ 150 s); at 15,872 MiB the blob backlog reached ≈ 9 GiB but arrivals were throttled |

- **Owner rulings (2026-11-20):** C3 closed as false positive from R9's arithmetic; R10's container budget approved
  (C4 shape) for V7; R14's verdict decided by its pre-registered rule (OOM on any thread counts with dump attribution),
  strict request-thread count reported beside it.
- **Filed:** case files, retry list (9 rows closed; new open rows R10, R11, R15-A, R16, R17), candidate list (OC-11, 22,
  38, 200–202, 206, 276, 278, 285, 351, 352, 365, 368, 409, 410, 412, 445; OC-140 still reads `retry (U6)`, its literal
  form untested by U6 and R15), `_INDEX.md` rows.
- **Owner rulings after the wave (2026-11-20):** OC-4 (R13's decode copy, protocol v4) closed as covered by R13;
  R12's unmapped holder Q (`QueryCancelledException` renders the whole command, `QueryCancelledException.java:26`,
  logged at `StorageProxy.java:2223`) filed as candidate **OC-578** with the new Agent value `phase-2 (R12)` (new lead
  source: playbook stage 2, stage-5 README and `FLOWCHART.md` updated); R12's A-4 stands; R10's next budget
  (heap 1,280 / direct 640 / container 2,560) is approved for V7.
- **Node data:** all wave-5 run folders were deleted on 2026-11-21 ≈ 01:50 (owner), except R10's sstables and R11's
  golden state, which wave 5b reused and then deleted.

**Wave 5b (2026-11-21 01:50 → 05:50 EST, owner-approved): the 5 open retry rows again.** Same procedure (one fresh design
and one fresh verify agent per case, deadline 07:30 so the nodes are free for the 8 AM batch).

| Case | Retry of | Node | Verdict | Deciding result |
|---|---|---|---|---|
| R18 | R10 / R5 | `pc99` | **true positive** (A and B) | container 2,560 / heap 1,280 / direct 640 (owner-approved): A parked summaries + default merge killed 3/3 in `CompactionExecutor`, P alone / merge alone / redistribution 0/3; B one default merge of 4 × 7 M-partition sstables killed 3/3, smaller merge and `min_index_interval` 512 0/3 |
| R19 | R11 / R8 / B7 | `ms0611`+`ms0625`+`ms0617`, client `ms0604` | retry | CL=ALL calibration set the rate (4,700/s) below V's CL=ONE apply rate (> 5.2 k/s); E kept up, the frozen calibration stop ended it before any T/P arm |
| R20 | R15 A / U6 | `pc82` | **true positive** | 4 GiB matched set: `#` QUERYs + 3 trigger QUERYs OOM 3/3 in the trigger's decode (messages 92.5 %, ≈ 88× counted); control and keep-first-message 0/3; 8 GiB 3/3, 16 GiB 1/1 |
| R21 | R16 / B18 | `pc75` | **true positive** | stale `BTree.Updater.updateF` pins DISCARDED memtables: OOM 3/3 at 2 GiB (2.8–3.2 × C pinned, pool ≤ 0.87 × C); control 0/3; trunk's two-line `reset()` fix 0/3 despite the overshoot; 4 hot partitions 2/2 |
| R22 | R17 / U11 | `pc72` | **true positive** | 15,872 MiB (cassandra-env default): forced RTL copy thrash queues 12 MiB local writes, OOM 3/3 at 446–580 s (≈ 890 queued blobs, 10.4 GiB); control and concurrency 1 0/3; 512 MiB service loss not reproduced |

- **Filed:** retry list (R10, R15-A, R16, R17 closed true positive; R11 closed retry; new open row R19), candidate list (OC-22 →
  R18; OC-200–202, 206, 368 → R22; OC-409/410 → R20), `_INDEX.md` rows. B18's cluster rows (OC-41, 46, 257, 266, 323, 367,
  373) still read `retry (B18)`: they claim the CAS overshoot, which R21 shows is not what runs the heap out — owner to decide.
- **Open owner items:** R21 — does trunk's unbackported fix (CASSANDRA-20780, 2025) make it `known-fixed`?; R21's unclaimed
  lead (patched build at 15,872 MiB still held ≈ 6.8 GiB live after its flushes, no dump); R22's S512 service-loss secondary
  and R20's 2 GiB matched set are possible follow-ups, not retry items.
- **Node data:** all wave-5b run folders deleted 2026-11-21 ≈ 05:55 (owner); every node holds only `/mydata/s4/cassandra-base`.
- **Next:** 8 AM 2026-11-21 batch of 10 candidate cases (OC-533, 504, 565, 509, 479, 104, 383, 147, 291, 404), run as wave 6 (below).

**Wave 6 (2026-11-21 ≈ 08:00 → ≈ 11:20 EST runs; write-up finished 2026-11-23): 10 candidate cases.** One fresh design
and one fresh verify agent per case, one case per node. The stage-2 sessions of B23 and U14 were cut off after their
runs finished; on 2026-11-23 a fresh agent per case wrote §3–§4 from the node logs (no re-runs).

| Case | From | Node | Verdict |
|---|---|---|---|
| U12 | OC-104 (+118) | `ms0611` | **true positive** |
| B19 | OC-533 | `ms0625` | **true positive** (on T2; owner to rule on T2's form) |
| B21 | OC-565 (+456) | `ms0604` | **true positive** (owner to confirm: the frozen I-2G intervention failed) |
| B20 | OC-504 | `ms0640` | **true positive** |
| U13 | OC-383 (+326, 341) | `ms0617` | **true positive** (owner to rule deployment vs diagnostic) |
| U15 | OC-291 (+292) | `pc72` | **true positive** (owner to confirm the "not corrupt input" reading) |
| C10 | OC-509 | `pc91` | **true positive** |
| B22 | OC-479 | `pc82` | retry (retry-list row added) |
| B23 | OC-147 (+13) | `pc75` | **true positive**: 2 GiB OOM 3/3 at K ≈ 15.3 k, 0 refusals; control and LoadingCache fix 0/3; 4 / 8 / 15,872 MiB 3/3 each |
| U14 | OC-404 (+401–403) | `pc99` | **true positive**: 2 GiB OOM 3/3 at ≈ 3,976 empty tables (0.48 MiB/table); control and guardrail 0/3; 4 GiB OOM 3/3 at 8,137–8,225 (owner-approved rerun 2026-11-23, H4-T-2…4) |

- **Filed:** 10 `_INDEX.md` rows, retry-list row B22, candidate-list statuses (the picked rows plus their covered duplicates).
- **Owner rulings (2026-11-23):** B23 — E2/E3 placement counts as `deployment`; B4G run 1 accepted as an OOM (JVM
  self-kill late under full-GC thrash); OC-19/77/145 close fully; OC-148/332 stay open (timeout/expiry hint path not
  driven). U14 — OC-400 stays `open` (many-keyspaces variant not run); 4 GiB ×3 rerun without the service-loss stop
  done: OOM 3/3 at 8,137–8,225 tables, P6 met, largest failing heap 4 GiB (harness OOM grep fixed: it matched the JVM's
  startup `CompileCommand` line; stop now kills the client's process group).
- **Open owner items:** the B19, B21, U13 and U15 rulings in the table above.
- **Node data:** every wave-6 run folder is still on its node (`/mydata/s4/<case>`; B23 keeps a 2.2 GB dump, U14 ≈ 6 GB incl.
  a 2.4 GB dump); delete on the owner's word.

**Stage 3 — JIRA check (added and run 2026-11-23, owner).** New phase-2 stage (`OOM-exp/oom-agent-playbook.md`): every
true positive is checked read-only against Apache JIRA (match level exact / partial / related / none; issue state; fix in
the pinned version or not; shipped docs that warn, source labelled). Cassandra, 30 of the 44 true positives (false positives and
retries excluded; the 14 wave 1–3 true positives were missed by a counting error and are pending), after the owner's rulings of 2026-11-23: **13 mentioned** (6 exact, 7 partial: 10 open, 2 fixed only
after 5.0.9, 1 `known-fixed (incomplete)` = B8), R21 fixed incidentally in 6.0 (known-fixed, not mentioned), 3 documented
only, **13 new**. Results: `OOM-exp/cassandra/stage3-jira-check/` (README counts, one file
per case with its query log) and the `_INDEX.md` JIRA (stage 3) column. Owner rulings (2026-11-23): B8 `known-fixed (incomplete)`
(new label); R13's issue rated related → `new`; a fix in a newer version counts as known-fixed even if its issue does not
describe the mechanism → R21 `known-fixed (not in 5.0.9)` (CASSANDRA-20780), which closes wave 5b's R21 item; B19 and U12
as filed. Cassandra history clone for fix checks: `~/jira-s3/cassandra-history.git`
on the local node (`/mydata/j1` is gone). Hadoop: no phase-2 cases yet, so no stage 3.

**Stage 3-b — client trigger check (added and analysed 2026-11-23, owner).** Could an ordinary authenticated user
(native protocol, defaults) trigger each true positive? Analysis of 30 of the 44 Cassandra true positives (14 wave 1–3 ones pending, see 3-a), nothing run: 22
client-triggerable alone (2 pre-auth, 15 data role, 5 DDL role), 7 given an outside condition, 1 not (R18). Results in
`OOM-exp/cassandra/stage3b-client-trigger/` and the `_INDEX.md` Client (stage 3-b) column. **Confirm runs (same day,
owner-approved, 23 cases on 10 nodes, auth on, least-privilege attacker + victim role): 20 confirmed, 3 partly** — R13
is not pre-auth (multi-frame v5 refused before auth) but any login with no grants; U7 under CassandraAuthorizer ends in
GC service loss with recovery, not OOM (0/3); U14 OOM 1 of 2 runs. C10 drops to data role; C9 also data role given
≈ 220 sstables. New privilege level `login role, no grants` (R13, R20). Every node left with no processes and only small
logs under `/mydata/s4/3b-<ID>/`. Open: repetition across nodes, B21 fan-out, B20/U14 cluster-wide reach.

**Wave 7 (2026-11-24 ≈ 09:15 EST → 2026-11-25 ≈ 00:00; filed 2026-11-25): 10 phase-2 cases (owner-approved batch) + 16
stage 3-b confirm runs.** One fresh design and one fresh verify agent per case, then 3-a, 3-b and (where worthwhile) a 3-b
confirm per true positive. Candidates from the list: OC-585/588, 587/590, 269 (+11 cluster rows), 453, 470/480, 578, 579;
from the retry list: B8 → R23, B22 → R24, R19 → R25.

| Case | From | Node | Verdict | JIRA (3-a) | Client (3-b) |
|---|---|---|---|---|---|
| R23 | retry of B8 (OC-5) | `pc91` | **true positive** (`deployment` proposed: archive point-in-time restore + 100 ms dm-delay data volume as an external fault; owner to review) — 1 GiB OOM in replay 3/3, 1,280 MiB 1/1 | known-fixed (incomplete), exact CASSANDRA-8639 | given PITR restore + slow volume + heap ≤ 1,280 MiB · data role (no confirm) |
| R24 | retry of B22 (OC-479, +39, 469) | `pc82` | **true positive** — 2 GiB OOM 3/3; 4 / 8 GiB survive (5 s deadline) | known-fixed (incomplete), partial CASSANDRA-15907 | given an otherwise idle coordinator · data role (**partly confirmed**, pc72) |
| R25 | retry of R19 (OC-2) | ring `ms0611`/`ms0640`/`ms0617` + client `ms0604` | retry (inflow: no rate SMOOTH; new retry row) | — | — |
| U16 | OC-578 | `pc72` | retry (frozen control not abort-free, V2 unmet; new retry row) | — | — |
| U17 | OC-579 | `pc75` | **true positive** — 2 GiB OOM 3/3, 8 GiB 3/3 | new | alone · login role, no grants (confirmed, pc75) |
| B25 | OC-585 (+588) | `pc99` | **true positive** — 2 GiB OOM 3/3 after 7–8 tables, up to 15,872 MiB | new | given operator profileload · DDL role (no confirm) |
| B26 | OC-587 (+590) | `pc91` | **true positive** — 2 GiB OOM 3/3; all-tables session OOM at 31,744 MiB | new | given operator profileload session · data role (confirm recommended, not run) |
| B27 | OC-269 (+11) | `pc91` | **true positive** — 2 GiB OOM 3/3, 4 GiB and 8 GiB 3/3 | new | alone · data role (SELECT) (confirmed, pc99) |
| B28 | OC-453 | `pc82` | **true positive** — 2 GiB OOM 3/3, 8 GiB 3/3, 12 GiB survives at the 1000-task cap | new | alone · login role, no grants (confirmed 2/2, ms0625) |
| B29 | OC-470 (+480) | `pc72` | **true positive** — 2 GiB OOM 3/3, up to 12 GiB | new (docs partly) | given a replica that missed the attacker's writes · data role (confirmed 4/4, pc82) |

- **Confirm runs (owner-approved, 16, auth on, least-privilege attacker + victim role):** 11 of the 15 cases analysed on
  2026-11-24 — B9 (pc75), B10 (ms0640), B12 (ms0604), B13 (ms0611), C4 (pc99), C6 (ms0617), C8 (ms0625), U2 (pc72), U3
  (ms0625), U4 (pc91), R15-B (pc82) — and R24, U17, B27, B28, B29 of wave 7: **15 confirmed, 1 partly (R24)**. Labels moved:
  B9 to alone · pre-auth (no credentials, direct 1,280 MiB; a half-sent variant also at the auto 15,872 MiB), B13 to
  pre-auth, B12 to login role, no grants; R24 needs an otherwise idle coordinator (0/3 with a victim at 20 ops/s on it, 4/4
  without). U4 reached OOM only at the pre-declared c = 4 (c = 3 0/2 on pc91). B28 needed 4 connections on aarch64 (2 survived).
  New findings: B27 — 3,480 never-authenticated connections supply ≥ 99 % of the backlog once 20 logged-in ones keep the
  request threads busy; R24 and B29 — with system_auth at RF 2 and the shipped LOCAL_QUORUM auth reads, one node's death or
  outage refuses every login that needs it; B28 — any login role can read every `system_traces` row (no role column).
  Totals now: 3-a 53 checked (known 23, fixed upstream 1, documented 5, new 24); 3-b 53 checked (alone 36, conditional
  16, admin 1), confirm runs 39 (35 confirmed, 4 partly).
- **Filed (2026-11-25):** 10 `_INDEX.md` rows (R23 after B8, R25 after R19, R24 after B22, the rest at the end) with JIRA and
  Client cells; Client cells of the 11 confirmed earlier cases; candidate-list statuses (OC-5 `true positive (B8; R23)`, 22
  picked rows → true positive, OC-479 → true positive (R24), OC-578 → retry (U16)); retry list (B8 and B22 closed as true
  positive, R19 closed as retry (R25), new open rows U16 and R25); both stage-3 READMEs; FLOWCHART §5.
- **Interruptions of the day:** ≈ 02:30 EST an API usage limit stopped the phase-1 stage-4 runs (stale locks cleared by the
  owner at 09:15). The first stage-2 sessions of B25, B26 and U16 ended before write-up or cleanup (stale locks of a stop at
  ≈ 15:00 were cleared then); fresh sessions finished them from the node logs, B26 also fixing a nodetool-glob error and
  re-running two arms. R25's first
  attempt was blocked (one node given, four needed); its second, and the first attempts of B27 (pc82), B28 (pc75) and B29
  (pc99), were stopped by the owner at ≈ 16:25 EST; the next attempts of B27, B28 and B29 were cut off by the API usage
  limit at ≈ 18:03 and left nothing; the third runs finished (R25 paused 18:10–20:10 for the same limit). R15-B's first
  confirm attempt left nothing; B10, B12, B13 and C6 confirms were re-checked, not re-run, after their sessions ended
  without a result. The B9, C4 and R24 confirm agents first wrote into the shared scratch folder `scratchpad/h/`
  and overwrote same-named files of other sessions (B9 restored B13's `victim.py`/`nmt.py` from `logs/B13/harness/`).
- **Open owner items:** R23's proposed `deployment` (external-fault reading); U16's retry (freeze an abort-free control, or
  rule that the intervention arm serves as the matched control); R25's retry design; 3-a flags R24 (`new` if 15907 is
  related), B27 (known-open via 21091), B28 (known-open via 13157), B29 (by design via 19018, or known-fixed (incomplete) via
  15907); B26's confirm run (recommended); R24's victim effect not separated. Earlier items (B19, B21, U13, U15, B15
  rulings; B10, C7, C8 3-a flags) stand.
- **Node data left** (no process, no lock anywhere): pc82 `/mydata/s4/b27` ≈ 49 GB incl. 10 hprofs (B27 attempt 1,
  not used as evidence; **deletable**), pc91 `/mydata/s4/b26` 1.3 GB, pc75 `/mydata/s4/u17` ≈ 1.1 GB, pc82 `/mydata/s4/r24`
  ≈ 0.9 GB, pc72 `/mydata/s4/3b-R24` 693 MB, pc91 `/mydata/s4/b27` 508 MB, pc72 `/mydata/s4/u16` 272 MB (one gzipped dump),
  pc72 `/mydata/s4/b29` 118 MB, pc91 `/mydata/s4/r23` 85 MiB, pc99 `/mydata/s4/b29` 60 MB, pc99 `/mydata/s4/b25` 22 MB,
  pc82 `/mydata/s4/b28` 19 MB, pc75 `/mydata/s4/b28` 18 MB; 3-b logs (2–44 MB each) under `/mydata/s4/3b-<ID>` on pc75 (B9,
  U17), pc99 (C4, B27), ms0625 (C8, U3, B28), pc91 (U4), pc82 (R15-B, B29), pc72 (U2), ms0640 (B10), ms0604 (B12), ms0611
  (B13), ms0617 (C6). Delete on the owner's word.

**Other open work** (updated 2026-11-25; the full list is FLOWCHART §5.2):
- Candidate list: **117 open** (Cassandra) and 98 (Hadoop, all new 2026-11-24/25). The 2026-11-18 §2/§3 and 2026-11-20
  "covered" triage lists and B18's rows were closed on 2026-11-24 under the owner's rules; 65 rows were recorded as passed
  over by the wave-7 pick (owner: they stand).
- Retry list: 2 rows `open` (U16, R25).
- Hadoop: JIRA OOM report built; phase-1 stages 3–5 running in Jingsong's queue (orders 1–45 written up); no Hadoop phase 2.
- Earlier verdict calls (R1/R6 take their `-V` verdict; C3 retry by the mixed-status rule; B1 false positive;
  disk case closed as skipped) stand unless the owner revisits them.

## Next job (2026-10-23): two people, two sets

The 337 band A/B/C units that no case file targets yet are split into two sets. Each person uses
fresh autonomous agents to write up a case per target and verifies each at stage 4.

| Owner | Handoff | List | Units / targets |
|---|---|---|---|
| Jingsong | [`HANDOFF-Jingsong.md`](HANDOFF-Jingsong.md) | [`writeup-set-A.csv`](experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/writeup-set-A.csv) | 168 / 159 |
| Yang | [`HANDOFF-Yang.md`](HANDOFF-Yang.md) | [`writeup-set-B.csv`](experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/writeup-set-B.csv) | 169 / 161 |

The personal handoffs hold the job, the procedure and the progress; this file holds what both
share. Update the "Current state" numbers below when a batch closes (last: 2026-10-27, set A batch 11).

## What this experiment is

Part of the **misconfiguration** project (Target 1: find resource constraints that limit memory or
disk usage; Target 2: show how the code enforces each; Target 3, bypass analysis, is out of scope
here), on **Apache Cassandra 5.0.9**. `capacity-enforcement-exp` inventories **capacity checks** — a comparison
of usage against a limit — and the **decision points** they feed, where one outcome lets a memory-
or disk-significant allocation happen and the other blocks, defers or rejects it. It is a standalone
inventory: no cross-referencing with `entry-restriction-exp`, no shared infrastructure; bypasses
noticed along the way are noted in case files for Target 3, not chased.

**Four stages:** (1) CodeQL finds the comparisons; (2) an AI ranks every row into bands A–D;
(3) agents read the source and write a **case file** per line, with an **estimate** and a two-tier
(unit + cluster) verification design; (4) an AI audits and runs each design and files the verdict.

## Current state (2026-10-25)

- **2026-11-11, stage-1 extension beyond `if`, Cassandra (pushed 2026-11-11).** New queries `EnforcementPlaces.ql` and `CapacitySetPlaces.ql` (counted `for`
  loops dropped); pilot:
  `experiments/capacity-enforcement-exp/cassandra/stage1-codeql-preprocessing/pilot-2026-11-11.md`.
  Stage 2 banded all 6,439 new units (uids `E:` / `C:`, same `bands.csv`): A 90, B 124, C 307,
  D 5,918, with the anchors passing on all 33 batches. **New write-up set:**
  `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/writeup-set-ext.csv`, 515 units
  of bands A–C. 7 of them are already a case's target, and 49 capacity-set units name a constraint
  that already has cases (`stage3_record` says which). **Owner: Jingsong (2026-11-11).** Band A batch 1 (10 cases) closed at stage 4 on 2026-11-12; 43 rows of orders 1–52 skipped as covered by existing cases (the known-constraint marker misses most of them): see `HANDOFF-Jingsong.md`, "Cassandra extension set". Hadoop
  copies of the queries were written and run the same day: 5,599 new enforcement places and
  5,119 capacity-set rows (`experiments/capacity-enforcement-exp/hadoop/stage1-codeql-preprocessing/pilot-2026-11-11.md`).
  Hadoop stage 2 banded the 9,990 units the same day (A 110, B 272, C 615, D 8,993; anchors passed
  on all 50 batches). The 997 A–C units were appended to Jingsong's `queue.csv` (orders 750–1746);
  the D units are not queued and Yang's queue is unchanged.

- **Stage 1:** 17,343 `if` statements → 4,489 numeric comparisons + 1,099 helper-guarded rows.
- **Stage 2:** 4,789 units banded (A 134, B 174, C 94, D 4,387); `cassandra/stage2-ai-preprocessing/bands.csv`.
- **Current totals (recomputed 2026-11-23 from `_INDEX.md` §1 and the set CSVs; the 2026-10-27 counts below are history):**
  **304 case files** (guided 29, autonomous 275; estimate positive 137, negative 160, undetermined 7); set A has
  written up 154 of its 159 targets; **stage 4 run on 261 of 304** (TP 122, FP 0, TN 98, FN 6, undetermined 16, plus
  weak TP 6 / TN 12 / FN 1); 43 not run (29 of them `none`-type cases awaiting an owner decision).
- **Stage 3 (as of 2026-10-27):** bands A, B and C fully read; **115 case files** (29 guided, 86 autonomous; estimate
  positive 56, negative 59). 65 of the 402 A/B/C units were a case's target before the two-set job;
  the other **337** are that job (2 accepted candidates in `predicted-positive.md`, the rest rejected
  lines in `predicted-negative.md`, ~151 rows). Set A has written up **78** of its 159 targets
  (batches 1–11, 2026-10-24/27); set B none yet. Nothing is undecided. Band D is not read.
- **Stage 4 (as of 2026-10-27):** **all 115 closed**, run 1 only (set A batch 10: `lc` also ran a second cluster pass, same session): 94 Confirmed, 4 Refuted,
  16 partial, 1 not confirmed. **Outcome class:** 51 true positive, 0 false positive, 46 true
  negative, 5 false negative, 13 undetermined (all autonomous, mostly the cluster tier).
  Per-case verdicts: `cassandra/stage3-ai-deep-read/_INDEX.md` §1. *(The counts above predate set A's later
  batches; `_INDEX.md` §1 is the current record.)*
- **2026-10-27, four non-config positives closed** on nodes `pc39`, `pc32`, `pc29`, `pc41` of
  experiment `jason92-321705` (JDK 11.0.32.1, Ant 1.10.12, 40 cores, 251 GiB; one case per node, run 1 only,
  no run 2): `default_page_size-cqlgroupbylimits_onclose-rowlimit` (U/C Confirmed), `diagnostic_event_memory_store_max_size-store-keyhead`
  (U/C Confirmed), `trie_2gb_hard_limit-allocateblock-leadbit` (U/C Confirmed), `max_compaction_flush_memory_in_mb-getmode-maxmembytes`
  (U Confirmed, C Partial: bypass at a 1 MiB cap). All four true positive. `predicted-positive.md` has no open stage-4 rows now.
- **2026-10-28, 14 hard-coded-constant cases from the non-config job closed at stage 4** (set A rows 7, 85, 103, 107, 114, 115, 117, 120, 127, 130, 131, 138, 141, 142; nodes `pc39`, `pc32`, `pc29`, `pc41`, run 1 only, no run 2): 8 true positive (`counter_cache_size` at three sites, `nopcache_capacity`, `monitoring_max_operations`, `virtual_logs_max_rows`, `mutation_repair_rows_per_batch`, `row_overhead_size`), 5 true negative (`seed_count_warn_threshold`, `max_space_usable_for_compactions_in_percentage` range, `repair_session_space` minimum, `repair_disk_headroom_reject_ratio`, SAI `segment_write_buffer_size`), 1 false negative (`prepared_statements_cache_size` preload threshold: Not confirmed, bypass through eviction tombstones in the `system.prepared_statements` memtable). The `counter_cache_size` cases share one run. Verdicts: `cassandra/stage3-ai-deep-read/_INDEX.md` §1. Open: `predicted-negative.md` still lists the entries of the 27 set A rows written up on 2026-10-27; row 7's note in `undetermined.md` §5.2 still says "not a case".
- **2026-10-28, hard-coded-constant batch 1 closed at stage 4** (7 of the 28 remaining hard-coded-constant cases, grouped in `experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/hardcoded-batches.md`; nodes `pc39`, `pc32`, `pc29`, run 1 only, no run 2): all 7 true negative, U/C Confirmed, does not cap: `excess_waste_bytes` at three sites and `excess_waste_offset` (AtomicBTreePartition), `max_region_size` (NativeAllocator), `hints_write_buffer_size` and `write_buffer_size` (HintsWriter). Caveat: `excess_waste_bytes-updatewastedallocationtracker-wastedbytes-2` cluster verdict rests on the small-batch workload only (the big-batch workload WE failed on the node, runbook defect D2). Batches 2-4 (21 cases) not started. Open: `predicted-negative.md` still lists these entries.
- **2026-10-28, hard-coded-constant batch 2 closed at stage 4** (nodes `pc39`, `pc32`, `pc29`, `pc41`, run 1 only): 5 true negative (`logs_virtual_table_default_rows`, `max_unsigned_short` validateIndexedValue, `name_length` custom index column name, `filename_length` snapshot name, `schemaconstants_name_length` keyspace name) and 2 undetermined: `max_shard_split` (U Confirmed, C Not confirmed: the positive control `max_sstables_to_compact` never bound) and `table_name_length` (U Confirmed, C Refuted: heap after GC +60.7 MB at 500 tables with 222-char names vs 8-char, probably per-table metric MBean names; reads as a false negative at cluster level). Caveats: `filename_length` cluster heap missed its 1 MiB tolerance by 0.5 MiB (G1 noise about 16 MiB; filed Confirmed, overrule if strict); `schemaconstants_name_length` shows +4.2 MB, probably a small real effect inside cluster resolution. Batches 3-4 (14 cases) not started.
- **2026-10-28, hard-coded-constant batches 3 and 4 closed at stage 4** (14 cases, nodes `pc39`, `pc32`, `pc29`, `pc41`, run 1 only): 11 true negative and 3 undetermined. Undetermined: `block_size-add-blockindex` (U Confirmed, C Refuted on a frozen 10% disk bound: 26.8% difference, all in numeric-values files), `block_size-writeposting-blocksize` (C Not confirmed on a frozen 5% bound; the agents filed both as true negative, the index says undetermined per the README rule and each results file notes it), `super_block_size` (C Not confirmed; heap too noisy). All 28 hard-coded-constant cases are now closed. Caveats: `max_array_length` is true negative only if the claim is read as "in practice" (one writer's start-value list is bounded near 2 GiB at artificial widths; strictly an FN); the pc32 agent ran up to six nodes at once on pc32 against the one-run-per-node rule; many frozen sub-range predictions were missed and left unedited (see each results file). **Harness side effect:** a blanket `sed -i` over `harness/*/unit-run.sh` on 2026-10-28 ~19:45 removed `-XX:+UseSerialGC` from about 160 scripts; the two tracked files that had it were restored, but untracked scripts (batches 1-2 and others) may have lost it and the script text may not match what ran; verdicts rest on run logs on the nodes.
- **2026-10-28, design for `none`-type cases recorded** (proposal, not yet run): `experiments/capacity-enforcement-exp/stage4-runtime-verification/none-type-design.md`. 42 of the 50 `none` cases are unrun; 31 of those declare both tiers `n/a`. Not yet decided: whether to run the 11 with designs, write new designs for the 31 (kinds 1 and 3 first), or close the 31 as "Confirmed from source, not run" and keep them out of the true-negative count.
- **2026-10-29, first `none`-type batch run at stage 4** (13 cases, unit tier only, cluster `n/a`; nodes `pc39`, `pc32`, `pc29`, `pc41`, run 1 only), designs from `stage4-runtime-verification/none-type-design.md` and the drafts `none-type-drafts-kind1.md` / `-kind3.md`, applied to each case file as dated B2 amendments. 10 Confirmed / does not cap / true negative: `readfully-dest_length`, `read-count`, `checklimit-length`, `compose-buffer_remaining`, `addall-size`, `hascomponent-i_nextsize`, `isempty-size`, `resizeto-newcapacity`, `capacity-newcapacity`, `allocateblock-inchunkpointer`. 3 Not confirmed / undetermined, all on small-cell noise criteria: `iscolumnrange` (reading with the noise row set aside: does not cap, TN), `doesaggregation` (set aside: bypass, caps by query shape, FN; retained result 12.4 MB plain vs 168 B for `max`), `needfiltering` (set aside: bypass, soft gate that ALLOW FILTERING skips, FN; rejected query costs 13.4 kB vs 0.4/3.9/39.2 MB with ALLOW FILTERING). Open: overrule the three, if wanted. `resizeto`/`capacity` verdicts rest on the ruling that a skipped transient copy is not a cap (added to `none-type-design.md` §4). Audit finding for stage 3: `RangeTombstoneList.add()` line 178 double-counts `boundaryHeapSize`, inflating `unsharedHeapSize()` by 240,000 B per 1000 adds and feeding memtable accounting (`BTreePartitionUpdater.java:121`); effect on flush timing not measured. Not run: 5 `none` cases to close "from source, not run" (`isempty-size-2`, `hasunrestrictedclusteringcolumns`, `isdone-remainingcount`, `hascomponent-componentbounds_size`, `allocateoversize-peer`) and the 18 kind-2 cases. 21 of 50 `none` cases now have a verdict (17 true negative, 4 undetermined); 29 are not run.
- **2026-10-29, weak outcome classes added** (rule in `stage4-runtime-verification/README.md`, Outcome class): a case whose cluster tier could not settle the effect is classed from its unit tier alone when that tier is Confirmed or Refuted, as *weak* true positive / false positive / true negative / false negative, counted apart from the strong classes. Applied to 18 of the 23 undetermined cases in `_INDEX.md` §1: 5 weak TP, 12 weak TN, 1 weak FN (`largestRatio`, unit Refuted, cluster Confirmed). 3 carry `(cluster disagrees)`: `largestRatio`, `block_size-add-blockindex`, `table_name_length`. 5 stay undetermined: `flushLowWaterMark`, `OTCP_LARGE_MESSAGE_THRESHOLD` (unit Not confirmed) and the three kind-2 `none` cases (`iscolumnrange`, `doesaggregation`, `needfiltering`). Strong counts unchanged: 67 TP, 0 FP, 98 TN, 6 FN, 43 not run.
- **2026-10-29, new case definition applied as a re-trace** (definition in `stage3-ai-deep-read/README.md` §6: a case is a constraint–capacity pair from an `if` comparing usage with a capacity; config = the constraint is initialized by yaml or JVM property, everything else non-config; no traced constraint = not a case). Four read-only agents re-traced all 237 case files; the owner ruled: comparisons against 0 can be valid cases, grow-on-demand buffers count their initial literal as the constraint, validation `if`s are not cases, multi-constraint cases split into pairs, stage 4 results kept as filed. Result by case (old Type column unchanged; new column `Type (2026-10-29)` in `_INDEX.md` §1; data in `case-retrace-2026-10-29.csv` and `constraint-pairs-2026-10-29.csv`): config 62, non-config 96, mixed 12, not-a-case 67; 170 valid cases give 233 pairs (7 flagged `review` in the pairs file). The pair file inherits the case's outcome class, stage 4 did not measure pairs separately. 58 run cases varied only the operand or load, not the constraint (`stage4_varied` in the case file CSV); their verdicts are kept. Judgement calls by the agents and by the orchestrator, open to overrule: the three `unclear` validation/reconciliation cases made not-a-case, `releaseItem` and `mutation_repair_rows_per_batch` made valid. Old per-class counts in this file predate the re-trace.

## Decisions in force

- **Rename and two kinds of starting place** (2026-11-11, Jingsong): `if-check-exp` is now
  `capacity-enforcement-exp` (folders `experiments/capacity-enforcement-exp/` and
  `codeql-queries/<system>/queries/capacity-enforcement-exp/`; the transition symlink `experiments/if-check-exp`
  was removed on 2026-11-16; frozen records keep the old name). A case starts from an
  **enforcement place** (usage compared with a capacity, in any form: `if`, ternary, loop,
  `switch` on a verdict, clamp, library call, ...) or a **capacity-set place** (where a capacity
  gets its value), and is traced backward to the constraint and forward to the usage effect.
  Per-item limits count; an initial-size hint is a capacity (the 2026-10-29 grow-on-demand rule
  stands). The extension is made **in stage 1 only** (new CodeQL queries; no new feed); stages 2–4
  keep their instructions and playbooks. Pilot on Cassandra first, then Hadoop. Definition:
  `experiments/capacity-enforcement-exp/README.md` §3.7; plan:
  `experiments/capacity-enforcement-exp/stage1-codeql-preprocessing/README.md`.

- **Two agents** (2026-10-19): the **autonomous agent** gets only
  `playbook-autonomous.md`, `_TEMPLATE-autonomous.md` and a `file:line`, run by hand in a fresh
  Claude Code session in a copy of the source outside this repo; the **guided agent** gets human
  suggestions and asks per case whether to read the autonomous file. A case file's agent is its
  suffix: `<stem>--autonomous.md`, `<stem>--guided.md`. No leakage control beyond that.
- **Estimate vocabulary:** stage 3 predicts `positive` (usage follows the constraint), `negative`
  (it does not, with a **Ground**) or `undetermined`. A negative line still gets a full two-tier
  design that tests that usage does **not** follow the constraint, with a positive control.
- **Every rejected line is a write-up item** (2026-10-19): it leaves `predicted-negative.md` once
  its case is verified at stage 4. `predicted-negative.md` is the only rejection file.
- **Stage 4 has no human gate** (2026-09-30): the AI audits, runs, self-checks and files the
  verdict; Jingsong may overrule any verdict (record it with date and reason).
- **Verdict wording:** "Confirmed" always means the file's own claim held; each results file
  records the claim tested and the **Effect on the constraint**, and since 2026-10-22 the
  **Outcome class** (estimate vs stage-4 effect, stage 4 taken as truth; definition in
  `stage4-runtime-verification/README.md`).
- **Frozen predictions** (2026-10-22): no conclusions row or prediction is changed after any
  reading; an unmatched reading is "Not confirmed (no matching row)". Amendments are dated and made
  before the first reading.

## Working preferences

- **Plan before editing** rules, naming, scope or folder structure: give an opinion or a
  file-by-file plan and wait for Jingsong's go-ahead. Small factual fixes need no plan.
- **Commit and push only on request**, asked separately. Two people now commit to `main`:
  `git pull --rebase` before every push.
- **Sync before restructuring:** files are also uploaded to GitHub directly, so `git fetch` and
  compare with `origin/main` before renaming or reorganizing.
- **Keep settled decisions** (for example, no cross-referencing `entry-restriction-exp`).

## Where things live

- **Repo:** `MengJingsong/Misconfiguration` on GitHub; no checkout on the CloudLab shared mount.
- **`systems/cassandra/source/`** — the pinned source (`apache/cassandra` tag `cassandra-5.0.9`,
  commit `b5f2a54`, unmodified, committed 2026-10-22). Read and cite from it; never build in it.
  Confirm with `build.xml` `base.version` = `5.0.9` and `git status systems/cassandra/source`
  (nothing changed). GitHub links: `.../blob/cassandra-5.0.9/<path>#L<NN>`, line checked in the
  local file. Records before 2026-10-22 name the old `cassandra-src` clone (same files).
- **`systems/hadoop/source/`** — the pinned Hadoop source (`apache/hadoop` tag `rel/release-3.4.2`,
  commit `84e8b89`, unmodified, committed 2026-11-04). Same rules as the Cassandra source.
- **`experiments/capacity-enforcement-exp/`** — method docs at the root, Cassandra data under `cassandra/`.
  Short paths in this file such as `cassandra/stage3-ai-deep-read/_INDEX.md` are relative to
  `experiments/capacity-enforcement-exp/`.
  - `README.md` — format spec, the three rules (§3.4–§3.6), required content, version pinning (§2).
  - `stage1-codeql-preprocessing/` — pointers only; queries in `codeql-queries/`, CSVs gitignored.
  - `stage2-ai-preprocessing/` — `bands.md`, `playbook.md`, `README.md`.
  - `stage3-ai-deep-read/` — both playbooks and templates, and `README.md`.
  - `stage4-runtime-verification/` — `README.md` (run protocol, safety rules, outcome class),
    `_TEMPLATE.md`, `none-type-design.md`.
  - `cassandra/` — the Cassandra data, one folder per stage:
    - `stage2-ai-preprocessing/bands.csv` (per-row verdicts).
    - `stage3-ai-deep-read/` — `cases/`, `_INDEX.md` (master index; §4 holds the autonomous
      files' sha256), `predicted-negative.md`, `predicted-positive.md`, `undetermined.md`,
      `writeup-set-A.csv`, `writeup-set-B.csv`.
    - `stage4-runtime-verification/` — `environment.md` (**start here on a new node**),
      `environment-notes.md`, `case-notes.md`, `copy-source.sh` (local working tree with a git
      baseline), `results/<stem>.md` + `results/<stem>/run1/`, `harness/<stem>/`, `timing/`.
  - `hadoop/` — Hadoop instance: stage 1 done 2026-11-04 (`hadoop/stage1-codeql-preprocessing/`).
    Stage 2 done 2026-11-04 (`hadoop/stage2-ai-preprocessing/`): all 9,684 units banded in
    `bands.csv` — A 90 (incl. 18 anchors), B 170, C 489, D 8,935; run record and caveats in its
    README, anchors in `anchors.md` (one retired from the gate). Stage 3 started 2026-11-06 (split
    and procedure in `hadoop/PROCEDURE.md`). **Hadoop autonomous playbook and template** (shared by both
    people): `hadoop/stage3-ai-deep-read/playbook-autonomous.md`, `_TEMPLATE-autonomous.md` — use these,
    not the Cassandra ones, for Hadoop case files. Hadoop stage 4: Yang's environment is ready (2026-11-06,
    local node, `hadoop/stage4-runtime-verification/environment-yang.md`); Jingsong's is ready too (2026-11-06,
    `pc41`/`pc39`/`pc29`, `hadoop/stage4-runtime-verification/environment-jingsong.md`; `pc41` is also Yang's node).
- **`codeql-queries/`** — the CodeQL packs; results gitignored, regenerated per machine.
- **Outside the repo (CloudLab `/proj/misconfiguration-PG0/`):** `tools/codeql/`, `codeql-dbs/`,
  and the superseded `git-repos/cassandra-src` clone.

## Stage-4 recipe

Protocol: `stage4-runtime-verification/README.md` ("The run protocol").

1. **Step-0 audit** against `systems/cassandra/source/`: re-read every load-bearing citation,
   check the trigger really reaches the check (find the `OperationType` / caller it produces),
   check the predictions have numbers and the workload arithmetic reaches the limit. Fix what the
   source shows as dated amendments; write the audit and the frozen hash of the prediction tables
   into the results file **before any reading**.
2. Harness in `harness/<stem>/` (unit test + one run script per case with `EXPECTED:` lines, a stop
   on a failed first-trigger check, node stopped on any exit); instrument-check it. Shakedowns are
   not readings. Write audit, amendments, freeze hash and harness to the repo before run 1.
3. Run 1: unit tier, then each cluster label as a background job; read `summary.txt`, not whole
   logs; pull small excerpts to `results/<stem>/run1/`, full logs stay on the node.
4. **Independent self-check** that re-parses the raw logs; fill the results file and outcome class,
   the case file's feedback section, `_INDEX.md`; decide run 2 and say why.

## Lessons

**Design**
- With one table, "how much to reclaim" logic is invisible: use several tables plus a Byteman
  `AT LINE` mutant. Unthrottled stress puts peaks at flush throughput, not the limit.
- "Counts items, not bytes" and "soft target, not a ceiling" are weak rejection grounds when each
  item has a known size or the target is a configurable byte count (those lines mostly cap).
  Hard-coded water marks and pool-internal bookkeeping did not cap.
- Read the real resource first and the check's counter second (counters are asynchronous
  estimates); a counter's own trace does not show it tracks the resource.
- Any request held longer than 12 s needs `native_transport_timeout` raised (the coordinator waits
  for the nearer of it and the verb timeout). 5.0 also caps the internode mutation deadline at it.
- `native_transport_max_threads` (128) limits messages held per sender and queued depth;
  `cassandra-stress` limits itself to 1,024 requests in flight (raise `connectionsPerHost`).
- Check a request's size against `LARGE_MESSAGE_THRESHOLD` (131,071 B on the CQL side) before
  predicting its path. Large native-v5 requests leave unreturned direct buffers: use protocol 4
  for direct-memory readings with large client writes.
- `nodetool compact` is a `MAJOR_COMPACTION`; a background compaction (`enableautocompaction`) is
  `COMPACTION`. The first abort or first use in a JVM carries one-off allocation: warm up first.

**Running**
- The node runs from `build/apache-cassandra-*.jar`: Byteman helper classes go on the boot class
  path; a rule on a JDK class needs `boot:`; Byteman's parser needs `(new X(…)).m()`;
  `CassandraDaemon` closes stdout, so trace to a file. Move Byteman listeners off 9091 when two
  JVMs share a host (BMUnit: `-Dorg.jboss.byteman.contrib.bmunit.agent.port=19091`).
- A standalone client JVM on Cassandra classes needs `conf/jvm11-clients.options` on JDK 11. The
  bundled Python driver: use protocol 5 for per-replica failure codes; on one node use
  `DCAwareRoundRobinPolicy` and `token_metadata_enabled=False`.
- Guardrail tests need `PasswordAuthenticator` plus an ordinary role (with `AllowAllAuthenticator` every client is a superuser and guardrails never fire); `bti` needs `storage_compatibility_mode: NONE`; memtable regions come from JNA `malloc`, so NMT cannot see them (read `RssAnon`), and set `memtable_cleanup_threshold: 0.99` or the pool limit is never reached (set A batch 7).
- Several local nodes applying every write stall on a spinning disk: put data on a tmpfs.
  Timed-out writes expire in the sender's queue and are hinted: truncate hints between arms.
- `ant testsome` forks a 1 GiB JVM (`maxmemory` overrides `-Xmx`); every test copied into a tree
  is compiled by every later `testsome` there; Ant's 1 s timestamps defeat a mutant built from a
  copied `build/` (delete the class files). Never run `ant` in a tree a node runs from.
- A node refuses `concurrent_writes: 1` (set 2, then `nodetool setconcurrency <stage> <n>`, the
  two-argument form). Live heap: the `GC.class_histogram` total, not `GC.heap_info` after `GC.run`.
  Read `RssAnon`, not `VmRSS`. logback rolls `system.log` at local midnight.
- Launch node scripts as `( setsid nohup … < /dev/null > /dev/null 2>&1 & )`; wait with bounded
  background polls, never a foreground `sleep`, and inside the agent's turn. Kill by PID
  (`pkill -f` can match its own shell); match daemons by `java` and working directory. Scripts
  synced to a node can lose the execute bit (call them with `bash`); never edit a running script.
- `grep '^ERROR'` misses messages on the next line; compare numbers in Python, not ad hoc `awk`;
  a self-check matching log seconds takes the last line at or before the second.

## Open follow-ups (not assigned)

- **Upstream bug candidates (JIRA check first):** native-v5 large-request frame buffers never
  returned (`networking_cache_size`, `OverflowSize` grows); `BufferPool` overflow trims drive
  `OverflowSize` negative (`NORMAL_CHUNK_SIZE`); pre-V5 THROW-path direct-memory retention;
  `MAX_HINT_BUFFERS=1` deadlocks the hint path; `sendWriteWithCallback` holds a refused write until
  the timeout (`internode_max_message_size`); `maxHintsInProgress` can never fire (bare
  `CacheLoader`, `StorageProxy.java:203`); `SerializingCache.clear()` does not free native memory (removal cause EXPLICIT, the listener frees
  only evictions; seen in `entry-size-limit` and `row_cache_size` cases, 2026-10-25); `ChecksummedDataInput.close()` never returns the decompressed hint block (BufferPool `OverflowSize` drifts ~6.6 MB per closed hints file) and `CompressedChecksummedDataInput` allocates a forged block-header size unchecked (512 MiB header → 563.7 MB; set A batch 5, 2026-10-25); a forged 512 MiB block header in `EncryptedChecksummedDataInput` allocates ~537 MB heap garbage plus ~537 MB direct memory cached on the reading thread (set A batch 6, 2026-10-26); `ValidationManager.java:62-63` computes `repair_session_space * 1048576 / RF` in `int` (wraps for ≥ 2048 MiB: tree depth 1; set A batch 7); `MemtableOffHeapDataSize` gauge registered under the name `MemtableOnHeapDataSize` (`TableMetrics.java:507`) and `AllMemtablesOffHeapDataSize` covers only the current memtable; `nodetool setcachekeystosave` says "0 to disable" but 0 means save all (`AutoSavingCache.java:305`); stale "1G default" text/log message in `IndexMode.java:60`/`:192` (real default of `max_compaction_flush_memory_in_mb` is 0.15 GiB); `MEMTABLE_TRIE_SIZE_LIMIT`
  (`cassandra.trie_size_limit_mb`) has no reader (the trie threshold uses `cassandra.memtable.row_overhead_size`).
- **Reruns that could settle undetermined cluster tiers:** the `SEPExecutor` cases (pin
  `native_transport_max_threads`, throttle the load), `flushLowWaterMark`, the SAI sawtooth,
  `NORMAL_CHUNK_SIZE` with held frames, a throttled arm for `commitlog_total_space` `:259`.
- **Stage-3 notes not yet applied to filed cases:** `SystemKeyspace.java:1919` as a second check
  site of `prepared_statements_cache_size`; stream receive (`StreamSession.checkDiskSpace()`) as a
  second decision point of `max_space_usable_for_compactions_in_percentage`; `max_mutation_size` §5
  calls `commitlog_total_space` a ceiling (it is a reclaim target); `file_cache_size` §4 names
  `applyConfig()` (it is `applySimpleConfig()`). Older rulings and notes: previous version above.
- **Remaining band-D lines in `predicted-negative.md` §10** (`SEPWorker`, `SharedExecutorPool.java:137`,
  `SEPExecutor.java:373`): low value after the `SEPExecutor` results.
- **`undetermined.md` §2 re-audit** (rejections made under the old pattern-(a)-only scope) and
  **band D** (4,387 units, one filed case already came from it).

## Nodes and access (updated 2026-11-18; 2026-11-25: local node `node0.jason92-327358`, all ten idle, Hadoop built on the pc nodes)

**Available remote nodes (owner's list, 2026-11-17):** the ten below, all reached from the local node
`pc96` with plain `ssh <name>` (`setup-node.sh --peers` blocks in `~/.ssh/config`, shared deploy key,
user `jason92`); passwordless `sudo`, cgroup v2, Ubuntu 22.04, NTP synchronized. Checked 2026-11-17.
Earlier allocations (`apt138/140/149/179/190`, and the `pc07/12/06/13` set below) are no longer
available.

| Node | Host (experiment) | Arch / cores / RAM | Local disk | LAN | State 2026-11-17 |
|---|---|---|---|---|---|
| `pc91` | node0.jason92-326665 (UMass) | x86_64 / 32 / 125 GiB | `/mydata` 715 GiB | `10.10.1.1` | new allocation 2026-11-18: JDK 11.0.33 + Ant, `/mydata/s4/cassandra-base` copied from `pc96`, smoke-tested |
| `pc82` | node1.jason92-326665 | x86_64 / 40 / 125 GiB | 715 GiB | `10.10.1.2` | same (replaces `pc84`) |
| `pc72` | node2.jason92-326665 | x86_64 / 40 / 125 GiB | 715 GiB | `10.10.1.3` | same |
| `pc99` | node4.jason92-326665 | x86_64 / 32 / 125 GiB | 715 GiB | `10.10.1.5` | same |
| `pc75` | node3.jason92-326665 | x86_64 / 40 / 125 GiB | 715 GiB | `10.10.1.4` | same |
| `ms0625` | node0.jason92-326377 (Utah m400) | **aarch64** / 8 / 62 GiB | 35 GiB | `10.10.1.1` | JDK 11 + Ant; **a Cassandra node was running** (OOM-exp) |
| `ms0640` | node1.jason92-326377 | aarch64 / 8 / 62 GiB | 19 GiB | `10.10.1.2` | JDK 11 + Ant |
| `ms0604` | node2.jason92-326377 | aarch64 / 8 / 62 GiB | 30 GiB | `10.10.1.3` | JDK 11 + Ant |
| `ms0611` | node3.jason92-326377 | aarch64 / 8 / 62 GiB | 35 GiB | `10.10.1.4` | JDK 11 + Ant |
| `ms0617` | node4.jason92-326377 | aarch64 / 8 / 62 GiB | 37 GiB | `10.10.1.5` | JDK 11 + Ant |

- **2026-11-18:** the UMass experiment `jason92-326528` (`pc91/84/72/99/75`) went unreachable at ≈ 04:04 and its data is gone; the owner's new allocation `jason92-326665` is `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (table above). All ten nodes and `pc96` had their run data deleted on 2026-11-18 (owner); wave 4 then left one `/mydata/s4/<id>-w4` folder per case (sizes under wave 4 above). As of 2026-11-20 every node has `/mydata/s4/cassandra-base` (the `ms0625` jar differs from `ms0611`'s; R11 copied `ms0611`'s build to the ring); on the m400s `/mydata` is owned by root, so a new top-level folder needs `sudo mkdir` + `chown`.
- The two sets are on different sites (UMass, Utah; ≈ 50 ms apart) with separate `10.10.1.0/24` LANs:
  run a cluster within one set. The m400s are **ARM**: never mix them with x86 nodes in one case's
  matched arms, and record `aarch64` (smoke test: `experiments/OOM-exp/cassandra/node-smoke/2026-11-16-ms0625/`).
- All nodes have 8 GiB of swap on: keep it at 0 for a measured process (`systemd-run --user --scope
  -p MemorySwapMax=0`). `cassandra-env.sh` sizes `MaxDirectMemorySize` from RAM even with a hand-set
  heap; record the resolved value.
- Before using a node, check what runs there (`ps -eo cmd | grep '[C]assandraDaemon'`) and work in a
  fresh directory named for the run.

## Nodes and access (2026-10-21; retired)

Experiment `jason92-320876`, Ubuntu 22.04, 40 cores, 251 GiB each; JDK 11.0.32.1, Ant 1.10.12,
`~/cassandra-run1` built with `build-test`; no Cassandra process left on any.

| Node | Host | Control | LAN | Suggested user (2026-10-23) |
|---|---|---|---|---|
| `pc07` | node0 | `198.22.255.17` | `10.10.1.1` | Jingsong |
| `pc12` | node1 | `198.22.255.22` | none (ring uses control addresses) | Jingsong |
| `pc06` | node2 | `198.22.255.16` | `10.10.1.3` | Yang |
| `pc13` | node3 | `198.22.255.23` | `10.10.1.4` | Yang |

- `ssh pcNN` works once `setup-node.sh --peers "..."` has been re-run on the node (the `~/.ssh/config`
  stanzas use the shared `id_ed25519` deploy key, which the peers accept). Peers' `ulimit -n` is 1024:
  raise it in the shell that starts a node.
- Untracked test files and `~/stage4-*` folders from closed cases remain on each node (listed in
  each results file). Two cases on one node need separate working trees, data directories, JMX and
  Byteman ports, and loopback addresses (recorded as an environment deviation).
- Full table and setup history: `cassandra/stage4-runtime-verification/environment.md` §7. CloudLab nodes are
  rebuilt from scratch, so this repo is the only record a new node inherits.
