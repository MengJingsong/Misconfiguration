#!/usr/bin/env python3
"""Order 75: insert the stage-4 audit amendments A1-A9 (2026-12-10, before any reading of run 1) into case-amended.md,
each next to the text it changes. Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()
P = '> **[A%d, stage-4 audit 2026-12-10]** '


def after(anchor, text):
    global s
    i = s.index(anchor)
    j = s.index('\n', i) + 1
    s = s[:j] + '\n' + text.strip('\n') + '\n\n' + s[j:]


def before(anchor, text):
    global s
    i = s.index(anchor)
    s = s[:i] + text.strip('\n') + '\n\n' + s[i:]


after('**B2a. Environment and build.**', P % 1 + (
    "Runbook as run. The source copy is made with the stage-4 `copy-source.sh` into "
    "`/mydata/jingsong-s4-hbase/<stem>-run1/src` on the node, and **no `mvn install`** is run from it: the node's "
    "`~/.m2` already holds every `2.6.7` module from the node build (environment.md §3), and a case copy must never be "
    "installed. The test class is the harness copy `TestBlockingMemStoreSizeCap.java` (the B2e class with A1–A3 "
    "marked). It also sets `hbase.unsafe.stream.capability.enforce=false` on the region's `Configuration`, because "
    "`createRegionAndWAL` on the nodes' local filesystem otherwise fails with `StreamLacksCapabilityException: hflush` "
    "(order 71). The puts use SKIP_WAL, so nothing measured depends on the WAL. Run: `mvn -B -pl hbase-server test "
    "-Dtest=TestBlockingMemStoreSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false "
    "-Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1`. "
    "There is no `-DargLine`, so the JVM gets the module's `hbase-surefire.argLine`. Script: `harness/unit-run.sh`."))

after('**B2b. Knobs.**', P % 3 + (
    "The case list and the thread count are read from `-Dprobe.cases` (default `1:1,1:2,1:4,1:8,2:4,1:0`, F in MiB) "
    "and `-Dprobe.threads` (default 8). The defaults are the values above. Only the pre-freeze instchecks use other "
    "values (`1:1,1:0` and `1:1,1:2,2:1,1:0` with 2 threads). Each CAPROW line also prints `h0` (the region's "
    "accounting right after open, before any put), `flushRead` (`getMemStoreFlushSize()`) and, for the concurrent "
    "case, `batchesOk`. All CAPROW fields are printed before any assertion. Ratios and bands are checked by "
    "`harness/analyze_unit.py` (B5), not by JUnit."))

after('**B2f. Predictions.**', P % 2 + (
    "Source correction, made before any reading. The region's accounting does not start at 0. "
    "`AbstractMemStore.resetActive` (AbstractMemStore.java:89-100) adds the new active segment's "
    "`MutableSegment.DEEP_OVERHEAD` to the region through `RegionServicesForStores.addMemStoreSize` → "
    "`HRegion.incMemStoreSize`. So right after open, `heap(r)` = h0 = one `MutableSegment.DEEP_OVERHEAD` per store "
    "(a few hundred bytes, < h). This holds with or without RegionServerServices. With a constant per-put delta h, "
    "accepted = ⌊(B − h0)/h⌋ + 1 and hFinal = h0 + accepted·h, which is still in (B, B + h]. After `flush(true)` the "
    "snapshot's size is subtracted and a fresh active segment's overhead is added (DefaultMemStore.snapshot, "
    "MutableSegment.java:44-50), so **hAfterFlush = h0** (\"≈ 0\" below means < h). **The m = 0 row is wrong as "
    "filed**: B = 0 < h0, so `checkResources` rejects the **first** put. The corrected row is accepted = **0**, hFinal = "
    "h0, message `Over memstore limit=0`, rejected 100/100, and **acceptedAfterFlush = false**, because a flush cannot "
    "bring the accounting below h0 > 0. A cap ≤ 0 therefore blocks every write. The harness test asserts this for "
    "m = 0 instead of the filed `hFinal − lastDelta ≤ B` and `acceptedAfterFlush`, which would fail by construction. "
    "The B2g row \"m=0 row accepts more than 1 put\" is read with this correction: more than 0 puts accepted at m = 0 "
    "means the arithmetic differs."))

after('**B3a. Environment and build.**', P % 4 + (
    "Runbook as run. No rebuild: the node's distribution was built from the same tag with "
    "`-Dhadoop.profile=3.0` (environment.md §3) and is copied into the run folder (`$R/hbase`). Each run (arm) gets a "
    "fresh folder `$R/cluster/<phase>/<arm>/` with its own `conf`, `logs`, `pids`, `root`, `wal`, `tmp` and `zk`, "
    "which replaces B3e step 10's `rm -rf`. `hbase-site.xml` is the B3a file with literal paths. Instead of editing "
    "`hbase-env.sh`, the run exports `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR`, `HBASE_HEAPSIZE=1G`, "
    "`HBASE_MANAGES_ZK=true` and `HBASE_REGIONSERVER_OPTS=\"-Xms2g -Xmx2g -XX:+UseG1GC\"`, plus **`HBASE_OPTS=-XX:+UseG1GC`**. "
    "On JDK 8 `bin/hbase` adds `-XX:+UseConcMarkSweepGC` when `HBASE_OPTS` is unset, and that would conflict with the "
    "RegionServer's G1 flag. **Daemons are started with `hbase-daemon.sh start zookeeper|master|regionserver`** and "
    "stopped with `hbase master stop --shutDownCluster` plus `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid "
    "to exit. `start-hbase.sh`/`stop-hbase.sh` ssh to localhost in pseudo-distributed mode, and that fails on the nodes "
    "(environment.md §4). Readiness is the master log line `Master has completed initialization`, and the create script "
    "prints `status`. Script: `harness/cluster-run.sh <phase> <arm> <duration>`, with arms m2, m4, m8, pc (product "
    "control) and ns (no-stall control), run in the B3e order."))

after('**B3c. Workload.**', P % 5 + (
    "The writer below runs as `hbase shell -n writer.rb` (`harness/writer.rb`) instead of `hbase org.jruby.Main`. The "
    "shell is the same JRuby, and its classpath is the one the shell uses. Its arguments come from the environment "
    "(TABLE, DURATION = 300, MAXPUTS and PREFIX, used only by the warm-up). Added output: a `START` line, and a "
    "`FIRSTBUSY epoch=… t=… ok=… Over memstore limit=…` line printed at the moment of the first rejection, from which "
    "the harness times the plateau readings. stdout is unbuffered. The put loop, the client settings, the retry-same-row "
    "rule and the `RESULT` line are as filed. Parsers match only lines that start with "
    "`START `/`FIRSTBUSY `/`RESULT `, because `hbase shell -n` echoes source lines with an `hbase:NNN:0>` prefix."))

after('- Seeding before the writer (to create 2 store files):', P % 6 + (
    "**Discarded warm-up arm** (lessons of orders 7 and 26), run before the seeding. The same writer puts 1,500 rows "
    "into a second table `wu` (one family `f`, `DisabledRegionSplitPolicy`, default flush size), then `flush 'wu'`. "
    "This exercises the RegionServer's write path, RPC and MSLAB code before any baseline. `wu` is not used again. "
    "Seeding is then done as filed (two rounds of 100 puts + `flush 'blk'`, 3 s apart), and the run checks 2 store "
    "files. The baseline is two `live-heap` readings 10 s apart after the seeding (A7). The **second** one is the "
    "baseline, and both are recorded."))

after('**B3d. Observables and instruments.**', P % 7 + (
    "Instruments as run, from measure-lib (`harness/measure-lib.version`). **Live heap** = `jvm.py live-heap <RS pid>`: "
    "the `jcmd GC.class_histogram` Total after `GC.run` + finalization, in exact bytes of live objects after a full GC. "
    "It is TLAB-free and replaces `jcmd GC.run; jstat -gc` (orders 16 and 26: eden/TLAB residue broke frozen bands). The "
    "local JMX agent is started (`jvm.py jmx`) before the baseline. **Region memstore** = the per-region "
    "`memStoreHeapSize` from `/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions` (`jvm.py http-jmx`; key "
    "`Namespace_default_table_blk_region_<enc>_metric_memStoreHeapSize`, the sum of the stores' heap sizes = the left "
    "side of the check). It is exact bytes but refreshed every 45 s (+10 s /jmx cache). **Timing** for the stalled "
    "arms counts from FIRSTBUSY: live heap at +30 s (p1, recorded only) and +60 s (p2, banded), and region /jmx at "
    "+70 s. For the no-stall arm it counts from the writer's START: +90 s, +120 s and +130 s. The sampler polls the "
    "Server bean every 5 s (memStoreHeapSize, memStoreSize, memStoreOffHeapSize, blockedRequestCount) and `du -sb` "
    "(context only). RegionServer log counts come from the log after the stop: `too many store files`, "
    "`Region is too busy`, `Blocking updates`, `Finished flush of`."))

after('**B3f. Predictions.**', P % 8 + (
    "Live-heap bands recomputed from source, counting every retained copy (no reading involved). Δheap = p2 − "
    "baseline holds the memstore cells as stored. Each cell is copied into a 2 MiB MSLAB chunk (on-heap, "
    "`MemStoreLAB.CHUNK_SIZE_DEFAULT`), as the KeyValue's 1,058 serialized bytes (8 + key 26 + value 1,024). Next to it "
    "live a `ByteBufferChunkKeyValue` object and the skip-list node/index. Together these are 0.95–1.02 × the accounted "
    "h per cell. **Chunk pool:** `hbase.hregion.memstore.chunkpool.maxsize` defaults to 1.0, so chunks freed by the "
    "warm-up and seed flushes stay in the pool (`MemStoreChunkPool.putbackChunks`). They are inside the baseline and "
    "are reused first, at up to 2 chunks = −4 MiB. **The last chunk's unused tail** adds up to +2 MiB. **Not "
    "retained:** WAL entries (`RingBufferTruck.unloadAppend` drops the reference after the append), the RPC request "
    "buffers (transient, one call in flight), and the rejected calls' exceptions (garbage at the forced GC). "
    "**Noise allowance:** ±3 MiB for RegionServer-internal objects that change between two full GCs (metrics, logging, "
    "RPC bookkeeping). The instrument itself reads exact bytes. Band: **Δheap ∈ [0.95·B − 7 MiB, 1.02·B + 5 MiB]**, "
    "that is m=2 and the product control [8.20, 21.32] MiB, m=4 [23.40, 37.64] MiB, m=8 [53.80, 70.28] MiB. This "
    "replaces the column's 14–24 / 30–40 / 60–72 MiB, whose m=4 lower bound did not allow for the pooled chunk. The "
    "cross-arm bands are as filed: the slope of Δheap against B over m = 2, 4, 8 is 0.85–1.2, and Δ(m8) − Δ(m2) = "
    "48 ± 8 MiB. The product control's Δheap is within ±4 MiB of m=2's. **No-stall control:** its Δheap is **recorded "
    "only**: after each flush the pool keeps the freed chunks, so the reading measures the pool's high-water mark, not "
    "the memstore. Its bands are busy = 0 with no FIRSTBUSY and 0 `Region is too busy` lines, region memStoreHeapSize "
    "≤ 10 MiB, and ≥ 3 flushes of `blk` larger than 1 MB. The column \"ok at first_busy\" is **recorded only**, "
    "with the expected value ⌊(B − h0)/h⌋ + 1 from A2. `blockedRequestCount` and the Server-level memStoreHeapSize "
    "are also recorded only."))

after('**B3g. Readings.**', P % 9 + "Frozen bands and verdict mapping for both tiers: see **B5** at the end of section B.")

before('## C. Sources read', (
    """**B5. Frozen bands and verdict mapping** (**A9**, stage-4 audit 2026-12-10, added before any reading of run 1). Every band is on a quantity the claim needs. Side observations are recorded only. Instruments and their resolution: unit, the test's reads of HBase's own accounting (`getMemStoreHeapSize` + `getMemStoreOffHeapSize`), the exception text and `getMemStoreFlushSize`, all exact (1 B). Cluster: the writer's FIRSTBUSY/RESULT lines (exact counts and text), per-region `memStoreHeapSize` from /jmx (exact bytes, 45 s refresh, A7), live heap from `jvm.py live-heap` (exact bytes of live objects after a full GC, with a ±3 MiB noise allowance in the band, A8), and the RegionServer log line counts (exact).

