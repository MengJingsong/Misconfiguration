#!/usr/bin/env python3
"""Writes case-amended.md from case-as-filed.md: the stage-4 audit amendments A1-A8 (2026-12-08, before any
reading), each placed next to the text it changes. Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys

src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()


def after(anchor, block):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + '\n\n' + block.strip('\n') + '\n', 1)


A1 = '''> **A1 (stage-4 audit, 2026-12-08, before any reading) — B2a/B2e runbook.** `mvn install` from a case copy is not
> allowed on the shared nodes, and the node holds the built 2.6.7 artifacts in `~/.m2`, so steps 2 and 3 of B2a and
> B2e.2 are replaced by: copy the source with `copy-source.sh pc89:<run>/src`, copy
> `TestMobFileCacheCap.java` (harness) into `hbase-server/src/test/java/org/apache/hadoop/hbase/mob/`, and run each
> method in its own surefire fork from that copy (`harness/unit-run.sh`):
> `mvn -B -pl hbase-server test -Dtest=TestMobFileCacheCap#cap<C> -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` (online; surefire's default argLine: about 2 GB heap, Parallel GC). Verdict
> inputs are the surefire counts and the `O59 ...` lines, not Maven's exit code. The shell raises `ulimit -n` to 65536
> (the node default 1024 is below what the C=1000 arm holds: 200 reference readers + 200 MOB readers, 2 fds each on the
> local filesystem). The test is tagged `MediumTests` (6-min JUnit timeout per class; `TestMobFileCache` itself is
> `SmallTests`, not Medium as B2a says). B2e.4 (repeat run) is kept as a second full run, `run1-rep`, and is
> **recorded only**: it is not banded and does not enter the verdict. B2e.3 reads the `O59 ...` lines of the per-method
> `-output.txt` (copied per arm before the next fork overwrites it).'''

A2 = '''> **A2 (2026-12-08, pre-freeze) — B2c workload made exact.** (a) Each method uses its own table `capt<C>` (the MOB
> directory is per table under one test root dir, so a shared name would mix arms). (b) Puts carry
> `Durability.SKIP_WAL` and go in `region.batchMutate` batches of 500 (no WAL sync per put; the MOB flush path is
> unchanged). (c) The test aborts unless each flush adds exactly one MOB file. (d) A discarded warm-up arm runs before
> the baseline: table `warm<C>` with its own `MobFileCache` of the same C, 3 files × 50 rows, pass 1 and pass 2, then
> `evictFile` for its 3 files (`shutdown()` alone leaves cached readers open), region closed. (e) Samples are taken at
> `before` (after the load and the warm-up), `p1` and `p2`. (f) The concurrency sub-run (B2c.7, C=50) is **recorded
> only**; B2f's concurrency line is not a band. The value-length check of pass 1 is counted (`badValues`) and printed
> before any assertion.'''

A3 = '''> **A3 (2026-12-08, pre-freeze) — B2d instruments and the retained-copy trace; B2f bands.**
> *Instruments* (`harness/TestMobFileCacheCap.java`, measure-lib `jvm.py` version in `harness/measure-lib.version`):
> `getCacheSize/MissCount/AccessCount/EvictedFileCount` (exact); max size after every open of a pass (exact);
> `/proc/self/fd` links containing `/mobdir/` (exact; each link is listed in `<phase>.mobfds.txt`); **live heap**:
> `jvm.py live-heap <own pid>` (GC.run + GC.run_finalization + `GC.class_histogram` Total, TLAB-free, resolution a
> few KB) with live instance counts of `CachedMobFile`, `HFilePreadReader`, `StoreFileReader`, `HStoreFile`,
> `KeyValue$KeyOnlyKeyValue` and the top 80 classes. `idxBytes` (sum of `indexSize()`), `MemoryMXBean` used and
> `refNot1` are **recorded only** (the MXBean reading counts TLABs: lessons o16/o26).
> *What one cached reader retains* (source trace, checked against the pre-freeze histograms of `harness/prefreeze.sh`):
> (1) the root data index as `Cell[]` of `KeyValue.KeyOnlyKeyValue` (40 B) + key `byte[]` (24-26 B keys, 40-48 B) +
> `long` offset + `int` size: 88-120 B per data block (`NoOpIndexBlockEncoder.readRootIndex`, `:226-249`), plus first
> and last key (≈ K+2 `KeyOnlyKeyValue` per reader, seen as 402 per reader at K=400); (2) **a second copy of the
> load-on-open section**: `HFileInfo.blockIter` (`HFileInfo.java:119,374`) keeps every block it read in
> `BlockIterator.blockTracker` (`HFileBlock.java:1425-1463`) until `HFileInfo.close()` → `freeBlocks()` at reader close
> (`HFilePreadReader.java:174`): the serialized root index (≈ 37 B per entry), meta index and file info, read with
> `intoHeap = true` (`HFileBlock.java:1436`), so they are heap `byte[]` in both tiers (the pre-freeze RegionServer
> showed `ByteBuffAllocatorHeapAllocationBytes` +~17 KB per opened reader at K = 400 and `UsedBufferCount` flat at 1);
> (3) fixed per reader: `HStoreFile`, `StoreFileInfo`, `StoreFileReader`/`HFilePreadReader`, `HFileInfo` with its
> file-info `TreeMap` (20 entries), `FixedFileTrailer`, `HFileContext`s, `FSReaderImpl`, the stream and its buffer, the
> Hadoop `IOStatistics` maps of the local input stream (≈ 20 `EvaluatingStatisticsMap` per reader), path strings:
> measured 32-38 KB; (4) open streams: unit tier **2 fds per reader** (`new HFileSystem(fs)` keeps the checksum stream:
> `ChecksumFSInputChecker` opens the data file and its `.crc`, `FSDataInputStreamWrapper.java:122,151-156`; seen in
> `mobfds.txt`). Not retained: data blocks (`cacheMobBlocks` false; the test region has no block cache); evicted
> readers (reference count 1 → 0 at `evict()`'s `closeFile`, `MobFile.sf` set to null, unreachable).
> *Bands* (frozen; applied by `harness/analyze_unit.py`; F = 200, K = 2000; size(n) by A3 step 5):
> U1 operand: max size seen = 0 / 21 / 51 / 200 and size after pass 1 / pass 2 = 0/0, 13/15, 44/36, 200/200 for
> C = 0 / 20 / 50 / 1000 (exact); U2 misses / evicted after pass 2 = 0/0, 400/385, 400/364, 200/0 (exact);
> U3 live `CachedMobFile` after pass 2 = size (exact) and Δ live `HFilePreadReader` (p2 − before) in [size, size+2];
> U4 MOB fds after pass 2 in [2·size, 2·size+2]; U5 Δ live heap (p2 − before) in
> [size·K·88 B − 4 MiB, size·(K·160 B + 64 KiB) + 4 MiB] (per entry: 88-120 B of objects + ≤ 40 B serialized copy;
> 64 KiB fixed allowance; 4 MiB JVM/instrument allowance: test-JVM background between two histograms in the
> pre-freeze runs moved < 0.3 MiB); validity V1 pass-1 `badValues` = 0, V2 `before` size 0, misses 0, MOB fds 0. For
> C = 1000 (size 200): Δ heap in [29.6, 77.5] MiB; for C = 50 (36): [2.0, 17.2] MiB; C = 20 (15): [−1.5, 9.5] MiB;
> C = 0: [−4, 4] MiB. The filed "≈ 15 MOB fds" etc. read as 2 per reader (A3 (4)).'''

A4 = '''> **A4 (2026-12-08, pre-freeze) — B2g completed.** The table is applied by the frozen `harness/analyze_unit.py` in
> this order: a missing or malformed reading → **Not confirmed**; `badValues` > 0 → **Not confirmed** (MOB path not
> taken); row 2 (single-threaded max size > C+1 at C = 20/50) → **Refuted**; row 4 (C = 1000 size after pass 2 < 150 or
> Δ heap < 0.5·F·K·88 B) → **Not confirmed**; row 3 (C = 20/50 MOB fds, Δ `HFilePreadReader` or Δ heap ≥ half the
> C = 1000 value) → **Refuted** (operand capped, usage not); all bands U1-U5, V1-V2 met → row 1 **Confirmed — caps**;
> otherwise **Partial** (a band missed, no refuting or control row applies). The filed row "Heap delta per reader much
> smaller than r_idx" is replaced by U5's lower bound (a miss makes the tier Partial). "Concurrent max size > C+1+T"
> is recorded only (A2 f).'''

A5 = '''> **A5 (2026-12-08, pre-freeze) — B3a/B3e runbook on these nodes.** (a) No source build: the node's built
> distribution (same 2.6.7, `-Dhadoop.profile=3.0`) is copied to `<run>/hbase` (environment.md §4) and run from there;
> `bin/hbase classpath` compiles `MobCapLoad`, with `lib/client-facing-thirdparty/log4j*` prepended at run time.
> (b) `RUN` is `/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2-run1/c-run1`
> (conf, logs, pids, root, wal, tmp, zk under it). (c) SSH to localhost fails, so `start-hbase.sh`/`stop-hbase.sh`
> are replaced by `hbase-daemon.sh start zookeeper|master|regionserver` and `hbase master stop --shutDownCluster` +
> `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit (measure-lib `wait-exit`). `jps` is replaced by
> measure-lib `pids`. (d) `ulimit -n 65536` (the RegionServer holds 400 reference readers, up to 400 MOB readers and
> ~300 jar handles; the node default is 1024). (e) `hbase-env.sh` as B3a (`HBASE_HEAPSIZE=2g`, managed ZK, log/pid
> dirs); `HBASE_OPTS` unset, so the RegionServer runs CMS on JDK 8 (logged per arm). (f) `hbase-site.xml` as B3a plus
> `hbase.mob.cache.evict.remain.ratio=0.5` written explicitly; it is rewritten in full at every start (no knob left
> from an earlier arm). (g) The family's block size 256 B is below the 1 KiB table sanity minimum
> (`TableDescriptorChecker`), so `create` sets the table value `hbase.table.sanity.checks=false` (found in the
> pre-freeze instcheck; the design's block size is kept). (h) The data is loaded once under C = 1000, then the arms run
> in the order C = 0, 1000, 50, 200, 50 (repeat, `C50r`), 1000 (repeat, `C1000r`) (B3e.3-4). (i) Readiness (B3e.3.4):
> a new "Master has completed initialization" line and a new "Opened mobcap," line in the (appended) logs after this
> start. (j) Per arm, before the baseline: a discarded warm-up `MobCapLoad warm` on a separate **non-MOB** table
> `o59warm` (20 puts, 20 gets; it warms the RPC/Get path without touching the MOB cache), then measure-lib `direct`
> once (starts the local JMX agent), 15 s quiet, then `base`; after each `read 400 1` pass, 25 s quiet (metrics period
> 5 s + 10 s JMX cache), then the sample (`p1`, `p2`). All steps are in `harness/cluster-run.sh` and `harness/run1.sh`.'''

A6 = '''> **A6 (2026-12-08, pre-freeze) — B3d instruments.** Per sample: live heap and live instance counts by measure-lib
> `live-heap` on the RegionServer (histogram Total after GC + finalization; `CachedMobFile`, `HFilePreadReader`,
> `StoreFileReader`, `HStoreFile`, `KeyOnlyKeyValue`); `mobFileCacheCount/MissCount/EvictedCount/AccessCount` by
> measure-lib `jmx` (attach; the same metrics2 values as `/jmx`); MOB fds = `ls -l /proc/<RS>/fd | grep -c /mobdir/`
> (full listing kept). **Recorded only:** `ByteBuffAllocatorUsedBufferCount/TotalBufferCount/PoolAllocationBytes/
> HeapAllocationBytes` (they would show a retained copy landing in pooled direct buffers; none is expected, since the
> load-on-open blocks are read into heap, A3 (2)), `allFds`, `KeyOnlyKeyValue`, `jstat`/
> `GC.heap_info` (dropped: the histogram Total is the heap reading), `du` of the MOB dir (logged at load).'''

A7 = '''> **A7 (2026-12-08, pre-freeze) — B3f bands (frozen; applied by `harness/analyze_cluster.py`; F = 400, K = 4000).**
> C1: live `CachedMobFile` **and** JMX `mobFileCacheCount` after pass 1 / pass 2 = 0/0, 400/400, 36/46, 198/194 for
> C = 0 / 1000 / 50 / 200 (exact; the repeats `C50r`, `C1000r` the same); C2: JMX misses / evicted after pass 2 =
> 0/0, 400/0, 800/754, 800/606 (exact); C3: Δ live `HFilePreadReader` (p2 − base) in [count, count+2]; C4: MOB fds
> after pass 2 in [count, count+2] (**1 fd per reader** here: the RegionServer's `HFileSystem` on `LocalFileSystem`
> opens a second, raw stream and closes the checksum one, `FSDataInputStreamWrapper.java:151-163`,
> `HFileSystem.java:91-113`; seen 1 per reader in the pre-freeze run); C5: Δ live heap (p2 − base) in
> [count·K·88 B − 12 MiB, count·(K·160 B + 64 KiB) + 12 MiB], i.e. C = 1000: [122.3, 281.1] MiB, C = 200 (194):
> [53.1, 142.5] MiB, C = 50 (46): [3.4, 43.0] MiB, C = 0: [−12, 12] MiB. The 12 MiB allowance covers the RegionServer's
> own background between two histograms 50 s apart (metrics, chores, the finished client's connection objects) and the
> ROW-bloom chunks the gets pull into the block cache (one reference file per get, a few KB each, the same in every
> arm, cached whatever `setCacheBlocks` says); the pre-freeze C = 0 arm moved 0.4 MiB. Validity V1: both passes
> return 400 values of 512 B and no exception; V2: at `base` live `CachedMobFile` 0, JMX count 0, misses 0, MOB fds 0.
> The filed relation "the same r within ±30% across C" is replaced by C5 (at count 46 the RegionServer allowance is of
> the same order as 30% of the signal). The B3f "Δ HFilePreadReader ≈ +46" etc. are C3.'''

A8 = '''> **A8 (2026-12-08, pre-freeze) — B3g completed; analysis freeze.** `harness/analyze_cluster.py` applies B3g in this
> order: missing or NA reading → **Not confirmed**; failed reads or wrong value length (incl. the row-6 NPE) →
> **Not confirmed**; row 2 (live or JMX count > C+1 at C = 50/200, any arm) → **Refuted**; row 4 (a C = 1000 arm with
> MOB fds < 200 or Δ heap < 0.5·F·K·88 B) → **Not confirmed**; row 3 (C = 50/200 MOB fds, Δ `HFilePreadReader` or
> Δ heap ≥ half a C = 1000 arm's value) → **Refuted**; all bands C1-C5, V1-V2 met in all six arms → row 1
> **Confirmed — caps**; otherwise **Partial**. "Δ heap noise larger than the C=1000 − C=0 difference" is covered by
> row 4 and C5. Both analysis scripts were tested before the freeze on synthetic known-answer inputs for every branch
> (`harness/known-answer/`, `harness/known_answer.py`) and end to end on the real pre-freeze instcheck
> (`harness/prefreeze.sh`: unit C = 5/0/1000, cluster C = 0/5/1000 at small F and K).'''

after('''- The surefire fork's default heap is `-Xmx2200m` (`pom.xml:728,739`), which is enough. The test writes under `hbase-server/target/test-data/` in the copy.''', A1)
after('''7. Optional concurrency sub-run (C = 50): pass 3 with T = 16 threads, each opening and closing a disjoint 1/16 of the files concurrently. Record the maximum `cache.getCacheSize()` that any thread sees right after its `openFile` returns.''', A2)
after('''- Not directly observable: how much of the heap per reader lies outside `indexSize()` (trailer, file info, stream objects). It is inferred from the heap delta divided by the count.''', A3)
after('''| Concurrent max size > C+1+T | The overshoot is larger than traced. Report it as a weaker cap. |''', A4)
after('''  - `read F P`: for P passes and b in 0..F−1, runs `table.get(new Get(row "b%04d-r00000").setCacheBlocks(false))` and checks `value.length == 512`. It prints the elapsed time.''', A5)
after('''- Not directly observable: how the per-reader heap splits between index and other objects. This is taken from the unit tier's `r_idx`, or from (heap at C=1000 − heap at C=0) / 400.''', A6)
after('''  - the readings do not change with C.''', A7)
after('''| Reads fail with an NPE in `MobFile.readCell`/`open` under the C=50 run | The A3 step 6(e) race. Single-threaded reads should not hit it. Report it as a defect, not a cap failure. |''', A8)
open(dst, 'w').write(s)
print('wrote', dst)
