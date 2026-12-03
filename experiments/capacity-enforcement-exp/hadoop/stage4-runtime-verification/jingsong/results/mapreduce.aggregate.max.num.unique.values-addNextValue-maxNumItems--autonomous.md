# mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems--autonomous — stage-4 results  <!-- file: results/mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems--autonomous.md -->

> **Case:** `mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems--autonomous` (Jingsong's queue, order 52; `UniqValueCount.java:89`, `if (this.numItems <= this.maxNumItems)` in `UniqValueCount.addNextValue`)
>
> **Status:** verdict filed (2026-12-03): run 1 done at both tiers, self-checked; no run 2. Unit **Not confirmed** (row U4: the frozen repetition check missed, 2 of 5 knob values); cluster **Confirmed — caps** (row K5)
>
> **Outcome class:** **undetermined** — the unit tier did not settle the effect (Not confirmed), so neither the strong class nor a weak class applies ([definition](../../../../stage4-runtime-verification/README.md#outcome-class)). Every size, count and per-entry heap reading at both tiers matched its band; see §8 for the owner call that would make this **true positive**.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster), as amended by A3/A4 and A7/A8; "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository by a stage-4 worker for Jingsong (2026-12-03). Paths below are relative to
`~/writeup-hadoop/out/o52/`: `run1/` holds the small logs copied off the node, `harness/` the instruments; the case file
(`mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems--autonomous.md` in that folder) carries the dated amendments A1–A8 and
section D; `run1/case-as-filed.md` is the file as stage 3 wrote it, `run1/case-amended.FROZEN.md` the frozen version.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Stage-3 file outside the repository (repository HEAD `63ca9fa92` at the run). As filed, sha256 `45d567eb1e771b67b78a7a8b2f7e21f00693d627ab362ee77d5e1b40b75c30a6` (`run1/case-as-filed.md`). **Frozen version (after amendments A1–A8, 2026-12-03 11:39:18 MST = 13:39:18 EST, before any reading): sha256 `5671480ecb8a6f24b7f4f88eb8071f7c11a5fbb3026e0492246fd5be35578cf1`** (read-only copy `run1/case-amended.FROZEN.md`). Section D was added after the run, so the case file now differs from the frozen copy in section D only. |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p'` (B2f + A3, B2g + A4): `6d8e3520be6d62c253aa5f6ee376f3806f155cef5b5cb77232352505df42ae64`; of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (B3f + A7, B3g + A8): `c65b804f778ecd4631ad14268c87558aa56c623bd75aea813be126b1aaa544f5`. |
| **Harness** | `harness/` (not committed; copied to the run folder): `TestUniqValueCountCap.java` (T1, md5 `bcfd8db5`), `TestUniqValueCountCapJob.java` (T2, `a0e21df4`), `unit-run.sh` (`cdb211c7`), `cluster-src/s4/{UniqDesc,UniqDriver,S4PauseComparator}.java` (`4fb0ebf5`, `7f3cb9a7`, `eb33e380`), `sampler.sh` (`9da744c6`), `cluster-run.sh` (`d556aaf7`), `driver.sh` (`545fe7c3`); `analyze.py` (`b662e072`, written after the run to tabulate A6 readings from the raw files). Instrument checks before run 1: `unit-run.sh --compile-only` — first try failed to copy T1 (the core module has no `lib/aggregate` test folder), fixed with `mkdir -p`, then both modules `mvn -o test-compile` rc 0 (11:42:36–11:42:51 MST); cluster sources `javac` against the base distribution's classpath, 3 classes; all scripts `bash -n` clean; `cluster-run.sh` gates the arms on ports free, no daemon running, safe mode left, one live DataNode, NM RUNNING. |
| **Tiers and values** | Unit: T1 c = unset / 0 / 1000 / 100000 / 1000000, N = 2,000,000, each twice, plus D10 (10 distinct); T2 (LocalJobRunner) c = unset / 1000 over 20,000 tokens. Cluster: sweep c = 1000 / 100000 / 1000000 / 3000000 / unset (reduce `-Xmx1024m`), D10 control, boundary c = 100000 / unset (reduce `-Xmx256m`); N = 4,000,000 distinct 12-char tokens in 8 files. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-12-03) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: reduce-task heap held by the aggregator's `TreeMap`; count with a derivable size (≈ 104 B per 12-char entry). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Unit 5 values incl. unset and 0; cluster 5 values incl. unset. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A5, A6) | Unit: retained heap delta. Cluster as filed: a 2 s `jmap` loop that cannot see the map at its largest (it grows to the last value and is garbage right after) and a "peak old gen" that would include the shuffle buffers. A5 adds a pause instrument (grouping comparator) at the last record, A6 reads E and H inside that pause. |
| A. Core question | usage driven to the limit and past it | Met | N = 2M (unit) / 4M (cluster) against caps of 1,000 … 3,000,000; unset drives 416 MB, past the 256 MB boundary heap. |
| A. Core question | positive control (only for a negative estimate) | n/a (positive estimate); present anyway | unset / 0 arms; D10 shows the map counts distinct values only. |
| B. Logic | each step says what it establishes | Met | B2g/B3g, mapped to verdicts by A4/A8. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | Several "≈" cells without tolerance (unit 100k, cluster 3M/1M/100k); A3/A7 give bands from the filed unset band. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met (A4, A8) | Added invalid, limit-not-reached, instrument-broken and catch-all rows and the Effect wording. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A2) | The false branch has no log or counter; A2 names the evidence: values passed to `addNextValue` and not stored (N − size; R − O). |
| B. Logic | alternative explanations and their controls | Met | Values retained by the caller → generator input (B2h); framework heap → c = 1000 baseline; combiners → R counted. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5) | `rsync` + `-am install` into the shared `~/.m2`, `start-dfs.sh` (no SSH to localhost), and `jps -v` (does not show the attempt ID) replaced. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A5, A6) | Arm order, log line format, pause points, a 900 s job timeout. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc82` (`node1.jason92-326665`): distribution present, JDK 8 `1.8.0_514`, Maven 3.6.3, 3.4.2 artifacts in `~/.m2`, 657 GB free on `/mydata`, 123 GiB available RAM, no Java process, ports free; lock taken 11:32:27 MST. |
| D. Runnable | workload arithmetic reaches the limit | Met | 4M × 104 B ≈ 416 MB > 256 MB boundary heap and < 683 MB old gen of the 1024 MB sweep heap; map outputs ≈ 140 MB fit the sweep's shuffle buffer below its merge threshold (A7); input 52 MB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean): `UniqValueCount.java:36-37, 43, 58-65, 89-91, 98-100`; `ValueAggregatorReducer.java:61-67`; `ValueAggregatorCombiner.java:51-57`; `ValueAggregatorBaseDescriptor.java:115-116`; `ValueAggregatorJob.java:119-212`; `ReduceContextImpl.java:155-158` (grouping comparator once per record); `JobConf.java:978-986` (combiners use the sort comparator). All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, offline module tests, no `install` | A1 (2026-12-03) | Never install into the shared `~/.m2`. |
| 2 | Arm order, repetitions, D10, one log line per arm, disallow evidence | A2 | B2h controls made explicit; group B. |
| 3 | Exact unit bands | A3 | "≈" not decidable. |
| 4 | Unit verdict mapping | A4 | Every outcome needs a row. |
| 5 | `--daemon` bring-up, pause instrument, `ps`-based sampler, timeouts | A5 | No SSH to localhost; the peak is otherwise not observable; `jps -v` never matches. |
| 6 | Observables E, H, R defined inside the final pause | A6 | Excludes the shuffle buffers and the post-reduce garbage. |
| 7 | Exact cluster bands, R per arm | A7 | Decidable before any reading. |
| 8 | Cluster verdict mapping | A8 | Every outcome needs a row. |
| 9 | T1 measures every arm in one JVM; case-notes method lesson 1 says to use one JVM per knob value | **Not applied (missed at the audit)** | See §3 and §8: the repetition check failed on exactly this. |
| 10 | A2 could note that the combiner applies the cap per map, so the reducer's input and the reported count depend on which values each combiner kept | Left for stage 3 | Scope wording. |

**Agreement criteria** — not applicable (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-03 (node clock MST; session EST; daemon/client log lines UTC; task GC lines MST `-0700`; sampler and pause lines epoch ms) |
| Node | `pc82` = `node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514`; T1 JVM `maxMemory=2075918336`, GC `Copy;MarkSweepCompact` (SerialGC), args `[-Xmx2048m, -XX:+UseSerialGC]` |
| Build tool | Maven 3.6.3, offline module tests (unit); distribution `hadoop-3.4.2` built on the node 2026-11-24 (cluster) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` at repository `63ca9fa92` → `$R/src` |
| Case-file commit / harness | stage-3 file outside the repository + A1–A8 (frozen sha256 `5671480e…`) / harness not committed (md5s in §1) |
| Storage | `/mydata` (local, 753 GB) |
| Full logs | `pc82:/mydata/jingsong-s4/mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems-run1/logs/` (9.2 MB, kept with `conf/` and `harness/`; bulk deleted) |

