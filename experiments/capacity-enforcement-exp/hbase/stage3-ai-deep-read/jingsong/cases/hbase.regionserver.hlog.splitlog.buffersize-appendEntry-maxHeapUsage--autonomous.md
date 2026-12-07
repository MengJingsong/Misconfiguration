# hbase.regionserver.hlog.splitlog.buffersize — verification solution  <!-- file: cases/hbase.regionserver.hlog.splitlog.buffersize-appendEntry-maxHeapUsage--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`EntryBuffers.java:60`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L60) (`this.maxHeapUsage = maxHeapUsage;` in the constructor `EntryBuffers(PipelineController, long)`). Line 60 is an assignment, not an if statement; the check that uses the field is the `while` condition in `appendEntry`, [`EntryBuffers.java:83`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L83) `while (totalBuffered > maxHeapUsage && controller.thrown.get() == null)`. That is taken as the main enforcement point, which is why `[function]` = `appendEntry` and `[operand]` = `maxHeapUsage`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. During a WAL split, the single reader thread stops reading the WAL at `EntryBuffers.java:83` once the accounted heap of buffered edits goes over `hbase.regionserver.hlog.splitlog.buffersize`. Buffered edits per split are therefore capped at the limit plus one entry. The accounting counts only the cells (`WALEdit.heapSize()`), so real heap is a roughly constant factor (predicted 1.2–1.5x for 1 KB cells) above the limit, but it still follows the limit. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag.

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.regionserver.hlog.splitlog.buffersize`. It is a configuration key, declared as `WALSplitter.SPLIT_WAL_BUFFER_SIZE` at
  [`WALSplitter.java:128`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java#L128).
- **`hbase-default.xml` entry:** none. A grep of `hbase-common/src/main/resources/hbase-default.xml` finds no `splitlog.buffersize`.
- **Unit:** bytes of *accounted* heap (see A2).
- **Default:** `128 * 1024 * 1024` = 134,217,728. This is the Java literal in `this.bufferSize = this.conf.getLong(SPLIT_WAL_BUFFER_SIZE, 128 * 1024 * 1024)` at `WALSplitter.java:162`. With no xml entry, the literal is the only default and it applies whenever the key is unset.
- **How it is read:** in the `WALSplitter` constructor, so once per WAL file split. The configuration comes from the RegionServer that executes the split:
  - Procedure-based splitting, the 2.6 default (`hbase.split.wal.zk.coordinated` = false, `HConstants.java:1540-1546`): `SplitWALCallable.doCall` → `SplitLogWorker.splitLog(walPath, null, rs.getConfiguration(), …)` (`SplitWALCallable.java:86`) → `WALSplitter.splitLogFile` (`SplitLogWorker.java:108`) → `new WALSplitter(...)`.
  - The deprecated ZK-coordinated `SplitLogWorker` goes through the same `splitLog` method.
- **How to set it:** `hbase-site.xml` on the RegionServer(s) that perform splits. Because it is read per split from `rs.getConfiguration()`, an `update_config '<rs>'` / `update_all_config` from `hbase shell` (`HRegionServer.updateConfiguration` → `conf.reloadConfiguration()`, `HRegionServer.java:3952`) should take effect for the *next* split without a restart. This is inferred from the code and not relied on below: the cluster tier restarts the daemon.
- **Process:** the HRegionServer acting as split worker.
- **The value flows into the target line** through `WALSplitter.createOutputSinkAndEntryBuffers()` (`WALSplitter.java:259-273`):
  - `new BoundedEntryBuffers(controller, this.bufferSize)` when `hbase.wal.split.to.hfile=true` (`:262`) or `hbase.split.writer.creation.bounded=true` (`:266`). `BoundedEntryBuffers.java:32-33` calls `super(...)`, i.e. the same line 60.
  - Otherwise `new EntryBuffers(controller, this.bufferSize)` (`:270`).
- **Second source into the same line, not the primary:** `hbase.region.replica.replication.buffersize` (default 128 MiB, Java literal) at `RegionReplicaReplicationEndpoint.java:131-132`, used only when region-replica replication is enabled. See A4 for why it is a weaker cap.
- **Related keys** (they shape but do not set the limit):
  - `hbase.split.writer.creation.bounded` (default false, `WALSplitter.java:126,160`) and `hbase.wal.split.to.hfile` (default false, `:117-118`) choose the bounded variant.
  - `hbase.regionserver.hlog.splitlog.writer.threads` (default 3, `:129-130,163`) sets the number of consumers.
  - `hbase.regionserver.wal.max.splitters` (default 2, `HConstants.java:1548-1550`; RS executor size at `HRegionServer.java:2243`; master worker slots at `SplitWALManager.java:79`) sets how many splits, each with its own `EntryBuffers`, run concurrently on one RS.

**A2. What it caps.** It caps the RegionServer's JVM **heap** held by WAL edits that have been read from the WAL being split and are waiting to be written to `recovered.edits` files (or recovered HFiles). The quantity compared is `EntryBuffers.totalBuffered`:
- Each entry adds `incrHeap = entry.getEdit().heapSize() + ClassSize.align(2 * ClassSize.REFERENCE)` (`EntryBuffers.java:167,82`).
- `WALEdit.heapSize()` is `ClassSize.ARRAYLIST + Σ cell.heapSize()` (`WALEdit.java:288-294`).
- A cell decoded from an uncompressed WAL is a `KeyValue` with its own `byte[]` (`WALCellCodec.java:405-407` → `KeyValueCodecWithTags.java:75-77`). Its `heapSize()` is `align(FIXED_OVERHEAD) + sizeOfByteArray(length)` (`KeyValue.java:2235-2247`).
- A chunk's bytes are subtracted in `doneWriting` only after the chunk has been written (`EntryBuffers.java:113-125`), so chunks being written still count.

**A3. Mechanism.**
1. **Constructor.** `WALSplitter` reads the key (`WALSplitter.java:162`). For each WAL, `splitWAL` calls `createOutputSinkAndEntryBuffers()` (`:296`), which builds the buffers with the limit. The constructor stores it ([`EntryBuffers.java:60`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L60)).
2. **Reader loop.** One reader thread runs `while ((entry = getNextLogLine(...)) != null)` (`WALSplitter.java:319`). It skips edits that are already flushed (`:363`) and meta edits that are not wanted (`:368`), then calls `entryBuffers.appendEntry(entry)` (`:372`).
3. **Append.** `appendEntry` puts the entry into the per-region `RegionEntryBuffer` under `synchronized(this)` (`EntryBuffers.java:71-78`). Then, under `controller.dataAvailable`, it adds the increment (`:82`) and runs **the check** [`EntryBuffers.java:83`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L83): `while (totalBuffered > maxHeapUsage && controller.thrown.get() == null)`.
   - **Over the limit:** it logs DEBUG `"Used {} bytes of buffered edits, waiting for IO threads"` (`:84`) and calls `dataAvailable.wait(2000)` (`:85`). The reader stops reading the WAL, so nothing new enters the heap. This is back-pressure: no error, no spill, no drop.
   - **At or under the limit:** `notifyAll()` (`:87`) and return.
   - **Writer failed:** `controller.thrown` is set, the loop exits, and `checkForErrors()` throws (`:89`).
4. **Writer threads.** They loop on `getChunkToWrite()` (`OutputSink.java:222-249`), which picks the largest region buffer not already being written (`EntryBuffers.java:93-111`), and pass it to the sink's `append`. Afterwards `doneWriting()` subtracts its size and calls `notifyAll()` (`EntryBuffers.java:113-125`), which lets the reader continue once `totalBuffered <= maxHeapUsage`.
   - **Bounded variant:** `getChunkToWrite()` returns `null` while `totalBuffered < maxHeapUsage` (`BoundedEntryBuffers.java:37-42`). The buffer therefore *fills up to the limit* before anything is written. Whatever is left is written in `close()` (`BoundedRecoveredEditsOutputSink.java:83-120`; `BoundedRecoveredHFilesOutputSink.java:128-165`).
5. **Overshoot and bypass.**
   - The check comes after the add. The peak is `maxHeapUsage + incrHeap(last entry)`, i.e. one entry past the limit for the single reader thread of a split.
   - One entry larger than the limit always gets in. It is admitted, the reader blocks, and the writers drain it. There is no per-entry limit here; entry size is bounded elsewhere by the client/RPC limits.
   - The accounting leaves out `WAL.Entry`, `WALKeyImpl` (about ten fields plus a `clusterIds` list with a UUID, `WALKeyImpl.java:82-114`), the `WALEdit` object and its list's backing array, and the slot in `RegionEntryBuffer.entries`. Real heap per entry is therefore larger than `incrHeap`. For a 1 KB cell the unaccounted part is predicted at about 150–500 B.
   - The limit applies *per split*. Up to `hbase.regionserver.wal.max.splitters` splits (default 2) can each hold up to the limit on one RS.
   - The value is a `long` and is never checked for sign. A value ≤ 0 makes every append block until the writers drain the buffer to ≤ 0, which serializes the split but still terminates. In bounded mode with a value ≤ 0, `getChunkToWrite` always hands out chunks.

**A4. Other consumers.**
- **Writers of the default sink.** `RecoveredEditsOutputSink` keeps one open writer per region for the whole split (`RecoveredEditsOutputSink.java:49,75-89`), and each writer has its own output-stream buffers. Nothing bounds how many there are; that is what `hbase.split.writer.creation.bounded` exists for (javadoc `WALSplitter.java:120-125`).
- **HFile sink.** `BoundedRecoveredHFilesOutputSink.append` builds a per-family `CellSet` (references) and HFile writer block buffers (`BoundedRecoveredHFilesOutputSink.java:77-120`).
- **Reader.** The WAL reader's input buffers.
- **After the split.** The memstore of the regions that replay the recovered edits, once the split is done.
- **Region-replica replication.** Its `EntryBuffers` uses a separate key. There the entries handed to `appendEntry` already sit in the `ReplicationSource` batch (`replication.source.size.capacity`, see the comment at `RegionReplicaReplicationEndpoint.java:208-224`), so blocking there delays shipping but does not keep data out of the heap.
- **Disk.** The `recovered.edits` / recovered HFiles written under `hbase.rootdir` are not governed by this key.

**A5. Evidence beyond the source.** These are in-tree tests only:
- `hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplit.java:1039-1069`: `testThreading` with 128 MiB, and `testThreadingSlowWriterSmallBuffer` with the key at 1024 B and a writer that sleeps 50 ms per edit. They check correctness under the limit, not memory.
- `TestWALMethods.java:120-161`: `EntryBuffers` with a 1 MiB limit, checking `totalBuffered` bookkeeping.

No external document was relied on.

## B. Verification solution

**B1. Claim under test.** During the split of one WAL, the number of edits held in the splitting RegionServer's heap, and the bytes they occupy, stay at or below `hbase.regionserver.hlog.splitlog.buffersize / incrHeap + 1` entries, i.e. ≤ limit + one entry of accounted heap. Real heap is that times a constant factor r/incrHeap. When the WAL holds more than the limit, held edits scale with the limit and not with WAL size. The claim is wrong if held edits exceed that bound by more than a few percent, or do not change when the limit changes.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven ≥ 3.5.
- Copy the tree to local disk first, never building in the shared copy: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/` (`$WORK` = a local-disk directory with ≥ 15 GB free, e.g. `/mydata/<user>-s4/splitbuf`).
- Build: `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: new file `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestEntryBuffersCapVerify.java`. It must be in package `org.apache.hadoop.hbase.wal` for access to `totalBuffered`, `getChunkToWrite`, `doneWriting` and `PipelineController.dataAvailable`.
- JVM: the default surefire argLine (`-Xmx2200m`, `pom.xml:728,739`), plus `-Dsurefire.Xmx=2200m` explicitly. Do not add `-XX:+DisableExplicitGC`.

**B2b. Knobs.** The `maxHeapUsage` passed to the constructor, i.e. the key's value, set directly in the test:
- 1 MiB, 8 MiB, 64 MiB: three points over a 64x range. The largest leaves heap for measurement in a 2.2 GB JVM.
- `Long.MAX_VALUE`: positive control, effectively no limit.
- `BoundedEntryBuffers` at 8 MiB: the bounded variant.

**B2c. Workload.** Make entries on the fly so that only the buffer keeps them alive:
- `WALEdit` with one `KeyValue(row = 26-byte zero-padded i, family "info0", qualifier "0", ts 1234, value = new byte[1000])`.
- `WALKeyImpl(region r(i mod 5), TableName "t", seq i, now i, HConstants.DEFAULT_CLUSTER_ID)` (constructor as used in `TestWALMethods.java:175-176`).
- `incr = edit.heapSize() + ClassSize.align(2*ClassSize.REFERENCE)`, about 1.1 KB (≈1136 B with compressed oops: 32 + align(16+L) + 24 + 8 for L ≈ 1052–1054). The test logs the exact value.
- Per limit C, append `E = 4*C/incr + 1000` entries. That is 4x the limit, so the limit is reached after about C/incr entries: about 923 at 1 MiB, 7.4k at 8 MiB, 59k at 64 MiB.

**B2d. Observables and instruments.**
- **The operand** `totalBuffered`, read under `synchronized (controller.dataAvailable)`.
- **`appended`**, an `AtomicLong` incremented after each `appendEntry` returns.
- **Producer thread state** (`Thread.getState()`).
- **A sampler thread** that reads `totalBuffered` every 1 ms and keeps the maximum.
- **Real heap:** `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` after `System.gc()` three times with 200 ms sleeps. Take it at baseline and while the producer is blocked; Δheap / (number of held entries) = r, real bytes per entry.

The heap reading is approximate, because `System.gc()` is a request, so repeat it 3 times and take the median. Unaccounted per-entry objects are seen only through r, not one by one.

**B2e. Procedure.** Tests in `TestEntryBuffersCapVerify`, tagged `@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)`, JUnit 5 as in `TestWALMethods`:
1. `blocksAtCap(C)` for C ∈ {1, 8, 64} MiB:
   - `eb = new EntryBuffers(new WALSplitter.PipelineController(), C)`. Take baseline heap `h0`.
   - Start the producer appending E entries.
   - Poll every 100 ms until `appended` has not changed for 3 s and the producer is `TIMED_WAITING`.
   - Record `n = appended`, `T = totalBuffered`, heap `h1`. Print `C, incr, n, T, T-C, (h1-h0), (h1-h0)/(n+1)`.
2. `drainsUnderCap(C)` for C ∈ {1, 8} MiB:
   - Same producer, plus one consumer thread that loops `b = eb.getChunkToWrite(); if (b == null) { Thread.sleep(1); continue; } Thread.sleep(5); eb.doneWriting(b);` (a slow writer), plus the sampler.
   - Let all E entries pass, then stop the consumer once `totalBuffered == 0`.
   - Print `maxT`, `maxT - C`, and the maximum incr seen.
3. `uncappedControl()`:
   - `C = Long.MAX_VALUE`, E = 4·8 MiB/incr + 1000 (≈30.5k), no consumer. The producer finishes.
   - Print `T`, `E*incr`, `h1-h0`, `(h1-h0)/E`.
4. `boundedHoldsUntilCap()`:
   - `new BoundedEntryBuffers(controller, 8 MiB)`. Append `floor(C/incr) - 1` entries and assert `getChunkToWrite() == null`.
   - Continue the producer until it blocks, then assert `getChunkToWrite() != null`.
5. Run:
   ```
   cd $WORK/hbase-src && mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestEntryBuffersCapVerify -Dsurefire.failIfNoSpecifiedTests=false
   ```
   Read `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.wal.TestEntryBuffersCapVerify-output.txt`.
6. Existing sanity test:
   ```
   mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestWALSplit#testThreadingSlowWriterSmallBuffer
   ```
   This is the real `WALSplitter` pipeline with the key at 1024 B; it should pass, with no deadlock and edits in order.

**B2f. Predictions.**
- **`blocksAtCap`:** `n = floor(C/incr)` and `T = (n+1)·incr`. So `C < T ≤ C + incr`, with incr ≈ 1136 B:

  | C | predicted n |
  |---|---|
  | 1 MiB | 923 |
  | 8 MiB | 7,384 |
  | 64 MiB | 59,074 |

  The exact n follows from the logged incr, and n never reaches E.
- **Real heap per entry:** r = Δheap/(n+1) is between 1.1·incr and 1.6·incr, and the same across the three C values within ±15%. Δheap grows about 64x from 1 MiB to 64 MiB: about 1.2–1.7 MB, 9–13 MB and 75–110 MB.
- **`drainsUnderCap`:** `maxT ≤ C + max incr`, and every one of the E entries goes through.
- **`uncappedControl`:** `T = E·incr` ≈ 4·8 MiB ≈ 33.5 MB. Δheap ≈ E·r ≈ 37–55 MB, i.e. about 4x the 8 MiB `blocksAtCap` reading.
- **`boundedHoldsUntilCap`:** both assertions pass.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| n = floor(C/incr), C < T ≤ C+incr, Δheap ∝ C, `uncappedControl` Δheap ≈ 4x the 8 MiB reading | Mechanism works as traced: the limit caps buffered edits. Claim holds in-JVM. |
| The producer never blocks, n = E (for finite C) | Check does not bind. Claim wrong. |
| T or maxT > C + max incr | Overshoot beyond one entry. Claim wrong as stated; look for another add path. |
| r > 2·incr, or r varies a lot with C | Accounting misses a large per-entry cost. Real heap still bounded but by a different factor: amend the A3 overshoot note. |
| `uncappedControl` Δheap does not grow past the 8 MiB reading | The heap instrument is not working (GC request ignored). Readings are inconclusive; switch to `jcmd <surefire pid> GC.class_histogram` counting `WALKeyImpl`. |
| `drainsUnderCap` does not finish | Liveness bug (a deadlock). Report it; this is not a memory finding. |

**B2h. Controls.**
- Entries are created inside the producer, so only the buffer holds them. Compare with `uncappedControl`, which has the same entry shape.
- Same entry size in every run.
- The baseline heap is taken after an identical `EntryBuffers` construction.
- The `BoundedEntryBuffers` test separates the bounded variant's fill-to-limit behaviour from the shared check.
- The existing `TestWALSplit` test covers the real pipeline wiring of the key.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, ≥ 12 GB free RAM, ≥ 20 GB free local disk under `$RUN` (e.g. `/mydata/<user>-s4/splitbuf-run`), JDK 8 (or 11).
- **Build:**
  ```
  cd $WORK/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  HB=$RUN/hbase-2.6.7
  ```
- **Daemons:** pseudo-distributed on the local filesystem. HBase-managed ZooKeeper (`HQuorumPeer`), one HMaster, RS-A (the server that is crashed) and RS-B (the split worker).
- **Conf dirs:** three, `$RUN/conf-{master,rsA,rsB}`, each `cp -r $HB/conf`. Each daemon is started with its own `--config`, from a fresh shell with `HBASE_ENV_INIT` unset. (`bin/local-regionservers.sh` is not used because it blanks `HBASE_REGIONSERVER_OPTS`, `local-regionservers.sh:49`.)
- **`hbase-site.xml`, identical in all three except the marked lines:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/data/root`
  - `hbase.wal.dir=file://$RUN/data/wal`
  - `hbase.tmp.dir=$RUN/data/tmp`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.zookeeper.property.clientPort=22181` (any free port)
  - `hbase.zookeeper.property.dataDir=$RUN/data/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (local FS)
  - `zookeeper.session.timeout=20000`
  - `hbase.regionserver.hlog.blocksize=2147483648`, so the WAL rolls at 0.5x = 1 GiB (`AbstractFSWAL.java:494-495`) and the whole load lands in one WAL
  - `hbase.hregion.memstore.flush.size=1073741824`
  - `hbase.regionserver.optionalcacheflushinterval=0`, so no flush; flushed edits would be skipped at `WALSplitter.java:363`
  - `hbase.regionserver.wal.max.splitters=1`, so one split at a time
  - `hbase.split.writer.creation.bounded=true` (run set A) or `false` (run set B)
  - `hbase.regionserver.hlog.splitlog.buffersize=<knob>`. It matters only in conf-rsB, but set it the same in all.
  - Ports: master `hbase.master.port=16000`, `hbase.master.info.port=16010`; rsA `hbase.regionserver.port=16020`, `hbase.regionserver.info.port=16030`; rsB `16021`/`16031`. Pick others if these are taken.
