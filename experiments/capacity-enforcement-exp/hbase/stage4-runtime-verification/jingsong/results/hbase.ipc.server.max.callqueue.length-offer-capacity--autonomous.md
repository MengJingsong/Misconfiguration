# hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 18:15:22 EST (A1–A6, before any reading); unit tier attempt 1
> 16:15:29–16:16:40 MST void on instrument defect D1 (probe called the unsupported `clear()`), probe fixed, unit tier restarted
> 16:17:39–16:20:06 MST; cluster tier 16:20:06–16:59:30 MST (arms L10, L50, L300, L600, R300, R50, ONLINE, PC, NH, FIFO);
> self-checked; no run 2. Clocks: session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h.
>
> **Outcome class:** **weak true positive** (frozen analysis); **true positive** if the owner accepts the corrected positive-control check
> (owner call 1). The estimate was `positive`. Unit: Confirmed — caps (every A3 band met: direct queue accepted exactly C = 250 / 300 / 600 of
> 800 and refused offer C + 1; scheduler queue exactly L = 50 / 250 / 300 / 600 with 799 − L refused; heap 1.0001 MiB per held
> 1 MiB call; race never above L for L ≥ 250). Cluster: every claim band met — queue exactly L (10 / 50 / 300 / 600), 799 − L
> refused at server and client, RegionServer memory 23.4 / 103.4 / 603.8 / 1204.0 MiB (2.001 MiB per queued 1 MiB request,
> R² = 1.0000, ratio 600/300 = 1.994), flat (≤ 0.07 MiB) while 200 more requests were refused, races exact at 300, online
> 600 → 300 applied and 900 refused — but the frozen script files it **Partial** because one positive-control check (PC2) looked
> for the byte-cap message in the RS log, where the server never writes it; the message is in the client's exception.
> Tier rule: unit settles, cluster Partial → weak class.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and
> A6 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/run1/` (`unit/`, `cluster/<arm>/`, `prefreeze/`, `FREEZE.txt`, `case-amended.FROZEN.md`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc75` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1/` (`unit/`, `cluster/out/<arm>/`, `cluster/cluster-run-*.log`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch seconds.

**Sibling case.** Order 41 (`hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous`) tested the
same key through the line-76 constructor on the same node earlier the same day. Its instruments (gate coprocessor, client,
JMX sampler, histogram + NMT memory reading) were reused here as starting points; this file is judged only against its own
B2/B3 and amendments, never against o41's.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `30de2bb38` (case file last changed in `6a530f087`); sha256 as filed `66aedde92e4b3d4338231f3981204f47429e12746b22a44f922e4404f7ab0017`. **Frozen** after the audit's amendments A1–A6: sha256 **`fc82b369410e2300c18853e53f4a05dc74c443dfe3abd716c542d310f073c98b`**, 2026-12-08 18:15:22 EST (epoch 1796771722), before any reading (`run1/case-amended.FROZEN.md`; harness hashes on both machines in `run1/FREEZE.txt`). The freeze was not changed afterwards: instrument defect D1 (§3) was fixed in the probe only (FREEZE.txt addendum, 18:17:39 EST). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the unit precheck test-compile (`run1/prefreeze/unit-run-precheck.log`), `cluster-run.sh precheck`, `setup` and `instcheck` (5 × 1 KiB puts below the limit; `run1/prefreeze/`), and the known-answer checks on hand-made inputs (`harness/known-answer/known-answer-results.txt`). Section D was added after the verdict, so the final file's hash differs (sections A–C identical to the frozen copy). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/): `TestCallQueueLengthCap.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.ipc`; one ordered `@Test`), `unit-run.sh`, `cluster-run.sh` (precheck / setup / instcheck / arm / arms), `qtest/GatePutObserver.java` (gate coprocessor), `qtest/QFill.java` (client; `--selftest` classifier), `jmxread.py`, `analyze.py` (the frozen bands), `known-answer.py` + `known-answer/` (inputs and outputs), `amend.py` (reproduces the amendments), `fetch.sh`. Uncommitted at run time (sha256 / md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): direct `AdaptiveLifoCoDelCallQueue` C ∈ {250, 300, 600} × 800 offers of 1 MiB (D); `SimpleRpcScheduler` codel with one held handler, L ∈ {50, 250, 300, 600} × 799 dispatches of 1 MiB (S); fifo control (SF); race 8 threads × 100 calls, 20 trials at L ∈ {50, 300, 600} (R). Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (2 GiB heap, 2 GiB direct, CMS, NMT), one general handler held by a gate coprocessor, `allocator=unpooled`, byte cap 4 GiB; 800 × 1 MiB puts + a second burst of 200 per held arm at L ∈ {unset (= 10), 50, 300, 600}; race 8 × 100 at L = 300 and 50 (5 trials each); online 600 → 300 → 900; positive control PC (L = 600, byte cap 200 MiB); negative control NH (no hold); FIFO (L = 300). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 (A1–A6) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2 / B1: a count of queued `CallRunner`s, each pinning its request frame until it runs (a count with a derivable byte size: one request each); RegionServer memory. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B3b: L ∈ {unset (computed default 10 for one handler, `RpcExecutor.java:164-167`), 50, 300, 600}; B2b: C ∈ {250, 300, 600}, L ∈ {50, 250, 300, 600}; the 250 floor of line 76's `capacity` is straddled. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit filed `MemoryMXBean…getUsed()` after `System.gc()` (TLAB-granular, orders 16/26) and Mockito mocks that keep invocation arguments → **A2** (proxy stubs, in-JVM `jcmd GC.class_histogram` Total). Cluster filed NMT Internal diff + `jstat`; kept as ΔM = histogram Total + NMT Internal so that a heap copy is not missed → **A5**. |
| A. Core question | usage driven to the limit and past it | Met | K = 800 > 600 ≥ every C and L (B2c); N = 800 > L + 1 for every L (B3c), plus a second burst of 200 (A5). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (fifo, target delay 1 h, single dispatcher, race variant, PC, NH, memstore). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Counts exact; heap "≈ 51" etc. without a tolerance for the scheduler rows; NMT ranges with no allowance; "≈ 199" for PC; "no growth while rejections continue" not testable with one burst of 800 that ends in seconds. **Amended** A3 (unit), A5 (second burst), A6 (cluster): bands from a retained-copy count with a stated allowance. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for over-limit, flat across L, counter-vs-resource, rejected memory held, byte cap; no verdict mapping (which miss gives Refuted / Partial / Not confirmed). **Amended** A3, A6. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Count plateau = L (or C) across values; disallow branch: `offer` returns false (D), `dispatch` false → `CallQueueTooBigException` counted by the client and by `exceptions.callQueueTooBig` (`ServerRpcConnection.java:659-666`). |
| B. Logic | alternative explanations and their controls | Met | Byte cap 4 GiB and a byte-cap positive control (PC); memstore flat (gate before the memstore); single client connection in the main series; race variant; fifo; no-hold control; target delay 1 h (no CoDel drops, checked). A2 adds a warm-up arm; A5 a sequential warm-up per arm. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism steps 1–11, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` (overwrites shared `~/.m2`), `start-hbase.sh` (needs ssh to localhost), `hbase classpath` (shaded; cannot compile the coprocessor), Mockito retention, Awaitility, client heap 1 GiB for 800 × 1 MiB in flight. **Amended** A1, A2, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Reading times, windows, race timing, the online update ordering (the filed order already sends `update_config` before the fill; A5 pins "gate off") and the client classification were not pinned. **Amended** A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3, the node's 2.6.7 build and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: largest hold 601 × 1 MiB in a 3 GiB fork. Cluster: largest hold 601 × ≈ 2 MiB ≈ 1.2 GiB direct < 2 GiB `MaxDirectMemorySize`, < 4 GiB byte cap; ≈ 0.8 GiB written per arm after release; ≈ 5 min per arm; < 15 GB disk. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `AdaptiveLifoCoDelCallQueue.java:73-83, 186-189` (line 188 `return queue.offer(callRunner);`, line 76 `new LinkedBlockingDeque<>(capacity)`); `RpcExecutor.java:156-200, 209-211, 450-491`; `BalancedQueueRpcExecutor.java:54-62`; `FastPathBalancedQueueRpcExecutor.java:66-74`; `SimpleRpcScheduler.java:65-134, 214-235`; `ServerRpcConnection.java:400-414, 536-666`; `NettyRpcFrameDecoder.java:57-104`; `NettyServerRpcConnection.java:86-96`; `NettyRpcServer.java:289-317`; `CallRunner.java:58-71`; `pom.xml:725-743`; shaded protobuf 4.1.5/4.1.14 `ByteInputDecoder.readBytes` (aliasing wraps). All as cited. |

