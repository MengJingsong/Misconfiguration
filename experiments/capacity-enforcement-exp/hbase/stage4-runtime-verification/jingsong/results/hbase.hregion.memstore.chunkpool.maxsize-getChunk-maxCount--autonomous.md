# hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.md) (queue order 66)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-09; no run 2)
>
> **Outcome class:** true positive (lenient; strict: weak true positive) — estimate positive, effect caps: unit Confirmed — caps (retained chunks after put-back = maxCount 16/32/64 for p = 0.25/0.5/1.0, 0 without the pool, 100 loaded at every p; real MSLAB path 16 of 100); cluster readings match every cap band (RS live MSLAB chunks after a full flush 6/17/34/69/126 for P = 0/0.05/0.1/0.2/1.0 with N = 0/17/34/69/353 and 126 loaded at every P; pool `created` = N; 109/92/57 pool-full lines per round), but frozen band C0 failed at P = 1.0 (N predicted 343 from a heap max read after start-up, logged 353), so the frozen cluster verdict is Not confirmed (owner call 1)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `68c603871` (the case file was last changed in `171a84d3d`), sha256 `caabd6bc21fb55ded2ac6ff86b5e89c1bff92adf24408ed9beb3204791c49504`. After the audit's amendments A1–A9 (all 2026-12-09, before any reading of run 1): **frozen sha256 `91207f49c1b25157aca93a73173174bd1ffb836a182f6b474cf3834a21933d24`** ([`run1/case-amended.FROZEN.md`](hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-09 23:58:40 EST (node0; 21:58:40 MST on pc82; daemon and surefire logs are UTC, 04:58:40 on 2026-12-10), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous/`](../harness/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous/): `TestChunkPoolMaxCountCap.java` (unit probe), `unit-run.sh`; `cluster-run.sh`, `create.rb`, `warm.rb`, `put.rb`, `flush.rb`; `chain.sh` (runs the steps in order on the node), `push.sh` (copies the harness to the node); `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.xz`; `amend.py` (inserts A1–A9), `freeze.sh`; `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): `poolSizePercentage` p = 0.0, 0.25, 0.5, 1.0 (default) on a fresh `ChunkCreator` each (1 MiB chunks, 64 MiB global memstore, index percent 0; `maxCount` 0/16/32/64), N = 100 chunks held then put back, 2 rounds, after a discarded warm-up arm; plus the real MSLAB path (100 `MemStoreLABImpl`, p = 0.25). Cluster (B3): `hbase.hregion.memstore.chunkpool.maxsize` = 0.0, 0.05, 0.1, 0.2, 1.0 (default), one standalone boot each (2 GiB heap, Parallel GC; `maxCount` N = 0/17/34/68/343), table `t` pre-split into 120 regions, 1200 puts per round (U = 120 chunks), 2 rounds with a flush each, after a discarded 12-put warm-up. |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-09. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: RegionServer heap held by MSLAB data chunks that the pool owns and keeps between uses (`maxCount × chunkSize`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit p = 0.0/0.25/0.5/1.0, cluster P = 0.0/0.05/0.1/0.2/1.0; 1.0 = default (`MemStoreLAB.java:64`) (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A7) | As filed the unit heap was `Runtime` used after `System.gc()` (TLAB error of 5–13 MiB in orders 16/26, about the p = 0.25 effect of 16 MiB) and the cluster heap the `[B` row (all byte arrays) plus `jstat`. A2/A7: TLAB-free live histogram (exact live `OnheapChunk` count + Total), in-process at the unit tier, measure-lib `live-heap` at the cluster tier. Gap named in B3d: pooled vs on-demand chunks are not separable in a histogram; the stats `created` count and the TRACE pool-full lines separate them. |
| A. Core question | usage driven to the limit and past it | Met | Unit N = 100 > 16/32/64; cluster U = 120 chunks > N = 17/34/68 (P = 0.05/0.1/0.2); P = 1.0 (N = 343) is the non-binding control. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls (P = 0 no pool, P = 1.0 non-binding, round 2 reuse, fresh creator per arm). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | "≈ 100", "± 4", "≈ 2 MiB × (N_P − s0)", "± 8 MiB" became frozen bands with instrument resolutions and a source-traced allowance (A = 10 chunks: 8 system stores + 2 snapshot segments). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A4, A9) | Rows for exceed, retention follows demand, growth over rounds, flat, limit not reached, no stats line exist; A4/A9 add missing/NA and heap-not-explained mappings. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A2, A5) | Unit: `fromPool` < `held` (N − e chunks on demand). Cluster as filed: only the 300-s stats line; A5 sets the `ChunkCreator` logger to TRACE, so each on-demand chunk past the cap logs `The chunk pool is full. Reached maxCount= N` (`ChunkCreator.java:193-197`). |
| B. Logic | alternative explanations and their controls | Met | P = 0 (no pool), P = 1.0 (non-binding), same workload per P, round 2, no reads (no scanner holds a segment), `optionalcacheflushinterval=0`; A5 holds compaction out; the heap tuner stays off (no min/max range keys). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | As filed: `mvn -am install` (shared `~/.m2`), a source build of the cluster, `rsync ~/hbase-2.6.7`, default ports on a shared node, `master stop` (refuses without `--shutDownCluster` in 2.6.7, found by the pre-freeze instcheck). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A6) | Fixed waits ("wait for the next stats line", "sleep 15") replaced by completion conditions (shell returns + 120 `Finished flush` lines; next stats line); warm-up and reading points B/L/F made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Probe and scripts written as step-1 work; pc82 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 100 MiB under `-Xmx2200m`. Cluster: 120 × 2 MiB = 240 MiB of chunks under the 2 GiB heap (global memstore 763 MiB; cell data 1200 × 130 B, no size-triggered flush); < 10 MB data per boot; ~11 min per boot (two 300-s stats lines). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ChunkCreator.java:76-77, 83-104, 120-129, 177-209, 237-278, 325-348, 360-398, 468-489, 594-622`, `MemStoreLABImpl.java:73, 105-118, 182-211, 263-299, 319-341`, `MasterRegionFactory.java:88-101`, `FSTableDescriptors.java:145-180` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run the probe from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install`; module-default argLine; JDK 8 | A1 (2026-12-09) | shared `~/.m2`; order 43 |
| R2 | Warm-up arm; chunk list local to `load()`; drop `labs` before the closed reading; TLAB-free in-process live histogram (OnheapChunk count + Total); no asserts; trace every retained copy | A2 | orders 7, 16, 26; Hadoop batch lesson; `currChunk` kept after `close()` |
| R3 | Unit bands U0–U6, M1–M3 with resolutions and allowances | A3 | orders 26/28/30 |
| R4 | Unit verdict mapping incl. missing/NA | A4 | every outcome needs a row |
| R5 | Node distribution copy, `hbase-daemon.sh`, `master stop --shutDownCluster`, non-default ports, TRACE on `ChunkCreator`, compaction held out | A5 | environment.md §4; disallow evidence; instcheck: plain `master stop` refuses |
| R6 | Region list, warm-up (12 puts + flush) before the baseline; reading points B/L/F; completion conditions instead of fixed waits; marks | A6 | orders 5–7 |
| R7 | measure-lib `live-heap` with `OnheapChunk` counts instead of `[B`/`jstat`; N from the heap max; retained-copy trace and allowance A = 10 | A7 | count every retained copy |
| R8 | Cluster bands C0–C7; side observations recorded only | A8 | orders 26/28/30 |
| R9 | Cluster verdict mapping incl. missing/NA | A9 | every outcome needs a row |
| R10 | (stage 3) B3e step 2 `start-hbase.sh` and step 11 `stop-hbase.sh`/`jps` work in standalone, but a stop needs `--shutDownCluster` when called as `hbase master stop`; B2a `rsync ~/hbase-2.6.7` and `-am install` should use a per-case copy | left for stage 3 (section D) | runbook portability |
| R11 | (stage 3) B3f's "B2 − B0 ≈ 2 MiB × (N_P − s0)" assumes the baseline holds no pool chunk; any warm-up or system write before B0 fills the pool first, so absolute retained-chunk counts are the robust observable | left for stage 3 (A8 applies it here) | design robustness |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-09); sha256 from `run1/analysis-scripts-at-freeze.sha256`. Known-answer
inputs: `harness/known-answer.tar.xz` (built by `known_answer.py` from the real instcheck outputs), results
`run1/known-answer-results.txt` (**18/18 MATCH**).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `dcf302a860a0b0ecf9767b79af9bb3648da88d59a1b949d99a887e20dfb0f0ee` | `u-pass` → Confirmed / Confirmed; `u-refute-created` (created 17 > 16) → Refuted / Refuted; `u-refute-retained` (flushed 40 > 16) → Refuted / Refuted; `u-refute-mslab` (closed chunks 40) → Refuted / Refuted; `u-malformed-missing` → Not confirmed / Not confirmed; `u-na` (chunks=NA) → Not / Not; `u-heap` (+10 MiB) → Not / Not; `u-control` (loaded 30) → Not / Not; `u-mslab-missing` → Not / Not | `run1/prefreeze/unit/readings.txt` (N = 40, all arms + MSLAB): every CAP/MSLAB field read by hand against the probe source; per chunk 1,048,804 B; analyzer Confirmed |
| `analyze_cluster.py` | `a5a5244449c20e14ac2a63085b1f59d91da8a8c5f1020422585571c12adeb7ac` | `c-pass` → Confirmed / Confirmed; `c-refute-over` (R_F1 = N + 20) → Refuted / Refuted; `c-flat` (R_F1 = 17 at every P > 0) → Refuted / Refuted; `c-malformed` (garbled heap JSON) → Not / Not; `c-na-stats` (no stats line) → Not / Not; `c-control-fail` (R_L1 = 60) → Not / Not; `c-heap` (+100 MiB) → Not / Not; `c-no-trace` (pool-full lines blanked) → Not / Not; `c-premature-flush` (a `t` flush outside the windows) → Not / Not | `run1/prefreeze/cluster/P000` (no pool) and `P005` (binding, N = 17, 109 pool-full lines per round): every band checked by hand against `master.log.copy`, `heap-*.json`, `marks.txt`, `t-regions.txt`; analyzer Confirmed. The instcheck found the `master stop` defect (A5) and the per-boot heap-max drift (A7, C0 uses each boot's value). |
| `known_answer.py` | `559b69f2981f2fd3875aeb1c63ac53b39f99fc469aeda3c0ad46e5e1b9103b02` | builds the inputs above; 18/18 MATCH | — |
| `TestChunkPoolMaxCountCap.java` (probe) | `84a6b0efbf5329c008a6283fd100cbadb6c2f9bcb663fbefe5d9a031734c43a1` | — | unit instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `create.rb`, `warm.rb`, `put.rb`, `flush.rb`, `amend.py` | see `run1/analysis-scripts-at-freeze.sha256` | — | used by the instchecks (`cluster-run.sh` `bc6969d9…`: the stop fix and the wrapper wait were added after the P000 instcheck, before P005's) |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `live-heap` (classes), `direct` (attach warm-up), `jmx` (heap max), `wait-log`, `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-09 (node0 EST 23:36 audit start, 23:58:40 freeze, run 1 23:58:44 – 00:44:03 on 2026-12-10; node MST two hours earlier; daemon/surefire logs UTC 04:58–05:44 on 2026-12-10) | not done |
| Node (CloudLab name and type) | `pc82` (`node1` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o66` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (`-Dhadoop.profile=3.0`, online) | |
| Local source copy | `copy-source.sh` copy of the repository's `systems/hbase/source/` (rel/2.6.7) at repository HEAD `68c603871`, in the run folder `src/` (probe added; nothing installed) | |
| Case-file commit / harness commit | `171a84d3d` (case file as filed) / harness not committed (filed by the coordinator) | |
| Storage for node data | `/mydata` (local disk); cluster distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-08 on pc82) | |
| Full logs (path, outside the repo) | `pc82:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount-run1/` (`unit/`, `cluster/{instcheck,main}/<arm>/`, `chain/`) | |

JVMs: unit surefire JVM `-Xmx2200m -Xms1000m` (module default, Parallel GC; printed by the probe, max heap
2,051,014,656 B). Cluster: one standalone JVM per P, `-Xmx2g -XX:+UseParallelGC` (+ GC log), `MemoryMXBean` max
2,000,158,720 B (P = 0.0–0.2) and 2,000,683,008 B (P = 1.0) when read after start-up; the global memstore size the server logged at pool creation (`MemStoreFlusher: globalMemStoreLimit=`) was 776.2 / 774.8 / 762.6 / 771.8 / 785.8 MiB, i.e. a heap max of 1,906–1,965 MiB at that moment (see §4.2, C0).

## 3. Runbook defects

None during run 1. The as-filed runbook problems were found in the audit and fixed before the freeze (A1, A5, A6); the
pre-freeze instcheck found that `hbase master stop` refuses to stop a standalone master without `--shutDownCluster`
(fixed in A5 before the freeze; the P000 instcheck boot was stopped by the script's kill fallback).

## 4. Run 1

**Scope:** both tiers, all values. Unit: 2026-12-09 23:58:44–23:59:15 EST (one surefire JVM, 5.03 s). Cluster:
2026-12-09 23:59:15 EST – 2026-12-10 00:44:03 EST (node 21:59:15–22:44:03 MST; logs UTC 04:59–05:44), P = 0.0, 0.05, 0.1, 0.2, 1.0 one after the other (`chain.sh`). **Command log:**
`hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous/run1/chain.log`,
`run1/unit/unit-run-run.log`, `run1/cluster/<arm>/cluster-run.log`. Analyzer outputs (frozen scripts):
`run1/unit/analyze_unit.out`, `run1/cluster/analyze_cluster.out`.

### 4.1 Readings

**Unit tier** — `run1/unit/readings.txt` (N = 100; deltas to each arm's baseline, taken before its `ChunkCreator`).

| p (maxCount m) | stage | created | fromPool / held | mapped / poolSize | live OnheapChunk Δ | live-heap Total Δ | Bands |
|---|---|---|---|---|---|---|---|
| 0.0 (0) | loaded-r1 / -r2 | 0 / 0 | 0 / 100 (100 on demand) | 100 / 0 | 100 / 100 | 100.02 / 100.02 MiB | U0–U2, U5 PASS |
| 0.0 (0) | flushed-r1 / -r2 | 0 / 0 | — | 0 / 0 | 0 / 0 | +2.2 KB / +2.2 KB | U3, U4, U6 PASS |
| 0.25 (16) | loaded-r1 / -r2 | 16 / 16 | 16 / 100 (84 on demand) | 100 / 0 | 100 / 100 | 100.02 / 100.03 MiB | PASS |
| 0.25 (16) | flushed-r1 / -r2 | 16 / 16 | — | 16 / 16 | 16 / 16 | 16.01 / 16.01 MiB | PASS |
| 0.5 (32) | loaded-r1 / -r2 | 32 / 32 | 32 / 100 (68 on demand) | 100 / 0 | 100 / 100 | 100.03 / 100.03 MiB | PASS |
| 0.5 (32) | flushed-r1 / -r2 | 32 / 32 | — | 32 / 32 | 32 / 32 | 32.01 / 32.01 MiB | PASS |
| 1.0 (64) | loaded-r1 / -r2 | 64 / 64 | 64 / 100 (36 on demand) | 100 / 0 | 100 / 100 | 100.02 / 100.02 MiB | PASS |
| 1.0 (64) | flushed-r1 / -r2 | 64 / 64 | — | 64 / 64 | 64 / 64 | 64.02 / 64.02 MiB | PASS |
| MSLAB path, 0.25 (16) | live (100 labs) | 16 | — | 100 / 0 | 100 | 100.70 MiB | M1 PASS |
| MSLAB path, 0.25 (16) | closed, labs dropped | 16 | — | 16 / 16 | 16 | 16.65 MiB | M2, M3 PASS |

Surefire: `Tests run: 2, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/org.apache.hadoop.hbase.regionserver.TestChunkPoolMaxCountCap.txt`).
Pool lines: `Allocating data MemStoreChunkPool with chunk size 1 MB, max count 32 / 16 / 32 / 64 / 16` (warm-up,
arms, MSLAB) and `data poolSizePercentage is less than 0. So not using pool` at p = 0 (`run1/unit/pool-lines.txt`).
Analyzer: 71/71 band checks PASS, `VERDICT: Confirmed - caps` (`run1/unit/analyze_unit.out`).

**Cluster tier** — `run1/cluster/<arm>/` (R = live `OnheapChunk` instances, T = live-heap Total, both from measure-lib
`live-heap`; U = 120; A = 10; readings B (after warm-up), L_r (after round r's 1200 puts), F_r (after its flush)).

| P | N (pool line; frozen C0 prediction) | Observable | Reading | Band | Evidence |
|---|---|---|---|---|---|
| 0.0 | no data pool (`data poolSizePercentage is less than 0`) | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 6 / 126 / 6 / 126 / 6 | C0, C2, C3, C4 PASS | `P000/heap-*.json`, `P000/pool-lines.txt` |
| 0.0 | | pool-full lines r1 / r2; heap T_F − T_B (ΔR) | 0 / 0; +16.4 / +19.1 MiB (0) | C6, C7 PASS | `P000/master.log.copy.gz`, `heap-*.json` |
| 0.05 | 17; 17 | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 17 / 126 / **17** / 126 / **17** | C0, C2–C4 PASS | `P005/heap-*.json` |
| 0.05 | | stats after r1 / r2: pool size, created, reused | 11, **17**, 11 / 14, **17**, 22 | C5 PASS | `P005/pool-stats-lines.txt` |
| 0.05 | | pool-full TRACE lines r1 / r2 | 109 / 109, all `maxCount= 17` | C6 PASS | `P005/master.log.copy.gz` |
| 0.05 | | heap T_F − T_B (ΔR) r1 / r2; residual | +16.5 / +20.1 MiB (0); +16.5 / +20.1 MiB | C7 PASS | `P005/heap-*.json` |
| 0.1 | 34; 34 | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 18 / 126 / **34** / 126 / **34** | C0, C2–C4 PASS | `P010/heap-*.json` |
| 0.1 | | stats r1 / r2 | 28, **34**, 12 / 31, **34**, 40 | C5 PASS | `P010/pool-stats-lines.txt` |
| 0.1 | | pool-full lines r1 / r2 | 92 / 92, all `maxCount= 34` | C6 PASS | `P010/master.log.copy.gz` |
| 0.1 | | heap T_F − T_B (ΔR) r1 / r2; residual | +48.5 / +51.6 MiB (16); +16.5 / +19.6 MiB | C7 PASS | `P010/heap-*.json` |
| 0.2 | 69; 68 (±1) | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 18 / 126 / **69** / 126 / **69** | C0, C2–C4 PASS | `P020/heap-*.json` |
| 0.2 | | stats r1 / r2 | 63, **69**, 12 / 66, **69**, 75 | C5 PASS | `P020/pool-stats-lines.txt` |
| 0.2 | | pool-full lines r1 / r2 | 57 / 57, all `maxCount= 69` | C6 PASS | `P020/master.log.copy.gz` |
| 0.2 | | heap T_F − T_B (ΔR) r1 / r2; residual | +118.5 / +121.6 MiB (51); +16.5 / +19.6 MiB | C7 PASS | `P020/heap-*.json` |
| 1.0 (default) | **353; 343 (±1)** | N vs frozen prediction | 353 ≠ 343 ± 1 | **C0 FAIL** | `P100/pool-lines.txt`, `P100/heap-mxbean.json` (max 2,000,683,008 B read after start-up) |
| 1.0 | | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 18 / 126 / **126** / 126 / **126** | C2–C4 PASS | `P100/heap-*.json` |
| 1.0 | | stats r1 / r2 | 120, **126**, 12 / 122, **126**, 132 | C5 PASS | `P100/pool-stats-lines.txt` |
| 1.0 | | pool-full lines r1 / r2 | 0 / 0 | C6 PASS | `P100/master.log.copy.gz` |
| 1.0 | | heap T_F − T_B (ΔR) r1 / r2; residual | +232.5 / +235.8 MiB (108); +16.5 / +19.8 MiB | C7 PASS | `P100/heap-*.json` |
| all | | C1 per P | 120 regions; 12 / 120 / 120 regions flushed in the warm-up / r1 / r2 windows; no `t` flush outside them; no compaction requested | C1 PASS | `P*/flush-lines.txt`, `t-regions.txt` |

Every boot: one JVM `-Xmx2g -XX:+UseParallelGC` (`P*/cluster-run.log`), `master stop --shutDownCluster` rc 0,
leftovers clean after the stop (`P*/leftovers.json`). Frozen analyzer: every band PASS except **C0 at P = 1.0**,
`VERDICT: Not confirmed (bands failed: C0)` (`run1/cluster/analyze_cluster.out`; the log copies are gzipped in
`run1/`, gunzip them before re-running it). Beside it (not frozen, written after the readings, owner call 1):
`harness/lenient_c0.py` re-checks C0 with the global memstore size each boot logged when it built its pools
(`MemStoreFlusher: globalMemStoreLimit=776.2/774.8/762.6/771.8/785.8 M`): predicted N = 17/34/69/353, equal to the
logged N at every P, all PASS (`run1/cluster/lenient_c0.out`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. The knob reached the check: `maxCount` 0/16/32/64 [observed: `run1/unit/pool-lines.txt`,
   `readings.txt`]; usage passed every limit: 100 live chunks and +100.02 MiB at every p [observed: loaded lines];
   fixed settings (1 MiB chunk, 64 MiB global, initial 0, index 0, fresh creator per arm, executors shut down) are in
   the probe [observed: `harness/TestChunkPoolMaxCountCap.java`]; arm baselines held 0 chunks [observed: `ARM-BEGIN`].
2. **Readings** — nothing unusual; round 2 repeats round 1 to the chunk and within 4 KB of heap.
3. **Matched row** — B2g row 1, "`created1 == min(100, maxCount)`, `created2 == created1`, retainedMiB ≈ maxCount":
   created = 16/32/64 = maxCount, flushed live chunks = mapped = poolSize = 16/32/64, Total +16.01/32.01/64.02 MiB
   [observed: `readings.txt`], with control row 5 (heldMiB ≈ 100 for all p: +100.02 MiB, 100 chunks) and the p = 0
   control (+2.2 KB, no chunk) [observed]. Disallow evidence: 84/68/36 chunks per round came back with
   `isFromPool() == false` once `created` reached `maxCount` [observed: `fromPool`, `held`]. Real MSLAB path: 100
   `MemStoreLABImpl` each took a chunk (mapped 100), `created` stopped at 16, and after `close()` 16 chunks (+16.65 MiB,
   including the test frame's `Configuration`) remained [observed: MSLAB lines].
4. **Excluded rows** — row 2 (created > maxCount or created2 > created1): equal [observed]. Row 3 (retainedMiB ≈ 100
   for p < 1): 16/32/64 [observed]. Row 4 (retained ≈ 0 with idle == maxCount): live chunks = idle [observed]. Row 6
   (`mslabPathCap` created ≠ 16): 16 [observed].
5. **Observed vs. inferred** — the conclusion rests on observed counts and heap; the only inference is that the live
   `OnheapChunk` instances after `putbackChunks` are the pool's [inferred: the probe holds only ids;
   `mapped == poolSize == chunks`].
6. **Deviations and gaps** — none from the frozen design. `directPoolCap` drives `ChunkCreator` directly;
   `mslabPathCap` and the cluster tier cover the memstore path.
7. **Core question** — retained heap after put-back followed the knob exactly (16/32/64 chunks for p = 0.25/0.5/1.0,
   0 without the pool) while the load held 100 chunks at every p; the check's operand never passed `maxCount` and every
   chunk past it was made on demand and freed. The constraint caps the pool-retained heap at `maxCount × chunkSize`.

**Conclusion (unit, one line):** B2g row 1 (with control row 5) — **confirmed**: Confirmed — caps.

**Cluster tier**

1. **Validity** — valid for the claim; one frozen band failed. Knob reached the limit: pool lines N = 17/34/69/353
   and the no-pool line at P = 0 [observed: `P*/pool-lines.txt`]. N equals (int)(G × 0.9P / 2 MiB) with the G each
   boot logged at init (776.2 … 785.8 MiB) [observed: `master.log.copy.gz`, `lenient_c0.out`], but at P = 1.0 not
   the frozen C0 prediction 343 ± 1, which used a heap max read about two minutes after start-up (2,000,683,008 B)
   [observed: `P100/heap-mxbean.json`]: the Parallel-GC heap max that `MemoryMXBean` reports moves as the survivor
   spaces are resized, and it was 1,906–1,965 MiB at pool creation across the five boots [inferred: G / 0.4 from the
   logged limits]. Same workload at every P: 120 regions, 120 flushed per round, no premature flush or compaction
   [observed: `flush-lines.txt`]; usage passed every binding cap: 126 live chunks before each flush at every P
   [observed: `heap-L*.json`]. Held fixed: one 2 GiB Parallel-GC JVM, initial 0, MSLAB on, optional flush off,
   compaction threshold 100 [observed: `P*/conf/hbase-site.xml`, `cluster-run.log`].
2. **Readings** — nothing contradicts another. The 6 chunks at P = 0 are the system stores' current chunks; at P > 0
   the stats line after round 1 shows pool size N − 6 with created N (6 pool chunks in system segments), and N − 3
   after round 2 (system flushes in between) [observed: `pool-stats-lines.txt`] — inside A.
3. **Matched row** — B3g row 1 (as amended A8/A9: R_F ≈ min(N, U + s) and heap following the retained chunks): R_F = 6 /
   17 / 34 / 69 / 126 for P = 0 / 0.05 / 0.1 / 0.2 / 1.0 = min(N, 126) [observed: `heap-F*.json`], heap above the
   baseline +16.4 / 16.5 / 48.5 / 118.5 / 232.5 MiB after round 1 with residuals ≤ 20.1 MiB against ΔR × 2 MiB
   [observed]. Control rows: loaded usage the same at every P (R_L = 126) and P = 0 retains only the 6 system chunks
   [observed]. Disallow branch: 109 / 92 / 57 pool-full TRACE lines per round at P = 0.05 / 0.1 / 0.2, each
   `Reached maxCount= N` — exactly R_L − N (126 − 17, 126 − 34, 126 − 69) [observed]; stats `created` = N.
   **But** the frozen mapping (A9) sends any failed band to Not confirmed, and C0 failed at P = 1.0, so the frozen
   verdict is **Not confirmed** [observed: `analyze_cluster.out`].
4. **Excluded rows** — row "C > N_P": created = N at every binding P, 126 < 353 at P = 1.0. Row "B2 − B0 ≈ 240 MiB
   for P ≤ 0.2" (retention follows demand): 17/34/69 chunks retained. Row "C2 > C1 or growth": R_F2 = R_F1 and
   created unchanged at every P. Row "B1 ≪ 240 MiB": R_L = 126 at every P. Row "no stats line": present [all observed].
5. **Observed vs. inferred** — inferred: (a) the 6 non-`t` chunks are current chunks of system-store active segments
   [inferred: present at P = 0 too, where only active segments can hold chunks]; (b) the chunks retained at P > 0 are
   pool chunks [inferred: R_F = created = N at binding P, R_F = R_B at P = 0]; (c) the C0 miss is the heap-max read
   time, not the knob [inferred from the logged global memstore limit, which predicts N exactly].
6. **Deviations and gaps** — none from the frozen design; the C0 miss is a band set on the wrong instrument reading
   (owner call 1). Pooled vs on-demand chunks are not separable in the histogram; the stats `created` count and the
   pool-full lines separate them.
7. **Core question** — usage before the flush was the same at every P (126 chunks ≈ 252 MiB), and what the server
   kept after the flush followed the knob: 6 (system only), 17, 34, 69 chunks at P = 0, 0.05, 0.1, 0.2 and all 126 at
   the non-binding default (parts 1, 3); the check's operand stopped at N and every further chunk was made on demand
   and freed (part 3); a second cycle kept the same count (part 4). The readings show the key capping the heap pinned
   by MSLAB chunks between flushes at `maxCount × 2 MiB`; the frozen verdict is Not confirmed only because of C0.

**Conclusion (cluster, one line):** frozen: **Not confirmed** (band C0 failed at P = 1.0; every cap band passed); with
owner call 1 applied (C0 on the logged global memstore size): B3g row 1 with control rows — Confirmed — caps.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/pool-lines.txt` (max count 32/16/32/64/16, no-pool at 0) and the loaded lines (100 chunks); cluster `P*/pool-lines.txt` (17/34/69/353, no-pool), the five `globalMemStoreLimit` lines in `master.log.copy.gz`, `P100/heap-mxbean.json` (2,000,683,008 B), `P*/conf/hbase-site.xml`, the JVM args in `cluster-run.log`. The C0 miss is real in the frozen script and recorded as such. |
| 2. Readings | yes | `P005/pool-stats-lines.txt`: pool size 11 then 14 with created 17 — consistent with 6 then 3 pool chunks in system segments. |
| 3. Matched row | yes (unit) / frozen Not confirmed (cluster) | Re-read `heap-F1.json`/`heap-F2.json` of all arms (6/17/34/69/126), the stats lines (created = N) and the first pool-full line of P005/P010/P020 (`Reached maxCount= 17`, `= 34`, `= 69`); unit flushed lines (mapped = chunks = 16/32/64) and MSLAB lines (16). `analyze_cluster.out` maps the C0 failure to Not confirmed as frozen. |
| 4. Excluded rows | yes | No R_F above N + A, no growth, not flat, created never above N; unit created never above m. |
| 5. Observed vs. inferred | yes | (a) `P000/heap-*.json` = 6 chunks with no pool; (b) R_F = created = N; (c) `lenient_c0.out` predicts N exactly from the logged limit at every P. |
| 6. Deviations and gaps | yes | `run1/chain.log`: steps in order, rc 0; frozen scripts unchanged (sha256s match `run1/analysis-scripts-at-freeze.sha256`); `lenient_c0.py` is new, written after the readings, run beside the frozen analyzer. |
| 7. Core question | yes | Both tiers' readings answer "caps" for the pool-retained heap; the cluster tier's frozen verdict does not settle because of C0. |

### 5.2 Run 2?

**No** — 2026-12-10. Every part holds on observed readings with exact counts; the only open point is a band defect
(C0 instrument timing) that a repeat run of the same frozen design would reproduce, so it is an owner call, not a run-2
question. Phase 1 is frozen (no stage 4-R).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive (lenient) / weak true positive (strict).

**Claim tested (B1):** with MSLAB on (on-heap memstore), the data pool never creates more than `maxCount` chunks, and
after all memstores are flushed the memory the server retains in MSLAB chunks equals `min(peak concurrent chunk demand,
maxCount) × chunkSize`, scaling with `maxsize` and not with demand once demand exceeds `maxCount`; live chunk memory
during the workload is not capped. "Confirmed" below means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1 with control row 5: retained 16/32/64 chunks (+16.01/32.01/64.02 MiB) = maxCount for p = 0.25/0.5/1.0, 0 at p = 0; 100 chunks loaded at every p; created = maxCount, rest on demand; no growth in round 2; real MSLAB path: created 16 of 100, 16 retained after close | caps | run 1 + self-check | 2026-12-09 |
| Cluster | **Not confirmed** (frozen: band C0 failed at P = 1.0, N 353 vs predicted 343 ± 1). Every cap band passed: live chunks after flush 6/17/34/69/126 for P = 0/0.05/0.1/0.2/1.0 (N = 0/17/34/69/353; 126 loaded before every flush), heap +16.4/16.5/48.5/118.5/232.5 MiB, stats created = N, 109/92/57 pool-full lines per round, same in round 2. With owner call 1 (C0 on the logged global memstore size): Confirmed — caps | caps (readings); frozen verdict does not settle | run 1 + self-check | 2026-12-09 |

**Positive control:** not required (positive estimate); the P = 0 arm (no pool, only system chunks retained) and the
non-binding default (retention = usage) bracket the binding values.

**Outcome class — one-line reason:** strict: unit Confirmed — caps, cluster Not confirmed (C0) → **weak true
positive** (tier rule); lenient (owner call 1: C0 judged on the global memstore size the server logged at pool
creation, which predicts N exactly at all five P) → both tiers Confirmed — caps → **true positive**.

**Owner calls:** (1) Band C0 (frozen A8) predicted N from `MemoryMXBean` heap max read after start-up × 0.4; at P = 1.0
that gave 343 ± 1 while the server logged 353 — the Parallel-GC heap max it read at init was 1,965 MiB (logged
`globalMemStoreLimit=785.8 M`), not 1,908 MiB. The case's own B3b said "the exact N_P is the one logged at startup and
is the value to use". Proposal: judge C0 on the logged limit (`lenient_c0.py`: all five P PASS); cluster → Confirmed —
caps; class → true positive.

**Findings beyond the verdict (recorded only):** (1) the global memstore size (and so `maxCount`) a 2 GiB Parallel-GC
server computes at start-up varied by 3 % across five identical boots (762.6–785.8 MiB), apparently because the `MemoryMXBean` heap max HBase reads moves with Parallel-GC survivor sizing
[inferred: same -Xmx2g every boot]; at the default P = 1.0 that alone moves `maxCount` between 343 and 353 —
the pool cap is not reproducible to the chunk across restarts. (2) Chunks held by the 6 system stores (hbase:meta,
hbase:namespace, master:store) count against `maxCount` in standalone mode (stats pool size N − 6 after round 1).
(3) With the default P = 1.0 the server kept 126 idle-or-system chunks (252 MiB of a 2 GiB heap) after a full flush;
the pool may keep up to 353 × 2 MiB = 706 MiB (0.9 × the global memstore).

**Feedback filed:** the case file's section D text is in `case-amended.md` (to be copied by the coordinator); amendments
A1–A9 (2026-12-09) as listed in §1. No section of the claim is refuted.

## Strict / lenient (owner rule 2026-12-09, not ruled individually)

- **Strict** (literal result of the frozen design): weak true positive
- **Lenient** (with the correction the owner call proposes): true positive
- **Design changed after readings:** no

Owner call 1 (order 66): cluster band C0 predicted pool size 343 ± 1 from a heap max read after start-up; the RegionServer logged 353. Judged on the global memstore limit the server logs when it builds the pool (the case's own B3b), C0 holds at all five P (`lenient_c0.py`) and the cluster tier is Confirmed — caps. Finding: the global memstore size differed across five identical 2 GiB boots (762.6–785.8 MiB).
