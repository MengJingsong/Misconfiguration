# mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize--autonomous — stage-4 results  <!-- file: results/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize--autonomous.md -->

> **Case:** [`mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize--autonomous.md) (Jingsong's queue, order 56; `HistoryFileManager.java:221`, `if (cache.size() > maxSize)` in `HistoryFileManager.JobListCache.addIfAbsent`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps only on some paths (bypass)** (row U4); cluster **Confirmed — caps only on some paths (bypass)** (row K5)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps only on some paths (bypass)` (counted as `caps`) at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4, A6–A8 and A9; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o56/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize--autonomous.md` carries the dated amendments A1–A9 and section D (edited
in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version frozen before run 1,
`run1/case.FROZEN-A9.md` the version after the runbook-defect fix A9).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-03 outside the repository (not yet committed; repository HEAD `be5528a7e`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `f65ee66a2be4db58c10861333b75b00f13e0101fee1d787cc5fa402ccd56853e` (`run1/case-as-filed.md`). **Frozen (after A1–A8, 2026-12-03 12:52:38 MST = 14:52:38 EST, before any reading): sha256 `345372cab707a412c699676f9137a843f02a5d94a7eba5530f17ef535d8a207b`** (`run1/case.FROZEN.md`). After the runbook-defect fix A9 (12:59 MST; §3): sha256 `1fda975045ce0d34a42349df558d4963caeeadbbfaa5db3c89ade24333936354` (`run1/case.FROZEN-A9.md`). Section D was added after the run, so the case file now differs from that copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `0e01c641220bebae41b94558df3d8795f19fdc21f456c72525da0dad6085ee8d`, identical before and after A9 (A9 sits above B2f); of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A6, B3g + A7/A8): `3345ba4ba4d1b9f8c2abec1b4cc45e30ef18b5eeb5aad9e34ef436ba3d493626`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestJobListCacheHeap.java` (B2 + A2, A9; md5 `54d96956`, first attempt `bd89b0e7`), `unit-run.sh` (`ebede4b5`), `GenJh.java` (B3c + A6, `46c43296`), `cluster-run.sh` (B3 + A5/A6, `3d77fcfa`), `driver.sh` (`eed048fc`), `amend.py` (wrote A1–A8, `99e7f815`). Instrument checks before run 1 (12:53 MST): `unit-run.sh --compile-only` BUILD SUCCESS; `GenJh.java` compiled against the distribution's `hadoop classpath`; all shell scripts `bash -n` clean. Known-answer checks inside the run: the existing `TestJobListCache` (2 tests) passed; the N = 0 baseline arm is the instrument check of D (it failed in the first attempt, §3). |
| **Tiers and values** | Unit: `JobListCache(maxSize, 604800000)` with maxSize = 1000 / 10000 / 100000 / `Integer.MAX_VALUE` and N = 200,000 `IN_DONE` entries, baseline N = 0, bypass maxSize = 10000 with 20,000 `IN_INTERMEDIATE` entries; one surefire JVM per arm, `-Xmx3g -XX:+UseSerialGC`. Cluster: one JobHistory server (`-Xms1g -Xmx1g -XX:+UseSerialGC`) per value of `mapreduce.jobhistory.joblist.cache.size` = 2000 / 20000 (default) / 200000 over 100,000 synthetic `done` entries, empty-`done` baseline, and the overshoot step at 2000 with 5,000 move-failed entries. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: JobHistory-server heap held by `JobListCache`; the operand is an entry count with a per-entry byte size b. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 1000/10000/100000 (+ uncapped); B3b 2000/20000 (default)/200000. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A6) | B2d (3)/B3d (3) used heap after GC; made the verdict instrument the class-histogram live bytes (`Total` after a full GC) with class counts, compared like with like (one JVM per arm; median of three rounds). |
| A. Core question | usage driven to the limit and past it | Met | N = 200,000 ≥ 2 × the largest capped value; cluster N = 100,000 > 2000, 20000. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | `≈` replaced by bands and ratio ranges. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid, control-failed and catch-all rows, an order and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Size = cap and the oldest ids evicted (lowest sequence left = N − cap + 1); cluster occupancy log line and REST count. |
| B. Logic | alternative explanations and their controls | Met | Uncapped/not-binding positive controls, N = 0 / empty-`done` baselines, class counts separate the structure from other heap, `cleaner.enable=false`. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` into the shared `~/.m2`, `start-dfs.sh` (no SSH to localhost), `mvn package -Pdist` replaced for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | One JVM per arm, reading procedure, waits with timeouts, bypass N fixed at 20,000 by arithmetic, step 6 made runnable. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc82` (`node1.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 657 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 12:47:56 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 200,000 entries (≤ 1 GB) in a 3 GB heap; cluster 200,000 zero-byte HDFS files, ≤ 100,000 entries in a 1 GB JobHistory heap. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `HistoryFileManager.java:156-201` (map, `AtomicInteger` size), `:214-288` (`addIfAbsent`, check `:221`, loop `:237`, pending branch `:240-262`, warnings `:269-282`), `:303-305` (`isFull`), `:358-372`, `:401-462` (`moveToDone`: missing summary only logged; any `Throwable` → `MOVE_FAILED`), `:609`/`:746-749` (`createJobListCache`), `:784-818` (`initExisting`, occupancy line `:815-817`), `:851-872`, `:950-1007`, `:1068-1082`; `JobHistory.java:92-99` (`initExisting` in `serviceInit`), `:135-136`; `JHAdminConfig.java:106-108`; `FileNameIndexUtils`, `JobHistoryUtils.historyLogSubdirectory`/`serialNumberDirectoryComponent` as used by the generator. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property checked from inside | A1 (2026-12-03) | `-am install` would overwrite the shared `~/.m2`. |
| 2 | One JVM per unit arm; warm-up; histogram live bytes as the heap instrument; server-like `JobIndexInfo`; bypass N = 20,000 | A2 | Shared-JVM before/after deltas carry earlier objects (case notes, method lesson 1); 50,000 intermediate entries mean ~1.2·10⁹ skip-list lookups. |
| 3 | Bands for every `≈`, ratio ranges, b spread | A3, A7 | `≈` is not decidable. |
| 4 | Complete B2g/B3g with order, verdict and Effect | A4, A8 | Every outcome needs a row; Effect fixed before readings. |
| 5 | Cluster on the node: distribution copy, `--daemon`, `ulimit -n`, env settings | A5 | No SSH to localhost; no `mvn package` needed. |
| 6 | Step 2 order, readings in every arm incl. the baseline, median of three rounds; step 6 with a namespace quota instead of `chmod 555` | A6 | The JobHistory server runs as the HDFS superuser, who bypasses permissions but not quotas. |
| 7 | B3c generator: `JobIndexInfo`'s start time is −1 by default, which `getDoneFileName` writes as `--1` and `getIndexInfo` cannot parse back (one WARN per entry) | Left for stage 3 (seen in the run, §4) | Harmless to the readings (the field is not used by the cache); costs 34 MB of log per 100,000 entries. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier, module tests from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `be5528a7e` → `$R/src` |
| Case-file version / harness | as filed `f65ee66a…` + A1–A8 (frozen `345372ca…`) + A9 (`1fda9750…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc82:/mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1/logs/` (gzipped; bulk data deleted) |

## 3. Runbook defects

1. **Unit tier, B2d heap instrument (A9).** First unit attempt (12:55:53–13:01:48 MST, logs `run1/unit-attempt1/`): the N = 0
   baseline arm read D = −3,201,552 B (histogram `Total` 5,937,256 B before, 2,735,704 B after; `run1/unit-attempt1/jlc-lines.txt`),
   so row U0 (|D| > 5 % of D(1000) = 1,604,128 B) made the tier Invalid. Cause: objects still alive at the first full GC
   (finalizable objects) were freed only by a later GC. Fix (A9, 12:59 MST, before the restart; claim, bands and rows unchanged,
   B2f–B2h hash unchanged): `System.gc()` + `System.runFinalization()` ×3 before every histogram, one histogram at JVM start and one
   discarded histogram right before "before". The unit tier restarted from its beginning (all six arms, 13:02:01–13:07:05 MST).
   The first attempt's other readings (sizes and class counts identical; D offset by about −3.2 MB in every arm) are not used.

No defect at the cluster tier: every step ran as written in the amended file.

## 4. Run 1

**Scope:** both tiers, all arms, step 6 included. Detached driver `harness/driver.sh` (PID 2194151 in
`/mydata/s4/DRIVER-jingsong-h56.pid`; ran unit attempt 1 then the cluster tier, exited 13:16:03 MST) and the unit restart
(PID 2197793 in `/mydata/s4/DRIVER-jingsong-h56-unit2.pid`, exited 13:07:05 MST); both PIDs checked gone and the files removed.
**Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`. The unit restart ran while the
cluster tier ran (separate JVMs; every reading is per JVM). Times: cluster 13:01:48–13:16:03 MST (pi 13:02:22–13:02:52; baseline
13:03:06–13:05:25; generator 13:05:25–13:05:58; caps 2000 13:06:19, 20000 13:08:47, 200000 13:11:24; step 6 13:13:59–13:15:45).

### 4.1 Readings

**Unit tier** — each arm's surefire report `Tests run: 1, Failures: 0, Errors: 0`; `TestJobListCache` 2 tests, 0 failures
(`run1/unit/*.txt`). Every JVM: `maxMemory=3113877504`, GC `Copy+MarkSweepCompact`, Java `1.8.0_514` (`JLC-JVM` lines). Values from
`run1/unit/jlc-lines.txt` (= the `JLC,` lines of the surefire outputs; excerpts `run1/unit/test*-output.excerpt.txt`).

| Arm | maxSize | N | `size()` / `values()` | Δ `HistoryFileInfo` | Δ `Path` / `URI` | seq left | D (histogram live bytes) | b = D / size | insert time |
|---|---|---|---|---|---|---|---|---|---|
| baseline | 1000 | 0 | 0 / 0 | 0 | 0 / 0 | — | 176,088 | — | 0 ms |
| cap1000 | 1000 | 200,000 | 1000 / 1000 | 1000 | 3000 / 3000 | 199,001–200,000 | 4,920,600 | 4,920 | 29.1 s |
| cap10000 | 10000 | 200,000 | 10000 / 10000 | 10000 | 30000 / 30000 | 190,001–200,000 | 47,762,616 | 4,776 | 28.2 s |
| cap100000 | 100000 | 200,000 | 100000 / 100000 | 100000 | 300000 / 300000 | 100,001–200,000 | 476,162,480 | 4,762 | 31.0 s |
| uncapped | `MAX_VALUE` | 200,000 | 200000 / 200000 | 200000 | 600000 / 600000 | 1–200,000 | 948,789,920 | 4,744 | 29.7 s |
| bypass (`IN_INTERMEDIATE`) | 10000 | 20,000 | 20000 / 20000 | 20000 | 60000 / 60000 | 1–20,000 | 95,711,472 | 4,786 | 74.4 s |

Ratios: D(10000)/D(1000) = 9.71; D(100000)/D(10000) = 9.97; D(uncapped)/D(100000) = 1.993; median b of the four arms 4,769 B, spread
+3.2 % / +0.2 % / −0.2 % / −0.5 %. Baseline |D| = 3.6 % of D(1000). Bypass: 10,000 `Waiting to remove IN_INTERMEDIATE` warnings after
`JLC-BEGIN`, the first `Total count is 10001`, the last `Total count is 20000` (`run1/unit/unit-run.log`,
`run1/unit/testIntermediateBypass-output.excerpt.txt`). Secondary `MemoryMXBean` deltas (Du) carry an offset of about −11 MB from an
inflated "before" reading in every arm (baseline Du = −11,149,784 B); not used (A2).

**Cluster tier** — Generator: 100,000 `.jhist` + 100,000 `_conf.xml` in 101 serial dirs, 0 errors (`run1/cluster/genjh-done.log`,
`done-count.txt`: 105 dirs, 200,000 files). Each server: `-XX:InitialHeapSize=1073741824 -XX:MaxHeapSize=1073741824 -XX:+UseSerialGC`,
ready in 4–14 s. Pi job `job_1796328122084_0001` succeeded and was listed (REST 1), moved aside before the baseline. Values from
`run1/cluster/readings.csv` and `run1/cluster/<arm>.r<n>.histo.txt`; log lines from `run1/cluster/jhs-<arm>.excerpt.txt`.

| Arm | Log occupancy | Live `HistoryFileInfo` (r1/r2/r3) | `Path` / `URI` | REST count (r1/r2/r3) | histogram `Total` r1 / r2 / r3 (median) | D = median − baseline | b = D / count | JMX used Δ (median) |
|---|---|---|---|---|---|---|---|---|
| baseline (empty `done`) | 0.0 % | 0 / 0 / 0 | 4 / 9 | 0 / 0 / 0 | 21,961,856 / 12,719,016 / 12,730,992 (12,730,992) | — | — | — |
| cap 2000 | 100.0 % | 2000 ×3 | 6004 / 6009 | 2000 ×3 | 33,885,256 / 22,590,464 / 22,604,536 (22,604,536) | 9,873,544 | 4,937 | 9,140,704 |
| cap 20000 | 100.0 % | 20000 ×3 | 60004 / 60009 | 20000 ×3 | 115,431,232 / 107,811,200 / 107,825,776 (107,825,776) | 95,094,784 | 4,755 | 95,571,536 |
| cap 200000 | 50.0 % | 100000 ×3 | 300004 / 300009 | 100000 ×3 | 494,902,608 / 485,949,240 / 485,967,872 (485,967,872) | 473,236,880 | 4,732 | 465,585,832 |

Ratios: D(20000)/D(2000) = 9.63; D(200000)/D(20000) = 4.98; median b 4,755 B, spread +3.8 % / 0 / −0.5 %. Round 1 of every server
carries about 9 MB of start-up garbage (settled by round 2), so the median is a settled reading in every arm.

**Step 6 (cap 2000, namespace quota 200,105 on `done`):** before: 2000 entries (REST 2000, live `HistoryFileInfo` 2000). 5,000 new
jobs (sequence 200,001–205,000) written to `done_intermediate/jason92/` (0 errors). The REST call that triggered the scan returned
**5000**; 60 s later live `HistoryFileInfo` **5000**, REST **5000**, histogram `Total` 48,714,424 B. Server log: 5,000 `Error while
trying to move a job to done` (`NSQuotaExceededException … quota=200105 file count=200106`), 3,000 `Waiting to remove MOVE_FAILED`
and 3,000 `Waiting to remove IN_INTERMEDIATE` warnings, the last `MOVE_FAILED … Total count is 4999` with `IN_INTERMEDIATE … Total count
is 1`; all 5,000 `.jhist` still in `done_intermediate` (`run1/cluster/cluster-run.log`, `overshoot-*.txt`, `overshoot-post.r1.histo.txt`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Six arms each in its own JVM with the argLine applied (3 GB, Serial GC); baseline |D| 3.6 % ≤ 5 % of D(1000) [observed: `run1/unit/jlc-lines.txt`, surefire reports].
2. **Readings** — nothing unusual; every count is exact.
3. **Matched row** — **U4**: capped `size()` = `values()` = maxSize; Δ `HistoryFileInfo` = maxSize and Δ `Path` = 3 × maxSize exactly; lowest sequence left = N − maxSize + 1; uncapped 200,000; D ratios 9.71 / 9.97 (in [8, 12]) and 1.993 (in [1.8, 2.2]); every b within ±25 % of the median (max +3.2 %); bypass `size()` = 20,000 > 10,000 with 10,000 warnings ending `Total count is 20000` [observed: same files, `unit-run.log`].
4. **Excluded rows** — U0: valid as above. U1: uncapped size 200,000 and D(uncapped) = 1.99 × D(100000) > 1.1 ×. **U2 (Refuted)**: no capped arm above maxSize. **U3 (Refuted)**: Δ `HistoryFileInfo` = maxSize (not ≈ N); D(100000)/D(1000) = 96.8 ≥ 2. U5: the bypass arm kept 20,000 > 10,000.
5. **Observed vs. inferred** — all observed (map size, live objects and live bytes after a full GC). Inferred only that the live-byte difference is the cache's: the class counts rise exactly with the entry count and the N = 0 arm moves 176 KB.
6. **Deviations and gaps** — A9 restart (§3). The synthetic file names carry start time −1, so `getIndexInfo` logged one WARN per entry (202,000 per capped arm); the cached `JobIndexInfo` objects are the same either way.
7. **Core question** — the cap bounds the entries and the heap they retain: D = size × 4.7–4.9 KB, linear in `min(N, maxSize)` over two decades, and the oldest ids are evicted; with no binding cap the same workload retains 949 MB. Entries whose move is pending are not evicted, so 20,000 intermediate entries stay in a 10,000 cache (96 MB).

**Conclusion (unit):** U4 — **Confirmed — caps only on some paths (bypass)**.

**Cluster tier**

1. **Validity** — valid. 100,000 `.jhist` written and parsed (occupancy 100.0 % at 2000); every server logged the occupancy line and served HTTP within 14 s; baseline present [observed: `genjh-done.log`, `done-count.txt`, `cluster-run.log`].
2. **Readings** — nothing unusual beyond the round-1 start-up garbage (handled by the median, as A6 froze).
3. **Matched row** — **K5**: occupancy 100.0 / 100.0 / 50.0 %; live `HistoryFileInfo` 2000 / 20000 / 100000 in all rounds (in the bands); REST 2000 / 20000 / 100000 exactly; D ratios 9.63 (in [7.5, 12.5]) and 4.98 (in [4, 6]); b within ±30 % of the median (max +3.8 %); step 6 kept 5000 > 2000 entries with 5,000 move errors and the `Waiting to remove` warnings [observed: `readings.csv`, `*.histo.txt`, `jhs-*.excerpt.txt`, `overshoot-*.txt`].
4. **Excluded rows** — K0/K1: generator and parsing as required. K2: REST 100,000 at 200000; D(200000) = 4.98 × D(20000). **K3 (Refuted)**: live `HistoryFileInfo` = cap. **K4 (Refuted)**: REST = cap with nothing pending. K6: step 6 exceeded the cap.
5. **Observed vs. inferred** — all observed; b is derived (D / count), as B3d says.
6. **Deviations and gaps** — none from the amended runbook. Same start-time WARN as the unit tier (100,000 lines per server start, 34 MB of log at cap 200000).
7. **Core question** — at the default 20,000 the server keeps 20,000 entries and 95 MB of heap for them; at 2,000, 9.9 MB; with the cap not binding (200,000), all 100,000 entries and 473 MB of a 1 GB heap. The disallow branch is shown by the evicted entries (cache = cap while 100,000 files are on disk) and by the occupancy line. When moves to `done` fail, every failed entry stays and the cache grows past the cap (5000 at cap 2000).

**Conclusion (cluster):** K5 — **Confirmed — caps only on some paths (bypass)**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the seven surefire summaries (`Tests run: 1 … 0 failures` ×6, `TestJobListCache` 2 tests) and the `JLC-JVM` lines (3,113,877,504 B, Copy+MarkSweepCompact). Cluster: re-read the six occupancy lines in `jhs-*.excerpt.txt` (0.0 pi, 0.0 baseline, 100.0, 100.0, 50.0, 100.0 overshoot) and the `VM.flags` lines in `cluster-run.log`. |
| 2. Readings | yes | Re-read `cap2000.r2`, `cap20000.r3`, `cap200000.r3`, `baseline.r3`, `overshoot-post.r1` histograms directly: `HistoryFileInfo` 2000 / 20000 / 100000 / absent / 5000, `Total` 22,590,464 / 107,825,776 / 485,967,872 / 12,730,992 / 48,714,424 — as in §4.1. |
| 3. Matched row | yes | U4 and K5 re-applied band by band from recomputed ratios (9.71, 9.97, 1.993; 9.63, 4.98) and b spreads (≤ 3.2 %, ≤ 3.8 %). |
| 4. Excluded rows | yes | The refuting rows need a size or live count above the cap with nothing pending, or flat D; none occurs. |
| 5. Observed vs. inferred | yes | The attribution of D to the cache rests on exact class counts (3 `Path`, 1 `JobIndexInfo`, 1 `JobIdPBImpl`, 1 skip-list node per entry) and on the baselines (176 KB unit; the cluster's settled baseline rounds differ by 12 KB). |
| 6. Deviations and gaps | yes | A9 changed the instrument only, before the restart; the B2f–B2h hash is unchanged. The start-time WARN affects logging only. The unit restart overlapped the cluster tier; all readings are per JVM. |
| 7. Core question | yes | Both tiers: retained heap = min(N, cap) × ~4.8 KB with eviction observed; the move-pending bypass observed at both tiers. |

### 5.2 Run 2?

**No** (2026-12-03). Both tiers match their rows with exact counts and ratios well inside the bands; the conclusion rests on
observed objects; the bypass is the one the case file predicted (not a new one), so the result neither refutes the case nor confirms
an unexpected bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps only on some paths (bypass)`
(counted as `caps`) at the unit and the cluster tier.

**Claim tested (B1):** the number of job entries held by the JobHistory server's job-list cache, and the heap they retain, equals
`min(N, mapreduce.jobhistory.joblist.cache.size)` × (per-entry bytes) once eviction runs; when the cap binds, retained heap stays
flat as N grows; move-pending (intermediate) entries are exempt and can exceed the cap. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U4) | caps only on some paths (bypass) | run 1 (after A9 restart) + self-check | 2026-12-03 |
| Cluster | **Confirmed** (K5) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-03 |

**Outcome-class reason:** estimate `positive`; both tiers show retained heap = min(N, cap) × ~4.8 KB with oldest-first eviction, and
the predicted move-pending bypass → true positive.

**Per-entry size (a miss of the filed estimate, not of the claim):** b = 4.7–4.9 KB at both tiers, above the filed 1–4 KB. The
fixed-size objects are about 0.45 KB per entry (3 × `URI` 80 B, 3 × `Path` 16 B, `JobIndexInfo` 64 B, `HistoryFileInfo` 40 B,
`JobIdPBImpl` 32 B, node 24 B); the rest is the `char[]` of the three URIs' path strings. At the default 20,000 that is about 95 MB, and
a cap of 200,000 with that many jobs would need about 950 MB — more than the 1 GB server heap after its baseline.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- A JobListCache full of move-pending entries is unbounded: with moves to `done` failing (here a namespace quota), 5,000 entries stayed
  at cap 2000, and every insert above the cap walks the whole map (O(N) per insert; 20,000 intermediate inserts took 74 s against
  29 s for 200,000 `IN_DONE` inserts in the unit tier) and logs one warning per pending state.
- `chmod` on `done` cannot make moves fail when the server runs as the HDFS superuser (the case file's B3e step 6); a quota does.
- `FileNameIndexUtils.getDoneFileName` writes a `JobIndexInfo` start time of −1 as `…-default--1.jhist`, which `getIndexInfo` cannot
  parse back (`NumberFormatException: For input string: ""`, one WARN per file at every server start).

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc82:/mydata/s4/NODE-LOCK` taken 12:47:56 MST, released 13:17:27 MST. Both driver PIDs (2194151, 2197793) had exited;
`DRIVER-jingsong-h56.pid` and `DRIVER-jingsong-h56-unit2.pid` removed. Daemons stopped by `cluster-run.sh` (`leftover-after-stop.txt`
empty; the NodeManager needed the daemon script's `kill -9` after 5 s). Checked afterwards: no Java process of any user on `pc82`, none
of ports 9000/9870/9864/9866/9867/9868/8030–8033/8088/8040/8042/10020/19888/10033/13562 listening, no surefire JVM. The HDFS quota was
cleared before shutdown. Deleted on the node: distribution copy, source copy, NameNode/DataNode data, NM local and log dirs, tmp,
generator classes (kept: `logs/` gzipped, `harness/`, `conf/`; 18 MB). Earlier run folders on `pc82` were not touched. Nothing was
started on the session machine besides `ssh`/`scp` and bounded polling loops, all finished.
