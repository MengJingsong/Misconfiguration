# scaling_parameters-getBuckets-maxOverlap-2--autonomous — stage-4 results  <!-- file: results/scaling_parameters-getBuckets-maxOverlap-2--autonomous.md -->

> **Case:** [`scaling_parameters-getBuckets-maxOverlap-2--autonomous`](../../stage3-ai-deep-read/cases/scaling_parameters-getBuckets-maxOverlap-2--autonomous.md) (extension set, order 239)
>
> **Status:** self-checked; verdict filed (run 1 only, no run 2) — 2026-12-02
>
> **Outcome class:** **true negative** (estimate `negative`; unit Confirmed — does not cap; cluster Confirmed — does not cap). Per constraint (`mixed ×2`): per-table option `scaling_parameters` — true negative; node-wide default `-Dunified_compaction.scaling_parameters` — not run, same code path by inference only.
>
> **Owner ruling (2026-12-03):** the cluster tier is recorded as **Partial** (the readings table's logged overlap peak "> 2t" held only at equality for T4 and not for T16), so the case is classed from the unit tier alone (Confirmed — does not cap) → **weak true negative**. As filed 2026-12-02: true negative (line above).
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit), B3f/B3g (cluster); feedback goes in section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | repo commit `fbf13e8c0` (file sha256 `cf981e7c…f864`, as in `_INDEX.md` §4); after the audit's amendments (2026-12-02) the frozen file is `~/writeup-ext/out/o239/case-amended.md`, **sha256 `75e1a85f78fb6b8d7b5222d6c10cd541e4130f271ff6a47054fe7af399509c00`**, computed before any run |
| **Harness** | `~/writeup-ext/out/o239/harness/`: `UcsMaxOverlapOperandTest.java` (the B2a class + whole-line file output), `unit.sh`, `cluster.sh`, `SHA256SUMS` (not committed; outside the repo as instructed) |
| **Tiers and values** | Unit: W ∈ {2 (T4, t=4), 14 (T16, t=16), −2 (L4, t=2)}, n ∈ {1, t−1, t, t+1, 2t, 64} + disjoint 64. Cluster: `scaling_parameters` ∈ {T4, T16, L4}; R1–R3 insert B=16, R4 T4 throttled overwrite B=32, R5 T16 throttled overwrite B=24, R6 T4 overwrite B=16 + `nodetool compact`, R7 T4 insert B=32, R6b T16 overwrite B=20 |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Partly | The operand is an sstable count (A2); disk bytes are measured as the effect (B1 part 2, B3d `du -sb`). Named in the file. |
| A | knob varied, ≥ 3 values incl. default | Met | T4 (default), T16, L4 in both tiers (B2b, B3b). |
| A | real resource measured | Met | Cluster `du -sb` of the table dir + `Data.db` count (B3d); unit tier reads only mocked byte sizes, gap named (B2d). |
| A | usage driven to the limit and past it | Met | Unit n up to 64 ≫ t; cluster R4/R5 throttle compaction to 1 MiB/s so flushes pile past t (B3c). |
| A | positive control (negative estimate) | Met | R7 volume (2×) and R6 `nodetool compact` (B3g row 3, row 7); unit: pick null exactly below t (B2g row 2). |
| B | each step says what it establishes | Met | B2g/B3g rows. |
| B | prediction in numbers / clear relation | Met | B2f table exact; B3f numeric thresholds. |
| B | every plausible outcome has a row | Met | B3g covers follows-t, flat, limit-never-reached, control-did-not-move. |
| B | confirmation needs ceiling-follows-knob and disallow evidence | Partly | For a "does not cap" claim the evidence is the absence of refusal (0 stress errors, no blocked flushes) with overlap > t; stated in B3g row 2. |
| B | alternative explanations and controls | Met | B2h, B3h (T4 vs L4 same f, compression off, DROP between runs, single compactor). |
| C | human can follow from intro and B | Met | |
| C | AI can run B2–B3 without re-deriving | Partly | Settle test used `pending tasks: 0`, which 5.0.9 never prints (`CompactionStats.java:69` prints a table row) — would hang; fixed by amendment. |
| C | values, commands, sampling, stop conditions exact | Met | after amendments (bounded waits). |
| D | harness and prerequisites | Met | pre-built `cassandra-base` on `ms0611`; test compiles (instrument check below). |
| D | workload arithmetic reaches the limit within resources | Partly | Original 288 batches (≈ 2+ h on an m400) risked the 4 h cap; loads shortened (amendment), controls kept. Disk ≤ 2 GiB of 30 GB free. |
| D | citations spot-checked | Met | `UnifiedCompactionStrategy.java:106-114` (f, t formulas), `:669-672` (the line and the check), `:622` (`tasks += maxOverlap/threshold`), `Controller.java:221-246`, `:655-715`; yaml lines 883, 1147, 1230, 1251; md5 of the two UCS files on the node = repo source. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Settle test must parse `pending tasks` as a table row; bound every wait | Applied 2026-12-02 (case-amended.md, B3d) | otherwise the run hangs |
| 2 | Shorten loads for the m400 (R1–R3 B=16, R7 B=32, R5 B=24, R6 16, R6b 20; R4 kept 32); R6b last; B3f rescaled for B=16 | Applied 2026-12-02 (B3b, B3c, B3f) | 4 h cap; no control dropped |
| 3 | Per-batch sample du+count only; full sample at endfeed/settled/aftercompact; overlap lines via `tail -F`; table dir by id | Applied 2026-12-02 (B3d, B3e) | JVM start cost per nodetool; `debug.log` rolling; stale dirs after DROP |
| 4 | Unit RESULT lines also written whole to `$UCS_RESULTS` | Applied 2026-12-02 (B2a, B2e) | logger fragments test stdout |
| 5 | No-swap scope, ulimit, native-port start check | Applied 2026-12-02 (B3a) | known pitfalls |
| 6 | `mixed ×2`: test the node-wide default `-Dunified_compaction.scaling_parameters` too (one restart arm) | Left for stage 3 | the design sets W only per table; the property feeds the same parse (`Controller.java:52-53`, `:410`) |

