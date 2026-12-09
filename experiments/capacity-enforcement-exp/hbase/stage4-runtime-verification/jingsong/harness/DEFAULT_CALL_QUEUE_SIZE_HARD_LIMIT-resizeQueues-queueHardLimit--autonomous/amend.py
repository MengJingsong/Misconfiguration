#!/usr/bin/env python3
"""Stage-4 o51: insert the dated audit amendments A1-A10 (2026-12-08, before any reading of run 1) into
case-amended.md, each just before the heading named, i.e. at the end of the text it changes.
Usage: amend.py <case-amended.md>   (run once on a fresh copy of case-as-filed.md)"""
import sys

P = sys.argv[1]
RUNF = "/mydata/jingsong-s4-hbase/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit-run1"
A = {}
A["Test skeleton (JUnit 5"] = f"""> **A1 (stage 4, 2026-12-08, audit, before any reading) — B2a build and run.** No `mvn install` of any kind from a
> case copy (it would overwrite the shared `~/.m2` HBase 2.6.7 artifacts; the node already has every module there).
> The source copy is made with `copy-source.sh pc72:{RUNF}/src` (one-commit git baseline). The probe class
> is copied into `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/` of that copy and run with Maven online:
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueHardLimitBound -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (module-default surefire argLine `${{hbase-surefire.argLine}}`, `-Xmx2200m -Xms1000m`, Parallel GC; no `-DargLine`).
> Results are read from the surefire counts and the printed `O51-` lines, not from Maven's exit code. Script:
> `harness/unit-run.sh` (modes `precheck`, `instcheck`, `run`, `u7`).

"""
A["**B2b. Knobs.**"] = """> **A2 (stage 4, 2026-12-08, audit, before any reading) — B2a test skeleton, B2d instruments.** The probe is
> `harness/TestCallQueueHardLimitBound.java` (tags `RPCTests`, `MediumTests`; one ordered `@Test`). Changes from the
> skeleton above, none of which changes the claim, the arms or the predicted counts:
> - The `RpcCall` of each call is a `java.lang.reflect.Proxy` stub holding the payload `byte[]` (`getSize()` = payload
>   length), not a Mockito mock (Mockito keeps every invocation reachable). `PriorityFunction` is `null` (unused by a
>   FIFO executor) instead of a mock. `CallRunner` is subclassed only to make `run()`/`drop()` no-ops.
> - `H` is read by reflection (`RpcExecutor.class.getDeclaredField("DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT")`), never
>   referenced directly, so javac cannot inline the shipped value into the test and the same class serves U7.
> - Heap is read with `jcmd <pid> GC.class_histogram` (JDK 8 jcmd; live objects after a full GC), `Total` line, after
>   `System.runFinalization()` + `System.gc()` twice, before and after each arm: `heapDelta = after - before`
>   (replaces `MemoryMXBean` after `System.gc()`, which counts TLABs). A discarded warm-up arm `W` (default executor,
>   flood 1000) runs first; every baseline is taken after it.
> - Every reading is printed as one `O51-` line (`O51-JVM`, `O51-ARMSTART`, `O51-STEP`, `O51-RESIZE`, `O51-ARM`,
>   `O51-RACE`, `O51-RACESUM`); the WARN text is collected from the surefire `-output.txt`. Bands are applied by
>   `harness/analyze_unit.py`, not by assertions.
> - Env `O51_MODE=instcheck` runs the same arms with a 1 KiB payload and 2 race repeats (pre-freeze instrument check
>   only, never a reading of run 1).

"""
A["**B2d. Observables and instruments.**"] = """> **A3 (stage 4, 2026-12-08, audit, before any reading) — B2b/B2c arms made exact; U7 is not optional.** U7 is the
> only arm that varies the constraint itself (group A), so it is run. Each arm uses a fresh executor
> (`FastPathBalancedQueueRpcExecutor("default.FPBQ", 10, L, null, HBaseConfiguration.create(), null)`, not started)
> and runs this script of steps (`fN` = N `dispatch` calls of a 128 KiB-payload call, `rV` = `resizeQueues` with
> `hbase.ipc.server.max.callqueue.length=V`, `oN` = N direct `offer` on queue 0):
> - shipped build (H = 250): U1 `-1: f1000`; U2-200 `-1: f1000 r200 f1000`; U2-250 `-1: f1000 r250 f1000 r1000 f1000`;
>   U2-251 `-1: f1000 r251 f1000`; U2-1000 `-1: f1000 r1000 f1000`; U3 `50: f1000 r250 f1000 r251 f1000`;
>   U4 `1000: f4000`; U5 `-1: o1000`; U6-250 (ctor 250) and U6-100 (ctor -1): 16 threads x 200 `dispatch` of
>   0-byte calls released by one `CountDownLatch`, 20 repeats, fresh executor per repeat, queue length after the join.
> - patched build (H = 500, `RpcExecutor.java:59` edited in the copy with the `sed` of B2b; `mvn ... test` recompiles
>   the module's `target/classes`; reverted with `git checkout` afterwards): U7a `-1: f1000 r500 f1000`;
>   U7b `-1: f1000 r501 f1000`; U7c `50: f1000 r500 f1000 r501 f1000`; U7d `-1: o1000`.

"""
A["**B2g. Readings.**"] = """> **A4 (stage 4, 2026-12-08, audit, before any reading) — B2f frozen bands (replace the "approximate, ±20%" of
> B2d and the table's "≈").** S = 131,072 B, Q = the arm's final queue length.
> - Counts are exact: each step's `accepted`, the soft limit after each resize (`currentQueueLimit`), the final
>   queue length, and the capacity `q.size()+q.remainingCapacity()` as in the table above, expanded per A3:
>   U1 100; U2-200 100,+100 → 200; U2-250 100,+150 → 250, r1000 refused (soft 250), +0; U2-251 100, r251 refused
>   (soft 100), +0; U2-1000 100, refused, +0; U3 50, r250 → 250, +200, r251 refused, +0 → 250; U4 1000 (capacity
>   1000); U5 250 with soft 100; U7a 100, r500 → 500, +400 → 500; U7b 100, r501 refused (soft 100), +0 → 100;
>   U7c 50, r500, +450 → 500, r501 refused, +0; U7d 500 with soft 100; capacity 250 in every H = 250 arm except U4,
>   500 in every U7 arm.
> - `queuedBytes` (sum of `getCallQueueSizeSummary`) = Q x S exactly.
> - `heapDelta` (A2 instrument; byte-exact, no TLAB effect) in [0.95 x Q x S - 1 MiB, 1.2 x Q x S + 2 MiB]: the
>   payloads plus about 150 B of objects per queued call (CallRunner, Proxy, handler, queue node); 1 MiB below for
>   baseline drift, 2 MiB + 20 % above for per-call objects and JVM noise. The warm-up arm W has no band.
> - WARN lines (`Requested soft limit V exceeds queue hard limit/capacity C`): exactly the refused values, in order:
>   shipped (1000,250), (251,250), (1000,250), (251,250); patched (501,500), (501,500).
> - U6-250: queue length 250 in every repeat. U6-100: 100 <= queue length <= 116 in every repeat, never > 250.

"""
A["**B2h. Controls.**"] = """> **A5 (stage 4, 2026-12-08, audit, before any reading) — B2g mapping to a verdict** (applied by
> `analyze_unit.py`): any refuted-if of B2f (a queue length above its capacity; an online value > H taking effect,
> i.e. a soft limit > H after a resize or more calls accepted after a refused resize; capacity != max(soft, H); U7d
> plateau staying at 250) → **Refuted**. A plateau never reached (all n accepted where a cap was predicted) or a
> missing reading (an arm, a histogram, the U7 run) → **Not confirmed**. Any other missed band (e.g. U1 plateau 250,
> queuedBytes or heapDelta off, a WARN line missing) → **Partial — caps**, which does not settle the tier.
> All bands met → **Confirmed — caps** (rows 1-4 of the table above together).

"""
A["**B3b. Knobs.**"] = f"""> **A6 (stage 4, 2026-12-08, audit, before any reading) — B3a environment (runbook only).** No build from the case copy
> (`mvn clean install` from a case copy would overwrite the shared `~/.m2` artifacts): the node's built distribution
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` (same rel/2.6.7 source, `-Dhadoop.profile=3.0`) is copied to
> `{RUNF}/cluster/hbase` (environment.md §4). Separate conf dirs for the master/ZooKeeper (`conf-master`, heap
> 1g, G1) and the RegionServer (`conf-rs`), all data under `cluster/data`. RS JVM: `-Xms2g -Xmx2g -XX:+UseG1GC` as
> filed, plus `-XX:MaxDirectMemorySize=4g` (headroom for direct request frames, A7), `-XX:NativeMemoryTracking=summary`
> and a GC log; `HBASE_OPTS=-XX:+UseG1GC` is set because `bin/hbase` adds CMS when it is unset. `hbase-daemon.sh
> --config` starts each daemon (ssh to localhost fails on these nodes). Harness compiled against
> `hbase --internal-classpath classpath`: `QueueHoldObserver` (as filed; flag path from `qhold.flag.path` in the RS
> site and in the coprocessor arguments) in `qhold.jar` on `HBASE_CLASSPATH` of both conf dirs; table
> `qtest` with `DisabledRegionSplitPolicy`. Client `QueueFlood` (adapted from order 43's `CqFlood`): one
> `AsyncConnection`, region location fetched first, `retries.number=0`, RPC/operation timeout 900 s, all puts issued
> at once (row `<phase>-%05d`, family `f`, qualifier `q`, one shared random value), a `QF HOLD` counter line every 5 s,
> a `QF FINAL` line with ok / count-rejection / byte-cap-rejection / dropped / other counts; `--selftest` checks the
> exception classifier. Client JVM `-Xmx4g -XX:MaxDirectMemorySize=4g`, log4j on its classpath. Scripts:
> `harness/cluster-run.sh`, `harness/jmxread.py` (1-s JMX sampler of `sub=IPC` and `sub=Server`).
>
> **A7 (stage 4, 2026-12-08, audit, before any reading) — B3a allocator and B3d memory instrument.**
> `hbase.netty.rpcserver.allocator=unpooled` replaces `heap`. Reasons, all from earlier cases, none from a reading of
> this one: `heap` is a *pooled* allocator whose freed 4 MiB chunks stay after release (order 47), so a baseline
> taken after an earlier phase already holds that phase's chunks; and with `heap` held frames can still sit in the
> pooled direct arena (orders 43, 45). With `unpooled` every request frame (and its cumulation buffer) is a direct
> buffer freed on release, and NMT `Internal` committed counts it exactly (order 42). The memory instrument is
> therefore **NMT Internal committed** (KB resolution) at B0 and P. The live-histogram `Total`/`[B` is **recorded
> only**: the RegionServer report (every 3 s) renders the parameters of every running request as text
> (`HRegionServer.java:1580-1584`, `MonitoredRPCHandlerImpl.java:249-253`; order 44: ~30 MiB per running 4 MiB put),
> which with 30 running 128 KiB puts makes the heap reading noisy by tens of MiB. The queue logic is unchanged.

"""
A["**B3f. Predictions**"] = """> **A8 (stage 4, 2026-12-08, audit, before any reading) — B3b/B3c/B3e procedure made exact.** Four boots (full
> stop/start of ZK, master and RS with `hbase-daemon.sh`; equivalent to the filed RS restart, and every boot starts
> from the same data dir), each with a discarded sequential warm-up (20 x 1 KiB, 4 x 128 KiB puts, no hold) and a
> 1-s JMX sampler:
> - K0 (key unset; Instantiated `maxQueueLength=100`): C0; online 250 → C1; online 1000 → C2.
> - K1 (key unset): online 251 → C2a; online 1000 → C2b (the filed C2', one flood per value).
> - K2 (key 1000 at start): C3 (positive control).
> - K3 (key 50 at start): C4a; online 250 → C4b; online 251 → C4c.
> An online change edits `conf-rs/hbase-site.xml` and runs `update_config '<RS server name>'` (the RS only, instead of
> `update_all_config`; the master conf is unchanged), always with no hold and the general queue empty; the script
> counts the RS log's "Reloading the configuration from disk" and "Requested soft limit" lines before and 5 s after.
> Each phase: MEM B0 (jcmd GC.run x2, live histogram, NMT summary); `touch` the flag (hold on); `QueueFlood 4000 1
> 131072 <phase> 60`; MEM P at t0+40 s; `rm` the flag at t0+60 s (hold off); wait for the client to exit and for
> `numCallsInGeneralQueue` = `numActiveGeneralHandler` = 0. Pre-freeze instrument check `cluster-run.sh instcheck`
> (boot IC, key unset: 400 puts, online 1000 refused, 400 puts, same hold) exercises every band once.

"""
A["**B3h. Controls.**"] = """> **A9 (stage 4, 2026-12-08, audit, before any reading) — B3f frozen bands and B3g mapping** (replace the "≈ ±5 % /
> ±20 %" and the "live `[B` above baseline" column; applied by `harness/analyze_cluster.py`). E = predicted plateau of
> `numCallsInGeneralQueue` (C0 300, C1 750, C2 750, C2a 300, C2b 300, C3 3000, C4a 150, C4b 750, C4c 750),
> N = E + 30 (30 handlers held in `prePut`), n = 4000, VB = 131,072 B.
> - plateau: max of `numCallsInGeneralQueue` over the non-NA 1-s samples from FLOOD_START + 20 s to hold-off = E
>   **exactly** (one client connection is served by one Netty event-loop thread, so `dispatch` is never concurrent and
>   the soft check cannot overshoot; the 20 s skip covers the JMX 10-s cache; at least 10 valid samples).
> - client: `done_ok` = N, `rejected_tooBig` (count message) = n - N, byte-cap rejections = 0, dropped = other = 0.
> - validity: max `numActiveGeneralHandler` in the window = 30; Instantiated line `numCallQueues=3,
>   maxQueueLength=<100|1000|50>, handlerCount=30`; the `UnpooledByteBufAllocator` line; one reload line per update.
> - WARN: a refused value (> 250) adds exactly one "Requested soft limit V exceeds queue hard limit/capacity 250"
>   line; an accepted value adds none.
> - memory (A7): dInt = NMT Internal committed (P - B0) in [0.9 x N x VB - 8 MiB, 2.4 x N x VB + 8 MiB] per phase: a
>   held frame (~131.3 KB) pins between itself and one power-of-two cumulation buffer (256 KiB; orders 42/43 measured
>   2.0x), plus 8 MiB for other NMT Internal movement. Relation: a refused-online phase holds what its reference holds,
>   |dInt(x) - dInt(ref)| <= 0.2 x dInt(ref) + 8 MiB for C2~C1, C2a~C0, C2b~C0, C4c~C4b. (C3's band, >= 0.9 x 3030 x VB
>   - 8 MiB = 333 MiB, is above C1's upper bound 242 MiB, so memory following the count is tested by the bands.)
> - Recorded only: histogram Total and `[B`, VmRSS, `queueSize`, `exceptions.callQueueTooBig`, GC log.
> - Mapping: a refused phase (C2, C2a, C2b, C4c) with plateau or `done_ok` above E/N, or C1/C4b below 750 → **Refuted**;
>   C3 plateau <= 750 (positive control) → **Not confirmed**; an invalid phase (active < 30, wrong Instantiated line,
>   allocator, no reload line), byte-cap rejections, or a missing reading → **Not confirmed**; any other missed band
>   (e.g. C0 at 750, a memory band, a WARN line) → **Partial — caps**; all met → **Confirmed — caps**.

"""
A["## C. Sources read"] = f"""> **A10 (stage 4, 2026-12-08, audit, before any reading) — B4 cleanup.** Instead of `rm -rf $RUN`, the run folder
> `{RUNF}` is trimmed: the source copy, the distribution copy, the HBase data/WAL/ZK dirs and `target/` are deleted;
> logs, conf, harness and readings stay (< 50 MB). The node lock is left to the coordinator.

"""


def main():
    txt = open(P).read()
    for anchor, block in A.items():
        i = txt.find(anchor)
        if i < 0 or txt.count(anchor) != 1:
            sys.exit("anchor not unique/found: " + anchor)
        txt = txt[:i] + block + txt[i:]
    open(P, "w").write(txt)
    print("inserted %d blocks" % len(A))


if __name__ == "__main__":
    main()
