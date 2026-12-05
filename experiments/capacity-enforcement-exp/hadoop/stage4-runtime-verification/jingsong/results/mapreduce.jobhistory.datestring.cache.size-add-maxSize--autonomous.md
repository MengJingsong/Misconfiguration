# mapreduce.jobhistory.datestring.cache.size-add-maxSize--autonomous — stage-4 results  <!-- file: results/mapreduce.jobhistory.datestring.cache.size-add-maxSize--autonomous.md -->

> **Case:** [`mapreduce.jobhistory.datestring.cache.size-add-maxSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.jobhistory.datestring.cache.size-add-maxSize--autonomous.md) (Jingsong's Hadoop queue, order 55; `HistoryFileManager.java:117`, `if (cache.size() > maxSize)` in `HistoryFileManager.SerialNumberIndex.add`)
>
> **Status:** verdict filed (2026-12-05): run 1 done at both tiers on 2026-12-03, evaluated and self-checked 2026-12-05; no run 2. Unit **Confirmed — caps** (row UV3); cluster **Confirmed — caps** (row K3; step 9 S1, self-eviction NPE confirmed)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3 and A6; "§9b–§9e" means B2a–B2e / B3a–B3e (amended by A1, A2, A4, A5); the feedback field is section D.

Written outside the repository by stage-4 workers for Jingsong (run 1 2026-12-03; evaluation, self-check and cleanup 2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o55/`: `run1/` holds the evaluations and the logs copied off the node (`run1/logs/`), `harness/` the
instruments, and the case file `mapreduce.jobhistory.datestring.cache.size-add-maxSize--autonomous.md` (same folder) carries the
dated amendments A1–A6 and section D. Amendment names A1–A6 are stage-4 amendments; "case A3.6" means item 6 of the case's own
section A3 (mechanism).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Not in the repository (repository HEAD `6eb1f3302`); the file stage 3 wrote had sha256 `f775fe5ad4d3ff7c89def46b1e310abef81f86eaf98e4908a191207cabc682c8` (copy `run1/case-as-filed.md`, identical to `case-stage3.md`). **Frozen version (after amendments A1–A6, 2026-12-03 12:40:14 MST = 14:40:14 EST, before any reading): sha256 `5a8dbbfdc0f2cc757f0820c735d464e3323d2a22430d44956e99f386af3990a4`** (read-only copy `run1/case-amended.FROZEN.md`). Section D was added after the run (2026-12-05), so the case file now differs from that copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f, B2g + A3): `fce4d3d0861e3b6d1248956f07a630f19b747c471c77d32769d216d54c3bae9f`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f, B3g + A6): `60593d9d7fe01a3c35522a143aa7770335302b322f60e236e3491d62f1de3e63`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestSerialNumberIndexCap.java` (B2c/B2d + A1/A2, md5 `8fe728ce`), `unit-run.sh` (B2e + A1, `f859bbef`), `cluster-run.sh` (B3a–B3e + A4/A5, `8d55b1b3`), `unit-eval.py` (`c52493e6`) and `cluster-eval.py` (`830a9c80` as written, `b083f0d8` after the 2026-12-05 parser fix, §4.2) (apply A3 and A6 mechanically; written during run 1, before the cluster readings existed for `cluster-eval.py`). Instrument checks before the readings: `unit-run.sh --compile-only` 12:41:43 MST `BUILD SUCCESS`; `bash -n` on both scripts; the A1 `t0` known-answer method (first in the unit JVM): 10,000 `new HashSet` → ΔHashSet = 10,000, one test ERROR line counted once by the appender; the `JVM` line (`maxHeap=1029177344`, PS Scavenge/PS MarkSweep, `1.8.0_514`). Cluster known answers: B0 "Found 0 directories to load", the printed `hdfs getconf` cap of every arm. |
| **Tiers and values** | Unit: test 1 N = 5000 serial dirs through `initExisting`, caps 1000 / 4999 / 5000 / 5001 / 200000; test 2 N = 250000 direct `add`, caps 25000 / 100000 / 200000 / 1000000; test 3 edge checks (cap 1000 self-eviction; cap 10, one key with 1000 dates). Cluster: pseudo-distributed on `pc72` (NN, DN, JHS `-Xmx1g`; RM + NM for step 9), N = 250000 empty serial directories `/o55/done/2026/12/03/000001…250000`; B0 (empty, cap 200000), caps 1000000 / 200000 / 100000 / 25000; step 9 `pi 2 10` at cap 25000 then 1000000. |
| **Audit bottom line** | **Ready after amendments** (A1–A6, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a byte size) | Met | A2/B1: JHS heap of `SerialNumberIndex` (`TreeMap<String, Set<String>>`); the operand is the key count, ≈ 270 B per key (derived layout: 40 + 24 + 32 + 16 + 48 + 80 + 32 = 272 B). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Unit 5 and 4 values incl. 200000; cluster 1000000 / 200000 / 100000 / 25000. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A5) | B2d's `MemoryMXBean` delta and B3d's `GC.heap_info`/OU in one daemon carry offsets of several MB, against a 6.8 MB prediction at cap 25000. A2/A5 use class-histogram live counts and `Total` bytes. |
| A. Core question | usage driven to the limit and past it | Met | N = 5000 against 1000–4999; N = 250000 against 25000–200000. |
| A. Core question | positive control (negative estimate) | n/a (estimate `positive`) | Cap 5001 / 200000 (test 1), 1000000 (test 2, cluster) are non-binding controls that the workload reaches N keys. |
| B. Logic | each step says what it establishes | Met | B2g, B3g, B2h, B3h. |
| B. Logic | prediction in numbers or a clear relation | Partly → Met (A3, A6) | Exact key counts and evictions kept; "≈", "± a few hundred", "roughly constant" made decidable; a 1 MiB (unit) / 2 MiB (daemon) instrument allowance added to the ±30 % heap band. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A3, A6) | Rows with order, verdict and effect; Invalid and catch-all rows; step 9 S1/S2/S2'/S3. |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met | Disallow: the "Dropping … from the SerialNumberIndex" ERROR line, counted exactly (unit appender, cluster grep). |
| B. Logic | alternative explanations and their controls | Met | B3h: same namespace per arm, JHS restart per cap, cleaner off, empty job-list cache (0.0 %), B0 baseline. |
| C. Specific | a human can follow it | Met | Estimate, B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A4) | `-am install` writes the shared `~/.m2`; surefire ignores `-DargLine`; `/tmp` is shared; `start-dfs.sh`/`start-yarn.sh` need SSH to localhost; MR env for `pi` missing. |
| C. Specific | values, workload, commands, observables, stop conditions exact | Partly → Met (A4, A5) | Reading point, sample count, arm order, timeouts, per-arm log handling. |
| D. Runnable | harness and prerequisites | Met | `pc72` = `node2.jason92-326665`: distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, 706 GB free on `/mydata`, 123 GiB available, no Java process, only ports 22/53/111/16505 listening; lock taken 12:35:52 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 68 MB in 1 GB; cluster 250000 inodes (~100 MB NN heap of 1 GB), ≤ 68 MB index in the 1 GB JHS, ~45 MB of eviction log per C25K start. |
| D. Runnable | load-bearing citations spot-checked | Met | `systems/hadoop/source` (`git status` clean): `HistoryFileManager.java:105-128` (check at **`:117`**, eviction `:118-123`, NPE site `:126-127`), `:546`, `:611-613`, `:784-809` (initExisting; the job-list-cache loop lists every serial dir), `:831-849`, `:439-461` (moveToDone, `Throwable` → `MOVE_FAILED`), `:974` (MOVE_FAILED jobs re-tried each scan), `JHAdminConfig.java:79-81`, `JobHistoryUtils.java:111, 384-399, 441-449, 465-506`, `mapred-default.xml:1933-1938`, `bin/mapred:77-78`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, `mvn -o test` in the module, surefire argLine property, run-folder test dir, `t0` instrument check | A1 (2026-12-03) | Shared `~/.m2` and `/tmp`; surefire ignores `-DargLine`. |
| 2 | In-process drop counter; class-histogram heap reading | A2 | Used-heap delta in one JVM carries several MB of offset. |
| 3 | Decidable unit items U1–U6 and rows UV0–UV5 | A3 | Every outcome needs a row; "≈" not decidable. |
| 4 | Distribution copy, `--daemon`, `ulimit -n`, MR env, arm order, timeouts | A4 | No SSH to localhost on the nodes. |
| 5 | Reading point and histogram measures; control lines | A5 | `GC.heap_info` includes garbage. |
| 6 | Decidable cluster items C1–C4, rows K0–K5, step-9 S1–S3 | A6 | As 3. |
| 7 | (stage 3) Say whether step 9 is optional; B3c calls it optional, B3e/B3g make it a step with rows | not applied (ran it) | Wording only. |
| 8 | (stage 3) Note that `initExisting` lists every serial directory for the job-list cache when the directories hold no `.jhist`, and walks a `LinkedList` by index (`:796-800`), so JHS start-up time grows with N | not applied | Affects run time only. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (unit 12:41:55–12:42:42 MST, cluster 12:44:05–13:52:29 MST); evaluation, self-check and cleanup 2026-12-05 by a second worker (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier, `mvn -B -o test` in the module, `~/.m2` 3.4.2); distribution `hadoop-3.4.2` built on the node 2026-11-24 (`compiled by 'jason92' on 2026-11-24T06:07Z`; cluster tier) |
| Local source copy | `copy-source.sh` → `$R/src` (`run1/logs/copy-source.log`) |
| Case-file version / harness | as filed `f775fe5a…` + A1–A6 (frozen `5a8dbbfd…`) / harness not committed (md5s in §1; `cluster-eval.py` parse fix in §4.2, now `b083f0d8`, original `830a9c80` kept as `run1/cluster-eval.orig.py`) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc72:/mydata/jingsong-s4/mapreduce.jobhistory.datestring.cache.size-add-maxSize-run1/logs/` (gzipped; bulk data deleted); copies of the small files and excerpts of the large JHS logs in `run1/logs/` |