- **`hbase-env.sh`, per dir:**
  - `HBASE_LOG_DIR=$RUN/logs/<role>`, `HBASE_PID_DIR=$RUN/pids`, `HBASE_IDENT_STRING=splitbuf-<role>`.
  - `HBASE_MANAGES_ZK=true` in conf-master.
  - `HBASE_HEAPSIZE`: master `1g`, rsA `3g` (memstore ≈ 330 MB plus overhead), rsB `2g`.
  - rsB only: `HBASE_REGIONSERVER_OPTS="-XX:+UseG1GC -Xloggc:$RUN/logs/rsB/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"` (JDK 11: `-Xlog:gc*:file=$RUN/logs/rsB/gc.log:time`).
- **`conf-rsB/log4j2.properties`:** add
  ```
  logger.ebuf.name = org.apache.hadoop.hbase.wal.EntryBuffers
  logger.ebuf.level = DEBUG
  ```

**B3b. Knobs.**
- `hbase.regionserver.hlog.splitlog.buffersize` on RS-B (set in conf-rsB/hbase-site.xml before RS-B starts; a fresh cluster per run). WAL content is predicted at about 340 MB accounted (B3c), so three values sit below it and one above.

  | Run set A (bounded) | Value | Role |
  |---|---|---|
  | A1 | 8388608 (8 MiB) | below WAL content |
  | A2 | 33554432 (32 MiB) | below WAL content |
  | A3 | unset (default 128 MiB) | below WAL content |
  | A4 | 2147483648 (2 GiB) | positive control: limit above WAL content, so the whole WAL is held |

