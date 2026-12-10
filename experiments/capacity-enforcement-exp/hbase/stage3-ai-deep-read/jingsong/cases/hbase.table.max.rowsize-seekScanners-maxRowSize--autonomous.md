# hbase.table.max.rowsize — verification solution  <!-- file: cases/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`StoreScanner.java:428`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L428), `if (matcher.isUserScan() && totalScannersSoughtBytes >= maxRowSize)` in `StoreScanner.seekScanners` (the given location; the other enforcement point of the same constraint, in `next()`, is described in A3 but is not the subject here) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: before seeking each further store scanner of a user Get/Scan, the check compares the summed serialized size of the cells already peeked by the scanners sought so far against `hbase.table.max.rowsize` and throws (then closes all scanners) once it is reached, so the HFile block bytes the RegionServer reads and pins while opening one store's scanner are bounded by the limit plus one cell (plus per-block overhead). It is narrow: per store (column family), non-parallel non-lazy seeks only, and the last scanner is never checked. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.table.max.rowsize` (exact key, no placeholder).
- Kind: configuration key.
- Declared: [`HConstants.java:449`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L449) `TABLE_MAX_ROWSIZE_KEY = "hbase.table.max.rowsize"`; default constant `TABLE_MAX_ROWSIZE_DEFAULT = 1024 * 1024 * 1024L` at `HConstants.java:454`.
- `hbase-default.xml` entry: `hbase-common/src/main/resources/hbase-default.xml:1378-1386`, value `1073741824`. Java constant and XML value agree (1 GiB). At runtime the XML value is what `conf.getLong` sees (hbase-default.xml is loaded into every `HBaseConfiguration`); the constant is only the fallback if the key is absent; both are 1 GiB.
- Unit: bytes (compared against `PrivateCellUtil.estimatedSerializedSizeOf(cell)` = `cell.getSerializedSize() + 4`, `PrivateCellUtil.java:2749-2751`).
- Read by: the RegionServer (the in-process RS in standalone mode). `ScanInfo(Configuration, byte[] family, …)` reads it with `conf.getLong(HConstants.TABLE_MAX_ROWSIZE_KEY, HConstants.TABLE_MAX_ROWSIZE_DEFAULT)` (`hbase-server/.../regionserver/ScanInfo.java:92`), stored in `tableMaxRowSize` and returned by `getTableMaxRowSize()` (`ScanInfo.java:121-123`). `HStore` builds its `ScanInfo` once in its constructor (`HStore.java:286-287`) from `this.conf = StoreUtils.createStoreConfiguration(confParam, tableDescriptor, family)` (`HStore.java:261`), which is a `CompoundConfiguration` of site conf, table values, CF `CONFIGURATION` map and CF values, with later ones overriding (`StoreUtils.java:173-179`). `StoreScanner` copies it into the final field `maxRowSize` (`StoreScanner.java:97`, `:194`).
- How set: `hbase-site.xml` on the RegionServer (needs RS restart or region reopen; `update_config` does **not** refresh it, because `HStore.onConfigurationChange` (`HStore.java:2195-2201`) replaces `this.conf` but does not rebuild `scanInfo`); or online per table / per column family via `alter` with `CONFIGURATION => {'hbase.table.max.rowsize' => '…'}` (the alter reopens the table's regions, which rebuilds `HStore` and its `ScanInfo`). A coprocessor `preStoreScannerOpen` can substitute a different `ScanInfo` (`HStore.java:1722-1726`). It is not a client-side setting: the client's own config value is not sent.

**A2. What it caps.** Resource: RegionServer memory (heap, or pooled off-heap `ByteBuffAllocator` buffers) holding HFile data blocks read while a user Get/Scan's `StoreScanner` positions its per-file scanners at the start key. The quantity compared at line 428 is `totalScannersSoughtBytes`: the sum, over the scanners already sought in this call, of `estimatedSerializedSizeOf` of the cell each one peeks after its seek (`StoreScanner.java:426-436`). Each such peeked cell lives in the data block that the file scanner had to read (for a cell larger than the configured block size, the block is about one cell long), so the operand tracks the block bytes pinned by the scanners already positioned. (The constraint's other check, in `next()`, caps the cells accumulated into one row's result; see A3.)

**A3. Mechanism.**
1. A user Get or Scan reaches `RegionScannerImpl`, which calls `store.getScanner(scan, columns, readPt)` per column family (`RegionScannerImpl.java:173`), then `HStore.getScanner` → `createScanner` → the user-scan constructor `StoreScanner(HStore, ScanInfo, Scan, NavigableSet, long)` (`StoreScanner.java:248-294`).
2. The constructor builds a `UserScanQueryMatcher` (`:255`; `isUserScan()` returns `true`, `UserScanQueryMatcher.java:110-111`), gets the memstore and store-file scanners from `HStore.getScanners` (file scanners first, memstore scanners appended, `HStore.java:1010-1015`), filters them (`selectScannersFrom`), and calls `seekScanners(scanners, startKey, useLazySeek, parallelSeekEnabled)` (`:277`).
3. In `seekScanners` (`StoreScanner.java:414-442`), when the seek is neither lazy nor parallel, the loop at `:427` does, for each scanner in turn: **the check** [`StoreScanner.java:428`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java#L428) `if (matcher.isUserScan() && totalScannersSoughtBytes >= maxRowSize)`; then `scanner.seek(seekKey)` (`:432`), which for a `StoreFileScanner` reads the data block containing the first cell ≥ the key; then `peek()` and add its estimated size (`:433-436`).
4. Outcome when reached: `throw new RowTooBigException("Max row size allowed: " + maxRowSize + ", but row is bigger than that")` (`:429-430`) before the next scanner is sought; nothing is logged on this path. In the user-scan constructor the `IOException` is caught, `clearAndClose(scanners)` closes every scanner (releasing their blocks) and the observer is removed (`:287-292`). The client exception class is `org.apache.hadoop.hbase.client.RowTooBigException extends DoNotRetryRegionException` (`hbase-client/.../client/RowTooBigException.java`), so the client does not retry. Outcome when not reached: the scanner is sought and its peeked cell added.
5. Consequently, at the time of a throw after k scanners: `S_k = Σ_{i≤k} size_i ≥ L` and `S_{k-1} < L`, so the pinned peeked bytes are `< L + size_k`, i.e. the overshoot is at most one cell (and the blocks' non-cell overhead).
6. The same check runs for seeks after a flush (`updateReaders` → `seekScanners`, `:1059`) and after a pread→stream switch (`trySwitchToStreamRead`, `:1165`), each time counting only the newly sought scanners.
7. The second enforcement point of the same key is in `next()`: `totalBytesRead += cellSize` for each included cell and `if (matcher.isUserScan() && totalBytesRead > maxRowSize)` → log WARN + `RowTooBigException` with "…, but the row is bigger than that, the row info: …" (`StoreScanner.java:671`, `:682-689`).

Bypasses and overshoots of the line-428 check:
- **Parallel seek** (`hbase.storescanner.parallel.seek.enable=true`, more than one store file, running inside an RS): `parallelSeek` seeks all file scanners with no size check (`StoreScanner.java:221-227`, `:439`, `:1211-1239`).
- **Lazy seek**: when the query names explicit columns (and is a Get or has no filter), `requestSeek` is used instead (`:275-277`, `:420-423`); real block reads happen later, outside this check (only the `next()` check applies).
- **Last scanner**: the check runs before each seek, never after the last one, so if only `S_N ≥ L` no exception comes from here (the `next()` check catches it later).
- **Per store**: each column family's `StoreScanner` has its own counter; a row in F families can pin about F·L.
- **Not row-scoped**: a scanner whose file lacks the start row peeks the next cell of a later row, which is counted too (over-counting, conservative).
- **Compaction/internal scanners**: `CompactionScanQueryMatcher.isUserScan()` returns false (`CompactionScanQueryMatcher.java:68-69`), so the check never fires there.
- **MOB families**: the peeked cells are reference cells (`MobStoreScanner`), so the MOB values are not counted.

**A4. Other consumers.** Of the same RS memory, outside this check: the block cache (blocks read during the seek are inserted when `cacheBlocks` and the CF's `BLOCKCACHE` allow, bounded by `hfile.block.cache.size`; `LruBlockCache` skips blocks larger than `hbase.lru.max.block.size`, 16 MiB, `LruBlockCache.java:147-148`); the `next()` accumulation (capped by the same key, separate check); RPC response buffers and `hbase.server.scanner.max.result.size` / scan size limits; memstores; the `ByteBuffAllocator` pool (`hbase.server.allocator.*`, `ByteBuffAllocator.java:69-75`, `:182-186`), which holds read buffers off-heap up to its buffer count and falls back to heap; index and bloom blocks; other families' scanners; concurrent requests (the cap is per scanner, not per server).

**A5. Evidence beyond the source.**
- HBASE-10925 "Do not OOME, throw RowTooBigException instead", fix version 0.99.0; release note: throws RowTooBigException if accumulated row size is > `hbase.table.max.rowsize` (1G by default). https://issues.apache.org/jira/browse/HBASE-10925 (the page does not describe the seek-time check specifically).
- HBASE-11893 (moves the exception to the client package), cited in `hbase-server/.../regionserver/RowTooBigException.java`.
- Test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowTooBig.java`, `testScannersSeekOnFewLargeCells`: 5 store files with one 5 MB cell each, limit 10 MB, a whole-row Get throws; its Javadoc says the OOME "happened … during seeking, as each StoreFile gets it's own scanner". It asserts only the exception, not how many files were read.

## B. Verification solution

**B1. Claim under test.** For a whole-row user Get against one column family with N store files each holding one cell of size s for the row (non-parallel, non-lazy seek), the RegionServer seeks, and so reads and pins the blocks of, exactly k(L) = min(N, smallest k with k·s ≥ L) store files, and throws `RowTooBigException` from `seekScanners` when k(L) < N. So the bytes read and allocated per Get follow L (≈ k(L)·s), rather than staying at N·s. With the check bypassed (parallel seek), the same Get reads all N files whatever L is.

### B2. Unit tier

Two tests in one class. Part A drives `seekScanners` directly and measures its operand. Part B drives the production constructor through a real `HRegion` on the local filesystem and measures bytes read and bytes allocated on the calling thread.

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5. Copy the tree first: `rsync -a ~/hbase-2.6.7/ $W/hbase-2.6.7/` (`$W` = a scratch directory on local disk with ≥ 15 GB free). Never build in the shared tree.
- Build: `cd $W/hbase-2.6.7 && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: `$W/hbase-2.6.7/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowSizeSeekCheck.java`, package `org.apache.hadoop.hbase.regionserver` (needed for the package-private test constructor `StoreScanner(Scan, ScanInfo, NavigableSet, List)` at `StoreScanner.java:368`). JUnit 5 (`org.junit.jupiter`), as `TestRowTooBig` uses, with `@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)`.
- Run: `mvn -pl hbase-server test -Dtest=TestRowSizeSeekCheck -Dhadoop.profile=3.0 -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1`. The module's default surefire heap is enough: the largest data set is 12 × 4 MiB = 48 MiB.
- **A1 (stage-4 audit, 2026-12-09; runbook only, B1/B2f claim unchanged).** Build and run as the stage-4 environment requires: no `mvn install` from the case copy (the node's `~/.m2` already holds the 2.6.7 artifacts of a full build); the per-case copy is made with `copy-source.sh pc72:<run folder>/src`; the test file is the harness copy `TestRowSizeSeekCheck.java`, run by `harness/unit-run.sh run <out>` as `ROWSIZE_MODE=run ROWSIZE_OUT=<out>/readings.txt mvn -B -pl hbase-server test -Dtest=TestRowSizeSeekCheck -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` (Maven online; surefire counts read, not the exit code). The parameterised tests of B2e step 2 are written as two `@Test` methods (`partA`, `partB`) that loop over the L list and print one `ROWSIZE …` line per reading; `ROWSIZE_MODE=instcheck` (V = 1 or 2 MiB, N = 4) is the pre-freeze instrument check and is not a reading of this design. Surefire JVM: `-Xmx2200m`, Parallel GC (module default `hbase-surefire.argLine`).

**B2b. Knobs.** L = `hbase.table.max.rowsize`, set with `conf.setLong(HConstants.TABLE_MAX_ROWSIZE_KEY, L)` on the `Configuration` used for the `ScanInfo` (Part A) or passed to `createRegionAndWAL` (Part B; a fresh region per L, or reopen). Values, with V = 4 MiB = 4,194,304 and s = V + δ, where δ is the per-cell overhead (expected 30–40 B; the test measures it):
- `1` → k = 1 (smallest positive limit; the first scanner is always sought).
- `8,388,608` (= 2V) → k = 2 (2s ≥ 2V because δ > 0: boundary, `>=`).
- `8,388,608 + 200` → k = 3 (just above 2s if δ < 100).
- `10,485,760` (10 MiB) → k = 3.
- `27,262,976` (26 MiB) → k = 7 (6s < 26 MiB ≤ 7s).
- `50,331,648` (48 MiB = 12V) → k = 12 with **no** throw from the seek (last scanner never checked), then a throw from `next()`.
- `1,073,741,824` (default) → k = 12, no exception.

**B2c. Workload.**
- Part A: 12 scanners, each a `CountingScanner extends KeyValueScanFixture` (test helper `KeyValueScanFixture.java`) holding one `KeyValue(row "r1", family "f", qualifier "q00".."q11", ts 1, Put, value byte[4 MiB])`, overriding `seek(Cell)` to increment its own `seeks` counter before `super.seek`. Construct `new StoreScanner(new Scan(new Get(r1)), scanInfo, null, scanners)` with `scanInfo = new ScanInfo(conf, f, 0, Integer.MAX_VALUE, Long.MAX_VALUE, KeepDeletedCells.FALSE, HConstants.DEFAULT_BLOCKSIZE, 0, CellComparator.getInstance(), false)`. `columns == null`, so no lazy seek; `store == null`, so no parallel seek; the constructor calls `seekAllScanner` → `seekScanners(…, false, false)` (`:375`, `:349-355`). If the constructor does not throw, call `next(List)` until it returns false. **A2 (2026-12-09).** In this test constructor `store == null`, and the `next()` check builds its message with `store.getHRegion()` (`StoreScanner.java:683-686`), so at L = 48 MiB Part A's `next()` is expected to end in a `NullPointerException` at that line, not a `RowTooBigException`. Part A therefore reads only k, S_k, S_{k−1}, δ and whether the constructor threw (and where); its `next()` outcome is recorded only. The `next()` throw at 48 MiB is read in Part B (production constructor, real store).
- Part B: `HBaseTestingUtility.createLocalHTU(conf)`, table "rt" with CF "f": `BLOCKCACHE=false`, `BLOOMFILTER=NONE`, `BLOCKSIZE` default 64 KiB. `HBaseTestingUtility.createRegionAndWAL(hri, htu.getDataTestDir("rowsize"), conf, htd)` on the local filesystem; with no RS, the allocator is `ByteBuffAllocator.HEAP` (`RegionServicesForStores.java:71-83`) and the region has no block cache. Twelve times: `region.put(Put r1 f:q%02d = 4 MiB)` then `region.flush(true)`. Assert `region.getStore(f).getStorefilesCount() == 12` (no compaction runs without an RS). Then call `region.get(new Get(r1))` 5 times per L.
- Arithmetic: the row is 12·s ≈ 48 MiB; every non-default L above is below 12s, so the limit is reached at k(L) ≤ 12.

**B2d. Observables and instruments.**
- Part A (the check's own operand): per scanner, `seeks` (0 or 1); k = number of scanners with `seeks == 1`; `S_k = Σ PrivateCellUtil.estimatedSerializedSizeOf(peek())` over sought scanners, recomputed in the test; δ = `estimatedSerializedSizeOf(cell) − V`; whether the constructor threw `RowTooBigException`, and its message (the seek-path message ends "but row is bigger than that"; the `next()` path's contains "the row info:").
- Part B: (i) bytes read: the sum of `FileSystem.Statistics.getBytesRead()` over `FileSystem.getAllStatistics()` entries with scheme `file`, delta across one `region.get`; (ii) heap allocated by the get: `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())` delta (the region read runs on the test thread and allocates blocks from `ByteBuffAllocator.HEAP`); (iii) which method threw: the top `StoreScanner` frame of the exception's stack (`seekScanners` vs `next`). Take the median of the 5 repetitions. **A4 (2026-12-09).** Each L gets a fresh region (table `rt<idx>`, test-data under the case copy's `hbase-server/target/test-data` on `/mydata`), 12 put+flush pairs, then one **discarded warm-up get** followed by the 5 measured gets (median). A `BSETUP` line records the store-file count, memstore size and block cache (must be 12, 0, null) and every get line records the file count again. Instruments and their resolution: `FileSystem.Statistics.getBytesRead()` over scheme `file` (exact byte count of the raw local reads, all threads; only the test thread reads); `ThreadMXBean.getThreadAllocatedBytes` of the test thread (exact on JDK 8, includes TLAB-allocated bytes; no TLAB granularity issue because it is a per-thread counter, not a pool reading).
- Not directly observable: which blocks are live at the moment of the throw (inferred from k and the read bytes); exact GC-reachable heap (allocation is the proxy).

**B2e. Procedure.**
1. Copy the tree and build (B2a).
2. Write `TestRowSizeSeekCheck` with `@ParameterizedTest @ValueSource(longs = {1L, 8388608L, 8388808L, 10485760L, 27262976L, 50331648L, 1073741824L})` for Part A and the same list for Part B, plus `partBParallelControl` (below). Print one line per case: `L, k, S_k, delta, threwFrom, bytesRead, allocated`.
3. Run `mvn -pl hbase-server test -Dtest=TestRowSizeSeekCheck -Dhadoop.profile=3.0`; collect the lines from `hbase-server/target/surefire-reports/*TestRowSizeSeekCheck-output.txt`.
4. Control (positive and bypass): repeat Part A with `lazySeekEnabledGlobally` left at default but `columns` = the set of all 12 qualifiers, so the seek is lazy (`requestSeek`, `:420-423`): expect no throw from the constructor and the throw (if any) from `next()`. A parallel-seek bypass cannot be shown in Part A (needs `store != null` and an RS executor); it is covered in the cluster tier.
   **A3 (2026-12-09; replaces this step's Part A form).** Part A cannot take the lazy path: the test constructor calls `seekAllScanner`, which always passes `isLazy = false` (`StoreScanner.java:349-355`, `:368-375`). The lazy-seek control is run in **Part B** instead: arm `lazy`, a fresh region with the same 12 files, L = 10,485,760, and a Get that names all 12 qualifiers (`addColumn(f, q00..q11)`), so the production constructor sets `useLazySeek = explicitColumnQuery && lazySeekEnabledGlobally` (`:275-277`) and `seekScanners` takes the `isLazy` branch, which has no size check (`:420-423`). Prediction (from source): every file scanner gets a fake key (`StoreFileScanner.requestSeek`, `:402-427`; the start key is a DeleteFamily cell, no DeleteFamily bloom, then the column seek with fake `FirstOnRowColTS` keys whose timestamps are each file's max), the `KeyValueHeap` really seeks every file whose fake key sorts before the first real cell, i.e. all 12, before the first cell is returned; the `next()` check then throws after the third cell (3s > 10 MiB). So: outcome `RowTooBigException` from `StoreScanner.next`, bytes read and allocation in the k = 12 band of A5. This is the unit tier's check-off control at the same L as the k = 3 arm.
5. Delete `$W/hbase-2.6.7/hbase-server/target/test-data` afterwards.

**B2f. Predictions.** (V = 4,194,304; δ measured, expected 30–40 B; per-file read ≈ V + ~1.1 KiB of block header, checksums and next-header read.)

| L | k (Part A and B) | throws from | Part B bytes read per get | Part B allocated per get |
|---|---|---|---|---|
| 1 | 1 | `seekScanners` | ≈ 1 × 4 MiB | ≈ 4–5 MiB |
| 8,388,608 | 2 | `seekScanners` | ≈ 8 MiB | ≈ 8–9 MiB |
| 8,388,808 | 3 | `seekScanners` | ≈ 12 MiB | ≈ 12–13 MiB |
| 10,485,760 | 3 | `seekScanners` | ≈ 12 MiB | ≈ 12–13 MiB |
| 27,262,976 | 7 | `seekScanners` | ≈ 28 MiB | ≈ 28–30 MiB |
| 50,331,648 | 12 | `next()` | ≈ 48 MiB | ≥ 48 MiB |
| 1,073,741,824 | 12 | none (12 cells returned) | ≈ 48 MiB | 48–100 MiB |

In general: at a throw, S_{k−1} < L ≤ S_k, and bytes read ≈ k·(V + ~1.1 KiB) ± 64 KiB. Bytes read rises in steps of one file per s of L and is independent of L once k = 12.

**A5 (2026-12-09, audit before any reading; replaces the two Part B columns of the table above by frozen bands, k and "throws from" unchanged).** Every copy on the measured path, from source: (1) a region without a RegionServer opens HFiles through `FSDataInputStreamWrapper`, which wraps a non-`HFileSystem` in `new HFileSystem(fs)` with HBase checksums off (`FSDataInputStreamWrapper.java:115-121`), so reads go through Hadoop's `LocalFileSystem` checksum stream: each block pread also reads its `.crc` range (4 B per 512 B, V/128 = 32 KiB per 4 MiB block) and opens a fresh `ChecksumFSInputChecker` (Hadoop 3.4.3); (2) `HFileBlock` allocates the block buffer `onDiskSizeWithHeader + hdrSize` (`HFileBlock.java:1805`); (3) `BlockIOUtils.preadWithExtra` takes `preadWithExtraOnHeap` because the local stream lacks `in:preadbytebuffer` (Hadoop 3.4.3 `RawLocalFileSystem$LocalFSFileInputStream.hasCapability` answers only `iostatistics` and `fs.capability.iocontext.supported`), which allocates a **second** `byte[]` of the same size and copies it (`BlockIOUtils.java:300-334`). So per block read: bytes ≈ V + ~1.1 KiB + V/128 + buffered over-read; heap allocated ≈ 2(V + ~1.1 KiB) + c, where c is the checksum stream's per-pread set-up. The pre-freeze instcheck (V = 1 MiB and 2 MiB, N = 4; not this design's sizes) measured c = 231,850 B and 232,648 B (constant in V) and the bytes-read overhead 20,528 B and 29,236 B per block (≈ 11.8 KiB + V/128). The cell overhead is δ = 30 B by source (KeyValue length V + 26, plus 4) and was 30 in the instcheck. **Frozen unit bands** (V = 4,194,304, N = 12, k = k(L) from the table; the `lazy` arm k = 12):
- U1 (Part A, per L): k exact; the constructor throws `RowTooBigException` from `seekScanners` iff k < 12 (L ≤ 27,262,976), with S_{k−1} < L ≤ S_k; no constructor throw at 50,331,648 and 1,073,741,824; δ ∈ (0, 200) (resolution: exact integers).
- U2 (Part B, per L, median of 5): bytes read ∈ [k·V, k·(V + 64 KiB) + 64 KiB] (allowance: 46 KiB expected per block, plus 18 KiB per block and 64 KiB per get for buffering and unseen per-get reads); allocated ∈ [2k·V, k·(2V + 320 KiB) + 2 MiB] (allowance: ~230 KiB expected per block plus 90 KiB; 2 MiB per get for scanner objects, the exception and JIT/class-loading noise; the instcheck's per-get constant was ~6 KB); outcome `RowTooBigException` from `seekScanners` for k < 12, from `StoreScanner.next` at 50,331,648, and `OK` with 12 cells at 1,073,741,824.
- U3 (Part B `lazy`, L = 10,485,760): outcome `RowTooBigException` from `StoreScanner.next`; bytes read and allocated in the k = 12 bands of U2.
- Validity: every `BSETUP`/get line has 12 store files, memstore 0, no block cache. Recorded only: Part A `next()` outcome, per-rep values, warm-up gets, messages.
- Bands differ between neighbouring k by ≥ V − 128 KiB (bytes) and ≥ 2V − 2.3 MiB (allocation), so k is read without ambiguity.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| k and bytes read match the table; exception from `seekScanners` for L < 12s | Claim confirmed: the line-428 check stops reading further files once Σ peeked ≥ L |
| k = 12 (all scanners sought) for L ≤ 10 MiB, exception only from `next()` | Claim wrong: the seek check does not bind (e.g. lazy/parallel path taken unexpectedly, or matcher not a user matcher) |
| k = 2 at L = 8,388,608 but 3 at 8,388,808 | Confirms `>=` and that δ < 200 B is counted |
| bytes read ≈ 48 MiB at every L although k < 12 in Part A | Part B scanners were not reading on seek (e.g. a cache present); check BLOCKCACHE and store file count before concluding |
| allocated ≫ k·V for thrown cases | Some other allocation dominates (e.g. per-scanner buffers); claim about memory would be weaker than about read bytes |
| store file count ≠ 12 | Run invalid (compaction or failed flush) |
| *(A5/A8, 2026-12-09)* all U1–U3 bands and validity hold | the first row ("Claim confirmed"); Confirmed — caps |
| *(A8)* a throw arm (k < 12) with Part A k = 12, or Part B bytes read ≥ 12·V | the second row ("Claim wrong"); Refuted |
| *(A8)* any other band missed, or a reading NA/malformed | Not confirmed (the claim's readings did not all hold; no row above is matched cleanly) |
| *(A8)* `lazy` arm reads ≈ k(L)·V or throws from `seekScanners` | the lazy path also runs the seek check, contrary to source: Not confirmed (control did not behave) |

**B2h. Controls.** Store file count asserted = 12 and memstore empty before each get (so the memstore scanner peeks null and adds 0). The default-L row (k = 12, full read) is the positive control: the same workload does read 48 MiB when the cap does not bind. The lazy-seek variant shows the throw moves to `next()` when this check is skipped. BLOCKCACHE off and no RS block cache, so every get re-reads. The throw site is identified from the stack and message, not inferred.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, standalone HBase (HMaster with in-process RegionServer and ZooKeeper, one JVM) on the local filesystem. JDK 8 (or 11) to run.
- Build distribution from a copy: `cd $W/hbase-2.6.7 && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; untar `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` into `$HB=$RUN/hbase-2.6.7`.
- `$RUN` = a directory on local disk (e.g. `/mydata/<user>/rowsize`); check `df -h $RUN` ≥ 5 GB free. Data use ≈ 2 × 48 MiB (WAL + HFiles) plus logs.
- `$HB/conf/hbase-env.sh`: `export HBASE_HEAPSIZE=1g`, `export HBASE_LOG_DIR=$RUN/logs`, `export HBASE_PID_DIR=$RUN/pids`, `export HBASE_OPTS="$HBASE_OPTS -Xloggc:$RUN/logs/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"` (JDK 8; on JDK 11 use `-Xlog:gc*:file=$RUN/logs/gc.log:time`).
- `$HB/conf/hbase-site.xml`:
  - `hbase.cluster.distributed` = `false`
  - `hbase.rootdir` = `file://$RUN/hbase`; `hbase.wal.dir` = `file://$RUN/wal`; `hbase.tmp.dir` = `$RUN/tmp`; `hbase.zookeeper.property.dataDir` = `$RUN/zk`
  - `hbase.unsafe.stream.capability.enforce` = `false` (WAL on the local filesystem)
  - `hbase.server.allocator.pool.enabled` = `false` (block reads land on the heap, so heap readings include them)
  - `hbase.hstore.blockingStoreFiles` = `100` (12 files never block flushes)
  - `hbase.storescanner.parallel.seek.enable` = `false` (runs 1–4) / `true` (control run 5; restart)
  - `hbase.table.max.rowsize` is **not** set in site; it is set per column family with `alter` (online).
- Ports (2181, 16000, 16010, 16020, 16030) must be free (`ss -ltn`); if not, move them with `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`.
- Client: a JRuby script `$RUN/rowsize.rb` run with `$HB/bin/hbase shell -n $RUN/rowsize.rb` (uses the Java client API; does not print values). Modes via environment variables:
  **A6 (2026-12-09; runbook only).** As run: the distribution is the node's built `hbase-2.6.7` copied to `$RUN/hbase` (no rebuild); `$RUN` = `/mydata/jingsong-s4-hbase/hbase.table.max.rowsize-seekScanners-maxRowSize-run1`, data in `$RUN/data-run1`; the steps of B3e are scripted in `harness/cluster-run.sh run1`. Heap: `HBASE_HEAPSIZE=4g` (not 1g) so that run 1's C = 8 phase cannot abort the RegionServer before runs 2–5 (the heap is recorded only, A7); the GC log goes in `HBASE_MASTER_OPTS` (`-Xloggc:… -XX:+PrintGCDetails -XX:+PrintGCDateStamps`), not `HBASE_OPTS`, so the client shell JVMs do not overwrite it; with `HBASE_OPTS` unset `bin/hbase` adds CMS on JDK 8. The master starts with `hbase-daemon.sh start master` (what `start-hbase.sh` does in standalone) and is stopped with `hbase-daemon.sh stop master`, waiting for the JVM pid to exit (measure-lib `wait-exit`). `rowsize.rb` is the harness copy: cell count and size come from `CELLS`/`VSIZE` (12 and 4 MiB here), and the `get` mode also prints, per Get outcome, the `StoreScanner` method named first in the server stack trace that the client exception message carries, and a `GETRESULT` line. Each phase starts with one discarded warm-up `get` batch on `st` before the baseline `b` (A7). The store-file count is the number of HFiles under `data/default/rt/*/f/` on disk (exact; JMX `storeFileCount` is cached ~10 s).

```ruby
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Get
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
tn = TableName.valueOf(ENV['TABLE'] || 'rt'); t = conn.getTable(tn); f = Bytes.toBytes('f')
rchar = lambda { File.read("/proc/#{ENV['RSPID']}/io")[/rchar: (\d+)/, 1].to_i }
case ENV['MODE']
when 'load'   # 12 cells of 4 MiB in row r1, one flush each -> 12 HFiles
  v = Java::byte[4 * 1024 * 1024].new
  12.times { |i| p = Put.new(Bytes.toBytes('r1')); p.addColumn(f, Bytes.toBytes('q%02d' % i), v); t.put(p); conn.getAdmin.flush(tn) }
when 'loadsmall'
  p = Put.new(Bytes.toBytes('s1')); p.addColumn(f, Bytes.toBytes('q'), Java::byte[100].new); t.put(p); conn.getAdmin.flush(tn)
when 'get'    # N sequential whole-row Gets, rchar delta of the RS process per Get
  n = (ENV['N'] || '20').to_i; r0 = rchar.call; res = Hash.new(0)
  n.times do
    begin
      r = t.get(Get.new(Bytes.toBytes(ENV['ROW'] || 'r1'))); res["OK cells=#{r.size}"] += 1
    rescue Java::JavaLang::Exception => e
      res["#{e.getClass.getName}: #{e.getMessage.to_s[0, 90]}"] += 1
    end
  end
  puts "rchar_per_get=#{(rchar.call - r0) / n} #{res.inspect}"
when 'conc'   # C threads looping Gets for D seconds
  c = (ENV['C'] || '8').to_i; d = (ENV['D'] || '60').to_i; stop = Time.now + d; cnt = java.util.concurrent.atomic.AtomicLong.new
  (1..c).map { Thread.new { while Time.now < stop; begin; t.get(Get.new(Bytes.toBytes('r1'))); rescue Java::JavaLang::Exception; end; cnt.incrementAndGet; end } }.each(&:join)
  puts "gets=#{cnt.get}"
end
conn.close
exit
```

**B3b. Knobs.** L per CF via `alter 'rt', {NAME => 'f', CONFIGURATION => {'hbase.table.max.rowsize' => '<L>'}}` (online; reopens the region, which rebuilds `ScanInfo`; HFiles stay). Values: `1073741824` (default, cap does not bind), `27262976` (26 MiB, k = 7), `10485760` (10 MiB, k = 3), `1` (k = 1). Control: L = `10485760` with `hbase.storescanner.parallel.seek.enable=true` in `hbase-site.xml` (restart needed; the RS starts the `RS_PARALLEL_SEEK` executor only at startup, `HRegionServer.java:2236-2240`).

**B3c. Workload.** Table `rt`: `create 'rt', {NAME => 'f', BLOCKCACHE => 'false', BLOOMFILTER => 'NONE'}, {COMPACTION_ENABLED => false}` (table attribute parsed at `hbase-shell/src/main/ruby/hbase/admin.rb:1525`); `MODE=load` writes 12 × 4 MiB cells into row `r1` with one flush per cell → 12 HFiles of ≈ 4 MiB (each cell is under `hbase.client.keyvalue.maxsize` / `hbase.server.keyvalue.maxsize` = 10 MiB, `hbase-default.xml:581-592`). Baseline table `st` (same schema), `MODE=loadsmall TABLE=st`. Per L: `MODE=get N=20` sequential whole-row Gets (≈ 20 × up to 48 MiB read, a few seconds), then `MODE=conc C=8 D=60` for the heap reading. Arithmetic: the row is 12 × (4 MiB + δ) ≈ 48 MiB; L = 10 MiB is reached after 3 files, 26 MiB after 7, and 1 GiB never.

**B3d. Observables and instruments.**
- Primary (bytes read into the RS process per Get): `rchar` of `/proc/<HMaster pid>/io`, delta per Get as printed by the script (`RSPID=$(cat $RUN/pids/hbase-*-master.pid)`), minus the per-Get baseline from `TABLE=st ROW=s1`. With BLOCKCACHE off and the allocator pool off, each counted byte goes into a freshly allocated heap block buffer. Get uses pread, which `rchar` counts whatever the page cache holds.
- Store file count: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions'` → `…table_rt_region_…_metric_storeFileCount` (must be 12 before and after each run).
- Exception and throw site: client result string (seek path: "…but row is bigger than that"; `next()` path: "…but the row is bigger than that, the row info: …"); RS log `$RUN/logs/hbase-*-master-*.log` gets a WARN "Max row size allowed" **only** from the `next()` path (`StoreScanner.java:683-688`); the seek path logs nothing.
- Secondary (heap): `jstat -gc <pid> 1000` during the `conc` run (max of `OU` and of `EU+S0U+S1U+OU`); GC log heap-after-GC maxima; any `OutOfMemoryError` / RS abort in the log.
- Not directly observable: per-request pinned bytes at the moment of the throw (inferred from read bytes and heap).
- **A7 (2026-12-09, audit before any reading).** Added instrument, because `rchar` is a proxy for the memory claim: **RegionServer heap allocated per Get**, `harness/ThreadAlloc.java` (attach + `com.sun.management.ThreadMXBean.getThreadAllocatedBytes` per thread; own helper because measure-lib's `jmx` reads attributes, not operations), snapshot before and after each `get` batch, summed over the RS RPC handler threads (`RpcServer.*handler=…port=16020`) and the `RS_PARALLEL_SEEK` executor threads, per-thread deltas, divided by n = 20, minus the same quantity for the `st` baseline of the same phase (exact per thread on JDK 8; the baseline carries ≤ ~160 KB per Get of noise in the instcheck, hence the 512 KiB allowance below). Copies on the RS path, from source: the RS opens HFiles through `HFileSystem` whose no-checksum filesystem returns the raw local stream (`HFileSystem.java:109-110`; Hadoop 3.4.3 `ChecksumFileSystem.open` returns `getRawFileSystem().open` when verification is off), so no `.crc` reads; HBase checksums are verified in place; the block is still read through `preadWithExtraOnHeap` (temp `byte[]` + block buffer, A5), so **2 heap copies per block**; a Get that returns cells also encodes them into a heap cell block on the handler thread (allocator pool off). Bytes per block read ≈ V + 30 + 2·33 + V/16 KiB·4 ≈ V + 1.1 KiB. RS log WARN and `rchar` as filed. **Frozen cluster bands** (V = 4,194,304, N = 12; k(L) with δ = 30: 26 MiB → 7, 10 MiB → 3, 1 → 1; run 5 k = 12; `b` = baseline of the same phase):
  - C1 `rchar` per Get − b ∈ [k·V − 256 KiB, k·(V + 8 KiB) + 1 MiB] (allowance: background reads of the in-process master/ZooKeeper during the 20 Gets, ≤ 20 MiB per batch).
  - C2 client result over the 20 Gets: run 1 all `OK cells=12`; runs 2–4 all `RowTooBigException` with `seekScanners` as the first `StoreScanner` frame; run 5 all `RowTooBigException` with `next`; no other outcome.
  - C3 RS-log lines `WARN … Max row size allowed` written during the `get` batch: 0 in runs 1–4; ≥ 1 in run 5.
  - C4 RS allocation per Get − baseline: runs 2–4 and run 5 ∈ [2k·V − 512 KiB, 2k·(V + 16 KiB) + 2 MiB]; run 1 ≥ 2N·V − 512 KiB (no upper bound: it adds the cell block and response, not needed by the claim).
  - Validity: HFile count = 12 before and after every `get` and `conc` phase; the RS JVM alive after every arm (same pid within a phase); 20 Gets per batch; no `OutOfMemoryError` / `ABORTING region server` in the RS logs; run 1 `rchar` ≥ N·V − 256 KiB (else blocks came from a cache: invalid); run 5: `RS_PARALLEL_SEEK` threads present (else the control did not run).
  - **Recorded only** (not verdict evidence; replaces the heap column of B3f and the two heap rows of B3g): `jstat -gc` maxima during `conc`, the GC log, `conc` Get counts, WARN lines during `conc`, `alter`/`describe` output.

**B3e. Procedure.**
1. Build and untar (B3a); write the config files and `rowsize.rb`; `ss -ltn` to check ports; `df -h $RUN`.
2. `$HB/bin/start-hbase.sh`; wait until `jps` shows `HMaster` and `http://localhost:16010` answers.
3. `echo "create 'rt', {NAME => 'f', BLOCKCACHE => 'false', BLOOMFILTER => 'NONE'}, {COMPACTION_ENABLED => false}; create 'st', {NAME => 'f', BLOCKCACHE => 'false'}" | $HB/bin/hbase shell -n`.
4. `MODE=load $HB/bin/hbase shell -n $RUN/rowsize.rb`; `MODE=loadsmall TABLE=st $HB/bin/hbase shell -n $RUN/rowsize.rb`. Check storeFileCount = 12 for `rt`.
5. Baseline: `RSPID=… MODE=get TABLE=st ROW=s1 N=20 $HB/bin/hbase shell -n $RUN/rowsize.rb` → b.
6. For L in `1073741824 27262976 10485760 1`: `echo "alter 'rt', {NAME => 'f', CONFIGURATION => {'hbase.table.max.rowsize' => '$L'}}" | $HB/bin/hbase shell -n`; wait for the alter to finish (`is_enabled 'rt'`, region online in the master UI); check storeFileCount = 12; run `MODE=get N=20`; record `rchar_per_get − b` and the result counts; then start `jstat -gc $RSPID 1000 > $RUN/jstat-$L.txt &`, run `MODE=conc C=8 D=60`, stop jstat; grep the RS log for "Max row size allowed" since the last mark.
7. Control: `stop-hbase.sh`; set `hbase.storescanner.parallel.seek.enable=true`; `start-hbase.sh`; alter L = `10485760`; check storeFileCount = 12 (≥ 2 files needed for parallel seek); repeat step 6's `get` and `conc` measurements.
8. `$HB/bin/stop-hbase.sh`; `jps` must show no `HMaster`/`HRegionServer`/`HQuorumPeer`; `kill` any leftover by pid.

**B3f. Predictions.** (per-Get values are after baseline subtraction; s ≈ 4 MiB)

| Run | L | parallel seek | rchar per Get | client result | RS log WARN | heap under C = 8 |
|---|---|---|---|---|---|---|
| 1 | 1 GiB | off | ≈ 48 MiB (12 files) | OK cells=12 | none | highest of runs 1–4; ≥ ~8 × 48 MiB of block buffers plus responses live at once (may approach the 1 GiB heap, long GCs; an OOM here does not contradict the claim) |
| 2 | 26 MiB | off | ≈ 28 MiB (7 files) | RowTooBigException, seek message | none | < run 1 |
| 3 | 10 MiB | off | ≈ 12 MiB (3 files) | RowTooBigException, seek message | none | < run 2; old-gen peak ≲ a few hundred MiB |
| 4 | 1 | off | ≈ 4 MiB (1 file) | RowTooBigException, seek message | none | lowest |
| 5 (control) | 10 MiB | **on** | ≈ 48 MiB (all 12 files) | RowTooBigException, **next()** message ("the row info") | WARN per Get | ≈ run 1 level, well above run 3 |

Relations that must hold: rchar(run 4) < rchar(run 3) < rchar(run 2) < rchar(run 1); rchar(run 3)/rchar(run 1) ≈ 3/12; rchar(run 5) ≈ rchar(run 1) ≈ 4 × rchar(run 3). Tolerance: ±5 % plus the baseline noise b.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Runs 1–4 rchar ≈ 48 / 28 / 12 / 4 MiB, seek-path exception, no WARN | Claim confirmed: the line-428 check bounds the data read (and pinned) by the seek to about L + one cell |
| Runs 2–4 rchar ≈ 48 MiB (all files read) with exception | Claim wrong: the seek check does not bind; reading continues to all files and only `next()` stops the row |
| Runs 2–4 throw with the `next()` message and a WARN | Seek check not reached (lazy or parallel path in use); check the config and the Get (no explicit columns) |
| Run 5 rchar ≈ run 3 | Parallel-seek bypass not active (only 1 file, or executor not started): the control did not run, so the comparison is inconclusive |
| Run 1 rchar ≪ 48 MiB | Blocks served from a cache, or files compacted: run invalid |
| Heap under C = 8 ordered run 1 ≈ run 5 > run 2 > run 3 > run 4 | Pinned memory follows L, consistent with the read bytes |
| Heap flat across runs while rchar follows L | Block buffers are short-lived compared with other heap use; the read-bytes result still stands, the heap reading is inconclusive |
| *(A7/A8, 2026-12-09)* C1–C4 and validity hold | the first row ("Claim confirmed"); Confirmed — caps (the B3f relations follow from the bands) |
| *(A8)* a run 2–4 `rchar` − b ≥ N·V − 256 KiB | the second row ("Claim wrong"); Refuted |
| *(A8)* run 5 has no `RS_PARALLEL_SEEK` thread, or run 5 `rchar` in the k = 3 band | the "Run 5 rchar ≈ run 3" row: control did not run; Not confirmed |
| *(A8)* any validity check fails | Invalid run |
| *(A8)* any other band missed, or a reading NA | Not confirmed |

**B3h. Controls.** Baseline small-row Get removes RPC and background reads from rchar. Store file count = 12 checked before and after every run (`COMPACTION_ENABLED => false`, `blockingStoreFiles = 100`). BLOCKCACHE off on the CF and the allocator pool off, so each Get reads its blocks into new heap buffers and none comes from cache. Run 1 is the positive control (the same workload reads all 48 MiB when the cap does not bind). Run 5 is the check-off control at the same L: same exception class, but all files read, isolating the line-428 check from the `next()` check. The throw site is told apart by message text and RS log WARN. The same region and HFiles are used for every L (alter only reopens).

**A8 (2026-12-09, stage-4 audit).** The rows marked *(A8)* in B2g and B3g map the frozen bands of A5 and A7 to verdicts; they add no claim. The analysis scripts `harness/analyze_unit.py` and `harness/analyze_cluster.py` implement exactly those bands and rows and are frozen with this file (sha256 in the results file, tested on known-answer inputs for every verdict branch and end to end on the pre-freeze instcheck output). Run 1 of B3 keeps the B3e order (L = 1 GiB, 26 MiB, 10 MiB, 1; then run 5 after a restart with parallel seek on), with n = 20 Gets per `get` batch and C = 8, D = 60 s for `conc`.

**B4. Risks and cleanup.**
- Disk: < 500 MB under `$RUN` (WAL, HFiles, logs); `$W` build tree ≈ 10 GB (Maven repo in `~/.m2` too). Never on shared storage; never in the shared source tree.
- Memory: the RS heap is 1 GiB; run 1 under C = 8 may push it hard (risk of RS abort). That is acceptable for this host-local daemon; reduce C to 4 if the host has under 4 GB free. The client shell JVM adds about 0.5 GiB.
- Ports: 2181, 16000, 16010, 16020, 16030; check free first, move if needed.
- Cleanup: `$HB/bin/stop-hbase.sh`; `jps` shows no HBase process (kill leftovers by pid from `$RUN/pids`); kill background `jstat`; `rm -rf $RUN/hbase $RUN/wal $RUN/zk $RUN/tmp` after copying logs/readings; unit tier: `rm -rf $W/hbase-2.6.7/hbase-server/target/test-data`; check `ps -ef | grep surefire` shows no forked test JVM.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java (lines 80-130, 160-470, 590-720, 1040-1070, 1150-1175, 1211-1245)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (440-456)
- hbase-common/src/main/resources/hbase-default.xml (hbase.table.max.rowsize, *.keyvalue.maxsize, hbase.hstore.blockingStoreFiles)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScanInfo.java (60-140)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (240-290, 400-401, 960-1100, 1712-1735, 2190-2225)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java (173-179)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionScannerImpl.java (173)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServicesForStores.java (71-84)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (837-840)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (2236-2240)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/querymatcher/UserScanQueryMatcher.java (110-111)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/querymatcher/CompactionScanQueryMatcher.java (68-69)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RowTooBigException.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RowTooBigException.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/PrivateCellUtil.java (2749-2761)
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java (69-90, 180-215)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java (147-148)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/CollectionBackedScanner.java (34-100)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MobStoreScanner.java (class declaration)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRowTooBig.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestStoreScanner.java (75-80)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/KeyValueScanFixture.java
- hbase-server/pom.xml (junit-jupiter dependencies)
- hbase-shell/src/main/ruby/hbase/admin.rb (1525)
- https://issues.apache.org/jira/browse/HBASE-10925

## D. Stage-4 feedback

- **2026-12-10, stage 4 run 1 (node `pc72`)** — results: [`../../../stage4-runtime-verification/jingsong/results/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous.md). Audit amendments A1–A8 (2026-12-09, all before any reading); frozen sha256 `b1a35b73dd240be66232ee5084c839778b372165df3d0630f8101bd225dead1f`. **Unit: Confirmed — caps** (B2g row 1; k = 1, 2, 3, 3, 7, 12, 12 for the seven L; lazy explicit-column control read all 12 files and threw from `next()`). **Cluster: Confirmed — caps** (B3g row 1; RS bytes read per Get 50.3 / 29.4 / 12.6 / 4.2 MB and heap allocated 231 / 58.8 / 25.2 / 8.4 MB for L = 1 GiB / 26 MiB / 10 MiB / 1; parallel-seek control read 50.3 MB and threw from `next()` with a WARN). Effect: caps only on some paths (bypass: explicit-column Gets at default settings and parallel seek). **Outcome class: true positive.** Notes for stage 3: the filed allocation prediction (≈ k·V) missed a second heap copy per block (`BlockIOUtils.preadWithExtraOnHeap` on the local filesystem; A5); Part A's lazy control could not run through the test constructor (A3) and its `next()` NPEs with `store == null` (A2).
