# dfs.blocksize — verification solution  <!-- file: cases/dfs.blocksize-create-blockSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RpcProgramNfs3.java:995`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L995) in `RpcProgramNfs3.create(XDR, SecurityHandler, SocketAddress)`. The line is not an `if`: it is the argument line `blockSize, null, bufferSize, null),` of the `dfsClient.create(...)` call at L993-L996. The comparisons that enforce `blockSize` sit downstream: [`DFSOutputStream.java:568`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSOutputStream.java#L568) (block roll), [`DataStreamer.java:764`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DataStreamer.java#L764) (overrun guard) and [`FSNamesystem.java:2776`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L2776) (NameNode lower bound) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`, with a narrow scope. For every file created over NFS CREATE, `dfs.blocksize` from the **NFS gateway's** configuration becomes the file's preferred block size. It caps the on-disk size of each block replica file on a DataNode volume (≤ B), and the per-open-file disk space the DataNode reserves for the replica being written (≤ B). It does not cap a file's total disk usage (more blocks are added) or the gateway's memory. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Choice of operand.** Line 995 carries two configuration-derived operands. `blockSize` is the
  value of `dfs.blocksize`. `bufferSize` is the value of `io.file.buffer.size`, read at
  `RpcProgramNfs3.java:196-198`. This case is about `blockSize`, because `bufferSize` reaches no
  code: the 12-argument `DFSClient.create` takes `int buffersize` (`DFSClient.java:1293`) and never
  uses it in its body (`DFSClient.java:1297-1305`). The call at `DFSClient.java:1300-1303` passes
  `blockSize` on and drops `buffersize`. So on this path `io.file.buffer.size` bounds nothing. It is
  used below only as a null knob (B2b, B3h).
