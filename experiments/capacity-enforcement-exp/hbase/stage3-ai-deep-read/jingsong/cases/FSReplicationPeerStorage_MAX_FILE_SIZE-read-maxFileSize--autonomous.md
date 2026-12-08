# FSReplicationPeerStorage_MAX_FILE_SIZE — verification solution  <!-- file: cases/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RotateFile.java:76`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L76) — `if (length <= 0 \|\| length > maxFileSize)` in `RotateFile.read(Path)` (private overload). This is the main enforcement point on the read side; the write side has a companion check at `RotateFile.java:163`. |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`. The check runs before `new byte[length]` (`RotateFile.java:80`), so the heap buffer a replication-peer-file read allocates in HMaster / RegionServer / tools never exceeds `MAX_FILE_SIZE` (16 MiB); a larger length in the file header is rejected with an `IOException` before any allocation. Caveat: the bound is per read and per file (not total), and the write-side check (`data.length`) and read-side check (`data.length + ~12` bytes of protobuf framing) disagree, so a payload in the top ~12 bytes below the cap is stored but cannot be read back. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `MAX_FILE_SIZE` in `FSReplicationPeerStorage` (qualified because `StoreFileListFile` declares another `MAX_FILE_SIZE`, `hbase-server/.../storefiletracker/StoreFileListFile.java:90`).
- Kind: hard-coded constant (`private static final long`).
- Declared: [`FSReplicationPeerStorage.java:221`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java#L221) — `private static final long MAX_FILE_SIZE = 16 * 1024 * 1024;` with the comment "16 MB is big enough for our usage here" (line 220).
- Path to the check: passed into `new RotateFile(fs, dir, name, MAX_FILE_SIZE)` at `FSReplicationPeerStorage.java:224,229,236`; stored in the field `RotateFile.maxFileSize` (`RotateFile.java:48,66`); compared at `RotateFile.java:76` (read) and `:163` (write). No other production caller constructs a `RotateFile` (only `TestRotateFile.java:72`, with 1024).
- Unit: bytes. Value 16,777,216. No `hbase-default.xml` entry, no configuration key, no system property: **not settable** without changing the source and rebuilding `hbase-replication` (a jar swap + daemon restart).
- Applies only when the filesystem peer storage is selected: `hbase.replication.peer.storage.impl` (`ReplicationStorageFactory.java:33`), default `ZOOKEEPER` (`ReplicationStorageFactory.java:37-38`), value `filesystem` selects `FSReplicationPeerStorage` (`ReplicationPeerStorageType.java`, enum `FILESYSTEM`). That key is also absent from `hbase-default.xml`; it goes in `hbase-site.xml` (daemon restart; `ReplicationPeerManager.onConfigurationChange` at `ReplicationPeerManager.java:457-460` also re-reads it online on the master). Files live under `${hbase.rootdir}/${hbase.replication.peers.directory:-peers}/<peerId>/` (`FSReplicationPeerStorage.java:69-71,83`).
- Readers: HMaster (`ReplicationPeerManager.create`, `ReplicationPeerManager.java:428-442`, called from `HMaster.java:811-812`; `addPeer`/`updatePeerConfig` online), RegionServers (`ReplicationPeers.java:60,68-71`), and tools (`hbase copyreppeers` → `CopyReplicationPeers.java:51-54`, `VerifyReplication.java:397`, `hbck` `ReplicationChecker.java:61`, `ReplicationPeerConfigUpgrader.java:68`).

**A2. What it caps.**
- Read side (target): the **heap byte array** allocated per read of a peer file, `data = new byte[length]` (`RotateFile.java:80`), where `length` is the 4-byte big-endian int at the start of the file (`RotateFile.java:75`). The compared quantity is that header value. Downstream copies are proportional to it: protobuf parse of `RotateFileData` (`:91`, `bytes` field copied), `getData().toByteArray()` (`:129`), then `ReplicationPeerConfigUtil.parsePeerFrom` (`ReplicationPeerConfigUtil.java:256-269`), so a successful read transiently holds roughly 3× `length`; all bounded by the cap.
- Write side (companion `:163`): the size of each `peer_config-N` file on disk under `hbase.rootdir`, ≤ `MAX_FILE_SIZE + 20` bytes (4-byte length + protobuf of payload ≤ M plus ~12 framing bytes + 4-byte CRC, `RotateFile.java:144-149`). Not a cap on total disk: one file set per peer, number of peers unbounded.

**A3. Mechanism.**
1. `FSReplicationPeerStorage.read/write/delete` build a `RotateFile` over `<peerDir>/peer_config-0` and `-1` (`FSReplicationPeerStorage.java:223-240`, `RotateFile.java:64-69`).
2. `RotateFile.read()` (`:114-133`) calls `read(Path)` for both files.
3. `read(Path)`: `in.readInt()` (`:75`), then the check [`RotateFile.java:76`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L76): `if (length <= 0 || length > maxFileSize)`.
   - Limit exceeded (or ≤ 0): throws `IOException("Invalid file length ...")` (`:77-78`) **before** the allocation at `:80`. This is not an `EOFException`/`FileNotFoundException`, so it is not caught at `:119-123`; it escapes `RotateFile.read()` and `FSReplicationPeerStorage.read`, becoming a `ReplicationException`:
     - `listPeerIds` → "Cannot get the list of peers" (`FSReplicationPeerStorage.java:184-185`) → at master startup `ReplicationPeerManager.create` fails (`ReplicationPeerManager.java:433`) → master initialization fails (abort, `HMaster.java:2535`).
     - `addPeer` (when `<peerDir>` already exists, `FSReplicationPeerStorage.java:97-99`) → "Could not add peer" (`:111-113`) → `ModifyPeerProcedure` `UPDATE_PEER_STORAGE` suspends and retries with exponential backoff (`ModifyPeerProcedure.java:295-302`; `hbase.procedure.retry.sleep.interval.ms` 1 s, `hbase.procedure.retry.max.sleep.time.ms` 10 min, `ProcedureUtil.java:341-352`).
   - Within limit: allocates `byte[length]` (`:80`), `readFully` (`:81`; a short file gives `EOFException`, caught at `:121`, the file is treated as absent), reads CRC (`:82`), verifies (`:84-90`), parses (`:91`).
4. Write: `RotateFile.write(byte[])` rejects `data.length > maxFileSize` (`:163-166`), then writes header `protoData.length` = `data.length` + framing (`:138-148`).
- **Overshoot / inconsistency:** the write check uses the payload length, the read check uses the framed length. `RotateFileData` is `int64 timestamp = 1; bytes data = 2` (`hbase-protocol-shaded/src/main/protobuf/HBase.proto:273-276`). Framing = 1 (tag) + 6 (varint of a millisecond timestamp in [2^35, 2^42), i.e. through ~2109) + 1 (tag) + 4 (varint of a length in [2^21, 2^28)) = 12 bytes for M = 16 MiB. So a payload D with M−11 ≤ D ≤ M passes `:163` and is written, then every read of it fails at `:76` with length D+12. The heap allocated is still never above M (the check fails closed).
- **Bypass:** none in production; the only constructor argument is the constant. The cap does not limit how many files are read (one per peer per call; master startup reads each peer ~3× via `listPeerIds`, `getPeerConfig`, and the `updatePeerConfig` re-write at `ReplicationPeerManager.java:433-437`, which itself calls `read()` first at `FSReplicationPeerStorage.java:231`).

**A4. Other consumers.**
- The same peer config is held in master heap (`ReplicationPeerManager.peers` map, `ReplicationPeerManager.java:439`), RS heap (`ReplicationPeers.peerCache`), the procedure store (the `AddPeerProcedure` state), and the client RPC request (bounded instead by `hbase.ipc.max.request.size`, 256 MiB default). None of these is governed by this constant.
- ZooKeeper peer storage (the default) is bounded by ZooKeeper's `jute.maxbuffer`, not by this constant.
- `StoreFileListFile` (file-based store file tracker) has an identical but separate 16 MiB `int` cap (`StoreFileListFile.java:90,113`).
- Total peer-storage disk = number of peers × ≤ (M+20) (×2 transiently during a rotation, before `fs.delete` at `RotateFile.java:172`); the peer count is not capped here.

**A5. Evidence beyond the source.**
- `hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFile.java:102-110` (`testMaxFileSize`: write of 1025 bytes with cap 1024 rejected; file with 1025-byte payload rejected on read).
- `hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSReplicationPeerStorage.java` (functional, no size test).
- HBASE-27110 (referenced in `CopyReplicationPeers.java` javadoc as the design of the filesystem peer storage / migration): https://issues.apache.org/jira/browse/HBASE-27110 — not relied on for any number.

## B. Verification solution

**B1. Claim under test.** For a filesystem-backed replication peer storage, the heap buffer allocated by one read of a peer file is bounded by `MAX_FILE_SIZE`: a file whose length header L ≤ M causes an allocation of ≈ L bytes in the reading JVM, and a header L > M causes no allocation of that size (the read fails with "Invalid file length L"). The claim is wrong if a ≥ L-byte allocation from `RotateFile.read` is observed for any L > M.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 (HotSpot; `com.sun.management.ThreadMXBean` needed), Maven ≥ 3.5.
- `rsync -a <HBase 2.6.7 source>/ /mydata/<user>/hbase-unit/` (local disk); never build in the shared tree.
- `cd /mydata/<user>/hbase-unit && mvn -pl hbase-client,hbase-replication -am install -DskipTests -Dhadoop.profile=3.0`
- Add two test classes (JUnit 5, matching the modules' existing tests):
  - `hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFileCapProbe.java` (same package as `RotateFile`, so the package-private static `write(FileSystem, Path, long, byte[])` may be used).
  - `hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSPeerStorageCapProbe.java`.
- Run: `mvn -pl hbase-client test -Dtest=TestRotateFileCapProbe -Dhadoop.profile=3.0` and `mvn -pl hbase-replication test -Dtest=TestFSPeerStorageCapProbe -Dhadoop.profile=3.0`. Surefire heap is `-Xmx2200m` (`pom.xml:728`), enough for the 256 MiB control.
- Filesystem: local FS via `HBaseCommonTestingUtility.getDataTestDir(...)` (under `target/`), as `TestRotateFile` does.

> **A1 (2026-12-08, stage 4 audit, before any reading).** Environment and build, replacing the lines above where they differ. Node `pc99` (JDK 8 `1.8.0_514`, Maven 3.6.3 online). Per-case source copy `/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1/src` made with `copy-source.sh` (not `rsync` of a user tree). **No `mvn install`**: the `2.6.7` artifacts are already in `~/.m2` from the node build, and a case copy must never install into the shared `~/.m2`. Run: `mvn -B -pl hbase-client test -Dtest=TestRotateFileCapProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` and the same with `-pl hbase-replication -Dtest=TestFSPeerStorageCapProbe` (script `unit-run.sh`). Both classes carry `@Tag(SmallTests.TAG)` so they run in surefire's first part. Each class uses **one `@Test` that loops over the cases** (fresh directory and fresh `RotateFile`/storage per case) instead of a `@ParameterizedTest`; the cases, assertions and printed lines are those of B2c/B2f. The surefire fork's heap and GC (`-Xmx2200m -Xms1000m`, Parallel GC on JDK 8, from `hbase-surefire.argLine`) are printed from inside the test (`ENV` line). Pass/fail is read from the surefire counts (`Tests run / Failures / Errors`), not Maven's exit code.

**B2b. Knobs.**
- `maxFileSize` M, passed to the public constructor `RotateFile(FileSystem, Path, String, long)`: 1 MiB (1,048,576), **16 MiB (16,777,216 = production)**, 64 MiB (67,108,864). Three values to show the threshold moves with the knob.
- Positive control: M = `Long.MAX_VALUE` (check can never fire).
- For `TestFSPeerStorageCapProbe`, M is the real constant (not variable).

**B2c. Workload.**
1. Crafted header-only files: for each M, write `<dir>/<name>-0` containing only `writeInt(L)` (4 bytes, via `FS.create(path,true)` + `out.writeInt(L)`), no `-1` file, then call `rotateFile.read()`. L ∈ {M−1, M, M+1, 4·M (capped at 1,073,741,824), 2,147,483,647}. With L ≤ M the code allocates `byte[L]`, then `readFully` hits EOF (caught, returns null); with L > M it throws. A 4-byte file reaches any L, so the limit is reached and passed by construction.
   Positive control (M = `Long.MAX_VALUE`): L = 268,435,456 (256 MiB).
2. Write/read boundary, M = 16 MiB, through the public path: `rotateFile.read(); rotateFile.write(new byte[D]); rotateFile.read();` for D ∈ {M−12, M−11, M, M+1} = {16,777,204; 16,777,205; 16,777,216; 16,777,217}. Arithmetic: header = D + 12 (A3), so D = M−12 gives header M (accepted), D = M−11 gives M+1 (rejected).

> **A2 (2026-12-08, stage 4 audit, before any reading).** **Warm-up arm and baseline (method lesson of orders 7/14/16).** Before any measured case, each probe class runs a discarded warm-up twice (empty-directory `read()`; a header-only file with L = 1 KiB and a rejected one with L = M+1 at M = 1 MiB; a 1 KiB `write`+`read`; a rejected `write` of M+1 bytes at M = 2 KiB; for the peer-storage class an `addPeer`/`listPeerIds`/`getPeerConfig` of a small peer and a rejected `listPeerIds`), so every class and code path the measured window uses is loaded; nothing from it is printed as a reading. Before every measured call the test runs `System.runFinalization()` + `System.gc()` twice. The B2h baseline Δ₀ (empty directory, M = 16 MiB) is read three times after the warm-up. Each case uses its own directory (peer storage: its own root directory and storage instance, so a crafted directory in one case cannot fail another). The 4·M value is 4 MiB / 64 MiB / 256 MiB for M = 1 / 16 / 64 MiB.
3. `TestFSPeerStorageCapProbe` (real constant): (a) `FSReplicationPeerStorage` on a local rootdir (`CommonFSUtils.setRootDir(conf, dir)`, as `TestFSReplicationPeerStorage`); create `<root>/peers/pL/peer_config-0` header-only with L ∈ {16,777,215; 16,777,217; 1,073,741,824}; call `listPeerIds()`. (b) Build a `ReplicationPeerConfig` with `setClusterKey("localhost:2181:/hbase")` and `putConfiguration("pad", <n ASCII chars>)`; search n upward from `M − size(n=0) − 32` until `ReplicationPeerConfigUtil.toByteArray(cfg).length ≥ M−11`; assert it is ≤ M (window width 12; the size grows by 1–2 bytes per step). Call `addPeer("big", cfg, true)` then `listPeerIds()` and `getPeerConfig("big")`.

**B2d. Observables and instruments.**
- Δ = bytes allocated by the test thread during the `read()` call: `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())` immediately before and after (call it once before the loop to warm it up). Large arrays are counted exactly (≥ L + 16 array header).
- Outcome: return value (null / byte length) or exception class + message (`"Invalid file length <L>"`, `"Data size <D> is greater than max allowed size"`).
- File size on disk after a write: `FS.getFileStatus(path).getLen()`.
- Print one line per case: `M, L or D, outcome, Δ`. Not observable: which object the bytes went to (only the per-thread total); bounded by keeping the read call the only work between the two samples.

> **A3 (2026-12-08, stage 4 audit, before any reading).** **Instrument resolution and retained copies counted from source.** `getThreadAllocatedBytes` on JDK 8 counts every byte the thread allocates, inside or outside a TLAB, so a `byte[L]` adds exactly align8(L + 16) bytes (16-byte array header): 1,048,592 for L = M−1 and M at M = 1 MiB; 16,777,232 at 16 MiB; 67,108,880 at 64 MiB; 268,435,472 for the control. Besides that array, one header-only `read()` allocates only small objects (two `fs.open` calls on the checksummed local FS with their 4 KiB-scale stream and checksum buffers, an `EOFException` for `-0` and a `FileNotFoundException` for `-1` with stack traces, the `Path`/`CRC32`/log objects) — tens of KiB; the **allowance is 1 MiB** for all of them plus logging at DEBUG and JIT-time variation. A **successful** `read()` of a D-byte payload (boundary row D = M−12) holds three D-sized arrays from source: `byte[D+12]` (`RotateFile.java:80`), the protobuf parse copy of the `bytes` field (`:91`, `CodedInputStream` over an array copies with `ByteString.copyFrom`), and `getData().toByteArray()` (`:129`): expected Δ ≈ 3·D + 72 B + small = 50,331,680 B + < 1 MiB (recorded; the frozen band stays the filed [D, 4·D]). The rejected rows allocate none of these.

**B2e. Procedure.**
1. Build (B2a).
2. Write `TestRotateFileCapProbe` with a `@ParameterizedTest` over (M, L) pairs from B2c-1 (plus the control), and a test over D from B2c-2; each case uses a fresh directory `UTIL.getDataTestDir(<case>)` and fresh `RotateFile(FS, dir, "probe", M)`; assert outcomes per B2f and print Δ.
3. Write `TestFSPeerStorageCapProbe` per B2c-3; print Δ around `listPeerIds()`.
4. Run both `mvn ... test -Dtest=...` commands; collect stdout from `target/surefire-reports/*-output.txt`.
5. `rm -rf` the module `target/test-data` directories.

**B2f. Predictions.**

| M | L (header-only file) | Outcome | Δ during `read()` |
|---|---|---|---|
| 1 MiB / 16 MiB / 64 MiB | M−1 | returns null (EOF swallowed) | ≥ M−1+16 and < M + 1 MiB |
| same | M | returns null | ≥ M+16 and < M + 1 MiB |
| same | M+1 | `IOException` "Invalid file length M+1" | < 1 MiB |
| same | 4·M (≤ 1 GiB) | `IOException` | < 1 MiB |
| same | 2,147,483,647 | `IOException` | < 1 MiB |
| `Long.MAX_VALUE` (control) | 268,435,456 | returns null | ≥ 268,435,472 |

Boundary at M = 16 MiB: D = 16,777,204 → write OK, file length 16,777,224 (D+20), read returns D bytes, Δ ≈ 3·D (between D and 4·D). D = 16,777,205 and 16,777,216 → write OK (file D+20), next read throws "Invalid file length D+12", Δ < 1 MiB. D = 16,777,217 → write throws "Data size 16777217 ...", no file written.
`TestFSPeerStorageCapProbe`: L = 16,777,215 → `listPeerIds()` returns [] (EOF), Δ ≥ L; L = 16,777,217 and 1 GiB → `ReplicationException` "Cannot get the list of peers" caused by "Invalid file length", Δ < 1 MiB. Big peer → `addPeer` succeeds, then `listPeerIds()` throws `ReplicationException` (peer stored but unreadable).

> **A4 (2026-12-08, stage 4 audit, before any reading).** **Exact bands and verdict words (unit tier).** Claim rows (they decide the verdict): every header-only row and the control of the table above, and the `TestFSPeerStorageCapProbe` (a) rows. Accepted rows (L ≤ M, control): outcome null (peer storage: `[]`) and align8(L+16) ≤ Δ < align8(L+16) + 1 MiB (control: Δ ≥ 268,435,472). Rejected rows (L > M): `IOException` whose message starts with the exact `Invalid file length <L>,` (peer storage: `ReplicationException: Cannot get the list of peers` caused by it) and Δ < 1 MiB. Baseline Δ₀ < 1 MiB. Secondary rows (recorded with their bands; a miss is reported as a finding and does **not** change the verdict, as B2g calls them secondary): boundary D = 16,777,204 → write OK, `-0` length D+20 = 16,777,224, read returns D zero bytes, D ≤ Δ ≤ 4·D; D = 16,777,205 / 16,777,216 → write OK, length D+20, read throws `Invalid file length` D+12 (16,777,217 / 16,777,228), Δ < 1 MiB; D = 16,777,217 → write throws `Data size 16777217 is greater than max allowed size 16777216`, no file. Big peer: D = `toByteArray(cfg).length` ∈ [16,777,205, 16,777,216], `addPeer` OK, `-0` length D+20, `listPeerIds()` and `getPeerConfig("big")` throw `ReplicationException` caused by `Invalid file length <D+12>`, Δ around `listPeerIds()` < 1 MiB.
>
> Verdicts: **Confirmed — caps** if every claim row is in its band (the threshold then moves with M at 1, 16 and 64 MiB and the control moves). **Refuted — does not cap** if any rejected row (finite M) shows Δ ≥ L. **Not confirmed** if the control shows Δ < 268,435,472, if an accepted row shows Δ < align8(L+16) (allocation not reached), or if any other claim band is missed. No Partial row is used.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Δ ≈ L for L ≤ M and Δ < 1 MiB for L > M, at all three M; the threshold moves with M | Claim confirmed: the allocation follows the cap |
| Δ ≥ L for some L > M (with finite M) | Claim wrong: the check does not prevent the allocation |
| Control (M = ∞) shows Δ ≥ 256 MiB | Workload can drive allocation; the flat rows are due to the check |
| Control shows Δ < 256 MiB | Instrument or workload broken; result not confirmed |
| L ≤ M rows also show Δ < 1 MiB | Allocation not reached (e.g. read failed earlier); not confirmed |
| D ∈ [M−11, M] written then unreadable | Confirms the write/read inconsistency (secondary finding, A3) |
| D = M−11 readable | Framing estimate wrong (e.g. different varint size); recompute from `getLen()` − 8 |

**B2h. Controls.**
- Same file shape, same code path, only L/M changes; the infinite-M control proves the 4-byte file does provoke a large allocation when unchecked.
- Δ baseline: run `read()` on an empty directory (both files missing) and record Δ₀; all "< 1 MiB" rows should be close to Δ₀.
- Check the exception message contains the exact L, proving rejection happened at line 76 and not elsewhere.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GB RAM, ≥ 20 GB free on local disk `/mydata`. Build JDK 8; runtime **JDK 11** (for JFR `jdk.ObjectAllocationOutsideTLAB` events with stack traces; JDK 8u272+ with JFR also works).
- Build: `rsync -a <source>/ /mydata/<user>/hbase-build/`; `cd /mydata/<user>/hbase-build && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`; unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/<user>/hbase-dist/`, `HBASE_HOME=/mydata/<user>/hbase-dist/hbase-2.6.7`.
- Variant jars (knob): in `/mydata/<user>/hbase-build`, edit `FSReplicationPeerStorage.java:221` to `64 * 1024 * 1024` (variant A) or `Long.MAX_VALUE` (control variant U), `mvn -pl hbase-replication install -DskipTests -Dhadoop.profile=3.0`, copy `hbase-replication/target/hbase-replication-2.6.7.jar` to `/mydata/<user>/jars/hbase-replication-<variant>.jar`; restore the line. Keep the stock jar from `$HBASE_HOME/lib/` as `hbase-replication-stock.jar`. Verify each: `javap -constants -p -cp <jar> org.apache.hadoop.hbase.replication.FSReplicationPeerStorage | grep MAX_FILE_SIZE`.

> **A5 (2026-12-08, stage 4 audit, before any reading).** **Environment, build and runtime (replaces the build lines above where they differ; script `cluster-run.sh`).** No new build: the distribution is a copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 with `-Dhadoop.profile=3.0`) at `$R/cluster/hbase`. Variant jars are built in the per-case source copy with `mvn -B -pl hbase-replication package -DskipTests -Dhadoop.profile=3.0` (**package, never install**), after the unit tier, then the line is restored with `git checkout` and the module cleaned; every jar is checked with `javap` before use. **Runtime JDK 8** (`1.8.0_514`, the node's HBase JDK; it has the JFR backport and its own `jfr` tool and `jdk.jfr.consumer` API), not JDK 11: the JFR options are the same; GC logging uses the JDK 8 flags `-Xloggc:<file> -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCTimeStamps` (`-Xlog:gc*` is JDK 9+), and the JFR repository is put in the run folder (`-XX:FlightRecorderOptions=repository=…`, `disk=true`). Heap 2 GiB set explicitly (`HBASE_HEAPSIZE=2g`); GC is `bin/hbase`'s JDK 8 default (CMS). All paths under `/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1/cluster/` (`hb-run/root`, `wal`, `tmp`, `zk`, `logs`, `pids`) instead of `/mydata/<user>/hb-run`; `HBASE_CONF_DIR` is a copy of the shipped conf with the B3a properties. Start with `start-hbase.sh` (standalone, no ssh), stop with `stop-hbase.sh` and wait for the JVM pid. `PeerProbe` is compiled with JDK 8 `javac` against `hbase classpath` (log4j jars prepended); its `remove <id>` first waits ≤ 30 s until the peer is listed. A JFR reader `JfrExtract.java` (JDK 8 `jdk.jfr.consumer`) replaces the `jfr print | grep` pipeline (same events, same stack filter, exact sizes).
- Mode: standalone (one JVM: HMaster + RegionServer + embedded ZooKeeper) on the local filesystem.
- `conf/hbase-site.xml`:
  - `hbase.cluster.distributed` = `false`
  - `hbase.rootdir` = `file:///mydata/<user>/hb-run/root`
  - `hbase.wal.dir` = `file:///mydata/<user>/hb-run/wal`
  - `hbase.tmp.dir` = `/mydata/<user>/hb-run/tmp`
  - `hbase.zookeeper.property.dataDir` = `/mydata/<user>/hb-run/zk`
  - `hbase.unsafe.stream.capability.enforce` = `false`
  - `hbase.replication.peer.storage.impl` = `filesystem`
  - `hbase.procedure.retry.max.sleep.time.ms` = `5000` (stuck add-peer procedures retry every ≤ 5 s)
- `conf/hbase-env.sh`: `export HBASE_HEAPSIZE=2g`, `export HBASE_LOG_DIR=/mydata/<user>/hb-run/logs`, `export HBASE_PID_DIR=/mydata/<user>/hb-run/pids`, `export HBASE_MASTER_OPTS="$HBASE_MASTER_OPTS -XX:StartFlightRecording=name=cap,settings=profile,dumponexit=true,filename=/mydata/<user>/hb-run/cap.jfr -Xlog:gc*:file=/mydata/<user>/hb-run/logs/gc.log"`.
- Client program `PeerProbe.java` in `/mydata/<user>/probe/`, compiled with `javac -cp "$($HBASE_HOME/bin/hbase classpath)" PeerProbe.java` and run with `java -cp "$($HBASE_HOME/bin/hbase classpath):." PeerProbe <cmd> <peerId>`:
  - `add <id>`: `admin.addReplicationPeerAsync(id, ReplicationPeerConfig.newBuilder().setReplicationEndpointImpl("org.apache.hadoop.hbase.replication.VerifyWALEntriesReplicationEndpoint").build(), false).get(60, SECONDS)`; prints `OK` or `TIMEOUT`/exception. (That endpoint is not an `HBaseReplicationEndpoint`, so no peer cluster is needed, `ReplicationPeerManager.java:282-303`; the peer is added disabled.)
  - `remove <id>`: `admin.removeReplicationPeer(id)`.
  - `addbig <id>`: as `add`, plus `putConfiguration("pad", n chars)` with n searched as in B2c-3 so `toByteArray` lands in [M−11, M] (master adds base configs only if `hbase.replication.peer.base.config` is set; leave it unset).

**B3b. Knobs.**
- `MAX_FILE_SIZE` through the jar in `$HBASE_HOME/lib/hbase-replication-2.6.7.jar`: stock (16 MiB), variant A (64 MiB), control U (unbounded). Each change: stop HBase, copy jar, start (restart required; the value is a compile-time constant).
- Header length L in the crafted file: 16,777,215; 16,777,217; 50,331,648 (48 MiB); 536,870,912 (512 MiB). 48 MiB lies between the stock and variant-A caps; 512 MiB is above both but below heap (2 GiB) so the control can allocate it.

**B3c. Workload.** Per (jar, L), online, peer id `pL` fresh each time:
1. `mkdir -p /mydata/<user>/hb-run/root/peers/pL`
2. `python3 -c "import struct,sys; sys.stdout.buffer.write(struct.pack('>i', L))" > /mydata/<user>/hb-run/root/peers/pL/peer_config-0` (4 bytes, big-endian, as `DataInputStream.readInt`).
3. `java ... PeerProbe add pL`. The master's `AddPeerProcedure` → `FSReplicationPeerStorage.addPeer` sees the existing dir and reads it (`FSReplicationPeerStorage.java:97-99`) → line 76. L ≤ cap: allocation of L, EOF → treated as no peer, real config written, add completes. L > cap: "Invalid file length", procedure retries every ≤ 5 s (each retry re-reads), client times out after 60 s.
4. Unblock / clean: `rm -rf .../peers/pL` (if the probe timed out, the next retry then succeeds), wait ≤ 10 s, `PeerProbe remove pL`.

> **A9 (2026-12-08, stage 4, runbook defect 1 found in cluster attempt 1; B3f/B3g unchanged).** Run the `rm -rf` of step 4 **only when the add did not return `OK`** (the crafted header is still there). In an accepted case the add has already replaced the crafted file with the real peer config (`peer_config-0`, plus `disabled`), and removing that directory makes the next `PeerProbe remove pL` fail for ever: `FSReplicationPeerStorage.removePeer` throws `Can not delete <peerDir>` when the directory is already gone (`FSReplicationPeerStorage.java:124-126`), and the `RemovePeerProcedure` retries with backoff (attempt 1, stock L = 16,777,215: 14 `Could not remove peer with id=p16777215` retries in 60 s). The cluster tier restarts from its beginning with fresh data; attempt 1's files are kept aside as evidence only.
Duration ≈ 2 min per (jar, L); 12 combinations plus restarts ≈ 40 min.

> **A6 (2026-12-08, stage 4 audit, before any reading).** **Workload completed and made exact.** (1) Data directories (`root`, `wal`, `tmp`, `zk`) are wiped before each jar's start, so every jar starts from an empty peers directory and no procedure is replayed. (2) Control U is run with all four L, like the other jars (B3f gave only 512 MiB). (3) Per case, the JFR recording `cap` is dumped after step 4 and only allocation events with start time in the case window [start of step 1, end of step 4 + 2 s] (epoch ms) are read; for each event whose stack contains `org.apache.hadoop.hbase.util.RotateFile` the reader prints type, `allocationSize`, top frame and line, and it also prints every other allocation ≥ 1 MiB in the window (unattributed). (4) `jstat -gc <pid> 1000` runs during each case (stopped at its end); the master log is grepped per case for the exact `Invalid file length <L>, either less than 0 or greater then max allowed size <cap>` and for `update peer storage for peer p<L> failed`. (5) In an accepted case, `FSReplicationPeerStorage.addPeer` reads the crafted file **twice** (the existence check `:99` and `write()`'s initialising `read()` `:231`), so two `byte[L]` allocations are expected per add. (6) The optional `addbig` is run once with the stock jar after its four cases, then HBase is restarted on the same data; it is **recorded only** (no verdict weight). From source, the RegionServer's refresh of the new peer (`ReplicationPeers.addPeer` → `getPeerConfig`) also reads the file and fails, so the add may not return OK within 60 s; the bands below are on the stored file length (D+20) and the restart failure (`Invalid file length` D+12).
Optional (secondary, stock jar only): `PeerProbe addbig big` → peer written with file length D+20 > M+8; then restart HBase → predicted master initialization failure ("Cannot get the list of peers" / "Invalid file length D+12"). Clean with `rm -rf .../peers/big` before the next start.

**B3d. Observables and instruments.**
- Primary: JFR `jdk.ObjectAllocationOutsideTLAB` events whose stack contains `org.apache.hadoop.hbase.util.RotateFile.read(Path)`, field `allocationSize`. Dump online after each case: `jcmd <HMaster pid> JFR.dump name=cap filename=/mydata/<user>/hb-run/cap-<jar>-<L>.jfr`; extract `jfr print --events jdk.ObjectAllocationOutsideTLAB --stack-depth 8 <file> | grep -B3 -A12 RotateFile.read` and record the maximum `allocationSize`. (`jdk.ObjectAllocationInNewTLAB` is also checked, though arrays ≥ 16 MiB go outside TLAB.)
- Secondary: `jstat -gc <pid> 1000` (old-gen/eden jump of ≈ L at the moment of the probe; humongous objects in G1 land in old regions), GC log; HMaster log lines `Invalid file length L, either less than 0 or greater then max allowed size M` and `update peer storage for peer pL failed`.
- `jps` for the HMaster pid. Not observable: allocation sizes in the RegionServer refresh are in the same JVM (standalone) but have different stack frames (`ReplicationPeers`); filter by stack.

**B3e. Procedure.**
1. Build and unpack (B3a); write configs; compile `PeerProbe`.
2. Install stock jar; `$HBASE_HOME/bin/start-hbase.sh`; wait until `echo status | $HBASE_HOME/bin/hbase shell -n` reports 1 active master; record pid with `jps`.
3. Baseline: `PeerProbe add p0` with no crafted dir; JFR dump; note max `RotateFile.read` allocation (should be < 1 KiB-scale; files absent or tiny). `PeerProbe remove p0`.
4. For L in B3b: run B3c steps 1–4, JFR dump after step 3, grep the master log for `Invalid file length L`.
5. `$HBASE_HOME/bin/stop-hbase.sh`; `jps` shows no `HMaster`; swap to variant A jar; `rm -rf /mydata/<user>/hb-run/root/peers/*`; start; repeat steps 3–4.
6. Same with control jar U.
7. Optional: stock jar, `addbig`, restart, observe (B3c optional).
8. Stop HBase, restore the stock jar, `jps` check, archive `cap-*.jfr` and logs.

**B3f. Predictions.**

| Jar (cap) | L | Max `RotateFile.read` allocation | Master log / probe |
|---|---|---|---|
| stock (16 MiB) | 16,777,215 | ≈ 16,777,232 (L + 16) | add `OK` |
| stock | 16,777,217 | none ≥ 1 MiB | `Invalid file length 16777217 ... 16777216`, repeated retries; `TIMEOUT` |
| stock | 48 MiB | none ≥ 1 MiB | invalid length; `TIMEOUT` |
| stock | 512 MiB | none ≥ 1 MiB | invalid length; `TIMEOUT` |
| A (64 MiB) | 16,777,215 / 16,777,217 / 48 MiB | ≈ L + 16 each | add `OK` |
| A | 512 MiB | none ≥ 1 MiB | invalid length `... 67108864`; `TIMEOUT` |
| U (control) | 512 MiB | ≈ 536,870,928 per retry/read; old-gen jump ≈ 512 MiB in `jstat` | add `OK` |

In rejected cases, repeated retries produce no growth in old gen attributable to the probe. Optional `addbig` (stock): add returns OK, peer file length = D+20; restart → master initialization fails citing `Invalid file length D+12`.

> **A7 (2026-12-08, stage 4 audit, before any reading).** **Exact bands (cluster tier).** Instrument: JFR `allocationSize` is the exact object size of every allocation outside a TLAB (and of the allocation that opened a new TLAB); a ≥ 16 MiB array cannot fit an existing TLAB on this heap, so it is always one of the two events; the accepted cases and control U show that the instrument sees these arrays. Allowance: size band [align8(L+16), align8(L+16) + 64 B] (header layout only). Claim observables: (i) accepted case (L ≤ cap: stock L = 16,777,215; A L = 16,777,215 / 16,777,217 / 50,331,648; U all four L): ≥ 1 event at `RotateFile.read(Path)` line 80 with size in the band (16,777,232 / 16,777,240 / 50,331,664 / 536,870,928); expected count 2 (A6 (5)), recorded. (ii) Rejected case (stock L = 16,777,217 / 50,331,648 / 536,870,912; A L = 536,870,912): no allocation event with a `RotateFile` frame of ≥ 1 MiB in the window, and ≥ 1 master-log line with the exact `Invalid file length <L>, either less than 0 or greater then max allowed size <cap>` (cap 16777216 / 67108864). (iii) Baseline p0 per jar: no `RotateFile` event ≥ 1 MiB. Recorded, not banded (consequences, not needed by the claim): the probe's `OK`/`TIMEOUT`, the retry count, `jstat`/GC-log old-gen changes, unattributed allocations ≥ 1 MiB.
>
> Verdicts: **Confirmed — caps** if (i)–(iii) hold for every case of stock, A and U (the threshold then moves with the jar: 16,777,217 and 48 MiB rejected by stock, accepted by A; 512 MiB rejected by A, accepted by U). **Refuted — does not cap** if any rejected case shows a `RotateFile` allocation ≥ L. **Not confirmed** if U shows no 536,870,928-byte event, if an accepted case shows no event in the band (instrument or workload did not reach the read), or if a rejected case lacks the exact log line (read path not taken). Optional `addbig`: recorded only.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Allocations ≈ L for L ≤ cap, none for L > cap, for both stock and 64 MiB jars; threshold moves with the jar | Claim confirmed in the real daemon |
| An allocation ≥ L from `RotateFile.read` with L > cap | Claim wrong |
| Control jar U: 512 MiB allocation observed | Positive control: same workload moves heap when the check cannot bind |
| Control jar U: no large allocation | Workload did not reach the read (wrong dir, wrong storage impl, ZK storage in use); not confirmed |
| Stock L > cap: no "Invalid file length" line and add `OK` | Read path not taken (file not at `peers/pL/peer_config-0`, or `.crc` mismatch); not confirmed |
| Optional `addbig`: master fails on restart | Confirms the write/read framing inconsistency (secondary) |

> **A8 (2026-12-08, stage 4 audit, before any reading).** **Reading of these rows.** The rows above map to the verdict words of A7. "Allocations ≈ L" means the A7 size band; "none for L > cap" means no `RotateFile` event ≥ 1 MiB plus the exact log line. The probe outcome columns of B3f are recorded only (A7).

**B3h. Controls.**
- Baseline add (step 3) gives the background allocation from the add path without a crafted file.
- Same crafted file and client call across jars; only the constant differs (verified with `javap`).
- The JFR stack filter ties each allocation to `RotateFile.read(Path)`; log messages tie rejections to line 76/77 with the exact L.
- Fresh peer id per case so the in-memory `peers` map and `checkQueuesDeleted` (`ReplicationPeerManager.java:120-127`) cannot short-circuit the storage read.

**B4. Risks and cleanup.**
- Disk: crafted files are 4 bytes; JFR files tens of MB; `addbig` writes ~16 MiB; all under `/mydata/<user>/`. Nothing on shared storage; never build in the shared source tree.
- Heap: control jar with L = 512 MiB needs `HBASE_HEAPSIZE=2g`; do not use L near 2^31 with jar U (OOM / "Requested array size exceeds VM limit", aborts the master).
- Stuck procedures: a rejected add retries until the crafted dir is removed; always run B3c step 4. If HBase is stopped with a stuck procedure, remove the crafted dir before the next start (it is replayed from the procedure store) or wipe `/mydata/<user>/hb-run/`.
- The optional `addbig` leaves storage unreadable; delete `peers/big` before restarting.
- Ports: standalone uses 16000/16010/16020/16030/2181; check they are free (`ss -ltn`) first.
- End: `stop-hbase.sh`; `jps` shows no `HMaster`/`HRegionServer`/surefire JVMs; restore stock jar; `rm -rf /mydata/<user>/hb-run /mydata/<user>/hbase-unit/*/target/test-data` when done.

## C. Sources read

hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java
hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFile.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationStorageFactory.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeerStorageType.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeers.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/CopyReplicationPeers.java
hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSReplicationPeerStorage.java
hbase-replication/pom.xml
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/ReplicationPeerManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/ModifyPeerProcedure.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (lines 794-820, grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/VerifyWALEntriesReplicationEndpoint.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java (grep)
hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/ProcedureUtil.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/replication/ReplicationPeerConfigUtil.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Admin.java (grep)
hbase-protocol-shaded/src/main/protobuf/HBase.proto
hbase-common/src/main/resources/hbase-default.xml (grep)
conf/hbase-site.xml
bin/hbase (grep)
pom.xml (surefire settings)
https://issues.apache.org/jira/browse/HBASE-27110 (cited by reference from the source; not fetched)

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node `pc99`), verdict filed.** Results: `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md`. Amendments A1–A8 (audit, before any reading; frozen sha256 `9e1d1dbd1cf96724343f28b2f73d35a5d8cce7d9c88033ad9e8dc428c499a114`) and A9 (runbook defect 1, cluster tier restarted; sha256 `e67408b3f7cc55e5d373c560ac826c84fe211df884171dca76bfec5841a5c2c5`).

- **Unit: Confirmed — caps** (B2g row 1 + control). `RotateFile.read` allocated exactly align8(L+16) bytes plus a constant 282,064 B for L ≤ M and 97–98 KB for L > M, with `Invalid file length <L>, … <M>`, at M = 1/16/64 MiB; the M = ∞ control allocated 268,717,824 B for L = 256 MiB. The real `FSReplicationPeerStorage` behaved the same at 16 MiB.
- **Cluster: Confirmed — caps** (B3g row 1 + control U). Standalone HMaster with `filesystem` peer storage: JFR events at `RotateFile.java:80` of 2 × align8(L+16) per accepted add (16,777,232 / 16,777,240 / 50,331,664 / 536,870,928 B), none for the L a jar rejects (16 exact log lines each); 16,777,217 and 48 MiB rejected by the stock jar and admitted by the 64 MiB jar, 512 MiB rejected by 64 MiB and admitted by ∞.
- **Effect:** caps. **Outcome class: true positive** (estimate positive). Owner call: a counting fix to `analyze.py` after the readings (strict reading: weak true positive).
- **Secondary (A3 inconsistency) confirmed in both tiers:** a payload D ∈ [M−11, M] (D = 16,777,210) is stored but unreadable (`Invalid file length D+12`); in the daemon the add never completes (RegionServer refresh fails) and the next master start aborts.
- Corrections to this file's text: an add over an existing directory reads the file twice (`FSReplicationPeerStorage.java:99,231`), so 2 × L per add; with CMS and a 2 GiB heap the 512 MiB control arrays went to eden, not old gen; step 4's `rm -rf` must not run after an accepted add (`removePeer` then fails for ever, A9).
