# hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous — stage-4 results  <!-- file: results/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md -->

> **Case:** [`hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 02:09:29 EST; unit tier 02:09:33–02:10:45 EST; cluster tier
> 02:11:23–02:21:10 EST; self-checked; no run 2.
> Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase and PE logs UTC = EST + 5 h.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps. Each capped round stopped at
> exactly ceil(C/h) rows with one `END` (unit tier, counted directly). In the cluster tier the RegionServer's largest request followed C
> at 1.02 / 4.09 / 16.35 MB for C = 1 / 4 / 16 MiB. With the cap lifted, the write buffer ended the round instead, at 65.4 MB. Under a
> 48 MiB client direct-memory ceiling the 16 MiB rounds completed and the lifted-cap round failed with `OutOfDirectMemoryError`.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 and A6. "§9b–§9e" means B2a–B2e or B3a–B3e, and the
> case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** This is HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file is
in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous/`](../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous/).
- Raw excerpts: `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous/run1/`.
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `e66a5b3e4`; repository HEAD `94111fb6e` at the freeze. sha256 as filed: `34d9befd8ea4332714c2e8c36b2ee11ce6c984cd6e2044ea5c4c98b87d4e3a00`. After the audit's amendments A1–A7 the whole-file sha256 is **`30d9088de933eb2bc58c646b4afa22e88010a04c0b69a456b2dee24b01f63f29`**, frozen **2026-12-08 02:09:29 EST** (07:09:29 UTC) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Only three things ran before the freeze: `HCalc`, a workload input (h from the pinned code, `run1/hcalc.txt`); `predict.py`, a source replay with no reading (`run1/predict.txt`); and a `test-compile` parse check of the patched test (`run1/precheck-test-compile.log`, BUILD SUCCESS). Section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous/`](../harness/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous/). Unit tier: `submitcap-snippet.java` (the filed B2e helper and tests plus the A2 `SubmitCapCountingController`, `CONF`/`ROUND`/`ENV` lines and the A3 assertions), appended to the local `TestAsyncProcess.java` by `apply-unit-patch.py` (resulting diff: `run1/unit/TestAsyncProcess-submitcap.diff`), and `unit-run.sh`. Cluster tier: `CapAdmin.java` (table set-up, A5) and `cluster-run.sh`. Both tiers: `predict.py` (the exact source replay behind A3/A6), `analyze.py` (the frozen bands) and `HCalc.java`. md5 sums at the freeze: `run1/harness-md5.txt`. Nothing changed after the freeze. The harness was uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): U1–U4 with C ∈ {1, 4, 16 MiB, 1 GiB} and the per-request caps lifted; U5 with C = 16 MiB and the per-request heap at its default (trace); U6 with all defaults, two servers. Cluster (B3): HBase 2.6.7 pseudo-distributed on local FS; `hbase pe` with a 64 MiB buffer and 20,000 Puts of 10,240 B. A–D: C ∈ {1, 4, 16 MiB, 1 GiB}. F: `-XX:MaxDirectMemorySize=48m`, C = 16 MiB and 1 GiB. E: two RegionServers, `randomWrite`, C = 4 MiB and 1 GiB. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the summed `Mutation.heapSize()` of one submit round, and the multi-RPC request that the client builds in direct memory and the RegionServer reads per call. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b/B3b: 1, 4 (default), 16 MiB and 1 GiB in both tiers; the default with all siblings at default in U6/E. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | The unit tier reads the operand (B2d names the gap). The cluster tier reads the RegionServer's request bytes per call (`RequestSize`, `receivedBytes`) and runs a binding check on client direct memory (F). NMT is named as a sampler that can miss short allocations (B3d). |
| A. Core question | usage driven to the limit and past it | Met | 32.6 MB per unit run (≥ 2·C at 16 MiB); 212 MB per cluster run, with a 64 MiB buffer above every C ≤ 16 MiB. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and the B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | The filed h ≈ 10.4 KB and "≈ 31 / ≈ 4" rounds were approximate, and U1/U5 were wrong (32 and 6, not 31 and 4). **Amended** (A2, A3, A6): exact values from the printed h and a replay of the source. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no Invalid or Not confirmed rows. **Amended** (A3, A6). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | The filed recorder saw only the rows a round took, not the `END` arm. **Amended** (A2): a delegating controller counts the `ReturnCode`s per submit. |
| B. Logic | alternative explanations and their controls | Met | U4/D (cap lifted), U5/U6/E (per-request masking), Δ`receivedBytes` conservation, idle baseline, `CONF` lines. |
| C. Specific | a human can follow it from the intro and §9a | Met | The Estimate line, A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed runbook used `$WORK`/`~` paths, `mvn install`, a full cluster build, and `start-hbase.sh` (needs ssh to localhost). **Amended** (A1, A4, A7). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Three gaps. Run E's `sequentialWrite` into a 2-region table sends each half of the keys to one server, so E could not show a cross-server total. The JMX cache timing was not stated. The table split policy was not set. **Amended** (A5: `randomWrite` with placed regions; 15 s JMX spacing; `DisabledRegionSplitPolicy`). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, the `~/.m2` 2.6.7 artifacts and the built distribution with `hbase-mapreduce-2.6.7-tests.jar` on `pc99`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 2 GiB per daemon, 1 GiB client; ≤ 2.5 GB of HFiles over the tier (`cluster-run.log`). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | Checked against the cited lines: `SimpleRequestController.java:80-85,137-138,166-193,213-222,317-345,408-437,470-518`, `AsyncProcess.java:194-217,228-326`, `BufferedMutatorImpl.java:99-150,188-208,261-313,425-501`, `AsyncRequestFutureImpl.java:245-246`, `NettyRpcDuplexHandler.java:71-101`, `CellBlockBuilder.java:72-79,125-166`, `PerformanceEvaluation.java:354-437,1800-1806,2085-2094,2400-2442,2572-2580`, `bin/hbase:184-186,700-702`, root `pom.xml:714-743,4813-4870`. All are as cited. TestAsyncProcess is `LargeTests`, so the filed `-PrunAllTests` is needed. |

