# AsyncDataService_MAXIMUM_THREADS_PER_VOLUME — verification solution  <!-- file: cases/AsyncDataService_MAXIMUM_THREADS_PER_VOLUME-AsyncDataService-MAXIMUM_THREADS_PER_VOLUME--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`AsyncDataService.java:54`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java#L54-L56) — the `new ThreadPoolExecutor(CORE_THREADS_PER_VOLUME, MAXIMUM_THREADS_PER_VOLUME, ..., new LinkedBlockingQueue<Runnable>(), ...)` statement in the constructor `AsyncDataService()`. There is no `if` in Hadoop code at this line; the comparison against the limit is the JDK's own worker-count check inside `ThreadPoolExecutor.execute`/`addWorker` (`workerCount < corePoolSize`, `workerCount >= maximumPoolSize`), parameterised here. |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `negative` — the constant caps the number of write-back **threads** of the NFS gateway's thread pool, not memory or disk; and it is inert even for threads, because the pool's queue is an unbounded `LinkedBlockingQueue`, so the pool never grows past `CORE_THREADS_PER_VOLUME` = 1. |
| Ground | (1) Resource is a thread count (each thread costs only a stack), not a memory/disk-significant object; the buffered write data lives in per-file `OpenFileCtx.pendingWrites`, whose size is governed by client concurrency, `nfs.wtmax`, the 1 MiB `DUMP_WRITE_WATER_MARK` and `nfs.max.open.files`, none of which reads this constant. (2) With an unbounded queue, `maximumPoolSize` "doesn't have any effect" (JDK 8 `ThreadPoolExecutor` javadoc), so even the thread count does not follow it. |

## A. Constraint trace

