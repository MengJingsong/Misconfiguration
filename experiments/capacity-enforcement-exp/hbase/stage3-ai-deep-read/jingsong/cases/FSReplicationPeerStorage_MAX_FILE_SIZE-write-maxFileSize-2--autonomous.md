# FSReplicationPeerStorage_MAX_FILE_SIZE — verification solution  <!-- file: cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RotateFile.java:163`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L163) — `if (data.length > maxFileSize)` in `RotateFile.write(byte[])` (this is also the main enforcement point on the write side) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive` — before any byte is written, the check rejects a replication peer-config payload larger than `FSReplicationPeerStorage.MAX_FILE_SIZE` (16 MiB). So each `peer_config-N` file under `<hbase.rootdir>/peers/<peerId>/` stays at or below 16 MiB + 20 bytes of framing. The cap is per file only: it does not limit the number of peers, master/RegionServer heap, or the copy kept in the procedure store. It is reachable only with `hbase.replication.peer.storage.impl=filesystem` (the default storage is ZooKeeper). |
| Ground | — |

Name parts: constraint `FSReplicationPeerStorage_MAX_FILE_SIZE` (qualified because a bare
`MAX_FILE_SIZE` is also declared in `hbase-server/.../storefiletracker/StoreFileListFile.java:90`);
function `write` (the method enclosing line 163); operand `maxFileSize`.

## A. Constraint trace

