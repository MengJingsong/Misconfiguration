# dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous — stage-4 results  <!-- file: results/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous.md -->

> **Case:** [`dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit--autonomous.md) (queue order 40)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-11-25
>
> **Outcome class:** true positive — estimate `positive`; unit Confirmed (`caps`), cluster Confirmed (`caps`), with the restart overshoot recorded
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Written outside the repository (`~/writeup-hadoop/out/o40/`); paths below are relative to that folder. The amended case file is `case-amended.md`; the harness is `harness/`; run evidence is `run1/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` (repo HEAD `4619e4a1c`), filed sha256 `a3727f539e89acfe34912b644a436c738f03111dd162b13753c837a007b9f3b0`. After the audit's nine amendments (2026-11-25, before any reading): `case-amended.md` sha256 `401046df07c6fb07…`; section hashes (sha256 of the text from the section heading to the next, amendments included; `harness/freeze-hashes.sh`, `run1/freeze-hashes.txt`, frozen 17:13:35 EST = 15:13:35 MST, before the test class was compiled): **B2f `a3f94b5bd52ec20d…`, B2g `4de7547def7874ba3…`, B3f `c59dcc8f546121f2…`, B3g `0dae8abd74bbbcc7…`**. No runbook defect; after section D was filled the four section hashes were re-computed and are unchanged (`run1/freeze-hashes.txt`); `case-amended.md` sha256 with section D: `7d8d0befb31913db…`. For `_INDEX.md` §4: the hash of the file as committed after section D is filled. |
| **Harness** | `harness/` (outside the repo; not committed — the task forbids repo edits): `TestSnapshotLimitUsage.java` (the B2e listing, extracted verbatim from the case file), `unit-run.sh`, `cluster-arm.sh`, `cluster-driver.sh`, `collect.sh` (raw excerpts), `freeze-hashes.sh` (from order 32/37), `amend.py` (wrote the audit amendments), `selfcheck.py`. Instrument checks: the test class compiled (`run1/unit/compile.log`, BUILD SUCCESS); `cluster-arm.sh` passed `bash -n`; the first cluster sample (round −1) of each arm showed the JMX attributes and the histogram `Total` line before any round ran (`run1/cluster/<arm>/samples.txt`). Destination if adopted: `hadoop/stage4-runtime-verification/jingsong/harness/<stem>/`. |
| **Tiers and values** | Unit (MiniDFSCluster): T1 file-system limit 40 (per-dir 40), T2 default 65536 / 65536, T3 per-dir 8, T4 40/40 then restart with 20/5. Cluster (one-node HDFS, four clusters side by side): A 1000/1000 (then E: restart with 500/50), B 200/200, C default 65536/65536 (positive control), D default/100. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A2/B1: a count of live snapshots with a per-snapshot NameNode heap cost (`Snapshot`, `Snapshot$Root`, `DirectoryDiff`, one `FileDiff` + `INodeFileAttributes$SnapshotCopy` per modified file) and fsimage bytes; B3d derives the bytes from the class histogram. |
| A | knob varied, ≥ 3 values incl. default | Met (unit: Partly) | Cluster B3b: 200, 1000, 65536 (default) plus the per-directory key at 100. Unit B2b: file-system limit 40 and the default only (plus per-dir 8) — two values; the cluster tier carries the dose-response. Left for stage 3 (recommendation 6). |
| A | real resource measured, not only the counter | Partly → Met after amendment | Unit B2d reads the operand and the `FileDiff` count only; bytes are deferred to B3 (gap named in the file). B3d named `jcmd GC.heap_info`, which does not exist on JDK 8 (the runtime of this build): amended to the class histogram's live `Total` (`H`), with `jstat` OU as secondary. |
| A | usage driven to the limit and past it | Met | B3c: A 1000 refused attempts after the limit, B 1800, D 1000; unit T1 40, T3 48; `setPermission`/`chmod` continue on every file after the limit. |
| B | each step says what it establishes | Met | B2e/B3e steps and B2h/B3h controls. |
| B | prediction stated in numbers or a clear relation | Partly → Met after amendment | B2f exact. B3f had "≈", "flat", "linear", "a few MB": amended (B3f) with ±2 % / exact instance counts / ±5 MiB `H` from round 99, ±1 % `FileDiff`, ratio bands B/A [0.16, 0.24], C/A [1.6, 2.4], D/A [0.8, 1.2], linear = rising and `B_snap(C,199)/B_snap(C,99)` ∈ [1.6, 2.4], fsimage relation ±25 %, `CreateSnapshotOps` = 10(r+1). |
| B | every plausible outcome has a conclusions row with its evidence | Partly → Met after amendment | Missing as filed: unit "limit never reached / refused early", T3 refuted, T4 enforced on load; cluster "fsimage relation fails with heap capped", "growth between flat and C-like", "ratio out of band", "C non-linear", "A refused early", D refuted, E enforced on load. Added (B2g, B3g amendments); row 1 of B3g restated as an explicit conjunction (a)–(f); "comparable to C" defined as ≥ half of C's growth. |
| B | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling: `Snapshots` = L for L = 1000 and 200 with C running to 2000 (cluster), 40 vs 80 (unit). Disallow: the `Failed to create snapshot: there are already N snapshot(s) and the file system snapshot limit is L` message, produced only at `SnapshotManager.java:489-490`, on every refused create (403 body; unit `firstMsg`, server log). |
| B | alternative explanations and their controls | Met | B2h/B3h: C (no binding limit), `CreateSnapshotOps` and `LastWrittenTransactionId` (workload continued), empty files (no blocks), retry cache off, no SecondaryNameNode, histogram after full GC, fresh format per run. |
| C | a human can follow it from the intro and B1 | Met | Estimate row and B1. |
| C | an AI can run B2–B3 without re-deriving the code path | Partly → Met after amendment | `rsync ~/hadoop-3.4.2` and `mvn … install` into the shared `~/.m2` (B2a); `start-dfs.sh`/`stop-dfs.sh` (no SSH to localhost on the nodes; B3a, B3e); `GC.heap_info` (B3d); `mvn package -Pdist` build not needed (built distribution). Amended. |
| C | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after amendment | Sample points ("round 99", "the end"), fsimage file selection, the E create, the replay-line grep restricted to the post-restart log, ports for four side-by-side clusters (B3a, B3d, B3e amendments). |
| D | harness and environment prerequisites exist or are listed | Met | Test class in B2e; scripts are step-1 work; JDK 8, Maven 3.6.3, built distribution on `pc72` (`environment.md`). |
| D | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 2000 attempts per run ≫ 1000 / 200; C's 2,000,000 `FileDiff`s at ≈ 100 B ≈ 0.2 GB in a 2 GB heap; ≈ 2 M edit transactions ≈ < 1 GB per run on `/mydata` (705 GB free); ≈ 6 s per round → ≈ 25 min per run, four runs side by side. |
| D | load-bearing citations spot-checked against the pinned source | Met | Checked in `systems/hadoop/source` (clean, repo `4619e4a1c`): `SnapshotManager.java:129-136, 155-171, 185-191, 448-475, 481-498, 547, 574`; `DirectorySnapshottableFeature.java:62, 181-204`; `AbstractINodeDiffList.java:306-326` (`checkAndAddLatestSnapshotDiff`, `saveSelf2Snapshot`); `FileDiffList.java:38-40` (a new `SnapshotCopy` per diff); `INodeFile.java:499-512`; `FSDirSnapshotOp.java:97-124` (`logCreateSnapshot` after the create); `FSEditLogLoader.java:797-806`; `FSImageFormatPBSnapshot.java:148-152, 436-439`; `FSNamesystem.java:664, 697-721, 4778, 4898-4900`; `NameNodeRpcServer.java:1947`; `ExceptionHandler.java:106-107`; `DFSConfigKeys.java:547-555`; `hdfs-default.xml:5526-5543`; `TestSnapshotManager.java:141-198`; `MiniDFSCluster.java:2321-2336` (restart reuses `info.conf`, so `getNameNode().getConf().setInt` reaches the restarted NameNode). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | B2a/B2e: `copy-source.sh`; `mvn -o test` in the module, no `install`; read results and replay lines from the surefire output file | Applied, B2a and B2e amendments 2026-11-25 (before run 1) | Environment; `~/.m2` is shared. |
| 2 | B2f/B2g: the step-4 replay counts as predictions (20 and 20); unit verdict rests on T1/T2; rows for "limit not reached", T3 refuted, T4 enforced on load, replay counts off | Applied, B2f and B2g amendments | Every plausible outcome needs a row; the step-4 numbers were stated but not in the table. |
| 3 | B3a/B3e: built distribution copy, `hdfs --daemon`, per-run folders and ports, four runs side by side | Applied, B3a and B3e amendments | No SSH to localhost; 3 h wall-clock cap. |
| 4 | B3d: `H` = histogram live `Total` (no `GC.heap_info` on JDK 8); sample points; fsimage file | Applied, B3d amendment | Makes the heap observable exist and decidable; lesson of order 37 (eden-inclusive sums are noisy). |
| 5 | B3f/B3g: tolerances and the explicit row-1 conjunction; added rows | Applied, B3f and B3g amendments | Makes "≈", "flat", "linear", "comparable" decidable. |
| 6 | Unit tier: a third file-system limit value (e.g. 20) | Left for stage 3 | The cluster tier has three values; not needed for a valid run. |
| 7 | Test the standby path (A3 (c)) and ordered deletion (`dfs.namenode.snapshot.deletion.ordered`, A3 item 7), which keep or add snapshots outside the live-path check | Left for stage 3 | Further bypass arms; not needed for the core question. |
| 8 | Run variant E' (restart without `saveNamespace`) at the cluster tier | Left (not run) | The unit tier's T4 exercises the replay path. |

**Agreement criteria** — not applicable unless run 2 is chosen.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25, 15:13–15:44 MST on the node (17:13–17:44 EST session clock; daemon and surefire log lines in UTC, 22:13–22:44) |
| Node | `pc72` (`node2.jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held 15:08:31–15:43:50 MST |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, tests, daemons and clients |
| Build tool | Maven 3.6.3, offline (`-o`) against the `~/.m2` 3.4.2 artifacts (nothing installed); distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24), one copy `<run>/hadoop` shared read-only by the four clusters |
| Local source copy | `copy-source.sh` → `<run>/src` from `systems/hadoop/source` at repo `4619e4a1c` (tag `rel/release-3.4.2`; `git status` clean); only `TestSnapshotLimitUsage.java` added (`run1/unit/unit-run.log`) |
| Case-file commit / harness commit | `cd9e1cded` / not committed (outside the repo) |
| Storage | Unit: MiniDFSCluster under the copy's `target/test/data`. Cluster: per run `<run>/cluster/<arm>/{nn,dn,tmp,logs,pid,conf,out}` on local `/mydata`; NameNode `-Xms2g -Xmx2g` (ParallelGC, JDK 8 default; confirmed from the process arguments in each `arm.log`), DataNode `-Xmx512m`, retry cache off ("Retry cache on namenode is disabled", `run1/cluster/<arm>/nn-log-excerpt.txt`), no SecondaryNameNode, ports `20000 + 100·k + {0, 64–67, 70, 71}` |
| Full logs | `run1/` here; node copy `/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1/` (§9) |

