# hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous — stage-4 results  <!-- file: results/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md -->

> **Case:** [`hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 2026-12-07 23:35:02 EST (04:35:02 UTC); unit run 1
> 04:35:59–04:37:07 UTC; cluster tier restarted twice for runbook defects (A9 at 04:41, A10 at 04:44 UTC), cluster run 1
> 04:44:08–04:58:18 UTC (node clock 21:44–21:58 MST; HBase and surefire log lines in UTC); self-checked; no run 2
>
> **Outcome class:** **undetermined** — estimate `positive`; unit **Partial — caps** (every cap band met, but the frozen
> lower bound on batch size missed: the first scan response is 13 rows = 134,160 B at every M), which does not settle
> the effect under the tier rule; cluster **Confirmed — caps** (real client heap held while stalled = queue + one cell
> block, n(16 MiB)/n(1 MiB) = 15.0, uncapped control 103 MB)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster), as amended by A3/A4 and A7/A8; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous/`](../harness/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous/);
raw excerpts are in [`hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous/run1/`](hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `c470c27c5` (stage 3 batch 1); repository HEAD at the start `f9b080587`. As filed, sha256 `d3fdac6c17d5a9062017d84cbba98fcc19f7820f65afdda8ef83cddb7f02f872`. After the audit's amendments A1–A8 (2026-12-07 23:35:02 EST = 04:35:02 UTC 2026-12-08, before any harness run or reading), whole-file sha256 **`8ad78cdd6409ea4c5db37bfe0c9d45a95ff7c3bd3a18661641b51f6440ba6ca3`** (frozen version; read-only copy `run1/case-amended.FROZEN.md`, `run1/freeze.txt`). Runbook-defect amendments after the freeze, predictions unchanged: A9 (sha256 then `175f8f2a…`) and A10 (sha256 then `df1bb778…`); section D takes the feedback after the run, so the whole-file hash changes again then. |
| **Harness** | `../harness/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous/`: `TestAsyncScanCacheCap.java` (unit, JUnit 5, `hbase-server` test package), `run-unit.sh`, `ScanCapProbe.java` (cluster probe: the case's B3a probe + A6 changes, md5 `4fcbcfe9…` in the run log), `run-cluster.sh` (A5/A6/A9/A10), `selfcheck.py` (independent re-parse of the raw files against the frozen bands). Written after the freeze, before run 1; uncommitted at run time (the coordinator files them). |
| **Tiers and values** | Unit (B2 + A1–A4): M ∈ {262144, 1048576, 2097152 (default, key not set), 4194304} plus per-scan 1 MiB; getScanner and recording-subclass variant per value; positive control (never-suspending consumer, `scanAll`); large-row probe (64 × 100 KiB, M = 256 KiB, default and partial results). Cluster (B3 + A5–A10): standalone HBase (`HBASE_HEAPSIZE=2G`), `TestTable` 10,000 × 10 KiB, one region; client probe JVM 512 MB with M ∈ {1 MiB, 2 MiB default, 4 MiB, 16 MiB} × 2 repeats, file-set 4 MiB, per-scan 4 MiB, uncapped `scanAll`. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-07 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: client heap held by the `AsyncTableResultScanner` prefetch queue, compared as Σ `cell.heapSize()` (`cacheSize`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: 256 KiB, 1 MiB, 2 MiB (default), 4 MiB; B3b: 1, 2 (default), 4, 16 MiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Met (cluster) / counter only (unit, named) | B2d says the unit tier sees only `cacheSize`; B3d measures live `[B` and KeyValue instances by class histogram. |
| A. Core question | usage driven to the limit and past it | Met | Tables 66 MB / 103 MB ≫ 3M for every M; the probe stalls with no `next()`. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f gave bands with "≈" and "a few %"; B3f's "Δ ≈ X ± 1 MB" left out a retained copy (below). **Amended** A3, A7 with exact bands and stated allowances. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no invalid/partial rows. **Amended** A4, A8 (ordered rows). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | `maxCacheSize = 2M`, suspension observed (`isSuspended`, the DEBUG `stop prefetching` line), no RPC while suspended. |
| B. Logic | alternative explanations and their controls | Met | Never-suspending consumer / `scanAll` (unit), uncapped `scanAll` (cluster), 16× spread of M, single region, single-cell rows. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2a used `rsync ~/hbase-2.6.7` and `mvn install` (not allowed on the shared nodes); B3a rebuilt the distribution; the file-set conf would leak into other runs. **Amended** A1, A5, A6. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Wait/poll rules, subclass semantics, output lines, run order, histogram timing were unstated. **Amended** A2, A6. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Test, probe, scripts are step-1 work; JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 and the built distribution on `pc99`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≈ 66 MB in a 2,200 MB surefire JVM; cluster 197 MB on `/mydata` (688 GB free), daemon 2 GiB + probe 512 MB on 125 GiB RAM; ~75 s per cluster run. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `~/hbase-2.6.7` (rel/2.6.7): `AsyncTableResultScanner.java:66-70, 72-75, 77-85, 96-109, 166-189, 207-210`; `RawAsyncTableImpl.java:149, 638-648, 651-655, 657-660, 663-670, 674-694`; `HConstants.java:774-775, 788`; `hbase-default.xml:1578-1585`; `ConnectionConfiguration.java:136-137`; `AsyncConnectionConfiguration.java:111`; `ConnectionUtils.java:253-260, 341-349`; `AsyncScanSingleRegionRpcRetryingCaller.java:512-582`; `RSRpcServices.java:3376-3444`; `ScannerContext.java:399-403`; `KeyValue.java:2235-2242`; `KeyValueUtil.java:645-664` (client cells are `NoTagsKeyValue` with their own array); `CellBlockBuilder.java:238-250`. As cited. |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths, `copy-source.sh` copy, no `install`, Maven online with `-Dhadoop.profile=3.0`, surefire counts, heap/GC confirmed in-test | Applied 2026-12-07 (frozen sha256 above; uncommitted) | the filed build steps are not allowed on the shared nodes |
| R2 (A2) | Exact arms, wait/poll rule (no assertion on suspension), drain sampling, subclass semantics, measured c, output lines | Applied 2026-12-07 | runnable without re-deriving; a never-suspending scanner must be a reading, not a test failure |
| R3 (A3, A4) | Exact unit bands with a stated 2 % allowance, ordered verdict rows | Applied 2026-12-07 | every outcome needs a row before any reading |
| R4 (A5, A6) | Use the built distribution, explicit `HBASE_HEAPSIZE=2G`, separate `client-conf-4m` for the file-set run, warm-up before the baseline, END histogram as a drift check, fixed shuffled run order | Applied 2026-12-07 | runnable on the nodes; the order-2 baseline lesson; the filed file-set step would have changed every later run |
| R5 (A7) | **Count every retained copy:** the last scan response's cell block stays referenced by the scan caller's reused controller while suspended (`RpcConnection.java:383-390`, `HBaseRpcControllerImpl.java:75, 143-145`, `AsyncScanSingleRegionRpcRetryingCaller.java:118, 605, 630`) — ≈ M of `[B` on top of the queue; the open-scanner response's block possibly too. Δ`[B` band = X·a/c + [0.97 M, 2.04 M + 2c] ± (2 MiB + 2 %) | Applied 2026-12-07 | the filed "Δ ≈ X ± 1 MB" would have missed by ≈ M in every arm (16 MiB in the 16 MiB arm) — exactly the last Hadoop batch's lesson |
| R6 (A8) | Cluster verdict rows, numeric | Applied 2026-12-07 | as R3 |
| R7 | The per-batch "≈ M" statement of A3 step 5 / B2f should say which batch: the first (open-scanner) response is not size-M | Left for stage 3 (found by the run, see §8) | discovered from a reading; may not be amended into the frozen bands |

**Agreement criteria** — not filled; no run 2 (§5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-07 EST / 2026-12-08 04:35–04:58 UTC | not done |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Build tool | Maven 3.6.3 (online; HBase `2.6.7` artifacts from `~/.m2`, built with `-Dhadoop.profile=3.0`) | |
| Local source copy | `copy-source.sh pc99:$R/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at HEAD `f9b080587`; distribution copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` | |
| Case-file commit / harness commit | `c470c27c5` + amendments A1–A10 (uncommitted; frozen sha256 above) / harness uncommitted | |
| Storage for node data | `/mydata` (local disk) | |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-onNext-maxCacheSize-run1/` (`logs/run-unit.out`, `logs/unit-mvn.log`, `unit/`, `logs/run-cluster.out`, `logs/hbase/`, `cluster/` full histograms, `cluster-attempt0/`, `cluster-attempt1/`, `logs/run-cluster-attempt{0,1}.out`); 8.4 MB after trimming | |

Unit JVM (`run1/unit/scancap-readings.txt` `ENV`): `-enableassertions -Xmx2200m -Xms1000m`, `maxMemory` 2,051,014,656 B,
collectors `PS Scavenge, PS MarkSweep`; server `hbase.server.scanner.max.result.size` = 104,857,600. Probe JVM
(`run1/cluster/*.probe.out` `ENV`): `-Xms512m -Xmx512m -XX:+UseParallelGC`, `maxMemory` 514,850,816 B, shaded client
(`lib/shaded-clients/hbase-shaded-client-2.6.7.jar`) plus `lib/client-facing-thirdparty/*`. Daemon: standalone `HMaster`
with `MaxHeapSize=2147483648` and CMS (`run1/cluster/run-cluster.out`).

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | cluster, attempt 0 (04:38–04:41 UTC) | B3a/A5 probe classpath | `hbase classpath` is the shaded-client classpath with `slf4j-api` but no binding: `SLF4J: Defaulting to no-operation (NOP) logger`, `DEBUGENABLED false`, no DEBUG line (`run1/cluster-attempts/attempt0-c16m-a.probe.out`) | add `$R/hbase/lib/client-facing-thirdparty/*` (log4j2 core + `log4j-slf4j-impl`) to the probe classpath (A9) | 2026-12-07 21:41 MST: predictions unchanged; cluster tier restarted from the start (HBase stopped, data deleted, reload) | A9, uncommitted |
| 2 | cluster, attempt 1 (04:41–04:43 UTC) | B3d/A6 baseline histogram | the BASELINE histogram counted 1,084 `ZipFile$ZipFileInflaterInputStream` (and 2,290 `Finalizer`) pending finalization from class loading, ≈ 7.2 MB of `[B` gone by END (drift −7,165,592 B; `run1/cluster-attempts/attempt1-c16m-a.{base,end}.hist-excerpt.txt`) | `jcmd GC.run` + `GC.run_finalization` before every histogram (A10) | 2026-12-07 21:44 MST: bands, the drift rule and conclusions unchanged; cluster tier restarted from the start | A10, uncommitted |

The unit tier needed no fix. Attempts 0 and 1 are not used for any verdict.

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/unit/run-unit.out`, `run1/unit/unit-mvn-tail.log`,
`run1/cluster/run-cluster.out`. Self-check: `run1/selfcheck.out` (156 checks).

### 4.1 Readings

c (per-row estimate) measured = 10,320 B in the unit tier and 10,344 B in the cluster tier, identical for every row
(`cVar=0`, `CVAR 0`), as A2/A7 computed.

**Unit tier** (`run1/unit/scancap-readings.txt`; surefire `Tests run: 3, Failures: 0, Errors: 0, Skipped: 0`,
`run1/unit/org.apache.hadoop.hbase.client.TestAsyncScanCacheCap.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| K256 (M = 262,144) | `maxCacheSize` 524,288; suspended after 3 RPCs / 3 `onNext`; x1 670,800 (65 rows; band [524,288, 812,687]); unchanged over 2 s (x, RPC, onNext); peak 670,800; batches 134,160 then 268,320 (×245) then 175,440; 6,400 rows | `run1/unit/scancap-readings.txt` `ARM … arm=K256`, `BATCHES arm=K256` |
| K1M | `maxCacheSize` 2,097,152; x1 2,239,440 (217 rows; band [2,097,152, 3,219,169]); flat; peak 2,239,440; batches 134,160, 1,052,640 (×62), 650,160 | same |
| DEF (key unset = 2,097,152) | `maxCacheSize` 4,194,304; x1 4,344,720 (421 rows; band ≤ 6,427,812); flat; peak 4,344,720; batches 134,160, 2,105,280 (×31), 650,160 | same |
| K4M | `maxCacheSize` 8,388,608; x1 8,534,640 (827 rows; band ≤ 12,845,097); flat; peak 8,534,640; batches 134,160, 4,200,240 (×15), 2,910,240 | same |
| PS1M (key unset, per-scan 1 MiB) | identical to K1M (`maxCacheSize` 2,097,152, x1 2,239,440, same batches) | same |
| Scaling | x1(K4M)/x1(K256) = 12.72 (≥ 8) | same |
| Batch band (A3: every batch but the last in [0.98 M, 1.02 (M + c)]) | upper bound met in every arm; **lower bound missed by the first batch in every arm**: 134,160 B = 13 rows whatever M (0.51 M at K256, 0.03 M at K4M) | `run1/selfcheck.out` (5 FAIL lines) |
| Positive control | consumer and `scanAll`: 6,400 rows, Σ 66,048,000 = 6,400·c | `CONTROL` lines |
| Large row (64 × 102,480 B, M = 256 KiB) | default scan: one `onNext` of 6,558,720 B after 22 RPCs (band [6.4, 6.7] MB; 8.3 × 3M); partial results: peak 614,880 (≤ 906,700), batches 307,440 | `LARGE`, `ARM … LARGE-*` lines |

**Cluster tier** — run 1 = attempt 2 (`run1/cluster/`); `TestTable` one region, 103,099,822-B HFile; every run `ROWS 10000`,
`C_PER_ROW 10344 CVAR 0`, `DEBUGENABLED true`, `KEY` as set; drift (END − BASE `[B`) = +8,056 B in every capped run.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 1 MiB | capped a, b | Y / X / n / Δ`[B` / RPCs stall / OU | 2,097,152 / 2,244,648 / 217 / 3,296,208 (band [1.09, 6.56] MB; residual over the queue's arrays 1,058,504 = 1.009 M) / 3→3 / flat (±0 KB) — identical in a and b | `run1/cluster/c1m-{a,b}.probe.out`, `.stall.hist-excerpt.txt`, `.jstat.txt` |
| 2 MiB (default, key absent) | default a, b | same | 4,194,304 / 4,354,824 / 421 / 6,450,048 (band [4.15, 10.87] MB; residual 1.006 M) / 3→3 / flat | `run1/cluster/def-{a,b}.*` |
| 4 MiB | capped a, b; file-set; per-scan | same | 8,388,608 / 8,554,488 / 827 / 12,726,808 (band [10.24, 19.46] MB; residual 1.001 M) / 3→3 / flat — identical in all four runs | `run1/cluster/{c4m-a,c4m-b,fileset4m,perscan4m}.*` |
| 16 MiB | capped a, b | same | 33,554,432 / 33,752,472 / 3,263 / 50,387,368 (band [46.81, 71.00] MB; residual 0.998 M) / 3→3 / flat | `run1/cluster/c16m-{a,b}.*` |
| — | scaling | n(16 MiB)/n(1 MiB) | 15.04 in both pairs (band [10, 25]) | `run1/selfcheck.out` |
| none | uncapped (control) | n / Δ`[B` / `SUMHEAP` | 10,000 / 103,122,224 / 103,440,000 = 10,000·c; no `stop prefetching` line | `run1/cluster/uncapped.*` |

### 4.2 Conclusion and logic

1. **Validity** — Both tiers valid. Unit: surefire 3/0/0/0, `ENV` confirms 2,200m and Parallel GC, `cVar=0`, all arms
   6,400 rows, one region per table [observed: `run1/unit/scancap-readings.txt`, `…TestAsyncScanCacheCap.txt`]. Cluster:
   one region, `DEBUGENABLED true`, `KEY` matches each run (16777216 / 1048576 / 2097152 / 4194304, per-scan run
   2097152), `ROWS 10000`, `CVAR 0`, drift +8,056 B (≥ −2 MiB) in all ten capped runs, no master ERROR/ABORT line, nothing
   left after teardown [observed: `run1/cluster/*.probe.out`, `run1/cluster/run-cluster.out`, `run1/selfcheck.out`]. The
   limit was reached and passed in every arm (x1, X > 2M).
2. **Readings** — (a) The first scan response carries 13 rows (134,160 B unit; the cluster X values imply the same:
   X = 2·(full batch) + 13 rows) whatever M [observed: `BATCHES` lines; inferred for the cluster from X/c − 2·batch rows];
   it makes x1 = 2M + 134,160 + small and is the only band miss of the unit tier. (b) Cluster residual Δ`[B` − X·a/c =
   0.998–1.009 M in every capped run: exactly one retained cell block (copy (2) of A7); copy (3), the open-scanner block,
   was not retained [inferred: residual ≈ one batch's cell block, `rows × 10,296 + 16` = 1,050,208 B at 1 MiB].
   (c) Runs a and b are byte-identical in X, n and Δ`[B` [observed]. (d) The uncapped END histogram equals its HOLDING
   one: the probe frame's for-each iterator still referenced the list; the drift rule applies to capped runs only (A7).
3. **Matched row** — Unit **U-P** "every key arm suspends at 2M and stays flat and scaling holds (≥ 8), but a peak or batch
   misses its A3 band by less than the U-R1 threshold" → **Partial — caps (bound wrong)**: `maxCacheSize` = 2M,
   suspended, flat 2 s, x1 and both peaks inside [2M, 1.02 (3M + c)], scaling 12.7, but every arm's first batch
   (134,160 B) is below 0.98 M [observed: `run1/selfcheck.out`]. U-C is not matched because of that band alone. Cluster
   **C-C** "every capped, default, file-set and perscan run meets all A7 bands, and the uncapped control meets its band"
   → **Confirmed — caps** [observed: `run1/selfcheck.out`, 0 FAIL among the 86 cluster checks].
4. **Excluded rows** — U-I: no error, `cVar=0`, 6,400 rows. U-N1: control Σ = 6,400·c exactly. **U-R1** (Refuted): every
   key arm suspended within 100 ms, nothing rose during the wait, largest peak 8.53 MB ≪ min(10·(3M+c), 33 MB).
   **U-R2** (Refuted): `maxCacheSize` = 2M in every arm, ratio 12.7 ≥ 2. U-C: first-batch lower bound missed. C-I: all
   validity conditions hold. C-F: file-set Y = 8,388,608. C-N1: uncapped n 10,000, Δ 103.1 MB. **C-R1** (Refuted): largest
   M ≤ 4 MiB Δ is 12.7 MB = 0.12 × the uncapped 103.1 MB; n ≤ 827 ≪ 8,000; OU flat, RPCs 3→3. **C-R2** (Refuted): n ratio
   15.0 ≥ 3, Y differs. C-P: no Δ outside its band. C-N2: no other mix.
5. **Observed vs. inferred** — The verdicts rest on observed readings and the frozen rows. Inferred: (a) the residual
   ≈ M is the last response's cell block held by the reused controller [inferred: A7 source count; the residual equals
   one batch's block to within 8.3 KB in every arm and scales with M, not with X]; (b) the cluster's first batch is also
   13 rows [inferred: X arithmetic]; neither changes a matched row.
6. **Deviations and gaps** — Cluster tier restarted twice for runbook defects 1–2 (§3), both before any run whose
   readings are used; the restarted tier followed A5–A10 exactly. The unit tier measures the counter only (named in B2d).
   No re-suspension during the cluster drain (the probe drains without pausing); the 3M peak bound is tested in the unit
   tier only. One run per arm in the unit tier; two per capped value in the cluster tier.
7. **Core question** — Usage follows the constraint and is capped by it: the per-scanner prefetch stops at
   `cacheSize ≥ 2 × hbase.client.scanner.max.result.size` with no further scan RPC while the application stalls, at every
   value from 256 KiB to 16 MiB (parts 3–4), and the real client heap held at the stall is the queue (n·a, n ∝ M, ratio 15.0
   for 16×) plus one response cell block (≈ M) — 3.3 MB at 1 MiB to 50.4 MB at 16 MiB against 103 MB for the uncapped
   scan (part 3). The unit tier's only miss is a frozen lower bound on the size of the first scan response, which does
   not bear on the cap but makes that tier Partial under its own table.

**Conclusion (one line):** unit U-P — Partial (caps; frozen batch lower bound missed by the first response);
cluster C-C — confirmed (claim held: the key caps the async scanner's prefetch heap).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`run1/selfcheck.out` is `harness/selfcheck.py` re-parsing the raw excerpts against the frozen A3 and A7 bands: 156 checks,
151 PASS, 5 FAIL (all five are the first-batch lower bound of the unit tier, one per arm incl. PS1M).

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/scancap-readings.txt` (`ENV`, `LOADED regions=1`, every `ARM` line `rows=6400 cVar=0`), the surefire summary (3/0/0/0), each `run1/cluster/*.probe.out` (`KEY`, `DEBUGENABLED true`, `ROWS 10000`, `C_PER_ROW 10344 CVAR 0`), `run-cluster.out` (`TestTable regions on disk: 1`, drift +8,056 in each SUMMARY, `java left: 0; ports: 0`). Freeze 04:35:02 UTC precedes the first reading (surefire build id 04:35:59Z; cluster attempt 2 from 04:44:52 UTC). |
| 2. Readings | yes | First-batch 134,160 B in all five `BATCHES` lines (index 0); residuals recomputed by `selfcheck.py` (0.998–1.009 M); a/b runs identical in `run-cluster.out` SUMMARY lines. |
| 3. Matched row | yes | U-C fails only on the batch band (A3 row "each subclass batch except the scan's last"); U-P's conditions re-checked (suspend at 2M, flat, scaling 12.72); C-C conditions all PASS. Rows taken in the frozen A4/A8 order. |
| 4. Excluded rows | yes | Each Refuted row (U-R1, U-R2, C-R1, C-R2) checked with its threshold and margin (§4.2 part 4). |
| 5. Observed vs. inferred | yes | No matched row depends on an inferred statement. |
| 6. Deviations and gaps | yes | Attempts 0 and 1 are in `run1/cluster-attempts/` and `run-cluster-attempt{0,1}.out`; neither is cited for a verdict; A9/A10 are dated, change no band. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1 → B2/B3: the limit follows the key (2M exactly), the disallow branch fires (suspension, DEBUG line, no RPC), held usage follows M and is far below the uncapped control. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings, and a run 2 under the same frozen A3 band would read the
same 13-row first response (it is deterministic: identical in five arms and in two cluster repeats), so it cannot
change the unit row. The doubt is a design defect for a retry (§8), not a reading to repeat.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined** — the unit tier is Partial (it does not settle,
tier rule of 2026-12-07), so neither a strong nor a weak class applies, although the cluster tier is Confirmed — caps.

**Claim tested** (B1): for an `AsyncTable` scanner obtained with `getScanner(new Scan())`, the bytes held in the client-side
prefetch queue (and the client heap they occupy) stay below about `3 × hbase.client.scanner.max.result.size` (plus one row)
however long the application stalls, scale linearly with that key, and the scanner stops issuing scan RPCs once `2 ×` the
key is reached. "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Partial — caps** (A4 row U-P: every cap band met; the frozen lower bound on batch size missed by the first scan response, 13 rows = 134,160 B at every M) | undetermined (Partial does not settle) | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A8 row C-C) | caps | run 1 + self-check | 2026-12-08 |

**Owner call.** Read without the batch lower bound — a band the audit (A3) added to check the trace's "each batch ≈ M",
which does not bear on the cap (the upper bounds, suspension at 2M, the flat wait and the 12.7× scaling all held) — the
unit tier is **Confirmed — caps** (row U-C) and the class is **true positive** (both tiers Confirmed — caps). Read as
frozen, the unit tier is Partial and the class **undetermined** (filed).

**Retry (redesign playbook entry rule):** yes — the verdict hinged on a design defect (a frozen band set wrong: the
batch-size lower bound did not allow for the small first scan response). Attempt 2 must apply the batch band to
`next`-RPC responses only (or state the first response's size from source), keeping every other band; the cluster tier
can be reused as run here (with A9/A10 built in).

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):

- **Real heap per suspended scanner ≈ queue + one full response cell block.** While an `AsyncTableResultScanner` is
  suspended, the last scan response's cell block (`byte[]` ≈ M) stays referenced by the scan caller's reused
  `HBaseRpcController` (`cellScanner` is cleared only by the next RPC's `reset`, `AsyncScanSingleRegionRpcRetryingCaller.java:118, 605, 630`;
  `HBaseRpcControllerImpl.java:143-145`) for up to the lease-renewal period (30 s), and after that only until the renewal
  RPC. Measured residual 0.998–1.009 M at M = 1–16 MiB, so the real held heap is ≈ `cacheSize` + M, up to ≈ 4M + c per
  scanner instead of the 3M the `maxCacheSize = 2 × maxResultSize` design suggests (`AsyncTableResultScanner` Javadoc).
- **The first scan response is not size-limited by M:** 13 rows (134,160 B client estimate) at every M from 256 KiB to
  16 MiB, in the mini-cluster and in standalone (cause not traced; it is below M, so it only lowers usage).
- **Large-row bypass confirmed as traced:** with M = 256 KiB a 6.56 MB row is assembled from 22 RPCs and queued in one
  `onNext` (8.3 × 3M); `setAllowPartialResults(true)` keeps the peak at 614,880 B.
- Per-scan `Scan#setMaxResultSize` gives the same limit and batches as the key (unit PS1M = K1M; cluster per-scan 4 MiB =
  capped 4 MiB, byte for byte).

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, for the coordinator to file), and
amendments A1–A10 (dated, next to the text they change). No section is refuted.
