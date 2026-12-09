import sys
p = sys.argv[1]
s = open(p).read()

A1 = """
> **Amendment A1 (stage 4, 2026-12-08, before the freeze) — B2a unit runbook.** Use the per-case copy made by
> `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1/src` (not `rsync` to
> `/mydata/hbase-cq`), and **no `mvn install`**: the filed `mvn -pl hbase-server -am install` would overwrite the shared
> `~/.m2` 2.6.7 artifacts. The node's `~/.m2` already holds the 2.6.7 build. Run online Maven from the copy:
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueLengthCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -DfailIfNoTests=false`
> (surefire `argLine` = `hbase-surefire.argLine`: `-Xmx3g -Xms1000m`, no GC flag → Parallel GC on JDK 8), then upstream
> `TestSimpleRpcScheduler` the same way as a regression check. Read surefire's Tests run / Failures / Errors, not Maven's
> exit code. All arms run in **one** surefire fork as one ordered `@Test` (A2 replaces the `getUsed()` heap reading that made
> "one method per invocation" necessary). Script: `harness/unit-run.sh` (precheck = copy the class + test-compile; run).
"""

A2 = """
> **Amendment A2 (stage 4, 2026-12-08, before the freeze) — B2c–B2e unit instruments.** Not a change of claim, knob values or
> workload; it fixes instruments that cannot give the filed readings.
> - **No Mockito for the calls.** Each call is a `ProbeCall extends CallRunner` (`super(null, stub)`: `rpcServer` null, so no
>   `addCallSize`) whose `RpcCall` is a `java.lang.reflect.Proxy` stub holding the `byte[1048576]` payload, as a `ServerCall`
>   holds its frame (`getSize` = payload length, `getHeader` = a NORMAL_QOS header, `getRequestUser` = empty). Mockito mocks
>   record every invocation and keep its arguments reachable (orders 2, 7), which would add retained objects per call.
> - **`PriorityFunction`** is an anonymous class returning NORMAL_QOS (not a Mockito mock). The first call's entry into the
>   handler is confirmed with a latch (`started.await(10 s)`), not Awaitility.
> - **Heap reading:** `jcmd <own pid> GC.class_histogram` `Total` (live objects, after a full GC), taken after
>   `System.runFinalization()` + `System.gc()` twice, replaces `MemoryMXBean.getHeapMemoryUsage().getUsed()` (TLAB-granular
>   and includes the reading thread's fresh TLAB: orders 16, 26). Taken before the workload (direct: after the queue is
>   built; scheduler: after `start()`, before the first dispatch) and at saturation.
> - **Warm-up:** a discarded arm W (the scheduler arm at L = 50) runs first; every baseline is taken after it (order 7).
> - **Arms, in one fixed order:** W; D (direct queue, C = 250, 300, 600; constructor as in the sketch:
>   `(C, 3600000, 100, 0.8, ., ., C)`; K = 800 offers; also records the index of the first refused offer and any accept after a
>   refusal); S (scheduler, codel, L = 50, 250, 300, 600; `SimpleRpcScheduler(conf, 1, 0, 0, prio, QOS_THRESHOLD)`; first call held,
>   then 799 dispatches); SF (the B2e step 3 fifo control, same L); R (race: same set-up as S, then 8 threads released by a
>   `CyclicBarrier` each dispatch 100 calls; after each accepted dispatch the thread records `getGeneralQueueLength()` into a
>   running maximum; final length after all threads join; 20 trials per L, L = 50, 300, 600). The executor's queue class,
>   queue count, `currentQueueLimit`, `queueHardLimit` (via reflection on `SimpleRpcScheduler.callExecutor`) and
>   `getNumGeneralCallsDropped()` are printed with every S/SF/R line.
> - Every reading is one `O42-<arm> key=value …` line in the surefire output; `harness/analyze.py unit` applies the A3 bands.
"""

