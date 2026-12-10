# hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-12-10
>
> **Outcome class:** true positive — estimate `positive`; unit Confirmed — caps and cluster Confirmed — caps: every size-triggered flush started with the region memstore just above F and the memstore never exceeded 4·F + in-flight batches, at 2/8/32 MiB (unit, plus replay), 4/16/64 MiB and the 128 MiB default (cluster), while the 1 GiB controls grew to the full write volume ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e;
> the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: `hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous/run1/`. Harness:
`../harness/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Case file at commit `3c7f88964` (repo HEAD `ec2bc25f8` when the run started). As filed sha256 `ff8109a76ccdec9c79472f3bf1f49f509b7cd84c22d2ba10429aa04d16c42bfd`; after amendments A1–A9 (2026-12-10) **frozen sha256 `016c7caabc6e1dd61876a29570e8eb2818eafc980ac7ccb7933dd2f786e964af`** (`run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`: frozen 2026-12-10 06:56:57 UTC, before any run-1 reading) |
| **Harness** | `harness/…/`: `TestFlushSizeCap.java` (unit probe), `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `push.sh`, `freeze.sh`, `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/` (and `known-answer.tar.xz`), `measure-lib.version` |
| **Tiers and values** | Unit (B2): U1 F = 2, 8, 32 MiB, control 1 GiB, U1-T (conf 32 MiB, table 8 MiB); U2 replay F = 2, 8, 32 MiB, control 1 GiB. Cluster (B3): F = 4, 16, 64 MiB, the shipped default 128 MiB (A6), control C1 1 GiB; C2 and R (optional) not run (A6) |
| **Audit bottom line** | **Ready after amendments** — 2026-12-10 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: per-region memstore heap + off-heap bytes |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (A6) | B2b/B3b vary F over 16× but neither tier had the 128 MiB default; A6 adds a default arm (key unset) to the cluster tier. Unit tier keeps 2/8/32 MiB (no default; 128 MiB would need ~4× the unit workload) |
| A. Core question | real resource measured, not only the counter | Partly | Unit: HBase's own accounting only (gap named in B2d). Cluster: M3 live `OnheapChunk` objects (real heap holding the cells) beside M1/M2 |
| A. Core question | usage driven to the limit and past it | Met | B2c/B3c: H ≥ 3.4·F in every non-control arm (unit 237–264 MB, cluster 440–480 MB) |
| B. Logic | each step says what it establishes | Met | B2e/B2g, B3e/B3g |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | B2f/B3f mixed hard bounds with "expected" ranges; A3/A8 freeze the hard bounds B1 implies, expected values recorded only |
| B. Logic | every plausible outcome has a conclusions row | Met | B2g/B3g: exceeds 4F, flat across F, counter vs real heap (M3 row), control invalid (limit never reached / other trigger) |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | per-flush operand at every flush (disallow = flush request) and blocked counts; ceilings per F |
| B. Logic | alternative explanations and their controls | Met | B2h/B3h: 1 GiB controls, compaction and splits off, global-pressure / WAL-count lines checked |
| C. Specific | a human can follow it from the intro and §9a | Met | header Estimate + B1 |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | JUnit 4 annotations (2.6.7 tests are JUnit 5); U2 replay finds no edits unless the conf root dir is the region root (pre-freeze instcheck replayed nothing); `start-hbase.sh` needs ssh to localhost (fails on these nodes) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A7) | flush operand from 2-decimal log lines; M1 metrics2 staleness unstated; count window/stop mark unstated |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | B2a/B3a; node build present (environment.md §3) |
| D. Runnable | workload arithmetic reaches the limit | Met | unit 220 k × 1,056 B; cluster 400 k × 1,052 B < global low mark (≈ 778 MiB at 2 GiB) |
| D. Runnable | load-bearing citations spot-checked | Met | `HRegion.java:5226` (isFlushSize), `8613-8642` (requestFlushIfNeeded/requestFlush0), `5106-5130` (checkResources), `2592-2596` (flushRequested reset after commit), `5568-5574` (replay inline flush), `5302-5305` (final flush), `MemStoreFlusher.java:566,681-686` (compaction-disabled tables never delayed), `PerformanceEvaluation.java:374-381`, `ChunkCreator.java:237-267,594-615` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Run each arm in its own surefire JVM with JUnit 5 tags; no `mvn install` | A1, 2026-12-10 | runnable as written on 2.6.7 |
| 2 | Set the conf root dir before `createRegionAndWAL` in U2 | A1 | without it replay silently reads nothing |
| 3 | Read the flush operand exactly (`hbase.hregion.impl` observation subclass) | A2 | log lines resolve 10 KB only |
| 4 | Freeze hard bounds; mark "expected" ranges recorded only | A3, A8 | a missed expected value is not a refutation of B1 |
| 5 | Verdict mapping per tier | A4, A9 | |
| 6 | `hbase-daemon.sh` per daemon, env exported, per-arm folders | A5 | ssh to localhost fails |
| 7 | Add the shipped default as an arm; skip optional C2/R | A6 | group A |
| 8 | M1 for upper bounds only; M2 exact bytes from `Finished flush`; window marks; other-cause lines | A7 | metrics2 caches ~10 s |
| 9 | Stage 3: "expected" flush counts at small F assume the flush keeps up with the writer | left for stage 3 | unit 2 MiB took 50 flushes, not 80–120 (see §4.2) |

