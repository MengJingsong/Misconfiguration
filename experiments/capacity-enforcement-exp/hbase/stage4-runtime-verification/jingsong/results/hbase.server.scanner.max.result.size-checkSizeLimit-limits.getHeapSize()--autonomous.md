# hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous — stage-4 results  <!-- file: results/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous.md -->

> **Case:** [`hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous`](<../../../stage3-ai-deep-read/jingsong/cases/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous.md>)
>
> **Status:** verdict filed (2026-12-10 EST): audited and frozen 2026-12-10 02:39:11 EST (07:39:11 UTC, node 00:39 MST);
> unit run 1 07:39:14–07:40:02 UTC; cluster run 1 07:40:02–07:47:33 UTC (node clock 00:39–00:47 MST; HBase logs,
> surefire and epochs in UTC); self-checked; no run 2.
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps only on some paths (bypass)**
> (every middle RPC ends at the first cell that reaches the server key: exactly ⌈L/h⌉ cells, operand in [L, L + h) at
> 64 KiB, 1 MiB and 8 MiB, the same lists as the client-M control; a `hasFilterRow` filter returns a 5.2 MB row in one
> RPC at 64 KiB) and cluster **Confirmed — caps** (RS per-RPC operand < L + h at 1 MiB–100 MiB on a 309 MB region; RS
> heap pinned by one held RPC Δ`[B` 1.09 / 8.44–8.60 / 104.7 / 308.7 MB at 1 MiB / 8 MiB / 100 MiB / 2 GiB; 80/80 bands)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f/B2g as amended by A3/A4 (unit) and B3f/B3g as amended by A6/A7 (cluster); "§9b–§9e" means B2a–B2e or
> B3a–B3e as amended by A1, A2, A5; the case file's feedback section is its section D. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/`](<../harness/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/>);
raw excerpts are in [`hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/run1/`](<hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/run1/>)
(below, `run1/<file>` means that folder); the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed in commit `dd20d6e3b` (stage 3 batch 9), sha256 `c0117940468eae2d1c2dfc69ca4b97e17d3be69776b917c8931bbe233a62381a`. Amended copy with A1–A8 (2026-12-10), **frozen sha256 `0014a11e69132552d28c1cbaa3a795ac69ad4393da8349c785eb3b64d864b55f`** at 2026-12-10 02:39:11 EST (07:39:11 UTC, node 00:39 MST), before any reading ([`run1/case-amended.FROZEN.md`](<hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/run1/case-amended.FROZEN.md>), [`run1/freeze.txt`](<hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/run1/freeze.txt>)). Before the freeze only the test-compile and the two instrument checks (unit `instcheck` mode, 200 rows; cluster `instcheck` mode, 3,000 rows in a separate table, its own cluster start and teardown) had run. |
| **Harness** | [`../harness/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/`](<../harness/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous/>): `TestServerScannerMaxResultSizeCap.java` (unit test, A1–A2), `run-unit.sh`, `check-unit.py` (A3/A4 bands and verdict), `HoldObserver.java` (RS coprocessor: per-RPC operand log and the hold, A5), `ScanProbe.java` (client probe, A5), `run-cluster.sh` (A5), `check-cluster.py` (A6/A7 bands and verdict), `known-answer/` (inputs and outputs below), `measure-lib.version`. Run 1 used these files unchanged (sha256 below and in `run1/freeze.txt`). Commit: filed by the coordinator. |
| **Tiers and values** | Unit (B2): mini-cluster, memstore-only data, 2,000 rows × one 10,240-B cell and one 500-cell row; server L = 64 KiB, 1 MiB, 8 MiB, 100 MiB (default) online; positive control client M = 64 KiB / 1 MiB / 8 MiB at the default server key; row bypass at 64 KiB with and without a `hasFilterRow` filter. Cluster (B3): pseudo-distributed HBase 2.6.7, one RS (3 GiB heap, Parallel GC, allocator pool off), 30,000 rows × 10,240 B flushed and major-compacted into one HFile; server L = 8 MiB (startup), 1 MiB, 100 MiB, 2 GiB, back to 8 MiB (online), three scans each (one held); positive control client 8 MiB at server 2 GiB. |
| **Audit bottom line** | **Ready after amendments** (A1–A8), 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2 of the case: bytes one scan RPC collects in RS memory (Σ `cell.heapSize()`, the operand of `ScannerContext.checkSizeLimit`, and the blocks and cellblock behind it). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: 64 KiB, 1 MiB, 8 MiB, 100 MiB (default); B3b: 1 MiB, 8 MiB, 100 MiB (default), 2 GiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met after A6 | Unit measures the operand only (gap named in B2d). The filed cluster instrument (jstat ΔOU / peak used) mixes eden garbage and TLABs with live data and cannot see a response that lives for milliseconds; A6 replaces it with the RS live heap (`[B` of the pinned HFile blocks) while the RPC is held. The response cellblock copy stays unobserved (named). |
| A. Core question | usage driven to the limit and past it | Met | Unit: 20.6 MB per scan vs L ≤ 8 MiB; cluster 309 MB vs L ≤ 100 MiB; 2 GiB above the table as the uncapped reference. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A3/A6/A8 | Filed numbers missed the first-RPC (pread→stream switch) rule (U4 is 2 calls, not 1), and the cluster's 0.95·L lower bound ignored the server key's block limit (one ≈ 72 KB block is 6.9 % of 1 MiB). Corrected from source before any reading. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met after A4/A7 | Filed rows lacked Partial/Invalid and the Effect mapping; added as verdict tables. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Every middle RPC ends at the first cell that reaches L (exactly k cells, operand in [L, L + h)), across four L values; held RS memory follows. |
| B. Logic | alternative explanations and their controls | Met | Reflection read and `/conf` read-back (key applied), client-M positive control (instrument sees a binding cap), default/2 GiB arms (workload exceeds L), memstore-only unit data (no block limit), one region/one HFile, `setCacheBlocks(false)`. |
| C. Specific | a human can follow it from the intro and §9a | Met | Header, A1–A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A1/A2/A5 | Filed commands needed `mvn install`, a source build of the cluster, `start-hbase.sh` (ssh to localhost fails), and left the GC-flag conflict (CMS from `bin/hbase` vs Parallel GC). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A5/A6 | Online-change procedure with `/conf` read-back, arm order, held-RPC choice and timing made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met after A1/A5 | pc72 base build and distribution (environment.md §3–4); per-case source copy; measure-lib. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | ≈ 1 GB disk; RS 3 GiB holds ≤ 2 × 309 MB at 2 GiB; probe 4 GiB for the 308 MB response. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RSRpcServices.java:3376-3381, 3430-3444, 3533-3538, 3563-3597, 4236-4243, 1346-1351`, `ScannerContext.java:399-404`, `StoreScanner.java:195-218, 617-645, 679, 720, 1132-1180`, `RegionScannerImpl.java:457-470`, `HFileReaderImpl.java:445-450, 795-835`, `ByteBufferKeyValue.java:40-41, 263-268`, `ServerCall.java:307-321` checked in `~/hbase-2.6.7` (rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | B2a: no `mvn install` from a case copy; JUnit 5 Medium test run with `-Dtest` against `~/.m2`; default surefire argLine | applied 2026-12-10 (before freeze) | shared `~/.m2`; HBase 2.6.7 tests are JUnit 5 |
| A2 | B2b–B2e: arms U1–U9 exact, readings file, all arms before the assertion, reflection before/after each scan, optional test 4 and flushed repeat not run | applied | runbook exactness |
| A3 | B2f: h = 10,312 from source; first-RPC rule; call lists per arm (U4 = 2 calls); frozen bands | applied | source arithmetic; filed U4 count wrong |
| A4 | B2g: verdict table with Effect | applied | missing rows |
| A5 | B3a–B3e: distribution copy, daemons one by one, `HBASE_OPTS` explicit, `HoldObserver`, warm-up, arms, online-change read-back | applied | runbook defects found in the audit |
| A6 | B3d/B3f: held-RPC live-heap `[B` instrument replaces jstat; per-RPC band with the block limit; RPC 2 cap-only; JMX recorded only | applied | lessons o14/o16/o26; source (block limit) |
| A7 | B3g: verdict table with Effect | applied | missing rows |
| A8 | B1: scope note — first RPC ends at the pread switch; flushed data adds a block limit (an RPC may end ≤ one block below L) | applied | source; the cap unchanged |
| R1 | Stage 3: when the server key binds, it binds block bytes too (`maxBlockSize = maxQuotaResultSize`); say so in per-RPC bands | left for stage 3 | method feedback |
| R2 | Stage 3: measure RS response memory with a hold + live histogram rather than jstat occupancy | left for stage 3 | method feedback |

### 1.2 Analysis scripts at freeze

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `check-unit.py` | `3b60d384bfccb60a183fd4e7b98f6bca2ae544b89bcc6bc930e9ff7e963b1a7a` | `known-answer/unit-pass.txt` → Confirmed (bypass) / same; `unit-fail-cap.txt` (a U2 middle call of 2k cells) → Refuted / same; `unit-not-applied.txt` (U1–U3 look like U4, controls chunk) → Refuted / same; `unit-malformed.txt` (NA and garbage lines) → line ignored, Confirmed / same; `unit-missing.txt` (no RUN lines) → Invalid / same; real pre-freeze `instcheck-unit/sms-readings.txt` (200 rows, U1/U4/U5/U8/U9) → Confirmed (bypass), 20/20 / same |
| `check-cluster.py` | `3240501c7028a2e087c8bc77f3dc7a83855dee0ed0304d121d22398199e6ca94` | `known-answer/cl-pass` → Confirmed — caps / same; `cl-fail-cap` (a 1 MiB RPC of 204 cells) → Refuted / same; `cl-held-miss` (Δ`[B` 300 MB at 8 MiB) → Not confirmed / same; `cl-na` (held histogram unreadable: null/empty) → Not confirmed (held band missed) / same; `cl-malformed` (`RPC NA` and garbage lines) → ignored, Confirmed / same; `cl-missing` (empty dir) → Invalid / same; real pre-freeze `instcheck-cluster/` (3,000 rows: I8 held, I1 after an online change, I2G held, IPC client 1 MiB) → Confirmed — caps, 19/19 / same |
| `known-answer/gen-unit.py`, `gen-cluster.py` | `c6c6973b…a7d47db6c380c`, `4484234d…f0e4de` | generators of the synthetic inputs above |

The end-to-end instrument check on the real cluster changed one band before the freeze: the first version of
`check-cluster.py` applied the middle-RPC lower bound to RPC 2, and the instcheck's I1 RPC 2 (92 cells, 948,704 B, the
RPC right after the pread→stream switch re-opens the file scanners) fell below L − B − h; A6 makes RPC 2 cap-only
(recorded in A6 with the reading). The instcheck also confirmed from where the system writes them: h = 10,312 B on
both tiers (`NoTagByteBufferChunkKeyValue` in the unit memstore, `SizeCachedNoTagsKeyValue` on the cluster's heap
blocks), the switch at `scanned=267228` (26 × 10,278) / cumulative row 13, the RS `/conf` read-back after
`update_all_config`, Δ`[B` = 1.016 × Hop at 8 MiB and 1.001 × Hop for the whole 30.8 MB table, and two idle-RS
baselines 53 KB apart in `[B`.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (EST; node MST; HBase/surefire logs UTC) |
| Node | `pc72` (CloudLab `node2`, experiment `jason92-326665`), 40 cores, 125 GiB RAM; session node node0 |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for Maven, the test JVM, the daemons and the probe; measure-lib uses the target JVM's JDK 8 `jcmd` |
| Maven | 3.6.3, online, `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc72:$RUN/src` from the repository's `systems/hbase/source/` (rel/2.6.7), repository HEAD `cec2f95bd`; deleted after the run |
| Case-file commit / harness commit | case file `dd20d6e3b` (as filed); frozen amended copy sha256 `0014a11e…4b55f`; harness filed by the coordinator |
| measure-lib | `jvm.py` sha256 `7905186297cf…ab287` (`harness/measure-lib.version`): `live-heap`, `poll`, `ready`, `wait-exit`, `leftovers`, `direct` (warm-up) |
| Unit tier JVM | surefire fork, HBase default argLine (`-Xmx2200m -Xms1000m`), Parallel GC (`PS Scavenge`, `PS MarkSweep`), maxMemory 2,051,014,656 (`run1/unit/sms-readings.txt` ENV line) |
| Cluster tier | pseudo-distributed HBase 2.6.7 from a copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7`; ZooKeeper 512 MiB, HMaster 1 GiB, RS 3 GiB (`-Xmn256m`, Parallel GC, NMT), all Parallel GC (`run1/cluster/daemon-flags.txt`); allocator pool off; default ports; data on local disk under `$RUN`; probe JVMs `-Xmx4g` |
| Storage for node data | `/mydata` (local disk, 753 GB) |
| Full logs | `pc72:/mydata/jingsong-s4-hbase/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize-run1/` (2.8 MB after the trim: `logs/` incl. HBase daemon logs, GC log and the Maven logs, `unit/` incl. the full surefire output, `cluster/` incl. `rpc.log`, histogram JSON and the JMX poll, `conf/`, `harness/`, `probe/`, `cpjar/`) |

## 3. Runbook defects

None in run 1: both tiers ran as amended and frozen, without a restart. (The pre-freeze instrument checks found and
fixed two harness slips before any reading: a missing `mkdir` of the coprocessor class directory in `run-cluster.sh`,
and the RPC 2 lower bound now recorded in A6 and §1.2.)

## 4. Run 1

**Scope:** unit tier U1–U9 (one mini-cluster, one surefire test); cluster tier W0 (discarded warm-up), A8a–c, A1a–c,
A100a–c, A2Ga–c, PCa–b, REF, B8a–c. **Command logs:** `run1/unit/run-unit-run.out`, `run1/cluster/run-cluster-run.out`.

### 4.1 Readings

**Unit tier** (`run1/unit/sms-readings.txt`, checked by `run1/unit/check-unit.out`; h = 10,312 B per memstore cell,
`NoTagByteBufferChunkKeyValue`, CELLCLASSES line)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| surefire | Tests run: 1, Failures: 0, Errors: 0, Skipped: 0 (23.9 s) | `run1/unit/org.apache.hadoop.hbase.regionserver.TestServerScannerMaxResultSizeCap.txt` |
| validity | 2,000 / 500 cells in every arm; reflected L = set L before and after every scan; 1 region, 0 store files per table at start and end | `sms-readings.txt` RUN, LOADED, END lines |
| U1 server L = 65,536 | 286 calls: 7, 6 (switch, cum 13), then 283 × 7 cells at 72,184 B (= L + 6,648), last 6 | CALL run=U1 |
| U2 server L = 1,048,576 | 21 calls: 13, 19 × 102 cells at 1,051,824 B (= L + 3,248), last 49 | CALL run=U2 |
| U3 server L = 8,388,608 | 4 calls: 13, 814, 814 (8,393,968 B = L + 5,360), 359 | CALL run=U3 |
| U4 server L = 104,857,600 (default) | 2 calls: 13, 1,987 cells (20,489,944 B = 19.5 × 1 MiB in one call) | CALL run=U4 |
| U5–U7 client M = 64 KiB / 1 MiB / 8 MiB, server default | call lists identical to U1 / U2 / U3 (286 / 21 / 4) | CALL run=U5–U7; `check-unit.out` |
| U8 wide row, server 64 KiB | 72 calls: 7, 7, 7, 5 (switch at cell 26), then 7 each, last 5 | CALL run=U8 |
| U9 wide row + `SingleColumnValueFilter` | 1 call with all 500 cells, 5,156,000 B (79 × L) | CALL run=U9 |
| frozen bands (A3) | 38 / 38 PASS; `VERDICT Confirmed — caps only on some paths (bypass)` | `run1/unit/check-unit.out` |
| A8 mechanism (recorded) | `Switch to stream read (scanned=267228 bytes)` (26 × 10,278) once per capProbe arm, `scanned=267306` in U8 | `run1/unit/switch-lines.txt` |
| client ScanMetrics (recorded) | `countOfRPCcalls` = observer calls in every arm; `bytesInResults` 20,556,000 (serialized) vs Σ heap 20,624,000 | RUN lines |

**Cluster tier** (`run1/cluster/check-cluster.out`; one region, one HFile of 308,724,938 B, 30,000 entries
(`hfile-meta.txt`, `storefiles.txt`); h = 10,312 B, `SizeCachedNoTagsKeyValue`; Hop = the held RPC's operand;
Δ`[B` = RS live `[B` bytes during the hold − on the idle RS before the scan)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| server 8 MiB (startup) | A8a–c | RPC cells (operand) | 13, 806, then 813–814 (≤ 8,393,968 B = L + 5,360), 38 RPCs, identical in a–c | `rpc.log`, `A8*.probe.out` |
| | A8a | held: Hop / Δ`[B` / Δ cells | 8,311,472 / **8,602,856** (band 4.04–12.73 MB) / 807 | `A8a.held.txt`, `A8a.base.json`, `A8a.held.json` |
| server 1 MiB (online) | A1a–c | RPC cells | 13, 92, then 101–102 (≤ 1,051,824 B = L + 3,248), 297 RPCs | `rpc.log` |
| | A1a | held | 948,704 / **1,093,320** (band −3.25–5.29 MB) / 93 | `A1a.*` |
| server 100 MiB (online, default) | A100a–c | RPC cells | 13, 10,169, 10,169 (104,862,728 B = L + 5,128), 9,649; 4 RPCs | `rpc.log` |
| | A100a | held | 104,862,728 / **104,747,368** (band 99.62–109.20 MB) / 10,170 | `A100a.*` |
| server 2 GiB (online, above the table) | A2Ga–c, REF | RPC cells | 13, **29,987** (309,225,944 B in one RPC); 2 RPCs | `rpc.log`, `REF.probe.out` |
| | A2Ga | held | 309,225,944 / **308,672,768** (band 301.94–313.53 MB) / 29,987 | `A2Ga.*` |
| client 8 MiB at server 2 GiB (positive control) | PCa–b | RPC cells | 13, then 814 each (8,393,968 B, in [M, M + h)), 38 RPCs | `rpc.log` |
| | PCa | held | 8,393,968 / **8,514,960** / 815 | `PCa.*` |
| server 8 MiB (online, return) | B8a–c | RPC cells; held | as A8 (13, 806, 813–814); Hop 8,311,472 / Δ`[B` **8,440,584** / 807 | `rpc.log`, `B8a.*` |
| validity | all | `/conf` value, probe cells, client = server cells per RPC, hold on RPC 2 | intended L in every arm (`SETL` lines, 4 reloads in the RS log); 30,000 cells, 0 errors, equal lists in every arm; hold n = 2, released once | `check-cluster.out`, `run-cluster-run.out`, `rs-log-excerpt.txt` |
| frozen bands (A6) | all | | **80 / 80 PASS**; `VERDICT Confirmed — caps` | `run1/cluster/check-cluster.out` |
| recorded only | all | JMX `ScanSize_max` / `ResponseSize_max` per arm window | 8,393,968 / 8,397,241 at 8 MiB; 1,051,824 / 1,052,249 at 1 MiB; 104,862,728 / 104,903,421 at 100 MiB; 309,225,944 / 309,345,909 at 2 GiB (two windows read 0: metrics cache) | `jmx-per-arm.txt`, `jmx-poll.tsv` |
| recorded only | held arms | Δ live Total | 8.97 / 1.23 / 106.06 / 312.35 / 8.76 / 8.66 MB (A8a / A1a / A100a / A2Ga / PCa / B8a) | `check-cluster.out` INFO lines |

### 4.2 Conclusion and logic

1. **Validity.** Unit: 1 test, 0 failures; every arm returned all cells; the reflected `maxScannerResultSize` equalled
   the set L before and after each scan; data stayed in the memstore (0 store files, so no block limit)
   [observed: `run1/unit/sms-readings.txt`, `check-unit.out`]. Each unit scan carried 20.6 MB against L ≤ 8 MiB.
   Cluster: one region and one 308.7 MB HFile; the RS `/conf` servlet showed the intended key in every arm and the RS
   log has one "Reloading the configuration from disk" per online change; every probe received 30,000 cells with the
   same per-response cell counts as the RS logged per RPC; RS 3 GiB, Parallel GC, allocator pool off; nothing left
   running [observed: `run1/cluster/check-cluster.out`, `run-cluster-run.out`, `rs-log-excerpt.txt`, `daemon-flags.txt`,
   `leftovers.json`]. Valid.
2. **Readings.** Nothing contradicts another reading. The three scans per value are identical RPC for RPC
   [observed: `rpc.log`]. The first RPC is 13 rows at every L ≥ 1 MiB in both tiers and the RS logs the switch at
   `scanned=267228`, as A8 derived [observed: `switch-lines.txt`, `rpc.log`]. In the cluster the RPC after the switch is
   short (806 cells at 8 MiB, 92 at 1 MiB): the frozen design makes RPC 2 cap-only for this reason (A6, from the
   pre-freeze instcheck); the steady-state RPCs end at 813/814 (8 MiB) and 101/102 (1 MiB) cells, i.e. the block
   limit trips one cell early in alternate RPCs, as A8 predicted [observed: `rpc.log`]. One prose slip in the frozen A3: it lists
   U1's last call as 7 cells; the readings give 6 (1,987 = 283 × 7 + 6). The call count (286) is right and no band reads
   the last call's size, so nothing changes [observed: `sms-readings.txt` CALL run=U1 idx=285].
3. **Matched rows.** Unit, A4 "all bands hold → Confirmed, Effect caps only on some paths (bypass) when U9 shows the
   whole-row RPC": (a) every call < L + h (max overshoot 6,648 B < h); (b) every middle call exactly k = 7/102/814
   cells in [L, L + h); (c) U4 2 calls 13 + 1,987; (d) U9 one 500-cell call; (e) U5–U7 = U1–U3 [observed:
   `check-unit.out`]. Cluster, A7 "all bands hold → Confirmed, Effect caps": C-a every RPC < L + h at 1 MiB, 8 MiB and
   100 MiB; C-b steady RPCs in [L − B − h, L + h) (server key) and [M, M + h) (control); C-c 29,987 of 30,000 rows in one
   RPC at 2 GiB; C-d held Δ`[B` inside its band in all six held arms (ratio to Hop 0.998–1.15) [observed:
   `check-cluster.out`].
4. **Excluded rows.** Unit: *Refuted* needs a call ≥ L + h without a row filter (largest 72,184 at L = 65,536,
   h = 10,312) or a server sweep that looks like U4 (U1–U3 chunk into 286/21/4 calls); *Not confirmed* needs the client
   control not to chunk (U5–U7 chunk identically); *Invalid*: all cells, reflection exact; *Partial*: no band missed.
   Cluster: *Refuted* needs an RPC ≥ L + h at a server-capped L (largest 8,393,968 at 8 MiB, 1,051,824 at 1 MiB,
   104,862,728 at 100 MiB, all < L + h) or held memory at 8 MiB near the 2 GiB case (8.4–8.6 MB vs 308.7 MB);
   *Partial (online reload broken)*: the 1 MiB and 100 MiB arms follow their online values, not the startup 8 MiB;
   *Not confirmed (heap dominated by something else)*: Δ`[B` tracks Hop within 0.998–1.15 at every L; *Not confirmed
   (control)*: the client 8 MiB control chunks at 814 cells; *Invalid*: no exception, RS up, one region, all cells.
5. **Observed vs. inferred.** Inferred: (i) Δ`[B` during the hold is the memory one scan RPC pins in the RS, because
   the cells are views on HFile block arrays (`HFileReaderImpl.java:806-817`, pool off) and the List<Result> is held by
   the parked handler. Supported by Δ `SizeCachedNoTagsKeyValue` instances = held cells + 1 in every held arm and Δ`[B`
   ≈ Hop (0.998–1.035 except A1a: +145 KB ≈ two partly used blocks on a 0.95 MB RPC, inside the frozen 2B allowance).
   (ii) The response cellblock (a second ≈ L copy after `postScannerNext`) is not in the held reading; the recorded
   `ResponseSize_max` is the operand + 0.4–120 KB (≤ 0.04 %) at every L (`jmx-per-arm.txt`), so it follows L too. (iii) The
   server's `limits.getHeapSize()` value is not exposed; it is inferred as L from the reflected field (unit) and
   `/conf` (cluster), and the per-RPC operand stops exactly at the first cell ≥ L.
6. **Deviations and gaps.** Optional unit test 4 (multi) and the optional flushed repeat were not run (A2; the multi
   path has its own case file). The cluster's RPC 2 is cap-only (A6), so 6 of ≈ 380 RPCs per value set are checked for
   the cap only. The RS transient peak (results + cellblock + Netty write) is not measured directly; held results and
   `ResponseSize_max` each follow L. The filed jstat ΔOU instrument was replaced before the freeze (A6).
7. **Core question.** Usage follows the constraint: every scan RPC stops at the first cell whose cumulative heap size
   reaches `hbase.server.scanner.max.result.size` (unit, four values, exactly k cells; cluster, three capped values,
   parts 3–4), set at startup or online, and the RegionServer memory one RPC pins rises with the key (1.09 → 8.4 →
   104.7 MB for 1 MiB → 8 MiB → 100 MiB) and stops at the table (308.7 MB for 2 GiB on a 309 MB region; part 3).
   The key caps per-RPC RS memory; a `hasFilterRow` filter makes an RPC carry a whole row (5.2 MB at 64 KiB, U9).

**Conclusion (one line):** unit A4 row "all bands hold" and cluster A7 row "all bands hold" — **confirmed** (unit
Confirmed — caps only on some paths (bypass); cluster Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/sms-readings.txt` (9 RUN lines: cells 2000/500, reflectedL = reflectedAfter = setL; LOADED/END storeFiles=0), the surefire `.txt` (1/0/0/0); `run1/cluster/run-cluster-run.out` (SETL lines 8388608 → 1048576 → 104857600 → 2147483648 → 8388608, "store files: 1", "java left: 0; ports: 0", "leftovers exit 0"), `rs-log-excerpt.txt` (4 reload lines), `daemon-flags.txt`. |
| 2. Readings | yes | `rpc.log` re-read for A8a/A8b/A8c and A1a/A1b (identical lists); `switch-lines.txt` (7 × 267228, 1 × 267306). |
| 3. Matched row | yes | Re-ran `check-unit.py` and `check-cluster.py` on the copied raw files: output identical to the run's (`diff` empty), 38/38 and 80/80. Spot-read U2 idx 0/1/20 (13/102/49 cells), U9 (500 cells, 5,156,000), `A2Ga.held.txt` (n=2, heap 309,225,944, cells 29,987) and the two JSON files (`[B` 187,908,616 → 496,581,384). |
| 4. Excluded rows | yes | Deciding numbers re-read: U1 max 72,184; cluster maxima per arm (INFO lines) vs L + h; `B8a` Δ`[B` 8,440,584 vs `A2Ga` 308,672,768. |
| 5. Observed vs. inferred | yes | Δ instances (807/93/10,170/29,987/815/807) = held cells + 1 or + 0 (`*.held.json` vs `*.base.json`); `jmx-per-arm.txt` ResponseSize_max − ScanSize_max = 425–119,965 B (≤ 0.04 %; protobuf header and per-cell framing). The verdict does not rest on (ii). |
| 6. Deviations and gaps | yes | A2/A6 in `run1/case-amended.FROZEN.md`; no runbook defect in run 1. |
| 7. Core question | yes | The audited logic (B1 + A3/A6): ceiling follows the knob at every capped value in both tiers, disallow evidence is the RPC ending at exactly the first cell ≥ L, the default/2 GiB references carry 19.5 × 1 MiB / 309 MB in one RPC, and RS held memory follows the key. |

### 5.2 Run 2?

**No** (2026-12-10). Every frozen band holds in both tiers with exact, repeatable numbers (three identical scans per
cluster value, two identical 8 MiB series 4 minutes apart), the conclusion rests on observed readings, and the result
neither refutes the case nor confirms a bypass the file did not predict.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive; both tiers Confirmed; effect caps, with
the traced row-filter bypass in the unit tier).

**Claim tested (B1, with A8's scope note):** when `hbase.server.scanner.max.result.size = L` is below the client's max
result size, every scan RPC except the last (and the first, which ends earlier at the pread switch) returns cells whose
summed heap size is in [L, L + h) — with flushed data down to one block below L — so the RegionServer memory held for
one scan response grows with L and stops growing with the table size once L is smaller than the table.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (A4 row "all bands hold") | caps only on some paths (bypass) | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed** (A7 row "all bands hold") | caps | run 1 + self-check | 2026-12-10 |

**Strict / lenient class:** both **true positive** (no owner call changes a band, a script or the verdict mapping; no
change after a reading).

**Feedback filed:** section D of the amended case file (`case-amended.md`, for the coordinator to file): verdicts,
class, amendments A1–A8, findings. No retry row (phase 1 frozen; the class is strong).

**Findings beyond the verdict** (doc/upstream candidates; check JIRA first):

1. **The server key also caps HFile block bytes per RPC, the client key does not.** `maxBlockSize` is the server-side
   `maxQuotaResultSize` only (`RSRpcServices.java:3430-3444`); with the server key binding, alternate RPCs end one cell
   early (813 vs 814 at 8 MiB, 101 vs 102 at 1 MiB) because the block counter (counted once per block, at its first
   cell) reaches L first; with the same value as a client key every RPC is 814.
2. **The RPC right after the pread→stream switch is short by ≈ 1.1–1.4 blocks** (806 cells at 8 MiB, 92 at 1 MiB, every
   repetition) when the server key binds; with the client key it is a full 814. The switch re-opens the file scanners
   between RPC 1 and 2 (`StoreScanner.java:1132-1180`); the extra block bytes it counts are not traced. Only lowers usage.
3. **The first scan RPC ends after 13 one-cell rows whatever the key** (`scanned=267228` = 26 × 10,278: each one-cell row
   is scanned twice at the row boundary), as in orders 3 and 9; the default-key scan of a 20.6 MB memstore table is
   2 RPCs, not 1.
4. **`update_all_config` reloads the region coprocessors** (RS log "System coprocessor HoldObserver loaded" after each
   "Reloading the configuration from disk"): a coprocessor's instance state does not survive an online change.
5. With the default key (100 MiB) one RPC pinned 104.7 MB of HFile blocks in the RS (plus a same-size response
   cellblock, `ResponseSize_max` 104,903,421 B), and 308.7 MB at 2 GiB: the default per-RPC ceiling is ≈ 2 × 100 MiB
   transient heap per concurrent scan handler (30 handlers).
