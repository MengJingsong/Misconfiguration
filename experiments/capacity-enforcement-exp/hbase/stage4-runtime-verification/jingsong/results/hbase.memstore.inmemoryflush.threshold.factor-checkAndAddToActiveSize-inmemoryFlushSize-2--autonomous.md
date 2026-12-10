# hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous — stage-4 results  <!-- file: results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous.md -->

> **Case:** [`hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous.md) (queue order 72)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: the active segment's data size peaked at exactly s = n·c and every pushed segment held exactly n = ⌊T/c⌋+1 cells for T = 2,097,148 / 1,048,572 / 1,342,177 / 5,368,709 / 26,843,545 / 2,684,354 B (default, chunk 1 MiB, factor 0.005 / 0.02 / 0.1, 0.02 with 2 CFs; also with 8 writers), 30 / 60 / 47 / 11 / 2 / 23 in-memory flushes, live skip-list cell objects 180 / 180 / 28 / 3,856 / 8,966 / 1,304 against 60,000 at factor 0.5; WAL replay bypass as traced; cluster: 0 / 30 / 47 / 11 / 2 / 0 TRACE in-memory flushes for NONE / default / 0.005 / 0.02 / 0.1 / 0.5, live cell objects +60,005 / 2,178 (r + 1 unflattened segment) / 33 / 3,859 / 8,966 / 60,011, region memStoreSize 63,120,000 B in every run)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `330a17eb9` (unchanged at `84d9c5c04`; last commit touching the file `3c7f88964`), sha256 `836d6311dd829341c7a8560aac3593412a661d828fbad176f4e287fbf48bd3f4`. After the audit's amendments A1–A6 (all 2026-12-10, before any reading of run 1): **frozen sha256 `443fac75f4ba1c41385089f563603f36053ba1e76e58d8f2964f43f6e540c27d`** ([`run1/case-amended.FROZEN.md`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 01:23:43 EST (23:23:43 MST on pc72; 06:23:43 UTC, the zone of the daemon and surefire logs), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous/`](../harness/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous/): `TestInMemoryFlushThresholdBound.java` (unit probe), `unit-run.sh`; `cluster-run.sh`; `chain.sh` (runs the steps one after the other on the node), `push.sh` (copies the harness to the node); `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.xz`; `freeze.sh`; `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): u1 factor unset (T = 2,097,148), u2 chunk-size key 1 MiB (T = 1,048,572), u3 0.005, u4 0.02, u5 0.1, u6 0.5 (control, T > W), u7 0.02 with 2 CFs, u8 0.02 with 8 writers, u9 0.02 in WAL replay; 60,000 puts of 1,052 B (W = 63,120,000 B) per case after a discarded warm-up case. Cluster (B3): standalone HBase 2.6.7, 2 GiB heap, table `IMF` with one CF `info0`: C0 `IN_MEMORY_COMPACTION => 'NONE'`, C1 BASIC (factor unset), C2 0.005, C3 0.02, C4 0.1, C5 0.5 (control), PE `sequentialWrite 1` of 60,000 rows × 1,000 B, after a discarded warm-up run. |
| **Audit bottom line** | **Ready after amendments** (A1–A6) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: RegionServer heap held by the active (mutable, skip-list-indexed) segment of a compacting store; operand `currActive.getDataSize()` in bytes (`CompactingMemStore.java:428-447`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit: factor unset (default, T = chunk − 4), 0.005, 0.02, 0.1, 0.5, plus the chunk-size key (u2) and the CF count (u7) (B2b). Cluster: NONE, unset, 0.005, 0.02, 0.1, 0.5 (B3b). No `hbase-default.xml` entry; Java default 0.0 (`CompactingMemStore.java:141`). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A5) | As filed the unit tier read only HBase's accounted sizes; A2 adds live cell objects (`NoTagByteBufferChunkKeyValue`) and the segment composition. Cluster: live histogram counts as filed, taken with measure-lib `live-heap` (A5). Gap named in B3d: the active segment's own size is not readable outside the JVM; chunk bytes are not usable in the RS because the chunk pool keeps freed chunks. |
| A. Core question | usage driven to the limit and past it | Met | W/T ≈ 60 (u2) … 2.35 (u5/C4); u6/C5 (T > W) and C0 (NONE) are the non-binding controls (B2c, B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Met (unit) / Partly → Met (cluster, A5, A6) | B2f gives exact values. B3f's band `[r, r + n]` assumed at most one unflattened pipeline segment; source allows j ≥ 0 (`CompactingMemStore.java:458-469`): A5 reads j (live `CSLMImmutableSegment`), A6 bands r + j·n ± 100; "≈ 60,000" and "≈ 63.1 MB" given allowances. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A3, A6) | Rows for exceed, no flush, control, derivation mismatch, replay; added missing/malformed/NA mappings and the heap-object rows. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: `maxActive` (line-430 operand after each add) ≤ T + c and pushed sizes = s (the refused CAS + push at `:444`); cluster: one TRACE line per `flushInMemory` (`:485`). |
| B. Logic | alternative explanations and their controls | Met | u6/C5 (same workload, T > W), C0 (NONE), u2 vs u1 (chunk key), u7 vs u4 (CF count), u8 (threads), the `RecordingCMS` class cast, `describe` + store-open line. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A2, A4, A5) | As filed: `mvn -pl hbase-server -am install` into the shared `~/.m2`; `-DargLine` advice; nine `@Test` methods whose order JUnit 5 does not fix; a source build for the cluster; `jps`/`jcmd` on PATH (JDK 11). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A5) | Readiness, the shell script per run, the histogram tool and its sampling points, the TRACE count window. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Harness written here; pc72 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit W = 63.1 MB per case under `-Xmx2200m`; cluster W = 63.1 MB < 256 MiB region flush and < 0.4 × 2 GiB global limit, no disk flush; ~75 s per run. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `CompactingMemStore.java:59-61, 72, 120-149, 309-318, 326-328, 423-472, 476-492, 548-553, 616, 637`; `HStore.java:155, 362-392, 548-556`; `RegionServicesForStores.java:88-115`; `MemStoreLABImpl.java:101-106, 253`; `ChunkCreator.java:120-129`; `HBaseTestingUtility.java:2106-2110`; `SegmentFactory.java:67-75, 100-133`; `MemStoreCompactor.java:87-160`; `CompactionPipeline.java:76-90, 212-245`; `MemStoreCompactionStrategy.java:35-37, 89-101`; `PerformanceEvaluation.java:143-147, 354-400, 2572-2580` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run the probe from a `copy-source.sh` copy with `mvn -pl hbase-server test` (online, `-Dhadoop.profile=3.0`), never `install`, no `-DargLine` | A1 (2026-12-10) | shared `~/.m2`; order 43 |
| R2 | One `@Test` running a discarded warm-up then u1–u9 in order; memstore composition and a TLAB-free in-process live histogram (cell objects, `CSLMImmutableSegment`); every retained copy traced; u2's physical chunk stays 2 MiB (stated) | A2 | JUnit 5 order; real resource (group A); orders 7, 16, 26; Hadoop batch lesson |
| R3 | Unit bands U1–U7 (exact) and verdict mapping incl. missing / malformed / `IMF-ERROR` | A3 | orders 26/28/30, 42/43 |
| R4 | Cluster from the node's built distribution copy, env vars instead of editing `hbase-env.sh`, shipped CMS | A4 | environment.md §3–4 |
| R5 | Readiness from the master log; attach warm-up; discarded warm-up run; one shell script per run; measure-lib `live-heap` (JDK 8 `jcmd` of the target); TRACE window; read j (unflattened segments) | A5 | as-filed `[r, r + n]` band assumed j ≤ 1 (`CompactingMemStore.java:458-469`); orders 1, 3, 7 |
| R6 | Cluster bands V1–V4, B1–B3 with allowance A = 100 cells; side observations recorded only; verdict mapping | A6 | orders 26/28/30 |
| R7 | (stage 3) B1/A4: the cap holds for the active segment only; with the default `T = chunk − 4` the admitted cell past `T` opens a second MSLAB chunk for every pushed segment, so the memstore's real heap can be about twice its data size while the accounted heap is lower than without the cap | left for stage 3 (section D) | a scope note, not a change to the claim |
| R8 | (stage 3) B2a: `-DargLine=-Xmx2g` would replace `${hbase-surefire.argLine}`; `-am install` writes the shared `~/.m2` | left for stage 3 (applied here as A1) | runbook portability |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-10); sha256 from `run1/analysis-scripts-at-freeze.sha256` (re-checked
unchanged at the end of the run, and identical on the node before run 1: `run1/node-harness-check.txt`). Known-answer inputs:
`harness/known-answer.tar.xz` (built by `known_answer.py` from formula-generated unit lines and copies of the real cluster
instcheck with one file edited per branch), results `run1/known-answer-results.txt` (**23/23 MATCH**).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `44da10580c55a29e6c182f106b22709720612c7cd2d66c13124d6bead04b606f` | `u-pass`, `u-pass-j0` (with and without unflattened segments), `u-real-instcheck` → Confirmed / Confirmed; `u-refute-over` (maxActive past T + c, two pushed sizes), `u-refute-noflush` (0 flushes, activeEnd = W) → Refuted / Refuted; `u-missing-line`, `u-malformed`, `u-error-line`, `u-T-mismatch`, `u-control-fail`, `u-heap-miss` (+50 cell objects), `u-echoed-line` (an `IMF-RESULT` line behind leading text) → Not confirmed / Not confirmed; `u-replay-miss` → Partial / Partial | `run1/prefreeze/unit/readings.txt` (N = 12,000, all ten cases): Confirmed, 70/70 bands PASS; each field read by hand against the probe source |
| `analyze_cluster.py` | `b0c0a41f36a326d8a8c20cf4472c3c61bde934d9e68f0ddeb55a8be8802de846` | `c-real-instcheck`, `c-extra-seg-band` (one unflattened segment, r + n) → Confirmed / Confirmed; `c-refute-noflush` (no TRACE line, Δcells = rows) → Refuted / Refuted; `c-control-fail`, `c-malformed-heap`, `c-na-jmx` (empty JMX answer), `c-missing-file`, `c-echoed-create` (describe line removed: only the echoed `create` names the policy), `c-unstable` (A1 ≠ A2), `c-flushcount` (one TRACE line too many) → Not confirmed / Not confirmed | `run1/prefreeze/cluster/` (W 6,000 rows, C1 default and C3 0.02 with 12,000 rows, C0 NONE 6,000): Confirmed; every band checked by hand against `create.out`, `trace-*.txt`, `heap-*.json`, `jmx-regions.json` (region memStoreSize exactly rows × 1,052 B), `log-slice.txt` (6 / 2 TRACE lines; system-store noise +5 cells). The instcheck caught one parser bug before the freeze: V2 first matched the echoed `create` command, so it now reads only the `describe` line (lesson o15). |
| `known_answer.py` | `a4916c2c4791b87373f53b72ea354dcc7edf2f41559b5ab7fe966c985cfeb6de` | builds the inputs above; 23/23 MATCH | — |
| `TestInMemoryFlushThresholdBound.java` (probe) | `b262ccd5cf2ff3f33767c9af688e03813fab6a49fa2e2e12c9c276302d42db67` | — | unit instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `push.sh` | see `run1/analysis-scripts-at-freeze.sha256` | — | used by the instchecks (`cluster-run.sh` changed before the freeze only in a display `grep` of the JMX line) |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `live-heap` (classes), `direct` (attach warm-up), `jmx` (heap max), `wait-log`, `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-10 (node0 EST 01:08–01:40; audit and instchecks 01:10–01:23, freeze 01:23:43, run 1 01:23:48–01:34:05; node MST 23:23–23:34 on 2026-12-09; daemon/surefire logs UTC 06:23–06:34) | not done |
| Node (CloudLab name and type) | `pc72` (`node2` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o72` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`; JVM `25.514-b01` in `IMF-BEGIN`) | |
| Ant (`ant -version`) | n/a (Maven 3.6.3, online, `-Dhadoop.profile=3.0`) | |
| Local source copy | `copy-source.sh` copy of rel/2.6.7 at repository `330a17eb9` → `<run>/src` (deleted at the end); distribution copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` → `<run>/hbase` (deleted) | |
| Case-file commit / harness commit | case file as filed at `330a17eb9`; harness not committed by this session | |
| Storage for node data | `/mydata` (local, 700 GB free) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2-run1/` (1.9 MB after trimming: `chain/`, `harness/`, `unit/{instcheck,main}` with readings and gzipped surefire output, `cluster/{instcheck,main}/` with conf, gzipped master logs, per-run heap JSON, TRACE counts, JMX, marks) | |

