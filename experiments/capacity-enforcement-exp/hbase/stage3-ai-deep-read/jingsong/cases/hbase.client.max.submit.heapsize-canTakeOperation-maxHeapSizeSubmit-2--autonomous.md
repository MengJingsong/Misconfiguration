# hbase.client.max.submit.heapsize — verification solution  <!-- file: cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`SimpleRequestController.java:328`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L328), `if (heapSize >= maxHeapSizeSubmit)` in `SubmittedSizeChecker.canTakeOperation` (a nested class of `SimpleRequestController`) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`: the key caps the summed `Mutation.heapSize()` of the rows that one `AsyncProcess` submission takes from a `BufferedMutator`'s buffer. A submission can go over the cap by less than one row. Because `BufferedMutatorImpl` waits for each submission to finish before it starts the next, the in-flight Multi request bytes (the client's serialized request and the RegionServer's per-call request buffer) follow `min(cap, write buffer)`. The scope is narrow. `Table.put(List)`/`batch` (`SubmittedRows.ALL`), `HTableMultiplexer` and the async client skip the check, and the key does not cap the client's buffered heap overall. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.client.max.submit.heapsize`. It is a configuration key.
- Declared in `SimpleRequestController` as `HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE`: [`SimpleRequestController.java:80`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L80).
- Default: `DEFAULT_HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE = DEFAULT_HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE` = 4194304 bytes (4 MiB), at `SimpleRequestController.java:84-85` and `:66`.
- `hbase-default.xml`: there is **no** entry (checked by grep). The Java constant is the only default, so nothing can conflict with it.
- Unit: bytes of `Mutation.heapSize()`, i.e. HBase's estimate of the Java heap a mutation object occupies (`Mutation.java:443-465`, `KeyValue.heapSize` `:900-903` area). This is not the serialized size.
- Read by: `SimpleRequestController(Configuration)` at `SimpleRequestController.java:137-138`, via `checkAndGet(long)` (`:153-159`). That method throws `IllegalArgumentException` for a value ≤ 0.
- Who constructs the controller: `RequestControllerFactory.create(conf)` (`RequestControllerFactory.java:37-40`). `SimpleRequestController` is the default unless `hbase.client.request.controller.impl` names another class. The factory is called once per `AsyncProcess` constructor (`AsyncProcess.java:194`).
- Which process reads it: only the **client** (the application JVM, or a daemon acting as a client). No HBase daemon reads it for its own RPC server.
- How to set it: client-side `hbase-site.xml`, `-D` on a `Tool` command line (for example `hbase pe -D...`), or `Configuration.setLong` before the `Connection` is created. A `BufferedMutator` gets a fresh `AsyncProcess` (`BufferedMutatorImpl.java:151-156`), so a new value takes effect on the next `getBufferedMutator()`. No daemon restart is needed, and `update_config` does not apply.
- Related keys read in the same constructor, which bind the same submission:
  - `hbase.client.max.perrequest.heapsize`: per-server, default 4 MiB, `:60-66`.
  - `hbase.client.max.perrequest.rows`: per-server, default 2048, `:71-75`.
  - `hbase.client.max.total.tasks`, `hbase.client.max.perserver.tasks`, `hbase.client.max.perregion.tasks` (`:125-132`).
  - `hbase.client.write.buffer`: the `BufferedMutator` flush threshold, default 2097152, `ConnectionConfiguration.java:40-41`, `hbase-default.xml:497-505`.

**A2. What it caps.**
- The checked quantity is `SubmittedSizeChecker.heapSize`: the running sum of `heapSizeOfRow` over all rows already INCLUDEd in the current submission, summed **across all servers** (`SimpleRequestController.java:320`, `:335-339`). It is reset only by `reset()` (`:342-344`).
- The resource is client memory: the rows taken into one submission become one `MultiAction` per server. Each is serialized into a Multi RPC (protobuf plus a cell block), sent, and held until the response.
- On the RegionServer, each such RPC is read whole into a request buffer whose size is `totalRequestSize = buf.limit()` (`ServerRpcConnection.java:536-537`). That buffer is counted against `callQueueSizeInBytes` (`:580-583`, `RpcServer.java:653`) until the call is handled.
- So the key bounds the size of one write batch in flight from one `BufferedMutator` flush step: RPC request memory on the client and on the server. It does **not** cap the mutations already waiting in the client's buffer.

