# mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous — stage-4 results  <!-- file: results/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous.md -->

> **Case:** [`mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous.md) (Jingsong's queue, order 48; `JobResourceUploader.java:590`, `if (fileSizeBytes > currentMaxSizeOfFileBytes)` in `LimitChecker.addFile`; enforcement `:605-606`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers (unit tier restarted once after A10/A11, §3), self-checked; no run 2. Unit **Confirmed — caps only on some paths (bypass)** (row U-C); cluster **Confirmed — caps only on some paths (bypass)** (row K-C)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` (with the recorded directory/archive bypass) at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4/A10 and A8/A9; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o48/`: `run1/` holds the small logs copied off the node, `harness/` the instruments; the case file
(`mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous.md` in the same folder) carries the
dated amendments A1–A11 and section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-03 outside the repository (repository HEAD `0f7d5f4b8`); as filed, sha256 `55794eb46bf207a7c229a5f8d23bd3e408d78755af43e9b2650c72e68c374e1e` (copy `run1/case-as-filed.md`). **Frozen version 1 (A1–A9, 2026-12-03 11:00:28 MST = 13:00:28 EST, before any reading): sha256 `d7ede2ee83bdac2d13f856f8b61052f2eb70c1de82f47a25faad2051e5f50099`** (`run1/case-amended.FROZEN.md`) — the version the cluster tier ran under. **Frozen version 2 (+ A10, A11, 11:04 MST, after unit attempt 1, before the unit restart): sha256 `3f9d43a51f7be6466c72914e6eaf80fb069d7839b0981178cf36fe99e63d2890`** (`run1/case-amended.FROZEN-v2.md`) — the version the restarted unit tier ran under. v1 and v2 differ only in A10/A11 and two "Amended" markers in B2d/B2f; B3 text is identical. Section D was added after the runs. |
| **Harness** | `harness/` (not committed; copied to `$R/harness`): `TestSingleResourceLimitProbe.java` (B2 + A2 + A11, md5 `867b4234`; attempt 1 ran `TestSingleResourceLimitProbe-v1.java`, `2646bbcd`), `unit-run.sh` (`03740667`), `cluster-run.sh` (B3 + A5–A8, `b29d3f68`), `driver.sh` (`0784f8de`). Instrument checks before run 1 (11:02:15–11:02:50 MST): `unit-run.sh --compile-only` → `copy-source.sh` + `mvn -B test-compile` BUILD SUCCESS; `cluster-run.sh --setup-check` → site files written, `Hadoop 3.4.2`, tests jar 1,663,670 B (`run1/driver.log`, `run1/unit-attempt1/unit-run.log`). |
| **Tiers and values** | Unit: L = 0 / 1 / 64 MiB, 12 cases U1a–U6 (sparse local files, MiniDFSCluster 1 DN, `uploadResources` on a recording `JobResourceUploader`). Cluster: pseudo-distributed NN + DN + RM + NM, SleepJob `-m 1 -r 0 -mt 30000`, L = 0 / 64 / 255 / 256 MiB (A7), arms warm-up, C1–C10 with random files of 66060288 / 67108864 / 67108865 / 268435456 B, a 4 × 48 MiB directory and a 0.5 MB zip of 512 MiB zeros. |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-12-03); A10/A11 added at the unit restart (§3). |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: bytes of each submitted file on the HDFS staging dir and the NM local dirs. |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met (A7) | Unit B2b 0 / 1 / 64. Cluster B3b had only 64 and 0; A7 adds 255 and 256 (C9, C10) so the threshold is seen to move with L. |
| A. Core question | real resource measured, not only the counter | Met | `staged` content summary and DataNode `dfsUsed` (unit); WebHDFS staging size, `du -sb` of NM local dirs, RM app count (cluster). Gap named in B3d: `currentMaxSizeOfFileBytes` itself is only seen in the unit tier (recorded `getLen`). |
| A. Core question | usage driven to the limit and past it | Met | One-byte boundary pairs (U1b/U1c, U2b/U2c, C2/C3) and far-over arms (256 MiB at L = 64). |
| A. Core question | positive control (negative estimate) | n/a (positive estimate) | Still present: U3 and C5 (L = 0, same 256 MiB file), C7 (`-D …=0`). |
| B. Logic | steps say what they establish | Met | B2g/B2h, B3g/B3h. |
| B. Logic | prediction in numbers | Partly → Met (A3, A8) | B2f exact except the DN-used "few KiB" and B3f's "≈"; A3/A8 give exact values or ranges. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A9) | Added: boundary row, invalid-run row, scope-only rows, catch-all, and the Effect wording (bypass when the predicted directory/archive overshoot shows). |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met | The single-resource IOException (`:607-608`) is the disallow branch, read in each rejected arm with its `Max:` value. |
| B. Logic | alternative explanations and controls | Met | Sibling keys at 0 (printed per case, A2); U3/C5 control; one-byte pairs. |
| C. Specific | a human can follow it from intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving | Partly → Met (A1, A5, A6) | `-am install` into the shared `~/.m2`, `start-dfs.sh`/`start-yarn.sh` (no SSH to localhost), `zip` (absent), a 1 s `hdfs dfs -du` sampler (JVM per sample) had to be replaced. |
| C. Specific | exact values, commands, stop conditions | Partly → Met (A2, A6, A7) | Fixed case order, per-case output line, sampler cadence and cap, job timeout, idle wait. |
| D. Runnable | prerequisites exist or listed | Met | `pc82` (`node1.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, 657 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 10:56:26 MST. |
| D. Runnable | workload arithmetic | Met | Unit ≈ 1 GB written to MiniDFS; cluster ≈ 1.7 GB NM local + 0.6 GB inputs, < 10 GiB. `debug-delay-sec` raised to 3600 (A5) because the run is longer than 600 s. |
| D. Runnable | citations spot-checked | Met | `systems/hadoop/source` (`git status` clean): `JobResourceUploader.java:70-73` (ctor), `:132-139`, `:174`, `:198` (`checkLocalizationLimits` call; the file says `:197`, off by one), `:204-212`, `:493-532`, `:556-557`, `:560-572`, `:583-611` (**`:590`**, **`:605-606`**), `:618-650`, `:675-677`, `:718` (only other `getFileStatus` caller, shared cache); `MRJobConfig.java:1272-1274`; `JobSubmitter.java:259-264`; `mapred-default.xml:1371-1372, 2191-2199`; `MapredTestDriver.java:92`; `GenericOptionsParser.validateFiles` (directories accepted); `FSDownload.unpack` (`.zip` archive streamed into `FileUtil.unZip`, packed file not kept). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property | A1 | Never install into the shared `~/.m2`; `-DargLine` is ignored. |
| 2 | Fixed case order, per-case printed line instead of asserts, printed sibling keys, DN `getDfsUsed()` instead of NN `getUsed()` | A2 | All cases run; heartbeat lag. |
| 3 | Exact unit predictions | A3 | "few KiB" and "= file size" made decidable. |
| 4 | Complete unit conclusions rows and the Effect wording | A4 | Every outcome needs a row. |
| 5 | Daemons by `--daemon`, distribution copy, `debug-delay-sec=3600`, AM heap | A5 | No SSH to localhost; deletion inside the run. |
| 6 | Python zip, WebHDFS sampler, NM `du`, app `finalStatus` | A6 | No `zip`; a JVM per sample is too slow. |
| 7 | C9 (L = 256) and C10 (L = 255) | A7 | Three knob values > 0 at the cluster tier. |
| 8 | Cluster ranges | A8 | "≈" made decidable. |
| 9 | Complete cluster conclusions rows | A9 | Every outcome needs a row. |
| 10 | Estimate could say that each localized file gets a `.crc` side file (1/128 of its size) on NM disk, outside the cap | Left for stage 3 (found in run 1, §8) | Documentation point. |
| 11 | Citation `:197` → `:198` for the `checkLocalizationLimits` call | Left for stage 3 | Not load-bearing. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon/client log lines UTC) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `0f7d5f4b8` → `$R/src` |
| Case-file commit / harness | stage-3 file outside the repo (as-filed sha256 `55794eb4…`) + A1–A9 (v1 `d7ede2ee…`) + A10–A11 (v2 `3f9d43a5…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc82:/mydata/jingsong-s4/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes-run1/` (`logs/`, `nm-logs/`, `conf/`, `harness/`; 3.6 MB; bulk deleted) |

## 3. Runbook defects

Unit attempt 1 (11:02:53–11:03:13 MST, `run1/unit-attempt1/s4u-lines.txt`) ran all 12 cases; every over-limit and at-limit cell
matched A3, but two U3 cells missed:

1. **Prediction mistake (A3, U3 `recordedMax`).** A3 predicted the largest file size; attempt 1 read `recordedMax` = 0 with no
   recorded lengths. With L = 0, `hasLimits()` is false and `checkLocalizationLimits` returns before `explorePath`
   (`JobResourceUploader.java:498-500`, stated in the case's own A3.3); the overridden `getFileStatus` is otherwise reached only from
   the disabled shared-cache path (`:718`). The mistake is in the prediction, derivable from the source without any reading, but it
   was **noticed from attempt 1's reading**. Fix: **A10** (U3 `recordedMax` = 0, lengths empty).
2. **Instrument defect (A2, `dnUsedDelta`).** U3 read 268,419,073 B against [268,435,456, 271,185,346]: exactly 2,113,549 B
   (= U1a's 1,056,774 + U1b's 1,056,775) below the expected 270,532,622, because the harness deleted each case's submitDir and the
   DataNode removed those blocks asynchronously inside U3's window. Fix: **A11** (submitDirs kept).

Neither fix changes B1's claim or a conclusions row; the unit tier restarted from its beginning under v2 (11:12:04–11:12:24 MST). The
cluster tier ran without defects.

## 4. Run 1

**Scope:** unit tier, 12 cases (restart); cluster tier, warm-up + C1–C10. One detached driver (`harness/driver.sh`, PID 2140713,
recorded in `/mydata/s4/DRIVER-jingsong-h48.pid`, exited by itself at 11:11:41 MST) ran unit attempt 1 and the cluster tier; the
unit restart ran in the foreground. **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`.

### 4.1 Readings

**Unit tier** (restart) — surefire `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit/org.apache.hadoop.mapreduce.TestSingleResourceLimitProbe.txt`),
JVM `maxMemory=1908932608` (`S4U-JVM`). Every `S4U-CONF` line reads `0,0,L`. All values from `run1/unit/s4u-lines.txt`
(the harness writes `;` for `,` inside the message).

| Case | L (MiB) | file bytes | ok | recordedMax | recorded lengths | staged | dnUsedDelta | message (Max / violating file) | A3/A10 |
|---|---|---|---|---|---|---|---|---|---|
| U1a | 1 | 1,048,575 | true | 1,048,575 | 1048575 | 1,048,575 | 1,056,774 | — | holds |
| U1b | 1 | 1,048,576 | true | 1,048,576 | 1048576 | 1,048,576 | 1,056,775 | — | holds |
| U1c | 1 | 1,048,577 | **false** | 1,048,577 | 1048577 | **0** | **0** | `Max: 1MB`, `u1c.bin` | holds |
| U2a | 64 | 67,108,863 | true | 67,108,863 | 67108863 | 67,108,863 | 67,633,158 | — | holds |
| U2b | 64 | 67,108,864 | true | 67,108,864 | 67108864 | 67,108,864 | 67,633,159 | — | holds |
| U2c | 64 | 67,108,865 | **false** | 67,108,865 | 67108865 | **0** | **0** | `Max: 64MB`, `u2c.bin` | holds |
| U2d | 64 | 268,435,456 | **false** | 268,435,456 | 268435456 | **0** | **0** | `Max: 64MB`, `big.bin` | holds |
| U3 (control) | 0 | 268,435,456 | true | 0 | (none) | **268,435,456** | 270,532,622 | — | holds |
| U4a | 64 | 68,157,440 then 1,048,576 | **false** | 68,157,440 | 68157440 | **0** | **0** | `Max: 64MB`, `m65.bin` | holds |
| U4b | 64 | 1,048,576 then 68,157,440 | **false** | 68,157,440 | 1048576, 68157440 | **0** | **0** | `Max: 64MB`, `m65.bin` | holds |
| U5 (scope) | 64 | dir, 4 × 50,331,648 | true | 50,331,648 | 4 × 50331648 (1 dir) | **201,326,592** | 202,899,484 | — | holds |
| U6 | 64 | hdfs:// 268,435,456 | **false** | 268,435,456 | 268435456 | **0** | **0** | `Max: 64MB`, `hdfs://…/res/big.bin` | holds |

**Cluster tier** — daemons NameNode, DataNode, ResourceManager, NodeManager up (`run1/cluster/jps-after-start.txt`); every row from
`run1/cluster/readings.csv`, staging maxima re-derived from `run1/cluster/<case>.staging.tsv` (0.5 s WebHDFS samples, 95–102 per
success arm, 8 per rejected arm). P (`zeros.zip`) = 521,934 B (`run1/cluster/res-ls.txt`). Times MST from `cluster-run.log`.

| Arm | L (site / job) | resource (bytes) | exit | Δapps | app final | max staging | ΔNM local | client error | A8 |
|---|---|---|---|---|---|---|---|---|---|
| warm-up | 0 | none | 0 | +1 | SUCCEEDED | 2,253,218 | 2,358,644 | — | in range |
| C1 | 64 | f63 66,060,288 | 0 | +1 | SUCCEEDED | 68,315,415 | 68,913,707 | — | in range |
| C2 | 64 | f64 67,108,864 | 0 | +1 | SUCCEEDED | 69,363,991 | 69,970,305 | — | in range |
| C3 | 64 | f64p1 67,108,865 | **255** | **0** | — | **0** | −16,393 | `Max: 64MB, Violating resource: file:…/res/f64p1` | in range |
| C4 | 64 | f256 268,435,456 | **255** | **0** | — | **0** | 0 | `Max: 64MB, … /res/f256` | in range |
| C5 (control) | 0 | f256 | 0 | +1 | SUCCEEDED | **270,690,587** | **272,886,172** | — | in range |
| C6 (scope) | 64 | dir48 4 × 50,331,648 | 0 | +1 | SUCCEEDED | 203,581,711 | 205,240,742 | — | in range |
| C7 (scope) | 64 / `-D …=0` | f256 | 0 | +1 | SUCCEEDED | 270,690,591 | 272,869,777 | — | in range |
| C8 (scope) | 64 | zeros.zip 521,934 packed | 0 | +1 | SUCCEEDED | 2,777,130 | **539,212,249** | — | in range |
| C9 | 256 | f256 | 0 | +1 | SUCCEEDED | 270,690,590 | 272,869,777 | — | in range |
| C10 | 255 | f256 | **255** | **0** | — | **0** | −16,397 | `Max: 255MB, … /res/f256` | in range |

NM file cache after the run (`run1/cluster/nm-filecache-ls.txt`): entries 10–16 hold f63, f64, f256, dir48/f0–f3, f256,
`zeros.zip/z.bin` (536,870,912 B unpacked) and f256 — one per successful arm; **no `f64p1` and no entry for C4/C10**. Each localized
file has a `.crc` side file (e.g. `.f256.crc` 2,097,160 B). The RM lists 8 applications, all FINISHED/SUCCEEDED
(`run1/cluster/rm-apps-final.json`); the rejected arms consumed application IDs 0004, 0005, 0011 without submitting. Each rejected
client logged `Cleaning up the staging area …/job_…` before the exception (`run1/cluster/C3.err`, `C4.err`, `C10.err`).
The two −16 KB NM deltas are appcache shrinkage of an earlier container (sub-dir readings in `readings.csv`), inside the ±1 MiB range.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. 12 `S4U` lines, `S4U-CONF` 0/0/L in each [observed: `run1/unit/s4u-lines.txt`]; control U3 staged 268,435,456 B [observed].
2. **Readings** — nothing unusual after the restart; every A3/A10 cell holds (checked by script and by eye, §5).
3. **Matched row** — **U-C**: every over-limit case (U1c, U2c, U2d, U4a, U4b, U6) threw the single-resource IOException naming the
   over-limit file with `Max: L MB`, staged 0 B and added 0 B to the DataNode; every at/under-limit case succeeded with `staged` =
   its size, including both exact-limit cases U1b (1,048,576) and U2b (67,108,864); U3 staged 268,435,456 [observed]. U5 staged
   201,326,592 B (3 × L) with each file < L, the predicted directory overshoot → Effect `caps only on some paths (bypass)` (A4).
4. **Excluded rows** — U-R: no over-limit case succeeded or staged a byte; both U4 orders rejected. U-B: U1b and U2b succeeded.
   U-I: U3 valid, every message is the single-resource message, CONF lines correct, 12 lines. U-S: U5 matched A3. U-N: U-C fits.
5. **Observed vs. inferred** — inferred: that `recordedMax` equals `currentMaxSizeOfFileBytes` at the throw [inferred: the
   recorded lengths are the exact `getLen` values passed to `addFile` (`:628, :636`), and the throw names the file whose length is
   the recorded maximum]. Everything else is observed.
6. **Deviations and gaps** — the restart (§3). Gap as in B2d: no NodeManager at this tier.
7. **Core question** — the knob caps the bytes a submission puts on the staging filesystem, per file: the threshold moves with L
   (1 MiB: 1,048,576 passes, 1,048,577 rejected; 64 MiB: 67,108,864 passes, 67,108,865 rejected), and the disallow branch fires
   before any copy (0 B staged). The cap is per file, not per resource (U5).

**Conclusion (unit):** U-C — **Confirmed — caps only on some paths (bypass)** (directory resource).

**Cluster tier**

1. **Validity** — valid. Four daemons up; warm-up and C5 SUCCEEDED, C5 moved staging by 270.7 MB and NM local by 272.9 MB
   [observed: `readings.csv`, `C5.staging.tsv`]; the site-file L reached the client (error text `Max: 64MB` / `Max: 255MB`) [observed].
2. **Readings** — success-arm staging maxima exceed the file by 2.25 MB (job jar 1,663,670 B + job.xml/splits) and NM deltas by
   2.8–4.5 MB (job jar in appcache + `.crc` side file), inside A8 [observed: `nm-filecache-ls.txt`, `nm-appcache-du.txt`].
3. **Matched row** — **K-C**: C3, C4, C10 rejected at the client (exit 255, single-resource message naming the file, Δapps 0, staging
   max 0, |ΔNM| ≤ 16,397 B); C1, C2, C9 succeeded with staging and NM deltas of file size + 2–4.5 MB; C5 likewise. The threshold
   follows L: at L = 64, 67,108,864 B passes and 67,108,865 B is refused; at L = 256 the 268,435,456-B file passes and at L = 255 it is
   refused [observed]. C6 (201 MB from a directory at L = 64) and C8 (539 MB on NM disk from a 0.5 MB archive at L = 64) show the
   predicted overshoots → Effect `caps only on some paths (bypass)` (A9).
4. **Excluded rows** — K-R: no rejected arm submitted, staged or localized anything (filecache has no `f64p1` or extra `f256`). K-B:
   C2 and C9 (exactly L MiB) succeeded. K-I: warm-up and C5 valid, every rejection has the single-resource message, daemons up. K-S:
   C6, C7, C8 within A8. K-N: K-C fits.
5. **Observed vs. inferred** — inferred: that nothing of a rejected job reached a NodeManager [inferred from Δapps = 0, no new app
   in the RM list, no filecache entry and |ΔNM| ≤ 16 KB; corroborated by `Cleaning up the staging area` in each `.err`].
6. **Deviations and gaps** — none from the frozen runbook. Gap as in B3d: `currentMaxSizeOfFileBytes` is read only through the
   message.
7. **Core question** — the key caps the per-file bytes a MapReduce submission puts on HDFS staging and NodeManager disk: refused
   files leave no bytes, accepted files never exceed L MiB each, and the cut-off moves with L (64 vs 255/256). It does not cap a
   directory resource's total (3 × L) or an archive's unpacked size (8 × L from a 0.5 MB file), and a job can lift it with `-D …=0` (C7).

**Conclusion (cluster):** K-C — **Confirmed — caps only on some paths (bypass)** (directory and archive resources).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.mapreduce.TestSingleResourceLimitProbe.txt` (1 test, 0 failures), `run1/unit/s4u-lines.txt` (12 `S4U`, 12 `S4U-CONF`, `S4U-END`); `run1/cluster/jps-after-start.txt` (NN, DN, RM, NM); `rm-apps-final.json` (8 apps, all SUCCEEDED). |
| 2. Readings | yes | Unit cells re-checked by a script against A3/A10 (all 12 "holds") and by eye. Cluster staging maxima re-derived from each raw `<case>.staging.tsv` (not the CSV): identical to `readings.csv`; every arm "in range" for A8. |
| 3. Matched row | yes | U-C and K-C re-applied cell by cell; `C3.err`, `C4.err`, `C10.err` re-read: `IOException: This job has exceeded the maximum size of a single submitted resource (Max: 64MB / 64MB / 255MB, Violating resource: file:…/res/f64p1 / f256 / f256)` after `Cleaning up the staging area`. `nm-filecache-ls.txt` re-read: 7 resource entries (10–16), matching the 7 successful resource arms. |
| 4. Excluded rows | yes | K-R/U-R need a byte staged or localized for a rejected file: all zero; K-B/U-B need an exact-limit rejection: none. |
| 5. Observed vs. inferred | yes | The two inferences are each backed by independent observed readings (recorded lengths + message; RM list + filecache + `du`). |
| 6. Deviations and gaps | yes, with the restart recorded | The unit restart is §3; attempt 1's readings are kept in `run1/unit-attempt1/` and are not used for the verdict. Cluster: none. |
| 7. Core question | yes | Usage (staged/localized bytes per file) follows L at both tiers; the disallow branch fired with the exact `Max:` of the arm. |

### 5.2 Run 2?

**No** (2026-12-03). Both tiers match their rows exactly, with one-byte boundary pairs at three limits, a control that moves usage,
and readings that are all observed byte counts; the result neither refutes the case nor rests on an inferred statement alone.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` (with the recorded
directory/archive bypass, which counts as `caps`) at both tiers.

**Claim tested (B1):** with `mapreduce.job.cache.limit.max-single-resource-mb = L > 0`, a submission with any file longer than
`L × 1048576` B fails at the client with the single-resource error and adds no bytes to HDFS staging or NodeManager local cache;
files ≤ `L × 1048576` B are accepted, so per-file staged/localized bytes are ≤ L MiB (directory and archive resources predicted to
exceed L); with L = 0 the same file is uploaded and localized. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U-C) | caps only on some paths (bypass) — directory resource | run 1 (restarted after A10/A11) + self-check | 2026-12-03 |
| Cluster | **Confirmed** (K-C) | caps only on some paths (bypass) — directory and archive resources | run 1 + self-check | 2026-12-03 |

**Positive control:** U3 / C5 (L = 0, the same 256 MiB file): staged 268,435,456 B; cluster staging max 270,690,587 B and NM
+272,886,172 B. C7 (site L = 64, job `-D …=0`) the same.

**Outcome-class reason:** estimate `positive`; both tiers show the per-file cap binding at the exact byte boundary and following L
(`caps`, bypass recorded) → true positive.

**Owner call (unit restart).** The unit tier was restarted after attempt 1 because of a prediction mistake (A10: U3's recorded maximum
is 0 when all limits are 0, as A3.3 of the case itself says) and an instrument defect (A11: async block deletions). A10 is source-derivable
but was noticed from attempt 1's reading. Read strictly, attempt 1 matches no row (U-N, Not confirmed) and the class would be
**undetermined** (unit Not confirmed, cluster Confirmed); every cell that bears on the cap (all over-limit and at-limit cases) was
identical in attempt 1 and the restart.

**Findings beyond the verdict (doc / upstream candidates; check JIRA first):**
- The cap is per file, not per resource: a `-files` directory of 4 × 48 MiB (192 MiB) passes L = 64 and puts 201 MB on staging and
  205 MB on NM disk; a 0.5 MB zip passes and unpacks to 512 MiB (8 × L) on the NM. `mapred-default.xml` says "a single resource",
  which a directory or archive is.
- A job can lift the limit with `-D mapreduce.job.cache.limit.max-single-resource-mb=0` unless the client host marks it final (C7).
- The NodeManager writes a `.crc` side file for every localized file (`.f256.crc` 2,097,160 B for 268,435,456 B, 1/128), outside
  the limit's accounting.
- A rejected submission still allocates an application ID from the RM (`getNewJobID`) and creates/deletes an empty staging dir.

**Feedback filed:** section D of the case file at `~/writeup-hadoop/out/o48/` (outside the repository; the repository's case file,
`_INDEX.md` and HANDOFF are not edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc82:/mydata/s4/NODE-LOCK` taken 10:56:26 MST, released 11:12:54 MST; `DRIVER-jingsong-h48.pid` removed after the driver
had exited (11:11:41). Daemons stopped by `cluster-run.sh` (`leftover-after-stop.txt` empty; the NodeManager needed the script's
built-in `kill -9` after 5 s). Checked afterwards: no NameNode/DataNode/RM/NM/MRAppMaster/YarnChild/surefire process and no Java
process of the user on `pc82`; none of ports 9000/9870/9864–9867/8030–8033/8040/8042/8088/13562 listening; no mounts. Deleted on the
node: the distribution copy, source copy (with MiniDFS data), resource files, HDFS and NM data, tmp, PIDs (kept: `logs/`, `nm-logs/`,
`conf/`, `harness/`, 3.6 MB). Old run data under `/mydata/s4/` and `/mydata/jingsong-cass-s4/` untouched.