- Run set B (`bounded=false`, the default `EntryBuffers` class): B1 = 1048576 (1 MiB) and B2 = unset (128 MiB). These show that the check also binds in the default class when writers lag.

**B3c. Workload.**
- With only master + RS-A up, run:
  ```
  $HB/bin/hbase --config $RUN/conf-master pe --nomapred --autoFlush=true --presplit=8 --rows=100000 --valueSize=1000 --table=SplitBuf sequentialWrite 3
  ```
  That is 300,000 single-cell puts, each one WAL entry because of autoFlush. Family `info0`, qualifier `0`, 26-byte row (`PerformanceEvaluation.java:143-147`).
- **Size arithmetic:**
  - Cell length ≈ 4+4+2+26+1+5+1+8+1+1000 ≈ 1052–1054 B.
  - incr ≈ 1136 B. Use the unit tier's logged value.
  - Accounted WAL content ≈ 300,000 × 1136 ≈ 341 MB, which is above 8/32/128 MiB and below 2 GiB.
  - The WAL file is ≈ 330–370 MB, under the 1 GiB roll.
- **Duration:** load ≈ 1–5 min, split ≈ 10–60 s, total ≈ 10 min per run.

**B3d. Observables and instruments.**
- **Primary:** live-object histogram of RS-B, `jcmd <pidB> GC.class_histogram` (forces a full GC, live objects only), sampled in a loop with 0.5 s pauses. Extract:
  - instances of `org.apache.hadoop.hbase.wal.WALKeyImpl`, which exist on RS-B essentially only in the split pipeline;
  - instances and bytes of `org.apache.hadoop.hbase.KeyValue` (memstore cells are chunk-backed classes, not `KeyValue`);
  - the `Total` bytes line.
