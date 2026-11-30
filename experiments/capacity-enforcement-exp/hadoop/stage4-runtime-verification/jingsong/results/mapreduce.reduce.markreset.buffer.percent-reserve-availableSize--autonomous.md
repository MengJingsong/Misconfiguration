# mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous — stage-4 results  <!-- file: results/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous.md -->

> **Case:** [`mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous.md) (Jingsong's queue, order 42; `BackupStore.java:601`, `if (availableSize == 0) { return 0; }` in `BackupRamManager.reserve(int)`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — 2026-11-25, node `pc91`
>
> **Outcome class:** **true positive** — estimate `positive`, effect `caps` on both tiers (an approximate cap: up to ≈ 2 × maxSize with an adversarial record-size mix); line 601 itself confirmed degenerate (true only at budget 0, removable without effect)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository (stage-4 worker for Jingsong). Paths below are relative to `~/writeup-hadoop/out/o42/`:
`run1/` holds the small logs copied off the node, `harness/` the instruments, `case-amended.md` the case file with the
dated amendments A1–A8 (and, after the run, section D). Orders 41 (`:437`) and 43 (`:611`) check the same key in the same
class; order 41's harness was used as a model for the approach, but every instrument here was written for this file and
every prediction was re-derived from the source; nothing here uses order 41's or 43's readings.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `4619e4a1c`; the case file was last changed in `cd9e1cded`; as filed (identical to the stage-3 copy here), sha256 `ca993267eded6439a0bed912012cc6d6cec9fb8a2ffa1b675d39861d89122f8e`. **Frozen version (after amendments A1–A8, 2026-11-25 17:52 EST = 15:52 MST, before any reading): `case-amended.md`, sha256 `4cd9bc5c2728660fe580b95d72ad792722d051689233b8338818c5a1a9dad9ce`.** Section D added after the run (feedback only): `0d1251a2af5193cba603a147aa0bd71e967bcfb6251fb2696b0df42b83a58e8a` — the version for `_INDEX.md`. The frozen-table hashes below are unchanged after D (re-checked). |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p' case-amended.md` (unit predictions B2f + A4, conclusions B2g + A5; 69 lines): **`8fdf7a85ae8ab0dcdfb2e777afafbe8a346e790e79d4def8d707b31e4c1ebeac`**. Of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (cluster predictions B3f, conclusions B3g, A8; 63 lines): **`3ecb1b588bd5de1cfa32a9db8092c7221a1027a29289928a79afc70d7c6ec17f`**. No row is changed after this point. |
| **Harness** | `harness/` (md5): `TestBackupStoreBudget.java` (B2, `fd16b6a7`), `patch601.py` (A3 probe/ablation patch, `d707a56d`), `unit-run.sh` (`b008e3a9`), `MarkResetJob.java` (B3a job, `7a960dbd`), `cluster-run.sh` (B3a/B3e with A6–A7, `9a6048a9`), `driver.sh` (`2528b466`), `model.py` (source-only model, part of the frozen predictions A4/A8, `9ff8d8c7`). `selfcheck.py` is written after the freeze. Not committed. Instrument checks before run 1 (no readings): `unit-run.sh --compile-only` BUILD SUCCESS on `pc91` (15:50 MST); `javac` of `MarkResetJob.java` against the distribution copy's `hadoop classpath` clean; `patch601.py probe` applies to the node copy's `BackupStore.java` (expected lines matched); `patch601.py` dry run (probe and ablate) on copies of the repository file: diffs touch lines 587, 600–601 / 601–603 only, 630 lines kept; `model.py` reproduces every B2f cell and the CS, CA, C25 cells of B3f. |
| **Tiers and values** | Unit: U0 (default 0.0), U1, U4, U16 (`buffer.size` 1/4/16 MiB), UP (`percent` 0.01), UA4, UA16 (adversarial) × builds orig1, orig2, probe, ablate; surefire `-Xmx2048m -XX:+UseParallelGC`. Cluster: C0 (0.0, default), C5, C10, C25 (percent 0.05/0.10/0.25), CS (0.25 + size 32 MiB), CA0 (adversarial, 0.0; added), CA (adversarial, size 64 MiB), CR (retain control), C0p, C5p (line-601 probe; added); one key group of 2,684,354 × 100 B (adversarial 200 pairs); reduce `-Xmx1536m` ParallelGC. |
| **Audit bottom line** | **Ready after amendments** (A1–A8, 2026-11-25) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2: reduce-task heap held by `BackupStore.MemoryCache`'s `byte[]` blocks; the disk spill named and uncapped (A2, A3 step 8). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: `size` 0 (default path) / 1 / 4 / 16 MiB + `percent` 0.01; B3b: `percent` 0.0 (default) / 0.05 / 0.10 / 0.25 + `size` override. |
| A. Core question | real resource measured, not only the counter | Met | B2d `R` is the exact retained array capacity (A2 (i) removes a double count); cluster `[B` live bytes after a full GC (`GC.class_histogram`); `availableSize` read beside it. Gap named in B3d (no per-object attribution on the cluster; handled by baselines). |
| A. Core question | usage driven to the limit and past it | Met | D = 33.5 MB > every unit budget; cluster D = 268 MB > N at C5/C10/CS; C25 > D is the no-cap control. |
| B. Logic | each step says what it establishes | Met | B2h, B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Met (after A4, A8) | B2f exact; "≈" made numeric (A4, A8); UP and C5/C10/C25 as the frozen model's function of the logged N. |
| B. Logic | every plausible outcome has a conclusions row | Met (after A5, A8) | Added: trace miss with cap holding, irreproducible, percent derivation wrong, partial overshoot, line-601 probe/ablation outcomes, instrument failures, tolerance misses, missing readings. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met (after A3, A5, A8) | Ceiling: R / Δ follow maxSize. Disallow: backup file + `Created file` in every capped arm; for line 601 itself, a direct probe counter (A3) replaces the state inference B2d proposed. |
| B. Logic | alternative explanations and their controls | Met (after A7) | U0/C0 zero budget; C25 no-cap control; CR instrument control; CS override; ablation for "redundant"; CA0 baseline for the 1 MiB-record buffers (A7 (ii)). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 + B2f/B2g + B3f/B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met (after A1–A3, A6, A7) | Node paths, no install, `--daemon`, log locations, R dedupe, job keys. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met (after A2, A7) | Hold detection by `stderr` marker; readings listed per hold; B3a's double use of "mode" split (A7 (i)). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc91` (`node0.jason92-326665`): distribution `/mydata/jingsong-s4/hadoop-base/.../hadoop-3.4.2/bin/hadoop` present (1.1 GB); JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2 incl. `hadoop-mapreduce-client-core` jar and tests jar; 703 GB free on `/mydata`; 118 GiB RAM free; ports 9000/9870/9864–9868/8030–8033/8088/8040/8042/13562 free; no java process of the user (15:41 MST). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 33 MB of arrays in a 2 GiB heap, ≤ 39 MB spill per test, 4 builds × ≈ 1–2 min. Cluster: per job ≤ 0.8 GB on `/mydata` (map output, shuffle, backup; the app dir is removed after each job); NM 6,144 MB ≥ AM 1,536 + map 1,536 + reduce 2,048; ≈ 5 min per measured job (2 × 90 s holds), 10 jobs ≈ 50 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean): `BackupStore.java:66-67` (EOF 18), `:94-117` (percent, range check, float product, size override, INFO line), `:128-144`, `:183-222` (reset closes the open block / the writer), `:304-314`, `:337-356`, `:369-378`, `:380-451` (block size, reinitialize, createNewMemoryBlock, reserveSpace), `:488-516` (slack unreserved, whole array kept), `:554-582` ("Created file", size −1), **`:600-618` (line 601: reached from `:616` only when `availableSize ≥ minSize`; `minSize` is `defaultBlockSize` = min(1 MiB, maxSize) or length + 18, so `availableSize == 0` there needs maxSize 0 — the case's A3 step 2 holds)**; `ReduceContextImpl.java:151-153, 255-277, 316-323`; `Reducer.java:167-181`; `InMemoryReader.java:44-52`; `IFile.java:295`; `MRJobConfig.java:507, 509`; `mapred-default.xml:596-602`; `ConfigUtil.java:255-256`; `BytesWritable.java:83-85`; `DataOutputBuffer.java:93-95` (exact capacity); `hadoop-project/pom.xml:187, 2469`. Every B2f cell re-derived by `model.py` (identical). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, `mvn -B test` in the module with an explicit `maven-surefire-plugin.argLine` | A1 (2026-11-25) | `$WORK/hadoop-3.4.2` does not exist; never install into the shared `~/.m2`; surefire ignores `-DargLine`. |
| 2 | A direct line-601 counter (probe build) and an ablation (lines 601–603 removed) | A3 | B2d infers line 601 from state only; the Estimate's "behaviourally redundant" is testable directly. |
| 3 | R by identity; reading points and fields named | A2 | After `reset()` without a spill `dataOut` aliases the last segment's array (double count). |
| 4 | Exact B2f values from the source-only model; UP as a function of the logged maxSize (float product, `maxMemory` < `-Xmx`) | A4 | "≈" must be decidable. |
| 5 | Missing B2g rows | A5 | Every outcome needs a row. |
| 6 | Cluster on the node: distribution copy, `--daemon`, job jar, probe distribution | A6 | No `-Pdist` build needed; SSH to localhost fails. |
| 7 | Split B3a's "mode"; CA0 baseline for CA; probe runs C0p/C5p; hold detection and readings | A7 | 1 MiB records grow reduce-side buffers C0 lacks (source); exact observables. |
| 8 | B3f/B3g numeric tolerances, row-1 requirements, added rows | A8 | "≈" must be decidable. |
| 9 | B2b's UP row says "≈ 19–20 MB under -Xmx2048m"; the honest range is 18.3–21.5 MB (`maxMemory` < `-Xmx` under ParallelGC) | Covered by A4 | Source/JVM fact, not a reading. |
| 10 | B3a's `-Xmx1536m` makes the single-shuffle limit (0.25 × 0.70 × maxMemory ≈ 240–282 MB) straddle the 268 MB map output, so the shuffle may go to memory or disk depending on `maxMemory` | Left for stage 3 (noted) | Either way `mapreduce.reduce.input.buffer.percent` 0.0 frees it before the reduce, and every uniform run has the same shuffle, so Δ cancels; not needed for the verdict. |
| 11 | The Entry pointer line (601) is degenerate; a case filed from it tests the key's budget, not the line | Left for stage 3 (noted) | The probe and ablation (A3) answer the line's own question. |

