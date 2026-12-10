# hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.md) (queue order 70)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true negative — estimate negative, effect does not cap: unit Confirmed — does not cap (after the trim the pool queue equals k = 150/100/50/0 but all 200 chunks stay strongly reachable and the live heap moves ≤ 0.005 MiB; `clearChunkIds()` then frees exactly (200 − k) × 2 MiB; the put-back path of the same decrease frees its 50 chunks); cluster Confirmed — does not cap (RegionServer logged `decreased from 409 to 307/204/102`, the next stats line shows pool size 307/204/102, yet live `OnheapChunk` stayed 409/407/409 and the live heap moved +0.28/−3.41/+0.16 MiB; arm C with maxsize 0.25 holds 102 chunks and 614 MiB less). strict = lenient
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `f5ebc8048` (the case file was last changed in `171a84d3d`), sha256 `663c4e95115897fd2c40b8f2cc691c2fc21f05ae6d4fd3345348aac435de6b62`. After the audit's amendments A1–A9 (all 2026-12-10, before any reading of run 1): **frozen sha256 `1630ab19a6229cb240aa1ce28ad61f4a0bb1899fea0537d94f88ccc15de32e0f`** ([`run1/case-amended.FROZEN.md`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 01:08:14 EST (node0; 23:08:14 MST on 2026-12-09 on pc82; daemon and surefire logs are UTC, 06:08:14), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous/`](../harness/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous/): `TestChunkPoolTuneRelease.java` (unit probe), `unit-run.sh`; `cluster-run.sh`, `tuner/o70/StepDownTuner.java` (the case's tuner plug-in, as filed), `flush.rb`; `chain.sh` (runs the steps in order on the node), `push.sh`; `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.xz`; `amend.py` (inserts A1–A9), `freeze.sh`; `collect.sh` (copies run-1 files to node0, written during run 1, judges nothing); `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): one `ChunkCreator` per arm (2 MiB chunks, G = 400 MiB, `poolSizePercentage` 1.0 = the key's default, initial count 1.0 → 200 pooled chunks), the data pool's `onHeapMemoryTune` called with M = 400/300/200/100/0 MiB (newMaxCount k = 200/150/100/50/0), after a discarded warm-up arm; the `clearChunkIds()` control; an in-use arm (50 chunks drawn, M = 100 MiB, put back). Cluster (B3): pseudo-distributed (ZooKeeper, master, RegionServer JVMs; RS `-Xms2g -Xmx2g`, G1 32 MiB regions), `hbase.hregion.memstore.chunkpool.maxsize` 1.0 (default) and 0.25, initial size 1.0; the case's `StepDownTuner` lowers the global memstore fraction from 0.4 to 0.30/0.20/0.10 online (arms T30/T20/T10); arm A no tune; arm C maxsize 0.25, no tune (positive control); PE 300,000 × 1 KB random writes + flush before and after the tune. |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: RegionServer heap held by pooled 2 MiB `OnheapChunk` buffers; the check's operand is the pool queue length. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | The check's limit `newMaxCount` is varied through the tuned memstore size: unit k = 200/150/100/50/0, cluster k ≈ 307/204/102 plus no tune; the key itself at its default 1.0, and 0.25 in arm C (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A7) | As filed: `MemoryMXBean` used after `System.gc()` (TLAB error ±10 MiB, orders 16/26) and `GC.heap_info`; amended to TLAB-free live histograms (exact live `OnheapChunk` count + Total) at both tiers, plus weak-reference reachability at the unit tier. |
| A. Core question | usage driven to the limit and past it | Met | The pool is full (200 / 409 chunks) before every decrease, so the queue exceeds every lowered limit; M = 0 trims everything. |
| A. Core question | positive control (negative estimate) | Met | Unit: the in-use arm (the same decrease releases chunks on the put-back path, `ChunkCreator.java:391-397`) and the `clearChunkIds()` control; cluster: arm C (maxsize 0.25 binds at start: 102 chunks, ~614 MiB less heap) — the order-66 cap. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | "≈ 0", "± 30 MiB", "±10 chunks / ±50 MiB" became frozen bands with instrument resolutions and a traced allowance (A = 10 system-table chunks). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A4, A9) | Rows for flat, follows, partial, no tune line, control flat exist; A4/A9 add missing/NA rows and a literal mapping. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Operand: `poolSize = k` (unit) and the `data stats` pool size ≤ k after the RS's `decreased from M0 to k` line (cluster, C7); memory: live chunks unchanged. |
| B. Logic | alternative explanations and their controls | Met | No-tune arms (M400, A), `clearChunkIds()` (map is the only root), in-use arm, arm C, a second load + flush (S2), block cache unchanged by the tuner. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | As filed: `mvn install` into the shared `~/.m2`, a source build of the cluster, `-DargLine` (replaces the module's argLine), `start-hbase.sh` in pseudo-distributed mode (ssh to localhost fails here), G1 in `HBASE_REGIONSERVER_OPTS` only (with `HBASE_OPTS` unset `bin/hbase` adds CMS). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A6) | "within 10 s", "wait 30 s", "60 s after the trigger" kept but made completion conditions (shell returns, `decreased` line, next `data stats` line); reading points S0/S1/S2 exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Probe and scripts written as step-1 work; pc82 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 400 MiB under `-Xmx2200m`. Cluster: 409 × 2 MiB = 818 MiB pooled in a 2 GiB RS; PE 300,000 × 1 KB (~315 MB, ~150 chunks) < global memstore 819 MiB; ~11 min per boot; < 1 GB data. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ChunkCreator.java:73, 237-268, 290-306, 337-343, 360-399, 430-461, 468-497, 594-622`, `HeapMemoryManager.java:59-63, 159-191, 280-316, 319-420`, `HRegionServer.java:1804-1824, 2357-2359` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Per-case copy, `mvn -pl hbase-server test`, no install, no `-DargLine` (module default, Parallel GC) | A1 (2026-12-10) | shared `~/.m2`; order 43 |
| R2 | Probe: fixed order + warm-up arm, no Mockito (pool by reflection, null heap manager), TLAB-free in-process live histogram, weak refs after it, no asserts, traced retained copies, executors shut down | A2 | orders 2, 7, 16, 26; Hadoop batch lesson |
| R3 | Unit bands U0–U5, I1 with resolutions | A3 | orders 26/28/30 |
| R4 | Unit verdict mapping incl. missing/NA | A4 | every outcome needs a row |
| R5 | Node distribution copy; `hbase-daemon.sh` per daemon; `HBASE_OPTS` set explicitly to G1; non-default ports; tuner compiled against the internal classpath; stop with `master stop --shutDownCluster` | A5 | environment.md §4; lessons 46, 66 |
| R6 | Exact sequence with completion conditions; discarded warm-up histogram | A6 | orders 5–7 |
| R7 | measure-lib `live-heap` with the `OnheapChunk` count; M0/k from the RS log, not from a heap max; retained-copy trace and allowance A = 10 | A7 | order 66 lesson; Hadoop batch lesson |
| R8 | Cluster bands C1–C9; side observations recorded only | A8 | orders 26/28/30 |
| R9 | Cluster verdict mapping incl. missing/NA | A9 | every outcome needs a row |
| R10 | (stage 3) B2a/B3a portability: `-am install`, `-DargLine`, `start-hbase.sh` in pseudo-distributed mode, G1 only in `HBASE_REGIONSERVER_OPTS`, Mockito mock of the heap manager | left for stage 3 (section D) | runbook portability |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-10); sha256 from `run1/analysis-scripts-at-freeze.sha256`. Known-answer
inputs: `harness/known-answer.tar.xz` (built by `known_answer.py` from the real instcheck outputs), results
`run1/known-answer-results.txt` (**16/16 MATCH**).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `78fd9f6394523ff2c901c2cdbc34db0043a630f32bc2fdf57b9114201559794d` | `u-pass` → Confirmed / Confirmed; `u-refute` (trimmed chunks freed at S1) → Refuted / Refuted; `u-missing` (M200 S1 line dropped) → Not confirmed / Not confirmed; `u-na` (alive=NA) → Not / Not; `u-control` (CTL alive 200 at M300) → Not / Not; `u-inuse` (aliveInUse 50) → Not / Not; `u-partial` (alive 120 at M000) → Not / Not; `u-malformed` (truncated line) → Not / Not | `run1/prefreeze/unit/readings.txt` (all arms): every field checked by hand against the probe source; per chunk 2,097,415 B; analyzer Confirmed (`run1/prefreeze/unit/analyze_unit.out`) |
| `analyze_cluster.py` | `58ba3e425b3404b0f19c229f63729807a65308b1172616505348bfad7b5dd00c` | `c-pass` → Confirmed / Confirmed; `c-refute` (R_S1 = k + 2 in all T arms, heap drop) → Refuted / Refuted; `c-partial` (R_S1 250 at T10) → Not / Not; `c-control-fail` (C holds 409) → Not / Not; `c-no-tune-line` (T20) → Not / Not; `c-stats-not-trimmed` (pool size 400 > k) → Not / Not; `c-malformed` (garbled heap JSON) → Not / Not; `c-missing-arm` → Not / Not | `run1/prefreeze/cluster/T10` (a full T10 boot): C1–C7 PASS by hand against `rs.log.copy`, `heap-S*.json`, `marks.txt`, `rs-vmflags.txt` (MaxHeapSize = InitialHeapSize = 2,147,483,648, G1, 32 MiB regions); the analyzer on the single arm reports the other arms missing (expected) |
| `known_answer.py` | `e0a3d085e86da07303f6321988b4520fb624e6a61f8c74eecdb20d18d42adf7b` | builds the inputs above; 16/16 MATCH | — |
| `TestChunkPoolTuneRelease.java` (probe) | `71826ae1099ed053ac7a9f85183e6737f641ffd635cc4ff7cf63de68399e0f07` | — | unit instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `flush.rb`, `StepDownTuner.java`, `amend.py`, `push.sh` | see `run1/analysis-scripts-at-freeze.sha256` | — | used unchanged by both instchecks and run 1 |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `live-heap` (classes; ±0 for counts, Total exact for live objects), `direct` (attach warm-up), `jmx` (heap), `wait-log`, `wait-port`, `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-10 (node0 EST 00:48 audit start, 01:08:14 freeze, run 1 01:08:19 – 02:05:25; node MST two hours earlier; daemon/surefire logs UTC 06:08–07:05) | not done |
| Node (CloudLab name and type) | `pc82` (`node1` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o70` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (`-Dhadoop.profile=3.0`, online) | |
| Local source copy | `copy-source.sh` copy of the repository's `systems/hbase/source/` (rel/2.6.7) at repository HEAD `f5ebc8048`, in the run folder `src/` (probe added; nothing installed; deleted after the run) | |
| Case-file commit / harness commit | `171a84d3d` (case file as filed) / harness not committed (filed by the coordinator) | |
| Storage for node data | `/mydata` (local disk); cluster distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-08 on pc82) + `lib/o70-stepdown-tuner.jar` | |
| Full logs (path, outside the repo) | `pc82:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2-run1/` (`unit/`, `cluster/{instcheck,main}/<arm>/` with `logs/`, `chain/`) | |

