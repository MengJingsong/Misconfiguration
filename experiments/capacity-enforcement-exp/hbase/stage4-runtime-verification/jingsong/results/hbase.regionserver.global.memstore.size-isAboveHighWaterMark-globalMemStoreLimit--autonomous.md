# hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous — stage-4 results  <!-- file: results/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.md -->

> **Case:** [`hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-12-10
>
> **Outcome class:** true positive — estimate `positive`; unit Confirmed — caps and cluster Confirmed — caps: writers blocked at the global high-water mark in every stalled arm and the accounted memstore peaked at limit + 2.2–2.8 MB (unit, fractions 0.1/0.2/0.3) and limit + 3.5–12.4 MB (cluster, 0.2/0.4 default/0.6), with live MSLAB chunk memory at the block 0.933–0.938 × limit, scaling 1 : 2 : 3 with the knob ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e;
> the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: `hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous/run1/`. Harness:
`../harness/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Case file at commit `dd20d6e3b` (repo HEAD `c1660d815` when the run started). As filed sha256 `74a952f5038282da6454057b16751bba3d59099f0d86782f98e74cf4f9a98527`; after amendments A1–A5 (2026-12-10) **frozen sha256 `f30fe0643fb70c1acc3c155fbe95370cd3708073dfacfae1c29b7371c5ae18cc`** (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`: frozen 2026-12-10 07:57:06 UTC, before any run-1 reading) |
| **Harness** | `harness/…/`: `TestGlobalMemStoreLimitCap.java` (unit probe), `SlowFlushObserver.java` (B3a coprocessor), `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `push.sh`, `freeze.sh`, `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/`, `measure-lib.version` |
| **Tiers and values** | Unit (B2): fraction 0.1, 0.2, 0.3 with a 20 s preFlush stall, control 0.2 without stall; `-Xmx3g` (Parallel GC, MXBean max 2,863,661,056 B). Cluster (B3): 0.2, the shipped default 0.4 (key unset), 0.6 with a 30 s preFlush stall, control default without coprocessor; RS `-Xms3g -Xmx3g` G1 (max 3,221,225,472 B) |
| **Audit bottom line** | **Ready after amendments** — 2026-12-10 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer heap held by memstores |
| A. Core question | knob varied, ≥ 3 values incl. default | Met (A3) | unit 0.1/0.2/0.3 (no default; 0.4 would not fit a mini cluster in 3 GB); cluster 0.2/0.4/0.6, A3 leaves the key unset in the 0.4 arm so the shipped default is the one tested |
| A. Core question | real resource measured, not only the counter | Partly → Met (A4) | unit: accounting only (gap named in B2d); cluster: B3d's `GC.heap_info used` is TLAB- and task-monitor-sensitive, A4 reads live `OnheapChunk` count (MSLAB chunk memory) at the block |
| A. Core question | usage driven to the limit and past it | Met | unit writes 1.5 × limit, cluster 3.4 GB ≥ 1.75 × the largest limit; a preFlush stall makes the mark reachable |
| B. Logic | each step says what it establishes | Met | B2g/B3g |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A2, A4) | B2f assumed G1 heap sizes (surefire runs Parallel GC); bands frozen with their resolution |
| B. Logic | every plausible outcome has a conclusions row | Met | exceeds limit + overshoot, flat, counter capped but real heap grows, limit never reached, other cap, OOM |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | B1/B2 and C1/C2 at three limits; disallow = `Blocking updates` lines + `updatesBlockedMsHighWater` / `updatesBlockedTime` |
| B. Logic | alternative explanations and their controls | Met | B2h/B3h: per-region block (flush size 4 GiB, `tooBusy`/`blockedRequestCount` 0), WAL-count flush (maxlogs 1000), tuner off, no-stall controls |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A3) | `@ParameterizedTest` + `mvn install` + `start-hbase.sh` (ssh to localhost fails); PE's tiny-run table could split; (b) timing by hand |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A3, A4) | JMX sampling and window, counts and their sources stated in A3/A4 |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | node build present (environment.md §3) |
| D. Runnable | workload arithmetic reaches the limit | Met | see A; data on `/mydata` (688 GB free), ≤ 7 GB per arm, deleted per arm |
| D. Runnable | load-bearing citations spot-checked | Met | `RegionServerAccounting.java:57,163` (limit, check), `MemStoreFlusher.java:709-792` (block loop under `synchronized(blockSignal)`, 5 s bound, logs), `:130-137` (limit log), `HRegion.java:2535-2557` (preFlush runs under the region read lock before `writestate.flushing`), `ChunkCreator.java:92-104,488` (data pool = 0.9 × limit), `RegionCoprocessorHost.java:361-370` (attribute properties reach the coprocessor conf), `PerformanceEvaluation.java:354-418` (`checkTable`) |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | One arm per surefire JVM, plain JUnit 5 `@Test`, no `mvn install`, `-Dsurefire.Xmx=3g` | A1, 2026-12-10 | runnable as written on the nodes; fresh heap per arm |
| 2 | Freeze unit bands on the run's own MXBean max (Parallel GC, not G1) | A2 | B2f's 322/644/966 MB assumed G1 |
| 3 | Pseudo-distributed via `hbase-daemon.sh`, G1 via `HBASE_OPTS`, non-default ports, default arm with key unset, one-region table with the coprocessor created by the shell | A3 | ssh to localhost fails; split would change the setting |
| 4 | Real heap = live `OnheapChunk` count at the block; (c) recorded only | A4 | TLAB and task-monitor noise (o16/o26/o44); (c) not needed for the claim |
| 5 | Verdict mapping per tier | A5 | |
| 6 | Stage 3: the unit tier's mini cluster runs 3 RPC handlers, so its overshoot is ≤ 3 batches, not 8; the no-stall controls also block on this hardware | left for stage 3 | readings in §4 |

