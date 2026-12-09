# DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous — stage-4 results  <!-- file: results/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.md -->

> **Case:** [`DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.md) (queue order 51)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: online values > 250 refused, capacity 250, plateau moved to 500 with the constant rebuilt as 500; cluster: 3 × 250 = 750 queued calls held under refused online raises, 3000 only with the hard limit raised at start, held direct memory ≈ 2 × request per call)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `30de2bb38` (the case file is unchanged there), sha256 `4681def8bea62386f85b0ada81d3f830830b9d5ae4514b3725483cf4566e1e00`. After the audit's amendments A1–A10 (all 2026-12-08, before any reading of run 1): **frozen sha256 `4885dff2d84776df6425bedaba50956d746d6a85b125e869a7547e5c26c5421f`** (`run1/case-amended.FROZEN.md`, read-only copy), frozen at 2026-12-08 20:58:29 EST (18:58:29 MST on the node), before any reading of run 1. |
| **Harness** | [`../harness/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous/`](../harness/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous/): `TestCallQueueHardLimitBound.java` (unit probe), `unit-run.sh`, `cluster-run.sh`, `cq/QueueHoldObserver.java` (hold coprocessor), `cq/QueueFlood.java` (client), `jmxread.py` (1-s JMX sampler), `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/`, `amend.py` (inserts A1–A10), `chain.sh` (runs steps in order on the node). Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): constant H = 250 (shipped) and H = 500 (U7, patched copy); construction soft limit -1 (→ 100), 50, 250, 1000; online soft limit 200, 250, 251, 1000 (and 500, 501 at H = 500). Cluster (B3): one RegionServer, 30 handlers, 3 general FIFO queues; `hbase.ipc.server.max.callqueue.length` unset (soft 100 / hard 250), online 250, 1000, 251, and at start 1000 (soft = hard = 1000) and 50; 4000 puts of 128 KiB per phase. |
| **Audit bottom line** | **Ready after amendments** (A1–A10) — 2026-12-08. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: a count of queued `CallRunner`s, each holding its request frame; bytes = count × frame (B1). B2d/B3d measure the bytes. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met (after A3) | The constant is not configurable (A1). It is varied by patching (U7, H = 250 → 500; optional as filed, made mandatory by A3); its effective use is varied through the soft limit online (200/250/251/1000) and at construction (-1/50/250/1000), the latter lifting the hard limit as the positive control (U4, C3). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A7) | Unit: the as-filed `MemoryMXBean` reading counts TLABs; A2 uses the live-histogram Total. Cluster: as filed the live `[B` with `allocator=heap`, which is pooled and can hold frames in the direct arena (orders 43/45/47); A7 uses `allocator=unpooled` + NMT Internal. B2d names the gap (a `byte[]` stands in for frames in the unit tier). |
| A. Core question | usage driven to the limit and past it | Met | 1000–4000 dispatches against caps 100–1000 (B2c); 4000 puts against 300–3000 queue slots (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls (unstarted executor removes draining; U5 isolates capacity; U4/C3 positive control; U7 varies the constant). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A4, A9) | Counts exact in B2f/B3f; bytes as "≈ ±20 %" or "≥" bounds whose instrument was replaced (A7); A4/A9 freeze explicit bands with resolutions and allowances. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A5, A9) | B2g/B3g cover refuted, not reached, positive control failed, soft check not binding, bytes not following, byte cap, invalid hold. Missing/NA readings and the mapping of a missed side band to Partial added by A5/A9. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling follows the soft value up to H and H itself (U7); disallow evidence = WARN line of the refused resize, `dispatch`/`offer` returning false (unit), `CallQueueTooBigException` "too many items queued" at the client and `exceptions.callQueueTooBig` (cluster). |
| B. Logic | alternative explanations and their controls | Met | Draining (unstarted executor; held handlers), workload unable to exceed 750 (C3), byte cap (client classifies the byte-cap message; C3 bytes ≈ 400 MB < 1 GiB), soft-check race (U6; one connection in the cluster). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A3, A6, A8) | As filed: `mvn -am install` from the copy (forbidden here), U2 order loosely stated, `update_all_config`, unspecified client/hold timing. A1/A3/A6/A8 make them exact. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A3, A8, A9) | Hold time, sampling window and the plateau reading made exact (A8, A9). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Harness listed as work for step 1 (B2a, B3a); written here; node `pc72` has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | C3: 3030 held × ≤ 2.4 × 128 KiB ≤ 910 MiB direct, under `-XX:MaxDirectMemorySize=4g` (A6); byte cap 1 GiB vs 3030 × 131.3 KB = 398 MB; client 4000 × 128 KiB = 512 MiB in flight under `-Xmx4g`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RpcExecutor.java:59` (constant 250), `:164-169` (soft from handlers, `queueHardLimit = max`), `:197-200` (FIFO capacity), `:450-471` (`resizeQueues`, WARN, `newQueueLimit = currentQueueLimit`), `BalancedQueueRpcExecutor.java:56-63`, `FastPathBalancedQueueRpcExecutor.java:66-74`, `SimpleRpcScheduler.java:70-71, 95-97, 149-162`, `RpcServer.java:321-325`, `RSRpcServices.java:1346-1351`, `NettyRpcServer.java:289-318` (allocator choice), `NettyRpcFrameDecoder.java:103` (retained slice), `CallRunner.java:63-70` — all as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install` | A1 (2026-12-08) | shared `~/.m2` must not receive case builds |
| R2 | Proxy stub instead of Mockito; histogram Total instead of `MemoryMXBean`; warm-up arm; H by reflection | A2 | Mockito retention (order 2), TLAB-granular heap reading (orders 16/26), first-baseline drift (order 7), inlined constant |
| R3 | Spell out every arm's step script; run U7 | A3 | U7 is the only variation of the constraint itself |
| R4 | Explicit unit bands with resolution | A4 | "≈ ±20 %" is not a frozen band |
| R5 | Unit reading → verdict mapping incl. missing data | A5 | protocol: every outcome has a row |
| R6 | Use the node's distribution; separate conf dirs; G1 set explicitly; direct-memory headroom | A6 | no build from a case copy; `bin/hbase` adds CMS when `HBASE_OPTS` is unset |
| R7 | `allocator=unpooled` + NMT Internal; histogram recorded only | A7 | pooled-heap carry-over and direct-arena frames (orders 43/45/47); RS-report text (order 44) |
| R8 | Exact boots/phases/hold timing; `update_config` on the RS | A8 | runnable without re-deriving |
| R9 | Cluster bands (exact counts, memory band and relations) and mapping | A9 | "≈ ±5 %/±20 %" and "≥" bounds replaced; side observations recorded only |
| R10 | Trim the run folder instead of deleting it | A10 | keep logs as evidence |
| R11 | (stage 3) B3f's byte bounds assumed one frame per held call on the heap; with Netty's cumulation buffer a held frame pins up to one power-of-two buffer (≈ 2 × frame, orders 42/43) | left for stage 3 | does not change the claim; the band in A9 allows it |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

The bands are applied only by these scripts; both were written before any instcheck reading existed and were not
changed after it. Known-answer inputs are in `harness/known-answer/` (built by `known_answer.py`); the end-to-end
inputs are the real pre-freeze instcheck outputs in `run1/pre-freeze/`.

| File | sha256 (first 16) | Known-answer inputs (expected → actual) |
|---|---|---|
| `analyze_unit.py` | `5c9ed3e9ea7d6ac5` | unit-pass → Confirmed - caps ✔; unit-refute (online 251 took effect, U7d stays 250) → Refuted ✔; unit-partial (heap 1.5 × payload) → Partial ✔; unit-marker (histogram Total missing → heapDelta NA; an echoed non-`O51-` line containing `O51-ARM`; a garbage `O51-STEPgarbage` line) → Not confirmed ✔; unit-missing (empty U7 output) → Not confirmed ✔; unit-notreached (all 1000 accepted) → Not confirmed ✔. **End to end:** real instcheck (shipped, S = 1 KiB) + real U7 instcheck (patched H = 500) → Confirmed - caps, 103 checks PASS (`run1/pre-freeze/unit-instcheck-analysis.txt`); every count, the WARN text as HBase writes it in the surefire output, queuedBytes and the histogram delta read by hand against `lines.txt`. |
| `analyze_cluster.py` | `edc479eed13f3d18` | cluster-pass → Confirmed - caps ✔; cluster-refute (C2b plateau 750) → Refuted ✔; cluster-control (C3 at 750) → Not confirmed ✔; cluster-invalid (20 active handlers) → Not confirmed ✔; cluster-partial (3.5 × frame per call) → Partial ✔; cluster-na (an all-NA JMX sample in the window) → Confirmed - caps ✔; cluster-bytecap → Not confirmed ✔; cluster-nowarn → Partial ✔; cluster-marker (MEM P all NA) → Not confirmed ✔. **End to end:** real instcheck IC (400 puts, refused online 1000, real 60-s hold) → Confirmed - caps, 19 checks PASS (`run1/pre-freeze/cluster-instcheck/analysis.txt`): plateau 300 read from the sampler, 330 ok / 70 "too many items queued" from the client, WARN text from the RS log, NMT Internal +85.3 / +85.5 MiB (2.07 × VB per held call) with the histogram Total +4.6 MiB (frames are direct, as A7 expects). |
| `known_answer.py` | `e93761a777267937` | builds the inputs above; `run1/pre-freeze/known-answer-results.txt`: 15 inputs, 0 mismatches |
| `jmxread.py` | `19311f400ea7083d` | instrument (copied from order 43); NA fields on a failed read are exercised by cluster-na |

Full hashes of every harness file at the freeze: `run1/pre-freeze/harness-sha256.txt`.

## 2. Environment

| Field | Run 1 | Run 2 |
|---|---|---|
| Date | 2026-12-08 (node shells MST; daemon logs UTC; pc63 EST). Freeze 18:58:29 MST; unit run 18:58:35–18:59:49 MST; cluster 18:59:49–19:17:24 MST | not done |
| Node (CloudLab name and type) | `pc72` (`node2` of `jason92-326665`), 40 cores, 125 GiB RAM, `/mydata` local disk; session node `pc63` | |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`; JDK 8 `jcmd`) | |
| Build tool | Apache Maven 3.6.3 (online), `-Dhadoop.profile=3.0` | |
| Local source copy | `copy-source.sh pc72:<run>/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at repository HEAD `30de2bb38`; cluster tier: copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7, Hadoop 3.4.3 client jars) | |
| Case-file commit / harness commit | case file as filed at `30de2bb38` (sha256 `4681def8…1e00`), frozen amended version sha256 `4885dff2d84776df6425bedaba50956d746d6a85b125e869a7547e5c26c5421f`; harness not committed by this session (hashes in `run1/pre-freeze/harness-sha256.txt`) | |
| JVMs | unit: surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge,PS MarkSweep`), maxHeap 2,051,014,656 B; RS: `-Xms2g -Xmx2g -XX:+UseG1GC -XX:MaxDirectMemorySize=4g -XX:NativeMemoryTracking=summary`, `hbase.netty.rpcserver.allocator=unpooled`; master/ZK 1g G1; client `-Xmx4g -XX:MaxDirectMemorySize=4g` | |
| Storage for node data | `/mydata` (local) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit-run1/` (unit/, cluster/out/{IC,K0,K1,K2,K3}/ with daemon logs, GC log, gzipped full histograms, NMT summaries; chain-*.out; 11 MB after trimming) | |

## 3. Runbook defects

None during run 1: every step ran as frozen (A1–A10). Before the freeze, the first `setup`/`instcheck` attempt stopped at
the script's own guard ("java running before start") because the unit `instcheck` Maven JVM was running at the same
time; nothing was started, and both were re-run one after the other (`chain-pre2.out`). Not a case-file defect.

## 4. Run 1

**Scope:** both tiers as frozen. Unit: arms W, U1–U6 on the shipped source (H = 250) and W, U7a–U7d on the copy patched
to H = 500. Cluster: boots K0–K3, phases C0, C1, C2, C2a, C2b, C3, C4a, C4b, C4c. **Command log:**
`DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous/run1/unit/unit-run-{run,u7}.log`,
`run1/cluster/cluster-run-boot-K{0,1,2,3}.log`, `run1/cluster/chain-run1-steps.txt`.

### 4.1 Readings

**Unit tier** (`run1/unit/main/lines.txt`, `run1/unit/u7/lines.txt`; surefire `Tests run: 1, Failures: 0, Errors: 0`
both times; frozen analysis `run1/unit/analyze-unit.txt`: 103 PASS, 0 FAIL, 0 MISSING). S = 131,072 B.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 default (ctor -1), flood 1000 | soft 100, capacity 250, accepted 100, queuedBytes 13,107,200, heapDelta 13,119,600 B (12.51 MiB) | `run1/unit/main/lines.txt` |
| U2-200: flood, online 200, flood | 100 + 100 → 200, soft 200, capacity 250, heapDelta 25.02 MiB | same |
| U2-250: flood, online 250, flood, online 1000, flood | 100 + 150 → 250; 1000 refused (soft stays 250, WARN "1000 … capacity 250"); +0; heapDelta 31.28 MiB | same; `run1/unit/main/warn-lines.txt` |
| U2-251: flood, online 251, flood | 100; 251 refused (soft stays **100**, WARN "251 … 250"); +0 → 100 | same |
| U2-1000: flood, online 1000, flood | 100; refused (soft 100, WARN); +0 → 100 | same |
| U3: ctor 50, flood, online 250, flood, online 251, flood | 50; 250 applied, +200 → 250; 251 refused (soft 250, WARN); +0; capacity 250 | same |
| U4 positive control: ctor 1000, flood 4000 | capacity **1000**, accepted 1000, queuedBytes 131,072,000, heapDelta 131,194,368 B (125.12 MiB) | same |
| U5: direct `offer` × 1000 on the default executor | 250 accepted with soft 100 (capacity binds), heapDelta 31.28 MiB | same |
| U6-250: 16 threads × 200, 20 repeats | queue length 250 in all 20 repeats | same (`O51-RACESUM`) |
| U6-100: same, soft 100 | queue length 100–104 (never > 250) | same |
| WARN lines (shipped) | exactly (1000,250), (251,250), (1000,250), (251,250) | `run1/unit/main/warn-lines.txt` |
| U7 (H = 500): U7a online 500 | 100 + 400 → **500**, capacity 500, heapDelta 62.56 MiB | `run1/unit/u7/lines.txt` |
| U7b online 501 | refused (soft 100, WARN "501 … capacity 500"), 100 | same |
| U7c ctor 50 → 500 → 501 | 50; +450 → 500; 501 refused (soft 500); +0 | same |
| U7d direct `offer` × 1000 | **500** with soft 100 | same |
| U7 patch / revert | `RpcExecutor.java:59` 250 → 500 (`run1/unit/u7-patch.diff`), H read by reflection 500; reverted, `git status` shows only the probe | `run1/unit/unit-run-u7.log` |

**Cluster tier** (frozen analysis `run1/cluster/analyze-cluster.txt`: 87 PASS, 0 FAIL, 0 MISSING). n = 4000 puts of 128 KiB
per phase, one connection; N = queued + 30 running; frame ≈ 131,212 B (`queueSize` / N). Plateau = max
`numCallsInGeneralQueue` over 40 1-s samples (39 in C4c) from FLOOD_START + 20 s to hold-off; min equal to max in every phase.

| Capacity value (soft / hard per queue) | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| unset (100 / 250) | C0 | plateau; client ok / "too many items queued"; dInt (per held call) | 300; 330 / 3670; +85.2 MiB (2.06 × VB) | `run1/cluster/K0/{samples,marks,mem}.txt`, `K0/qf-C0.out` |
| online 250 (250 / 250) | C1 | same; WARN | 750; 780 / 3220; +198.0 MiB (2.03 ×); no WARN, reload line +1 | `K0/…`, `K0/updates.txt` |
| online 1000 after 250 (refused) | C2 | same; WARN | 750; 780 / 3220; +195.0 MiB (2.00 ×); WARN "Requested soft limit 1000 exceeds queue hard limit/capacity 250" | `K0/…`, `K0/updates.txt`, `K0/rs-log-excerpt.txt` |
| online 251 from default (refused) | C2a | same | 300; 330 / 3670; +87.4 MiB (2.12 ×); WARN "251 … 250" | `run1/cluster/K1/…` |
| online 1000 from default (refused) | C2b | same | 300; 330 / 3670; +83.3 MiB (2.02 ×); WARN "1000 … 250" | `K1/…` |
| start 1000 (1000 / 1000), positive control | C3 | same | **3000**; 3030 / 970; **+760.9 MiB** (2.01 ×) | `run1/cluster/K2/…`, `K2/mem-C3.P/nmt-excerpt.txt` |
| start 50 (50 / 250) | C4a | same | 150; 180 / 3820; +48.1 MiB (2.14 ×) | `run1/cluster/K3/…` |
| online 250 | C4b | same | 750; 780 / 3220; +195.3 MiB (2.00 ×); no WARN | `K3/…` |
| online 251 (refused) | C4c | same | 750; 780 / 3220; +195.8 MiB (2.01 ×); WARN "251 … 250" | `K3/…` |
| every phase | all | validity | `numActiveGeneralHandler` 30; Instantiated `numCallQueues=3, maxQueueLength=100/100/1000/50, handlerCount=30`; `UnpooledByteBufAllocator`; byte-cap rejections 0, dropped/other 0; reload line +1 per update | `K*/rs-instantiated.txt`, `K*/rs-allocator.txt`, `K*/updates.txt`, `K*/qf-*.out` |
| relations | C2~C1, C2a~C0, C2b~C0, C4c~C4b | dInt difference | 3.0, 2.2, 1.9, 0.5 MiB (allowed 47.6, 25.0, 25.0, 47.1) | `run1/cluster/analyze-cluster.txt` |
| recorded only | all | histogram Total delta (heap) | +4.3 to +4.9 MiB (C3 +8.0 MiB): the 30 running puts' value copies (30 × 128 KiB = 3.75 MiB) plus call objects; frames are direct | `K*/mem.txt`, `K*/mem-*/histogram-excerpt.txt` |
| recorded only | all | `exceptions.callQueueTooBig` (cumulative per boot) | K0 10,110 = 3670 + 3220 + 3220 | `K0/samples.txt` |
| recorded only | every update | RS log | one `ERROR … Coprocessor service MultiRowMutationService already registered … in region hbase:meta` per `update_config`; the reload runs on a `default.FPBQ` handler | `K*/rs-log-excerpt.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: the executor was never started (no handler; every refusal came from `dispatch`/`offer`), `H` read
   as 250 and 500 in the two builds, surefire 1/0/0 both times [observed: `run1/unit/main/lines.txt`, `run1/unit/u7/lines.txt`,
   `run1/unit/main/org.apache.hadoop.hbase.ipc.TestCallQueueHardLimitBound.txt`]. Cluster: every boot had 3 general FIFO
   queues and 30 handlers with the expected start soft limit, the unpooled allocator, the warm-up OK, all 30 handlers
   held in every window, every update reloaded once, no byte-cap or other errors [observed:
   `run1/cluster/K*/rs-instantiated.txt`, `rs-allocator.txt`, `updates.txt`, `qf-*.out`, `cluster-run-boot-K*.log`].
   The limit was reached and passed in every arm/phase (rejections in every one). Valid.