## 3. Runbook defects

None that stopped a step. Instrument note (not a defect fix, nothing re-run): T1 measures all eleven arms in one surefire JVM. At three
arm starts the "baseline" heap still held ≈ 10–13 MB that was gone by the end of the arm (§4.1), so two deltas differ from their
repetition by more than A3's 1 MB. Case-notes method lesson 1 already warns of this; the audit should have required one JVM per
knob value (recommendation 9). Under the frozen table this is row U4.

## 4. Run 1

**Scope:** unit tier (T1, T2) and cluster tier (six sweep/control jobs, two boundary jobs). One detached driver (`harness/driver.sh`,
PID 2158970, recorded in `/mydata/s4/DRIVER-jingsong-h52.pid`, exited by itself at 11:56:12 MST). **Command logs:** `run1/driver.log`,
`run1/unit/*`, `run1/cluster/*.client.log`. Times: unit 11:43:02–11:44:10 MST; cluster 11:44:10–11:56:12 MST (daemons up 11:44:29;
c1000 11:44:53 … Bunset to 11:56:01; teardown 11:56:02–11:56:12).

### 4.1 Readings

**Unit tier, T1** — `run1/unit/t1-lines.txt` (surefire: 1 test, 1 failure = the collected A3 check). MB = 10^6 B.