JVMs: unit surefire JVM `-Xmx2200m -Xms1000m` (module default, Parallel GC; printed by the probe, max heap
2,051,014,656 B). Cluster: RegionServer `-Xms2g -Xmx2g -XX:+UseG1GC -XX:G1HeapRegionSize=32m` (`jcmd VM.flags`:
MaxHeapSize = InitialHeapSize = 2,147,483,648, `run1/cluster/<arm>/rs-vmflags.txt`), master `-Xms1536m -Xmx1536m`,
ZooKeeper `-Xmx1g`, all G1; the RS logged `globalMemStoreLimit=819.2 M` at every boot.

## 3. Runbook defects

None during run 1. The as-filed runbook problems (`-am install` / source build into the shared `~/.m2`, `-DargLine`,
`start-hbase.sh` in pseudo-distributed mode, G1 only in `HBASE_REGIONSERVER_OPTS`, a Mockito mock of the heap manager)
were found in the audit and fixed before the freeze (A1, A2, A5). The pre-freeze instchecks (one unit run, one full T10
boot) ran the frozen scripts unchanged.

## 4. Run 1

**Scope:** both tiers, all values. Unit: 2026-12-10 01:08:19–01:08:49 EST (one surefire JVM, 5.6 s). Cluster:
01:08:49–02:05:25 EST (node 23:08–00:05 MST; logs UTC 06:08–07:05), arms A, T30, T20, T10, C one after the other
(`chain.sh`, ~11.3 min each). **Command log:**
`hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous/run1/chain.log`,
`run1/unit/unit-run-run.log`, `run1/cluster/<arm>/cluster-run.log`. Analyzer outputs (frozen scripts):
`run1/unit/analyze_unit.out`, `run1/cluster/analyze_cluster.out` (the RS log copies are gzipped in `run1/`; gunzip
them before re-running it).

