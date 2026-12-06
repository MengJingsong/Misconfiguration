# yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous — stage-4 results  <!-- file: results/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous.md -->

> **Case:** [`yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous.md) (Jingsong's queue, order 62; `ContainerImpl.java:1101`, `if (diagnostics.length() > diagnosticsMaxSize)` in `ContainerImpl.addDiagnostics`)
>
> **Status:** verdict filed (2026-12-06): run 1 done at both tiers, self-checked; no run 2. Unit **Confirmed — caps** (row U4); cluster **Not confirmed — undetermined** (row K6: the frozen NM-heap bands of the 1,000,000 and 10,000,000 arms missed by one retained heartbeat copy per container)
>
> **Outcome class:** **weak true positive** — stage-3 estimate `positive`; the unit tier settles `caps`, the cluster tier does not settle the effect ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2–A4, A6–A8, A9 and A10; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o62/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize--autonomous.md` carries the dated amendments
A1–A10 and section D (edited in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version
frozen before run 1, `run1/case.FROZEN-A9.md` and `run1/case.FROZEN-A10.md` the versions after the runbook-defect fixes).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-05 outside the repository (not yet committed; repository HEAD `96f6d84e3`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `75f9ec480e0a5e4e4d9fa5a18ea76dd14f908a15ffcc03116c70f01dc1668b54` (`run1/case-as-filed.md`). **Frozen (after A1–A8, 2026-12-05 15:40:24 MST = 17:40:24 EST, before any reading): sha256 `d296da1278a7677c19e352c3de990cdad90fb1da99e04a83fc4b2eeaec04e4bd`** (`run1/case.FROZEN.md`). After the runbook-defect fixes A9 (15:43 MST) and A10 (15:47 MST): sha256 `bb1fb63d39e3834cea93c9cdf7bb3f533eb73790ff7b9abf6bb9fa76926e4804` (`run1/case.FROZEN-A9.md`) and `78db51b4dfd72904ddb15a14b6a2a3195c565c8b91f7edcdb04739dadc324e76` (`run1/case.FROZEN-A10.md`). Section D was added after the run, so the case file now differs from the A10 copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `805fe289ef5c09bd85050abbd246da9b61cd33b1fdcc2019b9a44eb3ebada0d7`, identical after A9 and A10 (both sit above B2f/B3f); of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `05308c3bfd31ee91b22ada854aba5692cad86d36786f9620c1951a41670fefa3`. |
| **Harness** | `harness/` (not committed; copied to the run folder; md5 prefixes): `TestContainerDiagMethods.java.part` (B2 + A2, `65208bcb`; inserted into the copy's `TestContainer.java`, then `04950e69`), `unit-run.sh` (`6d2fdaa9`), `capsim.py` (JDK 8 `StringBuilder` growth simulator for A3/A7, `1e3f627c`), `cluster-run.sh` (B3 + A5/A6, `6ee5b056`), `fail70k.sh` (`1e61ceab`), `parse_containers.py` (`70ec8784`), `jhat-query.sh` (`8995d64a`), `KA.java` (`8045ed38`), `driver.sh`, `amend.py` (wrote A1–A8). Instrument checks before run 1 (15:40–15:44 MST): `unit-run.sh --compile-only` BUILD SUCCESS (15:40:43); all shell scripts `bash -n` clean, Python `py_compile` clean; **jhat known answer**: a JVM holding a `StringBuilder` of 1000 single-char appends then `delete(0, 400)` reported `count=600 capacity=1150`, and `jhat-query.sh --ka` on its `jmap -dump:live` returned `KA\|600\|1150` (`run1/instrument/jhat-ka.oql.txt`); the 1150 also checks `capsim.py`'s growth rule (16 → 34 → … → 1150). |
| **Tiers and values** | Unit: `TestContainer` `WrappedContainer` with `RETRY_FOREVER`, 2000 failures with a 500-char message, M = 1000 / 10000 / default (unset) / 1,000,000, plus a `NEVER_RETRY` control; one surefire JVM per arm, `-Xmx2g -XX:+UseSerialGC`. Cluster: one RM + one NM (`-Xms2g -Xmx2g`, ParallelGC, recovery on), distributed shell with 8 retry-forever containers failing with 70,000 bytes of stderr (65,536-byte tail), key = 10000 (default) / 1,000,000 / 10,000,000, 15 min each. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: NM heap held by `ContainerImpl.diagnostics`; the operand is a char count, 2 B per char plus the never-shrunk backing array. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met (unit) / Partly → Met (cluster, A6) | B2b 1000 / 10000 / 1,000,000; B3b had only 10000 and 10,000,000 — A6 adds 1,000,000. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A6) | B2d made the reflected capacity required and added D_C (live `[C` bytes around a trim); B3d's histogram made robust to transient copies (minimum of five) and the optional heap dump made the direct reading of the capped object (jhat OQL). |
| A. Core question | usage driven to the limit and past it | Met | Unit 1,172,000 chars appended per arm (> 1,000,000); cluster ~66,000 per failure, ≥ 152 failures in 15 min at 10,000,000. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | `≈`/"~" replaced by exact operand values (unit), capacity bands from the JDK 8 growth rule, and heap bands; the overshoot from array doubling and the retained copies are counted (A2, A5–A7). |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid, positive-control, limit-not-reached and catch-all rows with an order and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | L = M exactly after more than M chars appended; oldest attempt removed, newest kept (unit); jhat `count` = M (cluster). |
| B. Logic | alternative explanations and their controls | Met | 1,000,000 (unit) and 10,000,000 (cluster) not-binding controls; default arm; `NEVER_RETRY` (unit); RM PID excluded (`VM.command_line`). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | `-am install` into the shared `~/.m2`, `start-dfs.sh`/`start-yarn.sh` (no SSH to localhost), `-shell_command` whose redirections would hit only `exit 1`, the client's 600 s timeout, and 8 × 1024 MB + AM > 8192 MB were fixed. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | P made distinct per attempt; sampling times, histogram rule, dump and kill steps, duration fixed. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc82` (`node1.jason92-326665`): distribution present, JDK 8 `1.8.0_514` with `jcmd`/`jmap`/`jhat`, Maven 3.6.3, `~/.m2` 3.4.2, 657 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports 8030–8033/8040/8042/8088/45454 free; lock taken 15:32:20 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit ≤ 2.4 MB per arm in a 2 GB heap; cluster ≤ ~322 MB retained + transients in a 2 GB NM heap (A5); 8 × 10 MB heartbeat payload < the 128 MiB `ipc.maximum.data.length`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ContainerImpl.java:158-159` (timestamp format), `:175-176`, `:235-240`, `:311`, `:866-875` (`cloneAndGetContainerStatus`), `:1097-1110` (`addDiagnostics`, check `:1101`, `delete` `:1102`), `:1666`, `:1696-1700`, `:2122`; `ContainerLaunch.java:686-797` (exit message and stderr tail); `DefaultContainerExecutor.java:366-384`; `NMLeveldbStateStoreService.java:545-558`; `NodeStatusUpdaterImpl.java:596-627` (statuses rebuilt each heartbeat; only completed ones kept); `TestContainer.java:1013-1073`, `:1298-1465`; `ApplicationMaster.java:1522-1533`; `Client.java:591`; `YarnConfiguration.java:1487-1494`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, surefire argLine property checked from inside | A1 (2026-12-05) | `-am install` would overwrite the shared `~/.m2`. |
| 2 | One JVM per unit arm; distinct P per attempt; reflected capacity required; D_C heap reading; default and `NEVER_RETRY` arms | A2 | The capped object's real heap is its never-shrunk array, which the length does not show. |
| 3 | Exact operand values and capacity/heap bands from the JDK 8 growth rule; `NEVER_RETRY` adds the message twice (L = 1052) | A3, A7 | `≈` is not decidable; B2f's "~2·(M+600)+2" made a band; the control's double append is in the source (`:1666`, `:1700`). |
| 4 | Complete B2g/B3g with order, verdict and Effect | A4, A8 | Every outcome needs a row; Effect fixed before readings. |
| 5 | Cluster on the node: distribution copy, no HDFS, `--daemon`, NM 2 g, NM 16384 MB / 16 vcores | A5 | No SSH to localhost; 8 × 1024 + 1024 MB > 8192 MB; transient copies at 10,000,000 could OOM a 1 g NM. |
| 6 | `-shell_script` instead of `-shell_command`; client `-timeout`; third key value 1,000,000; min-of-five histograms; heap dump + jhat | A6 | AM redirections follow the command text; default client timeout 600 s kills the app; three values needed; heartbeat and state-store copies are transient but large. |
| 7 | B3h `NEVER_RETRY` cluster run | Not run (A6) | Covered exactly by the unit control; a completed container leaves the REST list when its app finishes. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier, nodemanager module tests from `~/.m2`, online); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `96f6d84e3` → `$R/src` (`run1/copy-source.log`) |
| Case-file version / harness | as filed `75f9ec48…` + A1–A8 (frozen `d296da12…`) + A9 (`bb1fb63d…`) + A10 (`78db51b4…`) / harness not committed (md5s in §1; after A9 `TestContainerDiagMethods.java.part` `7e348b6d`, after A10 `cluster-run.sh` `dcfb555d`) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc82:/mydata/jingsong-s4/yarn.nodemanager.container-diagnostics-maximum-size-addDiagnostics-diagnosticsMaxSize-run1/logs/` (gzipped; bulk data deleted) |

`$R` below is that run folder.

## 3. Runbook defects

1. **Unit tier, B2d heap instrument (A9).** First unit attempt (15:41:09–15:42:54 MST, `run1/unit-attempt1/`): every operand and
   capacity reading was as predicted, but D_C of the four retry arms read 0.24–0.44 MB below the band (M = 1000: −439,776 B, a value
   a trim cannot produce; `run1/unit-attempt1/diag-summary.txt`), while the `NEVER_RETRY` arm (one printed line) read exactly the
   predicted 2112 B. Cause: the 2000 per-attempt `DIAG` lines were still in surefire's stdout pump during the histograms (about
   1,200 extra live `char[]` between "before" and "after"). Fix (A9, 15:43 MST, before the restart; claim, bands and rows unchanged,
   B2f–B2h hash unchanged): readings kept in arrays and printed after the heap readings, flush + 3 s pause, a second "before"
   histogram as the instrument's null reading. The unit tier restarted from its beginning (all five arms, 15:43:15–15:45:16 MST).
   The first attempt's readings are not used.
2. **Cluster tier, B3c command (A10).** First cluster attempt (RM/NM up 15:42:54, app submitted 15:44:09, stopped 15:46:13 MST;
   `$R/logs/cluster-attempt1/`): only one shell container ran. The AM renames the staged `-shell_script` file once per container;
   on the local file system the second rename throws `FileNotFoundException` and the AM released containers 3–9 ("Not able to add
   suffix (.bat/.sh) to the shell script filename", AM stderr). Fix (A10, 15:47 MST; claim, bands and rows unchanged, B3f–B3h hash
   unchanged): the same script run with `-shell_command "bash $R/harness/fail70k.sh"`. The cluster tier restarted from its beginning
   (RM and NM restarted, all data directories deleted, 15:46:38 MST). The first attempt's readings are not used.

## 4. Run 1

**Scope:** both tiers, all arms. Detached driver `harness/driver.sh` (PID 2464540 in `/mydata/s4/DRIVER-jingsong-h62.pid`; ran unit
attempt 1 and cluster attempt 1, stopped at 15:46 MST for defect 2), the unit restart (PID 2475282 in
`/mydata/s4/DRIVER-jingsong-h62-unit2.pid`, 15:43:15–15:45:16 MST) and the cluster restart (session leader PID 2490246, re-recorded in
`DRIVER-jingsong-h62.pid`; 15:46:38–16:39:34 MST, `cluster-run rc=0` in `run1/driver.log`); all three PIDs checked gone and both PID
files removed. The session that started the run was stopped by the API usage limit while it waited; the cluster tier had already
finished on its own (log end 16:39:34 MST, every reading present), so nothing was re-run — the next session read the node's files
(22:40 MST), found no process of ours, and evaluated them. **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`,
`run1/cluster/cluster-run.log`. Analysis helpers written after the run (not instruments of any reading): `harness/unit-verify.py`
(checks every `DIAG` line against A3), `harness/jhat-holders.sh` and `harness/jhat-root.sh` (referrer chains of large `char[]` /
`String`s in the dumps).

### 4.1 Readings

**Unit tier** — every arm `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit/testDiag*.txt`); every JVM `maxMemory=2075918336`, GC
`Copy+MarkSweepCompact`, Java `1.8.0_514`, args `[-Xmx2g, -XX:+UseSerialGC]` (`DIAG-JVM` lines). Values from
`run1/unit/diag-summary.txt` (`DIAGSUM`) and `run1/unit/unit-verify.txt` (all 2000 per-attempt lines, `run1/unit/diag-lines.txt.gz`).

