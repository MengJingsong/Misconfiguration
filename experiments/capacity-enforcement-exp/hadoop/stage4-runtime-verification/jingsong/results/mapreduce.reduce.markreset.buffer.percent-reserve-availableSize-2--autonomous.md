# mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous — stage-4 results  <!-- file: results/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous.md -->

> **Case:** [`mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous.md) (Jingsong's queue, order 43; `BackupStore.java:611`, `if (availableSize < minSize)` in `BackupRamManager.reserve(int, int)`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — 2026-11-25, node `pc82`
>
> **Outcome class:** **weak true positive** — estimate `positive`; unit Confirmed (caps); cluster **Not confirmed** under the frozen A9 C4-maxSize row (an instrument-timing miss: every other cluster reading, C4 included, matched row 1 to the byte). Read with maxMemory taken when the store was built (jstat), the cluster tier is row 1 and the class **true positive** (open call for Jingsong, §8)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository (stage-4 worker for Jingsong). Paths below are relative to `~/writeup-hadoop/out/o43/`:
`run1/` holds the small logs copied off the node, `harness/` the instruments, `case-amended.md` the case file with the
dated amendments A1–A9 (and, after the run, section D). Orders 41 (`:437`) and 42 (`:601`) check the same key in the
same class; order 41's approach was reused for the harness layout, but every number and row here comes from this file
and its own source check. Nothing here uses order 41's or 42's readings.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `4619e4a1c`; the case file was last changed in `cd9e1cded`; as filed, sha256 `558b0b5360e4095efaa134df3d1c2643531e7188c88f047ab4e5602a25724024` (= `_INDEX.md` §4). **Frozen version (after amendments A1–A9, 2026-11-25 17:52 EST = 15:52 MST, before any reading): `case-amended.md`, sha256 `dbb2814d11e75caf43133a4bb5967ff8c4fffce4ade91891898bb257199da7a3`.** Section D added after the run (feedback only): `18f40df342044d017b147439827b19a34313ab4c675a1bac2b19e3f40cfe6227` — the version for `_INDEX.md`. The frozen-table hashes below are unchanged after D (re-checked). |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p' case-amended.md` (unit predictions B2f with A3, A4; conclusions B2g with A5; 78 lines): **`ec2bff1170d460187d2b747562ac9eb64981f6790679c1ec966c12290f19f670`**. Of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (cluster predictions B3f, conclusions B3g with A9; 55 lines): **`fa08bf92013485d977d502161771ba2c5f3d116d66410b192d30a62da188f6fa`**. No row is changed after this point. |
| **Harness** | `harness/` (not committed): `TestBackupStoreCap.java` (B2 + A2, md5 `9c0b714d`), `unit-run.sh` (`4aa39cb3`), `MarkCap.java` (B3a job + A7, `78c5ccf6`), `cluster-run.sh` (B3a/B3e with A6–A8, `56c3b767`), `driver.sh` (sequencing, `5b93b471`), `sim611.py` (source-only model, audit, `50bcda5b`). `selfcheck.py` is written after the freeze and only parses raw files against the frozen rows. Instrument checks before run 1 (15:49–15:50 MST): `unit-run.sh --compile-only` BUILD SUCCESS (`run1/unit/mvn-test-compile.log`); `javac` of `MarkCap.java` against the distribution copy's `hadoop classpath` clean; `sim611.py` reproduces every B2f cell (below). |
| **Tiers and values** | Unit: `buffer.size` 0 (default) / 4 MiB / 16 MiB / 64 MiB × shapes small (r 1,027, n 131,072), half (r 524,300, n 300), large (r 2,000,009, n 80), plus `buffer.percent` 0.03125 (small); surefire `-Xmx2048m` ParallelGC; two reps. Cluster: C0 defaults, C1 `size` 64 MiB small, C2 64 MiB half, C3 16 MiB half, C4 `percent` 0.0625 small, C5 64 MiB small with 30,000 records (no spill); reduce `-Xmx1536m`. |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-11-25) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: reduce-task heap held by the BackupStore cache's `byte[]` blocks; the operand of `:611` is the budget `availableSize` against `minSize` = r + 18. Disk spill named, uncapped (A4). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b `size` 0 (default) / 4 / 16 / 64 MiB + percent; B3b default / 16 MiB / 64 MiB / percent 0.0625. |
| A. Core question | real resource measured, not only the counter | Met | B2d `retained` sums the real arrays (exact) beside `accounted` (the counter); `heapDelta` cross-check; cluster `[B` histogram totals (live objects after full GC). Gap named: on the cluster, which arrays belong to the cache is inferred from the A→B delta (B3d). |
| A. Core question | usage driven to the limit and past it | Met | Every group (≥ 134 MB) > 2 × the largest budget (64 MiB) (B2c, B3c); C5 is the deliberate no-spill control. |
| B. Logic | each step says what it establishes | Met | B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Met (after A3, A4, A9) | B2f cells are exact; tolerances for disk, heapDelta, percent run (A4) and for Δ, disk, maxSize at the cluster (A9) made numeric. |
| B. Logic | every plausible outcome has a conclusions row | Met (after A5, A9) | Added: trace miss with the cap holding, refusal not by `:611`, log-capture gap, heapDelta above/below, rep mismatch, percent wiring, in-between overshoot (A5); in-between Δ(C2), C5 spill, DBG611 mismatch, C4 wiring, any other out-of-tolerance reading (A9). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met (after A2, A5, A7, A9) | As filed the disallow evidence was the spill only, which does not single out line 611. Added: the refusal operands at the moment of the first disk write (`refusalAvail < minSize`, unit) and the `:612` DEBUG line `No space available. Available: X MinSize: Y` (both tiers), with predicted X and Y per arm (A3, A7 (v)). |
| B. Logic | alternative explanations and their controls | Met | Size 0 / C0 (no cache), large shape (no tail gap), C5 (instrument sees growth), `count`/output (no records dropped), two unit reps. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B2g + B3f/B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met (after A1, A2, A6–A8) | Node paths, no install, `--daemon` start, log locations, reflection details. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met (after A2, A7, A8) | Fixed arm order, warm-up, pause sampling and disk reading times stated. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc82` (`node1.jason92-326665`): distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2/bin/hadoop` present; JDK 8, Maven 3.6.3, `~/.m2` `hadoop-mapreduce-client-core` 3.4.2; 658 GB free on `/mydata`; 123 GiB RAM available; the B4 ports free; no Java process of the user (checked 15:45 MST); lock taken 15:45:16 MST. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: ≤ 133 MB of arrays in a 2 GiB heap; ≤ 160 MB spill per arm, deleted after each arm. Cluster: map output ≤ 158 MB (sort buffer 256 MB, one spill); a single map output (≈ 135–158 MB) is below the reduce's single-shuffle limit (0.25 × 0.70 × maxMemory ≈ 230 MB), so it is shuffled into memory and merged to disk before `reduce()` (`mapreduce.reduce.input.buffer.percent` 0.0) — the pause-A baseline is taken after that (B3h; checked from `syslog.shuffle`); spill ≤ 160 MB per run; containers AM 1,536 + map 1,536 + reduce 2,048 ≤ 6,144 MB; ≈ 4–5 min per job, 6 jobs. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean): `BackupStore.java:66-67` (EOF 18), `:94-117` (percent, range check, float product, size override, log line), `:128-144` (write → reserveSpace or file cache), `:183-194` (reset closes last block / spill writer), `:304-314` (reinitialize), `:337-344` (first record), `:380-451` (default block, `createNewMemoryBlock` nulls `dataOut` on 0, `reserveSpace` `:437/:446-450`), `:488-516` (closed block charged by used bytes, whole array kept), `:554-582` ("Created file"), `:600-629` (**`:611`**, `:601`, unreserve, reinitialize); `ReduceContextImpl.java:151-153, 255-273` (first record via `getOutputStream` with the same r); `Reducer.java:168-180`; `InMemoryReader.java:44-53` (`buffer = data`); `Merger.java:222, 317, 328, 369`; `IFile.java:295`; `MRJobConfig.java:507, 509`; `mapred-default.xml:596-602`; `BytesWritable.java:185-195`; `TestValueIterReset.java:535-536`; `hadoop-project/pom.xml:187, 2467-2469`. Every B2f in-memory, retained and accounted cell and every disk cell re-derived by `sim611.py` (identical). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, `mvn -B test` in the module, explicit surefire argLine, two reps | A1 (2026-11-25) | `$W` is not defined on the node; never install into the shared `~/.m2`; `-DargLine` is ignored. |
| 2 | One fixed-order test method, warm-up arm, exact in-memory count, line-611 refusal operands, DEBUG capture of `:612` | A2 | Direct evidence for *this* line: the spill alone does not distinguish `:611` from other refusals. |
| 3 | Model check of B2f and predicted `:611` operands per arm | A3 | Makes the new evidence decidable before any reading. |
| 4 | Numeric tolerances for disk, heapDelta, percent run; rep equality | A4 | "≈" must be decidable. |
| 5 | Missing B2g rows and row-1 requirements | A5 | Every outcome needs a row. |
| 6 | Cluster on the node: distribution copy, `hadoop-env.sh`, no aggregation, job jar | A6 | No `-Pdist` build needed: the case patches nothing. |
| 7 | Log locations, sampling, clocks, maxMemory print, DEBUG capture in the task | A7 | Exact observables; C4's maxSize decidable. |
| 8 | `--daemon` start/stop, scripted polling, appcache cleanup | A8 | No SSH to localhost on the nodes. |
| 9 | B3f/B3g numeric tolerances, row-1 requirements, added rows | A9 | "≈" must be decidable. |
| 10 | B1 says "for ≈ 512 KiB values ≈ 2 × the configured size": the excess comes from `:506` (the tail of each closed block is returned to the budget) and is admitted by `:611` comparing the remaining budget with one record, so a uniform workload of just-over-half-block values doubles the heap with no adversarial mix | Left for stage 3 (noted) | Already the case's own prediction (A3 step 6); worth naming in the doc/upstream note. |
| 11 | The `:611` refusal is per record: a record larger than the remaining budget is refused even when the budget left is large (e.g. large shape at 64 MiB: 1.1 MB left, 2.0 MB needed) | Left for stage 3 (noted) | Explains why the large shape stays below S; inside B2f. |