### 4.1 Readings

**Unit tier** — `run1/unit/readings.txt` (n = 200 pooled 2 MiB chunks; deltas to each arm's baseline, taken before its
`ChunkCreator`).

| M (k) | S0: alive / chunks / Total Δ | S1: maxCount, poolSize | S1: mapped, trimmedButMapped | S1: alive / chunks | S1 − S0 Total | CTL: alive / chunks, CTL − S1 Total | Bands |
|---|---|---|---|---|---|---|---|
| 400 (200) | 200 / 200 / 400.05 MiB | 200, 200 | 200, 0 | 200 / 200 | 0.000 MiB | 200 / 200, −0.007 MiB | U0–U5 PASS |
| 300 (150) | 200 / 200 / 400.05 | **150, 150** | 200, **50** | **200 / 200** | −0.001 | 150 / 150, **−100.01** | PASS |
| 200 (100) | 200 / 200 / 400.05 | **100, 100** | 200, **100** | **200 / 200** | −0.001 | 100 / 100, **−200.02** | PASS |
| 100 (50) | 200 / 200 / 400.05 | **50, 50** | 200, **150** | **200 / 200** | −0.003 | 50 / 50, **−300.03** | PASS |
| 0 (0) | 200 / 200 / 400.05 | **0, 0** | 200, **200** | **200 / 200** | −0.005 | 0 / 0, **−400.03** | PASS |
| INUSE (50) | — | poolAfterTune 50, poolAfterPutback 50 | mapped 150 | aliveInUse **0**, aliveTrimmed **100**, aliveKept 50; chunks 150 | Total Δ 300.04 MiB | — | I1 PASS |

