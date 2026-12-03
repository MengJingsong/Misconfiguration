# scaling_parameters-Level-threshold--autonomous — stage-4 results  <!-- file: results/scaling_parameters-Level-threshold--autonomous.md -->

> **Case:** [`scaling_parameters-Level-threshold--autonomous`](../../stage3-ai-deep-read/cases/scaling_parameters-Level-threshold--autonomous.md) (extension set, order 237; Type `mixed ×2`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — 2026-12-02
>
> **Outcome class:** **true negative** — unit Confirmed (does not cap, heap pair), cluster Confirmed (does not cap, disk pair)
>
> **Owner ruling (2026-12-03):** accepted — the cluster control counted as moved from T8/T16 (L4/T4 were already at 1 S), and Phase C's four keyspaces run concurrently (timing only).
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit), B3f/B3g (cluster); "§9b–§9e" = B2a–B2e / B3a–B3e; feedback goes to section D.

**Per-constraint reading of `mixed ×2`.** The file's two constraint–capacity pairs are tested by its two tiers, as the
design itself splits them (B3 opening paragraph): pair 1 = `t` vs. **heap** (the `Level.sstables` list pre-sized at
:562) — **unit tier** (B2); pair 2 = `t` vs. **disk** (live sstables / bytes of the table) — **cluster tier** (B3). §8
gives one verdict per pair.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | repo commit `941fdd8ad` holds the filed case file (sha256 `449f0481…227f0`, last changed in `fbf13e8c0`). After the step-0 amendments (two dated environment/stop-condition blocks in B2a and B3a, no change to B1, B2f/B2g, B3f/B3g) the frozen version is `~/writeup-ext/out/o237/case-amended.md`, **sha256 `0348957658e6ec43b55566e1a085d3c0a252b437ae6794e27a49ec10d332ccac`**, recorded 2026-12-02 before any reading (section D, added after the run, is outside the frozen version) |
| **Harness** | `~/writeup-ext/out/o237/harness/` (outside the repo; to be committed under `cassandra/stage4-runtime-verification/harness/scaling_parameters-Level-threshold--autonomous/` when Jingsong asks): `UcsThresholdCapacityTest.java` (verbatim from B2a; compiled by `ant build-test`, BUILD SUCCESSFUL, as its parse check), `unit.sh`, `cluster.sh` (yaml edit inline), `sampler.sh`, `sampler-multi.sh`, `parse-unit.py`, `analyze-cluster.py` |
| **Tiers and values** | unit: `w` ∈ {−2, 2, 6, 14} (L4, T4 default, T8, T16 → t = 2, 4, 8, 16) × K ∈ {1, t−1, t, 4t, 2000}; cluster: `scaling_parameters` ∈ {L4, T4, T8, T16}, Phases A (overwrite, 1 MiB/s), B (unthrottled to quiescence + major compaction), C (insert-only + major compaction) |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1: heap bytes of the `Level.sstables` backing array (B2d, jamm) and disk bytes of the table (B3d, `Space used (live)` + `du -sb`) |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b / B3b: L4, T4 (default, `CassandraRelevantProperties.java:612` checked), T8, T16 |
| A. Core question | real resource measured, not only the counter | Met | unit: array length and jamm shallow bytes, not only `size()`; cluster: on-disk bytes (`du`) beside the sstable count. Gap named: retained size of the `SSTableReader`s (mocks) and the in-heap lists on the node (B2d, B3d) |
| A. Core question | usage driven to the limit and past it | Met | unit K up to 2000 ≫ t; cluster 32 flushes > t − 1 = 15 for T16 with compaction throttled to 1 MiB/s (B3c) |
| A. Core question | positive control (negative estimate) | Met | unit: `pick` flips at K = t, capacity = t at small K (B2h); cluster: `nodetool compact` reduces Phase B bytes to ≈ S (B3g row 2) |
| B. Logic | each step says what it establishes | Met | B2h / B3h list what each control and phase shows |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f exact table and growth relation (re-computed: JDK 11 `ArrayList.grow` c → max(c + c>>1, c+1); all 19 rows match); B3f relations (peak > t − 1, Phase C within ±10%) |
| B. Logic | every plausible outcome has a conclusions row | Met | B2g / B3g have confirmed, refuted (list capped; bytes follow `t`; count ≤ t − 1; Phase C differs), not-confirmed (limit not reached, control did not move); "counter capped but resource grows" is covered by B2g row 1 vs row 3 (size vs capacity) |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met (negative file) | Confirmed needs flat/unbounded usage plus the control; the disallow branch (`maxOverlap < threshold → null`, :671) is observed directly by `pick` |
| B. Logic | alternative explanations and their controls | Met | B2h (line 561 ran with intended `t`; small-K rows show the field is used; determinism); B3h (throttle state, fresh keyspaces, `auto_snapshot: false`) |
| C. Specific | a human can follow it from the intro and B1 | Met | Estimate, Ground, B1 |
| C. Specific | an AI can run B2a–B3e without re-deriving | Met | full test source and commands given |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly | paths `/local/$USER`, `~/cassandra-5.0.9` do not exist on the nodes; nodetool-based sampler cannot hold 5 s; no per-pass timeout → amendments 1, 2 |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 11.0.33 + Ant 1.10.12 on ms0604; `/mydata/s4/cassandra-base` built (has `src/`, `test/`, `build/test/classes`, jamm 0.4.0) |
| D. Runnable | workload arithmetic reaches the limit | Met | unit trivially; cluster: Phase A at 1 MiB/s a T16 compaction of 16 × ~21 MiB takes ≈ 336 s while 16 more flushes arrive; disk peak ≈ 2 × 0.7 GiB ≪ 29 GB free on `/mydata`; heap 2 GiB on 62 GiB |
| D. Runnable | load-bearing citations spot-checked | Met | `UnifiedCompactionStrategy.java` :106-114, :116-137, :555-563, :577-580, :596-637, :658-680 (`if (maxOverlap < threshold) return null`), :759-801, :461-507; `Controller.java` :51-53, :221-246, :668-698; test helper `mockSSTable(long,long,DecoratedKey,DecoratedKey)` :829, fields `cfs`, `partitioner`; stress `OptionCompaction` collects extra options (`OptionMulti(..., true)`) |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Map `$WORK`/`$RUN` and the source copy to the stage-4 node layout (`/mydata/jingsong-cass-s4/o237/`, copy of `/mydata/s4/cassandra-base`) | applied, amendment 2026-12-02 in B2a and B3a of `case-amended.md` | the written paths do not exist; needed to run as written |
| 2 | State the achievable sampler interval and bound every wait (stress pass `timeout 300`, quiescence and `nodetool compact` 30 min) | applied, amendment 2026-12-02 in B3a | stop conditions must be explicit; nodetool JVM start-up makes 5 s impossible |
| 3 | Stage 3: per-level `maxOverlap` is only logged at DEBUG; a JMX/virtual-table reading of UCS level state (`system_views.sstable_tasks`, or `nodetool compactionstats -V`) would give per-level counts without log parsing | left for stage 3 | does not affect validity |
| 4 | Stage 3: the heap pair is tested on mocks only; a node-level reading is impossible at this resolution (B3 opening) — keep, but state that the unit tier's effect stands for the heap pair alone | left for stage 3 | wording |
| 5 | Stage 3: B3d sampler awk `/SSTable count/` also matches 5.0's `Old SSTable count`; match the field exactly (found in run 1, defect 1) | left for stage 3 (harness fixed) | instrument detail; §9a unchanged |
| 6 | Stage 3: B3g row 2's control ("`nodetool compact` drops Phase B bytes from > S") cannot move where Phase B already ends at 1 S (L4, T4 in run 1); name the Phase A→B drop on unthrottling as the control for small `t` | left for stage 3 | wording of the control row (found after the readings, so not applied) |

