# queueLimit-newBlockingQueue-capacity--autonomous — stage-4 results  <!-- file: results/queueLimit-newBlockingQueue-capacity--autonomous.md -->

> **Case:** [`queueLimit-newBlockingQueue-capacity--autonomous`](../../stage3-ai-deep-read/cases/queueLimit-newBlockingQueue-capacity--autonomous.md) (extension set `writeup-set-ext.csv` order 137; working copy with the stage-4 amendments and section D: `~/writeup-ext/out/o137/case-amended.md`, outside the repo)
>
> **Status:** run 1 done at both tiers; self-check holds; **unit Confirmed — caps (U1); cluster Confirmed — caps (K1, both repeats)** (2026-11-30 UTC)
>
> **Outcome class:** **true positive (TP)**
>
> **Agent:** autonomous (the suffix of the case-file stem). For an autonomous
> file, "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.
>
> **Session:** fresh stage-4 agent, 2026-11-29 (working as Jingsong), Claude Opus 5.5. A first attempt on 2026-11-25 was
> stopped mid-run; its run folder was moved aside on the node to `/mydata/jingsong-cass-s4/o137-partial-2026-11-25/`
> (not opened) and its local drafts (`~/writeup-ext/out/o137/partial-2026-11-25/`) were read for scripts only; none of
> its content counts as a reading, and every number below comes from this session's run.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `20a31663b`; the case file is in the repo at commit `fbf13e8c0`, sha256 `91d9a7599512d8386ae31f40ffaa468414243f247819dacbe222bf6a77290463` (copy `harness/case-as-filed.md`). Frozen 2026-11-30 01:27:38 UTC, before any reading, with amendments S4-A1 to S4-A7: sha256 `e26f09eabc2ed5345e9cce7e0606497e979f8ff775dfe06dc566595d61003004`. Runbook-defect amendments S4-A8 (unit, 01:29 UTC) and S4-A9 (cluster, 01:35 UTC), each made before its tier produced any reading: final sha256 **`cb7fb2e007c198f7142aca0c30915df9db82aafe2ec1bb7e26b2139d9bb333e9`** (`harness/case-frozen.md`; the run used this version for both tiers). sha256 of the frozen prediction and conclusion text (B2f…B2h, then B3f…B3h, S4-A3 and S4-A5 included; `harness/freeze-pred.txt`): **`519327e670b1307e4d311473f8cf9241517fb92a4a7c873a8ed9ac6268e07de4`**, the same before and after S4-A8 and S4-A9 (`harness/freeze-sha256.txt`). The amended file with section D is `~/writeup-ext/out/o137/case-amended.md` (with section D: sha256 `4ee0a5f329c3c5df41613b840a0225b28c8365cdc3d7b9035c832cc9ae7a64c2`; it differs from the run version only in section D). |
| **Harness** | `~/writeup-ext/out/o137/harness/` (outside the repo; to become `harness/queueLimit-newBlockingQueue-capacity--autonomous/`): `QueueCapO137Test.java` (B2e verbatim + S4-A2 + S4-A6), `run-unit.sh`, `setup-cluster.sh`, `run-arm.sh`, `run-cluster.sh`, `Poll137.java` (S4-A4 1 s JMX sampler), `slow-sampler.btm` (B3a verbatim), `o137.yaml` (B3c verbatim), `analyze-cluster.py` (S4-A5 readings and labels), `src-md5-repo.txt`. Not committed (no repo edits in this session). |
| **Tiers and values** | Unit (B2): Part A the shipped `Sampler.samplerExecutor` (limit 1000), N = 500 … 5000 samples of 60,000-byte keys with the sampler thread blocked; Part B `queueLimit` L ∈ {100, 1000, 10,000, `Integer.MAX_VALUE`} through the same builder, M = 20,000 tasks of 16 KiB; three repeats. Cluster (B3): one node, 4 GiB heap, Byteman 2 ms delay in `FrequencySampler.insert`, 1000 reads/s of 60,000-byte keys for 180 s; arms C-base, C1 (stock, limit 1000), C2 (rebuilt with `Integer.MAX_VALUE`, positive control), C0 (no delay, informational); C1 and C2 repeated (C1-r2, C2-r2). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 (S4-A1 to S4-A7 before the freeze; S4-A8, S4-A9 runbook defects, §3) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A1/A2: the limit counts tasks; each task's byte size is derivable (60,000-byte key; 16 KiB payload) and B2d/B3d measure heap bytes. |
| A | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Hard-coded constant (A1). Unit Part B varies the same builder field through 4 values incl. 1000; cluster uses two builds (1000 vs `Integer.MAX_VALUE`), a two-arm design justified by "not settable" (B2b, B3b). |
| A | real resource measured, not only the counter (gap named) | Met | Unit: `MemoryMXBean` used heap after GC; cluster: live class histogram (forced full GC). B3d names the gap (queue retained size inferred from deltas and the C2 slope). |
| A | usage driven to the limit and past it | Met | Part A to 5 × limit; Part B M = 20,000 > every finite L; cluster arrivals 1000/s vs ≤ 500/s service. |
| A | positive control (needed for a negative estimate) | Met (not required) | Estimate is positive; the uncapped arm (unit) and C2 (cluster) are positive controls anyway. |
| B | logic block mapped (B1 → B2/B3 → B2f/B3f → B2g/B3g) | Met | B1 states the count and heap claims and the refuting readings. |
| B | prediction in numbers | Met | B2f exact counts and MiB ±10 %; B3f ranges. |
| B | every plausible outcome has a row | Partly → Met after S4-A3, S4-A5 | Rows had no verdict labels and "≈", "flat", "∝", "keeps growing", "≫" were undefined. Labels U1–U5 / K1–K5 and thresholds fixed before any reading; S4-A5 additionally given a lower bound on the C1 plateau (row 1's "≈ 1000 × s"). |
| B | confirmation needs the ceiling following the knob and disallow evidence | Met | Part B pending = L; drops counted by the handler (unit), `_SAMPLE`/`TotalBlockedTasks` (cluster); conservation check in S4-A5. |
| B | alternatives have controls | Met | Uncapped arm / C2; C-base; drained / after-shutdown readings; flush before reads; caching off; `-a READS` only. |
| C | a human can follow it from the intro and B1 | Met | Estimate line, A1–A3, B1. |
| C | an AI can run the runbook without re-deriving the path | Partly → Met after S4-A1, S4-A2, S4-A4, S4-A6, S4-A7 | `~/cassandra-5.0.9` absent (S4-A1); the test logger splits `printf` output (order 123; S4-A2); Part A's baseline is taken before `MessagingService` is first built, so its static init would count as queue heap (S4-A6, new in this session); `JMX_PORT` is hard-coded at `cassandra-env.sh:235`, soft `ulimit -n` 1024, a 1 s `sjk mx` loop cannot run at 1 s (S4-A4); the C2 abort rule reads jstat's G1 `O` column, which is relative to the current old capacity, not the heap (S4-A7, new in this session). |
| C | values, commands, observables, stop conditions exact | Met | B2e, B3e give commands; the stress profile is in full. |
| D | prerequisites exist or are listed | Met | JDK 11.0.33, Ant 1.10.12, built copy `/mydata/s4/cassandra-base` on `pc91`; Byteman 4.0.20 in `build/lib/jars` (with `check.TestScript`). |
| D | workload arithmetic reaches the limit | Met | Unit ≤ 316 MiB; cluster C2 ≈ 1.7 GiB in a 4 GiB heap; data ≈ 1 MB; 703 GB free on `/mydata`, 118 GiB free RAM. |
| D | load-bearing citations spot-checked against the pinned source | Met | Checked in the repo's `systems/cassandra/source` (5.0.9): `BlockingQueues.java:43-47` (line 46 `new LinkedBlockingQueue<>(capacity)`, line 45 `SynchronousQueue` for 0); `Sampler.java:99-113` (`withQueueLimit(1000)` :103, `_SAMPLE` handler :104 via `MessagingService.instance().metrics`, `addSample` submits when `isEnabled()`); `DISABLED = -1` (:39), so samplers start disabled; `ThreadPoolExecutorBuilder.java:45-49, 160-183`; `ThreadPoolExecutorBase.java:73-84, 151-154`; `MessagingMetrics.java:129-131, 180-186`; `SinglePartitionReadCommand.java:913-917, 1054-1056` (one READS sample per non-empty read); `TableMetrics.java:419, 480` (READS = a `FrequencySampler`); `FrequencySampler.java:81` (`insert` declared there, so the Byteman rule binds); `CBUtil.java:443-450` (`readValue` = `ByteBuffer.wrap(readRawBytes(...))`, an exact copy); `ProfileLoad.java` `-a`; `cassandra-env.sh:235, 307`; `jvm11-server.options:63` (G1). All as cited, except `JMX_PORT` (S4-A4). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| S4-A1 | Paths: `W=/mydata/jingsong-cass-s4/o137`, `$W/src` = `cp -a /mydata/s4/cassandra-base` (md5-checked) | applied 2026-11-29, before any reading | runnable on this node |
| S4-A2 | `println(String.format(...))` in place of `printf`; grep the test log; save each repeat | applied, before any reading | the test logger splits `printf` output (order 123) |
| S4-A3 | B2g verdict labels U1–U5 and thresholds | applied, before any reading | every outcome needs a labelled row |
| S4-A4 | JMX on 7199; `ulimit -n 100000`; saved PID; agent only on the node command; `Poll137` 1 s JMX sampler; timing | applied, before any reading | `cassandra-env.sh:235`; node limits; `sjk mx` starts a JVM per call |
| S4-A5 | B3g verdict labels K1–K5 and thresholds (conservation, s, g1/g2, plateau band) | applied, before any reading | as S4-A3 |
| S4-A6 | Part A: build `MessagingService` (one `dropped()` call) before the heap baseline | applied, before any reading | otherwise its one-time allocation lands in heapDelta |
| S4-A7 | C2 abort rule on `jstat -gc` `OU` > 85 % of 4 GiB, not the G1 `O` column | applied, before any reading | `O` is relative to the current old capacity under G1 |
| S4-A8 | `-Dtest.jvm.args="-Xms1024m"` | applied 2026-11-29 after the defect, before any reading | §3 D1 |
| S4-A9 | seed `127.0.0.1:17000` | applied 2026-11-29 after the defect, before any reading | §3 D2 |
| R-a | Note in A3 that the READS key is `merged.partitionKey()` / `result.partitionKey()`, the command's own key (an exact copy of the bound value) after a flush | left for stage 3 | explanatory |
| R-b | B2a's `-Xmx2G -Xms2G` and B3a's `JMX_PORT=17199` cannot take effect as written; stage-3 designs on this tree should not rely on them | left for stage 3 | recurrent pattern |

**Agreement criteria** — run 2 not planned (§5.2).

## 2. Environment

| Field | Value |
|---|---|
| Node | `pc91` = `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, **x86_64**, 32 cores, 125 GiB RAM, Ubuntu 22.04.2 LTS, kernel `5.15.0-203-generic`; held under `/mydata/s4/NODE-LOCK` (`jingsong-c137-stage4`) for the whole session |
| JDK / Ant | OpenJDK 11.0.33 (`11.0.33+9-post-1ubuntu1-22.04.1`), Ant 1.10.12 |
| Source | `$W/src` = `cp -a /mydata/s4/cassandra-base` (a `copy-source.sh` copy of the repo's `systems/cassandra/source/`, `cassandra-5.0.9`); 11 key files md5-checked equal to the repo at `20a31663b` (`harness/src-md5-repo.txt`, `run1/unit/run-unit.log`) |
| Builds | unit: `ant build-test` (incremental, 10 s); cluster stock: `ant jar stress-build build-test`; uncapped: `rsync` of the stock tree, `Sampler.java:103` → `.withQueueLimit(Integer.MAX_VALUE)`, `ant jar`; `javap` shows `sipush 1000` (stock) and `ldc 2147483647` (uncapped) before `withQueueLimit` |
| Unit JVM | forked test JVM flags in force: `-XX:+UseConcMarkSweepGC -Xms1024m -Xmx1024m` (`run1/unit/rep*/test-jvm-heapflags.txt`) |
| Cluster JVM | `MAX_HEAP_SIZE=4G` (G1), Byteman agent `byteman-4.0.20.jar` (`listener:true`) on the node command only; ports 17000 / 19042 / 7199 / 9091 |
| Instrument checks | Byteman `TestScript`: "Type checked rule … no errors"; `Poll137` compiled and read every bean (first line of each `poll.txt`); rule listed by `Submit -l` after start (`run-arm.log`) |
| Run data | `/mydata/jingsong-cass-s4/o137/` on `pc91` (small logs kept; bulk data deleted, §9) |

## 3. Runbook defects

| # | Step | Problem | Fix | §9a affected? |
|---|---|---|---|---|
| D1 | B2e step 2 (first unit attempt, 01:28 UTC) | `ant testsome` runs tests through `junit-timeout … maxmemory="1024m"` (`build.xml:1153`), which Ant appends as `-Xmx1024m` after `test.jvm.args`; with `-Xms2G` the forked JVM refused to start ("Initial heap size set to a larger value than the maximum heap size"), before any test code ran. Log: `run1/unit/attempt1-defect-unit.log`. | S4-A8: `-Dtest.jvm.args="-Xms1024m"` (fixed 1 GiB heap; largest arm ≈ 316 MiB). Unit tier restarted from step 1. | No (heap predictions are deltas) |
| D2 | B3e step 2 (first C-base attempt, 01:33 UTC) | With `storage_port: 17000` the shipped seed `127.0.0.1:7000` (`conf/cassandra.yaml:706`) has no listener; the node stopped with "Unable to gossip with any peers" (`Gossiper.doShadowRound`). Log on the node: `run1/cluster-attempt1-defect/Cbase/logs/system.log`. | S4-A9: seed `127.0.0.1:17000` in both builds. Cluster tier restarted from B3a's node configuration. | No |

## 4. Run 1

Unit tier 2026-11-30 01:29:59–01:31:35 UTC (`run1/unit/run-unit.log`); cluster tier 01:35:12–02:05:01 UTC
(`run1/cluster/*/run-arm.log`). Paths below are relative to `~/writeup-ext/out/o137/`; full logs stay on `pc91` under
`/mydata/jingsong-cass-s4/o137/run1/` (histograms and per-10 s `tpstats` in each arm's `histo-all.tgz`).

### 4.1 Readings

**Unit tier (B2), three repeats** (`run1/unit/rep{1,2,3}/o137-lines-testlog.txt`; each JUnit XML: 2 tests, 0 errors, 0 failures). Every count was identical in all three repeats; heap is the median (the three values in brackets).

| Part A, shipped executor (`LinkedBlockingQueue`, capacity 1000) | pending | active | droppedDelta | heapDeltaMiB | predicted (B2f) |
|---|---|---|---|---|---|
| N = 500 | 499 | 1 | 0 | 28.7 (28.7, 28.7, 30.0) | 499 / 1 / 0 / ≈ 28.7 |
| N = 1000 | 999 | 1 | 0 | 60.1 (60.1, 60.1, 57.4) | 999 / 1 / 0 / ≈ 57.4 |
| N = 1001 | 1000 | 1 | 0 | 57.4 (57.4, 57.4, 57.4) | 1000 / 1 / 0 / ≈ 57.5 |
| N = 1002 | 1000 | 1 | 1 | 65.6 (66.8, 65.6, 63.6) | 1000 / 1 / 1 / ≈ 57.5 |
| N = 2000 | 1000 | 1 | 999 | 57.8 (57.8, 57.8, 59.3) | 1000 / 1 / 999 / ≈ 57.5 |
| N = 5000 | 1000 | 1 | 3999 | 58.6 (57.3, 58.7, 58.6) | 1000 / 1 / 3999 / ≈ 57.5 (not ≈ 287) |
| drained | 0 | — | — | 1.2 (0.8, 1.2, 1.8) | 0 / ≈ 0 ± 5 |

| Part B, M = 20,000 | queueClass / capacity | pending | drops | heapDeltaMiB | afterShutdown | predicted (B2f) |
|---|---|---|---|---|---|---|
| L = 100 | LBQ / 100 | 100 | 19,900 | 1.0 (1.0, 1.0, −0.3) | −0.6 | 100 / 19,900 / ≈ 1.6 |
| L = 1000 | LBQ / 1000 | 1000 | 19,000 | 15.6 (15.6, 15.6, 15.6) | −0.1 | 1000 / 19,000 / ≈ 15.8 |
| L = 10,000 | LBQ / 10,000 | 10,000 | 10,000 | 157.0 (157.0, 157.0, 157.0) | −0.1 | 10,000 / 10,000 / ≈ 158 |
| L = `Integer.MAX_VALUE` | LBQ / 2147483647 | 20,000 | 0 | 314.1 (314.2, 314.1, 314.1) | −0.0 | 20,000 / 0 / ≈ 316 |

Judgement against S4-A3, recomputed from the three raw files: `run1/unit/unit-judgement.txt` (every U1 condition PASS).

**Cluster tier (B3)** (`run1/cluster/analysis.txt`, computed by `harness/analyze-cluster.py` from each arm's `poll.txt`,
`times.txt` and histograms; histogram columns also in `run1/cluster/<arm>/histo-summary.txt`). Reads: 995–999 op/s, 0 errors,
180 s, in every arm (`stress-results.txt`); 16 partitions before reads (`count.txt`); 0 `ERROR` lines in every `system.log`.
H_base (C-base live heap, t = 60–150 s) = 83.8 MiB.

| Arm | Pmax (1 s) | samples > 1000 | `_SAMPLE` dropped D (= TotalBlocked) | completed Cw | R (window reads) | D + Cw + P_end − R | live heap in window (Δ vs C-base) | `LinkedBlockingQueue$Node` Δ |
|---|---|---|---|---|---|---|---|---|
| C-base | 0 | 0 | 0 | 0 | — | — | 0 (83.6–84.2 MiB) | 0 |
| C1 | **1000** (≥ 999 from 2 s after `profileload` start to its end) | 0 | 50,847 | 39,269 | 90,929 | −813 (−0.9 %) | flat **55.4–55.9 MiB** over 9 histograms (t = 70–150 s); median Δ1 = 55.8 MiB; slope g1 = 0.004 MiB/s; back to −1.7 MiB 9 s after the window | 1000 (999 once) |
| C2 (uncapped) | 35,088 (window end) | — | 0 | 60,008 | 61,000 | −992 (−1.6 %) | rises 298 → 2004.5 MiB (t = 70–121 s); g2 = 33.3 MiB/s; s = 60,561 B/task; drains to −2.9 MiB by t = 200 s | 5,185 → 34,928 |
| C0 (no delay) | 1 | 0 | 0 | 90,006 | 91,000 | −994 (−1.1 %) | −0.5 to −0.2 MiB | 0 |
| C1-r2 | **1000** | 0 | 51,185 | 39,005 | 90,998 | −808 (−0.9 %) | flat **60.5–61.4 MiB** over 9 histograms; Δ1 = 60.8 MiB; g1 = 0.005 MiB/s; back to +3.7 MiB 9 s after the window | 999–1000 |
| C2-r2 (uncapped) | 34,900 (window end) | — | 0 | 60,012 | 61,001 | −989 (−1.6 %) | rises 287 → 1953.0 MiB; g2 = 33.4 MiB/s; s = 60,028 B/task; drains to −0.4 MiB | 4,953 → 33,993 |

Raw histogram on C1's plateau (`pc91:…/C1/histo-1796002988376.txt`, t ≈ 100 s): 1001 `Sampler$$Lambda` instances, 1002
`concurrent.FutureTask`, 1029 `LinkedBlockingQueue$Node` (29 at baseline), `[B` 81.5 MB, after 50,000+ drops by then. C2 at its
last in-window histogram (`…/C2/histo-1796003300731.txt`): 34,930 `FutureTask`, 34,957 nodes, `[B` 2.12 GB.
`tpstats-final.txt`: Sampler pool "All time blocked" 50,847 (C1), 51,185 (C1-r2), 0 (C2), equal to the `_SAMPLE` dropped row.

### 4.2 Conclusion and logic

**Unit tier — matched row U1 (B2g rows 1 and 4): Confirmed — effect: caps.**

| Part | Content |
|---|---|
| Validity | All three repeats ran both tests to completion (XML 2/0/0); heap flags in force `-Xms1024m -Xmx1024m` (S4-A8); counts identical across repeats. |
| Readings → row | Part A: pending = min(N − 1, 1000), active 1, droppedDelta = max(0, N − 1001) at every N; heap(1001) 57.4 MiB in [46.7, 68.3]; heap(5000) − heap(1001) = 1.2 MiB (≤ 10; an uncapped queue would add ≈ 230 MiB); drained 1.2 MiB. Part B: capacity printed = L in every arm, pending = min(L, 20,000), drops = 20,000 − pending; heap 1.0 / 15.6 / 157.0 / 314.1 MiB, i.e. 15.7 KiB × min(L, M) in every arm — heap follows the knob, and the uncapped control reaches 314 MiB (≥ 284.4). |
| Excluded rows | U2 (no pending > L, no shortfall of drops); U3 (Part A heap flat, +1.2 MiB from N = 1001 to 5000); U4 (control 314.1 ≥ 284.4); U5 (capacity = L, never `SynchronousQueue`). |
| Observed vs inferred | Observed: counts, capacity, heap deltas. Inferred: that the heap delta is the queued tasks' payloads — supported by the drained / afterShutdown readings returning to ≈ 0 and by the per-task slope equal to the payload size. |
| Deviations | S4-A8 (1 GiB heap instead of 2 GiB). Part A N = 1002 reads 65.6 MiB (+8 MiB over N = 1001), back to 57.8 at N = 2000 in all repeats; it is not a U1 condition and does not grow with N (a one-time allocation around the first drop, or GC timing; not investigated). N = 1000 reads 60.1 vs 57.4 predicted (+4.7 %, inside ±10 %). |

**Cluster tier — matched row K1 (B3g row 1) in both repeats: Confirmed — effect: caps.**

| Part | Content |
|---|---|
| Validity | Every arm: node up, Byteman rule loaded (except C0, by design), 16 partitions, 995–999 reads/s for 180 s with 0 errors, `profileload` rc 0 with a 91 s (C1, C0) or 61 s (C2) window, nothing left running, 0 `ERROR` lines. C-base flat (83.6–84.2 MiB), so the read workload itself adds no drifting heap. |
| Readings → row | C1 and C1-r2: Pmax 1000 with 0 samples above it and P ≥ 990 in window; D = 50,847 / 51,185 > 0 and conservation within 0.9 % (bound 10 %); Δ1 = 55.8 / 60.8 MiB inside [0.5 × 1001 × s − 10 MiB, 1.1 × 1001 × s + 10 MiB] = [18.9, 73.6] / [18.7, 73.0] MiB; \|g1\| / g2 = 0.000; C2 / C2-r2 P at window end 35,088 / 34,900 ≥ 10,000 and last in-window Δ 2004.5 / 1953.0 MiB ≥ 500 MiB. Every K1 condition holds in each pair; both repeats give K1. |
| Excluded rows | K2 (Pmax never > 1000); K3 (g1 ≈ 0, not ≥ 0.5 × g2); K4 (Δ1 ≈ 1001 × s, not > 3 × 1001 × s); K5 (C2 grew to ≈ 35,000 tasks and ≈ 2 GiB; C1 reached 1000). |
| Observed vs inferred | Observed: queue length, drops, completions, reads (JMX, 1 s), live heap and instance counts (class histograms after a full GC). Inferred: that Δ is the sampler queue's retention — supported by the instance counts (exactly +1000 queue nodes and 1001 sampler lambdas on the plateau, +34,9xx in C2) and by the drain back to baseline in every arm. |
| Deviations | (1) `jstat` could not attach in any arm (`MonitorException … not found`): Cassandra starts with `-XX:+PerfDisableSharedMem` (`conf/jvm-server.options:137`), so B3d's `jstat -gcutil` GC context is missing and the S4-A7 abort monitor (which reads `jstat -gc`) was inert. No label uses `jstat`; the histograms show peak live heap 2,088 MiB (C2) and 2,037 MiB (C2-r2), far below the 3.4 GiB threshold, so the rule would not have fired. (2) The service rate was ≈ 430 tasks/s (C1 Cw 39,269 in 91 s), below B3c's assumed 450–500/s, so several B3f numeric ranges were slightly exceeded, all in the direction of a larger backlog: C1 drops 50,847 / 51,185 (B3f 40,000–50,000), C2 backlog at window end 35,088 / 34,900 (27,000–33,000), C2 slope 33.3 / 33.4 MiB/s (26–33), C2 peak 1.96 / 1.91 GiB (1.6–1.9). C1's plateau 55.8 / 60.8 MiB straddles B3f's "≈ 57–60". The labelled row K1 (S4-A5) does not use these ranges, and a larger backlog makes the cap test harder, not easier. (3) The window's first C1 histogram (t = 60.1 s, P = 0, 0.07 s after `profileload` start) is outside the plateau by S4-A5's definition. (4) The post-window return "within ≈ 3 s" cannot be resolved by 10 s histograms; the first post-window histogram (≈ 9 s) is back at −1.7 / +3.7 MiB. |
| C0 (informational) | Pmax 1, no drops, Cw = 90,006 ≈ R: without the Byteman delay the sampler thread keeps up with 1000 reads/s, so natural load at this rate does not reach the cap (row 7's extra finding does not occur). |

**Core question.** Yes, the constraint caps the resource. Under the same load the shipped limit holds the sampler queue at 1000 tasks and ≈ 56–61 MiB of live heap (≈ 1001 × the 60 KB per-task retained size, s = 60.0–60.6 KB) while more than 50,000 further samples per run are dropped and not retained; with the limit removed the same workload grows the queue to ≈ 35,000 tasks and ≈ 2 GiB within 60 s. In the unit tier, heap follows the limit across four values (1.0 / 15.6 / 157 / 314 MiB for L = 100 / 1000 / 10,000 / uncapped). The cap is on the task count; the byte bound is that count × the per-task item size, here the 60,000-byte key.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| # | Part | Holds? | Note (raw file re-read) |
|---|---|---|---|
| 1 | Inferred: cluster Δ is the sampler queue's retention | holds | Re-read `C1/histo-1796002988376.txt` on the node: 1001 `Sampler$$Lambda`, 1002 `FutureTask`, 1029 LBQ nodes (29 in every C-base histogram, `Cbase/histo-summary.txt`). C2's histogram: 34,930 `FutureTask`. Pre-window offsets of the arms vs C-base (C1 −2.8, C1-r2 +2.4 MiB) account for the 5 MiB gap between Δ1 of the two repeats; offset-corrected both are ≈ 58.5 MiB ≈ 1001 × s. |
| 2 | Inferred: unit heap delta is the queued payloads | holds | `rep*/o137-lines-testlog.txt`: drained / afterShutdown within ±2 MiB of 0; Part B heap ÷ min(L, M) = 16.4–16.5 KB per task in the L = 1000, 10,000 and uncapped arms (payload 16,400 B + wrappers). |
| 3 | Disallow branch fired | holds | `C1/poll.txt` last line: totalBlocked = droppedSample = 50,847; `C1/tpstats-final.txt`: Sampler "All time blocked" 50,847, `_SAMPLE` dropped 50,847; same for C1-r2 (51,185). Unit: droppedDelta = N − 1001 and Part B handler drops = M − L. |
| 4 | Count never exceeds the cap | holds | Raw `C1/poll.txt`, `C1-r2/poll.txt` on the node: max pending 1000, 0 samples > 1000. Unit pending ≤ 1000 at every N. |
| 5 | Positive controls moved | holds | `C2/poll.txt`, `C2-r2/poll.txt`: pending 35,088 / 34,900 at window end; `histo-summary.txt` H to 2,088 / 2,037 MiB; unit uncapped arm 314 MiB in all repeats. |
| 6 | Labels recomputed from raw, not recalled | holds | `unit-judgement.txt` (script over the three testlog files) and `analysis.txt` (script over poll / times / histograms) both print every threshold; the K1 band and slopes were checked by hand for C1/C2 (1.1 × 1001 × 60,561 B = 63.6 MiB ≥ 55.8; 0.5 × 1001 × 60,561 B − 10 MiB = 18.9). |
| 7 | Logic answers the core question | holds | Unit: heap follows L across 4 values with the default 1000 among them. Cluster: two-arm design (the knob is not settable): capped vs uncapped under identical load, the cap holds heap flat at ≈ 1000 × s while the uncapped arm grows ≈ 35-fold in count and ≈ 35-fold in heap. |
| 8 | Instruments | holds, with a gap | `jstat` failed in every arm (deviation 1); it feeds no label. `Poll137` read all six beans every second (each `poll.txt` header lists the dropped bean; no −1 values in the window). Byteman rule listed after start (`byteman-rules.txt`); its effect shows as service ≈ 430/s in C1 vs ≥ 1000/s in C0. |

### 5.2 Run 2?

Not run. Both tiers' conclusions rest on direct observations (counts, instance counts, live heap) with internal repeats
(three unit repeats with identical counts; two C1/C2 pairs with the same label), the self-check found no part that does not
hold, and the result confirms the case's own claim rather than refuting it or confirming a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 7. Comparison — only if run 2 was done

Not applicable.

## 8. Verdict — AI

| Field | Unit tier (B2) | Cluster tier (B3) |
|---|---|---|
| Claim tested | B1: the Sampler executor queue holds at most 1000 tasks while arrivals exceed service, every further sample is dropped (`_SAMPLE`), and the heap the queue retains plateaus at ≈ 1000 × the per-task size instead of growing with the backlog | same |
| Verdict | **Confirmed** (U1) | **Confirmed** (K1, both repeats) |
| Effect on the constraint | **caps** | **caps** |

**Outcome class: true positive (TP)** — estimate `positive`; both tiers Confirmed with effect `caps`.

One-line reason: the shipped 1000-task limit holds the queue at exactly 1000 (+1 running) and its heap flat at
≈ 56–61 MiB (≈ 1001 × 60 KB) while > 50,000 samples per run are dropped and not retained; the uncapped build under the same
load grows to ≈ 35,000 tasks / ≈ 2 GiB, and in the unit tier heap follows the limit across L = 100 … uncapped.

Filed by this session: this results file; the amended case file `~/writeup-ext/out/o137/case-amended.md` (dated amendments
S4-A1 to S4-A9 and section D). Not filed (no repo edits in this session): `_INDEX.md` §4 row and Outcome class column,
`HANDOFF.md` / `HANDOFF-Jingsong.md`, `FLOWCHART.md`; the harness is not committed.

## 9. Cleanup

All processes started by this session stopped (checked after every arm, `leftover: none`, and at the end: no
`CassandraDaemon`, stress, test JVM, `Poll137` or `jstat` on `pc91`; ports 7000/7199/9042/9091/17000/19042 free). No detached
driver was used (every script ran under a foreground `ssh` from this machine; no `DRIVER-jingsong-c137.pid`). Deleted on the
node: `$W/src`, `$W/src-uncapped`, `$W/data`, the 2026-11-25 partial copy's `src/`, the `profileload` outputs (hex keys,
≈ 6 MB); histograms, per-10 s `tpstats` and GC/debug logs compressed. Left: `/mydata/jingsong-cass-s4/o137/` (31 MB: harness,
logs, compressed histograms), `/mydata/jingsong-cass-s4/o137-partial-2026-11-25/` (264 KB, not opened). Node lock
`/mydata/s4/NODE-LOCK` released at the end.
