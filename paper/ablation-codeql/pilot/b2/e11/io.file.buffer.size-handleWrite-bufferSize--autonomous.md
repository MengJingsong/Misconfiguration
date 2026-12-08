# io.file.buffer.size — verification solution  <!-- file: cases/io.file.buffer.size-handleWrite-bufferSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`WriteManager.java:149`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java#L149) (`int bufferSize = config.getInt(IO_FILE_BUFFER_SIZE_KEY, ...)` in `WriteManager.handleWrite`, the NFS gateway's "no open stream, re-open by append" path; the value is passed to `dfsClient.append(...)` at L153-154). The given line is not an `if` statement; it is the read of the limit that feeds the append call. There is no comparison of usage against `bufferSize` anywhere on this path. |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative`: the `bufferSize` read at L149 is passed to `DFSClient.append(String,int,...)`, which drops it (the private `append` at DFSClient.java:1498-1505 never forwards `buffersize`; `callAppend`/`newStreamForAppend` take no size), so no buffer of the per-stream write path is sized by it. |
| Ground | The parameter is dead in `DFSClient.append`; the per-stream buffers are sized by `dfs.bytes-per-checksum` (FSOutputSummer, 9 chunks) and `dfs.client-write-packet-size` (packets). The only place `io.file.buffer.size` reaches this stream is `DFSUtilClient.getSmallBufferSize` = `min(io.file.buffer.size/2, 512)` for the pipeline `BufferedOutputStream` (DataStreamer.java:1904-1905), which it can only shrink below 512 bytes, never grow. So it neither caps nor scales the gateway's memory for open append streams. |

## A. Constraint trace