## 3. Runbook defects

None during run 1. Everything the as-filed runbook could not run as written was fixed in the audit, before any reading
(A1, A2, A4, A5). One harness slip, no effect on any reading: the last line of `run1/FREEZE.txt` (a check that the node's
harness copies equal the hashed ones) ran `sha256sum -c` in the wrong folder and printed "could not be read"; the same check run
from the right folder before run 1 started printed OK for all eight files (`run1/node-harness-check.txt`).

## 4. Run 1

**Scope:** unit tier (w0 + u1–u9) and cluster tier (W + C0–C5), as frozen. **Command log:** `run1/chain.log`,
`run1/unit/unit-run-run.log`, `run1/cluster/cluster-run.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/readings.txt`; surefire `Tests run: 1, Failures: 0, Errors: 0`, 19.31 s; frozen analyzer output
`run1/unit/analyze_unit.out`, 70/70 bands PASS; c = 1,052 B and `cms=RecordingCMS` in every case)

| Case | T (B) | flushes | pushed sizes | maxActive | activeAfterLoad / activeEnd | regionDataSize | skip-list cells (j) | live cell objects Δ | live heap Δ (MiB, recorded) | storeHeap (recorded) |
|---|---|---|---|---|---|---|---|---|---|---|
| w0 (warm-up, 6,000) | 5,368,709 | 1 | {5,369,408} | 5,369,408 | 942,592 / 942,592 | 6,312,000 | 896 (0) | 896 | 8.4 | 6,503,088 |
| u1 default | 2,097,148 | **30** | {2,097,688} | **2,097,688** | 189,360 / 189,360 | 63,120,000 | 180 (0) | 180 | 135.2 | 64,801,400 |
| u2 chunk 1 MiB | 1,048,572 | **60** | {1,048,844} | **1,048,844** | 189,360 / 189,360 | 63,120,000 | 180 (0) | 180 | 141.5 | 64,809,136 |
| u3 0.005 | 1,342,177 | **47** | {1,342,352} | **1,342,352** | 29,456 / 29,456 | 63,120,000 | 28 (0) | 28 | 112.1 | 64,801,840 |
| u4 0.02 | 5,368,709 | **11** | {5,369,408} | **5,369,408** | 4,056,512 / 4,056,512 | 63,120,000 | 3,856 (0) | 3,856 | 75.5 | 64,985,584 |
| u5 0.1 | 26,843,545 | **2** | {26,843,884} | **26,843,884** | 9,432,232 / 9,432,232 | 63,120,000 | 8,966 (0) | 8,966 | 63.9 | 65,026,968 |
| u6 0.5 (control) | 134,217,728 | 0 | {} | 63,120,000 | 63,120,000 / 63,120,000 | 63,120,000 | 60,000 (0) | 60,000 | 65.9 | 67,680,256 |
| u7 0.02, 2 CFs | 2,684,354 | **23** | {2,684,704} | **2,684,704** | 1,371,808 / 1,371,808 | 63,120,000 | 1,304 (0) | 1,304 | 104.5 | 64,863,088 |
| u8 0.02, 8 threads | 5,368,709 | **11** | {5,369,408} | **5,369,408** | 4,056,512 / 4,056,512 | 63,120,000 | 3,856 (0) | 3,856 | 75.5 | 64,985,584 |
| u9 0.02, WAL replay | 5,368,709 | 1 | {63,120,000} | 63,120,000 | **63,120,000** / 1,052 | 63,121,052 | 1 (0) | 1 | 65.2 | 64,561,624 |