**Agreement criteria** — not applicable unless §5.2 chooses run 2.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25 (node shell MST; session EST = MST + 2 h; container/surefire log lines UTC = MST + 7 h). Lock taken 15:45:16 MST. Freeze 15:52 MST (17:52 EST). Driver started 15:52:48 MST (PID 1714717). Unit 15:52:48–15:53:28 MST. Cluster 15:53:28–16:15:27 MST (jobs 15:54:01–16:15:10). Lock released 16:16:37 MST. |
| Node | **`pc82`** (`node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (surefire, daemons, task JVMs) |
| Build tool | Maven 3.6.3; `mvn -B test` in `hadoop-mapreduce-client-core` against `~/.m2` 3.4.2 (A1); nothing installed |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` (`git status` empty) at repository HEAD `4619e4a1c` → `$R/src`; deleted after the run |
| Distribution (cluster) | `cp -a` of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24); deleted after the run |
| Case-file commit / harness | `cd9e1cded` (+ A1–A9 in `case-amended.md`) / `harness/` outside the repo (md5 in §1; `selfcheck.py` written after the freeze, its output-line parser fixed before it was first run on cluster files) |
| JVMs | Unit: `-Xmx2048m -XX:+UseParallelGC`, `maxMemory` 2,024,275,968 (start and end of both reps). Reduce: `-Xmx1536m`, ParallelGC (`PS Scavenge`/`PS MarkSweep`), `maxMemory` 1,431,830,528 at reducer setup in all six runs (`MARKCAP-INSTR`) |
| Storage | `/mydata` (local, 656 GB free); nothing on `/proj` |
| Full logs | `run1/` here (5.6 MB: `unit/`, `cluster/`, `daemons/` (gzipped), `driver.log`, `selfcheck.txt`). On the node `$R/{logs,conf,harness}` (5.7 MB) remain |

