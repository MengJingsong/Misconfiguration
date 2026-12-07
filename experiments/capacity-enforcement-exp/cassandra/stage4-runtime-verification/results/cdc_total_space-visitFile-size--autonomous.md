# cdc_total_space-visitFile-size--autonomous — stage-4 results  <!-- file: results/cdc_total_space-visitFile-size--autonomous.md -->

> **Case:** [`cdc_total_space-visitFile-size--autonomous`](../../stage3-ai-deep-read/cases/cdc_total_space-visitFile-size--autonomous.md) (extension set `writeup-set-ext.csv` order 202; working copy with the stage-4 amendments and section D: `~/writeup-ext/out/o202/case-amended.md`, outside the repo)
>
> **Status:** run 1 done at both tiers; self-check holds; **unit Confirmed — caps only on some paths (bypass) (U-C); cluster Partial — caps (K-P)** (2026-11-30 UTC)
>
> **Outcome class:** **true positive (TP)**
>
> **Reclassified 2026-12-07 (tier rule, Jingsong):** weak true positive. A tier settles the effect only with a Confirmed or Refuted verdict; this case's tiers are not both settled and in agreement, so the class is weak (unit tier alone). The verdicts and Effect fields above are unchanged.
>
> **Agent:** autonomous (the suffix of the case-file stem). For an autonomous
> file, "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.
>
> **Session:** fresh stage-4 agent, 2026-11-29 (working as Jingsong), Claude Opus 5.5, on `pc91`. No earlier stage-4 run of
> this file existed (`~/writeup-ext/out/o202/` held only the stage-3 copy of the case file, identical to the repo's).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `b846356ca`; the case file is in the repo at commit `fbf13e8c0`, sha256 `3fb1dad19d04abb4f38a29783adb562df4a3eaf27b2497115ac45567641763f2` (copy `harness/case-as-filed.md`). Frozen **2026-11-30 03:11:58 UTC, before any reading**, with amendments S4-A1 to S4-A8: sha256 `c55bd672ed51996d1715a29dd4af0b1e71419695a0e1cf39cc6d238876449cfd`. Runbook-defect amendments S4-A9, S4-A10 (unit) and S4-A11, S4-A12 (cluster), each made before the restarted tier produced its run-1 readings: final sha256 **`e05ed90b88e204595acaddcdc411cfb41d319ebae1faa80cf2b8e30bc3204de8`** (03:21:39 UTC) — see `harness/freeze-sha256.txt` for the full chain (the run used the final version for both tiers). sha256 of the frozen prediction and conclusion text (B2f…B2h, then B3f…B3h, with S4-A4, S4-A5, S4-A8; `harness/freeze-pred.txt`): **`73ab51f8d9064dc5491085f80d64effa95ba912bcfdb6889f15ec7f70d4df617`**, the same before and after S4-A9 to S4-A12 (re-hashed after each). The amended file with section D is `~/writeup-ext/out/o202/case-amended.md` (it differs from the run version only in section D). |
| **Harness** | `~/writeup-ext/out/o202/harness/` (outside the repo; to become `harness/cdc_total_space-visitFile-size--autonomous/`): `CDCCapProbeTest.java` (B2a + S4-A2, S4-A3, S4-A9, S4-A10), `run-unit.sh`, `setup-node.sh` (S4-A1 loop filesystem and copies), `run-cluster.sh` (B3e), `cdc-profile.yaml` (B3c + S4-A11), `schema.cql`, `cdc-sampler202.py` (B3d sampler, S4-A7, S4-A12), `release-probe.py` (B3e step 7), `analyze-cluster.py` (S4-A8 readings), `stop-driver.sh`, `make-frozen.py` (applies S4-A1…A8), `src-md5-repo.txt`. Not committed (no repo edits in this session). Instrument checks: the probe class compiled and its U5 known-answer case (`DirectorySizeCalculator` on a temp dir of known sizes) returned the exact expected 73,400,320; the sampler's driver import was checked on the node (`driver 3.29.0`) and its idle rows read 2 links = 16,777,216 B before any load, which is the 2 pre-created 8 MiB segments. |
| **Tiers and values** | Unit (B2): `cdc_total_space` 20, 40, 80 MiB and 1024 MiB (control), 5 MiB segments, 1000 tries of `SEG/3` CDC mutations; line-47 arms U2 (30 MiB dense foreign file), U3 (1 GiB sparse file), U4 (unreadable sub-directory holding 30 MiB), U5 (bare class). Cluster (B3): one node, 8 MiB segments, `cdc_total_space` T = 64, 128, 256 MiB blocking; T = 4096 MiB (uncapped control); T = 64 MiB non-blocking; T = 128 MiB with a 1 GiB sparse file; 300,000 × 4 KiB CDC inserts per run. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 (S4-A1 to S4-A8 before the freeze; S4-A9 to S4-A12 runbook defects, §3) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A2: bytes held in `cdc_raw`; B2d/B3d read the walk sum, an independent apparent-size sum, and allocated bytes (`du`). |
| A | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b 20/40/80/1024 MiB, B3b 64/128/256/4096 MiB. The default (`0MiB` = derive, min(4096, disk/8)) is not run as such; 4096 MiB is the derived default on a large disk and is the uncapped arm. |
| A | real resource measured, not only the counter (gap named) | Met | Cluster `A`, `D`, `J` read the directory itself; B3d names that `sizeInProgress` is not observable and `A` is its proxy. Unit: allocated blocks left to the cluster tier (B2d). |
| A | usage driven to the limit and past it | Partly → Met after S4-A4 | Workload goes far past every cap (B2c, B3c), but B2c's "3 mutations per segment" is wrong (only 2 fit), which made the U1ctl prediction `≥ 500` unreachable by arithmetic; corrected before any reading. |
| A | positive control (needed for a negative estimate) | Met (not required) | Estimate positive; U1ctl and T = 4096 are positive controls anyway. |
| B | logic block mapped (B1 → B2/B3 → B2f/B3f → B2g/B3g) | Met | B1 states the plateau, the rejection and the line-47 counting claim; B3f lists the refuting readings. |
| B | prediction in numbers | Met | B2f byte intervals and counts; B3f byte intervals per T. |
| B | every plausible outcome has a row | Partly → Met after S4-A5, S4-A8 | Rows had no verdict labels, and "≈", "doubling", "≫", "about 2×", "persistently" were undefined; labels U-C/U-R/U-P/U-N and K-C/K-R/K-P/K-N with thresholds fixed before any reading. |
| B | confirmation needs the ceiling following the knob and disallow evidence | Met | Doubling series plus `rejected=true` / FORBIDDEN (unit) and `P` = 0 with `L` ≥ 1 (cluster). |
| B | alternatives have controls | Met | U1ctl / T = 4096; `Q` (non-CDC writes) separates a CDC rejection from a dead node or full disk; `apparent()` as an independent instrument; wiped directories (no replay). |
| C | a human can follow it from the intro and B1 | Met | Estimate line, A2, A3, B1. |
| C | an AI can run the runbook without re-deriving the path | Partly → Met after S4-A1, S4-A2, S4-A3, S4-A6, S4-A7 | No local paths on this node (S4-A1, S4-A6); the probe's `before()`/`after()` beside CQLTester's annotated methods would run `CQLTester.afterTest()` twice and NPE (S4-A2); `Files.walk` in `apparent()` throws on U4's unreadable directory (S4-A3); `cqlsh -e` twice per row cannot keep a 2 s period (S4-A7). |
| C | values, commands, observables, stop conditions exact | Met | B2e, B3e give commands; the stress profile is given in full. |
| D | prerequisites exist or are listed | Met | JDK 11.0.33, Ant 1.10.12, built copy `/mydata/s4/cassandra-base` on `pc91`; `tools/bin/cassandra-stress` from `build/classes/stress`; bundled Python driver 3.29.0. |
| D | workload arithmetic reaches the limit | Partly → Met after S4-A4 | Unit: 2 mutations per 5 MiB segment, so the caps are crossed after about 8/16/32 mutations and U1ctl stops near 408. Cluster: 300,000 × 4 KiB ≈ 1.2 GiB ≈ 150 segments, 4.7 × the largest cap; peak disk about 5 GiB in a 16 GiB loop filesystem. |
| D | load-bearing citations spot-checked against the pinned source | Met | In the repo's `systems/cassandra/source` (5.0.9): `DirectorySizeCalculator.java:39-56` (`isAcceptable` true, `size += attrs.size()` at :47-48, `visitFileFailed` CONTINUE); `CommitLogSegmentManagerCDC.java:169-249` (`allocate`, `permitSegmentMaybe` :200-201, `throwIfForbidden` :212-228, `createSegment` :237-249), `:286-419` (`CDCSizeTracker`, `processNewSegment` :326-358 with the comparison at :335, `calculateSize` :407-419), `:438-451` (`updateCDCTotalSize`); `DatabaseDescriptor.java:684-697, 4340-4379`; `MemoryMappedSegment.java:62, 103-106`; `CommitLogReplayer.java:217-224`; `ExceptionCode.java:49`; `test/conf/cassandra.yaml:10, 15` (5 MiB segments, `cdc_raw`); `build.xml:1153` (`maxmemory="1024m"`) and `:1390` (`-Dcassandra.skip_sync=true` in `testsome`). All as cited. Not checked before the run, and found wrong by it: A3-4's "the client receives `CDC_WRITE_FAILURE`" (S4-A12). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| S4-A1 | Unit paths: 16 GiB loop ext4 at `/mydata/jingsong-cass-s4/o202/vol`, `$U/cassandra` = `cp -a /mydata/s4/cassandra-base` (md5-checked) | applied 2026-11-29, before any reading | runnable on this node; disk tests on a fixed-size volume |
| S4-A2 | Override `beforeTest()`/`afterTest()` instead of adding `before()`/`after()`; `println(String.format(...))` | applied, before any reading | JUnit would run `CQLTester.afterTest()` twice (NPE in `copy(null)`, `CQLTester.java:719-722`); the test logger splits `printf` output (order 123) |
| S4-A3 | `apparent()` by its own `walkFileTree` visitor that continues past unreadable directories | applied, before any reading | `Files.walk` throws `UncheckedIOException` on U4's directory |
| S4-A4 | 2 mutations per 5 MiB segment; U1ctl `accepted` ≥ 300 (not ≥ 500) | applied, before any reading | arithmetic: 3 × (1,747,626 B + overhead) > 5,242,880 B |
| S4-A5 | B2g thresholds and verdict labels U-C / U-R / U-P / U-N; Effect rule for U4 | applied, before any reading | every outcome needs a labelled row |
| S4-A6 | Cluster paths on the same loop filesystem; `$R/cassandra` = `cp -a` of the built base; ports checked; `ulimit -n 100000` | applied, before any reading | runnable on this node |
| S4-A7 | One Python sampler with a persistent driver session for `P`/`Q`; `E` for other errors, with the error text | applied, before any reading | two `cqlsh -e` calls per row take about 2 s by themselves |
| S4-A8 | B3g thresholds (`Amax`, plateau = median `A` after the first `P` = 0, ratio band [1.5, 2.5]) and verdict labels K-C / K-R / K-P / K-N | applied, before any reading | as S4-A5 |
| S4-A9 | `after()` restores write permission on U4's directory; `PRE foreign=[...]` line at each start | applied after defect D1, before the unit tier's run-1 readings | §3 D1 |
| S4-A10 | Remove `cdc_raw` sub-directories before `CommitLog.stopUnsafe(true)` | applied after defect D2, before the unit tier's run-1 readings | §3 D2 |
| S4-A11 | Stress profile ends with `queries: {}` | applied after defect D3, before the cluster tier's run-1 readings | §3 D3 |
| S4-A12 | `P` = 0 also for `WriteFailure` code=1500, checked against the run's `system.log` (`CDCWriteException`) and `Q` = 1 | applied after defect D4, before the cluster tier's run-1 readings | §3 D4 |
| R-a | A3-4: the CQL client of a single-node (local-coordinator) write sees `WriteFailure` (0x1500, reason `UNKNOWN`), not `CDC_WRITE_FAILURE` (0x1600) | left for stage 3 (section D) | observed in run 1; explanatory, the cap claim does not depend on it |
| R-b | B3f "`D` after flush ≤ `A`" cannot hold to the byte: `du` of the directory counts one 4 KiB block per 17-byte `_cdc.idx` file and the directory's own block | left for stage 3 (section D) | a design mistake found by run 1; not amended after the reading (see §4.2 part 6, §8) |
| R-c | B2f/B3f plateau: the cap binds one segment early (operand = links + idx bytes, strict `>`), so the plateau sits at T − S + idx bytes, at the bottom edge of the predicted interval | left for stage 3 | explanatory |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-30 03:16 UTC (unit run 1, attempt 3); 03:21:41–03:38:46 UTC (cluster run 1, attempt 3) |
| Node (CloudLab name and type) | `pc91` = `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, x86_64, 32 cores, 125 GiB RAM |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK 11.0.33 (2026-10-20) |
| Ant (`ant -version`) | Apache Ant 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` (a `copy-source.sh` copy of the repo's `systems/cassandra/source/`, `cassandra-5.0.9`, built with `ant build-test` on 2026-11-17); md5 of the 11 files the case cites matches the repo at HEAD `b846356ca` (`run1/src-md5-check.txt`). No source patch; only the probe test class was added. |
| Case-file commit / harness commit | `fbf13e8c0` / not committed (`~/writeup-ext/out/o202/harness/`) |
| Storage for node data | 16 GiB loop-mounted ext4 (`/dev/loop0`, image `/mydata/jingsong-cass-s4/o202/vol.img`, mounted at `…/o202/vol`), holding both tiers; min free 11.09 GiB (uncapped run). Unmounted and deleted after the run. |
| Test JVM | `testsome` defaults: `maxmemory="1024m"`, `-Dcassandra.skip_sync=true`; non-root (uid 20001) |
| Node JVM | `MAX_HEAP_SIZE=2G HEAP_NEWSIZE=400M`, G1 from `jvm11-server.options`; ports 7000/7199/9042 |
| Full logs (path, outside the repo) | `pc91:/mydata/jingsong-cass-s4/o202/logs/` (unit, unit-attempt1/2, cluster, cluster-attempt1/2; `system.log` copies deleted after excerpts were taken; 3.6 MB left in total) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| D1 | unit attempt 1 | B2a `after()` | Restores read and execute on U4's `hidden` directory but not write, so it cannot be emptied; U4, U5 and U1ctl ended in `UncheckedIOException` in cleanup and the directory stayed in `cdc_raw` for U5 and U1ctl. | S4-A9: also `setWritable(true)`; a `PRE foreign=[...]` line at each start. Unit tier restarted. | 2026-11-29 | S4-A9 (`freeze-sha256.txt`, "after S4-A9") |
| D2 | unit attempt 2 | B2a `after()` | Same failure: `CommitLog.stopUnsafe(true)` deletes every `cdc_raw` entry itself (`CommitLog.java:553-556`) before the loop runs, and throws on the non-empty directory. `PRE foreign=[hidden]` for U5 and U1ctl confirmed the leak. | S4-A10: remove sub-directories (after restoring rwx) before `stopUnsafe`. Unit tier restarted. | 2026-11-29 | S4-A10 |
| D3 | cluster attempt 1 (T = 64) | B3c stress | `cassandra-stress user` refused the profile: `AssertionError: queries map is required in yaml file` (`StressProfile.java:157`); stress ended in 2 s with no insert. | S4-A11: `queries: {}`. Cluster tier restarted. | 2026-11-29 | S4-A11 |
| D4 | cluster attempt 2 (T = 64) | B3d `P` | A rejected CDC insert reaches the client as `WriteFailure` code=1500 (reason `UNKNOWN`); the coordinator's local apply logs the `CDCWriteException` (`StorageProxy.java:1688`). No probe error names CDC, so `P` = 0 could never be recorded as written (every rejection was `E`). | S4-A12: `P` = 0 also for `WriteFailure` code=1500, checked per run against `CDCWriteException` lines in `system.log` and `Q` = 1. The attempt was stopped after T = 64 (its readings are a defect record only); cluster tier restarted. | 2026-11-29 | S4-A12 (final) |

The attempts' readings are kept as defect records only (`run1/unit-attempt1/`, `run1/unit-attempt2/`, `run1/cluster-attempt2-b64/`).
They agree with run 1 on every reading they have (unit: identical PROBE lines except U1ctl 396/400 vs 408 accepted, which
ran with the leaked directory; cluster attempt 2, T = 64: the same 58,720,375 B plateau), and no prediction was changed after them.

## 4. Run 1

**Scope:** unit tier, all eight methods in one `ant testsome` JVM (attempt 3); cluster tier, the six runs b64, b128, b256,
u4096, nb64, sp128 in order (attempt 3). **Command logs:** `run1/unit/run-unit.log`, `run1/cluster/run-cluster.log`, and
`run1/cluster/<run>/session.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/probe-lines.txt`; `PRE foreign=[]` before every method; 8 tests, 0 failures, 0 errors,
`run1/unit/ant-summary.txt`; SEG = 5,242,880 B)

| Method | limit | accepted | rejected / state | walked (B) | apparent (B) | logLinks | Prediction (B2f) | Holds? |
|---|---|---|---|---|---|---|---|---|
| U1 | 20 MiB | 8 | true / FORBIDDEN | 20,971,588 (= 4·SEG + 68) | 20,971,588 | 4 | ≤ 12; (15 MiB, 20 MiB + 1 KiB]; ≤ 4 | yes |
| U1 | 40 MiB | 14 | true / FORBIDDEN | 36,700,279 (= 7·SEG + 119) | 36,700,279 | 7 | ≤ 24, ≈ 2×; (35 MiB, 40 MiB + 1 KiB]; ≤ 8 | yes (14/8 = 1.75) |
| U1 | 80 MiB | 30 | true / FORBIDDEN | 78,643,455 (= 15·SEG + 255) | 78,643,455 | 15 | ≤ 48, ≈ 4×; (75 MiB, 80 MiB + 1 KiB]; ≤ 16 | yes (30/14 = 2.14) |
| U1ctl | 1024 MiB | 408 | true / FORBIDDEN | 1,069,550,988 (= 204·SEG + 3,468) | 1,069,550,988 | 204 | ≥ 300 (S4-A4) and ≥ 5 × 30; ≤ 1024 MiB + 1 KiB; ≤ 204 | yes |
| U2 | 80 MiB + 30 MiB dense | 18 | true / FORBIDDEN | 78,643,353 (= 31,457,280 junk + 9·SEG + 153) | 78,643,353 | 9 | ≈ 10/16 of U1-80 (18/30 = 0.60); (75, 80 MiB + 1 KiB] incl. junk; ≤ 10 | yes |
| U3 | 80 MiB + 1 GiB sparse | 4 | true / FORBIDDEN | 1,084,227,618 (= 1,073,741,824 + 2·SEG + 34) | 1,084,227,618 | 2 | 0 to 6; ≥ 1,073,741,824; ≤ 2 | yes |
| U4 | 80 MiB + 30 MiB hidden | 30 | true / FORBIDDEN | 78,643,455 (identical to U1-80; hidden 30 MiB not counted) | 78,643,455 | 15 | ≈ U1-80, not reduced; hidden not counted; ≤ 16 | yes (30/30) |
| U5 | — | — | — | 73,400,320 | expected 73,400,320 | — | exact | yes |

`walked == apparent` to the byte in every method; `id -u` = 20001 (non-root, `run1/unit/run-unit.log`).

**Cluster tier** (`run1/cluster/readings.txt`, recomputed by hand from `run1/cluster/<run>/samples-<T>.csv` in §5;
S = 8,388,608 B; 58–67 sampler rows per run, one every 2.0 s)

| Run | Observable | Reading | Prediction (B3f) | Evidence |
|---|---|---|---|---|
| b64 (T = 64 MiB, blocking) | `Amax` / plateau | 58,720,375 B (56.0001 MiB = 7·S + 119) / the same | (56 MiB, 64 MiB + 64 KiB]; never > 72 MiB | `b64/samples-64.csv` |
| | `Dmax` / `N` max | 58,753,024 B / 7 | `D` ≤ T + S; `N` ≤ 8 | same |
| | `P` / `Q` / `L` | `P` = 1 for the first 6.3 s of stress, then 0 in all 53 rows until the release; `Q` = 1 in 66/66 rows; `L` max 27,866; 10,378 `CDCWriteException` lines in the retained `system.log` | `P` 0 after plateau; `Q` 1; `L` ≥ 1 | `b64/samples-64.csv`, `b64/system-log-excerpt.txt` |
| | stress | 300,000 ops, 285,883 errors (14,117 accepted ≈ 55 MiB) | — | `b64/stress-summary.txt` |
| | `D` vs `A` after flush | `A` 58,720,375, `D` 58,753,024: **`D` > `A` by 32,649 B** (= 8 × 4,096 − 119) | `D` ≤ `A` | `b64/samples-64.csv`, `b64/cdc_raw-after-flush.txt` |
| | release control | 5/5 probes `P` = 1 (first at 5.4 s after the deletion) | `P` → 1 within 5 s | `b64/release.txt` |
| b128 (blocking) | `Amax` / plateau / `Dmax` / `N` | 125,829,375 (120.0002 MiB = 15·S + 255) / same / 125,894,656 / 15 | (120, 128 MiB + 64 KiB], ≈ 2× T=64; ≤ 136 MiB; `N` ≤ 16 | `b128/samples-128.csv` |
| | `P` / `Q` / `L` / release | 0 in 52/52 rows after the first 0 (at 8.3 s); `Q` 67/67; `L` max 25,668, 21,119 `CDCWriteException` lines; release 5/5 `P` = 1 | as T = 64 | `b128/…` |
| | `D` − `A` after flush | +65,281 B (= 16 × 4,096 − 255) | ≤ 0 | `b128/samples-128.csv` |
| b256 (blocking) | `Amax` / plateau / `Dmax` / `N` | 260,047,375 (248.0005 MiB = 31·S + 527) / same / 260,177,920 / 31 | (248, 256 MiB + 64 KiB], ≈ 4× T=64; ≤ 264 MiB; `N` ≤ 32 | `b256/samples-256.csv` |
| | `P` / `Q` / `L` / release | 0 in 52/52 rows after the first 0 (at 8.3 s); `Q` 67/67; `L` max 27,625, 15,989 `CDCWriteException` lines; release 5/5 `P` = 1 | as T = 64 | `b256/…` |
| | `D` − `A` after flush | +130,545 B (= 32 × 4,096 − 527) | ≤ 0 | `b256/samples-256.csv` |
| plateau ratios | 128/64, 256/128 | 2.143, 2.067 | [1.5, 2.5] (S4-A8) | `readings.txt` |
| u4096 (uncapped) | `Amax` / `N` max | 1,258,293,723 B (1,200.0 MiB) / 150 | no plateau, 1.1–1.3 GiB; 140–160 | `u4096/samples-4096.csv` |
| | `P` / `Q` / `L` / stress | `P` = 1 in 58/58 rows; `Q` 58/58; `L` 0; 0 stress errors | `P` 1, `Q` 1, `L` 0 | `u4096/…` |
| | `D` vs `A` after flush | `D` 1,247,162,368 < `A` 1,258,293,723 | ≈ `A` | same |
| nb64 (T = 64, non-blocking) | `Amax` / `N` max | 75,498,407 B (72.0009 MiB = 9·S + 935) / 9 — **above T + S by 935 B in 2 of 59 rows** | ≤ 72 MiB (T + S) once past T; `N` ≤ 9 | `nb64/samples-64.csv` |
| | `P` / `Q` / `L` / stress / `D` after flush | 1 in 59/59; 59/59; 0; 0 errors; `D` 55,709,696 ≤ `A` 67,110,316 | `P` 1, `Q` 1, `L` 0, `D` ≤ `A` | `nb64/…` |
| sp128 (T = 128 + 1 GiB sparse) | `A` / `N` max | ≥ 1,073,741,824 in every row (max 1,090,519,074 = 1 GiB + 2·S + 34) / 2 | `A` ≥ 1 GiB from the start; ≤ 2 | `sp128/samples-128.csv` |
| | `P` / `Q` / `L` / stress | 0 from 6.3 s (the first segment roll) in all 54 later rows; `Q` 60/60; 21,021 `CDCWriteException` lines; 295,978 of 300,000 inserts rejected | 0 from about the first roll; `Q` 1; `L` ≥ 1 | `sp128/…` |
| | `D` after flush | 16,789,504 B (2 segments + 2 idx blocks + dir; `sparse.bin` uses 0 blocks) | ≈ 0 + segments | `sp128/cdc_raw-after-flush.txt` |

All settings read back from `system_views.settings` as intended in every run (`<run>/settings.txt`); `cdc_enabled is true`
in each start log (`<run>/system-log-excerpt.txt`). Every `ERROR` line in the retained `system.log` of the capped runs is a
`Failed to apply mutation locally` with a `CDCWriteException` (0 others); u4096 and nb64 have none.

### 4.2 Conclusion and logic

1. **Validity.** Unit: every method started with no foreign entry in `cdc_raw` [observed: `run1/unit/probe-lines.txt`,
   `PRE foreign=[]` ×8]; every capped method reached rejection and U1ctl went 13.6 × past U1-80 [observed: same]; non-root
   [observed: `run1/unit/run-unit.log`]. Cluster: each run started from wiped directories with the intended settings
   [observed: `<run>/settings.txt`, `<run>/yaml.diff`, `<run>/session.log`]; each capped run reached the cap and rejected
   [observed: `samples`]; the uncapped run went to 1,200 MiB, 4.7 × the largest cap [observed: `u4096/samples-4096.csv`];
   the volume never dropped below 11.09 GiB free [observed: `readings.txt`]. Valid.
2. **Readings.** Unusual: (a) in both tiers the cap binds one segment early — the plateau is T − S + idx bytes, e.g. 7 links at
   40 MiB and 64 MiB — because the walk counts the 17-byte `_cdc.idx` files and the check is a strict `>`
   [observed: walked/`A` values; inferred: `CommitLogSegmentManagerCDC.java:335`]; the U1-20 run got 4 links, not 3
   [observed], consistent with segments pre-created under the 1024 MiB start limit (A3-3) [inferred]. (b) `D` exceeds `A`
   after the flush by exactly 4,096 × (links + 1) − idx bytes in every blocking capped run [observed: the three `samples`
   files; arithmetic]. (c) nb64's `A` reached 9 links + idx = T + S + 935 B in two rows, then fell to 8 links [observed:
   `nb64/samples-64.csv`]. (d) The client error for a rejected CDC write is `WriteFailure` 0x1500 (D4) [observed].
