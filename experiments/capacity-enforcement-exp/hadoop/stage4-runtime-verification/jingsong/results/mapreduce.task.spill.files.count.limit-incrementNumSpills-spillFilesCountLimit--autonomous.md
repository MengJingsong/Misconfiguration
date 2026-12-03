# mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit--autonomous — stage-4 results  <!-- file: results/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit--autonomous.md -->

> **Case:** [`mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit--autonomous.md) (Jingsong's queue, order 46; `MapTask.java:2051-2052`, `if(spillFilesCountLimit != SPILL_FILES_COUNT_UNBOUNDED_LIMIT_VALUE && numSpills > spillFilesCountLimit)` in `MapOutputBuffer.incrementNumSpills`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps** (row U5); cluster **Confirmed — caps** (row K5)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4 and A6–A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o46/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit--autonomous.md` carries the dated amendments A1–A8
and section D (edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the frozen version).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-03 outside the repository (not yet committed; repository HEAD `0f7d5f4b8`, `systems/hadoop/source` last changed in `295d7138a`, `git status` clean). As filed, sha256 `30efcd0fecd853054025a1eaead673e7171cc2573ea19d3afced46adee568b4d` (`run1/case-as-filed.md`). **Frozen version (after amendments A1–A8, 2026-12-03 11:00:01 MST = 13:00:01 EST, before any reading): sha256 `8a78093457f01c8bf029a561a47a4bb5e2bf823b7ef9ad6146ea0458ede55126`** (read-only copy `run1/case.FROZEN.md`). Section D was added after the run, so the case file now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `01739edb5d54dadb57faa7e0fbfb578b79e94ea3a3765d7aa2163eaf482ff6b2`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `bb456704b62776d4743de7881ddf53f4580d94fa6201eb4548cf0def432ff6d0`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestSpillCountDisk.java` (B2 + A2, md5 `76dfca06`), `unit-run.sh` (`9154dc65`), `cluster-run.sh` (B3 + A5/A6, `d820ae17`), `driver.sh` (`e0ecdc82`), `amend.py` (wrote A1–A8, `dfef2776`). Instrument checks before run 1 (11:01:39–11:01:50 MST): `unit-run.sh --compile-only` BUILD SUCCESS (`run1/unit/unit-run.log`); all three shell scripts `bash -n` clean. The existing `TestMapTask` (3 tests) ran in the same surefire JVM as the known-answer check (B2e step 4). |
| **Tiers and values** | Unit: L = −1 (default) / 0 / 2 / 5 / 10 / 60, one JVM, `io.sort.mb=1`, 40,000 records of 1,004 serialized bytes, `-Xmx1024m`. Cluster: L = −1 / 64 / 4 / 8 / 16 per job with `-D`, `terasort` of 2,000,000 `teragen` rows (200,000,000 B, one block, one split), `io.sort.mb=10`, one map attempt, one reduce. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: local-disk spill bytes; the operand is a file count, bytes = count × S with S derived from `io.sort.mb × spill.percent` (A2, A6 arithmetic). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b −1/0/2/5/10 (+60 by A2); B3b −1/64/4/8/16. |
| A. Core question | real resource measured, not only the counter | Met | Spill files listed and summed on disk at both tiers (B2d, B3d); the counter (`numSpills`, the log message) is read separately. |
| A. Core question | usage driven to the limit and past it | Met | Every finite L < N (49 unit, 29 cluster by arithmetic). |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | `≈` values made into ranges; the remainder spill excluded from the per-spill band (arithmetic, not a reading); S defined. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid-run, control-failed and catch-all rows, an order of evaluation and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Files/bytes per L, plus the exception text with `current value: L, current spill count: L+1`. |
| B. Logic | alternative explanations and their controls | Met | Retries (`maxattempts=1`), two maps (split size, A8 K0), intermediate merges (`io.sort.factor=100`), compression off, other failure causes (message check). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` into the shared `~/.m2`, `-Dtest.build.data`/argLine, `start-dfs.sh` (no SSH to localhost) fixed for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | Mock counters, record generator, arm order, idle wait, sampler stop and timeouts, job state without a history server. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc91` (`node0.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 673 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 10:54:39 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit 40 MB spills + 40 MB `file.out` per arm; cluster 200 MB input, ≤ 0.42 GB local per job; map 1,024 + AM 1,536 + reduce 1,024 MB ≤ 4,096 MB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MapTask.java:933` (`spillInProgress`), `:937` (`numSpills`), `:945`, `:960-961`, `:990-1000`, `:1009-1011`, `:1021`, `:1110` (`checkSpillException` at the top of every `collect`), `:1552-1598`, `:1627-1629`, `:1710-1711`, `:1713` (stream closed in `finally`), `:1787`, `:2015-2017`, **`:2049-2057`** (check `:2051-2052`); `MRJobConfig.java:326`; `mapred-default.xml:66-72`; `YarnOutputFiles.java:45`, `:155-159`; `YarnChild.java:276-282`; `TestMapTask.java` mock setup. All as cited, with the wording point in recommendation 7. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property | A1 (2026-12-03) | `-am install` would overwrite the shared `~/.m2`; `-DargLine` is ignored. |
| 2 | Arm order with the B2h control `L = 60` as an arm; distinct mock counters per `TaskCounter`; seeded record generator; idle wait; exact printed line | A2 | Decidable, reproducible run; a shared mock counter would make the equator's average record size 1 B instead of the real one. |
| 3 | Ranges for every `≈`; per-spill band for full spills only | A3, A7 | `≈` is not decidable; the `flush()` remainder spill is smaller by arithmetic. |
| 4 | Complete B2g/B3g with order, verdict and Effect wording | A4, A8 | Every outcome needs a row; Effect fixed before readings. |
| 5 | Cluster on the node: distribution copy, `--daemon`, `ulimit -n`, `mapreduce.map.speculative=false` | A5 | No SSH to localhost; one attempt per job. |
| 6 | Sampler stop/timeout, job state from the client log, post-run listing and syslog counts | A6 | No history server; bounded waits. |
| 7 | A3 step 8 says "the check runs after the file is closed"; the check (`:1711`) runs after every partition's data is written, but the spill stream is closed in the `finally` at `:1713`, which still runs before the exception reaches `SpillThread`. No effect on counts or bytes. | Left for stage 3 (wording) | Documentation point. |
| 8 | "Finished spill N" logs the 0-based index before the increment, so a failing attempt logs `Finished spill 0 … L` (L+1 lines) | Left for stage 3 (predicted in A7 as "L+1 lines") | Documentation point. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc91` = `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 32 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `0f7d5f4b8` → `$R/src` |
| Case-file version / harness | as filed `30efcd0f…` + amendments A1–A8 (frozen sha256 `8a780934…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc91:/mydata/jingsong-s4/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit-run1/logs/` (small logs kept; bulk data deleted) |

## 3. Runbook defects

None. Every step ran as written in the amended file (A1–A8 were made at the audit, before run 1, not as defect fixes).

## 4. Run 1

**Scope:** both tiers, all arms. One detached driver (`harness/driver.sh`, PID 1564240, recorded in
`/mydata/s4/DRIVER-jingsong-h46.pid`, exited by itself at 11:05:30 MST). **Command logs:** `run1/driver.log`,
`run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`. Times: unit 11:01:54–11:02:08 MST; cluster 11:02:08–11:05:30 MST
(teragen 11:02:32–11:02:54; jobs L=−1 11:02:57–11:03:26, 64 11:03:32–11:04:01, 4 11:04:07–11:04:23, 8 11:04:29–11:04:45,
16 11:04:51–11:05:08).

### 4.1 Readings

**Unit tier** — surefire `TestSpillCountDisk` 1 test, 0 failures; `TestMapTask` 3 tests, 0 failures
(`run1/unit/org.apache.hadoop.mapred.TestSpillCountDisk.txt`, `…TestMapTask.txt`); JVM `maxMemory=1029177344`, Java `1.8.0_514`.
Values from the `SPILLCAP,` lines of `run1/unit/spillcap-lines.txt` (= `run1/unit/org.apache.hadoop.mapred.TestSpillCountDisk-output.txt`).

| L | limitRead | threw / where (record) | numSpills | spill files (pre / post) | spill bytes (post) | `file.out` | sampled max files / spill bytes / total | every spill size | cause |
|---|---|---|---|---|---|---|---|---|---|
| −1 | −1 | N | 49 | 48 / 0 | 0 (pre 39,820,320) | 40,320,006 | 49 / 40,320,294 / 80,640,300 | 48 × 829,590 | — |
| 0 | 0 | Y / collect (1025) | 1 | 1 / 1 | 829,590 | 0 | — | 829,590 | `Spill failed` / `… current value: 0, current spill count: 1` |
| 2 | 2 | Y / collect (2670) | 3 | 3 / 3 | 2,488,770 | 0 | — | 3 × 829,590 | `… current value: 2, current spill count: 3` |
| 5 | 5 | Y / collect (5139) | 6 | 6 / 6 | 4,977,540 | 0 | — | 6 × 829,590 | `… current value: 5, current spill count: 6` |
| 10 | 10 | Y / collect (9254) | 11 | 11 / 11 | 9,125,490 | 0 | — | 11 × 829,590 | `… current value: 10, current spill count: 11` |
| 60 | 60 | N | 49 | 48 / 0 | 0 (pre 39,820,320) | 40,320,006 | 49 / 40,320,294 / 74,833,170 | 48 × 829,590 | — |

S (A2: `Smean` of the −1 arm's pre-`flush()` spills) = 829,590 B, equal to the A2 arithmetic. Spill bytes / ((L+1) × S) = 1.000 for
L = 0, 2, 5, 10. `Finished spill` lines in the surefire output: 119 = 49 + 1 + 3 + 6 + 11 + 49. `MAP_OUTPUT_BYTES` 40,160,000 for
40,000 records (1,004 B each, as A2). Spill threads ended after each arm (`SPILLCAP-THREAD … false`).

**Cluster tier** — input `/tin/part-m-00000` 200,000,000 B, 1 block (`run1/cluster/input-du.txt`, `input-fsck.txt`). Per job: one map
container (`mapContainers=1`, client `Launched map tasks=1`), `Processing split … 0+200000000`, `mapreduce.task.io.sort.mb: 10`,
`soft limit at 8388608` (`run1/cluster/L<v>.containers/map-*/syslog.gz`). Values from `run1/cluster/clchk.csv`, `L<v>.samples.txt`
(0.2 s), `L<v>.postrun-listing.txt`, `L<v>.client.log`.

| L | Job (client log) | `Finished spill` lines (last) | `Too many spill files` message | sampled max spill files | peak spill bytes | post-run listing | `file.out` | samples |
|---|---|---|---|---|---|---|---|---|
| −1 | completed successfully | 29 (`Finished spill 28`) | — | 29 | 208,000,174 (sampler) | 0 spill files; `file.out` 208,000,006 | 208,000,006 | 147 |
| 64 | completed successfully | 29 (28) | — | 29 | 208,000,174 (sampler) | 0 spill files; `file.out` 208,000,006 | 208,000,006 | 146 |
| 4 | FAILED (`Task failed task_…_0004_m_000000`; `Failed map tasks=1`) | 5 (4) | `current value: 4, current spill count: 5` | 5 | 36,966,830 (listing) | 5 × 7,393,366 | none | 82 |
| 8 | FAILED (`Failed map tasks=1`) | 9 (8) | `current value: 8, current spill count: 9` | 9 | 66,540,294 | 9 × 7,393,366 | none | 86 |
| 16 | FAILED (`Failed map tasks=1`) | 17 (16) | `current value: 16, current spill count: 17` | 17 | 125,687,222 | 17 × 7,393,366 | none | 87 |

S (A6: the −1 run's peak spill bytes / N) = 208,000,174 / 29 = 7,172,420 B. Listing total / ((L+1) × S) = 1.031 for L = 4, 8, 16 (each
full spill is 7,393,366 B, the A6 arithmetic exactly; S includes the 29th, remainder spill). Peak total (spill + `file.out`) of −1:
408,938,483 B = 1.97 × `file.out` (informative; 64: 408,700,078). The failing attempts' syslog shows `YarnChild: Exception running
child : java.io.IOException: Spill failed` (L=4, 18:04:21 UTC).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Six `SPILLCAP,` lines; `limitRead` = L in each; the finite arms failed only with the `Too many spill files` cause [observed: `run1/unit/spillcap-lines.txt`].
2. **Readings** — nothing unusual; every A3 cell holds, all spill sizes exact.
3. **Matched row** — **U5**: −1 has N = 49 (40–56), no spill file left, `file.out` 40,320,006 (±10% of 40,320,000), pre files = 48 full spills, sampled max 49; 60 identical to −1; L = 0/2/5/10 threw at `collect` with the exact cause, `numSpills` = files = L+1, bytes = (L+1) × S exactly, no `file.out`, strictly increasing; every full spill 829,590 B (in 746,631–912,549) [observed: same file].
4. **Excluded rows** — U0: six lines, limits read, causes as expected. U1: −1 did not throw, N = 49 > 10. **U2 (Refuted)**: no finite arm produced `file.out`. **U3 (Refuted)**: no finite arm left more than L+1 files; bytes ratio 1.000 ≤ 1.1. **U4 (Refuted)**: 2,488,770 < 4,977,540 < 9,125,490. U6: 60 = −1; no bullet failed.
5. **Observed vs. inferred** — all observed (files listed and sized on disk; counter and message read directly).
6. **Deviations and gaps** — none from the frozen runbook.
7. **Core question** — the spill-file count, and with it the spill bytes, follow the limit exactly ((L+1) × 829,590 B); the disallow branch fires (exception text with the count) and no merged output is written; unbounded, the same workload writes 49 spills and a 40 MB `file.out` (peak 80.6 MB). The limit caps per-attempt spill disk use.

**Conclusion (unit):** U5 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid. Input one 200,000,000 B block; one map container per job; each failure carries the `Too many spill files` message [observed: `input-fsck.txt`, `clchk.csv`, map syslogs].
2. **Readings** — nothing unusual.
3. **Matched row** — **K5**: −1 SUCCEEDED, N = 29 (24–32) = `Finished spill` count, peak spill bytes and `file.out` 208,000,174 / 208,000,006 (±10% of 208,000,000), no spill file after the job; 64 the same N and an identical `file.out`; 4/8/16 FAILED with `current value: L, current spill count: L+1`, L+1 `Finished spill` lines, L+1 files in the listing and as the sampled max, no `file.out`, totals 1.031 × (L+1) × S (within ±10%), strictly increasing [observed: `clchk.csv`, `*.postrun-listing.txt`, `*.client.log`, map syslogs].
4. **Excluded rows** — K0: input and map counts as required. K1: −1 succeeded, N = 29 > 16, peak 208 MB ≥ 180 MB. **K2 (Refuted)**: all finite jobs FAILED. **K3 (Refuted)**: exactly L+1 files, ratio 1.031 ≤ 1.1. **K4 (Refuted)**: 36,966,830 < 66,540,294 < 125,687,222. K6: 64 = −1.
5. **Observed vs. inferred** — inferred only that the sampler's maximum for −1 (208,000,174 B, 29 files) is the complete spill set: it equals 29 × the full-spill size minus the remainder's shortfall (28 × 7,393,366 + 985,926 = 208,000,174, the remainder computed as 9,480 records × 104 + 6) and holds for several samples before `file.out` grows [observed: `L-1.samples.txt` rows with `fileoutB` > 0 keep 29 files / 208,000,174 B].
6. **Deviations and gaps** — none from the frozen runbook. The sampler cannot see bytes between 0.2 s samples; for the failing jobs the post-run listing (files closed) is the reading.
7. **Core question** — usage follows the constraint: a failing attempt leaves exactly L+1 spill files of 7.39 MB, so its spill bytes rise in steps of one spill with L (37.0 / 66.5 / 125.7 MB for 4 / 8 / 16) against 208 MB of spills plus a 208 MB `file.out` (peak 409 MB) uncapped; the disallow branch is shown by its own message; a limit above N (64) is inert.

**Conclusion (cluster):** K5 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.mapred.TestSpillCountDisk.txt` / `…TestMapTask.txt` (0 failures), the six `SPILLCAP,` lines in the surefire output. Cluster: re-grepped each map `syslog.gz` directly (not via `clchk.csv`): one `Processing split … 0+200000000`, sort.mb 10, soft limit 8388608; client logs `Launched map tasks=1`. |
| 2. Readings | yes | Re-counted `SPILLCAP-SIZES`: all 48/1/3/6/11/48 sizes are 829,590; `Finished spill` lines 119 in the surefire output. Cluster `Finished spill` counts 29/29/5/9/17 with last indices 28/28/4/8/16, and the post-run listings (5/9/17 files, each 7,393,366 B; `file.out` 208,000,006 for −1/64) re-read. |
| 3. Matched row | yes | U5 and K5 re-applied bullet by bullet from the raw lines above; the ±10% checks recomputed (unit ratio 1.000; cluster 1.031). |
| 4. Excluded rows | yes | The refuting rows need a finite-L success, more than L+1 files or bytes above 1.1 × (L+1) × S, or flat bytes; none occurs. |
| 5. Observed vs. inferred | yes | The one inferred statement (−1's complete spill set seen by the sampler) is backed by the arithmetic and by rows during the merge; it feeds only S, and the cluster ratio would stay within ±10% even with S taken from the full-spill size (ratio 1.000). |
| 6. Deviations and gaps | yes | None. The sampler gap is covered by the closed-file listing. |
| 7. Core question | yes | Both tiers: bytes on disk = (L+1) × one spill, the exception text proves the disallow branch, and the unbounded controls show what the same workload writes without the cap. |

### 5.2 Run 2?

**No** (2026-12-03). Both tiers match their rows exactly (unit sizes byte-exact, cluster file counts exact, ratios 1.000 and 1.031),
the conclusion rests on observed files and the check's own message, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` at the unit and the cluster tier.

**Claim tested (B1):** with `mapreduce.task.spill.files.count.limit = L ≥ 0`, a map attempt whose sort-and-spill output needs more than
L spill files fails after writing exactly L+1 spill files and no `file.out`; its spill bytes are about (L+1) × S and grow linearly with
L; with L = −1 the same workload writes all N spills plus `file.out`. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U5 = B2g row 1 with the B2h controls) | caps | run 1 + self-check | 2026-12-03 |
| Cluster | **Confirmed** (K5 = B3g row 1) | caps | run 1 + self-check | 2026-12-03 |

**Outcome-class reason:** estimate `positive`; both tiers show spill disk bytes = (L+1) × one spill with the disallow branch firing → true positive.

**Bypasses (code-read, not exercised):** the cap counts files, not bytes (A3 step 9): a huge single record (`spillSingleRecord`), larger
`io.sort.mb`, the successful attempt's `file.out` (peak about 2 × map output, measured here: 80.6 MB unit, 409 MB cluster for 40 / 208 MB
of output), intermediate merge files, map-only jobs, replacement collectors and concurrent attempts are not bounded by it. Filed `caps`
per A4/A8; none of these was run.

