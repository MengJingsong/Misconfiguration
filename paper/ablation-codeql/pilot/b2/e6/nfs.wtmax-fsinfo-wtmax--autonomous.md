# nfs.wtmax — verification solution  <!-- file: cases/nfs.wtmax-fsinfo-wtmax--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RpcProgramNfs3.java:1989`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1989-L1991) in `RpcProgramNfs3.fsinfo(XDR, SecurityHandler, SocketAddress)`. The given line is not an if statement. It is the read `int wtmax = config.getInt(NfsConfigKeys.DFS_NFS_MAX_WRITE_TRANSFER_SIZE_KEY, ...)`, and the value goes only into the FSINFO reply (`RpcProgramNfs3.java:2006-2007`). No if statement anywhere in the gateway compares a WRITE against `nfs.wtmax`; see A3. Name parts: constraint `nfs.wtmax`, function `fsinfo`, operand `wtmax`. |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `negative`. The NFS gateway only advertises `nfs.wtmax` to clients in the FSINFO reply. It never checks or truncates a WRITE against it, so the memory used per WRITE depends on the size the client sends, not on `nfs.wtmax`. |
| Ground | `nfs.wtmax` is read in one place, `fsinfo()` (`RpcProgramNfs3.java:1989-1991`), and its only use is the FSINFO3 reply fields `wtmax`/`wtpref` (`RpcProgramNfs3.java:2006-2007`). The WRITE path does not consult it. The TCP frame decoder accepts any fragment length up to 2^31-1 (`RpcUtil.java:84-96`, `XDR.java:267-271`). The dispatcher copies the whole record into a `byte[]` (`RpcProgramNfs3.java:2165-2167`). `WRITE3Request.deserialize` allocates `new byte[size]` for whatever opaque length is on the wire (`WRITE3Request.java:41`, `XDR.java:138-141`). `write()` rejects only `data.length < count` (`RpcProgramNfs3.java:861`), and the whole request is cached and written (`OpenFileCtx.java:564-577`, `1140`). The cap holds only when the client chooses to obey FSINFO, as the Linux kernel client does. |

## A. Constraint trace

**A1. The constraint.**
- Name: `nfs.wtmax`. Its deprecated alias is `dfs.nfs.wtmax`, mapped by `NfsConfiguration.java:68-69`.
- Kind: configuration key.
- Declaration: [`NfsConfigKeys.java:36-37`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L36-L37), as `DFS_NFS_MAX_WRITE_TRANSFER_SIZE_KEY = "nfs.wtmax"` with `DFS_NFS_MAX_WRITE_TRANSFER_SIZE_DEFAULT = 1024 * 1024`.
- Documented default: `hdfs-default.xml:2301-2309`, which gives `1048576` and describes it as "the maximum size in bytes of a WRITE request supported by the NFS gateway".
- Unit: bytes.
- Default: 1 MiB (1048576). The Java constant and the XML value are equal, so neither overrides the other.
- How to set it: `hdfs-site.xml` on the NFS gateway host. The gateway reads it from its `NfsConfiguration`, which is loaded when the gateway starts. The `getInt` call is repeated on every FSINFO, but on that same in-memory config object. A change therefore needs a gateway restart (`hdfs --daemon stop nfs3; hdfs --daemon start nfs3`), and clients must remount to fetch FSINFO again. There is no reconfig or refresh path.
- Reader: the NFS gateway process (`org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`), and only in `fsinfo()`.
- Related keys, which are not part of this constraint: `nfs.rtmax` (`NfsConfigKeys.java:34-35`) and `nfs.dtmax` (`:38-39`).

**A2. What it caps.**
- Intended resource: the size of one NFSv3 WRITE request's payload. That size determines how much gateway memory each WRITE uses: the Netty cumulation buffer, the `byte[]` record copy, the `byte[]` opaque data held in `WriteCtx` until it is written to HDFS, and the non-sequential write cache.
- Quantity that would be compared: the WRITE3 `count` and opaque data length (`request.getCount()`, `data.length`, `RpcProgramNfs3.java:858-860`).
- In this tree no code compares either value to `nfs.wtmax`. The key is advertised to clients and does not enforce anything.