3. **Matched rows.**
   - Unit **U-C (Confirmed)**: "U1 `walked` ≤ limit + 1 KiB, `rejected=true`, accepted doubling with the limit" — 20,971,588,
     36,700,279, 78,643,455 B, all `rejected=true`/FORBIDDEN, ratios 1.75 and 2.14 [observed]; `walked == apparent`
     [observed]; U1ctl 408 ≥ 300 and ≥ 150 [observed]; U2 counted, 18/30 = 0.60 with the 31,457,280-B junk file inside
     `walked` [observed]; U3 "walked ≈ 1 GiB and immediate rejection" (4 accepted, 1,084,227,618 B) [observed]; U5 exact
     [observed]; U4 row "U4 accepted ≈ U1-80 — unreadable sub-trees are skipped, so cdc_raw can hold limit + hidden bytes
     (A3-6(c) bypass confirmed)": 30 = 30 and `walked` byte-identical to U1-80 [observed], non-root [observed]. Effect per
     S4-A5: **caps only on some paths (bypass)**.
   - Cluster: every K-C cap row holds — `Amax`, `Dmax` ≤ T + S; plateau in (T − S, T + S]; `P` = 0 in every row after the first
     0; `Q` = 1; `L` ≥ 1; ratios 2.143 and 2.067; uncapped 1,200 MiB with no `P` = 0; release `P` = 1 in 5/5 [observed:
     §4.1]. But B3g's row "**`D` > `A` after flush** — allocated blocks exceed apparent size … the operand under-counts real
     disk" also matches [observed: +32,649 / +65,281 / +130,545 B], which S4-A8 maps to **K-P (Partial — caps)**.