**Retained copies and noise counted before the freeze (A3, A6).** Unit: one `byte[1048576]` = 1,048,592 B per held call
(held by the proxy stub of the `ProbeCall` in the deque or the handler) plus ≈ 150–250 B of objects; band ± 10 % (filed),
at least ± 4 MiB. Cluster: the frame is a retained slice of the Netty cumulation buffer, which grows by powers of two, so a
1 MiB + ε frame pins ≈ 2 MiB of direct memory (r ≈ 2, never below 1); the parsed request aliases the frame (no second
copy); reservoir ≤ 4 MiB; allowance −16 / +32 MiB; per-slot band 1.0–2.2 MiB, as the filed NMT ranges. Client "ok" counts after
release, NH client counts, VmRSS, NMT total, heap old-gen and ΔM at DRAIN of held arms are recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit runbook: `copy-source.sh` copy; no `mvn install`; online `mvn -B -pl hbase-server test -Dtest=… -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`; surefire counts; `TestSimpleRpcScheduler` regression; one fork, one ordered `@Test` | Applied 2026-12-08, uncommitted (freeze) | The filed `mvn install` overwrites the shared `~/.m2` |
| R2 (A2) | Unit instruments: `ProbeCall` + proxy `RpcCall` stub (no Mockito), latch instead of Awaitility, anonymous `PriorityFunction`, in-JVM `jcmd GC.class_histogram` Total, discarded warm-up arm W, race arm written out, executor fields printed | Applied 2026-12-08 (freeze) | Real resource (group A); TLAB-granular `getUsed()`; Mockito retention |
| R3 (A3) | Unit bands from a retained-copy count (± 10 % kept, ≥ ± 4 MiB), exact counts, race bands, validity and verdict mapping | Applied 2026-12-08 (freeze) | Scheduler heap rows had no tolerance; no verdict mapping |
| R4 (A4) | Cluster runbook: distribution copy, `hbase-daemon.sh --config`, two conf dirs, `--internal-classpath` for the gate, `DisabledRegionSplitPolicy`, QFill `-Xmx4g`, full restart per arm | Applied 2026-12-08 (freeze) | `start-hbase.sh` needs ssh; shaded classpath; `~/.m2` |
| R5 (A5) | Observables and timeline: sequential warm-up; ΔM = histogram Total + NMT Internal; 1-s JMX; P, second burst of 200, P2, gate off; race and online timelines (update with the gate off); recorded-only list | Applied 2026-12-08 (freeze) | JMX caches 10 s; "no growth while rejections continue" needs rejections after the plateau |
| R6 (A6) | Cluster bands C1–C7, race, online, PC, NH, FIFO from the retained-copy count; verdict mapping | Applied 2026-12-08 (freeze) | Filed NMT ranges had no allowance; "≈ 199"; filed NH "800 / 0" depends on handler throughput (now recorded only) |
| R7 | B2a/B3a build commands, `HoldObserver` system-property path, B3f's NH "800 / 0", B2c's Mockito helper | Left for stage 3 (recorded in A1–A6 and section D) | Wording of the stage-3 design; the run uses A1–A6 |

