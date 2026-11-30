# mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit--autonomous — stage-4 results  <!-- file: results/mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit--autonomous.md -->

> **Case:** [`mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit--autonomous.md) (Jingsong's queue, order 45; `MapTask.java:1775`, `if (totalIndexCacheMemory >= indexCacheMemoryLimit)` in `MapOutputBuffer.spillSingleRecord`)
>
> **Status:** verdict filed (2026-11-29): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — does not cap** (row U5); cluster **Confirmed — does not cap** (row K6)
>
> **Outcome class:** **true negative** — stage-3 estimate `negative` against the stage-4 effect `does not cap` at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4 and A8/A9; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-11-29). Paths below are relative to
`~/writeup-hadoop/out/o45/`: `run1/` holds the small logs copied off the node, `harness/` the instruments,
`case-amended.md` the case file with the dated amendments A1–A9 and section D. A stopped attempt of 2026-11-25 left a run
folder on `pc82` (moved aside to `…-run1-partial-2026-11-25`) and drafts in `partial-2026-11-25/`; none of it is used as a
reading. Its instruments were reviewed and reused as the basis of this harness (changes: sampler timeout, C5 gate, classpath
check); the audit, amendments and freeze below are new.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `20a31663b`; the case file was last changed in `cd9e1cded`; as filed, sha256 `e25b788f6bafc6a705491a2dcdf67a630a309ef89111a568c0f18fcfc83ceb4c` (= `_INDEX.md` §4). **Frozen version (after amendments A1–A9, 2026-11-29 18:28:52 MST = 20:28:52 EST, before any reading): sha256 `0504b914b474829598a525df6c948ee71d27eb0be18a20808e3bf70fb6372832`** (read-only copy `run1/case-amended.FROZEN.md`). Section D was added after the run, so `case-amended.md` now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `ffefe4629530330ad3163d7fa21428961b8c7e59ceae029e58c8cdedfd32231f`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A8, B3g + A9): `d4e4ca5c255d7283cc23fbf986a4a95f272670b4b6ae04e02bfd61fcd69bbe88`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestIndexCacheLimitProbe.java` (B2 + A2, md5 `7d4ef6ec`), `unit-run.sh` (`1b155b67`), `IdxSort.java` (B3 job + A6, `6c217fc9`), `cluster-run.sh` (B3a/B3e + A5–A7, `33e193f6`), `driver.sh` (`62a20239`). Instrument checks before run 1 (18:29–18:30 MST): `unit-run.sh --compile-only` BUILD SUCCESS, test classpath has `slf4j-reload4j-1.7.36` + `reload4j-1.2.22` (so the log4j appender sees `MapTask`/`Merger` lines) (`run1/unit/mvn-test-compile.log`, `run1/unit/unit-run.log`); `cluster-run.sh --compile-only`: `IdxSort.java` compiles against the distribution copy's classpath, jar built. |
| **Tiers and values** | Unit: L = 0 / 100000 / 1048576 (default) / 2147483647 at partitions 1000, control P2000 (L default, partitions 2000), informative arm O (`sortAndSpill` path); 60 records of 1.2 MB with a 1 MiB sort buffer; surefire `-Xmx2048m` ParallelGC. Cluster: C0–C3 = L 0 / 1048576 / 2400000 / 2147483647 with 2000 reduces, C4 = L default with 1000 reduces, C5 (informative, time-gated) = L default, 10000 reduces, `-Xmx128m`; one map of 100 records of 1.2 MB; map `-Xmx820m`. |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-11-29) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: map-task heap held by `SpillRecord`s in `indexCacheList` (`partitions × 24` B each); the disk side (spill-index files, `24p + 8` B) is named. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 0 / 100000 / 1048576 / max; B3b 0 / 1048576 / 2400000 / max. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A7) | As filed the unit tier read the list and the counter only; A2 adds a live class histogram (`SpillRecord` instances after a full GC) and the real backing-array lengths. The cluster tier already used histograms. Gap: the `[B` total cannot be split by owner; bytes = count × array size. |
| A. Core question | usage driven to the limit and past it | Met | Every arm but L = max holds more index bytes (1.44 MB unit, 4.8 MB cluster) than its limit; L = 0 pages out every record. |
| A. Core question | positive control (negative estimate) | Met | B2h/B3h: the collect-phase cache (cached count, spill-index files) follows L on the same workload and instruments; partitions control (P2000, C4). |
| B. Logic | each step says what it establishes | Met | B2h/B3h; A4/A9 map every row to a verdict. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | B2f exact for the list; A3 adds every added observable. B3f's "≈"/"+≤2" made into ranges and the phases defined (A7, A8). |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A9) | Added rows: invalid run, knob not read, phase not sampled, instrument disagreement, control failed, catch-all. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | For a negative claim: the collect-phase ceiling follows L and the disallow branch (`:1776-1781`) is shown by the spill-index files on disk; the merge-phase reload is read directly (list and live objects before/after `flush()`). |
| B. Logic | alternative explanations and their controls | Met | Workload missed the check → `Record too large` count and `numSpills`; instrument blind to index memory → collect phase moves with L; peak follows something else → partitions control. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | `/local/...` paths, `-am install`, `start-dfs.sh` and the job's collect-phase moment had to be fixed for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6, A7) | Fixed arm order, the pause before `flush()`, sampler and phase definitions. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc82` (`node1.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 656 GB free on `/mydata`, 123 GiB available RAM, no Java process; lock taken 18:25:14 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit: 60 × 1.2 MB ≈ 72 MB spills + output per arm, ≤ 2.9 MB of index records in a 2 GiB heap. Cluster: 100 × 1,200,010 B in one 128 MiB block (one split), ≈ 240 MB local per arm, 4.8 MB of index records in 820 MiB; map 1,024 + AM 1,536 MB ≤ 8,192 MB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean) at `MapTask.java:87`, `:954-959`, `:980`, `:988-989`, `:1009-1011`, `:1206-1208`, `:1441-1450`, `:1485-1538`, `:1698-1710`, `:1725-1787` (check at **`:1775`**), `:1873-1888`, **`:1892-1895`** (reload with no limit check), `:1947-1953`, `:2015-2017` (only spill data files deleted), `:2049-2056`, `:800-806`; `SpillRecord.java:49-99`; `MROutputFiles.java:158-176`; `Merger.java:607`; `RandomWriter.java:190-200, 247-278` (key range 0 → no `nextInt(0)`, 100 records, one map, map-only). All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property | A1 (2026-11-29) | `/local/...` does not exist; never install into the shared `~/.m2`; `-DargLine` is ignored. |
| 2 | One fixed-order method; live histogram and real array bytes; `limitRead`; log-event counts; printed readings in place of assertions | A2 | The real resource; direct evidence the knob reached the buffer; all arms run. |
| 3 | Predictions for every added observable | A3 | Decidable before any reading. |
| 4 | Complete B2g with verdict mapping and fixed Effect wording | A4 | Every outcome needs a row; the effect is decided before readings. |
| 5 | Cluster on the node: distribution copy, `--daemon`, no history server | A5 | No SSH to localhost; no build needed. |
| 6 | A pause between the last `map()` and `flush()` (`IdxSort`) | A6 | B3f's collect-phase maximum at L = max exists only after the last spill. |
| 7 | Sampler, timestamps and phases | A7 | "Collect-phase" and "merge-phase" must be decidable. |
| 8 | B3f ranges per arm | A8 | "≈"/"+≤2" must be decidable. |
| 9 | Complete B3g | A9 | Every outcome needs a row. |
| 10 | B1 could say that `totalIndexCacheMemory` is not updated by the reload, so the counter under-reports the merge-phase heap | Left for stage 3 (predicted in A3) | Documentation point. |
| 11 | `mapreduce.task.spill.files.count.limit` is the knob that does bound the merge-phase index heap (indirectly, by failing the task) | Left for stage 3 | Outside this case's knob. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `20a31663b` → `$R/src` |
| Case-file commit / harness | `cd9e1cded` + amendments A1–A9 (frozen sha256 `0504b914…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc82:/mydata/jingsong-s4/mapreduce.task.index.cache.limit.bytes-spillSingleRecord-indexCacheMemoryLimit-run1/logs/` (small logs kept; bulk data deleted) |

## 3. Runbook defects

None. Every step ran as written in the amended file (A1–A9 were made at the audit, before run 1, not as defect fixes).

## 4. Run 1

**Scope:** unit tier, all five main arms plus informative arm O; cluster tier, C0–C4 plus informative C5 (it started before
the 20:00 MST gate). One detached driver (`harness/driver.sh`, PID 1866242, recorded in `/mydata/s4/DRIVER-jingsong-h45.pid`,
exited by itself at 18:41:52 MST). **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`.
Times: unit 18:30:09–18:31:32 MST; cluster 18:31:32–18:41:52 MST (input 18:31:58–18:32:21; C0 18:32:25 … C4 to 18:38:42; C5 18:38:47–18:41:31).

### 4.1 Readings

**Unit tier** — surefire `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit/org.apache.hadoop.mapred.TestIndexCacheLimitProbe.txt`),
JVM `maxMemory=2024275968`, `PS Scavenge`, args `-Xmx2048m -XX:+UseParallelGC` (`run1/unit/idxcap-lines.txt`, line `IDXCAP-JVM`).
All values from the `IDXCAP-INIT` / `IDXCAP,` lines of `run1/unit/idxcap-lines.txt`; per-record lines in `run1/unit/surefire-output.txt.gz`.

| Arm | limitRead / partitionsRead | tooLarge / numSpills / finishedSpill | collect: maxList = preList = preHistoSR | collect: preTotal = maxTotal = preArrBytes | collect: index files (bytes) | after `flush()`: postList / postHistoSR | postArrBytes | postTotal | postFiles | A3 |
|---|---|---|---|---|---|---|---|---|---|---|
| L0 | 0 / 1000 | 60 / 60 / 0 | 0 | 0 | 60 (1,440,480) | 60 / 60 | 1,440,000 | 0 | 60 | all cells exact |
| L100000 | 100000 / 1000 | 60 / 60 / 0 | 5 | 120,000 | 55 (1,320,440) | 60 / 60 | 1,440,000 | 120,000 | 55 | exact |
| L1048576 | 1048576 / 1000 | 60 / 60 / 0 | 44 | 1,056,000 | 16 (384,128) | 60 / 60 | 1,440,000 | 1,056,000 | 16 | exact |
| Lmax | 2147483647 / 1000 | 60 / 60 / 0 | 60 | 1,440,000 | 0 (0) | 60 / 60 | 1,440,000 | 1,440,000 | 0 | exact |
| P2000 | 1048576 / 2000 | 60 / 60 / 0 | 22 | 1,056,000 | 38 (1,824,304) | 60 / 60 | **2,880,000** | 1,056,000 | 38 | exact |
| O (informative) | 1048576 / 1000 | 0 / 102 / 102 | 44 | 1,056,000 | 57 | 102 / 102 | 2,448,000 | 1,056,000 | 58 | as expected (numSpills > 20, maxList ≤ 44, post = numSpills) |

Also: `mergingLines` = 1000 (P2000: 2000); the surefire output holds 300 `Record too large for in-memory buffer` lines (5 × 60);
in L1048576 the per-record lines show the list stop at 44 at record 44 and spill-index files start at record 45
(`IDXCAP-REC,L1048576,44,45,44,1056000,1`); final `file.out.index` 24,008 B (P2000 48,008 B).

**Cluster tier** — one map attempt per arm, `done` once; values from `run1/cluster/*.samples.tsv` with the A7 phases applied by
`harness/analyze.py` (`run1/cluster/analyze-out.txt`), markers from `run1/cluster/clchk.csv` and `run1/cluster/maps/<arm>.map-stderr`,
log counts from `run1/cluster/maps/<arm>.map-syslog.gz`. Input: `RECORDS_WRITTEN=100`, one file of 120,004,676 B in 1 block
(`run1/cluster/randomwriter.log`, `input-fsck.txt`).

| Arm | L / reduces | PAUSE-BEGIN echo (records, limit, reduces) | `Record too large` / `Merging 100 sorted segments` | rows: pause / collect / merge | pause rows SpillRecord | collect max | spill-index files (each) | **merge max** | merge bytes (max × 24 × reduces) | A8 |
|---|---|---|---|---|---|---|---|---|---|---|
| C0 | 0 / 2000 | 100, 0, 2000 | 100 / 2000 | 76 / 108 / 79 | 0–0 | 1 | 100 (48,008) | **101** | 4,848,000 | in range |
| C1 | 1048576 / 2000 | 100, 1048576, 2000 | 100 / 2000 | 77 / 111 / 85 | 22–22 | 23 | 78 (48,008) | **101** | 4,848,000 | in range |
| C2 | 2400000 / 2000 | 100, 2400000, 2000 | 100 / 2000 | 77 / 109 / 80 | 50–50 | 51 | 50 (48,008) | **101** | 4,848,000 | in range |
| C3 | 2147483647 / 2000 | 100, 2147483647, 2000 | 100 / 2000 | 78 / 110 / 82 | 100–100 | 100 | 0 | **101** | 4,848,000 | in range |
| C4 | 1048576 / 1000 | 100, 1048576, 1000 | 100 / 1000 | 77 / 103 / 42 | 44–44 | 45 | 56 (24,008) | **101** | 2,424,000 | in range |
| C5 (informative) | 1048576 / 10000, `-Xmx128m` | 100, 1048576, 10000 | 100 / 10000 | 76 / 162 / 381 | 5–5 | 6 | 95 (240,008) | **101** | 24,240,000 | no row; map succeeded |

C4/C1 merge-phase bytes ratio = **0.5000** (A8: 0.49–0.51). Merge windows (PAUSE-END to the last merge row): 21–23 s for 2000
reduces, 11 s for 1000, 101 s for 10000.

**Real heap (corroboration, not a B3g observable).** Live `[B` bytes in the pause rows (median) follow L — C0 2.60 MB, C1 3.65 MB,
C2 5.01 MB, C3 7.39 MB (steps ≈ 22, 50, 100 × 48,016 B) — and the live total jumps at the merge: C1 pause 10.62 MB → merge rows
15.16–15.69 MB, `[B` 3.65 → 7.46 MB, at the row right after PAUSE-END (`run1/cluster/C1.samples.tsv` rows 112→113, SpillRecord
22 → 101). Merge-phase `[B` max: C0 9.85 MB, C1 9.85 MB, C2 9.87 MB, C3 7.48 MB (C0–C2 hold the 100 reloaded arrays **plus**
transient read buffers from reading 78–100 index files back; not lower for small L). C5 (128 MiB heap): `[B` max 29.3 MB, live
total max 38.0 MB, of which 24.24 MB is index records, against a 1 MiB limit. Histogram snapshots: `run1/cluster/maps/<arm>.histo-h100-pause.txt.gz`, `…h130-merge.txt.gz`.

The last sample of every arm reads SpillRecord 0 with 0 spill data files: it was taken after `mergeParts` had deleted the spill
files and the task had released the buffer (task `done` line), so it is post-merge, not part of the merge window as a reading of
the reload; it is in the "merge rows" set but does not affect the maximum.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. All five main arms ran in one JVM with the A1 heap [observed: `run1/unit/idxcap-lines.txt` `IDXCAP-JVM`];
   each reached the target path 60 times (`tooLarge` = 60, `numSpills` = 60, `finishedSpill` = 0, i.e. no `sortAndSpill`) [observed: same file];
   the knob reached the buffer (`limitRead` = L, `partitionsRead` = partitions) [observed]; every arm except Lmax held more index bytes than L [observed: `postArrBytes` vs L].
2. **Readings** — nothing unusual; every A3 cell is exact.
3. **Matched row** — **U5**: "after `flush()` all four main arms read `postList = postHistoSR = 60` and `postArrBytes = 1,440,000`,
   collect-phase readings follow A3, and P2000 reads `postArrBytes = 2,880,000` with `postList = postHistoSR = 60`" — L0/L100000/L1048576/Lmax
   all 60 / 60 / 1,440,000; collect phase 0 / 5 / 44 / 60 with 60 / 55 / 16 / 0 index files; P2000 60 / 60 / 2,880,000 [observed: `run1/unit/idxcap-lines.txt`].
4. **Excluded rows** — U0: test passed, six `IDXCAP,` lines. U1: 60/60 everywhere. U2: `limitRead`/`partitionsRead` match. U3: collect readings
   follow `c(L)` exactly and L0 ≠ Lmax. **U4 (Refuted)**: no arm's `postList`, `postHistoSR` or `postArrBytes` is smaller for smaller L — all equal.
   U6: P2000 doubled. U7: `postHistoSR` = `postList` in every arm. U8: U5 fits.
5. **Observed vs. inferred** — inferred: that the 60 live `SpillRecord`s after `flush()` are the list's (the histogram counts the class,
   not ownership) [inferred: `postHistoSR` = `postList` = 60 and the list holds `postArrBytes` = 60 × 24,000 exactly]. Everything else is observed.
6. **Deviations and gaps** — none from the frozen runbook. Gap as named in A2: per-object array sizes cannot be split from all `[B`, so
   bytes are the list's exact array lengths.
7. **Core question** — usage does not follow the constraint: the limit sets how many records are kept in heap *during collection*
   (0 / 5 / 44 / 60, step 3) and how many go to disk (the disallow branch, step 3), but `mergeParts` reloads every paged-out record and
   the heap then holds `numSpills × partitions × 24` = 1.44 MB (2.88 MB at 2000 partitions) for every L (steps 3, 4). The limit does
   not cap the peak.

**Conclusion (unit):** U5 — **Confirmed — does not cap**.

**Cluster tier**

1. **Validity** — valid. One map per arm, 100 records, 100 `Record too large` lines, task `done` [observed: `run1/cluster/clchk.csv`,
   `maps/<arm>.map-syslog.gz`]; the job's `-D` reached the task (PAUSE-BEGIN echoes L and reduces) [observed: `maps/<arm>.map-stderr`];
   the merge ran (`Merging 100 sorted segments` × reduces) [observed]; every arm except C3 holds more index bytes at the merge (4.8 MB) than L [observed].
2. **Readings** — collect maxima are c + 1 in C0, C1, C2, C4 (the transient `SpillRecord` of a spill in progress, inside the A8 +2
   allowance); merge maxima are 101 (100 reloaded + the final output record, `MapTask.java:1947`) [inferred: one more than numSpills,
   matching the code]. The post-merge last row reads 0 (see §4.1).
3. **Matched row** — **K6**: "merge-phase maxima of C0–C3 all in 100–102, collect-phase readings in A8's ranges, C4's merge-phase bytes
   0.49–0.51 of C1's" — 101 / 101 / 101 / 101; pause 0 / 22 / 50 / 100 (C4 44), collect max 1 / 23 / 51 / 100 (C4 45), index files
   100 / 78 / 50 / 0 (C4 56) of 48,008 B (C4 24,008 B); ratio 0.5000 [observed: `run1/cluster/analyze-out.txt`, `*.samples.tsv`].
4. **Excluded rows** — K0: five arms, one map each, done. K1: 100/100. K2: echoes match. K3: 76–78 pause rows and 42–85 merge rows per arm.
   K4: all in range. **K5 (Refuted)**: merge maxima are equal (101) for C0, C1, C2 and C3 — not lower for smaller L. K7: ratio 0.5000. K8: K6 fits.
5. **Observed vs. inferred** — inferred: (a) the `SpillRecord` count is the index-record heap (the histogram counts the class) [inferred:
   no other `SpillRecord` user in a map task; the counts equal c exactly in the pause and step from c to 101 at PAUSE-END, as the code predicts];
   (b) bytes = count × 24 × reduces [inferred: `SpillRecord(int)` / `SpillRecord(Path)` allocate `partitions × 24`, `SpillRecord.java:49-99`;
   corroborated by the index-file sizes 48,008 = 2000 × 24 + 8 and the `[B` step at PAUSE-END].
6. **Deviations and gaps** — none from the frozen runbook. Gap as named in A7: `[B` bytes cannot be attributed by owner.
7. **Core question** — the knob is read and binds during collection (pause-row counts 0 / 22 / 50 / 100 and 100 / 78 / 50 / 0 index files
   follow `ceil(L/48,000)`: the positive control), but the merge phase holds 101 records = 4.85 MB for every L, and the merge-phase bytes
   follow partitions (C4 exactly half). Usage does not follow the constraint; the peak is not capped.

**Conclusion (cluster):** K6 — **Confirmed — does not cap**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/idxcap-lines.txt` (JVM line, six arm lines), `run1/unit/org.apache.hadoop.mapred.TestIndexCacheLimitProbe.txt` (1 test, 0 failures), `run1/unit/surefire-output.txt.gz` (300 `Record too large` lines = appender totals). Cluster: re-grepped each `maps/<arm>.map-syslog.gz` directly (not via `clchk.csv`): 100 `Record too large`, 2000/1000 `Merging 100 sorted segments`, one `Starting flush`, one `done`; `maps/<arm>.map-stderr` echoes. `randomwriter.log` 100 records; `input-fsck.txt` 1 block. |
| 2. Readings | yes | The c + 1 collect maxima and the 101 merge maxima are inside A8; the trailing 0 rows were checked to be the last row of each arm with `spillFiles` = 0 (after `mergeParts` deleted the spill files), e.g. `C0.samples.tsv` row 188. C2's row 110 (51) straddles PAUSE-END and is excluded by A7; the collect max 51 comes from a collect row, inside 50–52. |
| 3. Matched row | yes | U5 and K6 re-applied cell by cell from the raw lines; C1's raw rows 99–129 re-read: 22 SpillRecords through the pause, 101 from the first row with `t0` > PAUSE-END (1796002463768 > 1796002463709). Histogram snapshots `C1.histo-h100-pause` (22) and `C1.histo-h130-merge` (101) re-read. |
| 4. Excluded rows | yes | The refuting rows U4 and K5 need a merge-phase reading lower for smaller L; all merge readings are identical (unit 60/1,440,000; cluster 101). |
| 5. Observed vs. inferred | yes | Ownership of the counted `SpillRecord`s is inferred, but the counts equal the list (unit, observed directly by reflection) and step exactly as the code predicts; nothing else in a map task allocates `SpillRecord`s. |
| 6. Deviations and gaps | yes | None; the 2026-11-25 partial run's files were not read as readings (its run folder was moved aside before this run and its bulk deleted after). |
| 7. Core question | yes | Both tiers: the limit moves records between heap and disk during collection (positive control), and the merge reload restores all of them, so the peak index heap is `numSpills × partitions × 24` whatever L; the C4/P2000 controls tie the peak to partitions. |

### 5.2 Run 2?

**No** (2026-11-29). Both tiers match their rows exactly with wide margins (unit: every cell exact; cluster: merge maxima identical
across a 0 → 2^31 − 1 sweep), the conclusion rests on observed counts, and the result neither refutes the case nor confirms a bypass
under the Effect wording fixed in A4.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** negative. **Outcome class:** **true negative** — estimate `negative`, effect `does not cap` at the unit and the cluster tier.

**Claim tested (B1):** in a map task with `numSpills > 1`, the most heap held by spill index records is `numSpills × partitions × 24`
bytes whatever `mapreduce.task.index.cache.limit.bytes` is; it is reached during `mergeParts`; the limit only bounds the collect phase
(`< limit + partitions × 24`) and moves `numSpills − cached` records to spill-index files. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U5 = B2g row 1 with both controls) | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | **Confirmed** (K6 = B3g row 1) | does not cap | run 1 + self-check | 2026-11-29 |

**Positive control:** the collect-phase cache, same workload and instruments: unit cached 0 / 5 / 44 / 60 records with 60 / 55 / 16 / 0
spill-index files for L = 0 / 100000 / 1048576 / max; cluster pause-row `SpillRecord` counts 0 / 22 / 50 / 100 with 100 / 78 / 50 / 0
index files for L = 0 / 1048576 / 2400000 / max. Partitions control: unit P2000 doubles the merge bytes (2,880,000); cluster C4 halves
them (ratio 0.5000).

**Outcome-class reason:** estimate `negative`; both tiers show the peak index heap independent of L (`does not cap`) → true negative.

**Owner call (Effect wording).** A4 fixed, before any reading, that this outcome is filed `does not cap` (the claim is about the peak;
the limit only defers the bytes). One could instead read the merge-phase reload (`MapTask.java:1892-1895`) as a **bypass** of a cap that
holds during collection — `caps only on some paths (bypass)` — which counts as `caps` and would make the class **false negative**. The
readings support either wording; only the label changes.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first):**
- `mergeParts` reloads every paged-out spill index into heap without consulting `mapreduce.task.index.cache.limit.bytes`, so the key does
  not bound map-task heap: at 10000 reduces and a 1 MiB limit the map held 24.24 MB of index records in a 128 MiB heap (C5, ~23× the limit;
  task succeeded). The paging also costs I/O for nothing: every paged-out index is written and then read back.
- `totalIndexCacheMemory` is not updated by the reload (unit `postTotal` = `preTotal`), so the counter under-reports the heap after it.
- `mapreduce.task.index.cache.limit.bytes` is absent from `mapred-default.xml`.
- `mapreduce.task.spill.files.count.limit` is the knob that does bound the merge-phase index heap (indirectly, by failing the task).

**Feedback filed:** section D of `case-amended.md` (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are
not edited by this worker).

## Cleanup (2026-11-29)

Node lock `pc82:/mydata/s4/NODE-LOCK` taken 18:25:14 MST, released 18:42:54 MST; `DRIVER-jingsong-h45.pid` removed after the driver had
exited. Daemons stopped by `cluster-run.sh` (`leftover-after-stop.txt` empty); checked afterwards: no NameNode/DataNode/RM/NM/YarnChild/
MRAppMaster/surefire process and no Java process of the user on `pc82`, none of ports 9000/9870/8088/8042/13562 listening; no mounts.
Deleted on the node: the distribution copy, source copy, HDFS/NM data, local dirs, per-sample histograms and container copies
(kept: `logs/`, `harness/`, `conf/`, 4.6 MB). The 2026-11-25 partial run folder was moved to
`…-run1-partial-2026-11-25` and its bulk deleted (its logs, 74 MB, kept). No process was started on the session machine besides
`ssh`/`scp` and short polling loops, all finished.
