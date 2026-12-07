# hbase.mob.file.cache.size — verification solution  <!-- file: cases/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MobFileCache.java:219`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java#L219) — `if (map.size() > mobFileMaxCacheSize) { evict(); }` in `MobFileCache.openFile` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the key caps the number of MOB HFile readers that the RegionServer keeps open in its MOB file cache at `mobFileMaxCacheSize + 1` (LRU eviction to half on the next miss). Each open reader keeps an open file handle and heap for its trailer, file info and loaded root block index. So RegionServer heap held by cached MOB readers is bounded by about (cap+1) × (per-reader footprint). The bound is approximate: it can overshoot under concurrency, and evicted readers still in use stay open until released. |
| Ground | — |

Name parts: constraint `hbase.mob.file.cache.size`; function `openFile` (the method that encloses the given if statement; the periodic `evict()` at `MobFileCache.java:145` is a second enforcement point that uses the same limit); operand `mobFileMaxCacheSize`.

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.mob.file.cache.size`. Kind: configuration key.
- Declared as `MobConstants.MOB_FILE_CACHE_SIZE_KEY` in [`MobConstants.java:37`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobConstants.java#L37). The Java default is `DEFAULT_MOB_FILE_CACHE_SIZE = 1000` (`MobConstants.java:38`). `hbase-default.xml:1857-1867` gives the value `1000` and describes it as the "Number of opened file handlers to cache". Both defaults are the same. At runtime `hbase-default.xml` is loaded into the `Configuration`, so its value is the one used when `hbase-site.xml` does not set the key. The Java constant applies only if the key is missing from every resource.
- Unit: a count of cached MOB files (open MOB HFile readers). It is not bytes.
- Read once, in the `MobFileCache` constructor (`MobFileCache.java:104-105`), into the final field `mobFileMaxCacheSize` (`MobFileCache.java:98`). A value ≤ 0 disables the cache (`isCacheEnabled = mobFileMaxCacheSize > 0`, line 106). A negative value also reaches `new ConcurrentHashMap<>(mobFileMaxCacheSize)` (line 107), which throws `IllegalArgumentException` for a negative initial capacity, so RegionServer start-up fails. The value also sizes the map, and `ConcurrentHashMap` allocates its table lazily at the first insert. So a very large value (for example 10^7) allocates a large table array at the first MOB read: a side cost of the knob itself.
- Who reads it:
  - The RegionServer, which creates one cache per process in `HRegionServer.java:693-701`. An HMaster that does not carry tables skips it (`isMasterNotCarryTable`).
  - `ClientSideRegionScanner` (snapshot scans in a client JVM), which creates its own cache (`ClientSideRegionScanner.java:82`).
- How it is set: `hbase-site.xml` on the RegionServer. It needs a **RegionServer restart**. `MobFileCache` is not a `ConfigurationObserver`, and the field is final, so `update_config` has no effect.
- Related keys (not tuned here): `hbase.mob.cache.evict.remain.ratio` (default `0.5f`, `MobConstants.java:46,53`, `hbase-default.xml:1877`) sets how many entries stay after an eviction. `hbase.mob.cache.evict.period` (default 3600 s, `MobConstants.java:45,54`) sets the period of the background eviction.

**A2. What it caps.**
- The resource: RegionServer heap and open file handles, used by MOB HFile readers that `MobFileCache` keeps open between reads. The disk itself is not capped.
- Each cached entry is a `CachedMobFile` that wraps an `HStoreFile` whose reader has been initialized (`CachedMobFile.java:44-50,88-91`, `MobFile.java:114-116`). Opening the reader (`HStoreFile.open`, `HStoreFile.java:398-421`) does three things:
  - It opens an input stream. `FSDataInputStreamWrapper.java:122,158-163` opens it, switches to the no-checksum stream and closes the first, leaving about one handle per reader.
  - It reads the trailer and file info.
  - It loads the root data index, the meta index and the remaining load-on-open blocks onto the heap (`HFileInfo.initMetaAndIndex`, `HFileInfo.java:366-404`). The index heap is reported by `StoreFileReader.indexSize()` (`StoreFileReader.java:614`, `HFileReaderImpl.java:259-261`).
- With a single-level index, the per-reader heap grows with the number of data blocks in the MOB file.
- The quantity compared against the limit: `map.size()`, the number of `CachedMobFile` entries in the cache's `ConcurrentHashMap` (`MobFileCache.java:77,219,145`).

**A3. Mechanism.**
1. Every MOB value read goes through the cache. A scan or get on a MOB family returns reference cells. `MobStoreScanner.java:79` / `ReversedMobStoreScanner.java:78` call `HMobStore.resolve` (`HMobStore.java:334-361`), which calls `readCell` (`HMobStore.java:402-445`). `readCell` calls `mobFileCache.openFile(...)` (line 411), reads the cell, and in `finally` calls `mobFileCache.closeFile(file)` (line 430). MOB compaction resolves cells the same way (`DefaultMobStoreCompactor.java:195`).
2. `openFile` (`MobFileCache.java:204-235`):
   - If the cache is disabled, it opens a plain `MobFile` that the caller closes after the read. Nothing is kept.
   - Otherwise it looks the file name up in `map`, then takes a per-file striped `IdLock` and checks again.
   - On a miss, it runs the check **[`MobFileCache.java:219`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java#L219)** `if (map.size() > mobFileMaxCacheSize)`:
     - **true** → `evict()` runs inline (line 220).
     - **false** → no eviction.
   - Either way it then creates and opens the new `CachedMobFile` (`create` + `open`, lines 222-223; reference count 1), puts it in `map` (line 224), counts a miss (line 225), and calls `open()` again (line 228; reference count 2) before returning. The caller's `closeFile` brings the count back to 1, the cache's own reference.
3. `evict()` (`MobFileCache.java:136-170`):
   - It takes `evictionLock` with `tryLock`. If another thread holds it, it returns at once (lines 139-141) **without evicting**.
   - It returns if `map.size() <= mobFileMaxCacheSize` (line 145).
   - Otherwise it sorts the entries by last access, most recent first (`CachedMobFile.compareTo`, `CachedMobFile.java:56-60`). It keeps the first `start = (int)(mobFileMaxCacheSize * evictRemainRatio)` entries and removes the rest from `map` (lines 148-159).
   - After releasing the lock, it calls `closeFile` on each removed entry (lines 165-167). This decrements the reference count, and the reader is closed only when the count reaches 0 (`CachedMobFile.java:98-103`, `MobFile.java:122-127` → `HStoreFile.closeStoreFile`, `HStoreFile.java:593-598`).
4. Background eviction: the same `evict()` runs every `hbase.mob.cache.evict.period` seconds (lines 109-121, default 3600 s).
5. Resulting bound, for a single thread: the check uses `>`, so the map grows to `C+1` entries before an eviction can trigger (with `C = mobFileMaxCacheSize`). The next miss evicts down to `K0 = (int)(C × 0.5)` entries and then adds one. The size therefore cycles between `K0+1` and `C+1`. The existing test confirms the `C+1` step: with `C=2`, three opens leave size 3 until `evict()` is called (`TestMobFileCache.java:62,184-193`). After `n` misses on distinct files:
   - `size(n) = n` for `n ≤ C+1`;
   - otherwise `size(n) = K0+1 + ((n − C − 2) mod (C + 1 − K0))`.
6. Overshoots and bypasses:
   - (a) **Concurrency.** The per-file `IdLock` serializes only opens of the same file. Several threads that miss on different files can all pass line 219. All but one get `tryLock` false in `evict()` and still insert, so `map.size()` can go about `T` (the number of concurrent openers, at most the RPC handler count) above `C+1`.
   - (b) **Evicted readers in use.** An evicted reader that a read still holds (reference count > 1) stays open outside the map until that read's `closeFile`. These readers are not counted in `map.size()`.
   - (c) **Lazy check.** With no further misses and the background period at 3600 s, a cache at `C+1` stays there. The check only runs on a miss.
   - (d) **Not via the cache.** Readers opened outside the cache are not counted: the disabled path, `HMobStore.validateMobFile` (`HMobStore.java:283-288`), and the regular (reference) store-file readers.
   - (e) **Race, not a memory issue.** `openFile` reads `cached` from `map` before taking the lock (line 213). If `evict()` removes and fully closes that entry in between, `cached.open()` at line 228 runs on a `MobFile` whose `sf` is null.

**A4. Other consumers.** Other RegionServer users of heap or file handles that this key does not control:
- the readers of the regular store files (reference HFiles) of the MOB family, and of all other families: one per store file;
- the block cache: MOB data blocks are cached only if the scan attribute `hbase.mob.cache.blocks` is true (`MobUtils.java:242-249`), but reference-file blocks are cached by default;
- memstores;
- readers opened per read when the cache is disabled;
- MOB compaction's writers;
- the separate cache in `ClientSideRegionScanner` in client JVMs;
- the cache's own `ConcurrentHashMap` table, sized from the key (A1).

**A5. Evidence beyond the source.**
- `hbase-default.xml:1856-1884`: the descriptions of the three keys. They describe the cache in terms of "opened file handlers" and say that eviction triggers "when the number of cached mob files exceeds hbase.mob.file.cache.size".
- The existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCache.java`: the size reaches C+1 = 3 with C = 2, and `evict()` brings it to 1.
- `MobFileCache.java:334-338` cites HBASE-28047 (https://issues.apache.org/jira/browse/HBASE-28047), a deadlock from hash collisions of the striped lock. I did not open it.
- The reference guide MOB chapter (https://hbase.apache.org/book.html#hbase_mob) was fetched, but the fetched part was truncated before the MOB chapter, so nothing in this file relies on it.

## B. Verification solution

**B1. Claim under test.** With `hbase.mob.file.cache.size = C > 0` and a single-threaded read workload that touches F > C distinct MOB files, the number of MOB file readers the RegionServer keeps open never exceeds C+1. The retained heap and open file handles due to those readers stay at about (count) × (per-reader footprint), and do not grow with F. With C ≥ F, all F readers stay open, and heap and handles grow linearly with F. The claim is false if the open-reader count, the file-handle delta or the retained-heap delta keeps growing with F beyond C+1 readers, or does not change with C.

### B2. Unit tier

**B2a. Environment and build.**
- Use Linux, JDK 8 and Maven 3.5+.
- Copy the source to local disk: `rsync -a ~/hbase-2.6.7/ /mydata/mobcache-u/hbase-src/`. Use a local disk with ≥ 5 GB free. Never build in the shared tree.
- Build: `cd /mydata/mobcache-u/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Add the new test file `hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCacheCap.java` to that copy only. It uses JUnit 5 `@Tag(MediumTests.TAG)`, like `TestMobFileCache`.
- The surefire fork's default heap is `-Xmx2200m` (`pom.xml:728,739`), which is enough. The test writes under `hbase-server/target/test-data/` in the copy.

**B2b. Knobs.**
- `hbase.mob.file.cache.size` C ∈ {0, 20, 50, 1000}. Set it with `conf.setInt(MobConstants.MOB_FILE_CACHE_SIZE_KEY, C)` before `new MobFileCache(conf)`. Use one test method per value, each calling a helper `runCap(C)` with its own region and data dir.
  - 0: cache disabled, the floor.
  - 20 and 50: binding values well below F.
  - 1000 (default): non-binding, since 1000 ≥ F. This is the positive control showing that the workload does hold F readers when nothing caps them.
- Fixed settings:
  - `hbase.mob.cache.evict.remain.ratio = 0.5` (default);
  - `hbase.mob.cache.evict.period = 3600` (default; no background eviction during the test);
  - `hfile.index.block.max.size = 1048576`, so that each MOB file's whole data index is a single root level that is loaded on open.

**B2c. Workload.**
1. Set up the conf with `HBaseTestingUtility UTIL = new HBaseTestingUtility()` and `conf = UTIL.getConfiguration()`.
2. Create a table `capt` with one family `f`: `ColumnFamilyDescriptorBuilder.newBuilder("f").setMobEnabled(true).setMobThreshold(0).setBlocksize(256)`. Each 512-byte value then fills its own 256-byte data block, so a MOB file has one index entry per cell.
3. Create the region with `HBaseTestingUtility.createRegionAndWAL(regionInfo, UTIL.getDataTestDir("cap"+C), conf, htd, cache)` (`HBaseTestingUtility.java:2678-2685`). No RegionServer runs, so nothing compacts or splits.
4. Load: for b in 0..F−1 with F = 200, put K = 2000 rows `String.format("b%04d-r%05d", b, r)`, each with qualifier `q` and a 512-byte random value. Then call `region.flush(true)`. Each flush writes one MOB file, giving 200 MOB files of about 2000 × ~0.6 KB ≈ 1.2 MB each (≈ 240 MB on disk per method).
5. Reads:
   - Pass 1 (end-to-end): for b in 0..F−1, `region.get(new Get(Bytes.toBytes(String.format("b%04d-r00000", b))).setCacheBlocks(false))`. Assert that the value length is 512, which proves the MOB cell was resolved and not the reference returned. Each get goes through `HMobStore.readCell` → `openFile` → the line-219 check.
   - Pass 2 (direct): during the load, record the MOB file each flush creates. List `fs.listFiles(((HMobStore) region.getStore(f)).getPath(), true)` before and after each `region.flush`; the new file is file b, giving `List<Path> mobFiles` in b order. Then, for each file **in b order** (not sorted by name: MOB file names contain a UUID, and another order would turn some accesses into hits and change the predicted numbers), call `MobFile m = cache.openFile(fs, path, store.getCacheConfig(), store.getStoreContext()); cache.closeFile(m);`. This is exactly the open/close pair of `HMobStore.readCell`.
6. The arithmetic, with F = 200 distinct files per pass and an LRU cache of at most C+1 entries under a sequential sweep: when C+1 < F, every access in both passes misses. So n = 200 misses after pass 1 and n = 400 after pass 2. The check at line 219 is reached F−(C+1) times per pass with the condition true.
7. Optional concurrency sub-run (C = 50): pass 3 with T = 16 threads, each opening and closing a disjoint 1/16 of the files concurrently. Record the maximum `cache.getCacheSize()` that any thread sees right after its `openFile` returns.

**B2d. Observables and instruments.** Sample each of these before pass 1, after pass 1 and after pass 2:
- `cache.getCacheSize()` (the operand, `map.size()`), `getMissCount()`, `getAccessCount()`, `getEvictedFileCount()`. During each pass, also record the maximum `getCacheSize()` seen after each open.
- **Open MOB readers.** Read `/proc/self/fd` with `Files.list(Paths.get("/proc/self/fd")).count()`. Also count the entries resolving into the MOB dir: `Files.readSymbolicLink(fd)` path contains `/mobdir/`. This also counts evicted-but-still-open readers, which `map.size()` misses.
- **Index heap of cached readers.** Use reflection on the private field `MobFile.sf` (`MobFile.java:41`) of each value in the private `MobFileCache.map`. Sum `((HStoreFile) sf).getReader().indexSize()` and divide by the count to get `r_idx`, the mean per-reader index heap.
- **Retained heap.** Call `System.gc()` twice, then read `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`.
- Print all values with `LOG.info` in one line per sample: `CAP=<C> PHASE=<p> size=.. miss=.. evicted=.. mobFds=.. idxBytes=.. heapUsed=..`.
- Not directly observable: how much of the heap per reader lies outside `indexSize()` (trailer, file info, stream objects). It is inferred from the heap delta divided by the count.

**B2e. Procedure.**
1. Write `TestMobFileCacheCap` as described in B2c and B2d. Use `@AfterEach` to close the region (`HBaseTestingUtility.closeRegionAndWAL(region)`), call `cache.shutdown()` and delete `UTIL.getDataTestDir()`.
2. Run `cd /mydata/mobcache-u/hbase-src && mvn -pl hbase-server test -Dtest=TestMobFileCacheCap -Dhadoop.profile=3.0`.
3. Collect the lines from `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.mob.TestMobFileCacheCap-output.txt`: `grep 'CAP=' …`.
4. Run each method once more (`-Dtest=TestMobFileCacheCap#cap50`, and so on) to check that the heap readings repeat within ±20%.

**B2f. Predictions.** These are stated before any run, from the formula in A3 step 5 with K0 = (int)(C/2). The heap delta is relative to the "before pass 1" sample; `r` is the measured per-reader footprint (`r_idx` + fixed overhead).

| C | max size seen | size after pass 1 (n=200) | size after pass 2 (n=400) | misses / evicted after pass 2 | MOB fds after pass 2 | heap delta |
|---|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 / 0 (the disabled path counts nothing) | ≈ 0 | ≈ 0 (within GC noise, a few MB) |
| 20 | 21 | 13 | 15 | 400 / 385 | ≈ 15 | ≈ 15 × r |
| 50 | 51 | 44 | 36 | 400 / 364 | ≈ 36 | ≈ 36 × r |
| 1000 | 200 | 200 | 200 | 200 / 0 (pass 2 all hits) | ≈ 200 | ≈ 200 × r |

- `r_idx` is expected at about 2000 entries × ~60–120 B ≈ 120–250 KB, so C=1000 should retain about 25–50 MB more than C=0.
- Concurrency sub-run (C=50, T=16): the maximum size is ≤ C+1+T = 67. Values between 52 and 67 are expected and are within the traced overshoot.
- Wrong if:
  - any single-threaded maximum size > C+1;
  - MOB fds after pass 2 exceed `size + 2` for C ∈ {20, 50}, which would be a reader leak past eviction;
  - the heap delta for C=20/50 is close to the C=1000 delta;
  - the C=1000 run does not show about 200 open readers.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Size, fds and heap delta match the table: C=20/50 stay ≤ C+1, C=1000 holds 200 | Claim confirmed at unit level: the line-219 check plus `evict()` caps open MOB readers and their heap. |
| Single-threaded max size > C+1 for C=20/50 | Claim wrong: the check does not bound the map as traced. |
| `size` ≤ C+1 but MOB fds or heap delta grow with F (≈ 200 × r for C=20/50) | Claim wrong for the resource: entries are removed from the map but the readers are not closed (reference-count leak). The operand is capped and the usage is not. |
| C=1000 shows far fewer than 200 open readers or a small heap delta | Positive control failed: the workload does not hold readers, so the caps are untested. Check that pass 1 values are 512 B (MOB resolved) and that 200 MOB files exist. |
| Heap delta per reader much smaller than `r_idx` | The heap measurement is too noisy. Rely on `idxBytes` and fds, or raise K. |
| Concurrent max size > C+1+T | The overshoot is larger than traced. Report it as a weaker cap. |

**B2h. Controls.**
- C=0 sets the floor, and C=1000 shows usage that follows F when nothing binds.
- The same data shape and access order are used for every C.
- `getMissCount()==0` and `getCacheSize()==0` before pass 1 rule out opens during flush.
- The value-length assertion proves the MOB path was taken.
- `setCacheBlocks(false)`, and MOB block caching off by default, keep data blocks out of the block cache.
- The fd count separates open readers from garbage objects.
- The repeat run checks heap noise.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB RAM and a local disk with ≥ 15 GB free, mounted at `/mydata`. Use `RUN=/mydata/mobcache-c`.
- Build:
  1. `rsync -a ~/hbase-2.6.7/ $RUN/hbase-src/`
  2. `cd $RUN/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  3. `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`
  4. `HB=$RUN/hbase-2.6.7`
- Run pseudo-distributed on the local filesystem: an HMaster, one HRegionServer and an HBase-managed ZooKeeper, each in its own JVM, so the RegionServer heap is measured alone.
- `$HB/conf/hbase-env.sh`:
  - `export JAVA_HOME=<jdk8>`
  - `export HBASE_HEAPSIZE=2g`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
- `$HB/conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hfile.index.block.max.size=1048576`
  - `hbase.hstore.blockingStoreFiles=1000`
  - `hbase.mob.cache.evict.period=3600`
  - `hbase.master.mob.cleaner.period=604800`
  - `hbase.regionserver.metrics.period=5000`
  - `hbase.mob.file.cache.size=<C>`
- Default ports: 16000/16010 master, 16020/16030 RegionServer, 2181 ZooKeeper. Check before starting that they are free: `ss -ltn | grep -E ':(16000|16010|16020|16030|2181) '`.
- Client program `MobCapLoad.java` in `$RUN/client/` (outside the distribution). Compile and run:
  - `javac -cp "$($HB/bin/hbase classpath)" MobCapLoad.java`
  - `java -cp "$($HB/bin/hbase classpath):$RUN/client" MobCapLoad <cmd>`
- What `MobCapLoad` does:
  - `create`: creates the table `mobcap` with `TableDescriptorBuilder.setCompactionEnabled(false).setRegionSplitPolicyClassName("org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy")`. The family `f` is built with `.setMobEnabled(true).setMobThreshold(100).setBlocksize(256).setBloomFilterType(BloomType.ROW)`.
  - `load F K`: for b in 0..F−1, writes K puts of 512-byte random values to rows `b%04d-r%05d` through a `BufferedMutator`, flushes it, then calls `admin.flush(TableName.valueOf("mobcap"))`. That is one MOB file per batch.
  - `read F P`: for P passes and b in 0..F−1, runs `table.get(new Get(row "b%04d-r00000").setCacheBlocks(false))` and checks `value.length == 512`. It prints the elapsed time.

**B3b. Knobs.**
- `hbase.mob.file.cache.size` C ∈ {0, 50, 200, 1000}, set in `hbase-site.xml`. Each change needs a full restart (`stop-hbase.sh`, edit, `start-hbase.sh`), since the key is read once in the RegionServer constructor.
  - 0: floor.
  - 50 and 200: binding, below F = 400.
  - 1000: default and non-binding; this is the positive control.
- The data is loaded once and kept across restarts, so all runs read the same 400 MOB files.

**B3c. Workload.**
- `create`, then `load 400 4000`:
  - 400 MOB files of 4000 cells × ~0.56 KB ≈ 2.3 MB each, about 0.9 GB of MOB data;
  - about 0.2 GB of reference HFiles;
  - about 1 GB of WAL, archived and later cleaned.
- Each batch is about 2.2 MB, well under the 128 MB flush size, so only the explicit flushes create files. Compaction is off, so the 400 files remain.
- After each restart: `read 400 2` is 800 single-threaded gets, each resolving one MOB cell from a distinct file per pass. With C < 400, every access misses (LRU sweep larger than the cache), so line 219 is crossed with `true` 400−(C+1) times in pass 1.
- Per-reader index: 4000 entries, one 256-byte block per 512-byte cell, ≈ 4000 × ~60–120 B ≈ 0.25–0.5 MB. With a 1 MB root chunk the index stays single-level, so 400 readers hold about 100–200 MB of heap.
- Duration: about 10 minutes to load, under a minute per read run.

**B3d. Observables and instruments.** Sample the RegionServer (pid `RS=$(jps | awk '/HRegionServer/{print $1}')`) at three points: after restart and region open (baseline, before reads), after pass 1, and after pass 2. Wait 10 s after each pass for metrics to refresh.
- **Cache count (operand):** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -E '"mobFileCache(Count|MissCount|AccessCount|EvictedCount)"'`. The metric names are in `MetricsRegionServerSource.java:516-525` and are refreshed every 5 s (`MetricsRegionServerWrapperImpl.java:1053-1060`).
- **Live reader objects:** `jcmd $RS GC.class_histogram | grep -E 'org.apache.hadoop.hbase.mob.CachedMobFile$|org.apache.hadoop.hbase.io.hfile.HFilePreadReader$|org.apache.hadoop.hbase.regionserver.HStoreFile$'`. This forces a full GC. Compare instance counts with the C=0 baseline.
- **Retained heap:** `jcmd $RS GC.run; sleep 2; jcmd $RS GC.heap_info` gives the used heap after a full GC. `jstat -gc $RS` serves as a cross-check: OU + EU + S0U + S1U.
- **Open MOB file handles:** `ls -l /proc/$RS/fd | grep -c '/mobdir/'`.
- **Disk, as context only:** `du -sb $RUN/root/mobdir`. It is not capped by this key.
- Not directly observable: how the per-reader heap splits between index and other objects. This is taken from the unit tier's `r_idx`, or from (heap at C=1000 − heap at C=0) / 400.

**B3e. Procedure.**
1. Build and configure (B3a). Start: `$HB/bin/start-hbase.sh`, then check `jps` shows HMaster, HRegionServer and HQuorumPeer.
2. Run `MobCapLoad create` and `MobCapLoad load 400 4000`. Check:
   - `ls $RUN/root/mobdir/data/default/mobcap/*/f | wc -l` is 400;
   - `echo "list_regions 'mobcap'" | $HB/bin/hbase shell -n` shows one region.
3. For each C in 0, 1000, 50, 200 (in that order):
   1. `stop-hbase.sh`.
   2. Set `hbase.mob.file.cache.size` to C.
   3. `start-hbase.sh`.
   4. Wait until the region is online (`echo "status 'simple'" | hbase shell -n`).
   5. Take the baseline sample.
   6. `MobCapLoad read 400 1`, then sample.
   7. `MobCapLoad read 400 1`, then sample.
   8. Record everything as `C, phase, mobFileCacheCount, miss, evicted, CachedMobFile#, HFilePreadReader#, mobFds, heapUsed`.
4. Repeat C=50 and C=1000 once to check that the readings repeat.
5. Cleanup (B4).

**B3f. Predictions.** These are stated before any run, with K0 = (int)(C/2), using the A3 step 5 formula. Δ is relative to the same run's baseline sample; r ≈ 0.25–0.5 MB per reader, or `r_idx`(K=4000) from the unit tier scaled from K=2000.

| C | mobFileCacheCount after pass 1 / pass 2 | misses / evicted after pass 2 | CachedMobFile instances after pass 2 | Δ HFilePreadReader | MOB fds after pass 2 | Δ heap after pass 2 |
|---|---|---|---|---|---|---|
| 0 | 0 / 0 | 0 / 0 | 0 | ≈ 0 | ≈ 0 | ≈ 0 (± GC noise, under 20 MB) |
| 50 | 36 / 46 | 800 / 754 | 46 | ≈ +46 | ≈ 46 | ≈ 46 × r ≈ 12–23 MB |
| 200 | 198 / 194 | 800 / 606 | 194 | ≈ +194 | ≈ 194 | ≈ 194 × r ≈ 50–100 MB |
| 1000 | 400 / 400 | 400 / 0 | 400 | ≈ +400 | ≈ 400 | ≈ 400 × r ≈ 100–200 MB |

- Relation to test: heap Δ and fds are ordered C=0 < 50 < 200 < 1000, and roughly proportional to the count, with the same r within ±30% across C.
- At no sample does `mobFileCacheCount` exceed C+1 (51, 201) for this single-threaded client.
- Wrong if:
  - for C=50 or C=200 the MOB fds or Δ heap reach the C=1000 level (about 400 readers);
  - `mobFileCacheCount` exceeds C+1;
  - the readings do not change with C.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Count, fds, live `CachedMobFile` and Δ heap follow the table, with C=1000 holding about 400 readers | Claim confirmed: the key caps the open MOB readers and the heap they retain in a real RegionServer. |
| `mobFileCacheCount` > C+1 at any sample (C=50/200) | Claim wrong: the cap does not hold as traced. |
| Count ≤ C+1 but MOB fds or Δ heap for C=50/200 ≈ the C=1000 values | Claim wrong for the resource: evicted readers stay open (leak), so usage does not follow the key. |
| C=1000 Δ heap and fds about equal to C=0 | Positive control failed: reads are not opening MOB files (check the 512-byte assertion, the MOB file count and that compaction did not merge files). Not confirmed. |
| Δ heap noise larger than the C=1000 − C=0 difference | Heap is not resolvable at this size. Rely on fds and instance counts, or raise K to 8000. |
| Reads fail with an NPE in `MobFile.readCell`/`open` under the C=50 run | The A3 step 6(e) race. Single-threaded reads should not hit it. Report it as a defect, not a cap failure. |

**B3h. Controls.**
- The same data and access order are used for every C, and each C starts from a fresh RegionServer, so the cache starts empty.
- C=0 is the floor and C=1000 the uncapped positive control.
- `setCacheBlocks(false)`, and MOB block caching off by default, keep MOB data blocks out of the block cache.
- The reference store-file readers are constant across C. They are present at the baseline and cancel in Δ.
- Compaction is disabled, so the file count is fixed at 400. The memstore is empty after load, since reads do not write.
- The MOB fd count uses the path filter `/mobdir/` to isolate MOB readers from reference HFiles, which live under `$RUN/root/data/`.
- The class histogram counts live `CachedMobFile` after a full GC, so evicted entries that are already garbage are not counted.

**B4. Risks and cleanup.**
- **Disk:** the unit tier uses about 0.3 GB per method under the copy's `hbase-server/target/test-data` and is deleted in `@AfterEach`. The cluster tier uses about 4 GB under `$RUN` (root, WAL, oldWALs, logs, tmp, zk). Keep everything on `/mydata` local disk, never on shared NFS, and check `df -h /mydata` before loading.
- **Memory:** the RegionServer uses 2 GB, the master about 1 GB (default) and ZooKeeper a little; the surefire fork uses 2.2 GB.
- **Ports:** 16000, 16010, 16020, 16030 and 2181. Do not run while another HBase or ZooKeeper uses them.
- **Cleanup:**
  - `$HB/bin/stop-hbase.sh`, and `$HB/bin/hbase-daemon.sh stop zookeeper` if `HQuorumPeer` is still listed.
  - Run `jps` and confirm that no HMaster, HRegionServer, HQuorumPeer or surefire `ForkedBooter` is left. Kill any leftover pid only if it was started by this run.
  - `rm -rf $RUN/root $RUN/wal $RUN/tmp $RUN/zk $RUN/logs $RUN/pids`, and remove `/mydata/mobcache-u` after the unit tier.
- Never run with a negative cache size: RegionServer start-up fails (A1).

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/mob/CachedMobFile.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFile.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobConstants.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobUtils.java (isCacheMobBlocks, createWriter block size, mob paths)
- hbase-server/src/main/java/org/apache/hadoop/hbase/mob/DefaultMobStoreCompactor.java (line 195)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HMobStore.java (resolve, readCell, validateMobFile)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStoreFile.java (open, initReader, closeStoreFile)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (cache creation)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (get/setMobFileCache)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreFileReader.java (indexSize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MobStoreScanner.java, ReversedMobStoreScanner.java (resolve call sites, via grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/client/ClientSideRegionScanner.java (via grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileInfo.java (initMetaAndIndex)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java (indexSize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlockIndex.java (hfile.index.block.max.size)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/FSDataInputStreamWrapper.java (stream opening)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java, MetricsRegionServerWrapper.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ColumnFamilyDescriptorBuilder.java (MOB_THRESHOLD)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (metrics period)
- hbase-common/src/main/resources/hbase-default.xml (MOB keys)
- hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (createRegionAndWAL, createLocalHTU)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/util/LoadTestTool.java (MOB option, via grep)
- pom.xml (surefire heap), conf/hbase-env.sh
- https://hbase.apache.org/book.html (fetched; the MOB chapter was beyond the part read, not relied on)

## D. Stage-4 feedback

none yet
