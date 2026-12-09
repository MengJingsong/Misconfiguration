# hbase.mob.file.cache.size — verification solution  <!-- file: cases/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MobFileCache.java:104`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java#L104) (the constructor `MobFileCache(Configuration)`, where the limit is read into `mobFileMaxCacheSize`; line 104 is the assignment, not an if). The main enforcement point, used for the name, is the if in `openFile`: [`MobFileCache.java:219`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java#L219) `if (map.size() > mobFileMaxCacheSize)`, with the eviction check in `evict()` at [`MobFileCache.java:145`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java#L145) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The key caps the number of MOB-file readers the RegionServer keeps open in its MOB file cache (each holds an open input stream / file descriptor and the HFile load-on-open data — trailer, file info, root data index — on the heap); a miss on a full cache evicts down to `size × remain.ratio` and closes the evicted readers, so serial use peaks at `size + 1` readers. It is a count cap, not a byte cap: heap follows it only as count × per-reader footprint, and concurrent misses can overshoot by up to the number of concurrent readers. |
| Ground | — |

> Naming: `[constraint]` = `hbase.mob.file.cache.size`; `[function]` = `openFile` (the main
> enforcement point; the given line 104 sits in the constructor, which has only the
> `isCacheEnabled` if at line 106); `[operand]` = `mobFileMaxCacheSize`.

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.mob.file.cache.size` (exact key). Kind: configuration key.
- Declared: [`MobConstants.java:37`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobConstants.java#L37) `MOB_FILE_CACHE_SIZE_KEY = "hbase.mob.file.cache.size"`; Java default `DEFAULT_MOB_FILE_CACHE_SIZE = 1000` at `MobConstants.java:38`.
- `hbase-default.xml` entry: `hbase-common/src/main/resources/hbase-default.xml:1857-1867`, value `1000`, described as "Number of opened file handlers to cache ... if this is set too high, this could lead to a 'too many opened file handlers'". Java default and XML agree (1000); the XML value wins at runtime whenever `hbase-default.xml` is on the classpath (it is loaded by `HBaseConfiguration.create()`), so `conf.getInt(...)` never falls back to the constant in a normal daemon.
- Unit: number of cached MOB files (open `CachedMobFile` readers), an `int`.
- Read once, in the constructor: `MobFileCache.java:104-105`. `<= 0` disables the cache (`isCacheEnabled = (mobFileMaxCacheSize > 0)`, `MobFileCache.java:106`); then every read opens and closes the MOB file (`MobFileCache.java:207-210`, `241-245`).
- Companion keys (same constructor, also not online-reloadable): `hbase.mob.cache.evict.period` (seconds, default 3600, `MobConstants.java:45`, `54`; `hbase-default.xml:1869-1875`) — period of the background eviction; `hbase.mob.cache.evict.remain.ratio` (default 0.5, clamped to [0,1], `MobConstants.java:46`, `53`; `MobFileCache.java:111-119`) — fraction of `size` that survives an eviction.
- Set in: `hbase-site.xml` of the RegionServer. Read process: each RegionServer (and an HMaster that carries tables) constructs one `MobFileCache` at startup (`HRegionServer.java:694-700`); `ClientSideRegionScanner.java:82` also builds one per client-side snapshot/region scanner, from the client job's configuration.
- Change needs a RegionServer restart: the value is a `final int` read only in the constructor (`MobFileCache.java:98`, `104`); nothing in `MobFileCache` implements configuration reload, so `update_config` has no effect.

**A2. What it caps.**
The number of entries in the RegionServer's `MobFileCache.map` (`MobFileCache.java:77`), each a `CachedMobFile` whose underlying `HStoreFile` has an initialized pread reader (`CachedMobFile.create` → `new HStoreFile(...)`, `CachedMobFile.java:44-50`; `MobFile.open()` → `sf.initReader()`, `MobFile.java:114-116`). An open reader holds:
- one open `FSDataInputStream` (`FSDataInputStreamWrapper.java:122`, or the no-checksum stream at `:158`), i.e. a file descriptor on the local filesystem (on HDFS, a `DFSInputStream` object with block locations, not a persistent fd);
- on the heap, the HFile load-on-open section: trailer, file info, the root data-block index (`HFileInfo.initMetaAndIndex`, `HFileInfo.java:366-398`; `CellBasedKeyBlockIndexReader.blockKeys` / `blockOffsets`, `HFileBlockIndex.java:223-225`), meta index, and the stream's buffers. The root index grows with the number of data blocks in the MOB file up to about `hfile.index.block.max.size` (128 KB serialized, `HFileBlockIndex.java:67`, `73`) before a multi-level index is used.

The quantity compared against the limit is `map.size()` (`MobFileCache.java:145`, `219`). So the resource capped is "RegionServer heap and file descriptors held by cached MOB readers", in units of readers, not bytes.

**A3. Mechanism.**
1. Startup: `HRegionServer.java:700` `mobFileCache = new MobFileCache(conf)`; constructor reads the key (`MobFileCache.java:104-105`), schedules `EvictionThread` every `period` seconds starting after one period (`MobFileCache.java:120-121`).
2. Read path: a Get/Scan on a MOB column family returns reference cells; `HMobStore.resolve` → `readCell` (`HMobStore.java:334-343`, `403-414`) calls `mobFileCache.openFile(...)` for the MOB file, reads the cell, and in `finally` calls `mobFileCache.closeFile(file)` (`HMobStore.java:428-431`).
3. `openFile` (`MobFileCache.java:204-235`): on a miss, under a per-file `IdLock`, the check **[`MobFileCache.java:219`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java#L219) `if (map.size() > mobFileMaxCacheSize)`** calls `evict()`; then it creates and opens the new reader, puts it in the map (`:222-225`), opens it again for the caller (`:228`). Reference count: 1 held by the cache, 1 by the caller (`CachedMobFile.java:88-91`); `closeFile` decrements; the reader is really closed when it reaches 0 (`CachedMobFile.java:98-103` → `MobFile.close` → `HStoreFile.closeStoreFile`, `MobFile.java:122-127`, `HStoreFile.java:593-598`).
4. `evict()` (`MobFileCache.java:136-170`): `tryLock` (returns immediately if another eviction runs, `:139-141`); **[`MobFileCache.java:145`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java#L145) `if (map.size() <= mobFileMaxCacheSize) return;`**; otherwise sorts by last access (most recent first, `CachedMobFile.java:57-60`), keeps the first `start = (int)(mobFileMaxCacheSize * evictRemainRatio)` and removes the rest (`:148-159`), then closes each removed file, dropping the cache's reference (`:165-167`).
5. Outcomes. Under the limit: the new reader is added. At/over the limit on a miss: the cache is trimmed to `start`, then the new one is added. The check is `>` and happens before the put, so serial use peaks at `size + 1` entries and saw-tooths between `floor(size × ratio) + 1` and `size + 1`.
6. Overshoot/bypass paths:
   - Concurrency: the size check is not under a global lock (only the per-file `IdLock`), and a thread whose `evict()` loses `tryLock` adds its file anyway. With T concurrent misses on distinct files the map can reach about `size + T`.
   - An evicted reader still referenced by an in-flight read stays open until that read calls `closeFile` (refcount > 0).
   - `size <= 0`: no cache; each read opens and closes its own reader, so open MOB readers ≈ in-flight reads.
   - The periodic `EvictionThread` (default every 3600 s) only trims when `size()` exceeds the limit, which cannot persist past the next miss anyway; it mainly prints statistics.
   - `ClientSideRegionScanner` instances each have their own cache with the same limit (`ClientSideRegionScanner.java:78-83`), so a client process can hold `size + 1` per scanner.

**A4. Other consumers.**
- Readers of the regular store files (including the reference HFiles of the MOB family): one open reader per store file, not controlled by this key.
- Block cache: MOB data blocks are not cached unless the scan attribute `hbase.mob.cache.blocks` is true (`MobUtils.java:242-249`, `MobStoreScanner.java:50`); the block cache is capped by `hfile.block.cache.size`, not by this key.
- `MobCell` scanners held during an RPC (`MobFile.java:81-101`), RPC buffers, memstores.
- MOB compaction (`DefaultMobStoreCompactor`) reads MOB cells via `HMobStore.resolve`, i.e. through the same cache.
- `ClientSideRegionScanner` caches in client JVMs (A3).

**A5. Evidence beyond the source.**
- `hbase-default.xml:1857-1884` (descriptions of the three MOB cache keys, quoted in A1).
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCache.java`: with size 2, three opens give cache size 3 (= size + 1), then `evict()` leaves 1 (= `(int)(2 × 0.5)`), and reference counts 2 → 1 on eviction — consistent with A3.
- HBASE-28047 (https://issues.apache.org/jira/browse/HBASE-28047), cited in the code comment at `MobFileCache.java:334-338` (deadlock between open and evict on hash collisions); not fetched, relied on only for the lock structure.
- The HBase reference guide (https://hbase.apache.org/book.html, MOB chapter) was opened but its MOB cache section was not reached; nothing is relied on from it.

## B. Verification solution

**B1. Claim under test.**
With MOB reads touching F distinct MOB files one at a time, the number of MOB readers the RegionServer keeps open (cache entries, open file descriptors to MOB files, live `CachedMobFile` objects) never exceeds `hbase.mob.file.cache.size + 1`, and the heap retained by them is proportional to `min(F, size + 1)`; with T concurrent readers the count stays at or below `size + T`. The claim is wrong if, with serial reads, the count or heap grows with F beyond `size + 1` readers.

> **Amendment A1 (2026-12-08, stage-4 audit, before any reading of run 1).** The concurrent clause is corrected from source: the bound `size + T` holds for the *settled* size after all concurrent reads (every trim leaves at most `floor(size × ratio)` survivors plus the puts after its snapshot, ≤ T), but not for the transient size: a thread whose `evict()` loses `tryLock` (`MobFileCache.java:139-141`) returns and puts its file anyway, and up to T − 1 such puts can land before the winner's trim of a map that already holds up to `size + T` entries, so the transient count is ≤ `size + 2T − 1`. Claim as amended: serial use never exceeds `size + 1` open readers and the retained heap is proportional to the cached count, `min(F, …)` as modelled by `cachesim.py`; with T concurrent readers the settled count is ≤ `size + T`, the transient count ≤ `size + 2T − 1`, and every evicted reader is closed (live `CachedMobFile` = cache size, open MOB fds = cache size) once the reads end. In no case does the count grow with F.


### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven 3.5+. Copy the source tree to local disk first: `rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/` and work only there.
- Build: `cd /mydata/<run>/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCacheBound.java` (JUnit 5, same style and imports as `TestMobFileCache.java`, tag `MediumTests.TAG`).
- JVM options for the surefire fork: `-Dsurefire.firstPartForkCount=1 -DargLine="-Xms2g -Xmx2g -XX:+UseSerialGC"`; test data under `-Dtest.build.data.basedirectory=/mydata/<run>/testdata/` (HBaseTestingUtility uses it as the base of `getDataTestDir()`).

> **Amendment A2 (2026-12-08, stage-4 audit, before any reading of run 1).** Build and run (replaces the `install` build and the `-DargLine` options above). No `mvn install` from a case copy (the shared `~/.m2` already holds 2.6.7). Source copy: `copy-source.sh pc75:<RUN>/src`; the probe (`harness/TestMobFileCacheBound.java`) is copied to `hbase-server/src/test/java/org/apache/hadoop/hbase/mob/` by `harness/unit-run.sh`, which runs one surefire fork per arm: `mvn -B -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestMobFileCacheBound#<method> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` with env `MOBCACHE_SIZE=S` (the knob), `O58_F`, `O58_FW`, `O58_ROUNDS`, `O58_OUT`. No `-DargLine` (it would replace `${hbase-surefire.argLine}`, order 43): the fork runs with the pom's `-Xmx2200m`, Parallel GC (JDK 8 default); the probe prints both (`O58-CONF`). Test data stay in the copy's `target/` on `/mydata`. Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit code. `unit-run.sh` raises `ulimit -n` to 65536 (at F = 200 the fork holds ~800 file streams — MOB and reference files with their `.crc` streams — plus its jars; the node's soft limit is 1024). <RUN> = `/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-run1` on `pc75`.


**B2b. Knobs.**
`hbase.mob.file.cache.size` S ∈ {0, 10, 50, 1000}, passed as `-Dmobcache.size=S` and set by the test with `conf.setInt(MobConstants.MOB_FILE_CACHE_SIZE_KEY, S)` before `new MobFileCache(conf)`. Why: 0 = disabled path; 10 and 50 are well below F = 200 so the cap must bind repeatedly; 1000 (the default) is above F, so it is the uncapped positive control. Fixed: `hbase.mob.cache.evict.period=86400` (keeps the background thread out of the window), `hbase.mob.cache.evict.remain.ratio=0.5` (default). One test run per S (the cache is fixed at region construction, because `HMobStore` copies the reference at `HMobStore.java:109`).

**B2c. Workload.**
1. `UTIL = HBaseTestingUtility.createLocalHTU()`; table `mobbound` with one family `f`: `setMobEnabled(true)`, `setMobThreshold(1000)`, `setBlocksize(1024)`, `setBloomFilterType(BloomType.ROW)`; `mobFileCache = new MobFileCache(conf)`; `region = HBaseTestingUtility.createRegionAndWAL(regionInfo, UTIL.getDataTestDir(), conf, htd, mobFileCache)` (sets the cache before `initialize()`, `HBaseTestingUtility.java:2678-2684`). No RegionServer, so no compaction runs.
2. Load: for round r = 0..199: put K = 1000 rows `String.format("r%03d-k%04d", r, k)`, column `f:q`, value 1100 random bytes (> threshold 1000, so each is a MOB cell), then `region.flush(true)`. Each flush writes exactly one MOB file (`DefaultMobStoreFlusher.java:180-265`), so F = 200 MOB files of about 1000 × 1.1 KB ≈ 1.1 MB, each with about 1000 data blocks (value > 1024-byte blocksize, so one cell per block) and therefore a single-level root index of about 1000 entries (below the 128 KB chunk limit). Disk: about 220 MB of MOB files plus 200 small reference HFiles and WAL.
3. Serial read: for r = 0..199, `region.get(new Get(Bytes.toBytes(String.format("r%03d-k0000", r))))`, and assert the returned value has length 1100 (the reference was resolved). Each Get resolves one cell in MOB file r: 200 misses on distinct files. Since 200 > S + 1 for S ∈ {10, 50}, the limit is reached and passed many times.
4. Concurrent read (S = 10 only, separate test method, fresh region): 32 threads, a `CyclicBarrier(32)`; in each of 6 rounds thread t reads row `r = round*32 + t` (distinct files, 192 total).

> **Amendment A3 (2026-12-08, stage-4 audit, before any reading of run 1).** Workload details. (a) Load: each round's K = 1000 puts go through one `region.batchMutate` with `Durability.SKIP_WAL` (the WAL is not on the measured path; 200 × 1000 single synced puts would take minutes), then `region.flush(true)`; the probe checks the MOB family directory holds F files (`O58-LOAD mobFiles`). (b) Discarded warm-up arm (order 7): a second region `mobwarm` with its **own** `MobFileCache` of the same S, FW = 12 MOB files of the same shape, read serially (12 Gets) before every baseline, so class loading and the MOB read path are warm; its cache and readers stay constant through baseline and end (separate cache; its fds are excluded by path). (c) The concurrent method loads the same F = 200 files, then 32 threads × 6 rounds (`CyclicBarrier`), row `r = round*32 + t`; it is run 3 times (separate forks). Row keys are `r%03d-k%04d` (measured) and `w%03d-k%04d` (warm-up).


**B2d. Observables and instruments.**
- O1 (operand): `mobFileCache.getCacheSize()` after each Get; record max and final. Also `getEvictedFileCount()`, `getMissCount()`.
- O2: MOB file descriptors: count entries in `/proc/self/fd` whose `Files.readSymbolicLink` target contains `/mobdir/`. Sampled after each Get and at the end.
- O3: live objects: run `$JAVA_HOME/bin/jcmd <pid> GC.class_histogram` from the test (pid from `ManagementFactory.getRuntimeMXBean().getName()`), parse instance counts of `org.apache.hadoop.hbase.mob.CachedMobFile`, `org.apache.hadoop.hbase.io.hfile.HFilePreadReader`, and the bytes total; once before the read phase (baseline B0) and once after it. `GC.class_histogram` counts only live objects (it forces a full GC).
- O4: heap used after GC: `System.gc()` three times, then `MemoryMXBean.getHeapMemoryUsage().getUsed()`, before and after the read phase.
- Concurrent test: a sampler thread polls `getCacheSize()` every 1 ms and records the max.
- Not directly observable: per-reader byte footprint as a single number; it is derived as k = (O4_after − O4_before)/(entries) from the S = 1000 run.
- Print all values in one line per S: `S=<S> F=200 maxSize=.. finalSize=.. evicted=.. mobFds=.. cachedMobFile=.. preadReaderDelta=.. heapDelta=..`.

> **Amendment A4 (2026-12-08, stage-4 audit, before any reading of run 1).** Instruments (replace O3/O4). Heap and objects: measure-lib `jvm.py live-heap <own pid> --classes mob.CachedMobFile, io.hfile.HFilePreadReader, regionserver.HStoreFile, regionserver.StoreFileReader`, called by the probe through `python3` (GC + finalization + `GC.class_histogram`: live bytes = histogram Total and exact live instance counts; resolution 1 B / 1 instance; it forces full GCs, so it is called only outside the read window). `MemoryMXBean` after `System.gc()` is dropped (TLAB/eden, orders 16/26). Readings: baseline after the warm-up arm, end after the read phase; deltas `dLive`, `dCached`, `dPread`. Fds: `/proc/self/fd` links that contain `/mobdir/` and `/mobbound/`, split into data files and `.crc` files (resolution 1 fd). In the unit tier the region's FS is a plain `LocalFileSystem`, which `FSDataInputStreamWrapper` (`:115-123`) wraps in `new HFileSystem(fs)` with FS checksums on, so one `.crc` stream per open reader is expected and is **recorded only**; the band uses data-file fds (one per reader). Fds and `getCacheSize()` are read after every serial Get (exact between Gets). Disallow-branch record: `evict()` logs one INFO line `MobFileCache Statistics …` per call (`MobFileCache.java:142`, `:320-330`) and is called only on a miss with `map.size() > S` (`:219-220`; the periodic thread runs every 86400 s here), so the number of such lines between the probe's `O58-MARK measured-start/-end` log lines counts the disallow branch. Concurrent: one thread spins on `getCacheSize()` (sampled max, final value included), one samples fds every ~1 ms (recorded only). Every reading line starts `O58-`; the summary file holds only the probe's own lines. measure-lib version recorded in `harness/measure-lib.version`.


**B2e. Procedure.**
1. Copy source, build (B2a).
2. Write `TestMobFileCacheBound` with methods `serialBound()` and `concurrentOvershoot()` per B2c/B2d (reading S from `Integer.getInteger("mobcache.size", 1000)`).
3. For S in 0 10 50 1000: `mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestMobFileCacheBound#serialBound -Dmobcache.size=$S -DargLine="-Xms2g -Xmx2g -XX:+UseSerialGC" -Dtest.build.data.basedirectory=/mydata/<run>/testdata/ | tee /mydata/<run>/unit-S$S.log`.
4. `mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestMobFileCacheBound#concurrentOvershoot -Dmobcache.size=10 ...`; repeat 3 times.
5. Collect the summary lines; delete `/mydata/<run>/testdata/` afterwards.

**B2f. Predictions** (F = 200, ratio 0.5, serial; derivation: size grows to S + 1, each further miss trims to floor(S/2) then adds 1).

| S | max cacheSize | final cacheSize | evicted count | MOB fds at end | live `CachedMobFile` at end |
|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 | 0 |
| 10 | 11 | 8 | 192 | 8 (× c) | 8 |
| 50 | 51 | 44 | 156 | 44 (× c) | 44 |
| 1000 | 200 | 200 | 0 | 200 (× c) | 200 |

c is the fds per reader, expected 1 on the local filesystem (one stream per reader, `FSDataInputStreamWrapper.java:122`/`158`; no `.crc` stream because `HFileSystem` turns off FS checksum verification on `LocalFileSystem`, `HFileSystem.java:91-94`). `HFilePreadReader` delta over baseline = final cacheSize. Heap delta ≈ k × final cacheSize, with k from the S = 1000 run (expected of order 10^4–10^5 bytes per reader for a ~1000-entry root index); so heapDelta(10) and heapDelta(50) ≈ 4% and 22% of heapDelta(1000), within GC noise of a few MB. Concurrent (S = 10, T = 32): max sampled cacheSize between 11 and 42 (= S + T), typically > 11; final < 43.

> **Amendment A5 (2026-12-08, stage-4 audit, before any reading of run 1).** Frozen unit bands (F = 200, K = 1000, ratio 0.5; serial counts from `harness/cachesim.py`, a line-by-line model of `MobFileCache.java:136-170` and `:204-235`, which reproduces the filed table and `TestMobFileCache`'s 2 → 3 → 1):

| S | U1 max size | U2 final size | U3 evicted | U4 Statistics lines in window | U5 dCached = dPread | U6 data fds end / max |
|---|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 | 0 | 0 / 0 |
| 10 | 11 | 8 | 192 | 32 | 8 | 8 / 11 |
| 50 | 51 | 44 | 156 | 6 | 44 | 44 / 51 |
| 1000 | 200 | 200 | 0 | 0 | 200 | 200 / 200 |

All exact (resolution: integer counts read between Gets or after full GC). Validity (V): surefire 1 run / 0 failures / 0 errors per arm; `confSize = S`; 200 MOB files loaded; 200 Gets each returning a 1100-byte value; miss count 200 for S > 0, and for S = 0 miss 0 plus the `MobFileCache disabled` log line; two valid live-heap readings. Heap: **U7 (positive control moves)** dLive(1000) ≥ 200 × 40 KiB = 8,192,000 B (floor from source: each reader keeps a root data index of ~1000 entries, one per 1 KiB data block, each a `KeyOnlyKeyValue` + key `byte[]` + offset/size ≥ 40 B; `HFileBlockIndex.java:420-433`); **U8** for S ∈ {10, 50}: |dLive(S) − final(S)/200 × dLive(1000)| ≤ 2 MiB + 10 % of the prediction, and |dLive(0)| ≤ 2 MiB (2 MiB: JVM noise between two full-GC histograms in the quiet fork — logging, map tables; 10 %: per-file index-key length differences). Concurrent (S = 10, T = 32, 6 rounds, each of 3 repeats): **P1** sampled max (final included) ≤ S + 2T − 1 = 73; **P2** final ≤ S + T = 42; **P3** dCached = dPread = final; **P4** data fds at end = final; validity: 192 Gets, 0 bad, 0 errors, miss 192. Recorded only (no band): `.crc` fds, sampled fd max, concurrent evicted count and Statistics lines, concurrent dLive, `dHStoreFile`, `dSFReader`. Bands are applied only by `harness/analyze_unit.py`.


**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Max cacheSize, fds and `CachedMobFile` count match the table (S + 1 peak, final values) | Claim confirmed at the operand: the count cap binds as traced. |
| S = 1000 grows to 200 entries / 200 fds / heapDelta ≫ S = 10 run | Positive control: the workload does drive usage when the cap does not bind; the instruments move. |
| Serial max cacheSize > S + 1, or fds / `CachedMobFile` keep growing toward 200 with S = 10 or 50 | Claim wrong: the count is not capped (e.g. evicted readers not closed). |
| cacheSize capped but fds or `CachedMobFile` count ≈ 200 for S = 10 | Claim wrong for the resource: entries are dropped from the map but readers stay open (refcount leak). |
| heapDelta does not shrink with S although counts do | Per-reader heap is negligible; cap is real for fds/readers but memory significance is not shown (would push the estimate toward negative for memory). |
| Concurrent max > S + T (42) | Overshoot larger than traced; the claim's concurrent bound is wrong. |
| Values of 1100-byte length not returned / cacheSize stays 0 for S > 0 | Reads did not go through the MOB path; run invalid (not confirmed). |

> **Amendment A6 (2026-12-08, stage-4 audit, before any reading of run 1).** Verdict mapping (applied by `analyze_unit.py`). **Not confirmed:** any validity band fails, U7 fails (the positive control did not move, so heap-follows-count cannot be shown), or any band reads NA/missing. **Refuted — does not cap:** for S ∈ {10, 50} the max of (max size, final size, dCached, data fds at end) exceeds S + 1; or a reader leak (U5, U6-end, P3 or P4 fails: readers dropped from the map but not closed); or dLive(S) ≥ ½ dLive(1000) for S ∈ {10, 50} (heap flat across the knob although the control moved). **Partial:** no refutation, but an exact count band (U1–U4, U6-max), a heap band U8, or P1/P2 misses. **Confirmed — caps:** every band holds. The row 'heapDelta does not shrink with S' above maps to Refuted (flat), and 'positive control did not move' to Not confirmed.


**B2h. Controls.**
- S = 0 shows the disabled path (no retained readers) — isolates the cache as the holder.
- S = 1000 (> F) shows the uncapped behaviour on the same data.
- Baseline histogram/fd count before the read phase removes the regular store-file readers (200 reference HFiles) from the comparison.
- `evict.period=86400` excludes the background thread; Gets are serial so concurrency overshoot is excluded except in the dedicated test.
- MOB blocks are not block-cached by default (`MobUtils.java:242-249`), so block cache does not confound heap.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GB RAM, ≥ 20 GB free on local disk `/mydata`. JDK 8.

> **Amendment A7 (2026-12-08, stage-4 audit, before any reading of run 1).** Environment (replaces the build and `start-hbase.sh`). Node `pc75`; the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied to `<RUN>/hbase` (no build from a case copy); conf in `<RUN>/conf` (`hbase-site.xml` as below plus `hbase.tmp.dir=<RUN>/tmp`, `hbase.rootdir=file://<RUN>/data/hbase`); daemons started with `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost does not work on the nodes) and stopped with `hbase master stop --shutDownCluster` (master + RS; ZooKeeper stays up between arms) waiting for each JVM pid to exit (measure-lib `wait-exit`). `hbase-env.sh` adds `HBASE_OPTS=-XX:+UseG1GC` (without it `bin/hbase` adds CMS and the RS's `-XX:+UseG1GC` conflicts), `HBASE_REGIONSERVER_OPTS=-Xms3g -Xmx3g` plus a GC log, `HBASE_HEAPSIZE=1G` for master/ZK. `ulimit -n 65536` before starting daemons (the node's soft limit is 1024; the RS holds 2000 reference-file readers plus up to 2003 MOB readers). Client: `harness/MobCacheLoad.java`, compiled with JDK 8 `javac` against `hbase classpath`. Everything is scripted in `harness/cluster-run.sh` (log `<RUN>/cluster/cluster-run.log`) and `harness/chain.sh`.

- Build from a local copy (`/mydata/<run>/hbase-src`): `mvn clean install -DskipTests -Dhadoop.profile=3.0` then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; untar `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/<run>/hbase-2.6.7`.
- Pseudo-distributed on the local filesystem: HBase-managed ZooKeeper, one HMaster, one HRegionServer, each in its own JVM (so the RS heap/fds are measured alone). Local FS (not HDFS) because an open local reader holds a file descriptor that can be counted.
- `conf/hbase-env.sh`:
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_HEAPSIZE=1G
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms3g -Xmx3g -XX:+UseG1GC"
  export HBASE_LOG_DIR=/mydata/<run>/logs
  export HBASE_PID_DIR=/mydata/<run>/pids
  export HBASE_MANAGES_ZK=true
  ```
- `conf/hbase-site.xml`:
  ```
  hbase.cluster.distributed                 true
  hbase.rootdir                             file:///mydata/<run>/hbase
  hbase.tmp.dir                             /mydata/<run>/tmp
  hbase.zookeeper.property.dataDir          /mydata/<run>/zk
  hbase.unsafe.stream.capability.enforce    false
  hbase.mob.file.cache.size                 <S>
  hbase.mob.cache.evict.period              86400
  hbase.hstore.blockingStoreFiles           1000
  hbase.regionserver.metrics.period         5000   (default; JMX refresh)
  ```
  (`hbase.wal.dir` defaults to `hbase.rootdir`, so the WAL is on `/mydata` too.)

**B3b. Knobs.**
S ∈ {0, 20, 200, 1000 (default), 5000}, set in `hbase-site.xml`; each change requires `stop-hbase.sh` / `start-hbase.sh` (read only in the RS constructor). 0 = disabled; 20 and 200 bind hard and moderately against F = 2000; 1000 is the default and also binds; 5000 > F is the uncapped positive control. Data are loaded once (with any S) and reused for all S: restart only.

**B3c. Workload.**
A small Java client `MobCacheLoad` compiled and run with `javac -cp "$(bin/hbase classpath)"` / `java -cp "$(bin/hbase classpath):." MobCacheLoad <mode>`.
1. Table (hbase shell, once):
   ```
   create 'mobt', {NAME => 'f', IS_MOB => true, MOB_THRESHOLD => 1000, BLOCKSIZE => 1024, BLOOMFILTER => 'ROW'},
     {SPLITS => ['01','02',...,'19'], COMPACTION_ENABLED => false}
   ```
   (20 regions with two-digit prefixes 00–19; compactions off so MOB files are never merged; `hbase.mob.compaction.chore.period` default 1 week, `MobConstants.java:76-77`, so the MOB compaction chore does not run in the window.)
2. `load` mode: for round r = 0..99: for region j = 0..19: for k = 0..999: put row `String.format("%02d-%03d-%04d", j, r, k)`, `f:q` = 1100 random bytes, through a `BufferedMutator`; `mutator.flush()`; `admin.flush(TableName.valueOf("mobt"))`; wait until the flush returns. Result: 20 × 100 = F = 2000 MOB files (one per region flush), ~1.1 MB each, ~2.2 GB under `/mydata/<run>/hbase/mobdir/`; 100 reference HFiles per region. Verify: `find /mydata/<run>/hbase/mobdir -type f -name '*' ! -name '.*' | wc -l` ≈ 2000.
3. `read` mode (serial): one thread, for j, r: `Get` row `"%02d-%03d-0000"`, check value length 1100. 2000 Gets touching 2000 distinct MOB files; the limit is passed for every S < 2000.
4. `readpar` mode: 32 client threads (≥ the 30 RS handlers) reading disjoint slices of the same 2000 rows, started together.
Duration: load ~15–30 min once; each read phase < 5 min.

> **Amendment A8 (2026-12-08, stage-4 audit, before any reading of run 1).** Workload details. Tables are created by the client (`create` mode) instead of the shell: `mobt` with 20 regions (splits 01…19), `COMPACTION_ENABLED=false`, split policy `DisabledRegionSplitPolicy` (orders 5–6), family `f` MOB threshold 1000, BLOCKSIZE 1024, BLOOMFILTER ROW; and a warm-up table `mobw` (1 region, same family) with 3 MOB files of 10 rows. Load once (S = 1000), before the freeze: 100 rounds × 20 regions × 1000 rows, one `admin.flush` per round → 2000 MOB files in `mobt`, 3 in `mobw` (counted with `find`). Per arm (serial S ∈ {0, 20, 200, 1000, 5000}, then the concurrent arm S = 20): stop master + RS, set S, start, wait for master initialization and both tables available, wait 30 s, **discarded warm-up arm**: 3 Gets on `mobw` (3 MOB-cache misses), wait 20 s, baseline, start the 1 s sampler, wait 3 s, read (serial: 2000 Gets of `%02d-%03d-0000`, one per MOB file; concurrent: 32 client threads over disjoint slices of the same 2000 rows, started together; the RS serves them with its 30 default handlers, so T = 30 server-side), wait 25 s, stop the sampler, end readings. Load and reads use one client JVM per step.


**B3d. Observables and instruments.**
- `RS=$(jps | awk '/HRegionServer/{print $1}')`.
- M1 (operand mirror): `curl -s http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server` → `mobFileCacheCount`, `mobFileCacheEvictedCount`, `mobFileCacheMissCount` (`MetricsRegionServerSource.java:518-524`, refreshed every 5 s, `MetricsRegionServerWrapperImpl.java:1053-1060`). Sample every 2 s during the read phase (max) and 15 s after it (final).
- M2 (fds): `ls -l /proc/$RS/fd 2>/dev/null | grep -c '/mobdir/'`, every 1 s during reads and once after.
- M3 (readers): `jcmd $RS GC.class_histogram | grep -E 'mob.CachedMobFile$|hfile.HFilePreadReader$'` before the read phase (after restart and region open) and after it.
- M4 (heap): `jcmd $RS GC.run; sleep 5; jcmd $RS GC.heap_info` (used) before and after the read phase; also `jstat -gc $RS 1000` during the run for context.
- M5 (sanity): `grep 'MobFileCache' $HBASE_LOG_DIR/*regionserver*.log` for the startup line ("MobFileCache disabled" for S = 0).
- Not observable directly: bytes held by each reader; derived as k = ΔM4 / ΔM3(`CachedMobFile`) from the S = 5000 run.

> **Amendment A9 (2026-12-08, stage-4 audit, before any reading of run 1).** Instruments (replace M1–M4 sampling and M3/M4 commands). `harness/sampler.py` every 1 s: RS `/jmx` `mobFileCacheCount`, `…EvictedCount`, `…MissCount`, `…AccessCount` (NA when unreadable; values refresh every 5 s and the JMX bean caches ~10 s, so sampled maxima are lower bounds and only ceilings are banded) and the RS's `/proc/<pid>/fd` links into `mobdir/data/` (data files, any table: `allMobFds`; `mobt` data and `.crc` recorded). Baseline: 1.5 s of samples after 20 s quiet (warm-up state settled), then measure-lib `live-heap <RS> --classes CachedMobFile,HFilePreadReader,HStoreFile,StoreFileReader` (histogram Total and exact live counts; resolution 1 B / 1 instance). End: 25 s after the last Get (≥ one 5 s refresh + 10 s cache), 1.5 s of samples, then `live-heap`. Disallow-branch record: `MobFileCache Statistics` INFO lines appended to the RS log between the baseline and the end (line-count window; one line per `evict()` call, see A4); the RS start line `MobFileCache disabled` for S = 0. RS JVM flags and open-file limit recorded per arm.


**B3e. Procedure.**
1. Build and unpack (B3a); write the config with S = 1000; check ports 2181, 16000, 16010, 16020, 16030 are free (`ss -ltn`).
2. `bin/start-hbase.sh`; `jps` shows HQuorumPeer, HMaster, HRegionServer.
3. Create table (B3c.1), run `MobCacheLoad load`; count MOB files.
4. For S in 0 20 200 1000 5000:
   a. `bin/stop-hbase.sh`; `jps` shows none; edit `hbase.mob.file.cache.size`; `bin/start-hbase.sh`; wait until all 20 regions are online (`echo "status 'detailed'" | bin/hbase shell -n`).
   b. Baseline M2, M3, M4.
   c. Start samplers (M1 every 2 s, M2 every 1 s) to `/mydata/<run>/S$S-*.log`; run `MobCacheLoad read`; wait 15 s; take final M1, M2, M3, M4.
   d. For S = 20 only, restart again and repeat c with `readpar`.
5. `bin/stop-hbase.sh`; `jps` must show no HBase process; record results; delete `/mydata/<run>/hbase`, `zk`, `tmp` if not reused.

**B3f. Predictions** (F = 2000, serial reads, ratio 0.5).

| S | max mobFileCacheCount | final mobFileCacheCount | evicted | MOB fds after (c ≈ 1) | Δ `CachedMobFile` | Δ heap |
|---|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 (± in-flight) | 0 | ≈ 0 |
| 20 | ≤ 21 | 20 | 1980 | ≈ 20 | 20 | ≈ 20k |
| 200 | ≤ 201 | 182 | 1818 | ≈ 182 | 182 | ≈ 182k |
| 1000 | ≤ 1001 | 998 | 1002 | ≈ 998 | 998 | ≈ 998k |
| 5000 | 2000 | 2000 | 0 | ≈ 2000 | 2000 | 2000k (defines k) |

(JMX max can read lower than the true peak because it is sampled every 5 s.) `HFilePreadReader` delta equals Δ `CachedMobFile`. k is expected of order 10^4–10^5 bytes, so Δheap at S = 5000 is of order 10^7–10^8 bytes and at S = 20 within noise. Concurrent (S = 20, 32 client threads, 30 handlers): sampled max mobFileCacheCount / fds may exceed 21 but stay ≤ 20 + 30 = 50.

> **Amendment A10 (2026-12-08, stage-4 audit, before any reading of run 1).** Frozen cluster bands (n = 2000 measured misses after W = 3 warm-up misses; counts from `cachesim.py` with the warm-up included, so the filed 20 / 182 / 998 / 2000 become):

| S | K1 final count | base count | K2 evicted | K4 Statistics lines | K5 live CachedMobFile end (base) | K5 dHFilePreadReader | K6 MOB data fds end (base) | K7 sampled max count / fds ≤ |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 | 0 (0) | 0 | 0 (0) | 0 / 1 |
| 20 | 12 | 3 | 1991 | 181 | 12 (3) | 9 | 12 (3) | 21 / 21 |
| 200 | 185 | 3 | 1818 | 18 | 185 (3) | 182 | 185 (3) | 201 / 201 |
| 1000 | 1001 | 3 | 1002 | 2 | 1001 (3) | 998 | 1001 (3) | 1001 / 1001 |
| 5000 | 2003 | 3 | 0 | 0 | 2003 (3) | 2000 | 2003 (3) | 5001 / 2003 |

One data fd per cached reader in the RS (`FSDataInputStreamWrapper.java:140-155`: with `HFileSystem` on the local FS the FS-checksum stream is closed after the trailer and one no-checksum stream is kept). Validity (V): 2000 MOB files in `mobt` and 3 in `mobw`; per arm 3 warm-up Gets and 2000 Gets with 1100-byte values, 0 bad; miss count base 3 and end − base = 2000 for S > 0; for S = 0 the `MobFileCache disabled` start line and miss 0; two live-heap readings. Heap: the block cache holds the reference-file data and bloom blocks the Gets read, the same in every arm (MOB data blocks are not cached, `MobUtils.java:242-249`), so heap is compared against the S = 0 arm: D'(S) = dLive(S) − dLive(0). **K8 (positive control moves)** D'(5000) ≥ 2000 × 40 KiB = 81,920,000 B (the per-reader floor of A5). **K9** for S ∈ {20, 200, 1000}: |D'(S) − (K5 delta(S)/2000) × D'(5000)| ≤ 8 MiB + 10 % of the prediction (8 MiB: RS background allocation between two full-GC histograms — metrics, RPC/connection objects, chores; 10 %: per-file index differences). dLive(0) itself is recorded only. Concurrent arm (S = 20, T = 30 handlers): **P1** settled final count ≤ S + T = 50; **P2** sampled max count ≤ S + 2T − 1 = 79 and sampled max MOB data fds ≤ S + 3T − 1 = 109 (an evicted reader still used by an in-flight read stays open until its `closeFile`); **P3** live `CachedMobFile` at end = final count; **P4** MOB data fds at end = final count; validity: 2000 Gets, 0 bad, 0 errors, miss end − base = 2000. Recorded only: evicted count and Statistics lines of the concurrent arm, `mobt` `.crc` fds, dLive(0), dLive of the concurrent arm. Bands are applied only by `harness/analyze_cluster.py`.


**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Counts (M1–M3) follow the table and Δheap scales with the final count | Claim confirmed: the key bounds open MOB readers and their heap in the real RS. |
| S = 5000 run: counts reach 2000 and Δheap is largest | Positive control moved: the workload drives usage where no cap binds. |
| With S = 20 or 200, fds / `CachedMobFile` after the serial read phase ≈ 2000 | Claim wrong: usage does not follow the key (readers leak past eviction). |
| mobFileCacheCount capped but fds ≫ S + 1 | Claim wrong for the resource (map trimmed, readers not closed). |
| Counts follow S but Δheap is flat across S, including S = 5000 | Cap binds on fds/readers only; memory significance not shown. |
| Concurrent max > 50 | Overshoot beyond the traced bound. |
| `mobFileCacheMissCount` ≪ 2000 or values not 1100 bytes | Reads did not resolve MOB files (e.g. cells below threshold); not confirmed, rerun. |

> **Amendment A11 (2026-12-08, stage-4 audit, before any reading of run 1).** Verdict mapping (applied by `analyze_cluster.py`). **Not confirmed:** any validity band fails, K8 fails, or any band reads NA/missing. **Refuted — does not cap:** for S ∈ {20, 200, 1000} the max of (final count, live `CachedMobFile`, MOB data fds at end) exceeds S + 1; or a leak (K5, K6, P3 or P4 fails); or D'(S) ≥ ½ D'(5000) for S ∈ {20, 200, 1000} (flat). **Partial:** no refutation, but an exact count band (K1, K2, K4), a ceiling K7, a heap band K9, or P1/P2 misses. **Confirmed — caps:** every band holds.

> **Amendment A14 (2026-12-08, after attempt a of the cluster tier of run 1; a mistake that does not depend on the readings, so the cluster tier restarts with the A10 bands unchanged).** A11's flatness rule "D'(S) ≥ ½ D'(5000) for S ∈ {20, 200, 1000}" contradicts A10's own prediction at S = 1000: K9 predicts D'(1000) = 998/2000 = 0.499 × D'(5000), so the threshold for *flat* sits inside the band for *follows* and fires on a reading that matches the prediction. The rule now applies only to the S whose predicted fraction of D'(5000) is ≤ ¼ (S = 20: 0.0045; S = 200: 0.091), where *flat* (≥ ½) and *follows* are at least ¼ of the control apart; S = 1000 stays covered by K9. Script: `harness/analyze_cluster_v2.py` (that one condition changed; known-answer set re-run, 26/26, plus a flat case). The unit tier is not affected (its rule applies at S = 10 and 50, predicted fractions 0.04 and 0.22). Attempt a's readings and both analyses (frozen v1, v2) are kept in the results file.


**B3h. Controls.**
- S = 0 (disabled) and S = 5000 (uncapped) bracket the capped runs on identical data.
- Restart before every S: no state carries over; baseline M2–M4 after region open remove regular store-file readers (2000 reference HFiles).
- Compactions disabled at table level and MOB compaction/cleaner chores (1 week / 1 day periods) are outside the window, so the set of MOB files is fixed.
- MOB blocks are not block-cached by default, and the same Gets are issued for every S, so the block cache and RPC buffers are the same across S.
- `evict.period=86400` excludes the background eviction thread.

**B4. Risks and cleanup.**
- Disk: unit tier ~0.5 GB under `/mydata/<run>/testdata`; cluster tier ~2.2 GB MOB + ~2.2 GB WAL (archived to `oldWALs`, cleaned after the log-cleaner TTL) + reference files, all under `/mydata/<run>`; check `df -h /mydata` ≥ 20 GB free first.
- No shared storage: every path (`hbase.rootdir`, WAL, `hbase.tmp.dir`, ZK dataDir, `HBASE_LOG_DIR`, `HBASE_PID_DIR`, Maven build and test data) is under `/mydata/<run>`; never build in the shared tree.
- Ports 2181, 16000, 16010, 16020, 16030: check free before start; if another user's HBase is on the node, change `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`.
- Memory: RS 3 GB + master/ZK 1 GB each; the unit test fork 2 GB.
- fds: S = 5000 holds ~2000 extra fds in the RS; check `ulimit -n` ≥ 10000.
- Cleanup: `bin/stop-hbase.sh`; if anything remains, `bin/hbase-daemon.sh stop regionserver|master|zookeeper`; `jps` must list no HQuorumPeer/HMaster/HRegionServer/surefire process; `rm -rf /mydata/<run>/{hbase,zk,tmp,testdata}`.

> **Amendment A12 (2026-12-08, stage-4 audit, before any reading of run 1).** Cleanup: `cluster-run.sh stopall` (master + RS, then ZooKeeper, each JVM waited for); then no java process of this user, no listener on 2181/16000/16010/16020/16030, no helper process (sampler, tail) on the node or waiter on the session node. The run folder is trimmed, not deleted: the source copy, distribution copy, HBase data/WAL/ZK and `target/` are deleted; logs, conf, harness, readings and gzipped surefire outputs are kept (< 50 MB).


## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFileCache.java
hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobConstants.java
hbase-server/src/main/java/org/apache/hadoop/hbase/mob/CachedMobFile.java
hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobFile.java
hbase-server/src/main/java/org/apache/hadoop/hbase/mob/MobUtils.java (createWriter, isCacheMobBlocks)
hbase-server/src/main/java/org/apache/hadoop/hbase/mob/DefaultMobStoreFlusher.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HMobStore.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (MobFileCache construction)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStoreFile.java (open, initReader, closeStoreFile)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreFileInfo.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MobStoreScanner.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/client/ClientSideRegionScanner.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/fs/HFileSystem.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/FSDataInputStreamWrapper.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileInfo.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlockIndex.java (grep)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCache.java
hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (createRegionAndWAL)
hbase-common/src/main/resources/hbase-default.xml
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java (grep)
hbase-shell/src/main/ruby/hbase/admin.rb (grep, COMPACTION_ENABLED)
conf/hbase-env.sh
https://hbase.apache.org/book.html (first part only; MOB section not reached)

## D. Stage-4 feedback

> **Amendment A13 (2026-12-08, stage-4 audit, before any reading of run 1).** Analysis-script freeze: `harness/analyze_unit.py`, `harness/analyze_cluster.py` and `harness/cachesim.py` are part of this design; they were tested on known-answer inputs and end to end on the real pre-freeze instcheck outputs before the freeze, and their sha256 are recorded with the frozen hash in the results file.


**2026-12-08, stage 4 run 1 (order 58, node `pc75`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md).
Unit: **Confirmed — caps** (B2g count/fd/`CachedMobFile` row + S = 1000 positive control; max size exactly S + 1, final 8 / 44 at S = 10 / 50, 159 KB heap per cached reader). Cluster: **Confirmed — caps** (B3g "Counts follow the table and Δheap scales with the final count" + S = 5000 positive control; final count = live `CachedMobFile` = MOB fds = 12 / 185 / 1001 / 2003 at S = 20 / 200 / 1000 / 5000, 150 KB heap per reader). Effect: caps. Outcome class: **true positive**. Amendments A1–A14 (dated above); frozen sha256 `06f1e1f704215f93b2830ec90586cda2e442b01ed552efcdb69a049fd58564a4` (A1–A13; unit tier, cluster attempt a) and `0bdd06538a9a498afa1ae857a7d0c1c7ee04b2f74c57984fd33a0b23e60e7f9b` (A14, after cluster attempt a; cluster attempt b is the filed run). Owner call: accept the A14 restart of the cluster tier (attempt a under the frozen A11 flatness rule read Refuted at S = 1000 only because the rule's threshold sat inside K9's own prediction). Stage-3 notes: in the unit tier each MOB reader also holds a `.crc` stream (B2f's "c = 1" holds only in the RegionServer); hbase-default.xml describes the key only in file handles, while each cached reader also holds ~150 KB of heap with small-block MOB files.