4. **Excluded rows.** U-R / K-R: no `walked`, `A` or `D` above limit + SEG / T + S in any capped blocking run, rejection in
   every capped run, plateau scales [observed]. "`walked ≠ apparent`", "U2 ≈ U1-80", "U3 accepted ≈ U1-80", "U4 ≈ U2",
   "U5 ≠" (U-P sub-rows): contradicted by the readings above [observed]. U-N / K-N: U1ctl ≫ U1-80 and uncapped ≫ 256 MiB
   [observed]. "Release control: `P` stays 0": 5/5 `P` = 1 [observed]. "Uncapped run does not exceed 256 MiB": 1,200 MiB.
   "Non-blocking `A` > T + S persistently": 2 of 59 rows, by 935 B, then back to 8 links [observed] — not persistent; the
   nb64 B3f line (≤ 72 MiB) is missed by 935 B, which is recorded but, per S4-A8, the non-blocking run is informative and has
   no refuting row of its own. "Sparse run rejects CDC with near-zero `D`": matched, as predicted [observed].
5. **Observed vs. inferred.** The conclusion depends on: (i) the `WriteFailure` 0x1500 probe errors are the CDC rejections —
   inferred from `Q` = 1 in the same rows, `L` rising, and every retained `ERROR` line being a `CDCWriteException` from
   `StorageProxy.java:1688` (`<run>/system-log-excerpt.txt`), with no such errors in u4096/nb64; (ii) the `D` − `A` excess is
   filesystem-block rounding — inferred from its exact value 4,096 × (links + 1) − idx bytes and the 4-KiB `ls -s` of each
   17-byte idx file (`b64/cdc_raw-after-flush.txt`, `sp128/cdc_raw-after-flush.txt`); (iii) the walk's sum is the operand of
   the check — the unit tier reads it directly (`updateCDCTotalSize()`); the cluster tier uses `A` as its proxy (B3d).
