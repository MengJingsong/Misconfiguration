# hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous — stage-4 results  <!-- file: results/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md -->

> **Case:** [`hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 02:35:21 EST; unit tier 02:35:25–02:36:15 EST; cluster tier
> 02:36:29–02:44:37 EST; self-checked; no run 2.
> Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, PE and surefire logs UTC = EST + 5 h.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps only on some paths (bypass).
> Every BufferedMutator request to one server held exactly floor(L/h) rows, with the per-request checker's own SKIPs counted directly
> (unit, 2 RegionServers: Mmax = 62,016 / 258,400 / 1,043,936 / 4,186,080 B for L = 64 KiB … 4 MiB). The RegionServer's largest request
> followed L at 0.964–0.973 L for L = 256 KiB / 1 / 4 / 16 MiB. `Table.put(List)` was not checked: 16.1 MB (unit) and 10.1 MB (cluster)
> requests at L = 64 / 256 KiB.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 and A6. "§9b–§9e" means B2a–B2e or B3a–B3e, and the
> case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** This is HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file is
in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous/`](../harness/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous/).
- Raw excerpts: `hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous/run1/`.
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `e66a5b3e4`; repository HEAD `94111fb6e` at the freeze. sha256 as filed: `d6ed38e826ee1069bf20887344674f461f9a33d899a9a17f0b6c6898a82abaee`. After the audit's amendments A1–A7 the whole-file sha256 is **`34d440e8387214ec467a1fa8fa70f4bdd59112b5c6f27860043402f15e43e76d`**, frozen **2026-12-08 02:35:21 EST** (07:35:21 UTC) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Only two things ran before the freeze: `HCalc`, a workload input (h and cell-block bytes from the pinned code, `run1/hcalc.txt`), and a `test-compile` parse check of the two test files (`run1/precheck-test-compile.log`, BUILD SUCCESS). Section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous/`](../harness/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous/). Unit tier: `RecordingRequestController.java` (the filed wrapper plus the A2 `SKIPS` attribution through a shadow `RequestHeapSizeChecker`), `TestPerRequestHeapSizeCap.java` (B2e as amended A2/A3, mini cluster with 2 RegionServers), `unit-run.sh`. Cluster tier: `cluster-run.sh`. Both: `HCalc.java`, `analyze.py` (the frozen bands), `amend.py` (writes A1–A7 into the case copy). md5 sums at the freeze: `run1/FREEZE.txt`. Nothing changed after the freeze. The harness was uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): mini cluster (1 master, 2 RegionServers, MiniDFS), table split at `m` with one region per server; `BufferedMutator` (64 MiB buffer) `mutate(3200 Puts)` + `flush()` at L ∈ {64 KiB, 256 KiB, 1 MiB, 4 MiB (default)}; L = 4096 with 400 Puts (first-row rule); `Table.put(List)` at L = 64 KiB (ALL path). Cluster (B3): HBase 2.6.7 pseudo-distributed on local FS, one RegionServer, `hbase pe sequentialWrite 8` (8 threads, 10,000 Puts of 10,000 B each, 64 MiB buffer) at L ∈ {256 KiB, 1, 4, 16 MiB}; controls: ALL path (`--autoFlush=true --multiPut=1000`, L = 256 KiB) and write buffer 2 MiB at L = 16 MiB. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the summed `Mutation.heapSize()` of one per-server request in a submit round, and that request's wire bytes, which the client serialises and the RegionServer reads into one buffer per call. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: 4 KiB, 64 KiB, 256 KiB, 1 MiB, 4 MiB (default); B3b: 256 KiB, 1, 4 (default), 16 MiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit: the operand (`ROUNDS`) and the client's per-call request bytes (`reqHist`). Cluster: the RegionServer's per-call `RequestSize` and the in-flight `queueSize` (B2d/B3d name the gaps). |
| A. Core question | usage driven to the limit and past it | Met | Unit: 33 MB per run, at least 4·L for every L; cluster: 830 MB per run, the 64 MiB buffer above every L. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | The filed h ≈ 10,350 and the cluster family `info` were approximate or wrong. **Amended** (A3, A5, A6): exact h = 10,336 (unit) and 10,384 (PE, family `info0`), exact k, Mmax and per-L bands. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no Partial/Invalid mapping. **Amended** (A3, A6). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | The filed wrapper recorded only INCLUDEd rows, so the disallow arm was inferred from row counts. **Amended** (A2): every SKIP is attributed to the per-request heap checker or to another checker by a shadow checker fed the same inputs. |
| B. Logic | alternative explanations and their controls | Met | Submit/rows limits lifted, ALL-path contrast in both tiers, buffer control (B3), 2 RegionServers (B2), row counts, idle baseline. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed runbook used `mvn install`, a full cluster build, `start-hbase.sh` (ssh to localhost fails on these nodes) and `-DargLine` (would replace HBase's whole surefire argLine). **Amended** (A1, A4). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | `truncateTable` re-assigns regions (could put both on one server); 830 MB per run passes the 256 MiB first split; JMX names and the 10-s refresh were not stated. **Amended** (A2, A5). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, the `~/.m2` 2.6.7 artifacts and the built distribution (with `hbase-mapreduce-2.6.7-tests.jar`) on `pc99`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: 33 MB per run in a 3 GiB fork; cluster: 2 GiB per daemon, 2 GiB client holding 8 × 64 MiB buffers, ≈ 5 GB of HFiles and WAL over the tier on 688 GB free. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `SimpleRequestController.java:60-66,124-134,166-193,213-222,457-528`, `AsyncProcess.java:211-216,228-326`, `BufferedMutatorImpl.java:97,151-156,168,189-207,288-313`, `HTable.java:467,502,584-594`, `RequestControllerFactory.java:37-41`, `MetricsConnection.java:200-225,552`, `NettyRpcDuplexHandler.java:83-106`, `KeyValueCodec.java:58-62`, `CallRunner.java:69,148`, `RpcServer.java:463-474`, `PerformanceEvaluation.java:143-147,488-517,1800-1806,2384-2440,2572-2580,2670`, root `pom.xml:705-743`. All as cited (the file's `HTable.java:502` is inside `batch`, which `put(List)` at `:584-594` calls). |

