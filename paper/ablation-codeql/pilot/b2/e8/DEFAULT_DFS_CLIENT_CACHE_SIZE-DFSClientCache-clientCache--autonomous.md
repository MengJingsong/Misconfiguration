# DEFAULT_DFS_CLIENT_CACHE_SIZE — verification solution  <!-- file: cases/DEFAULT_DFS_CLIENT_CACHE_SIZE-DFSClientCache-clientCache--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`DFSClientCache.java:147`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L147) — `.maximumSize(clientCache)` in the constructor `DFSClientCache(NfsConfiguration, int)`. This line is not an `if` itself: it hands the limit to Guava's `LoadingCache`, and the comparison is Guava's `LocalCache.Segment.evictEntries` (`while (totalWeight > maxSegmentWeight)`) in the shaded `hadoop-shaded-guava` 1.4.0 jar, which is not in the source tree. `[function]` = `DFSClientCache` (the method around the given line, and the last enforcement point in the tree); `[operand]` = `clientCache`. |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the NFS gateway keeps one `DFSClient` per (user, namenode), and a hard-coded maximum of 256 entries limits how many of these heap objects the cache holds. Eviction closes the client and makes it unreachable for metadata traffic. A read path can keep up to 1024 evicted clients reachable for 10 min (A3, bypass). That has its own bound, and it does not refute the cap. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `DEFAULT_DFS_CLIENT_CACHE_SIZE` (`final static int`, package-private).
- Kind: hard-coded constant. It has no configuration key, no `*-default.xml` entry and no JVM property.
- Declared at [`DFSClientCache.java:64`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L64): `final static int DEFAULT_DFS_CLIENT_CACHE_SIZE = 256;`.
- Unit: number of cache entries (`DFSClient` instances), not bytes.
- Default 256. There is no other source, so nothing competes with it.
- Path to the check:
  - The one-argument constructor `DFSClientCache(NfsConfiguration)` (`DFSClientCache.java:137-139`) passes it as `clientCache` to the two-argument constructor (`DFSClientCache.java:141`).
  - The two-argument constructor passes it to `CacheBuilder.maximumSize(clientCache)` (`DFSClientCache.java:146-149`).
  - Production code only uses the one-argument constructor: `RpcProgramNfs3.java:191` (`clientCache = new DFSClientCache(config);`).
  - The two-argument constructor is package-private and is used only by tests (`TestDFSClientCache.java:50`).
