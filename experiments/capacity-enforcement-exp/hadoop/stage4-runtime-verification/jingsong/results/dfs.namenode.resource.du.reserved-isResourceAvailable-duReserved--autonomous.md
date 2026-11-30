# dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved--autonomous — stage-4 results (queue order 38)

> **Case:** [`dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved--autonomous`](../../stage3-ai-deep-read/jingsong/cases/dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved--autonomous.md)
>
> **Status:** **verdict filed, 2026-11-25 — Confirmed — caps (unit tier and cluster tier).** Audited 14:50 MST before any reading; run 1 14:52–15:08 MST (cluster tier restarted once, runbook defect 1); self-checked; no run 2.
> **Effect on the constraint:** `caps`.
>
> **Outcome class:** **true positive** (stage-3 estimate `positive`; both tiers Confirmed, effect `caps`).
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit), B3f/B3g (cluster); runbook = B2a–B2e / B3a–B3e; feedback = section D.

Run 1 by a fresh stage-4 agent working as Jingsong, on `pc91`. Node lock `/mydata/s4/NODE-LOCK` taken 2026-11-25 14:45:13 MST
(`jingsong-h38-stage4`). Shell times below are MST; daemon and surefire log timestamps are UTC (MST + 7 h).

## 1. Before run 1 — design audit and freeze (written 2026-11-25 14:50 MST, before any reading)

