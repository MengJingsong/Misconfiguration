#!/usr/bin/env python3
"""Writes the stage-4 audit amendments A1-A8 (2026-12-08, before any run-1 reading) into case-amended.md, each
directly before the heading of the section that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

P = sys.argv[1]
s = open(P).read()
A = {}
A['**B2b. Knobs.**'] = """> **A1 (stage 4, 2026-12-08, audit, before any reading) — B2a build and run.** No `mvn install` from the case
> copy (forbidden on the shared nodes; the setup build's `2.6.7` artifacts are in `~/.m2`). The source copy is
> `copy-source.sh pc85:<run>/src`; the harness classes are copied into
> `hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/` and each runs Maven online as
> `mvn -B -pl hbase-server test -Dtest=<Class> -Dhadoop.profile=3.0 -DfailIfNoTests=false` (harness `unit-run.sh`).
> Part 1 is `TestRsFatalsBufferBound`, Part 2 `TestRsFatalsKeyThroughMaster`; both are in package
> `org.apache.hadoop.hbase.monitoring` (Part 2 also needs the package-private `estimateHeapUsage()`/`getMessages()`),
> tagged `MediumTests` (6-min class timeout). No `-DargLine` (it would replace `hbase-surefire.argLine`): the JVM runs
> with the pom's `-Xmx2200m -enableassertions`, JDK 8 default (Parallel) GC, compressed oops on (heap < 32 GB).
> Verdicts come from surefire READING lines through the frozen `analyze_unit.py`, never from Maven's exit code.

"""
A['**B2e. Procedure.**'] = """> **A2 (stage 4, 2026-12-08, audit) — B2d instruments.** The heap reading is the shared measure-lib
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

"""
A['**B2g. Readings.**'] = """> **A3 (stage 4, 2026-12-08, audit) — B2f retained copies and exact bands.** Every retained copy on the measured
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

"""
A['**B2h. Controls.**'] = """> **A4 (stage 4, 2026-12-08, audit) — B2g rows applied by a frozen script.** `analyze_unit.py` maps the readings to
> one row: **Refuted** (claim wrong) if any arm retains more than floor(C/E), any usage after an add exceeds C, any
> real-heap delta exceeds C + 1 MiB, (b) keeps the oversized message, or Part 2 retains exactly 1 message of
> 1,000,140 (key ignored) or more than 4; **Not confirmed** if a reading is missing or malformed (a `READING LIVE`
> line with rc ≠ 0 or no `live_bytes`) or the control (d) does not grow by 208,000,000 ± 1 MiB (instrument blind);
> **Partial** if no refuting reading exists but another A3 band misses; **Confirmed** if every band passes.

"""
A['**B3b. Knobs.**'] = """> **A5 (stage 4, 2026-12-08, audit) — B3a environment on the stage-4 nodes.** No build from source: the run folder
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

"""
A['**B3f. Predictions.**'] = """> **A6 (stage 4, 2026-12-08, audit) — B3c–B3e warm-up, schedule and readings.** (1) The sender first sends one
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

"""
A['**B3g. Readings.**'] = """> **A7 (stage 4, 2026-12-08, audit) — B3f exact predictions and heap bands.** Predictions come from an exact replay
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

"""
A['**B3h. Controls.**'] = """> **A8 (stage 4, 2026-12-08, audit) — B3g rows applied by a frozen script.** Validity (all arms): `/conf` shows the
> key's value (absent in the default arm), the sender reports `sent=400 errors=0` and exits 0, the master log has 400
> flood WARN lines (A6), the baseline holds exactly the warm-up `LogMessage`, and the `/dump` section is found and
> closed. `analyze_cluster.py` gives: **Refuted** if an arm holds more `LogMessage`s or `/dump` flood messages than the
> replay allows, a binding arm's Δ Total exceeds C + 8 MiB, or a binding arm holds as many messages as the 1 GiB
> control (key not applied); **Not confirmed** if a validity check fails, a reading is missing or malformed, or the
> control's Δ Total is below 400 × 1,000,104 − 8 MiB; **Partial** if no refuting reading exists but another band
> misses; **Confirmed** if every band passes. The optional `kill -9` realism check (B3h) is not run.

"""
for k, v in A.items():
    assert s.count(k) == 1, k
    s = s.replace(k, v + k)
open(P, 'w').write(s)