**Cluster tier** (`run1/cluster/analyze_cluster.out`, all bands PASS; one standalone JVM, `-Xmx2g -XX:+UseConcMarkSweepGC`,
heap max 2,075,918,336 B in `run1/cluster/heap-mxbean.json`; PE `Finished … for 60000 rows`, rc 0, 6.3–6.8 s per run)

| Run | describe | store-open line (T) | TRACE in-memory flushes (k) | live cells B → A2 (Δ) | live `CSLMImmutableSegment` Δ (j) | predicted r + j·n | A1 = A2 | JMX region memStoreSize | live heap Δ (recorded) | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| C0 | `'IN_MEMORY_COMPACTION' => 'NONE'` | none (DefaultMemStore) | 0 (0) | 245 → 60,250 (**+60,005**) | 0 | 60,000 ± 100 | yes | 63,120,000 | +60.3 MiB | `run1/cluster/C0/` |
| C1 | BASIC, no factor | `2.00 MB` (2,097,148) | **30** (30) | 350 → 2,528 (**+2,178**) | **1** | 180 + 1,994 = 2,174 | yes | 63,120,000 | +73.2 MiB | `run1/cluster/C1/` |
| C2 | BASIC, `'0.005'` | `1.28 MB` (1,342,177) | **47** (47) | 453 → 486 (**+33**) | 0 | 28 | yes | 63,120,000 | +8.2 MiB | `run1/cluster/C2/` |
| C3 | BASIC, `'0.02'` | `5.12 MB` (5,368,709) | **11** (11) | 463 → 4,322 (**+3,859**) | 0 | 3,856 | A1 4,324, A2 4,322 (within ±100) | 63,120,000 | +0.9 MiB | `run1/cluster/C3/` |
| C4 | BASIC, `'0.1'` | `25.60 MB` (26,843,545) | **2** (2) | 576 → 9,542 (**+8,966**) | 0 | 8,966 | yes | 63,120,000 | +0.9 MiB | `run1/cluster/C4/` |
| C5 | BASIC, `'0.5'` | `128 MB` (134,217,728) | 0 (0) | 675 → 60,686 (**+60,011**) | 0 | 60,000 ± 100 | yes | 63,120,000 | +4.2 MiB | `run1/cluster/C5/` |

