# mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous — stage-4 results  <!-- file: results/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous.md -->

> **Case:** `mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous` (Jingsong's queue, order 49; `JobResourceUploader.java:594`, `if (totalConfigSizeBytes > 0 && totalSizeBytes > totalConfigSizeBytes)` in `LimitChecker.addFile`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps** (row U5); cluster **Confirmed — caps only on some paths (bypass)** (row K5)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` (unit) and `caps only on some paths (bypass)` (cluster; a cap with a recorded bypass counts as `caps`) ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4 and A7/A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o49/`: `run1/` holds the small logs copied off the node, `harness/` the instruments; the case file
(`mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous.md` in that folder) carries the dated
amendments A1–A8 and section D; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case-amended.FROZEN.md` the frozen version.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Stage-3 file outside the repository (repository HEAD `0f7d5f4b8` at the run). As filed, sha256 `6097fbe9855109175940ad95eb273fee785f9b4a0b865f803c68d8562fa9ed05` (`run1/case-as-filed.md`). **Frozen version (after amendments A1–A8, 2026-12-03 11:15:44 MST = 13:15:44 EST, before any reading): sha256 `142579d698d89f92c52c819b4370cf9418f3efe2edaeccfd2f5c1324a9927fc2`** (read-only copy `run1/case-amended.FROZEN.md`). Section D was added after the run, so the case file now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `0369f64d346a0bd9308c7653ecc6d36f6df856c7ddebc6aeecefb5a58f3bf091`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `57f3fa7e4b125eb5c1a8f838e79c9ba6e5336c7118fc0feab7d85a13633105f5`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestCacheLimitMbProbe.java` (B2 + A1–A3, md5 `0389379c`), `unit-run.sh` (`3a02d12f`), `cluster-run.sh` (B3 + A5–A7, `16bd99db`), `driver.sh` (`8b99aea3`); `amend.py` applied A1–A8. Instrument checks before run 1: `unit-run.sh --compile-only` BUILD SUCCESS in 14 s (`mvn -o test-compile` in the source copy, 11:14:25–11:14:39 MST); `cluster-run.sh` `bash -n` clean; its bring-up checks (ports free, no daemon running, safe mode left, DataNode registered, NM RUNNING, four daemons in `ps`) gate the arms. |
| **Tiers and values** | Unit: L = 0 (default) / 16 / 64 / 128 MiB; ten arms (U64, A64, O64, O2-64, O64@0, A16, O16, A128, O128, O128@0), each at the boundary (Σ = L MiB) or one byte past it; MiniDFSCluster, replication 1. Cluster: L = 0 / 32 / 64 MiB; eight `wordcount` jobs (U64, A64, O64, O64r, A32, O32, O0, Z64) with `-files` / `-archives` of local files; J = 281,633 B (examples jar), Zc = 203,653 B (200 MiB of zeros, gzipped). |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: per-job localization resource bytes in the HDFS staging dir and the NM local dirs. |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (A2, A6) | As filed both tiers used L ∈ {0, 64} only. A2 adds 16 and 128 (unit), A6 adds 32 (cluster), each with an at-boundary and an over-by-one arm. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Staged bytes by `getContentSummary` / `hdfs dfs -du`; NM copies by `stat` of the localized files. The check's `totalSizeBytes` is private; Σ is computed independently (named in B2d/B3d). A6 makes the NM measurement exact (this job's localized copies by name). |
| A. Core question | usage driven to the limit and past it | Met | Every L > 0 has an arm at exactly L MiB and one at L MiB + 1. |
| A. Core question | positive control (only for a negative estimate) | n/a (positive estimate); present anyway | O64@0 / O128@0 (unit), O0 (cluster): the same over-limit set is accepted and staged in full with L = 0. |
| B. Logic | each step says what it establishes | Met | B2h/B3h; A4/A8 map every row to a verdict. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | B2f exact; B3f's NM column was "≈" with the unpacked jar; A7 makes staged and NM counted bytes exact and records the rest. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added: invalid run, control failed, another check fired (message / top frame), boundary differs, archive not shown, catch-all; Effect wording fixed before readings (K5 = `caps only on some paths (bypass)`). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A2) | Disallow evidence: the exception message with "(Max: L MB)" and, in the unit tier, its first stack frame `LimitChecker#addFile` (A2); cluster: the client's message and `JobSubmitter`'s "Cleaning up the staging area". |
| B. Logic | alternative explanations and their controls | Met | Another limit set → siblings held at 0 and the L = 0 controls; copies skipped → `file://` resources and control staged bytes; earlier copies counted → fresh submit dir / new-path diff per job. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `rsync` of the shared tree, `-am install` into the shared `~/.m2`, `start-dfs.sh` (no SSH to localhost) and `-Dtest.build.data` replaced for the node. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | Arm order, per-arm log line, the measurement definitions and a 300 s job timeout. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc75` (`node3.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2 incl. `hadoop-hdfs-3.4.2-tests.jar`, 694 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 11:10:05 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≈ 145 MB of local files, ≈ 470 MB staged in total; cluster ≈ 80 MB of resources, ≈ 0.4 GB staged + localized; seconds to a minute per job. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean): `JobResourceUploader.java:70` (package-private ctor), `:174`, `:183-198` (check before `:205-211` uploads), `:497`, `:563-570`, `:583-585`, **`:594`**, `:636`, `:665-705` (`copyRemoteFiles`), `:793-802`; `JobSubmitter.java:259-264`; `MRAppMaster.java:584-620` (`keepJobFiles` → `getKeepFailedTaskFiles`); `Job.java:105-107`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, offline module test, no `-am install`, data dir by env var | A1 (2026-12-03) | Never install into the shared `~/.m2`; surefire may drop `-D` user properties. |
| 2 | Four knob values with at/over arms; print one line per arm with message, top frame, staged lengths | A2 | Group A (≥ 3 values) and direct disallow evidence. |
| 3 | Predictions for the added arms and observables | A3 | Decidable before any reading. |
| 4 | Complete B2g with verdict mapping | A4 | Every outcome needs a row. |
| 5 | Cluster from the built distribution with `--daemon` | A5 | No SSH to localhost; no build needed. |
| 6 | L = 32 arms, the order variant, exact staged/NM measurement definitions | A6 | Group A; "≈" not decidable. |
| 7 | Exact B3f | A7 | Same. |
| 8 | Complete B3g with verdict and Effect wording | A8 | Every outcome needs a row; Z's role fixed before readings. |
| 9 | A2/B1 could say the cap is per job and per submission: the NM private cache keeps every accepted job's copies (bounded only by `yarn.nodemanager.localizer.cache.target-size-mb`) | Left for stage 3 | Scope wording; does not change the test. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon and client log lines UTC) |
| Node | `pc75` = `node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); unit JVM `maxMemory=1908932608` |
| Build tool | Maven 3.6.3, offline module test (unit tier); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `0f7d5f4b8` → `$R/src` |
| Case-file commit / harness | stage-3 file outside the repository + amendments A1–A8 (frozen sha256 `142579d6…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc75:/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous-run1/logs/` (1.7 MB kept with `conf/` and `harness/`; bulk deleted) |

## 3. Runbook defects

None. Every step ran as written in the amended file (A1–A8 were made at the audit, before run 1, not as defect fixes).

## 4. Run 1

**Scope:** unit tier, all ten arms; cluster tier, all eight arms. One detached driver (`harness/driver.sh`, PID 1074454, recorded in
`/mydata/s4/DRIVER-jingsong-h49.pid`, exited by itself at 11:21:59 MST). **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`,
`run1/cluster/cluster-run.log`. Times: unit 11:15:48–11:16:16 MST; cluster 11:16:16–11:21:59 MST (daemons up 11:16:40; U64 11:16:47 … Z64 to 11:21:27; teardown 11:21:50–11:21:59).

