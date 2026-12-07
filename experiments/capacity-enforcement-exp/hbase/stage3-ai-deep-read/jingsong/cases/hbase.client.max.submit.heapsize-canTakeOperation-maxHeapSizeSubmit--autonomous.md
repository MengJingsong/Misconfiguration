# hbase.client.max.submit.heapsize — verification solution  <!-- file: cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given: [`SimpleRequestController.java:323`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L323). That line is not an if statement. It is the assignment `this.maxHeapSizeSubmit = maxHeapSizeSubmit;` in the constructor of the nested class `SubmittedSizeChecker`. The check that uses the value is the if statement on line 328 of the same class, in `canTakeOperation`: [`SimpleRequestController.java:328`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L328) `if (heapSize >= maxHeapSizeSubmit) { return ReturnCode.END; }`. This case is named after that enforcement point. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. In one `AsyncProcess.submit` round of a `BufferedMutator`, the client stops taking rows once the summed `Mutation.heapSize()` reaches the limit. `BufferedMutatorImpl` waits for each round to finish before it starts the next. So the data a flusher has in flight (the RPC request bytes in client direct memory and in the RegionServer) is held to about the limit plus one row. Scope limits: this covers only the `BufferedMutator` path (`Table.batch`/`put(List)` bypass it). It does not cap the data waiting in the write buffer. On a single RegionServer, `hbase.client.max.perrequest.heapsize` has the same default and binds first. |
| Ground | — |

