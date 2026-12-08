# RpcCallCache_maxEntries — verification solution  <!-- file: cases/RpcCallCache_maxEntries-removeEldestEntry-maxEntries--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`RpcProgramNfs3.java:217`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L217) (`rpcCallCache = new RpcCallCache("NFS3", 256);`, in the `RpcProgramNfs3` constructor). That line holds no `if`. It passes the hard-coded limit. The check that enforces it, used here as the main enforcement point, is the comparison in helper method `RpcCallCache...removeEldestEntry`: [`RpcCallCache.java:120`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java#L120) (`return RpcCallCache.this.size() > maxEntries;`) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The literal 256 limits the NFS gateway's duplicate-request cache (one entry per non-idempotent NFSv3 call, each holding a serialized reply buffer) to 256 entries, and evicts the oldest entry on every insert past the limit. The cache's heap is therefore bounded at about 256 × (≤ ~1 KB). Without the limit, the cache would grow by one entry per CREATE/MKDIR/REMOVE/RENAME/... for the life of the gateway. |
| Ground | — |

> Naming parts: `[constraint]` = `RpcCallCache_maxEntries`. The limit is the integer literal `256` at RpcProgramNfs3.java:217, and the first variable it is bound to is the constructor parameter `maxEntries` (RpcCallCache.java:108). The bare name `maxEntries` is also used in `HarFileSystem`, `SerialNumberManager`, `SnapshotDiffListingInfo` and `OBSFileSystem`, so it is qualified with its class. `[function]` = `removeEldestEntry`, the main enforcement point instead of the given line, as explained above. `[operand]` = `maxEntries`.

## A. Constraint trace

