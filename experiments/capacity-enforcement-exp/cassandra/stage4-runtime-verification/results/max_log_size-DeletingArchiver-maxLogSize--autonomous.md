# max_log_size-DeletingArchiver-maxLogSize--autonomous — stage-4 results  <!-- file: results/max_log_size-DeletingArchiver-maxLogSize--autonomous.md -->

> **Case:** [`max_log_size-DeletingArchiver-maxLogSize--autonomous`](../../stage3-ai-deep-read/cases/max_log_size-DeletingArchiver-maxLogSize--autonomous.md) (extension set, order 57, band A)
>
> **Status:** self-checked; verdict filed in this results file and in `case-amended.md` section D (outside the repo, not committed; the repository was not edited). Run 1 finished 2026-11-25 22:13 UTC; node lock released 22:15 UTC.
>
> **Outcome class:** **weak true positive**: estimate `positive`; unit **Confirmed — caps**; cluster **Not confirmed** (no matching row: the on-disk upper bound held and followed the knob, but length drift made the archiver over-delete, K3 keeping 0 files from minute 7; K4 matched row 6, old files tracked and deleted), so the class comes from the unit tier (rule of 2026-10-29). The cluster tier does not disagree on the upper bound.
>
> **Agent:** autonomous. "§9a" means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the
> feedback field is section D. Run by a fresh stage-4 agent working as Jingsong on 2026-11-25 from 14:03 MST
> (21:03 UTC) on `ms0640`. Earlier attempts do not count and none of their readings is used: (a) 2026-11-24 on `ms0625`,
> interrupted by an API usage limit (draft kept as `results-draft-2026-11-24.md`, harness as `harness-draft-2026-11-24/`,
> data as `run1-copy/`); (b) a deferred attempt of 2026-11-25 that returned no result; (c) 2026-11-25 11:40 MST on
> `ms0640`, stopped by the owner at about 11:50 MST while its unit tier ran (its audit draft is kept as
> `results-draft-2026-11-25-1140.md`; its node data was moved to `/mydata/jingsong-cass-s4/o57/attempt-interrupted/`).
> This session reused attempt (c)'s audit, amendments and harness after reviewing them (§1.2), and ran both tiers from
> the start. Everything lives outside the repository in `~/writeup-ext/out/o57/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed in the repository (`cassandra/stage3-ai-deep-read/cases/`, HEAD `8bd1dfb31`) with sha256 `dc2116aba2b45039524f5d7762f9c6254c07d7b5625fedf9603ffb92a7a038a9`; it carries the 2026-11-24 audit amendments S4-A1 to S4-A7 (made before any reading) and the runbook-defect fix S4-D1 (B2d; B2f unchanged). Attempt (c)'s amendments S4-A8 to S4-A11 (2026-11-25, before any reading) are in `case-amended.md`. **Frozen version: sha256 `b2ce696cf353ff8eb4210901cddd79b3a50535312ad34f4e54486675af2a6654`** (unchanged by this session; re-verified 2026-11-25 21:04 UTC before the first reading). Frozen prediction and conclusions tables (B2f–B2g, B3f–B3g and the B2/B3 amendment blocks, extracted by `harness/freeze.sh`): sha256 **`922092efdbd9ee82adc3f75543adfad790eef5a3a93016d06a2f64fddd03afdb`** (re-extracted and byte-identical at 21:04 UTC). This session made no new case amendment. Section D is filled after the run and lies outside the table hash; the file's sha256 after section D is in §8. |
| **Harness** | `~/writeup-ext/out/o57/harness/` (outside the repo; not committed): `MaxLogSizeCapTest.java`, `run-unit.sh`, `analyze-unit.py`, `run-cluster.sh`, `fql-sampler.sh`, `analyze-cluster.py`, `freeze.sh`, `freeze-pred.txt`, `frozen-sha256.txt`. Run copy on the node: `/mydata/jingsong-cass-s4/o57/harness/`. |
| **Tiers and values** | Unit (B2): U1 `maxLogSize` ∈ {1,048,575; 5,242,880; 11,010,048; 104,857,600} over 20 × 1 MiB files; U2 real `BinLog`, `TEST_SECONDLY`, 40 × 256 KiB records/s for 30 s, M ∈ {2^40 (calibration), S/2, 1.5·S, 3.5·S}, S from the calibration. Cluster (B3): one node, FQL `MINUTELY`, stress 5000 op/s × 2 KiB for 12 min; K1 M = 2 GiB, K2 M = 1 TiB (control), K3 M = 1 GiB, K4 = K4a (2 GiB, 12 min, cleared) + K4b (re-enable on the same directory, 2 GiB, 6 min). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 (S4-A1 to S4-A7 and S4-D1 of 2026-11-24 and S4-A8 to S4-A11 of attempt (c) kept; reviewed again by this session, no new amendment). |

### 1.1 Design audit

Attempt (c)'s audit was re-checked line by line by this session on 2026-11-25 (21:00–21:05 UTC) against `case-amended.md`
and the pinned source; the ratings stand. Notes this session added are marked *(this session)*.

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: disk, apparent bytes of rolled `*.cq4` files (`DeletingArchiver.bytesInStoreFiles`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit: four U1 values, three binding U2 values plus a non-binding calibration. Cluster: 1 GiB, 2 GiB, 1 TiB. The 16 GiB default is not run; for a ≈ 8 GiB workload it is non-binding like the 1 TiB control (B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | U1 `D_k`, U2 `R(t)` and `du`, cluster `du` apparent and allocated every 5 s beside the counter; B3d names the gap (no JMX for the counter). |
| A. Core question | usage driven to the limit and past it | Met | U1 20 MiB offered against ≤ 10.5 MiB; U2 ≈ 29 releases against ≤ 3.5·S; cluster ≈ 8 GiB against 1–2 GiB (B2c, B3c). |
| B. Logic | each step says what it establishes | Met | B2b/B3b give each value's role; B2h/B3h the controls. |
| B. Logic | prediction stated in numbers or a clear relation | Met (after S4-A4, S4-A6, S4-A9, S4-A11) | U1 exact; U2 and cluster with reading rules for varying sizes and rates. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly | Not covered by its own row: a bound that holds while retention falls well below `floor(M/S)` (over-deletion from the length drift A3 5c predicts). Such a reading is matched to whichever row it meets, or recorded as "Not confirmed (no matching row)"; left for stage 3 (R-b). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling-follows-knob: U1/U2 values, K1 vs K3 (S4-A6 (iv)). Disallow: "Deleted chronicle store file" lines and files disappearing. |
| B. Logic | alternative explanations and their controls | Met | 100 MiB, 2^40, K2 controls; fresh directories; `getfullquerylog`; stress op rate. |
| C. Specific | a human can follow it from the intro and B1 | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run B2a–B2e / B3a–B3e without re-deriving the code path | Met (after S4-A2, S4-A3, S4-A7) | One JVM per U2 value; release lag; K4 split. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met (after S4-A8, S4-A10) | Node, paths, disk guard. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `ms0640`: JDK 11.0.33, Ant 1.10.12; `/mydata/s4/cassandra-base` is a full, built tree. *(this session)* The fresh `cp -a` copy was md5-compared with the repo source at `8bd1dfb31` again: the only 10 differences are the build-generated files S4-A8 lists (`run1/integrity-2/mismatch.txt`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | *(this session)* 16.8 GB free on `/mydata` at the start (S4-A10 says 17 GB) against a ≈ 10 GiB peak; the 3 GiB guard stays; 62 GiB RAM for a 4 GiB heap; shakedown 4,933 op/s. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met (minor drift) | `DeletingArchiver.java:45-46, 54-76` (strict `>` at `:60`; DEBUG "rolled file size" at `:59`; INFO prints `file.getPath()`, not `toDelete`, at `:73-74`); `StorageService.java:7131-7145` (`enableWithoutClean`); `FullQueryLogger.java:91-118` (`build(true)` only in `enable`, `build(false)` in `enableWithoutClean`); `EnableFullQueryLog.java:29-46` (`--blocking` takes `true|false`) — re-read by this session. Drift: A1's yaml line citations for FQL/audit are swapped; not load-bearing. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| S4-A1 … S4-A7, S4-D1 | (2026-11-24) paths, one JVM per U2 value, release lag, U2 pass rule, cluster paths, cluster reading rules, K4 split, `D_k` over released files | kept as filed | made before any reading; still valid |
| S4-A8 … S4-A11 | (2026-11-25, attempt (c)) node `ms0640` and copy route; U2 `seen` window; disk guard; S4-A6 (iv) terms | kept (in `case-amended.md`) | made before any reading of any 2026-11-25 attempt; reviewed by this session and still valid for this attempt (same node, same copy route, same day) |
| R-a | Fix the yaml citation order in A1 | left for stage 3 | not load-bearing |
| R-b | Add a B3g row for "bound holds, retention well below `floor(M/S)`" (length drift, A3 5c) | left for stage 3 | a conclusions row cannot be added for a reason that depends on readings (a sibling case, order 72, already showed this outcome) |

### 1.2 Harness review (this session, 2026-11-25 21:00–21:05 UTC, before any reading)

Attempt (c)'s harness (itself a review of the 2026-11-24 draft: `seen` for S4-A9, `ant build-test` first, S from `S.txt`,
the `df` guard, S4-A11 windows) was read in full and reused, with one fix:

| File | Finding | Change |
|---|---|---|
| `run-cluster.sh` | `period()` killed the `( tail -F … \| grep … ) &` subshell before `pkill -P` on it, so `tail -F` and `grep` would be orphaned and left running (the node-safety rule). | Children first: `pkill -P $TPID; kill $TPID` (harness only, 14:05 MST; no case-file change). |
| `analyze-cluster.py` | Checked: archiver timestamps are UTC with `T` (`conf/logback.xml:44,61`), as its regex assumes. | none |
| `analyze-unit.py`, `MaxLogSizeCapTest.java` | Checked: test stdout reaches `build/test/logs/…/TEST-*.log` through `LogbackStatusListener` (`test/conf/logback-test.xml`), which is what the analyzer reads. | none |

**Agreement criteria** — run 2 not chosen (§5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25, 21:03–22:15 UTC (14:03 MST start) |
| Node (CloudLab name and type) | `ms0640` = `node1.jason92-326377.misconfiguration-pg0.utah.cloudlab.us`, Utah m400, **aarch64**, 8 cores, 62 GiB |
| OS and kernel (`uname -r`) | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK (`java -version`) | OpenJDK 11.0.33 (2026-10-20) |
| Ant (`ant -version`) | 1.10.12 |
| Local source copy | `/mydata/jingsong-cass-s4/o57/src` = fresh `cp -a` of `/mydata/s4/cassandra-base` (21:04 UTC); md5-equal to the repo's `systems/cassandra/source/` at `8bd1dfb31` except the 10 build-generated files (`run1/integrity-2/`); `git describe` = `cassandra-5.0.9`; `ant build-test` 32 s `BUILD SUCCESSFUL` |
| Case-file commit / harness commit | filed file at `8bd1dfb31` + `case-amended.md` (sha256 `b2ce696c…`); harness not committed (outside the repo by instruction) |
| Storage for node data | `/mydata` (`/dev/mapper/emulab-node1--bs`, 39 GB, 16.8 GB free at the start), local |
| Full logs (path, outside the repo) | `~/writeup-ext/out/o57/run1/` (copied from `/mydata/jingsong-cass-s4/o57/run1/` on the node) |
| Node lock | `/mydata/s4/NODE-LOCK` taken 14:03:50 MST (`jingsong-c57-stage4`), released at the end |

## 3. Runbook defects and deviations

| # | Run | Step | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | — | — | No runbook defect in this attempt: every B2e and B3e step ran as written. | — | — | — |

**Deviations (dated):**
- **DV-1, owner stop (2026-11-25 ~13:50–16:00 EST).** Attempt (c) was stopped by the owner at about 11:50 MST
  (13:50 EST) while its unit tier ran; all its processes were killed and the lock removed. Work on this case resumed
  in this session at 14:03 MST (16:03 EST). Attempt (c)'s node data (small logs, 652 KB) was moved to
  `/mydata/jingsong-cass-s4/o57/attempt-interrupted/`; its 774 MB source copy (with 305 MB of unit test directories) was
  deleted; both tiers were run from the start on a fresh copy. None of attempt (c)'s readings is used. This session
  saw, incidentally, one line of attempt (c)'s unit log (the `-Dcap.S=83886080` it passed) while listing its files; no
  prediction or row depends on it and none was changed.
- **DV-2, harness fix before run 1** (§1.2): `tail -F` kill order in `run-cluster.sh`. Not a runbook change.

## 4. Run 1

**Scope:** both tiers, all values. **Command logs:** `run1/unit-driver.out`, `run1/unit/command.log`,
`run1/cluster-driver.out`, `run1/cluster/command.log`. Readings: `run1/unit/readings.txt`,
`run1/cluster/readings.txt`.

### 4.1 Readings

**Unit tier** (21:05–21:11 UTC; 5 `ant testsome` JVMs, all `BUILD SUCCESSFUL`, 0 failures — `run1/unit/ant-*.log`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 M = 1,048,575 (F−1) | `C_k = D_k = 0` at every k; 0 files kept; mismatches 0 | `unit/u1/TEST-…MaxLogSizeCapTest.log` (`U1,1048575,…`, `U1END`) |
| U1 M = 5,242,880 | `C_k = D_k = F·min(k,5)`; `C_20 = D_20 = 5,242,880`; kept files **16–20** (5, so the boundary is `>`); mismatches 0 | same (`U1,5242880,…`) |
| U1 M = 11,010,048 | `C_k = D_k = F·min(k,10)`; `C_20 = D_20 = 10,485,760`; kept files 11–20; mismatches 0 | same |
| U1 M = 104,857,600 (control) | `C_k = D_k = F·k`; `C_20 = D_20 = 20,971,520`; 20 kept; mismatches 0 | same |
| U1 `C_k ≤ M` at every step | holds for all 80 steps | same |
| U2 calibration S | 31 releases, **every** release-time length 83,886,080 (80 MiB) → S = 83,886,080 | `unit/calibration-sizes.txt`, `unit/S.txt` |
| U2 calibration (M = 2^40) | `C` rose by S per release to 2,600,468,480 (31·S); 0 deletions; 31 `*.cq4` at the end. `R(t)` equalled `C(t)` (rising by S per release) up to 838,860,800 = 10·S at 10.1 s, then rose more slowly (max 1,050,178,976 at 29.3 s; 915,441,640 at the end), because Chronicle's `queue~file~shrink~daemon` shrank each rolled file about 10 s after its release from 83,886,080 to 11,011,608 bytes ("Shrinking … to 11011608" DEBUG lines) | `unit/u2_calibrate/TEST-…log` (`U2S`, `U2END`, `Shrinking`) |
| U2 M = S/2 = 41,943,040 | `C` = 0 at every sample; 31 releases, 31 deletions (each "bytes in store files: 0"); 0 rolled files at all-tracked samples; final 0 `*.cq4`; S4-A4 (ii) mean tracked = 0.000 (target 0) | `unit/u2_half/TEST-…log`; `unit/readings.txt` |
| U2 M = 1.5·S = 125,829,120 | `C` ∈ {S} over the 150 post-crossing write samples; max C = 83,886,080 ≤ M; 30 deletions; mean tracked = 1.000 (target 1); final 1 file | `unit/u2_1_5/TEST-…log`; `unit/readings.txt` |
| U2 M = 3.5·S = 293,601,280 | `C` ∈ {3·S = 251,658,240} over the 136 post-crossing write samples; max C ≤ M; 28 deletions; mean tracked = 3.000 (target 3); final 3 files (the last three cycles) | `unit/u2_3_5/TEST-…log`; `unit/readings.txt` |
| U2 `C(t) ≤ M` (S4-A4 (i)) | 0 samples with C > M in every U2 run | `unit/readings.txt` |
| U2 `R ≤ C`, `R ≤ M` at all-tracked samples (S4-A3) | 0 violations in every run. Samples with one rolled-but-unreleased file: 2 (calibration), 2 (S/2), 1 (1.5·S), 0 (3.5·S); at that one 1.5·S sample R = 2·S for one 200 ms sample | `unit/readings.txt`; `unit/u2_1_5/TEST-…log` (t = 24,372 ms) |
| U2 apparent directory (`du`, 1 s) | max 84,021,248 (S/2), 251,793,408 (1.5·S), 335,679,488 (3.5·S). Against M + S + metadata (131,072): S/2 and 3.5·S within; 1.5·S exceeds it in **1 of 105** samples (the release-lag moment above: kept + rolled-unreleased + active = 3·S) | `unit/du.csv` |
| Deleted sizes = released sizes | every deletion line shows 83,886,080 (no length drift in the capped runs: files were deleted 1–3 s after release, before the ≈ 10 s shrink) | `unit/u2_*/TEST-…log` |
| Log-path bug (A3 4) | each INFO "Deleted chronicle store file: <path>" names the file just released (e.g. `…211054T.cq4` at its own release while 3 older files were kept), not the deleted one | `unit/u2_3_5/TEST-…log` |

**Cluster tier**

Shakedown (15 s, FQL off): 4,933 op/s, 0 errors (`cluster/shakedown/stress.log`). Node started 21:12 UTC, `UN` and
binary `running`; `DeletingArchiver` at DEBUG (`cluster/command.log`). Each run: `getfullquerylog` showed the intended
`max_log_size` and an empty `archive_command` (`cluster/K*/getfullquerylog.txt`). Stress 12 min (K4b 6 min) at
4,993–4,999 op/s, `Total errors: 0` in every run (`cluster/K*/stress-summary.txt`). Lowest free space on `/mydata` 7.3 GB
(K2); the 3 GiB guard never fired (no `ABORT-DISK`). One release-time length `S_i` = 754,974,720 (720 MiB) for every
full minute; partial first/last minutes 285–621 MB (`archiver.log`, "rolled file size"). Rolled files shrank after
release to ≈ 692,58x,xxx bytes (deletion lines).

| Capacity value | Run | Observable (B3d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 1 TiB | K2 (control) | apparent size | grew ≈ 0.645 GiB/min: 0.52, 1.13, 1.77 … 7.58 GiB at minutes 1, 2, 3 … 12; final **8,494,020,784 B (7.911 GiB)**; 13 `*.cq4` (+1 per minute); 0 deletions | `K2/fql.csv`, `K2/archiver.log`, `cluster/readings.txt` |
| 2 GiB | K1 | rolled total / apparent | max rolled **2,041,900,756 (1.902 GiB) ≤ M**; 0 samples rolled > M; max apparent 2,667,510,156 (2.484 GiB); 0 samples > M + newest + metadata. After the first deletion (21:18:00): retained rolled files **2 at every sample** (mean 2.000, 100 rows), mean rolled 1.300 GiB, mean apparent 1.662 GiB | `K1/fql.csv`, `cluster/readings.txt` |
| 2 GiB | K1 | deletions / counter | 11 "Deleted" lines: 2 at 21:18 (first crossing), then 1 per minute; logged counter after each minute's deletion **1,598,755,116 → 1,661,146,740 → … → 2,097,904,352** (+≈ 62.4 MB per minute = release length 754,974,720 − deleted length ≈ 692,58x,xxx); final 1,690,536,236 | `K1/archiver.log` |
| 1 GiB | K3 | rolled total / apparent | max rolled 754,974,720 (0.703 GiB) ≤ M; 0 samples > M; max apparent 1,447,688,344 (1.348 GiB). Retained rolled files: **1 from 21:42 to 21:47 (minutes 2–6), then 0 from 21:47 to the disable (minutes 7–12)**; mean over the 127 post-first-deletion rows **0.480**; mean apparent 0.675 GiB | `K3/fql.csv`, `cluster/readings.txt` |
| 1 GiB | K3 | deletions / counter | counter after deletions 802,866,912 → … → 1,052,442,688 (+62.4 MB/min); at 21:47 the release took it to 1,807,417,408: deleted the older file (692,578,456) **and the file just released (754,974,720)**, leaving **359,864,232** — bytes of files no longer on disk. From then each new release (754,974,720) deleted itself (359,864,232 + 754,974,720 > M): 6 self-deletions, counter stuck at 359,864,232 | `K3/archiver.log` |
| 2 GiB | K4a (K1 again) | as K1 | max rolled 1.713 GiB ≤ M; 0 samples > M; retained rolled 2 (mean 2.000, 104 rows); counter after deletions 1,600,318,400 → … → 2,099,462,996 (+62.4 MB/min); after the disable 2 files left: `2204` (692,580,788) and `2205` (486,539,264) | `K4a/fql.csv`, `K4a/archiver.log`, `K4a/ls-after.txt` |
| 2 GiB | K4b (re-enable, same directory) | old files | at the enable (22:06:18, RMI thread) the new archiver received `onReleased` for **both old files**: `2205` (486,539,264) and `2204` (**754,974,720**: the file, 692,580,788 on disk before, was re-grown when the queue opened); `2205` was released **a second time** at 22:06:27. At 22:08:00 two deletions (416,646,784 and 754,974,720 = the two old files, by FIFO order). At 22:09:00 **ERROR "Failed to delete chronicle store file: …2205.cq4 store file size: 0"** (the duplicate entry; its 486,539,264 B stay in the counter). Old files after K4b: **none** (`2211`, `2212` only) | `K4b/archiver.log`, `K4b/ls-before.txt`, `K4b/ls-after.txt`, `K4b/fql.csv` |
| 2 GiB | K4b | apparent / retained | max apparent 2,268,869,184 (2.113 GiB), max rolled 1.482 GiB ≤ M, 0 samples > M + newest + metadata; retained rolled files 1–2 (mean 1.411 over 56 rows) | `K4b/fql.csv`, `cluster/readings.txt` |
| all | rule S4-A6 (iii) | K2 grows | K2 final 8,494,020,784 ≥ 2 × K1 max apparent (5,335,020,312): **yes** | `cluster/readings.txt` |
| all | rule S4-A6 (iv) / S4-A11 | follows the knob | mean apparent after first deletion K3 724,336,269 < K1 1,785,088,232; retained rolled K3 0.480 < K1 2.000: **yes** | `cluster/readings.txt` |
| all | node | errors | the only ERROR in `system.log` is K4b's "Failed to delete" above; 6 WARN "Failed to shrink file as it exists no longer" (K3's self-deleted files) | `cluster/node-logs/system.log.gz` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Each limit was crossed: U1 at k = 1, 6, 11 [observed: `unit/u1/…log`]; U2 S/2, 1.5·S, 3.5·S
   crossed at the 1st, 2nd and 4th releases of 31 [observed: `U2EV` lines]. The calibration (non-binding) control
   grew `C` to 31·S and the file count to 31 [observed: `unit/u2_calibrate/…log`]. Fresh directories per run; one JVM
   per U2 value (S4-A2) [observed: `run1/unit/command.log`]. Non-root user.
2. **Readings** — one difference from B2f's wording: in the calibration `R(t)` did not rise by S per second for the
   whole run; it did so for the first 10 s (R = C = 10·S at 10.1 s) and then rose by about 11 MB per release, because Chronicle shrank each released file
   from 80 MiB to 11,011,608 bytes about 10 s after release [observed: "Shrinking" DEBUG lines]. B2f itself anticipates
   shrinking (`R(t) ≤ C(t)`, "shrink only lowers sizes"); the control's role (B2h: the same workload grows usage
   without a binding cap) is met by `C` (31·S), the file count (31 kept) and `R` (to 1.05 GB, 12× the 1.5·S plateau)
   [observed]. One 1.5·S `du` sample above M + S + metadata coincides with a rolled-but-unreleased file (S4-A3)
   [observed: `U2S` t = 24,372 ms; inferred: the `du` and `U2S` samplers are not synchronised, so the match is by
   value (3·S), not by time].
3. **Matched row** — B2g row 1: "U1 values match B2f exactly; U2 plateaus at floor(M/S)·S → Mechanism works as
   traced; claim holds at unit level." U1: all 80 steps equal `F·min(k, floor(M/F))` (0 for F−1), C = D, mismatches 0
   [observed]. U2: every release length equals S, so B2f's plateaus apply exactly (S4-A4): C = 0, S, 3·S for S/2,
   1.5·S, 3.5·S at every post-crossing sample, tracked rolled files 0, 1, 3 [observed: `unit/readings.txt`]. Disallow
   evidence: 31/30/28 "Deleted chronicle store file" lines and the files gone from disk [observed].
4. **Excluded rows** — row 2 (`C_k` or `R(t)` > M after a release completes): 0 such samples [observed]. Row 3
   (5 MiB keeps 4 or 6): kept 5 [observed]. Row 4 (count unchanged between 1.5·S and 3.5·S): 1 vs 3 [observed]. Row 5
   (calibration shows no growth): grew to 31 files [observed]. Row 6 (delete failure): 0 "Failed to delete" lines, 0
   ERROR lines [observed].
5. **Observed vs. inferred** — inferred only: the 1.5·S `du` overshoot sample is the release-lag moment (matched by
   value). The conclusion does not depend on it: the S4-A3 rule is evaluated on the `U2S` samples.
6. **Deviations and gaps** — none in the unit runbook. U2 measured apparent size; allocated size (`du` second column)
   was much smaller (sparse files), which B2d does not use.
7. **Core question** — usage followed the constraint: retained rolled bytes were 0, S and 3·S for M = S/2, 1.5·S,
   3.5·S, exactly `floor(M/S)·S`, and 5·F / 10·F / 0 / 20·F in U1, while the same workload without a binding cap kept
   every file (parts 1, 3). The disallow branch fired on every release past the limit (part 3). The constraint caps the
   rolled bytes.

**Conclusion (unit, one line):** B2g row 1 — **confirmed** (caps).

**Cluster tier**

1. **Validity** — valid. FQL on with the intended M and no archive command in every run [observed:
   `K*/getfullquerylog.txt`]; the workload was the same in K1–K4 (4,993–4,999 op/s, 0 errors) [observed:
   `K*/stress-summary.txt`]; the limit was crossed in K1, K3, K4a, K4b (deletion lines) [observed: `K*/archiver.log`];
   the directory was cleared before K1, K2, K3, K4a and not before K4b [observed: `K*/ls-before.txt`,
   `cluster/command.log`]; disk never near the guard [observed: `K*/fql.csv` column 9].
2. **Readings** — two readings depart from B3f. (a) **K3** kept one rolled file for minutes 2–6 as predicted, then
   **none** for minutes 7–12: Chronicle shrank each rolled file after release (754,974,720 → ≈ 692,58x,xxx) and the
   deletion subtracted the shrunk length, so 62.4 MB per deletion stayed in the counter; after five deletions the
   remainder (359,864,232 B, bytes of deleted files) plus one new file exceeded 1 GiB, and every later file was deleted
   at its own release [observed: `K3/archiver.log`]. K1/K4a showed the same creep (+62.4 MB/min) but ended before it
   reached the point where a third deletion per release would start (2,097,904,352 at minute 12; the next release would
   have cut retention to one file) [observed: `K1/archiver.log`; inferred: arithmetic from the logged counter]. (b)
   **K4b**: B3f predicted the old files would never be deleted (A3 5b); instead the new `BinLog`'s queue released both
   old files to the new archiver when it opened, and they were deleted at the first over-limit release [observed:
   `K4b/archiver.log`, `K4b/ls-after.txt`]. The newest old file was also released twice, so the archiver tried to
   delete it twice and logged an ERROR, leaving 486,539,264 phantom bytes in its counter (retention 1.41 instead of 2
   files) [observed: ERROR line; inferred: FIFO order from `DeletingArchiver.java:56,62` since the INFO line prints the
   wrong path].
3. **Matched row** — no single row. B3g row 1 ("K1/K3 plateau at ≤ M rolled + one active file, while K2 grows to
   about 8 GiB → Claim confirmed") holds in its literal upper-bound parts: K1 ≤ 1.902 GiB rolled, K3 ≤ 0.703 GiB, K2 to
   7.911 GiB [observed]. But the row's meaning is "the claim held", and B1's claim includes "retained rolled bytes …
   plateau at about floor(M/S)·S", which B3f/S4-A6 (ii) turn into one file for K3. K3 kept 0 files for half its run
   (mean 0.480) [observed]. No row covers "bound holds, retention below floor(M/S)" (audit R-b), so the K1–K3 readings
   are **Not confirmed (no matching row)**. For K4, B3g row 6 matches literally: "K4 old files deleted → Some cleanup
   tracks earlier files; amend A3 5b" [observed: `K4a/ls-after.txt` lists `2204`, `2205`; `K4b/ls-after.txt` lists
   neither]. It records an amendment to the trace, not a confirmation of B1.
4. **Excluded rows** — row 2 (rolled > M after a roll and stays there, no "Deleted" lines): 0 samples > M in any run,
   11–12 deletion lines in K1/K3 [observed]. Row 3 (K1 and K3 plateaus equal; **Refuted**): K3's mean apparent and
   retained count are well below K1's (0.675 vs 1.662 GiB; 0.48 vs 2.00) [observed]. Row 4 (K2 does not grow): K2 grew
   to 7.911 GiB [observed]. Row 5 (K4 directory > M with old files persisting): old files did not persist [observed].
   Row 7 (directory > M + one active + metadata within one instance; claim wrong): 0 such samples in every run
   [observed: `cluster/readings.txt`].
5. **Observed vs. inferred** — inferred: (i) which file each K4b deletion removed (FIFO order; the INFO line names the
   released file, not the deleted one); (ii) that K1 would have lost its second file at minute 13. Neither changes the
   matched rows: the K4 row rests on the file listings, the K1–K3 verdict on K3's observed retention.
6. **Deviations and gaps** — no runbook defect. The counter is not observable directly; it was read from the
   "bytes in store files" field of the deletion lines (B3d). Run 2 not done (§5.2).
7. **Core question** — usage followed the constraint and the constraint capped it: with the same workload, rolled bytes
   stayed ≤ M at every sample for M = 2 GiB and 1 GiB while the 1 TiB control grew to 7.9 GiB, and the 1 GiB run held
   less than the 2 GiB run (parts 1, 3, 4). The disallow branch fired (deletion lines, files gone). But the cap
   over-enforces: length drift (shrink after release) and double release on reopen leave bytes of deleted files in the
   counter, so retention falls below `floor(M/S)` and, at 1 GiB, to zero; and earlier files are not outside the cap as
   B1 says (part 2). The claim as written did not hold in full.

**Conclusion (cluster, one line):** Not confirmed (no matching row) for K1–K3 — the upper bound held and followed the
knob, retention fell below `floor(M/S)` (K3: 0 files from minute 7); K4 matched B3g row 6 (old files tracked and
deleted; amend A3 5b).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

Done 2026-11-25 22:15–22:30 UTC by re-opening the raw files (copies in `~/writeup-ext/out/o57/run1/`).

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Unit: `unit/ant-*.log` (5 × `BUILD SUCCESSFUL`, 0 failures), `U1END … mismatches=0` ×4 in `unit/u1/TEST-…log`, `U2BEGIN` lines show fresh directories. Cluster: `getfullquerylog.txt` M values (2147483648, 1099511627776, 1073741824, 2147483648, 2147483648), stress summaries 4,993–4,999 op/s, 0 errors; no `ABORT-DISK`. |
| 2. Readings | yes | Calibration `R` = `C` = 838,860,800 at 10.1 s and below `C` from 10.3 s, "Shrinking … 210704T.cq4 to 11011608" at 21:07:15 (`unit/u2_calibrate/TEST-…log`). K3's counter list and the two deletions at 21:47:00 (692,578,456 and 754,974,720 → 359,864,232) and the self-deletions to 21:52 (`K3/archiver.log`, 12 deletion lines, 13 releases). K4b ERROR at 22:09:00 (`K4b/archiver.log`). |
| 3. Matched row | yes | Unit row 1: U1 sequences equal `F·min(k, floor(M/F))`, U2 `C` sets {0}, {S}, {3·S} (`unit/readings.txt`). Cluster: the literal match of B3g row 1 was checked against B1 and rejected because K3's retention (mean 0.480 files) contradicts B1's plateau and B3f's one file (`K3/fql.csv`, column 4 minus 1); row 6 holds on `K4a/ls-after.txt` vs `K4b/ls-after.txt`. |
| 4. Excluded rows | yes | Each excluded row checked against `unit/readings.txt` and `cluster/readings.txt` (0 samples rolled > M; K3 < K1; K2 to 7.911 GiB; 0 samples above M + newest + metadata). The one Refuted row (B3g row 3) is ruled out by K3 0.675 vs K1 1.662 GiB mean apparent. |
| 5. Observed vs. inferred | yes | The two inferred statements (K4b deletion order; K1 at minute 13) are not load-bearing for either verdict. |
| 6. Deviations and gaps | yes | DV-1 (owner stop) and DV-2 (harness fix) recorded; no reading taken before the frozen hash was re-verified (21:04 UTC; first reading 21:06 UTC). |
| 7. Core question | yes | Unit: usage followed the knob exactly and was capped. Cluster: the bound held and followed the knob, but the claim's retention and earlier-files parts did not hold; the verdict says Not confirmed rather than Confirmed for that reason, consistent with the frozen rule "an unmatched reading is Not confirmed (no matching row)". |

### 5.2 Run 2?

**No** (decided 2026-11-25 22:30 UTC). The unit verdict rests on observed values only. The cluster verdict is already the cautious one (Not confirmed), and the readings that drive it are direct log lines and file listings. The K4 finding (row 6) refutes part of the trace (A3 5b) and so would justify a run 2 under the README; it is recommended, not done here: a run 2 must be a fresh session, and this session has no second node slot. A useful run 2 would repeat K4 with more than two old files, to see whether only the files Chronicle opens (first and last cycle) are tracked.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive.** Unit Confirmed — caps; cluster Not
confirmed, so the case is classed from its unit tier alone (rule of 2026-10-29). The cluster tier does not disagree on
the upper bound: rolled bytes never exceeded M.

**Claim tested (B1):** with `archive_command` empty, during the life of one BinLog the summed apparent size of the
rolled `*.cq4` files stays at or below `max_log_size` after each roll; the directory stays at or below `max_log_size`
plus one active file plus metadata; retained rolled bytes follow the knob, plateauing at about `floor(M/S)·S`; files
from an earlier BinLog instance are outside the cap.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 (U1 exact; U2 plateaus 0, S, 3·S = `floor(M/S)·S`) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Not confirmed (no matching row)** for K1–K3 (row 1's literal bound held, but K3's retention fell to 0 files from minute 7 through length drift); K4: **B3g row 6** (old files tracked and deleted; amend A3 5b) | undetermined (observed: caps — rolled ≤ M at every sample in K1, K3, K4a, K4b, K3 below K1, K2 to 7.9 GiB; the cap over-enforces) | run 1 + self-check | 2026-11-25 |

**Deciding numbers:** U1 `C_20` = 0 / 5,242,880 / 10,485,760 / 20,971,520 for M = F−1 / 5 MiB / 10.5 MiB / 100 MiB;
U2 S = 83,886,080, `C` = 0 / S / 3·S for M = S/2 / 1.5·S / 3.5·S, calibration 31·S; cluster max rolled K1 1.902 GiB
(M 2 GiB), K3 0.703 GiB (M 1 GiB), K2 final 7.911 GiB (M 1 TiB); retained rolled K1 2.000, K3 0.480 (1 then 0).

**Findings worth carrying forward**
- **Length drift over-enforces the cap on a real node (A3 5c).** Each `MINUTELY` file is counted at its release
  length (754,974,720) and subtracted at its shrunk length (≈ 692,58x,xxx): +62.4 MB of phantom bytes per deletion.
  At 1 GiB the phantom bytes reached 359,864,232 after five deletions, and from then every new file deleted itself at
  release: FQL kept no rolled file at all. At 2 GiB the same creep (to 2,097,904,352 at minute 12) was one minute from
  cutting retention to one file. Same mechanism as order 72 (CASSANDRA-16526 comment). It costs FQL/audit data, not
  disk.
- **Re-enable on the same directory: earlier files are tracked, not bypassed (A3 5b is wrong for the files Chronicle
  opens).** When the new queue opened, Chronicle released the existing first and last cycle files to the new
  archiver (and re-grew the older one from 692,580,788 to 754,974,720 bytes), so both were counted and deleted. Whether
  middle files of a longer residue are also tracked is untested (inferred: only the files the queue opens are).
- **Double release → failed delete and permanent phantom bytes.** The newest old file was released twice (at open and
  at the first roll), entered the FIFO twice, was deleted once, and the second attempt logged
  `ERROR … Failed to delete … store file size: 0`; its 486,539,264 B stay in the counter for the life of the BinLog
  (K4b retained 1.41 files on average instead of 2).
- **Log bug:** `DeletingArchiver.java:73-74` logs `file.getPath()` (the file just released), not `toDelete`.
- **No memory holder** of note for an OOM look: the archiver holds only a `File` FIFO and a `long`; the heap side of
  FQL is `max_queue_weight` (a different constraint).

**Feedback filed:** in `~/writeup-ext/out/o57/case-amended.md` (not committed, by instruction): dated stage-4 notes
under A3 5b and A3 5c (after the run, citing this file) and section D, "Stage-4 feedback". B2f–B2g and B3f–B3g are
unchanged (table hash `922092ef…` re-extracted after the notes: identical). File sha256 after the notes and section D: `932cd12069110be01b5766545d44bd8f7caab88175705fe4427e58cf3490fb65`; the frozen version (`b2ce696c…`) is kept as `case-amended-before-D-2026-11-25.md`. Nothing in the repository was changed.

**Left on `ms0640`:** `/mydata/jingsong-cass-s4/o57/` with `run1/` (2.0 MB: logs, CSVs, gzipped node logs), `harness/` (64 KB) and `attempt-interrupted/` (652 KB, attempt (c)'s small logs). Source copy, node data and FQL directory deleted; no process of this run left (checked 22:15 UTC); ports 7000/7199/9042/9091 free; `/mydata/s4/NODE-LOCK` and `/mydata/s4/DRIVER-jingsong-c57.pid` removed. The 2026-11-24 folder on `ms0625` was not touched.
