# perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous — stage-4 results  <!-- file: results/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md -->

> **Case:** [`perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check; no run 2)
>
> **Outcome class:** **true positive** — estimate `positive`; unit and cluster tiers both **Confirmed — caps**: an `HTableMultiplexer` accepted exactly min(N, C) Puts per RegionServer and rejected the rest (`put` → `false`), the client's live `Put`/`PutStatus` census and heap followed C (10.6 / 106 / 532 MB of buffered Puts at C = 1,000 / 10,000 / 50,000 against 1,065 MB for the uncapped control, all within 0.2 % of C × 10,632 B), and with one batch stalled in flight the live count was exactly k + C ≤ 2C.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster) as amended (A4–A6, A10, A11); "§9b–§9e" means B2a–B2e / B3a–B3e; the case file's feedback section is section D. Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `01a9ec90d` at the freeze (case file unchanged since stage 3; as filed sha256 `f84ece56a0e22bda9d2c855ae6106a3fa42bf77dbb9db73d0ccf5ccfbc25984d`). **Frozen** (after amendments A1–A11, before any reading): sha256 `37f06d3917f9a94460f5acc4f2478212cf5a71149fe9fb13a0ee7702f1964b84`, 2026-12-08 01:14:08 EST (23:14:08 MST, 06:14:08 UTC); copy [`run1/case-amended.FROZEN.md`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/case-amended.FROZEN.md), [`run1/freeze.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/freeze.txt) |
| **Harness** | [`../harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/`](../harness/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/): `HeapCalib.java` + `calib-run.sh` (instrument check), `compile-check.sh`, `predict.py` (frozen numbers), `TestHTableMultiplexerQueueCap.java` (U1), `TestHTableMultiplexerQueueCapStall.java` (U2), `unit-run.sh`, `MuxCap.java`, `log4j2-client.properties`, `cluster-run.sh`, `analyze.py` (applies the frozen checks; written after the freeze, changes no number); uncommitted at run time (the coordinator files them) |
| **Tiers and values** | Unit (B2): U1 `perRegionServerBufferQueueSize` C = 1, 100, 10,000, control `Integer.MAX_VALUE`, C = 100 over two servers, C = 0 (edge); U2 (mini cluster, stalled first batch) C = 1,000 and 5,000. Cluster (B3, pseudo-distributed HBase on pc75): Phase A (no drain) C = 1,000, 10,000, 50,000, control 1,000,000; Phase B (RegionServer `SIGSTOP`, one batch in flight) C = 1,000, 10,000, control 1,000,000. The knob has no default (a required constructor argument, A1 of the case) |
| **Audit bottom line** | **Ready after amendments** (A1–A11) — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: a count of buffered Puts with a derivable byte size (`Put.heapSize()`), client heap measured |
| A. Core question | knob varied, ≥ 3 values incl. default | Met (no default exists) | B2b: 3 capped values + control + two-server + C = 0; B3b: 3 values + control. The knob is a required constructor argument with no default (case A1); the in-tree tests' 100,000 is above every workload here |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | B2d/B3d measure used heap after GC and a class histogram. A3/A7 add the operand itself (`getQueue(loc).size()`) and a cleared-queue heap reading; A2 removes a Mockito artefact that would have grown with *offered* Puts |
| A. Core question | usage driven to the limit and past it | Met | B2c: N = 20,000 vs C ≤ 10,000; B3c: N = 100,000 vs C ≤ 50,000 |
| B. Logic | each step says what it establishes | Met | B2h/B3h tie each control to an alternative |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f gave `≈` heap figures and "2C" for the stall runs; A4/A10 give exact counts, calibrated bytes per entry and stated noise allowances; A5/A10 correct "accepted = 2C" to the exact relation k + C (k = the in-flight batch, 1 ≤ k ≤ C) |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g gave meanings, not verdicts; A6/A11 map every reading to Confirmed / Refuted / Partial / Not confirmed / Invalid |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | accepted = min(N, C) follows C; the disallow branch is observed directly as `put` returning `false` (rejected = N − C) and the operand pinned at C |
| B. Logic | alternative explanations and their controls | Partly → Met | control C (B2h/B3h); A2 (Mockito retention), A3/A7 (warm-up, finalization), A10 (start-up baseline offset, in-flight copies, NMT without band) |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | full test and client source given |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | `mvn install` / build of the distribution, `-Dcap` forwarding, `jps`, the 15 s stop limit against three full GCs, the control's post-resume drain: A1, A5, A7–A9 |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | pc75 has JDK 8, Maven 3.6.3, the built 2.6.7 distribution and `~/.m2` (environment.md §1–3) |
| D. Runnable | workload arithmetic reaches the limit | Met | unit control 172 MB in a 2.2 GB surefire heap; cluster control 1.06 GB in 3 GB; Phase B batches 10.6–106 MB < 256 MB request limit |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `HTableMultiplexer.java:82, 92-117, 177-202, 227-242, 349-359, 420-453, 464-508, 542-638`; `AsyncProcess.java:160-194`; `Mutation.java:66-80, 159-161, 443-468`; `Put.java:49-67`; `bin/hbase:185, 642, 870-897`; `HQuorumPeer.java:150` — all as cited |

