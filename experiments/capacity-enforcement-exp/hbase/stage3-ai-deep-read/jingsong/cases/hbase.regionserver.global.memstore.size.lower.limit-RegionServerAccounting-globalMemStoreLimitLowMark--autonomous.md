# hbase.regionserver.global.memstore.size.lower.limit — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size.lower.limit-RegionServerAccounting-globalMemStoreLimitLowMark--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:70`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L70-L71) (statement spans L70-L71). It is not an `if`: it is the assignment `this.globalMemStoreLimitLowMark = (long) (this.globalMemStoreLimit * this.globalMemStoreLimitLowMarkPercent);` in the constructor `RegionServerAccounting(Configuration)`. The comparison that uses this value (the main enforcement point) is in `isAboveLowWaterMark()`: [`RegionServerAccounting.java:195`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L195) (on-heap memstore) and [`RegionServerAccounting.java:199`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L199) (off-heap memstore). Name parts: constraint `hbase.regionserver.global.memstore.size.lower.limit`; function `RegionServerAccounting` (the enclosing constructor, as given); operand `globalMemStoreLimitLowMark` (the limit-side value computed at L70 and compared at L195/L199). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the low water mark is the level the RegionServer's background flusher drives the global memstore heap (or off-heap) size down to: whenever it is crossed, the flush handler flushes the biggest region, one at a time, until the size is below it again, so under sustained writes the memstore usage oscillates just below/around `lower.limit × global limit`. It is a soft cap (it starts flushes, it never blocks writes), so it holds only while flush throughput keeps up with ingest; past that the hard cap is the high mark `hbase.regionserver.global.memstore.size`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.regionserver.global.memstore.size.lower.limit` (configuration key), declared as
  `MEMSTORE_SIZE_LOWER_LIMIT_KEY` at
  [`MemorySizeUtil.java:44-45`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L44-L45).
  `hbase-default.xml` entry: `hbase-common/src/main/resources/hbase-default.xml:321-332`, value
  intentionally empty.
- Kind and unit: a float **fraction of the global memstore limit** (not of the heap).
- Default: Java constant `DEFAULT_MEMSTORE_SIZE_LOWER_LIMIT = 0.95f` (`MemorySizeUtil.java:54-55`).
  Since the xml value is empty, `conf.get(...)` returns null and the Java path decides
  (`MemorySizeUtil.getGlobalMemStoreHeapLowerMark`, `MemorySizeUtil.java:200-229`): (1) if the new key is
  set, `Float.parseFloat`, clamped to 1.0 if > 1.0 (L202-L210; no lower bound check, 0 or negative are
  accepted); (2) else, for the on-heap case only (`honorOldConfig` = `memType == HEAP`,
  `RegionServerAccounting.java:59-60`), the deprecated key `hbase.regionserver.global.memstore.lowerLimit`
  (fraction of heap) divided by the upper fraction (L213-L227); (3) else 0.95.
- Derived value at the target line: `globalMemStoreLimitLowMark = (long)(globalMemStoreLimit × percent)`
  (`RegionServerAccounting.java:70-71`; the product is evaluated in `float`, so ±1 ulp ≈ ±1e-7 relative).
  The other sources of the derived value (named per the naming rule): `globalMemStoreLimit` comes from
  `MemorySizeUtil.getGlobalMemStoreSize` (`MemorySizeUtil.java:232-252`): `hbase.regionserver.offheap.global.memstore.size`
  (MB, off-heap, only with MSLAB enabled) or else the on-heap limit `getOnheapGlobalMemStoreSize`
  (L259-L267) = max heap × `hbase.regionserver.global.memstore.size` (default 0.4) or
  `hbase.regionserver.global.memstore.memory.size` (absolute bytes, wins if in (0, 0.8] of max heap,
  L160-L194). In the off-heap case a second low mark for the on-heap overhead is computed with the same
  percent (`RegionServerAccounting.java:72-74`).