## 3. Runbook defects

None. Both tiers ran as written in the amended file (A1–A6); no step was changed after the freeze and no tier was restarted.

## 4. Run 1

**Scope:** both tiers, all arms, step 9 included. The first worker ran the unit tier (`harness/unit-run.sh`, driver log
`run1/logs/unit/unit-driver.log`) and then the whole cluster tier (`harness/cluster-run.sh`, command log
`run1/logs/cluster-driver.log`) on 2026-12-03 and was stopped by an API usage limit while writing this file; the readings it left on
the node are complete (every arm, both step-9 arms, teardown logged `cluster-run end`, `leftover-after-stop.txt` empty). The second
worker (2026-12-05) did not re-run anything: it copied the logs off the node, applied the evaluators written before the cluster
readings existed, self-checked and cleaned up. Times (MST): B0 12:44:25–12:46:33; directory creation 12:46:33–13:01:21 (888 s, 125
`mkdir` calls); C1M 13:01:34, C200K 13:07:41, C100K 13:14:19, C25K 13:21:07; YARN 13:27:10; step 9 C25K 13:27:24–13:39:59, C1M
13:39:59–13:52:13.

### 4.1 Readings

**Unit tier** — surefire `Tests run: 4, Failures: 0, Errors: 0`, `BUILD SUCCESS` (`run1/logs/unit/org.apache.hadoop.mapreduce.v2.hs.TestSerialNumberIndexCap.txt`,
`unit-driver.log`). JVM: `maxHeap=1029177344`, `PS_Scavenge,PS_MarkSweep`, `1.8.0_514`. Instrument check `t0`: ΔHashSet = 10,000,
appender counted 1. Values from `run1/logs/unit/lines.txt`, evaluation `run1/unit-eval.txt` (`harness/unit-eval.py`).

