# hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md) (queue order 68)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: after a heap-tuner raise through line 444 the pool kept min(D, raised maxCount) = 128 / 256 / 400 chunks for P = 0.25 / 0.5 / 1.0, up from 64 / 128 / 256; cluster: RS live MSLAB chunks after a full flush rose from N0 to N1 = 44 → 79 and 110 → 198 at P = 0.1 / 0.25, 220 → 254 (demand-bound) at 0.5, 254 at the non-binding default, 3 without a pool; every reading equal to the frozen pool model)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `38591c146` (the case file was last changed in `171a84d3d`), sha256 `813a6cbced620a4b59c1930081d6eaa0b97986b8116699ce5e008cfd5df73af9`. After the audit's amendments A1–A9 (all 2026-12-10, before any reading of run 1): **frozen sha256 `74700ae69574fbd60106f1270bbfee61b26d05cb79ed52ad61a316c4c87b974a`** ([`run1/case-amended.FROZEN.md`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 00:33:48 EST (node pc99 22:33:48 MST on 2026-12-09; daemon and surefire logs are UTC, 05:33:48), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous/`](../harness/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous/): `TestChunkPoolTuneMaxCount.java` (unit probe), `unit-run.sh`; `tuner/verif/FileHeapMemoryTuner.java` (deterministic heap tuner), `cluster-run.sh`, `flush.rb`; `chain.sh`, `push.sh`; `caps.py` (predicted maxCount, Java float semantics), `poolsim.py` (exact pool model), `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.gz`; `amend.py` (inserts A1–A9), `freeze.sh`; `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): `poolSizePercentage` P = 0.0, 0.25, 0.5, 1.0 (default) on a fresh `ChunkCreator` each (256 KiB chunks, 64 MiB global memstore, index percent 0; maxCount 256P → tune 128 MiB = 512P → 32 MiB = 128P → 128 MiB = 512P), D = 400 chunks per load, three loads, after a discarded warm-up arm. Cluster (B3): `hbase.hregion.memstore.chunkpool.maxsize` = 0.0, 0.1, 0.25, 0.5, 1.0 (default), one pseudo-distributed boot each (RS heap 4 GiB Parallel GC; heap tuner on with the deterministic file tuner; memstore 0.25 → 0.45 → 0.25 → 0.45; data-pool N0 / N1 = 44/79, 110/198, 220/397, 441/794), PE 500,000 × 1000-B rows per round (U = 251 chunks), rounds A (before tuning), C (after the raise, line 444), E (after a decrease and a second raise), after a discarded 20,000-row warm-up. |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: RegionServer heap held by MSLAB pool chunks (`maxCount × chunkSize`), which line 444 raises. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly → Met (A6) | Unit 0 / 0.25 / 0.5 / 1.0 (default) as filed. Cluster as filed {0.5, 0.25, 0} lacked the default; A6 runs 0 / 0.1 / 0.25 / 0.5 / 1.0. The tuner target (the second operand of line 436) is varied up, down, up at every P. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A7) | Unit heap as filed was `MemoryMXBean` after `System.gc()` (TLAB error 5–13 MiB in orders 16/26); cluster `GC.heap_info`. Both replaced by TLAB-free live histograms (exact `OnheapChunk` count + Total). Gap named: pooled vs leaked chunks are not separable in a histogram; `created`/`poolSize` (unit) and the TRACE pool-full lines (cluster) separate them. |
| A. Core question | usage driven to the limit and past it | Partly → Met (A6) | Unit D = 400 > every cap except 512 (demand-bound column, as filed). Cluster as filed W1 (≈1.7 GB) exceeded the start memstore limit, so flushes would fire inside the round; A6 uses U = 251 chunks, above N1 at 0.1/0.25, between N0 and N1 at 0.5, below N0 at 1.0. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (P = 0, non-binding P, R_B after tune). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7, A8) | "≈", "±10 MiB", "±5 chunks" replaced by the exact model (`poolsim.py`) with stated resolutions and allowance A = 6. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A4, A9) | Missing/NA, tuner-not-run, secondary-clause refutation mapped. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A2, A5, A8) | Unit: `fromPool` vs `held` (D − fromPool on demand). Cluster as filed: none (DEBUG stats only, optional); A5 sets the `ChunkCreator` logger to TRACE, one `The chunk pool is full. Reached maxCount= N` line per on-demand chunk. |
| B. Logic | alternative explanations and their controls | Met | P = 0 (no pool), P = 1.0 (non-binding), T1 after the raise (nothing allocated), compaction held out, per-region flush out of reach. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | As filed: `mvn -am install` / `clean install` (shared `~/.m2`), source build of the distribution, default ports, G1 next to `bin/hbase`'s CMS. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A6) | Wait conditions (Finished flush line, `memstore heap size to` line ≤ 60 s), reading points B/LA/FA/T1/LC/FC/T2/T3/LE/FE exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Written here; pc99 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 168 MiB under `-Xmx2200m`. Cluster 526 MB cells per round (heap ≈ 0.58 GB < 0.95 × 1.03 GB start limit); ≈ 2 GB WAL + HFiles per boot on `/mydata` (688 GB free); ~3 min per boot. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ChunkCreator.java:73, 95-104, 177-203, 261-267, 313-399, 430-461, 468-497, 594-622`, `HeapMemoryManager.java:94-96, 131-199, 276-420, 533-573`, `HRegionServer.java:1804-1832, 2357-2359`, `MemorySizeUtil.java:143-155, 232-267` (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Probe from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install`; module-default argLine | A1 (2026-12-10) | shared `~/.m2`; order 43 |
| R2 | One test method with a warm-up arm; chunk list local to `load()`; TLAB-free in-process histogram; `created` by reflection; every retained copy traced (polled chunks stay in `chunkIdMap`) | A2 | orders 7, 16, 26; Hadoop batch lesson |
| R3 | Unit bands UA–UF from the exact pool model, with resolutions | A3 | orders 26/28/30 |
| R4 | Unit verdict mapping incl. missing/NA and the secondary clause | A4 | every outcome needs a row |
| R5 | Node distribution copy, `hbase-daemon.sh`, non-default ports, 4 GiB Parallel GC RS, tuner built against the internal classpath and applied once per change, TRACE on `ChunkCreator`, compaction and per-region flush held out | A5 | environment.md §4; CMS/G1 clash; disallow evidence; order 65 |
| R6 | Knob set incl. the default; exact caps; a single-region workload below the start memstore limit; scripted procedure with marks | A6 | filed W1 flushes inside the round; filed caps for 2 GiB G1 |
| R7 | measure-lib `live-heap` with `OnheapChunk` counts; retained-copy trace; model predictions; A = 6 | A7 | count every retained copy |
| R8 | Cluster bands C0–C5; side observations recorded only | A8 | orders 26/28/30 |
| R9 | Cluster verdict mapping incl. tuner-not-run and secondary clause | A9 | every outcome needs a row |
| R10 | (stage 3) B3f's "R_E ≈ 207" misses that a re-raised cap can create new pool chunks while the polled ones stay leaked (kept heap then rises above the earlier peak); the model shows it at P = 0.5 | left for stage 3 (section D) | prediction gap, does not change the claim |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-10); sha256 from `run1/analysis-scripts-at-freeze.sha256`. Known-answer
inputs: `harness/known-answer.tar.gz` (built by `known_answer.py` from the real instcheck outputs), results
`run1/known-answer-results.txt` (22/22 MATCH).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `a17a329a2e99f9cdb…` (full in the sha256 file) | `u-pass` → Confirmed / Confirmed; `u-main-noraise` (U2 maxCount = U0) → Refuted / Refuted; `u-main-overshoot` → Refuted / Refuted; `u-sec-freed` (U4 mapped 32) → Refuted (secondary) / same; `u-malformed`, `u-missing`, `u-na` → Not confirmed / Not confirmed; `u-heap` (+10 MiB) → Not confirmed / Not confirmed; `u-control` (P = 0 pool 5) → Not confirmed / Not confirmed; `u-band` (fromPool 99) → Not confirmed / Not confirmed | `run1/prefreeze/unit/readings.txt` (D = 100, every arm): all bands PASS, read by hand against the probe source. **It caught an analyzer defect before the freeze**: the as-written refutation rules assumed D = 400 binding and fired at D = 100 where the model predicts equal pools; fixed to apply only where the model predicts a difference. |
| `analyze_cluster.py` | `a727c391e4cf0d903…` | `c-pass` → Confirmed / Confirmed; `c-main-notraised` (R_FC = R_FA), `c-main-no444line` (increased line blanked), `c-main-overshoot` (R_FC 200) → Refuted / Refuted; `c-sec-freed` (R_T2 = R_FC − 20), `c-sec-regrew` (32 E TRACE lines blanked) → Refuted (secondary) / same; `c-malformed`, `c-na`, `c-notune` (setting line blanked), `c-heap` (+100 MiB), `c-notrace` (all TRACE lines blanked), `c-control` (P = 0 R_FA 60) → Not confirmed / Not confirmed | `run1/prefreeze/cluster/P010`, `P000` (200,000 rows, U = 101): every band PASS, every reading equal to the model, checked by hand against `rs.log.copy`, `heap-*.json`, `marks.txt`. **`c-notrace` caught a defect before the freeze**: with no TRACE line at all the queue-regrowth rule read "Refuted (secondary)"; it now applies only when the TRACE counts of rounds A and C pass C4 (A9 text updated before the freeze). |
| `poolsim.py`, `caps.py` | `335343c777f14c46b…`, `90f4c5ee45f3e731f…` | used by both analyzers; unit model = the filed B2f table at every filed cell | instcheck readings equal the model exactly |
| `known_answer.py` | `da5cb367ee901e393…` | builds the inputs above; 22/22 MATCH | — |
| `TestChunkPoolTuneMaxCount.java`, `FileHeapMemoryTuner.java` | `96531287ef8133ae0…`, `22ad618c752955302…` | — | instchecks above |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `live-heap` (classes), `direct` (attach warm-up), `jmx` (heap max), `wait-log`, `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-10 (node0 EST 00:20–00:55; audit and instchecks 00:20–00:33, run 1 00:33:52–00:49:15; node MST 22:33–22:49 on 2026-12-09; RS/surefire logs UTC 05:34–05:49) | not done |
| Node (CloudLab name and type) | `pc99` (`node4` of `jason92-326665`), 32 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o68` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (`-Dhadoop.profile=3.0`, online) | |
| Local source copy | `copy-source.sh` copy of the repository's `systems/hbase/source/` (rel/2.6.7) at repository HEAD `38591c146`, in the run folder `src/` (probe added; nothing installed; deleted after the run) | |
| Case-file commit / harness commit | `171a84d3d` (case file as filed) / harness not committed (filed by the coordinator) | |
| Storage for node data | `/mydata` (local disk); cluster distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 on pc99) | |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount-run1/` (`unit/{instcheck,main}`, `cluster/{instcheck,main}/<arm>/`, `chain/`, `harness/`, `tuner/`) | |

JVMs: unit surefire JVM `-Xmx2200m -Xms1000m` (module default, Parallel GC; printed by the probe). Cluster RS
`-Xms4g -Xmx4g -XX:+UseParallelGC` (+ GC log; `-Xmx1g` before it is overridden), `MemoryMXBean` max 4,116,185,088 B;
master and ZooKeeper `-Xmx1g`, PE client 1 GiB; `HBASE_CLASSPATH` = the tuner jar.

## 3. Runbook defects

None during run 1. The as-filed runbook problems were found in the audit and fixed before the freeze (A1, A5, A6); the
two analyzer defects were found by the pre-freeze known-answer and end-to-end checks (§1.2).

## 4. Run 1

**Scope:** both tiers, all values. Unit: 2026-12-10 00:33:52–00:34:19 EST (one surefire JVM, 8.3 s). Cluster:
00:34:19–00:49:15 EST (node 22:34–22:49 MST; RS logs UTC 05:34–05:49), P = 0.0, 0.1, 0.25, 0.5, 1.0 one after the other
(`chain.sh`, ~3 min per boot). **Command log:**
`hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous/run1/chain.log`,
`run1/cluster/<arm>/cluster-run.log`. Analyzer outputs (frozen scripts): `run1/unit/analyze_unit.out`,
`run1/cluster/analyze_cluster.out` (the analyzers read `rs.log.copy`; it is gzipped in the excerpts).

### 4.1 Readings

**Unit tier** — `run1/unit/readings.txt` (D = 400; deltas to each arm's baseline, taken before its `ChunkCreator`).
Flushed = after `putbackChunks`. Every reading equals the model (`poolsim.unit_arm`).

| P | stage | maxCount | created | fromPool / held | mapped = live chunks | poolSize | live Total Δ |
|---|---|---|---|---|---|---|---|
| 0.0 | every stage | 0 | 0 | 0 / 400 at loads | 400 loaded, 0 flushed | 0 | 100.10 MiB loaded, +6.6 KiB at U5 flushed |
| 0.25 | U1 flushed | 64 | 64 | 64 / 400 | 64 | 64 | 16.02 MiB |
| 0.25 | U2 tune up (line 444) | **128** | 64 | — | 64 | 64 | 16.02 MiB |
| 0.25 | U3 flushed | 128 | 128 | 128 / 400 | **128** | 128 | 32.03 MiB |
| 0.25 | U4 tune down / U5a up again | 32 / 128 | 128 | — | **128** / 128 | 32 / 32 | 32.03 MiB |
| 0.25 | U5 flushed | 128 | 128 | **32** / 400 | 128 | **32** | 32.03 MiB |
| 0.5 | U1 / U2 / U3 flushed | 128 / **256** / 256 | 128 / 128 / 256 | 128, 256 / 400 | 128 / 128 / **256** | 128 / 128 / 256 | 32.03 / 32.03 / 64.06 MiB |
| 0.5 | U4 / U5a / U5 flushed | 64 / 256 / 256 | 256 | 64 / 400 | 256 | 64 | 64.05 MiB |
| 1.0 (default) | U1 / U2 / U3 flushed | 256 / **512** / 512 | 256 / 256 / 400 | 256, 400 / 400 | 256 / 256 / **400** (demand-bound) | 256 / 256 / 400 | 64.06 / 64.06 / 100.08 MiB |
| 1.0 | U4 / U5a / U5 flushed | 128 / 512 / 512 | 400 / 400 / **512** | 240 / 400 | 400 / 400 / **512** | 128 / 128 / 240 | 100.08 / 100.08 / 128.11 MiB |

Surefire: `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/org.apache.hadoop.hbase.regionserver.TestChunkPoolTuneMaxCount.txt`).
Pool lines: `Allocating data MemStoreChunkPool with chunk size 256 KB, max count 64 / 128 / 256`, `data max count for
chunks increased from 64 to 128` / `128 to 256` / `256 to 512`, `decreased …`, `increased …` again
(`run1/unit/pool-lines.txt`). Analyzer: every band UA–UF PASS, `VERDICT: Confirmed - caps (B2g rows 1 and 6 with
control row 9)` (`run1/unit/analyze_unit.out`).

**Cluster tier** — `run1/cluster/<arm>/` (R = live `OnheapChunk` instances, T = live Total, both from measure-lib
`live-heap`; U = 251; A = 6). Every R and every TRACE count equals the model (`poolsim.cluster_arm`) exactly.

| P | N0 → N1 (RS log; = predicted) | R at B / LA / FA / T1 / LC / FC / T2 / T3 / LE / FE | pool-full TRACE lines A / C / E (maxCount named) | heap T_FA / T_FC / T_FE − T_B (residual) | Evidence |
|---|---|---|---|---|---|
| 0.0 | no data pool (`data poolSizePercentage is less than 0`); no max-count line at the 3 tunes | 3 / 254 / 3 / 3 / 254 / 3 / 3 / 3 / 254 / 3 | 0 / 0 / 0 | 0.5 / 0.9 / 1.3 MiB (≤ 1.3) | `P000/heap-*.json`, `P000/pool-stats-lines.txt` |
| 0.1 | 44 → 79, 79 → 44, 44 → 79 | 14 / 254 / **44** / 44 / 254 / **79** / **79** / 79 / 286 / 79 | 210 (44) / 175 (79) / **207** (79) | 60.7 / 131.2 / 131.5 MiB (≤ 1.5) | `P010/` |
| 0.25 | 110 → 198, 198 → 110, 110 → 198 | 14 / 254 / **110** / 110 / 254 / **198** / **198** / 198 / 339 / 198 | 144 (110) / 56 (198) / **141** (198) | 192.8 / 369.2 / 369.6 MiB (≤ 1.5) | `P025/` |
| 0.5 | 220 → 397, 397 → 220, 220 → 397 | 14 / 254 / **220** / 220 / 254 / **254** / 254 / 254 / 285 / **285** | 34 (220) / 0 / 0 | 412.8 / 481.2 / 543.6 MiB (≤ 1.5) | `P050/` |
| 1.0 (default) | 441 → 794, 794 → 441, 441 → 794 | 14 / 254 / 254 / 254 / 254 / 254 / 254 / 254 / 254 / 254 | 0 / 0 / 0 | 480.5 / 481.2 / 481.6 MiB (≤ 1.5) | `P100/` |

Every boot: `Starting, tuneOn=true`; one `Setting block cache heap size to … and memstore heap size to 1852283264 /
1029046272 / 1852283264` line per tune window, each preceded by `VERIF-TUNER target …` (`P*/pool-stats-lines.txt`);
4 TestTable flushes, dataSize 21,040,000 then 526,000,000 B × 3 (`P*/flush-lines.txt`); RS heap max 4,116,185,088 B
(`P*/rs-heap-mxbean.json`); no heap-occupancy alarm line; no 300-s stats line (boots ended before 300 s; recorded only);
leftovers clean after each stop (`P*/leftovers.json`). Analyzer: all bands C0–C5 PASS at all five P,
`VERDICT: Confirmed - caps (B3g rows 1 and 8 with control row 9)` (`run1/cluster/analyze_cluster.out`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. The knob reached the check (U0 maxCount 64/128/256, P = 0 no pool) and line 444 ran at every
   P > 0 (U2 and U5a maxCount 128/256/512; three `max count for chunks` lines per arm) [observed: `run1/unit/readings.txt`,
   `pool-lines.txt`]. Usage passed every cap: 400 chunks held at every load, P = 0 included [observed: loaded lines].
   Fixed settings are in the probe [observed: `harness/TestChunkPoolTuneMaxCount.java`]; baselines 0 chunks [observed:
   `ARM-BEGIN`].
2. **Readings** — nothing unusual; Total per kept chunk 262,4xx B (chunk + < 300 B of objects).
3. **Matched row** — B2g row 1, "U2 maxCount = 2 × U0 and U3 pool = mapped = min(400, 2 × U1 cap), scaling with P":
   U2 = 128/256/512, U3 pool = mapped = 128/256/400 = min(400, 512P) vs U1 64/128/256 [observed]; row 6 (secondary):
   U4 mapped unchanged (128/256/400) while pool drops to 32/64/128, U5 pool 32/64 < U3 128/256 for P ≤ 0.5 [observed];
   control row 9: P = 0 no pool, +6.6 KiB after putback [observed]. Disallow: 272/144/0 chunks of U3 came back with
   `isFromPool() == false` after `created` reached the raised maxCount [observed: `fromPool`, `held`].
4. **Excluded rows** — row 2 (no raise / U3 = U1): raised and doubled [observed]. Row 3 (U3 pool > U2 maxCount): equal
   or below [observed]. Row 4 (P = 0.25 and 0.5 equal): 128 vs 256 [observed]. Row 5 (decrease frees): mapped and
   Total unchanged at U4 [observed]. Row 7 (pool returns to U3 size): 32/64 [observed]. Row 8 (heap inconsistent):
   UF PASS, residual < 0.1 MiB [observed].
5. **Observed vs. inferred** — the counters and heap are observed; inferred only that live `OnheapChunk` objects after
   putback are the ones `chunkIdMap` holds [inferred: A2's retained-copy trace; chunks = mapped at every reading].
6. **Deviations and gaps** — none from the frozen design.
7. **Core question** — kept heap after a flush followed the cap the tuner set: line 444 doubled maxCount and the next
   load left twice as many pool chunks (part 3), proportional to P; the check stopped `created` at the raised value
   and every further chunk was made on demand and freed. A decrease does not free the chunks it trims (part 3).

**Conclusion (unit, one line):** B2g rows 1 and 6 (control row 9) — **confirmed**: Confirmed — caps.

**Cluster tier**

1. **Validity** — valid. N0 at start and the three tune lines equal the predicted values at every P > 0; P = 0 has
   no data pool and no max-count line [observed: `P*/pool-stats-lines.txt`]. The tuner ran each target once
   (`VERIF-TUNER`, `Setting … memstore heap size to` lines) [observed]. One memstore, no flush inside a round: 4 TestTable
   flushes, rounds 526,000,000 B [observed: `P*/flush-lines.txt`]. Usage passed every cap: 254 live chunks before each
   round's flush at every P [observed: `heap-L*.json`]. Held fixed: RS 4 GiB Parallel GC, MSLAB on, compacting NONE,
   flush size 4 GiB, compaction threshold 100 [observed: `P*/cluster-run.log`, `P*/conf/hbase-site.xml`].
2. **Readings** — nothing unusual; system stores held 3 chunks throughout (R_B = 3 at P = 0, 14 = 3 + 11 warm-up at
   P > 0), as A7 stated; no system-flush movement was seen (every count equals the model with A unused).
3. **Matched row** — B3g row 1, "R_A ≈ start cap, R_C ≈ raised cap, both scale with P": R_FA = 44 / 110 / 220 = N0 and
   R_FC = 79 / 198 = N1 at P = 0.1 / 0.25, 254 at 0.5 (raised cap 397 > demand 254: demand-bound) [observed:
   `heap-FA/FC.json`]; heap residuals ≤ 1.5 MiB against ΔR × 2 MiB [observed]; R_T1 = R_FA (the raise allocates
   nothing) [observed]. Disallow branch: 210/144/34 TRACE lines in round A naming N0, 175/56 in round C naming N1
   [observed: `rs.log.copy`]. Row 8 (secondary): R_T2 = R_FC (79/198/254: the decrease freed nothing), and in round E
   207/141 on-demand chunks vs 175/56 in round C, i.e. the queue stayed at N0 after the second raise [observed].
   Control row 9: P = 0 kept 3 chunks at every point [observed].
4. **Excluded rows** — row 2 (no increased line): present at every P > 0. Row 3 (R_C ≈ R_A): 79 vs 44, 198 vs 110,
   254 vs 220. Row 4 (R_C > raised cap + A): no. Row 5 (R_A same for 0.25 and 0.5): 110 vs 220. Row 6 (demand below
   cap / premature flush): R_L = 254, 4 flushes. Row 7 (R_D drops): R_T2 = R_FC [all observed].
5. **Observed vs. inferred** — inferred: (a) the chunks kept at P > 0 after a flush are pool chunks (in the queue or
   leaked) [inferred: R_F = created = N at binding P per the model; at P = 0 none are kept]; (b) the 3 chunks at every
   P are current chunks of system-store active segments [inferred: present at P = 0, where only active segments can
   hold chunks].
6. **Deviations and gaps** — none from the frozen design. No DEBUG stats line fell inside a boot (recorded only); the
   TRACE counts give the same information.
7. **Core question** — before the flush usage was the same at every P (254 chunks); what the RS kept afterwards was
   N0 before tuning and rose to N1 after the tuner ran line 444 (44 → 79, 110 → 198), or to the demand where N1
   exceeds it (0.5, 1.0), and it scaled with P (parts 1, 3). The check stopped at the current maxCount, and every
   further chunk was made on demand and freed (part 3). The key, through `maxCount`, caps the pool-held heap; line 444
   raises that cap, and a later decrease does not lower the heap already held.

**Conclusion (cluster, one line):** B3g rows 1 and 8 (control row 9) — **confirmed**: Confirmed — caps.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/pool-lines.txt` (max count 64/128/256 and the increase/decrease lines), `readings.txt` loaded lines (400); cluster `P*/pool-lines.txt` (N0 44/110/220/441, no-pool at 0), `P025/rs.log.copy.gz` tune lines (05:41:41 increased 110→198, 05:42:21 decreased, 05:42:26 increased), `P*/flush-lines.txt`, `P*/cluster-run.log` RS args. |
| 2. Readings | yes | `P0*/heap-B.json` 3 / 14 chunks; no alarm line in `pool-stats-lines.txt`. |
| 3. Matched row | yes | Re-read `P025/heap-FA.json` 110, `heap-FC.json` 198, `heap-T2.json` 198; `P050/heap-FC.json` 254, `heap-FE.json` 285; `P000/heap-FE.json` 3; `P100/heap-FE.json` 254; first P025 TRACE line `Reached maxCount= 110`; unit U3-flushed lines. |
| 4. Excluded rows | yes | Each refuting row checked against the same files. |
| 5. Observed vs. inferred | yes | (a) R_F = N at binding P and model `created` = N; (b) P000 = 3 at every point. |
| 6. Deviations and gaps | yes | `run1/chain.log`: steps in order, rc=0; analyzer sha256s unchanged since `run1/analysis-scripts-at-freeze.sha256`. |
| 7. Core question | yes | Steps run from the frozen bands to B2g/B3g rows 1 and 8 as audited. |