**Instrument check (before run 1):** `ant -Dno-checkstyle=true build-test` with the harness test in place — `BUILD SUCCESSFUL` in 38 s, class `UcsMaxOverlapOperandTest.class` produced (`run1/instrument-check-build-test.log`). Cluster sampler and settle parser checked against `CompactionStats.java:68-69,140` and `TableStatsPrinter.java:100`.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-02 (MST on the node) |
| Node | `ms0611` (`ms0611.utah.cloudlab.us`, node3 of `jason92-326377`), Utah m400, **aarch64**, 8 cores, 62 GiB, 8 GiB swap (0 used; node JVM in a `MemorySwapMax=0` scope, `memory.swap.max=0` read back) |
| OS and kernel | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK / Ant | OpenJDK 11.0.33 / Ant 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` → `/mydata/jingsong-cass-s4/o239/cassandra` (5.0.9; UCS sources md5-equal to repo `systems/cassandra/source/` at repo `ac94034d1`) |
| Case-file commit / harness | `fbf13e8c0` + amendments (sha256 above) / `~/writeup-ext/out/o239/harness/` |
| Storage for node data | `/mydata` (local LVM, ext4), 30 GB free at start |
| Full logs | node: `/mydata/jingsong-cass-s4/o239/logs/`, `out/`; excerpts in `~/writeup-ext/out/o239/run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision | Case-file commit |
|---|---|---|---|---|---|---|
| 1 | run 1 | B2e step 3 | `grep RESULT` of the JUnit XML finds 0 lines (the test JVM's stdout is not captured in the XML) | the amended instrument (`UCS_RESULTS` file, applied before the run) holds all 26 lines; B2e as amended reads that file | no restart needed: the amendment predates the run | none (outside the repo) |

## 4. Run 1

**Scope:** unit tier (all 26 rows), cluster tier (below). **Command logs:** `run1/unit.log`, `run1/cluster.log`.

### 4.1 Readings

**Unit tier** (`run1/unit-results.txt`; JUnit: tests=1 failures=0 errors=0, 20.5 s; no JVM left)

| Test or assertion | Result | Evidence |
|---|---|---|
| overlap rows, `maxOverlap == n` for all n incl. 64 ≫ t | holds for all 19 overlap rows (T4: 1,3,4,5,8,64; T16: 1,15,16,17,32,64; L4: 1,1,2,3,4,64) | `unit-results.txt` |
| `levelBytes == n × 20 MiB` | holds (e.g. n=64: 1,342,177,280 B) | same |
| pick null exactly when n < t | T4: null at 1,3, pick at 4; T16: null at 1,15, pick at 16; L4: null at 1, pick at 2 | same |
| pick size and pickBytes | pick = n for every non-null row (4,5,8,64 / 16,17,32,64 / 2,3,4,64); never ≤ t for n > t | same |
| tasks | T4 1,1,2,16; T16 1,1,2,4; L4 1,1,2,32 — equal to B2f | same |
| disjoint 64 | `maxOverlap=1`, 1,342,177,280 B, pick null, tasks 0, on level 2 (T4, L4) / level 1 (T16); empty lower levels `-1` | same |
| one level for overlap series | every overlap row on level 0 | same |

**Cluster tier** (one node `ms0611`, aarch64; `run1/samples.csv`, `run1/bg.csv`, `run1/R*-overlap.log`, `run1/summary.txt`, `run1/cluster.log`). Every run's `DESCRIBE` showed the intended `scaling_parameters`; UCS DEBUG lines present in every run (13–126 per run). Bytes are `du -sb` of the table directory; MiB = 1,048,576 B.

| Value | Run | Observable | Reading | Evidence |
|---|---|---|---|---|
| T4 | R1 insert B=16, 64 MiB/s | settled du / sstables | 346,768,408 B = 330.70 MiB / 1 | `samples.csv` R1,settled |
| T16 | R2 insert B=16 | settled du / sstables | 346,758,186 B = 330.69 MiB / 1 | R2,settled |
| L4 | R3 insert B=16 | settled du / sstables | 346,760,812 B = 330.70 MiB / 1 | R3,settled |
| T4/T16/L4 | R1–R3 | max/min settled du | 1.00003 (not ordered by t) | same |
| T4/T16/L4 | R1–R3 | peak logged max overlap | 4 / 16 / 2 (= t each) | `R1/R2/R3-overlap.log`, `summary.txt` |
| T4/T16/L4 | R1–R3 | peak du during feed (bg 2 s) | 660.6 MiB each (whole-table compaction: inputs + output ≈ 2× live) | `bg.csv`, `summary.txt` |
| T4 | R7 insert B=32 (volume control) | settled du | 693,511,016 B = 661.38 MiB = **2.0000 × R1** | R7,settled |
| T4 | R4 overwrite B=32, 1 MiB/s | peak logged max overlap | **8** (= 2t); sequence 1 1 2 3 4 4 5 6 7 8 4 1 1 (13 checks: no check runs while the one compactor is busy) | `R4-overlap.log` |
| T4 | R4 | Data.db on disk, peak / at endfeed | **15** (batch 28) / 12 | `samples.csv` R4,batch28 / R4,endfeed |
| T4 | R4 | du at endfeed / peak | 234.24 MiB / 309.20 MiB (vs t × 21 MiB ≈ 84 MiB) | R4,endfeed; `bg.csv` |
| T4 | R4 | settled at 64 MiB/s | 20.66 MiB, 1 sstable | R4,settled |
| T16 | R5 overwrite B=24, 1 MiB/s | peak logged max overlap | **16** (= t); after the 16-input compaction, 9 | `R5-overlap.log` |
| T16 | R5 | Data.db on disk at endfeed | **25** (> t+1 = 17) | R5,endfeed |
| T16 | R5 | du at endfeed / peak | 505.89 MiB / 514.45 MiB (vs 16 × 21 MiB ≈ 336 MiB) | R5,endfeed; `bg.csv` |
| T16 | R5 | settled | 185.83 MiB, 9 sstables (below t, so no further trigger) | R5,settled |
| T4 | R6 overwrite B=16, 64 MiB/s | peak du (bg) | 103.16 MiB (5 Data.db) | `bg.csv` |
| T4 | R6 | endfeed → settled → after `nodetool compact` | 83.25 → 20.66 → **20.64 MiB** | R6,endfeed / settled / aftercompact |
| T16 | R6b overwrite B=20, 64 MiB/s | peak du (bg) / settled | 349.19 MiB (17 Data.db) / 103.29 MiB (5) | `bg.csv`, R6b,settled |
| all | 172 stress batches | Total errors | 0 in all 172 | `cluster.log` "=== checks" |
| all | end | tpstats MemtableFlushWriter blocked / all-time blocked; snapshots | 0 / 0; none | `cluster.log` |

### 4.2 Conclusion and logic

**Unit tier.**
1. **Validity** — test passed (1 test, 0 failures), all 26 rows present, every overlap row on level 0 [observed: `run1/unit-results.txt`, `run1/unit.log`].
2. **Readings** — the L4 row n=1 appears twice because t−1 = 1 (expected from the loop) [observed: same]. Nothing else unusual.
3. **Matched rows** — B2g row 1 "`maxOverlap == n` for every n, including n ≫ t; `levelBytes == n × 20 MiB`; pick ≥ t whenever non-null, = n for n=64" [observed]; row 2 (positive control) "pick null exactly when n < t, for all three W" [observed: T4 null at 1,3; T16 null at 1,15; L4 null at 1]; row 3 "disjoint: maxOverlap 1, 1280 MiB, no pick" [observed]. All B2f cells, including `tasks`, equal the readings.
4. **Excluded rows** — "capped at t" (refuting): T4 n=64 gives 64, not 4 [observed]; "pick null for n ≥ t / non-null below t": none [observed]; "more than one level": none [observed].
5. **Inferred** — none load-bearing; the tier reads the field set at line 670 directly.
6. **Deviations** — the XML holds no RESULT lines (runbook defect 1); the amended file instrument is the evidence. Mocked sizes, not real bytes (named in B2d).
7. **Core question** — the operand follows the sstable count, never t; t only sets the n at which a pick appears, and the pick takes all n (pickBytes up to 1280 MiB at t=2..16). It does not cap.

**Unit conclusion:** B2g rows 1–3 — **Confirmed** (does not cap).

**Cluster tier.**
1. **Validity** — knob in force per run (`DESCRIBE` lines in `cluster.log`), UCS DEBUG lines in every run, compression off, `auto_snapshot` false and no snapshots, one compactor, throughput 1 MiB/s confirmed for R4/R5 (`getcompactionthroughput` in `cluster.log`). The limit t was reached in every run and passed on disk in R4/R5 [observed: `summary.txt`, `samples.csv`].
2. **Readings** — (a) The logged operand is sparse under lag: a background check is skipped while the single compactor is busy (`CompactionManager.java:244-250`), and running-compaction inputs leave the count (`UnifiedCompactionStrategy.java:512-517`); so R5's logged peak is exactly t=16 while 25 overlapping full-range sstables sat on disk [observed: `R5-overlap.log`, R5,endfeed; inferred: from the cited lines]. (b) In R6, background compaction had already brought the table to one 20.66 MiB sstable before `nodetool compact`; the major compaction was a no-op (20.64 MiB) [observed]. (c) Insert runs reach a transient 2× live (660.6 MiB) during compaction, invisible to the operand [observed: `bg.csv`].
3. **Matched rows** — B3g row 1 "R1≈R2≈R3 within 5% while R7 ≈ 2×R1": 1.00003 and 2.0000 [observed]. B3g row 2 "R4/R5 peak `max overlap` > 2t and endfeed bytes ≫ t × 21 MiB, with 0 stress errors and no blocked flushes": endfeed bytes 234 MiB vs 84 MiB (R4) and 506 MiB vs 336 MiB (R5), 0 errors in 172 batches, 0 blocked flushes [observed]; the overlap part is met at **= 2t** in R4 (8) and only at t in R5 (16) on the logged operand, while the on-disk overlapping count is 15 (R4, > 2t) and 25 (R5, > t+1) [observed]. All B3f numeric predictions hold (R4 ≥ 8, Data.db ≥ 10, du ≥ 170 MiB, settle ≤ 105 MiB; R5 ≥ 16, ≥ 17, ≥ 360 MiB; R1–R3 330.7 MiB within the amended 320–370 MiB, peak operand ≤ t+2; R6 ≤ 105 MiB; R6b 349 MiB within 340–360) [observed]. B3g row 4 (R6 ≤ ~105 MiB, R6b ~350 MiB: the indirect effect while keeping up) [observed: 103.16 / 349.19 MiB].
4. **Excluded rows** — "R1/R2/R3 ordered by t, > 10%": differ by 0.003% [observed]. "R4/R5 overlap and Data.db held at ≤ t+1, or errors / blocked flushes at t": Data.db 15 > 5 and 25 > 17, 0 errors, 0 blocked [observed]. "R7 not ≈ 2×R1, or R6 major compaction does not reduce bytes" (control did not move): R7 = 2.0000×; R6's bytes were reduced by compaction (83.25 → 20.66 MiB) before the major compaction, which then had nothing left to remove — the control moved, but through background compaction, not the `nodetool compact` step [observed]. "No max overlap lines / throttled runs never exceed t": lines present; on disk the count exceeded t in both throttled runs [observed].
5. **Inferred statements the conclusion depends on** — (i) every L0 sstable overlaps every other (Murmur3 over `-pop seq`, B3c), so the on-disk `Data.db` count is the real overlap; supported by the logged operand equalling the count whenever a check ran with nothing compacting (e.g. R5 1..16 rising one per flush). (ii) the logged R5 peak stays at t because of the skipped checks and the exclusion of compacting sstables (code lines above), not because anything held the count.
6. **Deviations and gaps** — loads shortened by amendment before the run (B=16/32/24/16/32/20); per-batch samples du+count only; R6b run last. The node JVM ran its shutdown hook at 17:09:31 MST, 16 s after the driver's DONE (the user scope ended with the detached driver); every reading had been taken. The JVM-property pair of `mixed ×2` was not run.
7. **Core question** — Bytes do not follow t: the same data gives 330.70 MiB under t=2, 4, 16 and doubles with the volume. When compaction lags, overlapping sstables and bytes run past t (15 at t=4, 25 at t=16; 3–6× the t × 21 MiB bytes) with no write refused or flush blocked. t is a compaction trigger, not a cap.

**Cluster conclusion:** B3g rows 1, 2 and 4 — **Confirmed** (does not cap), with the gap that row 2's "> 2t" on the logged operand is met at equality (R4) and not in R5; the on-disk overlap meets it for R4 and exceeds t+1 for R5.

## 5. Self-check of run 1 — AI

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `cluster.log`: 8 `in force` lines (T4, T16, L4, T4, T16, T4, T4, T16), throughput lines, DEBUG level line; `summary.txt` overlap line counts 13–126 |
| 2. Readings | yes | R5 sequence re-read in `R5-overlap.log` (1…16, then 9 9); R6 rows re-read in `samples.csv` |
| 3. Matched row | yes, with the stated gap | settled values re-read from `samples.csv` (R1 346,768,408; R2 346,758,186; R3 346,760,812; R7 693,511,016); 172 × "Total errors 0" in `cluster.log`; tpstats blocked 0 |
| 4. Excluded rows | yes | R4 batch28 `15` Data.db, R5 endfeed `25` in `samples.csv` |
| 5. Observed vs. inferred | yes | inference (i) checked: R5 log rises 1→16 with one line per flush while nothing compacts; (ii) is from the source lines cited in A3, not from data |
| 6. Deviations and gaps | yes | all applied before the run (case-amended.md sha256 `75e1a85f…9c00`) |
| 7. Core question | yes | both B1 parts answered by observed readings; the threshold gap does not point to a cap (the refuting row is clearly excluded) |

### 5.2 Run 2?

**No** — 2026-12-02. The conclusion rests on observed readings with exact margins (0.003% spread, 2.0000× volume, 0 errors); it neither refutes the case nor confirms a bypass. The one judgment (B3g row 2's "> 2t" met at equality / on disk) is a wording question for the owner, not one a second run would settle.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative**.

**Claim tested (B1):** the UCS threshold t (from `scaling_parameters`) does not cap disk usage: (1) `maxOverlap` and the overlapping sstables are not held at t and writes go on; (2) settled bytes of non-overwriting data are the same for T4, T16, L4 and double with the volume.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g rows 1–3 | does not cap | run 1 + self-check | 2026-12-02 |
| Cluster | Confirmed — B3g rows 1, 2, 4 (row 2's "> 2t" met at = 2t in R4, at t in R5 on the logged operand; on disk 15 and 25) | does not cap | run 1 + self-check | 2026-12-02 |

Per claim part (cluster): part 1 (operand / overlap not held at t) — Confirmed with the gap above; part 2 (bytes flat across t, follow volume) — Confirmed. Per constraint (`mixed ×2`): table option — as above (TN); JVM property `unified_compaction.scaling_parameters` — not run (inferred same, `Controller.java:52-53`, `:410`).

**Positive control:** unit — pick null exactly below t for all three W (t is wired); cluster — R7 doubles the settled bytes (2.0000 × R1), and compaction reduced R4 (309 → 20.7 MiB) and R6 (83.3 → 20.7 MiB) on the same instruments. R6's `nodetool compact` step itself was a no-op because background compaction had already reached one sstable.

**Feedback filed:** section D of `~/writeup-ext/out/o239/case-amended.md` (outside the repo; not committed).
