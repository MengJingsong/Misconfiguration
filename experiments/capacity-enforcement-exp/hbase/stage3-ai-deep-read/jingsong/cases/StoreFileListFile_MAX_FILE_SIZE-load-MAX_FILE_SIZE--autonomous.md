# StoreFileListFile_MAX_FILE_SIZE — verification solution  <!-- file: cases/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: the declaration [`StoreFileListFile.java:90`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java#L90). Line 90 is not an if statement. The only check that uses the constant is the if statement in the static `load(FileSystem, Path)`: [`StoreFileListFile.java:113`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java#L113) `if (length <= 0 \|\| length > MAX_FILE_SIZE)`. This file treats line 113 as the main enforcement point. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive` (scoped to the read side). Every read of a store-file-tracker list file goes through the check at :113. The check runs before `new byte[length]` (:117). So the heap buffer for one read is at most 16 MiB, whatever length the 4-byte header declares; without the check the header could ask for up to 2 GiB. The constant does **not** cap the file on disk or the list in memory on the write side, because `write()` (:261-272) has no size check (see A3, A4, B2 case W). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `MAX_FILE_SIZE` in `StoreFileListFile`. It is written `StoreFileListFile_MAX_FILE_SIZE` because a different constant with the same bare name exists at `hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java:221`.
- **Kind:** hard-coded constant, `private static final int`.
- **Declared at:** [`StoreFileListFile.java:90`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java#L90): `private static final int MAX_FILE_SIZE = 16 * 1024 * 1024;`, with the comment "16 MB, which is big enough for a tracker file" (:89).
- **Unit and value:** bytes, 16 MiB = 16,777,216. It limits the protobuf payload length that the file header declares. The 4-byte header and 4-byte CRC trailer are extra, so the largest file that loads is 16,777,224 bytes.
- **Default and settability:** there is no `hbase-default.xml` entry and no configuration key, JVM property or table attribute. Changing it means changing the source and rebuilding `hbase-server`.
- **Who reads it:** any JVM that loads a FILE-tracker list:
  - the RegionServer at store open (standalone: the single HMaster JVM);
  - the HMaster's local `master:store` region, if it is configured with the FILE tracker (`MasterRegionFactory.java:84,104`);
  - the `hbase sft` viewer tool (`bin/hbase:604-605` → `StoreFileListFilePrettyPrinter.java:211`).

**A2. What it caps.**
- **Resource:** JVM heap of the reading process.
- **Usage-side quantity:** the `int length` read from the first 4 bytes of a `.filelist/f1.<seq>` or `.filelist/f2.<seq>` file (:112). The code then allocates exactly that many bytes with `data = new byte[length]` (:117).
- **Effect:** the constant caps that one allocation at 16 MiB. Indirectly it also caps the parsed `StoreFileList` built from it (`parseFrom(data)`, :128), whose size is proportional to the payload.
- **Not capped:**
  - disk bytes of the tracker file;
  - the in-memory list or `toByteArray()` buffer on the write side;
  - the number of store files in a store.

**A3. Mechanism.**
1. **When the read happens.** Store open calls `StoreEngine.initialize` → `storeFileTracker.load()` (`StoreEngine.java:361-362`, called from `HStore.java:305`). A refresh calls it too (`StoreEngine.java:367-368`). `StoreFileTrackerBase.load()` calls `doLoadStoreFiles(!isPrimaryReplica)` (`StoreFileTrackerBase.java:85-86`). For the FILE tracker that is `FileBasedStoreFileTracker.doLoadStoreFiles` → `backedFile.load(readOnly)` (`FileBasedStoreFileTracker.java:73-74`).
2. **Which files are read.** `load(boolean)` (:213) lists `.filelist` (:158-187). It keeps names matching `^f(1|2)(\.\d+)?$` (:87, :177) and groups them by the numeric suffix, newest first (:170). For the newest group it calls `load(Path)` on each file, at most 2 per group (:221-229), and stops at the first group where a file loaded (:235-238).
3. **The check.** In `load(Path)` → `load(fs, path)` (:142-145, :108):
   - :112 reads the `int length` from the header.
   - **The if statement** [`StoreFileListFile.java:113`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java#L113) `if (length <= 0 || length > MAX_FILE_SIZE)`.
   - **Limit exceeded (or length ≤ 0):** throws a plain `IOException("Invalid file length <len>, either less than 0 or greater then max allowed size 16777216")` (:114-115) before anything is allocated.
     - That exception is not an `EOFException`, so `load(boolean)` does not catch it (:230 catches only EOF). It propagates out of `doLoadStoreFiles` and the store, and so the region, fails to open.
     - The master's assignment then retries the open; `hbase.assignment.maximum.attempts` defaults to `Integer.MAX_VALUE` (`AssignmentManager.java:148-149`).
     - In `hbase sft` the exception ends the tool.
   - **Within the limit:** `new byte[length]` (:117), then `readFully` (:118) and the CRC trailer (:119).
     - If the file is shorter than the header claims, `readFully` throws `EOFException` *after* the allocation. `load(boolean)` swallows it (:230-233) and moves on to the next older group.
     - So a 4-byte file with header ≤ 16 MiB still makes the reader allocate the full declared length.
     - After that come the CRC check (:121-127), protobuf parse (:128) and version check (:129-138).
4. **Bypasses and overshoot.**
   - **Write side not checked.** `write()` (:261-272) serialises the whole builder (`toByteArray`, :262) and writes it with no size check. `update()` (:277-300) is called on every flush, compaction commit and set (`FileBasedStoreFileTracker.java:115-178`). So a list larger than 16 MiB is written successfully and only fails on the next load: the region cannot reopen.
     - The sibling class `RotateFile` checks both sides: on read (`hbase-client/.../util/RotateFile.java:76`) and on write (`RotateFile.java:163-165`).
   - **Two reads per group.** In one group up to two files are read one after another, and both parsed lists are kept in `lists[]` (:216, :228). So one store open can hold about 2 × 16 MiB of raw buffer over its life (the first is garbage once parsed), plus two parsed lists.
   - **Concurrency.** Several region opens run at once (`hbase.regionserver.executor.openregion.threads`, default 3, `HRegionServer.java:2217`), and a region with several families loads each store. Peak heap from this path is therefore about (concurrent store loads) × 16 MiB, not 16 MiB per process.

**A4. Other consumers.**
- The parsed `StoreFileList` and the `StoreFileInfo` objects built from it (`FileBasedStoreFileTracker.java:83-100`) stay on the heap for the store's lifetime, in the `storefiles` map.
- On every update the tracker rebuilds a full `StoreFileList.Builder` and a `byte[]` of the whole list (`FileBasedStoreFileTracker.java:117-124`; `StoreFileListFile.java:262`), unbounded by this constant.
- On disk:
  - each update writes a new tracker file and deletes the other one of the pair (:285-293);
  - stale groups are deleted asynchronously at load (:195-211);
  - on `LocalFileSystem` each tracker file also gets a `.<name>.crc` sidecar.
- All other heap users of the RegionServer (memstore, block cache, RPC) are unrelated.

**A5. Evidence beyond the source.**
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/storefiletracker/TestStoreFileListFile.java`. It covers partial files (`testLoadPartial`), zero length (`testZeroFileLength`) and higher version; none of its tests exercises the `> MAX_FILE_SIZE` branch.
- The class Javadoc (`StoreFileListFile.java:59-63`) says the 4-byte length prefix and CRC exist to avoid loading partial files.
- The HBase reference guide (https://hbase.apache.org/book.html) lists a "Store File Tracking" chapter (Overview / Available Implementations / Usage) in its table of contents. The fetched text did not include the chapter body, so nothing is cited from it.
- No JIRA was relied on.

## B. Verification solution

**B1. Claim under test.**
1. Each read of a tracker list file allocates a heap buffer equal to the header-declared length when that length is ≤ 16,777,216. When the length is > 16,777,216 it allocates no payload buffer and throws `IOException("Invalid file length …")`. So the per-read heap use follows the 16 MiB cap, even for a header that declares up to 2 GiB.
2. Secondary (expected): the cap does not stop a > 16 MiB list from being written to disk.

### B2. Unit tier

**B2a. Environment and build.**

> **A1 (2026-12-10, stage-4 audit, before any reading; runbook).** Replaces the build and run commands of B2a/B2e step 4.
> No `mvn install` (shared `~/.m2` already holds `2.6.7`, environment.md §3). Source: a per-case copy made with
> `copy-source.sh pc72:/mydata/jingsong-s4-hbase/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE-run1/src`; the test class is
> copied in by `harness/run-unit.sh`, which runs
> `mvn -B -pl hbase-server test -Dtest=TestStoreFileListFileMaxSize -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.Xmx=768m -Dsurefire.Xms=768m -Do102.mode=run`.
> `-Dsurefire.Xms=768m` is added because the root pom sets `surefire.Xms=1000m` (pom.xml:729, 739-740): with only
> `-Dsurefire.Xmx=768m` the fork would get `-Xms1000m -Xmx768m` and not start. The test prints the heap it got
> (`ENV maxMemory=…`, input arguments, collectors: Parallel GC) and that line is a validity check (A4). JDK 8 (1.8.0_514).

- JDK 8 and Maven ≥ 3.5, on Linux.
- Copy the source to local disk first and never build in the shared tree:
  ```
  export WORK=/mydata/o102 && mkdir -p $WORK && rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
  ```
  Below, `$SRC=$WORK/hbase-src`.
- Build:
  ```
  cd $SRC && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- New test file: `$SRC/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/storefiletracker/TestStoreFileListFileMaxSize.java`. It is in the same package because `StoreFileListFile` is package-private; `write()`'s `@RestrictedApi` allows `src/test`.
- The test JVM heap is set with `-Dsurefire.Xmx=768m`; the root `pom.xml:728,739` puts `-Xmx${surefire.Xmx}` in the surefire argLine.

**B2b. Knobs.** The constant cannot be set at runtime, so the knob is the usage-side operand: the header-declared length `L` and, for the production-path cases, the number of entries `N`.

| Case | How it is set | Value(s) | Why |
|---|---|---|---|
| C1-C5 | Crafted file: header `L`, then `L` zero bytes, then CRC32 of those bytes | `L` = 1,048,576; 8,388,608; 16,777,215; 16,777,216; 16,777,217 | Below, at and just above the cap. |
| C6 | Crafted file, `L` zero bytes on disk | `L` = 33,554,432 | Well above the cap with the payload really present on disk. |
| T1 | Crafted header only (4-byte file) | `L` = 16,777,216 | Shows the allocation happens before the file is known to be long enough. |
| T2 | Crafted header only | `L` = 1,610,612,736 (1.5 GiB > test heap) | Far above the cap. |
| T3 | Crafted header only | `L` = 2,147,483,647 | Maximum `int`. |
| T4, T5 | Crafted header only | `L` = 0 and -1 | Lower branch of the check. |
| B1, B2 | Production path: `update()` with `N` entries named `String.format("%032x", i)` (32 chars, the real HFile name length, `HRegionFileSystem.java:366-367`), each with size 1,000,000,000 | `N` = 399,457 and 399,458 | The last entry count that fits and the first that does not (B2c). |
| W | Production path, as B1/B2 | `N` = 450,000 | Write side above the cap. |
| P1, P2 | Positive control: `loadUnguarded`, a copy of :111-120 in the test with :113-116 removed | `L` = 268,435,456 and 1,610,612,736, header only | Shows the header drives the allocation once the check is gone. |

**B2c. Workload.**
- **Crafted files.** Written with `FSDataOutputStream` on `FileSystem.getLocal(conf)` under `UTIL.getDataTestDir(...)`, in the format the reader expects: big-endian int, payload, int CRC32 (:112, :117-119).
- **Production-path arithmetic** (proto2, `StoreFileTracker.proto`):
  - One `StoreFileEntry` = name field (1 tag + 1 len + 32) + size field (1 tag + 5-byte varint for 1e9) = 40 bytes. Wrapped as the repeated field: 1 tag + 1 len + 40 = **42 bytes**.
  - Fixed part: the timestamp field is 1 + 6 bytes (a current millisecond value in [2^35, 2^42) is a 6-byte varint) and the version field is 1 + 1, so **9 bytes**.
  - N = 399,457 → 399,457 × 42 + 9 = **16,777,203** ≤ 16,777,216.
  - N = 399,458 → **16,777,245** > 16,777,216.
  - N = 450,000 → **18,900,009**.
  - The test asserts `builder.build().getSerializedSize()` equals these values before using them, which catches an arithmetic error.

**B2d. Observables and instruments.**
- **(a) Bytes allocated by the current thread during the call.** Measured with `com.sun.management.ThreadMXBean.getThreadAllocatedBytes(Thread.currentThread().getId())` before and after; the delta is Δ. `load()` runs entirely on the calling thread for `load(fs,path)` and `load(true)`.
- **(b) Outcome.** Success, or the exception class plus message. The message for the guard contains the operand: `Invalid file length <L>`.
- **(c) Written file length** via `fs.getFileStatus(...).getLen()` (case W, B1/B2).
- **(d) `OutOfMemoryError`** caught as `Throwable` (P2).
- **Not observable directly:** the timing of collection of the `data` array. Δ counts allocation, not retention.

**B2e. Procedure.**

> **A2 (2026-12-10, before any reading; runbook exactness).** The harness is `harness/TestStoreFileListFileMaxSize.java`:
> one `@Test testAll()` (tags RegionServerTests, SmallTests) that (1) writes `ENV` lines; (2) runs a **discarded warm-up arm**:
> three rounds of every branch at small size (valid 4 KiB payload, 4 KiB header-only, `Integer.MAX_VALUE`, 0, unguarded 4 KiB,
> production N = 10); (3) runs the cases in the fixed order C1–C6, T1–T5, B1, B2, W, P1, P2. Before every measured call:
> `System.gc(); System.runFinalization(); System.gc()`. Δ = `com.sun.management.ThreadMXBean.getThreadAllocatedBytes(current thread)`
> after − before the single call (exact on JDK 8: it includes the used part of the current TLAB). Crafted files go through
> `FileSystem.get(conf)` = `LocalFileSystem` (checksummed). The production cases (B1, B2, W) record `update()` (Δ, file name,
> on-disk length, the header int read back) and then a **fresh** tracker's `load(true)`; the header read back replaces the
> `getSerializedSize` assertion as the arithmetic check. The test asserts nothing about readings: it writes
> `RESULT case=<id> … outcome=<class: message> delta=<Δ>` lines to `hbase-server/target/o102-readings-run.txt`, and
> `harness/check-unit.py` applies the A3 bands and the A4 verdict mapping. `-Do102.mode=instcheck` runs other values
> (I1–I8: 2 MiB, 20 MiB, 4 MiB header-only, 1 GiB, −5, N = 1000, unguarded 64 MiB and 1 GiB) used only before the freeze.

1. Write `TestStoreFileListFileMaxSize` with `@Tag(RegionServerTests.TAG) @Tag(SmallTests.TAG)`. Copy the mocked-`HRegionFileSystem` `create()` pattern from `TestStoreFileListFile.java:67-73`.
2. Add these helpers:
   - `craft(Path p, int L, int payloadLen)`: writes the header, `payloadLen` zero bytes, and the CRC only if `payloadLen == L`.
   - `measure(Callable)`: returns Δ and the outcome string, and logs one line `RESULT case=<id> L=<L> fileLen=<len> outcome=<...> delta=<Δ>`.
   - `loadUnguarded(fs, p)`: the copy of :111-120 without the check.
3. Add one `@Test` per case group: C1-C6, T1-T5, B1/B2 (each with its own `testDir` and a fresh `create().load(true)` after `update()`), W, P1/P2. Before each measurement, call `System.gc()` once, so Δ is not polluted by lazy class loading: also do one warm-up `load` of a tiny valid file first.
4. Run:
   ```
   cd $SRC && mvn -pl hbase-server test -Dtest=TestStoreFileListFileMaxSize -Dhadoop.profile=3.0 -Dsurefire.Xmx=768m
   ```
5. Collect the readings:
   ```
   grep RESULT hbase-server/target/surefire-reports/*TestStoreFileListFileMaxSize-output.txt
   ```

**B2f. Predictions** (before any run; Δ tolerances cover stream buffers and exception objects, under 1 MiB).

> **A3 (2026-12-10, before any reading; bands from a retained-copy/allocation audit).** Every allocation on the measured path
> of `load(fs, path)` (:108-140): `fs.open` on `LocalFileSystem` (ChecksumFileSystem: `FSInputChecker` chunk/checksum buffers,
> the `.crc` sidecar stream, `BufferedFSInputStream` 4 KiB; fixed, tens of KiB), `readInt`, **`new byte[length]` (:117), the only
> allocation proportional to L**, `readFully` (large reads go straight into `data`; `FileInputStream` uses a native buffer),
> CRC32 (no allocation), `parseFrom(data)` (array decoder, no copy; fails at the first zero tag for C1–C4), the exception and its
> stack trace. JVM/instrument allowance: **1 MiB** covers those fixed buffers, the exception, the MXBean call and any residual
> class initialisation after the warm-up (the counter itself is byte-exact). Frozen bands (check-unit.py):
> - C1–C4: outcome `InvalidProtocolBufferException` (not "Invalid file length"), **L ≤ Δ ≤ L + 1 MiB**.
> - C5, C6, T2–T5, B2-load: outcome starts `java.io.IOException: Invalid file length <L>,`, **Δ < 1 MiB**; T2/T3 no OOM.
> - T1: `java.io.EOFException`, Δ ≥ 16,777,216. P1: `EOFException`, Δ ≥ 268,435,456. P2: `java.lang.OutOfMemoryError: Java heap space`.
> - B1: update OK, header 16,777,203, file 16,777,211 B; load OK with exactly 399,457 entries, Δ ≥ 16,777,203 (no upper band:
>   the parsed list adds an amount the claim does not need). B2: update OK, header 16,777,245, file 16,777,253 B.
>   W: update OK, header 18,900,009, file 18,900,017 B, update Δ ≥ 18,900,009 (`toByteArray`); reload "Invalid file length 18900009,".
>   (Sizes: 42 B per entry + 9 B; the timestamp is a 6-byte varint for any ms value in [2^35, 2^42).)
> - Recorded only (no band): Δ of the B1/B2 `update()` calls and of the W reload; the warm-up lines.
> - Validity: `DONE` line, thread-allocation measurement enabled, 700 MiB ≤ `maxMemory` < 1,610,612,736 (P2 needs the heap
>   below 1.5 GiB), surefire `Tests run: 1, Failures: 0, Errors: 0`, no malformed `RESULT` line.


| Case | Outcome | Δ |
|---|---|---|
| C1-C4 (L ≤ 16,777,216, payload present) | Passes the check, then fails at parse with `InvalidProtocolBufferException`, because the payload is all zero bytes (tag 0). **Not** "Invalid file length". | L ≤ Δ ≤ L + 1 MiB |
| C5 (16,777,217) and C6 (33,554,432), payload on disk | `IOException: Invalid file length 16777217 …` / `… 33554432 …` | Δ < 1 MiB |
| T1 (16,777,216, header only) | `EOFException` | Δ ≥ 16,777,216 |
| T2, T3 | "Invalid file length" with that L; no `OutOfMemoryError` at Xmx 768m | Δ < 1 MiB |
| T4, T5 (0, -1) | "Invalid file length 0" / "-1" | Δ < 1 MiB |
| B1 (N = 399,457) | `update()` succeeds, file length 16,777,211; `load(true)` returns 399,457 entries | Δ ≥ 16,777,203 (raw buffer plus parsed objects, so likely tens of MB) |
| B2 (N = 399,458) | `update()` succeeds, file length 16,777,253; `load(true)` throws "Invalid file length 16777245" | Δ < 1 MiB |
| W (N = 450,000) | `update()` succeeds, file length 18,900,017 (> 16,777,224); reload throws "Invalid file length 18900009" | Δ of the `update()` call ≥ 18,900,009 (unbounded by the cap) |
| P1 (268,435,456, unguarded) | `EOFException` | Δ ≥ 268,435,456 |
| P2 (1,610,612,736, unguarded) | `OutOfMemoryError: Java heap space` | — |

**B2g. Readings.**

> **A4 (2026-12-10, before any reading; verdict mapping, as `harness/check-unit.py`).** In this order:
> **Invalid** — a validity check fails. **Refuted — does not cap** — any guarded case with L > 16,777,216 (C5, C6, T2, T3,
> B2-load) has Δ ≥ L or an OOM. **Refuted — caps (boundary not where traced)** — C4 or B1 rejected, or C5 or B2 accepted.
> **Not confirmed** — P1 or P2 band missed (control did not move). **Confirmed — caps** — every A3 band of C1–C6, T1–T5, B1-load,
> B2-load, P1, P2 holds. **Partial** — all cap-side bands (C5, C6, T2–T5, B2-load) and both controls hold, a below-cap band misses.
> Otherwise **Not confirmed**. The secondary claim (W) is reported beside the verdict ("write side not capped: confirmed /
> refuted") and does not change the tier verdict or the Effect: the write path never consults the constant and allocates a
> different buffer (`toByteArray`), as A2/A4 of this file already scope it. Effect: Confirmed/Partial → `caps`; Refuted — does
> not cap → `does not cap`; otherwise `undetermined`. There is no read path that bypasses the check (`StoreFileListFilePrettyPrinter`
> and `load(Path)` both call `load(fs, path)`), so `caps` and not `caps only on some paths`.


| Observation | Meaning |
|---|---|
| C1-C4 and T1 Δ ≈ L; C5, C6, T2-T5 and B2 Δ < 1 MiB with "Invalid file length" | Claim confirmed: per-read allocation follows L up to 16 MiB and stops above it. |
| Any case with L > 16,777,216 has Δ ≥ L, or an `OutOfMemoryError` in T2/T3 | Claim refuted: the cap does not bound the allocation. |
| C4 (exactly 16,777,216) or B1 rejected, or C5 / B2 accepted | The boundary is not where traced: off-by-one, or the constant differs from :90. Claim wrong in detail. |
| P1 Δ ≈ L and P2 OOM | Positive control moved: the header really drives allocation, so the small Δ in T2/T3 is due to the check. |
| P1 Δ ≪ L, or P2 no OOM | Control did not move (for example, allocation elided or heap larger than intended). Not confirmed; recheck `-Xmx` in the surefire command line. |
| W writes > 16,777,224 bytes and the reload fails | Secondary claim confirmed: the write side is not capped. |
| W `update()` throws on size | Secondary claim refuted: a write-side cap exists. |

**B2h. Controls.**
- C4 vs C5 differ by one byte of `L`: the same file shape on both sides of the boundary.
- C6 has the payload really present on disk, so rejection is not caused by EOF.
- T1 vs T2 are both header-only, which isolates the header as the driver.
- P1/P2 run the same code without the check.
- B1/B2 use the production `update()` / `load(boolean)` path and are separated by one entry.
- The warm-up load removes class-loading noise from Δ.

### B3. Cluster tier

**B3a. Environment and build.**

> **A5 (2026-12-10, before any reading; runbook).** Replaces B3a's build, JDK and configuration and B3e's commands; the
> whole tier is `harness/run-cluster.sh run` (logged with `tee`). No source build: a copy of the node's built distribution
> (`/mydata/jingsong-s4-hbase/hbase-2.6.7` → `<run>/hbase`, environment.md §4). **JDK 8** (1.8.0_514, the node's HBase JDK)
> runs HBase; JFR is started with the JDK 8 `jcmd` and the recordings are printed with JDK 11's
> `/usr/lib/jvm/java-11-openjdk-amd64/bin/jfr print --json` (both checked in the pre-freeze instcheck). `HBASE_HEAPSIZE=1g`
> (explicit, as filed; the shipped default would be 30 GiB), `HBASE_OPTS` unset (bin/hbase adds CMS), `HBASE_CONF_DIR`,
> `HBASE_LOG_DIR`, `HBASE_PID_DIR` in the run folder. `hbase-site.xml` written by the script: `hbase.cluster.distributed=false`,
> `hbase.tmp.dir=<run>/cluster-run/tmp` (rootdir and ZK data follow it), `hbase.unsafe.stream.capability.enforce=false`, ports
> 2281/16100/16110/16120/16130. Store directory `D=<run>/cluster-run/tmp/hbase/data/default/sftcap/*/f/.filelist`. The 1000
> puts and the flush run as one `hbase shell -n load.rb` script (same commands as B3c). Per trial (B3e step 3), in this order:
> `disable`; write the 4-byte file; record the master log/`.out` byte offsets; `jcmd JFR.start name=<label> settings=profile`;
> `timeout 90 … enable`; 3 s; liveness (`kill -0`); `JFR.dump` + `JFR.stop`; master log window; for an "open" trial `count`
> (40 s timeout); measure-lib `live-heap` (recorded only; replaces `jstat`); `HBASE_HEAPSIZE=256m hbase sft -f file://…`;
> remove the crafted file; for a rejected trial wait for the region to reopen (3 × `count` with 40 s timeout, 10 s apart) and
> otherwise restart HBase (stop with measure-lib `wait-exit` on the JVM pid). measure-lib `direct` is called once after the
> load (starts the local JMX agent before any reading) and `leftovers` at the end. Order: L8M, L16M, L16Mp1, L1536M, then A6.

- **Host and daemon:** one Linux host. HBase in standalone mode: one `HMaster` JVM that also hosts the RegionServer and ZooKeeper, with `hbase.cluster.distributed=false` and the local filesystem.
- **JDK:** build with JDK 8 and run on JDK 11, because the `jfr` CLI ships with JDK 11. JDK 8u262+ with JDK 11's `jfr` for printing also works.
- **Distribution:**
  ```
  cd $SRC && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p $WORK/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK/dist
  export HBASE_HOME=$WORK/dist/hbase-2.6.7
  ```
- **`$HBASE_HOME/conf/hbase-env.sh`:**
  ```
  export HBASE_HEAPSIZE=1g
  export HBASE_LOG_DIR=$WORK/logs
  export HBASE_PID_DIR=$WORK/pids
  export JAVA_HOME=<jdk11>
  ```
  `bin/hbase:894,897` already add `-XX:OnOutOfMemoryError="kill -9 %p"`.
- **`hbase-site.xml`** (restart needed for every key; all data goes under `$WORK`, local disk with at least 5 GB free):
  - `hbase.cluster.distributed=false`
  - `hbase.rootdir=file://$WORK/hbase-root`
  - `hbase.wal.dir=file://$WORK/hbase-wal`
  - `hbase.tmp.dir=$WORK/tmp`
  - `hbase.zookeeper.property.dataDir=$WORK/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - Shifted ports, to avoid clashing with other users on a shared host: `hbase.zookeeper.property.clientPort=2281`, `hbase.master.port=16100`, `hbase.master.info.port=16110`, `hbase.regionserver.port=16120`, `hbase.regionserver.info.port=16130`.
- The FILE tracker is enabled only on the test table, through its table attribute, so `hbase:meta` and `master:store` keep the default tracker.

**B3b. Knobs.**

> **A6 (2026-12-10, before any reading; positive control made a run step and extended).** The C-patch control (B3e step 4) is
> run, not optional, with two trials. Jar: a second case copy (`<run>/src-patched`), :90 changed to `Integer.MAX_VALUE`
> (`harness/build-patched.sh`, `mvn -pl hbase-server package -Dmaven.test.skip=true`, no install), copied over
> `<run>/hbase/lib/hbase-server-2.6.7.jar` (original kept as `.orig` and restored at the end). Trials: **CP32M**, L = 33,554,432
> (above the cap, fits the 1 GiB heap: the same JFR instrument must show the above-cap allocation once the check is gone,
> which rules out "no event because JFR misses big arrays"), and **CP1536M**, L = 1,610,612,736 (as filed: OOM, HMaster
> killed by `-XX:OnOutOfMemoryError`). The CP1536M trial is last; the daemon is not restarted after it.

- Header length `L` of an extra, newest tracker file `f1.9999999999999` placed in the test store's `.filelist`. It sorts first (:170) and is read first at the next region open.
- The file is header-only (4 bytes), so:
  - if `L` ≤ cap: the reader allocates `L`, hits `EOFException`, ignores it and opens the region from the real older file (:230-238);
  - if `L` > cap: the reader throws, and the region does not open.
- Values: `L` = 8,388,608; 16,777,216 (cap); 16,777,217; 1,610,612,736 (1.5 GiB, above the 1 GiB heap).
- Each value takes effect at the next region open (`disable` / `enable`); no daemon restart is needed.

**B3c. Workload.**
1. Create the table and write data through the normal client path:
   ```
   create 'sftcap', 'f', {CONFIGURATION => {'hbase.store.file-tracker.impl' => 'FILE'}}
   ```
   (syntax as `hbase-shell/src/main/ruby/shell/commands/create.rb:53`; key `StoreFileTrackerFactory.java:56`)
2. Write 1000 rows of about 100 bytes each through `hbase shell` (`hbase pe` is not used because it writes its own table and family `info`):
   ```
   for i in $(seq 1 1000); do echo "put 'sftcap','r$i','f:q','$(head -c 100 /dev/zero | tr '\0' x)'"; done | hbase shell -n
   ```
   then `flush 'sftcap'`. This produces one real tracker file holding 1 entry.
3. Each trial is one region open: a `disable` / `enable` cycle of about 10 s.
4. Reaching the cap with real store files would need about 400k files in one store (B2c), which is not reachable through the client. That is why the oversized length is injected into the header; the write-side claim is covered by unit case W.

**B3d. Observables and instruments.**
- **(a) Allocation events.** JFR `jdk.ObjectAllocationOutsideTLAB` with stack traces, using the `profile` settings; every array of 8 MiB or more is allocated outside a TLAB. Start with:
  ```
  jcmd $PID JFR.start name=cap settings=profile
  ```
  Stop and dump with `jcmd $PID JFR.dump name=cap filename=$WORK/jfr/L<L>.jfr` and then `jcmd $PID JFR.stop name=cap`. Read with:
  ```
  jfr print --events jdk.ObjectAllocationOutsideTLAB --stack-depth 8 $WORK/jfr/L<L>.jfr
  ```
  then keep only events whose stack has `StoreFileListFile.load` (line 117) and read their `allocationSize`.
- **(b) RegionServer log:** `grep -n "Invalid file length" $WORK/logs/hbase-*-master-*.log`.
- **(c) Process alive:** `jps | grep HMaster`.
- **(d) Heap after the trial:** `jstat -gc $PID`.
- **(e) Region state:** `is_enabled 'sftcap'`, `count 'sftcap'`.
- **(f) Client tool reading the same file:**
  ```
  HBASE_HEAPSIZE=256m $HBASE_HOME/bin/hbase sft -f file://<path to f1.9999999999999>
  ```
- **Not observable:** the RSS change from one 16 MiB array, which is below GC noise; that is why JFR is used rather than `/proc`.

**B3e. Procedure.**
1. Run `$HBASE_HOME/bin/start-hbase.sh`. Wait until `$HBASE_HOME/bin/hbase shell -n <<< "status"` succeeds, then `PID=$(jps | awk '/HMaster/{print $1}')`.
2. Do the workload B3c. Find the store directory:
   ```
   D=$(ls -d $WORK/hbase-root/data/default/sftcap/*/f/.filelist)
   ls -la $D
   ```
   Expect `f1.<ts>` and `.f1.<ts>.crc`.
3. For each `L` in the B3b order:
   1. `echo "disable 'sftcap'" | hbase shell -n`
   2. Write the crafted file:
      ```
      python3 -I -c "import struct,sys; open(sys.argv[1],'wb').write(struct.pack('>i',int(sys.argv[2])))" $D/f1.9999999999999 $L
      ```
      It has no `.crc` sidecar, so `LocalFileSystem` reads it unverified.
   3. Start JFR (B3d a).
   4. `timeout 90 bash -c "echo \"enable 'sftcap'\" | $HBASE_HOME/bin/hbase shell -n"`
   5. Dump and stop JFR, grep the log, `jps`, then run `echo "count 'sftcap'" | timeout 60 hbase shell -n`.
   6. Run the `hbase sft -f` check (B3d f) on the crafted file.
   7. Remove the crafted file: `rm -f $D/f1.9999999999999`.
   8. If the region is not open (expected for `L` > cap), wait up to 2 minutes for the master's retry to open it, now that the file is gone. If it is still closed, restart HBase (`stop-hbase.sh`, `start-hbase.sh`) and check that `count` returns 1000.
4. **Optional control C-patch:**
   1. In a second copy `$WORK/hbase-src-patched`, change :90 to `Integer.MAX_VALUE`.
   2. Run `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0` and copy `hbase-server/target/hbase-server-2.6.7.jar` over `$HBASE_HOME/lib/hbase-server-2.6.7.jar`. Keep the original jar as `.orig`.
   3. Repeat the `L` = 1,610,612,736 trial, then restore the original jar.
5. Run `$HBASE_HOME/bin/stop-hbase.sh`, then check that `jps` shows no `HMaster`.

**B3f. Predictions.**

> **A7 (2026-12-10, before any reading; bands and verdict mapping, as `harness/jfr-loads.py` + `harness/check-cluster.py`).**
> JFR events counted: `jdk.ObjectAllocationOutsideTLAB` **and** `jdk.ObjectAllocationInNewTLAB` (an array could open a new
> TLAB), whose stack has a `StoreFileListFile.load` frame and `allocationSize` ≥ 1 MiB ("load events"). A `byte[L]` is
> exactly **L + 16** bytes (12-byte header + 4-byte length with compressed oops; every L here is a multiple of 8). The filed "one
> event" becomes "≥ 1 event" (a retried open reads the file again; one open is expected, the count is recorded).
> - L8M, L16M (unpatched) and CP32M (patched): ≥ 1 load event, each exactly L + 16 at line 117; no `Invalid file length <L>,`
>   line in the trial's master-log window; HMaster alive; `count` = 1000; `hbase sft`: `java.io.EOFException`, no OOM.
> - L16Mp1, L1536M (unpatched): **0** load events (JFR recording read successfully); ≥ 1 `Invalid file length <L>,` line;
>   HMaster alive; no `OutOfMemoryError`; `hbase sft` prints `Invalid file length <L>,` and no OOM.
> - CP1536M (patched): HMaster dead and an OOM witness: the heap dump `java_pid<PID>.hprof` that
>   `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/cluster-run/oom` (set through `HBASE_MASTER_OPTS`, which keeps
>   bin/hbase's CMS default) writes before `-XX:OnOutOfMemoryError="kill -9 %p"` runs, or `OutOfMemoryError` in the log/`.out`
>   window. (The pre-freeze instcheck showed the daemon `.out` cannot hold the JVM's OOM text: hbase-daemon.sh's wrapper
>   rewrites it from offset 0 when the JVM dies.) `hbase sft` (patched jar, 256 MiB): OOM (text or exit 137).
> - Recorded only (no band): live heap after each trial, enable exit code and duration, JFR event totals, recovery time.
> - Validity: `count` before the trials = 1000; every trial line present; JFR readable for every trial with a live daemon.
> Verdict, in this order: **Invalid** (validity fails); **Refuted — does not cap** (an unpatched above-cap trial has a load
> event ≥ L, an OOM, or a dead HMaster); **Not confirmed** (no load event in an unpatched below-cap trial, or a C-patch band
> missed); **Confirmed — caps** (every band holds); **Partial** (above-cap bands and controls hold, a below-cap band misses);
> otherwise Not confirmed. Effect mapping as A4.


| L | Log "Invalid file length"? | JFR `byte[]` event from `StoreFileListFile.load` | Region / process | `hbase sft -f` |
|---|---|---|---|---|
| 8,388,608 | no | one event, allocationSize ≈ 8,388,624 (L + 16-byte array header) | region opens, `count` = 1000 | `EOFException` |
| 16,777,216 | no | one event, ≈ 16,777,232 | region opens, `count` = 1000 | `EOFException` |
| 16,777,217 | yes, "Invalid file length 16777217" (repeated each retry) | no event | region stays closed until the file is removed; HMaster alive | `IOException: Invalid file length 16777217` |
| 1,610,612,736 | yes | no event; no OOM | HMaster alive; heap use per `jstat` unchanged within GC noise | rejected, no OOM at 256m |
| 1,610,612,736 with C-patch | no | allocation attempt fails with `OutOfMemoryError` | HMaster killed by `OnOutOfMemoryError` (`jps` empty); `sft` also OOMs at 256m | OOM |

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| ≤ cap: one JFR byte[] event ≈ L from `StoreFileListFile.load`; > cap: no event, log line, daemon alive | Claim confirmed in a real daemon. |
| > cap: JFR byte[] event ≈ L, an OOM, or HMaster killed in the unpatched build | Claim refuted. |
| ≤ cap: no JFR event | The trigger did not reach the reader (crafted file not newest or wrong directory, or region already open). Not confirmed; check `ls $D` and the log line "Initialized track files". |
| C-patch: HMaster killed or OOM at 1.5 GiB | Positive control moved: the same workload drives a real 1.5 GiB allocation when the check is gone. |
| C-patch: no OOM | Control did not move. Not confirmed; check the patched jar is the one loaded (`jinfo` / classpath). |

**B3h. Controls.**
- The same crafted-file shape is used on both sides of the cap; only `L` changes, by one byte at the boundary.
- `count` = 1000 after ≤ cap trials shows the real list file was still used, so the crafted file was read and skipped through EOF, not something else.
- C-patch shows the guard, not the heap size, prevents the 1.5 GiB allocation.
- The `hbase sft` tool reproduces the same outcome in a separate client JVM, which rules out daemon-specific effects.

**B4. Risks and cleanup.**

> **A8 (2026-12-10, before any reading; paths).** `$WORK` is `/mydata/jingsong-s4-hbase/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE-run1`
> on pc72 under the node lock; nothing is written on `/proj`. At the end: no java process, ports 2281/16100-16130 free (measure-lib
> `leftovers`), then the source copies, the distribution copy, data dirs and `target/` are deleted; logs, conf, JFR summaries and
> readings stay.

- **Disk:** under 1 GB under `$WORK` (data, WAL, logs, JFR files of a few MB each). The 32 MiB and 19 MB unit-test files go in `hbase-server/target/test-data` of the local copy.
- **Shared storage:** nothing goes on shared storage or into the shared source tree.
- **Ports:** shifted to 2281 and 16100-16130. Check they are free with `ss -ltn` before starting.
- **Retry noise:** for `L` > cap the master retries region open repeatedly and logs each failure. Keep the window short (90 s) and remove the crafted file immediately.
- **C-patch:** OOM kills the daemon. Restore the original jar before any further use of the distribution.
- **Cleanup:**
  ```
  stop-hbase.sh
  jps    # no HMaster, HRegionServer or HQuorumPeer
  pkill -f "proc_master.*$WORK"    # only if jps still shows one
  rm -rf $WORK/hbase-root $WORK/hbase-wal $WORK/zk $WORK/tmp
  ```
  Keep `$WORK/logs` and `$WORK/jfr` for the results. Surefire forks exit by themselves; verify with `jps` that no `surefirebooter` is left.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/FileBasedStoreFileTracker.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileTrackerBase.java (lines 66-86, 377-382)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileTrackerFactory.java (grep: TRACKER_IMPL, Trackers)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFilePrettyPrinter.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreEngine.java (lines 350-380)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (grep: storeEngine.initialize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionFileSystem.java (lines 366-367)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (grep: openregion.threads)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/assignment/AssignmentManager.java (lines 148-149)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFactory.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/storefiletracker/TestStoreFileListFile.java
- hbase-protocol-shaded/src/main/protobuf/StoreFileTracker.proto
- hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java (grep)
- hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java (grep: MAX_FILE_SIZE)
- hbase-shell/src/main/ruby/shell/commands/create.rb, change_sft.rb (grep)
- bin/hbase (grep: sft, HBASE_HEAPSIZE, OnOutOfMemoryError)
- conf/hbase-env.sh, conf/hbase-site.xml
- pom.xml (grep: surefire.Xmx, argLine, junit)
- https://hbase.apache.org/book.html (table of contents only; Store File Tracking chapter body not retrieved)

## D. Stage-4 feedback

**2026-12-10, stage 4 run 1 (node `pc72`)** — results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous.md`.
Amendments A1–A8 (2026-12-10, before any reading); frozen sha256 `b734f537489977672d3768db1837c51170aa437a55f004377b553d63fde4ddc5`
(this section added after the freeze).
- **Unit (B2): Confirmed — caps.** All 19 bands and validity hold: C1–C4 and T1 allocate L + 86–88 KB; C5, C6, T2–T5 and B2 are rejected
  with "Invalid file length <L>" after 86–177 KB; B1 (399,457 entries, 16,777,203 B) loads, B2 (one entry more) is rejected;
  controls P1 (Δ 268,521,632 B) and P2 (OOM at 768 MiB) moved. Secondary claim held: the write side is not capped (W wrote
  18,900,017 B; its reload is rejected).
- **Cluster (B3): Confirmed — caps.** All 17 bands and validity hold: one JFR allocation of exactly L + 16 B at `StoreFileListFile.java:117`
  for L = 8 MiB and 16 MiB (region opens, count 1000); none for L = 16 MiB + 1 and 1.5 GiB (each open fails with
  "Invalid file length", 20 retries in 90 s, HMaster alive); C-patch moved (33,554,448 B event at 32 MiB; OOM kill at 1.5 GiB).
- **Effect:** caps. **Outcome class:** true positive (estimate `positive`).
- Runbook notes for stage 3: the pom's `surefire.Xms=1000m` needs `-Dsurefire.Xms` with a smaller `-Dsurefire.Xmx`; HBase's
  local rootdir writes no `.crc` sidecar for tracker files (B3e step 2 expected one); the HMaster's `.out` cannot hold the JVM's
  OOM text (use `-XX:+HeapDumpOnOutOfMemoryError` as the witness).