**A1. The constraint.**
- *Name:* the cache-capacity limit of the NFSv3 RPC duplicate-request cache. It is the literal `256` at [`RpcProgramNfs3.java:217`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L217), bound to the `final int maxEntries` parameter declared at [`RpcCallCache.java:108`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java#L108). The anonymous `LinkedHashMap` subclass captures that parameter (RpcCallCache.java:114-122).
- *Kind:* hard-coded constant (a literal). No configuration key, JVM property or `*-default.xml` entry exists. `grep "new RpcCallCache"` over the tree finds only this call site in main code (tests use 10/100 in `TestRpcCallCache.java`).
- *Unit:* number of cache entries (one entry per `(client InetAddress, xid)` pair).
- *Default:* 256. No other source exists, so nothing conflicts.
- *How it can be set:* not settable without changing the code. It is fixed when the `Nfs3` gateway process starts (RpcProgramNfs3 constructor, RpcProgramNfs3.java:171-219). A change needs a code change, a rebuild and a gateway restart. `RpcCallCache.java:109-112` rejects values `<= 0`.
- *Who reads it:* the HDFS NFS gateway daemon (`hdfs --daemon start nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`, `hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs:183-189`). The `mountd` program in the same process (`RpcProgramMountd`) does not use an `RpcCallCache`, and neither does the separate `portmap` daemon.

**A2. What it caps.** It caps **NFS gateway JVM heap** held by the duplicate-request cache `RpcProgramNfs3.rpcCallCache` (field at RpcProgramNfs3.java:166). The compared quantity is `RpcCallCache.this.size()` = `map.size()` (RpcCallCache.java:120, 172-174), the number of cached `(ClientRequest → CacheEntry)` mappings. Each mapping keeps reachable:
- a `LinkedHashMap.Entry`;
- a `ClientRequest` (the `InetAddress` reference plus the `int xid`, RpcCallCache.java:73-84);
- a `CacheEntry`;
- once the call completes, an `RpcResponse` (RpcResponse.java, a netty `DefaultAddressedEnvelope`) wrapping a netty `ByteBuf` around a read-only view of the reply `XDR`'s backing `ByteBuffer` (RpcProgramNfs3.java:2294-2297; XDR.java:87-98).

The XDR backing array starts at 256 B (XDR.java:43, 66-68) and doubles when a write does not fit (XDR.java:204-218). The view shares the whole array, so the full 256 B or 512 B array stays reachable even after netty has written the reply. Only the eight non-idempotent procedures are cached: CREATE, MKDIR, SYMLINK, MKNOD, REMOVE, RMDIR, RENAME, LINK (`Nfs3Constant.java:44-51`, `isIdempotent=false`; RpcProgramNfs3.java:2307-2311). Their replies are fixed-shape: status, optional file handle (≤ 64 B, Nfs3Constant `NFS3_FHSIZE`), attributes and wcc data. They carry no variable-size payload, so each entry's footprint is bounded at roughly 0.4–1 KB. A rough 64-bit compressed-oops estimate:
- 256/512 B array plus header;
- about 40 B `LinkedHashMap.Entry`, 24 B `ClientRequest`, 16 B `CacheEntry`, about 24 B `RpcResponse`;
- about 50–100 B of netty and `ByteBuffer` view wrappers;
- a share of the hash table.

At the limit, the cache's heap is therefore at most about 256 × ~1 KB ≈ ≤ 0.25 MB.

**A3. Mechanism.**
1. At gateway start, `RpcProgramNfs3` builds `new RpcCallCache("NFS3", 256)` ([`RpcProgramNfs3.java:217`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L217)). The constructor validates `maxEntries > 0` (RpcCallCache.java:109-112) and creates an insertion-ordered `LinkedHashMap` (default constructor, so `accessOrder=false`) with an overridden `removeEldestEntry` (RpcCallCache.java:114-122).
2. Each NFSv3 call arrives in `handleInternal` (RpcProgramNfs3.java:2161). For a non-idempotent procedure (`if (!isIdempotent(rpcCall))`, RpcProgramNfs3.java:2193), it calls `rpcCallCache.checkOrAddToCache(client, xid)` (RpcProgramNfs3.java:2194-2195):
   - under `synchronized(map)`, `map.get(req)`;
   - if absent, `map.put(req, new CacheEntry())` (RpcCallCache.java:155-166).
3. `LinkedHashMap.put` of a new key calls `afterNodeInsertion`, which calls `removeEldestEntry(eldest)`. **The check** [`RpcCallCache.java:120`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java#L120), `return RpcCallCache.this.size() > maxEntries;`, decides:
   - **true** (the size is now `maxEntries + 1`): the eldest *inserted* entry is removed, whether it is completed or still in progress, and its response buffer becomes garbage. The size returns to `maxEntries`.
   - **false**: the new entry is kept and the map grows by one.
4. If the entry was already present, the reply comes from the cache or the retransmission is dropped (RpcProgramNfs3.java:2196-2208). Nothing is added.
5. After the procedure runs, the reply is serialized into a fresh `XDR` (RpcProgramNfs3.java:2168, 2293-2296), and `rpcCallCache.callCompleted(client, xid, rsp)` (RpcProgramNfs3.java:2300-2302) stores the `RpcResponse` into the existing `CacheEntry` (RpcCallCache.java:139-146). This does not change the size.

*Bypass and overshoot:*
- Transiently `maxEntries + 1` entries exist inside `put`, so the overshoot is one entry.
- The limit counts entries, not bytes. The bytes stay bounded only because reply sizes are fixed-shape (A2).
- The cache is one global map for all clients, not a per-client map.
- Async WRITE/COMMIT, which return `null` (RpcProgramNfs3.java:2286-2290), are idempotent and never enter the cache.
- Unknown procedure numbers count as idempotent (RpcProgramNfs3.java:2310) and are not cached.
- Side effect, not a memory issue: suppose more than 256 other non-idempotent calls are inserted between one call's `checkOrAddToCache` and its `callCompleted`, for example with many concurrent clients. Then that call's entry has been evicted, and `callCompleted` dereferences `null` at RpcCallCache.java:145 (NPE). The cache stays bounded in that case.

**A4. Other consumers.** Other sources of NFS gateway heap and disk, all outside this limit:
- the open-stream cache `OpenFileCtxCache` (`nfs.max.open.files`, default 256, NfsConfigKeys.java:41-42), with per-stream pending write data held in memory or dumped to disk under `nfs.dump.dir` (`nfs.file.dump`/`nfs.dump.dir`, NfsConfigKeys.java:29-32; enabled at RpcProgramNfs3.java:201-215);
- `DFSClientCache` (per-user DFSClients and input streams);
- the `NfsExports` access cache (NfsExports.java:146-157);
- the `ShellBasedIdMapping` uid/gid maps;
- netty channel buffers;
- the request copy `byte[] data` made per call (RpcProgramNfs3.java:2165-2166).

None of these is in `rpcCallCache`.

**A5. Evidence beyond the source.**
- In-tree unit test `hadoop-common-project/hadoop-nfs/src/test/java/org/apache/hadoop/oncrpc/TestRpcCallCache.java:103-138` (`testCacheFunctionality`): 20 entries into a cache of 10 leave exactly the last 10, in insertion order.
- The class Javadoc (RpcCallCache.java:28-43) describes the duplicate-request semantics.
- NFS gateway deployment docs: `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md` (portmap, mount and proxy-user setup), published at https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html.
- JDK `LinkedHashMap.removeEldestEntry` contract: https://docs.oracle.com/javase/8/docs/api/java/util/LinkedHashMap.html#removeEldestEntry-java.util.Map.Entry-.

## B. Verification solution

**B1. Claim under test.** The number of entries in the NFS gateway's `RpcProgramNfs3.rpcCallCache` never exceeds the configured maximum (256 in the shipped code). After N ≫ 256 non-idempotent NFSv3 calls, the heap the cache retains stays flat at about ≤ 256 × ~1 KB. With the limit raised, or effectively removed, the same workload makes both the entry count and the retained heap grow linearly in N.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8 (or 11 to run), Maven 3.3+.
- Copy the tree to local disk first, for example `rsync -a ~/hadoop-3.4.2/ /mydata/s4-rcc/src/`, and never build in the shared copy.
- Build the module and its dependencies: `cd /mydata/s4-rcc/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- Test source: a new file `hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcCallCacheBound.java` in the copy. It goes in this package so that it can use the package-private/`@VisibleForTesting` members the existing `TestRpcProgramNfs3` uses.
- Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestRpcCallCacheBound -DargLine="-Xmx1g -XX:+UseParallelGC"`. `argLine` replaces the surefire default. If the module's pom sets an `argLine` the run needs, keep its other flags too.

**B2b. Knobs.** The cache limit K, set in the test by replacing the private final field `RpcProgramNfs3.rpcCallCache` through reflection (`Field f = RpcProgramNfs3.class.getDeclaredField("rpcCallCache"); f.setAccessible(true); f.set(nfsd, new RpcCallCache("NFS3", K));`). This works for a non-static final instance field on JDK 8/11. The values:

| K | Why |
|---|---|
| 16 | Small: shows the bound follows the parameter. |
| 256 | Shipped value. Run once with the original cache object untouched, without replacement, and once replaced with 256 as a sanity check. |
| 4096 | Large but bounded. |
| `Integer.MAX_VALUE` | Effectively uncapped: the positive control. |

**B2c. Workload.**
- Start a `MiniDFSCluster` (1 DN) and an in-JVM `Nfs3`, copying `TestRpcProgramNfs3.setup()` (TestRpcProgramNfs3.java:124-169): proxy-user `*` for the current user, `nfs3.server.port=0`, `nfs3.mountd.port=0`, `dfs.nfs.exports.allowed.hosts="* rw"`, `nfs.dump.dir` set to a temporary directory under the test dir, then `nfs.startServiceInternal(false)` (no portmap).
- Drive calls through **`nfsd.handleInternal(ctx, info)`**, the only path that touches the cache. Do not call `nfsd.mkdir(...)` directly: that path bypasses the cache.
  - `ctx` = `Mockito.mock(ChannelHandlerContext.class)`.
  - `info` = `new RpcInfo(RpcCall.getInstance(xid, Nfs3Constant.PROGRAM, Nfs3Constant.VERSION, proc, cred, new VerifierNone()), Unpooled.wrappedBuffer(body.getBytes()), ctx, null, new InetSocketAddress("127.0.0.1", 4000))`.
  - `cred` = `new CredentialsSys()` with `setUID`/`setGID` set to the uid/gid of the user running the test (`id -u`, `id -g`).
  - Reuse one `InetSocketAddress` object for all calls.
- Phase R (the bulk run, which leaves the NameNode unchanged): N = 50,000 `REMOVE` calls (`REMOVE3Request(new FileHandle(dirId, namenodeId), "nx" + i)` serialized into `body`), with unique `xid = i` for i = 1..N, on names that do not exist under `/tmp/rcc`. Each reply is `NFS3ERR_NOENT` (RpcProgramNfs3.java:1210), and every reply is cached whatever its status (RpcProgramNfs3.java:2300-2302). 50,000 ≫ 4096 > 256 > 16. In the uncapped control, 50,000 × ~0.5–1 KB ≈ 25–50 MB, which is well above heap-measurement noise.
- Phase M (realism): 1,000 `MKDIR` calls (`MKDIR3Request(dirHandle, "d" + i, new SetAttr3())`), xids continuing after phase R, then 1,000 `RMDIR` calls. This is 2,000 calls, more than 256.
- Negative control: 50,000 `GETATTR` calls (idempotent) with unique xids.

**B2d. Observables and instruments.**
- (1) The operand: `rpcCallCache.size()`, read through the same reflected field, sampled after calls 1, 10, 100, 255, 256, 257, 1000, 10000 and N.
- (2) Contents: iterate `cache.iterator()` (RpcCallCache.java:180-183). Check that the remaining keys are exactly the last min(N, K) xids in order, and that every value `isCompleted()`.
- (3) Retained heap: before the phase and after it, call `System.gc()` 3× with 200 ms sleeps, then read `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`. Report the delta. Optional, more exact: add `org.openjdk.jol:jol-core` as a test dependency in the copy's pom and record `GraphLayout.parseInstance(cacheMapField.get(cache)).totalSize()`. Subtract the same measure on an empty cache, because objects shared with others, such as netty's allocator, appear in both.
- (4) Instance counts: in a test hook after each phase, `jcmd <surefire pid> GC.class_histogram | grep -E 'RpcCallCache\$(CacheEntry|ClientRequest)|oncrpc\.RpcResponse'`. Or have the test print the pid and pause 30 s.
- *Not directly observable:* exact per-entry bytes, because the netty wrapper class depends on netty 4.1.118's `Unpooled.wrappedBuffer` path for a read-only heap `ByteBuffer`. The delta/JOL totals cover this.

**B2e. Procedure.**
1. Copy the tree and build (B2a).
2. Write `TestRpcCallCacheBound`: a `@BeforeClass` copied from `TestRpcProgramNfs3`, a helper `send(proc, xid, XDR body)`, and one `@Test` per K. Each test:
   - creates `/tmp/rcc` with `hdfs.mkdirs`;
   - gets `dirId` from `nn.getRpcServer().getFileInfo("/tmp/rcc").getFileId()` and `namenodeId = Nfs3Utils.getNamenodeId(config)`;
   - installs the cache with limit K;
   - records the baseline heap;
   - runs phase R, sampling `size()`;
   - records the heap and instance counts;
   - runs phase M, then the GETATTR negative control on a fresh cache, checking that `size()` stays 0.
3. Log the readings as `K, N, size, heapDeltaBytes, jolBytes`, one line per sample.
4. Run with `mvn ... test -Dtest=TestRpcCallCacheBound`.
5. Assertions to encode: `size() == min(n, K)` at every sample; the keys are the last min(N, K) xids.

**B2f. Predictions.**

| K | `size()` after n calls | heap delta after N = 50,000 |
|---|---|---|
| 16 | min(n, 16): 16 from n = 16 on | ≈ 0; < 1 MB, below noise |
| 256 (shipped) | min(n, 256): exactly 256 from n = 256 on, also at n = 257, 1000, 10000, 50000 | < 1 MB. JOL ≈ 256 × 0.4–1 KB ≈ 0.1–0.25 MB |
| 4096 | min(n, 4096) | about 2–4 MB. JOL ≈ 4096 × 0.4–1 KB |
| `Integer.MAX_VALUE` | n | ≈ 20–50 MB, rising linearly with n (≈ 0.4–1 KB per call) |

- JOL bytes for K = 256 should equal the K = 256 per-entry figure × 256, within about 10%. The per-entry figure is the uncapped JOL total ÷ 50,000.
- Phase M gives the same relation: `size() = min(2000, K)`.
- The GETATTR control gives `size() = 0` for every K.
- **The claim is wrong if** `size()` ever exceeds K + 1, or if at K = 256 the heap delta grows with N the way the uncapped control does.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `size() = min(n, K)` for all K, and heap delta and JOL flat at about K × per-entry while the uncapped control grows linearly | Claim confirmed: the limit caps the cache's heap. |
| `size()` > K + 1 for any finite K | Claim refuted: the check does not bound the map. |
| `size()` ≤ K, but the K = 256 heap delta rises roughly linearly with N | Claim refuted for memory: something reachable per call escapes eviction, for example responses retained elsewhere. Inspect with a heap dump. |
| The uncapped control does not grow with N | Not confirmed: the workload is not reaching the cache (for example the calls were rejected before line 2193, or `handleInternal` was not used). Fix the harness. |
| Any `size()` > 0 in the GETATTR control | The idempotency trace is wrong (A3 step 2). Re-examine. |
| NPE in `callCompleted` | Only possible with concurrency, which this test does not have. Report it as a harness or ordering issue, not as a bound failure. |

**B2h. Controls.**
- Positive control: K = `Integer.MAX_VALUE` with the same calls.
- Negative control: idempotent GETATTR.
- The untouched shipped-object run against the reflected-256 run shows that the reflection itself changes nothing.
- The REMOVE-on-non-existent-name bulk phase keeps NameNode heap (in the same JVM) unchanged, so the heap delta is not inflated by namespace growth.
- One reused client address, so no per-call `InetAddress` objects.
- Unique xids, so no cache hits.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host (pseudo-distributed) with **sudo** for portmap and `mount`, and the `nfs-common` (Debian/Ubuntu) or `nfs-utils` (RHEL) client package installed.
- Build from a local copy: `rsync -a ~/hadoop-3.4.2/ /mydata/s4-rcc/src-stock/ && cd /mydata/s4-rcc/src-stock && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`. Unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/s4-rcc/stock/`.
- Patched variant, used only for the knob and the positive control:
  - copy the tree again to `/mydata/s4-rcc/src-patch/`;
  - change RpcProgramNfs3.java:217 to `rpcCallCache = new RpcCallCache("NFS3", Integer.getInteger("nfs3.test.rpccallcache.max", 256));`;
  - `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`;
  - copy the stock distribution to `/mydata/s4-rcc/patched/`, and replace its `hadoop-hdfs-nfs-3.4.2.jar` (`find /mydata/s4-rcc/patched -name 'hadoop-hdfs-nfs-3.4.2.jar'`) with `src-patch/hadoop-hdfs-project/hadoop-hdfs-nfs/target/hadoop-hdfs-nfs-3.4.2.jar`.
  - With no `-D`, the patched variant behaves exactly like stock (256).
- Daemons: NameNode and DataNode (`start-dfs.sh`), Hadoop `portmap` (root), and the NFS gateway `nfs3` (as the non-root user `$U` who started HDFS). YARN is not needed.
- `etc/hadoop/hadoop-env.sh`:
  - `export HADOOP_LOG_DIR=/mydata/s4-rcc/logs`
  - `export HADOOP_PID_DIR=/mydata/s4-rcc/pids`
  - `export HDFS_NFS3_OPTS="-Xmx1g -XX:+UseParallelGC"`. In the patched variant, append `-Dnfs3.test.rpccallcache.max=<K>`.
  - `export HDFS_PORTMAP_OPTS="-Xmx256m"`
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`
  - `hadoop.tmp.dir=/mydata/s4-rcc/tmp`
  - `hadoop.proxyuser.$U.hosts=*`
  - `hadoop.proxyuser.$U.groups=*`
- `hdfs-site.xml`:
  - `dfs.replication=1`
  - `dfs.namenode.name.dir=/mydata/s4-rcc/nn`
  - `dfs.datanode.data.dir=/mydata/s4-rcc/dn`
  - `nfs.dump.dir=/mydata/s4-rcc/nfs-dump`
  - `nfs.exports.allowed.hosts=127.0.0.1 rw`
  - `dfs.namenode.accesstime.precision=3600000` (as the gateway doc recommends)
- Disk: < 1 GB under `/mydata/s4-rcc/` (local disk) besides the build.

**B3b. Knobs.**
- The limit K is not settable in the stock build. Primary run: stock, K = 256.
- Patched-variant runs: K = 16, 256 (equivalence with stock), 4096, and 10,000,000 (effectively uncapped: the positive control).
- K is set through `HDFS_NFS3_OPTS` and needs a gateway restart (`hdfs --daemon stop nfs3; hdfs --daemon start nfs3`). There is no refresh.

**B3c. Workload.**
- Over the kernel NFSv3 client mount `/mnt/rcc` (`sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync localhost:/ /mnt/rcc`, as in HdfsNfsGateway.md:280), run as user `$U`:

  `python3 -c 'import os,sys; d=sys.argv[1]; s=int(sys.argv[2]); n=int(sys.argv[3]); [os.mkdir("%s/d%d"%(d,i)) for i in range(s,s+n)]' /mnt/rcc/rcc <start> <count>`

  Each `os.mkdir` sends one LOOKUP (idempotent) and one MKDIR (non-idempotent).
- Create the directory `/rcc` beforehand with `hdfs dfs -mkdir /rcc && hdfs dfs -chown $U /rcc`, not through NFS, so that every cached call comes from the loop.
- Measure after each step, so that the cumulative MKDIR count after the steps is n = 100, 256, 300, 1,000, 20,000 and 100,000.
- At 100,000 calls the uncapped control should retain ≈ 40–100 MB, within `-Xmx1g`.
- At an expected few hundred to a few thousand MKDIRs per second, a run lasts minutes.
- Then remove the directories with `hdfs dfs -rm -r -skipTrash /rcc`. Removing them through NFS would add 100,000 RMDIR calls; this can optionally be done as phase 2 of the workload.

**B3d. Observables and instruments.** `$P` = gateway pid (`jps | grep Nfs3`).
- (1) The operand, as live instance counts: `jcmd $P GC.class_histogram | grep -E 'oncrpc\.RpcCallCache\$CacheEntry|oncrpc\.RpcCallCache\$ClientRequest|oncrpc\.RpcResponse '`. The histogram forces a full GC, so only reachable objects are counted. At quiescence, after the loop has finished, CacheEntry count = cache size.
- (2) Actual heap: `jcmd $P GC.run; sleep 2; jstat -gc $P`. Record OU (old used) and EU before the workload and after each step.
- (3) Optional exact retained size: `jcmd $P GC.heap_dump /mydata/s4-rcc/h-<K>-<n>.hprof`. In Eclipse MAT, read the retained heap of the `org.apache.hadoop.oncrpc.RpcCallCache` instance.
- (4) Sanity: the gateway log `HADOOP_LOG_DIR/hadoop-$U-nfs3-*.log` shows no "Sending the cached reply" or "Retransmitted request" lines, which would mean retransmissions.
- *Not observable:* the cache size through metrics or JMX. Nfs3Metrics does not expose it. RSS (`/proc/$P/status` VmRSS) is too coarse at the 0.25 MB scale and is not used.

**B3e. Procedure.**
1. Build, unpack and configure (B3a). `hdfs namenode -format`, then `start-dfs.sh`. Check `jps` for NameNode, DataNode and SecondaryNameNode.
2. Record whether the system rpcbind is active: `systemctl is-active rpcbind rpcbind.socket`. If it is, `sudo systemctl stop rpcbind.socket rpcbind`, and restore it in step 9.
3. `sudo -E $HADOOP_HOME/bin/hdfs --daemon start portmap`, then as `$U`: `hdfs --daemon start nfs3`. Verify with `rpcinfo -p localhost` (100003 and 100005 registered) and `showmount -e localhost`.
4. `hdfs dfs -mkdir /rcc && hdfs dfs -chown $U /rcc`, `sudo mkdir -p /mnt/rcc`, and mount (B3c).
5. Baseline: histogram, `GC.run`, `jstat -gc`.
6. Stock run: run the loop in steps to cumulative n = 100, 256, 300, 1,000, 20,000, 100,000. After each step take a histogram and `GC.run` + `jstat`, and optionally a heap dump at 1,000 and 100,000.
7. Unmount, `hdfs --daemon stop nfs3`, `hdfs dfs -rm -r -skipTrash /rcc`.
8. Patched runs: point `HADOOP_HOME` at `/mydata/s4-rcc/patched` (same config and data directories). For each K ∈ {16, 256, 4096, 10,000,000}, set `HDFS_NFS3_OPTS`, start nfs3, recreate `/rcc`, mount, and repeat steps 5–7.
9. Teardown: `sudo umount /mnt/rcc`, `hdfs --daemon stop nfs3`, `sudo $HADOOP_HOME/bin/hdfs --daemon stop portmap`, `stop-dfs.sh`. Restore rpcbind if it was active (`sudo systemctl start rpcbind.socket rpcbind`). `jps` must show no Hadoop process, and `sudo jps` no Portmap.

**B3f. Predictions.**

| Build, K | CacheEntry / ClientRequest / RpcResponse count at n = 100 / 256 / 300 / 1,000 / 20,000 / 100,000 | OU delta, baseline → n = 100,000 |
|---|---|---|
| stock (256) | 100 / 256 / 256 / 256 / 256 / 256 | < ~1 MB, indistinguishable from noise. MAT retained size of `RpcCallCache` ≈ 0.1–0.25 MB, the same at n = 1,000 and n = 100,000 |
| patched 16 | 16 at every point | ≈ 0 |
| patched 256 | identical to stock | identical to stock |
| patched 4096 | 100 / 256 / 300 / 1,000 / 4,096 / 4,096 | ≈ 2–4 MB |
| patched 10,000,000 (control) | equals n | ≈ 40–100 MB, linear in n. MAT retained size ≈ n × per-entry |

RpcResponse counts can be 1–2 higher if a histogram catches an in-flight reply.

**The claim is wrong if** the stock count exceeds 257 at any point, or the stock OU or retained size grows proportionally with n the way the control does.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Stock and patched-256 counts plateau at 256, and K = 16 and K = 4096 plateau at K, while the uncapped control rises as n with heap growing linearly | Confirmed: the limit caps the gateway heap used by the duplicate-request cache. |
| Stock count > 257 | Refuted: the check does not bound the map in the running daemon. |
| Stock count = 256, but OU or retained size grows with n like the control | Refuted for memory: per-call state escapes eviction. Take a heap dump and find the dominator. |
| The uncapped control's count stays near 0, or does not track n | Not confirmed: MKDIRs did not reach the gateway's cache (the mount points elsewhere, or calls were rejected before RpcProgramNfs3.java:2193). Fix the setup. |
| Count = 256 but MKDIRs failed (NFS errors) | Still a valid count reading, because error replies are cached too. Fix the permissions anyway for realism. |
| Cached-reply or retransmission log lines appear | Some calls did not add entries. Count n from the server log, or lengthen client timeouts (`timeo=`). |

**B3h. Controls.**
- Positive control: the patched uncapped run moves usage with the same workload.
- The patched-256 run equals stock, so the patch itself does not change behavior.
- Idempotent background traffic (LOOKUP, GETATTR) adds nothing to the cache. A run of `ls -lR /mnt/rcc` loops with no mkdir must leave the count unchanged.
- `/rcc` is created out-of-band, so the counts equal the loop's MKDIRs exactly.
- Full GC happens before each reading (histogram/`GC.run`), so dead evicted entries are not counted.
- Same heap settings, collector and data directories across runs.

**B4. Risks and cleanup.**
- **Unit tier:** build only in the local copy. The MiniDFSCluster data goes under the module's `target/test/data` in the copy. Surefire ends the JVM. Check with `jps` that no `surefire` process is left.
- **Cluster tier, root actions:**
  - it stops the system rpcbind (affects other NFS users on the host for the duration; restore it in step 9);
  - it runs Hadoop portmap as root on port 111;
  - it mounts `/mnt/rcc`. Always `sudo umount -f -l /mnt/rcc` before stopping nfs3. A hung NFS mount blocks shells that touch it.
- **Ports:** 111 (portmap), 2049 (nfs3), 4242 (mountd), 9000, 9864–9870 (HDFS), and the nfs3 HTTP server port 50079. Check with `ss -ltnp` that they are free first.
- **Disk:** everything under `/mydata/s4-rcc/` (NameNode, DataNode, tmp, nfs-dump, logs, heap dumps of ≤ 1 GB each). Delete the heap dumps after analysis. 100,000 empty directories use only NameNode metadata.
- **Teardown:** `stop-dfs.sh`, `hdfs --daemon stop nfs3`, `sudo hdfs --daemon stop portmap`. `jps` and `sudo jps` must show no NameNode, DataNode, SecondaryNameNode, Nfs3 or Portmap. Remove `/mydata/s4-rcc/` when done.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java (150-330, 1056-1061, 1180-1212, 2145-2311)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java (40-100, 200-225)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcResponse.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java (48-60)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java (107-162, 198-215, 258)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcInfo.java (30-42)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCall.java (32-42)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/CredentialsSys.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Constant.java (30-110)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java (40-90)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/NfsExports.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java (grep)
- hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs (183-202), hdfs-config.sh (grep)
- hadoop-common-project/hadoop-common/src/main/conf/hadoop-env.sh (grep 330-351)
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md (grep)
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (grep nfs.*)
- hadoop-project/pom.xml (netty4.version)
- hadoop-common-project/hadoop-nfs/src/test/java/org/apache/hadoop/oncrpc/TestRpcCallCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java (95-200)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/{MKDIR3Request,REMOVE3Request}.java, nfs3/FileHandle.java (constructors, grep)
- https://docs.oracle.com/javase/8/docs/api/java/util/LinkedHashMap.html (removeEldestEntry contract; from knowledge, not fetched)
- https://hadoop.apache.org/docs/r3.4.2/hadoop-project-dist/hadoop-hdfs/HdfsNfsGateway.html (same content as the in-tree markdown read above)

## D. Stage-4 feedback

none yet