Surefire: `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` (`run1/unit/org.apache.hadoop.hbase.regionserver.TestChunkPoolTuneRelease.txt`).
The probe's own log shows `Allocating data MemStoreChunkPool ... max count 200, initial count 200` per arm and `data max
count for chunks decreased from 200 to 150/100/50/0` (`run1/unit/pool-lines.txt`). Analyzer: 31/31 band checks PASS,
`VERDICT: Confirmed - does not cap` (`run1/unit/analyze_unit.out`).

**Cluster tier** — `run1/cluster/<arm>/` (R = live `OnheapChunk` instances, T = live-heap Total, Q = live
`LinkedBlockingQueue$Node` (recorded only), all from measure-lib `live-heap`; M0 and k from the RS log; A = 10).

| Arm (maxsize, tune) | Observable | Reading | Band | Evidence |
|---|---|---|---|---|
| all | pool line; index pool; tuner | `max count 409, initial count 409` (C: `102, 102`); `index poolSizePercentage is less than 0`; `Starting, tuneOn=true`; `globalMemStoreLimit=819.2 M` | C1 PASS (5 arms) | `<arm>/pool-lines.txt` |
| all | pre-trigger stats line (recorded) | pool size 406, created 409 (C: 99, 102) → c = 3 system-table chunks | — | `<arm>/pool-stats-lines.txt` |
| A (1.0, none) | R_S0 / R_S1 / R_S2; T_S1 − T_S0 | 409 / 409 / 409; +0.28 MiB; no `max count for chunks` line | C2, C8 PASS | `A/heap-S*.json` |
| T30 (1.0, 0.30) | tune lines | `Setting ... memstore heap size to 644245120` → `decreased from 409 to 307` (k from Y = 307), after the trigger | C2 PASS | `T30/rs.log.copy.gz`, `marks.txt` |
| T30 | R_S0 / R_S1 / R_S2 | 409 / **409** / 406 | C3, C4, C5 PASS | `T30/heap-S*.json` |
| T30 | T_S1 − T_S0; Q_S0 → Q_S1 (recorded) | **+0.28 MiB**; 457 → 358 (−99 = 406 − 307 queue nodes) | C6 PASS | `T30/heap-S*.json` |
| T30 | stats after the decrease | pool size **307**, created 409 | C7 PASS | `T30/pool-stats-lines.txt` |
| T20 (1.0, 0.20) | tune lines | memstore heap size 429496736 → `decreased from 409 to 204` | C2 PASS | `T20/rs.log.copy.gz` |
| T20 | R_S0 / R_S1 / R_S2; T_S1 − T_S0; Q | 409 / **407** / 406; **−3.41 MiB**; 457 → 255 (−202) | C3–C6 PASS | `T20/heap-S*.json` |
| T20 | stats after the decrease | pool size **204**, created 409 | C7 PASS | `T20/pool-stats-lines.txt` |
| T10 (1.0, 0.10) | tune lines | memstore heap size 214748368 → `decreased from 409 to 102` | C2 PASS | `T10/rs.log.copy.gz` |
| T10 | R_S0 / R_S1 / R_S2; T_S1 − T_S0; Q | 409 / **409** / 406; **+0.16 MiB**; 457 → 153 (−304) | C3–C6 PASS | `T10/heap-S*.json` |
| T10 | stats after the decrease | pool size **102**, created 409 | C7 PASS | `T10/pool-stats-lines.txt` |
| C (0.25, none) | R_S0 / R_S1 / R_S2; T_S1 | 102 / 102 / 102; 228.1 MiB vs A 842.2 MiB → **614.1 MiB less** (band ≥ 491.2) | C2, C9 PASS | `C/heap-S*.json`, `A/heap-S1.json` |
| all | loads, flushes, stop | PE 300,000 rows 11.3–13.6 s, rc 0; shell flush rc 0; 10 `Finished flush` lines per boot (T10: 13, 3 with `compaction requested=true`, forced by its 204 MiB limit during load 2); `master stop --shutDownCluster` rc 0; leftovers clean | (recorded) | `<arm>/cluster-run.log`, `flush-lines.txt`, `leftovers.json` |

Frozen analyzer: every band of every arm PASS, `VERDICT: Confirmed - does not cap` (`run1/cluster/analyze_cluster.out`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. The pool was full before every decrease: 200 chunks created, queued, mapped and alive, Total
   +400.05 MiB [observed: `run1/unit/readings.txt` S0 lines]; the decrease reached the check: `maxCount` and `poolSize`
   = k and the server's own `decreased from 200 to k` log line [observed: S1 lines, `pool-lines.txt`]. Held fixed by the
   probe: 2 MiB chunks, G 400 MiB, p 1.0, initial 1.0, index 0, a fresh creator per arm [observed:
   `harness/TestChunkPoolTuneRelease.java`].
2. **Readings** — nothing unusual; the five arms' S0 lines are identical to the byte in Total delta (419,482,352–
   419,483,112 B), and run 1 repeats the pre-freeze instcheck to within 1 KB.
3. **Matched row** — B2g row 1, "`poolSize == newMaxCount` in every case and `alive1 == 200` / `mapped == 200` for M <
   400: operand follows the knob but the memory does not": poolSize = 150/100/50/0, alive = 200, mapped = 200,
   trimmedButMapped = 50/100/150/200, live heap unchanged to ≤ 0.005 MiB [observed]; with row 3 (positive control
   moved): in the INUSE arm the same decrease freed the 50 put-back chunks (aliveInUse 0) and not the 100 trimmed
   ones (aliveTrimmed 100) [observed]; the `clearChunkIds()` control freed exactly the trimmed chunks, Total −100.01/
   −200.02/−300.03/−400.03 MiB [observed], so `chunkIdMap` is the only remaining root.
4. **Excluded rows** — row 2 (alive ≈ newMaxCount, heap −(200 − k)·2 MiB): alive 200, heap 0 [observed]. Row 4
   (aliveInUse 50): 0. Row 5 (aliveCtl does not drop): it dropped to k. Row 6 (poolSize ≠ newMaxCount): equal.
5. **Observed vs. inferred** — all readings are observed; the one inference is that the chunks alive after S1 are held
   by `chunkIdMap` [inferred: they drop exactly when only the map is cleared, and the probe holds only weak references].
6. **Deviations and gaps** — none from the frozen design. The observer is the pool object reached by reflection, not
   through `HeapMemoryManager` (A2); the cluster tier covers that path.
7. **Core question** — the check's operand (the queue) followed the lowered limit exactly, but the heap held by pooled
   chunks did not move at all: 200 chunks (400 MiB) stayed strongly reachable at every k, while the same decrease
   released in-use chunks on the put-back path. The decrease does not cap the retained pool memory.

**Conclusion (unit, one line):** B2g row 1 with control row 3 — **confirmed**: Confirmed — does not cap.

**Cluster tier**

1. **Validity** — valid. Every boot built the data pool with M0 = 409 (C: 102) chunks pre-allocated, index pool off,
   tuner on [observed: `<arm>/pool-lines.txt`]; in T30/T20/T10 the `HeapMemoryManager` applied the step-down and the pool
   logged `decreased from 409 to 307/204/102`, matching the logged memstore size [observed: `rs.log.copy.gz`]; the queue
   before the decrease held 406 chunks (> every k) [observed: pre stats line]. Held fixed: same conf apart from the
   knob, one RS JVM `-Xms2g -Xmx2g` G1 per boot, same PE loads [observed: `<arm>/conf/hbase-site.xml`,
   `rs-vmflags.txt`, `cluster-run.log`].
2. **Readings** — T20's S1 count is 407, not 409: two of the three system-table chunks in use at the trim came back
   while the queue was at maxCount and were removed (the put-back branch, A7) [inferred: −2 chunks with −3.41 MiB ≈ 2 ×
   2 MiB − background]; at S2 all T arms read 406 = M0 − c for the same reason. Arm A's post stats line shows 409 queued
   (the three system chunks returned without a decrease).
3. **Matched row** — B3g row 1, "T runs: log shows `decreased from 409 to k`, live OnheapChunk at S1 and S2 ≈ 409, heap
   after GC ≈ run A; run C ≈ 102 chunks and ≈ 614 MiB less heap": R_S1 = 409/407/409, R_S2 = 406, T_S1 842.2/838.6/
   842.2 MiB vs A 842.2 MiB, C 102 chunks and 614.1 MiB less [observed: `heap-S*.json`]. Disallow evidence: the stats line
   after the decrease shows the queue at 307/204/102 = k with created 409 [observed: `pool-stats-lines.txt`], and the
   live queue nodes fell by 99/202/304 = 406 − k [observed: `LinkedBlockingQueue$Node` in `heap-S*.json`, recorded only].
4. **Excluded rows** — row 2 (live ≈ k + c and heap drop ≈ (409 − c − k) × 2 MiB = 198/404/608 MiB): R_S1 ≥ 407 and
   ΔT ≥ −3.41 MiB. Row 3 (partial drop): ≤ 2 chunks. Row 4 (no `decreased` line): present in every T arm. Row 5 (C not
   below A): 614 MiB below. Row 6 (A unstable): 409/409/409.
5. **Observed vs. inferred** — inferred: (a) the chunks retained after the trim are held by `chunkIdMap` [inferred from
   the unit tier's `clearChunkIds()` control and the source (`ChunkCreator.java:267, :454-456`); no heap dump taken];
   (b) c = 3 chunks are system-table active segments [inferred: pre stats pool size 406 with created 409 in every arm,
   and the same 3 in arm A].
6. **Deviations and gaps** — none from the frozen design. The optional heap dump was not taken (A6).
7. **Core question** — usage did not follow the lowered limit: after the online decrease the queue was trimmed to k
   (307/204/102) but the RegionServer still held 407–409 live chunks (≈ 818 MiB) and the same live heap as without a
   tune, through a further load and flush (S2 406); the positive control (maxsize 0.25 at start) holds 102 chunks and
   614 MiB less, so the instruments resolve the difference. The decrease does not cap the heap pinned by pooled chunks.

**Conclusion (cluster, one line):** B3g row 1 — **confirmed**: Confirmed — does not cap.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/readings.txt` (S0 lines 200/200/200/200/200, Total 419,482,352–419,483,112 B) and `pool-lines.txt` (decreased lines); cluster `<arm>/pool-lines.txt` (409/409/409/409/102, tuneOn=true), `T*/pool-stats-lines.txt` (Setting/decreased lines), `rs-vmflags.txt` (2 GiB, G1, 32 MiB regions), `conf/hbase-site.xml` (only maxsize and stepdown differ). |
| 2. Readings | yes | `T20/heap-S1.json` 407 chunks, 879,291,456 B vs S0 882,867,464 B; `T*/heap-S2.json` 406. |
| 3. Matched row | yes | `T30/T20/T10/heap-S1.json` 409/407/409; `C/heap-S1.json` 239,202,456 B vs `A/heap-S1.json` 883,153,600 B; stats lines 307/204/102 with created 409; unit S1/CTL lines; INUSE line. |
| 4. Excluded rows | yes | No arm or unit arm shows a release on the trim path; control arms moved as predicted. |
| 5. Observed vs. inferred | yes | (a) unit CTL lines drop by exactly (200 − k) × 2 MiB when only the map is cleared; (b) pre stats lines 406/409 in all four 1.0 arms. |
| 6. Deviations and gaps | yes | `run1/chain.log`: steps in order, rc 0; frozen scripts unchanged (`sha256sum -c run1/analysis-scripts-at-freeze.sha256`: 11/11 OK). `harness/collect.sh` (copies run-1 files to node0) was written during run 1, reads nothing and judges nothing. |
| 7. Core question | yes | Both tiers: operand followed the limit, retained memory did not; positive controls moved. |