| Arm | `diagnosticsMaxSize` | attempts | L ≠ min(M, 586 n) | L > M | first n with L = M | final L | final cap (predicted) | last cap change | final state | suffix / P₁ gone | D_C (predicted ± 16,384) | Dnull |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| M1000 | 1000 | 2000 | 0 | 0 | 2 | 1000 | 2350 (2350) | 3 | RUNNING | yes / yes | 2184 (4704) | −96 |
| M10000 | 10000 | 2000 | 0 | 0 | 18 | 10000 | 18,814 (18,814) | 17 | RUNNING | yes / yes | 35,112 (37,632) | −96 |
| default (key unset) | 10000 | 2000 | 0 | 0 | 18 | 10000 | 18,814 (18,814) | 17 | RUNNING | yes / yes | 37,528 (37,632) | −96 |
| M1000000 | 1,000,000 | 2000 | 0 | 0 | 1707 | 1,000,000 | 1,204,222 (1,204,222) | 1028 | RUNNING | yes / yes | 2,401,616 (2,408,448) | −96 |
| NEVER_RETRY | 1,000,000 | 1 | — | 0 | — | 1052 (1052) | 1054 (1054) | 1 | EXITED_WITH_FAILURE | yes / — | 2056 (2112) | 0 |

The default arm equals the M10000 arm attempt by attempt (`unit-verify.txt`). Capacity steps: 586 → 1174 → 2350 (M1000), … → 18,814
(M10000), … → 1,204,222 (M1000000), the JDK 8 doubling sequence `capsim.py` predicted. D_C(1,000,000)/D_C(10000) = 68.4.