**A3. Mechanism.**
1. Entry: `BufferedMutator.mutate()` → `BufferedMutatorImpl.doFlush(flushAll)` (`BufferedMutatorImpl.java:288-313`).
   - It loops while `flushAll`, or while `currentWriteBufferSize > writeBufferSize`, or while the mutation count is above the maximum (`:292-297`).
   - Each pass submits a task built with `SubmittedRows.AT_LEAST_ONE` (`:261-264`, `:305`).
   - It then **waits for it** (`asf.waitUntilDone()`, `:309`) before the next pass.
2. `AsyncProcess.submit(task)` sends `AT_LEAST_ONE` to `submit(task, true)` (`AsyncProcess.java:211-218`). That method creates `requestController.newChecker()` (`:241`). The checker chains, in order, `TaskCountChecker`, `RequestHeapSizeChecker`, `SubmittedSizeChecker` and `RequestRowsChecker` (`SimpleRequestController.java:214-221`).
3. For each row in the buffer: `heapSizeOfRow = ((Mutation) row).heapSize()` (`:170`). Each checker's `canTakeOperation` is asked (`:172-188`), and then every checker gets `notifyFinal(code, …)` (`:189-191`).
4. **The check:** [`SimpleRequestController.java:328`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L328), `if (heapSize >= maxHeapSizeSubmit) return ReturnCode.END;`, otherwise `INCLUDE` (`:327-332`).
   - On `END` the composite checker latches `isEnd = true` (`:174-177`, `:167-169`).
   - `AsyncProcess.submit` then `break`s out of the row loop (`AsyncProcess.java:283-286`).
   - The row that was not taken is put back in the buffer by `QueueRowAccess.restoreLastMutation()`/`close()` (`BufferedMutatorImpl.java:439-455`).
   - The rows taken so far are grouped per server (`AsyncProcess.java:296-297`) and sent as one `AsyncRequestFuture` (`:304-306`, `submitMultiActions` `:310-326`).
5. On `INCLUDE`, `notifyFinal` adds the row's heap size (`:335-339`).
6. Bound per submission: the check runs before a row is added. If `k` equal rows of heap `h` are taken, `k = ceil(C/h)` and `S = k·h ∈ [C, C+h)`. In general `S ≤ C − 1 + max row heap`. A single row larger than `C` is always taken, because the check passes while `heapSize = 0`.
7. `BufferedMutatorImpl` waits per submission, so one mutator thread has at most one such submission in flight.
   - Several application threads calling `mutate` on the same mutator can each be inside `doFlush`. Each submission is capped separately.
   - A second `BufferedMutator` has its own `AsyncProcess` and its own controller, so the cap is **per submission, per mutator**. It is not per JVM.

Paths that bypass the check:
- `HTable.put(List)`, `delete(List)` and `batch` build tasks with `SubmittedRows.ALL` (`HTable.java:463-467`, `:584-590`, `:629`, `:863`, `:1352`). `AsyncProcess.submitAll` (`AsyncProcess.java:355-381`) never calls the checker, so a `Table.put(list)` of any size goes out in one submission.
- `HTableMultiplexer` calls `ap.submitMultiActions` directly (`HTableMultiplexer.java:577`).
- The async client (`AsyncConnection`, `AsyncBufferedMutator`) does not use `AsyncProcess`/`RequestController` at all. Grep finds no other user of `RequestControllerFactory`.
- A custom `hbase.client.request.controller.impl` replaces the controller.
- Retries of failed actions are resent inside the same `AsyncRequestFutureImpl` (`groupAndSendMultiAction`/`sendMultiAction`, `AsyncRequestFutureImpl.java:600-656`) without passing the checker again. Retried actions are a subset of the original submission, so this does not go over the cap.

