# mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous — stage-4 results  <!-- file: results/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous.md -->

> **Case:** [`mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous.md) (Jingsong's queue, order 50; `JobResourceUploader.java:599-600`, `if (maxNumOfResources > 0 && totalNumberOfResources > maxNumOfResources)` in `LimitChecker.addFile`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — does not cap** (row U5); cluster **Not confirmed — undetermined** (row K6: one frozen A7 band missed, see §4.2)
>
> **Outcome class:** **weak true negative** — stage-3 estimate `negative`; unit effect `does not cap`; the cluster tier did not settle the effect, so the class comes from the unit tier alone (rule of 2026-10-29) ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4 and A6–A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o50/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous.md` carries the dated amendments A1–A8 and section D
(edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the frozen version).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-03 outside the repository (not committed; repository HEAD `3bfd8da39`, `systems/hadoop/source` last changed in `295d7138a`, `git status` clean). As filed, sha256 `bb833139ccf00208c16d89630907feb84d4ad48a71d1a427c5cbcaf046916f0f` (`run1/case-as-filed.md`). **Frozen version (after amendments A1–A8, 2026-12-03 11:16:10 MST = 13:16:10 EST, before any reading): sha256 `c9d6c8d986968d1383b44564bb58afedf267555e328a0f6189584eb24f23d73b`** (read-only copy `run1/case.FROZEN.md`, time in `run1/freeze-time.txt`). Section D was added after the run, so the case file now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A2-end, A3, B2g, A4): `a6b70e28f3cba87725a4536afab9e225f7ec5159e60f9edd3ab264e466268b15`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f, A7, B3g, A8): `2aadf3d677656ba419d00d53e9c5b8a193543d697419fe090e7eb4bf8fc3a83c`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestMaxResourcesBytes.java` (B2 + A2, md5 `88e051f2`), `unit-run.sh` (`b7428b24`), `cluster-run.sh` (B3 + A5/A6, `95599d42`), `driver.sh` (`8bc29db5`), `amend.py` (wrote A1–A8, `3934d893`). Instrument checks before run 1 (11:17:55–11:18:09 MST): `unit-run.sh --compile-only` BUILD SUCCESS (`run1/unit/unit-run.log`); all shell scripts `bash -n` clean; `amend.py` parse-checked. |
| **Tiers and values** | Unit: K = 0 (default) / 4 / 8, control K = 3, S = 1 / 16 / 128 MiB × 3 `tmpfiles` + a 1,175 B job jar, positive control `max-resources-mb=100`; `JobResourceUploader.uploadResources` against a 1-DN MiniDFSCluster, one JVM (`-Xmx2048m`). Cluster: K = 0 / 4 / 3 (S = 1), 0 / 4 (S = 64), 0 / 4 / 8 (S = 512), positive control `max-resources-mb=200` at S = 64 and 512; `sleep` job (tests jar, J = 1,663,670 B) with `-files f1,f2,f3`, `-m 1 -r 0 -mt 90000`. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: the operand is a file count with no derivable byte size (the Ground); the bytes it would have to bound are HDFS staging and NM local-dir bytes, both measured. |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (A6) | Unit 0/4/8 (+3). Cluster had only two accepting values (0, 4) beside the rejecting 3; A6 adds K=8 at S=512. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A6) | B2d/B3d read HDFS logical bytes; A2 adds the DataNode's `blk_` file bytes, A6 `du -sb` of the DataNode dir; NM local dirs were already `du`. |
| A. Core question | usage driven to the limit and past it | Met | K=4 = the resource count (at the limit), K=3 past it; S up to 128 / 512 MiB. |
| A. Core question | positive control for a negative claim | Met | `max-resources-mb` on the same workload and path (B2h/B3h). |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | `≈` cells made exact (unit) or banded (cluster); MB defined as MiB. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid-run and catch-all rows, an evaluation order and the Effect wording. |
| B. Logic | confirmation needs the effect plus disallow evidence | Met | Count-limit message at K=3, size-limit message at the positive control. |
| B. Logic | alternatives named with their controls | Met | K=0 vs K=4 at the same S; cache clearing between runs; `file://` → `hdfs://` so the upload copies. |
| C. Specific | a human can follow it from the intro and B1 | Met | Estimate + Ground + B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` (shared `~/.m2`), `-Dtest.build.data`, `start-dfs.sh` (no SSH to localhost) fixed for the node. |
| C. Specific | values, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | File content, arm order, printed line, sampler period/timeout, between-arm cleanup and the job command. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc72` (`node2.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 706 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 11:11:59 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 384 MiB local + 384 MiB MiniDFS per arm; cluster ≤ 1.5 GiB input + 1.5 GiB HDFS + 1.5 GiB localized; AM 1,536 + map 1,024 MB ≤ 4,096 MB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `JobResourceUploader.java:70` (package-private constructor), `:132-139`, `:173`, `:198`, `:205-210`, `:493-532`, `:561-563`, `:583-585`, `:587-610` (check **`:599-600`**, messages `:549-557`), `:618-638`, `:665-677` (`compareFs` early return), `uploadJobJar` `:415ff`; `JobSubmitter.java:156` (job id taken before the upload), `:195`, `:259-264`; `mapred-default.xml:762` (submit replication 10), `:1371` (staging dir), `:2172`; `MapredTestDriver.java:92`; `TestJobResourceUploaderWithSharedCache.java:90` (MiniDFS); `pom.xml:55-60`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property, drop `-Dtest.build.data` | A1 (2026-12-03) | `-am install` would overwrite the shared `~/.m2`; `-DargLine` is ignored; the pom already puts test data under `target/`. |
| 2 | MiB units, file content, arm order, DataNode block bytes as the real disk, drain between arms, exact printed line | A2 | Decidable, reproducible run measuring the real resource. |
| 3 | Exact values / bands for every `≈` | A3, A7 | `≈` is not decidable. |
| 4 | Complete B2g/B3g with order, verdict and Effect wording | A4, A8 | Every outcome needs a row; Effect fixed before readings. |
| 5 | Cluster from the node's distribution, `--daemon`, `ulimit -n`, vmem check off | A5 | No SSH to localhost. |
| 6 | Add K=8 at S=512; sampler timeout; clean both caches and drain staging blocks between arms; `Submitted application` as the no-submission evidence | A6 | Three accepting K values; bounded waits; "no application id" is wrong as written (`JobSubmitter.java:156` takes a job id from the RM before the upload, so `job_…_0003` and `_0010` exist in the client log as ids that were never submitted). |
| 7 | B2f's "0 (dir deleted or empty)": `uploadResources` alone never deletes the staging dir (only `JobSubmitter`'s `finally` does) | Left for stage 3 (wording; A3 reads `getContentSummary`, 0 either way) | Documentation point. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `3bfd8da39` → `$R/src` |
| Case-file version / harness | as filed `bb833139…` + amendments A1–A8 (frozen sha256 `c9d6c8d9…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc72:/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources-run1/logs/` (3 MB; bulk data deleted); same files in `run1/` |

## 3. Runbook defects

None. Every step ran as written in the amended file (A1–A8 were made at the audit, before run 1, not as defect fixes).

## 4. Run 1

**Scope:** both tiers, all arms. One detached driver (`harness/driver.sh`, PID 3211444 → 3211445, recorded in
`/mydata/s4/DRIVER-jingsong-h50.pid`, exited by itself at 11:38:29 MST). **Command logs:** `run1/driver.log`,
`run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`. Times: unit 11:18:14–11:19:26 MST; cluster 11:19:27–11:38:29 MST (jobs
from 11:19:59 to 11:38:05).

### 4.1 Readings

**Unit tier** — surefire `TestMaxResourcesBytes` 1 test, 0 failures (`run1/unit/org.apache.hadoop.mapreduce.TestMaxResourcesBytes.txt`);
JVM `maxMemory=1908932608`, Java `1.8.0_514`; job jar J_u = 1,175 B. Values from the `O50,` lines of `run1/unit/o50-lines.txt`.

| n | K | S (MiB) | MB cap | outcome | `stagingBytes` | `dnBlockBytes` | − (F + J_u) | message |
|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 1 | — | accepted | 3,146,903 | 3,146,903 | 0 | — |
| 2 | 0 | 16 | — | accepted | 50,332,823 | 50,332,823 | 0 | — |
| 3 | 0 | 128 | — | accepted | 402,654,359 | 402,654,359 | 0 | — |
| 4 | 4 | 1 | — | accepted | 3,146,903 | 3,146,903 | 0 | — |
| 5 | 4 | 16 | — | accepted | 50,332,823 | 50,332,823 | 0 | — |
| 6 | 4 | 128 | — | accepted | 402,654,359 | 402,654,359 | 0 | — |
| 7 | 8 | 128 | — | accepted | 402,654,359 | 402,654,359 | 0 | — |
| 8 | 3 | 1 | — | rejected | 0 | 0 | — | `This job has exceeded the maximum number of submitted resources (Max: 3).` |
| 9 | 0 | 16 | 100 | accepted | 50,332,823 | 50,332,823 | 0 | — |
| 10 | 0 | 128 | 100 | rejected | 0 | 0 | — | `This job has exceeded the maximum size of submitted resources (Max: 100MB).` |

Every arm drained to `dnBlockBytesAfterDelete=0` before the next. Growth at K=4 from S=1 to S=128: 399,507,456 B (= 3 × 127 MiB).

**Cluster tier** — four daemons up (`run1/cluster/jps-start.txt`), NM registered; inputs as listed in `run1/cluster/inputs.txt`. F = 3·S MiB,
J = 1,663,670 B. Deltas are the sampled maximum minus the pre-submit baseline (`<arm>.baseline.txt`, `<arm>.samples.txt`, ~3 s per sample).
Bands of A7: staging [F+J, F+J+2 MiB]; DataNode [F+J, 1.01(F+J)+2 MiB]; localized [F+J, F+J+8 MiB = +8,388,608].

| Arm | rc | submitted / final state | samples | staging max − (F+J) | DataNode Δ − (F+J) (band top) | localized Δ − (F+J) | limit message |
|---|---|---|---|---|---|---|---|
| S1-K0 | 0 | yes / SUCCEEDED | 44 | 576,360 | 969,986 (2,145,246) | 710,865 | — |
| S1-K4 | 0 | yes / SUCCEEDED | 37 | 592,006 | 961,794 (2,145,246) | 702,672 | — |
| S1-K3 | 255 | no (`job_…_0003` staging cleaned up) | 2 | Δ 0 | Δ 0 | Δ 0 | `… number of submitted resources (Max: 3).` |
| S64-K0 | 0 | yes / SUCCEEDED | 38 | 592,012 | 2,510,091 (4,127,055) | 2,250,971 | — |
| S64-K4 | 0 | yes / SUCCEEDED | 37 | 592,012 | 2,510,091 (4,127,055) | 2,250,971 | — |
| S64-cap200 | 0 | yes / SUCCEEDED | 37 | 592,014 | 2,510,094 (4,127,055) | 2,250,973 | — |
| S512-K0 | 0 | yes / SUCCEEDED | 36 | 592,019 | 13,520,213 (18,219,916) | **13,261,028** | — |
| S512-K4 | 0 | yes / SUCCEEDED | 32 | 592,019 | 13,520,213 (18,219,916) | **13,261,027** | — |
| S512-K8 | 0 | yes / SUCCEEDED | 35 | 592,015 | 13,520,205 (18,219,916) | **13,261,027** | — |
| S512-cap200 | 255 | no (`job_…_0010` staging cleaned up) | 2 | Δ 0 | Δ 0 | Δ 0 | `… size of submitted resources (Max: 200MB).` |

Absolute values (`run1/cluster/clchk.csv`): staging max 5,385,758 / 5,401,404 (S=1), 203,582,274 (S=64), 1,612,868,425 (S=512, K=0 and 4);
localized Δ 5,520,263 / 5,512,070, 205,241,233, 1,625,537,434 / 1,625,537,433 / 1,625,537,433. The post-run listing
(`run1/cluster/S512-K4.postrun-listing.txt`) shows the private filecache as `f1`/`f2`/`f3` of 536,870,912 B each **plus a `.fN.crc`
checksum file of 4,194,312 B each** (the local file system's CRC, 4 B per 512 B), and `appcache/<app>/filecache/11/job.jar/job.jar`
1,663,670 B. `yarn application -list -appStates ALL` lists eight applications, all FINISHED (`run1/cluster/apps-all.txt`); ids 3 and 10 never reached the RM.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Ten `O50,` lines; MiniDFS up; the two rejections carry exactly the two limit messages [observed: `run1/unit/o50-lines.txt`].
2. **Readings** — nothing unusual; every A3 cell holds to the byte.
3. **Matched row** — **U5**: every accepted arm stages F + J_u exactly and the DataNode holds the same bytes; K=4 and K=8 equal K=0 at each S; K=3 rejected with the count message and 0 bytes; the positive control accepts 48 MiB and rejects 384 MiB with the size message and 0 bytes; growth 399,507,456 B [observed: same file].
4. **Excluded rows** — U0: ten lines, no other exception. U1: K=3 rejected. **U2 (Refuted)**: K=4/8 accepted at every S; S=128 bytes 402,654,359 ≥ F(128). U3: control rejected at 128, accepted at 16. U4: no accepted arm below F. U6: no cell fails.
5. **Observed vs. inferred** — all observed. The count operand (4) is inferred from the setup and the K=3/K=4 boundary, as B2d says.
6. **Deviations and gaps** — none from the frozen runbook.
7. **Core question** — with the count limit set to exactly the job's resource count, the bytes uploaded grow 128× with the file size (3.1 MB → 402.7 MB) and are identical to the unlimited case; the count check fires only on the count (K=3), and a byte cap on the same path (`max-resources-mb`) does bind. The key does not cap disk use.

**Conclusion (unit):** U5 — **Confirmed — does not cap**.

**Cluster tier**

1. **Validity** — valid. Daemons up; the eight accepted jobs SUCCEEDED with 32–44 samples each; the two rejected jobs failed only with the limit messages [observed: `clchk.csv`, `*.app-status.txt`, `*.client.log`].
2. **Readings** — one frozen band missed: the localized delta at S = 512 is F + J + 13,261,027–13,261,028 B for K = 0, 4 and 8, above the A7 band top F + J + 8,388,608. The excess is the three `.fN.crc` files written by the NodeManager's localizer (3 × 4,194,312 = 12,582,936 B, 1/128 of the data) plus the AM's job.xml/split/jar copies and container files (≈ 0.68 MB, the same as at S = 1). A7 allowed for the DataNode's `.meta` files but not for the localizer's `.crc` files.
3. **Matched row** — **K6** (catch-all): no row K0–K4 fits, and K5 needs every A7 bullet, one of which (localized band at S = 512) fails.
4. **Excluded rows** — K0: daemons up, no other failure, ≥ 32 samples. K1: K=3 not submitted (no `Submitted application`; client rc 255 with the count message). **K2 (Refuted)**: K=4 and K=8 accepted at every S; K=4 staging and localized deltas at S=512 (1,612,868,425 and 1,625,537,433 B) are above F(512) = 1,610,612,736 B. K3: cap=200 accepted at S=64, rejected at S=512. K4: no accepted delta below F. **K5**: fails on the one band (every other A7 bullet holds: staging and DataNode bands at every S, K=4/K=8 against K=0 within 15,646 B, rejected arms at 0, growth at K=4 from S=1 to S=512 of 1,607,467,021 B staging and 1,620,025,363 B localized against ≥ 1,603,272,704 B).
5. **Observed vs. inferred** — observed: every delta and the `.crc` sizes (post-run listing). Inferred: that the remaining ≈ 0.68 MB of the localized excess is AM/container files (it is constant across S).
6. **Deviations and gaps** — none from the frozen runbook. The sampler period (~3 s, one `hdfs dfs -du` JVM per sample) is coarse, but staging and localized bytes persist for the 90 s map, so the maxima are plateaus (several equal samples).
7. **Core question** — every observation points the same way as the unit tier: at K = 4 (and 8) the staged, DataNode and localized bytes grow with S from ~5 MB to ~1.6 GB and match K = 0 within 16 KB; K = 3 rejects by count; the 200 MB byte cap rejects 1.5 GiB. The verdict is still K6, because the frozen localized band did not include the `.crc` overhead.

**Conclusion (cluster):** K6 — **Not confirmed — undetermined** (strict reading of the frozen A7). Read with the localizer's `.crc` files counted (F × 129/128 + J + 8 MiB = 1,633,191,950 B against 1,625,537,434 B), every A7 bullet holds and the row would be K5, Confirmed — does not cap.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.mapreduce.TestMaxResourcesBytes.txt` (0 failures) and the ten `O50,` lines; cluster: `jps-start.txt` (four daemons), each `*.app-status.txt` (`Final-State : SUCCEEDED` for the eight accepted arms), `S1-K3.client.log` / `S512-cap200.client.log` lines 4–5 (`Cleaning up the staging area …job_…_0003/_0010`, then the IOException). |
| 2. Readings | yes | Recomputed every cluster delta from `<arm>.baseline.txt` and `<arm>.samples.txt` directly with a separate script (not from `clchk.csv`); all equal `clchk.csv`. The `.crc` sizes re-read in `S512-K4.postrun-listing.txt`; 4,194,312 = 536,870,912 / 128 + 8, consistent with the 4-byte CRC per 512 B the local FS writes. |
| 3. Matched row | yes | U5 re-applied cell by cell (all exact). K5 re-applied bullet by bullet: one bullet fails by 4,872,420 B (13,261,028 − 8,388,608), so K6. |
| 4. Excluded rows | yes | The refuting rows (U2, K2) need a K=4/8 rejection or bytes below F at the largest S; neither occurs. |
| 5. Observed vs. inferred | yes | The verdicts rest on observed bytes; the only inferred item (the ≈ 0.68 MB non-`.crc` part of the localized excess) does not change the row. |
| 6. Deviations and gaps | yes | None. |
| 7. Core question | yes | Unit: bytes follow S, not K, with the byte-cap control binding. Cluster: same pattern, but filed Not confirmed because a frozen tolerance was missed; the miss is in the direction of more bytes, identical for K = 0/4/8, so it does not point to a cap. |

### 5.2 Run 2?

**No** (2026-12-03). The unit tier matches its row to the byte; the cluster tier's only open point is a tolerance that left out a known
overhead, which a run 2 of the same frozen design would miss again. Changing the band would be an amendment after readings, which the
protocol does not allow; the call is listed for Jingsong (§8).

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** negative. **Outcome class:** **weak true negative** — estimate `negative`, unit effect `does not cap`, cluster tier
Not confirmed (did not settle the effect).

**Claim tested (B1):** with `mapreduce.job.cache.limit.max-resources` = K fixed and the job's resource count ≤ K, the bytes a job writes to
HDFS staging and localizes onto NodeManager local-dirs grow in proportion to the per-file size and are not bounded by any function of K; the
key only decides accept or reject by count. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U5 = B2g row 1 with the B2h controls) | does not cap | run 1 + self-check | 2026-12-03 |
| Cluster | **Not confirmed** (K6; the frozen A7 localized band missed at S = 512) | undetermined | run 1 + self-check | 2026-12-03 |