**Retained copies counted before the freeze (A3, A6).** The unit tier bands the checker's operand and the bytes of each Multi
request the client writes (`NettyRpcDuplexHandler.java:83-106`: header + `MultiRequest` + cell block), and sets no heap band,
so no client copy enters a band. The cluster tier bands the RegionServer's per-call request size; the server reads each call
into one buffer and counts it once in `queueSize` until the call ends (`CallRunner.java:69,148`). The client's write buffer and
the memstore are outside this key by the file's own A4 and are not banded. **Source-traced nondeterminism:** a round can find a
region still counted busy (task counter decremented after the actions complete), which adds rounds with fewer rows; rounds are
banded only from below and such SKIPs are recorded as `otherSkip`. **Noise allowance:** none on exact counts; on bytes the lower
bound is the cell block alone (10,035 / 10,056 B per Put) and the upper L + 4096 covers the header and the per-action protobuf
(h exceeds the cell bytes by 301 / 328 B per Put). In the cluster tier other RegionServer calls are KB-scale and cannot move a
run's maximum into or past its band.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A4, A7) | Node paths, per-case source copy, no `install` and no full build; `-Dsurefire.Xmx=3g` instead of `-DargLine`; daemons with `hbase-daemon.sh`; read surefire counts | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed builds would overwrite the shared `~/.m2`; ssh to localhost fails; `-DargLine` drops HBase's test flags |
| R2 (A2) | SKIP attribution by a shadow `RequestHeapSizeChecker`; `CONF` lines from the live controller; re-create and place the table before every run (balancer off, `DisabledRegionSplitPolicy`) | Applied 2026-12-08 | Direct disallow evidence (group B); `truncateTable` can co-locate the regions |
| R3 (A3, A6) | Exact h, k, Mmax and wire bands; verdict words; rounds banded from below only; `queueSize` one-sided only | Applied 2026-12-08 | Group B; bands only on quantities the claim needs (order-3 lesson); task-count race and the 10-s metric refresh are in the source |
| R4 (A5) | PE family `info0`; `--splitPolicy=DisabledRegionSplitPolicy`; JMX names and 1-s polling with a 30-s tail | Applied 2026-12-08 | Wrong family name; 830 MB per run passes the first split (lesson of orders 5–6) |
| R5 | The Estimate's "first row always taken" and "retries regroup without the check" are not exercised by the cluster tier (no retries expected); a design that forces a region move mid-round would test the retry bypass | Left for stage 3 | Not needed for the verdict |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. The session node `pc63` is on EST; the node clock is MST = EST − 2 h; HBase and surefire logs are UTC. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665`), 32 cores, 125 GiB RAM, `/mydata` 753 GB local disk (688 GB free) |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire, the daemons, PE and `jstat` |
| Maven (`mvn -v`) | Apache Maven 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:<R>/src` from `systems/hbase/source/` (`rel/2.6.7`) at repository `94111fb6e`. Distribution: a copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, Hadoop 3.4.3 client jars). |
| Case-file commit / harness commit | `e66a5b3e4` (as filed) plus amendments A1–A7 (uncommitted; frozen sha256 in §1) / harness uncommitted |
| Storage for node data | `/mydata` local disk; ports 2181/16000/16010/16020/16030 free at the start |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest-run1/` (trimmed after the run to 3.2 MB: the source copy, distribution copy and HBase data were deleted; checked 02:47 EST: no java process, nothing on 2181/16000/16010/16020/16030, no helper process): `unit/` (surefire reports, mvn logs), `cluster/{out,logs,conf,pids}`, `harness/`, `hcalc/`. The small files are copied to `run1/` here. |

