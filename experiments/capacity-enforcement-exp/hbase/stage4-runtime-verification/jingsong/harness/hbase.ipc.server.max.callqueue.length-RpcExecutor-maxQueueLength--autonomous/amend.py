#!/usr/bin/env python3
"""Stage-4 o53: insert the dated audit amendments A1-A10 (2026-12-08, before any reading of run 1) into
case-amended.md, each just before the heading named, i.e. at the end of the text it changes.
Usage: amend.py <case-amended.md>   (run once on a fresh copy of case-as-filed.md)"""
import sys

P = sys.argv[1]
RUNF = "/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength-run1"
A = {}
A["**B2b. Knobs.**"] = f"""> **A1 (stage 4, 2026-12-08, audit, before any reading) — B2a build and run.** No `mvn install` of any kind (it
> would overwrite the shared `~/.m2` HBase 2.6.7 artifacts, which already hold every module). The source copy is made
> with `copy-source.sh pc72:{RUNF}/src` (one-commit git baseline); the probe class is copied into
> `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/` of that copy and run with Maven online:
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueLengthCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (`-Dsurefire.Xmx` is a property inside `${{hbase-surefire.argLine}}`; no `-DargLine`; Parallel GC, `-Xms1000m`).
> Results are read from the surefire counts and the printed `O53-` lines, not from Maven's exit code. Script:
> `harness/unit-run.sh` (modes `precheck`, `instcheck`, `run`).

"""
A["**B2f. Predictions.**"] = """> **A2 (stage 4, 2026-12-08, audit, before any reading) — B2c–B2e probe as run.** The probe is
> `harness/TestCallQueueLengthCap.java` (tags `RPCTests`, `MediumTests`; one `@Test` running the steps in a fixed
> order). Changes from the sketch above; none changes the claim, the steps or the predicted counts:
> - Each call is a `CallRunner` subclass (no-op `run()`/`drop()`) whose `RpcCall` is a `java.lang.reflect.Proxy` stub
>   holding the payload `byte[S]` (`getSize()` = S), not a Mockito mock (Mockito keeps every invocation's arguments
>   reachable, order 2). `PriorityFunction` is `null` (unused by a FIFO executor). The executor is built exactly as in
>   B2c (`FastPathBalancedQueueRpcExecutor("default.FPBQ", 10, "fifo", L, null, conf, null)`, factor 0.1 on `conf`,
>   key set when L ≠ −1), never started.
> - `dHeap` is read with `jcmd <pid> GC.class_histogram` (JDK 8 jcmd; live objects after a full GC), `Total` line,
>   after `System.runFinalization()` + `System.gc()` twice, before and after each step group (replaces `MemoryMXBean`
>   after `System.gc()`, which counts TLABs, orders 16/26). A discarded warm-up arm `W` (L unset, 1000 dispatches of
>   1 MiB) runs first and every baseline is taken after it (order 7). Each arm's queue is cleared after its reading.
> - Arms, in order: `W`; sweep L = −1, 5, 100, 250, 400 (1000 × 1 MiB each); `R5` = the resize step (ctor 5: 50
>   dispatches, resize 200, 400 dispatches, resize 300, 400 dispatches; 1 KiB calls); `R400` (ctor 400: resize 300,
>   600 dispatches; 1 KiB); concurrency step (L = 5, 16 threads × 200 dispatches of 1 KiB released by one
>   `CountDownLatch`, **20 repeats** with a fresh executor each, instead of one); positive control (L = 100000,
>   300 × 1 MiB). The resize uses the arm's own `conf` (key set to the new value, then `resizeQueues(conf)`), as B2e.
> - Every reading is printed as one `O53-` line (`O53-JVM`, `O53-ARMSTART`, `O53-STEP`, `O53-HISTO`, `O53-ARM`,
>   `O53-RACE`, `O53-RACESUM`); the WARN text is taken from the surefire `-output.txt`. The bands are applied by
>   `harness/analyze_unit.py`, not by JUnit assertions (an assertion would stop the test at the first miss).
> - Env `O53_MODE=instcheck` runs the same arms with S = 64 KiB and 2 race repeats (pre-freeze instrument check only,
>   never a reading of run 1).

"""
A["**B2g. Readings.**"] = """> **A3 (stage 4, 2026-12-08, audit, before any reading) — B2f frozen bands.** The table and text above are the bands,
> made exact: counts (`accepted`, `qsize`, `soft`, `hard`, number of queues) exact as in the table and the resize line
> (R5: 5; soft 200; +195 → 200; 300 refused, soft 200; +0 → 200; hard 250 throughout. R400: soft 300, hard 400; +300 →
> 300); `bytes` = qsize × S exactly; exactly one WARN line, with the text `Requested soft limit 300 exceeds queue hard
> limit/capacity 250`; every one of the 20 concurrency repeats 5 ≤ qsize ≤ 20 (hard 250); control accepted = qsize = 300,
> soft = hard = 100000. dHeap bands as filed, in MiB at S = 1 MiB: unset [90, 115], 5 [0, 15], 100 [90, 115] (the
> table's "≈ 100 MiB" given the unset row's band, same expected value), 250 [225, 285], 400 [360, 455], control
> [270, 345]; and dHeap/(qsize × S) in [0.9, 1.15] for L = unset, 100, 250, 400 and the control.
> **Resolution and allowance:** the histogram `Total` is byte-exact for live objects after a full GC; per queued call
> the probe adds ≈ 150–250 B of objects (call, proxy, handler, queue node: ≤ 0.1 MiB at 400 calls) and the baseline
> drifts by < 1 MiB between arms after the warm-up; both are inside every band (the nearest edge is ≥ 10 MiB from the
> expected value Q × 1 MiB). The instcheck (S = 64 KiB) applies the same bands in units of S.

"""
A["**B2h. Controls.**"] = """> **A4 (stage 4, 2026-12-08, audit, before any reading) — B2g mapping to a verdict, incl. missing data.**
> Refuted: any row above marked "claim wrong", "traced wrongly" or "not effective" (single-thread qsize > soft, qsize >
> hard, hard ≠ max(L, 250), the refused resize to 300 taking effect, any concurrency qsize > 250). Not confirmed: dHeap
> flat (< 10 % of qsize × S at L = 400) while the control moves (harness defect), or the control's dHeap < 10 % of
> 300 × S (instrument void), or any reading missing/`NA` (a missing `O53-` line, a histogram without its `Total`).
> Partial (does not settle, tier rule): any other band missed, including a concurrency qsize in (20, 250] ("soft limit
> weaker than traced") and a missing or different WARN text. Confirmed — caps: every band met. Applied by
> `harness/analyze_unit.py` (frozen with this file; known-answer inputs in `harness/known-answer/unit-*`).

"""
A["**B3b. Knobs.**"] = f"""> **A5 (stage 4, 2026-12-08, audit, before any reading) — B3a environment, hold and client.**
> - No build: the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied to
>   `{RUNF}/cluster/hbase` (environment.md §4) and never modified; `mvn install` / `assembly:single` are not run.
> - Daemons via `hbase-daemon.sh --config <dir>` (ssh to localhost fails on these nodes): ZooKeeper + HMaster from
>   `conf-master` (1 GiB heap, G1), the RegionServer from `conf-rs`. `conf-rs/hbase-site.xml` holds the fixed part of
>   B3a as filed plus `hbase.netty.rpcserver.allocator=unpooled` (see A6) and the per-boot L and byte cap.
>   RegionServer JVM: `-Xms4g -Xmx4g -XX:+UseG1GC -XX:MaxDirectMemorySize=4g -XX:NativeMemoryTracking=summary` + GC log
>   (`HBASE_HEAPSIZE=4g` as filed, made fixed; G1 set explicitly because `bin/hbase` adds CMS when `HBASE_OPTS` is unset).
>   Data, logs and pids under `{RUNF}/cluster/`. Default ports (checked free first).
> - Hold: `harness/cq/QueueHoldObserver.java` (order 51) replaces `SleepObserver`: the same `prePut` hook, but it
>   sleeps in 100 ms steps only while a flag file exists (≤ 900 s) and then bypasses the put, so a hold can be released
>   at once (a 1-h `Thread.sleep` would hold the RegionServer's shutdown, B4). It is attached to table `cq` (family `f`,
>   `DisabledRegionSplitPolicy`) as a table coprocessor with `qhold.flag.path`, created once in a `setup` boot.
> - Client: `harness/cq/QueueFlood.java` (order 51, extended) replaces `QueueFiller`: one `AsyncConnection` (one Netty
>   channel → one dispatching event-loop thread, as B3a), `hbase.client.retries.number=0`, operation/RPC timeout 900 s;
>   it sends W unpaced puts of V = 524,288 B (one shared value array, distinct rows) and, where stated, a **second burst
>   of W puts at +20 s**; it classifies each failure by its message ('too many items queued' = count check;
>   'max.callqueue.size too small' = byte check). Reason: the retrying `QueueFiller` hides how many calls were admitted
>   and which check refused them; with retries 0 the admitted count (= plateau + 10) and each refusal are exact, and the
>   second burst keeps the "rejections keep rising while the queue stays flat" observation of B3g.
>   Client JVM `-Xmx4g -XX:MaxDirectMemorySize=4g`. Script: `harness/cluster-run.sh` (`precheck`, `setup`,
>   `instcheck`, `boot K0..K4`), run in order by `harness/chain.sh`.

"""
A["**B3e. Procedure.**"] = """> **A6 (stage 4, 2026-12-08, audit, before any reading) — B3d instruments.**
> - JMX `sub=IPC` + `sub=Server` sampled every **1 s** (`harness/jmxread.py`) instead of 10 s (RegionServer IPC values
>   are cached ~10 s, orders 10–12, 38); the plateau is the max of `numCallsInGeneralQueue` over the non-NA samples in
>   [FLOOD_START + 20 s, HOLD_OFF), and it must be flat (min = max) over that window.
> - Held memory: `hbase.netty.rpcserver.allocator=unpooled` on the RegionServer (the default pooled allocator keeps
>   whole 4 MiB chunks and, with `heap`, still pools; orders 45, 47, 48, 51). Then **ΔM = Δ(NMT `Internal` committed)
>   + Δ(histogram `[B` bytes)** between B0 (just before the flood) and P (FLOOD_START + 40 s, after the second burst),
>   each after `jcmd GC.run` twice and a live `GC.class_histogram` (full GC), with `VM.native_memory summary`: NMT
>   Internal holds the unpooled direct request frames (order 51), `[B` holds heap copies (the running puts' value
>   copies, order 44). This replaces "live heap total + `nettyDirectMemoryUsage`" (pooled-arena chunk bytes; and the
>   histogram `Total` is inflated by the RegionServer report's text of running requests, order 44). Histogram `Total`,
>   VmRSS, `queueSize`, `nettyDirectMemoryUsage` and `exceptions.callQueueTooBig` are recorded only.
> - Client: `QF` lines every 5 s and `QF FINAL` (admitted `done_ok`, refusals by check), `QF BURST2_BEFORE`.
> - Validity per boot: the RS log line `Instantiated default.FPBQ.Fifo with queueClass=class
>   java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=<100|50|250|1000>, handlerCount=10`, the
>   `UnpooledByteBufAllocator` line, `/conf` keys, `numActiveGeneralHandler` = 10 in every window; per update
>   `Reloading the configuration from disk` +1 and the WARN count/text.

"""
A["**B3f. Predictions.**"] = """> **A7 (stage 4, 2026-12-08, audit, before any reading) — B3b, B3c, B3e made exact.** Five boots on one data dir
> (table `cq` created in the `setup` boot), each started fresh (line 169 runs at RS start), `max.callqueue.size`
> 1 GiB unless stated:
> - K0: L unset — phase `Munset` (W = 200, second burst).
> - K1: L = 50 — `M50` (W = 200, second burst); `O1` (W = 500, second burst; the online run's first segment);
>   `update_config` to 200 → `O2` (W = 500, second burst); `update_config` to 400 → `O3` (W = 500, second burst).
> - K2: L = 250 — `M250` (W = 400, second burst).
> - K3: L = 1000 — `M1000` (W = 1600, second burst); then control C2 (W = 300, **no** second burst: the point is
>   offered load below the cap).
> - K4: L = 1000, `max.callqueue.size` = 134217728 — control C1 (W = 1600, second burst).
> Each boot: wait for master initialization and 3 online regions, check validity (A6), a sequential warm-up of 20 × 1 KiB
> and 20 × 512 KiB puts with no hold (all must succeed; discarded), 15 s idle, start the 1-s sampler. Each phase:
> MEM B0; hold on (touch flag); flood (W puts, second burst at +20 s of the client's start); MEM P at FLOOD_START
> + 40 s; hold off at FLOOD_START + 60 s; wait for the client to finish and the general queue to be empty and no
> handler active. Duration 60 s per phase instead of 300 s / 420 s: nothing drains during a hold, so the plateau is
> constant; histograms at +40 s instead of +120/+240 s.
> **Online steps** are sent between phases, with the hold off and the queue empty: edit `conf-rs/hbase-site.xml`, then
> `update_config '<servername>'` in `hbase shell`. Reason (source, not a reading): `update_config` is an admin RPC
> served from the same general queue (order 51 saw the reload run on a `default.FPBQ` handler), so sent at t = 120 s
> into a full queue with all handlers held, as B3e step 3 says, it would itself be refused or wait behind the held calls.
> Stop: `hbase master stop --shutDownCluster`, wait for each JVM pid (not the pid file), TERM/KILL fallback as B3e 2g,
> ZooKeeper stopped; no java process and no port left before the next boot.

"""
A["**B3h. Controls.**"] = """> **A8 (stage 4, 2026-12-08, audit, before any reading) — B3f frozen bands, B3g mapping.** V = 524,288 B; one queue;
> 10 handlers held; admitted N = plateau + 10.
> - Plateau (A6 window), exact: Munset 100, M50 50, O1 50, O2 200, O3 200, M250 250, M1000 1000, C2 290; C1 in
>   [243, 245]: the byte check admits floor(134,217,728 / s) calls with s the frame size (524,288 B + header, param and
>   cell overhead, a few hundred bytes, < 2 KiB) = 255 → 245 queued, with −2 for any other call counted in
>   `callQueueSizeInBytes` at that moment. Flat (min = max) over the window.
> - Client: `done_ok` = plateau + 10; count-check refusals = sent − `done_ok` and byte-check refusals 0 (C1: byte-check
>   refusals = sent − `done_ok`, count-check 0); C2: no refusal; dropped/other 0. Rising: refusals between `QF
>   BURST2_BEFORE` and the `QF HOLD t=40` line = W (the whole second burst refused while the plateau stays flat).
> - ΔM (A6), MiB, as filed: Munset [50, 150], M50 [25, 75], M250 [125, 375], M1000 [500, 1500], C1 [120, 375], C2
>   [145, 435]; O1 as M50 [25, 75]; O2 and O3 ("follows count") [80, 300] = [0.8, 3] × 200 × V. Relations as filed:
>   ΔM / (plateau × V) in [0.8, 3] for every phase; ΔM(M1000) / ΔM(M250) in [3, 5]; plus |ΔM(O3) − ΔM(O2)| ≤ 0.2 ΔM(O2)
>   + 8 MiB. **Resolution and allowance:** NMT Internal 1 KB, histogram byte-exact; JVM/instrument noise ≤ 8 MiB
>   (order 51: Internal returned to within 0.4 MiB before every phase). Source-derived expectation: each held frame
>   pins one power-of-two cumulation buffer, 1 MiB for a 512 KiB put (`NettyRpcFrameDecoder` retained slice; orders
>   43/51 measured 1.9–2.1 × V per held call), plus 0.5 MiB of heap per running put (its value copy, order 44): Munset
>   ≈ 115, M50 ≈ 65, M250 ≈ 265, M1000 ≈ 1015, C1 ≈ 260, C2 ≈ 305, O2 ≈ 215 MiB — every one ≥ 10 MiB inside its band.
> - Updates: reload line +1 for each `update_config` (validity); O2 (200 ≤ 250): no WARN; O3 (400): one WARN
>   `Requested soft limit 400 exceeds queue hard limit/capacity 250`.
> - Mapping (B3g rows): **Refuted** — a main/online plateau above its value or growing in the window (count not
>   enforced), O3 above 200 (refused value took effect), refusals not rising with the second burst in a main phase,
>   or ΔM flat across L (ΔM(M1000) − ΔM(M50) < 25 MiB) while C2 moves ≥ 25 MiB. **Not confirmed** — C1 or C2 off its
>   band (control failed), no refusal in a main phase (limit never reached), byte-check refusals in a count phase,
>   `numActiveGeneralHandler` ≠ 10, a wrong Instantiated/allocator line or a missing reload, ΔM flat with C2 flat too
>   (instrument blind), or any reading missing. **Partial** (does not settle) — any other band missed, incl. O2 not
>   reaching 200 ("not reloaded online") and a missing WARN. **Confirmed — caps** — every band met. Applied by
>   `harness/analyze_cluster.py` (frozen; known-answer inputs `harness/known-answer/cluster-*`; an all-NA JMX sample is
>   skipped, order 43).

"""
A["## C. Sources read"] = """> **A9 (stage 4, 2026-12-08, audit, before any reading) — B4 cleanup.** The run folder is trimmed, not deleted: the
> source copy, the distribution copy, HBase data/WAL/ZooKeeper dirs and `target/` are removed; logs, configurations,
> harness, GC logs, NMT summaries, gzipped histograms and readings are kept (< 50 MB). Nothing may be left running:
> no java process, no listener on 2181/16000/16010/16020/16030, no helper process of the user.
>
> **A10 (stage 4, 2026-12-08, audit, before any reading) — analysis scripts are part of the design.** `analyze_unit.py`
> and `analyze_cluster.py` (with `known_answer.py` and its inputs) are frozen with this file; their sha256 values are in
> the results file's "Analysis scripts at freeze" table. A change after the first reading is run beside the frozen
> script and reported as an owner call.

"""


def main():
    s = open(P).read()
    for k, v in A.items():
        assert s.count(k) == 1, k
        s = s.replace(k, v + k)
    open(P, "w").write(s)
    print("inserted %d blocks" % len(A))


if __name__ == "__main__":
    main()
