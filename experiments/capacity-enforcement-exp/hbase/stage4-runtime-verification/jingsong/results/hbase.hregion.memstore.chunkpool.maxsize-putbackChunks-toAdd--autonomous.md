# hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous.md) (queue order 67)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: chunks kept after put-back = maxCount 128 / 512 / 1024 for p = 0.125 / 0.5 / 1.0 and 0 without the pool, 1536 loaded at every p; a tune-down to maxCount 256 while all 1024 chunks were in use made the target check reject 768 returned chunks, leaving 256 (+64.06 MiB) against 1024 (+256.21 MiB) without the tune; cluster: RS live MSLAB chunks after a full flush 259 / 184 / 92 / 36 / 3 for P = 1.0 / 0.5 / 0.25 / 0.1 / 0.0 with N = 368 / 184 / 92 / 36, 259 loaded at every P, live heap +482.2 / 332.3 / 148.1 / 36.2 / 2.1 MiB, pool `created` = N and 75 / 167 / 223 pool-full lines where the cap binds)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `2ba53022b`, sha256 `8d49d5799b304e3fa7ecf02a3ceabab9b01eb53aa7468250c81da2b63bd8e0d7`. After the audit's amendments A1–A9 (all 2026-12-10, before any reading of run 1): **frozen sha256 `b9a83242b6b1c5c41267cfad05bf2a85be10dd4f58579f4e438a76733d560155`** ([`run1/case-amended.FROZEN.md`](hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 00:34:38 EST (22:34:39 MST on pc72; 05:34:39 UTC, the time zone of the daemon and surefire logs), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous/`](../harness/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous/): `TestChunkPoolMaxSizeCap.java` (unit probe), `unit-run.sh`; `cluster-run.sh`, `flush.rb`; `chain.sh` (runs the steps one after the other on the node), `push.sh` (copies the harness to the node); `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.xz`; `amend.py` (inserts A1–A9), `freeze.sh`; `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): `poolSizePercentage` p = 0.0, 0.125, 0.5, 1.0 (default) on a fresh `ChunkCreator` each (256 KiB chunks, 256 MiB global memstore, index percent 0: `maxCount` 0 / 128 / 512 / 1024), n = 1536 chunks taken then put back; control n = 200 at p = 1.0; p = 1.5 (out of range); tune-down pair (1024 chunks taken, `onHeapMemoryTune(64 MiB)` → `maxCount` 256, all returned) and no-tune control; after a discarded warm-up arm. Cluster (B3): `hbase.hregion.memstore.chunkpool.maxsize` = 1.0 (default), 0.5, 0.25, 0.1, 0.0 and a small-workload control at 0.1, one pseudo-distributed boot each (RS 2 GiB G1, N = 368 / 184 / 92 / 36 / no pool), PE `--presplit=8 --rows=125000 --valueSize=1000 --writeToWAL=false sequentialWrite 4` (U = 256 chunks; control 10,000 rows, U = 24), one flush, after a discarded warm-up with the same rows and 10-B values. |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: RegionServer heap pinned by idle pooled MSLAB data chunks (`maxCount × chunkSize`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit 0 / 0.125 / 0.5 / 1.0, cluster 1.0 / 0.5 / 0.25 / 0.1 / 0.0 (1.0 = default, `MemStoreLAB.java:64`; no `hbase-default.xml` entry) (B2b, B3b). The target line (392) binds only after a runtime `maxCount` decrease; B2b/B2c drive it with `onHeapMemoryTune`, B3h says why the cluster cannot. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A6, A7) | As filed: unit `MemoryMXBean` after `System.gc()` (TLAB error 5–13 MiB > ±8 MiB band), cluster `jstat` (G1 used includes garbage). A2/A7 use a TLAB-free live histogram (Total + exact live `OnheapChunk` instances; in-process at the unit tier, measure-lib `live-heap` at the cluster tier). Gap named in B3d: pooled vs on-demand chunks are not separable in a histogram; the stats line and the TRACE pool-full lines cover it. |
| A. Core question | usage driven to the limit and past it | Met | Unit n = 1536 > 1024; cluster U = 256 > N = 184 / 92 / 36; P = 1.0 (N = 368) and the 10,000-row control are non-binding controls. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls (no pool, below cap, no-tune). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | "≈", "±8 MiB", "±2" replaced by frozen bands with resolutions and a source-traced allowance (A = 6 chunks). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A4, A9) | Rows exist for exceed, flat, drop to 0, control, premature flush, tune-down not enforced; added missing/NA and heap-not-explained mappings. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A3, A5) | Unit: `fromPool` vs `held` (on-demand chunks at line 369) and `rejected` (line 392 false branch). Cluster as filed: only the 300-s stats line; A5 sets the `ChunkCreator` logger to TRACE (`The chunk pool is full. Reached maxCount= N`, `ChunkCreator.java:194-196`). |
| B. Logic | alternative explanations and their controls | Met | P = 0 (no pool), P = 1.0 and small workload (non-binding), no-tune control, identical workload/heap per P, tuner off (`tuneOn=false`), compaction held out (A5). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | As filed: `mvn -am install` into the shared `~/.m2`, a source build of the cluster, `HBASE_REGIONSERVER_OPTS=-XX:+UseG1GC` next to `bin/hbase`'s default CMS (conflict); a warm-up with other `--rows` would keep other split points. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A6) | Flush completion = 8 `Finished flush` lines; wait for the next stats line; the 12,500-row control could reach M = 36 with system chunks → 10,000 rows. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Harness written here; pc72 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 384 MiB under `-Xmx2200m`. Cluster: memstore heapSize 564 MB under the global lower mark 0.95 × 0.4 × 2 GiB = 816 MB (instcheck flush `heapSize` = rows × 1128 B); 0.5 GB HFiles per boot; ~5.5 min per boot. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ChunkCreator.java:92-104, 180-203, 360-398, 425-461, 468-497, 594-622`, `MemStoreLAB.java:62-64`, `MemStoreLABImpl.java:263-299`, `OnheapChunk.java:38-44`, `HRegionServer.java:1804-1825`, `PerformanceEvaluation.java:354-400, 475-485` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run the probe from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install`; module-default argLine | A1 (2026-12-10) | shared `~/.m2`; order 43 |
| R2 | Warm-up arm; chunk list local to `load()`; TLAB-free in-process histogram; tune call on the pool itself, no Mockito mock; heap readings for the tune arms; every retained copy traced | A2 | orders 2, 7, 16, 26; Hadoop batch lesson |
| R3 | Unit bands U0–U6 with resolutions | A3 | orders 26/28/30 |
| R4 | Unit verdict mapping incl. missing/NA | A4 | every outcome needs a row |
| R5 | Node distribution copy, `hbase-daemon.sh`, `HBASE_OPTS=-XX:+UseG1GC`, non-default ports, TRACE on `ChunkCreator`, compaction held out | A5 | environment.md §4; CMS/G1 clash; disallow evidence |
| R6 | Warm-up PE with the same rows (same split points) + flush before the baseline; reading points B/L/F/F60; 8-region flush completion; control at 10,000 rows | A6 | orders 5–7; PE `checkTable` |
| R7 | measure-lib `live-heap` with `OnheapChunk` counts; absolute counts (warm-up chunks are reused); U per region, N from heap max, allowance A = 6 | A7 | count every retained copy |
| R8 | Cluster bands C0–C7; side observations recorded only | A8 | orders 26/28/30 |
| R9 | Cluster verdict mapping incl. missing/NA | A9 | every outcome needs a row |
| R10 | (stage 3) B3h: say that the cluster tier tests line 369's cap, not the target line 392, which binds only after a heap-tuner decrease (claimed in B1's second sentence, tested only in B2) | left for stage 3 (section D) | does not change the claim |
| R11 | (stage 3) On JDK 8, `-XX:+UseG1GC` in `HBASE_REGIONSERVER_OPTS` needs `HBASE_OPTS` set (else CMS is added) | left for stage 3 | runbook portability |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-10); sha256 from `run1/analysis-scripts-at-freeze.sha256` (unchanged at
the end of the run). Known-answer inputs: `harness/known-answer.tar.xz` (built by `known_answer.py` from the real
instcheck outputs; recompressed from the `.tar.gz` made at the freeze, same files), results
`run1/known-answer-results.txt` (**21/21 MATCH**).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `2ae53e9c7537ca40b38f8f2aafa9a46a4bd5104359a181f17cad01cdda2ec704` | `u-pass` → Confirmed / Confirmed; `u-refute-created` (129 > 128), `u-refute-retained` (flushed 140 > 128), `u-refute-tune` (TUNE keeps 1024), `u-refute-flat` (same heap at three p) → Refuted / Refuted; `u-malformed-missing`, `u-na`, `u-no-oor`, `u-oor-none`, `u-heap` (+10 MiB), `u-control` (loaded 300 < n), `u-rejected-fixed` (rejected 12 at fixed maxCount) → Not confirmed / Not confirmed | `run1/prefreeze/unit/readings.txt` (n = 600, all arms incl. TUNE/NOTUNE with 1024): Confirmed; every CAP field read by hand against the probe source; 262,363 B per retained chunk |
| `analyze_cluster.py` | `1d4b6fd05554ed48603bce664508dd1bb396fb21efe3df6b9ccd3015b4c0996f` | `c-pass` → Confirmed / Confirmed; `c-refute-over` (R_F = N + 20), `c-refute-flat` → Refuted / Refuted; `c-malformed` (garbled heap JSON), `c-na-stats` (no stats line), `c-control-fail` (R_L = 20), `c-heap` (+100 MiB), `c-no-trace` (pool-full lines blanked), `c-premature-flush` (measured flushes moved before the PE end mark) → Not confirmed / Not confirmed | `run1/prefreeze/cluster/P01` (P = 0.1, 25,000 rows/client, U = 56, N = 36, binding) and `P00`: Confirmed; every band checked by hand against `rs.log.copy`, `heap-*.json`, `marks.txt` (dataSize sum exactly 105,200,000 B; N = 36 line; stats `current pool size=33, created chunk count=36`; 23 pool-full lines, all `maxCount= 36`; residuals +1.4 / +1.2 MiB) |
| `known_answer.py` | `0b64aa591ef4c4ef2191b458feff653cbadb42ed31cd56fc66b2db605b147eb4` | builds the inputs above; 21/21 MATCH | — |
| `TestChunkPoolMaxSizeCap.java` (probe) | `c1ee7359fee9bc8640026173e9c23d34842c4a1742abdebd0d7030b035a49f3b` | — | unit instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `flush.rb`, `amend.py` | see `run1/analysis-scripts-at-freeze.sha256` | — | used by the instchecks |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `live-heap` (classes), `direct` (attach warm-up), `jmx` (heap max), `wait-log`, `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-10 (node0 EST 00:20–01:10; audit and instchecks 00:21–00:34, run 1 00:34–01:05; node MST 22:35–23:05 on 2026-12-09; daemon/surefire logs UTC 05:35–06:05) | not done |
| Node (CloudLab name and type) | `pc72` (`node2` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o67` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`; JVM `25.514-b01` in the probe line) | |
| Ant (`ant -version`) | n/a (Maven 3.6.3, online, `-Dhadoop.profile=3.0`) | |
| Local source copy | `copy-source.sh` copy of rel/2.6.7 at repository `2ba53022b` → `<run>/src` (deleted at the end); distribution copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` → `<run>/hbase` (deleted) | |
| Case-file commit / harness commit | case file at `2ba53022b` (as filed); harness not committed by this session | |
| Storage for node data | `/mydata` (local, 701 GB free) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd-run1/` (5.1 MB after trimming: `chain/`, `unit/{instcheck,main}`, `cluster/{instcheck,main}/<arm>/` with conf, gzipped daemon logs, GC logs, heap JSON, marks, RS log copy) | |

## 3. Runbook defects

None during run 1. Everything the as-filed runbook could not run as written was fixed in the audit, before any
reading (A1, A5, A6).

## 4. Run 1

**Scope:** unit tier (all arms) and cluster tier (all six arms), as frozen. **Command log:**
`run1/chain.log`, `run1/unit/unit-run-run.log`, `run1/cluster/<arm>/cluster-run.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/readings.txt`; surefire `Tests run: 1, Failures: 0, Errors: 0`; frozen analyzer output
`run1/unit/analyze_unit.out`, all bands PASS)

| Arm | maxCount | loaded: created / fromPool / held / live chunks / Total Δ | flushed: poolSize / mapped / rejected / live chunks / Total Δ | Evidence |
|---|---|---|---|---|
| p = 0.0, n = 1536 | 0 | 0 / 0 / 1536 / 1536 / 384.37 MiB | 0 / 0 / 0 / 0 / +0.02 MiB | `run1/unit/readings.txt` |
| p = 0.125 | 128 | 128 / 128 / 1536 / 1536 / 384.37 MiB | 128 / 128 / 0 / 128 / 32.04 MiB | same |
| p = 0.5 | 512 | 512 / 512 / 1536 / 1536 / 384.37 MiB | 512 / 512 / 0 / 512 / 128.12 MiB | same |
| p = 1.0 | 1024 | 1024 / 1024 / 1536 / 1536 / 384.37 MiB | 1024 / 1024 / 0 / 1024 / 256.22 MiB | same |
| p = 1.0, n = 200 (control) | 1024 | 200 / 200 / 200 / 200 / 50.05 MiB | 200 / 200 / 0 / 200 / 50.04 MiB | same |
| p = 1.5 | — | `java.lang.IllegalArgumentException: hbase.hregion.memstore.chunkpool.maxsize must be between 0.0 and 1.0` | | same (`OOR` line) |
| tune-down (1024 taken, tune 64 MiB) | 1024 → 256 (`tuned`: poolSize 0, mapped 1024) | 1024 / 1024 / 1024 / 1024 / 256.25 MiB | **256 / 256 / 768 / 256 / 64.06 MiB** | same |
| no tune (control) | 1024 | 1024 / 1024 / 1024 / 1024 / 256.25 MiB | 1024 / 1024 / 0 / 1024 / 256.21 MiB | same |

**Cluster tier** (`run1/cluster/analyze_cluster.out`, all bands PASS; RS heap max 2,147,483,648 B in every arm,
`rs-heap-mxbean.json`; `tuneOn=false` in every RS log)

| P (arm) | N (pool line) | R_B / R_L / R_F / R_F60 (live `OnheapChunk`) | measured flush: 8 regions, dataSize sum | stats line after the flush: pool X / created Y / reused | pool-full TRACE lines (write window) | heap T_F − T_B (residual vs chunks) | Evidence |
|---|---|---|---|---|---|---|---|
| 1.0 (P10) | 368 | 19 / 259 / 259 / 259 | 526,000,000 B | 256 / 259 / 16 | 0 | +482.2 MiB (+2.1) | `run1/cluster/P10/` |
| 0.5 (P05) | 184 | 19 / 259 / **184** / 184 | 526,000,000 B | 181 / 184 / 16 | 75, all `maxCount= 184` | +332.3 MiB (+2.2) | `run1/cluster/P05/` |
| 0.25 (P025) | 92 | 19 / 259 / **92** / 92 | 526,000,000 B | 89 / 92 / 16 | 167, all `maxCount= 92` | +148.1 MiB (+2.1) | `run1/cluster/P025/` |
| 0.1 (P01) | 36 | 19 / 259 / **36** / 36 | 526,000,000 B | 33 / 36 / 16 | 223, all `maxCount= 36` | +36.2 MiB (+2.2) | `run1/cluster/P01/` |
| 0.0 (P00) | `data poolSizePercentage is less than 0. So not using pool` | 3 / 259 / 3 / 3 | 526,000,000 B | — (no pool) | 0 | +2.1 MiB (+2.1) | `run1/cluster/P00/` |
| 0.1, 10,000 rows (C01) | 36 | 11 / 27 / 27 / 27 | 42,080,000 B | 24 / 27 / 8 | 0 | +33.0 MiB (+1.0) | `run1/cluster/C01/` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. The probe ran in the module-default surefire JVM (`-Xmx2200m -Xms1000m`, printed in
   `PROBE-BEGIN`) [observed: `run1/unit/readings.txt`]; every arm reached `maxCount` from the key (U0) and took
   1536 chunks, past every cap (U2: 1536 live chunks, 384.37 MiB) [observed: same].
2. **Readings** — nothing unusual; every reading is exact and equal to the frozen value [observed: `run1/unit/analyze_unit.out`].
3. **Matched row** — B2g row 1 ("poolSize = mapped = min(n, maxCount) and retainedMiB ≈ poolSize × 0.25 for every p"):
   128 / 512 / 1024 chunks and 32.04 / 128.12 / 256.22 MiB, 0 at p = 0 [observed]; row 4 ("fromPool = min(n,
   maxCount) and rejected = 0 for fixed maxCount": the cap at line 369, 1408 / 1024 / 512 chunks made on demand, no
   put-back rejection) [observed]; row 6 ("tune-down: poolSize = 256, rejected = 768": the target line rejects the 768
   in-use chunks that come back after the decrease; live chunks 256, +64.06 MiB vs 1024 / +256.21 MiB without the tune)
   [observed]; control row 8 (n = 200 keeps 200) [observed]; p = 1.5 throws [observed].
4. **Excluded rows** — row 2 (poolSize or mapped > maxCount): no, all equal; row 3 (memory flat while poolSize
   differs): retained heap 32 / 128 / 256 MiB; row 5 (rejected > 0 at fixed maxCount): 0 everywhere; row 7 (tune-down
   poolSize = 1024): 256; row 9 (measurement unreliable): every heap reading within its frozen band [observed:
   `run1/unit/analyze_unit.out`].
5. **Observed vs. inferred** — inferred: that `rejected` counts line 392's false branch [inferred: the probe returns
   only pool chunks of the pool's size, so `fromPool − poolSize` chunks went to `removeChunk` at line 397, confirmed by
   `mapped` 256 and 256 live chunks]; that the tune-down path the probe drives is the one `HeapMemoryManager` uses
   [inferred: same method, `ChunkCreator.java:430-461`].
6. **Deviations and gaps** — none from the frozen design. The heap tuner itself was not run (as designed).
7. **Core question** — usage followed the key: the heap kept after put-back is `min(n, maxCount) × 256 KiB` and
   scales with p while usage while loaded (384 MiB) does not; the key caps the pool's retained heap, and the target
   check (line 392) enforces a lowered `maxCount` on chunks returned after a decrease (parts 3, 4).

**Conclusion (one line):** B2g rows 1, 4, 6 with control row 8 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid. No flush of `ChunkPoolT` before the manual one, and the manual flush wrote exactly
   4 × rows × 1052 B in 8 region flushes at every arm (C1) [observed: `run1/cluster/<arm>/rs.log.copy.gz`, `flush-lines.txt`];
   259 chunks live before the flush at every P including 0 (C2), so the load passed every binding cap [observed:
   `heap-L1.json`]; tuner off (`tuneOn=false`) [observed: RS logs]; N matched the prediction from the heap max at every
   P (C0) [observed: `pool-lines.txt`, `rs-heap-mxbean.json`].
2. **Readings** — nothing unusual. The 3 chunks above the 256 of `ChunkPoolT` (R_L = 259, R_F at P = 1.0 = 259,
   P = 0.0 = 3) are system-region chunks; X = Y − 3 at every P > 0 (3 pool chunks held by active system segments)
   [inferred: A7 trace; P00 shows 3 non-pool chunks remain after the flush].
3. **Matched row** — B3g row 1 ("R ≈ min(C, M) at every P; X = R; Y ≤ M; post-GC heap falls with P"): R_F = 259 /
   184 / 92 / 36 for N = 368 / 184 / 92 / 36 (C = 259), Y = N where it binds, X = Y − 3, live heap +482.2 / 332.3 /
   148.1 / 36.2 MiB with residuals ≤ 2.2 MiB [observed]; disallow evidence: 75 / 167 / 223 pool-full lines naming
   `maxCount= N` = 259 − N each [observed: `rs.log.copy.gz`]; control rows 5 (P = 1.0 R = C = 259; the 10,000-row
   control keeps 27 < 36) and 7 (P = 0 R = 3) [observed].
4. **Excluded rows** — row 2 (R > M + 2 or X > M): R_F = N, X < N; row 3 (R ≈ C at every P): 184 / 92 / 36; row 4 (R ≈ 0
   at every P): 259 at P = 1.0; row 6 (C' low or premature flush): C1, C2 pass [observed: `run1/cluster/analyze_cluster.out`].
5. **Observed vs. inferred** — inferred: that the chunks above N after the flush at binding P are system-region
   on-demand or in-use chunks (R_F = N exactly here, so no inference is needed for the band).
6. **Deviations and gaps** — the optional second round (B3e step 9) was not run (A6). The target check (line 392) does
   not bind at a fixed `maxCount` (A3.6 of the case); the cluster tier shows the cap of line 369 plus put-back keeping
   every returned pool chunk (X + in-use = Y), and the target line's own binding is shown at the unit tier only, as
   the case says (B3h).
7. **Core question** — the RS heap kept by MSLAB chunks after a full flush followed the key (N × 2 MiB at every
   binding P, all 259 at P = 1.0, 3 system chunks at P = 0), while usage before the flush (259 chunks) did not; the key
   caps the retained heap (parts 1, 3, 4).

**Conclusion (one line):** B3g row 1 with control rows 5 and 7 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/readings.txt` (PROBE-BEGIN args, every `loaded` line 1536 chunks), each arm's `pool-lines.txt`, `flush-lines.txt` (8 × `dataSize ~62.70 MB/65750000` per main arm), `heap-L1.json` (259), `rs-heap-mxbean.json` (max 2147483648), `tuneOn=false` in each RS log. |
| 2. Readings | yes | Re-ran the frozen analyzers on the fetched files (outputs as filed); compared by hand the stats lines (`current pool size=181, created chunk count=184` at P05 etc.) and the heap JSON values with §4.1. |
| 3. Matched row | yes | Unit `flushed` lines 128/512/1024 and TUNE 256/768; cluster R_F = N at the three binding P; pool-full counts 75/167/223 = 259 − N, grep of each `rs.log.copy.gz`, every line `maxCount= N`. |
| 4. Excluded rows | yes | Every Refuted row of B2g/B3g checked against the readings above; none applies. |
| 5. Observed vs. inferred | yes | `rejected` cross-checked by `mapped` and live chunks (both 256); system chunks = 3 at P00 after flush (`heap-F1.json`). |
| 6. Deviations and gaps | yes | Round 2 not run (A6, before the freeze); target-line binding only at the unit tier, as designed. |
| 7. Core question | yes | Both tiers: retained chunk heap follows the key, loaded heap does not; the disallow branches are directly recorded (unit `fromPool`/`rejected`, cluster TRACE lines). |