### 5.2 Run 2?

**No** — 2026-12-10. Every part holds on observed readings with exact counts, both tiers agree, the estimate is
confirmed (no refutation, no bypass), and phase 1 is frozen (no stage 4-R).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** true negative (strict = lenient).

**Claim tested (B1):** when `HeapMemoryManager` lowers the global memstore size, `MemStoreChunkPool.onHeapMemoryTune`
cuts the pool queue to `newMaxCount`, but the heap occupied by the trimmed chunks is not released: the live chunk
buffers and the retained heap stay at their pre-tune values instead of dropping by `(queue − newMaxCount) × chunkSize`.
"Confirmed" below means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1 with row 3: queue = k = 150/100/50/0 after the decrease, all 200 chunks still alive and mapped, live heap Δ ≤ 0.005 MiB; `clearChunkIds()` frees exactly (200 − k) × 2 MiB; the put-back path of the same decrease frees its 50 chunks | does not cap | run 1 + self-check | 2026-12-10 |
| Cluster | Confirmed — B3g row 1: RS logged `decreased from 409 to 307/204/102`, stats pool size 307/204/102, live chunks 409/407/409 at S1 and 406 after another load + flush, live heap Δ +0.28/−3.41/+0.16 MiB, as arm A (409, +0.28 MiB); arm C (maxsize 0.25) 102 chunks, 614.1 MiB less | does not cap | run 1 + self-check | 2026-12-10 |

