#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A8 (2026-12-08, before any reading) into case-amended.md, each next to the
text it changes. Order 21, hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.
Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()


def after(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + text)


T = "\n\n> **A{n} (2026-12-08, stage 4 audit, before any reading).** "
RUN = "/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1"

after("- Surefire uses `reuseForks=false` (`pom.xml:1696`). Run each test method with its own `-Dtest=Class#method` invocation so that every method starts with a fresh static `CACHE`.",
T.format(n=1) + "Environment and build, replacing the lines above where they differ. Node `pc75` (JDK 8 `1.8.0_514`, "
"Maven 3.6.3 **online**). Per-case source copy `" + RUN + "/src` made with `copy-source.sh` (not `rsync` of a user tree); "
"the resources of B2c are created in that copy. **No `mvn install`**: the `2.6.7` artifacts are already in `~/.m2` from the "
"node build, and a case copy must never install into the shared `~/.m2`. Each method runs as "
"`mvn -B -pl hbase-compression/hbase-compression-zstd test -Dtest=TestDictionaryCacheMaxSize#<method> -Dhadoop.profile=3.0 "
"-DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` (script `unit-run.sh`), in the order A, B, C, E, D. "
"The class is `@Tag(SmallTests.TAG)`, so it runs in surefire's first part; surefire's fork options come from "
"`hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag, so Parallel GC on JDK 8) and are printed from inside each "
"fork (`DICTCAP-ENV` line). Pass/fail is read from the surefire counts (`Tests run / Failures / Errors`), not Maven's exit code.")

after('    System.out.printf("DICTCAP-D first=%d second=%d%n", a.length, b.length);\n  }\n}\n```',
T.format(n=2) + "**Test class as run** (`harness/TestDictionaryCacheMaxSize.java`), changed from the listing above only in "
"its instruments and order, not in its cases or limits: (1) test A runs every probe first and asserts at the end, so a failed "
"assertion cannot hide later rows; (2) `probe` prints the allocation in exact bytes (`allocB=`) and the exception message "
"(`msg=`), with the `Configuration` built before the first sample; (3) test A's warm-up is three discarded probes "
"(D4 at M = 8192, D4 at M = 8388608, D4 at M = 8192) printed as `DICTCAP-W`, so the rejection and the load/`toByteArray` "
"paths are both loaded before the first measured row; (4) tests C and E take their baselines after a discarded warm-up that "
"uses `loadFromResource` directly (C: D16 loaded at 33554432 and D4 rejected at 8192; E: D16 rejected at 10485760 and D4 "
"loaded at 8388608), so the warm-up never creates `DictionaryCache.CACHE` (whose loader would otherwise keep the warm-up "
"path, A3 step 7); (5) every test prints a `DICTCAP-ENV` line (Java version, max heap, GC names, JVM args).")