2. **Readings.** Nothing unusual against the bands. Per held call, NMT Internal grew 2.00–2.14 × the value size, i.e.
   one 256 KiB cumulation buffer per held ~131 KB frame [observed: `analyze-cluster.txt`; inferred: Netty's merge
   cumulator allocates power-of-two buffers and a retained slice pins its buffer, `NettyRpcFrameDecoder.java:103`].
   The 16-thread race overshot soft 100 by up to 4 (never above 250) [observed: `run1/unit/main/lines.txt`].
3. **Matched row.** Unit (B2g): "U2/U3: online value ≤ H accepted, > H refused with WARN; plateau = min(online value, H)
   where accepted" — U2-200/250, U3 [observed]; "U5 plateau = 250 while soft = 100" [observed]; "U4 plateau 1000, bytes 125
   MiB" (125.12 MiB) [observed]; "U7 plateau moves to 500" (U7a/U7c/U7d 500, 501 refused) [observed] → the four
   confirming rows together. Cluster (B3g): "C1 reaches 750, C2/C2'/C4-251 stay at their previous plateau with the
   WARN, C3 reaches 3000" — C1 750; C2 750, C2a 300, C2b 300, C4c 750, each with its WARN; C3 3000 [observed:
   `analyze-cluster.txt`], and the held memory follows the count (85 → 198 → 761 MiB for 330 → 780 → 3030 held, ≈ 2.0 × VB
   per call) [observed].
