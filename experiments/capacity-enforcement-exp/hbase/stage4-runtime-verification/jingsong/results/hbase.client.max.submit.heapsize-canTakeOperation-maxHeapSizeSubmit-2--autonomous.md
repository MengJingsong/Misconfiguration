# hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous — stage-4 results  <!-- file: results/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous.md -->

> **Case:** [`hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 02:13:14 EST; unit tier 02:13:19–02:15:01 EST; cluster tier
> 02:15:08–02:25:55 EST; self-checked; no run 2.
> Clocks: session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase and PE logs UTC = EST + 5 h.
>
> **Outcome class:** **true positive**: estimate `positive`; unit Confirmed — caps only on some paths (bypass) (every `BufferedMutator` submission stopped at
> exactly ceil(C/h) rows with one counted `END`) and cluster Confirmed — caps only on some paths (bypass) (the RegionServer's
> largest request was 0.974 × C at C = 1 / 4 / 16 MiB, ×4 per step, flat at B above it, while `Table.put(List)` sent 30.3 MB
> per call at C = 1 MiB).
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table:
> B2f and B2g (unit), B3f and B3g (cluster), as amended A2–A3 and A5–A6; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the harness is in
[`../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous/`](../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous/);
raw excerpts are in `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous/run1/`; the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol); the node is
described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `e66a5b3e4`; repository HEAD `94111fb6e` at session start and at the freeze. sha256 as filed: `5be817e5e0669390ffdd5d872f44680256c59e79de806ebaeec888291dddbdc4`. After the audit's amendments A1–A6, frozen **2026-12-08 02:13:14 EST** (07:13:14 UTC; 00:13 MST on the node), before any harness run or reading, the whole-file sha256 is **`1a0b971a3ce206ae50641fbec7deaefc1b0b99afad074de6cdb3f68db706383c`** (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Before the freeze only `HCalc` (the workload input h, `run1/hcalc.txt`) and a `test-compile` parse check of the inserted test block (`run1/precheck-test-compile.txt`) ran. Section D was added after the verdict, so the final file's hash differs (`08b86885…`). |
| **Harness** | [`../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous/`](../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous/): `TestAsyncProcess-o12-block.java` (the filed B2e method plus `CountingController` and the `ENV`/`CONF`/`SUBMIT` lines, A1), `insert-block.py`, `unit-run.sh`; `cluster-run.sh` (B3 as amended A4–A5); `analyze.py` (the frozen bands); `HCalc.java` (pre-freeze h); `amend.py` (wrote A1–A6). md5 sums at the freeze: `run1/harness-md5.txt`; no harness file changed after the freeze. Uncommitted at run time; the coordinator files them. |
| **Tiers and values** | Unit (B2): C ∈ {256 KiB, 1 MiB, 4 MiB (default), 64 MiB} × {1 server, 2 servers}, plus the `SubmittedRows.ALL` control at C = 1 MiB; 800 Puts of h = 10,376. Cluster (B3): HBase 2.6.7 pseudo-distributed on local FS, one RegionServer, fresh daemons and data per run; `hbase pe sequentialWrite` of 10,000 Puts (h = 10,384): K1–K4 C ∈ {1, 4, 16, 64 MiB} at B = 32 MiB, K5 C = 64 MiB at B = 8 MiB (positive control), K6 `Table.put(3000)` × 3 at C = 1 MiB (bypass). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the summed `Mutation.heapSize()` of one submission, and the Multi request bytes the RegionServer buffers per call. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: 256 KiB, 1 MiB, 4 MiB (default), 64 MiB; B3b: 1, 4 (default), 16, 64 MiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit reads the operand (B2d names it). Cluster reads the RegionServer's per-call request size (`call.getSize()`, the request buffer), Δ`receivedBytes` and Multi counts; client heap not observed (B3d says so). |
| A. Core question | usage driven to the limit and past it | Met | Unit T = 8.3 MB vs C up to 4 MiB, and 64 MiB as the no-bind point; cluster 100 MB per run vs C ≤ 16 MiB < B, and C > B. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f used h ≈ 10,250 (k = 26/103/410; exact h = 10,376 gives 26/102/405) and B3f gave "≈" values. **Amended** (A2, A6): exact values from the pre-freeze h and source arithmetic. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no Not confirmed / Invalid rows. **Amended** (A3, A6). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | The filed recorder saw only the rows sent, not the `END` arm. **Amended** (A1): `CountingController` counts the `ReturnCode`s per submission. |
| B. Logic | alternative explanations and their controls | Met | 64 MiB no-bind point, `ALL` control, Σ S = T, raised per-request limits (B2h); B = 8 MiB control, bypass run, count, fresh daemons (B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 (section A), B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `~/hbase-2.6.7`/`$W` paths, `mvn install -am`, a full cluster build, `start-hbase.sh` (needs ssh to localhost), `jps`. **Amended** (A1, A4). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Not met → Met | B3d read `requestSize_max` once as "cumulative since the RegionServer started"; in source it is reset at every metrics snapshot (≈ 10 s JMX cache), so a single POST read would miss the run. **Amended** (A5): 1 s polling, plus Δ`PutBatch_num_ops` and Δ`receivedBytes`. Table creation was inside the measured window: pre-created (A4). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts, the built distribution and `hbase-mapreduce-2.6.7-tests.jar` (for `hbase pe`) on `pc75`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≈ 90 s of 1 s mock RPCs; cluster 100 MB per run (< 128 MiB flush, < 256 MiB split), 2 GiB daemons and client, 174 MB of data at most. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `SimpleRequestController.java:66,80-85,137-138,166-193,214-221,317-345,416-536`, `AsyncProcess.java:194,203-218,228-326`, `BufferedMutatorImpl.java:189-207,261-313,435-477`, `AsyncRequestFutureImpl.java:239-246,600-665`, `RequestControllerFactory.java:37-40`, `TestAsyncProcess.java:160-306,669-760,1081-1135,1620-1623`, `PerformanceEvaluation.java:354-380,1800-1815,2390-2440,2572`, `RSRpcServices.java:880-962,1160-1172`, `MutableHistogram.java:64-82`, `HistogramImpl.java:81`, `FastLongHistogram.java:312`, root `pom.xml:718-743,4849-4857`. All as cited, except B3d's cumulative-max claim (A5). |

**Retained copies counted before the freeze (A3, A6).** The unit tier reads the checker's own operand, so no copy enters it. In
the cluster tier the banded quantity is one call's request size: one request buffer per call on the RegionServer (`buf.limit()`),
mirrored by one client request (protobuf plus cell block). No heap total is banded, so the write buffer (B, outside this key by
design) and memstore copies do not enter. **Source-traced nondeterminism:** the per-region task counter is decremented after
`waitUntilDone()` can return (`AsyncRequestFutureImpl.java:239-246`), so a submission can SKIP a still-busy region's rows; with
equal h this cannot change S (A2). **Noise allowance:** none for unit values (exact integers); cluster bytes −10% (heap vs wire),
+2h (row granularity), +100 B per action and +4 KB per call (headers); Multi counts exact, +2 for any meta batch write.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A4) | Node paths, per-case source copy, no `install`, distribution copy, `hbase-daemon.sh` instead of `start-hbase.sh`, `ps` instead of `jps`, surefire counts | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed paths and builds do not fit the node or would break the shared `~/.m2`; ssh to localhost fails |
| R2 (A1) | `CountingController` for direct `END` evidence; `ENV`/`CONF`/`SUBMIT` lines | Applied 2026-12-08 | Disallow evidence; confirm the configured limits reached the live controller |
| R3 (A2) | Exact h = 10,376 (unit) and 10,384 (PE) from a pre-freeze `HCalc` | Applied 2026-12-08 | The filed k values were off by one |
| R4 (A3, A6) | Verdict words and Not confirmed / Invalid rows; per-server shares, Multi counts, queueSize as trace checks only | Applied 2026-12-08 | Bands only on quantities the claim needs (order-3 lesson) |
| R5 (A5) | Poll `RequestSize_max` every 1 s; add Δ`PutBatch_num_ops`, Δ`receivedBytes` | Applied 2026-12-08 | `_max` is reset at every metrics snapshot (source), so the filed single read could not see the run |
| R6 (A4) | Pre-create `TestTable` before the PRE reading | Applied 2026-12-08 | Keeps table-creation RPCs out of the measured counts |
| R7 | B3d/B3g: `queueSize` cannot show one call in flight through a 10 s-cached JMX gauge; drop it or sample in-process | Left for stage 3 (it read 0 in every sample, §4.2) | Instrument limit |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (EST on the session node `pc63`; node clock MST = EST − 2 h; HBase/PE logs UTC) |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665`), 40 cores, 125 GiB RAM, `/mydata` 753 GB local disk |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, the daemons, PE and `javac` |
| Maven (`mvn -v`) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0`, `-PrunLargeTests` |
| Local source copy | `copy-source.sh pc75:<R>/src` from `systems/hbase/source/` (`rel/2.6.7`) at repository `94111fb6e` (`run1/copy-source.log`); the only change in the copy was the inserted test block (`run1/unit/src-diff.patch`). Distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, Hadoop 3.4.3 client jars). |
| Case-file commit / harness commit | `e66a5b3e4` (as filed) plus amendments A1–A6 (uncommitted; frozen sha256 in §1) / harness uncommitted |
| JVMs | Surefire: `maxHeap=2051014656`, PS Scavenge / PS MarkSweep (`run1/unit/unit-lines.txt`, ENV). Daemons (ZooKeeper, HMaster, RegionServer): `-Xmx2g -XX:+UseConcMarkSweepGC` (`run1/cluster/cluster-run.log`). PE client: `HBASE_HEAPSIZE=2g` (`-Xmx2g`, CMS from `bin/hbase`). |
| Storage for node data | `/mydata` local disk; ports 2181/16000/16010/16020/16030 (free before every run and after every stop, `cluster-run.log`) |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2-run1/` (trimmed to 1.4 MB: `unit/` with the surefire reports and `src-diff.patch`, `cluster/out/` with per-run PE output, polls, JMX snapshots and the daemon logs `logs-K1…K6/`, `cluster/conf/`, `harness/`, `hcalc/`). The small files are copied to `run1/` here. |