(The cluster's live-heap Δ mixes in the RS chunk pool, which keeps the chunks of earlier runs' dropped tables and reuses them,
so it is not comparable between runs: recorded only, as A6 says.)

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. The probe ran in the module-default surefire JVM (`-Xmx2200m -Xms1000m`, printed in `IMF-BEGIN`),
   one test, `Tests run: 1, Failures: 0, Errors: 0` [observed: `run1/unit/readings.txt`,
   `run1/unit/org.apache.hadoop.hbase.regionserver.TestInMemoryFlushThresholdBound.txt`]. Every case used the recording
   compacting memstore (`cms=RecordingCMS`, the class cast of B2h) and printed the B2f threshold exactly (U1); the store-open
   lines show `index type=CHUNK_MAP, compactor=BASIC` [observed: `run1/unit/threshold-lines.txt`]. The load W = 63,120,000 B
   is 2.35–60 × T in u1–u5, u7, u8 (limit reached and passed) [observed: `regionDataSize`].
2. **Readings** — nothing unusual: all 70 frozen bands read their exact predicted value [observed: `run1/unit/analyze_unit.out`].
   At the end no pipeline segment was left unflattened (j = 0 in every case) [observed: `segs=` in `readings.txt`].
3. **Matched row** — B2g "maxActive ≤ T + c and pushed sizes = s in u1–u5, u7, u8; flush counts = k → claim confirmed":
   maxActive = s exactly (2,097,688 … 26,843,884 B), one distinct pushed size s per case, flushes 30 / 60 / 47 / 11 / 2 / 23 / 11
   [observed]. Row "u6: flushes = 0, maxActive = W" (control) [observed]. Row "regionDataSize = W in all cases" (63,120,000; u9
   63,121,052 = W + c) [observed]. Row "u9: no flush during load, activeAfterLoad = W, one flush of W after stopReplayingFromWAL"
   (activeAfterLoad 63,120,000, flushes 1 of size 63,120,000, activeEnd 1,052) [observed]. A3's heap band U7: live cell objects
   after quiesce = r (180 / 180 / 28 / 3,856 / 8,966 / 1,304 / 3,856) against 60,000 in u6, equal to the composition's skip-list
   cells [observed].