**Cluster tier** — every arm: NM `-XX:InitialHeapSize=2147483648 -XX:MaxHeapSize=2147483648 -XX:+UseParallelGC`, `VM.command_line`
names `NodeManager`, effective key at `:8042/conf` = the arm's value; `OutOfMemoryError` count 0 in the NM `.out` and `.log`; leftover
processes after stop: none (`run1/cluster/cluster-run.log`, `leftover-after-stop.txt`). 8 shell containers listed in the first sample
(t = 34–35 s) of every arm. Values from `run1/cluster/samples.csv`, `histo.csv` (all histograms), `disk-relaunch.csv`,
`jhat-M*.oql.txt`; histogram heads in `run1/cluster/histo-top/`.

| Arm (key) | samples × 8 containers | L > M | first sample with L = M (all 8) | L ≠ M after that | relaunches (NM log, 15 min) | jhat `count` / `diagnosticsMaxSize` (8 shell containers) | jhat `value.length` (band) | baseline min `[C` | D(5 min) / D(10) / D(15) | `nm-recovery` at 15 min |
|---|---|---|---|---|---|---|---|---|---|---|
| 10000 | 30 × 8 | 0 | t = 34 s | 0 | 6546 | 10000 / 10000 | 131,774 ([75,600, 152,002]) | 4,344,880 | 3,193,056 / 3,198,048 / 3,210,840 | ~1.1 MB |
| 1,000,000 | 30 × 8 | 0 | t = 35 s | 0 | 6523 | 1,000,000 / 1,000,000 | 2,108,414 ([1,065,600, 2,132,002]) | 4,345,152 | 50,643,656 / 50,625,992 / 50,635,808 | 4.4 MB |
| 10,000,000 | 30 × 8 | 0 | t = 213 s | 0 | 4858 | 10,000,000 / 10,000,000 | 16,867,326 ([10,065,600, 20,132,002]) | 4,346,528 | 371,162,984 / 430,872,040 / 430,878,696 | 40.3 MB |