**Retained copies counted before the freeze (A4, A10).** Per accepted Put: the Put, its row copy, family map
(`TreeMap` + entry + `ArrayList` + array), one `KeyValue` and its backing array (row/family/qualifier/value copy), one
`PutStatus`, one queue node — measured together as b_u = 8,584 B and b_c = 10,632 B by the instrument check
([`run1/calib-run.log`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/calib-run.log)), exact to the byte after its first repetition. Rejected Put: nothing (with the
Mockito mock replaced, A2). In flight (Phase B/U2 only): `processingList`, `Action`s, `MultiAction`, `results`,
`MutationProto`s and the cell block, allowed as k × 11,616 B. Constant: worker, `AsyncProcess`, scheduler thread.

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | No build or `mvn install` from the case copy; per-case copy via `copy-source.sh`; read surefire counts | A1 (2026-12-08, before freeze) | stage-4 rule; `~/.m2` already holds 2.6.7 |
| 2 | Proxy stub instead of a Mockito mock in U1 | A2 | Mockito keeps every `getRegionLocation` call (20,000 per test), heap that grows with offered Puts |
| 3 | `runFinalization` + warm-up; calibrate bytes per entry; record `dClear` | A3 | order-3 lesson; class initialisation inside the first window |
| 4 | Exact U1 counts, retained copies, heap bands with a stated allowance, a "Refuted if" threshold | A4 | Hadoop-batch lesson: count every copy, state noise before reading |
| 5 | U2: k + C relation (first drain may fall in wave 1); one class, two tables; `MediumTests` | A5 | the worker runs every 100 ms from the first Put; `-Dcap` forwarding uncertain |
| 6 | Verdict rows for the unit tier | A6 | B2g gave meanings only |
| 7 | Built distribution, shipped conf with absolute tmp dir, heap env vars, JDK 8 `jcmd`, `MuxCap` reading the operand and a cleared-queue heap, warm RPC before baseline | A7 | no build in a case; environment.md §4; order-1/2/4 lessons |
| 8 | Control in Phase B exits without its drain | A8 | ≈ 1 GB request; nothing depends on it |
| 9 | Stop limit 30 s | A9 | three full GCs of ≤ 1 GB plus histograms run while the RS is stopped |
| 10 | Exact cluster predictions; heap band on dEnd (A) and d0 with start-up and in-flight allowances (B); NMT without a band | A10 | order-4 start-up offset (16.1 MB); order-3 lesson: band only what the claim needs |
| 11 | Verdict rows for the cluster tier | A11 | B3g gave meanings only |
| 12 | Stage 3: state the stall-run relation as k + C (≤ 2C), not 2C; avoid Mockito mocks for objects called once per Put in memory tests | left for stage 3 | wording/design note only |