Interaction with the per-server checkers: with a single RegionServer, `hbase.client.max.perrequest.heapsize` (4 MiB, `:514`) and `hbase.client.max.perrequest.rows` (2048, `:474`) can bind before this key. Those checkers return SKIP, not END, so those rows stay in the buffer for a later pass. To isolate this key, both must be raised well above it (see B2b/B3b).

**A4. Other consumers.**
- The `BufferedMutator` write buffer itself (`writeAsyncBuffer`, `BufferedMutatorImpl.java:75-76`). All mutated rows sit on the client heap until they are taken. The flush threshold `hbase.client.write.buffer` (2 MiB default) triggers flushes but does not stop `mutate(List)` from adding an arbitrarily large list (`:193-207`).
- `Table` batch writes (see bypasses), scans and gets, the meta cache and the client RPC/Netty buffers.
- On the RegionServer: memstores, block cache, WAL buffers, and calls from other clients. These are governed by `hbase.ipc.max.request.size` (256 MiB, `RpcServer.java:181`, `:196`, `:294`), `hbase.ipc.server.max.callqueue.size` (`RpcServer.java:286`) and the handler count.

**A5. Evidence beyond the source.**
- HBASE-16224 "Reduce the number of RPCs for the large PUTs" (fix versions 1.4.0, 2.0.0), https://issues.apache.org/jira/browse/HBASE-16224. It describes moving `BufferedMutatorImpl` from a global flush size to per-server maximum submit sizes in `AsyncProcess`, which is the origin of the per-request/submit heap-size limits. The JIRA page as fetched does not name this key.
- Tests: `TestSimpleRequestController#testSubmittedSizeChecker` (`hbase-client/src/test/.../TestSimpleRequestController.java:246-274`) exercises END/reset on the checker alone. `TestAsyncProcess#doSubmitRequest` (`TestAsyncProcess.java:668-760`) supplies the infrastructure reused in B2: `MyAsyncProcess`, and `MyAsyncRequestFutureImpl.getRequestHeapSize`, which records per-server heap sizes per submission.

## B. Verification solution

**B1. Claim under test.**
- For writes through the default synchronous client's `BufferedMutator`, every `AsyncProcess` submission carries rows whose summed `Mutation.heapSize()` is `< C + h` (where `C = hbase.client.max.submit.heapsize` and `h` is the largest row heap). Every submission except the last of a flush carries `≥ C`.
- Consequently the largest Multi request a RegionServer receives from that writer scales as `≈ min(C, write buffer)`, provided the per-server limits are raised out of the way.
- The claim is wrong if submissions (unit tier) or received request sizes (cluster tier) exceed `C + h` while `C` is below the buffer, or if they do not change with `C`.

### B2. Unit tier