- **Secondary:**
  - the GC log on RS-B: heap after each GC during the split window;
  - DEBUG lines `Used N bytes of buffered edits, waiting for IO threads` in the RS-B log, which give the operand on the real daemon;
  - RS-B log lines `Splitting <wal>, size=…` (`WALSplitter.java:299`) and `Processed <N> edits across <M> Regions in <T> ms; skipped=…` (`:421-425`), which bound the split window and give N;
  - `curl -s http://localhost:16031/conf | grep -A1 splitlog.buffersize` to confirm the value is in force.
- **Not observable directly:** `totalBuffered` itself is read only through the DEBUG lines, which appear only while the reader is blocked. Samples are discrete, about one per 1–1.5 s including the jcmd pause, so a short peak can be missed. In bounded mode the buffer sits at the limit for the whole read phase (a plateau), which makes this tolerable.

**B3e. Procedure.** For each run (A1–A4, B1–B2), starting from empty `$RUN/data`, `$RUN/logs`, `$RUN/pids`:
1. Write the knob into all three hbase-site.xml files.
2. Start the base daemons:
   ```
   env -u HBASE_ENV_INIT $HB/bin/hbase-daemon.sh --config $RUN/conf-master start zookeeper
   env -u HBASE_ENV_INIT $HB/bin/hbase-daemon.sh --config $RUN/conf-master start master
   env -u HBASE_ENV_INIT $HB/bin/hbase-daemon.sh --config $RUN/conf-rsA start regionserver
   ```
   Wait until `echo "status" | $HB/bin/hbase --config $RUN/conf-master shell -n` shows 1 live server.