after("- Not observable directly: `len` at the moment of the throw, which can only be inferred (M < len ≤ M + 8192). Also not observable: the cache's internal `maxSize` value, except through the \"limit=\" message.",
T.format(n=3) + "**Instrument resolution and every copy counted from source (unit tier).** "
"(a) Allocation: `getThreadAllocatedBytes` on JDK 8 counts every byte the thread allocates, inside or outside a TLAB, so the "
"arrays of one `loadFromResource` call can be predicted exactly (16-byte array header, 8-byte alignment): the 8 KiB read "
"buffer (8,208 B), the `ByteArrayOutputStream`'s initial `byte[32]` (48 B), one growth array per doubling (JDK 8 "
"`ByteArrayOutputStream.grow`: capacity 8192, then ×2, each `capacity + 16` B) up to the first capacity ≥ the bytes written, "
"and, for a load, the exact-length `toByteArray` copy (D + 16 B). Bytes written: D for a load; 8192·⌊M/8192⌋ for a rejection "
"(the read that makes `len > M` is not written). Predicted arrays: D4 rejected at 4194303 and D16 rejected at 4194304: "
"8,388,832 B each (growth 8 KiB…4 MiB); D16 rejected at 10485760: 33,554,688 B (growth to 16 MiB); D4 loaded: 12,583,152 B; "
"D16 loaded at 33554432: 50,331,920 B. Everything else in the window is small (resource lookup and its "
"`BufferedInputStream`'s own 8 KiB buffer, `FileInputStream`, the `IOException` with its stack trace and message, the "
"`LOG.info` calls): **allowance +1 MiB** (band [predicted, predicted + 1 MiB)). If a read returned fewer than 8192 bytes the "
"growth sequence would differ by at most one array; that is inside the claim's relation (bounded by M), and a band miss from "
"it is reported. (b) Retained heap (tests C and E): read from the forced full GC itself — `System.runFinalization()` + "
"`System.gc()` three times, then the sum over heap pools of `MemoryPoolMXBean.getCollectionUsage().getUsed()` (Parallel "
"GC's full collection updates every heap pool), not `MemoryMXBean` some time later (method lessons of orders 3, 7, 14). "
"The filed `MemoryMXBean` figure is printed as `mxRetainedB` and recorded only. Retained copies, from source: a load keeps "
"exactly one `byte[D]` (the `toByteArray` result, `DictionaryCache.java:127`) as the cache value; the growth arrays and the "
"read buffer are garbage after the call; the cache also keeps the loader (which captures the first `conf` and `path`) and "
"Guava's segment tables (tens of KiB). A rejected load keeps nothing but the cache object itself. Expected: C ≈ 16,777,232 B + "
"< 0.2 MiB; E ≈ +0.1 MiB. Noise allowance: the filed C band [15, 18] MiB and E band |Δ| < 2 MiB, which hold this with room "
"for surefire's own threads.")

after("- D (control): prints `first=4194304 second=4194304`, i.e. the closure defect. If it prints `second=16777216`, the defect is not present as traced.",
T.format(n=4) + "**Exact bands, claim rows and verdict words (unit tier).** Claim rows (they decide the verdict): every test-A "
"outcome (load with `len == D` iff D ≤ M; otherwise an `IOException` whose message ends with `is too large, limit=<M>`); the "
"allocation of every **rejected** test-A row in [predicted, predicted + 1 MiB) (A3); D16 at 4194304 allocating < D4 at "
"4194303 + 1 MiB (bounded by M, not by the file); test C `len = 16777216`, same instance, `contains = true`, retained in "
"[15,728,640, 18,874,368] B; test E message ending `limit=10485760`, `contains = false`, |retained| < 2,097,152 B; surefire "
"`Tests run: 1, Failures: 0, Errors: 0` for A, C and E. Secondary rows (recorded with their bands; a miss is a finding and "
"does not change the verdict): the allocation of each **loaded** test-A row (band [predicted, predicted + 1 MiB)), test B "
"(the frozen limit is not part of the cap claim, B2g row 7), test D (the closure control), and every `mxRetainedB`. "
"Verdict: all claim rows met → **Confirmed — caps** (B2g rows 1 and 5). **Refuted** (B2g rows 2–4, 6): a load at D > M or a "
"loaded `len > M`, a rejection at D ≤ M (including the off-by-one rows), D16 at 4194304 allocating ≥ D4 at 4194303 + 4 MiB, "
"or test E retaining ≥ 15 MiB or `contains = true`. Any other claim-row miss → **Not confirmed** (B2g row 8 for C). The "
"bands are applied by `harness/analyze.py unit`, checked on known-answer inputs before the freeze.")

