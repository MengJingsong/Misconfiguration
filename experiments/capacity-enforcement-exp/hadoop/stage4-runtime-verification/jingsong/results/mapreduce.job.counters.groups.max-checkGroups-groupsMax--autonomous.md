# mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous — stage-4 results  <!-- file: results/mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous.md -->

> **Case:** `mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous` (Jingsong's Hadoop queue, order 51; `Limits.java:117`, `if (size > groupsMax)` in `Limits.checkGroups(int)`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Not confirmed — caps** (row UV4: every operand item exact, but R1 = bpi(g=500)/bpi(g=50) = 11.96 against the frozen band 7–11); cluster **Not confirmed — undetermined** (row K6: every A7 item holds except `made=<g>`; the maps made g − 1 = 499 / 49 groups because each map already holds one counted user group, `File Input Format Counters`)
>
> **Outcome class:** **undetermined** — stage-3 estimate `positive`; neither tier settled the effect (unit Not confirmed, cluster Not confirmed), so no weak class applies ([definition](../../../../stage4-runtime-verification/README.md#outcome-class), weak classes rule of 2026-10-29). Owner call in §8: both misses are arithmetic of the frozen prediction, not of the cap; read without them the tiers are UV2 and K3 (Confirmed — caps) and the class **true positive**.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4 and A7/A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o51/`: `run1/` holds the logs copied off the node (`run1/logs/`, 8.7 MB, the whole run folder's logs),
`harness/` the instruments, and the case file `mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous.md` (same folder)
carries the dated amendments A1–A8 and section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Not yet in the repository (repository HEAD `6721451b5` at the start, `b2766a719` at the freeze); the file stage 3 wrote at `~/writeup-hadoop/out/o51/` had sha256 `48027925ad9ed2a824e29050d1c4508e1290cdad8eb2b0fa453c3a7e41d93d36` (copy `run1/case-as-filed.md`). **Frozen version (after amendments A1–A8, 2026-12-03 11:23:57 MST = 13:23:57 EST, before any reading): sha256 `20b91a863e7d1dba90fdabecd237189557f2bbf280d47e97e06fb5c1a9102dc5`** (read-only copy `run1/case-amended.FROZEN.md`). Section D was added after the run, so the case file now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `bb949845cc07da04f5992717e5258895faff303398daed3fbaaa7230584ad54a`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `8f38b827e32bf5e1d1440e821f58a0c822f778ca543ac2acf5d964c74f3b175e`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestGroupsMaxProbe.java` (B2a verbatim, md5 `12d0d0e6`), `GroupsProbe.java` (B3a verbatim, `f8fd22e8`), `unit-run.sh` (B2e + A1/A2, `425e70ca`), `cluster-run.sh` (B3a/B3e + A5/A6, `3590d5e1`), `driver.sh` (`453cd147`). After run 1, for the self-check only: `supp-unit.sh`, `supp-unit-serial.sh` (replicates, §5). Instrument checks before the freeze: `unit-run.sh --compile-only` 11:22:31–11:22:42 MST, `BUILD SUCCESS` (test file added, `git status` shows only the new `counters/` test dir); `GroupsProbe.java` compiled with JDK 8 `javac` against the base distribution's `hadoop classpath` (three classes); `bash -n` on the scripts. Known-answer checks inside run 1: the `@BeforeClass` asserts (`Limits` holds the arm's g and CMAX) and control CB (counter limit). |
| **Tiers and values** | Unit: g ∈ {10, 50, 500, 5000}, G = 2000, CMAX = 10⁶, K = 2000 / 2000 / 800 / 200 (A2); writer W (2000-group file); controls CA50/CA500 (G = 30, K = 10000) and CB (g = 5000, CMAX = 100). Cluster: pseudo-distributed on `pc91`, 8 maps (NLineInputFormat, 1 line each), 1 reducer; site `mapreduce.job.counters.groups.max` = 50 (B0, G = 0), 5000, 500, 50 (G = 2000), arm D site 50 + job `-D …=5000`; `mapreduce.job.counters.max` = 10⁶; `maxattempts` = 1. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes (or a count with a byte size) | Met | A2/B1: count of user counter groups per `Counters`; byte size = retained heap per group (B2d, B3d). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Unit 10 / 50 (default) / 500 / 5000; cluster 50 / 500 / 5000 + arm D. |
| A. Core question | real resource measured, not only the counter | Met | Unit: used heap after 3 × `System.gc()` per instance; cluster: AM `jmap -histo:live` instances and live total. Gap named in B2d/B3d (class-wide counts include aggregates). |
| A. Core question | usage driven to the limit and past it | Met | G = 2000 against g ≤ 500; g = 5000 arm is the non-binding control. |
| A. Core question | positive control (negative estimate) | n/a | Estimate `positive`; g = 5000 is the control (B2h, B3h). |
| B. Logic | each step says what it establishes | Met | B2g/B3g, B2h/B3h. |
| B. Logic | prediction in numbers or a clear relation | Partly → Met (A3, A7) | Unit ratio bands kept; "≈" cells made explanatory; cluster "≈ 16,000", "above baseline" and "≤ 8 × g" made into bounds (P ≥ 14,400; T − H0 ≥ 4 MB; P ≤ 19(g+1) + B). |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Verdict and Effect per row, row order, catch-alls added. |
| B. Logic | confirmation needs ceiling-follows-knob and disallow evidence | Met | Unit: `throwAt`/`userGroups`/violation message and `readFields` rejection; cluster: AM `Unable to read call parameters … Too many counter groups`, task exit 65. |
| B. Logic | alternative explanations and their controls | Partly → Met (A7) | B3g row 3 ("> 8 × 501") would count the job's final aggregates and the coalesced pending status as oversize reports; bound widened with the cited sources (A7). |
| C. Specific | a human can follow it | Met | Estimate, B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `-am install` would write the shared `~/.m2`; `start-dfs.sh` needs SSH to localhost; `minimum-allocation-mb` default 1024 lets only 7 of 8 maps run at once. |
| C. Specific | values, workload, commands, observables, stop conditions exact | Partly → Met (A2, A6) | K too small for B2d's own noise estimate; JDK 8 `jcmd` has no `GC.heap_info`; no JobHistory server so the client may not print counters. |
| D. Runnable | harness and prerequisites | Met | `pc91` (`node0.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2, 673 GB free on `/mydata`, 123 GiB available RAM, no Java process, none of the Hadoop ports listening; lock taken 11:14:42 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | Unit heap ≤ 160 MB per arm in 2 GB; cluster 8 × 512 MB + AM 1 GB + reducer 512 MB ≤ 8 GB (with A5). |
| D. Runnable | load-bearing citations spot-checked | Met | `systems/hadoop/source` (`git status` clean): `Limits.java:40-53,96-125` (check at **`:117`**, records `firstViolation` without throwing; `checkCounters` throws on a recorded violation), `AbstractCounters.java:90,105-131,212-232,310-316,389`, `AbstractCounterGroup.java:76-79,168-176`, `LimitExceededException.java` (extends `CountersExceededException`), `Task.java:703-721,851-940` (exit 65 after 3 failures), `YarnChild.java:82-83` (only `Limits.init` caller in main code), `MRAppMaster.java:1672-1673`, `ConfigUtil.java:41-46`, `Server.java:2885-2893`, `TaskStatus.java:486-489`, `TaskAttemptListenerImpl.java:385-386,439-440,480`, `TaskAttemptImpl.java:2507-2511`, `JobImpl.java:1793-1811`, `TestCounters.java:116-129`, `hadoop-project/pom.xml:187,2467`. All as cited. **Not checked at the audit:** which groups are framework groups (`CounterGroupFactory.java:58-59`, see §4.2 cluster 5). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, `mvn -o test` per arm | A1 (2026-12-03) | Never install into the shared `~/.m2`. |
| 2 | Larger K per arm (2000 / 2000 / 800 / 200; 10000 in control a) | A2 | B2d's "GC noise of a few MB" against deltas of 1–5 MB at K = 200. |
| 3 | Decidable unit items | A3 | "≈" cells not decidable. |
| 4 | Unit verdict rows with order | A4 | Every outcome needs a row. |
| 5 | Distribution copy, `--daemon`, no SNN/JHS, `minimum-allocation-mb=512`, timeouts | A5 | No SSH to localhost; 8 maps must run at once; bounded waits. |
| 6 | Heap from the histo `Total`; P, T, B, H0 defined; outcome from `yarn application -status` and `.jhist` | A6 | JDK 8 `jcmd`; no JHS. |
| 7 | Cluster bounds incl. aggregates and the coalesced status | A7 | B3g row 3 could refute on aggregates alone. |
| 8 | Cluster verdict rows with order | A8 | Every outcome needs a row. |
| 9 | Count the task's own generic groups (`File Input Format Counters`) in `made` and in B1's operand | Left for stage 3 (found in the run, §8) | Changes B3f. |
| 10 | Unit heap: compare per-group slopes from large arms, not ratios of small-arm deltas (arm-dependent offsets of several MB) | Left for stage 3 (§5, §8) | Changes B2f. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon log lines UTC) |
| Node | `pc91` = `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 32 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); `jps`/`jmap` from the same JDK |
| Build tool | Maven 3.6.3, offline (unit tier); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster tier, copied to the run folder) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` (repository `6721451b5`) → `$R/src` |
| Case-file commit / harness | not committed (frozen sha256 `20b91a86…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB, 6 % used) |
| Run folder | `pc91:/mydata/jingsong-s4/mapreduce.job.counters.groups.max-checkGroups-groupsMax-run1/` (8.6 MB left: `logs/`, `harness/`, `conf/`, `probe/`; same logs as `run1/logs/`) |

## 3. Runbook defects

None. Every step ran as written in the amended file (A1–A8 were made at the audit, before run 1).

## 4. Run 1

**Scope:** both tiers, all arms. One detached driver (`harness/driver.sh`, PID 1575117, recorded in
`/mydata/s4/DRIVER-jingsong-h51.pid`, exited by itself at 11:33:31 MST). **Command logs:** `run1/logs/driver.log`,
`run1/logs/unit/mvn-*.log`, `run1/logs/cluster/*-client.log`. Times: unit 11:24:00–11:25:37 MST; cluster 11:25:37–11:33:31 MST
(B0 11:26, G5000 11:28:01–11:29:58, G500 11:30:18–11:31:00, G50 11:31:18–11:32:00, D 11:32:18–11:33:00).

### 4.1 Readings

**Unit tier** — every arm `Failures: 0, Errors: 0` (`run1/logs/driver.log`); `PROBE` lines from
`run1/logs/unit/<arm>/org.apache.hadoop.mapreduce.counters.TestGroupsMaxProbe-output.txt`.

| Arm | g / G / K / CMAX | throwAt | userGroups | violation | readFields (partial) | heapDelta (B) | bpi (B) | A3 |
|---|---|---|---|---|---|---|---|---|
| W | 5000 / 2000 / – / 10⁶ | – | – | – | `PROBE wrote 2000 groups` (55,785 B file) | – | – | holds |
| U10 | 10 / 2000 / 2000 / 10⁶ | 10 | 11 | `… 11 max=10` | rejected (10) | 10,005,616 | 5,002 | holds |
| U50 | 50 / 2000 / 2000 / 10⁶ | 50 | 51 | `… 51 max=50` | rejected (50) | 23,867,096 | 11,933 | holds |
| U500 | 500 / 2000 / 800 / 10⁶ | 500 | 501 | `… 501 max=500` | rejected (500) | 114,192,040 | 142,740 | holds |
| U5000 | 5000 / 2000 / 200 / 10⁶ | −1 | 2000 | null | accepted (2000) | 112,238,752 | 561,193 | holds |
| CA50 | 50 / 30 / 10000 / 10⁶ | −1 | 30 | null | – | 86,184,768 | 8,618 | holds |
| CA500 | 500 / 30 / 10000 / 10⁶ | −1 | 30 | null | – | 86,246,584 | 8,624 | holds (diff 0.07 %) |
| CB | 5000 / 2000 / 200 / 100 | 100 | 101 | `Too many counters: 101 max=100` (201 × root) | – | −4,067,944 | −20,339 | holds |

**R1** = 142,740 / 11,933 = **11.96** (band 7–11: **outside**). **R2** = 561,193 / 142,740 = **3.93** (band 3–4.5: inside).
Every heapPerInstance `PROBE exception` line has the arm's root message (U10 2001 × `… 11 max=10`, U50 2001 × `… 51 max=50`, U500 801 × `… 501 max=500`; the extra line is `findCounterPath`'s).

**Cluster tier** — sampler lines `run1/logs/cluster/<arm>-am.log` (raw histo lines `<arm>-histo-raw.txt`), outcome `<arm>-appstatus.txt`,
map `PROBE` lines from `<arm>-nmlogs/<app>/container_*/stderr`, AM `syslog` = `…/container_*_000001/syslog`.

| Arm | site / job g | Final-State | maps' PROBE | AM `Unable to read call parameters` / message | task `Last retry, killing` / `Exit code: 65` | P = max GG | T = max TOTAL (B) | samples |
|---|---|---|---|---|---|---|---|---|
| B0 | 50 / – (G = 0) | SUCCEEDED | 8 × `made=0 err=none` | 0 | 0 / 0 | **16** (= B) | 19,322,144 (= H0) | 18 |
| G5000 | 5000 | SUCCEEDED; client prints 2000 `probe.g*` groups (`Counters: 2055`); `.jhist` 2000 distinct names | 8 × `made=2000 err=none` | 0 / none | 0 / 0 | **20,016** | 88,157,144 | 21 |
| G500 | 500 | FAILED (`Task failed task_…_0003_m_000000`) | 8 × **`made=499`** `err=…LimitExceededException: … Too many counter groups: 501 max=500` | 18 / 40 × `Too many counter groups: 501 max=500` | 2 / 2 | **0** | 18,779,184 | 8 |
| G50 | 50 | FAILED | 8 × **`made=49`** `err=… 51 max=50` | 18 / 40 × `… 51 max=50` | 2 / 2 | **0** | 18,606,760 | 8 |
| D | 50 / −D 5000 | FAILED | 8 × `made=2000 err=none` | 18 / 36 × `… 51 max=50` | 2 / 2 | **0** | 18,154,816 | 8 |

A7 bounds: G5000 P ≥ 14,400 (20,016 holds); T − H0 = 68,835,000 ≥ 4,000,000 (holds; the maximum is the AM's first sample at start-up — the
hold-phase values also meet it: G5000 max of samples 3+ 21,966,792 vs B0 16,782,536, difference 5,184,256). G500 P ≤ 19 × 501 + 16 = 9,535; G50
P ≤ 985; D P ≤ 985 (all 0). G5000 GG over time: 0, 0, 0, 0, 6,245, 13,291, then 16,008 (= 8 × 2001) for 45 s, 20,016 after the job's final
aggregates. B0's 8–16 GG are one generic group per map attempt (plus the reducer's `Shuffle Errors`), with no probe group.
Client exit codes 0 / 0 / 1 / 1 / 1; no job hit its timeout (`run1/logs/driver.log`). One attempt per failed map task (`_0` only);
speculation scheduled one extra map attempt in B0 (`m_000003_1`, ran) and one in G5000 (`m_000002_1`, killed before it ran).

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid (UV0 does not fit): every arm `Failures: 0, Errors: 0`, so each `@BeforeClass` saw `Limits` hold the arm's g and
   CMAX; all `PROBE` lines present; W wrote 2000 groups; CB's root is the counters message; CA50/CA500 differ by 0.07 %
   [observed: `run1/logs/driver.log`, `run1/logs/unit/*/…-output.txt`].
2. **Readings** — the operand is exact at every g; heap per instance rises with g (5,002 / 11,933 / 142,740 / 561,193 B) but CB's delta
   is negative although each of its 200 instances holds 101 groups.
3. **Matched row** — **UV4**: every A3 (1) item holds, R2 is in its band, **R1 = 11.96 is above the band 7–11**, and the readings are not
   flat (R1, R2 > 1.5) [observed].
4. **Excluded rows** — UV0 (item 1). UV1: `userGroups` = g + 1 and `throwAt` = g at every g < G; `readFields` rejected with g groups.
   UV2: R1 outside its band. UV3: not flat.
5. **Observed vs. inferred** — inferred: that the R1 miss is an instrument offset, not a non-linear per-group cost (§5, part 5).
6. **Deviations and gaps** — none from the frozen runbook.
7. **Core question** — the group count is capped exactly at g + 1 in the creating object and at g on deserialization; retained heap
   follows the key (U5000/U500 3.93; ≈ 280 B per group from the two large arms), but the small-arm ratio missed the frozen band.

**Conclusion (unit):** UV4 — **Not confirmed — caps**.

**Cluster tier**

1. **Validity** — valid (K0 does not fit): all four daemons up (`run1/logs/cluster/jps-start.txt`), no job timed out, B0 SUCCEEDED with
   B = 16 < 50, G5000's tasks did not fail [observed].
2. **Readings** — G5000 moved the AM to 16,008 live groups (8 × 2001) and about 5 MB more live heap than B0; in G500, G50 and D the AM
   rejected every status report that carried probe groups and never held one (P = 0); each job failed with two attempts exiting 65
   after `Last retry, killing` (the others were killed with the job).
3. **Matched row** — **K6** (catch-all): the only A7 item that fails is `made=<g>`: the maps made **499** (G500) and **49** (G50) groups,
   not 500 and 50 [observed: `G500-nmlogs/*/*/stderr`, `G50-nmlogs/*/*/stderr`]. Every other A7 item of G5000, G500, G50 and D holds.
4. **Excluded rows** — K0 (item 1). K1: P(G5000) = 20,016 ≥ 14,400 and T − H0 = 68.8 MB ≥ 4 MB. K2: no map made > g, G500/G50 FAILED,
   P = 0. K3 and K5 both require `made=<g>`; K4 requires D SUCCEEDED (it FAILED).
5. **Observed vs. inferred** — inferred: why `made` = g − 1. `CounterGroupFactory.java:58-59` registers only `TaskCounter` and
   `JobCounter` as framework groups, so `File Input Format Counters` (`FileInputFormatCounter`), which a new-API map creates when it
   opens its split (before `setup`), is a generic group counted against the limit [inferred from the source; consistent with the task's
   own message `Too many counter groups: 501 max=500` at `made=499` — 499 probe groups + 1 input-format group + the failing `probe.g499`
   = 501 — and with B0's one generic group per map attempt in the AM]. The task therefore held exactly g + 1 user groups, as B1 says.
6. **Deviations and gaps** — none from the frozen runbook. Gap: the class-wide count cannot show a per-attempt count; here it is 0 in the
   limited arms, so the gap does not matter.
7. **Core question** — the AM's retained counter groups follow the key: 16,008 (+ 4,008 final aggregates) with g = 5000 against 0 with
   g = 500, 50 and with the per-job raise (arm D: the AM applies its site value, A1 as traced). The disallow branch fired in every
   limited arm (AM rejections, task exit 65). The frozen task-side count was off by the one generic group stage 3 did not count.

**Conclusion (cluster):** K6 — **Not confirmed — undetermined** (frozen effect of the catch-all row).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/logs/driver.log` (8 unit arms `Failures: 0, Errors: 0`; client rc 0/0/1/1/1, no `TIMEOUT`), `cluster/jps-start.txt`, `cluster/*-appstatus.txt`, `cluster/leftover-after-stop.txt` (empty). |
| 2. Readings | yes | Re-grepped every `PROBE` line in `unit/*/…-output.txt`; recomputed P, T and the hold-phase maxima from `cluster/*-am.log` (script output in this session: B0 16 / 19,322,144; G5000 20,016 / 88,157,144; G500, G50, D 0); re-counted `Unable to read call parameters` (18 each) and the messages in the AM syslogs, `Last retry` and `Exit code: 65` (2 each), map `PROBE` lines (8 per arm). |
| 3. Matched row | yes | Unit: A4 order applied; UV4's condition is "A3 (1) holds, R1 or R2 outside its band, not UV3". Cluster: A8 order applied; `made` = 499 / 49 fails K3 and K5; K6 is the first row that fits. |
| 4. Excluded rows | yes | As §4.2; K2's "made > g" does not fit (499 < 500). |
| 5. Observed vs. inferred | yes, with a recorded caveat | (a) Unit R1: **supplementary replicates after run 1** (`run1/logs/supp-unit.log`, same harness, not used for any row): U50 11,922 / 11,923 / 11,920, U500 142,673 / 142,750 / 142,676, U10 4,993, CB −20,348 — the readings are reproducible to 0.1 %, so R1 ≈ 11.97 is not random noise. With `-XX:+UseSerialGC` (`run1/logs/supp-unit-serial.log`) every delta drops by 1–14 MB (U50 10,391, U500 139,069, U5000 556,250, CA50 8,333, CB −34,645, **U10 −1,816**). A negative delta for 11 or 101 retained groups per instance shows that the before/after used-heap difference carries an arm-dependent offset of several MB that is not counter data; U50's 24 MB delta needs only +2.1 MB for R1 ≤ 11. The source of the offset was not identified. The per-group slope from the two large arms, (561,193 − 142,740) / 1,499 = 279 B, matches the AM's ≈ 5.2 MB / ≈ 20,000 groups ≈ 260 B. (b) Cluster `made` = g − 1: read from `CounterGroupFactory.java:58-59` and the task's own violation message. Neither inference changes a row. |
| 6. Deviations and gaps | yes | None from the runbook; the T maximum falls on a start-up sample (recorded with the hold-phase value, which also meets the bound). |
| 7. Core question | yes | Both tiers show the cap and the disallow branch; both verdicts are Not confirmed only on frozen numeric items that are wrong for reasons outside the claim (§8 owner call). |

### 5.2 Run 2?

**No** (2026-12-03). Both tiers' readings are exact or reproducible (unit replicates within 0.1 %); a run 2 would reproduce the same two
misses of the frozen prediction, which are design issues for stage 3, not uncertain readings.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined** — unit Not confirmed (UV4), cluster Not confirmed (K6); no weak class
applies (the weak rule needs a unit tier that is Confirmed or Refuted).

**Claim tested (B1):** with `mapreduce.job.counters.groups.max = g` and a workload that tries to create G > g user counter groups, a
`Counters` object never holds more than g + 1 user groups in the creating JVM and the AM never retains more than g user groups per accepted
task report, so retained counter-group heap scales with min(G, g + 1), not G; with g ≥ G all G groups are held. "Confirmed" means this claim
held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Not confirmed** (UV4) | caps | run 1 + self-check | 2026-12-03 |
| Cluster | **Not confirmed** (K6) | undetermined (frozen catch-all) | run 1 + self-check | 2026-12-03 |

**Outcome-class reason:** estimate `positive`; neither tier Confirmed or Refuted → undetermined.

**Owner call.** Both misses are in the frozen arithmetic, not in the cap:
- Unit: R1 = 11.96 against 7–11 (reproducible). The operand is exact at every g, R2 = 3.93 is in its band, and the used-heap delta carries
  arm-dependent offsets of several MB (CB −4.07 MB with 101 groups per instance; U10 negative under Serial GC). Read as an instrument
  artefact, the unit row is **UV2 — Confirmed — caps**.
- Cluster: maps made g − 1 because `File Input Format Counters` is a counted generic group the trace did not count; the task still held
  exactly g + 1 user groups and every other A7 item held (AM 16,008 groups at g = 5000 vs 0 at g = 500 / 50 / arm D; rejections; exit 65).
  Read with `made` = g − 1, the cluster row is **K3 — Confirmed — caps**.
- With both, the class is **true positive**; with only one, it stays undetermined.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first):**
- **`File Input Format Counters` / `File Output Format Counters` count against `mapreduce.job.counters.groups.max`.**
  `CounterGroupFactory.java:58-59` registers only `TaskCounter` and `JobCounter` as framework groups, so every new-API map spends one of the
  user's groups before user code runs (observed: `made=499` at g = 500).
- **A per-job raise of the limit is ignored by the AM** (arm D, as A1 traced): the tasks accept 2000 groups, the AM (site value 50) rejects
  every status report, and the job fails. Only `YarnChild` calls `Limits.init(job)`; cf. MAPREDUCE-5875 (from memory, not checked: counter-limit
  consistency across client, AM and task) — check its status.
- **The failure is opaque.** The task's `getCounter` throws at the limit; even when user code catches it, the task dies about 9 s later
  (three rejected status updates, `Last retry, killing`, exit 65). The AM logs a WARN with a stack trace per rejected RPC
  (18 per job here); the client sees only `Task failed task_…_m_000000`, with no attempt diagnostic naming the counter limit.
- Retained heap per counter group with one counter is about 260–280 B (unit slope 279 B; AM ≈ 5.2 MB for ≈ 20,000 groups), so the default 50
  bounds a task report's user groups to roughly 14 KB.
- `mapreduce.map.maxattempts=1` does not stop speculative attempts (B0 ran `m_000003_1`); harmless here.

**Feedback filed:** section D of the case file at `~/writeup-hadoop/out/o51/` (outside the repository; the repository's case file,
`_INDEX.md` and HANDOFF are not edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc91:/mydata/s4/NODE-LOCK` taken 11:14:42 MST, released 11:39:38 MST; `DRIVER-jingsong-h51.pid` removed after the driver
had exited (11:33:31). Daemons stopped by `cluster-run.sh` (`run1/logs/cluster/leftover-after-stop.txt` empty; `yarn --daemon stop nodemanager` used its own
`kill -9` fallback after 5 s). Checked afterwards: no Java process of any user on `pc91`, no driver or harness
process, none of ports 9000/9870/8088/8030–8033/8042/13562 listening. Deleted on the node: the distribution copy, source copy, `dn`, `nn`,
`nm-local`, `nm-logs`, `tmp`, `pids`, and the serialized counters file (container logs were copied to `logs/cluster/*-nmlogs/` first).
Kept: `logs/`, `harness/`, `conf/`, `probe/` (8.6 MB). Older run folders on `pc91` were not touched.