> Link rule: the declaration (A1) and the if statement (Entry pointer and A3) are permalinks at `rel/2.6.7`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.client.max.submit.heapsize`.
- **Kind:** configuration key, read on the client side.
- **Declared at:** [`SimpleRequestController.java:80`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L80) as `HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE`.
- **Default:** `DEFAULT_HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE` = `DEFAULT_HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE` = `4194304` bytes (4 MiB). See [`SimpleRequestController.java:84-85`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L84-L85) and `SimpleRequestController.java:66`. `hbase-default.xml` has **no entry** for this key or its siblings (`hbase.client.max.perrequest.heapsize`, `hbase.client.max.perrequest.rows`), so the Java constant always applies unless a site file or the `Configuration` sets the key.
- **Unit:** bytes, measured as the client's *estimated heap size* of each `Mutation` (`Mutation.heapSize()`, `Mutation.java:443-468`), not wire bytes.
- **How it is read:** the `SimpleRequestController` constructor reads it with `checkAndGet`, which accepts only values > 0 and otherwise throws `IllegalArgumentException` (`SimpleRequestController.java:137-138`, `153-159`).
- **Which process reads it:** the client, i.e. whatever JVM uses the classic `Connection` API: an application, `hbase pe`, MapReduce `TableOutputFormat`, or the HMaster itself when it uses a `BufferedMutator` on `hbase:meta` (`DisableTableProcedure.java:114`).
- **How it can be set:** client `hbase-site.xml`, `-D` on any `Tool`, or `conf.setLong(...)` before the `Connection`/`BufferedMutator` is created. No daemon restart is involved because it is not a server key. The value is read once per `AsyncProcess`, i.e. once per `BufferedMutatorImpl` (`BufferedMutatorImpl.java:151-156`, `AsyncProcess.java:194`). A change takes effect only for `BufferedMutator`s created after it, and `update_config` does not apply.
- **Other keys involved:**
  - `hbase.client.request.controller.impl` (`RequestControllerFactory.java:29-40`) must stay at its default, `SimpleRequestController`.
  - `hbase.client.write.buffer` (`ConnectionConfiguration.java:40-41`, `hbase-default.xml` 2097152) decides when a flush starts.

**A2. What it caps.**
- **Compared quantity:** the running sum of `Mutation.heapSize()` over all rows a single `AsyncProcess.submit(task, atLeastOne)` call has included so far, across **all** servers. This is the field `SubmittedSizeChecker.heapSize`, incremented in `notifyFinal` for `INCLUDE` rows (`SimpleRequestController.java:335-339`).
- **Resource:** client memory for one round of multi RPCs. Within a round, a `MultiAction` per server is built and serialized into an RPC cellblock. With the default Netty RPC client this is a pooled `ByteBuf` from `ctx.alloc()`, i.e. direct (off-heap) memory: `NettyRpcDuplexHandler.java:75`, `CellBlockBuilder.java:125-155`. The blocking client uses `PooledByteBufAllocator.DEFAULT` (`BlockingRpcConnection.java:720-721`).
- **Server-side effect:** the size of the requests the client sends to the RegionServers at once in that round. Each RegionServer reads a request fully before it queues it (`RpcServer.java:463,474` records `call.getSize()`).

**A3. Mechanism.**
1. `BufferedMutatorImpl.mutate` appends mutations to `writeAsyncBuffer` and adds their `heapSize()` to `currentWriteBufferSize` (`BufferedMutatorImpl.java:188-208`). It then calls `doFlush(false)`.
2. `doFlush` loops while `currentWriteBufferSize > writeBufferSize`, or on every pass when `flushAll` is set (`flush()`/`close()`) (`BufferedMutatorImpl.java:288-313`). Each pass creates a `QueueRowAccess` over the buffer and calls `ap.submit(createTask(access))` with `SubmittedRows.AT_LEAST_ONE` (`:261-264`, `:300-305`). It then **blocks in `asf.waitUntilDone()`** (`:309`) before the next pass. So a single flushing thread has at most one round in flight.
3. `AsyncProcess.submit` sends `AT_LEAST_ONE` to `submit(task, true)` (`AsyncProcess.java:202-217`). That method creates a fresh checker per call (`:241`), iterates the rows, and calls `checker.canTakeRow(loc, r)` for each (`:283`).
4. `newChecker` builds four `RowChecker`s, in order: `TaskCountChecker`, `RequestHeapSizeChecker(maxHeapSizePerRequest)`, `SubmittedSizeChecker(maxHeapSizeSubmit)`, `RequestRowsChecker(maxRowsPerRequest)` (`SimpleRequestController.java:213-222`). `canTakeRow` computes `heapSizeOfRow = ((Mutation) row).heapSize()` (`:170`). Any `END` ends the round and any `SKIP` skips the row (`:172-188`). `notifyFinal` updates every checker with the final code (`:189-191`).
5. **The check:** [`SimpleRequestController.java:328`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java#L328) `if (heapSize >= maxHeapSizeSubmit) return ReturnCode.END;`.
   - When `heapSize >= maxHeapSizeSubmit` (`END`): `AsyncProcess` `break`s out of the row loop (`AsyncProcess.java:284-286`). The row it just polled is put back into the buffer by `QueueRowAccess.restoreLastMutation()` (`BufferedMutatorImpl.java:439-454`), and the round is sent with what it has (`AsyncProcess.java:299-302`).
   - When `heapSize < maxHeapSizeSubmit` (`INCLUDE`): the row is added and `heapSize += heapSizeOfRow` (`SimpleRequestController.java:336-338`).
6. **Overshoot:** the check runs *before* the row is added. So a round ends with `cap <= heapSize < cap + heapSizeOfRow(last)`, i.e. up to one row (which may be up to `hbase.client.keyvalue.maxsize`, default 10 MB) over the limit. The first row is always taken (`heapSize` starts at 0).
7. **Bypasses:**
   - `HTable.batch`, `put(List)`, `delete(List)` and other `Table` batch calls use `SubmittedRows.ALL` (`HTable.java:467,502,584-590,629,863,1352`). That path goes to `submitAll` (`AsyncProcess.java:355`), which never consults the checkers.
   - The async client (`AsyncBufferedMutatorImpl`, `AsyncTable`) does not use `AsyncProcess`.
   - Several threads calling `mutate`/`flush` on one `BufferedMutator`, or several `BufferedMutator`s, each submit their own round. The cap is per round, not per process. `TaskCountChecker` (per-region 1, per-server 2, total 100 tasks) limits how many rounds overlap.
8. **Masking by siblings:** `RequestHeapSizeChecker` returns `SKIP` once one server's request would exceed `hbase.client.max.perrequest.heapsize` (default also 4 MiB) (`:508-518`). `RequestRowsChecker` returns `SKIP` after `hbase.client.max.perrequest.rows` (2048) rows per server (`:470-478`). With one RegionServer and default values, the per-request cap binds first: rounds have ≤ 4 MiB of heap size and the submit `END` is never reached. The submit cap binds alone only when (number of servers in the round) × per-request cap > submit cap, or when the per-request caps are raised.
9. **When it is reached at all:** with the default `hbase.client.write.buffer` (2 MiB < 4 MiB), a `mutate()`-driven flush rarely reaches it. It binds when the write buffer is larger than the cap, or on `flush()`/`close()` after a large `mutate(List)`.

**A4. Other consumers.**
- The `writeAsyncBuffer` itself, up to about `writeBufferSize` plus whatever one `mutate(List)` adds. This is client heap the submit cap does not limit: rows not yet sent stay in the buffer.
- Response objects; `Table.batch` rounds (no cap); other `BufferedMutator`s and threads.
- On the server: the call queue (`hbase.ipc.server.max.callqueue.size`), the single-request limit `hbase.ipc.max.request.size` (256 MB, `RpcServer.java:181,196`), and memstores.

**A5. Evidence beyond the source.**
- [HBASE-17174](https://issues.apache.org/jira/browse/HBASE-17174) "Refactor the AsyncProcess, BufferedMutatorImpl, and HTable" (fixed 2.0.0) introduced `RequestController` with `SimpleRequestController` as the default and the `hbase.client.request.controller.impl` key.
- In-tree tests: `TestSimpleRequestController#testSubmittedSizeChecker` (`TestSimpleRequestController.java:246-274`) checks `END` after the limit is reached and `INCLUDE` after `reset()`. `TestAsyncProcess#doSubmitRequest` (`TestAsyncProcess.java:668-760`) checks only the per-request cap.