**Analysis scripts at freeze** (`run1/analysis-scripts-at-freeze.sha256`; unchanged after the freeze, re-hashed 2026-12-10):

| File | sha256 | Known-answer inputs (expected → actual) |
|---|---|---|
| `analyze_unit.py` | `4a03e243a247f77ef3a0111e0b683b7e58627df65b72e7b3a2b397b297982a47` | real instcheck → Confirmed ✓; operand ≤ F → Refuted ✓; peak > U → Refuted ✓; store files out of band → Partial ✓; `heap=NA` line → Not confirmed ✓; missing arm → Not confirmed ✓; `FSC-ERROR` → Not confirmed ✓; synthetic controls → Confirmed ✓; control with flushes → Not confirmed ✓; U1-T at 32 MiB → Refuted ✓ |
| `analyze_cluster.py` | `9e1c6e311ca369646a3378506bb03d86d1c5a5e37160de95fd3b4361012c7a96` | real instcheck (I4 4 MiB 60 k rows, IC 1 GiB 30 k rows) → Confirmed ✓; flushed heap > U → Refuted ✓; ≤ F → Refuted ✓; M3 high → Partial ✓; M1 all NA → Not confirmed ✓; M3 jcmd errors → Not confirmed ✓; `Too many WALs` line → Not confirmed ✓; control flush → Not confirmed ✓; PE unfinished → Not confirmed ✓ |
| `known_answer.py` | `15d093478c48f0f020fd23bfa9a9a728f33010182d2c42457f69d6b277fcbc64` | 19/19 as expected (`run1/known-answer-results.txt`) |
| `TestFlushSizeCap.java` | `f89fce1c493d75a49c6f189c1358cd4f4f8d7776d9a9206b8c566aea3c01f0e1` | pre-freeze instcheck u1_inst_2m (40 batches), u2_inst_2m (300 entries) (`run1/prefreeze/`) |
| `unit-run.sh` / `cluster-run.sh` / `chain.sh` / `push.sh` | `8390c54a…` / `ddbf5a24…` / `a77ab5f6…` / `9625926a…` | end-to-end instcheck of both tiers; every band read by hand against `FSC-FLUSH` lines, `Finished flush … heapSize ~…/<B>`, the M1 TSV and the M3 JSON |

