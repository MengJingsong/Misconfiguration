# FSReplicationPeerStorage_MAX_FILE_SIZE — verification solution  <!-- file: cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given: [`RotateFile.java:66`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L66), which is the constructor assignment `this.maxFileSize = maxFileSize;`, not an if statement. The limit is enforced by two checks in the same class. The main one, which this file is named after, is in `write(byte[])`: [`RotateFile.java:163`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L163) `if (data.length > maxFileSize)`. The second is in the private `read(Path)`: [`RotateFile.java:76`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L76) `if (length <= 0 \|\| length > maxFileSize)` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The write check stops a replication-peer `peer_config` rotate file from being written once its payload is over 16 MiB, so each file on disk stays at or below `MAX_FILE_SIZE + 20` bytes. The read check stops a single read from allocating more than 16 MiB of heap for a file's length field. Neither check limits the in-memory copies that exist before the check runs, or the copy kept in the master's procedure store. There is also a 12-byte gap: payloads just under the limit are written but then fail to read back. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hbase/blob/rel/2.6.7/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

## A. Constraint trace

**A1. The constraint.**
- **Name and kind:** `MAX_FILE_SIZE` in `FSReplicationPeerStorage`, a hard-coded constant. It is declared
  `private static final long MAX_FILE_SIZE = 16 * 1024 * 1024;` at
  [`FSReplicationPeerStorage.java:221`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java#L221).
  It is the only production value ever passed into `RotateFile`'s `long maxFileSize` constructor
  parameter (`RotateFile.java:64-66`). The three call sites are `FSReplicationPeerStorage.java:224`
  (`read`), `:229` (`write`) and `:236` (`delete`). The only other caller is the test
  `TestRotateFile.java:72`, which passes 1024.
- **Why the file name is qualified:** the bare name is ambiguous, because
  `StoreFileListFile.java:90` declares another `MAX_FILE_SIZE`. Hence `FSReplicationPeerStorage_MAX_FILE_SIZE`.
- **Unit and default:** bytes; 16 MiB = 16777216.
- **`*-default.xml`:** there is no entry, and no configuration key, JVM property or `-D` option sets it.
  Changing it means editing the source and rebuilding the `hbase-replication` jar.
- **When it applies:** only when the replication-peer storage is the filesystem implementation.
  That is selected by `hbase.replication.peer.storage.impl=filesystem` (`ReplicationStorageFactory.java:33-53`,
  enum `ReplicationPeerStorageType.java`, `FILESYSTEM(FSReplicationPeerStorage.class)`). The default is
  `ZOOKEEPER` (`ReplicationStorageFactory.java:37-38`), in which case this constant is never used.
  The storage-impl key is read when `ReplicationPeerManager` is created and when the configuration
  changes online (`ReplicationPeerManager.java:428-441, 456-459`; `ReplicationPeers.java:103-105`).
  It is not in `hbase-default.xml`; set it in `hbase-site.xml`, and restart (or `update_config`).
- **Who reads it:** the HMaster (`ReplicationPeerManager`, through `AddPeerProcedure` and the other peer
  procedures), every RegionServer (`ReplicationPeers`), and tools (`VerifyReplication`, `hbck`
  `ReplicationChecker`, `CopyReplicationPeers`).

**A2. What it caps.**
- **Disk:** the size of each rotate file `${hbase.rootdir}/<hbase.replication.peers.directory, default
  "peers">/<peerId>/peer_config-{0,1}` (`FSReplicationPeerStorage.java:69-83, 73`). The quantity compared
  at `:163` is `data.length`, the serialized peer config: `ReplicationPeerConfigUtil.toByteArray` =
  `"PBUF"` magic (4 bytes) + `ReplicationPeer` protobuf (`ReplicationPeerConfigUtil.java:393-396`).
- **Heap:** the size of the `byte[]` that one read allocates for a rotate file. The quantity
  compared at `:76` is `length`, the 4-byte length prefix read from the file. When the check passes,
  `new byte[length]` is allocated at `:80`.
- **File layout (`RotateFile.java:137-150`):** `int protoLen | RotateFileData{int64 timestamp=1;
  bytes data=2}` (`HBase.proto:273-276`) `| int crc32`.
- **File size arithmetic:** file size = `protoLen + 8`. `protoLen = data.length + 1 + varint(timestamp) + 1 + varint(data.length)`.
  With a 2026 wall-clock timestamp (about 1.78e12 ms, 41 bits) the timestamp varint is 6 bytes. A
  `data.length` in [2^21, 2^28) has a 4-byte varint, a length in [2^14, 2^21) has 3 bytes, and one in [2^7, 2^14) has 2 bytes.
  So at the 16 MiB limit, `protoLen = data.length + 12` and the file is `data.length + 20` bytes.

**A3. Mechanism.**
1. **Peer add.** `AddPeerProcedure.updatePeerStorage` (`AddPeerProcedure.java:94-97`) calls
   `ReplicationPeerManager.addPeer` (`ReplicationPeerManager.java:183-193`), which calls
   `FSReplicationPeerStorage.addPeer` (`FSReplicationPeerStorage.java:93-115`). That optionally creates an empty
   `disabled` file (`:105-107`) and then calls `write(fs, peerDir, "peer_config", toByteArray(cfg))`
   (`:110`, `:228-233`). Peer config updates take the same route through `updatePeerConfig` (`:152-161`). Every
   write first builds a new `RotateFile(fs, dir, name, MAX_FILE_SIZE)` (`:229`, which reaches the given
   line `RotateFile.java:66`) and calls `read()` to find the next slot.
2. **The write check.** [`RotateFile.java:163`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L163):
   `if (data.length > maxFileSize)` throws `IOException("Data size N is greater than max allowed size
   16777216")` before anything is created. Nothing is written and no old file is deleted.
   - What happens next: `FSReplicationPeerStorage.addPeer` wraps the exception as `ReplicationException`
     (`:111-113`). `ModifyPeerProcedure.executeFromState` catches it in `UPDATE_PEER_STORAGE`
     (`ModifyPeerProcedure.java:295-301`) and calls `suspend()` (`:260-271`). That is an exponential
     back-off from 1 s up to 10 min (`ProcedureUtil.java:341-370`), retried indefinitely, using
     `skipPersistence`. The client's `addReplicationPeer` never completes, and waits until
     `hbase.client.procedure.future.get.timeout.msec` / `sync.wait.timeout` (10 min,
     `HBaseAdmin.java:308-310`).
   - Each retry re-runs `FSReplicationPeerStorage.addPeer`. `fs.exists(peerDir)` is true only if `disabled` was
     created. `read` returns null, `createNewFile(disabled)` returns false without an error, and the
     write check throws again. Retries add no bytes to disk.
3. **Write when the check passes.** `RotateFile.java:167-177`: writes `files[nextFile]` with overwrite, then
   deletes the other file (a delete failure is ignored). In steady state one file exists. For a short
   moment two files coexist, at most 2 x (16777216 + 20) bytes. The first write goes to `peer_config-0`
   (`select` returns 1 when both are null, `:95-96`, so `nextFile = 0`, `:126`).
4. **The read check.** [`RotateFile.java:76`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L76):
   `if (length <= 0 || length > maxFileSize)` throws `IOException("Invalid file length ...")` before
   `new byte[length]` (`:80`). That exception is not `FileNotFoundException` or `EOFException`, so it is not swallowed by
   `read()` (`:119-123`). It propagates: `FSReplicationPeerStorage.getPeerConfig`/`listPeerIds` turn it into
   `ReplicationException` (`:184-185`, `:205-206`).
   - When the length passes but the body is short, `readFully` throws `EOFException` after the
     allocation, and the file is skipped (`:121-122`).
5. **Overshoot and inconsistency (the gap).** The write check compares the raw payload
   (`data.length`), but the read check compares `protoLen = data.length + 12`.
   - **Effect:** a payload of 16777205..16777216 bytes passes the write check and is written (a file of up to
     16777236 bytes). Every later read of it throws `Invalid file length 1677721x ... 16777216`.
   - **Predicted consequences** (from the code, to be confirmed):
     - RegionServer peer refresh fails: `ReplicationPeers.addPeer` → `createPeer` → `getPeerConfig` (`ReplicationPeers.java:84-100`).
     - Any later `updatePeerConfig` or `removePeer` fails on its leading `read()` (`FSReplicationPeerStorage.java:229-239`).
     - A master restart fails in `ReplicationPeerManager.create` → `listPeerIds` (`ReplicationPeerManager.java:428-441`).
   - **Bound:** the disk overshoot past the constant is at most 20 bytes plus the checksum sidecar on a
     `ChecksumFileSystem`.
6. **What the write check does not limit.** The payload is already fully in heap when the check runs
   (RPC request, parsed `ReplicationPeerConfig`, `toByteArray` result). So the write side caps disk, not
   master heap. When the check passes, `ByteString.copyFrom` and `toByteArray` (`:138-140`) add two more
   copies of at most about 16 MiB.

**A4. Other consumers.**
- **Master procedure store:** `AddPeerProcedure`/`UpdatePeerConfigProcedure` serialize the full peer config
  into the procedure state (`AddPeerProcedure.java:111-115`), which is persisted in the master local region
  `${hbase.rootdir}/MasterData` (`MasterRegionFactory.java:57`). This happens whatever the payload size, including
  payloads above the limit. `HRegion` checks `hbase.server.keyvalue.maxsize` only for
  increment/append (`HRegion.java:4107-4114`); for puts the check sits in `RSRpcServices.java:968-975`, which the
  master region does not go through.
- **Master and RegionServer heap:** the in-memory peer cache (`ReplicationPeerManager.peers`,
  `ReplicationPeers.peerCache`), RPC buffers (request size limited only by `hbase.ipc.max.request.size`,
  256 MiB, `RpcServer.java:181, 196`), and the client.
- **ZooKeeper storage:** with the ZooKeeper storage the same data is limited by ZooKeeper's `jute.maxbuffer`
  instead; that is out of scope.
- **Checksum sidecars:** on `LocalFileSystem` (a `ChecksumFileSystem`) every file gets a `.<name>.crc`
  sidecar of `8 + 4*ceil(len/512)` bytes, outside this constraint.

**A5. Evidence beyond the source.**
- `hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFile.java:102-110`
  (`testMaxFileSize`, cap 1024): asserts that a write of 1025 bytes throws and that reading a 1025-byte payload throws.
  It does not test the gap at 1015..1024.
- `hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSReplicationPeerStorage.java`.
- HBASE-27110 (peer storage abstraction, key `hbase.replication.peer.storage.impl`, fix versions 2.6.0 and
  3.0.0-alpha-4): https://issues.apache.org/jira/browse/HBASE-27110
- HBASE-27727 ("Implement filesystem based Replication peer storage"), as linked from HBASE-28375:
  https://jira.apache.org/jira/browse/HBASE-28375
- Online migration between storages, HBASE-27783: https://jira.apache.org/jira/browse/HBASE-27783
- Published 2.6 source of the class:
  https://hbase.apache.org/2.6/devapidocs/src-html/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.html

## B. Verification solution

**B1. Claim under test.** With `FSReplicationPeerStorage` (`maxFileSize` = 16777216), a peer config whose
serialized size `L` is greater than 16777216 bytes is never written to disk; the peer directory holds no `peer_config-*`
file and gains no bytes on retries. For `L <= 16777216` the single rotate file is exactly `L + 20` bytes, so
peer-storage disk per peer is at most 16777236 bytes in steady state. Separately, one `RotateFile` read never
allocates a buffer larger than `maxFileSize`.

Secondary claim, about the gap:
- `L` in 16777205..16777216 is written but cannot be read back.

The claim is wrong if any of these happens:
- a `peer_config-*` file larger than `maxFileSize + 20` appears;
- any `peer_config-*` file appears for `L > maxFileSize`;
- the peer directory grows across retries;
- a read with a length prefix above the limit allocates about that many bytes.

### B2. Unit tier

**B2a. Environment and build.**
- **Toolchain and copy:** JDK 8, Maven 3.5+. Copy the tree to local disk first:
  `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, where `$WORK` is a local-disk directory with at least 10 GB free.
- **Build:** `cd $WORK/hbase-src && mvn -pl hbase-client,hbase-replication -am install -DskipTests -Dhadoop.profile=3.0`.
- **Test sources (two new files):**
  - `hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFileCap.java` (same package, so it
    can call the package-private static `RotateFile.write(FileSystem, Path, long, byte[])`, `RotateFile.java:135-150`).
  - `hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSPeerStorageCap.java`.
- **JVM:** the default surefire argLine (`-Xmx2200m`, `pom.xml:728-743`), which is enough for 32 MiB
  payloads and their copies.
- **Filesystem:** the test filesystem is `LocalFileSystem` under
  `target/test-data/...` (`HBaseCommonTestingUtility.getDataTestDir`), on the local disk of the copy.

**B2b. Knobs.**
- **`maxFileSize` (RotateFile constructor):** C ∈ {1024, 1048576, 16777216}.
  - 1024 matches the existing test, 16777216 is the production constant, and 1 MiB is in between.
  - The values also cover the three varint widths of `data.length` (2, 3 and 4 bytes). The per-C overhead is therefore
    o(C) = 10 / 11 / 12 bytes, and the read gap is `C-o(C)+1 .. C`.
- **Production wiring:** for `FSReplicationPeerStorage` the knob is fixed at 16777216. That test checks that the
  constant really reaches `RotateFile`.

**B2c. Workload.**
- **TestRotateFileCap, write side.** For each C, a fresh directory `dir/C-L`; then
  `rf = new RotateFile(FS, dir, "f", C); rf.read();`
  - Write lengths: `L ∈ {C/2, C-o(C), C-o(C)+1, C, C+1, 2C}` (for C=16 MiB: 8388608, 16777204, 16777205,
    16777216, 16777217, 33554432).
  - For `L <= C`, call `rf.write(new byte[L])` five times, so that both slots rotate.
  - Then open a fresh `new RotateFile(FS, dir, "f", C).read()` to test read-back.
- **TestRotateFileCap, read side.** For each C, write a hand-crafted `f-0`
  (`FSDataOutputStream`: `writeInt(H)` then 16 zero bytes) with header `H ∈ {C-o(C) (≤C, short body),
  C+1, Integer.MAX_VALUE}`, and call `new RotateFile(FS, dir, "f", C).read()`.
  - `H <= C` gives the positive control: the allocation happens, then `EOFException`.
- **TestFSPeerStorageCap.** Uses `CommonFSUtils.setRootDir(conf, UTIL.getDataTestDir("peers-cap"))`, then
  `new FSReplicationPeerStorage(FS, conf)` (as `TestFSReplicationPeerStorage.java:44-50`).
  - Peer config: `ReplicationPeerConfig.newBuilder().setClusterKey("127.0.0.1:2181:/nopeer")
    .putConfiguration("pad", <ascii string of n chars>).build()`.
  - Pick n by iterating `n += target - ReplicationPeerConfigUtil.toByteArray(cfg).length` until the length
    equals the target `L ∈ {8388608, 16777204, 16777216, 16777217, 33554432}`.
  - Call `addPeer("p"+L, cfg, true)` and record the outcome; then `getPeerConfig("p"+L)` and record the outcome.

**B2d. Observables and instruments.**
- **Per case, record:**
  - the write outcome (ok, or the exception message);
  - from `FS.listStatus(dir)`, filtered to non-`.crc` names: the number of files, the largest file length, and the total bytes;
  - the total including `.crc`;
  - the read-back outcome.
- **Read-side allocation:** measure `((com.sun.management.ThreadMXBean)
  ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())` immediately before and after
  `read()`.
- **Output:** print one TSV line per case, `C L op outcome files maxLen totalNoCrc totalWithCrc allocDelta`,
  to stdout. Surefire writes it to `target/surefire-reports/*-output.txt`.
- **What cannot be observed:** the allocation delta also includes stream and buffer overhead (a few KiB to tens of KiB) and
  cannot isolate the single `byte[]`. That is why the threshold is relative (below).

**B2e. Procedure.**
1. Write the two test classes as described in B2c and B2d (JUnit 5, `@Tag(SmallTests.TAG)`/`MediumTests`,
   `HBaseCommonTestingUtility`, `cleanupTestDir()` in `@AfterAll`).
2. `cd $WORK/hbase-src && mvn -pl hbase-client test -Dtest=TestRotateFileCap -Dhadoop.profile=3.0`
3. `mvn -pl hbase-replication test -Dtest=TestFSPeerStorageCap -Dhadoop.profile=3.0`
4. Collect the TSV lines from `*/target/surefire-reports/*TestRotateFileCap-output.txt` and
   `*TestFSPeerStorageCap-output.txt`.
5. `mvn clean` is optional. The test data is under `target/test-data` and is removed by `cleanupTestDir`.

**B2f. Predictions.** Stated before any run; o(C) = 10, 11, 12 for C = 1024, 1048576, 16777216.

Write side, per C:

| L | write | files after 5 writes | max file length | read-back |
|---|---|---|---|---|
| C/2 | ok | 1 | L+o(C)+8 (C=16 MiB: 8388628) | ok, returns L bytes |
| C-o(C) | ok | 1 | C+8 (16777224) | ok |
| C-o(C)+1 | ok | 1 | C+9 (16777225) | **IOException "Invalid file length C+1"** (gap) |
| C | ok | 1 | C+o(C)+8 (16777236) | **IOException "Invalid file length C+o(C)"** (gap) |
| C+1 | IOException "Data size C+1 is greater than max allowed size C" | 0 | — | null |
| 2C | same IOException | 0 | — | null |

- **Total bytes (no `.crc`):** equal to the max file length (one file) after the 5 writes; never above C+o(C)+8.
- **TestFSPeerStorageCap (C fixed at 16777216):**
  - 8388608 and 16777204: `addPeer` ok, `peer_config-0` = L+20, `getPeerConfig` ok.
  - 16777216: `addPeer` ok, file 16777236, `getPeerConfig` throws `ReplicationException` (cause: Invalid file length 16777228).
  - 16777217 and 33554432: `addPeer` throws `ReplicationException` (cause: Data size ...); no `peer_config-*` file.

Read side, per C:
- H = C-o(C): `read()` returns null (`EOFException` swallowed), and allocDelta ≥ H. This is the positive control.
- H = C+1 and H = 2^31-1: `IOException "Invalid file length"`, and allocDelta < min(H/4, 1 MiB).
  For C=1024, use the absolute bound allocDelta < 1 MiB, since H/4 is small.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| For L > C: no `f-*` file, IOException at write | write check caps disk as traced (claim holds) |
| For L ≤ C: exactly one file of L+o(C)+8 after 5 writes | rotation keeps one slot; size follows payload under cap (positive control for the disk instrument) |
| Any file > C+o(C)+8, or a file present for L > C, or 2 files after 5 writes | **claim wrong** (cap bypassed or rotation leaks) |
| L in gap writes ok but read-back throws | secondary claim (write/read check inconsistency) confirmed |
| L in gap reads back ok | gap analysis wrong (e.g. timestamp varint width differs; check `EnvironmentEdgeManager`) |
| H > C: IOException with small allocDelta; H ≤ C: allocDelta ≥ H | read check caps per-read heap allocation (claim holds; control moved) |
| H > C: allocDelta ≈ H or OutOfMemoryError | **claim wrong** for the read side |
| H ≤ C: allocDelta small | instrument not sensitive (TLAB accounting off?) → not confirmed; rerun with `-XX:-UseTLAB` or check JVM supports thread allocation counters |
| TestFSPeerStorageCap outcomes match RotateFile ones at C=16 MiB | constant is wired to RotateFile as traced |

**B2h. Controls.**
- **L ≤ C:** the same code path and instruments show file size tracking L. This rules out "nothing is ever written".
- **H ≤ C:** shows that allocation is visible to the instrument, so a small delta for H > C means the check blocked it.
- **Fresh directory per case:** rules out leftovers from earlier cases.
- **Excluding `.crc` files** separates the `ChecksumFileSystem` sidecar from the rotate file. Report the sidecar
  as a separate column.
- **Checking the varint arithmetic:** print `protoLen` (the first 4 bytes of the file) for each written file and
  confirm it equals `L + o(C)`.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with JDK 8 (or 11), at least 8 GB RAM and at least 10 GB free local disk at `$WORK`.
- **Daemons:** standalone mode, in which one JVM runs HMaster plus an embedded RegionServer and ZooKeeper, on
  `LocalFileSystem`. This is enough because the constant governs files under `hbase.rootdir`, whatever the filesystem.
- **Build:**
  - `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/ && cd $WORK/hbase-src`
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK`, then `export HBASE_HOME=$WORK/hbase-2.6.7`
- **`$HBASE_HOME/conf/hbase-env.sh`:**
  - `export JAVA_HOME=<jdk8>`
  - `export HBASE_HEAPSIZE=4G` (a 32 MiB peer config means about 128 MiB of transient copies; UTF-16 strings double them)
  - `export HBASE_LOG_DIR=$WORK/logs`
  - `export HBASE_PID_DIR=$WORK/pids`
  - `export HBASE_MANAGES_ZK=true`
- **`$HBASE_HOME/conf/hbase-site.xml`:**

```xml
<property><name>hbase.cluster.distributed</name><value>false</value></property>
<property><name>hbase.rootdir</name><value>file://$WORK/data/hbase</value></property>
<property><name>hbase.tmp.dir</name><value>$WORK/data/tmp</value></property>
<property><name>hbase.zookeeper.property.dataDir</name><value>$WORK/data/zk</value></property>
<property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
<property><name>hbase.replication.peer.storage.impl</name><value>filesystem</value></property>
<!-- shorter retry back-off so the rejected write is re-attempted visibly within a minute -->
<property><name>hbase.procedure.retry.max.sleep.time.ms</name><value>10000</value></property>
```

  Write `$WORK` as the literal absolute path.
- **WAL:** `hbase.wal.dir` defaults to under the root directory.
- **Restart:** every change needs a restart (`stop-hbase.sh` / `start-hbase.sh`).

**B3b. Knobs.**
- **The constant is not settable at runtime.** The main knob is therefore the workload's serialized peer-config size `L`
  across the fixed boundary 16777216: L ∈ {8388608, 16777204, 16777217, 33554432}, plus the gap value 16777216, which is run last.
- **Optional second knob value (moves the cap):** a distribution with the constant patched to 4 MiB.
  1. In a second source copy, run `sed -i 's/MAX_FILE_SIZE = 16 \* 1024 \* 1024/MAX_FILE_SIZE = 4 * 1024 * 1024/'
     hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java`.
  2. Run `mvn -pl hbase-replication install -DskipTests -Dhadoop.profile=3.0`.
  3. Copy `hbase-replication/target/hbase-replication-2.6.7.jar` over the jar of the same name in `$HBASE_HOME/lib/`
     of a second extracted distribution.
  4. Rerun with L ∈ {2097152, 4194292, 4194305, 8388608}. For C=4194304, o = 12, so the gap is 4194293..4194304.
- **Peer state:** the peer is added DISABLED in all runs (so that the RegionServer does not try to ship to the nonexistent peer cluster).

**B3c. Workload.**
- **Client program `PeerPad.java`:** compiled with
  `javac -cp "$($HBASE_HOME/bin/hbase classpath)" PeerPad.java` and run with
  `java -cp "$($HBASE_HOME/bin/hbase classpath):." PeerPad <peerId> <L> <timeoutSec>`. Keep it in `$WORK/client`, not the source tree. It does the following:
  1. Builds `ReplicationPeerConfig.newBuilder().setClusterKey("127.0.0.1:2181:/hbase-nopeer")
     .putConfiguration("pad", "x".repeat-equivalent of n).build()`. With the default `replicateAllUserTables=true`
     and an empty namespaces/table-CF list it passes `checkPeerConfig` (`ReplicationPeerManager.java:282-330`).
     The znode `/hbase-nopeer/hbaseid` does not exist, so `readClusterIdZNode` returns null and the same-cluster check passes
     (`ReplicationPeerManager.java:398-415`, `ZKClusterId.java:58-76`).
  2. Picks n so that `ReplicationPeerConfigUtil.toByteArray(cfg).length == L`, by iterating as in B2c. It prints n, L,
     the predicted `protoLen = L+12`, and the predicted file size `L+20`.
     - The master stores the same content: `updateReplicationBasePeerConfigs` is a no-op when
       `hbase.replication.peer.base.config` is unset (`ReplicationPeerConfigUtil.java:443-466`).
  3. Calls `admin.addReplicationPeerAsync(peerId, cfg, false).get(timeoutSec, SECONDS)` and prints `OK`, or the
     exception class and message.
  - **Timeout:** use 60 s.
- **Size check:** 33554432 bytes is far below the 256 MiB RPC limit.
- **Duration:** about 1-2 minutes per case.

**B3d. Observables and instruments.**
- **Disk, after each case and again 60 s later:**
  - `ls -l --block-size=1 -a $WORK/data/hbase/peers/<peerId>/` (rotate files and `.crc` sidecars);
  - `du -sb $WORK/data/hbase/peers`.
- **Uncapped consumer (A4):** `du -sb $WORK/data/hbase/MasterData` before and after each case.
- **Master log:** `$WORK/logs/hbase-*-master-*.log`. Grep for:
  - `Data size .* is greater than max allowed size`
  - `update peer storage for peer .* failed`
  - `Invalid file length`
  - Count the retry lines over 60 s.
- **Peer and procedure state:** `echo "list_peers" | $HBASE_HOME/bin/hbase shell -n` and
  `echo "list_procedures" | $HBASE_HOME/bin/hbase shell -n`.
- **Not observable here:** heap for the read buffer. It is a short-lived 16 MiB array, and `jstat -gc` cannot attribute it.
  The read-side heap claim is covered by the unit tier only.

**B3e. Procedure.**
1. `rm -rf $WORK/data $WORK/logs; mkdir -p $WORK/data $WORK/logs $WORK/client`, then `$HBASE_HOME/bin/start-hbase.sh`.
   Wait until `echo status | hbase shell -n` shows `1 active master`.
2. `du -sb $WORK/data/hbase/MasterData` (baseline).
3. Run these cases in order: `PeerPad p1 8388608 60`, `PeerPad p2 16777204 60`, `PeerPad p4 16777217 60`, `PeerPad p5 33554432 60`.
   After each, take the B3d readings; for p4 and p5, wait 60 s and repeat the `ls`/`du`.
4. Gap case, last: `PeerPad p3 16777216 60`, then the B3d readings, plus a grep of the master log for `Invalid file length`.
5. Optional, gap persistence:
   - `$HBASE_HOME/bin/stop-hbase.sh`, then `start-hbase.sh`.
   - Watch the master log for 2 min for `Cannot get the list of peers` / `Invalid file length` and for master initialization failure.
6. Stop and wipe:
   - `$HBASE_HOME/bin/stop-hbase.sh`, then `jps`. If `HMaster`/`HQuorumPeer` is still listed, run
     `$HBASE_HOME/bin/hbase-daemon.sh stop master`, then `kill <pid>`.
   - Then `rm -rf $WORK/data`. Suspended procedures p4 and p5 would otherwise resume on the next start.
7. Optional: steps 1-6 with the 4 MiB-patched distribution and its L values.

**B3f. Predictions.** Stated before any run.

| Peer | L | client | peers/<id>/ (non-crc) | du peers growth | log | list_peers |
|---|---|---|---|---|---|---|
| p1 | 8388608 | OK | `disabled` 0 B, `peer_config-0` = 8388628 B | ≈ 8388628 + sidecars (≈65.5 KiB) | none | p1 DISABLED |
| p2 | 16777204 | OK | `peer_config-0` = 16777224 B | ≈ 16777224 + ≈131 KiB | none | p2 |
| p4 | 16777217 | TimeoutException after 60 s | only `disabled`, no `peer_config-*` | ≈ 0 (≤ 1 KiB), unchanged after 60 s more | `Data size 16777217 is greater than max allowed size 16777216`, repeated with back-off (1, 2, 4, 8, 10, 10 s ...) | p4 absent |
| p5 | 33554432 | TimeoutException | only `disabled` | ≈ 0 | `Data size 33554432 ...` repeated | absent |
| p3 (gap) | 16777216 | storage step succeeds; client OK or Timeout, depending on the RS refresh | `peer_config-0` = 16777236 B | ≈ 16777236 | `Invalid file length 16777228, ... 16777216` (RS refresh; peer config read) | p3 listed by master (from memory) |

- **Cap bound:** in all cases, no `peer_config-*` file exceeds 16777236 B, and `du -sb peers` never exceeds the sum of the
  p1/p2/p3 file sizes plus sidecars and empty `disabled` files.
- **MasterData (the uncapped control):** grows for p4 and p5 by roughly ≥ L each (the procedure state is persisted
  at submit), even though `peers/` does not grow.
- **Optional restart after p3:** master initialization fails, or logs `ReplicationException`, from `listPeerIds`.
- **Optional 4 MiB distribution:** 2097152 → 2097172 B. 4194292 → 4194312 B. 4194305 and 8388608 → no file, and the log shows
  `... max allowed size 4194304`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| p4/p5: no `peer_config-*`, peers du flat over 60 s, "Data size ... greater than max allowed" in log | cap governs actual disk (claim holds) |
| p1/p2: file = L+20 | usage follows the workload under the cap (positive control for instruments/workload) |
| MasterData grows by ~L for p4/p5 | the bytes reached the master; their absence from `peers/` is due to the check, not to a failed RPC |
| Any `peer_config-*` file > 16777236 B, or a file present for p4/p5, or peers du growing across retries | **claim wrong** |
| p4/p5 add succeeds | **claim wrong** (check bypassed) or the storage impl is not `filesystem` (check that `peers/` exists under rootdir at all) |
| p4 fails before the storage step (log shows pre-check / RPC size error instead) | not confirmed: the workload did not reach the check; fix the workload |
| p3 written, reads fail | gap confirmed (secondary) |
| p3 reads OK | gap analysis wrong |
| 4 MiB distribution: cutoff moves to 4194304 | the constant (not some other limit) sets the cap |

**B3h. Controls.**
- **Same program for every case, only L changes.** p1 and p2 show the disk instrument registers rotate-file bytes.
- **MasterData growth** shows that the oversize payload was delivered and processed.
- **Log messages** tie the absence of files to `RotateFile.java:163`, not to some other failure.
- **Checking the storage impl:** confirm that the `peers` directory appears under rootdir only once p1 is added. If p1 creates no file there,
  the storage is ZooKeeper (the config was not picked up), and the run is invalid.
- **The optional patched-constant run** isolates the constant as the cause of the cut-off point.
- **Fresh peer id per case**, so no rotate-slot interaction between cases.

**B4. Risks and cleanup.**
- **Disk:** at most about 100 MB under `$WORK/data` (peer files about 42 MB, MasterData about 80 MB, WALs). Builds
  need about 5-8 GB under `$WORK` and `~/.m2`. Do not point anything at shared or NFS storage.
- **Ports:** the standalone defaults are ZooKeeper 2181, master 16000/16010, RegionServer 16020/16030. Check for conflicts first
  (`ss -ltn`) and change `hbase.zookeeper.property.clientPort` if 2181 is taken; the PeerPad cluster key keeps
  `:2181` only as a nonexistent znode path, so update it to the chosen port.
- **Leftovers:**
  - Suspended `AddPeerProcedure`s (p4, p5) retry forever and resume after a restart. Always wipe `$WORK/data`
    after `stop-hbase.sh`.
  - After the p3 gap case, a restart may leave the master unable to initialize. Stop it with
    `hbase-daemon.sh stop master` / `kill`.
  - Check with `jps` that no `HMaster`, `HRegionServer`, `HQuorumPeer` or surefire JVM remains.
- **Unit tier:** data is under `target/test-data` in the copy and is removed by `cleanupTestDir()`. Remove the copy when done.

## C. Sources read

hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java
hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFile.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationStorageFactory.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeerStorageType.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeers.java
hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSReplicationPeerStorage.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/ReplicationPeerManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/ModifyPeerProcedure.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/AddPeerProcedure.java
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/PeerProcedureHandlerImpl.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (lines 240-250, 4095-4120)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFactory.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java (grep, name collision)
hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/ProcedureUtil.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/replication/ReplicationPeerConfigUtil.java
hbase-client/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeerConfig.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/protobuf/ProtobufMagic.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/HBaseAdmin.java (grep)
hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/ZKClusterId.java
hbase-protocol-shaded/src/main/protobuf/HBase.proto
hbase-common/src/main/resources/hbase-default.xml (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
conf/hbase-site.xml
pom.xml (revision, surefire argLine)
https://issues.apache.org/jira/browse/HBASE-27110 (search result)
https://jira.apache.org/jira/browse/HBASE-28375 (search result, links HBASE-27727)
https://jira.apache.org/jira/browse/HBASE-27783 (search result)
https://hbase.apache.org/2.6/devapidocs/src-html/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.html (search result)

## D. Stage-4 feedback

none yet
