# hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous — attempt-2 design (stage 4-R)  <!-- file: results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2-design.md -->

Written 2026-12-08 (EST) by a fresh stage 4-R + stage 4 agent (Jingsong's HBase share, node `pc85`), before any
attempt-2 reading, per [`../../../../stage4-runtime-verification/redesign-playbook.md`](../../../../stage4-runtime-verification/redesign-playbook.md) §3.
Attempt 1: [results](hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md) (class **undetermined**),
its design = the case file's frozen copy (`hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/run1/case-amended.FROZEN.md`,
sha256 `88b8a834…5bcb`, amendments A1–A6). The case file is not edited in attempt 2.

## 1. Header

| Field | Content |
|---|---|
| Case file | [`hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md) (queue order HB 45) |
| Attempt | **2** (attempt 1: undetermined — unit Not confirmed, cluster Not confirmed) |
| Retry row | [`../retry-list.md`](../retry-list.md) row 10. Reason: "Both tiers hinged on design defects found after the reading: the unit heap instrument could not see request frames held in Netty's pooled direct arena (C1 0.60 MiB for 150 held 1 MiB calls), and the frozen cluster analysis read the client line printed 2.5–2.6 s after gate-off." What attempt 2 must change: "bands the unit tier on heap + Netty direct-pool chunk bytes (or uses SimpleRpcServer with the pool off …) and selects the client HOLD line by epoch before the GATE_OFF mark (analyze-v2.py)." Status: owner ruling 2026-12-08 (Jingsong): "re-run the affected tier(s) with the corrected design for a clean verdict" — the post-reading corrections of attempt 1 are **not** accepted as deciding evidence. |
| Tiers in attempt 2 | **Both tiers re-run** (unit B2 and cluster B3, every arm). No tier is carried from attempt 1. |
| Stage-3 estimate (unchanged) | `positive`. "When a server uses the FIFO scheduler, `maxQueueLength` limits how many calls can be admitted and not yet finished (queued plus running). Each admitted call holds its whole request buffer until a handler has run it. So the request memory pinned by the call queue is at most `maxQueueLength × request size`, and it grows linearly with the key. The cap counts calls, not bytes, and the separate byte cap `hbase.ipc.server.max.callqueue.size` can bind first." |
| Claim tested (B1, unchanged) | "With the FIFO RPC scheduler, the number of calls admitted and not yet finished never exceeds `hbase.ipc.server.max.callqueue.length` (`L`); every call beyond it is rejected with `CallQueueTooBigException`. As a result, the memory pinned by queued request buffers grows with `min(L, offered calls) × request size`, not with the number of calls offered. The claim is wrong if pinned memory follows the number of offered calls, or stays flat, regardless of `L` while the byte cap is not binding." |

The claim is not mis-stated: attempt 1's counts and its recorded-only memory readings are consistent with it; both
doubts are about instruments and analysis, so a redesign (not a stage-3 change) is the right path.

## 2. What changes and why

| # | Change | Attempt-1 defect it fixes (attempt-1 results §) |
|---|---|---|
| W1 | **Unit memory reading = heap + Netty direct together**, frozen before any attempt-2 reading: `heldAllB = [live-histogram Total(HOLD) − Total(BASE)] + [usedDirectMemory(HOLD) − usedDirectMemory(BASE)]` of the server channel allocator's pool (`HeapByteBufAllocator.DEFAULT` → its `PooledByteBufAllocator` delegate, whose **direct** arenas serve socket reads through `ioBuffer()`; heap-pool chunks are `byte[]` and are already inside `Total`). The allocator setting (`allocator=heap`, B2b) is kept, so the workload and knob are attempt 1's; only the instrument changes. A failed pool read (`poolOk=0`) makes the arm invalid. | D1 (§4.1 unit rows, §4.2 unit part 6): the heap-only `Total` saw ≈ 0 MiB in every arm incl. C1 (0.60 MiB for 150 held 1 MiB calls), because the frames sat in the pooled **direct** arena. |
| W2 | **Cluster memory reading = Δ`[B` + Δ NMT `Internal` (committed)** at P and P2 vs B0, so frames are counted wherever the RegionServer's Netty puts them (heap pool → `[B`; direct pool → NMT Internal on JDK 8). Band upper bound raised by +8 MiB for the direct side (two 4 MiB event-loop arena chunks). `-XX:NativeMemoryTracking=summary` on the RS becomes a validity condition. | Not an attempt-1 failure (the cluster frames were on the heap, Δ`[B` ≈ 2 MiB per held call), but D1 showed placement depends on the cumulation path; the lesson recorded from this case (order 45: "for ANY request/RPC-frame memory, freeze a band on heap AND direct together") is applied to both tiers. |
| W3 | **Cluster client reading selected by epoch**: the last `FLOOD HOLD` line whose `epoch` is **before the `WIN_END` mark** (written immediately before the gate file is removed, hence before `GATE_OFF`) and at least 30 s after `WIN_BEGIN`; the client's own `t=` label is not used. No such line → the arm is invalid. The known-answer inputs carry a post-gate line (t = 90, epoch after `GATE_OFF`, ok = n, pending 0) in every arm and the real `1.79…E9` epoch format. | D2 (§4.2 cluster part 6): the frozen `analyze.py` read the client's t = 90 line, printed 2.5–2.6 s after gate-off (the client's t0 starts after JVM start-up), and reported "Refuted (overshoot)". |
| W4 | **Pre-freeze end-to-end checks that exercise every band** with the real instruments: unit `instcheck` (one rep: W, L = 4, default, C1, C2 with an 8 MiB byte cap, Z; N = 20–40) and cluster `instcheck` (ICA L = 16 / N = 40, ICC1 uncapped / N = 64, ICC2 byte cap 16 MiB / N = 40) on the full arm timeline (90 s hold), each run through `analyze.py` (modes `unit-ic`, `cluster-ic`) and checked by hand. | Attempt 1's pre-freeze checks ran below every limit (2 echoes, 3 puts), so neither defect could show before the freeze. |

Everything else is attempt 1's frozen design (A1–A6): the same knob values, workload, arms, timeline, counts, band
formula for the unit tier, verdict mapping order, warm-ups and cleanup. Attempt-1 readings are used only as
calibration (§3) and never decide.

## 3. Calibration from attempt 1 (sizes and noise only; nothing here decides)

| Earlier reading (attempt 1, node `pc99`) | Used for | Source |
|---|---|---|
| Supplementary probe (recorded only): heap + direct chunks per admitted call 2.00–2.07 MiB; medians U4 4.03, default 36.09, L100 196.40, C1 300.60, C2 64.13 MiB; rep 2 of U4 and rep 3 of C2 put part of the frames into the heap pool (+4 / +8 MiB `poolChunkB`) and the total stayed 2 MiB per call | that the unchanged band `[a − 10, 4a + 12 + 0.004a]` (c ∈ [1, 4] from source, A3) is not tight against the expected ≈ 2 MiB/call, and that frames may split between heap and direct pools within one arm (so the reading must sum both) | attempt-1 `run1/unit-supp/rep*/lines.txt`, `run1/unit-supp/analyze-supp-unit.txt` |
| Unit counts: queueSize = L, execQueue = L − 2, tooBigLen = 150 − (L − 2), C2 31 admitted (frame 1,048,627 B accounted) | unchanged count predictions; 8 MiB instcheck cap → 7 admitted (7 × 1,048,627 = 7,340,389 ≤ 8,388,608 < 8 × 1,048,627) | attempt-1 `run1/unit/analyze-unit.txt` |
| Cluster Δ`[B` = 40 / 168 / 648 / 1288 / 136 MiB (≈ 2 MiB per held put + 8 MiB running-value copies); NMT Internal +8.0 MiB in every heap-allocator arm (54.7 → 63.0 MB); X (default allocator) Δ`[B` +8 MiB, NMT +168 MiB | the +8 MiB direct allowance of W2; that the combined reading stays inside `[n − 4, 4n + 36]` for either placement | attempt-1 `run1/cluster/<arm>/mem.txt` |
| Cluster held = L exactly in every window sample; C2 held 63 (put frame 1,048,715 B); 16 MiB instcheck cap → 15 held (15 × 1,048,715 ≤ 16,777,216 < 16 × 1,048,715) | unchanged held predictions; ICC2 band 14–15 | attempt-1 `run1/cluster/<arm>/samples.txt`, `run1/prefreeze/instcheck/samples.txt` |
| Client t0 starts 2.49–2.63 s after the shell's flood start; t = 85 line ≈ 2.4 s before `WIN_END` | the "≥ WIN_BEGIN + 30 s" floor and the expectation that the selected line is t = 85 | attempt-1 `run1/cluster/<arm>/marks.txt`, `flood-main.out` |
| Per-arm wall time ≈ 3.5 min cluster, ≈ 2.5 min per unit rep | schedule | attempt-1 results §1–§4 |

## 4. The design (case-file format; B1 above, unchanged)

### B2. Unit tier (attempt 2)

**B2a. Environment and build.** Node `pc85` (JDK 8u514, Maven 3.6.3, the node's installed 2.6.7 artifacts in
`~/.m2`). Per-case copy `copy-source.sh pc85:$R/src` with `R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-attempt2`
(no `install`). Probe `TestFifoCallQueueLengthMemoryA2.java` (package `org.apache.hadoop.hbase.ipc`, JUnit 5,
`@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`, one ordered `@Test`), copied into the copy by `unit-run.sh precheck`.
Run (`unit-run.sh run`, Maven online): `mvn -B -pl hbase-server test -Dtest=TestFifoCallQueueLengthMemoryA2 -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g`,
three times (rep1–rep3, each a fresh fork; no `-DargLine`); surefire counts read; reports copied per rep; then
upstream `TestFifoRpcScheduler` once (regression, recorded only).

**B2b. Knobs** (attempt 1's). `FifoRpcScheduler(conf, 2)`; `hbase.netty.rpcserver.allocator=heap`;
`hbase.ipc.server.max.callqueue.size=2147483648` except C2. Varied L ∈ {4, **unset** (2 × 10 = 20), 100}; C1
L = 100000 (cap not binding, instrument control); C2 L = 100000 + byte cap 33554432 (positive control); Z L = 0
(start-up edge); W L = 10 (discarded warm-up, first in every rep).

**B2c. Workload** (attempt 1's). In-JVM `NettyRpcServer` hosting `TestProtobufRpcServiceImpl.SERVICE` (server mock
`mock(Server.class, withSettings().stubOnly())`), in-JVM `NettyRpcClient`, async stub. Two `pause(20000 ms)` calls hold
both handlers; then N = 150 async `echo` calls sharing **one** `EchoRequestProto` (1,048,576 ASCII chars), call
timeout 120 s. Offered 152 > every capped L.

**B2d. Observables and instruments.**
- **Deciding memory reading (W1):** per arm, BASE = pool metrics then live histogram (both handlers paused, before
  the flood), HOLD = flood sent + 3 s, pool metrics then live histogram. Histogram: `jcmd <pid> GC.class_histogram`
  (JDK 8 jcmd) after `System.runFinalization()` + `System.gc()` twice, 200 ms apart (TLAB-free, exact per object).
  Pool: `HeapByteBufAllocator.DEFAULT`'s `delegate` (reflection) `.metric().usedDirectMemory()` (chunk bytes of the
  direct arenas; resolution one 4 MiB chunk). **`heldAllB = ΔTotal + ΔusedDirectMemory`**; `poolOk = 1` when both
  pool reads succeeded.
- **Counts at HOLD** (unchanged): `queueSize`, `getGeneralQueueLength()`, `getActiveRpcHandlerCount()`; client
  callbacks `ok` / `tooBigLen` ("too many items queued", the length check, `ServerRpcConnection.java:656-665`) /
  `tooBigBytes` ("max.callqueue.size too small", the byte check, `:580-591`) / `tooBigOther` / `other` / `pending`;
  `queueSize` and `active` re-read after the histogram. FINAL after every callback.
- **Z:** `rpcServer.start()` must throw `IllegalArgumentException` from `ArrayBlockingQueue.<init>`.
- **Recorded only:** heap-pool chunk/run bytes, direct-pool run bytes, the delegate's `pinnedDirectMemory()`, Netty
  `PlatformDependent.usedDirectMemory()` (global: client + server), `[B`, `[C`, `callQueueSizeInBytes`, server
  `exceptions.callQueueTooBig`, RELEASE histogram/pool after the drain, W, `TestFifoRpcScheduler`.

**B2e. Procedure.** `unit-run.sh precheck` (copy + test-compile) → pre-freeze `unit-run.sh instcheck` (W, L = 4 and
default with N = 30, C1 N = 40, C2 with an 8 MiB cap and N = 30, Z; one rep; `analyze.py unit-ic`) → freeze →
`unit-run.sh run` (rep1–rep3 of W, L = 4, default, 100, C1, C2, Z; then the regression) → `analyze.py unit run-a2/unit`.

**B2f. Predictions** (retained copies counted from source). An admitted echo holds its request frame, a
`readRetainedSlice` of the connection's cumulation buffer (`NettyRpcFrameDecoder.java:103`), until `call.cleanup()`
(`NettyServerRpcConnection.java:86`, `CallRunner.java:86`); the parsed parameter aliases it (`ServerRpcConnection.java:412`),
and no queued echo runs inside the window, so no copy exists. The slice pins the whole cumulation buffer, which grows by
reallocation inside the channel allocator's pool: in the **direct** arena when the first read buffer (`ioBuffer()`,
direct because the delegate pools direct memory) is grown in place, in the **heap** arena when the cumulator expands
into `alloc.buffer()` (`HeapByteBufAllocator` is not direct-by-default) — the combined reading counts either. Per
admitted echo: **at least the frame (~1 MiB)**, **at most one whole 4 MiB chunk** (c ∈ [1, 4], attempt 1's A3); other
objects < 4 KiB. Allowances (attempt 1's, now applied to heap + direct): −8 MiB reuse of free space in up to two chunks
live at BASE (heap or direct), −2 MiB JVM noise; +8 MiB two chunks of partly filled cumulation/read buffers, +4 MiB
noise. Instrument resolution: histogram exact per object; `usedDirectMemory` in whole 4 MiB chunks (inside the band).
Rejected calls are answered and released before HOLD; the client's single shared request is in every BASE.

| Arm | L (effective) | a | queueSize | executor queue | active | client at HOLD (ok / tooBigLen / tooBigBytes / other / pending) | client FINAL ok | held heap + direct, median of 3 reps (MiB) |
|---|---|---|---|---|---|---|---|---|
| L=4 | 4 | 2 | 4 | 2 | 2 | 0 / 148 / 0 / 0 / 2 | 2 | [−8.0, 20.0] |
| default | 20 (key unset) | 18 | 20 | 18 | 2 | 0 / 132 / 0 / 0 / 18 | 18 | [8.0, 84.1] |
| L=100 | 100 | 98 | 100 | 98 | 2 | 0 / 52 / 0 / 0 / 98 | 98 | [88.0, 404.4] |
| C1 (uncapped) | 100000 | 150 | 152 | 150 | 2 | 0 / 0 / 0 / 0 / 150 | 150 | [140.0, 612.6] |
| C2 (32 MiB byte cap) | 100000 | 31 | 33 | 31 | 2 | 0 / 0 / 119 / 0 / 31 | 31 | [21.0, 136.1] |
| Z | 0 | — | — | — | — | — | — | `start()` throws `IllegalArgumentException` |

Band = `[1.0 × a − 10, 4.0 × a + 12 + 0.004 × a]` MiB. Counts must hold exactly in **every** rep; the memory band applies to
the median of the three reps. Relations: held memory strictly increasing over L = 4, 20, 100, uncapped (medians);
L = 4 below half of C1.

**B2g. Readings → verdict** (`analyze.py unit`, checked in this order):

| Observation | Verdict |
|---|---|
| A validity check fails: setup line (NettyRpcServer, HeapByteBufAllocator, L, byte cap, offered N), `poolOk ≠ 1`, pauses not holding both handlers, `queueSize` changed across the histogram, a reading missing or malformed, a rep missing; or `NullPointerException` on rejection | **Not confirmed (invalid setup)** |
| In a capped arm `queueSize > L`, `pending > L − 2`, or an echo completed while both pauses run | **Refuted (overshoot / bypass)** |
| Median held memory at L = 4 ≥ half of C1's while C1 is inside its band (rejections happen but memory does not follow L) | **Refuted for memory** |
| Held memory ≈ 0 in every arm, C1 included (the attempt-1 shape: frames invisible to the instrument), or C1/C2 counts or band fail | **Not confirmed (a control failed: workload or instrument)** |
| Capped counts differ from the table without overshoot | **Not confirmed (counts)** |
| A capped-arm memory band, the monotonic relation, or the Z check (L = 0 starts) fails | **Partial — caps** (does not settle) |
| Everything holds: counts exact, controls in band, capped bands met, monotonic, L = 4 < ½ C1, Z throws | **Confirmed — caps** |

**B2h. Controls** (attempt 1's): C1 (workload can pin ≈ 150 frames when L does not bind; also the instrument control
for W1), C2 (a known byte limit binds on the same workload), one shared request, BASE after the pauses, the 2 GiB byte
cap, three reps, `queueSize` read beside the memory, W warm-up first.

### B3. Cluster tier (attempt 2)

**B3a. Environment** (attempt 1's A4, paths changed). No build: the node's distribution
`/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied into `$R/cluster/hbase`; everything under `$R/cluster/`. ZooKeeper,
master and RegionServer started one by one with `hbase-daemon.sh --config` from `conf-master` (ZK + master,
`HBASE_HEAPSIZE=1g`, `HBASE_OPTS=-XX:+UseParallelGC`, master keeps `SimpleRpcSchedulerFactory`) and `conf-rs`
(`FifoRpcSchedulerFactory`, `hbase.regionserver.handler.count=8`, `hbase.netty.rpcserver.allocator=heap`,
`hbase.ipc.server.max.callqueue.size=2147483648` except C2, `hbase.balancer.period=3600000`, `test.gate.file`; RS
`-Xms6g -Xmx6g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary`, GC log). Every arm is a full restart with freshly
written conf dirs (no knob carries over). Table `gate` (family `f`, `DisabledRegionSplitPolicy`, coprocessor
`o45.GateObserver`: holds the handler in `prePut` while the gate file exists, then `bypass()`), compiled against
`hbase --internal-classpath classpath`. Client `o45.Flood`: one `AsyncConnection`, `hbase.client.retries.number=0`,
rpc/operation timeout 900 s, location fetched first, all Puts built first (one shared 1 MiB value), N puts issued
without waiting; prints `FLOOD HOLD epoch=… t=…` every 5 s up to t = 90 and `FLOOD FINAL` after all futures;
`java -Xmx2g -XX:MaxDirectMemorySize=4g`.

**B3b. Knobs.** A (L = 16), D (key **unset** → 8 × 10 = 80), B (L = 320), C1 (L = 100000, uncapped, instrument control),
C2 (L = 100000 + byte cap 67108864, positive control); recorded only: X (key unset, allocator key removed: default
pooled direct) and Z (L = 0).

**B3c. Workload and timeline per arm** (attempt 1's A5). Boot; sequential warm-up 20 × 1 KiB and 3 × 1 MiB puts (gate
absent, all must succeed); 15 s; JMX `IPC`/`Server` sampler every 1 s (`jmxread.py`) for the whole arm; MEM **B0**;
gate on; flood **N = 640 × 1,048,576 B** at t0; `WIN_BEGIN` t0 + 20; MEM **P** t0 + 40; MEM **P2** t0 + 70;
`WIN_END` t0 + 90, gate file removed, `GATE_OFF`; wait for the client; 15 s; MEM DRAIN (recorded only); stop.

**B3d. Observables and instruments.**
- **Held calls** = `numActiveHandler + numCallsInGeneralQueue`, every 1 s sample inside `[WIN_BEGIN, WIN_END]` (≥ 10
  samples needed); max over `[QFILL_START, GATE_OFF]` for the overshoot check.
- **Deciding memory reading (W2):** MEM = RS `jcmd GC.run` twice, live `GC.class_histogram` (`[B` bytes) and
  `VM.native_memory summary` (`Internal` committed, KB); **Δ = (`[B` + 1024 × InternalKB)(P or P2) − (same)(B0)**.
- **Client reading (W3):** the last `FLOOD HOLD` line with `epoch` < `WIN_END` and ≥ `WIN_BEGIN` + 30 s; its
  `sent` must equal N; FINAL line for completion counts.
- **Recorded only:** JMX `queueSize` bytes, `exceptions.callQueueTooBig`, histogram `Total`, `[C`, Δ`[B` and ΔNMT
  separately, NMT total, VmRSS, DRAIN, arms X and Z.

**B3e. Procedure.** `cluster-run.sh precheck` (distribution copy, coprocessor jar, Flood classes,
`Flood --selftest`) → `setup` (table) → pre-freeze `instcheck` (ICA, ICC1, ICC2 on the full timeline;
`analyze.py cluster-ic`) → freeze → `cluster-run.sh arms` (A, D, B, C1, C2, X, Z) → `analyze.py cluster run-a2/cluster`.
Unit run, then cluster arms, one after the other (one chain script), never overlapping.

**B3f. Predictions** (retained copies counted from source). Each held put pins its frame (Netty pooled, heap or
direct: ≥ 1 MiB, ≤ one 4 MiB chunk per call); each of the 8 **running** puts also holds a copy of its value
(`ProtobufUtil.toPut` → `qv.getValue().toByteArray()`, `ProtobufUtil.java:710, 721`): +8 MiB. Allowances: −12 MiB (reuse
of free space in up to two chunks live at B0, 4 MiB noise); +8 MiB (two chunks of partly filled cumulation/read
buffers), +8 MiB (a transient copy of running values by status rendering or chores), +4 MiB noise, **+8 MiB direct side
(two 4 MiB event-loop arena chunks in NMT Internal; attempt 1 read +8.0 MiB)**. Resolution: histogram exact per object;
NMT in KB. The RS report's text dump of running calls (order 44) lands in `[C`/`Total`, which the reading excludes.

| Arm | L | held n (every window sample) | client at last pre-gate HOLD line (ok / tooBigLen / tooBigBytes / other / pending) | client FINAL ok | Δ(`[B` + NMT Internal) at P and at P2 (MiB) |
|---|---|---|---|---|---|
| A | 16 | 16 | 0 / 624 / 0 / 0 / 16 | 16 | [12, 100] |
| D | 80 (key unset) | 80 | 0 / 560 / 0 / 0 / 80 | 80 | [76, 356] |
| B | 320 | 320 | 0 / 320 / 0 / 0 / 320 | 320 | [316, 1316] |
| C1 (uncapped) | 100000 | 640 | 0 / 0 / 0 / 0 / 640 | 640 | [636, 2596] |
| C2 (64 MiB byte cap) | 100000 | 62–63 | 0 / 0 / 640 − n / 0 / n | n | [n − 4, 4n + 36] |

Band = `[1.0 × n − 4, 4.0 × n + 36]` MiB. Also: `numActiveHandler = 8` in every window sample; JMX max held over the gated
period ≤ L in A, D, B; Δ(P) strictly increasing over A, D, B, C1; A below half of C1.

**B3g. Readings → verdict** (`analyze.py cluster`, in this order):

| Observation | Verdict |
|---|---|
| Validity fails: config line `handlerCount=8; maxQueueLength=<L>`, `NettyRpcServer`, `HeapByteBufAllocator for buffer allocation`, `-Xmx6g` + Parallel GC + NMT, warm-ups, < 10 window samples (incl. all-NA JMX), handlers not all held, a missing/malformed MEM reading (incl. NMT), client `sent ≠ N`, or **no client HOLD line before `WIN_END` and ≥ `WIN_BEGIN` + 30 s** | **Not confirmed (invalid setup)** |
| JMX held > L at any time while gated, or the pre-gate client line of a capped arm shows a put done or more than L pending | **Refuted (overshoot / bypass)** |
| Δ(P) of A ≥ half of C1's while C1 is inside its band | **Refuted for memory** |
| C1 or C2 counts or band fail | **Not confirmed (a control failed)** |
| Capped counts differ without overshoot | **Not confirmed (counts)** |
| A capped-arm band or the monotonic relation fails | **Partial — caps** (does not settle) |
| All hold | **Confirmed — caps** |
| *(Attempt-1 shape, now excluded by construction)* a client line printed **after** gate-off shows ok = n, pending 0 | not read: only pre-`WIN_END` lines are used; known-answer input `cluster-pass` carries such a line and reads Confirmed |

**B3h. Controls** (attempt 1's): config log lines confirm each L; 2 GiB byte cap; C2 64 MiB known cap; C1 uncapped;
`bypass()` keeps memstore flat; one shared value array in a separate client JVM; `GC.run` before each histogram;
balancer off, location warmed, warm-ups before the window.

**B4. Risks and cleanup** (attempt 1's A6). Before each start: no java process, ports 2181/16000/16010/16020/16030 free.
After each arm: gate file removed first, `hbase master stop --shutDownCluster`, RS and master pids waited for
(TERM/KILL after 180 s), then ZooKeeper. At the end: no java process, no listener on those ports, no helper process of
ours (`ps -u $USER`); run folder trimmed (source copy, distribution copy, data dirs, `target/` deleted; logs, confs,
small readings kept). The node lock `/mydata/s4/NODE-LOCK` (owner `jingsong-hbase-s4 o45a2 …`) is checked by every script
and never touched.

**Outcome class rule for this attempt** (README, tier rule of 2026-12-07): estimate `positive`; unit and cluster
Confirmed — caps → **true positive**; unit Confirmed, cluster not settled or disagreeing → **weak true positive** (with
`(cluster disagrees)` if the cluster is Refuted); unit Refuted — does not cap → false positive / weak false positive;
unit Not confirmed or Partial → **undetermined** (attempt 3 needs the owner).

## 5. Runnable as written

- **Harness** (all in `../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/attempt-2/`):
  `TestFifoCallQueueLengthMemoryA2.java` (unit probe; modes `run`, `instcheck` via `O45_MODE`), `unit-run.sh`
  (precheck / instcheck / run), `cluster-run.sh` (precheck / setup / instcheck / arm NAME / arms), `o45/GateObserver.java`,
  `o45/Flood.java` (`--selftest`), `jmxread.py` (all three unchanged from attempt 1), `analyze.py` (modes unit, unit-ic,
  cluster, cluster-ic), `known-answer.py` (+ `known-answer/` inputs), `prefreeze-chain.sh`, `run-chain.sh` (unit run →
  cluster arms → analyses), `fetch.sh` (excerpts to `run-a2/`).
- **Workload arithmetic.** Unit: ≤ 150 × 4 MiB = 600 MiB in a 3 GiB fork (heap) plus direct (no `MaxDirectMemorySize` set:
  JDK 8 default = max heap, 3 GiB; Netty's own limit follows it) → fits; 3 reps ≈ 8 min. Cluster: ≤ 640 × 4 MiB = 2.5 GiB
  in a 6 GiB RS heap or the RS's direct limit (default = 6 GiB); client 640 MiB in 4 GiB direct; ≈ 3.5 min per arm, 7 arms
  ≈ 25 min; disk < 2 GB (bypass). Node `pc85`: 32 cores, 125 GiB RAM, `/mydata` 705 GB free.
- **Commands** (from `pc63`): `ssh -n pc85 "setsid -f $R/harness/run-chain.sh > $R/run-chain.out 2>&1 < /dev/null"`, polled;
  afterwards `fetch.sh`, then trim.
- **Analysis scripts at freeze:** see the table in §6 (filled before the freeze hash is taken).

## 6. Audit, pre-freeze checks and amendments

### 6.1 Design audit (README groups A–D, against §4 above)

| Group | Check | Rating | Note |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | B1/B2f/B3f: a count of admitted-not-finished calls, each pinning its request frame; the reading is the bytes those frames pin, heap and direct (W1, W2). The gap (count, not bytes; the byte cap is separate) is named in the estimate and controlled by C2. |
| A | knob varied, ≥ 3 values incl. default | Met | Unit L ∈ {4, unset → 20, 100} + C1; cluster {16, unset → 80, 320} + C1; the default arms leave the key unset. |
| A | real resource measured, not only the counter | Met (was Partly in attempt 1's outcome) | Unit: live histogram `Total` + the server allocator's direct-pool chunk bytes (attempt 1 measured only the heap and missed the frames, D1). Cluster: `[B` + NMT Internal. The check's own operand (`queueSize`, JMX held) is read beside it. |
| A | usage driven to the limit and past it | Met | 150 echoes vs L ≤ 100 (+2 paused); 640 puts vs L ≤ 320; C1 shows the uncapped load. |
| B | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B | prediction stated in numbers | Met | Exact counts; bands from counted retained copies with stated allowances and instrument resolution (B2f, B3f). |
| B | every plausible outcome has a row | Met | Overshoot, memflat, memory invisible incl. C1 (the attempt-1 unit outcome), control fails, counts off, band miss, L = 0 starts, invalid setup incl. pool-reader failure and missing NMT, and the attempt-1 cluster outcome (post-gate client line) — excluded by the selection rule and covered by known-answer inputs. |
| B | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Held = L across L values; disallow branch observed as the client's `CallQueueTooBigException` with the length-check message ("too many items queued", `ServerRpcConnection.java:663-664`), separated from the byte check. |
| B | alternative explanations and controls | Met | C1, C2, shared request/value, separate client JVM (cluster), `bypass()`, warm-ups, BASE after the pauses, 2 GiB byte cap, master keeps the default scheduler. |
| C | a human can follow it from the intro and §9a | Met | §1–§2 and B1. |
| C | an AI can run it without re-deriving the code path | Met | Scripts listed in §5; the attempt-1 runbook defects (install, start-hbase.sh, classpath, CMS) were fixed in A1/A4 and are kept. |
| C | knob, values, workload, commands, observables, sampling, stop conditions exact | Met | B2d/B2e, B3c–B3e; the client-line selection rule is exact (epoch vs `WIN_END`, ≥ `WIN_BEGIN` + 30 s). |
| D | harness and prerequisites exist | Met | Node `pc85`: JDK 8u514, Maven 3.6.3, built 2.6.7 distribution and `~/.m2` (setup 2026-12-08, build exit 0); shaded Netty 4.1.14 exposes `metric().usedDirectMemory()` and `pinnedDirectMemory()` (checked with `javap`). |
| D | workload arithmetic reaches the limit | Met | §5. |
| D | load-bearing citations spot-checked | Met | `FifoRpcScheduler.java:47-67, 95-118`; `ServerRpcConnection.java:412, 580-582, 656-665`; `NettyServerRpcConnection.java:86-87`; `CallRunner.java:84-87`; `NettyRpcFrameDecoder.java:103`; `ProtobufUtil.java:710, 721`; `HeapByteBufAllocator.java` (delegate `PooledByteBufAllocator(false)`, `newDirectBuffer` → `delegate.directBuffer`); `NettyRpcServer.java:290-316` (allocator choice and its log line). All as cited. |

**Audit bottom line:** Ready after the pre-freeze amendments below (if any), 2026-12-08.

### 6.2 Pre-freeze checks (no claim reading; node `pc85`, 2026-12-08 19:50–20:05 MST)

| Check | Result | Evidence (`…/attempt-2/` = raw excerpts) |
|---|---|---|
| `copy-source.sh pc85:$R/src` (rel/2.6.7, repository HEAD `e03ef9e62`, source last changed `5000c6496`) | copied, git baseline tagged | `copy-source.log` |
| `unit-run.sh precheck` (probe copied, `hbase-server` test-compile, online) | BUILD SUCCESS | `prefreeze/unit-run-precheck.log` |
| Unit `instcheck` (one rep: W N=20, L=4 N=30, default N=30, C1 N=40, C2 8 MiB cap N=30, Z) | `Tests run: 1, Failures: 0, Errors: 0`; every count as predicted (L=4: 4/2, 28 length rejections; default: 20/18, 12; C1 42/40; C2 9/7, 23 byte rejections); `heldAllB` 8.03 / 36.08 / 80.16 / 16.04 MiB (2.0 MiB per admitted call; all in the direct pool except one 4 MiB heap `byte[]` in the L=4 arm, outside the Netty heap pool and still live after the release, inside the allowance); Z throws `IllegalArgumentException` at `ArrayBlockingQueue.<init>`; `analyze.py unit-ic` → **Confirmed — caps** (every unit band exercised) | `prefreeze/unit-ic/rep1/lines.txt`, `prefreeze/analyze-unit-ic.txt` |
| Hand check (unit): the reading is where the system writes it | default arm: `heldTotalB` 87,744 + `dirChunkB` 37,748,736 = 37,836,480 B = 36.08 MiB = the analyzed median; `dirPinnedB` 37,748,736 and Netty global direct agree (the frames are direct) | same |
| `cluster-run.sh precheck`: distribution copy, coprocessor jar, Flood classes, `Flood --selftest` | SELFTEST ALL OK (6 cases) | `prefreeze/flood-selftest.txt`, `prefreeze/cluster-run-precheck.log` |
| `cluster-run.sh setup` | table `gate` created (one region, `DisabledRegionSplitPolicy`, `o45.GateObserver`) | `prefreeze/cluster-run-setup.log` |
| Cluster `instcheck` on the full arm timeline (ICA L=16 N=40; ICC1 uncapped N=64; ICC2 16 MiB byte cap N=40) | config VALID, warm-ups OK, `numActiveHandler` = 8 in all 70 window samples; held 16 / 64 / 15; client at its last pre-`WIN_END` line (t = 85, 2.6–2.9 s before `WIN_END`): ICA 24 length rejections, pending 16; ICC2 25 byte rejections, pending 15; the real post-gate t = 90 line (ICA epoch 1796785148.654 > `GATE_OFF` 1796785146.523, ok 16, pending 0) is present and is not selected; Δ(`[B` + NMT Internal) at P = 48.05 / 144.03 / 48.07 MiB (Δ`[B` 40.01 / 136.02 / 40.02 + ΔNMT 8.04 / 8.01 / 8.05); `analyze.py cluster-ic` → **Confirmed — caps** (every cluster band exercised, incl. a rejection by each check) | `prefreeze/cluster-ic/<arm>/`, `prefreeze/analyze-cluster-ic.txt` |
| Hand check (cluster): ICA P | `[B` 44,899,224 − 2,946,648 = 41,952,576 B = 40.01 MiB; NMT Internal 62,981 − 54,749 KB = 8.04 MiB; sum 48.05 MiB = the analyzed value; ICA P2 shows the RS-report transient in `[C` (+50 MB) and `Total`, not in `[B` | `prefreeze/cluster-ic/ICA/mem.txt` |
| Node clean after the checks | no java process, no listener on 2181/16000/16010/16020/16030, no helper process | `prefreeze/cluster-run-instcheck.log` (end), checked by `ps` |

### 6.3 Analysis scripts at freeze

| File (harness `attempt-2/`) | sha256 | Known-answer inputs (`known-answer/`, output `known-answer-results.txt`) and end-to-end runs | Expected → actual |
|---|---|---|---|
| `analyze.py` | `99780c7ea40e301b79f916dc662531aa65f44d6589cfe2010680c11c95301581` | unit: `pass-direct` (frames in the direct pool), `pass-heap` (heap pool), `pass-mixed` (rep 2 heap, others direct), `attempt1-invisible` (held ≈ 0 in every arm incl. C1: the attempt-1 D1 shape), `overshoot`, `memflat`, `memflat-c1low`, `membandmiss`, `controlmiss`, `malformed`, `poolfail` (`poolOk=0`), `missingrep`, `countsoff`, `line63`; unit-ic: `pass`, `overshoot`. Every input carries an echoed `+ echo O45-HOLD …` shell line and a junk line | Confirmed / Confirmed / Confirmed / Not confirmed (control) / Refuted (overshoot) / Refuted for memory / Not confirmed (control) / Partial / Not confirmed (control) / Not confirmed (invalid) / Not confirmed (invalid) / Not confirmed (invalid) / Not confirmed (counts) / Partial; Confirmed / Refuted → **all as expected** |
| | | cluster (every arm carries the real `1.79…E9` epoch format and a POST-GATE t = 90 line with ok = n, pending 0 — the attempt-1 D2 shape): `pass` (+ one NA JMX sample), `pass-direct` (frames in NMT Internal, Δ`[B` 8 MiB), `overshoot` (one JMX sample 17 > 16), `client-bypass` (pre-gate line ok = 1), `memflat`, `controlmiss`, `membandmiss`, `malformed` (no P), `nmt-na` (NMT read failed), `jmx-all-na` (every JMX sample NA in C2), `no-late-pregate-line` (client silent after t = 40), `no-nmt-flag`; cluster-ic: `pass`, `controlmiss` | Confirmed / Confirmed / Refuted (overshoot) / Refuted (overshoot) / Refuted for memory / Not confirmed (control) / Partial / Not confirmed (invalid) ×5; Confirmed / Not confirmed (control) → **all as expected (KA ALL OK)** |
| | | end to end on the real pre-freeze instcheck (§6.2): `unit-ic` and `cluster-ic` | Confirmed — caps, values checked by hand against the raw lines → as expected |
| `known-answer.py` | `c9696b942f744e2958ab9083b2d9367c049443eb3270afa6b4be41696a3db6ee` | generates the inputs above, checks each verdict prefix | KA ALL OK |
| `jmxread.py` (attempt 1's, unchanged) | `3c4ea1559721a4a25ac42da0307963573af0622799b388883436fb9b56562338` | live in the cluster instcheck (`samples.txt`: 70 window samples per arm) | parses; NA lines skipped |
| `o45/Flood.java` (unchanged; `--selftest` = the client classifier) | `5e3658cce3f67a5ffc3363b8938a0473cebb92ffdea169583c649742e0e965a4` | 6 synthetic exceptions | SELFTEST ALL OK |
| `TestFifoCallQueueLengthMemoryA2.java` (`classify`, pool reader) | `d79298b1a242b8ae34c51a1ff1d9342d8f51c2f0cbd3798fb3fb0ec228877875` | live in the unit instcheck (`O45-HOLD … poolOk=1 … other=0`) | parses; values checked by hand |
| Other harness files (not analysis): `o45/GateObserver.java` `4af9d442…a3`, `unit-run.sh` `62de43b2…591b`, `cluster-run.sh` `ce249109…f751`, `prefreeze-chain.sh` `afcbea94…3b31`, `run-chain.sh` `de66eb9c…fde1b`, `fetch.sh` `0a170e8b…dc590dde`, `sha-table.sh` `6971d0d1…705b` | | | |

### 6.4 Amendments before the freeze

**None (D-A: none).** The pre-freeze checks ran as written and every band read the value it should; the one unexpected
observation (a 4 MiB heap `byte[]` outside the Netty heap pool in the unit L = 4 instcheck arm, live after the release)
is inside the stated allowance (+8 MiB chunks, +4 MiB noise) and changes no band.

**Freeze.** This file's sha256, taken after this line was written and before any attempt-2 reading, is the frozen
design (kept as `attempt-2/attempt-2-design.FROZEN.md`, hash in `attempt-2/FREEZE.txt`).