### 5.2 Run 2?

**No** — 2026-12-10. Every part of §5.1 holds on observed, exact readings; both tiers agree with each other and with
the frozen model at every reading; the result confirms the estimate (no refutation, no bypass to confirm).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested (B1):** on an on-heap RegionServer with MSLAB and the chunk pool enabled, a heap-tuner increase of the
memstore fraction runs `ChunkCreator.java:444` and raises the data pool's `maxCount` to `(int)(newMemstoreSize × 0.9P /
chunkSize)`; after a write load whose chunk demand exceeds the caps and a full flush, the pool-kept chunk memory goes
from `maxCount_old × chunkSize` to `maxCount_new × chunkSize` (or to the demand where that is lower), scaling with P;
a later decrease does not reduce kept chunk memory, and a re-increase does not grow the pool queue again.
"Confirmed" below means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g rows 1 and 6, control row 9: maxCount 64/128/256 → 128/256/512 at line 444; kept chunks after the next load 64/128/256 → 128/256/400 (+16.0 → 32.0, 32.0 → 64.1, 64.1 → 100.1 MiB) for P = 0.25/0.5/1.0; P = 0 kept 0; the decrease left 128/256/400 live; the pool stayed at 32/64 after the re-raise | caps | run 1 + self-check | 2026-12-10 |
| Cluster | Confirmed — B3g rows 1 and 8, control row 9: RS kept chunks after flush 44 → 79, 110 → 198, 220 → 254, 254 → 254, 3 → 3 for P = 0.1/0.25/0.5/1.0/0 across the raise (N0 → N1 = 44→79, 110→198, 220→397, 441→794), heap residual ≤ 1.5 MiB; 175/56 pool-full lines naming N1 after the raise; decrease freed nothing; round E 207/141 on-demand chunks (queue not regrown) | caps | run 1 + self-check | 2026-12-10 |

**Positive control:** not required (positive estimate); P = 0 (no pool, nothing kept) and the non-binding default
(kept = demand) bracket the binding values.

**Outcome class — one-line reason:** estimate positive and both tiers Confirmed — caps → **true positive**.

**Findings beyond the verdict (recorded only):** (1) the heap tuner's decrease path keeps the chunks it polls out of
the queue in `chunkIdMap`, so they stay live until RS restart (unit U4: mapped 128/256/400 unchanged while maxCount and
pool size drop; cluster R_T2 = R_FC); (2) `chunkCount` is never decremented, so after a decrease and a re-raise the
queue does not refill (unit U5 pool 32/64; cluster round E needed 207/141 on-demand chunks vs 175/56 in round C);
(3) a consequence the case did not state: when the re-raised cap is above `chunkCount`, `getChunk` creates new pool
chunks while the polled ones stay leaked, so the kept heap rises above the earlier peak demand (cluster P = 0.5:
254 → 285 chunks, +62 MiB, after one down/up tune cycle; unit P = 1.0: 400 → 512). Repeated tuner oscillation can
therefore ratchet the pool-held heap up to the highest maxCount (≤ 0.9 × the tuned-up global memstore at P = 1.0).
Upstream-bug candidate; it needs the non-default heap tuner (memstore and block-cache ranges set).

**Feedback filed:** the case file's section D text is in `case-amended.md` (to be copied by the coordinator);
amendments A1–A9 (2026-12-10) as listed in §1. No section of the claim is refuted.