**Frozen predictions (copied from `case-amended.md`, sha256 `03489576…ccac`):** B2f table (19 rows; `size = K`; capacity = t for K ≤ t, else first of c₀ = t, cₙ₊₁ = max(cₙ + ⌊cₙ/2⌋, cₙ + 1) ≥ K; bytes = align8(16 + 4·capacity); `pick != null` iff K ≥ t) and B3f (Phase A peak count > t − 1 and peak bytes > (t − 1)·S for every t; Phase B quiescent overlap ≤ t − 1, bytes between S and ≈ t·S, ordered by t; after `nodetool compact` ≈ S ±20%; Phase C quiescent and post-compaction bytes ≈ 32·S equal across t within ±10% / ±5%).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-02 (node clock MST) |
| Node | `ms0604` = `node2.jason92-326377.misconfiguration-pg0.utah.cloudlab.us` (Utah m400), **aarch64**, 8 cores, 62 GiB, 8 GiB swap present (unused by the runs) |
| OS and kernel | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK / Ant | OpenJDK 11.0.33 (2026-10-20) / Ant 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` (pre-built copy of repo `systems/cassandra/source/`, `git describe` → `cassandra-5.0.9`, clean) → `/mydata/jingsong-cass-s4/o237/src` (unit) and `/mydata/jingsong-cass-s4/o237/run/src` (cluster); repo at `941fdd8ad` |
| Case-file version / harness | `case-amended.md` sha256 `03489576…ccac`; harness `~/writeup-ext/out/o237/harness/` (not committed) |
| Storage for node data | `/mydata` (local LVM, ext4, 39 GB, 29 GB free at start) |
| Full logs | node `/mydata/jingsong-cass-s4/o237/logs/`; excerpts in `~/writeup-ext/out/o237/run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| 1 | 1 (cluster) | B3d sampler | `nodetool tablestats` in 5.0 prints both `SSTable count` and `Old SSTable count`; the written awk `/SSTable count/` matches both, so `cnt` held two lines and broke the CSV row | match the field name exactly (`$1 ~ /^[ \t]*SSTable count$/`); instrument fix, §9a unchanged | the cluster tier restarted from its beginning (2026-12-02 15:48 MST); the 3 passes of the first start are kept in `logs/aborted-start1/` and not used | harness only (`sampler.sh`, `cluster.sh`); the case text's awk is left as filed and listed as recommendation 5 |
| 2 | 1 (cluster) | B3e step 5 (Phase C per `P`) | time: one stress pass + flush takes ≈ 30 s on the aarch64 m400 (not 10–15 s), so the sequential procedure (4 × [32 + 32] passes plus waits) would take ≈ 3 h, past the session cap | Phase C of the four keyspaces runs **concurrently** after the four Phase A/B runs: each round runs the four keyspaces' passes at once, then flushes each; quiescence, major compaction and drops follow per keyspace. Phase A/B stay sequential, as written (they depend on the shared 1 MiB/s throttle). Phase C's observable (quiescent and post-compaction bytes of insert-only data) does not depend on compaction scheduling, so B3f/B3g are unchanged | made at the restart above (2026-12-02) | harness only; recorded here as a deviation (§4.2 part 6) |

