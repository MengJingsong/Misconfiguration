# hbase.io.compress.dictionary.max.size — verification solution  <!-- file: cases/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`DictionaryCache.java:118`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java#L118) `if (len > maxSize)` in `DictionaryCache.loadFromResource` (the `resource://` branch; the same check for Hadoop filesystem paths is at `DictionaryCache.java:144` in `loadFromHadoopFs`) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the check counts the bytes read so far and throws before buffering more than `maxSize` bytes, so the `byte[]` that `DictionaryCache` keeps on the heap for one ZStandard dictionary is never larger than the limit; an oversized dictionary is rejected and never retained. The cap is per dictionary (up to 100 cache entries), and its value is frozen by the first `Configuration` that creates the static cache. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.io.compress.dictionary.max.size`. Kind: configuration key.
- Declared as `DICTIONARY_MAX_SIZE_KEY` at [`DictionaryCache.java:46`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java#L46). The default constant `DEFAULT_DICTIONARY_MAX_SIZE = 10 * 1024 * 1024` is at `DictionaryCache.java:47`.
- `hbase-default.xml` has no entry for this key (a `grep` of the tree finds the key only in `DictionaryCache.java`), so the Java default of 10485760 bytes is the only default.
- Unit: bytes, read as an `int` (`conf.getInt`, `DictionaryCache.java:71`), so the largest value you can set is 2^31−1.
- Where it is read: once, at `DictionaryCache.java:71`, inside the lazy double-checked creation of the static `CACHE` (`DictionaryCache.java:68-87`). The local `maxSize` is captured by the `CacheLoader` closure and passed to `loadFromResource` / `loadFromHadoopFs` (`DictionaryCache.java:78`, `:80`).
- How to set it:
  - In `hbase-site.xml` of the process that loads dictionaries. On the server side that is the RegionServer, and in standalone mode the single HMaster/RS JVM. Client-side tools that read HFiles also load dictionaries.
  - In principle it can also be set as a column-family or table `CONFIGURATION` attribute, because the conf passed down is the store's `CompoundConfiguration` (`StoreUtils.java:177-178`). This only takes effect if that store's conf is the first one that creates `CACHE` in the JVM.
  - Changing it needs a process restart. `CACHE` is a static singleton that is never rebuilt (`DictionaryCache.java:51`, `:68-70`), so `update_config` has no effect once any dictionary load has happened.
- Related keys, which are not the constraint itself:
  - `hbase.io.compress.zstd.dictionary` (`ZstdCodec.java:61`) names the dictionary path: `resource://<classpath name>` or a Hadoop path.
  - `hbase.io.compress.zstd.codec` (`Compression.java:77`) must be `org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec`. With the default `org.apache.hadoop.io.compress.ZStandardCodec` (`Compression.java:78-79`), `DictionaryCache` is never used.

**A2. What it caps.**
- The resource is RegionServer (or any loader JVM) heap: the `byte[]` holding one ZStandard dictionary, which the static Guava `LoadingCache` in `DictionaryCache` keeps.
- The compared quantity is `len`, the running count of bytes read from the dictionary's input stream (`DictionaryCache.java:113`, `:117`). It is compared to `maxSize` before each 8 KiB chunk is appended to the `ByteArrayOutputStream`.
- It does not cap disk. The dictionary file lives on the classpath or on a filesystem path that HBase does not manage.
- It caps native memory only indirectly. `ZstdDictCompress` / `ZstdDictDecompress` objects are built from the bounded bytes (`ZstdCompressor.java:55`, `:148`; `ZstdDecompressor.java:52`, `:156`; `ZstdCodec.java:186`).

**A3. Mechanism.**
1. A column family with `COMPRESSION => 'ZSTD'` and `hbase.io.compress.zstd.dictionary` in its `CONFIGURATION` gets a store conf that includes the CF settings (`StoreUtils.java:173-178`).
2. Write path:
   - On flush or compaction, the HFile writer builds `HFileBlockDefaultEncodingContext(conf, …)` (`HFileBlock.java:854`). It borrows a compressor and calls `compressor.reinit(conf)` (`HFileBlockDefaultEncodingContext.java:89-93`).
   - `ZstdCompressor.reinit` calls `ZstdCodec.getDictionary(conf)` (`ZstdCompressor.java:142`).
   - That calls `DictionaryCache.getDictionary(conf, path)` (`ZstdCodec.java:167-170`).
3. Read path:
   - Opening an HFile builds the decompression context from the store conf (`HFileInfo.java:353`, `:417-419` → `Compression.java:564-567` → `ZstdHFileDecompressionContext.java:66-69`).
   - That calls `ZstdCodec.getDecompressDictionary`, which calls `DictionaryCache.getDictionary` inside the loader of `DECOMPRESS_DICT_CACHE` (`ZstdCodec.java:176-191`).
   - The stream decompressor path does the same in `ZstdDecompressor.reinit` (`ZstdDecompressor.java:150`), called from `HFileBlockDefaultDecodingContext.java:109`.
4. `getDictionary` behaviour:
   - It returns `null` for an empty path (`DictionaryCache.java:63-65`). The codec's own construction with a site conf that names no dictionary therefore never creates `CACHE` (`Compression.java:628-630`, `ZstdCodec.java:209-213`).
   - The first call with a non-null path creates `CACHE`: `maximumSize(100)`, `expireAfterAccess(10 min)`, and `maxSize` read from that call's conf (`DictionaryCache.java:71-72`).
   - `CACHE.get(path)` (`DictionaryCache.java:92`) runs the loader, which picks `loadFromResource` for `resource://` paths (`DictionaryCache.java:77-78`).
5. `loadFromResource`:
   - It opens the classpath resource (`DictionaryCache.java:106`) and reads 8192-byte chunks into a `ByteArrayOutputStream` (`DictionaryCache.java:110-123`).
   - After each read it adds `n` to `len` (`DictionaryCache.java:117`).
   - **The check** is [`DictionaryCache.java:118`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java#L118) `if (len > maxSize)`.
     - True: it throws `IOException("Dictionary <s> is too large, limit=<maxSize>")` (`:119`) before writing the chunk. The stream is closed in `finally` (`:125`).
     - False: the chunk is appended (`:121`). At EOF it returns `baos.toByteArray()` (`:127`), an exact-length copy.
   - Because of the strict `>`, a dictionary of exactly `maxSize` bytes is accepted, and one of `maxSize+1` bytes is rejected.
6. When the limit is reached:
   - The `IOException` becomes an `ExecutionException` from Guava, which `getDictionary` wraps as `RuntimeException("Unable to load dictionary at …")` (`DictionaryCache.java:93-94`). Guava does not cache failed loads, so every later call retries the load and is rejected again.
   - In a flush, the exception escapes the flush. `HRegion` turns it into `DroppedSnapshotException` (`HRegion.java:3059-3060`), and `MemStoreFlusher` aborts the RegionServer (`MemStoreFlusher.java:638-644`).
   - In a region open, `HFileInfo.initTrailerAndContext` wraps it as `CorruptHFileException` ("Problem reading HFile Trailer", `HFileInfo.java:353-359`; the context is built at `:417-419`), and `StoreEngine` fails the store open (`StoreEngine.java:314-316`, `:328-341`). The region does not open. The master retries up to `hbase.assignment.maximum.attempts` (default `Integer.MAX_VALUE`, `AssignmentManager.java:148-149`).
   - Either way, no dictionary bytes are retained.
7. Overshoots and bypasses:
   - **Per-dictionary, not total.** `CACHE` holds up to 100 keys (`DictionaryCache.java:72`), each ≤ `maxSize`. Retained heap is therefore bounded by 100 × `maxSize`, not by `maxSize`.
   - **Transient allocation above the cap.** `ByteArrayOutputStream` doubles its capacity (8 KiB, 16 KiB, …), so a load of L bytes allocates about 2·cap(L) in growth arrays, where cap(L) < 2L. `toByteArray` then adds L. The peak live size during one load is up to about 3×L (old array, new array and the copy), and L ≤ `maxSize` (+8 KiB on the failing read). A rejected load still allocates up to about 4×`maxSize` before it throws. This is garbage afterwards.
   - **Frozen value.** Only the conf of the first `getDictionary` call with a non-null path sets `maxSize`. Later confs, including CF overrides and `update_config`, are ignored (`DictionaryCache.java:68-71`).
   - **Loader-closure defect (not about the cap, but it confounds any multi-dictionary test).** The `CacheLoader` uses the captured `path` and `conf` of the first call, not its argument `s` (`DictionaryCache.java:75-80`; `s` is only used in the log at `:82`). A second, different dictionary key in the same JVM therefore loads the *first* path's bytes. Every key still gets ≤ `maxSize` bytes, but the content may be wrong. This design uses one dictionary path per JVM to avoid it, and adds a unit test that exposes it (B2, test D).
   - The Hadoop-path branch `loadFromHadoopFs` has the identical check at `DictionaryCache.java:144`.

**A4. Other consumers.**
- Native (off-heap, malloc via JNI) memory of zstd-jni dictionary objects, built from the bounded bytes but neither counted nor capped:
  - one `ZstdDictCompress` per pooled compressor that has been re-inited with the dictionary (`ZstdCompressor.java:148`);
  - one `ZstdDictDecompress` per stream decompressor (`ZstdDecompressor.java:156`);
  - up to 100 `ZstdDictDecompress` in `ZstdCodec.DECOMPRESS_DICT_CACHE` (`ZstdCodec.java:63-64`, `:186`).
  Their size grows with dictionary size, roughly at least the dictionary size each (zstd copies the content by default).
- Direct `ByteBuffer`s of `bufferSize` (`hbase.io.compress.zstd.buffersize`, default 256 KiB) per compressor and decompressor (`ZstdCompressor.java:48-49`).
- Everything else on the RS heap: memstore and MSLAB chunks, block cache, RPC buffers. None of it is governed by this key.

**A5. Evidence beyond the source.**
- HBASE-26353 "Support loadable dictionaries in hbase-compression-zstd" (fix versions 2.5.0, 3.0.0-alpha-2) introduced `hbase.io.compress.zstd.dictionary`. Its description sets no size limit; its example trains a dictionary with `--maxdict=1126400`. https://issues.apache.org/jira/browse/HBASE-26353
- The ZStandard format specification, "Dictionary Format": magic `0xEC30A437`, Dictionary_ID, entropy tables, then "The rest of the dictionary is its content"; "Each recent offset must have a value <= dictionary content size". Appending bytes therefore keeps a trained dictionary valid and only enlarges its content. This is used below to make large valid dictionaries. https://github.com/facebook/zstd/blob/dev/doc/zstd_compression_format.md
- Existing tests: `TestZstdDictionary` (calls `loadFromResource` with `maxSize` 1 MiB on a 1,024,000-byte resource) and `TestZstdDictionarySplitMerge` (CF-level dictionary on a mini cluster), both in `hbase-compression/hbase-compression-zstd/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/`.
- The HBase reference guide (https://hbase.apache.org/book.html): the part I read did not mention this key.

## B. Verification solution

**B1. Claim under test.**
- With `hbase.io.compress.dictionary.max.size = M`, a ZStandard dictionary of D bytes is loaded and kept on the heap (one `byte[]` of exactly D bytes, held by `DictionaryCache`) only if D ≤ M.
- If D > M, the load is rejected with "too large, limit=M", no D-byte array is retained, and heap usage stays at the no-dictionary baseline.
- The claim is wrong if a D-byte dictionary is retained while D > M, or rejected while D ≤ M.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk first; never build in the shared tree:
  ```
  mkdir -p /mydata/dictcap && rsync -a ~/hbase-2.6.7/ /mydata/dictcap/src/
  cd /mydata/dictcap/src
  mvn -pl hbase-compression/hbase-compression-zstd -am install -DskipTests -Dhadoop.profile=3.0
  ```
- Test source: `hbase-compression/hbase-compression-zstd/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/TestDictionaryCacheMaxSize.java`. It is JUnit 5, like the module's existing `TestZstdDictionary`.
- Resources go in `hbase-compression/hbase-compression-zstd/src/test/resources/dictcap/`.
- JVM options: the build's default surefire `argLine` (`-Xmx2200m`, `pom.xml:728`, `:739`), which is enough.
- Surefire uses `reuseForks=false` (`pom.xml:1696`). Run each test method with its own `-Dtest=Class#method` invocation so that every method starts with a fresh static `CACHE`.

> **A1 (2026-12-08, stage 4 audit, before any reading).** Environment and build, replacing the lines above where they differ. Node `pc75` (JDK 8 `1.8.0_514`, Maven 3.6.3 **online**). Per-case source copy `/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1/src` made with `copy-source.sh` (not `rsync` of a user tree); the resources of B2c are created in that copy. **No `mvn install`**: the `2.6.7` artifacts are already in `~/.m2` from the node build, and a case copy must never install into the shared `~/.m2`. Each method runs as `mvn -B -pl hbase-compression/hbase-compression-zstd test -Dtest=TestDictionaryCacheMaxSize#<method> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` (script `unit-run.sh`), in the order A, B, C, E, D. The class is `@Tag(SmallTests.TAG)`, so it runs in surefire's first part; surefire's fork options come from `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag, so Parallel GC on JDK 8) and are printed from inside each fork (`DICTCAP-ENV` line). Pass/fail is read from the surefire counts (`Tests run / Failures / Errors`), not Maven's exit code.

**B2b. Knobs.**

The limit M is passed directly as the `maxSize` argument (test A) or set with `conf.setInt(DictionaryCache.DICTIONARY_MAX_SIZE_KEY, M)` (tests B–E). Values for each dictionary:

| Dictionary | M values | Why |
|---|---|---|
| D4 = 4194304 (4 MiB) | 4194303, 4194304, 8388608, default 10485760 | 4194303 and 4194304 are the boundary at D (off-by-one); 8388608 is comfortably above; 10485760 is the default |
| D16 = 16777216 (16 MiB) | 4194304, default 10485760, 33554432 | 4194304 and the default are below D; 33554432 is above |

**B2c. Workload.**
Two classpath resources that are valid ZStandard dictionaries: the module's trained `zstd.test.dict` (112640 bytes) padded with random bytes, which become dictionary content (A5).
```
R=/mydata/dictcap/src/hbase-compression/hbase-compression-zstd/src/test/resources
mkdir -p $R/dictcap
mk() { cp $R/zstd.test.dict $R/dictcap/$1; head -c $(( $2 - 112640 )) /dev/urandom >> $R/dictcap/$1; stat -c '%n %s' $R/dictcap/$1; }
mk dictcap-4m.dict 4194304
mk dictcap-16m.dict 16777216
```
The loader reads 8192-byte chunks, so `len` passes D4 = 512 × 8192 on the 512th chunk and D16 = 2048 × 8192 on the 2048th chunk. Every M in B2b is reached for the files larger than M: for example, with M = 4194304 and D16, `len` = 4202496 > M on the 513th chunk.

Test class (complete):
```java
package org.apache.hadoop.hbase.io.compress.zstd;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.io.compress.DictionaryCache;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(SmallTests.TAG)
public class TestDictionaryCacheMaxSize {
  static final String R4 = DictionaryCache.RESOURCE_SCHEME + "dictcap/dictcap-4m.dict";
  static final String R16 = DictionaryCache.RESOURCE_SCHEME + "dictcap/dictcap-16m.dict";
  static final com.sun.management.ThreadMXBean TMX =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

  static Configuration conf(Integer max) {
    Configuration c = new Configuration(false);
    if (max != null) c.setInt(DictionaryCache.DICTIONARY_MAX_SIZE_KEY, max);
    return c;
  }

  static Throwable root(Throwable t) { while (t.getCause() != null) t = t.getCause(); return t; }

  static long usedAfterGc() {
    for (int i = 0; i < 3; i++) { System.gc(); try { Thread.sleep(200); } catch (InterruptedException e) { } }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  /** Drives the check directly; returns len of the result or -1 if rejected. */
  static int probe(String res, int max) {
    long tid = Thread.currentThread().getId();
    long a0 = TMX.getThreadAllocatedBytes(tid);
    int n = -1; String outcome;
    try { n = DictionaryCache.loadFromResource(new Configuration(false), res, max).length; outcome = "LOADED"; }
    catch (IOException e) { outcome = "REJECTED(" + e.getMessage() + ")"; }
    long a1 = TMX.getThreadAllocatedBytes(tid);
    System.out.printf("DICTCAP-A res=%s max=%d outcome=%s len=%d allocMiB=%.2f%n",
      res, max, outcome, n, (a1 - a0) / 1048576.0);
    return n;
  }

  @Test public void testA_boundary() {
    probe(R4, 8192); // warm-up (class loading), rejected
    assertEquals(-1, probe(R4, 4194303));
    assertEquals(4194304, probe(R4, 4194304));
    assertEquals(4194304, probe(R4, 8388608));
    assertEquals(4194304, probe(R4, DictionaryCache.DEFAULT_DICTIONARY_MAX_SIZE));
    assertEquals(-1, probe(R16, 4194304));
    assertEquals(-1, probe(R16, DictionaryCache.DEFAULT_DICTIONARY_MAX_SIZE));
    assertEquals(16777216, probe(R16, 33554432));
  }

  /** The first conf that creates the static cache freezes the limit. */
  @Test public void testB_firstConfFreezesLimit() {
    RuntimeException e1 = assertThrows(RuntimeException.class,
      () -> DictionaryCache.getDictionary(conf(4194304), R16));
    System.out.println("DICTCAP-B first: " + root(e1).getMessage());
    RuntimeException e2 = assertThrows(RuntimeException.class,
      () -> DictionaryCache.getDictionary(conf(33554432), R16));
    System.out.println("DICTCAP-B second: " + root(e2).getMessage());
    assertTrue(root(e2).getMessage().contains("limit=4194304"));
    assertFalse(DictionaryCache.contains(R16));
  }

  /** Within the limit: one D-byte array is retained by the cache. */
  @Test public void testC_withinLimitRetained() {
    long u0 = usedAfterGc();
    byte[] d1 = DictionaryCache.getDictionary(conf(33554432), R16);
    byte[] d2 = DictionaryCache.getDictionary(conf(33554432), R16);
    assertEquals(16777216, d1.length);
    assertSame(d1, d2);
    assertTrue(DictionaryCache.contains(R16));
    d1 = null; d2 = null;
    long u1 = usedAfterGc();
    System.out.printf("DICTCAP-C retainedMiB=%.2f%n", (u1 - u0) / 1048576.0);
  }

  /** Over the limit: nothing retained. */
  @Test public void testE_defaultRejects() {
    long u0 = usedAfterGc();
    RuntimeException e = assertThrows(RuntimeException.class,
      () -> DictionaryCache.getDictionary(conf(null), R16));
    long u1 = usedAfterGc();
    System.out.println("DICTCAP-E " + root(e).getMessage());
    System.out.printf("DICTCAP-E retainedMiB=%.2f%n", (u1 - u0) / 1048576.0);
    assertTrue(root(e).getMessage().contains("limit=10485760"));
    assertFalse(DictionaryCache.contains(R16));
  }

  /** Control: exposes the loader-closure defect (A3 step 7); not part of the claim. */
  @Test public void testD_closureControl() {
    byte[] a = DictionaryCache.getDictionary(conf(33554432), R4);
    byte[] b = DictionaryCache.getDictionary(conf(33554432), R16);
    System.out.printf("DICTCAP-D first=%d second=%d%n", a.length, b.length);
  }
}
```

> **A2 (2026-12-08, stage 4 audit, before any reading).** **Test class as run** (`harness/TestDictionaryCacheMaxSize.java`), changed from the listing above only in its instruments and order, not in its cases or limits: (1) test A runs every probe first and asserts at the end, so a failed assertion cannot hide later rows; (2) `probe` prints the allocation in exact bytes (`allocB=`) and the exception message (`msg=`), with the `Configuration` built before the first sample; (3) test A's warm-up is three discarded probes (D4 at M = 8192, D4 at M = 8388608, D4 at M = 8192) printed as `DICTCAP-W`, so the rejection and the load/`toByteArray` paths are both loaded before the first measured row; (4) tests C and E take their baselines after a discarded warm-up that uses `loadFromResource` directly (C: D16 loaded at 33554432 and D4 rejected at 8192; E: D16 rejected at 10485760 and D4 loaded at 8388608), so the warm-up never creates `DictionaryCache.CACHE` (whose loader would otherwise keep the warm-up path, A3 step 7); (5) every test prints a `DICTCAP-ENV` line (Java version, max heap, GC names, JVM args).

**B2d. Observables and instruments.**
- The operand outcome: `loadFromResource` returns a `byte[]` (its `length` is the final `len`) or throws `IOException` whose message contains `limit=<maxSize>`. Recorded in the `DICTCAP-*` lines on stdout, which land in `target/surefire-reports/*-output.txt`.
- Heap allocated during one load: `com.sun.management.ThreadMXBean.getThreadAllocatedBytes`, read before and after on the same thread.
- Heap retained by the cache: `MemoryMXBean` heap used after three `System.gc()` calls, before and after (tests C and E). Expect about 1–2 MiB of noise.
- Cache membership: `DictionaryCache.contains`.
- Not observable directly: `len` at the moment of the throw, which can only be inferred (M < len ≤ M + 8192). Also not observable: the cache's internal `maxSize` value, except through the "limit=" message.

> **A3 (2026-12-08, stage 4 audit, before any reading).** **Instrument resolution and every copy counted from source (unit tier).** (a) Allocation: `getThreadAllocatedBytes` on JDK 8 counts every byte the thread allocates, inside or outside a TLAB, so the arrays of one `loadFromResource` call can be predicted exactly (16-byte array header, 8-byte alignment): the 8 KiB read buffer (8,208 B), the `ByteArrayOutputStream`'s initial `byte[32]` (48 B), one growth array per doubling (JDK 8 `ByteArrayOutputStream.grow`: capacity 8192, then ×2, each `capacity + 16` B) up to the first capacity ≥ the bytes written, and, for a load, the exact-length `toByteArray` copy (D + 16 B). Bytes written: D for a load; 8192·⌊M/8192⌋ for a rejection (the read that makes `len > M` is not written). Predicted arrays: D4 rejected at 4194303 and D16 rejected at 4194304: 8,388,832 B each (growth 8 KiB…4 MiB); D16 rejected at 10485760: 33,554,688 B (growth to 16 MiB); D4 loaded: 12,583,152 B; D16 loaded at 33554432: 50,331,920 B. Everything else in the window is small (resource lookup and its `BufferedInputStream`'s own 8 KiB buffer, `FileInputStream`, the `IOException` with its stack trace and message, the `LOG.info` calls): **allowance +1 MiB** (band [predicted, predicted + 1 MiB)). If a read returned fewer than 8192 bytes the growth sequence would differ by at most one array; that is inside the claim's relation (bounded by M), and a band miss from it is reported. (b) Retained heap (tests C and E): read from the forced full GC itself — `System.runFinalization()` + `System.gc()` three times, then the sum over heap pools of `MemoryPoolMXBean.getCollectionUsage().getUsed()` (Parallel GC's full collection updates every heap pool), not `MemoryMXBean` some time later (method lessons of orders 3, 7, 14). The filed `MemoryMXBean` figure is printed as `mxRetainedB` and recorded only. Retained copies, from source: a load keeps exactly one `byte[D]` (the `toByteArray` result, `DictionaryCache.java:127`) as the cache value; the growth arrays and the read buffer are garbage after the call; the cache also keeps the loader (which captures the first `conf` and `path`) and Guava's segment tables (tens of KiB). A rejected load keeps nothing but the cache object itself. Expected: C ≈ 16,777,232 B + < 0.2 MiB; E ≈ +0.1 MiB. Noise allowance: the filed C band [15, 18] MiB and E band |Δ| < 2 MiB, which hold this with room for surefire's own threads.

**B2e. Procedure.**
1. Do B2a and create the resources (B2c). Put the test class in place.
2. Run each method in its own JVM:
   ```
   cd /mydata/dictcap/src
   for m in testA_boundary testB_firstConfFreezesLimit testC_withinLimitRetained testE_defaultRejects testD_closureControl; do
     mvn -pl hbase-compression/hbase-compression-zstd test -Dtest=TestDictionaryCacheMaxSize#$m -Dhadoop.profile=3.0 -DfailIfNoTests=false
     grep -h DICTCAP hbase-compression/hbase-compression-zstd/target/surefire-reports/*TestDictionaryCacheMaxSize*-output.txt > /mydata/dictcap/unit-$m.txt
   done
   ```
3. Collect the `DICTCAP-*` lines into the readings table.

**B2f. Predictions.**

Test A, per (file, M):

| File | M | Outcome | Allocated |
|---|---|---|---|
| D4 | 4194303 | REJECTED, `limit=4194303` | ≈ 8 MiB (growth arrays 8 KiB…4 MiB) |
| D4 | 4194304 | LOADED, len 4194304 | ≈ 12 MiB (8 MiB growth + 4 MiB copy) |
| D4 | 8388608 | LOADED, len 4194304 | ≈ 12 MiB |
| D4 | 10485760 | LOADED, len 4194304 | ≈ 12 MiB |
| D16 | 4194304 | REJECTED, `limit=4194304` | ≈ 8 MiB, the same as D4 at 4194303, i.e. set by M and not by the 16 MiB file |
| D16 | 10485760 | REJECTED, `limit=10485760` | ≈ 32 MiB (growth to a 16 MiB capacity) |
| D16 | 33554432 | LOADED, len 16777216 | ≈ 48 MiB |

General relation: a rejection allocates ≤ about 4·M + 16 KiB, whatever the file size beyond M; a successful load returns exactly D bytes.

Other tests:
- B: both messages contain `limit=4194304`, including the second call made with a conf of 33554432. `contains` is false.
- C: len 16777216; the same instance is returned twice; retained ≈ +16 MiB (between 15 and 18 MiB).
- E: `limit=10485760`; retained ≈ 0 (|Δ| < 2 MiB).
- D (control): prints `first=4194304 second=4194304`, i.e. the closure defect. If it prints `second=16777216`, the defect is not present as traced.

> **A4 (2026-12-08, stage 4 audit, before any reading).** **Exact bands, claim rows and verdict words (unit tier).** Claim rows (they decide the verdict): every test-A outcome (load with `len == D` iff D ≤ M; otherwise an `IOException` whose message ends with `is too large, limit=<M>`); the allocation of every **rejected** test-A row in [predicted, predicted + 1 MiB) (A3); D16 at 4194304 allocating < D4 at 4194303 + 1 MiB (bounded by M, not by the file); test C `len = 16777216`, same instance, `contains = true`, retained in [15,728,640, 18,874,368] B; test E message ending `limit=10485760`, `contains = false`, |retained| < 2,097,152 B; surefire `Tests run: 1, Failures: 0, Errors: 0` for A, C and E. Secondary rows (recorded with their bands; a miss is a finding and does not change the verdict): the allocation of each **loaded** test-A row (band [predicted, predicted + 1 MiB)), test B (the frozen limit is not part of the cap claim, B2g row 7), test D (the closure control), and every `mxRetainedB`. Verdict: all claim rows met → **Confirmed — caps** (B2g rows 1 and 5). **Refuted** (B2g rows 2–4, 6): a load at D > M or a loaded `len > M`, a rejection at D ≤ M (including the off-by-one rows), D16 at 4194304 allocating ≥ D4 at 4194303 + 4 MiB, or test E retaining ≥ 15 MiB or `contains = true`. Any other claim-row miss → **Not confirmed** (B2g row 8 for C). The bands are applied by `harness/analyze.py unit`, checked on known-answer inputs before the freeze.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Accept iff D ≤ M at every (file, M) in A | Claim holds at the check |
| D4 accepted at M = 4194303, or rejected at 4194304 | Boundary differs from the traced `len > maxSize`: the claim is wrong as stated |
| A load returns len > M | Cap does not bind: claim refuted |
| Rejected-load allocation grows with file size (D16 at M = 4 MiB ≫ D4 at M = 4194303) | Reading is not bounded at the limit: claim refuted for the transient part |
| C retains ≈ 16 MiB and E retains ≈ 0 | Retention follows the limit: claim confirmed |
| E retains ≈ 16 MiB | Over-limit dictionary retained: claim refuted |
| B second message shows `limit=33554432` | The limit is not frozen; A1/A3 are wrong on that point, but the cap claim stands |
| C shows no retention (≈ 0) | Instrument too noisy or the cache was evicted; repeat with a heap histogram (`jcmd <pid> GC.class_histogram` during a pause) before concluding |

**B2h. Controls.**
- The D4/D16 pair at the same M separates "bounded by M" from "bounded by the file".
- The M = D / M = D−1 pair pins the exact comparison.
- Separate JVMs per method remove static-cache carry-over.
- Test D documents the loader defect, so a multi-path run is not misread as a cap effect.
- The resources are valid dictionaries (trained header), so failures cannot come from `getDictionaryId` (`ZstdCodec.java:202-206`). The unit tests do not call it anyway.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 4 GiB free RAM and ≥ 5 GiB free on local `/mydata`. JDK 8.
- HBase standalone mode: one JVM running HMaster, RegionServer and ZooKeeper, on the local filesystem.
- Build:
  ```
  cd /mydata/dictcap/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p /mydata/dictcap/dist && tar xzf hbase-assembly/target/hbase-2.6.7*-bin.tar.gz -C /mydata/dictcap/dist --strip-components=1
  mkdir -p /mydata/dictcap/{logs,pids,tmp,zk}
  ```
  The `hbase-compression-zstd` module and `zstd-jni` 1.5.7-2 are in the assembly (`hbase-assembly/pom.xml:189`).
- `conf/hbase-env.sh` (append):
  ```
  export HBASE_HEAPSIZE=1g
  export HBASE_LOG_DIR=/mydata/dictcap/logs
  export HBASE_PID_DIR=/mydata/dictcap/pids
  export HBASE_MANAGES_ZK=true
  ```
- `conf/hbase-site.xml`:

  | key | value |
  |---|---|
  | `hbase.cluster.distributed` | `false` |
  | `hbase.rootdir` | `file:///mydata/dictcap/hbase-root` |
  | `hbase.wal.dir` | `file:///mydata/dictcap/hbase-wal` |
  | `hbase.tmp.dir` | `/mydata/dictcap/tmp` |
  | `hbase.zookeeper.property.dataDir` | `/mydata/dictcap/zk` |
  | `hbase.unsafe.stream.capability.enforce` | `false` |
  | `hbase.io.compress.zstd.codec` | `org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec` |
  | `hbase.assignment.maximum.attempts` | `3` (bounds region-open retries in the rejection runs) |
  | `hbase.io.compress.dictionary.max.size` | the knob (B3b) |
- Dictionary: `conf/` is first on the daemon classpath (`bin/hbase:197`), so a file there is visible as `resource://<name>`:
  ```
  C=/mydata/dictcap/dist/conf
  cp /mydata/dictcap/src/hbase-compression/hbase-compression-zstd/src/test/resources/zstd.test.dict $C/dictcap-48m.dict
  head -c $(( 50331648 - 112640 )) /dev/urandom >> $C/dictcap-48m.dict
  stat -c %s $C/dictcap-48m.dict   # must print 50331648
  ```
  D = 50331648 bytes (48 MiB).

> **A5 (2026-12-08, stage 4 audit, before any reading).** Environment, replacing B3a's paths and build where they differ. No build: the node's distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, built 2026-12-07 with `-Dhadoop.profile=3.0`, which contains `hbase-compression-zstd-2.6.7.jar` and `zstd-jni-1.5.7-2.jar`) is copied to `/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1/cluster/hbase`. Its `conf/` is copied to `cluster/conf` and used through `HBASE_CONF_DIR` (first on the daemon classpath, `bin/hbase:197`), so the dictionary file is created there (`cluster/conf/dictcap-48m.dict`, from the copy's `zstd.test.dict` plus random bytes, 50,331,648 B). The B3a `hbase-env.sh` lines are appended to `cluster/conf/hbase-env.sh` (`HBASE_HEAPSIZE=1g` — set explicitly because the shipped default on these nodes is a 30 GiB heap —, `HBASE_PID_DIR=cluster/pids`, `HBASE_MANAGES_ZK=true`); `HBASE_LOG_DIR` is set per run to `cluster/out/<label>/logs`, so each run has its own master log (instead of B3e's `mv`). `HBASE_OPTS` stays unset, so `bin/hbase` uses CMS on JDK 8; `HBASE_MASTER_OPTS` adds a GC log only. All B3a data directories are under `cluster/data/` (`root`, `wal`, `tmp`, `zk`); the B3a site keys are otherwise as listed. `hadoop` stays off `PATH`, `HADOOP_HOME` unset, `JAVA_HOME` = JDK 8. Default ports 2181/16000/16010/16020/16030 (checked free before each start). Script: `cluster-run.sh` (`precheck`, then `run`).

**B3b. Knobs.**
`hbase.io.compress.dictionary.max.size` in `hbase-site.xml`, changed with a full restart (`stop-hbase.sh` / `start-hbase.sh`; it is not online-changeable, A1). Values:

| Value | Role |
|---|---|
| 67108864 (64 MiB) | Seed run and comfortably above D |
| 50331648 (= D) | Boundary, accepted |
| 50331647 (= D−1) | Boundary, rejected; this is also the no-dictionary heap baseline |
| unset (default 10485760) | Rejected |

**B3c. Workload.**
- Seed (once, with M = 64 MiB). In `hbase shell`:
  ```
  create 'dictcap', {NAME => 'f', COMPRESSION => 'ZSTD', CONFIGURATION => {'hbase.io.compress.zstd.dictionary' => 'resource://dictcap-48m.dict'}}
  (0...10000).each { |i| put 'dictcap', format('row%06d', i), 'f:q', 'v' * 100 }
  flush 'dictcap'
  count 'dictcap'
  ```
  That is about 1 MB of data in one HFile written with the dictionary. The flush loads the dictionary (A3 step 2).
- Measured run (per M): restart the process; the dictionary is then loaded when the region opens its HFile (A3 step 3). No writes are made. With M < D a flush would abort the process (A3 step 6), and the region is not open anyway.
- The limit is reachable: D = 48 MiB exceeds M = D−1 and the 10 MiB default, and is ≤ 48/64 MiB.
- Duration: about 3 minutes per run.

**B3d. Observables and instruments.**
- PID: `jps | awk '/HMaster/{print $1}'` (standalone runs everything in the HMaster JVM).
- Operand witness, from `/mydata/dictcap/logs/hbase-*-master-*.log`:
  - `grep -c "Loaded dictionary from resource://dictcap-48m.dict (size 50331648)"` (`DictionaryCache.java:82`)
  - `grep -c "is too large, limit="` and the value printed after `limit=`.
- Actual heap: `jcmd $PID GC.class_histogram > hist.txt`. This forces a full GC and counts live objects only. Read the `[B` row's bytes column: `awk '$4=="[B"{print $3}' hist.txt`.
- Optional exact check: `jcmd $PID GC.heap_dump /mydata/dictcap/h-$M.hprof`, then look for a `byte[]` of length 50331648, for example with Eclipse MAT OQL `SELECT * FROM byte[] b WHERE b.@length = 50331648`. Delete the dump afterwards.
- Native (secondary): `grep VmRSS /proc/$PID/status`.
- Region state: `echo "count 'dictcap'" | hbase shell -n` succeeds with 10000, or fails and the log shows `FAILED_OPEN` / `CorruptHFileException`.
- Not observable directly: zstd-jni native allocations per dictionary object (NMT does not see JNI malloc). Only RSS covers them.

> **A7 (2026-12-08, stage 4 audit, before any reading).** **Instruments and every retained copy counted from source (cluster tier).** (a) **Exact array count:** a live heap dump (`jcmd <pid> GC.heap_dump`, live objects only on JDK 8) parsed by `harness/HprofScan.py`, which counts live `byte[]` of length exactly 50,331,648 and lists every live `byte[]` ≥ 4 MiB. Checked before the freeze on a known-answer JVM (one live and one dropped `byte[50331648]`, one live `byte[9000000]`: `EXACT_COUNT=1`, `BIG=9000000:1,50331648:1`, `run1/instrument-check.log`). This replaces the optional MAT step. (b) **Copies of the dictionary on the heap, from source:** the `DictionaryCache` value is the only `byte[D]`. `ZstdCodec`, `ZstdCompressor`, `ZstdDecompressor` and `ZstdByteBuffDecompressor` hold references to that same array or none (`ZstdCodec.java:69,89,94,99,167-170`: the codec's `dictionary` field is the array `DictionaryCache` returned, or null when the conf that built the codec names no dictionary); `ZstdDictDecompress(byte[])` / `ZstdDictCompress(byte[], level)` copy the bytes into native memory (zstd-jni 1.5.7-2: `private native void init(byte[], int, int)`; the only other field, `sharedDict`, is a `ByteBuffer` used only by the `ByteBuffer` constructors; checked with `javap -p`), so they add no heap array. The load's growth arrays (≈ 2·D) and read buffer are garbage, so a full GC removes them. Expected: exactly one live `byte[50331648]` when M ≥ D, none when M < D. (c) **`[B` histogram** (the filed observable): B = the M = D−1 run's `[B` bytes. Besides the dictionary (50,331,664 B), an M ≥ D run differs from the baseline by the opened region and its block cache (≈ 1.5 MB of data blocks after `count`), and both kinds of run carry MSLAB chunk noise in 2 MiB steps (on-heap chunks for `hbase:meta` and the master store); allowance **−6 MiB / +12 MiB** around +48 MiB, i.e. the band [B + 42 MiB, B + 60 MiB] (filed [46, 60]; the lower edge widened by two MSLAB chunks and the block-cache uncertainty, stated before any reading). For M = unset the filed B ± 8 MiB is kept. (d) **Log:** exact counts of `Loaded dictionary from resource://dictcap-48m.dict (size 50331648)` and of `is too large, limit=` (every match, with its limit value; stack-trace lines repeat the message, so only ≥ 1 versus 0 is used, not the number). (e) `VmRSS` is recorded only (no band): it follows heap commit as much as the native dictionary objects, as B3f already says.

**B3e. Procedure.**
1. Check ports are free: `ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` should print nothing.
2. Set M = 67108864. Run `bin/start-hbase.sh` and wait until `echo status | bin/hbase shell -n` shows 1 live server. Run the seed (B3c). Confirm the "Loaded dictionary … size 50331648" line. Run `bin/stop-hbase.sh`; `jps` must show no HMaster. Confirm the HFile exists: `ls /mydata/dictcap/hbase-root/data/default/dictcap/*/f/`.
3. For each M in this order: 50331647, 50331648, unset, 67108864.
   1. Edit `hbase-site.xml`. For "unset", remove the property.
   2. Save the old log: `mv /mydata/dictcap/logs/hbase-*-master-*.log /mydata/dictcap/logs/prev-$M.log` (if present).
   3. `bin/start-hbase.sh`, then wait for status as in step 2, then `sleep 90` so region assignment (and up to 3 retries) settles.
   4. `echo "count 'dictcap'" | timeout 120 bin/hbase shell -n > count-$M.txt 2>&1`
   5. Take the measurements:
      ```
      PID=$(jps | awk '/HMaster/{print $1}')
      grep VmRSS /proc/$PID/status
      jcmd $PID GC.class_histogram > hist-$M.txt
      ```
   6. Record the grep counts from B3d.
   7. Measure within 10 minutes of the last dictionary access (cache `expireAfterAccess`, `DictionaryCache.java:72`).
   8. `bin/stop-hbase.sh`. If the stop has not finished after 2 minutes, run `bin/hbase-daemon.sh stop master`. `jps` must show no HMaster.
4. Final cleanup per B4.

> **A6 (2026-12-08, stage 4 audit, before any reading).** **Runbook, replacing the open points of B3e (no change to the values or the order).** (1) After the seed and its clean stop, the seed check is: ≥ 1 HFile in `dictcap/*/f/`, the `Loaded dictionary … (size 50331648)` line, and `count` = 10000; otherwise B3g row 5 (setup error) and stop. (2) **Each measured run starts from the same seeded data**: the stopped seed's `cluster/data` is copied once to `cluster/seed-data` and restored before every measured run. Without this, a rejection run leaves the region `FAILED_OPEN` in `hbase:meta` (`TransitRegionStateProcedure.java:306-314`, max attempts 3), and the next start would not necessarily try to open it, so a later M ≥ D run could read as "not opened" for a reason that has nothing to do with the limit. (3) Start = `start-hbase.sh`, then wait up to 120 s for `Master has completed initialization` in the run's master log (this replaces `status`), then `sleep 90`. (4) `count` runs as `timeout 120 hbase shell -n < count.rb`; a rejection run's count is expected to time out (exit 124) or fail. (5) Measurement order, within the 10-minute expiry: `VmRSS`, `jcmd GC.class_histogram` (JDK 8 `jcmd`), `jcmd GC.heap_dump` (live objects; parsed at once by `HprofScan.py`, then deleted), then the log counts. The PID comes from the pid file, not `jps`. (6) Stop = `timeout 180 stop-hbase.sh`, then wait up to 60 s for the JVM pid itself; if alive, `TERM`, then `KILL`; the next run starts only with no java process and no listening HBase port.

**B3f. Predictions.**

Let B = the `[B` bytes of the M = D−1 run.

| M | Log | Region | `[B` bytes | RSS |
|---|---|---|---|---|
| 50331647 | "too large, limit=50331647" at least once; 0 "Loaded dictionary … 50331648" | not opened; count fails | B (baseline) | baseline |
| 50331648 | exactly 1 "Loaded dictionary … (size 50331648)"; 0 "too large" | open; count = 10000 | between B + 46 MiB and B + 60 MiB | ≥ baseline + 48 MiB (heap array plus native `ZstdDictDecompress`); weak prediction because RSS also follows heap commit |
| unset | "too large, limit=10485760" | not opened | within B ± 8 MiB | — |
| 67108864 | same as M = D | open; count = 10000 | between B + 46 MiB and B + 60 MiB | — |

In the 64 MiB run, the heap dump shows exactly one `byte[50331648]`. In the rejection runs it shows none.

> **A8 (2026-12-08, stage 4 audit, before any reading).** **Exact bands and verdict words (cluster tier), replacing the table above where they differ.** Claim rows (they decide the verdict), per run: **M = 50331647 and unset** — ≥ 1 `is too large, limit=<M>` match and every match carries that limit (10485760 for unset), 0 `Loaded dictionary … (size 50331648)`, `count` not 10000 rows, `EXACT_COUNT=0`; for unset also |[B − B| ≤ 8 MiB. **M = 50331648 and 67108864** — exactly 1 `Loaded dictionary … (size 50331648)`, 0 `is too large`, `count` = `10000 row(s)`, `EXACT_COUNT=1`, [B − B in [42, 60] MiB. Recorded only: `VmRSS`, the list of live `byte[]` ≥ 4 MiB, `Retry=` / `FAILED_OPEN` / `CorruptHFileException` / `ABORTING` counts, the `Loaded codec … ZstdCodec` line, the GC log. Verdict: every claim row met → **Confirmed — caps** (B3g row 1). **Refuted** (B3g rows 2–3): a live `byte[50331648]`, a `Loaded … 50331648` line or a 10000-row count in a run with M < D; or a rejection with `limit=50331648` at M = D. Any other claim-row miss → **Not confirmed** (B3g row 4 when the log says loaded but the heap shows no array). A seed that fails its check is B3g row 5 (setup error). The bands are applied by `harness/analyze.py cluster`, checked on known-answer inputs before the freeze (`run1/analyze-selftest.txt`).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `[B` +≈48 MiB only when M ≥ D; region opens only when M ≥ D | Heap use follows the limit: claim confirmed |
| A `byte[50331648]` live, or "Loaded … 50331648", in a run with M < D | Cap bypassed: claim refuted |
| Rejection at M = D | Comparison differs from the trace (off-by-one): claim wrong as stated |
| No heap difference between the M = D and M = D−1 runs although the log says loaded | The instrument missed it (cache expired, or a GC/histogram problem): not confirmed; repeat within the 10 minutes, or use the heap dump |
| Seed flush fails with "too large" at M = 64 MiB | Setup error (wrong dictionary size or a site key typo): fix and rerun, no conclusion |

**B3h. Controls.**
- The positive control is the M = D and M = 64 MiB runs: the same restart-and-open workload moves heap by +D when the limit admits the dictionary. The M = D−1 run is the matched baseline, differing by one byte of configuration.
- One dictionary path only, which avoids the loader defect (A3 step 7).
- Each run is a fresh JVM, so the static cache starts empty and M is read from the site conf, the only conf that names a dictionary (the CF does not override the key).
- No writes in the measured runs, so memstore and MSLAB noise stays small (≤ a few MiB of `[B`).
- The count also exercises the block cache: about 1 MiB of blocks, well under the 48 MiB signal.

**B4. Risks and cleanup.**
- Disk: everything is under `/mydata/dictcap`: about 3 GiB for the build and `~/.m2`, plus a 48 MiB dictionary and small data. A heap dump is up to 1 GiB; delete it after reading. Nothing goes to shared storage.
- Ports: 2181 and 16000/16010/16020/16030 (check in B3e step 1).
- A run with M < D plus any write triggers a flush, a DroppedSnapshotException and a process abort. Do not write in those runs.
- At the end:
  - `bin/stop-hbase.sh`, then `jps` must list no `HMaster`/`HRegionServer`/`HQuorumPeer`. Kill any survivors with `kill <pid>`.
  - `rm -rf /mydata/dictcap/{hbase-root,hbase-wal,tmp,zk,*.hprof}` if the space is needed.
- Unit tier: surefire forks exit by themselves. Check `jps` for leftover `surefirebooter` processes and kill them.

## C. Sources read

hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/DictionaryCache.java
hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/Compression.java
hbase-common/src/main/java/org/apache/hadoop/hbase/io/compress/CodecPool.java
hbase-common/src/main/java/org/apache/hadoop/hbase/io/encoding/HFileBlockDefaultEncodingContext.java
hbase-common/src/main/java/org/apache/hadoop/hbase/io/encoding/HFileBlockDefaultDecodingContext.java
hbase-common/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileContext.java
hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdCodec.java
hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdCompressor.java
hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdDecompressor.java
hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdByteBuffDecompressor.java
hbase-compression/hbase-compression-zstd/src/main/java/org/apache/hadoop/hbase/io/compress/zstd/ZstdHFileDecompressionContext.java
hbase-compression/hbase-compression-zstd/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/TestZstdDictionary.java
hbase-compression/hbase-compression-zstd/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/TestZstdDictionarySplitMerge.java
hbase-compression/hbase-compression-zstd/src/test/resources/ (file sizes)
hbase-compression/hbase-compression-zstd/pom.xml
hbase-compression/pom.xml
hbase-assembly/pom.xml
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileInfo.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreUtils.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreEngine.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/assignment/AssignmentManager.java
bin/hbase
pom.xml
https://issues.apache.org/jira/browse/HBASE-26353
https://github.com/facebook/zstd/blob/dev/doc/zstd_compression_format.md
https://hbase.apache.org/book.html (only part of the page was read; no mention of the key found there)

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (node `pc75`), results:** `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.md`.
- Amendments A1–A8 (2026-12-08, before any reading): environment and runbook (A1, A2, A5, A6: per-case copy, no `mvn install`, node
  distribution copy, 1 GiB heap set explicitly, seeded data restored before every cluster run), instruments with every copy counted
  from source (A3, A7: exact array bytes per load, retained heap from the forced GC, live heap dump counted for `byte[]` of exactly
  D bytes), exact bands and verdict words (A4, A8). Frozen sha256 `8553247915571964ffd14a953e9c7ea804348a77c1cb471e5a515c4119166584`.
- **Unit tier: Confirmed — caps** (B2g rows 1 and 5). Load iff D ≤ M at all seven (file, M) rows, exact boundary (D4 rejected at
  4194303 with `limit=4194303`, loaded at 4194304); a rejected load allocated what M sets (8,425,704 B for 4 MiB at M−1, 8,428,080 B
  for 16 MiB at 4 MiB); C retained 16,859,320 B, E 85,056 B. B: limit frozen by the first conf (`limit=4194304` twice). D: closure
  defect present (`first=4194304 second=4194304`).
- **Cluster tier: Confirmed — caps** (B3g row 1). 48 MiB dictionary: exactly one live `byte[50331648]` and `[B` +48.49 / +48.38 MiB
  at M = D and 64 MiB (region open, 10000 rows); none, `is too large, limit=50331647` / `limit=10485760`, region `FAILED_OPEN`
  at D−1 and the default ([B within 2.42 MiB of each other).
- **Effect: caps. Outcome class: true positive** (estimate `positive`).
- Findings for stage 3 / upstream: the loader-closure defect (every cache key loads the first path); the first conf freezes the
  limit; an oversized dictionary is reported as `CorruptHFileException: Problem reading HFile Trailer`; the transient cost of a
  rejected load is ≈ 2·cap(M) and of an accepted one ≈ 3·D; RSS +61 MiB for a 48 MiB dictionary in the daemon.