**A3. Mechanism.**
1. **Where the value is read (the given line).** [`RpcProgramNfs3.java:1989-1991`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1989-L1991) reads `nfs.wtmax` into the local `wtmax`. `RpcProgramNfs3.java:2006-2007` returns it as both `wtmax` and `wtpref` (with `wtmult=1`) in `FSINFO3Response`. The gateway does not store it anywhere else.
   - The `FSINFO3Response.java:44-50` javadoc copies RFC 1813: "Any WRITE with a count greater than wtmax will result in a short write of at most wtmax bytes." The gateway does not implement this short write.
2. **How a WRITE is received.**
   - The TCP pipeline is `RpcFrameDecoder`, then the message parser, then `RpcProgramNfs3` (`SimpleTcpServer.java:77-80`).
   - `RpcFrameDecoder.decode` reads the 4-byte record mark. `XDR.fragmentSize` keeps the low 31 bits, so the maximum is 2^31-1 (`XDR.java:267-271`). The decoder waits until that many bytes are buffered and has no maximum frame length (`RpcUtil.java:78-96`). Netty's `ByteToMessageDecoder` therefore accumulates the whole fragment, in a pooled direct buffer by default.
   - `RpcProgramNfs3.handleInternal` copies the RPC body into a new `byte[readableBytes]` (`RpcProgramNfs3.java:2165-2167`) and dispatches WRITE to `write()` (`:2238-2240`).
3. **Deserialization.**
   - `WRITE3Request.deserialize` reads `count`, then calls `xdr.readFixedOpaque(xdr.readInt())` (`WRITE3Request.java:39-41`).
   - `readFixedOpaque` allocates `new byte[size]` with no bound (`XDR.java:138-141`).
   - This makes a third copy of the payload on the heap.
4. **Checks in `write()`.**
   - The only size check is `if (data.length < count)`, which returns `NFS3ERR_INVAL` (`RpcProgramNfs3.java:861-864`). It is repeated in `WriteManager.handleWrite`, `WriteManager.java:124-130`.
   - There is no upper bound. Requests with `count > nfs.wtmax` pass.
5. **Caching and write-back.**
   - `OpenFileCtx.addWritesToCache` wraps the request's `ByteBuffer` in a `WriteCtx` and puts it in `pendingWrites` (`OpenFileCtx.java:564-577`).
   - A sequential write is written by `doSingleWrite`, using `writeCtx.writeData(fos)` (`:1140`), followed by `hsync(UPDATE_LENGTH)` for FILE_SYNC (`:1170-1177`).
   - The reply carries the full `count`. The `WRITE3Response` is built with `count` (`OpenFileCtx.java:674-675` for unstable non-sequential writes, `:1192-1193` in the write-back path), not a value truncated to `wtmax`.
   - A non-sequential write adds `count` to `nonSequentialWriteInMemory` (`:572`). When that total reaches the hard-coded `DUMP_WRITE_WATER_MARK = 1 MiB` (`OpenFileCtx.java:73`, `:278-296`), the data is dumped to `nfs.dump.dir`. One large out-of-order WRITE is therefore held whole in memory first and then spilled to local disk.
