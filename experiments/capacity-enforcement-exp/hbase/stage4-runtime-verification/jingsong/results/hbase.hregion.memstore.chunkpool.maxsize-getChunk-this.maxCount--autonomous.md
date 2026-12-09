# hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous.md) (queue order 65)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: retained chunks after putback = maxCount 11/57/115 for p = 0.1/0.5/1.0, 0 without the pool, 200 loaded at every p; cluster: RS live MSLAB chunks after a full flush 3/70/353/405 for P = 0/0.1/0.5/1.0 with N = 70/353/706 and 405 loaded at every P, heap +0.8/112.8/678.8/782.5 MiB, pool `created` = N and 335/52 pool-full lines per round where it binds)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `9f84255e6` (the case file was last changed in `171a84d3d`), sha256 `9c07725bfcd047819a389abfb9aceb282fe2ed84b1bd22ea8e22880b10180c5f`. After the audit's amendments A1–A9 (all 2026-12-08, before any reading of run 1): **frozen sha256 `15699bf60d8f33f4aba3607bfdecf76684115b4d6e200fbaa7c2be8843773f6d`** ([`run1/case-amended.FROZEN.md`](hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-08 23:48:17 EST (21:48:17 MST on pc72; daemon and surefire logs are UTC, 04:48:17 on 2026-12-09), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous/`](../harness/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous/): `TestChunkPoolMaxSizeCap.java` (unit probe), `unit-run.sh`; `cluster-run.sh`, `flush.rb`; `chain.sh` (runs the steps in order on the node), `push.sh` (copies the harness to the node); `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.gz`; `amend.py` (inserts A1–A9), `freeze.sh`; `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): `poolSizePercentage` p = 0.0, 0.1, 0.5, 1.0 (default) on a fresh `ChunkCreator` each (1 MiB chunks, 128 MiB global memstore; `maxCount` 0/11/57/115), K = 200 chunks held then put back, 2 rounds, after a discarded warm-up arm. Cluster (B3): `hbase.hregion.memstore.chunkpool.maxsize` = 0.0, 0.1, 0.5, 1.0 (default), one pseudo-distributed boot each (RS heap 4 GiB, `maxCount` N = 0/70/353/706), PE 800,000 × 1000-B rows per round (U = 402 chunks), 2 rounds with a flush each, after a discarded 20,000-row warm-up. |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-08. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: RegionServer heap pinned by retired MSLAB data chunks (`maxCount × chunkSize`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | 0.0 / 0.1 / 0.5 / 1.0 (1.0 = default, `MemStoreLAB.java:64`) at both tiers (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A7) | As filed the unit heap was `MemoryMXBean` after `System.gc()` (TLAB error of 5–13 MiB, larger than the p = 0.1 effect) and the cluster heap `jstat`; A2/A7 use a TLAB-free live histogram (Total bytes + exact live `OnheapChunk` instances; in-process at the unit tier, measure-lib `live-heap` at the cluster tier). Gap named in B3d: pooled vs on-demand chunks are not separable in a histogram; the stats line (`created`) and the TRACE pool-full lines cover it. |
| A. Core question | usage driven to the limit and past it | Met | Unit K = 200 > 115; cluster U = 402 > N(0.1) = 70, N(0.5) = 353; P = 1.0 (N = 706) is the non-binding control. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls (P = 0 no pool, P = 1.0 non-binding, round 2 reuse, fresh instances). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | "≈", "± 10 MiB", "± 5 chunks" and "b" replaced by frozen bands with resolutions and source-traced allowances (A = 6 chunks, heap residual window). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A4, A9) | Rows for exceed, flat, growth over cycles, control, limit not reached, operand > limit exist; added missing/NA and heap-not-explained mappings. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A2, A5) | Unit: `fromPool` vs held counts (K − e chunks made on demand). Cluster as filed: only the 300-s stats line; A5 sets the `ChunkCreator` logger to TRACE, so each on-demand chunk past the cap logs `The chunk pool is full. Reached maxCount= N` (`ChunkCreator.java:194-196`). |
| B. Logic | alternative explanations and their controls | Met | P = 0 (no pool), P = 1.0 (non-binding), identical workload/heap per P, round 2; A5 holds compaction out (`hbase.hstore.compactionThreshold=100`), tuner stays off (no min/max range keys). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | As filed: `mvn -am install` (forbidden; shared `~/.m2`), a source build of the cluster, `start-hbase.sh`/`stop-hbase.sh` (ssh to localhost fails), `HBASE_REGIONSERVER_OPTS=-XX:+UseParallelGC` next to `bin/hbase`'s default CMS (conflict). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A6) | Fixed 5-min waits replaced by "wait for the next stats line"; warm-up, flush completion condition and reading points made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Harness listed as step-1 work; written here; pc72 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 200 MiB under `-Xmx2200m`. Cluster: memstore heap ≈ 902 MB per round under the global lower mark 0.95 × 1.53 GiB; ≈ 2 GB of HFiles + WAL per boot on `/mydata` (701 GB free); ~11 min per boot (two 300-s stats lines). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ChunkCreator.java:95-104, 123-125, 177-209, 237-270, 313-399, 412-421, 430-461, 468-497, 594-622`, `MemStoreLABImpl.java:182-211, 263-299, 319-347`, `Chunk.java:109-136`, `OnheapChunk.java:38-45`, `HRegionServer.java:1804-1825`, `MemorySizeUtil.java:232-267`, `HRegion.java:3099-3105`, `bin/hbase:158-186` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run the probe from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install`; module-default argLine | A1 (2026-12-08) | shared `~/.m2`; order 43 |
| R2 | Warm-up arm; chunk list local to `load()`; TLAB-free in-process live histogram (OnheapChunk count + Total); trace every retained copy | A2 | orders 7, 16, 26; Hadoop batch lesson |
| R3 | Unit bands U0–U6 with resolutions; tuner probe recorded only | A3 | orders 26/28/30 |
| R4 | Unit verdict mapping incl. missing/NA | A4 | every outcome needs a row |
| R5 | Node distribution copy, `hbase-daemon.sh`, `HBASE_OPTS=-XX:+UseParallelGC`, non-default ports, TRACE on `ChunkCreator`, compaction held out | A5 | environment.md §4; CMS/ParallelGC clash; disallow evidence; instcheck showed a compaction request after the third flush |
| R6 | Warm-up PE + flush before the baseline; `DisabledRegionSplitPolicy`; reading points B/L/F; wait-for-stats-line; marks | A6 | orders 5–7 |
| R7 | measure-lib `live-heap` with `OnheapChunk` counts; U = 402, N from heap max, retained-copy trace and allowance A = 6 | A7 | count every retained copy |
| R8 | Cluster bands C0–C7; side observations recorded only | A8 | orders 26/28/30 |
| R9 | Cluster verdict mapping incl. missing/NA | A9 | every outcome needs a row |
| R10 | (stage 3) The tuner-decrease probe tests A3's bypass, not B1's claim; give it its own claim or mark it recorded only | left for stage 3 (section D) | does not change the claim |
| R11 | (stage 3) B3e step 7 and B4 use `stop-hbase.sh`/`jps HQuorumPeer`; on JDK 8 an `-XX:+UseParallelGC` in `HBASE_REGIONSERVER_OPTS` needs `HBASE_OPTS` set | left for stage 3 | runbook portability |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-08); sha256 from `run1/analysis-scripts-at-freeze.sha256`. Known-answer
inputs: `harness/known-answer.tar.gz` (built by `known_answer.py` from the real instcheck outputs), results
`run1/known-answer-results.txt` (14/14 MATCH).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `7daa7e46a7ebb8e1d173fc2da7e5677a466bbb56d4870a4db1ae8b0286aeb572` | `u-pass` → Confirmed / Confirmed; `u-refute-created` (created 12 > 11) → Refuted / Refuted; `u-refute-retained` (flushed 20 > 11) → Refuted / Refuted; `u-malformed-missing` → Not confirmed / Not confirmed; `u-na` (chunks=NA) → Not confirmed / Not confirmed; `u-heap` (+10 MiB) → Not confirmed / Not confirmed; `u-control` (loaded 30) → Not confirmed / Not confirmed | `run1/prefreeze/unit/readings.txt` (K = 40, all arms; P01 binding with 29 on-demand chunks): every CAP field read by hand against the probe source; per retained chunk 1,049,314 B |
| `analyze_cluster.py` | `c1dd1509691dc928ac0d5d2932b723e85faf5974c04b0e5f8be03ad7737f2f85` | `c-pass` → Confirmed / Confirmed; `c-refute-over` (R_F1 = N + 20) → Refuted / Refuted; `c-malformed` (garbled heap JSON) → Not confirmed / Not confirmed; `c-na-stats` (no stats line) → Not confirmed / Not confirmed; `c-control-fail` (R_L1 = 60) → Not confirmed / Not confirmed; `c-heap` (+100 MiB) → Not confirmed / Not confirmed; `c-no-trace` (pool-full lines blanked) → Not confirmed / Not confirmed | `run1/prefreeze/cluster/P00`, `P01` (200,000 rows, U = 101, N(0.1) = 70) and `P00b` (final script with the compaction threshold): every band checked by hand against `rs.log.copy`, `heap-*.json`, `marks.txt`. **The end-to-end run caught an analyzer bug before the freeze**: at P = 0 (N = 0) `binding` was true, so C6 expected pool-full lines where no pool exists; fixed to `binding = P > 0 and N < U − 1` (A8 text updated before the freeze). |
| `known_answer.py` | `aa977bb506dc6440fdd778ee0ef10994fa58a5c3d299db78c0c0456e0901943a` | builds the inputs above; 14/14 MATCH | — |
| `TestChunkPoolMaxSizeCap.java` (probe) | `7a92d039ddba3fe94d134c158d3d9eb0a85ed534d460bee54015c0594afaa5a0` | — | unit instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `flush.rb`, `amend.py` | see `run1/analysis-scripts-at-freeze.sha256` | — | used by the instchecks |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `live-heap` (classes), `direct` (attach warm-up), `jmx` (heap max), `wait-log`, `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (pc63 EST 23:48–00:23 on 2026-12-08/09 for run 1, audit and instchecks from 23:19; node MST 21:48–22:23; RS logs UTC 04:49–05:23 on 2026-12-09) | not done |
| Node (CloudLab name and type) | `pc72` (`node2` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o65` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (`-Dhadoop.profile=3.0`, online) | |
| Local source copy | `copy-source.sh` copy of the repository's `systems/hbase/source/` (rel/2.6.7) at repository HEAD `9f84255e6`, in the run folder `src/` (probe added; nothing installed) | |
| Case-file commit / harness commit | `171a84d3d` (case file as filed) / harness not committed (filed by the coordinator) | |
| Storage for node data | `/mydata` (local disk); cluster distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-08 on pc72) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount-run1/` (`unit/`, `cluster/{instcheck,main}/<arm>/`, `chain/`) | |

JVMs: unit surefire JVM `-Xmx2200m -Xms1000m` (module default, Parallel GC; printed by the probe). Cluster RS
`-Xms4g -Xmx4g -XX:+UseParallelGC` (+ GC log), `MemoryMXBean` max 4,116,185,088 B; master and ZooKeeper `-Xmx1g`
(`HBASE_HEAPSIZE=1g`), PE client 1 GiB.

## 3. Runbook defects

None during run 1. The as-filed runbook problems were found in the audit and fixed before the freeze (A1, A5, A6); the
analyzer bug at P = 0 was found by the pre-freeze end-to-end check (§1.2).

## 4. Run 1

**Scope:** both tiers, all four values. Unit: 2026-12-08 23:48:18–23:48:48 EST (one surefire JVM, 4.63 s). Cluster:
23:48:48 EST – 00:23:23 EST on 2026-12-09 (node 21:48:48–22:23:23 MST; RS logs UTC 04:49–05:23), P = 0.0, 0.1,
0.5, 1.0 one after the other (`chain.sh`). **Command log:**
`hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous/run1/chain.log`,
`run1/unit/unit-run-run.log`, `run1/cluster/<arm>/cluster-run.log`. Analyzer outputs (frozen scripts):
`run1/unit/analyze_unit.out`, `run1/cluster/analyze_cluster.out`.

### 4.1 Readings

**Unit tier** — `run1/unit/readings.txt` (K = 200; deltas to each arm's baseline, taken before its `ChunkCreator`).

| p (maxCount m) | stage | created | fromPool / held | mapped / poolSize | live OnheapChunk Δ | live-heap Total Δ | Bands |
|---|---|---|---|---|---|---|---|
| 0.0 (0) | loaded-r1 / -r2 | 0 / 0 | 0 / 200 (200 on demand) | 200 / 0 | 200 / 200 | 200.05 / 200.05 MiB | U0–U2, U5 PASS |
| 0.0 (0) | flushed-r1 / -r2 | 0 / 0 | — | 0 / 0 | 0 / 0 | +3.3 KB / +3.7 KB | U3, U4, U6 PASS |
| 0.1 (11) | loaded-r1 / -r2 | 11 / 11 | 11 / 200 (189 on demand) | 200 / 0 | 200 / 200 | 200.05 / 200.06 MiB | PASS |
| 0.1 (11) | flushed-r1 / -r2 | 11 / 11 | — | 11 / 11 | 11 / 11 | 11.01 / 11.01 MiB | PASS |
| 0.5 (57) | loaded-r1 / -r2 | 57 / 57 | 57 / 200 (143 on demand) | 200 / 0 | 200 / 200 | 200.05 / 200.06 MiB | PASS |
| 0.5 (57) | flushed-r1 / -r2 | 57 / 57 | — | 57 / 57 | 57 / 57 | 57.02 / 57.02 MiB | PASS |
| 1.0 (115) | loaded-r1 / -r2 | 115 / 115 | 115 / 200 (85 on demand) | 200 / 0 | 200 / 200 | 200.05 / 200.05 MiB | PASS |
| 1.0 (115) | flushed-r1 / -r2 | 115 / 115 | — | 115 / 115 | 115 / 115 | 115.03 / 115.03 MiB | PASS |
| 1.0 | TUNE (recorded only) | 115 | — | 115 / **57** (maxCount → 57) | 115 | 115.03 MiB | — |

Surefire: `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/org.apache.hadoop.hbase.regionserver.TestChunkPoolMaxSizeCap.txt`).
Pool lines: `Allocating data MemStoreChunkPool with chunk size 1 MB, max count 11 / 57 / 115`, `data poolSizePercentage
is less than 0. So not using pool` at p = 0, and `data max count for chunks decreased from 115 to 57` for the tuner
probe (`run1/unit/pool-lines.txt`). Analyzer: 68/68 band checks PASS, `VERDICT: Confirmed - caps`
(`run1/unit/analyze_unit.out`).

**Cluster tier** — `run1/cluster/<arm>/` (R = live `OnheapChunk` instances, T = live-heap Total, both from measure-lib
`live-heap`; U = 402; A = 6).

| P | N (pool line; predicted) | Observable | Reading | Band | Evidence |
|---|---|---|---|---|---|
| 0.0 | no data pool (`data poolSizePercentage is less than 0`) | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 3 / 405 / 3 / 405 / 3 | C0, C2, C3, C4 PASS | `P00/heap-*.json`, `P00/rs.log.copy` |
| 0.0 | | TestTable flush dataSize (warm-up, r1, r2) | 21,040,000 / 841,600,000 / 841,600,000 B, 3 flushes | C1 PASS | `P00/flush-lines.txt` |
| 0.0 | | pool-full lines r1 / r2; heap residual F1 / F2 | 0 / 0; +0.8 / +1.2 MiB (ΔR = 0) | C6, C7 PASS | `P00/rs.log.copy`, `heap-*.json` |
| 0.1 | 70; 70 | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 14 / 405 / **70** / 405 / **70** | C0, C2–C4 PASS | `P01/heap-*.json` |
| 0.1 | | stats after r1 / r2: pool size, created, reused | 67, **70**, 11 / 70, **70**, 78 | C5 PASS | `P01/rs.log.copy` (04:57:20, 05:02:20 UTC) |
| 0.1 | | pool-full TRACE lines r1 / r2 | 335 / 335, all `maxCount= 70` | C6 PASS | `P01/rs.log.copy` |
| 0.1 | | heap T_F − T_B (ΔR) r1 / r2; residual | 112.8 MiB (56) / 113.7 MiB (56); +0.8 / +1.6 MiB | C7 PASS | `P01/heap-*.json` |
| 0.5 | 353; 353 | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 14 / 405 / **353** / 405 / **353** | C0, C2–C4 PASS | `P05/heap-*.json` |
| 0.5 | | stats r1 / r2 | 350, **353**, 11 / 353, **353**, 361 | C5 PASS | `P05/rs.log.copy` (05:07:45, 05:12:45 UTC) |
| 0.5 | | pool-full lines r1 / r2 | 52 / 52, all `maxCount= 353` | C6 PASS | `P05/rs.log.copy` |
| 0.5 | | heap T_F − T_B (ΔR) r1 / r2; residual | 678.8 MiB (339) / 680.2 MiB (339); +0.8 / +2.1 MiB | C7 PASS | `P05/heap-*.json` |
| 1.0 (default) | 706; 706 | R_B / R_L1 / R_F1 / R_L2 / R_F2 | 14 / 405 / **405** / 405 / **405** | C0, C2–C4 PASS | `P10/heap-*.json` |
| 1.0 | | stats r1 / r2 | 402, **405**, 11 / 405, **405**, 413 | C5 PASS | `P10/rs.log.copy` (05:18:09, 05:23:09 UTC) |
| 1.0 | | pool-full lines r1 / r2 | 0 / 0 | C6 PASS | `P10/rs.log.copy` |
| 1.0 | | heap T_F − T_B (ΔR) r1 / r2; residual | 782.5 MiB (391) / 783.6 MiB (391); +0.5 / +1.5 MiB | C7 PASS | `P10/heap-*.json` |
| all | | C1 per P > 0 | 3 TestTable flushes, rounds 841,600,000 B each; no `compaction requested=true` (20 flush lines) | C1 PASS | `P*/flush-lines.txt` |

Every boot: RS `-Xms4g -Xmx4g -XX:+UseParallelGC` (`-Xmx1g` before it is overridden), heap max 4,116,185,088 B
(`P*/rs-heap-mxbean.json`), leftovers clean after the stop (`P*/leftovers.json`). Analyzer: all bands PASS at all four
P, R_F1 not flat across P > 0 (70 / 353 / 405), `VERDICT: Confirmed - caps` (`run1/cluster/analyze_cluster.out`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. The knob reached the check: `maxCount` 0/11/57/115 [observed: `run1/unit/pool-lines.txt`,
   `readings.txt`]; usage passed every limit: 200 live chunks and +200.05 MiB at every p, p = 0 included [observed:
   `readings.txt` loaded lines]; fixed settings (1 MiB chunk, 128 MiB global, initial 0, index 0.1, fresh creator per
   arm, executor shut down) are in the probe [observed: `harness/TestChunkPoolMaxSizeCap.java`]; arm baselines held
   0 chunks [observed: `ARM-BEGIN` lines].
2. **Readings** — nothing unusual; round 2 repeats round 1 to the chunk and within 1 KB of heap.
3. **Matched row** — B2g row 1, "`created <= maxCount` and flushed `mapped`/heap ≈ `maxCount` x 1 MiB, scaling with
   p": created = 11/57/115 = maxCount, flushed mapped = live chunks = 11/57/115, heap +11.01/57.02/115.03 MiB
   [observed: `readings.txt`], with control row 5: p = 0 flushed heap +3.3 KB, loaded 200 MiB at all p [observed].
   Disallow evidence: 189/143/85 chunks per round came back with `isFromPool() == false` after `created` reached
   `maxCount` [observed: `fromPool`, `held`].
4. **Excluded rows** — row 2 (created > maxCount or flushed mapped > maxCount): created and mapped equal maxCount
   [observed]. Row 3 (heap above maxCount × 1 MiB with mapped == maxCount): residual ≤ 0.03 MiB [observed]. Row 4
   (round 2 grows): created and chunks equal in both rounds [observed]. Row 6 (loaded heap not ≈ 200 MiB): 200.05 MiB
   [observed]. Row 7 (tuner) is recorded only (A3): mapped stays 115 while maxCount/poolSize drop to 57 [observed: TUNE].
5. **Observed vs. inferred** — the conclusion rests on observed counts and heap; the only inference is that live
   `OnheapChunk` instances after `putbackChunks` are the pool's (A2's retained-copy trace) [inferred: the probe holds
   only ids; `mapped == poolSize == chunks`].
6. **Deviations and gaps** — none from the frozen design. The probe drives `ChunkCreator` directly (no memstore), as
   filed; the cluster tier covers the memstore path.
7. **Core question** — retained heap after a flush followed the knob exactly (11/57/115 chunks for p = 0.1/0.5/1.0,
   0 without the pool, parts 1 and 3), the check's operand never passed maxCount and every chunk past it was made on
   demand and freed at putback (part 3). The constraint caps the pool-retained heap at `maxCount × chunkSize`.

**Conclusion (unit, one line):** B2g row 1 (with control row 5) — **confirmed**: Confirmed — caps.

**Cluster tier**

1. **Validity** — valid. Knob reached the limit: pool line N = 70/353/706, equal to the prediction from the RS heap
   max, and the no-pool line at P = 0 [observed: `P*/rs.log.copy`, `rs-heap-mxbean.json`]. One memstore, no premature
   flush: 3 TestTable flushes per boot, each round 841,600,000 B = 800,000 × 1052 [observed: `P*/flush-lines.txt`].
   Usage passed every cap: 405 live chunks before each flush at every P [observed: `heap-L*.json`]. Held fixed: RS
   4 GiB Parallel GC [observed: `cluster-run.log` JVM args], initial 0, MSLAB on, compacting NONE, flush size 4 GiB,
   compaction threshold 100 [observed: `P*/conf/hbase-site.xml`].
2. **Readings** — nothing contradicts another. The stats lines show 3 pool chunks in active system segments after
   round 1 (pool size N − 3, created N) and back in the pool after round 2 (system regions flushed in between, e.g.
   `hbase:meta` at 05:08:12 UTC in P05) [observed: `rs.log.copy`] — inside A.
3. **Matched row** — B3g row 1, "R2 ≈ min(U+b, N(P)) and H2−H0 ≈ that x 2 MiB for every P": R_F = 3 / 70 / 353 / 405
   for P = 0 / 0.1 / 0.5 / 1.0 = min(U + 3, N) [observed: `heap-F*.json`], heap above baseline 0.8 / 112.8 / 678.8 /
   782.5 MiB with residuals ≤ 2.1 MiB against ΔR × 2 MiB [observed]. Control rows 5 (R1 = 405 = U + 3 at every P)
   and 7 (P = 0: R_F = R_B = 3) [observed]. Disallow branch: 335 and 52 pool-full TRACE lines per round at P = 0.1 and
   0.5, each `Reached maxCount= N` — exactly R_L − N on-demand chunks [observed: `rs.log.copy`]; stats `created` = N.
4. **Excluded rows** — row 2 (R2 > N + 5 at 0.1/0.5): 70 and 353 = N. Row 3 (R2 same for all P): 70/353/405. Row 4
   (R4 > R2): R_F2 = R_F1 at every P. Row 6 (R1 well below U or premature flush): R_L = 405, 3 flushes. Row 8
   (stats Y > N): Y = N at binding P, 405 < 706 at P = 1.0 [all observed].
5. **Observed vs. inferred** — inferred: (a) the 3 extra chunks at every P are current chunks of system-region active
   segments [inferred: present at P = 0 too, where only active segments can hold chunks; stats pool size N − 3 after
   round 1]; (b) the chunks retained at P > 0 after the flush are pool chunks [inferred: R_F = created = N at binding P;
   at P = 0 none are retained].
6. **Deviations and gaps** — none from the frozen design. Pooled vs on-demand chunks are not separable in the
   histogram; the stats `created` count and the pool-full lines separate them.
7. **Core question** — usage before the flush was the same at every P (405 chunks ≈ 810 MiB), and what the RS kept
   after the flush followed the knob: 0, 70, 353 chunks at P = 0, 0.1, 0.5 and all 405 at the non-binding default
   (parts 1, 3); the check's operand stopped at N and every further chunk was made on demand and freed (part 3); a
   second write/flush cycle kept the same count (part 4). The key caps the heap pinned by MSLAB chunks between flushes
   at `maxCount × 2 MiB`; it does not cap memstore usage itself (on-demand chunks), as the case says.

**Conclusion (cluster, one line):** B3g row 1 (with control rows 5 and 7) — **confirmed**: Confirmed — caps.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/pool-lines.txt` (max count 11/57/115, no-pool at 0), `readings.txt` loaded lines (chunks 200); cluster `P01/P05/P10 rs.log.copy` pool lines (70/353/706), `P05/flush-lines.txt` (841,600,000 B twice, 21,040,000 warm-up), `P*/cluster-run.log` RS args (`-Xmx4g`, `UseParallelGC`), `P*/conf/hbase-site.xml`. |
| 2. Readings | yes | `P05/flush-lines.txt` shows the extra `hbase:meta` and namespace flushes at 05:08–05:09 UTC; they are system regions, not TestTable, and explain stats pool size 350 → 353. |
| 3. Matched row | yes | Re-read `P01/P05/P10/heap-F1.json`, `heap-F2.json` (70/353/405), the four `data stats` lines (created 70, 353, 405) and the first pool-full line of P01 and P05 (`Reached maxCount= 70`, `= 353`); unit flushed lines (mapped = chunks = 11/57/115). |
| 4. Excluded rows | yes | Every refuting row checked against the same files: no R_F above N, no growth, not flat, created never above N; unit created never above m. |
| 5. Observed vs. inferred | yes | (a) holds: `P00/heap-B/F*.json` = 3 chunks with no pool; (b) holds: R_F = created = N. |
| 6. Deviations and gaps | yes | `run1/chain.log`: steps ran in order, rc=0; no analyzer change after the freeze (sha256s match `run1/analysis-scripts-at-freeze.sha256`). |
| 7. Core question | yes | The steps run from the frozen bands to B2g/B3g row 1 as audited; both tiers answer "caps" for the pool-retained heap. |

