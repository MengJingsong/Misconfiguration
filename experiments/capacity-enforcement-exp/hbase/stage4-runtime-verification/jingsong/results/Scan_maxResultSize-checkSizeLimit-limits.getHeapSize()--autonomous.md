# Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous — stage-4 results  <!-- file: results/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md -->

> **Case:** [`Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous`](<../../../stage3-ai-deep-read/jingsong/cases/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md>)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 2026-12-08 01:37:01 EST (06:37:01 UTC); unit run 1
> 06:37:06–06:37:55 UTC; cluster run 1 06:39:38–06:57:09 UTC (attempt 0 at 06:38–06:39 UTC stopped at the readiness
> check before any reading, defect D1); node clock 23:37–23:57 MST 2026-12-07; HBase, surefire and JMX-poll epochs in
> UTC; self-checked; no run 2.
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps only on some paths (bypass)**
> (every middle RPC in [L, L + one cell) with exactly ⌈L/h⌉ cells at L = 256 KiB–4 MiB, client key and RS ceiling
> act as `min`, a row filter makes every RPC one whole row) and cluster **Confirmed — caps only on some paths (bypass)**
> (RS `ScanSize_max` = M + < 1 cell at 1–64 MiB, client held heap 2.26 → 128.27 MiB per scanner for M = 1 → 64 MiB;
> a row filter returns a 128 MiB row in one RPC and a scan without partials holds the 128 MiB row at M = 1 MiB)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f/B2g as amended by A3 (unit) and B3f/B3g as amended by A6 (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e as
> amended by A1, A2, A4, A5; the case file's feedback section is its section D. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/`](<../harness/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/>);
raw excerpts are in [`Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/run1/`](<Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/run1/>)
(below, `run1/<file>` means that folder); the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Case file as filed in commit `c470c27c5` (stage 3 batch 1), sha256 `2fd7419bb8822efbf4412a5d0892d37cf8fa103b77b0d72c5dc2d1e2bb7c6791`. Amended copy with A1–A7 (2026-12-08), **frozen sha256 `a94aff5df31e530589b13dba8e48cabe3529051c9dfc896beeb1228a67f34bd2`** at 2026-12-08 01:37:01 EST (06:37:01 UTC, node 23:37:06 MST), before any reading ([`run1/case-amended.FROZEN.md`](<Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/run1/case-amended.FROZEN.md>), [`run1/freeze.txt`](<Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/run1/freeze.txt>)). Only `mvn test-compile` of the test and `javac` of the probe had run before the freeze. |
| **Harness** | [`../harness/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/`](<../harness/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous/>): `TestScanMaxResultSizeCap.java` (unit test, A2), `run-unit.sh`, `check-unit.py` (A3 bands), `MrsProbe.java` (cluster probe, A5), `run-cluster.sh` (A4/A5), `check-cluster.py` (A6 bands). md5s in `run1/freeze.txt`; run 1 used these files unchanged. Commit: filed by the coordinator. |
| **Tiers and values** | Unit (B2): mini-cluster, one region, 32 rows × 16 × 64 KiB; U1 M = 256 KiB, U2 1 MiB, U3 4 MiB, U4 M unset with client key 512 KiB, U5 M = 4 MiB with RS ceiling 512 KiB (online), U6 M = 256 KiB with a `hasFilterRow` filter. Cluster (B3): pseudo-distributed HBase 2.6.7, one RS (2 GiB heap); C1–C4 M = 1/4/16/64 MiB (×10 scanners, repeated as C1r–C4r), C5 unset (key default 2 MiB), C6 M = 64 MiB with RS ceiling 4 MiB (`update_all_config`), C7 wide 128 MiB rows without partials (×2), C8 wide rows with a row filter (×1). |
| **Audit bottom line** | **Ready after amendments** (A1–A7), 2026-12-08. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2: bytes of cells per scan RPC (`Σ cell.heapSize()`, the operand compared with `limits.getHeapSize()`) and the client's buffered heap. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b U1–U3 (256 KiB–4 MiB) + U4 key; B3b C1–C4 (1–64 MiB) + C5 default (unset → 2 MiB). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met after A5 | Unit tier measures the check's own operand (observer, B2d, gap named: the limit itself is not exposed). Cluster measures client heap (MemoryMXBean, histograms) and the RS per-RPC `ScanSize`; the filed probe (one `next()`, Results dropped) would have measured only the first RPC's 4 cells and dropped the C7 row (A5). |
| A. Core question | usage driven to the limit and past it | Met | 512 cells / 32 MiB per unit scan (≥ 8 RPCs at every L); 128 MiB per region in the cluster vs M ≤ 64 MiB; wide rows of 128 MiB for the bypass arms. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A3/A6 | Filed numbers missed the first-RPC rule (A7: 4 cells at every L) and, in the cluster, the first response, the held Results and the retained cell block; corrected from source before any reading. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met after A3/A6 | Filed rows lacked "Not confirmed"/"Partial"/"Invalid" and the Effect mapping; added as verdict tables (A3, A6). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: every middle RPC lands in [L, L + h) with exactly k cells (the size check is what ends it) and the RPC count; cluster: `ScanSize_max` ∈ [M, M + h), client stops after M (RPC_CALLS 2–3 while 128 MiB remain). |
| B. Logic | alternative explanations and their controls | Met | U4/U5 and C5/C6 separate the limit sources; U6/C7/C8 show the instruments see overshoot; observer vs client bytes cross-check; two repetitions of C1–C4. |
| C. Specific | a human can follow it from the intro and §9a | Met | Header, A1–A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A1/A2/A4/A5 | Filed commands needed a forbidden `mvn install`, JUnit 4 annotations, a build from source for the cluster. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A5 | JMX window rule and the C6 procedure made exact (A5). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met after A1/A4 | Node pc75 base build and distribution (environment.md §3–4); per-case source copy. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Partly → Met after A4 | Client heap: with the retained cell block C4 holds ≈ 10 × 2 × 64 MiB, above the filed `-Xmx2g`; raised to 8 GiB (A4). Disk ≈ 1 GiB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RSRpcServices.java:3376-3381, 3437-3444, 3533-3552`, `StoreScanner.java:619-643, 667-680, 720`, `ScannerContext.java:399-413`, `RegionScannerImpl.java:457-470`, `ClientScanner.java:495-551`, `ScanInfo.java:95`, `ServerCall.java:353-357` checked in `~/hbase-2.6.7` (rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | B2a: no `mvn -pl hbase-server -am install` from a case copy; run the test from a `copy-source.sh` copy against `~/.m2`; surefire heap via `surefire.Xmx` | applied 2026-12-08 (before freeze) | shared `~/.m2`; runbook |
| A2 | B2e: JUnit 5 test (2.6.7), readings to a file, all arms before any assertion; client M and RS ceiling read back | applied | the JUnit 4 test would not run; a mid-sweep assertion would stop the run |
| A3 | B2f/B2g: first RPC = 4 cells at every L (pread→stream switch), call counts 128/33/9/65/65/32, h bounded from source, verdict table with Effect | applied | source arithmetic; the filed counts were wrong for every arm |
| A4 | B3a/B4: no build; distribution copy; conf exact; daemons one by one; client `-Xmx8g` | applied | shared `~/.m2`; memory arithmetic |
| A5 | B3c–B3e: probe holds returned Results and calls `next()` twice (C1–C6), finalization + second baseline, full histograms, JMX window rule, C6 procedure | applied | the filed probe would have measured only the first RPC (false "flat") and dropped the C7 row (false "client caps") |
| A6 | B3f/B3g: bands counting F, the 1–2 RPCs of the second `loadCache`, the retained cell block and a 4 MiB noise allowance; ±15 % ratio replaced by monotonic + C4/C1 ≥ 16; verdict table with Effect | applied | lessons (count every retained copy; explicit noise allowance) |
| A7 | B1: scope note — the first RPC is not sized by L (still < L + h) | applied | source; the claim's cap unchanged |
| R1 | Stage 3: name the pread→stream first-RPC rule (`hbase.storescanner.pread.max.bytes`) in scan-size designs, and size client-buffer probes past the first response | left for stage 3 | method feedback |
| R2 | Stage 3: count the last response's cell block retained per parked scanner in client-heap bands | left for stage 3 | method feedback |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (EST; node 2026-12-07 MST) |
| Node | `pc75` (CloudLab `node3`, experiment `jason92-326665`), 40 cores, 125 GiB RAM; session node `pc63` |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`), for Maven, the test JVM, the daemons and the probe; JDK 8 `jcmd`/`jstat` |
| Maven | 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc75:$RUN/src` from the repository's `systems/hbase/source/` (rel/2.6.7), repository HEAD `01a9ec90d`; deleted after the run |
| Case-file commit / harness commit | case file `c470c27c5` (as filed); frozen amended copy sha256 `a94aff5d…34bd2`; harness filed by the coordinator |
| Unit tier JVM | surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge`, `PS MarkSweep`), maxMemory 2,051,014,656 (`run1/unit/mrs-readings.txt` ENV line) |
| Cluster tier | pseudo-distributed HBase 2.6.7 from a copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (Hadoop 3.4.3 jars); ZooKeeper 512 MiB, HMaster 1 GiB, RS 2 GiB, all CMS (`run1/cluster/daemon-flags.txt`); default ports; data on the local filesystem under `$RUN`; probe JVMs `-Xmx8g -XX:+UseG1GC` (`JVM` line of each `run1/cluster/*.probe.out`) |
| Storage for node data | `/mydata` (local disk, 753 GB) |
| Full logs | `pc75:/mydata/jingsong-s4-hbase/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize-run1/` (5.4 MB after the trim: `logs/` incl. HBase daemon logs and `attempt0/`, `unit/` incl. the full surefire output, `cluster/` incl. full histograms and jstat, `conf/`, `harness/`, `probe/`) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file change |
|---|---|---|---|---|---|---|
| D1 | 1, cluster | B3e step 2 (readiness check in `run-cluster.sh`) | The runner waited for `1 live servers` in `status`; HBase 2.6.7 prints `1 active master, 0 backup masters, 1 servers, 0 dead`, so attempt 0 stopped (teardown clean, no probe had run; `run1/cluster/attempt0-run-cluster.tail.txt`) | grep ` 1 servers, 0 dead`; tier restarted from its beginning | harness-only, B3f/B3g unchanged (2026-12-08 01:39 EST; `run1/freeze.txt`) | none (the case file names no grep) |
| D2 | 1, cluster | B3e step 4 / check (`check-cluster.py`) | The checker's regex `RPC_CALLS=(\d+)` also matched `REMOTE_RPC_CALLS=0` in the ScanMetrics map, so every RPC_CALLS band read as missed (`run1/cluster/check-cluster.before-D2-fix.out`) | anchored regex `(?<![A-Z_])RPC_CALLS=`; bands unchanged; re-check `run1/cluster/check-cluster.out`. The raw `METRICS` lines carry `RPC_CALLS=2` etc. | a parse fix of the checker, not of a prediction (2026-12-08 01:57 EST) | none |

