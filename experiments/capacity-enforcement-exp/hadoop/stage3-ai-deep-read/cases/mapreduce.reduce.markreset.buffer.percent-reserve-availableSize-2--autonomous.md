# mapreduce.reduce.markreset.buffer.percent — `BackupStore.java:611` — verification solution  <!-- file: cases/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BackupStore.java:611`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/BackupStore.java#L611) — `if (availableSize < minSize)` in `BackupStore.BackupRamManager.reserve(int requestedSize, int minSize)` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-11-24 |
| Estimate | `positive` — the check refuses a new in-memory block once the budget derived from `mapreduce.reduce.markreset.buffer.percent` (or the absolute override `mapreduce.reduce.markreset.buffer.size`) is spent, and every later value goes to a spill file on local disk, so the heap held by the mark-reset cache stops growing at a level set by the knob. The cap is loose: the unused tail of each closed 1 MiB block is given back to the budget (`BackupStore.java:506`) while the whole array stays referenced (`InMemoryReader.java:51`), so retained heap can reach about 2× the configured size for values just over half a block. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `mapreduce.reduce.markreset.buffer.percent` (primary, the documented knob). Kind: configuration key (per-job). Declared as `MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT` at [`MRJobConfig.java:507`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L507); `mapred-default.xml` entry at [`mapred-default.xml:597`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml#L597) with value `0.0`. Deprecated alias `mapred.job.reduce.markreset.buffer.percent` (`ConfigUtil.java:255-256`, `DeprecatedProperties.md:132`).
- Unit: fraction of the task JVM's `Runtime.getRuntime().maxMemory()` (0.0–1.0; outside that range the `BackupStore` constructor throws, `BackupStore.java:97-100`).
- Default: Java default `0f` at the read site (`BackupStore.java:94-95`) and `0.0` in `mapred-default.xml:598`; they agree, so the default budget is 0 bytes.
- Second source: `mapreduce.reduce.markreset.buffer.size` (`MRJobConfig.REDUCE_MARKRESET_BUFFER_SIZE`, [`MRJobConfig.java:509`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L509)), bytes, no `mapred-default.xml` entry, Java default 0; when > 0 it replaces the percent-derived size (`BackupStore.java:105-109`).
- Derived value: `maxSize = (int) min(maxMemory * percent, Integer.MAX_VALUE)` (`BackupStore.java:102-103`), or `buffer.size` if > 0. This becomes `BackupRamManager.maxSize` and the initial `availableSize` (`BackupStore.java:111`, `:390`, `:590-592`). It is logged: `Created a new BackupStore with a memory of <maxSize>` (`BackupStore.java:117`).
- How set: `mapred-site.xml` or, per job, `-D` / `job.getConfiguration()`; read when the task JVM creates the `BackupStore` (first `mark()` on a values iterator, `ReduceContextImpl.java:255-258`), so a change applies to the next job, no daemon restart.
- Process: the reduce task JVM (`YarnChild` running `ReduceTask`), and also a map task JVM when a new-API combiner uses mark/reset (`Task.java:1906` builds a `ReduceContextImpl` for the combiner).

**A2. What it caps.** Heap of the reduce (or combiner) task JVM used by the mark-reset values cache of `ReduceContextImpl.ValueIterator` / `MarkableIterator`: the byte arrays of `MemoryCache` blocks (`DataOutputBuffer(allocatedSize)`, `BackupStore.java:422`) that hold the serialized key/value pairs written after `mark()`. The quantity compared is the remaining budget `availableSize` (= `maxSize` − bytes currently reserved) against `minSize`, the bytes needed for the next record plus 18 bytes of EOF-marker room (`BackupStore.java:446-448`). It does not cap disk: values that do not fit go to an unbounded spill file.

**A3. Mechanism.**
1. `ValueIterator.mark()` creates the `BackupStore` on first use and calls `reinitialize()` (`ReduceContextImpl.java:255-262`), which clears segments and resets the budget to `maxSize` (`BackupStore.java:304-309`, `:405-408`, `:626-628`) and asks for a first block of `defaultBlockSize` = min(1 MiB, `maxSize`) (`BackupStore.java:387-393`, `:409-410`).
2. Every value read after the mark is copied in: `ReduceContextImpl.nextKeyValue()` → `backupStore.write(nextKey, nextVal)` (`ReduceContextImpl.java:151-153`); the already-read current record is copied through `getOutputStream(requestedSize)` (`ReduceContextImpl.java:267-273`, `BackupStore.java:337-344`).
3. `BackupStore.write` (`BackupStore.java:128-144`): once the file cache is active everything goes to disk; otherwise `memCache.reserveSpace(key, value)` (`:453-462`) → `reserveSpace(length)` (`:435-451`). If the current block has room (`blockSize - usedSize >= length + 18`, `:437`) the record is appended to the block. If not, the block is closed into an in-memory segment (`createInMemorySegment`, `:488-516`) and a new block of `max(length+18, defaultBlockSize)` with minimum `length+18` is requested via `createNewMemoryBlock` → `ramManager.reserve(requestedSize, minSize)` (`:415-426`).
4. **The check**: [`BackupStore.java:611`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/BackupStore.java#L611) `if (availableSize < minSize)`:
   - true → returns 0 (`:612-614`); `createNewMemoryBlock` sets `dataOut = null`, `blockSize = 0` (`:418-420`); `reserveSpace` returns false (`:450`); `write` calls `fileCache.activate()` and writes the record to `output/backup_<id>_<n>.out` under `mapreduce.cluster.local.dir` (`:141-142`, `:554-557`, `:570-582`). All further values of this mark go to disk (`:133-136`).
   - false → `reserve(requestedSize)` takes `min(requestedSize, availableSize)` from the budget (`:600-608`) and a new `byte[allocatedSize]` is allocated (`:422`).
5. Release: on closing a block, `usedSize += 18` and `ramManager.unreserve(blockSize - usedSize)` (`:504-506`) — the unused tail is returned to the budget, but the `InMemoryReader` built on `dataOut.getData()` keeps the full array (`:508-511`, `InMemoryReader.java:44-53`). The budget is fully restored only by `reinitialize()` at the next `mark()` outside reset, `clearMark()`, or at the next key (`Reducer.java:173-176` → `ReduceContextImpl.java:316-322`).
6. Overshoot path: because of step 5, the arrays held (`Σ blockSize`) exceed the bytes reserved (`Σ usedSize ≤ maxSize`) by the per-block tails. With values whose record size `r` is slightly more than half a block (r > (1 MiB − 18)/2 = 524,279 bytes), every 1 MiB block holds one record and nearly half of it is unreserved, so retained heap approaches 2 × `maxSize` (worked numbers in B2f). For small records the tail is < r + 18 per block, so retained ≈ `maxSize`. For records ≥ 1 MiB the block is sized exactly `r + 18` (`:446`) and there is no gap.
7. Under-use path (not an overshoot): `BackupStore.mark()` during reset mode drops leading segments with `s.close()` but never calls `memCache.unreserve` (`BackupStore.java:161-172`; compare `clearSegmentList`, `:369-378`), so budget leaks until the next `reinitialize()` and later values spill to disk earlier than the knob implies.
8. Default `0.0` / size 0 → `maxSize = 0` → `defaultBlockSize = 0`, `reserve(0,0)` returns 0 because `availableSize == 0` (`:601-603`), so with the defaults every marked value goes to disk.
9. Edge: `getOutputStream` reserves `requestedSize` computed from raw lengths but writes re-serialized key/value (`ReduceContextImpl.java:337-352`); a serializer that emits more bytes than the raw form would grow the `DataOutputBuffer` past `blockSize` (its `Buffer` extends `java.io.ByteArrayOutputStream`, which reallocates on overflow; `DataOutputBuffer.java:58-60`, `:93-95`). Not exercised with standard Writables.

**A4. Other consumers.**
- Disk: the file cache has no limit; `LocalDirAllocator.getLocalPathForWrite(..., -1, conf)` (`BackupStore.java:577-578`) only picks a directory. Spill bytes = marked bytes not held in memory. Disk segments are created with `preserve = true` (`:562`), so `close()` does not delete them (`Merger.java:352-357`); the file name is reused after `reinitialize()` (spill number back to 0, `:548-552`), and the files go away with the container's app cache.
- Heap in the same reduce JVM outside this budget: shuffle buffers (`mapreduce.reduce.shuffle.input.buffer.percent` 0.70, released before reduce when `mapreduce.reduce.input.buffer.percent` = 0.0, `mapred-default.xml:514-524`), merge reader buffers, the deserialized key/value objects, user reducer state.
- A combiner using mark/reset gets its own `BackupStore` in the map JVM (`Task.java:1906`).

**A5. Evidence beyond the source.**
- `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/TestValueIterReset.java:536` — the only test, sets `buffer.size` = 128 to force memory→disk transitions; checks correctness only, not memory.
- `hadoop-common-project/hadoop-common/src/site/markdown/DeprecatedProperties.md:132` — old key name.
- `BackupStore.java:268` cites HADOOP-5494 (memory→disk segment switch corruption); not used for the claim.

## B. Verification solution

**B1. Claim under test.** When a reducer marks a values iterator and iterates a key group larger than the budget, the heap held by the mark-reset cache rises with `mapreduce.reduce.markreset.buffer.percent` / `.size` and then stops, the rest of the group going to `backup_*.out` on local disk; for small values the held heap is ≈ the configured size (within one block), and for ≈ 512 KiB values it is ≈ 2 × the configured size while the budget's own accounting stays ≤ the configured size. The claim is wrong if the held heap keeps growing with the group size (no spill), or if it does not change with the knob.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven 3.3+. Copy the tree to local disk first: `rsync -a <source>/ $W/hadoop-src/` (`$W` = a local work dir, e.g. `/mydata/<run>/unit`).
- Module `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core`. New test `src/test/java/org/apache/hadoop/mapred/TestBackupStoreCap.java` in the copy (package `org.apache.hadoop.mapred`, so `TaskAttemptID` resolves to `org.apache.hadoop.mapred.TaskAttemptID` as the cast at `BackupStore.java:510` requires, and the test can read the package-private `segmentList`, `Segment.inMemory()`, `Segment.getReader()` and the protected `IFile.Reader.buffer`; private `memCache`, `MemoryCache.ramManager`, `BackupRamManager.availableSize/maxSize` via reflection).
- Build: `cd $W/hadoop-src && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests -Dmaven.javadoc.skip=true`.
- Run: `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestBackupStoreCap`. Surefire runs with `-Xmx2048m` (`hadoop-project/pom.xml:187`), enough for ≤ 140 MB retained.

> **Amendment A1 (2026-11-25, stage-4 audit, before any reading) — B2a on the stage-4 node.** Node `pc82`
> (`node1.jason92-326665`, `environment.md`). Run folder
> `R=/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2-run1`; `$W/hadoop-src` is
> `$R/src`, made with `copy-source.sh $R/src` from the repository's `systems/hadoop/source` (clean, repository HEAD
> `4619e4a1c`). **No `-am install`** (it would overwrite the shared `~/.m2`, case-notes environment lesson 2): the
> module's 3.4.2 dependencies are already in `~/.m2`, so the test runs with `mvn -B test -Dtest=TestBackupStoreCap` in
> the module directory `$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core` (nothing is
> installed). JAVA_HOME = JDK 8. Surefire ignores `-DargLine` (case-notes lesson 1): the heap is set with
> `-Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseParallelGC"` (the pom's `-Xmx2048m`, `hadoop-project/pom.xml:187`,
> made explicit, with the JDK 8 default collector named), and the test prints `maxMemory`, the GC bean names and the JVM
> arguments so this is confirmed from inside the JVM. Local dirs for the store are under `$R/unit-tmp/rep<k>/`. The test
> is run **twice** (two fresh `mvn` invocations, rep 1 and rep 2) as a determinism control. Harness:
> `harness/TestBackupStoreCap.java`, `harness/unit-run.sh`.

Test core (one call per knob × shape):

```java
static void run(String label, int sizeBytes, float percent, int keyLen, int valLen, int n)
    throws Exception {
  File dir = new File(System.getProperty("test.build.data", "target/test-dir"), "bscap-" + label);
  FileUtil.fullyDelete(dir); dir.mkdirs();
  Configuration conf = new Configuration();
  if (sizeBytes > 0) conf.setInt(MRJobConfig.REDUCE_MARKRESET_BUFFER_SIZE, sizeBytes);
  conf.setFloat(MRJobConfig.REDUCE_MARKRESET_BUFFER_PERCENT, percent);
  conf.set(MRConfig.LOCAL_DIR, dir.getAbsolutePath());
  TaskAttemptID tid = new TaskAttemptID("cap", 1, TaskType.REDUCE, 0, 0);
  long heap0 = usedAfterGc();
  BackupStore<BytesWritable, BytesWritable> bs = new BackupStore<>(conf, tid);
  bs.reinitialize();                               // what ValueIterator.mark() does
  byte[] k = new byte[keyLen], v = new byte[valLen];
  DataInputBuffer kb = new DataInputBuffer(), vb = new DataInputBuffer();
  for (int i = 0; i < n; i++) { kb.reset(k, 0, keyLen); vb.reset(v, 0, valLen); bs.write(kb, vb); }
  bs.reset();                                      // closes last block / spill file into a segment
  long heap1 = usedAfterGc();
  // operand side
  Object mc = field(bs, "memCache"); Object rm = field(mc, "ramManager");
  int maxSize = (Integer) field(rm, "maxSize"), avail = (Integer) field(rm, "availableSize");
  // actual arrays held by in-memory segments (identity set, no double count)
  Set<byte[]> arrays = Collections.newSetFromMap(new IdentityHashMap<>());
  int memSegs = 0; long memSegLen = 0;
  for (Merger.Segment<BytesWritable, BytesWritable> s : bs.segmentList)
    if (s.inMemory()) { memSegs++; memSegLen += s.getLength(); arrays.add(s.getReader().buffer); }
  long retained = 0; for (byte[] a : arrays) retained += a.length;
  long disk = 0;
  try (java.util.stream.Stream<java.nio.file.Path> st = java.nio.file.Files.walk(dir.toPath())) {
    for (java.nio.file.Path f : (Iterable<java.nio.file.Path>) st::iterator)
      if (f.getFileName().toString().matches("backup_.*\\.out")) disk += java.nio.file.Files.size(f);
  }
  long count = 0; while (bs.hasNext()) { bs.next(); count++; }   // all n readable back
  System.out.printf("CAP %s maxSize=%d accounted=%d retained=%d memSegs=%d memSegLen=%d disk=%d heapDelta=%d count=%d%n",
      label, maxSize, maxSize - avail, retained, memSegs, memSegLen, disk, heap1 - heap0, count);
}
```

(`usedAfterGc()` = three `System.gc()` calls then `MemoryMXBean.getHeapMemoryUsage().getUsed()`; `field()` = `getDeclaredField` + `setAccessible(true)`, walking superclasses. `memSegLen / (r + 18)` ≈ in-memory record count for one-record blocks.)

**B2b. Knobs.** `mapreduce.reduce.markreset.buffer.size` ∈ {0 (default, percent 0.0), 4 MiB = 4,194,304, 16 MiB = 16,777,216, 64 MiB = 67,108,864}, set in the test `Configuration`. Plus one percent run: `buffer.percent = 0.03125`, size unset (maxSize = 0.03125 × `maxMemory()` of the surefire JVM, read from reflection/log). Values chosen so that the budget spans 1–64 blocks and the 2× effect grows with block count.

Record shapes (record size r = key + value + vint(key) + vint(value), `BackupStore.java:458-460`):
- small: key 4 B, value 1,019 B → r = 4 + 1,019 + 1 + 3 = 1,027; n = 131,072 (134.6 MB total).
- half-block: key 4 B, value 524,291 B → r = 4 + 524,291 + 1 + 4 = 524,300 (> 524,279); n = 300 (157.3 MB).
- large: key 4 B, value 2,000,000 B → r = 2,000,009; n = 80 (160.0 MB).

**B2c. Workload.** n records written after one `reinitialize()`, as in a single marked key group. Each total (≥ 134 MB) is more than twice the largest budget (64 MiB), so the check at `:611` must fire for every non-zero knob.

**B2d. Observables and instruments.** Printed `CAP` line: `maxSize` and `accounted` (= maxSize − availableSize, the check's own operand side), `retained` (sum of distinct `byte[]` lengths held by in-memory segments — the actual heap of the cache), `memSegs`/`memSegLen`, `disk` (bytes in `backup_*.out`, excluding `.crc`), `heapDelta` (coarse cross-check, ±a few MB), `count` (must equal n). Also `LOG.info` line `Created a new BackupStore with a memory of` and `Created file:` (spill started). Not observable directly: per-block tails (inferred from retained − accounted).

**B2e. Procedure.**
1. Copy tree, add the test, build (B2a).
2. Run `mvn ... test -Dtest=TestBackupStoreCap`; the test calls `run()` for each knob × shape (12 runs) plus the percent run, each in its own local dir, deleting the dir after reading it.
3. Collect `CAP` lines from `target/surefire-reports/org.apache.hadoop.mapred.TestBackupStoreCap-output.txt`.
4. Delete `$W/hadoop-src/.../target/test-dir/bscap-*`.

> **Amendment A2 (2026-11-25, stage-4 audit, before any reading) — B2d/B2e instrument details.**
> (i) The 12 knob × shape runs and the percent run are made by **one** `@Test` method in a fixed order (sizes 0, 4, 16,
> 64 MiB, each with small, half, large; then the percent run), each in its own local dir that is deleted after it is read;
> a failed `count` is collected and asserted at the end, so one arm cannot stop the others. Each arm prints one
> `BSCAP,<label>,…` line (the `CAP` line of B2d, with the fields below).
> (ii) **Warm-up:** an arm labelled `WARMUP` (4 MiB, small shape, 20,000 records) runs first and is excluded from every
> comparison; it loads the classes before the first `heapDelta` baseline (case-notes method lesson 1).
> (iii) **Direct evidence for line 611 (added; B2d named only the spill).** Before each `write`, while the file cache is
> inactive, the test reads `BackupRamManager.availableSize`; for the one record whose `write` activates the file cache, it
> reads `availableSize` right after the call. The refusal at `:611` returns before `availableSize` changes (`:611-614`),
> so this is the operand the check compared: `refusalIdx` (index of the first record not held in memory), `refusalAvail`,
> and `minSize` = r + 18 (`:446-448`). A refusal by `:611` means `refusalAvail < minSize`.
> (iv) **BackupStore DEBUG capture.** The test sets logger `org.apache.hadoop.mapred.BackupStore` to DEBUG and attaches a
> capturing appender; a filter on the root logger's appenders drops BackupStore DEBUG events from the console (the
> per-record `WRITE TO MEM/DISK` lines would flood it). The appender counts `Reserving:` (`:606`), `Unreserving:`
> (`:622`) and `Created a new mem block` (`:412`) lines and prints every `No space available. Available: X MinSize: Y`
> line — the only output of the true branch of `:611` (`:612-613`) — as `BSDBG,<label>,<message>`. INFO lines
> (`Created a new BackupStore …`, `Created file: …`) still reach the console.
> (v) **In-memory records** = records served from in-memory segments while iterating after `reset()` (`inMemRecs`,
> exact); `memSegLen` is printed too. `disk` = bytes of `backup_*.out` (no `.crc`). `retained` is taken after `reset()`
> (the last block is then a segment, or `dataOut` is null after a refusal; `doutNull` is printed).
> (vi) Step 3 collects `BSCAP`/`BSDBG` lines from `target/surefire-reports/…TestBackupStoreCap-output.txt`
> (`maven.test.redirectTestOutputToFile`) into `logs/unit/rep<k>/`.

**B2f. Predictions.** (Exact from the code arithmetic; `heapDelta` ≈ `retained` ± 4 MB; `count` = n in every run.)

| size | shape | in-mem records | retained (B) | accounted (B) | retained / size | disk ≈ (B) |
|---|---|---|---|---|---|---|
| 0 | any | 0 | 0 | 0 | — | n × r (all) |
| 4 MiB | small | 4,083 | 4,198,376 | 4,193,331 | 1.001 | 126,989 × 1,027 |
| 16 MiB | small | 16,335 | 16,793,504 | 16,776,351 | 1.001 | 114,737 × 1,027 |
| 64 MiB | small | 65,343 | 67,174,016 | 67,108,431 | 1.001 | 65,729 × 1,027 = 67.5 MB |
| 4 MiB | half | 7 | 7,339,852 | 3,670,226 | 1.750 | 293 × 524,300 |
| 16 MiB | half | 31 | 32,504,956 | 16,253,858 | 1.937 | 269 × 524,300 |
| 64 MiB | half | 127 | 133,165,372 | 66,588,386 | 1.984 | 173 × 524,300 = 90.7 MB |
| 4 MiB | large | 2 | 4,000,054 | 4,000,054 | 0.954 | 78 × 2,000,009 |
| 16 MiB | large | 8 | 16,000,216 | 16,000,216 | 0.954 | 72 × 2,000,009 |
| 64 MiB | large | 33 | 66,000,891 | 66,000,891 | 0.983 | 47 × 2,000,009 |

Disk files also carry a few bytes of IFile EOF/checksum. Percent run (small shape): `retained` ≈ maxSize × 1.001, `accounted` ≤ maxSize, where maxSize = ⌊0.03125 × maxMemory⌋ as logged.
Relations: `accounted ≤ maxSize` always; `retained` monotone in size and independent of n once n×r > 2×size.

> **Amendment A3 (2026-11-25, stage-4 audit, before any reading) — the arithmetic checked, and the line-611 operands
> predicted.** A source-only model of `BackupStore.java:304-314, 380-516, 585-629` (`harness/sim611.py`, written in this
> audit and never fed with readings) reproduces **every** in-memory, retained and accounted cell of the table above, and the
> disk column as (n − in-memory) × r + 6 (IFile EOF 2 B + checksum 4 B). It also gives the operands of the one refusal by
> `:611` in each arm (`refusalIdx` = in-memory records; `refusalAvail` < `minSize`):
>
> | size | small (minSize 1,045) | half (minSize 524,318) | large (minSize 2,000,027) |
> |---|---|---|---|
> | 0 | 0 at record 0 | 0 at record 0 | 0 at record 0 |
> | 4 MiB | 973 at record 4,083 | 524,078 at record 7 | 194,250 at record 2 |
> | 16 MiB | 865 at record 16,335 | 523,358 at record 31 | 777,000 at record 8 |
> | 64 MiB | 433 at record 65,343 | 520,478 at record 127 | 1,107,973 at record 33 |
>
> Exactly one `No space available. Available: <refusalAvail> MinSize: <minSize>` line per arm. At size 0 the first block
> is refused by `:601` inside `reinitialize()` (`reserve(0, 0)`: `:611` false, `:601` true, no log line), and the first
> record by `:611` (`Available: 0`). Informative (not required): `Reserving:` lines = 0 / 5, 7, 3 / 17, 31, 9 / 65, 127, 34
> blocks for the rows above. The percent-run cells are `sim611.py <maxSize> 1027 131072` for the logged maxSize.

> **Amendment A4 (2026-11-25, stage-4 audit, before any reading) — B2f made decidable.** "Match the table" means:
> in-memory records, retained and accounted **equal** to the cells; disk within ± 64 B of (n − in-memory) × r + 6;
> `count` = n and every value length as written; `heapDelta` within ± 4,194,304 B of `retained`. Percent run: logged
> maxSize = `(int) min(maxMemory × 0.03125f, Integer.MAX_VALUE)` (the float product of `BackupStore.java:102-103`, printed as
> `expFloat`), and in-memory records, retained, accounted, disk and the refusal operands equal `sim611.py` for that
> maxSize (B2f's "≈ maxSize × 1.001" is that value). Rep 2 must equal rep 1 in every exact column.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| retained and in-memory records match the table; disk > 0 for all non-zero sizes | Claim confirmed: the check caps the cache and overflows to disk, with the predicted ≈2× gap for half-block records |
| retained ≈ size (≤ 1.01×) for half-block records | The cap is tighter than traced (tail not retained); positive estimate stands, A3 step 6 wrong |
| retained grows with n (e.g. ≈ n × r) or disk = 0 at size < n×r | Claim refuted: the check does not cap usage |
| retained the same for all sizes | Claim refuted: usage does not follow the knob |
| accounted > maxSize | Accounting broken; claim refuted as stated |
| count ≠ n | Run invalid (data loss); not a cap result |
| size 0 shows retained > 0 | Default does not disable the cache; A3 step 8 wrong |

> **Amendment A5 (2026-11-25, stage-4 audit, before any reading) — what row 1 needs, and the rows that were missing.**
> **Row 1 ("retained and in-memory records match the table; disk > 0 …") needs, in both reps:** every cell matched as in
> A4 for all 12 arms and the percent run; disk > 0 in every arm (all arms overflow, size 0 included); the line-611
> evidence of A2 (iii) in every arm — `refusalIdx` and `refusalAvail` as in A3's table (percent run: as `sim611.py`), so
> `refusalAvail < minSize`; and, where the DEBUG capture works (at least one `Reserving:`, `Unreserving:` or
> `Created a new mem block` line captured in the rep), exactly one `No space available` line per arm with
> `Available` = `refusalAvail` and `MinSize` = `minSize`. Added rows:
>
> | Observation | Meaning |
> |---|---|
> | Cells differ from B2f, but B1's relations hold in every arm (small: \|retained − size\| ≤ 1 MiB; half: 1.7 ≤ retained/size ≤ 2.0; large: retained ≤ size; accounted ≤ maxSize; disk > 0; retained 0 at size 0; refusal operands with refusalAvail < minSize) | Claim B1 holds (caps), but the A3 arithmetic is wrong: Confirmed, with the trace miss sent to stage 3 |
> | The first record sent to disk was refused with `refusalAvail ≥ minSize`, or no `No space available` line while other BackupStore DEBUG lines were captured | The spill is not caused by line 611 (another path refuses): Not confirmed for this check |
> | No BackupStore DEBUG line of any kind captured in a rep | Instrument gap (log capture); the line-611 evidence rests on the refusal operands alone; recorded, row 1 not blocked |
> | `heapDelta` > retained + 4 MiB in an arm with size > 0 | The store holds heap outside the counted arrays: Not confirmed (real heap not shown to follow the knob) |
> | `heapDelta` < retained − 4 MiB in an arm | Heap-baseline artefact: if it is in one arm of one rep and the same arm is within tolerance in the other rep, row 1 stands and the artefact is recorded; otherwise Not confirmed |
> | Rep 2 differs from rep 1 in an exact column | Non-deterministic: Not confirmed |
> | Percent run: logged maxSize ≠ `expFloat` | Knob wiring differs from the trace: Not confirmed |
> | Half shape: 1.01 < retained/size < 1.7 | Part of the tail is not retained: cap holds; B1's ≈ 2× statement fails: Not confirmed as stated (effect: caps) |
>
> B2g row 2 (half ≤ 1.01×) keeps its filed meaning; its verdict label is the same as the last added row (Not confirmed as
> stated; effect caps). Any reading that fits no row is "Not confirmed (no matching row)".

**B2h. Controls.** Size 0 (no cache) vs. non-zero sizes on the same workload isolates the knob. The large shape (no tail gap) shows the 2× effect comes from tails, not from measurement. `heapDelta` cross-checks the reflection sum against the JVM's own heap figure. `count = n` rules out records being dropped instead of spilled.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GB free RAM, ≥ 20 GB free local disk; pseudo-distributed HDFS (NameNode, DataNode) + YARN (ResourceManager, NodeManager). JDK 8.
- Build a distribution from a local copy: `cd $W/hadoop-src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; use `hadoop-dist/target/hadoop-3.4.2` as `$HADOOP_HOME`, with `HADOOP_CONF_DIR=$R/conf` and `HADOOP_LOG_DIR=$R/logs` (`$R` = local run dir, e.g. `/mydata/<run>/cluster`).
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$R/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$R/nn`, `dfs.datanode.data.dir=$R/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`, `yarn.nodemanager.resource.memory-mb=6144`, `yarn.scheduler.maximum-allocation-mb=4096`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.local-dirs=$R/nm-local`, `yarn.nodemanager.log-dirs=$R/nm-logs`, `yarn.nodemanager.delete.debug-delay-sec=600` (keeps container logs/local dirs for inspection).
- `mapred-site.xml`: `mapreduce.framework.name=yarn`, `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$HADOOP_HOME`.
- Job jar `markcap.jar` (compiled with `javac -cp $(hadoop classpath) MarkCap.java && jar cf markcap.jar MarkCap*.class`):
  - Mapper (`Mapper<LongWritable,Text,IntWritable,BytesWritable>`): in `cleanup()` emits `markcap.n` records `(IntWritable(0), BytesWritable(new byte[markcap.vlen]))`. Raw value length = vlen + 4 (`BytesWritable.java:192-195`), key raw length 4.
  - Reducer (`Reducer<IntWritable,BytesWritable,IntWritable,LongWritable>`): `pause("A")`; `MarkableIterator it = new MarkableIterator(values.iterator()); it.mark();` iterate all (c1); `pause("B")`; `it.reset(); pause("C")`; iterate all (c2); write `(key, c1*1_000_000 + c2)`. `pause(tag)` prints `MARKCAP-PAUSE-<tag>` to stderr, then sleeps `markcap.pause.ms` (default 60000) calling `context.progress()`.
  - Input: one HDFS file with one line (one map task).

> **Amendment A6 (2026-11-25, stage-4 audit, before any reading) — B3a on the stage-4 node.** Node `pc82`, run folder
> `$R` (A1). No `mvn package -Pdist` on the copied tree: the case changes no source, so `$HADOOP_HOME=$R/hadoop` is a
> `cp -a` of the node's built 3.4.2 distribution (`environment.md` §4; same build). `hadoop-env.sh` adds `JAVA_HOME` (JDK 8),
> `HADOOP_PID_DIR=$R/pids`, `HADOOP_LOG_DIR=$R/logs/daemons`, `HADOOP_HEAPSIZE_MAX=1g`; `HADOOP_CONF_DIR=$R/conf` (a
> `cp -r` of `etc/hadoop` with the B3a settings, `hadoop.tmp.dir=$R/tmp`). Log aggregation stays off (default), so
> container logs are read from `$R/nm-logs/<app>/<container>/`. `markcap.jar` is compiled from `harness/MarkCap.java` with
> JDK 8 `javac -cp $(hadoop classpath)`; `MarkCap` implements `Tool` so `-D` options are parsed. The fixed job settings
> of B3b are passed on every job exactly as written (reduce `-Xmx1536m`; the JDK 8 default collector, ParallelGC on these
> nodes, is confirmed from inside the task, A7).

**B3b. Knobs.** Per job on the command line (no restart): `-D mapreduce.reduce.markreset.buffer.size=<S>` or `-D mapreduce.reduce.markreset.buffer.percent=<p>`.

| Run | knob | shape (vlen, n) |
|---|---|---|
| C0 | defaults (percent 0.0, size unset) | small (1,015, 131,072) |
| C1 | size 67,108,864 | small (1,015, 131,072) |
| C2 | size 67,108,864 | half (524,287, 300) |
| C3 | size 16,777,216 | half (524,287, 300) |
| C4 | percent 0.0625, size unset | small (1,015, 131,072) |
| C5 | size 67,108,864 | small (1,015, 30,000) — group fits, no spill |

vlen 1,015 → raw value 1,019 → r = 1,027; vlen 524,287 → raw value 524,291 → r = 524,300 (same shapes as B2).
Fixed job settings: `-D mapreduce.job.reduces=1 -D mapreduce.reduce.memory.mb=2048 -D mapreduce.reduce.java.opts=-Xmx1536m -D mapreduce.map.memory.mb=1536 -D mapreduce.map.java.opts=-Xmx1024m -D mapreduce.task.io.sort.mb=256 -D mapreduce.map.output.compress=false`.

**B3c. Workload.** `yarn jar markcap.jar MarkCap <knobs> -D markcap.n=<n> -D markcap.vlen=<vlen> /markcap/in /markcap/out-<run>`. One key group of 134.6 MB (small) or 157.3 MB (half) — both > 2 × 64 MiB, so the cache must fill and spill (except C5: 30.8 MB < 64 MiB). Duration ≈ 5 min per run including three 60 s pauses.

**B3d. Observables and instruments.**
- Reduce JVM pid: `jps -l | grep YarnChild` during the reduce (single YarnChild then); confirm with `ps -o args` showing `attempt_..._r_000000_0`.
- Live `byte[]` bytes: `jcmd $PID GC.class_histogram | awk '$4=="[B"{print $3}'` at each pause (histogram forces a full GC, live objects only). Retained cache ≈ `[B`(B) − `[B`(A).
- Heap after GC: `jstat -gc $PID` (OU + EU + S0U + S1U) at each pause; `VmRSS` from `/proc/$PID/status` (context only).
- maxSize: reduce container `syslog` line `Created a new BackupStore with a memory of <n>` (`$R/nm-logs/application_*/container_*_000003/syslog` or `yarn logs -applicationId`); spill start: `Created file: output/backup_0_0.out`.
- Disk at pause C (spill writer closed by `reset()`): `find $R/nm-local -name 'backup_*.out' -printf '%s\n' | paste -sd+ | bc`.
- Correctness: output value = n × 1,000,001.
- Pause detection: poll `$R/nm-logs/.../stderr` for `MARKCAP-PAUSE-<tag>`.
Not observable directly: which arrays belong to the cache (inferred by the A→B delta).

> **Amendment A7 (2026-11-25, stage-4 audit, before any reading) — B3d instruments.** (i) `BackupStore` logs under
> `org.apache.hadoop.mapred`, so R1 (`Created a new BackupStore with a memory of`) and `Created file: output/backup_0_0.out`
> are in the reducer container's `syslog`; `syslog.shuffle` is copied too (case-notes lesson 10). Both are read from
> `$R/nm-logs/` (A6), not with `yarn logs`. (ii) JDK 8 `jcmd`/`jstat`; the reduce JVM is the `YarnChild` whose arguments
> hold the container id of the stderr that printed the pause tag. (iii) Disk is read at pause C (writer closed by
> `reset()`) **and** after the job; the B3f "disk at C" reading is the pause-C size of `backup_*.out` (no `.crc`). (iv)
> Clocks: node shell MST, daemon and container log lines UTC (case-notes lesson 9). (v) **Added to the job (instrument
> only; BackupStore unchanged):** the reducer prints `MARKCAP-INSTR maxMemory=… gc=…` at setup; `MARKCAP-HEAP-<tag>
> used=…` (heap used after `System.gc()`) at each pause (informative only); and, with the same DEBUG capture as A2 (iv),
> one `MARKCAP-DBG611 No space available. Available: X MinSize: Y` line per true branch of `:611`, and the
> `Reserving:`/`Unreserving:` counts in `MARKCAP-RESULT`. Predicted `:611` operands (A3 model with the first record
> copied through `getOutputStream`, same r): C0 Available 0 MinSize 1,045; C1 433 / 1,045; C2 520,478 / 524,318; C3
> 523,358 / 524,318; C4 from `sim611.py <M> 1027 131072`; C5 none. (vi) Δ = `[B` total bytes of the class histogram at
> pause B minus the one at pause A of the same run.

**B3e. Procedure.**
1. Build distribution, write configs (B3a), `hdfs namenode -format`, `start-dfs.sh`, `start-yarn.sh`; `hdfs dfs -mkdir -p /markcap/in && echo x | hdfs dfs -put - /markcap/in/one.txt`.
2. For each run C0–C5: launch the job in the background; when `MARKCAP-PAUSE-A` appears, take histogram + jstat; same at B; at C also run the `find` for disk; after completion, record `maxSize` from syslog and check the output count. `hdfs dfs -rm -r /markcap/out-<run>` afterwards.
3. Wait for the app's local dirs to clear (or remove `$R/nm-local/usercache/*/appcache/*` after the run) before the next run.
4. Cleanup (B4).

> **Amendment A8 (2026-11-25, stage-4 audit, before any reading) — B3e start and stop.** SSH to `localhost` fails on the
> nodes (case-notes lesson 13), so step 1 is `hdfs namenode -format -nonInteractive`, then `hdfs --daemon start namenode`,
> `hdfs --daemon start datanode`, `yarn --daemon start resourcemanager`, `yarn --daemon start nodemanager` from
> `$R/hadoop` with `HADOOP_CONF_DIR=$R/conf`, then `hdfs dfsadmin -safemode wait`. Step 2 is scripted
> (`harness/cluster-run.sh`): it polls the reducer's `stderr` for each pause tag and samples within the pause; runs in the
> order C0, C1, C2, C3, C4, C5; after each run it copies the app's container logs and removes the app's
> `$R/nm-local/usercache/<user>/appcache/<app>` once read (step 3). Step 4 / B4: each daemon is stopped with
> `--daemon stop`; `ps -u <user>` (not `jps` alone) must list no Java process with `$R` in its arguments; bulk data
> (`src`, `hadoop`, `nn`, `dn`, `tmp`, `nm-local`, `nm-logs`, `job`) is deleted, small logs are kept.

**B3f. Predictions.** (Δ = `[B`(B) − `[B`(A), ± 8 MB for IFile/merge buffers and GC timing.)

| Run | maxSize (log) | Δ heap | disk at C |
|---|---|---|---|
| C0 | 0 | ≈ 0 | ≈ 134.6 MB (all 131,072 records) |
| C1 | 67,108,864 | ≈ 67.2 MB | ≈ 67.5 MB (65,729 records) |
| C2 | 67,108,864 | ≈ 133.2 MB (≈ 1.98 × S) | ≈ 90.7 MB (173 records) |
| C3 | 16,777,216 | ≈ 32.5 MB (≈ 1.94 × S) | ≈ 141.0 MB (269 records) |
| C4 | ⌊0.0625 × maxMemory(-Xmx1536m)⌋, ≈ 85–96 MB | ≈ maxSize × 1.001 | ≈ 134.6 MB − maxSize |
| C5 | 67,108,864 | ≈ 30.8 MB | 0 (no `backup_*.out`) |

Relations: Δ(C1) ≈ Δ(C5)+36 MB only up to S, i.e. C1 stops at ≈ S although its group is 4.4× larger; Δ(C2)/Δ(C3) ≈ 4.1; all outputs = n × 1,000,001.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Δ follows the table; disk > 0 exactly when group > budget | Claim confirmed in real daemons |
| Δ(C1) ≈ group size (≈ 135 MB) or no spill file in C1–C4 | Claim refuted: the knob does not cap the cache |
| Δ(C1) ≈ Δ(C0) | Claim refuted: knob has no effect on held heap (or cache not used) |
| Δ(C2) ≈ 67 MB (≈ S) | Cap tighter than traced; positive stands, tail-retention analysis wrong |
| Δ(C5) not ≈ 30.8 MB | Instrument does not see the cache; reading of C1–C4 not valid |
| Reduce OOM or output count wrong | Run invalid; rerun with larger -Xmx |

> **Amendment A9 (2026-11-25, stage-4 audit, before any reading) — B3f/B3g made decidable.**
> - "**± 8 MB**" means \|Δ − cell\| ≤ 8,000,000 B, with cells C0 0; C1 67,200,000; C2 133,200,000; C3 32,500,000; C4
>   1.001 × M; C5 30,800,000. (The A3 model gives C1 67,174,016, C2 133,165,372, C3 32,504,956, C5 31,457,280 — C5 counts
>   the open 30th block as a whole 1 MiB array — each inside its cell's tolerance, so the cells stand.)
> - **maxSize (R1):** C1, C2, C5 = 67,108,864; C3 = 16,777,216; C0 = 0, exactly. C4 = `(int)(maxMemory × 0.0625f)` with
>   maxMemory from `MARKCAP-INSTR`; B3f's "≈ 85–96 MB" is informative.
> - **Disk at C:** \|disk − D\| ≤ 1,048,576 B with D = (n − in-memory) × r + 6 from the model: C0 134,610,950; C1
>   67,503,689; C2 90,703,906; C3 141,036,706; C4 from `sim611.py`; C5 no `backup_*.out` at all.
> - **Row 1 ("Δ follows the table …") needs, for all six runs:** maxSize as above; Δ within ± 8 MB of its cell; disk as
>   above; `Created file: output/backup_0_0.out` in the syslog of C0–C4 and not in C5; output value = n × 1,000,001; and
>   the line-611 evidence of A7 (v): exactly one `MARKCAP-DBG611` line in each of C0–C4 with the predicted Available and
>   MinSize, none in C5. If a run captured no BackupStore DEBUG output at all (no `DBG611`, `dbgReserving` = 0 and
>   `dbgUnreserving` = 0), that is an instrument gap: recorded, and row 1 then rests on the spill evidence for that run.
>   The relations (Δ(C2)/Δ(C3) ≈ 4.1, Δ(C1) ≈ Δ(C5) + 36 MB) are informative; the per-run cells decide.
> - **Added rows:**
>
> | Observation | Meaning |
> |---|---|
> | 75,000,000 < Δ(C2) < 125,200,000 | Overshoot smaller than traced but larger than S: cap holds; Not confirmed as stated (effect: caps) |
> | Δ(C2) ≤ 75,000,000 | B3g row 4 ("≈ 67 MB (≈ S)"): Not confirmed as stated (effect: caps), as in A5 |
> | Δ(C1) ≥ 120,000,000, or no `backup_*.out` in C0–C4 | B3g row 2: refuted |
> | \|Δ(C1) − Δ(C0)\| < 8,000,000 | B3g row 3: refuted |
> | Δ(C5) outside 30.8 MB ± 8 MB, or a spill file in C5 | B3g row 5 (instrument does not see the cache, or C5 is not the no-spill control): Not confirmed |
> | A `MARKCAP-DBG611` line with Available ≥ MinSize, or none in a run of C0–C4 whose other BackupStore DEBUG lines were captured | The spill is not caused by line 611: Not confirmed for this check |
> | C4's maxSize ≠ `(int)(maxMemory × 0.0625f)` | Knob wiring differs from the trace: Not confirmed |
> | Any other reading out of tolerance (e.g. disk, one Δ) | Not confirmed (no matching row) |
>
> `[B` at pause A and the `syslog.shuffle` / `syslog` merge lines are recorded to show the shuffle's map output is no longer
> held in memory at the samples (B3h).

**B3h. Controls.** C0 (budget 0) is the same workload with no cache; C5 is a positive control showing the instrument sees cache growth (Δ follows group size when the group fits); C1 vs. C5 shows the stop is due to the budget, not the workload. Single reducer and single key avoid mixing several `BackupStore`s; baseline A is taken inside the same reduce call after shuffle buffers are released.

**B4. Risks and cleanup.**
- Unit tier: ≤ 160 MB per run in `target/test-dir`; delete after each run; build only in the local copy.
- Cluster tier: ≤ 1 GB HDFS data, ≤ 0.5 GB spill under `$R/nm-local` per run; all under `$R` on local disk. Ports 9000, 9870, 9864-9867, 8088, 8030-8033, 8040-8042, 13562 — check they are free (`ss -ltn`) or move them. Container memory ≤ 2 GB reduce + 1.5 GB map + 1.5 GB AM within 6 GB.
- Cleanup: `stop-yarn.sh; stop-dfs.sh; mapred --daemon stop historyserver` (if started), `jps` must list no `NameNode`, `DataNode`, `ResourceManager`, `NodeManager`, `YarnChild`, `MRAppMaster`; kill any leftover by pid; `rm -rf $R`.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/BackupStore.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/util/ConfigUtil.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/ReduceContextImpl.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/Reducer.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MarkableIterator.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/InMemoryReader.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Merger.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/IFile.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Task.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/ReduceTask.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/TaskAttemptID.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/JobContext.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRConfig.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/YarnChild.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/TestValueIterReset.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/DataOutputBuffer.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/WritableUtils.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/BytesWritable.java
- hadoop-common-project/hadoop-common/src/site/markdown/DeprecatedProperties.md
- hadoop-project/pom.xml

## D. Stage-4 feedback

Audit amendments A1–A9 above (2026-11-25, before any reading; frozen sha256 `dbb2814d…99da7a3`).

- **D1 (2026-11-25, stage-4 run 1 on `pc82`; results `results/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous.md`).**
  Unit **Confirmed — caps** (B2g row 1): every B2f cell exact in two reps; every spill started by a `:611` refusal
  (`No space available. Available: X MinSize: Y`, X as A3); 64 MiB with half-block records holds 133,165,372 B
  (1.984 × size) while the budget accounts 66,588,386 B. Cluster **Not confirmed** under A9's frozen row "C4's maxSize ≠
  (int)(maxMemory × 0.0625f)": R1 96,239,616 vs 89,489,408 from the `maxMemory()` printed at reducer setup; every other
  row-1 requirement met (Δ 67.2 / 133.2 / 32.5 / 96.4 / 31.5 MB for C1–C5, C0 ≈ 0; disk byte-exact; `:611` lines as
  predicted). Outcome class **weak true positive** (true positive if the C4 miss is accepted as an instrument-timing
  artefact — open call in the results file §8).
- **D2 (feedback to stage 3).** (i) B1 and A3 step 6 hold as traced; the ≈ 2× overshoot needs no adversarial mix —
  uniform values of 512–1024 KiB raw size suffice. (ii) The percent knob is evaluated against `Runtime.maxMemory()` at
  `BackupStore` construction, which under ParallelGC is Xmx minus the *current* survivor capacity and can grow during
  the task (here 1,431,830,528 → 1,539,833,856 B at `-Xmx1536m`); a design that predicts maxSize from `maxMemory()`
  should read it at `mark()` (or from the R1 log line), not at task setup. (iii) `:601` refuses only the first block at
  maxSize 0 inside `reinitialize()`; every refusal of a record is `:611`.