**Outcome-class reason:** the cluster tier is Not confirmed only because one frozen band left out the localizer's `.crc` files; under the
weak-class rule the class comes from the unit tier (Confirmed — does not cap) against the estimate `negative` → weak true negative.

**Open call for Jingsong:** the cluster localized delta at S = 512 is F + J + 13.26 MB against a frozen band of F + J + 8 MiB, the excess
being the three `.fN.crc` checksum files (12,582,936 B, 1/128 of the data) the NodeManager writes beside each localized file, which A7
counted for the DataNode (`.meta`) but not for the localizer. Every other bullet holds, K = 0/4/8 agree within 16 KB, and the positive
control binds. Accepting the `.crc` arithmetic as an audit error independent of the claim makes the cluster tier K5, **Confirmed — does not
cap**, and the class **true negative**.

**Findings beyond the verdict (doc candidates; check JIRA first):**
- The count limit includes the job jar: a job with 3 `-files` fails at K = 3, and the error text does not say that the jar was the resource
  that tipped it over (`JobResourceUploader.java:529-531`, the jar is explored last).
- A rejected submission still consumes a job/application id (`JobSubmitter.java:156`; ids `_0003` and `_0010` here) and briefly creates the
  staging dir before the `finally` deletes it.
- Localized private resources take 1/128 more local disk than their size (`.crc` files of the local file system), so a byte budget derived
  from `max-resources-mb` under-counts NM local-dir use by about 0.8 %.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc72:/mydata/s4/NODE-LOCK` taken 11:11:59 MST, released 11:39:31 MST; `DRIVER-jingsong-h50.pid` removed after the driver had
exited (11:38:29). Daemons stopped by `cluster-run.sh` (`leftover-final.txt` empty; the NodeManager needed the `--daemon stop` kill -9
fallback after 5 s). Checked afterwards: no Java process of any user on `pc72`, no NameNode/DataNode/ResourceManager/NodeManager/
MRAppMaster/YarnChild, none of ports 9000/9870/9864/9866–9868/8030–8033/8088/8040/8042/13562 listening, no mounts. Deleted on the node: the
distribution copy, source copy (with the MiniDFS test data), HDFS/NM data and logs, inputs (kept: `logs/`, `harness/`, `conf/`, 3.1 MB).
Earlier cases' run folders and `/mydata/s4/*` were not touched. No process was started on the session machine besides `ssh`/`scp` and
bounded polling loops, all finished.
