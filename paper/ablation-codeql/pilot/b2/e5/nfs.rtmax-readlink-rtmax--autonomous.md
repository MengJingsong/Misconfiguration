# nfs.rtmax — verification solution  <!-- file: cases/nfs.rtmax-readlink-rtmax--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RpcProgramNfs3.java:684`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L684) — `if (rtmax < target.getBytes(StandardCharsets.UTF_8).length)` in `RpcProgramNfs3.readlink(XDR, SecurityHandler, SocketAddress)` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `negative` — the check compares `nfs.rtmax` with the byte length of a symlink target that the gateway has already fetched from the NameNode and holds (several times over) in its heap; it only decides whether one more copy goes into the READLINK reply, so gateway memory per READLINK grows with the target length, not with `nfs.rtmax`. |
| Ground | The check is after the allocation it would have to cap (`String target` at :665, the `getBytes` at :684). On rejection the reply is empty, but the gateway has already spent at least about 2× the target length in this method alone. The limit sets the largest reply the NFS gateway sends (a protocol transfer size, advertised in FSINFO at :2006). It does not bound gateway heap. In a stock deployment the operand is also tiny: HDFS symlinks cannot be created at all (`FileSystem.symlinksEnabled = false`, FileSystem.java:4628; NameNode refuses at FSNamesystem.java:2407), so the object behind the check is not memory-significant in practice. |

## A. Constraint trace