3. Turn the balancer off: `echo "balance_switch false" | $HB/bin/hbase --config $RUN/conf-master shell -n`.
4. Run the PE command from B3c.
5. Check before the crash:
   - Exactly one non-meta WAL under `$RUN/data/wal/WALs/<rsA server name>/`, size 300–400 MB: `ls -l`.
   - No HFiles: `find $RUN/data/root/data/default/SplitBuf -path '*/info0/*' -type f | wc -l` → 0.
6. Start RS-B: `env -u HBASE_ENV_INIT $HB/bin/hbase-daemon.sh --config $RUN/conf-rsB start regionserver`. Wait for 2 live servers, then check that `status 'detailed'` shows RS-B carrying 0 user regions.
7. Take RS-B baseline readings and confirm the knob:
   ```
   PIDB=$(cat $RUN/pids/hbase-splitbuf-rsB-regionserver.pid)
   mkdir -p $RUN/samples
   ```
   Take 3 baseline histograms, 2 s apart, and run the `curl /conf` check.
8. Start the sampler:
   ```
   ( while kill -0 $PIDB 2>/dev/null; do t=$(date +%s.%N); jcmd $PIDB GC.class_histogram > $RUN/samples/h-$t.txt; sleep 0.5; done ) &
   ```
9. Crash RS-A: `kill -9 $(cat $RUN/pids/hbase-splitbuf-rsA-regionserver.pid)`.
10. Wait until the RS-B log has `Processed … edits` for the non-meta WAL (the name without `.meta`), then until all SplitBuf regions are open on RS-B (`status 'detailed'`), at most 10 min. Stop the sampler: `kill %1`.
11. Extract, per sample:
    - the timestamp;
    - `grep -E ' org\.apache\.hadoop\.hbase\.wal\.WALKeyImpl$'` (instances);
    - `grep -E ' org\.apache\.hadoop\.hbase\.KeyValue$'` (instances, bytes);
    - `grep Total`.

    Keep the samples whose time falls between the non-meta `Splitting` and `Processed` log timestamps. Report the peak WALKeyImpl minus the baseline median, the peak Total minus the baseline Total, N, split time, the count and maximum of the DEBUG `Used … bytes` values, and the GC-log peak heap-after-GC in the window.