**Analysis scripts at freeze** (known-answer inputs and outputs kept in `harness/known-answer/`; the full table of
cases in `harness/known-answer/known-answer-results.txt`, "KNOWN-ANSWER ALL OK"):

| File | sha256 | Known-answer inputs (expected verdict → actual) |
|---|---|---|
| `analyze.py` | `a8b8ff6859388f4d2d20b85d1f185572eaf14507f1bcd44c91d85f28be0c11c1` | unit: `unit-pass` (Confirmed — caps → same); `unit-refute-direct-over`, `unit-refute-race-over` (Refuted → same); `unit-memhigh` (Refuted for memory → same); `unit-partial-heap`, `unit-race50-overshoot-58` (Partial → same); `unit-invalid-handler`, `unit-missing-arm` (Not confirmed → same); `unit-marker-lines` (echo / `[INFO]`-prefixed lines that look like results: Confirmed — caps → same). cluster: `cluster-pass` (Confirmed — caps → same); `cluster-refute-count-over`, `cluster-refute-race-over` (Refuted → same); `cluster-memhigh-dM`, `cluster-memhigh-grows-with-rejections` (Refuted for memory → same); `cluster-partial-ratio-low`, `cluster-online-900-applied`, `cluster-control-pc-miss`, `cluster-control-nh-retains` (Partial → same); `cluster-invalid-config`, `cluster-missing-arm` (Not confirmed → same); `cluster-marker-lines` (`QFILL HOLD_END`, `QFILL location`, `QFILL firstTooBig=` lines: Confirmed — caps → same) |
| `known-answer.py` | `1ac36dfcbd8f9a9c2a1865c3f27767481eb8151dd6ab8879afd72592aef94159` | the driver of the 21 cases above (exact verdict-class match) |
| `jmxread.py` | `d4b9fd9eb45cc0b93e30f20b84d30725d5605e3ee61ba7908f089bd9b92e6a6d` | instcheck before the freeze: 1-s samples show `numActiveGeneralHandler=1`, `numCallsInGeneralQueue=4`, `queueSize=5780` for 5 × 1 KiB puts held (1 in the handler, 4 queued) (`run1/prefreeze/instcheck-readings.txt`) |
| `qtest/QFill.java` (classifier) | `7c6f2ebee6ef197f7487efbbd08dbb7d6f39989ecc96beb2e78cc516ef9ff79d` | `QFill --selftest`: 6 cases (3 tooBig incl. a `RemoteWithExtrasException`, 1 dropped, 2 other incl. "queue is not full") → `SELFTEST ALL OK` (`run1/prefreeze/qfill-selftest.txt`) |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08, 18:01–19:15 EST (node: 16:01–17:15 MST) | not done |
| Node (CloudLab name and type) | `pc75` (hostname `node3`), 40 cores, 125 GiB RAM; session on `pc63`; node lock `/mydata/s4/NODE-LOCK/owner` names o42 (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`); surefire fork `-Xmx3g -Xms1000m`, Parallel GC (`O42-JVM` line in `run1/unit/lines-TestCallQueueLengthCap.txt`); RegionServer `-Xms2g -Xmx2G -XX:MaxDirectMemorySize=2G -XX:+UseConcMarkSweepGC -XX:NativeMemoryTracking=summary` (`run1/cluster/<arm>/rs-cmdline.txt`) | |
| Ant (`ant -version`) | n/a (HBase: Apache Maven 3.6.3) | |
| Local source copy | HBase `rel/2.6.7` via `copy-source.sh` to `pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1/src` (`run1/copy-source.log`); the cluster tier used a copy of the node's built `hbase-2.6.7` distribution in the run folder (`cluster/hbase`); nothing installed to `~/.m2` | |
| Case-file commit / harness commit | repository HEAD `30de2bb38`, case file last changed in `6a530f087`; as filed sha256 `66aedde9…0017`, frozen sha256 `fc82b369…c98b` (§1); harness uncommitted at run time, hashes in `run1/FREEZE.txt` | |
| Storage for node data | `/mydata` (local block store, 753 GiB, 4 % used) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-run1/` — `unit/` (Maven logs, surefire reports), `unit-attempt1/`, `cluster/out/<arm>/` (histograms, NMT, 1-s JMX samples, RS/master logs, GC logs, client output), `cluster/cluster-run-*.log`. Trimmed after the run (source copy, distribution copy, data dirs, pid files removed): **13 MB**. Nothing left running (no java process, no listener on 2181/160x0). | |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1 (unit, attempt 1) | B2c/A2, arm D (direct queue), cleanup between capacities | The probe emptied the queue with `AdaptiveLifoCoDelCallQueue.clear()`, which the class does not support (`UnsupportedOperationException`, `run1/unit-attempt1/attempt1-excerpt.txt`) — an instrument defect of the harness, not of the case file. It stopped the test after arms W and D C = 250 (16:16:40 MST). The `run1.sh` driver had already started ZooKeeper and the master for cluster arm L10; both were stopped with `hbase-daemon.sh` and their output set aside (`run1/cluster/cluster-run-arms-aborted.log`, `cluster-run-arm-L10-aborted.log`) — no cluster reading was taken. | `clear()` removed from the probe (each capacity already uses a new queue); no other change. FREEZE.txt addendum 18:17:39 EST records the new probe hash. The unit tier restarted from its beginning; attempt 1's D C = 250 reading (heap Δ 262,178,160 B) equals attempt 2's, and is not used. | Restart unit tier (2026-12-08); predictions and bands unchanged | none needed (harness only; case-amended.md unchanged, sha256 `fc82b369…c98b`) |
| D2 | 1 (cluster, analysis) — found after the readings | A6 band PC2 (positive control) | The frozen band placed the byte-cap message in the RS log ("RS log has 'is hbase.ipc.server.max.callqueue.size too small?'"); the filed B3f row says only that the client gets these *errors*. The server sends this message to the client in the `CallQueueTooBigException` (`ServerRpcConnection` → `sendErrorResponseForCall`) and never logs it. Readings: RS log 0 lines (`run1/cluster/PC/bytecap-lines.txt`); client `QFILL firstTooBig=…CallQueueTooBigException: Call queue is full on pc75…, is hbase.ipc.server.max.callqueue.size too small?` (`run1/cluster/PC/qfill-main.out`). A design defect of amendment A6, found after the reading, so the frozen band stands. | Not fixed in the frozen file. Per the freeze rule a corrected script `analyze-v2.py` (only change: PC2 reads the client's `QFILL firstTooBig=` line) was run beside the frozen one; both outputs are kept (`run1/cluster/analyze-cluster.txt`, `analyze-cluster-v2.txt`); known-answer for v2 ALL OK (`harness/known-answer-v2/`). | Frozen verdict filed (Partial); owner call 1 (§8) | — (left for the owner; stage-3 wording of B3f is right) |

## 4. Run 1

**Scope:** both tiers. Unit (B2): arms W (warm-up, discarded), D (C = 250, 300, 600), S (codel, L = 50, 250, 300, 600),
SF (fifo control), R (race, 20 trials at L = 50, 300, 600); regression `TestSimpleRpcScheduler`. Cluster (B3): held arms
L10 (unset), L50, L300, L600; race R300, R50 (5 trials each); ONLINE (600 → 300 → 900); controls PC (byte cap 200 MiB),
NH (no hold), FIFO (L = 300). Unit 16:17:39–16:20:06 MST, cluster 16:20:06–16:59:30 MST. **Command log:**
`hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-*.log`.

### 4.1 Readings

**Unit tier** (all from `run1/unit/lines-TestCallQueueLengthCap.txt`, scored in `run1/unit/analyze-unit.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire | `TestCallQueueLengthCap` 1 test, 0 failures, 0 errors (52.1 s); `TestSimpleRpcScheduler` 16 tests, 0 failures | `run1/unit/org.apache.hadoop.hbase.ipc.TestCallQueueLengthCap.txt`, `…TestSimpleRpcScheduler.txt` |
| W (warm-up, discarded) | codel L = 50: accepted 50 / rejected 749, queueLen 50, ran 51 after release | `O42-W` |
| D C = 250 / 300 / 600: accepted / rejected / size / first refusal | 250 / 550 / 250 / offer 251; 300 / 500 / 300 / 301; 600 / 200 / 600 / 601; no accept after a refusal | `O42-D` |
| D heap Δ (band C × 1,048,592 × [0.9, 1.1]) | 262,178,160 / 314,613,624 / 629,234,464 B = 1.0001 MiB per call | `O42-D` |
| S (codel) L = 50 / 250 / 300 / 600: accepted / rejected / queueLen | 50 / 749 / 50; 250 / 549 / 250; 300 / 499 / 300; 600 / 199 / 600; dropped 0, handler entered, one queue, hard limit max(L, 250) | `O42-S` |
| S heap Δ (band (L + 1) × 1,048,592 × [0.9, 1.1]) | 53,484,960 / 263,227,640 / 315,662,928 / 630,276,448 B = 1.0001 MiB per held call; ratio 600/300 = 1.9967 (band [1.8, 2.2]) | `O42-S` |
| SF (fifo control), same values | counts identical to S; heap Δ within 500 B of S | `O42-SF` |
| R L = 50, 20 trials × 800 dispatches | final 50 in 19 trials, 51 in trial 5 (running max 51); accepted + rejected = 800 every trial | `O42-R L=50` |
| R L = 300 / 600, 20 trials each | final = running max = L in every trial | `O42-R` |

**Cluster tier** — W1 = the in-hold window, P / P2 = memory readings after the main fill and after the second burst of 200
(scored in `run1/cluster/analyze-cluster.txt`; each arm's files in `run1/cluster/<arm>/`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all held arms | validity | instantiation, allocator, RS command line, warm-up, gate, CoDel drops | `default.FPBQ.Codel`, `AdaptiveLifoCoDelCallQueue`, `numCallQueues=1`, `handlerCount=1`, `maxQueueLength=L_eff`; `UnpooledByteBufAllocator`; `-Xmx2G -Xms2g … NMT=summary`; warm-ups ok; `numActiveGeneralHandler` = 1 in every window sample; `numGeneralCallsDropped` = 0 | `rs-instantiated.txt`, `rs-allocator.txt`, `rs-cmdline.txt`, `samples.txt` |
| unset (= 10) | A (held) | count / server tooBig / client | 10; 789; client `rejected_tooBig` 789, `pending` 11, `done_ok` 0 | `L10/jmx-points.txt`, `L10/qfill-main.out` |
| unset (= 10) | A | `queueSize`; ΔM(P) | 11,535,854 B; 23.4 MiB (heap 1.3 + Internal 22.0) = 2.124 MiB per slot | `L10/mem.txt` |
| 50 | A | count / server / client | 50; 749; 749 / 51 | `L50/` |
| 50 | A | `queueSize`; ΔM(P) | 53,484,414 B; 103.4 MiB (Internal 102.0) = 2.027 MiB per slot | `L50/mem.txt` |
| 300 | A | count / server / client | 300; 499; 499 / 301 | `L300/` |
| 300 | A | `queueSize`; ΔM(P) | 315,663,389 B; 603.8 MiB (Internal 602.0) = 2.006 MiB per slot | `L300/mem.txt` |
| 600 | A | count / server / client | 600; 199; 199 / 601 | `L600/` |
| 600 | A | `queueSize`; ΔM(P) | 630,278,189 B; 1204.0 MiB (Internal 1202.1) = 2.003 MiB per slot | `L600/mem.txt` |
| 300 → 600 | A | ΔM(600) / ΔM(300) (band [1.7, 2.3]); fit (recorded) | 1.9941; ΔM = 2.0011 MiB × (L + 1) + 1.37 MiB, R² = 1.00000 | `analyze-cluster.txt` |
| 10 / 50 / 300 / 600 | A, second burst of 200 | count; server cumulative; burst client; ΔM(P2) − ΔM(P) | unchanged (10 / 50 / 300 / 600); 989 / 949 / 699 / 399; 200 of 200 refused; 0.00 / 0.07 / 0.01 / 0.01 MiB | `qfill-burst2.out`, `mem.txt` |
| all held arms | A | `memStoreSize` during the hold | flat (2,120,152–2,120,174) | `samples.txt` |
| 300 | race (8 × 100), 5 trials | count; server Δ; clients | 300 in every sample of every trial; 499 each; clients sum `pending` 301, `rejected_tooBig` 499, `other` 0 | `R300/qfill-T*-p*.out`, `R300/samples.txt` |
| 50 | race, 5 trials | count; server Δ; clients | 50 in every trial (no overshoot); 749; `pending` 51, `rejected_tooBig` 749 | `R50/` |
| 600 → 300 | online, fill A | count; server cum.; client; ΔM | 300; 499; 499 / 301; 603.7 MiB | `ONLINE/qfill-A.out`, `ONLINE/mem.txt` |
| 300 → 900 | online, fill B | WARN; count; server cum.; client; ΔM | one WARN `Requested soft limit 900 exceeds queue hard limit/capacity 600. A region server restart is required…`; 300; 998; 499 / 301; 648.1 MiB (NMT Internal as in A, +44.5 MiB live heap `byte[]`) | `ONLINE/warn-lines.txt`, `ONLINE/qfill-B.out`, `ONLINE/mem.txt` |
| 600 → 300 → 900 | online | reloads | two "Reloading the configuration from disk." lines (23:47:15 and 23:48:54 UTC) | `ONLINE/reload-lines.txt` |
| 600, byte cap 200 MiB | PC | count; server; client; ΔM | 198; 601; 601 / 199; 399.6 MiB (Internal 398.0) = 2.008 MiB per slot, < ½ × 1204.0; second burst: 200 refused, Δ −0.05 MiB | `PC/` |
| 600, byte cap 200 MiB | PC | byte-cap message | RS log 0 lines; client exception `CallQueueTooBigException: Call queue is full on pc75…, is hbase.ipc.server.max.callqueue.size too small?` | `PC/bytecap-lines.txt`, `PC/qfill-main.out` |
| 10 (unset) | NH (no hold) | queue at rest; NMT Internal(DRAIN) − Internal(B0) | 0 calls, `queueSize` 0; +4.0 MiB (band ≤ 64 MiB); client 800 ok / 0 tooBig (recorded only) | `NH/jmx-points.txt`, `NH/mem.txt`, `NH/qfill-main.out` |
| 300 | FIFO control | count; server; client; ΔM | 300; 499; 499 / 301; 597.7 MiB = 1.986 MiB per slot; second burst refused, Δ −0.28 MiB | `FIFO/` |
| all held arms | recorded only | after release; DRAIN | client `ok` = L_eff + 1 in every arm; NMT Internal back to baseline at DRAIN; `numLifoModeSwitches` 0 during the hold, 120 at L600 DRAIN | `qfill-main.out`, `mem.txt`, `L600/jmx-points.txt` |

### 4.2 Conclusion and logic

1. **Validity** — valid. Every held arm reached its limit and went past it (800 + 200 requests against L ≤ 600)
   [observed: `run1/cluster/analyze-cluster.txt`, C1/C2/C6 rows]. Hold-fixed settings: one general handler held by the gate
   (`numActiveGeneralHandler` = 1 in every window sample), one call queue of class `AdaptiveLifoCoDelCallQueue` with
   `maxQueueLength` = L_eff, `UnpooledByteBufAllocator`, byte cap 4 GiB (200 MiB in PC), no CoDel drops, memstore flat
   [observed: `run1/cluster/<arm>/rs-instantiated.txt`, `rs-allocator.txt`, `rs-conf-keys.txt`, `samples.txt`]. Unit: handler
   entered, one queue, dropped 0 in every scheduler arm [observed: `run1/unit/analyze-unit.txt` validity rows]. The unit tier
   ran after a restart for instrument defect D1 (§3); attempt 1 produced no reading that is used.
2. **Readings** — nothing contradicts another. Three things are unusual: (a) the unit race at L = 50 ended at 51 in one of 20
   trials [observed: `run1/unit/lines-TestCallQueueLengthCap.txt`, trial 5], inside the frozen [50, 57] band, while the cluster
   race at L = 50 never overshot (the 8 clients overlapped little: in R50 T1 one client got all 51 slots [observed:
   `run1/cluster/R50/qfill-T1-p*.out`]); (b) ONLINE fill B's ΔM is 44 MiB above fill A's, all of it live heap `byte[]`, with
   NMT Internal identical [observed: `run1/cluster/ONLINE/mem.txt`] — the memstore of part A's 301 released puts [inferred:
   the gate is before the memstore and part A's puts ran after release]; (c) the PC byte-cap message is absent from the RS log
   and present in the client's exception [observed: `run1/cluster/PC/bytecap-lines.txt`, `qfill-main.out`] (D2).
3. **Matched row** — Unit B2g row 1: "accepted = size = C (direct) and = L (scheduler); heap delta ≈ accepted × 1 MiB; 600/300
   ratio ≈ 2" — D accepted = size = C, S queueLen = L, heap 1.0001 MiB per held call, ratio 1.9967 [observed:
   `run1/unit/analyze-unit.txt`]. Cluster B3g row 1: "`numCallsInGeneralQueue` = L at saturation, rejections = N − 1 − L, NMT
   and `queueSize` ∝ L (600/300 ≈ 2)" — count = L_eff, server and client rejections 799 − L_eff, `queueSize` ≈ (L + 1) × 1 MiB,
   ΔM ratio 1.9941 [observed: `run1/cluster/analyze-cluster.txt`]. Under the frozen A6 mapping one control (PC2) misses, so the
   frozen cluster verdict is **Partial** (row 1 matched, control not met); `analyze-v2.py` gives Confirmed.
4. **Excluded rows** — B2g "size > C" / "max queueLen > L for L ≥ 250" (**Refuted**): D size = C, R L = 300/600 running max = L
   in all 40 trials. B2g "heap below 50 %": 1.0001 MiB per call. B2g "heap grows with K": heap follows C / L + 1, rejected
   calls not retained. B2g "fifo differs": SF equal to S. B3g "count > L for L ≥ 250" (**Refuted**): never above L_eff in any
   sample, including races and the online arm. B3g "NMT keeps rising while the queue is flat and rejections continue"
   (**Refuted for memory**): ΔM(P2) − ΔM(P) ∈ [−0.28, 0.07] MiB while 200 more were refused. B3g "NMT the same at 300 and
   600": ratio 1.9941. B3g PC "queue still reaches 600": stopped at 198. B3g "observer not attached" / "drops > 0": gate held,
   drops 0 [all observed: `analyze-unit.txt`, `analyze-cluster.txt`].
5. **Observed vs. inferred** — the conclusion rests on observed counts and memory deltas. Inferred: that the ≈ 2 MiB per slot
   is the retained power-of-two cumulation buffer (consistent with A6's source count and with `queueSize` ≈ 1 MiB per call,
   not separately observed); the cause of ONLINE B's heap extra (part 2b); that the byte-cap message is never logged by the
   RS (source reading of `sendErrorResponseForCall`, plus 0 lines observed).
6. **Deviations and gaps** — D1 restarted the unit tier (no change to predictions). D2: the frozen PC2 band looked in the wrong
   place; the frozen verdict is filed, v2 reported beside it. The cluster R50 race showed no overshoot, so the soft-limit race
   is evidenced only by the unit tier. Run 2 not done.
7. **Core question** — Usage follows the constraint: the queue holds exactly L requests (C in the direct queue) at every value,
   the rest are refused (parts 1, 3), and queued-request memory is ≈ 2.0 MiB per admitted 1 MiB request, linear in L + 1 with
   R² = 1.0000 (part 3). The cap bounds memory: it stays flat while further requests are refused and returns to baseline after
   release (parts 3, 4). The one frozen miss is a placement error in a control check, not a reading against the claim (parts 2,
   6).

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g row 1 matched, but frozen control PC2 not met → Partial
(does not settle); corrected check `analyze-v2.py` → confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `rs-instantiated.txt`, `rs-allocator.txt`, `rs-cmdline.txt` (L600, PC, ONLINE), `samples.txt` active = 1 and drops 0; unit validity rows in `analyze-unit.txt`. D1's aborted L10 start left no reading (`cluster-run-arm-L10-aborted.log`). |
| 2. Readings | yes | Unit trial 5 line `accepted=51 … maxSeen=51` re-read; ONLINE `mem.txt` PA/PB `nmtInternalKB` 635,181 / 635,252, `bytesB` 8.6 → 54.9 MB; PC `bytecap-lines.txt` empty and `qfill-main.out` `firstTooBig` line. |
| 3. Matched row | yes | Counts, `queueSize`, ΔM and ratio re-read in `analyze-cluster.txt` and against `L300/mem.txt`, `L600/mem.txt`; unit `O42-D`/`O42-S` lines. |
| 4. Excluded rows | yes | Max over all samples ≤ L_eff in each arm (`analyze-cluster.txt` "max(all)"); C6 rows; R300/R50 trial rows. |
| 5. Observed vs. inferred | yes | The inferred statements do not carry the verdict: the claim needs memory to follow the count, which is observed; the 2× factor is within the frozen band either way. |
| 6. Deviations and gaps | yes | D1 and D2 recorded; the frozen output is the filed one; v2 output kept beside it (`analyze-cluster-v2.txt`, diff = the PC2 line and the verdict line only). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B3g row 1 logic: count = L → rejections → memory ∝ L → flat while rejecting; each step observed. |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 is settled from run 1's evidence; the cluster Partial comes from a frozen band's
placement, which a second run under the same frozen file would reproduce exactly. A rerun with PC2 frozen on the client
exception is a retry (redesign), not a run 2 (filing.json `retry`).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** — unit settles (Confirmed — caps), cluster is
Partial under the frozen script only because control check PC2 looked for the byte-cap message in the RS log; every claim
band held. If the owner accepts `analyze-v2.py` (owner call 1), cluster Confirmed → **true positive**.

**Claim tested:** `hbase.ipc.server.max.callqueue.length` caps the number of queued RPC calls (exactly L in the
`AdaptiveLifoCoDelCallQueue`, hard capacity max(L, 250) at line 188's `offer`), and so caps the RegionServer memory held by
queued requests: memory follows L and does not grow while further requests are refused.
"Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1; every A3 band met) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Partial — caps (does not settle)** (B3g row 1 matched; frozen control PC2 not met — byte-cap message looked for in the RS log; `analyze-v2.py`: Confirmed — caps) | caps | run 1 + self-check | 2026-12-08 |

**Owner calls.** (1) Accept `analyze-v2.py` for the cluster tier: frozen PC2 reads 0 RS-log lines, v2 reads the message in
the client exception (`run1/cluster/PC/qfill-main.out`); everything else is byte-identical (cluster → Confirmed, class →
true positive). (2) Accept the unit-tier restart for D1 (probe `clear()`; attempt 1's one comparable reading equals attempt 2's).

**Findings beyond the verdict.** Each queued 1 MiB request pins ≈ 2.0 MiB of direct memory (Netty cumulation buffer
retained by the frame slice), so the queued-request memory is about 2 × L × request size, not L × request size. The
codel soft limit can be overshot by a race (51 at L = 50 in 1 of 20 unit trials), never past the hard capacity. The
byte-cap ("is hbase.ipc.server.max.callqueue.size too small?") and count-cap rejections share one metric
(`exceptions.callQueueTooBig`) and only the client sees which cap fired. An online raise above the hard capacity
(900 > 600) is refused with one WARN and the old limit is kept; a lower limit applies online.

**Feedback filed:** the case file's section D "Stage-4 feedback" filled in `case-amended.md` (2026-12-08); amendments A1–A6
(before the freeze, sha256 `fc82b369…c98b`); the coordinator commits them.

## Later attempt

Attempt 2 (2026-12-08): [hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2.md](hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2.md) (design [hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2-design.md](hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2-design.md)) — true positive. The latest attempt's class is the case's class (redesign playbook §5).
