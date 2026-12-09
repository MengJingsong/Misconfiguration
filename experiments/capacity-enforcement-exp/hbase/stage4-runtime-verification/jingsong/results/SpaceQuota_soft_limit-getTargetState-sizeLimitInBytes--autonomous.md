# SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous — stage-4 results  <!-- file: results/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous.md -->

> **Case:** [`SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous.md)
>
> **Status:** Done — run 1 at both tiers, self-check passed, no run 2. Unit **Confirmed — caps**, cluster **Confirmed — caps** (2026-12-09, node `pc82`).
>
> **Outcome class:** **true positive** — positive estimate; the quota refused Puts once `sum > L` and held the table at L + one batch (unit, 2/8/32 MiB) and L + 9.3–11.6 MB (cluster, 32/128/512 MiB, 5 s chores) while the no-quota control ran on to 657 MB.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 and A5. "§9b–§9e" means B2a–B2e or B3a–B3e, and
> the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`. Harness:
[`../harness/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous/`](../harness/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous/).
Raw excerpts: `SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous/run1/` (`unit/`, `cluster/`, `prefreeze-instcheck/`).
Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
Node: [`../environment.md`](../environment.md). Clocks: session node `pc63` EST; node `pc82` shells MST = EST − 2 h; HBase,
surefire and Master logs UTC = EST + 5 h (node and JVM zone `Etc/UTC`, checked by the `LOGCLOCK` lines); writer and sampler times
are Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `171a84d3d`; repository HEAD `9f84255e6` at the start, `38179c966` at the freeze, `e021f31c8` at filing (the case file and `systems/hbase/source` unchanged between them). sha256 as filed: `29ac8a692b14497a545acc5f2d5c23439f91b9bc8ad528f2a4ac195c7775d8da`. After the audit's amendments A1–A5 the whole-file sha256 is **`f650be2138e16468f313f8c93348886f40bce4849a3e09f220087d93115334a2`**, frozen **2026-12-08 23:36:59 EST** (04:36:59 UTC) before any run-1 reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Before the freeze only checks ran: the unit `precheck` (test-compile, BUILD SUCCESS), the cluster `precheck` (distribution copy and conf, no daemon) and the two pre-freeze `instcheck` runs required by the analysis-script freeze (unit: L = 1 MiB sync/free, a 4-batch control; cluster: fast L = 8 MiB, 4-batch control, default chores L = 8 MiB; `run1/prefreeze-instcheck/`). None of their values is a run-1 value; no band was set or changed after them. Section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous/`](../harness/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous/): `TestSpaceQuotaCapS4.java` and `unit-run.sh` (B2 as amended A1–A3), `writer.rb` (the filed B3c writer, byte-identical), `cluster-run.sh` (B3 as amended A4–A5), `chain.sh` (unit, then cluster), `analyze.py` (the frozen bands of A3 and A5), `known-answer/` (inputs, generators, expected and actual outputs), `amend.py` (writes A1–A5 into the case copy), `measure-lib.version`. sha256 at the freeze: `run1/FREEZE.txt`. Nothing changed after the freeze. Uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): mini cluster (1 master, 1 RegionServer, MiniDFS, all quota chores 1 s, `blockingStoreFiles` 1000); `NO_INSERTS` table space quota at L ∈ {2, 8, 32} MiB in sync mode, L = 8 MiB free-running; no-quota control (48 batches); one batch = 10 × 102,400 B + flush; Step 0 = `TestTableQuotaViolationStore#testTargetViolationState`. Cluster (B3): HBase 2.6.7 standalone on the local file system, 2 GiB heap; fast profile (report/observer/refresher 5 s) with `LIMIT` ∈ {32M, 128M, 512M} and a no-quota control (160 batches); default profile (60 s chores) with L = 128M; the filed writer: 40 × 102,400 B + flush every 4 s (≈ 1.02 MB/s). |
| **Audit bottom line** | **Ready after amendments** (A1–A5), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the table's HFile bytes on disk (`sum` = Σ `StoreFileReader.length()` of the region's HFiles plus snapshot sizes, `TableQuotaSnapshotStore.java:98-103`, `StoreUtils.java:191-194`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | The limit has no default (no quota = no limit); the no-quota run is the "default" arm. Unit 2 / 8 / 32 MiB, cluster 32 / 128 / 512 MiB (16× each), plus the lag knob (chore periods: 1 s unit free-running, 5 s vs 60 s cluster). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Next to the operand (Master snapshot / JMX) the file measures the RS store sizes and a MiniDFS walk (unit) and `find` file sizes of the table directory (cluster); WALs, archive, `.crc`, memstore are named as outside the operand (A4). |
| A. Core question | usage driven to the limit and past it | Met | Unit 48 batches ≈ 49.5 MB > 33 needed at 32 MiB; cluster 200 batches ≈ 820 MB ≫ 512 MiB + overshoot; controls 48 / 160 batches pass every L. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | k = 3 / 9 / 33, (L, L + b], (L, L + 25 MB], ≤ 345 MB are exact; "clearly larger", "≈ 48·b", "about the same", "IN_VIOLATION within ≤ 10 s" and "USAGE ≈ du within 1 %" needed a number, an instrument or a recorded-only status. **Amended** (A3, A5). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no Partial/Invalid mapping; B2g has no "control stops early" row and no "rejected without quota text" row. **Amended** (A3, A5 verdict words). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | U_final follows L (k = 3/9/33; cluster bound per L); disallow evidence is the client's `SpaceLimitingException` / `NO_INSERTS` text, and (A5) the Master's per-chore decision lines with the region sums the check added. |
| B. Logic | alternative explanations and their controls | Partly → Met | No-quota controls, exception text, one region and raised `blockingStoreFiles` are there; but B2h's "no splits (10 GB max file size)" does not hold for the default `SteppingSplitPolicy` (first split at 256 MiB), and compactions would rewrite files. **Amended** (A2). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 (mechanism) and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed runbook uses `mvn install` / a full build and assembly (would overwrite the shared `~/.m2`), and a `LargeTests` class with the default surefire groups (skipped); the JMX attribute name is `tag.tableSpaceQuotaOverview`. **Amended** (A1, A4). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Sync-wait failure handling, the post-writer wait in the default-chore run (60 s is shorter than report + observer = 120 s), the 5 s `list_quota_snapshots` sampler (a shell start takes several seconds), `ulimit -n` for ~160 HFiles. **Amended** (A2 (3), A4). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 and the built distribution on `pc82`; test class, writer and sampler are written in step 1 (harness). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met (after A2) | Unit ≤ 50 MB per table, ~8 min (LargeTests 13-min class limit); cluster ≤ 820 MB + WAL per table, ≈ 45 min; 655 GB free; 2 GiB heap. A split at 256 MiB would have broken the 512 MiB arm and the control (A2). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `TableQuotaSnapshotStore.java:97,105-107`, `QuotaObserverChore.java:58-62,316-350` (snapshot written on every change, `SpaceQuotaSnapshot.equals` includes usage, `SpaceQuotaSnapshot.java:168-171`), `HRegion.java:3022-3030`, `HStore.java:1286-1321,1856-1860`, `StoreUtils.java:191-195`, `FileSystemUtilizationChore.java:44-50,108-125`, `RegionSizeReportingChore.java:45-49`, `SpaceQuotaRefresherChore.java:48-52`, `HMaster.java:1299-1305`, `RSRpcServices.java:688,3089`, `NoInsertsViolationPolicyEnforcement.java:45-51`, `SpaceLimitingException.java` (message `<policy> Puts are disallowed …`), `RawAsyncHBaseAdmin.java:4108-4128` (`getCurrentSpaceQuotaSnapshot` = Master `GetQuotaStates`), `quotas.rb:386-398`, `TestTableQuotaViolationStore.java:101-145`, `HBaseJupiterExtension.java:85-87`, `pom.xml:718-719,728,739,4849-4858`, `FixedFileTrailer.java:159`. All as cited. |


**Retained copies and noise counted before the freeze (A3, A5).** The operand is exactly the HFile file lengths plus snapshot sizes
(0 here). Each flushed file holds the cells (value + ~40 B of key, lengths, tags length and mvcc), one 33 B header and 4 B per
16 KiB of checksums per data block, the root index, a ROW bloom chunk, file info and the 4,096 B v3 trailer: ≈ 0.6 % over the value
bytes, banded as b ∈ [1,024,000, 1,048,576) (unit) and [4,096,000, 4 MiB) (cluster). A flush adds its file at once and the FS chore
resets the absolute value, so a chore racing a flush double-counts one file until its next run: the unit sync wait waits for
equality and the final readings come ≥ 5 s (unit) / 60 s and 150 s (cluster) after the last flush. Outside the operand and outside
the measured data bytes: WALs/oldWALs, `.crc` sidecars (none were written), `.tmp` flush output, memstore (empty after each flush),
`archive/` (no compactions; dropped tables move there), other tables. No heap quantity is banded, so no warm-up arm is needed; the
instruments are file lengths (exact bytes), the Master snapshot / JMX tag (exact bytes, JMX cached ≤ 10 s, read after ≥ 60 s quiet)
and Master log lines (ms, UTC).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths, per-case source copy, no `install`; keep `@Tag(LargeTests)` and run with `-PrunLargeTests`; Step 0 command; optional step 4 (3000 ms chores) not run | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; the default surefire groups skip LargeTests even with `-Dtest`; MediumTests would hit the 6-min class limit; step 4 is optional and batch-quantised |
| R2 (A2) | Tables with compactions disabled and `DisabledRegionSplitPolicy`; sync-wait timeout recorded, not thrown | Applied 2026-12-08 | B2h's "no splits" fails at 256 MiB (512 MiB arm, 655 MB control); compactions would rewrite the batch files and blur b |
| R3 (A3) | Byte sources counted; exact bands U1–U6, F1–F3, C1–C2, S0; verdict words for B2g | Applied 2026-12-08 | Group B; last-batch lesson (count every copy); order-3 lesson (band only what the claim needs) |
| R4 (A4) | Distribution copy, `ulimit -n 65536`, log4j DEBUG/TRACE for the decision and enforcement, writer parsed on printed lines only, JMX `tag.tableSpaceQuotaOverview` every 2 s instead of a 5 s shell sampler, 150 s wait in the default-chore run | Applied 2026-12-08 | Runnable as written; o15 lessons (shell echo, JMX tag name); last report needs up to 120 s with 60 s chores |
| R5 (A5) | Exact bands K1–K5, KC1–KC2, KD1–KD5; "clearly larger" = > 2×; "IN_VIOLATION ≤ 10 s" and the last-accepted-batch table recorded only; verdict words for B3g | Applied 2026-12-08 | Group B; side observations must not make a tier Partial (orders 26–30) |
| R6 | The filed build steps (`mvn install`, `assembly:single`) should not be part of a design run on shared nodes; B2g should carry a "control stops early" row and a "rejected without quota text" row | Left for stage 3 | Runbook hygiene; covered here by A1, A3 |
| R7 | Bypass paths named in A3 step 6 (memstore data, deletes under NO_INSERTS, compactions, the < 95 % limbo rule, region moves) are not exercised by this design | Left for stage 3 | Not needed for the verdict; candidates for a bypass test (the memstore path was measured in the sibling case o15) |

**Agreement criteria:** not filled (no run 2, §5.2).

### 1.2 Analysis scripts at freeze

The only script that turns raw output into band readings is `harness/analyze.py`; the shell scripts only collect (they print raw
`READ`/`JMX`/`LOGCLOCK` lines and the writer's own lines). It was tested before the freeze on hand-made known-answer inputs for
every verdict branch it can produce (pass, fail, malformed/marker lines, missing or NA samples), and end to end on a real small
pre-freeze instcheck run of each tier that exercised every band once (`run1/prefreeze-instcheck/`); each band was checked by hand
against where HBase writes the value (Master snapshot / store sizes / MiniDFS lengths in the unit tier; `find` sizes, Master JMX tag,
Master log DEBUG/TRACE lines and the writer's epoch lines in the cluster tier; the log clock is UTC: `LOGCLOCK` lines).

| File | sha256 at freeze | Known-answer inputs (harness/known-answer/) | Expected | Actual |
|---|---|---|---|---|
| `analyze.py` | `0bdd9d92b609515efc359bd08b2d13c9256db9c09abe9a268476c570f633e7e0` | `unit-pass/` | all bands PASS | `UNIT ALL BANDS PASS failed=[]` |
| | | `unit-fail/` | S0; U1,U2,U6 sync8m; U4 sync32m; F2 free8m; C1,C2 none fail | exactly these (`unit-fail/actual-output.txt`) |
| | | `unit-malformed/` (garbage CSV line, echoed source line with `REJ`/`NO_INSERTS`, NA snapshot `-,-,-`, missing arm, missing step-0 log) | S0; U3,U4 sync2m; U* sync32m fail; no crash; garbage line reported and ignored | exactly these |
| | | `cluster-pass/` | all bands PASS | `CLUSTER ALL BANDS PASS failed=[]` |
| | | `cluster-fail/` | K1 qt32m; K2,K5 qt128m; K1–K5 qt512m; KC1,KC2; KD1,KD2,KD5 | exactly these |
| | | `cluster-malformed/` (JMX `NA`, missing writer csv, empty default Master log, echoed writer source line containing `REJECTED`, garbage Master line) | K3 qt32m; K1* qt512m; KD4,KD5 qt128d fail; no crash | exactly these |
| | | real pre-freeze instcheck, unit (S4_MODE=instcheck: sync L = 1 MiB, free L = 1 MiB, control 4 batches; step 0) | every band evaluated on real output; values plausible by hand (b = 1,030,245 B; k = 2 = ⌊1 MiB/b⌋+1) | `UNIT ALL BANDS PASS` (`run1/prefreeze-instcheck/unit/analyze-unit.txt`) |
| | | real pre-freeze instcheck, cluster (fast L = 8 MiB, control 4 batches, default chores L = 8 MiB) | every band evaluated on real output; values checked by hand against the raw lines | `CLUSTER ALL BANDS PASS` (`run1/prefreeze-instcheck/cluster/analyze-cluster.txt`) |
| `known-answer/make_unit_ka.py`, `make_cluster_ka.py` (generators of the inputs above) | `b3c4986ce09c179a55e2f8c9c6c24652dcf51d71e8b282d2dcbf0a2f57ac03ff`, `161c857333d27b888d04116be08943aa21c6880fe334c1e5ca7b5e90fdf01b60` | — | — | — |

Collection scripts at freeze (sha256): `unit-run.sh` `b3e9b37b0fbd9ac28136bdedcf8c08daec0fedf14cd951ff3579b4f721be1bff`,
`cluster-run.sh` `9f4f86e921b565433679fe8be321f549c35448bb66da072b1b2ababae0f3250b`, `chain.sh`
`0d0a1763ada3ad2ce36b8703057c0e47914fd393b8cc6c0f0c8ce90bb12e2501`, `writer.rb` `ee51b8e11d94d8aa304c9b730ceb07f13ba511a734b4953c47a676b6d37efdd4`
(byte-identical to B3c), `TestSpaceQuotaCapS4.java` `61fea83349fd165cda8f03685eabbe8d03e293da54c60ef310311c718599b20b`.
measure-lib `jvm.py version` at freeze: `harness/measure-lib.version` (`jvm.py` `7905186297cf…`); functions used: `wait-exit`
(the standalone master JVM after `stop-hbase.sh`) and `leftovers --ports` (end-of-run check). The library has no file-size or
quota-operand reading, so the disk instruments are this harness's own `find`/MiniDFS/JMX readings (resolution: exact bytes).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 23:07 – 2026-12-09 00:36 EST (run 1: 2026-12-09 04:37–05:31 UTC). |
| Node (CloudLab name and type) | `pc82` (`node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o63 throughout (`jingsong-hbase-s4 o63 …`, checked by every script). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic`; system time zone `Etc/UTC` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for tests and daemons; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc82:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`, vendored in `5000c6496`); only `TestSpaceQuotaCapS4.java` added (`git status`: one untracked file) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (node build 2026-12-08) at `$B/cluster/hbase-2.6.7`; `HBase 2.6.7` |
| Case-file commit / harness commit | case file `171a84d3d`; harness uncommitted at run time (sha256 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m` (max heap 2,051,014,656 B, `ENV` line), `-PrunLargeTests`. Cluster: standalone master JVM `-Xmx2g -XX:+UseConcMarkSweepGC` (`MaxHeapSize=2147483648`), open-files limit 65,536 |
| Storage for node data | `/mydata` (local LVM, 753 GB, 655 GB free); MiniDFS under `$B/src/hbase-server/target/test-data`; cluster `hbase.rootdir=file://$B/cluster/run/root` |
| Full logs (path, outside the repo) | `pc82:/mydata/jingsong-s4-hbase/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes-run1/` (`unit/{precheck,instcheck,run}/`, `cluster/{precheck,instcheck,run}/` with `out/`, `logs-fast/`, `logs/`), trimmed after the run to 12 MB (sources, distribution copy, data roots and `target/` removed; logs, conf, harness and readings kept) |

`$B` = `/mydata/jingsong-s4-hbase/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes-run1`. measure-lib: `jvm.py`
`7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`).

## 3. Runbook defects

None. Every step ran as amended at the freeze (A1–A5); no tier was restarted and nothing was amended after the freeze.

## 4. Run 1

**Scope:** both tiers as amended. Unit: Step 0; sync arms L = 2, 8, 32 MiB; free-running L = 8 MiB; no-quota control (48 batches);
the optional 3000 ms rerun not run (A1). Cluster: fast profile (5 s chores) L = 32M, 128M, 512M and the no-quota control (160
batches); default profile (60 s chores) L = 128M. Run as one chain (`chain.sh`): unit 04:37:00–04:46:13 UTC, cluster
04:46:13–05:31:28 UTC. **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-run.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-lines.txt`; bands by the frozen `analyze.py`, `run1/unit/analyze-unit.txt`; surefire Step 0
`Tests run: 1, Failures: 0, Errors: 0, Skipped: 0`, class `Tests run: 5, Failures: 0, Errors: 0, Skipped: 0` in 498.6 s,
`run1/unit/mvn-summary.txt`; JDK `1.8.0_514`, fork max heap 2,051,014,656 B, MiniDFS, chores 1 s, `blockingStoreFiles` 1000 —
`ENV` line)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| S0 Step 0 `testTargetViolationState` (equality = observance, +1 KiB = violation) | pass (1/0/0/0) | `mvn-summary.txt`, `TEST-…TestTableQuotaViolationStore.xml` |
| Flushed HFile bytes per batch b | 1,030,245 B for every batch of every table (one 1,030,255 B file in sync32m); value bytes + 6,245 B (0.61 %); in [1,024,000, 1 MiB) | `unit-lines.txt` (`CSV` hfileBytes increments), `analyze-unit.txt` (`REC … per-batch b`) |
| sync2m (L = 2,097,152) U1–U6 | batches 1–3 accepted; synced usage 1,030,245 / 2,060,490 (inViolation false) / 3,090,735 (true); batch 4 rejected: `RetriesExhaustedWithDetailsException: Failed 10 actions: NO_INSERTS Puts are disallowed due to a space quota.`; U_final = 3,090,735 = L + 993,583 (≤ b_last 1,030,245); FS walk 3,090,735 B, 3 files; k = 3 | `unit-lines.txt` (`CSV sync2m`, `REJ sync2m`, `FINAL sync2m`) |
| sync8m (L = 8,388,608) U1–U6 | batches 1–9 accepted; usage == hfileBytes on all 9 rows; inViolation false through 8,241,960, true at 9,272,205; batch 10 rejected (same text); U_final = 9,272,205 = L + 883,597; FS walk equal, 9 files; k = 9 | `CSV/REJ/FINAL sync8m` |
| sync32m (L = 33,554,432) U1–U6 | batches 1–33 accepted; inViolation false through 32,967,850, true at 33,998,105; batch 34 rejected (same text); U_final = 33,998,105 = L + 443,673 (U_final/L = 1.0132); FS walk equal, 33 files; k = 33 | `CSV/REJ/FINAL sync32m` |
| Sync waits (U4) | every synced row reached usage == hfileBytes in 2–1,023 ms; no timeout | `unit-lines.txt` (`syncWaitMs`) |
| free8m (L = 8 MiB, 1 s sleep, no wait) F1–F3 | batches 1–10 accepted (≈ 2.15 s per batch); batch 11 rejected with the quota text 2.2 s after the first row showing usage > L (batch 9); U_final = 10,302,450 = L + 1,913,842 = 1.86·b (bound 6·b = 6,181,470 over L); overshoot ≥ sync8m's 883,597 | `CSV/REJ/FINAL free8m` |
| none (no quota) C1–C2 | all 48 batches accepted, no rejection; hfileBytes = FS walk = 49,451,930 B (47.16 MiB) ≥ 48 × 1,024,000 and above every L | `CSV none`, `FINAL none` |
| All frozen unit bands | `UNIT ALL BANDS PASS failed=[]` | `analyze-unit.txt` |


**Cluster tier** (standalone HBase 2.6.7, 2 GiB heap, `file://` root; writer = the filed `writer.rb`, 40 × 102,400 B + flush per
batch, one batch every ≈ 4.1 s ≈ 1.0 MB/s; U_final = data bytes under `<table>/<region>/f/` after the 60 s (150 s) quiet wait
and a final `flush`; bands by the frozen `analyze.py`, `run1/cluster/analyze-cluster.txt`; Master decisions from the TRACE
lines in `run1/cluster/master-{fast,default}-quota-decisions.txt`, extracted unchanged from the full Master logs. Times UTC.)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| L = 32 MiB (33,554,432) | A: fast profile (5 s chores), `qt32m` | K1 rejection | batches 1–11 `ok` (04:47:51–04:48:47); batch 12 `REJECTED … RetriesExhaustedWithDetailsException: Failed 40 actions: NO_INSERTS Puts are disallowed due to a space quota.` at 04:48:50.4 | `w-qt32m.csv`, `cluster-run-run.log` |
| L = 32 MiB | A | K2 U_final | 45,169,078 B in 11 HFiles = L + 11,614,646 (bound L + 25,000,000 = 58,554,432); `.crc` files 0, table dir incl. everything 45,169,581 B | `cluster-run-run.log` (`READ final qt32m`), `files-qt32m-final.txt`, `du-qt32m.csv` |
| L = 32 MiB | A | K3 Master usage | JMX `{table=qt32m, usage=45169078, limit=33554432}` = U_final; `list_quota_snapshots`: `qt32m 45169078 33554432 true NO_INSERTS` | `cluster-run-run.log` (`JMX final qt32m`), `shell-final-qt32m.out` |
| L = 32 MiB | A | K4 decisions | 30 `Processing qt32m` chores, 23 with target `inViolation=true`, 0 where it differs from (region sum > L); first in violation 04:48:47.781 with region sum 41,062,798 | `master-fast-quota-decisions.txt`, `analyze-cluster.txt` |
| L = 32 MiB | A | K5 enforcement time | `qt32m moved into violation` 04:48:47.785; RS `Enabling violation policy enforcement` 04:48:48.237 (+0.45 s); last `ok` 1.24 s *before* the decision (bound: decision + 12 s) | `master-fast-quota-decisions.txt`, `w-qt32m.csv` |
| L = 32 MiB | A | recorded | last accepted batch 11 (B3f: about 9–14); first du sample with data > L 04:48:39.5 (36,956,518 B, batch 9), decision 8.3 s later (B3f: ≤ 10 s); WALs 45,093,462 B | `du-qt32m.csv`, `analyze-cluster.txt` (`REC`) |
| L = 128 MiB (134,217,728) | B: fast, `qt128m` | K1 | batches 1–35 `ok`; batch 36 `REJECTED` with the same `NO_INSERTS` text at 04:54:17.3 | `w-qt128m.csv` |
| L = 128 MiB | B | K2 | 143,719,953 B in 35 HFiles = L + 9,502,225 (bound 159,217,728) | `READ final qt128m`, `files-qt128m-final.txt` |
| L = 128 MiB | B | K3 | JMX usage 143,719,953 = U_final; snapshot `true NO_INSERTS` | `JMX final qt128m`, `shell-final-qt128m.out` |
| L = 128 MiB | B | K4 | 49 chores, 23 in violation, 0 inconsistent; first in violation 04:54:12.778, region sum 135,507,313 | `master-fast-quota-decisions.txt` |
| L = 128 MiB | B | K5 | decision 04:54:12.781; RS enforcement 04:54:13.243 (+0.46 s); last `ok` decision + 0.74 s | `master-fast-quota-decisions.txt`, `w-qt128m.csv` |
| L = 128 MiB | B | recorded | last accepted batch 35 (B3f: 33–38); first du sample > L 04:54:05.5 (135,507,313 B, batch 33), decision 7.3 s later | `du-qt128m.csv` |
| L = 512 MiB (536,870,912) | C: fast, `qt512m` | K1 | batches 1–133 `ok`; batch 134 `REJECTED` with the `NO_INSERTS` text at 05:06:16.8 | `w-qt512m.csv` |
| L = 512 MiB | C | K2 | 546,142,093 B in 133 HFiles = L + 9,271,181 (bound 561,870,912) | `READ final qt512m`, `files-qt512m-final.txt` |
| L = 512 MiB | C | K3 | JMX usage 546,142,093 = U_final; snapshot `true NO_INSERTS` | `JMX final qt512m`, `shell-final-qt512m.out` |
| L = 512 MiB | C | K4 | 128 chores, 23 in violation, 0 inconsistent; first in violation 05:06:12.868, region sum 537,929,374 | `master-fast-quota-decisions.txt` |
| L = 512 MiB | C | K5 | decision 05:06:12.871; RS enforcement 05:06:13.234 (+0.36 s); last `ok` decision + 0.09 s | `master-fast-quota-decisions.txt`, `w-qt512m.csv` |
| L = 512 MiB | C | recorded | last accepted batch 133 (B3f: 129–134); first du sample > L 05:06:06.5 (batch 132), decision 6.3 s later; WALs up to 327,872,287 B, oldWALs 479,488,622 B (outside the quota) | `du-qt512m.csv` |
| none | control: fast, `qtnone` | KC1–KC2 | all 160 batches `ok` (05:08:22–05:19:17), no `REJECTED`; U_final 657,013,808 B in 160 HFiles ≥ 655,360,000; no snapshot for the table (`0 row(s)`) | `w-qtnone.csv`, `READ final qtnone`, `shell-final-qtnone.out` |
| L = 128 MiB | B′: default profile (60 s chores, FS chore 300 s), `qt128d` after a restart | KD1 | batches 1–69 `ok`; batch 70 `REJECTED` with the `NO_INSERTS` text at 05:27:56.8 | `w-qt128d.csv` |
| L = 128 MiB | B′ | KD2 | 283,335,066 B in 69 HFiles = L + 149,117,338 (111 % of L; bound 345,000,000) | `READ final qt128d`, `files-qt128d-final.txt` |
| L = 128 MiB | B′ | KD3 | overshoot 149,117,338 = 15.7 × `qt128m`'s 9,502,225 (band: > 2×) | `analyze-cluster.txt` |
| L = 128 MiB | B′ | KD4 | 7 chores (one a minute), 5 in violation, 0 inconsistent; the 05:26:00 chore used a region sum of 114,975,834 (< L) although the data had passed L at 05:25:29; first in violation 05:27:00.187 with region sum 176,570,511 | `master-default-quota-decisions.txt` |
| L = 128 MiB | B′ | KD5 | decision 05:27:00.190; RS enforcement 05:27:54.955 (+54.8 s); last `ok` decision + 52.8 s (bound decision + 122 s) | `master-default-quota-decisions.txt`, `w-qt128d.csv` |
| L = 128 MiB | B′ | recorded | JMX usage 283,335,066 = U_final; first du sample > L 05:25:29.3 (batch 33), decision 90.9 s and enforcement 145.6 s later; 36 batches (≈ 147 MB) accepted after the crossing | `jmx-qt128d.log`, `du-qt128d.csv`, `analyze-cluster.txt` (`REC`) |
| all | — | all frozen cluster bands | `CLUSTER ALL BANDS PASS failed=[]`; `df` used 65.39 → 67.53 GB of 753 GB (disk never near full); open files ≤ 1,007 (limit 65,536) | `analyze-cluster.txt`, `cluster-run-run.log` |

### 4.2 Conclusion and logic

**Unit tier.**

1. **Validity** — valid. Step 0 passed [observed: `run1/unit/mvn-summary.txt`]. The §9b hold-fixed settings: one RegionServer,
   all quota chores 1 s, compactions off and `DisabledRegionSplitPolicy` (A2), `blockingStoreFiles` 1000, fork heap 2,051,014,656 B
   [observed: `run1/unit/unit-lines.txt`, `ENV` line]. Every arm with a quota reached its limit and was refused; the control wrote
   49,451,930 B with no refusal, far above every L [observed: `unit-lines.txt`, `FINAL` lines].
2. **Readings** — no gap or outlier: b = 1,030,245 B for every batch (one 1,030,255 B file), every synced row reached
   usage == hfileBytes within 1,023 ms, FS walk == hfileBytes on every arm [observed: `unit-lines.txt`, `analyze-unit.txt`].
3. **Matched row** — B2g rows 1–3: "`inViolation` flips exactly when `usage > L`, the next Put is rejected with NO_INSERTS, and
   U_final lies in (L, L+b] for all three L" — U1–U3, U6 pass, U_final − L = 993,583 / 883,597 / 443,673 ≤ b; "U_final scales with
   L, roughly 3 / 9 / 33 batches" — k = 3 / 9 / 33; "No-quota control reaches ≈ 48·b with no rejection" — C1, C2
   [observed: `analyze-unit.txt`].
4. **Excluded rows** — row 4 (Puts succeed > 30 s after violation): every sync arm rejected the batch right after the first
   in-violation row [observed: `unit-lines.txt`, `REJ` lines]; row 5 (inViolation false with usage > L): U3 holds on every row;
   row 6 (usage ≠ hfileBytes): U4, U5 hold; row 7 (free overshoot > L + 6·b, or not larger than sync): free8m overshoot
   1,913,842 = 1.86·b, ≥ sync8m's 883,597 (F2, F3); row 8 (rejection with usage ≤ L): every rejection follows usage > L
   [observed: `analyze-unit.txt`]. No Refuted condition is met.
5. **Observed vs. inferred** — the conclusion rests on observed readings only; the one inference is that the rejection comes from
   the traced check (`TableQuotaSnapshotStore.getTargetState`, `sum <= sizeLimitInBytes`) [inferred: the snapshot's inViolation
   equals (usage > L) on every row, and the client text names `NoInsertsViolationPolicyEnforcement`].
6. **Deviations and gaps** — A1's optional 3000 ms rerun not run (the lag dependence is tested by the cluster's default profile);
   memstore, delete, compaction and region-move paths are not exercised (R7).
7. **Core question** — usage followed the constraint: the Master's `sum` equalled the HFile bytes on disk and the target state
   flipped exactly at `sum > L` (parts 2, 3); the constraint caps usage at one batch over L, the cap follows L (3 / 9 / 33
   batches) and vanishes without the quota (parts 3, 4).

**Conclusion (unit, one line):** B2g rows 1–3 — **confirmed** (Confirmed — caps).

**Cluster tier.**

1. **Validity** — valid. The fast-profile and default-profile chore settings and the 2 GiB heap were in force
   [observed: `run1/cluster/cluster-run-run.log`, the profile and `MaxHeapSize` lines; `master-default-quota-decisions.txt`, one
   chore a minute]; every quota table reached its limit and was refused, and the control wrote 657,013,808 B (≥ every L) without a
   refusal [observed: `w-*.csv`, `analyze-cluster.txt`]; disk use stayed below 9 % [observed: `du-*.csv`, `df_used`].
2. **Readings** — nothing contradicts: Master usage (JMX and `list_quota_snapshots`) equals the on-disk data bytes exactly at the
   end of every arm [observed: `cluster-run-run.log`, `shell-final-*.out`]. Two side observations: `qt32m moved into violation` is
   logged again at each usage change (7 lines for 3 tables), and the JMX overview keeps listing `qt32m`, `qt128m`, `qt512m` after
   their quotas were removed and the tables dropped, until the restart [observed: `master-fast-quota-decisions.txt`,
   `cluster-run-run.log` `JMX final qtnone`]; the analysis read each table's own entry, so neither touches a band.
3. **Matched row** — B3g row 1: "Writer rejected with NO_INSERTS, U_final ∈ (L, L+25 MB] for all three L, and the control reaches
   ≈ 660 MB" — K1, K2 (overshoot 11.6 / 9.5 / 9.3 MB), KC1, KC2 (657.0 MB); row 2: "U_final tracks L (≈ 34–58 / 134–160 /
   537–562 MB)" — 45.2 / 143.7 / 546.1 MB; row 3: "Overshoot under the default profile ≫ the fast profile at the same L" —
   149.1 MB vs 9.5 MB (KD3, 15.7×) [observed: `analyze-cluster.txt`].
4. **Excluded rows** — row 4 (IN_VIOLATION but writes succeed > 2 refresher periods): K5/KD5 hold, the last `ok` came ≤ 0.74 s
   (fast) and 52.8 s (default) after the decision; row 5 (USAGE > LIMIT but not in violation > 2 observer periods): K4/KD4 hold
   with 0 inconsistent decisions; row 6 (U_final > L + 25 MB with rejection): K2 holds; row 7 (USAGE ≠ du > 5 %): K3, equal to the
   byte; row 8 (control stops early): KC1 holds [observed: `analyze-cluster.txt`, `master-*-quota-decisions.txt`]. No Refuted
   condition is met.
5. **Observed vs. inferred** — inferred: that the default-profile overshoot comes from the chore lag rather than another cause
   [inferred: same writer, same L; the Master used a stale 114,975,834 B report at 05:26:00 and decided at 05:27:00, and the RS
   enforced 54.8 s later — the three 60 s chores in series, as traced in A3 step 6].
6. **Deviations and gaps** — none against the frozen runbook; the B3f "IN_VIOLATION ≤ 10 s" and last-batch ranges were recorded
   only (A5) and both held (6.3–8.3 s; batches 11 / 35 / 133). The same bypass paths as the unit tier are not exercised.
7. **Core question** — usage followed the constraint: the Master's usage equalled the table's HFile bytes and each decision
   followed `sum > L` (parts 2, 4); the constraint caps usage: Puts were refused with `NO_INSERTS` within one refresher period of
   the decision, U_final stayed within 9–12 MB of L at every L with 5 s chores and moved with L, and the unbounded control and the
   lag-driven default overshoot (149 MB, 111 % of L) show that the cap is soft by write rate × chore lag, as B1 states (parts 3, 5).

**Conclusion (cluster, one line):** B3g rows 1–3 — **confirmed** (Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/mvn-summary.txt` (Step 0 1/0/0/0, class 5/0/0/0), the `FINAL none` line (49,451,930 B), `READ final qtnone` (657,013,808 B, 160 files) and `w-qtnone.csv` (160 `ok`). |
| 2. Readings | yes | Re-read the `READ final` and `JMX final` lines of `cluster-run-run.log` and `shell-final-*.out`: usage = data bytes for all four quota tables. The repeated "moved into violation" and stale JMX entries re-checked in `master-fast-quota-decisions.txt` and the `JMX final qtnone` line. |
| 3. Matched row | yes | Recomputed overshoots from the `READ final` lines: 45,169,078 − 33,554,432 = 11,614,646; 143,719,953 − 134,217,728 = 9,502,225; 546,142,093 − 536,870,912 = 9,271,181; 283,335,066 − 134,217,728 = 149,117,338. Unit `FINAL` lines re-read (k = 3 / 9 / 33). |
| 4. Excluded rows | yes | K4 recounted independently of `analyze.py` from `master-{fast,default}-quota-decisions.txt` (30 / 49 / 128 / 7 chores, 0 inconsistent, same first in-violation times and sums). A first extract cut at 600 characters dropped table entries from long "Using N reports" lines and gave 23 false mismatches for `qt128m`; the extract was redone uncut (the full Master logs were never cut) and the recount agrees. K5 times re-read from the writer CSVs and the `moved into violation` / `Enabling` lines. |
| 5. Observed vs. inferred | yes | The one inferred step (lag drives the default overshoot) is supported by observed chore times (05:25:00, 05:26:00 stale report, 05:27:00 decision, 05:27:54.955 enforcement) in `master-default-quota-decisions.txt`; the verdict does not depend on it beyond KD3, which is observed. |
| 6. Deviations and gaps | yes | No runbook defect; nothing amended after the freeze (`FREEZE.txt` hashes); gaps (bypass paths, 3000 ms rerun) do not touch a frozen band. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's three parts (refusal after `sum > L`; L < U_final ≤ L + R·T_lag + B; U_final moves with L and the control does not stop) each map to observed bands in both tiers. |

### 5.2 Run 2?

**No** — every part of §5.1 is settled from run 1's observed readings, all frozen bands pass in both tiers, and the result
confirms the case (no refutation, no bypass). Decided 2026-12-09 (00:34 EST).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested:** B1 — with `hbase.quota.enabled=true` and a table space quota `LIMIT = L`, `NO_INSERTS`: the Master's `sum`
crosses L and then Puts are refused with `SpaceLimitingException`; the table's HFile bytes stop at L < U_final ≤ L + R·T_lag + B;
U_final scales with L, and without a quota the same workload grows without that stop.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — caps (B2g rows 1–3; S0, U1–U6, F1–F3, C1–C2 pass) | caps | run 1 + self-check | 2026-12-09 |
| Cluster | Confirmed — caps (B3g rows 1–3; K1–K5 for 32/128/512 MiB, KC1–KC2, KD1–KD5 pass) | caps | run 1 + self-check | 2026-12-09 |

**Positive control:** n/a (positive-estimate file).

**Strict and lenient readings (owner rule 2026-12-09):** strict (literal frozen design) = lenient = **true positive**; no owner
call and no band or verdict-mapping change after any reading.

**Findings beyond the verdict.**
- With the shipped chore periods (60 s report/observer/refresher) a 128 MiB `NO_INSERTS` table quota was overshot by 149.1 MB
  (111 % of L) at ≈ 1.0 MB/s: the Master decided 90.9 s after the data passed L (one chore used a stale report) and the RS
  enforced 54.8 s after the decision, 145.6 s in all; with 5 s chores the overshoot was 9.3–11.6 MB at every L. The soft cap's
  slack is write rate × up to three chore periods, as in the sibling case `sizeLimit-getTargetState-sizeLimitInBytes`.
- The Master JMX `tag.tableSpaceQuotaOverview` kept listing tables whose quota had been removed and which had been dropped, until
  the Master restarted (also seen in the sibling case).
- `QuotaObserverChore` logs "moved into violation" at every usage change of a table already in violation, not only on the
  transition.

**Feedback filed:** section D of the case file ("Stage-4 feedback") filled in `case-amended.md` (2026-12-09); sections B2–B3
carry the dated amendments A1–A5. The coordinator commits both.
