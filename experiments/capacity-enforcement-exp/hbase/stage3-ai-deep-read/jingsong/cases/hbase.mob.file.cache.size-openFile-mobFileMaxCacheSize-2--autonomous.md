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

> **A1 (stage-4 audit, 2026-12-08, before any reading) — B2a/B2e runbook.** `mvn install` from a case copy is not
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
> `-output.txt` (copied per arm before the next fork overwrites it).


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

> **A2 (2026-12-08, pre-freeze) — B2c workload made exact.** (a) Each method uses its own table `capt<C>` (the MOB
> directory is per table under one test root dir, so a shared name would mix arms). (b) Puts carry
> `Durability.SKIP_WAL` and go in `region.batchMutate` batches of 500 (no WAL sync per put; the MOB flush path is
> unchanged). (c) The test aborts unless each flush adds exactly one MOB file. (d) A discarded warm-up arm runs before
> the baseline: table `warm<C>` with its own `MobFileCache` of the same C, 3 files × 50 rows, pass 1 and pass 2, then
> `evictFile` for its 3 files (`shutdown()` alone leaves cached readers open), region closed. (e) Samples are taken at
> `before` (after the load and the warm-up), `p1` and `p2`. (f) The concurrency sub-run (B2c.7, C=50) is **recorded
> only**; B2f's concurrency line is not a band. The value-length check of pass 1 is counted (`badValues`) and printed
> before any assertion.


**B2d. Observables and instruments.** Sample each of these before pass 1, after pass 1 and after pass 2:
- `cache.getCacheSize()` (the operand, `map.size()`), `getMissCount()`, `getAccessCount()`, `getEvictedFileCount()`. During each pass, also record the maximum `getCacheSize()` seen after each open.
- **Open MOB readers.** Read `/proc/self/fd` with `Files.list(Paths.get("/proc/self/fd")).count()`. Also count the entries resolving into the MOB dir: `Files.readSymbolicLink(fd)` path contains `/mobdir/`. This also counts evicted-but-still-open readers, which `map.size()` misses.
- **Index heap of cached readers.** Use reflection on the private field `MobFile.sf` (`MobFile.java:41`) of each value in the private `MobFileCache.map`. Sum `((HStoreFile) sf).getReader().indexSize()` and divide by the count to get `r_idx`, the mean per-reader index heap.
- **Retained heap.** Call `System.gc()` twice, then read `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`.
- Print all values with `LOG.info` in one line per sample: `CAP=<C> PHASE=<p> size=.. miss=.. evicted=.. mobFds=.. idxBytes=.. heapUsed=..`.
- Not directly observable: how much of the heap per reader lies outside `indexSize()` (trailer, file info, stream objects). It is inferred from the heap delta divided by the count.

> **A3 (2026-12-08, pre-freeze) — B2d instruments and the retained-copy trace; B2f bands.**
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
> C = 0: [−4, 4] MiB. The filed "≈ 15 MOB fds" etc. read as 2 per reader (A3 (4)).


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

> **A4 (2026-12-08, pre-freeze) — B2g completed.** The table is applied by the frozen `harness/analyze_unit.py` in
> this order: a missing or malformed reading → **Not confirmed**; `badValues` > 0 → **Not confirmed** (MOB path not
> taken); row 2 (single-threaded max size > C+1 at C = 20/50) → **Refuted**; row 4 (C = 1000 size after pass 2 < 150 or
> Δ heap < 0.5·F·K·88 B) → **Not confirmed**; row 3 (C = 20/50 MOB fds, Δ `HFilePreadReader` or Δ heap ≥ half the
> C = 1000 value) → **Refuted** (operand capped, usage not); all bands U1-U5, V1-V2 met → row 1 **Confirmed — caps**;
> otherwise **Partial** (a band missed, no refuting or control row applies). The filed row "Heap delta per reader much
> smaller than r_idx" is replaced by U5's lower bound (a miss makes the tier Partial). "Concurrent max size > C+1+T"
> is recorded only (A2 f).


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

> **A5 (2026-12-08, pre-freeze) — B3a/B3e runbook on these nodes.** (a) No source build: the node's built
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
> 5 s + 10 s JMX cache), then the sample (`p1`, `p2`). All steps are in `harness/cluster-run.sh` and `harness/run1.sh`.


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

