# If-Check Exp — Handoff for Jingsong (set A)

> **当前状态 / Current status (2026-12-09):** 本文件是操作说明，其中的状态记录可能已过时。当前进度看 [`paper/TODO-ATC27.md`](paper/TODO-ATC27.md)，结果数字看 [`paper/results.py`](paper/results.py)，各步产出看 [`experiments/FLOWCHART.md`](experiments/FLOWCHART.md) §5。
> This file is a how-to; status notes in it may be stale. Current progress: `paper/TODO-ATC27.md`; numbers: `paper/results.py`; per-step output: `experiments/FLOWCHART.md` §5.

> **Paths.** This file is Cassandra `capacity-enforcement-exp` work. Paths starting `cassandra/stage…` are
> relative to `experiments/capacity-enforcement-exp/`. Bare `cases/`, `_INDEX.md` and `writeup-set-*.csv` are in
> `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/`; bare `harness/`, `results/`,
> `timing/` and `environment.md` are in `experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/`.
> Playbooks, templates and stage READMEs are method docs under `experiments/capacity-enforcement-exp/<stage>/`.

## Hadoop (added 2026-11-06)

**Hadoop `capacity-enforcement-exp` stage 3 is split by band.** Stage 2 is done
([`experiments/capacity-enforcement-exp/hadoop/stage2-ai-preprocessing/README.md`](experiments/capacity-enforcement-exp/hadoop/stage2-ai-preprocessing/README.md)):
9,684 units, each with one band in `hadoop/stage2-ai-preprocessing/bands.csv`.

| Person | Bands | Units | Rows | Helpers |
|---|---|---|---|---|
| **Jingsong** | A, B, C | **749** (A 90 incl. 18 anchors, B 170, C 489) | 712 | 37 |
| **Yang** | D | **8,935** | 8,557 | 378 |

Select by the `band` column of `bands.csv`; every unit is in exactly one person's share. The
Cassandra material below this section is unchanged and still applies to the Cassandra work.