`$R` = `/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2-run1`.

## 3. Runbook defects

None. Every step ran as amended (A1–A9) on the first attempt. (Harness-side, not a runbook defect: `selfcheck.py`
first parsed `hdfs dfs -cat` output that carries a log4j WARN line; the parser was fixed to read the `key<TAB>value` line.
The raw `*.output.txt` files are unchanged.)

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/driver.log`; unit `run1/unit/unit-run.log`,
`run1/unit/rep{1,2}/mvn-test.log`; cluster `run1/cluster/cluster-run.log`. Raw readings: unit
`run1/unit/rep{1,2}/org.apache.hadoop.mapred.TestBackupStoreCap-output.txt` (`BSCAP`, `BSDBG` and INFO lines); cluster
`run1/cluster/<run>.containers/<container>/{stderr,syslog,syslog.shuffle}`, `<run>.histo-{A,B,C}.txt` (full class
histograms), `<run>.histoB-{A,B,C}.txt`, `<run>.jstat-{A,B,C}.txt`, `<run>.backup-{A,B,C,after}.txt`,
`<run>.output.txt`; driver summary `run1/cluster/clchk.csv` (not evidence on its own).

### 4.1 Readings

**Unit tier** (rep 1; rep 2 identical in every exact column — maxSize, accounted, retained, inMemRecs, disk, count,
refusal operands, DEBUG counts; `selfcheck.txt`)

| Arm | inMem / retained / accounted (B2f) | disk (B) | `:611` refusal: record, Available < MinSize (`refusalAvail`, BSDBG line) | heapDelta rep 1 / rep 2 | Evidence |
|---|---|---|---|---|---|
| size 0, small / half / large | 0 / 0 / 0 each | 134,610,950 / 157,290,006 / 160,000,726 (all records) | record 0: 0 < 1,045 / 0 < 524,318 / 0 < 2,000,027 | −89,744 / −90,008; 6,968 / −1,952; −10,112 / −10,112 | `BSCAP,S0-*`, `BSDBG,S0-*` |
| 4 MiB small | 4,083 / 4,198,376 / 4,193,331 | 130,417,709 | record 4,083: 973 < 1,045 | 4,178,936 / 4,178,936 | `BSCAP,S4194304-small` |
| 4 MiB half | 7 / 7,339,852 / 3,670,226 (1.750×) | 153,619,906 | record 7: 524,078 < 524,318 | 7,323,152 / 7,323,152 | `…-half` |
| 4 MiB large | 2 / 4,000,054 / 4,000,054 | 156,000,708 | record 2: 194,250 < 2,000,027 | 5,976,600 / 5,976,600 | `…-large` |
| 16 MiB small | 16,335 / 16,793,504 / 16,776,351 | 117,834,905 | record 16,335: 865 < 1,045 | 16,790,768 / 16,790,768 | `BSCAP,S16777216-*` |
| 16 MiB half | 31 / 32,504,956 / 16,253,858 (1.937×) | 141,036,706 | record 31: 523,358 < 524,318 | 32,524,336 / 32,523,776 | |
| 16 MiB large | 8 / 16,000,216 / 16,000,216 | 144,000,654 | record 8: 777,000 < 2,000,027 | 15,985,176 / 15,986,216 | |
| 64 MiB small | 65,343 / 67,174,016 / 67,108,431 | 67,503,689 | record 65,343: 433 < 1,045 | 67,242,160 / 67,242,160 | `BSCAP,S67108864-*` |
| 64 MiB half | 127 / 133,165,372 / 66,588,386 (**1.984×**) | 90,703,906 | record 127: 520,478 < 524,318 | **122,722,472** (−10.44 MB) / 133,330,064 | |
| 64 MiB large | 33 / 66,000,891 / 66,000,891 | 94,000,429 | record 33: 1,107,973 < 2,000,027 | 66,022,272 / 66,022,656 | |
| percent 0.03125, small | maxSize 63,258,624 = `expFloat` (maxMemory 2,024,275,968); 61,594 / 63,319,704 / 63,258,136 = `sim611.py` | 71,353,912 (= model) | record 61,594: 488 < 1,045 (= model) | 63,381,592 / 63,381,720 | `BSCAP,P0.03125-small` |
| all arms | `count` = n, `lenMismatch` 0, one `BSDBG` line each, `dbgReserving` = A3's block counts (0 / 5,7,3 / 17,31,9 / 65,127,34), "Created file" after every "Created a new BackupStore" | | | | `-output.txt` |
| surefire | 1 run, 0 failures, 0 errors (both reps) | | | | `rep*/…TestBackupStoreCap.txt` |
| JVM | `-Xmx2048m -XX:+UseParallelGC`, `PS MarkSweep` | | | | `BSCAP,instr` |

**Cluster tier** (apps `application_1795647220037_000{1..6}`; reducer `maxMemory` 1,431,830,528 B at setup in every run)

| Run | knob | R1 maxSize | `[B` A → B (Δ) | disk at C (after) | DBG611 (`:612`) | output | Evidence |
|---|---|---|---|---|---|---|---|
| C0 | defaults | 0 | 393,200 → 402,176 (**8,976**) | 134,610,950 (same) | Available 0 MinSize 1,045 | 131,072,131,072 | `C0.*` |
| C1 | size 64 MiB, small | 67,108,864 | 375,776 → 67,586,848 (**67,211,072**) | 67,503,689 | 433 / 1,045 | 131,072,131,072 | `C1.*` |
| C2 | size 64 MiB, half | 67,108,864 | 2,227,352 → 135,453,648 (**133,226,296** = 1.985 × S) | 90,703,906 | 520,478 / 524,318 | 300,000,300 | `C2.*` |
| C3 | size 16 MiB, half | 16,777,216 | 2,207,768 → 34,732,176 (**32,524,408** = 1.939 × S) | 141,036,706 | 523,358 / 524,318 | 300,000,300 | `C3.*` |
| C4 | percent 0.0625, small | **96,239,616** (setup maxMemory × 0.0625f = 89,489,408) | 400,376 → 96,781,352 (**96,380,976** = 1.0015 × M) | 38,373,861 (= `sim611.py` for M) | 871 / 1,045 (= model for M) | 131,072,131,072 | `C4.*` |
| C5 | size 64 MiB, 30,000 small | 67,108,864 | 417,968 → 31,883,696 (**31,465,728**) | no `backup_*` file, no "Created file" | none (`dbgNoSpace=0`) | 30,000,030,000 | `C5.*` |
| all | "Created file: output/backup_0_0.out" | C0–C4 yes, C5 no | | | | | `syslog` |
| all | shuffle | `MergerManager: memoryLimit=1002281344, maxSingleShuffleLimit=250570336`; "finalMerge called with 1 in-memory map-outputs and 0 on-disk"; "Merged 1 segments, 134610946 (157290002) bytes to disk to satisfy reduce memory limit" before `reduce()` | | | | | `syslog.shuffle`, `syslog` |
| all | DEBUG counts | `dbgReserving` C0 0, C1 65, C2 127, C3 31, C4 92, C5 30 | | | | | `MARKCAP-RESULT` |
| C4 | jstat at pause A | S0C 65,536 K, OC 1,044,992 K (young max 524,288 K): OC + young max − S0C = 1,503,744 K = 1,539,833,856 B; × 0.0625 = 96,239,616 = R1 | | | | | `C4.jstat-A.txt` |
| all | jobs | client rc 0 ×6; leftover Java processes after stop 0 | | | | | `cluster-run.log` |

Relations (informative): Δ(C2)/Δ(C3) = 4.096 (B3f 4.1); Δ(C1) − Δ(C5) = 35.7 MB (B3f ≈ 36 MB). Every disk-at-C value
equals the `sim611.py` model to the byte; every Δ is within 61 KB of the model's arrays (C1 67,174,016; C2 133,165,372;
C3 32,504,956; C4 96,332,254; C5 31,457,280).

### 4.2 Conclusion and logic

1. **Validity.** Unit: argLine confirmed inside the JVM [observed: `BSCAP,instr`]; every arm wrote past its budget and
   spilled [observed: `disk`, "Created file" lines]; surefire 1/0/0 twice [observed]. Cluster: four daemons up
   (`jps-start.txt`), six jobs rc 0 [observed: `cluster-run.log`]; the shuffle's in-memory map output was merged to disk
   before `reduce()` and pause-A `[B` totals are 0.38–2.2 MB, so no map output was held at the samples [observed:
   `syslog.shuffle`, `histoB-A`]; C0–C4 exceeded their budgets [observed: backup files]. Valid.
2. **Readings.** Two out-of-line readings. (a) Unit rep 1, 64 MiB half: heapDelta 122,722,472 is 10.44 MB below
   `retained`; rep 2 of the same arm reads 133,330,064 (+0.16 MB) [observed]; heap can not hold fewer bytes than the
   arrays that are still reachable, so the rep-1 baseline must have included ≈ 10 MB that was freed by the second reading
   [inferred]. (b) Cluster C4: R1 96,239,616 ≠ 0.0625f × the `maxMemory` printed at reducer setup (89,489,408)
   [observed]. Under ParallelGC `maxMemory()` = old max + young max − survivor capacity, and the survivor capacity shrank
   between setup and `mark()`: the shuffle's `memoryLimit` 1,002,281,344 = 0.70 × 1,431,830,528 (setup value) and jstat at
   pause A gives 1,539,833,856, whose 0.0625f product is exactly R1 [observed numbers; the formula is inferred from the
   JDK, not observed]. All other C4 readings (Δ, disk, DBG611) match the model computed from the logged M [observed].
3. **Matched rows.** Unit — **B2g row 1** with A5's requirements: every in-memory, retained and accounted cell exact in
   both reps; disk = model to the byte; count = n; percent arm maxSize = `expFloat` and cells = model; the line-611
   evidence in all 13 arms (the first disk record was refused with `availableSize` < `minSize`, values = A3, and exactly
   one `No space available` line with the same values); rep 2 = rep 1 [observed: `selfcheck.txt`]. The heapDelta
   deviation (a) matches A5's added row "heapDelta < retained − 4 MiB … in one arm of one rep and the same arm within
   tolerance in the other rep: row 1 stands, artefact recorded". Cluster — every requirement of A9's row 1 holds for C0,
   C1, C2, C3, C5, and for C4 except the maxSize equation; reading (b) is A9's added row **"C4's maxSize ≠
   `(int)(maxMemory × 0.0625f)` → Not confirmed"** (maxMemory "from `MARKCAP-INSTR`", frozen). The tier is therefore
   **Not confirmed**; the row's stated meaning ("knob wiring differs from the trace") is not what the evidence in (b)
   shows, which is recorded as feedback, not used to change the row.
4. **Excluded rows.** Unit: "retained grows with n / disk = 0" (Refuted) — retained stops at the B2f value while
   131,072 records were written and every arm spilled; "retained the same for all sizes" (Refuted) — 0 → 4.2 → 16.8 →
   67.2 MB (small); "accounted > maxSize" (Refuted) — never; "count ≠ n" — none; "size 0 retained > 0" — 0; row 2 and the
   in-between row — half ratios 1.750/1.937/1.984 as traced; refusal not by `:611` — every refusal had Available < MinSize
   and logged `:612`; heapDelta above retained + 4 MiB — none (max +1.99 MB at 4 MiB large: the 2 MB value array);
   rep mismatch, percent wiring — none. Cluster: Δ(C1) ≥ 120 MB (Refuted) — 67.2 MB; |Δ(C1) − Δ(C0)| < 8 MB (Refuted) —
   67.2 MB apart; Δ(C2) ≤ 125.2 MB (in-between / tighter) — 133.2 MB; C5 out of band or spilling — 31.5 MB, no file;
   DBG611 mismatch — none; any other out-of-tolerance reading — none; OOM / wrong output — none.
5. **Observed vs. inferred.** (i) That rep-1's heapDelta miss is a baseline artefact (inferred; supported by rep 2 and
   by the exact reflection sum). (ii) That C4's mismatch comes from `maxMemory()` moving with the ParallelGC survivor
   size (inferred mechanism; the two maxMemory values are observed via `memoryLimit`/`MARKCAP-INSTR` and jstat). (iii) On
   the cluster, the A→B `[B` delta is the cache's arrays (inferred from C0 ≈ 0, C5 growth and the byte-exact model
   agreement; the unit tier observes the arrays directly).
6. **Deviations and gaps.** A1/A6 use the prebuilt artifacts and distribution instead of the case's builds (same 3.4.2
   code; no patch). Instruments were added (A2, A7) and did not change `BackupStore`. The C4 maxMemory instrument read the
   value at the wrong moment; it decides the cluster verdict under the frozen rule. Multi-key windows and reset-mode
   `mark()` (A3 step 7) were not exercised.
7. **Core question.** Usage follows the constraint: at `size` 0 / 4 / 16 / 64 MiB and percent 0.03125 the cache's arrays
   stop at the traced values (small records: 0 / 4.20 / 16.79 / 67.17 / 63.32 MB, within one block of the budget) while
   every further record goes to `backup_0_0.out` (parts 3, 4); in a real reduce task the live `byte[]` grows by 0 / 67.2 /
   96.4 MB for the default / 64 MiB / percent 0.0625 and by 31.5 MB for a group that fits (part 3 table). The disallow
   branch is line 611 itself: every switch to disk, in every arm and every run, happened on a record with
   `availableSize` < `minSize` and logged `:612` (parts 3, 4). So the check caps the cache's heap — loosely: with
   ≈ 512 KiB records it holds 1.94–1.98 × the budget (unit 133,165,372 B and cluster 133,226,296 B at 64 MiB), because
   closed blocks return their tails to the budget (`:506`) while `:611` only compares the remaining budget with one record.

**Conclusion (one line):** Unit — B2g row 1 (with A5's heapDelta-artefact row) — **Confirmed** (caps; ≈ 2× with
half-block records). Cluster — A9 row "C4's maxSize ≠ (int)(maxMemory × 0.0625f)" — **Not confirmed** (every other
row-1 requirement met; the miss is an instrument-timing artefact by the evidence in 4.2 (2b), not a verdict-changing
reading under the frozen table).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`python3 -I harness/selfcheck.py run1` re-parsed the raw surefire output of both reps and the reducer containers'
`stderr`/`syslog`/`syslog.shuffle`, the histogram, backup and output files: **226 PASS, 2 FAIL** (`run1/selfcheck.txt`);
the two FAILs are exactly the readings (a) and (b) of 4.2. Then the raw files were re-opened by hand:

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `rep1/…-output.txt` instr line (`-Xmx2048m; -XX:+UseParallelGC`, `PS MarkSweep`); `C2.containers/…_000003/syslog.shuffle` `memoryLimit=1002281344, maxSingleShuffleLimit=250570336`, "Merged 1 segments, 157290002 bytes to disk to satisfy reduce memory limit"; `cluster-run.log` rc 0 ×6, "leftover … 0". |
| 2. Readings | yes | `rep1` vs `rep2` `BSCAP,S67108864-half` heapDelta lines; `C4…/stderr` `MARKCAP-INSTR maxMemory=1431830528`, `C4…/syslog` "Created a new BackupStore with a memory of 96239616", `C4.jstat-A.txt` S0C 65536.0, OC 1044992.0. |
| 3. Matched row | yes | Unit cells re-read against B2f/A3 (all exact); cluster R1 lines, DBG611 lines, `backup-C` sizes, `histoB-{A,B}` re-read for each run (table in 4.1). The cluster row is the frozen A9 C4 row, applied as written. |
| 4. Excluded rows | yes | Each refuting row fails on a reading named in part 4. |
| 5. Observed vs. inferred | yes | (i) and (ii) explain (a) and (b) but are not used to move a verdict: (a) is decided by A5's own row, (b) leaves the tier Not confirmed. |
| 6. Deviations and gaps | yes | No runbook defect; the C4 instrument timing is recorded. |
| 7. Core question | yes | Follows B1: held heap tracks the knob, the rest spills, the refusal is `:611`, half-block records ≈ 2×. |

### 5.2 Run 2?

**No** — 2026-11-25. The unit tier rests on exact observations repeated twice; the cluster tier's only miss is an
instrument-timing artefact that a rerun under the same frozen rule would reproduce (the rule fixes the maxMemory reading
at reducer setup), so a run 2 cannot settle it; the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** (unit Confirmed — caps; cluster Not confirmed,
README "Weak classes" rule of 2026-10-29).

**Claim tested (B1):** when a reducer marks a values iterator and iterates a key group larger than the budget, the heap
held by the mark-reset cache rises with `mapreduce.reduce.markreset.buffer.percent` / `.size` and then stops, the rest of
the group going to `backup_*.out` on local disk; ≈ the configured size (within one block) for small values, ≈ 2 × the
configured size for ≈ 512 KiB values while the budget's accounting stays ≤ the configured size.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 (+ A5 heapDelta-artefact row): every B2f cell exact in both reps (e.g. 64 MiB: small 67,174,016 B held, 65,343 records; half 133,165,372 B = 1.984 × size with accounted 66,588,386 ≤ size; large 66,000,891); default 0 B; percent 0.03125 → maxSize 63,258,624 = `(int)(maxMemory × p)`; every spill started by a `:611` refusal (Available < MinSize, e.g. 433 < 1,045) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Not confirmed** — A9 row "C4's maxSize ≠ (int)(maxMemory × 0.0625f)" (96,239,616 vs 89,489,408 from the setup-time maxMemory). All other row-1 requirements met: Δ 0.009 / 67.2 / 133.2 / 32.5 / 96.4 / 31.5 MB for C0–C5, disk byte-exact, `:611` DBG lines as predicted, outputs correct | undetermined (strict); caps on every reading | run 1 + self-check | 2026-11-25 |

**Open call for Jingsong.** The C4 maxSize equals 0.0625f × the `maxMemory()` the JVM reported when the store was
built (1,539,833,856 = OC 1,044,992 K + young max 524,288 K − S0C 65,536 K at pause A, `C4.jstat-A.txt`); the frozen A9
row fixed the reading at reducer setup, when the survivor space was larger (1,431,830,528; the shuffle's
`memoryLimit` 1,002,281,344 = 0.70 × that value). If this is accepted as an instrument-timing artefact, the cluster tier
is B3g row 1 (Confirmed — caps) and the class **true positive**.

**Positive control** (not required for a positive estimate): unit and cluster size 0 / C0 (0 B held, everything on
disk) against C5 (a group that fits: 31.5 MB held, no spill).

**Feedback filed:** `case-amended.md` — amendments A1–A9 (audit) and section D. Not written to the repository (this run
was told not to edit it); to file: copy `case-amended.md` over the case file, this file to
`hadoop/stage4-runtime-verification/jingsong/results/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-2--autonomous.md`,
`run1/` to `results/…-2--autonomous/run1/`, `harness/` to `harness/…-2--autonomous/`; update the `_INDEX.md` row
(stage 4: unit Confirmed — caps, cluster Not confirmed, weak TP; sha256 of `case-amended.md` with section D), `queue.csv`
order 43, `FLOWCHART.md` counts.

**Notable findings.**
- **Memory holder worth an OOM look — uniform ≈ 512 KiB values double the cache.** No adversarial mix is needed: with
  every record just over half a block (r = 524,300), each 1 MiB block holds one record, `:506` returns the 524,258-byte
  tail to the budget, and `:611` keeps admitting new 1 MiB blocks while the remaining budget is ≥ one record. Result:
  133,165,372 B held at `buffer.size` 64 MiB (unit, 1.984×) and 133,226,296 B of live `byte[]` in a real reducer
  (cluster C2), with the budget's accounting at 66,588,386 ≤ 64 MiB. A job sized at `markreset.buffer.percent` p holds
  up to ≈ 2p of the reduce heap (on top of the shuffle's 0.70, no cross-check); p ≥ ≈ 0.3–0.4 with such values is an OOM
  candidate. Doc/upstream note: "percentage of memory" is not a bound on the heap used.
- **The percent knob follows `Runtime.maxMemory()` at the moment the store is built**, which under ParallelGC moves with
  the survivor size: the same `-Xmx1536m` reducer reported 1,431,830,528 at setup and 1,539,833,856 at `mark()`, a 7.5%
  larger budget than one computes from the earlier value (C4).
- **`:611` refuses per record:** a record larger than the remaining budget goes to disk even when much budget is left
  (64 MiB, 2 MB records: 1,107,973 B left, 33 records held, 66.0 MB = 0.983 × size); all later records then go to disk
  too, even small ones that would fit (`BackupStore.java:133-136`).
- **Disk is uncapped:** at the default 0.0 the whole group (134.6 MB) went to `output/backup_0_0.out`
  (`LocalDirAllocator` size −1, `BackupStore.java:577-578`).
- Line `:601` fires only inside `reinitialize()` at maxSize 0 (`reserve(0, 0)`): every refusal of a record, the default
  included, is `:611` (`No space available. Available: 0 MinSize: 1045` in C0 and at size 0).

**Left on the node `pc82`:** `$R` with `logs/` (unit, cluster, gzipped daemon logs, `driver.log`), `conf/` and `harness/`
— 5.7 MB; `src/`, `hadoop/`, `nn/`, `dn/`, `tmp/`, `nm-local/`, `nm-logs/`, `job/`, `pids/` deleted. No process running
(checked 16:16 MST); PID file `/mydata/s4/DRIVER-jingsong-h43.pid` removed; lock `/mydata/s4/NODE-LOCK` released at
16:16:37 MST.
