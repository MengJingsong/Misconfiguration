# hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous — stage-4 results, attempt 2  <!-- file: results/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md)
>
> **Attempt:** 2 (retry row 9; attempt 1 class **weak true positive** — [attempt-1 results](hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md)).
> Design: [`hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2-design.md`](hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2-design.md).
>
> **Status:** verdict filed (2026-12-08). Attempt-2 design written, audited and frozen 22:23:17 EST (epoch 1796786597) after the
> known-answer run and the end-to-end pre-freeze instcheck; amendment D-A1 (before the freeze); cluster tier run 1
> 20:23:24–21:03:13 MST (all 10 arms); frozen analysis applied; self-checked; no run 2. Unit tier carried from attempt 1.
> Clocks: session node `pc63` EST; node `pc82` MST = EST − 2 h; HBase/GC logs UTC = EST + 5 h; every reading carries epoch seconds.
>
> **Outcome class:** **true positive** — estimate `positive`; unit Confirmed — caps (carried from attempt 1), cluster
> **Confirmed — caps** under the frozen attempt-2 analysis (221 checks, 0 failed), including PC2 now read where HBase writes the
> byte-cap message (client `CallQueueTooBigException`: 601 of 601 PC refusals carry "is hbase.ipc.server.max.callqueue.size too
> small?"). Both tiers settle and agree.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" means each tier's predictions and conclusions table: for
> the cluster tier the attempt-2 design's B3f and B3g; for the unit tier attempt 1's B2f/B2g with amendment A3. The case
> file's feedback section is its section D; it is not edited in attempt 2.

| Field | Value |
|---|---|
| Node | `pc82` (CloudLab UMass, hostname `node1`), 40 cores, 125 GiB RAM, idle at start; session on `pc63`; node lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-hbase-s4 o42a2 …` (taken and released by the coordinator; checked by every `cluster-run.sh` call) |
| OS | Ubuntu 22.04.2 LTS, kernel `5.15.0-203-generic` |
| JDK | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`); RS `-Xmx2G -XX:MaxDirectMemorySize=2G -XX:+UseConcMarkSweepGC -Xms2g -XX:NativeMemoryTracking=summary` (`run-a2/cluster/<arm>/rs-cmdline.txt`) |
| Maven | Apache Maven 3.6.3 present, **not used** (no unit tier; the cluster harness compiles with `javac` against the distribution's `--internal-classpath`) |
| Repo HEAD | `e03ef9e62` at the start, `a6804e394` at filing (coordinator commits in between; nothing under this case changed); case file read as in the working tree (sha256 `eca3592e7da2afc8d4a7ffe51940f9cdf5a28fef86921982534da8882a3a90d2`, attempt 1's A1–A6 and section D; HEAD version `66aedde9…0017`) — not edited |
| Design frozen sha256 | **`494747ad2fb1b45e2433dd052742ad0218af911066a809398b606d674c74b45e`** (attempt-2-design.md, 2026-12-08 22:23:17 EST; read-only copy `hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/attempt-2-design.FROZEN.md`; harness hashes on both machines in `attempt-2/FREEZE.txt`) |
| Full raw logs | `pc82:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-attempt2/` — `cluster/out/<arm>/` (main arms: histograms, NMT, 1-s JMX samples, RS/master logs `rs.log.copy`, GC logs, client output), `cluster/out-ic/<arm>/` (pre-freeze instcheck), `cluster/cluster-run-*.log`, `*.nohup`, `harness/`. Trimmed after the run (distribution copy, data dir, pid dir removed): **19 MB**. Nothing left running. |

**Layout.** This file goes to `hbase/stage4-runtime-verification/jingsong/results/`. Raw excerpts:
`hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/` (`cluster/<arm>/`, `cluster/analyze-cluster-a2.txt`,
`cluster/cluster-run-*.log`, `prefreeze/`, `prefreeze-ic/<IC arm>/` + `prefreeze-ic/analyze-ic-a2.txt`, `FREEZE.txt`,
`attempt-2-design.FROZEN.md`). Harness: [`../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/`](../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/).
Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed after attempt 1 (working-tree sha256 `eca3592e…90d2`; last commit `6a530f087`); not amended in attempt 2. The tested design is the attempt-2 design, **frozen** sha256 `494747ad2fb1b45e2433dd052742ad0218af911066a809398b606d674c74b45e`, 2026-12-08 22:23:17 EST, after amendment D-A1 and the "Analysis scripts at freeze" table (design §5.4), before any main-arm reading. Before the freeze only these ran on `pc82`: `cluster-run.sh precheck` (distribution copy, gate jar, QFill compile, `QFill --selftest`), `setup` (table `cq`), and `icarms` (the eight small instcheck arms of design §5.3) (`attempt-2/prefreeze/`, `attempt-2/prefreeze-ic/`). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/`](../harness/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/): `cluster-run.sh`, `qtest/QFill.java`, `qtest/GatePutObserver.java` (= attempt 1), `jmxread.py` (= attempt 1), `analyze-a2.py` (the frozen analysis), `known-answer-a2.py` + `known-answer-a2.tar.gz` (33 inputs and outputs), `fetch-a2.sh`. Uncommitted at run time (hashes in `attempt-2/FREEZE.txt`). |
| **Tiers and values** | Cluster (B3) only, every arm re-run: pseudo-distributed HBase 2.6.7, one RegionServer (2 GiB heap, 2 GiB direct, CMS, NMT), one general handler held by a gate coprocessor, `allocator=unpooled`, byte cap 4 GiB; 800 × 1 MiB puts + a second burst of 200 per held arm at L ∈ {unset (= 10), 50, 300, 600}; race 8 × 100 at L = 300 and 50 (5 trials each); online 600 → 300 → 900 (fill B on a flushed baseline); positive control PC (L = 600, byte cap 200 MiB); NH (no hold); FIFO (L = 300). Unit (B2): carried from attempt 1. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 (D-A1, a known-answer case added; no band or step changed) |

### 1.1 Design audit (attempt-2 design)

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | Design B1/B3d: queued `CallRunner` count with a derivable byte size (one request frame each); RegionServer ΔM = live histogram Total + NMT Internal. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B3b: L ∈ {unset (= 10), 50, 300, 600}; online 600 → 300 → 900. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | ΔM per arm (B3d) beside `queueSize` and the counts; individual Netty buffer sizes are not observable (aggregate only), named in A6/B3d. |
| A. Core question | usage driven to the limit and past it | Met | N = 800 > L + 1 for every L, plus a second burst of 200 (B3c). |
| B. Logic | each step says what it establishes | Met | B3e timeline and B3g rows. |
| B. Logic | prediction stated in numbers or a clear relation | Met | B3f: exact counts, numeric ΔM bands with stated allowances, ratio band; PC2 an exact relation on the client text (C1). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B3g, including attempt 1's outcome (byte-cap text absent where looked for) and instrument failures (C2 NA windows, missing MEM). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | count = L_eff across L; disallow: server `exceptions.callQueueTooBig` and the client `CallQueueTooBigException` (count-cap text recorded per arm; byte-cap text in PC2). |
| B. Logic | alternative explanations and their controls | Met | PC, NH, FIFO, memstore flat (C7), CoDel drops 0, one connection in the main series, races; C3 removes fill A's memstore from ONLINE B. |
| C. Specific | a human can follow it from the intro and §9a | Met | Design §1–§2, B1, B3f, B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | `cluster-run.sh arms`; design §5.2 commands; source lines cited. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met | B3e timeline (t0 + 30/60/70/100/120), windows and minimum valid samples (C2), C3 flush step. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc82` distribution (built 19:35 MST the same day), JDK 8u514; precheck/setup/instcheck ran. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Design §5.2: largest hold ≈ 1.2 GiB direct < 2 GiB; 654 GB free; 125 GiB RAM; ≈ 40 min for the arms (actual 39.8 min). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ServerRpcConnection.java:581-591` (byte check; message sent to the client by `sendErrorResponseForCall`, not logged), `:656-666` (count-check message), `RpcExecutor.java:200-206` (instantiation line), `:449-471` (resizeQueues WARN), `HRegionServer.java:3949` (reload line), `NettyRpcFrameDecoder.java:103` (`readRetainedSlice`), `TableDescriptorBuilder.java:229` (128 MiB flush size, C3). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 (C1) | PC2 on the client exception text + `tooBig_bytecap` = `rejected_tooBig` | In the design before the freeze | Retry row 9; attempt-1 D2 |
| R2 (C2) | NA-tolerant windows with minima; MEM parse without crash; NH drain window | In the design before the freeze | Order-43 lesson; attempt-1 NA samples |
| R3 (C3) | ONLINE B on ΔM(B0B → PB) after a flush | In the design before the freeze | Attempt-1 ONLINE PB +44.5 MiB memstore |
| R4 (C4) | End-to-end pre-freeze instcheck over every band | Done before the freeze | Analysis-script freeze rule |
| R5 (D-A1) | Known-answer case for Java's `1.79…E9` epoch print | Added before the freeze | Seen on the node; parser already handled it |

**Analysis scripts at freeze** (design §5.4; known-answer inputs and outputs in `harness/…/attempt-2/known-answer-a2.tar.gz`,
results file `known-answer-a2/known-answer-a2-results.txt`, "KNOWN-ANSWER-A2 ALL OK (33 cases)"):

| File | sha256 | Known-answer inputs (expected → actual) |
|---|---|---|
| `analyze-a2.py` | `d937e22e33ec4ed63c560a0bec95af10ead158898b77fa69d2db6c6a78e60e18` | 33 hand-made inputs, each verdict branch: Confirmed — caps ×5 (`pass`, `online-B-memstore-from-A-but-C3-baseline`, `na-some-samples-L300-and-P-time`, `marker-lines`, `client-epoch-java-sci-notation`) → same; Partial ×13 (incl. `pc2-attempt1-defect-text-only-in-rs-log`, `pc2-firstTooBig-has-text-but-bytecap-count-short`, `pc2-bytecap-counts-but-no-firstTooBig-line`, `pc1-count-not-capped-by-bytes`, ratio, C4-low, client line, R50 60, online count/WARN, NH/FIFO/memstore controls) → same; Refuted ×4 (count over at L300, R300 over, fewer server rejections, R50 > 250) → same; Refuted for memory ×2 (L600 over band, growth after the burst) → same; Not confirmed ×9 (B0B missing, one reload, all-NA W1, all-NA race window, all-NA NH drain window, empty MEM field, missing arm, wrong instantiation, handler not held) → same. **End to end on the real pre-freeze instcheck** (8 IC arms, profile ic): expected Confirmed — caps → **Confirmed — caps**, 121 PASS / 0 FAIL (`attempt-2/prefreeze-ic/analyze-ic-a2.txt`); each band's source hand-checked (JMX samples, client QFILL lines incl. ICPC's `firstTooBig` "…is hbase.ipc.server.max.callqueue.size too small?" with `tooBig_bytecap` 71 = `rejected_tooBig` 71, RS log 0 lines with either cap's text, WARN/reload lines, `mem.txt`). |
| `known-answer-a2.py` | `0d569e36efe82acce85a06b8b87f8e755231a2d665e056239a61b8a6ca941e5d` | driver of the 33 cases (exact verdict-class match). Regression before the freeze: `analyze-a2.py` on attempt 1's real cluster excerpts passes 201 checks and fails only where attempt 1's format differs by design (ONLINE has no B0B / old mark names; no `tooBig_bytecap` field) (`attempt-2/prefreeze/analyze-a2-on-attempt1-data.txt`) |
| `qtest/QFill.java` (classifier) | `cfa68e6da7929a5f80803b314c70fc677f21718938677f68e7b354a6d7291b4a` | `QFill --selftest` 7 cases (incl. attempt 1's PC exception text → tooBig/bytecap) → `SELFTEST ALL OK` (`attempt-2/prefreeze/qfill-selftest.txt`) |
| `jmxread.py` | `d4b9fd9eb45cc0b93e30f20b84d30725d5605e3ee61ba7908f089bd9b92e6a6d` (= attempt 1) | instcheck: 0 NA in every IC window, exact counts |
| `cluster-run.sh` (timing) | `722c479fd4c861eac63369c8e4dcacda6b795c2c1ddfdb0a5c891f7afa0543e1` | instcheck marks on schedule: P at t0 + 60.0, burst t0 + 70.0, gate off t0 + 120.0, race gate off t0 + 42.0 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 (attempt 2) | Run 2 |
|---|---|---|
| Date | 2026-12-08, 21:46–23:10 EST (node: 19:46–21:10 MST); cluster arms 20:23:24–21:03:13 MST | not done |
| Node (CloudLab name and type) | `pc82` (hostname `node1`), 40 cores, 125 GiB RAM | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK 1.8.0_514; RS as in the header | |
| Ant (`ant -version`) | n/a (HBase; Maven 3.6.3 present, not used) | |
| Local source copy | none needed (no unit tier); a copy of the node's built `hbase-2.6.7` distribution in `$R/cluster/hbase` (removed at trim); nothing installed to `~/.m2` | |
| Case-file commit / harness commit | case file `6a530f087` + attempt-1 working-tree amendments (sha256 `eca3592e…90d2`); design frozen `494747ad…b45e`; harness uncommitted, hashes in `attempt-2/FREEZE.txt` | |
| Storage for node data | `/mydata` (local block store, 753 GiB, 9 % used) | |
| Full logs (path, outside the repo) | `pc82:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-offer-capacity-attempt2/` (19 MB after trim) | |

## 3. Runbook defects

None. Every step ran as written (precheck, setup, the eight instcheck arms, the ten main arms, the frozen analysis).

## 4. Run 1 (attempt 2)

**Scope:** cluster tier, arms L10 (key unset), L50, L300, L600; race R300, R50 (5 trials each); ONLINE (600 → 300 → 900); controls PC
(byte cap 200 MiB), NH (no hold), FIFO (L = 300). Unit tier not run (carried). **Command log:**
`hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous/attempt-2/cluster/cluster-run-arms.log` and
`cluster-run-arm-<ARM>.log`; frozen analysis output `attempt-2/cluster/analyze-cluster-a2.txt` (221 PASS, 0 FAIL, 0 NA samples
dropped in any window).

### 4.1 Readings

**Unit tier** — not run in attempt 2; attempt 1's readings and verdict carried (attempt-1 results §4.1, `run1/unit/analyze-unit.txt`:
Confirmed — caps).

**Cluster tier** — W1 = [t0 + 30, t0 + 65), W2 = [t0 + 80, gate off − 1); P / P2 = memory after the main fill and after the second
burst (all from `attempt-2/cluster/analyze-cluster-a2.txt` and each arm's files in `attempt-2/cluster/<arm>/`).

| Capacity value | Run | Observable (B3d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all arms | validity | instantiation, allocator, RS command line, warm-up, gate, drops, JMX samples | `Instantiated default.FPBQ.Codel with queueClass=class …AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=L_eff, handlerCount=1` (FIFO: `default.FPBQ.Fifo … LinkedBlockingQueue … 300`); `UnpooledByteBufAllocator`; `-Xmx2G -Xms2g … NMT=summary`; warm-ups 20/20 + 2/2; `numActiveGeneralHandler` = 1 in every held-window sample; drops 0; every window 100 % valid samples | `<arm>/rs-instantiated.txt`, `rs-allocator.txt`, `rs-cmdline.txt`, `qfill-warm*.out`, `samples.txt` |
| unset (= 10) | held | count / server tooBig (W1) / client (W1) | 10 (max 10); 789; `rejected_tooBig` 789, `pending` 11, `done_ok` 0, `other` 0 | `L10/samples.txt`, `L10/qfill-main.out` |
| unset (= 10) | held | `queueSize`; ΔM(B0 → P) | 11,535,854 B; 23.4 MiB (heap 1.3 + Internal 22.0) = 2.126 MiB per slot, band [−5.0, 56.2] | `L10/mem.txt` |
| 50 | held | count / server / client | 50; 749; 749 / 51 / 0 / 0 | `L50/` |
| 50 | held | `queueSize`; ΔM(P) | 53,484,414 B; 104.2 MiB (heap 2.1 + Internal 102.0) = 2.042 MiB per slot, band [35.0, 144.2] | `L50/mem.txt` |
| 300 | held | count / server / client | 300; 499; 499 / 301 / 0 / 0 | `L300/` |
| 300 | held | `queueSize`; ΔM(P) | 315,663,389 B; 603.8 MiB (heap 1.7 + Internal 602.0) = 2.006 MiB per slot, band [285.0, 694.2] | `L300/mem.txt` |
| 600 | held | count / server / client | 600; 199; 199 / 601 / 0 / 0 | `L600/` |
| 600 | held | `queueSize`; ΔM(P) | 630,278,189 B; 1204.2 MiB (heap 2.1 + Internal 1202.1) = 2.004 MiB per slot, band [585.0, 1354.2] | `L600/mem.txt` |
| 300 → 600 | held | ΔM(L600) / ΔM(L300) (band [1.7, 2.3]); fit (recorded) | 1.9944; ΔM = 2.0007 MiB × (L + 1) + 1.70 MiB, R² = 1.00000 | `analyze-cluster-a2.txt` |
| 10 / 50 / 300 / 600 | held, second burst of 200 | count (W2); server Δ (W2); burst client FINAL; ΔM(P2) − ΔM(P) | 10 / 50 / 300 / 600; 989 / 949 / 699 / 399; 200 of 200 refused, `other` 0; −0.04 / −0.71 / +0.02 / +0.05 MiB | `<arm>/samples.txt`, `qfill-burst2.out`, `mem.txt` |
| all held arms | held | `memStoreSize` (C7) | flat at its B0 value (2,120,130–2,120,174 B) | `samples.txt` |
| 300 | race (8 × 100), 5 trials | count; server Δ; 8 clients | 300 in every window sample, max 300, every trial; 499 each; `pending` 301, `rejected_tooBig` 499, `other` 0 each | `R300/samples.txt`, `R300/qfill-T*-p*.out` |
| 50 | race, 5 trials | count; server Δ; clients | 50 in every trial (max 50; no overshoot); 749; `pending` 51, `rejected_tooBig` 749 | `R50/` |
| 600 → 300 | ONLINE fill A | count; server cum.; client; ΔM(B0 → PA) | 300 (max 300); 499; 499 / 301 / 0 / 0; 603.8 MiB (Internal 602.0) | `ONLINE/samples.txt`, `qfill-A.out`, `mem.txt` |
| 300 → 900 | ONLINE fill B | count; server cum.; client; ΔM(B0B → PB) (C3) | 300 (max 300); 998; 499 / 301 / 0 / 0; 603.4 MiB (heap 1.3 + Internal 602.0); recorded ΔM(B0 → B0B) +3.0 MiB after the flush | `ONLINE/` |
| 600 → 300 → 900 | ONLINE | reloads; WARN | two "Reloading the configuration from disk." (03:50:33 and 03:52:12 UTC, both on `RpcServer.default.FPBQ.Codel.handler=0`); one WARN `Requested soft limit 900 exceeds queue hard limit/capacity 600. A region server restart is required…` and no other | `ONLINE/reload-lines.txt`, `ONLINE/warn-lines.txt` |
| 600, byte cap 200 MiB | PC | count; server; client; `queueSize`; ΔM | 198 (stable, max 198; band [195, 200]); 601; 601 / 199 / 0 / 0; 208,693,959 B; 399.6 MiB (Internal 398.0) = 2.008 MiB per slot, < ½ × 1204.2; second burst: 200 refused, count 198, ΔM −0.05 MiB | `PC/` |
| 600, byte cap 200 MiB | **PC2** (C1) | client `firstTooBig`; FINAL sub-counts; RS log (recorded) | `…CallQueueTooBigException: Call queue is full on pc82.cloudlab.umass.edu,16020,1796788483964, is hbase.ipc.server.max.callqueue.size too small?`; `rejected_tooBig` 601 = `tooBig_bytecap` 601, `tooBig_countcap` 0 (burst: 200 = 200 bytecap); RS log 0 lines (`bytecap-lines.txt` empty) | `PC/qfill-main.out`, `PC/qfill-burst2.out`, `PC/bytecap-lines.txt` |
| 600 (no hold) | NH | queue at rest (valid samples in [DRAIN − 3, DRAIN + 5)); NMT Internal(DRAIN) − Internal(B0) | 6 samples, all count 0 / `queueSize` 0; +4.0 MiB (band ≤ 64); client 800 ok / 0 refused (recorded) | `NH/samples.txt`, `NH/mem.txt`, `NH/qfill-main.out` |
| 300 | FIFO control | count; server; client; ΔM | 300; 499; 499 / 301; 597.7 MiB (heap −4.4 + Internal 602.1) = 1.986 MiB per slot; second burst refused, ΔM −0.28 MiB | `FIFO/` |
| all held arms | recorded only | client sub-counts; after release; DRAIN | every refusal in L10/L50/L300/L600/R*/ONLINE/FIFO carried "too many items queued" (`tooBig_countcap` = `rejected_tooBig`, `tooBig_bytecap` 0); client `done_ok` = L_eff + 1 after release; NMT Internal back to within 4 MiB of B0 at DRAIN; `numLifoModeSwitches` 120 at L600 DRAIN | `qfill-main.out`, `mem.txt`, `L600/jmx-points.txt` |

### 4.2 Conclusion and logic

1. **Validity** — valid. Every held arm reached its limit and went past it (800 + 200 requests against L ≤ 600) [observed:
   `attempt-2/cluster/analyze-cluster-a2.txt`, C1/C2/C6 rows]. Hold-fixed settings: one general handler held by the gate
   (`numActiveGeneralHandler` = 1 in every window sample), one call queue of class `AdaptiveLifoCoDelCallQueue` with
   `maxQueueLength` = L_eff, `UnpooledByteBufAllocator`, byte cap 4 GiB (200 MiB in PC), no CoDel drops, memstore flat, every JMX
   window complete (no NA) [observed: `<arm>/rs-instantiated.txt`, `rs-allocator.txt`, `rs-cmdline.txt`, `samples.txt`]. The
   design was frozen before any main-arm reading [observed: `attempt-2/FREEZE.txt` epoch 1796786597 < first arm mark
   1796786604 in `cluster-run-arms.log`].
2. **Readings** — nothing contradicts another. Unusual: (a) R50 never overshot L = 50 in 5 trials (as in attempt 1's cluster
   tier), so the soft-limit race overshoot is again evidenced only by the attempt-1 unit tier [observed: `R50/samples.txt`]; (b)
   FIFO's heap part is −4.4 MiB (B0 histogram larger than P) with NMT Internal as in L300 [observed: `FIFO/mem.txt`] — inside the
   −16 MiB allowance; (c) `update_config` is executed on the single general handler [observed: `ONLINE/reload-lines.txt`], which is
   why the design sends it with the gate off.
3. **Matched row** — design B3g row 1: "Every band of B3f met (counts = L_eff, rejections 799 − L_eff at server and client,
   `queueSize` and ΔM within bands ∝ L, ratio in [1.7, 2.3], flat after the second burst; races, online, controls)" — counts 10 /
   50 / 300 / 600, rejections 789 / 749 / 499 / 199 at server and client, ΔM 2.004–2.126 MiB per admitted slot, ratio 1.9944,
   ΔM(P2) − ΔM(P) within ±0.71 MiB while 200 more were refused, races exact, online 300 applied and 900 refused, PC1/PC2/PC3, NH,
   FIFO, C7 all met [observed: `analyze-cluster-a2.txt`, VERDICT line "Confirmed — caps (fails: none)"].
4. **Excluded rows** — "count > L_eff / > 300 in R300 / > 250 in R50 / > 600 online, or fewer server rejections" (**Refuted**):
   max over every window ≤ L_eff in every arm and trial; server Δ exactly N − 1 − L_eff. "ΔM above band or growing after the burst"
   (**Refuted for memory**): ΔM ≤ 2.126 MiB per slot (upper 2.2 + 32 MiB); growth ≤ +0.05 MiB. "ΔM below band / ratio off": ΔM ≥ 1.98
   MiB per slot, ratio 1.9944. "PC count not capped by bytes": 198. **"PC2 byte-cap text absent where read" (the row that sank
   attempt 1)**: the text is in the client's exception and on all 601 PC refusals. "ONLINE not applied / WARN missing": count 300
   in both fills, exactly one WARN, two reloads. "NH retains": +4.0 MiB. "FIFO differs": same counts, 1.986 MiB per slot. "memstore
   changes": flat. "invalid run" rows: all validity checks pass [all observed: `analyze-cluster-a2.txt`].
5. **Observed vs. inferred** — the verdict rests on observed counts, client texts and memory deltas. Inferred (not needed for the
   verdict): that the ≈ 2 MiB per slot is the retained power-of-two Netty cumulation buffer (consistent with A6's source count
   and `queueSize` ≈ 1 MiB per call); that HBase never logs either cap's message (source `ServerRpcConnection.java:581-591,
   656-666` plus 0 RS-log lines in every arm).
6. **Deviations and gaps** — none against the frozen design. The unit tier was not re-run (carried, design C6). No run 2.
7. **Core question** — Usage follows the constraint: the queue holds exactly L_eff requests at every value and every further
   request is refused by the count cap (parts 1, 3); queued-request memory is ≈ 2.0 MiB per admitted 1 MiB request, linear in
   L + 1 with R² = 1.0000 and ratio 1.994 between L = 600 and 300 (part 3). The cap bounds memory: it stays flat while 200 more
   requests are refused and returns to baseline after release; the byte-cap control binds first and names itself in the
   client's exception (parts 3, 4).

**Conclusion (one line):** design B3g row 1 — **confirmed** (cluster tier, frozen attempt-2 analysis, no failed check).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `L600/rs-instantiated.txt` (`maxQueueLength=600`), `FIFO/rs-instantiated.txt` (`Fifo … LinkedBlockingQueue … 300`), `L10/rs-instantiated.txt` (`maxQueueLength=10`), `L600/rs-cmdline.txt`, `L600/rs-allocator.txt` re-read; `analyze-cluster-a2.txt` validity rows all PASS, "NA dropped=0" everywhere; FREEZE epoch before the first arm. |
| 2. Readings | yes | `FIFO/mem.txt` heap part −4.4 MiB within allowance; R50 window values `[50.0]` in all trials; `ONLINE/reload-lines.txt` thread names. |
| 3. Matched row | yes | C1–C7, C5 ratio and fit re-read; the frozen script's output was re-computed on `pc63` from the fetched excerpts and is identical (`diff` empty). |
| 4. Excluded rows | yes | `max(all)` ≤ L_eff in every arm/trial; `PC/qfill-main.out` `firstTooBig` line and FINAL `tooBig_bytecap=601 rejected_tooBig=601` re-read; `PC/bytecap-lines.txt` empty (recorded only, as designed). |
| 5. Observed vs. inferred | yes | Inferred statements do not carry the verdict (the claim needs memory to follow the count, which is observed). |
| 6. Deviations and gaps | yes | No runbook defect; no amendment after the freeze; frozen output is the filed one (no second script). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B3g row 1: count = L → refusals → ΔM ∝ L + 1 → flat while refusing → controls; each observed. |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 is settled from run 1's evidence, nothing rests on an inferred statement, and the result
confirms the case (no refutation or bypass).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (attempt 2; attempt 1 weak true positive) — the unit tier
(carried) and the cluster tier both settle with Confirmed — caps; the attempt-1 defect is gone (PC2 now reads the byte-cap
message from the client's `CallQueueTooBigException`, where HBase sends it, and it held: 601/601).

**Claim tested:** `hbase.ipc.server.max.callqueue.length` caps the number of queued RPC calls (exactly L in the
`AdaptiveLifoCoDelCallQueue`, hard capacity max(L, 250) at line 188's `offer`), and so caps the RegionServer memory held by
queued requests: memory follows L and does not grow while further requests are refused. "Confirmed" below always means this
claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (attempt-1 B2g row 1; every A3 band met) — carried from attempt 1, not re-run | caps | attempt-1 run 1 + self-check | 2026-12-08 (attempt 1) |
| Cluster | **Confirmed — caps** (attempt-2 design B3g row 1; every frozen band met, 221 checks, 0 failed) | caps | attempt-2 run 1 + self-check | 2026-12-08 |

**Owner calls.** None from attempt 2 (no amendment after the freeze, no second script). The unit tier is carried from attempt 1,
as the retry row and the owner ruling state; attempt 1's owner call 2 (unit restart for its instrument defect D1, no reading
used) stays as filed there.

**Findings beyond the verdict** (confirm attempt 1's on a second node): each queued 1 MiB request pins ≈ 2.0 MiB of direct memory
(ΔM = 2.0007 MiB × (L + 1) + 1.7 MiB, R² = 1.0000), so queued-request memory is ≈ 2 × L × request size; the byte-cap and
count-cap refusals share one server metric (`exceptions.callQueueTooBig`) and HBase writes neither message to the RegionServer
log — only the client's `CallQueueTooBigException` says which cap fired ("is hbase.ipc.server.max.callqueue.size too small?" vs
"too many items queued ?"); an online raise above the hard capacity (900 > 600) is refused with one WARN and the old soft limit
stays, while a lower soft limit applies online; `update_config` runs on the general handler (a held handler would block it).

**Feedback filed:** none in the case file (attempt 2 does not edit it). For the coordinator: the retry list row 9 can be
closed `closed (2026-12-08) → true positive` with a pointer to this file; the attempt-1 results file gets only a pointer to
this attempt (redesign playbook §4).