**A1. The constraint.** `io.file.buffer.size` (configuration key). Declared as
`IO_FILE_BUFFER_SIZE_KEY` at
[`CommonConfigurationKeysPublic.java:288`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeysPublic.java#L288-L289),
default constant `IO_FILE_BUFFER_SIZE_DEFAULT = 4096` at
[`CommonConfigurationKeysPublic.java:291`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeysPublic.java#L291).
`core-default.xml:866-874` declares `io.file.buffer.size = 4096` ("The size of buffer for use in
sequence files ... determines how much data is buffered during read and write operations"). Unit:
bytes. Constant and XML agree (4096); `core-default.xml` is loaded by `Configuration`, so 4096 is the
value whether or not the XML is present. Settable in `core-site.xml` (or `hdfs-site.xml`, both loaded
by `NfsConfiguration extends HdfsConfiguration`, NfsConfiguration.java:29) of the **NFS gateway
host's** `HADOOP_CONF_DIR`, or `-D` on a test `Configuration`. Read by the NFS gateway process
(`hdfs nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`, hdfs:183-186) on every append-reopen
(WriteManager.java:149-151, read from the `NfsConfiguration` held since construction), and once in
the `RpcProgramNfs3` constructor for CREATE (RpcProgramNfs3.java:196-198). The gateway's config is
loaded at start, so a change needs a gateway restart (no reconfig path exists for the gateway).

**A2. What it caps.** Nominally the I/O buffer of the HDFS output stream the gateway opens by append
for an NFS WRITE to a file with no cached stream (gateway heap). The quantity "compared" is
`bufferSize` itself; there is no comparison: it is an allocation-size hint, not a limit. In fact it
sizes nothing on this path (A3). Resource of interest: NFS-gateway JVM heap held per open append
stream.

**A3. Mechanism.**
1. `handleWrite` looks up the cached stream (WriteManager.java:140); if none (L141), it reads
   `bufferSize` at
   [`WriteManager.java:149`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java#L149-L151)
   and calls `dfsClient.append(fileIdPath, bufferSize, EnumSet.of(APPEND), null, null)` (L153-154).
2. `DFSClient.append(String, int buffersize, EnumSet, Progressable, Statistics)` (DFSClient.java:1469-1474)
   calls the private `append(src, buffersize, flag, null, progress)` (DFSClient.java:1498-1505), which
   calls `callAppend(src, flag, progress, favoredNodes)` (L1502) — `buffersize` is **not passed on**
   and not stored. `callAppend` (DFSClient.java:1429-1443) builds the stream with
   `DFSOutputStream.newStreamForAppend(this, src, flag, progress, lastBlock, status,
   dfsClientConf.createChecksum(null), favoredNodes)` (L1441-1443); that factory has no size parameter
   (DFSOutputStream.java:407-424).
3. The buffers the stream actually holds:
   - `FSOutputSummer.buf = new byte[bytesPerChecksum * 9]` and `checksum = new byte[checksumSize * 9]`
     (FSOutputSummer.java:51-57), i.e. 4608 + 36 bytes with defaults `dfs.bytes-per-checksum=512`,
     CRC32C (HdfsClientConfigKeys.java:133-135; DfsClientConf.java:403, 409-421). Held for the
     stream's life.
   - Packet buffers `byte[PKT_MAX_HEADER_LEN + packetSize]` (DFSOutputStream.java:136-143) with
     `packetSize` from `dfs.client-write-packet-size` (default 65536; DfsClientConf.java:219-221;
     DFSOutputStream.java:362-363, 400-402, 426-430). Transient: released after ack; at most
     `writeMaxPackets` queued (DataStreamer.java:1010-1011).
   - Pipeline `BufferedOutputStream(unbufOut, DFSUtilClient.getSmallBufferSize(conf))`
     (DataStreamer.java:1904-1905) where `getSmallBufferSize = min(io.file.buffer.size / 2, 512)`
     (DFSUtilClient.java:846-854). This is the **only** influence of the key on the stream, from the
     gateway's `Configuration`, not from the `bufferSize` argument; it is capped at 512 bytes.
   - The wrapper `HdfsDataOutputStream` → `FSDataOutputStream(PositionCache)` adds no buffer
     (HdfsDataOutputStream.java:39-42; FSDataOutputStream.java:45, 86-88; DFSClient.java:1021-1046).
4. Outcomes: there is no "limit reached" branch. Whatever `bufferSize` is (1 byte or 1 GiB), the append
   proceeds identically; usage is governed by the keys in step 3.
5. Same pattern on CREATE: `RpcProgramNfs3` passes `bufferSize` to `dfsClient.create(...)`
   (RpcProgramNfs3.java:993-996), and `DFSClient.create` also ignores `buffersize`
   (DFSClient.java:1293-1303). `DFSClient.open(src, buffersize, ...)` ignores it too
   (DFSClient.java:1071-1078; javadoc "@param buffersize ignored" at DFSClient.java:1089).

**A4. Other consumers.** Gateway heap for writes is dominated by: the number of cached open streams
(`nfs.max.open.files`, default 256, NfsConfigKeys.java:41-42, enforced in OpenFileCtxCache.put
OpenFileCtxCache.java:118-145; WriteManager returns NFS3ERR_JUKEBOX when full, WriteManager.java:187-202);
per-stream FSOutputSummer buffers (`dfs.bytes-per-checksum`); in-flight packets
(`dfs.client-write-packet-size` × `dfs.client.write.max-packets-in-flight`/writeMaxPackets);
out-of-order write data held in memory up to `DUMP_WRITE_WATER_MARK` = 1 MiB per file before dumping
to `nfs.dump.dir` (OpenFileCtx.java:73, 273-300); stream lifetime `nfs.stream.timeout` (default 10 min,
min 10 s; NfsConfigKeys.java:44-46, WriteManager.java:90-97); DataStreamer threads (stack, native).

**A5. Evidence beyond the source.** `HdfsNfsGateway.md` (hadoop-hdfs/src/site/markdown, the Hadoop
3.4.2 NFS gateway guide, https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html):
start/stop procedure, proxyuser and `nfs.dump.dir` configuration, mount command. `core-default.xml`
description of the key. DFSClient javadoc "buffersize ignored" (DFSClient.java:1089). No JIRA relied on.

## B. Verification solution

**B1. Claim under test.** The NFS gateway's per-open-append-stream heap does **not** follow
`io.file.buffer.size`: setting it from 4096 to 64 MiB leaves the buffers held by each stream opened at
WriteManager.java:149-154 and the gateway's live heap unchanged (except the pipeline
`BufferedOutputStream`, which stays at 512 bytes for any value ≥ 1024), while `dfs.bytes-per-checksum`
(positive control) moves the same per-stream buffer by ×2048.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven ≥ 3.3. Copy the source tree to local disk
(`rsync -a ~/hadoop-3.4.2/ /local/$USER/hadoop-src/`), never build in the shared copy.
`cd /local/$USER/hadoop-src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
New test file (package `org.apache.hadoop.hdfs.nfs.nfs3`, for package-private access to
`RpcProgramNfs3.getWriteManager()` (RpcProgramNfs3.java:2337) and `WriteManager.getOpenFileCtxCache()`
(WriteManager.java:360)):
`hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestAppendBufferSize.java`,
modelled on `TestWrites#testWriteStableHow` (TestWrites.java:461-566). Surefire heap from
`maven-surefire-plugin.argLine` (hadoop-project/pom.xml:187, default `-Xmx2048m`); keep 2048m.
Point `MiniDFSCluster` base dir at local disk: `-Dtest.build.data=/local/$USER/s4/test-data`.

**B2b. Knobs.** `io.file.buffer.size` on the **gateway** `NfsConfiguration` only (not the cluster's):
V ∈ {512, 4096 (default), 65536, 67108864 (64 MiB)}. 512 shows the only real effect (pipeline buffer
256); 4096 the default; 64 MiB is large enough that, if honored per stream, N=50 streams would need
≥ 3.2 GiB > 2 GiB heap. Positive control run: V=4096 and gateway `dfs.bytes-per-checksum=1048576`.
Pass V and control as system properties of the test (`-Dbufsz=... -Dbpc=...`), read with
`Integer.getInteger`.

**B2c. Workload.** N = 50 empty files created through a plain cluster client, so the gateway has no
cached stream and every NFS WRITE takes the append path at WriteManager.java:141-154. Empty files make
`lastBlock == null`, so the append uses the new-block branch (DFSOutputStream.java:361-367) and any
`dfs.bytes-per-checksum` is accepted. Each file gets one 10-byte WRITE with `FILE_SYNC` (hsync, so the
pipeline and its `BufferedOutputStream` exist and no packet is left pending). 50 streams ≤
`nfs.max.open.files` 256, so none is refused; set `nfs.stream.timeout=3600000` so none is evicted
during the measurement.

**B2d. Observables and instruments.** Per stream, via reflection after the writes complete:
(a) `OpenFileCtx.fos` (OpenFileCtx.java:117) → `getWrappedStream()` → `DFSOutputStream`;
(b) `FSOutputSummer.buf.length` and `.checksum.length`; (c) `DFSOutputStream.packetSize`;
(d) `DFSOutputStream.streamer` → `DataStreamer.blockStream` (DataStreamer.java:478) →
`FilterOutputStream.out` (a `BufferedOutputStream`) → its `buf.length`. Also the value of
`gwConf.getInt("io.file.buffer.size", 4096)` (the check's own operand) printed once. Heap: after
`System.gc()` ×3 + 500 ms sleep, `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`
before the writes (H0) and after all writes complete (H1); per-stream Δ = (H1−H0)/N. Count of
`OpenFileCtx` in the cache (`getOpenFileCtxCache().size()`, or count non-null `get(handle)`), and the
INFO line "No opened stream for fileHandle" (WriteManager.java:142) in the test log, expected N times.
Not observable directly: that `buffersize` is discarded (inferred from no buffer equal to V).

**B2e. Procedure.**
1. Test body: `HdfsConfiguration cconf = new HdfsConfiguration()`; set
   `hadoop.proxyuser.<user>.groups=*`, `.hosts=*` (as TestWrites.java:470-477) and
   `ProxyUsers.refreshSuperUserGroupsConfiguration(cconf)`; `cluster = new MiniDFSCluster.Builder(cconf).numDataNodes(1).build(); cluster.waitActive()`.
2. `FileSystem fs = cluster.getFileSystem(); for i in 0..49: fs.create(new Path("/t/f"+i)).close()`.
3. `NfsConfiguration g = new NfsConfiguration(); g.set("fs.defaultFS", cluster.getURI().toString());`
   `g.setInt("io.file.buffer.size", V)`; if control `g.setInt("dfs.bytes-per-checksum", 1048576)`;
   `g.setInt("nfs3.mountd.port", 0); g.setInt("nfs3.server.port", 0); g.setLong("nfs.stream.timeout", 3600000); g.set("nfs.dump.dir", "/local/$USER/s4/nfs-dump")`.
   `Nfs3 nfs3 = new Nfs3(g); nfs3.startServiceInternal(false); RpcProgramNfs3 nfsd = (RpcProgramNfs3) nfs3.getRpcProgram();`
   `int nnId = Nfs3Utils.getNamenodeId(g);` Mock `SecurityHandler.getUser()` → current user.
4. GC, record H0.
5. For each i: `FileHandle h = new FileHandle(fs-client getFileInfo("/t/f"+i).getFileId(), nnId)`;
   serialize `new WRITE3Request(h, 0, 10, WriteStableHow.FILE_SYNC, ByteBuffer.wrap(new byte[10]))`;
   `nfsd.write(xdr.asReadOnlyWrap(), null, 1, securityHandler, new InetSocketAddress("localhost",1234))`;
   then wait until `ctx.getPendingWritesForTest().size()==0` (as TestWrites.java:443-458).
6. GC, record H1; reflect (B2d) over all 50 ctxs; print min/max of each field, H0, H1, Δ.
7. `nfs3.stop()`/shutdown, `cluster.shutdown()` in `finally`.
8. Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestAppendBufferSize -Dbufsz=V [-Dbpc=1048576] -Dtest.build.data=/local/$USER/s4/test-data`, once per V and once for the control.

**B2f. Predictions.** (CRC32C, bytes-per-checksum 512 unless control.)

| Run | `buf.length` | `checksum.length` | `packetSize` | pipeline `BufferedOutputStream.buf.length` | per-stream heap Δ |
|---|---|---|---|---|---|
| V=512 | 4608 | 36 | same as V=4096 | 256 | ≈ V=4096 value (within ±16 KiB) |
| V=4096 | 4608 | 36 | P (≈ 64 KiB; (65536−hdr)/516·516) | 512 | D (expected order 10–100 KiB incl. objects/threads) |
| V=65536 | 4608 | 36 | P | 512 | D ± 16 KiB |
| V=64 MiB | 4608 | 36 | P | 512 | D ± 16 KiB; no OOM; total Δ ≪ 3.2 GiB |
| control bpc=1 MiB | 9437184 | 36 | 1048580 | 512 | ≥ D + 9 MiB (total Δ ≥ ~450 MiB) |

The claim is wrong if any of `buf.length`, `checksum.length`, `packetSize` changes with V, if any
buffer of size ≈ V or V/2 > 512 appears, or if per-stream Δ at 64 MiB exceeds the default's by more
than 1 MiB (or the test OOMs).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| All buffer lengths identical across V (pipeline buffer 512 for V≥1024, 256 for V=512); Δ flat; control `buf.length`=9437184 and Δ +≥9 MiB/stream | Claim confirmed: usage does not follow the key; control proves the instrument sees per-stream buffers |
| Any buffer length or Δ grows with V (e.g. Δ ≈ V per stream, or OOM at 64 MiB) | Claim refuted: usage follows the key |
| Δ flat but control did not move either | Not confirmed: instrument or workload not sensitive (e.g. streams not held) |
| Fewer than 50 "No opened stream" lines / fewer than 50 ctxs in the cache | Not confirmed: the append path at WriteManager.java:149 was not exercised for all files (e.g. CREATE-path ctx reused, eviction); fix workload |
| Printed operand ≠ V | Knob not applied (wrong conf object); rerun |

**B2h. Controls.** The bpc control changes a buffer the same streams hold for their life, so the same
workload and instrument can detect a per-stream sizing key. The gateway and cluster use separate
`Configuration` objects so the DataNode in the same JVM does not read V (keeps heap Δ attributable to
the gateway). The operand printout proves V reached the conf that line 149 reads. The log-line and ctx
counts prove the path. Repeat each run twice; differences between repeats bound noise.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host with sudo (Hadoop's portmap binds port 111 and `mount`
needs root; HdfsNfsGateway.md "Start and stop NFS gateway service" and "Mount the export"), `nfs-common`
(mount.nfs) installed, ≥ 8 GiB RAM. Build in the local copy:
`mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack
`hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/local/$USER/s4/hadoop`. Pseudo-distributed HDFS:
NameNode + 1 DataNode (`dfs.replication=1`), cluster conf in `/local/$USER/s4/conf-cluster`:
`fs.defaultFS=hdfs://localhost:9000`; `hadoop.tmp.dir`, `dfs.namenode.name.dir`,
`dfs.datanode.data.dir` under `/local/$USER/s4/data`; `hadoop.proxyuser.$USER.groups=*`,
`hadoop.proxyuser.$USER.hosts=*` (core-site of the NameNode; HdfsNfsGateway.md "Configuration");
`HADOOP_LOG_DIR=/local/$USER/s4/logs`, `HADOOP_PID_DIR=/local/$USER/s4/pids`, `HDFS_NAMENODE_OPTS`/
`HDFS_DATANODE_OPTS` `-Xmx1g`. Gateway conf `/local/$USER/s4/conf-gw` = copy of conf-cluster plus:
core-site `io.file.buffer.size=V`; hdfs-site `nfs.dump.dir=/local/$USER/s4/nfs-dump`,
`nfs.exports.allowed.hosts=* rw`, `nfs.stream.timeout=3600000`, `nfs.max.open.files=256` (default).
Gateway JVM: `HDFS_NFS3_OPTS="-Xms2g -Xmx2g"` (hadoop-env.sh:336), `HDFS_PORTMAP_OPTS="-Xmx512m"`.

**B3b. Knobs.** `io.file.buffer.size` in `conf-gw/core-site.xml` only: V ∈ {4096 (baseline A),
67108864 (B)}. Control C: V=4096 and `dfs.bytes-per-checksum=1048576` in `conf-gw/hdfs-site.xml`. Each
change needs a gateway restart (`hdfs --daemon stop nfs3` / `start nfs3`); NN/DN untouched.

**B3c. Workload.** N = 100 empty files: `hdfs dfs -mkdir /nfst && for i in $(seq 1 100); do echo /nfst/f$i; done | xargs hdfs dfs -touchz`
(with conf-cluster). Through the mount, append one byte to each:
`for i in $(seq 1 100); do printf x >> /mnt/hdfs/nfst/f$i; done`. Each file has no cached stream, so
each first WRITE goes through WriteManager.java:141-154 and leaves one open `DFSOutputStream` cached
for `nfs.stream.timeout` (1 h). If the key were honored, run B would need 100 × 64 MiB = 6.4 GiB > 2 GiB
heap. Control C: 100 × 9 MiB ≈ 900 MiB extra live heap (fits in 2 GiB). Duration: ~1 min workload,
measurement within 10 min. Recreate files (`hdfs dfs -rm -r -skipTrash /nfst`, recreate) before each
run so they are empty again.

**B3d. Observables and instruments.** Gateway PID `GW=$(jps | awk '/Nfs3/{print $1}')`.
`jcmd $GW GC.class_histogram > hist-<run>.txt` (forces a full GC; live objects): bytes and count of
`[B`, count of `org.apache.hadoop.hdfs.nfs.nfs3.OpenFileCtx` and `org.apache.hadoop.hdfs.DFSOutputStream`
(expect 100 each). `jcmd $GW GC.heap_info`; `jstat -gc $GW 1000 30` during workload; `grep VmRSS
/proc/$GW/status`. Gateway log `grep -c "No opened stream for fileHandle"
$HADOOP_LOG_DIR/*nfs3*.log` (expect 100 per run). For the largest arrays (optional):
`jcmd $GW GC.heap_dump /local/$USER/s4/gw-<run>.hprof` and inspect `byte[]` by size. Not observable
directly: the discarded `buffersize` argument (inferred).

**B3e. Procedure.**
1. `hdfs --config conf-cluster namenode -format`; `start-dfs.sh` (HADOOP_CONF_DIR=conf-cluster); `jps` shows NameNode, DataNode.
2. `rpcinfo -p` — if the system rpcbind is running, `sudo systemctl stop rpcbind.socket rpcbind` (record to restore). `sudo -E HADOOP_CONF_DIR=conf-gw /local/$USER/s4/hadoop/bin/hdfs --daemon start portmap`.
3. Set run's knob in conf-gw; `HADOOP_CONF_DIR=conf-gw hdfs --daemon start nfs3`; check `rpcinfo -p localhost` lists mountd and nfs; `showmount -e localhost`.
4. `sudo mkdir -p /mnt/hdfs && sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync localhost:/ /mnt/hdfs`.
5. Recreate the 100 empty files (B3c). Histogram before: `jcmd $GW GC.class_histogram > hist-<run>-pre.txt`.
6. Append loop (B3c) (as the gateway user or root; root proxied via proxyuser `*`).
7. Histogram after: `hist-<run>-post.txt`; `GC.heap_info`; VmRSS; log line count.
8. `sudo umount /mnt/hdfs`; `HADOOP_CONF_DIR=conf-gw hdfs --daemon stop nfs3`.
9. Repeat 3-8 for runs A, B, C (and A again to measure noise).
10. Stop portmap (`sudo hdfs --daemon stop portmap`), `stop-dfs.sh`, restore system rpcbind if stopped, `jps` empty.

**B3f. Predictions.** Let Δ[B = `[B` bytes post − pre.
- A (4096): 100 OpenFileCtx, 100 DFSOutputStream, 100 log lines; Δ[B = D_A (expected order ≤ ~10 MiB:
  100 × (4608 + 36 + 512 + small arrays)).
- B (64 MiB): same counts; Δ[B within max(±20 %, ±5 MiB) of D_A; gateway alive, no OOM, no
  `byte[]` ≥ 1 MiB attributable to the streams; VmRSS within ±10 % of A.
- C (bpc 1 MiB): same counts; Δ[B ≥ D_A + 800 MiB (≈ 100 × 9 MiB).
The claim is wrong if B's Δ[B exceeds A's by ≥ 100 MiB, the gateway OOMs/dies in B, or the histogram
shows ~100 arrays of ≈64 MiB or ≈32 MiB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| A ≈ B (within noise of A vs A-repeat), C ≈ A + 900 MiB, counts 100 | Claim confirmed: gateway memory does not follow `io.file.buffer.size`; the control shows a per-stream sizing key does move it |
| B ≫ A (Δ ≈ 100 × V or V/2), or OOM in B | Claim refuted: usage follows the key |
| A ≈ B but C ≈ A | Not confirmed: streams not held or instrument insensitive (check counts, stream timeout) |
| Counts < 100 or log lines < 100 | Not confirmed: append path not exercised for all files (files not empty/new handles, JUKEBOX from full cache, eviction); fix and rerun |
| Mount/portmap fails | Not run: environment issue (B4) |

**B3h. Controls.** Control C (same workload, `dfs.bytes-per-checksum`) is the positive control. The
A-repeat bounds run-to-run noise. Knob only in the gateway's conf dir, so NN/DN behaviour is identical
across runs. Object counts and the log line tie the heap reading to streams opened at
WriteManager.java:149-154. `jcmd GC.class_histogram` measures live objects after full GC, excluding
garbage from transient packets.

**B4. Risks and cleanup.** Unit tier: MiniDFSCluster data under `/local/$USER/s4/test-data`
(< 100 MiB); control run needs ~0.5 GiB of the 2 GiB test heap; remove test-data afterwards; the test
file lives only in the local copy. Cluster tier: requires sudo for portmap (port 111) and mount; stopping
the system rpcbind affects other NFS users of the host — restore it (`sudo systemctl start rpcbind.socket
rpcbind`) and never leave `/mnt/hdfs` mounted (a dead gateway with a hard mount hangs `ls`; use
`sudo umount -f -l /mnt/hdfs` if needed). Ports 111, 2049, 4242, 9000, 9864-9870 must be free. Disk:
all data, logs, dump dir under `/local/$USER/s4` (local disk, < 1 GiB). Memory: NN 1 GiB + DN 1 GiB +
gateway 2 GiB + portmap 0.5 GiB. At the end: `hdfs --daemon stop nfs3`, `sudo hdfs --daemon stop
portmap`, `stop-dfs.sh`, `jps` shows none of NameNode/DataNode/Nfs3/Portmap (also check
`sudo jps` for the root portmap); `rm -rf /local/$USER/s4` when done.

## C. Sources read

hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestWrites.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSOutputStream.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DataStreamer.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSUtilClient.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/client/HdfsDataOutputStream.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/client/HdfsClientConfigKeys.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/client/impl/DfsClientConf.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/PacketHeader.java
hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeysPublic.java
hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSOutputSummer.java
hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSDataOutputStream.java
hadoop-common-project/hadoop-common/src/main/resources/core-default.xml
hadoop-common-project/hadoop-common/src/main/conf/hadoop-env.sh
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/mount/MountdBase.java
hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs
hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md
hadoop-project/pom.xml
~/ablation-codeql/kit/playbook-autonomous.md
~/ablation-codeql/kit/_TEMPLATE-autonomous.md

## D. Stage-4 feedback

none yet
