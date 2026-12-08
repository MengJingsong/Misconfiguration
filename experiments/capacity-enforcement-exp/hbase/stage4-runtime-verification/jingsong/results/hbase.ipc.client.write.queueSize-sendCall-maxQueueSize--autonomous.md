# hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous — stage-4 results  <!-- file: results/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md -->

> **Case:** [`hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 02:43:14 EST (07:43:14 UTC); unit run 1 02:43–02:46 EST;
> cluster run 1 02:47–02:56 EST (node clock 00:43–00:56 MST; HBase daemon logs and the client's log4j lines in UTC,
> 07:43–07:56); self-checked; no run 2
>
> **Outcome class:** **weak true negative** — estimate `negative`; unit **Confirmed — does not cap** (at Q = 16 the
> connection held 318–322 written, unanswered calls = 20× Q, 9.3 MiB, while 95 % of calls were rejected by the check;
> every DRAIN run's heap followed held calls at 16.8–17.8 KiB each, not Q), cluster **Not confirmed** (the frozen live-heap
> reading missed its band in 4 of 6 burst runs because it was read 500 ms after the forced GC while ~19,000 puts
> completed); classed from the unit tier alone (tier rule, 2026-12-07)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster), as amended by A5/A6 and A12/A13; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/`](../harness/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/);
raw excerpts are in [`hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `94111fb6e`, sha256 `3bbc2feec74bf06e0cb8277afc3fdb15b8e9afdee6dfcb8605e06edd25f5ddac`. After the audit's amendments A1–A13 (dated 2026-12-08, frozen 02:43:14 EST = 07:43:14 UTC, before any harness run or reading), whole-file sha256 **`20dea6e00c549f53e1a0ebfba4918cb7f75a88fd91876dbc13472e37e6bfc8d8`** (read-only copy: [`run1/case-amended.FROZEN.md`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/case-amended.FROZEN.md); freeze record with harness md5s: [`run1/FREEZE.txt`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/FREEZE.txt)). This hash goes in `_INDEX.md`. |
| **Harness** | [`../harness/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/`](../harness/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/): `TestWriteQueueCap.java` (unit, md5 `ff0dc282…`), `unit-run.sh`, `WqProbe.java` (cluster client, md5 `af26a9b2…`), `cluster-run.sh`, `log4j2-client.properties`, `amend.py` (inserted the amendments); written before the freeze (md5s in FREEZE.txt). `check-unit.py` and `check-cluster.py` were written after run 1's readings and implement only the frozen criteria (they print PASS/MISS per frozen item; `check-cluster.py` also prints the GC-log after-values as INFO, on which no band was frozen). Uncommitted at run time (the coordinator files them). Instrument check before the freeze: both compiled (`mvn -pl hbase-client test-compile` BUILD SUCCESS; `javac` of the probe against `hbase classpath`). |
| **Tiers and values** | Unit (B2 + A1–A6): Q ∈ {16, 1000 (default), 100000} × P ∈ {1, 64} (DRAIN), STALL at P = 64, CTRL (T = 64), KSCALE (K = 3,200), PRE Q ∈ {1000, 10,000,000}; K = 6,400 calls of S = 16 KiB; three repetitions after a discarded warm-up arm. Cluster (B3 + A7–A13): pseudo-distributed HBase 2.6.7 (ZooKeeper, master, one RegionServer with 4 handlers and a 3 GiB heap), client with `BlockingRpcClient` + writer thread, Q ∈ {16, 1000, 100000} in burst and stall (two repetitions each), control T = 64, pre Q ∈ {1000, 10^7}; K = 20,000 puts of 16 KiB from 50 issuing threads. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: client heap held by in-flight request payloads; the key counts `Call`s in the writer queue, each holding a 16 KiB cell (count with a derivable byte size). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b/B3b: 16, 1000 (default), 100000; plus 10^7 for the up-front array. |
| A. Core question | real resource measured, not only the counter (gap named) | Met (unit) / Partly → Met (cluster) | B2d(3): heap after full GC plus the exact `calls`/queue counts by reflection. B3d(1) used G1 post-young occupancy, which includes uncollected old-gen garbage; **amended** (A10) to a forced-GC LIVE reading. |
| A. Core question | usage driven to the limit and past it | Partly → Met | Unit: P = 64 makes the queue fill (B2c). Cluster: one issuing thread adds at most one call per monitor acquisition, so Q = 16 might never be reached; **amended** (A9) to 50 issuing threads. |
| A. Core question | positive control (negative estimate) | Met | B2h/B3h: `hbase.client.perserver.requests.threshold = 64`, a second knob that binds on the same path. |
| B. Logic | each step says what it establishes | Met | B2e/B3e steps and B2h/B3h controls each name what they establish. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f gave numbers, but several depend on monitor scheduling or RegionServer throughput (A ≥ 640 at Q = 16, `rejectQ ≈ 0` at P = 1, ±15 % equality across Q, ≥ 10,000 outstanding); **amended** (A5, A12) to exact source-fixed predictions (`finalCalls = A`, `finalCalls = 64` in CTRL, `maxQueueInRejectMsg = Q`, 2^24-slot array) and count bands with stated allowances. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g rows had no verdict names and "limit not reached" was not mapped; **amended** (A6, A13) with Confirmed / Refuted / Partial / Not confirmed per README "Verdict wording". |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: `rejectQ` with `callsToWrite.size()=Q` in the message (unit), distinct rejected call ids in the client log (cluster). For the negative claim the "ceiling" test is the refuted row (held heap ≈ Q × S). |
| B. Logic | alternative explanations and their controls | Met | CTRL (instrument sees a binding cap), KSCALE (ΔH tracks payload), PRE Q=1000 (baseline drift), fresh port/client per run, keys on the client only (cluster). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 and the B2g/B3g tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Reflection fields, stub, peer modes and probe output all named. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | The sampler's unsynchronized `ArrayDeque.size()` can return wrap-around values (**A2**); the warm-up and heap protocol were missing (**A3**, **A9**); the split policy for a 312 MiB single-region table was missing (**A7**). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met | B2a/B3a built with `mvn install` from the case copy, which the stage-4 rules forbid (shared `~/.m2`); **amended** (A1, A7) to test from a per-case copy and copy the node's built distribution. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 100 MiB of payload in a 3 GiB surefire heap; cluster 312.5 MiB of payload in a 2 GiB client heap, RegionServer 3 GiB, disk under `/mydata`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BlockingRpcConnection.java:145-158` (key, check, offer), `:176-196` (writer holds the monitor), `:241-246` (writer only with the flag), `:742` (`calls.put`), `:855` (`synchronized sendRequest`), `AbstractRpcClient.java:427-458` (counter check, `setException`), `RpcConnection.java:163` (no timeout task at 0), `ProtobufUtil.java:1290` (value wrapped, not copied), `KeyValue` constructor copies the value — all as cited. |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Test from a per-case copy, no `mvn install`; JDK 11 PRE not run | A1, 2026-12-08 (uncommitted; coordinator files) | runbook defect (shared `~/.m2`) |
| 2 | Sampler reads the queue size under the monitor; exact Q evidence from the rejection message | A2 | the unsynchronized read could fake `peakQueue > Q` |
| 3 | Warm-up arm, finalization + GC, retained-copy accounting, ±4 MiB allowance | A3 | lessons of orders 3 and 7; every retained copy counted |
| 4 | Procedure as run (one test method, seeded shuffle, PRE Q=1000 = baseline drift) | A4 | specificity |
| 5 | Exact predictions where the source fixes them; drop scheduling-dependent bands | A5, A12 | lesson of order 3 (band only what the claim needs) |
| 6 | Verdict names per conclusions row; "limit not reached" → Not confirmed | A6, A13 | README "Verdict wording" |
| 7 | Copy the built distribution; `DisabledRegionSplitPolicy`; log4j on the probe classpath | A7 | runbook defect; lessons of orders 1, 6 |
| 8 | 50 issuing threads in the cluster tier; warm-up arm of 500 puts | A9 | the limit must be reached (README group A); lesson of order 7 |
| 9 | LIVE forced-GC heap reading with a per-put band; rejection count by distinct call id; `/jmx` polled 1 s | A10 | G1 post-young occupancy is not live heap; lessons of orders 10–12 |
| 10 | Stage 3 should predict that the async client treats the write-queue rejection as a meta-clearing exception (see §4.2) | left for stage 3 | found in run 1 |

**Agreement criteria** — not filled (no run 2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 | not done |
| Node (CloudLab name and type) | `pc75` (`node3` of experiment `jason92-326665`, 40 cores, 125 GiB RAM); node lock held by the coordinator (`jingsong-hbase-s4 o14 …`), checked at the start of every script | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); surefire JVM `-Xmx3g -Xms1000m`, Parallel GC, compressed oops (ENV line); cluster client `-Xms2g -Xmx2g -XX:+UseG1GC`; daemons CMS, master 1 GiB, RegionServer 3 GiB, ZooKeeper 256 MiB | |
| Ant (`ant -version`) — here Maven | Maven 3.6.3, online, `-Dhadoop.profile=3.0` | |
| Local source copy | `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize-run1/src` from `systems/hbase/source/` (rel/2.6.7) at repository HEAD `94111fb6e`; distribution copied from the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7, Hadoop 3.4.3 jars) | |
| Case-file commit / harness commit | case file at `94111fb6e` + amendments A1–A13 (sha256 above); harness uncommitted (md5s in FREEZE.txt) | |
| Storage for node data | `/mydata` (local disk) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize-run1/` — `unit/` (surefire reports, `wq-readings.txt`), `cluster/` (probe outputs, GC logs, `/jmx` polls), `logs/` (run scripts, Maven, HBase daemon logs); trimmed to 18 MB (source copy, distribution copy and data dirs deleted) | |

## 3. Runbook defects

None during run 1: both tiers ran as amended. (The defects found by the audit were fixed before the freeze, A1 and A7.)
The cluster tier's LIVE reading is an **instrument defect found by the readings** (§4.2 part 2); it is not fixed here,
because a fix after a reading is an owner call (§8, owner call 1), and it goes to the retry list.

## 4. Run 1

**Scope:** unit tier (39 runs, three repetitions, plus a discarded warm-up arm) and cluster tier (15 runs). **Command logs:**
[`run1/unit-run.out`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/unit-run.out),
[`run1/unit-mvn.log`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/unit-mvn.log),
[`run1/cluster-run.out`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/cluster-run.out).
Readings: [`run1/unit-wq-readings.txt`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/unit-wq-readings.txt),
`run1/cluster/*.out` (`*.out.excerpt.txt` for the three large outputs), `run1/cluster/*.gc.log`, `run1/cluster/*.jmx.txt`.
Frozen-criteria checks: [`run1/unit-check.txt`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/unit-check.txt) (173 PASS, 0 MISS),
[`run1/cluster-check.txt`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/cluster-check.txt) (9 MISS).

### 4.1 Readings

**Unit tier** (surefire: Tests run 1, Failures 0, Errors 0, 143 s, [`run1/unit-surefire-summary.txt`](hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous/run1/unit-surefire-summary.txt)). Values per repetition r1 / r2 / r3; ΔH = heap after GC minus heap before the client; "KiB/held" = ΔH / held calls.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| DRAIN Q=16 P=64: `rejectQ`, `finalCalls` (= A), ΔH | 6,078 / 6,080 / 6,082 rejected; **322 / 320 / 318 held** (20× Q); `peakQueue` 16, every rejection message `size()=16`; ΔH **9.36 / 9.34 / 9.31 MiB** (Q × S = 0.25 MiB); band [−0.0, 10.6] MiB | `unit-wq-readings.txt` RESULT `scen=DRAIN Q=16 … P=64`; `unit-check.txt` |
| DRAIN Q=16 P=1 | 0 rejected; 6,400 held; ΔH 108.18 / 108.27 / 107.99 MiB (17.3 KiB/held) | same |
| DRAIN Q=1000 P=1 / P=64 | P=1: 0 rejected, 6,400 held, 107.5–108.3 MiB. P=64: **562 / 550 / 469 rejected** (message `size()=1000`), 5,838 / 5,850 / 5,931 held, 99.1 / 99.3 / 100.6 MiB (17.4 KiB/held) | same |
| DRAIN Q=100000 P=1 / P=64 | 0 rejected; 6,400 held; 105.3–111.4 MiB (16.8–17.8 KiB/held); `peakQueue` ≤ 1,472 | same |
| every DRAIN/CTRL/KSCALE: `finalCalls = A`, `other = 0`, `peakQueue ≤ Q`, count band | all hold (24 runs) | `unit-check.txt` |
| STALL Q=16 / 1000 / 100000 (P=64) at the measurement | every live producer BLOCKED on the `BlockingRpcConnection` monitor (36/36, 13/13, 2/2 at Q=16; 64/64 ×3 at Q=1000; 57/57, 64/64, 64/64 at Q=100000); writer `RUNNABLE` in `EPollArrayWrapper.epollWait` (socket write); 253 written calls in every run; queue 14 / 3 / 5 (Q=16), 48 / 752 / 752 (Q=1000), 2,812 / 941 / 1,089 (Q=100000); ΔH 8.9 / 8.5 / 9.0, 6.9 / 21.5 / 21.5, 55.2 / 25.1 / 27.5 MiB, all in their count bands | RESULT `scen=STALL`; `unit-check.txt` |
| CTRL (Q=1000, T=64) | `finalCalls` **64** ×3, `rejectT` 6,336 ×3; ΔH −2.01 / 5.18 / 3.99 MiB (≤ 10 % of DRAIN Q=1000 P=64) | RESULT `scen=CTRL` |
| KSCALE (K=3,200) | 3,021 / 3,113 / 3,010 held; ΔH 53.3 / 54.8 / 53.5 MiB; ΔH ratio to DRAIN Q=1000 P=64 0.538 / 0.552 / 0.532 against held-call ratio 0.518 / 0.532 / 0.508 | RESULT `scen=KSCALE` |
| PRE | `dequeCap` 1,024 and 16,777,216; ΔH(10^7) − ΔH(1000) = **64.00 / 66.84 / 64.00 MiB** | RESULT `scen=PRE` |

**Cluster tier** — one row per capacity value, scenario and observable. ΔH_live = LIVE `heapUsedAfterGC` − `BASELINE`
(frozen observable); "GC log" = after-value of the same forced full GC in the GC log − BASELINE (information, no band).

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| Q=16 | burst r1 / r2 | ok / fail; peakOutstanding; rejection events (measured rows / warm-up rows) | 20,000 / 0; **19,971 / 19,968**; **64 / 87** (+44 / 65 in the warm-up), none exhausted retries | `cluster/burst-Q16-r1.out.excerpt.txt`, `-r2…`; `cluster-check.txt` |
| Q=16 | burst r1 / r2 | ΔH_live (outstanding before→after); GC log | **382.6 / 381.7 MiB** (19,971→19,971; 19,968→19,968), in band [253, 488]; GC log 334.0 MiB = 17.1 KiB per outstanding put | same; `cluster/burst-Q16-r*.gc.log` |
| Q=1000 | burst r1 / r2 | ok / fail; peakOutstanding; rejections | 20,000 / 0; 19,308 / 19,403; 0 | `cluster/burst-Q1000-r*.out` |
| Q=1000 | burst r1 / r2 | ΔH_live; GC log | **493.5 / 496.8 MiB** (19,264→**0**; 19,392→**0**) — **above** band edges 471.5 / 474.5; GC log 331.3 / 334.2 MiB = 17.6 KiB/put | same |
| Q=100000 | burst r1 / r2 | ok / fail; peakOutstanding; rejections | 20,000 / 0; 19,053 / 19,265; 0 | `cluster/burst-Q100000-r*.out` |
| Q=100000 | burst r1 / r2 | ΔH_live; GC log | **485.1 / 492.8 MiB** (19,026→**0**; 19,246→**0**) — **above** band edges 465.9 / 471.1; GC log 327.8 / 330.8 MiB = 17.6 KiB/put | same |
| Q=1000, T=64 | control | peakOutstanding; ServerTooBusy fails; ΔH_live | 89 (≤ 114); fail **12,135**, ok 7,865 (frozen ≥ 19,000 — missed); ΔH_live −2.1 MiB | `cluster/control-Q1000-r1.out.excerpt.txt` |
| Q=16 | stall r1 / r2 | STALLSUM; writer; ΔH_live at t=10 s; after SIGCONT | **0 issuers alive / 0 BLOCKED** (all 20,000 puts issued within 0.27 s of SIGSTOP); writer **WAITING** in `CallSender.run` (queue empty); outstanding **20,000**, ΔH_live **335.0 / 335.0 MiB** (in band); 20,000 ok, 0 fail; 50 / 43 rejected measured calls, including meta `Scan` calls | `cluster/stall-Q16-r*.out.excerpt.txt` |
| Q=1000 | stall r1 / r2 | STALLSUM; writer; ΔH_live; after SIGCONT | 50/50 issuers BLOCKED on `BlockingRpcConnection`; writer RUNNABLE in `epollWait`; outstanding 707 / 858, ΔH_live 7.4 / 10.0 MiB (in band); 20,000 ok | `cluster/stall-Q1000-r*.out` |
| Q=100000 | stall r1 / r2 | same | 50/50 BLOCKED; writer RUNNABLE in `epollWait`; outstanding 653 / 665, ΔH_live 6.5 / 6.6 MiB (in band); 20,000 ok | `cluster/stall-Q100000-r*.out` |
| Q=1000 / 10^7 | pre | BASELINE; writer threads | 11.74 / 75.71 MiB, n_c = 1: **+63.97 MiB** (band 64 ± 20) | `cluster/pre-Q*.out` |
| all | — | RegionServer | same pid throughout, never left stopped, 0 abort/expiry lines; `/jmx` `queueSize` polled 1 s (context) | `cluster-run.out`, `cluster/*.jmx.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: the limit was reached — `rejectQ` 6,078–6,082 at Q = 16 P = 64 with `size()=16` in every message
   [observed: `unit-wq-readings.txt`]; the fixed settings (writer thread on, Q per run, T only in CTRL, write timeout
   15 s in STALL, rpcTimeout 0, fresh peer port and client per run, JDK 8, compressed oops, Parallel GC) are in the
   ENV line and the test source [observed: `unit-wq-readings.txt` ENV; harness `TestWriteQueueCap.java`]. Cluster: the
   limit was reached — 64 / 87 (burst) and 50 / 43 (stall) measured puts rejected at Q = 16 [observed: `cluster-check.txt`,
   `cluster/*Q16*.excerpt.txt`]; the client keys are in every probe's `ENV conf` line; the RegionServer kept its pid and was
   never left stopped [observed: `cluster-run.out`]. Both runs valid.
2. **Readings.** (a) **Cluster LIVE reading:** in the four burst runs at Q ≥ 1000 `outstandingAfter = 0`: the ~19,000
   puts completed between the forced GC and the heap read 500 ms later, so `heapUsedAfterGC` includes what their
   completion allocated; the GC log's after-value of the same full GC is 150–160 MiB lower and gives 17.6 KiB per
   outstanding put [observed: `cluster-check.txt` INFO lines, `cluster/burst-Q1000-r*.gc.log`]. At Q = 16 (outstanding
   unchanged during the GC) the two agree within 50 MiB and both are in band. (b) **Cluster stall at Q = 16:** the issuers
   were never blocked: all 20,000 puts were taken within 0.27 s and held while the writer idled [observed:
   `stall-Q16-r*.out.excerpt.txt`]. The source explains it: the write-queue `IOException` is not a "special" exception, so
   `ClientExceptionsUtil.isMetaClearingException` is true and `AsyncRegionLocatorHelper.updateCachedLocationOnError`
   drops the cached region location (ClientExceptionsUtil.java:53-69, AsyncRegionLocatorHelper.java:58-88); later puts
   wait for a meta lookup (itself rejected or stuck on the stopped server: `methodName=Scan` in the rejection messages)
   instead of reaching the connection monitor [inferred: source plus the observed WAITING writer and 0 live issuers].
   (c) **Control:** with ≤ 64 outstanding the RegionServer completed 7,865 puts, so only 12,135 failed, below the frozen
   ≥ 19,000 [observed: `control-Q1000-r1.out.excerpt.txt`]. (d) **Unit, rejection-heavy runs:** DRAIN Q = 16 P = 64 is at
   29.8–30.0 KiB per held call, i.e. ~3.8 MiB above 17 KiB × N; STALL Q = 16 and CTRL r2/r3 show similar 3–4.5 MiB
   excesses, CTRL r1 −3 MiB: within the frozen ±4 MiB allowance; not identified [observed: `unit-check.txt`].
   (e) The default Q = 1000 also rejects under a 64-thread burst (469–562 of 6,400 in DRAIN, 131–155 in STALL).
3. **Matched row.**
   - **Unit — B2g/A6 "Confirmed — does not cap"**: "in every repetition DRAIN Q=16 P=64 has `rejectQ > 0` and
     `finalCalls ≥ 160`" — 6,078–6,082 and 318–322; "CTRL holds" — `finalCalls` 64, ΔH ≤ 5.2 MiB against 99–101 MiB;
     "every DRAIN, CTRL and KSCALE run is inside its count band and meets its exact predictions" — 173 PASS, 0 MISS;
     "STALL shows every live producer BLOCKED with `queueAtMeasure < Q` at Q ≥ 1000" — yes (max 752 < 1000, 2,812 < 100000);
     "PRE inside its band" — 64.00–66.84 MiB [observed: `unit-check.txt`, `unit-wq-readings.txt`].
   - **Cluster — B3g/A13 "Not confirmed"**: "LIVE band missed in most burst runs (instrument)" — 4 of 6 burst runs above
     the band [observed: `cluster-check.txt`]. The other Not-confirmed causes do not apply: rejections occurred,
     backlog ≥ 19,000, the control moved (89 vs ≥ 19,053 outstanding).
4. **Excluded rows.**
   - Unit **Refuted — caps**: needs `finalCalls ≤ 2Q = 32` at Q = 16 — read 318–322; ΔH does not grow in proportion to Q
     (Q = 16 P = 1 108 MiB, Q = 100000 P = 1 108.6–111.4 MiB).
   - Unit **Not confirmed**: `rejectQ` > 0; CTRL = 64 and moved; KSCALE in ratio; `peakQueue ≤ Q`, `maxQueueInRejectMsg = Q`;
     `finalCalls` ≥ 10Q.
   - Unit **Partial**: no band or exact prediction missed; STALL producers BLOCKED, not rejected, at the stall.
   - Cluster **Confirmed**: needs the LIVE band in every burst run (4 misses), stall to hold (Q = 16 STALLSUM 0/0, writer
     WAITING) and the control prediction (12,135 fails < 19,000).
   - Cluster **Refuted — caps**: needs `peakOutstanding` ≤ 32 at Q = 16 — read 19,968–19,971 (and 20,000 held in stall);
     ΔH_live at Q = 16 is 382 MiB against Q × S = 0.25 MiB.
   - Cluster **Partial**: its triggers (stall band, control) are present, but the Not-confirmed trigger (LIVE band in most
     burst runs) is the more severe row and applies.
5. **Observed vs. inferred.** The unit verdict rests on observed counts and heap readings only. Inferred: (i) that the
   LIVE excess is post-GC allocation and not a missed retained copy — supported by the GC log's after-value of the same
   GC (17.6 KiB/put, the same as Q = 16's 17.1 KiB/put where nothing completed during the GC); (ii) the stall-Q=16 mechanism
   (region-location clearing) — from source plus the observed thread states.
6. **Deviations and gaps.** JDK 11 PRE not run (A1). The cluster rejection count comes from the client's WARN log
   (distinct call ids), so a rejection logged only at DEBUG would be missed; meta `Scan` rejections are included in "all
   ids" but not in the measured-row counts. The unit surefire output (6.8 MB, DEBUG logging from the test's log4j config)
   stays on the node. The probe directory (compiled class) was deleted in the trim; its source is in the harness.
7. **Core question.** Usage did **not** follow the constraint. Unit (steps B2b–B2e): at Q = 16 the check fired thousands of
   times, yet the single connection held 20× Q written-but-unanswered calls (9.3 MiB vs Q × S = 0.25 MiB), and every
   run's held heap followed held calls at ≈ 17 KiB each whatever Q (parts 1, 3); the T = 64 control capped held calls at
   exactly 64 with the same instrument (part 3); the only memory that follows the key is the up-front array, 64 MiB at
   Q = 10^7 (part 3). Cluster: held puts and live heap at Q = 16 were 19,968–20,000 puts and 335–383 MiB, as large as at
   Q = 100000, and under a stalled RegionServer a small Q held *more* (all 20,000 puts, 335 MiB) than Q ≥ 1000 (653–858
   puts, 6.5–10 MiB) because the rejection removes the monitor back-pressure (part 2b); but the tier's frozen heap
   instrument missed its band, so it does not settle (part 3).

**Conclusion (one line):** unit B2g/A6 "Confirmed — does not cap" — confirmed; cluster B3g/A13 "Not confirmed" (LIVE band
missed in 4 of 6 burst runs, instrument) — not confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit-wq-readings.txt` ENV and the three DRAIN Q=16 P=64 RESULT lines (`rejectQ=6078/6080/6082`, `maxQueueInRejectMsg=16`); `cluster-run.out` (RS pid 44754 before and after every run, `State: S`, "RS log abort/expiry lines: 0"); probe `ENV conf` lines in `burst-Q16-r1.out.excerpt.txt` and `control-Q1000-r1.out.excerpt.txt` (`perserver.requests.threshold=64` only in the control). |
| 2. Readings | yes | Re-read `burst-Q1000-r1.out` (`LIVE issued outstandingBefore=19264 heapUsedAfterGC=529747512 … outstandingAfter=0`) and `burst-Q1000-r1.gc.log` (`Full GC (System.gc()) 483M->343M`, then `343M->343M`); `stall-Q16-r1.out.excerpt.txt` (`ISSUED peakOutstanding=20000` at 3.051 s, `STALLSUM blockedOnBlockingRpcConnection=0 liveIssuers=0`, writer `WAITING`); `control-Q1000-r1.out.excerpt.txt` (`DONE ok=7865 fail=12135`). The source lines of part 2b re-read in the pinned clone. |
| 3. Matched row | yes | Unit: `unit-check.txt` 173 PASS / 0 MISS re-checked by hand for the CTRL (`finalCalls=64`) and PRE (64.102−0.098, 66.941−0.099, 64.094−0.098) lines. Cluster: `cluster-check.txt` 4 burst LIVE MISS lines, recomputed by hand for burst-Q100000-r1: (497.329 − 12.213) MiB = 485.1 > 19,026 × 24 KiB + 20 MiB = 465.9. |
| 4. Excluded rows | yes | Every Refuted row addressed with its reading (part 4); the cluster Partial/Not confirmed choice follows A13's wording ("LIVE band missed in most burst runs"). |
| 5. Observed vs. inferred | yes | The unit verdict uses no inferred statement. The two inferred statements only explain cluster readings; neither changes the cluster row (the frozen observable missed regardless of cause). |
| 6. Deviations and gaps | yes | None changes a matched row. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's "Retained heap follows the number of admitted in-flight requests × payload size, not Q × S" is what the unit DRAIN/CTRL/KSCALE rows show; the cluster tier points the same way but does not settle under the frozen instrument. |

### 5.2 Run 2?

**No** — 2026-12-08. The unit verdict rests on observed, exact counts (part 5) and matches every frozen item; the cluster
tier's Not confirmed comes from the instrument itself, which a run 2 with the same harness and frozen file would
reproduce. A new design is the way to settle the cluster tier: retry row (§8).

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **weak true negative** — unit Confirmed (effect does not cap) against a
negative estimate; the cluster tier is Not confirmed, so it does not settle and the class comes from the unit tier alone
(README "Weak classes", tier rule of 2026-12-07). Counted separately from TN.

**Claim tested:** "With `BlockingRpcClient` and the writer thread enabled, the client heap held by in-flight request payloads
does not follow `hbase.ipc.client.write.queueSize` = Q" (B1). "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — does not cap** (B2g/A6 Confirmed row) | does not cap | run 1 + self-check | 2026-12-08 |
| Cluster | **Not confirmed** (B3g/A13 "LIVE band missed in most burst runs (instrument)") | undetermined | run 1 + self-check | 2026-12-08 |

**Positive control:** unit CTRL `hbase.client.perserver.requests.threshold = 64` held exactly 64 calls (ΔH −2.0 to 5.2 MiB)
where DRAIN Q = 1000 held 5,838–5,931 (99–101 MiB) with the same workload and instrument; cluster control held ≤ 89
outstanding puts (ΔH_live −2.1 MiB) where burst held 19,053–19,971.

**Owner calls.**
1. **Cluster tier reading.** As frozen: **Not confirmed** — the LIVE `heapUsedAfterGC` was read 500 ms after the forced GC,
   when the ~19,000 outstanding puts had completed (`outstandingAfter = 0`), and 4 of 6 burst runs are 4–5 % above the band
   (485–497 MiB vs edges 466–475 MiB). Alternative: take the after-value of the same full GC from the GC log (328–334 MiB,
   17.6 KiB per outstanding put, every burst run in band); the tier would then still be **Partial — does not cap**, because
   the stall prediction at Q = 16 (issuers BLOCKED at the monitor) and the control's ≥ 19,000 ServerTooBusy fails
   (12,135 read) were missed. Either reading leaves the class at weak true negative and the effect at does not cap.

**Retry row (redesign-playbook entry rule):** yes — weak class and a verdict that hinged on a design defect (the LIVE
instrument). Attempt 2 should read live heap from the forced full GC itself (GC-log after-value, or `MemoryMXBean` right
after the GC with outstanding unchanged), predict the Q = 16 path through the region locator (the rejection clears the
cached location), and band the control on held puts/heap rather than its failure count.

**Findings beyond the verdict.**
- A write-queue rejection is a meta-clearing exception for the async client: the cached region location is dropped, the
  following puts wait for a meta lookup, and under a stalled RegionServer the client then holds every put (20,000 puts,
  335 MiB at Q = 16) instead of blocking its callers at the connection monitor (653–858 puts, 6.5–10 MiB at Q ≥ 1000).
  A small Q therefore raises, not lowers, the client's held heap in that case.
- The default Q = 1000 rejects under a 64-thread burst (7–9 % of calls in DRAIN, 2 % in STALL), with a plain retriable
  `IOException`.
- The key's only key-proportional memory is the up-front `ArrayDeque`: 64.0 MiB per connection at Q = 10^7 on JDK 8
  (unit 64.00–66.84 MiB, cluster +63.97 MiB with one writer thread).
- Per held call/put: 16.8–17.8 KiB in the unit tier (one 16,432 B KeyValue array plus objects), 17.1–17.7 KiB per
  outstanding async put in the cluster (GC log).

**Feedback filed:** the case file's section D (in `case-amended.md`, dated 2026-12-08) names this results file, the
verdicts and the class; amendments A1–A13 are in the case file next to the sections they change. Commit: by the coordinator.