**A1. The constraint.**
- Name: `MAXIMUM_THREADS_PER_VOLUME` in `org.apache.hadoop.hdfs.nfs.nfs3.AsyncDataService` (qualified because the same bare name is declared in `hadoop-common/.../util/AsyncDiskService.java:52` and `hadoop-hdfs/.../RamDiskAsyncLazyPersistService.java:55`).
- Kind: hard-coded constant, `private static final int`.
- Declared: [`AsyncDataService.java:39`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java#L39) `private static final int MAXIMUM_THREADS_PER_VOLUME = 4;`
- No `*-default.xml` entry; not a configuration key or JVM property.
- Unit: threads. Default 4 (the literal). Note "per volume" is a misnomer copied from the DataNode's disk service: the NFS gateway creates exactly one `AsyncDataService` per gateway (`WriteManager.startAsyncDataService`, `WriteManager.java:104-111`, called from `RpcProgramNfs3.java:255`), not one per volume.
- Other sources of the same pool bound (named per the naming rule): `CORE_THREADS_PER_VOLUME = 1` (`AsyncDataService.java:37`), which is the bound that actually binds (A3); `THREADS_KEEP_ALIVE_SECONDS = 60` (`AsyncDataService.java:41`) and `allowCoreThreadTimeOut(true)` (`AsyncDataService.java:59`), which let even the single core thread exit when idle.
- How it can be set: not settable. Changing it needs a source edit and a rebuild of `hadoop-hdfs-nfs` (or, in a test JVM only, reflective access to the private `executor` field followed by `ThreadPoolExecutor.setMaximumPoolSize(int)`, which is a public JDK method). In a cluster a change needs the `hadoop-hdfs-nfs-3.4.2.jar` replaced and the `nfs3` daemon restarted.
- Read by: the HDFS NFS gateway daemon (`hdfs --daemon start nfs3`), in `RpcProgramNfs3` → `WriteManager` → `AsyncDataService`.

**A2. What it caps.** The `maximumPoolSize` of the gateway's write-back `ThreadPoolExecutor`: the most worker threads that may concurrently run `WriteBackTask`s, each of which drains one file's `OpenFileCtx.pendingWrites` into HDFS (`AsyncDataService.java:131-138` → `OpenFileCtx.executeWriteBack`, `OpenFileCtx.java:1020-1056`). The quantity compared against it is the executor's worker count. It is a thread (and therefore concurrency) cap, not a cap on memory or disk. The memory that is relevant on this path — buffered NFS WRITE payloads (`WriteCtx.data`, `WriteCtx.java:120`) held in `pendingWrites` (`OpenFileCtx.java:123`) — and the disk relevant on this path — the dump files under `nfs.dump.dir` — are not compared against this constant anywhere.

**A3. Mechanism.**
1. Gateway start: `RpcProgramNfs3.java:255` → `WriteManager.startAsyncDataService()` (`WriteManager.java:104-111`) → `new AsyncDataService()`.
2. [`AsyncDataService.java:54-56`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java#L54-L56): `new ThreadPoolExecutor(CORE_THREADS_PER_VOLUME /*1*/, MAXIMUM_THREADS_PER_VOLUME /*4*/, 60 s, new LinkedBlockingQueue<Runnable>() /*capacity Integer.MAX_VALUE*/, threadFactory)`. Threads are created in `ThreadGroup "async data service"` (`AsyncDataService.java:42,47-52`) with default names `Thread-N`.
3. A WRITE3 RPC: `WriteManager.handleWrite` → `OpenFileCtx.receivedNewWrite` (`WriteManager.java:211-213`) → `receivedNewWriteInternal` (`OpenFileCtx.java:642-685`) → `addWritesToCache` puts a `WriteCtx` holding the request's `ByteBuffer` into `pendingWrites` (`OpenFileCtx.java:563-581`). If the write is sequential (`offset == nextOffset`), `checkAndStartWrite` (`OpenFileCtx.java:623-640`) submits a `WriteBackTask` only if no task is already active for this file (`asyncStatus`), so there is at most one task per file in the queue or running.
4. `AsyncDataService.execute` (`AsyncDataService.java:65-75`) → `ThreadPoolExecutor.execute(task)`. JDK logic (JDK 8 javadoc, "Core and maximum pool sizes" and "Queuing"): if fewer than `corePoolSize` (1) workers exist, start a new worker; otherwise `offer` to the queue, which never fails for an unbounded `LinkedBlockingQueue`; only when the offer fails is a worker added up to `maximumPoolSize`. Hence the branch that compares against `MAXIMUM_THREADS_PER_VOLUME` is never reached with a rejected offer, and the pool never exceeds 1 worker (a second worker can only appear transiently via the "recheck: workerCount == 0 → addWorker(null,false)" path, which still does not exceed 1).
5. Outcome when the "limit" is reached: there is no rejection and no back-pressure. Further `WriteBackTask`s wait in the unbounded queue. Write-back across all open files is serialised on one thread; a file whose task is queued keeps its `pendingWrites` in memory until the single worker reaches it.
6. Memory controls that do act on the same data, independent of this constant:
   - Sequential writes are not replied to until written (`receivedNewWriteInternal` only replies immediately for the non-sequential branch, `OpenFileCtx.java:657-684`; sequential replies are sent from `doSingleWrite`), so sequential buffering per file is bounded by the NFS client's outstanding-RPC window × `nfs.wtmax` (default 1 MiB, `NfsConfigKeys.java:36-37`).
   - Non-sequential (out-of-order) writes are replied to immediately and counted in `nonSequentialWriteInMemory` (`OpenFileCtx.java:571-573`); `waitForDump` (`OpenFileCtx.java:272-300`) dumps them to `nfs.dump.dir` once they reach `DUMP_WRITE_WATER_MARK = 1 MiB` per file (`OpenFileCtx.java:73`) when `nfs.file.dump=true` (default, `NfsConfigKeys.java:29-32`, `RpcProgramNfs3.java:200-210`).
   - The number of open `OpenFileCtx` is capped by `nfs.max.open.files` (default 256, `NfsConfigKeys.java:41-42`, `OpenFileCtxCache.java:118-137`).
7. Bypass/overshoot: the queue is unbounded (`AsyncDataService.java:56`), but because of the one-task-per-file rule (step 3) its length is ≤ number of open files ≤ `nfs.max.open.files`; each `WriteBackTask` holds only a reference to an `OpenFileCtx` (`AsyncDataService.java:113`), so the queue itself is not memory-significant.

**A4. Other consumers.** Gateway heap is also used by Netty RPC buffers for in-flight requests, `pendingCommits` (`OpenFileCtx.java:125`), the DFSClient output streams' packet queues (`dfs.client.write.max-packets-in-flight` etc.) per open file, the `DFSClientCache`, and READ/READDIR responses (`nfs.rtmax`, `nfs.dtmax`). Local disk: `nfs.dump.dir` dump files (governed by `nfs.file.dump` and `DUMP_WRITE_WATER_MARK`), daemon logs. None of these is controlled by `MAXIMUM_THREADS_PER_VOLUME`.

**A5. Evidence beyond the source.**
- JDK 8 `ThreadPoolExecutor` javadoc, "Queuing → Unbounded queues": "no more than corePoolSize threads will ever be created. (And the value of the maximumPoolSize therefore doesn't have any effect.) ... it admits the possibility of unbounded work queue growth" — https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadPoolExecutor.html
- `hdfs-default.xml:2280-2289` (`nfs.dump.dir`) and `HdfsNfsGateway.md:121-134`: out-of-order writes are dumped once they exceed ~1 MB per file — the memory bound that does act on this path.

## B. Verification solution

**B1. Claim under test.** Varying `AsyncDataService.MAXIMUM_THREADS_PER_VOLUME` (1, 4, 16) does not change (a) the number of write-back threads the NFS gateway runs (always ≤ 1) or (b) the gateway's memory held for buffered writes (peak bytes in `pendingWrites`, peak heap, NMT thread memory) or its dump-directory disk usage, under an identical many-file write workload; whereas changing `CORE_THREADS_PER_VOLUME` does change the thread count, and the workload/dump settings do move memory.

### B2. Unit tier

**B2a. Environment and build.** Linux, JDK 8, Maven 3.3+. Copy the tree to local disk: `rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/` (never build in the shared copy). Build once: `cd /mydata/<run>/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`. New test class `hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestAsyncDataServicePoolCap.java` (same package, so package-private `execute`, `WriteBackTask`, `OpenFileCtx.getPendingWritesForTest()` and `RpcProgramNfs3.getWriteManager()` are reachable). Surefire default heap is `-Xmx2048m` (`hadoop-project/pom.xml:187`); add `-XX:NativeMemoryTracking=summary` via `-DextraJavaTestArgs="-XX:NativeMemoryTracking=summary"` if NMT readings are wanted. Run: `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestAsyncDataServicePoolCap#<method>`.

**B2b. Knobs.** `M` = maximum pool size ∈ {1, 4 (shipped), 16}; control knob `C` = core pool size ∈ {1 (shipped), 4}. Set in-JVM after construction by reflection: `Field f = AsyncDataService.class.getDeclaredField("executor"); f.setAccessible(true); ThreadPoolExecutor ex = (ThreadPoolExecutor) f.get(svc); ex.setMaximumPoolSize(M); ex.setCorePoolSize(C);` (for C > M set max first). For the U2 test, reach the gateway's instance via `nfsd.getWriteManager()` then reflect on `WriteManager.asyncDataService`. Cross-check once by editing the literal instead (`sed -i 's/MAXIMUM_THREADS_PER_VOLUME = 4;/MAXIMUM_THREADS_PER_VOLUME = 16;/' .../AsyncDataService.java`, then `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs install -DskipTests`) and running U1 with M left untouched; result must match the reflective M=16 run. Values chosen: 1 = the floor, 4 = shipped, 16 = far above the number of concurrently busy files so any effect would show.

**B2c. Workload.**
- **U1 (executor operand).** `svc = new AsyncDataService()`; apply knobs; submit N = 64 Runnables via `svc.execute(r)`, each `r` doing `started.countDown(); release.await();` (latch-blocked). Wait 2 s. 64 ≫ 16, so if `maximumPoolSize` were reachable, the pool would reach M.
- **U2 (memory on the real write path).** In-JVM `MiniDFSCluster` (1 DN, replication 1) + `Nfs3` gateway, set up exactly as `TestWrites.testOOOWrites` (`TestWrites.java:568-605`: proxy-user config, `nfs3.mountd.port=0`, `nfs3.server.port=0`, `nfs3.startServiceInternal(false)`), with `nfs.dump.dir` set to a local temp dir. Create F = 16 files with `nfsd.create`. Then from F caller threads (one per file) issue W = 64 sequential `WRITE3Request(handle, i*S, S, UNSTABLE, buf)` with S = 256 KiB via `nfsd.write(xdr, null, xid, securityHandler, addr)` as fast as possible (the null channel makes replies no-ops, `Nfs3Utils.java:140-145`, so callers are not throttled — this is the worst case for buffering). Total data F·W·S = 16·64·256 KiB = 256 MiB, well under the 2 GiB test heap. Then `waitWrite` per file (as in `TestWrites`).
- **U2-OOO (positive control for a memory cap that binds).** Same, but each file's 64 writes are issued in reverse offset order (all out-of-order except the last), once with `nfs.file.dump=true` and once with `nfs.file.dump=false`. Per file 64·256 KiB = 16 MiB of non-sequential data, ≫ 1 MiB water mark.

**B2d. Observables and instruments.**
- U1: `ex.getPoolSize()`, `ex.getLargestPoolSize()`, `ex.getActiveCount()`, `ex.getQueue().size()`, and `threadGroup.activeCount()` (reflect `AsyncDataService.threadGroup`), sampled after the 2 s wait.
- U2: a sampler thread every 10 ms reads, for each file's `OpenFileCtx ctx = nfsd.getWriteManager().getOpenFileCtxCache().get(handle)`, `Σ ctx.getPendingWritesForTest().values()` `WriteCtx.getCount()` (buffered bytes, the check-adjacent memory operand) and records the max; also `ex.getLargestPoolSize()` at the end, and the max number of threads in group "async data service" whose `Thread.getStackTrace()` contains `OpenFileCtx.executeWriteBack` (concurrently active write-backs). Heap: `MemoryMXBean.getHeapMemoryUsage().getUsed()` peak (noisy; secondary). NMT: `jcmd <surefire pid> VM.native_memory summary` → `Thread (thread #...)` at the end of the write phase.
- U2-OOO: peak Σ pending bytes, `du -sb <nfs.dump.dir>` after the writes.
- Not directly observable: per-thread stack usage (only reserved/committed via NMT).

**B2e. Procedure.**
1. Build (B2a). Write the test class with methods `u1(M, C)`, `u2(M, C)`, `u2ooo(dump)` parameterised via system properties (`-Dcap.M=..`, `-Dcap.C=..`, `-Dcap.dump=..`), printing one line `RESULT key=value ...` per run.
2. For M in 1 4 16 (C=1): `mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestAsyncDataServicePoolCap#u1 -Dcap.M=$M -Dcap.C=1`. Then control C=4, M=16.
3. Same loop for `#u2`, 3 repetitions each.
4. `#u2ooo` with dump=true and dump=false, M=4, C=1.
5. Literal-edit cross-check (B2b) for U1 with M=16.
6. Record `RESULT` lines from `target/surefire-reports/*-output.txt`.

**B2f. Predictions.**
- U1: for M = 1, 4, 16 with C = 1: `largestPoolSize = 1`, `poolSize = 1`, `activeCount = 1`, `queue.size = 63`. Control C = 4 (M = 16): `largestPoolSize = 4`, `queue.size = 60`.
- U2: largest pool size 1 and max concurrently active write-backs 1 for all M; peak Σ pending bytes equal across M within run-to-run spread (expect each M's median within ±20 % of M=4's), and of the order of the full 256 MiB minus what one thread drains during the enqueue phase. NMT thread count identical across M. Control C = 4: max concurrent active write-backs up to 4, peak pending bytes ≤ the C = 1 value.
- U2-OOO: dump=true → peak non-sequential bytes per file ≈ ≤ 1 MiB + one request (256 KiB), dump-dir size > 0 (up to ≈ 16 × 15 MiB); dump=false → peak ≈ 16 MiB per file (≈ 256 MiB total), dump dir empty.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `largestPoolSize` = 1 and peak pending bytes flat across M = 1/4/16, while C = 4 gives `largestPoolSize` = 4 and U2-OOO dump=true vs false differ by ≫ 1 MiB/file | Claim confirmed: constant does not govern threads or memory; instruments do see both a thread-pool change and a memory cap binding |
| `largestPoolSize` rises with M (e.g. 4 at M=4, 16 at M=16) | Claim refuted for threads (queue not unbounded as traced); re-check A3 |
| Peak pending bytes decrease monotonically with M beyond spread, with `largestPoolSize` > 1 | Claim refuted: the constant influences buffered memory (as a throughput, not a cap) |
| Peak pending bytes flat but C = 4 control also shows `largestPoolSize` = 1 | Not confirmed: knob injection failed (reflection on wrong instance) |
| U2-OOO dump=true and dump=false give the same peak | Not confirmed: positive control did not move; workload not reaching the water mark, or instrument broken |
| Peak pending bytes ≈ 0 in all U2 runs | Not confirmed: workload drained faster than enqueued; increase F, W or S |

**B2h. Controls.** C = 4 shows the thread instrument and reflection injection work. U2-OOO shows the pending-bytes instrument detects a binding memory cap on the same structure. Literal-edit run rules out reflection differing from construction-time values. Three repetitions per M bound noise. Same F, W, S, same MiniDFSCluster settings across M.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host with root/sudo (needed for `portmap` on port 111 and for `mount`), ≥ 16 GB RAM, ≥ 20 GB free local disk at `/mydata/<run>`. Build the distribution from the local copy: `cd /mydata/<run>/src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. Build three extra jars of `hadoop-hdfs-nfs` from three copies of the module with the literal edited: `MAXIMUM_THREADS_PER_VOLUME` = 1, 16, and a control jar with `CORE_THREADS_PER_VOLUME = 4` (and MAX = 16) (`mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs package -DskipTests` in each copy); keep the shipped jar as M = 4. Daemons (pseudo-distributed): NameNode, one DataNode, `portmap` (as root), `nfs3` (as the build user). Config:
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=/mydata/<run>/tmp`, `hadoop.proxyuser.<user>.groups=*`, `hadoop.proxyuser.<user>.hosts=*`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=/mydata/<run>/nn`, `dfs.datanode.data.dir=/mydata/<run>/dn`, `nfs.dump.dir=/mydata/<run>/nfs-dump`, `nfs.exports.allowed.hosts=localhost rw`, `nfs.superuser=<user>`, `dfs.namenode.accesstime.precision=3600000`.
- `hadoop-env.sh`: `HADOOP_LOG_DIR=/mydata/<run>/logs`, `HDFS_NFS3_OPTS="-Xms2g -Xmx2g -XX:NativeMemoryTracking=summary"`.
Client: the host's own kernel NFS client, mount point `/mydata/<run>/mnt`.

**B3b. Knobs.** M ∈ {1, 4, 16} by replacing `share/hadoop/hdfs/hadoop-hdfs-nfs-3.4.2.jar` with the corresponding jar; control jar C = 4. Each swap: unmount, `hdfs --daemon stop nfs3`, copy jar, `hdfs --daemon start nfs3`, remount (restart required; no refresh exists). Workload knob as positive control: F = 1 vs F = 16 concurrent writers.

**B3c. Workload.** F = 16 concurrent writers, each `dd if=/dev/zero of=/mydata/<run>/mnt/w$M/f$i bs=1M count=256 conv=fsync` (256 MiB per file, 4 GiB total, written to a 1-DN HDFS on local disk; delete between runs). Mount async (default) so the client keeps many WRITEs outstanding: `mount -t nfs -o vers=3,proto=tcp,nolock,noacl localhost:/ /mydata/<run>/mnt` (`HdfsNfsGateway.md:280` without `sync`). 16 files > 4 > 1 so if the pool could grow to M, up to 16 write-backs could run concurrently. Duration: until all dd finish (minutes); 3 repetitions per jar. Positive control: same with F = 1 (one dd of 4 GiB) on the M = 4 jar.

**B3d. Observables and instruments.** Sampled every 1 s during the run by a script:
- Concurrent write-back threads: `jstack $NFS3_PID | grep -c 'OpenFileCtx.executeWriteBack'`; record max. Total threads: `ls /proc/$NFS3_PID/task | wc -l`.
- Memory: `jstat -gc $NFS3_PID 1000` (OU + EU + S0U/S1U = used heap; record peak OU after young GCs); `grep VmRSS /proc/$NFS3_PID/status`; at peak and at end `jcmd $NFS3_PID VM.native_memory summary` (Thread section: thread count and committed stack).
- Disk: `du -sb /mydata/<run>/nfs-dump` each second; `hdfs dfs -du -s /w$M` at end (sanity: 4 GiB).
- Throughput: elapsed time of the 16 dd's.
- Gateway's own counters: `curl http://localhost:50079/jmx?qry=Hadoop:service=Nfs3,name=Nfs3Metrics` (`BytesWritten`, write latency) for sanity.
- Not observable directly: `pendingWrites` byte count (no metric); heap is the proxy.

**B3e. Procedure.**
1. Build and unpack (B3a); format NN: `bin/hdfs namenode -format`; `sbin/start-dfs.sh`; `hdfs dfs -mkdir -p /w1 /w4 /w16 /wC /wF1 && hdfs dfs -chmod 777 /`.
2. Stop any system `rpcbind`/`nfs` services only if they are this run's own; otherwise use the system rpcbind as the docs allow (`HdfsNfsGateway.md:227`). Start: `sudo bin/hdfs --daemon start portmap`; `bin/hdfs --daemon start nfs3`; `sudo mount ...` (B3c). Check `rpcinfo -p localhost` shows mountd/nfs.
3. For each jar (M = 1, 4, 16, control C = 4), 3 repetitions: swap jar per B3b; start the sampler; run 16 dd's in parallel into `/mnt/wX/`, `wait`; stop sampler; record; `hdfs dfs -rm -r -skipTrash /wX/*`.
4. Positive control: M = 4 jar, F = 1 dd of 4 GiB into `/wF1`.
5. Teardown (B4).

**B3f. Predictions.**
- Max concurrent `executeWriteBack` threads = 1 for M = 1, 4, 16; = up to 4 for the C = 4 control (≥ 2 at some sample).
- NMT Thread count and committed stack: equal across M = 1/4/16 (± a few unrelated threads); control C = 4 up to +3 threads.
- Peak used heap and VmRSS: no monotone trend with M; medians for M = 1 and M = 16 within ±15 % of M = 4.
- `nfs-dump` usage: 0 or similar small value across all M (dd writes sequentially).
- Positive control F = 16 vs F = 1 (M = 4): peak used heap is higher with F = 16 (more files' pending writes and DFSClient streams), demonstrating heap sensitivity to buffered write load.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Max concurrent write-backs = 1 and heap/RSS/NMT flat across M, while C = 4 shows > 1 concurrent write-backs and F = 16 vs F = 1 moves heap | Claim confirmed |
| Max concurrent write-backs grows with M | Claim refuted (pool can grow past core); revisit A3 |
| Heap or RSS changes monotonically with M beyond ±15 % and write-back concurrency > 1 | Claim refuted: constant influences memory |
| Heap flat across M but F = 16 vs F = 1 also flat | Not confirmed: positive control did not move; instrument or workload too weak (raise F or file size, lower `-Xmx` to make GC show used heap) |
| C = 4 control also shows 1 concurrent write-back | Not confirmed: jar swap not effective (check `ps -ef` classpath and jar checksum) or workload not concurrent enough |

**B3h. Controls.** Jar checksum (`sha256sum`) logged per run to prove which constant is loaded. Same workload, same mount options, fresh HDFS directory, 3 repetitions. The C = 4 jar proves the thread instrument can see >1 write-back thread; F = 1 vs 16 proves heap responds to write load. Gateway restarted per run so heap starts from the same baseline.

**B4. Risks and cleanup.**
- Disk: 4 GiB per run in `/mydata/<run>/dn`, deleted between runs; dump dir on local disk; nothing on shared storage; check `df -h /mydata` before each run.
- Ports: portmap 111 (root), mountd 4242, nfs 2049, NN 9000/9870, DN 9864/9866/9867, nfs3 HTTP 50079. If a system `rpcbind` or kernel `nfsd` already holds 111/2049, do not stop a service you did not start; use the system rpcbind mode or a different host.
- Unit tier: MiniDFSCluster uses `target/test/data` in the local copy; `mvn clean` afterwards; ephemeral NFS ports (`=0`) avoid clashes.
- Cleanup: `sudo umount /mydata/<run>/mnt` (`umount -f -l` if hung), `bin/hdfs --daemon stop nfs3`, `sudo bin/hdfs --daemon stop portmap`, `sbin/stop-dfs.sh`; `jps` must show no NameNode/DataNode/Nfs3/Portmap; `sudo jps` for the root-run portmap; `mount | grep nfs` must show nothing from this run; `rm -rf /mydata/<run>/{dn,nn,tmp,nfs-dump}`.

## C. Sources read

- ~/ablation-codeql/kit/playbook-autonomous.md
- ~/ablation-codeql/kit/_TEMPLATE-autonomous.md
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java (lines 59-60, 90-130, 205-222)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java (lines 70-135, 165-260 grep, 255-330, 525-700, 960-1060, 1130-1180, 1284-1300)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java (lines 198-212, 250-258, 834-846)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java (lines 140-160)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteCtx.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java (grep)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java (lines 29-48)
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestWrites.java (lines 565-645, grep)
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (lines 2278-2292)
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md (grep)
- hadoop-project/pom.xml (grep argLine)
- grep for `MAXIMUM_THREADS_PER_VOLUME`/`CORE_THREADS_PER_VOLUME` across the tree (AsyncDiskService.java, RamDiskAsyncLazyPersistService.java, FsDatasetAsyncDiskService.java)
- https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadPoolExecutor.html

## D. Stage-4 feedback

none yet
