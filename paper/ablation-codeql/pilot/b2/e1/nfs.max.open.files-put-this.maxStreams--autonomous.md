# nfs.max.open.files — verification solution  <!-- file: cases/nfs.max.open.files-put-this.maxStreams--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`OpenFileCtxCache.java:121`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L121) — `Preconditions.checkState(size() <= this.maxStreams, ...)` in `OpenFileCtxCache.put`. The effective enforcement is the next check in the same method, [`OpenFileCtxCache.java:124`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L124) (`if (size() == this.maxStreams)`); same function, same limit operand, so the stem is unchanged. |
| Pinned source | `rel/release-3.4.2` |
| Session / date | stage-3 autonomous agent, 2026-12-07 |
| Estimate | `positive` — `nfs.max.open.files` strictly caps the number of open write contexts (`OpenFileCtx`) in the NFS gateway. Each context holds memory-significant state (an HDFS output stream with its `DataStreamer` thread, buffered out-of-order write data up to ~1 MiB in heap, or all of it with dump off, and a per-file dump file on local disk). Contexts with pending work are never evicted, and new files get `NFS3ERR_JUKEBOX`, so the gateway's buffered-write heap and dump-dir bytes scale with min(#writers, cap). The cap counts holders, not bytes: the per-holder size is bounded elsewhere or not at all. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `nfs.max.open.files` (exact key). Deprecated alias `dfs.nfs3.max.open.files` is mapped to it in `NfsConfiguration.java:54-55`.
- Kind: configuration key (int).
- Declared: [`NfsConfigKeys.java:41`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L41) (`DFS_NFS_MAX_OPEN_FILES_KEY = "nfs.max.open.files"`). The default is `DFS_NFS_MAX_OPEN_FILES_DEFAULT = 256` at `NfsConfigKeys.java:42`.
- `*-default.xml`: no entry. `hdfs-default.xml` lists other `nfs.*` keys (`hdfs-default.xml:2265-2340`) but not this one, and `HdfsNfsGateway.md` does not document it. The Java default of 256 therefore applies at runtime.
- Unit: a count of open file streams (write contexts), dimensionless.
- How to set it: put it in `hdfs-site.xml` on the gateway host. `NfsConfiguration extends HdfsConfiguration`, so it loads `hdfs-site.xml`. It is read once, in the `OpenFileCtxCache` constructor (`OpenFileCtxCache.java:53-54`), and again only for a log line in `WriteManager.java:98-100`. There is no reconfiguration hook, so a change needs a restart of the `nfs3` daemon.
- Reader: the HDFS NFSv3 gateway process (`hdfs --daemon start nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`). It is stored in the field `OpenFileCtxCache.maxStreams` (`OpenFileCtxCache.java:48`).

**A2. What it caps.**
- Direct quantity: `openFileMap.size()` (`OpenFileCtxCache.java:190-192`), the number of `FileHandle → OpenFileCtx` entries in the gateway's write-stream cache. The check compares `size()` with `this.maxStreams`.
- Resources behind each entry:
  - Heap.
    - Out-of-order WRITE data in `OpenFileCtx.pendingWrites` (`OpenFileCtx.java:123`, filled at `OpenFileCtx.java:564-577`). With dump on, this stays in heap up to `DUMP_WRITE_WATER_MARK` = 1 MiB per context (`OpenFileCtx.java:73`, `:272-300`). With dump off (`nfs.file.dump=false`, `RpcProgramNfs3.java:202-212`), there is no per-context limit.
    - In-order data awaiting write-back. This is `NO_DUMP` (`OpenFileCtx.java:562-563`).
    - The `DFSOutputStream` and its packet queue.
  - Native memory: one `DataStreamer` thread per open stream (`DFSOutputStream.java:795-796`; thread name `"DataStreamer for file ..."` at `DataStreamer.java:664/680`).
  - Local disk: one dump file per context, `<nfs.dump.dir>/<fileId>` (`WriteManager.java:182-185`, `RpcProgramNfs3.java:1014-1015`). It is created by `Dumper.dump` (`OpenFileCtx.java:307-316`) and receives all dumpable data (`OpenFileCtx.java:348-369`, `WriteCtx.java:150-176`). There is no per-file byte limit.