| Arm | rep | size | report | deltaBytes | B/entry | base | after | vs A3 |
|---|---|---|---|---|---|---|---|---|
| unset | 1 | 2,000,000 | 2000000 | 194,835,104 | 97 | **15,275,168** | 210,110,272 | in band |
| 0 | 1 | 2,000,000 | 2000000 | 208,000,152 | 104 | 2,111,160 | 210,111,312 | in band |
| 1000 | 1 | 1,001 | 1001 | 102,848 | 102 | 2,112,712 | 2,215,560 | in band (< 1 MB) |
| 100000 | 1 | 100,001 | 100001 | 10,398,832 | 103 | 2,112,824 | 12,511,656 | in band |
| 1000000 | 1 | 1,000,001 | 1000001 | 93,599,648 | 93 | **12,512,656** | 106,112,304 | in band; ratio 0.480 |
| unset | 2 | 2,000,000 | 2000000 | 207,999,856 | 103 | 2,111,968 | 210,111,824 | in band |
| 0 | 2 | 2,000,000 | 2000000 | 207,999,616 | 103 | 2,113,176 | 210,112,792 | in band |
| 1000 | 2 | 1,001 | 1001 | 102,888 | 102 | 2,113,272 | 2,216,160 | in band |
| 100000 | 2 | 100,001 | 100001 | 10,295,624 | 102 | **2,217,152** | 12,512,776 | in band |
| 1000000 | 2 | 1,000,001 | 1000001 | 103,999,712 | 103 | 2,113,032 | 106,112,744 | in band; ratio 0.500 |
| D10 | 1 | 10 | 10 | 1,368 | 136 | 2,112,512 | 2,113,880 | in band |

