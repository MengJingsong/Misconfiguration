# hfile.block.cache.size — verification solution  <!-- file: cases/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`TinyLfuBlockCache.java:93`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L93): `Caffeine.newBuilder().executor(executor).maximumWeight(maximumSizeInBytes)`, in the constructor `TinyLfuBlockCache(long maximumSizeInBytes, long avgBlockSize, long maxBlockSize, Executor executor)`. Line 93 is not an `if`: the comparison of usage against the limit is inside the Caffeine library (`maximumWeight` + `weigher`, lines 93-97). The enclosing method (`[function]`) is the constructor `TinyLfuBlockCache`; the limit-side operand is `maximumSizeInBytes`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the L1 block cache built with `hfile.block.cache.policy=TinyLFU` hands `hfile.block.cache.size` × max heap to Caffeine as `maximumWeight`, each entry weighs the block's `heapSize()`, and Caffeine evicts when the summed weight goes over it. So the on-heap bytes held by cached blocks should follow the key. The only slack is a short overshoot while eviction runs asynchronously, plus per-entry key and node overhead that the weigher does not count (well under 1% for 64 KB blocks). |
| Ground | — |

> Naming note. `[constraint]` = `hfile.block.cache.size`, the key a user tunes for the L1 cache size.
> It is the primary of several sources (see A1); `hfile.block.cache.memory.size` takes precedence
> when set. `[function]` = `TinyLfuBlockCache` (constructor enclosing line 93). `[operand]` =
> `maximumSizeInBytes`.

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hfile.block.cache.size`. **Kind:** configuration key (float fraction of max heap).
- **Declared:** [`HConstants.java:1064`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1064) (`HFILE_BLOCK_CACHE_SIZE_KEY = "hfile.block.cache.size"`). The Java default is `HFILE_BLOCK_CACHE_SIZE_DEFAULT = 0.4f` (`HConstants.java:1066`). `hbase-default.xml:1015-1016` also sets 0.4 ("Percentage of maximum heap (-Xmx setting) to allocate to block cache"). The two agree, so there is no conflict.
- **Unit:** a fraction of the JVM's `MemoryMXBean.getHeapMemoryUsage().getMax()`. It turns into bytes as `(long)(heapMax * fraction)` (`MemorySizeUtil.java:318-327`).
- **Other sources of the same byte value:**
  - `hfile.block.cache.memory.size` (`HConstants.java:1071`; `hbase-default.xml:1023`, empty by default). This is an absolute size in bytes or a human-readable size. When it is > 0 it takes precedence (`MemorySizeUtil.getBlockCacheHeapPercent` lines 272-281 and `getOnHeapCacheSize` lines 326-327).
  - `hfile.onheap.block.cache.fixed.size` (`HConstants.java:1078-1080`, default 0). If it is > 0 and smaller than the percentage, it wins (`MemorySizeUtil.java:319-324`). It is normally used only by `ClientSideRegionScanner`.
  - The JVM `-Xmx` (heapMax).
  - At runtime, `HeapMemoryManager` may resize the cache through `setMaxSize` (`HeapMemoryManager.java:404`, which calls `TinyLfuBlockCache.setMaxSize` → `policy.setMaximum`, `TinyLfuBlockCache.java:142-144`). This happens only when `hfile.block.cache.size.min.range` / `.max.range` (or the memstore equivalents) are set to differ from the initial value. Tuning is off by default (`HeapMemoryManager.java:159-188`).
- **Selection of TinyLFU:** `hfile.block.cache.policy=TinyLFU` (`BlockCacheFactory.java:50-51`; `hbase-default.xml:1010`, default `LRU`).
- **How set:** `hbase-site.xml` on the RegionServer. It is read once at block-cache creation (`HRegionServer.java:696` → `BlockCacheFactory.createBlockCache` → `createFirstLevelCache`, `BlockCacheFactory.java:138-152`), so a change needs a RegionServer restart. `update_config` does not rebuild the block cache.
- **Process:** the HRegionServer (and the HMaster only if it carries tables, `HRegionServer.java:691-696`).
- **Validation:** `getOnHeapCacheSize` returns -1 (no L1 cache) if the fraction is ≤ 0.0001, and throws if it is > 1.0 (`MemorySizeUtil.java:304-312`). At RS start, memstore fraction + cache fraction + 0.2 free must be ≤ 100% (`MemorySizeUtil.java:95-121`).

**A2. What it caps.** RegionServer **JVM heap** held by L1-cached HFile blocks (data, index, bloom and meta blocks when no L2 BucketCache is configured). The quantity Caffeine compares to `maximumSizeInBytes` is the summed entry weight `policy.weightedSize()`. Each entry's weight is `(int)min(value.heapSize(), Integer.MAX_VALUE)` (`TinyLfuBlockCache.java:95-96`). For an `HFileBlock` that is `FIXED_OVERHEAD + fileContext.heapSize() + align(buf.capacity() + MULTI_BYTE_BUFFER_HEAP_SIZE)`, aligned (`HFileBlock.java:719-727`). HBase exposes it as `getCurrentSize()` / `heapSize()` (`TinyLfuBlockCache.java:127-139`) and as the RegionServer metric `blockCacheSize` (`MetricsRegionServerWrapperImpl.java:267-268`).

**A3. Mechanism.**

1. RS start: `HRegionServer.java:696` → `BlockCacheFactory.createBlockCache(conf)` (`BlockCacheFactory.java:110-131`) → `createFirstLevelCache` (`:138-158`). There `cacheSize = MemorySizeUtil.getOnHeapCacheSize(c)` (`:139`; derivation in A1), `blockSize = hbase.blockcache.minblocksize` (default 64 KiB, `HConstants.java:51`), and for policy `TinyLFU` the code calls `new TinyLfuBlockCache(cacheSize, blockSize, ForkJoinPool.commonPool(), c)` (`:151-152`).
2. The 4-arg constructor reads `hbase.tinylfu.max.block.size` (default 16 MiB, `TinyLfuBlockCache.java:58-59, 80`) and calls the main constructor.
3. **The enforcement site:** [`TinyLfuBlockCache.java:93-97`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L93-L97). The Caffeine cache is built with `maximumWeight(maximumSizeInBytes)`, a weigher of `heapSize()`, and an `initialCapacity` of `ceil(1.2·max/avgBlockSize)`. The comparison "weighted size > maximum → evict" runs inside Caffeine 2.8.1 (`pom.xml:578`) during its maintenance task, on `ForkJoinPool.commonPool()`, or on the writing thread when its write buffer is full. Caffeine uses W-TinyLFU to decide which entry goes: the new candidate or a victim from the main space. Either way, after maintenance the weighted size is ≤ maximum.
4. Insert path `cacheBlock` (`TinyLfuBlockCache.java:186-198`):
   - The block is first checked against `maxBlockSize` (line 187, a separate constraint). Blocks over 16 MiB are not cached, and the warning wrongly prints `DEFAULT_MAX_BLOCK_SIZE` instead of `maxBlockSize` (line 192; cosmetic).
   - Otherwise the block is turned into an on-heap block (`asReferencedHeapBlock`, lines 215-224). A shared or off-heap block is deep-cloned onto the heap (`HFileBlock.deepCloneOnHeap`, `HFileBlock.java:2214-2218`). Then `cache.put`.
   - So everything this cache holds is on the heap and is weighed by its heap size.
5. Outcomes when the limit is reached:
   - Caffeine evicts the entry (`RemovalCause.SIZE`). `EvictionListener.onRemoval` (lines 297-317) records the eviction (`stats.evict()`, `recordEviction`, lines 326-330) and, if a victim cache is set (an L2 BucketCache), hands the block to it.
   - Nothing is rejected back to the caller, and the read still returns the block.
   - Explicit removals (`evictBlock`, lines 227-233) call `release()`.
6. **Bypasses and overshoot:**
   - (a) Eviction is asynchronous. Between `put` and maintenance, the map can hold more than `maximumSizeInBytes`. The Caffeine docs say weights are computed at insert or update time and are static (Caffeine wiki, "Eviction"), and eviction runs in batched maintenance. The overshoot is bounded by the pending write buffer.
   - (b) The weigher counts only `value.heapSize()`. The `BlockCacheKey`, the Caffeine node, the frequency sketch and the hash table (pre-sized by `initialCapacity`) are not counted.
   - (c) An evicted block still referenced by an in-flight RPC or scanner (`retain()` in `getBlock`, line 158) stays on the heap until it is released.
   - (d) `setMaxSize` (line 143) can change the cap at runtime when the heap tuner is on.
   - (e) The weight is capped at `Integer.MAX_VALUE`, which does not matter because blocks are ≤ 16 MiB.

**A4. Other consumers.** These use the same RS heap outside this cap:

- memstores (`hbase.regionserver.global.memstore.size`, default 0.4 of heap, `MemorySizeUtil.java:39,53`) and MSLAB chunks;
- RPC call queues and request/response buffers;
- scanner result batches;
- the RPC `ByteBuffAllocator` pool (off-heap direct buffers, not heap);
- an L2 BucketCache when `hbase.bucketcache.ioengine` is set (off-heap or file, not this cap). In that case L1 holds only index and bloom blocks, through `CombinedBlockCache`;
- region and store metadata, the WAL, and the MOB file cache;
- on a master that carries tables, master structures.

The cluster tier keeps these steady (read-only workload after a flush, no L2) and subtracts a baseline.

**A5. Evidence beyond the source.**

- HBASE-15560 "TinyLFU-based BlockCache", fixed in 2.3.0 (https://issues.apache.org/jira/browse/HBASE-15560): it introduced this class on Caffeine.
- Caffeine wiki "Eviction" (https://github.com/ben-manes/caffeine/wiki/Eviction): "weights are computed at entry creation and update time, are static thereafter".
- Existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuBlockCache.java`. `testCacheEvictionSimple` (lines 99-122) asserts `heapSize() < maxSize` after inserting 11 blocks into a 10-block cache with a synchronous executor (`Runnable::run`). `testResizeBlockCache` (≈ lines 194-213) shows `setMaxSize` evicting down.