Test 1 (N = 5000 serial directories through `initExisting`):

| cap | size | firstKey | lastKey | drops (appender) | drops (grep) |
|---|---|---|---|---|---|
| 1000 | 1000 | `004001` | `005000` | 4000 | 4000 |
| 4999 | 4999 | `000002` | `005000` | 1 | 1 |
| 5000 | 5000 | `000001` | `005000` | 0 | 0 |
| 5001 | 5000 | `000001` | `005000` | 0 | 0 |
| 200000 | 5000 | `000001` | `005000` | 0 | 0 |

Test 2 (N = 250,000 direct `add`; histogram live bytes):

| cap | size | Δ`TreeMap$Entry` | Δ`HashSet` | ΔTotal (B) | U3 band (B) | ΔTotal / size | drops | first–last key | `MemoryMXBean` Δ (info) |
|---|---|---|---|---|---|---|---|---|---|
| 25000 | 25000 | 25000 | 24998 | 6,711,360 | 3,676,424–9,823,576 | 268.5 | 225000 | `225001`–`250000` | 1,086,496 |
| 100000 | 100000 | 100000 | 100000 | 27,200,288 | 17,851,424–36,148,576 | 272.0 | 150000 | `150001`–`250000` | 27,200,112 |
| 200000 | 200000 | 200000 | 200000 | 54,348,408 | 36,751,424–71,248,576 | 271.7 | 50000 | `050001`–`250000` | 54,400,112 |
| 1000000 | 250000 | 250000 | 250000 | 67,948,376 | 46,201,424–88,798,576 | 271.8 | 0 | `000001`–`250000` | 67,994,968 |