Repetition check (A3, < 1 MB): unset **13,164,752 B — miss**; 0 536 B; 1000 40 B; 100000 103,208 B; 1000000 **10,400,064 B — miss**
(`UNIQCAP-REP`, `UNIQCAP-CHECK fails=2`). The `after` readings of the two repetitions agree within 1.6 KB for every c; the misses
come from the baselines in bold: the 1M rep-1 baseline (12,512,656) equals the previous arm's `after` (12,511,656) + 1,000 B, the
100000 rep-2 baseline (2,217,152) the previous arm's `after` (2,216,160) + 992 B, and the first arm's baseline carries 13.2 MB more
than the others (surefire start-up) [observed: same file].

**Unit tier, T2** — `run1/unit/t2-lines.txt` (1 test, 0 failures): unset `uniq\t20000`, reduce input 20,000, combine 20,000 → 20,000;
c = 1000 `uniq\t1001`, reduce input 1,001, combine 20,000 → 1,001 (the one map's combiner applied the cap). Exact.

**Cluster tier, sweep and D10** — `run1/cluster/readings.tsv` (from `analyze.py`), re-derived by hand in §5. E and H inside the final
pause (k = R − 1). Every job "completed successfully" (`<arm>.client.log`).

| Arm | O | R | Combine out | E (final pause) | max E (all samples) | H (B) | ΔH (MB) | Dropped R − O | vs A7 |
|---|---|---|---|---|---|---|---|---|---|
| c = 1000 | 1001 | 8,008 | 8,008 | 1,984 | 1,984 | 7,249,920 | 0 (baseline) | 7,007 | all in band |
| c = 100000 | 100001 | 800,008 | 800,008 | 100,984 | 100,984 | 17,537,024 | 10.287 | 700,007 | all in band |
| c = 1000000 | 1000001 | 4,000,000 | 4,000,000 | 1,000,984 | 1,000,984 | 111,190,016 | 103.940 | 2,999,999 | all in band |
| c = 3000000 | 3000001 | 4,000,000 | 4,000,000 | 3,000,984 | 3,000,984 | 319,194,112 | 311.944 | 999,999 | all in band |
| unset | 4000000 | 4,000,000 | 4,000,000 | 4,000,981 | 4,000,981 | 423,282,688 | 416.033 | 0 | all in band |
| D10 (10 distinct) | 10 | 80 | 80 | 993 | 993 | 7,137,280 | −0.113 | 70 (duplicates) | all in band |

Recorded, not predicted: ΔH per entry above baseline = 104.0 B (unset 416,033,000 / 3,998,997; 3M 104.0; 1M 104.0; 100k 103.9); the
framework's own `TreeMap$Entry` count ≈ 980–983 in every arm; `TreeMap$Entry` bytes at the unset pause 160,039,240 (40 B each); ParOldGen
after-GC = total heap after-GC in every final-pause GC (young generation empty); 6–10 jmap samples and 7–10 Heap-Inspection GCs fell
inside each final pause; H(c = 1000) − H(D10) = 0.113 MB.

**Cluster tier, boundary** (`-Xmx256m`, reduce container 512 MB):

| Arm | Job | Reduce attempts | O | Evidence |
|---|---|---|---|---|
| Bc100000 | SUCCEEDED (`job_…_0007`) | 1 launched, 0 failed | 100001 | `Bc100000.client.log`, `Bc100000.out` |
| Bunset | **FAILED** (`job_…_0008`, "Task failed task_…_r_000000") | 4 launched, 4 failed | — | `Bunset.client.log` |

Bunset attempts (`run1/cluster/Bunset.containers/`; all four reached the reduce phase: `syslog.shuffle` "Merging 2 files, 140000012 bytes
from disk … 0 segments, 0 bytes from memory into reduce"):
- `_r_000000_0` (container `…_000008`): `OutOfMemoryError: GC overhead limit exceeded` at 18:52:44 UTC, in `Text.toString` ←
  `UniqValueCount.addNextValue(UniqValueCount.java:90)` ← `ValueAggregatorReducer.reduce(ValueAggregatorReducer.java:66)`.
- `_r_000000_1` (`…_000012`): **no `OutOfMemoryError` text** in syslog/stderr/stdout (stderr 0 B). Syslog ends at 18:54:12 UTC with
  `[communication thread] ExitUtil: Halt with status -1` from `YarnUncaughtExceptionHandler.uncaughtException(YarnUncaughtExceptionHandler.java:69)`;
  its GC log shows 1,141 full GCs with ParOldGen at 175,103K of 175,104K. Container exit 255.
- `_r_000000_2` (`…_000013`): `GC overhead limit exceeded` at 18:54:28 UTC, `addNextValue:90` ← `reduce:66`.
- `_r_000000_3` (`…_000014`): `Java heap space` at 18:55:53 UTC, `Text.decode` ← `addNextValue:90` ← `reduce:66`.

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity** — valid run: both tests ran, all 11 T1 arms and both T2 arms printed, JVM options as asked (SerialGC, 2048 MB) [observed:
   `t1-lines.txt` `UNIQCAP-JVM`]. The B2h repetition control failed for unset and 1M [observed].
2. **Readings** — every size and report exact; every delta in its A3 band (unset 194.8 / 208.0 MB, 1M 93.6 / 104.0 MB, 100k 10.4 / 10.3 MB,
   1000 ≈ 0.10 MB, D10 1.4 KB); ratio 0.480 / 0.500; T2 exact. Two repetition differences of 13.2 MB and 10.4 MB against < 1 MB.
3. **Matched row** — **U4** ("… or a repetition differs by ≥ 1 MB → Not confirmed — undetermined (instrument broken)") [observed: `UNIQCAP-REP`].
4. **Excluded rows** — U0: tests ran, options confirmed. U1/U2 (Refuted): no capped size = N; T2 at c = 1000 = 1001. U3: delta(1000) =
   0.10 MB and deltas ordered with size. U5 would fit every cell but the repetition check; first matching row wins, so U4.
5. **Observed vs. inferred** — inferred: that the baseline excess is objects of the previous arm (or surefire start-up) not yet freed,
   not memory the aggregator holds [inferred: `after` agrees within 1.6 KB across repetitions; two bad baselines equal the previous
   arm's `after` + ≈ 1 KB]. The cause of the late collection is not established.
6. **Deviations and gaps** — none from the frozen runbook. Gap: per-arm JVMs (recommendation 9) were not required.
7. **Core question** — the retained entries follow min(N, c + 1) exactly and the retained heap follows them at ≈ 104 B per entry (the
   per-entry reading holds for every arm), the cap reaches the reducer through the job configuration (T2), and N − (c + 1) values were
   passed to the check and dropped. Under the frozen control, however, the instrument's noise was not shown to be < 1 MB.

**Conclusion (unit):** U4 — **Not confirmed** (Effect: undetermined).

**Cluster tier**

1. **Validity** — valid. Four daemons up (`driver.log` "daemons:" line); the six sweep/D10 jobs completed; R matches A7 in every arm, so
   every final pause fell at k = R − 1 [observed: `S4PAUSE-START k=…` in each reduce `stdout`, `Reduce input records` in each client log];
   samples and Heap-Inspection GCs exist inside every final pause [observed: `readings.tsv`].
2. **Readings** — every O, R, E and ΔH in its A7 band; D10 at baseline; boundary c = 100000 succeeded with 100001; boundary unset FAILED
   after 4 failed reduce attempts. One deviation from A7's wording: attempt `_1`'s logs carry no `OutOfMemoryError` text.
3. **Matched row** — **K5**: "every O, R, E, ΔH in its A7 band, D10 control in band, boundary as A7" — retained entries at the largest
   point 1,984 / 100,984 / 1,000,984 / 3,000,984 / 4,000,981 for c = 1000 / 100k / 1M / 3M / unset (≈ 983 framework entries plus
   min(R − 2, c + 1)), heap above the c = 1000 run 10.3 / 103.9 / 311.9 / 416.0 MB; at 256 MB the uncapped reduce runs out of heap in
   `UniqValueCount.addNextValue` and the c = 100000 reduce fits [observed: `readings.tsv`, `Bunset.containers/*/syslog`, `Bc100000.out`].
4. **Excluded rows** — K0: bring-up, R and pause windows fine. **K1 (Refuted)**: O and E of the capped arms are 1001 / 100001 and ≤ 100,984.
   **K2 (Refuted, memory elsewhere)**: H(c = 1000) − H(D10) = 0.11 MB, ΔH(100k) = 10.3 MB. K3: unset ΔH = 416 MB ≥ 300 and the boundary
   unset job failed with OOM. K4: boundary c = 100000 succeeded. K6: K5 fits.
5. **Observed vs. inferred** — inferred: that attempt `_1` also died of an `OutOfMemoryError` [inferred: `YarnUncaughtExceptionHandler.java:69`
   is `ExitUtil.halt(-1)` inside `if (e instanceof OutOfMemoryError)` (source lines 61–69), the other branch calls `terminate`; the heap
   was full (175,103K/175,104K) after 1,141 full GCs; the handler's `LOG.error` and `System.err.println` are wrapped in `catch (Throwable)`
   and evidently failed]. That the dropped values took the false branch of `:89` rests on R − O with every value passed to
   `addNextValue` (`ValueAggregatorReducer.java:65-67`); the check has no log of its own.
6. **Deviations and gaps** — none from the frozen runbook. Gap: the OOM thread of attempt `_1` is not named in its logs.
7. **Core question** — the reduce JVM's live entries and heap follow min(N, c + 1) at ≈ 104 B per entry across 1,001 … 4,000,000 entries,
   the reported count is c + 1, and the cap decides whether the reduce fits a 256 MB heap: the constraint caps the aggregator's memory.

**Conclusion (cluster):** K5 — **Confirmed — caps**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/t1-lines.txt` (21 lines: JVM, 11 arms, 2 ratios, 5 rep lines, check, done) and the surefire summaries (T1 1 test / 1 failure from the collected check, T2 1 / 0). Cluster: `driver.log` bring-up lines and "after teardown: [0 daemons] leftover lines: 0"; "completed successfully" in the seven succeeded client logs, "failed with state FAILED" in `Bunset.client.log`. |
| 2. Readings | yes | Cluster numbers re-derived without `analyze.py`: last `S4PAUSE-START/END` pair of each reduce `stdout`, the samples inside that window (awk on `<arm>.samples`), and the last Full GC line inside it — unset 413,362K = 423,282,688 B and E 4,000,981; c100000 17,126K = 17,537,024 B and E 100,982–100,984; c1000 7,080K = 7,249,920 B and E 1,982–1,984. Unit deltas = after − base recomputed for the bold rows. |
| 3. Matched row | yes | Unit: U4 is the first row that fits (repetition miss); the unit verdict is therefore Not confirmed although every other cell matches U5. Cluster: K5 re-applied cell by cell against A7. |
| 4. Excluded rows | yes | Refuting rows need a capped size/O/E near N (none: max 3,000,984 at c = 3M, where it is predicted) or heap held with a small count (H(1000) − H(D10) = 0.11 MB). |
| 5. Observed vs. inferred | holds, with a note | Cluster: the attempt-`_1` OOM is inferred from the halt branch and a full heap; A6 asked for the text. Read strictly ("contains `java.lang.OutOfMemoryError`"), 3 of 4 attempts meet A7's boundary cell and the cluster tier would be K6, Not confirmed. I keep K5: the halt at `:69` is reachable only for an `OutOfMemoryError`, the job failed by the predicted cause, and K3 (no OOM) plainly does not fit. Recorded as an owner call (§8). |
| 6. Deviations and gaps | yes | None from the frozen runbook; arms ran in A5's order (`driver.log` "=== arm" lines). |
| 7. Core question | yes | Cluster: usage follows the constraint, disallow evidence (R − O) and the boundary arm agree. Unit: the mechanism and per-entry heap agree, but the frozen noise control failed, so the tier does not settle under the table. |

### 5.2 Run 2?

**No** (2026-12-03). The unit miss is a property of the frozen instrument (one JVM for all arms), which a run 2 following the same
runbook and harness would share; the cluster readings match every band. A re-run of the unit tier with one JVM per knob value would
need an amendment after readings exist, which the protocol does not allow; it is left as the owner call.

## 6. Run 2

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined** — unit Not confirmed (did not settle), cluster `caps`.

**Claim tested (B1):** with `mapreduce.aggregate.max.num.unique.values = c > 0`, a `UniqValueCount` aggregation over N distinct values
retains `min(N, c + 1)` entries and the reduce task's live heap held by the aggregator grows with `min(N, c + 1)` (≈ 104 B per 12-char
entry) instead of with N; with the key unset (or `<= 0`) it grows with N. "Confirmed" means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Not confirmed** (U4: B2h repetition control missed for unset and 1M) | undetermined | run 1 + self-check | 2026-12-03 |
| Cluster | **Confirmed** (K5 = B3g rows 1 and 2) | caps | run 1 + self-check | 2026-12-03 |

**Controls:** unit unset/0 retain 208 MB for 2M entries; D10 retains 1.4 KB for 2M inputs of 10 values. Cluster unset holds 4,000,981
entries and 416 MB above baseline and fails at 256 MB; D10 sits at baseline (−0.11 MB).

**Outcome-class reason:** a case whose unit tier is Not confirmed stays undetermined even with a Confirmed cluster tier (weak classes
apply only when the cluster tier fails to settle).

**Owner call (Jingsong):** the unit tier misses only the frozen repetition control, through baseline readings that carried the
previous arm's (or start-up) objects — the `after` readings of the repetitions agree within 1.6 KB, and every size, report, per-entry
delta (93–104 B) and the 1M/unset ratio are in band. Accepting that as a shared-JVM instrument artefact (case-notes method lesson 1)
makes the unit tier **Confirmed — caps** (U5) and the class **true positive**. Second, smaller point: the cluster's boundary cell is
met for attempt `_1` by inference (halt in the OOM-only branch, full heap), not by the `OutOfMemoryError` text A6 named; read strictly,
the cluster tier is Not confirmed and the class stays undetermined (or weak true positive if the unit artefact is accepted).

**Findings beyond the verdict (doc / upstream candidates; check JIRA first):**
- The cap drops values silently (no log, no counter), and the job reports `uniq\t<c + 1>`, which reads as a true distinct count: at
  c = 1000 the reducer received 8,008 distinct values and reported 1001; the input had 4,000,000. The key has no `mapred-default.xml`
  entry.
- Off-by-one confirmed at runtime: cap c keeps c + 1 entries at both tiers.
- The combiner applies the cap per map (each emitted c + 1 of its 500,000 values), so the reducer's input is 8 (c + 1) and which values
  survive depends on the map-side value order.
- The cap counts entries, not bytes (≈ 104 B for a 12-char value on JDK 8; longer values scale it).
- Diagnosability: an uncapped reduce that runs out of heap can die by `ExitUtil.halt` from the communication thread with no
  `OutOfMemoryError` in its logs (attempt `_1`).
- Method lesson for case-notes: one JVM for all arms of a retained-heap test let 2 of 11 baselines carry the previous arm's objects even
  after 3 × `System.gc()` with SerialGC; audits should require one JVM per arm (lesson 1) or freeze the repetition check on `after`.

**Feedback filed:** section D of the case file (outside the repository; the repository's case file, `_INDEX.md` and HANDOFF are not
edited by this worker).

## Cleanup (2026-12-03)

Node lock `pc82:/mydata/s4/NODE-LOCK` taken 11:32:27 MST, released 11:58:08 MST; `DRIVER-jingsong-h52.pid` removed after the driver had
exited (PID 2158970 gone). Daemons stopped by `cluster-run.sh` with `--daemon stop` (the NodeManager was stopped by `yarn --daemon stop`'s own
`kill -9` fallback after 5 s; `leftover-after-stop.txt` empty; "after teardown: [0 daemons]"); checked afterwards: no Java process at all on `pc82`,
no harness or sampler process, none of ports 9000/9870/9864/9866/9867/8088/8030–8033/8040/8042/13562 listening, no mounts. Unit: no
surefire JVM left (`unit-run.sh` check). Deleted on the node: the distribution copy, source copy, HDFS/NM data and local dirs, the unit
data, the jar build (kept: `logs/`, `harness/`, `conf/`, 9.5 MB). Other cases' folders under `/mydata/s4/` and `/mydata/jingsong-s4/` were
not touched. No process was started on the session machine besides `ssh`/`scp` and bounded polling loops, all finished.