**B2a. Environment and build.**
- Linux host with JDK 8 and Maven ≥ 3.5.
- Copy the source to local scratch: `export W=/path/on/local/disk/o12-unit; mkdir -p $W; rsync -a ~/hbase-2.6.7/ $W/src/`. Never edit `~/hbase-2.6.7`.
- Build the client module and its deps: `cd $W/src && mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: add one method plus a helper to `$W/src/hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java` (B2e). The class is JUnit 5, tagged `LargeTests`, so it runs under `-PrunLargeTests`.
- No special JVM options; the surefire defaults suffice. The workload is about 8 MB of puts plus a mocked connection.

**B2b. Knobs.**
- `C = hbase.client.max.submit.heapsize` ∈ {262144 (256 KiB), 1048576 (1 MiB), 4194304 (4 MiB, default), 67108864 (64 MiB, above the total workload)}. These give 31, 8, 2 and 1 submissions, which is easy to distinguish. 64 MiB is the "does not bind" point.
- Held fixed, so that only `C` can end a submission:
  - `hbase.client.max.perrequest.heapsize = 1099511627776` (1 TiB).
  - `hbase.client.max.perrequest.rows = 1073741824`.
  - `hbase.client.request.controller.impl = org.apache.hadoop.hbase.client.SimpleRequestController`.
  - `BufferedMutatorParams.writeBufferSize(1 GiB)`, so `mutate()` never flushes and the single `flush()` drains everything through `doFlush(true)`.
- All are set on the test's `CONF` before `new MyAsyncProcess(conn, CONF)`. The controller is built in the `AsyncProcess` constructor.
- Layout variable: one server (all rows on `DUMMY_BYTES_1`, region on `sn`), or two servers (alternate rows `DUMMY_BYTES_1`→`sn` and `DUMMY_BYTES_3`→`sn2`). The two-server case shows that the cap is a total across servers.

**B2c. Workload.**
- 800 `Put`s. Each has one cell: family `DUMMY_BYTES_1`, qualifier `Bytes.toBytes(i)` (4 bytes), value `new byte[10000]`. Every put has the same heap size `h`, printed by the test; the expectation is about 10.1–10.4 KB.
- Total `T = 800·h ≈ 8.2 MB`. That is above `C` for the first three values and below 64 MiB.
- The per-submission row count is `k = ceil(C/h)` and the number of submissions is `n = ceil(800/k)`. With `h ≈ 10,250`:
  - 256 KiB: k = 26, n = 31
  - 1 MiB: k = 103, n = 8
  - 4 MiB: k = 410, n = 2
  - 64 MiB: k ≥ 800, n = 1
- Bypass control: the same 800 puts with `C = 1 MiB`, sent as an `AsyncProcessTask` with `SubmittedRows.ALL`, i.e. the `Table.batch` path.
- `MyAsyncProcess.createCaller` sleeps 1 s per RPC, so the whole method runs in about 2 minutes.

**B2d. Observables and instruments.**
- For each `AsyncRequestFuture` in `ap.allReqs`, the test computes:
  - `S` = sum over servers and over the recorded lists of `MyAsyncRequestFutureImpl.getRequestHeapSize()`. That is the sum of `Mutation.heapSize()` of the actions sent (`TestAsyncProcess.java:284-306`), and it equals the checker's final `heapSize` operand for that submission.
  - The per-server request sizes.
- Also counted: the number of submissions `n`.
- Printed with a `SUBMITCAP` log prefix.
- Not directly observable: the private field `SubmittedSizeChecker.heapSize` at the moment of END. `S` is its value after the last INCLUDE, which is the same thing.

**B2e. Procedure.**
1. Add to `TestAsyncProcess` (imports already present: `Put`, `Bytes`, `ArrayList`, `List`, `Map`):
```java
  @Test
  public void testSubmittedHeapSizeCap() throws Exception {
    for (long cap : new long[] { 256L << 10, 1L << 20, 4L << 20, 64L << 20 }) {
      runSubmitCap(cap, false, false);
      runSubmitCap(cap, true, false);
    }
    runSubmitCap(1L << 20, false, true); // bypass control: SubmittedRows.ALL
  }

  private void runSubmitCap(long cap, boolean twoServers, boolean submitAll) throws Exception {
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE, cap);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE, 1L << 40);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_ROWS, 1L << 30);
    CONF.set(RequestControllerFactory.REQUEST_CONTROLLER_IMPL_CONF_KEY,
      SimpleRequestController.class.getName());
    ClusterConnection conn = createHConnection();
    MyAsyncProcess ap = new MyAsyncProcess(conn, CONF);
    List<Put> puts = new ArrayList<>();
    long h = 0, total = 0;
    for (int i = 0; i < 800; i++) {
      byte[] row = (twoServers && (i % 2 == 1)) ? DUMMY_BYTES_3 : DUMMY_BYTES_1;
      Put p = new Put(row).addColumn(DUMMY_BYTES_1, Bytes.toBytes(i), new byte[10000]);
      h = Math.max(h, p.heapSize()); total += p.heapSize(); puts.add(p);
    }
    if (submitAll) {
      AsyncProcessTask task = AsyncProcessTask.newBuilder().setPool(ap.service)
        .setTableName(DUMMY_TABLE).setRowAccess(puts)
        .setSubmittedRows(AsyncProcessTask.SubmittedRows.ALL)
        .setRpcTimeout(RPC_TIMEOUT).setOperationTimeout(OPERATION_TIMEOUT).build();
      ap.submit(task).waitUntilDone();
    } else {
      BufferedMutatorParams bp = createBufferedMutatorParams(ap, DUMMY_TABLE).writeBufferSize(1L << 30);
      try (BufferedMutatorImpl m = new BufferedMutatorImpl(conn, bp, ap)) {
        m.mutate(puts);
        m.flush();
      }
    }
    List<Long> sizes = new ArrayList<>();
    long perServerMax = 0;
    for (AsyncRequestFuture r : ap.allReqs) {
      if (!(r instanceof MyAsyncRequestFutureImpl)) continue;
      long s = 0;
      for (Map.Entry<ServerName, List<Long>> e :
          ((MyAsyncRequestFutureImpl<?>) r).getRequestHeapSize().entrySet()) {
        long ps = 0;
        for (long x : e.getValue()) ps += x;
        perServerMax = Math.max(perServerMax, ps);
        s += ps;
      }
      sizes.add(s);
    }
    LOG.info("SUBMITCAP cap=" + cap + " twoServers=" + twoServers + " submitAll=" + submitAll
      + " h=" + h + " total=" + total + " n=" + sizes.size() + " sizes=" + sizes
      + " perServerMax=" + perServerMax);
    long sum = 0;
    for (long s : sizes) sum += s;
    assertEquals(total, sum);                       // nothing lost or duplicated
    if (!submitAll) {
      for (int i = 0; i < sizes.size(); i++) {
        assertTrue(sizes.get(i) < cap + h, "submission over cap+h: " + sizes.get(i));
        if (i < sizes.size() - 1) assertTrue(sizes.get(i) >= cap, "non-last submission below cap");
      }
    }
  }