## 4. Run 1

**Scope:** unit tier, all 4 × 5 (w, K) cells (K = t − 1 coincides with K = 1 at t = 2, so 20 rows), three runs; cluster
tier, L4/T4/T8/T16, Phases A, B, C. **Command logs:** node `logs/unit.log`, `logs/unit-testsome-{1,2,3}.log`,
`logs/cluster.log`; excerpts `run1/`.

### 4.1 Readings

**Unit tier** (`run1/unit-results.csv`, joined from the test logger's fragments by `harness/parse-unit.py`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| test ran, three times | `Tests run: 1, Failures: 0, Errors: 0` ×3 (98–100 s each); `ant build-test` BUILD SUCCESSFUL (36 s, compiled the added test) | `run1/unit-testsuite-lines.txt`, `run1/unit.log` |
| `l0.threshold` = `thresholdFromScalingParameter(w)` | 2, 4, 8, 16 for w = −2, 2, 6, 14 (column t) | `run1/unit-results.csv` |
| `size = K` | holds in all 20 rows (K = 1 … 2000) | same |
| backing-array capacity | = t for K ≤ t; for K > t: (t=2) 9, 2398; (t=4) 19, 2398; (t=8) 40, 2296; (t=16) 81, 2053 — always ≥ K; **all 20 rows equal the B2f table** (checked by script, 0 mismatches) | same |
| array bytes (jamm) | 24/32/48/80 at K ≤ t; at K = 2000: 9608, 9608, 9200, 8232 B for t = 2, 4, 8, 16 (≈ 4 B per sstable, not ordered by t) | same |
| `pick != null` | false for K < t, true for K ≥ t, in all four t (the flip is exactly at K = t) | same; DEBUG lines `:603 … buckets with compactions 0` for the 8 false rows and `:628 … buckets with compactions 1` for the 12 true rows (`run1/unit-level-debug-lines.txt`) |
| all K sstables in level 0 with max overlap K | `Level 0 sstables K max overlap K` for every row | `run1/unit-level-debug-lines.txt` |
| determinism | runs 2 and 3 byte-identical to run 1 (`cmp`) | `run1/unit-results-{1,2,3}.csv` |

**Cluster tier** — S (live bytes after the first flush) = 21,572,271 – 21,575,977 B (20.57–20.58 MiB) in every keyspace.
Sampler interval achieved: median 15–16 s (two `nodetool` JVMs per sample on the m400; amendment 2). Throttle state
recorded at each phase start (`Current compaction throughput: 1 MB/s` for A, `0 MB/s` for B and C). All 128 Phase A/C
stress passes: `Total errors : 0` (`run1/cluster/stress-*.log`). Evidence: `run1/cluster/cluster-records.txt` (RECORD
lines), `run1/cluster/samples-<ks>-<phase>.csv`, `run1/cluster/levels-<ks>-<phase>.txt`, `run1/cluster/analysis-AB.txt`.

| Capacity value (t) | Run | Observable (B3d) | Reading | Evidence |
|---|---|---|---|---|
| L4 (2) | A | peak SSTable count / peak live bytes / peak `du` | **12** (> t − 1 = 1) / 258.9 MB = **12.0 S** (> (t − 1)·S = 1 S) / 263 MiB; at pass 32: 13 sstables, 280.5 MB | `samples-ucs_l4-A.csv`, `cluster-records.txt` |
| L4 (2) | A | debug level lines | level 0 up to 7 sstables, max overlap 7 (> t) among the non-compacting sstables | `levels-ucs_l4-A.txt` |
| L4 (2) | B | quiescent → after `nodetool compact` | 1 sstable, 21.58 MB (1.00 S) → 1 sstable, 21.57 MB (1.00 S); quiet after 61 s | `cluster-records.txt` |
| T4 (4) | A | peak count / live / `du` | **13** (> 3) / 280.5 MB = **13.0 S** (> 3 S) / 287.5 MiB; at pass 32: 11, 237.3 MB | `samples-ucs_t4-A.csv` |
| T4 (4) | A | debug level lines | level 0 up to 7 sstables, max overlap 7 (> t) | `levels-ucs_t4-A.txt` |
| T4 (4) | B | quiescent → after compact | 1, 21.58 MB (1.00 S) → 1, 21.57 MB (1.00 S) | `cluster-records.txt` |
| T8 (8) | A | peak count / live / `du` | **17** (> 7) / 366.8 MB = **17.0 S** (> 7 S) / 368.8 MiB; at pass 32: 10, 215.7 MB | `samples-ucs_t8-A.csv` |
| T8 (8) | A | debug level lines | level 0 up to 9 sstables, max overlap 9 (> t) | `levels-ucs_t8-A.txt` |
| T8 (8) | B | quiescent → after compact | 2, 43.15 MB (2.00 S) → 1, 21.58 MB (1.00 S) — **major compaction reduced bytes** | `cluster-records.txt` |
| T16 (16) | A | peak count / live / `du` | **31** (> 15) / 647.2 MB = **30.0 S** (> 15 S) / 637 MiB; at pass 32: 18, 366.8 MB | `samples-ucs_t16-A.csv` |
| T16 (16) | A | debug level lines | `:603 … Level 0 sstables 15 max overlap 15 buckets with compactions 0` (disallow: no pick below t), then `:628 … sstables 16 max overlap 16 … compactions 1` (pick at t) at 23:37:19 UTC; next selection only at 23:42:41 (the 16-input compaction took ≈ 5.4 min at 1 MiB/s), while the live count rose to 31 | `levels-ucs_t16-A.txt`, `samples-ucs_t16-A.csv` |
| T16 (16) | B | quiescent → after compact | 3, 43.18 MB (2.00 S) → 1, 21.58 MB (1.00 S) — **major compaction reduced bytes** | `cluster-records.txt` |
| all | A | bytes per flush | live bytes rise by ≈ S per flush (e.g. T16: 0 → 21.6 → 43.1 → 64.7 → 86.3 … MB) | `samples-ucs_t16-A.csv` |
| all | A → B | unthrottling compaction | live bytes fall from 10–18 S at pass 32 to 1–2 S within ≈ 61 s | `cluster-records.txt` |
| L4/T4/T8/T16 | C (concurrent, insert-only, 32 × 20,000 distinct keys) | live bytes at end of load | 690.71 / 690.50 / 690.49 / 690.58 MB (count 4 / 6 / 12 / 19; `du` up to 862.9 MB for T8 with a compaction's output in flight) | `cluster-records.txt`, `samples-C.csv` |
| L4/T4/T8/T16 | C | quiescent live bytes (count) | **690.81 / 690.71 / 690.50 / 690.71 MB** (4 each) = 32.0 S; spread (max − min)/mean = **0.04 %** (≤ 10 % predicted) | `cluster-records.txt`, `analysis.txt` |
| L4/T4/T8/T16 | C | after `nodetool compact` | **690.81 / 690.80 / 690.80 / 690.80 MB** (4 sstables each: output split over the base shard count); spread **0.0006 %** (≤ 5 % predicted) | `cluster-records.txt` |
| — | cleanup checks | DROP frees space; node stop | `du` after each drop 12–20 KB (A/B), 656 KB for the whole data dir after the Phase C drops; `no CassandraDaemon left`; ports 7000/7199/9042/9091 free afterwards | `cluster-records.txt` |

### 4.2 Conclusion and logic

1. **Validity** — valid for both tiers. Unit: line 561 ran with the intended `t` (`l0.threshold` = 2/4/8/16) and all K
   sstables landed in level 0 with max overlap K [observed: `run1/unit-results.csv`, `run1/unit-level-debug-lines.txt`].
   Cluster: the "hold fixed" settings were in force — `concurrent_compactors: 1`, `auto_snapshot: false`,
   `commitlog_total_space: 2048MiB`, data on local `/mydata`, heap 2 GiB [observed: node `logs/cluster.log` lines
   17–29 and the `MAX_HEAP_SIZE` export]; throttle 1 MB/s at each Phase A start, 0 at each Phase B/C start
   [observed: `run1/cluster/cluster-records.txt`]; the limit was reached and passed for every `t` (peak count 12, 13,
   17, 31 against t − 1 = 1, 3, 7, 15) [observed: `samples-ucs_*-A.csv`]; no write errors in 256 passes [observed:
   `stress-*.log`]; no memtable-pressure flushes (every sstable came from an explicit flush) [observed: node
   `logs/node-logs/system.log`, no "Flushing largest" line].
2. **Readings** — nothing contradictory. Two details of B3f's prose differ without touching a B3g row: (a) the DEBUG
   level lines for T16 show max overlap 16 (= t), not > t, because the strategy is consulted only when the single
   compactor frees, and it sees only non-compacting sstables; the live count meanwhile reached 31 [observed:
   `levels-ucs_t16-A.txt`, `samples-ucs_t16-A.csv`]; for L4/T4/T8 the logged overlap (7, 7, 9) is > t. (b) Phase B
   quiescent bytes are 1.00 S for L4 and T4 and 2.00 S for T8 and T16 — inside B3f's "between S and ≈ t × S" and
   non-decreasing in `t`, with ties [observed: `cluster-records.txt`].
3. **Matched rows** — Unit: B2g row 1, "`size = K` and capacity ≥ K for K > t, bytes rising ≈ linearly with K for all
   four `t`" (size = K in all 20 rows; capacity 9…2398 ≥ K; bytes 56 → 9608 etc., ≈ 4 B per sstable) together with
   row 2, "`pick` flips from false to true exactly at K = t for every `t`" (flip at K = 2, 4, 8, 16; DEBUG `:603 …
   compactions 0` below t, `:628 … compactions 1` at and above t) [observed: `run1/unit-results.csv`,
   `run1/unit-level-debug-lines.txt`]. All 20 rows equal the frozen B2f table exactly [observed: check script output,
   0 mismatches]. Cluster: B3g row 1, "Phase A peak count > t − 1 and peak bytes > (t − 1) × S for all four `t`;
   Phase C quiescent bytes equal across `t`" (12 > 1, 13 > 3, 17 > 7, 31 > 15; 12.0 S > 1 S, 13.0 S > 3 S,
   17.0 S > 7 S, 30.0 S > 15 S; Phase C 690.5–690.8 MB, spread 0.04 %) with row 2, the positive control: "`nodetool
   compact` drops Phase B live bytes from > S to ≈ S, and Phase A bytes rise per flush" (T8 and T16: 2.00 S → 1.00 S;
   Phase A +≈ S per flush) [observed: `cluster-records.txt`, `samples-ucs_*-A.csv`].
4. **Excluded rows** — Unit: row 3 (list capped at t) — excluded, size = K and capacity ≥ K up to K = 2000; row 4
   (K = 2000 bytes scale with t) — excluded, 9608/9608/9200/8232 B is the growth-sequence rounding of B2f (it even
   falls with t); row 5 (not all in level 0 / pick never flips) — excluded by the level lines and the flip.
   Cluster: row 3 (count ≤ t − 1, or bytes plateau at (t − 1) × S while passes continue) — excluded, counts and bytes
   rose past it for every t; row 4 (Phase C bytes differ by > 10 % in proportion to t) — excluded, 0.04 % / 0.0006 %;
   row 5 (Phase B ordered by t) — present in weak form (1, 1, 2, 2 S), which the file defines as "expected trigger
   effect, not a cap; does not refute"; row 6 (limit not reached / `nodetool compact` did not reduce bytes) — the limit
   was passed for every t; for L4 and T4 the major compaction had nothing to remove (Phase B already at 1.00 S), but it
   did reduce bytes at T8 and T16, and unthrottling Phase A→B cut bytes from 10–18 S to 1–2 S in ≈ 61 s for all
   four, so the control moved [inferred: the row's purpose — "the instrument sees disk change where a binding
   mechanism acts" — is met by the T8/T16 readings; L4/T4 could not show a drop because there was no redundancy left].
5. **Observed vs. inferred** — the conclusion depends on one inference: that the control row is met although the major
   compaction moved bytes in two of the four keyspaces only (part 4, row 6). Everything else is a direct reading.
6. **Deviations and gaps** — (a) Phase C ran the four keyspaces concurrently (defect 2): compaction of four tables
   shared one compactor, which changes only the timing; the observable is quiescent / post-compaction bytes of
   insert-only data, set by data volume. (b) Sampler interval 15–16 s instead of 5 s (amendment 2): peaks could be
   missed by up to one pass; the peaks found already exceed t − 1 for every t, so a missed higher peak would not change
   the row. (c) The cluster tier was restarted once (defect 1); the three passes before it are not used. (d) aarch64
   m400, not the x86 nodes of earlier runs; pass time ≈ 24 s (single) / ≈ 57 s (four concurrent). (e) Heap side on the
   node not observed (as the design says); the heap pair rests on the unit tier. (f) Retained size of the
   `SSTableReader`s not measured (mocks), as B2d states.
7. **Core question** — Heap pair: the `Level.sstables` list grows with the number of sstables in the level (size = K,
   capacity ≥ K, ≈ 4 B per sstable) whatever `t` is; `t` only pre-sizes it and gates the compaction pick (parts 3, 4).
   Disk pair: with compaction lagging, live sstables and bytes passed (t − 1) flush-sized sstables for every `t`
   (12–31 sstables, 12–30 S) without any write being refused or delayed, and insert-only data occupied the same bytes
   for every `t` (parts 1, 3, 4). `t` decides when compaction is offered (DEBUG `:603` below t, `:628` at t), not how
   much heap or disk is used: it does not cap usage, and usage does not follow it.

**Conclusion (one line):** unit B2g rows 1+2 — **confirmed**; cluster B3g rows 1+2 — **confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | re-read `cluster.log` lines 17–29 (yaml), the `MAX_HEAP_SIZE` export, `cluster-records.txt` throttle lines (4 × "1 MB/s", 5 × "0 MB/s"), `unit-results.csv` column t, node `system.log` (0 `ERROR` lines, no pressure flush) |
| 2. Readings | yes | `levels-ucs_t16-A.txt` re-read: `:603 … sstables 15 max overlap 15 … compactions 0`, `:628 … 16 … 16 … compactions 1`, then `17 … 16` five minutes later; B3f prose detail recorded, not a B3g row |
| 3. Matched row | yes | `unit-results-{1,2,3}.csv` identical; script comparison to B2f: 0 mismatches; `samples-ucs_t16-A.csv` max row `31,647203480`; `samples-ucs_l4-A.csv` max row `12,258886566`; Phase C RECORD lines re-read |
| 4. Excluded rows | yes | each B2g/B3g row addressed; the one judgement (row 6, control) is stated as inferred |
| 5. Observed vs. inferred | yes | the only inference is the control's scope (T8/T16 drop; L4/T4 no redundancy left); the T8/T16 drop is observed, and the Phase A per-flush rise (second half of B3g row 2) is observed in all four |
| 6. Deviations and gaps | yes | concurrent Phase C and the 15–16 s sampler do not touch the quantities the matched rows use (quiescent bytes; peaks already above t − 1) |
| 7. Core question | yes | the steps follow B1: (a) list grows past t → unit; (b) disk passes (t − 1)·S while writes outpace compaction, and insert-only bytes are equal across t → cluster |

### 5.2 Run 2?

**No** — 2026-12-02. The conclusion rests on direct readings that match the frozen predictions (all 20 unit rows exactly;
cluster relations with wide margins), it does not refute the case and does not confirm a bypass; the one inferred
statement (control scope) is settled by run 1's own readings (T8/T16).

## 6. Run 2

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap) — both pairs, both tiers Confirmed.

**Claim tested (B1):** the UCS threshold `t` set at `UnifiedCompactionStrategy.java:561` does not cap memory or disk:
(a) `Level.sstables` holds every sstable of its level and its backing array grows past `t` with the sstable count;
(b) on a running node, while writes outpace compaction, overlapping live sstables and live bytes exceed `t − 1`
flush-sized sstables for every `t`, and for non-overwriting data the converged on-disk size is the same for every `t`.

| Tier / constraint pair | Verdict (row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit — pair 1, `t` vs. heap (`Level.sstables`) | **Confirmed** (B2g rows 1 + 2) | **does not cap** | run 1 (three identical runs) + self-check | 2026-12-02 |
| Cluster — pair 2, `t` vs. disk (live sstables / bytes) | **Confirmed** (B3g rows 1 + 2) | **does not cap** | run 1 + self-check | 2026-12-02 |

**Positive control:** unit — `pick` flips exactly at K = t for t = 2, 4, 8, 16 (the threshold is in force and binds the
trigger in the same harness), and capacity = t at K ≤ t (line 562's pre-sizing does follow t while the list is small);
cluster — `nodetool compact` cut Phase B bytes from 2.00 S to 1.00 S at T8 and T16, unthrottling cut Phase A bytes
from 10–18 S to 1–2 S, and Phase A bytes rose by ≈ S per flush.

**Feedback filed:** section D of `~/writeup-ext/out/o237/case-amended.md` (dated 2026-12-02); amendments: two dated
step-0 blocks (B2a, B3a). Not committed (no repo edits in this session).