6. **What happens when the limit is reached.** Nothing happens on the gateway, because no branch tests `wtmax`. The only party that can apply the limit is the client:
   - A compliant client sets its write size to at most the advertised `wtmax`.
   - The Linux kernel client takes `min(mount wsize, FSINFO wtmax)` and also applies its own 1 MiB `NFS_MAX_FILE_IO_SIZE`.
   - A non-compliant or custom client (for example one built with Hadoop's own `oncrpc` classes, like `TestOutOfOrderWrite`) can send arbitrarily large WRITEs, and the gateway accepts them.
7. **Paths that bypass or overshoot the limit.** Every WRITE path bypasses it. Per WRITE of N bytes, the gateway holds about N in Netty direct memory and 2N on the heap (the record `byte[]` and the opaque `byte[]`; the first becomes garbage after deserialization). It keeps N until the data reaches the DFS output stream.
8. **Side finding: `nfs.rtmax` does bind on the gateway.**
   - READ allocates `byte[Math.min(rtmax, count)]` (`RpcProgramNfs3.java:779-782`). The READ buffer is therefore capped by `nfs.rtmax`.
   - However, a READ with `count > rtmax` then calls `fis.read(offset, readbuffer, 0, count)` (`:797`). `FSInputStream.validatePositionedReadArgs` (`FSInputStream.java:109-114`) throws an unchecked `IndexOutOfBoundsException` instead of returning a short read.
   - This READ path is used below only as a positive control for the instruments.

**A4. Other consumers of gateway memory and disk.**
- Netty cumulation and pooled direct arenas, which Netty manages itself (`netty4.version` 4.1.118.Final, `hadoop-project/pom.xml:145`).
- `nfs.rtmax` READ buffers and `nfs.dtmax` READDIR replies.
- The non-sequential write cache, bounded per file only by the hard-coded 1 MiB dump watermark (`OpenFileCtx.java:73`).
- Dump files in `nfs.dump.dir` (default `/tmp/.hdfs-nfs`, `NfsConfigKeys.java:31-32`) on local disk.
- `nfs.max.open.files` (`NfsConfigKeys.java:41-42`, default 256) open `OpenFileCtx` contexts, each with an `HdfsDataOutputStream` and DFSClient packet buffers.
- The DFSClient cache, and the per-connection request pipelining a client chooses (for example Linux `sunrpc.tcp_max_slot_table_entries`). That pipelining multiplies the per-WRITE size.

**A5. Evidence beyond the source.**
- RFC 1813, NFSv3 FSINFO3resok (`wtmax`, and the short-write sentence). The text appears verbatim in `FSINFO3Response.java:44-50`; the RFC was not fetched separately. https://www.rfc-editor.org/rfc/rfc1813
- HDFS-6080 "Improve NFS gateway performance by making rtmax and wtmax configurable" (CHANGELOG 2.4.0, `hadoop-common/src/site/markdown/release/2.4.0/CHANGELOG.2.4.0.md:91`). Its stated purpose is performance, not memory protection. https://issues.apache.org/jira/browse/HDFS-6080
- HDFS-8340 "Fix NFS documentation of nfs.wtmax" (`CHANGELOG.2.8.0.md:1036`). https://issues.apache.org/jira/browse/HDFS-8340
- `HdfsNfsGateway.md:282` says the gateway "supports 1MB as the maximum transfer size" and that users should update `nfs.rtmax`/`nfs.wtmax` together with the mount `rsize`/`wsize`. This means the key is meant to be used together with the client's mount options.
- The Linux client's use of FSINFO `wtmax` (`fs/nfs/client.c`, `nfs_server_set_fsinfo`) comes from prior knowledge and was not fetched in this session. B3 checks it directly by reading `/proc/mounts`.
- Existing test `TestRpcProgramNfs3.testFsinfo` (`TestRpcProgramNfs3.java:700-722`) checks only the access status, not the `wtmax` value or any enforcement.

## B. Verification solution

**B1. Claim under test.** The NFS gateway does not enforce `nfs.wtmax`. A WRITE3 whose `count` and payload are far larger than `nfs.wtmax` is accepted whole: the reply is `NFS3_OK` with `count = N` and the HDFS file grows by N. The gateway's memory for that request scales with N, not with `nfs.wtmax`. Any per-WRITE bound seen with a kernel NFS client comes from the client honouring the FSINFO value.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.3+.
- Copy the tree to local disk: `rsync -a ~/hadoop-3.4.2/ /mydata/<run>/hadoop-src/`. Work only in that copy.
- Build the dependencies once: `cd /mydata/<run>/hadoop-src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test file (in the copy only): `hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestWtmaxNotEnforced.java`. It is in package `org.apache.hadoop.hdfs.nfs.nfs3` so it can call the package-private `write(...)`, `read(...)` and `fsinfo(...)` overloads and `RpcProgramNfs3.metrics`.
- Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestWtmaxNotEnforced -DargLine="-Xmx3g"`.
- Point the MiniDFSCluster base dir at local disk: `-Dtest.build.data=/mydata/<run>/unit-data`, which `MiniDFSCluster` uses through `GenericTestUtils`.

**B2b. Knobs.**
- `nfs.wtmax` ∈ {65536 (64 KiB), 1048576 (default)}. Set it with `config.setInt("nfs.wtmax", v)` before `new Nfs3(config)`, as one parameterised class run per value, or two `@BeforeClass` setups in two test classes.
- WRITE size N ∈ {32 KiB (below both values), 2 MiB (above both), 64 MiB, 256 MiB}. The 64 MiB and 256 MiB sizes are 1024× and 4096× the 64 KiB value, so any enforcement would be obvious, and 256 MiB stays well within a 3 GiB test heap even with 3 copies.
- Positive control knob: `nfs.rtmax` ∈ {65536, 268435456}, with READ `count` = 64 MiB.

**B2c. Workload.** Base it on `TestRpcProgramNfs3.setup()` (`TestRpcProgramNfs3.java:124-166`): a MiniDFSCluster with 1 DN, proxyuser `*` for the current user, `dfs.nfs.exports.allowed.hosts = "* rw"`, ephemeral NFS ports, `nfs.startServiceInternal(false)`, and a Mockito `SecurityHandler` returning `user.name`. Steps per N:
1. Create an empty file `/tmp/w-N` with `DFSTestUtil.createFile(hdfs, path, 0, (short)1, 0)`. Get `fileId` from `nn.getRpcServer().getFileInfo(path).getFileId()`. Build `handle = new FileHandle(fileId, Nfs3Utils.getNamenodeId(config))`.
2. Build `new WRITE3Request(handle, 0, N, WriteStableHow.FILE_SYNC, ByteBuffer.wrap(new byte[N]))` and serialize it into `new XDR(N + 4096)`. Take `xdrIn = xdr.asReadOnlyWrap()`.
3. Create a Mockito `io.netty.channel.Channel` mock and capture `writeAndFlush(Object)` with an `ArgumentCaptor<ByteBuf>`.
4. Read thread-allocated bytes `a0 = ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())`. Call `nfsd.write(xdrIn, channelMock, 1, securityHandler, new InetSocketAddress("localhost", 1234))`. Read `a1` the same way.
5. Wait up to 120 s until `hdfs.getFileStatus(path).getLen() == N` (FILE_SYNC uses `hsync(UPDATE_LENGTH)`, `OpenFileCtx.java:1177`) and the captor has one value.
6. Parse the captured reply:
   - Copy the ByteBuf to a `byte[]` and skip the 4-byte record mark.
   - `XDR r = new XDR(bytes)`, then `RpcReply.read(r)`, then `WRITE3Response w = WRITE3Response.deserialize(r)`.
   - Record `w.getStatus()` and `w.getCount()`.
7. Read `RpcProgramNfs3.metrics.bytesWritten.value()` before and after.
8. Call `nfsd.fsinfo(...)` on `handle`. Read the private field `wtmax` of the returned `FSINFO3Response` by reflection (`Field f = FSINFO3Response.class.getDeclaredField("wtmax"); f.setAccessible(true)`).

Arithmetic: with `wtmax = 65536` and N = 256 MiB, the request is 4096× the advertised limit. A short write as RFC 1813 describes would give `w.getCount() == 65536` and file length 65536.

Positive control (READ, same instruments):
- Write a 64 MiB file through `hdfs`.
- Call `nfsd.read(xdrRead, securityHandler, addr)` with `new READ3Request(handle, 0, 64 MiB)`, measuring thread-allocated bytes around it.
- Catch any `IndexOutOfBoundsException` (A3 point 8) and record it.

**B2d. Observables and instruments.**
1. Advertised `wtmax` from the FSINFO reply, by reflection.
2. `WRITE3Response` status and `count` from the captured channel write.
3. HDFS file length, from `getFileStatus`.
4. `bytesWritten` metric delta.
5. Allocation on the calling thread during `nfsd.write`, from `ThreadMXBean.getThreadAllocatedBytes`. This covers deserialization (`readFixedOpaque`); the write-back happens on the async data service thread and is not counted.
6. For READ: allocation during `nfsd.read`, and whether an exception is thrown.

What is not observable in this tier:
- The Netty cumulation buffer and the `handleInternal` record copy, because `write()` is called directly, below the pipeline. B3 covers these.
- Peak heap of the async writer. Covered in B3.

**B2e. Procedure.**
1. Copy the tree and build (B2a).
2. Add `TestWtmaxNotEnforced` with two methods, `writeBeyondWtmax` and `readBeyondRtmaxControl`. The parameters are read from system properties `-Dwtmax=…`, `-Drtmax=…`, `-DsizesMiB=0.03125,2,64,256`.
3. Run once per knob value:
   - `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestWtmaxNotEnforced -Dwtmax=65536 -Drtmax=65536 -DargLine="-Xmx3g -Dtest.build.data=/mydata/<run>/unit-data"`
   - Then the same with `-Dwtmax=1048576 -Drtmax=268435456`.
4. The test logs one line per N: `wtmaxAdvertised, N, status, replyCount, hdfsLen, bytesWrittenDelta, allocBytes`. It also logs READ rows: `rtmax, readCount, allocBytes, exception`.
5. Copy `target/surefire-reports/*TestWtmaxNotEnforced*` to the run directory.

**B2f. Predictions (stated before any run).**
- FSINFO reports `wtmax` = the knob (65536 or 1048576).
- For every N and both knob values:
  - `status == NFS3_OK (0)`.
  - `replyCount == N`.
  - `hdfsLen == N`.
  - `bytesWrittenDelta == N`.
  - `allocBytes ≥ N`, roughly N plus a few KiB.
- Results for N = 256 MiB are identical under `wtmax=65536` and `wtmax=1048576`: `replyCount` 268435456 and `allocBytes` ≥ 268435456 in both.
- Positive control:
  - With `rtmax=65536` and READ count 64 MiB, `allocBytes` < 1 MiB and an `IndexOutOfBoundsException` is thrown, because the buffer is capped at rtmax.
  - With `rtmax=268435456`, `allocBytes` ≥ 64 MiB and the READ returns 64 MiB.

The claim is wrong if, under `wtmax=65536`, any of these holds for N ≥ 2 MiB:
- `replyCount ≤ 65536`;
- the status is an error such as `NFS3ERR_INVAL` or `NFS3ERR_FBIG`;
- `hdfsLen ≤ 65536`;
- `allocBytes` is bounded near 64 KiB.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `replyCount == N`, `hdfsLen == N`, `allocBytes ≥ N` for N ≫ wtmax, same under both knob values; READ alloc follows rtmax | Claim confirmed: usage is flat in `nfs.wtmax` while the positive control moves. `wtmax` is advisory only. |
| `replyCount` or `hdfsLen` equals `wtmax`, or `allocBytes` ≈ wtmax, when N > wtmax | Claim refuted: usage follows the knob, so some enforcement exists that the trace missed. Re-trace before filing. |
| Error status for N > wtmax but OK for N ≤ wtmax | Claim refuted: the gateway rejects over-size WRITEs (it caps by rejecting). |
| WRITE fails or hangs for every N, including 32 KiB | Not confirmed: the harness is broken (permissions, proxyuser, handle). Fix and rerun. |
| READ alloc does not move between rtmax=64 KiB and 256 MiB | Not confirmed: the allocation instrument is not working, so the WRITE `allocBytes` readings cannot be trusted. |
| `allocBytes` < N on the calling thread but `hdfsLen == N` | The accepted size is still unenforced (claim stands). The instrument missed the allocation, for example because of a TLAB accounting quirk. Rely on the reply and length readings. |

**B2h. Controls.**
- N = 32 KiB (below both knob values) gives the baseline that the harness works.
- Two `wtmax` values with the same N separate "follows the knob" from "follows the request".
- The READ/rtmax control shows that a gateway-side transfer cap does move the same allocation instrument.
- FSINFO reflection confirms the knob actually reached the gateway's config.
- Fresh file per N, so no overlap or append trimming (`OpenFileCtx.java:527-556`) affects counts.

### B3. Cluster tier

**B3a. Environment and build.**
- Host: one Linux host, pseudo-distributed, with sudo for the portmapper (port 111) and for `mount`.
- Build on local disk: `cd /mydata/<run>/hadoop-src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`. Unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`.
- Daemons: NameNode, one DataNode, Hadoop `portmap` (root), `nfs3` gateway (run as the HDFS user, who is also the superuser).
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`
  - `hadoop.tmp.dir=/mydata/<run>/tmp`
  - `hadoop.proxyuser.<user>.hosts=*`
  - `hadoop.proxyuser.<user>.groups=*`
- `hdfs-site.xml`:
  - `dfs.replication=1`
  - `dfs.namenode.name.dir=/mydata/<run>/nn`
  - `dfs.datanode.data.dir=/mydata/<run>/dn`
  - `nfs.exports.allowed.hosts=* rw`
  - `nfs.dump.dir=/mydata/<run>/nfsdump`
  - `nfs.wtmax=<knob>`
  - `dfs.webhdfs.enabled=true` (the default)
- `hadoop-env.sh`:
  - `export HADOOP_LOG_DIR=/mydata/<run>/logs`
  - `export HADOOP_PID_DIR=/mydata/<run>/pids`
  - `export HDFS_NFS3_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary -XX:+PrintGCDetails -XX:+PrintGCTimeStamps -Xloggc:/mydata/<run>/logs/nfs3-gc.log"`
- `log4j.properties`: add `log4j.logger.org.apache.hadoop.hdfs.nfs.nfs3.RpcProgramNfs3=DEBUG`. This prints "NFS WRITE … length: <count>" per request (`RpcProgramNfs3.java:868-873`).
- Disk: at least 6 GiB free on `/mydata`.
- Before starting, stop any system NFS server and rpcbind on the host (`sudo systemctl stop nfs-server rpcbind rpcbind.socket`) and restore them in cleanup.
- Raw client `WtmaxProbe.java`. Compile it with `javac -cp "$(/mydata/<run>/hadoop/bin/hadoop classpath)"` and run it with the same classpath and `HADOOP_CONF_DIR`. Arguments: `host port fileId N uid gid stable(FILE_SYNC)`. It does the following:
  - Builds `FileHandle(fileId, Nfs3Utils.getNamenodeId(new NfsConfiguration()))`.
  - Builds `CredentialsSys` with `setUID(uid)` and `setGID(gid)`.
  - Opens `java.net.Socket(host, 2049)` with `setSoTimeout(600000)`.
  - Sends FSINFO, then WRITE. Each call is `RpcCall.getInstance(xid, Nfs3Constant.PROGRAM, Nfs3Constant.VERSION, NFSPROC3.X.getValue(), cred, new VerifierNone()).write(xdr)` followed by `req.serialize(xdr)`. It sends `int(0x80000000 | len)` then `xdr.getBytes()` (one last fragment).
  - Reads `int mark`, then `len = mark & 0x7fffffff` bytes. Parses `RpcReply.read`, then `FSINFO3Response.deserialize` (reflect `wtmax`) or `WRITE3Response.deserialize`.
  - Prints `advertisedWtmax, N, status, replyCount, elapsedMs`.

  This follows the pattern of `TestOutOfOrderWrite.java:62-85`, but uses AUTH_SYS instead of AUTH_NONE, because `handleInternal` rejects other flavours (`RpcProgramNfs3.java:2174-2190`).

**B3b. Knobs.**
- `nfs.wtmax` ∈ {65536, 1048576} in `hdfs-site.xml`. A change requires a gateway restart: `hdfs --daemon stop nfs3; hdfs --daemon start nfs3`. The NN and DN keep running.
- Raw WRITE size N ∈ {32 KiB, 2 MiB, 64 MiB, 256 MiB, 512 MiB}. 512 MiB uses about 1 GiB of heap (two `byte[]`) plus up to about 1 GiB of direct memory, which fits in the 2 GiB/2 GiB settings.
- For the positive control only, the kernel-mount `wsize=1048576`.

**B3c. Workload.**
1. `hdfs dfs -mkdir -p /probe`. For each N, `hdfs dfs -touchz /probe/w-N`. Get fileId with `curl -s "http://localhost:9870/webhdfs/v1/probe/w-N?op=GETFILESTATUS" | python3 -c 'import sys,json;print(json.load(sys.stdin)["FileStatus"]["fileId"])'`.
2. Run `java -cp ... WtmaxProbe localhost 2049 <fileId> <N> $(id -u) $(id -g)` once per N, sequentially. Allow about 30 s of quiet between sizes so the heap returns to baseline.
3. Positive control (compliant client):
   - `sudo mkdir -p /mnt/s4nfs && sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync,wsize=1048576 localhost:/ /mnt/s4nfs`.
   - `dd if=/dev/zero of=/mnt/s4nfs/probe/k-64m bs=1M count=64 conv=fsync`.
   - `sudo umount /mnt/s4nfs`.

   This is the same 64 MiB of data, sent by a client that honours FSINFO.

Duration: about 10 min per knob value.

**B3d. Observables and instruments.**
1. Probe output: advertised `wtmax`, WRITE status, and `replyCount`.
2. `hdfs dfs -stat %b /probe/w-N` gives the stored bytes. `du -sb /mydata/<run>/dn` before and after gives the actual disk.
3. Gateway heap: `jstat -gc <nfs3-pid> 100 > jstat-<knob>-<N>.txt` during each probe, with the peak `OU+EU` minus the pre-probe baseline taken from it. Also the GC log.
4. Gateway process memory: `VmHWM`/`VmRSS` from `/proc/<pid>/status`, sampled every 200 ms by a `while sleep 0.2` loop. Also `jcmd <pid> VM.native_memory summary` before and after the largest N, for Internal/Other, where Netty's direct arenas appear.
5. `curl -s 'http://localhost:50079/jmx?qry=Hadoop:service=Nfs3,*'` gives `BytesWritten` before and after.
6. Per-request size from the gateway DEBUG log: `grep 'NFS WRITE fileHandle' $HADOOP_LOG_DIR/*nfs3*.log | sed 's/.*length: \([0-9]*\).*/\1/' | sort -n | tail -1`.
7. For the kernel mount, the negotiated wsize: `grep s4nfs /proc/mounts`.

What is not observable: the exact split between the Netty cumulation and the two heap copies at any instant. It can be bounded only by heap from jstat plus the RSS/NMT increase.

**B3e. Procedure.**
1. Build and unpack (B3a). Write the configs with `nfs.wtmax=65536`.
2. `hdfs namenode -format -nonInteractive`, `start-dfs.sh` (NN and DN only), `sudo -E hdfs --daemon start portmap`, `hdfs --daemon start nfs3`. Check with `rpcinfo -p localhost` (100003 v3 tcp 2049) and `jps`.
3. Record the baseline: `jstat -gc` (one sample), `VmRSS`, NMT summary, and `BytesWritten`.
4. For each N in ascending order:
   1. Start the jstat and `/proc` samplers.
   2. Run the probe.
   3. Stop the samplers.
   4. Record `hdfs dfs -stat %b`, `BytesWritten`, and the max DEBUG `length`.
5. Positive control: mount, dd, `grep /proc/mounts`, record the max DEBUG `length` and the heap peak for the dd, then umount.
6. Set `nfs.wtmax=1048576` and restart only nfs3: `hdfs --daemon stop nfs3; hdfs --daemon start nfs3`. Repeat steps 3-5.
7. Cleanup (B4).

**B3f. Predictions (stated before any run).**
- Probe FSINFO prints `wtmax=65536`, then `1048576`, matching the config.
- For every N and both knob values:
  - `status=0`, `replyCount=N`, `hdfs dfs -stat %b = N`.
  - DN `du` grows by about N (plus metadata of about N/128).
  - `BytesWritten` grows by N.
  - The DEBUG max `length` equals N.
- Gateway heap peak above baseline is at least N, and roughly 1.5-2N, for N ≥ 64 MiB. For example, for 256 MiB the peak is ≥ 256 MiB and expected to be around 512 MiB.
- RSS/NMT rises by an additional amount of about N or more (Netty direct cumulation).
- These values do not change between `wtmax=65536` and `wtmax=1048576`.
- Positive control (kernel mount):
  - `/proc/mounts` shows `wsize=65536` under `nfs.wtmax=65536` and `wsize=1048576` under `nfs.wtmax=1048576`.
  - The DEBUG max `length` is ≤ that wsize.
  - The gateway heap peak for the 64 MiB dd stays in the low tens of MiB, far below the raw-client 64 MiB probe.

The claim is wrong if a raw WRITE larger than `nfs.wtmax` is rejected, truncated (`replyCount` or stored bytes ≤ wtmax), or the connection is reset by the gateway, while N ≤ wtmax succeeds.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Raw WRITE of N ≫ wtmax: OK, `replyCount = N`, N bytes on disk, heap peak ≥ N, identical under both knob values; kernel-mount wsize and DEBUG lengths follow `nfs.wtmax` | Claim confirmed. Gateway usage is flat in `nfs.wtmax`. Only a compliant client is bounded, and the positive control shows the knob does move per-request size when the client applies it. |
| Raw WRITE truncated to wtmax, or rejected with an error status, only when N > wtmax | Claim refuted: the gateway enforces `nfs.wtmax`. |
| Heap peak ≈ wtmax-sized for raw N ≫ wtmax, but replyCount = N | Partial: memory is bounded by some streaming the trace missed, while acceptance is not. Report it as refuting the memory part. |
| Raw probe fails for every N (auth, handle, `NFS3ERR_ACCES`, `NFS3ERR_STALE`) | Not confirmed: the harness is broken. Check uid mapping, proxyuser and `getNamenodeId` against the gateway's `fs.defaultFS`. |
| Kernel-mount wsize does not change between knob values | The positive control did not move. This does not refute the claim, but the "client honours FSINFO" part of B1 is unconfirmed. Record the kernel version. |
| Gateway OOM or connection reset at 512 MiB under both knob values | Still consistent with the claim (memory follows N, not wtmax). Record it as the over-capacity outcome. |

**B3h. Controls.**
- N = 32 KiB baseline.
- The same N under two `wtmax` values.
- The heap baseline before each N and 30 s of quiet between sizes.
- Probe FSINFO confirms the knob is live after the restart.
- The kernel-mount run is the positive control: the same gateway with the same knob, but a compliant client.
- The DN `du` check proves the bytes were really stored, not only acknowledged.
- `jps` before and after confirms no stray JVMs.

**B4. Risks and cleanup.**
- Ports 111, 2049 and 4242 conflict with system rpcbind and nfs-server. Stop them first and restart them afterwards with `sudo systemctl start rpcbind` if they were running.
- The portmap daemon needs root, and so does `mount`. Run nothing else as root.
- Large WRITEs: keep N ≤ 512 MiB with a 2 GiB heap and 2 GiB direct memory. On a host with less than 8 GiB free RAM, drop 512 MiB.
- Disk: all data stays under `/mydata/<run>`, including `nfs.dump.dir`. Never use `/tmp/.hdfs-nfs` (the default) or shared storage.
- The unit tier writes only under `/mydata/<run>/unit-data` and `target/` in the local copy.
- Cleanup steps:
  - `sudo umount /mnt/s4nfs` if it is mounted.
  - `hdfs --daemon stop nfs3`.
  - `sudo -E hdfs --daemon stop portmap`.
  - `stop-dfs.sh`.
  - Check `jps` (no Nfs3, Portmap, NameNode or DataNode left) and `sudo jps`.
  - `rpcinfo -p localhost` shows no 100003 entry.
  - Remove `/mydata/<run>/{dn,nn,tmp,nfsdump}` once the results are copied.

## C. Sources read

hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteCtx.java (grep)
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Metrics.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/WRITE3Request.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/FSINFO3Response.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/WRITE3Response.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/FileHandle.java (grep)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/SimpleTcpServer.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCall.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcReply.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcAcceptedReply.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/CredentialsSys.java
hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSInputStream.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java (read(long,byte[],int,int))
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/HdfsConfiguration.java (grep)
hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/INodeId.java (grep)
hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (nfs.* entries)
hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md
hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs (nfs3/portmap subcommands)
hadoop-common-project/hadoop-common/src/site/markdown/release/{2.4.0,2.8.0,3.0.0-alpha1}/CHANGELOG*.md (grep)
hadoop-project/pom.xml (netty version)
(Cited, not fetched: RFC 1813, HDFS-6080, HDFS-8340, Linux fs/nfs/client.c.)

## D. Stage-4 feedback

`none yet`