```
   (`assertTrue` is `org.junit.jupiter.api.Assertions.assertTrue`. Add the static import if it is missing.)
2. Run: `cd $W/src && mvn -pl hbase-client test -PrunLargeTests -Dhadoop.profile=3.0 -Dtest=TestAsyncProcess#testSubmittedHeapSizeCap`.
3. Collect: `grep SUBMITCAP $W/src/hbase-client/target/surefire-reports/*TestAsyncProcess*-output.txt`. If output is not redirected, read the console instead.

**B2f. Predictions** (stated before any run; `h` as printed, about 10.25 KB):

| C | layout | n (submissions) | each non-last S | last S | perServerMax |
|---|---|---|---|---|---|
| 256 KiB | 1 server | ceil(800/ceil(C/h)) ≈ 31 | ceil(C/h)·h, in [C, C+h) ≈ 266 KB | remainder ≤ that | = S |
| 256 KiB | 2 servers | ≈ 31 | same | | ≈ S/2 (±h) |
| 1 MiB | 1 / 2 servers | ≈ 8 | in [1 MiB, 1 MiB + h) | | S / ≈ S/2 |
| 4 MiB | 1 / 2 servers | 2 | in [4 MiB, 4 MiB + h) | T − first ≈ 4.0 MB | S / ≈ S/2 |
| 64 MiB | 1 / 2 servers | 1 | — | T ≈ 8.2 MB | T / ≈ T/2 |
| 1 MiB, `ALL` (bypass) | 1 server | 1 | — | T ≈ 8.2 MB (≫ C) | T |