## 4. Run 1

**Scope:** unit tier U1–U6 (one mini-cluster, one surefire test); cluster tier C1–C8 and the repetition C1r–C4r.
**Command logs:** `run1/unit/run-unit-run.out`, `run1/cluster/run-cluster.out`.

### 4.1 Readings

**Unit tier** (`run1/unit/mrs-readings.txt`, checked by `run1/unit/check-unit.out`; h = 65,607 B per cell on the server,
`SizeCachedNoTagsByteBufferKeyValue`, CELLCLASSES line)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| surefire | Tests run: 1, Failures: 0, Errors: 0, Skipped: 0 | `run1/unit/org.apache.hadoop.hbase.client.TestScanMaxResultSizeCap.txt` |
| U1 L = 262,144 | 128 calls, every call 4 cells, heap 262,428 (= L + 284) | `mrs-readings.txt` CALL run=U1 |
| U2 L = 1,048,576 | 33 calls: first 4 cells (262,428), 31 × 16 cells heap 1,049,712 (= L + 1,136), last 12 cells | CALL run=U2 |
| U3 L = 4,194,304 | 9 calls: first 4 cells, 7 × 64 cells heap 4,198,848 (= L + 4,544), last 60 cells | CALL run=U3 |
| U4 M unset, client key 512 KiB | client M = 524,288; 65 calls: first 4 cells, 63 × 8 cells heap 524,856, last 4 | RUN run=U4 clientM=524288; CALL run=U4 |
| U5 M = 4 MiB, RS ceiling 512 KiB | ceiling 104,857,600 → 524,288 during → 104,857,600 after; client M 4,194,304; 65 calls identical to U4 | `U5 serverCeiling` lines; CALL run=U5 |
| U6 L = 256 KiB + `SingleColumnValueFilter` | 32 calls, every call 16 cells (one row), heap 1,049,712 = 4.0 L | CALL run=U6 |
| (a) cap: every U1–U5 call < L + 66,000 | holds; largest overshoot 4,544 B (U3) < one cell | `check-unit.out` |
| (b) middle calls in [L, L + h_max) with exactly k cells | holds in U1–U5 | `check-unit.out` |
| (c) call counts 128/33/9/65/65 (±1), (d) U6 32 rows | exact | `check-unit.out` |
| (e) maxHeap U1 < U4 < U2 < U3 | 262,428 < 524,856 < 1,049,712 < 4,198,848 | `check-unit.out` |
| (f) data ≤ heap; (g) 512 cells per arm; (h) client key / ceiling | all hold | `check-unit.out` |
| validity: client `BYTES_IN_RESULTS` vs Σ observer heap | 33,573,376 vs 33,590,784 (0.9995) in every arm | `check-unit.out` |
| A7 mechanism | `Switch to stream read (scanned=262292 bytes)` once per arm U1–U5 (= 4 × 65,573); U6 `scanned=1114741` (17 cells: one row + the next row's first cell) | `run1/unit/surefire-output-excerpt.txt` |

**Cluster tier** (`run1/cluster/check-cluster.out`; ΔH = H1 − H0b per run; F = the first RPC's 4 cells)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| M = 1 MiB | C1 / C1r | total ΔH (band 8.50–38.45 MiB) | 22.61 / 22.61 MiB (2.261 MiB per scanner) | `C1.probe.out`, `C1r.probe.out` |
| | | RPC_CALLS per scanner (2–3) | 2 (all 10) | METRICS lines |
| | | RS `ScanSize_max` ([M, M + h)) | 1,049,712 (both) | `jmx.txt`, `check-cluster.out` |
| M = 4 MiB | C2 / C2r | ΔH (38.50–128.60) | 82.68 / 82.68 MiB (8.268 per scanner) | `C2.probe.out` |
| | | RPC_CALLS; ScanSize_max | 2; 4,198,848 | |
| M = 16 MiB | C3 / C3r | ΔH (158.50–489.20) | 322.93 / 322.93 MiB (32.29 per scanner) | `C3.probe.out` |
| | | RPC_CALLS; ScanSize_max | 2; 16,795,392 | |
| M = 64 MiB | C4 / C4r | ΔH (638.50–1931.60) | 1282.68 / 1282.68 MiB (128.27 per scanner) | `C4.probe.out` |
| | | RPC_CALLS; ScanSize_max | 2; 67,115,961 | |
| | | held `byte[]` (histogram, base → held) | 5,673,176 → 1,350,115,904 B (11,891 arrays) = 2 × 67.2 MB per scanner | `C4.hist-held.top25.txt`, `C4.hist-base.top25.txt` |
| unset (key 2 MiB) | C5 | ΔH (18.50–68.50); RPC_CALLS; ScanSize_max | 42.64 MiB (4.26 per scanner); 2; 2,099,424 | `C5.probe.out` |
| M = 64 MiB, RS ceiling 4 MiB | C6 | ΔH (638.50–731.37); RPC_CALLS (17–18); ScanSize_max | 683.72 MiB (68.37 per scanner); 17; 4,198,848 | `C6.probe.out`, `rs-log-excerpt.txt` (2 config reloads) |
| wide, no partials, M = 1 MiB | C7 (N = 2) | ΔH (252.13–263.66); RPC_CALLS (128–130); ScanSize_max | 259.13 MiB (129.56 per scanner, the returned Result holds 2,048 cells = 134,397,952 B); 129; 1,049,744 | `C7.probe.out` |
| wide, row filter, M = 1 MiB | C8 (N = 1) | ΔH (124.06–261.03); RPC_CALLS (1); ScanSize_max ([2048 × 65,569, 2048 × 66,000]) | 256.31 MiB; 1; 134,367,232 (one 128 MiB row in one RPC) | `C8.probe.out`, `jmx.txt` |
| relations | C1–C4, C1r–C4r | strictly increasing; ΔH(C4)/ΔH(C1) ≥ 16 | 23.7 → 86.7 → 338.6 → 1345.0 MB; ratio 56.7 (both series) | `check-cluster.out` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: the test ran (1 test, 0 failures, 0 errors), the table had one region and 512 cells
   reached the client in every arm, the observer's sum agreed with the client's bytes within 0.05 %
   [observed: `run1/unit/mrs-readings.txt`, `check-unit.out`]. Every unit scan read 32 MiB against L ≤ 4 MiB, so the limit
   was reached 8–128 times per arm. Cluster: one region per table after flush and major compaction (`run-cluster.out`
   "regions on disk: 1", RS log "Completed major compaction"); daemon heaps as set (`daemon-flags.txt`); the server ceiling
   was 4 MiB only around C6 (two reloads, ceiling entries removed before C7, `run-cluster.out`); no probe exception, the RS
   stayed up; each run's JMX window was clean before it started (pre-run max 0, except 2,712 B of meta traffic before C7)
   [observed: `run1/cluster/check-cluster.out`]. 128 MiB per region against M ≤ 64 MiB: the client stopped with data left.
   Valid.
2. **Readings.** Nothing contradicts another reading. The repetition C1r–C4r reproduced C1–C4 to within 1.4 KB
   [observed: `check-cluster.out`]. The first RPC was 4 cells in every non-filtered unit arm and the switch log says
   `scanned=262292` [observed: `surefire-output-excerpt.txt`], as A7 predicted. The client stopped after one RPC in its
   second `loadCache` at every M (RPC_CALLS = 2), i.e. the "1 RPC" case of the A6 band [observed: METRICS lines]; the
   client counts its cells at 65,624 B (`returnedHeap` 1,049,984 / 16 cells) against the server's 65,607 B, so one RPC
   always fills M on the client too [inferred: from `SCANNER` lines and `CELLCLASSES`].
3. **Matched rows.** Unit, A3 row 1: "(a)–(h) all hold → Confirmed … row filters bypass it as traced; Effect caps only on
   some paths (bypass)": (a) largest call L + 4,544 B < L + h; (b) every middle call exactly k cells in [L, L + h); (c)
   counts exact; (d) U6 all 32 calls one 16-cell row at 4 L; (e) monotonic; (f), (g) hold; (h) U4 client M 524,288 and
   U5 ceiling 524,288 during / restored after [observed: `check-unit.out`]. Cluster, A6 row 1: "every band of A6 holds
   (C1–C8 and C1r–C4r) → Confirmed": 40 of 40 checks pass [observed: `run1/cluster/check-cluster.out`].
4. **Excluded rows.** Unit: *Refuted (cap clause)* needs a call ≥ L + h_max: max overshoot 4,544 B; *Not confirmed*
   needs middle calls below L: none; *Refuted (limit-source)*: U4/U5 calls are 8 cells at 524,856 B; *Refuted (bypass)*:
   U6 calls are 16 cells, not 4; *Invalid*: 512 cells, cross-check 0.9995; *Partial*: data ≤ heap everywhere.
   Cluster: *Refuted (cap)*: `ScanSize_max` ≤ M + 4,544 B in C1–C5, ΔH grows 56.7× over M's 64×, RPC_CALLS 2 (client
   stops); *Refuted (server ceiling)*: C6 `ScanSize_max` 4,198,848, not ≈ 64 MiB; *Refuted (bypass)*: C7 holds 129.6
   MiB per scanner, not ≈ 1–3 MiB, and C8's RPC is 134,367,232 B, not ≈ 1 MiB; *Partial*: no band missed; *Not
   confirmed*: RPC_CALLS at the predicted counts, ScanSize at M; *Invalid*: no exception, one region, RS up.
5. **Observed vs. inferred.** Inferred: (i) the per-scanner held heap is F + one RPC's cells (client copies) + the last
   response's cell block. Supported by the C4 histogram (held `[B` 1,350 MB = 10 × (67.4 MB cells + 67.1 MB block),
   11,891 arrays ≈ 10 × 1,028 cell arrays + small arrays) and C8 (`[B` 274 MB = row copies 134.4 MB + block 134.3 MB);
   which object holds the block is not observed (lessons of orders 3 and 6 name the reused controller). The verdict does
   not depend on it: the A6 bands count it as possible, not required. (ii) The JMX `ScanSize_max` is the per-RPC response
   heap size (`RSRpcServices.java:3563-3565,3590`); in the unit tier the same quantity is observed per call and the
   cluster values equal k × 65,607 exactly (1,049,712 = 16 × 65,607; 67,115,961 = 1,023 × 65,607).
