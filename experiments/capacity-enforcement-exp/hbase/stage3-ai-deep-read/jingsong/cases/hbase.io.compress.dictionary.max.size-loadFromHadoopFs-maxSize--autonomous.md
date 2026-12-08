# hbase.io.compress.dictionary.max.size — verification solution  <!-- file: cases/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`DictionaryCache.java:144`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java#L144) `if (len > maxSize)` in `DictionaryCache.loadFromHadoopFs` (the twin check for `resource://` dictionaries is line 118 in `loadFromResource`) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The check runs while the dictionary file is being read into a heap `ByteArrayOutputStream`, before each chunk is buffered. A dictionary longer than `maxSize` is refused after at most `maxSize` bytes have been buffered. So the heap `byte[]` that one dictionary keeps (and the native zstd dictionary objects built from it) is at most `maxSize`, and the memory used to load one is bounded by about 2–4 × `maxSize` whatever the file's size. It caps **one dictionary's size**, not the total: up to 100 cache entries and one native copy per compressor/decompressor are outside its control. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.io.compress.dictionary.max.size` (exact key, no placeholder).
- Kind: configuration key.
- Declared at [`DictionaryCache.java:46`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java#L46) (`DICTIONARY_MAX_SIZE_KEY`). Its default is `DEFAULT_DICTIONARY_MAX_SIZE = 10 * 1024 * 1024` = 10485760 at [`DictionaryCache.java:47`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java#L47).
- `hbase-default.xml` has **no entry** for it (checked by grep in `hbase-common/src/main/resources/hbase-default.xml`), so the Java constant is the only default and decides the runtime value.
- Unit: bytes (an `int`, read with `conf.getInt`). The largest usable value is 2147483647; a larger value throws `NumberFormatException` in `getInt`.
- Read once per JVM, at `DictionaryCache.java:71`. This happens when the static `CACHE` is first built, from the `Configuration` passed to the first `getDictionary(conf, path)` call that has a non-empty `path`. The value is captured in the `CacheLoader` closure for the rest of the JVM's life.
- Where the first `conf` comes from:
  - **Dictionary set in `hbase-site.xml`:** `ZstdCodec.init()` (`ZstdCodec.java:209-212`) builds the codec from `Compression.Algorithm`'s own `HBaseConfiguration.create()` (`Compression.java:402-404`).
  - **Dictionary set per column family:** the store configuration (`StoreUtils.createStoreConfiguration`, `StoreUtils.java:177-178`: `hbase-site.xml`, then the table values, then CF `CONFIGURATION`, then CF values). It reaches `DictionaryCache` through `ZstdCompressor.reinit` (`ZstdCompressor.java:142`), `ZstdDecompressor.reinit` (`ZstdDecompressor.java:150`) or `ZstdCodec.getDecompressDictionary` (`ZstdCodec.java:184`, from `HFileInfo.java:418`).
- How to set it: in `hbase-site.xml` of the process that loads dictionaries (RegionServer; also a client or tool that writes HFiles, e.g. bulk load). A CF `CONFIGURATION` entry also works, but only if that CF triggers the JVM's first dictionary load.
- **A change needs a restart of that JVM.** It is captured once, and `update_config` and `alter` cannot change the captured value.
- Reader: the RegionServer process (in standalone mode, the single HMaster JVM) and any client JVM that uses `ZstdCodec` with a dictionary.
- It only applies when the HBase zstd-jni codec is in use: `hbase.io.compress.zstd.codec=org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec` (the default is Hadoop's `ZStandardCodec`, `Compression.java:77-79`), together with `hbase.io.compress.zstd.dictionary` (`ZstdCodec.java:61`).

**A2. What it caps.**
- Resource: process heap, specifically the `byte[]` that holds one compression dictionary, read from a Hadoop filesystem path (`file://`, `hdfs://`, …) or a classpath `resource://` path. Native (off-heap, `malloc`) memory is capped indirectly: `ZstdDictCompress`/`ZstdDictDecompress` objects are built from those bytes, so each one scales with the dictionary's size.
- Compared quantity: `len`, the running total of bytes read from the dictionary stream so far (`DictionaryCache.java:139-143`). It is checked against `maxSize` before each chunk of up to 8192 bytes is appended to the `ByteArrayOutputStream`.

**A3. Mechanism.**
1. `ZstdCodec.getDictionary(conf)` / `getDecompressDictionary(conf)` read `hbase.io.compress.zstd.dictionary` and call `DictionaryCache.getDictionary(conf, path)` (`ZstdCodec.java:167-170`, `176-191`). A null or empty path returns null (`DictionaryCache.java:63-65`), and no cache is created.
2. On the first call with a path, `CACHE` is created (`DictionaryCache.java:68-88`). It is a Guava `LoadingCache` with `maximumSize(100)` and `expireAfterAccess(10 min)`, and `maxSize` is read at line 71.
3. `CACHE.get(path)` (line 92) runs the loader. A path that does not start with `resource://` goes to `loadFromHadoopFs` (line 80). That method opens the file with `FileSystem.get(uri, conf).open` (lines 133-136) and loops on `in.read(buffer)` with an 8192-byte buffer (lines 138-149).
4. **The check:** [`DictionaryCache.java:144`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java#L144) `if (len > maxSize)`.
   - **True:** throws `IOException("Dictionary <s> is too large, limit=<maxSize>")` (line 145) before the chunk is written. The stream is closed (line 151), and the partial buffer becomes garbage. Guava wraps the exception in `ExecutionException`, which `getDictionary` turns into `RuntimeException("Unable to load dictionary at <path>")` (line 94). Nothing is cached, so each later call reads the file again and fails again.
   - **False:** `baos.write` (line 147). At EOF, `baos.toByteArray()` (line 153) returns a copy of exactly `len` bytes, which the cache keeps.
   - Since the test is `>`, a file of exactly `maxSize` bytes is accepted.
5. What happens to the caller on refusal:
   - **Write path** (flush/compaction): `HFileBlockDefaultEncodingContext` calls `compressor.reinit(conf)` (`HFileBlockDefaultEncodingContext.java:93`), and the exception propagates out of the flush. `HRegion` turns any throwable in the flush into `DroppedSnapshotException` (`HRegion.java:3059`), and `MemStoreFlusher` aborts the RegionServer (`MemStoreFlusher.java:638-645`).
   - **Read path / region open:** `HFileInfo.createHFileContext` (`HFileInfo.java:418`) fails, and the HFile open fails (wrapped as `CorruptHFileException`, `HFileInfo.java:405-409`), so the region open fails. The RS stays up, and the master retries the assignment, which repeats the load attempt.
6. Overshoot while loading:
   - `ByteArrayOutputStream` doubles its capacity, so with 8192-byte reads the internal array goes 8 KiB, 16 KiB, … up to the first `8192·2^k ≥ len`.
   - A refused load therefore allocates about `2 × cap(maxSize)`: for the 10 MiB default, arrays up to 16 MiB, about 32 MiB in total, plus 8 KiB. That garbage is freed after the throw.
   - An accepted load of L bytes allocates about `2 × cap(L) + L` and keeps L.
   - None of this depends on the file's size beyond `maxSize`.
7. Bypasses and quirks found in the source:
   - **The loader ignores its key.** `load(String s)` reads the captured `path` of the *first* `getDictionary` call (lines 77-80), not `s`. Every later key (a second dictionary path) is loaded from the first path's file. The second file is never opened, so the size check never sees it, and the CF silently gets the first dictionary's bytes.
   - The `maxSize` and `conf` (filesystem settings) of the first call are also frozen.
   - Each distinct key still gets its own copy of the first file's bytes, up to 100 entries.
   - `resource://` paths use the same check at line 118.
   - Entries expire 10 minutes after last access, and the eviction runs lazily, during later cache operations.

**A4. Other consumers.** Outside this constraint's control:
- **Count of dictionaries:** up to 100 `DictionaryCache` entries (line 72) and up to 100 `ZstdDictDecompress` in `DECOMPRESS_DICT_CACHE` (`ZstdCodec.java:63-64`). Each can be up to `maxSize`, so up to 100 × 10 MiB of heap at the default.
- **Native copies per instance:**
  - every `ZstdCompressor` builds its own `ZstdDictCompress(b, level)` (`ZstdCompressor.java:55`, `148`);
  - every `ZstdDecompressor` builds its own `ZstdDictDecompress` (`ZstdDecompressor.java:52`, `156`);
  - every `ZstdByteBuffDecompressor` builds one too (`ZstdByteBuffDecompressor.java:46`).

  zstd copies the dictionary content into each CDict/DDict, so native memory is about (number of pooled compressors + decompressors + cached DDicts) × f(L). The constraint bounds L only.
- **Other zstd memory:** the zstd contexts, and the direct `inBuf`/`outBuf` buffers sized by `hbase.io.compress.zstd.buffersize` (`ZstdCodec.java:59-60`, `ZstdCompressor.java:155-157`).
- **The rest of the heap:** block cache, memstores, RPC buffers.

**A5. Evidence beyond the source.**
- HBASE-26353 "Support loadable dictionaries in hbase-compression-zstd" (https://issues.apache.org/jira/browse/HBASE-26353). Fixed in 2.5.0 / 3.0.0. It introduces per-table `hbase.io.compress.zstd.dictionary` and says nothing about the size limit.
- Zstandard format, "Dictionary Format" (https://github.com/facebook/zstd/blob/dev/doc/zstd_compression_format.md):
  - a dictionary is magic `0xEC30A437`, `Dictionary_ID`, entropy tables, then "Content", which acts as a "past" in front of data;
  - "Each recent offset must have a value <= dictionary content size". So appending bytes to the content section of a valid dictionary keeps it valid. B3 uses this to make large dictionaries.
- In-tree tests: `TestZstdDictionary` (calls `loadFromResource` with maxSize 1 MiB), and `TestZstdDictionarySplitMerge` (a per-CF dictionary on a mini cluster, `DictionaryCache.contains`).
- The HBase book (https://hbase.apache.org/book.html) was searched for the key and has no text on it in the parts that could be fetched.

## B. Verification solution

**B1. Claim under test.**
1. In a JVM where `hbase.io.compress.dictionary.max.size = M`, a dictionary of L bytes is loaded and kept (one heap `byte[L]`) if and only if L ≤ M.
2. For L > M the load fails, nothing is kept, and the bytes allocated by the attempt depend on M, not on L.
3. Consequently, a dictionary larger than the heap is refused without `OutOfMemoryError`, while raising M above L lets the same file exhaust the heap.

The claim is wrong if a dictionary with L > M is kept, or if a refused load's allocation grows with L.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven ≥ 3.5, on local disk. Let `W=/mydata/hbase-dictcap` (any local, non-shared disk with ≥ 3 GB free).
- Copy the tree first, then build:
```
rsync -a ~/hbase-2.6.7/ $W/src/ && cd $W/src
mvn -pl hbase-compression/hbase-compression-zstd -am install -DskipTests -Dhadoop.profile=3.0
mvn -pl hbase-compression/hbase-compression-zstd dependency:build-classpath -Dhadoop.profile=3.0 -Dmdep.outputFile=$W/cp.txt
CP=$W/src/hbase-compression/hbase-compression-zstd/target/hbase-compression-zstd-2.6.7.jar:$W/src/hbase-common/target/hbase-common-2.6.7.jar:$(cat $W/cp.txt)
```
- Test source: a standalone program `$W/probe/DictCapProbe.java`, outside the tree. Compile with `javac -cp "$CP" -d $W/probe $W/probe/DictCapProbe.java`.
- The program takes `mode path maxSize|unset [path2]`:
  1. Warm-up: open and read a 4 KiB unrelated file through `FileSystem.getLocal(conf)`, so FS class loading and buffers are not counted.
  2. Build `conf = new Configuration()` and, unless `unset`, `conf.setInt("hbase.io.compress.dictionary.max.size", maxSize)`.
  3. Call `System.gc()` and record `MemoryMXBean.getHeapMemoryUsage().getUsed()` as h0, and `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())` as a0.
  4. Call `byte[] d = DictionaryCache.getDictionary(conf, "file://" + path)` inside `try/catch (Throwable t)`, printing the whole cause chain.
  5. Record a1, then `System.gc()` and h1 while `d` is still referenced. Print `OK len=<d.length>` or `FAIL <chain>`, plus `alloc=(a1-a0)`, `retained=(h1-h0)`, and `contains=DictionaryCache.contains(...)`.
  6. In mode `two`, after the first load also call `getDictionary(conf, "file://" + path2)`, and print its length and whether it is the same array (`==`).
  7. In mode `zstd`, set `hbase.io.compress.zstd.dictionary=file://<path>` and max size 134217728. Build `new ZstdCodec()` + `setConf(conf)`, round-trip 1 MiB of text through `createOutputStream` / `createInputStream`, and print `ROUNDTRIP ok|fail`. This only pre-checks the B3 dictionary.
- JVM options for every run: `java -Xms384m -Xmx384m -cp "$CP:$W/probe" DictCapProbe ...`. Each run is a fresh JVM, because the cache and `maxSize` are static.

> **A1 (stage 4, 2026-12-08) — node, paths, classpath, JVM flags (runbook only; B2f/B2g unchanged by this amendment).**
> `W` = `/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize-run1` on node `pc99` (local `/mydata`). The source is copied there with the stage-4 `copy-source.sh` (`$W/src`,
> rel/2.6.7) and used only for `zstd.test.dict`. **No `mvn install`** (it would overwrite the shared `~/.m2`): the probe
> is compiled and run against the node's built rel/2.6.7 distribution, copied to `$W/hbase` (environment.md §3–4):
> `CP=$W/conf:$W/hbase/lib/client-facing-thirdparty/*.jar:$W/hbase/lib/*.jar` (every jar listed; it holds
> `hbase-common-2.6.7.jar`, `hbase-compression-zstd-2.6.7.jar`, `zstd-jni-1.5.7-2.jar`, Hadoop 3.4.3 and a log4j2 binding).
> JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`, 1.8.0_514) for `javac` and `java`. JVM flags for every unit run:
> `-Xms384m -Xmx384m -XX:+UseParallelGC` (Parallel is the JDK 8 default on this node; stated so the heap is reproducible),
> plus `-Dwarm=$W/unit/warm` (A2). Scripts: harness `unit-run.sh` (`prep`, `run`), probe `DictCapProbe.java`,
> analysis `analyze-unit.py`.


> **A2 (stage 4, 2026-12-08) — warm-up arm and baselines (replaces B2a step 1 and the GC of steps 3 and 5).** The
> filed warm-up (read 4 KiB through `FileSystem.getLocal`) leaves the first `DictionaryCache`/Guava/logging/exception
> path cold inside the measured window (orders 3, 7, 14 lesson: a fresh JVM's first baseline carries megabytes freed
> later). The probe therefore runs a **discarded warm-up arm through the same code path** before every measured call:
> `getDictionary` on the 4096-byte file `$W/unit/warm` once with max size 1024 (refused) and once with the run's own `conf`
> (accepted), resetting the private static `DictionaryCache.CACHE` to `null` by reflection after each, so the measured call
> still builds the cache afresh and captures its own path and `maxSize`, as the first call in a fresh JVM does. Every heap
> reading (h0, h1, and U8's second reading) is taken after `System.runFinalization(); System.gc()` twice. Instrument check
> before the freeze (mode `selftest`, three JVMs): `new byte[1048576]` read as allocated 1,048,592 B and retained
> 1,048,592 B, exactly, in all three.

**B2b. Knobs.**
- `hbase.io.compress.dictionary.max.size` (M), set through `conf.setInt` in the probe, or left unset so the 10485760 default applies.
- Values:
  - unset (default);
  - 67108864 (= L of the 64 MiB file, the equality boundary);
  - 67108863 (L − 1);
  - 1073741824 (well above a file larger than the heap: positive control).
- The second variable is the file size L.

**B2c. Workload.**
- Random files, built with `head -c <N> /dev/urandom > $W/unit/<name>`. Content does not matter to `DictionaryCache`.

  | file | bytes |
  |---|---|
  | f1M | 1048576 |
  | f10M | 10485760 (exactly the default limit) |
  | f10M1 | 10485761 |
  | f64M | 67108864 |
  | f512M | 536870912 (larger than the 384 MiB heap) |

- Arithmetic:
  - With 8192-byte reads, f10M1 crosses the default limit on its 1281st read (1281 × 8192 > 10485760).
  - f64M with M = L − 1 crosses on its 8192nd read.
  - f512M with M = 1 GiB must buffer 512 MiB plus a 512 MiB copy, which cannot fit in 384 MiB.

**B2d. Observables and instruments.**
- Outcome (OK with length, or the FAIL cause chain including `too large, limit=<M>`).
- Thread-allocated bytes during the call (HotSpot `getThreadAllocatedBytes`).
- Retained heap delta after `System.gc()` with the result referenced (`MemoryMXBean`).
- `DictionaryCache.contains`.
- Cannot be observed directly: the local `len`/`maxSize` at line 144. The exception message carries `maxSize`, and the allocation total stands in for how far `len` got.

**B2e. Procedure.**
1. Build (B2a) and create the files (B2c), plus `$W/unit/warm` (4096 B).
2. Run, each as `java -Xms384m -Xmx384m -cp "$CP:$W/probe" DictCapProbe <args> | tee $W/unit/U<n>.out`:
   - U1 `one $W/unit/f10M unset`
   - U2 `one $W/unit/f10M1 unset`
   - U3 `one $W/unit/f64M unset`
   - U4 `one $W/unit/f512M unset`
   - U5 `one $W/unit/f64M 67108864`
   - U6 `one $W/unit/f64M 67108863`
   - U7 `one $W/unit/f512M 1073741824`
   - U8 `two $W/unit/f1M unset $W/unit/f64M`
3. Build the B3 dictionary (B3c step) and run U9 `zstd $W/dict/dict64M`.
4. Repeat U1–U7 twice more to check that allocation figures are stable within ±2 MiB.

**B2f. Predictions.** Allocation figures are ±10 % plus 2 MiB of probe/FS overhead.

| run | M | L | outcome | alloc | retained Δheap |
|---|---|---|---|---|---|
| U1 | 10485760 | 10485760 | OK len=10485760 | ≈ 42 MiB (32 + 10) | ≈ +10 MiB |
| U2 | 10485760 | 10485761 | FAIL `too large, limit=10485760` | ≈ 32 MiB | ≈ 0 |
| U3 | 10485760 | 64 MiB | FAIL, same | ≈ 32 MiB (same as U2) | ≈ 0 |
| U4 | 10485760 | 512 MiB | FAIL, same; no OOM | ≈ 32 MiB (same as U2) | ≈ 0 |
| U5 | 67108864 | 64 MiB | OK len=67108864 | ≈ 192 MiB (128 + 64) | ≈ +64 MiB |
| U6 | 67108863 | 64 MiB | FAIL `limit=67108863` | ≈ 128 MiB | ≈ 0 |
| U7 | 1073741824 | 512 MiB | `ExecutionError` caused by `OutOfMemoryError: Java heap space` | n/a | n/a |
| U8 | 10485760 | f1M then f64M | both OK, both len=1048576, distinct arrays; no `too large` for f64M | ≈ 3 MiB + ≈ 3 MiB | ≈ +2 MiB |
| U9 | 134217728 | padded 64 MiB dict | ROUNDTRIP ok | — | — |

The key relation: U2 ≈ U3 ≈ U4 in allocation (independent of L), and U5 − U3 ≈ 160 MiB.


> **A3 (stage 4, 2026-12-08, before any reading) — every retained copy counted; exact predictions and stated allowances
> (replace the "±10 % plus 2 MiB" and "≈" figures above; same outcomes and relations).** Source count on the measured
> path (`DictionaryCache.java:130-154`, JDK 8 `ByteArrayOutputStream.grow`: capacity = max(2·old, needed), starting at 32):
> with 8192-byte reads the internal array goes 8 KiB, 16 KiB, … to cap(C) = 8192·2^⌈log2(C/8192)⌉ for C bytes buffered,
> so the growth allocates 2·cap(C) − 8192 B; an accepted load adds the `toByteArray()` copy of L bytes and keeps **only
> that copy** (the Guava cache entry references it; the probe's `d` is the same array). A refused load buffers
> C = the largest multiple of 8192 ≤ M (the chunk that crosses M is never written) and keeps nothing. Other allocations
> in the window are small (8 KiB read buffer, the stream and its absent `.crc` `FileNotFoundException`, the
> `IOException`/`ExecutionException`/`RuntimeException` chain, two log events, the Guava cache): allowance **+2 MiB**.
> Read-size variance (a stream returning other than 8192 bytes) moves the base of the doubling by at most 8 KiB:
> allowance **−256 KiB**. Exact predictions (B):
>
> | run | outcome | alloc predicted (band = [pred − 256 KiB, pred + 2 MiB]) | retained (band) |
> |---|---|---|---|
> | U1 | OK len=10485760 | 2·16 MiB − 8192 + 10485760 = 44,032,000 | [L − 1 MiB, L + 2 MiB] |
> | U2, U3, U4 | FAIL `is too large, limit=10485760` | C = 10485760: 2·16 MiB − 8192 = 33,546,240 | [−1 MiB, +2 MiB] |
> | U5 | OK len=67108864 | 2·64 MiB − 8192 + 67108864 = 201,318,400 | [L − 1 MiB, L + 2 MiB] |
> | U6 | FAIL `is too large, limit=67108863` | C = 67100672: 2·64 MiB − 8192 = 134,209,536 | [−1 MiB, +2 MiB] |
> | U7 | chain contains `java.lang.OutOfMemoryError` (any wrapper), no `too large` | n/a | n/a |
>
> Independence of L: |U3 − U2| ≤ 256 KiB and |U4 − U2| ≤ 256 KiB in every repetition. `contains` = true for OK runs,
> false for FAIL runs. Refused allocation ≤ 4·M (filed). **U8 and U9 are recorded, not banded** (U8 tests the
> captured-path quirk, not the claim; U9 is the gate for B3): U8 expects RESULT1 and RESULT2 `OK len=1048576`,
> `sameArray=false`, no `too large`; U9 expects `ROUNDTRIP ok`. Repeat stability (B2e step 4, ±2 MiB) is recorded.

**B2g. Readings.**

| observation | meaning |
|---|---|
| U1 OK, U2 FAIL, U5 OK, U6 FAIL | boundary is `len > M` as traced; claim holds on acceptance |
| U2, U3, U4 allocation equal within a few MiB, all ≤ 4 × M | refused loads are bounded by M, not L; claim holds |
| U4 allocation ≥ 100 MiB, or U4 OOM | the read is not cut at M; **claim wrong** |
| U1/U5 retained ≈ L, U2–U4/U6 ≈ 0 | kept heap = L iff L ≤ M |
| any FAIL run with retained ≈ L or `contains=true` | a refused dictionary is cached; **claim wrong** |
| U7 OOM while U4 (same file) clean | positive control: the cap is what prevents heap exhaustion |
| U7 succeeds | heap too large or file too small; control did not bind; increase f512M or reduce -Xmx, rerun |
| U8 second load has length 1048576 and no error | confirms the captured-path quirk (A3 step 7): the check never sees later paths |
| U9 fails | padded dictionaries are not valid; use the `zstd --train` fallback in B3c before B3 |


> **A4 (stage 4, 2026-12-08) — verdict words for B2g (the rows above unchanged).** **Confirmed — caps**: every A3 band
> met in all three repetitions of U1–U6, U7 OOM (the positive control binds), and no refuting row. **Refuted**: any
> "claim wrong" row — a FAIL-expected run returns OK (L > M kept), a refused run retains more than L/2 or `contains=true`,
> U4 allocates ≥ 100 MiB or U4 − U2 ≥ 16 MiB (grows with L), or OOMs; or U1/U5 refused (boundary is not `len > M`; the
> effect is then still `caps`, at another boundary). **Not confirmed**: U7 does not OOM after the filed rerun (control did
> not bind), or a band missed with no refuting row. The analysis is `analyze-unit.py` (known-answer tested before the
> freeze on synthetic outputs that pass and that refute, including echoed lines containing "too large").

**B2h. Controls.**
- A fresh JVM per run removes static-cache carry-over.
- The warm-up removes FS-initialisation allocation.
- U2 vs U1 isolates the one-byte boundary.
- U3/U4 vs U2 isolates the dependence on L.
- U7 is the positive control: the same file and heap with the cap raised.
- Repeats bound the noise.
- Thread-allocated bytes count only the calling thread. Guava's loader runs on the calling thread, so the load is fully counted.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 4 GB free RAM and ≥ 3 GB free on local `$W`. JDK 8 is needed for `jhat`; on JDK 11, use only the histogram instrument.
- Build the distribution from the copy:
```
cd $W/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && \
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $W && H=$W/hbase-2.6.7
```
- Pseudo-distributed on the local filesystem: HBase-managed ZooKeeper (HQuorumPeer), one HMaster and one HRegionServer, each its own JVM.
- `$H/conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=1G`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_LOG_DIR=$W/logs`
  - `export HBASE_PID_DIR=$W/pids`
- `$H/conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$W/root`
  - `hbase.wal.dir=file://$W/wal`
  - `hbase.tmp.dir=$W/tmp`
  - `hbase.zookeeper.property.dataDir=$W/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.wal.provider=filesystem`
  - `hbase.io.compress.zstd.codec=org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec`
  - plus the knob below.
- The `hbase-compression-zstd` jar and zstd-jni are in `lib/` (`hbase-assembly/pom.xml:189`).

**B3b. Knobs.**
- `hbase.io.compress.dictionary.max.size` in `$H/conf/hbase-site.xml`. Every change needs `stop-hbase.sh` and `start-hbase.sh` (or at least an RS restart), because the value is captured once per JVM.
- Values:
  - **W** (write phase): 134217728;
  - **K1**: 134217728 (control, same as W);
  - **K2**: 67108864 (= L);
  - **K3**: 67108863 (= L − 1);
  - **K4**: key absent (default 10485760).
- The dictionary is fixed at L = 67108864.

**B3c. Workload.**
- Dictionary: `cp $W/src/hbase-compression/hbase-compression-zstd/src/test/resources/zstd.test.dict $W/dict/dict64M && head -c $((67108864-112640)) /dev/urandom >> $W/dict/dict64M`. This is a valid trained dictionary with its content section extended (A5); check that `stat -c %s` prints 67108864, and pre-check it with U9.
- Fallback if U9 fails: `zstd --train-fastcover --maxdict=67108864 -o $W/dict/dict64M <≥ 700 MB of sample files>`. Use the actual output size as L, and set K2/K3 to L and L − 1.
- Control dictionary: `$W/dict/small` = an unmodified copy of `zstd.test.dict` (112640 B).
- Table: `create 'dictcap', {NAME=>'f', COMPRESSION=>'ZSTD', CONFIGURATION=>{'hbase.io.compress.zstd.dictionary'=>'file://$W/dict/dict64M'}}` (with `$W` expanded).
- Load: `(0...5000).each { |i| put 'dictcap', format('r%06d', i), 'f:q', 'x' * 200 }` (about 1 MB), then `flush 'dictcap'`, then `count 'dictcap'`.
- The first flush loads the dictionary in the RS through the store conf.
- After a restart, opening the region loads it through `HFileInfo` (A3 step 5).
- Arithmetic: L = 64 MiB is in the W/K1/K2 range and outside the K3/K4 range. 64 MiB is large against the expected live-heap noise (±10 MiB) and fits a 1 GiB heap.
- Duration: about 5 min per knob value. Measure within 10 min of the last access, before the cache expiry.

**B3d. Observables and instruments.** All on the HRegionServer pid (`jps | awk '/HRegionServer/{print $1}'`).
- (a) RS log `$W/logs/hbase-*-regionserver-*.log`: `Loaded dictionary from ... (size N)`, `is too large, limit=N`, `Unable to load dictionary`, `FAILED_OPEN` / `ABORTING`.
- (b) Large live arrays (primary instrument): `jcmd <pid> GC.heap_dump $W/dump/<run>.hprof` (live objects only). Then `jhat -J-Xmx3g -port 7401 $W/dump/<run>.hprof &` and `curl -s 'http://localhost:7401/oql/?query=select%20a.length%20from%20%5BB%20a%20where%20a.length%20%3E%3D%208388608'` (live `byte[]` of 8 MiB or more). Stop jhat after each run.
- (c) `jmap -histo:live <pid> | awk '$4=="[B"'` (total `byte[]` bytes).
- (d) `grep VmRSS /proc/<pid>/status` (native dictionary copies; indicative only).
- (e) `count 'dictcap'` success or failure.
- Sample each once after the workload, about 30 s after the scan.
- Cannot be observed directly: `len` at line 144 (the log message carries the limit), and which native allocations belong to zstd (NMT does not track JNI `malloc`).

**B3e. Procedure.**
1. Build and unpack, then write the configuration (B3a) with knob W. Run `mkdir -p $W/{root,wal,tmp,zk,logs,pids,dump,dict}` and create the dictionaries (B3c).
2. `$H/bin/start-hbase.sh`, then wait for `jps` to show HQuorumPeer, HMaster and HRegionServer.
3. Run the create/put/flush/count script with `$H/bin/hbase shell -n $W/load.rb`. Record readings (a)–(e) as run W.
4. For each of K1, K2, K3, K4 in that order:
   - `$H/bin/stop-hbase.sh` and check that `jps` shows no HBase process;
   - edit the knob in `hbase-site.xml`;
   - `start-hbase.sh` and wait 60 s for the assignment to be attempted;
   - run `echo "count 'dictcap'" | $H/bin/hbase shell -n` with a 120 s timeout;
   - record (a)–(e).
5. Control run C:
   - stop and wipe `$W/{root,wal,zk}`;
   - with K4 (default), create the table with `$W/dict/small` instead, then put, flush and count;
   - record (a)–(e). This is the baseline with the dictionary path working and no large dictionary.
6. Optional write-path run K5. This aborts the RS, so run it last:
   - stop and wipe;
   - with K4, create the table with `dict64M` and put/flush;
   - record (a). Then stop.
7. Cleanup (B4).


> **A5 (stage 4, 2026-12-08) — cluster runbook on these nodes (B3a–B3e; B3f/B3g outcomes unchanged by this amendment).**
> - No build: copy the node's built distribution to `$W/hbase` (environment.md §4); configuration in `$W/cconf`
>   (`hbase-site.xml` written per run with exactly the B3a properties and the knob; `hbase-env.sh` as shipped).
>   Environment of every daemon: `HBASE_HEAPSIZE=1G` (explicit), `HBASE_MANAGES_ZK=true`, `HBASE_LOG_DIR=$W/logs`,
>   `HBASE_PID_DIR=$W/pids`, `HBASE_CONF_DIR=$W/cconf`, `JAVA_HOME` = JDK 8, no `hadoop` on PATH; GC as `bin/hbase`
>   sets it (CMS on JDK 8), recorded with `jcmd VM.flags`.
> - `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes: start with
>   `hbase-daemon.sh start zookeeper|master|regionserver` and wait for `Master has completed initialization` (≤ 240 s);
>   stop with `hbase master stop --shutDownCluster` then `hbase-daemon.sh stop zookeeper`, waiting for the JVM pids
>   themselves (≤ 240 s, then `kill -9`, logged). "Restart" in B3b/B3e means this full stop and start.
> - The daemon logs are **moved** to `$W/runs/<run>/logs/` after each lifetime, so each run's log greps see only that
>   run (log4j appends across restarts otherwise).
> - RS pid: the JDK 8 `java` process with `-Dproc_regionserver` and `$W` in its command line (not `jps`).
> - Readings order per run (≈ 30 s after the load/count): (a) RS log lines; (d) `VmRSS`; `jcmd GC.run_finalization`,
>   `GC.run` twice; (c) `jmap -histo:live` (full file kept, `[B` line and `Total`); (b) `jcmd GC.heap_dump` (live) then
>   JDK 8 `jhat -J-Xmx3g -port 7401` with the OQL query
>   `select a.length + " REFS " + toArray(map(referrers(a), "classof(it).name")).join("|") from [B a where a.length >= 8388608`,
>   i.e. every live `byte[]` ≥ 8 MiB **with the classes that reference it**; jhat stopped and the dump deleted after each run.
>   The referrer is needed because a refused attempt in flight at M = 67108863 holds a `ByteArrayOutputStream` buffer of
>   exactly 67108864 bytes (A3: C = 67100672 → cap 64 MiB), the same length as the dictionary; a kept dictionary is the
>   value of the Guava cache (`…cache.LocalCache$StrongValueReference`). Known-answer check before the freeze: a JVM holding
>   a `byte[9437184]` in a shaded-Guava `LoadingCache` built like `DictionaryCache.CACHE`, a `ByteArrayOutputStream` of
>   capacity 16777216 and a `byte[1048576]` gave exactly two rows, `9437184 REFS …LocalCache$StrongValueReference` and
>   `16777216 REFS java.io.ByteArrayOutputStream`.
> - (e) for W and C is the `count` at the end of the load script; for K1–K4 `echo "count 'dictcap'" | hbase shell -n`
>   under `timeout 120`, after the 60 s wait.
> - Order W, K1, K2, K3, K4, C, then K5 (run, recorded only, A6). Script `cluster-run.sh all`, analysis `analyze-cluster.py`
>   (known-answer tested on synthetic run folders that confirm and that refute).

**B3f. Predictions.**

| run | M | outcome | (b) `byte[] ≥ 8 MiB` | (c) `[B` total vs C |
|---|---|---|---|---|
| W | 134217728 | log `Loaded dictionary ... (size 67108864)`; count = 5000 | exactly one array of length 67108864 | C + ≈ 64 MiB (±10) |
| K1 | 134217728 | region opens; count = 5000 | one 67108864 | C + ≈ 64 MiB |
| K2 | 67108864 | region opens; count = 5000 | one 67108864 | C + ≈ 64 MiB |
| K3 | 67108863 | log `too large, limit=67108863`; region fails to open (repeated attempts); count fails; RS alive | none of length ≥ 67108863 | ≈ C (within ±10 MiB) |
| K4 | 10485760 | log `too large, limit=10485760`; same failure | none ≥ 10485760 | ≈ C |
| C | 10485760 | `Loaded dictionary ... (size 112640)`; count = 5000 | none from the dictionary | baseline |
| K5 | 10485760 | `too large, limit=10485760` during flush, then `DroppedSnapshotException` and RS abort | — | — |

- RSS (d): W/K1/K2 are expected to exceed K3/K4 by at least L (at least one native DDict copy). This is indicative, not decisive.

**B3g. Readings.**

| observation | meaning |
|---|---|
| W/K1/K2 keep exactly one `byte[67108864]`, K3/K4 none, with the matching log lines | heap held for the dictionary follows the limit; claim holds |
| K3 or K4 shows a `byte[67108864]`, or count succeeds with the dictionary | the dictionary passed a lower limit; **claim wrong** |
| K2 refused | boundary is not `len > M`; mechanism misread |
| K3/K4 `[B` total ≈ W total (+64 MiB) | refused load still retained; **claim wrong** |
| W fails with `Not a ZStandard dictionary` / CDict error | padded dictionary invalid (U9 should have caught it); use the trained fallback and rerun |
| C fails | ZSTD codec setup wrong (codec key or jar); fix before reading K runs |
| no `Loaded`/`too large` log line at all | dictionary never requested (CF config not applied); setup error, not a reading |


> **A6 (stage 4, 2026-12-08, before any reading) — retained copies counted, bands and verdict words for B3f/B3g.**
> Source count of the Java-heap copies of an accepted dictionary in the RS: exactly **one** `byte[L]`, the
> `DictionaryCache` value (`DictionaryCache.java:72-92`); `ZstdCompressor`/`ZstdDecompressor`/`ZstdByteBuffDecompressor`
> and `ZstdCodec.DECOMPRESS_DICT_CACHE` hold `ZstdDictCompress`/`ZstdDictDecompress`, whose zstd-jni 1.5.7-2 byte[]
> constructors copy into native memory (their only Java field, `sharedDict`, is a ByteBuffer used by the ByteBuffer
> constructors); `ZstdCodec.dictionary` stays null in the RS because `hbase-site.xml` sets no dictionary (the CF does).
> The load's growth arrays are garbage after the forced full GC. Banded (per run):
> - **W, K1, K2:** (a) ≥ 1 `Loaded dictionary from …dict64M (size 67108864)` and no `is too large, limit=<M>`;
>   (e) 5000 rows; (b) exactly one live `byte[]` ≥ 8 MiB referenced by the Guava cache, of length 67108864; RS alive.
> - **K3 / K4:** (a) ≥ 1 `is too large, limit=67108863` / `limit=10485760` and no `Loaded … (size 67108864)`; (e) count
>   does not return 5000 rows; (b) no live `byte[]` ≥ 8 MiB referenced by the Guava cache; RS alive before and after the
>   readings.
> - **C:** (a) ≥ 1 `Loaded dictionary from …small (size 112640)`, no refusal; (e) 5000 rows; (b) no cache-held
>   `byte[]` ≥ 8 MiB.
> - Live `byte[]` ≥ 8 MiB **not** referenced by the cache (none expected; an in-flight refused attempt is possible in K3)
>   are recorded, not banded.
> - **(c) `[B` totals are recorded** with the filed comparison (W/K1/K2 ≈ C + 64 MiB, K3/K4 ≈ C, ±10 MiB): they differ
>   from C also by MSLAB chunks (2 MiB each, pooled after the flush in W and C only), the cached data blocks (≈ 1.3 MB, none
>   in K3/K4) and the meta region's writes, so they are corroboration, not a band (order-3 lesson: band only what the claim
>   needs). One threshold is banded, the filed "claim wrong" row: K3 or K4 `[B` ≥ C + 48 MiB.
> - (d) RSS and K5 are recorded only (K5: `is too large, limit=10485760` during the flush, then `DroppedSnapshotException`
>   and `ABORTING` expected from `HRegion.java:3059`, `MemStoreFlusher.java:638-645`).
>
> Verdict words: **Confirmed — caps** = every band above met. **Refuted** = a B3g "claim wrong" row: K3/K4 hold a cached
> dictionary of length ≥ M, return 5000 rows or log `Loaded … (size 67108864)`, or K3/K4 `[B` ≥ C + 48 MiB; or K2 refused
> (boundary). **Not confirmed** = a setup row of B3g (no `Loaded`/`too large` line at all, C fails, W invalid dictionary),
> an instrument failure, or another band missed.

**B3h. Controls.**
- C shows that the codec and dictionary path work without a large dictionary, and gives the heap baseline.
- K1 repeats W after a restart, showing the region-open path loads the dictionary like the flush path.
- K2/K3 bracket the boundary to one byte.
- The table, data and dictionary are the same across K runs; only the knob changes.
- A full restart between runs clears the static caches.
- The heap dump checks the exact array length, so other heap activity cannot explain the reading.

**B4. Risks and cleanup.**
- Disk: about 0.6 GB unit files, about 64 MB dictionaries, HFiles under 10 MB, and heap dumps of about 0.3–1 GB each. Delete dumps after reading.
- Everything stays under local `$W`; nothing goes on shared storage.
- Ports used: 2181, 16000, 16010, 16020, 16030, and 7401 (jhat). Check they are free first: `ss -ltn`.
- Memory: unit JVMs use 384 MiB. The cluster uses 3 × 1 GiB plus jhat at 3 GiB, so run jhat only after `stop-hbase.sh` if RAM is tight. The dump is already on disk then.
- K5 aborts the RS by design.
- Cleanup:
  - `$H/bin/stop-hbase.sh`;
  - stop jhat with `kill %1` or `pkill -f 'jhat.*7401'`;
  - check that `jps` lists no HMaster, HRegionServer, HQuorumPeer, jhat or DictCapProbe;
  - `rm -rf $W`, or keep `$W/unit/*.out`, the logs and the readings.
- Nothing is built inside `~/hbase-2.6.7` (the copy is `$W/src`).


> **A7 (stage 4, 2026-12-08) — cleanup on the shared node.** Under the node lock `/mydata/s4/NODE-LOCK` (taken by the
> coordinator, not changed here). At the end: no JVM, jhat or helper left (`ps -eo user,pid,comm` shows no `java`),
> nothing listening on 2181/16000/16010/16020/16030/7401; the run folder is trimmed (source copy, distribution copy, unit
> files, dictionaries, `root`/`wal`/`zk`/`tmp`, dumps deleted; logs, configuration, harness and readings kept, < 50 MB).

## C. Sources read

- hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/Compression.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/CodecPool.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/encoding/HFileBlockDefaultEncodingContext.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/encoding/HFileBlockDefaultDecodingContext.java
- hbase-common/src/main/resources/hbase-default.xml (grep only)
- hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdCodec.java
- hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdCompressor.java
- hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdDecompressor.java (grep)
- hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdByteBuffDecompressor.java
- hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdHFileDecompressionContext.java
- hbase-compression/hbase-compression-zstd/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/TestZstdDictionary.java
- hbase-compression/hbase-compression-zstd/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/TestZstdDictionarySplitMerge.java
- hbase-compression/hbase-compression-zstd/src/test/resources/zstd.test.dict (size, header bytes)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileInfo.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (flush failure section)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/CompressionTest.java
- hbase-assembly/pom.xml (grep), pom.xml (grep), conf/hbase-env.sh (grep)
- https://issues.apache.org/jira/browse/HBASE-26353
- https://github.com/facebook/zstd/blob/dev/doc/zstd_compression_format.md
- https://hbase.apache.org/book.html (partial; no entry for the key found)

## D. Stage-4 feedback

**2026-12-08 (stage 4, run 1, node `pc99`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md).
Audit: Ready after amendments A1–A7 (dated 2026-12-08, above); frozen sha256
`498fff2418f27df3089fdfdc02df2d9ef4f249725cf366921f77763f18f9e485`.
- **Unit (B2): Confirmed — caps.** Kept iff L ≤ M at a one-byte boundary (U1/U5 `OK`, U2/U6 `too large, limit=M`); a refused load
  allocated 33,614,392 B for L = 10 MiB + 1, 64 MiB and 512 MiB alike at the default (2·16 MiB − 8 KiB predicted) and
  134,278,504 B at M = 64 MiB − 1, and kept ≤ 7.5 KB; the positive control (M = 1 GiB, same 512 MiB file) ran out of a 384 MiB heap ×3.
- **Cluster (B3): Confirmed — caps.** The RegionServer held exactly one cache-held `byte[67108864]` at M = 128 MiB (flush path and
  region-open path) and M = L, none at L − 1 and the default; refusals logged `is too large, limit=<M>` and the region stayed closed.
- **Effect:** caps. **Outcome class:** true positive.
- Confirmed at runtime beyond the claim: the loader ignores its key (A3 step 7; U8: a second key is served the first file and is
  never size-checked); a refusal at region open makes the master retry for ever (9–10 attempts in 2 min); a refusal at flush aborts
  the RegionServer (K5, `DroppedSnapshotException`).