**Analysis scripts at freeze** (`run1/analysis-scripts-at-freeze.sha256`; unchanged after the freeze, re-checked with `sha256sum -c` 2026-12-10 08:14 UTC):

| File | sha256 | Known-answer inputs (expected → actual) |
|---|---|---|
| `analyze_unit.py` | `f853d000ad77…` | real instcheck `uinst` (0.1, 5 s stall) → Confirmed ✓; all pass → Confirmed ✓; maxHeap > limit + 8 batches → Refuted ✓; limit never reached → Not confirmed ✓; `GMC-ERROR` → Not confirmed ✓; missing arm → Not confirmed ✓; `maxHeap=NA` → Not confirmed ✓; `tooBusy` 3 → Not confirmed ✓; wrong limit → Not confirmed ✓ |
| `analyze_cluster.py` | `e9a9565b6ddf…` | real instcheck IC2 (0.2, 30 s stall, 8 × 100,000 rows) → Confirmed ✓; real IC (old OOM grep matched `-XX:OnOutOfMemoryError`) → Not confirmed ✓; JMX ×1.2 → Refuted ✓; chunks high → Refuted ✓; chunks low → Partial ✓; Unblocking during (b) → Partial ✓; `heap-b` jcmd error → Partial ✓; M1 all NA → Not confirmed ✓; limit never reached → Not confirmed ✓; `Too many WALs` → Not confirmed ✓; PE unfinished → Not confirmed ✓ |
| `known_answer.py` | `10f974756546…` | 20/20 as expected (`run1/known-answer-results.txt`) |
| `TestGlobalMemStoreLimitCap.java` / `SlowFlushObserver.java` | `905bb2dce82f…` / `cb8e54f1aedd…` | pre-freeze instcheck (`run1/prefreeze/`) |
| `unit-run.sh` / `cluster-run.sh` / `chain.sh` / `push.sh` | `24c76c2502e4…` / `985d3db1cc54…` / `7b1d5d4763c4…` / `9ed75d02d501…` | end-to-end instcheck of both tiers; each band read by hand against `GMC-RESULT`, the surefire log, `Blocking updates …`, `Finished flush … heapSize ~…/<B>`, the M1 TSV and the live-heap JSON |

