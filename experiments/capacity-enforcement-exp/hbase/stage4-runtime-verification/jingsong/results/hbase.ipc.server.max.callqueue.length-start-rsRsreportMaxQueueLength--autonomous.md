# hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md -->

> **Case:** [`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md)
>
> **Status:** **Filed 2026-12-08** — unit **Confirmed — caps**; cluster **Confirmed — caps**. Run 2 not done (§5.2).
>
> **Outcome class:** **true positive** — estimate positive; both tiers settle `caps`: unit, retained RSReport tasks = 20 / 50 / 80 at L = 20 / 50 / 80 (100 offered, the rest rejected), live `[B` +1,048,592 B per retained 1 MiB task exactly, 100 retained when L = 200; cluster (real HMaster, 300 concurrent 1 MiB `regionServerReport` calls, RSReport handler held) held calls = 20 / 80 / 160 at L = 20 / 80 / 160 with 280 / 220 / 140 rejected `CallQueueTooBigException` "too many items queued ?", live master `[B` +44 / +164 / +324 MiB against +600 MiB uncapped (P1, 300 held), 1.9855 MiB per held call (R² 0.99998).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; and the case file's feedback section
> is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/`. Harness: [`../harness/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/`](../harness/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: commit `6a530f087` (repository HEAD at the run `30de2bb38`), sha256 `950770313b7d81b765c01664c28699f0d9682ee4fc3dd0a61b40b9824de947b9`. **Frozen** after amendments A1–A10: sha256 **`3f7c2e5b516d4c2a39e6e2aab6217087a475c60ad0babc606800b2b418f82f9b`**, 2026-12-08 19:46:21 EST (17:46:22 MST on the node), before the first reading (unit run 1 started 17:47:02 MST). Read-only copy: `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/case-amended.FROZEN.md`; `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/FREEZE.txt` (hashes of every harness file on pc63 and pc75). |
| **Harness** | `harness/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/`: `TestMasterFifoRsReportQueueCap.java` (unit probe), `unit-run.sh`, `cluster-run.sh`, `Hold.java` + `hold.btm.in` (Byteman RSReport-handler hold, A6), `RsReportFlood.java` (flood client, A7), `jmxread.py`, `analyze.py`, `known-answer.py` + `known-answer/`. Uncommitted at run time (sha256 in `FREEZE.txt`); the coordinator files them. |
| **Tiers and values** | Unit (B2): W (warm-up, discarded), U0 (key unset, H_call 3 / H_rs 1 → 30 / 10), U1 20, U2 50, U3 80, U4 200 (control), U5 (key unset, 1 / 3 → 10 / 30); N = 100 × 1 MiB. Cluster (B3): C0 (unset → 30 / 10), C1 20, C2 80, C3 160, P1 1000 (control), P2 1000 + `hbase.ipc.server.max.callqueue.size` = 64 MiB; N = 300 × 1 MiB, H_call 3 / H_rs 1. |
| **Audit bottom line** | **Ready after amendments** (A1–A10) — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the count of retained RegionServerReport calls, each pinning its request frame (heap with `allocator=heap`); byte size per call derivable (1 MiB payload / ≈ 2 MiB frame buffer) |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: unset (default), 20, 50, 80, 200, and unset with the opposite handler split; B3b: unset, 20, 80, 160, 1000 (+ byte cap) |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met after A2/A8 | as filed: `MemoryMXBean` after `System.gc()` (unit, TLAB-noisy) and histogram Total (cluster); amended to live-histogram `[B` bytes in both tiers; WeakReference count (unit) and client counts (cluster) beside it |
| A. Core question | usage driven to the limit and past it | Met | B2c N = 100 > every cap but U4; B3c N = 300 > every cap but P1 |
| B. Logic | each step says what it establishes | Met | B2e/B3e steps; B2h/B3h controls |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A8 | B2f exact counts; B3f exact counts but `numCallsInGeneralQueue` predicted as L although it excludes the held call (A8 ii), heap bands without instrument allowance (A8) |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met after A4/A8 | no Partial rows; added (A4, A8) |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | rejections (`CallQueueTooBigException` "too many items queued ?", client-side) beside retained = L |
| B. Logic | alternative explanations and their controls | Met | U4/P1 (cap above load), P2 (known byte cap), retainedAfterRelease / after-release heap, spoofed ServerName, thread-name check |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A1, A5–A7, A9 | build/start commands that do not work on these nodes (`install`, `start-hbase.sh`), JDWP stall procedure (unsafe, A6), msginterval that blocks master init (A9) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A3, A8 | warm-up, plateau condition, sample timing and medians added |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | test class, flood client listed; written in step 1 (`harness/`) |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | unit ≤ 100 MiB in a 2.2 GiB heap; cluster P1 ≈ 600 MiB in a 2 GiB master heap, under the 1 GiB byte cap by `call.getSize()` (≈ 300 MiB) |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met, two corrections | `MasterFifoRpcScheduler.java:62-63, 66-83, 92-99, 102-104`, `FifoRpcScheduler.java:49-50, 99-118`, `MasterFifoRpcSchedulerFactory.java:36-42`, `ServerManager.java:287-318, 363-371`, `MasterRpcServices.java:557-585`, `ServerRpcConnection.java:405-417, 581-591, 656-666`, `NettyRpcFrameDecoder.java:103`, `HeapByteBufAllocator.java:33-49` all hold; corrections: `getGeneralQueueLength` excludes the running call (A8 ii); the first RS report is one msginterval after registration and HBASE-25032 gates assignment on it (A9) |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Unit: no `install`; per-case copy; online `mvn -pl hbase-server test`, module argLine; all arms in one `@Test`, check after all arms | A1, 2026-12-08 (uncommitted; frozen file) | runnable on these nodes; one miss must not hide the others |
| 2 | Unit heap = live-histogram `[B` (in-process `gcClassHistogram`), ±3 MiB allowance, retained-copy count from source; `MemoryMXBean`/Total recorded only | A2 | lessons of orders 16/26 (TLAB noise); instcheck showed `MemoryMXBean` Δ off by 7–14 MB while `[B` was exact |
| 3 | Unit warm-up arm W and dispatch in a helper (no task in the test frame) | A3 | lesson of order 7; a last task kept in a local slot would add 1 to `retained` |
| 4 | Unit conclusions rows: Partial for an instrument miss, Not confirmed for a missing arm | A4 | missing outcomes in B2g |
| 5 | Cluster: run the node's distribution with `hbase-daemon.sh`; `HBASE_OPTS` set for G1 | A5 | `start-hbase.sh` needs ssh to localhost (fails); CMS/G1 conflict |
| 6 | Cluster stall: Byteman flag-file hold of the RSReport handler in `regionServerReport` instead of JDWP-suspending it in `ArrayBlockingQueue.take` | A6 | a thread suspended on a `Condition` can wedge every later locker of the queue lock (lesson orders 34–41); predictions re-derived (A8) |
| 7 | Flood client built on the internal classpath; start barrier; outcome classes; warm-up flood per arm | A7 | `hbase classpath` is the shaded client; lesson of order 7 |
| 8 | Cluster predictions: k = 1 held + queued; `numCallsInGeneralQueue` = k − 1; P2 = 63 exactly; `[B` band with pooled-chunk allowance (12 MiB); slope band; Partial row | A8 | from source (MasterFifoRpcScheduler.java:102-104, ServerRpcConnection.java:581-591, HeapByteBufAllocator.java:33-49); not from readings |
| 9 | `hbase.regionserver.msginterval` 600000 → 150000 | A9 (found by the pre-freeze instcheck, attempt 1: master never initialized) | HBASE-25032: no region placement before the first RS report |
| 10 | After-release check on the queue (JMX 0 / 0), after-release `[B` recorded only | A10 (pre-freeze instcheck I1: pool kept +8 MiB of freed chunks) | pooled heap allocator's chunk retention is not the queue |
| 11 | Stage 3: the class javadoc's factory value (`…ipc.MasterFifoRpcScheduler`) fails at master start | left for stage 3 (already in the case, A5 of section A) | documentation |

**Agreement criteria** — not applicable (no run 2).

### Analysis scripts at freeze (written 2026-12-08 before the first reading)

| File | sha256 | Known-answer inputs (`harness/known-answer/`) → expected / actual | End-to-end on real pre-freeze output |
|---|---|---|---|
| `harness/analyze.py` | `eed6b3fbcf423ace82ba4e923e34fe8a85e8084c5e98cc7251771d06f20d53dc` | unit: `unit-pass.txt` → Confirmed — caps / same; `unit-refute.txt` (U1 retained 100) → Refuted / same; `unit-flat.txt` (U1–U3 = 20) → Refuted / same; `unit-heapmiss.txt` (U2 `[B` off by 10 MiB) → Partial / same; `unit-control.txt` (U4 = 90) → Not confirmed / same; `unit-missing-malformed.txt` (U3 missing, a garbage `O47U arm=U4` line, marker lines) → Not confirmed / same. cluster: `cluster-pass` → Confirmed — caps / same; `cluster-refute` (C1–C3 = 300) → Refuted / same; `cluster-flat` (C1–C3 = 50) → Refuted / same; `cluster-ctrlfail` (P1 = 150) → Not confirmed / same; `cluster-notheld` (C2 answered 5 while held) → Not confirmed / same; `cluster-na-samples` (all JMX samples NA in P2, `bytesB=NA` in C2, a malformed traceback line) → Partial / same; `cluster-heapmiss` (C3 3.5 MiB/call) → Partial / same; `cluster-stuck-after` (C1 queue not 0 after release) → Partial / same. 14/14 PASS (`run1/known-answer-results.txt`). The first version mis-parsed `arm=U0` (value regex took letters only) and was fixed before any reading — the known-answer run found it. | unit instcheck (O47_MODE=instcheck: W, IU0, IU1) and cluster instcheck I1 (key 3, N 6: count rejections), I2 (key unset, N 14: inline answers), I3 (key 1000, byte cap 3 MiB, N 6: byte rejections): every band read by hand against `O47U` lines, `marks.txt`, `samples.txt`, `mem.txt`, `flood-*.out` (`run1/prefreeze/analyze-prefreeze.txt`); all PASS except I3's warm-up (3 concurrent 1 MiB warm-up calls exceed a 3 MiB byte cap — an artefact of that instcheck arm; P2's cap is 64 MiB) |
| `harness/known-answer.py` | `f34d65017fffac7da41b96a070e400ecb6b596d5faf3033bfee0c22112e7cab7` | generates the inputs above and checks the verdict prefixes | — |
| `harness/jmxread.py` | `fbd83b52010d58221ba3c9a1906f1929af6e1965979d60f670fa9002a7e87145` | a failed read prints `NA` for every attribute (exercised in `cluster-na-samples`) | I1–I3 `samples.txt`: `numCallsInGeneralQueue` = k − 1 while held, 0 after |
| `harness/RsReportFlood.java` (classifier) | `487789613da351c265b32e947fd460a75de0cf1b405117c9e877eba0b21fe609` | `--selftest`: 6 texts (count / bytes / other CQTB / YouAreDead / timeout / none) → rejCount, rejBytes, rejOther, answered, other, ok / same (`cluster/flood-selftest.txt` on the node, PASS) | I1 rejCount, I2 answered inline, I3 rejBytes classified from the real exception texts |
| `harness/TestMasterFifoRsReportQueueCap.java` (`parseHistogram`, in-test check) | `3594f5a1d40d07449d57d2db3cdad52cca998c29cf71056d905f3c6620c831be` | — | unit instcheck: `[B` Δ = 11 × 1,048,592 and 5 × 1,048,592 B exactly; `O47U-CHECK` PASS for IU0, IU1 |

**Pre-freeze instrument checks (no claim reading).** Unit, `O47_MODE=instcheck` (arms W, IU0 key unset N 14, IU1 key 5 N 10):
counts as computed, `[B` Δ = 11 × and 5 × 1,048,592 B exactly, `MemoryMXBean` Δ 18.9 MB for 11 MiB retained (why A2 bands `[B`)
(`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/prefreeze/unit/`). Cluster attempt 1 (msginterval 600 s): the master never finished initializing (A9;
`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/prefreeze/cluster/attempt1-master-no-servers.txt`, `cluster-run-instcheck-attempt1-msginterval600s.log`). Cluster
I1 / I2 / I3 (`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/prefreeze/cluster/`): 3 held + 3 count-rejected; 11 held + 3 answered inline; 2 held + 4 byte-rejected;
`numCallsInGeneralQueue` = k − 1; `[B` +8.0 / +24.0 / +8.0 MiB (2 MiB frames in 4 MiB pool chunks); three baselines identical
to the byte; +8 MiB stayed after release (A10). The baseline spread was 0 B, so the 12 MiB allowance is chunk granularity (3 × 4 MiB), not noise.

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08: freeze 17:46:22 MST; unit 17:47:02–17:48:13 MST; cluster 17:48:18–18:28:40 MST (19:48–20:28 EST; logs in UTC, `2026-12-09T00:48`–`01:28`) | not done |
| Node (CloudLab name and type) | `pc75` (hostname `node3`), 40 cores, 125 GiB RAM; session on `pc63`; node lock `jingsong-hbase-s4 o47` held by the coordinator throughout | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, 5.15.0-203-generic | |
| JDK (`java -version`) | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`); surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`O47U-JVM` line); master `-Xms2g -Xmx2g -XX:+UseG1GC` + Byteman 4.0.20 agent (`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/<arm>/master-cmdline.txt`) | |
| Maven | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0`, node `~/.m2` | |
| Local source copy | `copy-source.sh` → `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1/src` (`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/copy-source.log`); only the probe test added (one untracked file). Distribution copied from `/mydata/jingsong-s4-hbase/hbase-2.6.7` into `…-run1/cluster/hbase` (originals untouched) | |
| Case-file commit / harness commit | case `6a530f087` at HEAD `30de2bb38`; harness uncommitted (sha256 in `FREEZE.txt`) | |
| Storage for node data | `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1/` (local disk `/mydata`) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength-run1/` — `unit/` (Maven logs, surefire reports), `cluster/out/<arm>/` (master/RS/ZK logs and `.out`, GC log, full histograms, JMX samples, flood output), `cluster/*.log` (command logs). Trimmed after the run (source copy, distribution copy, data dirs, Byteman/Hold jars removed): **15 MB**. Nothing left running. | |

## 3. Runbook defects

None during run 1. The two defects found before the freeze (msginterval blocking master initialization; JDWP stall) were fixed
by audit amendments A9 and A6 before any reading. One harness change was also made before the freeze: `stop_all` stops the
RegionServer with `hbase-daemon.sh stop regionserver` after the master exits, because with a 150 s msginterval the RS notices a
cluster shutdown only once per interval (`HRegionServer` main loop sleeps one msginterval); it changes no observable.

## 4. Run 1

**Scope:** unit tier, arms W (discarded), U0–U5; cluster tier, arms C0, C1, C2, C3, P1, P2 (one full restart per arm, fresh
data). **Command log:** `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/unit/unit-run-run.log`, `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/unit/unit-run.out`, `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/cluster-run-arm-<arm>.log`, `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/cluster-arms.out`.

### 4.1 Readings

**Unit tier** (`MasterFifoRpcScheduler` subclass, every task a RegionServerReport carrying 1 MiB; RSReport handlers blocked on a gate;
`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/unit/lines-TestMasterFifoRsReportQueueCap.txt`, `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/unit/analyze-unit.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire `TestMasterFifoRsReportQueueCap` | Tests run 1, Failures 0, Errors 0 (16.9 s); `O47U-CHECK` PASS for U0–U5 | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/unit/org.apache.hadoop.hbase.ipc.TestMasterFifoRsReportQueueCap.txt` |
| Surefire `TestFifoRpcScheduler` (regression) | Tests run 1, Failures 0, Errors 0 (4.6 s) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/unit/org.apache.hadoop.hbase.ipc.TestFifoRpcScheduler.txt` |
| U0 key unset (30 / 10), H 3/1: accepted / rejected / counter / abq / inline / retained; `[B` Δ | 100 / 0 / 11 / 10 / 89 / 11; 11,534,512 B = 11 × 1,048,592 | `lines-…txt` `arm=U0` |
| U1 L = 20 | 20 / 80 / 20 / 19 / 0 / 20; 20,971,840 B = 20 × 1,048,592 | `arm=U1` |
| U2 L = 50 | 50 / 50 / 50 / 49 / 0 / 50; 52,429,600 B = 50 × 1,048,592 | `arm=U2` |
| U3 L = 80 | 80 / 20 / 80 / 79 / 0 / 80; 83,887,360 B = 80 × 1,048,592 | `arm=U3` |
| U4 L = 200 (control, not binding) | 100 / 0 / 100 / 99 / 0 / 100; 104,859,200 B = 100 × 1,048,592 | `arm=U4` |
| U5 key unset, H 1/3 (10 / 30) | 10 / 90 / 10 / 7 / 0 / 10 (3 held in handlers); 10,485,920 B = 10 × 1,048,592 | `arm=U5` |
| After release (all arms) | retainedAfter 0, counterAfter 0, `[B` back to baseline (Δ 0 B) | `lines-…txt` |
| Recorded only | `MemoryMXBean` Δ within 1.1 MB of `[B` Δ in this run; Total Δ within 12.5 kB of `[B` Δ | `lines-…txt` |

**Cluster tier** — k = retained calls; pending / rejected / answered from the client while the handler was held (`LOADEDLINE`);
qmax = max `numCallsInGeneralQueue` (1-s JMX polls between PLATEAU and RELEASE); Δ`[B` = median(L1–L3) − median(B1–B3) of
`jcmd GC.class_histogram`; bands from A8 (`hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/analyze-cluster.txt`; 67 bands, all PASS)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| all arms | — | scheduler line / allocator / warm-up | `handlerCount=3; maxQueueLength=M; rsReportHandlerCount=1; rsReportMaxQueueLength=R` as expected; `HeapByteBufAllocator`; warm-up 3 answered | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/<arm>/master-scheduler.txt`, `master-allocator.txt`, `flood-warm.out` |
| key unset (30 / 10) | C0 | pending / rejected / answered while held / qmax | 11 / 0 / 289 (inline) / 10 | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/C0/marks.txt`, `samples.txt` |
| | C0 | Δ`[B` | +24.03 MiB (band −1.0…36.2) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/C0/mem.txt` |
| L = 20 | C1 | pending / rejected (type) / answered / qmax | 20 / 280 (all "too many items queued ?") / 0 / 19 | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/C1/marks.txt`, `flood-main.out`, `samples.txt` |
| | C1 | Δ`[B` | +44.02 MiB (8.0…56.0) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/C1/mem.txt` |
| L = 80 | C2 | pending / rejected / answered / qmax; Δ`[B` | 80 / 220 / 0 / 79; +164.02 MiB (68.0…188.0) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/C2/` |
| L = 160 | C3 | pending / rejected / answered / qmax; Δ`[B` | 160 / 140 / 0 / 159; +324.02 MiB (148.0…364.0) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/C3/` |
| L = 1000 | P1 (control) | pending / rejected / answered / qmax; Δ`[B` | 300 / 0 / 0 / 299; +600.03 MiB (288.0…672.0) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/P1/` |
| L = 1000 + 64 MiB byte cap | P2 (control) | pending / rejected (type) / answered / qmax; Δ`[B` | 63 / 237 (all "is hbase.ipc.server.max.callqueue.size too small?") / 0 / 62; +128.02 MiB (51.0…150.6) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/P2/` |
| C1, C2, C3, P1 | slope | Δ`[B` on k | 1.9855 MiB per held call, intercept 5.06 MiB, R² 0.99998 (band 1.0–2.2) | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/analyze-cluster.txt` |
| all arms | after release | client FINAL; last JMX sample | pending 0, rejected + answered = 300, other 0; `numCallsInGeneralQueue` 0, `queueSize` 0 | `flood-main.out`, `samples.txt` |
| all arms | recorded only | held calls in the hold log; YouAreDead WARNs in the master log; Δ`[B` after release; `queueSize` while held | 1 `HOLD begin` per arm (the first flood call); 303 / 23 / 83 / 163 / 303 / 66 (= answered + 3 warm-up); +4.0 to +8.0 MiB; 1,048,656 B per held call (+0–172 B per arm) | `hold-lines.txt`, `master-youaredead-count.txt`, `mem.txt`, `samples.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: every arm ran with the configured operands (`maxQueueLength`/`rsRsreportMaxQueueLength` printed per arm
   match B2b) and the limit was passed in every arm but U4 (100 offered) [observed: `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/unit/lines-TestMasterFifoRsReportQueueCap.txt`];
   heap reading TLAB-free and GC-forced [observed: same, `O47U-JVM` Parallel GC]. Cluster: each arm's master printed the expected
   scheduler operands, used `HeapByteBufAllocator`, ran the Byteman agent, and the warm-up was answered [observed:
   `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous/run1/cluster/<arm>/master-scheduler.txt`, `master-allocator.txt`, `master-cmdline.txt`, `flood-warm.out`]; exactly one call was held
   per arm and all 300 flood calls were started [observed: `hold-lines.txt`, `marks.txt`]; 300 > every cap except P1. Valid.
2. **Readings.** Nothing unusual. Δ`[B` per held call is 2 MiB (+ one 4 MiB chunk) in every arm, as the audit predicted from the
   power-of-two cumulation buffer [observed: `mem.txt`; inferred: chunk/buffer sizes from `HeapByteBufAllocator` and netty's sizing].
   The pool kept 4–8 MiB after release in every arm (recorded only, A10) [observed: `mem.txt`].
3. **Matched row.** Unit B2g row 1 "U1–U3 retained = L, rejected = N − L, heap Δ ≈ L MiB": retained 20/50/80, rejected 80/50/20,
   `[B` Δ = L × 1,048,592 B [observed: `analyze-unit.txt`]; plus row 2 (U0: 11 retained, 89 inline, 0 rejected) and row 3 (U5: 10, not 33).
   Cluster B3g row (A8) "all bands hold, C1–C3 pending = L, Δ`[B` ∝ k, slope in band, P1 = 300": 20/80/160, slope 1.9855, P1 300
   [observed: `analyze-cluster.txt`]; plus the C0 row (11 retained, 289 answered inline).
4. **Excluded rows.** Unit: "retained > cap" — U1 20 ≤ 20, U2 50, U3 80; "equal regardless of L" — 20 ≠ 50 ≠ 80; "U4 < 100" — 100;
   instrument-miss Partial — every `[B` band held. Cluster: "≈ P1 value" — 20/80/160 ≪ 300; "same for C1–C3" — no; "P1 < 300 or
   flat" — 300, +600 MiB; "answered > 0 in C1–C3 while held" — 0; "P2 not ≈ 63" — 63; Partial — 0 bands missed [observed: the two analyze files].
5. **Observed vs. inferred.** Inferred: that the held calls' memory is their request frames (supported by the slope ≈ 2 MiB per
   1 MiB call matching the cumulation-buffer arithmetic, and by `queueSize` = k × 1,048,656 B); that only the first flood call was
   held (one `HOLD begin` line per arm); that no real RS report entered a window (pending = k exactly and WARN count = answered + 3).
6. **Deviations and gaps.** The stall mechanism differs from the filed one (A6, frozen before any reading), so the handler holds one
   call: k = 1 + queued, `numCallsInGeneralQueue` = k − 1 (A8). The after-release heap is recorded only (A10). Direct-memory frames
   (the master's default pooled-direct allocator) were not measured; the heap allocator was used as the case specified.
7. **Core question.** Yes: with `MasterFifoRpcSchedulerFactory`, the number of RegionServerReport calls the master holds — and the
   request memory they pin — follows `hbase.ipc.server.max.callqueue.length` exactly (k = L when set; parts 1, 3) and stops there
   with every extra call rejected (`CallQueueTooBigException`, parts 3, 4), while the same workload with the cap above the load holds
   all 300 calls (+600 MiB) (part 4). The key caps the resource. With the key unset and H_rs < H_call, the line-79 queue capacity
   (`rsRsreportMaxQueueLength` = 10 × H_rs) binds instead and overflow is run inline on the caller/event-loop thread, not rejected (U0, C0).

**Conclusion (one line):** unit — B2g row 1 (with rows 2, 3) — **confirmed**; cluster — B3g row (A8) "Confirmed — caps" (with the C0 row) — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the six `master-scheduler.txt` lines (30/10, 20/20, 80/80, 160/160, 1000/1000 ×2), `VALID` marks, `flood-warm.out` FINAL answered=3, the `O47U` operand fields |
| 2. Readings | yes | Re-read `mem.txt` of each arm (B/L/A medians) and computed Δ`[B` by hand for C1 (57,643,280 − 11,481,016 = 46,162,264 B = 44.02 MiB) and P1 (640,635,632 − 11,462,912 = 629,172,720 B = 600.03 MiB) |
| 3. Matched row | yes | `analyze-unit.txt` and `analyze-cluster.txt` VERDICT lines; `LOADEDLINE` of C1/C2/C3 (pending 20/80/160, rejCount 280/220/140) |
| 4. Excluded rows | yes | P1 `LOADEDLINE` pending 300; C1–C3 answered 0 while held; P2 rejBytes 237 with the byte-cap text in `flood-main.out` |
| 5. Observed vs. inferred | yes | `hold-lines.txt` one `HOLD begin` per arm; `master-youaredead-count.txt` = answered + 3; `samples.txt` `queueSize` 20,973,128 at C1 (= 20 × 1,048,656 + 8) |
| 6. Deviations and gaps | yes | A6/A8/A10 are in the frozen file (`case-amended.FROZEN.md`, sha256 above), written before 17:47:02 MST; no change after a reading |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | count follows L (both tiers), disallow branch seen (client exception text, `rejected`), real resource (`[B`) follows the count with the control moving |

### 5.2 Run 2?

**No** — 2026-12-08. Every band of both tiers held on the frozen scripts; the conclusion rests on observed counts and heap
readings, the inferred statements are supported by independent readings (part 5), and the result neither refutes the case nor
confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers settle).

**Claim tested (B1):** with `MasterFifoRpcSchedulerFactory`, the number of RegionServerReport calls the HMaster holds queued (and
their payload heap) rises with offered load only up to `min(maxQueueLength, H_rs + rsRsreportMaxQueueLength)`, then stays flat;
both limits come from `hbase.ipc.server.max.callqueue.length` when it is set, and from 10 × handler counts when it is unset; beyond
the cap calls are rejected (`:103`) or run inline (line 79).

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1, with rows 2 and 3) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row of A8, with the C0 row) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); U4 (100 retained, +100 MiB) and P1 (300 held, +600 MiB) show the
workload moves memory when the cap is above the load, and P2 shows the known byte cap binding at 63 calls with the same instruments.

**Feedback filed:** the case file's section D (in `case-amended.md`, for the coordinator to file with amendments A1–A10) —
results path, verdicts, outcome class. No section amended by the result (no refutation, no bypass).