- Net effect: the cap bounds how many such holders exist at once. Gateway heap and dump-dir bytes from buffered writes should be about min(#concurrently written files, cap) × per-file bytes.

**A3. Mechanism.**
1. A new file gets a context in two places:
   - NFS CREATE: `RpcProgramNfs3.create` opens `fos` (`RpcProgramNfs3.java:993-996`), builds an `OpenFileCtx` (`:1013-1015`), and calls `writeManager.addOpenFileStream` (`:1017`).
   - The first WRITE to a file with no cached context: `WriteManager.handleWrite` calls `dfsClient.append` (`WriteManager.java:155-156`), builds an `OpenFileCtx` (`:182-185`), and calls `addOpenFileStream` (`:187`).
   - Both go to `OpenFileCtxCache.put` (`WriteManager.java:81-83`).
2. `put` runs under `synchronized (this)` (`OpenFileCtxCache.java:120`).
   - The entry check, [`OpenFileCtxCache.java:121`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L121), `Preconditions.checkState(size() <= this.maxStreams, ...)`, is an invariant assertion.
     - The map is only added to at `:137` under this same lock, after the `==` check. So `size()` cannot exceed `maxStreams` for any `maxStreams >= 0`, and this check never fails in normal operation.
     - With `maxStreams < 0` it fails on every call. `put` then throws `IllegalStateException`, and every CREATE/WRITE that needs a new stream errors out.
   - The enforcing check is [`OpenFileCtxCache.java:124`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L124), `if (size() == this.maxStreams)`. At the limit it calls `getEntryToEvict()` (`:69-116`), which picks:
     - (a) the first inactive context (`:81-86`);
     - otherwise, skipping any context with pending writes or commits (`:87-90`; `hasPendingWork` at `OpenFileCtx.java:206-207`), (b) the least recently used one, but only if it has been idle ≥ `DFS_NFS_STREAM_TIMEOUT_MIN_DEFAULT` = 10 s (`OpenFileCtxCache.java:104-114`; `NfsConfigKeys.java:46`).
   - If there is no candidate, `put` returns `false` (`:126-127`). Otherwise it removes the victim (`:132`), inserts the new entry (`:137`), and cleans up the victim outside the lock (`:141-143`). `OpenFileCtx.cleanup` (`OpenFileCtx.java:1218-1281`) closes `fos`, fails pending writes with `NFS3ERR_IO`, and deletes the dump file.
3. Outcome when the limit is hit:
   - CREATE path: the new `fos` is closed, the file is still created, and later writes go through append (`RpcProgramNfs3.java:1017-1021`).
   - WRITE path: the new `fos` is closed and the client gets `NFS3ERR_JUKEBOX` with count 0 (`WriteManager.java:187-201`). The WRITE data is never added to `pendingWrites`, and the client retries later.
4. Other ways entries leave the cache:
   - `StreamMonitor` scans every 5 s (`OpenFileCtxCache.java:239-270`) and removes contexts that are inactive or idle longer than `nfs.stream.timeout` (default 600 000 ms, minimum 10 s; `WriteManager.java:89-96`). Timed-out contexts are removed even if they have pending work (`OpenFileCtx.java:939-957`), and their pending writes then fail.
5. Bypasses and overshoot:
   - (i) The `OpenFileCtx` and its `fos` (a started `DataStreamer`) are built before `put` and closed only after a refusal. So up to (#RPC handler threads concurrently opening new files) extra streams exist briefly.
   - (ii) A victim is cleaned up after the new entry is inserted (`OpenFileCtxCache.java:141-143`), so cap+1 streams exist briefly per concurrent eviction.
   - (iii) With dump disabled, or after a dump failure turns dumping off for that context (`OpenFileCtx.java:321, 340, 366`), heap per context is limited only by what the client sends.
   - (iv) Disk per context is never limited.
   - (v) `maxStreams = 0` means no stream can ever be cached. On an empty map `getEntryToEvict` returns `null`, so every new-file WRITE is JUKEBOXed forever.

**A4. Other consumers.**
- Other gateway heap use outside this cap:
  - `DFSClientCache`: the per-user `DFSClient` cache (`DFSClientCache.java:147`) and the input-stream cache for reads, maximum 1024 entries (`DFSClientCache.java:76, 151-152`).
  - `RpcCallCache` with 256 entries (`RpcProgramNfs3.java:217`), which caches responses.
  - Netty receive/send buffers. Each WRITE is up to `nfs.wtmax`, 1 MiB by default.
  - READ buffers up to `nfs.rtmax`.
  - Transient streams for appends that are later refused (A3.5-i).
- HDFS-side storage (DataNode volumes) of the written files is not affected by this key.
- Other `nfs.dump.dir` users: only these contexts write there, and the directory is cleared at gateway start (`RpcProgramNfs3.java:213-214`).

**A5. Evidence beyond the source.**
- `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md`, the Hadoop 3.4.2 NFS Gateway guide (https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html):
  - out-of-order writes are dumped to `nfs.dump.dir` once they exceed about 1 MB in memory per file (doc around line 121-140; also `hdfs-default.xml:2281-2289`);
  - start/stop commands (lines 202-227);
  - mount options (line 280).
- The existing unit test `TestOpenFileCtxCache.java` (`testEviction`, `testScan`) exercises put/evict/refuse with `nfs.max.open.files=2` on mocked streams.
- No JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** With N > M files each holding unacknowledged out-of-order data (a hole at offset 0), the NFS gateway holds at most M = `nfs.max.open.files` write contexts. Writes to the other N−M files are refused (`NFS3ERR_JUKEBOX`) and not buffered. So the buffered-write bytes are ≈ min(N, M) × S, where S is the out-of-order data per file:
- in gateway heap when `nfs.file.dump=false`;
- in `nfs.dump.dir` on disk when dump is on.

This total follows M. The claim is wrong if buffered bytes or context count exceed M × S (beyond a transient of one file), or do not change with M while N > M.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.3+.
- Copy the tree to local disk, for example `rsync -a ~/hadoop-3.4.2/ /mydata/s4/hadoop-src/`. Never build in the shared copy.
- Build once: `cd /mydata/s4/hadoop-src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test file: `hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestMaxOpenFilesCap.java`. It goes in this package so it can reach the package-private accessors: `RpcProgramNfs3.getWriteManager()` (`RpcProgramNfs3.java:2337`), `WriteManager.getOpenFileCtxCache()` (`WriteManager.java:360`), `OpenFileCtxCache.size()/get()`, `OpenFileCtx.getPendingWritesForTest()` (`OpenFileCtx.java:1285`), and `WriteCtx.getCount()` (`WriteCtx.java:203`).
- JVM: the default surefire `-Xmx2048m` (`hadoop-project/pom.xml:187`) is enough.
- Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestMaxOpenFilesCap`.

**B2b. Knobs.**
- `nfs.max.open.files` M ∈ {4, 16, 64}, with N = 32 files.
  - 4 and 16 put the cap well below N.
  - 64 is above N, so the cap does not bind. This is the positive control: it shows the workload moves usage.
- Set via `config.setInt(NfsConfigKeys.DFS_NFS_MAX_OPEN_FILES_KEY, M)` before constructing `Nfs3`.
- Mode A (heap): `nfs.file.dump=false`.
- Mode B (disk): `nfs.file.dump=true` and `nfs.dump.dir=/mydata/s4/unit-dump-M<M>` (local disk).
- Fixed settings:
  - `nfs.stream.timeout=600000`, so nothing times out during the test;
  - `nfs3.server.port=0` and `nfs3.mountd.port=0`;
  - proxy-user settings as in `TestWrites.testOOOWrites` (`TestWrites.java:576-590`).

**B2c. Workload.** For i in 0..N−1:
- CREATE `/capM<M>-<i>` through `nfsd.create(...)`;
- then send K = 4 UNSTABLE WRITE3 requests of 1 MiB each at offsets 1 MiB + k·1 MiB (k = 0..3), through `nfsd.write(xdr, null, xid, securityHandler, addr)`, as in `TestWrites.java:606-628`.

Offset 0..1 MiB is never written, so every write is out of order (offset > nextOffset = 0). These writes become `ALLOW_DUMP` (`OpenFileCtx.java:562-571`) and stay in `pendingWrites`, so each admitted context always has pending work and can never be evicted. S = 4 MiB per file.

Arithmetic:
- Admitted files = min(32, M): 4, 16, 32.
- Buffered bytes = 16, 64, 128 MiB.
- Files 0..M−1 fill the cache. For file M and later, CREATE's `put` returns false (all entries busy). Each WRITE then appends, `put` fails again, and the WRITE is answered with JUKEBOX.

**B2d. Observables and instruments.** After each file, print:
- `cache.size()`, the operand of the check;
- `admittedCreate = cache.get(h) != null` right after CREATE;
- `admittedWrite = cache.get(h) != null` after the writes;
- `pendingBytes` = Σ over created handles with a context of Σ `WriteCtx.getCount()` in `getPendingWritesForTest()`.

At the end:
- Mode A: heap used, as `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()` twice with a 1 s sleep. Take it before the first file (h0) and after the last (h1), and report Δheap = h1 − h0.
- Mode B: `du -sb` of the dump directory (from Java: sum of `File.length()` over the files in it) and its file count.
- Count of lines in the test log containing `Can't add new stream` or `Can't add more stream` (WriteManager:188 / RpcProgramNfs3:1018).

Not directly observable: the JUKEBOX reply itself, because with a null channel `Nfs3Utils.writeChannel` only logs (`Nfs3Utils.java:140-145`). It is inferred from `admittedWrite=false` and the log line.

Test skeleton (fill in imports as in `TestWrites`):
```java
package org.apache.hadoop.hdfs.nfs.nfs3;
public class TestMaxOpenFilesCap {
  static final int N = 32, K = 4, MB = 1 << 20;
  @Test public void heapCap4()  throws Exception { run(4,  false); }
  @Test public void heapCap16() throws Exception { run(16, false); }
  @Test public void heapCap64() throws Exception { run(64, false); }   // control
  @Test public void diskCap4()  throws Exception { run(4,  true); }
  @Test public void diskCap16() throws Exception { run(16, true); }
  @Test public void diskCap64() throws Exception { run(64, true); }    // control
  void run(int m, boolean dump) throws Exception {
    NfsConfiguration c = new NfsConfiguration();
    c.setInt(NfsConfigKeys.DFS_NFS_MAX_OPEN_FILES_KEY, m);
    c.setBoolean(NfsConfigKeys.DFS_NFS_FILE_DUMP_KEY, dump);
    String dumpDir = "/mydata/s4/unit-dump-M" + m;
    c.set(NfsConfigKeys.DFS_NFS_FILE_DUMP_DIR_KEY, dumpDir);
    c.setLong(NfsConfigKeys.DFS_NFS_STREAM_TIMEOUT_KEY, 600000);
    c.setInt("nfs3.mountd.port", 0); c.setInt("nfs3.server.port", 0);
    // proxy-user lines copied from TestWrites.testOOOWrites
    MiniDFSCluster cl = new MiniDFSCluster.Builder(c).numDataNodes(1).build();
    try {
      cl.waitActive();
      Nfs3 nfs3 = new Nfs3(c); nfs3.startServiceInternal(false);
      RpcProgramNfs3 nfsd = (RpcProgramNfs3) nfs3.getRpcProgram();
      OpenFileCtxCache cache = nfsd.getWriteManager().getOpenFileCtxCache();
      DFSClient dc = new DFSClient(DFSUtilClient.getNNAddress(c), c);
      FileHandle root = new FileHandle(dc.getFileInfo("/").getFileId(), Nfs3Utils.getNamenodeId(c));
      long h0 = gcUsed(); List<FileHandle> hs = new ArrayList<>();
      for (int i = 0; i < N; i++) {
        XDR x = new XDR();
        new CREATE3Request(root, "capM" + m + "-" + i, Nfs3Constant.CREATE_UNCHECKED, new SetAttr3(), 0).serialize(x);
        FileHandle h = nfsd.create(x.asReadOnlyWrap(), sh, new InetSocketAddress("localhost", 1234)).getObjHandle();
        hs.add(h); boolean ac = cache.get(h) != null;
        for (int k = 0; k < K; k++) {
          byte[] d = new byte[MB]; Arrays.fill(d, (byte) k);
          XDR w = new XDR();
          new WRITE3Request(h, (long) MB + (long) k * MB, MB, WriteStableHow.UNSTABLE, ByteBuffer.wrap(d)).serialize(w);
          nfsd.write(w.asReadOnlyWrap(), null, 1000 * i + k, sh, new InetSocketAddress("localhost", 1234));
        }
        long pend = 0;
        for (FileHandle f : hs) { OpenFileCtx o = cache.get(f);
          if (o != null) for (WriteCtx wc : o.getPendingWritesForTest().values()) pend += wc.getCount(); }
        System.out.printf("CAPROW m=%d i=%d size=%d admittedCreate=%b admittedWrite=%b pendingBytes=%d%n",
            m, i, cache.size(), ac, cache.get(h) != null, pend);
        assertTrue(cache.size() <= m);
      }
      long h1 = gcUsed();
      long du = 0; File[] fs = new File(dumpDir).listFiles();
      if (fs != null) for (File f : fs) du += f.length();
      System.out.printf("CAPSUM m=%d dump=%b size=%d dHeap=%d dumpBytes=%d dumpFiles=%d%n",
          m, dump, cache.size(), h1 - h0, du, fs == null ? 0 : fs.length);
      nfsd.getWriteManager().getOpenFileCtxCache().cleanAll();
    } finally { cl.shutdown(); }
  }
  static long gcUsed() throws InterruptedException {
    for (int j = 0; j < 2; j++) { System.gc(); Thread.sleep(1000); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
}
```
(`sh` is the mocked `SecurityHandler` returning the current user, as in `TestWrites.java:575-577`.)

**B2e. Procedure.**
1. Copy the tree and build, per B2a.
2. `mkdir -p /mydata/s4` and `rm -rf /mydata/s4/unit-dump-M*`.
3. Add the test file.
4. Run `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestMaxOpenFilesCap 2>&1 | tee /mydata/s4/unit.log`.
5. `grep -E 'CAPROW|CAPSUM' hadoop-hdfs-project/hadoop-hdfs-nfs/target/surefire-reports/*TestMaxOpenFilesCap-output.txt`.
6. `grep -c "Can't add" ` the same output file.
7. Remove `/mydata/s4/unit-dump-M*`.

**B2f. Predictions.**

| M | size() after file 31 | admitted files | pendingBytes (Mode A) | Δheap (Mode A) | dump bytes / files (Mode B) |
|---|---|---|---|---|---|
| 4 | 4 | 4 (i=0..3) | 16 MiB (16 777 216) | 16 MiB ± 25 % | ≈16 MiB / 4 files (each 4 MiB) |
| 16 | 16 | 16 | 64 MiB | 64 MiB ± 25 % | ≈64 MiB / 16 |
| 64 (control) | 32 | 32 | 128 MiB | 128 MiB ± 25 % | ≈128 MiB / 32 |

- `size()` rises by 1 per file until it equals M, then stays at M. `admittedCreate`/`admittedWrite` are false for every i ≥ M.
- Number of "Can't add" lines for M < N: (N − M) × (1 + K) = 140 (M=4) and 80 (M=16): one at CREATE plus one per WRITE.
- Mode B, heap: with dump on, every 1 MiB write reaches the 1 MiB watermark and is dumped, so in-heap pendingBytes should be ≈ 0 to 1 MiB per context. `pendingBytes` (which counts `getCount()`, including dumped entries) still equals Mode A.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `size()` ≤ M at every row, flat at M from i = M−1 on; pendingBytes / dump bytes = M × 4 MiB for M < N, and 128 MiB for M = 64 | Claim confirmed: buffered bytes follow the cap |
| `size()` > M at any row, or pendingBytes / dump bytes > M × 4 MiB for M < N | Claim wrong: the cap does not bound the holders |
| Same pendingBytes / dump bytes for M = 4, 16 and 64 | Claim wrong: usage does not follow the knob |
| M = 64 control does not reach ≈128 MiB | Workload broken (writes not buffered, e.g. treated as sequential); not confirmed either way |
| Contexts for i ≥ M are admitted because earlier ones were evicted | Eviction happened. Pending work was lost, or contexts were idle ≥ 10 s: check that the hole exists and the loop is fast; not confirmed |
| `IllegalStateException` from line 121 | The invariant check fired. Only expected if M < 0; otherwise this is a bug, which would also refute the trace |

**B2h. Controls.**
- M = 64 > N is the non-binding control.
- The hole at offset 0 guarantees pending work, so eviction cannot hide admissions.
- `nfs.stream.timeout` = 10 min rules out the StreamMonitor removing entries.
- Δheap is measured after GC and against a baseline taken after cluster start.
- The independent operand count (`pendingBytes`) does not depend on GC noise.
- Mode B separates disk from heap.

### B3. Cluster tier

**B3a. Environment and build.**
- Host: one Linux host. Daemons:
  - HDFS NameNode and DataNode, pseudo-distributed;
  - the NFS gateway `nfs3`;
  - an RPC port mapper;
  - a kernel NFSv3 client mount.
  - No YARN.
- Root is needed for portmap registration and `mount`.
- Build: from the local copy, `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`. Unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/s4/hadoop`, and set `HADOOP_HOME` to it.
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`;
  - `hadoop.tmp.dir=/mydata/s4/tmp`;
  - `hadoop.proxyuser.$USER.groups=*` and `hadoop.proxyuser.$USER.hosts=*`, where `$USER` is the gateway's run user (HdfsNfsGateway.md:42-60).
- `hdfs-site.xml`:
  - `dfs.replication=1`;
  - `dfs.namenode.name.dir=/mydata/s4/nn` and `dfs.datanode.data.dir=/mydata/s4/dn`;
  - `nfs.dump.dir=/mydata/s4/nfs-dump`;
  - `nfs.file.dump` (knob);
  - `nfs.max.open.files` (knob);
  - `nfs.stream.timeout=600000`.
- `hadoop-env.sh`:
  - `HADOOP_LOG_DIR=/mydata/s4/logs` and `HADOOP_PID_DIR=/mydata/s4/pid`;
  - `HADOOP_SECURE_LOG_DIR=/mydata/s4/logs` and `HADOOP_SECURE_PID_DIR=/mydata/s4/pid`;
  - `HDFS_NFS3_OPTS="-Xms1g -Xmx1g -XX:NativeMemoryTracking=summary"`.
- Port mapper, preferred route. Use the system rpcbind and start the gateway as root with `HDFS_NFS3_SECURE_USER=$USER` (HdfsNfsGateway.md:227). This needs `jsvc` (`apt-get install -y jsvc`, `JSVC_HOME=/usr/bin` in `hadoop-env.sh`). It keeps the system rpcbind running, which matters on hosts that have NFS client mounts of their own (check with `findmnt -t nfs,nfs4`).
- Port mapper, fallback: only on a host with no NFS mounts of its own, stop the system rpcbind and use `sudo $HADOOP_HOME/bin/hdfs --daemon start portmap` (HdfsNfsGateway.md:204-211), then restore rpcbind at cleanup.
- Pre-check: `rpcinfo -p localhost` shows no `100003`/`100005` (no kernel NFS server), and ports 2049/4242 are free (`ss -ltnu`). If either is taken, use another host rather than stopping a shared service.
- Disk: `/mydata` needs ≥ 2 GiB free.

**B3b. Knobs.**
- `nfs.max.open.files` M ∈ {8, 16, 64}, in `hdfs-site.xml`. Restart `nfs3` after each change; the dump dir is cleared at start (`RpcProgramNfs3.java:213-214`).
- `nfs.file.dump`:
  - `false` is run H: heap holds the buffered data;
  - `true` is run D: dump files hold it.
- N = 32 writers is fixed. M = 64 is the non-binding control.

**B3c. Workload.**
- Mount: `sudo mkdir -p /mnt/s4nfs && sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync,rsize=1048576,wsize=1048576 localhost:/ /mnt/s4nfs`.
- Create the HDFS directory: `hdfs dfs -mkdir -p /s4 && hdfs dfs -chmod 777 /s4`.
- Writer script `/mydata/s4/holewriter.py`, one process per file. It uses O_DIRECT so each 1 MiB `pwrite` becomes one WRITE3 RPC at the stated offset:
```python
#!/usr/bin/env python3
# holewriter.py <path> <hole_bytes> <data_bytes> <release_flag_file>
import os, sys, mmap, time
path, hole, size, rel = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
CH = 1 << 20
buf = mmap.mmap(-1, CH); buf.write(b'x' * CH)           # page-aligned for O_DIRECT
fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_DIRECT, 0o644)
t0 = time.time()
for off in range(hole, hole + size, CH):                 # data after the hole only
    os.pwrite(fd, buf, off)
print(f"HELD {path} {time.time()-t0:.1f}s", flush=True)
while not os.path.exists(rel):
    time.sleep(1)
hb = mmap.mmap(-1, CH); hb.write(b'h' * CH)
for off in range(0, hole, CH):                           # fill the hole -> gateway drains
    os.pwrite(fd, hb, off)
os.fsync(fd); os.close(fd)
print(f"DONE {path}", flush=True)
```
- Per file: hole H = 1 MiB, data S = 8 MiB at offsets 1..9 MiB. Start the 32 writers 0.5 s apart.
  - Writers 0..M−1 get contexts and return `HELD` within seconds. Out-of-order WRITEs are acknowledged at once (`OpenFileCtx.java:655-679`), and COMMITs return `COMMIT_SPECIAL_SUCCESS` because of the hole (`OpenFileCtx.java:874-887`, `nfs.large.file.upload` default true).
  - Writers M..31 have their WRITEs answered with JUKEBOX. The kernel retries about every 5 s, so they block in `pwrite` and never print `HELD`.
- Arithmetic:
  - Run H heap buffered = min(32, M) × 8 MiB: 64, 128 and 256 MiB. This fits a 1 GiB gateway heap.
  - Run D dump bytes ≈ the same: 64, 128 and 256 MiB.
- Measurement window: 120 s after the last writer starts. That is well under the 600 s stream timeout (A3.4). Then touch the release file so everything drains and closes.

**B3d. Observables and instruments.** All are taken at t = 120 s, as gateway user (`P=$(jps | awk '/Nfs3/{print $1}')`; under jsvc, use `pgrep -u $USER -f 'org.apache.hadoop.hdfs.nfs.nfs3'`):
1. Live context count: `jcmd $P GC.class_histogram | grep -E 'nfs3\.OpenFileCtx$|nfs3\.WriteCtx$'`. This does a full GC and counts live objects only.
2. Heap: `jcmd $P GC.run; sleep 2; jcmd $P GC.heap_info`, plus `curl -s 'http://localhost:50079/jmx?qry=java.lang:type=Memory'` (`HeapMemoryUsage.used`). Measure at t = 0 (before any writer, baseline) and at t = 120 s.
3. Streams and threads: `jstack $P | grep -c 'DataStreamer for file'`, and `jcmd $P VM.native_memory summary | grep -A2 Thread`.
4. Disk: `du -sb /mydata/s4/nfs-dump` and `ls /mydata/s4/nfs-dump | wc -l`, sampled every 10 s.
5. Writer progress: the count of `HELD` lines in the writer logs.
6. Gateway log `/mydata/s4/logs/*nfs3*.log`: counts of `Can't add new stream` and `No eviction candidate`.
7. After release: `hdfs dfs -du -s /s4` = 32 × 9 MiB, which confirms the data was not lost.

Cannot be observed directly: the JUKEBOX replies themselves. They are inferred from (5) and (6); optionally `tcpdump -i lo port 2049 -w /mydata/s4/nfs.pcap` decodes them.

**B3e. Procedure.** For each run, H (dump false) then D (dump true), and each M in {8, 16, 64}:
1. `hdfs namenode -format -force` (first run only), then `start-dfs.sh`, then `hdfs dfsadmin -safemode wait`.
2. Write `hdfs-site.xml` with M and `nfs.file.dump`, then start the gateway:
   - preferred: `sudo -E env HDFS_NFS3_SECURE_USER=$USER JSVC_HOME=/usr/bin $HADOOP_HOME/bin/hdfs --daemon start nfs3`;
   - fallback: `sudo .../hdfs --daemon start portmap`, then `hdfs --daemon start nfs3`.
3. Check `rpcinfo -p localhost` shows 100003 and 100005, and `showmount -e localhost` lists `/`. Then mount per B3c.
4. `hdfs dfs -rm -r -f /s4; hdfs dfs -mkdir /s4; hdfs dfs -chmod 777 /s4`, then `rm -f /mydata/s4/release`.
5. Take the baseline per B3d (2) and (3).
6. `for i in $(seq 0 31); do python3 /mydata/s4/holewriter.py /mnt/s4nfs/s4/f$i $((1<<20)) $((8<<20)) /mydata/s4/release > /mydata/s4/w$i.log 2>&1 & sleep 0.5; done`.
7. Wait 120 s after the last start, then take all B3d instruments.
8. `touch /mydata/s4/release`, then `wait` for all writers (with JUKEBOX retries, allow up to 3 min). Check `hdfs dfs -du -s /s4`.
9. `sudo umount /mnt/s4nfs`, then `sudo -E ... hdfs --daemon stop nfs3`. In the fallback, also stop portmap and restart the system rpcbind.

The next M needs a restart of `nfs3` only; HDFS stays up.

**B3f. Predictions.** At t = 120 s, with N = 32 and S = 8 MiB:

| M | live OpenFileCtx | HELD writers | DataStreamer threads | Run H: Δheap after GC | Run D: dump dir bytes / files | "Can't add new stream" lines |
|---|---|---|---|---|---|---|
| 8 | 8 | 8 | 8 (±1 transient) | ≈64 MiB (55–80) | ≈64 MiB (≥ 8 × 7 MiB, ≤ 8 × 8 MiB) / 8 | grows ≈ 24 per 5 s |
| 16 | 16 | 16 | 16 (±1) | ≈128 MiB (110–155) | ≈128 MiB / 16 | ≈ 16 per 5 s |
| 64 (control) | 32 | 32 | 32 | ≈256 MiB (220–300) | ≈256 MiB / 32 | 0 |

- Live `WriteCtx` count ≈ min(32, M) × 8.
- Run D heap Δ ≤ min(32, M) × ~1 MiB.
- After release, all runs end with `/s4` = 32 × 9 MiB, and the dump dir is empty once the streams close (dump files deleted in cleanup, `OpenFileCtx.java:1263-1273`).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Context count, HELD writers, Δheap (H) and dump bytes (D) all scale as min(32, M); flat beyond M | Claim confirmed |
| Live OpenFileCtx or HELD writers > M + 1 at any sample with M < 32 | Claim wrong: the cap does not bound the holders |
| Δheap (H) or dump bytes (D) ≫ M × 8 MiB for M < 32, e.g. near 256 MiB at M = 8 | Claim wrong: buffered data is held outside the capped contexts |
| Same Δheap / dump bytes at M = 8 and M = 64 | Claim wrong: usage does not follow the knob |
| M = 64 control does not reach ≈ 32 contexts / ≈ 256 MiB | Workload does not buffer as designed (e.g. kernel did not issue the O_DIRECT writes at the stated offsets); not confirmed |
| HELD writers > M because contexts were evicted or timed out (log `Evict stream ctx` at DEBUG, or `Fail pending write`) | Window too long or pending work missing; not confirmed, so rerun with a shorter window |

**B3h. Controls.**
- Baseline heap is taken before any writer, and every heap reading is taken after a full GC.
- The M = 64 non-binding control shows the same workload moves usage.
- The run pair H/D attributes the bytes to heap vs disk, and `WriteCtx` counts tie them to the buffered writes.
- The 120 s window is far below `nfs.stream.timeout`, so timeouts do not remove contexts.
- The post-release `hdfs dfs -du` shows the blocked writers' data arrives later, so it was not silently dropped.
- The DataStreamer thread count ties the context count to real streams.

**B4. Risks and cleanup.**
- Root use is limited to rpcbind/portmap registration and `mount`. Do not stop the system rpcbind on a host with NFS client mounts (`findmnt -t nfs,nfs4`); use the jsvc route or another host.
- Always unmount `/mnt/s4nfs` before stopping `nfs3`. A hung mount can be cleared with `sudo umount -f -l /mnt/s4nfs`.
- Kill leftover writers with `pkill -f holewriter.py`. A writer blocked on JUKEBOX after the gateway stops needs the unmount first.
- Stop the daemons: `hdfs --daemon stop nfs3` (with sudo/jsvc as started), `hdfs --daemon stop portmap` (fallback only, then `sudo systemctl start rpcbind`), then `stop-dfs.sh`. `jps` must show no `NameNode`, `DataNode`, `Nfs3` or `Portmap`, and `pgrep -f jsvc` must be empty.
- All data and logs stay under `/mydata/s4` (under 2 GiB). Remove it with `rm -rf /mydata/s4/{nn,dn,tmp,nfs-dump,logs,pid,unit-dump-M*}`.
- Ports used: 9000, 9866/9867/9864, 9870, 2049, 4242, 111, and 50079 (NFS HTTP).
- The unit tier starts a MiniDFSCluster under `target/test/data` of the local copy. `cluster.shutdown()` in `finally` stops it. Check `jps` for stray surefire JVMs.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java (lines 69-400, 505-720, 770-960, 1020-1030, 1215-1290)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java (lines 55-240)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteCtx.java (lines 150-205)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java (lines 195-220, 985-1040, grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java (lines 140-160)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestOpenFileCtxCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestWrites.java (lines 440-640)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java (grep)
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (lines 2265-2340)
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md (grep, lines 40-60, 120-140, 200-282)
- hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs (lines 60-64, 183-201)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DataStreamer.java (grep, 664/680)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSOutputStream.java (grep, 795-796)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/client/HdfsClientConfigKeys.java (grep, 408-409)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java (lines 45-65)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java (lines 140-160)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/portmap/Portmap.java (grep)
- hadoop-common-project/hadoop-common/src/main/conf/hadoop-env.sh (grep, 330-351)
- hadoop-project/pom.xml (grep, 187, 2469)
- https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html (same content as the in-tree HdfsNfsGateway.md; cited, not fetched)

## D. Stage-4 feedback

none yet