Per-key max/min 1.013; ΔTotal(1M)/ΔTotal(200K) = 1.250. Test 3a (cap 1000, full with `000001`–`001000`, `add("000000", …)`):
`java.lang.NullPointerException` at `HistoryFileManager$SerialNumberIndex.add(HistoryFileManager.java:127)`, size 1000, `000000`
absent, firstKey `000001`. Test 3b (cap 10, one key, 1000 dates): keys 1, set size 1000. The surefire output holds 429,003 drop
lines = 4001 (test 1) + 425,000 (test 2) + 1 (test 3a) + 1 (`t0`) (`unit-driver.log`). The `MemoryMXBean` delta at cap 25000
(1.09 MB against 6.71 MB live) shows the offset A2 avoided; not used.

**Cluster tier** — Workload: `hdfs dfs -count /o55/done/2026/12/03` = 250,001 directories, first `000001`, last `250000`
(`run1/logs/cluster/count-done.txt`). Each arm printed the arm's cap from `hdfs getconf` (`cluster-driver.log`; also
`mapred-site-<arm>.xml`), reached "Existing job initialization finished. 0.0% of cache is occupied." (B0 at once, every other
start 237–281 s) and logged "Found 0 directories to load" (B0) / "Found 250000 directories to load" (all others). Values from
`run1/logs/cluster/samples.txt` (3 samples 30 s apart from ready + 60 s; raw rows `histo-raw.txt`, `histo-top-<arm>-<n>.txt`, the last
full histogram `histo-full-C25K-3.txt`), `counts.txt`; evaluation `run1/cluster-eval.txt` (`harness/cluster-eval.py`).

| Arm | cap | `HashSet` / `TreeMap$Entry` (all 3 samples) | histogram `Total` s1 / s2 / s3 (median) | ΔHashSet / ΔEntry | ΔTotal (B) | C3 band (B) | ΔTotal / K | evictions |
|---|---|---|---|---|---|---|---|---|
| B0 (empty `done`) | 200000 | 130 / 206 | 13,021,944 / 12,160,688 / 12,108,160 (12,160,688) | — | — | — | — | 0 |
| C1M | 1000000 | 250130 / 250206 | 82,321,776 / 80,266,752 / 80,151,760 (80,266,752) | 250000 / 250000 | 68,106,064 | 45,152,848–89,847,152 | 272.4 | 0 |
| C200K | 200000 | 200130 / 200206 | 66,981,792 / 66,554,216 / 66,552,312 (66,554,216) | 200000 / 200000 | 54,393,528 | 35,702,848–72,297,152 | 272.0 | 50000 |
| C100K | 100000 | 100130 / 100206 | 40,437,184 / 39,367,440 / 39,364,976 (39,367,440) | 100000 / 100000 | 27,206,752 | 16,802,848–37,197,152 | 272.1 | 150000 |
| C25K | 25000 | 25130 / 25206 | 19,913,416 / 18,937,144 / 18,934,456 (18,937,144) | 25000 / 25000 | 6,776,456 | 2,627,848–10,872,152 | 271.1 | 225000 |

