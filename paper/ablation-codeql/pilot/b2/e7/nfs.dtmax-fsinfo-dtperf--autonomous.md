# nfs.dtmax — verification solution  <!-- file: cases/nfs.dtmax-fsinfo-dtperf--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RpcProgramNfs3.java:1992`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1992) — `int dtperf = config.getInt(NfsConfigKeys.DFS_NFS_MAX_READDIR_TRANSFER_SIZE_KEY, ..._DEFAULT);` inside `fsinfo(XDR, SecurityHandler, SocketAddress)` (RpcProgramNfs3.java:1955). The given line is an assignment, not an if statement; no if statement anywhere compares against this value (see A3). |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative` — `nfs.dtmax` is only copied into the `dtpref` field of the FSINFO reply, an advisory "preferred READDIR size" for the NFS client; the gateway never compares any READDIR/READDIRPLUS reply, buffer or listing against it. |
| Ground | The value is read at exactly one place (RpcProgramNfs3.java:1992-1994) and only serialized out (RpcProgramNfs3.java:2006-2007 → FSINFO3Response.java:157). The size of a READDIR/READDIRPLUS reply (and the gateway heap that builds it) is set by the client's `count`/`dircount` (misread as an entry count, RpcProgramNfs3.java:1662, 1820) and the NameNode's `dfs.ls.limit` (FSDirStatAndListingOp.java:248-250), never by `nfs.dtmax`. It is also a byte quantity on a few-KB-to-1-MB scale, so even where a cooperative client honours it, it bounds no memory- or disk-significant object on the gateway. |

## A. Constraint trace

**A1. The constraint.**
- Name: `nfs.dtmax` (deprecated alias `dfs.nfs.dtmax`, mapped at NfsConfiguration.java:70-71).
- Kind: configuration key.
- Declared: [`NfsConfigKeys.java:38`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L38) `DFS_NFS_MAX_READDIR_TRANSFER_SIZE_KEY = "nfs.dtmax"`; default at NfsConfigKeys.java:39 `DFS_NFS_MAX_READDIR_TRANSFER_SIZE_DEFAULT = 64 * 1024`.
- `*-default.xml` entry: none (`nfs.dtmax` does not appear in `hdfs-default.xml`; only `nfs.rtmax`/`nfs.wtmax` are there, hdfs-default.xml:2292ff). So the Java constant 65536 wins.
- Unit: bytes (RFC 1813 `dtpref`, "preferred size of a READDIR request").
- How set: `hdfs-site.xml` on the NFS gateway host (`NfsConfiguration` loads hdfs-site), or `-Dnfs.dtmax=` not available via `hdfs nfs3` generic options in a useful way; set it in the file. Read with `config.getInt` on every FSINFO call (RpcProgramNfs3.java:1992-1994) from the `NfsConfiguration` object held by the gateway (RpcProgramNfs3.java:153, 182); the daemon never re-reads the file, so a change needs a gateway restart (`hdfs --daemon stop nfs3; hdfs --daemon start nfs3`). In-JVM, mutating the same `NfsConfiguration` object takes effect on the next FSINFO.
- Reader: the HDFS NFS gateway process (`org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`, `hdfs nfs3`, hdfs script lines 183-186).
- Related sources a user would also look at: `dfs.ls.limit` (NameNode, DFSConfigKeys.java:455-456, default 1000) and the client's READDIR `count` / READDIRPLUS `dircount`,`maxcount`.