The AM container (`_000001`) had `count` 0, `value.length` 16 in every dump. Growth before the plateau at 10,000,000 was 65,886 chars
per failure (e.g. 1,647,150 = 25 × 65,886 at t = 34 s); one sample read n × 65,886 + 125, i.e. between the executor's 125-char message
and the 60 + 65,701 that follow. With that order of chunks (125, 60, 65,701) `capsim.py` gives final capacities **131,774 /
2,108,414 / 16,867,326** — exactly the three jhat values.

Band checks (A7): D(10000, 15) = 3.21 MB ≤ 10 MB ✓; |D(10000, 15) − D(10000, 10)| = 12,792 B ✓; |D(1,000,000, 15) − D(1,000,000, 10)| =
9,816 B ✓; **D(1,000,000, 15) − D(10000, 15) = 47,424,968 B = 47.42 MB, band [10.6, 36.9] ✗**; **D(10,000,000, 15) − D(10000, 15) =
427,667,856 B = 427.67 MB, band [150.6, 328.9] ✗**.

**Where the extra heap is** (dumps at t = 15 min, `run1/cluster/holders-M1000000.oql.txt`, `root-M1000000.oql.txt`,
`root-M10000000.oql.txt`): besides the 8 builders' arrays, each dump holds exactly 8 `String`s of length M (1,000,000 / 10,000,000),
one per running shell container, each referenced by a `ContainerStatusProto` / `ContainerStatusPBImpl` in the container-status list of
a `NodeStatusPBImpl` inside a **`NodeHeartbeatRequestPBImpl`** — at 1,000,000 with no heap referrer (a GC root: the heartbeat thread's
local variable, held across its sleep), at 10,000,000 referenced from an in-flight `RetryInvocationHandler$Call`. So the NM retains one
copy of every running container's trimmed diagnostics in the last heartbeat request, on top of the builder. Accounting per container
2·cap + 16 + (2·M + 40): 8 × that is 2.27 / 49.73 / 429.88 MB, so the predicted differences become 47.46 MB (measured 47.42) and
427.61 MB (measured 427.67). This copy is bounded by M too.

