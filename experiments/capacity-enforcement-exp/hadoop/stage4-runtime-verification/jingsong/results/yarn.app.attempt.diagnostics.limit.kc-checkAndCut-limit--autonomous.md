# yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous — stage-4 results  <!-- file: results/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous.md -->

> **Case:** [`yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous.md) (Jingsong's queue, order 58; `BoundedAppender.java:107`, `if (messages.length() > limit)` in `BoundedAppender.checkAndCut`)
>
> **Status:** verdict filed (2026-12-05): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps only on some paths (bypass)** (row U2); cluster **Confirmed — caps only on some paths (bypass)** (row K4; claim (ii)'s heap ratio band missed)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps only on some paths (bypass)` (counted as `caps`) at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A1 and A4–A5 (unit), A8–A9 (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e as amended by A2–A3 and A6–A7; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o58/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous.md` carries the dated amendments A1–A9 and section D (edited
in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version frozen before run 1).
A previous stage-4 agent (2026-12-03) was stopped by a usage limit before freezing anything; it left only `run1/case-as-filed.md`
and empty `harness/`/`run1/` folders, and nothing on the node. This run starts from the audit.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-03 outside the repository (not committed; repository HEAD `6c4adb532`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `45507fc81c8074eb9058f357b87f94f7b23636cdc8a5a2a3cfc9f95cfbe76c0d` (`run1/case-as-filed.md`, identical to `case-stage3.md`). **Frozen (after A1–A9, 2026-12-05 14:40:55 MST = 16:40:55 EST, before any reading): sha256 `f9de464378a96f9ca67f7f8cc3e987363be910507bf8c12097691f8a2e38d562`** (`run1/case.FROZEN.md`). Section D was added after the run, so the case file now differs from that copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A4, B2g + A5): `48b3ee6917e49b4258a101992c99843e6118c1b7e5d6ba0b9e000d0c0914ca81`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A8, B3g + A9): `38732e7b5ca3505315e6c9d0f3f8d2bef6eaa47bf10f92fa5a34a9ef6dad2dde`; of B1 + A1 (`sed -n '/^\*\*B1\./,/^### B2/p'`): `55789e0630044d4b6152f3170b0554909d66cb0a5500d6ea31aa1dbadadc876c`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestDiagLimitProbe.java` (B2 + A3; md5 `6dafbc4d`), `unit-run.sh` (`2cfb9c96`), `BigDiagAM.java` (B3a verbatim; `cb54ee6d`), `cluster-run.sh` (B3 + A6/A7; `77d02751`), `driver.sh` (`348c4e30`), `amend.py` (wrote A1–A9; `d294d8a3`; re-applied to `run1/case-as-filed.md` it reproduces the frozen file byte for byte). Instrument checks before run 1 (14:41–14:42 MST, `logs/precheck-*.log` on the node): `unit-run.sh --compile-only` BUILD SUCCESS (copy-source + test-compile); `cluster-run.sh --setup-only`: distribution copy `Hadoop 3.4.2`, `BigDiagAM` compiled against the run's `yarn classpath` (1,052 characters), ports free; all scripts `bash -n` clean. Known-answer checks inside the run: the control L = 2,097,151 (no cut) and M = 0 baseline at each L in both tiers. |
| **Tiers and values** | Unit: `BoundedAppender` alone (part a) and a `MockRM` with `MemoryRMStateStore` per (L, M) (part b), L = 1 / 64 (default) / 1024 KC and the control 2,097,151 KC, M = 0 / 512 / 1024 / 65,536 / 1,048,576 characters, one surefire JVM. Cluster: one RM (`-Xms2g -Xmx2g`, Serial GC) + one NM, `FileSystemRMStateStore` on local disk, unmanaged AMs; disk part L = 64 (default) / 1 / 1024 / 16384 (control) × M = 0 / 32,768 / 1,048,576 / 8,388,608; heap part 40 apps per arm: A (L = 1, M = 1,048,576), B (L = 16384, M = 1,048,576), C (L = 1, M = 1,024). |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: characters of the attempt diagnostics (ASCII, so bytes) in the RM state-store record (disk), and RM heap. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 1 / 64 / 1024 (+ control); B3b 1 / 64 / 1024 / 16384. |
| A. Core question | real resource measured, not only the counter | Met | B3d: attempt-record file size on disk and `jmap -histo:live` `char[]` bytes; unit reads the stored protobuf size and the builder capacity, not only `length()`. |
| A. Core question | usage driven to the limit and past it | Met | M up to 1024 × Lc (unit), 8192 × Lc (cluster); equality cases M = Lc at three L values. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A4, A8) | B2f's parenthetical for L = 1024 was wrong for M ≤ 48,576 and the part-(a) header counts the total, not M (A4); `≈` replaced by exact values and bands. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A5, A9) | Added invalid, control-failed, partial-claim-(ii) and catch-all rows, an order and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Stored length = Lc + header (flat in M, moves with L); the header text `showing last Lc chars out of M` is the disallow branch's mark. |
| B. Logic | alternative explanations and their controls | Partly → Met (A1) | Claim (ii) named only the builder's array; the source shows a second retained full-size copy (the unregister event, `eventCausingFinalSaving`), so the 84 MB heap prediction would have been missed for a reason unrelated to the claim. Widened before any reading. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A2, A3, A6, A7) | `-am install` into the shared `~/.m2`; `MockAM.waitForState` does not exist; `yarn jar … Client` (the jar's main class is `UnmanagedAMLauncher`); the attempt REST view has no diagnostics field; `java` on the node is JDK 11. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A3, A7) | M = 0 per L in part (b); appId lookup, waits and timeouts, heap reading times. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc82` (`node1.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 657 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports 8088/8030–8033/8040–8042 free; lock taken 14:32:23 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Largest message 8 M characters (8 MB request, under the 128 MB `ipc.maximum.data.length`); heap arm B ≈ 250 MB in a 2 GB RM heap; disk < 100 MB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BoundedAppender.java:71-111, 134-141`; `RMAppAttemptImpl.java:187, 199, 203, 545-582, 772-782, 975-976, 1351-1356, 1370-1429, 1874-1886, 1902-1928, 2164-2178`; `RMAppImpl.java:143, 877-890, 1379-1381`; `DefaultAMSProcessor.java:452-463`; `FileSystemRMStateStore.java:486-499, 836-868, 944-951`; `UnmanagedAMLauncher.java:147, 201-234, 365-376, 460-468` and its `pom.xml:95-101`; `webapp/dao/AppInfo.java:181`. All as cited by the case, except the additions above. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Widen claim (ii): the finished attempt keeps the unregister event (full message) as well as the builder array | A1 (2026-12-05) | Source finding, before any reading; changes the heap prediction (×2). |
| 2 | Node paths, `copy-source.sh`, no `-am install` | A2 | `-am install` would overwrite the shared `~/.m2`. |
| 3 | M = 0 in part (b), `rm.waitForState`, explicit `MemoryRMStateStore`, `eventCausingFinalSaving` observable, output format | A3 | Not runnable as written / A1's observable. |
| 4 | Exact values for B2f; fix the L = 1024 parenthetical; header counts the total | A4 | `≈` is not decidable; a wording error independent of any reading. |
| 5 | Complete B2g/B3g with order, verdict and Effect | A5, A9 | Every outcome needs a row; Effect fixed before readings. |
| 6 | Cluster on the node: distribution copy, `--daemon`, RM heap via `YARN_RESOURCEMANAGER_OPTS`, JDK 8 AM | A6 | No SSH to localhost; default `java` is JDK 11. |
| 7 | Launch without `Client`, wildcard classpath, appId from the launcher log, attempt REST view dropped, heap reading times | A7 | Not runnable as written. |
| 8 | Bands for every `≈` (disk ±32 B; heap ±25 % and a B/A ratio) | A8 | `≈` is not decidable. |
| 9 | The int overflow of `kc * 1024` above 2,097,151 (A1 of the case) is not tested | Left for stage 3 | Outside the claim; noted in section D. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`), for surefire, the daemons, the AMs and `jmap`/`jcmd` |
| Build tool | Maven 3.6.3 (unit tier, RM module tests from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `6c4adb532` → `$R/src` |
| Case-file version / harness | as filed `45507fc8…` + A1–A9 (frozen `f9de4643…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB); state store `file://$R/rmstore` |
| Full logs | `pc82:/mydata/jingsong-s4/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit-run1/logs/` (gzipped; distribution, source and store deleted) |

`$R` = `/mydata/jingsong-s4/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit-run1`.

## 3. Runbook defects

None at either tier: every step ran as written in the amended file (A2–A3, A6–A7), first attempt.

Harness logging quirk (not a defect, readings unaffected): for the M = 0 records `grep -ac TAIL-END` prints `0` and exits 1, so
`cluster-run.sh`'s `|| echo 0` printed a second `0` and split those four rows of `disk.csv` over two lines (`…,98,0` / `0,none,0`:
tail count 0, no header, REST length 0).

## 4. Run 1

**Scope:** both tiers, all arms. Detached driver `harness/driver.sh` (PID 2431210 in `/mydata/s4/DRIVER-jingsong-h58.pid`; unit tier
14:42:28–14:43:04 MST, then the cluster tier 14:43:04–15:00:43 MST: disk part to 14:46:22, heap arms A 14:46:22–14:51:05, B –14:55:54, C –15:00:36). **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`,
`run1/cluster/cluster-run.log`.

### 4.1 Readings

**Unit tier** — surefire `Tests run: 2, Failures: 0, Errors: 0` (`run1/unit/TestDiagLimitProbe.txt`); `DIAG-JVM` `1.8.0_514`,
max heap 2,024,275,968 B; 16 `DIAG-A` and 20 `DIAG-B` lines (`run1/unit/diag-lines.txt`). The surefire output's 120 `Exception`
lines are DEBUG `doAs` stack traces (80) and `ExpiredTokenRemover` interrupts at `rm.stop()` (20) plus `PrivilegedExceptionAction`
names in DEBUG lines; none from the test.

Part (a), `BoundedAppender(L·1024)`, one append of M then 1,000 × 1,000 characters (`T = M + 1,000,000`):

| L | M | T | opLen | strLen | predicted strLen | capFirst | capEnd |
|---|---|---|---|---|---|---|---|
| 1 | 512 / 1024 / 65,536 / 1,048,576 | 1,000,512 … 2,048,576 | 1024 ×4 | 1098 ×4 | 1024 + 63 + 4 + 7 = 1098 | 512 / 1024 / 65,536 / 1,048,576 | 3026 / 2050 / 65,536 / 1,048,576 |
| 64 | same | same | 65,536 ×4 | 65,611 ×4 | 65,536 + 75 = 65,611 | 512 / 1024 / 65,536 / 1,048,576 | 96,894 / 131,326 / 131,074 / 1,048,576 |
| 1024 | 512 / 1024 | 1,000,512 / 1,001,024 | = T | = T | = T (not cut) | 512 / 1024 | 1,550,334 / 1,050,622 |
| 1024 | 65,536 / 1,048,576 | 1,065,536 / 2,048,576 | 1,048,576 ×2 | 1,048,653 ×2 | 1,048,576 + 77 | 65,536 / 1,048,576 | 2,097,214 / 2,097,154 |
| 2,097,151 (control) | all four | as above | = T ×4 | = T ×4 | = T | = M | as L = 1024 |

Part (b), a `MockRM` per (L, M), managed AM unregistering with a message of M characters (`storedBytes` minus the same L's M = 0
record: 387 / 382 / 387 / 387 B):

| L | M | liveLen | liveCap | attemptDiagLen | storedLen (predicted) | tail | storedBytes − base − storedLen | eventCausingFinalSaving | evLen |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 0 | 16 | 0 | 0 (0) | false (M < 8) | 0 | `RMAppAttemptUnregistrationEvent` | 0 |
| 1 | 512 / 1024 | 512 / 1024 | 512 / 1024 | 512 / 1024 | 512 / 1024 (same; 1024 = Lc not cut) | true | −4 / +1 | same | 512 / 1024 |
| 1 | 65,536 | 1024 | **65,536** | 1096 | **1096** (1096) | true | −4 | same | **65,536** |
| 1 | 1,048,576 | 1024 | **1,048,576** | 1098 | **1098** (1098) | true | −4 | same | **1,048,576** |
| 64 | 512 / 1024 / 65,536 | = M | = M | = M | = M (65,536 = Lc not cut) | true | +1 / +6 / +2 | same | = M |
| 64 | 1,048,576 | 65,536 | **1,048,576** | 65,611 | **65,611** (65,611) | true | +7 | same | **1,048,576** |
| 1024 | 512 … 1,048,576 | = M | = M | = M | = M (1,048,576 = Lc not cut) | true | +1 / +1 / +2 / +2 | same | = M |
| 2,097,151 | 512 … 1,048,576 | = M | = M | = M | = M | true | −5 / +1 / −3 / −3 | same | = M |

**Cluster tier** — every daemon start: RM `-XX:InitialHeapSize=2147483648 -XX:MaxHeapSize=2147483648 -XX:+UseSerialGC`, one RUNNING
node within 6–26 s; all 136 apps (16 disk, 3 × 40 heap) ended `FINISHED`/`SUCCEEDED` (`run1/cluster/cluster-run.log`,
`run1/cluster/disk.csv`, per-app launcher logs in `run1/cluster/apps.tgz`). Disk part (`run1/cluster/disk.csv`; `S0` = 98 B at every L):

| L | M | S (B) | ΔS = S − S0 | A8 prediction | header in record | `TAIL-END` | REST app `diagnostics` length (n) |
|---|---|---|---|---|---|---|---|
| 64 | 32,768 | 32,868 | 32,770 | 32,770 | none | 1 | 32,768 |
| 64 | 1,048,576 | 65,711 | **65,613** | 65,613 | `showing last 65536 chars out of 1048576` | 1 | 65,611 |
| 64 | 8,388,608 | 65,711 | **65,613** | 65,613 | `showing last 65536 chars out of 8388608` | 1 | 65,611 |
| 1 | 32,768 | 1,195 | 1,097 | 1,097 | `showing last 1024 chars out of 32768` | 1 | 1,096 |
| 1 | 1,048,576 | 1,197 | **1,099** | 1,099 | `showing last 1024 chars out of 1048576` | 1 | 1,098 |
| 1 | 8,388,608 | 1,197 | **1,099** | 1,099 | `showing last 1024 chars out of 8388608` | 1 | 1,098 |
| 1024 | 32,768 | 32,868 | 32,770 | 32,770 | none | 1 | 32,768 |
| 1024 | 1,048,576 | 1,048,676 | 1,048,578 | 1,048,578 (M = Lc, not cut) | none | 1 | 1,048,576 |
| 1024 | 8,388,608 | 1,048,753 | **1,048,655** | 1,048,655 | `showing last 1048576 chars out of 8388608` | 1 | 1,048,653 |
| 16384 (control) | 32,768 | 32,868 | 32,770 | 32,770 | none | 1 | 32,768 |
| 16384 (control) | 1,048,576 | 1,048,676 | 1,048,578 | 1,048,578 | none | 1 | 1,048,576 |
| 16384 (control) | 8,388,608 | 8,388,709 | **8,388,611** | 8,388,611 | none | 1 | 8,388,608 |

Every ΔS equals the A8 value to the byte. The RM's `ApplicationSummary` log line follows the same text (727 B at M = 0; 8,389,344 B for
L = 16384, M = 8,388,608; `run1/cluster/rm-summary-lengths.txt`). RM WARN/ERROR lines are start/stop noise only (SIGTERM, interrupted
threads, max-attempts 0 of unmanaged apps; `run1/cluster/rm-warn-error-summary.txt`).

Heap part (`run1/cluster/heap.csv`, `histo-*.top.txt`; `jmap -histo:live`, JDK 8):

| Arm | L | M | `[C` bytes H0 | `[C` bytes H1 | **D** | D / app | `[C` instances H1 | live `RMAppImpl` / `RMAppAttemptImpl` / `BoundedAppender` / `RMAppAttemptUnregistrationEvent` (H0 → H1) |
|---|---|---|---|---|---|---|---|---|
| A | 1 | 1,048,576 | 9,000,184 | 177,561,968 | **168,561,784** | 4,214,045 | 95,793 | 0 → 40 each |
| B | 16384 | 1,048,576 | 9,002,032 | 345,125,176 | **336,123,144** | 8,403,079 | 95,793 | 0 → 40 each |
| C | 1 | 1,024 | 9,001,560 | 10,017,776 | **1,016,216** | 25,405 | 95,984 | 0 → 40 each |

D_A = 168.6 MB (A8 band [126, 210] MB, prediction 167.8 MB); **D_B / D_A = 1.994 (A8 band [1.3, 1.7]: missed)**; D_C = 1.0 MB (< 5 MB).
Arm A holds 4,214,045 B per app = 2 × 2,097,168 B (two `char[1,048,576]`) + 19.7 KB; arm B 8,403,079 B = 4 × 2,097,168 B + 14.4 KB,
with the same number of `char[]` instances as arm A (95,793): two arrays per app that are about 1.1 K characters at L = 1 are
1,048,576 characters at L = 16384.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Both tests ran (2 tests, 0 failures); 16 + 20 lines; the control L = 2,097,151 has `storedLen = M` and `opLen = T` in every case [observed: `run1/unit/TestDiagLimitProbe.txt`, `diag-lines.txt`].
2. **Readings** — nothing unusual; the protobuf size differences sit at −5 … +7 B around `storedLen` (other fields vary by a few bytes), inside the ±8 B band.
3. **Matched row** — **U2**: every A4 length exact (opLen, strLen, storedLen, attemptDiagLen, liveLen, tail, bytes band), including the three equality cases (M = Lc not cut: the check is `>`); in the three cut cases `liveCap = M` (65,536; 1,048,576; 1,048,576) and `evLen = M` [observed: `diag-lines.txt`].
4. **Excluded rows** — U0: valid as above. **U1 (Refuted)**: no `opLen > Lc`; cut-case stored lengths 1096 / 1098 / 65,611 = Lc + header. U3/U4: both retained copies are full size in every cut case. U5: nothing unexplained.
5. **Observed vs. inferred** — all observed (lengths, capacities and the retained event read by reflection from the live objects; the stored record from the store).
6. **Deviations and gaps** — none. The unit tier observes the retained copies, not their heap bytes (that is the cluster's reading).
7. **Core question** — the key caps the attempt diagnostics and the stored record exactly at `L·1024` characters plus a 72–77-character header, and the record follows L; the attempt still holds the whole message twice (builder capacity M and the unregister event's string), whatever L is.

**Conclusion (unit):** U2 — **Confirmed — caps only on some paths (bypass)**.

**Cluster tier**

1. **Validity** — valid. 136 apps `FINISHED`/`SUCCEEDED`, every record present, the RM ran with a 2 GB Serial-GC heap, all six heap readings taken, live `RMAppImpl` +40 in each arm [observed: `cluster-run.log`, `disk.csv`, `heap.csv`].
2. **Readings** — disk exactly as predicted; heap arm B twice arm A instead of 1.5 times.
3. **Matched row** — **K4**: every A8 disk, content and REST value holds (ΔS = prediction to the byte, header present exactly when M > Lc, `TAIL-END` in every record, REST length = n); D_C = 1.0 MB < 5 MB; D_A = 168.6 MB ≥ 30 MB; but D_B / D_A = 1.994 is outside [1.3, 1.7] [observed: `disk.csv`, `heap.csv`].
4. **Excluded rows** — K0: valid. K1: the control's 8 M record is 8,388,611 B over S0, as predicted. **K2 (Refuted)**: at L = 1 and 64 the record stays at Lc + header for M up to 8,192 × Lc. K3: D_B / D_A out of band. K5: D_A = 168.6 MB, not < 10 MB. K6: K4 applies.
5. **Observed vs. inferred** — record sizes, contents and `char[]` bytes are observed. **Inferred:** which objects hold the arrays. Arm A's 2 × 2 MiB per app matches the two copies the unit tier observed (builder capacity, unregister event). Arm B's two further copies are inferred from the source: the app-level builder (`RMAppImpl.java:1380`) and the `ATTEMPT_FINISHED` event, whose message is `appAttempt.getDiagnostics()` (`RMAppAttemptImpl.java:1493-1495`) and which `RMAppImpl` keeps in its own never-reset `eventCausingFinalSaving` when the event arrives during `FINAL_SAVING` (`RMAppImpl.java:1303, 1385-1400`), as it can for an unmanaged AM, whose attempt finishes right after its own save. A1 named the first but not the second. The equal `char[]` instance counts in arms A and B fit this (same arrays, larger at L = 16384); no heap dump was taken.
6. **Deviations and gaps** — none from the amended runbook.
7. **Core question** — the key bounds the attempt record on disk exactly (1,099 B at L = 1 and 65,613 B at the default 64 for an 8 MB message; 8,388,611 B uncapped). The RM heap does not follow the key: 40 finished attempts with 1 M-character messages hold 168.6 MB at L = 1 (4.2 MB each, two full copies) against 1.0 MB for 1 K-character messages, and 336 MB when the cap does not bind.

**Conclusion (cluster):** K4 — **Confirmed — caps only on some paths (bypass)**; claim (ii)'s size missed (D_B / D_A).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `TestDiagLimitProbe.txt` (2 tests, 0 failures, 0 errors), the `DIAG-JVM` lines, the 16 `RM flags` / `RUNNING nodes 1` lines and the `40 of 40 FINISHED/SUCCEEDED` lines in `cluster-run.log`, and the end-state column of `disk.csv`. |
| 2. Readings | yes | Recomputed every A4 value from `diag-lines.txt` with a script (all exact; bytes differences −5 … +7) and every A8 disk value from `disk.csv` (all differences 0 B); D_A, D_B, D_C from `heap.csv` and the `[C` rows of `histo-*.top.txt` (same numbers). |
| 3. Matched row | yes | U2 and K4 re-applied row by row in the frozen order; K3 fails only on D_B / D_A. |
| 4. Excluded rows | yes | The refuting rows (U1, K2) need a stored length above Lc + header; none occurs at any (L, M). |
| 5. Observed vs. inferred | yes, with the inference named | The verdicts rest on observed record sizes and observed retained copies (unit); only the holder of arm B's extra arrays is inferred, and it does not change the row (K3 and K4 have the same Effect). |
| 6. Deviations and gaps | yes | No runbook defect; the CSV-row split of the M = 0 rows is a logging quirk (§3). |
| 7. Core question | yes | The key caps the stored attempt record exactly and it follows L; the RM heap follows the message size at every L. |

### 5.2 Run 2?

**No** (2026-12-05). The disk readings match the predictions to the byte at both tiers, the bypass (heap follows M) was observed at
both tiers, and the one miss (D_B / D_A) changes neither the row's Effect nor the outcome class. A run 2 or a heap dump would only
settle which object holds arm B's extra copies.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps only on some paths (bypass)`
(counted as `caps`) at the unit and the cluster tier.

**Claim tested (B1 + A1):** (i) the attempt's diagnostics, and the `diagnostics` field the RM writes to its state store, are
`min(M, kc·1024)` characters plus a header of at most 80 characters, so the attempt record grows with the key, not with M; (ii) the RM
heap retained per finished attempt follows M, not the key (about two full copies at every L, three when the cap does not bind).
"Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U2) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-05 |
| Cluster | **Confirmed** (K4; claim (ii)'s size missed: D_B / D_A = 1.99 against [1.3, 1.7]) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-05 |

**Outcome-class reason:** estimate `positive`; the stored attempt record is capped exactly at `L·1024` + header and follows L at both
tiers (1,099 B at L = 1 and 65,613 B at the default for an 8 MB message), while the RM heap follows M → true positive.

**Owner call (minor):** the cluster tier matched K4, a frozen *Confirmed* row whose claim-(ii) size band missed (four full copies per
app at L = 16384, not three). Read strictly (every A8 band required), the cluster tier would be *Not confirmed* and the class **weak true
positive**; the Effect and the disk result are the same either way.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- `RMAppAttemptImpl.eventCausingFinalSaving` (`:199, 1355`) is never cleared, so every finished attempt keeps its unregister event and
  the AM's full diagnostics string; together with the builder's backing array (`StringBuilder.delete` never shrinks it) a 1 M-character
  message costs about 4.2 MB of RM heap per attempt at any `limit.kc`, retained for up to `max-completed-applications` (default 1000)
  apps — about 4 GB for 1000 such apps, bounded only by `ipc.maximum.data.length` (128 MB per message).
- When the cap does not bind, two more full copies per app (inferred: `RMAppImpl.diagnostics` and `RMAppImpl.eventCausingFinalSaving`
  holding the `ATTEMPT_FINISHED` event, `RMAppImpl.java:1303, 1385-1400`).
- The `ApplicationSummary` log line carries the app diagnostics (8.4 MB per line for an 8 MB message at L = 16384).
- B2f's parenthetical for L = 1024 was wrong for M ≤ 48,576; the truncation header counts all characters ever appended, not the last
  message.
- Not tested: `kc · 1024` is an `int` product with no upper bound check (values above 2,097,151 overflow; case A1).

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

Node lock `pc82:/mydata/s4/NODE-LOCK` taken 14:32:23 MST, released 15:02:01 MST. Driver PID 2431210 exited at 15:00:43 MST (`driver
end`); `DRIVER-jingsong-h58.pid` removed. Daemons stopped by `cluster-run.sh` (`leftover-after-stop.txt` empty; its "java processes with
the run folder in their args: 5" counted the driver's own shell scripts, not Java). Checked afterwards: no Java, Hadoop or driver process
of ours on `pc82`, ports 8088/8030–8033/8040–8042 not listening. Deleted on the node: distribution copy, source copy, state store, NM
local and log dirs, tmp, AM classes (kept: `logs/` gzipped, `harness/`, `conf/`; 1.6 MB). Earlier run folders on `pc82` were not
touched. Nothing was started on the session machine besides `ssh`/`scp` and bounded polling loops, all finished.