**A1. The constraint.**
- Name: `MAX_FILE_SIZE` in `org.apache.hadoop.hbase.replication.FSReplicationPeerStorage`. Kind:
  hard-coded constant (`private static final long`). It is declared at
  [`FSReplicationPeerStorage.java:221`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java#L221)
  as `16 * 1024 * 1024`, with the comment "16 MB is big enough for our usage here" (line 220).
- Path to the check: each of the three static helpers `read`/`write`/`delete` builds
  `new RotateFile(fs, dir, name, MAX_FILE_SIZE)` (`FSReplicationPeerStorage.java:224, 229, 236`).
  The constructor stores the value in the field `RotateFile.maxFileSize`
  (`RotateFile.java:48, 64-66`), and line 163 compares against that field.
- Unit: bytes. Value: 16,777,216. It has no `hbase-default.xml` entry, no configuration key and no
  system property, so the value cannot be changed without recompiling.
- Gating configuration (the second source, not the limit itself): `FSReplicationPeerStorage` is used
  only when `hbase.replication.peer.storage.impl` (`ReplicationStorageFactory.java:33`) is
  `filesystem` (`ReplicationPeerStorageType.FILESYSTEM`) or the class name.
  - The default is `ZOOKEEPER` (`ReplicationStorageFactory.java:37-38`), and the key has no
    `hbase-default.xml` entry.
  - The key goes in `hbase-site.xml` and is read by the HMaster (`ReplicationPeerManager.create`,
    `ReplicationPeerManager.java:428-431`, called from `HMaster.java:811-812`) and by every
    RegionServer (`ReplicationPeers.java:55-60`).
  - Both register `onConfigurationChange`, so `update_all_config` swaps the storage online
    (`ReplicationPeerManager.java:457-460`, `ReplicationPeers.java:151-154`). This solution still sets
    it before the first start, on an empty cluster, so no peers are stranded in the other store.
- Which processes enforce it: line 163 runs in the HMaster (the `AddPeerProcedure` /
  `UpdatePeerConfigProcedure` storage step). The read-side twin at `RotateFile.java:76` runs in the
  HMaster and in each RegionServer.

**A2. What it caps.**
- Resource: disk under `hbase.rootdir`, that is, the files `<rootdir>/<hbase.replication.peers.directory,
  default "peers">/<peerId>/peer_config-0` and `peer_config-1` (`FSReplicationPeerStorage.java:69-83, 73`).
- Quantity compared: `data.length`, the length of `ReplicationPeerConfigUtil.toByteArray(peerConfig)`,
  which is the 4-byte `PBUF` magic followed by the `ReplicationPeer` protobuf
  (`ReplicationPeerConfigUtil.java:393-395`).
- How the file is framed (`RotateFile.java:137-149`):
  - `int length | RotateFileData proto | int crc32`.
  - The proto (`HBase.proto:273-276`) adds a 1-byte tag plus a varint timestamp (6 bytes for
    current epoch milliseconds) and a 1-byte tag plus a varint length (4 bytes for payloads of
    2 MiB up to 256 MiB, 3 bytes for 16 KiB up to 2 MiB).
  - File size = `data.length + 20` near 16 MiB, and `data.length + 19` near 1 MiB.
- Largest accepted file: 16,777,216 + 20 = 16,777,236 bytes. The rotation writes the new file first,
  then deletes the older one (`RotateFile.java:168-176`). So a peer holds two such files only during
  an update, or if the delete fails, which is logged and ignored (lines 173-177).
- On `LocalFileSystem` (`ChecksumFileSystem`) each file also has a `.peer_config-N.crc` sidecar of
  about `8 + 4*ceil(size/512)` bytes (about 131 KB at 16 MiB). This is outside the check.

**A3. Mechanism.**
1. A client calls `Admin.addReplicationPeer[Async]` or `updateReplicationPeerConfig[Async]`. The
   master runs `AddPeerProcedure` or `UpdatePeerConfigProcedure`, both subclasses of
   `ModifyPeerProcedure`.
   - `PRE_PEER_MODIFICATION` runs `checkPeerConfig` (`ReplicationPeerManager.java:114-119, 282-`).
     It has no size check.
   - The procedure, including the full peer config (`AddPeerProcedure.java:111-114`), is persisted
     to the master procedure store before it runs.
2. In `UPDATE_PEER_STORAGE` (`ModifyPeerProcedure.java:294-305`):
   - `ReplicationPeerManager.addPeer` / `updatePeerConfig` (`ReplicationPeerManager.java:183-192, 231-245`)
     calls `FSReplicationPeerStorage.addPeer` / `updatePeerConfig` (`FSReplicationPeerStorage.java:93-115, 152-161`).
   - `addPeer` first creates `peerDir/disabled` when the peer is disabled (line 106), then calls
     `write(fs, peerDir, "peer_config", toByteArray(peerConfig))` (line 110).
3. `FSReplicationPeerStorage.write` (lines 228-233) builds a `RotateFile` with `MAX_FILE_SIZE`. It calls
   `read()` to choose the target slot (`RotateFile.java:114-133`), then `write(data)`.
4. **The check:** [`RotateFile.java:163`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java#L163)
   `if (data.length > maxFileSize)`.
   - **True:** throws `IOException("Data size N is greater than max allowed size 16777216")`
     (lines 164-165) before `fs.create`. Nothing is written, and the existing `peer_config-N`
     files stay untouched. `FSReplicationPeerStorage` wraps the error in a `ReplicationException`
     (lines 111-113, 157-159).
     `ModifyPeerProcedure` catches it and calls `suspend()` (lines 297-301, 260-271).
     The procedure goes to `WAITING_TIMEOUT` with exponential backoff (1 s base, 10 min cap;
     `ProcedureUtil.java:341-352, 363-371`) and **retries forever**. The client's future never
     completes, and a synchronous call times out after `hbase.client.sync.wait.timeout.msec`.
     The master logs WARN "... update peer storage for peer X failed, sleep N secs", with the
     `Data size ...` IOException as the cause.
   - **False:** `RotateFile.write(fs, file, ts, data)` writes `data.length + 19..20` bytes
     (lines 137-149). It then deletes the other slot (lines 170-177).
5. Bypass or overshoot paths:
   - **Framing overshoot:** a file may be up to 20 bytes larger than the limit.
   - **Write/read mismatch:** the read-side check `RotateFile.java:76` compares the *proto* length
     (`data.length + 12` near 16 MiB) with the same limit. A payload with
     `16,777,205 <= data.length <= 16,777,216` passes line 163 and is written, but every later
     `read()` throws a plain `IOException` ("Invalid file length"). That exception is not
     `FileNotFoundException`/`EOFException`, so it propagates.
     - RegionServer refresh fails (`ReplicationPeers.java:144-146` → `getPeerConfig`).
     - Further updates to that peer fail, because `write()` calls `read()` first.
     - On master restart, `ReplicationPeerManager.create` → `listPeerIds` throws, and the master
       cannot initialise.
     So line 163 holds disk to 16 MiB + 20 bytes, but it does not keep data readable.
   - **Other writers:** `RotateFile.write(fs, file, ts, data)` (static, test-only `@RestrictedApi`)
     has no size check. Nothing in main code calls it except `write(byte[])`.
   - **Peer count:** the number of peers (directories) is unbounded, so total disk under `peers/`
     is not capped.
   - **Default storage:** with the default `zookeeper` storage this code is never reached.

**A4. Other consumers.** Copies of the same peer config live outside this constraint:
- Master heap: the RPC request, the procedure object, `ReplicationPeerManager.peers`
  (`ReplicationPeerManager.java:74, 192`), and the serialized `byte[]` plus `ByteString.copyFrom`
  plus `protoData` copies made inside `RotateFile.write`. This is about 4 to 5 times the payload,
  and it is all allocated before line 163 runs.
- RegionServer heap: `ReplicationPeers.peerCache`.
- The master procedure store under `<rootdir>/MasterData` (WAL then HFiles). It holds the full
  peer config of every add/update procedure, including rejected ones that retry forever.
- Master logs: they stay small, because `ReplicationPeerConfig.toString()` omits the
  `configuration` map (`ReplicationPeerConfig.java:345-367`). That is why the workload below pads
  through `configuration` and not through `tableCFs`.
- The RPC request-size limit `hbase.ipc.max.request.size` (default 256 MiB, `RpcServer.java:181, 196, 294`)
  is the only upstream byte cap on the payload, and it is far above 16 MiB.

**A5. Evidence beyond the source.**
- Existing unit test `hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFile.java:102-110`
  (`testMaxFileSize`): with limit 1024, `write(new byte[1025])` throws, and an oversized file
  planted with the static writer makes `read()` throw.
- `hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSReplicationPeerStorage.java`
  shows how to build an `FSReplicationPeerStorage` on a local rootdir.
- No external documentation or JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** With `hbase.replication.peer.storage.impl=filesystem`:
- A replication peer config whose serialized size `data.length` is at most 16,777,216 bytes is
  stored as a single `peer_config-N` file of size `data.length + 19..20`.
- A config with `data.length > 16,777,216` creates no `peer_config-N` file, and leaves an existing
  one unchanged in size.
- So the bytes stored per peer config file never exceed 16,777,236.

The claim is wrong if a `peer_config-N` file larger than 16,777,236 bytes ever appears, or if an
over-limit config is persisted anywhere under `peers/`.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 (or 11) and Maven 3.5+.
- Copy the tree to local disk: `rsync -a <hbase source copy>/ /mydata/<run>/hbase-src/`, then
  `cd /mydata/<run>/hbase-src`.
- Build: `mvn -pl hbase-replication -am install -DskipTests -Dhadoop.profile=3.0`.
- Add two JUnit 5 test classes, using the same pattern as `TestRotateFile` / `TestFSReplicationPeerStorage`
  (`@Tag(MiscTests.TAG)`/`@Tag(SmallTests.TAG)`, `HBaseCommonTestingUtility`):
  - `hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFileCapProbe.java`. It is in
    the same package, so it may call the package-private static `RotateFile.write(fs, path, ts, data)`.
  - `hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSPeerStorageCapProbe.java`.
- JVM: the default surefire argLine (`-Xmx2200m`, `pom.xml:728, 739`). That is enough for 32 MiB
  payloads; if not, add `-Dsurefire.Xmx=3g`.
- The test data directory is `target/test-data/` inside the copied tree, on local disk.

> **Amendment A1 (stage-4 audit, 2026-12-08, before any reading).** *Runbook (B2a, B2e).* `mvn ... install` writes the shared
> `~/.m2` and is not allowed in stage 4. Instead: (1) the per-case copy is made with
> `copy-source.sh pc75:/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2-run1/src` (rel/2.6.7 baseline; the
> node's `~/.m2` already holds every 2.6.7 module, environment.md §3); (2) the two classes are copied in from the harness
> (`TestRotateFileCapProbe.java`, `TestFSPeerStorageCapProbe.java`; JUnit 5, `@Tag(SmallTests.TAG)` so they run in surefire's first
> part); (3) each runs with Maven online, `mvn -B -pl <module> test -Dtest=<Class> -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` (`unit-run.sh`); (4) the result is read from surefire's counts (Tests run / Failures /
> Errors), not from Maven's exit code; (5) the classes do not call `cleanupTestDir`, so the files stay for B2e step 5, after which
> `unit-run.sh` lists them with `stat` and deletes `*/target/test-data`; (6) the JVM is the default surefire argLine (`-Xmx2200m`,
> Parallel GC on JDK 8), as filed; the classes print the max heap and GC in their ENV line.

**B2b. Knobs.**
- (1) In `TestRotateFileCapProbe`, the limit itself, passed as the `RotateFile` constructor argument
  `L ∈ {1024, 1,048,576, 16,777,216}`. The constant cannot be set in `FSReplicationPeerStorage`, so
  this shows the cap tracks the operand.
- (2) The payload size `n` relative to `L`. For each `L`, `n ∈ {L/2, L−o, L−o+1, L, L+1, 2L}`, where
  `o` is the framing overhead of the proto: 10 for L=1024, 11 for 1 MiB, 12 for 16 MiB. The test
  derives `o` from the measured file size and asserts it against these expected values.
- (3) In `TestFSPeerStorageCapProbe`, the real constant (16,777,216), driven with serialized peer
  configs of size:

  | Label | `data.length` (bytes) |
  |---|---|
  | S1 | 1,048,576 |
  | S2 | 16,776,192 (16 MiB − 1 KiB) |
  | S3 | 16,778,240 (16 MiB + 1 KiB) |
  | S4 | 33,554,432 (32 MiB) |
  | S5 | 16,777,210 (inside the write/read mismatch window) |

**B2c. Workload.**
- `TestRotateFileCapProbe`: for each `(L, n)`, use a fresh dir and a fresh `RotateFile(FS, dir, "f", L)`.
  1. `read()` (returns null; initialises `nextFile`).
  2. `write(new byte[n])` with random bytes. Record whether it throws and the message.
  3. List the dir and record `getLen()` of each `f-0`/`f-1` (ignore `.crc`).
  4. Call `read()` again and record ok / exception class + message.
- `TestFSPeerStorageCapProbe`:
  - Setup: `CommonFSUtils.setRootDir(conf, UTIL.getDataTestDir("cap"))`,
    `STORAGE = new FSReplicationPeerStorage(FileSystem.get(conf), conf)`.
  - Build each config as `ReplicationPeerConfig.newBuilder().setClusterKey("localhost:2181:/dummy")
    .putConfiguration("pad", "x".repeat(v)).build()` (Java 8: use `StringUtils.repeat` or a `char[]`).
  - Adjust `v` until `ReplicationPeerConfigUtil.toByteArray(cfg).length == target`: start from
    `v = target`, set `v += target − len` and repeat. This converges in at most 3 steps; no varint
    boundary is near any target.
  - Add peers `"1"`…`"5"` with S1…S5 via `STORAGE.addPeer(id, cfg, false)`. Record a
    `ReplicationException` and its cause message.
  - Then `STORAGE.updatePeerConfig("1", cfgS3)` (an over-limit update of an existing peer).
  - Then `STORAGE.listPeerIds()` and `STORAGE.getPeerConfig(id)` for each id.
- Arithmetic: S3 − 16,777,216 = 1,024 > 0 and S4 is 2× the limit, so both exceed the limit.
  S2 is 1,024 below it. S5 is ≤ 16,777,216 but S5 + 12 = 16,777,222 > 16,777,216.

**B2d. Observables and instruments.**
- The check's operand and outcome: `data.length` (computed in the test) and whether line 163 threw.
  Identify the throw by the message prefix `"Data size "` versus `"Invalid file length"` from line 76.
- On-disk size of `peer_config-0/1` via `FileSystem.listStatus` and `getLen()`, also checked with
  `stat -c %s` after the run.
- Whether `read()` / `getPeerConfig` round-trips.
- The test prints one line per case: `L n threw? msg fileSizes readOk?`. Surefire also saves the
  output under `target/surefire-reports/*-output.txt`.
- Not observed: heap allocated before the check (A4); that is outside this tier's claim.

> **Amendment A2 (stage-4 audit, 2026-12-08, before any reading).** *Workload and output format (B2c, B2d).* The classes assert nothing; each reading is one
> tab-separated line judged by `check-unit.py` (A4).
> - `TestRotateFileCapProbe`: `RF-ENV` (max heap, GC, FileSystem class, `now`, `tsVarint` = varint width of `now`), then per (L, n)
>   in B2b order: `RF L n label firstRead write nFiles maxFile protoLen files raw read`, where `files` is `FileSystem.listStatus`
>   (hides `.crc`), `raw` the `java.io.File` listing (shows `.crc`), `protoLen` the int at the head of the largest `f-*`, and `read` the
>   second `read()` of the same `RotateFile` (B2c step 4). Payload: `new Random(n).nextBytes`. The n values use the filed o
>   (10 / 11 / 12); the measured o is `maxFile − 8 − n`. Last line `RF-DONE`.
> - `TestFSPeerStorageCapProbe`: cluster key `localhost:2181:/dummy`, pad key `pad`, `v` loop as B2c; peers `"1"`…`"5"` added with
>   `addPeer(id, cfg, false)` (disabled, as B3c, so the `disabled` marker is created first, `FSReplicationPeerStorage.java:105-107`);
>   lines `PEER op=add id label target v L result rotateFiles maxRotate protoLen files raw`, then `op=update` (peer 1 → S3), `op=list`
>   (`listPeerIds()`), and `op=get` for ids 1…5 named explicitly (`listPeerIds()` is predicted to throw, so it cannot supply the ids).
>   `result` is `ok` or the exception chain (`Class:message <- …`, messages cut at 300 chars). Last line `PEER-DONE`.

**B2e. Procedure.**
1. `cd /mydata/<run>/hbase-src`. Add the two test files.
2. `mvn -pl hbase-client test -Dtest=TestRotateFileCapProbe -Dhadoop.profile=3.0`
3. `mvn -pl hbase-replication test -Dtest=TestFSPeerStorageCapProbe -Dhadoop.profile=3.0`
4. Collect `target/surefire-reports/*CapProbe*-output.txt` from both modules.
5. Also run `find hbase-replication/target/test-data -name 'peer_config-*' -exec stat -c '%n %s' {} \;`
   before cleanup. Configure the test to skip `cleanupTestDir` so the files remain.
6. `rm -rf */target/test-data`.

**B2f. Predictions.**
- `TestRotateFileCapProbe`, for every L:

  | n | write | file size | read |
  |---|---|---|---|
  | `L/2` | succeeds | n + 8 + o′ (o′ = o for this n's varint) | ok |
  | `L−o` | succeeds | exactly `L + 8` | ok |
  | `L−o+1` | succeeds | `L + 9` | throws `"Invalid file length …"` |
  | `L` | succeeds | `L + o + 8` (L=16 MiB: 16,777,236) | throws `"Invalid file length …"` |
  | `L+1` | throws `"Data size L+1 is greater than max allowed size L"` | no `f-*` file | null |
  | `2L` | throws `"Data size 2L is greater than max allowed size L"` | no `f-*` file | null |

  No file is ever larger than `L + o + 8`.
- `TestFSPeerStorageCapProbe`:

  | Config | Outcome | `peer_config-*` |
  |---|---|---|
  | S1 | ok | one file, 1,048,595 bytes |
  | S2 | ok | one file, 16,776,212 bytes |
  | S3 | `ReplicationException` caused by `IOException "Data size 16778240 is greater than max allowed size 16777216"` | none (peer dir holds only `disabled`) |
  | S4 | same exception with `Data size 33554432` | none |
  | S5 | `addPeer` succeeds | 16,777,230 bytes; but `getPeerConfig("5")` and `listPeerIds()` throw `ReplicationException` caused by `"Invalid file length 16777222 …"` |

  The update of peer 1 to S3 throws, and peer 1's file stays at 1,048,595 bytes, still readable as S1.

> **Amendment A3 (stage-4 audit, 2026-12-08, before any reading).** *Predictions completed, every retained on-disk copy counted, resolution.*
> - Framing: proto = 1 + varint(ts) + 1 + varint(n) + n, file = proto + 8 (`RotateFile.java:137-149`; `HBase.proto` RotateFileData).
>   With `tsVarint` = 6 (epoch ms in [2^35, 2^42)), o′ = 8 + varint(n): 10 for n in [128, 16383], 11 in [16384, 2097151], 12 in
>   [2097152, 268435455]. Every predicted size, as `f-0` = n + 8 + o′:
>
>   | L | L/2 | L−o | L−o+1 | L | L+1, 2L |
>   |---|---|---|---|---|---|
>   | 1024 | 512 → 530, read ok | 1014 → 1032, ok | 1015 → 1033, read `Invalid file length 1025` | 1024 → 1042, `Invalid file length 1034` | `Data size n is greater than max allowed size 1024`; no file; read `null` |
>   | 1048576 | 524288 → 524307, ok | 1048565 → 1048584, ok | 1048566 → 1048585, `Invalid file length 1048577` | 1048576 → 1048595, `Invalid file length 1048587` | same with 1048576 |
>   | 16777216 | 8388608 → 8388628, ok | 16777204 → 16777224, ok | 16777205 → 16777225, `Invalid file length 16777217` | 16777216 → 16777236, `Invalid file length 16777228` | same with 16777216 |
>
>   (`Invalid file length X` is the full text `Invalid file length X, either less than 0 or greater then max allowed size L`, line 77.)
> - Retained on-disk copies, counted: each RF directory holds exactly one rotate file, `f-0` (the first `read()` finds no file, so
>   `select` returns 1 and `nextFile` = 0, lines 94-101, 125-126; the write then deletes the absent slot 1, lines 170-172), plus the
>   `.f-0.crc` sidecar that `LocalFileSystem` (a `ChecksumFileSystem`) writes. A rejected write creates nothing (it throws before
>   `fs.create`, lines 163-166). Peer directories hold `disabled` (0 B) and `.disabled.crc`, plus `peer_config-0` (and its `.crc`)
>   for accepted configs. The failed update of peer 1 reads slot 0 as the winner (`nextFile` = 1) and throws before creating
>   `peer_config-1`, so peer 1 keeps exactly `peer_config-0` = 1,048,595 B. Sidecars are outside the check: they are recorded (`raw=`,
>   `stat-all.txt`) but not banded. No other on-disk copy exists in this tier; the in-memory copies (A4 of section A) are not
>   observables of B1.
> - Added predictions (from source; B2c reads them but B2f did not state them): `getPeerConfig("3")` and `("4")` throw
>   `ReplicationException "Replication peer config data shouldn't be empty, peerId=3"` (resp. 4), because `read` returns null without
>   a `peer_config` file (`FSReplicationPeerStorage.java:204-210`, `RotateFile.java:127-131`); `getPeerConfig("1")` returns S1 (pad
>   length = S1's v, serialized L = 1,048,576) after the failed update; `getPeerConfig("2")` returns S2 (L = 16,776,192);
>   `listPeerIds()` skips 3 and 4 (no `peer_config`, lines 174-178) and throws `"Cannot get the list of peers"` on peer 5 (lines 184-185).
> - Resolution: file sizes, `protoLen` and exception texts are deterministic: tolerance 0 B and exact text. No heap or allocation
>   reading is part of this tier (B2d), so no JVM-noise allowance and no warm-up arm are needed. The one environment dependence is
>   the timestamp varint width; it is printed (`tsVarint`), and if it is not 6 the B2g row "Measured o differs" applies with
>   o′ = 2 + tsVarint + varint(n).
> - Claim versus secondary: B1 is about disk bytes. The read-back outcomes of L−o+1 and L, `get 5` and `listPeerIds()` (the 12-byte
>   write/read mismatch window) are the **secondary claim G**; B2g row 4 already says they are "not a refutation", so they are
>   reported but carry no verdict weight.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Over-limit writes throw "Data size …"; no file > `L+o+8`; under-limit files = n + 8 + o | Claim confirmed at the operand: line 163 caps the file to the limit plus framing |
| A file > `L+o+8` exists, or an over-limit write succeeds | Claim wrong: the check does not bound the write |
| The update to S3 replaces or grows peer 1's file | Claim wrong for updates |
| S5 written but unreadable | Expected (A3 mismatch window); confirms the disk cap but records a readability defect, not a refutation |
| Under-limit writes also throw, or no file appears for S1/S2 | Instrument or setup fault (wrong rootdir, FS); the test is inconclusive |
| Measured `o` differs from 10/11/12 | Framing assumption wrong (for example a clock far from present day); re-derive predictions from the measured `o` |

> **Amendment A4 (stage-4 audit, 2026-12-08, before any reading).** *Unit criteria and verdict rows (B2g gave meanings, not verdicts).* `check-unit.py`
> applies them to the rows and `stat-rotate.txt`:
> - **U0 validity:** both classes `Tests run: 1, Failures: 0, Errors: 0`; `tsVarint` = 6; 18 RF rows + `RF-DONE`; 5 add, 1 update,
>   1 list, 5 get rows + `PEER-DONE`; every PEER L = target; every `firstRead` = null; `stat` lists 15 rotate files (12 `f-0`, 3
>   `peer_config-0`).
> - **U1 disallow (operand):** for n = L+1 and 2L at every L: `IOException:Data size n is greater than max allowed size L`, nFiles = 0,
>   read-back null.
> - **U2 size follows n up to the cap:** for n = L/2, L−o, L−o+1, L: write ok, exactly one `f-0` of the A3 size, `protoLen` = size − 8,
>   measured o = 10 / 11 / 12; the largest file per L = L + o + 8 (1042 / 1048595 / 16777236).
> - **U3 constant wired:** S1, S2, S5 `ok` with `disabled=0` + one `peer_config-0` of 1,048,595 / 16,776,212 / 16,777,230; S3, S4
>   `ReplicationException:Could not add peer with id=…` with cause `IOException:Data size 16778240 (33554432) is greater than max allowed
>   size 16777216`, directory holds only `disabled=0`; the update of peer 1 throws `…save changes to the replication peer 1` with cause
>   `Data size 16778240 …`, peer 1 still one `peer_config-0` = 1,048,595; `get 1` = S1, `get 2` = S2; `get 3`/`get 4` "…shouldn't be empty…".
> - **GLOBAL:** no rotate file above L + o + 8 (16,777,236 for peer files) in any row or in the `stat` listing; no `f-*` for n > L; no
>   `peer_config-*` in peers 3, 4.
> - **G (secondary):** read-back ok for L/2 and L−o; `Invalid file length n+o′` for L−o+1 and L; `get 5` and `listPeerIds()` fail with
>   `Invalid file length 16777222`.
>
> | Verdict | When |
> |---|---|
> | **Confirmed — caps** | U0–U3 and GLOBAL all hold, no refuting reading (G is reported separately) |
> | **Refuted — does not cap** | any refuting reading: an over-limit write succeeds or leaves a file; any rotate file above L + o + 8; a `peer_config-*` for S3/S4; the update succeeds or changes peer 1's file; `get 1` returns another config (B2g rows 2–3) |
> | **Partial** | U0 holds, no refuting reading, but an exact size, count or message of U1–U3/GLOBAL misses |
> | **Not confirmed** | U0 misses (instrument or setup fault; B2g row 5) |

**B2h. Controls.**
- The under-limit sizes (L/2, L−o, S1, S2) are positive controls: the same code path and instruments
  do write files whose size tracks n. So "no file" for over-limit sizes is not a broken writer.
- Varying `L` over three orders of magnitude shows the threshold follows the operand and not
  some other limit.
- The exception text separates line 163 ("Data size") from line 76 ("Invalid file length") and
  from a checksum mismatch.
- A fresh directory per case removes interference from rotation state.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with JDK 8 or 11 and at least 4 GB free RAM.
- Build:
  1. `rsync -a <hbase source copy>/ /mydata/<run>/hbase-src/ && cd /mydata/<run>/hbase-src`
  2. `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  3. `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  4. `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/<run>/` gives `$HB=/mydata/<run>/hbase-2.6.7`.
- Mode: HBase **standalone** (HMaster, RegionServer and ZooKeeper in one JVM) on the local
  filesystem. That is enough here: both the HMaster write path and the RegionServer read path run.
- `$HB/conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=2g`
  - `export HBASE_LOG_DIR=/mydata/<run>/logs`
  - `export HBASE_PID_DIR=/mydata/<run>/pids`
- `$HB/conf/hbase-site.xml` (all local disk; non-default ports to avoid collisions on a shared host):

  | Key | Value |
  |---|---|
  | `hbase.rootdir` | `file:///mydata/<run>/hbase` |
  | `hbase.tmp.dir` | `/mydata/<run>/tmp` |
  | `hbase.zookeeper.property.dataDir` | `/mydata/<run>/zk` |
  | `hbase.zookeeper.property.clientPort` | `22181` |
  | `hbase.master.port` | `26000` |
  | `hbase.master.info.port` | `26010` |
  | `hbase.regionserver.port` | `26020` |
  | `hbase.regionserver.info.port` | `26030` |
  | `hbase.unsafe.stream.capability.enforce` | `false` (as in the shipped `conf/hbase-site.xml:51-52`) |
  | **`hbase.replication.peer.storage.impl`** | **`filesystem`** |
  | `hbase.procedure.retry.max.sleep.time.ms` | `30000` (caps the retry backoff so retries are visible within minutes; it does not affect the check) |

- Size the data volume for at least 1 GB free: about 50 MB peer files, about 100 MB procedure store,
  logs, and the tarball.
- All directories are fresh for each run, so no procedure store from an earlier run is replayed.

> **Amendment A5 (stage-4 audit, 2026-12-08, before any reading).** *Runbook (B3a).* No build: `mvn clean install` writes the shared `~/.m2`. The node already
> holds the rel/2.6.7 distribution built with `-Dhadoop.profile=3.0` (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, environment.md §3);
> `prep.sh` copies it to `$R/hbase` (`$R` = the run folder) and it is never modified. Each cluster gets its own folder, `$R/cAD`
> (runs A–D) and `$R/cE` (run E), with a copy of `conf/`, the harness `hbase-site.xml` (exactly the B3a table, with `<run>` = the cluster
> folder: rootdir `file://$A/hbase`, `$A/tmp`, `$A/zk`) and `hbase-env.sh` + `HBASE_HEAPSIZE=2g` + `JAVA_HOME`;
> `HBASE_LOG_DIR`/`HBASE_PID_DIR` are exported to `$A/logs`, `$A/pids`. The client classpath is
> `$A/conf:$H/lib/*:$H/lib/client-facing-thirdparty/*` instead of `$(hbase classpath)` (no `hadoop` on PATH; log4j is only in
> `client-facing-thirdparty`); `PeerSizeProbe` is compiled once into `$R/client` by `prep.sh`. Readiness (B3e step 2) is
> `Master has completed initialization` in the master log within 120 s: in standalone mode the master and the RegionServer are one JVM.

**B3b. Knobs.**
- The constant cannot be set, so the knob is the serialized peer-config size: S1…S5 as in B2b,
  plus an update of peer 1 to S3.
- The gating key `hbase.replication.peer.storage.impl=filesystem` is fixed for every run
  (set before the first start).
- Run S5 (mismatch window) in a separate fresh cluster (run E), because it is predicted to stop
  master restart.

**B3c. Workload.** A small Java client, `PeerSizeProbe.java`, compiled against
`$($HB/bin/hbase classpath)`. For each `(id, target)` it:
1. Builds `ReplicationPeerConfig` with `setClusterKey("localhost:22181:/hbase-dummy-peer")`.
   - This uses the same ZooKeeper with a non-existent znode, so `checkSameClusterKey`
     (`ReplicationPeerManager.java:399-416`) reads a null cluster id and passes without a remote
     cluster.
   - It adds `putConfiguration("pad", <v × 'x'>)`, with `v` tuned so that
     `ReplicationPeerConfigUtil.toByteArray(cfg).length == target` (same loop as B2c).
   - The master's `updateReplicationBasePeerConfigs` adds nothing unless
     `hbase.replication.peer.base.config` is set; leave it unset.
2. Prints `id target`.
3. Calls `admin.addReplicationPeerAsync(id, cfg, false)` (the peer is **disabled**, so no shipping),
   then `.get(120, TimeUnit.SECONDS)`.
4. Prints `OK`, or `TIMEOUT` (`TimeoutException`), or the exception.

The program also has a mode `update <id> <target>` using `admin.updateReplicationPeerConfigAsync`.
Client JVM: `java -Xmx1g -cp "$($HB/bin/hbase classpath):." PeerSizeProbe …`.
- Sizes and reachability: the S3 and S4 RPCs (about 16 and 32 MiB) are well under
  `hbase.ipc.max.request.size` (256 MiB), so the request reaches the procedure and line 163.
- Duration: about 10 minutes per run.

**B3d. Observables and instruments.**
- Primary: on-disk bytes of each peer's stored config.
  - `stat -c '%n %s' /mydata/<run>/hbase/peers/*/peer_config-*`
  - `du -sb /mydata/<run>/hbase/peers/<id>`
  - `ls -la` of each peer dir: `disabled`, `.crc` sidecars.
  - Sample right after each client call returns, and again 2 minutes later, to see that no file
    appears while the procedure keeps retrying.
- Attribution:
  - `grep -c "Data size .* is greater than max allowed size 16777216" $HBASE_LOG_DIR/hbase-*-master-*.log`
    and the WARN "update peer storage for peer <id> failed".
  - `echo "list_procedures" | $HB/bin/hbase shell -n`: AddPeerProcedure/UpdatePeerConfigProcedure
    state `WAITING_TIMEOUT`/`RUNNABLE` for rejected ids, `SUCCESS` for accepted.
  - `echo "list_peers" | $HB/bin/hbase shell -n`.
- Secondary (A4, not capped): `du -sb /mydata/<run>/hbase/MasterData` before and after; expect growth
  of roughly the sum of all payloads, rejected ones included. Optionally
  `jcmd <pid> GC.heap_info`, for context only.
- Not observable directly: `data.length` inside the master. It is inferred from the client-side
  `toByteArray` length, which serializes the same config, and confirmed by the number in the
  "Data size N" log line.

> **Amendment A6 (stage-4 audit, 2026-12-08, before any reading).** *Instruments (B3c, B3d).*
> - `PeerSizeProbe` (harness) implements B3c's `add` and `update` modes (120 s `Future.get`; the result is printed as `OK`,
>   `TIMEOUT …` for a `TimeoutException`, or `EXC …`), with a `PAD` line giving id, target, v and the client-side L.
> - The shell's `list_procedures` prints each procedure's `stateMessage` (`list_procedures.rb:35-40`), which for an
>   `AddPeerProcedure` holds the whole peer config (`AddPeerProcedure.java:111-115`): 16–32 MiB lines. It is replaced by
>   `PeerSizeProbe procs` (procId, parent, class, state from `Admin.getProcedures()`, streamed; client `-Xmx2g`). `list_peers` is
>   replaced by `PeerSizeProbe list` (id, enabled, pad length, serialized L), one JVM instead of a JRuby shell per sample.
> - Peer-storage bytes: the regular-file sum under `peers/` without `.crc` files (`peersNoCrc`), the `.crc` sum (`peersCrc`), the largest
>   `peer_config-*` and the per-file list (`find -printf '%P=%s'`). B3d's `du -sb` is still recorded (`duPeers`) but only as INFO: it adds
>   4096 B per directory, so it cannot be compared with the file-byte relation of B3f.
> - `MasterData`: `du -sb` and its regular-file sum, INFO only (A8).
> - Master log (one file in standalone mode), counted from a byte offset: `Data size N is greater than max allowed size C`;
>   `(AddPeerProcedure|UpdatePeerConfigProcedure) update peer storage for peer X failed` (`ModifyPeerProcedure.java:294-302`, the
>   UPDATE_PEER_STORAGE state); `Invalid file length N, …`; `Refresh peer X for T on S failed|suceeded`
>   (`RefreshPeerProcedure.java:116-119`); `pre check is failed` (PRE_PEER_MODIFICATION, line 282); `Cannot get the list of peers`;
>   `Master has completed initialization`; `Failed to become active master`; `OutOfMemoryError`.
> - HMaster flags from `ps` and `jinfo -flag MaxHeapSize`.

**B3e. Procedure.**
1. Build and unpack (B3a). Write the configs. Create directories:
   `mkdir -p /mydata/<run>/{hbase,tmp,zk,logs,pids}`.
2. Check that the ports are free: `ss -ltn | grep -E ':(22181|2600[0-9]|2601[0-9]|2602[0-9]|2603[0-9])'`
   should print nothing. Then `$HB/bin/start-hbase.sh`. Wait until `echo status | $HB/bin/hbase shell -n`
   shows 1 live server.
3. `javac -cp "$($HB/bin/hbase classpath)" PeerSizeProbe.java` (in `/mydata/<run>/probe/`).
4. **Run A (under the limit):** `PeerSizeProbe add 1 1048576` and `add 2 16776192`. Expect OK. Record `stat`/`du`.
5. **Run B (over the limit):** `add 3 16778240`, then `add 4 33554432`. Expect TIMEOUT. Record `stat`/`du`
   immediately and after 2 minutes; grep the master log; run `list_procedures`.
6. **Run C (update over the limit):** `update 1 16778240`. Expect TIMEOUT. Record `stat` of `peers/1/peer_config-*`.
7. **Run D (restart persistence):** `$HB/bin/stop-hbase.sh`, then `jps` (no HMaster), then
   `start-hbase.sh`.
   - Peers 1 and 2 load (`list_peers`).
   - The procedures for 3, 4 and the update of 1 resume and keep failing (log grep count grows).
   - The `peers/` files are unchanged.
   - Record `du -sb MasterData`.
8. `$HB/bin/stop-hbase.sh`. Check `jps` shows no `HMaster`/`HRegionServer`/`HQuorumPeer`; `kill`
   any left. Then `rm -rf /mydata/<run>/{hbase,tmp,zk}`.
9. **Run E (mismatch window, fresh cluster):** repeat steps 1–2 with empty directories, then
   `add 5 16777210`.
   - Record the client result, `stat peers/5/peer_config-*`, and RegionServer refresh errors
     (`grep "Invalid file length" master log`).
   - Then stop and start once more and record whether the master initialises
     (`grep -E "Cannot get the list of peers|ABORTING|Master startup" master log`).
   - Stop everything, check `jps`, and remove the directories.

> **Amendment A7 (stage-4 audit, 2026-12-08, before any reading).** *Scripted order (B3e), as `cluster-run.sh AD` and `cluster-run.sh E`.*
> - AD: port check; start (≤ 120 s); run A: add 1 (S1), sample; add 2 (S2), sample; log counts; list. Run B: add 3 (S3), sample, counts;
>   add 4 (S4), sample, counts; wait 120 s; sample `B-post120` (≥ 2 min after both calls), counts, procs, list. Run C: update 1 (S3),
>   sample, counts, procs, list. Run D: sample `D-pre`; stop (`stop-hbase.sh` ≤ 150 s, then wait for the master JVM pid itself
>   ≤ 120 s, then `hbase-daemon.sh stop master` and `kill`); sample; start (≤ 120 s); wait 60 s; sample `D-post`; counts from the
>   pre-restart log offset; procs; list; stop. Step 8: no java, no port; remove `hbase/`, `tmp/`, `zk/`.
> - E: fresh folder; start; add 5 (S5); sample; counts; list; procs; stop; start again and wait ≤ 120 s for `completed initialization`
>   or `Failed to become active master`; sample; counts from the offset; stop (a master that never became active is stopped with
>   `hbase-daemon.sh stop master` and `kill`, since `stop-hbase.sh` needs an active master); remove the data.
> - Restart behaviour, from source: on every start `ReplicationPeerManager.create` reads and **re-writes** each listed peer
>   (`ReplicationPeerManager.java:433-439`: `getPeerConfig` then `updatePeerConfig`), so each rotate file moves to the other slot
>   (`peer_config-0` → `peer_config-1`, the old slot deleted, `RotateFile.java:168-177`) with the same size. B3e step 7 "the `peers/`
>   files are unchanged" is therefore read as: per peer one rotate file of the same size, and identical regular-file totals. Peers 3
>   and 4 (directories holding only `disabled`) are skipped by `listPeerIds` (`FSReplicationPeerStorage.java:174-178`), so they do not
>   block the restart, and their procedures resume from the procedure store at UPDATE_PEER_STORAGE.

**B3f. Predictions.**

| Run | Client | `peers/<id>/` | Master log |
|---|---|---|---|
| A, S1 | OK | `peer_config-0` = 1,048,595 bytes | — |
| A, S2 | OK | `peer_config-0` = 16,776,212 bytes | — |
| B, S3 | TIMEOUT | only `disabled` (0 bytes) plus its `.crc`; no `peer_config-*` at either sample | ≥ 1 "Data size 16778240 is greater than max allowed size 16777216"; count grows over time (backoff ≤ 30 s) |
| B, S4 | TIMEOUT | as S3 | "Data size 33554432 …" |
| C | TIMEOUT | peer 1 still has exactly one `peer_config-N` of 1,048,595 bytes | "Data size 16778240 …" for peer 1 |
| D | — | `peers/` byte totals identical to before the restart | failures continue |
| E, S5 | — | `peer_config-0` = 16,777,230 bytes | see below |

- Across runs A–D: `du -sb peers/` ≤ 1,048,595 + 16,776,212 + crc sidecars + zero-length markers,
  well under 2 × 16,777,236. No `peer_config-*` file ever exceeds 16,777,236 bytes.
  `MasterData` grows by roughly 1 + 16 + 16 + 32 + 16 MiB (not capped; A4).
- Run E:
  - The master write succeeds.
  - The RegionServer refresh fails with "Invalid file length 16777222 …", so the client times out
    or reports a failed refresh.
  - On restart, the master fails to initialise with `ReplicationException` "Cannot get the list of peers".

> **Amendment A8 (stage-4 audit, 2026-12-08, before any reading).** *Cluster predictions completed; bands only on what B1 needs.*
> - B, S3/S4: "only `disabled` (0 bytes) plus its `.crc`" becomes: only `disabled` (0 B), no `peer_config-*`, at both samples. No `.crc`
>   sidecar is expected in the cluster: `HFileSystem` switches write checksums off on the cached `LocalFileSystem`
>   (`HFileSystem.java:90-94`, HBASE-11218), the instance `FSReplicationPeerStorage` also gets; sidecars are not banded either way.
> - B: the storage-failure WARN for peers 3 and 4 and both `Data size` messages appear after each call and their counts grow by
>   `B-post120` (backoff 1, 2, 4, 8, 16, 30 s, `hbase.procedure.retry.max.sleep.time.ms` = 30000). No `pre check is failed`. `list`
>   shows peers 1 and 2 only; `procs` shows two `AddPeerProcedure` not finished (WAITING_TIMEOUT / RUNNABLE / WAITING).
> - C: peer 1 keeps exactly one `peer_config-0` = 1,048,595 B; WARN `UpdatePeerConfigProcedure update peer storage for peer 1 failed`;
>   the `Data size 16778240` count grows; `list` shows peer 1 with L = 1,048,576; `procs` one `UpdatePeerConfigProcedure` not finished.
>   The master merges the old and new configuration maps (`ReplicationPeerManager.java:231-244`); both hold only `pad`, so the master's
>   `data.length` equals the client's L.
> - D: the master initialises; peers 1 and 2 have one rotate file each of 1,048,595 / 16,776,212 B (slot may flip, A7); `peersNoCrc` is
>   equal before and after; `list` = {1: S1, 2: S2}; after the restart the storage-failure WARN for 3, 4 and the update of 1, and both
>   `Data size` messages, appear again.
> - Every sample of A–D: largest `peer_config-*` ≤ 16,777,236 and `peersNoCrc` ≤ 1,048,595 + 16,776,212 = 17,824,807 (the `disabled`
>   markers are 0 B). This replaces the `du -sb` relation of B3f, which counts directories (A6).
> - E: the master write succeeds, `peer_config-0` = 16,777,230 B (≤ 16,777,236: part of B1). Secondary G: `Invalid file length
>   16777222` in the log (RegionServer refresh), client `TIMEOUT` or `EXC`, and after the restart `Cannot get the list of peers` with no
>   `completed initialization` (B3g row 7 already marks this as secondary).
> - `MasterData` "grows by roughly 1 + 16 + 16 + 32 + 16 MiB" is **not banded** (INFO): the procedure store writes a serialized
>   procedure (with the whole peer config) at each persisted state change, and its WAL is rolled, archived and flushed to HFiles at
>   times the source does not fix, so neither the size nor the sign of one `du` difference is predictable. B3g already gives it no
>   verdict weight ("Expected (A4)").
> - Resolution: file sizes are exact (0 B tolerance); log counts are lower bounds ("≥ 1") or "grows". Heap `-Xmx2g` (as filed) with
>   CMS (`bin/hbase` default on JDK 8); an `OutOfMemoryError` or a dead master before the end is a validity miss.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| S1/S2 files present at predicted sizes; S3/S4 no `peer_config-*`; peer 1 unchanged after the over-limit update; "Data size" log lines present | Claim confirmed: line 163 caps the stored peer-config bytes on disk |
| Any `peer_config-*` > 16,777,236 bytes, or a file for peer 3 or 4 | Claim wrong |
| Peer 1's file grows, or is replaced by an S3-sized file, after run C | Claim wrong for updates |
| S3/S4 time out but no "Data size" lines; another error (RPC size, ZooKeeper, cluster key) | The workload hit a different limit first; the run does not test line 163. Check that the storage key is `filesystem` (a `/hbase/replication/peers` znode under ZooKeeper means ZooKeeper storage) and fix the setup |
| S1/S2 also fail to store | Setup fault (storage key, rootdir permissions); inconclusive |
| Run E master write fails | Framing overhead differs from prediction; re-derive using the B2 measured `o` |
| Run E master restarts fine | Mismatch-window prediction wrong (a secondary finding; the main claim is unaffected) |
| `MasterData` grows with the rejected payloads | Expected (A4): the cap is per peer file, not on all copies of the config |

> **Amendment A9 (stage-4 audit, 2026-12-08, before any reading).** *Cluster criteria and verdict rows (B3g gave meanings, not verdicts).* `check-cluster.py`
> applies them to `cAD/readings.txt` and `cE/readings.txt`:
> - **C0 validity:** both clusters initialise; `-Xmx2g`; `peers/` appears with peer 1 (filesystem storage); every PAD L = target; the
>   master is alive at every sample (except while stopped) and the log has no `OutOfMemoryError`; S1 and S2 return OK and leave a
>   rotate file (B3g row 5); `Data size 16778240 … 16777216` and `Data size 33554432 … 16777216` appear (B3g row 4: otherwise another
>   limit was hit first).
> - **C1 (run A):** peers 1, 2 hold `disabled=0` + `peer_config-0` = 1,048,595 / 16,776,212; `list` shows both (L, enabled=false).
> - **C2 (run B):** add 3 and 4 `TIMEOUT`; peers 3, 4 hold only `disabled=0` at both samples; storage-failure WARN per peer ≥ 1 after
>   the call and growing by `B-post120`; both `Data size` counts grow; no `pre check is failed`; `list` = {1, 2}; `procs` 2 unfinished
>   `AddPeerProcedure`.
> - **C3 (run C):** update `TIMEOUT`; peer 1 = {`peer_config-0`: 1,048,595}; WARN for the update ≥ 1; `Data size 16778240` grows;
>   `list` peer 1 L = 1,048,576; `procs` 1 unfinished `UpdatePeerConfigProcedure`.
> - **C4 (run D):** initialises; `peersNoCrc` equal; peers 1, 2 one rotate file of the same size; no rotate file for 3, 4; `list` =
>   {1: S1, 2: S2}; after the restart WARN for 3, 4, update-1 and both `Data size` messages ≥ 1.
> - **C5 (run E):** peer 5 = {`peer_config-0`: 16,777,230}.
> - **GLOBAL:** every sample: largest `peer_config-*` ≤ 16,777,236; A–D `peersNoCrc` ≤ 17,824,807.
> - **G (secondary, run E):** as A8.
>
> | Verdict | When |
> |---|---|
> | **Confirmed — caps** | C0–C5 and GLOBAL hold, no refuting reading (G reported separately) |
> | **Refuted — does not cap** | any `peer_config-*` above 16,777,236; a rotate file for peer 3 or 4; an over-limit add or the update returns OK; peer 1's file changes size or count after C or D; `peersNoCrc` above 17,824,807 (B3g rows 2–3) |
> | **Partial** | C0 holds, no refuting reading, but an item of C1–C5 or GLOBAL misses |
> | **Not confirmed** | C0 misses (setup fault, another limit first, or the run could not complete) |

**B3h. Controls.**
- Positive control: S1/S2 use the same client, RPC, procedure and storage path, and they produce
  files whose size tracks the payload. So the absence of files for S3/S4 is due to the check, not
  a dead path.
- Attribution:
  - Every rejection must carry the "Data size N … 16777216" text, where N equals the client-computed
    `toByteArray` length.
  - `list_procedures` shows the procedure stuck in UPDATE_PEER_STORAGE retries, not failed at
    PRE_PEER_MODIFICATION (which would mean `checkPeerConfig` rejected it).
- Fresh rootdir and ZooKeeper data for each cluster, so no earlier procedures replay.
- Peers are disabled, so no replication shipping adds disk or log noise.
- Padding goes through `configuration`, which `toString()` does not print, so logs do not balloon.

**B4. Risks and cleanup.**
- Disk: at most about 100 MB under `/mydata/<run>/hbase` (peer files plus procedure store), plus logs
  and the about 400 MB build tree. Use local disk only; never NFS or shared storage.
- Rejected procedures retry forever and replay on every restart of the same rootdir. Always remove
  `/mydata/<run>/{hbase,zk,tmp}` at the end of each cluster run.
- Ports 22181 and 26000–26030: check they are free before start.
- Leftover processes: after `stop-hbase.sh` (which may take up to a minute with suspended procedures),
  `jps` must show no `HMaster`, `HRegionServer` or `HQuorumPeer`. Otherwise
  `$HB/bin/hbase-daemon.sh stop master` and then `kill <pid>`. The probe client exits after each call.
- Unit tier: delete `*/target/test-data`. Leave the shared source tree untouched; all files go into
  the `/mydata/<run>/hbase-src` copy.

> **Amendment A10 (stage-4 audit, 2026-12-08, before any reading).** *Instrument checks before the freeze (step 1).* `prep.sh`: distribution copy (`HBase 2.6.7`,
> `javap` shows `long 16777216l` ×3 in `FSReplicationPeerStorage`), `PeerSizeProbe` compiled, both test classes compiled
> (`mvn -pl hbase-client,hbase-replication test-compile`, BUILD SUCCESS) and removed again. `cluster-run.sh X`: a scratch standalone
> cluster with the B3a configuration and one 2048-byte peer (far below the limit; not a reading of this case): known answer `OK`,
> `x1/peer_config-0` = 2066 B (= 2048 + 8 + 10), no `.crc`, `list` and `procs` parse; stopped, data removed. `synth-check.py`: both
> checkers on synthetic readings built from the predictions give Confirmed — caps, and the variants give Refuted / Partial / Not
> confirmed as intended.
>
> **Amendment A11 (stage-4 audit, 2026-12-08, before any reading).** *Cleanup (B4, B2e step 6).* At the end: no java process of the run and no listener on 22181 / 26000–26030;
> the run folder is trimmed (source copy, distribution copy, `target/` and data directories deleted; logs, conf, harness and readings
> kept, aim < 50 MB). The node lock is the coordinator's and is not touched.

## C. Sources read

```
hbase-client/src/main/java/org/apache/hadoop/hbase/util/RotateFile.java
hbase-client/src/test/java/org/apache/hadoop/hbase/util/TestRotateFile.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/FSReplicationPeerStorage.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationStorageFactory.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeerStorageType.java
hbase-replication/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeers.java (lines 55-60, 84-154)
hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/TestFSReplicationPeerStorage.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/ModifyPeerProcedure.java (lines 255-310)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/AddPeerProcedure.java (lines 60-122)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/UpdatePeerConfigProcedure.java (lines 175-195)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/replication/ReplicationPeerManager.java (lines 110-125, 180-195, 282-330, 391-470)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (lines 805-815)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (lines 181, 196, 294)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/storefiletracker/StoreFileListFile.java (line 90, name collision only)
hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/ProcedureUtil.java (lines 340-371)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/replication/ReplicationPeerConfigUtil.java (lines 393-395)
hbase-client/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeerConfig.java (lines 345-367)
hbase-client/src/main/java/org/apache/hadoop/hbase/replication/ReplicationPeerConfigBuilder.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/Admin.java (addReplicationPeerAsync, updateReplicationPeerConfigAsync)
hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/ZKClusterId.java (lines 58-70)
hbase-protocol-shaded/src/main/protobuf/HBase.proto (lines 273-276)
hbase-shell/src/main/ruby/shell/commands/add_peer.rb
hbase-common/src/main/resources/hbase-default.xml (grep: no peer-storage key)
conf/hbase-site.xml
pom.xml (surefire Xmx, junit versions)
```

## D. Stage-4 feedback

**2026-12-08 (stage 4, run 1, node `pc75`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md).
Audit amendments A1–A11 (dated 2026-12-08, before any reading); frozen sha256
`b85ae2b507b4e5e6577f490b6ff136385a2a3290c01cb1e9ac07012ae760bd41`.
- **Unit (B2): Confirmed — caps** (A4; 142/142 items). Over-limit writes threw `Data size n is greater than max allowed size L` and left
  no file at L = 1024 / 1 MiB / 16 MiB; accepted files were exactly n + 8 + o′ (largest 1042 / 1048595 / 16777236); S3/S4 and the
  over-limit update of peer 1 stored nothing and changed nothing.
- **Cluster (B3): Confirmed — caps** (A9; 83/83 items). S1/S2 stored at 1,048,595 / 16,776,212 B; S3, S4 and the update timed out with
  only `disabled` on disk through 13–22 retries and a master restart; no `peer_config-*` ever above 16,777,236 B.
- **Effect:** caps. **Outcome class:** true positive (estimate `positive`).
- Secondary (12-byte write/read gap) held in both tiers: S5 is stored (16,777,230 B) but unreadable; the RegionServer refresh loops and
  the next master start aborts with `Cannot get the list of peers`.
- For stage 3: B2a/B3a should not prescribe `mvn install` (shared `~/.m2`); `list_procedures` prints multi-MiB peer configs; a master
  restart re-writes every peer file (slot flip), so "files unchanged" holds per size, not per name; no `.crc` sidecars appear in a real
  cluster (`HFileSystem.java:90-94`).