- How to set it: not settable at runtime. A different value needs a source change and rebuild, or direct use of the two-argument constructor from code in package `org.apache.hadoop.hdfs.nfs.nfs3` (unit tier).
- Reader: the HDFS NFSv3 gateway daemon (`hdfs nfs3`, main class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`). It builds the cache once at startup, so any change needs a gateway restart.
- Related limits, not this constraint: `DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE = 1024` and `DEFAULT_DFS_INPUTSTREAM_CACHE_TTL = 600 s` (`DFSClientCache.java:76-77`) for the input-stream cache, and `nfs.max.open.files` (default 256, `NfsConfigKeys.java:41-42`) for write contexts.

**A2. What it caps.**
- Resource: NFS-gateway JVM heap. The cache holds `DFSClient` objects plus the object graph each one keeps alive:
  - a `DfsClientConf` (`DFSClient.java:325`);
  - a proxy-user `UserGroupInformation` / `Subject` (`DFSClient.java:338`, created at `DFSClientCache.java:262-273`);
  - the client name string (`DFSClient.java:341`);
  - the NameNode RPC proxy with its `RetryInvocationHandler` / `Invoker` / `ConnectionId` (`DFSClient.java:347-373`);
  - two `CachingStrategy` objects and a `SaslDataTransferClient` (`DFSClient.java:386-412`).
- `ClientContext` is shared by name (`DFSClient.java:401`), so it is not per-client.
- The IPC `Connection` (socket, thread, buffers) is per UGI. It lives only while there is traffic and closes after `ipc.client.connection.maxidletime`, default 10 s (`core-default.xml:2409`). This limit does not govern it.
- Compared quantity: the cache's entry count. Guava keeps it per segment: `totalWeight` (weight 1 per entry) against `maxSegmentWeight`.
  - The default `concurrencyLevel` is 4. Guava gives `maximumSize(256)` four segments of 64 entries each.
  - So the whole cache never exceeds 256 entries. It can start evicting below 256 when keys hash unevenly. Guava's Javadoc says the cache "may evict an entry before this limit is exceeded".
- Cache key: `DfsClientKey(userName, namenodeId)` (`DFSClientCache.java:112-135`).
  - `userName` is the NFS AUTH_UNIX uid mapped to a local user name by `SysSecurityHandler.getUser()` → `ShellBasedIdMapping.getUserName(uid, "nobody")` (`SysSecurityHandler.java:36-39`, `ShellBasedIdMapping.java:660-676`).
  - A uid with no local passwd entry maps to `nobody`. So the number of distinct keys is the number of distinct *resolvable* users that send requests, times the number of exported namenodes.

**A3. Mechanism.**
1. Gateway startup: `RpcProgramNfs3` constructor → `new DFSClientCache(config)` (`RpcProgramNfs3.java:191`) → `DFSClientCache.java:137-139` → [`DFSClientCache.java:147`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L147) `.maximumSize(clientCache)` with the removal listener `clientRemovalListener()` (`DFSClientCache.java:148`, body `276-291`).
2. Every NFS3 procedure resolves its client with `clientCache.getDfsClient(securityHandler.getUser(), namenodeId)`. Examples: GETATTR `RpcProgramNfs3.java:337-338`, ACCESS `RpcProgramNfs3.java:578-579`, LOOKUP `RpcProgramNfs3.java:515-516`, READ `RpcProgramNfs3.java:735`.
3. `getDfsClient` → `clientCache.get(new DfsClientKey(...))` (`DFSClientCache.java:324-332`).
   - On a miss, `clientLoader()` creates a proxy UGI and `new DFSClient(namenodeURI, config)` under `ugi.doAs` (`DFSClientCache.java:232-253`).
4. The check is Guava `LocalCache.Segment.evictEntries`, which runs after each insert.
   - While the segment's entry count is above `maxSegmentWeight`, it evicts the least-recently-used entry of that segment.
   - The eviction calls `onRemoval`, which calls `client.close()` (`DFSClientCache.java:281-283`).
   - `DFSClient.close()` stops the namenode proxy and marks the client not running. A later lookup for that user creates a new `DFSClient`.
5. Outcomes:
   - Below the limit: the entry is kept, so the cache grows by one `DFSClient` per new (user, nnid).
   - At or above the limit: one LRU entry is evicted and closed, so the size stays ≤ 256. Nothing fails, and the cost is re-creating the client on the next request from that user.
6. Bypasses and overshoot:
   - **Input-stream cache keeps evicted clients alive.** `inputstreamCache` (`DFSClientCache.java:151-155`, up to 1024 entries, 600 s expire-after-access) stores `FSDataInputStream`s created by `client.open(...)` (`DFSClientCache.java:317-319`). `DFSInputStream` holds a `dfsClient` field (`DFSInputStream.java:111`).
     - When a `DFSClient` is evicted from `clientCache`, its cached input streams are not removed. They keep the closed `DFSClient` reachable until the stream entry expires or is evicted.
     - So live `DFSClient` instances ≤ 256 + (number of input-stream entries whose client was evicted, ≤ 1024).
   - **Write contexts.** `OpenFileCtx` gets the `DFSClient` passed in (`OpenFileCtx.java:426`) and the output stream it holds refers to that client. This is bounded by `nfs.max.open.files` (default 256) and `nfs.stream.timeout`.
   - **Per-segment eviction** can evict before the total reaches 256. This is an undershoot, not an overshoot.
   - **Concurrent loads:** Guava evicts during the write under the segment lock, so there is no lasting overshoot.

**A4. Other consumers.**
- Gateway heap used outside this cache:
  - `inputstreamCache` (1024 / 10 min);
  - `OpenFileCtxCache` and the write buffers of `OpenFileCtx` (`nfs.max.open.files`, plus the non-sequential write dump to `nfs.dump.dir`);
  - `RpcCallCache("NFS3", 256)` (`RpcProgramNfs3.java:217`);
  - `ShellBasedIdMapping` uid/gid maps;
  - IPC connections per proxy UGI (time-bounded by `ipc.client.connection.maxidletime`);
  - Netty buffers of the RPC server.
- NameNode side: one IPC connection and per-user server state per active proxy user. That is outside this constant.

**A5. Evidence beyond the source.**
- Guava 27 `CacheBuilder.maximumSize` Javadoc. It says the cache evicts entries not used recently when the size limit is approached, and may evict before the limit is exceeded: https://guava.dev/releases/27.0-jre/api/docs/com/google/common/cache/CacheBuilder.html#maximumSize-long-
- Hadoop pins `hadoop-thirdparty` / shaded Guava 1.4.0 and `guava.version` 27.0-jre (`hadoop-project/pom.xml:99-111`).
- Existing test `TestDFSClientCache#testEviction` (`TestDFSClientCache.java:42-63`) checks size ≤ max and close-on-evict with max = 1.
- NFS gateway setup doc: `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md`. It covers the proxyuser settings at lines 42-54, portmap/nfs3 start at lines 204-225 and the mount command at line 280.

## B. Verification solution

**B1. Claim under test.**
- Cache: in the HDFS NFS gateway, the number of `DFSClient` instances held by `DFSClientCache.clientCache` never exceeds 256, however many distinct users send requests.
- Heap: under a metadata-only workload, the live `DFSClient` count in the gateway heap, and the heap those clients retain, stop growing once about 256 distinct users have been served.
- Bypass: when each user has also read a file, up to 1024 evicted (closed) clients stay reachable through `inputstreamCache` for up to 600 s.

### B2. Unit tier

**B2a. Environment and build.**
- Toolchain: JDK 8, Maven 3.3+.
- Copy the tree to local disk, outside any shared storage: `rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/`.
- Build the module and its dependencies: `cd /mydata/<run>/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test class: `hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestDFSClientCacheCap.java`.
  - It must be in package `org.apache.hadoop.hdfs.nfs.nfs3` to reach the package-private constructors and `getClientCache()`.
- JVM: the default surefire fork. Pass `-DargLine="-Xmx1g -XX:+UseParallelGC"` so `System.gc()` is effective and the heap readings are stable.

**B2b. Knobs.** The cap is varied through the two-argument constructor `new DFSClientCache(conf, cap)`:
- `cap = 256` (the production value: the one-argument constructor, which also checks that the production path gives 256).
- `cap = 16` and `cap = 64` (the limit moves; Guava builds 1 segment for 16 and 4 segments of 16 for 64).
- `cap = 100000` as the positive control: effectively unbounded for this workload, so growth is visible.

Second knob: the number of distinct users U ∈ {64, 128, 256, 512, 1024}, so U is below, at, and 2× and 4× above the default cap.

**B2c. Workload.**
- Start a `MiniDFSCluster` with 1 DataNode.
  - Set the proxyuser keys for the current user: `DefaultImpersonationProvider.getTestProvider().getProxySuperuserGroupConfKey(user)` = `*`, and the matching IP key = `*`. Then call `ProxyUsers.refreshSuperUserGroupsConfiguration(conf)`. This is the same as `TestRpcProgramNfs3.java:129-141`.
  - Set `fs.defaultFS` to the cluster URI and `nfs.export.point=/`.
- Create `/f` (1 KiB, mode 644).
- `nnid = Nfs3Utils.getNamenodeId(conf)`.
- Phase M (metadata) — for i in 1..U:
  - `c = cache.getDfsClient("u"+i, nnid)`;
  - `c.getFileInfo("/")`, so each client really has an RPC proxy and a connection;
  - keep `new WeakReference<>(c)` in a list. Do not keep a strong reference.
  - Arithmetic: U = 512 against cap 256 gives 256 evictions once each segment holds 64 entries.
  - Proxy users here need no local passwd entry. The NameNode just gets no groups for them, and reading `/` is still allowed.
- Phase R (bypass), a second fresh cache: for i in 1..U, call `cache.getDfsInputStream("u"+i, "/.reserved/.inodes/<fileId of /f>", nnid).read()`.
  - This is the inode path form the gateway uses (`Nfs3Utils.getFileIdPath`).
  - U ≤ 1024 keeps every stream cached.

**B2d. Observables and instruments.**
- `S = cache.getClientCache().size()` after each step, and its maximum over the run.
- `E` = number of `onRemoval` events. Infer it as U − S, or check it by counting closed clients: `c.exists("")` → `IOException("Filesystem closed")`, as `TestDFSClientCache.java:109-116` does.
- `L` = live `DFSClient` instances: after `System.gc(); System.runFinalization(); System.gc();`, count non-cleared WeakReferences.
  - Cross-check once with `jcmd <surefire pid> GC.class_histogram | grep ' org.apache.hadoop.hdfs.DFSClient$'`. Add a `Thread.sleep` hook driven by a system property so the pid can be attached.
- `H` = used heap after full GC: `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`.
  - Read it at U = 0 and after the run. Per-client retained bytes ≈ ΔH / min(U, cap) is a derived reading, not a direct measurement.
- Cannot be observed directly: Guava's per-segment counts, which are not public. Only the total S is visible.

**B2e. Procedure.**
1. Write `TestDFSClientCacheCap` with three test methods: `metadataSweep` (parameterized over cap ∈ {16, 64, 256 via the one-argument constructor, 100000} × U ∈ {64, 128, 256, 512, 1024}), `inputStreamBypass` (cap = 256, U = 512) and `closeOnEvict` (cap = 256, U = 257).
   - Create a fresh `DFSClientCache` per combination.
   - Call `cache.closeAll(false)` and drop the reference afterwards.
   - Shut the cluster down in `@AfterClass`.
2. Print one line per combination: `cap U S_max S_end L H_delta`.
3. Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestDFSClientCacheCap -DargLine="-Xmx1g -XX:+UseParallelGC"`.
4. Save `target/surefire-reports/*TestDFSClientCacheCap*-output.txt`.

**B2f. Predictions** (stated before any run).
- Metadata sweep with a finite cap:
  - `S_max ≤ cap` for every U.
  - For U ≤ cap/2, `S_end = U`: no eviction expected. Per-segment eviction is possible only if one segment gets more than cap/4 of the keys; at U = cap/2 that is very unlikely but not impossible, so allow `S_end ≥ 0.9·U`.
  - For U ≥ 2·cap, `S_end = cap` exactly, because every segment is saturated.
  - `L` = `S_end` ± 2. Evicted clients are unreachable.
  - Cap 256: `S_end` = `L` = 256 for U = 512 and 1024. `H_delta(U=1024)` is within ±15 % of `H_delta(U=256)`.
- Positive control (cap = 100000): `S_end = L = U` for all U, and `H_delta` grows roughly linearly. `H_delta(1024) ≥ 3 × H_delta(256)`.
- `closeOnEvict`: exactly one of the 257 clients reports "Filesystem closed". It is the least-recently-used one: u1 unless it shares a segment with no others, so check "exactly one closed".
- Bypass (cap 256, U = 512): `S_end = 256`, and `L ≈ 512`, because 256 closed clients are still reachable through `inputstreamCache`. After `inputstreamCache.invalidateAll()` (call it through reflection, or wait 600 s), `L` drops to 256.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `S_max ≤ cap` for all U; `S_end = cap` and `L ≈ cap` for U ≥ 2·cap; control grows to U | Claim confirmed: the constant caps the cached clients and live clients on the metadata path |
| `S_max > cap` at any point, or `L` grows with U beyond cap in the metadata sweep | Claim refuted: the cap does not bound the clients (for example evicted clients leak) |
| `S_end` = cap but `L` ≫ cap in the metadata sweep | The cache is bounded but heap use is not: there is a reference path not traced in A3, so the claim is refuted for heap |
| Bypass: `L ≈ U` (≤ 256 + 1024) and it falls to 256 after the stream cache is invalidated | Bypass confirmed as traced: bounded by the stream cache, not by this constant |
| Control (cap = 100000) does not grow with U | Workload or instrument broken: not confirmed |
| `S_end` < cap noticeably (for example < 0.9·cap) for U ≥ 2·cap | Guava segmenting differs from the trace (check the version); cap still an upper bound |

**B2h. Controls.**
- The positive-control cap (100000) shows that the workload and the WeakReference counter can see growth past 256.
- `cap = 16` and `cap = 64` show that the plateau follows the constructor argument, not some other limit.
- Using the one-argument constructor for 256 shows that the production path gives the same plateau.
- `getFileInfo` on each client rules out a lazy client that never builds its proxy.
- Two full GCs before counting rule out uncollected garbage being counted as live.
- Run each combination twice; the counts must match exactly.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, pseudo-distributed. It needs root (sudo) for portmap, the NFS mount and creating test users.
- Build the distribution from the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`.
- Daemons: NameNode, DataNode (`start-dfs.sh` or `hdfs --daemon start namenode|datanode`), Hadoop portmap (`sudo hdfs --daemon start portmap`) and the NFS gateway (`hdfs --daemon start nfs3`, run as the Hadoop user `$HUSER`).
- Stop any system `rpcbind` / `nfs-server` first, per `HdfsNfsGateway.md:204-211`. Note the previous state and restore it at the end.
- `hadoop-env.sh`:
  - `export HADOOP_LOG_DIR=/mydata/<run>/logs`;
  - `export HDFS_NFS3_OPTS="-Xmx512m -XX:+UseParallelGC"`, so the heap is fixed and small enough that a difference shows.
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`;
  - `hadoop.tmp.dir=/mydata/<run>/tmp`;
  - `hadoop.proxyuser.$HUSER.hosts=*`;
  - `hadoop.proxyuser.$HUSER.groups=*`.
- `hdfs-site.xml`:
  - `dfs.replication=1`;
  - `dfs.namenode.name.dir=/mydata/<run>/nn`;
  - `dfs.datanode.data.dir=/mydata/<run>/dn`;
  - `nfs.dump.dir=/mydata/<run>/nfs-dump`;
  - `nfs.export.point=/`;
  - `nfs.exports.allowed.hosts=* rw` (the default);
  - `dfs.namenode.accesstime.precision=3600000` (the default, so reads do not write).
- All data stays on local disk; under 1 GB is needed.
- Test users: 1200 local users `nfsu0001`…`nfsu1200` with uids 31001…32200. Create them with `for i in $(seq -w 1 1200); do sudo useradd -M -N -s /usr/sbin/nologin -u $((31000+10#$i)) nfsu$i; done`.
  - The gateway resolves each uid on first use (`ShellBasedIdMapping.getUserName` → `updateMapIncr`).
  - If useradd is not allowed: run the gateway with nss_wrapper (`LD_PRELOAD=libnss_wrapper.so NSS_WRAPPER_PASSWD=/mydata/<run>/passwd NSS_WRAPPER_GROUP=/mydata/<run>/group`) and use the Java RPC driver below instead of a mount.
- NFS client: `sudo apt-get install -y nfs-common` if it is absent. Then `sudo mkdir -p /mnt/hdfs-nfs-<run> && sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync,actimeo=0,lookupcache=none localhost:/ /mnt/hdfs-nfs-<run>`.
  - `actimeo=0` stops attribute caching from hiding RPCs.
  - The kernel sends ACCESS/GETATTR with the AUTH_UNIX uid of the calling process.

**B3b. Knobs.**
- The constant cannot be set, so the main knob is the number of distinct users U ∈ {64, 128, 256, 512, 1024}, applied cumulatively in one gateway run. Each step adds new users.
- Optional second knob, a patched-constant build: change `DFSClientCache.java:64` to 64 and to 2048 in separate local copies. Rebuild only the module (`mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs package -DskipTests`) and swap `share/hadoop/hdfs/hadoop-hdfs-nfs-3.4.2.jar`. Restart the gateway for each build.
  - This is the only way to move the cap with real daemons. Mark its results as "patched".

**B3c. Workload.**
- Phase M (metadata), per user i in the current step: `sudo -u nfsu$i stat /mnt/hdfs-nfs-<run>/ >/dev/null; sudo -u nfsu$i ls /mnt/hdfs-nfs-<run>/ >/dev/null`.
  - Each call produces GETATTR, ACCESS and READDIRPLUS with uid i, so each user causes one `getDfsClient(nfsu$i, nnid)`.
  - Run the users one after another, about 0.1 s each, so 1024 users take about 2 min.
  - Arithmetic: U = 512 and 1024 are 2× and 4× the cap of 256.
- Phase R (bypass), on a freshly restarted gateway:
  - As `$HUSER`: `hdfs dfs -put` a 4 KiB file `/pub/f` with mode 644.
  - For i in 1..600: `sudo -u nfsu$i head -c 1 /mnt/hdfs-nfs-<run>/pub/f`.
  - This creates one `inputstreamCache` entry per user (600 ≤ 1024).
- Alternative driver when there is no mount: a small Java program on the gateway's classpath (`hadoop classpath`). It sends ONC-RPC NFS3 GETATTR calls over TCP to `localhost:2049` with `CredentialsSys` uid = 31000+i, for the root handle `new FileHandle(16385, nnid)`.
  - 16385 is the HDFS root inode id.
  - `nnid` is from `Nfs3Utils.getNamenodeId(conf)`.
  - Build the calls the way `hadoop-hdfs-nfs` test `TestOutOfOrderWrite` builds them (`RpcCall.getInstance` + `CredentialsSys` + `XDR`, record-marked).

**B3d. Observables and instruments.**
- Gateway pid: `P=$(jps | awk '/Nfs3/{print $1}')`.
- Live clients `L`: `jcmd $P GC.class_histogram | awk '$4=="org.apache.hadoop.hdfs.DFSClient"{print $2}'`. This forces a full GC, so it counts reachable instances only.
- Also count `org.apache.hadoop.hdfs.DfsClientConf` and `org.apache.hadoop.security.UserGroupInformation` from the same histogram; they should follow `L`.
- Retained heap `H`: the `Total` bytes line of the same histogram, and `jstat -gc $P` OU after `jcmd $P GC.run`.
- RSS: `/proc/$P/status` VmRSS. This is coarse; record it but do not decide anything on it.
- Evictions: not logged, because close succeeds quietly. Count them indirectly as (users served) − `L` in Phase M.
- IPC connections from the gateway: `ss -tnp | grep ":9000" | grep -c "pid=$P"`. Expect these to fall to about 0 within about 10 s of idle, whatever the cap.
- Sampling: after each U step, wait 15 s (so idle IPC connections close), then take one histogram. Also take a baseline before any NFS access. In Phase R, sample once right after the reads and once 11 min later.
- Not directly observable: the cache's own size (no JMX for it). `L` is the proxy for it, and Phase M has no other holder of `DFSClient`.

**B3e. Procedure.**
1. Build, unpack and configure as in B3a. Run `hdfs namenode -format -force` and `start-dfs.sh`. Check `jps` shows NameNode and DataNode.
2. Run `sudo hdfs --daemon start portmap`, then `hdfs --daemon start nfs3` as `$HUSER`. Check `rpcinfo -p localhost` lists mountd and nfs 100003 v3.
3. Mount (B3a). Create the users (B3a). Take the baseline histogram.
4. Phase M: for U in 64, 128, 256, 512, 1024 (cumulative), access as the new users, wait 15 s, record `L`, `H` and DfsClientConf/UGI counts.
5. Positive in-run control: repeat accesses from the 64 most recently used users. `L` should not change, because those are hits.
6. Phase R: `umount`; `hdfs --daemon stop nfs3`; `hdfs --daemon start nfs3`; re-mount; take the baseline; run the 600 readers; record `L`. Wait 11 min, run one more metadata `stat` as any user (to drive Guava cleanup), and record `L`.
7. Optional patched builds (B3b): repeat step 4 with cap 64 and cap 2048.
8. Cleanup (B4).

**B3f. Predictions** (stated before any run).
- Phase M with the stock build:
  - `L` = 0 at baseline.
  - `L` = 64, 128 and ≈256 (230–256, per-segment eviction) at U = 64, 128 and 256.
  - `L` = 256 at U = 512 and 1024.
  - `H` grows roughly linearly up to U = 256. `H(1024) − H(256)` is less than 15 % of `H(256) − H(0)`.
- UGI count: ≥ `L`, and does not grow with U past 256 beyond a few objects.
- IPC connections after the 15 s wait: ≈ 0.
- Step 5: `L` unchanged.
- Phase R: `L` ≈ 600 right after the reads (256 cached plus about 344 evicted but held by input streams). It falls to ≈256 after more than 600 s idle and a cleanup-triggering call.
- Patched builds: the plateau is at 64 and at min(U, 2048) = U respectively.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `L` plateaus at ≤ 256 for U = 512 and 1024; `H` flat past 256; growth before 256 | Claim confirmed: the constant caps the gateway's DFSClient heap on the metadata path |
| `L` keeps growing past 256 in Phase M | Claim refuted: evicted clients remain reachable by an untraced path, or the cache is not bounded |
| `L` grows with U below 256 but `H` does not | Per-client heap too small to see with this instrument; decide on `L` and the class counts |
| `L` never exceeds a small number (for example ≤ number of local real users) | Users not distinct at the gateway (uid → `nobody` fallback): workload broken, not confirmed |
| Phase R: `L` ≈ 600, then ≈ 256 after the TTL | Bypass as traced in A3: bounded by the 1024-entry, 600 s stream cache, not by this constant |
| Patched cap 64 / 2048 moves the plateau to 64 / none | Confirms that the plateau is this constant |

**B3h. Controls.**
- Growth below the cap (U = 64 → 128 → 256) is the positive control: the same workload moves `L` and `H` where the cap does not bind yet.
- The patched cap 2048 build is the cap-moves control.
- The repeat-access step rules out per-request leaks.
- The 15 s wait rules out IPC connection objects being counted as client growth.
- The histogram forces GC, which rules out garbage being counted.
- A fixed `-Xmx512m` and ParallelGC keep heap readings comparable.
- Check the gateway log for `Can't find user name for uid` warnings. There should be none for the 1200 test uids; if there are any, users are falling back to `nobody`.

**B4. Risks and cleanup.**
- Disk: all under `/mydata/<run>` (< 1 GB).
- Ports used: 111 (portmap, root), 2049 and 4242 (nfs3/mountd), 9000, 9866/9864/9867, 9870, 50079 (nfs3 HTTP). Check they are free beforehand: `ss -ltn`. Stop the system rpcbind/nfs-server only if it is running, and restart it afterwards.
- Never mount shared storage. The mount point is local `/mnt/hdfs-nfs-<run>`.
- Cleanup, in order:
  1. `sudo umount /mnt/hdfs-nfs-<run>` (use `-l` if busy) and `sudo rmdir` the mount point.
  2. `hdfs --daemon stop nfs3`.
  3. `sudo hdfs --daemon stop portmap`.
  4. `stop-dfs.sh`.
  5. `jps` shows no NameNode/DataNode/Nfs3/Portmap. `sudo jps` also shows none for the root-run portmap.
  6. `for i in $(seq -w 1 1200); do sudo userdel nfsu$i; done`.
  7. Restore the system rpcbind/nfs services if they were stopped.
  8. Remove `/mydata/<run>/{nn,dn,tmp,nfs-dump}` when done.
- Unit tier: the surefire JVM exits by itself. Check `jps` for leftover `surefirebooter`. `MiniDFSCluster` data is under the module's `target/`, which is in the local copy.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java (lines 150-240, 308-345, 500-520, 553-580, 710-810)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestDFSClientCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java (lines 120-141)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java, WriteManager.java, OpenFileCtx.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/pom.xml (dependencies)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java (lines 286-420)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java (line 111)
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/SysSecurityHandler.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/security/ShellBasedIdMapping.java (lines 560-700, grep)
- hadoop-common-project/hadoop-common/src/main/resources/core-default.xml (ipc.client.connection.maxidletime)
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md (grep)
- hadoop-project/pom.xml (lines 99-111)
- https://guava.dev/releases/27.0-jre/api/docs/com/google/common/cache/CacheBuilder.html#maximumSize-long- (cited from the published API docs)

## D. Stage-4 feedback

none yet
