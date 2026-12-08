# hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 12:09:15 EST (A1–A7); unit tier 10:09:19–10:11:01 MST
> (12:09–12:11 EST); cluster attempt 1 10:11:07–10:43:01 MST void on runbook defect D1 (online arm); A8 and freeze 2 at
> 12:44:59 EST; cluster attempt 2 10:44:59–11:15:42 MST (arms L10, L50, L100, L200, L400, ONLINE, PC, SC); self-checked; no
> run 2. Clocks: session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: queued calls plateaued at
> exactly L and every further call was refused with `CallQueueTooBigException` (unit and cluster, L = 10/50/100/200/400: 589/549/499/399/199
> of 600 rejected), and the RegionServer memory they held rose linearly with L (29.4 / 109.5 / 209.7 / 410.1 / 810.9 MiB, slope
> 2.004 MiB per 1 MiB request, R² = 1.0000) and stayed flat while more requests arrived; an online raise to 400 stopped at
> the 250-capacity floor (queue 200, WARN).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and
> A6 + A8 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous/run1/` (`unit/`, `cluster/` (attempt 2, the one filed), `cluster-attempt1/` (void, §3), `prefreeze/`, `FREEZE.txt`, `case-amended.FROZEN.md` (freeze 2), `case-amended.FROZEN-1.md` (freeze 1), `known-answer-results.txt`, `known-answer-results-2.txt`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc75` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1/` (`unit/`, `cluster/out/<arm>/`, `cluster/cluster-run-arms.log`, `cluster/cluster-run-arm-<arm>.log`, `cluster/attempt1/`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `83b1e202d` (last changed in `6a530f087`; unchanged at HEAD `b66b063ef` when this file was written); sha256 as filed `f10d13b90525194617009efefa08503a7911c71ce483d9f9fd12aec3b2d0553a`. **Freeze 1** after the audit's amendments A1–A7: sha256 `aabb28bc1d5b0219fc7ae60003b3a84734c81b470a23e44f4d95340673a95003`, 2026-12-08 12:09:15 EST (epoch 1796749755), before any reading (`run1/case-amended.FROZEN-1.md`). The unit tier ran under freeze 1. **Freeze 2** after runbook defect D1 (cluster attempt 1, §3) was fixed by amendment A8 (B3 online sub-run only; claim and count predictions unchanged): sha256 **`172cf2aa51a94ef27105b069e2397a7353bbe5947dc34566d18e4964419cf9d7`**, 2026-12-08 12:44:59 EST (epoch 1796751899) (`run1/case-amended.FROZEN.md`; both freezes and the harness md5 on both machines in `run1/FREEZE.txt`). A8's own header says "12:55 EST"; that was a slip when the text was written, and `FREEZE.txt` and the epoch are the record. The cluster tier restarted from its beginning under freeze 2. Before freeze 1 only these ran: `copy-source.sh` (`run1/copy-source.log`), the unit precheck test-compile, `cluster-run.sh precheck`, `setup` and two instrument checks with 5–20 small puts (`run1/prefreeze/`), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`; after A8 again with the online and D2 cases, `run1/known-answer-results-2.txt`, both ALL OK). Section D was added after the verdict, so the final file's hash differs again (`ec50622711ccdaf39e37a928c314e30d08f90fd6cf23db33190c50e2533ab1e7`; sections A–C identical to freeze 2). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous/): `TestCodelQueueCapacityBound.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.ipc`; one ordered `@Test`), `unit-run.sh`, `cluster-run.sh` (precheck / setup / instcheck / arm / arms), `qtest/GatePutObserver.java` (gate coprocessor), `qtest/QFill.java` (client; `--selftest` classifier), `jmxread.py`, `analyze.py` (the frozen bands), `known-answer.py`, `amend.py` (reproduces both freezes), `fetch.sh`. Uncommitted at run time (md5 in `run1/FREEZE.txt` for both freezes); the coordinator files it. |
| **Tiers and values** | Unit (B2): `AdaptiveLifoCoDelCallQueue` capacity C ∈ {1, 10, 250, 1000} (U1); `FastPathBalancedQueueRpcExecutor` with one handler held, L ∈ {10, 50, 100, 200, 400} × 600 calls of 1 MiB (U2), FIFO (F) and unblocked-handler (UB) controls; 16 concurrent dispatchers at L ∈ {100, 250, 400} (U3); online resize 100 → 200 → 400 and 300 → 400 (U4). Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (`-Xms2g -Xmx2g`, G1, NMT), one general handler held by a gate coprocessor, one Netty worker, `max.callqueue.size` 1 GiB; 600 × 1 MiB puts per arm at L ∈ {10, 50, 100, 200, 400}; online arm (A8: L = 100, then 200, then 400 via `update_config` between fills); positive control PC (L = 400, byte cap 100 MiB); size control SC (L = 100, 2 MiB values). L = 10 is the computed default for one handler. Optional FIFO cluster run not done (the unit F control covers it). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 (A1–A7 at freeze 1; A8 after runbook defect D1, freeze 2) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | Section A2 / B1: a count of queued `CallRunner`s, each pinning its request frame (a count with a derivable byte size: one request each), RegionServer memory; the Estimate line says it is a count cap whose bytes scale with request size. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b / B3b: L ∈ {10, 50, 100, 200, 400}; 10 is the computed default for one handler (`RpcExecutor.java:164-167`), and the 250 hard floor is crossed by 400. U1 varies `capacity` directly (1-1000). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean…getUsed()` after `System.gc()` (TLAB-granular, orders 16/26) → **A2** (in-JVM `jcmd GC.class_histogram` Total). Cluster filed the `[B` line of a histogram only; with `allocator=heap` the socket reads and first cumulations are still **pooled direct** buffers (`HeapByteBufAllocator.isDirectBufferPooled()` is true → Netty `ioBuffer()` is direct), so `[B` misses part of the held frames → **A5** (ΔM = histogram `Total` + NMT `Internal`). |
| A. Core question | usage driven to the limit and past it | Met | N = 600 > L + 1 for every L (B2c, B3c); 1,600 in U3; 300 more after each U4 resize, 600 per online fill (A8). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (FIFO, unblocked handler, memstore, byte-cap positive control, size control, online resize). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Counts exact; but heap "(L+1) MiB (±30 MiB)" on a TLAB-granular reading, cluster "[B 11-25 MiB" with no allowance or retained-copy count, gauges read once although JMX caches 10 s, and the U4 arithmetic is self-contradictory ("queue grows to 200, and 100 of the 300 new calls are rejected"). **Amended** A3 (unit), A5/A6 (cluster): exact counts, ΔM bands from a source count of retained copies with stated allowance, windows of 1-s samples, the U4 fix. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for over-limit, flat, counter-vs-resource and limit-not-reached, but no verdict mapping (which miss gives Refuted / Partial / Not confirmed) and no row for "memory below the band". **Amended** A3, A6 (verdict mapping). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Count plateau = L across five L; disallow branch: `dispatch` false → `CallQueueTooBigException` counted by the client and by `exceptions.callQueueTooBig` (`ServerRpcConnection.java:659-666`); U1 the deque's own refusal. |
| B. Logic | alternative explanations and their controls | Met | Byte cap set high (1 GiB) and a byte-cap positive control; memstore flat (gate before the memstore); one Netty worker (D = 1); FIFO and unblocked-handler unit controls; size control. A2 adds a discarded warm-up arm and a deterministic first call; A5 a sequential warm-up per arm. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism steps 1-9, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` (overwrites the shared `~/.m2`), `hbase classpath` is the shaded client classpath (the coprocessor does not compile against it), `HBASE_OPTS` unset (CMS vs G1 on JDK 8), `jps`, Mockito mocks for retention, JUnit 5 method order, concurrent warm-up absent. **Amended** A1, A2, A4, A5. Not found by the audit: B3e step 5 sends `update_config` while the general queue is full, which cannot work (`updateConfiguration` is NORMAL priority) — runbook defect D1, **amended** A8. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Reading times and windows, the online timeline, the client classification and the warm-up were not pinned. **Amended** A5, A7 (and A8 for the online timeline). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3, the node's built 2.6.7 distribution and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Largest hold 401 × 1 MiB (≈ 0.8 GiB with the 2 MiB cumulation buffers) in a 2 GiB RS heap, under the 1 GiB byte cap; client 4 GiB; ≈ 4 min per arm; < 2 GB disk. U1 C = 1000 × 1 MiB would pin ≈ 1 GiB of the 2200m fork → A2 (1 KiB). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `AdaptiveLifoCoDelCallQueue.java:73-83, 107-151, 158-189`; `RpcExecutor.java:59, 156-207, 209-211, 422-428, 450-491`; `BalancedQueueRpcExecutor.java:54-63`; `FastPathBalancedQueueRpcExecutor.java:65-74`; `FastPathRpcHandler.java:46-74`; `RpcHandler.java:78-131`; `SimpleRpcScheduler.java:65-140, 148-170, 214-235`; `ServerRpcConnection.java:400-414, 536-673`; `NettyRpcFrameDecoder.java:57-104`; `NettyServerRpcConnection.java:72-96`; `NettyRpcServer.java:144-190, 289-317`; `HeapByteBufAllocator.java:33-53`; `CallRunner.java:63-71, 203-238`; `MetricsHBaseServerWrapperImpl.java:38-51`; `pom.xml:720-743`; shaded Netty 4.1.131.Final (`hbase-thirdparty` 4.1.14). All as cited. |

**Retained copies and noise counted before the freeze (A3, A6).** Unit: the payload array once per accepted call (held by
the `RpcCall` stub reached from the `CallRunner` in the deque or in the handler), ≈ 150 B of nodes and objects per call;
band (L+1) × 1,048,592 B − 2 MiB / + 4 MiB. Cluster: the frame is `readRetainedSlice` of the `ByteToMessageDecoder`
cumulation, which grows to the next power of two, so a 1 MiB + ε frame keeps a 2 MiB buffer alive while it is queued
(r ≈ 2.0, never below 1.0); pooled chunks are 4 MiB; allowance −16 MiB / +32 MiB; the filed r range 1.0–2.2 is kept.
`numGeneralCallsDropped`, `numLifoModeSwitches`, the client's final counts after the gate opens, VmRSS and NMT totals are
recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit runbook: `copy-source.sh` copy; no `mvn install`; online `mvn -Dhadoop.profile=3.0 -pl hbase-server test -Dtest=…` against the node's `~/.m2`; surefire counts recorded; `TestSimpleRpcScheduler` as a regression check | Applied 2026-12-08, uncommitted (freeze 1) | The filed `mvn install` overwrites the shared `~/.m2` |
| R2 (A2) | Unit instruments: a `ProbeCall` whose proxy `RpcCall` stub holds the payload (no Mockito retention); the first call enters the handler before the rest are dispatched; discarded warm-up arm W; U1 with 1 KiB payloads; in-JVM `jcmd GC.class_histogram`; controls F and UB; `O41-` result lines | Applied 2026-12-08 (freeze 1) | Real resource (group A); TLAB-granular `getUsed()`; fork heap |
| R3 (A3) | Unit bands from a counted retained-copy list; U4 arithmetic fixed (100 accepted, 200 rejected after resize to 200); WARN lines expected; verdict mapping | Applied 2026-12-08 (freeze 1) | The filed U4 sentence contradicted itself; no verdict mapping |
| R4 (A4) | Cluster runbook: distribution copy in the run folder; `--internal-classpath`; `HBASE_OPTS=-XX:+UseG1GC`; Master 1g; RS `-Xms2g -Xmx2g` G1 + NMT + GC log; full restart per arm; `DisabledRegionSplitPolicy`; QFill `-Xmx4g` | Applied 2026-12-08 (freeze 1) | Shaded classpath cannot compile the coprocessor; CMS default on JDK 8 |
| R5 (A5) | Workload timing and observables: sequential warm-up; readings B0, P (t+60), P2 (t+100), gate off at t+120, DRAIN; ΔM = histogram `Total` + NMT `Internal`; 1-s JMX samples; window [t0+30, gate off); recorded-only list | Applied 2026-12-08 (freeze 1) | Direct buffers missed by `[B`; JMX caches 10 s; pre-freeze instrument check saw one tooBig with a concurrent warm-up at L = 10 |
| R6 (A6) | Cluster bands C1–C6, online O1–O3, PC and SC from the retained-copy count; verdict mapping | Applied 2026-12-08 (freeze 1) | Filed "[B 11-25 MiB" had no allowance; no verdict mapping |
| R7 (A7) | Validity checks per arm: RS log instantiation and allocator lines, `/conf` values, RS command line, `numActiveGeneralHandler` = 1 in the window | Applied 2026-12-08 (freeze 1) | A run must show its settings took effect |
| R8 (A8) | Online sub-run: each `update_config` sent between fills with the gate off; three fills A/B/C; client and server numbers recomputed mechanically; validity adds two "Reloading the configuration from disk." lines; `analyze.py` reads only `QFILL HOLD|SENT|FINAL` counter lines | Applied 2026-12-08 12:44:59 EST (freeze 2) | Runbook defect D1 and instrument defect D2 (§3) |
| R9 | B2f's U4 sentence, B3e step 5 (online resize while the queue is full), B2a/B3a build commands, B3g's "(L+1) × 2.2 MiB + 30 MiB" | Left for stage 3 (recorded in A1–A8 and section D) | Wording of the stage-3 design; the run uses A1–A8 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Unit tier 10:09:19–10:11:01 MST; cluster attempt 1 (void) 10:11:07–10:43:01 MST; cluster attempt 2 (filed) 10:44:59–11:15:42 MST; trim and checks 11:16–11:17 MST. |
| Node (CloudLab name and type) | `pc75` (`pc75.cloudlab.umass.edu`, hostname `node3`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o41 throughout (`jingsong-hbase-s4 o41 … 11:48:20 AM EST`, printed by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, every daemon and the client (the node's default `java` on `PATH` is 11.0.33 and was not used) |
| Ant (`ant -version`) | n/a (HBase: Maven 3.6.3, online, `-Dhadoop.profile=3.0`) |
| Local source copy | `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1/src`, from the repository's `systems/hbase/source/` (rel/2.6.7) with `copy-source.sh` (`run1/copy-source.log`); the cluster used a copy of the node's build `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3, built 2026-12-07), neither original touched |
| Case-file commit / harness commit | case file at `6a530f087` (repository HEAD `83b1e202d` at the start); harness uncommitted (md5 in `run1/FREEZE.txt`) |
| Storage for node data | `/mydata` on `pc75`, ext4 (`/dev/mapper/emulab-node3--bs`, 753 GB, 691 GB free) |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1/` — kept after trimming: harness, conf, script logs, per-arm readings and GC/RS log copies (`cluster/out/<arm>/`, `cluster/attempt1/`), unit surefire output; source copy, distribution copy, HBase data/WAL/ZK and `target/` deleted; **19 MB**, nothing running (no java process, no listener on 2181/16000/16010/16020/16030; checked 11:17 MST). `/mydata/s4/NODE-LOCK` left for the coordinator. |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | Run 1, cluster attempt 1, online arm (10:28:52–10:35:57 MST) | B3e step 5 as amended A5 (`update_config` while the gate holds the only general handler and the queue is full) | Both `update_config` calls were refused: the server counter `callQueueTooBig` rose by 301 per 300-put fill (499 → 800 → 1101), the RS log has no "Reloading the configuration from disk." line, and the limit stayed 100 (fills B and C: 300 rejected, 0 pending, queue 100) (`run1/cluster-attempt1/ONLINE/jmx-points.txt`, `cluster-attempt1/ONLINE/rs-log-excerpt.txt`, `cluster-attempt1/cluster-run-arm-ONLINE.log`). By source, `RSRpcServices.updateConfiguration` has no `@QosPriority`, so it is NORMAL priority and is dispatched to the same full general queue. The step cannot run as written; the attempt's online readings are void | **A8:** `update_config` sent between fills with the gate off and the queue drained; three fills of 600 (A at 100, B at 200, C at 400); claim and count predictions unchanged; client numbers recomputed mechanically from 600 per fill | Freeze 2 at 12:44:59 EST; the cluster tier restarted from its beginning (all arms), 2026-12-08 | uncommitted (A8 in `case-amended.md`; sha256 `172cf2aa…` in `run1/FREEZE.txt`) |
| D2 | Run 1, cluster attempt 1, analysis | `analyze.py` (instrument) | The parser read the `QFILL HOLD_END` marker as a counter line and crashed (KeyError) on the online arm's data | Parser reads only `QFILL (HOLD|SENT|FINAL) ` lines; known-answer cases added (`run1/known-answer-results-2.txt`) | Fixed with A8, before attempt 2 | uncommitted (harness md5 in `run1/FREEZE.txt`) |

**Attempt 1's other arms** (L10–L400, PC, SC; 10:11:07–10:43:01 MST) all met their frozen bands
(`run1/cluster-attempt1/analyze-cluster-attempt1.txt`); they are void with the attempt (the tier restarts from its beginning)
and are listed only as a consistency check in §4.2 part 2.

## 4. Run 1

**Scope:** both tiers, every value in §1. Unit tier under freeze 1; cluster tier attempt 2 under freeze 2. **Command log:**
`hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous/run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-arms.log` and `run1/cluster/cluster-run-arm-<arm>.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestCodelQueueCapacityBound.txt`, judged by `analyze.py unit` → `run1/unit/analyze-unit.txt`; S = 1,048,576-B payload, one `byte[1048576]` = 1,048,592 B)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire | `TestCodelQueueCapacityBound` 1 test, 0 failures, 28.0 s; regression `TestSimpleRpcScheduler` 16 tests, 0 failures | `run1/unit/unit-run-run.log`, `run1/unit/*.txt` |
| Held handler entered (validity) | `handlerEntered=true` in all 16 held arms | `run1/unit/analyze-unit.txt` |
| U1 capacity C = 1 / 10 / 250 / 1000 (softLimit 5, C + 50 offers) | accepted 1 / 10 / 250 / 1000, rejected 50 each, first refused offer C + 1, `size()` = C; no accept after a refusal — **PASS** | `run1/unit/analyze-unit.txt` |
| U2 codel, L = 10 / 50 / 100 / 200 / 400, 600 calls | accepted 11 / 51 / 101 / 201 / 401, rejected 589 / 549 / 499 / 399 / 199, queue length 10 / 50 / 100 / 200 / 400 — **PASS** | same |
| U2 heap rise (histogram `Total`) | 11,536,832 / 53,484,960 / 105,920,656 / 210,792,328 / 420,534,128 B = 1.0001–1.0002 MiB per accepted call, each inside its band [(L+1) × 1,048,592 − 2 MiB, + 4 MiB] — **PASS** | same; `[B` rise 11,534,512 … 420,485,392 B (= (L+1) × 1,048,592 + 640 B) in the lines file |
| F (fifo), same L | accepted L + 1, queue L for every L; heap 1.0001–1.0002 MiB per call (recorded) — **PASS** | same |
| UB (handler not blocked, L = 10) | 600 dispatched, 600 accepted, 0 rejected, 600 ran, 0 dropped, queue 0 after settle, heap Δ 640 B — **PASS** | same |
| U3, 16 dispatchers × 100 calls | L = 100: final 100, maximum seen 100; L = 250: 250 / 250; L = 400: 400 / 400 (capacity 400); never above capacity; queued + rejected = 1,600 — **PASS** | same |
| U4 from 100 (hard 250) | initial 100 accepted / 499 rejected, queue 100; resize 200 → limit 200, **100 accepted, 200 rejected**, queue 200; resize 400 → limit stays 200, 0 / 300, queue 200; WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250` once — **PASS** | same; `run1/unit/warn-lines.txt` |
| U4 from 300 (hard 300) | initial 300 / 299, queue 300; resize 400 → limit stays 300, 0 / 300, queue 300; WARN `… capacity 300` once — **PASS** | same |
| Unit verdict line | `VERDICT unit: Confirmed — caps (fails: none)` | `run1/unit/analyze-unit.txt` |

**Cluster tier** — attempt 2 under freeze 2, 10:44:59–11:15:42 MST (`run1/cluster/cluster-run-arms.log`), judged by
`analyze.py cluster` → `run1/cluster/analyze-cluster.txt`. Window = 1-s JMX samples in [t0 + 30 s, gate off); ΔM = (histogram
`Total` + NMT `Internal`) at P (t0 + 60 s) − at B0; per-arm files in `run1/cluster/<arm>/` (`samples.txt`, `jmx-points.txt`,
`mem.txt`, `qfill-*.out`, `marks.txt`, `rs-*.txt`).

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all arms | validity (A7) | RS log `Instantiated default.FPBQ.Codel … queueClass=…AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=L, handlerCount=1`; `Using …HeapByteBufAllocator`; `/conf` L, handler 1, worker 1, byte cap 1 GiB (PC 100 MiB), `codel`; RS cmdline `-Xms2g -Xmx2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary`; `numActiveGeneralHandler` = 1 in all 89 window samples (29 per online fill) | PASS every arm | `<arm>/rs-instantiated.txt`, `rs-allocator.txt`, `rs-conf-keys.txt`, `rs-cmdline.txt`, `samples.txt` |
| L = 10 (default for 1 handler) | A | C1 `numCallsInGeneralQueue` / C2 server, client / C3 `queueSize` / C4 ΔM / C6 memstore | 10 (max 10) / 589, client 589 rejected, 11 pending, 0 ok, 0 other / 11,535,887 B / **29.4 MiB** (heap 25.3 + Internal 4.1), band [−5.0, 56.2] / flat 2,120,182 | `L10/` |
| L = 50 | A | same | 50 / 549, client 549 / 51 / 53,484,567 B / **109.5 MiB** (105.5 + 4.0), band [35.0, 144.2] / flat | `L50/` |
| L = 100 | A | same | 100 / 499, client 499 / 101 / 105,920,518 B / **209.7 MiB** (205.7 + 4.0), band [85.0, 254.2] / flat | `L100/` |
| L = 200 | A | same | 200 / 399, client 399 / 201 / 210,792,392 B / **410.1 MiB** (406.0 + 4.1), band [185.0, 474.2] / flat | `L200/` |
| L = 400 (above the 250 floor; capacity 400) | A | same | 400 / 199, client 199 / 401 / 420,536,192 B / **810.9 MiB** (806.8 + 4.1), band [385.0, 914.2] / flat | `L400/` |
| L = 10…400 | A | C5 ΔM against L + 1 | slope **2.004 MiB per slot**, intercept 7.4 MiB, R² = 1.0000 (band slope [1.0, 2.2], R² ≥ 0.95) | `analyze-cluster.txt` |
| L = 10…400 | A (recorded) | ΔM at P2 (t0 + 100 s) − at P | −0.02 to +0.05 MiB: flat while the rejected puts kept arriving and failing | `<arm>/mem.txt` |
| 100 → 200 → 400 online (capacity 250) | fill A (L = 100) | O1 / O2 / ΔM | queue 100 / server 499, client 499 rejected, 101 pending / 209.7 MiB | `ONLINE/` |
| | `update_config` (L = 200), gate off, queue empty | reload | `Reloading the configuration from disk.` 18:05:03 UTC, on `RpcServer.default.FPBQ.Codel.handler=0` | `ONLINE/reload-lines.txt` |
| | fill B (L = 200) | O1 / O2 / ΔM | queue 200 / server cumulative 898, client 399 / 201 / 409.2 MiB | `ONLINE/` |
| | `update_config` (L = 400) | reload, WARN | second reload line 18:06:44 UTC; one WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250. A region server restart is required to grow the underlying queue.` (none before) | `ONLINE/reload-lines.txt`, `ONLINE/warn-lines.txt` |
| | fill C (L = 400 requested) | O1 / O2 / O3 | queue **200** (never above 250) / server cumulative 1297, client 399 / 201 / ΔM 415.2 MiB, ΔM(PC) − ΔM(PB) = **6.0 MiB** (band ≤ 24) | `ONLINE/`, `analyze-cluster.txt` |
| L = 400, byte cap 100 MiB | positive control PC | count / server, client / `queueSize` / ΔM | **98** / 501, client 501, 99 pending / 103,822,884 B / 205.8 MiB (band [83.0, 249.8]), against 810.9 MiB in the L = 400 arm without the byte cap | `PC/` |
| L = 100, 2 MiB values | size control SC | count / server, client / `queueSize` / ΔM | 100 / 499, client 499, 101 pending / 211,826,997 B / **411.0 MiB** = 4.07 MiB per slot (band [186.0, 476.4]), against 209.7 MiB with 1 MiB values | `SC/` |
| all arms | recorded only | after the gate opens: client `done_ok` / `dropped`; `numGeneralCallsDropped`; ΔM at DRAIN | 2–3 ok, the rest dropped with `CallDroppedException` (dropped: L10 8, L50 48, L100 98, L200 198, L400 398, PC 96, SC 98; online fills 98 / 199 / 199) — CoDel drops the calls that waited; ΔM at DRAIN 11.4–11.5 MiB in the standard arms and PC (online 15.5 MiB after three fills; SC 94.5 MiB, after 2 MiB writes into the memstore); memstore grew only after the gate opened (2.1 → 5.3 MB) | `<arm>/qfill-*.out`, `jmx-points.txt`, `mem.txt` |
| — | verdict line | | `VERDICT cluster: Confirmed — caps (fails: none)` | `analyze-cluster.txt` |

**Void attempt 1** (10:11:07–10:43:01 MST, freeze 1; `run1/cluster-attempt1/`): every standard arm, PC and SC met the same
bands with readings within 0.2 MiB of attempt 2 (ΔM 29.4 / 109.6 / 209.6 / 410.1 / 810.9 MiB, slope 2.004, PC 205.7, SC 411.0);
the online arm was invalid (D1, §3). Not used for the verdict.

### 4.2 Conclusion and logic

1. **Validity.** Valid. Every arm started a fresh RegionServer whose log names the CoDel executor with
   `maxQueueLength` = L and one handler, the heap allocator, and the G1/NMT command line [observed: `run1/cluster/<arm>/rs-instantiated.txt`,
   `rs-allocator.txt`, `rs-cmdline.txt`, `rs-conf-keys.txt`]. The gate held the only general handler in every window sample
   (`numActiveGeneralHandler` = 1) [observed: `<arm>/samples.txt`, `analyze-cluster.txt`]. The limit was reached and passed:
   600 puts against L + 1 admitted [observed: `<arm>/qfill-main.out`]. The byte cap (1 GiB) did not bind: `queueSize` ≤ 421 MB
   [observed: `L400/samples.txt`]. The memstore stayed flat while the gate held [observed: `<arm>/samples.txt`]. Both online
   updates were applied (two reload lines) [observed: `ONLINE/reload-lines.txt`]. Unit: the held handler was entered in all
   16 held arms and the unblocked control queued nothing [observed: `run1/unit/analyze-unit.txt`].
2. **Readings.** No gap or outlier. Every count is exact, not just inside a band. The cluster memory is about 2.0 MiB per queued
   1 MiB request (2.02–2.15 MiB per slot for L ≥ 50; 2.67 at L = 10, where the constant 4 MiB of NMT `Internal` and the
   intercept weigh more), at the top half of the frozen 1.0–2.2 band, which the source count predicted (power-of-two
   cumulation buffers, r ≈ 2.0) [observed: `analyze-cluster.txt`; inferred: the 2 MiB-per-1 MiB ratio is the cumulation
   buffer, from `NettyRpcFrameDecoder.java:103` and the SC ratio 4.07 for 2 MiB values]. The unit heap is exactly 1.000 MiB
   per call because the unit probe holds the payload array and no Netty buffer [observed: `run1/unit/analyze-unit.txt`].
   Attempt 1 and attempt 2 agree to 0.2 MiB [observed: `run1/cluster-attempt1/analyze-cluster-attempt1.txt`].
3. **Matched row.** B2g row 1: "U1 accepted = C, U2 queue = L, U3 maximum ≤ min(L+15, capacity), U4 refusal above 250 —
   Claim supported at the mechanism level": U1 accepted 1/10/250/1000, U2 queue = L for all five L, U3 maximum 100/250/400,
   U4 limit stays 200 and 300 with the WARN [observed: `run1/unit/analyze-unit.txt`]. B3g row 1: "Plateau = L, rejected =
   599 − L, heap delta linear in L and flat while extra requests are rejected — Claim confirmed: the key caps memory held by
   queued requests": plateau = L (C1), 599 − L rejected at server and client (C2), ΔM linear with slope 2.004 MiB per slot and
   R² = 1.0000 (C4, C5), ΔM flat from P to P2 [observed: `run1/cluster/analyze-cluster.txt`, `<arm>/mem.txt`]. B3g row 5
   (positive control) also holds: PC plateaus at 98 and 205.8 MiB against 810.9 MiB at L = 400 [observed: `PC/`, `L400/`].
4. **Excluded rows.** B2g row 2 (U1 accepts more than C) and row 4 (U3 above capacity): no — accepted = C, max ≤ capacity.
   B2g row 3 (U2 queue > L or accepted > L + 1): no — exact. B2g row 7 (heap band missed): no — all five inside.
   B2g row 8 (invalid setup): no — handler entered. B3g row 2 (count > L, fewer rejections): no — count = L, rejections
   exact at server and client. B3g row 3 (heap keeps growing with N or above (L+1) × 2.2 MiB + 30 MiB): no — flat from P to
   P2 and every ΔM below its upper bound (L = 400: 810.9 < 914.2). B3g row 4 (online plateau > 250): no — fill C stayed at
   200 with the WARN, and O3 = 6.0 MiB. B3g row 6 (plateau < L, `queueSize` near 1 GiB): no. B3g row 7 (gate failed): no —
   `numActiveGeneralHandler` = 1, `done_ok` = 0 in the window. No row is Refuted.
5. **Observed vs. inferred.** The verdict rests on observed counts and memory readings only. Inferred: (a) the reason for
   r ≈ 2.0 (the power-of-two cumulation buffer), which affects only the explanation, not a band; (b) that `update_config`
   was refused in attempt 1 because it is NORMAL priority — supported by source and by attempt 2's reload lines showing the
   update running on the general handler `RpcServer.default.FPBQ.Codel.handler=0` [observed: `ONLINE/reload-lines.txt`].
6. **Deviations and gaps.** Cluster attempt 1 void (D1); the tier restarted under freeze 2, which changed only the online
   sub-run. The unit tier ran under freeze 1; A8 does not touch B2, so it stands. One RegionServer, one handler and one
   Netty worker: the soft-limit race with several dispatchers was tested only in the unit tier (U3, 16 dispatchers, no
   overshoot seen at L = 100). The optional FIFO cluster run was not done (unit F control instead). The cap is per call queue;
   with several queues (`numCallQueues` > 1) memory scales with the queue count, which was not run.
7. **Core question.** Usage followed the constraint and the constraint caps it: queued calls plateau exactly at L for
   L = 10…400 (parts 1, 3), every call beyond L + 1 is refused with `CallQueueTooBigException` (part 3), and the RegionServer
   memory those calls hold rises linearly with L at about 2 MiB per 1 MiB request and stays flat while more requests arrive
   (parts 2, 3). The line-76 capacity (max(L, 250)) is what stops an online raise: 400 requested online leaves the queue at
   200 with the WARN (part 4). It is a count cap, so the bytes scale with request size (SC: 4.07 MiB per slot).

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/cluster/L100/rs-instantiated.txt` (`maxQueueLength=100, handlerCount=1`), `L100/rs-conf-keys.txt`, `L100/rs-cmdline.txt`, `ONLINE/reload-lines.txt` (2 lines) and the PASS validity lines of `analyze-cluster.txt` for all eight arms. |
| 2. Readings | yes | Recomputed ΔM for every arm from `<arm>/mem.txt` (histTotal + nmtInternalKB × 1024): 29.4 / 109.5 / 209.7 / 410.1 / 810.9 / PC 205.8 / SC 411.0 MiB, P2 − P within ±0.05 MiB; unit heap per call 1.0001–1.0002 MiB from `run1/unit/lines-TestCodelQueueCapacityBound.txt`. |
| 3. Matched row | yes | Counts in `analyze-cluster.txt` and the last `QFILL HOLD` lines of `<arm>/qfill-main.out` (L10 `rejected_tooBig=589 … pending=11`, L400 `199 … 401`). |
| 4. Excluded rows | yes | Every upper bound checked against the reading; online fill C `values=[200.0] max=200.0`. |
| 5. Observed vs. inferred | yes | The two inferences do not carry the verdict. |
| 6. Deviations and gaps | yes | D1/D2 in §3; FREEZE.txt shows the unit tier before freeze 2 and the cluster tier after it (start epoch 1796751899.595 vs freeze epoch 1796751899). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (five L, slope), disallow evidence at server and client, memory flat past the limit, positive and size controls as frozen. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings; every part of §5.1 is settled from run 1; the result
confirms the case (no refutation, no bypass); cluster attempts 1 and 2 already agree to 0.2 MiB on the seven shared arms.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested:** "The key sets both the soft limit (checked at dispatch) and the hard capacity (line 76) of each CoDel call
queue. Each queued `CallRunner` keeps its whole request frame until it runs or is dropped. So the RegionServer memory held by
queued requests is capped at about `numCallQueues x limit x request size`." (Estimate line; B1.)

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1; A3 bands all met) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1; A6 + A8 bands all met, attempt 2) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); run anyway as PC: the byte cap of 100 MiB held 98 calls and
205.8 MiB where the count cap alone at L = 400 held 400 calls and 810.9 MiB.

**Notes for the owner.**
- The memory held per queued request is about **2× the request size** (2.0 MiB per 1 MiB put; 4.07 MiB per 2 MiB put), not 1×:
  the Netty frame is a retained slice of a power-of-two cumulation buffer. The case's "≈ L × request size" understates it by
  about half; a capacity estimate should use ≈ 2 × L × request size per call queue.
- With `hbase.netty.rpcserver.allocator=heap`, part of each held frame is in pooled **direct** memory (NMT `Internal` + 4 MiB,
  one chunk), because `HeapByteBufAllocator.isDirectBufferPooled()` is true; a `[B`-only heap reading misses it.
- `update_config` cannot change this key on a RegionServer whose general queue is full: the admin RPC is NORMAL priority and
  is refused with `CallQueueTooBigException` (attempt 1), or waits behind busy handlers. Runbook defect D1; upstream candidate.
- After the gate opened, CoDel dropped almost all queued calls (L10 8 of 10 … L400 398 of 400; `CallDroppedException`), so the held memory was freed by
  dropping, not by running them (recorded only).

**Feedback filed:** section D "Stage-4 feedback" of `case-amended.md` (2026-12-08); amendments A1–A8 (A1–A7 at freeze 1, A8
at freeze 2); to be committed by the coordinator.