> **A6 (2026-12-08, pre-freeze) — B3d instruments.** Per sample: live heap and live instance counts by measure-lib
> `live-heap` on the RegionServer (histogram Total after GC + finalization; `CachedMobFile`, `HFilePreadReader`,
> `StoreFileReader`, `HStoreFile`, `KeyOnlyKeyValue`); `mobFileCacheCount/MissCount/EvictedCount/AccessCount` by
> measure-lib `jmx` (attach; the same metrics2 values as `/jmx`); MOB fds = `ls -l /proc/<RS>/fd | grep -c /mobdir/`
> (full listing kept). **Recorded only:** `ByteBuffAllocatorUsedBufferCount/TotalBufferCount/PoolAllocationBytes/
> HeapAllocationBytes` (they would show a retained copy landing in pooled direct buffers; none is expected, since the
> load-on-open blocks are read into heap, A3 (2)), `allFds`, `KeyOnlyKeyValue`, `jstat`/
> `GC.heap_info` (dropped: the histogram Total is the heap reading), `du` of the MOB dir (logged at load).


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

> **A7 (2026-12-08, pre-freeze) — B3f bands (frozen; applied by `harness/analyze_cluster.py`; F = 400, K = 4000).**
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
> the same order as 30% of the signal). The B3f "Δ HFilePreadReader ≈ +46" etc. are C3.


**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Count, fds, live `CachedMobFile` and Δ heap follow the table, with C=1000 holding about 400 readers | Claim confirmed: the key caps the open MOB readers and the heap they retain in a real RegionServer. |
| `mobFileCacheCount` > C+1 at any sample (C=50/200) | Claim wrong: the cap does not hold as traced. |
| Count ≤ C+1 but MOB fds or Δ heap for C=50/200 ≈ the C=1000 values | Claim wrong for the resource: evicted readers stay open (leak), so usage does not follow the key. |
| C=1000 Δ heap and fds about equal to C=0 | Positive control failed: reads are not opening MOB files (check the 512-byte assertion, the MOB file count and that compaction did not merge files). Not confirmed. |
| Δ heap noise larger than the C=1000 − C=0 difference | Heap is not resolvable at this size. Rely on fds and instance counts, or raise K to 8000. |
| Reads fail with an NPE in `MobFile.readCell`/`open` under the C=50 run | The A3 step 6(e) race. Single-threaded reads should not hit it. Report it as a defect, not a cap failure. |

> **A8 (2026-12-08, pre-freeze) — B3g completed; analysis freeze.** `harness/analyze_cluster.py` applies B3g in this
> order: missing or NA reading → **Not confirmed**; failed reads or wrong value length (incl. the row-6 NPE) →
> **Not confirmed**; row 2 (live or JMX count > C+1 at C = 50/200, any arm) → **Refuted**; row 4 (a C = 1000 arm with
> MOB fds < 200 or Δ heap < 0.5·F·K·88 B) → **Not confirmed**; row 3 (C = 50/200 MOB fds, Δ `HFilePreadReader` or
> Δ heap ≥ half a C = 1000 arm's value) → **Refuted**; all bands C1-C5, V1-V2 met in all six arms → row 1
> **Confirmed — caps**; otherwise **Partial**. "Δ heap noise larger than the C=1000 − C=0 difference" is covered by
> row 4 and C5. Both analysis scripts were tested before the freeze on synthetic known-answer inputs for every branch
> (`harness/known-answer/`, `harness/known_answer.py`) and end to end on the real pre-freeze instcheck
> (`harness/prefreeze.sh`: unit C = 5/0/1000, cluster C = 0/5/1000 at small F and K).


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

**2026-12-08, stage 4 (order 59, node `pc89`).** Results: [`results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous.md).
Audit amendments A1–A8 (above, dated 2026-12-08, all before any reading); frozen sha256
`d06748be658f9e35be73a826cd08bc1ab3781f976f72c752894b2b0b724c0ac3` (this file without this section D).
- **Unit (B2): Confirmed — caps** (B2g row 1). Max size was 0 / 21 / 51 / 200 at C = 0 / 20 / 50 / 1000; sizes,
  misses and evictions exactly as A3 step 5 predicts; MOB fds 2 × size; Δ live heap 0.08 / 4.26 / 10.16 / 56.38 MiB
  (≈ 296 KB per cached reader at K = 2000).
- **Cluster (B3): Confirmed — caps** (B3g row 1). Live `CachedMobFile` = JMX count 0 / 400 / 46 / 194 (and the
  repeats 46, 400) after pass 2; misses / evicted 800 / 754 and 800 / 606 exact; MOB fds = count; Δ live heap 3.8 /
  213.8 / 28.2 / 105.4 MiB (≈ 0.55 MiB per reader at K = 4000).
- **Effect:** caps. **Outcome class: true positive** (estimate `positive`).
- **Correction to A2 (source fact, not applied to the estimate):** each cached reader also keeps a serialized copy of
  its load-on-open blocks (root index, meta index, file info) through `HFileInfo.blockIter` until it closes, about
  37 B per data block next to the parsed index. The cap is on readers. The bytes per reader follow the MOB file's block count.