12. Stop everything:
    ```
    $HB/bin/hbase-daemon.sh --config $RUN/conf-rsB stop regionserver
    $HB/bin/hbase-daemon.sh --config $RUN/conf-master stop master
    $HB/bin/hbase-daemon.sh --config $RUN/conf-master stop zookeeper
    ```
    `jps` must show no `HRegionServer`, `HMaster` or `HQuorumPeer`; kill any leftover from the pid files.
13. Save the logs and samples to `$RUN/results/<run>/`, then `rm -rf $RUN/data $RUN/logs $RUN/pids $RUN/samples`.

**B3f. Predictions.** Let N be the number of buffered edits from the `Processed` line (≈ 300,000, with `skipped` ≈ 0), incr ≈ 1136 B (exact value from the unit tier), and r the unit tier's real bytes per entry (predicted 1.25–1.7 KB).

| Run | Limit | Peak live WALKeyImpl above baseline | Peak heap above baseline |
|---|---|---|---|
| A1 | 8 MiB | ≤ 8388608/incr + 1 ≈ 7,385 (+2% slack); at least one in-window sample ≥ 0.5x that (plateau) | ≈ 9–13 MB; may be within baseline noise, so judge A1 on the WALKeyImpl count |
| A2 | 32 MiB | ≤ ≈ 29,540 (+2%) | ≈ 37–50 MB |
| A3 | 128 MiB | ≤ ≈ 118,150 (+2%) | ≈ 150–200 MB |
| A4 (control) | 2 GiB | ≈ N (≥ 0.9·N in the last sample before writing ends); grows roughly linearly through the read phase instead of plateauing | ≈ 380–510 MB |