Pre-freeze fixes (no reading of run 1 existed): the `--classes` list of `jvm.py live-heap` is comma-separated (IC lost its heap readings); the OOM count matched the `-XX:OnOutOfMemoryError` JVM flag line; the MXBean JSON key is `HeapMemoryUsage.max`; the unit limit band moved from `[0.9, 1.0] × frac × 3 GiB` to `frac × heapMaxStart ± 0.1 %` (Parallel GC max is 0.889 × 3 GiB).

measure-lib: `jvm.py` `7905186297cf…`, `JmxAttach.java` `1a1f993cd366…`, `systems.json` `1c1b295a6963…` (`harness/measure-lib.version`). Used: `poll` (M1), `live-heap` ((a), (b), (c)), `jmx`, `wait-log`, `wait-exit`, `leftovers`.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (node MST; logs UTC; node0 EST). Freeze 07:57:06 UTC; unit 07:57–08:00 UTC; cluster 08:00–08:13 UTC |
| Node | `pc99` (CloudLab `node4`, jason92-326665), 32 cores, 125 GiB RAM, `/mydata` local disk |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (online, `-Dhadoop.profile=3.0`); no install from the case copy |
| Local source copy | `copy-source.sh` of `systems/hbase/source` (rel/2.6.7) into the run folder; probe added there; cluster tier used the node's built distribution `hbase-2.6.7` (Hadoop 3.4.3 profile), copied per run |
| Heap | unit: surefire `-Xmx3g -Xms1000m`, Parallel GC (MXBean max 2,863,661,056 B); cluster RS `-Xms3g -Xmx3g` G1 (MXBean max 3,221,225,472 B), master/ZK/PE `HBASE_HEAPSIZE=1g`, G1 |
| Storage | `/mydata` (local) |
| Full logs | `pc99:/mydata/jingsong-s4-hbase/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit-run1/` (trimmed to 4.8 MB: unit readings and gzipped surefire output, per-arm cluster conf, gzipped daemon logs, samplers, live-heap JSON, marks) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version |
|---|---|---|---|---|---|---|
| 1 | pre-freeze instcheck | B3e (instrument) | `jvm.py live-heap --classes` takes one comma-separated list; IC's (a)/(b)/(c) readings failed | comma list in `cluster-run.sh`; instcheck rerun (IC2) | 2026-12-10, before the freeze | frozen version |

No defect during run 1.

## 4. Run 1

**Scope:** all unit and cluster arms of §1. **Command log:** `run1/unit/unit-run-arms-main.log`, `run1/cluster/cluster-run.log`, `run1/chain.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/readings.txt`, `run1/unit/analyze_unit.out`, per arm `run1/unit/<arm>/log-lines.txt`). `batchHeap` = 1,035,200 B in every arm; 3 RPC handlers in the mini cluster.

| Arm | limit (lowMark) | maxHeap (band) | over limit | blockedMs / Blocking lines | tooBusy | Result |
|---|---|---|---|---|---|---|
| u01 0.1, 20 s | 286,366,112 (272,047,808) | 288,826,792 ([lowMark, 294,647,712]) | 2,460,680 B = 2.38 batches | 64,428 / 3 | 0 | PASS |
| u02 0.2, 20 s | 572,732,224 (544,095,616) | 575,577,192 ([lowMark, 581,013,824]) | 2,844,968 B = 2.75 | 67,118 / 3 | 0 | PASS |
| u03 0.3, 20 s | 859,098,368 (816,143,424) | 861,292,392 ([lowMark, 867,379,968]) | 2,194,024 B = 2.12 | 69,648 / 3 | 0 | PASS |
| uctl 0.2, no stall | 572,732,224 | 575,577,192 (≤ 581,013,824) | 2,844,968 B | 4,475 / 3 (recorded) | 0 | PASS |

All 4 arms valid (`limit` = `frac × heapMaxStart` within 51 B (float rounding), `tuneOn=false`, 0 `Too many WALs`, one region, rows as planned, surefire `Tests run: 1, Failures: 0, Errors: 0` each), 13/13 bands pass → `UNIT-VERDICT Confirmed — caps`. maxHeap ratio 1.00 : 1.99 : 2.98; maxData < maxHeap in every arm (recorded).