## 3. Runbook defects

None during the runs. Every step ran as written after the audit's amendments (A1, A4, A5 fixed the runbook defects found in the
audit, before the freeze).

## 4. Run 1

**Scope:** the unit tier (one JUnit test, 9 runs) and the cluster tier K1–K6 as amended. **Command logs:**
`hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous/run1/unit/unit-run.log`,
`hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous/run1/cluster/cluster-run.log`. Readings checked by
`harness/analyze.py` against the frozen bands: `run1/unit/readings-unit.txt`, `run1/cluster/readings-cluster.txt`.

### 4.1 Readings

**Unit tier.** h = 10,376 B, T = 8,300,800. Surefire: `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0`, 88.1 s
(`run1/unit/mvn-test.log`). Values from `run1/unit/unit-lines.txt`. Band checks: V 54/54, T 13/13 (`run1/unit/readings-unit.txt`).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| ENV / CONF | java 1.8.0_514, maxHeap 2,051,014,656, PS GC; every run's live controller is `TestAsyncProcess$CountingController` with `maxHeapSizeSubmit` = C, per-request heap 2^40, rows 2^30 | `run1/unit/unit-lines.txt` |
| C = 262,144, 1 server | n = 31 (pred 31); 30 × S = 269,776 (= 26 h ∈ [C, C+h)), `end=1` each; last 207,520 (20 rows), `end=0`; one `skip=1` in submission 1 (the race of A2; S unchanged) | same |
| C = 262,144, 2 servers | n = 31; same S; every non-last split 134,888 / 134,888 between `sn` and `sn2` | same |
| C = 1,048,576, 1 / 2 servers | n = 8 / 8; 7 × 1,058,352 (102 rows), `end=1`; last 892,336, `end=0`; 2 servers 529,176 / 529,176 | same |
| C = 4,194,304 (default), 1 / 2 servers | n = 2 / 2; 4,202,280 (405 rows), `end=1`; last 4,098,520, `end=0`; 2 servers 2,106,328 / 2,095,952 | same |
| C = 67,108,864, 1 / 2 servers | n = 1 / 1; S = T = 8,300,800, `end=0` (no bind); 2 servers 4,150,400 / 4,150,400 | same |
| n vs C | 31 > 8 > 2 > 1 in both layouts | `run1/unit/readings-unit.txt` |
| `ALL` control, C = 1 MiB | n = 1, S = T = 8,300,800 (7.92 C), `checkers=0` | `run1/unit/unit-lines.txt` |
| filed assertions (Σ S = T; S < C + h; non-last ≥ C) | passed (test green) | `run1/unit/mvn-test.log` |