Secondary (not criteria): after the kill, D = 2.90 / 34.53 / 135.72 MB (the completed containers' builders stay in heap for a while,
the heartbeat copies are gone); the 10,000,000 arm's t = 5 min minimum (371.2 MB) sits 59.7 MB (≈ 3 × 20 MB) below its later
readings (430.9 MB) — the five readings at t = 5 min spread 375.5–455.4 MB, so the composition of the held heartbeat request varied;
not explained further. Disk: `nm-recovery` 1.1 / 4.4 / 40.3 MB.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Five arms in their own JVMs with the argLine applied; `diagnosticsMaxSize` equals the arm's M (10000 for the
   default arm); the explicit arms' L sequences differ; Dnull −96 / 0 B [observed: surefire reports, `DIAG-JVM`/`DIAG-BEGIN` lines,
   `diag-summary.txt`].
2. **Readings** — nothing unusual after the A9 restart.
3. **Matched row** — **U4**: L_n = min(M, 586 n) for all 2000 attempts of every retry arm; first at M at 2 / 18 / 1707; no L > M; final
   state RUNNING; newest message kept, first removed; final capacities inside [M + 526, 2(M + 526) + 2] and equal to the exact
   predictions, no change after attempt first-at-M + 1; D_C within ±16,384 B of 2·cap; default = 10000; control L = 1052 in
   `EXITED_WITH_FAILURE` [observed: `unit-verify.txt`, `diag-summary.txt`].
4. **Excluded rows** — U0 (valid as above); U1 (the 1,000,000 arm reached L = 1,000,000 at attempt 1707; no retry arm left RUNNING);
   **U2 (Refuted)**: no L > M; **U3 (Refuted)**: capacities in band and fixed after the plateau, D_C(1,000,000) = 68 × D_C(10000).
