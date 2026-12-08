# DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE — verification solution  <!-- file: cases/DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE-DFSClientCache-DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`DFSClientCache.java:152`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L152) — `.maximumSize(DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE)` in the constructor `DFSClientCache(NfsConfiguration, int)`. The given line is not itself an `if`: it hands the limit to the Guava `LoadingCache`, whose internal size check (inside the shaded Guava library, not in the Hadoop tree) does the eviction. This line is the only place in the Hadoop tree where the limit enters the code path, so the case is about it. |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The constant caps how many `FSDataInputStream`s the NFS gateway keeps open in its read-stream cache (1024). Guava evicts past that count and the removal listener closes the evicted stream. Closing frees the stream's heap and, for files in an encryption zone, its direct `CryptoInputStream` buffers (about 32 KiB per stream). So the memory the cache holds follows min(distinct files read, 1024) × per-stream cost. It is a count cap, not a byte cap. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE` (bare name; it occurs only in `DFSClientCache.java`, so no class qualifier is needed).
- Kind: a hard-coded constant (`final static int`, package-private). It is not a configuration key, and there is no matching `nfs.*` or `dfs.*` key in `NfsConfigKeys.java` or `hdfs-default.xml`.
- Declaration: [`DFSClientCache.java:76`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L76): `final static int DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE = 1024;`.
- Unit: number of cache entries. Each entry is one open `FSDataInputStream`, keyed by (user name, `/.reserved/.inodes/<fileId>` path, namenode id) (`DFSClientCache.java:82-110`).
- Default: 1024. There is no `*-default.xml` entry, so nothing can conflict with it.
- How it can be set: it cannot be set at runtime. Because it is a compile-time constant, `javac` inlines it at its use site, so reflection cannot change it either. The only way to change it is to edit the source and rebuild the `hadoop-hdfs-nfs` module, which then needs an NFS gateway restart. Both tiers below use this route for a second knob value: a patched local copy.
- Related values on the same cache, named here but not the primary constraint:
  - `DEFAULT_DFS_INPUTSTREAM_CACHE_TTL = 600` s, an `expireAfterAccess` (`DFSClientCache.java:77`, used at `:153`).
  - The comment at `:73-75` ("Time to live for a DFSClient") sits above the size constant but describes the TTL.
  - The sibling cap on cached `DFSClient`s, `DEFAULT_DFS_CLIENT_CACHE_SIZE = 256` (`:64`, used at `:138`, `:147`).
- Reader: the HDFS NFS3 gateway daemon (`hdfs --daemon start nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`, `hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs:183-186`). The daemon builds one `DFSClientCache` in `RpcProgramNfs3` (`RpcProgramNfs3.java:156`, `:191`).

**A2. What it caps.**
- Resource: the gateway JVM's memory held by cached open read streams.
  - Heap: the `DFSInputStream` with its `LocatedBlocks`, which holds up to `dfs.client.read.prefetch.size` (default 10 × block size) worth of block locations (`DFSClient.java:909`, `DfsClientConf.java:236-237`). It also holds the dead-node map, the key strings and the `HdfsDataInputStream` wrapper.
  - Direct (off-heap) memory, for files in an encryption zone only. The wrapper is then a `CryptoInputStream` (`DFSClient.java:992-1004`, `HdfsKMSUtil.java:187-198`).
    - Its constructor allocates two direct buffers of `hadoop.security.crypto.buffer.size` (default 8192, `CommonConfigurationKeysPublic.java:794`) (`CryptoInputStream.java:136-137`).
    - The first positional read adds two more pooled direct buffers that stay in the stream's `bufferPool` (`CryptoInputStream.java:395-422`, `:791-805`).
    - Total: about 4 × 8 KiB = 32 KiB direct memory per cached encrypted stream.
- Quantity compared against the limit: the number of entries (weight 1 each) in `inputstreamCache`, inside Guava's per-segment size check.