`jstat` OU (informational, median) follows the same order: 11,876 / 78,386 / 64,994 / 38,445 / 18,493 KB. Sample 1 of every arm carries
0.4–2.1 MB of start-up garbage, settled by sample 2; the median is a settled reading in every arm. JHS log size per start:
54 KB (C1M), 10.7 MB (C200K), 32.0 MB (C100K), 48.0 MB (C25K) — the eviction ERROR lines (`run1/logs/cluster/jhs-<arm>.excerpt.txt`
keep every other line and the first/last three drop lines). The 225,000 drops at C25K are all logged within 3 s
(`20:27:30.604`–`20:27:33.017` UTC in the S9-C25K start); the rest of the 4-minute start is the job-list-cache listing of the
250,000 empty serial directories.

**Step 9** (`run1/logs/cluster/S9-*-pi.log`, `S9-*-step9.txt`, `jhs-S9-C25K.excerpt.txt`, `jhs-S9-C1M.log`): at C25K, `pi 2 10`
ran as `job_1796329635678_0001` (succeeded 20:32:33 UTC). At the next scan (20:35:05) the JHS logged "Dropping 000000 from the
SerialNumberIndex … for []" and "Error while trying to move a job to done" with `java.lang.NullPointerException` at
`HistoryFileManager$SerialNumberIndex.add(HistoryFileManager.java:127)` ← `addDirectoryToSerialNumberIndex(:847)` ←
`HistoryFileInfo.moveToDone(:440)`; the job's `.jhist` and `_conf.xml` stayed in `/o55/inter/jason92/`, `/o55/done/2026/12/03/000000`
did not exist (listing at 20:36:34). No drop of any other serial after the ready line. The next scan (20:38:04) retried the
`MOVE_FAILED` job and repeated the drop of `000000` and the NPE ("No summary file for job": the first attempt had already deleted
the `.summary` after logging the JobSummary line). At C1M (same RM), `job_1796329635678_0002` (succeeded 20:44:57); at the next scan
(20:47:31) both jobs moved to `/o55/done/2026/12/03/000000/`; 0 drop lines, 0 move errors, 0 NPE in `jhs-S9-C1M.log`.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid (UV0 excluded): 4 tests ran and passed; `t0` ΔHashSet = 10,000 and the appender counted its one line; the
   `JVM` line as A1 (1 GB, Parallel GC, 1.8.0_514) [observed: `lines.txt`, surefire report].