## B. Verification solution

**B1. Claim under test.** For a `BufferedMutator` whose write buffer is larger than `hbase.client.max.submit.heapsize = C`, every flush round puts at most C plus one row of `Mutation.heapSize()` in flight, summed over all servers. Rounds follow one another. So the size of each multi RPC, as seen by the client's direct memory and the RegionServer's request size, grows with C and stays within about [0.95·C, C + 2 rows] when the per-request caps do not bind. Raising C to 1 GiB makes a round as large as the whole write buffer.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven ≥ 3.5.
- Copy the tree to local disk and build there: `rsync -a ~/hbase-2.6.7/ $WORK/src/`, where `$WORK` is on local disk with ≥ 15 GB free (e.g. `/mydata/<user>-s4/submitcap`).
- `cd $WORK/src && mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`.
- The test is added to the **local copy** of `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java` (JUnit 5, same package). It reuses the file's mock `ClusterConnection` (`createHConnection`, two servers: `sn` holds regions for `DUMMY_BYTES_1` and `DUMMY_BYTES_2`, `sn2` holds `DUMMY_BYTES_3`), `MyAsyncProcess`, and `MyAsyncRequestFutureImpl`, which records `Mutation.heapSize()` per server per request (`TestAsyncProcess.java:160-306`). No RPC is made, and each mocked call sleeps 1 s (`:265-272`).
- JVM: surefire defaults.

**B2b. Knobs.** All are set on `CONF` before `new MyAsyncProcess(conn, CONF)`, which reads them via `RequestControllerFactory`.

| Run | `hbase.client.max.submit.heapsize` C | `hbase.client.max.perrequest.heapsize` | `max.perrequest.rows` | Purpose |
|---|---|---|---|---|
| U1 | 1048576 (1 MiB) | 1073741824 | 1000000 | below default |
| U2 | 4194304 (4 MiB, default) | 1073741824 | 1000000 | default |
| U3 | 16777216 (16 MiB) | 1073741824 | 1000000 | above default |
| U4 | 1073741824 (1 GiB) | 1073741824 | 1000000 | control: cap effectively lifted |
| U5 | 16777216 | 4194304 (default) | 1000000 | per-request cap masks the submit cap |
| U6 | 4194304 | 4194304 | 2048 | all defaults, two servers |

The per-request keys are raised in U1–U4 so that only the submit check can end a round.

