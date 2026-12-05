# yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff--autonomous — stage-4 results  <!-- file: results/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff--autonomous.md -->

> **Case:** [`yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff--autonomous.md) (Jingsong's queue, order 61, helper unit; `DirectoryCollection.java:577`, `return freeSpace < freeSpaceCutoff;` in `isDiskFreeSpaceUnderLimit`, called from `testDirs` at `:549`)
>
> **Status:** verdict filed (2026-12-05): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps** (row U2); cluster **Confirmed — caps** (row K4)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A1–A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o61/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff--autonomous.md` carries the
dated amendments A1–A8 and section D (edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the
version frozen before run 1).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-05 outside the repository (not yet committed; repository HEAD `54bfe83b6`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `e5356cc8cacf93637cfedc9f0d68f2e9955bdad0aac440d4305d130ab4071080` (`run1/case-as-filed.md`). **Frozen (after A1–A8, 2026-12-05 15:22:25 MST = 17:22:25 EST, before any reading): sha256 `f04ee1dbae4a065830e94cc292a1dfc62591b6458ae76daa345f28dc95a9829d`** (`run1/case.FROZEN.md`, `run1/case.FROZEN.sha256`). Section D was added after the run, so the case file now differs from that copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f, B2g + A3): `cd3bb66cc2db0105a0997ed138f70ffe29362f14240d76032ef8731b6ca53495`; of `sed -n '/^> \*\*A6 (stage 4/,/^\*\*B3h\./p'` (A6, A7, B3f, B3g + A8): `3921c67ea8cfae4f304c01f1fa1ac02fd290be432a45c6e63ca03eb72356f061`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestFreeSpaceCutoffVerify.java` (B2 + A1–A2; md5 `e8b462b3`), `unit-run.sh` (`c9289130`), `unit-eval.py` (A3 rows; `eb0c0c62`), `fill.sh` (B3c + A5; `ae9df776`), `cluster-run.sh` (B3 + A4–A6; `ff48f8b4`), `cluster-eval.py` (A7 bands, A8 rows; `38b673e8`), `driver.sh` (`85b8950b`), `amend.py` (wrote A1–A8). Instrument checks before run 1 (15:20:59–15:21:15 MST): `unit-run.sh --compile-only` BUILD SUCCESS (test compiled against the module of the source copy); all shell scripts `bash -n` clean; both evaluators parse. Known-answer checks inside the run: the L = 0 step (can never fire), the L = Fs + 1 step (must fire with no write), the N = 0 arm (must fill to ENOSPC) and the 50 % utilization arm (a cap known to bind). |
| **Tiers and values** | Unit: `new DirectoryCollection({dir}, 100F, 100F, L, H)` on a dedicated 2 GiB ext2 (`-m 0`) loop volume with L = H ∈ {0, Fs − 256, Fs + 1, Fs} and the hysteresis pair (L, H) = (Fs − 256, Fs − 128), 512 MiB write; `LocalDirsHandlerService` with the yarn-site key at Fs − 256. Cluster: RM + 1 NM, NM local and log dirs on a dedicated 2 GiB ext2 (`-m 0`) loop volume, `min-free-space-per-disk-mb` N ∈ {0 (default), 512, 1024} with the utilization check off, positive control N = 0 with utilization 50 %; check interval 5 s; one distributed-shell container appending 1 MiB steps (< 20 MiB/s) up to 2,200 MiB. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: bytes used on the filesystem of the NM local and log dirs; the operand is the filesystem's usable MiB (`getUsableSpace()/MiB`, :576). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B3b N = 0 (default) / 512 / 1024; B2b L = 0 / Fs − 256 / Fs + 1 (+ Fs, hysteresis pair; A2). |
| A. Core question | real resource measured, not only the counter | Met (A6) | B3d `df` avail is the real resource; A6 replaces it with statfs bytes every 0.5 s (exact, the value `getUsableSpace` returns). The unit tier logs the helper's operand next to each verdict. |
| A. Core question | usage driven to the limit and past it | Partly → Met (A5) | B3c wrote 1,900 MiB, less than the ≈ 2,000 MiB usable on a 2 GiB ext2 `-m 0` volume, so the N = 0 control could not reach ENOSPC; raised to 2,200 MiB. |
| A. Core question | positive control (only for a negative claim) | Met (not required) | Claim is positive; B3b/B3h still carry an N = 0 control and a 50 % utilization control. |
| B. Logic | each step says what it establishes | Met | B2e/B2g, B3e/B3g. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | B3f's "~100 MiB" overshoot had no derivation; A7 fixes A = 200 MiB from the traced chain (5 s check + 1 s heartbeat + 1 s cleanup heartbeat + kill, ≤ 8 s at < 20 MiB/s, + 40 MiB) before any reading; bands for every arm and the relation. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A3, A8) | Added invalid, control-failed, soft-cap and catch-all rows, an order, the verdict and Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Min avail follows N (relation D(512) − D(1024) ≈ 512) and the `free space below limit of NMB` line + node UNHEALTHY + container killed without ENOSPC. |
| B. Logic | alternative explanations and their controls | Partly → Met (A7) | Utilization check disabled in the N arms (no utilization line allowed); N = 0 node state removed as a criterion because the disk validator's 1-byte write (DiskChecker.java:255-290) fails on a full disk and marks the dir bad for another cause. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A4) | `-am install` into the shared `~/.m2`, `mvn package -Pdist`, ext4 loop volumes, `start-*` scripts replaced for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A5, A6) | Cutoffs relative to the operand measured per step; the arm's end condition (a lost AM container is ABORTED and does not count as an attempt, so the app may wait for the node instead of finishing); `-shell_script` instead of a quoted `-shell_command`. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc72` (`node2.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 706 GB free on `/mydata`, 123 GiB available RAM, `sudo` without password, `mkfs.ext2` present, no Java process of ours, YARN ports free; lock taken 15:17:03 MST. |
| D. Runnable | workload arithmetic reaches the limit | Partly → Met (A5) | 2,200 MiB > ≈ 2,000 MiB usable; 1,000–1,500 MiB to reach the 1024/512 floors in 50–90 s at < 20 MiB/s. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `DirectoryCollection.java:230-268` (constructor; flags from `new YarnConfiguration()` :232, :245-253), `:431-519` (`checkDirs`), `:524-562` (`testDirs`; cutoff choice :535-536, utilization first :538-547, this check :548-554), `:565-572`, `:574-578`, `:654-665` (clamping); `LocalDirsHandlerService.java:144-175`, `:224-255`, `:445-466`, `:503-517`, `:531-541`, `:633-635`; `NodeStatusUpdaterImpl.java:514-515`; `RMNodeImpl.java:1396-1406`; `CapacityScheduler.java:2263-2280`; `YarnConfiguration.java` keys and defaults (heartbeat 1000 ms :708-710); `DiskChecker.java:255-290`; `RMAppAttemptImpl.java:1587-1600`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, ext2 loop volumes, argLine property, no classpath `yarn-site.xml` needed (flags default true) | A1 (2026-12-05) | `-am install` would overwrite the shared `~/.m2`; ext4 keeps reserved clusters (lesson 11). |
| 2 | Cutoffs relative to the operand measured per step; strict-boundary step 4b; exact reading line | A2 | One F0 for all steps drifts with earlier steps' leftovers; the strict `<` is part of the claim. |
| 3 | Complete B2g with order, verdict and Effect | A3 | Every outcome needs a row. |
| 4 | Cluster on the node: distribution copy, `--daemon`, ext2, `am.max-attempts=1`, `user.home` for DS staging | A4 | No SSH to localhost; no `mvn package` needed. |
| 5 | Workload 2,200 MiB, `-shell_script` | A5 | 1,900 MiB cannot fill the volume. |
| 6 | statfs sampler, REST node sampler, arm end condition, daemon log clock | A6 | `df -B1M` rounds; a lost AM is not counted as an attempt failure. |
| 7 | Overshoot allowance and bands; N = 0 node state not a criterion | A7 | `≈`/"~100 MiB" are not decidable; the validator's write fails on a full disk. |
| 8 | Complete B3g with order, verdict and Effect | A8 | Every outcome needs a row. |
| 9 | B1 says the cap is on "YARN-driven writes"; non-YARN writers on the same filesystem are counted but not controlled (A4 of the case) | Left for stage 3 | Wording only; the runs use a dedicated volume. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 online (unit tier, module test from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `54bfe83b6` → `$R/src` (`run1/logs/copy-source.log`) |
| Case-file version / harness | as filed `e5356cc8…` + A1–A8 (frozen `f04ee1db…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB); test volumes: 2 GiB ext2 `-m 0` loop images (`/dev/loop0`), 515,290 blocks of 4 KiB = 2,012.8 MiB total, 2,012 MiB usable at start |
| Full logs | `pc72:/mydata/jingsong-s4/yarn.nodemanager.disk-health-checker.min-free-space-per-disk-mb-isDiskFreeSpaceUnderLimit-freeSpaceCutoff-run1/logs/` (gzipped; bulk data deleted); the same logs uncompressed in `run1/logs/` (1.7 MB) |

## 3. Runbook defects

None. Every step ran as written in the amended file (A1–A8 were all applied before the freeze, none after a reading). One A7 wording
did not hold literally and is recorded as a deviation, not a defect (§4.2 cluster, part 6): at N = 0 the shell container's `dd failed`
line could not be written, because its stderr file sits on the full volume.

## 4. Run 1

**Scope:** both tiers, all steps and arms. Detached driver `harness/driver.sh` (PID 3346687 in `/mydata/s4/DRIVER-jingsong-h61.pid`;
started 15:22:33 MST, unit tier 15:22:34–15:23:20, cluster tier 15:23:20–15:31:53, exited 15:31:53 MST; PID checked gone and the file
removed). **Command logs:** `run1/logs/driver.log`, `run1/logs/unit/unit-run.log`, `run1/logs/cluster/cluster-run.log`. Cluster arm
times (MST): N0 15:23:22–15:26:20, N512 15:26:20–15:28:27, N1024 15:28:27–15:30:08, PC 15:30:08–15:31:49.

### 4.1 Readings

**Unit tier** — surefire `Tests run: 1, Failures: 0, Errors: 0` (`run1/logs/unit/TestFreeSpaceCutoffVerify.txt`). JVM `1.8.0_514`, max
heap 1,029,177,344 B. Every `DirectoryCollection` built read `diskFreeSpaceThresholdEnabled=true` (and the utilization flag `true`,
inert at 100F) with the cutoffs as passed (`FSV-DC` lines). Values from `run1/logs/unit/fsv-lines.txt`; evaluation
`run1/logs/unit/unit-eval.txt`. Fs = 2,012 MiB before every step (usable 2,110,595,072 B).

| Step | Cutoff in effect (MiB) | Operand before check (MiB) | operand < cutoff | good / full | Message | B2f expects full |
|---|---|---|---|---|---|---|
| 2a L = 0, pre | 0 | 2012 | no | 1 / 0 | — | 0 |
| 2b L = 0, 512 MiB written | 0 | 1500 | no | 1 / 0 | — | 0 |
| 2c L = 0, deleted | 0 | 2012 | no | 1 / 0 | — | 0 |
| 3a L = Fs − 256, pre | 1756 | 2012 | no | 1 / 0 | — | 0 |
| 3b written | 1756 | 1500 | yes | 0 / 1 | `free space below limit of 1756MB` | 1 |
| 3c deleted | 1756 | 2012 | no | 1 / 0 | — | 0 |
| 4a L = Fs + 1 | 2013 | 2012 | yes | 0 / 1 | `free space below limit of 2013MB` | 1 |
| 4b L = Fs | 2012 | 2012 | no | 1 / 0 | — | 0 |
| 5a L = Fs − 256, H = Fs − 128, pre | 1756 (L) | 2012 | no | 1 / 0 | — | 0 |
| 5b written | 1756 (L) | 1500 | yes | 0 / 1 | `free space below limit of 1756MB` | 1 |
| 5c truncated to 200 MiB | 1884 (H, dir bad) | 1812 | yes | 0 / 1 | `free space below limit of 1884MB` | 1 |
| 5d deleted | 1884 (H) | 2012 | no | 1 / 0 | — | 0 |

`operandAfter` = `operand` in every reading; `failed` = `full` (no validator error). Step 6 (`LocalDirsHandlerService`, key = 1756):
after init 1 local + 1 log dir, `areDisksHealthy()` true, `getLocalPathForWrite` returned `<volume>/t/local/fsv-probe`; after the 512 MiB
write (operand 1500) 0 + 0 dirs, `areDisksHealthy()` **false**, `getLocalPathForWrite` threw `IOException: No space available in any of
the local directories`; after delete (operand 2012) 1 + 1, true, a path again (`FSV-SVC` lines).

**Cluster tier** — U0 = 2,012 MiB at submission in every arm (statfs 515,279 free blocks); T = 2,012 MiB. Values from
`run1/logs/cluster/df-<arm>.csv` (statfs every 0.5 s), `node-<arm>.csv` (REST every 1 s), `nm-<arm>.log`, `rm-<arm>.log`,
`containerlogs-<arm>/`; evaluation `run1/logs/cluster/cluster-eval.txt`. Times are seconds after submission.

| Arm | Floor | Write rate | First sample below floor | Check line (lag) | Node UNHEALTHY (RM) | Shell container | Min avail | D = U0 − min | Overshoot below floor | End |
|---|---|---|---|---|---|---|---|---|---|---|
| N0 (N = 0, util off) | 0 | 17.9 MiB/s | 0 MiB at 119.5 s | none (0 free-space, 0 utilization lines) | never (132 samples RUNNING) | exit **3** (`dd` failed; AM: `exitStatus=3`, `echo: write error: No space left on device`) | **0** | 2012 | — | app FAILED; avail 2012, RUNNING |
| N512 | 512 | 18.2 MiB/s | 504 at 92.0 s | `free space below limit of 512MB` 22:28:04.987 UTC (+0.5 s), local and logs dir | 22:28:05.368 (+0.9 s) | RUNNING→KILLING 22:28:05.483; last progress line `wrote 1500 MiB`; no `dd failed` | **485** | 1527 | 27 MiB | app FAILED (`Container released on a *lost* node`); `Disk(s) turned good` 22:28:09.989, RM RUNNING 22:28:10.517; avail 2012 |
| N1024 | 1024 | 18.2 MiB/s | 1023 at 63.1 s | `free space below limit of 1024MB` 22:29:47.161 UTC (+4.4 s) | 22:29:47.333 (+4.8 s) | RUNNING→KILLING 22:29:47.457; last progress `wrote 1000 MiB`; no `dd failed` | **941** | 1071 | 83 MiB | app FAILED (lost node); turned good 22:29:52.166, RM RUNNING 22:29:52.487; avail 2012 |
| PC (N = 0, util 50 %) | T/2 = 1006 | 18.1 MiB/s | below 1006 at 64.7 s | `used space above threshold of 50.0%` 22:31:28.239 UTC (+2.9 s) | 22:31:28.391 (+3.7 s) | killed (lost node); no `dd failed` | **946** | 1066 | 60 MiB | app FAILED (lost node); RM RUNNING 22:31:33.542; avail 2012 |

Relation: D(512) − D(1024) = 1527 − 1071 = **456 MiB** (band [312, 712]). In both N arms the free-space line names the local and the
log dir and is followed by `Disk(s) failed: 1/1 local-dirs …` and `Most of the disks failed`; no utilization line in N0/N512/N1024. The
AM container (on the same node) was killed with the shell container, so each app ended FAILED with one attempt (`apps-<arm>-end.json`).
Daemon log clock offset to the samplers: 0 h (UTC, as case-notes lesson 9 says). No leftover process after any arm
(`leftover-after-stop.txt` empty; the NodeManager needed the daemon script's `kill -9` after 5 s in each arm).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Test passed; the free-space flag read `true` in every collection; every full reading has cause `DISK_FULL` with the free-space message naming the cutoff in effect; operand identical before and after each check; dedicated volume [observed: `TestFreeSpaceCutoffVerify.txt`, `fsv-lines.txt`].
2. **Readings** — nothing unusual; the 512 MiB write moves the operand by exactly 512 and the truncation to 200 MiB leaves 1812 = 2012 − 200.
3. **Matched row** — **U2**: full ⇔ operand < cutoff in effect in all 12 readings, every step as B2f (including the strict boundary 4b and hysteresis 5c, where the bad dir is judged against H = 1884 and stays full at 1812 ≥ L), step 6 as B2f [observed: same files, `unit-eval.txt`].
4. **Excluded rows** — U0: no invalidity condition. **U1 (Refuted)**: no reading has the dir good with operand < cutoff; step 6 after the write has no good dir and the allocator throws. U3: neither 4b nor 5c missed. U4: no other miss.
5. **Observed vs. inferred** — all observed (the operand is the helper's own computation, logged next to each list change).
6. **Deviations and gaps** — none. The test drives `DirectoryCollection` and `LocalDirsHandlerService` directly; enforcement on writers is the cluster tier's question.
7. **Core question** — the key gates the dir exactly at `usable MiB < N` (strict), the allocator stops handing out the dir, and the service reports the disks unhealthy; with N = 0 a 512 MiB write never trips it.

**Conclusion (unit):** U2 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid. U0 = 2012 ∈ [1800, 2100] in all arms; every arm's avail fell by ≥ 1,066 MiB; no utilization line in the N arms; node RUNNING within 6 s in each arm [observed: `df-*.csv`, `nm-*.log`, `cluster-run.log`].
2. **Readings** — nothing unusual; write rate 17.9–18.2 MiB/s in every arm (below the 20 MiB/s bound of A5).
3. **Matched row** — **K4**: N512 line present, min 485 ∈ [312, 512), UNHEALTHY, no `dd failed`, recovered to 2012 and RUNNING, line lag 0.5 s ≤ 6; N1024 line present, min 941 ∈ [824, 1024), UNHEALTHY, no `dd failed`, recovered, lag 4.4 s; relation 456 ∈ [312, 712] [observed: `cluster-eval.txt`, re-read in the raw files, §5].
4. **Excluded rows** — K0: validity bands met. K1: N0 min 0 < 64 with no free-space line; PC line present, min 946 ∈ [806, 1006). **K2 (Refuted)**: N512 and N1024 minima 485 and 941, far above 64. K5/K6: not needed, K4 holds.
5. **Observed vs. inferred** — observed: the statfs minimum, the check line, the RM node transition, the container KILLING transition, the absence of a `dd failed` line, recovery. Inferred: that the writes stopped *because of* the kill — supported by timing (the minimum is reached within 0.5 s of the KILLING transition in both arms, the progress lines stop, and the N0 control with the same workload ran on to 0).
6. **Deviations and gaps** — (a) A7's N = 0 band says the container "logs `dd failed`"; the line could not be written (its stderr is on the full volume) — the ENOSPC is shown by the container's exit status 3, which only `fill.sh`'s `dd` failure branch produces, and by the `No space left on device` diagnostic in `AppMaster.stderr`. K1 does not use the line, so the row is unaffected. (b) At N = 0 the node stayed RUNNING (the validator's 1-byte write did not fail before the app's dirs were deleted); A7 had removed node state as an N = 0 criterion. (c) Only one dir per collection was tested: the case's A3 bypass (a running container keeps writing into a full dir while other dirs keep the node healthy) is not exercised.
7. **Core question** — usage follows the knob: the volume's used space peaked at 2012 (N = 0, full), 1527 (N = 512) and 1071 MiB (N = 1024), i.e. min free 0 / 485 / 941 MiB; the disallow branch fired (`free space below limit of NMB`, both dirs removed, node UNHEALTHY) and the writer was stopped by the RM killing the node's containers within 0.5 s of the check. Overshoot below the floor was 27 and 83 MiB, one check interval or less at 18 MiB/s.

**Conclusion (cluster):** K4 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the surefire summary (`Tests run: 1, Failures: 0, Errors: 0`, 29.1 s) and the five `FSV-DC` lines (flag `true`, cutoffs as passed). Cluster: `meta-*.txt` (statfs 515,279 free of 515,290 at every submission), `cluster-run.log` (node RUNNING after ~6 s each arm), `grep` of `used space above` in `nm-N0/N512/N1024.log` (none). |
| 2. Readings | yes | Re-read the 12 `FSV` lines and the three `FSV-SVC` lines; re-read the `df-N512.csv` / `df-N1024.csv` samples around the crossing (…513, 504 at 92.0 s, 494, **485** at 93.0 s; …1023 at 63.1 s … **941** at 67.7 s) and the `node-*.csv` UNHEALTHY rows (from 93 s and 68 s). |
| 3. Matched row | yes | U2 and K4 re-applied band by band from the raw values (485 ∈ [312, 512); 941 ∈ [824, 1024); 946 ∈ [806, 1006); 456 ∈ [312, 712]; lags 0.5 / 4.4 s ≤ 6 s). |
| 4. Excluded rows | yes | The refuting rows need a good dir below the cutoff (unit) or an N arm reaching < 64 MiB (cluster); neither occurs. |
| 5. Observed vs. inferred | yes | Kill-as-cause re-checked in `nm-N512.log` / `nm-N1024.log` (shell container `RUNNING to KILLING` 0.5 s and 0.3 s after the check line, AM container first) and in the container stdout (progress stops at 1500 / 1000 MiB, no `loop finished`, no `dd failed`). |
| 6. Deviations and gaps | yes | N0's missing `dd failed` line re-read: `AppMaster.stderr` has `exitStatus=3` and `echo: write error: No space left on device`; recorded as a deviation (§4.2 part 6), not used by any row. The single-dir gap is stated. |
| 7. Core question | yes | Min free follows N (0 / 485 / 941 MiB) with the disallow branch and the enforcement observed; the positive control binds at its own level (946 vs 1006). |

### 5.2 Run 2?

**No** (2026-12-05). Both tiers match their rows with every band met by a wide margin; the conclusion rests on observed readings;
the result confirms the case and shows no unexpected bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` at the unit and the cluster tier.

**Claim tested (B1):** with `min-free-space-per-disk-mb = N` (> 0) and the utilization check off, a NodeManager local/log dir is marked
full exactly when its filesystem's usable space drops below N MiB, and YARN-driven writes onto that filesystem stop (one dir: the
node turns UNHEALTHY and its containers are killed), so used space peaks at about (usable at start − N) plus at most one check
interval's writes; with N = 0 the check never fires and the disk fills. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U2) | caps | run 1 + self-check | 2026-12-05 |
| Cluster | **Confirmed** (K4) | caps | run 1 + self-check | 2026-12-05 |

**Outcome-class reason:** estimate `positive`; the dir leaves the good list exactly at usable < N (strict) and, on the cluster, min free
space followed the key (0 / 485 / 941 MiB at N = 0 / 512 / 1024) with the writer killed within 0.5 s of the check → true positive.

**How it caps (for the reader of the index):** coarsely and by killing. The floor is enforced only through node health: with one dir per
collection the node goes UNHEALTHY, the RM removes it and kills **every** container on it (here the AM too, so the application failed
with `Container released on a *lost* node`), the dirs are cleaned and the node returns RUNNING about 5 s later. Overshoot is bounded by
the check interval (27 and 83 MiB at a 5 s interval and 18 MiB/s); at the default 120 s interval it can be up to 120 s of writes.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- The NM health report for a free-space failure reads `usable space is below configured utilization percentage/no more usable space`
  (`LocalDirsHandlerService.java:64`) even when the utilization check is disabled and the cause is the MB floor; only the
  `DirectoryCollection` WARN line names the real cause.
- Not tested here (case A3 bypass): with several dirs, a full dir leaves the good list but a container already writing into it is not
  stopped while enough other dirs keep the node healthy (`min-healthy-disks` 0.25).

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

Node lock `pc72:/mydata/s4/NODE-LOCK` taken 15:17:03 MST, released 15:32:52 MST. Driver PID 3346687 had exited (15:31:53 MST);
`DRIVER-jingsong-h61.pid` removed. Daemons stopped by `cluster-run.sh` after each arm (`leftover-after-stop.txt` empty). Both loop
volumes unmounted by the scripts and their images deleted; `losetup -a` empty afterwards. Checked afterwards: no Java/Hadoop/driver
process of ours on `pc72`, none of ports 8030–8033/8088/8040/8042 listening, no surefire JVM. Deleted on the node: distribution copy,
source copy, `tmp`, `dshome`, `pids`, images and mount points (kept: `logs/` gzipped, `harness/`, `conf/`; 880 KB). Earlier run folders
on `pc72` were not touched. Nothing was started on the session machine besides `ssh`/`scp` and bounded polling loops, all finished.
