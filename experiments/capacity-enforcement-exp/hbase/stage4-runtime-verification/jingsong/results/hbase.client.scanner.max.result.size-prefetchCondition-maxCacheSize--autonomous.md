# hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous — stage-4 results  <!-- file: results/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md -->

> **Case:** [`hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 2026-12-08 00:38:45 EST (05:38:45 UTC); unit run 1
> 05:38:50–05:40:07 UTC; cluster run 1 05:40:28–05:59:41 UTC (node clock 22:38–22:59 MST 2026-12-07; HBase, surefire and
> PE log lines in UTC); self-checked; no run 2. The worker session was stopped by a usage limit at about 00:20 EST and
> resumed at 00:36 EST, before the freeze and before any reading (nothing was running on the node in between; the
> only node work before the pause was the source copy and a `test-compile` check).
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** (`maxCacheSize` = 2·M, prefetcher
> parked in `notFull.await()` with the counter flat at 1.04–2.00·M, peak ≤ 2.008·M, 64× scaling) and cluster
> **Confirmed — caps** (held `byte[]` at the stall = queue + one response cell block, 4.2 MB at 2 MiB to 131 MB at 64 MiB,
> against 438 MB for the uncapped scan)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster), as amended by A3/A4 and A7/A8; "§9b–§9e" means B2a–B2e or B3a–B3e;
> and the case file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/`](../harness/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/);
raw excerpts are in [`hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/run1/`](hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `c470c27c5` (stage 3 batch 1); repository HEAD at the start `49f17c7b3`. As filed, sha256 `9fca999d2f8bb95d39c762deeea1753d6ebfc9de9c28141c8fe24ba9d778f642`. After the audit's amendments A1–A8 (2026-12-08 00:38:45 EST = 05:38:45 UTC, before any harness run or reading), whole-file sha256 **`093413ca2f779045a3e9c10e8494806d6a430e02479bc4e24d67d5f56317628a`** (frozen version; read-only copy [`run1/case-amended.FROZEN.md`](hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/run1/case-amended.FROZEN.md), [`run1/freeze.txt`](hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/run1/freeze.txt)). No amendment after the freeze; section D took the feedback after the run, so the whole-file hash is `20c6fcb9…` now. |
| **Harness** | [`../harness/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/`](../harness/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous/): `TestAsyncPrefetchCacheBound.java` (unit, the B2e test + A2, JUnit 5, `hbase-server` test package `org.apache.hadoop.hbase.client`), `run-unit.sh` (`compile` = instrument check before the freeze, `run` = run 1), `PrefetchProbe.java` (cluster probe, B3c/B3e + A6; md5 `3238f4a2…` in the run log), `run-cluster.sh` (A5/A6), `selfcheck.py` (independent re-parse of the raw files against the frozen A3/A7 bands). Instrument checks before the freeze: `mvn -pl hbase-server test-compile` BUILD SUCCESS (05:23 UTC, no test executed), `javac` of the probe against the distribution classpath (no HBase running). Uncommitted at run time (the coordinator files them). |
| **Tiers and values** | Unit (B2 + A1–A4): per-scan M ∈ {64 KiB, 256 KiB, 1 MiB, 4 MiB}, default (key unset, 2 MiB), key 1 MiB; controls per-scan `Long.MAX_VALUE` and the sync scanner at 1 MiB; 20,000 × 1 KiB rows, one region. Cluster (B3 + A5–A8): standalone HBase (`HBASE_HEAPSIZE=2g`), `pf` 400,000 × 1 KiB rows (PE, `DisabledRegionSplitPolicy`), one region; client JVM `-Xmx2g -XX:+UseG1GC` per run with key M ∈ {2 MiB default, 4, 16, 64 MiB} × 2 repeats, uncapped (M = `Long.MAX_VALUE`), sync at 64 MiB, a no-scan run. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: client heap held by `ClientAsyncPrefetchScanner.cache`, compared as `cacheSizeInBytes` (Σ `Cell.heapSize()`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly → Met | B2b: 64 KiB–4 MiB (64×) but no default arm; B3b: 4/16/64 MiB, no default. **Amended** A2.1, A6.1: default (2 MiB, key absent) added to both tiers. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | B2d names the unit gap (counter only); B3d measures live `[B` / KeyValue instances by class histogram. |
| A. Core question | usage driven to the limit and past it | Met | Tables 22 MB / 451 MB ≫ 3·M for every bounded M; the consumer stalls after one `next()`. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f gave "about" bands; B3f's "Δ ≈ counter + small overhead" left out the retained cell block (≈ M). **Amended** A3, A7 with exact source-derived bands and a stated noise allowance (unit: none, exact bookkeeping; cluster: 1 MiB + 2 %). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had meanings but no verdict words or ordered rows. **Amended** A4, A8. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | The filed design had no direct disallow evidence beyond "loads". **Amended** A2.3/A6.3: counter, RPC count and loads flat over the stall, and the prefetch thread's frame (`PrefetchRunnable.run:178`, `notFull.await()`). |
| B. Logic | alternative explanations and their controls | Met | `Long.MAX_VALUE` control (same table and consumer), sync control, recount, key vs per-scan arm, default caching. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2a/B3a used `rsync ~/hbase-2.6.7`, `mvn install` and a rebuild (not allowed on the shared nodes). **Amended** A1, A5. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Early assertions would stop the sweep; histogram and drain sampling times; a 60 s stall equal to the 60 s scanner lease. **Amended** A2.2, A6.2–A6.7. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Test and probe are step-1 work; JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 and the built distribution on `pc75`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Partly → Met | Arithmetic reaches the limit, but the filed "table stays one region (10 GB max file size)" is wrong: `SteppingSplitPolicy` splits a table's only region at 2 × flush size = 256 MiB (`hbase-default.xml:365`, `SteppingSplitPolicy.getSizeToCheck`). **Amended** A5: `--splitPolicy=…DisabledRegionSplitPolicy`, one-region check. Disk 1.6 GB on `/mydata` (692 GB free), daemon 2 GiB + client 2 GiB on 125 GiB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `~/hbase-2.6.7` (rel/2.6.7): `ClientAsyncPrefetchScanner.java:74-77, 85-95, 98-124, 140-142, 158-160, 162-166, 172-193`; `ClientScanner.java:130-134, 162, 435-566`; `HTable.java:308-343`; `KeyValue.java:78-81, 2235-2246`; `KeyValueCodec.java:72-74`; `ConnectionUtils.java:253-260`; `RSRpcServices.java:3376-3444`; `RpcConnection.java:388-390`; `RegionServerCallable.java:109-134`; `ScannerCallable.java:195, 271`; `hbase-default.xml:600-602` (lease 60,000 ms). As cited, except the one-region premise (above). |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths, `copy-source.sh`, no `install`, Maven online with `-Dhadoop.profile=3.0`, surefire counts, heap/GC printed in-test | Applied 2026-12-08 (frozen sha256 above; uncommitted) | filed build steps are not allowed on the shared nodes |
| R2 (A2) | Default arm; readings file instead of in-loop assertions; flat check 1 s → 3 s; prefetch-thread frame; c per arm; peak under-read stated | Applied 2026-12-08 | group A default value; every arm must produce a reading; direct disallow evidence |
| R3 (A3, A4) | Exact unit bands (c = 1,104, B_max = 1.05·M + c, stall ∈ [M, 2M + B_max], peak ≤ 2M + B_max, scaling ≥ 16, controls); no band on the first response, loads or RPC counts; ordered verdict rows | Applied 2026-12-08 | order-3 lesson: band only what the claim needs; every outcome needs a row |
| R4 (A5) | Distribution copy, conf, `HBASE_HEAPSIZE=2g`, `DisabledRegionSplitPolicy` | Applied 2026-12-08 | runnable on the nodes; the filed one-region premise is false at 430 MB |
| R5 (A6) | In-process baseline after warm-up, 45 s stall (< 60 s lease), histogram schedule, `GC.run` + `GC.run_finalization` before every histogram, drift rule, fixed run order, default arm | Applied 2026-12-08 | order-2/3 baseline lessons; lease expiry would reopen the scanner mid-stall |
| R6 (A7) | **Count every retained copy:** the last scan response's cell block (`new byte[size]`, `RpcConnection.java:388-390`) stays referenced by the region's reused `ScannerCallable` controller until the next call's `reset()` (`RegionServerCallable.java:113-117`) — up to 1.004·M + c of `[B` on top of the queue's arrays | Applied 2026-12-08 | the filed "Δ ≈ counter + small overhead" would have been ≈ M short in every bounded run (measured residual 0.9695·M) |
| R7 (A8) | Cluster verdict rows, numeric | Applied 2026-12-08 | as R3 |

**Agreement criteria** — not filled; no run 2 (§5.2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 EST (00:38–00:59) / 05:38–05:59 UTC | not done |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Build tool | Maven 3.6.3 (online; HBase `2.6.7` artifacts from `~/.m2`, built with `-Dhadoop.profile=3.0`) | |
| Local source copy | `copy-source.sh pc75:$R/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at HEAD `49f17c7b3`; distribution copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` | |
| Case-file commit / harness commit | `c470c27c5` + amendments A1–A8 (uncommitted; frozen sha256 above) / harness uncommitted | |
| Storage for node data | `/mydata` (local disk) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize-run1/` (`logs/run-unit.out`, `logs/unit-mvn.log`, `logs/run-unit-compile.out`, `unit/` incl. the full surefire `-output.txt`, `logs/run-cluster.out`, `logs/hbase/`, `logs/pe-load.log`, `cluster/` full histograms, jstat and RSS per run); 13 MB after trimming | |

Unit JVM (`run1/unit/prefetch-readings.txt` `ENV`): `-enableassertions -Xmx2200m -Xms1000m`, `maxMemory` 2,051,014,656 B,
collectors `PS Scavenge, PS MarkSweep`; `CONF`: server `hbase.server.scanner.max.result.size` = 104,857,600, client key
in the mini-cluster conf = 2,097,152 (the default), caching `Integer.MAX_VALUE`, async key unset, lease 60,000. Probe JVM
(`run1/cluster/*.probe.out` `ENV`): `-Xmx2g -XX:+UseG1GC`, `maxMemory` 2,147,483,648 B, collectors `G1 Young/Old
Generation`, client classpath `hbase classpath` + `lib/client-facing-thirdparty/*`. Daemon: standalone `HMaster` with
`MaxHeapSize=2147483648` and CMS (`run1/cluster/run-cluster.out`). `pf` after flush + major compaction: one region,
`SPLIT_POLICY => DisabledRegionSplitPolicy`, block size 64 KiB, no compression (`run-cluster.out`).

## 3. Runbook defects

None. The filed runbook's problems (build steps, one-region premise, stall vs lease, sampling) were found in the audit
and fixed before the freeze (A1, A2, A5, A6); both tiers ran once, as frozen.

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/unit/run-unit.out`, `run1/unit/unit-mvn-tail.log`,
`run1/cluster/run-cluster.out`. Self-check: `run1/selfcheck.out` (176 checks: 39 unit, 137 cluster).

### 4.1 Readings

c measured = 1,104 B (unit) and 1,128 B (cluster) for every row (`cVar=0`, `CVAR 0`), as A3/A5 computed. Server
per-row heap size implied by the batches: 960 rows per 1 MiB response (unit) → 1,093 B/row (`KeyValue` heap size
32 + L + 6).

**Unit tier** (`run1/unit/prefetch-readings.txt`; surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0`,
`run1/unit/org.apache.hadoop.hbase.client.TestAsyncPrefetchCacheBound.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| PS64K (M = 65,536) | `maxCacheSize` 131,072; stall 131,376 (2.005·M; band [65,536, 200,989]), recount equal; flat 1 s → 3 s (RPC 2 → 2, loads 2 → 2); thread WAITING at `PrefetchRunnable.run:178`; peak 131,376 (2.005·M ≤ 200,989); 335 loads, 335 RPCs; 20,000 rows | `ARM PS64K`, `THREADS PS64K` |
| PS256K | `maxCacheSize` 524,288; stall 400,752 (1.529·M; band ≤ 800,644); flat; await; peak 523,296 (1.996·M); 84 loads / 84 RPCs | `ARM PS256K` |
| PS1024K | 2,097,152; stall 1,195,632 (1.140·M; ≤ 3,199,261); flat; await; peak 2,102,016 (2.005·M); 22 / 22 | `ARM PS1024K` |
| PS4096K | 8,388,608; stall 4,372,944 (1.043·M; ≤ 12,793,732); flat; await; peak 8,419,104 (2.007·M); 7 / 7 | `ARM PS4096K` |
| DEF (key unset, M = 2,097,152) | 4,194,304; stall 2,254,368 (1.075·M; ≤ 6,397,418); flat; await; peak 4,210,656 (2.008·M); 12 / 12 | `ARM DEF` |
| KEY1M (key = 1 MiB, new Connection) | effM 1,048,576; identical to PS1024K (stall 1,195,632, peak 2,102,016, 22 loads) | `ARM KEY1M` |
| Scaling | stall(4 MiB)/stall(64 KiB) = 33.29, peak ratio 64.08 (≥ 16) | `PASS scaling` |
| LONGMAX (control) | `maxCacheSize` = `Long.MAX_VALUE`; stall 22,078,896 = 19,999·c (≥ 0.9T = 19,872,000, > 16 MiB, > 8,419,104); 2 loads / 2 RPCs | `ARM LONGMAX` |
| SYNC1M (control, diagnostic) | first `next()` loaded 124 rows (cache 135,792 + the row returned); later loads 1,059,840 (960 rows); sync peak / async peak at 1 MiB = 0.504 | `ARM SYNC1M`, `DIAG` |
| First load (diagnostic) | `afterLoad[0]` = 136,896 B (124 rows) at every M ≥ 256 KiB, then full batches (60 rows at 64 KiB) | `afterLoad` lists |

**Cluster tier** (`run1/cluster/`; every run `ROWS`/`DONE rows=400000`, `C_PER_ROW 1128 CVAR 0`, `KEY` as set;
drift END − BASE `[B` = −75,224 B in every scanning run, −176 B in `noscan`; Δ = histogram − the run's own BASELINE)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 2 MiB (default, key absent) | def a, b | effM / Y / X / n / flat / Δ`[B` stall / max drain Δ`[B` | 2,097,152 / 4,194,304 / 2,260,512 (1.078·M) / 2,004 / ctr, rows, RPCs 2→2 over 45 s / 4,229,912 (band [1.06, 5.44] MB; residual over the queue's arrays 0.9697·M) / 5.92 MB (≤ 9.54 MB) — a and b identical at the stall | `run1/cluster/def-{a,b}.probe.out`, `.stall{1,2}.hist-excerpt.txt`, `.drain*.hist-excerpt.txt` |
| 4 MiB | c4m a, b | same | 4,194,304 / 8,388,608 / 4,384,536 (1.045·M) / 3,887 / flat / 8,327,320 (band [3.04, 9.69] MB; residual 0.9697·M) / 11.97 MB (≤ 18.02 MB); 108 RPCs | `run1/cluster/c4m-{a,b}.*` |
| 16 MiB | c16m a, b | same | 16,777,216 / 33,554,432 / 17,125,296 (1.021·M) / 15,182 / flat / 32,905,240 (band [14.92, 35.20] MB; residual 0.9695·M) / 40.84 MB (≤ 68.95 MB); 28 RPCs; sampled drain peak of the counter 33,762,168 (2.012·M) | `run1/cluster/c16m-{a,b}.*` |
| 64 MiB | c64m a, b | same | 67,108,864 / 134,217,728 / 68,089,464 (1.015·M) / 60,363 / flat / 131,219,096 (band [62.44, 137.26] MB; residual 0.9695·M) / 69.52 MB (≤ 272.6 MB); 8 RPCs; sampled counter peak 135,056,568 (2.012·M) | `run1/cluster/c64m-{a,b}.*` |
| — | scaling | n(64)/n(4), Δ`[B`(64)/Δ`[B`(4) | 15.53 and 15.76 in both pairs (bands [4, 64], ≥ 4) | `run1/selfcheck.out` |
| none | uncapped (control) | n / Δ`[B` stall / Δ Total | 399,999 cached + 1 returned (counter 451,198,872) / 438,398,752 (≥ 394,560,000 and > 1.5 × 131,219,096) / 489,664,056; 6 RPCs, no retained block (the scan had ended) | `run1/cluster/uncapped.*` |
| 64 MiB | sync (control, diagnostic) | cache at stall | 121 rows = 136,488 B after the first `next()` (the small first response); Δ`[B` 264,264 | `run1/cluster/sync64m.*` |
| — | noscan | drift | −176 B | `run1/cluster/noscan.*` |

Per-row live heap at the 64 MiB stall (`c64m-a.stall1.hist-excerpt.txt`): `[B` 1,096 + `Result` 48 + `NoTagsKeyValue` 32 +
`LinkedBlockingQueue$Node` 24 + `Cell[1]` 24 = 1,224 B = 1.085·c; Δ Total at the stall = 139,435,832 B = 2.08·M.

### 4.2 Conclusion and logic

1. **Validity** — Both tiers valid. Unit: surefire 1/0/0/0, `ENV` 2,200m with Parallel GC, `LOADED rows=20000
   regions=1`, every arm 20,000 rows with c = 1,104 and `cVar=0`, recount = stall in every async arm [observed:
   `run1/unit/prefetch-readings.txt`, `run1/unit/org.apache.hadoop.hbase.client.TestAsyncPrefetchCacheBound.txt`].
   Cluster: one region on disk with `DisabledRegionSplitPolicy`, `KEY` as set in every run, effM and `maxCacheSize` as
   wired, `DONE rows=400000`, `C_PER_ROW 1128 CVAR 0`, drift −75,224 B (≥ −2 MiB) everywhere so no repeat, no exception in
   any probe, no ABORT/OOM/UnknownScanner/Lease line in the HBase logs, `java left: 0; ports: 0` after teardown
   [observed: `run1/cluster/*.probe.out`, `run1/cluster/run-cluster.out`]. The limit was reached and passed in every
   bounded arm (stall X ≥ M, peaks ≈ 2·M, tables ≫ 3·M).
2. **Readings** — (a) The first response of every scan carries ≈ 128 KiB (124 rows unit, 122 rows cluster) whatever
   M ≥ 256 KiB, and `loadCache` stops after it although less than M was added [observed: `afterLoad[0]` = 136,896 in five
   arms; `SYNC1M` and `sync64m` first loads]; this is why the stall sits between 1.0 and 2.0·M (first load + one full
   batch). No band uses it. (b) Cluster residual Δ`[B` − n·1,096 = 0.9695–0.9697·M in every bounded run: one response
   cell block of r·1,080 B per r·1,114 B of server heap size, exactly copy (2) of A7 [inferred: 1,080/1,114 = 0.9695];
   during the 64 MiB drain the residual is ≈ 0 (the block is released while the next RPC is in flight). (c) Repeats a/b
   are byte-identical at the stall [observed]. (d) Drain samples are point readings, not the peak; the 16/64 MiB probe's
   sampled counter peak (2.012·M) shows the post-load level [observed: `DONE … peakSampled`].
3. **Matched row** — Unit **U-C** "every A3 band holds (all six bounded arms, scaling ≥ 16, `LONGMAX`)" → **Confirmed —
   caps**: Y = 2M in all six arms, X ∈ [M, 2M + B_max], flat 1 s → 3 s with the thread in `notFull.await()`, peak ≤
   2M + B_max, scaling 33.3/64.1, control 22.08 MB [observed: `run1/selfcheck.out` unit part, 39 PASS]. Cluster **C-C**
   "every A7 band holds in every bounded run, scaling and the uncapped control hold" → **Confirmed — caps** [observed:
   `run1/selfcheck.out` cluster part, 137 PASS, 0 FAIL].
4. **Excluded rows** — U-I: no error, rows/c/cVar/recount as required. U-W: Y = 2M and effM as set in every arm (key
   and default included). U-N1: control 22,078,896 > 16,777,216 and ≥ 0.9T. **U-R1** (Refuted): largest bounded
   peak/upper band = 0.66 (PS4096K 8,419,104 vs 12,793,732), every arm flat. **U-R2** (Refuted): ratios 33.3 and 64.1 ≫ 2.
   U-P: no band missed. C-I: every validity condition holds. C-W: effM, Y, KEY as set. C-N1: uncapped n 399,999 +1,
   Δ`[B` 438.4 MB = 3.34 × the largest bounded. **C-R1** (Refuted): largest X/(2M + B_max) = 0.35; largest Δ`[B` over its
   upper band 0.96 (stall, 64 MiB; far from 2×); M ≤ 16 MiB Δ`[B` ≤ 0.075 × uncapped; every run flat; no OOM.
   **C-R2** (Refuted): ratios 15.5/15.8 ≫ 2. C-P: no band missed.
5. **Observed vs. inferred** — The verdicts rest on observed readings and the frozen rows. Inferred: (a) the residual
   ≈ 0.97·M is the last response's cell block held by the reused controller [A7 source count; it equals r·1,080 to
   within the class-histogram rounding in all eight bounded runs and scales with M]; (b) the small first response comes
   from the server's first-call limits [cause not traced]. Neither changes a matched row: (a) is inside the band either
   way (band lower edge allows no block), (b) is not banded.
6. **Deviations and gaps** — None from the frozen runbook. The unit tier measures the counter only (named in B2d). The
   cluster drain is sampled three times per run (point readings), so the real-heap peak bound is tested on samples;
   the unit tier tests the counter peak exhaustively (after every `next()` and load). The session was paused by a usage
   limit before the freeze (status line); no reading existed then. One run per arm in the unit tier, two per bounded
   value in the cluster tier.
7. **Core question** — Usage follows the constraint and is capped by it: the prefetcher stops loading at
   `cacheSizeInBytes ≥ M` (half of `maxCacheSize = 2 × hbase.client.scanner.max.result.size`) and makes no RPC while the
   application stalls, at every M from 64 KiB to 64 MiB and through the key, the per-scan setter and the default
   (parts 3–4); the counter peaks at ≈ 2·M, and the real client heap held at the stall is the queue (n ∝ M, 15.5× for
   16×) plus one response cell block (≈ 0.97·M) — 4.2 MB at 2 MiB to 131 MB at 64 MiB against 438 MB with no cap (part 3).

**Conclusion (one line):** unit U-C — confirmed; cluster C-C — confirmed (claim held: the key caps the async-prefetch
scanner's client cache in proportion to M).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`run1/selfcheck.out` is `harness/selfcheck.py` re-parsing the raw excerpts (`prefetch-readings.txt` `ARM` lines and the
cluster `*.probe.out` and full histograms) against the frozen A3 and A7 bands, independently of the test's own checks:
176 checks, 176 PASS.

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/prefetch-readings.txt` (`ENV`, `CONF`, `LOADED rows=20000 regions=1`, each `ARM` line `rows=20000 c=1104 cVar=0`), the surefire summary (1/0/0/0), each `run1/cluster/*.probe.out` (`KEY`, `SCANNER`, `DONE rows=400000`, `C_PER_ROW 1128 CVAR 0`, no `Exception`), `run-cluster.out` (`pf regions on disk: 1`, `SPLIT_POLICY`, drift −75,224, `java left: 0; ports: 0`). Freeze 05:38:45 UTC precedes the first reading (surefire `hbase.build.id=2026-12-08T05:38:50Z`; cluster start 05:40:28 UTC). |
| 2. Readings | yes | First-load 136,896 in five `afterLoad` lists; sync first loads 135,792 + c (unit) and 136,488 (cluster); residuals 0.9695–0.9697·M recomputed by `selfcheck.py`; a/b stall histograms identical in `run-cluster.out` HIST lines. |
| 3. Matched row | yes | U-C and C-C conditions all PASS in `selfcheck.out`; rows taken in the frozen A4/A8 order (I, W, N1, R1, R2, C, P). |
| 4. Excluded rows | yes | Each Refuted row (U-R1, U-R2, C-R1, C-R2) checked with its threshold and margin (§4.2 part 4). |
| 5. Observed vs. inferred | yes | No matched row depends on an inferred statement. |
| 6. Deviations and gaps | yes | No post-freeze change; the pause happened before the freeze (`run1/freeze.txt` 00:38:45 EST; `run-unit-compile.out` is a compile only, no test executed). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1 → B2/B3: the limit follows the key (2·M exactly), the disallow branch fires (thread parked at line 178, counter/RPCs flat), held usage follows M (64× unit, 16× cluster) and stays far below the uncapped control. |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings with wide margins (largest band use 0.96 in the cluster,
0.66 in the unit tier), both bounded-value repeats are byte-identical, and the result neither refutes the case nor
confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers Confirmed — caps (tier rule of
2026-12-07: both settle and agree).

**Claim tested** (B1): with async prefetch on, the bytes the client holds in the prefetch cache (the `cacheSizeInBytes`
counter in the unit tier; the retained client heap in the cluster tier) stay within about [M, 2M + one RPC] for any M,
and therefore scale linearly with M (`hbase.client.scanner.max.result.size` or `Scan#setMaxResultSize`); the cache does
not grow toward the size of the scanned data. "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A4 row U-C) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A8 row C-C) | caps | run 1 + self-check | 2026-12-08 |

**Retry (redesign playbook entry rule):** no — strong class, no band hinged on a design defect (the one filed premise
that was wrong, one region at 430 MB, was corrected before the freeze).

**Owner call (minor).** The real held heap per parked scanner is ≈ counter × 1.085 + one response cell block (≈ 0.97·M),
i.e. ≈ 2.1·M at the stall and up to ≈ 3.2·M right after a load, while the counter stays within 2·M. The frozen A7 band
counts the block, so the tier is Confirmed. Read with the filed B3f band ("Δ ≈ counter + small overhead", 64–135 MiB at
64 MiB) the 64 MiB stall (139.4 MB Δ Total = 133.0 MiB) would still fit, but the 4 MiB stall (8.89 MB = 8.48 MiB vs
"about 4–9 MiB") only barely; filed as Confirmed under the frozen bands.

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):

- **Real heap per parked async-prefetch scanner ≈ queue + one full response cell block.** The blocking client reads
  each response's cell block into `new byte[size]` (`RpcConnection.java:388-390`) and the decoder over it stays set on
  the region's reused `ScannerCallable` controller until the next call's `reset()` (`RegionServerCallable.java:113-117`).
  While `ClientAsyncPrefetchScanner` is parked (counter ≥ M) that block (≈ 0.97·M) stays reachable; measured residual
  0.9695·M at M = 2–64 MiB. Same mechanism as order 3 found for `AsyncTableResultScanner`.
- **The first scan response is ≈ 128 KiB whatever M, and `loadCache` stops after it.** 124 rows of 1 KiB (unit) and
  122 rows (cluster: the sync first load, and stall arithmetic X/c − one full batch + 1) at every M ≥ 256 KiB (13 rows of 10 KiB in order 3) — about two 64 KiB HFile blocks — and the
  client breaks the load loop although `remainingResultSize > 0`, so the sync scanner's first `next()` holds only those
  rows. Cause not traced (likely a server first-call limit flagged so that `loadCache` breaks, e.g. a heartbeat); it
  only lowers usage.
- **Wrong one-region premise in the design (stage-3 note):** a table's only region splits at 256 MiB under the default
  `SteppingSplitPolicy`, not at `hbase.hregion.max.filesize` (10 GB).
- Per-scan `Scan#setMaxResultSize`, the key on a new `Connection` and the default give the same wiring (KEY1M = PS1024K
  byte for byte).

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, for the coordinator to file),
and amendments A1–A8 (dated, next to the text they change). No section is refuted.
