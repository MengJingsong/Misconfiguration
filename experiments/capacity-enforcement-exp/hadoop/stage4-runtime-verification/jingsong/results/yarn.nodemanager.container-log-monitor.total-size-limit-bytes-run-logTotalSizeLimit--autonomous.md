# yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit--autonomous — stage-4 results  <!-- file: results/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit--autonomous.md -->

> **Case:** [`yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit--autonomous.md) (Jingsong's queue, order 64; `ContainersMonitorImpl.java:919`, `} else if (totalLogDataBytes > logTotalSizeLimit) {` in `ContainersMonitorImpl.LogMonitorThread.run`)
>
> **Status:** verdict filed (2026-12-06): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps** (row U4); cluster **Confirmed — caps** (row K4)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4 and A6–A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-05/06). Paths below are relative to
`~/writeup-hadoop/out/o64/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit--autonomous.md` carries the dated amendments
A1–A8 and section D (edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version
frozen before run 1). The worker was stopped once by the API usage limit after taking the node lock (16:27:03 MST) while writing
the amendments; it resumed at 22:40 MST, found A1–A8 complete in the working file and nothing run, and continued from the compile
check. No reading existed before the freeze.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-05 outside the repository (not yet committed; repository HEAD `1ba4ca441`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `d43f8b9876c80ec3ec3d83ba160f1829812ba934be0e7032bf57cb11df8e04eb` (`run1/case-as-filed.md`). **Frozen (after A1–A8, 2026-12-05 22:41:33 MST = 2026-12-06 00:41:33 EST, before any reading): sha256 `d027eab8ec14aceb4029a97c9ca0020513f048be5be46d4dac05a559ed83ad00`** (`run1/case.FROZEN.md`). Section D was added after the run (sha256 now `f6d0ce78fec904c0a0cd2edf42962fb52c2edb80975cd65f96995257014fca30`), so the case file differs from that copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `5f22d835587104527dedd5c6c803167265b5ae01e487fafd4ef176cd8925776a`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `5ea04d5a988bdf2206ce029ce75518901b0135233e0566988592f5c40d5d5e98`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestLogTotalLimitProbe.java` (B2 + A2, md5 `0a85c8cb`), `unit-run.sh` (`c2823d92`), `fill.sh` (B3c verbatim, `b1a163ef`), `fill-big.sh` (A6 `DEF` arm, `5cf2ade4`), `sampler.py` (A6 getDU-style sampler, `49ff4263`), `cluster-run.sh` (B3 + A5/A6, `af825226`), `driver.sh` (`f6093102`), `amend.py` (wrote A1–A8, `59ed73da`). Instrument checks before run 1 (22:40:46–22:41:18 MST): `unit-run.sh --compile-only` (source copy + `mvn -B test-compile` of the NodeManager module with the probe) BUILD SUCCESS (`run1/unit/compile-check.log`); all shell scripts `bash -n` clean; `sampler.py` byte-compiles. Known-answer checks inside the run: the existing `TestContainersMonitor#testContainerKillOnExcessTotalLogs` (1 test) passed; the `LTL-CONF`/`LTL-RAW` lines show each arm's configured values reaching the monitor's fields. |
| **Tiers and values** | Unit: `ContainersMonitorImpl` with a mocked dispatcher, interval 10 ms; `total-size-limit-bytes` L = 1000 / 100000 / 10000000 (two dirs, dir limit 10·L), disabled (U4), one dir with L < dir (U5) and L > dir (U6), and the default 10¹⁰ with 12 dirs (U7, added). Cluster: one RM + one NM (pseudo-distributed, `file:///`), two NM log dirs, interval 1000 ms, DistributedShell `fill.sh` (2 × 1 MiB per 0.5 s); L = 50000000 / 100000000 / 200000000 (third value added), monitor off (`OFF`), and the defaults (`DEF`, 2 × 8 MiB per 0.5 s). |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: local disk bytes of one container's log files, summed over its dir in every NM log dir. |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (A2, A6) | B2b had three values, no default; B3b two values. A2 added U7 (default 10¹⁰, 12 dirs, the only way the total check can bind at the default dir limit), A6 added L = 200 MB and a `DEF` arm (defaults, two dirs). |
| A. Core question | real resource measured, not only the counter | Met | File-length sums of the real files (the bytes are written, not sparse), the same operand as `getDU`; A6 fixed the sampler to sum `lstat` sizes as `getDU` does, not `du -sb`. Gap: apparent size, not allocated blocks (the same as the check). |
| A. Core question | usage driven to the limit and past it | Met | Unit to 2.5·L (stop at the event); cluster end size 314572800 B > 200000000 + 10 MiB. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | `≈` replaced by exact steps and bands; overshoot allowance fixed at 10485760 B before any reading. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid, control-failed and catch-all rows, order and Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Final total in (L, L + 10 MiB] per L **and** the `total log limit` kill line with exit −109. |
| B. Logic | alternative explanations and their controls | Met | `OFF` arm (growth to the end), message kind separates line 911 from line 919 (`single log directory limit` vs `container total log limit`), dir limit 10⁹ ≫ per-dir size, vmem check off, exit status −109 separates other kills. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` into the shared `~/.m2`, `rsync` of `~/hadoop-3.4.2`, `start-yarn.sh` (no SSH to localhost), `mvn package -Pdist`, DS default 600 s timeout replaced for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | Step loop and event parsing, per-arm sequence with timeouts, sampler definition, readings sources. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc72` (`node2.jason92-326665`): distribution present, JDK 8, Maven 3.6.3, `~/.m2` 3.4.2, 706 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports 8030–8033/8088/8040/8042/9000/9870 free; lock taken 16:27:03 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 25·c; U7 10.1 GB real bytes on `/mydata` (deleted by the test); cluster ≤ 315 MB per `L*`/`OFF` arm, ≤ 2.5 GB in `DEF`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ContainersMonitorImpl.java:148-156` (keys read in `serviceInit`), `:239-241` and `:314-316` (enable flag, thread start), `:887-944` (loop: `getDU` sum `:907-909`, dir check `:911`, total check `:919`, messages `:912-926`, remove + `ContainerKillEvent(KILLED_FOR_EXCESS_LOGS)` `:928-935`, sleep `:944`), `:1122-1132` (tracking on start); `ContainerLogsUtils.java:74-86`; `FileUtil.java:713-730` (`getDU`: file lengths, symlinks skipped, directories add nothing); `YarnConfiguration.java:2046-2062`; `ContainerExitStatus.java:84` (−109); `TestContainersMonitor.java:444-531`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, counts from surefire reports | A1 (2026-12-05) | `-am install` would overwrite the shared `~/.m2`. |
| 2 | Step loop, event parsing, knob-wiring check by reflection; add the default value (U7: 12 dirs) | A2 | The protocol needs the default among the values; with the default dir limit the total check binds only with ≥ 11 dirs. |
| 3 | Exact bands for every `≈`; overshoot allowance fixed before any reading | A3, A7 | `≈` is not decidable; the allowance must not be chosen after the readings. |
| 4 | Complete B2g/B3g with order, verdict and Effect | A4, A8 | Every outcome needs a row. |
| 5 | Cluster on the node: distribution copy, `--daemon`, DS `-timeout`, `ulimit -n`, `file:///` client settings | A5 | No SSH to localhost; no `mvn package` needed; DS default timeout 600 s. |
| 6 | Third L value (200 MB) and a default-value arm; per-arm sequence; `getDU`-style sampler | A6 | ≥ 3 values; `du -sb` counts directory entries that `getDU` does not. |
| 7 | B1 and the Estimate could say plainly that at the shipped defaults (1 GB per dir, 10 GB total) the total limit is unreachable with fewer than 11 log dirs | Left for stage 3 (section D) | A wording point; the run shows it (U7, `DEF`). |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05 (node clock MST; session EST; daemon log lines UTC = MST + 7 h, i.e. 2026-12-06 05:4x UTC) |
| Node | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores (Xeon E5-2660 v2), 125 GiB RAM, `/mydata` on a rotational disk |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3, online (unit tier, module test from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `1ba4ca441` → `$R/src` (deleted after the run) |
| Case-file version / harness | as filed `d43f8b98…` + A1–A8 (frozen `d027eab8…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc72:/mydata/jingsong-s4/yarn.nodemanager.container-log-monitor.total-size-limit-bytes-run-logTotalSizeLimit-run1/logs/` (larger files gzipped; bulk data deleted) |

## 3. Runbook defects

None. Every step ran as written in the amended file. One harness slip that is not a runbook defect: `cluster-run.sh` grepped the DS
AM's exit-status line as `Got container status` while the AM writes `got container status`, so the per-arm `am-status.txt` came out
empty during the run; the lines were extracted after the run from the same copied `AppMaster.stderr` files
(`run1/arms/<arm>/logs/…/AppMaster.stderr` → `am-status.txt`). No reading was taken again or changed.

## 4. Run 1

**Scope:** both tiers, all arms. Detached driver `harness/driver.sh` (PID 3420767 in `/mydata/s4/DRIVER-jingsong-h64.pid`; ran
22:41:36–22:49:32 MST; checked gone and the file removed). **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`,
`run1/cluster/cluster-run.log`. Times (MST): unit probe 22:41:36–22:42:30, sanity test 22:42:30–22:42:50; cluster 22:42:50–22:49:32
(RM up 22:42:56; `OFF` 22:43:02–22:44:39, `L50` 22:44:51–22:45:23, `L100` 22:45:35–22:46:19, `L200` 22:46:31–22:47:40, `DEF`
22:47:52–22:49:21).

### 4.1 Readings

**Unit tier** — surefire `TestLogTotalLimitProbe`: `Tests run: 7, Failures: 0, Errors: 0`; sanity
`TestContainersMonitor#testContainerKillOnExcessTotalLogs`: `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit/*.txt`). Values from
`run1/unit/ltl-lines.txt` (= the `LTL` lines of the probe's surefire output).

| Arm | dirs | `logTotalSizeLimit` / `logDirSizeLimit` (fields) | enabled | c | events, steps 1–10 (1–100 in U7) | first event after step | test-side total then | exit | kind | `Limit` in msg | N | events after 500 ms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| U1 | 2 | 1000 / 10000 | true | 100 | 0 | 11 | 1100 | −109 | TOTAL | 1000 | 1100 | 1 |
| U2 | 2 | 100000 / 1000000 | true | 10000 | 0 | 11 | 110000 | −109 | TOTAL | 100000 | 110000 | 1 |
| U3 | 2 | 10000000 / 100000000 | true | 1000000 | 0 | 11 | 11000000 | −109 | TOTAL | 10000000 | 11000000 | 1 |
| U4 | 2 | 100000 / 1000000 | **false** | 10000 | 0 | none (25 steps, total 250000) | — | — | — | — | — | 0 |
| U5 | 1 | 100000 / 1000000 | true | 10000 | 0 | 11 | 110000 | −109 | TOTAL | 100000 | 110000 | 1 |
| U6 | 1 | 1000000 / 100000 | true | 10000 | 0 | 11 | 110000 | −109 | **DIR** | 100000 | 110000 (dir) | 1 |
| U7 | 12 | 10000000000 / 1000000000 (keys unset: `LTL-RAW` shows the `yarn-default.xml` values) | true | 10⁸ | 0 | 101 | 10100000000 (largest dir 9·10⁸) | −109 | TOTAL | 10000000000 | 10009713664 | 1 |

N/L = 1.1 exactly in U1–U3 and U5 (the scan after the chunk completed); U7 N = 1.00097·L (the scan read step 101's chunk while it
was being written). No handler invocation other than the kill events in any arm (`otherEvents=0`). U7 wrote 10.1 GB of real bytes on
`/mydata`, deleted by the test (`df` used 8.6 GB before and after the run).

**Cluster tier** — every NM start logged `Container Log Monitor Enabled: <false|true>` as set and registered within 2 s. Values from
`run1/arms/<arm>/{final.csv,samples.csv,nm-kill.txt,nm-container.txt,am-status.txt,client.log}` and `run1/cluster/cluster-run.log`.
Shell container = `container_1796535776520_000N_01_000002`. F = final file-length total (both dirs), M = largest sampled total.

| Arm | L (total key) | kill line (UTC) | kind | `Limit` | N | exitStatus (AM) / exit code | `done` in stdout | F (dir1 + dir2) | M | F − L | RUNNING → kill |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `OFF` | (monitor off) | none | — | — | — | 0 / 0 (`EXITED_WITH_SUCCESS`) | yes | 314,580,735 (157,294,335 + 157,286,400) | 314,580,735 | — | (ran 76.4 s) |
| `L50` | 50,000,000 | 05:45:11.017 | TOTAL | 50000000 | 50,339,578 | −109 / 143 | no | 50,339,578 (25,165,824 + 25,173,754) | 50,339,578 | 339,578 | 12.0 s |
| `L100` | 100,000,000 | 05:46:07.016 | TOTAL | 100000000 | 100,671,226 | −109 / 143 | no | 100,671,226 (50,339,578 + 50,331,648) | 100,671,226 | 671,226 | 24.1 s |
| `L200` | 200,000,000 | 05:47:27.969 | TOTAL | 200000000 | 203,431,674 | −109 / 143 | no | 203,431,674 (101,711,872 + 101,719,802) | 203,431,674 | 3,431,674 | 48.9 s |
| `DEF` | (default 10¹⁰; dir 10⁹) | 05:49:04.025 | **DIR** (`nm-logs1`) | 1000000000 | 1,015,029,498 (dir) | −109 / 143 | no | 2,030,051,066 (1,015,029,498 + 1,015,021,568) | 2,030,051,066 | — | 64.1 s |

Each `L*`/`DEF` arm has exactly one `is logging beyond` line, for the shell container; none names an AM container (`_000001`), and
`OFF` has none. Kill line → `KILLING` 3 ms → exit code 143 (SIGTERM) 25–26 ms later in every killed arm (`nm-container.txt`). Client:
`OFF` "Application completed successfully" (rc 0); the others `DSFinalStatus=FAILED` (rc 2). The ≈ 7,930 B above the fill bytes in one
dir are the container's `prelaunch.*`, `stdout`, `stderr`, `launch_container.sh` and `directory.info` (`files.txt`). The sampler's
series rise by 2 MiB (16 MiB in `DEF`) per 0.5 s and stay flat after the kill until the client exits (`samples.csv`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Seven arms and the sanity test ran without error; `LTL-CONF` shows `logTotalSizeLimit` = L in every arm (10¹⁰ from `yarn-default.xml` in U7) and `logMonitorEnabled` as set [observed: `run1/unit/ltl-lines.txt`, surefire reports].
2. **Readings** — nothing unusual; every step and N is exact except U7's mid-write N, which is inside its band.
3. **Matched row** — **U4**: U1–U3 and U5 no event through step 10 (total ≤ L, = L at step 10), one `TOTAL` −109 event after step 11 with `Limit` = L and N = 1.1·L ∈ (L, 1.1·L]; U7 the same at step 101 with N ∈ (10¹⁰, 1.01·10¹⁰] and the largest dir 9·10⁸; controls: U4 no event over 2.5·L, U6 a `DIR` event and no `TOTAL` event [observed: same file].
4. **Excluded rows** — U0: no error, knobs wired. U1: U4 silent, U6 `DIR`. **U2 (Refuted)**: every enabled arm had an event. **U3 (Refuted)**: no event at total ≤ L; every N > L. U5: no band missed.
5. **Observed vs. inferred** — all observed (the test reads the same `getDU` operand and the dispatched event). Inferred only that the dispatched `ContainerKillEvent` kills the container: that is the cluster tier's evidence.
6. **Deviations and gaps** — none. The unit tier shows the check firing just above L at four values, not a process stopping.
7. **Core question** — the check fires exactly when the summed log bytes first exceed L, at L = 10³, 10⁵, 10⁷ and the default 10¹⁰, through the line-919 branch (`container total log limit`) and not line 911; disabled, it never fires.

**Conclusion (unit):** U4 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid. Every arm ran its one shell container; each NM start logged the monitor flag as set; no other kill (exit statuses 0 or −109 only); no `DIR` line in an `L*` arm [observed: `cluster-run.log`, `nm-container.txt`, `am-status.txt`].
2. **Readings** — nothing unusual. The overshoot is far below the allowance: the scan that fired came right after a burst and the process died 25 ms later, before the next burst, so F = N in every killed arm.
3. **Matched row** — **K4**: `OFF` no kill, exit 0, `done`, F = 314,580,735 ∈ [314,572,800, 315,621,376]; `L50`/`L100`/`L200` one `TOTAL` line with `Limit` = L, N = F ∈ (L, L + 10,485,760] (excess 0.34 / 0.67 / 3.43 MB), −109, no `done`; F(L100) − F(L50) = 50,331,648 (L difference 50,000,000; off by 331,648) and F(L200) − F(L100) = 102,760,448 (off by 2,760,448), both within ±10,485,760; `DEF` one `DIR` line, `Limit` 10⁹, N = 1,015,029,498 ∈ (10⁹, 10⁹ + 67,108,864], −109, no `TOTAL` line, F = 2.03·10⁹ < 10¹⁰ [observed: `final.csv`, `nm-kill.txt`, `am-status.txt`, `logs/…/stdout`].
4. **Excluded rows** — K0, K1 as in 1 and the `OFF` reading. **K2 (Refuted)**: every `L*` arm was killed well before 314,572,800. **K3 (Refuted)**: every N > L and every F > L. K5: `DEF` matched A7. K6: no F or M above L + 10 MiB.
5. **Observed vs. inferred** — all observed: file lengths summed as `getDU` does, the NM's kill line, the container's exit status and transitions.
6. **Deviations and gaps** — the `am-status.txt` extraction slip (§3). The scan instant is not observable; it is bounded by the 1 s interval and the 0.5 s samples.
7. **Core question** — the container's total log bytes stop at 50.3 / 100.7 / 203.4 MB for L = 50 / 100 / 200 MB (linear in L, excess ≤ 3.4 MB at 4 MiB/s and a 1 s interval) and reach 314.6 MB with the monitor off. The disallow branch is shown by the `container total log limit` line and exit −109. At the defaults with two log dirs the total limit is never the one that fires: the 1 GB per-dir check killed the container at 2.03 GB total.

**Conclusion (cluster):** K4 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the two surefire summaries (7 tests and 1 test, 0 failures/errors) and the seven `LTL-CONF`/`LTL-RAW` lines. Cluster: re-read the five `NM registered … Container Log Monitor Enabled` lines in `cluster-run.log` (false, true ×4) and the `_000002` transitions in each `nm-container.txt` (`EXITED_WITH_SUCCESS` in `OFF`, `KILLING` → `CONTAINER_CLEANEDUP_AFTER_KILL` in the others). |
| 2. Readings | yes | Re-read the step-10/11 lines of U1–U3, U5, U6, step 100/101 of U7 and U4's step 25 in `ltl-lines.txt`; re-read each arm's `final.csv`, `nm-kill.txt` (`Limit`/N), `am-status.txt` (exitStatus 0, −109 ×4) and the last changing rows of each `samples.csv` (M = F). Numbers as in §4.1. |
| 3. Matched row | yes | U4 and K4 re-applied band by band; recomputed F − L (339,578; 671,226; 3,431,674), the two F differences and `DEF`'s N − 10⁹ = 15,029,498 ≤ 67,108,864. |
| 4. Excluded rows | yes | The refuting rows need no kill at the end size or a kill at ≤ L; neither occurs at either tier. |
| 5. Observed vs. inferred | yes | The kill's cause is named by the NM's own line kind and the −109 status; the `OFF` arm with the same workload ran to its end, so nothing else stopped the container. |
| 6. Deviations and gaps | yes | The `am-status.txt` slip changes no reading (the AM lines are in the copied `AppMaster.stderr`). The resume after the usage-limit stop happened before any reading (freeze 22:41:33 MST, first reading 22:41:36 MST onward). |
| 7. Core question | yes | Both tiers: usage follows L with a small reactive overshoot, the line-919 branch fires, and the off control grows to the end. |

### 5.2 Run 2?

**No** (2026-12-06). Both tiers match their rows with exact or near-exact numbers well inside the bands; the conclusion rests on
observed readings; the result confirms the filed claim and shows no unexpected bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` at the unit and the
cluster tier.

**Claim tested (B1):** with the container log monitor enabled and two NM log dirs, a container writing into both log dirs is killed
with exit status −109 ("container total log limit") once the summed size of its log dirs exceeds `total-size-limit-bytes` = L, and its
total log bytes stop at ≤ L + rate × (interval + kill latency); with the monitor disabled the same workload grows to its end size.
"Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U4) | caps | run 1 + self-check | 2026-12-05 (run), 2026-12-06 (filed) |
| Cluster | **Confirmed** (K4) | caps | run 1 + self-check | 2026-12-05 (run), 2026-12-06 (filed) |

**Outcome-class reason:** estimate `positive`; the total log bytes stop just above L (50.3 / 100.7 / 203.4 MB for 50 / 100 / 200 MB)
with a `container total log limit` kill (−109), the unit check fires at > L for four values including the default, and the off control
reaches 314.6 MB → true positive.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- **At the shipped defaults the total limit is dead with fewer than 11 log dirs.** The per-dir check (1 GB) runs first and the
  running sum includes the current dir, so the total check (10 GB) can fire only when the container's logs span ≥ 11 dirs (shown:
  U7 needed 12 dirs; the `DEF` arm with two dirs was killed by the dir check at 1.015 GB per dir, 2.03 GB total). The effective cap is
  `min(total, n_dirs × dir-limit)`; `yarn-default.xml` ("The disk space limit, in bytes, for all of a container's logs") does not say so.
- The kill leaves the bytes on disk (2.03 GB in `DEF`) until log retention or aggregation removes them; the cap stops growth, it does
  not free space.
- Overshoot is reactive: here ≤ 3.4 MB at 4 MiB/s with a 1 s interval and a 25 ms SIGTERM; at the default 60 s interval the same
  container could write about 240 MiB past L.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

Node lock `pc72:/mydata/s4/NODE-LOCK` taken 16:27:03 MST, released 22:50:23 MST (held through the usage-limit stop; nothing ran in
between). Driver PID 3420767 had exited; `DRIVER-jingsong-h64.pid` removed. Daemons stopped by `cluster-run.sh` (`leftover-after-stop.txt`
empty). Checked afterwards: no Java/Hadoop/driver/fill/sampler process of ours on `pc72`, none of ports 8030–8033/8088/8040/8042
listening. Deleted on the node: distribution copy, source copy (with U7's files, already deleted by the test), NM local and log dirs,
tmp, client home, PID dir (kept: `logs/` with larger files gzipped, `harness/`, `conf/`; 928 KB). `/mydata` 8.6 GB used before and after.
Earlier run folders on `pc72` were not touched. Nothing was started on the session machine besides `ssh`/`scp`/`rsync` and bounded
polling loops, all finished.