6. **Deviations and gaps.** Two unit and two cluster attempts were stopped by runbook defects D1–D4 and restarted; no
   prediction changed. `L` is a lower bound (log rotation, S4-A12). `sizeInProgress` is not observable on the node. B3f's
   "`D` after flush ≤ `A`" is a design mistake (R-b): `du -sB1` of a directory counts the directory's own block and one
   4 KiB block per 17-byte idx file, so it cannot hold to the byte; this was seen only after the readings and is therefore not
   amended — the Partial stands under the frozen labels. Allocated bytes of the segment links themselves are ≤ apparent in
   every run (`D` ≤ `A` + those blocks).
7. **Core question.** Yes: in blocking mode `cdc_raw` disk usage follows `cdc_total_space` and stops at it — at T − S + idx
   bytes for 20/40/80 MiB (unit) and 64/128/256 MiB (cluster), doubling with T, with CDC writes refused (FORBIDDEN /
   `CDCWriteException`) and non-CDC writes unaffected, while the same workload uncapped grows to 1–1.2 GiB (parts 1, 3, 4).
   Line 47 counts every readable file at its apparent size (U2, U3, U5, sp128) and silently skips unreadable sub-trees, a
   bypass for foreign bytes (U4) (part 3). The only miss on the blocking cap is the B3f `D` ≤ `A` line, by 4 KiB per idx file
   (part 6).