after("  D = 50331648 bytes (48 MiB).",
T.format(n=5) + "Environment, replacing B3a's paths and build where they differ. No build: the node's distribution "
"(`/mydata/jingsong-s4-hbase/hbase-2.6.7`, built 2026-12-07 with `-Dhadoop.profile=3.0`, which contains "
"`hbase-compression-zstd-2.6.7.jar` and `zstd-jni-1.5.7-2.jar`) is copied to `" + RUN + "/cluster/hbase`. Its `conf/` is copied "
"to `cluster/conf` and used through `HBASE_CONF_DIR` (first on the daemon classpath, `bin/hbase:197`), so the dictionary file is "
"created there (`cluster/conf/dictcap-48m.dict`, from the copy's `zstd.test.dict` plus random bytes, 50,331,648 B). The B3a "
"`hbase-env.sh` lines are appended to `cluster/conf/hbase-env.sh` (`HBASE_HEAPSIZE=1g` — set explicitly because the shipped "
"default on these nodes is a 30 GiB heap —, `HBASE_PID_DIR=cluster/pids`, `HBASE_MANAGES_ZK=true`); `HBASE_LOG_DIR` is set per "
"run to `cluster/out/<label>/logs`, so each run has its own master log (instead of B3e's `mv`). `HBASE_OPTS` stays unset, so "
"`bin/hbase` uses CMS on JDK 8; `HBASE_MASTER_OPTS` adds a GC log only. All B3a data directories are under `cluster/data/` "
"(`root`, `wal`, `tmp`, `zk`); the B3a site keys are otherwise as listed. `hadoop` stays off `PATH`, `HADOOP_HOME` unset, "
"`JAVA_HOME` = JDK 8. Default ports 2181/16000/16010/16020/16030 (checked free before each start). Script: `cluster-run.sh` "
"(`precheck`, then `run`).")

after("4. Final cleanup per B4.",
T.format(n=6) + "**Runbook, replacing the open points of B3e (no change to the values or the order).** (1) After the seed and "
"its clean stop, the seed check is: ≥ 1 HFile in `dictcap/*/f/`, the `Loaded dictionary … (size 50331648)` line, and "
"`count` = 10000; otherwise B3g row 5 (setup error) and stop. (2) **Each measured run starts from the same seeded data**: the "
"stopped seed's `cluster/data` is copied once to `cluster/seed-data` and restored before every measured run. Without this, a "
"rejection run leaves the region `FAILED_OPEN` in `hbase:meta` (`TransitRegionStateProcedure.java:306-314`, max attempts 3), "
"and the next start would not necessarily try to open it, so a later M ≥ D run could read as \"not opened\" for a reason that "
"has nothing to do with the limit. (3) Start = `start-hbase.sh`, then wait up to 120 s for `Master has completed "
"initialization` in the run's master log (this replaces `status`), then `sleep 90`. (4) `count` runs as `timeout 120 hbase "
"shell -n < count.rb`; a rejection run's count is expected to time out (exit 124) or fail. (5) Measurement order, within the "
"10-minute expiry: `VmRSS`, `jcmd GC.class_histogram` (JDK 8 `jcmd`), `jcmd GC.heap_dump` (live objects; parsed at once by "
"`HprofScan.py`, then deleted), then the log counts. The PID comes from the pid file, not `jps`. (6) Stop = `timeout 180 "
"stop-hbase.sh`, then wait up to 60 s for the JVM pid itself; if alive, `TERM`, then `KILL`; the next run starts only with no "
"java process and no listening HBase port.")