## 3. Runbook defects

None. Every step ran as written in the frozen file, and neither tier was restarted.

## 4. Run 1

**Scope:** the unit tier (3 tests: `capFollowsL` with L = 64 KiB, 256 KiB, 1 MiB, 4 MiB; `firstRowOvershoot` with L = 4096;
`allPathBypasses`) and the cluster tier (L = 256 KiB, 1, 4, 16 MiB; ALL-path control; 2 MiB buffer control). **Command logs:**
`hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous/run1/unit/unit-run-run.log` and
`hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous/run1/cluster/cluster-run.log`.
`harness/analyze.py` checked the readings against the frozen bands: `run1/unit/readings-unit.txt` and `run1/cluster/readings-cluster.txt`.

### 4.1 Readings

**Unit tier.** h = 10,336 B in every run. Surefire: `Tests run: 3, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/mvn-test.log`).
`CHECK` lines: 45 of 45 PASS (`run1/unit/readings-unit.txt`). Values from `run1/unit/unit-lines.txt` (`RUN`, `ROUND`, `CONF`, `PLACE` lines).
No round in any run had `otherSkip` > 0, so no task-count race occurred and every round count equals ceil(rows per server / k).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| ENV | java 1.8.0_514, maxHeap 2,863,661,056 (`-Xmx3g`), PS Scavenge / PS MarkSweep, 2 live RegionServers | `run1/unit/unit-lines.txt` |
| `CONF` (each BufferedMutator run) | live controller `RecordingRequestController` with `maxHeapSizePerRequest` = L, `maxHeapSizeSubmit` = 1,073,741,824, `maxRowsPerRequest` = 1,000,000, buffer 67,108,864, metrics on | same |
| `PLACE` (each run) | region `''` on port 33523, region `m` on port 34689 (2 distinct servers) | same |
| L = 65,536 | k = 6: 267 rounds (pred ≥ 267); Mmax 62,016 (= 6h); max rows 6; heapSkip 425,068; 534 Multi RPCs; wireMax 60,496 (band [60,210, 69,632]); roundsBeforeFlush 0; rows 3200 | same |
| L = 262,144 | k = 25: 64 rounds; Mmax 258,400; max rows 25; heapSkip 100,800; 128 RPCs; wireMax 251,769 ([250,875, 266,240]); rows 3200 | same |
| L = 1,048,576 | k = 101: 16 rounds; Mmax 1,043,936; max rows 101; heapSkip 23,760; 32 RPCs; wireMax 1,016,934 ([1,013,535, 1,052,672]); rows 3200 | same |
| L = 4,194,304 (default) | k = 405: 4 rounds (405, 405, 405, 385 rows per server); Mmax 4,186,080; heapSkip 4,740; 8 RPCs; wireMax 4,077,634 ([4,064,175, 4,198,400]); rows 3200 | same |
| scaling | k 6 → 25 → 101 → 405; Mmax and wireMax strictly increase (wireMax ratios 4.16, 4.04, 4.01) | same |
| L = 4,096, N = 400 (first-row rule) | 200 rounds of 1 row per server; Mmax = h = 10,336 > L; heapSkip 39,800 (round 0: 199 per server); 400 RPCs; wireMax 10,158 ([10,035, 14,432]); rows 400 | same |
| ALL path, L = 65,536 (`Table.put(List)`) | 0 checker rounds (`ROUNDS` empty); 2 Multi RPCs; wireMax 16,108,896 (≥ 16,056,000; 246 L); rows 3200 | same |
| wire bytes per action (recorded) | 10,068–10,083 B per Put at the max of each capped run (cell block 10,035 B + ≈ 33 B), below h = 10,336 | derived from `RUN` lines |

