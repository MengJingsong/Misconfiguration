# yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize--autonomous — stage-4 results  <!-- file: results/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize--autonomous.md -->

> **Case:** [`yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize--autonomous.md) (Jingsong's queue, order 59; `Log4jWarningErrorMetricsAppender.java:411`, `if (purgeInformation.size() > mapTargetSize)` in `ErrorAndWarningsCleanup.cleanupMessages`)
>
> **Status:** verdict filed (2026-12-05): run 1 done at both tiers, self-checked; no run 2. Unit **Not confirmed — undetermined** (row U7); cluster **Confirmed — caps** (row K5)
>
> **Outcome class:** **undetermined** — stage-3 estimate `positive`; the unit tier did not settle the effect (Not confirmed, so no weak class), the cluster tier gives `caps` ([definition](../../../../stage4-runtime-verification/README.md#outcome-class)). Owner call in §8: read with the overshoot-sized hash table counted as part of bypass (a), the unit tier is U5 and the class **true positive**.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A1–A8 and A9; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o59/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize--autonomous.md` carries the dated amendments A1–A9 and section D (edited
in place; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version frozen before run 1,
`run1/case.FROZEN-A9.md` the version after the runbook-defect fix A9).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-05 outside the repository (not yet committed; repository HEAD `6c4adb532`, `systems/hadoop/source` last changed in `295d7138a`, its `git status` clean). As filed, sha256 `28dfa3b75924f29828143eb3d88237176461aab5a99e894968c8cd167bcbfc83` (`run1/case-as-filed.md`). **Frozen (after A1–A8, 2026-12-05 14:45:25 MST = 16:45:25 EST = 21:45:25 UTC, before any reading): sha256 `a12525e2df6f82409cd972c10ebf50292ca69a890d8d56f59f615415d3a8e977`** (`run1/case.FROZEN.md`, `run1/case.FROZEN.md.sha256`). After the runbook-defect fix A9 (14:50 MST; §3): sha256 `54ff9652c61949b8a4d48750c08210cabd303bc1b028bae835704d03b6810a3d` (`run1/case.FROZEN-A9.md`). Section D and a corrected start time in A9's text were added after the run, so the case file now differs from that copy there only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `837f752c28fe72ffed7fa92da3b830c14630e95efb657b2e96fea02ad86c2998`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `68a8c233ccf37638aa4bc8baa88ee1a3d3ab1e340725bc49307fc0503bf8b587` (`run1/frozen-tables.sha256`). Both identical after A9 (A9 sits above B2f). |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestEwmaCap.java` (B2 + A2, A9; md5 `ed987891`, before A9 `2480c0b5`), `unit-run.sh` (`14fc21a6`; first version `a5f19f08`, §3), `KillAbsent.java` (B3c + A6, `910dda4a`), `cluster-run.sh` (B3 + A5/A6, `e1b5ecb6`), `driver.sh` (`a046b79d`), `amend.py` (wrote A1–A8, `0c2d9ff0`). Instrument checks before run 1 (14:45 MST): `unit-run.sh --compile-only` BUILD SUCCESS (the test compiles against the module's package-private fields); `cluster-run.sh --setup-only` copied the distribution, wrote the configuration and compiled `KillAbsent.java` against `yarn classpath`; all shell scripts `bash -n` clean. Known-answer checks inside the run: the existing `TestLog4jWarningErrorMetricsAppender` (after the arms); the K = 0 baseline arm (unit) and the RM baseline histograms (cluster); the RM command line checked for `-Dhadoop.root.logger=INFO,RFA,EWMA`, `-Dyarn.ewma.maxUniqueMessages=<arm>` and `-Drm.audit.logger=WARN,EWMA,RMAUDIT`. |
| **Tiers and values** | Unit: `new Log4jWarningErrorMetricsAppender(3600, 86400, N)` with N = 10 / 250 (default) / 2000 / `Integer.MAX_VALUE / 2` (control), K = 50,000 distinct 210–216-char WARNs, baseline K = 0, and Test 2 (one message at 100,000 distinct seconds, N = 10); one surefire JVM per arm, default surefire heap. Cluster: one ResourceManager (`-Xmx1g`, `EWMA` on the root logger and on `RMAuditLogger`) per `yarn.ewma.maxUniqueMessages` = 250 (default) / 5000 / 1,000,000 (control), two floods of 100,000 `killApplication` calls on absent applications (one distinct audit WARN each), the second ≥ 310 s after the first. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: the daemon heap held by the appender's WARN/ERROR stores; the operand is a count of distinct messages with a per-entry byte size. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 10 / 250 / 2000 (+ uncapped control); B3b 250 (default) / 5000 / 1,000,000 (control). |
| A. Core question | real resource measured, not only the counter | Partly → Met (A2, A6) | B2d made the heap reading optional; A2 makes class-histogram live bytes (`Total` after a full GC, one JVM per arm) the unit heap instrument; A6 adds histogram `Total` deltas in the same RM. |
| A. Core question | usage driven to the limit and past it | Met | K = 50,000 ≥ 12 × 2 × 2000; 100,000 messages per flood ≥ 10 × 2 × 5000. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | B2f's "final = N" is wrong for the store left by the flood (it lies in [N, 2N] until a reader cuts it; A3); `≈` replaced by bands. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid, control-failed and catch-all rows, an order and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | The store = N (unit after the reader's cleanup; cluster after the periodic one) while K or 100,000 distinct messages were delivered (`rm-audit.log` count, A5). |
| B. Logic | alternative explanations and their controls | Met | Uncapped controls at both tiers; K = 0 and RM baselines; the audit file counts delivery; one JVM per unit arm. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | `-am install` into the shared `~/.m2` and `mvn package -Pdist` replaced for the node; B3c's two-phase premise corrected (A6: the `:198` trigger starts the 300 ms periodic chain at once). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | Arm order, reading points, histogram procedure, timeouts and the driver's output fixed. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc91` (`node0.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 666 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports 8030–8033/8088/8090 free; lock taken 14:40:07 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit control ≈ 50,000 × 0.7 KB ≈ 35 MB in a default surefire heap; cluster control 200,000 entries ≈ 150 MB in a 1 GB RM heap; 100,000 RPCs per flood. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `Log4jWarningErrorMetricsAppender.java:37` (2048), `:88-100` (stores, `lock`), `:109-111`/`:127-144` (constructors; `cleanupInterval = s × 1000` at `:138`), `:150-178` (`append`; truncation only with a throwable `:153-157`), `:180-211` (`updateMessageDetails`; trigger `:198-202`), `:320-328` (reader cleanup), `:358-360`/`:374-376` (setters), `:378-394` (`run`, reschedule `:390`), `:396-421` (check `:411`, cut `:412-418`), `:423-433`; `log4j.properties:208-212`, `:314-320`; `hadoop-functions.sh:904-905`, `:2736`; `ClientRMService.java:794-800`; `RMAuditLogger.java:469-475` (WARN); `YarnClientImpl.java:543-560`; `RMWebApp.java:78` (`/errors-and-warnings`). All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install` | A1 (2026-12-05) | `-am install` would overwrite the shared `~/.m2`. |
| 2 | One JVM per unit arm, warm-up, histogram live bytes as the heap instrument, a dedicated logger, Test 2 with an age purge | A2 | Shared-JVM deltas carry earlier objects (case notes, method lesson 1); the age purge shows that inner maps are not trimmed even when the message's older seconds are past the cutoff. |
| 3 | B2f: the store left by the flood lies in [N, 2N]; `= N` only after a reader's cleanup; bands for every `≈` | A3 | Follows from `:198` (the trigger fires only above 2N) with a 3600 s interval; not a reading. |
| 4 | Complete B2g/B3g with order, verdict and Effect | A4, A8 | Every outcome needs a row; Effect fixed before readings. |
| 5 | Cluster on the node: distribution copy, `--daemon`, `RMAUDIT` file to count delivered messages | A5 | No SSH to localhost; delivery must be counted, not assumed. |
| 6 | B3c: the first `:198` trigger starts the 300 ms periodic chain, so the "first 300 s" phase does not isolate the trigger path | A6 (text corrected; the two floods kept) | `run()` reschedules at `cleanupInterval` (`:390`), which log4j set to 300 ms. |
| 7 | B4/B2a: say that the JUnit 5 surefire provider must be downloadable (no `mvn -o` on a fresh `~/.m2`) | Left for stage 3 (seen in the run, §3) | Harness detail only. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-05 (node clock MST; session EST; daemon/surefire log lines UTC) |
| Node | `pc91` = `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 32 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier, module tests from `~/.m2`); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `6c4adb532` → `$R/src` |
| Case-file version / harness | as filed `28dfa3b7…` + A1–A8 (frozen `a12525e2…`) + A9 (`54ff9652…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc91:/mydata/jingsong-s4/yarn.ewma.maxUniqueMessages-cleanupMessages-mapTargetSize-run1/logs/` (gzipped; bulk data deleted) |

## 3. Runbook defects

1. **Unit tier, harness (not the case file).** First unit attempt (14:45:29–14:46:59 MST, `run1/unit-attempt1/`): every arm
   ended `BUILD FAILURE` with `ClassNotFoundException: org.apache.maven.surefire.junitplatform.JUnitPlatformProvider`
   (`run1/unit-attempt1/mvn-testBaseline.error.txt`): `unit-run.sh` ran `mvn -o` (offline), and the JUnit 5 surefire provider was
   not yet in `~/.m2`. A1 says `mvn -B test`; the harness was brought in line with it (`-o` dropped, `unit-run.sh` md5
   `a5f19f08` → `14fc21a6`). No test ran, so there are no readings from this attempt. Case file unchanged.
2. **Unit tier, B2d instrument (A9).** Second unit attempt (14:47:19–14:49:56 MST, `run1/unit-attempt2/`): the K = 0 baseline
   arm read D = 406,512 B against the A3 limit of 5 % of D(2000) (91,899 B), so row U0 made the tier Invalid. Cause: the test
   held its earlier histogram maps (about 1,000 classes, ~200 KB each) in local variables; the baseline's after-UI reading
   carried +1,990 `HashMap$Node` and +2,006 `String` (`run1/unit-attempt2/ewma-lines.txt`). Fix (A9, 14:50 MST, before the
   restart; claim, bands and rows unchanged, B2f–B2h hash unchanged): a histogram reading keeps only the five counts it uses.
   The unit tier restarted from its beginning (all six arms, 14:50:53–14:53:23 MST). The second attempt's other readings
   (same peaks within 10, same settled and UI counts; D offset by about +0.4 MB) are not used.

No defect at the cluster tier: every step ran as written in the amended file.

## 4. Run 1

**Scope:** both tiers, all arms. Detached driver `harness/driver.sh` (PID 1906186 in `/mydata/s4/DRIVER-jingsong-h59.pid`; ran
unit attempt 1, then the cluster tier, exited 15:16:03 MST); unit attempts 2 and 3 as their own detached jobs (PID 1907769 in
`DRIVER-jingsong-h59-unit2.pid`, PID 2016308 in `DRIVER-jingsong-h59-unit3.pid`); all PIDs checked gone and the files removed.
**Command logs:** `run1/driver*.log`, `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`. Unit attempts 2 and 3 ran while
the cluster tier ran its first arm (separate JVMs; every reading is per JVM; see §4.2 unit item 6). Times (MST): cluster
14:46:59–15:16:03 (arm 250 14:47:00–14:56:07, arm 5000 14:56:07–15:06:02, control 15:06:02–15:16:03).

### 4.1 Readings

**Unit tier** — each arm's surefire report `Tests run: 1, Failures: 0, Errors: 0`; `TestLog4jWarningErrorMetricsAppender`
6 tests, 0 failures (`run1/unit/*.txt`). Every JVM: `maxMemory=2024275968`, GC `PS Scavenge+PS MarkSweep`, Java `1.8.0_514`
(`EWMA-JVM` lines). Values from `run1/unit/ewma-lines.txt` (= the `EWMA` lines of the surefire outputs `run1/unit/test*-output.txt`).

| Arm | N | K | peak | settled map / purge | `ui_size` / `post_ui` | live `PurgeElement` after-UI | Δ `TreeMap$Entry` | D (histogram live bytes) | b = D / `ui_size` | flood time |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 250 | 0 | 0 | 0 / 0 | 0 / 0 | 0 | 0 | 2,592 | — | 0 ms |
| cap10 | 10 | 50,000 | **12,296** | 10 / 10 | 10 / 10 | 10 | +24 | 150,944 | 15,094 | 2,977 ms |
| cap250 | 250 | 50,000 | **12,290** | 250 / 250 | 250 / 250 | 250 | +503 | 308,896 | 1,235 | 2,538 ms |
| cap2000 | 2000 | 50,000 | **6,219** | 3,169 / 3,169 | 2000 / 2000 | 2000 | +4,002 | 1,433,792 | 716 | 680 ms |
| control | `MAX_VALUE/2` | 50,000 | 50,000 | 50,000 / 50,000 | 50,000 / 50,000 | 50,000 | +100,002 | 34,529,600 | 690 | 193 ms |

Ratios: D(2000)/D(250) = **4.642**; D(control)/D(2000) = 24.08; baseline |D| = 0.18 % of D(2000). The bucket table of the
`warnings` `HashMap`, which never shrinks, is visible in the after-UI histograms (`EWMA-HTOP` lines): `[Ljava.util.HashMap$Node;`
157,992 B at N = 10 and N = 250, 92,456 B at N = 2000, 551,208 B in the control. The 65,536 B gap between N = 250 and N = 2000 is
a 32,768-slot table against a 16,384-slot one, which matches the peaks: a `HashMap` resizes past 0.75 × capacity, so 12,290 entries
(> 12,288) need 32,768 slots and 6,219 (> 6,144) need 16,384. Without that table term (32,768 × 4 + 16 B at 10/250,
16,384 × 4 + 16 B at 2000, 131,072 × 4 + 16 B in the control) b is 711 / 684 / 680 B and D(2000)/D(250) would be 7.70 (inferred,
§4.2). Secondary `MemoryMXBean` deltas Du are offset by a large "before" reading (−6.2 to −10.5 MB in the capped arms); not used (A2).

**Test 2** (`testRepeatBypass`, N = 10): inner map of `same-msg` = **100,000**; after the age purge with cutoff 50,000 still
**100,000**; `warnings.size()` = 1; `warningsTimestampCount.size()` = 100,000; Δ `TreeMap$Entry` +200,001; D = 10,399,056 B
(`EWMA2` line and `EWMA-H` lines of `run1/unit/testRepeatBypass-output.txt`).

**Cluster tier** — each RM: `-Dhadoop.root.logger=INFO,RFA,EWMA`, `-Dyarn.ewma.maxUniqueMessages=<arm>`,
`-Drm.audit.logger=WARN,EWMA,RMAUDIT`, `-Xmx1g`, port 8032 open after 3 s (`run1/cluster/cluster-run.log`). Every flood: driver
`notFound=100000 killed=0 other=0` (45–98 s; `run1/cluster/<arm>.driver-flood<n>.log`), `rm-audit.log` +100,000 failure lines
(200,000 per arm; `<arm>.rm-audit.excerpt.txt`). The RM's own WARNs: two distinct start-up messages (`NativeCodeLoader`,
`AuthenticationFilter`), so the baseline holds 2 `PurgeElement`s (`<arm>.rm-warn-error-summary.txt`). Values from
`run1/cluster/readings.csv` and `<arm>.<reading>.histo-top.txt`.