**Agreement criteria** — not filled (no run 2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (freeze 01:14:08 EST; instrument check 23:08 MST on 2026-12-07; unit 23:14–23:15 MST; cluster 23:15–23:20 MST. Node shell MST, session node pc63 EST = MST + 2 h, HBase logs and `t=` epoch values UTC = MST + 7 h; every reading is after the freeze) |
| Node (CloudLab name and type) | `pc75` (`node3` of `jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held by `jingsong-hbase-s4 o8` throughout (checked at the start of every script) |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`; its own `javac`, `jcmd`) |
| Build tool | Apache Maven 3.6.3 (online); no Ant (HBase) |
| Local source copy | `copy-source.sh pc75:$B/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at HEAD `01a9ec90d` ([`run1/copy-source.log`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/copy-source.log)); distribution: copy of the node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` (`-Dhadoop.profile=3.0`, Hadoop 3.4.3 jars) |
| Case-file commit / harness commit | case file as filed (sha256 `f84ece56…`, unchanged in the repository at the end of the run), frozen amended copy `37f06d39…`; harness uncommitted (filed by the coordinator) |
| Storage and JVMs | `/mydata` (local disk). Unit: surefire JVM `-Xmx2200m -Xms1000m`, PS Scavenge / PS MarkSweep (`MUXCAP-JVM`, `MUXSTALL-JVM` lines). Cluster: pseudo-distributed (HQuorumPeer, HMaster, HRegionServer as separate JVMs), rootdir/WAL/ZooKeeper data under `$RUN/tmp` on the local FS; ZK and master `-Xmx1G`, RegionServer `-Xmx1G … -Xmx2g` (last wins), CMS (as `bin/hbase` sets on JDK 8) — [`run1/cluster/cluster-run.log`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/cluster-run.log); client `-Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary -XX:+ExitOnOutOfMemoryError` (`JVM` line of each `.out`) |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize-run1/` (`logs/` script and Maven logs, `unit/`, `cluster/out/` readings and filtered histograms, `cluster/logs/` HBase daemon logs, `cluster/conf/`, `harness/`, `calib/`); 1.0 MB after trimming (source copy, distribution copy, HBase data, surefire XML and the unfiltered class histograms deleted) |

## 3. Runbook defects

None. Every departure from the filed runbook was made before the freeze as amendments A1, A2, A3, A5, A7–A9 (no build,
Proxy stub, warm-up, one U2 class with two tables, built distribution, `MuxCap` in the client package, control exits
without its drain, 30 s stop limit). Harness note with no effect on a reading: `analyze.py` was written after the
freeze; it copies the frozen numbers of [`run1/predictions.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/predictions.txt) and the A4/A6/A10/A11 rules and changes none.

## 4. Run 1

**Scope:** unit tier U1 (6 tests) and U2 (2 tests), one class run each; cluster tier Phase A at C = 1,000 / 10,000 /
50,000 / 1,000,000 and Phase B at C = 1,000 / 10,000 / 1,000,000. **Command logs:**
[`run1/unit/unit-run.log`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/unit/unit-run.log),
[`run1/cluster/cluster-run.log`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/cluster-run.log); frozen checks applied by `analyze.py`:
[`run1/analyze.out`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/analyze.out) (every check PASS).

### 4.1 Readings

