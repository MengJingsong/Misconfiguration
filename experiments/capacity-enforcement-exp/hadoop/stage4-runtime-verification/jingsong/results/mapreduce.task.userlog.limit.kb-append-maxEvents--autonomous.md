# mapreduce.task.userlog.limit.kb-append-maxEvents--autonomous — stage-4 results  <!-- file: results/mapreduce.task.userlog.limit.kb-append-maxEvents--autonomous.md -->

> **Case:** [`mapreduce.task.userlog.limit.kb-append-maxEvents--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.task.userlog.limit.kb-append-maxEvents--autonomous.md) (Jingsong's queue, order 57; `ContainerLogAppender.java:61`, `if (eventBuffer.size() == maxEvents)` in `ContainerLogAppender.append`)
>
> **Status:** verdict filed (2026-12-05): run 1 done at both tiers (cluster 2026-12-03, unit 2026-12-05 after the A5 and A6 restarts), self-checked; no run 2. Unit **Confirmed — caps** (row U3); cluster **Confirmed — caps** (row K3)
>
> **Outcome class:** **true positive** — stage-3 estimate `positive` against the stage-4 effect `caps` (approximate: the cap counts events, not bytes) at both tiers ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A2, A6 and A4; "§9b–§9e" means B2a–B2e / B3a–B3e (amended by A1, A3 and A5); the feedback field is section D.

Written outside the repository by stage-4 workers for Jingsong (2026-12-03 and 2026-12-05). Paths below are relative to
`~/writeup-hadoop/out/o57/`: `run1/` holds the small logs copied off the node, `harness/` the instruments, and the case file
`mapreduce.task.userlog.limit.kb-append-maxEvents--autonomous.md` carries the dated amendments A1–A6 and section D (edited in place;
`run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case.FROZEN.md` the version frozen before run 1,
`run1/case.FROZEN-A5.md` the version after the runbook-defect fix A5, `run1/case.FROZEN-A6.md` the version after the
conclusions-row fix A6).

**Two workers.** The first worker audited, amended (A1–A4), froze and launched its detached driver on 2026-12-03; it was stopped by
an API usage limit before it recorded anything, and its hand-over said no readings existed. The second worker (2026-12-05) found
that the driver **had run to its end** (2026-12-03 13:29:04–13:38:36 MST, 1.5 min after the freeze): the cluster tier produced a
complete, valid set of readings (run 1, used below) and the unit tier failed before any test ran (runbook defect, §3). The second
worker fixed the defect (A5), reran the unit tier, fixed a frozen unit row that contradicted the frozen prediction (A6, §3)
and reran the unit tier again, verified the cluster readings against the raw container logs before deleting
them, and wrote this file. The cluster tier was not rerun: its run-1 readings were complete and a second set would be a run 2
without a reason (§5.2).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Written by stage 3 on 2026-12-03 outside the repository (not yet committed; repository HEAD at the freeze `603f11ddc`). As filed, sha256 `acdce36aac8b65d52e7e887d0ed856437c9333b80db1a94834bf52498eee9e2d` (`run1/case-as-filed.md` = `case-stage3.md`). **Frozen (after A1–A4, 2026-12-03 15:27:25 EST = 13:27:25 MST, before any reading): sha256 `f3df6544c4827903ac66103bf206ceb861aae8105f5456db8e2045e44f3e7317`** (`run1/case.FROZEN.md`, `run1/freeze.txt`). After the runbook-defect fix A5 (2026-12-05 14:32 MST; §3): sha256 `5a776a133c04bc97c02661eaa00731fe2f9518282b257e336d95b25202ac53b7` (`run1/case.FROZEN-A5.md`). After the conclusions-row fix A6 (2026-12-05 14:35 MST; §3): sha256 `ad6769ca1b7220e476c965329f4677d18e65faae0d6cf34888e78345980c02b9` (`run1/case.FROZEN-A6.md`). Section D was added after the run, so the case file now differs from that copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f/,/^\*\*B2h/p'` (B2f, B2g + A2): `af105f377004e2b13c6d3793bcf6ff4ecbc85da04ca431a9566f9fb5f3f0033c` as frozen and after A5 (A5 sits in B2a, above B2f), **`97e94a57478eb2a16c6b5033709272e48aba62845b66c41cd0902169658ee95b` after A6** (A6 sits in B2g; B2f's values unchanged); of `sed -n '/^\*\*B3f/,/^\*\*B3h/p'` (B3f, B3g + A4): `4949528a443cc2dd94c7c14162b55df39597d511d6e9fec56573887f2aaa18d2`. The B3 hash re-checked 2026-12-05 after A5, A6 and section D (unchanged). |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestCLACap.java` (B2c code unchanged, md5 `8dedb4b5`), `unit-run.sh` (attempts 2 and 3, A5, `03023b11`; attempt 1 `unit-run.attempt1.sh` `09b028a4`), `LogSpam.java` (B3a code unchanged, `2c913e23`), `cluster-run.sh` (B3 + A3/A4, `b198554f`), `driver.sh` (unit attempt 1 + cluster, `d0c714e0`), `driver-unit2.sh` (unit attempt 2, `695a0bd3`), `driver-unit3.sh` (unit attempt 3, `a6357dcf`). Node copies had the same md5s. Instrument checks: `bash -n` clean; the B2 control rows (totalBytes 0 and 99) and the B3 L=0 row are the known-answer checks inside the run (both passed); the `ps` line and the `jstack` `main`-in-`Thread.sleep` check gate every cluster reading (K0). |
| **Tiers and values** | Unit: `ContainerLogAppender` with `setTotalLogFileSize` = 0 / 99 (no buffer, controls) / 100 / 10240 / 102400 / 1048576 bytes at message size 99 (rendered 100 B), plus 10240 at message size 999 (1000 B); N = 20,000 events each, layout `%m%n`. Cluster: one map task logging N = 200,000 events through the real task log4j set-up (`container-log4j.properties`, CLA) with `mapreduce.task.userlog.limit.kb` = 0 (uncapped control) / 10 / 100 / 1000 at 100-byte lines, 100 at 1000-byte lines, and 100000 (limit above N, heap row); readings during a 60 s sleep after the last event and after the job. |
| **Audit bottom line** | **Ready after amendments** (A1–A4, 2026-12-03; A5 a runbook-defect fix of A1 after unit attempt 1, and A6 a fix of a frozen unit row that contradicted B2f, both 2026-12-05) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a derivable byte size) | Met | A2/B1: bytes of the task's `syslog`; the operand is an event count with a derivable rendered size (layout fixed, line sizes chosen to be exact). Secondary: task heap held by the buffer. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b 0 (default) / 99 / 100 / 10240 / 102400 / 1048576 bytes; B3b 0 (default) / 10 / 100 / 1000 / 100000 KB. |
| A. Core question | real resource measured, not only the counter | Met | File bytes on disk (`stat`) after close/after the job and during the run; live `LoggingEvent` objects by `jmap -histo:live`; `maxEvents`/buffer size by reflection only as a side reading. |
| A. Core question | usage driven to the limit and past it | Met | Unit N = 20,000 events (2 MB) against caps ≤ 1 MB; cluster 200,000 events (20 MB) against caps ≤ 1 MB; the L=100000 row deliberately does not bind (heap row). |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A2, A4) | B2f was already exact; A2 made it read exactly. B3f's `≈` and ± replaced by bands around maxEvents × s and exact event counts (A4). |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A2, A4, A6) | Added invalid, catch-all rows, an order and the Effect wording (U0–U3, K0–K3). A2's U1 byte threshold was crossed by B2f's own 1048576 row (missed by the 2026-12-03 audit; fixed by A6, §3). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | E = maxEvents exactly at each L; the oldest events dropped (first kept index = N − maxEvents (+F)); nothing written while the task runs. |
| B. Logic | alternative explanations and their controls | Met | Uncapped controls (0, 99 bytes; L=0), `stdout`/`stderr` sizes (logs not diverted), the `ps` line (limit reached the JVM, `,CLA` not `,CRLA`), one map container per job, fresh directory per run. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A3) | `-am install` into the shared `~/.m2`, `mvn package -Pdist`, `start-dfs.sh` (no SSH to localhost) replaced for the node; A1's `mvn -o` itself turned out to be a defect (A5, §3). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A3) | Application id from the client output, waits with timeouts, `jstack` gate before the sleep readings, exact E/F/user-line definitions, row order. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met (one miss, §3) | `pc75` (`node3.jason92-326665`): distribution present (built 2026-11-24), JDK 8 `1.8.0_514`, Maven 3.6.3, 693 GB free on `/mydata`, 123 GiB available RAM, run ports free. Missed: surefire's JUnit Platform provider was not in `~/.m2` (A5). |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit 2,000,000 B uncapped vs ≤ 1,048,576 B caps; cluster 20 MB uncapped vs ≤ ~1 MB caps; the L=100000 heap row (~200k events) fits an 820 MB map heap. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ContainerLogAppender.java:46-53` (buffer only if `maxEvents > 0`), `:56-68` (check `:61`, `removeFirst`, direct `FileAppender.append` without buffer), `:71-75` (`flush` ignores the buffer), `:78-90` (buffer written at `close`), `:113`, `:125-127` (`EVENT_SIZE = 100`, `(int)(logSize / 100)`) re-read 2026-12-05 in `~/hadoop-3.4.2`; the `MRApps` property path is confirmed at run time by the `ps` lines (`-Dyarn.app.container.log.filesize=<L×1024>`, `-Dhadoop.root.logger=INFO,CLA`). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, read the surefire counts | A1 (2026-12-03) | `-am install` would overwrite the shared `~/.m2`. |
| 2 | Read B2f exactly; ordered B2g with verdicts and Effect | A2 | `%m%n` makes every byte count deterministic; every outcome needs a row. |
| 3 | Cluster on the node: distribution copy, `--daemon` starts, `ulimit -n`, node-state waits; readings gated on `jstack`; exact E/F definitions; row order | A3 | No SSH to localhost; `ls \| tail` and an unsynchronised `stat` could read the wrong container or moment. |
| 4 | Bands for B3f and an ordered B3g with verdicts and Effect | A4 | `≈` and ± are not decidable. |
| 5 | Run the unit tier's Maven online (A1's `-o` lacks the JUnit Platform provider on `pc75`) | A5 (2026-12-05, runbook defect, §3) | Unit attempt 1 ran no test. |
| 6 | Make U1 test "more bytes than the buffer can hold" (afterClose > maxEvents × (m + 1)) instead of ≥ 1,000,000 B | A6 (2026-12-05, §3) | The fixed threshold made B2f's own 1048576 row (1,048,500 B) a Refuted reading. |
| 7 | `cluster-run.sh` writes `ps_logger` (`INFO,CLA`) unquoted into `readings.csv`, so data rows have 23 fields under a 22-field header | Not applied (record only; noted here) | Harmless: values were read by position after the shift and recomputed from the raw syslogs (§4.1). |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | cluster 2026-12-03, unit 2026-12-05 (node clock MST; session EST; daemon/container log lines UTC = MST + 7 h) |
| Node | `pc75` = `node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier, module test, online after A5); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` (`rel/release-3.4.2`) at repository `603f11ddc` → `$R/src` (2026-12-03 13:29:04 MST) |
| Case-file version / harness | as filed `acdce36a…` + A1–A4 (frozen `f3df6544…`) + A5 (`5a776a13…`) + A6 (`ad6769ca…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc75:/mydata/jingsong-s4/mapreduce.task.userlog.limit.kb-append-maxEvents-run1/` (`logs/`, `cluster/`, `unit/`, `unit-attempt1/`, `unit-attempt2/`, `driver.log`, `driver-unit3.log`, gzipped; bulk data deleted) |

## 3. Runbook defects

1. **Unit tier, B2e step 2 as amended by A1 (A5).** Unit attempt 1 (2026-12-03 13:29:28–13:29:44 MST, logs `run1/unit-attempt1/`):
   `mvn -B -o test -Dtest=TestCLACap` → `Tests run: 0`, BUILD FAILURE, `ClassNotFoundException:
   org.apache.maven.surefire.junitplatform.JUnitPlatformProvider` (`run1/unit-attempt1/mvn-test.log` line 129). `~/.m2` on `pc75`
   holds surefire's JUnit 4 provider but not the JUnit Platform provider the JUnit 5 test needs, and `-o` forbids the download. Row U0
   (test did not run) → Invalid; no `CLACAP` line was produced (`clacap-lines.txt` empty). Fix (A5, 2026-12-05 14:32 MST, before the
   restart; claim, predictions and rows unchanged, B2f–B2h hash unchanged): run Maven online, `mvn -B test -Dtest=TestCLACap`. The unit
   tier restarted from its beginning (attempt 2, 14:32:33–14:32:54 MST; logs `run1/unit-attempt2/`).
2. **Unit tier, B2g as amended by A2 — a frozen row contradicting the frozen prediction (A6).** While concluding attempt 2 the second
   worker found that A2's row U1 ("any capped row has afterClose ≥ 1,000,000 B" → Refuted) is met by B2f's own prediction for the
   row totalBytes = 1048576 (1,048,500 B = 10,485 events × 100 B, a working cap). With the order U0, U1, U3, U2, a run matching B2f
   exactly would be filed as Refuted. The conflict lies between two frozen texts and does not depend on any reading, so the protocol's
   rule applies (amend, dated; the tier restarts). Fix (A6, 2026-12-05 14:35 MST; claim, B2f values, order and the other rows
   unchanged): U1 tests afterClose > maxEvents × (m + 1) B, i.e. more bytes than the buffer can hold (the uncapped 2,000,000 B at
   m = 99 for a cap that does not bind). Attempt 2's readings are not used. The unit tier restarted from its beginning, including a
   fresh `copy-source.sh` (attempt 3, 14:36:23–14:37:04 MST, `harness/driver-unit3.sh`, logs `run1/unit/`, `run1/driver-unit3.log`).
   Its `CLACAP` lines are byte-identical to attempt 2's (`diff` empty), as expected for a deterministic test.

No defect at the cluster tier: every step ran as written in the amended file. (Record defect only: the `readings.csv` column shift,
§1 recommendation 7.)

## 4. Run 1

**Scope:** both tiers, all rows. Detached driver `harness/driver.sh` (first worker, 2026-12-03 13:29:04–13:38:36 MST: unit attempt 1,
then the cluster tier), `harness/driver-unit2.sh` (second worker, PID 1388134 in `/mydata/s4/DRIVER-jingsong-h57.pid`, 2026-12-05
14:32:33–14:32:54 MST) and `harness/driver-unit3.sh` (PID 1388905 in the same file, 14:36:23–14:37:04 MST); all checked gone and the
PID file removed. **Command logs:** `run1/driver.log`, `run1/unit/unit-run.log`,
`run1/unit-attempt1/unit-run.log`, `run1/cluster/cluster-run.log`. Cluster times (MST): bring-up 13:29:44–13:30:15; L=0 13:30:16,
L=10 13:31:43, L=100 13:33:03, L=1000 13:34:23, L=100/m=954 13:35:42, L=100000 13:37:02; teardown 13:38:23–13:38:36 (no leftovers).

### 4.1 Readings

**Unit tier** (attempt 3, after A6) — surefire report `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit/org.apache.hadoop.yarn.TestCLACap.txt`); values
from `run1/unit/clacap-lines.txt` (= the `CLACAP` lines of `run1/unit/org.apache.hadoop.yarn.TestCLACap-output.txt`). N = 20,000.

| totalBytes | m | maxEvents | bufSize | beforeClose | afterClose | lines | first index | = B2f? |
|---|---|---|---|---|---|---|---|---|
| 0 | 99 | 0 | -1 | 2,000,000 | 2,000,000 | 20,000 | 00000000 | yes |
| 99 | 99 | 0 | -1 | 2,000,000 | 2,000,000 | 20,000 | 00000000 | yes |
| 100 | 99 | 1 | 1 | 0 | 100 | 1 | 00019999 | yes |
| 10240 | 99 | 102 | 102 | 0 | 10,200 | 102 | 00019898 | yes |
| 102400 | 99 | 1024 | 1024 | 0 | 102,400 | 1024 | 00018976 | yes |
| 1048576 | 99 | 10485 | 10485 | 0 | 1,048,500 | 10485 | 00009515 | yes |
| 10240 | 999 | 102 | 102 | 0 | 102,000 | 102 | 00019898 | yes |

**Cluster tier** — six jobs `application_1796329803807_0001`–`_0006`, each `completed successfully` with one map container
(`_000002`) besides the AM. Values from `run1/cluster/readings.csv` (read by position: `ps_logger` occupies two fields), each
recomputed on 2026-12-05 from the raw container directories `nm-logs/<app>/container_*_000002/` (size, E, user lines, first/last index:
all identical) before they were deleted. Sleep readings taken with `main` in `Thread.sleep` at `LogSpam$M.setup(LogSpam.java:19)`
(`run1/cluster/<row>.jstack-main.txt`). Every `ps` line: `-Xmx820m`, `-Dhadoop.root.logger=INFO,CLA`,
`-Dyarn.app.container.log.filesize=` 0 / 10240 / 102400 / 1024000 / 102400 / 102400000 (= L × 1024) (`run1/cluster/<row>.ps.txt`).

| Row (L, m) | maxEvents | syslog bytes after job | lines | E (events) | F | user lines | first – last user index (consecutive) | size during sleep | live `LoggingEvent` during sleep (bytes) | histogram `Total` during sleep | stdout / stderr |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0, 54 | 0 | 20,046,453 | 200,057 | 200,013 | 4 | 200,000 | 00000000 – 00199999 (yes) | 20,045,083 | 0 (0) | 7,057,192 | 0 / 0 |
| 10, 54 | 102 | 11,227 | 132 | 102 | 4 | 98 | 00199902 – 00199999 (yes) | 0 | 102 (7,344) | 7,094,184 | 0 / 0 |
| 100, 54 | 1,024 | 103,427 | 1,054 | 1,024 | 4 | 1,020 | 00198980 – 00199999 (yes) | 0 | 1,024 (73,728) | 7,260,120 | 0 / 0 |
| 1000, 54 | 10,240 | 1,025,027 | 10,270 | 10,240 | 4 | 10,236 | 00189764 – 00199999 (yes) | 0 | 10,240 (737,280) | 9,339,704 | 0 / 0 |
| 100, 954 | 1,024 | 1,021,427 | 1,054 | 1,024 | 4 | 1,020 | 00198980 – 00199999 (yes) | 0 | 1,024 (73,728) | 9,153,576 | 0 / 0 |
| 100000, 54 | 1,024,000 | 20,046,453 | 200,057 | 200,013 | 4 | 200,000 | 00000000 – 00199999 (yes) | 0 | 200,010 (14,400,720) | 52,901,160 | 0 / 0 |

The four events from `LOGSPAM-END` on (the marker, `Task … is done`, `Task … done.`, and the 31-line `Final Counters` event) are
1,427 B in every row (`run1/cluster/<row>.syslog-after-marker.txt`), so every capped file is exactly user lines × s + 1,427 B
(98 × 100, 1,020 × 100, 10,236 × 100, 1,020 × 1,000). Capped files start with the first kept user line; the nine framework events
logged before the user lines (task start-up) are gone (`run1/cluster/L10_m54.syslog.txt`, `L100_m954.syslog-head.txt`). Heap: the
histogram `Total` rises by 229 B per buffered event at L=100000 ((52,901,160 − 7,057,192) / 200,010) and 223 B at L=1000; 1000-byte
messages add 1,849 B per event (L=100, m=954 vs m=54).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid (attempt 3). `Tests run: 1`, 0 failures; the control rows (0, 99) read `bufSize=-1`, 2,000,000 B before and after close, 20,000 lines, first `00000000` [observed: `run1/unit/clacap-lines.txt`, surefire report].
2. **Readings** — nothing unusual; every value is exact.
3. **Matched row** — **U3**: all seven rows equal B2f in every column (maxEvents, bufSize, beforeClose, afterClose, lines, first index) [observed: same files].
4. **Excluded rows** — U0: the test ran and the controls hold. **U1 (Refuted, as amended by A6)**: no capped row has afterClose > maxEvents × (m + 1) B (each equals it exactly: 100, 10,200, 102,400, 1,048,500, 102,000), and bufSize = lines = maxEvents in every capped row. U2: no deviation from B2f.
5. **Observed vs. inferred** — all observed (file lengths, line counts, buffer size by reflection).
6. **Deviations and gaps** — two restarts (§3): A5 (Maven online) and A6 (U1's threshold). Under A2's original U1 the 1048576 row (1,048,500 B ≥ 1,000,000 B) would have matched U1 first; A6 was made because that row contradicted B2f's own prediction, a mistake that does not depend on the readings, but it was noticed after attempt 2's readings existed — flagged for the owner (§8).
7. **Core question** — with a buffer, the file holds exactly the last `floor(totalBytes/100)` events and nothing is written before close; without one (0, or < 100 bytes) every event goes to the file. The cap counts events: 1000-byte events give 102,000 B at a 10,240-byte setting.

**Conclusion (unit):** U3 — **Confirmed — caps** (counts events).

**Cluster tier**

1. **Validity** — valid. Six jobs succeeded with one map container each; every `ps` line carries `filesize=L×1024` and `INFO,CLA`; every sleep reading taken with `main` in `Thread.sleep` under `LogSpam$M.setup`; L=0 control 20,046,453 B (≥ 20,000,000) with 200,000 user lines [observed: `readings.csv`, `*.ps.txt`, `*.jstack-main.txt`, raw syslogs].
2. **Readings** — nothing unusual. F = 4 in every row (fewer framework events than the case's "some tens"; within A4, which reads F from the run).
3. **Matched row** — **K3**: E = 102 / 1,024 / 10,240 / 1,024 exactly; user lines = maxEvents − F, consecutive, last `00199999`; bytes 11,227 (band 5,100–15,300), 103,427 (92,160–112,640), 1,025,027 (972,800–1,075,200), 1,021,427 (921,600–1,126,400); size during sleep 0; live `LoggingEvent` 102 / 1,024 / 10,240 / 1,024 (bands start at maxEvents); L=100000: E 200,013 (< 1,024,000), 200,000 user lines, bytes identical to L=0, 0 B during sleep, 200,010 live events (≥ 200,001); L=0: ≥ 20,000,000 B after and during, 0 live events [observed].
4. **Excluded rows** — K0: as point 1. **K1 (Refuted)**: no capped row has E > maxEvents; the largest capped file (1,025,027 B) is 5.1 % of the L=0 file. K2: every band met.
5. **Observed vs. inferred** — all observed. Heap per buffered event (≈ 225 B at 100-byte lines) is derived from histogram totals.
6. **Deviations and gaps** — none from the amended runbook. The first worker's hand-over wrongly said no readings existed; the readings were found intact and verified against the raw files (above).
7. **Core question** — on a real task the key bounds the task `syslog` to its last `floor(L×1024/100)` events: 10 / 100 / 1000 KB give 11 KB / 103 KB / 1.03 MB against 20 MB uncapped, linear in L. It is approximate in bytes: 1000-byte events at 100 KB give 1.02 MB (10× L). Until the JVM exits the file is empty and the kept events are in the task heap (≈ 225 B each at 100-byte lines; 46 MB for 200,010 events at L=100000).

**Conclusion (cluster):** K3 — **Confirmed — caps** (approximate: counts events).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.yarn.TestCLACap.txt` (attempt 3, `Tests run: 1 … 0`) and the two control lines; `run1/cluster/*.ps.txt` (six `filesize` values, all `INFO,CLA`), `*.jstack-main.txt` (six `TIMED_WAITING (sleeping)` at `LogSpam$M.setup`), `*.containers.txt` (one task container each). |
| 2. Readings | yes | Cluster sizes, E, user lines and first/last index recomputed on the node from the raw container syslogs before deletion: identical to `readings.csv`. Byte identity re-derived: capped size = user lines × s + 1,427 B in all four capped rows. `LoggingEvent` lines re-read in the six histograms. |
| 3. Matched row | yes | U3: seven rows of attempt 3 compared column by column with B2f; U1 (A6) checked row by row (afterClose = maxEvents × (m + 1) exactly, never above). K3: each band of A4 applied row by row (point 3 above). |
| 4. Excluded rows | yes | K1 cannot apply (E = maxEvents; largest capped file 5.1 % of L=0). U1 as amended by A6 cannot apply (no capped file above maxEvents × s; bufSize = lines = maxEvents). Under A2's original U1 the 1048576 row would have matched — the reason for A6 (§3, owner call in §8). |
| 5. Observed vs. inferred | yes | Only the heap per event is derived (histogram difference). |
| 6. Deviations and gaps | yes | A5 changed only how Maven runs, before its restart (B2f–B2h hash unchanged); A6 changed one unit conclusions row, from the frozen text alone, before its restart (B2f–B2h hash `af105f37…` → `97e94a57…`; B2f values unchanged; B3f–B3h hash unchanged); attempt 3 = attempt 2 byte for byte. Cluster readings come from the first worker's driver, taken after the freeze with the frozen harness (md5s match). |
| 7. Core question | yes | Both tiers: last-maxEvents retention, nothing written until close, size linear in the limit, overshoot by event size as predicted. |