5. **Observed vs. inferred** — all observed: the operand, the builder's capacity by reflection, and live `char[]` bytes freed by
   trimming that builder. Inferred only that nothing else in the test retains a copy (source, A2); D_C ≈ 2·cap supports it.
6. **Deviations and gaps** — A9 restart (§3).
7. **Core question** — the key caps the retained diagnostics: after every append exactly min(M, appended) chars remain, and the heap
   held is the never-shrunk array, between M + 526 and 2(M + 526) chars (2.4 MB at 1,000,000, 37.6 KB at the default).

**Conclusion (unit):** U4 — **Confirmed — caps**.

**Cluster tier**

1. **Validity** — valid (K0 does not apply): NM and RM up, no OOM, effective key correct, 8 shell containers from the first sample,
   every heap reading and dump present.
2. **Readings** — one unpredicted object: the retained last heartbeat request holding one length-M copy per running container (4.1).
3. **Matched row** — **K6** (anything else). The operand bands, the jhat bands, the 10000 bands and both flatness bands hold, but the
   frozen NM-heap bands of the 1,000,000 and 10,000,000 arms are missed (47.42 MB > 36.9; 427.67 MB > 328.9). K4 needs every A7 band;
   K5 needs every band of the 10000 and 1,000,000 arms. A7 counted the heartbeat copies as transient (A5, A6), which the dumps show is
   wrong for the last request.
4. **Excluded rows** — K0 (valid); K1 (the 10,000,000 arm grew to 10,000,000 and D rose 427 MB); **K2 (Refuted)**: no sample with
   L > M in 720 container samples; **K3 (Refuted)**: at 10000 D(15) − D(5) = 17,784 B and D(15) = 3.21 MB; every `value.length` in
   band; K4/K5: the 1,000,000 heap band missed.
5. **Observed vs. inferred** — observed: L per container every 30 s, live `char[]` after full GCs, per-container `count` and backing
   array length and the holders of the extra strings in the dumps. Inferred: that the 1,000,000-arm root is the heartbeat thread's
   stack (no heap referrer; source `NodeStatusUpdaterImpl`, not re-read here).
6. **Deviations and gaps** — A10 restart (§3); the run's session was interrupted after the tier finished (§4 scope), no effect on any
   reading.
7. **Core question** — in the NM the operand is capped exactly (L = M from the moment the appended text passes M, 6,500 failures per
   arm), the builder's array follows the key (131,774 / 2,108,414 / 16,867,326 chars), and the retained heap per running container is
   2·cap + 2·M bytes — 0.28 / 6.2 / 53.7 MB at 10000 / 1,000,000 / 10,000,000. Usage follows the key and stops growing at the cap; only
   the frozen band, which left out the heartbeat copy, is missed.

**Conclusion (cluster):** K6 — **Not confirmed — undetermined**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the five surefire summaries and `DIAG-JVM`/`DIAG-BEGIN` lines; `cluster-run.log` flags, `/conf` values, OOM counts 0, `leftover-after-stop.txt` empty; first-sample rows of `samples.csv` (8 shell containers each arm). |
| 2. Readings | yes | Recomputed from `histo.csv`: minima 7,555,720 / 54,980,960 / 435,225,224 at t = 15 min against baselines 4,344,880 / 4,345,152 / 4,346,528; jhat lines in `jhat-M*.oql.txt`; `samples.csv` re-scanned (0 rows with L > M; 0 rows with L ≠ M after the first L = M). |
| 3. Matched row | yes | U4 re-applied band by band from `unit-verify.txt` and `diag-summary.txt`. K6: re-applied A8 in order; the two heap differences (47.42, 427.67 MB) are outside the frozen bands, so K4/K5 cannot apply; K2/K3 do not apply. |
| 4. Excluded rows | yes | No refuting reading at either tier. |
| 5. Observed vs. inferred | yes | The holder chains in `holders-M1000000.oql.txt`, `root-M1000000.oql.txt`, `root-M10000000.oql.txt` (8 strings of length M each, all under a `NodeHeartbeatRequestPBImpl`) re-read; the accounting matches both misses to within 0.06 MB. |
| 6. Deviations and gaps | yes | A9/A10 changed the instrument and the command only, before each restart; the B2f–B2h and B3f–B3h hashes are unchanged. |
| 7. Core question | yes | Unit: capped exactly with exact capacities. Cluster: capped operand and object; the verdict stays Not confirmed because the frozen heap band was missed, not because usage failed to follow the key. |