**Unit tier** (N = 20,000 Puts, 8 KiB value; b_u = 8,584 B per entry; heapDelta = used heap after GC, after − before the workload):

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire counts | U1 `Tests run: 6, Failures: 0, Errors: 0`; U2 `Tests run: 2, Failures: 0, Errors: 0` | [`run1/unit/U1/surefire.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/unit/U1/surefire.txt), [`run1/unit/U2/surefire.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/unit/U2/surefire.txt) |
| U1 C = 1 | accepted 1, rejected 19,999, qA 1, buffered 1; heapDelta −531,544 B (band ±8.4 MB around 8,584); dClear 648 | [`run1/unit/U1/readings.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/unit/U1/readings.txt) |
| U1 C = 100 | accepted 100, rejected 19,900, qA 100, buffered 100; heapDelta −404,120 (band [−7.55, 9.26] MB); dClear 858,552 (= 100.02 × b_u) | same |
| U1 C = 10,000 | accepted 10,000, rejected 10,000, qA 10,000, buffered 10,000; heapDelta 85,168,384 (model 85,840,000, band [75.7, 95.9] MB); dClear 85,998,984 | same |
| U1 control C = MAX | accepted 20,000, rejected 0, qA 20,000; heapDelta 171,772,816 (model 171,680,000, +0.05 %); dClear 171,999,984 | same |
| U1 C = 100, two servers | acceptedA 100, acceptedB 100, rejected 19,800, qA 100, qB 100, buffered 200 (`{rs-a=100, rs-b=100}`); heapDelta 1,371,216 (model 1,716,800) | same |
| U1 C = 0 | `put` threw `java.lang.IllegalArgumentException` | same |
| U2 C = 1,000 | wave 1 accepted 1,000 in 78.8 ms; accepted 2,000, buffered 2,000, queue 1,000, k 1,000 (first batch at the server 1,000); after release rows 2,000, failed 0 | [`run1/unit/U2/readings.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/unit/U2/readings.txt) |
| U2 C = 5,000 | wave 1 5,000 in 87.4 ms; accepted 10,000, buffered 10,000, queue 5,000, k 5,000 (at server 5,000); rows 10,000, failed 0 | same |

**Cluster tier** (N = 100,000 Puts, 10 KiB value; b_c = 10,632 B; census = `jcmd GC.class_histogram` live objects, MEASURE − BASELINE):

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| all | validity | HBase, region, client | 1 active master, 1 server; one `muxcap` region in every run (same region for Phase A; one new region after each truncate); every client `exit 0`, `DONE` | [`cluster-run.log`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/cluster-run.log), `START` lines of [`A-1000.out`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/A-1000.out) … |
| 1,000 | A | accepted / rejected / queue = buffered / k | 1,000 / 99,000 / 1,000 / 0 | [`A-1000.out`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/A-1000.out) |
| 1,000 | A | census Δ`PutStatus` / Δ`Put`; dEnd (d0) | 1,000 / 1,000; 10,649,256 B (model 10,632,000; d0 10,675,512) | [`A-1000-hist0.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/A-1000-hist0.txt), [`A-1000-hist1.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/A-1000-hist1.txt), `A-1000.out` |
| 10,000 | A | counts; census; dEnd (d0) | 10,000 / 90,000 / 10,000 / 0; 10,000 / 10,000; 106,481,256 (model 106,320,000; d0 106,512,312) | `A-10000.out`, `A-10000-hist{0,1}.txt` |
| 50,000 | A | counts; census; dEnd (d0) | 50,000 / 50,000 / 50,000 / 0; 50,000 / 50,000; 532,401,456 (model 531,600,000; d0 532,432,312) | `A-50000.out`, `A-50000-hist{0,1}.txt` |
| control 1,000,000 | A | counts; census; dEnd (d0) | 100,000 / 0 / 100,000 / 0; 100,000 / 100,000; 1,064,802,696 (model 1,063,200,000; d0 1,064,828,744) | `A-1000000.out`, `A-1000000-hist{0,1}.txt` |
| 1,000 | B | stop; wave 1; accepted = buffered; queue; k | RS state `Tl`, stopped 5.95 s; wave 1 1,000 in 72 ms; 1,225 = 1,225; 1,000; 225 | [`B-1000.out`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/B-1000.out), `cluster-run.log` |
| 1,000 | B | census; d0; after resume | Δ`PutStatus` 1,225, Δ`Put` 1,225; d0 13,117,584 (1,225 × b_c = 13,024,200; band [−12.1, 32.4] MB); buffered 0, failed 0, rows 1,226 | `B-1000-hist{0,1}.txt`, [`B-1000.count.out`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/B-1000.count.out) |
| 10,000 | B | stop; wave 1; accepted = buffered; queue; k | `Tl`, 5.72 s; wave 1 10,000 in 601 ms; 10,361 = 10,361; 10,000; 361 | `B-10000.out`, `cluster-run.log` |
| 10,000 | B | census; d0; after resume | 10,361 / 10,361; d0 110,433,384 (10,361 × b_c = 110,158,152; band [85.0, 131.1] MB); buffered 0, failed 0, rows 10,362 | `B-10000-hist{0,1}.txt`, `B-10000.count.out` |
| control 1,000,000 | B | stop; accepted = buffered; queue; k; census; d0 | `Tl`, 7.33 s; 100,000 = 100,000; 99,988; 12; 100,000 / 100,000; d0 1,064,827,760 (band [1,038.0, 1,080.1] MB) | `B-1000000.out`, `B-1000000-hist{0,1}.txt` |
| 1,000 / 10,000 / control | B | NMT `Internal` (no band, A10) | 36,634 → 36,703 KB; 36,614 → 40,994 KB; 36,636 → 41,510 KB | `B-*-nmt{0,1}.txt` |
| — | — | RegionServer log | one `Large batch operation detected (greater than 5000) … Requested Number of Rows: 10000` (the C = 10,000 queue drained after resume); no ERROR, no session expiry, no request-too-big | [`rs-log-large-batch.txt`](perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous/run1/cluster/rs-log-large-batch.txt), end of `cluster-run.log` |