### 5.2 Run 2?

**No** (2026-12-05). Both tiers match their predictions exactly (unit) or with every band met and exact event counts (cluster); the
conclusion rests on observed counts and bytes; the unit test is deterministic (attempts 2 and 3 identical). The open point is
procedural (A6, §8), and a rerun would not change it.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` (approximate: counts events)
at the unit and the cluster tier.

**Claim tested (B1):** with `mapreduce.task.userlog.limit.kb = L > 0` and task log backups 0, a task's `syslog` holds only its last
`floor(L×1024/100)` log events, so its size is ≈ that count × the rendered event size — bounded and linear in L — while with L = 0
it holds every event; the file stays empty until the task JVM exits and the kept events are in the task heap until then.
"Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (U3) | caps (counts events) | run 1 (attempt 3, after the A5 and A6 restarts) + self-check | 2026-12-05 |
| Cluster | **Confirmed** (K3) | caps (approximate: counts events) | run 1 + self-check | 2026-12-03 run, filed 2026-12-05 |

**Outcome-class reason:** estimate `positive`; both tiers keep exactly the last `floor(limit/100)` events, file size linear in the
limit (11 KB / 103 KB / 1.03 MB at 10 / 100 / 1000 KB vs 20 MB uncapped) → true positive.

**Owner call (amendment A6, not the outcome):** A2's row U1 ("any capped row has afterClose ≥ 1,000,000 B" → Refuted) was met by
B2f's own prediction for the row totalBytes = 1048576 (1,048,500 B, a working 1 MiB cap). The second worker found this while
concluding unit attempt 2, amended U1 to "afterClose > maxEvents × (m + 1) B" (A6; the conflict lies in the frozen text alone, so the
protocol's amend-and-restart rule applies) and reran the tier (attempt 3, identical readings). Under the unamended A2 the unit tier would
read Refuted (U1), the tiers would disagree and the class would be undetermined. Recommended: accept A6 and U3 (every capped row
equals B2f, bufSize = lines = maxEvents, so no reading shows a cap that does not bind).

**Findings beyond the verdict (doc/upstream candidates; check JIRA first):**
- The limit is in events of an assumed 100 bytes, not bytes: 1000-byte lines give 10× the configured size (1.02 MB at 100 KB), and the
  31-line final-counters event alone is about 1.2 KB. `mapred-default.xml` says "maximum size of user-logs of each task in KB".
- With a limit the task `syslog` is empty until the task JVM exits (0 B during the run at every capped L), so the NodeManager web UI and
  `yarn logs` show nothing for a running task, and a task killed without `LogManager.shutdown` would leave no syslog (not tested).
- The earliest events (task start-up lines) are the ones dropped.
- The kept events live in the task heap: about 225 B per 100-byte event, ≈ 2 B per message character more for long messages (observed:
  46 MB for 200,010 events). Inferred: a limit sized as disk space (e.g. 1,048,576 KB = 10.7 million events) could hold about 2.4 GB of
  events in an 820 MB map heap if the task logs that much.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-05)

The first worker's lock (if any) on `pc75:/mydata/s4/NODE-LOCK` was not present on 2026-12-05; no `DRIVER-jingsong-h57*.pid` file
existed and no Java/Hadoop/driver process of this user was running on `pc75`. The second worker held the lock twice: 14:31:59–14:33:38
MST (unit attempt 2, first trim) and 14:36:23–14:37:19 MST (unit attempt 3, second trim). Both unit drivers (PIDs 1388134, 1388905)
had exited; the PID file was removed each time. The cluster daemons had been stopped by `cluster-run.sh` on 2026-12-03
(`leftover-after-stop.txt` empty; the NodeManager needed the daemon script's `kill -9` after 5 s); on 2026-12-05 no port of the run
(9000, 9870, 9864, 9866, 9867, 8030–8033, 8088, 8040, 8042, 13562) was listening and no Java process of any user was running. Deleted on
the node: the distribution copy, both source copies, NameNode/DataNode data, NM local and log dirs (after the cluster readings were
recomputed from them), tmp, pids, the compiled workload jar (kept: `logs/`, `cluster/`, `unit/`, `unit-attempt1/`, `unit-attempt2/`,
`driver.log`, `driver-unit3.log` gzipped, `harness/`, `conf/`; 728 KB, from 1.5 GB). Earlier run folders on `pc75` were not touched.
Nothing was started on the session machine besides `ssh`/`scp`.