**Positive control:** unit — the in-use arm (same decrease: 50 put-back chunks freed, 0 alive) and `clearChunkIds()`
(frees 100/200/300/400 MiB); cluster — arm C, where `hbase.hregion.memstore.chunkpool.maxsize` = 0.25 binds at start
(the order-66 cap): 102 live chunks and 614.1 MiB less live heap than arm A under the same loads.

**Outcome class — one-line reason:** estimate negative; both tiers Confirmed — does not cap → **true negative**
(no owner call; strict = lenient).

**Owner calls:** none.

**Findings beyond the verdict (recorded only):** (1) An online decrease of the memstore by the heap tuner leaves the
trimmed MSLAB pool chunks strongly referenced from `ChunkCreator.chunkIdMap` for the life of the process: a 2 GiB
RegionServer stepped down to a 204 MiB memstore (pool limit 102 chunks) kept 409 chunks ≈ 818 MiB pinned, the heap
the tuner meant to give back; `chunkCount` also stays at 409, so the pool never re-creates chunks — an upstream bug
candidate (a `removeChunk` per polled chunk, as the put-back path does, would fix it; cf. HBASE-22929). (2) The
put-back path of the same decrease does bind: chunks in use at tune time are dropped when they come back (unit 50/50;
cluster 2–3 system chunks). (3) With G1 and `-Xms = -Xmx` the RS logged `globalMemStoreLimit=819.2 M` and max count 409
at all five boots (contrast order 66, Parallel GC: 762.6–785.8 MiB).

**Feedback filed:** the case file's section D text is in `case-amended.md` (to be copied by the coordinator); amendments
A1–A9 (2026-12-10) as listed in §1. No section of the claim is refuted.

## Strict / lenient (owner rule 2026-12-09, not ruled individually)

- **Strict** (literal result of the frozen design): true negative
- **Lenient** (with the correction the owner call proposes): true negative (no owner call)
- **Design changed after readings:** no