| Arm (`EWMA_MAX`) | `PurgeElement` baseline / settled1 / settled2 / after-UI | during-flood max (flood 1 / 2) | histogram `Total` baseline | D settled1 / settled2 | UI rows (Warning) | ids left in the UI |
|---|---|---|---|---|---|---|
| 250 | 2 / 250 / 250 / 250 | 462 / 500 | 25,334,240 | 1,561,832 / 1,517,792 | 250 | 199,751–200,000 |
| 5000 | 2 / 5000 / 5000 / 5000 | 7,912 / 5,444 | 25,334,768 | 4,626,760 / 4,602,200 | 5000 | 195,001–200,000 |
| 1,000,000 (control) | 2 / 100,002 / 200,002 / 200,002 | 95,170 / 200,002 | 25,323,424 | 66,365,800 / 131,352,808 | 200,002 | 1–200,000 |

b = D(control, settled1)/100,000 = 664 B. D(control, settled2)/D(control, settled1) = 1.979. D(control, settled1)/D(5000, settled2)
= 14.4. D(250, settled2)/D(control, settled1) = 0.023; D(5000, settled2)/D(control, settled1) = 0.069. D(5000) − D(250) at settled2 =
3,084,408 B, against 4,750 × b = 3,152,376 B expected (recorded, not a criterion). During-flood samples in the capped arms after
the first trigger hover just above the cap (250-arm samples 253–462; 5000-arm 5,003–5,444), about one 300 ms interval of messages
(`<arm>.flood<n>-samples.csv`) — the periodic chain of A6 at work. The errors-and-warnings page lists 250 / 5000 / 200,002 Warning
rows and no Error row (`ui-rows.txt`; pages 0.2 / 3.9 / 157 MB).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid. Six arms each in its own JVM; baseline |D| = 2,592 B (0.18 % of D(2000), limit 5 %) [observed: `run1/unit/ewma-lines.txt`, surefire reports].
2. **Readings** — the peaks are far above 2N + 1000 in every capped arm (12,296 against 1,020; 12,290 against 1,500; 6,219 against 5,000): the cleanup thread started by `:198-201` reached the lock only after about 12,000 messages (N = 10, 250) or 2,200 messages above 2N (N = 2000) [observed: `peak`].
3. **Matched row** — **U7** (anything else). Held: settled ∈ [N, 2N] (10, 250, 3,169); `ui_size` = `post_ui` = N; live `PurgeElement` = N; control 50,000 everywhere; D(control)/D(2000) = 24.08 ∈ [18, 32]; baseline; Test 2 100,000 / 100,000. Missed: every capped `peak` (the U5 exception) **and** D(2000)/D(250) = 4.642 < 5 (no row allows this miss) [observed: same files].
4. **Excluded rows** — U0: valid. U1: control settled 50,000 and D(control) = 24 × D(2000). **U2 (Refuted)**: `ui_size` and `post_ui` = N, settled ≤ 2N. **U3 (Refuted)**: D(2000) = 4.64 × D(250) ≥ 2, and D(2000) = 0.042 × D(control) ≤ 0.25. U4: peaks out of band. U5: would apply to the peaks, but the heap ratio band is also missed. U6: Test-1 bands missed.
5. **Observed vs. inferred** — counts, D and the table bytes are observed. Inferred: that the D(2000)/D(250) miss comes from the overshoot-sized `warnings` table (131 KB at N = 250, 65.5 KB at N = 2000), from the `[Ljava.util.HashMap$Node;` bytes and the `HashMap` resize rule; corrected for it, b is 711 / 684 / 680 B and the ratio 7.70.
6. **Deviations and gaps** — defects 1 and 2 (§3), restart after A9. Unit attempts 2 and 3 overlapped the cluster tier's first arm on the same node (32 cores); the producer-loop timing, and so the peak, may depend on load (attempts 2 and 3 gave peaks within 10 of each other).
7. **Core question** — the check caps the number of retained messages: after the reader's cleanup every arm holds exactly N, and the control holds all 50,000 (34.5 MB). The retained heap follows N for the entries (b ≈ 0.7 KB each) plus a hash table sized by the overshoot peak, which can be far above 2N during a single-threaded flood (bypass a). One message repeated over 100,000 seconds holds a 100,000-entry map that neither the cap nor the age purge trims (bypass b, about 5.6 MB for the inner map).