### 5.2 Run 2?

**No** — 2026-12-09. Every part of §5.1 holds on observed readings with exact counts, both tiers agree, and the result
confirms the estimate (no refutation, no bypass to confirm).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested (B1):** in the default on-heap memstore mode, after a write load that needs more MSLAB chunks than
`maxCount` and a full flush, the RegionServer keeps alive at most `maxCount` data chunks, i.e. the heap retained by
memstore chunks after flush is ≈ `min(chunksUsed, maxCount) × chunkSize`, and it does not grow over repeated
write/flush cycles. "Confirmed" below means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1 with control row 5: retained 11/57/115 chunks (+11.01/57.02/115.03 MiB) = maxCount for p = 0.1/0.5/1.0, 0 at p = 0; 200 chunks loaded at every p; created = maxCount, rest on demand; no growth in round 2 | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — B3g row 1 with control rows 5 and 7: RS live chunks after flush 3/70/353/405 for P = 0/0.1/0.5/1.0 (N = 0/70/353/706; 405 loaded before every flush), heap +0.8/112.8/678.8/782.5 MiB; stats created = N; 335/52 pool-full lines per round at 0.1/0.5; same in round 2 | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); the P = 0 arm (no pool, nothing retained) and the
non-binding default (retention = usage) bracket the binding values.

**Outcome class — one-line reason:** estimate positive and both tiers Confirmed — caps → **true positive**.

**Findings beyond the verdict (recorded only):** (1) the heap tuner's decrease path keeps the chunks it polls out of
the pool in `chunkIdMap` (unit TUNE line: maxCount and pool size 115 → 57, live chunks and heap stay 115 / 115.03 MiB),
as the case's A3 predicted; (2) with the default value 1.0 and a 4 GiB RS, the RS kept 782.5 MiB of idle MSLAB chunks
after a full flush (405 chunks; the pool may keep up to 706 × 2 MiB ≈ 1.38 GiB = 0.9 × the global memstore size).

**Feedback filed:** the case file's section D text is in `case-amended.md` (to be copied by the coordinator); amendments
A1–A9 (2026-12-08) as listed in §1. No section of the claim is refuted.