- A1 → A3: the peak count grows about 16x as the limit grows 16x. In A1–A3 the DEBUG `Used X bytes` lines appear, with every X ≤ limit + incr.
- Run set B: B1 (1 MiB) peak WALKeyImpl ≤ ≈ 925 + 1, with DEBUG waiting lines present (X ≤ 1 MiB + incr). B2 (128 MiB) peak ≤ 118,150, and likely far lower because writers keep up on local disk. B1's split time ≥ B2's.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| A1–A3 peaks within the bounds and scaling with the limit, A4 ≈ N | The limit governs the heap held by a split. Claim holds. |
| A1–A3 peaks all ≈ N, like A4 | The limit does not bind on the real daemon. Claim wrong. |
| Any A1–A3 peak > 1.1x its bound | Overshoot beyond the traced bound (another holder of entries, or concurrent splits). Claim wrong as stated; check for two overlapping `Splitting` lines. |
| A4 does not reach ≈ N (the control did not move) | The instrument missed the peak, or edits were skipped (check `skipped=`). Not confirmed; repeat with 0.2 s sampling or more rows. |
| Peak heap / peak count far from r (e.g. > 2·r) | Other split-time heap (writers, reader buffers, A4) dominates. Count-based claim stands, byte-based claim needs amending. |
| B1 shows no DEBUG waiting lines and peak > 1,000 | The default class does not enforce the limit as traced. Claim wrong for the default path. |