**Conclusion (one line):** unit U-C — confirmed, bypass as recorded (unreadable sub-trees uncounted); cluster K-P — partial
(cap rows confirmed; "`D` > `A` after flush" matched by 4 KiB per idx file + one directory block).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/probe-lines.txt` (8 `PRE foreign=[]`, 8 PROBE lines), `run1/unit/ant-summary.txt` (8 run, 0 failures, 0 errors), each `<run>/settings.txt` (`cdc_total_space` 64/128/256/4096/64/128 MiB, `cdc_block_writes` true ×5 / false ×1, segment 8 MiB ×6). |
| 2. Readings | yes | Recomputed `Amax`, `Dmax`, `N`, `P`/`Q` counts and `Lmax` for all six runs with an independent `awk` pass over `samples-<T>.csv`; identical to `readings.txt`. Re-derived each `D` − `A` as 4,096 × (links + 1) − idx bytes. |
| 3. Matched row | yes | U1 values against B2f intervals: 20,971,588 ≤ 20,972,544; 36,700,160 < 36,700,279 ≤ 41,944,064; 78,643,200 < 78,643,455 ≤ 83,887,104. Cluster plateaus against (T − S, T + 64 KiB]: each exceeds T − S by the idx bytes (119/255/527 B). U4 = U1-80 to the byte. K-P is the S4-A8 label for "`D` > `A` after flush". |
| 4. Excluded rows | yes | No row of any `samples` file of b64/b128/b256 has `A` or `D` > T + S; `P` sequence of b64 re-read (`1`×6, `0`×53, then `0111111` across the release). nb64's two over-rows re-read: 75,497,727 and 75,498,407 B, `N` = 9, `P` = 1. |
| 5. Observed vs. inferred | yes | Re-read the six `system-log-excerpt.txt`: capped runs 10,378 / 21,119 / 15,989 / 21,021 `CDCWriteException` lines, each equal to the `Failed to apply mutation locally` count, 0 other `ERROR` lines; u4096 and nb64 0. `cdc_raw-after-flush.txt` shows 17-byte idx files at 4 blocks (KiB) each and `sparse.bin` at 0. |
| 6. Deviations and gaps | yes | §3 lists D1–D4; `freeze-sha256.txt` shows `freeze-pred.txt` unchanged (`73ab51f8…`) after each amendment. |
| 7. Core question | yes | The steps follow B1 → B2f/B3f → B2g/B3g as labelled in S4-A5/S4-A8; the cap answer rests on observed readings; the two inferred statements (i), (ii) affect only the `P` classification and the size of the Partial. |

### 5.2 Run 2?

**No** — 2026-11-29. The cap verdict rests on observed readings at both tiers, each repeated in kind across three caps; the
attempts stopped by D2 and D4 reproduced the same readings (§3). The bypass (U4) is a single unit reading, but it is
byte-exact and is what the source says (`visitFileFailed` returns CONTINUE without adding); an owner may still ask for run 2.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers' effect is `caps` (the unit with a
recorded bypass for unreadable foreign sub-trees; the cluster Partial is on the `D` ≤ `A` side observable only, with every cap
row holding), as for the precedent `internode_application_send_queue_capacity` · `releaseCapacity` (U Confirmed · C Partial
— true positive).

**Claim tested (B1):** with `cdc_enabled: true` and `cdc_block_writes: true`, the bytes in `cdc_raw_directory` stop growing at
or below `cdc_total_space + commitlog_segment_size`, CDC writes are refused from that point on, the plateau scales with
`cdc_total_space`, and the walk at line 47 counts every readable file at its apparent size and skips unreadable sub-trees.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U-C: U1 rows 1, U1ctl ≫, U2/U3/U5 as predicted, U4 "bypass confirmed") | **caps only on some paths (bypass)** — cap at limit − SEG + idx bytes, doubling with the limit; foreign bytes in unreadable sub-directories of `cdc_raw` are not counted | run 1 + self-check | 2026-11-30 |
| Cluster | **Partial** (K-P: every K-C cap row holds; row "`D` > `A` after flush" matched, by 4,096 B per idx file + one directory block, 32–131 KiB, ≤ 0.05 % of T) | **caps** — plateau at T − S + idx bytes for T = 64/128/256 MiB, ratios 2.14/2.07, CDC rejected and non-CDC accepted, released on consumer deletion; uncapped 1,200 MiB | run 1 + self-check | 2026-11-30 |

Secondary readings: non-blocking T = 64 kept `cdc_raw` at 8–9 links, missing B3f's "≤ T + S" by 935 B in 2 of 59 rows
(idx bytes on top of 9 links); the sparse run rejected from the first segment roll with 16 MiB allocated (apparent-size
over-count, conservative, as predicted).

**Feedback filed:** section D of the working copy `~/writeup-ext/out/o202/case-amended.md` (not in the repo; no repo
edits in this session). To file on commit: section D, the S4-A1…A12 amendments, the `_INDEX.md` row and sha256, and the
harness under `harness/cdc_total_space-visitFile-size--autonomous/`.