A3 = """
> **Amendment A3 (stage 4, 2026-12-08, before the freeze) — B2f/B2g unit bands and verdict mapping.** The filed numbers are
> kept; tolerances that were missing are set from a source count of retained copies, and a verdict mapping is added.
> - **Retained copies per accepted call (counted from the probe and the source):** one `byte[1048576]` = 1,048,592 B in a
>   histogram (16-B array header), held by the proxy stub of the `ProbeCall` in the deque (`LinkedBlockingDeque.Node`,
>   `AdaptiveLifoCoDelCallQueue.java:76`) or `LinkedBlockingQueue.Node` (fifo), plus ≈ 150–250 B of `ProbeCall`, proxy,
>   handler and node objects. The scheduler arms also hold the call in the handler (L + 1 calls). Rejected calls are dropped
>   by the test at once, so they are garbage at the reading. No other copy exists on this path.
> - **Instrument allowance:** heap bands are the filed ± 10 % of n × 1,048,592 B, widened to at least ± 4 MiB (class metadata
>   loaded by the arm, JIT and logging objects; histogram resolution is exact for live objects).
> - **Bands.** D: accepted = C, rejected = 800 − C, first refusal at offer C + 1, no accept after a refusal, `size()` = C
>   (exact); heap Δ ∈ C × 1,048,592 × [0.9, 1.1] (≥ ± 4 MiB). S: of the 799, accepted = L, rejected = 799 − L, `queueLen` = L
>   (exact, also after the histogram); heap Δ ∈ (L + 1) × 1,048,592 × [0.9, 1.1] (≥ ± 4 MiB); heap Δ(600) / heap Δ(300) ∈
>   [1.8, 2.2]. SF: the same counts and heap band (control). R: L = 50: every trial's final length ∈ [50, 57] and running
>   maximum ≤ 57; L = 300 / 600: every trial final = L and running maximum ≤ L; accepted + rejected = 800 every trial.
> - **Validity:** first dispatch accepted and the handler entered; queue class `AdaptiveLifoCoDelCallQueue` (S, R) or
>   `LinkedBlockingQueue` (SF), one queue, `currentQueueLimit` = L, `queueHardLimit` = max(L, 250); no CoDel drop and nothing
>   ran or was dropped while held; a heap Δ below 50 % of accepted × S (B2g row "payload not retained": harness error).
> - **Verdict mapping (B2g).** A validity failure → **Not confirmed** (invalid run). A count above the cap (D accepted or
>   `size()` > C, or an accept after a refusal; S `queueLen` or accepted > L; R final or running maximum > L for L ≥ 250, or
>   > 250 for L = 50) → **Refuted** (B2g rows 2–3, "claim wrong"). A heap Δ above its upper band → **Refuted for memory**
>   (B2g row "heap grows with K"). Any other miss (a count below the band, a heap band, the ratio, R at L = 50 in (57, 250],
>   an SF control) → **Partial** (does not settle). All bands met → **Confirmed — caps** (B2g row 1).
"""

A4 = """
> **Amendment A4 (stage 4, 2026-12-08, before the freeze) — B3a cluster runbook.** Same claim, knobs and workload; set-up
> steps that cannot run as written on these nodes are replaced. Script: `harness/cluster-run.sh`.
> - **No build:** the filed `mvn clean install` + `assembly:single` would overwrite the shared `~/.m2`; the node already has the
>   rel/2.6.7 (Hadoop-3 profile) build. Copy `/mydata/jingsong-s4-hbase/hbase-2.6.7` to `$R/cluster/hbase`
>   (`$R` = `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1`); data, logs and pids under
>   `$R/cluster/` (not `/mydata/hbase-cq`).
> - **Daemons:** `start-hbase.sh` needs ssh to localhost, which fails on these nodes: start ZooKeeper, the master and the
>   RegionServer with `hbase-daemon.sh --config <dir> start …`; stop with `hbase master stop --shutDownCluster`, wait for each
>   JVM pid, then stop ZooKeeper. Two conf dirs: `conf-master` (ZooKeeper + HMaster: `HBASE_HEAPSIZE=1g`,
>   `hbase.master.handler.count=30`) and `conf-rs` (the RegionServer: every filed RS property, `HBASE_HEAPSIZE=2G`,
>   `HBASE_OFFHEAPSIZE=2G`, `HBASE_REGIONSERVER_OPTS=-Xms2g -XX:NativeMemoryTracking=summary` + GC log). `HBASE_OPTS` stays unset
>   (CMS, the shipped JDK 8 default). `hbase.ipc.server.callqueue.handler.factor` is not set (0.1 → one queue for one handler);
>   `hbase.netty.worker.count` is not set (default, so the race variant's connections land on different event loops).
> - **Blocking observer:** `qtest.GatePutObserver` (same `prePut` 50-ms wait loop as the filed `HoldObserver`, using the
>   3-argument `prePut`; gate path from the RS conf key `test.gate.file` = `$R/cluster/hold`), compiled against
>   `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client classpath and cannot compile a
>   coprocessor) and put in `lib/`. Table `cq`, family `f`, created once with `DisabledRegionSplitPolicy` (one region for all
>   arms: each arm writes ≈ 0.6 GiB after the hold, and the default policy splits at 256 MiB) and the gate attached.
> - **Client:** `qtest.QFill` (the filed `QueueFill` plus counters): one `AsyncConnection`, retries 0, RPC and operation
>   timeouts 900 s, the region location fetched before the burst, N `AsyncTable.put`s of rows `<prefix>%05d` with one shared
>   random value of S bytes, issued without waiting; every 5 s during the hold it prints
>   `QFILL HOLD … done_ok rejected_tooBig dropped other pending`, then waits for all futures and prints `QFILL FINAL`. It
>   classifies a failure as tooBig if its cause chain holds `CallQueueTooBigException` or "Call queue is full"
>   (`QFill --selftest` known-answer). JVM `-Xmx4g -XX:MaxDirectMemorySize=4g` (800 × 1 MiB requests are serialized into
>   direct buffers at once; the filed 1 GiB could fail in the client); race clients `-Xmx1g`.
> - **Each arm is a full restart** (ZooKeeper, master, RS) on the same data dir (the filed RS-only restart would also work; a
>   full restart gives every arm the same fresh state).
"""

