# hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous — stage-4 results  <!-- file: results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md -->

> **Case:** [`hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md) (queue order 71)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true positive (lenient; strict: weak true positive) — estimate positive, effect caps: unit Confirmed — caps (every pushed active segment S = (⌊T/c⌋+1)·c exactly, F = ⌊N/n⌋, for T = 2,097,148 / 1,342,177 / 6,710,886 / 13,421,772 B; 8 concurrent writers stay in (T, T + c]; WAL replay turns the check off and the segment grows to 52,800,000 B); cluster readings match every cap band on a real standalone RegionServer (logged T 2.00/1.28/6.40/12.80 MB, F 25/39/7/3, every flattened cellSize = n·c, store total 52,800,000 B for every T, replay 0 in-memory flushes), but the positive-control table `t_pc` split near the end of its load (initialSize 2 × 16 MiB), so the frozen analyzer found no /jmx reading for its listed region and the frozen cluster verdict is Not confirmed (owner call 1)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `997d2a5dc` at the start of this session (the case file was last changed in `3c7f88964`), sha256 `19ba489b859e7c402c7660fa8f2d82a1465a7b07385faa8bff995e46c60b0039`. After the audit's amendments A1–A9 (all 2026-12-10, before any reading of run 1): **frozen sha256 `07df1df3ff4c603c6ba2af6602a7fce4cb2e9b7fdf0a83b4c36c4ef54a475ce3`** ([`run1/case-amended.FROZEN.md`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 01:17:53 EST (node0; 23:17:54 MST on pc99 on 2026-12-09; 06:17:54 UTC, the time zone of the daemon and surefire logs), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/`](../harness/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/): `TestInMemoryFlushThresholdProbe.java` (the B2a probe with A1, A3, A4 marked), `unit-run.sh`; `cluster-run.sh`, `load.rb` (B3a as filed + a timing line), `regions.rb`; `chain.sh` (runs the steps one after the other on the node), `push.sh`; `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.xz`; `amend.py` (inserts A1–A9), `freeze.sh`; `measure-lib.version`; `lenient_c6.py` (written **after** run 1's readings, for owner call 1 only). Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): `hbase.memstore.inmemoryflush.threshold.factor` unset (default, chunk-size branch), 0.01, 0.05, 0.10 on the store conf of an `HRegion` with a `CompactingMemStore` subclass (BASIC), N = 50,000 cells of c = 1,056 B, single writer; plus 8 concurrent writers and WAL replay on, both at 0.01. Cluster (B3): one standalone boot (4 GiB heap, CMS), tables `t_none` (NONE), `t_def` (factor unset), `t_f001`, `t_f005`, `t_f010` (factor per CF `CONFIGURATION`), `t_pc` (factor unset, `MEMSTORE_FLUSHSIZE` 16 MiB), 50,000 puts each through one BufferedMutator; then the optional WAL-replay step on a new `t_f001` (kill -9, restart). |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the data size (sum of serialized cell bytes, copied into heap MSLAB chunks) of one store's active mutable segment; bytes of heap. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b/B3b: factor unset (default, chunk-size branch), 0.01, 0.05, 0.10 — both code branches, T over one order of magnitude; plus the replay and `t_none` / `t_pc` contrasts. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly | B2d/B3d: the observables are HBase's own segment accounting (data size, heap size) and log prints of it; the real retained heap of one active segment is not measured (the optional MAT heap dump, B3e step 5, is not run: no MAT on the nodes, A8). The gap is named; the compared quantity is itself a byte count of cell data held in heap chunks, and B2's heap-per-cell band (U4) ties segment heap accounting to T. |
| A. Core question | usage driven to the limit and past it | Met | B2c/B3c: N·c = 52.8 MB is 4–39× each T, so every T is crossed 3–39 times. |
| B. Logic | each step says what it establishes | Met | B1, B2g/B3g, B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f/B3f exact S, F and max-active per factor; A9 (B5) turns them into bands. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met after A9 | B2g/B3g cover over-cap, flat-across-values, store-capped, no compaction, instrument, positive control, replay; A9 adds the mapping order and the Partial row (a non-cap band fails). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | S = (⌊T/c⌋+1)·c moving with T, plus the disallow branch's direct effect (a pushed segment at exactly one cell over T; F in-memory flushes; TRACE line from `flushInMemory`). |
| B. Logic | alternative explanations and their controls | Met | B2h/B3h: replay (check off → segment unbounded), four factors incl. the chunk-size branch (follows T, not the 2 MiB chunk), `t_none` (log lines only from the compacting path), `t_pc` (a known cap moves the store total; T independent of flush size). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A2, A5, A6, A8 | Build/run commands adjusted to the node (A2, A5), metric refresh timing (A6), optional steps made explicit (A8). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A6, A9 | /jmx timing (A6), log windows (A6), bands (A9). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met after A4 | Probe failed to open a region on the local FS WAL in the pre-freeze instcheck (A4 fix). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Partly → Met after A7 | Reaches every T; `t_pc`'s "≥ 3 disk flushes" not guaranteed by the arithmetic (A7: ≥ 2). |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Partly → Met after A1 | CompactingMemStore.java:59-61, 133-150, 308-318, 424-449, 458-492, 540-545; AbstractMemStore.java:138-153; Segment.java:174-176, 300-330, 418-427; CompactionPipeline.java:210-250; HRegion.java:1031-1046, 5225-5226; RegionServicesForStores.java:96-115; MetricsRegionWrapperImpl.java:45, 80, 295-296 — all as cited, except the replay-off+1 prediction (A1). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | B2f/B2a: after replay, the extra cell gives F = 1 with **S = N·c = 52,800,000** and active = c (not S = 52,801,056): the post-replay writer's check at CompactingMemStore.java:430 fails, line 444 pushes the over-T segment, the writer retries on the new active (AbstractMemStore.java:138-153) | applied 2026-12-10, before any reading | source-reading error; an assertion as filed would fail on correct behaviour |
| A2 | B2a/B2e: copy with `copy-source.sh`, no `mvn install`, the node's `~/.m2`; exact surefire command; N from `-Dprobe.n` (default 50,000) | applied | runbook on these nodes (brief rules) |
| A3 | B2d: probe also asserts T and max active, prints `Sdist`, heap per cell min/max | applied | the B2f columns become direct readings |
| A4 | B2a: probe sets `hbase.unsafe.stream.capability.enforce=false` | applied (defect found in the pre-freeze instcheck: all 3 tests failed with `StreamLacksCapabilityException: hflush`, [`run1/prefreeze/unit-1-A4defect/`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/prefreeze/unit-1-A4defect/)) | the region's WAL is on the local FS; B3a already sets it for the cluster |
| A5 | B3a: use the node's prebuilt distribution (same tag and profile), env vars instead of editing `hbase-env.sh`, `regions.rb` | applied | no rebuild needed; environment.md §4 |
| A6 | B3d/B3e: read `memStoreSize` ≥ 65 s after the load (45 s wrapper period + 10 s /jmx cache); define the log windows | applied | as filed the /jmx read 10 s after the load would show a stale value |
| A7 | B3f `t_pc`: ≥ 2 disk flushes (not 3); flattened-S allowance for snapshot-pushed segments | applied | arithmetic: 52.8 MB data ≈ 54–60 MB heap over 16 MiB + in-flight per cycle |
| A8 | B3e.4/5: replay step run, "+100 cells" recorded only; heap-dump step not run | applied | no MAT on the nodes; optional step |
| A9 | B5: frozen bands U0–U6, C1–C6, R, instrument resolutions, verdict mapping | applied | lessons: every band stated with its instrument resolution before the freeze |
| — | Stage 3: `t_pc` should be created with `DisabledRegionSplitPolicy` (or a larger split size): with `MEMSTORE_FLUSHSIZE` 16 MiB the single region splits at 2 × 16 MiB of store files | **missed by this audit**; found in run 1 (owner call 1) | IncreasingToUpperBoundRegionSplitPolicy.java:60-69 |
| — | Stage 3: RELEASENOTES (HBASE-19282) vs code default of the factor — doc candidate | left for stage 3 / findings | — |

### 1.2 Analysis scripts at freeze

| File | sha256 | Known-answer inputs (expected → actual) |
|---|---|---|
| `analyze_unit.py` | `462ff2165b7b216546dad89c0cfd84bafa9bcee6519ab41901a6b61ab31c92f8` | pass → Confirmed; one concurrent S = 1,344,288 (> T + c) → Refuted; a missing and a malformed PROBE line → Not confirmed; replay F = 3 → Partial; T of the default arm = 0.01's → Refuted (all as expected) |
| `analyze_cluster.py` | `65bc34de446be9fa48a79e2344992308517b68beca93847d2bd62b46179d4646` | pass → Confirmed; a flattened S > T + c → Refuted; /jmx NA (an error text instead of JSON) → Not confirmed; `t_none` with in-memory lines → Not confirmed; replay with an in-memory flush → Partial; F off by 2 → Partial; no replay → Confirmed; store total ≈ T → Refuted; `t_pc` without a disk flush → Not confirmed (all as expected) |
| `known_answer.py` | `7bf34c0f1d6e72a0c96365f9210c941e237f89cd8095b12f8055d026f1cee48b` | 14 of 14 as expected ([`run1/known-answer-results.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/known-answer-results.txt)) |

End-to-end pre-freeze runs on real output ([`run1/prefreeze/`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/prefreeze/)): unit probe at N = 30,000 → every band read from the real PROBE lines, VERDICT Confirmed (checked by hand against the lines); a first unit instcheck at N = 6,000 read real lines too (F = 0 at 0.05/0.10 → Not confirmed, as it should). Cluster at N = 20,000 with the replay step: T lines, F, flattened `cellSize`, /jmx `memStoreSize`, `t_pc` `Finished flush` lines and the replay window were each read from where HBase writes them; this run **caught one mapping defect before the freeze** — the "store total tracks T" refutation (memStoreSize ≤ 2T) fired at N = 20,000 for `t_f010` (21.1 MB ≤ 26.8 MB); fixed before the freeze to "≤ 2T **and** < N·c/2" (in A9 and the analyzer). The instcheck could not exercise a split of `t_pc` (its 21 MB load made one flush), so the defect of owner call 1 was not visible before the freeze. All scripts' hashes at the freeze: [`run1/analysis-scripts-at-freeze.sha256`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/analysis-scripts-at-freeze.sha256); none changed afterwards (`sha256sum -c` OK at the end).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (node0 EST 01:17–01:34; pc99 MST 2026-12-09 23:17–23:34; logs UTC 06:17–06:34) |
| Node (CloudLab name and type) | `pc99` (`node4` of `jason92-326665`), 32 cores, 125 GiB RAM, `/mydata` 753 GB local |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (online, `-Dhadoop.profile=3.0`) |
| Local source copy | `copy-source.sh` of `systems/hbase/source` (rel/2.6.7) at repository HEAD `997d2a5dc` → `/mydata/jingsong-s4-hbase/<stem>-run1/src` (deleted after the run); cluster: the node's distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 from the same tag, Hadoop 3.4.3 profile) copied to the run folder (deleted) |
| Unit JVM | surefire fork, module `hbase-surefire.argLine`: `-Xmx2200m` (pom `surefire.Xmx`), no GC flag (Parallel GC on JDK 8) |
| Cluster JVM | standalone `HMaster` (master + RegionServer + ZooKeeper), `HBASE_HEAPSIZE=4G` (`-Xmx4G`), `HBASE_OPTS` unset → `-XX:+UseConcMarkSweepGC` |
| Case-file commit / harness commit | case file `3c7f88964`; harness not committed by this session (the coordinator files it); repo HEAD at the end of the session `e51bb0352` (others' commits) |
| Storage for node data | `/mydata` (local); HBase rootdir, ZK and tmp under the run folder (deleted) |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-run1/` (`unit/main/`, `cluster/main/` incl. `master.log.copy.gz` and `logs/*.gz`; `cluster/instcheck/`, `unit/instcheck*`; 1.8 MB after trimming) |
| measure-lib | `jvm.py` `7905186297cf…` ([`measure-lib.version`](../harness/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/measure-lib.version)): `wait-log`, `wait-exit`, `http-jmx`, `leftovers`. No heap/direct reading is banded (the claim's quantity is HBase's data-size accounting), so `live-heap`/`direct` were not needed. |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | pre-freeze instcheck | B2a/B2e | `createRegionAndWAL` failed: `StreamLacksCapabilityException: hflush` (local-FS WAL) | probe sets `hbase.unsafe.stream.capability.enforce=false` (A4) | before the freeze, 2026-12-10 | in `case-amended.md` (A4); not committed by this session |
| 2 | run 1 | B3b/B3c (`t_pc`) | the design assumes one region per table; `t_pc` (MEMSTORE_FLUSHSIZE 16 MiB) split at 2 × 16 MiB of store files near the end of its load (SplitTableRegionProcedure pid=62, 06:29:03.56 UTC), so the /jmx key of the region listed after create was gone | **none applied** (phase 1 frozen; no restart): owner call 1 reads the store total over both daughter regions | 2026-12-10 | — |

## 4. Run 1

**Scope:** both tiers, all values, the optional replay step; heap-dump step not run (A8). **Command log:**
[`run1/chain.log`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/chain.log), [`run1/unit/unit-run-run.log`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/unit/unit-run-run.log), [`run1/cluster/cluster-run.log`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/cluster/cluster-run.log).

### 4.1 Readings

**Unit tier** (N = 50,000, c = 1,056; [`run1/unit/probe-lines.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/unit/probe-lines.txt), [`run1/unit/analyze.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/unit/analyze.txt))

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| surefire `TestInMemoryFlushThresholdProbe` | Tests run 3, Failures 0, Errors 0, Skipped 0 | [`run1/unit/org…TestInMemoryFlushThresholdProbe.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/unit/org.apache.hadoop.hbase.regionserver.TestInMemoryFlushThresholdProbe.txt) |
| factor unset: T, every S, F, max active (U1–U3) | T = 2,097,148; S = 2,097,216 × 25; max active 2,096,160 — PASS | probe-lines, analyze |
| factor 0.01 | T = 1,342,177; S = 1,343,232 × 39; max active 1,342,176 — PASS | same |
| factor 0.05 | T = 6,710,886; S = 6,711,936 × 7; max active 6,710,880 — PASS | same |
| factor 0.10 | T = 13,421,772; S = 13,422,816 × 3; max active 13,421,760 — PASS | same |
| U4 heap per cell (HBase accounting) | 1,128.020–1,128.201 B over every pushed segment of the 4 factors (ratio 1.0002) — PASS | same |
| U5 8 concurrent writers, 0.01 | S = 1,343,232 × 39 (all in (1,342,177, 1,343,233]), F = 39 — PASS | same |
| U6 replay on / off + 1 | on: F = 0, active = 52,800,000 (39× T); off+1: F = 1, S = 52,800,000, active = 1,056 — PASS | same |
| Unit verdict (frozen analyzer) | **Confirmed — caps** | analyze.txt |

**Cluster tier** (N = 50,000 per table; [`run1/cluster/analyze.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/cluster/analyze.txt), [`run1/cluster/key-lines.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/cluster/key-lines.txt), [`run1/cluster/marks.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/cluster/marks.txt), `run1/cluster/jmx-regions-*.json`)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| — (NONE) | control `t_none` | F / flattened / T line / memStoreSize | 0 / 0 / none / 52,800,000 — PASS (C5, C4) | analyze.txt |
| factor unset | `t_def` | T line / F / flattened S / memStoreSize | 2.00 MB / 25 / 13 lines, all 2,097,216 / 52,800,000 — PASS (C1–C4) | analyze.txt, key-lines.txt, jmx-regions-t_def.json |
| 0.01 | `t_f001` | same | 1.28 MB / 39 / 14 lines, all 1,343,232 / 52,800,000 — PASS | same |
| 0.05 | `t_f005` | same | 6.40 MB / 7 / 4 lines, all 6,711,936 / 52,800,000 — PASS | same |
| 0.10 | `t_f010` | same | 12.80 MB / 3 / 2 lines, all 13,422,816 / 52,800,000 — PASS | same |
| unset, flush size 16 MiB | positive control `t_pc` | disk flushes / memStoreSize / flattened S | 4 `Finished flush` lines for the parent region (2 by `MemStoreFlusher` during the load, 17,818,944 B each; 2 at the split's region close); **frozen C6: memStoreSize = NA** for the listed region (split; daughters `f7986693…` 2,582,976 B and `1b753ed8…` 0 B); 15 flattened lines, all 2,097,216 — **FAIL (missing reading)** | analyze.txt, analyze-lenient.txt, jmx-regions-t_pc.json, key-lines.txt |
| 0.01 | optional replay (new `t_f001`, kill -9, restart) | IN-MEMORY FLUSH between `Replaying edits` and the next `Finished flush` | 0 (the replay flush wrote the whole 52,800,000 B memstore); +100 cells: 0 (recorded) — PASS (R) | analyze.txt, key-lines.txt |
| Cluster verdict (frozen analyzer) | | | **Not confirmed** (`t_pc`: missing /jmx reading) | analyze.txt |
| Lenient (owner call 1, `lenient_c6.py`, written after the readings) | | | store total of `t_pc` = sum over its regions = 2,582,976 B < 18,874,432 → C6 PASS → **Confirmed — caps**; accounting check 17,818,944 × 2 + 11,339,328 + 3,239,808 + 2,582,976 = 52,800,000 | [`run1/cluster/analyze-lenient.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/cluster/analyze-lenient.txt) |

### 4.2 Conclusion and logic

1. **Validity** — Unit: 3 tests ran, c = 1,056 and N = 50,000 on all 7 PROBE lines, the store was the probe's `CompactingMemStore` subclass (F > 0 in every sweep arm) [observed: `run1/unit/probe-lines.txt`, `analyze.txt`]. Every T was crossed 3–39 times. Cluster: one standalone JVM with `-Xmx4G`, CMS; every load wrote 50,000 cells through `BufferedMutatorImpl` in 2–3 s [observed: `run1/cluster/shell-load-*.out`]; every compacting table logged its T at create and pushed segments (F > 0) [observed: `analyze.txt`]; the tables without `t_pc` were not disk-flushed during the measured window (0 `Finished flush` lines for their regions, store totals = N·c) [observed: `analyze.txt`]. The cluster run is valid except for one missing reading in the frozen analyzer (`t_pc`'s listed region was split) [observed: `run1/cluster/key-lines.txt` has no split lines, but the full master log in the node folder (`master.log.copy.gz`) has `SplitTableRegionProcedure table=t_pc, parent=4eee70f8…` at 06:29:03.561 UTC; `jmx-regions-t_pc.json` has the two daughter keys only].
2. **Readings** — Nothing unusual in the unit tier: every value is exact. Cluster: the flattened lines are a subset of the pushes (13/25, 14/39, 4/7, 2/3) because BASIC merges every other segment without flattening (`Suffix data size` lines) [observed: `key-lines.txt`]; this is the case's own expectation (B3f "fewer flattened lines than F"). The `t_pc` split is the only anomaly.
3. **Matched row** — Unit, B2g: "All S equal the predicted value; F as predicted; S moves with T across the four factors → Claim confirmed: the check caps the active segment at T + one cell" — S = n·c and F = ⌊N/n⌋ exactly in all four arms, S moving 2.10 → 1.34 → 6.71 → 13.42 MB with T [observed: `probe-lines.txt`]; plus "Replay case active = N·c while sweep S ≈ T → the check is what bounds the segment" [observed: `replay-on` line]. Cluster, B3g: "S = predicted value per table; F as predicted; S scales with T (≈ 0.64×, 3.2×, 6.4× the default) → Claim confirmed on a real RS" [observed: `analyze.txt`: 1,343,232/2,097,216 = 0.64, 6,711,936/2,097,216 = 3.20, 13,422,816/2,097,216 = 6.40]; frozen mapping, however: a missing /jmx reading → **Not confirmed** [observed: `analyze.txt` VERDICT]. Lenient: "`t_pc` flushes to disk and memStoreSize stays < 16 MiB + one segment, while in-memory S is unchanged → positive control OK" [observed: `analyze-lenient.txt`].
4. **Excluded rows** — Refuted (S > T + c): no pushed or flattened S above T + c in any arm, concurrent included (maximum S − T = 1,055 B at 0.01) [observed]. Refuted (S/T the same for every factor): four distinct T and S [observed]. Replay F > 0: unit F = 0 with active 52,800,000; cluster 0 in-memory flushes in the replay window [observed]. F = 0 in the sweep: no [observed]. memStoreSize tracks T: 52,800,000 for every T [observed]. `t_none` shows in-memory lines: no [observed]. `t_pc` shows no disk flush: no, 2 flush-size flushes during the load [observed: `analyze-lenient.txt`]. No `Replaying edits`: 3 such lines for the region (B3g "not tested" excluded) [observed: `key-lines.txt`].
5. **Observed vs. inferred** — (a) That `t_pc`'s region split is what removed the /jmx key [inferred from the split procedure line and the two daughter keys in `jmx-regions-t_pc.json`; the accounting sum 52,800,000 supports it]. (b) That the unit readings are the real per-segment quantity at push time: the probe reads `getDataSize()` inside `flushInMemory` of the pushing writer [inferred from the source, CompactingMemStore.java:444-492, and the exactness of S]. (c) The real retained heap of an active segment is not measured; HBase's heap accounting per cell is constant (1,128 B) across T [observed, accounting only].
6. **Deviations and gaps** — Heap-dump step not run (A8). Cluster T read with 2-decimal resolution (±5,243 B) [observed]. The `t_pc` split (runbook defect 2) was not fixed or re-run (phase 1 frozen). Optional "+100 cells" recorded only.
7. **Core question** — Yes: in both tiers the size of the active (mutable) memstore segment follows `inmemoryFlushSize` exactly — the check admits cells while the size is ≤ T and the next writer pushes the segment at T + < one cell, so every segment is (⌊T/c⌋+1)·c for T from 1.34 to 13.42 MB (parts 1, 3); with the check turned off (WAL replay) the segment grows to 52.8 MB, 39× T (parts 3, 4); the store total does not follow T (52.8 MB for every T), which the case predicts (the check caps the active segment, not the store) (part 4). The constraint caps the active segment's data size at T + one cell.

**Conclusion (one line):** Unit: B2g "All S equal the predicted value … the check caps the active segment at T + one cell" — confirmed. Cluster: B3g "Claim confirmed on a real RS" readings, but the frozen mapping gives **not confirmed** (missing `t_pc` /jmx reading after an unplanned split); lenient (owner call 1): confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/probe-lines.txt` (7 lines, N=50000, c=1056) and the surefire txt (3/0/0/0); `run1/cluster/shell-load-*.out` (LOADED 50000 each, BufferedMutatorImpl); split procedure line re-read in the node's `master.log.copy` (pid=62, parent 4eee70f8…). |
| 2. Readings | yes | `key-lines.txt` re-counted: cellSize 2,097,216 × 28 (= `t_def` 13 + `t_pc` 15), 1,343,232 × 28 (`t_f001` 14 + replay table 14), 6,711,936 × 4, 13,422,816 × 2; threshold lines 2.00 MB × 4 (`t_def`, `t_pc`, 2 daughters), 1.28 MB × 3 (two `t_f001` creates + reopen after restart), 6.40 MB × 1, 12.80 MB × 1. |
| 3. Matched row | yes | Unit row and cluster row as quoted; the frozen cluster verdict is the analyzer's literal output (`analyze.txt` last line). |
| 4. Excluded rows | yes | Each excluded row checked against `analyze.txt` / `probe-lines.txt`. |
| 5. Observed vs. inferred | yes | (a) the two daughter keys and the split line exist; the flush-size sum adds to exactly 52,800,000. (b) S exact in every arm, which a sampling-time error could not produce. |
| 6. Deviations and gaps | yes | Listed; none changes a banded reading except the `t_pc` /jmx key. |
| 7. Core question | yes | The steps follow B1/B2g/B3g. |

### 5.2 Run 2?

**No** — 2026-12-10. Every banded reading is exact and settled by run 1's raw files; the only open point (`t_pc`'s split) is a frozen-design defect that a run 2 of the same frozen design would repeat; phase 1 is frozen (no retry).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (lenient, owner call 1) / **weak true positive** (strict, frozen design) — unit Confirmed — caps; cluster Not confirmed under the frozen analyzer only because `t_pc` split and its listed region's /jmx key vanished; with the store total summed over `t_pc`'s regions every cluster band passes (Confirmed — caps).

**Claim tested:** (B1) For a column family using `CompactingMemStore` (BASIC), outside WAL replay, every active segment pushed by an in-memory flush has data size S with T < S ≤ T + c_max (single writer of equal cells: S = (⌊T/c⌋+1)·c, F = ⌊N/n⌋), T = `inmemoryFlushSize` as traced; the store's total memstore does not follow T.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g "All S equal the predicted value …") | caps (soft: one-cell overshoot; recorded bypass: WAL replay) | run 1 + self-check | 2026-12-10 |
| Cluster | **Not confirmed** (frozen mapping: missing `t_pc` /jmx reading); lenient (owner call 1): Confirmed — caps (B3g "Claim confirmed on a real RS" + "Positive control OK") | caps (lenient) / undetermined (strict) | run 1 + self-check | 2026-12-10 |

**Feedback filed:** section D of the case file written in `case-amended.md` (this session does not commit; the coordinator files it).

**Owner call 1 (`t_pc` store total).** Frozen: `analyze_cluster.py` reads `memStoreSize` of the one region listed after create; `t_pc` split at 06:29:03.56 UTC (IncreasingToUpperBoundRegionSplitPolicy initialSize = 2 × MEMSTORE_FLUSHSIZE = 33,554,432 B, logged at open), so the key was absent → C6 FAIL (missing) → cluster Not confirmed → **weak true positive**. Lenient (`lenient_c6.py`, beside the frozen output): sum over the table's regions = 2,582,976 + 0 B < 18,874,432 B; 2 flush-size flushes during the load (≥ 2); flattened S all 2,097,216 → every band passes → cluster Confirmed — caps → **true positive**. Both outputs: [`analyze.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/cluster/analyze.txt), [`analyze-lenient.txt`](hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous/run1/cluster/analyze-lenient.txt).

## Strict / lenient (owner rule 2026-12-09, not ruled individually)

- **Strict** (literal result of the frozen design): weak true positive
- **Lenient** (with the correction the owner call proposes): true positive
- **Design changed after readings:** no

Owner call 1 (order 71): the cluster positive-control table t_pc (16 MiB flush size) split near the end of its load (split size 2 × its flush size, missed by the audit), so the frozen analyzer found no /jmx reading for the listed region and the cluster tier is Not confirmed. Summing memStoreSize over t_pc's two regions (2,582,976 B, 2 flush-size flushes during the load), every band passes (`lenient_c6.py`, run beside the frozen analyzer): cluster tier Confirmed — caps.