**Cluster tier.** h = 10,384; 80,000 Puts per run (8 threads × 10,000). Files under `run1/cluster/`. Band checks: 25/25 PASS
(`readings-cluster.txt`). Idle 30 s before the runs: Δ`RequestSize_num_ops` 0, Δ`receivedBytes` 0 (`idle.txt`). "Max" is the largest
polled `RequestSize_max` (`<run>.poll`); Δmulti and Δbytes are `AFTER` − `BEFORE` (`<run>.jmx`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| L = 256 KiB | L262144 | max `RequestSize` / band / Δmulti / Δbytes / `queueSize` max / exit, count | 252,746 B (0.964 L; [222,822, 266,240]) / 3,200 (= 80,000/25) / 808,805,257 / 0 / 0, 80,000 | `L262144.poll`, `.jmx` |
| L = 1 MiB | L1048576 | same | 1,010,695 (0.964 L) / 800 / 808,565,841 / 0 / 0, 80,000 | `L1048576.*` |
| L = 4 MiB (default) | L4194304 | same | 4,073,091 (0.971 L) / 200 / 808,561,441 / 0 / 0, 80,000 | `L4194304.*` |
| L = 16 MiB | L16777216 | same | 16,322,775 (0.973 L) / 63 (56 rounds + 7 rejected and resent) / 883,255,711 / 16,322,775 (≤ 134,250,496) / 0, 80,000 | `L16777216.*` |
| scaling | — | ratio of successive maxima | 3.999, 4.030, 4.008 (band [3.7, 4.3]) | `readings-cluster.txt` |
| bytes per action at the max | — | max / k | 10,109.8 / 10,107.0 / 10,107.0 / 10,107.0 B (cell 10,056 + 51) | derived |
| L = 256 KiB, `put(List)` of 1000 | CALL262144 | max / band / Δmulti / `queueSize` max | 10,106,970 (38.6 L; [10,056,000, 10,388,096]) / 101 (80 + 21 resent) / 40,427,880 (4 calls in flight) / exit 0, 80,000 | `CALL262144.*` |
| L = 16 MiB, buffer 2 MiB | CBUF16777216 | max / band / Δmulti | 2,041,581 (202 rows; [2,031,312, 2,101,664]) / 416 (400 + 16 resent) / exit 0, 80,000 | `CBUF16777216.*` |
| all | pushback | RegionServer `RegionTooBusyException: Over memstore limit=512.0 M`: 0 / 0 / 0 / 7 / 21 / 16 lines per run; 0 `ERROR` lines; client exception or retry lines 0 in every PE log | `cluster-run.log`, `rs-pushback-lines.txt`, `*.pe.log` |
| all | RS memory (recorded only) | `VmRSS` max 1.35 / 1.53 / 1.64 / 1.87 / 1.97 / 1.91 GB over the tier (grows with time and memstore, not banded) | `readings-cluster.txt` |
| all | teardown | `java left: []`, `ports left: []` | `cluster-run.log` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers are valid. Unit: the live controller held each configured L and the lifted siblings
   [observed: `run1/unit/unit-lines.txt` CONF], the regions sat on 2 distinct servers before every run [observed: PLACE], nothing was
   sent before `flush()` [observed: roundsBeforeFlush 0], and every run stored all rows [observed: rowCount]. Cluster: every PE run
   exited 0 with 80,000 rows counted [observed: `<run>.jmx` EXIT/COUNT], the tested key was absent from the daemon config
   [observed: `cluster-run.log`, "client keys under test in daemon conf: 0"], and the PE JVM carried the `-D` values
   [observed: `cluster-run.log`, "PE wrapper" lines]. The limit was passed in every run (33 MB and 830 MB of Puts against L ≤ 16 MiB).
2. **Readings.** One unusual reading: the RegionServer rejected 44 calls in the three heaviest runs with `RegionTooBusyException`
   (memstore over 512 MB) and the client resent them [observed: `rs-pushback-lines.txt`; Δmulti exceeds the round count by exactly
   7 / 21 / 16]. The resent calls carried the same per-server set: Δbytes exceed 808.6 MB by 74.7 MB (7 calls, ≤ 16.3 MB each),
   212 MB (21 × 10.1 MB) and 32.6 MB (16 × 2.04 MB) [inferred: from `<run>.jmx` deltas], and no maximum moved outside its band. The
   `queueSize` gauge is read only at the 10-s refresh and caught calls in flight only in L16777216 and CALL262144 [observed: polls],
   so its one-sided check is weak (as A5 said).
3. **Matched row.** Unit, A3 row 1: "Surefire 3 tests, 0 failures/errors, and every `CHECK` PASS" — 3/0/0 and 45/45 PASS
   [observed: `mvn-test.log`, `readings-unit.txt`]; Mmax = k·h exactly with max rows = k at each L, heapSkip > 0 in every capped run,
   wireMax inside [k·10,035, L + 4096], and the ALL path built no checker round and sent 16.1 MB requests. Cluster, A6 row 1: "Every A6
   band holds" — 25/25 [observed: `readings-cluster.txt`]: maxima 0.964–0.973 L, ratios ≈ 4.0, ALL control 10.1 MB, buffer control
   2.04 MB at L = 16 MiB.
4. **Excluded rows.** Unit Refuted (Mmax > L or rows > k): Mmax = k·h ≤ L and rows = k at every L ≥ h. Unit Refuted (memory part):
   wireMax ≤ L + 4096 everywhere (0.923–0.972 L). Not confirmed: Mmax and wireMax rise 4× per step and heapSkip > 0 in every capped run.
   Partial (bypass refuted): the ALL path had 0 checker rounds and 246·L requests. Invalid: rows = N and 2 servers in every run.
   Cluster Refuted: no max above L + 4096; `queueSize` max ≤ 8(L + 4 KiB). Not confirmed: ratios 4.0, not flat. Partial: ALL
   control 38.6 L. Invalid: exit 0 and 80,000 rows everywhere.
5. **Observed vs. inferred.** (a) That the resent calls did not form a request larger than the rejected one — inferred from Δbytes
   per resent call and from the maxima staying at k·10,107 B; the maxima themselves are observed. (b) That heapSkip is the
   per-request checker's own decision — inferred from the shadow checker receiving the same inputs as the real one (A2; the code is
   in the harness), observed as counts. (c) That the cluster maxima came from this run's traffic — inferred from the idle baseline
   (no traffic) and the 40 s + count gap between runs.