6. **Deviations and gaps.** D1 (runner readiness grep) and D2 (checker regex) are harness defects without effect on any
   reading or band. The server's `limits.getHeapSize()` value is not exposed; it is inferred as L from the configuration
   (the U5 ceiling is read back by reflection). The RS heap itself was not measured (the per-RPC result is observed
   through `ScanSize` and the observer). Off-heap pooled buffers are not measured.
7. **Core question.** Usage follows the constraint: each RegionServer scan RPC is cut at the first cell that reaches
   L = min(M, server ceiling) — L + < 1 cell at 256 KiB–64 MiB in both tiers (parts 3, 4) — and the sync client stops
   buffering once M is cached, so its held heap grows with M (2.26 → 128.27 MiB per scanner for 1 → 64 MiB; part 3).
   The constraint caps per-RPC and client-buffer memory, except on the two traced row-granular paths, where one RPC or
   the client buffer holds a whole 128 MiB row at M = 1 MiB (U6, C7, C8; part 3). Effect: caps only on some paths
   (bypass).

**Conclusion (one line):** unit A3 row 1 and cluster A6 row 1 — **confirmed** (Confirmed — caps only on some paths
(bypass), both tiers).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/mrs-readings.txt` (LOADED regions=1, RUN cells=512 ×6, PROBLEMS []), the surefire `.txt` (1/0/0/0), `run1/cluster/run-cluster.out` (regions on disk 1 for both tables, config reload count 1 then 2, "ceiling entries left in conf: 0", teardown "java left: 0; ports: 0"), `daemon-flags.txt`. |
| 2. Readings | yes | Re-read `C1r…C4r.probe.out` H0 lines (DELTA_B within 1.4 KB of C1–C4); `surefire-output-excerpt.txt` (6 switch lines, 5 × `scanned=262292`, 1 × `1114741`). |
| 3. Matched row | yes | Re-ran `check-unit.py` and `check-cluster.py` on the copied raw files: 40/40 and 40/40 pass; spot-read CALL run=U2 idx=0/1/32 (4/16/12 cells), `jmx.txt` (C6 window values 0/902/4,198,848; C8 134,367,232). |
| 4. Excluded rows | yes | Each excluded row's deciding number re-read in the same files (U3 max 4,198,848; C6 ScanSize 4,198,848; C7 `SCANNER 0 returnedCells=2048 returnedHeap=134397952`; C8 RPC_CALLS=1). |
| 5. Observed vs. inferred | yes | The inferred retained block is backed by `C4.hist-held.top25.txt` (`[B` 1,350,115,904 B, 11,891 instances) and `C8.hist-held.top25.txt`; the verdict does not rest on which object holds it. |
| 6. Deviations and gaps | yes | D1, D2 in `run1/freeze.txt`; `check-cluster.before-D2-fix.out` shows the misses were only `RPC_CALLS=[0, …]` from `REMOTE_RPC_CALLS=0`; the raw METRICS lines show `RPC_CALLS=2/17/129/1`. |
| 7. Core question | yes | The audited logic (B1, A3, A6): ceiling follows the knob (middle RPCs at [L, L + h) for five L values; ScanSize at M for five M), disallow evidence (RPC ends at the size check with exactly k cells; client RPC_CALLS = 2 with 100+ MiB left), and the bypass arms move usage where the code lets it escape. |

### 5.2 Run 2?

**No** (2026-12-08). Every band holds in both tiers with exact, repeatable numbers (the cluster repetition agrees to
1.4 KB), the conclusion rests on observed readings, and the result neither refutes the case nor rests on an inferred
statement.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive; both tiers Confirmed, effect caps with
the traced bypasses).

**Claim tested (B1):** for a scan whose rows can be split, every RS scan RPC carries cells whose summed `heapSize` is in
[L, L + one cell) with L = min(`Scan.maxResultSize` or `hbase.client.scanner.max.result.size`,
`hbase.server.scanner.max.result.size`) (last RPC of a region may be smaller; A7: the first RPC too), and a sync
`ClientScanner` with partial results buffers between M and 2M + one cell per `loadCache`, proportional to M; the cap
does not hold per RPC for `hasFilterRow` filters or for the client buffer when partials are not allowed.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (A3 row 1) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed** (A6 row 1) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-08 |

**Owner call (minor).** Read against B1's literal client wording ("buffers between M and 2M + one cell"), the held heap
per parked scanner is F + about 2M (C1 2.26 M, C4 2.004 M): the cached cells are ≈ M, and the last response's cell block
adds ≈ M. The frozen A6 band counts that block and the first response, so the cluster tier is Confirmed; if the owner
reads B1's client bound as "heap held", C1's 2.26 M exceeds 2M + one cell by the first response (0.25 MiB).

**Feedback filed:** section D of the case file (the amended copy, `case-amended.md`, for the coordinator to file):
verdicts, class, amendments A1–A7, findings. No retry row (the class is strong and no verdict hinged on a design defect).

**Findings beyond the verdict** (doc/upstream candidates; check JIRA first):

1. **The first scan RPC is not sized by `maxResultSize`.** With the default pread start, `StoreScanner` returns as soon
   as it has scanned more than `hbase.storescanner.pread.max.bytes` (4 × block size = 256 KiB) and marks the response a
   heartbeat; the sync client's first `loadCache` stops there. Measured: 4 cells (`scanned=262292`) at every M from
   256 KiB to 64 MiB, in the mini-cluster and the pseudo-distributed cluster. Rows of one small cell are counted twice
   at the row boundary (U6: 16-cell row counted as 17 cells), which explains the "first response ≈ 128 KiB whatever M"
   seen in orders 3 and 6. It only lowers usage.
2. **The sync client holds about twice what it buffers.** Per parked scanner the held `byte[]` is the cached cell copies
   (≈ M) plus the last response's cell block (≈ M): C4 1,350 MB for 10 scanners at M = 64 MiB; C8 274 MB for one 128 MiB
   row. Same mechanism as orders 3 and 6 (async and prefetch scanners).
3. **`ScanMetrics.BYTES_IN_RESULTS` is serialized size**, not the heap estimate the client's `remainingResultSize` uses
   (`ConnectionUtils.java:253-260` vs `:386-394`): 65,573 vs 65,624 B per cell here.
4. Row-granular bypasses measured: with M = 1 MiB a `hasFilterRow` filter makes one RPC carry a 128 MiB row
   (`ScanSize_max` 134,367,232), and `allowPartialResults(false)` makes the client hold the whole 128 MiB row after 129
   RPCs of ≤ 1 MiB; `hbase.table.max.rowsize` (1 GiB) is the only bound.
