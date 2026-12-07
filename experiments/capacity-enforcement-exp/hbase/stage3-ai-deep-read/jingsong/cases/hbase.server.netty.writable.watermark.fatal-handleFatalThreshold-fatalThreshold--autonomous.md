# hbase.server.netty.writable.watermark.fatal — verification solution  <!-- file: cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given target [`NettyRpcServer.java:262`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java#L262) in `configureNettyWatermarks`. Line 262 is not an `if` but the assignment `writeBufferFatalThreshold = fatalThreshold;` that publishes the limit, right after the `if` at [`NettyRpcServer.java:254`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java#L254) that can zero it. (The local copy matches the upstream file at `rel/2.6.7` byte for byte.) The **main enforcement point**, used for the name's `[function]` and `[operand]`, is the check `if (outboundBytes < fatalThreshold)` in `handleFatalThreshold`: [`NettyRpcServerChannelWritabilityHandler.java:95`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerChannelWritabilityHandler.java#L95) |
| Pinned source | `rel/2.6.7` |
| Session / date | stage-3 autonomous agent, 2026-12-07 |
| Estimate | `positive`: when the key is set (> 0, and not cancelled by line 254), each new write to an RPC channel first checks the channel's pending outbound bytes. If they are already ≥ the threshold, the channel is closed immediately and every buffered response is released. So the pending outbound memory of one connection peaks at the threshold plus less than one response. The cap is per connection, not aggregate, and it is off by default (0). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.server.netty.writable.watermark.fatal` (exact key, no placeholder).
- Kind: configuration key.
- Declared as `CHANNEL_WRITABLE_FATAL_WATERMARK_KEY` with default `CHANNEL_WRITABLE_FATAL_WATERMARK_DEFAULT = 0` at [`NettyRpcServer.java:127-129`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java#L127-L129). It has **no entry in `hbase-common/src/main/resources/hbase-default.xml`** (grep for `watermark` and `hbase.netty` finds nothing there). The Java default 0 is therefore the only default, and 0 means "disabled" (`NettyRpcServerChannelWritabilityHandler.java:89`).
- Unit: bytes, read with `Configuration.getInt` (`NettyRpcServer.java:216-217`). It takes plain integers only (no `m`/`g` suffix) and has a maximum of 2^31−1.
- Other inputs to the effective value:
  - `hbase.server.netty.writable.watermark.low` (`NettyRpcServer.java:104-106`, default 0) and `hbase.server.netty.writable.watermark.high` (`:115-117`, default 0). If either is non-zero, backpressure is on and the fatal value is reset to 0 when it is `<= high` (`:254-258`). If both are 0, the fatal value is used as given: the comment at `:252-253` says this is on purpose ("enabling fatal threshold without backpressure").
  - `hbase.rpc.server.impl` (`RpcServerFactory.java:38,54-55`, default `NettyRpcServer`). With `SimpleRpcServer` the key has no effect.
- How to set it: `hbase-site.xml` of the RegionServer or HMaster, or `-D` / `Configuration` in an in-JVM server. It can be applied **online**. `RpcServer` implements `ConfigurationObserver` (`RpcServer.java:88`), `NettyRpcServer.onConfigurationChange` calls `configureNettyWatermarks` again (`NettyRpcServer.java:205-209`), and `RSRpcServices.onConfigurationChange` passes the change on (`RSRpcServices.java:1345-1350`). It is registered on the RS (`HRegionServer.java:2464`) and the Master (`HMaster.java:581`). So `update_config` / `update_all_config` in `hbase shell` works after editing `hbase-site.xml`, because `HRegionServer.java:3952` reloads it. The handler reads the value through an `IntSupplier` on every write (`NettyRpcServer.java:191`), so a live change applies to existing channels too.
- Read by: every process that runs a `NettyRpcServer`, i.e. RegionServer and HMaster.

**A2. What it caps.** Server-side memory held by RPC responses that were written to one client connection but not yet sent to the socket. That memory is Netty's `ChannelOutboundBuffer` for the channel. Each entry is a `ByteBuf` that wraps the response's `BufferChain` (`NettyRpcServerResponseEncoder.java:47-48`). The response's cell block comes from `ByteBuffAllocator`: pooled direct 65 KiB buffers while the pool lasts, then heap (`ServerCall.java:307-312`, `ByteBuffAllocator.java:306-333`). Those buffers are returned only by `resp.done()` (`NettyRpcServerResponseEncoder.java:49`, `ServerCall.java:161-169`) when the write completes or fails. The value compared with the limit is `outboundBytes = ChannelOutboundBuffer.totalPendingWriteBytes()` for that one channel (`NettyUnsafeUtils.java:53-60`, called at `NettyRpcServerChannelWritabilityHandler.java:94`). It counts the readable bytes of the encoded responses that are queued (flushed or not) and still unwritten.

**A3. Mechanism.**
1. At construction (`NettyRpcServer.java:160`) and on every configuration change (`:208`), `configureNettyWatermarks` reads low, high and fatal (`:212-217`).
   - If low = high = 0, backpressure is disabled and fatal is kept as is (`:223-227`).
   - Otherwise the watermark is built (`:229-250`). Then the check [`NettyRpcServer.java:254`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java#L254) (`fatalThreshold > 0 && fatalThreshold <= watermarkHigh`) logs a WARN and sets fatal to 0 (`:255-258`).
   - Line [`262`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java#L262) stores the result in the volatile field `writeBufferFatalThreshold`. On a live change, `:264-273` logs `Updated netty outbound write buffer watermarks: low=…, high=…, fatal=…`.
2. Every child channel's pipeline ends with `NettyRpcServerChannelWritabilityHandler`, built with `() -> writeBufferFatalThreshold` (`NettyRpcServer.java:190-192`). Because it is added last, it is the first outbound handler a `channel.write(...)` reaches, before the response encoder (and before an `SslHandler` when TLS is on, `:177-178`).
3. A handler thread finishes a call: `NettyServerCall.sendResponseIfReady` → `NettyServerRpcConnection.doRespond` → `NettyFutureUtils.safeWriteAndFlush(channel, resp)` (`NettyServerCall.java:52-57`, `NettyServerRpcConnection.java:117-120`, `NettyFutureUtils.java:97-98`). On the event loop, `write()` calls `handleFatalThreshold` (`NettyRpcServerChannelWritabilityHandler.java:64-66`):
   - threshold ≤ 0 → return false, so the write goes ahead (`:88-91`);
   - `outboundBytes` is read (`:94`); the check [`NettyRpcServerChannelWritabilityHandler.java:95`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerChannelWritabilityHandler.java#L95) `if (outboundBytes < fatalThreshold) return false;` lets the write go ahead while the channel is below the limit;
   - otherwise, if the channel is open, it increments `maxOutboundBytesExceeded` (`:100`), logs WARN `"{}: Closing connection because outbound buffer size of {} exceeds fatal threshold of {}"` (`:101-103`), and calls `NettyUnsafeUtils.closeImmediately` (SO_LINGER 0, `unsafe().close`, `NettyUnsafeUtils.java:44-48`). It then fails the current write's promise and calls `resp.done()` on it (`:66-74`).
   - Closing the channel fails and releases every message in its `ChannelOutboundBuffer` (Netty behaviour). The encoder's listener then runs `resp.done()` for each, which returns pool buffers and drops heap buffers.
4. **Outcome when the limit is reached:** the connection is dropped (the client sees a reset or `ConnectionClosedException` and has to reconnect and retry), and the memory pinned by that channel's pending responses is freed. Afterwards `outboundBuffer()` is null, so `getTotalPendingOutboundBytes` returns 0 (`NettyUnsafeUtils.java:56-58`). Later responses for calls still in the queue pass the check, fail at the closed channel and are released.
5. **Overshoot and bypasses:**
   - The check runs *before* the new message is added, so pending can reach `F − 1 + R_max` (F = threshold, R_max = the largest single response). One response has no size limit of its own; a Get of a large row can be hundreds of MiB.
   - It is evaluated only on a write. If F is lowered online below the current pending bytes, nothing happens until the next write on that channel.
   - Responses written from a handler thread wait in the event loop's task queue as `WriteTask`s. There Netty counts only an estimate (the size of an unknown message type plus task overhead), not the response size. A busy event loop can therefore hold more than F of not-yet-encoded responses.
   - Responses being built by handlers, and calls waiting in the call queue, are outside this check.
   - It is per channel: N connections can each hold up to about F.
   - It is disabled at 0, which is the default; at negative values; when watermarks are enabled with F ≤ high; and when `hbase.rpc.server.impl` is `SimpleRpcServer`.

**A4. Other consumers.** Other memory near this path that the key does not govern:
- the `ByteBuffAllocator` pool itself (`hbase.server.allocator.*`, default 30 handlers × 32 × 2 = 1920 buffers × 66,560 B ≈ 122 MiB direct, `ByteBuffAllocator.java:163-186`);
- the request side (`hbase.ipc.max.request.size`, `hbase.ipc.server.max.callqueue.size`, `RpcServer.java:181-196,286,294`);
- Netty's pooled allocator for inbound reads and TLS output (`nettyDirectMemoryUsage`);
- block cache and memstore;
- kernel socket buffers (`tcp_wmem` / `tcp_rmem`), which hold the bytes already handed to the socket;
- the client's own buffers.

**A5. Evidence beyond the source.**
- HBASE-27947 "RegionServer OOM under load when TLS is enabled" (fix version 2.6.0) introduced these watermarks. Its description reports Netty direct memory bursting to ≥ 4 GB and OOM: https://issues.apache.org/jira/browse/HBASE-27947 (read through the REST API).
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestNettyChannelWritability.java:89-106` (`testNettyWritableFatalThreshold`) checks only that the connection closes and the counter goes up when F = 1. It does not measure peak pending bytes.
- Netty 4.1 `ChannelOutboundBuffer.totalPendingWriteBytes()` / close semantics: https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html (HBase uses the shaded Netty from hbase-thirdparty 4.1.14, `pom.xml:682`).
- The HBase reference guide (https://hbase.apache.org/book.html) does not mention the key.

## B. Verification solution

**B1. Claim under test.** With `hbase.server.netty.writable.watermark.fatal = F > 0` (and either backpressure disabled, or F > high), the pending outbound bytes of any single RPC connection never exceed `F + R` (R = size of one response). The first write that finds pending ≥ F closes the connection, and the memory held by its pending responses is released. With F = 0, or F ≤ high while watermarks are on, the same workload's pending bytes grow without bound.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk and work there (never in the shared copy): `RUN=/mydata/<owner>-s4/o49` (local disk, ≥ 15 GB free); `mkdir -p $RUN && rsync -a ~/hbase-2.6.7/ $RUN/src/ && cd $RUN/src`.
- Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestNettyFatalThresholdCap.java`. It must be in package `org.apache.hadoop.hbase.ipc` to reach the package-private `NettyServerRpcConnection` / `RpcResponse`. JUnit 5, the same as `TestNettyChannelWritability`.
- Run: `mvn -pl hbase-server test -Dtest=TestNettyFatalThresholdCap -Dhadoop.profile=3.0`. Default surefire JVM options are enough (heap use < 100 MB).

**B2b. Knobs.** Each run is a fresh `NettyRpcServer` with a distinct name (`o49-<label>`, so its metrics source is separate). R ≈ 65.6 KB, N = 128 responses (≈ 8.39 MB in total).

| label | fatal | low / high | why |
|---|---|---|---|
| `off` | 0 | 0 / 0 | control: no cap, pending must reach N·R |
| `f1m` | 1048576 | 0 / 0 | cap well inside the workload (≈ 16 R) |
| `f4m` | 4194304 | 0 / 0 | a second value, to show the peak follows F |
| `ignored` | 1048576 | 1 / 2097152 | line 254: F ≤ high, so F is reset to 0 |
| `valid-bp` | 1048576 | 1 / 524288 | F > high: cap applies together with backpressure |
| `online` | 0, then 1048576 via `onConfigurationChange` after 32 responses | 0 / 0 | live path through line 262, and the write-time-only check |

Set each with `conf.setInt(NettyRpcServer.CHANNEL_WRITABLE_FATAL_WATERMARK_KEY, F)` (and the LOW/HIGH keys) before the constructor. For `online`, build a copy of the conf with the new F and call `server.onConfigurationChange(conf2)`.

**B2c. Workload.**
- The test's server subclass overrides `createNettyServerRpcConnection` and the connection's `doRespond(RpcResponse resp)` to call `channel.write(resp)` **without a flush** (the same technique as `TestNettyChannelWritability.java:161-175`). Every response then stays in the `ChannelOutboundBuffer`, and pending bytes grow by exactly one encoded response per call, with no socket timing involved.
- `FifoRpcScheduler(conf, 1)`: one handler, so responses are produced one at a time.
- The client is `new NettyRpcClient(conf)` with `hbase.rpc.timeout=5000`. It sends N = 128 async `echo` calls through `TestProtobufRpcServiceImpl.newStub(client, server.getListenerAddress())`, each with `EchoRequestProto.message` = 65,536 × `'a'` (`new String(new char[65536]).replace('\0','a')`) and no cells. Each callback counts down a `CountDownLatch(N)`; callbacks fire with null on failure or timeout. Await ≤ 30 s.
- Arithmetic: R ≈ 65,536 + protobuf/header overhead (≈ 65.55 KB). N·R ≈ 8.39 MB > 4 MiB > 1 MiB, so both caps are crossed.
- For `online`: send 32 calls and wait until 32 samples exist (pending ≈ 2.10 MB), call `onConfigurationChange` with F = 1 MiB, then send the remaining 96.

**B2d. Observables and instruments.**
- (1) The operand itself. In `doRespond`, right after `channel.write(resp)`, record `channel.eventLoop().submit(() -> NettyUnsafeUtils.getTotalPendingOutboundBytes(channel)).get()` into a synchronized `List<Long>`. The task queues behind the `WriteTask`, so each sample is the pending total after that response was (or was not) buffered. Record `max(samples)`, the index of the first 0 after a non-zero value, and `samples.get(0)` (= R).
- (2) `METRICS_ASSERT.getCounter("maxOutboundBytesExceeded", server.metrics.getMetricsSource())` (`MetricsAssertHelper.java:127`).
- (3) `server.getNumOpenConnections()` after the latch.
- (4) The WARN lines in the surefire output (`$RUN/src/hbase-server/target/surefire-reports/*TestNettyFatalThresholdCap-output.txt`): "Closing connection because outbound buffer size of X …" (gives X, the pending value seen by the closing check), "Detected a hbase.server.netty.writable.watermark.fatal value of … ignoring", and "Updated netty outbound write buffer watermarks".
- Not observable here: the heap/direct bytes behind the buffers. The cluster tier covers that.

**B2e. Procedure.**
1. Do the copy and build from B2a.
2. Write the test with one `@Test` per label in B2b. Each test: create the server, `server.start()`, run the workload, collect the observables, print one line `LABEL F R maxPending firstZeroIdx counter openConns`, and call `server.stop()` in `finally`.
3. Run the mvn test command and collect the printed lines and the WARN log lines.
4. `jps` to check that no surefire JVM is left.

**B2f. Predictions** (R ≈ 65.55 KB measured as `samples[0]`; peak = `max(samples)`):

| label | max pending | counter | after the close |
|---|---|---|---|
| `off` | = 128·R ≈ 8.39 MB, monotone, no zero | 0 | — |
| `f1m` | ceil(F/R)·R, i.e. in [1,048,576, 1,048,576 + R); with R = 65,550: 16 responses = 1,048,800 | 1 | samples from index 16 on (the 17th write) are 0; WARN X = peak |
| `f4m` | in [4,194,304, 4,194,304 + R) (64 responses ≈ 4,195,200) | 1 | — |
| `ignored` | ≈ 8.39 MB, like `off` | 0 | WARN from line 255 printed |
| `valid-bp` | as `f1m` | 1 | — |
| `online` | ≈ 32·R ≈ 2.10 MB (above the new F) | 1 | the 33rd write closes; X ≈ 2.10 MB; samples from 33 on are 0; "Updated … fatal=1048576" logged |

The claim is wrong if, in `f1m` / `f4m` / `valid-bp`, the max pending is ≥ F + R, or the counter stays 0 while pending > F.

**B2g. Readings.**

| observation | meaning |
|---|---|
| peak in [F, F+R) for both F, counter 1, `off` reaches N·R | claim holds: the check caps per-channel pending bytes at F + < 1 response |
| peak ≥ F + R, or the counter 0 with peak > F | claim wrong: the check does not bound the operand |
| `off` does not reach N·R | workload broken (responses flushed or lost); redo before judging the capped runs |
| `ignored` capped | line 254 not working as traced (A1 wrong) |
| `online` closes before any write after the change | the check is not write-driven (A3 wrong about bypass 5) |

**B2h. Controls.**
- `off` is the positive control for growth.
- `ignored` checks the line-254 reset.
- Distinct server names keep the counters separate.
- One handler and FIFO sampling exclude reordering.
- No flush means the socket and client speed cannot lower pending bytes, so a cap seen in `f1m` is the check's doing.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, JDK 8 (or 11).
- Distribution: in `$RUN/src` run `mvn clean install -DskipTests -Dhadoop.profile=3.0`, then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`, then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN && mv $RUN/hbase-2.6.7 $RUN/dist`.
- Pseudo-distributed, local filesystem, HBase-managed ZooKeeper. Daemons: HQuorumPeer, HMaster, one HRegionServer (which hosts `hbase:meta` and the test table).
- `$RUN/dist/conf/hbase-env.sh`:
  - `export JAVA_HOME=<jdk8>`
  - `export HBASE_HEAPSIZE=2G`
  - `export HBASE_OFFHEAPSIZE=1G`
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
  - `export HBASE_MANAGES_ZK=true`
- `$RUN/dist/conf/hbase-site.xml`:

| key | value |
|---|---|
| `hbase.cluster.distributed` | `true` |
| `hbase.rootdir` | `file://$RUN/data/hbase` (expanded path) |
| `hbase.tmp.dir` | `$RUN/tmp` |
| `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
| `hbase.unsafe.stream.capability.enforce` | `false` |
| `hbase.server.netty.writable.watermark.fatal` | F (B3b) |

- Leave low/high unset (0). Default ports are 2181, 16000/16010 and 16020/16030. Check them with `ss -ltn`; if one is taken, set `hbase.zookeeper.property.clientPort` / `hbase.master.port` / `hbase.master.info.port` / `hbase.regionserver.port` / `hbase.regionserver.info.port`.
- Disk: < 1 GB data + logs; the build needs ≈ 5–10 GB in `$RUN/src` plus `~/.m2`. Memory: RS 2 GB heap + 1 GB direct; client JVM `-Xmx1g`; host needs ≥ 6 GB free.

**B3b. Knobs.** F ∈ {0 (control), 33554432 (32 MiB), 134217728 (128 MiB), 536870912 (512 MiB, above the workload)}. Workload potential: K·R ≈ 256 MiB. Apply each value online: edit `hbase-site.xml`, then `echo "update_all_config" | $RUN/dist/bin/hbase shell -n`. Confirm with the RS log line `Updated netty outbound write buffer watermarks: low=disabled, high=disabled, fatal=<F>` (it appears whenever the value changes). A restart between values is also fine.

**B3c. Workload.**
- Setup in `hbase shell`: `create 't49','f'`, `put 't49','r','f:q','x'*1048576`, `flush 't49'`. One cell of 1 MiB, so each Get response has R ≈ 1,048,700 B (1 MiB value + ≈ 23 B key/codec + header).
- Client `$RUN/client/SlowReaderGets.java`:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class SlowReaderGets {
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 600000);
    conf.setInt("hbase.client.operation.timeout", 600000);
    int k = Integer.parseInt(a[1]);
    Semaphore sem = new Semaphore(k);
    AtomicLong ok = new AtomicLong(), err = new AtomicLong();
    try (AsyncConnection c = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncTable<?> t = c.getTable(TableName.valueOf(a[0]));
      Get g = new Get(Bytes.toBytes("r"));
      long last = System.currentTimeMillis();
      while (true) {
        sem.acquire();
        t.get(g).whenComplete((r, e) -> { if (e == null) ok.incrementAndGet(); else err.incrementAndGet(); sem.release(); });
        if (System.currentTimeMillis() - last >= 1000) {
          System.out.println(System.currentTimeMillis() + " ok=" + ok + " err=" + err); last = System.currentTimeMillis();
        }
      }
    }
  }
}
```

- Compile: `javac -cp "$($RUN/dist/bin/hbase classpath)" -d $RUN/client $RUN/client/SlowReaderGets.java`.
- Run: `java -Xmx1g -cp "$RUN/client:$($RUN/dist/bin/hbase classpath)" SlowReaderGets t49 256 > $RUN/client.out &`.
- The client keeps K = 256 Gets in flight over its single connection to the RS (`hbase.client.ipc.pool.size` default 1, `AbstractRpcClient.java:192`). K stays below the call-queue length limit (10 × 30 handlers = 300), so there are no `CallQueueTooBig` rejections.
- After 10 s of steady state, freeze the client with `kill -STOP <clientpid>`. The server still holds about K requests that it will answer. Their responses fill the client socket receive buffer and the server send buffer (a few MiB together on loopback) and then pile up in Netty's outbound buffer for that channel: (256 − ≈10)·R ≈ 240 MiB if uncapped. That is above 32 MiB and 128 MiB and below 512 MiB.
- Hold the stop for 60 s, read the instruments, then `kill -CONT` and `kill` the client.

**B3d. Observables and instruments.** Sample each every 2 s from 5 s before the STOP until 60 s after. JMX gauges may lag by up to one metrics period (~10 s), so also take a final steady-state reading at STOP + 45 s.
- RS JMX: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC'`, attributes:
  - `nettyMaxPendingOutboundBytes` (the operand of the largest channel, `NettyRpcServer.java:502-511`)
  - `nettyTotalPendingOutboundBytes`
  - `maxOutboundBytesExceeded`
  - `numOpenConnections`
- `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'` for `ByteBuffAllocatorUsedBufferCount` (pooled direct buffers pinned) and `ByteBuffAllocatorHeapAllocationBytes`.
- RS heap: `jcmd $RSPID GC.run; jstat -gc $RSPID` at STOP + 45 s. Used = `OU + EU + S0U + S1U` (KB); take the baseline the same way before the client starts.
- RS log: `grep 'exceeds fatal threshold' $RUN/logs/hbase-*-regionserver-*.log` gives X, the pending bytes at the closing check. That is the peak, which JMX sampling would miss.
- Client: `$RUN/client.out`, plus the error counter after CONT (> 0 when the connection was dropped).
- Not directly observable: the per-message timing, and the bytes held in kernel socket buffers (`ss -tmi 'sport = :16020'` shows `Send-Q` as a hint).

**B3e. Procedure.**
1. Do the build and config from B3a, then `$RUN/dist/bin/start-hbase.sh`. Check that `jps` shows HMaster, HRegionServer and HQuorumPeer. Set `RSPID=$(jps | awk '/HRegionServer/{print $1}')`.
2. Create the table and data (B3c).
3. For F in 0, 33554432, 134217728, 536870912:
   a. Set F (B3b) and confirm it in the log.
   b. Take the baseline heap reading.
   c. Start the client, wait 10 s, start sampling, `kill -STOP`.
   d. Wait 60 s, collect all readings.
   e. `kill -CONT <pid>; kill <pid>`. Wait 15 s until `numOpenConnections` is back to its baseline.
4. `$RUN/dist/bin/stop-hbase.sh`. Check with `jps` that no HMaster, HRegionServer, HQuorumPeer or `SlowReaderGets` process is left; `kill` any that remain.

**B3f. Predictions** (R ≈ 1,048,700 B; baseline = the pre-client reading):

| F | log X | `maxOutboundBytesExceeded` Δ | `nettyMaxPendingOutboundBytes` at STOP+45 s | `ByteBuffAllocatorUsedBufferCount` at STOP+45 s | RS heap after GC − baseline |
|---|---|---|---|---|---|
| 0 | none | 0 | 200–256 MiB | ≈ 1920 (pool exhausted: 16 buffers per response × 120) | ≈ +(pending − 120 MiB), i.e. ≥ +80 MiB |
| 32 MiB | in [33,554,432, 33,554,432 + R) | 1 | ≈ 0 (connection closed) | ≈ 0 | within ±20 MiB |
| 128 MiB | in [134,217,728, 134,217,728 + R) | 1 | ≈ 0 | ≈ 0 | within ±20 MiB |
| 512 MiB | none | 0 | as for F = 0 | as for F = 0 | as for F = 0 |

The claim is wrong if, for 32 MiB or 128 MiB:
- X ≥ F + R;
- `nettyMaxPendingOutboundBytes` is ever sampled > F + R;
- the counter does not move while pending passes F; or
- the heap and pool stay at F = 0 levels after the close.

**B3g. Readings.**

| observation | meaning |
|---|---|
| F = 0 and 512 MiB reach ≥ 200 MiB pending with heap/pool up; 32/128 MiB close with X in [F, F+R) and memory back to baseline | claim holds: the key caps per-connection pending response memory |
| F = 32 MiB or 128 MiB: pending > F + R, or X ≥ F + R, or no close | claim wrong |
| F = 0 does not exceed 128 MiB pending (positive control did not move) | workload did not stall the channel (the client was not stopped in time, or K too small); not confirmed; raise K (≤ 290) or check `client.out` |
| close happens but heap/pool stay high | the cap acts on the operand but does not release memory (A3 step 3 wrong) |

**B3h. Controls.**
- F = 0 is the positive control: the same workload grows pending memory where no cap binds.
- F = 512 MiB shows that the cap and not the workload decides.
- Baseline heap taken before each run, with a GC before every heap reading.
- `numOpenConnections` shows that only the client channel was dropped.
- Meta and Master channels carry small pending bytes, so `nettyMaxPendingOutboundBytes` is the client channel.

**B4. Risks and cleanup.**
- Everything stays under `$RUN` on local disk; never write into `~/hbase-2.6.7` or shared storage.
- Ports 2181/16000/16010/16020/16030 must be free.
- A SIGSTOPped client must always be continued and killed (`kill -CONT` then `kill`).
- After each tier, check with `jps` that no `HMaster`, `HRegionServer`, `HQuorumPeer`, `SlowReaderGets` or surefire JVM remains.
- `rm -rf $RUN/data $RUN/zk $RUN/tmp` once results are saved.
- Host memory use peaks at about 3 GB (RS) + 1 GB (client).

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerChannelWritabilityHandler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerResponseEncoder.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerRpcConnection.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerCall.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServerFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcScheduler.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/NettyEventLoopGroupConfig.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/NettyUnsafeUtils.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/NettyFutureUtils.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-hadoop-compat/src/test/java/org/apache/hadoop/hbase/test/MetricsAssertHelper.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/ipc/MetricsHBaseServerSourceImpl.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/AbstractRpcClient.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestNettyChannelWritability.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestProtobufRpcServiceImpl.java
- hbase-protocol-shaded/src/main/protobuf/test.proto, test_rpc_service.proto
- hbase-server/pom.xml, pom.xml, conf/hbase-env.sh
- https://raw.githubusercontent.com/apache/hbase/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java (to confirm line numbers at the tag)
- https://issues.apache.org/jira/rest/api/2/issue/HBASE-27947
- https://hbase.apache.org/book.html (searched for the key; not found)
- https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html (cited for API semantics)

## D. Stage-4 feedback

none yet