**A1. The constraint.**
- Name: `nfs.rtmax` (exact key). Deprecated alias `dfs.nfs.rtmax`, mapped by `NfsConfiguration` (NfsConfiguration.java:66-67).
- Kind: configuration key.
- Declared: [`NfsConfigKeys.java:34`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L34) (`DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY = "nfs.rtmax"`). The Java default `DFS_NFS_MAX_READ_TRANSFER_SIZE_DEFAULT = 1024 * 1024` is at NfsConfigKeys.java:35.
- `*-default.xml` entry: [`hdfs-default.xml:2292`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml#L2292), value `1048576`. It is documented as "the maximum size in bytes of a READ request supported by the NFS gateway".
- Unit: bytes (int).
- Default: 1048576 (1 MiB). The Java constant and the XML value are the same. `NfsConfiguration` is an `HdfsConfiguration`, so `hdfs-default.xml`/`hdfs-site.xml` are loaded and the XML value is what `config.getInt` returns. The constant is only the fallback.
- How to set it: `hdfs-site.xml` of the NFS gateway host (HdfsNfsGateway.md:282), or `-D` / `conf.setInt` on the `NfsConfiguration` passed to `Nfs3`.
- Restart: it is read on every call from the gateway's `config` field (RpcProgramNfs3.java:682-683; the field is set at :182). There is no reconfiguration hook for the gateway, so in a deployment a change needs a gateway restart. In-JVM, changing the same `NfsConfiguration` object takes effect on the next call, because `RpcProgramNfs3` keeps the reference (:182), not a copy.
- Reader: the HDFS NFS3 gateway process (`hdfs nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`). The other reads of the same key are READ (:779-781) and FSINFO (:1986-1988, :2006).

**A2. What it caps.**
- Resource nominally at stake: the NFS gateway heap that holds the READLINK reply.
- Quantity compared: `target.getBytes(UTF_8).length`, the UTF-8 byte length of the symlink target string that the gateway got from the NameNode (`dfsClient.getLinkTarget`, :665).
- What it actually bounds: only the size of the reply payload, i.e. the `path` byte array copied into `READLINK3Response` and its XDR serialization. It does not bound the gateway allocations that come before the check.

**A3. Mechanism.**
1. `handleInternal` dispatches READLINK to `readlink(xdr, info)` (RpcProgramNfs3.java:2230-2231).
2. `readlink` checks export access (:636), deserializes the file handle (:644), and gets a per-user `DFSClient` (:656-657).
3. `String target = dfsClient.getLinkTarget(fileIdPath)` (:665). This is a NameNode RPC: DFSClient.java:1392-1395 → ClientNamenodeProtocolTranslatorPB.java:904-908 (`rsp.getTargetPath()`). On the NameNode it is NameNodeRpcServer.java:1584. The whole target is now in gateway heap: the IPC response buffer, the protobuf field, and the decoded `String` (a `char[]` of 2·L bytes on JDK 8 for an ASCII target of L bytes).
4. `Nfs3Utils.getFileAttr` (:667) and type checks (:669-681).
5. `rtmax` is read from config (:682-683).
6. **The check:** [`if (rtmax < target.getBytes(StandardCharsets.UTF_8).length)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L684). Evaluating it allocates a fresh L-byte array.
   - **Limit exceeded** (L > rtmax): it logs at ERROR (:685-686). The log argument `target.getBytes(...).length` is evaluated eagerly, so that is another L-byte allocation. It returns `READLINK3Response(NFS3ERR_IO, postOpAttr, new byte[0])` (:687-688). The serialized reply carries no path, because `READLINK3Response.serialize` writes `path` only when status is OK (READLINK3Response.java:73-75).
   - **Within limit** (L ≤ rtmax): it returns `new READLINK3Response(NFS3_OK, postOpAttr, target.getBytes(UTF_8))` (:691-692). That is one L-byte `getBytes`, plus the constructor's defensive copy (another L bytes, READLINK3Response.java:44-45).
7. `handleInternal` serializes into `XDR out = new XDR()` (:2168, :2295). The capacity starts at 256 bytes (XDR.java:43). `ensureFreeSpace` grows it in one step to the smallest 256·2^k that fits (XDR.java:204-219), so the accept path allocates one more buffer P(L) of between L and 2L+. The reply is wrapped without a copy (:2296-2297) and written (:2303).

Overshoot and bypass:
- Everything in steps 3 and 6 is allocated before or during the check, whatever the outcome.
- Nothing bounds L on the way in. `FSDirSymlinkOp.createSymlinkInt` validates only the link name and that the target is non-empty and not reserved (FSDirSymlinkOp.java:42-48), with no length check. The practical ceiling is the IPC frame limits: `ipc.maximum.data.length` on the NameNode for the create request, and `ipc.maximum.response.length` on the gateway's client for the reply, both 128 MiB by default (CommonConfigurationKeys.java:82-91).
- In a stock deployment symlinks cannot be created at all: `FileSystem.symlinksEnabled` is a hard-coded `false` (FileSystem.java:4627-4628, "temporarily disabled - see HADOOP-10020 and HADOOP-10052"), `FSNamesystem.createSymlink` throws (FSNamesystem.java:2407-2408), and edit-log replay of `OP_SYMLINK` fails (FSEditLogLoader.java:718-719). Only test code turns them on: `MiniDFSCluster` calls `FileSystem.enableSymlinks()` (MiniDFSCluster.java:920).

**A4. Other consumers.**
- The NameNode stores the target as a byte array in `INodeSymlink` (FSDirSymlinkOp.java:59-60) and writes it to the edit log (local disk). Neither is governed by `nfs.rtmax`.
- The gateway's DFSClient IPC receive buffer and the protobuf/String decode of the target: steps 3 and 6 above.
- The same key in READ: `buffSize = Math.min(rtmax, count)`; `byte[] readbuffer = new byte[buffSize]` (:779-782). This one does bound a per-request buffer. Note that `fis.read(offset, readbuffer, 0, count)` (:796) passes `count`, not `buffSize`. When count > rtmax, `DFSInputStream.read` fails in `validatePositionedReadArgs` with `IndexOutOfBoundsException` (DFSInputStream.java:1456-1458, FSInputStream.java:109-114), not a short read. So for READ the cap binds by failing the request.
- FSINFO advertises rtmax to clients (:2006). Clients normally size their own READ requests from it; that is the protocol role of the key (HDFS-6080, HdfsNfsGateway.md:282).
- Gateway heap is otherwise shared by the write path (`WriteManager`, `OpenFileCtx`, governed by other keys), the DFSClient cache, and the Netty buffers.

**A5. Evidence beyond the source.**
- HDFS-6080, "Improve NFS gateway performance by making rtmax and wtmax configurable": listed in hadoop-common-project/hadoop-common/src/site/markdown/release/2.4.0/CHANGELOG.2.4.0.md:91, https://issues.apache.org/jira/browse/HDFS-6080. Only the changelog title was read; the JIRA page was not fetched.
- HdfsNfsGateway.md:282 says rtmax/wtmax are transfer sizes to match the mount's rsize/wsize.
- HADOOP-10020 / HADOOP-10052 (symlinks disabled) are cited in a code comment at FileSystem.java:4627; the JIRA pages were not fetched.
- Existing test: `TestRpcProgramNfs3#testReadlink` (TestRpcProgramNfs3.java:284-318) creates a symlink through NFS SYMLINK on a MiniDFSCluster and reads it back. It is the model for the unit tier.

## B. Verification solution

**B1. Claim under test.** Gateway memory spent on a READLINK does not follow `nfs.rtmax`, in either of two senses:
- For a fixed target length L, allocation is the same for every rtmax < L, and it jumps to a higher value (it does not fall to about rtmax) once rtmax ≥ L.
- For a fixed rtmax, allocation keeps growing linearly with L far past rtmax (≥ 2·L of allocation inside `readlink` even when the request is rejected).

The one thing `nfs.rtmax` does cap is the size of the reply on the wire: about 120 + align4(L) bytes when accepted, about 116 bytes when rejected.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.3+.
- Copy the tree to local disk: `rsync -a ~/hadoop-3.4.2/ $W/src/`, where `$W` is a local scratch directory such as `/mydata/<user>/rtmax`. Do not build in the shared copy.
- Build: `cd $W/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test file: `$W/src/hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestReadlinkRtmax.java`. It must be in package `org.apache.hadoop.hdfs.nfs.nfs3`, because the 3-argument `readlink`/`read` overloads are package-private `@VisibleForTesting`.
- The JVM uses the inherited surefire argLine `-Xmx2048m` (hadoop-project/pom.xml:187). That is enough for L ≤ 32 MiB.

**B2b. Knobs.** `nfs.rtmax` is set with `config.setInt(NfsConfigKeys.DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY, v)` on the same `NfsConfiguration` passed to `new Nfs3(config)`. It is read per call, so no restart is needed. The second knob is the target length L. Use ASCII `'a'` so that UTF-8 bytes = chars.
- **Series R** (vary rtmax, L fixed at 8,388,608 = 8 MiB): rtmax ∈ {65,536; 1,048,576 (default); 8,388,607 (L−1, last rejecting value); 8,388,608 (=L, first accepting value, since the check is strict `<`); 16,777,216}.
- **Series L** (vary L, rtmax fixed at 1,048,576): L ∈ {524,288; 1,048,576; 1,048,577; 4,194,304; 16,777,216; 33,554,432}.

**B2c. Workload.**
- Setup as in `TestRpcProgramNfs3.setup()` (TestRpcProgramNfs3.java:124-167): a MiniDFSCluster with 1 DataNode (symlinks are enabled by MiniDFSCluster.java:920), proxy-user settings for the current user, ephemeral NFS ports, `nfs.exports.allowed.hosts = "* rw"`, then `nfs.startServiceInternal(false)`. Use a Mockito `SecurityHandler` returning the current user.
- For each L: `hdfs.getClient().createSymlink(<'a' × L>, "/rl/link-" + L, true)`. Then `fileId = nn.getRpcServer().getFileLinkInfo("/rl/link-" + L).getFileId()` and `handle = new FileHandle(fileId, Nfs3Utils.getNamenodeId(config))`.
- Serialize a `READLINK3Request(handle)` and call `nfsd.readlink(xdr.asReadOnlyWrap(), securityHandler, new InetSocketAddress("localhost", 1234))`.
- Call it 1 time to warm up and 5 measured times per point.
- Arithmetic: the boundary is reached exactly at L = rtmax. Series R straddles it at 8 MiB. Series L passes it by up to 32× (32 MiB vs 1 MiB).

**B2d. Observables and instruments.**
- (a) **Status and payload.** The response `getStatus()` (NFS3_OK=0 or NFS3ERR_IO=5). Then serialize `response.serialize(new XDR(), 1, new VerifierNone())` and record `reply.size()` (bytes written, XDR.java:101) and the capacity of the buffer: `reply.asReadOnlyWrap().buffer().capacity()`, or log P(L) computed by the 256·2^k rule.
- (b) **Allocation by the calling thread** during `readlink`, and separately during `serialize`: `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())` before and after. Take the median of the 5 runs. This counts every allocation by the handler thread, which is the thread that runs `readlink` in the real gateway too.
- (c) **Allocation by all JVM threads** over the same window: the sum of `getThreadAllocatedBytes(long[] allIds)`. This includes the IPC client connection thread that receives the NameNode reply, and NameNode handler threads. It is secondary.
- Not observable directly: which array belongs to which step. Instead, compare against the predicted multiples of L. Retained heap after the call is not measured, because every one of these objects is garbage after the reply is sent; the quantity is per-request allocation and transient peak.

**B2e. Procedure.**
1. Write `TestReadlinkRtmax` with two test methods, `seriesR` and `seriesL`, implementing B2c/B2d. Each prints one line per point: `L rtmax status replySize replyCapacity allocReadlink allocSerialize allocAllThreads`.
2. Run: `cd $W/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestReadlinkRtmax -DfailIfNoTests=false`.
3. Also run the positive-control method `controlRead` (B2h).
4. Collect from `hadoop-hdfs-project/hadoop-hdfs-nfs/target/surefire-reports/*TestReadlinkRtmax-output.txt`.

**B2f. Predictions** (JDK 8; L in bytes; "alloc" excludes small fixed overhead of under 64 KiB).
- **Series R**, L = 8 MiB:
  - rtmax ∈ {64 KiB, 1 MiB, 8 MiB−1}:
    - status 5 (NFS3ERR_IO)
    - replySize ≈ 116 B
    - allocReadlink ≥ 2·L = 16 MiB (check `getBytes` + log-argument `getBytes`), plus the String decode if it happens on this thread (+2·L, so up to about 32 MiB)
    - allocSerialize < 64 KiB
    - All three rtmax values give the same numbers within 5%.
  - rtmax ∈ {8 MiB, 16 MiB}:
    - status 0
    - replySize = 120 + L ≈ 8 MiB
    - allocReadlink ≥ 3·L = 24 MiB (check + response `getBytes` + constructor copy), with the same String-decode term as the reject rows
    - allocSerialize ≈ P(L) = 16 MiB
    - Both rtmax values give the same numbers.
  - So, going from rtmax = L−1 to rtmax = L, total allocation rises by about L + P(L) ≈ 24 MiB. It never falls toward rtmax.
- **Series L**, rtmax = 1 MiB:
  - L = 512 KiB and 1 MiB: status 0, allocReadlink ≈ 3·L (+ decode), allocSerialize = P(L) = 1 MiB and 2 MiB respectively.
  - L ≥ 1 MiB + 1: status 5, allocReadlink ≈ 2·L (+ decode), and it grows linearly. At L = 32 MiB, allocReadlink ≥ 64 MiB, which is ≥ 64× rtmax.
  - allocAllThreads ≥ allocReadlink + L (the IPC receive buffer) for every L.
- **What would show the claim wrong:**
  - allocReadlink on rejecting rows stays bounded by about c·rtmax and does not grow with L (for example, it stays under 4 MiB at L = 32 MiB, rtmax = 1 MiB);
  - or, in series R, allocation tracks rtmax (differs between rtmax = 64 KiB and rtmax = 8 MiB−1).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Rejecting rows: allocReadlink ≈ 2–4·L, rising linearly with L, flat across rtmax < L; replySize ≈ 116 B | Claim confirmed: the reply is capped, gateway allocation is not |
| At rtmax = L, allocation jumps up by about L + P(L), with status 0 | Confirms the check is a gate on L (all or nothing), not a cap at rtmax |
| allocReadlink on rejecting rows stays under about c·rtmax independent of L | Claim refuted: usage follows the constraint |
| allocReadlink in series R changes with rtmax among values below L | Claim refuted: an rtmax-dependent allocation exists |
| Usage flat while the positive control (B2h) moves | Claim confirmed |
| Status 0 for L > rtmax, or status 5 for L ≤ rtmax | Limit not reached as designed (config not taking effect: check the config object identity, or the deprecated key overriding); not confirmed |
| `createSymlink` throws `UnsupportedOperationException` | Symlinks not enabled (not running under MiniDFSCluster); the workload did not happen; not confirmed |
| Control READ allocation does not move with count | Instrument broken; not confirmed |

**B2h. Controls.**
- **Positive control `controlRead`** (the instrument sees rtmax-governed allocations, and the cap binds on the reply). Create an 8 MiB file and keep `count ≤ rtmax`, so the IOOBE at :796 is avoided. Call `nfsd.read` with (rtmax = 1 MiB, count = 1 MiB) and (rtmax = 8 MiB, count = 8 MiB).
  - Prediction: allocation on the calling thread ≥ `buffSize` (= count) plus P(count) on serialize. That is about 1 MiB + 2 MiB versus 8 MiB + 16 MiB: it scales with min(rtmax, count) (:781-782).
  - In the main series, `replySize` itself (≈116 B when L > rtmax) is the quantity rtmax demonstrably caps. Its moving is the "cap binds" control, set against allocation that does not.
- **Negative control:** L = 16 bytes under every rtmax. Allocation is under 64 KiB everywhere, which shows there is no hidden rtmax-sized allocation in `readlink`.
- **Warm-up and medians** rule out class loading and JIT noise. Run with `-XX:-UseTLAB` once as a cross-check if numbers look quantized; large arrays are allocated outside TLABs anyway.
- **Config identity:** log `nfsd`'s view by calling `fsinfo` and reading `FSINFO3Response` rtmax (:2006) after each `setInt`.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, pseudo-distributed, with ≥ 8 GB RAM and ≥ 10 GB local disk under `$W` (for example `/mydata/<user>/rtmax`).
- Build JDK: 8. Runtime JDK: 11 for all daemons, so that JFR and `jdk.jfr.consumer` are built in. Note that JDK 11 compact strings make an ASCII `String` L bytes rather than 2·L.
- Build: `cd $W/src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` (BUILDING.txt:364-368), then `cp -r hadoop-dist/target/hadoop-3.4.2 $W/hadoop`. Set `export HADOOP_HOME=$W/hadoop HADOOP_CONF_DIR=$W/conf HADOOP_LOG_DIR=$W/logs HADOOP_PID_DIR=$W/pids`.
- Daemons:
  - 1 NameNode, started by a 3-line launcher `SymlinkNameNode` (`FileSystem.enableSymlinks(); NameNode.main(args);`). This is required: no configuration enables HDFS symlinks (A3), and a stock NameNode refuses `createSymlink`.
  - 1 DataNode, started with `hdfs --daemon start datanode`.
  - 1 NFS gateway, started by launcher `NfsNoPortmap` (`new Nfs3(new NfsConfiguration(), null, true).startServiceInternal(false); Thread.currentThread().join();`). This avoids needing root and a portmapper on port 111. It runs the same `Nfs3`/`RpcProgramNfs3` classes as `hdfs nfs3` (hdfs script lines 183-186), without registration.
  - Launchers are compiled with `javac -cp "$($HADOOP_HOME/bin/hadoop classpath)" -d $W/launch *.java` and run with `java <opts> -cp "$HADOOP_CONF_DIR:$($HADOOP_HOME/bin/hadoop classpath):$W/launch" <Class>`.
- JVM options:
  - NameNode: `-Xmx2g`.
  - Gateway: `-Xmx2g -XX:+UseG1GC -Xlog:gc*:file=$W/logs/nfs-gc.log -XX:StartFlightRecording=settings=profile,filename=$W/logs/nfs.jfr,dumponexit=true`.
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`
  - `hadoop.tmp.dir=$W/tmp`
  - `hadoop.proxyuser.$USER.hosts=*`
  - `hadoop.proxyuser.$USER.groups=*`
  - The gateway's DFSClient impersonates the NFS user (DFSClientCache).
- `hdfs-site.xml`:
  - `dfs.replication=1`
  - `dfs.namenode.name.dir=$W/nn`
  - `dfs.datanode.data.dir=$W/dn`
  - `nfs.server.port=22049`
  - `nfs.mountd.port=24242`
  - `nfs.exports.allowed.hosts=* rw`
  - `nfs.dump.dir=$W/nfsdump`
  - `nfs.rtmax` per B3b
  - `nfs.http.address=0.0.0.0:50079` (change if the port is taken)

**B3b. Knobs.**
- `nfs.rtmax` in `hdfs-site.xml` on the gateway. A change needs a gateway restart: kill the launcher JVM and start it again; the NameNode and DataNode stay up.
- Target length L, set by the client program.
- **Series R** (L = 64 MiB = 67,108,864): rtmax ∈ {1,048,576; 67,108,863; 67,108,864; 134,217,728}.
- **Series L** (rtmax = 1,048,576): L ∈ {1 MiB; 1 MiB+1; 16 MiB; 64 MiB; 100 MiB}.
- 100 MiB stays under the 128 MiB IPC limits (A3). Larger L is not a gateway question.

**B3c. Workload.** A client program `ReadlinkClient`, built the same way as the launchers, with arguments `L rtmaxLabel reps`:
1. Using `new DFSClient(URI.create("hdfs://localhost:9000"), conf)`, `createSymlink("a"×L, "/rl/link-"+L, true)`. There is no client-side enable check in DFSClient.java:1368-1373. Skip this step if the link already exists.
2. `fileId = getFileLinkInfo(path).getFileId()`; `handle = new FileHandle(fileId, Nfs3Utils.getNamenodeId(conf))`.
3. For i in 1..reps (reps = 10, with 2 s between calls):
   - Build `XDR x`.
   - `RpcCall.getInstance(xid, Nfs3Constant.PROGRAM, Nfs3Constant.VERSION, NFSPROC3.READLINK.getValue(), cred, new VerifierNone()).write(x)`, where `cred` is a `CredentialsSys` with `setUID($(id -u))` and `setGID($(id -g))`. AUTH_SYS is required (:2174-2176).
   - `new READLINK3Request(handle).serialize(x)`.
   - Send `XDR.writeMessageTcp(x, true)` bytes over a plain `java.net.Socket` to `localhost:22049`.
   - Read record-marked fragments (`XDR.fragmentSize`/`isLastFragment`) until the last one, summing bytes.
   - Parse with `RpcReply.read(xdr)` then `READLINK3Response.deserialize(xdr)`.
   - Print `L rtmax xid status replyBytes pathLen t0 t1` (t0/t1 are epoch ms around the call).

Duration: under 2 minutes per point.

**B3d. Observables and instruments.**
- (a) **Wire:** `status` and `replyBytes` from the client.
- (b) **Gateway allocation by site:** JFR event `jdk.ObjectAllocationOutsideTLAB` (enabled with stack traces in `profile`). Every array ≥ 1 MiB is allocated outside a TLAB.
  - After the run, `jcmd <gwpid> JFR.dump filename=$W/logs/nfs-<point>.jfr`.
  - A 30-line reader using `jdk.jfr.consumer.RecordingFile` sums `allocationSize` for events whose time is in [t0, t1] and whose stack contains `RpcProgramNfs3.readlink`, `XDR.ensureFreeSpace`, `READLINK3Response.<init>`, `ClientNamenodeProtocolTranslatorPB.getLinkTarget` or `org.apache.hadoop.ipc.Client`.
  - It reports the per-request total and the per-site breakdown (median over the 10 reps).
- (c) **Gateway heap peak:** G1 log humongous allocations and heap-after-GC around each request window; plus `jcmd <gwpid> GC.heap_info` before and after each series.
- (d) `/proc/<gwpid>/status` VmRSS before and after the series. This is secondary, because a 2 GB heap may not return memory.
- Not observable: the exact transient peak without forcing GC. The per-request allocation in (b) is the measure; (c) corroborates it.

**B3e. Procedure.**
1. Build (B3a); write configs; `mkdir -p $W/{nn,dn,tmp,logs,pids,nfsdump,launch}`.
2. `hdfs namenode -format -force` (stock tool, with `HADOOP_CONF_DIR` set).
3. Start NameNode: `nohup java -Xmx2g -cp ... SymlinkNameNode > $W/logs/nn.out 2>&1 &`.
4. `hdfs --daemon start datanode`, then `hdfs dfsadmin -report` shows 1 live node.
5. For each series point:
   - (re)write `nfs.rtmax` in `hdfs-site.xml`;
   - (re)start the gateway launcher;
   - wait for "Started listening" / port 22049 open (`ss -ltn`);
   - run `java ... ReadlinkClient <L> <rtmax> 10`;
   - dump JFR.
6. Positive control (B3h) on the last gateway instance.
7. Analyse the JFR files with the reader. Tabulate per point: status, replyBytes, per-request gateway allocation, allocation split by site.
8. Cleanup (B4).

**B3f. Predictions** (JDK 11, ASCII target, so the String is L bytes; P(L) = the next 256·2^k above L+120).
- **Series R**, L = 64 MiB:
  - rtmax ∈ {1 MiB, 64 MiB−1}:
    - status 5 and replyBytes ≈ 116 + 4 (record mark)
    - gateway allocation per request ≥ L (IPC receive) + L (String) + 2·L (check + log `getBytes`) ≈ 256 MiB
    - zero bytes at `XDR.ensureFreeSpace` and `READLINK3Response.<init>` above 64 KiB
    - The two values are equal within 10%.
  - rtmax ∈ {64 MiB, 128 MiB}:
    - status 0 and replyBytes = L + 120 + 4
    - allocation ≈ 256 MiB − L (no log `getBytes`) + 2·L (response `getBytes` + copy) + P(L) = 128 MiB, so ≈ 448 MiB
    - The two values are equal within 10%.
  - Under no rtmax is per-request allocation ≤ rtmax + 1 MiB when L > rtmax.
- **Series L**, rtmax = 1 MiB: allocation ≈ 4·L for every L > 1 MiB (≈ 64 MiB at L = 16 MiB, ≈ 256 MiB at 64 MiB, ≈ 400 MiB at 100 MiB). It is linear in L with slope about 4, while replyBytes stays at about 120.
- **What would show the claim wrong:** per-request gateway allocation on rejected requests bounded by about rtmax (for example under 8 MiB at L = 100 MiB), or varying with rtmax among values below L.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Rejected requests: about 116-byte replies while gateway allocation is about 4·L, linear in L, flat across rtmax < L | Claim confirmed: `nfs.rtmax` caps the reply, not gateway memory |
| Allocation steps up at rtmax = L (adds getBytes + copy + XDR P(L)) | Confirms gate-on-L behaviour |
| Rejected-request allocation ≤ about rtmax and not growing with L | Claim refuted: usage follows the constraint |
| Allocation differs between rtmax = 1 MiB and 64 MiB−1 at L = 64 MiB | Claim refuted (an rtmax-sized allocation exists somewhere) |
| Usage flat while the positive-control READ allocation moves with count/rtmax | Claim confirmed |
| `createSymlink` fails with "Symlinks not supported" | The NameNode was not started through `SymlinkNameNode`; workload not run; not confirmed |
| Status 0 at L > rtmax, or the control READ allocation does not move | Knob not applied (wrong conf dir, no restart) or instrument broken; not confirmed |
| Client gets `RemoteException`/`RpcNoSuchProtocol` or `IOException: Response is too large` in the gateway log | L above the IPC limits; reduce L; not confirmed |

**B3h. Controls.**
- **Positive control (a cap known to bind on the same instrument):** write a 16 MiB file with `hdfs dfs -put`. Using the same client skeleton, send NFS READ (`READ3Request(handle, 0, count)`) with rtmax = 1 MiB/count = 1 MiB, then (restart) rtmax = 16 MiB/count = 16 MiB.
  - JFR should show `RpcProgramNfs3.read` allocating `min(rtmax, count)` (:781-782) plus `XDR.ensureFreeSpace` P(count): about 1+2 MiB versus 16+32 MiB.
  - Keep count ≤ rtmax; count > rtmax fails with IOOBE (A4).
- **Wire-cap control:** replyBytes in series R/L is the quantity rtmax caps; it must move (L+124 vs about 120) where allocation does not shrink.
- **Baseline:** a READLINK of a 16-byte target at every rtmax has under 64 KiB of attributable allocation.
- **No other load:** nothing else talks to the gateway. The NameNode and DataNode stay up across gateway restarts, so the namespace is identical between points.
- **Restart effect:** do one warm-up READLINK after each gateway restart and exclude it, which rules out first-call class loading and DFSClient cache creation.

**B4. Risks and cleanup.**
- **Disk:** the edit log on the NameNode holds every target (series totals are about 350 MiB) under `$W/nn`. fsimage/edits with `OP_SYMLINK` cannot be loaded by a stock NameNode later (FSEditLogLoader.java:718-719), so delete `$W/nn` and `$W/dn` after the run. Never reuse them.
- **Unit tier:** MiniDFSCluster writes under `$W/src/hadoop-hdfs-project/hadoop-hdfs-nfs/target/`. Remove it with `mvn clean` in that module or `rm -rf` the copy.
- **Ports:** 9000, 9866/9867/9864 (DataNode), 9870 (NameNode HTTP), 22049, 24242, 50079. Check they are free with `ss -ltn` first. Nothing binds below 1024, and no portmapper is used.
- **Memory:** NameNode 2 GB + gateway 2 GB + DataNode default + client (`-Xmx1g`). The client also builds L-char strings, so it must fit.
- **Cleanup:**
  - Kill the gateway launcher and `SymlinkNameNode` JVMs by PID.
  - `hdfs --daemon stop datanode`.
  - `jps` must show no `SymlinkNameNode`, `NfsNoPortmap`, `DataNode` or `ReadlinkClient`.
  - `rm -rf $W/{nn,dn,tmp,nfsdump}`. Keep `$W/logs` and the `*.jfr` files for the results.
- **Shared storage:** do not write to the shared source tree or to shared storage. Every directory is under `$W` on local disk.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java (150-230, 620-830, 1430-1520, 1986-2007, 2150-2310)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java (55-80)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java (57-67, 237-246)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java (120-215, 280-325)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java (imports, helpers)
- hadoop-hdfs-project/hadoop-hdfs-nfs/pom.xml (surefire)
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (2285-2312)
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md (282)
- hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs (183-189, 225-228)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirSymlinkOp.java (30-110)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java (2400-2415)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSEditLogLoader.java (710-725)
- hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/NameNodeRpcServer.java (1580-1600)
- hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/MiniDFSCluster.java (920)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java (1368-1400)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocolPB/ClientNamenodeProtocolTranslatorPB.java (904-909)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java (1456-1464)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FileSystem.java (4620-4640)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSInputStream.java (102-116)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeys.java (82-91)
- hadoop-common-project/hadoop-common/src/site/markdown/release/2.4.0/CHANGELOG.2.4.0.md (91)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/READLINK3Response.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/FSINFO3Response.java (grep)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java (43-67, 87-225, 240-300)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java (60-130, response stage)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCall.java (39-41)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcReply.java, RpcAcceptedReply.java (grep)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/CredentialsSys.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/SysSecurityHandler.java (grep)
- hadoop-project/pom.xml (187)
- https://issues.apache.org/jira/browse/HDFS-6080 (cited from the changelog; not fetched)

## D. Stage-4 feedback

none yet