**Cluster tier** (`run1/cluster/analyze_cluster.out`; per arm `run1/cluster/<arm>/`). limit from the float computation: 644,245,120 / 1,288,490,240 / 1,932,735,360 B (log `globalMemStoreLimit=614.4 M / 1.2 G / 1.8 G`).

| Knob | Arm | M1 max `memStoreHeapSize` (C1 ≥ / C2 ≤) | Blocking lines; `updatesBlockedTime` (C3) | Δ`OnheapChunk` at (b) × 2 MiB (C4 band) | Recorded only |
|---|---|---|---|---|---|
| 0.2 | C02 | 656,666,728 = 1.019 × limit (612,032,864 / 711,353,984) PASS | 40; 739,119 ms PASS | 288 chunks = 603,979,776 = 0.9375 × limit ([547.6, 711.4] MB) PASS | max flush snapshot 656,658,672 B; Δ live Total (b) 1.011 × limit; 6 flushes; PE 105 s |
| 0.4 (default, unset) | C04 | 1,296,734,536 = 1.006 × limit (1,224,065,728 / 1,355,599,104) PASS | 16; 531,277 ms PASS | 574 = 1,203,765,248 = 0.934 × limit ([1,095.2, 1,355.6] MB) PASS | snapshot max 1,296,726,480; Δ Total 1.001 × limit; PE 84 s |
| 0.6 | C06 | 1,939,712,584 = 1.004 × limit (1,836,098,592 / 1,999,844,224) PASS | 8; 290,736 ms PASS | 860 = 1,803,550,720 = 0.933 × limit ([1,642.8, 1,999.8] MB) PASS | snapshot max 1,939,704,528; Δ Total 0.998 × limit; PE 56 s; no OOM |
| 0.4 control, no stall | CCTL | 1,142,006,568 ≤ 1,355,599,104 PASS | 16; 52,209 ms (recorded) | (b) 574 chunks (recorded) | snapshot max 1,238,584,848; PE 24 s |

All arms valid (MaxHeap 3,221,225,472; 0 too-busy, 0 `Too many WALs`, 0 `too many store files`, 0 OOM; 8/8 PE clients finished; table never recreated; `tuneOn=false`; `blockedRequestCount` 0; 58–173 valid M1 samples, 0 NA; coprocessor loaded in stalled arms). (b) taken inside the first plateau in every stalled arm (`b-meta.txt`: 0 `Unblocking` lines before and after the reading). → `CLUSTER-VERDICT Confirmed — caps`.

After the final flush (c), live chunks = 276 / 552 / 829, exactly the logged data-pool `max count` (`limit × 0.9 / 2 MiB`): Δ(c) = 0.879–0.893 × limit stays held (recorded only).

### 4.2 Conclusion and logic