### 4.2 Conclusion and logic

1. **Validity** — Unit: U1 6/0/0 and U2 2/0/0, surefire JVM as A1 (`-Xmx2200m -Xms1000m`, Parallel GC) [observed: `unit/U1/surefire.txt`, `unit/U2/surefire.txt`, `MUXCAP-JVM`/`MUXSTALL-JVM` lines]. Cluster: HBase up with one RegionServer, one region per run, every client `JVM` line `-Xmx3g`, G1, `DONE` and exit 0; Phase B stops 5.72–7.33 s (≤ 30 s, A9) with the RegionServer in state `Tl` before and after [observed: `cluster-run.log`, `*.out`]. The limit was reached and passed in every capped run (rejected 10,000–99,000) [observed: same]. Hold-fixed: N, Put shape, flush period (600 s in A — `k = 0`, no row written; 100 ms in B), JVM flags identical across C [observed: `START`/`JVM` lines]. **Valid.**
2. **Readings** — No gap or outlier. Every count equals A4/A10 exactly; heap readings sit within 0.2 % of the model in every capped and control run except U1 at C = 1/100/two-servers, where the model (≤ 1.7 MB) is below the GC noise and the readings (−0.53, −0.40, +1.37 MB) are inside the frozen ±8 MiB [observed: `analyze.out`]. Phase B's k (225, 361, 12) is below W: the worker's first drain fell early in wave 1, as A10 anticipated; U2's k equalled C [observed: `WAVE1`/`MEASURE` lines].
3. **Matched row** — Unit **W1**: 6/0/0 and 2/0/0; U1 counts exact at all five settings, heapDelta in band (control included), C = 0 throws; U2 accepted = buffered = k + C (2,000; 10,000), queue = C, 1 ≤ k ≤ C, rows = accepted, failed 0 [observed: `unit/U1/readings.txt`, `unit/U2/readings.txt`, `analyze.out`]. Cluster **V1**: validity (part 1); Phase A counts, census and dEnd bands at all four C; Phase B accepted = buffered = k + C with queue = C (1,225; 10,361), control 100,000 with queue N − k, census exact, d0 in band, after resume buffered 0 / failed 0 / rows = accepted + 1 (1,226; 10,362) [observed: `cluster/*.out`, `*-hist*.txt`, `*.count.out`, `analyze.out`].
4. **Excluded rows** — W2/V2 (Refuted — does not cap): no accepted > C per server (U1, A), no accepted > k + C (U2, B), Δ`PutStatus` never above accepted and Δ`Put` never above accepted, no heapDelta above its "Refuted if" value (largest capped U1 −0.40 MB vs ≥ 85.8 MB), heapDelta(10,000) 85.2 MB < control − 8 MiB = 163.4 MB, dEnd(10,000) 106 MB and dEnd(50,000) 532 MB < control − 8 MiB = 1,056 MB [observed: `analyze.out`]. W3/V3 (Partial): no heap band missed [observed]. W4/V4 (Not confirmed): k ≥ 1 in every stall run (1,000; 5,000; 225; 361; 12), rows = accepted (+1 warm-up), failed 0, control reached N with its heap in band, stops ≤ 30 s [observed]. W5/V5 (Invalid): all tests ran, HBase up, one region [observed].
5. **Observed vs. inferred** — Inferred: (a) `put` returning `false` is the `offer` capacity branch at `HTableMultiplexer.java:196` and not another `false` path (`maxAttempts ≤ 0` at `:178`, a null location or an `IOException` at `:188-199`): maxAttempts is 16 > 0, the location is cached and non-null (every accepted Put used it), and the rejected count equals exactly N − C at every C, which no other path would produce; (b) the in-flight batch is held by the worker blocked on the stalled RPC: k = `currentProcessingCount` is non-zero only while the RegionServer is stopped (U2: latch; B: SIGSTOP) and drops to 0 with every row delivered after release.
6. **Deviations and gaps** — None in the runbook after the frozen amendments. Not exercised (outside B1 or not driven): the retry path (`hbase.client.max.retries.in.queue`), more than one RegionServer at the cluster tier (the unit two-server run covers per-server), Put sizes other than 8/10 KiB (the cap is a count; bytes scale with Put size by source, A2 of the case), the control's post-resume drain (A8). The unfiltered class histograms were deleted on the node at trimming; the filtered ones (the observed classes and totals) are kept.
7. **Core question** — Usage followed the constraint: the number of Puts a multiplexer holds per RegionServer was exactly min(offered, C) with the drain off, and exactly k + C ≤ 2C with one batch stalled in flight, the surplus being refused by `put` (parts 1, 3). The client's real heap followed: 0.86 / 85 / 172 MB at C = 100 / 10,000 / unbounded in the unit JVM, and 10.6 / 106 / 532 / 1,065 MB at C = 1,000 / 10,000 / 50,000 / unbounded in a real client against a real cluster, each within 0.2 % of C × 10,632 B, with no live trace of the rejected Puts (parts 3, 4). The constraint caps client heap held by buffered Puts, as a count bound (bytes = count × Put size).