**B2c. Workload.**
- N = 3072 `Put`s, row key cycling `DUMMY_BYTES_1/2/3`, family `DUMMY_BYTES_1`, qualifier `Bytes.toBytes(i)`, value `new byte[10240]`. Each has heap size h ≈ 10.4 KB; the exact value is logged. Total T = N·h ≈ 32 MB.
- All rows are added with one `mutate(List)` to a `BufferedMutatorImpl` whose `writeBufferSize` is 256 MiB, so nothing is sent until `flush()`. `flush()` then drains the buffer in rounds.
- Rows per round n = ⌈C/h⌉: about 101 (U1), 404 (U2), 1614 (U3), all of them (U4).
- Rounds R = ⌈N/n⌉: about 31, 8, 2, 1.
- Test time is about R seconds.

**B2d. Observables and instruments.**
- One `AsyncRequestFuture` is created per round (`AsyncProcess.submitMultiActions`, `AsyncProcess.java:310-326`), and `MyAsyncProcess.allReqs` keeps them in order.
- Per round, S_i = Σ over servers of `MyAsyncRequestFutureImpl.getRequestHeapSize()`. This equals `SubmittedSizeChecker.heapSize` at the moment the round ended, because both sum `Mutation.heapSize()` of the included rows.
- Also logged: R, h, T, and the per-server sizes.
- Not observable here: real memory; the RPCs are mocked.

**B2e. Procedure.**
1. Add the helper and tests below to the local `TestAsyncProcess.java`. `Bytes`, `LOG`, `List` and `ArrayList` are already imported.
```java
  private List<Long> runSubmitCap(long cap, long perReq, long perReqRows) throws Exception {
    CONF.set(RequestControllerFactory.REQUEST_CONTROLLER_IMPL_CONF_KEY,
      SimpleRequestController.class.getName());
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE, cap);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE, perReq);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_ROWS, perReqRows);
    ClusterConnection conn = createHConnection();
    MyAsyncProcess ap = new MyAsyncProcess(conn, CONF);
    byte[][] keys = { DUMMY_BYTES_1, DUMMY_BYTES_2, DUMMY_BYTES_3 };
    List<Put> puts = new ArrayList<>();
    long total = 0, h = 0;
    for (int i = 0; i < 3072; i++) {
      Put p = new Put(keys[i % 3]).addColumn(DUMMY_BYTES_1, Bytes.toBytes(i), new byte[10240]);
      h = Math.max(h, p.heapSize());
      total += p.heapSize();
      puts.add(p);
    }
    BufferedMutatorParams bp =
      createBufferedMutatorParams(ap, DUMMY_TABLE).writeBufferSize(256L * 1024 * 1024);
    List<Long> rounds = new ArrayList<>();
    try (BufferedMutatorImpl m = new BufferedMutatorImpl(conn, bp, ap)) {
      m.mutate(puts);
      assertEquals(0, ap.allReqs.size()); // nothing sent before flush
      m.flush();
      for (AsyncRequestFuture f : ap.allReqs) {
        long s = 0;
        for (List<Long> l : ((MyAsyncRequestFutureImpl<?>) f).getRequestHeapSize().values()) {
          for (long x : l) s += x;
        }
        rounds.add(s);
      }
    }
    LOG.info("SUBMITCAP cap={} perReq={} h={} total={} R={} rounds={}", cap, perReq, h, total,
      rounds.size(), rounds);
    assertEquals(total, rounds.stream().mapToLong(Long::longValue).sum());
    return rounds;
  }

  private void assertCapped(List<Long> r, long cap, long h) {
    for (int i = 0; i < r.size(); i++) {
      assertTrue(r.get(i) < cap + h, "round " + i + " = " + r.get(i));
      if (i < r.size() - 1) assertTrue(r.get(i) >= cap, "round " + i + " ended early");
    }
  }

  @Test public void testSubmitCap1M()  throws Exception { long c = 1L << 20; assertCapped(runSubmitCap(c, 1L << 30, 1000000), c, 10600); }
  @Test public void testSubmitCap4M()  throws Exception { long c = 4L << 20; assertCapped(runSubmitCap(c, 1L << 30, 1000000), c, 10600); }
  @Test public void testSubmitCap16M() throws Exception { long c = 16L << 20; assertCapped(runSubmitCap(c, 1L << 30, 1000000), c, 10600); }
  @Test public void testSubmitCapLifted() throws Exception { assertEquals(1, runSubmitCap(1L << 30, 1L << 30, 1000000).size()); }
  @Test public void testSubmitCapMaskedByPerRequest() throws Exception { runSubmitCap(16L << 20, 4L << 20, 1000000); }
  @Test public void testSubmitCapDefaults() throws Exception { runSubmitCap(4L << 20, 4L << 20, 2048); }
```
   (If the logged h exceeds 10600, replace 10600 by the logged h.)