**Retained copies counted before the freeze (A6).** The unit tier reads the checker's own operand, so no copy enters it. In the cluster
tier the banded quantity is the per-call request: the header and `MultiRequest` plus the cell block. Each 10,624-heap-byte Put is
10,296 B in the cell block (`run1/hcalc.txt`). The client builds that request once in a pooled Netty direct buffer, which grows by
reallocation from 16 KiB. That is why F expects about 2·S at the last growth step, and why F decides the client-memory part rather
than NMT. The Puts in the 64 MiB write buffer and the memstore copies are outside this cap by design (filed A4) and are not banded.
**Source-traced nondeterminism:** a decremented task counter can race with the next round (A2). That allowance was not needed: no round
in any run had a race `SKIP`. **Noise allowance:** none on counts. On bytes, a band of [0.95 C, C + 2h] covers the heap-to-wire ratio
(10,296 + < 200 B per Put against h = 10,624).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A4, A7) | Use node paths and a per-case source copy, with no `install` and no full build; use the distribution copy, start daemons with `hbase-daemon.sh`, and read surefire counts | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed paths and builds do not fit the node or would change the shared `~/.m2`; ssh to localhost fails |
| R2 (A2) | Use exact h = 10,616; add a delegating `SubmitCapCountingController` for direct `END` evidence; add `CONF`/`ENV`/`ROUND` lines; state the race allowance from source | Applied 2026-12-08 | The filed fallback rule, the disallow evidence, and confirming the configured limits from inside the run |
| R3 (A3, A6) | Exact per-round predictions and verdict rows; U5 as a trace check | Applied 2026-12-08 | Group B; bands only on quantities the claim needs (order-3 lesson) |
| R4 (A5) | E with `randomWrite`, regions placed one per RegionServer and the balancer off | Applied 2026-12-08 | With `sequentialWrite`, E cannot split a round across servers. This is a workload defect found in the source, not in a reading |
| R5 (A5) | Create the table through the Admin API with `DisabledRegionSplitPolicy`, and give PE `--splitPolicy` so it keeps the table; space JMX reads 15 s from each run | Applied 2026-12-08 | 206 MB per run is close to the 256 MiB first split; the JMX cache (order-10 lesson) |
| R6 | Estimate and A3.9: the filed "the submit cap … binds when the write buffer is larger than the cap" is right, but the default buffer (2 MiB) never lets it bind on `mutate()`; A3 could say so in one line | Left for stage 3 | Wording |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. The session node `pc63` is on EST; the node clock is MST = EST − 2 h; HBase logs are UTC. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665`), 32 cores, 125 GiB RAM, `/mydata` 753 GB local disk |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, the daemons, PE, `javac`, `jcmd` and `jstat` |
| Maven (`mvn -v`) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0 -PrunAllTests` |
| Local source copy | `copy-source.sh pc99:<R>/src` from `systems/hbase/source/` (`rel/2.6.7`) at repository `94111fb6e`. Distribution: a copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, Hadoop 3.4.3 client jars, `hbase-shaded-netty-4.1.14`). |
| Case-file commit / harness commit | `e66a5b3e4` (as filed) plus amendments A1–A7 (uncommitted; frozen sha256 in §1) / harness uncommitted |
| JVMs | Surefire: `maxHeap=2051014656`, PS Scavenge / PS MarkSweep (`run1/unit/unit-lines.txt`, ENV). Daemons (ZooKeeper, HMaster, both RegionServers): `-Xmx2G -XX:+UseConcMarkSweepGC`. PE: `-Xmx1g -XX:MaxDirectMemorySize=512m -XX:NativeMemoryTracking=summary` (A–D, E) or `-Xmx1g -XX:MaxDirectMemorySize=48m` (F). The later `-Xmx1g` overrides the `-Xmx2G` that `HBASE_HEAPSIZE` adds (`run1/cluster/cluster-run.log`, "PE wrapper" lines). |
| Storage for node data | `/mydata` local disk; ports 2181/16000/16010/16020/16021/16030/16031 were free at the start |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-run1/`, trimmed to 1.3 MB: `unit/` (surefire reports, mvn logs), `cluster/{out,logs,conf,pids,probe}`, `harness/`, `hcalc/`. The small files are copied to `run1/` here. |

## 3. Runbook defects

None. Every step ran as written in the frozen file, and neither tier was restarted.

## 4. Run 1

**Scope:** the unit tier (6 tests, U1–U6) and the cluster tier (A, B, C, D, F16, F1G, E4, E1G). **Command logs:**
`hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous/run1/unit/unit-run-run.log` and
`hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous/run1/cluster/cluster-run.log`. `harness/analyze.py`
checked the readings against the frozen bands; its output is in `run1/unit/readings-unit.txt` and `run1/cluster/readings-cluster.txt`.

### 4.1 Readings

**Unit tier.** h = 10,616 B, T = 32,612,352 B. Surefire: `Tests run: 6, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/mvn-test.log`).
Values come from `run1/unit/unit-lines.txt`. Band checks: V 42/42, T 4/4 (`run1/unit/readings-unit.txt`). No round in any run had `SKIP` > 0
except U5, where the per-request cap SKIPs as predicted. So no race occurred, and every run equals A3's exact replay.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| ENV | java 1.8.0_514, maxHeap 2,051,014,656, PS Scavenge / PS MarkSweep | `run1/unit/unit-lines.txt` |
| `CONF` (every run) | The live controller is `SubmitCapCountingController` and holds the configured `maxHeapSizeSubmit` / `maxHeapSizePerRequest` / `maxRowsPerRequest`. Example: U1 1,048,576 / 1,073,741,824 / 1,000,000; U6 4,194,304 / 4,194,304 / 2,048. | same |
| U1 (C = 1,048,576) | 32 rounds (pred 32). Each of 31 rounds: 99 rows, 1,050,984 B ∈ [C, C+h), END = 1. Last round: 3 rows, END = 0. | same |
| U2 (4,194,304) | 8 rounds (pred 8). Each of 7 rounds: 396 rows, 4,203,936 B, END = 1. Last round: 300 rows. | same |
| U3 (16,777,216) | 2 rounds (pred 2): 1,581 rows, 16,783,896 B, END = 1; then 1,491 rows, END = 0. | same |
| U4 (1 GiB; control) | 1 round = T (3,072 rows, `sn` 21,741,568 / `sn2` 10,870,784), END = 0 | same |
| U1–U4 scaling | Max round heap 1,050,984 / 4,203,936 / 16,783,896 / 32,612,352 | `run1/unit/readings-unit.txt` |
| U5 (C = 16 MiB, per-request 4 MiB; trace) | 6 rounds (pred 6): 790 / 790 / 629 / 395 / 395 / 73 rows. Each server ≤ 4,193,320 per round. END = 0 in every round. Max round 8,386,640 < C. | `run1/unit/unit-lines.txt` |
| U6 (all defaults, 2 servers) | 8 rounds (pred 8). Each of 7 rounds: 396 rows, 4,203,936 B, END = 1, split `sn` 2,802,624 / `sn2` 1,401,312 (both < 4 MiB). Last round: 300 rows. | same |
| Σ rounds = T; rounds = submits; nothing sent before `flush()` | Held in all 6 tests (in-test assertions; 0 failures) | `run1/unit/mvn-test.log` |

**Cluster tier.** h = 10,624; 20,000 Puts per run. Files are under `run1/cluster/`. Band checks: V 29/29, T 5/5 (`readings-cluster.txt`). In the
idle 30 s before the runs, Δ`RequestSize_num_ops` and Δ`receivedBytes` were both 0 (`idle-16030.txt`). Δmulti is the change in
`rpcMultiRequestCount` between the `BEFORE` and `AFTER` reads (`<run>.jmx`). "Max" is the largest polled `RequestSize_max` (`<run>.poll`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| C = 1 MiB | A | Δmulti / max `RequestSize` / Δ`receivedBytes` | 203 (pred 203) / 1,024,350 B (0.977 C; band [996,147, 1,069,824]) / 206,941,377 | `A.jmx`, `A.poll` |
| C = 4 MiB | B | same | 51 (pred 51) / 4,087,035 (0.974 C) / 206,939,875 | `B.jmx`, `B.poll` |
| C = 16 MiB | C | same | 13 (pred 13) / 16,348,230 (0.974 C) / 206,940,865 | `C.jmx`, `C.poll` |
| C = 1 GiB (control) | D | same | 4 (pred 4) / 65,361,969 (0.974 W; band [63,753,421, 67,130,112]) / 206,941,099 | `D.jmx`, `D.poll` |
| A–D | — | max ratios; bytes per action at the max | B/A 3.990, C/B 4.000, D > C. Every run has 10,347.0 B per action at its max (cell block 10,296 + 51 B). | `readings-cluster.txt` |
| C = 16 MiB, 48 MiB direct | F16 | exit / rows / `OutOfDirectMemoryError` / Δmulti / max | 0 / 20,000 / 0 / 13 / 16,348,230 | `F16.pe.log`, `F16.jmx` |
| C = 1 GiB, 48 MiB direct | F1G | exit / rows / `OutOfDirectMemoryError` / Δmulti | 255 / not finished / 12 lines, `failed to allocate 4194304 byte(s) of direct memory (used: 46137755, max: 50331648)` on the round of `6317ops`, then `RetriesExhaustedWithDetailsException: Failed 6317 actions` after 153 s / 0 (nothing reached the RegionServer) | `F1G.pe.log`, `F1G.jmx` |
| C = 4 MiB, 2 RS, `randomWrite` | E4 | per RS: Δmulti / max `RequestSize` / Δbytes | 16030: 51 / 2,379,833 / 103,969,810. 16031: 51 / 2,297,085 / 102,976,927. Band: max ≤ 3,355,443 = 0.8 C. | `E4.jmx`, `E4.poll` |
| C = 1 GiB, 2 RS, `randomWrite` | E1G | same | 16030: 26 / 4,076,752 / 103,761,172. 16031: 26 / 4,076,842 / 103,183,291. Band [3,853,793, 4,215,552]: the per-request cap, 394 rows per server. | `E1G.jmx`, `E1G.poll` |
| client direct memory, NMT `Internal` committed (recorded only) | A / B / C / D / E4 / E1G | peak − first sample | 19.6 / 27.8 / 31.9 / 146.6 / 31.9 / 31.9 MB (30–42 samples) | `<run>.nmt`, `readings-cluster.txt` |
| client heap, `jstat` (recorded only) | A–E1G | max old-gen used | 137 / 80 / 115 / 22 / 118 (F16) / 82 (F1G) / 138 / 129 MB: no order with C | `<run>.jstat` |
| all | validity | Every run except F1G (as predicted) exited 0 after 20,000 rows with 0 retry or exception lines. No RegionServer pushback line and 0 `ERROR` in either RegionServer log. Region placement before E4 and E1G: `''` → 16020, `00000000000000000000010000` → 16021. Both creates had put the regions on the opposite servers, and `CapAdmin` moved them back. | `*.pe.log`, `cluster-run.log`, `admin-create2-*.out` |
| all | teardown | `java left: []`, `ports left: []` | `cluster-run.log` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity:** valid. All 6 tests ran and passed [observed: `run1/unit/mvn-test.log`]. The surefire JVM is JDK 8 with 2 GB and Parallel
   GC [observed: ENV line]. Every run's live controller holds the configured limits, so the caps lifted in U1–U4 really were lifted and U6
   ran on the defaults [observed: `CONF` lines]. h = 10,616, as frozen [observed: `SUBMITCAP` lines].
2. **Readings:** nothing unusual. All 42 V and 4 T checks hold, and every run equals A3's exact replay round by round; no race `SKIP`
   occurred [observed: `run1/unit/readings-unit.txt`].
3. **Matched row (A3):** "Confirmed — caps". Every END round of U1–U3 and U6 is exactly r·h, which lies in [C, C+h). Every END = 0 round
   is the last one, and each run has R−1 END rounds. The max round heap rises 1.05 → 4.20 → 16.78 → 32.61 MB. U4 is one round equal to T.
   U6's END rounds hold rows for both servers [observed: `unit-lines.txt`].
4. **Excluded rows:** *Refuted*: no round reached C + h, every U1–U3 run has END rounds, and the max rises with C. *Not confirmed*: there
   is no non-last round below C. *Invalid*: U4 is one round, Σ = T, rounds = submits, and the `CONF` lines match [observed: same].
5. **Observed vs. inferred:** nothing the verdict needs is inferred. The `END` arm of `SubmittedSizeChecker` is the only checker that can
   return END in these runs (the per-request checkers only SKIP, `SimpleRequestController.java:470-518`), and the END returns are counted
   directly.
6. **Deviations and gaps:** `SubmitCapCountingController` wraps the real controller and only counts (A2). No RPC is sent (named in
   B2d). U5, the trace check, held exactly.
7. **Core question:** every round stops at the first row after its summed heap reaches C, so the overshoot is less than one Put. The
   round follows C ×4 per step, and only the `END` arm ends it. With C lifted, one round takes the whole buffer. With two servers under
   the defaults, the submit cap ends each round at 4.2 MB, split 2.8 / 1.4 MB between the servers. **The constraint caps the submitted
   heap per round.**

**Conclusion (one line):** A3 row "Confirmed — caps", confirmed.

**Cluster tier**

1. **Validity:** valid. ZooKeeper, HMaster and one RegionServer came up with `-Xmx2G` and CMS, and the second RegionServer joined for E
   [observed: `cluster-run.log`]. The daemon `hbase-site.xml` has no `hbase.client.max.*` key ("client keys under test in daemon conf: 0";
   [observed: `run1/cluster/hbase-site.xml`]). PE's JVMs carried the frozen `HBASE_PE_OPTS` [observed: "PE wrapper" lines]. Every run except
   F1G finished 20,000 rows with no retry or exception line, and no RegionServer pushback or `ERROR` was logged [observed: `*.pe.log`,
   `cluster-run.log`]. All data arrived: Δ`receivedBytes` was 206.94 MB in every 20,000-Put run, whatever C, and summed over both
   RegionServers in E [observed: `*.jmx`].
2. **Readings:** every V and T band holds (29/29, 5/5) [observed: `readings-cluster.txt`]. Two points are worth noting:
   - The bytes per action at each run's max are identical (10,347.0), so the max is one full round of exactly r Puts.
   - F1G's failure message names the 6,317-op round that A6 predicted for the buffer-ended round. Its Netty counter reads used
     46,137,755 of 50,331,648 B when it asked for the next 4 MiB.
3. **Matched row (A6):** "Confirmed — caps".
   - A–C: Δmulti is exactly 203 / 51 / 13, so every round took ceil(C/h) Puts until the end. The max requests are 1.02 / 4.09 / 16.35 MB,
     each in [0.95 C, C+2h], with ratios 3.99 and 4.00.
   - D: 4 rounds with a max of 65.36 MB, far above C's, so the buffer ends the round once the cap is lifted (positive control).
   - Conservation holds in every run.
   - F: the 16 MiB rounds complete under a 48 MiB direct-memory ceiling, and the lifted-cap round fails on direct memory.
   - E: with two RegionServers at C = 4 MiB, each server's largest request is 2.38 / 2.30 MB and both see all 51 rounds; at C = 1 GiB
     each server's request is 4.08 MB (the per-request cap). So the submit cap is a total across servers.

   [observed: `A–D.jmx/.poll`, `F16.pe.log`, `F1G.pe.log`, `E4.*`, `E1G.*`]
4. **Excluded rows:** *Refuted*: the A–C maxima rise with C and stay ≤ C + 2h, and E4's maxima are ≤ 0.8 C. *Not confirmed*: every
   count is exact and every lower bound is met; F16 passed and F1G failed; both E rows hold. *Invalid*: D is above C, conservation holds,
   no run was invalid, and every JMX read returned values [observed: `readings-cluster.txt`].
5. **Observed vs. inferred:**
   - (a) [inferred] Each A–C call is one round of r Puts. This rests on one region on one RegionServer, where `submitMultiActions` sends
     one call per server, and on Δmulti = ceil(N/r) with 10,347.0 B per action at the max in every run.
   - (b) [inferred] Each round stops at r because of the `END` arm. With the per-request caps at 1 GiB and 1 M rows, no other checker
     can stop a round at r, and the unit tier counted the END returns directly for the same code.
   - (c) [inferred] F's outcome is due to the round size. The client and workload are identical, only C differs, and the error is the
     shaded Netty direct-memory counter while the 6,317-op request was being built.
6. **Deviations and gaps:**
   - The NMT `Internal` peak rises with C (19.6 / 27.8 / 31.9 / 146.6 MB). It has a floor of about 20 MB of retained pool chunks, so it
     is not proportional at small C. It is recorded only, as A6 says.
   - The client heap (`jstat`, 1-s samples) shows no order with C, as expected (A4 of the filed file).
   - The polled `RequestSize_max` is formally a lower bound, but it equals r × 10,347 in every run.
7. **Core question:** usage follows C. The request bytes per round are 0.974–0.977 × C at 1, 4 and 16 MiB at the RegionServer, never
   above C + one Put. With C lifted, the same client sends 65 MB rounds that the buffer ends. A 48 MiB client direct-memory ceiling
   holds 16 MiB rounds but not the lifted-cap round. **The constraint caps the per-round multi-RPC request bytes of a `BufferedMutator`,
   on the client's direct memory and on the RegionServer, summed across servers.**

**Conclusion (one line):** A6 row "Confirmed — caps", confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/mvn-test.log` (Tests run 6, F 0, E 0), the ENV and CONF lines, and `run1/cluster/cluster-run.log`: daemons up with `-Xmx2G`, 0 pushback, 0 ERROR, java and ports left empty. Also re-read `run1/cluster/hbase-site.xml` (no client key under test), the "PE wrapper" JVM flags, and the `Finished … for 20000 rows` line in every pe.log except F1G's. |
| 2. Readings | yes | `analyze.py` re-parses every raw file and computes each band from the frozen constants, so no number in §4.1 is typed by hand. I re-read the 57 `ROUND` lines (32+8+2+1+6+8) and the raw `BEFORE`/`AFTER` lines of every run. |
| 3. Matched row | yes | Each conjunct of A3's and A6's Confirmed rows was checked against a cited file; U5 also held. |
| 4. Excluded rows | yes | Every Refuted, Not confirmed and Invalid row of A3 and A6 has a reading that excludes it (§4.2 part 4). |
| 5. Observed vs. inferred | yes | (a) Δmulti = 203/51/13/4 and 10,347.0 B per action at every max (`readings-cluster.txt`). (b) The `CONF` lines of the unit tier and the per-request values passed in A–D (`cluster-run.log` "===" lines). (c) The F1G pe.log names `6317ops` and the Netty counter; F16 has 0 such lines. |
| 6. Deviations and gaps | yes | None of NMT, jstat or the polled-max lower bound changes a band. The frozen copy `run1/case-amended.FROZEN.md` holds the same A3/A6 text that `analyze.py` implements (re-read). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | The ceiling follows the knob (exact round counts, ×4 bytes). Disallow evidence: END counts in the unit tier, and stops at r with rows left in the cluster tier. Real resource: the RegionServer's per-call bytes, and the F binding check on client direct memory. Positive control: U4 and D follow the buffer. Cross-server total: U6 and E. |

