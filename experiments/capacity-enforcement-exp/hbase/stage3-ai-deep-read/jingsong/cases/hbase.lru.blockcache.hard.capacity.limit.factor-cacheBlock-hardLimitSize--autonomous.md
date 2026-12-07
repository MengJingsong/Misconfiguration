# hbase.lru.blockcache.hard.capacity.limit.factor — verification solution  <!-- file: cases/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`LruAdaptiveBlockCache.java:524`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L524), `if (currentSize >= hardLimitSize)` in `cacheBlock(BlockCacheKey, Cacheable, boolean)` (this is the main enforcement point of the constraint; not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the check rejects every new block once the cache's accounted heap size (`size`) has reached `hardCapacityLimitFactor × acceptableFactor × maxSize`. So the on-heap L1 block cache (policy `AdaptiveLRU`) cannot grow past that bound, apart from an overshoot of at most one block per concurrent inserting thread. With the default factor 1.2 the bound (1.188 × maxSize) only binds when the eviction thread lags; with a factor below `minFactor/acceptableFactor` (about 0.96) it is the binding cap. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.lru.blockcache.hard.capacity.limit.factor` (exact key, no placeholder).
- Kind: configuration key (float factor, dimensionless).
- Declared at [`LruAdaptiveBlockCache.java:158-159`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L158-L159) as `LRU_HARD_CAPACITY_LIMIT_FACTOR_CONFIG_NAME`. The same key string is declared separately for the classic cache at `LruBlockCache.java:109-110`.
- No `hbase-default.xml` entry: the key does not appear in `hbase-common/src/main/resources/hbase-default.xml`. The default therefore comes only from the Java constant `DEFAULT_HARD_CAPACITY_LIMIT_FACTOR = 1.2f` (`LruAdaptiveBlockCache.java:190`), read in the Configuration constructor at `LruAdaptiveBlockCache.java:339` and stored in `hardCapacityLimitFactor` (`:256`, `:410`). No bounds check is applied to it: values below 1 (and even ≤ 0) are accepted, unlike min/acceptable factors (`:388-393`).
- Unit: multiplier of `acceptableSize()` bytes. The effective byte limit is `hardLimitSize = (long)(hardCapacityLimitFactor × floor(maxSize × acceptableFactor))` (`:522-523`, `acceptableSize()` at `:1301-1303`).
- Derived from several sources; the others, which a user also tunes:
  - `maxSize`, which is the L1 cache size from `MemorySizeUtil.getOnHeapCacheSize` (`hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:304-326`). It is either `hfile.block.cache.memory.size` (bytes; `HConstants.java:1071`, empty by default in `hbase-default.xml:1023`) or `hfile.block.cache.size` × heap max (`HConstants.java:1064`, default 0.4, `hbase-default.xml:1015-1016`). It is passed in at `BlockCacheFactory.java:139,154`.
  - `hbase.lru.blockcache.acceptable.factor` (`:152-153`, default 0.99f at `:183`).
- Where it is set: `hbase-site.xml` of the RegionServer, or a `-D` in the RegionServer JVM's configuration. The value is read only in the constructor, and the cache is built once at RegionServer startup (`BlockCacheFactory.createFirstLevelCache`, `BlockCacheFactory.java:138-158`). `LruAdaptiveBlockCache` is not a `ConfigurationObserver`, so `update_config` has no effect. **A change needs a RegionServer restart.**
- Who reads it: the RegionServer, and only when `hfile.block.cache.policy` = `AdaptiveLRU` (`BlockCacheFactory.java:50-51,143,153-154`; default `LRU`, which selects `LruBlockCache` instead). It can also be read by any in-process user of `BlockCacheFactory` (e.g. a client-side region scanner).

**A2. What it caps.**
The resource is RegionServer JVM heap held by the first-level (on-heap) block cache. The quantity compared is `size` (`AtomicLong`, `:241`), which is the cache's estimate of its own heap footprint: the fixed structure overhead (`calculateOverhead`, `:1201-1206`, initial value `:409`) plus, for each cached block, `LruCachedBlock.heapSize()` = `align(cacheKey.heapSize()) + align(buf.heapSize()) + PER_BLOCK_OVERHEAD` (`LruCachedBlock.java:35-37,62-63`). It is added in `updateSizeMetrics` (`:593-603`). Blocks that live off heap (shared memory from the `ByteBuffAllocator` pool) are deep-copied onto the heap before caching (`asReferencedHeapBlock`, `:467-477`, called at `:538`). So `size` estimates heap bytes really retained by the cache. It is exported as the RegionServer metric `blockCacheSize` (`MetricsRegionServerWrapperImpl.java:267-269`).