A5 = """
> **Amendment A5 (stage 4, 2026-12-08, before the freeze) — B3c–B3e observables and timeline.**
> - **Warm-up per arm** (gate absent, sequential): `QFill 20 1024` then `QFill 2 1048576`; all must succeed. It replaces the
>   shell `put`, which does not warm the client path used by QFill (order 1).
> - **Memory reading ΔM** = Δ(`jcmd GC.class_histogram` `Total`, live, after two `jcmd GC.run`) + Δ(NMT `Internal` committed,
>   `jcmd VM.native_memory summary`) of the RS, between B0 and a later point. With `allocator=unpooled` the frames are Netty
>   unpooled **direct** buffers (`Unsafe.allocateMemory` → NMT Internal on JDK 8); the heap part is added so that any heap copy
>   is not missed. It replaces the NMT `baseline`/`summary.diff` pair (same quantity) and `jstat`. VmRSS, NMT total and the
>   `[B` line are recorded only.
> - **Timeline of a held arm** (L10 = key unset, L50, L300, L600, PC, FIFO): 1-s JMX sampler of `sub=IPC` and `sub=Server`
>   (JMX caches 10 s: orders 10–12); B0; gate on; `QFill 800 1048576` at t0; P at t0 + 60; **second burst** at t0 + 70:
>   `QFill 200 1048576` on a new connection (all must be refused; this makes "no growth while rejections continue", B3f/B3g,
>   testable, since the single burst of 800 ends within seconds); P2 at t0 + 100; gate off at t0 + 120; wait for both clients;
>   DRAIN 15 s later. Count and size windows: W1 = [t0 + 30, t0 + 65), W2 = [t0 + 80, gate off − 1).
> - **Race** (R300, R50): one boot per L, 5 trials: gate on, 8 `QFill 100 1048576` started together (`-Xmx1g`, 40-s hold),
>   window [t0 + 25, gate off), gate off at t0 + 42, wait for the 8 clients, 10 s pause.
> - **Online** (B3e step 5): boot at L = 600; with the gate **off** (the `update_config` RPC is NORMAL priority and would wait
>   behind, or be refused by, a held handler and full queue: o41 runbook defect D1) set 300 and `update_config`, 15 s, fill A
>   (`QFill 800`, P at t0 + 45, gate off at t0 + 60), drain; set 900 and `update_config`, 15 s, fill B the same way.
> - **NH** (B3e step 7, no hold): boot at L = 600, B0, `QFill 800 1048576` without the gate, DRAIN 15 s after it exits.
> - **PC** (B3e step 6): L = 600 with `max.callqueue.size=209715200`, held-arm timeline. **FIFO** (B3e step 8): L = 300 with
>   `callqueue.type=fifo`, held-arm timeline.
> - **Recorded only (no band):** client `done_ok` / `dropped` after the gate opens (the filed "ok" numbers), NH client counts,
>   `numLifoModeSwitches`, VmRSS, NMT total, heap old-gen, ΔM at DRAIN of held arms, the fitted slope of ΔM against L + 1.
"""