measure-lib: `jvm.py` `7905186297cf…`, `JmxAttach.java` `1a1f993cd366…`, `systems.json` `1c1b295a6963…` (`harness/measure-lib.version`). Used: `poll` (M1), `live-heap` (M3), `jmx`, `wait-log`, `wait-exit`, `leftovers`.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (node MST; logs UTC; node0 EST). Freeze 06:56:57 UTC; unit 06:57–07:04 UTC; cluster 07:04–07:15 UTC |
| Node | `pc72` (CloudLab `node2`, jason92-326665), 40 cores, 125 GiB RAM, `/mydata` local disk |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (online, `-Dhadoop.profile=3.0`); no install from the case copy |
| Local source copy | `copy-source.sh` of `systems/hbase/source` (rel/2.6.7) to the run folder; probe added there; cluster tier used the node's built distribution `hbase-2.6.7` (Hadoop 3.4.3 profile), copied per run |
| Heap | unit: surefire default `-Xmx2200m` (maxMemory 2,051,014,656 B); cluster RS `-Xms2g -Xmx2g` G1 (MXBean max 2,147,483,648 B), master/ZK/clients `HBASE_HEAPSIZE=1g`, G1 |
| Storage | `/mydata` (local) |
| Full logs | `pc72:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize-run1/` (trimmed to 6.4 MB: unit readings and gzipped surefire output, per-arm cluster logs gzipped, conf, samplers, marks) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version |
|---|---|---|---|---|---|---|
| 1 | pre-freeze instcheck | B2e U2 | `replayRecoveredEditsIfAny` replayed nothing (seq 999): it reads `recovered.edits` under the conf's root dir, not the root passed to `createRegionAndWAL` | set the conf root dir first (A1) | 2026-12-10, before the freeze | frozen version |

No defect during run 1.

## 4. Run 1

**Scope:** all unit arms and cluster arms of §1. **Command log:** `run1/unit/unit-run-arms-main.log`, `run1/cluster/cluster-run.log`, `run1/chain.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/readings.txt`, `run1/unit/analyze_unit.out`). h = 1,128 B per cell (after0 = 1,128,256 incl. 256 B base); e = 112,800 B per replay entry.

| Arm | Store files (band) | Recorded flush operands (band) | Peak sampler / after-put (bound) | Blocked | Result |
|---|---|---|---|---|---|
| U1 2 MiB | 50 ([23,125]) | 50, 2,256,256 – 7,896,256 ((2,097,152, 9,589,632]) | 9,024,496 / 9,024,496 (9,589,632) | 108 | PASS |
| U1 8 MiB | 15 ([5,31]) | 15, 9,024,256 – 18,048,256 ((8,388,608, 34,755,456]) | 33,840,496 / 33,840,496 (34,755,456) | 10 | PASS |
| U1 32 MiB | 7 ([1,7]) | 7, 33,840,256 – 36,096,256 ((33,554,432, 135,418,752]) | 69,936,496 / 68,808,496 (135,418,752) | 0 | PASS |
| U1 control 1 GiB | 0 (0), 0 calls | — | 248,160,256 / 248,160,256 ([237.6, 264.0] MB) | 0 | PASS |
| U1-T conf 32 / table 8 MiB | 15 ([5,31]); `getMemStoreFlushSize()` = 8,388,608 | 15, 9,024,256 – 25,944,256 ((8 MiB, 34,755,456]) | 33,840,496 / 33,840,496 | 12 | PASS |
| U2 2 MiB | 106 = 105 in-replay + final | 105 × 2,143,456 ((2,097,152, 2,218,176]); count band [97,114] | n/a | — | PASS |
| U2 8 MiB | 27 = 26 + final | 26 × 8,460,256 ((8,388,608, 8,509,632]); [25,28] | n/a | — | PASS |
| U2 32 MiB | 7 = 6 + final | 6 × 33,614,656 ((33,554,432, 33,675,456]); [6,7] | n/a | — | PASS |
| U2 control 1 GiB | 1 (final only) | final 225,600,256 ([216, 240] MB); 0 in-replay | n/a | — | PASS |

All 9 arms valid (effective flush size = expected, no `FSC-ERROR`, quiesce < 120 s, U2 seq 2999), 27/27 bands pass → `UNIT-VERDICT Confirmed — caps`. Every U1 flush ran on a `MemStoreFlusher` thread.