- How set: `hbase-site.xml` of the RegionServer. Read once in the `RegionServerAccounting` constructor
  (created in `HRegionServer.java:689`); `MemStoreFlusher.onConfigurationChange` (`MemStoreFlusher.java:961-981`)
  only handles the flusher thread count, so a change **needs a RegionServer restart**
  (`update_config` has no effect on it). The heap tuner (`HeapMemoryManager`, off by default because the
  min/max range keys default to the fixed fraction, `HeapMemoryManager.java:131-160`) can move
  `globalMemStoreLimit` at runtime via `setGlobalMemStoreLimits`, which recomputes the low mark with the
  same percent (`RegionServerAccounting.java:95-104`).
- Read by: each RegionServer (HRegionServer process).

**A2. What it caps.** RegionServer memstore memory: on-heap memstore (Java heap holding cells, the
CSLM index, MSLAB chunks) when memstores are on-heap; off-heap memstore bytes (direct MSLAB chunks)
when `hbase.regionserver.offheap.global.memstore.size` > 0. The quantity compared is the RS-wide sum
kept in `RegionServerAccounting`: `getGlobalMemStoreHeapSize()` (on-heap,
`RegionServerAccounting.java:125-127`) or `getGlobalMemStoreOffHeapSize()` (off-heap, L130-L132),
incremented on every memstore write (`HRegion.java:1343-1346`) and decremented when a flush commits
(`HRegion.java:3019-3020`). The "heap size" counts cell heap sizes including per-cell overhead, not
MSLAB chunk slack. It is a **soft target**, not a ceiling: it decides when background flushing starts
and down to what level it continues.

**A3. Mechanism.**
1. Startup: `HRegionServer` constructs `RegionServerAccounting` (`HRegionServer.java:689`), which sets
   the low mark at the target line
   [`RegionServerAccounting.java:70-71`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L70-L71).
   `MemStoreFlusher` logs `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…, Offheap=…`
   (`MemStoreFlusher.java:130-136`).
2. Every client mutation RPC on a non-meta region calls `MemStoreFlusher.reclaimMemStoreMemory()`
   before applying the edits (`RSRpcServices.java:671-672`, `1068-1069`, `1234-1235`, `3017-3018`).
   - If above the **high** mark (`isAboveHighWaterMark`, `RegionServerAccounting.java:159-185`), the
     handler blocks in a wait loop until below it (`MemStoreFlusher.java:713-777`) — that is the hard cap,
     a different constraint.
   - Else it checks the low mark (`MemStoreFlusher.java:780-783`), and if above, enqueues a wakeup token
     for the flush handlers (`wakeupFlushThread`, `MemStoreFlusher.java:383-387`). The write proceeds.
3. The check itself: `isAboveLowWaterMark()`
   [`RegionServerAccounting.java:195`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L195)
   `if (getGlobalMemStoreHeapSize() >= globalMemStoreLimitLowMark)` → `ABOVE_ONHEAP_LOWER_MARK`
   (on-heap); off-heap:
   [`RegionServerAccounting.java:199`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L199)
   `getGlobalMemStoreOffHeapSize() >= globalMemStoreLimitLowMark` → `ABOVE_OFFHEAP_LOWER_MARK`, else
   on-heap overhead vs `globalOnHeapMemstoreLimitLowMark` (L203) → `ABOVE_ONHEAP_LOWER_MARK`; otherwise
   `NORMAL`.
4. Each `FlushHandler` (count `hbase.hstore.flusher.count`, default 2) loops on
   `flushQueue.poll(threadWakeFrequency)` (`hbase.server.thread.wakefrequency`, default 10 s). On a
   wakeup token or a poll timeout it calls `isAboveLowWaterMark()` (`MemStoreFlusher.java:323-345`):
   - **At/above the mark:** `flushOneForGlobalPressure(type)` (`MemStoreFlusher.java:150-307`) picks the
     region with the biggest memstore (by heap or off-heap size per type; prefers one without too many
     store files unless another is >2× bigger, L208-L223) and flushes it synchronously
     (`flushRegion(region, true, …)`, L294), logging `Flush of region … due to global heap pressure.
     Flush type=…, Total Memstore Heap size=…` (L272-L280). It then re-enqueues a wakeup token
     (L344), so the loop repeats — one region at a time — until the size is below the mark. If no
     region can be flushed it sleeps 1 s (L330-L340).
   - **Below the mark:** nothing (`continue`).
5. When a region flush commits, the region's flushed size is subtracted from the global counters
   (`HRegion.java:3019-3020` → `RegionServerAccounting.decGlobalMemStoreSize`, L149-L153).