2. **Readings** — nothing unusual. ΔHashSet at cap 25000 is 24,998 (two `HashSet` objects of the test's own baseline released), inside
   U2's ±100.
3. **Matched row** — **UV3**: U1 exact for all five caps (sizes, first/last keys, drop counts by appender and grep); U2 sizes and Δ
   counts exact; U3 every ΔTotal inside its band; U4 per-key max/min 1.013 ≤ 1.3; U5 ratio 1.250 ≥ 1.1 with ΔEntry(1M) = 250,000
   [observed: `run1/unit-eval.txt`].
4. **Excluded rows** — **UV1 (Refuted)**: no size above its cap (tests 1, 2, 3a); ΔEntry(25000) = 25,000 ≪ 225,000. UV2: U5 holds.
   UV4/UV5: U3 and U4 hold.
5. **Observed vs. inferred** — observed: key counts, eviction order, drop lines, live object counts and live bytes after a full GC.
   Inferred only that ΔTotal is the index: the Δ counts of its two per-key classes equal the size exactly and ΔTotal/size is constant
   (268–272 B, matching the layout derived in §1.1).
6. **Deviations and gaps** — none.
7. **Core question** — the key caps the index: size = min(N, cap) with the smallest serials evicted one per overflow, and the heap it
   holds follows: 6.7 / 27.2 / 54.3 / 67.9 MB for 25000 / 100000 / 200000 / uncapped at N = 250,000. U6 holds: the self-eviction NPE
   and the unbounded per-key date set are confirmed caveats outside B1; the effect stays `caps`.

**Conclusion (unit):** UV3 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid (K0 excluded): every arm reached the ready line, printed its own cap, and logged "Found 250000 directories to
   load" (0 at B0) [observed: `cluster-driver.log`, `counts.txt`].
2. **Readings** — nothing unusual beyond the sample-1 start-up garbage (handled by the median, as A5 froze). The job-list cache stayed
   empty in every arm (0.0 %), as B3h requires.
3. **Matched row** — **K3**: C1 ΔHashSet = ΔEntry = K exactly in every arm; C2 evictions exactly 0 / 50000 / 150000 / 225000; C3
   every ΔTotal inside its band (271–272 B per key); C4 positive control holds (ΔHashSet(C1M) = 250,000, ΔTotal(C1M) 68.1 MB >
   ΔTotal(C200K) 54.4 MB) [observed: `samples.txt`, `counts.txt`, `run1/cluster-eval.txt`].
4. **Excluded rows** — **K1 (Refuted)**: no Δ count above cap + 1000; ΔTotal(C25K) = 0.10 × ΔTotal(C1M) < 0.8 ×; step 9 is S1, not
   S2. K2: C4 holds. K4/K5: C1–C3 all hold.
5. **Observed vs. inferred** — all observed (live counts and bytes after a full GC in the server, drop lines, HDFS listings); the
   per-key bytes are derived (ΔTotal / K).
6. **Deviations and gaps** — (a) `harness/cluster-eval.py`, written before the cluster readings, read the `samples.txt` fields from
   the wrong column (`f[5:]` instead of `f[4:]`, a `KeyError` on the first run on 2026-12-05); fixed in the parser only — C1–C4,
   the bands and the rows are unchanged (original `run1/cluster-eval.orig.py`). (b) The JHS heap flag is not in the logs (the
   script exported `HADOOP_JOB_HISTORYSERVER_HEAPSIZE=1g`; no `VM.flags` reading); the largest reading, 80 MB live, is far below any
   plausible heap, so the readings do not depend on it. (c) The first worker's lock and driver PID file were already gone on
   2026-12-05 (§Cleanup).
7. **Core question** — in the running server the key bounds the index and its heap: 6.8 MB at 25000, 27.2 MB at 100000, 54.4 MB at
   the default 200000, and 68.1 MB for all 250,000 serials when the cap does not bind; the disallow branch is shown by the exact
   eviction lines. Step 9 **S1**: a finished job with serial `000000` into an index full of higher serials evicts itself, the move
   fails with the predicted NPE, the job stays in the intermediate directory and is retried (and fails again) every scan until the
   cap is raised; the key count never exceeds the cap.

**Conclusion (cluster):** K3 — **Confirmed — caps**; step 9 S1 (self-eviction NPE confirmed, cap held).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the surefire report (4 tests, 0 failures) and the `JVM`/`T0` lines in `lines.txt`; in `cluster-driver.log` the seven "conf cap =" lines (200000, 1000000, 200000, 100000, 25000, 25000, 1000000), the "Found" line of each start and the ready times; `grep -c "Existing job initialization finished"` = 1 in each of the seven JHS logs on the node. |
| 2. Readings | yes | Re-read `histo-top-C25K-2.txt` and `histo-full-C25K-3.txt` (`TreeMap$Entry` 25206 × 40 B, `HashSet` 25130 × 16 B, `Total` 18,937,144 / 18,934,456) and the B0 rows in `histo-raw.txt` (206 / 130, `Total` 12,160,688) — as in §4.1. |
| 3. Matched row | yes | UV3 and K3 re-applied from the printed values (`unit-eval.txt`, `cluster-eval.txt`); the cluster evaluator's parser fix changes no criterion (diff is the one field index). |
| 4. Excluded rows | yes | The refuting rows need a count above the cap, a flat heap or a normal move at C25K; none occurs (S9-C25K listing shows the `.jhist` in `/o55/inter`, no `000000` in `done`). |
| 5. Observed vs. inferred | yes | Attribution of ΔTotal to the index rests on exact per-key class counts (one `TreeMap$Entry`, one `HashSet` per key) and constant bytes per key at both tiers (268–272 B). |
| 6. Deviations and gaps | yes | Evaluator parse fix and missing heap flag recorded (§4.2 cluster 6); the frozen B2f–B2h and B3f–B3h hashes re-computed on the case file on 2026-12-05: `fce4d3d0…`, `60593d9d…` — unchanged. |
| 7. Core question | yes | Both tiers: index keys = min(N, cap), heap ≈ 272 B × keys, evictions = N − cap; usage does not follow N above the cap. |

### 5.2 Run 2?

**No** (2026-12-05). Both tiers match their rows with exact counts and per-key bytes within 1.5 % of each other; the conclusion rests
on observed objects; the result confirms the case as filed (no refutation, no new bypass; the NPE edge was predicted).

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` at the unit and the
cluster tier.

**Claim tested (B1):** the number of keys in the JobHistory server's `SerialNumberIndex` never exceeds
`mapreduce.jobhistory.datestring.cache.size`, so for N distinct serial directories the index holds min(N, cap) keys and its heap is
≈ 270 B × min(N, cap); usage does not follow N once N > cap. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (UV3) | caps | run 1 + self-check | 2026-12-03 (run), 2026-12-05 (evaluated) |
| Cluster | **Confirmed** (K3; step 9 S1) | caps | run 1 + self-check | 2026-12-03 (run), 2026-12-05 (evaluated) |

**Outcome-class reason:** estimate `positive`; both tiers show keys = min(N, cap) with smallest-first eviction and live heap
≈ 272 B per key following the cap → true positive.

**Per-key size:** 268–272 B at both tiers, inside the filed 0.25–0.3 KB (`TreeMap$Entry` 40, `HashSet` 16, `HashMap` 48, its table
80, one node 32, key `String` 24 + `char[]` 32). At the default 200000 the index holds about 54 MB; the knob's natural range (6-digit
serials) caps it below about 272 MB.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- Self-eviction (A3.6) is real at runtime: a job with a serial smaller than every serial in a full index (here `000000` after
  250,000 higher serials) fails to move with an NPE at `HistoryFileManager.java:127`, stays in the intermediate directory, and is
  retried and fails again on every scan (one ERROR + stack trace each), until the cap is raised or smaller serials leave. The first
  failed attempt deletes the job's `.summary` file.
- JobHistory-server start-up time grows with the number of serial directories, independent of this cap: about 4 minutes for 250,000
  empty directories (the job-list-cache listing, audit recommendation 8), while the 225,000 evictions take 3 s.
- Each start with a binding cap writes one ERROR line per evicted key: 48 MB of log per start at cap 25000 with 250,000 serials.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

The first worker took the lock `pc72:/mydata/s4/NODE-LOCK` at 12:35:52 MST on 2026-12-03; it was no longer present on 2026-12-05.
The second worker took it at 14:24:26 MST on 2026-12-05 and released it at 14:27:47 MST after the cleanup below. No `DRIVER-jingsong-h55*.pid` file
existed and no Java/Hadoop/driver process of this user was running on `pc72` (checked before and after). The daemons had been stopped
by `cluster-run.sh` on 2026-12-03 (`leftover-after-stop.txt` empty; the NodeManager needed the daemon script's `kill -9` after 5 s);
no port of the run (9000, 9870, 9864–9867, 8030–8033, 8088, 8040, 8042, 10020, 19888, 10033) listening. Deleted on the node: the
distribution copy, the source copy, NameNode/DataNode data, NM local and log dirs, pids (kept: `logs/` gzipped, `harness/`, `conf/`;
4.7 MB, from 1.7 GB). Earlier run folders on `pc72` were not touched. Nothing was started on the session machine besides
`ssh`/`scp` and the two evaluators.
