I found 25 configuration keys, in 17 groups, that can drive a process out of memory. The tree is three HBase modules (117 Java files) with no XML or properties defaults files, so every key and default below comes from the Java code. The defaults are reasonable; the risk is values set too high, too low, or to 0 or negative. The most dangerous:

- **`hbase.procedure.cleaner.evict.batch.size`**: a huge value fails an allocation on every cleaner run. Worse, 0 or a negative value silently stops eviction, so finished procedures pile up until OOM.
- **Thread counts**: the remote dispatcher pool (default 128 threads), the stuck-worker monitor (can grow the procedure executor to 10× its core thread count), and `hbase.http.max.threads`.

## hbase-procedure

1. **`hbase.procedure.cleaner.evict.batch.size`** = 32, used at `hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/CompletedProcedureCleaner.java:95` (read `:93`)
   - Each run does `new long[batchSize]`, so a huge value fails that allocation every time.
   - A negative value throws at `:95` and 0 throws at `:117`. Both happen before `it.remove()` at `:127`, so nothing is ever evicted.
2. **`hbase.procedure.store.wal.sync.stats.count`** = 10, used at `hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/store/wal/WALProcedureStore.java:302`
   It goes straight into `new CircularFifoQueue<>(n)`. That class allocates an n-element array up front (library behaviour), so a huge value fails when the store starts.
3. **`hbase.procedure.remote.dispatcher.threadpool.size`** = 128, used at `hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/RemoteProcedureDispatcher.java:104` (read `:85`)
   This is the pool's maximum thread count. Set too high, thread stacks exhaust native memory ("unable to create native thread").
4. **`hbase.procedure.worker.stuck.threshold.msec`** = 10000, **`hbase.procedure.worker.add.stuck.percentage`** = 0.5, **`hbase.procedure.worker.monitor.interval.msec`** = 5000, used at `hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/ProcedureExecutor.java:2219` and `:2242` (read `:2252–2255`)
   When enough workers look stuck, the monitor adds one thread per run, up to `10 * numThreads` (hard-coded at `:632`). A low threshold or percentage, or a short interval, reaches that ceiling quickly.
5. **`hbase.procedure.worker.keep.alive.time.msec`** = 60000, used at `ProcedureExecutor.java:2173` and `:2132` (read `:737`)
   This is how long the extra threads from #4 live once idle. A very large value keeps the 10× pool alive indefinitely.
6. **`hbase.procedure.cleaner.evict.ttl`** = 900000 ms (15 min), used at `hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/CompletedProcedureRetainer.java:53`
   - Checked at `CompletedProcedureCleaner.java:114`; read at `CompletedProcedureCleaner.java:90` and `ProcedureExecutor.java:296`.
   - Finished procedures and their results stay in memory until this TTL expires, and the map has no size cap. Heap grows with throughput × TTL.
7. **`hbase.procedure.cleaner.acked.evict.ttl`** = 300000 ms (5 min), used at `CompletedProcedureRetainer.java:52` (read `CompletedProcedureCleaner.java:91`)
   The same retention, for results the client has already fetched. #6 still caps it.
8. **`hbase.procedure.cleaner.interval`** = 30000 ms, used at `CompletedProcedureCleaner.java:72`
   How often eviction runs. A huge value means #6 and #7 never take effect.
9. **`hbase.procedure.store.wal.warn.threshold`** = 10, used at `WALProcedureStore.java:1110` → `:1123` → `ProcedureExecutor.java:324`
   - It does more than log a warning. On every WAL roll while the WAL count is above it, one task is queued per still-active procedure in the oldest WAL.
   - That queue belongs to a single-thread executor with no size limit (`ProcedureExecutor.java:250`). A low value with many active procedures floods it.

Indirect, lower risk:

10. **`hbase.procedure.remote.dispatcher.max.queue.size`** = 32 and **`hbase.procedure.remote.dispatcher.delay.msec`** = 150, used at `RemoteProcedureDispatcher.java:404` and `:400` (read `:86–87`)
    Larger values let more pending operations sit in each target server's buffer. The number of in-flight procedures bounds this.
11. **`hbase.procedure.store.wal.roll.threshold`** = 32 MB and **`hbase.procedure.store.wal.periodic.roll.msec`** = 1 h (≤ 0 disables time-based rolls), used at `WALProcedureStore.java:1025` and `:975` (read `:295–296`)
    Old WAL files can only be dropped after a roll. Until then each one stays in the store's in-memory list with its own procedure tracker.