### 5.2 Run 2?

**No** (2026-12-08). Every reading equals an exact or banded prediction, and the three inferred statements are backed by equalities in the
raw files and by the unit tier's direct END counts. The result confirms the case and claims no bypass. The sibling case (order 10, the
same key read at `canTakeRow`) found the same per-round sizes on the same node with an independent harness.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps): both tiers are Confirmed — caps.

**Claim tested (B1):** for a `BufferedMutator` whose write buffer is larger than `hbase.client.max.submit.heapsize = C`, every flush round
puts at most C plus one row of `Mutation.heapSize()` in flight, summed over all servers, and the rounds follow one another. So each multi
RPC, as seen by the client's direct memory and the RegionServer's request size, grows with C and stays within about [0.95·C, C + 2 rows]
when the per-request caps do not bind. Raising C to 1 GiB makes a round as large as the whole write buffer.
"Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row as amended A3 / A6) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps**: every round equals the exact replay; one `END` per full round, at r·h ∈ [C, C+h); U4 is one round = T; U6 ends rounds at C across two servers | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps**: per-round requests are 0.974–0.977 × C at 1, 4 and 16 MiB, with exact round counts; 65.4 MB with the cap lifted; 16 MiB rounds pass and the lifted-cap round fails under 48 MiB direct memory; with two RegionServers each server's share is about C/2 | caps | run 1 + self-check | 2026-12-08 |