6. **Deviations and gaps.** None from the runbook. The optional client-side JMX of B3d was not run (A5). The retry and
   region-move bypasses named in the Estimate were not driven by the design; the only retries (pushback) resent unchanged sets.
7. **Core question.** Did usage follow the constraint? Yes: the per-server request built by the BufferedMutator held exactly
   floor(L/h) rows, its heap sum k·h ≤ L, its wire size followed L at 0.92–0.97 L in the client (4.3, Mmax/wireMax rows) and
   0.964–0.973 L at the RegionServer (4.3), and the per-request checker's SKIP was observed directly (heapSkip). Does the constraint
   cap usage? Yes, on the BufferedMutator path: the RegionServer received no request above L + 4096 from it, while `Table.put(List)`
   on the same table, data and instruments sent 16.1 MB (unit) and 10.1 MB (cluster) requests unchecked (parts 3 and 4), and with a
   2 MiB write buffer the buffer, not L, set the request size (CBUF). So the key caps per-request memory only on the checked path.

**Conclusion (one line):** unit A3 row 1 and cluster A6 row 1 — **confirmed**; effect caps only on some paths (bypass).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit-lines.txt` (5 CONF lines with L = 4096 … 4194304 and the lifted siblings; 12 PLACE lines on ports 33523/34689), each `<run>.jmx` (EXIT 0, COUNT 80000), `cluster-run.log` ("client keys under test in daemon conf: 0", PE `-D` values). |
| 2. Readings | yes | `rs-pushback-lines.txt`: 44 `Over memstore limit=512.0 M` lines; `cluster-run.log` per-run counts 0/0/0/7/21/16 match Δmulti − rounds (63 − 56, 101 − 80, 416 − 400). |
| 3. Matched row | yes | `mvn-test.log` "Tests run: 3, Failures: 0, Errors: 0"; `grep -c 'CHECK.*PASS'` = 45, FAIL 0; `readings-cluster.txt` "CLUSTER BANDS: 25/25 PASS"; poll maxima re-read per file (252,746 at 00:38:07 … 2,041,581 at 00:43:45 MST). |
| 4. Excluded rows | yes | Each refuting reading checked against the same lines (wireMax ≤ L + 4096, maxima ≤ L + 4096, ALL path 0 rounds / 16.1 MB, CALL 10.1 MB). |
| 5. Observed vs. inferred | yes | (a) Δbytes per resent call 10.7 / 10.1 / 2.04 MB, each ≤ that run's max; (b) the shadow checker code in `harness/RecordingRequestController.java` takes the same `heapSizeOfRow` and the combined code; (c) `idle.txt` Δ 0. None of them carries a band by itself. |
| 6. Deviations and gaps | yes | Only the optional client JMX was skipped (A5, before the freeze). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's claim (≤ max(L, h) heap, ≤ L + 4 KiB wire, follows L) is checked at the operand, the client wire and the server per-call size, with the ALL-path and buffer controls of B2h/B3h. |

### 5.2 Run 2?

**No** (2026-12-08). Every band holds with large margins on the cap side, the counts are exact, and the conclusion does not rest on
an inferred statement that a band depends on. The bypass the verdict records is the file's own claim (B1), shown by a control in
each tier.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers settle (Confirmed) and agree on `caps only on some
paths (bypass)`, which counts as `caps`.

**Claim tested (B1):** on the `BufferedMutator` path, every Multi request sent to one RegionServer in one submit round carries at
most L = `hbase.client.max.perrequest.heapsize` bytes of `Mutation.heapSize()` (or one row larger than L), its wire size is at most
about L, and the per-request size follows L; `Table.put(List)` is not checked.

| Tier | Verdict (B2g / B3g row, as amended A3 / A6) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (A3 row 1): 45/45 checks; Mmax = floor(L/h)·h and wireMax 0.92–0.97 L at L = 64 KiB … 4 MiB; first-row request h > L at L = 4096; ALL path 16.1 MB, no checker | caps only on some paths (bypass) | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed** (A6 row 1): 25/25 bands; RegionServer max request 0.964–0.973 L at L = 256 KiB … 16 MiB, ratios 4.0; `put(List)` control 10.1 MB; 2 MiB buffer control 2.04 MB | caps only on some paths (bypass) | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate). The ALL-path and buffer controls moved the measured request size as
predicted in both tiers.

**Retry (stage 4-R):** not listed. The class is strong, no band or instrument decided the verdict by a margin, and no design defect
was found.

**Feedback filed:** the case file's section D "Stage-4 feedback" (in the coordinator's filing); amendments A1–A7 (dated 2026-12-08,
in the frozen file). The Estimate line needs no change: the narrow scope it states is what both tiers found.
