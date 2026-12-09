# hbase.master.buffer.for.rs.fatals — verification solution  <!-- file: cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given: [`MemoryBoundedLogMessageBuffer.java:44`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java#L44) (`this.maxSizeBytes = maxSizeBytes;` in the constructor; this line is an assignment, the line above it, :43, only checks `maxSizeBytes > 0`). Main enforcement point used for naming: the loop condition `while (usage > maxSizeBytes)` in `add`, [`MemoryBoundedLogMessageBuffer.java:57`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java#L57) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the only instance of the buffer (the HMaster's store of region-server fatal-error reports) evicts the oldest messages until its estimated size is `<=` the key's value, and its estimate (UTF-8 bytes + 100 per message) is at least the real retained heap per message on a 64-bit JVM, so the retained heap stays at or below the configured bytes. The default is only 1 MiB, but the key accepts any positive long. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.master.buffer.for.rs.fatals` (exact key, no placeholder).
- Kind: configuration key. It is first declared as a string literal at the only place it is read,
  [`HMaster.java:500`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java#L500)
  (`conf.getLong("hbase.master.buffer.for.rs.fatals", 1 * 1024 * 1024)`). There is no named constant.
  The value is passed to the constructor parameter `maxSizeBytes` (`MemoryBoundedLogMessageBuffer.java:42`) and stored in the field
  `maxSizeBytes` (`MemoryBoundedLogMessageBuffer.java:38`, `:44`).
- `*-default.xml`: none. The key is not in `hbase-common/src/main/resources/hbase-default.xml`, and nothing else in the
  tree mentions it (checked with grep over `*.java`, `*.xml`, `*.adoc`, `*.md`). So the Java default always applies.
- Unit: bytes, as the buffer estimates them (see A2).
- Default: `1 * 1024 * 1024` = 1,048,576 bytes, from the Java literal only.
- Valid range: `Preconditions.checkArgument(maxSizeBytes > 0)` (`MemoryBoundedLogMessageBuffer.java:43`). A value `<= 0` throws
  `IllegalArgumentException` in the `HMaster` constructor (`HMaster.java:486`, `:499-500`), so the master does not start.
  There is no upper bound.
- How to set it: `hbase-site.xml` on the master host (or `-Dhbase.master.buffer.for.rs.fatals=<n>` in `HBASE_MASTER_OPTS`).
  It is read once, in the `HMaster` constructor. `HMaster.onConfigurationChange` (`HMaster.java:4398-4410`) does not
  rebuild `rsFatals`, so `update_config` has no effect. A change needs a **master restart**. A restart also empties the buffer, because the buffer exists only in memory.
- Read by: the HMaster process only (active or backup; each master builds its own buffer).

**A2. What it caps.** HMaster JVM heap, specifically the in-memory list of fatal-error reports that region servers send
(`HMaster.rsFatals`, `HMaster.java:353`). The value compared against the limit is the field `usage`
(`MemoryBoundedLogMessageBuffer.java:39`), the sum over retained messages of
`LogMessage.estimateHeapUsage() = message.length + BASE_USAGE` (`:106-108`), where `message` is the UTF-8 encoding of
the text (`:102`) and `BASE_USAGE = 100` (`:99`).

Real retained heap per message on a 64-bit HotSpot JVM:
- With compressed oops (heap < 32 GB):
  - `byte[]`: 16-byte header + length, rounded up to 8.
  - `LogMessage`: 12-byte header + 4-byte reference + 8-byte `long` = 24 bytes.
  - `LinkedList.Node`: 12-byte header + 3 × 4-byte references, rounded up to 8 = 24 bytes.
  - Total: about length + 64 to 71 bytes.
- Without compressed oops: about length + 96 to 103 bytes.

In the normal case the estimate is therefore at or slightly above the real size. Only with uncompressed oops and the worst-case padding can it fall up to 3 bytes per message short.

**A3. Mechanism.**
1. The master starts. `HMaster.java:499-500` builds `new MemoryBoundedLogMessageBuffer(conf.getLong(key, 1 MiB))`. The
   constructor checks that the value is > 0 (`:43`) and stores it at
   [`:44`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java#L44).
2. A region server aborts. `HRegionServer.abort` (`HRegionServer.java:2834-2877`) builds
   `msg = "***** ABORTING region server ... *****"`, appends the cause's stack trace (`:2861-2862`), and sends
   `ReportRSFatalErrorRequest{server, error_message}` (`hbase-protocol-shaded/src/main/protobuf/RegionServerStatus.proto:66-72`)
   through `rssStub.reportRSFatalError` (`HRegionServer.java:2866-2869`). It does this only once per process, guarded by
   `setAbortRequested()` at `:2835`, and only if the RS has registered.
3. The master handles the call in `MasterRpcServices.reportRSFatalError` (`MasterRpcServices.java:619-627`). It builds
   `msg = sn + " reported a fatal error:\n" + errorText`, logs it at WARN (`:624`; the log line is cut to 1000 characters by `%.1000m`
   in `conf/log4j2.properties:54`), and calls `master.rsFatals.add(msg)` (`:625`). The handler does not check who the sender is
   or how big the message is. The only size limit before this point is the RPC limit `hbase.ipc.max.request.size`
   (`RpcServer.java:181`, `:196`, default 256 MB).
4. `add` is `synchronized` (`MemoryBoundedLogMessageBuffer.java:52-62`). It encodes the message as UTF-8, adds its estimate to `usage` (`:55`),
   appends it to the tail (`:56`), then runs
   [`while (usage > maxSizeBytes)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java#L57)
   and removes the head (oldest) message, subtracting its estimate (`:58-59`).
   - If the condition is true: evict the oldest messages until `usage <= maxSizeBytes`. If the new message alone exceeds the
     limit, it is evicted as well, along with everything else, and the buffer ends empty with `usage == 0`.
   - If the condition is false: keep everything.
   - With equal-sized messages of estimate `E`, the steady state is `floor(maxSizeBytes / E)` messages and `usage = floor(maxSizeBytes/E) * E`.
5. Readers: `MasterDumpServlet` (`/dump` on the master info port) prints the buffer through `dumpTo` (`MasterDumpServlet.java:99-101`,
   `MemoryBoundedLogMessageBuffer.java:67-75`). This builds a temporary `String` for each message.

Overshoot and bypass:
- During one `add`, the list briefly holds up to `maxSizeBytes + E` before the loop runs. This is under the monitor and clears
  before `add` returns.
- Each RPC also creates short-lived copies (request buffer, protobuf `String`, the concatenated `msg`, the `byte[]`). Their size
  is limited by the number of handlers × request size, not by this key.
- No code path appends to `messages` without going through the loop.

**A4. Other consumers.** Everything else on the HMaster heap is outside this key:
- the master's own `HRegionServer` parts (`HMaster extends HRegionServer`, `HMaster.java:291`);
- the assignment manager and procedure store;
- the RPC call queue (`hbase.ipc.server.max.callqueue.size`) and short-lived request buffers;
- `TaskMonitor`;
- the log4j appenders (each line capped at 1000 characters);
- the temporary copies `/dump` makes.

The key caps only the retained fatal-report list.

**A5. Evidence beyond the source.**
- Existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/TestMemoryBoundedLogMessageBuffer.java:41-56`:
  1000 adds into a 10 KiB buffer, asserting `estimateHeapUsage() < 10 KiB` and fewer than 100 messages retained.
- No reference-guide or `hbase-default.xml` documentation of the key was found in the tree. I did not search JIRA.

## B. Verification solution

**B1. Claim under test.** After any sequence of fatal-error reports, the HMaster's `rsFatals` buffer holds at most
`floor(C / E)` messages, where `C = hbase.master.buffer.for.rs.fatals` and `E` = UTF-8 length + 100 for equal-sized messages.
The buffer's estimated usage is `<= C`, and the heap it really retains is `<= C` (about `count × (len + 64)`).

Usage tracks `C`: raising `C` raises the retained bytes proportionally until all messages fit. The claim is wrong if either:
- more than `floor(C/E)` messages are retained, or
- the retained heap grows past `C` by more than the measurement noise while more reports arrive.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 (JDK 11 also works), Maven 3.5+.
- Copy the source to local disk and build there: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/ && cd $WORK/hbase-src`.
- Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test class: `hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/TestRsFatalsBufferBound.java`. It goes in
  package `org.apache.hadoop.hbase.monitoring` so that it can call the package-private `estimateHeapUsage()` and `getMessages()`.
  Use JUnit 5 in the same style as `TestMemoryBoundedLogMessageBuffer` (`@Tag(MiscTests.TAG)`, `@Tag(MediumTests.TAG)`).
- JVM: surefire's default `-Xmx2200m -Xms1000m -enableassertions` (`pom.xml:728-743`). Add `-XX:+UseSerialGC` through
  `-Dsurefire.Xmx=2200m -DargLine="-XX:+UseSerialGC"` only if heap readings are noisy (optional).

> **A1 (stage 4, 2026-12-08, audit, before any reading) — B2a build and run.** No `mvn install` from the case
> copy (forbidden on the shared nodes; the setup build's `2.6.7` artifacts are in `~/.m2`). The source copy is
> `copy-source.sh pc85:<run>/src`; the harness classes are copied into
> `hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/` and each runs Maven online as
> `mvn -B -pl hbase-server test -Dtest=<Class> -Dhadoop.profile=3.0 -DfailIfNoTests=false` (harness `unit-run.sh`).
> Part 1 is `TestRsFatalsBufferBound`, Part 2 `TestRsFatalsKeyThroughMaster`; both are in package
> `org.apache.hadoop.hbase.monitoring` (Part 2 also needs the package-private `estimateHeapUsage()`/`getMessages()`),
> tagged `MediumTests` (6-min class timeout). No `-DargLine` (it would replace `hbase-surefire.argLine`): the JVM runs
> with the pom's `-Xmx2200m -enableassertions`, JDK 8 default (Parallel) GC, compressed oops on (heap < 32 GB).
> Verdicts come from surefire READING lines through the frozen `analyze_unit.py`, never from Maven's exit code.

**B2b. Knobs.** The value varied is the constructor argument `maxSizeBytes` (the value `HMaster` would pass).

Part 1 uses the buffer directly:

| Cap | Why this value |
|---|---|
| 10,240 B | the existing test's size |
| 1,048,576 B | the key's default |
| 67,108,864 B | 64 MiB, large enough for heap deltas to rise clearly above noise |

Part 2 sets the key itself through `HBaseTestingUtility`: `conf.setLong("hbase.master.buffer.for.rs.fatals", 4_194_304)` before
`startMiniCluster(1)`. This covers the key → `HMaster` → `MasterRpcServices` path.

**B2c. Workload.**

Part 1:
- (a) `N = 200,000` calls to `buf.add(s)`, where `s` is 1000 ASCII bytes, the first 8 being the zero-padded index.
  - Per message, `E = 1100`. Total offered: 220,000,000 B, more than 3× the largest cap. The cap is first reached after `ceil(C/1100)` adds.
- (b) A single `add` of a 70 MiB string (73,400,320 ASCII bytes) into the 64 MiB buffer. This is the "one message bigger than the cap" case.
- (c) 50,000 adds of 1000 `'日'` characters (3000 UTF-8 bytes each, `E = 3100`) into the 1 MiB buffer.
- (d) Control: the same 200,000 strings appended to a plain `LinkedList<byte[]>` with no cap.

Part 2:
- 20 direct calls of
  `master.getMasterRpcServices().reportRSFatalError(null, ReportRSFatalErrorRequest{server=ServerName.valueOf("fake-rs",16020,1L), error_message=<1,000,000 ASCII bytes>})`
  on `TEST_UTIL.getMiniHBaseCluster().getMaster()`.
- The master prepends `"fake-rs,16020,1 reported a fatal error:\n"`, which is 40 bytes. So the message is 1,000,040 bytes and
  `E = 1,000,140`. Total offered: 20,002,800 B, about 4.8× the 4 MiB cap.

**B2d. Observables and instruments.**
- `buf.estimateHeapUsage()`, which is the operand `usage`, read after every add in (a) and checked against the cap each time.
- `buf.getMessages().size()`, and the index prefixes of the first and last retained messages (via `dumpTo` into a `StringWriter`).
- Heap delta: call `System.gc()` 3 times, then read `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` before
  creating the buffer and after the last add, with a strong reference to the buffer kept in between.
  This is approximate (±a few MB).
- In Part 2: `master.getRegionServerFatalLogBuffer().estimateHeapUsage()` and `.getMessages().size()`.
- Not observable directly: the exact object layout. Optionally print `-XX:+UseCompressedOops` status via
  `ManagementFactory.getRuntimeMXBean().getInputArguments()` or the `HotSpotDiagnosticMXBean`.

> **A2 (stage 4, 2026-12-08, audit) — B2d instruments.** The heap reading is the shared measure-lib
> `jvm.py live-heap <own pid> --classes 'MemoryBoundedLogMessageBuffer$LogMessage,[B,java.util.LinkedList$Node'`
> (GC.run + GC.run_finalization + `GC.class_histogram` Total: live bytes after a full GC, TLAB-free, byte-exact; library
> `version` recorded in `harness/measure-lib.version`), started from the test as a child process; it replaces
> `MemoryMXBean.getUsed()` after `System.gc()` (TLAB/eden error of several MB, HBase orders 16/26). A discarded warm-up
> arm runs first (a 1 MiB buffer with 20,000 adds and a 20,000-entry plain list, then two discarded readings). Each
> arm takes a `base` reading right before it creates its buffer and a `held` reading right after its last add, with
> only the buffer strongly referenced (the test drops its own strings and lists first). The retained index range is
> read by reflection on the `messages` field (first 8 characters and byte length of the first and last message), not
> through `dumpTo` (which would copy 61 MB). Every reading prints on a `READING` line before any assertion.
> Workload (e), `new MemoryBoundedLogMessageBuffer(0)` (expected `IllegalArgumentException`, B2e step 4 done on the
> constructor, not on a master start), is recorded only.

**B2e. Procedure.**
1. Write `TestRsFatalsBufferBound` with these methods:
   - `testCapsDirect()`: a parameter loop over the 3 caps running workload (a), and assert inside the loop that `usage <= cap` after each add;
   - `testOversizedSingle()`: workload (b);
   - `testMultibyte()`: workload (c);
   - `testUncappedControl()`: workload (d);
   - `testKeyThroughMaster()`: Part 2, using `HBaseTestingUtility`, with `startMiniCluster(1)` in the method and `shutdownMiniCluster()` in `finally`.
   Print every reading on a line prefixed `READING`.
2. Run: `mvn -pl hbase-server test -Dtest=TestRsFatalsBufferBound -Dhadoop.profile=3.0 2>&1 | tee $WORK/unit.log`.
3. Collect the readings: `grep READING hbase-server/target/surefire-reports/*TestRsFatalsBufferBound*-output.txt $WORK/unit.log`.
4. Optional: in a separate run, set the key to `0` in Part 2 and check that `startMiniCluster` fails with `IllegalArgumentException` from `Preconditions.checkArgument` (`MemoryBoundedLogMessageBuffer.java:43`).

**B2f. Predictions.**

| Case | Retained messages | `usage` (B) | Heap delta after GC |
|---|---|---|---|
| (a) cap 10,240 | 9 (indices 199,991-199,999) | 9,900 | ≈ 0 (below noise) |
| (a) cap 1,048,576 | 953 (indices 199,047-199,999) | 1,048,300 | ≈ 1.0 MB (noise level) |
| (a) cap 67,108,864 | 61,008 (indices 138,992-199,999) | 67,108,800 | ≈ 61,008 × ~1,064 ≈ 64.9 MB (+-5 MB), ≤ cap |
| (b) 70 MiB single into 64 MiB | 0 | 0 | ≈ 0 retained |
| (c) 3000-byte UTF-8 into 1 MiB | 338 (`floor(1,048,576/3100)`) | 1,047,800 | ≈ 1 MB |
| (d) uncapped control | 200,000 | n/a | ≈ 200,000 × ~1,064 ≈ 213 MB |
| Part 2, key = 4 MiB | 4 | 4,000,560 | n/a |

At every point during (a), `usage <= cap`. After the first `ceil(cap/1100)` adds, `usage > cap − 1100`.

> **A3 (stage 4, 2026-12-08, audit) — B2f retained copies and exact bands.** Every retained copy on the measured
> path, traced in `MemoryBoundedLogMessageBuffer.java:52-62, 101-108`: `add` keeps exactly one object graph per message,
> a `LogMessage` (12-byte header + 4-byte reference + 8-byte long = 24 B) holding the UTF-8 `byte[]` (16-byte header +
> length, rounded up to 8), linked by one `LinkedList$Node` (24 B); the `String` argument, the `getMessages()` copy and
> `dumpTo`'s strings are transient and none is held at a reading. So the real heap per message is 1,064 B in (a)
> (1,016 + 48), 3,064 B in (c), and 1,040 B per entry in the control (d) (1,016 + Node). Frozen bands (the test's
> histogram deltas, `held − base`), applied by `harness/analyze_unit.py`:
>
> | Arm | Count and usage (exact) | Heap bands |
> |---|---|---|
> | (a) C = 10,240 / 1,048,576 / 67,108,864 | count = floor(C/1100) = 9 / 953 / 61,008; usage = count × 1100; max usage after any add ≤ C; usage after the first ceil(C/1100) adds > C − 1100; first/last retained = `%08d` of N − count and N − 1, 1000 B each | Δ LogMessage instances = count; Δ`[B` = count × 1,016 ± 1 MiB; Δ Total = count × 1,064 ± 1 MiB (64 MiB cap: 64,912,512 ± 1 MiB, ≤ C) |
> | (b) one 73,400,320-B message into 64 MiB | count 0, usage 0 | Δ LogMessage 0; Δ Total = 0 ± 1 MiB |
> | (c) 1000 × '日' into 1 MiB | UTF-8 length 3000; count = 338, usage 1,047,800, max usage ≤ C | Δ Total = 338 × 3,064 = 1,035,632 ± 1 MiB |
> | (d) uncapped control | count 200,000 | Δ Total = 200,000 × 1,040 = 208,000,000 ± 1 MiB |
> | Part 2, key = 4,194,304 | master conf value 4,194,304; buffer empty before; count 4, usage 4,000,560, max usage ≤ C; retained indices 16…19, each message 1,000,040 B | none (shared mini-cluster JVM) |
>
> **Allowance:** ± 1 MiB on every histogram delta. The histogram is exact to the byte; in the pre-freeze instcheck
> (other values: caps 20,000 / 2 MiB / 32 MiB, N = 100,000; Part 2 at 3 MiB) the residual against these formulas was at
> most 17 KB; 1 MiB covers JIT and class-loading allocations between two readings. The filed heap column ("≈ 0",
> "≈ 1.0 MB (noise level)", "≈ 64.9 MB (±5 MB)", "≈ 213 MB") is replaced by these bands; the filed 213 MB for (d) used
> 1,064 B per entry, but a plain `LinkedList<byte[]>` has no `LogMessage` (1,040 B).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Counts and `usage` exactly as in B2f; `usage <= cap` at every step | the mechanism works as traced |
| Heap delta for the 64 MiB cap ≈ 65 MB while the control grows ≈ 213 MB | the cap bounds real retained heap, not just the estimate |
| Any step with `usage > cap` after `add` returns, or retained count > `floor(cap/E)` | **claim wrong** |
| Heap delta for the 64 MiB cap clearly > 67.1 MB + noise (e.g. > 80 MB) while `usage <= cap` | the estimate understates real heap and the cap does not hold for real memory: **claim wrong** for the heap part |
| Part 2 retains 4 messages / 4,000,560 | the key reaches the buffer through `HMaster` |
| Part 2 retains 1 message (`usage` 1,000,140) | the key was ignored and the 1 MiB default was used: the wiring claim is wrong |
| Control (d) does not grow by ≫ 64 MB | the heap instrument is not working; heap readings are inconclusive |

> **A4 (stage 4, 2026-12-08, audit) — B2g rows applied by a frozen script.** `analyze_unit.py` maps the readings to
> one row: **Refuted** (claim wrong) if any arm retains more than floor(C/E), any usage after an add exceeds C, any
> real-heap delta exceeds C + 1 MiB, (b) keeps the oversized message, or Part 2 retains exactly 1 message of
> 1,000,140 (key ignored) or more than 4; **Not confirmed** if a reading is missing or malformed (a `READING LIVE`
> line with rc ≠ 0 or no `live_bytes`) or the control (d) does not grow by 208,000,000 ± 1 MiB (instrument blind);
> **Partial** if no refuting reading exists but another A3 band misses; **Confirmed** if every band passes.

**B2h. Controls.**
- (d) uses the same strings without the cap, which shows that the heap measurement can see growth.
- Each cap runs in a fresh buffer, with garbage collection before each reading.
- (b) and (c) cover the edge cases: a message bigger than the cap, and multi-byte encoding.
- Part 2 rules out "the key is not the value the buffer receives".

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB RAM and ≥ 5 GB free on local disk.
- Pseudo-distributed HBase on the local filesystem: ZooKeeper, HMaster and one RegionServer, each its own JVM. All are started with `hbase-daemon.sh`, so no ssh is needed.
- Build:
  - from the local copy: `cd $WORK/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`;
  - unpack: `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK && export HBASE_HOME=$WORK/hbase-2.6.7`.
- `$RUN` = a directory on local disk, e.g. `$WORK/run`. Create `$RUN/{root,tmp,zk,logs,pids}`.
- `conf/hbase-env.sh`:

  ```
  export JAVA_HOME=<jdk8 or 11>
  export HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=1G
  export HBASE_MASTER_OPTS="$HBASE_MASTER_OPTS -Xms2g -Xmx2g"
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  ```

  The later `-Xmx2g` in `HBASE_MASTER_OPTS` overrides the 1G heap for the master only.
- `conf/hbase-site.xml`:

  ```
  hbase.cluster.distributed=true
  hbase.rootdir=file://$RUN/root
  hbase.tmp.dir=$RUN/tmp
  hbase.zookeeper.property.dataDir=$RUN/zk
  hbase.zookeeper.quorum=localhost
  hbase.unsafe.stream.capability.enforce=false
  hbase.master.buffer.for.rs.fatals=<per run, B3b>
  ```

  Write the absolute path in place of `$RUN`, because XML does not expand variables.
- Default ports: 2181, 16000, 16010, 16020, 16030. Check first that they are free (`ss -ltn`).
- Sender program `RsFatalFlood.java`, in `$WORK/tools/`. It sends the same RPC an aborting RS sends (`HRegionServer.java:2866-2869`) to the live master:

  ```java
  import java.util.EnumSet;
  import org.apache.hadoop.conf.Configuration;
  import org.apache.hadoop.hbase.*;
  import org.apache.hadoop.hbase.ClusterMetrics.Option;
  import org.apache.hadoop.hbase.client.*;
  import org.apache.hadoop.hbase.ipc.*;
  import org.apache.hadoop.hbase.security.User;
  import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
  import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.*;
  import org.apache.hbase.thirdparty.com.google.protobuf.BlockingRpcChannel;

  public class RsFatalFlood {
    public static void main(String[] a) throws Exception {
      int n = Integer.parseInt(a[0]), size = Integer.parseInt(a[1]);
      Configuration conf = HBaseConfiguration.create();
      try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
        ClusterMetrics cm = admin.getClusterMetrics(EnumSet.of(Option.CLUSTER_ID, Option.MASTER));
        try (RpcClient rpc = RpcClientFactory.createClient(conf, cm.getClusterId())) {
          BlockingRpcChannel ch = rpc.createBlockingRpcChannel(cm.getMasterName(), User.getCurrent(), 60000);
          RegionServerStatusService.BlockingInterface stub = RegionServerStatusService.newBlockingStub(ch);
          char[] pad = new char[size - 8]; java.util.Arrays.fill(pad, 'x'); String tail = new String(pad);
          ServerName fake = ServerName.valueOf("fake-rs", 16020, 1L);
          for (int i = 0; i < n; i++) {
            stub.reportRSFatalError(null, ReportRSFatalErrorRequest.newBuilder()
              .setServer(ProtobufUtil.toServerName(fake))
              .setErrorMessage(String.format("%08d", i) + tail).build());
          }
        }
      }
    }
  }
  ```

  Compile with `javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $WORK/tools $WORK/tools/RsFatalFlood.java`. Run with
  `java -cp "$WORK/tools:$($HBASE_HOME/bin/hbase classpath)" RsFatalFlood <n> <size>` on the same host, with `HBASE_CONF_DIR=$HBASE_HOME/conf`.
- Why a sender instead of real aborts: a real RS reports at most once per process (`HRegionServer.java:2835`), and its message is
  a short stack trace. The sender goes through the real master RPC server, handler and buffer. The only difference is the client,
  and the master does not check the client (`MasterRpcServices.java:619-627`). None of the normal client tools (shell, `pe`, `ltt`)
  can send this RPC.

> **A5 (stage 4, 2026-12-08, audit) — B3a environment on the stage-4 nodes.** No build from source: the run folder
> gets a copy of the node's setup distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (environment.md §4) and its own
> `conf/`. `hbase-env.sh` stays as shipped; the run script exports `JAVA_HOME` (JDK 8), `HBASE_CONF_DIR`,
> `HBASE_PID_DIR`, per-arm `HBASE_LOG_DIR`, `HBASE_HEAPSIZE=1G`, and
> `HBASE_MASTER_OPTS="-Xms2g -Xmx2g -XX:NativeMemoryTracking=summary -Xloggc:<arm>/master-gc.log -XX:+PrintGCDetails
> -XX:+PrintGCDateStamps"`; `HBASE_OPTS` stays unset (bin/hbase then sets CMS on JDK 8), `HADOOP_HOME` unset.
> `hbase-site.xml` is written fresh for every arm (resetting every knob): `hbase.cluster.distributed=true`,
> `hbase.tmp.dir=<run>/tmp` (rootdir and ZooKeeper data follow it), `hbase.unsafe.stream.capability.enforce=false`, and
> the key except in the default arm; `<run>/tmp` is wiped before each arm. The sender (`harness/RsFatalFlood.java`, the
> filed listing plus A6's warm-up report and go file) is compiled against `bin/hbase --internal-classpath classpath`
> (the default `hbase classpath` is the shaded client one) with the distribution's log4j jars in front. Readiness:
> measure-lib `ready hbase master` and `ready hbase regionserver`, then `Master has completed initialization` in the
> master log. Stop: `hbase master stop --shutDownCluster`, measure-lib `wait-exit` on the master and RegionServer pids,
> `hbase-daemon.sh stop zookeeper`, `wait-exit` on its pid (kill -9 only after a timeout, logged). Harness
> `cluster-run.sh`; run 1 is `cluster-run.sh run1 C1:unset:400 C2:67108864:400 C3:268435456:400 C4:1073741824:400`.

**B3b. Knobs.** `hbase.master.buffer.for.rs.fatals` in `hbase-site.xml`. Changing it needs a master restart
(`hbase-daemon.sh restart master`), which also empties the buffer.

| Value | Why |
|---|---|
| unset (default 1,048,576) | the default |
| 67,108,864 (64 MiB) | binds: below the 400 MB offered |
| 268,435,456 (256 MiB) | binds: below the 400 MB offered |
| 1,073,741,824 (1 GiB) | does not bind: the control |

**B3c. Workload.**
- `RsFatalFlood 400 1000000`: 400 reports, each with a 1,000,000-byte ASCII payload, sent one after another. Expect well under 2 minutes.
- On the master, each message is 40 + 1,000,000 bytes, so `E = 1,000,140`. Total offered: 400,056,000 B.
  - This is more than 6× the 64 MiB cap and 1.5× the 256 MiB cap, so both bind.
  - It is under the 1 GiB cap, so that run keeps everything.
- 1,000,000 B is far below `hbase.ipc.max.request.size` (256 MB, `RpcServer.java:196`).
- The master heap of 2 GB holds the 400 MB control plus a normal idle master (~100-200 MB) and the short-lived copies.

**B3d. Observables and instruments.**
- Primary: the live-object histogram of the master, taken with
  `jcmd $(jps | awk '/HMaster/{print $1}') GC.class_histogram > $RUN/histo-<cap>-<phase>.txt`.
  This forces a full GC and lists only live objects. Read:
  - the instance count of `org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage`, which equals the retained count;
  - the total bytes of `[B` (byte arrays). Compare after vs. before the flood.
- Secondary:
  - live heap used: `jcmd <pid> GC.run`, then `curl -s 'http://localhost:16010/jmx?qry=java.lang:type=Memory'` (HeapMemoryUsage.used);
  - the buffer content: `curl -s http://localhost:16010/dump | grep -c 'fake-rs,16020,1 reported a fatal error'`, plus the
    lowest retained index, `curl -s http://localhost:16010/dump | grep -o '^[0-9]\{8\}x' | head -1`.
    Do this after the histogram, because `/dump` makes temporary copies.
- Readings are taken once before the flood (baseline) and once after it, with a 30-second pause after the sender exits.
- Not directly observable: `usage` itself. There is no metric for it, so it is inferred as count × `E`.

**B3e. Procedure.** For each value in B3b:
1. Set the key in `$HBASE_HOME/conf/hbase-site.xml`. For the default run, remove the property.
2. Start the daemons:
   ```
   bin/hbase-daemon.sh start zookeeper
   bin/hbase-daemon.sh start master
   bin/hbase-daemon.sh start regionserver
   ```
   Wait until `echo status | bin/hbase shell -n` shows `1 active master, 0 backup masters, 1 servers`.
3. Confirm that the master read the value: `curl -s 'http://localhost:16010/conf' | grep -A1 buffer.for.rs.fatals`. For the default run, expect no match.
4. Baseline: take the histogram (`histo-<cap>-before.txt`) and the JMX heap after `GC.run`.
5. Run `java ... RsFatalFlood 400 1000000`. Check that it exits 0 and that `$RUN/logs/hbase-*-master-*.log` holds 400 WARN lines
   `reported a fatal error` (each cut to 1000 characters).
6. Wait 30 s. Take the histogram (`histo-<cap>-after.txt`) and the JMX heap after `GC.run`, then do the `/dump` counts.
7. Stop the daemons, in this order:
   ```
   bin/hbase-daemon.sh stop regionserver
   bin/hbase-daemon.sh stop master
   bin/hbase-daemon.sh stop zookeeper
   ```
   Then check that `jps` shows no `HMaster`, `HRegionServer` or `HQuorumPeer`.
   Keep `$RUN/root` for the next run, or delete it together with `$RUN/zk` for a clean start.

> **A6 (stage 4, 2026-12-08, audit) — B3c–B3e warm-up, schedule and readings.** (1) The sender first sends one
> warm-up report from `warmup-rs,16020,1` with text `warmup` (a 48-byte message, E = 148), then waits for a go file;
> it stays in the buffer until the first eviction. (2) Schedule per arm: master ready → `/conf` saved → measure-lib
> `direct <master pid>` once (starts the local JMX agent before any baseline) → sender started, `WARMUP ok` → 15 s →
> discarded `live-heap` → 5 s → baseline `live-heap --classes 'MemoryBoundedLogMessageBuffer$LogMessage,[B,[C,java.lang.String'`
> → go → flood (400 reports one after another) → sender exit → 30 s → held `live-heap` → `direct` (recorded only) →
> `/dump?tailkb=0` → master WARN count → stop. The JMX heap after `GC.run` (B3d secondary) is replaced by the histogram
> Total (TLAB lesson). (3) `/dump` is read only between its `Recent regionserver aborts:` and `Logs` headers
> (`harness/parse_dump.py`): the page's log tail repeats WARN lines, so the filed `grep -c` over the whole page would
> count them too; the parser counts `<time> fake-rs,16020,1 reported a fatal error:` and `warmup-rs` headers and the
> 8-digit indices of the message lines (lowest, highest, contiguous). (4) B3e step 5's log check is corrected: the
> pattern `%.1000m` (`conf/log4j2.properties:54`) keeps the LAST 1000 characters of a message (log4j's precision
> truncates from the left), so a flood report's WARN line holds only its `x` tail, not `reported a fatal error`
> (found in the pre-freeze instcheck: the filed grep counted 0 of 50). The validity count is the number of
> `WARN … master.MasterRpcServices:` lines whose message starts with 100 `x`, which must equal n.

**B3f. Predictions.** Here `count = min(400, floor(C / 1,000,140))`. The `[B` and heap deltas are about count × 1,000,104 B, ±~20 MB noise.

| Cap C | `LogMessage` instances | Inferred `usage` | Δ `[B` / Δ live heap | `/dump` lowest index |
|---|---|---|---|---|
| 1,048,576 (default) | 1 | 1,000,140 | ≈ +1 MB (in noise) | 00000399 |
| 67,108,864 | 67 | 67,009,380 | ≈ +67 MB | 00000333 |
| 268,435,456 | 268 | 268,037,520 | ≈ +268 MB | 00000132 |
| 1,073,741,824 (control) | 400 | 400,056,000 | ≈ +400 MB | 00000000 |

- Ratio between the two binding caps: retained(256 MiB) / retained(64 MiB) ≈ 4.0.
- At no cap does the retained increase exceed C + noise.

> **A7 (stage 4, 2026-12-08, audit) — B3f exact predictions and heap bands.** Predictions come from an exact replay
> of `add` over the sender's sequence (one E = 148 warm-up, then 400 × E = 1,000,140): kept flood reports
> k = 1 / 67 / 268 / 400 and the warm-up kept only in C4, so the held `LogMessage` instances are **1 / 67 / 268 / 401**;
> `/dump` shows k flood headers (warm-up headers 0 / 0 / 0 / 1) with contiguous indices n − k … n − 1 (lowest 399 /
> 333 / 132 / 0). Retained copies on the master, traced: per report only the `LogMessage`, its UTF-8 `byte[]`
> (16 + 1,000,040 = 1,000,056 B) and a `LinkedList$Node` stay reachable (1,000,104 B). Transient and gone at the forced
> full GC: the Netty request frame (pooled direct memory, not heap), the protobuf request and its `String` (the handler's
> `MonitoredRPCHandlerImpl.markComplete` nulls `params` and `packet`, `MonitoredRPCHandlerImpl.java:220-224`), the
> concatenated `msg`, the log event (log4j2 runs in web-app mode — `javax.servlet-api` is in `lib/` — so no
> thread-local reusable event keeps message text) and `/dump`'s copies (read after the histogram). Frozen bands
> (`harness/analyze_cluster.py`): **K1** held `LogMessage` instances = k + warm-up; **K2** `/dump` flood headers =
> index lines = k, warm-up headers as above; **K3** indices n − k … n − 1, contiguous; **H1** Δ`[B` (held − base) =
> k × 1,000,056 (− 64 when the warm-up was evicted) ± 4 MiB; **H2** Δ live Total = k × 1,000,104 (− 112) ± 8 MiB.
> **Allowance:** the pre-freeze instcheck (default/50, 32 MiB/100, 1 GiB/100 reports) read residuals of +107 to +114 KB
> on Δ`[B` and +244 to +253 KB on Δ Total, the same at 50 and 100 reports; 4 MiB and 8 MiB are ≥ 16 × that and cover
> master background work (procedure store, metrics, RegionServer reports) over the ~1-minute window. Direct memory
> (NMT Internal), Δ`[C`, Δ`String` and the discarded pre-baseline reading are recorded only. The 256/64 ratio
> (268/67 = 4.0) follows from K1 and is not a separate band. The filed "± ~20 MB noise" is replaced by these bands.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Instance counts 1 / 67 / 268 / 400, with heap deltas tracking them | the key caps the master's retained heap for this buffer |
| Count at 64 MiB or 256 MiB above `floor(C/E)`, or Δ `[B` clearly > C + 20 MB | **claim wrong**: the buffer holds more than the cap |
| 64 MiB and 256 MiB runs retain the same as the 1 GiB control (400) | the key is not applied: **claim wrong** (check step 3 first) |
| Control retains 400 / ≈ 400 MB but a binding cap retains ≈ C | the cap binds as predicted, and the instrument can see unbounded growth |
| Control does not show ≈ +400 MB, or the sender failed (exceptions, < 400 WARN lines) | the workload did not reach the buffer: not confirmed, so fix and rerun |
| Default run retains 1 message | matches the default cap; a 1 MB message plus 140 bytes almost fills it |

> **A8 (stage 4, 2026-12-08, audit) — B3g rows applied by a frozen script.** Validity (all arms): `/conf` shows the
> key's value (absent in the default arm), the sender reports `sent=400 errors=0` and exits 0, the master log has 400
> flood WARN lines (A6), the baseline holds exactly the warm-up `LogMessage`, and the `/dump` section is found and
> closed. `analyze_cluster.py` gives: **Refuted** if an arm holds more `LogMessage`s or `/dump` flood messages than the
> replay allows, a binding arm's Δ Total exceeds C + 8 MiB, or a binding arm holds as many messages as the 1 GiB
> control (key not applied); **Not confirmed** if a validity check fails, a reading is missing or malformed, or the
> control's Δ Total is below 400 × 1,000,104 − 8 MiB; **Partial** if no refuting reading exists but another band
> misses; **Confirmed** if every band passes. The optional `kill -9` realism check (B3h) is not run.

**B3h. Controls.**
- The 1 GiB run is the positive control: the same workload with a cap that does not bind.
- Step 3 confirms that the master read the configured value.
- Live-object histograms (with a full GC) remove short-lived request copies from the readings.
- The `LogMessage` instance count is exact and does not depend on heap noise.
- The `/dump` index range shows that eviction is oldest-first (FIFO).
- Optional realism check: in one run, stop the RS with `kill -9` and check that the buffer does **not** change. A SIGKILL does not call
  `abort`, so nothing is reported. This shows that only reports, not RS deaths in general, fill the buffer.

**B4. Risks and cleanup.**
- Disk:
  - The unit tier writes only surefire output.
  - The cluster tier writes small HBase data and logs under `$RUN`. The master log grows by about 400 × ~1 KB per run, because lines are cut to 1000 characters.
  - Put everything on local disk; nothing goes on shared storage.
- Memory: the master is fixed at 2 GB and the RS and ZooKeeper at 1 GB each, about 4 GB in total. The sender JVM needs only a few hundred MB.
- Ports: 2181, 16000, 16010, 16020, 16030. Do not run on a host where another HBase or ZooKeeper uses them.
- Cleanup:
  - after each run, stop the daemons as in B3e step 7, check `jps`, and kill any HBase JVM left behind;
  - remove `$RUN` and `$WORK` when done;
  - the unit test's mini cluster shuts down in `finally`, and `jps` should show no surefire JVM left behind.

## C. Sources read

```
hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java
hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/TestMemoryBoundedLogMessageBuffer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (lines 291, 353, 470-510, 725, 3265-3275, 4398-4418)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java (605-635)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/http/MasterDumpServlet.java (85-110)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (970-980, 2500, 2820-2880, 3011-3055)
hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java (181, 196, 294)
hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcClientFactory.java (50-102)
hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/RpcClient.java (69)
hbase-protocol-shaded/src/main/protobuf/RegionServerStatus.proto (66-75, 205-206)
hbase-common/src/main/resources/hbase-default.xml (grep only: key absent; port keys)
conf/log4j2.properties, conf/hbase-env.sh, bin/hbase-daemon.sh (grep)
pom.xml (surefire argLine, junit version)
```

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (autonomous worker, node `pc85`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md)
(path in the repository: `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md`).
Audit amendments A1–A8 (above, dated 2026-12-08, all before any reading); frozen sha256
`f978c8ddfce956420daa245d21252c0c59eaedb40fc9af2aa7a4db79ee097c35`.

- **Unit (B2): Confirmed — caps.** 200,000 × 1000-B adds kept exactly 9 / 953 / 61,008 messages at 10 KiB / 1 MiB /
  64 MiB, usage = count × 1100 and ≤ C after every add, oldest evicted first; the 64 MiB buffer held 64,912,624 B of
  live heap (count × 1,064) vs 208,000,128 B for the uncapped list; a 70 MiB message is dropped; 3000-B UTF-8 messages
  keep 338; the key set to 4 MiB reaches `HMaster` (4 × 1,000,140 kept from 20 reports).
- **Cluster (B3): Confirmed — caps.** 400 × 1 MB reports over RPC to a live HMaster kept 1 / 67 / 268 messages at the
  default / 64 MiB / 256 MiB (newest, contiguous) and all 400 at 1 GiB; master live heap +1.28 / +67.28 / +268.30 /
  +400.32 MB (count × 1,000,104 B plus a constant ~0.27 MB).
- **Effect:** caps. **Outcome class:** true positive (estimate `positive`).
- **For stage 3:** the estimate's overhead claim holds and is conservative (real 64 B vs estimated 100 B per message
  with compressed oops). The filed B3e log check cannot match: `%.1000m` in `conf/log4j2.properties` keeps the LAST
  1000 characters, so the master's WARN line for a long report lacks `reported a fatal error` and the server name
  (A6); and the filed `/dump` grep also counts the page's log tail (A6).
