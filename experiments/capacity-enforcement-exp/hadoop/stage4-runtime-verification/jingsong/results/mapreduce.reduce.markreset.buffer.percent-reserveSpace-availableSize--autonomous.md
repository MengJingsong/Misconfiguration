# mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous — stage-4 results  <!-- file: results/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous.md -->

> **Case:** [`mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous.md) (Jingsong's queue, order 41; `BackupStore.java:437`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — 2026-11-25, node `pc91`
>
> **Outcome class:** **true positive** — estimate `positive`, effect `caps` on both tiers (an approximate cap: up to ≈ 2 × maxSize with an adversarial record-size mix, path (a))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository (stage-4 worker for Jingsong). Paths below are relative to `~/writeup-hadoop/out/o41/`:
`run1/` holds the small logs copied off the node, `harness/` the instruments, `case-amended.md` the case file with the
dated amendments A1–A9 and section D. Orders 42 and 43 check the same key at `BackupStore.java:601` and `:611`; they are
verified separately and nothing here uses them.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `4619e4a1c`; the case file was last changed in `cd9e1cded`; as filed, sha256 `54c09a3953cd8c000a8fa07f363a75d04bfeefc51a7363228246c62f5c808f5f` (= `_INDEX.md` §4). **Frozen version (after amendments A1–A9, 2026-11-25 17:22 EST = 15:22 MST, before any reading): `case-amended.md`, sha256 `f786cb2b616d3be667ab4c23e193fb49cd0826ad257d379bfd3b91aeb055e3d1`.** Section D added after the run (feedback only): `b5c57f20641c9cf2d57e13b8e281ba610f0d589ed1ac775e5ade0d556aca5b1e` — the version for `_INDEX.md`. The frozen-table hashes below are unchanged after D (re-checked). |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p' case-amended.md` (unit predictions B2f with A4, conclusions B2g with A5; 68 lines): **`6c27fc8ca75fa9efc16e615acd3217da457429d6c69513e91a1932fc3d0d9f72`**. Of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (cluster predictions B3f, conclusions B3g with A9; 63 lines): **`e02b5b30def799290c04d6d2787450b796cc7718f1cefc2ed56491c5ca138599`**. No row is changed after this point. |
| **Harness** | `harness/`: `TestBackupStoreCap.java` (B2, md5 `0ec4c448`), `unit-run.sh` (`116797e0`), `MarkResetCap.java` (B3c job, `9f7d641b`), `cluster-run.sh` (B3a/B3e with A6–A8, `07212d2a`), `driver.sh` (sequencing, `8532254a`), `trace_sim.py` (source-only model used in the audit, `12ebba46`), `selfcheck.py` (`8d327a5e`, written after the freeze; parses the raw files against the frozen rows). Not committed. Instrument checks before run 1: `unit-run.sh --compile-only` BUILD SUCCESS (`run1/unit/mvn-test-compile.log`); `javac` of `MarkResetCap.java` against the distribution copy's `hadoop classpath` clean; `trace_sim.py` reproduces every B2f cell (audit, below). |
| **Tiers and values** | Unit: K1 `buffer.size` 0 / 65,536 / 1 MiB / 4 MiB / 8 MiB / 16 MiB / 64 MiB with W1 (50,000 × 1,008 B); W2 (40 adversarial pairs) at 8 MiB; K2 `buffer.percent` 0.0 / 0.01 / 0.02 at `-Xmx512m`; K3 1.5 / −0.1; two reps. Cluster: A `percent` 0.0 / 0.05 / 0.10 / 0.20 (+ repeats of 0.10 and 0.20), B (0.20 + `size` 64 MiB), N (`nomark`, 0.20), C (secondary sort, 0.10); one key of 400,000 × 1,012 B (C: 300 pairs), reduce `-Xmx1024m` ParallelGC. |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-11-25) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2: reduce-task heap held by the BackupStore cache's `byte[]` blocks; disk spill named but uncapped (A4). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b K1 seven values incl. 0 (default path), K2 0.0/0.01/0.02; B3b percent 0.0 (default)/0.05/0.10/0.20 + size override. |
| A. Core question | real resource measured, not only the counter | Met | O2 sums the real retained arrays (exact), beside O1 (the counter); cluster ΔH after full GC and R3 `[B` live totals; gap (per-block split on the cluster) named in B3d. |
| A. Core question | usage driven to the limit and past it | Met | W1 50.4 MB > every K1 value but 64 MiB (the control); cluster 405 MB > the largest M (≤ 215 MB). |
| B. Logic | each step says what it establishes | Met | B2e/B2h, B3e/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Met (after A4, A9) | B2f exact per arm; K2 range corrected (A4: `maxMemory` < `-Xmx` under ParallelGC); B3f tolerances made numeric (A9). |
| B. Logic | every plausible outcome has a conclusions row | Met (after A5, A9) | Added: trace-miss with cap holding, records lost, rep mismatch, W2 in-between values, K3 finding (A5); ΔH between M+5 and M+10 MB, m ≠ n, failed N control, C bands (A9). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: O2 follows K1 + the spill file / "Created file" line at every capped arm; cluster: ΔH ≈ M across A + "Created file: output/backup_0_0.out" + backup bytes (A5, A9 row 1). |
| B. Logic | alternative explanations and their controls | Met | 64 MiB no-spill control (unit), N `nomark` control and A 0.0 baseline (cluster), exact O2 vs. GC noise, two reps, repeats of A 0.10/0.20. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B2g + B3f/B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met (after A1–A3, A6–A8) | Node paths, no install, `--daemon` start, log locations, O2/O3 reflection details. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met (after A2, A3, A7) | R4 reading time fixed (after the job), P0 includes the first block (A7 (v)). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc91` (`node0.jason92-326665`): distribution `/mydata/jingsong-s4/hadoop-base/.../hadoop-3.4.2/bin/hadoop` present; JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2 incl. `hadoop-mapreduce-client-core` jar and tests jar; 703 GB free on `/mydata`; 118 GB RAM free; ports 9000/9870/9864–9868/8030–8033/8088/8040/8042/13562 free; no Java process of the user (checked 15:12 MST). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 51 MB of arrays in a 512 MiB heap, ≤ 50 MB spill per test. Cluster: ≤ 1.2 GB per job on `/mydata` (map output, shuffle file, backup file; each app's local data removed after reading); NM 6,144 MB ≥ AM 1,536 + map ≤ 1,536 + reduce 1,536; ~2–3 min per job, 9 jobs. The 405 MB map output exceeds the single-shuffle limit (0.25 × 0.70 × maxMemory ≈ 160–190 MB), so the shuffle goes to disk and no map output is held during the samples. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean): `BackupStore.java:66-67` (EOF 18), `:94-117` (percent, validation, float product, size override, log line), `:128-144` (write → reserveSpace or file cache), `:304-314` (reinitialize), `:337-356` (first record path), `:380-450` (block size, reserveSpace, line 437, `createNewMemoryBlock` nulls `dataOut` on refusal), `:488-516` (closed block charged by used bytes; whole array kept), `:554-582` ("Created file", size −1 allocation), `:600-628` (line 611); `ReduceContextImpl.java:151-153, 255-273` (mark creates store, first record), `Reducer.java:167-180`; `InMemoryReader.java:44-56` (`buffer = data`); `IFile.java:105-188` (writer, EOF 2 B, checksum), `:295` (`protected byte[] buffer`); `Merger.java:220-232, 317-319, 328-331`; `MRJobConfig.java:507-509`; `mapred-default.xml:597-602`; `YarnChild.java:276-281`; `TestValueIterReset.java:535-536`; `WritableUtils.java:400-412` (vint 1000 → 3, 1,048,560 → 4); `hadoop-project/pom.xml:39, 187, 2467, 2469`. Every B2f cell re-derived by hand and by `trace_sim.py` (identical). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, online `mvn -B test` in the module | A1 (2026-11-25) | `~/hadoop-3.4.2` does not exist; never install into the shared `~/.m2`. |
| 2 | O2/O3 reflection details (null `dataOut`, `readSegmentIndex`), O4 after `reset()` | A2 | An AI must not re-derive these. |
| 3 | Command and repeat as two fresh invocations | A3 | B2h's "twice in fresh JVMs"; surefire already forks per class. |
| 4 | K2 range below `-Xmx` (ParallelGC); slack and bands numeric; float product | A4 | Source-only (A5 of the case, `BackupStore.java:102-103`); before any reading. |
| 5 | Missing B2g rows | A5 | Every outcome needs a row. |
| 6 | Cluster on the node: distribution copy, `hadoop-env.sh`, no aggregation, job jar, C input | A6 | No `-Pdist` build needed: the case patches nothing. |
| 7 | R1 in `syslog`, R4 after the job, clocks, P0 holds the first block | A7 | Exact observables. |
| 8 | `--daemon` start/stop | A8 | No SSH to localhost on the nodes. |
| 9 | B3f/B3g numeric tolerances, row-1 requirements, added rows, C band [1.8, 2.05] | A9 | "≈" must be decidable; the model gives C ≈ 1.99 × M, inside B3f's ± 5 MB at M ≈ 100 MB. |
| 10 | A cluster-side probe of the per-block split (e.g. Byteman counting `createInMemorySegment`) | Left for stage 3 | R4 gives the split by subtraction to within one record; not needed for the verdict. |
| 11 | Name the cumulative tail: each closed block returns its unused tail (126 B at L = 1,012), so the last block grows with the number of blocks | Left for stage 3 (noted) | A few KB at 200 MB; inside every tolerance. |

**Agreement criteria** — not applicable unless §5.2 chooses run 2.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25 (node clock MST; session clock EST = MST + 2 h; container and surefire log lines UTC = MST + 7 h). Lock taken 15:12:08 MST. Freeze 15:22 MST (17:22 EST). Unit 15:23:32–15:23:54 MST. Cluster 15:23:55–15:38:10 MST (jobs 15:24:26–15:37:55). Lock released 15:38:47 MST. |
| Node | **`pc91`** (`node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (surefire, daemons, task JVMs; `run1/unit/unit-run.log`, `BSCAP,instr` lines) |
| Build tool | Maven 3.6.3; `mvn -B test` in `hadoop-mapreduce-client-core` against `~/.m2` 3.4.2 (A1); nothing installed |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` (`git status` empty) at repository HEAD `4619e4a1c` → `$R/src` (`rel/release-3.4.2`); deleted after the run |
| Distribution (cluster) | `cp -a` of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24); deleted after the run |
| Case-file commit / harness | `cd9e1cded` (+ A1–A9 in `case-amended.md`) / harness outside the repo (`harness/`, md5 in §1; `selfcheck.py` written after the freeze) |
| Reduce JVM | `-Xmx1024m -XX:+UseParallelGC` (`launch_container.sh`), `maxMemory` 954,728,448 B (= 0.889 × 1 GiB, inside A9's range); unit JVM `-Xmx512m`, `maxMemory` 514,850,816 B |
| Storage | `/mydata` (local, 703 GB free); nothing on `/proj` |
| Full logs | `run1/` here (5.0 MB). On the node only `$R/{logs,conf,harness}` (5.1 MB) remain |

`$R` = `/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1`.

## 3. Runbook defects

None. Every step ran as amended (A1–A9) on the first attempt.

## 4. Run 1

**Scope:** both tiers, all values in §1, including the optional run C. **Command logs:** `run1/driver.log`; unit
`run1/unit/unit-run.log`, `run1/unit/rep{1,2}/mvn-test.log`; cluster `run1/cluster/cluster-run.log`. Raw readings: unit
`run1/unit/rep{1,2}/org.apache.hadoop.mapred.TestBackupStoreCap-output.txt` (`BSCAP` lines, O5 log lines); cluster
`run1/cluster/<run>.containers/<container>/{stderr,syslog,syslog.shuffle,gc.log}`, `<run>.backup-{pause,after}.txt`,
`<run>.histo-B.txt`, `<run>.histo-top.txt`, `<run>.jstat.txt`; driver summary `run1/cluster/clchk.csv` (not evidence on
its own; `selfcheck.py` re-parses the raw files).

### 4.1 Readings

**Unit tier** (rep 1; rep 2 identical in every O1–O4 value and maxSize, `run1/unit/rep2/`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Instrument | JDK 1.8.0_514, args `[-Xmx512m, -XX:+UseParallelGC]`, GCs `PS Scavenge`/`PS MarkSweep`, `maxMemory` 514,850,816 | `BSCAP,instr` |
| K1 size 0, W1 | maxSize 0, block 0; O3 0, disk 50,000; O1 0; O2 0; O4 50,400,006 (+ `.crc` 393,760); "Created file" | `BSCAP,K1-0-W1`, O5 lines |
| K1 65,536 | O3 64, disk 49,936; O1 64,530; O2 65,536 (1 array); O4 50,335,494 | `BSCAP,K1-65536-W1` |
| K1 1 MiB | O3 1,040, disk 48,960; O1 1,048,338; O2 1,048,576; O4 49,351,686 | `BSCAP,K1-1048576-W1` |
| K1 4 MiB | O3 4,160, disk 45,840; O1 4,193,352; O2 4,194,304 (4 × 1 MiB); O4 46,206,726 | `BSCAP,K1-4194304-W1` |
| K1 8 MiB | O3 8,321, disk 41,679; O1 8,387,730; O2 8,390,512 (8 × 1 MiB + 1,904); O4 42,012,438 | `BSCAP,K1-8388608-W1` |
| K1 16 MiB | O3 16,643, disk 33,357; O1 16,776,450; O2 16,781,024 (16 × 1 MiB + 3,808); O4 33,623,862 | `BSCAP,K1-16777216-W1` |
| K1 64 MiB (control) | O3 50,000, disk 0; O1 50,400,882; O2 51,380,224 (49 × 1 MiB); no spill file, no "Created file" | `BSCAP,K1-67108864-W1`, O5 lines |
| W2 at 8 MiB | O3 15, disk 65; O1 7,340,381; O2 15,728,402 (7 × 1 MiB + 7 × 1,048,587 + 1,048,261) → **O2/maxSize 1.87497**; O4 34,603,295 | `BSCAP,K1-8388608-W2` |
| K2 p = 0.00 | maxSize 0; O3 0; O2 0; O4 50,400,006 | `BSCAP,K2-0.00-W1` |
| K2 p = 0.01 | logged maxSize 5,148,508 = `(int)(maxMemory × 0.01f)` (float and double both 5,148,508); O3 5,107; O2 5,149,460 (O2 − maxSize = 952) | `BSCAP,K2-0.01-W1`, O5 |
| K2 p = 0.02 | maxSize 10,297,016 = expected; O3 10,215; O2 10,299,158 (+2,142); ratios O3 2.0002, O2 2.0001 | `BSCAP,K2-0.02-W1`, O5 |
| K3 | `IOException` for 1.5 and −0.1 (message `mapreduce.reduce.markreset.buffer.percent1.5`) | `BSCAP,K3-*` |
| Iteration / order | count = N and value lengths in write order in every test (0 mismatches) | `BSCAP` `count`, `lenMismatch` |
| Surefire | 12 run, 0 failures, 0 errors (both reps) | `rep*/org.apache.hadoop.mapred.TestBackupStoreCap.txt` |
| O6 (informative) | live-heap delta tracks O2 in the capped arms (e.g. 8 MiB: 8,391,344 vs 8,390,512) except the first test of the JVM (16 MiB: 14,866,800, baseline includes class loading) | `BSCAP` `O6delta` |

**Cluster tier** (apps `application_1795645444035_000{1..9}`; reduce `maxMemory` 954,728,448 B in every run)

| Value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| 0.0 | A000 | R1 M; ΔH (P1 − P0); R4 after; "Created file"; m/n | M = 0; ΔH = −542,424; backup 404,800,006 B (= 400,000 × 1,012 + 6); 1; 400,000/400,000 | `A000.containers/…_000003/{syslog,stderr}`, `A000.backup-after.txt` |
| 0.05 | A005 | same | M = 47,736,424; ΔH = 46,301,096 (ΔH − M = −1,435,328); backup 357,064,978 (expected 404,800,006 − M = 357,063,582, +1,396); 1; 400,000/400,000 | `A005.*` |
| 0.10 | A010 | same | M = 95,472,848; ΔH = 94,290,768 (−1,182,080); backup 309,328,938 (+1,780); 1; m = n | `A010.*` |
| 0.20 | A020 | same | M = 190,945,696; ΔH = 189,725,968 (−1,219,728); backup 213,857,870 (+3,560); 1; m = n | `A020.*` |
| 0.10 | A010r (repeat) | same | M = 95,472,848; ΔH = 94,252,632 (−1,220,216); backup 309,328,938; m = n | `A010r.*` |
| 0.20 | A020r (repeat) | same | M = 190,945,696; ΔH = 189,696,632 (−1,249,064); backup 213,857,870; m = n | `A020r.*` |
| ratio | A | ΔH(0.20)/ΔH(0.10) | 2.0121; repeats 2.0126 | computed from the stderr lines |
| all A | R3 | live `[B` during the pause (class histogram) − A000's 393,112 B | 0.05: 47,757,280; 0.10: 95,504,200 / 95,503,248; 0.20: 191,040,824 / 191,066,608 (each within 0.13 MB of M) | `*.histo-B.txt` |
| all A | R4 during the pause | writer still open | e.g. A000 404,795,392 B (closed: 404,800,006) | `*.backup-pause.txt` |
| 0.20 + size 64 MiB | B | M; ΔH; backup; `[B` − A000 | M = 67,108,864; ΔH = 65,672,904 (−1,435,960); 337,693,274 B; 67,156,224 | `B.*` |
| 0.20, nomark | N | R1; ΔH; backup; `[B` | no BackupStore line, no "Created file"; ΔH = −458,216; no backup file; 400,976 B | `N.*` |
| 0.10, secondary sort | C | M; ΔH; ΔH/M; backup; `[B`; m/n | M = 95,472,848; ΔH = 191,989,728; **ΔH/M = 2.0109**; backup 219,153,411 B; live `[B` 195,006,336 B; 600/600 | `C.*` |
| all | shuffle | where the map output went | "Shuffling to disk since 404800002 is greater than maxSingleShuffleLimit (167077472)"; "finalMerge called with 0 in-memory map-outputs" (C: 314,574,302 B, same) | `*.containers/…_000003/syslog.shuffle`, `syslog` |
| all | jobs | client rc | 0 for all nine; NM stopped with `kill -9` after 5 s at teardown (no job running) | `cluster-run.log` |

The backup-file sizes of A005, A010, A020, B and C equal `trace_sim.py`'s source-only model to the byte (the model was
written for the audit with `maxMemory` 954,728,448 as one of its three trial values; the float product makes M 2–4 B
larger than the model's double product, which does not change any block).

### 4.2 Conclusion and logic

1. **Validity.** Unit: argLine confirmed from inside the JVM [observed: `BSCAP,instr`]; every W1 arm below 50.4 MB wrote
   past its limit and spilled, the 64 MiB arm did not [observed: `O4files`, O5 lines]; surefire 12/0/0 twice [observed:
   `rep*/…TestBackupStoreCap.txt`]. Cluster: four daemons up (`jps-start.txt`), all nine jobs rc 0 [observed:
   `cluster-run.log`]; reduce `-Xmx1024m` ParallelGC [observed: `launch_container.sh`, `maxMemory` in stderr]; the
   shuffle went to disk and no map output was in memory at the samples [observed: `syslog.shuffle` "Shuffling to disk",
   "finalMerge called with 0 in-memory"]; every A run exceeded its limit (405 MB of values vs M ≤ 191 MB) [observed:
   backup files]. Valid.
2. **Readings.** No outlier. ΔH sits 1.18–1.44 MB below M in every capped A/B run, as A7 (v) expected (P0 already holds
   the first 1 MiB block) [observed: stderr P0/P1]. The repeats agree with the first runs to 38 KB (A010) and 29 KB
   (A020) of ΔH and to the byte in M and backup size [observed]. C's ΔH/M = 2.011 is above the literal "1.8–2.0" of B3f
   but inside A9's frozen band [1.8, 2.05]; the excess over the model's arrays (≈ 1.1 MB) is consistent with C's larger
   P0-to-P1 reader/value buffers for 1 MiB records [inferred: C's P0 is 2 MB above A's].
3. **Matched rows.** Unit — **B2g row 1** "O2 ≤ maxSize + ~4 KB for every W1 value below 50.4 MB; O3 and the disk records
   as tabled; iteration count = N" with A5's conditions: every B2f cell met **exactly** (zero slack used), O2 − maxSize
   ≤ 3,808 B, K2 maxSize = `(int)(maxMemory × p)` with O3/O2 in A4's brackets and ratios 2.0002/2.0001, O3 = 0 at the
   default, count = N everywhere, rep 2 = rep 1; disallow evidence = a spill file and "Created file" in every capped arm
   [observed: `BSCAP` lines, O5 lines]. Also **B2g "W2 O2/maxSize ≈ 1.87"** (1.87497 ∈ [1.85, 1.90]): path (a)
   confirmed, the cap is approximate and below 2 × maxSize. Cluster — **B3g row 1** "ΔH ≈ M for each A run; backup file
   ≈ 404.8 MB − M; A 0.0 has ΔH ≈ 0 and the full file" with A9's numbers (all six A runs |ΔH − M| ≤ 1.44 MB, backups
   within 3.6 KB, "Created file" present, m = n, ratio 2.012/2.013), plus **"N shows ΔH ≈ 0 while A 0.20 shows
   ΔH ≈ 200 MB"** (positive control: −0.46 MB vs 189.7 MB), **"B gives M = 64 MiB regardless of percent"** (67,108,864;
   ΔH 65.7 MB) and **"C ΔH ≈ 1.8–2.0 × M"** (2.011, A9 band) [observed: `selfcheck.txt`, the files in §4.1].
4. **Excluded rows.** Unit: "O2 grows with N past maxSize" (Refuted) — O2 ends within 3,808 B of maxSize at every capped
   arm while 50,000 records were written; "O3 and O2 do not change across K1" (Refuted) — O2 runs 65,536 → 16,781,024;
   "at size 0 / percent 0.0, O3 > 0" (Refuted) — O3 = 0 in both; "W2 > 2" — 1.875; "W2 ≈ 1.0" — no; "64 MiB shows a spill
   file" — none; "K2 ≠" — equal; A5 rows (trace miss, records lost, rep mismatch, W2 in-between, K3 no exception) — none
   apply. Cluster: "ΔH ≫ M or OOM at 0.05" (Refuted) — ΔH < M in every run; "ΔH the same across A" (Refuted) —
   ΔH(0.20) − ΔH(0.05) = 143.4 MB; "C > 2.05 × M" — 2.011; "R1 missing" — present in all eight marked runs; A9 rows
   (ΔH between M + 5 and M + 10 MB, backup out of tolerance, m ≠ n, failed N control) — none.
5. **Observed vs. inferred.** (a) ΔH and the `[B` totals measure the cache's arrays: inferred from the N control (no
   store: ΔH −0.46 MB) and from the `[B` totals matching M to 0.13 MB, not observed object by object on the cluster
   (the unit tier's O2 observes them). (b) The memory/disk split on the cluster (e.g. 188,678 records in memory at 0.20)
   is inferred from the backup size by subtraction (B3d), and agrees with the model to the byte. (c) C's 1.1 MB above the
   model is attributed to reader/value buffers (inferred; inside tolerance, not load-bearing).
6. **Deviations and gaps.** A1/A6 use the prebuilt artifacts and distribution instead of the case's builds (same 3.4.2
   code; no patch). C ran on 600 input lines of my construction (A6). The cap is per key window (B1); multi-key
   accumulation was not exercised (one key per job). O6 is noisy for the first test in a JVM (informative only).
7. **Core question.** Usage follows the constraint: the cache's real heap equals maxSize to within 3.8 KB at seven
   `buffer.size` values and two `percent` values in the unit tier (parts 3, 4), and in a real reduce task the live heap
   grows by M − 1.2 MB at percent 0.05 / 0.10 / 0.20 (M = 47.7 / 95.5 / 190.9 MB) and by 65.7 MB at the 64 MiB override,
   while the N control stays flat (part 3). The disallow branch fired in every capped arm: the remainder went to
   `backup_0_0.out` (e.g. 213.9 MB at 0.20, 404.8 MB at the default 0.0) (parts 1, 3). So the key caps the BackupStore
   cache's heap — approximately: an adversarial value-size mix holds ≈ 2 × M (unit 1.875, cluster 2.011), because a
   closed block is charged only for its used bytes (path (a)).

**Conclusion (one line):** Unit — B2g row 1 (+ W2 "≈ 1.87" row) — **Confirmed** (caps; approximate, ≤ 2 × maxSize).
Cluster — B3g row 1 with the N, B and C rows — **Confirmed** (caps; C confirms the ≈ 2 × overshoot in a real task).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`python3 -I harness/selfcheck.py run1` re-parsed the raw surefire output of both reps (not the driver's lines) and the
reducer containers' `stderr`/`syslog`, the backup listings and the histogram lines: **99 PASS, 0 FAIL**
(`run1/selfcheck.txt`). Then the raw files were re-opened by hand:

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `rep1/…-output.txt` instr line (`-Xmx512m`, PS MarkSweep); `A020.containers/…_0004_01_000003/syslog.shuffle` "Shuffling to disk since 404800002 is greater than maxSingleShuffleLimit (167077472)", `syslog` "finalMerge called with 0 in-memory map-outputs"; `launch_container.sh` `-Xmx1024m -XX:+UseParallelGC`; `cluster-run.log` rc 0 ×9. |
| 2. Readings | yes | P0/P1 lines of A020, C, N re-read in `stderr`; A020's `gc.log` full GCs after System.gc() show ParOldGen 194,651 K at P2, consistent with P2 = 199.3 MB. |
| 3. Matched row | yes | Every unit number re-read against B2f (all exact); cluster M from `syslog` ("Created a new BackupStore with a memory of 190945696", "Created file: output/backup_0_0.out"), backup sizes from `*.backup-after.txt` (C: 219,153,411), `[B` from `C.histo-top.txt` (195,006,336). |
| 4. Excluded rows | yes | No row of B2g/B3g other than the matched ones fits; refuting rows each fail on a reading named in part 4. |
| 5. Observed vs. inferred | yes | (a) is supported by two independent observations (N control, `[B` totals); (b) and (c) are not load-bearing. |
| 6. Deviations and gaps | yes | No defect; the per-key scope is B1's own. |
| 7. Core question | yes | Follows B1: held heap tracks maxSize across the knob, spill takes the rest, the bound is < 2 × maxSize (W2) / ≈ 2 × (C, within A9's band). |

### 5.2 Run 2?

**No** — 2026-11-25. Both tiers rest on direct observations (exact array sums, logged maxSize, byte-exact backup files,
post-GC heap and live `[B` totals, two unit reps and two cluster repeats that agree), every self-check part holds, and
the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps on both tiers).

**Claim tested (B1):** for one key window of a reducer that uses `mark()`/`reset()`, the heap held by the BackupStore
memory cache is bounded by maxSize = `min(maxMemory × mapreduce.reduce.markreset.buffer.percent, 2^31−1)` (or
`mapreduce.reduce.markreset.buffer.size` when > 0): maxSize plus at most one record per block with uniform record sizes,
below 2 × maxSize for any record-size mix; every record beyond goes to the local-disk spill file; at the default 0.0 no
record is held in memory.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 + W2 "≈ 1.87" row (O2 = 65,536 / 1,048,576 / 4,194,304 / 8,390,512 / 16,781,024 B at `size` 64 KiB … 16 MiB, every B2f cell exact; 64 MiB control holds all 51,380,224 B; default 0 B; K2 5,148,508 / 10,297,016 = `(int)(maxMemory × p)`; W2 1.875 × maxSize) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — B3g row 1 + N, B, C rows (ΔH − M = −1.44 / −1.18 / −1.22 MB at 0.05 / 0.10 / 0.20, repeats agree; backups 357.1 / 309.3 / 213.9 MB vs 404.8 MB at 0.0; N ΔH −0.46 MB; B M = 67,108,864; C ΔH/M 2.011) | caps | run 1 + self-check | 2026-11-25 |

**Positive control** (not required for a positive estimate): unit 64 MiB arm (all 50,000 records in memory, no spill);
cluster N (`nomark`, ΔH −0.46 MB, no store) against A 0.20 (189.7 MB).

**Feedback filed:** `case-amended.md` — amendments A1–A9 (audit) and section D (D1, D2). Not written to the repository
(this run was told not to edit it); to file: copy `case-amended.md` over the case file, this file to
`hadoop/stage4-runtime-verification/jingsong/results/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous.md`,
`run1/` to `results/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous/run1/`, `harness/` to
`harness/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize--autonomous/`; update the `_INDEX.md` row
(stage 4: Confirmed — caps, unit + cluster, TP; sha256 of `case-amended.md` with section D), `queue.csv` order 41,
`FLOWCHART.md` counts.

**Notable findings.**
- **Memory holder worth an OOM look — path (a), confirmed at runtime.** `createInMemorySegment` (`BackupStore.java:506`)
  returns a closed block's unused tail to the budget while the segment keeps the whole array (`InMemoryReader.java:51`).
  With values whose size alternates small / just under 1 MiB, the cache holds ≈ 2 × maxSize: unit 15,728,402 B at
  maxSize 8 MiB (1.875×), cluster ΔH 191,989,728 B at M = 95,472,848 (2.011×, live `[B` 195.0 MB). So
  `markreset.buffer.percent` p can cost ≈ 2p of the reduce heap, on top of the shuffle's 0.70 (no cross-check, A3 (d));
  p ≥ ≈ 0.4 with such a value mix and other reduce-side state is an OOM candidate. Doc/upstream note: "percentage of
  memory" is not a hard bound.
- **Disk is uncapped:** the spill file has no size limit (`LocalDirAllocator` size −1, `BackupStore.java:577-578`); at the
  default 0.0 the whole 404.8 MB key window went to `output/backup_0_0.out`.
- **Small:** each closed block returns its unused tail, so the last block grows with the number of blocks (126 B per block
  at L = 1,012; 3,808 B at 16 MiB in the unit tier); maxSize is computed in `float` (`maxMemory × 0.05f` = 47,736,424 vs
  47,736,422 in double). Neither matters for the cap.

**Left on the node `pc91`:** `/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserveSpace-availableSize-run1/`
with `logs/` (unit, cluster, gzipped daemon logs, `driver.log`), `conf/` and `harness/` — 5.1 MB in all; `src/`, `hadoop/`,
`nn/`, `dn/`, `tmp/`, `nm-local/`, `nm-logs/`, `job/`, `pids/`, inputs deleted. No process running (checked 15:38 MST);
PID file `/mydata/s4/DRIVER-jingsong-h41.pid` removed; lock `/mydata/s4/NODE-LOCK` released at 15:38:47 MST.