4. **Excluded rows** — "maxActive > T + c … claim wrong": maxActive = s ≤ T + c in every non-replay case, one pushed size;
   "flushes = 0 in u1–u5 / activeEnd ≈ W": flushes = k ≥ 2, activeEnd = r·c; "T differs from B2f": all equal [observed:
   `run1/unit/analyze_unit.out`].
5. **Observed vs. inferred** — inferred: that `maxActive` is the line-430 operand after each admission [inferred: the override
   reads `a.getDataSize()` of the segment passed to `checkAndAddToActiveSize`, right after `super`; `CompactingMemStore.java:423-447`];
   that a pushed size of exactly s means the CAS refused the (n+1)-th cell [inferred: s = n·c is the first multiple of c above T,
   and the push at `:444` happens on the add that crosses T].
6. **Deviations and gaps** — none from the frozen design. u2's physical chunks stayed 2 MiB (stated in A2); the unit tier reads
   the accounted sizes and live cell objects, not RS heap.
7. **Core question** — usage followed the constraint: the active segment's data size peaks at exactly ⌊T/c⌋+1 cells for every T
   the knob produced (and for the chunk-size and CF-count terms of the derivation), with 8 writers too, and the skip-list cell
   objects left in the heap are the remainder r, not W; with T above W (u6) the same load keeps all 60,000 (steps 2–4 of B1's
   logic, parts 3 and 4). The constraint caps the active segment; WAL replay bypasses it, as traced. The total memstore (W) is
   not capped, as B1 says.