### 5.2 Run 2?

**No** — 2026-12-10. Every part of the conclusion rests on exact observed counts; nothing is refuted and no bypass is confirmed.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested (B1):** after memstores are flushed, the number of MSLAB chunks the RegionServer keeps live equals
`min(C, maxCount)` with `maxCount = floor(G × 0.9 × maxsize / chunkSize)`, so the pool's retained heap is at most
`maxCount × chunkSize` and scales with `hbase.hregion.memstore.chunkpool.maxsize`; after `maxCount` is lowered at
runtime, in-use pool chunks that come back are kept only up to the new `maxCount` (target line 392).

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows 1, 4, 6 with control row 8) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed — caps** (B3g row 1 with control rows 5 and 7) | caps | run 1 + self-check | 2026-12-10 |

**Outcome class reason:** estimate positive, both tiers settle with Confirmed — caps (strict = lenient; no owner call;
no design change after a reading).

**Further observations (recorded only):**
- After the tune-down, `created` stays 1024 against `maxCount` 256 (`tuned` and `flushed` lines): `chunkCount` is never
  decremented, so the pool creates no new chunk until `maxCount` exceeds 1024 again (the case's A3.7(c) undershoot).
- Pool chunks held by active system-region segments (3 at every P > 0) count against N; the idle pool is N − 3 after a
  flush (as in order 65).

**Feedback filed:** the case file's section D is written in `case-amended.md` (the coordinator files it); A1–A9 amend
B2a–B2g and B3a–B3g (dated 2026-12-10, before any reading).