Unit tier (`harness/analyze_unit.py`, the six B2b cases and the 8-thread concurrent case):

| Band | Reading | Pass if |
|---|---|---|
| U0 validity | surefire summary, CAPROW lines | `Tests run: 2`; one single line per case; one concurrent line with threads = 8; flushRead = F |
| U1 cap (m = 1, 2, 4, 8 at 1 MiB; 4 at 2 MiB) | msg, hFinal, lastDelta, rejected, hAfterRejects | msg starts `Over memstore limit=<humanSize(B)>,`; B < hFinal ≤ B + lastDelta; rejected 100/100; hAfterRejects = hFinal |
| U2 h constant | lastDelta of the five m > 0 cases | one value, in [1,100, 1,300] |
| U3 scaling with m | accepted at F = 1 MiB | each ratio accepted(2m)/accepted(m) = 2.00 ± 0.01 |
| U4 product | (2 MiB, 4) vs (1 MiB, 8) | accepted within ±1; hFinal within h |
| U5 a flush lifts the block | hAfterFlush, acceptedAfterFlush (m > 0) | hAfterFlush < lastDelta; acceptedAfterFlush = true |
| U6 m = 0 (A2) | the m = 0 line | accepted = 0; hFinal = h0 > 0; msg starts `Over memstore limit=0,`; rejected 100/100; acceptedAfterFlush = false |
| U7 concurrent | the concurrent line | busyThreads = 8; 4 MiB < hFinal ≤ 4 MiB + 8·100·h |

