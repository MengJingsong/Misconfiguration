# hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous — stage-4 results  <!-- file: results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous.md -->

> **Case:** [`hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous.md) (queue order 59)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; run 2 not done)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive`, both tiers Confirmed — caps: the MOB file cache held exactly the predicted number of open readers at every C (max C+1, e.g. 46 of 400 files at C = 50 on a RegionServer), and the readers' file handles and live heap followed that count (≈ 0.55 MiB per reader on the RegionServer), while the C = 1000 control held all 400.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means B2f and B2g (unit) and B3f and B3g
> (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous/run1/`](hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous/run1/)
(written `run1/<file>` below). Harness: [`../harness/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous/`](../harness/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous/)
(written `harness/<file>` below).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository commit `bfec79492` (the case file's last commit; HEAD `1084d7886` at the start, `a6804e394` at the freeze, the case file unchanged), sha256 `fc9a88d27ba09908a62de541824200d068e4b1857ad2e8751439bb761c2b90c9`. After the audit's amendments A1–A8 (2026-12-08, before any reading): **frozen sha256 `d06748be658f9e35be73a826cd08bc1ab3781f976f72c752894b2b0b724c0ac3`** (`run1/case-amended.FROZEN.md`; `run1/FREEZE.txt`: 2026-12-08 23:01:35 EST = 21:01:35 MST node time, epoch 1796788895) |
| **Harness** | `harness/`: `TestMobFileCacheCap.java` (unit probe), `unit-run.sh`, `MobCapLoad.java` (cluster client), `cluster-run.sh`, `run1.sh` (run-1 chain), `prefreeze.sh`, `ic-unit.sh`, `ic-cluster.sh` (pre-freeze instchecks), `analyze_unit.py`, `analyze_cluster.py`, `make_known_answer.py` + `known-answer/` (inputs), `known_answer.py`, `amend.py` (writes A1–A8), `push.sh`, `fetch.sh` (copies the run-1 excerpts; written after the freeze, touches no reading), `measure-lib.version`. Not committed by this session (the coordinator files them) |
| **Tiers and values** | Unit (B2): `hbase.mob.file.cache.size` C = 0, 20, 50, 1000 (default, non-binding control); F = 200 MOB files of K = 2000 cells, two sequential passes. Cluster (B3): C = 0, 1000, 50, 200, then repeats 50 and 1000; F = 400 MOB files of K = 4000 cells, two passes of 400 single-row Gets per arm, fresh RegionServer per arm |
| **Audit bottom line** | **Ready after amendments** (A1–A8), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2: a count of open MOB readers with a derivable byte size (heap per reader) and open file handles |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 0/20/50/1000, B3b 0/50/200/1000 (1000 = default) |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → amended | B2d read heap with `MemoryMXBean` after `System.gc()` (TLAB-sensitive, lessons o16/o26) and B3d with `GC.heap_info`; A3/A6 use measure-lib `live-heap` (histogram Total) plus live instance counts and `/proc` fds |
| A. Core question | usage driven to the limit and past it | Met | F = 200 / 400 distinct files per pass against C ≤ 200; C = 1000 lets all F stay |
| B. Logic | each step says what it establishes | Met | B2g/B3g, B2h/B3h |
| B. Logic | prediction stated in numbers or a clear relation | Partly → amended | counts exact (A3 step 5 formula, checked by hand); heap only "≈ count × r" with r unknown and a ±30% relation: A3/A7 set per-arm heap bands from a trace of every retained copy, which found one the filed trace missed (the load-on-open blocks kept by `HFileInfo.blockIter`, ≈ 37 B per index entry) |
| B. Logic | every plausible outcome has a conclusions row | Partly → amended | no row for a missing reading or a missed side band: A4/A8 |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | the cache count follows C (max C+1) and the eviction branch fired (evicted counts 385/364 and 754/606 are exact predictions) |
| B. Logic | alternative explanations and their controls | Met | C = 0 floor, C = 1000 positive control, value-length check (MOB path taken), fresh JVM / RegionServer per arm, fd path filter |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → amended | `mvn install` from a case copy is not allowed; `start-hbase.sh` needs ssh to localhost; the 256 B block size fails the table sanity check; `ulimit -n` 1024: A1, A5 |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → amended | table names, WAL, warm-up, readiness, quiet waits before samples: A2, A5 |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | node pc89 has the setup build (environment.md) |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | unit ≈ 0.3 GB disk per method, ≤ 80 MiB held; cluster ≈ 1.2 GB MOB + ref data, ≤ 0.3 GiB held in a 2 GiB RegionServer |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MobFileCache.java:104-107, 136-170, 204-235, 241-257`, `CachedMobFile.java:44-50, 88-103`, `MobFile.java:114-127`, `HMobStore.java:403-432`, `HStoreFile.java:398-421, 593-598`, `HFileInfo.java:366-404, 492-496`, `HFileBlock.java:1425-1463`, `FSDataInputStreamWrapper.java:122, 151-163`, `HFileSystem.java:91-113` in `~/hbase-2.6.7` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Unit build/run without `mvn install`; one surefire fork per method; `ulimit -n`; repeat run recorded only | A1 (2026-12-08, pre-freeze) | install from a case copy is forbidden; the C = 1000 arm needs ~800 fds |
| 2 | Unit workload exact: table per arm, SKIP_WAL batches, one file per flush checked, discarded warm-up arm, concurrency recorded only | A2 | baseline lessons o2/o7; the MOB dir is per table |
| 3 | TLAB-free heap, live instance counts, fd listing; band every arm from a full retained-copy trace (index objects + load-on-open block copy + fixed part; 2 fds per reader on the checksummed local FS) | A3 | the filed band "≈ count × r" had no r; lessons o16/o26, retained-copy lesson |
| 4 | Exhaustive B2g rows applied by a frozen script | A4 | analysis-script freeze rule |
| 5 | Cluster runbook on these nodes (built distribution, daemons via `hbase-daemon.sh`, sanity-check bypass for 256 B blocks, readiness, warm-up on a non-MOB table, quiet waits) | A5 | runnable as written here; the sanity check was found in the pre-freeze instcheck |
| 6 | Cluster instruments (histogram + counts, JMX by attach, `/proc` fds; allocator metrics recorded only) | A6 | lessons o10–o12, o44 |
| 7 | Cluster bands from the trace (1 fd per reader on the RegionServer) | A7 | as 3 |
| 8 | Exhaustive B3g rows, analysis freeze | A8 | analysis-script freeze rule |
| 9 | A2/B1: name the second retained copy (load-on-open blocks held by `HFileInfo.blockIter` until reader close) in the per-reader footprint | left for stage 3 (finding, §8) | a source fact; the band was amended (A3) |
| 10 | B2a: `TestMobFileCache` is `SmallTests`, not Medium | left for stage 3 | wording only |

**Analysis scripts at freeze** (sha256 from `run1/FREEZE.txt`; known-answer outputs `run1/known-answer-results.txt`, inputs `harness/known-answer/`):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `harness/analyze_unit.py` | `560a0ed21526befa9157604757ef4ee3d61251bc9bedadcc78834e0c8686486d` | `known-answer/unit/`: pass → Confirmed / Confirmed; overshoot (max 30 at C = 20) → Refuted row 2 / same; leak (C = 50 fds 380) → Refuted row 3 / same; control-fail (C = 1000 holds 10) → Not confirmed row 4 / same; values-not-resolved → Not confirmed / same; missing p2 sample → Not confirmed / same; NA field → Not confirmed / same; heap band off by 12 MiB → Partial / Partial (every input carries a log-prefixed echo `... O59 ARM=… size=99999`, ignored). Real pre-freeze run (unit C = 5/0/1000, F = 30, K = 200; `run1/prefreeze/analyze_unit.pf.out`) → Confirmed / Confirmed, 30 PASS |
| `harness/analyze_cluster.py` | `3b4925b256c28a20e6c3d368bd9fd82ca34adef62e0dea63912c867466bb0fe5` | `known-answer/cluster/`: pass → Confirmed / Confirmed; overshoot (230 at C = 200) → Refuted row 2 / same; leak (C = 50 fds 380) → Refuted row 3 / same; control-fail → Not confirmed row 4 / same; client.txt missing → Not confirmed / same; JMX NA → Not confirmed / same; read failures → Not confirmed / same; fd band off (197 for 194) → Partial / Partial (every input carries an indented echoed `O59C … jmxCount=999`, ignored). Real pre-freeze run (cluster C = 0/5/1000, F = 30, K = 400; `run1/prefreeze/analyze_cluster.pf.out`) → Confirmed / Confirmed, 24 PASS |

The pre-freeze runs were also checked by hand: the live `CachedMobFile` count equals `getCacheSize()`/JMX `mobFileCacheCount`
at every sample, `HFilePreadReader` moves by exactly the cached count, `KeyOnlyKeyValue` by K+2 per cached reader
(402 at K = 400), the fd listing shows one data file and its `.crc` per reader in the unit tier
(`run1/prefreeze/unit/pf-all/ic5/p2.mobfds.txt`) and one data file per reader on the RegionServer, and the size
sequence of C = 5 (6 → 4, evicted 24 → 56) matches A3 step 5. A K = 2000 instcheck (`unit/ic4-c1000-k2000`, 10 readers)
gave 297.7 KB per reader, inside the A3 band [176 KB, 385.5 KB].

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (EST on pc63; node shells MST; Java logs UTC) |
| Node | `pc89` (CloudLab `node2` of `jason92-330682`), 32 cores, 125 GiB RAM, local `/mydata` |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the build, tests and daemons |
| Maven (no Ant for HBase) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc89:<run>/src` from the repository's `systems/hbase/source` (rel/2.6.7), repository HEAD `1084d7886` at the copy |
| Distribution | `/mydata/jingsong-s4-hbase/hbase-2.6.7` (node build, Hadoop 3.4.3 jars) copied to `<run>/hbase` |
| Case-file commit / harness commit | `bfec79492` / not committed (coordinator files it) |
| measure-lib | `jvm.py` sha256 `7905186297cf…` (`harness/measure-lib.version`) |
| Storage | local `/mydata` (ext4 on LVM) |
| Unit JVM | surefire default argLine: max heap 2,051,014,656 B, Parallel GC (`PS_Scavenge|PS_MarkSweep`, START lines) |
| RegionServer JVM | `HBASE_HEAPSIZE=2g` (MaxHeapSize 2147483648), CMS (logged per arm) |
| Full logs | `pc89:/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1/` (`run1.out`, `unit/run1*/`, `c-run1/logs`, `c-run1/readings/`) |

## 3. Runbook defects

None in run 1. The pre-freeze instcheck found two defects of the filed runbook, fixed before the freeze (no reading
existed): the family's 256 B block size is refused by the table sanity check on a real master (A5 g), and the shipped
start/stop scripts need ssh to localhost (A5 c). They are recorded as amendments, not run-1 defects.

## 4. Run 1

**Scope:** both tiers, every value. **Command log:** `run1/run1.out` (the chain `harness/run1.sh`, started
21:01:38 MST, right after the freeze).

### 4.1 Readings

**Unit tier** (`run1/unit/run1/lines-cap<C>.txt`, analysis `run1/unit/run1/analyze_unit.out`; surefire summaries
`run1/unit/run1/summary-cap<C>.txt`: Tests run 1, Failures 0, Errors 0 in each fork). F = 200 files, K = 2000 cells;
Δ = p2 − before.

| C | max size | size p1 / p2 | misses / evicted (p2) | live `CachedMobFile` / Δ `HFilePreadReader` (p2) | MOB fds (p2) | Δ live heap (p2) | band met? |
|---|---|---|---|---|---|---|---|
| 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 | 0.08 MiB | all (U1–U5, V1–V2) |
| 20 | 21 | 13 / 15 | 400 / 385 | 15 / 15 | 30 | 4.26 MiB | all |
| 50 | 51 | 44 / 36 | 400 / 364 | 36 / 36 | 72 | 10.16 MiB | all |
| 1000 | 200 | 200 / 200 | 200 / 0 | 200 / 200 | 400 | 56.38 MiB | all |

Pass 1 resolved 200 values of 512 B in every arm (`badValues=0`). Heap per cached reader: 297.7 KB (C = 20),
295.9 KB (C = 50), 295.6 KB (C = 1000); `indexSize()` per reader 192,280 B (recorded only). Recorded only: the
repeat run `run1-rep` gave the same counts in every arm and Δ heap 0.07 / 4.27 / 10.16 / 56.38 MiB
(`run1/unit/run1-rep/analyze_unit.out`, verdict line also Confirmed); the C = 50 concurrency pass (T = 16) reached a
maximum size of 57 with 0 errors (≤ C+1+T = 67, `run1/unit/run1/lines-cap50.txt` PASS3).

**Cluster tier** (`run1/c-run1/readings/samples.txt`, analysis `run1/c-run1/readings/analyze_cluster.out`, per arm
`client.txt`, `*.jmx.json`, `*.heap.json`, `p2.fds.txt`). F = 400 files, K = 4000 cells; Δ = p2 − base; each arm on
a fresh RegionServer (CMS, 2 GiB).

| Arm (C) | live `CachedMobFile` = JMX count p1 / p2 | JMX misses / evicted (p2) | Δ `HFilePreadReader` | MOB fds (p2) | Δ live heap | band met? |
|---|---|---|---|---|---|---|
| C0 (0) | 0 / 0 | 0 / 0 | 0 | 0 | 3.76 MiB | all (C1–C5, V1–V2) |
| C1000 (1000) | 400 / 400 | 400 / 0 | 400 | 400 | 213.81 MiB | all |
| C50 (50) | 36 / 46 | 800 / 754 | 46 | 46 | 28.17 MiB | all |
| C200 (200) | 198 / 194 | 800 / 606 | 194 | 194 | 105.41 MiB | all |
| C50r (50) | 36 / 46 | 800 / 754 | 46 | 46 | 28.18 MiB | all |
| C1000r (1000) | 400 / 400 | 400 / 0 | 400 | 400 | 213.70 MiB | all |

Every pass returned 400 values of 512 B and no exception (`client.txt`). Recorded only: Δ `KeyValue$KeyOnlyKeyValue`
= 400 × 4002 at C = 1000 (`samples.txt`); `ByteBuffAllocatorHeapAllocationBytes` +63 MB over the 400 opens of a pass
(≈ 157 KB per opened reader: the load-on-open blocks read into heap) while `ByteBuffAllocatorUsedBufferCount` stayed 1;
the RegionServer log prints `MobFileCache disabled` at C = 0 and the eviction statistics lines at C = 50/200
(`run1/c-run1/rs-mobfilecache.log`). Heap per cached reader after removing the C = 0 offset (3.76 MiB: ROW-bloom chunks
and background): ≈ 551 KB (C = 1000), ≈ 549 KB (C = 200), ≈ 556 KB (C = 50).

### 4.2 Conclusion and logic

1. **Validity.** The run was valid. Both passes resolved every MOB value at every C [observed: unit `lines-cap*.txt`
   PASS1 `badValues=0`; cluster `*/client.txt` `ok=400 bad=0`]. The baseline was clean (count 0, misses 0, MOB fds 0)
   in all 10 arms [observed: `analyze_unit.out`, `analyze_cluster.out` V2]. The limit was reached and passed: F = 200
   / 400 distinct files against C ≤ 200, with evictions in every binding arm (385, 364, 754, 606) [observed: same].
   Hold-fixed settings: the evict ratio was 0.5 (the size sequence matches only K0 = C/2) [inferred: the exact match
   of A3 step 5]; the period was 3600 s; the index max size was 1 MiB (single level: K+2 `KeyOnlyKeyValue` per reader)
   [observed: `c-run1/conf/hbase-site.xml`, `samples.txt`]; the heap was 2 GiB with CMS [observed: `run1.out` "RS heap
   flags"].
2. **Readings.** No gaps, NA samples or outliers. The repeat arms (unit `run1-rep`, cluster C50r/C1000r) match their
   first runs exactly on the counts and within 0.11 MiB on heap [observed: `run1-rep/analyze_unit.out`, `analyze_cluster.out`].
3. **Matched row.** B2g row 1, "Size, fds and heap delta match the table: C=20/50 stay ≤ C+1, C=1000 holds 200". The
   max size was 21 / 51, the sizes and counters were the exact predictions, the fds were 2 × size, and the heap was
   0.08 / 4.26 / 10.16 / 56.38 MiB, each inside its A3 band [observed: `analyze_unit.out`, all 40 bands PASS]. B3g row 1,
   "Count, fds, live `CachedMobFile` and Δ heap follow the table, with C=1000 holding about 400 readers". The count was
   0 / 400 / 46 / 194 / 46 / 400, never above C+1, and fds, readers and heap followed the count [observed:
   `analyze_cluster.out`, all 48 bands PASS].
4. **Excluded rows.** Row 2 (max size / count > C+1): the maxima were 21 ≤ 21, 51 ≤ 51, 36 / 46 ≤ 51 and 198 / 194 ≤ 201
   [observed]. Row 3 (operand capped but resource near the C = 1000 level): the C = 50 arms held 46 fds and 28.2 MiB
   against 400 fds and 213.8 MiB, and C = 20 held 30 fds against 400 [observed]. Row 4 (control failed): C = 1000 held
   200 / 400 readers [observed]. Heap-noise row: Δ heap at C = 0 was 0.08 / 3.76 MiB against 56 / 214 MiB at
   C = 1000 [observed]. NPE row (A3 6(e)): no exception in any pass [observed: `client.txt`]. Missing-reading rows: none
   missing.
5. **Observed vs. inferred.** The conclusion rests on observed counts and readings. Inferred: (a) that the eviction
   branch at `MobFileCache.java:219` is what limited the size. This is supported by the evicted counters matching the
   formula exactly, and by the RegionServer log's eviction statistics lines [observed: `rs-mobfilecache.log`].
   (b) That the heap per reader is the traced retained set. The `KeyOnlyKeyValue` count (K+2 per reader) and the
   allocator heap bytes (≈ 157 KB per opened reader) support it.
6. **Deviations and gaps.** None from the frozen runbook. The unit repeat (B2e.4) and the concurrency pass are recorded
   only, by A1/A2. Direct memory was not banded (A6): the allocator metrics showed no pooled buffer held. The scope is
   single-threaded reads. Overshoot under concurrency (A3 6(a)) was seen only in the recorded unit pass (57 at C = 50).
7. **Core question.** Usage followed the constraint. The number of MOB readers held open tracked C exactly (≤ C+1,
   parts 3–4), and the held file handles and live heap were proportional to that number at both tiers. A fixed workload
   of 200 / 400 files held 56 / 214 MiB uncapped and 4–28 MiB at C = 20–50 (parts 1, 3). The key caps the open MOB
   readers, and with them the heap and fds they retain. The cap is in readers, so the byte bound is C+1 times a
   per-reader footprint set by the MOB file's block count (§8 findings).

**Conclusion (one line):** B2g row 1 and B3g row 1 — confirmed (caps).

## 5. Self-check of run 1 — AI

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/run1/lines-cap*.txt` (PASS1 lines, `before` samples), each `run1/c-run1/readings/*/client.txt` (two `ok=400 bad=0` lines each) and `c-run1/conf/hbase-site.xml` (C, ratio 0.5, period 3600, index 1048576) |
| 2. Readings | yes | `run1-rep/analyze_unit.out` and the C50r/C1000r lines of `analyze_cluster.out` re-read; counts identical to the first runs |
| 3. Matched row | yes | Recomputed the unit sizes 13/15, 44/36, evicted 385/364 and the cluster 36/46, 198/194, 754/606 by hand from A3 step 5. They match `lines-*.txt` and `samples.txt`. Heap deltas recomputed from the `liveHeap` fields (e.g. C1000: 365,004,000 − 140,811,376 = 224,192,624 B) |
| 4. Excluded rows | yes | Every row of B2g/B3g (as amended A4/A8) checked against the same files, as listed in §4.2 part 4 |
| 5. Observed vs. inferred | yes | `rs-mobfilecache.log` holds 56 `MobFileCache Statistics … evicted files: 26` lines (26 = C+1−K0; 2 C = 50 arms × 29 evictions, minus the first print of each arm, which reports 0) and 5 `evicted files: 101` lines (C = 200: 6 evictions − 1) and `MobFileCache disabled` at C = 0. The `KeyOnlyKeyValue` deltas in `samples.txt` were re-read |
| 6. Deviations and gaps | yes | The frozen scripts' sha256 values (`FREEZE.txt`) were unchanged when run 1 used them (`run1.sh` ran the node copy pushed before the freeze). The test-class sha prefix `6115e0654c564d6e` in `run1.out` matches `FREEZE.txt` |
| 7. Core question | yes | Each step follows B1's claim: the count is capped at C+1 and fds/heap follow the count, not F. The C = 1000 control shows all F held |

### 5.2 Run 2?

**No** (2026-12-08). Every part holds from run 1's raw files. The conclusion rests on exact counts with two in-run
repeats, and the result confirms the case's claim; it refutes nothing and confirms no bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers settle and agree).

**Claim tested** (B1): with `hbase.mob.file.cache.size = C > 0` and a single-threaded read workload over F > C distinct
MOB files, the number of MOB file readers the RegionServer keeps open never exceeds C+1, and the retained heap and
open file handles stay at about count × per-reader footprint, not growing with F; with C ≥ F all F readers stay open
and heap and handles grow linearly with F.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — caps (B2g row 1; all 40 frozen bands met) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — caps (B3g row 1; all 48 frozen bands met in 6 arms) | caps | run 1 + self-check | 2026-12-08 |

**Findings beyond the verdict** (doc / upstream candidates):
1. **A second retained copy per cached reader.** `HFileInfo` keeps its `blockIter`, whose `blockTracker` holds every
   load-on-open block (serialized root index, meta index, file info) until the reader closes (`HFileInfo.java:119,
   374, 492-496`; `HFileBlock.java:1425-1463`). The blocks are read into heap (`HFileBlock.java:1436`). That is about
   37 B per data block next to the ~96 B of parsed index objects: ≈ 150 KB of the ≈ 550 KB per reader at 4000 blocks.
   Stage 3's footprint (A2) did not name it. Upstream candidate: free the iterator's blocks once the index is parsed.
2. **The cap is on readers, not bytes.** The heap per reader scales with the MOB file's block count (≈ 135 B per
   block plus ≈ 30–45 KB fixed). At the default C = 1000, files like these could hold ≈ 0.55 GB of heap, and larger
   MOB files more. `hbase-default.xml` describes the key only as "opened file handlers" (doc candidate).
3. **Local-filesystem detail.** The checksummed `LocalFileSystem` in a test region holds 2 fds per reader (data +
   `.crc`). The RegionServer's `HFileSystem` holds 1.
4. Under 16 concurrent openers the size reached 57 at C = 50 (recorded only), within the traced C+1+T overshoot.

**Feedback filed:** the case file's section D is written in `case-amended.md` (to be copied by the coordinator), with
amendments A1–A8 (dated 2026-12-08, all before any reading).