In every case Σ S = T.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| All S < C + h, non-last S ≥ C, n ≈ ceil(800/ceil(C/h)), and n falls as C rises | Claim supported: the check ends submissions at C, overshooting by less than one row. |
| Any S ≥ C + h with C below T (perrequest limits raised) | Claim wrong: something lets submissions exceed the cap. |
| n and S unchanged across C = 256 KiB … 4 MiB | Claim wrong: the key is not in effect (check that the controller impl is Simple and that CONF was set before the AsyncProcess was built). |
| S ≈ ceil(2048·h) or ≈ 4 MiB regardless of C | A per-server limit bound instead (the setup failed to raise it); redo the run. |
| 2-server per-server max ≈ S/2 while S tracks C | The cap is a total across servers, as traced. |
| `ALL` control: single S = T ≫ C | The `Table.batch` path bypasses the key, as traced. If instead it splits at C, the bypass claim in A3 is wrong. |

**B2h. Controls.**
- C = 64 MiB > T is the positive "no bind" control: one submission of all of T shows that the instrument sees large submissions.
- The `ALL` run shows that the split comes from the checker on the `AT_LEAST_ONE` path, not from mocks or the pool.
- `Σ S = T` rules out rows being dropped.
- Raising the perrequest heap and row limits rules out the per-server checkers. A 1 GiB write buffer rules out the buffer threshold as the reason for the split.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GB RAM, ≥ 10 GB free on a local disk.
- Set `export RUN=/path/on/local/disk/o12-cluster`. It must not be NFS or other shared storage.
- Build:
  1. `rsync -a ~/hbase-2.6.7/ $RUN/src/`
  2. `cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  3. `tar xzf $RUN/src/hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN && export HB=$RUN/hbase-2.6.7`
- Mode: pseudo-distributed on the local filesystem. `start-hbase.sh` starts HQuorumPeer (ZK), HMaster and one HRegionServer as separate JVMs. With one RegionServer, each submission is exactly one Multi RPC.
- `$HB/conf/hbase-env.sh` additions:
  - `export JAVA_HOME=<jdk8 or 11>`
  - `export HBASE_HEAPSIZE=2g`
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
  - `export HBASE_MANAGES_ZK=true`
- `$HB/conf/hbase-site.xml`:
  - Server side: `hbase.cluster.distributed=true`, `hbase.rootdir=file://$RUN/data/hbase`, `hbase.wal.dir=file://$RUN/data/wal`, `hbase.tmp.dir=$RUN/data/tmp`, `hbase.zookeeper.property.dataDir=$RUN/data/zk`, `hbase.unsafe.stream.capability.enforce=false`, `hbase.wal.provider=filesystem`.
  - Client side, read by `hbase pe` from the same conf dir: `hbase.client.max.perrequest.heapsize=1073741824`, `hbase.client.max.perrequest.rows=1000000`.
  - Leave `hbase.ipc.max.request.size` at its 256 MiB default, which is above every request planned here.
- The PE client JVM also gets `HBASE_HEAPSIZE=2g` from `hbase-env.sh`.

**B3b. Knobs.**
- `C = hbase.client.max.submit.heapsize`, passed per run as `-Dhbase.client.max.submit.heapsize=<C>` on `hbase pe`. It is client-only, so no daemon restart is needed for it.
- Values: 1048576 (1 MiB), 4194304 (4 MiB, default), 16777216 (16 MiB), 67108864 (64 MiB).
- Write buffer `B` via PE `--bufferSize`: 33554432 (32 MiB) for the main series, so `C < B` for the first three values and `C > B` for the last.
- Positive control (buffer binds): `C = 64 MiB` with `B = 8 MiB` (8388608).
- Bypass control: `C = 1 MiB` with `--autoFlush=true --multiPut=3000`, which goes through `Table.put(List)`.
- Daemons are restarted between runs only to reset the RegionServer's cumulative histograms.

**B3c. Workload.**
- Command: `hbase pe --nomapred --valueSize=10000 --rows=10000 --bufferSize=<B> sequentialWrite 1`.
  - One client thread and one `BufferedMutator`, since `autoFlush` defaults to false (`PerformanceEvaluation.java:1803-1805`, `:2426-2439`).
  - 10,000 puts of one 10,000-byte cell, family `info`, 26-byte row. That is about 100 MB of heap-size data and about 100 MB of WAL+HFile on disk per run.