- **Progress (2026-11-25, chunk 1 filed):** orders 1–45 written up; orders 1–31 closed at stage 4 (31 cases) and stage 5
  done for all 31; orders 32–45 (14) are running stage 4 in the 2026-11-25 node session (see the Hadoop log below). Next stage-3 unit: order 46. Stage-4 environment: `pc91`, `pc82`, `pc72`, `pc75`, `pc99`
  ([`environment.md`](experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/environment-jingsong.md);
  the 2026-11-06 nodes `pc41`, `pc39`, `pc29` are gone).
  Folders (shared with Yang since the merge of 2026-12-07; your queue is `stage3-ai-deep-read/queue-abc.csv`,
  do not write to Yang's band-D queue `queue-d.csv`):
  stage 3 → `experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/`, stage 4 →
  `experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/`. Each has a README listing the
  expected contents (`cases/`, `_INDEX.md`, `writeup.csv`, `predicted-*.md`; `results/`, `harness/`, `case-notes.md`).
- **Procedure, queue and status:** [`experiments/capacity-enforcement-exp/hadoop/PROCEDURE.md`](experiments/capacity-enforcement-exp/hadoop/PROCEDURE.md)
  (what "this is Jingsong, start the next batch of N" and "summarize the result status" do),
  your `queue.csv`, and `experiments/capacity-enforcement-exp/hadoop/status.py jingsong`.
- **Method:** shared playbooks and templates in `experiments/capacity-enforcement-exp/stage3-ai-deep-read/`
  (`playbook-autonomous.md`, `playbook-guided.md`, `playbook-non-config-autonomous.md`,
  `_TEMPLATE-*.md`). Citations are pinned to `rel/release-3.4.2` (`systems/hadoop/source/`).
- **Read order inside your share:** A first, then B, C (and for Yang, D in whatever order the
  triage below picks).
- **Jingsong:** A is the 90 highest-yield units (the 18 anchors are already source-read, see
  `hadoop/stage2-ai-preprocessing/anchors.md`; `FSDirectory.java:1272#1` is the disputed one). B rows are
  mostly flush-when-full buffers, uncapped buffer growth, YARN container memory, and app/entity
  counts with unclear per-object size.

### Next session — start here (written 2026-12-08 ≈ 17:30 EST; the 2026-12-08 session finished its work)

**State.** Nothing is running. No node holds a lock or a Java process (`pc72`, `pc75`, `pc82`, `pc85`, `pc89`, `pc91`,
`pc99`; checked 2026-12-08 17:31 EST). Run at most 3 agents at once (5-hour usage limit). Commit through a temporary git
worktree, path-limited; the shared tree holds another session's uncommitted row-order change in
`experiments/OOM-exp/hadoop/cases/_INDEX.md` (the U12 row moved after B13): keep it, do not commit it for them.
Numbers: `experiments/FLOWCHART.md` §5 and `paper/results.py --check` are current.

**Done on 2026-12-08** (commits on `main`):
- `5b41039ee` owner rulings: U19, U20 (Cassandra) and U32, U33 (Hadoop) renamed **B30, B31, B32, B33** (bypass);
  CASSANDRA-3017, HDFS-10312, HDFS-3346 rated partial (B30, B32 `known-fixed (incomplete)`, U34 `known-open`); B31 on
  the Cassandra retry list as `deferred` (larger heaps, only if more instances are needed).
- `843bfb09b` owner rule **malicious / careless client**: README scope rule, playbook, template; a `Client type` row in
  all 106 case files (Cassandra TPs 29 malicious / 27 careless; Hadoop 19 malicious); U18, B30, B31 explain how an
  attacker reaches storage_port 7000.
- `b66b063ef` HBase stage-5 triage applied after the 8 owner rulings: 256 open (30 holders), 203 skipped (52 holders).
- `814366b48` HBase stage 4 **orders 1–41** filed (TP 32, weak TP 3, TN 2, weak TN 1, undetermined 3; retry list 7
  open); `pc72` set up as a third HBase stage-4 node.
- `56edc4859` Hadoop 3-b confirm runs U34 N-net, B32-net, B32-sec: both labels confirmed.

**Decisions waiting on the owner (go / no-go):**
1. **HBase stage 4, orders 42–112** (71 left) on `pc75`, `pc99`, `pc72` — about 16–24 h at 3 nodes. Procedure
   `experiments/capacity-enforcement-exp/hbase/PROCEDURE.md`; kit and worker outputs `~/writeup-hbase/s4/`; run data
   `/mydata/jingsong-s4-hbase/`; filing `stage4-runtime-verification/jingsong/file-stage4.py`; progress notes
   `stage4-runtime-verification/jingsong/progress-2026-12-08.md`.
2. **HBase phase 2 (OOM-exp) wave 1**: top 10 unchanged by the rulings — OC-288, 232, 219, 196, 181, 314, 411, 243, 309,
   176 (`hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md` §3). Needs an `OOM-exp/hbase/` folder and index first.
3. **Cassandra 3-b confirm runs for U18, B30, B31** (forged internode peer: attacker on another host, a tenant under auth,
   optional 2-node arm); `pc82`, `pc89` are idle with Cassandra builds at `/mydata/s4/cassandra-base`.
4. **Hadoop remaining recommended confirm runs** (10, listed in `OOM-exp/hadoop/stage3b-client-trigger/README.md`
   "Confirm runs": C1 Kerberos arm, C5 T-noNN, U4 WebHDFS as `dr.who`, B8/B10 victim jobs, U11 A-REST-full, U12
   T-self-def, B13 T1-2G with a victim, U31 ST-net, B33 T-self-def and A-REST-ENV); `pc85`, `pc91` are idle with Hadoop
   builds at `/mydata/jingsong-s4/hadoop-base`.

**Owner calls still open (rulings, not runs):**
- HBase triage: the FIFO-scheduler call (§4.1 call 7); reopen the OC-418 and OC-422 replication-quota groups with OC-419?;
  confirm OC-369/382/384/388 merged into OC-243 (open; the triage had proposed skipping them); add the ZK-storage
  `AddPeerProcedure` lead (§4.6) as a candidate row?
- HBase stage 4 (orders 1–41): about 20 calls and the upstream/doc candidates in `progress-2026-12-08.md` and
  `case-notes.md` (which quantity counts for 1/2; amendments made after a reading on 7, 15, 18, 41; artefact readings 3,
  14, 16, 26, 30; 33 band defect?; 39 soft-cap overshoot; 40 prefetch writes vs peak).
- OOM-exp 3-a: U18 — CASSANDRA-14433 exact rather than partial?; B31 — opt-in internode authenticators mean by design?
- OOM-exp 3-b: U34 — is a NameNode restart a condition (`given`) or routine (`alone`)?; B32 — accept the weaker LAN
  readings (block pool kept at 2 GiB over the LAN; the unknown-field variant wedged the DataNode at 30 GiB instead of an
  OOM) as worded in `B32.md`.
- Client type: the 22 older Cassandra case files got a minimal 3-line table holding only the `Client type` row — keep
  that form?; borderline labels: C4, R18, R10 (operator `nodetool import`, careless), B18, R16, R21, C9, U12 (careless,
  could be aimed), U11, R17, R22 (malicious, a queue-style app could also hit them).
- Older calls listed in FLOWCHART §5.2 and in the 2026-12-06 section below.
- From the 2026-12-07 session (S1, B30, U31; log entry below):
  - **B30 boundary wording:** report (12, 16] GiB (its own holder: no call answered before the OOM at 12 GiB;
    recommended) or (16, 30.0] GiB (the pre-registered formula; the 16 GiB runs also held U31's retained trees). The
    verdict does not depend on it. B30's 16 GiB run 1 exit (`RedundancyMonitor` → `terminate(1)`) is recorded only.
  - **`nofile` records of S1, U6 and S1's A4:** their NameNodes ran with `nofile` 1,048,576, not the 65,536 the records
    say (the shell `ulimit` never reached the `sudo systemd-run --scope` NameNode; U31 amendment A2, which sets it with
    `prlimit` inside the scope). Results do not depend on it; correct the records or leave them?
  - **Run data left on nodes** (no block data, cannot restart a run): `pc89:/mydata/jingsong-oom/B30/` 273 MB;
    `pc85:/mydata/jingsong-oom/U31/` 115 MB, `S1/` 326 MB, `S1-holder/` 140 MB. Keep or delete?
  - **Relayed answers:** the answers of 2026-12-07 ≈ 23:00 EST relayed by session misconfiguration-ab (OC-268 counts
    only with stable reproduction; OC-740 on a dedicated cluster; OC-93/OC-512 merged into OC-86; U12's holder as OC-270;
    "the at-most-3-agents limit is lifted") were applied in `17dc55615`. The State paragraph above still says at most 3
    agents at once: confirm which holds.
- About 424 older repo files still contain an assistant model name (new files are scrubbed); clean them up or leave them?

### Earlier next-session notes (written 2026-12-06; superseded where the section above differs)

**State.** Nothing is running and no lock is held on any Hadoop node (`pc72`, `pc75`, `pc82`, `pc91`, `pc99`; checked
2026-12-06). The previous version of this section (the stopped 2026-12-03 session and its restarts) is in git history.
**Run at most 3 agents at once** — the 5-hour usage limit stopped this session once too (2026-12-05 ≈ 18:30 EST, with 3
agents; resumed by messaging the stopped agents after the reset; their saved state was enough).

**Done in this session:** OOM-exp Hadoop C1 and U2 stage 2 (both true positive) and their stage 3-a/3-b analysis (new
folders `OOM-exp/hadoop/stage3-jira-check/`, `stage3b-client-trigger/`); the Hadoop batch of 2026-12-03 (orders 46–65)
completed, stage 3–5, all filed (summary at the top of the log below).

**Queue (not started):**
- Hadoop stage 3 from **order 66** (band A has 135 units left before B), then stage 4 and 5 per case. The 2026-12-03 batch
  list `~/writeup-hadoop/batch-2026-12-03.tsv` ends at 65; make a new list from `queue.csv`.
- OOM-exp Hadoop wave 1: **stage 2 for the 8 frozen designs** (2026-12-06; `OOM-exp/hadoop/cases/_INDEX.md`, verdict
  `stage 1`): U3 (OC-24, RM halt on a claimed token length, ≈ 3 h), U4 (OC-124, setAcl names interned, ≤ 10 h), C5 (OC-33,
  DataNode packet buffer per trickling write, ≈ 6 h, ≥ 200 GiB free), U6 (OC-28, non-reading client's response queue,
  ≈ 5 h), C7 (OC-151, user xattrs per file, 6–9 h), B8 (OC-183, variant map-ID keys in the NM index cache, ≈ 8 h), B9
  (OC-141, concat-built file's located blocks, 6–7 h), B10 (OC-184, index loaded before the cap check + int counter
  wrap, ≤ 10 h; needs a 40-core node). One case per node, ≤ 3 agents; then 3-a/3-b for each true positive. Owner rulings
  of 2026-12-06 settle the design calls (`OOM-exp/hadoop/node-requirements.md`): a caught OOM counts (also U2); a refused
  single allocation counts; crafted tokens and planted index files are in scope; a heap boundary is named, not
  disqualifying; C7, B9, U6 as designed. Then stage 1 for wave-1 ranks 11–12 (OC-238, OC-198).
- Candidate list: both triages applied 2026-12-06 (owner) — **26 open rows, one per distinct holder**; the 2026-12-06
  triage (`runs/triage-2026-12-06.md`) ranks the 14 new holders of OC-188–262 (OC-238, OC-198 first). Owner 2026-12-06:
  the JobHistory server is in scope (OC-224, 202, 226, 225 stay open); OC-238/OC-198 are wave-1 ranks 11–12; the rest of
  the new holders are wave 2. New phase-2 rows added: OC-263 (oversized `OP_SET_ACL` that cannot be replayed) and OC-264
  (long claimed user names) from U4, OC-265 (long xattr names in `SerialNumberManager.XATTR`) from C7; B10's int-counter
  wrap stays in B10. **Noted, outside OOM-exp:** B8 found that the unvalidated shuffle `map=` value resolves `..`, so
  under `simple` auth a job's signed URL may read another application's map output on the same node (confidentiality;
  not checked).

**Tools (local node, outside the repo):** source copy `~/hadoop-3.4.2`; kit `~/writeup-hadoop/` (playbook, template,
`out/o<order>/`, OOM-exp work in `oom/OC-<n>/`); filing `~/filing/file_h45.py ORDER CLASS "STAGE4_CELL" "INDEX_LABEL"` (set
its `TODAY`); git history `~/jira-s3/hadoop-history.git`. Stage-4 agents: one case per node, node lock, Maven online (offline
`mvn -o` lacks surefire's JUnit Platform provider), trim the run folder at the end. Lesson of this batch: 5 of 20 cases
missed a frozen size band only because the audit left out a copy or write visible in source (a never-shrunk table, a
retained heartbeat, a third state-store write) — tell stage-4 agents to count every retained copy before freezing.

**Owner calls waiting** (all also in FLOWCHART §5.2):
1. ~~U2: is a caught handler OOM a strong enough endpoint?~~ Yes (owner, 2026-12-06; applies to every Hadoop case).
2. C1 3-a label `known-fixed (incomplete)` vs `known-open (partial: HADOOP-9441)`; HADOOP-9441 exact or partial; approve a
   Kerberos confirm arm (SASL auth byte with no ticket, code reading only); does stage 2 count as 3-b confirmed?
3. C1's 8 GiB mode (Reader dead, NameNode up with RPC dead) as its own clue pattern?
4. Upgrades to true positive (recommended yes for each): H 57 (accept A6), H 58 (keep TP despite the heap-ratio band), H 59
   (never-shrunk table), H 60 (96 B band edge), H 62 (retained heartbeat copy), H 65 (three writes per app).
5. Upstream/doc candidates to file: H 55 self-eviction NPE; H 59 `cleanupInterval` read as ms; H 60 Router needed for
   AMRMProxy, SC_NEW race; H 61 misleading NM health message; H 64 effective total cap = min(total, dirs × dir limit);
   H 65 default limit above ZK's `jute.maxbuffer`.
6. Delete the OOM-exp evidence: `pc99:/mydata/jingsong-oom/C1/` (4.1 GB) and `pc91:/mydata/jingsong-oom/U2/` (7.8 GB).
7. The older calls: H 10, 14, 37, 43, 45, 47, 48, 50–54; C 115, 116, 145, 158, 169, 172, 173, 202, 208; OOM-exp B19, B21,
   U13, U15, B15, R23 and the 3-a flags.

### Hadoop log (newest first)

- **2026-12-07 → 08 (one session: S1 stage 2, its follow-ups B30 and U31, scope rules, re-triage)** — all filed, nodes
  clean and unlocked. **S1** (`OC-266` + OC-141's holder, first Hadoop combo) stage 2 **true positive** (`be1affd3e`;
  27 runs on `pc85`: NameNode OOM 3/3 at the default 30.0 GiB; each layer removed 0/9; I1/I2 fix it); owner answers to its
  §4 recorded (`dd5c3c9ec`): CC near miss accepted, OC-266 gets its own case, repeated paths compliant. **Post-verdict
  diagnostic A4** (`8dd6f25d4`) found the retained-tree holder: the IPC Responder keeps `RpcCall.rv` on the write-selector
  key's attachment → new row `OC-267`. **B30** (`OC-266` standalone, legal files) **true positive** (`e1f36b5cd`; 8 GiB 3/3,
  no OOM at the default heap; boundary call above). **U31** (`OC-267`) **true positive** (`29847f973`; default heap 3/3 at
  ≈ 3,210 kept-open connections; a regression of HADOOP-8986 through HDFS-13665). Owner scope rules added: malicious users
  in scope (`dd5c3c9ec`), harm to others only and reachable interfaces (`a7455d6eb`); re-triage of corrupt-input skips
  applied (`205eb8929`, `a7455d6eb`: H OC-22 open, OC-213 self-limited; C OC-417 open); reachable-interface analysis
  (`c339a8c40`) → rows H `OC-268`–`OC-270`, C `OC-738`–`OC-740`, C OC-86 re-opened (`17dc55615`); those rows' designs and
  verdicts were done by session misconfiguration-ab (Hadoop U34, B32, B33; Cassandra U18, B30, B31, after the 2026-12-08
  renames; Cassandra's B30 is not Hadoop's B30). Commits from the
  shared tree go through a temporary index (`GIT_INDEX_FILE`), then `git reset -- <paths>` so the shared index matches HEAD.
- **2026-12-06: batch of 2026-12-03 complete (orders 46–65)** — all 20 written up, stage 4 and 5 done and filed (from
  `queue.csv`): true positive 10 (46, 48, 49, 55, 56, 57, 58, 61, 63, 64); undetermined 5 (51, 52, 54, 59, 60); weak true positive 4 (47, 53, 62, 65); weak true negative 1 (50). Stage-5 candidates `OC-188`–`OC-262`. Per-order details and owner calls in the entries below (2026-12-05 and 2026-12-03).
- **2026-12-05 (restart of the stopped 2026-12-03 runs; ≤ 3 agents)** — **OOM-exp hadoop:C1** (`OC-25`) stage 2
  finished: **true positive**, `verified-OOM · deployment`. The 2026-12-03 batch had in fact completed all 28 runs on
  `pc99`; the fresh agent reconstructed state, analysed and wrote §3–§4 (no runs, no amendments). Each stalled
  11-byte connection pins one 128 MiB buffer (n × 134,217,744 B); NameNode IPC Reader OOM at `Server.java:2544`, exit at
  k = 15/15/15 (2 GiB), 30 (4 GiB), ≈ 117 (16 GiB), ≈ 206–209 3/3 at the shipped default heap 30.0 GiB (predicted
  215–251; row O7); 8 GiB: Reader dies, process up with RPC dead (O3); controls CA, CB and intervention I1
  (`ipc.server.max.connections` = 9) 0/3; RM same 3/3. Write-back: OC-25 → true positive (C1); OC-27 stays skipped
  (duplicate); OC-126 stays open (its call-queue half was not tested). **Left:** stage 3-a/3-b for C1. **Owner calls:**
  note the 8 GiB "Reader dead, process up" mode as its own failure shape (clue pattern?); delete the 4.1 GB evidence on
  `pc99:/mydata/jingsong-oom/C1/` when you decide. Agent notes: `logs/stage2-session2-notes.md` in the case folder.
  **OOM-exp hadoop:U2** (`OC-145`) stage 2 finished: **true positive**, `verified-OOM · deployment` (owner call
  open). The 2026-12-03 batch had also completed all 22 runs on `pc91`; analysis and write-up only, amendment A2 (no design
  change; 4 heap dumps kept; optional I2 not run). Denied 16 MiB `concat`s pin R = 394,786,904 B per IPC handler builder;
  handler OOM at call 3 (2/4/8/16 GiB, 3/3 at 2 GiB) and 10–14 at the default 30.0 GiB (3/3); controls CA, CB and
  intervention I1 (`dfs.namenode.audit.log.debug.cmdlist=concat`) 0/3. `ipc.Server` catches the OOM in all 13 OOM runs:
  no exit, handlers live, heap pinned for life, small RPCs succeed (p99 ≤ 6 s), STW ≤ 77 %/60 s. **Owner call:** accept a
  caught handler OOM as `verified-OOM` (filed so; recommended) or count it `verified-gap` → retry with a design aiming at an
  OOM outside the handler. Write-back: OC-145 → true positive (U2); OC-147 stays skipped (duplicate). Supporting arm
  A-greedy missed its ≥ 85 % pin prediction (74 %). 7.8 GB left on `pc91:/mydata/jingsong-oom/U2/` (6.6 GB dumps).
  **Left:** 3-a/3-b for U2.
  **Order 55** stage 4 likewise had run fully on 2026-12-03; evaluated 2026-12-05: unit and cluster Confirmed — caps →
  **true positive**; filed 2026-12-05. Stage 5: 0 + 1 → `OC-230` (the cap's self-eviction NPE at `HistoryFileManager.java:127`
  leaves jobs `MOVE_FAILED` in the job-list cache; reachable only with a cap ≤ 0 or a lowered cap and an RM restart; same
  holder as `OC-224`'s move-pending entries — merge on triage). **Owner call:** file the self-eviction NPE upstream / as a doc
  candidate (a job whose serial is below every serial of a full index fails its move on every scan and loses its `.summary`).
  **Order 57** `mapreduce.task.userlog.limit.kb` (`pc75`): the 2026-12-03 driver had finished the cluster tier (valid, frozen
  harness); the unit tier had failed before any test (offline Maven) → A5 (Maven online) and A6 (frozen row U1 contradicted
  B2f's own prediction for the 1 MiB row) with unit restarts. Unit Confirmed — caps (U3, all seven rows exact); cluster
  Confirmed — caps, approximate: counts events (syslog 11 KB / 103 KB / 1.03 MB at 10/100/1000 KB vs 20 MB uncapped; 1000-B
  lines give 10× L; events held in the task heap until JVM exit) → **true positive**. **Your call:** accept A6 (made after
  attempt-2 readings existed, though visible in the frozen text alone; unamended → unit Refuted → undetermined). Stage 5:
  3 + 2 → `OC-231`–`OC-235` (task, shuffle and MR AM `ContainerLogAppender` buffers count events, not bytes, and live in the
  heap until exit; off at the default 0).
  **Order 58** `yarn.app.attempt.diagnostics.limit.kc` (`pc82`; restarted from the audit, A1–A9 before any reading): unit
  and cluster Confirmed — caps only on some paths (bypass) → **true positive**. The stored attempt record follows L to the
  byte (8 MB message: 1,099 B at L = 1, 65,613 B at 64, 1,048,655 B at 1024; 8,388,611 B at 16384), but RM heap follows the
  message (≈ 4.2 MB per 1 M-character attempt at any L: unshrunk `BoundedAppender` builder + never-cleared
  `eventCausingFinalSaving`). **Your call:** cluster K4's heap-ratio band missed (B/A = 1.99 vs frozen 1.3–1.7, a fourth
  copy per app, inferred, no dump); strictly → weak true positive. Stage 5: 2 + 2 → `OC-236`–`OC-239` (retained full
  unregister/kill messages for up to 1000 completed apps, bounded only by the 128 MB RPC cap; every app-list RPC/REST call
  copies all apps' diagnostics).
  **Order 59** `yarn.ewma.maxUniqueMessages` (`pc91`; EWMA appender is off by default; A1–A8 before the freeze, A9 a
  runbook-defect restart): cluster Confirmed — caps (K5: exactly 250 / 5000 kept of 200,000, oldest evicted; uncapped
  200,002 = 131 MB); unit Not confirmed (U7: D(2000)/D(250) = 4.64 < frozen 5; flood peaks 6–12k ≫ 2N allowed by U5) →
  **undetermined**. **Your call:** count the `warnings` HashMap table (sized to the overshoot peak, never shrunk) as part
  of bypass (a) → ratio 7.70, unit U5 → true positive. Upstream/doc: `cleanupInterval=300` read as 300 ms; each new message
  above 2N cancels and recreates a `Timer`; per-message timestamp maps never trimmed; the warnings page for 200,002
  messages was 157 MB. Stage 5: 2 + 2 → `OC-240`–`OC-243` (per-message timestamp maps grow for the daemon's life; cleanup
  starved by a flood, Timer thread per message).
  **Order 61** `yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb` (helper `DirectoryCollection:577`, `pc72`,
  2 GiB ext2 loop volume, check every 5 s; A1–A8 before the freeze, A5 raised the fill to 2,200 MiB): unit Confirmed — caps
  (12/12 readings, strict `<`, hysteresis as traced); cluster Confirmed — caps (min free 0 / 485 / 941 MiB at N = 0 / 512 /
  1024, overshoot ≤ 83 MiB vs 200 allowed; node UNHEALTHY, RM kills all its containers incl. the AM, node back ≈ 5 s later)
  → **true positive**. Not run: the multi-dir bypass (A3). Doc candidate: the NM health report blames the utilization
  percentage even with that check off. Stage 5: 0 + 1 → `OC-244` (default NM dirs under `/tmp`; on a tmpfs host the
  data is RAM outside every JVM limit).
  **Order 63** `yarn.nodemanager.container-log-monitor.dir-size-limit-bytes` (`pc72`; monitor off by default; A1–A9
  before the freeze): unit Confirmed — caps (1/4/16 MiB × 3: −109 kill, dir ≤ L + 128 KiB; exactly L not killed, L + 1
  killed); cluster Confirmed — caps (dir L + 1.4–1.7 MB at 50 MB / 100 MB / default 1 GB at a 2 s interval; monitor off →
  314.6 MB) → **true positive**, no owner call. Notes: the kill frees no bytes; with log aggregation off an NM restart
  deletes earlier apps' container logs. Stage 5: 1 + 1 → `OC-245`–`OC-246` (the cap counts bytes, not files: millions of
  empty log files make `getDU`/`listFiles` and the NM REST container listing hold the whole listing in heap; an OOM in the
  monitor thread halts the NM).
  **Order 60** `yarn.federation.amrmproxy.allocation.history.max.entry` (`pc75`, filed 2026-12-06): cluster Confirmed —
  caps (K4: jhat queue sizes 100 / 1000 / 2002 at 100 / 1000 / 100000; AMRMProxy-off control 0); unit Not confirmed (U5: queue
  = min(N, max) exactly, but 96.308 B per entry vs frozen band 64–96 B; stage 3 counted a `Long` as 16 B, it is 24 B) →
  **undetermined**. **Your call:** accept the band edge as an artefact → true positive. Runbook fixes A9–A11: with
  federation on, the AMRMProxy only intercepts apps submitted through a Router (direct RM submission silently bypasses it);
  a Router started within 30 s of SC registration caches an empty active list for 300 s (doc/upstream candidates). Stage 5:
  2 + 1 → `OC-247`–`OC-249` (per-sub-cluster heartbeat request queue unbounded when a UAM registration fails; relayer
  `askTimeStamp`/`pendingCountForMetrics` never cleaned per request id — custom AMs only).
  **Order 62** `yarn.nodemanager.container-diagnostics-maximum-size` (`pc82`; A9 unit restart (surefire stdout disturbed
  the heap reading), A10 cluster restart (`-shell_script` breaks with > 1 container on a local FS); the cluster attempt had
  finished before the usage-limit stop and was evaluated 2026-12-06): unit Confirmed — caps (U4: L = min(M, 586·n) exactly;
  builder capacities as predicted by JDK 8 growth); cluster Not confirmed (K6: L ≤ M held, capacities in band, but NM heap
  47.42 MB vs [10.6, 36.9] at 1 M and 427.67 MB vs [150.6, 328.9] at 10 M) → **weak true positive**. Cause: the NM keeps its
  last `NodeHeartbeatRequest` with one M-char copy per running container (8 Strings in each dump; explains both misses to
  0.06 MB). **Your call:** count that copy → cluster K4, true positive. Stage 5: 2 + 2 → `OC-250`–`OC-253` (retry-forever
  restart-time list unbounded; the "Error files" list in the exit message unbounded and the builder never shrinks; stderr
  tail byte[] sized by an unchecked key; M unchecked against the NM heap and the RPC limit).
  **Order 64** `yarn.nodemanager.container-log-monitor.total-size-limit-bytes` (`pc72`; resumed after the usage-limit stop,
  A1–A8 before the freeze, no runbook defect): unit Confirmed — caps (one −109 total-limit kill per arm; controls held);
  cluster Confirmed — caps (two log dirs, 1 s interval, 4 MiB/s: final 50.3 / 100.7 / 203.4 MB at L = 50 / 100 / 200 MB,
  allowance 10 MiB; monitor off 314.6 MB) → **true positive**, no owner call. Doc/upstream (check JIRA): at the defaults
  (1 GB per dir, 10 GB total) the total limit fires only with ≥ 11 log dirs; effective cap = min(total, dirs × dir limit).
  Stage 5: 2 + 1 → `OC-254`–`OC-256` (empty log files bypass the byte caps; the monitor scan, NM REST/web log listings and
  log deletion each hold the whole listing in heap).
  **Order 65** `yarn.resourcemanager.zk-max-znode-size.bytes` (`pc82`; A9: znode size at creation read from the ZK
  transaction log, cluster restarted): unit Confirmed — caps only on some paths (bypass) (U3: S = L stored, L + 1 refused
  to the byte at 64 / 256 KiB; the update path writes > L unchecked); cluster Not confirmed (C4: boundary exact, refusals
  leave ZK unchanged, but the frozen bands counted 2 writes per app and the RM makes 3 — an unchecked full rewrite S + 224 B
  at AM launch) → **weak true positive**. **Your call:** read the bands with 3 writes → cluster C5, true positive.
  Upstream/doc: the default 1048576 sits ≈ 320 B above what ZK's default `jute.maxbuffer` accepts with request overhead
  (those states fail as a connection loss, not `StoreLimitException`). Stage 5: 3 + 3 → `OC-257`–`OC-262` (ZK data tree
  of unfinished apps at full size, only the scheduler's 10,000-app cap, checked after the write; ZK committed-proposal log
  ≈ 6 × S per app, inferred; RM keeps rejected apps' submission contexts — the guided agent rules this out (AM spec nulled
  at the final transition), check on triage; a ZK refusal near the default limit stalls the store ≈ 17 min per operation
  while NEW_SAVING apps pile up).
- **2026-12-03 (batch of orders 46–65, started; filed as each case finishes)** — the four stale locks of 2026-11-29
  (`pc91`, `pc82`, `pc75`, `pc99`) and the leftover `pc91` JVM were cleared at the owner's request, so all five Hadoop
  nodes are in use again. Stage 3 for 46–51 written (one fresh agent per unit, source copy `~/hadoop-3.4.2`, kit
  `~/writeup-hadoop/`, list `~/writeup-hadoop/batch-2026-12-03.tsv`; 61 is a helper unit: `DirectoryCollection.java:577`);
  stage 4 one case per node; filing with `~/filing/file_h45.py` (stage-3 original hashed from `run1/case-as-filed.md`).
  **Order 46** `mapreduce.task.spill.files.count.limit` (`pc91`): unit and cluster Confirmed — caps (exactly L+1 spill
  files left, no `file.out`) → **true positive**; stage 5: 1 + 2 → `OC-188`–`OC-190` (the `mergeParts` reload of every
  spill index past the 1 MiB index-cache limit; `io.sort.mb` never checked against the heap).
  **Order 47** `mapreduce.job.local-fs.single-disk-limit.bytes` (`pc72`): unit Confirmed — caps (per disk, exits just
  past L); cluster Not confirmed — every failing task retried 4× (fast-fail dropped for running attempts,
  `TaskAttemptImpl.java:2464`) and, at the default 5 s / 6 s intervals, short tasks finish before the kill (arm C4 peaked
  at 12.17 GB, 2.53× the unlimited control) → **weak true positive**. **Your call:** if C4 decides the cluster effect,
  `does not cap`. Stage 5: 0 + 1 → `OC-191` (the check's `FileUtil.getDU` walk loads whole directory listings; only
  when the limit is set).
  **Order 48** `mapreduce.job.cache.limit.max-single-resource-mb` (`pc82`): unit and cluster Confirmed — caps only on
  some paths (a file of exactly L accepted, L + 1 B refused with 0 B staged; directories and archives pass whatever their
  total or unpacked size; `-D …=0` turns it off) → **true positive**. **Your call:** the unit tier was restarted once
  after amendments A10 (a prediction mistake) and A11 (a harness defect); read strictly, attempt 1 fits no row
  (undetermined). Stage 5: 0 + 2 → `OC-192`–`OC-193` (`FSDownload` loads whole directory listings for a localized
  directory; NodeManager `LocalizedResource` entries never evicted for small files).
  **Order 49** `mapreduce.job.cache.limit.max-resources-mb` (`pc75`): unit Confirmed — caps (exact-L sets staged, L + 1 B
  refused with 0 B staged); cluster Confirmed — caps only on some paths (a 199 KiB archive unpacked to 200 MiB on the
  NodeManager) → **true positive**. Stage 5: 1 + 2 → `OC-194`–`OC-196` (NodeManager per-user localization tracker never
  evicts empty files — same holder as `OC-193`; the job's whole resource list in every launch context on the RM and NMs).
  **Order 50** `mapreduce.job.cache.limit.max-resources` (`pc72`): unit Confirmed — does not cap (staged bytes grow 128×
  with file size at K = 4, byte-identical to K = 0/8); cluster Not confirmed (localized bytes exceeded one frozen band by
  4.87 MB: the NodeManager writes a `.crc` file, 1/128 of the size, beside each localized file) → **weak true negative**.
  **Your call:** accept the missing `.crc` allowance as an audit error → cluster Confirmed, true negative. Stage 5: 2 + 2 →
  `OC-197`–`OC-200` (NM localization tracker again; RM `submissionContext` and per-container launch contexts holding the
  whole resource list).
  **Order 51** `mapreduce.job.counters.groups.max` (`pc91`): the cap held at both tiers (failing `findCounter` at index g;
  the AM rejects task reports with more than g groups and the job fails; the AM ignores a per-job `-D` and uses its site
  value), but unit Not confirmed (heap ratio R1 = 11.96 outside the frozen 7–11; arm-dependent heap offsets) and cluster
  Not confirmed (maps make g − 1 groups: `File Input Format Counters` counts against the limit) → **undetermined**.
  **Your call:** accept both misses → true positive. Stage 5: 2 + 2 → `OC-201`–`OC-204` (MR AM keeps every attempt's
  counters with no cap on attempts; JobHistory server caches 5 whole jobs by count).
  **Order 52** `mapreduce.aggregate.max.num.unique.values` (`pc82`): cluster Confirmed — caps (the reduce JVM holds exactly
  ≈ 983 + min(R − 2, c + 1) `TreeMap$Entry`, ≈ 104 B each; unset at a 256 MB reduce heap → 4 OOM attempts in
  `UniqValueCount.addNextValue:90`, c = 100,000 succeeds); unit Not confirmed (repetition check < 1 MB missed by 10–13 MB:
  all arms in one surefire JVM) → **undetermined**. **Your call:** accept the unit miss as a shared-JVM artefact → true
  positive. Over-cap values are dropped silently and c + 1 reads like a true count. Stage 5: 3 + 4 → `OC-205`–`OC-211`
  (the uncapped default; the map-side combiner over all spills; `ValueHistogram` never capped; the old-API reduce-side
  combiner runs before the cap is configured, `ReduceTask.java:377` vs `:411`).
  **Order 53** `mapreduce.job.split.metainfo.maxsize` (`pc72`): unit Confirmed — caps only on some paths (the AM reads
  ≈ 76 B per split; a 14-byte forged header claiming 50 M splits passes and allocates 200 MB); cluster Not confirmed (the
  agent's own amendment compared a lifetime peak with one baseline reading; both rejected jobs held 0 split objects; with
  the limit off a 512 MB AM OOMs at 419,827 tasks) → **weak true positive**. **Your call:** like for like → cluster
  Confirmed, true positive. The default 10 MB admits ≈ 1.48 M maps ≈ 2.9 GB of AM heap vs a 1 GB default. Stage 5: 3 + 5
  → `OC-212`–`OC-219` (default cap far above the default AM; unchecked header count; reduces uncapped; JHS whole-job
  cache; AM REST task list).
  **Order 54** `mapreduce.reduce.shuffle.merge.percent` (`pc75`; estimate `undetermined`): unit Confirmed — caps only on
  some paths (with a fast merger the held peak equals the trigger batch; with a slow one it is L + one output at every p);
  cluster Not confirmed (full-speed arms peaked at L + < 1 output at every p, live `byte[]` flat; the paced arms missed their
  band because the reducer fetched 11–13 waiting outputs in one burst; afterwards the paced peaks were exactly the trigger
  batches) → **undetermined**. Runbook fix A9: `running.map.limit` plus default unconditional reducer preemption kills the
  reducer every 300 s. **Your calls:** (1) take the steady-state paced peaks as the paced reading; (2) which class an
  `undetermined` estimate takes once settled (ruled 2026-12-07: counted as negative → **weak false negative**; false
  negative if (1) is accepted). Stage 5: 1 + 3 → `OC-220`–`OC-223` (shuffle buffers up to 0.875 of the
  reduce heap at defaults; leftover in-memory outputs kept through `reduce()`; opt-in mem-to-mem merger).
  **Order 56** `mapreduce.jobhistory.joblist.cache.size` (`pc82`): unit and cluster Confirmed — caps only on some paths
  (cache size = the cap exactly, oldest evicted; entries whose move to `done` is pending or failed stay past the cap —
  5,000 kept at cap 2,000) → **true positive**. Each entry is ≈ 4.8 KB (stage 3 estimated 1–4 KB): ≈ 95 MB at the default
  20,000, ≈ 950 MB at 200,000. Stage 5: 3 + 3 → `OC-224`–`OC-229` (move-pending entries unbounded; every jobs request
  copies the whole cache; failed moves re-queued on every scan). Order 55 (datestring cache) is still in stage 4.
- **2026-11-25 (stage 4/5 of the 48 waiting cases, chunk 1: orders 6, 14, 22, 26–31; filed 2026-11-25)** — `pc99`'s stale
  lock is gone; the 48 cases waiting for stage 4 (Hadoop 6, 14, 22, 26–45; Cassandra 57, 64, 70, 116, 125 and batch 2's 20)
  were started in one node session (one fresh agent per case, one case per node, node lock `/mydata/s4/NODE-LOCK`), each
  followed by stage 5 (one autonomous and one guided agent). **The owner stopped the session at ~13:50 EST until ~16:00
  EST.** This chunk files the 9 Hadoop and 2 Cassandra cases whose stage 4 and both stage-5 agents had finished; **orders
  32–45 and Cassandra 57, 64, 70, 137–239 (batch 2's 20) are continuing in the same session.** Filed as for orders 6–25:
  results in `jingsong/results/<stem>.md` (raw excerpts in `results/<stem>/run1/`), harness in `jingsong/harness/<stem>/`,
  each case file replaced by its amended copy (dated amendments plus section D) with a new `_INDEX.md` §4 sha256 row,
  `_INDEX.md` §1 and `queue.csv` `stage4` set to the outcome class. Sources stay in `~/writeup-hadoop/out/o<order>/`.

  | Order | Case (stem) | Node | Unit | Cluster | Outcome class |
  |---|---|---|---|---|---|
  | 6 | `MAX_KEY_SIZE-write-limit-2` | `pc91` | Confirmed — does not cap | Confirmed — does not cap (disk only, A10) | true negative |
  | 14 | `DUMP_WRITE_WATER_MARK-waitForDump-DUMP_WRITE_WATER_MARK` | `pc82` | Confirmed — caps | Confirmed — caps (under the B3f noise allowance) | true positive (**your call**, below) |
  | 22 | `dfs.datanode.max.locked.memory-rescanCachedBlockMap-remaining` | `pc72` | Confirmed — caps | Confirmed — caps | true positive |
  | 26 | `dfs.datanode.du.reserved-copyBlocks-getAvailable` | `pc91` | Confirmed — caps | Confirmed — caps | true positive (one-block overshoot, bounded) |
  | 27 | `dfs.datanode.du.reserved-doChooseVolume-mostAvailableAmongLowVolumes` | `pc82` | Confirmed — caps | Confirmed — caps (K1c concurrency sub-test Not confirmed) | true positive |
  | 28 | `dfs.datanode.du.reserved-append-getAvailable` | `pc72` | Confirmed — caps | Confirmed — caps | true positive |
  | 29 | `dfs.datanode.reserve-for-archive.default.percentage-getVolumeByMount-getAvailable` | `pc91` | Confirmed — caps (soft under concurrency) | Confirmed — caps | true positive |
  | 30 | `dfs.datanode.pmem.cache.dirs-reserve-maxBytes` | `pc82` | Confirmed — caps only on some paths (bypass) | Confirmed — caps only on some paths (bypass) | true positive (two pmem directories on one file system double the cap) |
  | 31 | `dfs.datanode.pmem.cache.dirs-chooseVolume-availableBytes` | `pc91` | Confirmed — caps | Confirmed — caps | true positive |

  **Your call:** order 14's cluster `[B` deltas sit 3.37 MB below the frozen point values (arm A −3,364,232 B, B
  −3,372,736 B); with the frozen B3f noise allowance (and B − A = 28.99 MiB) the tier is Confirmed and the case is filed
  **true positive**; read strictly it is Not confirmed and the class **weak true positive** (`case-notes.md`, results §5,
  §8). Order 27's K1c sub-test (concurrent writers) overshot the reserve on disk; it is outside the verdict rows.
  **Upstream / JIRA candidates** (check JIRA first; `case-notes.md`): `FsDatasetImpl.cleanupReplica` reads the meta length
  after deleting the meta file, so each disk-balancer or Mover move off a volume over-counts its `dfsUsed` by one meta file
  until a DU refresh (26); `DiskBalancer.java:1138` compares headroom with the whole `bytesToCopy`, not the block (26, cf.
  HDFS-13892); boundary bug at exactly `replicaSize` available — line 166 (`<`) keeps the low group, the round robin (`>`)
  rejects it, a spurious `DiskOutOfSpaceException` (27); `FsVolumeImpl.append` charges the whole new block length to
  `dfsUsed` until the next DU refresh (28); `Mover.run` re-registers `MoverMetrics` each iteration, so the second iteration
  throws `MetricsException … already exists` and the Mover exits 255, and `FsVolumeList.getVolumeByMount` leaks a volume
  reference on refusal (29); pmem directories on one file system each get `maxBytes = getUsableSpace()` (30, 31);
  `PmemMappableBlockLoader.load:97` ignores `transferTo`'s return value and the cancel path leaves an uncounted cache file
  (31); a DataNode restarted with cache capacity 0 sends no cache reports, so the NameNode keeps a stale cached list and
  re-sends `DNA_UNCACHE` (30); TFile stores about twice the key bytes for 64 KiB keys, and log aggregation under a space
  quota leaves a partial `.tmp` file (6). **Lessons** (`case-notes.md` 9–13): daemon logs are UTC, the node shell MST;
  MapReduce shuffle logs go to `syslog.shuffle`; ext4 `-m 0` still reserves clusters, use ext2 for loop volumes; harness
  logging wrappers must not write into input files; SSH to `localhost` fails, start daemons with `--daemon`.
  **Left on the nodes:** run folders `/mydata/jingsong-s4/<stem>-run1/` with logs and harness only (1.5–9.5 MB each) on
  `pc91` (6, 26, 29, 31), `pc82` (14, 27, 30), `pc72` (22, 28); nothing running, loop/tmpfs mounts removed; `pc72` now has
  the native-build packages (`environment.md`). **Stage 5 for the 9:** 25 candidates `hadoop:OC-99`–`OC-123` (autonomous 8,
  guided 17; open) in `phase1-oom-candidates.md`, full text in `runs/p1-hadoop-2026-11-24.md` (new section "Orders 6, 14,
  22, 26–31 … chunk 1"), 18 `coverage.csv` lines; none found by 26 and 29 (both agents) and 30's autonomous agent. 19 rows
  carry "(likely same holder as …)": the NFS gateway rows of orders 15–18, the DataNode packet buffer (OC-33), the
  NameNode `cachedBlocks` (OC-96), the DataNode mlock cache and checksum buffer (OC-97, OC-98), the TFile reader/writer
  rows (OC-22, OC-23), and two rows of this chunk (OC-121, OC-123). New holders: the reduce-side shuffle's in-memory map outputs and memory-to-memory merge buffer
  (OC-99, OC-101), the DataNode `ReplicaMap` plus the `DirectoryScanner`'s full copy every 6 h (OC-115), a pmem cache
  directory on tmpfs that turns the "pmem" cache into DRAM outside every budget (OC-118, OC-123), one native PMDK mapping
  per cached block (OC-120, OC-121), the DataNode cache maps and report list (OC-122). **Next:** stage 4/5 of orders 32–45
  (running), then stage 3 at order 46.

- **2026-11-25 (deferred stage 4/5 of Hadoop batch 1 of 2026-11-24, orders 6–25; filed 2026-11-25)** — The 18 orders
  that waited after the API-usage interrupt were re-run (one fresh agent per case, one node per case, node lock
  `/mydata/s4/NODE-LOCK`), then stage 5 for the finished ones. **Stage 4: 15 finished**, filed: results in
  `jingsong/results/<stem>.md`, harness in `jingsong/harness/<stem>/` (raw logs stay in `~/writeup-hadoop/out/o<order>/run1/`
  and in `/mydata/jingsong-s4/<stem>-run1/` on the node), each case file replaced by its amended copy (dated amendments
  plus section D) with a new `_INDEX.md` §4 sha256 row, `_INDEX.md` §1 and `queue.csv` `stage4` set to the outcome class
  (the duplicate order-7 row in §1 was removed):

  | Order | Case (stem) | Node | Unit | Cluster | Outcome class |
  |---|---|---|---|---|---|
  | 7 | `DEFAULT_MAX_LEN-readFields-maxLength` | `pc82` | Confirmed — caps | Confirmed — caps | true positive |
  | 8 | `ipc.server.max.response.size-setupResponse-maxRespSize` | `pc91` | Confirmed — does not cap | Confirmed — does not cap | true negative |
  | 9 | `PriorityQueue_maxSize-insert-maxSize` | `pc75` | Confirmed — does not cap | Confirmed — does not cap | true negative |
  | 10 | `dfs.data.transfer.max.packet.size-initWritePacketSize-…` | `pc72` | Confirmed — does not cap | Confirmed — does not cap | true negative (**your call**, below) |
  | 11 | `dfs.client.socketcache.capacity-putInternal-capacity` | `pc82` | Confirmed — does not cap | Confirmed — does not cap | true negative |
  | 12 | `dfs.client.mmap.cache.size-demoteOldEvictableMmaped-…` | `pc91` | Confirmed — caps | Confirmed — caps | true positive (keeps max(S−1, 0), one fewer than documented) |
  | 13 | `dfs.client.write.byte-array-manager.count-limit-recycle-maxAllocated` | `pc75` | Confirmed — caps | Not confirmed | weak true positive (frozen `[B` bands missed by 0.5–0.6 MiB; pool exactly L) |
  | 15 | `DUMP_WRITE_WATER_MARK-waitForDump-…-2` | `pc72` | Confirmed — caps | Confirmed — caps | true positive (dump-failure bypass seen) |
  | 16 | `DUMP_WRITE_WATER_MARK-run-DUMP_WRITE_WATER_MARK` | `pc91` | Confirmed — caps (bypass U7) | Confirmed — caps per file | true positive |
  | 17 | `DUMP_WRITE_WATER_MARK-run-…-2` | `pc82` | Confirmed — caps | Confirmed — caps | true positive |
  | 18 | `nfs.max.open.files-put-maxStreams` | `pc75` | Confirmed — caps | Confirmed — caps | true positive |
  | 20 | `dfs.journalnode.edit-cache-size.bytes-storeEdits-capacity` | `pc72` | Confirmed — caps (bypass) | Confirmed — caps (bypass) | true positive (int overflow at capacity = Integer.MAX_VALUE keeps every batch: 3.9 GB at -Xmx6g) |
  | 23 | `dfs.datanode.max.locked.memory-addNewPendingCached-pendingCapacity` | `pc82` | Confirmed — caps | Confirmed — caps | true positive |
  | 24 | `dfs.namenode.block-placement.min-blocks-for.write-chooseStorage4Block-requiredSize` | `pc91` | Confirmed — caps | Confirmed — caps | true positive |
  | 25 | `dfs.datanode.du.reserved-chooseStorage4Block-remaining` | `pc75` | Confirmed — caps | Confirmed — caps | true positive |

  **Blocked (3): orders 6, 14, 22** waited 60 min for `pc99`'s node lock, held by `jingsong-o70-stage4` since 2026-11-24
  21:54 MST (a Cassandra extension session that returned no result); nothing ran. The lock looks stale (no process, no
  `o70` folder on `pc99`, checked 2026-11-25 09:10 EST); confirm and remove it (`ssh pc99 'rm -rf /mydata/s4/NODE-LOCK'`).
  Their audits are done and harnesses written, outside the repo in `~/writeup-hadoop/out/o6/`, `o14/`, `o22/` (case files
  not amended in the repo; 14's audit found two fixes to make as dated amendments: a 40 s hold, shorter than
  `nfs.stream.timeout`, and freeing the blocked writer with counter 0 + `notifyAll`). CSV/index:
  `waiting (stage-4 attempt 2026-11-25 blocked: …)`. **Your calls:** order 10 is filed `does not cap` (first packet buffer
  at the configured size; packets 2..n are clamped); read as "caps only on some paths (bypass)" it becomes a **false
  negative** (results §8). Order 13's cluster tier could become Confirmed if the band misses are accepted.
  Environment: `pc91` and `pc82` now also have the native-build packages; order 13's 2026-11-24 run folder is still on
  `pc99` (`environment.md`). **Stage 5 for the 15** (one autonomous and one guided agent each): 75 candidates
  `hadoop:OC-24`–`OC-98` (autonomous 36, guided 39; open) in `phase1-oom-candidates.md` (Clue = the agent's holder),
  full text in `runs/p1-hadoop-2026-11-24.md` (new section "Orders 6–25 … deferred stage 5"), 30 `coverage.csv` lines;
  orders 24 and 25 (disk-only placement checks) found none. Notable: the NFS gateway charges a WRITE's `count`, not its
  opaque length, never enforces `nfs.wtmax`, and allocates the client-declared XDR length before any check (orders
  15–18); a dump failure turns the per-file cap off for good (15–18, seen in stage 4); the IPC server's per-connection
  `responseQueue` has no bound (order 8) and every connection allocates its claimed 128 MiB frame before auth (7);
  `Token.readFields` allocates an uncapped vint length in the RM's AM launcher, whose OOM halts the RM (7); the
  JournaledEditsCache default capacity saturates to Integer.MAX_VALUE on JN heaps above ~4 GiB, i.e. the measured
  overflow bypass at shipped defaults (20); idle short-circuit mmaps are capped by entries, ~32 GiB of mapped blocks at
  defaults (12); each DataNode write xceiver may hold a 16 MiB packet buffer, 4096 of them (10). **Next:** clear `pc99`,
  then stage 4 for 6, 14, 22 and 26–45, then stage 5 for them; stage 3 continues at order 46.

- **2026-11-24 (Hadoop batch 2 of 2026-11-24: stage 3 for orders 26–45, band A; stage 5 for orders 1–5)** —
  **Stage 3 (filed):** 20 autonomous case files in `jingsong/cases/`, `_INDEX.md` §1 and §4 (sha256 at filing),
  `queue.csv` `case_file`/`estimate`: 18 positive, 2 negative (39 `SNAPSHOT_QUOTA_DEFAULT` — caps a snapshot count, not
  the heap/disk snapshots hold; 45 `mapreduce.task.index.cache.limit.bytes` — `mergeParts` reloads every spill index
  into the heap without the limit). Stems already taken got `-2` with the title line fixed: order 33
  `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2` (32 has the plain stem, lines 323/327 of one method) and 43
  `mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2` (42; lines 601/611 of one method). Orders 26–28
  are three checks of `dfs.datanode.du.reserved`, 30/31 two of `dfs.datanode.pmem.cache.dirs` and 41–43 three of
  `mapreduce.reduce.markreset.buffer.percent`; each is its own case. **Stage 4:** not run; all 20 are
  `waiting (queued for nodes; today's node work holds them)` in the CSV and index. **Stage 5 for orders 1–5** (stage 4
  finished 2026-11-06): one autonomous and one guided agent per case, 18 candidates `hadoop:OC-6`–`OC-23` (autonomous 8,
  guided 10; status open) in `phase1-oom-candidates.md`, full text in `runs/p1-hadoop-2026-11-24.md`, ten `coverage.csv`
  lines (order 1 guided found none). Notable: the S3A prefetch pool caps one stream, never the JVM (72 MiB per open
  stream at defaults; orders 3 and 4, OC-9, OC-13, OC-16, OC-18), and on JDK 8 each prefetched block is copied again by
  its CRC32 outside the pool (stage 4 measured it; OC-10, OC-12); the PROVIDED-volume `RawPathHandle` is built by a
  constructor that skips `MAX_SIZE` and one replica per alias-map region is kept with no count cap (OC-7, OC-8); the
  opt-in RM generic history store holds one TFile writer (~384 KiB) per running application (OC-20, OC-21); OBS disk
  upload blocks leave one `deleteOnExit` path per block in the JDK hook set (OC-6). Agents of one holder are filed as
  written; phase 2 may mark duplicates. **Next:** stage 4 for the 38 waiting cases (orders 6–18, 20, 22–45) once the
  nodes are free (clean up the three partial run folders of batch 1 first), then stage 5 for them; stage 3 continues
  at order 46.

- **2026-11-24 (Hadoop batch 1 of 2026-11-24, orders 6–25, band A; interrupted ~02:30 EST by an API usage limit)** —
  Stage-4 nodes `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (experiment `jason92-326665`) set up with `setup-node.sh`, full
  builds 24–33 min (`environment.md`). **Stage 3 (filed):** 20 autonomous case files in `jingsong/cases/`, `_INDEX.md` §1
  and §4, `queue.csv` `case_file`/`estimate`: 15 positive, 5 negative (6, 8, 9, 10, 11). Stems already taken got `-2`
  with the title line fixed: order 6 `MAX_KEY_SIZE-write-limit-2` (order 5 has the plain stem), 15
  `DUMP_WRITE_WATER_MARK-waitForDump-…-2` (14), 17 `DUMP_WRITE_WATER_MARK-run-…-2` (16). Orders 14–17 are four checks
  of the same NFS-gateway constant and 22/23 two checks of `dfs.datanode.max.locked.memory`; each is its own case.
  **Stage 4:** run 1 finished for two cases, both **true positive** (unit and cluster Confirmed — caps):
  19 `dfs.qjournal.queued-edits.limit.mb` (`pc72`; real batches are ~1–2 KB, so the plateau lands within bytes of the
  limit; refused edits are dropped for the lagging JournalNode and resynced at the next NameNode start) and 21
  `CachePoolInfo_limit` (`pc75`, native `mlock`; every predicted number matched at both tiers). Results in
  `stage4-runtime-verification/jingsong/results/<stem>.md` (raw excerpts in `results/<stem>/run1/`), harness in
  `harness/<stem>/`; full logs on the nodes under `/mydata/jingsong-s4/<run folder>/`. **The other 18 wait**: CSV and
  index `stage4 = waiting (stage-4 run interrupted 2026-11-24 by an API usage limit; nodes reserved for OOM-exp from
  05:00)`. Runs had started for 9 (`pc91`), 11 (`pc82`) and 13 (`pc99`): their filed case files carry that run's dated
  amendments (9: A1–A8, 11: A1–A7, 13: A1–A9; no verdict; as-filed hashes in `_INDEX.md` §4), draft harness (and for 11 a
  draft `results.md`) sit in `~/writeup-hadoop/out/o<order>/`, and partial run folders are on the nodes:
  `pc91:/mydata/jingsong-s4/PriorityQueue_maxSize-insert-maxSize-run1` (1.7 GB),
  `pc82:/mydata/jingsong-s4/dfs.client.socketcache.capacity-putInternal-capacity-run1` (2.0 GB) and
  `pc99:/mydata/jingsong-s4/dfs.client.write.byte-array-manager.count-limit-recycle-maxAllocated-run1` (5.5 GB).
  **On `pc82` the case-11 NameNode and DataNode were still running at filing** (pids 630644, 630862, run folder above):
  stop them (`hdfs --daemon stop` with that run's `HADOOP_CONF_DIR`) before the node is used again. No run folder
  exists for the other 15 waiting cases. **Stage 5:** for 19 and 21, one autonomous and one guided agent each (re-run
  the morning of 2026-11-24): 5 candidates `hadoop:OC-1`–`OC-5` (status open) in
  `hadoop/stage5-oom-clue-find/phase1-oom-candidates.md` (the first Hadoop rows), full text in
  `stage5-oom-clue-find/runs/p1-hadoop-2026-11-24.md`, four `coverage.csv` lines (19 autonomous found none). Notable: the
  QJM queue limit charges only payload bytes while each queued batch pins ~800 B more (stage 4 saw 1.7–2.1× the counted
  bytes; OC-1); the cache pool limit counts bytes, never mappings, so tiny cached files can use up `vm.max_map_count`
  on the DataNode (OC-3, OC-4). **Next:** stage 4 for the 18 waiting cases once the nodes are free (not before the
  OOM-exp reservation ends; clean up the three partial run folders first), then stage 5 for them; stage 3 continues at
  order 26.

- **2026-11-06 (Hadoop batch 1, orders 1–5, band A)** — Stage-4 environment set up on `pc41`, `pc39`, `pc29`
  (`hadoop/stage4-runtime-verification/environment-jingsong.md`, `setup-node.sh`; full builds 25–31 min, JDK 8,
  `YARN_IGNORE_ENGINES=true`). Stage 3: 5 fresh autonomous agents (Hadoop playbook/template, target `file:line` only,
  source copy `~/hadoop-3.4.2/` on pc41) → 5 case files, estimates 3 positive / 2 negative. Stage 4: one fresh agent per
  case, run 1 only. Outcomes: **2 true positive** (`RawPathHandle_MAX_SIZE` — cluster tier as the case's no-daemon
  `hadoop jar` probe; `fs.s3a.prefetch.max.blocks.count`), **2 true negative** (`DF_getAvailable…maxCapacity` — line 528
  only feeds the error message; `MAX_KEY_SIZE-write-limit` — cluster n/a), **1 undetermined**
  (`fs.s3a.prefetch.block.count`: buffer count capped exactly, frozen heap bounds missed on both tiers). Calls to make and
  upstream candidates (S3A block-cache eviction race at max-blocks 1; JDK 8 per-block CRC copy) in
  `jingsong/case-notes.md`. S3 endpoints were moto / S3Proxy (MinIO downloads are gone). Run folders left on the nodes
  (listed there); nothing running. Next: order 6.

Created 2026-10-23. The shared background (what the experiment is, where things live, the
stage-4 lessons, node access) stays in [`HANDOFF.md`](HANDOFF.md); this file holds only
Jingsong's next job. Yang works on set B in parallel ([`HANDOFF-Yang.md`](HANDOFF-Yang.md)).

## The job

Use **fresh autonomous agents** to write up a case file for every target in **set A**, then
verify each case at **stage 4** (audit, run 1 at both tiers, results file, outcome class).

- **The list:** [`experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/writeup-set-A.csv`](experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/writeup-set-A.csv) —
  **159 targets covering 168 stage-2 units** (band A 46, B 64, C 58), every one a negative estimate.
  Mostly `cache/`, `config/`, `cql3/`, `db/`, `hints/` and the first part of `index/` (up to
  `index/sai/disk/v1/vector/`), plus a few `io/`, `utils/` and other lines tied to the same queue rows.
- **Where the list came from (2026-10-23):** the 402 band A/B/C units of
  `cassandra/stage2-ai-preprocessing/bands.csv`, minus the 65 that are already the target of a case file
  (a guided file's **Capacity check** or an autonomous file's **Entry pointer**), leaves **337**.
  They were split into two sets of near-equal size by source area, keeping every unit of one
  source file and every unit of one `predicted-negative.md` row in the same set, so siblings are
  written up by one person. Set B has 169 units / 161 targets.
- **A target** is one `file:line` (units on the same line, `#1`/`#2`, are merged) or one helper
  method (`helper <class>.<method>()`; give the agent the comparison line inside the helper,
  found with `grep -n` in `systems/cassandra/source/`).
- **CSV columns:** `order` (suggested order), `target`, `units`, `band`, `estimate`,
  `stage3_record` (where stage 3 recorded the line: a `predicted-negative.md` section, or a note),
  `stage2_reason`, and two columns to fill as you go: `case_file` (the stem) and `stage4`
  (the outcome class, or "running").
- **Special rows** (read the `stage3_record` note before writing them up):
  `SystemKeyspace.java:1919` (settled 2026-10-21 as a second check site of
  `prepared_statements_cache_size`, not a case) and `CommitLogSegmentManagerCDC.java:345`
  (an open stage-3 question fed back from stage 4). Decide per row whether a separate case is
  worth it; record the decision in the CSV either way.

## How to do one target

### 1. Write-up (stage 3, autonomous agent)

1. Make a copy of the source **outside the repository**, so the agent cannot read other cases:
   `rsync -a systems/cassandra/source/ ~/cassandra-5.0.9/`.
2. Open a **fresh** Claude Code session in that copy. Give it only
   [`playbook-autonomous.md`](experiments/capacity-enforcement-exp/stage3-ai-deep-read/playbook-autonomous.md),
   [`_TEMPLATE-autonomous.md`](experiments/capacity-enforcement-exp/stage3-ai-deep-read/_TEMPLATE-autonomous.md)
   and the target as `file:line`. Nothing else about the line (not the stage-3 ground, not the CSV).
3. File the result as `cases/<stem>--autonomous.md`. The stem follows the existing ones:
   `<constraint>-<method>-<operand>`; check `ls cases/` first and add `-2` if the stem is taken.
4. Add the `_INDEX.md` §1 row (Agent `autonomous`, the file's own estimate, Stage 4 empty) and its
   sha256 in `_INDEX.md` §4. Put the stem in the CSV's `case_file` column. Leave the line in
   `predicted-negative.md` until stage 4 has closed the case.

### 2. Verification (stage 4, a separate agent)

Protocol: [`experiments/capacity-enforcement-exp/stage4-runtime-verification/README.md`](experiments/capacity-enforcement-exp/stage4-runtime-verification/README.md)
("The run protocol"); environment: [`environment.md`](experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/environment.md).

1. **Step-0 audit** (A–D) against `systems/cassandra/source/`; fixes go in the case file as dated
   amendments (section D). Write the audit and the frozen hash of the predictions and conclusions
   tables (B2f–g, B3f–g) into a new results file from `_TEMPLATE.md` **before any reading**.
2. Harness under `harness/<stem>--autonomous/`; working trees from
   [`copy-source.sh`](experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/copy-source.sh), one per case.
3. Run 1, unit tier then cluster tier; independent self-check from the raw logs; fill the results
   file, including the **Outcome class**.
4. Close the case: `_INDEX.md` §1 Stage 4 and Outcome class cells, the new sha256 in §4 if the case
   file was amended, remove the line from `predicted-negative.md`, fill the CSV's `stage4` column.

### Rules that hold for every case

- **No conclusions row or prediction is changed after any reading.** A reading that matches no
  frozen row is "Not confirmed (no matching row)".
- A negative-estimate case needs a **positive control** (a knob or arm that does move usage), so a
  "does not cap" result cannot come from a workload that never reached the check.
- Nothing is left running on a node; each results file lists what stays on the node.
- Commit per closed batch; `git pull --rebase` before every push (Yang commits to the same `main`).

## Suggested batching

- **4–5 targets per batch, one stage-4 agent per node**, as in the four batches of 2026-10-21/22.
- Keep the targets of one `predicted-negative.md` row in one batch (they share a design).
- Order within the CSV is band A → B → C, then by source area. Low-value rows (§14 package surveys,
  §12 emptiness tests, §1 configuration validation) can wait until the rest is done.

## What the earlier write-up batches teach (19 lines tested, 2026-10-21/22)

- "Counts items, not bytes" and "a soft target, not a ceiling" were weak grounds when each item has
  a known size or the target is a configurable byte count: those lines mostly came back **caps**.
  Hard-coded water marks and pool-internal bookkeeping did not.
- The cluster tier is where negative cases go **undetermined** (12 of 58 cases): plan a cluster arm
  that isolates the line (hold `native_transport_max_threads`, throttle the load, add a Byteman
  `AT LINE` mutant) and a positive control that is known to move.
- `cassandra-stress` limits itself to 1,024 requests in flight (raise `connectionsPerHost`); any
  request held longer than 12 s needs `native_transport_timeout` raised; read live heap from the
  `GC.class_histogram` total, not `GC.heap_info` after `GC.run`.
- More in `HANDOFF.md` ("Lessons") and each closed results file's §8.

## Nodes

**Update 2026-11-17 (owner):** the nodes named below are gone. The available remote nodes are now
`pc91`, `pc84`, `pc72`, `pc99`, `pc75` (x86_64) and `ms0625`, `ms0640`, `ms0604`, `ms0611`, `ms0617`
(aarch64), listed with their state in `HANDOFF.md` "Nodes and access (updated 2026-11-17)". Which of
them each person uses is not yet agreed; record it here when it is.

Split with Yang until agreed otherwise: **Jingsong `pc07` and `pc12`**, Yang `pc06` and `pc13`
(experiment `jason92-320876`; access and state in `environment.md` §7 and `HANDOFF.md`).
Two cases on one node need separate copies, data directories, JMX ports and Byteman ports.

## Progress

| | Targets | Written up | Stage 4 closed |
|---|---|---|---|
| Set A | 159 | 154 | 129 |

*Counts recomputed 2026-11-23 from `writeup-set-A.csv` (were 126 / 78).*

**Batch log.** 2026-10-24, batch 1 (CSV rows 4, 5, 6, 8, 9; §6 `RangeTombstoneList` and §4
`CommitLogSegment`): `range_tombstone_list_growth_factor` ×3 true negative (do not cap), `commitlog_segment_size` ×2
true positive (cap per segment; the CSV said negative, the autonomous files estimated positive).
Write-ups were run as headless `claude -p` sessions in `~/cassandra-5.0.9` from `~/writeup-A/`.
Next: rows 1–3 (§14 cache bounds), 10–15 (`CommitLogSegmentManagerCDC.java:345`, `LeveledManifest`, `MajorLeveledCompactionWriter`), with row 7 a decision.

2026-10-24, batch 2 (CSV rows 11–15, §14 `LeveledManifest` and `MajorLeveledCompactionWriter`):
`lcs-maxBytesForLevel`, `sstable_size_in_mb-getCandidatesFor`, `sstable_size_in_mb-getnextlevel`,
`lcs-level-capacity-shouldSwitchWriter…` true negative (do not cap); `sstable_size_in_mb-shouldSwitchWriter…`
true positive (caps each file, soft by one partition). §14 lines have no own row in `predicted-negative.md`
(package survey row only), so nothing was removed there. The `lcs-level-capacity` cluster tier missed two
frozen numeric predictions (data volume 605 MiB, not 650 MB); the agent kept "Confirmed" because the
deciding rows held, a stricter reading is "Not confirmed (no matching row)".
Next: row 10 (`CommitLogSegmentManagerCDC.java:345`), rows 1–3 (§14 cache bounds), then CSV order 16 on.

2026-10-25, batch 3 (CSV rows 1, 2, 3, 10, 16: §14 `CaffeineCache`/`SerializingCache`, `CommitLogSegmentManagerCDC.java:345`,
`SplittingSizeTieredCompactionWriter.java:84`): `key_cache_size-create-size`, `row_cache_size-create-serialized_size`
and `cdc_total_space-processNewSegment-sizeInProgress` true positive (cap; row cache and CDC are soft);
`entry-size-limit-serialize-serializedSize` and `DEFAULT_SMALLEST_SSTABLE_BYTES-…` true negative (do not cap).
Four of five estimates differ from the CSV's "negative". Write-ups and stage 4 were run by Agent-tool subagents (the
headless `claude -p --dangerously-skip-permissions` launch was refused by the permission classifier), rows 1–3 on `pc07`,
rows 10 and 16 on `pc12`; leftovers in `~/s4-{kc,rc,es}` (pc07) and `~/s4-{cdc,ss}` (pc12). §14 lines have no own
`predicted-negative.md` row, so nothing was removed. `entry-size-limit` missed three unit and one cluster frozen numeric
bound (kept Confirmed; a strict reading of the cluster one is "Not confirmed (no matching row)"). Upstream bug candidate
(JIRA check first): `SerializingCache.clear()` does not free native memory (seen in two cases). The CDC row 10 question
("check site of `cdc_total_space`?") is answered: yes, the non-blocking branch deletes oldest `cdc_raw` links.
Next: CSV order 7 (decision), 17 on (`NativeCell`, `CompressedInputStream`, `Stack`, tries, hints).

2026-10-25, batch 4 (CSV rows 17–21, §3 `NativeCell` and §6 array-growth lines): all five **true negative**
(do not cap): `nativecell-int-max-size-NativeCell-size`, `chunk_length_in_kb-loadNextChunk-compressedChunk`,
`transform-stack-capacity-splice-newCount`, `BACKTRACK_INITIAL_SIZE-addBacktrack-backtrack`,
`partition-key-max-size-descend-data-length`. Rows 17, 19, 20 on `pc07`, 18 and 21 on `pc12`; leftovers in
`~/s4-{nc,st,bt}` and `~/s4-{ci,pk}`. First batch with **time measured** (raw log:
`cassandra/stage4-runtime-verification/timing/set-A-batch-4.log`; agents appended `date -u` lines per step).
Stage 3 write-up, 5 in parallel: 0.95–1.8 min each (17:47:56–17:49:44Z), filing by hand ~0.3 min.
Stage 4, 5 in parallel, minutes (wall = first audit line to last report line; `bt` redid the harness as `harness2`):

| Case | audit | harness | unit run | cluster run | self-check | report | wall |
|---|---|---|---|---|---|---|---|
| `transform-stack` (st) | 5.2 | 7.6 | 0.3 | 8.2 | 0.1 | 1.5 | 23.1 |
| `partition-key` (pk) | 3.7 | 8.3 | 0.2 | 8.3 | 0.4 | 2.3 | 24.2 |
| `nativecell` (nc) | 4.6 | 15.9 | 0.8 | 17.1 | 0.5 | 1.6 | 40.7 |
| `chunk_length` (ci) | 4.9 | 17.0 | 0.8 | 24.8 | 0.8 | 1.7 | 50.2 |
| `BACKTRACK` (bt) | 8.5 | 2.4 + 14.0 | 0.9 | 23.5 | 0.2 | 2.0 | 52.2 |

The batch took ~55 min from launch to the last report. Harness and cluster run are ~80% of each case's time; the
unit run, self-check and report steps are under 3 min each. A case that needs a second node or many node
restarts (`nativecell`: 8 restarts; `chunk_length`: 11 runs of ~2.25 min) takes about twice as long as a
single-node one. Findings: write-up errors found by the audit in all five (probe arithmetic, piece counts,
invalid table syntax); `MEMTABLE_TRIE_SIZE_LIMIT` (`cassandra.trie_size_limit_mb`) appears unused (trie threshold is
read from `cassandra.memtable.row_overhead_size`, `InMemoryTrie.java:63`): upstream/doc candidate, JIRA check first.
Next: CSV order 7 (decision), 22 on (`TriePathReconstructor`, `CompressedChecksummedDataInput` and the other §6 lines).

2026-10-25/26, batch 5 (CSV rows 22–26, §6 `TriePathReconstructor` :33/:41 and hints buffers): all five **true negative**
(do not cap): `trie-pathreconstructor-keybytes-growth`, `trie-pathreconstructor-keybytes-addPathBytes-growth`,
`file_cache_size-CompressedChecksummedDataInput-readBuffer-compressedBuffer`, `hints-CompressedChecksummedDataInput-readBuffer-uncompressedSize`,
`hints-CompressedHintsWriter-compressionBuffer-capacity`. Rows 22, 24, 26 on `pc07`, 23 and 25 on `pc12`; leftovers in
`~/s4-{tp33,fc,hw}` (+ `-logs`/`-run`/`-data`) on pc07 and `~/s4-{tp41,hu}` (+ `~/stage4-logs/hu`, `~/stage4-harness-run/hu`) on pc12.
Timing: `cassandra/stage4-runtime-verification/timing/set-A-batch-5.log`. Write-up, 5 in parallel: 1.5-2.3 min; stage 4, 5 in parallel: ~87 min
launch to last report (the longest batch so far; `hu` and `hw` ~85 min).
Open points for you to overrule: (1) `hw` cluster B3g row 2 sub-prediction was refuted (F1, `max_hints_file_size` 1 MiB closes the
writer after every hint) but the agent kept the cluster tier "Confirmed" (the strict reading is undetermined); (2) `tp33` made a
dated amendment (R9) after unit run 1a and reran the unit tier as 1b; `fc` saw shakedown numbers before the freeze (disclosed in
results §1); `tp41` missed one frozen numeric bound (B3f <0.1%; 0.35%) while B3g held. Write-up errors found by the audits: 8 MiB (not
1 MiB) macro chunk in two hints cases, the 65535 bound applies to the key not the trie path (key + 12), wrong `~` line cites.
Upstream candidates (JIRA first): `ChecksummedDataInput.close()` leaves the pooled/overflow buffer unreturned; unchecked block-header
size in `CompressedChecksummedDataInput`. `predicted-negative.md` §6 rows were left in place (they list sibling lines still open).
Next: CSV order 7 (decision), 27 on (`EncryptedChecksummedDataInput`, `HintsBuffer`, `HintsWriteExecutor`).

2026-10-26, batch 6 (CSV rows 27-37, ten cases; rows 29 and 30 are one line, so one case): **8 true negative, 2 true positive**.
True positive (cap binds): `hints-HintsBuffer-put-slabCapacity` (hint pool = n x max(2 x max_mutation_size, 32 MiB), `MAX_HINT_BUFFERS=1` deadlocks) and
`sasi-max_compaction_flush_memory-PerSSTableIndexWriter-estimatedMemoryUse` (cap binds; real heap ~1.8x the estimate; flush writers ignore the option).
True negative: `hints-EncryptedChecksummedDataInput-reusableBuffers-decryptBuffer`, `max_hints_file_size-HintsWriteExecutor.flushInternal-session.position`
(rows 29+30), `sai-SegmentRowIdOrdinalPairs-add-capacity`, `sasi-max_term_size-{OnDiskIndexBuilder-add,PerSSTableIndexWriter-addTerm,TrieMemIndex-add}-termSize`,
`compressed-sequentialwriter-resetandtruncate-compressedbuffer`, `compression-metadata-writer-addOffset-maxCount`. Write-ups: 10 in parallel, ~2-3.5 min each; filed by hand.
Stage 4 ran in a rolling window of 5 (pc07: hb, od, sr, cm, pw, pm; pc12: mh, cs, tm, ec); a session rate limit (reset 00:20 ET)
stopped the last five agents mid-run and they were resumed with SendMessage; the interruptions are logged in the results files (no frozen reading was lost).
Timing: `cassandra/stage4-runtime-verification/timing/set-A-batch-6.log`. Leftovers: `~/s4-{hb,od,sr,cm,pw,pm}` (+ logs) on pc07, `~/s4-{mh,cs,tm,ec}` (+ logs) on pc12; no process running.
Open points for you to overrule: `hb` reran its cluster tier with a 10 s hold after the 2 s hold proved too short, and its B3f extract hash changed after a post-run
correction of one audit sentence (results §3); `tp` style frozen-number misses: `ec` S1/F1 (245 KiB, not the predicted size), `pm` amended one prediction (log lines = cuts + 1)
before freeze. Upstream/doc candidates (JIRA first): forged 512 MiB header in the encrypted reader (~537 MB heap + ~537 MB direct); stale 1G text in `IndexMode.java:60/:192`;
scrub raises `AssertionError: Buffer holder has not been acquired` on every run of a corrupted compressed sstable (`cs`, not investigated); a SASI LIKE query on 4095-char indexed
terms returned nothing (`tm`, unexplained). `predicted-negative.md` rows were left in place (siblings still open).
Next: CSV order 7 (decision), 38 on (`Walker`, `AbstractReplicaCollection`, `HistogramBuilder`, and the rest of the §6 lines).

2026-10-26, batch 7 (CSV rows 38-47, ten cases): **7 true negative, 2 true positive, 1 undetermined**. Stage 3 write-ups: 10 in parallel, ~1.5-3 min each; filed by hand
(four stems were chosen by the agents; r40's stem came from the agent's file comment). Stage 4 ran as a rolling window of 5 (pc07: tc, st, mo, mc, sr7; pc12: rl, hv, ie, mr, ck;
tags `s4-b7-<tag>`, port slot per case). Outcome classes: true negative `transition-bytes-collector-add-buffer-length`, `maximum_replication_factor-ReplicaList.add-newSize`,
`repair-session-space-histogram-add-values`, `sasi-compaction-flush-memory-ensurecapacity-tmp`, `initial-buffer-capacity-ensurecapacity-datalengthinbytes`,
`max-cloned-size-allocate-size`, `slab-region-size-region-allocate-capacity`; true positive `memtable-offheap-space-allocate-size` (the pool charge at `:141` caps; `MAX_CLONED_SIZE` is a routing
constant), `cache-keys-to-save-writer-keysToSave` (caps entries written to disk, not memory); **undetermined** `max-region-size-region-allocate-capacity` (unit Confirmed, cluster
"Not confirmed (no matching row)": the charged gauge followed `memtable_offheap_space` but the frozen RssAnon relation failed on noise; the agent's evidence points to true negative).
Timing: `cassandra/stage4-runtime-verification/timing/set-A-batch-7.log` (wall: first launch 13:31Z, last report 16:03Z; `st` ~2.5 h, the longest). Leftovers: `~/s4-b7-{tc,st,mo,mc,sr7}` (+ `-logs`) on pc07, `~/s4-b7-{rl,hv,ie,mr,ck}` (+ `-logs`) on pc12; no process running.
Open points for you to overrule: (1) `mr` cluster tier undetermined, a rerun with the charged gauge primary and an RssAnon tolerance of at least 40 MiB would likely give true negative; (2) `ie` B3f
JFR-share figure missed at K >= 32 KiB (kept Confirmed); (3) `mc` B1/B2g waste text says 12.3% but readings show 12.6% (the exact region formula held; literal row is "Not confirmed");
(4) `mo` pre-registered RssAnon relations failed for the 1 KiB cluster arms and hold only after subtracting the heap_buffers control (post-hoc); (5) `hv` frozen B3f sentence "2^20 leaves in debug.log" cannot be
checked (the log line is written before `init()`), TN vs FN depends on reading "indirect"; (6) `tc` "never exercised" holds only for the tested workload (repair/streaming not run); `ck` heap peak of `hottest(n)` not isolated.
Many audits found write-up errors (wrong Lucene growth arithmetic, NMT cannot see JNA malloc, guardrails skipped for superusers, `nodetool getcachekeystosave` does not exist, region constants).
Upstream/doc candidates (JIRA first): see `HANDOFF.md` follow-ups (int overflow in `ValidationManager`, mis-named memtable gauges, `setcachekeystosave` doc, `Guardrail.fail` with null state only logs).
`predicted-negative.md`: the three rows for `NativeAllocator:273`, `SlabAllocator:201` and `:144/:92` were removed; multi-line rows (`Walker`, `AbstractReplicaCollection`, `HistogramBuilder`, `ByteSourceInverse`, `AutoSavingCache`, ...) stay (siblings still open). An untracked `cassandra/stage4-runtime-verification/cassandra.logdir_IS_UNDEFINED/` (two logs, 09:48 Oct 26) is not from this batch and was not committed.
Next: CSV order 7 (decision), 48 on (`AutoSavingCache.java:388`, `DatabaseDescriptor.java:726/:741`, ...).

2026-10-26, batch 8 (CSV rows 48-54, seven cases; row 7 still open): **4 true positive, 3 true negative**. Stage 3 write-ups: 7 in parallel, ~1-2 min each; filed by hand.
True positive: `cache_keys_to_save-saveCache-keysEstimate` (caps entries written to disk, not memory; the "N=100 are the hot keys" clause failed, 0 of 100),
`commitlog-total-space-calculateDefaultSpaceInMiB-minSizeInMiB` (caps, soft: peak 1.7-1.9x the limit unthrottled), `native-transport-max-request-data-in-flight-set...Concurrent...` (unit Confirmed; cluster **Refuted**:
counter holds at L but V5 requests under `LARGE_MESSAGE_THRESHOLD` are copied on heap in full, +246 MiB at every L), `native_transport_max_request_data_in_flight_per_ip-...` (unit Confirmed; cluster
"Not confirmed (no matching row, C7)": `PausedConnections` goes negative on V5). True negative: `data-free-space-warn-threshold`, `local_system_data_file_directory-applySimpleConfig-freeBytes`, `max-unsigned-short-validate-key-remaining`.
Stage 4 ran as 5 + 2 (pc07: kt, cl, fs, then ls, uk; pc12: pi, cr; tags `s4-b8-<tag>`, port slots 1-7). Timing: `cassandra/stage4-runtime-verification/timing/set-A-batch-8.log` (pi ~2.8 h, cr ~1.9 h, the others 0.3-0.9 h).
Open points for you to overrule: (1) `cr` outcome class filed as true positive (counter caps, V4 and V5-large heap follow L, live setter works); the V5/100 KB arm alone would read false positive;
(2) `pi` C3 needs `PausedConnections` max >= 1, which reads 0 (negative); every other clause held, so Confirmed (C3) is a defensible overrule; (3) `cl` row-4 "soft cap" reading and the flush-lag cause are inferred; the throttled arm (R6) was not run;
(4) `uk` and `kt` saw shakedown numbers before run 1 (disclosed in results); `kt` unit run 1a lacked a lookup control, rerun as 1b; (5) `fs` S-arm node died with SIGBUS on the full tmpfs (attributed to the volume, not the threshold).
Upstream/doc candidates (JIRA first): `Client.PausedConnections` negative on V5; V5 sub-large requests buffered on heap while the in-flight counter sits at L; `getCDCTotalSpace()` returns bytes but `getTotalCommitlogSpaceInMiB()` MiB;
`QueryProcessor.java:255` "Key may not be unset" is dead code; `nodetool tablestats` memtable data size omits partition-key bytes; log line "Completed loading (n keys)" prints the key cache size for every cache type (`AutoSavingCache.java:189-192`).
`predicted-negative.md`: rows `DatabaseDescriptor.java:3369/:3386` and `:1152` removed; `:726/:741` (§2) and `QueryProcessor.java:259` (§3) sit in multi-line rows whose siblings are open, so they stay. `AutoSavingCache.java:388` is a §14 survey line (no own row).
Leftovers: `~/s4-b8-{kt,cl,fs,ls,uk}` (+ `-logs`, `-u`/`-n`/work dirs) on pc07; `~/s4-b8-{pi,cr}` (+ logs, harness, node dirs) on pc12; no process running.
Next: CSV order 7 (decision), 55 on (`QueryProcessor.java:758`, `Validation.java:51`, `BatchStatement.java:340/:388`, ...).

2026-10-26/27, batch 9 (CSV rows 55-61, seven cases; row 7 still open): **6 true negative, 1 true positive**. Stage 3 write-ups: 7 in parallel, ~1-1.6 min each; filed by hand (stems from the agents; the stem comment was requested in the prompt).
True negative: `max-unsigned-short-prepare-boundTerms`, `max-unsigned-short-validateKey-keyRemaining`, `max-unsigned-short-ClusteringPrefix-validate-accessor-size`, `max-unsigned-short-validate-sum`,
`batch_size_warn_threshold-verifyBatchSize-size` (unit **Refuted**, cluster **Not confirmed** on an allocation clause only: the warn branch adds +14-20% coordinator allocation; rows, writes and disk bytes identical),
`unlogged_batch_across_partitions_warn_threshold-verifyBatchType-keySet`. True positive: `rows_per_partition-isFilterFullyCoveredBy-rowsPerPartitionToCache` (soft cap: live rows only).
Stage 4 ran as 5 + 2 (pc07: bs, rp, bt, then cp; pc12: bu, vk, then cs; tags `s4-b9-<tag>`, port slots 1-7). Timing: `cassandra/stage4-runtime-verification/timing/set-A-batch-9.log` (rp ~57 min, bs ~29 min, cp ~24 min).
Findings for Target 3 / upstream (JIRA first): (1) warn threshold above fail threshold disables the batch fail check (`BatchStatement.java:338-352`; seen by `bs` and `bu`); (2) `INSERT ... IF NOT EXISTS` with a 65536-byte clustering skips `validate()` (`ModificationStatement.java:573`), fails at `NativeClustering.java:50` and the client sees a WriteTimeout;
(3) a range delete with a 70000-byte clustering bound is accepted and the later flush throws in `StatsMetadata` serialization (`cp`, `cs`; node stayed up, restart/replay not tested); (4) through CQL `Validation.java:51` never rejects, `ClusteringPrefix.validate` rejects first (`vk`), so `QueryProcessor.java:259` (`max-unsigned-short-validate-key-remaining`, batch 8) likely has the same attribution;
(5) a prepared SELECT kept the old `rows_per_partition` after `ALTER TABLE` plus a restart (`rp`); (6) `verifyBatchSize` formats a table name per mutation; (7) the unlogged-batch WARN log line is limited to one per minute.
Open points for you to overrule: (1) `bs` verdict wording (Refuted/Not confirmed vs both Confirmed if the claim is read as "does not cap"); (2) `vk` missed one frozen number (Data+Index ratio 14.3, predicted 8-12, a compaction was running);
(3) `cp` and `cs` missed side-bounds on Index.db (3.005x, the key is stored twice) and `cs`'s ordering of two arms, neither in a B3g row; (4) `rp` RssAnon rose 0.3-0.7 GB in arms with a small cache (cause not isolated, kept out of the verdict) and two harness changes after shakedowns (unprepared reads, warm-up);
(5) `bt` per-entry weight in the cluster tier was up to 3% below the unit weight, self-check widened to a 5% band after the strict form failed; (6) `bu` restarted its cluster tier once (count(*) read timeout) and wrote one non-standard line to the timing log; `cs` reran its cluster tier after logback rolled `system.log` at 00:00 UTC;
(7) shakedowns showed similar numbers before run 1 in `uk`-style cases (`vk`, `cp`, `rp`), disclosed in the results files.
`predicted-negative.md`: row `BatchStatement.java:340/:388` removed; the §3 row (`QueryProcessor.java:259/:758`, `Validation.java:51`, `ClusteringPrefix.java:278/:284`, `CassandraIndex.java:618`) and the §5 row (`ColumnFamilyStore.java:1931` / `isFilterFullyCoveredBy`) stay because `CassandraIndex.java:618` and CSV row 62 are still open.
Leftovers: `~/s4-b9-{bs,rp,bt,cp}` (+ `-logs`, `-n`, `-drv`) on pc07; `~/s4-b9-{bu,vk,cs}` (+ `-logs`, `-unit`, `-node`) on pc12; no process running.
Next: CSV order 7 (decision), 62 on (`ColumnFamilyStore.java:1931`, ...).

2026-10-27, batch 10 (CSV rows 63-70, eight cases; row 62 is the same line as row 61's helper case and is recorded as covered by `rows_per_partition-isFilterFullyCoveredBy-rowsPerPartitionToCache`; row 7 still open):
**1 undetermined, 1 false negative, 6 true negative**. Stage 3 write-ups: 8 in parallel, ~1-1.5 min each; filed by hand.
Undetermined: `tombstone-failure-threshold-withMetricsRecording-failureThreshold` (estimate positive; unit Confirmed, caps per read; cluster "Not confirmed (partial)": per-read allocation follows T, node heap peak saturates under 8 clients; same outcome as its twin `tombstone_failure_threshold-countTombstone-tombstones`).
False negative: `max-compaction-threshold-getCandidatesFor-candidatesSize` (unit and cluster Confirmed, "caps only on some paths (bypass)": L0 part capped at N, but every overlapping L1 sstable is added to the task; run 1 cluster was "Not confirmed (no matching row)" on a heap clause, run 2 re-used the same fixtures with a live-heap measure and matched; same session, not independent).
True negative: `commitlog-segment-size-addAdditionalInformationIfPossible-segmentSize` (cluster Confirmed on the three LZ4 arms only; the three default mmap arms died of SIGBUS before any log line), `tombstone-threshold-worthDroppingTombstones-droppableRatio`,
`max-compacting-l0-getSTCSInL0CompactionCandidate-l0SstableCount`, `max-threshold-getEstimatedTasks-l0SstableCount`, `compaction-min-threshold-mostInterestingBucket-minThreshold`, `bucket-low-bucket-high-getBuckets-oldAverageSize`.
Stage 4 ran as 5 + 3 (pc07: tf, sg, td, then lm, sb; pc12: lz, lc, then sm; tags `s4-b10-<tag>`, port slots 1-8). Timing: `cassandra/stage4-runtime-verification/timing/set-A-batch-10.log` (tf ~3.6 h, lm ~2 h, lc ~1.7 h, the others 0.5-1 h).
Open points for you to overrule: (1) `lc` effect "bypass" vs "does not cap" (the 1.4 GiB L1 offset, unbounded L0 sstable size; the readings are the same); (2) `td` effect "does not cap" although an sstable above the threshold is rewritten when all gates are open, and its P2 correction (A8) follows from the source, not a measurement;
(3) `lm` phase B: in-flight STCS-in-L0 output grew with `max_threshold` (54/94/172 MB), a different path from line 655, recorded under C6 and not counted; (4) `sg` Z8 control reached 104 MiB against its pre-fixed 72 MiB bound (the cap is a reclaim target; the frozen sentence is literally false in both Z arms) and two arms (A5L, ZH) were added after reading earlier arms;
(5) `lz` Confirmed rests on the unit routes (1 of 7 debug lines came during the write window); (6) `sb` default arm ended with 3 sstables, not the predicted 2 (no B3g row depends on it); (7) `sm` memory shown only by per-sstable counters, RssAnon and live heap flat; (8) `tf` all B3f numeric bands missed (a tombstone is 11.7 B, not 100 B).
Upstream/doc candidates (JIRA first): the commit-log free-space message prints total capacity as "bytes available" (`CommitLog.java:570-573`, `getTotalSpace`); default mmap commit log on a full volume dies with SIGBUS instead of `commit_failure_policy`; `ReadCommand.java:639` uses `<` so a read finishing with exactly T tombstones logs the warning but does not count `tombstoneWarnings`;
`LeveledManifest.java:516-524` comment says at most `max_threshold` L0 sstables per task but the task also takes all overlapping L1 sstables; STCS-in-L0 trigger (`:306`) uses a hard-coded 32 while the estimate (`:655`) uses `max_threshold`; `validateOptions` for `tombstone_threshold` says "greater than 0" but accepts 0 and silently disables above 1.
`predicted-negative.md`: no row removed; the §2 row `ReadCommand.java:639; DatabaseDescriptor.java:726, :741; CommitLog.java:609; SimpleSeedProvider.java:110` has one open sibling (`SimpleSeedProvider.java:110`), and the `db/compaction/` survey rows are package surveys.
Leftovers: `~/s4-b10-{tf,sg,td,lm,sb}` (+ logs, `-u`/`-n`/`-src` trees) on pc07; `~/s4-b10-{lz,lc,sm}` (+ logs, `-unit`, `-node`) on pc12; no process running.
Next: CSV order 7 (decision), 71 on.

2026-10-27, batch 11 (CSV rows 71-80, ten cases; row 7 still open): **7 true negative, 2 true positive, 1 undetermined**. Stage 3 write-ups: 10 in parallel, ~1-2 min each; filed by hand (stems from the agents' file comments).
True positive: `rows-per-partition-hasEnoughLiveData-rowLimit` (estimate positive: the `rows_per_partition`/`row_cache_size` caps hold, `DataLimits.java:417` itself moves no memory), `group-by-row-limit-incrementRowCount-rowsCounted` (GROUP BY page size is the internal row limit; a row-count cap, 4 KiB rows at fetch 100000 killed a 512 MB node).
Undetermined: `group-per-partition-limit-isdoneforpartition-groupinCurrentPartition` (unit Confirmed, does not cap; cluster "Not confirmed (no matching row)": peak heap 54.9 MB at N=absent vs 8.4 MB at N=1 against a 30 MB rule chosen at the audit; heap floor drifted 0 to 40 MB during the arm, so a drift-corrected rerun would likely give true negative).
True negative: `min-threshold-getEstimatedCompactionsByTasks-bucketSize`, `group-limit-isdone-groupcounted`, `cql-row-limit-hasEnoughLiveData-rowLimit`, `cql-row-limit-incrementRowCount-rowsCounted`, `per-partition-limit-incrementRowCount-rowsincurrentpartition`, `group-by-limit-incrementGroupCount-groupLimit`, `group-per-partition-limit-incrementGroupInCurrentPartitionCount-groupPerPartitionLimit`.
Stage 4 ran as a rolling window of 5 (pc07: m71, g72, g73, then q77, b78; pc12: c74, p75, then c76, l79, g80; tags `s4-b11-<tag>`, port slots 1-10). Timing: `cassandra/stage4-runtime-verification/timing/set-A-batch-11.log` (launch 06:29Z, last report 08:48Z).
Open points for you to overrule: (1) `m71` live-heap tolerance 5% missed at 5.4% (arm order not randomized), kept Confirmed; (2) `b78` +314 MB at fetch 10000 is 4.8% above the filed band, and the 100-byte-row control read +112-128 MB against a 100 MB analyzer threshold; (3) `g73` verdict follows the frozen 30 MB rule, the drift reading would give Confirmed; (4) `g72` read B3g "heap above 90%" as live heap after GC (G1 ran 64-67 full GCs per 5 queries at P=100); (5) `c74` discarded its first unit pass after a harness bug (disclosed in results §3) and the attributable-RSS tolerance margin was 62.3 vs 64 MiB; (6) `q77` added `-XX:-UseTLAB` and restarted the unit tier after seeing attempt 1; (7) `p75` RssAnon bound missed for n5 and n50 (recorded as reported overshoot, Size decides); runtime shrink via `setcachecapacity` left Size unchanged for 60 s (informational, not retested); (8) `l79` peak-heap comparison for the small-group table rests on three cells; sizes scaled down; (9) `c76` one B3f control sub-prediction missed (`local_read_size_fail_threshold` counts row heap, not payload).
Findings / upstream or doc candidates (JIRA first): `LIMIT` and `PER PARTITION LIMIT` on a GROUP BY bound groups/rows, not bytes scanned; under `GROUP BY <partition key>` `PER PARTITION LIMIT` never stops reading a partition (`groupInCurrentPartition` stays 0); for GROUP BY the page size is the internal row limit (`SelectStatement.java:899-912`); `aggregation_subpage_size_in_kb` does not exist in 5.0.9; `min_threshold` cannot exceed `max_threshold` (setter rejects it); `PendingCompactions` is stale while autocompaction is disabled; `row_cache_size` is split per OHC segment so an entry above a segment is not stored; node killed by `cassandra-env.sh` `kill -9` on OOM leaves no log line.
`predicted-negative.md`: the `DataLimits.java:414/:417` row and the `:509/:511/:986` row were removed; the `:993/:1000/:1041` row stays (`:1041` is open), as do the `AtomicBTreePartition` rows.
Leftovers: `~/s4-b11-{m71,g72,g73,q77,b78}*` on pc07; `~/s4-b11-{c74,p75,c76,l79,g80}*` on pc12; no process running.
Next: CSV order 7 (decision), 81 on (`DataLimits.java:1041`, `AtomicBTreePartition`, ...).

## Trace-back only (set A rows 81-159)

> **Done 2026-10-27:** all 48 cases of `traceback-only/_INDEX.md` were completed into case files (see "Trace-back cases completed" below) and the `traceback-only/` folder was deleted. The 79 trace-back files and the index are in git at commit `7098349`. The two bullets below that name the folder (the index rule and the index) describe that folder and no longer apply; the table at the end of this section (row, target, trace-back stem) is kept.

2026-10-27. Jingsong asked for the "trace back" step alone for every set A target that still had no
case file (CSV rows 81-159; row 7 skipped, it is settled as a second check site of
`prepared_statements_cache_size`). **Not case files:** these are unfinished, kept out of `cases/`,
`_INDEX.md`, `predicted-negative.md` and the CSV (`case_file` and `stage4` columns left empty).

- **Where:** `experiments/capacity-enforcement-exp/stage3-ai-deep-read/traceback-only/<stem>--autonomous.md`, 79 files (one per target). Each has the template's
  field table (only Entry pointer and Pinned source) and **A1. The constraint** filled; A2-A5, B, C and D are absent.
- **How:** one fresh Agent-tool subagent per target, 8 batches (10 x 7, then 9), each given only
  `file:line` (or helper), a read-only copy of the source (`~/cassandra-5.0.9`) and the A1 definition.
  Agents wrote A1 to a scratch file; the stem and file were filed by hand. Stems follow
  `<constraint>-<method>-<operand>` (lowercased by the filing script; `-2` added when taken).
- **Checked by hand:** the enclosing method in stems (`applySimpleConfig` for the `DatabaseDescriptor` rows),
  and line numbers the agents flagged as unverified (rows 125, 134, 137, 159; fixed where off by one).
  Other citations were not re-checked.
- **Result:** 69 targets trace to a constraint, 10 are marked "no constraint" (bookkeeping or a format check).
  Many traced constraints are hard-coded constants or format limits, not memory or disk caps: the A1 text says so; no
  estimate was recorded.
- **Duplicates by constraint:** rows 82/83/84/139 (`EXCESS_WASTE_BYTES`, rows 82 and 84 are the same check), 100/101 (`min_compress_ratio`), 115/116
  (`repair_session_space`), 134/135 (`sstable_size_in_mb`), 143/144 (`InMemoryTrie` soft/hard limit), 145/154/155 (`max_top_k`), 127/128/130/131/132 (`counter_cache_size`/`row_cache_size`).
  These can share one design when written up.
- **Rule (2026-10-27):** for trace-back-only work, `traceback-only/_INDEX.md` records only the cases whose constraint type is **not** a yaml entry or a JVM (`-D`) property. Yaml and JVM-property cases still get their file in the folder but no index row.
- **Index:** `traceback-only/_INDEX.md` (constraint, constraint type, case file) lists the 48 cases whose type is not a yaml entry or JVM property (32 hard-coded constants, 6 per-table/per-index options, 10 with no constraint); the other 31 are not listed.
- **Next:** turn rows into full cases (A2-A5, B, estimate), or decide per row that a line is not a case.

| Row | Target | File stem |
|---|---|---|
| 81 | `db/filter/DataLimits.java:1041` | `default_page_size-cqlgroupbylimits_onclose-rowlimit` |
| 82 | `helper db.partitions.AtomicBTreePartition.updateWastedAllocationTracker()` | `excess_waste_bytes-updatewastedallocationtracker-wastedbytes` |
| 83 | `helper db.partitions.AtomicBTreePartition.useLock()` | `excess_waste_bytes-uselock-wastetracker` |
| 84 | `db/partitions/AtomicBTreePartition.java:272` | `excess_waste_bytes-updatewastedallocationtracker-wastedbytes-2` |
| 85 | `db/virtual/LogMessagesTable.java:193` | `cassandra.virtual.logs.max.rows-boundedlinkedlist.add-maxsize` |
| 86 | `diag/store/DiagnosticEventMemoryStore.java:56` | `diagnostic_event_memory_store_max_size-store-keyhead` |
| 87 | `hints/ChecksummedDataInput.java:161` | `none-checklimit-length` (no constraint) |
| 88 | `hints/HintsWriter.java:205` | `hints_write_buffer_size-append-hint_remaining` |
| 89 | `hints/HintsWriter.java:214` | `write_buffer_size-append-hint` |
| 90 | `index/internal/CassandraIndex.java:618` | `max_unsigned_short-validateindexedvalue-value_remaining` |
| 91 | `index/sai/disk/v1/bbtree/BlockBalancedTreeWriter.java:528` | `max_points_in_leaf_node-add-leafvaluecount` |
| 92 | `index/sai/disk/v1/bbtree/BlockBalancedTreeWriter.java:651` | `max_array_length-checkmaxleafnodecount-numleaves` |
| 93 | `index/sai/disk/v1/bitpack/AbstractBlockPackedWriter.java:62` | `block_size-add-blockindex` |
| 94 | `index/sai/disk/v1/postings/PostingsWriter.java:222` | `block_size-writeposting-blocksize` |
| 95 | `index/sasi/disk/AbstractTokenTreeBuilder.java:297` | `max_offset-createentry-offset` |
| 96 | `index/sasi/disk/AbstractTokenTreeBuilder.java:323` | `overflow_trailer_capacity-createoverflowentry-overflowcollisions` |
| 97 | `index/sasi/disk/AbstractTokenTreeBuilder.java:520` | `tokens_per_block-add-pos` |
| 98 | `index/sasi/disk/OnDiskIndexBuilder.java:497` | `super_block_size-flushsuperblock-datablockscnt` |
| 99 | `index/sasi/disk/OnDiskIndexBuilder.java:598` | `max_keys_sparse-addinternal-keys` |
| 100 | `io/compress/CompressedSequentialWriter.java:160` | `min_compress_ratio-flushdata-maxcompressedlength` |
| 101 | `io/compress/CompressedSequentialWriter.java:163` | `min_compress_ratio-flushdata-maxcompressedlength-2` |
| 102 | `io/util/SafeMemoryWriter.java:52` | `dob_doubling_threshold_mb-resizeto-newcapacity` |
| 103 | `locator/SimpleSeedProvider.java:110` | `seed_count_warn_threshold-getseeds-seeds_size` |
| 104 | `net/BufferPoolAllocator.java:121` | `networking_cache_size-capacity-newcapacity` |
| 105 | `utils/logging/VirtualTableAppender.java:125` | `logs_virtual_table_default_rows-addtobuffer-messagebuffer_size` |
| 106 | `utils/memory/NativeAllocator.java:166` | `max_region_size-tryswapregion-minsize` |
| 107 | `cache/NopCacheProvider.java:39` | `row_cache_size-setcapacity-capacity` |
| 108 | `config/DatabaseDescriptor.java:911` | `native_transport_max_request_data_in_flight-applysimpleconfig-maxcqlmessagesize` |
| 109 | `config/DatabaseDescriptor.java:914` | `native_transport_max_request_data_in_flight_per_ip-applysimpleconfig-maxcqlmessagesize` |
| 110 | `config/DatabaseDescriptor.java:978` | `internode_application_receive_queue_reserve_endpoint_capacity-applysimpleconfig-maxmessagesize` |
| 111 | `config/DatabaseDescriptor.java:981` | `internode_application_receive_queue_reserve_global_capacity-applysimpleconfig-maxmessagesize` |
| 112 | `config/DatabaseDescriptor.java:984` | `internode_application_send_queue_reserve_endpoint_capacity-applysimpleconfig-maxmessagesize` |
| 113 | `config/DatabaseDescriptor.java:987` | `internode_application_send_queue_reserve_global_capacity-applysimpleconfig-maxmessagesize` |
| 114 | `config/DatabaseDescriptor.java:1016` | `max_space_usable_for_compactions_in_percentage-applysimpleconfig-max_space_usable_for_compactions_in_percentage` |
| 115 | `config/DatabaseDescriptor.java:4093` | `repair_session_space-setrepairsessionspaceinmib-sizeinmib` |
| 116 | `config/DatabaseDescriptor.java:4096` | `repair_session_space-setrepairsessionspaceinmib-sizeinmib-2` |
| 117 | `config/DatabaseDescriptor.java:5347` | `repair_disk_headroom_reject_ratio-setrepairdiskheadroomrejectratio-value` |
| 118 | `config/GuardrailsOptions.java:1219` | `guardrail_size_fail_threshold-validatewarnlowerthanfail-fail` |
| 119 | `config/GuardrailsOptions.java:1257` | `data_disk_usage_max_disk_size-validatedatadiskusagemaxdisksize-maxdisksize` |
| 120 | `config/StorageAttachedIndexOptions.java:41` | `sai_options.segment_write_buffer_size-validate-segment_write_buffer_size` |
| 121 | `cql3/QueryProcessor.java:251` | `max_unsigned_short-validatekey-key.remaining` |
| 122 | `cql3/Validation.java:47` | `none-validatekey-key_remaining` (no constraint) |
| 123 | `cql3/functions/UDFDataType.java:177` | `none-compose-buffer_remaining` (no constraint) |
| 124 | `cql3/functions/types/CodecUtils.java:101` | `native_protocol_v1_v2_collection_size_limit-writesize-size` |
| 125 | `cql3/functions/types/CodecUtils.java:250` | `native_protocol_v1_v2_max_element_size-sizeofvalue-elemsize` |
| 126 | `cql3/statements/schema/CreateIndexStatement.java:213` | `name_length-validatecustomindexcolumnname-name` |
| 127 | `helper db.ColumnFamilyStore.isCounterCacheEnabled()` | `counter_cache_size-iscountercacheenabled-capacity` |
| 128 | `helper db.ColumnFamilyStore.isRowCacheEnabled()` | `row_cache_size-isrowcacheenabled-capacity` |
| 129 | `db/ColumnFamilyStore.java:2185` | `filename_length-validatesnapshotname-snapshotname` |
| 130 | `db/ColumnFamilyStore.java:2501` | `counter_cache_size-getcachedcounter-capacity` |
| 131 | `db/ColumnFamilyStore.java:2508` | `counter_cache_size-putcachedcounter-capacity` |
| 132 | `db/CounterMutation.java:213` | `counter_cache_size-processmodifications-countercache_getcapacity` |
| 133 | `db/RangeTombstoneList.java:213` | `none-addall-size` (no constraint) |
| 134 | `db/compaction/LeveledCompactionStrategy.java:78` | `sstable_size_in_mb-leveledcompactionstrategy-configuredmaxsstablesize` |
| 135 | `db/compaction/LeveledCompactionStrategy.java:81` | `sstable_size_in_mb-leveledcompactionstrategy-configuredmaxsstablesize-2` |
| 136 | `db/compaction/unified/Controller.java:305` | `max_shard_split-getnumshards-count` |
| 137 | `db/compaction/unified/Controller.java:613` | `min_sstable_size-validateoptions-sizeinbytes` |
| 138 | `db/monitoring/MonitoringTask.java:221` | `cassandra.monitoring_max_operations-offer-maxoperations` |
| 139 | `db/partitions/AtomicBTreePartition.java:283` | `excess_waste_offset-updatewastedallocationtracker-delta` |
| 140 | `db/partitions/AtomicBTreePartition.java:300` | `no_constraint-avoidreservedvalues-wastetracker` (no constraint) |
| 141 | `db/rows/ThrottledUnfilteredIterator.java:234` | `repair_mutation_repair_rows_per_batch-throttle-maxbatchsize` |
| 142 | `db/tries/InMemoryTrie.java:64` | `cassandra_memtable_row_overhead_size-static_initializer-limitinmb` |
| 143 | `db/tries/InMemoryTrie.java:145` | `trie_size_threshold-allocateblock-allocatedpos` |
| 144 | `db/tries/InMemoryTrie.java:148` | `trie_2gb_hard_limit-allocateblock-leadbit` |
| 145 | `index/sai/StorageAttachedIndex.java:503` | `sai_vector_search_max_top_k-validate-command.limits.count` |
| 146 | `index/sai/StorageAttachedIndex.java:791` | `sai_term_size_guardrail-validatetermsizeforcell-cellbuffer_remaining` |
| 147 | `index/sai/disk/v1/SAICodecUtils.java:129` | `block_packed_max_block_size-checkblocksize-blocksize` |
| 148 | `index/sai/disk/v1/SSTableIndexWriter.java:221` | `none-addterm-term_remaining` (no constraint) |
| 149 | `index/sai/disk/v1/segment/SegmentBuilder.java:260` | `last_valid_segment_row_id-exceedssegmentlimit-sstablerowid` |
| 150 | `helper index.sai.disk.v1.segment.VectorIndexSegmentSearcher.shouldUseBruteForce()` | `no_constraint-shouldusebruteforce-numrows` (no constraint) |
| 151 | `index/sai/disk/v1/vector/RandomAccessReaderAdapter.java:69` | `none-readfully-dest_length` (no constraint) |
| 152 | `index/sai/disk/v1/vector/RandomAccessReaderAdapter.java:117` | `none-read-count` (no constraint) |
| 153 | `index/sai/memory/TrieMemoryIndex.java:228` | `max_recursive_key_length-addterm-term` |
| 154 | `index/sai/memory/VectorMemoryIndex.java:190` | `sai_vector_search_max_top_k-orderby-resultkeys` |
| 155 | `index/sai/memory/VectorMemoryIndex.java:229` | `sai_vector_search_max_top_k-orderresultsby-resultsinrange_size` |
| 156 | `index/sasi/conf/IndexMode.java:190` | `max_compaction_flush_memory_in_mb-getmode-maxmembytes` |
| 157 | `schema/KeyspaceMetadata.java:68` | `schemaconstants_name_length-validatekeyspacename-keyspacename` |
| 158 | `schema/TableMetadata.java:517` | `table_name_length-validatetablename-name_length` |
| 159 | `utils/memory/NativeAllocator.java:194` | `none-allocateoversize-peer` (no constraint) |

## Trace-back cases completed into case files (2026-10-27)

Decisions (Jingsong, 2026-10-27): complete **all 48** cases listed in `traceback-only/_INDEX.md` into full
`cases/<stem>--autonomous.md` files (stage 3 only; stage 4 and the outcome class come later); give each agent its A1 text to
verify and build on (the no-leakage rule is relaxed for this job); delete `traceback-only/` only when all 48 are filed.
The 31 yaml / JVM-property trace-backs are not completed and go with the folder (they stay in git history, commit `7098349`).

**Batch 1 (10 cases, rows 81-84, 86, 88, 89, 105, 106, 136):** 8 negative, 2 positive (`default_page_size-cqlgroupbylimits_onclose-rowlimit`,
`diagnostic_event_memory_store_max_size-store-keyhead`). Written by fresh Agent-tool subagents (playbook, template, `file:line` and the A1 only),
filed by hand with `_INDEX.md` §1 and §4 rows and the CSV `case_file` column; Stage 4 / Outcome class cells empty. Checked by hand: the `~`
line numbers the agents left approximate (rows 81, 88, 89), one muddled B3f sentence (row 88), and the model name in the Session field was removed
from the filed files. Not re-checked: the other citations; CASSANDRA-10707 (row 81) and CASSANDRA-6271 (row 84) are cited from memory and flagged as such in the files.
Overlap: rows 88 and 89 use the same constant as the closed case `WRITE_BUFFER_SIZE-append-remaining` (`HintsWriter.java:237`) at other check sites (`:205`, `:214`).

**Stage-3 file updates:** `_INDEX.md` Master Index has a new last column **Type** (all 145 rows). Values: `yaml entry`, `JVM property`,
`per-table/per-index option`, `hard-coded constant`, `runtime-queried`, `query parameter` (CQL `LIMIT`, `PER PARTITION LIMIT`, `GROUP BY` limits, 9 existing cases), `none`.
The 135 older rows were typed by three read-only subagents from the case files and were not re-checked one by one (uncertain: `maxHintsInProgress`, typed
`runtime-queried`; `local_system_data_file_directory`, typed `hard-coded constant` for its `ONE_GIB` threshold). Fifteen older rows had a stray empty cell
(`negative || [Unit ...`) that shifted their columns; it was removed. `predicted-negative.md`: 30 targets that stage 3 had rejected now carry a
"Trace-back 2026-10-27, rejected (no constraint | not a memory/disk cap)" note with evidence (10 no constraint, 20 not a memory/disk cap), and the 8 negative cases link their
case files; `predicted-positive.md` has a new table "Positive estimates awaiting stage 4" for the 2 positive estimates (their old `predicted-negative.md` entries point to it).
Two corrections found while doing this: `QueryProcessor.java:251` is the empty-key test (the trace-back followed the adjacent `:259` size check), and
`ColumnFamilyStore.java:2185` is the snapshot-name length check (the old entry said "a ratio lies in [0, 1]"). `_INDEX.md` §2 (coverage summary) was already out of date and was not touched.

**Rule:** a case's stage-3 estimate is its prediction and the stage-4 outcome class its true result (true / false positive / negative); the line stays in
`predicted-positive.md` / `predicted-negative.md` until stage 4 closes it.

**Batch 2 (10 cases, rows 87, 90-98):** all 10 negative (a framing guard, `MAX_UNSIGNED_SHORT` on an indexed value, and the SAI/SASI leaf, block, offset and token-tree constants); filed with the same steps as batch 1, with the agents given the refreshed template (link rule) and told to avoid `~` line numbers. They linked the declaration and if statement themselves; three files (rows 90, 91, 96) needed one added sentence naming the check. Agent corrections to the A1 inputs worth keeping: row 95 the `MAX_OFFSET` check guards only the single-offset path (tokens with two or more offsets bypass it) and for the BIG format the offset is the `Index.db` position; row 97 the token-tree constants are in `TokenTreeBuilder.java`; row 92 the constant is Lucene's (lucene-core 9.7.0), not declared in the Cassandra tree, so A1 has no declaration link; row 87 has no constraint (nearest real cap `max_hints_file_size`, `HintsWriteExecutor.java:247`). Several files carry explicit "not verified" notes (property names, defaults). Not yet re-checked line by line.

**Batch 3 (10 cases, rows 99-101, 121-126, 129):** all 10 negative: `MAX_KEYS_SPARSE`; `min_compress_ratio` at two sites (`CompressedSequentialWriter.java:160`, `:163`; a nonzero ratio can only make SSTables larger); four with no constraint (the empty-key tests at `QueryProcessor.java:251` and `Validation.java:47`, and `UDFDataType.java:177`) or a wire-format literal (`CodecUtils.java:101`, `:250`, native protocol v1/v2; the agent notes the server rejects v1/v2, so that branch is effectively unreachable); `SchemaConstants.NAME_LENGTH` (48) and `FILENAME_LENGTH` (255, snapshot names, only when `cassandra.snapshot.validation` is true). Row 121 got a corrected input (its trace-back had followed the adjacent `:259` size check) and was written as a no-constraint case. Agents linked the declaration and if statement themselves; rows 121 and 125 needed one added A3 sentence. Fixed by hand: `~248-250` in row 99 (now `253-255`); row 101's `flushData` lines (160, 163) were checked, the others not. Several files carry "not verified" notes.

**Batch 4 (10 cases, rows 133-135, 137, 139, 140, 144, 147-149):** 9 negative, 1 positive. Negative: `RangeTombstoneList.java:213` (a performance heuristic, no constraint), LCS `sstable_size_in_mb` at two sites (`:78` and `:81`, both only log warnings; the "ALTER needs no restart" claim is inferred from method names and flagged as not verified in the files), UCS `min_sstable_size` (compares two configured values), `EXCESS_WASTE_OFFSET`, `avoidReservedValues` (no constraint), `AbstractBlockPackedWriter.MAX_BLOCK_SIZE`, the empty-term skip at `SSTableIndexWriter.java:221` (no constraint; nearest cap `sai_options.segment_write_buffer_size`), and `SegmentBuilder.LAST_VALID_SEGMENT_ROW_ID` (row-id span, not bytes; real check at `:266`, the given `:260` is the empty-builder test, so both are linked). Positive: the hard 2 GB limit of one `InMemoryTrie` (`InMemoryTrie.java:148`), with the caveat that it is per trie and a backstop the flush path is meant never to reach; its entry moved to `predicted-positive.md`. Known weak spots: the B2h positive control of row 135 is clumsy (it only shows the max file size following the knob), and several files carry "not verified" notes. Citations not re-checked line by line.

**Batch 5, the last (8 cases, rows 150-153, 156-159):** 7 negative, 1 positive. Negative: `shouldUseBruteForce` (cost heuristic, no constraint), the two `RandomAccessReaderAdapter` region-boundary tests (no constraint; for row 151 the jvector side and the graph file suffix are not verified, and the B3 positive control is an untraced assumption, flagged in the file), `MAX_RECURSIVE_KEY_LENGTH` (bounds recursion depth), `NAME_LENGTH` for keyspace and custom-index names (its javadoc says "KS or CF name" but the code uses it only for keyspaces and custom-index columns), `TABLE_NAME_LENGTH`, and the allocation assertion at `NativeAllocator.java:194` (no constraint; nearest limit `memtable_offheap_space`). Positive: the SASI per-index option `max_compaction_flush_memory_in_mb` (`IndexMode.java:190` is only a 100 GiB sanity cap; enforcement at `PerSSTableIndexWriter.java:247`); its entry is in `predicted-positive.md`.

**Trace-back cases completed (done):** 48 cases filed in 5 batches (10, 10, 10, 10, 8): 44 negative and 4 positive estimates (`default_page_size-cqlgroupbylimits_onclose-rowlimit`, `diagnostic_event_memory_store_max_size-store-keyhead`, the `InMemoryTrie` 2 GB limit, `max_compaction_flush_memory_in_mb`). Set A written up: 126 of 159. **Not done:** CSV row 7 (`SystemKeyspace.java:1919`, settled as a second check site of `prepared_statements_cache_size`) and 31 rows whose trace-back type was a yaml entry or JVM property: 85, 102-104, 107-120, 127, 128, 130-132, 138, 141-143, 145, 146, 154, 155 (their A1 trace-backs are in git at commit `7098349`, folder `traceback-only/`). **Decision (Jingsong, 2026-10-27): these 32 rows (row 7 and the 31 above) are skipped; do not write them up unless asked.** Stage 4 for the 48 new cases is future work; each stays in `predicted-negative.md` / `predicted-positive.md` until then.

**Template rule (2026-10-27):** `_TEMPLATE-autonomous.md` now has a link rule: in an autonomous case file the constraint's declaration (A1) and the if statement (Entry pointer row, A3) must be GitHub permalinks at tag `cassandra-5.0.9`, not plain `file:line`. The 106 autonomous case files filed before batch 1 are not retrofitted; the 10 batch-1 files were updated to the rule on 2026-10-27 (batches 2-5 followed it from the start, with a few added A3 sentences) (31 links on the entry pointer, the declaration and the if statement; three files got one added sentence naming the check; new sha256 lines in `_INDEX.md` §4). The scratch copy of the template used for agent inputs must be refreshed before the next batch.
**Master Index fix (2026-10-27):** a blank line inside the `_INDEX.md` §1 table (present since before 2026-10-26) cut the table in two, so the last 35 rows rendered as plain text; removed.

## 2026-11-11: stage-1 extension units in the Hadoop queue

`queue.csv` grew from 749 to 1,746 units: orders 750–1746 are the A–C units of the stage-1 extension
beyond `if` (uids `E:` / `C:`; 110 A, 272 B, 615 C, of which 2 are anchors marked `anchor=yes`).
They come after the remaining `if` units, so "start the next batch of N" reaches them in order.
How to hand them to stage 3: `experiments/capacity-enforcement-exp/hadoop/PROCEDURE.md` step 3.
Cassandra's extension write-up set (`writeup-set-ext.csv`, 515 units) is also yours.

## Cassandra extension set (`writeup-set-ext.csv`), band A batch 1 (2026-11-11/12)

**How it was run.** As set A's later batches: stage 3 by fresh Agent-tool subagents in `~/cassandra-5.0.9`
(an outside-repo `rsync` of `systems/cassandra/source/`), given only `playbook-autonomous.md`, `_TEMPLATE-autonomous.md`
(fresh copies in `~/writeup-ext/`) and the `file:line`; the template's "if statement" wording was read as "the given line"
for capacity-set targets. Filed by hand (`cases/`, `_INDEX.md` §1 and §4, CSV `case_file` and `estimate`). Stage 4: one fresh
agent per case, run 1 only, on `apt138`, `apt179`, `apt190` (16 cores, 15 GiB) and the local node0
(`jason92-325405`, 32 cores, 125 GiB), ports 7300/7301/7499/9342/9391 (or 7400/7401/7599/9442/9491 for a second case on
node0), data under `/mydata/jingsong-cass-s4/<oNN>/`. `apt140` and `apt149` were busy with OOM-exp and not used; `pc*` nodes
did not answer. Agents left `_INDEX.md`, the CSV and handoffs to the coordinator. Timing: `timing/ext-A-batch-1.log`.

**Skip rule (Jingsong, 2026-11-11).** A row whose constraint already has a case is recorded "covered by `<case>`"
(`stage3_record`, `stage4 = skipped`) and the batch is filled with the next new row. 43 rows of orders 1–52 were skipped (17 flagged "known constraint", 26 not).
**Marker gap:** `make-writeup-set-ext.py` flags "known constraint" only when the *assigned field's* name equals an existing
case prefix, so `DatabaseDescriptor.keyCacheSizeInMiB`, `ChunkCache.cacheSize`, `InMemoryTrie.ALLOCATED_SIZE_THRESHOLD` and
the like are not flagged. 26 of the 43 skipped rows were missed by it; 6 of them (orders 8, 16, 20, 21, 22, 33) were written
up before the overlap was seen and then discarded (not filed; kept outside the repo in `~/writeup-ext/discarded/`).
Screen by constraint (grep the case files) before the next batch, or fix the script.

**Batch 1: orders 3, 4, 5, 6, 7, 32, 43, 44, 45, 53** (all capacity-set rows, all estimated positive):

| Order | Case | Unit | Cluster | Outcome class |
|---|---|---|---|---|
| 3 | `permissions_cache_max_entries-initcache-entrycount` | Confirmed | Confirmed | true positive (caps entries, not bytes) |
| 4 | `ip_cache_max_size-cidrgroupsmappingcache-iptocidrgroupscache` | Confirmed | Confirmed | true positive |
| 5 | `file_cache_size-chunkcache-weightedsize` | Confirmed | Confirmed | true positive |
| 6 | `file_cache_size-chunk_cache_eviction-weighted_size` | Confirmed | Confirmed | true positive |
| 7 | `file_cache_size-chunkcache-cachesize` | Confirmed | Confirmed | true positive |
| 32 | `commitlog_max_outstanding_replay_bytes-handlemutation-pendingmutationbytes` | Confirmed | Confirmed | true positive |
| 43 | `data_output_stream_plus_temp_buffer_size-retrievetemporarybuffer-bytes.length` | Confirmed | Not confirmed (path not exercised) | weak true positive |
| 44 | `commitlog_max_compression_buffers_in_pool-simplecachedbufferpool-bufferpool` | Not confirmed (no matching row) | Not confirmed (limit not reached at N=24) | undetermined |
| 45 | `commitlog_max_compression_buffers_in_pool-simplecachedbufferpool-usedbuffers` | Not confirmed | Not confirmed | undetermined |
| 53 | `streaming_state_size-streammanager-states` | Confirmed | Confirmed | true positive (soft: Guava 4 segments, heap ≈ 1.5 × S) |

**Open points for you to overrule, if wanted:**
- **o06 H1:** the first analyzer took the 60 s before each read ended as "the read run", which included pre-read samples
  (F=288 growth 205.6 MiB, outside the band, no matching row); the agent clipped the window to the read run as AM6's words
  say (253 MiB, inside). Both outputs are kept in the results file.
- **o32:** unit `maxQueued` at 16 MiB was 288 against B2f's strict bound 280 (likely 12 system mutations through the probe,
  inferred); the strict analyzer prints "no matching row", the agent matched B2g row 1 ("≈ L/s") by hand.
- **o44:** the pool count stopped at exactly N in every unit run, but at N=3 the direct-memory reading was 51 B over the
  frozen ±256 KiB tolerance (the writer thread's `DataOutputBuffer` scratch buffer, outside the pool), so no row matches;
  the cluster tier stepped exactly 64 MiB per buffer at N = 3/6/12 but N=24 was stopped by something else first (likely the
  1 GiB memtable threshold, not checked). A clear overrule candidate.
- **o45:** the segment-buffer count followed N exactly in both tiers (unit `usedBuffers` = N for N = 2/3/6; cluster
  N=3/6 matched, P(6)−P(3) = 192.0 MiB), but each tier's frozen reading rule landed on a "claim wrong" row on direct memory,
  which the self-check rejected on inferred evidence: unit +524,388 B in every class (likely the writer's scratch buffer),
  cluster N=12 stepped +64.2 MiB at +51 s when `MemtablePostFlush:1` compressed a segment with its own thread-local Zstd
  buffer (seen in jstack). So: the pool caps its buffers, but commit-log direct memory also has one compression buffer per
  syncing thread that N does not govern. Overrule candidate together with o44. The cluster tier was not rerun after the
  coordinating agent hit an API rate limit: the run on `apt138` was detached and had finished uninterrupted (results §3,
  deviation (a)).
- **o43:** the case file's cluster path is wrong for 5.0.9: an `offheap_buffers` memtable read clones rows to heap
  (`SlabAllocator.java:70`, `AtomicBTreePartition.java:220-223`), so the serializing row cache never reaches
  `retrieveTemporaryBuffer` with a large request. Stage 3 should redesign that tier around `writeUTF` or mark it n/a.

**Findings worth keeping:** the chunk cache's 32 MiB "reserve" is not left free: the pool's slabs grow to the full
`file_cache_size` (o05/o06/o07, all three agree), and a disabled chunk cache still holds 16 MiB of pool slabs; small chunk
caches reload the same chunk repeatedly (`ChunkCache.java:240-242`, performance only); an in-flight replay mutation holds
about 2 × its serialized size on heap (`Mutation.java:490-519`, o32); `StreamingState`'s weigher counts the `TimeUUID` twice,
and a repeated `nodetool rebuild` needs `-Dcassandra.reset_bootstrap_progress=true` (o53); `MpmcArrayQueue` rounds the pool's
idle capacity up to a power of two and `commitlog_max_compression_buffers_in_pool` < 2 fails at start (o44).

**Environment lessons for the next batch** (put in each stage-4 brief): `ant testsome` forces its own test heap;
5.0.9's `cassandra-env.sh` sets `MaxDirectMemorySize` itself (set `MAX_DIRECT_MEMORY_SIZE`); `cassandra-stress`'s schema is
uncompressed by default and `-mode native cql3 port=` is ignored; test stdout lands one write per line in
`build/test/logs/_jdk11/TEST-<class>.log`; Cassandra deletes its pid file when shutdown starts (stop by PID, wait for the
ports); commit-log compression `parameters` must be a list of maps; `concurrent_writes: 1` is refused; the bundled driver zip
needs its inner `cassandra-driver-3.29.0/` on `PYTHONPATH`; `/mydata` on the apt nodes is root-owned
(`/mydata/jingsong-cass-s4` was created with `sudo`).

**Left on the nodes** (nothing running): `/mydata/jingsong-cass-s4/o03`, `o32`, `o45` on `apt138`; `o04` on `apt179`;
`o05` on `apt190`; `o06`, `o07`, `o43`, `o44` (**11 GB**, mostly the mmap control's data), `o53` and the `oNN-src` copies on
node0. Delete when no longer needed.

**Next:** band A of the extension set continues at order 54 (the rows after 53 that are not yet skipped or filed).

## Cassandra extension set, batch 1 of 2026-11-24 (interrupted ~02:30 EST by an API usage limit)

**Selection.** The 20 next new rows of orders 54–134 (bands A and B). 60 rows on the way were recorded as covered
(`stage3_record` "skipped 2026-11-24 (Jingsong): covered by …", `stage4 = skipped`): orders 54-56, 58-63, 65-69, 71, 73,
74, 76-95, 97-99, 101-113, 118, 121, 126, 128-131. Judgement calls you may overrule: 100 (`MAX_OUTSTANDING_REPLAY_COUNT`)
and 125 (`flushHighWaterMark`) counted as new although existing cases mention them as companion or control; 124 and 132
(frame-size constants) new; 114–117 (`CQLSSTableWriter` buffer) new, not the LCS `sstable_size_in_mb` constraint.

**Stage 3 (filed).** 20 autonomous case files in `cases/`, `_INDEX.md` §1 and §4, CSV `case_file`, `estimate`,
`stage3_record` "written up 2026-11-24": orders 57, 64, 70, 72, 96, 100, 114, 115, 116, 117, 119, 120, 122, 123, 124,
125, 127, 132, 133, 134 (13 positive, 7 negative). Index Type calls by the filer, open to overrule: 70 (`acquire` checks a
refcount against 0) and 122 (`rowSize` comes from the data) marked `not-a-case`; builder/JMX arguments (114, 116, 117, 123)
typed `query parameter`.

**Stage 4.** Run 1 finished for two cases, on the Utah m400 nodes (`environment.md` §7, 2026-11-24 line):

| Order | Case | Unit | Cluster | Outcome class |
|---|---|---|---|---|
| 122 | `rowsize-checkcanread-bytesread` (`ms0640`) | Confirmed — does not cap | Confirmed — does not cap | true negative (`new byte[V]` before the row limit fires) |
| 123 | `profileload-capacity-beginsampling-capacity` (`ms0604`) | Confirmed — caps | Confirmed — caps | true positive (entries, ≈ 116 B each on the write path) |

Results in `stage4-runtime-verification/results/<stem>.md`, harness in `harness/<stem>/`; raw logs stay in
`~/writeup-ext/out/o122/raw/` and `o123/run1/` (and on the nodes). **The other 18 wait**: CSV and index
`stage4 = waiting (stage-4 run interrupted 2026-11-24 by an API usage limit; nodes reserved for OOM-exp from 05:00)`.
Runs had started for 57 (`ms0625`), 72 (`ms0611`), 115 (`ms0604`), 117 (`ms0640`) and 120 (node not recorded): their
filed case files carry that run's dated audit amendments (no run finished on them; the as-filed hashes are in `_INDEX.md` §4
except 57's, not taken), and draft `results.md`/harness files sit in `~/writeup-ext/out/o<order>/`. A partial run folder
may exist on any of the five nodes at `/mydata/jingsong-cass-s4/o<order>/`; check, and clean up when done.

**Stage 5.** For 122 and 123, one autonomous and one guided agent each: 11 candidates, `OC-580`–`OC-590` (status open),
full text in `stage5-oom-clue-find/runs/p1-cassandra-2026-11-24.md`, four `coverage.csv` lines. Notable: the sampler keys
of memtable-served reads pin whole 1 MiB slab regions (OC-585, OC-588); the JMX sampling paths take any capacity
(OC-586, OC-589); a corrupt value length allocates up to `max_value_size` before the row limit, repeatable under
`disk_failure_policy: stop` (OC-581, OC-583).

**Next:** stage 4 for the 18 waiting cases once nodes are free (not before the OOM-exp reservation ends), then stage 5 for
them; then band B continues after order 134.

## Cassandra extension set, batch 2 of 2026-11-24 (stage 3 filed; stage 4 waiting)

**Selection.** The 20 next new rows of orders 135–239 (band B to order 211, then band C). 82 rows on the way were recorded
as covered (`stage3_record` "skipped 2026-11-24 (Jingsong): covered by …", `stage4 = skipped`): orders 135-136, 138-144,
146-148, 150-152, 154-157, 159-166, 168, 170-171, 174-179, 182-189, 191-201, 203-204, 206, 209-211, 213-218, 220-234.
Orders 149, 153 and 190 are existing cases (not re-read).

**Stage 3 (filed).** 20 autonomous case files in `cases/`, `_INDEX.md` §1 and §4, CSV `case_file`, `estimate`,
`stage3_record` "written up 2026-11-24": orders 137, 145, 158, 167, 169, 172, 173, 180, 181, 202, 205, 207, 208, 212,
219, 235, 236, 237, 238, 239 (9 positive, 11 negative). Stem clash: 239 shares 236's stem
(`scaling_parameters-getBuckets-maxOverlap`), so it is filed as `…-maxOverlap-2--autonomous.md` with the file comment in
its title line fixed. Filer's calls, open to overrule: 207 is one verdict per place (P1 SAI term size positive, P2
`sai_sstable_indexes_per_query` negative, P3 data-disk usage positive) and is counted `positive`; 145 (`newSize`, an
argument of `RefCountedMemory.copy` that nothing calls) typed `runtime-queried` / `not-a-case`; 236–239
(`scaling_parameters`, a per-table option whose default comes from `-Dunified_compaction.scaling_parameters`) typed
`mixed ×2`; 205 and 207 `config ×3`, 208 `config ×4` (partition size, tombstones, collection size, items per collection);
137, 180, 181 (`Sampler` queue 1000, Netty water marks, JDK queue default) typed `hard-coded constant`.

**Stage 4.** Not run. CSV and index `stage4 = waiting (queued for nodes; today's node work holds them)`. Sources stay in
`~/writeup-ext/out/o<order>/`.

**Next:** stage 4 for these 20 and the 18 of batch 1 once the nodes are free, then stage 5 for them; band C continues
after order 239 (273 rows left, orders 240–515 less the existing cases 389, 390, 415).

## Cassandra extension set, batch 1 of 2026-11-24: deferred stage 4/5 (filed 2026-11-25)

**Stage 4.** The 18 waiting cases were re-run from 2026-11-24 evening (one fresh agent per case, one node per case,
node lock `/mydata/s4/NODE-LOCK`) on the UMass x86 nodes and `ms0625` (`environment.md` §7, 2026-11-25 line). **13
finished**, filed: results in `results/<stem>.md`, harness in `harness/<stem>/` (raw logs stay in
`~/writeup-ext/out/o<order>/` and in `/mydata/jingsong-cass-s4/o<order>/` on the node), each case file replaced by its
amended copy (dated amendments plus section D) with a new `_INDEX.md` §4 sha256 row, `_INDEX.md` §1 and the CSV `stage4`
set to the outcome class:

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 72 | `max_log_size-onreleased-bytesinstorefiles` | `ms0625` | Confirmed — caps | Not confirmed | weak true positive (on-disk bound held; length drift over-deletes) |
| 96 | `codec_cache_maximum_weight-defaultCacheBuilder-cache_weight` | `pc72` | Confirmed — does not cap | Confirmed — does not cap | true negative |
| 100 | `commitlog_max_outstanding_replay_count-handlemutation-futures_size` | `pc82` | Confirmed — caps | Confirmed — caps | true positive |
| 114 | `maxSSTableSizeInMiB-withMaxSSTableSizeInMiB-size` | `pc75` | Confirmed — caps (bypass: delete-only) | Confirmed — caps (client process) | true positive |
| 115 | `default_buffer_size_in_mib_for_unsorted-build-maxsstablesizeinmib` | `pc91` | Confirmed — caps | Not confirmed (C16 peak 37.7 MiB vs band 14–37) | weak true positive |
| 117 | `maxSSTableSizeInMiB-SSTableSimpleWriter-maxSSTableSizeInBytes` | `pc82` | Confirmed — caps | Confirmed — caps | true positive |
| 119 | `dob_doubling_threshold_mb-calculatenewsize-capacity` | `pc75` | Confirmed — does not cap | Confirmed — does not cap | true negative |
| 120 | `max_buffer_size-roundbuffersize-size` | `pc91` | Confirmed — caps | Confirmed — caps | true positive (per reader; total = K x cap) |
| 124 | `frameencoder_payload_max_size-payload-max_size` | `pc72` | Confirmed — does not cap | Confirmed — does not cap | true negative |
| 127 | `parent_repair_status_cache_size-ActiveRepairService-repairStatusByCmd` | `pc82` | Confirmed — caps | Confirmed — caps | true positive (~11.5 KB per entry, not 100 B) |
| 132 | `max_framed_payload_size-flusher-normal_chunk_size` | `ms0625` | Confirmed — does not cap | Confirmed — does not cap | true negative |
| 133 | `native-write-buffer-water-mark-initializechannel-pendingoutboundbytes` | `pc75` | Not confirmed | Not confirmed | undetermined (each tier missed one frozen control threshold; main readings say does not cap) |
| 134 | `default_max_capacity-protocolversiontracker-capacity` | `pc72` | Confirmed — caps | Confirmed — caps | true positive |

**Waiting (5).** 116 and 125 waited 60 min for `pc99`'s node lock (held by `jingsong-o70-stage4`, 2026-11-24 21:54 MST,
apparently stale; see the Hadoop log of 2026-11-25) and did not run; their audits and harnesses are ready in
`~/writeup-ext/out/o116/` and `o125/` (case files not amended in the repo). 57, 64 and 70 returned no result from the
deferred run (70's session is the one that left the `pc99` lock; there is no `o70` folder on `pc99`); 57's draft from
2026-11-24 is still in `~/writeup-ext/out/o57/`. CSV/index `stage4 = waiting (…)` with the reason. **Your calls:** 115's
cluster tier becomes Confirmed (class true positive) if the 0.7 MiB band miss is accepted; 133 needs a re-specified gate
allowance and client-reads window before a rerun (its section D). Leftovers: small logs (0.6–24 MB) in
`/mydata/jingsong-cass-s4/o<order>/` on each node; `ms0625`'s `cassandra-base` has no source tree (`environment.md`).

**Stage 5.** For the 13, one autonomous and one guided agent each: 46 candidates `OC-591`–`OC-636` (autonomous 23, guided
23; open) in `stage5-oom-clue-find/phase1-oom-candidates.md` (Clue = the agent's holder), full text in
`runs/p1-cassandra-2026-11-24.md` (new section "Extension batch 1 … deferred stage 5"), 26 `coverage.csv` lines; only
96's autonomous agent found none. Notable: the `CQLSSTableWriter` unsorted buffer counts serialized bytes while two
buffers of deserialized objects are live (~10x for small cells, ~2.5–4 GiB at the 128 MiB default), deletes are not
counted at all, and a sorted writer holds a whole partition (114, 115, 117 — likely one holder, phase 2 may merge); CQL
v5 response frames are queued with no writability check and inbound multi-frame request buffers are never returned to
the networking pool (stage 4 saw 64 MiB and 256 MiB stuck; 124, 132, 133); one read page is serialized into a single heap
`DataOutputBuffer` up to 2 GiB (119); the commit-log replay byte cap counts serialized bytes (100); repair status entries
are ~11.5 KB, ~1.15 GB at the default 100,000 (127); `chunk_length_in_kb` bypasses the 64 KiB reader-buffer cap (120); the
FQL/audit BinLog queue weight is released before the record is written (72).

**Next:** clear `pc99`'s lock, then stage 4 for 57, 64, 70, 116, 125 and batch 2's 20, then stage 5 for them; band C
continues after order 239.

## Cassandra extension set: stage 4/5 of the waiting cases, chunk 1 (filed 2026-11-25)

**Stage 4.** In the 2026-11-25 node session (Hadoop log of 2026-11-25, chunk 1; the owner stopped it ~13:50–16:00 EST),
orders 116 and 125 ran on **`ms0640`** (Utah m400, aarch64; second attempts after the `pc99` lock blocked the first; one
case at a time under `/mydata/s4/NODE-LOCK`). Filed as before: `results/<stem>.md`, `harness/<stem>/`, case file replaced by
its amended copy with a new `_INDEX.md` §4 sha256 row, `_INDEX.md` §1 and the CSV `stage4` set to the outcome class:

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 116 | `maxSSTableSizeInMiB-SSTableSimpleUnsortedWriter-maxSStableSizeInBytes` | `ms0640` | Partly confirmed — caps (one heap sample 0.16 MiB over its frozen two-buffer bound) | Not confirmed (no matching row) | undetermined (direction caps; **your call**, below) |
| 125 | `flushhighwatermark-outboundconnectionsettings-flushingbytes` | `ms0640` | Confirmed — caps | Not confirmed (undetermined) | weak true positive |

**Your call (116):** reading the unit tier's Partly confirmed — caps as settling the effect gives **weak true positive**;
also reading the cluster tier as Partly confirmed (its bypass row fired on a 0.2 % encoding excess) gives **true
positive** (results §8). The DELETE-only bypass was confirmed at runtime: 500,000 partition deletes buffered 12.4× a 1 MiB
limit with no hand-off (`getUpdateFor` never calls `maybeSync()`; cf. 114). **Upstream candidates (125):** the `BufferPool`
overflow path subtracts the unused portion and later the whole capacity, so `UsedSize` drifts negative while direct memory
rises (`BufferPool.java:877-886`, `:240-246`); `OutboundConnectionSettings.withNettyBufferBounds` ignores its argument
(`:251-258`). Left on `ms0640`: `/mydata/jingsong-cass-s4/o116/` (836 KB) and `o125/` (9.0 MB), logs and harness only;
nothing running (`environment.md`).

**Stage 5.** For the 2, one autonomous and one guided agent each: 7 candidates `OC-637`–`OC-643` (autonomous 4, guided 3;
open) in `stage5-oom-clue-find/phase1-oom-candidates.md`, full text in `runs/p1-cassandra-2026-11-24.md`, 4 `coverage.csv`
lines. All 7 are marked as likely the same holder as an earlier row: the unsorted `CQLSSTableWriter` buffer and its
DELETE paths (OC-597, OC-598, OC-601; 116) and the on-heap outbound send queue behind the flush mark (OC-168; 125).

**Waiting (23):** 57, 64, 70 and batch 2's 20 (137–239), continuing in the same 2026-11-25 node session.

## Next session (written 2026-11-25 ≈ 09:30 EST; counts updated after chunk 1)

State after the 2026-11-24/25 runs and chunk 1 of the 2026-11-25 node session (filed and pushed in the commit
"Phase-1 stage 4/5 of 2026-11-25, chunk 1"; the rest of that session is still running):
- **Cassandra extension set** (`writeup-set-ext.csv`): rows reviewed through order **415** (40 case files in batches 1–2;
  142 rows recorded as covered by the screen + review); 100 A–C rows left. Next batch: run
  `make-writeup-set-ext.py --screen` first (only annotates open rows), review the flags, take the next 20 new rows.
- **Stage 4 waiting, Cassandra (23):** orders 57, 64, 70 (batch 1; 57's draft in `o57/`) and 137, 145, 158, 167, 169, 172,
  173, 180, 181, 202, 205, 207, 208, 212, 219, 235–239 (batch 2), all running in the 2026-11-25 node session (116 and 125
  filed in chunk 1). Your calls: 115's cluster band miss, 133's rerun gate, 116's class (see above).
- **Hadoop (queue.csv):** written up through order **45** (46 case files incl. Yang's 1); next unwritten order **46**.
  **Stage 4 waiting (14):** 32–45, running in the 2026-11-25 node session (orders 1–31 closed, stage 5 done; Hadoop
  OC-1…123). Your calls: order 10's effect, order 14's cluster allowance.
- **Stage 5** follows stage 4 for each of these (two agents per case; append to the candidate list and coverage.csv).
- **Nodes:** Hadoop builds at `/mydata/jingsong-s4/hadoop-base` on pc91/82/72/75/99 (`environment.md` Node table);
  Cassandra stage 4 copies `/mydata/s4/cassandra-base` on any node. Small logs from earlier runs remain in
  `/mydata/jingsong-cass-s4/o<order>/` and `/mydata/jingsong-s4/<stem>-run1/`. Use the node-lock and cleanup rules in
  `HANDOFF.md` "Latest state and next steps". `pc99`'s stale lock is gone (2026-11-25).

## Stopped 2026-11-25 node session: finished runs filed (2026-11-29)

The 2026-11-25 node session kept running after chunk 1 and stopped at about 18:35 EST without filing; its outputs stayed in
`~/writeup-hadoop/out/o<order>/` and `~/writeup-ext/out/o<order>/`. On 2026-11-29 the finished ones were filed the way
chunk 1 was (`results/<stem>.md` + `results/<stem>/run1/`, `harness/<stem>/`, case file replaced by `case-amended.md` with a
new `_INDEX.md` §4 sha256 row, `_INDEX.md` §1 and the queue/set CSV `stage4` = outcome class):

| System | Orders | Outcome classes | Stage 5 |
|---|---|---|---|
| Hadoop | 32–44 (13) | true positive 10 (32–36, 38, 40–42, 44), weak true positive 2 (37, 43), true negative 1 (39) | 32–43: 56 candidates `hadoop:OC-124`–`OC-179` (autonomous 27, guided 29), 24 `coverage.csv` lines; 44 not run |
| Cassandra | 57, 64 | weak true positive 2 (57: U Confirmed · C Not confirmed; 64: U Refuted (incomplete) · C Not confirmed) | 57: 0 candidates; 64: 6 candidates `OC-644`–`OC-649`; 4 `coverage.csv` lines |

Candidate details are in `runs/p1-hadoop-2026-11-24.md` and `runs/p1-cassandra-2026-11-24.md` (summary from each agent's
JSON; full agent drafts stay in the `out/` folders). The new rows are **not yet checked for holders already in the list**
(the "likely same holder as OC-n" notes). Your calls on 37 and 43 are in
`hadoop/stage4-runtime-verification/case-notes.md`.

**Nodes:** the four stale locks (`pc72` c145, `pc82` h45, `pc91` c137, `ms0640` c70; drivers dead, no processes) were
removed on 2026-11-29. Run data stays under `/mydata/jingsong-s4/` and `/mydata/jingsong-cass-s4/` (7–13 GB per pc node).

**Still waiting (22):** Hadoop 45 (stage 4 + 5) and 44 (stage 5); Cassandra 70 and 137 (partial results in `o70/`, `o137/`;
rerun stage 4) and 145–239 (19, not started), each followed by stage 5.

## Hadoop 44 (stage 5) and 45 (stage 4 + 5), run 2026-11-29

- **Order 45** (`mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit`) on `pc82`, 18:25–18:43
  MST: unit and cluster Confirmed — does not cap → **true negative**; your call on the effect wording is in `case-notes.md`.
  The stopped 2026-11-25 attempt was moved to `…-run1-partial-2026-11-25` on `pc82` (logs only, 74 MB); nothing from it
  was used as a reading.
- **Stage 5:** order 44: autonomous 2 + guided 3; order 45: autonomous 1 + guided 2 → `hadoop:OC-180`–`OC-187` (not yet
  checked for holders already in the list; 44's NodeManager `IndexCache` entries and 45's merge-phase reload each appear
  in both agents' rows).
- **Hadoop (Jingsong) is now complete through order 45** (stage 3, 4 and 5); the next unwritten order is 46.

## Cassandra extension stage 4/5 of 2026-11-29, chunk 1 (70, 145)

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 70 | `native_transport_max_request_data_in_flight_per_ip-acquire-refcount` | `ms0640` | Confirmed — caps only on some paths (bypass) | Confirmed — same | **false negative** |
| 145 | `newSize-copy-size` | `ms0625` | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **70:** each reconnect gets a fresh per-IP allocator, so k generations hold k × the per-IP limit (2.47–2.70 × L at
  k = 3); the global limit (Xmx/10) still binds. Filed false negative under "a bypass counts as caps" (precedent
  `max-compaction-threshold-getCandidatesFor-candidatesSize`); **your call** whether `does not cap` (true negative) fits
  better. Stage 5: 4 + 4 candidates; both agents flag the V4 request body never released on a THROW_ON_OVERLOAD
  rejection (`PreV5Handlers.discardAndThrow`), which fits stage 4's two Netty `LEAK` reports.
- **145:** `RefCountedMemory.copy` has no caller (0 call sites, 0 calls at runtime): a true negative of a `not-a-case`
  file — **your call** whether such files count in the TN tally. Stage 5: autonomous 0; guided 3 (row cache with the
  non-default SerializingCache: native memory not freed after TRUNCATE/invalidate, whole-partition build before the
  weight check, weight counts only serialized bytes).
- Candidates `OC-650`–`OC-660`; 4 `coverage.csv` lines. Remaining: 137, 158–239 (19), running.

## Cassandra extension stage 4/5 of 2026-11-29, chunk 2 (137, 167)

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 137 | `queueLimit-newBlockingQueue-capacity` | `pc91` | Confirmed — caps | Confirmed — caps | true positive |
| 167 | `OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter` | `ms0604` | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **137:** the Sampler queue caps at 1000 tasks + 1 running (heap follows the limit; uncapped build ≈ 2 GiB in 60 s).
  Stage 5: 3 + 5 candidates (sampled keys pinning 1 MiB memtable slab regions; LOCAL_READ_TIME sampler keeping full CQL
  text; MonitoringTask reports rendering 50 whole commands; TracingStage queue counted in tasks; replica-side trace
  sessions never removed on dropped responses).
- **167:** `BLOCK_SIZE` bounds only the ≤ 28 KiB staging buffers. Side finding: the SASI builder's real heap is
  1.13–1.71 × `estimatedMemoryUse()`. Stage 5: 2 + 3 candidates (CONTAINS-mode suffix array uncharged at `finish()`;
  full segment builders queued on an unbounded 8-thread pool).
- **Run lessons for stage-3 designs** (also in the prompts of later runs): `ant testsome` forces `-Xmx1024m`
  (`build.xml:1153`); a patched `static final` on a copy of the pre-built `cassandra-base` stays inlined in other classes
  unless they are recompiled; `-XX:+PerfDisableSharedMem` stops `jstat`; moving `storage_port` needs the seed moved too.
- Candidates `OC-661`–`OC-673`; 4 `coverage.csv` lines.

## Cassandra extension stage 4/5 of 2026-11-29, chunk 3 (158, 169, 172)

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 158 | `data_disk_usage_percentage_fail_threshold-compare-value` | `pc72` | Confirmed — caps | Confirmed — caps only on some paths (bypass) | true positive |
| 169 | `MAX_ARRAY_SIZE-append-scratch_buffer_capacity` | `ms0625` | Confirmed — caps | Confirmed — caps | true positive |
| 172 | `max_array_size-saturatedarraysizecast-size` | `ms0640` | Confirmed — caps | Confirmed — caps | true positive |

- **158:** the disk guardrail holds for ordinary users; LWTs, superusers, internal writers and AllowAll are not checked.
  With incremental backups on, hard links are counted twice, so the node goes `FULL` at about half the real data. Your
  call: the unit tier was restarted after that defect (D1) rather than filed Not confirmed. Stage 5: 0 + 0.
- **169:** the direct scratch buffer stops at MAX_ARRAY_SIZE, but the last growth holds old + new (3.87e9 B measured). Your
  call: the audit moved the refutation line 3.7e9 → 4.0e9 B before any reading. Stage 5: 2 + 2 (per-thread direct
  scratch buffers across compactors/flush writers vs MaxDirectMemorySize; whole wide collection row held on heap).
- **172:** read responses hit the 2 GiB array cap (≈ 3.6 GiB live during growth). Your call: the cluster verdict comes
  from attempt 2 after a client-heartbeat fix (otherwise weak true positive). Stage 5: 2 + 2 (whole read result in one heap
  buffer; outbound native-transport responses with no writability check).
- Candidates `OC-674`–`OC-681`; 6 `coverage.csv` lines.

## Cassandra extension stage 4/5 of 2026-11-29, chunk 4 (173, 180)

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 173 | `MAX_ARRAY_SIZE-checkedArraySizeCast-size` | `ms0604` | Confirmed — caps | Confirmed — caps | true positive |
| 180 | `highWaterMark-waitForSpace-flushing` | `pc82` | Confirmed — caps | Confirmed — caps (per stream) | true positive |

- **173:** the read-result buffer stops at MAX_ARRAY_SIZE (heap +3.98e9 B during the failing read). Your call: the
  targeted line 131 is a redundant guard that never fires; the cap is enforced by the clamp at 124 and the throw at
  152–153. Stage 5: 2 + 3 (whole read result held at once; replica builds replies over the 128 MiB internode cap before
  the check; per-thread direct scratch buffer). Driver lesson: the bundled Python driver decodes v5 in quadratic time —
  use protocol v4 and heartbeats off for huge results.
- **180:** streaming in-flight bytes stop at the high-water mark per stream (needs `parallelTransfers=1`; up to nproc
  transfers run by default). Side finding: `BufferPool` overflow/used metrics go negative after a spill (unused tail
  subtracted twice). Stage 5: 2 + 4 (stream header with the whole chunk list bypasses the mark; chunk lists on heap on both
  sides; kernel socket buffers outside the bound; peer-supplied counts size receiver arrays).
- Candidates `OC-682`–`OC-692`; 4 `coverage.csv` lines.

## Cassandra extension stage 4/5 of 2026-11-29, chunk 5 (202, 208)

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 202 | `cdc_total_space-visitFile-size` | `pc91` | Confirmed — caps only on some paths (bypass) | Partial — caps | true positive |
| 208 | `partition_size_fail_threshold-guardPartitionThreshold-size` | `pc99` | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **202:** CDC space caps; an unreadable sub-directory is skipped by the walk (bypass). Cluster Partial only because du
  counts a 4 KiB block per 17-byte `_cdc.idx` file — **your call** whether to override to Confirmed (class stays TP).
  Stage-3 correction: a rejected CDC write reaches the client as WriteFailure 0x1500, not CDC_WRITE_FAILURE. Stage 5:
  0 + 1 (repair streaming of CDC tables builds 100-row batches whole on the heap before the mutation-size check).
- **208:** partition-size, collection-size and items-per-collection guardrails only log at sstable write; usage never
  follows them (TN per constraint; tombstones unit only) — **your call** on counting the tombstone arm added at the
  audit. Stage 5: 2 + 3 (whole non-frozen collection read per request; row-counted pages of oversized partitions;
  Guardrail NoSpamLogger map keyed by full message text, never cleared).
- Candidates `OC-693`–`OC-698`; 4 `coverage.csv` lines.


## Cassandra extension stage 4/5, 2026-12-02 session (finishing the stopped 2026-11-29 session)

The 2026-11-29 session hit the 5-hour usage limit at ≈ 23:20 EST. Found on 2026-12-02: 181 finished stage 4 (and stage-5
autonomous); 205, 207, 212, 219 were stopped mid-run with no usable verdict (207's results file was a stub and its restarted
cluster tier left no readings); 235–239 were not started. Their partial outputs are kept outside the repo as
`~/writeup-ext/out/o<order>-stopped-2026-11-29/` and are not used; all four are rerun fresh (run data `/mydata/jingsong-cass-s4/o<order>-r2/`).

**Nodes left for you:** stale locks on `pc91` (c212), `pc82` (c205), `pc75` (c207), `pc99` (c219), and the o212 Cassandra
JVM still running on `pc91` (pid 1541397, since 2026-11-29 20:53 MST). Killing it and removing the locks was refused by
the permission check, so the 2026-12-02 runs use `pc72` and the m400s. To clear:
`ssh pc91 kill 1541397`, then `ssh <node> rm -rf /mydata/s4/NODE-LOCK` on the four nodes; the stopped runs' data is in
`/mydata/jingsong-cass-s4/o<order>/` there.

| Order | Case (stem) | Node | Unit | Cluster | Outcome class |
|---|---|---|---|---|---|
| 181 | `newBlockingQueue_capacity-append-queue` | `pc72` (2026-11-29) | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **181:** read-on-demand flow control keeps each streaming connection's queue at one read; the 2^31−1 capacity never
  binds. Stage 5: autonomous 2 (2026-11-29) + guided 3 (2026-12-02): per-file `CompressionMetadata.Chunk[]` held per
  inbound stream, one deserializer thread + queue per inbound streaming connection with no cap or idle timeout, and receive
  buffers sized by peer-supplied lengths (needs malformed input). Candidates `OC-699`–`OC-703`; 2 `coverage.csv` lines.
| 219 | `vector_dimensions-VectorType-dimensions` | `ms0611` (rerun 2026-12-02) | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **219:** a non-superuser creates `vector<float, 100000000>` UDFs at fail 16, 1000 and off (`CREATE FUNCTION` never
  checks the guardrail); the codec allocates 4·D + 16 B per call at every setting; the `pc3` table control followed the
  knob. **Your call:** filed `does not cap` at the UDF-side `VectorType` (the targeted place); reading it as the guardrail
  with a UDF bypass (`caps only on some paths`) makes it a false negative. Side note: Cassandra's G1 region is 16 MiB, not
  1 MiB. Stage 5: autonomous 2 + guided 2 (`mask_default` on a vector type allocates 4·D per call from the declared
  dimension alone — reachable at defaults by any login, no EXECUTE needed; UDF codec buffers and row-counted pages of
  large UDF results, which need `user_defined_functions_enabled`). Candidates `OC-704`–`OC-707`.
| 205 | `sai_string_term_size_fail_threshold+…frozen…+…vector…-validateTermSize-term_remaining` | `ms0604` (rerun 2026-12-02) | Confirmed (vector: bypass) | Confirmed (vector: bypass) | true positive |
| 212 | `trickle_fsync_interval-doFlush-bytesSinceTrickleFsync` | `pc72` (rerun 2026-12-02) | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **205:** string and frozen terms above the threshold add 0 B to the SAI memtable index and leave a 24 B component on
  disk; index size follows the knob (8/16/32 KiB). Vector: an oversized insert is refused, but overwriting a row still in
  the memtable puts it in the index and onto disk at flush (bypass); a rebuild drops it. **Your call:** the SAI gauge
  `MemtableIndexBytes` never counts memtable-index updates (`MemtableIndex.java:97` vs `101-103`), so the vector verdict
  rests on ANN and flushed bytes; no answer-table row fits "counter flat, index grows" — accept, or add a dated row and run
  a run 2 (the agent recommends run 2). Stage 5: 2 + 3 (`CompactionVectorValues` charges ~0.75 KB per vector but holds
  4·d bytes, so the 1 GiB segment limit never trips on compaction / index build, at defaults; PQ training copy at segment
  flush; `SegmentTrieBuffer` direct memory uncounted with off-heap allocation; fixed 1 GiB `segment_write_buffer_size`
  not scaled to heap). Candidates `OC-708`–`OC-712`.
- **212:** the interval changes only the fdatasync count and the dirty-page peak (1704 MiB off → 2.6 MiB at 1 MiB); disk,
  cache residency, RSS and heap are flat across off/1M/10M/100M/2G. Values ≥ 2 GiB overflow (fsync every 64 KiB buffer).
  **Your call:** the knob does drop each hints file's clean page cache (the case's own named exception) — true negative as
  filed, false negative if that counts as `caps only on some paths`. Stage 5: 0 + 0 (guided notes an untested run: the
  default `trickle_fsync: false` under a tight container memory cap).
| 235 | `NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter` | `ms0617` (2026-12-02) | Confirmed — does not cap | Not confirmed — effect undetermined | weak true negative |

- **235:** unit: the first starved-L3 pull comes at call N+1 for N = 5/25/100 and adds exactly one sstable, whatever its
  size. Cluster (N = 5, 25, 50, off): positive controls worked (off arm +76.8 MB), but only ≈ 45 % of rounds past the limit
  found an L3 sstable inside the span, so no finite arm drained; quiescent disk rose 7.8 % from N=5 to N=50, between the
  ±5 % Confirmed band and the > 10 % Refuted example → Not confirmed. **Your call:** accept, or amend B3c/B3f (≥ 10
  overwrite passes plus a drain criterion, ≈ 25 min per arm) and rerun the cluster tier. Runbook defects fixed: MockSchema
  bounds with empty keys block every pull (`LeveledManifest.java:374`); 5.0.9 prints `pending tasks   0`. Stage 5: 0 + 0.
- **236 (in progress):** unit tier Confirmed — does not cap (the overlap trigger counts sstables, ignores bytes; cross-level
  quirk real). Cluster attempt 1 stopped after arm `ks_t4`; the cluster tier is being rerun from the start on `ms0617` at
  the frozen version `cf9cfd03…`. **Your call:** whether 236–239 keep a full cluster tier (≈ 2 h per case on an m400).
| 207 | `sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value` | `ms0625` (rerun 2026-12-02) | P1 Confirmed — caps · P2 Confirmed — does not cap · P3 Confirmed — bypass | same | true positive (per place: P1 TP, P2 TN, P3 TP) |

- **207:** P1 (string term size) caps: 64 KiB terms not indexed at 8 KiB, 75 MB memtable index at 64 KiB. P2 (indexes
  per query) does not cap: disk, SAI size and post-GC heap identical across thresholds; it saves only ≈ 24–35 KB of
  transient allocation per referenced index; rejections reach the client as `ReadFailure UNKNOWN`. P3 (disk usage
  percentage) caps ordinary users (257/360 MiB unit, 515/721 MiB cluster at 50/70) but superuser and LWT writes pass while
  FULL; brief early FULL during flushes (likely a flushing memtable counted twice; inferred). **Your call:** one outcome
  per case (filed true positive, P2's true negative noted in the cell) or a per-place split; and whether P3's bypass needs a
  run 2. Runbook notes for everyone: 5.0 prints `pending tasks     0` as a table; "Space used (live)" includes SAI files.
  Stage 5: 2 + 4 (SAI memtable trie chunks charged by bytes used, not allocated — ≈ 2×; per-query SAI iterators over every
  referenced sstable index with the threshold off by default; NoSpamLogger map keyed by messages that contain the partition
  key — one entry per oversize row, never removed, at defaults; SAI mmapped files vs `vm.max_map_count`). Candidates
  `OC-713`–`OC-718`.
| 239 | `scaling_parameters-getBuckets-maxOverlap-2` | `ms0611` (2026-12-02) | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **239:** unit: overlap = sstable count up to 64 for t = 2/4/16; the pick takes all n; no pick exactly when n < t.
  Cluster: settled size 330.70/330.69/330.70 MiB for T4/T16/L4; volume control exactly 2.0000×; with compaction throttled,
  15 (T4) and 25 (T16) overlapping sstables on disk with no refusals. Loads were shortened at the audit to fit the cap (no
  control dropped). The node-wide `-Dunified_compaction.scaling_parameters` default was not run (same parser; inference
  only). **Your call:** the readings table's logged overlap peak "> 2t" held only at equality (T4) / not (T16) because the
  log misses checks while the compactor is busy — Confirmed as filed, Partial would give a weak true negative. Stage 5:
  2 + 2 (UCS pick with unlimited `max_sstables_to_compact` opens a 256 KiB direct read-ahead buffer per input; range reads
  open one per overlapping sstable; bloom-filter native memory and reader buffers × overlap). Candidates `OC-719`–`OC-722`.
| 237 | `scaling_parameters-Level-threshold` | `ms0604` (2026-12-02) | Confirmed — does not cap | Confirmed — does not cap | true negative |
| 238 | `scaling_parameters-Level-maxSize` | `pc72` (2026-12-02) | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **237:** unit: the `Level.sstables` list always holds all K sstables (≈ 4 B each, independent of t); a compaction is
  offered from K = t on. Cluster (compaction throttled): peak live sstables 12/13/17/31 vs t − 1 = 1/3/7/15, no write
  errors; insert-only settled bytes equal across t (0.04 %). **Your call:** the major-compaction control could only move at
  T8/T16 (L4/T4 already at 1 S) — counted as moved with the per-flush rise; Phase C's four keyspaces ran concurrently
  (timing only). Stage 5: 2 + 3 (uncapped UCS pick — `max_sstables_to_compact` "0" = unlimited although its Javadoc says
  32 — with a 256 KiB direct read-ahead buffer per input; range-read scanners per overlapping sstable; native bloom
  filters × overlapping copies). Candidates `OC-723`–`OC-727`.
- **238:** unit: F = 2/4/16 form 43/22/11 levels (F = 2 past `MAX_LEVELS`), all 63 sstables placed, 0 violations; the
  pick-size control moved. Cluster (T4, T16, N): live bytes follow data 1:2:4, one 4.24 GB sstable ends above every lower
  level's max; the disk-usage guardrail control rejected 2.94 M of 4 M writes. **Your call:** fold run C (`N`) and the
  post-compaction `enableautocompaction` step (needed to log the final level) into the stage-3 design. Stage 5: 2 + 2
  (uncapped UCS pick with whole-bucket branches; `new ArrayList<>(threshold)` per pick with no upper bound on W — one
  `ALTER TABLE ... T1000000000` OOMs every replica, non-default; `formLevels` loops without end when F·o ≤ 1 via
  `-Dunified_compaction.survival_factor`). Candidates `OC-728`–`OC-731`.
| 236 | `scaling_parameters-getBuckets-maxOverlap` | unit `ms0611`, cluster `ms0617` (2026-12-02) | Confirmed — does not cap | Confirmed — does not cap | true negative |

- **236:** unit (ms0611): the trigger fires exactly at n = t; picks unchanged between 1 MiB and 64 MiB sstables;
  disjoint sstables never trigger (to 1000 sstables / 62.5 GiB); cross-level overlap quirk real. Cluster (rerun from the
  start at the frozen `cf9cfd03…` on ms0617 after attempt 1 stopped at arm `ks_t4`; attempt 1 not used): live disk
  T2/T4/T16 within 0.16 %, bloom filters within 0.6 %; t moves only the sstable count (8/12/16) and sstables per read;
  both positive controls in band (fp 0.1 vs 0.01 → 0.500; double data → 2.005×). Informative arms L and C ran; arm C's
  "live disk doubles with value size" cannot be read from one settled end state — section D proposes sampling across the
  load (a stage-3 design point). Stage 5: 3 + 3 (uncapped UCS pick × 256 KiB direct read-ahead per input; range reads
  over a backlog; `ThreadLocalReadAheadBuffer` per-thread map entries removed only on the tidier thread — a slow heap
  leak per (thread, sstable file); bloom filters × overwritten copies). Candidates `OC-732`–`OC-737`.

**Batch done (2026-12-02):** extension batch 2 of 2026-11-24 has no case waiting for stage 4 any more. All ten
(181, 205, 207, 212, 219, 235–239) are filed with stage 5: true positive 2 (205, 207), true negative 7, weak true negative
1 (235); candidates `OC-699`–`OC-737` (not yet checked for holders already in the list — 236–239 share the uncapped UCS
pick and bloom-filter holders with each other and with 237/238). Cassandra phase 1 now: stage 4 run 301 of 344 (not run 43
= 29 `none`-type + 14 with no run recorded); stage 5 read all 344. The four stale locks and the `pc91` JVM (above) are
still there.

## Owner rulings on the 2026-12-02 cases (2026-12-03)

| Order | Ruling | Outcome class now |
|---|---|---|
| 219 | the effect is the `vector_dimensions` guardrail with a UDF bypass (`caps only on some paths`) | **false negative** (was TN) |
| 205 | do a run 2 (a confirmed bypass on gauge-blind evidence) | true positive, run 2 running on `ms0604` |
| 212 | the hints-file cache drop counts as `caps only on some paths` | **false negative** (was TN) |
| 235 | amend the drain design (≥ 10 overwrite passes + a drain criterion) and rerun the cluster tier | weak true negative until the rerun on `ms0617` settles |
| 207 | one outcome per case; no run 2 for P3's bypass | true positive |
| 239 | cluster tier recorded as Partial | **weak true negative** (was TN) |
| 237 | inferred control step and concurrent Phase C accepted | true negative |
| 238 | the post-compaction `enableautocompaction` step is a general UCS lesson (now in `environment.md` §6) | true negative |

Each ruling is recorded under the Outcome-class line of the case's results file; per-tier verdicts are unchanged except
239's cluster tier (Partial). The 205 run 2 and 235 cluster rerun write outside the repo (`~/writeup-ext/out/o205/run2/`,
`~/writeup-ext/out/o235/*-r2.md`) and are filed when they finish.

**205 run 2 (filed 2026-12-03):** fresh session on `ms0604`, by hand, criteria and conclusion hashed before reading run 1;
agrees with run 1 on every criterion → true positive stands. It also measured the vector bypass on real heap (4.73 MB of
`float[]` at the 8 KiB threshold, gauge 0). Side finding for a possible upstream note: `MemtableIndexBytes` under-counts
every vector overwrite. Results §6 and `results/<stem>/run2/`.

**235 cluster attempt 2 (filed 2026-12-03):** the owner-ruled amendment AM8 (≥ 10 overwrite passes, drain check after each
pass; written after attempt 1's readings, frozen `a269c0da…` before attempt 2) ran on `ms0617`: every finite arm drained
(L3 left 0 by pass 6–8), Q flat across N = 5/25/50 to 0.006 % (N = 25 repeat within 0.009 %), off arm +94.5 MB (88 stranded
L3 sstables), floor F equal → cluster **Confirmed — does not cap** → **true negative** (was weak TN). Attempt 1's 7.8 %
spread was the early transient. Case file, results (§1.2, §4A, §5.3), `run1/cluster-attempt2/`, `harness/<stem>/attempt2/`.