### 4.1 Readings

**Unit tier** — surefire `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit/org.apache.hadoop.mapreduce.TestCacheLimitMbProbe.txt`); file
sizes, JVM and arm lines from `run1/unit/cachelim-lines.txt` (all ten files had their exact sizes: f1–f7 16,777,216, job.jar 1,048,576, fX 15,728,640, fX' 15,728,641).

| Arm | L (read) | sumBytes | Outcome / message | topFrame | stagedLength = spaceConsumed | filesLen / jarLen | vs B2f/A3 |
|---|---|---|---|---|---|---|---|
| U64 | 64 (64) | 51,380,224 | accepted | — | 51,380,224 | 50,331,648 / 1,048,576 | exact |
| A64 | 64 (64) | 67,108,864 | accepted | — | 67,108,864 | 66,060,288 / 1,048,576 | exact |
| O64 | 64 (64) | 67,108,865 | IOException "…maximum size of submitted resources (Max: 64MB)." | `LimitChecker#addFile:595` | 0 | 0 / 0 | exact |
| O2-64 | 64 (64) | 67,108,865 | same | `LimitChecker#addFile:595` | 0 | 0 / 0 | exact |
| O64@0 | 0 (0) | 67,108,865 | accepted | — | 67,108,865 | 66,060,289 / 1,048,576 | exact (control) |
| A16 | 16 (16) | 16,777,216 | accepted | — | 16,777,216 | 15,728,640 / 1,048,576 | exact |
| O16 | 16 (16) | 16,777,217 | IOException "(Max: 16MB)." | `LimitChecker#addFile:595` | 0 | 0 / 0 | exact |
| A128 | 128 (128) | 134,217,728 | accepted | — | 134,217,728 | 133,169,152 / 1,048,576 | exact |
| O128 | 128 (128) | 134,217,729 | IOException "(Max: 128MB)." | `LimitChecker#addFile:595` | 0 | 0 / 0 | exact |
| O128@0 | 0 (0) | 134,217,729 | accepted | — | 134,217,729 | 133,169,153 / 1,048,576 | exact (control) |

(`addFile:595` is the `throw` line of the `:594` check.)

**Cluster tier** — values from `run1/cluster/readings.tsv`, recomputed in the self-check from `run1/cluster/<arm>.staging-ls.txt` and
`<arm>.nm-new`; J = 281,633, Zc = 203,653, fA = 16,495,583, fO = 16,495,584 (`run1/cluster/resources.txt`).

| Arm | L | Client exit / limit message | Job ID | Apps before → after | New staging job dir | Staged counted bytes (res + job.jar) | NM counted bytes (new localized copies) | Staged job dir total | vs A7 |
|---|---|---|---|---|---|---|---|---|---|
| U64 | 64 | 0 / — | `_0001` | 0 → 1 | 1 | 50,331,648 + 281,633 = 50,613,281 | 50,331,648 (f1, f2, f3) | 51,211,837 | exact |
| A64 | 64 | 0 / — | `_0002` | 1 → 2 | 1 | 66,827,231 + 281,633 = **67,108,864** | 66,827,231 | 67,707,880 | exact |
| O64 | 64 | 255 / "(Max: 64MB)." | `_0003` (ID only) | 2 → 2 | 0 | 0 | 0 | — | exact |
| O64r | 64 | 255 / "(Max: 64MB)." | `_0004` (ID only) | 2 → 2 | 0 | 0 | 0 | — | exact |
| A32 | 32 | 0 / — | `_0005` | 2 → 3 | 1 | 33,272,799 + 281,633 = **33,554,432** | 33,272,799 (f1, fA) | 34,152,540 | exact |
| O32 | 32 | 255 / "(Max: 32MB)." | `_0006` (ID only) | 3 → 3 | 0 | 0 | 0 | — | exact |
| O0 | 0 | 0 / — | `_0007` | 3 → 4 | 1 | 66,827,232 + 281,633 = **67,108,865** | 66,827,232 | 67,707,860 | exact (control) |
| Z64 | 64 | 0 / — | `_0008` | 4 → 5 | 1 | 203,653 + 281,633 = 485,286 | **209,715,200** (`z.tgz/zeros.bin`) | 1,083,008 | exact |

Recorded, not predicted: each accepted job's localized `job.jar` directory 285,729 B; NM local dir 16,384 → 52,067,574 → 120,737,114 →
(O64, O64r unchanged) → 155,577,710 → (O32 unchanged) → 224,247,242 → 435,268,313 B; HDFS `du -s /` 8 → 51,543,601 → 119,583,473 →
(unchanged ×2) → 154,067,545 → (unchanged) → 222,107,379 → 223,521,732 B. The rejected clients log
`JobSubmitter: Cleaning up the staging area …/job_1796321792821_0003` (`run1/cluster/O64.client.log`). At the end the RM lists 5
applications (0001, 0002, 0005, 0007, 0008, all FINISHED; `run1/cluster/apps-final.txt`) and staging holds exactly those 5 job dirs
(`run1/cluster/staging-final.txt`). The NM private cache (`usercache/jason92/filecache/10–23`) holds every accepted job's copies side by side
(`run1/cluster/nm-local-final.txt`).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. One test, ten arm lines, every `sumBytes` equals its table value, the knob reached the job configuration
   (`readLimit` = L) [observed: `run1/unit/cachelim-lines.txt`]; controls O64@0 and O128@0 accepted with stagedLength = sumBytes [observed].
2. **Readings** — nothing unusual; every cell matches B2f / A3 exactly.
3. **Matched row** — **U5**: "every arm matches B2f and A3" — at L = 16 / 64 / 128 the at-boundary arm stages exactly L MiB and the
   over-by-one arm is rejected with "(Max: L MB)", top frame `LimitChecker#addFile`, and 0 bytes staged [observed: same file].
4. **Excluded rows** — U0/U1: all arms ran, sums exact, controls accepted in full. **U2 (Refuted)**: no over arm accepted; all four stage 0.
   U3: every message and top frame is the target check's. U4: every at/under arm accepted with stagedLength = sumBytes. U6: U5 fits.
5. **Observed vs. inferred** — inferred: that the check's private `totalSizeBytes` equals the test's `sumBytes` [inferred: the
   accept/reject split lands exactly between sumBytes = L × 1048576 and + 1 at three values of L, which fixes the operand to the byte].
6. **Deviations and gaps** — none from the frozen runbook. Gap as named in B2d: no NodeManager in this tier.
7. **Core question** — the largest accepted staged total follows the knob exactly (16 / 64 / 128 MiB), one more byte is refused before
   any copy, and with L = 0 the same sets stage 64 MiB + 1 and 128 MiB + 1: the constraint caps the staged bytes at L MiB.

**Conclusion (unit):** U5 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid. Four daemons up (`run1/cluster/cluster-run.log`, "daemons:" line); every accepted job "completed successfully"
   [observed: `<arm>.client.log`]; staged `job.jar` = J = 281,633 in every accepted job [observed: `readings.tsv`, `<arm>.staging-ls.txt`];
   control O0 exit 0 with staged 67,108,865 and NM 67,108,865 − J [observed].
2. **Readings** — every cell matches A7. The over-limit submissions consumed a job ID (`_0003`, `_0004`, `_0006`) from the RM's
   `getNewApplication` but never submitted an application [observed: `apps-final.txt` has no 0003/0004/0006].
3. **Matched row** — **K5**: "U64…O0 match A7 and Z64 matches A7 (unpacked `zeros.bin` on the NM > L MiB)" — staged counted
   50,613,281 / 67,108,864 / 0 / 0 / 33,554,432 / 0 / 67,108,865; NM counted equal to the staged resource bytes (job jar excluded) for
   every accepted arm and 0 for every rejected one; Z64 accepted with 485,286 B counted and 209,715,200 B unpacked on the NM
   [observed: `readings.tsv`, re-derived from `*.staging-ls.txt` and `*.nm-new`].
4. **Excluded rows** — K0/K1: daemons up, jobs succeeded, J exact, control in full. **K2 (Refuted)**: no over arm exited 0 or left a
   staging dir, app or NM copy. K3: the three rejections carry the message with "(Max: 64MB)" / "(Max: 64MB)" / "(Max: 32MB)".
   K4: at/under arms accepted with exact bytes. K6: Z64 does show the unpacked copy (209,715,200 > 67,108,864). K7: K5 fits.
5. **Observed vs. inferred** — inferred: that the client-side check (not another path) refused O64/O64r/O32 [inferred: the
   message text is unique to `:594-597`, `JobSubmitter` cleaned the staging area, and the unit tier observed the same message from
   `LimitChecker#addFile`]. That the NM copies are "this job's" rests on new-path diffs, observed.
6. **Deviations and gaps** — none from the frozen runbook.
7. **Core question** — the stored per-job resource bytes in staging and in the NM cache follow the knob (accepted maximum = 32 MiB
   at L = 32, 64 MiB at L = 64, and 64 MiB + 1 byte only at L = 0); an over-limit job puts nothing on HDFS or the NM. The NM disk
   used for an archive's unpacked content is not bounded (200 MiB from a 199 KiB archive at L = 64 MiB): the cap holds on the
   stored form and is bypassed by archive expansion, as the trace predicted (A3.6).

**Conclusion (cluster):** K5 — **Confirmed — caps only on some paths (bypass)**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.mapreduce.TestCacheLimitMbProbe.txt` (1 test, 0 failures) and the 22 lines of `run1/unit/cachelim-lines.txt` (10 `CACHELIM-FILE`, JVM, 10 arms, DONE). Cluster: `cluster-run.log` bring-up lines rc=0 and the four daemons; `completed successfully` grepped in the five accepted client logs; `leftover-after-stop.txt` empty. |
| 2. Readings | yes | Cluster numbers recomputed independently of `readings.tsv`: staged counted bytes summed from `<arm>.staging-ls.txt` (`files/`, `archives/`, `job.jar` entries) = 50,613,281 / 67,108,864 / 33,554,432 / 67,108,865 / 485,286; NM private-cache new files from `<arm>.nm-new` (no `.crc`) = 50,331,648 [f1,f2,f3] / 66,827,231 [fA,f1,f2,f3] / 33,272,799 [fA,f1] / 66,827,232 [fO,f1,f2,f3] / 209,715,200 [zeros.bin]; the three rejected arms have no new staging dir and no new NM file. |
| 3. Matched row | yes | U5 and K5 re-applied cell by cell. Boundary: each at-boundary arm accepted, each +1 arm refused, at five (L, set) pairs over two tiers. |
| 4. Excluded rows | yes | The refuting rows U2/K2 need an over arm accepted or leaving bytes; none does. Unique messages: `grep -h exceeded *.client.log` gives 2 × "(Max: 64MB)" and 1 × "(Max: 32MB)", nothing else. |
| 5. Observed vs. inferred | yes | The operand inference is pinned to the byte by the at/over pairs; the cluster refusal path by message + `Cleaning up the staging area` + the unit tier's top frame. |
| 6. Deviations and gaps | yes | None; the arms ran in the A6 order (`cluster-run.log` "=== arm" lines). |
| 7. Core question | yes | Both tiers: usage follows the constraint (accepted maximum = L MiB at every L > 0, uncapped at L = 0) and the disallow branch is observed. The cluster bypass (archive expansion) is a measured part of K5, decided as its Effect wording before the run (A8). |

### 5.2 Run 2?

**No** (2026-12-03). Every cell at both tiers matches exactly, the conclusion rests on observed byte counts and messages, and the
result neither refutes the case nor confirms an unexpected bypass (the archive bypass was the trace's own prediction and is filed as
the frozen K5 wording).

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` (unit) and
`caps only on some paths (bypass)` (cluster), which counts as `caps`.

**Claim tested (B1):** with `mapreduce.job.cache.limit.max-resources-mb = L > 0`, a job whose localization resources sum to more
than `L × 1048576` bytes is rejected at submission with "This job has exceeded the maximum size of submitted resources (Max: L MB)."
and leaves zero bytes of them in staging and on NodeManager local dirs; a job at or under that sum is accepted and stages/localizes
exactly that sum (stored form); with `L = 0` the over-limit job is accepted. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U5 = B2g row 1 with the A2 arms) | caps | run 1 + self-check | 2026-12-03 |
| Cluster | **Confirmed** (K5 = B3g row 1 with Z64) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-03 |