4. **Excluded rows.** Unit: online 251/1000 taking effect — refused in all 4 cases, soft unchanged, +0 accepted
   [observed]; queue > capacity or capacity ≠ max(soft, H) — capacity 250/1000/500 as predicted, no queue above it
   [observed]; U1 plateau 250 — 100 [observed]; queuedBytes ≠ accepted × S or heap not proportional — exact and
   1.0002–1.0010 × Q × S [observed]; plateau never reached — every flood had refusals [observed]. Cluster: C2/C2' > 750
   (Refuted) — 750/300/300 [observed]; C3 ≤ 750 (Not confirmed) — 3000 [observed]; C0 ≈ 750 — 300 [observed];
   live bytes not following the count — dInt per held call 2.00–2.14 × VB in all nine phases [observed]; byte-cap
   rejections — 0 [observed]; active < 30 — 30 in every phase [observed].
5. **Observed vs. inferred.** Inferred: (a) the cluster plateau is per-queue 100/250/1000/50 × 3 — only the sum is
   observable (B3d); supported by the exact sums, the Instantiated lines and the unit tier's per-queue readings;
   (b) the direct memory is the held request frames (not other Internal use) — supported by B0 returning to
   30.6–31.0 MiB before every phase, the delta scaling with N, and `queueSize` = N × 131.2 KB.