2. `cd $WORK/src && mvn -pl hbase-client test -PrunAllTests -Dhadoop.profile=3.0 -Dtest='TestAsyncProcess#testSubmitCap*'`. The class is tagged `LargeTests`, and `-PrunAllTests` clears the default SmallTests-only group filter (`pom.xml:714-718`). If surefire reports 0 tests, use `-PsingleJVMTests` instead.
3. Sanity check of the checker alone: `mvn -pl hbase-client test -PrunAllTests -Dhadoop.profile=3.0 -Dtest='TestSimpleRequestController#testSubmittedSizeChecker'`.
4. Collect the `SUBMITCAP` lines: `grep SUBMITCAP hbase-client/target/surefire-reports/*TestAsyncProcess-output.txt`.

**B2f. Predictions** (h ≈ 10.4 KB, T ≈ 32 MB):

| Run | R | every non-last S_i | last S_i |
|---|---|---|---|
| U1 | ≈ 31 | in [1 048 576, 1 048 576 + h), ≈ 1.05 MB | ≤ 1.06 MB |
| U2 | ≈ 8 | in [4 194 304, 4 194 304 + h), ≈ 4.20 MB | remainder |
| U3 | 2 | in [16 777 216, 16 777 216 + h) | ≈ T − 16.8 MB ≈ 15 MB |
| U4 | 1 | — | S_1 = T ≈ 32 MB |
| U5 | ≈ 4 | ≈ 8.4 MB (≈ 4 MiB to `sn`, ≈ 4 MiB to `sn2`, each ≤ 4 194 304), i.e. **below** C = 16 MiB: the submit cap is not what ends the round | remainder |
| U6 | ≈ 8 | in [4 194 304, 4 194 304 + h) total, split ≈ 2.8 MB `sn` / 1.4 MB `sn2`: with two servers the submit cap binds before the per-server cap | remainder |

Across U1–U4, the largest S_i grows in proportion to C until C ≥ T.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3: all non-last rounds in [C, C+h), R ≈ ⌈N/⌈C/h⌉⌉; U4: one round = T | Claim confirmed: the submit cap ends each round at C plus at most one row. |
| Any round ≥ C + h in U1–U3 | Claim wrong: the cap does not bound the round (an overshoot larger than one row). |
| Non-last rounds well below C in U1–U3 | Another checker is ending rounds (look at the per-server split and the rows cap); the run is not isolated, so the claim is not tested. |
| U4 shows more than one round | Something other than this key splits the flush; the positive control failed, so U1–U3 do not prove the key is the cause. |
| U5 rounds ≈ 8.4 MB < C | Expected masking by `perrequest.heapsize`; shows which key binds when. |
| Sum of rounds ≠ T | Rows lost or duplicated; the instrument is broken. |

