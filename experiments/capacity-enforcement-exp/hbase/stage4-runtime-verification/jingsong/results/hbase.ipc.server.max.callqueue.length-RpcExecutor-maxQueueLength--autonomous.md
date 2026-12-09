# hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.md) (queue order 53)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: queued calls = soft limit for L = unset/5/100/250/400, hard = max(L, 250), held heap = Q × 1 MiB, the L = 100000 control holds all 300; cluster: one queue plateaued at exactly 100/50/250/1000 and online 200 (400 refused, stays 200) while every further put was refused, held RegionServer memory 65 → 1015 MiB ≈ 2 × request per held call; byte-cap and offered-load controls as predicted)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).
>
> **Node and versions:** `pc72`, Ubuntu 22.04.2 (`5.15.0-203-generic`), OpenJDK 1.8.0_514, Maven 3.6.3; repository
> HEAD `30de2bb38` (session start) / `d10b0fe5c` (at the freeze; case file unchanged); as-filed sha256
> `71b3e1374a36b264735bdf33c5e408e4804c0c47626232bd753614b43266248d`, frozen sha256
> `043576c29a4e4a50851f5b2d14e43ecf2e17b00edfff031ff51a4d71915c5a9a`; full raw logs
> `pc72:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength-run1/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `30de2bb38` at the start of this session (the case file is unchanged at `d10b0fe5c`, HEAD at the freeze; it was added in `bfec79492`), sha256 `71b3e1374a36b264735bdf33c5e408e4804c0c47626232bd753614b43266248d`. After the audit's amendments A1–A10 (all 2026-12-08, before any reading of run 1): **frozen sha256 `043576c29a4e4a50851f5b2d14e43ecf2e17b00edfff031ff51a4d71915c5a9a`** (`run1/case-amended.FROZEN.md`, read-only copy), frozen at 2026-12-08 21:34:20 EST (19:34:20 MST on the node), before any reading of run 1 (`run1/FREEZE.txt`). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous/): `TestCallQueueLengthCap.java` (unit probe), `unit-run.sh`, `cluster-run.sh`, `cq/QueueHoldObserver.java` (flag-file hold coprocessor, from order 51), `cq/QueueFlood.java` (client, from order 51, + second burst), `jmxread.py` (1-s JMX sampler), `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/`, `amend.py` (inserts A1–A10), `chain.sh` (runs steps in order on the node), `fetch.sh` (copies readings; written after the freeze, not an instrument). Not committed by this session (the coordinator files them); hashes at the freeze in `run1/pre-freeze/harness-sha256.txt`. |
| **Tiers and values** | Unit (B2): one general FIFO queue (10 handlers × factor 0.1), L = unset (→ soft 100 / hard 250), 5, 100, 250, 400 with 1000 × 1 MiB dispatches; resize 5 → 200 → 300 (refused) and 400 → 300; 16-thread race at L = 5 (20 repeats); positive control L = 100000 with 300 × 1 MiB. Cluster (B3): one RegionServer, 10 handlers, 1 general FIFO queue, 512 KiB puts from one connection: L = unset (W 200), 50 (W 200), 250 (W 400), 1000 (W 1600), online 50 → 200 → 400 (W 500 each), controls C1 (L = 1000, byte cap 128 MiB, W 1600) and C2 (L = 1000, W 300). |
| **Audit bottom line** | **Ready after amendments** (A1–A10) — 2026-12-08. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: a count of queued calls per queue, each holding its request frame; bytes = count × frame. B2d/B3d measure bytes (unit `dHeap`, cluster ΔM). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit: unset (default), 5, 100, 250, 400 (+ online values). Cluster: unset, 50, 250, 1000 (+ online 200/400). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A6) | Unit as filed used `MemoryMXBean` after `System.gc()` (TLAB-granular, orders 16/26) and Mockito mocks (retain arguments): A2 uses a Proxy stub and the live-histogram Total. Cluster as filed used histogram Total + `nettyDirectMemoryUsage` with the pooled allocator (chunk-granular; Total inflated by the RS report, order 44): A6 uses `allocator=unpooled`, NMT Internal + histogram `[B`. B2d names the gap (a `byte[]` stands in for frames in the unit tier). |
| A. Core question | usage driven to the limit and past it | Met | Unit: 1000 dispatches against caps ≤ 400. Cluster: W = 1.5 × (L + 10) (min 200), plus a second burst (A5). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (one queue, unstarted executor / held handlers, positive controls L = 100000, C1, C2). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | Counts exact as filed; memory as "≈" bands with ranges; A3/A8 freeze every band with its resolution and noise allowance, incl. the filed relations (ratio [0.8, 3], ΔM(1000)/ΔM(250) in [3, 5]). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A4, A8) | B2g/B3g cover exceed, flat, not reached, instrument blind, byte cap, online not reloaded, hard capacity not enforced. Missing/NA readings and the Partial mapping of side bands added by A4/A8. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling = soft limit per L (and hard = max(L, 250)); disallow evidence: `dispatch` returning false and the refused-resize WARN (unit), the client's `CallQueueTooBigException` "too many items queued" per call and the second burst refused in full (cluster). |
| B. Logic | alternative explanations and their controls | Met | Draining (unstarted executor; held handlers, `numActiveGeneralHandler` = 10), offered load (C2), another cap binding (C1, byte-check message classified), race overshoot (one connection; unit concurrency step), retained mocks (A2 Proxy stub). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A7) | As filed: `mvn -am install`/assembly build from the copy (forbidden here), a 1-h sleep hold (blocks shutdown), and `update_config` sent into a full general queue (it is served from that queue, order 51). A1/A5/A7 fix them. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A6, A7, A8) | 10-s sampling against 10-s-cached JMX (A6: 1 s), plateau window, hold timing, phase order, stop made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Listed as work for step 1 (B2a, B3a); written here; `pc72` has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | M1000: 1010 held × ~1 MiB direct ≈ 1 GiB < `-XX:MaxDirectMemorySize=4g`; byte sum 1010 × 524,426 B = 530 MB < 1 GiB cap; client 3200 × 512 KiB in flight under `-Xmx4g`/4g direct; unit 400 MiB + 300 MiB under `-Xmx3g`. No data written (puts bypassed). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RpcExecutor.java:59` (250), `:164-169` (default soft from handlers, `queueHardLimit = max`), `:197-206` (FIFO `LinkedBlockingQueue(queueHardLimit)`, Instantiated log line), `:450-471` (`resizeQueues`, WARN, old soft kept), `BalancedQueueRpcExecutor.java:39-63`, `FastPathBalancedQueueRpcExecutor.java:44-54`, `ServerRpcConnection.java:581-591` (byte check) and `:653-666` (dispatch, "too many items queued ?"), `CallRunner.java:63-70` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install` | A1 (2026-12-08) | the shared `~/.m2` must not receive case builds |
| R2 | Proxy stub instead of Mockito; histogram Total instead of `MemoryMXBean`; warm-up arm; 20 race repeats; bands applied by a script | A2 | Mockito retention (order 2), TLAB-granular heap reading (orders 16/26), first-baseline drift (order 7) |
| R3 | Unit bands exact, with resolution and allowance | A3 | "≈" is not a frozen band (order 16) |
| R4 | Unit reading → verdict mapping incl. missing data | A4 | every outcome has a row (protocol) |
| R5 | Use the node's distribution; flag-file hold; retries-0 client with a second burst | A5 | no build from a case copy; a 1-h sleep blocks shutdown; exact admitted/refused accounting and the "rejections keep rising" observation |
| R6 | 1-s JMX; `allocator=unpooled` + NMT Internal + histogram `[B`; histogram Total and `nettyDirectMemoryUsage` recorded only | A6 | JMX cache (orders 10–12), pooled chunks (orders 45/47/48/51), RS-report text in Total (order 44) |
| R7 | Exact boots/phases/timing; online `update_config` between phases with the queue empty | A7 | runnable without re-deriving; admin RPC served from the general queue (order 51) |
| R8 | Cluster bands (exact counts, C1 [243, 245], memory bands with allowance) and mapping | A8 | "≈" and "≤" replaced; side observations recorded only (orders 26–30) |
| R9 | Trim the run folder instead of deleting it | A9 | keep logs as evidence |
| R10 | Analysis scripts frozen with the design | A10 | pipeline review item 3 |
| R11 | (stage 3) B3f's queueSize/ΔM text assumed one frame per held call on the heap; with Netty's cumulation buffer a held 512 KiB frame pins a 1 MiB buffer (≈ 2 × V, orders 43/51), so the cap on memory is ≈ 2 × L × request size per queue | left for stage 3 | the filed bands and relations (ratio ≤ 3) already allow it |
| R12 | (stage 3) B2c's sketch: `mock(ServerCall.class)` + `mock(CallRunner.class)` keeps every payload reachable through Mockito's invocation records, so rejected payloads would also count in `dHeap` | left for stage 3 | replaced by A2 here |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

The bands are applied only by these scripts; they were written before any reading of run 1, tested on hand-made
known-answer inputs (`harness/known-answer/`, built by `known_answer.py`) and end to end on the real pre-freeze
instcheck outputs (`run1/pre-freeze/`), and not changed after the freeze.

| File | sha256 (first 16) | Known-answer inputs (expected → actual) |
|---|---|---|
| `analyze_unit.py` | `e23b2fbe7d605fb4` | unit-pass (real instcheck lines) → Confirmed ✔; unit-refute-sweep5 (qsize 6 at L = 5) → Refuted ✔; unit-refute-resize (refused 300 took effect) → Refuted ✔; unit-partial-dheap (1.5 × payload at L = 250) → Partial ✔; unit-partial-conc (qsize 25) → Partial ✔; unit-partial-nowarn → Partial ✔; unit-marker (echoed non-`O53-` line with a keyword, a garbage `O53-ARMgarbage` line, control dHeap NA) → Not confirmed ✔; unit-missing (empty) → Not confirmed ✔; unit-void (all dHeap ≈ 0) → Not confirmed ✔. **End to end:** real unit instcheck (S = 64 KiB; every arm, the WARN as HBase writes it in the surefire output) → Confirmed - caps, 55 PASS (`run1/pre-freeze/unit-instcheck-analysis.txt`); counts, bytes and the histogram deltas read by hand against `run1/pre-freeze/unit-instcheck/lines.txt`. |
| `analyze_cluster.py` | `96bf603282085e03` | cluster-pass → Confirmed ✔; cluster-na-sample (all-NA JMX sample in a window) → Confirmed ✔; refute-M50 (plateau 60) → Refuted ✔; refute-O3 (250) → Refuted ✔; refute-flat (ΔM flat across L, C2 moving) → Refuted ✔; control-C2, control-C1 → Not confirmed ✔; invalid-active (9 handlers) → Not confirmed ✔; bytecap-M1000 → Not confirmed ✔; notreached-M250 → Not confirmed ✔; missing-memP → Not confirmed ✔; partial-memory, partial-O2-notreloaded, partial-nowarn → Partial ✔; missing-boot → Not confirmed ✔; an echoed `JMX-echo` sample line is ignored in every set. **End to end:** real cluster instcheck IC (L = 50, byte cap 64 MiB, real 512 KiB puts and 60-s hold, second bursts, accepted online 200, refused online 400) → Confirmed - caps, 27 PASS (`run1/pre-freeze/cluster-instcheck/analysis.txt`): plateau 50 then 117 (byte cap, 127 admitted = floor(64 MiB / 524,426 B)) read from the sampler, 60 ok / 340 count refusals and 127 ok / 873 byte refusals from the client, the WARN from the RS log, ΔM 65.0 and 132.0 MiB (NMT Internal +60.0 / +127.0 MiB = 1.0 MiB per held frame, `[B` +5.0 MiB = 10 running value copies). |
| `known_answer.py` | `d6bcf6ebdcee16b2` | builds the inputs above; `run1/pre-freeze/known-answer-results.txt`: 24 inputs, 0 mismatches. Its first pass had one mismatch (notreached-M250 read as Refuted through `client.ok`); `analyze_cluster.py` was fixed before the freeze and before any reading of run 1. |
| `jmxread.py` | `c652e5f66abd7319` | instrument (orders 43/51, + `nettyDirectMemoryUsage` recorded only); NA fields exercised by cluster-na-sample |

Full hashes of every harness file at the freeze: `run1/pre-freeze/harness-sha256.txt`. After the run the `known-answer/` tree was packed as
`harness/known-answer.tar.gz` (4.8 MB of synthetic samples → 0.1 MB; contents unchanged, tree hash `af628b059f8deaaf…` as at the freeze).

## 2. Environment

| Field | Run 1 | Run 2 |
|---|---|---|
| Date | 2026-12-08 (node shells MST; daemon and surefire logs UTC; pc63 EST). Freeze 19:34:20 MST; unit run 19:34:26–19:35:09 MST; cluster 19:35:09–19:52:16 MST (boots K0–K4) | not done |
| Node (CloudLab name and type) | `pc72` (`node2`), 40 cores, 125 GiB RAM, `/mydata` local disk; session node `pc63` | |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`; JDK 8 `jcmd`) | |
| Build tool | Apache Maven 3.6.3 (online), `-Dhadoop.profile=3.0` | |
| Local source copy | `copy-source.sh pc72:<run>/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at HEAD `30de2bb38`; cluster tier: copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7) | |
| Case-file commit / harness commit | case file as filed (added in `bfec79492`, unchanged at `30de2bb38` and `d10b0fe5c`), sha256 `71b3e137…248d`; frozen amended version sha256 `043576c29a4e4a50851f5b2d14e43ecf2e17b00edfff031ff51a4d71915c5a9a`; harness not committed by this session (hashes in `run1/pre-freeze/harness-sha256.txt`) | |
| JVMs | unit: surefire fork `-Xmx3g -Xms1000m` (`-Dsurefire.Xmx=3g`), Parallel GC (`PS Scavenge,PS MarkSweep`), maxHeap 2,863,661,056 B; RS: `-Xms4g -Xmx4g -XX:+UseG1GC -XX:MaxDirectMemorySize=4g -XX:NativeMemoryTracking=summary`, `hbase.netty.rpcserver.allocator=unpooled`; master/ZK 1g G1; client `-Xmx4g -XX:MaxDirectMemorySize=4g` | |
| Storage for node data | `/mydata` (local) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength-run1/` (unit/, cluster/out/{setup,IC,K0..K4}/ with daemon logs, GC log, gzipped full histograms, NMT summaries; chain-*.out; 12 MB after trimming) | |

## 3. Runbook defects

None during run 1: every step ran as frozen (A1–A10). Before the freeze, the analysis script's known-answer pass found
one mapping slip of its own (above, §1.2), fixed before any reading. Not a case-file defect.

## 4. Run 1

**Scope:** both tiers as frozen. Unit: arms W, sweep (L = unset, 5, 100, 250, 400), R5, R400, concurrency (20
repeats), control. Cluster: boots K0–K4, phases Munset, M50, O1, O2, O3, M250, M1000, C2, C1. **Command log:**
`hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous/run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-boot-K{0,1,2,3,4}.log`, `run1/cluster/chain-run1-steps.txt`. Below, `run1/…` and `harness/…` paths are short for
`hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous/run1/…` (raw excerpts) and
`../harness/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous/…`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines.txt`, `run1/unit/warn-lines.txt`; surefire `Tests run: 1, Failures: 0, Errors: 0`
(`run1/unit/org.apache.hadoop.hbase.ipc.TestCallQueueLengthCap.txt`); frozen analysis `run1/unit/analyze-unit.txt`:
55 PASS, 0 FAIL, 0 MISSING). S = 1,048,576 B; one queue in every arm.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| sweep L unset (1000 × 1 MiB) | soft 100, hard 250, accepted = qsize 100, bytes 104,857,600, dHeap 104,869,680 B (100.01 MiB; ratio 1.0001) | `run1/unit/lines.txt` |
| sweep L = 5 | soft 5, hard 250, accepted = qsize 5, dHeap 5,243,720 B (5.00 MiB) | same |
| sweep L = 100 | soft 100, hard 250, 100, dHeap 100.02 MiB | same |
| sweep L = 250 | soft 250, hard 250, 250, dHeap 262,174,968 B (250.03 MiB) | same |
| sweep L = 400 | soft 400, hard **400**, 400, dHeap 419,478,880 B (400.05 MiB) | same |
| positive control L = 100000 (300 × 1 MiB) | soft = hard = 100000, accepted = qsize **300**, dHeap 314,608,800 B (300.03 MiB) | same |
| resize R5: ctor 5, f50, r200, f400, r300, f400 | 5; soft 200; +195 → 200; **300 refused** (soft stays 200); +0 → 200; hard 250 throughout | same |
| resize R400: ctor 400, r300, f600 | soft 300, hard 400; +300 → 300 | same |
| WARN | exactly one: `Requested soft limit 300 exceeds queue hard limit/capacity 250. A region server restart is required to grow the underlying queue.` | `run1/unit/warn-lines.txt` |
| concurrency L = 5, 16 threads × 200, 20 repeats | qsize 5 in 17 repeats, **6** in 3 (max 6 ≤ 20, never > hard 250) | `run1/unit/lines.txt` (`O53-RACE`, `O53-RACESUM`) |
| recorded only | warm-up arm W: 100 queued, dHeap 105,026,712 B (its baseline is the only one taken before a 1 MiB arm had run) | same |

**Cluster tier** (frozen analysis `run1/cluster/analyze-cluster.txt`: 113 PASS, 0 FAIL, 0 MISSING; verdict line
`CLUSTER VERDICT: Confirmed - caps`). V = 524,288 B; one connection; one general queue; 10 handlers held; N = admitted
= plateau + 10; frame s = 524,425–524,429 B (`queueSize` / N). Plateau = max `numCallsInGeneralQueue` over 40 1-s
samples from FLOOD_START + 20 s to hold-off; min = max in every phase. ΔM = ΔNMT Internal + Δhistogram `[B`.

| Capacity value (soft / hard) | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| unset (100 / 250) | Munset, W 200 + 200 | plateau; ok / count refusals; rising; ΔM | **100**; 110 / 290 (byte 0); 90 → 290 over burst 2; **115.0 MiB** (Internal +110.0, `[B` +5.0) | `run1/cluster/K0/{samples,marks,mem}.txt`, `K0/qf-Munset.out` |
| 50 (50 / 250) | M50, W 200 + 200 | same | **50**; 60 / 340; 140 → 340; **65.1 MiB** (+60.0, +5.0) | `run1/cluster/K1/…`, `K1/qf-M50.out` |
| 50 | O1, W 500 + 500 | same | **50**; 60 / 940; 440 → 940; 65.0 MiB | `K1/…`, `K1/qf-O1.out` |
| online 200 (200 / 250) | O2, W 500 + 500 | update; same | reload +1, no WARN; **200**; 210 / 790; 290 → 790; **215.0 MiB** (+210.0, +5.0) | `K1/updates.txt`, `K1/qf-O2.out` |
| online 400 (refused; 200 / 250) | O3, W 500 + 500 | update; same | reload +1, WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250`; **200**; 210 / 790; 290 → 790; 215.0 MiB | `K1/updates.txt`, `K1/rs-log-excerpt.txt`, `K1/qf-O3.out` |
| 250 (250 / 250) | M250, W 400 + 400 | same | **250**; 260 / 540; 140 → 540; **265.5 MiB** (+260.0, +5.5) | `run1/cluster/K2/…` |
| 1000 (1000 / 1000) | M1000, W 1600 + 1600 | same | **1000**; 1010 / 2190; 590 → 2190; **1015.1 MiB** (+1010.1, +5.0); NMT Internal 45,335 → 1,079,635 KB | `run1/cluster/K3/…`, `K3/mem-M1000.*/nmt-excerpt.txt` |
| 1000 | C2 (offered load below the cap), W 300 | same | **290**; 300 / 0 refusals; **305.0 MiB** | `K3/…`, `K3/qf-C2.out` |
| 1000, byte cap 128 MiB | C1, W 1600 + 1600 | same | **245**; 255 / 2945 refusals, **all byte-check** ('is hbase.ipc.server.max.callqueue.size too small?'), 0 count-check; 1345 → 2945; **260.0 MiB**; `queueSize` max 133,728,503 B ≤ 134,217,728 | `run1/cluster/K4/…`, `K4/qf-C1.out` |
| every phase | all | validity | `numActiveGeneralHandler` 10; Instantiated `numCallQueues=1, maxQueueLength=100/50/250/1000/1000, handlerCount=10`; `UnpooledByteBufAllocator`; dropped/other 0; warm-ups 20/20 + 20/20 OK | `K*/rs-instantiated.txt`, `K*/rs-allocator.txt`, `K*/qf-*.out`, `cluster-run-boot-K*.log` |
| relations | ratio ΔM / (plateau × V); ΔM(M1000)/ΔM(M250); O3~O2; M1000 − M50 | | 2.03–2.60 (per held call 2.01–2.17 × V); **3.823**; 215.0 vs 215.0; 950.0 MiB | `run1/cluster/analyze-cluster.txt` |
| recorded only | all | histogram Total delta | +5.1 to +6.7 MiB, but **+12.9 MiB at M250.P and +8.5 MiB at O3.P** (the `[B` delta stayed +5.0–5.5 MiB: the extra is the RegionServer report's text of the running requests, order 44) | `K*/mem.txt` |
| recorded only | all | `exceptions.callQueueTooBig` (cumulative per boot) | K0 290, K1 2860 (= 340 + 940 + 790 + 790), K2 540, K3 2190, K4 2945 (the byte check counts in the same metric) | `K*/samples.txt` |
| recorded only | all | `nettyDirectMemoryUsage` | 8,388,608 throughout (the pooled client-side/default arena metric; the unpooled server frames are not in it) | `K*/samples.txt` |
| recorded only | each `update_config` | RS log | one `ERROR … Coprocessor service MultiRowMutationService already registered … in region hbase:meta`, and the reload runs on a `default.FPBQ` handler (as order 51) | `K1/rs-log-excerpt.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: the executor was never started (no handler, so every refusal came from `dispatch`), one FIFO
   queue in every arm, surefire 1/0/0, `-Xmx3g` Parallel GC [observed: `run1/unit/lines.txt` (`O53-JVM`, `O53-ARMSTART`),
   `run1/unit/org.apache.hadoop.hbase.ipc.TestCallQueueLengthCap.txt`]. Cluster: every boot had one general FIFO queue,
   10 handlers and the expected start limit, the unpooled allocator, a successful warm-up, all 10 handlers held in every
   window, one reload per update, no dropped/other errors [observed: `run1/cluster/K*/rs-instantiated.txt`,
   `rs-allocator.txt`, `updates.txt`, `qf-*.out`, `samples.txt`]. The limit was reached and passed in every main phase
   (refusals in each, the whole second burst refused). Valid.
2. **Readings.** Nothing unusual against the bands. Per held call, NMT Internal grew 1.00 MiB (2.0 × V): each held
   ~524 KB frame pins one 1 MiB cumulation buffer [observed: `analyze-cluster.txt`; inferred: Netty's merge cumulator
   grows in powers of two and the retained frame slice pins its buffer, `NettyRpcFrameDecoder.java:103`]. The `[B` delta
   was +5.0–5.5 MiB in every phase = the 10 running puts' value copies [observed: `K*/mem.txt`; inferred from order 44].
   The 16-thread race overshot L = 5 by one in 3 of 20 repeats [observed: `run1/unit/lines.txt`].
3. **Matched row.** Unit (B2g row 1): "qsize = accepted = expected soft for every L; dHeap ∝ qsize; control 300 MiB" —
   100/5/100/250/400 with hard 250/250/250/250/400, dHeap 1.0001–1.0002 × qsize × 1 MiB, control 300.03 MiB [observed:
   `run1/unit/lines.txt`, `analyze-unit.txt`]; plus the resize line (300 refused with the WARN, 400 → 300 accepted) and
   the concurrency band [observed]. Cluster (B3g row 1): "Queued count plateaus at L for each L; queueSize and ΔM scale
   with L (≈ 4× from 250 to 1000); rejections keep rising" — 100/50/250/1000 exact and flat, ΔM 115/65/265.5/1015 MiB,
   ratio 3.82, every second burst refused in full [observed: `analyze-cluster.txt`]; with the control rows "C1 plateaus at
   ≈ 245 queued / ≤ 128 MiB" (245, 133.7 MB, all byte-check refusals) and "C2 queued = W − 10 < L, rejections ≈ 0"
   (290, 0) [observed], and the online rows (200 reached after `update_config`, 400 refused with the WARN, queue stays
   200) [observed: `K1/updates.txt`, `K1/samples.txt`].
4. **Excluded rows.** Unit: "qsize > soft single-thread or > hard" — never (exact in every arm) [observed]; "hard ≠
   max(L, 250)" — 250/250/250/250/400/100000 as predicted [observed]; "qsize correct but dHeap flat" / "dHeap ≈ 0 in the
   control" — dHeap = qsize × 1 MiB everywhere, control 300 MiB [observed]; "resize to 300 accepted with hard 250" —
   refused, soft stays 200, +0 accepted [observed]; "concurrent qsize > 20" — max 6 [observed]. Cluster: "queued count
   > L or growing" (Refuted) — exactly L, min = max over 40 samples while 200–1600 further puts were refused [observed];
   "count = L but ΔM flat across L" — 65 → 1015 MiB [observed]; "ΔM flat in all runs incl. C2" — C2 305 MiB [observed];
   "queued count never reaches L" — reached in every phase [observed]; "online 200 not reached" — 200 [observed];
   "online: queue grows past 250 after setting 400" — stays 200 [observed].
5. **Observed vs. inferred.** Inferred: (a) that the NMT Internal growth is the held request frames and not other
   native use — supported by B0 returning to 45,331–45,449 KB before every phase, the delta equal to N × 1.00 MiB in all
   nine phases (60 → 1010 held), and `queueSize` = N × 524.4 KB [observed]; (b) the 2 × factor's mechanism (power-of-two
   cumulation buffer) — from the source and orders 43/51; it does not affect the verdict, only the size of the cap.
6. **Deviations and gaps.** All deviations from the as-filed text are the pre-freeze amendments A1–A10 (the instrument
   changes A2/A6, the client and hold A5, the 60-s phases and the between-phase `update_config` A7). Gaps: the hard
   capacity is not directly observable in the cluster (it shows only through the refused-400 WARN and the unit tier);
   the unit tier holds a `byte[]` stand-in for frames (B2d); the cluster runs one RegionServer on the local FS (not on
   the RPC queue path); only the FIFO queue type and the balanced (read ratio 0) executor were run; per-queue limits
   with more than one queue (factor × handlers > 1) were not run (one queue by design, B3h).
7. **Core question.** Usage followed the constraint: with one queue the number of waiting calls stopped at exactly L
   for every value (and at the derived default 100 when unset), the hard capacity followed max(L, 250), an online raise
   within the capacity applied and one beyond it was refused — parts 3–4. The memory held by waiting requests followed
   the count: unit Q × 1 MiB exactly; cluster ≈ 2 × request size per held call, 65 MiB at L = 50 to 1015 MiB at
   L = 1000, with every further request refused while the plateau stayed flat, and the same workload held 300 calls when
   offered fewer than L (C2) and stopped at the byte cap when that bound first (C1). So the key caps RegionServer memory
   held by queued requests, at ≈ 2 × L × request size per general queue.

**Conclusion (one line):** unit — B2g row 1 (claim supported) — confirmed; cluster — B3g row 1 (claim confirmed), with
the C1, C2 and online rows as predicted — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/cluster/K{0..4}/rs-instantiated.txt` (numCallQueues=1, maxQueueLength 100/50/250/1000/1000, handlerCount=10), `rs-allocator.txt` (Unpooled), `K1/updates.txt` (reload 0 → 1 → 2), the unit `O53-JVM` line (`-Xmx3g`, `PS Scavenge,PS MarkSweep`) and the surefire summary (1/0/0). |
| 2. Readings | yes | Re-read `K3/samples.txt` around M1000 by hand (1000 queued, `queueSize` 529,673,163, 10 active, `callQueueTooBig` 590 before burst 2), `K3/mem-M1000.*/nmt-excerpt.txt` (Internal 45,335 → 1,079,635 KB), `K3/mem.txt` (`[B` 3,032,816 → 8,285,488). |
| 3. Matched row | yes | Each part of B2g row 1 and B3g row 1 (plus the C1/C2/online rows) is a frozen-band PASS in `run1/unit/analyze-unit.txt` / `run1/cluster/analyze-cluster.txt`, and the numbers agree with the raw `O53-ARM` / `QF FINAL` / sample lines. |
| 4. Excluded rows | yes | Every Refuted row (unit: qsize > soft/hard, hard ≠ max, refused resize taking effect; cluster: count > L or growing, O3 > 200, ΔM flat) checked against the raw lines: `O53-STEP arm=R5 step=r300 … soft=200`, `K1/samples.txt` O3 window 200 throughout. |
| 5. Observed vs. inferred | yes | (a) B0 Internal 45,331–45,449 KB in all `K*/mem.txt` lines; deltas = N × 1,023.9–1,024.8 KB; (b) mechanism only, not load-bearing. |
| 6. Deviations and gaps | yes | Amendments A1–A10 all dated before the freeze (`run1/FREEZE.txt` 19:34:20 MST; first reading: unit run 19:34:26 MST, `run1/unit/unit-run-run.log`). No change to any harness file after the freeze (hashes `run1/pre-freeze/harness-sha256.txt`). |
| 7. Core question | yes | Ceiling follows the knob (both tiers), direct disallow evidence (unit `dispatch` false + WARN; cluster per-call "too many items queued ?" and the fully refused second bursts), memory follows the count; controls C1/C2/L = 100000 rule out "workload could not exceed" and "offered load". |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings in both tiers (every frozen band PASS, no inferred
statement is load-bearing), the result confirms the case without a bypass, and no part of §5.1 is unsettled.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested (B1):** With `hbase.ipc.server.max.callqueue.length = L` (and one general call queue), the number of RPC
calls waiting in the general queue never exceeds L (exactly L when one thread dispatches; never more than `max(L, 250)`
in any case), and the RegionServer memory held by waiting requests plateaus at about L × request size, regardless of
how many more requests are offered, as long as L × request size stays below `hbase.ipc.server.max.callqueue.size`.
"Confirmed" below means this claim held (the memory held is ≈ 2 × L × request size with Netty's cumulation buffers,
inside the filed relation band ΔM / (queued × V) ∈ [0.8, 3]).

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1: qsize = accepted = soft for every L, hard = max(L, 250), dHeap = qsize × 1 MiB, control 300 MiB; refused resize and race rows as predicted) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1: queued count exactly L = 100/50/250/1000 and online 200, flat while every further put is refused; ΔM 65 → 1015 MiB, ratio 3.82 from 250 to 1000; controls C1 and C2 and the online rows as predicted) | caps | run 1 + self-check | 2026-12-08 |

**Positive control** (not required for a positive-estimate file): unit L = 100000 held all 300 × 1 MiB (300.03 MiB);
cluster C1 (byte cap 128 MiB binds first: 245 queued, byte-check refusals only) and C2 (W = 300 < L: 290 queued, no refusal).

**Feedback filed:** the case file's section D is filled in `case-amended.md` (this session does not write the
repository; the coordinator files it with the amendments A1–A10). No section of the case is refuted.