**Agreement criteria** — not applicable unless §5.2 chooses run 2.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25 (node shell MST; session EST = MST + 2 h; container, daemon and surefire log lines UTC = MST + 7 h). Lock taken 15:41:34 MST. Freeze 15:52 MST (17:52 EST). Driver 15:53:17–16:23:13 MST: unit 15:53:17–15:54:09, cluster 15:54:11–16:23:13 (jobs 15:54:39–16:22:58). Lock released 16:23:47 MST. |
| Node | **`pc91`** (`node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (surefire, daemons, task JVMs; `run1/unit/*/…-output.txt` `BSBUD,instr` lines) |
| Build tool | Maven 3.6.3; `mvn -B test` in `hadoop-mapreduce-client-core` against `~/.m2` 3.4.2 (A1); probe jar by `mvn -o package` (never installed) |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` (`git status` empty) at repository HEAD `4619e4a1c` → `$R/src`; `BackupStore.java` restored by `git checkout` after each patched build (`unit-run.log`: only the test file untracked); deleted after the run |
| Distribution (cluster) | `cp -a` of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24); probe copy `cp -al` + probe jar (md5s in `cluster-run.log`); both deleted after the run |
| Case-file commit / harness | `cd9e1cded` (+ A1–A8 in `case-amended.md`) / harness outside the repo (`harness/`, md5 in §1; `selfcheck.py` md5 `8cefebf9`, written after the freeze and before any reading) |
| JVMs | unit: `-Xmx2048m -XX:+UseParallelGC`, `maxMemory` 2,024,275,968 B (0.943 × 2 GiB). Reduce: `-Xmx1536m -XX:+UseParallelGC` (`launch_container.sh`), `maxMemory` 1,431,830,528 B (0.889 × 1536 MiB) at store creation and H1 |
| Storage | `/mydata` (local, 703 GB free); nothing on `/proj` |
| Full logs | `run1/` here (7.5 MB). On the node only `$R/{logs,conf,harness}` (6.7 MB) remain |

`$R` = `/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-run1`.

## 3. Runbook defects

None. Every step ran as amended (A1–A8) on the first attempt. (The driver log's "CR: HOLD H2 start never seen" is by design: CR has only H1, A7 (iv).)

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/driver.log`; unit `run1/unit/unit-run.log`,
`run1/unit/<build>/mvn-test.log`; cluster `run1/cluster/cluster-run.log`. Raw readings: unit
`run1/unit/<build>/org.apache.hadoop.mapred.TestBackupStoreBudget-output.txt` (`BSBUD` lines, log lines),
`run1/unit/<build>/javap-reserve.txt`, `BackupStore.diff`; cluster `run1/cluster/<run>.containers/<container>/{stderr,syslog,syslog.shuffle,launch_container.sh}`,
`<run>.H{1,2}.{histo,histo-B,histo-top,jstat,backup,du,rss}.txt`, `<run>.backup-after.txt`, `<run>.output.txt`.

### 4.1 Readings

**Unit tier** (orig1; orig2 and ablate identical in every compared field, probe identical too)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Instrument | JDK 1.8.0_514, args `[-Xmx2048m, -XX:+UseParallelGC]`, `PS MarkSweep`, `maxMemory` 2,024,275,968 | `BSBUD,instr` |
| U0 (size 0, default path) | maxSize 0; `avail0` 0, `block0` 0, `dout0Null` true; inmem 0, R 0; diskRecs 335,544; file 33,554,406 B; "Created file" | `BSBUD,orig1,U0` |
| U1 (1 MiB) | inmem 10,485; acc 1,048,518; R 1,048,576 (1 array); diskRecs 325,059; file 32,505,906 | `BSBUD,orig1,U1` |
| U4 (4 MiB) | inmem 41,942; acc 4,194,290; R 4,194,536 (4 × 1 MiB + 232); diskRecs 293,602; file 29,360,206; avail4 3,145,728 | `BSBUD,orig1,U4` |
| U16 (16 MiB) | inmem 167,769; acc 16,777,206; R 16,778,144 (16 × 1 MiB + 928); diskRecs 167,775; file 16,777,506 | `BSBUD,orig1,U16` |
| UP (percent 0.01) | maxSize 20,242,760 = `(int)(2,024,275,968 × 0.01f)` (`expFloat`); inmem 202,424; acc 20,242,760; R 20,243,862 (+1,102); diskRecs 133,120; file 13,312,006 — all = `model.py` for that maxSize | `BSBUD,orig1,UP`, log "Created a new BackupStore with a memory of 20242760" |
| UA4 (4 MiB, adversarial) | inmem 7; acc 3,145,810; **R 7,339,972 = 1.750 × maxSize**; diskRecs 73; file 38,796,722 | `BSBUD,orig1,UA4` |
| UA16 (16 MiB, adversarial) | inmem 31; acc 15,728,962; **R 32,505,556 = 1.937 × maxSize**; diskRecs 49; file 26,214,002 | `BSBUD,orig1,UA16` |
| Every arm | accW = acc, Rw = R; count = N; 0 length mismatches; CRC equal; after reinitialize segs4 0, R4closed 0; a spill file and "Created file" line (7 per build) | `BSBUD` lines, `log-lines.txt` |
| **Probe** (line 601) | p601true **1/1/2 at U0**, **0/0/0 in U1, U4, U16, UP, UA4, UA16**; p601reach U0 1/2, U1 1/2, U4 5/6, U16 17/18, UP 20/21, UA4 7/8, UA16 31/32 (all = model); 2 log lines `BackupStore.java:reserve(601) - L601PROBE true … requested=0`, both in U0 | `BSBUD,probe,*`, `probe/log-lines.txt` |
| **Ablate** (lines 601–603 removed) | `javap` of `reserve(int)` 30 lines vs 35 (guard gone); every compared field of all 7 arms identical to orig1 | `ablate/javap-reserve.txt`, `ablate/BackupStore.diff`, `BSBUD,ablate,*` |
| Surefire | 7 run, 0 failures, 0 errors in each of orig1, orig2, probe, ablate | `<build>/…TestBackupStoreBudget.txt` |

**Cluster tier** (apps `application_1795647259153_000{1..10}`; reduce `maxMemory` 1,431,830,528; every job rc 0)

| Value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| 0.0 | C0 | N; `[B` H1/H2; backup H2; "Created file"; n1/n2 | N = 0; 378,632 / 340,312 B (baseline); 268,435,406 B (= model); 1; 2,684,354 / 2,684,354 | `C0.containers/…_0001_01_000003/{syslog,stderr}`, `C0.H*.histo-B.txt`, `C0.H2.backup.txt` |
| 0.05 | C5 | same; Δ = `[B` − C0 | N = 71,591,528 (= float formula); Δ 71,631,992 / 71,630,888 (R_model 71,595,472; +36,520 / +35,416); backup 196,845,206 (= model); 1; n1 = n2 | `C5.*` |
| 0.10 | C10 | same | N = 143,183,056; Δ 143,284,280 / 143,282,088 (R_model 143,190,944; +93,336 / +91,144); backup 125,254,906 (= model); Δ(C10)/Δ(C5) = 2.0003 | `C10.*` |
| 0.25 | C25 | same | N = 357,957,632 (> D); Δ 269,619,248 / 269,653,704 (257 MiB = 269,484,032; +135,216 / +169,672); no backup file, no "Created file" | `C25.*` |
| 0.25 + size 32 MiB | CS | same | N = 33,554,432 (size overrides percent); Δ 33,563,936 / 33,563,408 (R_model 33,556,288; +7,648 / +7,120); backup 234,881,606 (= model) | `CS.*` |
| 0.0, adversarial | CA0 | `[B`; backup | 4,070,368 / 4,057,416 B (3.69 MB above C0: the 1 MiB-record buffers A7 (ii) expected); backup 209,714,006 (= model) | `CA0.*` |
| size 64 MiB, adversarial | CA | N; Δ = `[B` − CA0 | N = 67,108,864; **Δ 133,222,952 / 133,220,920 = 1.985 × N** (R_model 133,167,262; band [127,506,842, 135,266,304]); backup 143,654,082 (= model); 400/400. For information: `[B` − C0 = 136,914,688 (2.040 × N) | `CA.*`, `CA0.*` |
| 0.0, retain | CR | Δ at H1 | 77,580,544 B (expected 77,548,016; band ± 5 %); no BackupStore line, no backup file; kept 745,654 | `CR.*` |
| 0.0, probe | C0p | `L601PROBE` lines in reduce `syslog` | 2 `true` (23:21:54 and 23:22:08 UTC, `requested=0`), 2 `reached` (`availableSize=0`); HADOOP_MAPRED_HOME = `hadoop-probe` | `C0p.containers/…_0009_01_000003/{syslog,launch_container.sh}` |
| 0.05, probe | C5p | same | 0 `true`, 70 `reached` (= model for N 71,591,528); the first and last (the two `reinitialize()` calls) show `availableSize=71591528` | `C5p.containers/…_0010_01_000003/syslog` |
| all uniform | shuffle | where the map output went | "Shuffling to disk since 268435402 is greater than maxSingleShuffleLimit (250570336)"; "finalMerge called with 0 in-memory map-outputs and 1 on-disk" (CA/CA0: 1 in-memory output merged to disk, "to satisfy reduce memory limit") | `syslog.shuffle`, `syslog` |
| informative | heap after `System.gc()` (HOLD line) | C0 7.36 MB, C5 79.07, C10 150.77, C25 277.17, CS 40.93, CR 95.17 MB at H1 | `stderr` HOLD lines |

### 4.2 Conclusion and logic

1. **Validity.** Unit: argLine confirmed from inside each JVM [observed: `BSBUD,instr`]; every arm wrote past its budget and
   spilled [observed: `files=1`, "Created file" ×7 per build]; replay exact (count, lengths, CRC) [observed: `BSBUD`];
   surefire 7/0/0 in all four builds [observed]. The probe and ablation builds ran the intended code [observed:
   `javap-reserve.txt` 76 lines with 8 `L601` references / 30 lines without the guard; orig 35 lines]. Cluster: four
   daemons up (`jps-start.txt`), ten jobs rc 0 [observed: `cluster-run.log`]; reduce JVM `-Xmx1536m -XX:+UseParallelGC`
   [observed: `launch_container.sh`]; no map output in reduce memory during the holds [observed: `syslog.shuffle`,
   finalMerge lines]; every capped run exceeded its budget (D = 268 MB vs N ≤ 143 MB, CA 210 MB vs 64 MiB) [observed:
   backup files]; both hold readings present for every markreset run [observed: `*.H{1,2}.histo-B.txt`]. Valid.
2. **Readings.** No outlier. Uniform Δ sits 7–170 KB above R_model, growing with the number of blocks (per-segment
   reader objects; C25 has 257 segments) [inferred: the excess scales with block count: CS 7.6 KB / 33 blocks, C5 36 KB
   / 69, C10 93 KB / 137, C25 135 KB / 257]. `maxMemory` printed at H2 is larger (1,543,503,872) in the runs that had a
   `jcmd` full GC at H1, and unchanged (1,431,830,528) in the probe runs without one [observed: HOLD lines]: ParallelGC
   resized the survivor space; N was fixed at store creation before H1 and matches the H1 value [observed: syslog N].
   CA − C0 (2.040 × N) would have exceeded "2 × N + 1 MiB"; CA0 − C0 = 3.69 MB of 1 MiB-record buffers, as A7 (ii)
   predicted from the source before the run [observed: `CA0.H1.histo-B.txt`].
3. **Matched rows.** Unit — **B2g row 1** with A5's conditions: every exact A4 cell met in orig1 and orig2 (U0, U1, U4,
   U16, UA4, UA16), UP's maxSize = float formula inside [18,253,611, 21,474,836] and the other UP cells = model, spill
   file and "Created file" in every arm, R ≤ 2 × maxSize + 1 MiB everywhere, replay valid — and the **line-601 statement**:
   probe p601true 1/1/2 at U0, 0/0/0 elsewhere, p601reach as A4; ablate = orig1 [observed: `BSBUD` lines,
   `selfcheck.txt`]. The UA rows show the soft-cap overshoot (1.750 and 1.937 × maxSize, exactly as traced). Cluster —
   **B3g row 1** with A8's requirements: N as predicted in all runs; C5, C10, CS within R_model ± 1 MiB at H1 and H2
   (max deviation 93 KB); Δ(C10)/Δ(C5) 2.0003; C25 flat at 257 MiB (+0.17 MB) with no backup; backups equal to the model
   to the byte with "Created file" in C0, C5, C10, CS, CA0, CA; n1 = n2 everywhere; CR inside its band — plus **"CA Δ ≈ 2
   × N"** (1.985 × N; soft-cap overshoot confirmed at cluster level) and the **line-601 statement** at cluster (C0p 2 true
   lines, C5p 0 true and 70 reached = model) [observed: `selfcheck.txt`, files in §4.1].
4. **Excluded rows.** Unit: "R or in-memory records grow with D at U1–U16" (Refuted) — R stops at maxSize + ≤ 928 B with
   165–325 k records on disk; "R > 2 × maxSize + 1 MiB" (Refuted) — max 1.937 × maxSize; "U0 non-null dataOut or
   in-memory record" (Refuted) — `dout0Null` true, inmem 0; "UA R ≈ maxSize" — 1.75/1.94 ×; "replay differs" — no; A5
   rows (trace miss, orig2 ≠ orig1, UP derivation, UA partial, probe true outside U0, ablate ≠ orig1, instrument failure)
   — none apply. Cluster: "Δ ≈ D in C5/C10/CS" (Refuted) — Δ = 71.6 / 143.3 / 33.6 MB vs D 268 MB; "Δ ≈ 0 in all runs"
   — no; "CA Δ ≤ N" — 1.985 × N; "CA Δ > 2N + 1 MiB" — 133.2 MB < 135.3 MB; "CR not ≈ 77.5 MB" — 77.58 MB; "n1 ≠ n2" —
   no; A8 rows (tolerance miss, uniform overshoot > 5 MB, under-hold, backup off-model, CA partial, probe ≠, probe not
   loaded, missing reading) — none apply.
5. **Observed vs. inferred.** (a) Attribution of the cluster Δ to the cache's arrays: inferred from the baselines (C0,
   CA0) and the CR instrument control (77.58 vs 77.55 MB), not observed object by object; the unit tier observes the
   arrays exactly. (b) The memory/disk split on the cluster is inferred from the backup size, which equals the model to
   the byte. (c) The 7–170 KB excess over R_model is attributed to per-segment objects (inferred; inside tolerance, not
   load-bearing). The line-601 statement rests on direct counts (probe) and the ablation, both observed.
6. **Deviations and gaps.** A1/A6 use the prebuilt artifacts and distribution instead of the case's builds (same 3.4.2
   code); the probe and ablation are added instruments (A3), the measured runs use unpatched code. One key group per job
   (the cap is per key window, B1); multi-key accumulation not exercised. The shuffle path straddle noted in §1.1 rec. 10
   did not arise (uniform runs shuffled to disk).
7. **Core question.** Usage follows the constraint: the cache's real heap equals the budget to within 928 B (uniform
   records) at four `buffer.size` values and one `percent` value in the unit tier, and in a real reduce task the live
   byte arrays grow by 71.6 / 143.3 MB at percent 0.05 / 0.10 (N = 71.6 / 143.2 MB), by 33.6 MB at the 32 MiB override,
   and stop at the data size (257 MiB) when the budget exceeds it (parts 3, 4). The disallow path fired in every capped
   arm: the remainder went to `output/backup_0_0.out`, byte-exact to the model (parts 1, 3). So the key caps the
   BackupStore cache's heap — approximately: a closed block is charged only for its used bytes, so an adversarial
   value-size mix holds ≈ 2 × the budget (unit 1.75 / 1.94, cluster 1.985). Line 601 itself is degenerate: its true
   branch fires only at budget 0 (twice per key window: `mark()` and `resetBackupStore()`), and removing it changes
   nothing (part 3).

**Conclusion (one line):** Unit — B2g row 1 (+ UA overshoot as traced, line-601 statement) — **Confirmed** (caps;
approximate, < 2 × maxSize). Cluster — B3g row 1 + "CA Δ ≈ 2 × N" + line-601 statement — **Confirmed** (caps; ≈ 2 ×
overshoot confirmed in a real task).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`python3 -I harness/selfcheck.py run1` (md5 `8cefebf9`, written after the freeze and before any reading) re-parsed the
raw surefire output of all four builds, the reduce containers' `stderr`/`syslog`, the histogram, backup and output files:
**302 PASS, 0 FAIL** (`run1/selfcheck.txt`). Then the raw files were re-opened by hand:

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `orig1/…-output.txt` instr line; `javap-reserve.txt` of all builds (35 / 76 / 30 lines); `C5.containers/…/syslog.shuffle` "Shuffling to disk since 268435402 …" and `syslog` "finalMerge called with 0 in-memory"; `CA` "Merged 1 segments, 209714002 bytes to disk to satisfy reduce memory limit"; C5p `launch_container.sh` `-Xmx1536m -XX:+UseParallelGC` and `HADOOP_MAPRED_HOME=…/hadoop-probe`. |
| 2. Readings | yes | HOLD lines re-read for `maxMemory` (H1 1,431,830,528 in all runs; H2 1,543,503,872 only after a `jcmd` GC); `C25.H1.histo-top.txt` `[B` 269,997,880 B in 3,842 instances; `C5.H1.jstat.txt` OU 77,119.8 KB, consistent. |
| 3. Matched row | yes | Unit cells re-read against A4 (all exact); cluster N from `syslog` ("Created a new BackupStore with a memory of 71591528", "Created file: output/backup_0_0.out"); C0p `syslog` two `BackupStore.java:reserve(601)` … `L601PROBE true … requested=0` lines; C5p first and last `reached` lines (n=1 … n=70). |
| 4. Excluded rows | yes | Each refuting row fails on a reading named in §4.2 part 4. |
| 5. Observed vs. inferred | yes | (a) rests on two independent controls (CR within 0.04 %, C25 within 0.17 MB of 257 MiB) and the exact unit arrays; (b), (c) not load-bearing. |
| 6. Deviations and gaps | yes | No defect; the added CA0 baseline was decided from the source before the run (A7 (ii)), and the reading it guards against (CA − C0 = 2.04 × N) is reported. |
| 7. Core question | yes | Follows B1: retained heap tracks maxSize across the knob, the spill takes the rest, the overshoot stays below 2 × maxSize (+1 MiB) as claimed. |

### 5.2 Run 2?

**No** — 2026-11-25. Both tiers rest on direct observations (exact array sums in four builds, logged N, byte-exact
backup files, post-full-GC live `[B` totals with an instrument control, direct line-601 counts), every self-check part
holds, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps on both tiers).

**Claim tested (B1):** for a reducer that marks and replays a key's values, the heap held by the BackupStore memory
cache grows with the data only up to the budget maxSize (from `mapreduce.reduce.markreset.buffer.percent` × max heap, or
`mapreduce.reduce.markreset.buffer.size`) and is ≈ 0 at the default 0.0; everything beyond goes to a local backup file;
retained heap may exceed maxSize only by closed-block slack (≤ blocks × 118 B for uniform 100-byte records, < 2 ×
maxSize for any pattern). With the Estimate's statement on the entry line: line 601's true branch is taken only at
budget 0 and is behaviourally redundant.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 + line-601 statement (R = 1,048,576 / 4,194,536 / 16,778,144 / 20,243,862 B at maxSize 1 / 4 / 16 MiB / 20,242,760; default 0 B with all 335,544 records on disk; UA 1.750 / 1.937 × maxSize; every A4 cell exact in orig1, orig2, probe, ablate; line 601 true 2× at U0 only; ablation changes nothing) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — B3g row 1 + "CA Δ ≈ 2 × N" + line-601 statement (Δ − R_model = +36 / +93 / +8 KB at 0.05 / 0.10 / size 32 MiB; Δ(C10)/Δ(C5) 2.0003; C25 flat at 257 MiB with no spill; backups byte-exact; CA 1.985 × N; CR 77.58 MB; C0p 2 true / C5p 0 true, 70 reached) | caps | run 1 + self-check | 2026-11-25 |

**Positive control** (not required for a positive estimate): unit U0 (budget 0: everything to disk); cluster CR (retain: 77.58 MB vs 77.55 MB expected) and C25 (no cap reached: Δ = 257 MiB, no spill).

**Feedback filed:** `case-amended.md` — amendments A1–A8 (audit) and section D (D1, D2). Not written to the repository
(this run was told not to edit it); to file: copy `case-amended.md` over the case file, this file to
`hadoop/stage4-runtime-verification/jingsong/results/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous.md`,
`run1/` to `results/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous/run1/`, `harness/` to
`harness/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize--autonomous/`; update the `_INDEX.md` row (stage 4:
Confirmed — caps, unit + cluster, TP; sha256 of `case-amended.md` with section D), `queue.csv` order 42, `FLOWCHART.md`.

**Notable findings.**
- **Line 601 is dead weight, confirmed at runtime.** Its true branch fires only when the budget is 0 (the default),
  exactly twice per marked key window (`mark()`'s and `resetBackupStore()`'s `reinitialize()`, `requested=0`), and
  returns what `Math.min(0, 0)` would; with lines 601–603 removed every observable of seven arms is identical. The real
  gate for a positive budget is line 611 (order 43's line). Stage-3 note: an entry line like this tests the key, not the line.
- **Memory holder worth an OOM look (soft cap, same mechanism as order 41).** `createInMemorySegment` returns a closed
  block's unused tail to the budget (`BackupStore.java:506`) while the segment keeps the whole array: an alternating
  small / ≈ 1 MiB value mix holds ≈ 2 × the budget (cluster 133.2 MB at a 64 MiB budget). With `percent` p the cache can
  cost ≈ 2p of the reduce heap on top of the shuffle's 0.70; "percentage of memory" is not a hard bound.
- **Per-record reduce-side buffers outside the budget:** 1 MiB values add ≈ 3.7 MB of live byte arrays even at budget 0
  (CA0 − C0; `BytesWritable` 1.5× capacity, IFile reader's 2× value buffer) — small, but it scales with the largest value.
- **`maxMemory` is not constant under ParallelGC:** it rose from 1,431,830,528 to 1,543,503,872 after a full GC, so a
  `percent` budget depends on when the first `mark()` of the task happens (the store is created once per task).
- **Disk is uncapped:** at the default 0.0 the whole 268 MB key window went to `output/backup_0_0.out`
  (`LocalDirAllocator` size −1).

**Left on the node `pc91`:** `/mydata/jingsong-s4/mapreduce.reduce.markreset.buffer.percent-reserve-availableSize-run1/`
with `logs/` (unit, cluster, gzipped daemon logs, `driver.log`), `conf/` and `harness/` — 6.7 MB in all; `src/`,
`hadoop/`, `hadoop-probe/`, `probe-jar/`, `nn/`, `dn/`, `tmp/`, `nm-local/`, `nm-logs/`, `job/`, `pids/` deleted. No
process running (checked 16:23 MST); PID file `/mydata/s4/DRIVER-jingsong-h42.pid` removed; lock `/mydata/s4/NODE-LOCK`
released at 16:23:47 MST.