**Conclusion (one line):** unit W1 — confirmed; cluster V1 — confirmed (**Confirmed — caps** at both tiers).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/U1/surefire.txt` (`Tests run: 6, Failures: 0, Errors: 0`), `unit/U2/surefire.txt` (`2, 0, 0`), both JVM lines; `cluster-run.log`: `HBase up … 1 servers`, `list_regions` one row, `RS … stopped … state Tl`, `stopped for 5.95 / 5.72 / 7.33 s`, every `client exit 0`, `java left: []`, `ports left: []` |
| 2. Readings | yes | Re-read every `RESULT`/`MEASURE`/`END`/`AFTER` line against `predictions.txt`; recomputed by hand A-50000 dEnd − model = 532,401,456 − 531,600,000 = +801,456 (0.15 %); B-10000 10,361 × 10,632 = 110,158,152 vs d0 110,433,384 (+275,232, = 762 B per in-flight Put) |
| 3. Matched row | yes | Histogram lines re-read: `A-10000-hist1.txt` has `10000 … Put`, `10000 … HTableMultiplexer$PutStatus`; `A-10000-hist0.txt` has no `Put`/`PutStatus` line (0); `B-10000-hist1.txt` 10,361 of each; `B-1000.count.out` `1226 row(s)`, `B-10000.count.out` `10362 row(s)` |
| 4. Excluded rows | yes | V2's control comparison and W2's "Refuted if" re-derived from the readings; the only near threshold is none (largest capped/control ratio 0.50 at C = 50,000, by design) |
| 5. Observed vs. inferred | yes | (a) source re-read: `HTableMultiplexer.java:177-202` — the other `false` paths need `maxAttempts ≤ 0`, `loc == null` or an `IOException`, none of which can give exactly N − C rejections at three different C with the same workload; (b) `:451-453, :548-555, :621`: `currentProcessingCount` is set at drain and reset after `waitUntilDone`, and `AFTER buffered=0` with rows = accepted + 1 |
| 6. Deviations and gaps | yes | the gaps listed do not touch B1's claim; the deleted unfiltered histograms are not cited (the filtered files hold every cited line) |
| 7. Core question | yes | the steps follow B1: operand bound at C (U1, A) → overshoot bounded at k + C ≤ 2C (U2, B) → real heap and object census follow C, control moves |

### 5.2 Run 2?

**No** (2026-12-08): every conclusion rests on observed readings that match exact frozen predictions at both tiers, the
two inferred statements are settled from source and the run's own counts, and the result neither refutes the case nor
confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps) — both tiers settle (Confirmed) and agree.

**Claim tested (B1):** for a fixed Put size, the number of Puts an `HTableMultiplexer` accepts and holds for one
RegionServer is at most `perRegionServerBufferQueueSize` while nothing is being sent, and at most 2 ×
`perRegionServerBufferQueueSize` while one batch is in flight; further offers return `false`, and the client heap
retained by buffered Puts scales with the value (≈ accepted × `Put.heapSize()`), not with the number of Puts offered.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A6 row W1) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A11 row V1) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); the file's own controls held: C = `Integer.MAX_VALUE` (unit,
172 MB) and C = 1,000,000 (cluster, 1,065 MB) moved the heap by N × b with the identical workload.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first).**
- **Dropped Puts are not counted as failed.** With the queue full, 99,000 Puts were refused (A-1000) and
  `getTotalFailedCounter()` stayed 0 (`failed=0` in every `MEASURE` line), although the status class's javadoc
  (`HTableMultiplexer.java:250-251`) says it reports "the number of the failed (dropped) requests"; only the
  caller's `false` / `failedPuts` list records them (source: the counter moves only at `:502` and `:636`).
- **The stalled-batch overshoot is timing-dependent.** The worker's first drain falls wherever its 100 ms tick lands
  in a burst: k = 225 and 361 at W = 1,000 and 10,000, and 12 for the control, so the live count was k + C, between
  C + 1 and 2C (U2 happened to give k = C).
- **A drained queue is one multi request.** With C = 10,000 the RegionServer logged `Large batch operation detected
  (greater than 5000) … 10000` (HBASE-18023 warning); by source a queue of C × Put size above
  `hbase.ipc.max.request.size` (256 MB) would fail whole into the retry path (not run, A8).
- The serialized in-flight batch is not on the client heap: d0 exceeded accepted × b_c by only 93 KB and 275 KB for
  k = 225 and 361 (≈ 0.4–0.8 KB per in-flight Put); NMT `Internal` grew by ≤ 4.9 MB.

**Feedback filed:** case file section D (in `case-amended.md`, for the coordinator to file) with the verdicts, the
outcome class and amendments A1–A11; no section amended by the result (nothing refuted). Not on the retry list: the
class is strong and no design defect touched the verdict.

**Node state after the run (2026-12-08 01:20 EST):** no java process and no listener on 2181/16000/16010/16020/16030
on `pc75` (checked by the script's teardown and by hand); run folder trimmed to 1.0 MB; node lock left for the
coordinator.