**B2h. Controls.**
- U4 (same workload, cap lifted) is the positive control: round size moves with the knob.
- The per-request keys are lifted in U1–U4 so that only `SubmittedSizeChecker` can return `END`. `TaskCountChecker` only returns `SKIP`, and there are 2 servers ≤ 100 total tasks.
- U5 and U6 separate the submit cap from the per-request cap.
- `assertEquals(0, allReqs.size())` before `flush()` shows that the write buffer did not trigger rounds.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB RAM and ≥ 4 cores. `$WORK` is on local disk with ≥ 20 GB free; nothing goes on NFS or shared storage.
- **Build** in the local copy:
  1. `cd $WORK/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  2. `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK; export HB=$WORK/hbase-2.6.7`
  3. Check that `hbase pe` is available: `ls $HB/lib | grep -i 'hbase-mapreduce.*tests'`. If it is missing, `export HBASE_CLASSPATH=$WORK/src/hbase-mapreduce/target/hbase-mapreduce-2.6.7-tests.jar`.
- **Mode:** pseudo-distributed on the local filesystem, with separate processes HMaster, HRegionServer (one; a second in run E), and HQuorumPeer.
- **`$HB/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$WORK/data/root`
  - `hbase.wal.dir=file://$WORK/data/wal`
  - `hbase.tmp.dir=$WORK/data/tmp`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.zookeeper.property.dataDir=$WORK/data/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (local FS)
  - Write absolute paths, not variables.
  - Nothing else; in particular, the client keys under test are **not** put here, so each run passes them with `-D`.
- **`$HB/conf/hbase-env.sh`:**
  - `export HBASE_HEAPSIZE=2G`
  - `export HBASE_LOG_DIR=$WORK/logs`
  - `export HBASE_PID_DIR=$WORK/pids`
  - `export HBASE_MANAGES_ZK=true`
- **Client:** `hbase pe` (one thread, `--nomapred`) with `HBASE_PE_OPTS="-Xmx1g -XX:MaxDirectMemorySize=512m -XX:NativeMemoryTracking=summary"`. `HBASE_PE_OPTS` is appended after the heap setting from `HBASE_HEAPSIZE`, so the later `-Xmx1g` wins (`bin/hbase:700-702,894`).
- **Ports:** 16000, 16010, 16020, 16030, 2181 (and 16021/16031 in run E) must be free: `ss -ltn`.

**B3b. Knobs.** These are client-side `-D` generic options on `hbase pe`. A new value needs no daemon restart; it takes effect for the next PE process.

| Run | `-Dhbase.client.max.submit.heapsize` | `-Dhbase.client.max.perrequest.heapsize` | `-Dhbase.client.max.perrequest.rows` | Other |
|---|---|---|---|---|
| A | 1048576 | 1073741824 | 1000000 | |
| B | 4194304 (default) | 1073741824 | 1000000 | |
| C | 16777216 | 1073741824 | 1000000 | |
| D | 1073741824 | 1073741824 | 1000000 | control: cap lifted |
| E (optional) | 4194304 vs 1073741824 | unset (default 4 MiB) | unset | two RegionServers, `--presplit=2` |
| F | 16777216 vs 1073741824 | 1073741824 | 1000000 | `-XX:MaxDirectMemorySize=48m` on the client |

**B3c. Workload.**
- Command: `hbase pe <-D options> --nomapred --autoFlush=false --bufferSize=67108864 --valueSize=10240 --rows=20000 --table=SubmitCap sequentialWrite 1`.
- PE's `SequentialWriteTest` calls `mutator.mutate(put)` per row on a `BufferedMutator` with a 64 MiB write buffer (`PerformanceEvaluation.java:1803-1805`, `:2426-2442`).
- Each row has a 26-byte key, family `info0`, qualifier `0`, and a 10240-byte value. That gives h ≈ 10.4 KB heap and about 10.3 KB on the wire (KeyValueCodec: 4-byte length + 4 + 4 + 44-byte key + 10240).
- Total ≈ 20000 × 10.4 KB ≈ 208 MB.
- Once the buffer exceeds 64 MiB, each `mutate` triggers one round of min(buffer, C + h) and waits for it. `close()` then drains the rest in rounds of C.
- Expected Multi RPC count ≈ 208 MB / C: ≈ 200 (A), 50 (B), 13 (C), and about 4 for D, whose rounds are ≈ 64 MiB because the buffer, not the cap, ends them.
- 64 MiB is below the server's `hbase.ipc.max.request.size` of 256 MB, so D is accepted.
- Duration: about 1–3 min per run.

**B3d. Observables and instruments.**
- **RegionServer, actual request memory per RPC.** Poll `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'` every 1 s.
  - Use the `requestSize` histogram's `_max` and `_num_ops` (the key may be spelled `RequestSize_max`; match case-insensitively) and `receivedBytes`.
  - The histogram may reset on each metrics snapshot, so take the **max over all polls**.
  - Poll `...sub=Server` for `rpcMultiRequestCount` (delta = number of rounds).