**Cluster tier** (`run1/cluster/analyze_cluster.out`; per arm `run1/cluster/<arm>/`). H = 400,000 × 1,128 B ≈ 451 MB.

| F | Arm | M2 flushes (band) | M2 flushed heap, exact B (band) | M1 max (bound) | M3 max live chunks (bound) | Other |
|---|---|---|---|---|---|---|
| 4 MiB | C4 | 87 ([19,114]) | 86 × 5,130,384, 1 × 8,550,480 ((4,190,208, 21,499,904]) | 1,463,208 (22,544,384) | 5 = 10 MiB (≤ 14.25 chunks) | PE 13.1 s; 0 too-busy |
| 16 MiB | C16 | 26 ([5,28]) | 26 × 17,100,720 ((16,773,120, 71,831,552]) | 15,396,264 (72,876,032) | 11 (≤ 38.25) | 0 too-busy |
| 64 MiB | C64 | 6 ([1,7]) | 6 × 68,402,160 ((67,104,768, 273,158,144]) | 59,857,512 (274,202,624) | 38 (≤ 134.25) | |
| 128 MiB (default, unset) | CD | 3 ([1,3]) | 3 × 135,094,032 ((134,213,632, 541,593,600]) | 64,987,656 (542,638,080) | 67 (≤ 262.25) | |
| 1 GiB | C1 | 0 (0) | — | 451,205,832 ([440,000,000, 481,048,576]) | 204 ([201,206]) | |

All 5 arms valid (PE finished 400,000 rows, table not recreated, no global-pressure / `Too many WALs` / store-file lines, M1 and M3 readable), 19/19 bands pass → `CLUSTER-VERDICT Confirmed — caps`. M5: HFiles 87/26/6/3/0 (`m5-hfiles.txt`).

### 4.2 Conclusion and logic

1. **Validity.** Each arm's effective limit reached the region [observed: `run1/unit/readings.txt` FSC-INFO `effectiveFlushSize`; `run1/cluster/CD/conf/hbase-site.xml` leaves the key unset]. The limit was crossed many times (U1 15–50 flushes, C4 87) [observed: `analyze_*.out`]. Controls ran the same workload with no flush [observed: u1_control/u2_control/C1 rows]. Compaction and splits were off and no other flush cause appeared [observed: `run1/cluster/*/m2-lines.txt` no global/WAL lines; `create.out` METADATA]. Valid.
2. **Readings.** Nothing contradicts. Two recorded-only points: at 2 and 8 MiB the unit memstore sat at the blocking limit (peaks 4F + 0.64 MB and 4F + 0.29 MB, 108 and 10 RegionTooBusy) because the mini cluster's HDFS flush was slower than the writer, so U1 2 MiB took 50 flushes, below the case's "expected 80–120" (inside the frozen [23,125]) [observed: FSC-RESULT u1_2m]. M1 (metrics2 gauge) under-reads peaks: CD max 65.0 MB while every CD flush snapshot held 135.1 MB [observed: `run1/cluster/CD/m1-poll.tsv`, `m2-lines.txt`]; M1 is banded as an upper bound only (A7), so this does not affect a band.
3. **Matched row.** B2g "Peak scales with F, stays ≤ 4F + B; flush count ≈ H/F; every flush starts above F" and "U2 in-replay flushes all in (F, F+e]" and "U1-T" precedence as traced; B3g "M1/M2/M3 peaks scale with F and stay ≤ 4F + 2B; flush count × F ≈ H; C1 grows to ≈ H" [observed: §4.1 tables]. Flushed heap on the cluster: 449.8 / 444.6 / 410.4 / 405.3 MB of ≈ 451 MB written at 4 / 16 / 64 / 128 MiB (the rest stayed in the memstore below F); unit store files hold 220,000 / 214,000 / 213,000 of 220,000 cells (FSC-RESULT `flushedCellsCount`).
4. **Excluded rows.** Peak > 4F + B: max peaks 9.02/33.84/69.9 MB below bounds (unit), M2 max 8.55/17.1/68.4/135.1 MB below U (cluster) → no bypass. Flush starting ≤ F: minimum operands exceed F in every arm (smallest margin: U2 32 MiB +60,224 B; C16 +323,504 B). Flat across F: flush counts 50/15/7 and 87/26/6/3 differ. U1-T like 32 MiB: effective 8,388,608 and 15 flushes like U1 8 MiB. Control invalid: 0 flushes and peaks at H (248.2 MB unit, 451.2 MB cluster). M3 not dropping: M3 max chunks 5/11/38/67 vs 204 in C1. C2/R rows: not run (A6).
5. **Observed vs. inferred.** Inferred: (a) the recorded flush-entry operand ≥ the value that triggered the request [inferred: `HRegion.java:2592-2596`, writes only add between request and entry]; (b) M3 chunk count is the real heap held by memstore cells [inferred: `ChunkCreator` removes non-pool chunks on segment close; C1 204 chunks ≈ ⌈400,000/1,993⌉ + 3].
6. **Deviations and gaps.** Unit tier has no 128 MiB arm (cluster has it). C2 and R not run (optional). M1 is stale by up to ~10 s, used only as an upper bound. The in-JVM peak between M3 samples (10 s) is not observed; M2 gives the exact value at each flush.
7. **Core question.** Usage follows the constraint: the per-region memstore is flushed every time it passes F (cluster flush snapshots 1.007–1.02 × F at F ≥ 16 MiB and 1.22 × F at 4 MiB, exactly ⌊F/e⌋+1 entries in replay) and is held under 4F + in-flight batches by the blocking check, which fired at small F (unit 2/8 MiB) [parts 1, 3, 4]. The controls show the same workload fills the memstore to the full 248/451 MB when the limit is out of reach [part 4]. The constraint caps region memstore memory.