**Findings beyond the verdict.**
- **The cap bounds the client's direct memory, at about 2× the round.** The cell block starts at 16 KiB
  (`hbase.ipc.cellblock.building.initial.buffersize`) and grows by Netty reallocation, so a round of S bytes needs about 2·S of direct
  memory at its last growth step. The NMT peak was 146.6 MB for 65.4 MB rounds (D) and 31.9 MB for 16.3 MB rounds (C). F1G failed
  asking for 4 MiB with 46.1 of 48 MiB in use. This is a documentation candidate: the memory a round costs the client is about twice C.
- **A round too big for direct memory fails whole.** The client retried the same 6,317-op round 16 times over about 150 s, then raised
  `RetriesExhaustedWithDetailsException`, and no byte reached the RegionServer. Lowering C would have let the same data through
  (F16).
- **Masking and binding of the default, in the unit tier.** With the per-request heap at its 4 MiB default and C = 16 MiB, no `END` fires,
  each server's request stops at 395 rows (4,193,320 B), and the submit cap never binds (U5). With all defaults and two servers, the
  submit cap binds first: 396 rows per round, split 2.80 / 1.40 MB (U6). The cluster tier's E shows the same thing between two
  RegionServers.
- **Heap vs wire.** C is measured in heap units. A 10,624-heap-byte PE Put is 10,347 bytes on the wire, so each capped request is
  0.974–0.977 × C.
- **Design lesson (run E).** PE `sequentialWrite` into a pre-split table sends each half of the keys to one region, so a cross-server
  test needs `randomWrite` (A5).

**Feedback filed:** the case file's section D "Stage-4 feedback" is written in `case-amended.md`, for the coordinator to file with the
amendments A1–A7. No section of the claim is refuted; R6 is left for stage 3.