**Conclusion (unit, one line):** B2g "claim confirmed" (with control, scope and replay-bypass rows) — **confirmed**.

**Cluster tier**

1. **Validity** — valid. One standalone JVM (`-Xmx2g`, CMS) [observed: `run1/cluster/cluster-run.log`]; every run's `describe`
   line shows the intended policy and factor (V2), every BASIC run printed one new store-open line with the predicted T and none
   during PE, NONE printed none (V3); PE finished 60,000 rows with rc 0 (V1); the IMF region's memStoreSize was exactly
   W = 63,120,000 B in every run, so no disk flush and no extra writes (V4) [observed: `run1/cluster/C*/create.out`,
   `threshold-line.txt`, `thr-count-*.txt`, `pe.out`, `jmx-regions.json`].
2. **Readings** — C1 left one unflattened pipeline segment (live `CSLMImmutableSegment` +1; Δcells 2,178 = 180 + 1,994 + 4):
   its master log shows 30 in-memory flushes but 29 `Dispatching the MemStore in-memory flush` lines, i.e. one segment was pushed
   while a compaction ran (A5's reason for reading j) [observed: `run1/cluster/C1/log-slice.txt`, `heap-*.json`]. C2: 47
   flushes, 44 dispatches, j = 0 (later merges took them) [observed: `run1/cluster/C2/log-slice.txt`]. System stores added
   0–11 cell objects inside a run window (within A = 100) [observed: `analyze_cluster.out`].
3. **Matched row** — B3g "flush counts = B3f and Δcells inside the band for C1–C4, while C0/C5 keep ≈ 60,000 → claim
   confirmed": TRACE flushes 30 / 47 / 11 / 2 = k exactly; Δcells 2,178 / 33 / 3,859 / 8,966 = r + j·n within ± 100; C0 +60,005,
   C5 +60,011 [observed: `run1/cluster/analyze_cluster.out`]. Row "memStoreSize ≈ W in all runs" (scope) [observed].
4. **Excluded rows** — "C1–C4 Δcells ≈ 60,000, or flush count 0": no (k flushes, Δcells ≤ 2,178 + … ≤ 8,966); "flush count well
   below W/(T+c) with Δcells far above r + n": flush counts equal k; "C0 and C5 not ≈ 60,000": +60,005 / +60,011; "memStoreSize
   differs between runs": 63,120,000 in all six [observed].
5. **Observed vs. inferred** — inferred: that each TRACE line is one push of a segment of n cells [inferred: the count equals
   ⌊60,000/n⌋ exactly at four T values and the remainder r + j·n equals the live cell objects, which together leave no room for a
   larger segment]; that the extra `CSLMImmutableSegment` in C1 is an unflattened info0 pipeline segment [inferred: its cells
   (1,994 = n) appear in Δcells and the log shows one push without dispatch].
6. **Deviations and gaps** — none from the frozen design. The active segment's own size is not read directly at this tier (B3d
   gap): flush counts and live skip-list cell objects stand in for it.
7. **Core question** — on a live RegionServer the threshold set by the factor (and by the chunk-size default) decides how often
   the active segment is pushed (k = ⌊W/n⌋) and how many skip-list-indexed cells remain (r + j·n), 33–8,966 objects against 60,000
   with no compacting memstore (C0) or with T above W (C5); the total memstore data (W) is the same in every run (parts 3, 4).