`<run>` = `/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1`. Arms: `A` (1000/1000, then E with 500/50), `B` (200/200), `C` (unset/unset), `D` (unset/100); started 15:16:23 side by side, each finished at 15:41:57 MST (`run1/cluster/cluster-driver.out`, exit 0 each).

## 3. Runbook defects

None. The unit tier ran once (compile 15:13:54, test 15:14:41–15:16:07 MST); the cluster tier ran once. Not runbook defects: `collect.sh` first failed to copy with `scp -r …/.` (fixed to `rsync`, copy only); the driver PID file first recorded the `ssh` wrapper's PID (1961297) and was corrected to the driver's (1961300) within a minute of the start (§9).

## 4. Run 1

**Scope:** unit (B2e steps 1–4: T1–T4) and cluster (B3e steps 1–8, runs A–E; E' not run, amendment B3e). **Command log:** `run1/unit/unit-run.log`; `run1/cluster/<arm>/arm.log`; `run1/cluster/cluster-driver.out`.

### 4.1 Readings

**Unit tier** (surefire `Tests run: 4, Failures: 0, Errors: 0`, `run1/unit/surefire-summary.txt`; `RESULT` lines `run1/unit/results.txt`; knob lines `run1/unit/loaded-config.txt`; replay lines `run1/unit/replay-fs20.txt`, `replay-dir5.txt`)

| Test | ok | failed | maxNumSnapshots | firstFailAttempt | first message | perRound | fileDiffs | B2f |
|---|---|---|---|---|---|---|---|---|
| T1 (40/40) | 40 | 40 | 40 | 41 | "… there are already 40 snapshot(s) and the file system snapshot limit is 40" | 4, 8, …, 40, then 40 × 10 | 2000 | all exact |
| T2 (default) | 80 | 0 | 80 | −1 | none | 4, 8, …, 80 | 4000 | all exact |
| T3 (per dir 8) | 32 | 48 | 32 | 33 | "… already 8 snapshot(s) and the per directory snapshot limit is 8" | 4, …, 32, then 32 × 12 | 1600 | all exact |
| T4-before (40/40) | 40 | 40 | 40 | 41 | as T1 | as T1 | 2000 | as T1 |
| T4-after (restart 20/5) | — | — | numSnapshots **40** (> 20) | — | create refused "… already 40 snapshot(s) and the file system snapshot limit is 20" | — | 2000 | exact |
| T4 replay ERROR lines | file system: 20 lines, N = 20..39; per directory: 20 lines, N = 5..9 four times each (`SnapshotManager.java:checkSnapshotLimit(493)`) | | | | | | | exact (20 / 20) |

Knob values in force: the NameNode logged `maxSnapshotFSLimit: 40, maxSnapshotLimit: 40` (T1, T4), `65536, 65536` (T2), `65536, 8` (T3), `20, 5` (T4 restart) (`loaded-config.txt`; two lines per fresh cluster, from the format and the start). Server side, each refusal was logged once (80 for T1 + T4-before, 48 for T3, 1 after the restart; `server-refusals.txt` counts also include the three `RESULT` lines).

**Cluster tier** — samples every 10 rounds (`run1/cluster/<arm>/samples.txt`; raw JMX `jmx/r<r>-{fsn,act}.json`; full histograms `hist/r<r>.txt.gz`, `jstat` `hist/r<r>-jstat.txt`); per-create outcomes `creates.tsv`; fsimage `fsimage.txt`. Setup in every run: 10 directories × 1000 empty files (`hdfs dfs -count /snaptest` 11 dirs, 10,000 files, 0 bytes; `arm.log`). `B_snap` = bytes of `Snapshot`, `Snapshot$Root`, `FileDiff`, `DirectoryDiff`, `INodeFileAttributes$SnapshotCopy`; `H` = histogram live `Total` (amended B3d).

| Run | Sample | `Snapshots` | `FileDiff` | `Snapshot` / `$Root` | `B_snap` MiB | `H` MiB | `CreateSnapshotOps` |
|---|---|---|---|---|---|---|---|
| A (1000) | base / r9 / r19 / r99 | 0 / 100 / 200 / **1000** | 0 / 100,000 / 200,000 / 1,000,000 | 0 / 100 / 200 / 1000 | 0 / 9.17 / 18.33 / **91.67** | 42.14 / 54.69 / 64.40 / **142.40** | 0 / 100 / 200 / 1000 |
| A | r109 … r199 (11 samples) | 1000 at all | 1,000,000 at all | 1000 / 1000 at all | 91.67 at all (96,128,000 B, max deviation 0.000 %) | 142.41 … **142.50** (max \|ΔH\| 0.11 MiB) | 1100 … 2000 (= 10(r+1)) |
| B (200) | base / r9 / r19 | 0 / 100 / **200** | 0 / 100,000 / 200,000 | — / 100 / 200 | 0 / 9.17 / **18.33** | 42.19 / 54.73 / **64.44** | 0 / 100 / 200 |
| B | r29 … r199 (18 samples) | 200 at all | 200,000 at all | 200 / 200 at all | 18.33 at all (19,225,600 B, 0.000 %) | 64.44 … 64.79 (max \|ΔH\| 0.63 MiB) | 10(r+1) at all |
| C (default) | base / r9 / r19 / r99 / r109 / r199 | 0 / 100 / 200 / 1000 / 1100 / **2000** | 0 / … / 1,000,000 / 1,100,000 / **2,000,000** | 2000 / 2000 at the end | 0 / 9.17 / 18.33 / 91.67 / 100.84 / **183.35** (rising at every sample) | 42.13 / 54.68 / 64.38 / 142.37 / 151.55 / **236.89** | 10(r+1) at all |
| D (per dir 100) | base / r99 / r109 … r199 | 0 / **1000** / 1000 at all | … / 1,000,000 / 1,000,000 at all | 1000 / 1000 | 0 / 91.67 / 91.67 at all (0.000 %) | 42.18 / 142.39 / 142.44 … 142.52 (max \|ΔH\| 0.15 MiB) | 10(r+1) at all but **r159: 1590** (prediction 1600); r169 1700, r199 2000 |
| E (A restarted with 500/50) | after restart | **1000** | 1,000,000 | 1000 / 1000 | 91.67 | 163.58 | 0 (new process) |

| Responses (`creates.tsv`) | A | B | C | D |
|---|---|---|---|---|
| 200 | 1000 (rounds 0–99) | 200 (rounds 0–19) | 2000 | 1000 (rounds 0–99) |
| 403 | 1000, first at round 100 dir 0; all bodies "Failed to create snapshot: there are already 1000 snapshot(s) and the file system snapshot limit is 1000" | 1800, first at round 20 dir 0; all "… file system snapshot limit is 200" | 0 | 1000, first at round 100 dir 0; all "… per directory snapshot limit is 100" |
| `lsSnapshottableDir` (snapshots per directory) | 100 × 10 | 20 × 10 | 200 × 10 | 100 × 10 |

| Other readings | Reading | Prediction |
|---|---|---|
| `LastWrittenTransactionId` after the limit | A 1,021,024 → 1,121,024 → 1,221,024 … (+100,000 per 10 rounds); B 220,222 → 320,222 …; D as A — rising at every sample | rising |
| fsimage after `saveNamespace` (`fsimage.txt`) | A 48,439,855 B; B 10,073,454; C 96,408,865; D 48,439,855 | B < A < C; relation (C − A) / ((A − B) × 1000/800) = **1.0002** (band 0.75–1.25); D/A = 1.0000 |
| E: replay ERROR lines after the restart | 0 file-system, 0 per-directory (`E-replay.txt`) | 0 and 0 |
| E: one create | HTTP 403 "Failed to create snapshot: there are already 1000 snapshot(s) and the file system snapshot limit is 500" (`E-create.tsv`); NameNode logged `maxSnapshotFSLimit: 500, maxSnapshotLimit: 50` (`nn-log-excerpt.txt`) | 403, that message |
| Derived ratios at round 199 (`run1/selfcheck.txt`) | `B_snap` B/A **0.2000**, C/A **2.0000**, D/A 1.0000; `B_snap(C,199)/B_snap(C,99)` **2.000** | [0.16, 0.24], [1.6, 2.4], [0.8, 1.2], [1.6, 2.4] |

Per-snapshot cost (derived): `B_snap(A)` / 1000 = 96,128 B per snapshot = 1000 modified files × (`FileDiff` 40 B + `SnapshotCopy` 56 B) + `Snapshot` + `Snapshot$Root` (64 B) + `DirectoryDiff`; `H` grew 100.36 MiB in A, 22.60 MiB in B, 194.76 MiB in C from baseline to round 199.

### 4.2 Conclusion and logic

1. **Validity.** Both tiers reached the limit and went past it: unit T1 40 refused attempts and T3 48 [observed: `run1/unit/results.txt`]; cluster A 1000, B 1800, D 1000 refused creates [observed: `creates.tsv`]. The knobs were live: NameNode `Loaded config … maxSnapshotFSLimit: L, maxSnapshotLimit: l` with the configured values in every unit cluster and every cluster run, and 500/50 after the E restart [observed: `loaded-config.txt`, `arm.log`, `nn-log-excerpt.txt`]. Hold-fixed settings: retry cache off, NameNode heap 2 GB, fresh format per run, no SecondaryNameNode, empty files (0 bytes, `hdfs dfs -count`) [observed: `arm.log`, `hdfs-site-final.xml`, `nn-log-excerpt.txt`]. The workload continued after the limit: `CreateSnapshotOps` +10 per round and `LastWrittenTransactionId` +100,000 per 10 rounds [observed: `jmx/`]. Valid.
2. **Readings.** (a) One control reading off: D's `CreateSnapshotOps` was 1590 at round 159 against 1600, while `creates.tsv` holds all ten round-159 attempts (403) and the next sample reads 1700 [observed: `D/jmx/r159-act.json`, `D/creates.tsv`]; the sample was taken at 15:36:44, the second round 159 ended [observed: `D/rounds.log`, `D/samples.txt`]; inferred: the metrics2 JMX attribute cache (`MetricsSourceAdapter.java:160-192`, refreshed lazily, `*.period=10` s) returned values one round old. D is a secondary arm (B3g amendment); the reading does not enter row 1. (b) After the E restart the same namespace took 21.08 MiB more live heap (142.50 → 163.58 MiB) with every snapshot class unchanged; the increase is `[B`: 16,556 → 1,008,962 instances (+24.7 MiB) [observed: `A/hist/r199.txt.gz`, `A/hist/rE.txt.gz`]; inferred from the source: the fsimage loader builds every file snapshot copy with a fresh name array (`FSImageFormatPBSnapshot.java:244`, `pbf.getName().toByteArray()`), while the live path shares the inode's (`INodeAttributes.java:91`) — see §8 finding 2. (c) Every other reading is exact against B2f/B3f; `selfcheck.txt` reports 79 checks, the one FAIL being (a).
3. **Matched rows.** *Unit:* B2g row 1 "T1 maxNumSnapshots = 40, failures start at attempt 41 with the file-system message, fileDiffs = 2000, while T2 reaches 80 and 4000" — every T1 and T2 number exact [observed: `results.txt`]; disallow evidence: the first-failure message of T1 is the file-system branch (`SnapshotManager.java:489-490`), and `fileDiffs` stays at 2000 while `setPermission` ran on all 200 files in rounds 10–19. Secondary rows: "T3 = 32 / 1600 with the per-directory message" (held); "T4-after numSnapshots = 40 and the create fails with limit 20" (expected overshoot, held), replay counts 20 / 20 as amended B2f. *Cluster:* B3g row 1, amended conjunction: (a) A `Snapshots` 1000 at every sample from round 99, 1000 × 200 then 1000 × 403 from round 100 dir 0, every body "file system snapshot limit is 1000"; (b) A `B_snap` identical (0.000 %), instance counts identical, `H` within 0.11 MiB over rounds 99–199; (c) C 2000 × 200, 2000 snapshots, `FileDiff` 2,000,000, rising at every sample, ratio 2.000; (d) B 200 snapshots, 1800 × 403 "limit is 200", B/A 0.2000, C/A 2.0000 (the 1 : 5 : 10 row); (e) `CreateSnapshotOps` = 10(r+1) at every A, B, C sample, `LastWrittenTransactionId` rising after the limit in A and B; (f) fsimage B < A < C, relation 1.0002 [observed: `selfcheck.txt`, `samples.txt`, `creates.tsv`, `fsimage.txt`]. Secondary: "D matches A, with the per-directory message" (counts, `B_snap`, `H`, fsimage = A; 1000 × 403 "per directory snapshot limit is 100"); "E: `Snapshots` = 1000 > 500 after restart" (expected overshoot, bypass A3 (a): 0 replay lines, count from the image).
4. **Excluded rows.** Unit: "T1 maxNumSnapshots > 40, or ok > 40" (refuting) — excluded, 40 / 40. "T1 fileDiffs > 2000 with ok = 40" (refuting) — excluded, 2000. "First failure per directory or quota" — excluded (file-system message). "T2 does not reach 80 / 4000" — excluded. "T4-after NameNode fails to start" — excluded (restarted). Amended rows: T1 refused early / never — excluded (first failure at 41); diff accounting off — excluded; T3 refuted — excluded (32); T4 enforced on load — excluded (40); replay counts off — excluded (20 / 20). Cluster: "A `Snapshots` > 1000 or any 200 after round 99" (refuting) — excluded (1000; 0 × 200 after round 99). "A count capped but `B_snap`/`FileDiff` keep growing at a rate comparable to C" (refuting for memory) — excluded: growth 0 B against C's +91.68 MiB over rounds 99–199. "A `B_snap` flat but `H` grows like C" — excluded: +0.10 MiB against C's +94.52 MiB. "C does not grow linearly" — excluded. "E: NameNode fails to start" — excluded. Amended rows: fsimage fails with heap capped — excluded (1.0002); growth between flat and C-like — excluded (0.000 %, 0.11 MiB); ratios out of band — excluded; C non-linear — excluded; A refused before round 100 — excluded (first 403 at round 100 dir 0); D refuted — excluded (100 per directory, 0 × 200 after round 99); E enforced on load — excluded (1000).
5. **Observed vs. inferred.** (i) The cluster refusals come from the file-system branch of `checkSnapshotLimit` [inferred from the message text, which only `SnapshotManager.java:489-490` produces with "file system"; WebHDFS refusals are not logged by the NameNode (`nn-log-excerpt.txt`: 0), so no server stack trace exists]. (ii) The `B_snap` classes are the heap that grows with the snapshot count [inferred: they are 0 at baseline, `FileDiff` = 1000 × live snapshots exactly in all four runs, and `H − H(base)` follows `B_snap` within 10 % (A 100.36 vs 91.67 MiB; C 194.76 vs 183.35 MiB), the rest being diff-list arrays (`[Ljava.lang.Object;` +5.69 MiB in A)]. (iii) The D control reading is a JMX cache lag (part 2a) [inferred]. (iv) The E heap increase is the loader's per-copy name array (part 2b) [inferred from the class histogram and the source].
6. **Deviations and gaps.** Amendments (§1) before any reading. The four cluster runs ran side by side (amendment) on separate ports and folders; the unit tier finished before the cluster tier started. Variant E' (replay path at the cluster tier) not run; the unit T4 covers the replay path. Per-snapshot bytes are inferred from class totals (B3d, "not directly observable"). The cluster tier refused through WebHDFS only; the RPC path was exercised by the unit tier.
7. **Core question.** The live snapshot count followed the knob exactly — 40 vs 80 at the unit tier, 200 / 1000 / 2000 at the cluster tier — and every create past it was refused with the file-system limit's message while modifications continued (parts 1, 3). The NameNode heap that grows with snapshots (`FileDiff` + `SnapshotCopy` per modified file per snapshot, ≈ 96 KB per snapshot here) followed the count in the ratio 0.2 : 1 : 2 and stopped exactly where the count stopped, flat to the byte over 1000 and 1800 refused creates; the fsimage followed in the same proportion (parts 3, 4). The constraint caps snapshot-driven heap and image size on the live path; a restart with a lower limit keeps all existing snapshots (observed at both tiers), and the bytes per snapshot are not capped by the count.

**Conclusion (one line):** Unit — B2g row 1 — **confirmed** (T3 secondary arm held; T4 overshoot as predicted). Cluster — B3g row 1, conditions (a)–(f) — **confirmed** (D secondary arm matches A, with one JMX-lagged control reading; E overshoot as predicted).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`harness/selfcheck.py run1` re-derives every B2f / B3f comparison from the copied raw files (`run1/selfcheck.txt`: 79 checks, 1 FAIL — "cluster D CreateSnapshotOps = 10(r+1) at every sample :: [(159, 1590)]").

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `run1/unit/loaded-config.txt` (nine lines with the configured values); `run1/cluster/*/arm.log` (`maxSnapshotFSLimit` lines; `-Xms2g -Xmx2g`); `nn-log-excerpt.txt` "Retry cache on namenode is disabled" twice in A (both starts); `hdfs dfs -count` 11 / 10000 / 0 in each `arm.log`. |
| 2. Readings | yes | `D/jmx/r159-act.json` `"CreateSnapshotOps" : 1590`, `r169` 1700; `D/creates.tsv` rounds 155–160: 10 × 403 each; `D/rounds.log` round 160 start 15:36:44 = the sample time. `A/hist/r199.txt.gz` vs `rE.txt.gz` `[B` 16,556 → 1,008,962 re-read by script. |
| 3. Matched row | yes | Unit `results.txt` re-read line by line against B2f (also by `selfcheck.py`, all OK). Cluster: `A/samples.txt` rounds 99 and 199 both `FileDiff 1000000 40000000`, `SnapshotCopy 1000000 56000000`; `Total` 149,311,984 vs 149,421,848 bytes (`H` 142.40 / 142.50 MiB); `fsimage.txt` of A, B, C re-read; ratio arithmetic re-done by hand: 19,225,600 / 96,128,000 = 0.2000 (`B/samples.txt` round 199); 192,256,000 / 96,128,000 = 2.0000 (`C/samples.txt` round 199). |
| 4. Excluded rows | yes | Refuting rows checked against `creates.tsv` (no 200 after round 99 in A and D, after round 19 in B) and the flat samples. |
| 5. Observed vs. inferred | yes | (i) `nn-log-excerpt.txt` "refusals logged: 0" in every run — the inference rests on the message text only, stated as inferred. (ii) `INFO` lines of `selfcheck.txt`. (iii)–(iv) inferred, source lines cited. |
| 6. Deviations and gaps | yes | Freeze 15:13:35 MST before the first compile (15:13:54, `run1/unit/unit-run.log`); section hashes re-checked after section D was filled: unchanged (`run1/freeze-hashes.txt`). |
| 7. Core question | yes | The answer follows B1's steps: count capped at L for two L with the default running on (ceiling follows the knob), disallow message on every refusal, the heap classes flat while modifications continue, the fsimage in proportion. |

### 5.2 Run 2?

**No** — 2026-11-25. Every primary reading is exact or many times inside its band (ratios 0.2000 / 2.0000 against ±20 %; flatness 0.000 % against 2 %); the conclusion does not rest on an inferred statement that a repeat would settle, and it neither refutes the case nor confirms a new bypass (the restart overshoot was predicted).

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers Confirmed, effect `caps`.

**Claim tested (B1):** On a running NameNode, once the live snapshot count reaches `dfs.namenode.snapshot.filesystem.limit` = L, every further `createSnapshot` fails with "file system snapshot limit is L"; from then on the NameNode heap and fsimage bytes that grow with the snapshot count stay flat while the same create-and-modify workload continues; with the default 65536 the same workload keeps growing them linearly. (Secondary: the same per directory for `dfs.namenode.snapshot.max.limit`; expected exception: after a restart with a lower limit the count stays above it.)

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1: T1 40 created, 40 refused from attempt 41 with "file system snapshot limit is 40", `fileDiffs` 2000 while `setPermission` continued; T2 80 / 4000. Secondary: T3 per-directory 32 / 1600 held; T4 restart with 20/5 kept 40 snapshots (20 + 20 replay ERROR lines) and refused the next create | caps (live path; a restart with a lower limit keeps existing snapshots) | run 1 + self-check | 2026-11-25 |
| Cluster | Confirmed — B3g row 1 (a)–(f): A `Snapshots` 1000, 1000 × 403 from round 100 with the file-system message, `B_snap` 96,128,000 B and 1,000,000 `FileDiff` unchanged over rounds 99–199, `H` within 0.11 MiB; B/A 0.2000, C/A 2.0000, C linear (2.000); fsimage 10.07 / 48.44 / 96.41 MB, relation 1.0002. Secondary: D matches A with the per-directory message (one JMX-lagged `CreateSnapshotOps` reading, 1590 vs 1600, not part of its row); E kept 1000 > 500 and refused the create | caps (same bypass on restart) | run 1 + self-check | 2026-11-25 |

**Open call for Jingsong (minor).** D's `CreateSnapshotOps` at round 159 (1590 against the frozen exact 1600) misses an amended B3f prediction. The D arm is secondary by the B3g amendment and its own row ("D matches A, with the per-directory message") holds on every count, byte and message; the attempts themselves are all in `creates.tsv`. Filed as above; read strictly, the D secondary arm would be "Not confirmed (no matching row)" — the primary verdict and the class do not change either way.

**Findings beyond the verdict.**
1. **The count is not a byte cap.** Each snapshot cost ≈ 96 B per file modified after it (`FileDiff` 40 B + `INodeFileAttributes$SnapshotCopy` 56 B, plus diff-list arrays): 96,128 B per snapshot here with 1000 files per directory. A directory with 10^6 files, each touched once per snapshot, would cost ≈ 96 MB per snapshot, so the default 65536 snapshots allows a heap far beyond any NameNode; the limit bounds the number of layers, not their size.
2. **Memory holder worth an OOM look (restart).** After a restart the same 1000 snapshots and 1,000,000 file diffs took 21.08 MiB more live heap (142.50 → 163.58 MiB; `[B` 16,556 → 1,008,962 instances): the fsimage loader gives every file snapshot copy its own name array (`FSImageFormatPBSnapshot.java:244`), where the live path shares the inode's (`INodeAttributes.java:91`). A NameNode sized from its pre-restart heap can run out of heap on restart or on a standby that loads the image; ≈ +25 % on the snapshot heap here (5–8-character names; longer names cost more).
3. **Restart overshoot, observed at both tiers:** with a lower limit the NameNode keeps every snapshot, from the image (cluster E: 1000 > 500, 0 replay lines) and from edit replay (unit T4: 40 > 20, one ERROR line per replayed create above the limit); only new creates are refused.
4. Instrument note: NameNode JMX metrics (`NameNodeActivity`) can be one metrics period stale (D round 159); per-round exact predictions on JMX counters need a settle delay or a read of the RPC/edit log instead.
5. WebHDFS snapshot refusals leave no NameNode log line (0 in every run), unlike RPC refusals (one IPC-server line each in the unit tier) — an operator sees these refusals only in the client's 403 response.

**Feedback filed:** section D of `case-amended.md` (with the dated amendments to B2a, B2e, B2f, B2g, B3a, B3d, B3e, B3f, B3g). Not committed: this session writes outside the repo only.

## 9. What stays on the node

`pc72:/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1/` (9.0 MB): `harness/` (`TestSnapshotLimitUsage.java`, `unit-run.sh`, `cluster-arm.sh`, `cluster-driver.sh`), `logs/` (`copy-source.log`, `cluster-<arm>.out`, `cluster-driver.out`, `unit/` with `unit-run.log`, `compile.log`, `test.log.gz`, results and replay excerpts, surefire outputs gzipped), `cluster/<arm>/{conf,logs,pid,out}` for A–D (NameNode and DataNode logs gzipped; `out/` holds `arm.log`, `samples.txt`, `creates.tsv`, `rounds.log`, JMX JSON, gzipped class histograms, `jstat`, `fsimage.txt`). Deleted: the source copy (with the MiniDFS data), the distribution copy, every run's `nn`, `dn`, `tmp`. No process of this run remains (checked with `ps -u jason92 -o pid=,args= | awk …`: no java, driver or arm process; no listener on ports 20100–20471); the driver PID file `/mydata/s4/DRIVER-jingsong-h40.pid` was removed after the driver had exited (15:41:57); node lock released 15:43:50 MST.