- **Name:** `dfs.blocksize`. **Kind:** configuration key.
- **Declared:** [`HdfsClientConfigKeys.java:31`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/client/HdfsClientConfigKeys.java#L31)
  (`DFS_BLOCK_SIZE_KEY = "dfs.blocksize"`), with the default `DFS_BLOCK_SIZE_DEFAULT = 128*1024*1024`
  at `HdfsClientConfigKeys.java:32`. It is re-exported as `DFSConfigKeys.DFS_BLOCK_SIZE_KEY/DEFAULT`
  (`DFSConfigKeys.java:43-46`), and the gateway uses that alias.
- **`hdfs-default.xml`:** `dfs.blocksize` = `134217728` (`hdfs-default.xml:739-740`). The Java
  default and the XML default are the same value (128 MiB = 134217728 bytes), so neither wins over
  the other.
- **Unit:** bytes. The key is read with `getLongBytes` (`RpcProgramNfs3.java:194-195`), so suffixes
  such as `4m` are accepted.
- **Where the gateway reads it:** once, in the `RpcProgramNfs3` constructor
  (`RpcProgramNfs3.java:194-195`), into the final field `blockSize` (`RpcProgramNfs3.java:161`).
  The `NfsConfiguration` it uses is loaded from the **gateway host's** `hdfs-site.xml`. Changing the
  value needs a restart of the `nfs3` daemon. NFS clients cannot set it per file, and it is not
  reconfigurable.
- **Related values.**
  - The NameNode lower bound `dfs.namenode.fs-limits.min-block-size` (`DFSConfigKeys.java:623-624`,
    default 1048576, `hdfs-default.xml:475-476`) is read by the NameNode at `FSNamesystem.java:967-969`.
  - `dfs.bytes-per-checksum` (default 512) must divide the block size (`DFSOutputStream.java:236-241`).
- **Daemons involved:**
  - the NFS gateway (`nfs3`), which supplies the value and runs the `DFSOutputStream`;
  - the NameNode, which validates and stores the value as the file's `preferredBlockSize`;
  - the DataNode, which reserves space per replica being written.

**A2. What it caps.** Disk on DataNode volumes (`dfs.datanode.data.dir`):
1. **Replica file size.** The size of each block replica file (`blk_<id>`) of a file created
   through the gateway is at most B. The client-side quantity compared against B is
   `bytesCurBlock`, the bytes written into the current block.
2. **RBW space reservation.** When a replica is created for writing (RBW), the DataNode reserves
   B bytes on the chosen volume (`reservedForReplicas`). As packets are acknowledged, the
   reservation shrinks by the bytes acknowledged. While an NFS-created file is open, its
   reservation is B minus the bytes acknowledged in the current block. That value is at most B per
   open file per replica.

The reservation lowers the volume's reported available space (`FsVolumeImpl.java:474-476`). That
available space is what volume choice compares against B (`RoundRobinVolumeChoosingPolicy.java:110-111`).

**A3. Mechanism.**
1. NFS CREATE goes to `RpcProgramNfs3.create` (`RpcProgramNfs3.java:927`). Line 990 sets
   `CREATE|OVERWRITE` (UNCHECKED/GUARDED) or `CREATE` (EXCLUSIVE). Then
   [`RpcProgramNfs3.java:993-996`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L993-L996)
   calls `dfsClient.create(fileIdPath, permission, flag, false, replication, blockSize, null, bufferSize, null)`.
2. `DFSClient.create` (`DFSClient.java:1226-1231`) passes through the overloads at L1257 and L1274
   to L1291. That method calls `DFSOutputStream.newStreamForCreate(..., blockSize, ...)`
   (`DFSClient.java:1300-1303`). `buffersize` is dropped here.
3. `newStreamForCreate` sends `blockSize` to the NameNode in `namenode.create(...)`
   (`DFSOutputStream.java:294-297`).
4. The NameNode checks the lower bound in `FSNamesystem.startFileInt`:
   [`FSNamesystem.java:2776`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L2776)
   `if (blockSize < minBlockSize)` throws an `IOException`. In the gateway this becomes
   `mapErrorStatus`, which returns `NFS3ERR_IO` (`RpcProgramNfs3.java:287-293`), and the CREATE
   fails. No upper bound is checked at create. Otherwise the value is stored as the inode's
   `preferredBlockSize` (`FSDirWriteFileOp.java:361`, `398`) and returned in the file status.
5. The client stream takes `this.blockSize = stat.getBlockSize()` (`DFSOutputStream.java:209`).
   If `blockSize % bytesPerChecksum != 0`, it throws `HadoopIllegalArgumentException` (L236-241).
   That is a RuntimeException, so the `catch (IOException)` at `RpcProgramNfs3.java:1025` does not
   catch it. The inode has already been created on the NameNode at that point.
6. Writes are split at the block boundary:
   - Packets are sized `min(blockSize - bytesCurBlock, writePacketSize)` (`DFSOutputStream.java:539-540`).
   - A packet is enqueued when `bytesCurBlock == blockSize` (`DFSOutputStream.java:452-453`).
   - **Roll check:** [`DFSOutputStream.java:568`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSOutputStream.java#L568)
     `if (getStreamer().getBytesCurBlock() == blockSize)` sends the end-of-block packet and
     resets `bytesCurBlock` to 0. The next byte then makes a new block (`addBlock`).
   - **Guard:** [`DataStreamer.java:764`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DataStreamer.java#L764)
     `if (lastByteOffsetInBlock > stat.getBlockSize())` throws, so no packet can overrun the block.
   - The streamer waits for all acks of a block before closing it (`DataStreamer.java:769-775`),
     so one stream has at most one block in the RBW state at a time.
7. **Disk reservation.**
   - The writeBlock header carries `blockCopy.setNumBytes(stat.getBlockSize())`
     (`DataStreamer.java:1917-1918`).
   - The DataNode chooses a volume with `getNextVolume(storageType, storageId, b.getNumBytes())`
     (`FsDatasetImpl.java:1639`). The round-robin policy requires `available > blockSize + …`
     (`RoundRobinVolumeChoosingPolicy.java:110-111`). If no volume has that much space, it throws
     `DiskOutOfSpaceException` (L123).
   - It then reserves `b.getNumBytes()` (= B) in `createRbwFile` (`FsVolumeImpl.java:1015-1016`,
     `reserveSpaceForReplica` L630-632).
   - Each ack releases the bytes acknowledged (`LocalReplicaInPipeline.java:146-153`). Finalize or
     abort releases the rest (L173-179).
8. **Gateway stream lifetime.**
   - After CREATE, the `HdfsDataOutputStream` is kept in `OpenFileCtx`
     (`RpcProgramNfs3.java:1013-1017`).
   - Stable writes call `hsync` (`OpenFileCtx.java:1170-1177`), and so does COMMIT (L1071).
   - The stream is closed only when idle for longer than `nfs.stream.timeout` (default 600000 ms,
     minimum 10000; `NfsConfigKeys.java:44-46`). The `StreamMonitor` checks every 5 s
     (`OpenFileCtxCache.java:240`). The last block stays RBW, with its reservation, until then.
9. **When the limit is reached.** A block is closed and a new one is allocated. The file keeps
   growing, so B caps the replica, not the file.
10. **Bypasses and overshoot.**
    - When the stream cannot be cached (`addOpenFileStream` false, L1017-1021), it is closed, and
      later writes go through append (`WriteManager.java:187`). Append reuses the file's stored
      `preferredBlockSize`, so it is still B.
    - The overrun check at `DataStreamer.java:764` rules out client-side overshoot.
    - The `.meta` checksum file is extra on-disk bytes per replica:
      `7 + 4*ceil(len/512)` bytes for CRC32C, about 0.8% of B. It is not counted in B.

**A4. Other consumers.**
- Other HDFS clients (`hdfs dfs -put`, WebHDFS) use their own `dfs.blocksize` or a per-call value.
  The gateway's value does not affect them.
- The NameNode fixes block size per file, so files created earlier keep their old B.
- On a DataNode volume, the following are outside this constraint: `.meta` files,
  `dfs.datanode.du.reserved`, non-DFS usage, and replication (`dfs.replication`, read at
  `RpcProgramNfs3.java:192`, multiplies disk use by the number of replicas).
- On the gateway host, out-of-order writes are dumped under `nfs.dump.dir` (`RpcProgramNfs3.java:200`,
  `hdfs-default.xml:2281-2282`), which uses local disk.
- Gateway heap is held by pending write buffers in `OpenFileCtx`.

Neither of these two is tied to B.

**A5. Evidence beyond the source.**
- `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md` (in tree): starting
  `portmap`/`nfs3` (L202-225), mounting with `vers=3,proto=tcp,nolock,noacl,sync` (L280), and
  `nfs.wtmax` (L282).
- The in-tree tests `TestRpcProgramNfs3.java:125-168,479-502` and `TestWrites.java:443-560` show
  how to drive `nfsd.create`/`nfsd.write` in-JVM against a `MiniDFSCluster`.
- No external JIRA was relied on.

## B. Verification solution

**B1. Claim under test.**
For files created through the NFS gateway's CREATE:
- every block replica file on a DataNode volume has length ≤ `dfs.blocksize` as set in the
  gateway's configuration (B);
- the file has exactly `ceil(S/B)` blocks for size S;
- while the gateway holds the file open, the DataNode's `reservedForReplicas` for that file is
  B − (S mod B), which is ≤ B.

A value of B below `dfs.namenode.fs-limits.min-block-size` makes CREATE fail. Varying
`io.file.buffer.size` (the other operand at line 995) changes nothing.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.3.
- Copy the tree to local disk: `rsync -a ~/hadoop-3.4.2/ $WORK/hadoop-3.4.2/`. Never build in the
  shared copy.
- Build: `cd $WORK/hadoop-3.4.2 && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test class: `$WORK/hadoop-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestNfsCreateBlockSize.java`.
  It is in the same package, so it can call the package-private `nfsd.create(XDR, SecurityHandler, SocketAddress)`,
  `nfsd.write(XDR, Channel, int, SecurityHandler, SocketAddress)` and
  `nfsd.getWriteManager().getOpenFileCtxCache()`.
- Dependencies already in the module: the `hadoop-hdfs` test-jar (`hadoop-hdfs-nfs/pom.xml:65-67`),
  `MiniDFSCluster`, and Mockito.
- Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestNfsCreateBlockSize -DargLine="-Xmx1g"`.
- Set `test.build.data` / `hadoop.tmp.dir` to local disk, for example
  `-Dtest.build.data=$WORK/testdata`. MiniDFSCluster puts its data dirs there.

**B2b. Knobs.** Each run uses a fresh `NfsConfiguration`, a fresh `MiniDFSCluster` and a fresh
`Nfs3`, because the gateway reads the value only once in its constructor. The values are:

| Run | `dfs.blocksize` (set on the conf before `new Nfs3(conf)`) | other |
|---|---|---|
| U1 | 1048576 (= NameNode minimum) | — |
| U2 | 4194304 | — |
| U3 | 134217728 (unset, default) | — |
| U4 | 524288 (< minimum) | — |
| U5 | 524288 | `dfs.namenode.fs-limits.min-block-size=262144` set before the MiniDFSCluster is built |
| U6 (null knob) | 1048576 | `io.file.buffer.size` = 4096 vs 1048576 |

Other settings, the same for all runs:
- `dfs.replication=1` and `numDataNodes(1)`;
- `nfs3.server.port=0`, `nfs3.mountd.port=0`;
- `dfs.nfs.exports.allowed.hosts="* rw"`;
- proxy-user settings for the current user, as in `TestRpcProgramNfs3.java:128-131`;
- `nfs.stream.timeout=600000`, so the stream stays open while the reservation is read.

**B2c. Workload.**
1. `nfsd.create` of `/f` under the root handle, mode `CREATE_UNCHECKED`
   (as in `TestWrites.java:497-503`).
2. Sequential `WRITE3Request`s of 1 MiB each (`nfs.wtmax` default 1048576), stability `FILE_SYNC`,
   offsets 0, 1 MiB, …, then a final 125952-byte write.
   - Total S = 10·1048576 + 125952 = 10611712 bytes (10 MiB + 123 KiB). The payload is
     deterministic, for example `(byte)(offset*31)`.
   - Wait with the `waitWrite` pattern (`TestWrites.java:443-457`) after each request, or after
     the last one.

The arithmetic shows that S passes every B except the default:

| B | blocks = ceil(S/B) | full blocks | last block (S mod B) |
|---|---|---|---|
| 1048576 | 11 | 10 | 125952 |
| 4194304 | 3 | 2 | 2223104 |
| 524288 | 21 | 20 | 125952 |

For B = 134217728, S < B. To show that the default B also binds, run a second file
S' = 134217728 + 125952 = 134343680 bytes, written as 128 writes of 1 MiB plus 125952 bytes. It
gives 2 blocks.

**B2d. Observables and instruments.** All are read in the test JVM. Print them as one line per run
(`RUN B=… …`) so they can be grepped from `target/surefire-reports/*-output.txt`.
- `stat = dfsClient.getFileInfo("/f")`, then `stat.getBlockSize()`. This is the preferred block size
  the NameNode stored, which is the value the stream compares against.
- `lbs = dfsClient.getLocatedBlocks("/f", 0, Long.MAX_VALUE)`, then each `lb.getBlockSize()` and
  their count. This is the number of bytes each block reached, the usage side of the
  `bytesCurBlock == blockSize` check.
- **Disk replica sizes.** Walk `cluster.getDataDirectory()` with `Files.walk` and keep regular files
  whose name matches `^blk_-?\d+$` (excluding `.meta`). Record size and whether the path contains
  `/rbw/` or `/finalized/`.
- **Reservation.**
  `((FsVolumeImpl) vol).getReservedForReplicas()` for each volume in
  `cluster.getDataNodes().get(0).getFSDataset().getFsVolumeReferences()`. Read it after the last
  write is acknowledged, while the stream is still open. Read it again after
  `nfsd.getWriteManager().getOpenFileCtxCache().cleanAll()`, or after closing the stream through
  `nfs.stop()`.
- **Not observable directly:** `bytesCurBlock` inside the `DFSOutputStream`. `OpenFileCtx.fos` is
  private. The block lengths are its exact projection.

**B2e. Procedure.**
1. Copy and build (B2a).
2. Write `TestNfsCreateBlockSize`, with one `@Test` per run U1-U6. Each test:
   1. builds its conf;
   2. starts `MiniDFSCluster.Builder(conf).numDataNodes(1).build()` and calls `waitActive()`;
   3. creates the `Nfs3` (`new Nfs3(conf); nfs.startServiceInternal(false)`), then
      `nfsd = (RpcProgramNfs3) nfs.getRpcProgram()`;
   4. mocks the `SecurityHandler` (`getUser()` returns `user.name`);
   5. sends the CREATE and asserts `NFS3_OK`. For U4, assert `NFS3ERR_IO` and that `/f` does not
      exist, then stop;
   6. does the writes and `waitWrite`;
   7. reads the reservation (stream open);
   8. calls `cleanAll()`, waits until the replica files sit under `finalized/`, and reads the
      reservation again;
   9. reads stat, located blocks and file sizes;
   10. in a `finally` block, calls `nfs.stop()` and `cluster.shutdown()`.
3. Run each test separately:
   `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestNfsCreateBlockSize#u1 -Dtest.build.data=$WORK/testdata`,
   and the same for `#u2` … `#u6`.
4. Collect the `RUN` lines.
5. Run `rm -rf $WORK/testdata` between runs if disk is tight. The largest run (S') uses about
   135 MB.

**B2f. Predictions.**

| Run | `stat.getBlockSize()` | #blocks | block lengths | replica files | reserved (open) | reserved (after close) |
|---|---|---|---|---|---|---|
| U1 B=1 MiB | 1048576 | 11 | 10×1048576, 125952 | the same 11 sizes, all ≤ 1048576 | 1048576−125952 = **922624** | 0 |
| U2 B=4 MiB | 4194304 | 3 | 4194304, 4194304, 2223104 | the same | 4194304−2223104 = **1971200** | 0 |
| U3 B=128 MiB, S | 134217728 | 1 | 10611712 | 1 file of 10611712 | 134217728−10611712 = **123606016** | 0 |
| U3 B=128 MiB, S' | 134217728 | 2 | 134217728, 125952 | the same | 134217728−125952 = **134091776** | 0 |
| U4 B=512 KiB | — | — | CREATE returns `NFS3ERR_IO`; no file | none | 0 | 0 |
| U5 B=512 KiB, min=256 KiB | 524288 | 21 | 20×524288, 125952 | the same | 524288−125952 = **398336** | 0 |
| U6 buffer 4 KiB vs 1 MiB | 1048576 both | 11 both | identical to U1 | identical | 922624 both | 0 |

In every run, the maximum replica size is ≤ B and the reservation is ≤ B. The claim is wrong if any
of these is seen:
- a replica or block longer than B;
- `stat.getBlockSize()` ≠ the gateway's B;
- a block count other than ceil(S/B);
- a reservation above B, or one that does not match B − (S mod B) for the open file;
- U4 succeeds;
- U6 differs between its two values.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| All rows match B2f | Claim confirmed at unit level. B, set on the gateway, sets per-replica size and per-file RBW reservation. |
| `stat.getBlockSize()` equals 134217728 regardless of the gateway's B | The gateway value is not what reaches the NameNode. Claim wrong; trace where the file's block size comes from. |
| A block or replica file > B | Overshoot. Claim wrong (the cap does not bind). |
| Block count ≠ ceil(S/B) but every block ≤ B | Blocks closed early, for example because the stream was reopened via append. Cap still holds; record the cause. |
| Reservation (open) ≈ B − (S mod B) | Disk reservation follows B. Confirmed. |
| Reservation 0 while the stream should be open | The stream was already closed (timeout, or `addOpenFileStream` false). Re-run with a longer `nfs.stream.timeout`; not a refutation. |
| U4 CREATE succeeds | The NameNode lower bound did not apply. Check `dfs.namenode.fs-limits.min-block-size` was really the default. |
| U6 two values differ | `io.file.buffer.size` does matter on this path, which contradicts A1/A3. Report it. |

**B2h. Controls.**
- **U3 S vs S'.** The same B, with S under and over B, shows that the roll happens exactly at B and
  not at a fixed size.
- **U4/U5.** They separate the NameNode lower bound from the gateway's value.
- **U6.** The null operand from the same line, varied with nothing else changed.
- **Independent client.** In U1, after the NFS file, write the same S with
  `hdfs.create(new Path("/g"), true, 4096, (short)1, 2097152L)` through `DistributedFileSystem`.
  Expect 6 blocks of ≤ 2097152 bytes. This shows the block-roll mechanism moves with an explicitly
  set block size in the same cluster. `/f` stays at 1 MiB blocks, which shows the value used for
  NFS files comes from the gateway.
- Single DataNode, replication 1, and fresh clusters per run, so no other writer holds a reservation.

### B3. Cluster tier

**B3a. Environment and build.**
- **Build.** One Linux host. Build the distribution from a local copy:
  `cd $WORK/hadoop-3.4.2 && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then
  unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop`.
- **Runtime.** JDK 8 (or 11).
- **Packages and root.** The `nfs-common` (or `nfs-utils`) client package must be installed, and
  `sudo` is needed for `mount` and for `portmap` if used.
- **Daemons:**
  - NameNode, one DataNode, and the NFS gateway (`nfs3`, which includes mountd);
  - for portmap: if the system `rpcbind` is running (`rpcinfo -p` lists it), use it, with
    `nfs.server.port=2049` and `nfs.mountd.port=4242`. Otherwise run `sudo $HADOOP_HOME/bin/hdfs --daemon start portmap`
    (`HdfsNfsGateway.md:209-211`).
  - The host's own NFS server must not be running (`systemctl is-active nfs-server`, which must
    not report `active`).
- **Configuration directories.** Use two directories so that only the gateway's `dfs.blocksize`
  changes.
  - `$RUN/conf-base` (NameNode, DataNode, shell clients):
    - `core-site.xml`:
      - `fs.defaultFS=hdfs://localhost:9000`
      - `hadoop.tmp.dir=$RUN/tmp`
      - `hadoop.proxyuser.$USER.hosts=*`
      - `hadoop.proxyuser.$USER.groups=*`
    - `hdfs-site.xml`:
      - `dfs.replication=1`
      - `dfs.namenode.name.dir=$RUN/nn`
      - `dfs.datanode.data.dir=$RUN/dn`
      - no `dfs.blocksize` (default 128 MiB)
  - `$RUN/conf-nfs` (the gateway only) is a copy of `conf-base`, with `hdfs-site.xml` adding:
    - `dfs.blocksize=<B>`
    - `nfs.dump.dir=$RUN/nfs-dump`
    - `nfs.exports.allowed.hosts=* rw`
    - `nfs.stream.timeout=120000`
- **Logs.** Set `HADOOP_LOG_DIR=$RUN/logs` and `HADOOP_PID_DIR=$RUN/pids` for every daemon.
- **Heap.** `HADOOP_HEAPSIZE_MAX=1g` for each daemon.
- **Disk.** `$RUN` is on local disk with ≥ 2 GB free. Check with `df -h $RUN`; never use NFS or
  shared storage.
- **Mount point.** `$RUN/mnt`.

**B3b. Knobs.** Set in `$RUN/conf-nfs/hdfs-site.xml`. Each change needs: unmount, stop `nfs3`, edit,
start `nfs3`, mount. The NameNode and DataNode keep running.

| Run | gateway `dfs.blocksize` | NameNode `dfs.namenode.fs-limits.min-block-size` |
|---|---|---|
| C1 | 1048576 | default |
| C2 | 4194304 | default |
| C3 | unset (134217728) | default |
| C4 | 524288 | default |
| C5 (optional) | 524288 | 262144 in `conf-base`; needs a NameNode restart |
| C6 (null knob) | 1048576 | default, with `io.file.buffer.size=1048576` in `conf-nfs/core-site.xml` |

**B3c. Workload.**
- Local source files on `$RUN/src`:
  - `head -c 10611712 /dev/urandom > $RUN/src/s.bin` (S = 10 MiB + 123 KiB);
  - `head -c 134343680 /dev/urandom > $RUN/src/s2.bin` (S' = 128 MiB + 123 KiB), for C3 only.
- For each run, `cp $RUN/src/s.bin $RUN/mnt/nfs-test/f_<run>.bin`, then `sync`. Each `cp` takes
  seconds.
- The arithmetic is the same as in B2c: 11, 3, 1 (S' gives 2), and 21 blocks.
- Duration per run: about 3 min, which includes waiting out `nfs.stream.timeout` (120 s) plus up
  to 5 s for the monitor.

**B3d. Observables and instruments.**
- **Preferred block size:** `hdfs dfs -stat '%o %b' /nfs-test/f_<run>.bin` (`%o` = block size,
  `%b` = length).
- **Block list:** `hdfs fsck /nfs-test/f_<run>.bin -files -blocks -openforwrite`. Each block line
  shows `len=`.
- **Actual on-disk replica files:**
  `find $RUN/dn -type f -regex '.*/blk_-?[0-9]+' -printf '%s %p\n'`, with `rbw/` vs `finalized/`
  in the path. Map to the file through the block IDs that fsck prints.
- **Reservation:** `curl -s 'http://localhost:9864/jmx?qry=Hadoop:service=DataNode,name=DataNodeInfo'`.
  Parse `VolumeInfo` (a JSON string) and read `reservedSpaceForReplicas` (`FsDatasetImpl.java:3327`).
  Sample once a second from before the `cp` until the file is finalized:
  `while :; do date +%s; curl -s …; sleep 1; done > $RUN/res_<run>.log`.
- **Volume totals:** `du -sb $RUN/dn` and `df -B1 $RUN` before and after each run.
- **Not observable directly:** the client's `bytesCurBlock`. Block `len` values are its result.

**B3e. Procedure.**
1. **Distribution.** Build and unpack it (B3a). Then
   `export HADOOP_HOME=$RUN/hadoop HADOOP_LOG_DIR=$RUN/logs HADOOP_PID_DIR=$RUN/pids`.
2. **HDFS.**
   1. `HADOOP_CONF_DIR=$RUN/conf-base hdfs namenode -format -nonInteractive`
   2. `HADOOP_CONF_DIR=$RUN/conf-base hdfs --daemon start namenode`
   3. `HADOOP_CONF_DIR=$RUN/conf-base hdfs --daemon start datanode`
   4. `hdfs dfsadmin -report` shows 1 live DataNode.
3. **Test directory.** `hdfs dfs -mkdir /nfs-test && hdfs dfs -chmod 777 /nfs-test`, with
   `HADOOP_CONF_DIR=$RUN/conf-base`.
4. **Portmap (if needed).** `sudo -E $HADOOP_HOME/bin/hdfs --daemon start portmap`.
5. **For each run C1…C6:**
   1. Edit `$RUN/conf-nfs/hdfs-site.xml` (and `core-site.xml` for C6).
   2. `HADOOP_CONF_DIR=$RUN/conf-nfs hdfs --daemon start nfs3`.
   3. Check the gateway log for `Maximum open streams` and the absence of errors.
   4. `rpcinfo -p localhost | grep -E 'nfs|mountd'`.
   5. `sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync localhost:/ $RUN/mnt`.
   6. Start the JMX sampler.
   7. `cp $RUN/src/s.bin $RUN/mnt/nfs-test/f_<run>.bin` (C3 also `s2.bin`). Record the exit code
      and stderr.
   8. Read `hdfs dfs -stat`, `fsck -openforwrite` and the `find` sizes (stream open). Note the
      reservation.
   9. Wait 130 s. The gateway closes the idle stream. Read `fsck` and `find` again (now
      finalized) and confirm the reservation is back to 0.
   10. `sudo umount $RUN/mnt`.
   11. `HADOOP_CONF_DIR=$RUN/conf-nfs hdfs --daemon stop nfs3`.
6. **Positive control (cluster).**
   `HADOOP_CONF_DIR=$RUN/conf-base hdfs dfs -D dfs.blocksize=2097152 -put $RUN/src/s.bin /nfs-test/g_put.bin`,
   then `fsck`.
7. **Default-client control.** `hdfs dfs -put $RUN/src/s.bin /nfs-test/h_put.bin`, with no `-D`,
   while `conf-nfs` has B = 1 MiB (run during C1), then `fsck`.

**B3f. Predictions.**

| Run | `%o` | fsck block `len`s | finalized replica file sizes | peak reserved during cp | reserved after cp, stream open | after timeout |
|---|---|---|---|---|---|---|
| C1 | 1048576 | 10×1048576, 125952 | the same; max 1048576 | ≤ 1048576 | 922624 | 0 |
| C2 | 4194304 | 4194304, 4194304, 2223104 | the same; max 4194304 | ≤ 4194304 | 1971200 | 0 |
| C3 s.bin | 134217728 | 10611712 | 10611712 | ≤ 134217728 | 123606016 | 0 |
| C3 s2.bin | 134217728 | 134217728, 125952 | the same | ≤ 134217728 | 134091776 | 0 |
| C4 | — | `cp` fails with "Input/output error"; no `f_C4.bin` (or zero length); gateway log shows `Specified block size 524288 is less than configured minimum value` | none | 0 | 0 | 0 |
| C5 | 524288 | 20×524288, 125952 | max 524288 | ≤ 524288 | 398336 | 0 |
| C6 | 1048576 | identical to C1 | identical to C1 | ≤ 1048576 | 922624 | 0 |
| put `-D 2 MiB` | 2097152 | 5×2097152, 125952 | max 2097152 | — | — | — |
| put, no `-D`, during C1 | 134217728 | 10611712 | 1 replica | — | — | — |

More predictions:
- `du -sb $RUN/dn` grows by S, plus `.meta`, per run, whatever B is.
- The total does not follow B (A4); only the per-replica maximum and the reservation do.

The claim is wrong if any of these is seen:
- a finalized replica file larger than the gateway's B;
- `%o` not equal to the gateway's B;
- a reservation above B for a single open NFS file;
- C4 succeeding;
- C6 differing from C1.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Rows match B3f (max replica = B for S ≥ B; reservation B − (S mod B) while open) | Confirmed. The gateway's `dfs.blocksize` caps per-replica disk size and per-open-file reservation on the DataNode volume. |
| `%o` = 134217728 for C1/C2 | The gateway's value did not reach the NameNode. For example, the daemon read `conf-base`; check the process's `HADOOP_CONF_DIR` via `/proc/<pid>/environ` or the gateway's `/conf` servlet. If the configuration was correct, the claim is refuted. |
| A finalized `blk_` file > B | Cap does not bind. Refuted. |
| Reservation stays 0 throughout | The reservation was missed: sampling was too slow, or the stream closed. Shorten the sample period or lengthen `nfs.stream.timeout`. Not confirmed. |
| Block count higher than ceil(S/B), with all blocks ≤ B | Extra block boundaries, for example from a stream reopened by append after the stream cache was full. The cap still holds; record it. |
| C4 succeeds with `%o` 524288 | The NameNode minimum was not the default. Check `conf-base`. |
| `put -D 2 MiB` gives blocks ≤ 2 MiB (positive control moved) while NFS files follow only the gateway's B | The mechanism is live in this cluster and NFS files are governed by the gateway setting. Confirmed. |
| Positive control does not move | Cluster setup problem. Nothing concluded. |

**B3h. Controls.**
- **Shell clients.** Separate configuration directories keep `hdfs dfs` at 128 MiB. Step 7 shows that
  shell clients do not take the gateway's B, and NFS files do not take the shell's default.
- **C6.** Varies the other operand at line 995 (`io.file.buffer.size`) and is expected to change
  nothing (`DFSClient.java:1297-1305`).
- **Reservation baseline.** Read with no writes before each `cp`; it must be 0.
- **Clean files.** New file names per run; earlier files keep their B, so they do not mix.
- **Kernel writes.** The `sync` mount option makes the kernel send FILE_SYNC writes, so each write
  is `hsync`ed (`OpenFileCtx.java:1170-1177`) and acknowledged bytes match the bytes written when
  the reservation is read.

**B4. Risks and cleanup.**
- **Disk.**
  - Unit tier: under `$WORK/testdata`, at most about 150 MB.
  - Cluster tier: `$RUN/dn` holds at most about 300 MB in total, plus the 145 MB sources.
  - `rm -rf $RUN/src $RUN/dn $RUN/nn $RUN/tmp $RUN/nfs-dump` at the end.
- **Mount.** Always `sudo umount $RUN/mnt` before stopping `nfs3`. A gateway stopped under a
  mounted hard NFS mount hangs processes that touch the path. If it hangs, use
  `sudo umount -f -l $RUN/mnt`.
- **Ports.**
  - Gateway: 2049 (nfs), 4242 (mountd), 111 (portmap/rpcbind).
  - HDFS: 9000, 9870, 9866, 9864, 9867.
  - Check with `ss -ltnp` that none is in use by another user's process before starting. Do not
    stop the system `rpcbind` on a shared host; use it instead of Hadoop's portmap.
- **Daemons.** Stop in this order:
  1. `hdfs --daemon stop nfs3`
  2. `sudo -E hdfs --daemon stop portmap` (if started)
  3. `hdfs --daemon stop datanode`
  4. `hdfs --daemon stop namenode`

  Then check that `jps` shows no `Nfs3`, `Portmap`, `NameNode` or `DataNode` (also `sudo jps` for
  Portmap). Unit tier: make sure the surefire JVM exited (`jps | grep surefire`).
- **Shared tree.** Never build in or write to `~/hadoop-3.4.2`; use only the `$WORK` copy.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java (L155-243, L287-293, L834-843, L920-1050, L1989-2007, L2337)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java (L60-140, L187, L360)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java (L41-56, L118-125, L148-275)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java (L190, L703, L786, L940-949, L1058-1080, L1160-1185, L1237, L1285)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java (L55, L73)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java (L41-46)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java (L49-94)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/WRITE3Request.java (L45-47)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/client/HdfsClientConfigKeys.java (L31-32)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/DFSConfigKeys.java (L43-46, L623-624, L971-972)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeysPublic.java (L288-291)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java (L1060-1100, L1160-1360)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSOutputStream.java (L200-242, L276-300, L448-456, L530-575)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DataStreamer.java (L750-775, L1905-1925)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java (L616, L967-971, L2705-2785)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirWriteFileOp.java (grep of blockSize/preferredBlockSize uses)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/fsdataset/impl/FsVolumeImpl.java (L474-476, L540-546, L600-650, L1005-1025, L1265-1301)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/fsdataset/impl/FsDatasetImpl.java (L1585-1653, L3281-3327)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/fsdataset/RoundRobinVolumeChoosingPolicy.java (L79-125)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/LocalReplicaInPipeline.java (L64-179)
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (L475-478, L739-742, L2265-2340)
- hadoop-common-project/hadoop-common/src/main/resources/core-default.xml (L867-870)
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md (L121-134, L202-282)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java (L125-175, L475-505)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestWrites.java (L440-560)
- hadoop-hdfs-project/hadoop-hdfs-nfs/pom.xml (L55-68)
- hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/MiniDFSCluster.java (getMaterializedReplica, L3248-3263)
- hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/datanode/FsDatasetTestUtils.java (L86)
- hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/datanode/fsdataset/impl/FsDatasetTestUtil.java (L43-55)

## D. Stage-4 feedback

none yet