**Conclusion (cluster, one line):** B3g "claim confirmed" (with the memStoreSize-scope row) — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/readings.txt` (`IMF-BEGIN` args, `cms=RecordingCMS` ×10), the surefire summary, `threshold-lines.txt`; cluster `create.out` describe lines of C1 and C2 (METADATA BASIC, factor `'0.005'` in C2), `thr-count-*`, `jmx-regions.json` (IMF region memStoreSize 63,120,000 in C1 and C2). |
| 2. Readings | yes | C1: `trace-before.txt` 1 → `trace-after.txt` 31 (30), `log-slice.txt` 30 TRACE / 29 `Dispatching`; `heap-B/A1/A2.json` cells 350 / 2,528 / 2,528, segs 9 / 10 / 10. C2: 31 → 78 (47), 47 / 44, cells 453 / 486 / 486. |
| 3. Matched row | yes | Unit lines u1–u9 re-read field by field against B2f (e.g. u5: T 26,843,545, flushes 2, pushed {26,843,884}, activeEnd 9,432,232); cluster `analyze_cluster.out` re-read against B3f/A6 (k = 30 / 47 / 11 / 2, r = 180 / 28 / 3,856 / 8,966). |
| 4. Excluded rows | yes | Every B2g/B3g row addressed above; no Refuted row has a supporting reading. |
| 5. Observed vs. inferred | yes | The inferred push sizes are pinned by the unit tier's direct `flushedSizes` (exact s) on the same code; the cluster counts are consistent only with n-cell segments. |
| 6. Deviations and gaps | yes | Frozen hashes re-checked (`sha256sum -c run1/analysis-scripts-at-freeze.sha256`: all OK); `run1/FREEZE.txt` slip recorded in §3. |
| 7. Core question | yes | Both tiers: usage of the active segment follows T and is bounded by it; controls without the cap keep all 60,000 cells. |

### 5.2 Run 2?

**No** — 2026-12-10. Every band reads an exact value from a raw file, the controls moved as predicted, and the self-check
settled every part from run 1's evidence; the result confirms the case without a refuted or bypass row that rests on inference.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested (B1):** "For a store with a compacting memstore (`IN_MEMORY_COMPACTION=BASIC`), the active segment's data size never
exceeds `T + one cell`, where `T = (long)(factor × flushSize)/numCFs` (or `chunksize − 4` when the factor is unset). When the active
segment passes `T` it is pushed into the pipeline: about `W/(T+c)` times for `W` bytes written, and the skip-list-indexed cells left in the
RegionServer heap afterwards are the remainder (≈ `W mod s`), not `W`. The total memstore data size is `W` whatever the factor."

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g "claim confirmed"; control u6, scope and replay-bypass rows as predicted) | caps (the active segment; WAL replay bypass as traced) | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed — caps** (B3g "claim confirmed"; memStoreSize-scope row) | caps | run 1 + self-check | 2026-12-10 |

**Strict / lenient class:** true positive / true positive (no owner call; no band, script or mapping changed after a reading).

**Feedback filed:** the case file's section D "Stage-4 feedback" is filled in `case-amended.md` (for the coordinator to file;
this session commits nothing), and amendments A1–A6 (all 2026-12-10, before any reading) are next to the text they change.

**Findings beyond the verdict (recorded, not banded):**
- The threshold caps the active segment, not the memstore's real heap. In the unit tier (no chunk pool) the test JVM's live
  heap after quiesce minus before the load, for the same 63.1 MB of cells, was 135.2 MiB at the default T = chunk − 4 (u1),
  141.5 / 112.1 / 104.5 MiB at u2 / u3 / u7, 75.5 MiB at 0.02 and 63.9–65.9 MiB with 0–2 in-memory flushes (u5, u6), while
  HBase's accounted heap (storeHeap) was *lower* with the cap (64.8 MB vs 67.7 MB) [observed: `run1/unit/readings.txt`,
  `liveTotal*`, `storeHeap`]. Consistent with the case's A4 [inferred: arithmetic]: the cell admitted past T does not fit the
  segment's first 2 MiB MSLAB chunk (T = chunk − 4 at the default), so each of u1's 30 pushed segments keeps a second, almost
  empty chunk (61 chunks × 2 MiB = 122 MiB plus CellChunkMap index chunks); the accounting counts cell bytes, not chunks. Doc/upstream candidate: the default in-memory flush size (chunk − 4, HBASE-20542 "better heap
  utilization") makes each flattened segment span two chunks for any cell size.
- At the cluster tier a segment pushed while an in-memory compaction runs is not dispatched (C1: 30 pushes, 29 dispatches) and
  stays skip-list-indexed until a later compaction; the as-filed band `[r, r + n]` would have held here, but more than one such
  segment is possible.
