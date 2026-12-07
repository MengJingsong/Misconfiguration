# hbase.ipc.server.max.callqueue.length — verification solution  <!-- file: cases/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`FifoRpcScheduler.java:49`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L49) (the assignment `maxQueueLength = conf.getInt(...)` in the constructor; it is not an if statement). The check that enforces that value is [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103) `if (maxQueueLength > 0 && queued >= maxQueueLength)` in `executeRpcCall`. That method is the `[function]` in the file name. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the key caps how many dispatched calls (queued plus running) a FifoRpcScheduler holds. Each of those calls keeps its whole request buffer (the serialized request plus its cell block) until it finishes, so the request bytes held by the scheduler are at most `maxQueueLength x per-request size`, and with a fixed request size they follow the key linearly. It is a count cap, not a byte cap, so the bytes per call are bounded only by `hbase.ipc.max.request.size` and the separate byte cap `hbase.ipc.server.max.callqueue.size`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.ipc.server.max.callqueue.length`.
- **Kind:** configuration key.
- **Declared at:** `RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH`, [`RpcScheduler.java:32-33`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java#L32-L33).
- **`hbase-default.xml`:** no entry (checked: `grep callqueue hbase-common/src/main/resources/hbase-default.xml` lists only `handler.factor`, `read.ratio` and `scan.ratio`), so only the Java default applies.
- **Unit:** number of calls.
- **Default:** for FifoRpcScheduler it is `handlerCount * RpcServer.DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER` (FifoRpcScheduler.java:49-50).
  - `DEFAULT_MAX_CALLQUEUE_LENGTH_PER_HANDLER = 10` (RpcServer.java:114).
  - `handlerCount` comes from `hbase.regionserver.handler.count` (HConstants.java:1153-1154, default 30; hbase-default.xml:199-200 also says 30), read in `FifoRpcSchedulerFactory.create` (FifoRpcSchedulerFactory.java:37-39).
  - Default length is therefore 300.
  - For `MasterFifoRpcScheduler`: `callHandlerCount = total - rsReportHandlerCount`, and by default `rsReportHandlerCount = total/2` (MasterFifoRpcSchedulerFactory.java:37-42). The same key also sets the length of its second, RS-report queue (MasterFifoRpcScheduler.java:62-63). When the key is set explicitly, both queues use the same value.
- **How it is set:** `hbase-site.xml` on the server process.
- **Restart needed:** yes. The value is read once, in the constructor (line 49), and sizes the `ArrayBlockingQueue` in `start()` (line 63). FifoRpcScheduler does not implement `ConfigurationObserver`, so `RpcServer.onConfigurationChange` (RpcServer.java:321-325) does not pass it a new value, and `update_config` has no effect on it.
- **Who reads it:** the RPC server of a RegionServer whose `hbase.region.server.rpc.scheduler.factory.class` is `org.apache.hadoop.hbase.regionserver.FifoRpcSchedulerFactory`. That is not the default; the default is `SimpleRpcSchedulerFactory` (RSRpcServices.java:298-299, 1339-1342). It is also read by an HMaster configured with `hbase.master.rpc.scheduler.factory.class` set to `FifoRpcSchedulerFactory` or `MasterFifoRpcSchedulerFactory` (MasterRpcServices.java:429-435; when that key is unset, the master falls back to the RS key).
- **Other readers of the same key:** `SimpleRpcScheduler` (SimpleRpcScheduler.java:70) and `RpcExecutor` (RpcExecutor.java:163-166, 451). They are outside this case but still read it, which matters for the master in B3.

**A2. What it caps.**
- **Quantity compared:** the scheduler's `AtomicInteger queueSize` (FifoRpcScheduler.java:44). It is incremented when a call is dispatched (line 102) and decremented only after the call has run (line 113). So it counts calls that are **queued plus executing**.
- **Resource:** RegionServer (or HMaster) memory held by those calls, on heap or off heap depending on the RPC server's buffer allocator. Each dispatched `CallRunner` holds a `ServerCall`, which holds:
  - the parsed request `param`;
  - a `cellScanner` over the request buffer (ServerRpcConnection.java:592-654);
  - the request buffer itself, released only through `callCleanup` / `ServerCall.cleanup()` when the call is done (ServerCall.java:161-190, CallRunner.java:156).
- **Bound:** request bytes pinned by this scheduler ≤ `maxQueueLength x max request size`. The maximum request size is `hbase.ipc.max.request.size`, 256 MiB by default (RpcServer.java:181, 196).

**A3. Mechanism.**
1. A frame is read and parsed in `ServerRpcConnection.processRequest`.
2. The byte cap is checked first: `totalRequestSize + callQueueSizeInBytes > maxQueueSizeInBytes` (ServerRpcConnection.java:581-591; key `hbase.ipc.server.max.callqueue.size`, default 1 GiB, RpcServer.java:152-153, 285-286). If it fails, the call is rejected with `CallQueueTooBigException`.
3. A `ServerCall` is created and wrapped in `new CallRunner(...)`. The constructor adds the call size to `callQueueSizeInBytes` (CallRunner.java:63-70).
4. `scheduler.dispatch(...)` is called (ServerRpcConnection.java:652). For FifoRpcScheduler this goes to `executeRpcCall(executor, queueSize, task)` (FifoRpcScheduler.java:95-97).
5. `int queued = queueSize.getAndIncrement();` (line 102). Then the check: [`FifoRpcScheduler.java:103`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java#L103) `if (maxQueueLength > 0 && queued >= maxQueueLength)`.
   - **Limit reached:** `queueSize` is decremented and the method returns `false` (lines 104-105). `processRequest` then:
     - subtracts the call size from `callQueueSizeInBytes`;
     - records metric `exceptions.callQueueTooBig`;
     - answers the client with `CallQueueTooBigException` "Call queue is full on …, too many items queued ?" (ServerRpcConnection.java:656-663).
     - `sendResponseIfReady` → `done()` → `cleanup()` releases the request buffer.
     - The client retries after `hbase.client.pause.server.overloaded` (ConnectionConfiguration.java:64-74).
   - **Under the limit:** the call goes to `executor.execute(...)` (line 108). The executor is a `ThreadPoolExecutor(handlerCount, handlerCount, …, new ArrayBlockingQueue<>(maxQueueLength), …, CallerRunsPolicy)` (lines 62-66). When the call has run, the wrapper decrements `queueSize` (line 113).
6. **No overshoot.** `getAndIncrement` is atomic, so at most `maxQueueLength` calls are ever counted at once, and the `ArrayBlockingQueue` (capacity `maxQueueLength`) never holds more than that. `CallerRunsPolicy` cannot fire in practice.

Paths that bypass the check or behave oddly:
- **`maxQueueLength <= 0`:** the `maxQueueLength > 0` guard suggests ≤ 0 means "no limit", but `new ArrayBlockingQueue<>(0)` throws `IllegalArgumentException` in `start()` (line 63), which is called from `NettyRpcServer.start` (NettyRpcServer.java:342) or `SimpleRpcServer.start` (SimpleRpcServer.java:431). So there is no unbounded mode: the RPC server fails to start.
- **Undershoot, not overshoot:** the decrement at line 113 is not in a `finally`. If `task.run()` throws an `Error` (CallRunner rethrows `OutOfMemoryError` when the error handler does not handle it, CallRunner.java:162-172), the counter is never decremented, and the scheduler's capacity shrinks for good.
- **Count only:** the cap does not look at bytes. 300 calls (the default) of 256 MiB each would be 75 GiB. In practice the byte cap (1 GiB by default) binds first for large requests, and the length cap binds first for small ones.

**A4. Other consumers.** The same memory, outside this key's control:
- the request being read by a connection reader, before dispatch: one partial frame per connection. NettyRpcFrameDecoder cumulation buffers may retain more than one frame through `readRetainedSlice` (NettyRpcFrameDecoder.java:99-101);
- responses waiting to be written (cell blocks of Get/Scan results);
- memstore (`hbase.regionserver.global.memstore.size`) and block cache;
- scanner state;
- the pooled ByteBuffAllocator (`hbase.server.allocator.*`) and Netty's pooled allocator (`hbase.netty.rpcserver.allocator`), which keep released buffers as pool capacity;
- the WAL's references to request cells (`ServerCall.retainByWAL`, ServerCall.java:192-205), which can keep a buffer alive after the call has left the scheduler.

The byte cap `hbase.ipc.server.max.callqueue.size` bounds the same calls by size. `SimpleRpcScheduler`/`RpcExecutor`, the default scheduler, enforce the same key with their own code (not this case).

**A5. Evidence beyond the source.** In-tree tests:
- `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoRpcScheduler.java`: dispatches 30 calls to a 1-handler FifoRpcScheduler and checks queued + executed = accepted.
- `TestSimpleRpcScheduler.java:310, 552` and `TestFastFail.java:288-302`: set the key for the other scheduler.

No external documents were relied on.

## B. Verification solution

**B1. Claim under test.**
- With a FifoRpcScheduler in use, the number of calls the scheduler holds (queued + running) never exceeds `hbase.ipc.server.max.callqueue.length` (= L).
- Calls beyond L are rejected with `CallQueueTooBigException`, and their buffers are freed.
- So, with equal-sized requests of S bytes and more concurrent requests than L, the request memory held by the server grows ≈ L x S, follows L linearly, and does not follow the offered concurrency.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven ≥ 3.5, Linux.
- Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ $WORK/src/` where `WORK` is a local-disk directory, e.g. `/mydata/hbase-s4/o44`. Never build in the shared copy.
- Build: `cd $WORK/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: `$WORK/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoQueueLengthHeap.java`. It is in the same package as FifoRpcScheduler so it can use the package-private `CallRunner` constructor and the protected `queueSize` field.
- JVM: surefire's default `-Xmx2200m` (pom.xml:728, 739) is enough. Leave GC at the default.

**B2b. Knobs.** `conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, L)` on a fresh `Configuration` for each case. Handler count H = 2, passed to `new FifoRpcScheduler(conf, 2)`. Values of L:

| Case | Value | Why |
|---|---|---|
| `L=1` | 1 | below H |
| `L=10` | 10 | |
| `L=50` | 50 | |
| `L=200` | 200 | |
| `default` | key unset → H x 10 = 20 | checks how the default is derived |
| `control` | `L=1000` | above the offered load N, so the cap does not bind |
| `L=0` | 0 | edge: start must fail |

**B2c. Workload.** The test does this for each case:
- Block every handler on a `CountDownLatch gate`.
- Make N = 400 dispatch attempts. Each task is an anonymous subclass of `CallRunner`, built with `new CallRunner(null, null)` (the null server skips `addCallSize`, CallRunner.java:68). Each holds a field `final byte[] payload = new byte[1 << 20]` (S = 1 MiB) and overrides `run()` to `gate.await()`.
- The test keeps no references to the tasks, so a rejected task becomes garbage at once.
- Arithmetic: offered 400 > every L except the control. Accepted = min(L, 400), so the payload held = min(L, 400) MiB: at most 200 MiB for the capped cases and 400 MiB for the control, well within 2200m.

**B2d. Observables and instruments.** Per case:
- `accepted` / `rejected`: count of `dispatch` return values.
- `scheduler.queueSize.get()`: the operand at line 102-103.
- `scheduler.getGeneralQueueLength()`: executor queue length.
- `scheduler.getActiveRpcHandlerCount()`.
- Heap used after GC. Helper `usedAfterGc()`: three rounds of `System.gc(); Thread.sleep(200)`, then `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`. Taken at baseline (before dispatching), at hold (after all 400 attempts), and at release (after `gate.countDown()` and once `queueSize` is 0).

Not observable directly: the exact retained size of each mock task (each holds 1 MiB + ~100 B), and GC accuracy (±a few MiB).

**B2e. Procedure.**
1. Write the test (JUnit 5, as `TestFifoRpcScheduler` is; tags `RPCTests`, `SmallTests`). The core of one case:
   ```java
   FifoRpcScheduler s = new FifoRpcScheduler(conf, 2);
   s.init(() -> InetSocketAddress.createUnresolved("127.0.0.1", 1000)); // or the CONTEXT object as in TestFifoRpcScheduler
   s.start();
   CountDownLatch gate = new CountDownLatch(1);
   long base = usedAfterGc();
   int acc = 0;
   for (int i = 0; i < 400; i++) {
     CallRunner t = new CallRunner(null, null) {
       final byte[] payload = new byte[1 << 20];
       @Override public void run() {
         try { gate.await(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
       }
     };
     if (s.dispatch(t)) acc++;
   }
   Thread.sleep(500); // let the 2 handlers pick up their first tasks
   long hold = usedAfterGc();
   LOG.info("L={} acc={} rej={} queueSize={} execQueue={} active={} heldMiB={}", L, acc, 400 - acc,
     s.queueSize.get(), s.getGeneralQueueLength(), s.getActiveRpcHandlerCount(), (hold - base) >> 20);
   gate.countDown();
   while (s.queueSize.get() > 0) Thread.sleep(50);
   long rel = usedAfterGc();
   LOG.info("L={} releasedMiB={}", L, (rel - base) >> 20);
   s.stop();
   ```
   `RpcScheduler.Context` is an abstract class, so use the anonymous-class form from `TestFifoRpcScheduler` instead of the lambda shown. Add assertions: `assertEquals(Math.min(L, 400), acc)` and `assertTrue(s.queueSize.get() <= L)`.
2. For `L=0`, assert that `s.start()` throws `IllegalArgumentException`.
3. Run it: `cd $WORK/src && mvn -pl hbase-server test -Dtest=TestFifoQueueLengthHeap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`.
4. Read the results from `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.ipc.TestFifoQueueLengthHeap-output.txt`.

**B2f. Predictions.**

| Case | accepted | rejected | queueSize | execQueue | active | held MiB (hold − base) | released MiB |
|---|---|---|---|---|---|---|---|
| L=1 | 1 | 399 | 1 | 0 | 1 | 1 ± 3 | ≈ 0 ± 3 |
| L=10 | 10 | 390 | 10 | 8 | 2 | 10 ± 3 | ≈ 0 |
| default (20) | 20 | 380 | 20 | 18 | 2 | 20 ± 3 | ≈ 0 |
| L=50 | 50 | 350 | 50 | 48 | 2 | 50 ± 4 | ≈ 0 |
| L=200 | 200 | 200 | 200 | 198 | 2 | 200 ± 6 | ≈ 0 |
| control L=1000 | 400 | 0 | 400 | 398 | 2 | 400 ± 8 | ≈ 0 |
| L=0 | `start()` throws `IllegalArgumentException` | | | | | | |

Held MiB ≈ accepted x 1 MiB, with a slope of 1.00 ± 0.05 MiB per accepted call.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| accepted = min(L,400), queueSize ≤ L, held ≈ L MiB for each capped L, control at ≈ 400 MiB | Claim confirmed at the mechanism level: the cap bounds held calls, and so the memory they pin |
| accepted > L, or queueSize > L at any point | Claim wrong: the check overshoots |
| held MiB about the same for all L (≈ 400) while accepted = L | Rejected tasks are retained somewhere else. The memory claim is wrong, or the test leaks references (check that the test keeps none) |
| held does not return to ≈ 0 after release | Something in the scheduler retains calls after completion. Report it as a separate finding |
| control does not reach ≈ 400 MiB | Instrument is broken (GC measurement); no conclusion |
| L=0 starts normally and accepts all 400 | A3's reading of `ArrayBlockingQueue(0)` is wrong; the unbounded mode exists |

**B2h. Controls.**
- The control (L=1000 > N) shows that the same workload and instrument see 400 MiB when the cap does not bind.
- `release` shows that held memory belongs to the queued calls.
- `default` checks the derived default.
- Blocking handlers on a latch removes any timing dependence on handler speed.

### B3. Cluster tier

**B3a. Environment and build.**
- **Hosts and resources:** one Linux host with ≥ 8 GB free RAM, ≥ 10 GB free local disk under `$WORK` (e.g. `/mydata/hbase-s4/o44`), and JDK 8 (or 11) and Maven 3.5+.
- **Daemons** (pseudo-distributed, local filesystem): HBase-managed ZooKeeper (`HQuorumPeer`), one `HMaster`, one `HRegionServer` (the RS is the process under test), and one client JVM (`QueueFiller`).
- **Build:**
  ```
  rsync -a ~/hbase-2.6.7/ $WORK/src/
  cd $WORK/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p $WORK/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK/dist
  export HBASE_HOME=$WORK/dist/hbase-2.6.7
  ```
- **`$HBASE_HOME/conf/hbase-env.sh`** (append):
  ```
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$WORK/logs
  export HBASE_PID_DIR=$WORK/pids
  export HBASE_DISABLE_HADOOP_CLASSPATH_LOOKUP=true
  export HBASE_HEAPSIZE=1g
  export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseParallelGC"
  ```
  Write the literal path for `$WORK`. ParallelGC avoids G1 humongous-region rounding of 4 MiB arrays.
- **`$HBASE_HOME/conf/hbase-site.xml`** (all properties inside `<configuration>`):
  - Data and log locations on local disk:
    - `hbase.cluster.distributed` = `true`
    - `hbase.rootdir` = `file://$WORK/data/hbase`
    - `hbase.wal.dir` = `file://$WORK/data/wal`
    - `hbase.tmp.dir` = `$WORK/data/tmp`
    - `hbase.zookeeper.property.dataDir` = `$WORK/data/zk`
    - `hbase.zookeeper.quorum` = `localhost`
    - `hbase.unsafe.stream.capability.enforce` = `false`
  - Scheduler under test:
    - `hbase.region.server.rpc.scheduler.factory.class` = `org.apache.hadoop.hbase.regionserver.FifoRpcSchedulerFactory`
    - `hbase.master.rpc.scheduler.factory.class` = `org.apache.hadoop.hbase.regionserver.SimpleRpcSchedulerFactory` (keeps the master on its default scheduler)
    - `hbase.regionserver.handler.count` = `4` (H)
    - `hbase.ipc.server.max.callqueue.length` = L (per run; omitted in run D)
  - Byte cap kept out of the way: `hbase.ipc.server.max.callqueue.size` = `4294967296` (4 GiB; run C2 lowers it).
  - Exact, unpooled, on-heap request buffers (so held request bytes are heap `byte[]`):
    - `hbase.rpc.server.impl` = `org.apache.hadoop.hbase.ipc.SimpleRpcServer`. It allocates one buffer of exactly the frame length per request, SimpleServerRpcConnection.java:359, 377-380.
    - `hbase.server.allocator.pool.enabled` = `false`. With it, `ByteBuffAllocator.allocate` → `ByteBuffer.allocate(size)` on heap, ByteBuffAllocator.java:306-312.

  The master's SimpleRpcScheduler also reads `hbase.ipc.server.max.callqueue.length` (SimpleRpcScheduler.java:70). The master carries no table traffic during the run, so its queue stays nearly empty.
- **Workload helpers**, compiled against the distribution (`CP=$($HBASE_HOME/bin/hbase classpath)`) into `$WORK/tools`:
  - `SleepBypassObserver.java`, a `RegionCoprocessor, RegionObserver` whose `prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put put, org.apache.hadoop.hbase.wal.WALEdit edit)` does `Thread.sleep(500); c.bypass();`. `prePut` is bypassable (RegionCoprocessorHost.java:942-952). The sleep makes each handler hold a call for 500 ms. The bypass keeps the cell out of memstore and WAL, so memstore does not grow.
  - `QueueFiller.java`, with two modes:
    - `create <table>`: `Admin.createTable(TableDescriptorBuilder.newBuilder(tn).setColumnFamily(ColumnFamilyDescriptorBuilder.of("f")).setCoprocessor("SleepBypassObserver").build())`.
    - `load <table> <threads T> <valueBytes S> <seconds D>`: one shared `Connection`; each of T threads loops `table.put(new Put(row).addColumn(f, q, value))` with a shared `byte[S]` value until D seconds have passed. It counts successes and `IOException`s and prints totals every 5 s and at the end.
  - Build steps:
    ```
    mkdir -p $WORK/tools && cd $WORK/tools
    javac -cp "$CP" SleepBypassObserver.java QueueFiller.java
    jar cf sleepcp.jar SleepBypassObserver.class
    cp sleepcp.jar $HBASE_HOME/lib/
    ```
    The coprocessor is loaded from the RS classpath, so it needs no jar path in the table attribute.
- **Client configuration** in `$WORK/client-conf/hbase-site.xml`:
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.rpc.timeout=120000`
  - `hbase.client.operation.timeout=600000`
  - `hbase.client.retries.number=100`
  - `hbase.client.pause.server.overloaded=50`
  - Client JVM: `-Xmx2g -XX:MaxDirectMemorySize=2g`.

**B3b. Knobs.** Set `hbase.ipc.server.max.callqueue.length` in `hbase-site.xml` and restart HBase for every run (`stop-hbase.sh; start-hbase.sh`; the key is read only at construction, A1). The value of L for each run:

| Run | L | Why |
|---|---|---|
| A | 16 | |
| B | 48 | |
| C | 96 | |
| D | key removed → H x 10 = 40 | checks the derived default |
| C1 (control: cap not binding) | 1000 | above the offered concurrency T = 128 |
| C2 (positive control: known byte cap binds) | 1000, with `hbase.ipc.server.max.callqueue.size=134217728` (128 MiB) | |

A, B and C span about 6x, all below T.

**B3c. Workload.**
- `QueueFiller load o44 128 4194304 120`: T = 128 synchronous writers, S = 4 MiB values, 120 s per run.
- Service rate: H / 0.5 s = 8 calls/s.
- Offered concurrency: 128 outstanding requests. That is more than any capped L, so the queue stays at L and the surplus is rejected and retried.
- Held request bytes: L x (S + ~200 B header/cell overhead).

| Run | Held request bytes |
|---|---|
| A (L=16) | 64 MiB |
| B (L=48) | 192 MiB |
| C (L=96) | 384 MiB |
| D (L=40) | 160 MiB |
| C1 (≈128 held, limited by T) | 512 MiB |

- All of these are below the 4 GiB byte cap and fit in a 3 GiB heap.
- Longest wait in the queue: (96 − 4)/8 ≈ 11.5 s, below the 120 s RPC timeout, so calls do not expire.
- Each request is about 4 MiB: below `hbase.ipc.max.request.size` (256 MiB) and the client's `hbase.client.keyvalue.maxsize` (10 MiB default).

**B3d. Observables and instruments.** Sample every 15 s from t = 30 s to t = 105 s of each run (6 samples); also take an idle baseline before the load and one 30 s after it ends.
- **Operand-side counts and bytes** (RS JMX):
  - Query: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`.
  - Fields: `numCallsInGeneralQueue` (= executor queue, `getGeneralQueueLength`), `numActiveHandler` (= executor active count), `queueSize` (= `callQueueSizeInBytes`, MetricsHBaseServerWrapperImpl.java:42), `exceptions.callQueueTooBig`.
  - Held calls = `numCallsInGeneralQueue + numActiveHandler`.
- **Actual resource:** live heap `byte[]` bytes in the RS. `RSPID=$(jps | awk '/HRegionServer/{print $1}')`, then `jcmd $RSPID GC.class_histogram | awk '$4=="[B"{print $3}'`. This forces a full GC, so it shows live bytes only. Δ[B = sample − idle baseline. As a cross-check: `jstat -gc $RSPID` (OU after the histogram GC) and `grep VmRSS /proc/$RSPID/status`.
- **Throughput:** QueueFiller's printed success count per 5 s; ≈ 40 per 5 s is expected.
- **Not directly observable:** which `byte[]` belongs to which call. The idle baseline and the release sample attribute the delta. RSS will not fall after release, because the JVM keeps its heap.

**B3e. Procedure.**
1. Check the ports first: `ss -ltn | egrep ':(2181|16000|16010|16020|16030)\b'` should print nothing.
2. `mkdir -p $WORK/{data,logs,pids}`.
3. Set L for run A; `$HBASE_HOME/bin/start-hbase.sh`.
4. Wait until `echo status | $HBASE_HOME/bin/hbase shell -n` reports 1 live server.
5. Check the RS log for `Using FifoRpcScheduler as user call queue; handlerCount=4; maxQueueLength=16` (FifoRpcScheduler.java:60-61).
6. First run only: `HBASE_CONF_DIR=$WORK/client-conf java -cp "$WORK/tools:$CP" QueueFiller create o44`.
7. Confirm the region is on the RS and the coprocessor loaded: `describe 'o44'` shows `coprocessor$1`, and the RS log has no coprocessor load error. (`hbase.coprocessor.abortonerror` would abort the RS on a missing class.)
8. Wait 60 s. Take 2 idle baselines (JMX + histogram), 15 s apart.
9. Start the load in the background: `HBASE_CONF_DIR=$WORK/client-conf java -Xmx2g -XX:MaxDirectMemorySize=2g -cp "$WORK/tools:$CP" QueueFiller load o44 128 4194304 120 > $WORK/run-A.client.log 2>&1 &`.
10. Sample per B3d from t = 30 s to t = 105 s; append everything to `$WORK/run-A.samples`.
11. After the client exits, wait 30 s and take a release sample.
12. `$HBASE_HOME/bin/stop-hbase.sh`; check that `jps` shows none of `HMaster`, `HRegionServer`, `HQuorumPeer`.
13. Repeat steps 3-12 (without step 6) for B, C, D, C1 and C2, changing only the keys in B3b. For C2, the RS log and client exceptions should mention "is hbase.ipc.server.max.callqueue.size too small?".

**B3f. Predictions** (S' = 4 MiB + ~200 B; samples taken in steady state):

| Run | held calls (queue + active) | `numCallsInGeneralQueue` | JMX `queueSize` | Δ[B live | `callQueueTooBig` | puts/s |
|---|---|---|---|---|---|---|
| A, L=16 | 16 | 12 | ≈ 16 x S' = 64 MiB | 64–76 MiB | grows steadily (> 0) | ≈ 8 |
| D, default 40 | 40 | 36 | ≈ 160 MiB | 160–172 MiB | > 0 | ≈ 8 |
| B, L=48 | 48 | 44 | ≈ 192 MiB | 192–204 MiB | > 0 | ≈ 8 |
| C, L=96 | 96 | 92 | ≈ 384 MiB | 384–396 MiB | > 0 | ≈ 8 |
| C1, L=1000 | ≈ 128 (= T) | ≈ 124 | ≈ 512 MiB | 512–524 MiB | ≈ 0 | ≈ 8 |
| C2, L=1000, byte cap 128 MiB | ≤ 32 | ≤ 28 | ≤ 128 MiB | ≤ 140 MiB | > 0 (byte-cap message) | ≈ 8 |

- The Δ upper margin allows one request being read (the reader allocates the full frame buffer up front) plus about 8 MiB of GC noise.
- Relation: Δ[B grows with L with a slope of S' ± 5% per call (A→B→C), and is independent of T while L < T.
- After release: Δ[B ≈ 0 ± 16 MiB in every run.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| held calls = L in A–D (never > L), Δ[B ≈ L x 4 MiB with the slope as predicted, C1 ≈ 512 MiB, release ≈ 0 | Claim confirmed: the key caps the RS memory pinned by queued calls |
| held calls > L at any sample | Claim wrong: the cap overshoots |
| Δ[B in A, B and C all ≈ the C1 value (≈ 512 MiB), although held calls = L | Claim wrong for the real resource: rejected requests' bytes stay alive (e.g. held by the reader or by retained buffers) |
| Δ[B grows with L but with a slope ≫ S' (e.g. > 1.5 S') | Cap binds, but per-call memory is larger than the request. Report the slope; the bound is L x slope, not L x S |
| `callQueueTooBig` = 0 and held < L in A–C | Limit never reached (client not saturating). Raise T or the sleep; no conclusion |
| C1 does not exceed C, or C2 does not stay ≤ 128 MiB | Positive control failed: instrument or workload broken, no conclusion |
| RS fails to start or the log shows `SimpleRpcScheduler` | Configuration not applied; redo the run |

**B3h. Controls.**
- **C1** (cap not binding) shows that the same workload pushes memory above every capped run, limited only by T.
- **C2** (a known byte cap binds) shows that the instruments track a cap that is known to work.
- **Release samples** attribute the delta to in-flight calls.
- **Bypass in `prePut`** removes memstore/WAL growth.
- **SimpleRpcServer with the pool disabled** removes Netty and ByteBuffAllocator pool retention: one exact heap buffer per request.
- **Constant throughput** (≈ 8/s) across runs shows that the handlers, not the client, set the pace.
- **The log line** confirms that FifoRpcScheduler and the value of L are in effect.
- **Optional extra run:** repeat C with the default `NettyRpcServer` (remove `hbase.rpc.server.impl`) and `hbase.netty.rpcserver.allocator=heap`. Expect held calls = 96 again, but Δ[B may exceed L x S' because Netty retains cumulation buffers (A4). That run is about the RPC server, not this key.

**B4. Risks and cleanup.**
- **Shared source and disk:**
  - Never build in `~/hbase-2.6.7`; everything is under `$WORK` on local disk.
  - Disk use: source + Maven build ≈ 3-4 GB (`~/.m2` adds about 2 GB if it is cold). HBase data stays small (puts are bypassed). Logs < 100 MB.
- **Memory:**
  - Unit tier: up to 400 MiB inside a 2.2 GB surefire JVM.
  - Cluster tier: RS 3 GB + master 1 GB + ZooKeeper 1 GB (`HBASE_HEAPSIZE`) + client 2 GB ≈ 7 GB.
- **Ports:** 2181, 16000, 16010, 16020, 16030. If any is in use, do not run; or move all of them in `hbase-site.xml` (`hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`) and use the new info port in the JMX URLs.
- **Leftover processes:**
  - After every run: `$HBASE_HOME/bin/stop-hbase.sh` (stops the master, the RS and the HBase-managed ZooKeeper).
  - If anything is left: `$HBASE_HOME/bin/hbase-daemon.sh stop regionserver|master|zookeeper`, then `kill <pid>` for anything still in `jps` (`HMaster`, `HRegionServer`, `HQuorumPeer`, `QueueFiller`, `surefire*`).
  - Finish with `jps` showing none of them.
- **Cleanup:** `rm -rf $WORK/data $WORK/pids`. Keep `$WORK/logs` and `$WORK/run-*` for the results, and remove `$WORK/src` and `$WORK/dist` when stage 4 is done.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/FifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MasterFifoRpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/HeapByteBufAllocator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcServer.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleRpcScheduler.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcExecutor.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FifoRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MasterFifoRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SimpleRpcSchedulerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (lines 298-303, 1330-1350)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (lines 425-436)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionCoprocessorHost.java (prePut)
- hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/resources/hbase-default.xml (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceFactory.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/metrics/ExceptionTrackingSource.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestFifoRpcScheduler.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestSimpleRpcScheduler.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/client/TestFastFail.java (grep)
- conf/hbase-site.xml, conf/hbase-env.sh, bin/hbase (grep)
- pom.xml (surefire Xmx/argLine, grep)

## D. Stage-4 feedback

none yet