- **Client, transient direct memory for the cellblock.**
  - Sample `jcmd <pe-pid> VM.native_memory summary` every 200 ms. Record committed in the `Other` category (JDK 11) or `Internal` (JDK 8), which is where `Unsafe.allocateMemory` / Netty no-cleaner direct buffers are counted. Keep the peak minus the value before the first flush.
  - Large Netty allocations (bigger than one chunk, 4 MiB with current Netty defaults) are unpooled and freed right after the write, so 200 ms sampling can miss them.
  - Run F therefore adds a **binding** check: under a 48 MiB direct-memory ceiling, a 64 MiB round cannot be allocated.
- **Client heap** (`jstat -gc <pid> 1000`): shows the 64 MiB write buffer. It is expected *not* to depend on C (A4); it is recorded so it is not mistaken for this cap.
- **Not observable directly:** the per-round heap-size sum. The RS request size (wire bytes, about 1% less than heap size) stands in for it.

**B3e. Procedure.**
1. Start the cluster with `$HB/bin/start-hbase.sh`, wait until `echo "status" | $HB/bin/hbase shell -n` shows 1 live server, and check `jps` for HMaster, HRegionServer and HQuorumPeer.
2. For each run A, B, C, D:
   1. Drop the table: `echo "disable 'SubmitCap'; drop 'SubmitCap'" | $HB/bin/hbase shell -n` (ignore "table not found").
   2. Start the RS poller: `while true; do date +%s; curl -s '...sub=IPC'; curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -i rpcMultiRequestCount; sleep 1; done > $WORK/run-X-rs.log &`
   3. Start PE in the background with the B3b `-D` options and the B3c command, logging to `$WORK/run-X-pe.log`.
   4. Get the PID with `jps -l | grep PerformanceEvaluation`. Start the NMT sampler (`jcmd $PID VM.native_memory summary | grep -E -A1 '^-\s+(Other|Internal)'` every 0.2 s, appended to `$WORK/run-X-nmt.log`) and `jstat -gc $PID 1000 > $WORK/run-X-jstat.log`.
   5. Wait for PE to exit, then kill the samplers.
   6. Extract the max `requestSize` max, the `rpcMultiRequestCount` delta, `receivedBytes` delta, the NMT peak minus baseline, and the old-gen peak.
3. **Run E (optional)**, to show the cap is a per-round total across servers:
   1. `$HB/bin/local-regionservers.sh start 1` starts a second RS on ports 16021/16031.
   2. Drop the table and run PE with `--presplit=2`. Confirm in `http://localhost:16010/table.jsp?name=SubmitCap` that the two regions are on different servers; if not, `move` one in the shell.
   3. Run with C = 4 MiB and then with C = 1 GiB, leaving the per-request keys at their defaults. Poll both RS `/jmx` (16030, 16031).
   4. Finish with `$HB/bin/local-regionservers.sh stop 1`.
4. **Run F:** set `HBASE_PE_OPTS="-Xmx1g -XX:MaxDirectMemorySize=48m"` and run with C = 16 MiB, then with C = 1 GiB.
5. Stop and check: `$HB/bin/stop-hbase.sh`, then `jps`. No HMaster, HRegionServer, HQuorumPeer or PerformanceEvaluation process may remain; kill any by PID and check again.

**B3f. Predictions.**

| Run | max RS `requestSize` | Multi RPCs | client direct-memory peak above baseline | client heap |
|---|---|---|---|---|
| A (1 MiB) | 1.0–1.07 MB | ≈ 200 | ≈ 1 MB (may be pooled, i.e. partly invisible) | ~64–80 MB, same in all runs |
| B (4 MiB) | 4.0–4.22 MB | ≈ 50 | ≈ 4–8 MB | same |
| C (16 MiB) | 16.0–16.8 MB | ≈ 13 | ≈ 16–20 MB | same |
| D (1 GiB) | ≈ 64–68 MB (write buffer, not cap) | ≈ 4 | ≈ 64–70 MB | same |
| E, C = 4 MiB | each RS ≈ 2.1 MB; sum over both RS per round ≤ 4.22 MB | | | |
| E, C = 1 GiB | each RS ≤ 4.19 MB (per-request cap); per-round total ≈ 8.4 MB | | | |
| F, C = 16 MiB | completes, no error | | | |
| F, C = 1 GiB | rounds fail with Netty `OutOfDirectMemoryError` in the PE log and PE ends with `RetriesExhaustedWithDetailsException`/error | | | |