Overshoot and bypass paths:
- Writes are never stopped by the low mark; usage keeps rising during a flush. The snapshot being
  flushed stays counted until the commit (`HRegion.java:3019-3020`), so the peak is about
  low mark + ingest rate × single-region flush time. If ingest outpaces flushing, usage climbs to the
  high mark (`hbase.regionserver.global.memstore.size`), where writes block.
- Edits to `hbase:meta` skip `reclaimMemStoreMemory` (RSRpcServices guards above), but still count.
- Without writes to trigger a wakeup, a crossing is noticed at the next poll timeout (≤ 10 s).
- `lower.limit` ≥ 1.0 makes the low mark equal to the high mark (clamped, `MemorySizeUtil.java:205-209`);
  background flushing then starts only when writes are already blocked. Values ≤ 0 make the flusher
  flush whenever any memstore is non-empty.
- Region-level flushes (`hbase.hregion.memstore.flush.size`, default 128 MiB; periodic
  `hbase.regionserver.optionalcacheflushinterval`, 1 h; WAL count `hbase.regionserver.maxlogs`,
  `AbstractFSWAL.java:383-389,496`) also lower usage independently and can hide the low mark if they fire
  first.

**A4. Other consumers.** Same RS heap: block cache (`hfile.block.cache.size`, default 0.4), the MSLAB
chunk pool (`hbase.hregion.memstore.chunkpool.maxsize`, default 1.0 of the global memstore size,
`MemStoreLAB.java:62-64`, `HRegionServer.java:1805-1822`; flushed chunks are kept in the pool, so pooled
chunks stay on the heap after a flush), MSLAB chunk slack (up to `hbase.hregion.memstore.mslab.chunksize`
= 2 MiB per active store not counted in the accounting), RPC call queues and buffers, scanner results,
compaction readers/writers, WAL buffers, Master (in the same JVM only in standalone mode / mini cluster).
Per-region memstore blocking (`hbase.hregion.memstore.block.multiplier` × flush size,
`HRegion.java:942`, `checkResources` L5106).

