# mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize--autonomous — stage-4 results  <!-- file: results/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize--autonomous.md -->

> **Case:** `mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize--autonomous` (Jingsong's Hadoop queue, order 53; `SplitMetaInfoReader.java:52`, `if (maxMetaInfoSize > 0 && fStatus.getLen() > maxMetaInfoSize)` in `SplitMetaInfoReader.readSplitMetaInfo`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps only on some paths (bypass)** (row UV3: U1–U6 all hold; the header-count bypass allocates 200 MB from a 14-byte file). Cluster **Not confirmed — undetermined**: the frozen row is **K2 (Refuted — does not cap)**, and the self-check downgrades it (§5, part 7). K2 fits only through C1's heap item. P − H0 = 78.8 MB > 20 MB compares the largest of 46 samples with a single reading. The N = 100 baseline's own largest sample is 101.6 MB, and the AM held 0 split and 0 task objects throughout. Every other frozen item (C1's outcome and object counts, C2–C5) holds.
>
> **Outcome class:** **weak true positive** — stage-3 estimate `positive`; unit Confirmed with effect `caps only on some paths (bypass)` (counted as `caps`), cluster Not confirmed, so the class comes from the unit tier alone ([definition](../../../../stage4-runtime-verification/README.md#outcome-class), weak classes rule of 2026-10-29). Owner call in §8: read with a like-for-like peak, the cluster row is **K5 (Confirmed — caps, strongest)** and the class **true positive**. If the downgrade is overruled and the literal K2 is kept, the class stays weak true positive, marked `(cluster disagrees)`.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4 and A7/A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o53/`: `run1/` holds the evaluations and the logs copied off the node (`run1/logs/`, 3.6 MB; the four AM syslogs
over 2 MB were cut to `syslog.excerpt` before copying), `harness/` the instruments, and the case file
`mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize--autonomous.md` (same folder) carries the dated amendments A1–A8 and section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Not in the repository (repository HEAD `0cc4300da`); the file stage 3 wrote had sha256 `ac98ca8fdf7ae1ede99f5ace84e463abd8aa13dec5a69753d0482aa6cecef456` (copy `run1/case-as-filed.md`). **Frozen version (after amendments A1–A8, 2026-12-03 11:57:25 MST = 13:57:25 EST, before any reading): sha256 `4824d6c31522f4d114440fae47ff20ab59b450ba0acb18b3161b3a5dea5dcda6`** (read-only copy `run1/case-amended.FROZEN.md`). Section D was added after the run. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `546229f81d3b8dd402f40cbda5a23f3568bf15ee512d24dc35fbc0b164f39049`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `088119eb1e99ea5e59307314ca5d23cc64b7cc2a377d80b1e0e7f028caa2aca0`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestSplitMetaInfoMaxSize.java` (B2c/B2d + A2, md5 `7dd74af9`), `unit-run.sh` (B2e + A1, `78a7aa26`), `cluster-run.sh` (B3a–B3e + A5/A6, `de8bc492`, after the one-word fix in §3), `unit-eval.py` (`cbb6a6d7`), `cluster-eval.py` (`7debb8b5`). After run 1, for the self-check only: `supp-run.sh` (`1ad152eb`). Instrument checks before run 1: `unit-run.sh --compile-only` 11:58:09 MST `BUILD SUCCESS` (`git status` in the copy shows only the new test file); `bash -n` on the scripts. Known-answer checks inside run 1: the logged surefire JVM (`maxHeap=2024275968`, PS GCs, `1.8.0_514`); the `retainedHisto` of every accepted unit case = 76 × N + 16 (the object layout); the `job.xml` value of `mapreduce.job.split.metainfo.maxsize` in every cluster job. |
| **Tiers and values** | Unit: N ∈ {10,000, 100,000, 200,000}, L ∈ {len − 1, len, len + 1, 10,000,000, 0, −1, len/2}, three repeats each in one JVM (−Xmx2048m, ParallelGC); bypass file of 14 B at L = 10,000,000. Cluster: pseudo-distributed on `pc72`, `sleep` job `-r 0 -mt 1 -rt 1`, AM `-Xmx2048m` (container 3072 MB): B0 N = 100 L default; N = 200,000 at L = 1,000,000 / 10,000,000 / −1; L = −1 at N = 50,000 / 100,000; protection N = 2,000,000 with AM `-Xmx512m` at L default and −1; `mapreduce.am.max-attempts=1`. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a byte size) | Met | A2/B1: AM heap held by `TaskSplitMetaInfo[]` and `MapTaskImpl`; the operand is the meta file's byte length. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Unit seven values incl. 10,000,000 (default), 0, −1; cluster 1,000,000 / 10,000,000 / −1. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A6) | B2d's used-heap delta carries offsets of several MB (order-51 lesson); A2 adds a `jmap -histo:live` class-byte delta. B3d's "peak heap after GC" and `jstat` left the reading time open; A6 defines it as the class-histogram `Total` at a fixed point. |
| A. Core question | usage driven to the limit and past it | Met | Unit L = len ± 1; cluster 1.2 MB file against 1 MB, 13.65 MB against 10 MB. |
| A. Core question | positive control (negative estimate) | n/a (estimate `positive`) | The L = −1 scaling series is the control that the workload moves AM heap (B3e step 4). |
| B. Logic | each step says what it establishes | Met | B2g, B3g, B2h, B3h. |
| B. Logic | prediction in numbers or a clear relation | Partly → Met (A3, A7) | "≈ H0 ± 20 MB", "≥ 40 MB", "1.6–2.4" kept; "linear", "exactly", "OOM or minutes" made decidable. Unit floor corrected from 100 to 76 B per split (temporary `SplitMetaInfo` can be scalar-replaced by C2; reason independent of any reading). |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Verdict and effect per row, row order, catch-alls. |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met | Disallow: `IOException "Split metadata size exceeded <L>"` (unit), `Job init failed` diagnostic and AM syslog (cluster). |
| B. Logic | alternative explanations and their controls | Met | B3h: `job.xml` value per job, max-attempts 1, N = 100 baseline, kill after reading. |
| C. Specific | a human can follow it | Met | Estimate, B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` writes the shared `~/.m2`; surefire ignores `-DargLine`; `start-dfs.sh`/`start-yarn.sh` need SSH to localhost. |
| C. Specific | values, workload, commands, observables, stop conditions exact | Partly → Met (A2, A5, A6) | Warm-up (Configuration loading would count in allocBytes); per-job timeouts; reading point and kill condition. |
| D. Runnable | harness and prerequisites | Met | `pc72` = `node2.jason92-326665`: distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, 706 GB free on `/mydata`, 123 GiB available RAM, no Java process, none of the Hadoop ports listening; lock taken 11:52 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 200 MB in a 2 GB heap; cluster AM 3 GB + 5 × 1 GB maps ≤ 8 GB NM; split file 96 MB at N = 2 M. |
| D. Runnable | load-bearing citations spot-checked | Met | `systems/hadoop/source` (`git status` clean): `SplitMetaInfoReader.java:46-80` (check at **`:52`**, `numSplits` unchecked at `:67-69`), `JobSplit.java:49-52,103-111,140-153`, `MRJobConfig.java:125-126`, `mapred-default.xml:176-184`, `JobImpl.java:1476-1477,1515-1527,1568-1617`, `MRAppMaster.java:586-595,1255-1300,1673`, `SleepJob.java:61-66`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, `mvn -o test` in the module, surefire argLine property | A1 (2026-12-03) | Never install into the shared `~/.m2`; surefire ignores `-DargLine`. |
| 2 | Warm-up; class-histogram retained bytes; three repeats with medians; one CSV line format | A2 | Allocation of the first `Configuration` load; used-heap delta noise. |
| 3 | Decidable unit items U1–U6; 76 B floor | A3 | "≈", "linear" not decidable; escape analysis. |
| 4 | Unit rows with order | A4 | Every outcome needs a row. |
| 5 | Distribution copy, `--daemon`, `ulimit -n`, timeouts | A5 | No SSH to localhost on the nodes. |
| 6 | Heap reading = histogram `Total` at a defined point; P, R(N), H0; staging stat and `job.xml` check | A6 | `jstat`/"peak after GC" undefined in time. |
| 7 | Cluster items C1–C5 | A7 | Decidable predictions. |
| 8 | Cluster rows with order | A8 | Every outcome needs a row. |
| 9 | Compare a rejected job's peak with the baseline's peak over the same window, not with a single reading (H0) | Left for stage 3 / owner (found in the run, §5, §8) | Changes A6/A7 after a reading. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon and AM log lines UTC) |
| Node | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); `jps`/`jcmd`/`jmap` from the same JDK |
| Build tool | Maven 3.6.3, offline (unit tier, artifacts from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24, copied to the run folder (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` (repository `0cc4300da`) → `$R/src` |
| Case-file commit / harness | not committed (frozen sha256 `4824d6c3…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB, 2 % used) |
| Run folder | `pc72:/mydata/jingsong-s4/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize-run1/` (3.8 MB left: `logs/`, `harness/`, `conf/`; same logs as `run1/logs/`) |

## 3. Runbook defects

None in the case file (A1–A8 were made at the audit). **One harness defect, before any cluster reading:** the first cluster
bring-up (12:01:13–12:04:21 MST, `run1/logs/cluster-driver-attempt0.log`) waited for `yarn node -list | grep -q ' RUNNING '`, but
the command separates columns with tabs, so the NM was never seen as registered; the script stopped at its 120 s bound with
`FATAL: NM not registered` and tore down (no job submitted). Fix: `grep -qw RUNNING`. The cluster tier restarted from the beginning
(fresh format) at 12:04:36 MST.

## 4. Run 1

**Scope:** both tiers, all arms. Detached drivers (PID in `/mydata/s4/DRIVER-jingsong-h53.pid`; each exited by itself).
**Command logs:** `run1/logs/unit-driver.log`, `run1/logs/unit/mvn-test.log`, `run1/logs/cluster-driver.log`, `run1/logs/cluster/*-client.log`.
Times: unit 11:58:30–11:59:32 MST; cluster 12:04:36–12:23:29 MST (B0 12:05:01, A1M 12:05:25, A10M 12:06:15, AN1 12:07:01, S50 12:07:50,
S100 12:08:15, PD 12:08:44, PN1 12:09:36–12:23:15).

### 4.1 Readings

**Unit tier** — `Tests run: 2, Failures: 0, Errors: 0`; JVM `maxHeap=2024275968`, `PS Scavenge, PS MarkSweep` (`run1/logs/unit/lines.txt`,
evaluation `run1/unit-eval.txt`). Medians of three repeats; every repeat gave the same exception class and `infos`.

| N | len (B) | L | Outcome | infos | allocBytes | alloc / N | retainedHisto | dTSMI |
|---|---|---|---|---|---|---|---|---|
| 10,000 | 59,069 | len − 1, len/2 | `IOException: Split metadata size exceeded <L>. Aborting job job_o53_0001` | – | 23,112 | 2.3 | 0 | 0 |
| 10,000 | 59,069 | len, len + 1, 10⁷, 0, −1 | accepted | 10,000 | 1,164,360–1,165,040 | 116.5 | 760,016 | 10,000 |
| 100,000 | 599,070 | len − 1, len/2 | IOException (as above) | – | 23,176 | 0.2 | 0 | 0 |
| 100,000 | 599,070 | len, len + 1, 10⁷, 0, −1 | accepted | 100,000 | 10,884,184–10,885,176 | 108.8 | 7,600,016 | 100,000 |
| 200,000 | 1,199,070 | len − 1, len/2 | IOException (as above) | – | 23,176 | 0.1 | 0 | 0 |
| 200,000 | 1,199,070 | len, len + 1, 10⁷, 0, −1 | accepted | 200,000 | 21,684,176–21,684,896 | 108.4 | 15,200,016 | 200,000 |
| bypass | 14 | 10⁷ | `java.io.EOFException` (3 of 3) | – | 200,075,768 (median; 200,084,928 / 200,075,768 / 200,075,768) | – | – | – |

U5 at L = −1: allocBytes ratios 100k/10k = 9.35, 200k/100k = 1.99; retainedHisto ratios 10.00, 2.00. `retainedHisto` = 76 × N + 16
exactly in every accepted case (the 16 B is the `TaskSplitMetaInfo[]` header). The `MemoryMXBean` delta (recorded, not used) ranged from
−7.6 MB to +22.0 MB.

**Cluster tier** — sampler lines `run1/logs/cluster/<arm>-am.log` (`# epoch sample TSMI MTI MTAI TOTAL`; raw histogram lines
`<arm>-histo-raw.txt`), outcome `<arm>-appstatus.txt`, staging values `<arm>-staging.txt`, AM syslog
`<arm>-nmlogs/<app>/container_*_000001/syslog` (or `syslog.excerpt`), evaluation `run1/cluster-eval.txt`.

| Arm | N / L / AM heap | meta len (B) | `job.xml` L | Final state | AM syslog | Samples | TSMI / MTI / MTAI at R (max for rejected) | R or P (B) |
|---|---|---|---|---|---|---|---|---|
| B0 | 100 / default / 2 GB | 501 | 10000000 | KILLED (after R) | `Number of splits = 100` | 26 | 101 / 100 / 100 | **H0 = R = 17,187,280** (largest sample 101,624,928) |
| A1M | 200,000 / 1,000,000 / 2 GB | 1,198,638 | 1000000 | **FAILED** — `Job init failed : … IOException: Split metadata size exceeded 1000000. Aborting job job_…_0002` | no `Number of splits`; 4 × `Split metadata size exceeded 1000000` | 46 | max 0 / 0 / 0 | **P = 96,026,672** (sample 19; settles at 14,973,296) |
| A10M | 200,000 / 10,000,000 / 2 GB | 1,198,638 | 10000000 | KILLED (after R) | `Number of splits = 200000` | 51 | 200,001 / 200,000 / 200,000 | R = 408,329,784 |
| AN1 | 200,000 / −1 / 2 GB | 1,198,638 | -1 | KILLED (after R) | `Number of splits = 200000` | 55 | 200,001 / 200,000 / 200,000 | R = 405,148,808 |
| S50 | 50,000 / −1 / 2 GB | 298,637 | -1 | KILLED (after R) | `Number of splits = 50000` | 32 | 50,001 / 50,000 / 50,000 | R = 112,099,952 |
| S100 | 100,000 / −1 / 2 GB | 598,638 | -1 | KILLED (after R) | `Number of splits = 100000` | 39 | 100,001 / 100,000 / 100,000 | R = 209,587,520 |
| PD | 2,000,000 / default / 512 MB | 13,649,112 | 10000000 | **FAILED** — `Job init failed : … Split metadata size exceeded 10000000` | no `Number of splits`; 4 × `… exceeded 10000000`; 0 × OOM | 47 | max 0 / 0 / 0 | P = 77,140,376 (sample 9) |
| PN1 | 2,000,000 / −1 / 512 MB | 13,649,112 | -1 | **FAILED** — AM container `exitCode: 1` | no `Number of splits`; `Error starting MRAppMaster` / `java.lang.OutOfMemoryError: Java heap space` / `Exiting with status 1` (19:23:05 UTC) | 213 | max 2,000,001 / 419,827 / 0 | P = 446,693,072; old gen 349.6 of 349.7 MB, 489 full GCs (`PN1-gc-tail.txt`) |

Derived: R − H0 = 94,912,672 (50k), 192,400,240 (100k), 387,961,528 (200k, AN1), 391,142,504 (200k, A10M) — about 1.90–1.96 KB of AM heap
per map; (R(200k) − H0)/(R(100k) − H0) = 2.016. A1M: P − H0 = 78,839,392. PD: P − H0 = 59,953,096. Every R sample met MTI = N and
MTAI = N (none flagged); no arm hit its timeout. Client exit codes: 1 for the killed jobs, 255 for A1M and PD, 1 for PN1.

All arms show short live-heap spikes during AM start-up, whatever N is: B0 60.8 MB (sample 6) and 101.6 MB (sample 15), A1M 96.0 MB (sample 19), PD 66.6 MB
and 77.1 MB (samples 5, 9); neighbouring samples are 7–11 MB.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid (UV0 does not fit): both tests ran, all 63 `CASE` and 3 `BYPASS` lines present, JVM heap 2,024,275,968 B
   [observed: `run1/logs/unit/lines.txt`, `mvn-test.log`].
2. **Readings** — the reader throws exactly when len > L > 0, allocating 23 KB then (the file is never opened); accepted reads hold
   exactly 76 B per split and allocate 108–117 B per split, linear in N; the 14-byte file with a header count of 50,000,000 passes the
   check and allocates 200 MB before `EOFException`.
3. **Matched row** — **UV3**: U1–U5 hold, `L = len` is accepted (strict `>`), `L = 0` is accepted; U6 holds, so the effect is
   `caps only on some paths (bypass)` [observed, `run1/unit-eval.txt`].
4. **Excluded rows** — UV0 (item 1). UV1: every `len − 1` and `len/2` call threw; rejected allocation 23 KB < 1 MiB. UV2: ratios 9.35
   and 1.99. UV4: `L = len` did not throw. UV5: no numeric item failed, `L = 0` did not throw.
5. **Observed vs. inferred** — observed throughout. That the 32 B temporary `SplitMetaInfo` was *not* scalar-replaced (alloc ≈ 108 B
   per split ≥ 76 + 32) is observed, so A3's lower floor was not needed.
6. **Deviations and gaps** — none from the frozen runbook.
7. **Core question** — the key gates the reader's heap exactly: rejected reads hold nothing, accepted reads hold 76 B per split, and
   the file length tracks the count (≈ 6 B per split). The cap is bypassed by a false header count.

**Conclusion (unit):** UV3 — **Confirmed — caps only on some paths (bypass)**.

**Cluster tier**

1. **Validity** — valid (K0 does not fit): four daemons up (`run1/logs/cluster/jps-start.txt`), R(100) taken, each job's `job.xml`
   carried the intended L (`<arm>-staging.txt`).
2. **Readings** — with L below the file length (A1M, PD) the AM failed at init with the disallow message, never logged
   `Number of splits`, and never held a `TaskSplitMetaInfo` or `MapTaskImpl` (46 and 47 samples, all 0). With L above it or off,
   the AM held N + 1 split objects and N tasks and about 1.94 KB per map (388 MB at 200k), linear in N. In 512 MB, 2 M maps
   at the default limit failed cleanly in about 15 s. With the limit off, they read all 2,000,001 split objects, stalled in GC at
   419,827 tasks, and died with `OutOfMemoryError` after 13 min.
3. **Matched row (frozen order)** — **K2** (*init fails at L = 1,000,000 but P − H0 > 20,971,520 B* → Refuted — does not cap):
   P − H0 = 78,839,392 B [observed: `A1M-am.log` sample 19, `B0-am.log` R line].
4. **Excluded rows** — K0 (item 1). K1: A1M has no `Number of splits` line and MTI = 0 in every sample. K3–K7 are not reached in the
   frozen order. For the record: C2 (TSMI 200,001, MTI 200,000, R − H0 ≥ 388 MB in both arms), C3 (94.9 < 192.4 MB; ratio
   2.016), C4 (PD FAILED with the message, 0 OOM) and C5 (PN1 OOM, exit 1, no `Number of splits`) all hold. Without C1's heap item, the
   first row that fits is K5.
5. **Observed vs. inferred** — the K2 match itself is observed. Whether the 78.8 MB is "memory spent before the check" (the claim
   K2 encodes, B3g row 3: "heap grows ∝ N at L = 1,000,000 even though init fails") is inferred; §5 part 7.
6. **Deviations and gaps** — none from the frozen runbook; the harness defect of §3 came before any job.
7. **Core question** — see §5 part 7.

**Conclusion (cluster):** frozen row K2 — Refuted — does not cap; **after the self-check (§5): Not confirmed — undetermined**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/logs/unit/mvn-test.log` (2 tests, 0 failures), `lines.txt` (70 lines), `cluster-driver.log`, `cluster/jps-start.txt`, every `cluster/*-appstatus.txt` and `*-staging.txt`, `cluster/leftover-after-stop.txt` (empty). |
| 2. Readings | yes | Recomputed every unit median and ratio from `lines.txt` (`harness/unit-eval.py` → `run1/unit-eval.txt`) and every cluster R, P, max count and ratio from `cluster/*-am.log` (`harness/cluster-eval.py` → `run1/cluster-eval.txt`); re-grepped `Number of splits`, `Split metadata size exceeded` and `OutOfMemoryError` in the AM logs (`PN1-oom-excerpt.txt`). |
| 3. Matched row | yes (literal) | Unit: A4 order, UV3. Cluster: A8 order; K2's condition is met as written. |
| 4. Excluded rows | yes | As §4.2. |
| 5. Observed vs. inferred | yes | The spikes are recorded as observed. Supplementary job after run 1 (`harness/supp-run.sh`, `run1/logs/supp/`, not used for any row): an N = 100 job on the same daemons spiked to 135,720,976 B at sample 13, of which `[I` = 84,439,680 B in 8,885 instances and `[B` = 24,731,224 B (`supp/SB0-histo-top.txt`), with 0 split or task objects. |
| 6. Deviations and gaps | yes | The harness defect (§3) is recorded; no deviation from the runbook. |
| 7. Core question | **does not hold for K2** | K2 says the key does not cap. The readings do not support that. (a) A1M held 0 `TaskSplitMetaInfo` and 0 `MapTaskImpl` in all 46 samples, and its live heap settled at 14.97 MB, below H0. (b) The 96.0 MB peak is a start-up spike that does not depend on N. The N = 100 baseline's own largest sample is 101.6 MB, PD at 10× A1M's file reaches only 77.1 MB, and the supplementary N = 100 job reaches 135.7 MB (mostly `int[]`). (c) The mismatch comes from A6/A7, written at the audit: P is the *maximum over all samples* of the rejected AM, while H0 is *one reading* of the baseline. B3g row 3, which K2 encodes, needs heap growing ∝ N, and nothing grew with N. Under the protocol, a self-check part that does not hold downgrades the conclusion to **Not confirmed**. It cannot be re-matched to K5 without changing a frozen definition after the readings. |

### 5.2 Run 2?

**No** (2026-12-03). Every reading is exact or has a known source. A run 2 under the same frozen A6/A7 would meet the same start-up
spike and the same K2 match. The open question is a definition (owner call, §8), not an uncertain reading.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive**. The unit tier is Confirmed with effect
`caps only on some paths (bypass)`, counted as `caps`. The cluster tier is Not confirmed (frozen row K2 Refuted, downgraded by
self-check part 7), so the class comes from the unit tier alone.

**Claim tested (B1):** (1) the MR AM builds the split meta-info array and the per-map task objects only when
`len(job.splitmetainfo) <= mapreduce.job.split.metainfo.maxsize` (or the limit is `<= 0`); otherwise the job fails at init with
"Split metadata size exceeded" and the AM heap holds no `TaskSplitMetaInfo` or `MapTaskImpl` for the job. (2) With the limit off,
the AM heap taken by those objects grows linearly with the split count, and so with the meta file length, until the AM runs out of
heap. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (UV3) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-03 |
| Cluster | **Not confirmed** (frozen row K2 Refuted — does not cap; downgraded, §5 part 7) | undetermined | run 1 + self-check | 2026-12-03 |

**Outcome-class reason:** estimate `positive`; the unit tier is Confirmed (`caps`, with a bypass) and the cluster tier did not settle
→ weak true positive.

**Owner call.** C1's heap item compares a maximum over the rejected AM's life with a single baseline reading. Every AM spikes by
60–135 MB during start-up whatever N is, so the item fails at any N. Everything else in C1 holds (FAILED, disallow message, no
`Number of splits`, 0 split or task objects), and so do C2–C5. Read with a like-for-like peak (A1M's 96.0 MB against B0's 101.6 MB, or
the settled level 14.97 MB against H0 17.19 MB), the cluster row is **K5 — Confirmed — caps (strongest: the default limit turned a
2 M-map AM OOM into a clean init failure)**, and the class is **true positive**. Keeping the literal K2 instead gives weak true
positive `(cluster disagrees)`.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first):**
- **The default limit does not protect a default-sized AM** (inferred from the measured cost). The AM holds about 1.94 KB per map
  after init (measured 1,898–1,956 B per map, 50k–200k maps). The default 10,000,000 B admits about 1.48 M empty-split maps, which
  needs about 2.9 GB of AM heap, against the default `-Xmx1024m` AM. A 1 GB AM is full at roughly 0.5 M maps, whose meta file is
  about 3.4 MB. Observed: the 512 MB AM died at 419,827 tasks.
- **Header-count bypass** (unit, observed): a 14-byte `job.splitmetainfo` that declares 50,000,000 splits passes the default check
  and makes the reader allocate 200,075,768 B before `EOFException` (`SplitMetaInfoReader.java:67-69`, `//TODO: check for insane values`).
- **`<= 0` disables the check**, not only the documented `-1` (unit, observed at L = 0).
- **A rejected job still costs the client its full staging write** (96 MB `job.split` and 13.6 MB meta for PD) before the AM rejects
  it; the client has no check on this key.
- The disallow branch is clean: one `Job init failed` diagnostic and a FAILED application within about 15 s, at 200 k and 2 M maps.

**Feedback filed:** section D of the case file at `~/writeup-hadoop/out/o53/` (outside the repository; the repository's case file,
`_INDEX.md` and HANDOFF are not edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc72:/mydata/s4/NODE-LOCK` taken 11:52 MST, released 12:25:27 MST; `DRIVER-jingsong-h53.pid` removed after the drivers had
exited. Daemons stopped by `cluster-run.sh` and `supp-run.sh` (`leftover-after-stop.txt` empty in both; the NodeManager needed
the script's `kill -9` fallback after 5 s). Checked afterwards: no Java process of any user on `pc72`, no driver or harness process,
none of ports 9000/9870/9864/9866/9867/8088/8030–8033/8040/8042/13562 listening. Deleted on the node: the distribution copy, source copy,
`nn`, `dn`, `tmp`, `nm-local`, `nm-logs`, `pids`, `testdata` (AM logs were copied to `logs/cluster/*-nmlogs/` first; the four AM syslogs
over 2 MB, 20–65 MB each from per-task logging, were reduced to `syslog.excerpt`). Kept: `logs/`, `harness/`, `conf/` (3.8 MB). Older
run folders on `pc72` were not touched.
