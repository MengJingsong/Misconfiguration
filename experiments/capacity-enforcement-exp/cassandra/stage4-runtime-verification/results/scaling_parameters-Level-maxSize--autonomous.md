# scaling_parameters-Level-maxSize--autonomous — stage-4 results  <!-- file: results/scaling_parameters-Level-maxSize--autonomous.md -->

> **Case:** [`scaling_parameters-Level-maxSize--autonomous`](../../stage3-ai-deep-read/cases/scaling_parameters-Level-maxSize--autonomous.md) (extension set, order 238, band C)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — unit **Confirmed**, cluster **Confirmed**; Effect: **does not cap**
>
> **Outcome class:** **true negative** (estimate `negative`; unit and cluster tiers Confirmed, effect `does not cap`)
>
> **Owner ruling (2026-12-03):** the post-compaction `nodetool enableautocompaction` step (needed to log the final UCS level) is recorded as a general UCS lesson in `cassandra/stage4-runtime-verification/environment.md` §6.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the
> feedback section is section D.

Written outside the repository (`~/writeup-ext/out/o238/`) by a stage-4 agent working as Jingsong on 2026-12-02. The amended
case file is `~/writeup-ext/out/o238/case-amended.md`; the harness is in `~/writeup-ext/out/o238/harness/`; small run
excerpts are in `~/writeup-ext/out/o238/run1/`.