**A5. Evidence beyond the source.**
- `hbase-common/src/main/resources/hbase-default.xml:300-332` (descriptions of `global.memstore.size`,
  `global.memstore.memory.size`, `global.memstore.size.lower.limit`: "Maximum size of all memstores in a
  region server before flushes are forced. Defaults to 95% of hbase.regionserver.global.memstore.size").
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java`
  (asserts `isAboveLowWaterMark` types for on-heap/off-heap; does not vary the percent or measure usage).
- No external documentation or JIRA relied on.

## B. Verification solution

**B1. Claim under test.** With per-region and periodic flushes kept out of the way and ingest below
flush throughput, the RegionServer's global memstore usage under a sustained write load rises to
`lower.limit × L` (L = global memstore limit), is then flushed back down, and stays in a band whose top
is `lower.limit × L` plus a small overshoot that does not depend on `lower.limit`; hence peak and mean
memstore usage (and the RS live heap they occupy) scale with `lower.limit`, and writes are not blocked
for `lower.limit` < 1. The claim is wrong if peak/mean usage does not move with `lower.limit`
(e.g. always reaches the high mark L).

### B2. Unit tier

**B2a. Environment and build.** Linux, JDK 8, Maven ≥ 3.5. Copy the tree to local disk:
`rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/` and work only there. Build:
`cd /mydata/<run>/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
Test source: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestLowWaterMarkCap.java`
(new file, JUnit 5 like `TestRegionServerAccounting`/`TestBrokenStoreFileCleaner` in this tree). JVM:
surefire default `-Xmx2200m` (`pom.xml:728,739`); keep it. Test data goes under the module's
`target/test-data` (inside the local copy).

**B2b. Knobs.** `hbase.regionserver.global.memstore.size.lower.limit` p ∈ {0.5, 0.75, 0.95, 1.0}, plus
1.5 in part U1 only (clamp check). 0.95 is the default; 1.0 makes low mark = high mark (contrast);
0.5/0.75 give low marks far apart relative to the overshoot. Set with `conf.setFloat(...)` on the test
configuration before constructing `RegionServerAccounting` (U1) or before `startMiniCluster` (U2), one
fresh mini cluster per value. Fixed: `hbase.regionserver.global.memstore.memory.size = 268435456`
(L = 256 MiB absolute, 0.116 of the 2200 MiB heap, inside (0, 0.8]); `hbase.hregion.memstore.flush.size
= 1073741824` (1 GiB > L, so no per-region flush); `hbase.regionserver.optionalcacheflushinterval = 0`
(disables periodic flush); `hbase.regionserver.region.split.policy =
org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`; `hbase.hstore.blockingStoreFiles = 200`.

**B2c. Workload.**
- U1 (pure accounting, no cluster): `new RegionServerAccounting(conf)`; then
  `incGlobalMemStoreSize(lowMark-1, lowMark-1, 0)`, check; `incGlobalMemStoreSize(1, 1, 0)`, check. Also
  an off-heap case: `hbase.regionserver.offheap.global.memstore.size = 1024` (MB, MSLAB on by default) →
  `incGlobalMemStoreSize(0, 0, lowMark)`.
- U2 (mini cluster, 1 RS, in the test JVM): table `lwm` with family `f`, pre-split into 8 regions at
  keys `"1".."7"` (row keys are a decimal digit 0-7 followed by a random 16-byte suffix). One writer
  thread, `BufferedMutator` (default 2 MiB write buffer), puts of a 1000-byte random value to a random
  region, **rate-limited to 20 MiB/s of values** (sleep after every 1 MiB to keep the cumulative rate),
  total 1.5 GiB of values (≈ 1.57 M puts, ≈ 75 s). Each cell's heap size ≈ 1.1 KB, so ≈ 1.7 GB of
  accounted heap flows through the memstore ≈ 6.5 × L: the low mark (≤ 243 MiB) is crossed in the first
  ~13 s and repeatedly afterwards.

**B2d. Observables and instruments.**
- `RegionServerAccounting rsa = util.getMiniHBaseCluster().getRegionServer(0).getRegionServerAccounting()`
  (public, `HRegionServer.java:1847-1849`): `rsa.getGlobalMemStoreLimitLowMark()` (package-private, the
  test is in the same package), `rsa.getGlobalMemStoreLimit()`, and the operand
  `rsa.getGlobalMemStoreHeapSize()` sampled every 20 ms by a sampler thread (record time series, max,
  and min after the first crossing).
- Flush decisions: register a `FlushRequestListener` via
  `getRegionServer(0).getMemStoreFlusher().registerFlushRequestListener(...)`; it is called for every
  flush with its `FlushType` (`MemStoreFlusher.java:661-671`). Record per call the type and
  `rsa.getGlobalMemStoreHeapSize()`. Count `ABOVE_ONHEAP_LOWER_MARK`, `ABOVE_ONHEAP_HIGHER_MARK`,
  `NORMAL`.
- Blocking: `getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum()` (`MemStoreFlusher.java:141-143`)
  before and after.
- Not observable here: the real heap occupied (master, mini DFS and client share the JVM) — that is the
  cluster tier's job.

**B2e. Procedure.**
1. Write `TestLowWaterMarkCap` with:
   - `@ParameterizedTest @ValueSource(floats = {0.5f, 0.75f, 0.95f, 1.0f, 1.5f}) void u1(float p)`:
     conf = `HBaseConfiguration.create()`, set memory.size 268435456 and lower.limit p, construct
     `RegionServerAccounting`, `long L = rsa.getGlobalMemStoreLimit(); long lm = rsa.getGlobalMemStoreLimitLowMark();`
     assert `lm == (long)(L * Math.min(p, 1.0f))` (float multiply, as in the source), assert
     `isAboveLowWaterMark()==NORMAL` after `inc(lm-1)`, `==ABOVE_ONHEAP_LOWER_MARK` after `inc(1)`; same
     for the off-heap configuration with `ABOVE_OFFHEAP_LOWER_MARK`. Log `p, L, lm`.
   - `@ParameterizedTest @ValueSource(floats = {0.5f, 0.75f, 0.95f, 1.0f}) void u2(float p)`: new
     `HBaseTestingUtility`, set the fixed keys of B2b and lower.limit p, `startMiniCluster(1)`,
     `createTable(TableName.valueOf("lwm"), Bytes.toBytes("f"), splitKeys)`, register the listener,
     start the sampler, run the rate-limited writer to 1.5 GiB, `mutator.close()`, wait 5 s, stop the
     sampler, print one CSV line per sample (`t_ms,heapSize`) to `target/lwm-p<p>.csv` and a summary
     line `p,L,lowMark,max,minAfterFirstCrossing,meanSteady,nLower,nHigher,blockedMs`, then
     `shutdownMiniCluster()` and delete `util.getDataTestDir()`.
     "Steady" = from the first `ABOVE_ONHEAP_LOWER_MARK` event to the end of writing.
2. Run: `mvn -pl hbase-server test -Dtest=TestLowWaterMarkCap -Dhadoop.profile=3.0` (≈ 6-8 min).
3. Collect `hbase-server/target/surefire-reports/*TestLowWaterMarkCap*-output.txt` and the CSVs.

**B2f. Predictions.** L = 268435456 (± 64 bytes from float rounding).
| p | lowMark | U2 steady band of `getGlobalMemStoreHeapSize()` | nLower | nHigher / blockedMs |
|---|---|---|---|---|
| 0.5 | 134217728 (128 MiB) | max ≤ 128 + 24 MiB; mean ≈ 0.8-0.95 × 128 MiB | ≥ 10 | 0 / 0 |
| 0.75 | 201326592 (192 MiB) | max ≤ 192 + 24 MiB; mean ≈ 0.8-0.95 × 192 MiB | ≥ 6 | 0 / 0 |
| 0.95 | ≈ 255013680 (≈ 243.2 MiB) | max ≤ min(243.2 + 24, ~256) MiB | ≥ 5 | may be > 0 (only 12.8 MiB headroom) |
| 1.0 | 268435456 (= L) | max ≈ 256 MiB (high mark governs) | — | > 0 / > 0 |
| 1.5 (U1) | = L (clamped) | — | — | — |
U1: exact equality of `lm` with the formula and the NORMAL→LOWER flip exactly at `lm`. U2 relations:
`max(0.5) < max(0.75) < max(0.95) ≤ max(1.0)`; `max(p) − lowMark(p)` about equal for p = 0.5 and 0.75
(the overshoot does not depend on p); every `ABOVE_ONHEAP_LOWER_MARK` event's recorded size is ≥ lowMark
and within lowMark + 24 MiB (24 MiB ≈ 20 MiB/s × ≤ 1 s flush + a 2 MiB batch + one in-flight batch).

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| U1 equalities and flips hold; U2 max/mean ordered with p and within the bands; no blocking for 0.5/0.75 | Claim supported at the operand level: the low mark is where global-pressure flushing starts and the operand is held there. |
| U2 max ≈ L (≈ 256 MiB) for all p, `nHigher` > 0, blockedMs > 0 at 0.5/0.75 | Flushing cannot keep up with 20 MiB/s in this JVM; the high mark governs. Not a refutation by itself: halve the write rate and repeat; if it persists at 5 MiB/s, the claim is wrong. |
| U2 max(p) far above lowMark(p) (> lowMark + 24 MiB) with no blocking, or max equal across p | Claim wrong: low mark does not hold the operand. |
| No `ABOVE_ONHEAP_LOWER_MARK` events, flushes of type NORMAL only | Another flush path (region flush size, periodic, WAL count) is lowering usage; check the fixed keys (B2h) — run not valid. |
| U1 `lm` ≠ formula, or flip not at `lm` | Trace wrong (e.g. deprecated-key fallback active); inspect the conf. |

**B2h. Controls.**
- p = 1.0 is the positive control for the measurement: the same workload must reach L and block (the
  high mark is a known binding cap), showing the workload can push past every p < 1 low mark.
- Region flush size 1 GiB > L and periodic flush 0 rule out region-level flushes; `NORMAL`-type
  flush events count must be 0 (other than any at shutdown).
- Deprecated key `hbase.regionserver.global.memstore.lowerLimit` unset (assert `conf.get(...) == null`).
- Log the `MemStoreFlusher` startup line (`globalMemStoreLimit=…, globalMemStoreLimitLowMark=…`) to
  confirm the values the RS actually uses.
- Fresh mini cluster per p, so no memstore or pool carries over.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, ≥ 8 GB free RAM, ≥ 40 GB free on a local disk
`/mydata`. JDK 8 (or 11), Maven ≥ 3.5. Build from a local copy:
`rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/ && cd /mydata/<run>/hbase-src &&
mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`;
unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/<run>/hbase` (= `$HBASE_HOME`).
Pseudo-distributed on the local filesystem: separate HQuorumPeer (ZooKeeper), HMaster, one
HRegionServer. `conf/hbase-env.sh`:
```
export JAVA_HOME=<jdk8>
export HBASE_HEAPSIZE=1G
export HBASE_LOG_DIR=/mydata/<run>/logs
export HBASE_PID_DIR=/mydata/<run>/pids
export HBASE_MANAGES_ZK=true
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:/mydata/<run>/logs/rs-gc.log"
# JDK 11 instead: -Xlog:gc*:file=/mydata/<run>/logs/rs-gc.log:time
```
(`HBASE_REGIONSERVER_OPTS` comes after `HBASE_HEAPSIZE` on the command line, so the RS gets 4 GiB.)
`conf/hbase-site.xml` (all RS keys need a restart):
```
hbase.cluster.distributed                      true
hbase.rootdir                                  file:///mydata/<run>/data/hbase
hbase.wal.dir                                  file:///mydata/<run>/data/wal
hbase.tmp.dir                                  /mydata/<run>/tmp
hbase.zookeeper.property.dataDir               /mydata/<run>/zk
hbase.unsafe.stream.capability.enforce         false
hbase.regionserver.global.memstore.memory.size 1073741824      # L = 1 GiB = 0.25 of 4 GiB
hfile.block.cache.size                         0.2             # 0.25 + 0.2 <= 0.8 (MemorySizeUtil.java:95-122)
hbase.hregion.memstore.flush.size              4294967296      # 4 GiB > L: no per-region flush
hbase.regionserver.optionalcacheflushinterval  0               # no periodic flush
hbase.regionserver.region.split.policy         org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy
hbase.hstore.blockingStoreFiles                200
hbase.hregion.memstore.chunkpool.maxsize       0.0             # flushed MSLAB chunks become garbage, so live heap follows the memstore
hbase.regionserver.metrics.period              1000
hbase.regionserver.global.memstore.size.lower.limit   <p>      # the knob
```
If default ports (2181, 16000, 16010, 16020, 16030) are in use on a shared node, set
`hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`,
`hbase.regionserver.port`, `hbase.regionserver.info.port` to free ports and use them below.

**B3b. Knobs.** `hbase.regionserver.global.memstore.size.lower.limit` p ∈ {0.5, 0.75, 0.95 (default),
1.0} in `hbase-site.xml`; full stop / wipe data dirs / start per value (RS restart required, A1). Positive
control run: p = 0.95 with `hbase.regionserver.global.memstore.memory.size = 536870912` (L = 512 MiB).

**B3c. Workload.** After start, create and load with PerformanceEvaluation (normal client path):
`$HBASE_HOME/bin/hbase pe --nomapred --presplit=8 --valueSize=1000 --rows=6000000 --autoFlush=false randomWrite 1`
(table `TestTable`, family `info0`, 8 regions over the random key space, one client thread with a
BufferedMutator). 6 M rows × ≈ 1.15 KB accounted heap per cell ≈ 6.9 GB ≈ 6.4 × L passes through the
memstore, so the low mark (≤ 1 GiB) is crossed after < 1 GB of writes and many times afterwards.
Duration: ingest rate × size, typically 3-6 min. Disk: ≈ 6.5 GB HFiles + ≈ 6.5 GB WAL (+ compaction
temporary) per run; wipe between runs. If the first run at p = 0.5 shows blocking (B3d), the single
client outpaces flushing: add a server-side write throttle and repeat all values with it:
`hbase.quota.enabled=true`, `hbase.quota.refresh.period=10000` in site, then in `hbase shell`
`set_quota TYPE => THROTTLE, THROTTLE_TYPE => WRITE, USER => '<user>', LIMIT => '20M/sec'` before
`pe` (needs a restart for the two site keys).

**B3d. Observables and instruments.**
- Accounted operand (bridge to B2): RS JMX every 1 s:
  `curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server"` →
  `memStoreHeapSize`, `memStoreLimit`, `updatesBlockedTime`, `blockedRequestCount`, `flushQueueLength`,
  `flushedMemstoreBytes` (gauges are refreshed per `hbase.regionserver.metrics.period` = 1 s).
- RS log (`$HBASE_LOG_DIR/hbase-*-regionserver-*.log`): the startup line
  `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…, Offheap=false` (`MemStoreFlusher.java:130-136`);
  each `Flush of region … due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK, Total Memstore
  Heap size=…` (L272-L280) — gives the accounted size at each crossing; `Blocking updates` (L790) and
  `Memstore is above high water mark` (L760) — high-mark blocking; `Too many WALs` / periodic flusher
  lines — other flush paths.
- **Actual resource**: RS live heap. Every 15 s `jcmd <RS_PID> GC.class_histogram | tail -1` (total live
  bytes after the full GC this triggers) and the `[B` (byte[]) row (MSLAB chunks are 2 MiB byte[]s);
  continuous `jstat -gc <RS_PID> 1000` and the GC log for context. With the chunk pool at 0, flushed
  chunks are garbage, so live heap after full GC = baseline + current memstore (+ chunk slack).
  Baseline: create the table first with the same `pe` command but `--rows=1` (presplit table, one row),
  then take three `jcmd` samples before the full run (which reuses the existing 8-region table).
- Not directly observable: which byte[] belongs to which region; the instantaneous peak between 15 s
  samples (the 1 s JMX series and the flush log lines cover it).

**B3e. Procedure.** Per p:
1. `jps` shows no HBase process; `rm -rf /mydata/<run>/{data,wal,tmp,zk,logs,pids}`; edit lower.limit.
2. `$HBASE_HOME/bin/start-hbase.sh`; wait until `echo status | $HBASE_HOME/bin/hbase shell -n` reports
   1 live server; `RS=$(jps | awk '/HRegionServer/{print $1}')`.
3. `grep globalMemStoreLimitLowMark $HBASE_LOG_DIR/*regionserver*.log` → record.
4. Start samplers in background: JMX loop (1 s) to `jmx-p<p>.csv`; `jcmd` loop (15 s) to
   `histo-p<p>.txt`; `jstat -gc $RS 1000 > jstat-p<p>.txt`; `df /mydata` every 30 s.
5. Run the `pe` command of B3c with `--rows=1` (creates the presplit table), take 3 baseline `jcmd`
   samples, then run the full `pe` command; record start/end times.
6. After `pe` exits, sample 60 s more, stop samplers.
7. Extract: lowMark; series of `memStoreHeapSize`; all `Total Memstore Heap size` values from
   global-pressure flush lines; counts of `ABOVE_ONHEAP_LOWER_MARK` vs `ABOVE_ONHEAP_HIGHER_MARK` flush
   lines and `Blocking updates`; `updatesBlockedTime` delta; live-heap Δ = live − baseline per sample,
   its max and median during writing; ingest rate = rows×1 KB / duration.
8. `$HBASE_HOME/bin/stop-hbase.sh`; `jps` must show no HMaster/HRegionServer/HQuorumPeer; if any, `kill`
   that PID. Wipe the data dirs.
Repeat for p = 0.5, 0.75, 0.95, 1.0, then the positive-control run.

**B3f. Predictions.** L = 1 GiB; O = overshoot ≈ ingest rate × one-region flush time (expected
≤ 150 MiB at single-client rates).
| p | lowMark (log line) | `memStoreHeapSize` during writing | live-heap Δ (max / median of 15 s samples) | blocking |
|---|---|---|---|---|
| 0.5 | 512 MiB | sawtooth, peaks ≈ 512 MiB + O, troughs ≈ 0.7-0.8 × 512 MiB | max ≈ 512 MiB + O (+ ≤ 10 % slack); median ≈ 0.85 × 512 MiB | 0 |
| 0.75 | 768 MiB | peaks ≈ 768 MiB + O | max ≈ 768 MiB + O; median ≈ 0.85 × 768 MiB | 0 |
| 0.95 | ≈ 972.8 MiB | peaks ≈ min(972.8 MiB + O, 1024 MiB) | max ≈ 1 GiB | possible, short |
| 1.0 | 1024 MiB | peaks at 1024 MiB, writes block | max ≈ 1 GiB | `updatesBlockedTime` > 0, `Blocking updates` lines |
| control L = 512 MiB, p = 0.95 | ≈ 486 MiB | peaks ≈ 486 MiB + O | max ≈ 486 MiB + O | as 0.95 |
Relations: median live-heap Δ at p = 0.5 ÷ at p = 0.95 ≈ 0.5-0.65; peak minus lowMark (O) about the
same for 0.5 and 0.75; every `ABOVE_ONHEAP_LOWER_MARK` line reports a size ≥ lowMark; no
`ABOVE_ONHEAP_HIGHER_MARK` flush and no blocking at 0.5 and 0.75.

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| Peaks/medians of `memStoreHeapSize` and live-heap Δ ordered with p and in the bands; no blocking at 0.5/0.75; control at L = 512 MiB moves down accordingly | Claim supported: the low mark governs the memstore heap actually held under sustained writes. |
| Live-heap Δ ≈ 1 GiB (near L) for all p while `memStoreHeapSize` follows p | Accounting follows the knob but real heap does not (e.g. chunks retained, or another consumer); check chunk pool setting and the `[B` row — claim refuted for the actual resource if confirmed. |
| `memStoreHeapSize` reaches L at 0.5/0.75 with blocking | Ingest outpaces flushing; the high mark, not the low mark, binds. Apply the throttle in B3c and repeat; refuted only if it persists at 20 MiB/s. |
| Peaks far above lowMark + O with no blocking, or equal across p | Claim wrong. |
| No global-pressure flush lines; flushes from `Too many WALs` / periodic / region size | Other flush path in control; run invalid, fix config. |
| Control (L = 512 MiB) does not move usage | Workload or instrument broken; no conclusion. |

**B3h. Controls.**
- p = 1.0 and the L = 512 MiB run show the same workload reaches and is cut by a known binding cap.
- Startup log line confirms the low mark the RS computed; deprecated `…global.memstore.lowerLimit` and
  `offheap.global.memstore.size` unset (check `/conf` servlet: `curl -s http://localhost:16030/conf | grep memstore`).
- No reads (block cache stays near empty), single table, no splits, same rows/values per run, fresh data
  dirs per run, RS heap fixed at 4 GiB.
- Chunk pool 0 so live heap reflects current memstore; optionally repeat p = 0.5 with the default pool
  (1.0): live heap should then plateau at the peak chunk usage (≈ lowMark + O) rather than saw — still
  following p.

**B4. Risks and cleanup.** Unit tier: mini DFS data and logs under
`/mydata/<run>/hbase-src/hbase-server/target/test-data` (≈ 3 GB per p; deleted per test, `rm -rf` after);
test JVM 2.2 GB. Cluster tier: all data, WAL, tmp, ZK and logs under `/mydata/<run>` (≈ 15-20 GB peak
per run; check `df` first, wipe between runs); never on NFS/shared storage; RAM ≈ 4 GiB RS + 1 GiB
master + 1 GiB ZK + PE client; ports as in B3a (relocate if busy). After each run and at the end:
`stop-hbase.sh`, then `jps` — no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation`,
surefire JVMs; kill leftovers; kill background sampler loops (`jobs -p | xargs -r kill`);
`rm -rf /mydata/<run>` when results are copied out.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (689, 1805-1822, 1847-1849, 3276, 4000, 4019-4024)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (942, 1336-1361, 3000-3022, 5106)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (660-680, 1060-1072, 1234, 3008-3020)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java (410-425)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushRequestListener.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (240-265, 517-530, 657-662, 962-964)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (54-58)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java (62-64)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (383-389, 493-498)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (343-346, 1055-1056, 1095, 1300-1301)
hbase-common/src/main/resources/hbase-default.xml (199-202, 299-349, 709-800, 849-860, 1015-1018)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreFlusher.java (18-60)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestBrokenStoreFileCleaner.java (18-80)
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/MiniHBaseCluster.java (grep)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (option handling, RandomWriteTest)
conf/hbase-env.sh
pom.xml (surefire argLine, junit version)

## D. Stage-4 feedback

none yet