A6 = """
> **Amendment A6 (stage 4, 2026-12-08, before the freeze) — B3f/B3g cluster bands and verdict mapping.**
> - **Retained copies per queued call (source count):** the frame is `readRetainedSlice` of the `ByteToMessageDecoder`
>   cumulation (`NettyRpcFrameDecoder.java:103`); the cumulation grows by powers of two and is replaced, not reused, while a
>   slice holds it, so a 1 MiB + ε frame pins one ≈ 2 MiB direct buffer (ratio r ≈ 2, never below 1; o41 measured 2.0 with the
>   heap allocator). The parsed `param` aliases the frame (`ServerRpcConnection.createCis` `enableAliasing(true)`; the shaded
>   protobuf `ByteInputDecoder.readBytes` wraps instead of copying), so no second copy of the value. Fixed extras: the
>   `ByteBuffAllocator` reservoir (≤ 64 × 65 KiB ≈ 4 MiB direct for one handler). **Allowance:** −16 MiB / +32 MiB on every
>   ΔM band (reservoir, NMT Internal bookkeeping, metrics/JMX objects in the live histogram). The filed NMT ranges
>   (11–25, 51–110, 300–650, 600–1300 MiB) are these bands without the allowance.
> - **Held arm, L_eff = L (10 when unset), a = L_eff + 1 admitted:** C1 `numCallsInGeneralQueue` = L_eff in every W1 sample and
>   ≤ L_eff over the whole hold; C2 server Δ`exceptions.callQueueTooBig` (from B0) = 799 − L_eff in W1, and every client line
>   in W1 has `rejected_tooBig` = 799 − L_eff, `pending` = a, `done_ok` = 0, `other` = 0; C3 `queueSize` ∈ [a × 1,048,576,
>   a × 1,049,600] B in W1; C4 ΔM(B0→P) ∈ [a × 1.0 MiB − 16 MiB, a × 2.2 MiB + 32 MiB]; C5 ΔM(L600) / ΔM(L300) ∈ [1.7, 2.3]
>   (filed 2.0 ± 0.3); C6 after the second burst: count = L_eff in W2, server Δ = 999 − L_eff in W2, the burst client's FINAL
>   `rejected_tooBig` = 200 and `other` = 0, and ΔM(P2) − ΔM(P) ∈ [−16, +16] MiB; C7 `memStoreSize` flat in the window
>   (control). Validity: RS log `Instantiated default.FPBQ.Codel with queueClass=class …AdaptiveLifoCoDelCallQueue;
>   numCallQueues=1, maxQueueLength=L_eff, handlerCount=1`, `Using …UnpooledByteBufAllocator`, RS command line `-Xmx2G
>   -Xms2g … NativeMemoryTracking=summary`, warm-up all ok, `numActiveGeneralHandler` = 1 in every window sample,
>   `numGeneralCallsDropped` = 0.
> - **Race:** R300 every trial: count = 300 in every window sample and ≤ 300 over the trial; server Δ for the trial = 499; the 8
>   clients' last in-window lines sum to `pending` 301, `rejected_tooBig` 499, `other` 0. R50 every trial: count stable at
>   q ∈ [50, 57], ≤ 57 over the trial; server Δ = 799 − q; clients sum to `pending` q + 1, `rejected_tooBig` 799 − q.
> - **Online:** fills A and B: count = 300 (≤ 300 over the fill), server cumulative Δ 499 / 998, client `rejected_tooBig` 499
>   and `pending` 301 with `done_ok` 0, ΔM ∈ band for the observed count + 1; exactly two "Reloading the configuration from
>   disk." lines (validity: both updates were applied); exactly one WARN `Requested soft limit 900 exceeds queue hard limit/capacity 600` and no other.
> - **PC:** count stable at q ∈ [195, 200] (the byte cap binds first: ⌊200 MiB / (1 MiB + header)⌋ = 199 admitted → q = 198),
>   server Δ = 799 − q, clients `pending` q + 1, RS log has "is hbase.ipc.server.max.callqueue.size too small?", ΔM ∈ band for
>   q + 1 and below ½ ΔM(L600). **NH:** at DRAIN `numCallsInGeneralQueue` = 0 and `queueSize` = 0, and NMT Internal(DRAIN) −
>   Internal(B0) ≤ 64 MiB (≪ the ≥ 585 MiB lower bound of L600; the heap part is excluded because the puts now fill the
>   memstore). **FIFO:** the L300 bands with `default.FPBQ.Fifo` / `LinkedBlockingQueue`.
> - **Verdict mapping (B3g).** A validity failure → **Not confirmed** (invalid run; B3g rows "observer not attached",
>   "numGeneralCallsDropped > 0"). A count above the cap in a codel arm (C1 or C6 > L_eff; R300 > 300; R50 > 250; an online
>   count > 600) or fewer server rejections than 799 − L_eff → **Refuted** (B3g row 2). ΔM above its upper band, or ΔM rising by
>   more than 16 MiB after the second burst → **Refuted for memory** (B3g row 4). Any other miss (C2 client, C3, C4 low, C5,
>   R50 in (57, 250], online counts/WARN, a PC / NH / FIFO / C7 control) → **Partial** (does not settle). All met →
>   **Confirmed — caps** (B3g row 1).
"""

def ins_before(s, anchor, text):
    i = s.index(anchor)
    return s[:i] + text.lstrip("\n") + "\n" + s[i:]

s = ins_before(s, "**B2b. Knobs.**", A1)
s = ins_before(s, "**B2f. Predictions.**", A2)
s = ins_before(s, "**B2h. Controls.**", A3)
s = ins_before(s, "**B3b. Knobs.**", A4)
s = ins_before(s, "**B3f. Predictions.**", A5)
s = ins_before(s, "**B3h. Controls.**", A6)
open(p, "w").write(s)
