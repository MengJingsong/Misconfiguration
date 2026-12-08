# mapreduce.reduce.shuffle.merge.percent-closeInMemoryFile-mergeThreshold--autonomous — stage-4 results  <!-- file: results/mapreduce.reduce.shuffle.merge.percent-closeInMemoryFile-mergeThreshold--autonomous.md -->

> **Case:** `mapreduce.reduce.shuffle.merge.percent-closeInMemoryFile-mergeThreshold--autonomous` (Jingsong's queue, order 54; `MergeManagerImpl.java:330`, `if (commitMemory >= mergeThreshold)` in `closeInMemoryFile`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps only on some paths (bypass)** (row U1); cluster **Not confirmed** (row K9: the frozen P-rise band missed — the first P arms' peaks are set by a start-up backlog of 11–13 map outputs fetched in one burst; every other check passed)
>
> **Outcome class:** **undetermined** — the stage-3 estimate is `undetermined`, so no TP/FP/TN/FN class (strong or weak) compares it with an effect ([definition](../../../stage4-runtime-verification/README.md#outcome-class); A8). Independently of the estimate, the cluster tier did not settle (Not confirmed). See §8 for the owner call.
>
> **Reclassified 2026-12-07 (undetermined-estimate rule, Jingsong):** weak false negative. An `undetermined` stage-3 estimate counts as `negative` once stage 4 settles the effect (stage 4 is the truth; stage 3 did not flag the case). Unit tier Confirmed (caps only on some paths); cluster tier Not confirmed, so the class is weak (unit tier alone). If the owner accepts ruling (1) (steady-state paced peaks), the cluster agrees and the class becomes false negative. The verdicts and Effect fields above are unchanged.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4 and A7/A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o54/`: `run1/` holds the small logs copied off the node, `harness/` the instruments; the case file
(`mapreduce.reduce.shuffle.merge.percent-closeInMemoryFile-mergeThreshold--autonomous.md` in that folder) carries the dated
amendments A1–A9 and section D; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case-amended.FROZEN.md` the frozen version.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Stage-3 file outside the repository (repository HEAD `922e80851` at the run). As filed, sha256 `4868ca2d38591c5aecf4e03d79cae594188488ad91a8f73ea831f52ff12420f6` (`run1/case-as-filed.md`). **Frozen version (after A1–A8, 2026-12-03 12:16:59 MST = 14:16:59 EST, before any reading): sha256 `a9c70f5be28a5c1fd0d2e75e699f509c7b84554e6c9fe8cc29ce4df1d765c475`** (read-only copy `run1/case-amended.FROZEN.md`). A9 (runbook defect 1, B3f/B3g unchanged) gave `88f3c0e5060c2c5a19a285d215d62441af733b6c0f4a87235a60c01b6bf5c790` before the cluster tier restarted; section D was added after the run. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `8e2fc3f52cd4bddb4ed3acfc2e8fc4d07b1f0c7cf63e28a15cef766458c420c6`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `b2696a2f0fe0f067fdcc915e0cd347a83f44dee2f2783a2ff0be0b46ad656250` (unchanged by A9). |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestMergeThresholdProbe.java` (md5 `6fa2a10c`), `unit-run.sh` (`5c6cc362`), `cluster-run.sh` (`9dffaf0b` as frozen, `58c07ebe` after A9), `sampler.sh` (`3e2ba36c`), `driver.sh` (`fbd1554b`), `amend.py` (applies A1–A8), `analyze.py` (tabulates A6/A7 readings from the raw files; written before the first cluster reading, one parsing fix before use). Instrument checks before run 1: `unit-run.sh --compile-only` → `mvn -o -q test-compile` rc 0 (12:18 MST); known-answer check of the sampler's `jmap -histo:live` parsing on a JVM holding 10 × 1 MiB arrays → `[B` 10,516,888 B (≥ 10 × 1,048,592) (12:18 MST); all scripts `bash -n` clean; `cluster-run.sh` gates on ports free, four daemons up (`-Dproc_<name>`), safe mode left, one NM RUNNING. |
| **Tiers and values** | Unit: FAST and SLOW × p = 0.10 / 0.30 / 0.50 / 0.66 / 0.90 / 1.00 (L = 10,000,000, s = 100,000, 200 outputs), CONTROL (L = 5,000,000, p = 0.66), INVALID (p = 0.05). Cluster: terasort of 1,000,000,000 B (64 splits), one reducer `-Xmx384m -Xmn64m`; regime P (one map at a time, slowstart 0.05) and F (slowstart 1.0) × p = 0.30 / 0.50 / 0.66 / 0.90; control F 0.66 at `input.buffer.percent` 0.35 and 0.70; boundary F p = 0.20. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03); A9 added during run 1 (runbook defect 1) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: reduce heap held by in-memory map outputs (`usedMemory`, `byte[]` per output). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Unit 6 values, cluster 4 values, both incl. 0.66. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A6) | Unit measures the accounting operand only (named in B2d). Cluster as filed: "max heap after GC" under ParallelGC includes old-generation garbage; A6 adds live `[B` bytes from `jmap -histo:live` (class-histogram count of the buffers). |
| A. Core question | usage driven to the limit and past it | Partly → Met (A5) | As filed, a one-host shuffle fetches ≤ 20 outputs per `copyFromHost` and then waits for merges (`ShuffleSchedulerImpl.java:67,476`, `Fetcher.java:195-196`); with L ≈ 41 outputs regime F could not reach L. A5 resizes the heap so L ≈ 15 outputs. |
| A. Core question | positive control (only for a negative estimate) | n/a (estimate undetermined); present | `memoryLimit` control at both tiers; boundary/INVALID arms show the knob is read. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | "≈ T + a few s", "≈ 2.0 GB / T (±1)", "flat ≈ L" had no bounds; A3 gives exact unit values, A7 bands. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added verdict mapping, Effect wording and a catch-all row; outcome-class note for an `undetermined` estimate. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Trigger lines (`Starting inMemoryMerger's merge since commitMemory=…`) and WAIT lines are the direct evidence. |
| B. Logic | alternative explanations and their controls | Met | memtomem off (job conf), compression off, same input, one reducer. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A2, A5) | `rsync` + `-am install` into the shared `~/.m2`, `start-dfs.sh` (no SSH to localhost), probe latch semantics, `syslog.shuffle` replaced/defined. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A5, A6) | Arm order, line formats, sampler, 1,200 s job timeout. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc75` (`node3.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, 694 GB free, 122 GiB available RAM, no Java process, ports free; lock taken 12:11:08 MST. |
| D. Runnable | workload arithmetic reaches the limit | Partly → Met (A5) | As filed, 8 runs with ≈ 120 serial maps in regime P exceed the 3 h cap, and the old generation (2/3 of the heap) is smaller than L + s; A5: 1 GB, `-Xmx384m -Xmn64m`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean): `MergeManagerImpl.java:165-177, 181-206, 214-219, 258-317, 321-345, 498-506`; `MergeThread.java:57-110`; `Fetcher.java:189-196, 536-550`; `ShuffleSchedulerImpl.java:67, 470-480`; `Shuffle.java:82-87`; `mapred-default.xml:503-511`; `TestMergeManager.java:51-205`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, offline module test, no `install` | A1 | Never install into the shared `~/.m2`. |
| 2 | Probe construction order, arm order, SLOW latch semantics, line formats | A2 | `createInMemoryMerger()` runs inside the super constructor; group C. |
| 3 | Exact unit values (float rounding of T checked) | A3 | Decidable before any reading. |
| 4 | Unit verdict mapping and Effect | A4 | Every outcome needs a row. |
| 5 | `--daemon` bring-up, resized heap/data, `-Xmn`, arm order, `syslog.shuffle` | A5 | Regime F unreachable as filed; time cap; no SSH to localhost. |
| 6 | Live `[B` bytes as the heap observable | A6 | After-GC heap under ParallelGC is not the live set. |
| 7 | Exact cluster bands | A7 | "≈" not decidable. |
| 8 | Cluster verdict mapping, outcome class for an `undetermined` estimate | A8 | Every outcome needs a row. |
| 9 | Regime P should start the reducer before any map output exists (`slowstart` 0.0, or the reducer warm before maps run): with slowstart 0.05 the reduce JVM starts ≈ 70 s after the first map, by which time 11–13 outputs wait and are fetched in one burst | **Not applied (missed at the audit; seen only in the readings)** | See §4.2 and §8: the P-rise band failed on exactly this. |
| 10 | B1 could name the start-up backlog and the 20-output burst limit of a one-host shuffle as part of the "which regime" question | Left for stage 3 | Scope wording. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon and task log lines UTC; sampler lines epoch ms) |
| Node | `pc75` = `node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514`; reduce JVM flags `-XX:MaxHeapSize=402653184 -XX:MaxNewSize=67108864` (`gc.log`), ParallelGC |
| Build tool | Maven 3.6.3, offline module test (unit); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `922e80851` → `$R/src` (deleted after the run) |
| Case-file commit / harness | stage-3 file outside the repository + A1–A9 (frozen sha256 `a9c70f5b…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc75:/mydata/jingsong-s4/mapreduce.reduce.shuffle.merge.percent-closeInMemoryFile-mergeThreshold-run1/logs/` (23 MB with `conf/`, `harness/`; bulk deleted) |

## 3. Runbook defects

| # | Step | Problem | Fix | Restart |
|---|---|---|---|---|
| 1 | B3e step 3, regime P (first cluster run, 12:20–12:29 MST, `run1/cluster-aborted1/`) | With `mapreduce.job.running.map.limit=1` the AM keeps map requests pending and, after `mapreduce.job.reducer.unconditional-preempt.delay.sec` (300 s), preempted the running reducer "due to lack of space for maps" although the node had room (`RMContainerAllocator.java:222-224, 558-564, 587-594`); arm P-0.30 killed its reducer 15 times, and the attempt that finished started after the last map (full-speed shuffle, not regime P). | A9 (12:31 MST): `-Dmapreduce.job.reducer.unconditional-preempt.delay.sec=-1` on every terasort run; B3f/B3g unchanged. | Cluster tier stopped (teardown 12:29:34 MST, 0 Java processes left) and restarted from its first arm at 12:29:59 MST. Unit tier unaffected. |

The aborted run's first reducer attempt (49 outputs before it was killed) showed a peak of 191,931,502 B for P-0.30; that reading
was seen before the restart. Nothing in §9a was changed after it; A9 touches the job options only.

## 4. Run 1

**Scope:** unit tier (one surefire JVM) and cluster tier (11 jobs). Detached runs: `driver.sh` (PID 1088584, unit + first cluster
try) and, after A9, `cluster-run.sh` (PID 1129897), each recorded in `/mydata/s4/DRIVER-jingsong-h54.pid`; both ended by themselves
or by my stop (§3). **Command logs:** `run1/unit/`, `run1/cluster/cluster-run.log`, `run1/cluster/<arm>.client.log`. Times: unit
12:19:12–12:19:22 MST; cluster (restart) 12:29:59–13:10:45 MST (teragen 12:19:39–12:20:11 in the first try, reused); teardown
13:10:33–13:10:45.

### 4.1 Readings — unit tier

`run1/unit/probe-lines.txt` (surefire 1 test, 0 failures). Columns: L, T, M, merges, min/max batch, peakUsed, waits, commits.

| Arm | p | T | merges | batch (min = max) | peakUsed | waits | vs A3 |
|---|---|---|---|---|---|---|---|
| FAST | 0.10 / 0.30 / 0.50 / 0.66 / 0.90 / 1.00 | 1,000,000 / 3,000,000 / 5,000,000 / 6,600,000 / 9,000,000 / 10,000,000 | 20 / 6 / 4 / 3 / 2 / 2 | = T in every arm | = T in every arm (strictly increasing) | 0 | all exact |
| SLOW | same | same | 20 / 6 / 4 / 3 / 2 / 2 | = T in every arm | **10,100,000** in all six | 1 each | all exact |
| CONTROL | 0.66 (L = 5,000,000) | 3,300,000 | 6 | 3,300,000 | **5,100,000** | 1 | exact |
| INVALID | 0.05 | 500,000 = M | — | — | — | — | threw `RuntimeException: Invalid configuration: maxSingleShuffleLimit should be less than mergeThreshold` |

200 commits and 0 reported exceptions in every arm; M = 500,000 (250,000 in CONTROL).

### 4.2 Readings — cluster tier

`run1/readings.txt` (from `harness/analyze.py` over `run1/cluster/`), every number re-read in §5. One reduce attempt per job except the
boundary arm. L = 266,443,152 B and M = 66,610,788 B in every arm at 0.70 (control 0.35: L = 133,221,576, M = 33,305,394);
s_max = 17,448,394 B; 64 outputs, B = 1,040,000,128 B in every successful arm; no output went to disk ("Shuffling to disk" 0);
no memory-to-memory merge (no "Memory-to-Memory" line; key absent from the job conf, default false); map-output compression false.

| Arm | T | N_m (band) | C at triggers (min–max) | U_max | U_max − T (in s) | WAITs | H_base | H_peak (live `[B`) | samples (pre-final-merge) |
|---|---|---|---|---|---|---|---|---|---|
| P-0.30 | 79,932,952 | 12 [10, 13] | 80,342,514–87,241,658 | **191,931,502** | 6.42 | 0 | 1,957,832 | 192,320,400 | 222 |
| P-0.50 | 133,221,576 | 7 [6, 7] | 139,586,528–139,586,632 | **191,931,502** | 3.36 | 0 | 1,828,848 | 139,973,560 | 222 |
| P-0.66 | 175,852,480 | 5 [5, 5] | 191,931,398–191,931,606 | 191,931,606 | 0.92 | 0 | 1,017,672 | 192,399,760 | 222 |
| P-0.90 | 239,798,832 | 4 [4, 4] | 244,276,476 | 244,276,476 | 0.26 | 0 | 1,165,624 | 244,763,504 | 222 |
| F-0.30 | 79,932,952 | 11 [10, 13] | 85,516,820–95,103,436 | 279,173,056 | 11.42 | 15 | 1,623,184 | 279,633,640 | 8 |
| F-0.50 | 133,221,576 | 7 [6, 7] | 136,136,956–147,448,306 | 283,585,054 | 8.62 | 20 | 922,384 | 279,615,488 | 8 |
| F-0.66 | 175,852,480 | 5 [5, 5] | 180,620,464–191,931,606 | 283,585,574 | 6.17 | 25 | 1,491,520 | 284,053,408 | 8 |
| F-0.90 | 239,798,832 | 4 [4, 4] | 244,276,580–256,550,668 | 279,173,160 | 2.26 | 20 | 1,786,344 | 279,744,784 | 9 |
| C-0.35 | 87,926,240 | 10 [9, 11] | 95,103,332–104,690,156 | 147,448,410 | 3.41 | 50 | 952,304 | 147,912,272 | 8 |
| C-0.70 | 175,852,480 | 5 [5, 5] | 182,345,094–191,931,606 | 283,585,574 | 6.17 | 20 | 11,621,336 | 279,653,040 | 8 |

**Boundary B-0.20:** job FAILED; 4 reduce attempts launched, 4 failed, each with `RuntimeException: Invalid configuration:
maxSingleShuffleLimit should be less than mergeThreshold maxSingleShuffleLimit: 66610788mergeThreshold: 53288632`
(`B-0.20/container_*/syslog`, `B-0.20.client.log`).

**Recorded, not predicted (regime P time course):** the reduce JVM started ≈ 70 s after the first map (`P-0.30/container_*_000013/syslog`
19:32:09 UTC; maps finish every ≈ 6.0 s), so 11–13 outputs were already waiting and were fetched within one second (P-0.30
19:32:11.398–11.832 UTC: 11 commits, usedMemory 17.4 → 191.9 MB, two triggers). After that burst every arm settled to one output per
≈ 6.0 s and the steady-state peak (from 5 s after the first commit on) was exactly the batch at the trigger: **87,241,658 /
139,586,632 / 191,931,606 / 244,276,476 B** for p = 0.30 / 0.50 / 0.66 / 0.90, i.e. ceil(T/s)·s; the live `[B` maxima over the
same period were 87,647,424 / 139,973,560 / 192,304,488 / 244,763,504 B. In-memory merged files equal their batches within
≤ 212 B (`run1/readings.txt`, "merged files").

### 4.3 Conclusion (fixed format)

- **Validity.** Unit: valid (all 14 arms ran, 0 exceptions). Cluster: valid after A9 (every job of the restarted tier ran with
  one reduce attempt; control and boundary behave as predicted; no other process on the node).
- **Unit — matched row U1 (Confirmed).** Every A3 value holds exactly: FAST batches and peaks = ceil(T/s)·s, strictly increasing;
  SLOW peaks = 10,100,000 = L + s for all six p; CONTROL 5,100,000; INVALID throws. **Effect: caps only on some paths (bypass).**
  Excluded: U2 (SLOW peaks identical), U3 (FAST peaks increase), U4 (every batch in [T, T + s)), U5 (no peak > L + M = 10,500,000),
  U6 (control and INVALID hold).
- **Cluster — matched row K9 (Not confirmed).** Preconditions hold: (i) every trigger C ∈ [T, T + s_max) and every N_m inside its
  band in all ten runs; U_max ≤ L + M everywhere; control holds (ΔU = 136,137,164 B and ΔH = 131,740,768 B ≥ 0.25 L =
  66,610,788 B; L halves exactly); boundary fails as required. **F-flat holds:** all four F arms saturated (U_max 279.2–283.6 MB
  against L = 266.4 MB, within L + s_max; 15–25 WAITs) with H_peak spread 4,437,920 B ≤ s_max + 16 MiB. **P-rise fails:**
  U_max(P) = 191.9 / 191.9 / 191.9 / 244.3 MB is not strictly increasing, and P-0.30 exceeds its upper bound T + 4·s_max
  (191.9 > 149.7 MB; P-0.50 191.9 ≤ 203.0 MB is inside its band). The heap part of P-rise holds (ΔH/ΔU = 1.002). P-flat also fails (no P arm saturated). So neither K2, K3 nor K4
  matches; K7 needs the `usedMemory` conditions of K2/K3, which fail. **Effect at the cluster tier: undetermined.**
- **Observed vs inferred.** Observed: every number above (log lines, histogram samples). Inferred: that the P-rise miss is caused by
  the start-up backlog (supported by the time course in §4.2: the burst ends within 1 s of the first commit, and the steady-state peaks
  are exactly the trigger batches); that a reducer started before the first map finished would have met P-rise (not run).
- **Deviations and gaps.** U_max comes from logged commit/trigger lines, not from `reserve`, so it is a lower bound on the true peak
  by at most the reservations in flight after the last logged commit (A6). The 1 s-spaced histogram samples missed the P-0.50
  start-up burst (H_peak 140.0 MB against U_max 191.9 MB); F-0.50 and C-0.70 (8 samples each) missed theirs by 3.97 and 3.93 MB; in the other seven arms
  H_peak is 0.39–0.57 MB above U_max (the framework's own `byte[]`). The forced full GCs of `jmap -histo:live` pause fetch and merge threads alike. L came out at
  266.4 MB, not the ≈ 276 MB A5 estimated (ParallelGC's `maxMemory()`); every band uses the logged L.

## 5. Self-check

### 5.1 Parts

| Part | Holds? | Note |
|---|---|---|
| 1. Unit lines say what §4.1 says | holds | Re-read `run1/unit/probe-lines.txt` PROBE/INVALID lines: FAST peaks = T, SLOW peaks 10100000, CONTROL 5100000, waits 0/1, merges 20/6/4/3/2/2, INVALID threw. |
| 2. Cluster L, T, M, WAITs, U_max re-read from raw `syslog.shuffle` | holds | `grep` of the `MergerManager:` line, `returned status WAIT` and the max of `usedMemory ->` / `Current usedMemory=` for F-0.30 (279,173,056; 15), F-0.90 (279,173,160; 20), C-0.35 (L 133,221,576; 147,448,410; 50), C-0.70 (283,585,574; 20) match the table. |
| 3. P-0.30 sequence (the reading that decides K9) | holds | `P-0.30/container_*_000013/syslog.shuffle` 19:32:11.398–11.832: 11 commits, triggers at 87,241,658 and 87,241,450, usedMemory 191,931,502; later commits every ≈ 6 s with peaks 87,241,658. |
| 4. Boundary | holds | 4 attempts, each `Invalid configuration … mergeThreshold: 53288632` in `B-0.20/container_*/syslog`; client log `Failed reduce tasks=4`. |
| 5. Inferred statements (backlog cause) | holds as inference | Supported by the AM log (reducer requested after 4 maps, JVM up at 19:32:09) and the steady-state peaks; labelled inferred, not used for the verdict. |
| 6. Logic: readings → row | holds | The frozen A8 rows require P-rise for K2/K3; P-rise is false on two of its conditions, P-flat is false, so the catch-all K9 is the only matching row. Reading the steady state instead would be tuning the band to data (README "Predictions are not tuned to data"). |
| 7. Answers the core question | holds | Unit: merge.percent bounds held memory only while merging keeps pace; with fetch ahead, held memory = L + s for every p. Cluster: the loaded half is shown directly (F, all p); the paced half is not established under the frozen band. |

### 5.2 Run 2

Not run: the unit verdict rests on exact integers; the cluster verdict is a frozen-band miss whose cause is visible in run 1's raw
files, so a repeat would only reproduce it.

## 6–7. Run 2 and comparison

Not applicable.

## 8. Verdict and feedback

- **Claim tested (B1):** (i) the in-memory merge starts when, and only when, `commitMemory` reaches `mergeThreshold`, at a value in
  [T, T + one output); (ii) peak held shuffle memory rises with `merge.percent` while merging keeps pace, but is bounded by
  `memoryLimit + maxSingleShuffleLimit` and independent of `merge.percent` when fetching outruns merging.
- **Unit:** **Confirmed** (U1). Effect on the constraint: **caps only on some paths (bypass)**.
- **Cluster:** **Not confirmed** (K9). Effect on the constraint: **undetermined**. Claim (i) held in all ten runs; the loaded half of
  (ii) held (all four F arms saturated at L + < s with WAITs, live heap flat within 4.4 MB); the paced half missed its frozen band
  because 11–13 outputs fetched in a start-up burst set the peak of P-0.30/0.50/0.66.
- **Outcome class:** **undetermined** — the estimate is `undetermined`, which no TP/FP/TN/FN class (or weak class) compares;
  separately, the cluster tier did not settle.
- **Owner call.** (1) If the steady-state P peaks (§4.2: exactly ceil(T/s)·s, live heap within 0.5 MB) are accepted as the regime-P
  reading, the cluster tier matches K2 (Confirmed — caps only on some paths (bypass)), agreeing with the unit tier. (2) Which class
  an `undetermined` estimate takes once stage 4 settles the effect is not defined in the README; with the effect `caps only on some
  paths (bypass)` (which counts as `caps`), an estimate read as `positive` would be a true positive and one read as `negative` a false
  negative. Left as filed: undetermined.
- **Findings beyond the verdict (upstream / doc candidates; check JIRA first):** (a) `mapreduce.job.running.map.limit` combined
  with the default `mapreduce.job.reducer.unconditional-preempt.delay.sec` (300 s) makes the AM preempt a running reducer
  repeatedly while the node has room (15 kills in one job, §3); (b) on a one-node cluster, held shuffle memory reached
  `memoryLimit` + < one output at every `merge.percent` from 0.30 to 0.90 once all map outputs were ready (regime F), so the
  documented "usage threshold at which an in-memory merge will be initiated" does not bound reduce heap in a loaded shuffle;
  (c) with slowstart > 0 the first fetch is a full-speed burst of every output finished during reducer start-up.
- **Case file:** dated amendments A1–A9 and section D (2026-12-03) in `~/writeup-hadoop/out/o54/<case file>`.