**Cluster tier.** h = 10,384 (PE Put), cell-block entry 10,056. Files under `run1/cluster/`. Band checks: V 19/19, T 25/25
(`readings-cluster.txt`). In every run: PE exit 0, 0 retry/exception lines, 0 pushback and 0 `ERROR` lines in the RegionServer log,
`java left: []`, `ports left: []` after the stop (`cluster-run.log`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| C = 1 MiB, B = 32 MiB | K1 | RS largest request (polled) / band; ΔPutBatch (pred 100); Δops; ΔreceivedBytes; count | 1,020,801 B (0.974 C) in [943,718, 1,073,440]; 100; 103; 101,071,054; 10,000 | `K1.poll`, `K1.jmx`, `K1.count` |
| C = 4 MiB | K2 | same (pred 25) | 4,083,198 (0.974 C) in [3,774,873, 4,219,168]; 25; 28; 101,070,505; 10,000 | `K2.*` |
| C = 16 MiB | K3 | same (pred 7) | 16,332,882 (0.974 C) in [15,099,494, 16,802,080]; 7; 10; 101,070,973; 10,000 | `K3.*` |
| C = 64 MiB, B = 32 MiB | K4 | same (pred 4) | 32,665,794 (0.974 B) in [30,198,988, 33,579,296]; 4; 7; 101,071,051; 10,000 | `K4.*` |
| C = 64 MiB, B = 8 MiB | K5 (control) | same (pred 13) | 8,166,426 (0.974 B) in [7,549,747, 8,413,472]; 13; 16; 101,070,817; 10,000 | `K5.*` |
| C = 1 MiB, `Table.put(3000)` | K6 (bypass, T) | same (pred 3) | 30,320,970 (28.9 C) ≥ 29,162,400; 3; 6; 90,964,079; 9,000 | `K6.*` |
| K1–K4 | — | ratios K2/K1, K3/K2, K4/K3 | 4.000, 4.000, 2.000 | `readings-cluster.txt` |
| all | — | bytes per row at the largest call; source band (T) | 10,106.9–10,107.0 in every run, inside r·[10,056, 10,156] + 4,096 | `readings-cluster.txt` |
| all | — | polled `queueSize` (T) | 0 in all 121 samples | `K*.poll` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity:** valid. The test ran and passed [observed: `run1/unit/mvn-test.log`]. Every run's live controller is the counting
   subclass with the configured C and the per-request limits lifted, so only C or the end of the buffer could end a submission
   [observed: `CONF` lines]. h = 10,376 as frozen; Σ S = T in all 9 runs [observed: `readings-unit.txt`].
2. **Readings:** nothing unusual. All 54 V checks equal the frozen exact values. One `skip=1` (C = 256 KiB, 1 server, submission 1):
   the task-counter race A2 traced; that submission still took 26 rows, S = 269,776, `end=1` [observed: `unit-lines.txt`].
3. **Matched row (A3):** "Confirmed — caps". In all 8 `BufferedMutator` runs n = 31/8/2/1, every non-last S = k·h ∈ [C, C+h) with
   one counted `END`, the last S is the remainder with `end=0`, and n falls as C rises [observed: `unit-lines.txt`, `readings-unit.txt`].
4. **Excluded rows:** *Refuted*: no S reached C + h; S changes with C (269,776 → 1,058,352 → 4,202,280); every non-last submission has
   `end=1`. *Not confirmed*: no V miss. *Invalid*: the `CONF` lines show the limits and the controller; Σ S = T; h as frozen [observed: same].
5. **Observed vs. inferred:** nothing the verdict needs is inferred: `END` is counted, S is the recorder's sum over the actions sent.
6. **Deviations and gaps:** `CountingController` wraps the real checker (A1); it only counts. The mocked RPC sends nothing, so no
   bytes are measured here (B2d). Trace: the two-server shares are 50/50 (the cap is a total across servers, T1); the `ALL` path
   created no checker and sent all of T in one submission (T2: bypass as traced).
7. **Core question:** the summed heap of every submission stops at the first row that reaches C (k = ceil(C/h) rows, overshoot
   < h), follows C (×3.92 and ×3.97 per step), and only the `END` arm ends it; with C above T one submission carries everything.
   **The constraint caps the submitted heap.** `Table.batch` (`ALL`) skips the check.

**Conclusion (one line):** A3 row "Confirmed — caps", confirmed; the `ALL` control (T2) records the bypass, so the verdict reads
"Confirmed — caps only on some paths (bypass)".

**Cluster tier**

1. **Validity:** valid. ZooKeeper, HMaster and one RegionServer came up fresh for each run (`-Xmx2g`, CMS); `TestTable` was created
   before the PRE read; PE exited 0 with no retry or exception line; the RegionServer logged no pushback and no `ERROR`; every run
   wrote all its rows (count 10,000 / 9,000) and Δ`receivedBytes` ≥ N × 10,056 [observed: `cluster-run.log`, `K*.pe`, `K*.count`,
   `K*.jmx`]. The client caps were lifted: K4 sent 3,232 rows (32.7 MB) in one call, above both per-request defaults (2,048 rows,
   4 MiB) [observed: `K4.poll`, `K4.jmx`; `hbase-site.xml`].
2. **Readings:** every V and T check holds [observed: `readings-cluster.txt`]. The largest request is r × 10,107 B in every run: the
   predicted rows per call times one constant per-row wire size. `RequestSize_max` was 0 at every PRE/POST read and nonzero only in the
   polls inside one JMX refresh after each run (A5's reset, as traced) [observed: `K*.jmx`, `K*.poll`]. `queueSize` read 0 in every
   sample (gap, part 6).
3. **Matched row (A6):** "Confirmed — caps". K1–K3 largest request 1.02 / 4.08 / 16.33 MB = 0.974 C, ratios 4.000 and 4.000; K4 at
   C = 64 MiB is 32.67 MB = 0.974 B (flat at the buffer, ratio 2.000 = the row ratio 3,232 / 1,616); K5 follows B (8.17 MB); Multi calls
   exactly 100 / 25 / 7 / 4 / 13 = ceil(N/r) [observed: `K*.poll`, `K*.jmx`, `readings-cluster.txt`].
4. **Excluded rows:** *Refuted*: K1 is 1.02 MB, not ≈ B; K1–K3 are not flat; none is above C + 2h + 4,096. *Not confirmed*: no V miss.
   *Invalid*: K4/K5 > 4.3 MB (caps lifted), no ≈ 2,048-row call, counts = N, no exception, daemons healthy [observed: same].
5. **Observed vs. inferred:** (a) [inferred] each submission is one Multi call: one region on one RegionServer, so
   `AsyncProcess.submitMultiActions` sends one `MultiAction` per submission; supported by ΔPutBatch = ceil(N/r) exactly in all six runs.
   (b) [inferred] each stop at k rows is the `END` arm: with per-request caps at 1 GiB / 10^6 rows only `END` can end a submission
   before the buffer drains; the unit tier counted that `END` directly for the same code.
6. **Deviations and gaps:** none from the amended runbook. Client-side memory is not observed (B3d). `queueSize` cannot show the one
   call in flight: it is a gauge read through the ≈ 10 s JMX cache and was 0 in all 121 samples, so the "one submission in flight"
   row of B3g is neither supported nor contradicted by it (trace only; R7); the exact Multi counts support it instead.
7. **Core question:** usage follows C: the RegionServer's largest request per run is 0.974 × C at 1, 4 and 16 MiB and stops following
   C once C passes the write buffer (0.974 × B at C = 64 MiB, and 0.974 × 8 MiB when B is lowered), never above C + one row.
   **The constraint caps the per-call request bytes of a `BufferedMutator` at ≈ min(C, B).** `Table.put(List)` bypasses it: 3,000
   Puts went as one 30.3 MB request at C = 1 MiB (K6).

**Conclusion (one line):** A6 row "Confirmed — caps", confirmed, with the bypass recorded (effect `caps only on some paths (bypass)`).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/mvn-test.log` (Tests run 1, F 0, E 0), the ENV and 9 CONF lines, `run1/cluster/cluster-run.log` (daemon flags, 0 pushback / 0 ERROR per run, `java left: []`, `ports left: []` after each stop), `run1/cluster/hbase-site.xml` (9 properties incl. the two lifted client caps), the six `K*.count` (10,000 × 5, 9,000) and `K*.pe` (exit 0, no exception). |
| 2. Readings | yes | `analyze.py` re-parses every raw file and recomputes each band from the frozen constants; no number in §4.1 is typed by hand. `K1.poll`, `K4.poll`, `K6.poll` re-read: one refresh window each, values 1,020,801 / 32,665,794 / 30,320,970. |
| 3. Matched row | yes | Each conjunct of A3's and A6's Confirmed rows checked against a cited file; the frozen copy's A6 text equals the working file's (diff empty; frozen sha256 = `1a0b971a…`). |
| 4. Excluded rows | yes | Every Refuted, Not confirmed and Invalid row of A3/A6 has a reading that excludes it (§4.2 part 4). |
| 5. Observed vs. inferred | yes | (a) ΔPutBatch_num_ops = 100/25/7/4/13/3 equals ceil(N/r) (`K*.jmx`); (b) `CONF` lines and the unit tier's `end=1` per full submission are direct. |
| 6. Deviations and gaps | yes | `queueSize` gap recorded (all 0); it is a trace check and the verdict does not use it. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (×4 per step, 0.974 C), disallow evidence (`END` counts; k-row stops with rows left), real resource (RegionServer request bytes per call), positive control (K5 follows B; unit 64 MiB no-bind), bypass recorded (unit `ALL`, K6). |

### 5.2 Run 2?

**No** (2026-12-08). Every conclusion rests on readings equal to exact predictions (unit) or inside source-derived bands with exact
call counts (cluster); the two inferred statements are backed by equalities in the raw files and by the unit tier's direct `END`
counts; the result confirms the case, and the bypass is the one section A traced.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps): both tiers are Confirmed; the effect carries the
runtime-confirmed `Table.batch` / `Table.put(List)` bypass, which counts as `caps` for the class (README, "Outcome class").

**Claim tested (B1):** for writes through the default synchronous client's `BufferedMutator`, every `AsyncProcess` submission carries
rows whose summed `Mutation.heapSize()` is below C + h, and every submission except the last of a flush carries at least C; so the
largest Multi request a RegionServer receives from that writer scales as ≈ min(C, write buffer) once the per-server limits are
raised. "Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row as amended A3 / A6) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps only on some paths (bypass)** (all values exact; one `END` per full submission; the `ALL` control sends T in one submission with no checker) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps only on some paths (bypass)** (largest RegionServer request 0.974 × C at 1/4/16 MiB, ×4 per step, 0.974 × B at C > B; `Table.put(3000)` sends 30.3 MB per call at C = 1 MiB) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-08 |

**Findings beyond the verdict.**
- **`RequestSize_max` is a per-interval maximum.** The RegionServer's IPC size histograms are reset at every metrics snapshot
  (`HistogramImpl.snapshot()` = `snapshotAndReset()`), and JMX refreshes them about every 10 s, so `_max` (and the percentiles) cover
  only the last refresh window; `_num_ops` is cumulative. In every run the PRE and POST reads showed `RequestSize_max=0`; only 1 s polls
  saw the run. Any stage-4 design that reads these gauges once is blind (case-file B3d said "cumulative").
- **Bypass confirmed at runtime (both tiers).** `SubmittedRows.ALL` (`Table.batch`, `Table.put(List)`) creates no checker: 8.3 MB in one
  submission at C = 1 MiB (unit), 3,000 Puts = 30.3 MB in one request (cluster).
- **Heap vs wire.** C is in heap units: a 10,384-byte-heap PE Put is 10,107 bytes on the wire, so each capped request is 0.974 × C.
- **Default C on one RegionServer.** The default C (4 MiB) equals the default `hbase.client.max.perrequest.heapsize`; this design lifted
  the per-request limits, so it does not show which binds first under all defaults (order 10's results do: the per-request cap).
- **Task-counter race seen.** One `TaskCountChecker` SKIP (unit, C = 256 KiB) from the region counter decremented after
  `waitUntilDone()` returns; with equal rows it did not change any submission's size.

**Feedback filed:** the case file's section D "Stage-4 feedback" is written in `case-amended.md` (for the coordinator to file with the
amendments A1–A6). No section of the claim is refuted; R7 is left for stage 3.