| Field | Content |
|---|---|
| **Case-file version** | `hadoop/stage3-ai-deep-read/jingsong/cases/dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved--autonomous.md`, last commit `cd9e1cded`, repository HEAD `4619e4a1c`. sha256 at filing `756f92c7480bafe11cd550399d78bd50eb8ad04ea789f0047d04c362fe13916d` (= the stage-3 copy in this folder, `diff` empty). **Frozen (amended) version:** `case-amended.md` with D1-1 … D1-10, sha256 **`a3f1b0543a9f0a08e190370ef026f3ee9bc17424915f420758e5f0acfcf87ca1`**. Frozen text hashes (sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` and the B3 equivalent, first 16 hex): **B2f–B2h `9ff4484f95a436b9`** (filed `76a52ee80511a141`; changed by D1-4, D1-5), **B3f–B3h `e242f3efee114896`** (filed `f96e0026ee7650d3`; changed by D1-9, D1-10). B1 is unchanged. Only section D may change after this point (feedback), plus runbook-defect fixes outside B2f–B2h / B3f–B3h. |
| **Harness** | `harness/` in this folder; on the node under `$RUN/harness/` (`$RUN` = `/mydata/jingsong-s4/dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved-run1`). Not committed (output outside the repo). md5: `TestNNDuReservedBoundary.java` `1f3d639c`, `unit-run.sh` `c44eb399`, `cluster-run.sh` attempt 1 `cbc35b9f` (kept as `cluster-run-attempt1.sh`), attempt 2 `f4351de0`, `sampler.py` `424ff001`, `validlen.py` `a79076e9`, `analyze-unit.py` `5ecca0ac`, `analyze-cluster.py` `07cf1711`, `amend.py` `89f6f0c1` (builds `case-amended.md`). Instrument checks: test class test-compiled offline (BUILD SUCCESS, `run1/unit/unit-run.log`); `validlen.py` known answer 3 on `abc` + 0xFF fill (`run1/instrument-check/`); benchmark class loads (usage text, `run1/cluster/cluster-run.log` setup part on the node). |
| **Tiers and values** | Unit (B2): checker test R ∈ {0, U0 − 64 MiB, U0 + 64 MiB, `Long.MAX_VALUE`} + 128 MiB filler; monitor test R = U1 − 32 MiB (D = 32 MiB, filler 24 MiB, interval 200 ms) and the R = 0 control; 1 GiB ext4 `-m 0` image. Cluster (B3): 512 MiB ext4 `-m 0` image, U_f = 140 MiB, R ∈ {0 (calibration + control), 100m, 130m, 130m @ 5000 ms, 200m at start}, interval 1000 ms (one run 5000 ms); pseudo-distributed NN + DN on the default ports (free on `pc91`, `ss -ltn`). |
| **Audit bottom line** | **Ready after amendments**, 2026-11-25 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is disk bytes | Met | A2/B1: free bytes (`getUsableSpace` = df avail) on the NameNode edits volume; NameNode usage = edit-log file bytes (B2d `E`, B3d `du`/`ls`). |
| A | knob varied, ≥ 3 values incl. default | Met | Unit: four checker values incl. 0 and MAX + a floor and an R = 0 control; cluster: 0, 100m (the default), 130m, 130m @ 5 s, 200m (B2b, B3b). R placed relative to the image's free space, the only way to reach the floor on a fixed image. |
| A | real resource measured | Met | df avail and edit-log file lengths (allocated bytes incl. preallocation) are the real disk resource; `txid` and FSState are the mechanism (B2d, B3d). |
| A | usage driven to the limit and past it | Met | Unit: 8 MiB headroom vs N_max = 2 M mkdirs; cluster: N = 1.5 × the ops to cross the 100m floor (B2c, B3c). |
| B | each step says what it establishes | Met | B2h/B3h say what each control and run establishes. |
| B | prediction in numbers / relation | Partly → Met | B2f/B3f give numbers and bounds; the terms they use (b, ops/s, "U at trip", "constant", baselines) were not defined → D1-4, D1-8, D1-9. |
| B | every plausible outcome has a row | Partly → Met | Missing: recovery failure, limit never reached, a 1-s overshoot beyond the bound with a moving stop point, checker values off → D1-5, D1-10. Exceeds-limit (bypass row), flat (control row), invalid (external writer) exist. |
| B | confirmation needs ceiling-follows-knob and disallow evidence | Partly → Met | Row 1 of B2g/B3g asked only for the stop point; the WARN at `NameNodeResourceChecker.java:88-90` + "Entering safe mode" + `SafeModeException` made explicit → D1-5, D1-10. |
| B | alternatives and their controls | Met | R = 0 control (workload/disk-full), two floors (benchmark limit), 5 s interval (poll lag), recovery and manual-leave probes, dedicated image (external writers) (B2h, B3h). |
| C | a human can follow it | Met | B1 + B2f/B3f. |
| C | an AI can run it without re-deriving | Partly → Met | MiniDFSCluster's two name dirs double every edit (D1-2); NNThroughputBenchmark hangs after the first exception, needs distinct base dirs and leaves safe mode on its own (D1-7). |
| C | knob, values, workload, commands, observables exact | Partly → Met | Pre-trip sampling every 5,000 ops cannot bracket a 200 ms poll → 50 ms U sampler, 1,000-op rows (D1-3). |
| D | prerequisites exist or are listed | Partly → Met | `pc91`: sudo, loop mounts, JDK 8 (`1.8.0_514`), Maven 3.6.3, built distribution at `/mydata/jingsong-s4/hadoop-base` with `hadoop-hdfs-3.4.2-tests.jar` and `hadoop-common-3.4.2-tests.jar`; ports 9000/9870/9864/9866/9867 free. The design's `rsync ~/hadoop-3.4.2` + `install` replaced by `copy-source.sh` + offline module test (D1-1); a startup-time fsimage save after 1 h prevented (D1-6). |
| D | workload arithmetic reaches the limit | Met | Unit: 8 MiB headroom / b (≈ 60–150 B per mkdir) ≈ 60k–140k ops ≪ 2 M. Cluster: N = 1.5 × 40 MiB / b ≈ 0.4–1 M mkdirs per run, ≈ 60 MiB of edits in the control, fits U_f = 140 MiB on a 512 MiB image; NN heap 1 GiB holds ≈ 1–2 M directories. |
| D | load-bearing citations spot-checked | Met | Against `systems/hadoop/source` (clean): `NameNodeResourceChecker.java:82-93` (operand `df.getAvailable()`, strict `<`, WARN, return false), `:108-143` (constructor, edits dirs, `getLongBytes`), `:154-166`; `DF.java:95-97` (`getUsableSpace`); `FSNamesystem.java:882-884` (interval), `:1344-1345`, `:1453-1455` (monitor started in active services), `:4513-4520` (`checkAvailableResources`), `:4541-4571` (monitor loop, log lines at 4549, 4558), `:5225-5245` (`enterSafeMode`: `logSyncAll`, flag), `:5253-5267` (`leaveSafeMode`), `:5141-5164` (`setSafeMode` LEAVE → `leaveSafeMode(false)`), `:5272-5276` (tip "Resources are low on NN"), `:5635-5636` (FSState), `:4779-4781` (`getLastWrittenTransactionId`), `:7128-7130` (`setNNResourceChecker`); `EditLogFileOutputStream.java:225-245` (preallocation in `fill` chunks); `MiniDFSCluster.java:169, 370, 1291-1319, 2801`; `NNThroughputBenchmark.java:244-296, 698, 720-744`; `FSImage.java:765, 869-880`; `BlockManagerSafeMode.java:214` (no extension with 0 blocks). As cited (monitor loop lines within ±1). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | `copy-source.sh`, offline module test, no `install` to shared `~/.m2` | D1-1, 2026-11-25 | node rules |
| 2 | one managed name dir in MiniDFSCluster (`enableManagedDfsDirsRedundancy(false)`); installed checker from the NN's own conf | D1-2 | two edits files would double every write and break B2f's 1 MiB bound |
| 3 | 50 ms U sampler, 1,000-op rows, output file for log lines | D1-3 | the 200 ms poll bound cannot be read from 5,000-op samples |
| 4 | define b, ops_per_200ms, U at trip, "constant", "≤ 2 polls" | D1-4 | unambiguous reading of B2f |
| 5 | disallow evidence in row 1; rows for recovery failure, checker mismatch, limit not reached | D1-5 | B group requirements |
| 6 | distribution copy, tests jars on the classpath, `checkpoint.period` huge, `--daemon` | D1-6 | runnable; keeps a startup fsimage save off `$NNVOL` |
| 7 | NNThroughputBenchmark: kill after the trip, distinct base dirs, no `-keepResults`, fallback loop for the startup run | D1-7 | the benchmark hangs, its names collide across runs, and it issues a manual safe-mode leave |
| 8 | baselines and order of each cluster run | D1-8 | unambiguous ΔE |
| 9 | define ops/s, headroom, excess, "flat", "within 1 s" | D1-9 | unambiguous reading of B3f |
| 10 | disallow evidence in row 1; rows for 1-s overshoot, recovery, limit not reached, invisible poll lag | D1-10 | B group requirements |
| 11 | concurrent clients beyond 4 threads, HA/standby, `dfs.namenode.resource.checked.volumes` and required/redundant policy are not exercised | left for stage 3 | outside the design; the bypass list of A3 stays untested except saveNamespace and manual leave |
| 12 | the default deployment (edits on the large `/mydata`) is not filled | left for stage 3 | not allowed on the shared node; the floor is tested on dedicated images |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25, 14:45–15:12 MST (lock taken 14:45:13) |
| Node | `pc91` = `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu` (matches the environment.md node table), 32 cores, 125 GiB |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK / build tool | `/usr/lib/jvm/java-8-openjdk-amd64`, OpenJDK `1.8.0_514`; Maven 3.6.3 offline (modules from `~/.m2`, node build 2026-11-24). Ant not used (Hadoop). |
| Local source copy | `copy-source.sh` from repository HEAD `4619e4a1c` → `$RUN/src` (baseline `rel/release-3.4.2`; `git status` shows only the added test class) |
| Distribution (cluster) | `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` copied to `$RUN/cluster/hadoop`; NN + DN with `hdfs --daemon start`, `HADOOP_HEAPSIZE_MAX=1g`, default ports |
| Case-file commit / harness | case file `cd9e1cded`, frozen as in §1; harness not committed (md5 in §1) |
| Storage for node data | Unit: 1 GiB sparse image, `mkfs.ext4 -q -F -m 0`, loop-mounted at `$RUN/unit/utvol` (df avail 1,003,900,928 B). Cluster: 512 MiB image, same mkfs, at `$RUN/cluster/nnvol` (df avail 500,113,408 B), holding only the NameNode name/edits dir and the filler; DataNode dir, logs, tmp, conf on `/mydata` off the image. ext4 kept (D1-1): operand and df both read `f_bavail`. |
| Full logs | `$RUN/logs/` on `pc91` (unit, cluster, cluster-attempt1 incl. daemon logs); excerpts in `run1/` here |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file change |
|---|---|---|---|---|---|---|
| 1 | cluster attempt 1 (14:56–14:59 MST) | B3d / D1-9 (`LastWrittenTransactionId`) | The JMX `FSNamesystem` bean is a metrics2 source cached for the metrics period (10 s, `MetricsSourceAdapter.java:163-165`; `hadoop-metrics2.properties` `*.period=10`): in the r0 run the sampler's txid moved in ≈ 10-s steps (50055 → 129102 → 250065 …) while the edit-log bytes grew every second (`run1/cluster-attempt1/samples.csv`), so D1-9's ops/s and "flat txid" cannot be read as written. Stopped during the r100 workload (no r100 reading taken). | `*.period=1` in the run's `hadoop-metrics2.properties` (setup step) | D2-1, 2026-11-25 14:59 MST; harness only, no case text changed (B2f–B2h / B3f–B3h hashes unchanged); cluster tier restarted from the beginning on a fresh image (attempt 2, 14:59:41) | note in section D |

## 4. Run 1

**Scope:** unit tier, all of B2e (checker test, tripped monitor run, R = 0 control) in one surefire JVM, 14:53:23–14:56:41 MST; cluster tier attempt 2, calibration + R = 0, 100m, 130m, 130m @ 5000 ms, 200m at start, with manual-leave, saveNamespace and recovery probes, 14:59:47–15:08:05 MST. **Command logs:** `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log` (attempt 1: `run1/cluster-attempt1/`). Analyses (scripts in `harness/`): `run1/unit/analysis.txt`, `run1/cluster/analysis.txt`.

### 4.1 Readings

**Unit tier** (surefire: Tests run 3, Failures 0, Errors 0; readings `run1/unit/o38-readings.csv`, 50-ms U samples `o38-usamples.csv`, NameNode lines `nn-resource-lines.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Checker, U0 = 1,003,896,832: R = 0 → true; R = U0 − 64 MiB → true; R = U0 + 64 MiB → false; `Long.MAX_VALUE` → false | as predicted | `o38-readings.csv` `checker,*` |
| Checker, R = U0 − 64 MiB: 128 MiB filler → U = 869,679,104, false; deleted → U = 1,003,896,832, true; WARN line at `isResourceAvailable(88)` for each false | as predicted | `o38-readings.csv`; `nn-resource-lines.txt` lines 1-3 |
| Calibration (20,000 mkdirs): b = 81.94 B/mkdir (written bytes), 1,613 ops/s → ops_per_200ms = 322.6 | — | `trip,calib` |
| Tripped run: U1 = 1,001,648,128, R = 968,093,696, after 24 MiB filler U = 976,482,304 → H = 8,388,608 (8.000 MiB) | headroom as designed | `trip,setup`, `trip,after-filler` |
| First `SafeModeException` at op 109,275, message "Name node is in safe mode. Resources are low on NN…"; E growth filler→trip 9,437,184 B = 9.000 MiB (written 8.447 MiB) vs bound 8 + 1 MiB + b × 322.6 = 9.025 MiB | within bound | `trip,first-SafeModeException`, `trip,trip`; `analysis.txt` |
| U at trip 967,045,120 = R − 1,048,576 B; bound [R − 1 MiB − b × 322.6, R) = [967,018,686, 968,093,696) | within | `trip,trip` |
| First 50-ms sample with U < R at epoch ms …678,862; monitor WARN "967045120 … below … 968093696" at …678,944; "Entering safe mode" at …678,946 (+84 ms); last successful op ended …678,947 | ≤ 200 ms + 50 ms | `o38-usamples.csv`, `nn-resource-lines.txt`, `analysis.txt` |
| Post-trip 30 s: 147 mkdirs, 147 `SafeModeException`; E = 11,534,336, txid = 129,408, U = 967,045,120 in every row (spread 0) | constant | `trip,post,*`, `trip,post-summary` |
| Recovery: filler deleted → `safe` false after 101 ms; `mkdirs /after` true; one "exiting safe mode" line | ≤ 2 polls | `trip,recovery`; `nn-resource-lines.txt` |
| Control R = 0: 163,913 mkdirs (1.5 × 109,275), no `SafeModeException`, `safe` never true; E growth 13.000 MiB (1.5 × 9.000 = 13.5); at op 110,000 the control had grown 9.000 MiB and went on | grows past the trip point | `ctl,*`; `analysis.txt` |
| Noise guard (50-ms U samples): only jumps > 2 MiB are the filler write (−4.5, −19.5 MiB) and delete (+24.0 MiB) | no external writer | `analysis.txt` |

**Cluster tier** (attempt 2; `run1/cluster/`; b = 122.55 B/mkdir from the 50,000-mkdir calibration, N = 1.5 × 40 MiB / b = 513,362; U at each workload start 146,800,640 = 140 MiB exactly)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| R = 0 | control | ΔE / final U / safe mode | 513,879 txns, ΔE = 61.000 MiB (b × N = 60.0), final U = 79.000 MiB, never `safeMode`, benchmark completed; probes ok | `analysis.txt`; `bench-r0.log` |
| R = 100m | A | stop | all 4 benchmark threads `SafeModeException` "Resources are low on NN"; FSState `safeMode`, tip `low` | `bench-r100.log`; `samples.csv` 22:02:37 |
| R = 100m | A | ΔE, excess, final U | 350,131 txns, ΔE = 41.000 MiB, H = 40.000, excess 1.000 MiB vs bound 1 MiB + b × 11,346 ops/s × 1 s = 2.326 MiB; final U = 99.000 MiB ∈ [97.67, 100) | `analysis.txt` |
| R = 100m | A | timing | sample 22:02:36.323 U = 104,857,600 = R (Operational); 22:02:37.324 U = 103,809,024 < R and `safeMode` in the same row; NN WARN and "Entering safe mode" 22:02:36,815 UTC | `samples.csv`; `nn-resource-lines.txt` |
| R = 100m | A | 60-s window | 60 rows `safeMode`, txid 914,072, edits 115,343,360, U spread 0; 6/6 probes refused | `analysis.txt` |
| R = 130m | B | ΔE, excess, final U | 104,679 txns, ΔE = 12.000 MiB, H = 10.000, excess 2.000 MiB vs bound 2.170 MiB (10,009 ops/s); final U = 128.000 MiB ∈ [127.83, 130) | `analysis.txt` |
| R = 130m | B | timing / window | first U < R row 22:04:04.415, `safeMode` next row (1 s); NN WARN 22:04:04,516, Entering +1 ms; window flat (txid 1,018,755), 6/6 probes refused | `samples.csv`; `nn-resource-lines.txt` |
| R = 130m @ 5000 ms | C | ΔE, excess, final U | 125,923 txns, ΔE = 14.000 MiB, excess 4.000 MiB vs bound 1 MiB + b × 8,489 × 5 s = 5.961 MiB; final U = 126.000 MiB; excess larger than the 1-s run's 2.000 MiB | `analysis.txt` |
| R = 130m @ 5000 ms | C | timing / window | U == R at 22:05:31.507 (Operational), first U < R 22:05:32.508, `safeMode` at 22:05:36.511 (4 rows); NN WARN + Entering 22:05:35,592; window flat, 6/6 probes refused | `samples.csv` |
| R = 200m at start | D | startup path | U = 140 MiB before start, 139 MiB after the new segment; "Entering safe mode" 22:06:44,504; first JMX row 22:06:44.583 `safeMode`, tip `low`; 3 × 1000 `hdfs dfs -mkdir` and 6 probes all refused; ΔE = 0, Δtxid = 0 to the end of the window | `analysis.txt`; `cluster-run.log` |
| 100m, 130m | probes | manual leave under the floor | `dfsadmin -safemode leave` → "Safe mode is OFF"; back to `safeMode` within one interval (r100: Operational polls 3 × 0.2 s, re-entry logged 22:03:40,856; r130: 2 polls) | `cluster-run.log`; `nn-resource-lines.txt` |
| 100m | probe | saveNamespace in resource-low safe mode | U 103,809,024 → 77,762,560 (−24.84 MiB; 25.84 MiB below R); `fsimage_…914073` 25,465,701 B | `cluster-run.log`; on node `logs/cluster/name-current-final.txt` |
| 100m, 130m, 200m | recovery | after truncating the filler | `Operational` after 263 / 489 / 265 ms; `hdfs dfs -mkdir /after-*` rc 0; "exiting safe mode" logged | `cluster-run.log` |
| all | cross-check | `dfsadmin -safemode get` every 5 s | 43 "ON", 28 "OFF", consistent with the phases | `samples-safemode-get.csv` |
| all | hold-fixed | no startup fsimage save; DN data, logs off `$NNVOL` | "Need to save fs image? false" at every start; only `fsimage_0` and the saveNamespace image on `$NNVOL` | node daemon log; `name-current-final.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. Unit: the limit was reached (U fell below R at op ≈ 109k of 2 M) [observed: `o38-readings.csv`]; one edits dir (D1-2) [observed: `trip,editsDirs` lists `name-0-1` only]; interval 200 ms [observed: `interval=200` in the `trip,editsDirs` row; "Already in safe mode" lines 200 ms apart in `nn-resource-lines.txt`]; no external writer [observed: noise guard, `analysis.txt`]. Cluster: every floor run started at exactly U_f = 140 MiB with FSState `Operational` [observed: `cluster-run.log` "U_f set … diff 0", `bench … start`]; R and interval per run [observed: `conf:` lines]; only the NameNode and the filler wrote to `$NNVOL` [observed: flat windows, U spread 0]; no startup fsimage save [observed: daemon log]; JMX txid fresh at 1 s (D2-1) [observed: txid changes every row in `samples.csv`].
2. **Readings.** Nothing contradicts another reading. Two notes: (a) U read exactly R twice in the cluster (preallocation moves free space in 1 MiB steps and U_f − R is a whole number of MiB) and the NameNode stayed `Operational` at equality, tripping one step later [observed: `samples.csv` 22:02:36.323, 22:05:31.507] — the strict `<`; (b) the r130 excess (2.000 MiB) sits close to its bound (2.170 MiB) [observed: `analysis.txt`]; the excess is quantised in 1 MiB preallocation steps [inferred: `EditLogFileOutputStream.preallocate`, every E value is a multiple of 1 MiB per segment].
3. **Matched row.** Unit: B2g row 1 "Checker values as predicted; tripped run stops E growth within the bound; control keeps growing" (+ D1-5 disallow evidence): checker six values as predicted [observed]; E growth 9.000 ≤ 9.025 MiB, flat for 30 s [observed]; control 13.000 MiB, no trip [observed]; WARN at `isResourceAvailable(88)` and "Entering safe mode" at the trip [observed: `nn-resource-lines.txt`]. Cluster: B3g row 1 "Stop point of ΔE / U follows R (100m vs 130m); control grows past both" (+ D1-10): ΔE 41 MiB at 100m vs 12 MiB at 130m, final U 99 vs 128 MiB (difference 29 MiB vs R difference 30 MiB) [observed]; control ΔE 61 MiB, U 79 MiB, past both stop points [observed]; WARN + "Entering safe mode" in each tripped run and `SafeModeException` "Resources are low on NN" in all 4 benchmark threads [observed: `nn-resource-lines.txt`, `bench-r1*.log`].
4. **Excluded rows.** Unit: row 2 (available with U < R) — `avail=false` whenever U < R [observed]; row 3 (U < R but not safe > 2 polls) — safe 84 ms after [observed]; row 4 (growth after safe) — E, txid constant 30 s [observed]; row 5 (overshoot ≫) — 9.000 ≤ 9.025 MiB; row 6 (control trips / flat) — control grew 13 MiB, no trip; row 7 (external writer) — noise guard clean; D1-5 rows: recovery 101 ms and mkdirs true; checker matches; limit reached. Cluster: row 2 (U < R > 2 intervals while Operational) — `safeMode` within 0 / 1 rows at 1 s and 4 rows at 5 s [observed]; row 3 (growth in safe mode) — windows flat [observed]; row 4 (5000 ≈ 1000, both ≫ bound) — both within bounds, 4.0 vs 2.0 MiB; row 5 (control broken) — control grew 61 MiB, no trip; row 6 (startup not entering) — safe mode at the first poll, all mkdirs refused; row 7 (manual leave stays off) — re-entered within one interval; row 8 (saveNamespace) — observed, expected bypass, not a refutation; row 9 (no-sudo external writer) — not applicable, loop image, U spread 0 in windows. D1-10 rows: 1-s excess within bound; recovery ≤ 489 ms with mkdir ok; limit reached in every floor run; poll lag visible (4.0 > 2.0 MiB).
5. **Observed vs. inferred.** The conclusion rests on observed readings only, with these inferences: (i) df avail (`statvfs f_bavail`) equals the checker operand `File.getUsableSpace()` [inferred: `DF.java:95-97`; confirmed by the WARN lines printing the same numbers as the sampler, e.g. 103,809,024]; (ii) the edits file length is the NameNode's disk use on the volume [inferred: `du_current` column moves with it]; (iii) the 1 MiB excess quantum is preallocation [inferred from source].
6. **Deviations and gaps.** Cluster attempt 1 stopped and restarted (defect 1); its partial readings are not used. The benchmark was killed after all four threads failed (D1-7) — the op count is the JMX txid. The startup run used the client loop, not the benchmark (D1-7c). Overshoot is read with 4 client threads only; heavier concurrency, HA/standby, extra checked volumes and the required/redundant policy were not exercised (recommendation 11). The saveNamespace probe and the manual leave are single readings.
7. **Core question.** Usage followed the constraint: with the same workload the NameNode's edit-log growth on the volume stopped at 41 MiB under a 100 MiB floor, 12 MiB under a 130 MiB floor and ran to 61 MiB with no floor (unit: 9 MiB vs 13 MiB), i.e. free space was held at R minus at most one 1 MiB preallocation chunk plus one poll of edits (parts 3, 4). The disallow branch fired directly (WARN at line 88, resource-low safe mode, `SafeModeException`) and released when space returned (part 3). The floor caps NameNode metadata-volume usage; it is bypassed by an admin `saveNamespace` and briefly by a manual leave (part 4, row 7-8 readings).

**Conclusion (one line):** Unit B2g row 1 — confirmed; cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `cluster-run.log` "U_f set" lines (diff 0 before every floor run) and `conf:` lines; `o38-readings.csv` `trip,editsDirs` (one dir); `samples.csv` windows (U spread 0). The interval 200 ms is visible in the `editsDirs` row (`interval=200`) and in the 200-ms spacing of "Already in safe mode" lines. |
| 2. Readings | yes | `samples.csv` rows 22:02:36.323 (U = 104,857,600 = R, Operational) and 22:02:37.324 (U < R, safeMode) re-read; r130 excess 2,097,152 vs bound 2,275,234 B from `analysis.txt`, recomputed by hand: 1,048,576 + 122.554 × 10,009 = 2,275,229 (rate rounding). |
| 3. Matched row | yes | `trip,after-filler` E = 2,097,152 and `trip,trip` E = 11,534,336 → 9,437,184 ≤ 9,463,617; `bench r100/r130 stop` and `start` lines give ΔE 42,991,616 and 12,582,912; `bench-r100.log` has 4 "Resources are low on NN" lines. |
| 4. Excluded rows | yes | Post-trip rows (147, all `SafeModeException`, one E and txid value), control rows (no `safe=true`), startup rows (`safeMode`, `low`, txid 1,144,681 constant) re-read. |
| 5. Observed vs. inferred | yes | The WARN numbers equal the sampler's df avail at the trip (103,809,024; 134,217,728; 132,120,576), which ties operand and observable. |
| 6. Deviations and gaps | yes | Attempt-1 data only in `run1/cluster-attempt1/`, cited for the defect only. |
| 7. Core question | yes | The logic follows B1/B3h: two floors move the stop point by ≈ the R difference (29 vs 30 MiB), the R = 0 control rules out a workload or disk-full limit, the 5000 ms run shows the poll lag, recovery shows the state follows U vs R. |

### 5.2 Run 2?

**No** — decided 2026-11-25 15:12 MST. Both tiers rest on observed readings with direct disallow evidence and a moving control; nothing is refuted and no bypass is claimed beyond the expected admin `saveNamespace` row.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested (B1):** On the active NameNode, once usable space on a checked edits volume drops below `dfs.namenode.resource.du.reserved`, the NameNode enters safe mode within one check interval and its edit-log usage on that volume stops growing, so the volume's free space is held at the floor (undershoot at most one interval's edits plus one 1 MiB preallocation chunk); with reserved = 0 the same workload keeps growing the edit log.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — row 1 (checker as predicted; edit growth stopped at 9.000 MiB ≤ 9.025 MiB bound; control grew 13.000 MiB) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — row 1 (stop point follows R: ΔE 41 / 12 MiB at 100m / 130m, final U 99 / 128 MiB; control 61 MiB; excess within bounds at 1 s and 5 s; startup, recovery, manual-leave as predicted; saveNamespace = expected admin bypass) | caps | run 1 + self-check | 2026-11-25 |

**Feedback filed:** section D of `case-amended.md` (this folder; the repository file is not edited by this session): result summary, D2-1 note, equality reading, notes on NNThroughputBenchmark and MiniDFSCluster for stage 3. `_INDEX.md` §4 needs the frozen sha256 `a3f1b054…` and, with section D, the current `09dfaded732d4deb0bb54e3a9f1ff21313b0275e4df8bfb294def8a489725efc` when the results are filed.

**Findings beyond the verdict:**
- `saveNamespace` in resource-low safe mode writes a full fsimage below the floor (here 25.5 MB, leaving U 25.84 MiB under a 100 MiB floor); the source documents it (`FSNamesystem.java:5058-5060`), worth a doc note.
- `NNThroughputBenchmark` (test jar): a `StatsDaemon` that hits an `IOException` leaves `benchmark()` busy-waiting forever (`isInProgress` counts ops, not thread liveness, 255-257 / 742-744), and `generateInputs`/`cleanUp` silently call `setSafeMode(LEAVE)` (698, 288) — a load tool that turns off safe mode on its own.
- The JMX `FSNamesystem` metrics bean (e.g. `LastWrittenTransactionId`) is stale by up to the metrics period (10 s default) — any harness reading it needs `*.period` lowered.
- No memory holder worth an OOM look: the cap is on disk; NameNode heap held up to ≈ 0.6 M directories at `-Xmx1g` without trouble.

**Left on the node (`pc91`, nothing running, no mount or loop device):** `$RUN` = `/mydata/jingsong-s4/dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved-run1/` (4.8 MB): `harness/`, `logs/` (`copy-source.log`, `unit/` with surefire output, `cluster/` with samples, bench logs and daemon logs, `cluster-attempt1/`). Source copy, distribution copy and both loop images deleted. Node lock released at the end.