Related: the core worker count (feeds `:632`) and the WAL slot count (`WALProcedureStore.java:281`) are set by config read outside this tree. Each cached slot keeps its buffer up to a hard-coded 64 MB (`hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/util/ByteSlot.java:45`, `:53`).

## hbase-http

12. **`hbase.http.max.threads`** = 16, used at `hbase-http/src/main/java/org/apache/hadoop/hbase/http/HttpServer.java:640` (read `:636`)
    This sizes Jetty's worker pool; each thread costs a native stack plus request buffers. There is no upper bound, and ≤ 0 silently switches to Jetty's default of 200 (comment at `:637–638`).
13. **`hbase.ui.connection.idleTimeout`** = 30000 ms, used at `HttpServer.java:525`
    - Idle connections keep their buffers until this expires, so a large value lets idle or slow clients pile up. In Jetty, ≤ 0 means no timeout at all.
    - The hard-coded 64 KB header sizes (`:117`, `:468–470`) make each connection cost more.

Related, though not configuration: the `ASYNC_PROFILER_HOME` env var or `async.profiler.home` system property enables `/prof` (`hbase-http/src/main/java/org/apache/hadoop/hbase/http/ProfileServlet.java:357`, `:360`).
- Its `bufsize` request parameter (`:185`) is passed unchecked to async-profiler as `-b` (`:226`).
- By default the profiler targets the server's own JVM (`:142`), so a large `bufsize` allocates native memory inside the HBase process.

## hbase-zookeeper

14. **`zookeeper.multi.max.size`** = 1 MB, used at `hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/ZKUtil.java:999` and `:1022` (read `hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/RecoverableZooKeeper.java:122`)
    - It caps each `multi()` batch (e.g. recursive deletes), so a large value builds very large single requests.
    - The size estimate counts only path bytes (`ZKUtil.java:1037`), so operations that carry data can exceed the cap. On the server, ZooKeeper's `jute.maxbuffer` (outside this tree) limits it.
15. **`zookeeper.session.timeout`** (default in `HConstants`, outside this tree), used at `hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/HQuorumPeer.java:150`
    It becomes the HBase-managed ZooKeeper server's `maxSessionTimeout`. A huge value keeps dead sessions' ephemeral nodes and watches in server memory longer.
16. **`zookeeper.recovery.retry`** = 3, **`zookeeper.recovery.retry.intervalmill`** = 1000, **`zookeeper.recovery.retry.maxsleeptime`** = 60000, used at `RecoverableZooKeeper.java:132` (read `:119–121`)
    Retries run synchronously on the calling thread. During a ZooKeeper outage, large values leave many threads waiting, still holding their memory. The effect is indirect.
17. Test and local clusters only (`hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/MiniZooKeeperCluster.java`):
    - **`hbase.zookeeper.property.maxClientCnxns`** at `:241`: a per-client connection limit, where 0 means unlimited.
    - **`hbase.zookeeper.property.minSessionTimeout`** and **`hbase.zookeeper.property.maxSessionTimeout`** = -1 at `:231` and `:233`.

Related: `HQuorumPeer.java:66` passes every `hbase.zookeeper.property.*` setting to the embedded ZooKeeper server, where their memory effects happen. One hard-coded risk: ZooKeeper events are processed by a single-thread executor whose queue has no limit (`hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/ZKWatcher.java:100`), so a slow listener lets it grow indefinitely.

## Coverage
- **hbase-procedure:** that sub-agent fully read only 11 of its 59 files. I grepped the whole module for every way code reads configuration. Only 6 files read config at all, and the agent read every part of those files that does, so no keys were missed. The other 53 files have no config reads and weren't read line by line.
- **hbase-http:** the agent read all but five trivial files (an interface, an abstract class, three package-info files). A module-wide grep found no other numeric settings.
- **hbase-zookeeper:** all 23 files were read.
- **Checks:** I checked every file:line above against the source. Behaviour described inside Jetty, ZooKeeper, commons-collections or HBase's `Threads` utility comes from those libraries, not this tree.
- **Ruled out:** the other settings the tree reads don't control memory. These include auth, TLS and header settings, WAL retry and sync settings, procedure retry backoff, and the ZooKeeper dump timeout.