**Conclusion (one line):** B2g/B3g "peak scales with F, stays ≤ 4F + B(2B); every flush starts above F; controls grow to H" — confirmed (both tiers).

## 5. Self-check of run 1 — AI

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | re-read FSC-INFO lines (eff = F, 8 MiB for U1-T), `CD/conf/hbase-site.xml` (key absent), `C*/m2-lines.txt` (no other-cause lines), `create.out` (COMPACTION_ENABLED false, DisabledRegionSplitPolicy) |
| 2. Readings | yes | `readings.txt` FSC-RESULT u1_2m blocked=108, storefiles=50; `CD/m1-poll.tsv` max 64,987,656 vs `CD/m2-lines.txt` 3 × `/135094032` |
| 3. Matched row | yes | `analyze_unit.out` 27/27 PASS, `analyze_cluster.out` 19/19 PASS; values re-read against FSC-FLUSH lines and `Finished flush` lines |
| 4. Excluded rows | yes | minimum operands re-read (u2_32m 33,614,656; C16 17,100,720); C1 `m3-008.json` 204 OnheapChunk |
| 5. Observed vs. inferred | yes | (a) re-read `HRegion.java:2590-2597` (reset in finally after `internalFlushcache`); (b) `ChunkCreator.java:594-615` |
| 6. Deviations and gaps | yes | none affects a frozen band |
| 7. Core question | yes | the logic of B1 (flush above F, block at 4F, controls reach H) is followed step by step |

### 5.2 Run 2?

**No** — 2026-12-10. Both tiers' conclusions rest on exact, observed readings with frozen scripts; no part is unsettled and the result neither refutes the case nor confirms a bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (strict = lenient).

**Claim tested (B1):** a region's memstore (heap + off-heap) follows `hbase.hregion.memstore.flush.size` = F: each size-triggered flush starts once the memstore exceeds F, the memstore never exceeds 4·F + one in-flight batch per concurrent writer, lowering F lowers the peak and raises the flush count in proportion; in recovered-edits replay every in-replay flush happens between F and F + one WAL entry.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — caps (B2g rows 1–2, U1-T precedence as traced) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | Confirmed — caps (B3g row 1) | caps | run 1 + self-check | 2026-12-10 |

**Feedback filed:** case file section D (in `case-amended.md`, for the coordinator to apply).