**Findings beyond the verdict (doc candidates; check JIRA first):**
- A failed attempt's L+1 spill files stay in the application's local dir until the NodeManager deletes the app dirs (seen here with
  `delete.debug-delay-sec=600`); with retries (`maxattempts` default 4) a job can leave up to 4 × (L+1) spills on a node before failing.
- The bound is per attempt and in files: an operator who wants a byte cap must multiply by `io.sort.mb × spill.percent` (7.39 MB per spill
  at 10 MB; up to about 1.6 GB per spill at the 2047 MB maximum).

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc91:/mydata/s4/NODE-LOCK` taken 10:54:39 MST, released 11:06:04 MST; `DRIVER-jingsong-h46.pid` removed after the driver had
exited (11:05:30). Daemons stopped by `cluster-run.sh` (`leftover-after-stop.txt` empty; the NodeManager needed the script's `kill -9`
fallback after 5 s). Checked afterwards: no Java process of any user on `pc91`, none of ports 9000/9870/9864/9866/9867/9868/8030–8033/8088/
8040/8042/13562 listening, no mounts. Deleted on the node: the distribution copy, source copy, HDFS/NM data and logs, local dirs, unit
data (kept: `logs/`, `harness/`, `conf/`, 2.5 MB). `/mydata/jingsong-cass-s4/` was not touched. No process was started on the session
machine besides `ssh`/`scp` and short polling loops, all finished.