1. **Validity** — every arm valid: the knob reached the code [observed: `run1/unit/readings.txt` limit = frac × heapMaxStart; `run1/cluster/C0*/limit-lines.txt`]; per-region cap, WAL-count flush, tuner excluded [observed: `tooBusy=0`, `blockedRequestCount` 0, `counts.txt`, `GMC-LOG` lines]; the limit was reached in every stalled arm [observed: B1/C1 PASS in `analyze_*.out`].
2. **Readings** — the unit overshoot stayed ≤ 2.75 batches because the mini cluster has 3 handlers (handlers 0–2 in `run1/unit/u0*/log-lines.txt`) [observed]. The no-stall controls blocked too (3 lines unit, 16 lines cluster) [observed: `run1/unit/uctl/log-lines.txt`, `run1/cluster/CCTL/counts.txt`]: flushes are slower than 8 writers on this node; the CCTL M1 max (0.886 × limit) under-reads the snapshots (1,238,584,848 B, 0.961 × limit) because metrics2 caches ~10 s [inferred: lesson o77, snapshot exact from `m2-lines.txt`]. No other anomaly.
3. **Matched row** — B2g row 1 ("maxHeap in [lowMark, limit + 8 × batchHeap] for each delayed run, blockedMs > 0, `Blocking updates` lines present, ratio ≈ 1 : 2 : 3"): all hold [observed: `run1/unit/analyze_unit.out`]. B3g row 1 ("JMX max in [0.95 × limit, limit + 64 MiB], `Blocking updates` present, Δb ≈ limit, scaling ≈ 1 : 2 : 3"): all hold, Δb read as chunk memory 0.933–0.938 × limit (A4) [observed: `run1/cluster/analyze_cluster.out`].
4. **Excluded rows** — unit row 2 / cluster row 2 (exceeds the bound): max over limit ≤ 2.9 MB unit, ≤ 12.4 MB cluster [observed]. Row 3 (flat across fractions): maxima 1 : 1.99 : 2.98 [observed]. Cluster row 3 (counter capped, real heap ≫ limit): chunks ≤ 0.938 × limit, live Total ≤ 1.011 × limit [observed: `heap-*.json`]. Row "never reached": B1/C1 PASS [observed]. Too-busy/Too many WALs/OOM rows: counts 0 [observed].
5. **Observed vs. inferred** — the reading that chunk memory is "the real memstore heap" rests on MSLAB holding every cell's bytes (source, A4) and on Δ live Total agreeing with it within 8 % [observed: `REC … dTotal/limit` 0.998–1.011]. The CCTL JMX under-read is inferred (not used by any band).
6. **Deviations and gaps** — unit tier has no real-heap reading (as designed, B2d). Unit tier at 3 handlers tests an overshoot of ≤ 3 batches, not 8. Cluster default arm is the 0.4 key-unset arm (A3). No run 2.
7. **Core question** — usage followed the constraint: the accounted memstore peaked at the limit for 0.1/0.2/0.3 (unit) and 0.2/0.4/0.6 (cluster), within a few MB (parts 3, 4), and the real MSLAB heap at the block was 0.93–0.94 × limit at each value (part 3); the disallow branch fired (Blocking updates, blocked time) in every stalled arm (part 3). The key caps RegionServer memstore heap.

**Conclusion (one line):** B2g row 1 and B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `run1/unit/readings.txt` (heapMaxStart 2,863,661,056 × 0.1 = 286,366,105.6 vs limit 286,366,112), `run1/cluster/C02/counts.txt`, `C06/rs-heap-mxbean.json` max 3,221,225,472 |
| 2. Readings | yes | `run1/unit/u03/log-lines.txt` handler=0/1/2 only; `run1/cluster/CCTL/m2-lines.txt` snapshot 1,238,584,848 |
| 3. Matched row | yes | `run1/unit/analyze_unit.out`, `run1/cluster/analyze_cluster.out` re-read line by line; `C04/heap-b.json` 580 chunks vs `heap-a.json` 6 |
| 4. Excluded rows | yes | same files; `C02/m2-lines.txt` max snapshot 656,658,672 ≤ 711,353,984 |
| 5. Observed vs. inferred | yes | Δ Total vs chunks from `REC` lines; the one inferred statement is not used by a band |
| 6. Deviations and gaps | yes | A1–A4 in `run1/case-amended.FROZEN.md`; harness hashes re-checked (`sha256sum -c` OK) |
| 7. Core question | yes | steps follow B1 → B2g/B3g row 1 |

### 5.2 Run 2?

**No** — 2026-12-10. Every band reads an observed value with margin, no part rests on an inferred statement, and the result confirms the case.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive.

**Claim tested:** "On a RegionServer with on-heap memstores, the accounted global memstore heap size never exceeds `hbase.regionserver.global.memstore.size × MaxHeap` by more than the batches already admitted, because client writes block at that mark. The real live heap that memstores occupy follows that limit, scaling with the fraction." (B1)

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — caps (B2g row 1) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | Confirmed — caps (B3g row 1) | caps | run 1 + self-check | 2026-12-10 |

**Feedback filed:** the case file's section D (in `case-amended.md`, for the coordinator to file) and amendments A1–A5 (dated 2026-12-10).