**Controls:** L = 0 accepted the same over-limit sets in full (unit 67,108,865 and 134,217,729 B staged; cluster 67,108,865 B staged and
67,108,865 − J localized). Sibling limits held at 0.

**Outcome-class reason:** estimate `positive`; the staged and localized stored bytes follow L exactly at both tiers (`caps`), with the
archive-expansion bypass recorded at the cluster tier → true positive.

**Findings beyond the verdict (doc candidates; check JIRA first):**
- The cap is on the stored (compressed) size: a 203,653 B `-archives` tarball passed a 64 MiB limit and put 209,715,200 B on the NM
  local dir (≈ 1,030×). The `mapred-default.xml` description does not say archives are counted compressed.
- The cap is per job, per submission: the NM private cache kept every accepted job's copies of the same local files side by side
  (f1 four times, 16 MiB each; `nm-local-final.txt`), since each job stages to a new path. NM-wide use is governed only by
  `yarn.nodemanager.localizer.cache.target-size-mb`.
- A refused submission still allocates an application ID at the RM (`getNewApplication` precedes the check), visible as gaps in
  job numbering; harmless.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc75:/mydata/s4/NODE-LOCK` taken 11:10:05 MST, released 11:22:46 MST; `DRIVER-jingsong-h49.pid` removed after the driver had
exited (PID 1074454 gone). Daemons stopped by `cluster-run.sh` with `--daemon stop` (`leftover-after-stop.txt` empty; "after teardown: [0
daemons]"); checked afterwards: no Java, NameNode/DataNode/RM/NM/MRAppMaster/YarnChild or harness process on `pc75`, none of ports
9000/9870/9864/9866/9867/8088/8030–8033/8040/8042/13562 listening, no mounts. Unit: MiniDFSCluster shut down in `@AfterClass`, no surefire JVM
left, `unit-data` removed by the script. Deleted on the node: the distribution copy, source copy, HDFS/NM data, NM logs, resources and
the per-arm NM listings (kept: `logs/`, `harness/`, `conf/`, 1.7 MB). Other cases' folders under `/mydata/s4/` and
`/mydata/jingsong-s4/` (and `DRIVER-jingsong-c207.pid`) were not touched. No process was started on the session machine besides
`ssh`/`scp` and bounded polling loops, all finished.