- Arithmetic:
  - Per-row heap `h ≈ 10.2 KB`, serialized size `s ≈ 10.1 KB` per row.
  - With `C < B`, each `mutate` pushes the buffer just over `B`. `doFlush(false)` then submits `k = ceil(C/h)` rows (one RPC of about `k·s ≈ C`) and stops once the buffer is back at or below `B`. `close()` drains the remaining ~B in C-sized steps.
  - Multi RPCs ≈ 100 MB / C: about 100 at 1 MiB, 25 at 4 MiB, 6 at 16 MiB.
  - With `C > B`, each flush takes the whole buffer, about `B + h`.
- Duration: about a minute per run on local disk.

**B3d. Observables and instruments.**
- Primary: the RegionServer IPC request-size histogram. It records `call.getSize()`, which equals the request buffer `buf.limit()` (`RpcServer.java:463`, `:474`; `ServerRpcConnection.java:537`; `MetricsHBaseServerSourceImpl.java:77-78`, `:124-125`).
  - Read: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' | grep -E '"requestSize_(max|num_ops|99th_percentile)"'`
  - Take a reading before and after each run.
  - `requestSize_max` is cumulative since the RegionServer started, hence the restart per run. Baseline traffic (meta scans and the like) is well under 100 KB.
- Secondary: during the run, sample `"queueSize"` (bytes of calls queued) from the same bean every 200 ms (`while sleep 0.2; do curl …; done > $RUN/q-<C>.log`). Its maximum should not exceed about one request at a time from this single writer.
- Secondary: PE's summary line (rows written, elapsed time). Confirm that the run wrote 10,000 rows: `count 'TestTable'` in `hbase shell` should return 10000.
- Not observed: client-side per-request memory (`MetricsConnection` histograms live in the PE JVM's own JMX). The client's total heap is dominated by the buffer `B`, which this key does not govern.

**B3e. Procedure.** For each run `(C, B, mode)` in the order {1 MiB, 4 MiB, 16 MiB, 64 MiB} × B = 32 MiB, then (64 MiB, B = 8 MiB), then the bypass run:
1. Check ports 2181, 16000, 16010, 16020 and 16030 are free (`ss -ltn`). Then `rm -rf $RUN/data && mkdir -p $RUN/data $RUN/logs $RUN/pids`.
2. `$HB/bin/start-hbase.sh`. Wait until `echo "status" | $HB/bin/hbase shell -n` reports 1 live server.
3. Baseline: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC' > $RUN/jmx-pre-<tag>.json`
4. Start the queueSize sampler in the background (B3d).
5. Run the workload:
   - Main/positive: `$HB/bin/hbase pe -Dhbase.client.max.submit.heapsize=<C> --nomapred --valueSize=10000 --rows=10000 --bufferSize=<B> sequentialWrite 1 2>&1 | tee $RUN/pe-<tag>.log`
   - Bypass: `$HB/bin/hbase pe -Dhbase.client.max.submit.heapsize=1048576 --nomapred --valueSize=10000 --rows=9000 --autoFlush=true --multiPut=3000 sequentialWrite 1`
6. Stop the sampler. Read again: `curl … > $RUN/jmx-post-<tag>.json`. Record `requestSize_max`, the `requestSize_num_ops` delta, and the max of `queueSize`.
7. `echo "count 'TestTable'" | $HB/bin/hbase shell -n`
8. `$HB/bin/stop-hbase.sh`. Check that `jps` shows no HMaster, HRegionServer or HQuorumPeer, and kill any leftover by PID from `$RUN/pids`.

**B3f. Predictions** (before any run; h ≈ 10.2 KB, s ≈ 10.1 KB):

| Run | requestSize_max | Multi RPCs (num_ops delta, minus small baseline) |
|---|---|---|
| C=1 MiB, B=32 MiB | ≈ ceil(C/h)·s ≈ 1.0 MiB (within [0.9·C, C+2h+4 KB]) | ≈ 100 |
| C=4 MiB, B=32 MiB | ≈ 4 MiB (same band) | ≈ 25 |
| C=16 MiB, B=32 MiB | ≈ 16 MiB | ≈ 6–7 |
| C=64 MiB, B=32 MiB | ≈ B ≈ 32 MiB (buffer binds, not C) | ≈ 3–4 |
| C=64 MiB, B=8 MiB (positive control) | ≈ 8 MiB | ≈ 12–13 |
| C=1 MiB, Table.put(3000 rows) (bypass) | ≈ 3000·s ≈ 30 MB, ≫ C | 3 |

Overall relation: `requestSize_max ≈ min(C, B)` for the `BufferedMutator` runs, and it is independent of `C` on the `Table` path.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| requestSize_max rises with C (~1 → 4 → 16 MiB) and flattens at ≈ B for C > B | Claim supported: the key bounds the per-RPC request memory on the RegionServer for BufferedMutator writes. |
| requestSize_max ≈ 32 MiB (≈ B) already at C = 1 MiB | Claim wrong: the cap does not govern the request (or the -D was not applied; check that `pe` passed it before `--` options). |
| requestSize_max ≈ 4 MiB for every C | The per-request cap was not raised: the client did not read the site file. Fix and rerun. |
| requestSize_max ≈ 20 MiB (~2048·s) | `hbase.client.max.perrequest.rows` bound instead; raise it. |
| Positive control moves with B (≈ 8 MiB vs ≈ 32 MiB) | The instrument sees request size changes; flat results elsewhere would be real. |
| Bypass run ≈ 30 MB despite C = 1 MiB | Confirms the scope limit: Table batch writes are not capped by this key. |
| queueSize max ≈ one request (≤ ≈ min(C,B) + a few KB) | Consistent: one writer has one submission in flight. |

**B3h. Controls.**
- Same data volume and row shape in every run. Only `C` (or `B` for the control) changes.
- Fresh daemons and data per run remove cumulative-histogram carry-over.
- Per-server limits are raised so that only `C` or `B` can bound a request.
- One RegionServer, so a submission equals one RPC.
- The positive control (B) and the bypass control (`Table.put`) bracket the result.
- `count 'TestTable'` confirms that the full workload was written.

**B4. Risks and cleanup.**
- Unit tier: builds only in `$W/src` (local copy). Uses about 1 GB of `~/.m2` and target directories. Starts no daemons. Delete `$W` afterwards if space is needed.
- Cluster tier:
  - Disk: about 100–300 MB written per run, wiped at each step 1. Total under 2 GB plus about 1 GB of build output.
  - Memory: three daemons at 2 GB each, plus the PE client at 2 GB.
  - Ports: 2181 and 16000–16030. Do not run if another HBase or ZK on the host uses them.
  - All paths are under `$RUN` on local disk. Nothing goes to shared storage or outside the host.
  - Cleanup: `$HB/bin/stop-hbase.sh` after every run. Then `jps` must show no HMaster, HRegionServer, HQuorumPeer or PerformanceEvaluation process; `kill` by PID otherwise. Finally `rm -rf $RUN/data`, and `$RUN` when done.

## C. Sources read

- hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/RequestControllerFactory.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java (batch/put paths)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTableMultiplexer.java (grep)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java (getBufferedMutator, getConnectionMetrics)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionFactory.java (default connection impl)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java (write buffer, keyvalue maxsize)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRequestFutureImpl.java (results, sendMultiAction, runnable creation)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcessTask.java (builders)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorParams.java (writeBufferSize)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java (heapSize)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/MetricsConnection.java (client request-size histograms)
- hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSimpleRequestController.java
- hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java (getSize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServer.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceImpl.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/metrics2/lib/MutableHistogram.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, BufferedMutatorTest, SequentialWriteTest)
- hbase-common/src/main/resources/hbase-default.xml (hbase.client.write.buffer; no entry for this key)
- bin/hbase (pe command)
- pom.xml (surefire groups, runLargeTests profile)
- https://issues.apache.org/jira/browse/HBASE-16224

## D. Stage-4 feedback

none yet