### 5.2 Run 2?

**No** (2026-12-06). A run 2 would reproduce the same readings (the unit values are exact; the cluster heap is explained to within
0.06 MB by objects seen in the dumps); the miss is in the frozen band, not in the data, so a repeat cannot change the row.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** — unit Confirmed (effect `caps`); cluster Not confirmed
(K6), so the class comes from the unit tier alone (rule of 2026-10-29).

**Claim tested (B1):** for a container whose diagnostics keep growing, the NM-held diagnostics length stays ≤
`yarn.nodemanager.container-diagnostics-maximum-size` after every append, so the NM heap retained for diagnostics is bounded by
≈ containers × 2 B × O(max), rising with the key (within the factor-two band of the array doubling, A3) until the appended volume runs
out. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U4) | caps | run 1 (after A9 restart) + self-check | 2026-12-05 |
| Cluster | **Not confirmed** (K6) | undetermined | run 1 (after A10 restart) + self-check | 2026-12-06 |

**Outcome-class reason:** estimate `positive`; the unit tier shows L = min(M, appended) exactly and a retained array of 2·cap bytes
that follows M; the cluster tier caps the operand and the builder exactly but misses its frozen heap bands → weak true positive.

**Owner call:** the cluster miss comes from one object the audit counted as transient: the NM keeps the last `NodeHeartbeatRequest`,
which holds a copy of every running container's (trimmed, ≤ M) diagnostics. With it counted, both differences match to within 0.06 MB
and every other cluster band holds, so the cluster tier would be **Confirmed — caps** (K4) and the class **true positive**.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- Per running container the NM holds about **2·cap + 2·M bytes**, not 2·M: the `StringBuilder` never shrinks after `delete`
  (capacity up to 2·(M + largest message)), and the last heartbeat request keeps a second copy. At 10,000,000 that is 53.7 MB per
  container (430 MB for 8); every NM heartbeat then carries 8 × 10 MB of diagnostics to the RM, close to the 128 MiB
  `ipc.maximum.data.length` limit (passed at 14 such containers on one node).
- Each `addDiagnostics` writes `diagnostics.toString()` to the recovery store, i.e. the whole (≤ M) string up to three times per
  failure (6,500 failures per 15 min here), and the REST container list returns all of it (80 MB JSON at 10,000,000).
- Distributed shell `-shell_script` with more than one container fails on a local `fs.defaultFS`: the AM renames the staged script
  once per container and the second rename throws (`ApplicationMaster.java:1440-1460`, `:1568-1576`); on HDFS the failed rename only
  returns `false`.
- A `NEVER_RETRY` container that fails gets its exit message twice (`ContainerImpl.java:1666`, `:1700`).

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05, MST)

Node lock `pc82:/mydata/s4/NODE-LOCK` taken 15:32:20, released 22:41:56. Driver PIDs 2464540 (killed at the A10 stop, 15:46), 2475282
(exited 15:45:16) and 2490246 (exited 16:39:34) checked gone; `DRIVER-jingsong-h62.pid` and `DRIVER-jingsong-h62-unit2.pid` removed.
Daemons stopped by `cluster-run.sh` (the NodeManager needed the daemon script's `kill -9` after 5 s; `leftover-after-stop.txt`
empty). Checked afterwards (22:41): no Java, Hadoop, jhat, driver or container process of ours on `pc82`, none of ports
8030–8033/8040/8042/8088/45454/7001–7003 listening. Deleted on the node: distribution copy, source copy, heap dumps, NM recovery/local/log
dirs, tmp, `dshome`, PID dir (kept: `logs/` gzipped, `harness/`, `conf/`; 9.6 MB). Other run folders on `pc82` were not touched.
Nothing was started on the session machine besides `ssh`/`scp` and bounded polling loops, all finished.