**Per constraint.** The stage-3 index types this option `mixed ×2` (two constraint–capacity pairs for `scaling_parameters`).
This file's design (B1) tests one claim, about `Level.max` (the pair at the given line `:564`); it defines no separate verdict
per pair, so each tier has one verdict. The other `Level` field set from the same option, `threshold` (`:561-562`), is the
sibling case order 237 and is not judged here. Within this claim, the two comparison sites of `max` (`:473` for L0 and `:488`
for on-demand levels) are reported separately in §4.1, as both are exercised.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | repo commit `fbf13e8c0` holds the filed file (sha256 `7cb666447f97b8cd1123a95c9f5887b6f753ef0455ab6673af753fab0b2ad3ef`, = `_INDEX.md` row). After the audit's amendments AM1–AM8 (dated 2026-12-02, in `case-amended.md`, outside the repo): **sha256 `550a064503a9c9b0b6b0df5f6ad965e540aceb46319ca78b259cb02597cb93dc`** — the frozen version, recorded before any reading |
| **Harness** | `harness/UCSLevelMaxProbeTest.java` (verbatim from B2a), `harness/run-unit.sh`, `harness/run-cluster.sh` (B3e steps with AM2–AM7), `harness/predict_unit.py` (independent recomputation of B2f from A1's formulas; it reproduces every B2f number: 43/22/11 levels, counts, L0 and top maxes). Not committed (stage-4 agent does not edit the repo) |
| **Tiers and values** | Unit: W ∈ {0, 2, 14} (`N`, `T4` default, `T16`), control `max_sstables_to_compact` ∈ {1000, 8}. Cluster: Run A `T4` (default), Run B `T16`, Run C `N` (added, AM3), positive control P (`T4` + data-disk-usage guardrail, 2 GiB × 50%) |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A1/A2: density in bytes per token-space share; disk bytes are the intended resource; B3d measures `du`, tablestats, Data.db sizes |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met after AM3 | unit: N/T4/T16 (B2b); cluster had T4/T16 only (B3b) — Run C `N` added before any reading |
| A. Core question | real resource measured, not only the counter | Met | unit measures only the check's operand (gap named in B2d); cluster measures disk (B3d) |
| A. Core question | usage driven to the limit and past it | Met | unit 2^62 B ≫ every lower max (B2c); cluster 4.2 GB > T4 L2 max 3.33 GB, > T16 L0 max 1.01 GB, > N L5 max 2.36 GB (B3c, AM3) |
| A. Core question | positive control for a negative claim | Met | unit: `max_sstables_to_compact` binds on the same pick path (B2h); cluster: data-disk-usage guardrail P (B3b, B3e 9) — known to bind on one node (order 158, `results/data_disk_usage_percentage_fail_threshold-compare-value--autonomous.md`) |
| B. Logic | each step says what it establishes | Met | B2h/B3h |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f exact table (re-derived by `predict_unit.py`); B3f ranges and level indexes |
| B. Logic | every plausible outcome has a conclusions row | Met | B2g/B3g: refuted (dropped SSTable, stuck at 32, bytes differ, plateau, split), not confirmed (limit not reached, control did not bind), trace wrong (violations) |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met (negative form) | for the negative claim, "flat across the knob" + positive control disallow evidence (pick 8 vs 12; guardrail errors + plateau) |
| B. Logic | alternative explanations and their controls | Met | B3h: compression off, fixed one-shard mode, unique keys, fresh data dirs |
| C. Specific | a human can follow it from the intro and §9a | Met | header Estimate/Ground, A3, B1 |
| C. Specific | an AI can run §9b–§9e without re-deriving | Met | full test source and commands given |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after AM4–AM7 | node-start wait, compaction-wait timeout, role wait, stress output handling were open |
| D. Runnable | harness and environment prerequisites exist | Met after AM1/AM2 | the pre-built `/mydata/s4/cassandra-base` on pc72 replaces the rsync/build |
| D. Runnable | workload arithmetic reaches the limit | Met | 4 M × ~1.06 KB ≈ 4.2 GB live, ≤ ~9 GB per run with compaction; pc72 has 706 GB free on `/mydata`, 125 GiB RAM |
| D. Runnable | load-bearing citations spot-checked | Met | `UnifiedCompactionStrategy.java:70, 106-114, 399-402, 461-505, 556-565, 582-586, 689-700, 761-800`; `Controller.java:51, 67-110, 264-300, 379-392, 655-671`; `Guardrail.java:93-96`; `CassandraRelevantProperties.java:200`; test helpers `UnifiedCompactionStrategyTest.java:110-160, 829-860` — all as the case states (the "add the empty level" line is `:495`, case says `:494`; immaterial) |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| AM1 | Unit copy from `/mydata/s4/cassandra-base` (pre-built) instead of rsync + build | applied 2026-12-02 (B2a) | environment standard |
| AM2 | Cluster `$RUN` on `/mydata/jingsong-cass-s4/o238/cluster`, `MAX_HEAP_SIZE=2G`, `ulimit -n 100000`, ports free | applied 2026-12-02 (B3a) | environment standard |
| AM3 | Add cluster Run C `N` (F=2) with predictions | applied 2026-12-02 (B3b, B3e 8, B3f) | group A needs ≥ 3 values; reading-independent |
| AM4 | Node-start wait: UN + port 9042, timeout, fail fast | applied (B3e 1) | known pitfall |
| AM5 | Compaction wait timeout 900 s, recorded | applied (B3e 5.2) | known pitfall (can hang) |
| AM6 | Retry for the default role instead of fixed 15 s | applied (B3e 9.1) | role creation timing varies |
| AM7 | Stress `-node`, output trimming, error classification | applied (B3e 5) | stress prints every error; timeouts are not level-related |
| AM8 | TRACE observability: empty intermediate levels are not logged | applied (B3d) | otherwise "lower levels are empty" is not observable as written |
| R1 | The unit tier could also record heap/real bytes; it is a mocked arithmetic probe only | left for stage 3 | the cluster tier covers the real resource |
| R2 | B3g has no row for write errors that are not tied to a level max (timeouts under load) | left for stage 3 (handled by AM7's classification) | |

**Agreement criteria:** not filled (run 2 not planned unless §5.2 decides otherwise).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-02 |
| Node | `pc72` (`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), **x86_64**, 40 cores, 125 GiB, 8 GiB swap (`/dev/sda99`) |
| OS and kernel | Ubuntu 22.04.2 / `5.15.0-203-generic` |
| JDK | openjdk 11.0.33 (2026-10-20) |
| Ant | 1.10.12 |
| Local source copy | `/mydata/s4/cassandra-base` (cassandra-5.0.9, pre-built) copied to `/mydata/jingsong-cass-s4/o238/{unit-src,node-src}`; `UnifiedCompactionStrategy.java` md5 `853d8ba6108fdf36b21e8c6469c1f2d7` equals repo `systems/cassandra/source` at repo HEAD `ac94034d1` |
| Case-file commit / harness | `fbf13e8c0` + amendments (sha256 above) / harness outside the repo |
| Storage for node data | `/mydata/jingsong-cass-s4/o238/` (local LVM, 706 GB free) |
| Full logs | node `pc72:/mydata/jingsong-cass-s4/o238/` (small logs kept); excerpts in `~/writeup-ext/out/o238/run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| D1 | run 1, unit attempt 1 (`run1/unit/u1-attempt1-driver.log`) | B2e step 4 | The test JVM routes `System.out` through its logger (`SubstituteLogger.java:222`), one line per `printf` fragment, into the `ant` console; the XML `<system-out>` is empty (586 B), so the grep found 0 lines. The test itself passed (`Tests run: 2, Failures: 0, Errors: 0`) | Extract from the saved `ant` output by joining fragments (`harness/join-fragments.sh`); compare `%.0f` doubles as doubles (Java prints the shortest repr, e.g. 2^62 as 4611686018427387900). B2f/B2g unchanged | amended 2026-12-02; unit tier restarted from step 1 on a fresh copy (attempt u2) | `case-amended.md` sha256 `35877a025c8c8052a485e373b64ab1bc2aa08b266cff219ae651dae46745d79c` (B2e step 4, D1). Superseded for the cluster tier by D2's version |
| D2 | run 1, cluster run A attempt 1 (`run1/cluster/attempts/A-attempt1/A-driver.log`) | B3e step 5.2 (AM5 wording, harness `waitq`) | 5.0.9's `nodetool compactionstats` prints `pending tasks                    0` (a table without a colon); the harness matched `pending tasks: 0`, so the first quiescence wait would only end at its 900 s timeout (the node had 0 pending and 9 compactions completed 10 min after phase 1) | match `^pending tasks[: ]+0 *$` on two consecutive polls; AM5 wording amended | 2026-12-02; attempt 1 stopped (driver, `du` loop and node stopped, data deleted), the cluster tier restarted from run A step 1. Attempt-1 phase-1 stress: 1,000,000 partitions, 0 errors, 10,498 op/s (not used as a reading) | `case-amended.md` sha256 `54d795fda3ccc02b4e783e438d98716ed4b1903c524fd36cfeba9f9bb5c40900` — the version the cluster tier ran on |

## 4. Run 1

**Scope:** unit tier (W = 0, 2, 14; control caps 1000, 8) and cluster tier (runs A `T4`, B `T16`, C `N`, P `T4` + guardrail).
**Command logs:** unit `run1/unit/driver.log` (attempt u2; `set -x`), joined output `run1/unit/unit-probe-lines.txt`, ant summary
`run1/unit/u2-antlog-summary.txt`; cluster `run1/cluster/<ID>-driver.log` and `run1/cluster/<ID>/readings/`.

### 4.1 Readings

**Unit tier** (attempt u2, 2026-12-02 22:41 UTC, `Tests run: 2, Failures: 0, Errors: 0`, 6.9 s)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| W=0 (F=2): `PROBE-SUM levels=43 placed=63/63 bytes=9223372036854776000/9223372036854776000 violations=0 maxDensity=4611686018427387900 topMin=2536425990721110000 topMax=5072851981442220000` | = B2f (43 levels; L0 21 SSTables, L1–L42 1 each; L0 max 1,153,433; top min/max equal B2f as doubles) | `run1/unit/unit-probe-lines.txt` |
| W=2 (F=4): `levels=22 placed=63/63 … violations=0 … topMin=3574056004574249000 topMax=14296224018296996000` | = B2f (L0 22, L1–L20 2 each, L21 1; L0 max 3,250,585) | same |
| W=14 (F=16): `levels=11 placed=63/63 … violations=0 … topMin=1088069628741025790 topMax=17409114059856413000` | = B2f (L0 24, L1–L9 4 each, L10 3; L0 max 15,833,497) | same |
| Comparison site `:473` (L0, `density < level.max`) | every SSTable below L0 max stayed in L0 (21/22/24 = 2^0…2^20 / 2^21 / 2^23), every one at or above it left L0 — nothing dropped | same (`level=0 … n=`) |
| Comparison site `:488` (on-demand levels) | levels opened as needed up to index 42 (F=2), past `MAX_LEVELS`=32; each level max = floor(min·F) | same |
| `maxDensity` vs L0 max | 2^62 ≈ 4.61e18 ≫ L0 max in all three W (limit reached and passed by ~4e12×) | same |
| Positive control `max_sstables_to_compact` | `CONTROL cap=1000 l0n=12 … pick=12`; `CONTROL cap=8 l0n=12 … pick=8` | same |
| Leftover JVM | `pgrep -fa UCSLevelMaxProbeTest` → none | `run1/unit/driver.log` |

**Cluster tier** (pc72, single node, 2026-12-02 22:56–00:12 UTC; files under `run1/cluster/`; "live" = tablestats "Space used (live)";
Data.db sizes from the `ls -l` in each readings file; levels from the `Level:` TRACE lines in each readings file / `level-lines.txt`)

| Capacity value | Run | Observable (B3d) | Reading | Evidence |
|---|---|---|---|---|
| `T4` (F=4; L0 max 208,037,478; L2 max 3,328,599,648; L3 max 13,314,398,592) | A | stress errors per phase | 0 / 0 / 0 (1 M, 1 M, 2 M partitions; 11,229 / 7,148 / 7,802 op/s) | `A/readings/stress-ph{1,2,3}.txt` |
| | A | live at 1 M / 2 M / 4 M / after `compact` | 1,078,186,429 / 2,197,278,766 / 4,355,089,379 / 4,319,444,254 B (ratios 1 : 2.04 : 4.04 : 4.01) | `A/readings/cp{1,2,3}.txt`, `compacted.txt` |
| | A | SSTables above L0 max during writes | at 1 M already: 251,464,256, 391,891,251, 251,406,803 B Data.db; TRACE `index: 1, min: 198.400 MiB, max 793.600 MiB, 3 sstables`; at 2 M a 1,112,872,511 B SSTable in `index: 2 (793.6 MiB–3.1 GiB)` | `A/readings/cp1.txt`, `cp2.txt` |
| | A | after `nodetool compact` | 1 Data.db, **4,241,784,509 B**; TRACE 23:11:38 `index: 0 … 0 sstables` and `index: 3, min: 3.100 GiB, max 12.400 GiB, 1 sstables` | `A/readings/compacted.txt` |
| | A | peak `du` keyspace1 | 8,668,860,170 B during the major compaction (2.01 × final live), back to 4.32 GB after | `A/readings/du.log` |
| `T16` (F=16; L0 max 1,013,343,846; L1 max 16,213,501,536) | B | stress errors | 0 / 0 / 0 (24,176 / 15,997 / 10,749 op/s) | `B/readings/stress-ph*.txt` |
| | B | live 1 M / 2 M / 4 M / compacted | 1,079,019,170 / 2,158,076,093 / 4,316,292,120 / 4,319,177,114 B (1 : 2.00 : 4.00 : 4.00); vs A +0.08 / −1.78 / −0.89 / −0.01 % | `B/readings/cp*.txt`, `compacted.txt` |
| | B | SSTables above L0 max during writes | 1,829,140,654 and 1,871,244,019 B Data.db at 2 M / 4 M; TRACE `index: 1, min: 966.400 MiB, max 15.100 GiB, 1 … 2 sstables` | `B/readings/cp2.txt`, `cp3.txt` |
| | B | after `nodetool compact` | 1 Data.db, **4,241,517,401 B**; **no `Level:` line was logged after the major compaction** before the node stopped (last TRACE 23:21:49, compaction ended 23:24:10) — gap, see run Bs | `B/readings/compacted.txt`, `level-lines.txt` |
| | B | peak `du` | 8,629,795,804 B (2.00 × final live) | `B/readings/du.log` |
| `N` (F=2; L0 max 73,819,750; L5 max 2,362,232,000; L6 max 4,724,464,000) | C | stress errors | 0 / 0 / **58** (phase 3: all `WriteTimeoutException` / `OperationTimedOutException`, with commit-log sync stalls "average duration 2642.92 ms … exceeded … by 7549.53 ms" in `system.log`) | `C/readings/stress-ph3.txt`, `C/readings/system.log.gz` |
| | C | live 1 M / 2 M / 4 M / compacted | 1,078,613,061 / 2,157,803,742 / 4,317,813,583 / 4,319,455,787 B (1 : 2.00 : 4.00 : 4.00); vs A +0.04 / −1.80 / −0.86 / 0.00 % | `C/readings/cp*.txt`, `compacted.txt` |
| | C | SSTables above L0 max during writes | at 1 M: 333,437,267 / 125,731,328 / 600,574,515 B in `index: 1, 3, 4`; at 4 M a 3,197,677,603 B SSTable in `index: 6 (2.2–4.4 GiB)` | `C/readings/cp1.txt`, `cp3.txt` |
| | C | after `nodetool compact` (+ level poke, deviation 1) | 1 Data.db, **4,241,796,042 B**; TRACE 23:43:28 and 23:43:45 `index: 0 … 0 sstables` and `index: 6, min: 2.200 GiB, max 4.400 GiB, 1 sstables` | `C/readings/compacted.txt`, `poke.txt` |
| | C | peak `du` | 8,631,595,907 B (2.00 × final live) | `C/readings/du.log` |
| `T4` + guardrail (2 GiB × 50 %, PasswordAuthenticator, `stressuser` not superuser) | P | stress, 4 M writes as `stressuser` | **Total errors 2,944,109** of 4,000,000; 1,055,891 accepted; every error message is `Guardrail replica_disk_usage violated: Write request failed because disk usage exceeds failure threshold` | `P/readings/stress-P.txt`, `P-driver.log` (`LIST ROLES`: `stressuser | False`) |
| | P | server log | 23:45:47 `41%(Stuffed)`; **23:45:58 `Local data disk usage 51%(Full) exceeds failure threshold of 50%, will stop accepting writes`**; 23:46:08 first `Write request failed` (stress began 23:45:12) | `P/readings/guardrail-lines-from-rolled-log.txt` |
| | P | `du` keyspace1 every 30 s | 0.64 → 0.91 → 1.18 GB, then **flat at 1,102,811,927 B** from +152 s to +1565 s (end of writes); 1,139,543,059 B after the final flush | `P/readings/du.log` |
| | P | final live | 1,139,515,436 B, 1 SSTable | `P/readings/P-final.txt` |
| `T16` (repeat with the level poke, deviation 2) | Bs | stress errors; live 1 M / 2 M / 4 M / compacted | 0 / 0 / 0; 1,079,017,073 / 2,158,093,310 / 4,316,260,561 / 4,319,436,285 B (B: 1,079,019,170 / 2,158,076,093 / 4,316,292,120 / 4,319,177,114) | `Bs/readings/cp*.txt`, `compacted.txt`, `stress-ph*.txt` |
| | Bs | after `nodetool compact` + poke | 1 Data.db, **4,241,776,542 B**; TRACE 00:25:16 and 00:25:29 `index: 0, … max 966.400 MiB, 0 sstables` and `index: 1, min: 966.400 MiB, max 15.100 GiB, 1 sstables` | `Bs/readings/compacted.txt`, `poke.txt` |
| all | A, B, C, Bs, P | table options | `scaling_parameters` T4 / T16 / N / T16 / T4, each with `flush_size_override 64MiB`, `base_shard_count 1`, `sstable_growth 1`, `compression enabled false` | `*/readings/table-options.txt` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. The probe ran the real `getMaxLevelDensity`/`getBaseSstableSize` with flush 1 MiB (B2a mocks); the
   largest SSTable (2^62 B) exceeded every L0 max by ~4e12× [observed: `run1/unit/unit-probe-lines.txt`, `maxDensity`]; the test
   passed with no exception [observed: `run1/unit/u2-antlog-summary.txt`].
2. **Readings** — every number equals B2f once Java's double printing is taken into account (D1) [observed: probe lines;
   inferred: `harness/predict_unit.py` + the as-double comparison done in this session]. No outlier.
3. **Matched row** — B2g row 1, "`placed`=63 and bytes equal to the input for all W; levels count as predicted (43/22/11,
   including >32); `violations=0`; control pick 12 vs 8" [observed: `PROBE-SUM` and `CONTROL` lines].
4. **Excluded rows** — missing SSTable / exception / stuck at 32: placed 63/63 and 43 levels for F=2 [observed]; bytes differ by
   W: equal for all W [observed]; `violations>0`: 0 [observed]; control pick 12 for both: 12 vs 8 [observed]; boundary never
   reached: maxDensity 2^62 ≫ L0 max [observed].
5. **Observed vs. inferred** — inferred only: that the printed doubles equal the B2f integers (checked as doubles).
6. **Deviations and gaps** — D1 (extraction), unit tier restarted. The unit tier measures the check's operand, not real bytes
   (named in B2d).
7. **Core question** — at both comparison sites (`:473` for L0, `:488` for on-demand levels) an SSTable at or above a level's
   `max` is only moved to the next level, opened on demand without bound (43 levels > `MAX_LEVELS` for F=2); nothing is
   dropped, refused or resized, and placed bytes are identical for every F, while the same harness does show a binding cap
   (`max_sstables_to_compact` 12 → 8). `Level.max` classifies; it caps nothing.

**Conclusion (unit, one line):** B2g row 1 — **confirmed** (claim held: `Level.max` does not cap).

**Cluster tier**

1. **Validity** — valid. Each run's `table-options.txt` shows the intended `scaling_parameters` with the fixed flush size,
   one-shard mode and compression off [observed]; yaml diffs show the B3a/B3b settings [observed: `*/readings/yaml-diff.txt`];
   the JVM had `-Xms2G -Xmx2G` (and the monitor interval in P) [observed: `*-driver.log`]. The limit was passed: the compacted
   4.24 GB SSTable is above T4's L2 max (3.33 GB), T16's L0 max (1.01 GB) and N's L5 max (2.36 GB) [observed: Data.db sizes].
   Every checkpoint was quiescent before its reading (`QUIESCENT after 12–88 s`) [observed: driver logs].
2. **Readings** — C phase 3 had 58 write errors, all timeouts during commit-log sync stalls [observed: `C/readings/stress-ph3.txt`,
   `system.log.gz`]; C's final live bytes equal A's to 11.5 KB (0.0003 %), so the timed-out writes were applied
   [inferred: equality of live bytes]. B logged no level line after its major compaction (gap, closed by Bs). Early
   compactions report output below input (A's first: 230.334 MiB → 193.925 MiB) — every run uses the same workload, and the
   final live bytes agree across F, so this does not bear on the comparison [observed: `A/readings/compaction-lines.txt`;
   cause not investigated].
3. **Matched row** — B3g row 1, "A and B [and C, AM3]: 0 errors, live ≈ 1:2:4 with checkpoints, A≈B; single compacted SSTable
   above lower level maxes, in level 3 (T4) / 1 (T16) [/ 6 (N)]; P: errors and plateau near 1 GiB":
   - errors: A, B, Bs 0; C 58 timeouts, not tied to a level boundary (AM7) [observed];
   - live 1 : 2.00–2.04 : 4.00–4.04, compacted 4.32 GB in every run; B and C within 1.8 % of A at every checkpoint and within
     0.01 % after `compact` [observed: cp files];
   - one Data.db of 4.24 GB per run: T4 `index: 3` (3.1–12.4 GiB) [observed: A]; T16 `index: 1` (966.4 MiB–15.1 GiB)
     [observed: Bs; inferred for B from the same size and boundaries]; N `index: 6` (2.2–4.4 GiB) [observed: C]; L0 shows
     0 sstables in each [observed];
   - P: 2,944,109 guardrail errors, `Full` at 51 %, `du` flat at 1.10 GB for 23 min while writes continued, final live
     1.14 GB [observed: P files].
4. **Excluded rows** — "live plateaus at a level max / writes fail when an SSTable crosses one": no write error names a level
   or compaction; live grew to 4.3 GB past every crossing (e.g. A's 251 MB and 392 MB SSTables above L0 max at 1 M rows)
   [observed]. "Major compaction split just under a level max": one 4,241,784,509 / 4,241,517,401 / 4,241,796,042 B file
   [observed]. "Live differs systematically with F (>10 %)": ≤ 1.8 % at checkpoints, 0.01 % compacted [observed]. "Data never
   exceeded the boundary": exceeded in every run [observed]. "P shows no errors and no plateau": errors and plateau present
   [observed].
5. **Observed vs. inferred** — (a) C's 58 timeouts were applied writes (from byte equality); (b) B's compacted SSTable sat in
   `index: 1` (observed in Bs, inferred for B); (c) the empty intermediate levels (e.g. A's L1–L2) exist and are empty, from
   the occupied index and AM8's code reading.
6. **Deviations and gaps** — (1) **level poke:** in C and Bs, `nodetool enableautocompaction keyspace1 standard1` was called
   after `compact` returned, only to make `formLevels` run and log (`ColumnFamilyStore.java:3013-3016` → `submitBackground`);
   it changes no data or option (autocompaction was already on); A logged its post-compaction levels on its own. (2) **Run Bs:**
   B was repeated with the poke because B's post-compaction TRACE was missing; Bs matches B's readings within 0.01 % and is
   used only for the level index. (3) D2 restart of the cluster tier. (4) P's `guardrail-lines.txt` is empty because
   `system.log` rolled at UTC midnight before the grep; the lines were taken from the rolled file
   (`P/readings/guardrail-lines-from-rolled-log.txt`). (5) Stress reports "error-lines" counts that include its own interval
   header lines; the error reading is "Total errors" and the message classification. (6) Swap was on (8 GiB, 1.3 MiB used
   at start); memory was not measured, so this does not affect the disk readings.
7. **Core question** — usage did not follow `Level.max`: with level boundaries differing by ~5× (T4 vs T16 at L0) and ~14×
   (N vs T16), the same 4 M rows gave the same live bytes at every checkpoint (≤ 1.8 %) and the same 4.24 GB final SSTable,
   which UCS simply filed in a higher, on-demand level (3 / 1 / 6) above every lower level's max; no write was refused for
   it. Under the same workload and instruments a known disk cap (the data-disk-usage guardrail) refused 2.94 M writes and held
   `du` flat at 1.10 GB, so the setup can show a cap. `Level.max` does not cap disk usage.

**Conclusion (cluster, one line):** B3g row 1 — **confirmed** (claim held: `Level.max` does not cap).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `unit-probe-lines.txt` (`maxDensity`, 63/63), `u2-antlog-summary.txt` (2 run, 0 fail); `*/readings/table-options.txt` (T4/T16/N/T16/T4 + fixed options), `yaml-diff.txt`, driver logs (`-Xmx2G`, `QUIESCENT`) re-read |
| 2. Readings | yes | C's 58 errors re-read in `C/readings/stress-ph3.txt` (all timeout classes) and the commit-log WARN lines in `C/readings/system.log.gz`; B's missing post-compaction TRACE confirmed in `B/readings/level-lines.txt` (last 23:21:49) |
| 3. Matched row | yes | live values, Data.db sizes and TRACE indexes re-read from `A/B/C/Bs/readings/{cp1,cp2,cp3,compacted}.txt`; P from `stress-P.txt`, `du.log`, `P-final.txt`, rolled-log guardrail lines |
| 4. Excluded rows | yes | each refuted/not-confirmed row of B2g/B3g has an observed reading against it (§4.2 part 4) |
| 5. Observed vs. inferred | yes | three inferred statements; none is needed for the verdict: (a) C is excluded from the error criterion only by AM7's classification, and A/B/Bs alone already have 0 errors; (b) B's index is observed in Bs on the same data size; (c) the code reading is the trace's own |
| 6. Deviations and gaps | yes | poke and Bs change no data; Bs agrees with B within 0.01 % |
| 7. Core question | yes | the B3g/B2g logic (flat across ≥ 3 knob values + a positive control that moves) answers "does the constraint cap usage": no |

### 5.2 Run 2?

**No** — 2026-12-02. Both verdicts rest on observed readings that match the frozen predictions; the result neither refutes
the case nor confirms a bypass; the one inferred placement (B) was observed directly in the repeat Bs.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap; unit and cluster tiers both
Confirmed).

**Claim tested (B1):** `Level.max`, the level maximum density set from `scaling_parameters` at `UnifiedCompactionStrategy.java:564`,
does **not** bound the size, density or total on-disk bytes of a table's SSTables; an SSTable above a level's max is placed in a
higher, on-demand level, with no rejection or split; total live bytes follow the data written, independent of F, while a known
disk cap visibly stops growth under the same workload.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 (63/63 placed, bytes equal for F = 2/4/16, 43/22/11 levels incl. > 32, violations 0; control pick 12 → 8) | does not cap | run 1 + self-check | 2026-12-02 |
| Cluster | **Confirmed** — B3g row 1 (T4/T16/N: live 1:2:4 and equal within 1.8 %, one 4.24 GB SSTable in level 3/1/6 above all lower maxes, no level-related errors; P: 2.94 M guardrail rejections, `du` flat at 1.10 GB) | does not cap | run 1 + self-check | 2026-12-02 |

**Per constraint (`mixed ×2`):** this file judges one pair, `scaling_parameters` → `Level.max` (both comparison sites `:473`
and `:488` behave as classification only, §4.1). The option's other pair in the index row (`threshold`, `:561-562`) belongs to
sibling order 237 and has no verdict here.

**Positive control:** unit — `max_sstables_to_compact` 1000 → 8 changed the pick from 12 to 8 on the same mocks and strategy;
cluster — the data-disk-usage guardrail (2 GiB × 50 %, non-superuser) refused 2,944,109 of 4,000,000 writes and held
`du` at 1,102,811,927 B (`P/readings/`).

**Feedback filed:** section D of `case-amended.md` (outside the repo; this agent does not edit the repo). Amendments AM1–AM8,
D1, D2 (dated 2026-12-02) are in `case-amended.md`. Versions: frozen after the audit `550a0645…`; with D1 `35877a02…`; with D2 (the
version the cluster tier ran on) `54d795fd…`; with section D filled, final sha256 **`d077f1d9520d6a40c166d54e884c71485e8b53352d61c0950a68a9a60f36ff15`** (for `_INDEX.md` §4).

**Left on pc72:** `/mydata/jingsong-cass-s4/o238/` (7.8 MB: harness, driver logs, readings, small node logs); source copies, data,
commit logs and gc logs deleted; no process left; ports free; `NODE-LOCK` released.