## B. Verification solution

**B1. Claim under test.** With `hfile.block.cache.policy=TinyLFU`:

- the TinyLfuBlockCache's weighted size never stays above `maximumSizeInBytes = hfile.block.cache.size × heapMax` (or `hfile.block.cache.memory.size` when set) once eviction has run;
- the RegionServer's live heap held by cached blocks rises with the key and levels off at that value (within +5% for per-entry overhead and in-flight references), even when the data read is far larger than the cap.

The claim is wrong if usage, after the cache has had time to evict, stays well above the cap or does not change with the key.

### B2. Unit tier

**B2a. Environment and build.**

- Linux, JDK 8, Maven ≥ 3.5.
- Copy the source to local disk, never building in the shared copy:
  ```
  WORK=/mydata/$USER-tinylfu    # any local disk with ≥ 15 GB free
  mkdir -p $WORK
  rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
  ```
- Build:
  ```
  cd $WORK/hbase-src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- New test file (in the copy only):
  `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuCapBound.java`.
  It goes in package `org.apache.hadoop.hbase.io.hfile`, so it can reach the package-private field `cache` (`TinyLfuBlockCache.java:69`) and `CacheTestUtils`. Use JUnit 5 like the existing test (`@Tag(IOTests.TAG) @Tag(SmallTests.TAG)`).
- JVM: the surefire default `-Xmx2200m` (`pom.xml:728,739`). Pass `-Dsurefire.Xmx=2200m` explicitly so heapMax is known.

**B2b. Knobs.**

- **Test A, direct constructor (the line-93 operand):** `maximumSizeInBytes` M ∈ {8 MiB, 32 MiB, 128 MiB}. Use the production executor `ForkJoinPool.commonPool()`, plus a run with `Runnable::run` for comparison. These span 16× and stay well inside a 2.2 GB test heap.
- **Test B, configuration path:** `BlockCacheFactory.createBlockCache(conf)` with `hfile.block.cache.policy=TinyLFU`, no `hbase.bucketcache.ioengine`, and `hfile.block.cache.size` f ∈ {0.02, 0.05, 0.10}. That gives about 44 / 110 / 220 MB with heapMax ≈ 2200 MiB; record the exact `getMax()`.
- **Test B, precedence:** f = 0.10 with `hfile.block.cache.memory.size=67108864` (plain bytes, to avoid suffix ambiguity).

**B2c. Workload.**

- Blocks come from `CacheTestUtils.generateHFileBlocks(65536, 1)`, called one block at a time inside the loop so the test never holds them all. Each is a heap `HFileBlock` of 64 KiB payload, and `isSharedMem()` is true, so `cacheBlock` deep-clones it.
- Let w = `cache.getCurrentSize()` after inserting exactly one block and calling `cache.cache.cleanUp()`. That is the weight of one cached clone, ≈ 64 KiB + a few hundred bytes.
- Insert N = ceil(4·M / w) distinct blocks. That is 4× the cap: M = 128 MiB → ≈ 8 190 blocks of ≈ 65.8 KB, about 512 MiB generated in total. Only ≈ M stays reachable.
- Phase 2: re-read (`getBlock(key, true, false, true)`) a random 25% of the last N/4 keys, then insert another N/4 new blocks. This exercises admission and frequency.
- For Test B, compute M from `((TinyLfuBlockCache) bc).size()` and use the same N rule.

**B2d. Observables and instruments.**

- The operand: `cache.getCurrentSize()` (= `policy.weightedSize()`), `cache.size()` (= `policy.getMaximum()`), `getBlockCount()`, `getStats().getEvictionCount()`.
- Sampling:
  - every 256 inserts *without* `cleanUp()`, which shows any transient overshoot;
  - at the end, after `cache.cache.cleanUp()`, which forces maintenance.
- Secondary measure of the actual resource: heap used after `System.gc()` (3 calls, 200 ms apart), via `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`, before the first insert and after the final `cleanUp()`. Drop all references to generated blocks before measuring. This is noisy and only a cross-check.
- Not directly observable: Caffeine's internal write-buffer depth. The overshoot is seen only through mid-run samples.
- Print one line per sample: `M, i, currentSize, blockCount, evictions`.

**B2e. Procedure.**

1. Write `TestTinyLfuCapBound` with three `@Test` methods:
   - `directCap()` loops over M ∈ {8, 32, 128} MiB × executor ∈ {commonPool, Runnable::run};
   - `confCap()` loops over f;
   - `memorySizePrecedence()`.

   Each creates a fresh cache, runs B2c, logs the samples and asserts:
   - (i) `size() == M`, or `== (long)(getMax()*f)`, or `== 67108864`;
   - (ii) after `cleanUp()`, `getCurrentSize() <= size()`;
   - (iii) `getCurrentSize() >= size() - 2*w`;
   - (iv) `getEvictionCount() > 0`;
   - (v) heap delta ≤ 1.10·M.

   Call `cache.shutdown()` at the end of each.
2. Run:
   ```
   cd $WORK/hbase-src
   mvn -pl hbase-server test -Dtest=TestTinyLfuCapBound -Dhadoop.profile=3.0 -Dsurefire.Xmx=2200m
   ```
3. Collect `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.io.hfile.TestTinyLfuCapBound-output.txt`.
4. Also run the existing `-Dtest=TestTinyLfuBlockCache` as a sanity check.

**B2f. Predictions.**

| Case | After cleanUp: currentSize | blockCount | Mid-run max currentSize / M | Heap Δ |
|---|---|---|---|---|
| M = 8 MiB | ∈ (8 MiB − 2w, 8 MiB] | ≈ floor(8 MiB / w) ≈ 127 | ≤ 1.05 (commonPool), ≤ 1.0 (Runnable::run) | ≈ 8–9 MiB |
| M = 32 MiB | ∈ (32 MiB − 2w, 32 MiB] | ≈ 509 | ≤ 1.05 / 1.0 | ≈ 32–35 MiB |
| M = 128 MiB | ∈ (128 MiB − 2w, 128 MiB] | ≈ 2 039 | ≤ 1.05 / 1.0 | ≈ 128–138 MiB |
| f = 0.02 / 0.05 / 0.10 | ≤ size() = (long)(getMax·f) ≈ 44 / 110 / 220 MB, and ≥ size() − 2w | ∝ f | ≤ 1.05 | ≈ size() |
| f = 0.10 + memory.size = 64 MiB | size() = 67 108 864; currentSize ≤ that | ≈ 1 019 | ≤ 1.05 | ≈ 64–70 MiB |

- Final currentSize/M ≈ 1 (> 0.99) for every M.
- currentSize scales linearly with M and f.
- Evictions ≈ N − blockCount.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| After `cleanUp()`, currentSize ≤ M and ≥ M − 2w for all M and f; evictions > 0 | Claim supported at the operand level |
| currentSize > M after `cleanUp()` | **Claim wrong**: Caffeine does not enforce `maximumWeight` as traced |
| currentSize ≪ M (for example < 0.9·M) after 4·M of inserts | Cap binds lower than configured. Admission or weigher mismatch: the claim "follows the key" is only partly true; investigate `w` |
| `size()` ≠ the derived value (Test B) | The derivation in A1 is wrong; re-trace `MemorySizeUtil` |
| Mid-run overshoot > 1.05·M with commonPool, none with Runnable::run | Asynchronous eviction overshoots more than expected. The claim still holds at steady state; record the bound |
| Heap Δ > 1.2·M while currentSize ≤ M | The weigher undercounts real heap: the key caps the metric but not the memory. **Claim wrong** for the actual resource |
| Heap Δ ≈ M | Supports the claim for the actual resource |

**B2h. Controls.**

- **`Runnable::run` executor:** synchronous maintenance, so there is no async overshoot. It separates the asynchrony effect from the cap itself.
- **Under-cap control:** insert only 0.5·M of blocks. Expect currentSize ≈ 0.5·M and zero evictions. This shows evictions are caused by the cap, not something else.
- **Linearity across M and f:** rules out a fixed internal bound.
- **Unique keys:** fresh random hfile names from `generateHFileBlocks` ensure growth is not hidden by key collisions.
- **Dropped references:** drop the generated-block references before the heap measurement, so the test's own references do not inflate it.

### B3. Cluster tier

**B3a. Environment and build.**

*Host and build:*

- One Linux host, ≥ 8 GB RAM free, ≥ 4 cores, ≥ 25 GB free on local disk at `$RUN` (for example `/mydata/$USER-tinylfu/run`).
- Pseudo-distributed on the local filesystem: separate JVMs for ZooKeeper (HQuorumPeer), HMaster and one HRegionServer.
- Build in the copy from B2a:
  ```
  cd $WORK/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN    # gives $RUN/hbase-2.6.7
  export HBASE_HOME=$RUN/hbase-2.6.7
  ```

*`$HBASE_HOME/conf/hbase-env.sh` (append):*

```
export JAVA_HOME=<jdk8 path>
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_HEAPSIZE=1G                       # master and ZK
export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"
```

G1 makes `getMax()` equal to `-Xmx`, which is 4 294 967 296 bytes.

*`$HBASE_HOME/conf/hbase-site.xml` (replace):*

| Key | Value |
|---|---|
| `hbase.cluster.distributed` | `true` |
| `hbase.rootdir` | `file://$RUN/hbase-root` |
| `hbase.wal.dir` | `file://$RUN/hbase-wal` |
| `hbase.tmp.dir` | `$RUN/tmp` |
| `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
| `hbase.zookeeper.quorum` | `localhost` |
| `hbase.unsafe.stream.capability.enforce` | `false` |
| `hfile.block.cache.policy` | `TinyLFU` |
| `hfile.block.cache.size` | knob value |

Do not set `hbase.bucketcache.ioengine`, `hfile.block.cache.memory.size`, or `hfile.block.cache.size.min.range` / `.max.range`, so the tuner stays off.

**B3b. Knobs.** `hfile.block.cache.size` f ∈ {0.1, 0.2, 0.4}:

- caps ≈ 429 / 859 / 1 718 MB with a 4 GiB heap;
- 0.4 is the default and the largest that passes the 0.4 memstore + 0.2 free check (`MemorySizeUtil.java:95-121`);
- the 4× range gives a clear slope.

Set it in `hbase-site.xml` and restart the RegionServer only (`hbase-daemon.sh restart regionserver`). An online change is not possible because the cache is built at start (A1).

Optional: f = 0.4 with `hfile.block.cache.memory.size=536870912` (512 MiB), to check precedence end to end.

**B3c. Workload.**

1. Load about 4 GB of user data, ≈ 2.3× the largest cap:
   ```
   hbase pe --nomapred --presplit=4 --rows=1000000 --valueSize=1000 sequentialWrite 4
   ```
   That is 4 000 000 rows × (1000 B value + ≈ 60 B key/KV overhead) ≈ 4.2 GB, in 4 regions.
2. Then in `hbase shell`:
   ```
   flush 'TestTable'
   ```
   Check with `du -sh $RUN/hbase-root/data/default/TestTable` (expect ≈ 4.2 GB). The load is done once, at f = 0.4.
3. Read workload per knob value, after each RS restart (the cache starts empty):
   ```
   hbase pe --nomapred --rows=1000000 scan 4
   ```
   This scans the whole table once with `cacheBlocks=true` (PE default, `PerformanceEvaluation.java:764, 2128-2129`), ≈ 65 000 data blocks of 64 KiB, about 4.2 GB passing through a cache of at most 1.7 GB.
4. Then a second pass:
   ```
   hbase pe --nomapred --rows=250000 randomRead 4
   ```
   This adds re-references so TinyLFU admits by frequency.
5. Duration ≈ 5–15 min per knob value.
6. If `hbase pe` is not on the distribution's classpath, add `hbase-mapreduce/target/hbase-mapreduce-2.6.7-tests.jar` from the build to `HBASE_CLASSPATH`. As a fallback, use `hbase ltt -write 1:1000:4 -num_keys 4000000` to load and `hbase ltt -read 100:4 -num_keys 4000000` to read.

**B3d. Observables and instruments.**

- **Operand, as reported by the RS:**
  ```
  curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'
  ```
  Read `blockCacheSize`, `blockCacheFreeSize`, `blockCacheCount`, `blockCacheEvictionCount` and `blockCacheHitCount`. Sample every 5 s during and after the reads; the metric refreshes about every 5 s.
- **The cap itself:** the RS log line `Allocating BlockCache size=… , blockSize=64 KB` (`BlockCacheFactory.java:145`), and `blockCacheSize + blockCacheFreeSize` (= `size()`).
- **Actual resource, live RS heap:**
  ```
  RS=$(jps | awk '/HRegionServer/{print $1}')
  jcmd $RS GC.class_histogram > $RUN/hist-<f>-<phase>.txt
  ```
  This forces a full GC; take the `Total` line (live bytes) and the `[B` (byte[]) row. Also sample `jstat -gc $RS 5s` (OU/EU) during the run.
- **Process-level cross-check:** `grep VmRSS /proc/$RS/status` (bounded by `-Xmx4g`, so it is coarse).
- **Not directly observable:** how much heap is Caffeine node or key overhead versus block payload. It is estimated as live heap minus `blockCacheSize` minus the baseline.

**B3e. Procedure.**

1. Check that ports 2181, 16000, 16010, 16020 and 16030 are free (`ss -ltn`). Make `$RUN/{hbase-root,hbase-wal,tmp,zk,logs,pids}`.
2. Start the daemons individually (no ssh needed):
   ```
   $HBASE_HOME/bin/hbase-daemon.sh start zookeeper
   $HBASE_HOME/bin/hbase-daemon.sh start master
   $HBASE_HOME/bin/hbase-daemon.sh start regionserver
   ```
   Wait for `status` in `hbase shell` to report 1 live server.
3. With f = 0.4, load and flush (B3c steps 1–2).
4. For each f in {0.1, 0.2, 0.4}:
   1. Set f in `hbase-site.xml` and run `hbase-daemon.sh restart regionserver`. Wait until all 4 regions are open (`hbase shell` → `list_regions 'TestTable'`). Grep the RS log for `Allocating BlockCache size=` and record the cap C(f).
   2. **Baseline (control):**
      ```
      hbase pe --nomapred --rows=1000000 --cacheBlocks=false scan 4
      ```
      Then record JMX (`blockCacheSize` = b0, which should hold only index and bloom blocks), and run `jcmd GC.class_histogram`. Its Total is L0.
   3. **Cached scan:** `hbase pe --nomapred --rows=1000000 scan 4`, sampling JMX every 5 s. Then run `randomRead` as in B3c. Wait 30 s idle.
   4. Record JMX (`blockCacheSize` = S(f), evictions E(f)) and take `jcmd GC.class_histogram`. Its Total is L1(f).
   5. Repeat step 4 once more after another 60 s idle, to check steady state.
5. Stop everything:
   ```
   hbase-daemon.sh stop regionserver
   hbase-daemon.sh stop master
   hbase-daemon.sh stop zookeeper
   jps     # must show no HMaster, HRegionServer or HQuorumPeer
   ```

**B3f. Predictions.** With C(f) = (long)(4 294 967 296 × f):

| f | C(f) | S(f) after reads | blockCacheCount | E(f) | L1(f) − L0 |
|---|---|---|---|---|---|
| 0.1 | ≈ 429.5 MB | ∈ [0.97·C, C], never sustained > C | ≈ C / 65.6 KB ≈ 6 500 | > 50 000 | ≈ C − b0, within [0.9·C, 1.08·C] |
| 0.2 | ≈ 859 MB | ∈ [0.97·C, C] | ≈ 13 100 | > 45 000 | within [0.9·C, 1.08·C] |
| 0.4 | ≈ 1 718 MB | ∈ [0.97·C, C] | ≈ 26 200 | > 35 000 | within [0.9·C, 1.08·C] |

- During the scan, S(f) samples may exceed C(f) only briefly, by < 5%.
- L1 − L0 rises roughly linearly with f: from 0.1 to 0.4 it grows by about 1.29 GB ± 10%.
- The byte[] row of the histogram grows by about the same amount.
- Memstore stays ≈ 0 (read-only), so it does not confound the result.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| S(f) ≤ C(f) at steady state, S ≈ C, E > 0, L1 − L0 ≈ C(f) and linear in f | Claim supported: the key caps the actual heap |
| S(f) > C(f) at steady state (beyond one 5 s sample) | **Claim wrong** at the operand level |
| S(f) ≤ C(f) but L1 − L0 > 1.2·C(f), growing with read volume | **Claim wrong** for the resource: the weigher undercounts, or evicted blocks are retained |
| L1 − L0 does not change with f | **Claim wrong**: usage does not follow the key |
| S(f) ≪ C(f) with E > 0 | The cap binds lower than configured (admission behaviour); partial support |
| E = 0 and S < C | The workload never reached the cap: not confirmed; increase data or rerun the scan |
| Allocated size ≠ (long)(getMax·f) | The derivation in A1 is wrong; check heapMax and the precedence keys |

**B3h. Controls.**

- **The `--cacheBlocks=false` scan** gives the baseline L0 with the same daemons, data and read path but no data blocks admitted. The difference isolates cache-held heap.
- **Three f values on the same data and heap** rule out a cap from heap size or GC.
- **Read-only after flush:** memstore and WAL are idle.
- **No L2 BucketCache:** the RPC pool is off-heap and not counted in the class histogram's heap total.
- **Optional positive comparison:** the same run with `hfile.block.cache.policy=LRU`, whose eviction is a known cap. Expect similar S and L1 − L0. If TinyLFU deviates while LRU follows, the deviation is TinyLFU-specific.
- **A second steady-state histogram** rules out transient garbage or in-flight references.

**B4. Risks and cleanup.**

- **Disk:** ≈ 4.2 GB of HFiles + up to ≈ 4.5 GB of WAL (until archived/cleaned) + logs, all under `$RUN` on local disk. Check `df -h $RUN` ≥ 25 GB before starting.
- **Memory:** RS 4 GiB + master 1 GiB + ZK 1 GiB + PE client ≈ 1 GiB, so ≈ 7–8 GB. Do not run on a host with less free RAM.
- **Ports:** 2181 and 16000–16030. Abort if they are in use (another HBase or ZK).
- **No shared storage**, no HDFS, no Kerberos.
- **Unit tier:** the test file and the build live only in `$WORK/hbase-src`; surefire forks are gone when Maven exits.
- **Cleanup:** stop the daemons as in B3e step 5. Run `jps` and kill any leftover HRegionServer, HMaster, HQuorumPeer or PerformanceEvaluation by pid. Then `rm -rf $RUN` (and `$WORK` when done). Leave `~/hbase-2.6.7` unchanged.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuBlockCache.java
hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/CacheTestUtils.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
bin/hbase
conf/hbase-env.sh
conf/hbase-site.xml
pom.xml
https://issues.apache.org/jira/browse/HBASE-15560
https://github.com/ben-manes/caffeine/wiki/Eviction

## D. Stage-4 feedback

none yet
