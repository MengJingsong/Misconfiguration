# hbase.regionserver.hlog.splitlog.buffersize — verification solution  <!-- file: cases/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BoundedEntryBuffers.java:38`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedEntryBuffers.java#L38) — `if (totalBuffered < maxHeapUsage) { return null; }` in `BoundedEntryBuffers.getChunkToWrite()`. The paired blocking check that holds the upper bound is [`EntryBuffers.java:83`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L83) in `appendEntry` (see A3). The file is named after the given check (`getChunkToWrite`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. In bounded mode (`hbase.split.writer.creation.bounded=true` or `hbase.wal.split.to.hfile=true`), each WAL-split task keeps the accounted heap of buffered WAL edits inside `[maxHeapUsage, maxHeapUsage + one entry]` once the WAL holds more than `maxHeapUsage`. The reader blocks above the limit (EntryBuffers:83). The target check stops writers from draining until the limit is reached (BoundedEntryBuffers:38). So the buffered heap rises to the configured value and stops there. Caveats: the limit applies per split task, it counts only the edits' `heapSize()`, and the target line does not run in the default (unbounded) mode. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.hlog.splitlog.buffersize`.
- **Kind:** configuration key.
- **Declaration:** first declared as `WALSplitter.SPLIT_WAL_BUFFER_SIZE` at [`WALSplitter.java:128`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java#L128).
- **`hbase-default.xml` entry:** none. `grep` of `hbase-common/src/main/resources/hbase-default.xml` finds no entry, so the only default is the Java literal.
- **Unit:** bytes.
- **Default:** 128 MiB (`134217728`), from `this.conf.getLong(SPLIT_WAL_BUFFER_SIZE, 128 * 1024 * 1024)` at `WALSplitter.java:162`.
  - The value goes through `Configuration.getLong`, so it must be a plain integer byte count, with no `m`/`g` suffix.
- **Flow:** `WALSplitter.bufferSize` → `new BoundedEntryBuffers(controller, this.bufferSize)` (`WALSplitter.java:262` for split-to-HFile, `:266` for bounded recovered-edits) → `EntryBuffers.maxHeapUsage` (`EntryBuffers.java:56,60`).
- **Who reads it:** the process that runs the split, which is normally a **RegionServer**. In 2.6 the default is procedure-based splitting (`hbase.split.wal.zk.coordinated` default `false`, `HConstants.java:1540,1546`). The master's `SplitWALManager` dispatches a `SplitWALCallable` to an RS. That RS calls `SplitLogWorker.splitLog(walPath, null, rs.getConfiguration(), …)` (`SplitWALCallable.java:86`) → `WALSplitter.splitLogFile` (`SplitLogWorker.java:108`, `WALSplitter.java:189`).
  - A new `WALSplitter` is built per WAL file, and it reads the key from the RS configuration each time.
  - The offline tool `AbstractFSWAL --split <dir>` (`AbstractFSWAL.java:1402,1424-1446`) also reaches it via `WALSplitter.split`.
- **How to set it:** in `hbase-site.xml` of the RS that splits. Restarting that RS applies it.
  - It is probably also settable online with `update_config '<rs servername>'`: `HRegionServer.updateConfiguration` reloads the shared `conf` object from disk (`HRegionServer.java:3948-3954`), and the next split's `WALSplitter` reads it again. This is inferred, not used below.
- **Mode keys that decide whether the target line runs** (named, not tuned):
  - `hbase.split.writer.creation.bounded` (`WALSplitter.java:126`, read at `:161`, default `false`)
  - `hbase.wal.split.to.hfile` (`WALSplitter.java:117-118`, read at `:164`, default `false`)
  - With both false, `WALSplitter.java:270` builds a plain `EntryBuffers` with the same `maxHeapUsage`. The upper bound (EntryBuffers:83) still applies, but the target line is not executed.
- **Related key:** `hbase.regionserver.wal.max.splitters` (`HConstants.java:1548,1550`, default 2) sets how many split tasks one RS may run at once (`SplitWALManager.java:79`, `HRegionServer.java:2243`). Each task has its own `BoundedEntryBuffers`.

**A2. What it caps.**
- **Resource:** RegionServer JVM heap, specifically the WAL entries read from a WAL file being split, grouped per region and waiting to be written to `recovered.edits` (or recovered HFiles).
- **Compared quantity:** `EntryBuffers.totalBuffered` (`EntryBuffers.java:55`). This is the sum, over appended entries not yet released by `doneWriting`, of `entry.getEdit().heapSize() + ClassSize.align(2 * ClassSize.REFERENCE)` (`EntryBuffers.java:167`).
  - `WALEdit.heapSize()` = `ClassSize.ARRAYLIST` + Σ `cell.heapSize()` (`WALEdit.java:288-294`).
  - A cell decoded from a WAL (`KeyValueCodecWithTags.KeyValueDecoder` → `KeyValueUtil.createKeyValueFromInputStream`, `WALCellCodec.java:405-408`) owns its own `byte[]` at offset 0. So `KeyValue.heapSize()` counts the object plus the whole array (`KeyValue.java:2235-2247`).
- **Not counted:** the per-entry `WALKeyImpl`, the `Entry` and `WALEdit` object shells, and the `ArrayList` slot array.
- **Scope:** one split task (one WAL file).

**A3. Mechanism.**
1. **Reader (the split thread).** `WALSplitter.splitWAL` (`WALSplitter.java:280`) builds the buffers and sink (`createOutputSinkAndEntryBuffers`, `:259-275`). It starts `numWriterThreads` writers (`hbase.regionserver.hlog.splitlog.writer.threads`, default 3, `:163`; `OutputSink.startWriterThreads`, `OutputSink.java:99-105`). It then loops over the WAL entries, skipping already-flushed edits, and calls `entryBuffers.appendEntry(entry)` (`WALSplitter.java:372`).
2. **`appendEntry`** (`EntryBuffers.java:67-90`):
   - adds the entry to the per-region `RegionEntryBuffer` (`:71-78`);
   - under `controller.dataAvailable`, does `totalBuffered += incrHeap` (`:82`);
   - then **`while (totalBuffered > maxHeapUsage && controller.thrown.get() == null) wait(2000)`** ([`EntryBuffers.java:83`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L83)), logging `Used {} bytes of buffered edits, waiting for IO threads` at DEBUG (`:84`).
   - The reader adds one entry and only then blocks, and only the reader increments. So `totalBuffered ≤ maxHeapUsage + e_max`, where `e_max` is the largest single entry's `incrHeap`.
3. **Writers** (`OutputSink.WriterThread.doRun`, `OutputSink.java:222-250`) loop on `entryBuffers.getChunkToWrite()`. In bounded mode this is the target check:
   - **[`BoundedEntryBuffers.java:38`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedEntryBuffers.java#L38) `if (totalBuffered < maxHeapUsage) return null;`**
   - **Below the limit:** the writer gets `null` and waits 500 ms on `dataAvailable` (`OutputSink.java:226-240`). Nothing is drained.
   - **At or above the limit:** `super.getChunkToWrite()` (`EntryBuffers.java:93-111`) removes the **largest** region buffer not already being written and hands it over. The writer appends it with a fresh writer that is closed immediately (`BoundedRecoveredEditsOutputSink.append`, `BoundedRecoveredEditsOutputSink.java:58-80`; or `BoundedRecoveredHFilesOutputSink.append`, `:77-125`). Then `doneWriting` subtracts the buffer's heap and notifies the reader (`EntryBuffers.java:113-125`).
   - A taken chunk stays in `totalBuffered` until `doneWriting`, so heap that is in flight in a writer is counted.
   - While `totalBuffered ≥ maxHeapUsage` (it is not decremented until a write completes), up to all 3 writers can each take a chunk.
4. **Net effect in bounded mode:** while the WAL still has data, `totalBuffered` is pushed up to `maxHeapUsage` (writers idle below it) and held at most one entry above it (reader blocks above it). The buffered heap therefore follows the key from both sides.
   - **If the WAL file's total edit heap C is less than `maxHeapUsage`:** the writers never drain during the read. All of C stays in heap until `OutputSink.close()` (`WALSplitter.java:416`) → `writeRemainingEntryBuffers` (`BoundedRecoveredEditsOutputSink.java:97-123`) writes all remaining buffers on the close pool.
5. **Bypass and overshoot paths:**
   - (a) Overshoot of one entry (`e_max`). A WAL entry is one mini-batch per region, so with client-side batching `e_max` can reach MBs.
   - (b) Overhead per entry that is not counted (A2). For small cells the real heap is a multiple of `totalBuffered`.
   - (c) The limit is per task. With `hbase.regionserver.wal.max.splitters` = 2 (default), an RS can hold about 2 × limit, plus a meta-WAL task.
   - (d) When a writer thread fails, `controller.thrown` is set and the reader stops waiting (`EntryBuffers.java:83`), but `checkForErrors` then throws (`:89`).
   - (e) Writer-side allocations: the HDFS output stream for recovered edits; for split-to-HFile, a `CellSet` per family plus the HFile writer blocks (`BoundedRecoveredHFilesOutputSink.java:78-99`).
   - (f) Default mode (both mode keys false) uses plain `EntryBuffers`: the same upper bound, but writers take any non-empty buffer, so usage normally stays well below the limit.

**A4. Other consumers.** On the splitting RS:
- memstores of regions it already hosts or opens after the split (replaying `recovered.edits` into the memstore on region open is not limited by this key);
- block cache;
- RPC buffers and call queues;
- the WAL reader's stream buffers;
- the per-writer HDFS `DFSOutputStream` packet queues;
- other concurrent split tasks, each with its own limit;
- region-open work after the split completes.

**A5. Evidence beyond the source.**
- In-tree tests:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplit.java:1040-1150`: `doTestThreading` sets `hbase.regionserver.hlog.splitlog.buffersize` and uses a mock reader and a slow writer. `testThreadingSlowWriterSmallBuffer` is skipped for the bounded subclass, because "the logic of this test has conflict with the limit writers split logic".
  - `TestWALSplitBoundedLogWriterCreation.java`: re-runs `TestWALSplit` with `hbase.split.writer.creation.bounded=true`.
- No external document was relied on. The key is absent from `hbase-default.xml`, and this source copy has no reference-guide sources (`src/main/asciidoc` absent).

## B. Verification solution

**B1. Claim under test.** In bounded split mode, the heap held by one WAL-split task follows `hbase.regionserver.hlog.splitlog.buffersize`:
- **Accounted heap.** When the WAL file holds more edit heap than the limit, peak `totalBuffered` lies in `[limit, limit + one entry]`. When it holds less, peak `totalBuffered` equals the file's whole edit heap C.
- **Live heap.** On a real RegionServer, the live heap of buffered WAL cells during the split rises roughly 1:1 with `min(limit, C)`.

The claim is wrong if the peak does not scale with the limit, or if it exceeds the limit by clearly more than one entry plus the per-entry overhead that is not counted.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk first and build only there:
  - `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, where `$WORK` is a local-disk directory with ≥ 20 GB free.
  - `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestBoundedEntryBuffersCap.java`.
  - Package `org.apache.hadoop.hbase.wal`, so it can reach the package-private `getChunkToWrite`, `totalBuffered`, `WALSplitter(...)`, `splitWAL`, and `outputSink`.
  - JUnit 5 with `@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)`, as in `TestWALSplit.java:114-116`.
- Run it with `mvn -pl hbase-server test -Dtest=TestBoundedEntryBuffersCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`.
- JVM: the module's surefire defaults. The largest data set (≈ 75 MB) fits in them.
- Add `org.apache.hadoop.hbase.wal.EntryBuffers` at DEBUG in `hbase-server/src/test/resources/log4j2.properties` of the copy (`logger.eb.name=org.apache.hadoop.hbase.wal.EntryBuffers`, `logger.eb.level=DEBUG`) to also capture the `Used N bytes…` lines.
- **A1 (stage-4 audit, 2026-12-10; runbook, B2a/B2d/B2e).** Build and run: no `mvn install` from the case copy (it would overwrite the shared `~/.m2`); the per-case copy `/mydata/jingsong-s4-hbase/<stem>-run1/src` resolves the other modules as `2.6.7` from `~/.m2`, so the step is `mvn -B -pl hbase-server test -Dtest=TestBoundedEntryBuffersCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Denforcer.skip=true` (the enforcer's banned-imports rule rejects the test's direct log4j import). `hbase-server` has no `src/test/resources/log4j2.properties` (HBase's test log config already sets `org.apache.hadoop.hbase` to DEBUG), so instead of editing a file the test attaches a log4j appender to the `EntryBuffers` logger that records the exact long parameter of every `Used {} bytes of buffered edits` event. **maxTB** := max(sampler reading, every logged `Used N`). In `realSplit` the sampler reads `totalBuffered` under `controller.dataAvailable` obtained by reflection (`EntryBuffers.controller`). Each test runs one discarded warm-up arm first (mechanism: bounded 1 MiB, 0 ms; realSplit: 256 MiB). `realSplit` uses a 1-DataNode MiniDFSCluster, the WAL provider `filesystem` (as `TestWALSplit`), 10 regions `r0..r9`, sequence ids `i+1`, and syncs every 4,096 entries. Harness: `harness/TestBoundedEntryBuffersCap.java`, `run-unit.sh`, `check-unit.py`.

**B2b. Knobs.**
- `maxHeapUsage` (the key's value):
  - 1 MiB, 8 MiB and 32 MiB: all below the data set C ≈ 72 MiB, spanning ×32.
  - 256 MiB: control, above C, so the limit never binds.
- Mechanism test: set through the constructor `new BoundedEntryBuffers(controller, cap)`. Real-split test: set through `conf.setLong(WALSplitter.SPLIT_WAL_BUFFER_SIZE, cap)` with `conf.setBoolean(WALSplitter.SPLIT_WRITER_CREATION_BOUNDED, true)`.
- Secondary knobs:
  - buffer class: `BoundedEntryBuffers` vs plain `EntryBuffers`, to isolate the target check;
  - writer delay per chunk: 0 ms vs 2 ms.

**B2c. Workload.**
- M = 65,536 entries, each one `KeyValue`:
  - row `Bytes.toBytes(i)` (4 B), family `f`, qualifier `q`, value 1,000 B;
  - KeyValue length = 8 + (2+4+1+1+1+8+1) + 1000 = 1,026 B;
  - regions `r0..r9` round-robin, table `t`;
  - `new WALKeyImpl(region, TableName.valueOf("t"), seq=i, now, HConstants.DEFAULT_CLUSTER_ID)`.
- Per-entry accounted heap e = `edit.heapSize() + ClassSize.align(2*ClassSize.REFERENCE)` ≈ 1.1 KB. The test computes and prints the exact e.
- C = M·e ≈ 72 MiB, which is > 32 MiB, so caps of 1, 8 and 32 MiB are reached and passed. The 256 MiB cap is not reached.

**B2d. Observables and instruments.**
- **`maxTB`:** the maximum of `totalBuffered`. A sampler thread reads it every 100 µs under `synchronized (controller.dataAvailable)`, the lock under which it is written. A sample above the limit lasts until a writer finishes a chunk, so the sampler catches it. The exact peak at blocking is also printed by the DEBUG line `Used N bytes of buffered edits`.
- **`chunksBeforeEnd`:** number of chunks written while the reader is still appending.
- **`tbAtTake`:** `totalBuffered` read at the start of each `append()` in the stub sink. This is an approximation, because other writers may already have decremented it.
- **`C`:** the exact sum of e over all entries.
- Not observable in this tier: real heap per object (the unit tier measures the accounted operand only), and HDFS write cost.

**B2e. Procedure.**
1. **Test `mechanism(boolean bounded, long cap, long delayMs)`**, run for every cap × {bounded, plain} × {0, 2 ms}:
   1. `PipelineController ctl = new WALSplitter.PipelineController(); EntryBuffers eb = bounded ? new BoundedEntryBuffers(ctl, cap) : new EntryBuffers(ctl, cap);`
   2. Build a stub sink: `OutputSink sink = new OutputSink(ctl, eb, 3) {...}`.
      - `append(buf)` records `eb.totalBuffered` and `buf.heapSize()`, then sleeps `delayMs`.
      - `close()` calls `finishWriterThreads(false)` and returns an empty list.
      - The remaining abstract methods are trivial: `getNumOpenWriters`→0, `getOutputCounts`→empty map, `getNumberOfRecoveredRegions`→0, `keepRegionEvent`→false.
   3. `sink.startWriterThreads()`. This uses the real `WriterThread` loop and so the real `getChunkToWrite`.
   4. Start the sampler.
   5. The producer loop appends M entries via `eb.appendEntry(entry)`. Set the flag `readDone` after the last one.
   6. `sink.close()`; stop the sampler; `sink.closeThreadPool.shutdownNow()`.
   7. Print `cap, bounded, delayMs, e, C, maxTB, chunksBeforeEnd, min/median(tbAtTake)`.
   8. Assert `maxTB <= cap + e` for all caps. For bounded with cap < C, also assert `maxTB >= cap`.
2. **Test `realSplit(long cap)`**, for each cap:
   1. Start a MiniDFSCluster (`TEST_UTIL.startMiniDFSCluster(1)`), as in `TestWALSplit.java:154-170`.
   2. Write one WAL with `wals.createWALWriter(fs, walPath)` containing the same M entries.
   3. Create the 10 region directories `CommonFSUtils.getRegionDir(rootDir, t, rI)`. Without them the entries are skipped (`WALSplitter.java:327-339`).
   4. Configure the cap and bounded mode as in B2b.
   5. `WALSplitter s = new WALSplitter(wals, conf, walRootDir, fs, rootDir, fs)`.
   6. Start a sampler that, through reflection on the private field `WALSplitter.entryBuffers`, polls until the field is non-null and then samples its `totalBuffered`.
   7. `s.splitWAL(fs.getFileStatus(walPath), null)`.
   8. Assert that `s.outputSink.getOutputCounts()` sums to M, then print `maxTB`.
3. Collect the surefire output (`hbase-server/target/surefire-reports/*TestBoundedEntryBuffersCap*-output.txt`).

**B2f. Predictions** (e ≈ 1.1 KB, C ≈ 72 MiB):

| cap | bounded (0 or 2 ms) maxTB | bounded chunksBeforeEnd | plain, 0 ms maxTB | plain, 2 ms maxTB |
|---|---|---|---|---|
| 1 MiB | ∈ [1 MiB, 1 MiB + e] | > 0 | ≤ 1 MiB + e, typically ≪ 1 MiB | ∈ [≈1 MiB, 1 MiB + e] |
| 8 MiB | ∈ [8 MiB, 8 MiB + e] | > 0 | ≤ 8 MiB + e, ≪ 8 MiB | ∈ [≈8 MiB, 8 MiB + e] |
| 32 MiB | ∈ [32 MiB, 32 MiB + e] | > 0 | ≤ 32 MiB + e, ≪ 32 MiB | ∈ [≈32 MiB, 32 MiB + e] |
| 256 MiB (control) | = C exactly (≈ 72 MiB) | 0 | ≪ C | well below 256 MiB |

- Bounded `tbAtTake` is ≥ about cap − (2 chunks) for most takes.
- In bounded mode, `maxTB` against cap has slope 1 (within e) for cap < C.
- `realSplit` gives the same `maxTB` ranges as the bounded row.
- **A2 (stage-4 audit, 2026-12-10; B2f bands frozen).** e is exactly **1,128 B** (`WALEdit.heapSize()` = 40 + 1,072 for the 1,026-B KeyValue, + 16), so C = 65,536 × 1,128 = **73,924,608 B** (70.5 MiB; > 32 MiB, < 256 MiB). Frozen bands, checked by `check-unit.py` (resolution 1 B: both readings are the exact long):
  - **U1** bounded mechanism, cap ∈ {1, 8, 32} MiB, delay ∈ {0, 2} ms: cap ≤ maxTB ≤ cap + e, and chunksBeforeEnd > 0.
  - **U2** bounded mechanism, cap 256 MiB, both delays: maxTB = C exactly, chunksBeforeEnd = 0 and no `Used` event (direct evidence that the target check returned null throughout: the reader's `notifyAll` after every append wakes the writers, and none got a chunk below the limit).
  - **U3** realSplit, cap ∈ {1, 8, 32} MiB: cap ≤ maxTB ≤ cap + e, and the output counts sum to M.
  - **U4** realSplit, 256 MiB: maxTB = C exactly, no `Used` event, output counts = M.
  - **U0** validity: every arm present once, e uniform, C = M·e, realSplit corrupt=false finished=true with `BoundedEntryBuffers`.
  - The plain-`EntryBuffers` columns of the table above and the `tbAtTake` line are expectations, **recorded only** (no band): they are contrasts, and B2g already reads "plain 0 ms ≈ cap" as not refuting B1.
  - Verdict mapping: all of U0–U4 pass → B2g row 1; maxTB > cap + e → row 2; maxTB < cap/2 → row 3; U2 chunksBeforeEnd > 0 → row 5; any other failure → Not confirmed.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Bounded: `maxTB ∈ [cap, cap+e]` for 1, 8 and 32 MiB, and `= C` for 256 MiB | Claim confirmed at the operand: the key sets the buffered amount. |
| Bounded: `maxTB > cap + e` for any cap | Claim wrong: the check does not hold the bound, for example because a second producer path or lost accounting exists. |
| Bounded: `maxTB` well below cap (for example < cap/2) with cap < C | Wrong mechanism as traced: writers drain before the limit, so the target check is not the gate. |
| Bounded: `maxTB` flat across caps | Claim wrong: usage does not follow the key. |
| Bounded 256 MiB: `chunksBeforeEnd > 0` | Target check not reached as traced. |
| Plain 0 ms: `maxTB ≈ cap` | Writers are slower than the reader even with no delay. This does not refute B1 but weakens the contrast; check it in the cluster tier. |
| `realSplit` disagrees with `mechanism` | The split path differs from the direct path (for example, entries skipped). Check the output counts. |

**B2h. Controls.**
- The 256 MiB cap (limit not reached) shows that `maxTB` tracks C when the limit does not bind.
- Plain `EntryBuffers` with 0 ms isolates the effect of the target line: same upper bound, no fill-to-limit.
- The output count = M check rules out skipped entries in `realSplit`.
- Printing the exact e rules out an arithmetic error.
- The 2 ms delay variant shows that the bound holds when writers are the bottleneck.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB free RAM and ≥ 20 GB free local disk at `$WORK`. JDK 8.
- **HBase distribution** from the local copy:
  - `cd $WORK/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK`, giving `$HB=$WORK/hbase-2.6.7`.
- **HDFS:** Apache Hadoop 3.4.3 (the pom's `hadoop-three.version`, `pom.xml:551`) binary tarball from `archive.apache.org`, unpacked to `$HD=$WORK/hadoop-3.4.3`. Pseudo-distributed.
- **A3 (stage-4 audit, 2026-12-10; B3a, runbook).** HDFS is **not** used: `hbase.rootdir=file://$R/data/hbase` on the node's local disk, as every HBase stage-4 run on these nodes (environment.md §4: HDFS for HBase is "not tried" there, and the Hadoop build on the node belongs to other work). Why the claim is unaffected: the measured path (WAL reader → `EntryBuffers` → recovered-edits writers) is the same `WALSplitter` code on any `FileSystem`; `kill -9` ends only the RS process, so WAL bytes already written to the OS (the async WAL's `hflush` on a local stream flushes to the OS) survive in the page cache; local FS has no lease, so lease recovery is skipped (not on the measured path). Whether all edits survived is checked by validity band V (A7). The WAL provider the RS uses is recorded (pre-freeze check: `AsyncFSWALProvider`).
  - `core-site.xml`: `fs.defaultFS=hdfs://localhost:8020`, `hadoop.tmp.dir=$WORK/hadoop-tmp`.
  - `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$WORK/dfs/name`, `dfs.datanode.data.dir=$WORK/dfs/data`.
  - `hadoop-env.sh`: `HADOOP_LOG_DIR=$WORK/logs/hadoop`, `HADOOP_PID_DIR=$WORK/pids`.
  - `hdfs namenode -format`, then `hdfs --daemon start namenode` and `hdfs --daemon start datanode`.
  - HDFS is used rather than the local filesystem so that hflushed WAL data survives `kill -9` and lease recovery is the normal one.
- **Daemons:** HBase-managed ZooKeeper, HMaster, and one RegionServer on `localhost` (`conf/regionservers` = `localhost`).
- **`$HB/conf/hbase-env.sh`:**
  - `JAVA_HOME=<jdk8>`, `HBASE_HEAPSIZE=1G` (master and ZooKeeper);
  - `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$WORK/logs/rs-gc-${RUN:-0}.log"`. The later `-Xmx` wins: `bin/hbase:642,894`.
  - `HBASE_LOG_DIR=$WORK/logs`, `HBASE_PID_DIR=$WORK/pids`, `HBASE_MANAGES_ZK=true`.
- **`$HB/conf/log4j2.properties`:** append `logger.eb.name = org.apache.hadoop.hbase.wal.EntryBuffers` and `logger.eb.level = DEBUG`.
- **`$HB/conf/hbase-site.xml`:**

| key | value | why |
|---|---|---|
| `hbase.cluster.distributed` | `true` | |
| `hbase.rootdir` | `hdfs://localhost:8020/hbase` | |
| `hbase.tmp.dir` | `$WORK/hbase-tmp` | local disk |
| `hbase.zookeeper.quorum` / `hbase.zookeeper.property.dataDir` | `localhost` / `$WORK/zk` | local disk |
| `hbase.regionserver.hlog.blocksize` / `hbase.regionserver.logroll.multiplier` | `1073741824` / `0.95` | WAL rolls at ≈ 973 MiB (`AbstractFSWAL.java:493-495`), so all data stays in **one** WAL file |
| `hbase.hregion.memstore.flush.size` | `268435456` | no per-region flush (≈ 100 MB per region) |
| `hbase.regionserver.optionalcacheflushinterval` | `0` | disables periodic flush (`HRegion.java:2640`) |
| `hbase.regionserver.wal.max.splitters` | `1` | one split task at a time (read by the master, `SplitWALManager.java:79`), so the limit is per task |
| `hbase.split.writer.creation.bounded` | `true` (`false` in control R6) | bounded mode, so the target line runs |
| `hbase.regionserver.hlog.splitlog.writer.threads` | `3` | default, made explicit |
| `hbase.regionserver.hlog.splitlog.buffersize` | knob (B3b) | |

**B3b. Knobs.** `hbase.regionserver.hlog.splitlog.buffersize` in `hbase-site.xml`. Edit it after the kill and before the RS restart; the restarted RS that performs the split reads it at split time.

- **A5 (stage-4 audit, 2026-12-10; B3a/B3e/B4, runbook).** Daemons are started and stopped one by one with `hbase-daemon.sh` (ssh to localhost does not work on these nodes, so `start-hbase.sh`/`stop-hbase.sh` cannot run in pseudo-distributed mode); every stop waits for the JVM pid itself (`jvm.py wait-exit`). Reset = stop all, delete `$R/data` (rootdir, tmp, ZooKeeper), write `hbase-site.xml` afresh (B3a table plus `hbase.rootdir`, `hbase.tmp.dir`, ZooKeeper dir and the shipped `hbase.unsafe.stream.capability.enforce=false`), append the `EntryBuffers` DEBUG logger to `log4j2.properties`. Heaps: `HBASE_HEAPSIZE=1G` (master, ZooKeeper), RS `-Xms4g -Xmx4g` + GC log via `HBASE_REGIONSERVER_OPTS`; `HBASE_OPTS` unset, so CMS (bin/hbase default on JDK 8). Default ports 2181/16000/16010/16020/16030 (checked free). The buffersize line is appended to `hbase-site.xml` after the kill, as written. After the `kill -9` the run waits for the RS's `hbase-daemon.sh` wrapper process to exit before restarting: the shipped wrapper's `cleanAfterRun` removes the pid file and deletes the dead RS's ZooKeeper znode (`hbase zkcli delete`), and if it runs after the restart it removes the new RS's pid file (seen in a pre-freeze check). Script: `harness/run-cluster.sh <phase> <run> <bytes> <bounded> <rowsPerClient> <clients> <valueSize>`.

| run | buffersize | bounded | purpose |
|---|---|---|---|
| R1 | `33554432` (32 MiB) | true | limit ≪ C |
| R2 | `134217728` (128 MiB, default) | true | limit < C |
| R3 | `536870912` (512 MiB) | true | limit < C, ×16 of R1 |
| R4 | `2147483648` (2 GiB) | true | control: limit > C, does not bind |
| R5 | `33554432`, workload with 100-B values | true | measures the overhead that is not counted (A3 5b) |
| R6 | `536870912` | **false** | control: plain `EntryBuffers`, target line not executed |

**B3c. Workload.**
- Command: `$HB/bin/hbase pe --nomapred --presplit=8 --valueSize=10240 --rows=80000 --autoFlush=true sequentialWrite 1`.
- **A4 (stage-4 audit, 2026-12-10; B3c workload, before any reading).** Replace `sequentialWrite 1` with **`randomWrite 4` and `--rows=20000`** (4 clients × 20,000 = 80,000 puts, one Put per RPC, so still one cell per WAL entry): `hbase pe --nomapred --presplit=8 --valueSize=10240 --rows=20000 --autoFlush=true randomWrite 4`. Reason (source, not data): `EntryBuffers.getChunkToWrite` hands a writer the single **largest** region buffer (`EntryBuffers.java:93-111`), and a sequential load fills the 8 pre-split regions one after another, so the WAL holds one region per stretch, one buffer holds nearly all of `totalBuffered`, and each take drains it to ≈ 0: the live heap would swing between 0 and the limit and a 1 s sample could not show the level the key sets. Random rows interleave the regions as the unit tier's round robin does, so a take removes about 1/8 and the buffered heap stays near the limit. R5: `--valueSize=100 --rows=100000 … randomWrite 8` (800,000 puts). The arithmetic below is unchanged (same count and size of cells); duplicates of a random row are separate WAL entries.
- With `--autoFlush=true` each Put is its own RPC, so each WAL entry is one cell and e ≈ 10.4 KB.
- Arithmetic:
  - KeyValue length ≈ 10,240 + ~50 B key → heap per KeyValue ≈ 10.35 KB;
  - C ≈ 80,000 × 10.35 KB ≈ 790 MiB of accounted heap;
  - WAL file ≈ 830 MB, below the 973 MiB roll;
  - per region ≈ 100 MB, below the 256 MiB flush size;
  - total memstore ≈ 0.8 GB, below the global limit 0.4 × 4 GiB = 1.6 GiB, so nothing flushes.
  - So C > 512 MiB (R1–R3 bind) and C < 2 GiB (R4 does not).
- R5: `--valueSize=100 --rows=800000`. Per entry the accounted e ≈ 0.2 KB, so C ≈ 160–200 MiB of accounted heap.
- Duration: about 2–5 min to write, and seconds to about a minute to split.

**B3d. Observables and instruments.**
- **A6 (stage-4 audit, 2026-12-10; B3d instruments).** (i) The histogram sampler is `run-cluster.sh` step 6: JDK 8 `jcmd <pid> GC.class_histogram` (a full-GC live reading, TLAB-free) once per iteration with a 0.2 s sleep (denser than B3e's 1 s so that the non-binding control R4 gets samples during `OutputSink.close()`, which a pre-freeze 80 MB check at 1 s missed; each histogram is itself a full GC of ≈ 0.3–0.5 s, a timing perturbation only), keeping the `KeyValue`, `WALKeyImpl` and `[B` lines and **always the `Total` line** (no `head`; a failed attach writes `NOHIST`, which the checker counts as unreadable). Before and after each histogram it counts, in the RS log written after the restart, the user-WAL (non-`.meta`) `Splitting` and `Processed` lines; a sample is **in the split window** iff `Splitting` was present before it started and `Processed` was absent after it ended. (ii) **Buffered-cell heap H** = peak in-window live `KeyValue` count × h, where h = `KeyValue.heapSize()` of the PE cell computed by HBase's own code (`harness/Calc.java`, `calc.out`): **h = 10,344 B** (10,240-B value; accounted e = 10,392 B per entry) and **200 B** (100-B value; e = 248 B). Each WAL-decoded KeyValue owns its own array (A2 of section A), and the histogram's `KeyValue` line counts only the 32-B shells, so the count, not the line's bytes, is the reading. Resolution: count exact; non-split KeyValues in the RS (meta/namespace) counted at 10,344 B each are inside the 4 MiB allowance of A7 (pre-freeze instcheck: 0–2 outside the window). (iii) `Used N` lines are taken by log order between the user-WAL `Splitting` and `Processed` lines after the restart offset, not by timestamp. (iv) measure-lib (`jvm.py version` in `harness/measure-lib.version`) is used for `wait-exit` and `leftovers`; its `live-heap` (GC.run + finalization + histogram, up to 3 full GCs) is not used inside the split window because it would slow sampling 2–3×; `GC.class_histogram` alone already forces the full GC, and KeyValue has no finalizer. Analysis: `harness/check-cluster.py`.
- **Operand in the daemon:** the maximum N over `Used N bytes of buffered edits` DEBUG lines in `$WORK/logs/hbase-*-regionserver-*.log` during the split window. The line appears only when the reader blocks, so there are no lines in R4 and few in R6.
- **Live heap of buffered cells:** `jcmd <rs-pid> GC.class_histogram` every 1 s during the split window.
  - Record `#instances` of `org.apache.hadoop.hbase.KeyValue` and `org.apache.hadoop.hbase.wal.WALKeyImpl`, `#bytes` of `[B`, and the `Total` line.
  - Buffered-cell heap ≈ count(KeyValue) × per-KV heap (10.35 KB in R1–R4 and R6; ≈ 0.2 KB in R5).
  - Live delta = Total − baseline, where the baseline is the first histogram after RS start and before the `Splitting` line.
  - `GC.class_histogram` forces a full GC. That perturbs timing but not the bound.
- **Context:** the GC log (heap after GC) and `jstat -gc <pid> 1000`.
- **Split window:** from the RS log line `Splitting hdfs://…/WALs/<old-servername>-splitting/<wal>, size=…` (`WALSplitter.java:298-299`) to `Processed N edits across 8 Regions … WAL=<that wal>` (`:421-425`), for the non-`.meta` WAL. Use N to check that all 80,000 edits were replayed (`skipped=0`).
- **Before the kill:**
  - RS `/jmx` (`http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server`): `memStoreSize` ≈ 0.8 GB, `storeFileCount` for TestTable = 0;
  - `hdfs dfs -ls /hbase/WALs/*/` shows one large WAL;
  - `hdfs dfs -ls -R /hbase/data/default/TestTable` shows no HFiles.
- **Not observable directly:** `totalBuffered` between blocks (only at blocks, via DEBUG); exact object sizes (estimated from the histogram).

**B3e. Procedure** (per run R1..R6):
1. **Reset:**
   - `$HB/bin/stop-hbase.sh`;
   - `$HD/bin/hdfs dfs -rm -r -f -skipTrash /hbase`;
   - `rm -rf $WORK/zk $WORK/hbase-tmp`;
   - set `bounded` per run;
   - `$HB/bin/start-hbase.sh`;
   - wait until `echo status | $HB/bin/hbase shell -n` shows 1 live server.
2. **Write:** run the B3c workload. Check the pre-kill conditions (B3d). If any HFile exists or the WAL rolled, discard the run and lower `--rows`.
3. **Kill:** `kill -9 $(cat $WORK/pids/hbase-$USER-regionserver.pid)`. Confirm with `jps` that HRegionServer is gone.
4. Set `hbase.regionserver.hlog.splitlog.buffersize` for this run in `$HB/conf/hbase-site.xml`.
5. **Restart the RS:** `RUN=Rk $HB/bin/hbase-daemon.sh start regionserver`. The master sees a new start code on the same host:port and expires the old server (`ServerManager.java:383-387`). A ServerCrashProcedure then splits the old WALs on this RS.
6. **Sample:** start the sampler at once.

   ```
   PID=$(cat $WORK/pids/hbase-$USER-regionserver.pid)
   while kill -0 $PID; do
     date +%s.%N
     jcmd $PID GC.class_histogram | egrep ' org.apache.hadoop.hbase.KeyValue$| org.apache.hadoop.hbase.wal.WALKeyImpl$| \[B$|^Total'
     sleep 1
   done > $WORK/logs/hist-Rk.txt
   ```

   Stop it after the `Processed … edits` line for the user WAL appears.
7. **Extract:**
   - `grep 'Used .* bytes of buffered edits' <rs log> | awk '{print $(NF-7)}' | sort -n | tail -1`, or use any field parse that takes N;
   - the peak KeyValue count inside the window;
   - the `Processed` line.
8. Proceed to the next run (step 1 resets).

**B3f. Predictions** (C ≈ 790 MiB of accounted heap, e ≈ 10.4 KB):

| run | max `Used N` (accounted) | peak buffered-cell heap (KeyValue count × 10.35 KB) | peak live delta |
|---|---|---|---|
| R1 32 MiB | ∈ [32 MiB, 32 MiB + 10.4 KB] | ≈ 32–34 MiB | ≈ 32 MiB + < 30 MiB other |
| R2 128 MiB | ∈ [128 MiB, 128 MiB + 10.4 KB] | ≈ 128–131 MiB | ≈ 128 MiB + < 30 MiB |
| R3 512 MiB | ∈ [512 MiB, 512 MiB + 10.4 KB] | ≈ 512–520 MiB | ≈ 512 MiB + < 40 MiB |
| R4 2 GiB | no lines | ≈ C ≈ 790 MiB, reached near the end of reading | ≈ 790 MiB + overhead |
| R5 32 MiB, 100-B values | ∈ [32 MiB, 32 MiB + e] | KeyValue heap ≤ 32 MiB | 1.5–3 × 32 MiB (per-entry `WALKeyImpl`/`Entry` overhead not counted) |
| R6 plain, 512 MiB | few or no lines; any N ≤ 512 MiB + e | well below 512 MiB (expected < 128 MiB) | well below R3 |

- Over R1–R3, the peak buffered heap has slope ≈ 1 against the key: a ×16 limit gives ×16 heap.
- All runs show `Processed 80000 edits … skipped=0` (800,000 for R5).
- **A7 (stage-4 audit, 2026-12-10; B3f bands frozen; B3g mapping).** `Processed N … skipped=S` counts every WAL entry, including the region-open markers that recovered-edits sinks skip (`keepRegionEvent` keeps only compaction markers, `AbstractRecoveredEditsOutputSink.java:206-214`) and a few `hbase:namespace` edits, so "N = 80,000, skipped = 0" cannot hold as written. Frozen bands (MiB = 1,048,576 B), checked by `check-cluster.py`:
  - **V** (every run): user-WAL `Processed` line with corrupted=false, cancelled=false; rows ≤ N − S ≤ rows + 100 and S ≤ 100 (a pre-kill flush would skip whole regions); exactly one non-meta WAL and 0 TestTable HFiles before the kill; run parameters as the run table.
  - **C1** (R1, R2, R3, R5): ≥ 1 `Used` line and cap ≤ max `Used N` ≤ cap + 16,384 (one entry ≤ 10,392 B; the log prints the exact long).
  - **C2** (R1, R2, R3): ≥ 1 in-window sample and 0.5 × cap ≤ H ≤ cap + 4 MiB. Lower side: with 8 interleaved regions and 3 writers, a take removes about 1/8 of the buffer and in-flight chunks stay referenced, so the live level stays above ≈ 5/8 of the limit once it is reached; 0.5 allows for the 1 s sampling. Upper side: limit + one entry + ≤ 400 non-split KeyValues.
  - **C3** (R4 control): 0 `Used` lines, ≥ 1 in-window sample and 0.95 × 80,000 × h ≤ H ≤ 80,000 × h + 4 MiB (= [786,144,000, 831,714,304] B): below the limit all buffers stay referenced until `OutputSink.close()` has written them (`writeRemainingEntryBuffers` iterates `entryBuffers.buffers` without removing, `BoundedRecoveredEditsOutputSink.java:97-123`), so samples during the close hold C.
  - **Recorded only:** R5's H, Total and live delta (overhead finding, B3g row 6), everything of R6 except V (B3g row 7 does not refute B1), slope ratios (implied by C2), sample counts, split ms, pre-kill JMX.
  - Mapping: all pass → B3g row 1 (Confirmed — caps); V fails → row 8 (that run invalid); R1–R3 max `Used` > cap + 16,384 or H > 1.2 × cap → row 2 (Refuted); H(R3) < 2 × H(R1) → row 3 (Refuted); H < 0.5 × cap with V holding → row 4 (Not confirmed); R4 `Used` lines or H < 0.95 C → row 5 (invalid); any other failure → Not confirmed.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R1–R3 peaks ≈ limit (slope ≈ 1), R4 ≈ C | Claim confirmed: the RS split heap follows the key. |
| Any of R1–R3 peaks clearly above limit + e + overhead (for example > 1.2 × limit for 10 KB cells) | Claim wrong: the limit does not hold live heap. |
| R1–R3 peaks flat (same across limits) | Claim wrong: usage does not follow the key. |
| R1–R3 peaks well below the limit with `Processed … skipped=0` | Bounded fill-to-limit not active (check `hbase.split.writer.creation.bounded` read and RS log). Mechanism not as traced. |
| R4 shows `Used` lines or a peak ≪ C | Edits were skipped or the WAL was split in pieces. The run is invalid; check `skipped` and the WAL count. |
| R5 live delta ≫ 3 × limit | The limit is proportional but loose. Report as an overshoot finding (A3 5b), not a refutation of "follows". |
| R6 peak ≈ 512 MiB | Writers are slower than the reader on this host. The contrast fails, but B1 holds. |
| `Processed` N < 80,000 or `skipped>0` | Pre-kill flush happened. The run is invalid; redo it with fewer rows. |

**B3h. Controls.**
- **R4 (limit above C):** shows the heap is bounded by the data, not by the key, when the key does not bind. This is also the case where the same workload moves usage to C.
- **R6 (plain mode):** isolates the target line, with the same key and no fill-to-limit.
- **Isolation of the split:**
  - `max.splitters=1` and one WAL file rule out concurrent tasks;
  - full reset per run rules out carry-over;
  - the restarted RS hosts no user regions during the split, so KeyValue instances in the window are split buffers;
  - the `Processed … skipped=0` check confirms that all data went through the buffers.

**B4. Risks and cleanup.**
- **Disk:** per run, the WAL (~0.83 GB), recovered edits (~0.83 GB), HFiles after replay (~0.8 GB) and oldWALs, all under `$WORK/dfs` (replication 1). Peak about 3–4 GB. The full reset per run frees it.
- **Ports:** check with `ss -ltn` that the ports are free first.
  - HDFS: 8020, 9870, 9866, 9864, 9867.
  - ZooKeeper: 2181.
  - HBase master: 16000, 16010.
  - HBase RS: 16020, 16030.
- **Memory:** RS 4 GiB + master 1 GiB + ZooKeeper 1 GiB + NN/DN about 1 GiB each. Keep it under the host's free RAM.
- **Shared storage:** nothing goes to shared storage. Every directory is under `$WORK`, and the source copy is outside the shared tree.
- **Kill:** `kill -9` is only for the experiment's own RS pid.
- **Cleanup:**
  1. `$HB/bin/stop-hbase.sh` (if an RS is orphaned, `$HB/bin/hbase-daemon.sh stop regionserver`);
  2. `$HD/bin/hdfs --daemon stop datanode; $HD/bin/hdfs --daemon stop namenode`;
  3. `jps` must show no HMaster, HRegionServer, HQuorumPeer, NameNode or DataNode, and no surefire JVM from the unit tier;
  4. `rm -rf $WORK`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedEntryBuffers.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/OutputSink.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedRecoveredEditsOutputSink.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedRecoveredHFilesOutputSink.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/AbstractRecoveredEditsOutputSink.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALFactory.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALCellCodec.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SplitWALCallable.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SplitLogWorker.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (grep, 3940-3965)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/SplitWALManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/ServerManager.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValueUtil.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodec.java, KeyValueCodecWithTags.java (grep)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplit.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplitBoundedLogWriterCreation.java
- bin/hbase, conf/hbase-env.sh, conf/log4j2.properties, pom.xml (grep)

## D. Stage-4 feedback

- **2026-12-10, stage 4 (Jingsong's HBase share, queue order 110, node `pc72`):** results file
  [`../../../stage4-runtime-verification/jingsong/results/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous.md).
  Audit amendments A1–A7 (2026-12-10) applied before the freeze (frozen sha256 `f32b112a9034fc446fd462834b272520986614d58aab0828a0bee93ca52ad4c7`).
  - **Unit (B2): Confirmed — caps** (B2g row 1): bounded maxTB = cap + 464 / + 328 / + 184 B at 1 / 8 / 32 MiB (≤ e = 1,128 B) in the mechanism test (0 and 2 ms) and in a real `splitWAL`; = C = 73,924,608 B with no chunk taken below the limit at 256 MiB.
  - **Cluster (B3): Confirmed — caps** (B3g row 1): max `Used N` = limit + 1,616 / 5,624 / 872 B and live buffered KeyValues 0.9967 / 0.9957 / 0.9955 × limit at 32 MiB / 128 MiB / 512 MiB (slope 3.996, 15.981); 2 GiB control held all 80,000 cells (= C); plain-mode control R6 held ≈ 52 KB.
  - **Effect: caps. Outcome class: true positive** (estimate positive).
  - Recorded: for 100-B cells the live heap of the split was 2.16 × the accounted bytes (1.63 × the limit), the uncounted per-entry overhead of A3 5b.