`receivedBytes` delta ≈ 206 MB in all of A–D: same total work.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Max RS `requestSize` ≈ C (within [0.95·C, C + 2h]) for A–C, and ≈ 64 MiB in D | Confirmed: per-round in-flight request memory follows the key. |
| Max RS `requestSize` in A–C does not change with C (e.g. ≈ 64 MiB or ≈ 4 MiB throughout) | Claim wrong for a real cluster: something else (write buffer, per-request cap) decides the request size. |
| Max RS `requestSize` > C + 2h in A–C | Claim wrong: overshoot beyond one row. |
| D not larger than C | Positive control failed (the cap was never the binding limit, e.g. `-D` not applied); A–C prove nothing. |
| NMT peak grows with C, with D ≫ C | Client direct memory follows the round size. A flat NMT peak with a good RS reading means sampling missed short allocations; rely on run F. |
| F: 16 MiB passes, 1 GiB fails on direct memory | The cap bounds actual client off-heap use. If both pass, the 1 GiB round did not allocate 64 MiB at once; record it and treat the client-memory part as not confirmed. |
| Client heap varies strongly with C | Unexpected; the buffer should dominate. Investigate before concluding anything. |
| E: per-RS ≈ 2 MiB at C = 4 MiB, ≈ 4 MiB at C = 1 GiB | The cap is a total across servers, separate from the per-request cap. |

**B3h. Controls.**
- D (cap lifted, same workload and buffer) shows the request size moves when the cap no longer binds.
- `receivedBytes` equal across runs rules out different amounts of work.
- The per-request keys are raised so that only the submit cap binds in A–D; E and the B2 runs U5/U6 cover the masked case.
- The client heap (`jstat`) is the same in all runs, so the write buffer is held constant.
- One PE thread and one `BufferedMutator`, so rounds never overlap.
- Meta lookups also reach the RS, but they are tiny and do not affect the max request size.

**B4. Risks and cleanup.**
- **Disk:** about 0.5 GB of HFiles and WAL per run under `$WORK/data`, plus about 5 GB for the build. Drop the table between runs. `rm -rf $WORK/data $WORK/logs $WORK/pids` at the end, after `stop-hbase.sh`.
- **Memory:** about 2 GB per daemon plus 1 GB for PE, about 7 GB total with the second RS.
- **Ports:** 2181, 16000/16010/16020/16030 and 16021/16031.
- **Shared storage:** only local paths are used; never build in `~/hbase-2.6.7`.
- **Leftover processes:** after both tiers, `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation` or surefire JVM. Kill any leftover by PID and kill the background samplers (`jobs -p | xargs -r kill`). The unit tier starts no daemons.

## C. Sources read

- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/SimpleRequestController.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncProcess.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/RequestControllerFactory.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/HTable.java` (batch/put paths)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/Mutation.java` (heapSize)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionImplementation.java` (getBufferedMutator)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncRequestFutureImpl.java` (sendMultiAction)
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/MetricsConnection.java`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcDuplexHandler.java`, `BlockingRpcConnection.java`, `CellBlockBuilder.java`, `RpcClientFactory.java`, `AbstractRpcClient.java`
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestAsyncProcess.java`
- `hbase-client/src/test/java/org/apache/hadoop/hbase/client/TestSimpleRequestController.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java`
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java`
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java`
- `hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java`
- `hbase-common/src/main/resources/hbase-default.xml`
- `conf/hbase-env.sh`, `bin/hbase`, `bin/local-regionservers.sh`
- `pom.xml`
- `hbase-assembly/src/main/assembly/hadoop-three-compat.xml`
- https://issues.apache.org/jira/browse/HBASE-17174

## D. Stage-4 feedback

none yet