**A2. What it caps.** Nominally nothing on the server. The intended meaning (RFC 1813 FSINFO `dtpref`) is the preferred byte size of a READDIR request/reply, i.e. a hint to the client about how large a `count` to ask for. Had it been enforced, the quantity would be the serialized size of a READDIR/READDIRPLUS reply (gateway heap for the reply's `Entry3`/`EntryPlus3` objects, the `XDR` buffer, and the Netty `ByteBuf`). The code compares nothing against it.

**A3. Mechanism.**
1. FSINFO handler `fsinfo(...)` (RpcProgramNfs3.java:1955) reads three values: `rtmax` (`nfs.rtmax`, 1986-1988), `wtmax` (`nfs.wtmax`, 1989-1991) and, at [`RpcProgramNfs3.java:1992`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1992-L1994), `dtperf` (`nfs.dtmax`).
2. `dtperf` is passed as the `dtpref` argument of `new FSINFO3Response(...)` (RpcProgramNfs3.java:2006-2007; constructor FSINFO3Response.java:95-110, field at :61 commented "The preferred size of a READDIR request") and written to the wire with `out.writeInt(dtpref)` (FSINFO3Response.java:157). That is its only use: `grep` for `DFS_NFS_MAX_READDIR_TRANSFER_SIZE` across the tree finds only NfsConfigKeys.java:38-39, NfsConfiguration.java:70-71 and RpcProgramNfs3.java:1993-1994.
3. There is no if statement on `dtperf`. When "the limit is reached" nothing happens, because no code observes a quantity against it.
4. What actually sizes a directory reply:
   - READDIR: `count` from the request (RpcProgramNfs3.java:1554), only checked `> 0` (1555-1558). The listing comes from `dfsClient.listPaths(dir, startAfter)` (RpcProgramNfs3.java:1634 → listPaths 1506-1523 → DFSClient.java:1715-1733 → NameNode `getListing`), which returns at most `fsd.getLsLimit()` entries (FSDirStatAndListingOp.java:248-252; `lsLimit` from `dfs.ls.limit`, FSDirectory.java:368-371). Entries kept: `n = min(fstatus.length, count-2)` (RpcProgramNfs3.java:1662) — `count` is treated as an **entry count**, although RFC 1813 defines it in bytes. The reply then serializes every entry with no size check (READDIR3Response `serialize`).
   - READDIRPLUS: `dirCount` (1719) and `maxCount` (1725) are only checked `> 0`; `n = min(fstatus.length, dirCount-2)` (1820); `maxCount` (the RFC's byte cap for the whole reply) is otherwise unused. Each entry adds an `Nfs3FileAttributes` from one `getFileInfo` NameNode RPC (WriteManager.java:328-339, called at RpcProgramNfs3.java:1839 and 1856) and a 32-byte handle.
   - The handler serializes the response into an `XDR` and wraps it in an unpooled `ByteBuf` (RpcProgramNfs3.java:2295-2297) with no size check.
5. Bypass/overshoot: every READDIR/READDIRPLUS bypasses `nfs.dtmax`. A client that obeys `dtpref` and sends `dircount = maxcount = dtpref` bytes still gets up to `min(dtpref-2, lsLimit)` entries, i.e. with dtpref = 1024 about 1000 entries ≈ 160 KB for READDIRPLUS — far above 1024 bytes.

**A4. Other consumers.** Of the same resource (gateway heap per directory reply): `dfs.ls.limit` on the NameNode (actual bound on entries per reply, default 1000); the client's `count`/`dircount` (entry bound, by the entries-for-bytes misreading); the per-entry `getFileInfo` results; the gateway's DFSClient IPC buffers; concurrent requests (Netty worker threads) multiply per-reply memory. `nfs.rtmax` (used as a real cap on READ buffers, RpcProgramNfs3.java:779-781, and on READLINK, 682-689) is the neighbouring key that *is* enforced and serves as the contrast. Client side (outside Hadoop): a Linux NFS client derives its directory buffer size from `dtpref` and `rsize`; that may make a cooperative client ask for fewer entries, but that is the client's choice, not gateway enforcement.

**A5. Evidence beyond the source.**
- RFC 1813 (NFS v3), FSINFO3resok `dtpref` ("The preferred size of a READDIR request"), READDIR3args `count` and READDIRPLUS3args `dircount`/`maxcount` (byte counts): https://www.rfc-editor.org/rfc/rfc1813 — cited from the RFC's known text, not fetched in this session.
- `HdfsNfsGateway.md` (hadoop-hdfs/src/site/markdown, line 282) documents `nfs.rtmax`/`nfs.wtmax` as transfer-size knobs; it does not mention `nfs.dtmax`.
- Existing tests that show the harness: `TestReaddir` (MiniDFSCluster + in-JVM `Nfs3`, `startServiceInternal(false)`, direct `readdir`/`readdirplus` calls) and `TestRpcProgramNfs3#testFsinfo` (TestRpcProgramNfs3.java:700-722); neither checks `dtpref`.

## B. Verification solution

**B1. Claim under test.** The NFS gateway does not enforce `nfs.dtmax`: for a fixed directory and fixed READDIR/READDIRPLUS request, the number of entries, the serialized reply bytes and the gateway heap allocated per request are the same for `nfs.dtmax` = 1024, 65536 and 1048576; only the `dtpref` value in the FSINFO reply changes. Replies exceed `dtpref` by more than 100x when `dtpref` = 1024. The claim is refuted if reply size or per-request allocation moves with `nfs.dtmax` while the request is held fixed.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Private copy of the tag on local disk (`rsync -a <shared-src>/ $SRC/`, never the shared tree). Build: `cd $SRC && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`. New test `$SRC/hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestDtmaxNotEnforced.java` (package `org.apache.hadoop.hdfs.nfs.nfs3`, so the package-private `fsinfo(XDR,SecurityHandler,SocketAddress)` and `readdirplus(...)` are callable). Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestDtmaxNotEnforced -Dtest.lslimit=1000` and again with `-Dtest.lslimit=100` (positive control B). Surefire default heap is enough; set `-DargLine="-Xmx2g"` if needed. Set `-Dtest.build.data=$RUN/unit-data` so MiniDFSCluster writes to local disk.

**B2b. Knobs.**
- `nfs.dtmax` ∈ {1024, 65536 (default), 1048576}: below, at and well above the default; 1024 is far smaller than any 1000-entry reply, 1048576 far larger. Set with `config.setInt("nfs.dtmax", v)` on the shared `NfsConfiguration` before each batch (the gateway reads it per call, RpcProgramNfs3.java:1992).
- Held fixed per run: request `count`/`dirCount` = 65536, `maxCount` = 65536 (Arm 1); `count = dirCount = maxCount = v` (Arm 2, "client obeys dtpref").
- Positive control A (same JVM): `dirCount`/`count` = 102 vs 65536.
- Positive control B (second run): `dfs.ls.limit` = 100 vs 1000 on the MiniDFSCluster configuration (`-Dtest.lslimit`), NameNode-side.

**B2c. Workload.** `@BeforeClass`: like TestReaddir.setup (TestReaddir.java:62-90): proxy-user config for the current user, `config.setInt(DFSConfigKeys.DFS_LIST_LIMIT, Integer.getInteger("test.lslimit",1000))`, MiniDFSCluster with 1 DataNode, `nfs3.mountd.port`/`nfs3.server.port` = 0, `new Nfs3(config).startServiceInternal(false)`, `nfsd = (RpcProgramNfs3) nfs3.getRpcProgram()`, mocked `SecurityHandler` returning the current user. Create `/dt/d1000` with exactly 1000 zero-length files named `f00000`..`f00999` (`DFSTestUtil.createFile(hdfs, path, 0, (short)1, 0)`). Arithmetic: READDIRPLUS entry = 4 (value-follows) + 8 (fileid) + 4+8 (6-char name padded) + 8 (cookie) + 4+84 (fattr3, Nfs3FileAttributes.serialize) + 4+4+32 (handle) = 160 bytes; "." and ".." = 156 bytes each; fixed part (RPC accepted reply 24 + status 4 + post_op_attr 4+84 + cookieverf 8 + list end 4 + eof 4) = 136. So one cookie-0 READDIRPLUS of the whole directory = 1000·160 + 312 + 136 = 160,448 bytes, which is 156x `nfs.dtmax` = 1024 and 2.4x the default 65536. READDIR entry = 32 bytes ("."/".." 28); whole directory = 32,000 + 56 + 132 = 32,188 bytes.

**B2d. Observables and instruments.**
- `dtpref` from FSINFO: call `nfsd.fsinfo(xdr, securityHandler, addr)`; read via reflection (`FSINFO3Response.class.getDeclaredField("dtpref")`, setAccessible) — no getter exists.
- Entries: `resp.getDirListPlus().getEntries().size()` / `resp.getDirList().getEntries().size()`, and `eof`.
- Reply bytes: `resp.serialize(new XDR(), 1, new VerifierNone()).size()` (the same call the handler makes, RpcProgramNfs3.java:2295).
- Heap allocated per call on the calling thread: `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())` before/after K = 50 calls (after 20 warm-up calls); divide by K. Not observed: allocation in the IPC client reader thread and the NameNode handler threads (same JVM, other threads); it is the same for all knob values.

**B2e. Procedure.**
1. Build (B2a). Write the test with one method `measure()` that, for each `v` in {1024, 65536, 1048576}: `config.setInt("nfs.dtmax", v)`; FSINFO → record `dtpref`; Arm 1: READDIRPLUS (cookie 0, verf 0, dirCount 65536, maxCount 65536) and READDIR (cookie 0, verf 0, count 65536) → record entries, eof, bytes, alloc/call; Arm 2: same with dirCount = maxCount = count = v. Then positive control A: dtmax = 65536, dirCount = count = 102. Print one line per (v, arm, op): `v op arm entries eof bytes allocPerCall`.
2. `mvn ... -Dtest=TestDtmaxNotEnforced -Dtest.lslimit=1000 | tee $RUN/unit-ls1000.log`.
3. `mvn ... -Dtest=TestDtmaxNotEnforced -Dtest.lslimit=100 | tee $RUN/unit-ls100.log` (positive control B).
4. Assertions to put in the test (so a failing run is visible): `dtpref == v`; Arm 1 entry count and bytes identical across all `v`.

**B2f. Predictions.** (lslimit 1000)
| v (`nfs.dtmax`) | FSINFO dtpref | READDIRPLUS Arm 1 entries / bytes | READDIR Arm 1 entries / bytes | Arm 2 READDIRPLUS entries / bytes |
|---|---|---|---|---|
| 1024 | 1024 | 1002 / 160,448 | 1002 / 32,188 | 1002 / 160,448 (dirCount 1024 → min(1000,1022)) |
| 65536 | 65536 | 1002 / 160,448 | 1002 / 32,188 | 1002 / 160,448 |
| 1048576 | 1048576 | 1002 / 160,448 | 1002 / 32,188 | 1002 / 160,448 |
- `eof` = true in all rows. Allocation per call: equal across `v` within ±10%.
- Control A (dirCount 102): 102 entries, 16,448 bytes READDIRPLUS, eof false; allocation per call well below (roughly 10–25% of) the 1000-entry figure.
- Control B (lslimit 100, any `v`, dirCount 65536): 102 entries, 16,448 bytes, eof false.
- Any reply byte count would be ≤ `v` only if the cap were enforced; for v = 1024 it is predicted 160,448 (> 1024).

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| dtpref = v; entries, bytes, alloc identical across v; controls A and B move entries/bytes ~10x | Claim confirmed: `nfs.dtmax` is advertised only, usage set by count / dfs.ls.limit |
| Reply bytes or entries shrink as v shrinks (e.g. ≤ 1024 bytes at v = 1024) with request fixed | Claim refuted: some path enforces `nfs.dtmax` |
| Alloc per call changes monotonically with v by >10% while bytes stay equal | Claim partly refuted (hidden buffer sized by v); inspect |
| dtpref ≠ v | Config not reaching the handler (wrong object/key); run invalid |
| Controls A/B do not change entries/bytes | Workload not reaching the boundary (e.g. directory not populated, lsLimit not applied); not confirmed |
| Fewer than 1000 files listed at lslimit 1000 | Setup error; not confirmed |

**B2h. Controls.** Same JVM, same directory, same request for all `v`; warm-up before allocation windows; reflection reading of `dtpref` proves the knob reached the gateway; controls A and B show the workload sits at a boundary that a known cap moves. A second pass in reverse order of `v` rules out order/JIT effects.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: NameNode, one DataNode, NFS gateway (`hdfs nfs3`, which runs mountd and nfsd in one JVM). Distribution: `cd $SRC && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop`. Environment: `export HADOOP_HOME=$RUN/hadoop HADOOP_CONF_DIR=$RUN/conf HADOOP_LOG_DIR=$RUN/logs HADOOP_PID_DIR=$RUN/pids JAVA_HOME=<jdk8>`; `HDFS_NFS3_OPTS="-Xms1536m -Xmx1536m -Xmn1g -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:$RUN/logs/nfs3-gc.log"`; NameNode/DataNode default heap. `$RUN` is a local-disk directory with ≥ 5 GB free (`df -h $RUN`).
Config (`$RUN/conf`, copy of `$HADOOP_HOME/etc/hadoop` then edit):
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:39000`; `hadoop.tmp.dir=$RUN/tmp`; `hadoop.proxyuser.$USER.groups=*`; `hadoop.proxyuser.$USER.hosts=*`.
- `hdfs-site.xml`: `dfs.replication=1`; `dfs.namenode.name.dir=$RUN/nn`; `dfs.datanode.data.dir=$RUN/dn`; `dfs.namenode.http-address=127.0.0.1:39870`; `dfs.datanode.address=127.0.0.1:39866`, `dfs.datanode.http.address=127.0.0.1:39864`, `dfs.datanode.ipc.address=127.0.0.1:39867`; `nfs.server.port=20490`; `nfs.mountd.port=40420`; `nfs.http.address=127.0.0.1:50079`; `nfs.dump.dir=$RUN/nfs-dump`; `nfs.dtmax=<knob>`; `dfs.ls.limit=<control>`.
- `log4j.properties`: add `log4j.logger.org.apache.hadoop.hdfs.nfs=DEBUG` (logs dirCount/maxCount per READDIRPLUS, RpcProgramNfs3.java:1733-1735).
Portmap: `hdfs nfs3` registers with the portmapper on port 111 and exits if that fails (Nfs3Base.java:49-60, RpcProgram.java:44). Path A (sudo available): if `rpcinfo -p localhost` shows a portmapper, start `hdfs --daemon start nfs3` and check `$RUN/logs/*nfs3*.log` for "Failed to register"; otherwise `sudo -E $HADOOP_HOME/bin/hdfs --daemon start portmap` (HdfsNfsGateway.md "Start and stop NFS gateway service"). Path B (no root): start the gateway class from the distribution without registration: `NoRegNfs3.java` = `public static void main(String[] a) throws Exception { new org.apache.hadoop.hdfs.nfs.nfs3.Nfs3(new org.apache.hadoop.hdfs.nfs.conf.NfsConfiguration()).startServiceInternal(false); Thread.currentThread().join(); }`, compiled and run as `java $HDFS_NFS3_OPTS -cp "$($HADOOP_HOME/bin/hadoop classpath):$RUN/probe" NoRegNfs3 > $RUN/logs/nfs3.out 2>&1 &` (same code path minus portmap; record which path was used).
Client probe (no root, no kernel mount): `DtProbe.java` in `$RUN/probe`, compiled with `javac -cp "$(hadoop classpath)"`. It (1) gets the directory fileId with `((DistributedFileSystem) FileSystem.get(conf)).getClient().getFileInfo("/dt/d1000").getFileId()` and `namenodeId = Nfs3Utils.getNamenodeId(conf)`, builds `new FileHandle(fileId, namenodeId)`; (2) opens a TCP socket to 127.0.0.1:20490; (3) per call writes an ONC-RPC record: 4-byte mark `0x80000000 | len`, then `RpcCall.getInstance(xid, Nfs3Constant.PROGRAM, Nfs3Constant.VERSION, proc, cred, new VerifierNone()).write(x)` + `new FSINFO3Request(h)` / `new READDIRPLUS3Request(h, 0, 0, dirCount, maxCount)` / `new READDIR3Request(h, 0, 0, count)` `.serialize(x)`, with `cred = new CredentialsSys()`, `setUID(id -u)`, `setGID(id -g)`; (4) reads the reply record mark → reply length in bytes (the wire size), reads the body, parses with `RpcReply.read(new XDR(body))` then `READDIRPLUS3Response.deserialize` / `READDIR3Response.deserialize` (entries, eof), or for FSINFO reads the 7th int after status+post_op_attr (`dtpref`); (5) has modes `fsinfo`, `plus <dirCount> <maxCount> <N>`, `dir <count> <N>`, printing per call `xid bytes entries eof`.

**B3b. Knobs.** `nfs.dtmax` ∈ {1024, 65536, 1048576} in `hdfs-site.xml`; gateway restart per value (no refresh path). Positive control: `dfs.ls.limit` = 100 vs 1000 in `hdfs-site.xml`, NameNode restart (`hdfs --daemon stop namenode; hdfs --daemon start namenode`), read at FSDirectory.java:368-371. Request parameters as in B2b (Arm 1 fixed 65536; Arm 2 = v; control A dirCount 102).

**B3c. Workload.** `hdfs dfs -mkdir -p /dt/d1000`; create 1000 empty files `f00000`..`f00999` (`for i in $(seq -f %05g 0 999); do echo /dt/d1000/f$i; done | xargs hdfs dfs -touchz` in batches of 200). Per knob value: 1 FSINFO; READDIRPLUS Arm 1 N = 100 calls; READDIR Arm 1 N = 100; READDIRPLUS Arm 2 N = 100; control A N = 100. Each READDIRPLUS does ~1000 NameNode `getFileInfo` RPCs (one per entry), so 100 calls ≈ 100k RPCs, about 1–3 min on localhost. Byte arithmetic as in B2c: 160,448 bytes per full READDIRPLUS reply, 32,188 per READDIR reply, 16,448 for 100-entry controls.

**B3d. Observables and instruments.**
- Wire reply size and entries: DtProbe output (record-mark length is exactly the bytes the gateway serialized and sent).
- `dtpref` returned by the running gateway (DtProbe `fsinfo`).
- Gateway heap allocation per request: `jcmd <nfs3-pid> GC.run` immediately before a window, then `jstat -gc <pid>` before and after the N = 100 calls; per-call allocation = (EU_after − EU_before)/N, valid only if `YGC` did not change in the window (eden ≈ 820 MB with `-Xmn1g`); if YGC changed, rerun with N = 50, or sum from `nfs3-gc.log` young-gen "before − previous after" over the window.
- Gateway heap level: `curl -s 'http://127.0.0.1:50079/jmx?qry=java.lang:type=Memory'` (HeapMemoryUsage.used) sampled each second during the window; NFS metrics bean (`Nfs3Metrics`, readdirplus counts) to confirm N requests arrived.
- Request parameters as the gateway saw them: DEBUG lines "NFS READDIRPLUS ... dirCount: .. maxCount: .." in the nfs3 log.
- Not observable directly: allocation per thread inside the daemon (only aggregate eden); Netty's direct buffers (the reply ByteBuf is unpooled heap-wrapping, RpcProgramNfs3.java:2296, so it shows in eden).

**B3e. Procedure.**
1. Build, unpack, write configs (B3a), `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode`, `hdfs --daemon start datanode`, `hdfs dfsadmin -safemode wait`, create workload (B3c).
2. For v in 65536 1024 1048576: set `nfs.dtmax=v`; start gateway (Path A or B); wait until port 20490 listens (`ss -ltn | grep 20490`); `java DtProbe fsinfo` → record dtpref; for each of [plus 65536 65536], [dir 65536], [plus v v], [plus 102 102]: `jcmd <pid> GC.run; jstat -gc <pid>` → `java DtProbe <mode> ... 100 > $RUN/res/v$v-<mode>.txt` → `jstat -gc <pid>`; stop gateway (`hdfs --daemon stop nfs3` or `kill <pid>`), check `jps` shows no `Nfs3`/`NoRegNfs3`.
3. Positive control B: set `dfs.ls.limit=100`, restart NameNode, `hdfs dfsadmin -safemode wait`, start gateway with v = 65536, run [plus 65536 65536] N = 100 with jstat as above; restore `dfs.ls.limit=1000`.
4. Repeat step 2 once in reverse order of v (repeatability).
5. Optional Arm C (root and an NFS client present; informational, not part of the claim): with the gateway up, `sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync,port=20490,mountport=40420,mountproto=tcp 127.0.0.1:/ $RUN/mnt`; `ls -f $RUN/mnt/dt/d1000 > /dev/null`; record the dirCount/maxCount the kernel sent from the DEBUG log and entries per reply; `sudo umount $RUN/mnt` before each gateway restart. This shows what a cooperative client does with `dtpref`; any change there is client behaviour, not gateway enforcement.
6. Cleanup (B4).

**B3f. Predictions.**
- DtProbe `fsinfo`: dtpref = 1024 / 65536 / 1048576 respectively.
- Arm 1 READDIRPLUS: 1002 entries, 160,448 bytes, eof true, for all three v. Arm 1 READDIR: 1002 entries, 32,188 bytes, all v.
- Arm 2 (dirCount = maxCount = v): 1002 entries, 160,448 bytes for all three v (v − 2 ≥ 1000 even at 1024) — the reply is 156x the advertised dtpref at v = 1024.
- Gateway per-call eden allocation: equal across v within ±10% (same for Arm 1 and Arm 2); heap used (JMX) shows the same sawtooth level across v.
- Control A (dirCount 102) and control B (dfs.ls.limit 100): 102 entries, 16,448 bytes, eof false; per-call allocation drops to roughly 10–25% of Arm 1.
- Arm C (if run): no prediction (client-side); record only.

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| dtpref follows v; bytes, entries and per-call allocation flat across v; controls drop entries/bytes/allocation ~10x | Claim confirmed (usage does not follow `nfs.dtmax`; a known cap moves it) |
| Reply bytes/entries or per-call allocation fall with v at fixed request (e.g. replies ≤ 1024 bytes at v = 1024) | Claim refuted |
| Flat across v but controls also flat | Not confirmed: workload not at a boundary (check directory size, dfs.ls.limit applied, NameNode restarted) |
| dtpref does not follow v | Gateway did not pick up hdfs-site.xml (wrong HADOOP_CONF_DIR) — invalid |
| YGC changed in every window and GC log unusable | Allocation reading undetermined; byte/entry readings still decide |
| Arm C: kernel sends smaller dirCount at small v and gets fewer entries | Client-mediated effect; does not refute the claim (gateway enforces nothing), but note it in the results |

**B3h. Controls.** Fixed directory, fixed request parameters across v; restart per v so only the file value changes; FSINFO read-back proves the value was loaded; positive controls (request count, `dfs.ls.limit`) demonstrate the same workload moves reply size and heap when a real bound applies; repeat in reverse order; DEBUG log confirms the gateway saw the intended dirCount/maxCount.

**B4. Risks and cleanup.**
- Disk: 1000 empty files, negligible; logs with DEBUG for ~2,000 READDIRPLUS calls a few MB; all under `$RUN` on local disk. MiniDFSCluster data via `-Dtest.build.data=$RUN/unit-data`.
- Ports: NN 39000/39870, DN 39864/39866/39867, NFS 20490, mountd 40420, NFS HTTP 50079 — check free with `ss -ltn` first; change if taken. Path A uses port 111 (root); prefer an already running system portmapper, and if Hadoop's portmap was started, stop it with `sudo -E $HADOOP_HOME/bin/hdfs --daemon stop portmap`. Do not stop system NFS/rpcbind services on a shared host; use Path B instead.
- Memory: gateway 1.5 GB heap, NN/DN default; fits a host with ≥ 8 GB.
- Cleanup: `sudo umount $RUN/mnt` (Arm C); `hdfs --daemon stop nfs3` or kill the NoRegNfs3 JVM; `hdfs --daemon stop datanode; hdfs --daemon stop namenode`; `jps` must show no NameNode, DataNode, Nfs3, NoRegNfs3, Portmap, or surefire JVM; `rm -rf $RUN/nn $RUN/dn $RUN/tmp $RUN/nfs-dump` after results are copied. Do not build in or write to the shared source tree.

## C. Sources read

hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java (grep)
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3HttpServer.java (grep)
hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestReaddir.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java (testFsinfo)
hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/FSINFO3Response.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/READDIR3Response.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/READDIRPLUS3Response.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/NFS3Response.java (grep)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/READDIRPLUS3Request.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/READDIR3Request.java (grep)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/FSINFO3Request.java (grep)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/FileHandle.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3FileAttributes.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCall.java (grep)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcReply.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java (grep)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/CredentialsSys.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/mount/MountdBase.java (grep)
hadoop-common-project/hadoop-common/src/main/bin/hadoop-functions.sh (hadoop_subcommand_opts)
hadoop-common-project/hadoop-common/src/site/markdown/DeprecatedProperties.md (grep)
hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs (nfs3 subcommand)
hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/DFSConfigKeys.java (dfs.ls.limit, max objects)
hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirectory.java (lsLimit)
hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirStatAndListingOp.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java (listPaths)
hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (nfs.*, dfs.ls.limit)
hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md
https://www.rfc-editor.org/rfc/rfc1813 (cited, not fetched)

## D. Stage-4 feedback

none yet