**B3h. Controls.**
- Identical PE workload per run, with N compared across runs (±0.1%).
- No HFiles before the crash, so no edits are skipped.
- `max.splitters=1` and a check for overlapping `Splitting` lines.
- RS-B carries no user regions before the crash, and its baseline histogram is taken before the crash. Memstore cells after replay are not `KeyValue`/`WALKeyImpl`, and the window ends at `Processed`.
- The meta WAL split window is excluded.
- `curl /conf` confirms the value in force.
- A4 is the positive control: same workload, limit above content, so usage visibly moves.

**B4. Risks and cleanup.**
- **Disk:** per run ≈ 0.4 GB WAL + 0.4 GB recovered edits + 0.4 GB HFiles after replay + logs and histograms (≈ 50 MB). Wipe between runs; keep all paths under `$RUN` on local disk, never shared storage.
- **Memory:** about 7 GB of daemon heap (1 + 3 + 2 + ZK) plus the PE client (1 GB); check `free -g` first.
- **Ports:** 16000/16010/16020/16030/16021/16031/22181 must be free (`ss -ltn`); change them in the conf files if not.
- **Leftover processes:** after every run `jps` shows no `HMaster`, `HRegionServer`, `HQuorumPeer` or `PerformanceEvaluation`. The killed RS-A leaves a stale pid file; delete `$RUN/pids`.
- **Sampler loop:** `jcmd` loops stop when RS-B exits; also `kill %1`.
- **Unit tier:** the surefire JVM exits by itself. Remove `$WORK/hbase-src` when done if space is needed.
- Never modify `~/hbase-2.6.7`.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedEntryBuffers.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/OutputSink.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/RecoveredEditsOutputSink.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedRecoveredEditsOutputSink.java
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedRecoveredHFilesOutputSink.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java (heapSize)
hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALKeyImpl.java (fields)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALCellCodec.java (decoder)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (roll size)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALUtil.java (WAL block size)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SplitWALCallable.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SplitLogWorker.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (executor size, updateConfiguration)
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/RegionReplicaReplicationEndpoint.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/SplitWALManager.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (split WAL keys)
hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java (heapSize, FIXED_OVERHEAD)
hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodecWithTags.java
hbase-common/src/main/resources/hbase-default.xml
hbase-asyncfs/src/main/java/org/apache/hadoop/hbase/util/RecoverLeaseFSUtils.java (grep)
hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplit.java
hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALMethods.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, write path)
bin/local-regionservers.sh, bin/hbase-daemon.sh, bin/hbase-config.sh, bin/hbase
conf/log4j2.properties
pom.xml (surefire, JUnit version)

## D. Stage-4 feedback

none yet