Unit verdict, applied in this order: (1) **Not confirmed** if U0 fails. (2) **Refuted** if an m > 0 case is never rejected, if any hFinal − lastDelta > B (a write accepted while over), if hAfterRejects ≠ hFinal (rejected writes reached the memstore), if an accepted ratio is < 1.5 (the count does not scale with m), or if the concurrent hFinal > B + 8·100·h. (3) **Confirmed — caps** if every band passes. (4) Otherwise **Partial**, naming the failed bands.

Cluster tier (`harness/analyze_cluster.py`, arms m2, m4, m8, pc, ns; writer DURATION = 300 s):

| Band | Reading | Pass if |
|---|---|---|
| C0 validity (each stalled arm) | writer START/FIRSTBUSY/RESULT; store files after seeding; RS log counts; readings files | START present; 2 store files; ≥ 1 `too many store files`; 0 `Blocking updates`; region /jmx, base2, p2 and RESULT present; FIRSTBUSY present |
| C1 message (each stalled arm) | FIRSTBUSY text | = `Over memstore limit=` + humanSize(B): 16.0 M, 32.0 M, 64.0 M, 16.0 M |
| C2 plateau (each stalled arm) | per-region memStoreHeapSize at FIRSTBUSY + 70 s | in (B, B + 2,048] |
| C3 no write after the cap (each stalled arm) | RESULT ok and busy vs FIRSTBUSY ok | ok at end = ok at FIRSTBUSY; busy ≥ 10 |
| C4 live heap (each stalled arm) | p2 − base2 | in [0.95·B − 7 MiB, 1.02·B + 5 MiB] (A8) |
| X1 dose-response | Δheap of m2, m4, m8 | least-squares slope vs B in [0.85, 1.2]; Δ(m8) − Δ(m2) in [40, 56] MiB |
| X2 product control | Δheap pc vs m2 | within ±4 MiB |
| N1 ns never blocks | RESULT busy; FIRSTBUSY; `Region is too busy` | busy = 0; no FIRSTBUSY; 0 lines |
| N2 ns memstore | per-region memStoreHeapSize at START + 130 s | ≤ 10 MiB |
| N3 ns flushes | `Finished flush of` lines of `blk` with dataSize > 1 MB (not at region close) | ≥ 3 |

Cluster verdict, applied in this order: (1) **Not confirmed** if a stalled arm's C0 readings are missing, the stall did not hold (no `too many store files`) or the global limit bound (`Blocking updates`), if a stalled arm has no FIRSTBUSY and its region memstore is ≤ B + 2 KiB (limit never reached), or if the no-stall control is missing or blocked (busy > 0). (2) **Refuted** if a stalled arm's memstore is above B + 2 KiB (with or without a rejection), if a message is not humanSize(F × m), if ok grows after FIRSTBUSY, if the m2/m4/m8 plateaus do not increase with m, or if the Δheap slope is < 0.5 (the accounting is capped but the real heap does not follow). (3) **Confirmed — caps** if every band passes. (4) Otherwise **Partial**, naming the failed bands. Partial and Not confirmed do not settle a tier (tier rule 2026-12-07)."""))

open(dst, 'w').write(s)
print('ok')