**Conclusion (unit):** U7 — **Not confirmed — undetermined** (frozen bands; see the owner call in §8).

**Cluster tier**

1. **Validity** — valid. Each RM started with the arm's value and `EWMA` on the root and audit loggers; every flood delivered 100,000 audit WARNs (driver and `rm-audit.log`); baselines present [observed: `cluster-run.log`, `readings.csv`, `*.rm-audit.excerpt.txt`, `*.driver-flood*.log`].
2. **Readings** — nothing unusual. The baseline's 2 `PurgeElement`s are start-up WARNs, evicted with the oldest in the capped arms.
3. **Matched row** — **K5**: capped settled1/settled2/after-UI 250 / 250 / 250 and 5000 / 5000 / 5000 (bands [N, N + 20]); every during-flood sample ≤ 2N + 1021 (max 500 and 7,912); control 100,002 then 200,002 (bands hold); D(control) ratio 1.979 ∈ [1.6, 2.4]; D(control, settled1) = 14.4 × D(5000, settled2) ≥ 10; D(250), D(5000) ≤ 0.1 × D(control, settled1) [observed: `readings.csv`, histogram excerpts, sample files].
4. **Excluded rows** — K0/K1: delivery 100,000 per flood, control 100,002 ≥ 50,000. K2: control in its bands. **K3 (Refuted)**: capped counts = N, far below 2N + 20 and half of 100,000. **K4 (Refuted)**: D(capped) ≤ 0.069 × D(control). K6: no sample above 2N + 1021. K7: no band missed.
5. **Observed vs. inferred** — all observed; b and the expected D(5000) − D(250) are derived. The 5-s sampler cannot see the instant peak between samples (the 5000 arm's flood 1 must have passed 10,000 to trigger; samples show 2,452 then 7,912).
6. **Deviations and gaps** — none from the amended runbook. The UI row-count pattern in `cluster-run.sh` did not match the page's line layout (0 rows logged); the rows were counted from the saved pages afterwards (`ui-rows.txt`).
7. **Core question** — at the default 250 the ResourceManager keeps 250 messages of 200,000 delivered; at 5000, 5000 (3.1 MB more than at 250, as 4,750 × 664 B predicts); with the cap not binding, all 200,002 and 131 MB of heap. The disallow branch is shown by the oldest ids being evicted (ids 199,751–200,000 left at 250) and by the store being cut to N within 10 s of every flood.

**Conclusion (cluster):** K5 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the six `Tests run: 1 … Failures: 0, Errors: 0` reports and `TestLog4jWarningErrorMetricsAppender` 6/0, the `EWMA-JVM` lines and the baseline `EWMA` line (D = 2,592). Cluster: the RM `arg` lines in `cluster-run.log`, the six `KA-DONE` lines (`notFound=100000 … other=0`) and the three `rm-audit` counts (200,000). |
| 2. Readings | yes | Re-read the `EWMA` lines of all arms and the cluster histogram excerpts (`PurgeElement` 2/250/250/250, 2/5000/5000/5000, 2/100002/200002/200002; `Total` as in §4.1). |
| 3. Matched row | yes | U7: recomputed D(2000)/D(250) = 4.642 (< 5) and the peaks (12,296 > 1,020; 12,290 > 1,500; 6,219 > 5,000); no row from U0 to U6 applies (U5 needs every band but the peaks). K5: recomputed 1.979, 14.4, 0.023, 0.069. |
| 4. Excluded rows | yes | The refuting rows need a count above the cap after cleanup, or a flat or control-sized heap; none occurs at either tier. |
| 5. Observed vs. inferred | yes | The table explanation is inferred, so it is not used for the verdict; it is offered as an owner call. Its basis (`[Ljava.util.HashMap$Node;` 157,992 / 157,992 / 92,456 / 551,208 B) was re-read in `run1/unit/test*-output.txt`. |
| 6. Deviations and gaps | yes | A9 changed the instrument only, before the restart; the B2f–B2h hash is unchanged. The concurrent cluster arm adds load during unit attempts 2–3 (noted). |
| 7. Core question | yes | Both tiers show the count capped at N after cleanup with oldest-first eviction and uncapped controls growing with messages delivered; the unit tier also shows bypasses (a) and (b). |

### 5.2 Run 2?

**No** (2026-12-05). The unit result is a band miss whose cause is visible in run 1's histograms, not a disagreement a second
run would settle: a run 2 with the same frozen bands would face the same table term. The cluster tier matches its row with
exact counts. Run 2 would make sense only after an amendment for a new tier start, which is the owner's call (§8).

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined** — the unit tier is Not confirmed (so no weak class applies,
README "Weak classes"); the cluster tier is Confirmed — caps.

**Claim tested (B1):** under a flood of distinct WARN messages the retained message entries per level settle at
`maxUniqueMessages` and never exceed about 2 × `maxUniqueMessages` (plus a small slop), so the store's retained heap scales with
the setting, not with the messages logged; secondary, one message repeated over many seconds grows its timestamp map without
bound. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Not confirmed** (U7) | undetermined | run 1 (after A9 restart) + self-check | 2026-12-05 |
| Cluster | **Confirmed** (K5) | caps | run 1 + self-check | 2026-12-05 |

**Outcome-class reason:** estimate `positive`; cluster `caps`; unit Not confirmed because two frozen bands missed (the peaks,
which U5 allows, and D(2000)/D(250) = 4.64 < 5, which no row allows) → undetermined.

**Owner call (Jingsong).** The unit ratio miss comes from heap the overshoot leaves behind: the `warnings` `HashMap` grows its
bucket table to the peak (12,290 entries → 32,768 slots, 131 KB at N = 10 and 250) and never shrinks. With that table counted as
part of bypass (a), the per-entry heap is 711 / 684 / 680 B at N = 250 / 2000 / control and D(2000)/D(250) is 7.70. Every other band
holds, so the unit tier would be **U5 — Confirmed — caps only on some paths (bypass a and b)** and the class **true positive**.
Read strictly (as filed) it stays **undetermined**.

**B1's peak sentence missed at the unit tier:** "never exceeds about 2 × maxUniqueMessages (plus a small slop)" does not hold
for a single fast producer: the store reached 12,290–12,296 entries at N = 10 and 250 and 6,219 at N = 2000 before the
asynchronous cleanup got the lock (each new message cancels the pending timer and starts a new one, `:199-201`). In the RM, with
one RPC client and the 300 ms chain, the sampled store stayed within 2N.

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- `cleanupInterval=300` in `log4j.properties` is read as 300 ms (the setter stores the raw value; the field is in ms). From the first
  `:198` trigger on, the RM runs a cleanup every 300 ms for its whole life (the 5000-arm samples sit at N to N + ~440). The
  stage-3 file's "after the first run, 300 s after construction" misses that the trigger starts the chain at once.
- Overshoot: `:198-201` cancels and recreates a `Timer` (a new thread) for every new message above 2N, so a fast producer starves
  the cleanup; the store reached about 1,230 × N at N = 10. The `warnings` `HashMap` keeps the table sized for that peak.
- A message that recurs keeps its per-second `TreeMap` forever: 100,000 seconds → 100,000 entries (about 5.6 MB), not trimmed by
  the count cap or the age purge (`cleanupMessages` only drops whole messages). `warningsTimestampCount` holds one entry per second
  too, until `cleanupCounts` ages it out (1 day by default).
- `EWMA` is not attached by default; enabling it (and routing `RMAuditLogger` to it) makes every failed client call a distinct
  message: at the default 250, the store's heap stays small, but the errors-and-warnings page for an uncapped store of 200,002
  messages was 157 MB.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

Node lock `pc91:/mydata/s4/NODE-LOCK` taken 14:40:07 MST, released 15:16:53 MST. All three driver PIDs (1906186, 1907769, 2016308)
had exited; `DRIVER-jingsong-h59.pid`, `DRIVER-jingsong-h59-unit2.pid` and `DRIVER-jingsong-h59-unit3.pid` removed. Each RM stopped by
`cluster-run.sh` (`RM processes left: 0` after every arm). Checked afterwards: no Java, Hadoop or driver process of `jason92` on
`pc91`, none of ports 8030–8033/8088/8090 listening, no surefire JVM. Deleted on the node: distribution copy, source copy, tmp, PIDs,
driver classes (kept: `logs/` gzipped, `harness/`, `conf/`; 12 MB). `TestEwmaCap.java` was removed from the source copy by
`unit-run.sh` before the copy was deleted. Other run folders on `pc91` and `/mydata/jingsong-oom/` were not touched.
