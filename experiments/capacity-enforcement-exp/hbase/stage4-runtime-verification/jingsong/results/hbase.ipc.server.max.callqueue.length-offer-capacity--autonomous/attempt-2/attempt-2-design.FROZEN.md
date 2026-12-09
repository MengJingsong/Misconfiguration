# hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous — attempt-2 design (stage 4-R)  <!-- file: results/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2-design.md -->

## 1. Header

| Field | Value |
|---|---|
| Case file | [`hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md) (as filed after attempt 1, with attempt 1's amendments A1–A6; not edited or amended in attempt 2) |
| Attempt | **2** (attempt 1: [results](hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md), class **weak true positive**) |
| Retry row | HBase retry list row 9 (`retry-list.md`). **Reason:** "The cluster tier is Partial only because frozen band PC2 (amendment A6) looked for the byte-cap message in the RegionServer log, where HBase never writes it; every claim band held." **What attempt 2 must change:** "Freeze PC2 on the client's CallQueueTooBigException text (QFILL firstTooBig line), as analyze-v2.py does, and rerun the PC arm and the analysis." **Owner ruling 2026-12-08 (Jingsong):** "re-run the affected tier(s) with the corrected design for a clean verdict" — the owner rejected accepting attempt 1's post-reading correction (`analyze-v2.py`) as the deciding evidence. |
| Tiers in attempt 2 | **Cluster (B3) only**, every arm re-run (L10, L50, L300, L600, R300, R50, ONLINE, PC, NH, FIFO) and the frozen analysis re-applied to the new readings. **Unit (B2): carried from attempt 1 unchanged — Confirmed — caps** (§2, C6). |
| Stage-3 estimate (quoted unchanged) | `positive`. "Calls in a CoDel call queue keep their whole request buffer (the Netty frame and the parsed request) until a handler runs them. The number of calls the queue can hold is capped: by `capacity` = max(L, 250) at line 188, and by the soft limit L at the dispatch check, where L is `hbase.ipc.server.max.callqueue.length`. So the server memory held by queued requests is at most about (queues × cap × request size) and grows with L." |
| Written | 2026-12-08 (EST), stage 4-R + stage 4 worker for attempt 2 (fresh session), node `pc82`. Clocks: session node `pc63` EST; node `pc82` MST = EST − 2 h; HBase/GC logs UTC = EST + 5 h; every reading carries Unix epoch seconds. |

## 2. What changes and why

Each change is tied to the doubt that sank attempt 1 or to a fragility its readings exposed. Claim, knob values, workload,
timeline and every numeric band of A6 are unchanged unless stated.

| # | Change | Why (attempt-1 evidence) |
|---|---|---|
| **C1** | **PC2 is frozen on the client's `CallQueueTooBigException` text, where HBase writes the byte-cap message.** The byte check at `ServerRpcConnection.java:581-591` answers with `sendErrorResponseForCall(..., "Call queue is full on <server>, is hbase.ipc.server.max.callqueue.size too small?", CALL_QUEUE_TOO_BIG_EXCEPTION)`; the count check at `:659-666` answers "Call queue is full on <server>, too many items queued ?". Neither is logged by the RegionServer. The client (`qtest.QFill`) now also sorts every tooBig failure by that text into `tooBig_bytecap` / `tooBig_countcap` (printed on every QFILL counter line). **PC2 passes when** the PC main fill's `QFILL firstTooBig=` line contains "is hbase.ipc.server.max.callqueue.size too small?" **and** its `QFILL FINAL` line has `tooBig_bytecap` = `rejected_tooBig` ≥ 1 (every PC rejection was the byte cap's). The RS-log grep (`bytecap-lines.txt`) is kept as a recorded-only file (expected empty). | Attempt-1 results §3 D2 and §4.1 PC rows: RS log 0 lines (`run1/cluster/PC/bytecap-lines.txt`), client `QFILL firstTooBig=… CallQueueTooBigException: Call queue is full on pc75…, is hbase.ipc.server.max.callqueue.size too small?` (`run1/cluster/PC/qfill-main.out`); §8 owner call 1, rejected by the owner as deciding evidence. Part (b) adds a count so the control does not rest on one line; it holds by source (q ≈ 198 < L = 600: the dispatch check never refuses in PC, so every PC refusal is the byte check's). |
| **C2** | **The analysis tolerates a failed JMX read instead of failing or crashing on it.** A 1-s sample with `NA` in a field a check needs is dropped from that check's window and counted; each window must keep a minimum of valid samples (W1 ≥ 20 of ≈ 35, W2 ≥ 20 of ≈ 39, held window ≥ 50 of ≈ 89, race window ≥ 8 of ≈ 16, online window ≥ 15 of ≈ 29, NH drain window ≥ 3 of ≈ 8), else the arm is **invalid** (Not confirmed). A MEM line with a missing or non-integer `histTotal`/`nmtInternalKB` is a missing reading (invalid), never a crash. NH "queue empty at rest" reads the valid 1-s samples in [DRAIN − 3 s, DRAIN + 5 s) (JMX gauges cached ≤ 10 s; DRAIN is 15 s after the client exits) instead of the single `jmx-points` line taken after the forced GC. | Base-brief rule (order 43 lost its frozen cluster analysis to one NA sample just after a forced GC). Attempt 1 had 1 NA sample in each of R50 and R300 (`run1/cluster/R50/samples.txt`, `R300/samples.txt`), outside every window by chance; attempt 1's script would have failed a window that held one. |
| **C3** | **ONLINE fill B is banded on ΔM(B0B → PB)**, where B0B is a fresh memory reading taken after fill A has drained, the 900 update has been sent, and `cq` has been flushed (`flush 'cq'`, gate off, then 10 s). Fill A stays on ΔM(B0 → PA). Bands unchanged (A6 online: observed count + 1, −16/+32 MiB). | Attempt-1 results §4.2 part 2(b): ONLINE PB carried +44.5 MiB of live heap `byte[]` over PA with NMT Internal identical — the memstore left by fill A's 301 released puts after two 128-MiB flushes (`run1/cluster/ONLINE/mem.txt`). That sat 46 MiB under the upper band by the accident of the flush boundary; a design should not depend on it. The flush removes the memstore from the baseline and the reading. |
| **C4** | **Pre-freeze instcheck exercises every band on real output, and the frozen analysis is run on it end to end.** Eight small arms (`IC20`, `IC40`, `ICR20`, `ICR260`, `ICONLINE`, `ICPC`, `ICNH`, `ICFIFO`; §5.3) run the real arm functions with the same timeline at smaller N, including count-cap and byte-cap rejections; `analyze-a2.py cluster <out-ic> ic` (same formulas, profile `ic`) is run on them and each band's input is checked by hand against where HBase writes it (results §1). The analysis script supports both profiles; profile `main` reproduces every A6 number. | Attempt 1's known-answer inputs were synthetic and placed the byte-cap message where HBase never writes it (base brief, "Analysis-script freeze"). |
| **C5** | **Node and harness bookkeeping.** Node `pc82` (attempt 1: `pc75`); run folder `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-attempt2/`; lock tag `o42a2`. Harness = attempt 1's cluster harness with only these diffs: `cluster-run.sh` (paths, lock tag, arm sizes as arguments, IC arms, C3 flush + B0B, `icarms` mode replacing the 5 × 1 KiB `instcheck`), `qtest/QFill.java` (C1 sub-counters, selftest cases), `analyze-a2.py` (C1–C4; replaces `analyze.py`'s cluster part), `known-answer-a2.py` (new). `GatePutObserver.java` and `jmxread.py` byte-identical to attempt 1. | Attempt-1 harness: `../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/`. |
| **C6** | **Unit tier (B2) not re-run; its attempt-1 verdict is carried: Confirmed — caps.** | The retry row's doubt and the owner ruling concern only the cluster tier's PC2 control; the unit tier settled with every A3 band met (attempt-1 results §4.1 unit rows, `run1/unit/analyze-unit.txt`), and the owner's ruling names "the affected tier(s)". Attempt 1's unit restart for instrument defect D1 (probe `clear()`; no reading used) stays as filed (attempt-1 owner call 2). |

Not changed (deliberately): the claim (B1), knob values, N = 800 / burst 200 / race 8 × 100 × 5 trials, the arm order, the
1-s JMX sampler, ΔM = histogram Total + NMT Internal committed, every A6 band and allowance, the verdict mapping.

## 3. Calibration from attempt 1

Earlier readings size and sanity-check; they decide nothing. No band below was moved to fit them.

| Attempt-1 reading (file under `hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/run1/cluster/`) | Value | Used for |
|---|---|---|
| ΔM(P) per admitted slot, L10 / L50 / L300 / L600 / PC / FIFO (`<arm>/mem.txt`) | 2.124 / 2.027 / 2.006 / 2.003 / 2.008 / 1.986 MiB; heap part ≤ 2.0 MiB | Confirms the A6 source count (one ≈ 2 MiB power-of-two cumulation buffer per queued 1 MiB frame) sits inside 1.0–2.2 MiB per slot + allowance; bands unchanged |
| ΔM(P2) − ΔM(P) | −0.28 … +0.07 MiB | Noise floor of C6 (band ±16 MiB unchanged) |
| `queueSize` per call (`L10/samples.txt`) | 1,048,714 B (11,535,854 / 11) | C3 band [a × 1,048,576, a × 1,049,600] unchanged |
| PC count (`PC/samples.txt`) | 198 | PC1 band [195, 200] (source: ⌊200 MiB / 1,048,714 B⌋ = 199 admitted incl. the running call) unchanged |
| ONLINE PB − PA heap (`ONLINE/mem.txt`) | +44.5 MiB `byte[]`, Internal equal | Motivates C3 |
| NA samples (`R50/samples.txt`, `R300/samples.txt`) | 1 each in ≈ 3,000 samples | Motivates C2; window minima leave room for ≥ 15 NA per held window |
| Arm duration (`cluster-run-arms.log`) | ≈ 3.5–4.5 min per arm, 40 min for the 10 arms | Run plan (§5) |
| Client start lag (`L300/marks.txt` vs `qfill-main.out`) | client t0 ≈ script mark + 2.6 s | W1 client lines are selected by epoch (as in attempt 1), not by `t=` |

## 4. The design (case-file format)

### B1. Claim under test (unchanged)

- With `hbase.ipc.server.callqueue.type=codel`, a CoDel call queue never holds more than `capacity` = max(L, 250) calls, and with a single dispatcher never more than L, where L = `hbase.ipc.server.max.callqueue.length`.
- Because every queued call keeps its request buffer, the server memory held by queued requests at saturation is proportional to the number of accepted calls: about L × S per queue for requests of S bytes (L ≥ 250, or L < 250 with a single dispatcher).
- Further calls are rejected with `CallQueueTooBigException`, and their memory is released.
- The claim is wrong if any of these is seen: more than capacity calls in a queue; queued-request memory that does not scale with L (for example the same at L = 300 and L = 600 while the byte cap is not binding); memory that keeps growing past L × S while rejections are being issued.

### B2. Unit tier — carried from attempt 1

Not run in attempt 2. Verdict carried unchanged: **Confirmed — caps** (attempt-1 B2g row 1; every A3 band met: direct queue
accepted exactly C = 250 / 300 / 600 of 800 and refused offer C + 1; scheduler queue exactly L = 50 / 250 / 300 / 600 with 799 − L
refused; heap 1.0001 MiB per held 1 MiB call; ratio 1.9967; race never above L for L ≥ 250). Reason: C6.

### B3. Cluster tier (attempt 2)

**B3a. Environment and build** (attempt-1 A4 with the C5 paths). Node `pc82`; `R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-attempt2`.
- No build: copy the node's rel/2.6.7 distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` to `$R/cluster/hbase` (`cluster-run.sh precheck`); nothing installed to `~/.m2`; Maven not used.
- Pseudo-distributed on the local FS: ZooKeeper, HMaster and one RegionServer started with `hbase-daemon.sh --config`; two conf dirs (`conf-master`: heap 1g, `hbase.master.handler.count=30`; `conf-rs`: `HBASE_HEAPSIZE=2G`, `HBASE_OFFHEAPSIZE=2G`, `HBASE_REGIONSERVER_OPTS=-Xms2g -XX:NativeMemoryTracking=summary` + GC log, `HBASE_OPTS` unset → CMS). RS properties: `hbase.ipc.server.callqueue.type=codel` (FIFO arm: `fifo`), `…codel.target.delay=3600000`, `hbase.regionserver.handler.count=1`, `hbase.ipc.server.max.callqueue.size=4294967296` (PC: 209715200), `hbase.netty.rpcserver.allocator=unpooled`, `test.gate.file=$R/cluster/hold`, `hbase.ipc.server.max.callqueue.length=L` (absent for L10). Every arm is a full restart on the same data dir; `start_all` refuses to start if any java process or port 2181/16000/16010/16020/16030 is busy.
- Gate: `qtest.GatePutObserver` (prePut 50-ms wait while the gate file exists), compiled against `hbase --internal-classpath classpath`, jar in `lib/`. Table `cq`, family `f`, `DisabledRegionSplitPolicy`, gate attached (`cluster-run.sh setup`).
- Client: `qtest.QFill` (one `AsyncConnection`, retries 0, RPC/operation timeouts 900 s, region location fetched first, N `AsyncTable.put`s of 1 MiB issued without waiting; QFILL counter line every 5 s during the hold, FINAL after all futures; `-Xmx4g -XX:MaxDirectMemorySize=4g`, race clients `-Xmx1g`). C1: each line also carries `tooBig_countcap` / `tooBig_bytecap`.

**B3b. Knobs** (unchanged). L ∈ {unset (= 1 handler × 10 = 10, capacity 250), 50, 300, 600}; race at L = 300 and 50; online
600 → 300 (applied) → 900 (refused: above hard capacity 600); PC: L = 600 with byte cap 200 MiB; NH: L = 600, no hold;
FIFO: L = 300 with `fifo`. S = 1,048,576 B.

**B3c. Workload** (unchanged). Held arm: gate on, `QFill 800 1048576` (first put held in the handler, up to L queued, the
rest refused), second burst `QFill 200 1048576` on a new connection at t0 + 70 (all refused). Race: 8 × `QFill 100 1048576`
started together, 5 trials per L. Online: two fills of 800. NH: 800 without the gate.

**B3d. Observables and instruments** (A5, with C1–C3).
- 1-s JMX sampler (`jmxread.py --loop 1`): `sub=IPC` `numCallsInGeneralQueue`, `queueSize`, `numActiveGeneralHandler`, `exceptions.callQueueTooBig`, `numGeneralCallsDropped`, `numLifoModeSwitches`, `numOpenConnections`; `sub=Server` `memStoreSize`, `regionCount`. A failed read prints `NA` (C2).
- Memory ΔM = Δ(`jcmd GC.class_histogram` Total, live, after two `jcmd GC.run`) + Δ(NMT `Internal` committed, `jcmd VM.native_memory summary`) of the RS between two `MEM` labels (`mem.txt`). Recorded only: VmRSS, NMT total, `[B`.
- Client: QFILL counter lines (`done_ok`, `rejected_tooBig`, `dropped`, `other`, `pending`, C1 `tooBig_countcap`, `tooBig_bytecap`) selected by epoch; `QFILL firstTooBig=` (the first tooBig exception's full text) and FINAL.
- RS log: instantiation line (validity), allocator line, `Reloading the configuration from disk.` and `Requested soft limit … exceeds queue hard limit/capacity …` (online), the byte-cap grep (recorded only, C1).

**B3e. Procedure** (A5 timelines; C3 in ONLINE). `cluster-run.sh arms` runs L10, L50, L300, L600, R300, R50, ONLINE, PC, NH, FIFO in this order, each:
boot (full restart, validity lines) → discarded sequential warm-up `QFill 20 1024` + `QFill 2 1048576` (gate off; all must succeed) → 15 s → sampler on.
- **Held arm** (L10, L50, L300, L600, PC, FIFO): MEM B0; gate on; `QFill 800` at t0; MEM P at t0 + 60; burst `QFill 200` at t0 + 70; MEM P2 at t0 + 100; gate off at t0 + 120; wait for both clients; MEM DRAIN 15 s later. Windows: W1 = [t0 + 30, t0 + 65), W2 = [t0 + 80, gate off − 1), held = [t0 + 30, gate off − 1).
- **Race** (R300, R50): MEM B0; 5 trials: gate on, 8 clients (`QFill 100`, 40-s hold) at t0, window [t0 + 25, gate off − 0.5), gate off at t0 + 42, wait, 10 s.
- **ONLINE**: boot at 600, MEM B0; set 300 + `update_config` (gate off), 15 s; fill A (gate on, `QFill 800`, MEM PA at t0 + 45, gate off at t0 + 60), drain; set 900 + `update_config`, 15 s; **C3:** `flush 'cq'` (gate off), 10 s, MEM B0B; fill B as fill A (MEM PB). Windows [t0 + 30, gate off − 1).
- **NH**: boot at 600, MEM B0, `QFill 800` without the gate, mark DRAIN 15 s after the client exits, MEM DRAIN.
- Stop (each arm): gate off, `hbase master stop --shutDownCluster`, wait for each JVM pid, stop ZooKeeper, check no java and no listener.

**B3f. Predictions** (A6 numbers; L_eff = L, 10 when unset; a = L_eff + 1 admitted; S = 1 MiB).

| Run | `numCallsInGeneralQueue` (W1, every valid sample; max over the hold) | server Δ`callQueueTooBig` from B0 (W1) | client lines in W1 | `queueSize` (W1) | ΔM(B0 → P) | after burst of 200 (W2) |
|---|---|---|---|---|---|---|
| L10 | 10 | 789 | `rejected_tooBig` 789, `pending` 11, `done_ok` 0, `other` 0 | [11 × 1,048,576, 11 × 1,049,600] B | [−5, 56.2] MiB | count 10; server Δ 989; burst FINAL 200 refused, `other` 0; ΔM(P2) − ΔM(P) ∈ [−16, +16] MiB |
| L50 | 50 | 749 | 749 / 51 / 0 / 0 | a = 51 | [35, 144.2] MiB | 50; 949; same |
| L300 | 300 | 499 | 499 / 301 / 0 / 0 | a = 301 | [285, 694.2] MiB | 300; 699; same |
| L600 | 600 | 199 | 199 / 601 / 0 / 0 | a = 601 | [585, 1354.2] MiB | 600; 399; same |
| L300 → L600 | | | | | ΔM(L600) / ΔM(L300) ∈ [1.7, 2.3] | |
| R300, each of 5 trials | 300 in every window sample, ≤ 300 over the trial | 499 | 8 clients' last pre-gate-off lines sum: `pending` 301, `rejected_tooBig` 499, `other` 0 | — | — | — |
| R50, each trial | stable q ∈ [50, 57], ≤ 57 | 799 − q | `pending` q + 1, `rejected_tooBig` 799 − q | — | — | — |
| ONLINE A (600 → 300) | 300, ≤ 300 | cumulative 499 | 499 / 301 / 0 / 0 | — | ΔM(B0 → PA) ∈ [(q+1) − 16, 2.2 (q+1) + 32] MiB, q observed | — |
| ONLINE B (→ 900 refused) | 300, ≤ 300 | cumulative 998 | 499 / 301 / 0 / 0 | — | **ΔM(B0B → PB)** (C3), same band | — |
| ONLINE validity / WARN | exactly 2 "Reloading the configuration from disk." lines; exactly 1 WARN "Requested soft limit 900 exceeds queue hard limit/capacity 600" and no other | | | | | |
| PC (L = 600, byte cap 200 MiB) | stable q ∈ [195, 200] (≈ 198), ≤ q | 799 − q | `pending` q + 1, `rejected_tooBig` 799 − q | a = q + 1 | band for q + 1, and < ½ ΔM(L600) | count q; 999 − q; 200 refused; ΔM flat |
| **PC2 (C1)** | the PC main client's `QFILL firstTooBig=` line contains "is hbase.ipc.server.max.callqueue.size too small?", and its FINAL `tooBig_bytecap` = `rejected_tooBig` ≥ 1 | | | | | |
| NH (L = 600, no hold) | valid samples in [DRAIN − 3, DRAIN + 5): count 0 and `queueSize` 0 | — | (recorded only) | — | NMT Internal(DRAIN) − Internal(B0) ≤ 64 MiB | — |
| FIFO (L = 300, `fifo`) | the L300 bands with `default.FPBQ.Fifo` / `LinkedBlockingQueue` | | | | | |

Allowances (A6, unchanged): ΔM −16 / +32 MiB (Netty reservoir ≤ 4 MiB, NMT Internal bookkeeping, metrics/JMX objects; the
RegionServer report's text dump of the one running 1 MiB put (order 44: ≈ 7.5 × the value, ≈ 8 MiB) is inside +32 MiB;
attempt 1's heap part was ≤ 2.0 MiB); `queueSize` +1,024 B per call (header and protobuf framing); counts exact (JMX gauges
refresh per 1-s read of a cached bean; exact values are read only from W1/W2, which start ≥ 30 s after the fill and ≥ 10 s after
the burst). C7 control: `memStoreSize` in every valid held-window sample equals the last valid value at B0.
Validity in every arm: RS log `Instantiated default.FPBQ.Codel with queueClass=class org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=L_eff, handlerCount=1` (FIFO: `…Fifo … LinkedBlockingQueue`), `UnpooledByteBufAllocator`, RS command line `-Xmx2G -Xms2g … NativeMemoryTracking=summary`, warm-up 20/20 and 2/2 ok, `numActiveGeneralHandler` = 1 in every valid held-window sample, `numGeneralCallsDropped` = 0, window minima of C2 met, B0 reference sample present.
Recorded only (no band): client FINAL `done_ok` / `dropped` after the gate opens, `tooBig_countcap` / `tooBig_bytecap` of every
arm except PC2's, NH client counts, `numLifoModeSwitches`, VmRSS, NMT total, `[B`, ΔM at DRAIN, ΔM(B0 → B0B), the RS-log
byte-cap grep, the fitted slope of ΔM against L + 1.

**B3g. Conclusions table** (every plausible outcome, including the one that sank attempt 1).

| Observation | Meaning | Verdict effect |
|---|---|---|
| Every band of B3f met (counts = L_eff, rejections 799 − L_eff at server and client, `queueSize` and ΔM within bands ∝ L, ratio in [1.7, 2.3], flat after the second burst; races, online, controls) | Claim supported: the queue length cap bounds queued-request memory | **Confirmed — caps** |
| `numCallsInGeneralQueue` > L_eff in a codel held arm (C1 or W2), > 300 in R300, > 250 in R50, > 600 online; or fewer server rejections than N − 1 − L_eff | Line 188 / the dispatch check does not enforce the cap | **Refuted** |
| R50 count in (57, 250] | Soft overshoot larger than the 8-dispatcher bound, capacity still holds | Partial |
| ΔM above its upper band, or ΔM(P2) − ΔM(P) > +16 MiB while the 200 are refused | Rejected requests (or something else) hold bytes: the count cap does not bound memory | **Refuted for memory** |
| ΔM below its lower band, or ratio outside [1.7, 2.3], or `queueSize` outside its band | Memory not in the measured category, or not following the count as predicted | Partial |
| PC: count reaches ≫ 200 / not stable in [195, 200], or ΔM(PC) ≥ ½ ΔM(L600) | The byte cap did not bind first: the control is invalid as a demonstration | Partial (control) |
| **PC2: the byte-cap text is absent from the client's `firstTooBig` line, or `tooBig_bytecap` ≠ `rejected_tooBig`** (the case that sank attempt 1 was this band reading the RS log, where the text never is) | The refusals in PC were not (all) the byte cap's: the control did not show what it should | Partial (control) |
| ONLINE: count ≠ 300 in A or B (≤ 600), WARN missing or extra | Online soft limit not applied or 900 not refused as the source says | Partial |
| ONLINE: not exactly two reload lines | An `update_config` was not applied: run invalid | Not confirmed |
| NH: queue not empty at rest, or Internal(DRAIN) − Internal(B0) > 64 MiB | Unqueued traffic leaves retention: the held-arm memory may not be the queue's | Partial (control) |
| FIFO misses an L300 band | The cap is not the shared executor limit | Partial (control) |
| `memStoreSize` changes during a hold | Puts got past the gate: memory reading contaminated | Partial (control) |
| `numActiveGeneralHandler` ≠ 1 in the held window, CoDel drops > 0, wrong instantiation/allocator/JVM flags, warm-up failed, too few valid JMX samples (C2), a missing marks/MEM reading | Set-up or instrument failure | **Not confirmed** (invalid run) |

**Verdict mapping** (A6, unchanged in order): any validity failure → Not confirmed; else any refute → Refuted; else any
memory-high → Refuted for memory; else any count / memory / control miss → Partial — caps (does not settle); else
Confirmed — caps. Every check of the PC, PC3, NH and FIFO controls counts as a control (Partial at worst), except validity.
**Outcome class** (README, tier rule of 2026-12-07; estimate `positive`): unit carried Confirmed — caps (settles); cluster
Confirmed — caps → **true positive**; cluster Partial or Not confirmed → **weak true positive**; cluster Refuted (either form)
→ **weak true positive (cluster disagrees)**.

## 5. Runnable as written

### 5.1 Harness (`harness-a2/`, final place `../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/`)

| File | Role |
|---|---|
| `cluster-run.sh` | precheck / setup / `icarms` (pre-freeze instcheck, §5.3) / `arm <NAME>` / `arms` (the 10 main arms) — runs on `pc82` from `$R/harness/` |
| `qtest/QFill.java`, `qtest/GatePutObserver.java` | client (C1 sub-counters; `--selftest` 7 cases) and gate (byte-identical to attempt 1) |
| `jmxread.py` | 1-s JMX sampler (byte-identical to attempt 1) |
| `analyze-a2.py` | the frozen analysis: `analyze-a2.py cluster <out> main` (the run) or `… ic` (the instcheck) |
| `known-answer-a2.py` + `known-answer-a2/` (kept as `known-answer-a2.tar.gz`) | hand-made known-answer inputs, one per verdict branch (33 cases) |
| `fetch-a2.sh` | copies small readings from the node to `run-a2/` (not an instrument) |

### 5.2 Commands and arithmetic

```
# on pc82, after the freeze (lock line must start 'jingsong-hbase-s4 o42a2 ')
R=/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-attempt2
setsid nohup bash $R/harness/cluster-run.sh arms > $R/arms.nohup 2>&1 < /dev/null &
# then, on the out dir:
python3 -I $R/harness/analyze-a2.py cluster $R/cluster/out main > $R/cluster/analyze-cluster-a2.txt
```
Arithmetic (as attempt 1, D-row of its audit): largest hold 601 × ≈ 2 MiB ≈ 1.2 GiB direct < 2 GiB `MaxDirectMemorySize`, < 4 GiB
byte cap; RS heap 2 GiB; ≈ 0.8 GiB written per arm after release (`DisabledRegionSplitPolicy`, one region); ≈ 4 min per arm,
≈ 45 min for the 10 arms; < 15 GB disk on `/mydata` (654 GB free); node `pc82`: 40 cores, 125 GiB RAM, idle.

### 5.3 Pre-freeze instcheck (C4) — `cluster-run.sh icarms`, output `$R/cluster/out-ic/`

Same arm functions and timeline as §B3e, smaller sizes; profile `ic` of `analyze-a2.py` applies the same formulas.
Values not in the main set; these readings check instruments and the analysis only and decide nothing.

| IC arm | Mirrors | Parameters | Expected by source |
|---|---|---|---|
| IC20, IC40 | held arms + C5 ratio | L = 20 / 40, N = 80, burst 20 | count 20 / 40; server 59 / 39 (+20 after the burst); client `pending` 21 / 41; ΔM ≈ 2 MiB × a |
| ICR20 | R50 | L = 20, 1 trial, 8 × 10 | count ∈ [20, 27]; server 79 − q |
| ICR260 | R300 | L = 260 (≥ 250: capacity = L), 1 trial, 8 × 40 | count exactly 260; server 59 |
| ICONLINE | ONLINE | start 40 (capacity 250) → 20 → 300 (> 250, refused), N = 80, C3 flush + B0B | count 20 in A and B; server 59 / 118; one WARN "Requested soft limit 300 exceeds queue hard limit/capacity 250" |
| ICPC | PC + PC2 | L = 600, byte cap 10 MiB, N = 80, burst 20 | q ≈ 8 (⌊10,485,760 / 1,048,714⌋ = 9 admitted), band [5, 10]; client byte-cap text, `tooBig_bytecap` = `rejected_tooBig` |
| ICNH | NH | L = 600, N = 80, no gate | queue empty at DRAIN; Internal back to baseline |
| ICFIFO | FIFO | L = 20 `fifo`, N = 80, burst 20 | as IC20 with `default.FPBQ.Fifo` |

### 5.4 Analysis scripts at freeze

Hashes are of the files in `harness-a2/` on `pc63`, identical on `pc82` (`$R/harness/`, checked with `sha256sum` on both).

| File | sha256 | Known-answer / end-to-end inputs → expected / actual |
|---|---|---|
| `analyze-a2.py` | `d937e22e33ec4ed63c560a0bec95af10ead158898b77fa69d2db6c6a78e60e18` | **Known-answer** (`known-answer-a2.py`, profile main, 33 hand-made inputs; `known-answer-a2/known-answer-a2-results.txt`, "KNOWN-ANSWER-A2 ALL OK (33 cases)"): `pass`, `online-B-memstore-from-A-but-C3-baseline`, `na-some-samples-L300-and-P-time` (5 + 3 NA samples incl. the one during MEM P, NH `jmx-points` DRAIN line NA), `marker-lines`, `client-epoch-java-sci-notation` → Confirmed — caps (all 5 as expected); `pc2-attempt1-defect-text-only-in-rs-log` (the attempt-1 situation: text in the RS-log file only), `pc2-firstTooBig-has-text-but-bytecap-count-short`, `pc2-bytecap-counts-but-no-firstTooBig-line`, `pc1-count-not-capped-by-bytes`, `partial-ratio-low`, `partial-C4-low-L50`, `partial-client-line-wrong-L50`, `partial-race-R50-60`, `online-900-applied-count-600`, `online-warn-missing`, `control-nh-retains`, `control-fifo-count-miss`, `control-memstore-grows-L300` → Partial (13 as expected); `refute-count-over-L300`, `refute-race-R300-over`, `refute-fewer-server-rejections-L50`, `refute-race-R50-over-250` → Refuted (4); `memhigh-L600`, `memhigh-grows-after-burst2-L300` → Refuted for memory (2); `online-B0B-missing`, `online-reload-once`, `na-all-W1-L50`, `na-all-race-window-R300-T2`, `na-NH-drain-window`, `mem-field-empty-L600-P`, `missing-arm-FIFO`, `invalid-config-L300-maxQueueLength`, `invalid-handler-not-held-L50` → Not confirmed (9). **End to end on the real pre-freeze instcheck** (`cluster-run.sh icarms`, 2026-12-08 19:56–20:21 MST, `run-a2/prefreeze-ic/`; profile ic): every arm and band exercised, incl. count-cap rejections (IC20/IC40/ICR*/ICONLINE/ICFIFO, client `tooBig_countcap` = `rejected_tooBig`), byte-cap rejections (ICPC: client `firstTooBig` "…Call queue is full on pc82…, is hbase.ipc.server.max.callqueue.size too small?", `tooBig_bytecap` 71 = `rejected_tooBig` 71; RS log 0 lines with either text), the C3 flush + B0B (ΔM(B0 → B0B) −1.3 MiB), the soft-limit WARN and two reloads, NH drain window → expected Confirmed — caps / actual **Confirmed — caps** (121 PASS, 0 FAIL, `run-a2/prefreeze-ic/analyze-ic-a2.txt`; the same output re-computed on `pc63` from the fetched excerpts). Hand check of each band's source: counts, `queueSize`, server rejections, active handler, drops, memstore ← RS JMX 1-s samples (`samples.txt`); client counters and the byte-cap text ← the client's QFILL lines (`qfill-*.out`, where HBase delivers the message); WARN / reload ← RS log; ΔM ← `jcmd` (`mem.txt`); all as the script reads them. |
| `known-answer-a2.py` | `0d569e36efe82acce85a06b8b87f8e755231a2d665e056239a61b8a6ca941e5d` | the driver of the 33 cases above (exact verdict-class match) |
| `qtest/QFill.java` (classifier) | `cfa68e6da7929a5f80803b314c70fc677f21718938677f68e7b354a6d7291b4a` | `QFill --selftest` 7 cases (tooBig/unknown, tooBig/countcap, tooBig/bytecap via `RemoteWithExtrasException`, dropped, 2 other, the attempt-1 PC exception text → tooBig/bytecap) → `SELFTEST ALL OK` on `pc82` (`run-a2/prefreeze/qfill-selftest.txt`); end to end: ICPC 71/71 bytecap, IC20 59/59 countcap |
| `jmxread.py` | `d4b9fd9eb45cc0b93e30f20b84d30725d5605e3ee61ba7908f089bd9b92e6a6d` (= attempt 1) | instcheck samples: 0 NA in every IC window; `numActiveGeneralHandler` 1, counts exact |
| `cluster-run.sh` (collection timing) | `722c479fd4c861eac63369c8e4dcacda6b795c2c1ddfdb0a5c891f7afa0543e1` | instcheck marks against the frozen schedule: P at t0 + 60.0…63.2, burst at t0 + 70.0, P2 at t0 + 100.0…103.1, gate off at t0 + 120.0; race gate off at t0 + 42.0; client lines lag the script mark by ≈ 2.8 s and are selected by epoch |
| `qtest/GatePutObserver.java` | `dde20cd0a17585a8a8ca0ea3c5daf3cb6b9dd1d2e2068195ce97ad0328735cbf` (= attempt 1) | gate held the handler in every IC window |

### 5.5 Amendments before the freeze

- **D-A1 (2026-12-08 ≈ 22:00 EST, before the freeze, before any attempt-2 main-arm reading).** §5.1: the known-answer set grew
  from 32 to 33 cases (`client-epoch-java-sci-notation`), added after seeing on the node that QFill prints epochs as
  `1.796785009774E9` (Java `Double.toString`; attempt 1's lines had the same form). No script, band or step changed.
- Observation from the instcheck, no change needed: `update_config` is executed on the general handler
  (`RpcServer.default.FPBQ.Codel.handler=0` printed "Reloading the configuration from disk."), which confirms why the online
  updates are sent with the gate off (A5).
