# hbase.master.buffer.for.rs.fatals — verification solution  <!-- file: cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MemoryBoundedLogMessageBuffer.java:57`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java#L57) — `while (usage > maxSizeBytes)` in `MemoryBoundedLogMessageBuffer.add(String)` (not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — every message the master keeps from `reportRSFatalError` goes through `add`, which evicts the oldest messages until the tracked size (UTF-8 bytes + 100 per message) is at most `hbase.master.buffer.for.rs.fatals`. The tracked size slightly *overcounts* the real JVM footprint, so the HMaster heap the buffer retains is bounded by the key; the default of 1 MiB is small, but the bound holds. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.master.buffer.for.rs.fatals` (exact key, no placeholder).
- Kind: configuration key (a `long`, in bytes).
- First declared: as a string literal, with no constant, in the `HMaster` constructor:
  [`HMaster.java:499-500`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java#L499-L500)
  `this.rsFatals = new MemoryBoundedLogMessageBuffer(conf.getLong("hbase.master.buffer.for.rs.fatals", 1 * 1024 * 1024));`
  The value is stored as the field `maxSizeBytes` (`MemoryBoundedLogMessageBuffer.java:38,44`), which is
  the limit-side operand at the check.
- `hbase-default.xml` entry: **none**. The key is not in `hbase-common/src/main/resources/hbase-default.xml`
  or in the reference guide sources under `src/main/asciidoc`. Only the Java default applies: `1 * 1024 * 1024` = 1,048,576 bytes (1 MiB).
- Unit: bytes, of the buffer's *estimated* size (see A2).
- Validity: `Preconditions.checkArgument(maxSizeBytes > 0)` (`MemoryBoundedLogMessageBuffer.java:43`). With 0 or a negative
  value, the HMaster constructor throws `IllegalArgumentException` and the master does not start.
- How to set it: `hbase-site.xml` on the master host, or `-Dhbase.master.buffer.for.rs.fatals=…` in
  `HBASE_MASTER_OPTS` (in standalone mode, `HBASE_OPTS`; HBase's `Configuration` does not read JVM system properties, so put it in the
  site file). It is read once in the constructor and never re-read. No `onConfigurationChange` touches it
  (the only occurrences are `HMaster.java:499-500`), so `update_config` has no effect. **A change needs an HMaster restart.**
- Who reads it: the HMaster process only (active or backup; each HMaster builds its own buffer).

**A2. What it caps.** It caps HMaster **on-heap** memory, namely the retained list of recent RegionServer
fatal-error reports (`LinkedList<LogMessage> messages`, `MemoryBoundedLogMessageBuffer.java:40`). Each `LogMessage` holds
the message text as a UTF-8 `byte[]` plus a `long` timestamp (`:89-104`). The value compared against the limit
is `usage`, a running sum of `LogMessage.estimateHeapUsage()` = `message.length + BASE_USAGE`, where
`BASE_USAGE = 100` (`:99,106-108`). In other words, it is the UTF-8 byte length plus a flat 100 bytes per message
for object and list-node overhead.

Real footprint per message on a 64-bit HotSpot JVM with compressed oops: `byte[]` = 16 B header + length,
rounded up to 8; `LogMessage` = 12 B header + 4 B ref + 8 B long = 24 B; `LinkedList$Node` = 24 B. The total is about
`length + 64..71` B, which is less than the estimated `length + 100`. Without compressed oops (heap > 32 GB),
it is about `length + 96..103` B, roughly equal to the estimate. So the real retained heap is at most about `maxSizeBytes`.

**A3. Mechanism.**
1. A RegionServer that aborts sends `ReportRSFatalErrorRequest(server, errorMessage)` to the master
   (`HRegionServer.java:2858-2869`). The message is `"***** ABORTING region server … *****"` plus the cause's stack
   trace. It is sent only if the RS has registered with the master (`rssStub != null`).
2. The master handles it in `MasterRpcServices.reportRSFatalError` (`MasterRpcServices.java:618-627`). It builds
   `msg = sn + " reported a fatal error:\n" + errorText`, logs it with `LOG.warn` and calls `master.rsFatals.add(msg)`
   (`:625`). The handler does not check the sender: the server name is not validated, and nothing prevents an
   unregistered caller from reaching the handler.
3. `add` (`MemoryBoundedLogMessageBuffer.java:52-62`, `synchronized`): it encodes the message to UTF-8 (`:102`), adds the estimate
   to `usage` (`:55`) and appends the message (`:56`). Then comes the check:
   [`MemoryBoundedLogMessageBuffer.java:57`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java#L57)
   `while (usage > maxSizeBytes)`.
   - True: it removes the oldest message from the head (`:58`) and subtracts that message's estimate (`:59`), then checks again.
   - False: the loop exits, and the buffer holds the newest messages whose estimated sum is at most `maxSizeBytes`.
   - When a single message's estimate exceeds the limit, the loop also removes that new message (it is the
     last one left). `usage` ends at 0 and the message is dropped.
   - After `add` returns, `usage <= maxSizeBytes` always holds (the `assert usage >= 0` at `:60` holds too).
     The overshoot is transient: during `add`, the new message is held before older ones are evicted, which is at most one message above the limit.
4. Readers: `dumpTo` (`:67-75`) is used by the master `/dump` servlet section "Recent regionserver aborts"
   (`MasterDumpServlet.java:99-101`). `getMessages` and `estimateHeapUsage` are package-private and used by the test only.
- Bypass: none. `rsFatals` is written only at `MasterRpcServices.java:625`. The field is package-private (`HMaster.java:353`)
  and exposed by `getRegionServerFatalLogBuffer()` (`HMaster.java:3270`), but no other `add` call exists in `src/main`.
- Overshoot: the per-message overhead estimate is a constant. The estimate overcounts on compressed-oops JVMs, so
  the real retained heap is below the limit there. Without compressed oops the estimate and the real footprint are about equal.

**A4. Other consumers.** These are outside the constraint's control:
- Transient, per call: the protobuf request (64 KiB-scale bytes), the Java `String`s `errorText` and `msg`
  (UTF-16 on JDK 8, i.e. 2 bytes per char), and the `byte[]` copy from `getBytes`. These are garbage after the call, and the
  RPC request size is capped separately by `hbase.ipc.max.request.size` (`RpcServer.java:181,196,294`, 256 MiB).
- Disk: every report is also logged with `LOG.warn` (`MasterRpcServices.java:624`). The stock `conf/log4j2.properties`
  layout `%.1000m` truncates each message to 1000 characters (`conf/log4j2.properties:37,54`), and RFA rolls at
  256 MB × 20 backups. Log disk is therefore governed by log4j, not by this key.
- The rest of the HMaster heap (procedures, region states, RPC queues) is not related to this buffer.

**A5. Evidence beyond the source.** The existing unit test `TestMemoryBoundedLogMessageBuffer`
(`hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/TestMemoryBoundedLogMessageBuffer.java:41-56`) adds 1000 short
messages to a 10 KiB buffer and asserts that `estimateHeapUsage() < 10 KiB` and that fewer than 100 messages are kept. No public documentation of the key was found:
it is absent from `hbase-default.xml` and from the reference-guide sources in the tree. No JIRA was relied on.

## B. Verification solution

**B1. Claim under test.** After any number of `reportRSFatalError` calls, the HMaster's RS-fatal buffer keeps only
the newest messages whose estimated size (UTF-8 bytes + 100 each) is at most `hbase.master.buffer.for.rs.fatals`.
The HMaster heap that the buffer retains therefore plateaus at about that value, and it scales with the key.
The claim is wrong if the retained count or retained heap keeps growing with the number of messages sent after
the buffer has filled, or if the plateau does not move when the key changes.

Common workload unit (both tiers): one "fatal report" = server name `fatal-load.example,1,1` (22 chars) plus
`" reported a fatal error:\n"` (25 chars) plus 65,536 ASCII `'x'`. The buffered message is therefore L = 65,583 UTF-8 bytes,
and its estimate is E = 65,683 B. Real footprint per message (compressed oops): 65,600 (byte[]) + 24 + 24 = **65,648 B**.

### B2. Unit tier

**B2a. Environment and build.** Linux, JDK 8, Maven ≥ 3.5. Copy the tree to local disk first
(`rsync -a ~/hbase-2.6.7/ /local/hbase-u/`; never build in the shared copy). In `/local/hbase-u`:
`mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/TestRsFatalsBound.java`. It goes in the same
package so it can call the package-private `getMessages()` and `estimateHeapUsage()`. It uses JUnit 5 like the neighbouring test, with
`@Tag(MiscTests.TAG) @Tag(MediumTests.TAG)`. The JVM options are the surefire defaults (`pom.xml:728,739`: `-Xmx2200m -enableassertions`),
which keeps the `assert` at `:60` live.

> **A1 (stage-4 audit, 2026-12-08, before any reading) — B2a, B2e: build and run on the stage-4 node.** `mvn install` from a
> case copy is not allowed on the shared nodes (it would overwrite `~/.m2`), and `/local` does not exist there. The unit
> tier runs in the per-case copy `pc91:/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1/src`
> made by `copy-source.sh` (rel/2.6.7); the other modules resolve as `2.6.7` from `~/.m2` (node setup build). The test file
> is `harness/TestRsFatalsBound.java`, copied into `hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/`. It is
> tagged `LargeTests` instead of `MediumTests` (HBaseJupiterExtension gives a Medium class a 6-min timeout; a Large class
> 13 min; a mini-cluster arm needs more than 6 min with the heap readings). One surefire JVM per test method, one Maven
> invocation each (`harness/unit-run.sh <method>`):
> `mvn -B -pl hbase-server test -Dtest=TestRsFatalsBound#<method> -Dhadoop.profile=3.0 -DfailIfNoTests=false`, Maven
> online, no `-DargLine` (the surefire JVM gets the default `${hbase-surefire.argLine}`: `-Xmx2200m -Xms1000m
> -enableassertions`, Parallel GC; the test logs heap max, GC, assertions and compressed oops). Methods: `direct` (the three
> limits and the edge case in one JVM), `viaMaster1M`, `viaMaster16M`, `viaMaster256M` (one mini cluster per JVM, so no
> earlier master's buffer can be counted in a later arm). The test does not assert: it prints one `O61 SAMPLE` line per
> sample, and the frozen script `harness/analyze_unit.py` applies the bands of A3 (an in-test assert would stop the arm at
> the first miss and lose the later samples). Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit
> code. Step 5 (`jps`) becomes the leftovers check of A6.

**B2b. Knobs.** `maxSizeBytes` / `hbase.master.buffer.for.rs.fatals` ∈ {1,048,576 (default, 1 MiB);
16,777,216 (16 MiB); 268,435,456 (256 MiB, positive control: larger than the whole workload, so nothing is evicted)}.
- Method `direct`: set through the constructor argument.
- Method `viaMaster`: set with `TEST_UTIL.getConfiguration().setLong("hbase.master.buffer.for.rs.fatals", v)` before
  `startMiniCluster(1)`. One cluster is started per value, with a fresh `HBaseTestingUtility` each time.

**B2c. Workload.** N = 2,000 fatal reports of the unit above. That is 2,000 × 65,683 = 131,366,000 B (≈125.3 MiB) estimated,
far above 1 MiB and 16 MiB, and below 256 MiB. Expected retained count k = min(N, ⌊limit / 65,683⌋):
- 1 MiB: ⌊1,048,576 / 65,683⌋ = 15 (15 × 65,683 = 985,245 ≤ 1,048,576 < 16 × 65,683 = 1,050,928).
- 16 MiB: ⌊16,777,216 / 65,683⌋ = 255 (255 × 65,683 = 16,749,165).
- 256 MiB: 2,000 (no eviction).

The workload is sent in 8 waves of 250 reports, with a sample after each wave. An edge case is also added: one
report whose estimate is larger than the limit (with limit = 1 MiB, a 2 MiB payload). It is expected to empty the buffer.

**B2d. Observables and instruments.**
- `buf.estimateHeapUsage()` (the check's operand `usage`) and `buf.getMessages().size()`, sampled after each wave.
- Whether the *first* and *last* messages are retained, read with `dumpTo` into a `StringWriter`. Each payload gets
  a unique tag `#<i>#` in its first characters; the length is kept constant by trimming the same number of `'x'`.
- Real heap: `MemoryMXBean.getHeapMemoryUsage().getUsed()`, read after `System.gc()` ×3 with a 200 ms sleep, once before the
  first wave and after each wave. The buffer is kept strongly reachable. This is a noisy reading, of ±1-2 MiB.
- `viaMaster`: `TEST_UTIL.getMiniHBaseCluster().getMaster().getRegionServerFatalLogBuffer()` gives the same two numbers. The workload
  goes through `master.getMasterRpcServices().reportRSFatalError(null, req)` with
  `req = ReportRSFatalErrorRequest.newBuilder().setServer(ProtobufUtil.toServerName(ServerName.valueOf("fatal-load.example",1,1))).setErrorMessage(payload).build()`.
  This tests the key → constructor wiring and the exact `msg` prefix.
- Cannot be observed directly: the real per-object size. It is inferred from the heap delta divided by the count.

> **A2 (stage-4 audit, 2026-12-08, before any reading) — B2d: instruments, warm-up and sample order.**
> - **Real heap** is read with the shared measurement library, `experiments/measure-lib/jvm.py live-heap <pid> --classes
>   'org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage'` (GC.run + GC.run_finalization +
>   `GC.class_histogram` Total), run by the test on its own JVM pid while the test thread waits for it, so the workload is
>   quiescent. It replaces `MemoryMXBean` after `System.gc()`, which counts TLABs/eden (HBase orders 16 and 26: +13 MiB).
>   Resolution: the histogram counts live objects exactly; in the pre-freeze instcheck the same surefire JVM read the same
>   Total ±2 KB between two readings with no work in between. The same histogram gives the **live `LogMessage` instance
>   count**, an exact heap-side reading of the retained message count.
> - **`dumpTo`** is read through a streaming scanner (`TagScanner`, keeps only the current line's first 120 chars): number of
>   messages (lines containing ` reported a fatal error:`), first and last payload tag. The full dump text is never held,
>   so it cannot inflate the heap reading (at 256 MiB it would be ≈ 260 MB of chars).
> - **Sample** (after every wave and at wave 0): `getMessages().size()`, `estimateHeapUsage()`, the dump scan, then the live
>   heap. `heapDelta` = Total − the arm's baseline Total (read just before wave 0). The test also tracks
>   `maxUsageAfterAdd`, the largest `estimateHeapUsage()` read right after any `add` since the baseline.
> - **Warm-up before every baseline** (order 7: a fresh JVM's first baseline carried 8–9 MB that was freed later).
>   `direct`: a discarded arm on a separate 1 MiB buffer (50 reports of the full payload, then dropped) and two heap readings
>   (the first starts the attach listener). `viaMaster`: 64 reports with a 1,024-char payload (tags `#w0#`…`#w63#`)
>   through `reportRSFatalError` into the master's buffer, one dump scan and two heap readings; these warm-up messages stay in
>   the buffer and are in the model (A3).
> - **Edge case** (B2c) after the three `direct` arms: a fresh 1 MiB buffer, 250 reports (tags `#e<i>#`), then one report
>   with a 2 MiB payload; counts and usage before and after.
> - **Wiring:** each arm logs the buffer's `maxSizeBytes` field (reflection). `viaMaster` reads the master's buffer with
>   `getRegionServerFatalLogBuffer()` and sends through `getMasterRpcServices().reportRSFatalError(null, req)` as filed.
> - `viaMaster` heap is **recorded only**: the mini cluster (master, RegionServer, ZooKeeper, HDFS) runs in the same JVM and
>   its background work is not part of the claim; the master's buffer is measured there by count, usage, dump and live
>   instances, and its heap by the cluster tier.

**B2e. Procedure.**
1. Write `TestRsFatalsBound` with the two methods. Each loops over the three limits and the 8 waves. It prints one line per
   sample, `limit,wave,sent,count,usage,heapUsedDelta`, and asserts the predictions of B2f.
2. `cd /local/hbase-u && mvn -pl hbase-server test -Dtest=TestRsFatalsBound#direct -Dhadoop.profile=3.0`
3. `mvn -pl hbase-server test -Dtest=TestRsFatalsBound#viaMaster -Dhadoop.profile=3.0`
4. Keep the stdout from `hbase-server/target/surefire-reports/…-output.txt`.
5. Run `jps` and check that no `surefire` JVM is left over.

**B2f. Predictions.** These are stated before any run. Sampled after wave w (sent = 250·w):

| limit | count after each wave | `usage` after each wave | heap delta (after GC) vs start |
|---|---|---|---|
| 1 MiB | 15 at every wave | 985,245 at every wave | < 2 MiB at every wave, flat |
| 16 MiB | 250 after w=1, then 255 at w ≥ 2 | 16,420,750 at w=1, then 16,749,165 | ≈ 15.7 MiB at w=1, then ≈ 16.0 MiB, flat (±2 MiB) |
| 256 MiB | 250·w | 16,420,750·w | ≈ 15.65·w MiB (65,648 × 250 × w), linear to ≈ 125 MiB |

Further predictions:
- Retained messages are always the newest: the last tag is `#1999#`, and the first retained tag is `#1985#` for 1 MiB and `#1745#` for 16 MiB.
- `usage ≤ limit` after every call.
- Oversize edge case: after the 2 MiB report, `count = 0` and `usage = 0`.
- `viaMaster` gives the same counts and usages as `direct`, because the prefix is identical.
- The claim is wrong if count or usage grows past the k values above for 1 MiB or 16 MiB, or if the heap delta keeps rising across waves for those limits.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| 1 MiB and 16 MiB: count and usage reach k and stay flat across waves; heap delta flat; 256 MiB grows linearly | Claim confirmed at the mechanism level |
| count or usage keeps rising with `sent` at 1 MiB or 16 MiB | Claim refuted: the check does not bound the buffer |
| usage ≤ limit but heap delta grows across waves at 1 MiB or 16 MiB | The estimate understates the real footprint, or something else retains messages; claim refuted for real heap |
| heap delta per retained message much larger than 65,648 B (for example 2×) | The estimate undercounts; the cap holds in shape but at a different scale; record the factor |
| 256 MiB control does not grow | Workload or heap measurement broken; not confirmed |
| `viaMaster` counts differ from `direct` | The key is not reaching the buffer (wiring problem); claim not confirmed for the key |

> **A3 (stage-4 audit, 2026-12-08, before any reading) — B2f, B2g: exact model and frozen bands (unit).**
> Predictions come from `harness/model.py`, an exact re-implementation of `add` (`:52-62`) with E = UTF-8 length + 100 and
> the JVM footprint F = align8(16 + length) + 24 (`LogMessage`) + 24 (`LinkedList$Node`) = **65,648 B** per 65,583-byte
> message (compressed oops; 1,136 B per 1,071-byte warm-up message). For `direct` it gives exactly the filed numbers
> (1 MiB: 15 / 985,245 from wave 1; 16 MiB: 250 / 16,420,750 at w = 1, then 255 / 16,749,165; 256 MiB: 250·w, first tags
> `#1985#` / `#1745#` / `#0#`, last `#250w−1#`; edge 15 / 985,245 → 0 / 0). For `viaMaster` the 64 warm-up messages
> (64 × 1,171 = 74,944 B) are in the buffer at wave 0, so the counts differ from `direct` until they are evicted: 1 MiB
> w0 64, then 15; 16 MiB w1 **314** (usage 16,495,694; first `#w0#`), then 255; 256 MiB 64 + 250·w. "viaMaster gives the
> same counts as direct" is replaced by "viaMaster gives the model's counts".
> **Bands** (every one stated with its resolution; `analyze_unit.py`, frozen):
> 1. count, usage, dump count, first and last tag, live `LogMessage` instances = model, exactly, at every wave (exact
>    readings), both methods; warm-up count and usage = model (`viaMaster`).
> 2. usage ≤ limit at every sample and `maxUsageAfterAdd` ≤ limit (w ≥ 1), both methods.
> 3. `direct` heapDelta = model footprint delta (k × 65,648 B) **± 1 MiB** at every wave (w ≥ 1). Allowance: the reading
>    resolution measured before the freeze is ≤ 2 KB; 1 MiB also covers class loading and the `ProcessBuilder`/pipe
>    machinery of the reading itself, and keeps the three arms ≥ 14 MiB apart at their plateaus.
> 4. `viaMaster` the key reaches the buffer: `maxSizeBytes` field = the key.
> 5. edge case = (15, 985,245, 0, 0).
> 6. Positive control (any arm whose limit is above the whole workload's estimate: here 256 MiB): count at w8 ≥ 2,000 and,
>    for `direct`, heapDelta at w8 ≥ 100 MiB (for `viaMaster`, live instances at w8 ≥ 2,000).
> 7. Capped arms (1 and 16 MiB): count at w8 ≤ count at w2 and (`direct`) heapDelta(w8) − heapDelta(w2) ≤ 1 MiB.
> JVM preconditions (else **Not confirmed**): assertions on, compressed oops on (the footprint model assumes them).
> **Rows** (replace B2g's "meaning" column with these verdicts, applied in this order):
> | Readings | Verdict |
> |---|---|
> | a sample, `START`/`END`/`ARM`/`EDGE` line missing, NA or malformed; a JVM precondition fails; the control (band 6) did not grow; `viaMaster` field ≠ key (band 4) | **Not confirmed** (workload/instrument broken, or the key does not reach the buffer) |
> | band 2 or band 7 fails (usage above the limit, count growing after the fill, or `direct` heap growing across waves at 1 or 16 MiB) | **Refuted** (the check does not bound the buffer, or the real heap is not bounded) |
> | every band passes | **Confirmed — caps** |
> | otherwise (e.g. heap per retained message off by more than the allowance, as in the filed "much larger than 65,648 B" row: the cap holds in shape at another scale; the factor is recorded) | **Partial** |

**B2h. Controls.**
- The 256 MiB positive control shows that the same workload and instrument do move heap and count when no eviction binds.
- The `direct` and `viaMaster` pair separates the class's behaviour from the key wiring.
- Message tags show that FIFO eviction keeps the newest messages, rather than the count being capped by some other effect.
- GC before every heap reading removes garbage left by the transient Strings and protobufs.
- The baseline heap is read before the first wave.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host with ≥ 4 GB free RAM and ≥ 5 GB free local disk, running JDK 8.
1. Build in a local copy: `rsync -a ~/hbase-2.6.7/ /local/hbase-b/`, then `cd /local/hbase-b`, then
   `mvn clean install -DskipTests -Dhadoop.profile=3.0` and `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
2. Unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/local/hb/hbase-2.6.7`.
3. Mode: **standalone**. One JVM, `HMaster`, runs master, RS and ZooKeeper on the local filesystem; this is enough because the buffer lives
   in the master. Optional: run it pseudo-distributed instead, so the HMaster heap is measured in its own JVM.
   - `conf/hbase-env.sh`: `export HBASE_HEAPSIZE=1g`, `export HBASE_LOG_DIR=/local/hb/logs`, `export HBASE_PID_DIR=/local/hb/pids`.
   - `conf/hbase-site.xml`: `hbase.cluster.distributed=false`, `hbase.rootdir=file:///local/hb/root`,
     `hbase.tmp.dir=/local/hb/tmp`, `hbase.zookeeper.property.dataDir=/local/hb/zk`,
     `hbase.unsafe.stream.capability.enforce=false`, and the knob `hbase.master.buffer.for.rs.fatals`.
   - Ports: 16000 (master RPC), 16010 (master UI), 16020/16030 (RS), 2181 (ZK). Check they are free first with `ss -ltn`.
4. Load driver `RsFatalLoad.java` in `/local/hb/driver/`. It uses the internal RPC stub, the same one the RS uses (`HRegionServer.java:3047-3049`):
   ```java
   Configuration conf = HBaseConfiguration.create();
   try (Connection c = ConnectionFactory.createConnection(conf); Admin a = c.getAdmin()) {
     ServerName master = a.getMaster();
     String cid = a.getClusterMetrics(EnumSet.of(ClusterMetrics.Option.CLUSTER_ID)).getClusterId();
     try (RpcClient rc = RpcClientFactory.createClient(conf, cid)) {
       RegionServerStatusService.BlockingInterface stub = RegionServerStatusService.newBlockingStub(
         rc.createBlockingRpcChannel(master, User.getCurrent(), 60000));
       HBaseProtos.ServerName sn = ProtobufUtil.toServerName(ServerName.valueOf("fatal-load.example", 1, 1));
       for (int i = from; i < to; i++) {            // args: from to payloadBytes
         String tag = "#" + i + "#";
         String p = tag + repeat('x', payload - tag.length());
         stub.reportRSFatalError(null, ReportRSFatalErrorRequest.newBuilder()
           .setServer(sn).setErrorMessage(p).build());
       }
     }
   }
   ```
   The imports are `org.apache.hadoop.hbase.shaded.protobuf.generated.{RegionServerStatusProtos.*, HBaseProtos}`,
   `org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil`, `org.apache.hadoop.hbase.ipc.{RpcClient,RpcClientFactory}`,
   `org.apache.hadoop.hbase.security.User` and `org.apache.hadoop.hbase.client.*`.
   Compile: `javac -cp "$(/local/hb/hbase-2.6.7/bin/hbase classpath)" -d /local/hb/driver RsFatalLoad.java`.
   Run: `java -cp "$(/local/hb/hbase-2.6.7/bin/hbase classpath):/local/hb/driver" RsFatalLoad <from> <to> 65536`.
   This is not one of the normal client tools (shell, pe, ltt), because no client-facing API produces RS fatal reports. The driver sends exactly the RPC a real
   aborting RS sends. Real aborts each send only a few KB, so filling 1 MiB would take dozens of RS crashes.

> **A4 (stage-4 audit, 2026-12-08, before any reading) — B3a, B3e: runbook on the stage-4 node.** No build: the node's
> setup build (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, rel/2.6.7, `-Dhadoop.profile=3.0`) is copied to the run folder
> (`$R/hbase`, `$R` = `/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2-run1`); all data under
> `$R` (never `/local`, never `/proj`). `harness/cluster-run.sh <limit> <session>` runs one session:
> - Fresh data dirs per session (`$R/data/<session>/{tmp,root,zk}`), a conf dir per session with the filed
>   `hbase-site.xml` properties and the knob; `HBASE_HEAPSIZE=1g`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` exported (same effect as
>   the filed `hbase-env.sh` lines); `HBASE_OPTS` unset, so the master runs the shipped JDK 8 GC (CMS); default ports
>   2181/16000/16010/16020/16030, checked free first (`jvm.py leftovers`).
> - Standalone mode with `bin/start-hbase.sh` / `bin/stop-hbase.sh` (standalone needs no ssh). Ready = the master log's
>   `Master has completed initialization` (`jvm.py wait-log`, ≤ 240 s), replacing `hbase shell` `status`.
> - Driver `harness/RsFatalLoad.java` as filed, compiled against `bin/hbase --internal-classpath classpath`, plus: an optional
>   tag prefix, an optional `newClientPerCall` flag (warm-up only: each call on its own new `RpcClient`, i.e. its own TCP
>   connection) and one `O61LOAD … ok= fail=` summary line.
> - **Warm-up** (before the baseline): 64 reports with a 1,024-char payload (tags `#w0#`…`#w63#`), each on a new connection,
>   then two live-heap readings. The pre-freeze instcheck showed the master's live heap growing ≈ 245 KB per wave with
>   nothing retained by the buffer: each new client connection started one more of the master's Netty event-loop threads
>   (+10 `FastThreadLocalThread`, their `PoolThreadCache`s and jctools queues between waves 2 and 6), independent of the
>   knob. 64 connections start the event loops (2 × 32 cores) before the baseline.
> - Fixed schedule: wave w = `RsFatalLoad (w−1)·250 w·250 65536` (synchronous calls; the driver exits when the master has
>   handled every report), then the sample at once (replaces "~1 minute between waves").
> - Sessions, in this order: `C1M-a`, `C16M-a`, `C256M-a`, `C1M-b`, `C16M-b`, `C256M-b` (B3e step 6, "repeat each value
>   twice"), then `K0` (key = 0, recorded only, A5). Each ends with `stop-hbase.sh`, a wait on the JVM pid itself
>   (`jvm.py wait-exit`) and `jvm.py leftovers` on the five ports.

**B3b. Knobs.** `hbase.master.buffer.for.rs.fatals` ∈ {1048576, 16777216, 268435456 (positive control)}, set in
`conf/hbase-site.xml`. Each value needs a full `stop-hbase.sh` / `start-hbase.sh`; online `update_config` does not apply (A1).
One more run with the key set to `0` checks that the master refuses to start (`IllegalArgumentException`, A1).

**B3c. Workload.** As in B2c: N = 2,000 reports of 65,536-byte payloads, in 8 waves of 250
(`RsFatalLoad 0 250 65536`, `RsFatalLoad 250 500 65536`, …). That is ≈125 MiB estimated in total, well within the 1 GiB heap. Each wave
takes seconds. Allow ~1 minute between waves for sampling.

**B3d. Observables and instruments.** The PID is that of the `HMaster` JVM, from `jps`.
- `jcmd <pid> GC.class_histogram | grep -E 'MemoryBoundedLogMessageBuffer\$LogMessage|^ *[0-9]+: .* \[B'`.
  This forces a full GC, so it shows live objects only. It gives the `LogMessage` instance count (the retained count k) and the total live `byte[]` bytes.
- `jcmd <pid> GC.run; jstat -gc <pid>` gives old-gen used (`OU`) and total used. One sample is taken after each wave, plus a baseline before wave 1.
- `curl -s http://localhost:16010/dump | sed -n '/Recent regionserver aborts/,/^Logs/p' | grep -c 'reported a fatal error'`
  gives the retained count as the master shows it. Also grep for the first and last `#i#` tags.
- `du -sh /local/hb/logs` checks the log disk side effect (A4).
- Cannot be observed directly: `usage` itself, which is not exposed by JMX. It is derived as count × 65,683.

**B3e. Procedure.** For each knob value:
1. Edit `hbase-site.xml`, run `bin/start-hbase.sh`, and wait until `hbase shell` reports `status` with 1 live server.
2. Take a baseline: `jcmd GC.class_histogram` (LogMessage count 0), and `jcmd GC.run` + `jstat -gc` (record OU and used heap).
3. For w = 1..8: run `RsFatalLoad (w-1)*250 w*250 65536`, then sample the histogram, jstat and the `/dump` count.
4. Check the `/dump` first and last tags. Run `du -sh /local/hb/logs`.
5. Run `bin/stop-hbase.sh` and check that `jps` shows no `HMaster`.
6. Repeat each value twice.

**B3f. Predictions.** These are stated before any run. Per value, after wave w:

| limit | LogMessage live count | `/dump` count | live heap growth vs baseline (after full GC) |
|---|---|---|---|
| 1 MiB | 15, every wave | 15 | ≤ ~2 MiB (15 × 65,648 ≈ 0.94 MiB + noise), flat over waves |
| 16 MiB | 250, then 255 | same | ≈ 15.7 MiB, then ≈ 16.0 MiB (255 × 65,648 = 16.74 MB), flat ±3 MiB |
| 256 MiB | 250·w | same | ≈ 15.65·w MiB, reaching ≈ 125 MiB at w = 8 |

Further predictions:
- The difference in live `byte[]` bytes between 1 MiB and 256 MiB at w = 8 is ≈ 1985 × 65,600 ≈ 124 MiB.
- The last retained tag is `#1999#`.
- Log dir growth is ≈ 2,000 × ~1.1 KB ≈ 2 MB, independent of the knob.
- The key set to 0: the master fails to start.
- The claim is wrong if, at 1 MiB or 16 MiB, the count or live heap keeps rising from wave to wave.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| 1 MiB / 16 MiB counts flat at 15 / 255, live heap flat; 256 MiB grows ~15.6 MiB per wave | Claim confirmed: the key caps the retained HMaster heap |
| Counts at 1 MiB / 16 MiB rise with waves | Claim refuted |
| Counts flat but live heap at 1 MiB / 16 MiB rises per wave | Messages or their copies are retained elsewhere, outside the cap; the cap does not govern real heap; claim refuted for actual usage |
| Plateau heap ≫ k × 65,648 (for example > 2×) | The estimate understates the footprint; the cap binds at a different scale; record the factor |
| 256 MiB control flat, or LogMessage count 0 at every value | The driver did not reach the master (check driver errors and master log for `reported a fatal error`); not confirmed |
| Master does not start with the key set to 0 | Confirms the `Preconditions` path (A1) |

> **A5 (stage-4 audit, 2026-12-08, before any reading) — B3d, B3f, B3g: instruments and frozen bands (cluster).**
> - **Live heap and retained count:** `jvm.py live-heap <HMaster pid> --classes '…MemoryBoundedLogMessageBuffer$LogMessage'`
>   after the warm-up (wave 0 = baseline) and after every wave: histogram Total and live `LogMessage` instances. It replaces
>   `jcmd GC.run; jstat -gc` (OU after a GC still holds floating garbage under CMS) and the grep of `[B` (shared with
>   every other byte array). dHeap(w) = Total(w) − Total(0).
> - **`/dump` once per session, after the wave-8 heap reading.** The pre-freeze instcheck found that only the first `/dump`
>   of a master process works: `StateDumpServlet.getRedactedConfiguration` (`:73-87`) writes `******` into the master's
>   *live* `Configuration` for every sensitive key, and `hadoop.security.sensitive-config-keys` matches its own pattern list
>   (Hadoop 3.4.3 `core-default.xml`), so every later `/dump` throws `PatternSyntaxException: Dangling meta character '*'`
>   in `ConfigRedactor.<init>` and prints nothing of the buffer. The per-wave count therefore comes from the live
>   instances; `/dump` gives the count and first/last tags at wave 8 (the plateau). Parsed from the
>   `Recent regionserver aborts:` section up to the `Logs` line.
> - **Model** (`harness/model.py`, as A3) with the 64 warm-up messages in the buffer: 1 MiB 64 at w0, then 15;
>   16 MiB 314 at w1, then 255; 256 MiB 64 + 250·w. Footprint delta vs w0: 1 MiB 984,720 − 72,704 = 912,016 B;
>   16 MiB 16,412,000 at w1, then 16,667,536 B; 256 MiB 16,412,000·w B.
> - **Bands** (`analyze_cluster.py`, frozen), per session:
>   1. live `LogMessage` instances = model, exactly, at every wave (exact reading);
>   2. dHeap(w) = model footprint delta **± 2 MiB** (w ≥ 1). Allowance: without the 64-connection warm-up the master
>      grew ≈ 245 KB per wave from new event-loop threads (instcheck IC2-4M); with it the pre-freeze sessions PF-4M and
>      PF-64M read dHeap − model = +12.6 KB, +25 KB, … (≤ 2 driver connections per wave, CMS/histogram noise; idle readings
>      5 s apart agreed within 20 KB). 2 MiB is ≈ 20 × the residual drift over 8 waves, covers one missed event-loop start per
>      connection of the session (≈ 18 × 120 KB), and keeps the 1 MiB and 16 MiB plateaus ≥ 11 MiB apart;
>   3. capped sessions (1 and 16 MiB): instances(w8) ≤ instances(w2) and dHeap(w8) − dHeap(w2) ≤ 2 MiB;
>   4. control session (limit above the workload, 256 MiB): instances(w8) ≥ 2,000 and dHeap(w8) ≥ 100 MiB;
>   5. `/dump` at w8: count, first and last tag = model;
>   6. validity: every driver line `ok` = calls sent, `fail` = 0.
> - **Recorded only** (not needed by B1): log-directory growth, `/dump` bytes, the plateau factor dHeap/model, the B3f
>   "difference in live `byte[]` between 1 MiB and 256 MiB" (it follows from bands 2 and 4), and the key = 0 session
>   (`K0`: whether the master exits with `IllegalArgumentException`).
> - **Rows** (applied in this order): a session, sample, `/dump` or driver line missing/NA/malformed, a driver failure, or the
>   control not growing → **Not confirmed**; band 3 fails (count or heap rising after the fill at 1 or 16 MiB) →
>   **Refuted**; every band passes → **Confirmed — caps**; otherwise (e.g. a plateau far from k × 65,648 B; the factor is
>   recorded) → **Partial**. B3g's rows map onto these: "counts flat at 15 / 255, heap flat, 256 MiB grows" = Confirmed;
>   "counts rise" and "counts flat but heap rises" = Refuted; "plateau ≫ k × 65,648" = Partial; "control flat / count 0" =
>   Not confirmed; "master does not start with 0" = recorded only.

**B3h. Controls.**
- The 256 MiB positive control: the same driver and instruments, with no eviction, must show linear growth.
- The baseline is taken after startup with no load. Full GC before every reading removes transient RPC garbage.
- The `LogMessage` instance count isolates this buffer from other `byte[]` users.
- The `/dump` count is an independent read path through `dumpTo`.
- Repeating each value twice controls for GC noise.
- Standalone hosts the RS in the same JVM. No user tables are written, so memstore and block cache stay near empty and are identical across values.

**B4. Risks and cleanup.**
- Disk: the unit tier needs only `target/`. The cluster tier uses `/local/hb/{root,tmp,zk,logs,pids}`, with logs ≈ 2-5 MB per run; all of it is local disk.
  Nothing goes to shared storage. Never build in the shared source copy.
- Memory: the master heap is 1 GiB. The 256 MiB control retains ≈125 MiB, which fits.
- Ports: 16000/16010/16020/16030/2181. Do not run if another HBase or ZK on this host uses them.
- Cleanup: run `bin/stop-hbase.sh`. If `jps` still shows `HMaster`, run `kill <pid>`, and `kill -9` only if needed. Check that `jps` shows no
  `HMaster`, `HRegionServer`, `HQuorumPeer` or surefire JVM. Then `rm -rf /local/hb/{root,tmp,zk,pids}` and keep `logs` as evidence.
- The driver sends fake RS fatal reports, which appear only in the master log and `/dump`. They do not affect cluster state (A3: the handler only logs and buffers).

> **A6 (stage-4 audit, 2026-12-08, before any reading) — B4: paths and cleanup.** Everything runs under the run folder `$R`
> on `pc91` (source copy, distribution copy, data, logs, driver). After the run: no java process of this user, nothing on
> the five ports (`jvm.py leftovers`), and the run folder trimmed (source copy, distribution copy, data dirs, `target/`
> deleted; logs, conf, harness and readings kept; surefire output gzipped).

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java
hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/TestMemoryBoundedLogMessageBuffer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (lines 353, 490-510, 3270)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (lines 352-360, 395, 528, 610-632)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/http/MasterDumpServlet.java (lines 85-110)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMasterCommandLine.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/LocalHBaseCluster.java (lines 62, 129-132)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 970-980, 2820-2895, 3035-3055)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (lines 181, 196, 294)
hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcClientFactory.java (lines 50-103)
hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcClient.java (line 69)
hbase-client/src/main/java/org/apache/hadoop/hbase/shaded/protobuf/ProtobufUtil.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/ServerName.java (lines 215-240)
hbase-common/src/main/resources/hbase-default.xml (grep: key absent; master ports)
conf/hbase-env.sh, conf/log4j2.properties
bin/hbase-daemon.sh (lines 140-180)
pom.xml (JUnit 5 version, surefire argLine and Xmx)
src/main/asciidoc (grep: key absent)

## D. Stage-4 feedback

**2026-12-08 — stage 4 run 1** (results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md`;
node `pc91`; frozen version = this file after amendments A1–A6, sha256 `8b97b53a06946802a8085eb9f47ff4c79fe6f14cd9de5c8addede61b45740e0b`,
frozen before this section was written).
- **Unit (B2): Confirmed — caps.** `direct` and through a mini-cluster master: 15 / 255 messages at 1 / 16 MiB from the
  fill on (usage 985,245 / 16,749,165), the newest kept; live heap k × 65,648 B within 0.7–10 KB; 256 MiB control linear
  to 2,000 messages / 131.3 MB; key → `maxSizeBytes` wiring and the oversize edge case (→ 0 / 0) as predicted.
- **Cluster (B3): Confirmed — caps.** Standalone HMaster (1 GiB, CMS), each value twice: live `LogMessage` 15 / 255 flat,
  retained live heap 0.92–1.27 MB / 16.4–17.0 MB flat, 256 MiB control 2,064 messages / 131.5–131.6 MB; `/dump` shows the
  newest 15 / 255 / 2,064. Key = 0: the master fails to start with `IllegalArgumentException` (recorded only).
- **Effect:** caps. **Outcome class:** true positive (estimate `positive`).
- Amendments A1–A6 (runbook on the stage-4 nodes, TLAB-free heap instrument, exact model with a warm-up, `/dump` once per
  master process, stated allowances) were made by the stage-4 audit before any reading; the claim (B1) is unchanged.
- Notes for stage 3: the real footprint is 65 B over the message bytes on a compressed-oops JVM (estimate charges 100 B);
  `/dump` can be read only once per master process (redaction bug); the shipped `%.1000m` log pattern keeps the *last*
  1,000 characters of each report, so section A4 ("Other consumers") is right about the log size but the logged text loses the server name.
