# data_disk_usage_percentage_fail_threshold-compare-value--autonomous — stage-4 results  <!-- file: results/data_disk_usage_percentage_fail_threshold-compare-value--autonomous.md -->

> **Case:** [`data_disk_usage_percentage_fail_threshold-compare-value--autonomous`](../../stage3-ai-deep-read/cases/data_disk_usage_percentage_fail_threshold-compare-value--autonomous.md) (extension set, order 158, band B)
>
> **Status:** verdict filed (run 1 + self-check; no run 2)
>
> **Outcome class:** true positive (estimate `positive`; unit and cluster tiers Confirmed, effect `caps only on some paths (bypass)`)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the
> feedback section is section D.

Written outside the repository (`~/writeup-ext/out/o158/`) by a stage-4 agent working as Jingsong on 2026-11-29; the amended
case file is `~/writeup-ext/out/o158/case-amended.md`, the harness `~/writeup-ext/out/o158/harness/`, and the run excerpts
`~/writeup-ext/out/o158/run1/` (`unit/`, `unit-attempt1/`, `cluster/`, `cluster-attempt1-D2/`). Nothing was committed.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed at repo commit `fbf13e8c0`, sha256 `58131a7c1e147f36319c959bfe63c17741b32a5ea8f8fe2f4a7b92921fc78650` (matches `_INDEX.md` §4). After the audit amendments A1–A7: sha256 `933eb182648c664246456341c63754958e9166818dced8bee66df9ff2dbb4095` (frozen 2026-11-29 20:32 EST, before any reading; unit attempt 1 and cluster attempt 1 ran at it). After the runbook fixes D1 (B2e) and D2 (B3e): sha256 `a2f64f09d2b2d58e07d8c5091939bd4f95e9e7aa67e5b5d4bbd8ed4c95694699` (20:39 EST); **the unit restart and the whole cluster tier ran at this version**. B2f, B2g, B3f and the claim are unchanged from the filed version; B3g gained one row (A7) at the audit, before any reading. Section D is filled after these hashes, so `case-amended.md` as left has a later sha256 (§8). Freeze log: `harness/FREEZE.txt`. |
| **Harness** | `harness/`: `DiskUsageCapProbeTest.java` (verbatim from B2e, with the three D1 lines), `run-unit.sh` (attempt 1) and `run-unit-restart.sh` (after D1; fresh copy `src-u2`), `run-cluster.sh` (B3a edits verbatim, B3e steps 1–9 with A2–A6 and D2, extracts), `analyze.py` (cluster readings summary). Instrument checks: the test compiled under `ant build-test` and its boundary asserts (`failsOn` 79/80/81, `getState` 80/81) are a known-answer check that passed in both attempts; the driver checks that the rendered yaml has all 7 edited lines and the JMX port edit, and prints the node's `-Xmx2G`, `-XX:+UseG1GC` and (C50-fast) `monitor_interval_ms=1000` from the live process. Not committed (to go under `cassandra/stage4-runtime-verification/harness/data_disk_usage_percentage_fail_threshold-compare-value--autonomous/`). |
| **Tiers and values** | Unit: fail 50 (warn 40), fail 80 (warn 70), disabled (−1/−1), with `M = 101 MiB` (computed by the test from `used0` ≈ 147 KB). Cluster: C50, C80, C50-fast (monitor interval 1 s), CDIS (−1/−1), CALLOW (40/50, `AllowAllAuthenticator`); `data_disk_usage_max_disk_size: 2048MiB`. |
| **Audit bottom line** | **Ready after amendments**, 2026-11-29 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A2/B1: bytes under the data directories (apparent size) plus live memtable bytes, as a percentage of a fixed 2048 MiB / M MiB total |
| A | knob varied, ≥ 3 values incl. default | Met | B2b/B3b: 50, 80 and the default −1 (disabled), plus the authenticator and the monitor interval as extra arms |
| A | real resource measured, not only the counter | Partly | Cluster: `du -sb` of the data directory, independent of the check (B3d). Unit: `used_bytes` is the check's own operand (`getRawSize` + memtable), so the unit tier alone cannot separate the counter from the disk; the cluster tier covers that gap |
| A | usage driven to the limit and past it | Met | B2c: N rows reach 95% of M; B3c: 2.6 M × 1 KiB ≈ 2.7 GiB attempted against 1024 / 1638 MiB caps |
| A | positive control (negative estimate) | n/a (positive estimate); present anyway | `probeDisabled`, CDIS |
| B | each step says what it establishes | Met | B2h/B3h |
| B | prediction in numbers | Met | B2f: row counts ±3, bytes ±2 MiB; B3f: final `du` bands, stop-point gap 614 ± 130 MiB, accepted-row band |
| B | every plausible outcome has a row | Partly | B2g/B3g cover over-limit, flat, FULL-not-enforced, never-FULL, control-did-not-move, bypass rows. Missing: a row for "C50-fast overshoot not smaller" (added, A7). "Counter capped but real resource grows" is covered in B3g by `du` vs gossip `FULL` |
| B | confirmation needs ceiling-follows-knob and disallow evidence | Met | stop point per F plus `REJECT` rows / stress errors with the guardrail message and gossip `FULL` |
| B | alternative explanations and their controls | Met | B3h: autocompaction off, fixed total, error filter, fresh data per run |
| C | a human can follow it | Met | |
| C | an AI can run it without re-deriving the code | Partly | ran as written except D1 and D2 (§3) |
| C | values, commands, observables, sampling exact | Met | |
| D | harness and environment prerequisites | Partly | B2a's paths (`~/cassandra-5.0.9`, `/mydata/$USER-o158`) do not exist on the stage-4 nodes: A1 |
| D | workload arithmetic reaches the limit | Met | unit ≈ 120 MiB; cluster ≤ 3 GiB data + ≤ 2.5 GiB commit log per run on a 10 GiB volume (A2); node: 40 cores, 125 GiB, 704 GB free on `/mydata` |
| D | citations spot-checked | Met | `MaxThreshold.java:52,56-60`, `DiskUsageMonitor.java:82-95,105-120,137-170,188-201`, `Threshold.java:85,111-114,128-143`, `Guardrail.java:93-96,124-141`, `Guardrails.java:448-462` (replica message at 456; both guardrails rate-limited by `DISK_USAGE_NOTIFY_INTERVAL_MS`), `ModificationStatement.java:285-302`, `conf/cassandra.yaml:198,706,960,1023,2200-2210`, `conf/cassandra-env.sh:131-136,235,307`, stress `SettingsErrors.java:41` (`tries = retries + 1`), `SettingsRate.java:87` (`throttle=N/s`); md5 of `MaxThreshold.java`, `DiskUsageMonitor.java`, `ModificationStatement.java`, `Guardrail.java`, `conf/cassandra.yaml`, `GuardrailTester.java` identical between the node copy and the repo's `systems/cassandra/source/` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | Work directory `/mydata/jingsong-cass-s4/o158`; source `cp -a /mydata/s4/cassandra-base` | applied, 2026-11-29 (B2a) | environment.md; B2a's paths do not exist |
| A2 | Node data on a separately sized 10 GiB ext4 loop volume mounted at `$W/src/data`, re-made per run | applied (B3a) | the caller's disk rule (never fill `/mydata`); `total` stays fixed by `max_disk_size` |
| A3 | Scope `MAX_HEAP_SIZE`/`JVM_EXTRA_OPTS` to `bin/cassandra`; `ulimit -n 100000` | applied (B3a) | environment.md §6; soft limit 1024 on the node |
| A4 | Read the pid once into `node.pid`; wait for `statusbinary`; `ps … grep '[C]assandraDaemon'` checks | applied (B3e step 2) | `deleteOnExit` pidfile (order 124 D2); environment.md §6 |
| A5 | Retry for the default superuser instead of a fixed 15 s | applied (B3e step 3) | role setup timing varies |
| A6 | Rejected-op count from stress `Total errors`; stderr grep is not per-op | applied (B3d) | `Operation.java:83-108` prints two lines per failed op |
| A7 | B3g row for "C50-fast overshoot not smaller than C50's" | applied (B3g) | an outcome with no row |
| R1 | Unit tier: disable autocompaction and incremental backups before `used0` | became D1 after attempt 1 | not seen at the audit (§3) |
| R2 | B3f's C50-fast prediction takes the full interval `R·T` as the lag; the lag is the phase of the crossing within `T` (uniform 0–T), so the expected difference is about `R·T/2` and the band should be `[0, R·T]` | left for stage 3 | found from the readings (§4.2 part 6); not applied, because a prediction is not changed after a reading |
| R3 | State that the final `du` includes the 12.5 MiB LWT probe (B3e step 7 runs before step 8) | left for stage 3 | the bands hold with or without it |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29, 20:30–21:50 EST (node clock MST; Cassandra logs UTC) |
| Node | `pc72` (`node2.jason92-326665…`, UMass), **x86_64**, Intel Xeon E5-2660 v2, 40 cores, 125 GiB, local `/mydata` (753 GB LVM, 704 GB free) |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK 11.0.33 (2026-10-20) |
| Ant | Apache Ant 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` → `/mydata/jingsong-cass-s4/o158/src` (cluster, unit attempt 1) and `…/o158/src-u2` (unit restart); `cassandra-base` is the `copy-source.sh` copy of repo `systems/cassandra/source/` (`cassandra-5.0.9`); repo HEAD at run time `20a31663b` |
| Case-file commit / harness commit | `fbf13e8c0` / not committed |
| Storage for node data | 10 GiB ext4 loop volume `/mydata/jingsong-cass-s4/o158/vol.img` mounted at `…/o158/src/data` (A2), re-made before each cluster run; unit data in `build/test/cassandra/` of each copy |
| Lock | `/mydata/s4/NODE-LOCK` held by `jingsong-c158-stage4` for the whole session; cluster driver detached (`setsid`), pid in `/mydata/s4/DRIVER-jingsong-c158.pid` |
| Full logs | small logs and excerpts in `~/writeup-ext/out/o158/run1/`; small logs also left in `pc72:/mydata/jingsong-cass-s4/o158/` (see §8). Source copies, build output, stress stderr files and the loop volume were deleted |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision | Case-file version |
|---|---|---|---|---|---|---|
| D1 | 1 (unit, attempt 1) | B2c/B2e (workload as run in the unit JVM) | The run completed, but two consumers outside the design's model moved the operand. (a) The unit yaml sets `incremental_backups: true` (`test/conf/cassandra.yaml:41`), so each flush hard-links its sstable into `backups/`, and `getRawSize()` (apparent size per path) counts the link again: each accepted 1 MiB row added about 2 MiB to `used` once flushed (`unit-attempt1/probe-fail50.tsv` rows 7, 15, 23: +9.4 MB on an 8-row flush of 7.3 MB of memtable). (b) Autocompaction, left on, rewrote the flushed sstables after the cap bound, so `used` rose with every write rejected (fail 80: 85.1 → 115.6 MB = 110% of `M`, rows 39–56) and fell when compaction finished; at 78% writes were accepted again (rows 62–63) until 82%. B2c's "each row adds about 1 MiB" and B2f's "flat across REJECT rows" assume neither, and B3c disables autocompaction for the same reason | Disable autocompaction on the probe table and incremental backups before `used0` (three lines in the test, marked `stage-4 fix D1`) | 2026-11-29: B2f/B2g and the claim unchanged; unit tier restarted from step 1 in a fresh copy (`src-u2`) | amended (`case-amended.md` B2e) |
| D2 | 1 (cluster, attempt 1) | B3e step 4 (and 6) | `$S n=1000 …` puts `n=` after the `-col … -port` options; stress rejected it (`Invalid parameter n=1000`, `cluster-attempt1-D2/stress-schema-C50.out`) before any load. The driver stopped and cleaned up | `n=<count>` right after `write cl=ONE`; all other options unchanged | 2026-11-29: B3f/B3g unchanged; cluster tier restarted from C50 step 1 (no reading had been taken) | amended (`case-amended.md` B3e) |

Unit attempt 1's readings are not used for the verdict; they are kept in `run1/unit-attempt1/` and reported in §4.2 part 6,
because they show the cap re-arming and a counting effect worth recording.

## 4. Run 1

**Scope:** both tiers, every value in §1. **Command logs:** `run1/unit/u2-driver.typescript` (unit restart),
`run1/unit-attempt1/unit-driver.typescript`, `run1/cluster/cluster-driver.typescript` (all five cluster runs),
`run1/cluster-attempt1-D2/cluster-driver.typescript`.

### 4.1 Readings

**Unit tier** (restart after D1; `run1/unit/probe-*.tsv`; `M = 101 MiB` = 105,906,176 B; `used0` ≈ 147,007 B in every method)

| Method | accepted rows (pred.) | first REJECT row | `value` / `used_bytes` at the last accepted row | limit `F%·M` | final `used_bytes` (bound) | spread over REJECT rows | state | bypass lines |
|---|---|---|---|---|---|---|---|---|
| fail 50 | **51** (50.4 ± 3) | 51 | 51 / 53,659,549 (row 49: 50 / 52,610,924) | 52,953,088 | 53,664,682 (≤ 55,050,240) | 5,133 B | `Full` from row 50 | LWT ACCEPT, super ACCEPT, batch REJECT, system ACCEPT |
| fail 80 | **81** (80.7 ± 3) | 81 | 81 / 85,140,075 (row 79: 80 / 84,091,450) | 84,724,941 | 85,145,088 (≤ 86,822,093) | 5,013 B | `Full` from row 80 | same |
| disabled | **116** of 116 (all) | — | final `value` 116 | — | 121,863,735 (used0 + 116 MiB = 121,781,831; > 0.95·M = 100,610,867) | — | `Not Available` throughout | — |

- `accepted(80) − accepted(50)` = 30 (predicted 0.30·M = 30.3 ± 5).
- Boundary asserts in `probeFail80` passed (the test passed: `u2-probeFail80.antlog`, "Tests run: 1, Failures: 0, Errors: 0"); `EDGE fail55 ratio0.55 state=Full` (`u2-probeFail80.antlog`).
- No row was accepted after a row whose `value` exceeded F, and no row was rejected while the previous `value` was ≤ F.

**Cluster tier** (`run1/cluster/`; `total = 2048 MiB`; stress at 4,000 ops/s, 1,024-byte values; final `du` is after step 7's LWT probe and step 8's flush)

| Run | gossip `STUFFED` first / `FULL` first (s after node start of sampling) | first sample with `du + mem` > F% (MiB) | lag to `FULL` in samples | stress `Total errors` of 2,600,000 | accepted ops | final `du data/data` (MiB) | of which `cap` (LWT probe) | predicted band |
|---|---|---|---|---|---|---|---|---|
| C50 | +211 / +268 | +260 (1042.2) | 8 s (log tick: crossing ≈ 14 s before it) | 1,557,328 | 1,042,672 | **1086.5** (1,139,260,620 B) | 12.52 | [1024, 1220]; accepted 0.95–1.15 M |
| C80 | +358 / +423 | +406 (1646.3) | 17 s (≈ 15 s) | 956,569 | 1,643,431 | **1704.4** (1,787,170,790 B) | 12.52 | [1638, 1835] |
| C50-fast (T = 1 s) | +210 / +259 | +259 (1025.8, already `FULL`) | 0 s | 1,603,587 | 996,413 | **1038.9** (1,089,370,458 B) | 12.52 | [1024, 1095] |
| CDIS | no `DISK_USAGE` value at any sample | — | — | **0** | 2,600,000 | **2675.6** (2,805,588,921 B) | 0.01 | ≈ 2.6–2.9 GiB (2662–2970 MiB) |
| CALLOW | +227 / +283 | +259 (1039.3) | 24 s | **0** | 2,600,000 | **2675.6** (2,805,588,490 B) | 0.01 | ≈ CDIS |

- **Stop points:** C80 − C50 = **617.9 MiB** (predicted 614 ± 130). Stress data alone (`data/data` minus `cap`): C50 1073.96, C80 1691.86, C50-fast 1026.38 MiB, so the overshoot above F% is **50.0, 53.5 and 2.4 MiB**.
- **Error rate after `FULL`:** 20,000 errors per 5 s interval (= the 4,000/s throttle) from the interval after `FULL` to the end (`stress-C50.log`, intervals 265–650 s; same shape in C80 and C50-fast).
- **Server log** (`system-C50.log.gz` etc.): `Local data disk usage 53%(Full) exceeds failure threshold of 50%, will stop accepting writes` (C50, 01:46:10 UTC), `83%(Full)` of 80% (C80), `51%(Full)` of 50% (C50-fast), `56%(Full)` of 50% (CALLOW); `Write request failed because disk usage exceeds failure threshold` on the transport threads in C50/C80/C50-fast only.
- **LWT probe (C50, C80, C50-fast):** 200 of 200 `[applied] True`; `cap` grew to 13,130,589 B (12.52 MiB) after flush; the plain `stress` insert failed with `Guardrail replica_disk_usage violated: Write request failed because disk usage exceeds failure threshold`; the superuser insert succeeded; `count(*)` = 201 (`lwt-*.out`, `plain-*.out`, driver log). CALLOW: an anonymous plain insert was accepted (`plain-anon-CALLOW.out`, rc 0).
- **Stress stderr:** `grep -c` of the guardrail message = 3,114,657 (C50), 1,913,139 (C80), 3,207,175 (C50-fast), i.e. 2 × `Total errors` + 1, as A6 expected; 0 in CDIS and CALLOW.
- **Process checks:** every run ended with `LEFT-DAEMON: 0  LEFT-STRESS: 0`; the loop volume was unmounted at the end (`CLEANUP-DONE`).

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. Unit (restart): the capped and uncapped methods ran the same workload in fresh JVMs with
   the same `M` and `used0` within 16 B [observed: `probe-*.tsv` headers]; each accepted row added 1,048,625 B to
   `used_bytes` (row 0 → 1) [observed], so the arithmetic B2c assumed held after D1. Cluster: the yaml rendered the
   thresholds, `max_disk_size`, the authenticator and the ports for each run [observed: driver log, `grep -n` of the yaml];
   the node ran with `-Xmx2G`, G1, and in C50-fast `monitor_interval_ms=1000` [observed: process arguments in the driver log];
   autocompaction was disabled before the load [observed: driver log]; every run started on a fresh 10 GiB volume
   [observed: `mkfs`/`df` lines]; stress held 3,996–3,999 op/s in every run [observed: `stress-*.out`].
2. **Readings.** As in §4.1. Nothing unusual in the primary observables. Secondary: the C50-fast overshoot difference (part 6).
3. **Matched rows.**
   - **B2g row 1 "Rejections begin on the first row after `value` first exceeds F; `used_bytes` then flat; accepted ≈ F/100·M − U for both F → Claim confirmed at unit level":** first REJECT at the row after `value` 51 (F 50) and 81 (F 80); flat within 5.1 KB over 65 and 35 REJECT rows; accepted 51 and 81 against 50.4 and 80.7 [observed: `probe-fail50.tsv`, `probe-fail80.tsv`].
   - **B2g row 2 "`probeDisabled` grows past 0.95·M while the capped runs stop near F% → positive control moved":** 121.9 MB = 115% of `M`, `value` 116 [observed: `probe-disabled.tsv`].
   - B2f bypass and edge predictions held: LWT, superuser and system writes ACCEPT, the user batch REJECT; `EDGE … state=Full` [observed].
   - **B3g row 1 "C50 and C80 stop within their bands, about 614 MiB apart; CDIS reaches about 2.7 GiB → Claim confirmed":** 1086.5 and 1704.4 MiB, 617.9 MiB apart; CDIS 2675.6 MiB (2.61 GiB) [observed: `FINAL-DU` lines in `cluster-driver.typescript`].
   - B3f's other capped-run predictions held: `STUFFED` after 40% / 70%, `FULL` within T + 5 s of the crossing sample, error rate equal to the throttle after `FULL`, C50 accepted 1.04 M (band 0.95–1.15 M), LWT 200/200 applied and +12.52 MiB, plain user rejected with the predicted message, superuser accepted. CALLOW: `FULL` in gossip and log, 0 errors, `du` = CDIS [observed].
   - **B3g row 2 "C50-fast overshoot smaller than C50's by roughly R·29 s → overshoot is the monitor lag":** matched in direction and size of effect, not in amount: the overshoot fell from 50.0 to 2.4 MiB, a difference of 47.6 MiB against B3f's 125 ± 40 (part 6).
4. **Excluded rows.** Unit: "ACCEPT with `value` > F and `state=FULL`" — none; "`state` stays SPACIOUS/STUFFED with `value` > F" — `Full` on the first row with `value` > F; "rejections while `value` ≤ F" — none; "`accepted(80) ≈ accepted(50)`" — 81 vs 51; "`probeDisabled` stops below 0.95·M" — 115%; "user-LWT REJECT", "user-batch ACCEPT", "EDGE STUFFED" — the opposite was observed. Cluster: "`du` keeps rising to the attempted volume with `FULL`" — capped at 1086.5 / 1704.4 MiB vs 2675.6 in CDIS; "no `FULL` while `du + mem` > F% for more than T + 10 s" — at most 24 s (CALLOW), 8–17 s in the capped runs; "stop points equal" — 617.9 MiB apart; "CDIS stops early" — 2675.6 MiB; "final `du` above the band by > 100 MiB" — all inside their bands; "CALLOW rejects writes" — 0 errors; "LWT inserts rejected" — 200/200 applied; A7 "C50-fast overshoot not smaller (< 40 MiB difference)" — 47.6 MiB smaller.
5. **Observed vs. inferred.** The cap verdict rests on observed readings (stop points, error counts, gossip states, log
   lines, `du`). Inferred: (i) that the rejected stress writes were rejected by `validateDiskUsage` [inferred from the
   message text `Write request failed because disk usage exceeds failure threshold`, which only `Guardrails.replicaDiskUsage`
   produces (`Guardrails.java:448-456`), and from the errors starting with `FULL`]; (ii) the lag explanation of part 6
   [inferred from the 30 s tick times in the log and the sample times].
6. **Deviations and gaps.**
   (a) D1 and D2 (§3), each fixed and its tier restarted.
   (b) **C50-fast overshoot difference.** B3f predicted C50's overshoot to exceed C50-fast's by `R·(30−1) s` ≈ 125 MiB
   (± 40); it exceeded it by 47.6 MiB. The overshoot is the write volume between the crossing and the next monitor tick,
   and that wait is the crossing's phase within the 30 s period, not a full period: in C50 the counted sum crossed 1024 MiB
   at about epoch 1796003156 (samples 1008.2 MiB at …152, 1042.2 at …161) and the `FULL` tick logged at 01:46:10.263 UTC
   = …170.3, about 14 s later; in C80 about 15 s. At about 4 MiB/s that is 50–60 MiB, matching the 50.0 and 53.5 MiB
   overshoots. B3f took the worst-case lag as the expected one (its C50 and C80 bands use `R·T` correctly as the upper
   bound). The B3g lag row matches in kind (the overshoot shrank 21× with T) but not in the stated amount; the A7 row
   (< 40 MiB) does not match either. This observable carries no claim row; recommendation R2.
   (c) Final `du` includes the 12.52 MiB LWT probe in the capped runs (R3); all bands hold with or without it.
   (d) The unit tier's `used_bytes` is the check's own operand; the real-disk measurement is the cluster tier's `du -sb`,
   which tracked the same stop points (gap named in §1.1).
   (e) **Unit attempt 1 (not used for the verdict, `run1/unit-attempt1/`).** With the unit yaml's incremental backups, the
   counted operand reached F% at about half the data (27 and 39 rows accepted instead of 51 and 81), because hard-linked
   backups are counted twice by `folderSize`; and after the cap bound, compaction alone pushed the counted usage to 81%
   (F 50) and 110% (F 80) of `M` while every user write was rejected, after which the cap re-armed (rows 62–63 accepted at
   78–79%, rejected again from 82%). Both are consistent with A3 step 7 (compaction is not prevented) and A2 (apparent
   size); the double counting of hard links is an operand property the case does not mention (section D).
   (f) Not tested: a second node (gossip to a remote coordinator), optional in B3c.
7. **Core question.** The constraint caps the resource. On a real node, data-directory usage stopped at 1086.5 MiB with
   fail = 50% and 1704.4 MiB with fail = 80% of a fixed 2048 MiB, 617.9 MiB apart, while the same 2.7 GiB workload filled
   2675.6 MiB with the guardrail disabled; the stop came from the disallow branch (gossip `FULL`, the
   "will stop accepting writes" log line, and every later user write rejected with the replica-disk-usage message), with an
   overshoot of one partial monitor interval of writes (50–54 MiB at 30 s, 2.4 MiB at 1 s). In process, the given line
   decided `FULL` on the first row whose ceiling percentage exceeded F, and the accepted rows followed F exactly
   (51 vs 81). The traced bypasses held at runtime: single-statement LWTs, superusers, internal clients, and every client
   under `AllowAllAuthenticator` (CALLOW: `FULL`, 0 rejections, usage = uncapped).

## 5. Self-check

| Part | Check | Holds? | Note |
|---|---|---|---|
| 1 | Validity statements against raw files | holds | re-read the `probe-*.tsv` headers, the yaml `grep -n` and process-argument lines, the `mkfs`/`df` lines and the `Op rate` lines in the driver log |
| 2 | Unit numbers | holds | recomputed from `run1/unit/probe-*.tsv` with a separate script: accepted 51/81/116, first REJECT 51/81, limits, final bounds, REJECT spreads 5,133/5,013 B, no accept after `value` > F, no reject after `value` ≤ F |
| 3 | Cluster numbers | holds | re-read the five `FINAL-DU` lines and the `=== RUN` markers in `cluster-driver.typescript`, `Total errors` in `stress-*.out`, gossip state counts per `samples-*.csv` (CDIS: no value in 85 samples), the guardrail log lines; C80 − C50 = 647,910,170 B = 617.9 MiB |
| 4 | Inferred statement (i): rejections are the guardrail's | holds | the message text is unique to `replicaDiskUsage` (`Guardrails.java:448-456`); the plain `stress` insert after the load got the full guardrail message; errors start in the stress interval after `FULL` and run at the throttle |
| 5 | Inferred statement (ii): lag explanation | holds as an explanation | tick times from the log (01:46:10.263 → 1796003170.3) against samples; it affects only the secondary C50-fast row, not the claim |
| 6 | Logic: readings lead to the matched rows and answer the core question | holds | the claim rows (B2g 1–2, B3g 1) need stop points following F, a moving positive control, and disallow evidence; all three are observed in both tiers |
| 7 | Restarted tiers used the fixed runbooks only | holds | B2f/B2g/B3f unchanged across the three hashes (diff of `case-amended.md` versions touches B2a, B2e, B3a, B3d, B3e and one added B3g row) |

## 6. Run 2

Not run. The conclusion rests on observed readings, the self-check holds in every part, and the result neither refutes the
case nor depends on an unsettled part.

## 7. Agreement criteria

Not applicable (no run 2).

## 8. Verdict and feedback

| Field | Value |
|---|---|
| **Claim tested** | B1: with `PasswordAuthenticator` and an ordinary role, non-conditional CQL writes are rejected once the counted data usage exceeds `F%` of `total`, so the data directory stops growing at `F% × total` plus one monitor interval of writes; single-statement LWTs, superusers and every client under `AllowAllAuthenticator` escape the cap |
| **Unit tier** | **Confirmed — caps** (B2g rows 1–2; bypass and edge predictions held) |
| **Cluster tier** | **Confirmed — caps (with the traced bypasses)** (B3g row 1; B3g row 2 matched in kind, the C50-fast difference was 47.6 MiB against 125 ± 40, §4.2 part 6) |
| **Effect on the constraint** | `caps only on some paths (bypass)`: caps ordinary users' non-conditional writes at `F%` of the counted total, with a partial-interval overshoot; single-statement LWTs, superusers, internal clients and `AllowAllAuthenticator` bypass it (all confirmed at runtime) |
| **Outcome class** | **true positive** (estimate `positive`; both tiers Confirmed, effect caps with a recorded bypass) |
| **Section D** | filled in `case-amended.md` (dated 2026-11-29), final sha256 `6d6ea7757cded81eb8eff7d9f519db89f73c06d275b044d5b4fde66d05b6cc2e` |
| **Amendments** | A1–A7 (audit), D1 (B2e), D2 (B3e), all dated in `case-amended.md` |
| **For stage 3 / the index** | R2 (the C50-fast band), R3 (LWT bytes in the final `du`); the hard-link double counting of `getRawSize()` when incremental backups are on (§4.2 part 6e) belongs in A2 as an operand property |
| **Left on the node** | `pc72:/mydata/jingsong-cass-s4/o158/` (2.5 MB: samples, stress summaries and interval logs, LWT/plain outputs, gzipped system logs and driver log, unit TSVs and ant logs, harness); source copies, build output, loop volume and stress stderr deleted; no process left; lock released |