**A3. Mechanism.**
1. An NFS READ arrives at `RpcProgramNfs3.read(XDR, SecurityHandler, SocketAddress)` (`RpcProgramNfs3.java:707-`). It gets the user name from the RPC credentials (`:710`). It calls `clientCache.getDfsInputStream(userName, Nfs3Utils.getFileIdPath(handle), namenodeId)` (`:789-790`) and then a positional read `fis.read(offset, readbuffer, 0, count)` (`:797`).
2. `getDfsInputStream` (`DFSClientCache.java:334-345`) calls `inputstreamCache.get(key)`. On a miss, the loader (`:310-322`) opens a new stream with `client.open(inodePath)` (`DFSClient.java:1072-1078`, which fetches `LocatedBlocks`) and `client.createWrappedInputStream(dis)` (`DFSClient.java:992-1004`; this is a `CryptoInputStream` for encrypted files).
3. The cache is built at **the check line** [`DFSClientCache.java:151-155`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L151-L155) with `.maximumSize(DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE)` ([`:152`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L152)), `.expireAfterAccess(600 s)` and `.removalListener(inputStreamRemovalListener())`. The comparison happens inside Guava (shaded as `org.apache.hadoop.thirdparty.com.google.common.cache`, from `hadoop-shaded-guava` 1.4.0, `hadoop-project/pom.xml:99-101`, `:274-276`):
   - The cache is split into segments. With the default concurrency level of 4 and a maximum of 1024 there are 4 segments of about 256 entries each.
   - After each insert, a segment whose entry count exceeds its share evicts its least-recently-used entries until it is back within its share.
   - The Guava `CacheBuilder.maximumSize` javadoc says the cache "may evict an entry before this limit is exceeded or temporarily exceed the threshold while evicting". In steady state the total is therefore ≤ 1024, and slightly below 1024 when keys are unevenly spread across segments.
4. Outcomes of the check:
   - Below the limit: the new stream is kept and held until it expires or is evicted.
   - Limit reached: Guava removes the LRU entry and synchronously calls `inputStreamRemovalListener` (`DFSClientCache.java:293-308`), which calls `close()` on it.
     - `DFSInputStream.close()` (`DFSInputStream.java:722-`) marks the stream closed and drops the block reader.
     - `CryptoInputStream.close()` (`CryptoInputStream.java:~806-813`) calls `freeBuffers()`. That frees its direct buffers at once through `CryptoStreamUtils.freeDB` → `CleanerUtil` (`CryptoStreamUtils.java:47-57`); it does not wait for GC.
     - The evicted object is then unreachable (no other holder; `DFSClient.open` does not register streams), so its heap is collected at the next GC.
   - A reader that already holds an evicted stream gets `IOException("Stream closed")` and invalidates the key (`RpcProgramNfs3.java:800-806`).
5. Overshoot and bypass paths:
   - (a) Count, not bytes: per-entry cost varies with file block count (prefetched locations) and with encryption (direct buffers). The byte bound is 1024 × the largest per-entry cost.
   - (b) Entries being loaded concurrently by RPC handler threads, and evicted streams still held by an in-flight READ, exist briefly outside the count.
   - (c) If the owning `DFSClient` was already closed (the user was evicted from the 256-entry client cache, `DFSClientCache.java:276-291`), `DFSInputStream.close()` throws at `dfsClient.checkOpen()`. `CryptoInputStream.close()` then never reaches `freeBuffers()`, and its direct buffers are freed only when GC runs the `DirectByteBuffer` cleaner.
   - (d) Expiry by TTL is lazy, per segment: Guava does cleanup during access to that segment. Idle expired streams can therefore stay in memory until their segment is touched.
   - (e) Any Guava size check in the library code applies to all users together. The cap is per gateway, not per user.

**A4. Other consumers.** Other memory in the gateway outside this cap:
- The `DFSClient` cache (≤ 256 clients, `DFSClientCache.java:64`, `:146-149`).
- The per-request READ buffer `new byte[min(nfs.rtmax, count)]` (`RpcProgramNfs3.java:781-782`; up to 1 MiB, transient).
- Block readers and their packet buffers during each positional read; they are created and closed per read (`DFSInputStream.java:1169-1254`).
- The DFSClient socket cache and dead-node detector.
- The write path: `OpenFileCtxCache` bounded by `nfs.max.open.files` (default 256, `NfsConfigKeys.java:41-42`), with write buffers spilled to `nfs.dump.dir`.
- The Netty RPC buffers.

