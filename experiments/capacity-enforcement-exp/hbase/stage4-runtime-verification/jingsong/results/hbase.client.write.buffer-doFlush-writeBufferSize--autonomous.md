# hbase.client.write.buffer-doFlush-writeBufferSize--autonomous — stage-4 results

> **Case:** [`hbase.client.write.buffer-doFlush-writeBufferSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check; no run 2)
>
> **Outcome class:** **true positive** — estimate `positive`; unit and cluster tiers both **Confirmed — caps**: the buffer never exceeded `L` at return at any of 4 unit and 5 cluster knob values, and the client's live heap and live `Put` count plateaued at `L` (16 / 64 / 256 MiB) while the uncapped control grew to 512 MiB.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster) as amended (A3, A4, A10, A11); "§9b–§9e" means B2a–B2e / B3a–B3e; the case file's feedback section is section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `1de330cc0` at the freeze (case file unchanged since stage 3; as filed sha256 `cfe93fcd6f3340620767bf760b8a19d0cd9c694434d1a2cb83d8040e469e787e`). **Frozen** (after amendments A1–A11, before any reading): sha256 `dfe7331b9eeb671ae1b6d311af907b9912718ab9aa2f8de8384ddb4ce67f2515`, 2026-12-07 23:47:09 EST (21:47:09 MST, 04:47:09 UTC); copy [`run1/case-amended.FROZEN.md`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/case-amended.FROZEN.md), [`run1/freeze.txt`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/freeze.txt) |
| **Harness** | [`../harness/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/`](../harness/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/): `HeapSizeCheck.java` (instrument check), `predict.py` (frozen numbers), `TestWriteBufferCapProbe.java` (+ `.filed.java`, `.diff`), `unit-run.sh`, `WriteBufferProbe.java` (+ `.filed.java`, `.diff`), `cluster-run.sh`, `analyze.py`; uncommitted at run time (the coordinator files them) |
| **Tiers and values** | Unit (B2): `hbase.client.write.buffer` 64 KiB, 512 KiB, default 2 MiB, 8 MiB; params override 64 KiB over key 8 MiB; one `mutate(List)` of 4,096 puts at 64 KiB; class run 3 times. Cluster (B3, standalone HBase on pc75): 2 MiB (default), 16, 64, 256 MiB, 1 GiB (control) |
| **Audit bottom line** | **Ready after amendments** (A1–A11) — 2026-12-07 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: client heap of buffered mutations, as summed `heapSize()` bytes |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: 4 key values incl. default + params override; B3b: 5 values incl. default |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met with B3 | B2d names the gap (operand only at unit tier); B3d measures live heap after full GC and a `Put`/`KeyValue` census |
| A. Core question | usage driven to the limit and past it | Met | B2c: 26 MiB vs ≤ 8 MiB; B3c: 512 MiB vs ≤ 256 MiB; C4 deliberately below its limit |
| B. Logic | each step says what it establishes | Met | B2d/B3d observables tied to B2g/B3g rows |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f gave formulas with `≈`; A3/A10 made them exact (`h` = 1,376 / 10,592 B) and corrected `ceil` → `floor` for the per-request row count |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had meanings, not verdicts; A4/A11 map every reading to Confirmed / Refuted / Not confirmed / Invalid and an effect |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | `maxAfter`/`cur` follow L; the drop of the operand at each flush (`flushes`, `cur` ∈ (L−C, L] after 2–32× L written) is the disallow branch firing |
| B. Logic | alternative explanations and their controls | Partly → Met | B2h/B3h: U6 sampler control, C4 instrument control, row counts; A10 adds explicit noise allowances (ε_hi 16 MiB, ε_lo 24 MiB) and the census allowance; A7 holds the region count fixed |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | full test and probe source given |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | `mvn install`, build of the distribution, `$RUN/hbase` clash with the rootdir, JDK 11 `jcmd`, `tail -F` loop: A1, A5, A8, A9 |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | node has JDK 8, Maven 3.6.3, built 2.6.7 distribution and `~/.m2` (environment.md §1–3) |
| D. Runnable | workload arithmetic reaches the limit | Met | unit 27.5 MB per case vs 8 MiB max; cluster 512 MiB vs 256 MiB max; 3 GiB client heap holds C4's 512 MiB |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BufferedMutatorImpl.java:114, 189-208, 289-323, 411-413, 431-488`; `ConnectionImplementation.java:503-534`; `ConnectionConfiguration.java:40-52, 119`; `SimpleRequestController.java:60-85, 214-221, 317-345, 455-517`; `AsyncProcess.java:227-301`; `Mutation.java:443-467`; `hbase-default.xml:496-505` — all as cited |

**Retained copies counted before the freeze (A3, A10).** Operand: each buffered `Put` is added once, subtracted once
per poll and re-added once per put-back; nothing else moves it. Heap per buffered put: `Put` + row copy + family map +
`KeyValue` + its backing array (copy of row/family/qualifier/10 KiB value) — all inside `h`; one queue node (24 B) outside
`h`. Not live at a checkpoint: the in-flight chunk, the protobuf request, `retainedActions`; the cell block is in Netty
pooled direct memory (off heap). Constant: connection, location cache, pool threads.

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Run unit tests from the per-case copy without `mvn install`; record surefire args | A1, A2 (2026-12-07, before freeze) | stage-4 rule; `~/.m2` already holds 2.6.7 |
| 2 | Exact unit predictions; `floor` not `ceil` for the per-request row count | A3 | numbers decidable; `SimpleRequestController.java:514` |
| 3 | Verdict rows and effect for the unit tier | A4 | B2g gave meanings only |
| 4 | Use the built distribution; rootdir not at `$RUN/hbase` | A5 | no build in a case; path clash |
| 5 | Probe: settle before `b0`, JVM line, END line | A6 | order-2 start-up heap lesson; record heap/GC |
| 6 | Disable region splits; make the row count mandatory | A7 | a split would land inside every 512 MiB run |
| 7 | JDK 8 `jcmd`; polling census loop | A8, A9 | `jcmd` on PATH is JDK 11; `tail -F` outlives the probe |
| 8 | Exact cluster operand values, retained-copy list, noise allowances, P1–P8 | A10 | Hadoop-batch lesson: count every copy, state noise before reading |
| 9 | Verdict rows and effect for the cluster tier | A11 | B3g gave meanings only |
| 10 | Stage 3: state the per-request chunk with `floor`, and give verdict rows with each meaning | left for stage 3 | wording only |

**Agreement criteria** — not filled (no run 2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-07/08 (freeze 23:47 EST; unit 21:47–21:51 MST; cluster 21:51–22:11 MST; node shell MST, session pc63 EST = MST + 2 h, HBase logs UTC = MST + 7 h) |
| Node (CloudLab name and type) | `pc75` (`node3` of `jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held by `jingsong-hbase-s4 o4` throughout |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`; also `javac`, `jcmd`, `jps`) |
| Build tool | Apache Maven 3.6.3 (online); no Ant (HBase) |
| Local source copy | `copy-source.sh pc75:$R/src` from the repository's `systems/hbase/source/` (rel/2.6.7) at HEAD `1de330cc0`; distribution: copy of the node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` (`-Dhadoop.profile=3.0`, Hadoop 3.4.3 jars) |
| Case-file commit / harness commit | case file as filed (sha256 `cfe93fcd…`), frozen amended copy `dfe7331b…`; harness uncommitted (filed by the coordinator) |
| Storage for node data | `/mydata` (local disk); HBase standalone, rootdir and WAL on the local filesystem; server heap `HBASE_HEAPSIZE=2G` (CMS, as `bin/hbase` sets on JDK 8); client `-Xms3g -Xmx3g -XX:+UseParallelGC` (`JVM` line in each probe log); surefire JVM `-Xmx2200m -Xms1000m`, PS Scavenge / PS MarkSweep (`WBCAP-JVM` line) |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.client.write.buffer-doFlush-writeBufferSize-run1/` (`logs/` incl. `logs/hbase/` master log, `unit/`, `cluster/` incl. all 80 histograms; 2.6 MB after trimming) |

## 3. Runbook defects

None that stopped a run. All departures from the filed runbook were made before the freeze as amendments A1, A2, A5–A9
(no `mvn install`, built distribution, rootdir path, JDK 8 tools, polling census, split policy). Harness notes, no effect
on any reading: (1) `cluster-run.sh`'s grep for the split policy expected `SPLIT_POLICY => '…'` and logged
"WARNING: split policy not shown"; `describe` prints it as `'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'`
inside `TABLE_ATTRIBUTES` ([`run1/cluster/C0.describe.out`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/C0.describe.out)), `list_regions` gave 1 region after every run
and the master log has no `SplitTableRegionProcedure` ([`run1/cluster/master-log-wbcap-split-lines.txt`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/master-log-wbcap-split-lines.txt)).
(2) The teardown's leftover check ran before the standalone HMaster had exited (`stop-hbase.sh` removes the pid file
first); a manual check afterwards found no java process and no HBase port (§8, node state).

## 4. Run 1

**Scope:** unit tier U1–U6, class run 3 times; cluster tier C0–C4. **Command logs:** [`run1/unit/unit-run.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/unit/unit-run.log),
[`run1/cluster/cluster-run.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/cluster-run.log); frozen checks applied by `analyze.py`
([`run1/cluster/analyze-cluster.out`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/analyze-cluster.out); unit part printed by the same script).

### 4.1 Readings

**Unit tier** (identical in all three class runs; `h` = 1,376 B as predicted):

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire counts, runs 1–3 | `Tests run: 6, Failures: 0, Errors: 0` each | [`run1/unit/run1/surefire.txt`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/unit/run1/surefire.txt), [run2](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/unit/run2/surefire.txt), [run3](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/unit/run3/surefire.txt) |
| U1 (L 64 KiB) | L=65,536, maxAfter 64,672, minAfterFill 0, flushes 416, sampledPeak 66,048 (≤ 66,912), rows 20,000 | [`run1/unit/run1/wbcap.txt`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/unit/run1/wbcap.txt) (and run2, run3) |
| U2 (512 KiB) | L=524,288, maxAfter 524,256, minAfterFill 0, flushes 52, sampledPeak 525,632 (≤ 525,664), rows 20,000 | same |
| U3 (default) | L=2,097,152, maxAfter 2,097,024, minAfterFill 0, flushes 13, sampledPeak 2,098,400 (≤ 2,098,528), rows 20,000 | same |
| U4 (8 MiB) | L=8,388,608, maxAfter 8,388,096, minAfterFill 5,571,424, flushes 7, sampledPeak 8,389,472 (≤ 8,389,984, > 5,570,560), rows 20,000 | same |
| U5 (key 8 MiB, params 64 KiB) | L=65,536 — identical to U1 in every field | same |
| U6 (one `mutate(List)` of 4,096 at 64 KiB) | maxAfter 0, sampledPeak 5,636,096 (= 4,096·h, 86× L), rows 4,096 | same |
| Every value against A3 | all equal to the exact predictions (flushes exact, not only ±1) | `analyze.py` output (UNIT ROW: W1) |

**Cluster tier** (`h` = 10,592 B, n = 50,686, perCp = 3,167, 16 checkpoints per run; `delta` = live heap after full GC − `b0`; Put = live `Put` instances in the `jcmd GC.class_histogram` at the pause):

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| all | C0–C4 | `START L`, rows delivered, regions | L = 2,097,152 / 16,777,216 / 67,108,864 / 268,435,456 / 1,073,741,824; `count` 50,786 each; 1 region each | [`probe-C*.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/probe-C0.log), [`C*.count.out`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/C0.count.out), [`C*.regions.out`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/C0.regions.out) |
| all | C0–C4 | `b0` / `bEnd` (empty buffer, after close) | b0 28.51 MB, bEnd 12.41 MB, `deltaEnd` −16.10 MB in every run | `END`/`BASE` lines, [`probe-C3.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/probe-C3.log) |
| 2 MiB (default) | C0 | cur, delta, Put (k = 1…16) | cur 197·h → 182·h (2,086,624 → 1,927,744 B) exactly as A10; delta −13.33 → −13.51 MiB (range 0.19 MiB); Put = cur/h (197 → 182) | [`probe-C0.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/probe-C0.log), [`histo-C0.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/histo-C0.log) |
| 16 MiB | C1 | same | cur 1,192·h → 1,297·h (12.04 → 13.10 MiB) exactly; delta −3.25 → −2.22 MiB (median −2.76, range 1.04 MiB); Put = cur/h | [`probe-C1.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/probe-C1.log), [`histo-C1.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/histo-C1.log) |
| 64 MiB | C2 | same | k=1 cur 32.0 MiB, delta 16.74; k=2 63.98 MiB, 48.83; k≥3 cur 5,946·h → 6,037·h (60.06 → 60.98 MiB), delta 44.93 → 45.81 MiB (median 45.34, range 0.88); Put = cur/h | [`probe-C2.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/probe-C2.log), [`histo-C2.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/histo-C2.log) |
| 256 MiB | C3 | same | k ≤ 8 cur = 3,167·k·h, delta rising 16.74 → 241.29 MiB; k=9 cur 25,343·h (255.99 MiB), delta 241.38; k ≥ 10 cur 24,955·h → 24,997·h (252.08 → 252.50 MiB), delta 237.47 → 237.90 MiB (median 237.73, range 3.91); Put = cur/h (max 25,343) | [`probe-C3.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/probe-C3.log), [`histo-C3.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/histo-C3.log) |
| 1 GiB (control) | C4 | same | cur = 3,167·k·h at every k, no drop; delta 16.74 → 497.99 MiB (Δ 481.25 MiB for Δcur 479.86 MiB, r = 1.003); Put 3,167 → 50,672 | [`probe-C4.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/probe-C4.log), [`histo-C4.log`](hbase.client.write.buffer-doFlush-writeBufferSize--autonomous/run1/cluster/histo-C4.log) |
| all | C0–C4 | KeyValue count | = Put + 1 at every checkpoint | `histo-C*.log` |

### 4.2 Conclusion and logic

1. **Validity** — Unit: three class runs, each 6/0/0, rows = n in every case, surefire JVM as A1 [observed: `run1/unit/run*/surefire.txt`, `wbcap.txt` `WBCAP-JVM` line]. Cluster: `START L` equals `L_R` in all five runs, `DONE` and exit 0, 16 `CP` lines each, `count` 50,786 = n + 100, one region (split policy applied), no ERROR in the master log [observed: `probe-C*.log`, `C*.count.out`, `C*.regions.out`, `C0.describe.out`, `cluster-run.log`]. The limit was reached and passed: 2–256× L written in capped runs; flushes 7–416 in the unit tier [observed: same files]. Hold-fixed: periodic flush and `maxmutations` at defaults (no `-D` other than the knob, `cluster-run.sh`), one writer thread (test and probe source), server config unchanged across runs [observed: `cluster-run.log`, harness]. **Valid.**
2. **Readings** — No gap or outlier. Every operand value equals the exact A3/A10 prediction [observed: `analyze-cluster.out`, unit output]. All `delta` values sit about 16 MB below `r·cur`: `b0` (28.51 MB) carries start-up heap that the end-of-run reading no longer has (`deltaEnd` −16.10 MB in every run) [observed: `END` lines]; this is inside the frozen ε_lo = 24 MiB (A10) and the same in all runs, so it shifts every curve equally and does not change ranking or flatness [inferred: constant offset across runs].
3. **Matched row** — Unit **W1** ("Surefire 6/0/0; U1–U5: L as B2b, maxAfter, minAfterFill exactly as A3, flushes within ±1, sampledPeak ≤ L + h (U4 also > L − C), rows = n; U6: maxAfter ≤ L, sampledPeak ≥ 2,818,048, rows 4,096") — satisfied by every field in all three runs (§4.1) [observed: `run1/unit/run*/wbcap.txt`]. Cluster **V1** ("Validity and P1–P8 all hold"): P1 cur ≤ L and in (L − C, L] after fill, exact values; P2 max delta 18.5 / 36.0 / 96.0 / 336.0 MiB bounds vs readings −13.3 / −2.2 / 48.8 / 241.4 MiB; P3 lowest margin C0 (−13.5 vs −22.5 MiB); P4 C4 delta ≤ 1.25·cur + 16 MiB; P5 Put = cur/h exactly at all 80 checkpoints; P6 post-fill ranges 0.19 / 1.04 / 0.88 / 3.91 MiB (≤ 45.0), Put max ≤ floor(L/h)+1+395; P7 medians −2.76 < 45.34 < 237.73 MiB; P8 C4 Δdelta 481.25 MiB ≥ 343.9, Put16 = 50,672 [observed: `analyze-cluster.out`, `probe-C*.log`, `histo-C*.log`].
4. **Excluded rows** — W2 (Refuted — does not cap): no maxAfter > L, no sampledPeak > L + h; maxAfter changes with L [observed: wbcap.txt]. W3: flushes ≠ 0 and exact; minAfterFill exact; U6 peak 5,636,096 ≥ 2,818,048 [observed]. W4: rows = n, 6/0/0 [observed]. V5: validity holds (above). V2 (Refuted — does not cap): no cur > L in a capped run; max Put in capped runs 197 / 1,297 / 6,334 / 25,343 against bounds 593 / 1,979 / 6,731 / 25,739; delta flat after fill (ranges ≤ 3.91 MiB); capped delta_16 (−13.5 … 237.9 MiB) far below 0.8·cur(C4)_16 − 40 MiB = 369.5 MiB [observed: `analyze-cluster.out`]. V3: no delta above P2 [observed]. V4: C4 control moved (P3, P4, P8 hold), P7 holds, Put never below cur/h [observed].
5. **Observed vs. inferred** — Inferred: (a) the constant −16 MB offset is start-up heap in `b0`, not a loss of buffered data (supported by `deltaEnd` −16.10 MB in every run and by the census, which needs no baseline); (b) the drop of `cur` at each flush is the disallow branch (`doFlush`'s `if` false → submit) firing — the operand can only fall through the iterator's poll (`BufferedMutatorImpl.java:477`), which only runs inside a submit, and periodic flush and `maxmutations` are off.
6. **Deviations and gaps** — None in the runbook after the frozen amendments. The in-call peak at the cluster tier is not observable (checkpoints after `mutate` returns, as B3d says); the unit sampler covers it at the operand level (≤ L + h). The optional `jstat` was not run (A8). Heap held inside a blocked `mutate` (the in-flight chunk) and the RegionServer side were not measured (outside B1).
7. **Core question** — Usage followed the constraint: at the operand level every `mutate` returned with the buffer at exactly floor(L/h)·h or less at four key values and with the params override (parts 1, 3); in a real client JVM the live heap and the live `Put` population plateaued at L (≈ 12, 60 and 252 MiB of buffered puts at 16, 64 and 256 MiB) for 2–32× L written, while the same workload with L above the total grew linearly to 512 MiB (parts 1, 3, 4). The constraint caps client heap held by buffered mutations for a single writer using `mutate(Put)`; a single `mutate(List)` is admitted whole before the check (U6: 86× L, drained before return), as the case's A3.5 says.

**Conclusion (one line):** unit W1 — confirmed; cluster V1 — confirmed (**Confirmed — caps** at both tiers).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/run{1,2,3}/surefire.txt` (three `Tests run: 6, Failures: 0, Errors: 0`), the `START`/`DONE`/`END` lines of all five `probe-C*.log`, the five `count.out` (`50786 row(s)`), `regions.out` (`1 rows`), `master-log-wbcap-split-lines.txt` (create/compaction lines only, no split procedure) |
| 2. Readings | yes | Re-read the `CP` lines against `predictions.txt`: all 80 `cur` values equal; the `BASE`/`END` lines give b0 28,512,536–28,516,136 B and deltaEnd −16,097,440…−16,099,912 B, consistent offset |
| 3. Matched row | yes | Unit fields re-read in `wbcap.txt` of each run (identical lines); cluster P1–P8 re-derived by hand for C1 k=1/16, C3 k=8/9/16, C4 k=1/16 from `probe-C*.log` and `histo-C*.log` (e.g. C4 k=16: cur 536,717,824, used 550,698,112, delta 522,181,976 B = 497.99 MiB, Put 50,672, KeyValue 50,673) |
| 4. Excluded rows | yes | V2's "indistinguishable from C4" check: C3 delta_16 237.90 MiB < 369.5 MiB; W2/W3 thresholds re-read |
| 5. Observed vs. inferred | yes | (a) the census (no baseline) gives Put = cur/h exactly, so buffered data is fully present whatever the offset; (b) source re-read: `BufferedMutatorImpl.java:289-310, 471-480`, `ConnectionConfiguration.java:45,52` (timer off, maxmutations −1) |
| 6. Deviations and gaps | yes | the two harness notes in §3 do not touch a reading (policy shown in `describe`; node checked clean by hand) |
| 7. Core question | yes | the steps follow B1's logic: operand bound (unit) → real heap and object census bound (cluster) → control shows the instrument sees unbounded growth |

### 5.2 Run 2?

**No** (2026-12-08): the conclusion rests on observed readings that match exact frozen predictions at both tiers, all
three unit class runs were identical, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps) — both tiers settle (Confirmed) and agree.

**Claim tested (B1):** with one writer thread calling `BufferedMutator.mutate(Put)`, the client-side buffer never holds
more than `hbase.client.write.buffer + h` bytes (estimated) and `<= hbase.client.write.buffer` whenever `mutate` returns,
and the client JVM's live heap attributable to buffered mutations follows that limit (plateaus near L), while with L above
the total written it grows with the data written.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A4 row W1) | caps | run 1 (3 class runs) + self-check | 2026-12-07 |
| Cluster | **Confirmed — caps** (A11 row V1) | caps | run 1 + self-check | 2026-12-07 |

**Positive control:** not required (positive estimate); the file's own controls held: U6 (sampler sees an 86× L buffer) and
C4 (live heap and `Put` count grow linearly to 512 MiB / 50,672 when L is above the total).

**Findings beyond the verdict (upstream / doc candidates; check JIRA first).**
- `mutate(List)` admission: one call of 4,096 puts held 5,636,096 B in the counted buffer (86× a 64 KiB limit) before
  the first flush; the cap holds at return, not on admission (as the case's A3.5 traced).
- Source (consistent with the run, not timed): with `h` not dividing 4 MiB, the per-request heap checker `SKIP`s at
  floor(4 MiB/h) rows while the submit-size checker never reaches `END` (`SimpleRequestController.java:327-331, 514`), so every
  flush pass polls and re-queues every remaining buffered mutation (`BufferedMutatorImpl.java:439-480`): with L = 256 MiB each
  395-row flush walks about 25,000 queued mutations.
- A fresh client's live heap right after connection set-up and a 100-put warm-up carries 16.1 MB that is gone by the end
  of the run, even after a 5 s settle and two `System.gc()` (b0 28.51 MB, bEnd 12.41 MB in all five runs).

**Feedback filed:** case file section D (in `case-amended.md`, for the coordinator to file) with the verdicts, the outcome
class and amendments A1–A11; no section amended by the result (nothing refuted). Not on the retry list: class is strong,
no design defect touched the verdict.

**Node state after the run (2026-12-08 00:12 EST):** no java process and no listener on 2181/16000/16010/16020/16030 on
`pc75`; run folder trimmed (source copy, distribution copy, rootdir, WAL, tmp, ZooKeeper data and surefire XML deleted)
to 2.6 MB; node lock left for the coordinator.
