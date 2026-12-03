# mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit--autonomous — stage-4 results  <!-- file: results/mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit--autonomous.md -->

> **Case:** `mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit--autonomous` (Jingsong's Hadoop queue, order 47; `Task.java:792`, `if (localWritesSize > fsLimit)` in `Task.TaskReporter.DiskLimitCheck.run()`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps** (row UV1); cluster **Not confirmed — caps** (row K5: every failed task was retried, up to 4 attempts, although the trace says fast-fail; also the default-interval arm C4 missed its bound with a peak 2.53 × the unlimited control)
>
> **Outcome class:** **weak true positive** — stage-3 estimate `positive`; unit effect `caps` (Confirmed); the cluster tier did not settle (Not confirmed), so the class comes from the unit tier alone ([definition](../../../../stage4-runtime-verification/README.md#outcome-class), weak classes rule of 2026-10-29)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4 and A8/A9; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o47/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit--autonomous.md` (same folder) carries the dated amendments A1–A9
and section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Not yet in the repository (repository HEAD `84e04e988`); the file stage 3 wrote at `~/writeup-hadoop/out/o47/` had sha256 `82382b9a2b2ec5f1388a30c46249ac52de32443c74babf37790321b3094c46b2` (copy `run1/case-as-filed.md`). **Frozen version (after amendments A1–A9, 2026-12-03 10:48:14 MST = 12:48:14 EST, before any reading): sha256 `c7e4064f69dc15c933cf272766e8c9979b1812258804dbe241a55e9d9d41819f`** (read-only copy `run1/case-amended.FROZEN.md`). Section D was added after the run, so the case file now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `d1cfd5115ee842d7d68f4dc86559de2f55e519166f2ddb519bb6a6aa6944e4a5`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A8, B3g + A9): `f8a23198c37338a15b04e65040a69a080258ab7a1d70791502e5c7ba65bc30e1`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `testSingleDiskLimitBoundary.java` (B2a method + A2, md5 `55173cbc`), `unit-run.sh` (`91dd9f2e`), `cluster-run.sh` (B3a/B3e + A5–A7, `dcdb05b0`), `driver.sh` (`bb0509e6`); `analyze.py` (A6 readings, written after the run, reads only the copied logs). Instrument checks before run 1: `unit-run.sh --compile-only` at 10:47:05–10:47:20 MST, test method inserted (`git diff --stat`: 53 insertions), `BUILD SUCCESS`; `cluster-run.sh` and `driver.sh` `bash -n`; the known-answer arm U0 (stock `testScratchDirSize`) runs first in the driver and passed (§4). |
| **Tiers and values** | Unit: (L, kill, interval) = U1 (1 MiB, true, 100 ms), U2 (4 MiB, true, 100 ms), U3 (1 MiB, true, 1000 ms; stop at 8 × cap), U4 (1 MiB, false, 100 ms), U5 (−1, true, 100 ms); two local dirs, phase 1 0.75·cap in each, phase 2 16 KiB per 10 ms into dir 1. Cluster: pseudo-distributed, one NM local dir; teragen 20,000,000 rows (2,000,000,000 B), terasort 1 reducer; C0 L = −1, C1 1 GiB, C2 512 MiB, C3 512 MiB kill off (C0–C3 with 1000 ms check and report intervals), C4 512 MiB with default intervals (5000 / 6000 ms). |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: apparent bytes of the job's appDir on one NM local dir (`FileUtil.getDU`). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Unit 1 MiB / 4 MiB / −1 (default); cluster −1 / 512 MiB / 1 GiB, plus kill off and default intervals. |
| A. Core question | real resource measured, not only the counter | Met | Unit reads `getDU` of each dir (the operand itself, the files are real); cluster samples `du -sb --apparent-size` of the appDir every 0.5 s — the same quantity, measured outside the JVM. Gap (named in A3 of the case): apparent size, not allocated blocks. |
| A. Core question | usage driven to the limit and past it | Met | Unit phase 2 runs to 4 × cap; cluster control reaches ≥ 1.8 GB against 0.5–1 GiB limits (B3c arithmetic). |
| A. Core question | positive control (negative estimate) | n/a | Estimate `positive`; L = −1 and kill-off arms are the controls (B2h, B3h). |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction in numbers or a clear relation | Partly → Met (A3, A6, A8) | B2f's "≈ ≤" and B3f's "R × about 5 s" made into bounds; R defined (max 5-s increase of the control series / 5 s). |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A9) | Added: invalid run, overshoot over bound, retry, kill-off fails, control too small, catch-all; verdict and Effect per row; row order fixed. |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met | Peak bounds per L plus the C1 − C2 difference; the ERROR line, `Task exceeded the limits`, exit 69 and the AM `exited :` line are the disallow evidence. |
| B. Logic | alternative explanations and their controls | Met | Other local-write check left at −1; NM disk health checked before/after; L = −1 and kill-off arms; phase 1 rules out a sum over disks. |
| C. Specific | a human can follow it | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `~/hadoop-3.4.2`, `-am install`, `start-dfs.sh`/`start-yarn.sh` do not work on the node. |
| C. Specific | values, workload, commands, observables, stop conditions exact | Partly → Met (A2, A6, A7) | U3's writer could stop at 4 × cap before a 2-s lag (A2b); sampler and attribution defined; run names; timeouts. |
| D. Runnable | harness and prerequisites | Met | `pc72` (`node2.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 706 GB free on `/mydata`, 123 GiB available RAM, no Java process, none of the Hadoop ports listening; lock taken 10:41:45 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 16 MiB on disk. Cluster: 2 GB input = 16 splits of ≤ 128 MiB, ≈ 2 GB of final map output kept to job end, plus the reducer's on-disk shuffle; 7 × 1 GiB containers + AM in 8 GiB. |
| D. Runnable | load-bearing citations spot-checked | Met | `systems/hadoop/source` (`git status` clean): `Task.java:761-813` (check at **`:792`**, ERROR `:800`, WARN `:803`, `break`), `:840-842`, `:851-931` (`checkTaskLimits` only when `sendProgress`; `fatalError(…, true)`; `terminate(69)`), `:961-975`; `MRJobConfig.java:55-70`; `mapred-default.xml:74-89`; `MRJobConfUtil.java:62-69`; `FileUtil.java:713-730`; `YarnChild.java:277-281`; `TaskAttemptListenerImpl.java:295-308`; `TaskImpl.java:1070-1082`; `TestTaskProgressReporter.java:194-264` (fixture as used); `ExitUtil.resetFirstExitException` exists. All as cited. **Not checked at the audit:** the attempt-side path from `TaskAttemptFailEvent(fastFail)` to `TaskImpl` (see §8: it drops the flag). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, one mvn JVM per arm | A1 (2026-12-03) | `~/hadoop-3.4.2` does not exist on `pc72`; never install into the shared `~/.m2`. |
| 2 | Print the knobs read inside the JVM; stop U3 at 8 × cap; print `du_cross`, `writes` | A2 | Observe that `-D` reached the test; U3 could otherwise read as "no exit". |
| 3 | Exact unit bounds and log-line counts | A3 | Decidable before any reading. |
| 4 | Complete B2g with verdicts | A4 | Every outcome needs a row. |
| 5 | Distribution copy, `--daemon`, `ulimit -n`, timeouts | A5 | No SSH to localhost; bounded waits. |
| 6 | Define sampler, peak, R, attribution, exit 69, one attempt, job state | A6 | B3f's terms must be decidable. |
| 7 | Run names and order | A7 | — |
| 8 | B3f bounds per arm | A8 | "≈"/"about" must be decidable. |
| 9 | Complete B3g with verdicts and row order | A9 | Every outcome needs a row. |
| 10 | The overshoot term should include the task's own lifetime: a task that ends before the comm thread acts is never killed | Left for stage 3 (found in the run, §8) | Changes B1. |
| 11 | Trace the attempt state machine for `fastFail` (`TaskAttemptImpl`) | Left for stage 3 (§8) | A3 step 7 is wrong for RUNNING attempts. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3, offline (unit tier); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `84e04e988` → `$R/src` |
| Case-file commit / harness | not committed (frozen sha256 `c7e4064f…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB, 2 % used) |
| Full logs | `pc72:/mydata/jingsong-s4/mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit-run1/logs/` (16 MB; same content as `run1/`) |

## 3. Runbook defects

None. Every step ran as written in the amended file (A1–A9 were made at the audit, before run 1).

## 4. Run 1

**Scope:** both tiers, all arms. One detached driver (`harness/driver.sh`, PID 3172067, recorded in
`/mydata/s4/DRIVER-jingsong-h47.pid`, exited by itself at 11:06:07 MST). **Command logs:** `run1/driver.log`,
`run1/unit/mvn-*.log`, `run1/cluster/*-client.log`. Times: unit 10:48:15–10:50:08 MST; cluster 10:50:08–11:05:53 MST
(teragen 10:50:26–10:51:17; C0 10:51:34, C1 10:55:31, C2 10:57:32, C3 10:59:06, C4 11:02:38–11:05:27).

### 4.1 Readings

**Unit tier** — every arm `Tests run: 1, Failures: 0, Errors: 0` (`run1/driver.log`, `run1/unit/mvn-U*.log`); `S4` lines
from `run1/unit/U*/org.apache.hadoop.mapred.TestTaskProgressReporter-output.txt`.

| Arm | `S4 cfg` (L, kill, interval, stopmult) | Phase 1 du1 / du2 / exited | Phase 2 du1_at_stop | exited | lag_ms | du_cross / writes | check-thread line (`[disk limit check thread]`) | `Task exceeded the limits` lines | A3 |
|---|---|---|---|---|---|---|---|---|---|
| U0 (stock) | — | — | — | — | — | — | — | — | `testScratchDirSize` passed |
| U1 | 1048576, true, 100, 4 | 786432 / 786432 / false | 1,277,952 (L + 229,376) | true | 147 | 1,064,960 / 30 | 1 ERROR, `current size is 1130496 the limit is 1048576` | 1 | holds (≤ L + 524,288; ≤ 250) |
| U2 | 4194304, true, 100, 4 | 3145728 / 3145728 / false | 4,407,296 (L + 212,992) | true | 135 | 4,210,688 / 77 | 1 ERROR, `… 4259840 the limit is 4194304` | 1 | holds |
| U3 | 1048576, true, 1000, 8 | 786432 / 786432 / false | 3,948,544 (L + 2,899,968) | true | 1854 | 1,064,960 / 193 | 1 ERROR, `… 2375680 the limit is 1048576` | 1 | holds (≤ L + 3,355,443; ≤ 2100) |
| U4 | 1048576, false, 100, 4 | 786432 / 786432 / false | 4,194,304 | false | −1 | 1,064,960 / 208 | 1 WARN, `… 1130496 the limit is 1048576` | 0 | holds |
| U5 | −1, true, 100, 4 | 786432 / 786432 / false | 4,194,304 | false | −1 | −1 / 208 | 0 | 0 | holds |

**Cluster tier** — values from `run1/cluster/analyze-out.txt` (`harness/analyze.py` over `run1/cluster/C*-du.log` and
`run1/cluster/C*-nmlogs/`), job states from `C*-client.log` and `C*-appstatus.txt`, exit codes from the NodeManager log
(`run1/cluster/hadoop-jason92-nodemanager-*.log.gz`), attempts from the AM `syslog` (`C*-nmlogs/<app>/container_*_000001/syslog`).
Input: `/tg` 2,000,000,000 B (`run1/cluster/tg-du.txt`). NM: 1 RUNNING node before and after every run, none unhealthy
(`C*-node-before.txt`, `C*-node-after.txt`).

| Run | L / kill / intervals | Final state (failed task) | peak (B) | peak − L | first sample > L | check lines (`the limit is`) | AM `exited : Task exceeded` | containers with exit 69 | attempts of the failed task |
|---|---|---|---|---|---|---|---|---|---|
| C0 | −1 / true / 1 s | SUCCEEDED | **4,805,278,010** | — | — | 0 | 0 | 0 | — |
| C1 | 1 GiB / true / 1 s | FAILED (`m_000000`) | **1,681,380,483** | 607,638,659 | 17:55:54.20Z (1,189,470,785) | 30 ERROR (1073741824) | 28 | 28 | **4** (`_0`…`_3`) |
| C2 | 512 MiB / true / 1 s | FAILED (`m_000004`) | **929,155,689** | 392,284,777 | 17:57:53.51Z (683,353,235) | 48 ERROR (536870912) | 46 | 43 | **4** |
| C3 | 512 MiB / false / 1 s | SUCCEEDED | **4,824,260,106** | — | 17:59:27.34Z | 17 WARN (536870912) | 0 | 0 | — |
| C4 | 512 MiB / true / default | FAILED (`r_000000`) | **12,173,866,613** | 11,636,995,701 | 18:03:00.16Z (676,460,432) | 20 ERROR (536870912) | 4 (all `r_000000`) | 4 | **4** (`r_000000_0`…`_3`) |

**R** = 421,146,727 B/s (largest increase over ≤ 5 s in C0: 2,105,733,633 B). Bounds: C1 L + 5R = 3,179,475,457; C2 L + 5R =
2,642,604,545; C4 L + 14R = 6,432,925,084. C1 − C2 = 752,224,794; |C1 − C2 − 512 MiB| = 215,353,882 ≤ 5R = 2,105,733,633.
Peak / C0 peak: C1 0.350, C2 0.193, C3 1.004, C4 **2.533**.

Attempts across all failing tasks (AM `exited :` lines by attempt number): C1 maps `_0` 9, `_1` 9, `_2` 9, `_3` 1; C2 maps 14 / 14 /
14 / 4; C4 reduce 1 / 1 / 1 / 1. The client logs show the same `_0`–`_2` FAILED lines. `mapred job -list-attempt-ids … failed`
(through the JHS) returned no attempt ids for any run (`C*-attempts.txt`), so it is no cross-check (gap, §4.2).

**AppDir size around the crossing** (sampled, `C*-du.log`; t = first sample > L):

| Run | t − 2 s | t | t + 2 s | t + 5 s | t + 10 s | t + 20 s | t + 30 s | t + 60 s | t + 90 s |
|---|---|---|---|---|---|---|---|---|---|
| C1 | 0.520 GB | 1.189 | 1.679 | 1.680 | 1.681 | 1.680 | 1.679 | 1.679 | 0 (app gone) |
| C2 | 0.119 | 0.521 | 0.927 | 0.929 | 0.929 | 0.927 | 0.928 | 0 | 0 |
| C4 | 0.114 | 0.520 | 1.669 | 0.978 | 1.498 | 4.025 | 4.161 | 8.390 | 12.053 |

**C4 detail.** The 16 map attempts' check threads all logged the ERROR line (18:03:00–18:03:16Z, `current size` 0.62–2.27 GB),
but no map was terminated: each map logged `done` and no `Task exceeded the limits` (e.g. `C4-nmlogs/…/container_…_0006_01_000008/syslog`,
`m_000006_0`; `MAP completed` lists all 16 maps with attempt `_0`). The status set by the check thread is acted on only by the
communication thread on a progress-report wake with the progress flag set (`Task.java:872-881`); with 5 s / 6 s intervals the maps
finished first. The reducer attempts (each shuffling about 2 GB into the appDir) were terminated with exit 69, but each was
retried (4 attempts, 18:03:27, 18:03:45, 18:04:08, 18:04:31Z) and the failed attempts' files stay in the appDir until the
application ends, so the appDir grew to 12.17 GB.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. U0 passed [observed: `run1/unit/mvn-U0.log`]; every arm printed its `S4` lines and `S4 cfg` equals
   the arm's knobs, so surefire passed the `-D` properties [observed: `run1/driver.log`, `run1/unit/U*/…-output.txt`].
2. **Readings** — nothing unusual. Phase 1 never exited although the sum over the two dirs (1.5 × cap) exceeded L.
3. **Matched row** — **UV1**: every A3 cell holds — kill arms exit with du1_at_stop L + 229,376 / + 212,992 / + 2,899,968 within
   + 524,288 / + 524,288 / + 3,355,443 and lags 147 / 135 / 1854 ms within 250 / 250 / 2100; kill off and L = −1 do not exit and
   stop at 4,194,304; one check-thread line per limited arm (ERROR in U1–U3, WARN in U4) ending `the limit is <L>`; one
   `Task exceeded the limits` line in U1–U3, none in U4/U5 [observed].
4. **Excluded rows** — UV0: U0 passed, all `S4` lines present and matching. UV2: all kill arms exited. UV3: no phase 1 exit.
   UV4: U4, U5 `exited=false`. UV5: all bounds and counts hold. UV6: UV1 fits.
5. **Observed vs. inferred** — inferred: that the lag is the check interval plus the progress interval [inferred from the
   code; U3's 1854 ms vs U1's 147 ms scales with the interval]. The rest is observed.
6. **Deviations and gaps** — one reading of A3's wording: A3 asks for "exactly one `too much data in local scratch dir` line,
   at ERROR" and "at least one `Task exceeded the limits` line". The `Task exceeded the limits` line necessarily carries the
   same text (the exception message is `diskLimitCheckStatus`, `Task.java:840-842`), so a plain substring count gives 2 in
   U1–U3; A3 is read as the check thread's line (`[disk limit check thread]`, `Task.java:800/803`), which is 1 in each arm.
   The literal reading would make A3 contradict itself (both conditions cannot hold together), so this is not a reading
   tuned to the data.
7. **Core question** — usage follows the constraint: the per-dir operand is held to L plus one writing interval of
   overshoot, scaled by the interval (U1/U3), following L (U1/U2), and only when the limit is on with kill (U4/U5).

**Conclusion (unit):** UV1 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid (K0 does not fit). All daemons up (`run1/cluster/jps-start.txt`), 1 RUNNING healthy NM before and after
   each run; every limited run's check lines carry its own L (1073741824 / 536870912); no job hit the 20-min timeout; every run
   has 139–352 sampler rows [observed].
2. **Readings** — the 1-s limited runs plateau within 2 s of the crossing (C1 at 1.68 GB, C2 at 0.93 GB) and stay flat until the
   application ends; C4 grows to 12.17 GB, above the unlimited control [observed: `C*-du.log`].
3. **Matched row** — **K5** (first fitting row in A9's order): "a failed task has more than one attempt" — C1's `m_000000`,
   C2's `m_000004` and C4's `r_000000` each have 4 attempts, all failing with `Task exceeded the limits` and exit 69
   [observed: AM syslogs, client logs, NM log].
4. **Excluded rows** — K0 (above). K2: C1 and C2 FAILED. K6: C0 and C3 SUCCEEDED. K7: C0 peak 4.81 GB ≥ 1.8 GB.
   K3: C1/C2 peaks are 0.350 / 0.193 of C0 (< 0.9). After K5, rows K8 (attribution and exit 69 present in C1, C2, C4) and K4
   would not be reached; K4 would also fit (C4's peak 12.17 GB is over L + 14R = 6.43 GB) and K1 cannot (the one-attempt
   item and C4's bound fail).
5. **Observed vs. inferred** — inferred: (a) why the retries happen: `TaskAttemptImpl.MoveContainerToFailedFinishingTransition`
   (RUNNING → FAIL_FINISHING_CONTAINER on `TA_FAILMSG`, `TaskAttemptImpl.java:322-324`, `:209-211`) calls
   `notifyTaskAttemptFailed(taskAttempt, false)` (`:2464`), so `TaskImpl` never sees `fastFail` for a running attempt and retries
   up to `mapreduce.map/reduce.maxattempts` = 4 [inferred from the source; consistent with the AM log's
   `RUNNING to FAIL_FINISHING_CONTAINER` transitions and 4 attempts]. (b) Why C4's maps were not killed: the communication thread
   acts on the status only on a 6-s report wake with progress set [inferred from `Task.java:851-881`; observed: ERROR line then
   `done`, no `Task exceeded` line, in each map syslog].
6. **Deviations and gaps** — none from the frozen runbook. Gap: the JHS attempt listing returned nothing, so "one attempt" rests on
   the AM syslog and the client log (two independent sources that agree).
7. **Core question** — with 1-s intervals the limit bounds the appDir (C1, C2 plateau far below the 4.81 GB control, overshoot
   0.39–0.61 GB, the C1 − C2 difference 0.75 GB vs 0.5 GiB), but the fast-fail path is not as traced (each failed task is retried
   3 times), and at the default intervals the limit did not bound usage at all (C4 peak 2.53 × the control: maps finish before
   the kill and the retried reducer attempts each add a shuffle's worth of files).

**Conclusion (cluster):** K5 — **Not confirmed — caps** (per attempt; fast-fail not as traced).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/driver.log` (six arms `Tests run: 1, Failures: 0`), each `run1/unit/U*/…-output.txt` `S4 cfg` line; cluster `jps-start.txt`, `C*-node-before/after.txt` (1 RUNNING, 0 UNHEALTHY), `C*-appstatus.txt` Final-State, sampler row counts in `analyze-out.txt`. |
| 2. Readings | yes | Re-grepped the check-thread lines and their `current size … the limit is …` endings in U1–U4 and in `C3-nmlogs` (17 WARN, all `536870912`); recomputed the around-crossing table from `C1/C2/C4-du.log`. |
| 3. Matched row | yes | A9's order applied row by row; K5 re-read from two sources: AM `syslog` `exited :` lines by attempt number (C1 9/9/9/1, C2 14/14/14/4, C4 1/1/1/1) and the client `Task Id : … Status : FAILED` lines (`_0`–`_2` in each). |
| 4. Excluded rows | yes | K3 needs ≥ 0.9 × C0 for C1 or C2 (0.350, 0.193). K6: C0/C3 SUCCEEDED. K8: AM `exited :` lines and NM `Exit code: 69` (C1 28, C2 43, C4 4 containers) present. |
| 5. Observed vs. inferred | yes | The fast-fail drop is read from the pinned source (`TaskAttemptImpl.java:2454-2465`, `:322-324`) and matches the AM's state transitions; it explains, it is not needed for the row (K5 rests on the attempt counts). |
| 6. Deviations and gaps | yes | Unit A3 line-count reading recorded (§4.2 unit 6); JHS listing gap recorded. |
| 7. Core question | yes | Unit: caps, following L and the interval. Cluster: caps per attempt with 1-s intervals; the job-level bound is weaker than traced (retries) and fails at default intervals (C4). The verdict wording follows A9 (K5 → Not confirmed — caps). |

### 5.2 Run 2?

**No** (2026-12-03). The unit tier matches exactly; the cluster verdict rests on observed attempt counts in two sources, and a
repeat would not change a K5 match (the retry follows from the source). The C4 amplification is a single run and is reported as
such in §8.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** — unit Confirmed (`caps`); cluster Not confirmed, so the
class comes from the unit tier alone (rule of 2026-10-29).

**Claim tested (B1):** with `mapreduce.job.local-fs.single-disk-limit.bytes = L ≥ 0` and kill on, a job whose appDir on one local
disk grows past L fails, its tasks terminated with exit 69 and "too much data in local scratch dir", and the appDir peak stays
within L plus a bounded overshoot; with L = −1 or kill off the same workload grows past L and succeeds. "Confirmed" means this
claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (UV1) | caps | run 1 + self-check | 2026-12-03 |
| Cluster | **Not confirmed** (K5) | caps (per attempt; fast-fail not as traced) | run 1 + self-check | 2026-12-03 |

**Outcome-class reason:** estimate `positive`; unit tier Confirmed — caps; cluster tier Not confirmed (K5) → weak true positive.

**Owner call.** K5 was reached first in A9's frozen order, and its frozen effect is `caps`. But the default-interval arm C4 is not a
cap: with the limit at 512 MiB the job's appDir reached **12.17 GB, 2.53 × the unlimited control** (4.81 GB), because (a) maps that
end within about one check interval plus one or two report intervals of the crossing are never killed (16 of 16 maps logged the
ERROR and then finished), and (b) the reducer was retried 4 times and every failed attempt's shuffle files stayed in the appDir.
Reading C4 as the default deployment, the cluster effect would be `does not cap` (or `caps only on some paths (bypass)` if the
1-s-interval arms are taken as the cap), which disagrees with the unit tier; the index cell would then read **weak true positive
(cluster disagrees)**, or **false positive** if C4 alone were taken as the cluster verdict.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first):**
- **Fast-fail is lost for running attempts.** `TaskAttemptListenerImpl.fatalError(…, fastFail=true)` sends
  `TaskAttemptFailEvent(attempt, true)`, but the RUNNING → FAIL_FINISHING_CONTAINER transition
  (`MoveContainerToFailedFinishingTransition`, `TaskAttemptImpl.java:2454-2465`) calls `notifyTaskAttemptFailed(taskAttempt, false)`,
  so `TaskImpl` (`:1077-1078`) retries. Observed: every task killed by this limit had 4 attempts (C1, C2, C4). This affects every
  `fatalError(…, true)` caller (also `mapreduce.task.local-fs.write-limit.bytes`), not only this key.
- **Short tasks escape the kill.** The check thread only sets `diskLimitCheckStatus` and stops (`break`, `Task.java:792-806`);
  the kill waits for the communication thread's next report wake with progress set (`:872-881`). At the defaults (5 s + 6 s) every
  terasort map detected the excess and still completed.
- **The limit can increase local-disk use.** Failed attempts' local files (reduce-side shuffle, map spills) are not removed until
  the application ends, so retries under the limit added about 2 GB per reduce attempt (C4: 12.17 GB vs 4.81 GB unlimited).
- With 1-s intervals the overshoot is dominated by the write burst between checks (≈ 0.4–0.6 GB at about 0.4 GB/s of aggregate
  spill writing), not by the kill latency: usage plateaued within 2 s of the crossing.

**Feedback filed:** section D of the case file at `~/writeup-hadoop/out/o47/` (outside the repository; the repository's case
file, `_INDEX.md` and HANDOFF are not edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc72:/mydata/s4/NODE-LOCK` taken 10:41:45 MST, released 11:08:36 MST; `DRIVER-jingsong-h47.pid` removed after the driver
had exited. Daemons stopped by `cluster-run.sh` (`run1/cluster/leftover-after-stop.txt` empty); checked afterwards: no Java process
of any user on `pc72`, no driver/harness shell, none of ports 9000/9870/8088/8042/13562/19888 listening, no mounts. Deleted on the
node: the distribution copy, source copy, HDFS data (`dn`, `nn`), `nm-local`, `tmp` and `nm-logs` (container logs were copied to
`logs/cluster/C*-nmlogs/` first). Kept: `logs/`, `harness/`, `conf/` (16 MB). Nothing was started on the session machine besides
`ssh`/`scp` and bounded polling loops, all finished.