6. **Deviations and gaps.** All deviations from the as-filed text are the pre-freeze amendments A1–A10 (instrument
   changes A2/A7 among them). Gaps: per-queue lengths and `currentQueueLimit` are not observable in the cluster; the
   unit tier holds a `byte[]` stand-in for frames (B2d); the cluster runs one RegionServer on the local FS (no HDFS),
   which does not affect the RPC queue path. The deadline/CoDel/pluggable queue types and the RW executor were not run.
7. **Core question.** Usage followed the constraint: held calls stop at max(soft, H) per queue for every online value
   (≤ H applied, > H refused with the WARN, the old soft limit kept, never clamped), the direct capacity is H (U5), and
   the plateau moved to 500 when the constant was rebuilt as 500 (U7) — parts 3–4. Held request memory followed the
   count (unit: Q × 128 KiB exactly; cluster: ≈ 2 × request per held call, 198 MiB at 3 × 250 vs 761 MiB at 3 × 1000),
   and the same workload exceeded 750 only when the hard limit itself was lifted at start (U4, C3). So the constant caps
   the online-raisable queue and the request memory it holds.

**Conclusion (one line):** unit — B2g confirming rows (U2/U3, U5, U4, U7) — confirmed; cluster — B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/cluster/K{0,1,2,3}/rs-instantiated.txt` (maxQueueLength 100/100/1000/50, numCallQueues=3, handlerCount=30), `rs-allocator.txt` (Unpooled), `updates.txt` (reload +1 each), the unit `-output.txt` header (`H=250`/`H=500`). |
| 2. Readings | yes | Re-read `K0/samples.txt` around C2 by hand (750 throughout the window, 0 after drain; values lag hold-off by ≤ 10 s as the JMX cache predicts), `K2/mem.txt` + `K2/mem-C3.*/nmt-excerpt.txt` (Internal 30,586 → 809,741 KB). |
| 3. Matched row | yes | Each part of B2g rows 1–4 and B3g row 1 is a frozen-band PASS in `run1/unit/analyze-unit.txt` / `run1/cluster/analyze-cluster.txt`, and the numbers agree with the raw lines. |
| 4. Excluded rows | yes | Every Refuted row (unit: online value > H taking effect, queue > capacity, capacity ≠ max; cluster: C2/C2' > 750) checked against the raw STEP lines, WARN lines and samples. |
| 5. Observed vs. inferred | yes | (a) per-queue split: the sum is exact and the Instantiated line fixes 3 queues; (b) memory = frames: B0 values 30,586–31,012 KB in `K*/mem.txt`, heap delta only 4–8 MiB. |
| 6. Deviations and gaps | yes | No deviation after the freeze; `run1/FREEZE.txt` precedes every reading (unit run started 18:58:35 MST, freeze 18:58:29 MST). |
| 7. Core question | yes | The logic of B1 (online > H refused; count and bytes stop at 250 × queues; rise only when the hard limit is raised) is answered by the parts above. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed, exact counts with frozen scripts and two independent tiers
that agree; no part of §5.1 is unsettled, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — the unit and cluster tiers are both Confirmed —
caps (estimate positive, effect caps).

**Claim tested** (B1): for a RegionServer call queue built with soft limit s ≤ 250, the queue never holds more than
max(s, 250) calls, and an online soft-limit change to any value > 250 is refused and leaves the old soft limit; so the
queued calls, and the request bytes they hold, stop at 250 × numCallQueues however high the online setting, and rise
above it only when the hard limit itself is raised (startup `max.callqueue.length` > 250, or a rebuilt constant).

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows U2/U3, U5, U4, U7) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); present anyway: U4 (1000 held, 125.12 MiB) and C3 (3000 queued
+ 30 running, +760.9 MiB direct) with the hard limit lifted at construction/start.

**Feedback filed:** section D of the case file written in `case-amended.md` (this session's output; the coordinator
files it and records the frozen sha256 in `_INDEX.md`); amendments A1–A10 (2026-12-08). Retry list: not needed (strong
class, no design-defect dependence).

