# hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 2026-12-08 19:15:48 EST (00:15:48 UTC); unit run 1
> 00:15:53–00:24:02 UTC; cluster run 1 00:24:02–00:41:55 UTC (node clock 17:24–17:41 MST); supplementary unit probe after
> the readings 00:41:57–00:49:44 UTC (recorded only); self-checked; no run 2
>
> **Outcome class:** **undetermined** — estimate `positive`; unit **Not confirmed** (admitted = L and length rejections exact in all
> reps, but the frozen heap instrument saw ≈ 0 MiB in every arm, the uncapped C1 included: the request frames sat in Netty's
> pooled direct arena), which does not settle the effect under the tier rule; cluster **Not confirmed** (held = L exactly
> at 16 / 80 / 320, Δ`[B` 40 / 168 / 648 MiB vs 1288 MiB uncapped, every band met, but the frozen analysis read a client
> line printed after gate-off and reported an overshoot, which the self-check rejects). Both post-reading analyses read
> Confirmed — caps (owner calls)
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and
> A5 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10.
> One results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/).
- Raw excerpts: `hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/run1/` (`unit/`, `cluster/`, `prefreeze/`, `FREEZE.txt`, `case-amended.FROZEN.md`, `known-answer-results.txt`, `copy-source.log`; after the readings: `unit-supp/`, `known-answer-v2-results.txt`, `known-answer-supp-results.txt`, `frozen-analyze-on-ka-v2-pass.txt`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Full raw logs: on `pc99` in `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1/` (`unit/`, `cluster/out/<arm>/`, `cluster/cluster-run-*.log`), trimmed after the run (§2).

**Clocks.** Session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; every
reading carries Unix epoch seconds.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `30de2bb38` (last changed in `6a530f087`, 2026-12-07); sha256 as filed `4d2cacec0cee18865382d5e5799f28811e9384d8e7ada2545cbd5e3e595f50da` (`case-as-filed.md`). **Frozen** after the audit's amendments A1–A6: sha256 **`88b8a834a17358450943bc8e374abb97e560b39f65afddb8b31a7190e9b95bcb`**, 2026-12-08 19:15:48 EST (epoch 1796775348), before any reading (`run1/case-amended.FROZEN.md`; harness sha256 in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the unit test-compile, a unit instrument check (one arm at L = 1000 with 2 echoes, below every L) and the cluster `precheck`, `setup` (table creation) and `instcheck` (3 gated 1 MiB puts at L = 16, below the 8 handlers) (`run1/prefreeze/`), and `analyze.py` on hand-made known-answer inputs (`run1/known-answer-results.txt`, KA ALL OK). Section D was added after the verdict, so the final case file's hash differs (sections A–C identical to the frozen copy). |
| **Harness** | [`../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/): `TestFifoCallQueueLengthMemory.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.ipc`, one ordered `@Test`), `unit-run.sh`, `cluster-run.sh` (precheck / setup / instcheck / arm / arms; adapted from order 44), `o45/GateObserver.java` (gate + bypass coprocessor), `o45/Flood.java` (async burst client; `--selftest` classifier), `jmxread.py` (copied from order 44), `analyze.py` (the frozen bands), `known-answer.py` (+ `known-answer/` inputs), `amend.py` (reproduces the frozen file from the file as filed), `fetch.sh` (copies excerpts after the run). Uncommitted at run time (sha256 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): in-JVM `NettyRpcServer` (`hbase.netty.rpcserver.allocator=heap`) + `FifoRpcScheduler(conf, 2)` + in-JVM `NettyRpcClient`; two 20 s pauses hold both handlers, then 150 async 1 MiB echoes; L ∈ {4, default (key unset = 2 × 10 = 20), 100}, C1 L = 100000 (cap not binding), C2 L = 100000 + byte cap 32 MiB (positive control), Z L = 0 (start-up); three reps. Cluster (B3): pseudo-distributed HBase 2.6.7, one RegionServer (`FifoRpcSchedulerFactory`, 8 handlers, default `NettyRpcServer` with `allocator=heap`, `-Xms6g -Xmx6g` Parallel GC), handlers held by a gate coprocessor; 640 × 1 MiB async puts per arm at L = 16 (A), default 8 × 10 = 80 (D), 320 (B); controls C1 (L = 100000) and C2 (L = 100000, byte cap 64 MiB); recorded only: X (default pooled direct allocator) and Z (L = 0). |
| **Audit bottom line** | **Ready after amendments** (A1–A6), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2 / B1 / Estimate: a count of admitted-not-finished calls, each pinning its request frame; heap with `allocator=heap`. The file names the gap (count, not bytes; the byte cap is separate). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met (unit default made explicit) | B2b: L ∈ {4, 20, 100} + 100000; 20 is "the default for H = 2" but was set explicitly → A2 leaves the key unset in that arm. B3b: unset (80), 16, 320, 100000. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit B2d used `getHeapMemoryUsage().getUsed()` after `System.gc()` (TLAB/eden-granular, orders 16/26) → **A2** (live histogram `Total`). Cluster B3d filed the `[B` line, kept, with `Total` recorded only (**A5**: status rendering transient, order 44). |
| A. Core question | usage driven to the limit and past it | Met | 150 echoes > 4, 20, 100 (B2c); 640 puts > 16, 80, 320 (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls (uncapped, byte-cap positive control, `queueSize` operand, bypass). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Counts exact; the heap factor `c ∈ [1, 3)` did not count the Netty pool's 4 MiB chunk granularity, and the "≈" values had no allowance or verdict mapping. **Amended** A3 (unit) and A5 (cluster): retained copies counted (frame per held call, value copy per running put), allowances stated, c ≤ 4. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows exist for overshoot, memory flat, nothing pinned, setup error, L = 0; no rule saying which miss gives Refuted / Partial / Not confirmed. **Amended** A3, A5 (verdict mapping). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Held count = L across values; disallow branch: client `CallQueueTooBigException` with the length-check message "too many items queued" (`ServerRpcConnection.java:659-665`), separated from the byte-check message (`:580-591`) by A2/A4. |
| B. Logic | alternative explanations and their controls | Met | C1 (cap not binding), C2 (byte cap binds), one shared request, separate client JVM (cluster), bypass in `prePut`, warm-up arm and per-arm baseline (A2), master keeps the default scheduler. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn … install` (overwrites the shared `~/.m2`), `start-hbase.sh` (ssh to localhost fails), `bin/hbase classpath` is the shaded client classpath, `HBASE_OPTS` unset (CMS on JDK 8), RS heap too small for the c ≤ 4 bound. **Amended** A1, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Cluster sampling "every 5 s" against JMX values cached ~10 s; reading times not pinned. **Amended** A5 (timeline, 1 s sampler, window). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8u514, Maven 3.6.3, the node's built 2.6.7 distribution and `~/.m2`, ports free, 125 GiB RAM. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met (after A4) | Unit ≤ 150 × 4 MiB in a 3 GiB fork; cluster up to 640 × 4 MiB in a 6 GiB RS heap (A4); client 640 MiB direct in 4 GiB; ≈ 3.5 min per cluster arm; < 2 GB disk. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `FifoRpcScheduler.java:47-67, 95-118, 121-143`; `RpcScheduler.java:32-33`; `RpcServer.java:114, 152-159, 286`; `ServerRpcConnection.java:536-673`; `NettyRpcFrameDecoder.java:95-103`; `NettyServerRpcConnection.java:79-95`; `NettyRpcServer.java:145-200, 290-318`; `HeapByteBufAllocator.java`; `CallRunner.java:63-90`; `ProtobufUtil.java:700-722`; `ClientExceptionsUtil.java:53-69`; `TestProtobufRpcServiceImpl.java`; pom `hbase-surefire.argLine`. All as cited. |

**Retained copies and noise counted before the freeze (A3, A5).** Unit: per admitted echo its frame in the Netty pooled heap
(≥ the 1 MiB frame, ≤ one 4 MiB chunk), < 4 KiB of objects; −10 / +12 MiB allowance (chunk reuse at BASE, partly filled
buffers, JVM noise). Cluster: per held put its frame (≥ 1 MiB, ≤ 4 MiB); one value copy per running put
(`ProtobufUtil.toPut`, +8 MiB); −12 / +20 MiB allowance. C2 held counts (31 unit, 63 cluster) follow from the byte-check
arithmetic with the measured frame sizes. Server `exceptions.callQueueTooBig`, `callQueueSizeInBytes`, `[C`, `Total`
(cluster), NMT, RSS, pool metrics, release/DRAIN readings and the recorded-only arms are recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Unit runbook: `copy-source.sh` copy, no `mvn install`, online `mvn -pl hbase-server test … -Dsurefire.Xmx=3g`, three reps, surefire counts, `TestFifoRpcScheduler` regression | Applied 2026-12-08, uncommitted (frozen) | The filed `install` overwrites the shared `~/.m2` |
| R2 (A2) | Unit instruments: live histogram `Total`; warm-up arm W; default arm with the key unset; stub-only server mock; client classification by message; counts re-read after the histogram; L = 0 via `rpcServer.start()` | Applied 2026-12-08 (frozen) | TLAB-granular `getUsed()`; first-baseline noise (order 7); length vs byte check |
| R3 (A3) | Unit bands from counted retained copies (pool chunk granularity), median of 3, verdict mapping | Applied 2026-12-08 (frozen) | `c ∈ [1, 3)` without chunk granularity or allowance |
| R4 (A4) | Cluster runbook: distribution copy, two conf dirs, `hbase-daemon.sh`, `--internal-classpath`, Parallel GC explicit, RS heap 6 GiB, table with `DisabledRegionSplitPolicy`, Flood with message classification, warm-ups | Applied 2026-12-08 (frozen) | `start-hbase.sh` cannot run here; 3 GiB too small for the upper bound |
| R5 (A5) | Cluster timeline (B0 / P / P2 / gate off / DRAIN), 1 s JMX sampler and window, `[B` reading, bands incl. the value copy of running puts, C2 = 62–63, verdict mapping | Applied 2026-12-08 (frozen) | Readings not pinned; JMX caching; status-rendering transient |
| R6 (A6) | Validity and cleanup; X and Z recorded only | Applied 2026-12-08 (frozen) | Side observations must not decide a tier (orders 26–30) |
| R7 | Section A2's "c expected in [1, 3)" and the cluster heap size; the filed MediumTests tag is kept | Left for stage 3 (recorded in A3–A5 and section D) | Wording of the stage-3 design; the run uses the amendments |

**Analysis scripts at freeze** (tested on hand-made known-answer inputs, `harness/known-answer/`, output `run1/known-answer-results.txt`):

| File | sha256 | Known-answer inputs | Expected → actual |
|---|---|---|---|
| `analyze.py` | `46c1cf309e288c655dd5bebc62851cd841a4ab5c263db6fd9c09a3eeaa0fd37e` | `unit-pass` (incl. an echoed `+ echo O45-HOLD …` shell line, a junk line and a W arm) | Confirmed — caps → same |
| | | `unit-overshoot` (rep 2, L = 4 holds 5) | Refuted (the cap overshoots) → same |
| | | `unit-memflat` (300 MiB held in every arm) | Refuted for memory → same |
| | | `unit-memflat-c1low` (20 MiB everywhere: C1 below its band) | Not confirmed (a control failed) → same |
| | | `unit-membandmiss` (L = 100 held 450 MiB) | Partial — caps → same |
| | | `unit-controlmiss` (C2 admits 38) | Not confirmed (a control failed) → same |
| | | `unit-malformed` (`heldTotalB=abc`) | Not confirmed (invalid setup) → same |
| | | `unit-missingrep` (rep 3 absent) | Not confirmed (invalid setup) → same |
| | | `unit-countsoff` (L = 100 admits 88) | Not confirmed (counts differ) → same |
| | | `unit-line63` (Z: `start=started`) | Partial — caps → same |
| | | `cluster-pass` (5 arms; an `NA` JMX sample, a `MARK … epoch=notanumber` line) | Confirmed — caps → same |
| | | `cluster-overshoot` (A: one sample of 17 held) | Refuted (the cap overshoots) → same |
| | | `cluster-memflat` (Δ`[B` 1290 MiB in every arm) | Refuted for memory → same |
| | | `cluster-controlmiss` (C1 Δ`[B` 300 MiB) | Not confirmed (a control failed) → same |
| | | `cluster-membandmiss` (D Δ`[B`(P) 400 MiB) | Partial — caps → same |
| | | `cluster-malformed` (B without a P reading) | Not confirmed (invalid setup) → same |
| `known-answer.py` | `0b1c9f6959f2c323cfa227aa4e9b0e1046bf9a1e99c5ebd70841117d229ff6ae` | generates the inputs above and checks the verdict prefix | KA ALL OK |
| `jmxread.py` | `3c4ea1559721a4a25ac42da0307963573af0622799b388883436fb9b56562338` | live check in the cluster instrument check (`run1/prefreeze/instcheck/samples.txt`: `numActiveHandler=3`, `queueSize=3146145`) | readings parse; NA lines skipped by `analyze.py` |
| `o45/Flood.java` (`--selftest`, the client's classifier) | `5e3658cce3f67a5ffc3363b8938a0473cebb92ffdea169583c649742e0e965a4` | 6 synthetic exceptions (length ×1, byte ×2, other CQTB ×1, other ×2) | SELFTEST ALL OK (`run1/prefreeze/flood-selftest.txt`) |
| `TestFifoCallQueueLengthMemory.java` (`classify`) | `04908f077cb8a4912abc1a5761ee31725ada7e78d4e6bf07ac333bec46c373a6` | same classification rule as Flood; live check in the unit instrument check (`O45-HOLD … other=0`) | parses (`run1/prefreeze/unit-instcheck-lines.txt`) |

**Agreement criteria:** not filled (no run 2, §5.2).

**Analysis scripts added after the first reading** (amendments after a reading: not frozen, run beside the frozen
scripts, both outputs reported; owner calls in §8):

| File | sha256 | Why | Known-answer check | Output on run 1 |
|---|---|---|---|---|
| `analyze-v2.py` | `bd02bef675202d9af2c8114bf5146d426c8956cd9905fecea2bf043be7831aeb` | the only change from `analyze.py`: the client's "last HOLD line" is the last `FLOOD HOLD` line with epoch < the arm's `GATE_OFF` mark (defect D2, §4.2 part 6) | `known-answer-v2.py` (`8b07043906598d16a924ad708e48493ecd1e0cd05ba861880a6f493405607bcd`) on `known-answer-v2/` (the 16 inputs above plus a post-gate t = 90 line in every cluster arm): KA ALL OK (`run1/known-answer-v2-results.txt`); the frozen `analyze.py` on the same `cluster-pass` input reports "Refuted (overshoot)" with the same eight fails as on the run data (`run1/frozen-analyze-on-ka-v2-pass.txt`) | `run1/cluster/analyze-v2-cluster.txt`: Confirmed — caps (43 PASS, no fail) |
| `supp/TestFifoCallQueueLengthMemoryDirect.java` | `26b21a32f0b0063fe065a0ab479ce4e9cdaeb57309568846c7948cd6c6fda7c3` | the frozen probe plus the Netty pooled direct-arena chunk and run bytes (`O45S-` lines; `heldAllB` = histogram `Total` + direct chunk bytes) (defect D1) | — | `run1/unit-supp/rep{1,2,3}/lines.txt` |
| `supp/unit-supp.sh` | `e0749c54677e81b834e9416da925d7d49322dc99a0af952cf4015781fb675386` | runs it 3 times, same surefire options | — | `run1/unit-supp/unit-supp.log` |
| `supp/analyze-supp.py` | `79f5118fcf6a6f854719b3f8e85610c00f2be758c6a370254efdf2a36465b014` | the frozen unit bands and verdict order applied to `heldAllB` | `supp/known-answer-supp.py` (`383afeeea08abfcbe659018c9fa3c458983b43ef4277ac8bf42066fb5d8a1854`) on `supp/known-answer-supp/`: KAS ALL OK (`run1/known-answer-supp-results.txt`) | `run1/unit-supp/analyze-supp-unit.txt`: SUPPLEMENTARY VERDICT unit: Confirmed — caps (64 PASS, no fail) |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 EST (node clock 17:15–17:50 MST, 00:15–00:50 UTC 2026-12-09) | not done |
| Node (CloudLab name and type) | `pc99` (`node4`, CloudLab Utah-Massachusetts `rs620`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` owned by the coordinator for this case (`jingsong-hbase-s4 o45 …`, checked by every script; not touched) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`, set by the scripts; the node's default `java` is 11.0.33 and was not used) | |
| Ant (`ant -version`) — here Maven (`mvn -v`) | Apache Maven 3.6.3; node `~/.m2` used read-only by `mvn -o … test` (no `install`) | |
| Local source copy | `copy-source.sh pc99:$RF/src` from `systems/hbase/source/` (`rel/2.6.7`, last changed at `5000c6496`) at repository HEAD `30de2bb38`; only the test classes added (`run1/copy-source.log`) | |
| Case-file commit / harness commit | case file at `30de2bb38` (last changed `6a530f087`), sha256 as filed `4d2cacec…50da`, frozen `88b8a834…5bcb`; harness uncommitted at run time (sha256 in `run1/FREEZE.txt`) | |
| Cluster distribution | `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied per run into `$RF/cluster/hbase` (the shared copy not modified); RS `-Xms6g -Xmx6g -XX:+UseParallelGC`, NMT summary | |
| Storage for node data | `/mydata` (local LVM, 753 GB, 688 GB free); `hbase.rootdir=file://$RF/cluster/data/hbase` | |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1/` (`unit/`, `unit-supp/`, `cluster/out/<arm>/`, `cluster/cluster-run-*.log`); trimmed after the run (source copy, distribution copy, data dirs and `target/` removed): **8.3 MB** | |

## 3. Runbook defects

None during run 1: every step of A1 (unit) and A4/A5 (cluster) ran as written (`run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-arms.log`). The harness fixes made before the freeze (a compile error, an executable bit, a
self-killing `pkill`, an ambiguous self-test message, the known-answer generator, the unit lower bound 2 → 1 MiB per call
after the instrument check) are in the audit, not here.

Two **design defects** were found after the first readings (§4.2 part 6). They are not runbook defects (the steps ran;
the instrument / the analysis read the wrong thing), and the frozen predictions were not changed: D1 — the unit heap
instrument cannot see request frames, which sit in Netty's pooled direct arena; D2 — the frozen cluster analysis reads a
client line printed after the gate was opened. Both are handled under the analysis-script freeze rule (scripts beside the
frozen ones, owner calls), not by amending the case file.

## 4. Run 1

**Scope:** unit tier: W (discarded warm-up, L = 10), U at L = 4, default (key unset → 20), 100; C1 (L = 100000); C2
(L = 100000 + byte cap 32 MiB); Z (L = 0); three reps, then the `TestFifoRpcScheduler` regression (00:15:53–00:24:02
UTC). Cluster tier: arms A (16), D (key unset → 80), B (320), C1, C2 (byte cap 64 MiB), recorded-only X (default
allocator, L unset) and Z (L = 0) (00:24:02–00:41:55 UTC). After the readings, recorded only: the supplementary unit
probe, 3 reps (00:41:57–00:49:44 UTC). **Command log:**
`hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous/run1/unit/unit-run-run.log`,
`…/run1/cluster/cluster-run-arms.log`, `…/run1/unit-supp/unit-supp.log`.

### 4.1 Readings

**Unit tier** (`NettyRpcServer` with `allocator=heap` + `FifoRpcScheduler(conf, 2)`, both handlers paused, 150 async
1 MiB echoes; a = admitted calls waiting = L − 2)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire, 3 reps + regression | `Tests run: 1, Failures: 0, Errors: 0` each; `TestFifoRpcScheduler` passes | `run1/unit/rep{1,2,3}/surefire-summary.txt`, `run1/unit/regression/surefire-summary.txt` |
| Counts at HOLD, every rep (U 4 / 20 / 100, C1, C2) | `queueSize` = 4 / 20 / 100 / 152 / 33, `execQueue` = 2 / 18 / 98 / 150 / 31, `active` = 2; re-read after the histogram unchanged | `run1/unit/rep*/lines.txt` (`O45-HOLD`), `run1/unit/analyze-unit.txt` |
| Client classification at HOLD | `tooBigLen` ("too many items queued") = 148 / 132 / 52 / 0 / 0; C2 `tooBigBytes` = 119; `other` = 0; `pending` = a; server `callQueueTooBig` delta equal | same |
| FINAL | `ok` = a + 2 (the 2 paused calls finish), `pending` = 0 in every arm | same (`O45-FINAL`) |
| `callQueueBytes` at HOLD | 2,097,254 / 18,874,886 / 102,763,046 / 157,290,374 / 32,506,712 B (= admitted × 1,048,627 B) | same |
| Held live heap (histogram `Total`, hold − base), median of 3 | L = 4: **0.03** MiB (band [−8, 20.01], pass); default: **4.09** (reps 4.09 / 12.09 / 0.09; band [8, 84.07], **fail**); L = 100: **0.40** (band [88, 404.39], **fail**); C1: **0.60** (band [140, 612.6], **fail**, instrument); C2: **0.13** (band [21, 136.12], **fail**, control); monotonic **fail**; memflat pass (trivially) | `run1/unit/analyze-unit.txt` |
| W (warm-up, discarded) | held 8 waiting calls, live `[B` +16.8 MB (four 4 MiB heap-pool chunks): frames on the heap in the first arm only | `run1/unit/rep1/lines.txt` (`tag=W`) |
| Z, L = 0 | `start()` throws `IllegalArgumentException` at `ArrayBlockingQueue.<init>(ArrayBlockingQueue.java:254)` in all 3 reps | `run1/unit/rep*/lines.txt` (`O45-Z`) |
| **Frozen verdict** | **`VERDICT unit: Not confirmed (a control failed: workload or instrument)`** (59 PASS, 5 FAIL — every fail a heap band) | `run1/unit/analyze-unit.txt` |
| Supplementary probe (after the reading, recorded only): counts | identical to run 1 in all 3 reps | `run1/unit-supp/rep*/lines.txt`, `run1/unit-supp/analyze-supp-unit.txt` |
| Supplementary: held heap + Netty direct-pool chunks, median of 3 | L = 4: **4.03** MiB; default **36.09**; L = 100 **196.40**; C1 **300.60**; C2 **64.13** — 2.00–2.07 MiB per admitted call (direct chunks 4 / 36 / 196 / 300 / 64 MiB: one 2 MiB pool run per 1 MiB frame); every frozen band passes, monotonic passes, memflat passes | same |
| **Supplementary verdict** (not the filed verdict) | `SUPPLEMENTARY VERDICT unit: Confirmed — caps (fails: none)` | `run1/unit-supp/analyze-supp-unit.txt` |

**Cluster tier** — one RegionServer, `FifoRpcScheduler`, 8 handlers held by the gate coprocessor, 640 × 1 MiB async
puts; window = 20–90 s after the flood start; held = `numActiveHandler` + `numCallsInGeneralQueue` (1 s JMX sampler);
n = held calls waiting (L − 8; 640 − 8 for C1; byte-cap arithmetic for C2)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all | validity | RS log `Using FifoRpcScheduler … handlerCount=8; maxQueueLength=<L>`, `NettyRpcServer` with the heap allocator, 6 GiB Parallel GC, warm-ups rc = 0, `numActiveHandler` = 8 in every window sample | all PASS | `run1/cluster/<arm>/rs-scheduler.txt`, `rs-rpcserver.txt`, `rs-cmdline.txt`, `samples.txt`, `run1/cluster/analyze-cluster.txt` |
| 16 | A | JMX held in window / max held over the gate | 16 in every sample / 16 | `run1/cluster/A/samples.txt` |
| 16 | A | client at t = 85 (before gate-off) | ok 0, `tooBigLen` 624, pending 16; server `callQueueTooBig` 624 | `run1/cluster/A/flood-main.out`, `samples.txt` |
| 16 | A | Δ`[B` at P / P2 | 40.02 / 40.02 MiB (band [12, 92]) | `run1/cluster/A/mem.txt`, `analyze-cluster.txt` |
| 80 (unset) | D | JMX held / client t = 85 / Δ`[B` P, P2 | 80 / ok 0, `tooBigLen` 560, pending 80 / 168.02, 168.02 MiB (band [76, 348]) | `run1/cluster/D/` |
| 320 | B | same | 320 / ok 0, `tooBigLen` 320, pending 320 / 648.01, 648.01 MiB (band [316, 1308]) | `run1/cluster/B/` |
| 100000 | C1 (uncapped) | same | 640 / ok 0, no rejection, pending 640 / 1288.01, 1288.01 MiB (band [636, 2588]) | `run1/cluster/C1/` |
| 100000 + 64 MiB byte cap | C2 (positive control) | same | 63 / ok 0, `tooBigBytes` 577 ("…callqueue.size too small?"), pending 63 / 136.01, 136.02 MiB (band [59, 280]) | `run1/cluster/C2/` |
| A, D, B, C1 | | monotonic Δ`[B`; memflat (A < ½ C1) | 40 < 168 < 648 < 1288 MiB; 40 vs 1288 | `analyze-cluster.txt` |
| all | | client FINAL | ok = held, rejections as at t = 85, pending 0 | `<arm>/flood-main.out` |
| all | | client t = 90 line (the frozen "last HOLD line") | printed 2.5–2.6 s **after** `GATE_OFF` (A: 1796775985.16 vs 1796775982.535); reads ok = held, pending 0 | `<arm>/flood-main.out`, `<arm>/marks.txt` |
| — | **frozen verdict** | `analyze.py` | **`VERDICT cluster: Refuted (the cap overshoots: more calls held than L)`** — its only 8 fails are the client "last HOLD line" and "no put done / pending > L while gated" checks, both reading the post-gate t = 90 line | `run1/cluster/analyze-cluster.txt` |
| — | corrected analysis (after the reading) | `analyze-v2.py` | `VERDICT cluster: Confirmed — caps (fails: none)` | `run1/cluster/analyze-v2-cluster.txt` |
| 80 (unset), default allocator | X (recorded only) | JMX held / Δ`[B` / Δ NMT Internal | 80 (72 + 8) / +8.0 MiB / **+168.0 MiB** (54,828 → 226,875 KB): with the default pooled direct allocator the held frames leave the heap | `run1/cluster/X/mem.txt`, `samples.txt`, `rs-rpcserver.txt` |
| 0 | Z (recorded only) | RS start | `FifoRpcScheduler … maxQueueLength=0`, then `IllegalArgumentException` at `ArrayBlockingQueue.<init>` from `FifoRpcScheduler.start(FifoRpcScheduler.java:62)`; RS exits at once | `run1/cluster/Z/z-rs-log-excerpt.txt` |

Recorded only, every arm: Δ`[B` at DRAIN 4–24 MiB; RS RSS 2.5–4.0 GB at P; NMT Internal +8 MiB (heap allocator)
(`run1/cluster/analyze-cluster.txt`, RECORDED lines).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. All three reps and the regression pass [observed: `run1/unit/rep*/surefire-summary.txt`,
   `run1/unit/regression/surefire-summary.txt`]; every arm reached and passed its cap (150 offered > L), both handlers
   paused (`active` = 2) [observed: `run1/unit/rep*/lines.txt`].
2. **Readings** — the counts are exact and identical across reps; the heap reading is ≈ 0 MiB in every arm, including
   C1, where 150 × 1 MiB frames are admitted and waiting (`callQueueBytes` 157 MB) [observed:
   `run1/unit/analyze-unit.txt`]. The default arm's rep 2 (12.09 MiB) and the W arm (16.8 MB) show frames that did
   land in the heap pool [observed: `run1/unit/rep*/lines.txt`]. The held frames were in the Netty pooled direct
   arena: the supplementary probe finds 2 MiB of direct chunks per admitted call (300 MiB for C1) [observed:
   `run1/unit-supp/rep*/lines.txt`; recorded only].
3. **Matched row** — B2g "heapDelta near 0 incl. uncapped → Not confirmed; check allocator" (A3 mapping: a control /
   instrument band fails → Not confirmed). C1's held heap 0.60 MiB < 140 MiB and C2's 0.13 MiB < 21 MiB [observed:
   `run1/unit/analyze-unit.txt`].
4. **Excluded rows** — *Refuted (overshoot)*: admitted = L exactly in every arm and rep, no `other` errors [observed:
   `run1/unit/analyze-unit.txt`]. *Refuted for memory (memflat)*: needs C1 within its band; C1 failed, so the instrument,
   not the cap, is in doubt [observed: same]. *Not confirmed (counts)*: counts all pass. *Partial*, *Confirmed*: need C1
   and C2 within their bands; they are not.
5. **Observed vs. inferred** — the reason the instrument saw nothing (frames read through `ioBuffer()`, direct even with
   `allocator=heap`) is [inferred: `HeapByteBufAllocator` wraps `PooledByteBufAllocator(preferDirect=false)` whose
   `ioBuffer()` returns a direct buffer when direct pooling is available], supported by the supplementary direct-pool
   reading [observed: `run1/unit-supp/rep*/lines.txt`]. The verdict itself rests only on observed readings.
6. **Deviations and gaps** — **D1 (design, after the reading):** A2/A3 assumed the frames sit in the pooled *heap*
   arena; they sit in the pooled *direct* arena, so the frozen instrument cannot see the held memory. The frozen verdict
   stands (Not confirmed); the supplementary probe (heap + direct chunks, frozen bands) is recorded only and is an owner
   call.
7. **Core question** — usage (admitted, waiting calls) followed the constraint exactly, and the rejected calls carry the
   length-check message (parts 2, 3); whether that caps the *memory* the calls pin was not observable with the frozen
   instrument (parts 3, 6). The supplementary reading says it does (2 MiB per admitted call, bands met).

**Conclusion (unit, one line):** B2g "heapDelta near 0 incl. uncapped → Not confirmed; check allocator" — **not confirmed**.

**Cluster tier**

1. **Validity** — valid. Every arm's RS ran the FIFO scheduler with the intended L, 8 handlers, the heap allocator and a
   6 GiB Parallel-GC heap; all 8 handlers were held in every window sample; warm-ups exited 0 [observed:
   `run1/cluster/<arm>/rs-scheduler.txt`, `rs-rpcserver.txt`, `rs-cmdline.txt`, `samples.txt`].
2. **Readings** — JMX held = L in every window sample (A 16, D 80, B 320; C1 640; C2 63) and never above L [observed:
   `run1/cluster/<arm>/samples.txt`]; client at t = 85: pending = L, length rejections 640 − L, server counter equal
   [observed: `<arm>/flood-main.out`]; Δ`[B` ≈ 2 MiB per held call + 8 MiB [observed: `<arm>/mem.txt`]. One
   contradiction: the client's t = 90 line shows ok = L, pending 0 — it was printed 2.5–2.6 s after `GATE_OFF`
   [observed: `<arm>/marks.txt`, `<arm>/flood-main.out`], so it shows the released calls, not the held ones.
3. **Matched row** — on the observed readings: B3g "held calls = L, Δ`[B` within [n − 4, 4n + 28], monotonic,
   controls in band → Confirmed — caps" (every count and memory check passes) [observed:
   `run1/cluster/analyze-v2-cluster.txt`]. The frozen `analyze.py` instead matches "client count exceeds L → Refuted
   (overshoot)" [observed: `run1/cluster/analyze-cluster.txt`].
4. **Excluded rows** — *Refuted (overshoot)*: the JMX overshoot check (max held over the gate ≤ L) passes in every arm,
   and the pre-gate client line shows pending = L [observed: `analyze-cluster.txt`, `<arm>/flood-main.out`]; the frozen
   script's overshoot comes only from the post-gate line (part 2). *Refuted for memory*: A 40 MiB ≪ C1 1288 MiB.
   *Not confirmed (control)*: C1 and C2 in band. *Partial*: every memory band met.
5. **Observed vs. inferred** — that the t = 90 line is post-gate is observed (epochs); that it therefore cannot show an
   overshoot is [inferred: after `GATE_OFF` the gate releases held calls, which then complete as ok]. The corrected
   verdict depends on this and on the 1-line change of `analyze-v2.py`, tested on known-answer inputs
   [observed: `run1/known-answer-v2-results.txt`, `run1/frozen-analyze-on-ka-v2-pass.txt`].
6. **Deviations and gaps** — **D2 (analysis, after the reading):** A5's client check takes the last HOLD line, assumed
   to fall before gate-off; the client JVM's ≈ 2.6 s start offset put its t = 90 line after it, in every arm. The frozen
   verdict (Refuted) is rejected by the self-check (§5.1) and the tier is filed **Not confirmed**; the corrected analysis
   (Confirmed — caps) is an owner call.
7. **Core question** — the RegionServer held exactly L calls at every L and rejected the rest with the length-check
   exception (parts 2, 4); the held `[B` bytes followed L (≈ 2 MiB per 1 MiB call) and stayed far below the uncapped
   1288 MiB (part 2). So the constraint caps the RS heap the queued calls pin — but the frozen analysis cannot say so.

**Conclusion (cluster, one line):** frozen analysis "Refuted (overshoot)" rejected by the self-check (post-gate line);
B3g held = L with bands met, read only by the post-reading `analyze-v2.py` — **not confirmed** (owner call: Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/rep*/surefire-summary.txt`, `run1/cluster/<arm>/rs-scheduler.txt` (L as set, `maxQueueLength=80` for D with the key unset), `samples.txt` (`numActiveHandler=8`) |
| 2. Readings | yes | Unit: `analyze-unit.txt` medians re-computed from `lines.txt` `heldTotalB`; cluster: `mem.txt` `bytesB` P − B0 for every arm match the stated Δ; `GATE_OFF` vs t = 90 epochs re-read in all 6 gated arms (2.49–2.63 s late) |
| 3. Matched row | unit yes; cluster **no for the frozen output** | The frozen cluster "Refuted (overshoot)" does not hold: the JMX overshoot check passes and the client's pre-gate t = 85 line shows pending = L (`<arm>/flood-main.out`). Per the protocol the cluster conclusion is downgraded to **Not confirmed**; the frozen script is kept, the corrected `analyze-v2.py` output is reported beside it (owner call) |
| 4. Excluded rows | yes | Unit overshoot / counts rows excluded by exact counts; cluster overshoot excluded by JMX (max held = L) |
| 5. Observed vs. inferred | yes | The allocator explanation (unit) is inferred but the verdict does not rest on it; the post-gate reading (cluster) is observed from epochs |
| 6. Deviations and gaps | yes | D1 and D2 recorded; neither changed a frozen band or prediction |
| 7. Core question — the steps from reading to answer follow the audited logic | yes, with the two gaps | Counts follow L exactly at both tiers; memory not observed by the frozen unit instrument (D1); cluster memory observed and in band, but the frozen verdict was mis-derived (D2) |

### 5.2 Run 2?

**No** (2026-12-08). Every part of §5.1 is settled from run 1's evidence; a run 2 with the frozen instruments would
reproduce both defects (the frames stay in the direct pool; the client line timing is structural). What would settle the
case is a redesign (retry: heap + direct reading in the unit tier, client lines by epoch), not a repetition.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined** — neither tier settles: the unit tier is Not confirmed
(the frozen heap instrument saw ≈ 0 MiB even uncapped, the frames being in Netty's direct pool), and the cluster tier is
Not confirmed (its frozen analysis read a post-gate client line; the self-check rejects the resulting "Refuted"). If the
owner accepts both post-reading analyses, both tiers read Confirmed — caps and the class becomes **true positive**.

**Claim tested:** (B1, verbatim) "With the FIFO RPC scheduler, the number of calls admitted and not yet finished never
exceeds `hbase.ipc.server.max.callqueue.length` (`L`); every call beyond it is rejected with `CallQueueTooBigException`.
As a result, the memory pinned by queued request buffers grows with `min(L, offered calls) × request size`, not with the
number of calls offered." "Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Not confirmed** — B2g "heapDelta near 0 incl. uncapped → Not confirmed; check allocator" (counts exact: admitted = L, length rejections = 150 − L in all reps; L = 0 → IAE; held heap ≈ 0 MiB in every arm incl. C1 0.60 MiB). Supplementary heap + direct-pool reading after the reading: Confirmed — caps (2.0 MiB per admitted call, every band met) — owner call | undetermined | run 1 + self-check | 2026-12-08 |
| Cluster | **Not confirmed** — frozen `analyze.py` "Refuted (overshoot)" rejected by the self-check (it reads the client line printed 2.6 s after gate-off). Readings: held = L (16 / 80 / 320; C1 640; C2 63), Δ`[B` 40 / 168 / 648 / 1288 / 136 MiB, all bands met; corrected `analyze-v2.py`: Confirmed — caps — owner call | undetermined | run 1 + self-check | 2026-12-08 |

**Owner calls.** (1) Unit: accept the supplementary heap + direct-pool reading (frozen bands, `analyze-supp.py`:
Confirmed — caps) in place of the frozen heap-only reading (Not confirmed). (2) Cluster: accept `analyze-v2.py`
(Confirmed — caps; only change: last client HOLD line before `GATE_OFF`) in place of the frozen `analyze.py`
(Refuted — overshoot, an artefact of the post-gate line).

**Findings beyond the verdict.** `hbase.netty.rpcserver.allocator=heap` does not keep request frames on the heap: the
server reads into `ioBuffer()`, which the wrapped pooled allocator serves from its direct arena, so in the in-JVM unit
server the held frames were direct (2 MiB pool run per 1 MiB frame) — in the RegionServer they were on the heap (Δ`[B`
≈ 2 MiB per held call), so placement depends on the cumulation path. With the default allocator (X) the same 80 held
calls pin +168 MiB of NMT Internal (direct) and +8 MiB heap. `hbase.ipc.server.max.callqueue.length=0` with the FIFO
scheduler makes the RegionServer exit at start (`IllegalArgumentException` in `ArrayBlockingQueue`), not "no limit".

**Feedback filed:** the case file's section D filled (2026-12-08) in `case-amended.md` (sections A–C identical to the
frozen copy); the coordinator commits it.

## Later attempt

Attempt 2 (2026-12-08): [hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2.md](hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2.md) (design [hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2-design.md](hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2-design.md)) — true positive. The latest attempt's class is the case's class (redesign playbook §5).