**A5. Evidence beyond the source.**
- `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md`:
  - proxy-user setup: `:42-56`
  - starting `portmap` (root) and `nfs3`: `:202-225`
  - mount command: `:280`
  - `/jmx` on port 50079: `:166`
- Guava `CacheBuilder` javadoc, `maximumSize` and `removalListener` (https://guava.dev/releases/snapshot-jre/api/docs/com/google/common/cache/CacheBuilder.html): size-based eviction is approximate (it may evict before the limit), and removal listeners run synchronously during cache maintenance unless they are wrapped.
- Existing tests:
  - `TestDFSClientCache.testEviction` (`TestDFSClientCache.java:42-63`) covers only the client cache, not the input-stream cache.
  - `TestRpcProgramNfs3.setup`/`testEncryptedReadWrite` (`TestRpcProgramNfs3.java:124-168`, `:344-372`) is the template for driving READ over an encryption zone in one JVM.

## B. Verification solution

**B1. Claim under test.** When the gateway serves first reads of N distinct files:
- The number of open streams it keeps (`inputstreamCache.size()`, and live `DFSInputStream`/`CryptoInputStream` objects) is min(N, C), where C is `DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE` (1024 stock, 256 patched).
- For files in an encryption zone, the direct memory held grows by about 32 KiB per stream up to C streams, then stays flat.

The claim is wrong if either quantity keeps growing with N past C.

### B2. Unit tier

**B2a. Environment and build.**
- Host and toolchain: a Linux host with JDK 8 and Maven ≥ 3.3.
- Source copy: copy the source to local disk, e.g. `rsync -a ~/hadoop-3.4.2/ /mydata/s4/hadoop-unit/`. Never build in the shared tree.
- Build the prerequisites: `cd /mydata/s4/hadoop-unit && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test: `hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestInputStreamCacheBound.java` (same package, so `RpcProgramNfs3.read(XDR, SecurityHandler, SocketAddress)` and `DFSClientCache.getDfsInputStream` are reachable).
- JVM: the surefire default `-Xmx2048m` (`hadoop-project/pom.xml:187`). Add `-XX:MaxDirectMemorySize=1g` through `-DextraJavaTestArgs="-XX:MaxDirectMemorySize=1g"` so direct allocations are not the limiting factor.
- Set `test.build.data` to a local path: `-Dtest.build.data=/mydata/s4/unit-data`.

**B2b. Knobs.**
- **C = 1024**: the stock tree.
- **C = 256**: in a second copy (`/mydata/s4/hadoop-unit-256/`), edit `DFSClientCache.java:76` to `= 256`, then run `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs install -DskipTests` there.
- Why these two: 256 gives a clearly separate plateau and still yields 4 Guava segments, because 4 × 20 ≤ 256. Without the patched copy the plateau could be confused with something workload-related.
- The secondary variable is the file type: plain files vs files in an encryption zone.

**B2c. Workload.** The test does the following.
1. Setup, copied from `TestRpcProgramNfs3.setup` (`TestRpcProgramNfs3.java:124-168`):
   - Proxy-user config for `user.name`, plus a `jceks://file` key provider under the test root.
   - `MiniDFSCluster` with 1 DataNode.
   - `Nfs3` with ports 0 and `dfs.nfs.exports.allowed.hosts="* rw"`.
   - `DFSTestUtil.createKey("k1", cluster, config)` and `HdfsAdmin.createEncryptionZone(/zone, "k1", NO_TRASH)`.
   - A mocked `SecurityHandler` returning `user.name`.
2. Create files:
   - `/plain/f0..f4095` and `/zone/f0..f4095`, each 4096 bytes, replication 1 (`DFSTestUtil.createFile(hdfs, p, 4096, (short)1, seed)`).
   - Record each `fileId` from `nn.getRpcServer().getFileInfo(p).getFileId()`.
   - Disk: 8192 × 4 KiB ≈ 32 MiB.
3. Part A (encrypted, realistic path): for i = 0..4095, send `nfsd.read(xdr(READ3Request(new FileHandle(fileId_i, nnid), 0, 4096)), securityHandler, localhost:1234)` and assert `NFS3_OK`. Each READ is a distinct key, so it is one cache miss and one new stream.
   - Arithmetic: N = 4096 = 4 × 1024 (16 × 256), so the limit is reached at i = C−1 and exceeded 3× (or 15×) over.
   - The whole loop must finish well inside the 600 s TTL, or expiry would lower the counts. Log elapsed time.
4. Part B (plain files, same loop over `/plain/f*`), in a fresh `Nfs3` instance or a fresh test method with its own cluster, so the cache starts empty.
5. Part C (closedness, encrypted):
   - Get the gateway's `DFSClientCache` by reflection (`RpcProgramNfs3.clientCache`, `RpcProgramNfs3.java:156`). Call `getDfsInputStream(user, "/.reserved/.inodes/"+fileId_i, nnid)` directly for i = 0..2047 and keep every returned `FSDataInputStream` in a list.
   - Afterwards, call `s.read(0, b, 0, 1)` on each kept stream and count how many throw `IOException("Stream closed")`.
   - The kept strong references prevent GC, so Part C also shows whether direct memory is released by `close()` rather than by GC.

**B2d. Observables and instruments.** At checkpoints N ∈ {128, 256, 512, 1024, 1100, 1536, 2048, 3072, 4096}, the test logs:
- **S** = `inputstreamCache.size()`, after `inputstreamCache.cleanUp()`. The field is read by reflection: `DFSClientCache.class.getDeclaredField("inputstreamCache")`, `setAccessible(true)`.
- **D** = `BufferPoolMXBean` named `direct` → `getMemoryUsed()` minus the value taken just before the loop, and **Dc** = its `getCount()` delta (`ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)`).
- **H** = heap used after `System.gc()` twice (`MemoryMXBean.getHeapMemoryUsage().getUsed()`), as a coarse secondary.
- In Part C, **E** = the number of kept streams that report "Stream closed".

Live object counts can additionally be taken from outside with `jcmd <surefire-pid> GC.class_histogram | egrep 'org.apache.hadoop.hdfs.DFSInputStream$|org.apache.hadoop.crypto.CryptoInputStream$'`. The test pauses 20 s at N = 1024 and N = 4096 (log line "PAUSE") to allow this.

Not observable directly: Guava's per-segment counts and the per-entry byte size. The per-entry size is inferred as D/S and H/S below the cap. The in-JVM DataNode shares the direct pool; it is cancelled out by the baseline and by the plain-file control.

**B2e. Procedure.**
1. Write the test as in B2c and B2d in both copies (1024 and 256).
2. `cd /mydata/s4/hadoop-unit && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestInputStreamCacheBound -Dtest.build.data=/mydata/s4/unit-data -DextraJavaTestArgs="-XX:MaxDirectMemorySize=1g" 2>&1 | tee /mydata/s4/unit-1024.log`
3. While the test is in a PAUSE: `jps -l | grep surefire`, then run `jcmd <pid> GC.class_histogram` and save the output.
4. Repeat steps 2–3 in `/mydata/s4/hadoop-unit-256` and save the output to `unit-256.log`.
5. Extract the checkpoint lines (`N=… S=… D=… Dc=… H=…`, and `E=…` for Part C) into a table.

**B2f. Predictions.**

| N | S (C=1024) | S (C=256) | D encrypted (C=1024) | D encrypted (C=256) | D plain |
|---|---|---|---|---|---|
| 128 | 128 | 128 | ≈ 128 × 32 KiB = 4 MiB | ≈ 4 MiB | ≈ 0, flat (no per-stream direct buffers) |
| 256 | 256 | ≤ 256 (≥ ~240) | ≈ 8 MiB | ≈ 8 MiB | ≈ 0 |
| 512 | 512 | ≤ 256 | ≈ 16 MiB | ≤ 8 MiB | ≈ 0 |
| 1024 | ≤ 1024 (≥ ~990) | ≤ 256 | ≈ 32 MiB | ≤ 8 MiB | ≈ 0 |
| 1100–4096 | ≤ 1024, → 1024 by N=2048 | ≤ 256, = 256 | flat ≈ 32 MiB (±2 MiB) | flat ≈ 8 MiB | ≈ 0 |

- Dc follows 4 × S for encrypted files.
- Part C at C = 1024, N = 2048: E = 2048 − S ≈ 1024. Direct memory still plateaus at ≈ 32 MiB even though all 2048 stream objects are strongly referenced, because `freeBuffers()` runs on close.
- H below the cap rises by a few KiB per stream (roughly 1–5 KiB for 1-block files) and stays flat past the cap.
- Class histogram at N = 4096: `CryptoInputStream` and `DFSInputStream` instance counts ≈ S, plus a small number from the test client itself.
- The claim is wrong if, for N > C, S > C, or D (encrypted) continues to grow by about 32 KiB per additional file, or E ≈ 0.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| S = min(N, C) (allowing ≤ ~3% under C), D_enc plateaus at ≈ C × 32 KiB, E ≈ N − C | Claim confirmed at unit level: the count cap evicts, closes, and releases the memory. |
| S plateaus at C but D_enc keeps growing | Eviction happens but `close()` does not free the direct buffers (e.g. A3.5c path). The count is capped but memory is not: claim refuted for memory. |
| S > C, growing with N | Size bound not enforced: claim refuted. |
| Plateau the same for C = 1024 and C = 256 | The plateau is not set by the constant (e.g. TTL expiry or test error): claim not confirmed. |
| D_enc never grows even below C | Wrapper not encrypted (zone setup failed) or buffers not allocated. The measurement cannot see the memory; fix the setup (positive control failed). |
| Elapsed time > 600 s, or S drops | TTL expiry interferes; rerun faster or with fewer files. |

**B2h. Controls.**
- Plain-file run: the same loop with no direct buffers. It separates per-stream direct memory from the DataNode and block-reader direct pools.
- Two values of C: the plateau must move with the constant.
- Below-cap points: the positive control. They show per-stream memory moves with N where no cap binds, so a plateau is not a measurement saturation.
- Part C with strong references: rules out GC as the release mechanism.
- Distinct keys only: rules out repeated hits being mistaken for a cap.

### B3. Cluster tier

**B3a. Environment and build.**
- Host: one Linux host (pseudo-distributed) with root/sudo, which is needed for Hadoop's portmap on port 111 and for `mount -t nfs`, and with the `nfs-common` client installed.
- Build in a local copy: `cd /mydata/s4/hadoop-dist-src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/s4/hadoop-base` (`HADOOP_HOME`).
- Patched variant: build `hadoop-hdfs-project/hadoop-hdfs-nfs` in the 256 copy and replace `$(find $HADOOP_HOME/share -name 'hadoop-hdfs-nfs-3.4.2.jar')` in a second unpacked distribution, `/mydata/s4/hadoop-base-256`.
- Daemons: NameNode, one DataNode, portmap (root), nfs3 (as the user). YARN is not needed.
- `hadoop-env.sh`:
  - `export HADOOP_LOG_DIR=/mydata/s4/logs`, `HADOOP_PID_DIR=/mydata/s4/pids`.
  - `export HDFS_NFS3_OPTS="-Xmx1g -XX:MaxDirectMemorySize=512m"`.
  - `export HADOOP_HEAPSIZE_MAX=1g`.
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=/mydata/s4/tmp`.
  - `hadoop.proxyuser.$USER.hosts=*`, `hadoop.proxyuser.$USER.groups=*` (HdfsNfsGateway.md:42-56).
  - `hadoop.security.key.provider.path=jceks://file@/mydata/s4/keys/kms.jks`. A local Java keystore is readable by NameNode and gateway on the same host, so no KMS daemon is needed; this is the same mechanism as `TestRpcProgramNfs3.java:136-140`.
- `hdfs-site.xml`:
  - `dfs.replication=1`.
  - `dfs.namenode.name.dir=/mydata/s4/nn`, `dfs.datanode.data.dir=/mydata/s4/dn`.
  - `nfs.dump.dir=/mydata/s4/nfs-dump`.
  - `nfs.exports.allowed.hosts=* rw`.
  - `dfs.encryption.key.provider.uri=jceks://file@/mydata/s4/keys/kms.jks`.
- Disk: about 40 MiB of blocks plus logs on local `/mydata`.

**B3b. Knobs.**
- C = 1024 (`hadoop-base`) and C = 256 (`hadoop-base-256`).
- Switching C means stopping nfs3, switching `HADOOP_HOME`, and restarting nfs3. No refresh is possible.
- File type: plain `/plain` vs encrypted `/zone`.

**B3c. Workload.**
- Data: create the key with `hadoop key create k1`, `hdfs dfs -mkdir /zone /plain` and `hdfs crypto -createZone -keyName k1 -path /zone`. Generate 4096 local files of 4 KiB in `/mydata/s4/gen/` (`for i in $(seq 0 4095); do head -c 4096 /dev/urandom > /mydata/s4/gen/f$i; done`). Then `hdfs dfs -put /mydata/s4/gen/* /zone/` and `hdfs dfs -put /mydata/s4/gen/* /plain/`.
- Mount: `sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync localhost:/ /mnt/hdfs-nfs` (HdfsNfsGateway.md:280).
- Driver:
  - Read each file once, in order, through the mount: `cat /mnt/hdfs-nfs/zone/f$i > /dev/null`, run as the same user. The first read of each file is a kernel cache miss, so one or more NFS READs with the same key reach the gateway.
  - Stop at checkpoints N ∈ {256, 512, 1024, 1536, 2048, 4096}.
  - Drop the kernel cache before the run (`sync; echo 3 | sudo tee /proc/sys/vm/drop_caches`), not between checkpoints.
  - Then remount fresh (umount and mount) and do the same for `/plain` after restarting nfs3, so the cache is empty.
- Arithmetic: 4096 distinct files is 4 × 1024, so the cap is exceeded 3×.
- Duration: each read takes a few ms, so 4096 reads take well under 600 s. Record the start and end time and the time of each checkpoint, so it can be shown that no TTL expiry occurred.

**B3d. Observables and instruments.** Gateway pid from `jps -l | grep Nfs3` (or `pgrep -f nfs3.Nfs3`). At each checkpoint:
- Direct memory: `curl -s 'http://localhost:50079/jmx?qry=java.nio:type=BufferPool,name=direct'` → `MemoryUsed` and `Count`.
- Live streams: `jcmd <pid> GC.class_histogram | egrep 'org.apache.hadoop.hdfs.DFSInputStream$|org.apache.hadoop.crypto.CryptoInputStream$'`. This triggers a full GC and gives the live instance count; it is the cluster-tier proxy for cache size.
- Heap after that GC: `jstat -gc <pid>` (OU + EU + S0U + S1U), or `/jmx?qry=java.lang:type=Memory` → `HeapMemoryUsage.used`.
- Optionally the process RSS: `grep VmRSS /proc/<pid>/status`. It is coarse, because the JVM keeps heap pages.
- Gateway read counts from `/jmx?qry=Hadoop:service=Nfs3,*`, to confirm READs arrived.

Not directly observable: `inputstreamCache.size()` itself (no metric). The live-instance histogram is the stand-in.

**B3e. Procedure.**
1. `hdfs namenode -format`, `start-dfs.sh`. Create the key, zone and files as in B3c.
2. `sudo $HADOOP_HOME/bin/hdfs --daemon start portmap`. Then `hdfs --daemon start nfs3` as the user, with `HDFS_NFS3_OPTS` set. Check with `rpcinfo -p localhost` and `showmount -e localhost`.
3. Baseline: `MemoryUsed`, histogram and heap with nothing read.
4. Mount, drop caches, and read `/zone/f0..f4095` in order, taking the B3d readings at each checkpoint.
5. Expiry control: wait 660 s with no access, then read 64 not-yet-read files, `/plain/f0..f63` (this touches all segments and triggers cleanup). Take readings.
6. `umount`, `hdfs --daemon stop nfs3`, restart nfs3, mount again, and repeat step 4 on `/plain` (plain control).
7. Stop nfs3, set `HADOOP_HOME=/mydata/s4/hadoop-base-256` for the gateway only (same HDFS), restart nfs3, and repeat steps 4 and 6.
8. Cleanup per B4.

**B3f. Predictions.**
- Encrypted, C = 1024:
  - Live `CryptoInputStream` count ≈ min(N, 1024) (from N ≥ ~1100, about 1024 and never more).
  - `MemoryUsed` delta ≈ 32 KiB × min(N, 1024): about 8 MiB at 256, about 32 MiB from 1024 onward, flat up to N = 4096 (±10% for DFSClient packet buffers).
  - Heap delta: a few MiB below the cap, flat after it.
- Encrypted, C = 256: counts ≈ min(N, 256) and direct delta plateaus at about 8 MiB from N = 256.
- Plain: live `DFSInputStream` count follows the same min(N, C), and direct memory does not grow with N.
- After the 660 s idle period plus 64 reads: live count ≈ 64 (expired entries removed as segments are touched) and, because those 64 are plain files, direct delta ≈ 0, i.e. back near the baseline.
- The claim is wrong if the live stream count or direct delta grows past C at N = 2048 or 4096.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Live streams = min(N, C), direct plateau ≈ C × 32 KiB, plateau moves 1024 → 256 with the patched jar | Claim confirmed: the constant governs the memory the gateway holds for open read streams. |
| Live streams keep growing with N past C | Cap not enforced in the real gateway: claim refuted. |
| Live streams capped but direct keeps growing | Evicted streams do not release direct memory (A3.5c or similar): claim refuted for memory. |
| Same plateau for 1024 and 256 | Plateau not caused by the constant (e.g. READs not reaching the gateway, the kernel cache serving them, TTL): not confirmed; check Nfs3 metrics. |
| Nothing grows even below C | Positive control failed (reads not reaching the gateway, or zone not encrypted): not confirmed; check `hdfs crypto -listZones` and the READ metrics. |
| After idle + touch, memory returns to near the baseline | Confirms the held memory was the cache's (attribution control). |

**B3h. Controls.**
- Plain-file run (no direct buffers per stream).
- Patched C = 256 distribution, which changes only the nfs jar.
- Below-cap checkpoints as the positive control.
- Expiry-and-touch release as attribution.
- Drop caches before the run, plus Nfs3 READ metrics, to confirm each first read reached the gateway.
- Timestamps to exclude TTL expiry inside the run.

**B4. Risks and cleanup.**
- Disk: all data, logs, keystore and dump directories are under `/mydata/s4/`, on local disk; nothing is on shared storage. Sizes: the unit tier about 100 MiB of test data; the cluster tier about 40 MiB of HDFS blocks plus the about 1 GiB distribution.
- Ports: 111 (portmap, root), 2049/4242 (nfs3/mountd), 50079 (gateway HTTP), 9000/9870/9866/9864 (HDFS).
  - Stop the system `rpcbind`/`nfs-server` first only if they are not in use by others. Otherwise run the gateway as root with `HDFS_NFS3_SECURE_USER` and the system rpcbind (HdfsNfsGateway.md:227).
  - Restart the system services afterwards if they were stopped.
- Cleanup:
  1. `sudo umount /mnt/hdfs-nfs`.
  2. `hdfs --daemon stop nfs3`, `sudo $HADOOP_HOME/bin/hdfs --daemon stop portmap`, `stop-dfs.sh`.
  3. `jps` (and `sudo jps`) must show no NameNode, DataNode, Nfs3, Portmap or surefire JVM.
  4. `rm -rf /mydata/s4/{tmp,nn,dn,nfs-dump,gen,unit-data}` once the readings are saved.
  5. The unit tier leaves no daemons; check `jps` for stray `surefirebooter` processes after an aborted run.
- Never build in or add the test file to the shared source tree; use the local copies only.

## C. Sources read

- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java (lines 146-191, 700-830)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3HttpServer.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestDFSClientCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java (lines 115-420)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java (lines 120-260, 720-745, 1169-1260, 1456-1475)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java (lines 909, 990-1010, 1040-1100)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/client/impl/DfsClientConf.java (prefetch)
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/HdfsKMSUtil.java (lines 187-199)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/crypto/CryptoInputStream.java (lines 112-145, 300-425, 785-822)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/crypto/CryptoStreamUtils.java (lines 47-67)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeysPublic.java (line 794)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/util/CleanerUtil.java (grep)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/http/HttpServer2.java (grep, /jmx servlet)
- hadoop-hdfs-project/hadoop-hdfs/src/main/bin/hdfs (nfs3/portmap subcommands)
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md
- hadoop-project/pom.xml (lines 99-111, 187, 269-276)
- BUILDING.txt (lines 1-10, 360-370)
- https://guava.dev/releases/snapshot-jre/api/docs/com/google/common/cache/CacheBuilder.html (maximumSize, removalListener; cited from the published javadoc)

## D. Stage-4 feedback

none yet
