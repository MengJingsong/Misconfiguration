# yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit--autonomous — stage-4 results  <!-- file: results/yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit--autonomous.md -->

> **Case:** [`yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit--autonomous.md) (Jingsong's queue, order 63; `ContainersMonitorImpl.java:911`, `if (currentDirSizeBytes > logDirSizeLimit)` in `ContainersMonitorImpl.LogMonitorThread.run`)
>
> **Status:** verdict filed (2026-12-05): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps** (row U5); cluster **Confirmed — caps** (row K6)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4 and A6–A9; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o63/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit--autonomous.md` carries the dated amendments A1–A9
and section D (edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version frozen
before run 1).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-05 outside the repository (not yet committed; repository HEAD `079feae4e`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `8084c34c2030fcb4b2f4bd7ea794fd733c0abab7f45a82c49fdf54c4eed72a5d` (`run1/case-as-filed.md`). **Frozen (after A1–A9, 2026-12-05 15:45:45 MST = 17:45:45 EST, before any reading): sha256 `8b7aa3a7a4ad7055e5ddc01e28982efdccd7f462b244f6a476c84b67f644f7a8`** (`run1/case.FROZEN.md`, `run1/case.FROZEN.md.sha256`). A first freeze one minute earlier (`212cf751…`) differed only in A2's wording of the test-method order (changed to JUnit's `NAME_ASCENDING`, which no reading depends on). Section D was added after the run, so the case file now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `be36d8fccecd1a6f110fec6aac7ddc0f0ff455595a3bfa7fe69090420c92f686`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A8, B3g + A9): `12af79f2a0b1186da20c045a08d98522c63c1d92e46e93f19b6e6a6916b3f2e5`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestLogDirSizeLimitBoundary.java` (B2 + A1–A3), `unit-run.sh` (B2 + A1), `cluster-run.sh` (B3 + A5–A7), `driver.sh`, `amend.py` (wrote A1–A9); md5 `b4c375c3`, `346cf8f9`, `7cb8fa9e`, `7a706f42`, `303f264a` in that order; `cluster-eval.py` (written during the cluster tier, before its readings were evaluated; checks the A8 bands, `8ed22cfc`). Instrument checks before run 1 (15:47 MST): `unit-run.sh --compile-only` BUILD SUCCESS (14 s, test class compiled in the per-run copy); all shell scripts `bash -n` clean. Known-answer check inside the run: the existing `TestContainersMonitor#testContainerKillOnExcessLogDirectory` passed (1 test, 0 failures) before the new class ran. |
| **Tiers and values** | Unit: `ContainersMonitorImpl` with a mocked dispatcher, `dir-size-limit-bytes` L = 1 MiB / 4 MiB / 16 MiB (3 runs each), interval 100 ms, total limit 10¹², writer 65,536 B per 50 ms; boundary at L = 1 MiB (exactly L, then L + 1); control with the monitor off (L = 1 MiB, writer to 4·L). Cluster: one NodeManager (DistributedShell container writing 1,048,577 B per ≈ 1 s to `stdout`), interval 2,000 ms, L = 50,000,000 / 100,000,000 / **1,000,000,000 (the default, key left out)**, and the control with the monitor off. |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: local disk, the bytes of one container log directory (`getDU` = sum of file lengths). |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (A6) | B2b 1/4/16 MiB; B3b had 50 MB / 100 MB only. A6 adds the default 1,000,000,000 as a third cluster arm (key left out, 1,100 logger iterations). |
| A. Core question | real resource measured, not only the counter | Partly → Met (A7) | The check's operand is real file bytes; A7 records the sum of file lengths (= `getDU`) beside `du -sb` (adds 4,096 B per directory, so not equal to the operand) and `du -sB1` (allocated bytes). |
| A. Core question | usage driven to the limit and past it | Met | Unit writer to 4·L; cluster 300 MiB per 300 s (1.15 GB for E1G) against L ≤ 1 GB. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | `≈` and "~3 chunks" replaced by bands; **overshoot allowance fixed before any reading: 4c = 262,144 B (unit), 5c = 5,242,885 B (cluster)**, derived from interval, chunk spacing and kill latency. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A9) | Added order, Invalid rows, the gate row, the larger-overshoot row (Not confirmed), a catch-all, and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | The kill event/line with −109 and the single-dir message (`:912-918`, `:930-933`) is the disallow branch; D_final ∈ (L, L + allowance] per L. |
| B. Logic | alternative explanations and their controls | Met | Monitor-off control; total limit 10¹² and the message text exclude `:919`; pmem/vmem off exclude a memory kill; AM container logs ≪ L. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` into the shared `~/.m2`, `mvn package -Pdist`, `start-dfs.sh`/`start-yarn.sh` (no SSH to localhost) replaced for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6, A7) | Writer, handler, end-of-run rule and output line; DS client `-timeout` (the default 600 s would kill E1G); sampler and per-arm record steps; logs captured before each NM restart. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc72` (`node2.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 706 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 15:41:27 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 64 MiB of files; cluster ≤ 1.15 GB per arm, ≈ 30 min in all. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ContainersMonitorImpl.java:77`, `:148-156` (interval, limit, total limit), `:239-241` (enable), `:314-316` (thread start), `:893-950` (loop; `getDU` `:906`; check `:911`; message `:912-918`; total `:919`; remove + kill event `:928-933`), `:1080-1131` (tracking independent of the memory monitor); `ContainerLogsUtils.java:55-86`, `:149-158`; `FileUtil.java:713-730` (`getDU` sums lengths, skips symlinks, no directory sizes); `YarnConfiguration.java:2046-2062`; `yarn-default.xml:1902-1924`; `ContainerExitStatus.java:84` (−109); DS `ApplicationMaster.java:1532` (stdout redirect), `:1084-1110` (−109 counts as failed, not retried), `Client.java:217`, `:591` (600 s default timeout). All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, test class from the harness | A1 (2026-12-05) | `-am install` would overwrite the shared `~/.m2`. |
| 2 | Unit writer, recording handler, D_check from the message, end-of-run rule, fresh monitor and app id per run, boundary timing | A2 | B2c–B2e left the stop condition and the recorded operand open. |
| 3 | Bands and a fixed overshoot allowance | A3, A8 | "≈" and "~3 chunks" are not decidable; overshoot grows with interval × rate, so it had to be fixed before any reading. |
| 4 | Complete B2g/B3g with order, verdict and Effect | A4, A9 | Every outcome needs a row. |
| 5 | Cluster on the node: distribution copy, `--daemon`, safemode wait, home dir | A5 | No SSH to localhost; no `mvn package` needed. |
| 6 | Default value as a third cluster arm; DS `-timeout` | A6 | Group A; the DS client's 600 s default would kill the E1G application. |
| 7 | Sampler measures `getDU`'s quantity, not `du -sb`; capture container logs before each NM restart | A7 | `du -sb` adds directory sizes; a restarted NM deletes old container logs when aggregation is off (case notes, lesson 5). |
| 8 | B1's "≤ L + r·(interval + kill latency)" should name chunk granularity (a burst writer can add one chunk more than the rate bound) | Left for stage 3 | Wording only; A3/A8 carry it. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3, online (unit tier, module test from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `079feae4e` → `$R/src` |
| Case-file version / harness | as filed `8084c34c…` + A1–A9 (frozen `8b7aa3a7…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB; `/dev/mapper/emulab-node2--bs`) |
| Full logs | `pc72:/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.dir-size-limit-bytes-run-logDirSizeLimit-run1/` (`logs/`, `cluster/logs/` gzipped; bulk data deleted) |

## 3. Runbook defects

None. Every step ran as written in the amended file. (The driver's PID file first held the PID of the launching `ssh` shell,
not the driver, the `pgrep`-matches-its-own-shell trap of case-notes lesson 8; corrected to the driver's PID 3371150 a minute
after the start. No effect on the run.)

## 4. Run 1

**Scope:** both tiers, all arms. Detached driver `harness/driver.sh` (PID 3371150 in `/mydata/s4/DRIVER-jingsong-h63.pid`;
started 15:47:38 MST, exited 16:15:53 MST; file removed). **Command logs:** `run1/cluster/driver.log`, `run1/unit/unit-run.log`,
`run1/cluster/cluster-run.log`. Times: unit 15:47:38–15:49:15 MST (new class 60.9 s); cluster 15:49:15–16:15:53 MST (E50 app
15:49:43–15:50:41, E100 15:51:12–15:52:56, E1G 15:53:27–16:09:40, C 16:10:11–16:15:25).

### 4.1 Readings

**Unit tier** — known-answer `TestContainersMonitor#testContainerKillOnExcessLogDirectory`: 1 test, 0 failures;
`TestLogDirSizeLimitBoundary`: 5 tests, 0 failures, 0 errors, 60.9 s (`run1/unit/unit-run.log`, surefire report). No
`Uncaught exception` line in the output. Values from `run1/unit/lds-lines.txt` (c = 65,536 B).

| Arm | Run | L | Kill events | Exit status | Message | D_check | D_check − L | D_final | D_final / L | t_kill |
|---|---|---|---|---|---|---|---|---|---|---|
| L1M | 1 / 2 / 3 | 1,048,576 | 1 / 1 / 1 | −109 ×3 | single-dir ×3 | 1,114,112 ×3 | 65,536 (1 c) ×3 | 1,114,112 ×3 | 1.0625 | 807 / 808 / 807 ms |
| L4M | 1 / 2 / 3 | 4,194,304 | 1 / 1 / 1 | −109 ×3 | single-dir ×3 | 4,259,840 ×3 | 65,536 (1 c) ×3 | 4,259,840 ×3 | 1.0156 | 3,226 / 3,226 / 3,225 ms |
| L16M | 1 / 2 / 3 | 16,777,216 | 1 / 1 / 1 | −109 ×3 | single-dir ×3 | 16,908,288 / 16,842,752 / 16,842,752 | 131,072 (2 c) / 65,536 / 65,536 | = D_check | 1.0078 / 1.0039 / 1.0039 | 12,942 / 12,914 / 12,897 ms |
| Boundary | 1 | 1,048,576 | 0 at DU = L (1,048,576) for 10 intervals; 1 after + 1 B | −109 | single-dir | 1,048,577 | 1 | — | — | t_b = 9 ms |
| Control (off) | 1 | 1,048,576 | 0 | — | — | — | — | 4,194,304 (64 chunks) | 4.0 | — |

D_handler (`getDU` inside the handler) = D_check in every run; D_final = D_check (the writer saw the flag before its next
chunk). The writer ran at ≈ 1.29 MiB/s (17 chunks in 807 ms). The message text is the `:912-918` single-dir format, e.g.
`… is logging beyond the container single log directory limit. Limit: 1048576 Log Directory Size: 1114112 …`; `pid=null`
because no process tree exists in the unit test.

**Cluster tier** — daemons up at 15:49:29 MST (`run1/cluster/jps-start.txt`); each arm's NM log section shows
`Container Log Monitor Enabled: true` (E50, E100, E1G) / `false` (C) (`arms/<arm>/monitor-enabled.txt`). Values from
`run1/cluster/cluster-eval.txt` (computed by `harness/cluster-eval.py` from `arms/<arm>/{kill-lines,final,sampler.csv,am-exitstatus}`);
c = 1,048,577 B.

| Arm | L (`Limit:` in the kill line) | Kill line (UTC) | D_check (`Log Directory Size:`) | D_check − L | D_final (files) | `stdout` | D_final − L | D_final / L | Exit status (AM) | Flat after kill | r | t_kill (L/r) | App |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E50 | 50,000,000 | 22:50:39.648 | 51,388,313 | 1,388,313 (1.32 c) | 51,388,313 | 51,380,273 (49 c) | 1,388,313 | 1.0278 | −109 | 9 samples, spread 0 | 1,030,353 B/s | 47.7 s (48.5) | FAILED |
| E100 | 100,000,000 | 22:52:55.415 | 101,720,009 | 1,720,009 (1.64 c) | 101,720,009 | 101,711,969 (97 c) | 1,720,009 | 1.0172 | −109 | 8 samples, spread 0 | 1,041,976 B/s | 95.9 s (96.0) | FAILED |
| E1G (default, key absent) | **1,000,000,000** | 23:09:34.971 | 1,001,399,076 | 1,399,076 (1.33 c) | 1,001,399,076 | 1,001,391,035 (955 c) | 1,399,076 | 1.0014 | −109 | 13 samples, spread 0 | 1,041,191 B/s | 960.6 s (960.4) | FAILED |
| C (monitor off) | — | none | — | — | 314,581,140 | **314,573,100 (300 c)** | — | — | 0 | — | — | — | SUCCEEDED after 302 s |

The other files in each container directory (`launch_container.sh`, `directory.info`, `prelaunch.*`, empty `stderr`) total
8,040–8,041 B. `du -sb` reads 4,096 B more than the file sum (the directory), `du -sB1` (allocated) 16,439–20,332 B more. Kill
path (NM log, `arms/<arm>/container-lines.txt`): RUNNING → KILLING 4–8 ms after the kill line, `Exit code … is : 143` (SIGTERM)
29–38 ms after it, DONE within 60 ms; the AM logged `exitStatus=-109` and the RM diagnostics carry the kill message. No `total log
limit`, physical- or virtual-memory kill line in any arm; the AM container was never killed. E50 samples around the kill
(`arms/E50/sampler.csv`): 49,291,159 (≤ L) at 37.70 s, 50,339,736 (> L) at 38.72, 51,388,313 at 39.74 and unchanged afterwards;
the check at 39.65 s saw 51,388,313. `/mydata` used ≤ 11.7 GB of 753 GB during the run (`arms/E1G/df.txt`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Known-answer test passed; all 9 enabled runs, the boundary and the control produced their lines; no
   `total log limit` message; the control wrote 4·L [observed: `run1/unit/lds-lines.txt`, `unit-run.log`].
2. **Readings** — nothing unusual; every count is exact.
3. **Matched row** — **U5**: every enabled run one kill, −109, single-dir message; L < D_check ≤ L + 2c (band L + 3c);
   D_final = D_check ≤ L + 2c (band L + 4c); boundary no kill at DU = L, kill at L + 1 in 9 ms (band 300 ms); control 0 kills,
   D_final = 4,194,304 [observed: same files].
4. **Excluded rows** — U0: valid as above. U1 **(Refuted, does not cap)**: every enabled run killed, none reached 2·L. U2
   **(Refuted)**: no kill at D ≤ L (the boundary held at exactly L); exit status always −109. U3 **(Refuted, gate)**: control 0
   kills. U4: no band missed.
5. **Observed vs. inferred** — all observed: the check's operand (from the message), the directory's file bytes before and after
   the writer stopped. Inferred only that the writer stopping on the kill event stands for the process dying (mocked; the cluster
   tier observes the real kill).
6. **Deviations and gaps** — none.
7. **Core question** — the directory stops at L + one or two 64 KiB chunks for L = 1, 4 and 16 MiB (D_final/L = 1.0625, 1.0156,
   1.0039–1.0078), i.e. the ceiling follows the knob; the check is strict (`>`: exactly L passes, L + 1 is killed); with the monitor
   off the same writer reaches 4·L.

**Conclusion (unit):** U5 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid. All four daemons ran; each arm's NM section logged the expected `Container Log Monitor Enabled:` value;
   every worker container ran (`SCHEDULED to RUNNING`); no confounding kill; the volume stayed at 2 % used [observed:
   `monitor-enabled.txt`, `container-lines.txt`, `nm-section.log.gz`, `df.txt`].
2. **Readings** — nothing unusual.
3. **Matched row** — **K6**: in E50, E100 and E1G one single-dir kill line with `Limit:` = L (the default 1,000,000,000 read from
   `yarn-default.xml` in E1G), L < D_check ≤ L + 1.64 c (band L + 3c), D_final = D_check ≤ L + 1,720,009 B (band L + 5c =
   5,242,885 B), exit status −109, file bytes flat after the kill (spread 0); C: no kill, `stdout` = 300 c = 314,573,100 B exactly,
   D_final = 314,581,140 ≤ 300 c + 65,536, exit 0 [observed: `cluster-eval.txt` and the files it reads].
4. **Excluded rows** — K0: valid as above. K1/K2 **(Refuted, does not cap)**: every enabled arm killed, and the directory stopped
   growing at the kill. K3 **(Refuted)**: `Limit:` = L and D_check > L in every arm; exit status −109. K4 **(Refuted, gate)**: C not
   killed. K5: no band missed.
5. **Observed vs. inferred** — all observed (kill lines, exit statuses, per-second file bytes); r and t_kill are derived from the
   samples.
6. **Deviations and gaps** — none from the amended runbook. Old container logs were deleted by each NM restart, as expected; every
   arm's readings had been recorded before its restart.
7. **Core question** — with the monitor on, the log directory of a container writing ≈ 1 MiB/s stops at L + 1.4–1.7 MB for L = 50 MB,
   100 MB and the default 1 GB (D_final/L = 1.028, 1.017, 1.0014): the ceiling follows the knob, the overshoot is the bytes written in
   the last check interval (the process died ≈ 30 ms after the check, adding nothing), and the kill does not free the bytes already
   written (the directory stays at D_final). With the monitor off (the default) the same container wrote 314.6 MB unhindered.

**Conclusion (cluster):** K6 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the surefire summaries in `unit-run.log` (1 + 5 tests, 0 failures) and the 21 `LDS` lines; the four `monitor-enabled.txt` lines (false for C, true for the others); `leftover-after-stop.txt` empty. |
| 2. Readings | yes | Re-read `lds-lines.txt` field by field (D_check/D_handler/D_final per run) and the cluster `final.txt`, `kill-lines.txt`, `am-exitstatus.txt` of each arm; E50's samples around the kill re-read directly from `sampler.csv` (as in §4.1). |
| 3. Matched row | yes | U5 and K6 re-applied band by band with `cluster-eval.py` (prints `ALL A8 BANDS MET`) and by hand for the unit lines (largest D_final − L = 131,072 B ≤ 262,144). |
| 4. Excluded rows | yes | The refuting rows need a missing kill, a kill at ≤ L, an exit status ≠ −109, growth after the kill, or a kill in the control; none occurs. |
| 5. Observed vs. inferred | yes | The unit tier's "process dies" is simulated by the writer flag; the cluster tier shows the real kill (exit code 143, RUNNING → KILLING → DONE) and flat bytes, so the inference is backed at the other tier. |
| 6. Deviations and gaps | yes | The PID-file slip (§3) did not touch any reading. The cluster tier tests one log-dir root; the per-root multiplication (case A3 (d)) and writes outside the log dir (A3 (e)) are not tested, as the claim does not cover them. |
| 7. Core question | yes | Both tiers: usage stops just above L for every L, the disallow branch (kill with −109) is observed, and the monitor-off control grows unbounded. |

### 5.2 Run 2?

**No** (2026-12-05). Both tiers match their Confirmed rows with exact values well inside the frozen bands; the conclusion rests
on observed kills and byte counts; the result neither refutes the case nor shows a bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` at the unit and the
cluster tier.

**Claim tested (B1):** with the log monitor enabled, a container whose single log directory grows past
`yarn.nodemanager.container-log-monitor.dir-size-limit-bytes` = L is killed with exit status −109 within one check interval, so the
directory's final size is > L and ≤ L + (bytes written in one interval plus the kill latency); at sizes ≤ L it is not killed; with
the monitor disabled (the default) the directory grows without bound. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U5) | caps | run 1 + self-check | 2026-12-05 |
| Cluster | **Confirmed** (K6) | caps | run 1 + self-check | 2026-12-05 |

**Outcome-class reason:** estimate `positive`; both tiers show the directory stopping at L plus at most one check interval of
writing (unit ≤ 2 × 64 KiB; cluster ≤ 1.72 MB at 2 s × 1 MiB/s), the −109 kill observed, and unbounded growth with the monitor off
→ true positive.

**Observations beyond the verdict (doc/upstream candidates; check JIRA first):**
- The cap is off by default (`enable=false`); with it off a container wrote 314.6 MB of `stdout` unhindered. With it on, the
  overshoot is the bytes written in one `interval-ms` (default 60 s, so at the default a fast logger can exceed the limit by up to
  60 s of output).
- The kill does not free anything: the over-limit directory (here up to 1.0014 GB) stays until log aggregation or
  `log.retain-seconds`.
- With log aggregation off, restarting the NodeManager deleted the earlier applications' container log directories (seen between
  arms; already case-notes lesson 5).
- The unit tier confirms the strict comparison: a directory of exactly L bytes is never killed, L + 1 is killed at the next check.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

Node lock `pc72:/mydata/s4/NODE-LOCK` taken 15:41:27 MST, released 16:16 MST. Driver PID 3371150 exited 16:15:53 MST;
`/mydata/s4/DRIVER-jingsong-h63.pid` removed. Daemons stopped by `cluster-run.sh` (`leftover-after-stop.txt` empty; the
NodeManager needed the daemon script's `kill -9` after 5 s). Checked afterwards: no Java, Hadoop, driver or `logger.sh` process of
ours on `pc72`; ports 9000/9870/8088/8042/8032 not listening; no loop device or mount was created. Deleted on the node: source
copy, distribution copy, NameNode/DataNode data, NM local and log dirs (the control's 301 MB), PID dir, duplicate conf (kept:
`logs/` and `cluster/logs/` gzipped, `cluster/arms/` with the per-arm records, `cluster/conf/`, `harness/`, `unit/`; 1.7 MB).
Earlier run folders on `pc72` were not touched. Nothing was started on the session machine besides `ssh`/`scp` and bounded polling
loops, all finished.