**A3. Mechanism.**
1. A block read on a miss (with caching on) reaches `cacheBlock(cacheKey, buf, inMemory)` (`:491`).
2. Pre-filters, each of which returns without caching:
   - the adaptive data-block percentage filter (`:497-503`). It is inactive by default because `hbase.lru.cache.heavy.eviction.count.limit` defaults to `Integer.MAX_VALUE` (`:205`), so `cacheDataBlockPercent` stays 100 (`:1067`).
   - blocks whose `heapSize()` exceeds `hbase.lru.max.block.size` (16 MiB, `:197,505-515`).
   - an already cached equal block (`:517-520`).
3. `currentSize = size.get()`, `currentAcceptableSize = acceptableSize()`, `hardLimitSize = (long)(hardCapacityLimitFactor × currentAcceptableSize)` (`:521-523`).
4. **The check:** [`if (currentSize >= hardLimitSize)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L524). When it is true (limit reached), the cache:
   - increments `failInsert` (`:525`), which is exported as `blockCacheFailedInsertionCount` (`MetricsRegionServerWrapperImpl.java:335-337`);
   - logs at TRACE (`:526-531`);
   - triggers an eviction if none is in progress (`:532-534`);
   - **returns without caching** (`:535`). The block is still served to the reader, but the cache holds no reference to it.
5. If the check is false, the block is cloned to the heap or retained (`:538`), wrapped (`:539`), `size` grows by its heap size (`:540`), and it is inserted (`:541`). If `newSize > acceptableSize` an eviction is requested (`:550-552`).
6. Eviction:
   - `runEviction()` (`:723-729`) either calls `evict()` synchronously (no eviction thread) or notifies the `EvictionThread`. That thread also runs `evict()` every 10 s on its own (`:1028,1038`).
   - `evict()` (`:744-865`) frees `size − minSize()` bytes, where `minSize = floor(maxSize × minFactor)`, default 0.95 (`:756`). If that difference is ≤ 0 it frees nothing (`:763-765`).

Interplay: in normal operation, eviction keeps `size` between `minSize` (0.95·max) and about `acceptableSize` (0.99·max). The hard limit at default factor 1.2 lies at 1.188·max, so it binds only when inserts outpace the eviction thread. If the factor is set so that `hardLimitSize < minSize` (factor < 0.95/0.99 ≈ 0.9596), eviction can never free anything below the hard limit, and the hard limit is the cap.

Overshoot and bypass:
- (a) Check-then-act race. `size` is read at `:521` and added at `:540` without a lock, so T concurrent inserters can all pass the check. The overshoot is at most T × (largest block heap size, ≤ 16 MiB) above `hardLimitSize`. RPC handler count is 30 by default.
- (b) A single insert passes with `currentSize = hardLimitSize − 1` and adds one block, so final `size < hardLimitSize + B`.
- (c) `setMaxSize` (`:441-446`, called by `HeapMemoryManager.java:404` when the heap tuner is on) changes `maxSize` and therefore the limit at runtime. The tuner is off by default.
- (d) `size` is an estimate. A block evicted while an RPC still holds a reference (`refCnt`, `:716`) leaves `size` but stays on the heap until released.

**A4. Other consumers.** Outside this constraint's control, all on the same RegionServer heap:
- memstores (`hbase.regionserver.global.memstore.size`);
- RPC call queues and request/response buffers;
- scanner results and blocks held by in-flight RPCs (including evicted-but-referenced blocks);
- the off-heap `ByteBuffAllocator` pool (`hbase.server.allocator.*`, direct memory, not heap);
- the BucketCache (L2) if configured. With a BucketCache, `CombinedBlockCache` routes data blocks to L2 and only index/bloom blocks to this L1 cache (`BlockCacheFactory.java:124-130`).

The per-block overhead estimates (`ClassSize`) can differ from real object layout.

**A5. Evidence beyond the source.**
- Class Javadoc (`LruAdaptiveBlockCache.java:49-136`) describing eviction thresholds and the adaptive feature, referencing HBASE-23887 (https://issues.apache.org/jira/browse/HBASE-23887; referenced, not read).
- `TestCacheOnWrite.java:167-169` raises the hard limit factor to 2.0 "due to HBASE-16287" (https://issues.apache.org/jira/browse/HBASE-16287; referenced, not read), which indicates the hard limit can reject inserts in tests where eviction lags.
- `TestLruAdaptiveBlockCache.java` (existing eviction tests: cache stays below acceptable size with synchronous eviction, `:228-261`).
- `hbase-default.xml:1010-1012` documents `hfile.block.cache.policy` (lists only LRU/TinyLFU; the code also accepts `AdaptiveLRU`).

## B. Verification solution

**B1. Claim under test.** With `hfile.block.cache.policy=AdaptiveLRU`, the L1 block cache's accounted size (`size` / `blockCacheSize`), and so the heap it retains, never exceeds `hardLimitSize = f × floor(0.99 × maxSize)` by more than one block per concurrent inserter. The plateau scales linearly with `f = hbase.lru.blockcache.hard.capacity.limit.factor` whenever eviction cannot hold the cache lower: when the eviction thread is stalled or lagging, or when `f < 0.9596`. Once the plateau is reached, further inserts are rejected (`failInsert` grows). The claim is wrong if `size` keeps growing past `hardLimitSize + T·B`, or if the plateau does not move with `f`.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ /mydata/<user>/hbase-unit/` and work only there.
- Build: `cd /mydata/<user>/hbase-unit && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveHardLimit.java`. It goes in the same package so it can override the package-private `long evict()` (`:744`) and call `acceptableSize()` (`:1301`).
- Annotate it like the existing test: `@Tag(IOTests.TAG) @Tag(SmallTests.TAG)`, JUnit 5 (`TestLruAdaptiveBlockCache.java:57-58`).
- Run: `mvn -pl hbase-server test -Dtest=TestLruAdaptiveHardLimit -Dhadoop.profile=3.0`.
- JVM options: surefire defaults. The cache holds no real bytes in this tier (items report a size only), so heap is small.

Test skeleton:

```java
static volatile boolean STALL;
static final long MAX = 10L * 1024 * 1024;   // maxSize = 10,485,760
static final int  BLK = 64 * 1024;            // item payload heapSize = 65,536
static LruAdaptiveBlockCache newCache(float f) {
  return new LruAdaptiveBlockCache(MAX, BLK, /*evictionThread*/ false,
      (int) Math.ceil(1.2 * MAX / BLK), 0.75f, 16, 0.95f, 0.99f, 0.25f, 0.50f, 0.25f,
      f, false, 16L << 20, Integer.MAX_VALUE, 500L, 0.01f) {
    @Override long evict() { return STALL ? 0L : super.evict(); }   // stalled = eviction never frees
  };
}
// Item implements Cacheable exactly like TestLruAdaptiveBlockCache.CachedItem (:880-923):
// heapSize() = ClassSize.align(65536), getBlockType() = DATA, key = new BlockCacheKey("hf", i * 65536L).
```

For each case, record:
- `O = cache.getCurrentSize()` before any insert (structure overhead);
- `B` = the size delta after the first insert;
- `H = (long)(f * cache.acceptableSize())`;
- after every `cacheBlock` call: `cache.getCurrentSize()`, the running maximum, `cache.getBlockCount()`, `cache.getStats().getFailedInserts()`.

Print one line per case: `f, mode, O, B, H, finalSize, maxSize, blockCount, failedInserts, evictedCount`.

**B2b. Knobs.**
- `f` ∈ {0.5, 1.0, 1.2 (default), 2.0}, passed as the constructor argument `hardLimitFactor`. This is the same value the Configuration constructor reads at `:339`.
  - 0.5 is below the 0.9596 threshold, so the hard limit binds even with eviction on.
  - 1.0 and 1.2 sit around maxSize.
  - 2.0 is far above it.
- Mode:
  - **S** (stalled eviction, `STALL=true`): isolates the hard limit;
  - **N** (normal synchronous eviction, `STALL=false`);
  - **C** (concurrent, stalled, 16 threads).
- Each case uses a fresh cache instance.

**B2c. Workload.**
- Insert N = 400 distinct items of 64 KiB (≈ 400 × 65.7 KB ≈ 26.3 MB accounted) in one thread. Each item is a new key, so the call never short-circuits at `:518`.
- Arithmetic: `acceptableSize = floor(10,485,760 × 0.99) ≈ 10,380,902`. So H ≈ 5,190,451 (f=0.5), 10,380,902 (1.0), 12,457,082 (1.2) and 20,761,804 (2.0). The largest H needs ⌈(20,761,804 − O)/B⌉ ≈ 316 blocks, so N = 400 crosses every H.
- Mode C: 16 threads, each inserting 25 distinct items (keys disjoint by thread), started together on a `CountDownLatch`.

**B2d. Observables and instruments.**
- The operand itself, `getCurrentSize()` (= `size`), read after each insert, and its running maximum.
- `getBlockCount()`.
- `getStats().getFailedInserts()` (incremented at `:525`, and at `:509` only for oversized blocks, which do not occur here).
- `getStats().getEvictedCount()`.

Not observable in this tier: the real heap. Items carry no payload, so the unit tier checks the mechanism only.

**B2e. Procedure.**
1. Build (B2a).
2. Add the test with one `@Test` per (mode, f): S×{0.5, 1.0, 1.2, 2.0}; N×{0.5, 1.2, 2.0}; C×{1.2}.
3. Run the `mvn ... test -Dtest=TestLruAdaptiveHardLimit` command.
4. Collect the printed lines from `hbase-server/target/surefire-reports/*TestLruAdaptiveHardLimit-output.txt`.
5. Repeat mode C 10 times (a loop inside the test) and record the maximum overshoot `finalSize − H`.

**B2f. Predictions.** B is about 65.7 KB (65,536 + `PER_BLOCK_OVERHEAD` + key), measured. O is about 10 KB, measured. k(f) = ⌈(H − O)/B⌉.

| Mode, f | finalSize | blockCount | failedInserts | evicted |
|---|---|---|---|---|
| S, 0.5 | in [H, H+B) ≈ 5.19–5.26 MB | ≈ 79 | ≈ 321 | 0 |
| S, 1.0 | in [H, H+B) ≈ 10.38–10.45 MB | ≈ 158 | ≈ 242 | 0 |
| S, 1.2 | in [H, H+B) ≈ 12.46–12.52 MB (above maxSize by ≈ 19%) | ≈ 190 | ≈ 210 | 0 |
| S, 2.0 | in [H, H+B) ≈ 20.76–20.83 MB | ≈ 316 | ≈ 84 | 0 |
| N, 0.5 | same as S, 0.5 (eviction frees nothing below minSize = 9,961,472) | ≈ 79 | ≈ 321 | 0 |
| N, 1.2 | max ≤ acceptable + B ≈ 10.45 MB; final ≤ 10.38 MB | ≈ 150–158 | 0 | > 0 (≈ 240+) |
| N, 2.0 | identical to N, 1.2 | same | 0 | same |
| C, 1.2 | in [H, H + 16·B) ≈ 12.46–13.51 MB | ≈ 190–205 | 400 − blockCount | 0 |

In mode S, finalSize is linear in f: finalSize(2.0)/finalSize(0.5) ≈ 4.0 (within 2·B/H).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Mode S plateaus in [H, H+B) for every f, failedInserts = N − blockCount | Claim confirmed: the check caps `size` at `hardLimitSize` |
| Mode S `size` grows to ≈ O + 400·B ≈ 26.3 MB for some f | Claim refuted: the check does not cap the operand |
| Mode S plateau does not scale with f (e.g. same for 1.2 and 2.0) | Claim refuted: something else bounds `size` |
| Mode N, 1.2 and 2.0 identical and ≤ acceptable + B, failedInserts 0 | Expected: with default-range factors, eviction, not the hard limit, is the binding bound when eviction keeps up |
| Mode N, 0.5 plateaus at H with no evictions | Confirmed: a factor below 0.96 makes the hard limit the cap even with eviction running |
| Mode C overshoot > 16·B | Claim refuted as to the overshoot bound (an unexpected path adds blocks) |
| Mode C overshoot in (B, 16·B) | Confirms the check-then-act race overshoot (A3 a) |
| failedInserts > 0 in mode N with f ≥ 1.0 | Unexpected: synchronous eviction failed to keep up; investigate |

**B2h. Controls.**
- Mode N at f = 1.2 versus 2.0 shows the factor does nothing while eviction keeps up. This rules out a mis-plumbed argument being mistaken for an effect in mode S.
- Mode N at 0.5 shows the cap without the `evict()` override, so the override is not what creates the plateau.
- The positive control for "the workload moves `size`": in every mode, the first ≈ k inserts raise `size` by exactly B each.
- Keys are distinct (no `:518` short-circuit). `heapSize()` of 64 KiB is far below `maxBlockSize` (no `:505` rejection). The adaptive filter is inactive (`cacheDataBlockPercent` stays 100 with no eviction thread; check `getCacheDataBlockPercent()` = 100 at end).

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB RAM, ≥ 4 cores and ≥ 15 GB free on local disk `/mydata`.
- JDK 8 (or 11), Maven ≥ 3.5.
- Build from a local copy, not the shared tree:
  ```
  rsync -a ~/hbase-2.6.7/ /mydata/<user>/hbase-build/ && cd /mydata/<user>/hbase-build
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p /mydata/<user>/hbase-run && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/<user>/hbase-run
  ```
  Call the unpacked directory `$HB`.
- Mode: pseudo-distributed on the local filesystem (no HDFS). Daemons: one HMaster, one HRegionServer and the HBase-managed ZooKeeper, each in its own JVM, so the RegionServer heap is measured in isolation.
- `$HB/conf/hbase-env.sh`:
  ```
  export JAVA_HOME=<jdk path>
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=/mydata/<user>/hbase-data/logs
  export HBASE_PID_DIR=/mydata/<user>/hbase-data/pids
  export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
  ```
- `$HB/conf/hbase-site.xml`:

  | Key | Value | Why |
  |---|---|---|
  | `hbase.cluster.distributed` | true | separate daemons |
  | `hbase.rootdir` | `file:///mydata/<user>/hbase-data/root` | local disk |
  | `hbase.wal.dir` | `file:///mydata/<user>/hbase-data/wal` | local disk |
  | `hbase.tmp.dir` | `/mydata/<user>/hbase-data/tmp` | local disk |
  | `hbase.zookeeper.property.dataDir` | `/mydata/<user>/hbase-data/zk` | local disk |
  | `hbase.unsafe.stream.capability.enforce` | false | local FS has no hflush |
  | `hfile.block.cache.policy` | `AdaptiveLRU` | selects `LruAdaptiveBlockCache` (`BlockCacheFactory.java:153-154`) |
  | `hfile.block.cache.memory.size` | `419430400` | exact maxSize = 400 MiB, independent of the reported heap max (`MemorySizeUtil.java:290-297,323-324`); 400 MiB / 2 GiB ≈ 0.195 + memstore 0.4 passes the heap check (`MemorySizeUtil.java:95-121`) |
  | `hbase.lru.blockcache.hard.capacity.limit.factor` | the knob (B3b) | — |

  Leave unset: `hbase.bucketcache.ioengine` (no L2, so data blocks go to this L1); `hfile.block.cache.size.{min,max}.range` and `hbase.regionserver.global.memstore.size.{min,max}.range` (heap tuner stays off, so `setMaxSize` is never called).
- Data and log size: about 1.6 GB of HFiles plus about 1.6 GB of WAL (cleaned after flush) under `/mydata/<user>/hbase-data`.

**B3b. Knobs.**
`f = hbase.lru.blockcache.hard.capacity.limit.factor` takes four values. Set each in `hbase-site.xml`, then **restart the RegionServer** (`$HB/bin/hbase-daemon.sh restart regionserver`). The value is read only at construction, and the restart also empties the cache.
- 0.3 and 0.6: the hard limit binds (below 0.9596).
- 1.2: the default (also run with the key absent; it must behave the same). Eviction binds.
- 1.0: optional mid point.

Positive control knob: `hfile.block.cache.memory.size` = 209715200 (200 MiB) at f = 1.2. That is a known cap through eviction, and it must move the plateau by −200 MiB × 0.95–0.99.

**B3c. Workload.**
- Load once, then flush:
  ```
  $HB/bin/hbase pe --nomapred --rows=1500000 --valueSize=1000 --blockSize=65536 sequentialWrite 1
  echo "flush 'TestTable'" | $HB/bin/hbase shell -n
  ```
  This writes about 1.5 M cells of about 1.06 KB each, about 1.6 GB of HFile data in roughly 24,000 data blocks of about 64 KiB.
- For each knob value, after the restart, read every block once with block caching on:
  ```
  $HB/bin/hbase pe --nomapred --rows=1500000 --caching=100 scan 1
  ```
  `ScanTest` uses `setCacheBlocks(opts.cacheBlocks)`, default true (`PerformanceEvaluation.java:2128-2129,764`).
- Arithmetic: 1.6 GB of blocks against H = 118.8 MiB (f=0.3), 237.6 MiB (f=0.6) and 475.2 MiB (f=1.2). Every limit is passed several times over.
- Run the scan twice per value (about 2–5 min each) to show the plateau is stable.
- Baseline run: the same scan with `--cacheBlocks=false`.

**B3d. Observables and instruments.**
- RegionServer JMX every 5 s:
  ```
  curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
  ```
  Extract `blockCacheSize` (= `size`), `blockCacheCount`, `blockCacheFailedInsertionCount`, `blockCacheEvictionCount` (evicted blocks) and `blockCacheFreeSize`. Append to a CSV with a timestamp. The metrics refresh every `hbase.regionserver.metrics.period` = 5000 ms.
- Actual heap at the plateau, after each scan, with the RegionServer pid from `jps | grep HRegionServer`:
  - `jmap -histo:live <rs-pid> > histo-f<f>-run<n>.txt`. This forces a full GC. Record the `Total` bytes and the instance count of `org.apache.hadoop.hbase.io.hfile.LruCachedBlock`, which should equal `blockCacheCount`.
  - Also `jstat -gc <rs-pid> 5000` during the scan.
  - `VmRSS` from `/proc/<rs-pid>/status` (informational).
- RegionServer log `$HBASE_LOG_DIR/hbase-*-regionserver-*.log`: the eviction-thread line "BlockCache evicted (MB): …" every 10 s (`LruAdaptiveBlockCache.java:1112-1114`).
- Not directly observable: per-request race overshoot, and blocks evicted but still referenced by RPCs. Both are small with one scanner.

**B3e. Procedure.**
1. Build and unpack (B3a). Create `/mydata/<user>/hbase-data/{root,wal,tmp,zk,logs,pids}`. Run `df -h /mydata` and confirm ≥ 15 GB free.
2. Write the configs with f = 1.2. Run `$HB/bin/start-hbase.sh`. `jps` must show HMaster, HRegionServer and HQuorumPeer.
3. Load and flush (B3c).
4. For f in 0.3, 0.6, 1.2 (key removed), 1.2 (key set), then control 200 MiB at f = 1.2:
   1. edit `hbase-site.xml`;
   2. `$HB/bin/hbase-daemon.sh restart regionserver`;
   3. wait until `echo "status 'simple'" | $HB/bin/hbase shell -n` shows 1 live server and the region is online;
   4. check the log line `Allocating BlockCache size=400 MB` (`BlockCacheFactory.java:145`);
   5. start the JMX sampler;
   6. run the scan twice;
   7. run `jmap -histo:live`;
   8. stop the sampler.
5. Baseline: f = 1.2, restart, scan with `--cacheBlocks=false`, then `jmap -histo:live`. This gives L0.
6. `$HB/bin/stop-hbase.sh`. Then `jps`: no HMaster, HRegionServer or HQuorumPeer may remain.

**B3f. Predictions.** M = 419,430,400; acceptable A = 415,236,096; min = 398,458,880; H(f) = f·A; per-block accounted size about 66 KB.

| Run | `blockCacheSize` plateau | `blockCacheCount` | failed inserts after one scan | evicted blocks | live heap − L0 |
|---|---|---|---|---|---|
| f=0.3 | H = 124.6 MB (118.8 MiB), within +2 blocks | ≈ 1,870 | ≈ 22,000 (≈ all blocks − count) | 0 | ≈ 119 MiB ± 10% |
| f=0.6 | H = 249.1 MB (237.6 MiB), within +2 blocks | ≈ 3,750 | ≈ 20,000 | 0 | ≈ 238 MiB ± 10% |
| f=1.2 (set or unset, same) | oscillates between min ≈ 380 MiB and acceptable ≈ 396 MiB; never ≥ H = 475.2 MiB | ≈ 5,800–6,000 | ≈ 0 | ≈ 18,000 | ≈ 380–396 MiB ± 10% |
| control 200 MiB, f=1.2 | ≈ 190–198 MiB | ≈ 3,000 | ≈ 0 | ≈ 21,000 | ≈ 190–198 MiB ± 10% |
| baseline, cacheBlocks=false | ≈ index/bloom blocks only (a few MiB) | small | 0 | 0 | 0 by definition |

Key relations: plateau(0.6)/plateau(0.3) ≈ 2.0, and heap difference L(0.6) − L(0.3) ≈ 119 MiB ± 15%. A second scan does not raise the plateau.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| f=0.3 and 0.6 plateau at H(f) (±2 blocks), failed inserts grow, evicted = 0; heap tracks the plateau | Claim confirmed: the hard limit caps the cache's heap |
| f=0.3 plateau ≈ f=0.6 plateau, or either rises past H + 30·B (handler count) | Claim refuted |
| `blockCacheSize` matches H but live heap does not move with f (L(0.6) − L(0.3) ≈ 0) | The accounting is capped but real heap is not; refutes the heap part of the claim |
| f=1.2 run exceeds 475.2 MiB | Claim refuted (hard limit not enforced when eviction lags) |
| f=1.2 run sits at 380–396 MiB with failed ≈ 0 | Expected: eviction binds at the default; the hard limit is a backstop |
| Control (200 MiB) does not move the plateau | Workload or instrument broken; the run is not conclusive |
| Baseline shows large cache size | Caching not disabled or another reader; the run is not conclusive |

**B3h. Controls.**
- The 200 MiB control proves the workload and instruments respond to a known cap.
- The `cacheBlocks=false` baseline isolates non-cache heap (L0).
- f=1.2 with the key set versus unset proves the key is read and the default is 1.2.
- The `Allocating BlockCache size=400 MB` log line and the `LruCachedBlock` instance count tie the metric to real objects. Check that the RegionServer log names `LruAdaptiveBlockCache` (e.g. its `BlockCache evicted (MB)` line), to rule out the default `LruBlockCache` being used.
- A restart before each value removes carry-over, and the second scan shows stability.
- No L2 cache and no heap tuner, so `maxSize` stays fixed.

**B4. Risks and cleanup.**
- Unit tier: builds only in `/mydata/<user>/hbase-unit`, nothing left running after surefire. `rm -rf` the copy when done.
- Cluster tier disk: about 3–4 GB under `/mydata/<user>/hbase-data`; check `df` first.
- Ports 16000, 16010, 16020, 16030 and 2181 must be free; check with `ss -ltn` before starting. If the host is shared, set `hbase.zookeeper.property.clientPort` and the master/RS ports to unused values.
- Memory: 1 GiB master + 2 GiB RS + ZK + PE client ≈ 4 GiB.
- Cleanup: `$HB/bin/stop-hbase.sh`. If needed, `$HB/bin/hbase-daemon.sh stop regionserver|master|zookeeper`. Confirm with `jps` that no `HMaster`, `HRegionServer`, `HQuorumPeer` or `PerformanceEvaluation` remains. Then `rm -rf /mydata/<user>/hbase-data /mydata/<user>/hbase-run /mydata/<user>/hbase-build` once results are copied out.
- Never point any directory at shared storage or at the source tree.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java (size computation)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java (grep: key and default)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (grep: range keys, setMaxSize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/LocalHBaseCluster.java (grep: info ports)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (lines 1060-1075)
- hbase-common/src/main/resources/hbase-default.xml (grep: block cache keys)
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestCacheOnWrite.java (lines 160-175)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, ScanTest, SequentialReadTest)
- bin/hbase (grep: pe, ltt), conf/hbase-env.sh (grep), conf/hbase-site.xml
- pom.xml (grep: junit jupiter, surefire)

## D. Stage-4 feedback

none yet