after("- Not observable directly: zstd-jni native allocations per dictionary object (NMT does not see JNI malloc). Only RSS covers them.",
T.format(n=7) + "**Instruments and every retained copy counted from source (cluster tier).** (a) **Exact array count:** a live "
"heap dump (`jcmd <pid> GC.heap_dump`, live objects only on JDK 8) parsed by `harness/HprofScan.py`, which counts live "
"`byte[]` of length exactly 50,331,648 and lists every live `byte[]` ≥ 4 MiB. Checked before the freeze on a known-answer JVM "
"(one live and one dropped `byte[50331648]`, one live `byte[9000000]`: `EXACT_COUNT=1`, `BIG=9000000:1,50331648:1`, "
"`run1/instrument-check.log`). This replaces the optional MAT step. (b) **Copies of the dictionary on the heap, from "
"source:** the `DictionaryCache` value is the only `byte[D]`. `ZstdCodec`, `ZstdCompressor`, `ZstdDecompressor` and "
"`ZstdByteBuffDecompressor` hold references to that same array or none (`ZstdCodec.java:69,89,94,99,167-170`: the codec's `dictionary` field is "
"the array `DictionaryCache` returned, or null when the conf that built the codec names no dictionary); `ZstdDictDecompress(byte[])` / `ZstdDictCompress(byte[], level)` "
"copy the bytes into native memory (zstd-jni 1.5.7-2: `private native void init(byte[], int, int)`; the only other field, "
"`sharedDict`, is a `ByteBuffer` used only by the `ByteBuffer` constructors; checked with `javap -p`), so they add no heap "
"array. The load's growth arrays (≈ 2·D) and read buffer are garbage, so a full GC removes them. Expected: exactly one "
"live `byte[50331648]` when M ≥ D, none when M < D. (c) **`[B` histogram** (the filed observable): B = the M = D−1 run's "
"`[B` bytes. Besides the dictionary (50,331,664 B), an M ≥ D run differs from the baseline by the opened region and its block "
"cache (≈ 1.5 MB of data blocks after `count`), and both kinds of run carry MSLAB chunk noise in 2 MiB steps (on-heap "
"chunks for `hbase:meta` and the master store); allowance **−6 MiB / +12 MiB** around +48 MiB, i.e. the band "
"[B + 42 MiB, B + 60 MiB] (filed [46, 60]; the lower edge widened by two MSLAB chunks and the block-cache uncertainty, stated "
"before any reading). For M = unset the filed B ± 8 MiB is kept. (d) **Log:** exact counts of `Loaded dictionary from "
"resource://dictcap-48m.dict (size 50331648)` and of `is too large, limit=` (every match, with its limit value; stack-trace "
"lines repeat the message, so only ≥ 1 versus 0 is used, not the number). (e) `VmRSS` is recorded only "
"(no band): it follows heap commit as much as the native dictionary objects, as B3f already says.")

after("In the 64 MiB run, the heap dump shows exactly one `byte[50331648]`. In the rejection runs it shows none.",
T.format(n=8) + "**Exact bands and verdict words (cluster tier), replacing the table above where they differ.** Claim rows (they "
"decide the verdict), per run: **M = 50331647 and unset** — ≥ 1 `is too large, limit=<M>` match and every match carries that "
"limit (10485760 for unset), 0 `Loaded dictionary … (size 50331648)`, `count` not 10000 rows, `EXACT_COUNT=0`; for unset also "
"|[B − B| ≤ 8 MiB. **M = 50331648 and 67108864** — exactly 1 `Loaded dictionary … (size 50331648)`, 0 `is too large`, "
"`count` = `10000 row(s)`, `EXACT_COUNT=1`, [B − B in [42, 60] MiB. Recorded only: `VmRSS`, the list of live `byte[]` ≥ 4 MiB, "
"`Retry=` / `FAILED_OPEN` / `CorruptHFileException` / `ABORTING` counts, the `Loaded codec … ZstdCodec` line, the GC log. "
"Verdict: every claim row met → **Confirmed — caps** (B3g row 1). **Refuted** (B3g rows 2–3): a live `byte[50331648]`, a "
"`Loaded … 50331648` line or a 10000-row count in a run with M < D; or a rejection with `limit=50331648` at M = D. Any other "
"claim-row miss → **Not confirmed** (B3g row 4 when the log says loaded but the heap shows no array). A seed that fails its "
"check is B3g row 5 (setup error). The bands are applied by `harness/analyze.py cluster`, checked on known-answer inputs "
"before the freeze (`run1/analyze-selftest.txt`).")

open(dst, 'w').write(s)
print('amended ->', dst)
