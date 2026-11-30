# dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous — stage-4 results  <!-- file: results/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous.md -->

> **Case:** [`dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous.md) (queue order 37)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-11-25
>
> **Outcome class:** weak true positive — estimate `positive`; unit Confirmed (`caps`), cluster Not confirmed (no matching row: the frozen heap measure misses its band in one arm); open call in §8
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Written outside the repository (`~/writeup-hadoop/out/o37/`); paths below are relative to that folder. The amended case file is `case-amended.md`; the harness is `harness/`; run evidence is `run1/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` (repo HEAD `4619e4a1c`), filed sha256 `0d613aab1570ac5606c9a30bce8b2bc5e1ff2fc2ee23e97a1b3197355e1950a9`. After the audit's amendments (2026-11-25, before any reading): `case-amended.md` sha256 `202983bcaae2c358…`; section hashes (sha256 of the text from the section heading to the next heading, amendments included; `harness/freeze-hashes.sh`, `run1/freeze-hashes.txt`, frozen 16:23:55 EST = 14:23:59 MST, before any reading): **B2f `c300b742a9982cb5…`, B2g `4cb288d523962ba8…`, B3f `7b610a6c5872948f…`, B3g `38daaa7b073c7831…`**. Two runbook-defect fixes (§3) were added later, outside these sections; after each the four section hashes were re-computed and are unchanged (`run1/freeze-hashes.txt`: whole file `6adb5fe5…` after defect 1, `1ddad76e…` after defect 2). With section D filled, `case-amended.md` sha256 is `59c25011499f2a03…` (section hashes unchanged, re-checked). For `_INDEX.md` §4: the hash of the file as committed after section D is filled. |
| **Harness** | `harness/` (outside the repo; not committed — the task forbids repo edits): `TestMaxObjectsCap.java`, `unit-run.sh`, `cluster-arm.sh`, `cluster-driver.sh`, `collect.sh` (raw excerpts), `freeze-hashes.sh` (from order 32), `amend.py` (wrote the audit amendments), `selfcheck.py`. Destination if adopted: `hadoop/stage4-runtime-verification/jingsong/harness/<stem>/`. |
| **Tiers and values** | Unit: M ∈ {0, 1000, 5000}, sub-tests 1–4 (M = 0: 1 and 2 only), plus stock `TestFileLimit#testFileLimit`. Cluster: workload 1 at M ∈ {0, 100000, 200000} (300 directories × 1000 empty files), workload 3 (mkdir -p overshoot) in the 100000 arm, workload 4 (restart with M = 100000) in the 200000 arm, workload 2 (15,000 one-byte files) at M ∈ {0, 20000}; five independent one-node clusters run side by side. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A2/B1: NameNode heap held by inodes and blocks; the knob is a count (`inodes + blocks`) with a byte size per object that the cluster tier derives (slope `s`). |
| A | knob varied, ≥ 3 values incl. default | Met | B2b {0, 1000, 5000}; B3b {0, 100000, 200000} and {0, 20000}; 0 is the default (unlimited). |
| A | real resource measured, not only the counter | Met (unit: Partly) | B3d: class histogram (`INodeFile`, `INodeDirectory`, `[B`, `BlockInfoContiguous`) and post-GC heap (`jstat`). Unit B2d reads the operand `T` only; its heap reading is named secondary and noisy (shared JVM) — gap named in the file. |
| A | usage driven to the limit and past it | Partly → Met after amendment | Unit B2c stopped at the first refusal (one attempt past the limit): amended to make all 2M / M attempts. Cluster workload 1 as filed would not have driven creates past the limit: after the cap the per-directory `mkdir` fails and `hdfs dfs -touchz` then refuses on the client ("No such file or directory", `TouchCommands.java:80-85`) without a create RPC. Amended: directories first. |
| B | each step says what it establishes | Met | B2c/B3c workloads 1–4 and B2h/B3h controls state what each shows. |
| B | prediction stated in numbers or a clear relation | Partly → Met after amendment | B2f exact. B3f exact for counts but "≈ s × M", "plateau", "flat" had no tolerance: amended (B3f) with ±15 % of `s·(T_end−1)`, plateau `≤ max(2 MiB, 10 % G)`, control `G(0) ≥ 5 MiB`; counts re-derived for the directories-first workload. |
| B | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g: confirm; check not enforced (refuting); never reached / knob not applied; control stops early; overshoot absent; reload refused; counter capped but heap rising (B3g row 2); control flat. |
| B | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling: `T_final = M` for two capped values with the M = 0 control running on; disallow: the "Exceeded the configured number of objects M" message, produced only at `FSNamesystem.java:5397-5398`, counted per refused call. |
| B | alternative explanations and their controls | Partly → Met after amendment | B3h names quota / max-directory-items (message text), carried-over namespace (fresh format), GC noise (full GC before reading). Not named: the NameNode retry cache, which keeps one entry per create RPC (accepted or refused) for 10 min and would add heap over the refused remainder. Amended (B3a): retry cache off in every arm. |
| C | a human can follow it from the intro and B1 | Met | Estimate row and B1. |
| C | an AI can run B2–B3 without re-deriving the code path | Partly → Met after amendment | `mvn … install` into the shared `~/.m2`; `rsync ~/hadoop-3.4.2`; `start-dfs.sh` (no SSH to localhost on the nodes); 1024 B block size below the 1 MiB `min-block-size` default; safe mode after the sub-test-4 restart. Amended (B2a, B2c, B2e, B3a, B3e). |
| C | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after amendment | Heap sample points relative to the cap, the post-GC heap formula and the refusal count made exact (B3d amendment). |
| D | harness and environment prerequisites exist or are listed | Met | Test class and scripts are step-1 work; JDK 8, Maven, built distribution on `pc72` (environment.md). |
| D | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 300,302 objects ≫ 200,000; 30,001 ≫ 20,000; ≈ 100 B per inode → ≈ 30 MB in a 1 GB heap; disk < 1 GB per arm on `/mydata` (706 GB free). |
| D | load-bearing citations spot-checked against the pinned source | Met | Checked in `systems/hadoop/source` (clean, repo `4619e4a1c`): `FSNamesystem.java:614, 964-965, 5172-5174, 5394-5399, 5403-5413`; `FSDirectory.java:1582-1588`; `FSDirMkdirOp.java:49, 67-70, 125-148`; `FSDirWriteFileOp.java:392, 606`; `FSDirSymlinkOp.java:73` (the four callers, `grep checkFsObjectLimit`); `DFSConfigKeys.java:222-224`; `FSNamesystemMBean.java:52, 83, 185`; `MiniDFSCluster.java:1474-1476, 2318-2343`; `TestFileLimit.java:66-80, 199`; `hdfs-default.xml:475-476`. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | B2a/B2e: `copy-source.sh`; `mvn -o test` in the module, no `install` | Applied, B2a and B2e amendments 2026-11-25 (before run 1) | Environment; `~/.m2` is shared. |
| 2 | B2c: `min-block-size=1024`; explicit replication 1; all attempts made, refusals counted; safe-mode wait after the restart | Applied, B2c amendment | Without the first, sub-test 2 cannot run; the third drives the knob past the limit. |
| 3 | B3a: `hdfs --daemon`; one distribution copy, folder and port set per arm; the five arms side by side; retry cache off; no checkpoint | Applied, B3a amendment | No SSH to localhost; 3 h wall-clock cap; retry cache is an uncontrolled heap consumer on the refused path. |
| 4 | B3c: workload 1 creates the 300 directories first | Applied, B3c amendment, with B3f numbers re-derived (99,698 / 199,698 files; 200,302 / 100,302 refusals) | As filed, refused creates after the cap would never reach the NameNode (`TouchCommands.java:80-85`). |
| 5 | B3d/B3f/B3g: post-GC heap `U = OU + EU + S0U + S1U` after `jcmd GC.run`; sample points; tolerances | Applied, B3d, B3f, B3g amendments | Makes "≈", "plateau" and "measurable" decidable. |
| 6 | Add a symlink and a truncate arm (copy-on-truncate adds a block with no check, A3 item 4) | Left for stage 3 | Not needed for the core question; would test a further bypass. |
| 7 | Read heap per object from the histogram rather than `jstat` (EU after the forced GC carries a few MB of post-GC allocation) | Left for stage 3 (noticed only in the readings; not applied) | See §4.2 part 2. |

**Agreement criteria** — not applicable unless run 2 is chosen.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25, 14:19–15:05 MST on the node (16:19–17:05 EST session clock; daemon and surefire log lines in UTC, 21:19–22:05) |
| Node | `pc72` (`node2.jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held 14:19:09–15:04:50 MST |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, tests, daemons and clients |
| Build tool | Maven 3.6.3, offline (`-o`) against the `~/.m2` 3.4.2 artifacts (nothing installed); distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24), one copy per cluster arm |
| Local source copy | `copy-source.sh` → `<run>/src` from `systems/hadoop/source` at repo `4619e4a1c` (tag `rel/release-3.4.2`; `git status` clean); only `TestMaxObjectsCap.java` added (`run1/unit/unit-run.log`) |
| Case-file commit / harness commit | `cd9e1cded` / not committed (outside the repo) |
| Storage | Unit: `MiniDFSCluster` with `SimulatedFSDataset` under `<run>/minidfs-<M>/<sub-test>`. Cluster: per arm `<run>/cluster/<arm>/{nn,dn,tmp,logs,pids,out}` on local `/mydata`; NameNode `-Xms1g -Xmx1g -XX:+UseParallelGC` (confirmed from the process arguments in each `arm.log`), DataNode `-Xmx512m`, clients `-Xmx256m`, retry cache off (`hdfs-site.xml` copies in `run1/cluster/<arm>/`; NameNode log "Retry cache on namenode is disabled", `nn-log-excerpt.txt`) |
| Full logs | `run1/` here; node copy `/mydata/jingsong-s4/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects-run1/logs/` and `cluster/<arm>/{out,logs}` (§9) |

`<run>` = `/mydata/jingsong-s4/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects-run1`. Arms: `w1m0`, `w1m100k`, `w1m200k` (workload 1 at M = 0 / 100000 / 200000; workload 3 in `w1m100k`, workload 4 in `w1m200k`), `w2m0`, `w2m20k` (workload 2).

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file change |
|---|---|---|---|---|---|---|
| 1 | unit attempt 1 | B2c sub-test 2, M = 0 | After ≈ 650 files every file took 0.41 s: the client's `completeFile` found the block not yet reported and slept its 400 ms initial retry delay (`DFSOutputStream.java:986-989`); 10,000 files ≈ 70 min, beyond surefire's 900 s fork timeout (`run1/unit-attempt1/completions-per-second.txt`: 652 files in the first minute, then 2–3 per second). | Test `Configuration`: `dfs.client.block.write.locateFollowingBlock.initial.delay.ms=10`, `…retries=10`; `-Dsurefire.fork.timeout=3600`. Client timing only. | Stopped attempt 1 at 14:28 MST (≈ 950 files of sub-test 2, M = 0; no other sub-test had run); unit tier restarted from its beginning (compile, M = 1000, 5000, 0, stock). Attempt-1 readings not used. 2026-11-25 | Dated amendment under B2c ("runbook defect 1"); B2f/B2g hashes unchanged (`run1/freeze-hashes.txt`) |
| 2 | cluster attempt 1, workload 2 | B3c workload 2 | Same client delay: `hdfs dfs -put` of 15,000 one-byte files ran at ≈ 2 files/s (570 files in 4 min, `run1/cluster/attempt1-w2/w2-attempt1-at-kill.txt`), ≈ 2 h per arm. | `hdfs dfs -Ddfs.client.block.write.locateFollowingBlock.initial.delay.ms=10 -D…retries=10 -put …`. | Both workload-2 arms stopped at 14:37 MST, their folders reset and re-formatted; restarted 14:38. The workload-1 arms (separate clusters, commands untouched by the fix) continued. 2026-11-25 | Dated amendment under B3c ("runbook defect 2"); B3f/B3g hashes unchanged |

Not runbook defects: `selfcheck.py` first failed to parse the JMX label `dirs` and counted the per-JVM `NativeCodeLoader` warning as an "other" `touchz` error; both fixed before its recorded output (`run1/selfcheck.txt`).

## 4. Run 1

**Scope:** unit (B2e steps 1–4: M ∈ {0, 1000, 5000}, all four sub-tests, stock `TestFileLimit`) and cluster (B3e steps 1–7, all five arms). **Command log:** `run1/unit/unit-run.log`; `run1/cluster/<arm>/arm.log`; `run1/cluster/cluster-driver.out`.

### 4.1 Readings

**Unit tier** (surefire: `Tests run: 4, Failures: 0, Errors: 0` for each M, stock `TestFileLimit#testFileLimit` 1/0/0, `run1/unit/surefire-summary.txt`; `RESULT`/`DEEP`/`RESTARTED` lines in `run1/unit/results-<M>.txt`; one `CSV` line per operation in `run1/unit/csv-<M>.csv`)

| Sub-test | M = 0 | M = 1000 (prediction) | M = 5000 (prediction) |
|---|---|---|---|
| setup | `getMaxObjects()` = 0 | 1000 | 5000 |
| 1 inodes only | 10,000 / 10,000 created, 0 refused, T = 10,002 | 998 created (998), 1,002 refused (1,002), T = 1,000 (1,000); first refusal at i = 998: "Exceeded the configured number of objects 1000 in the filesystem." | 4,998 (4,998), 5,002 refused (5,002), T = 5,000 (5,000) |
| 2 inodes + blocks | 10,000 / 10,000, T = 20,002 (10,002 inodes + 10,000 blocks) | 499 files (499), 501 refused (501), T = 1,000, blocks 499 | 2,499 (2,499), 2,501 refused, T = 5,000, blocks 2,499 |
| max T over sub-tests 1–2 (CSV) | — | 1,000 | 5,000 |
| T after a refused op | unchanged in every case (0 violations over 50,002 CSV lines, `run1/selfcheck.txt`) | | |
| 3 mkdir -p overshoot | skipped | T 999 → **1,050** (+50 over M), next create refused (T 999 → 1,050, refused) | T 4,999 → **5,050**, next create refused |
| 4 reload | skipped | restart with T = 1,000, `getMaxObjects()` = 500, next create refused "… 500 …", T stays 1,000 | T = 5,000 at restart, max 2,500, create refused, T 5,000 |
| other IOException | none | none | none |

Secondary (no row): `HEAP` lines (whole-JVM used after `System.gc()`) fell from start to end in every sub-test (e.g. M = 0 sub-test 1: 85.96 → 75.05 MB), i.e. shared-JVM noise far above the namespace's few MB; not used.

**Cluster tier** — heap samples (`run1/cluster/<arm>/heap.csv`; `U` = OU + EU + S0U + S1U after `jcmd GC.run`, the frozen measure; OU and the histogram's live Total are secondary), counts (`jmx.csv`, `counts.txt`, `*.err.summary`), NameNode logs (`nn-log-excerpt.txt`, `w1m100k/nn-log-exceeded-total.txt`):

| Arm | Sample | T = Files + Blocks | `INodeFile` | `U` MiB (frozen) | OU MiB | hist Total MiB | EU MiB |
|---|---|---|---|---|---|---|---|
| M = 0 | base a / b / c | 1 | 0 | 27.99 / 28.00 / 30.31 | 27.21 / 27.23 / 27.49 | 29.90 / 27.24 / 28.42 | 0.78 / 0.77 / 2.82 |
| M = 0 | dir 50 / 100 / 150 / 200 / 250 / 300 | 50,302 … 300,302 | 50,000 … **300,000** | 32.75 / 37.67 / 42.49 / 46.39 / 51.17 / **60.56** | 32.66 / 37.66 / 42.48 / 46.39 / 51.16 / 55.96 | 32.66 … 55.96 | 0.09 / 0.01 / 0 / 0 / 0 / **4.60** |
| M = 100000 | base a / b / c | 1 | 0 | **30.04 / 31.83 / 32.12** | 27.21 / 27.24 / 27.51 | 29.89 / 27.25 / 28.43 | **2.83 / 4.60 / 4.61** |
| M = 100000 | dir 50 / **100** / 150 / 200 / 250 / 300 | 50,302 / **100,000** ×5 | 50,000 / **99,698** ×5 | 32.69 / 37.63 / 37.67 / 36.81 / 36.81 / 36.82 | same as U ± 0.01 | 32.66 / 37.63 / 37.68 / 36.80 / 36.82 / 36.83 | ≤ 0.03 |
| M = 100000 | after workload 3 | 100,050 | 99,697 | 38.53 | 36.86 | 37.01 | 1.67 |
| M = 200000 | base a / b / c | 1 | 0 | 27.23 / 31.76 / 27.83 | 27.23 / 27.25 / 27.52 | 29.91 / 27.26 / 28.44 | 0 / 4.51 / 0.31 |
| M = 200000 | dir 50 / 100 / 150 / **200** / 250 / 300 | … / **200,000** ×3 | … / **199,698** ×3 | 32.72 / 39.27 / 42.49 / 46.35 / 46.39 / 46.39 | 32.65 / 37.67 / 42.49 / 46.35 / 46.39 / 46.39 | 32.66 / 37.67 / 42.49 / 46.36 / 46.39 / 46.39 | 0.06 / 1.61 / 0 / 0 / 0 / 0 |
| M = 200000 → 100000 | after restart (workload 4) | 200,000, `MaxObjects` 100000 | 199,698 | 43.66 | 42.12 | 47.25 | 1.54 |

| Derived (`run1/selfcheck.txt`) | `U` (frozen) | OU (secondary) | hist Total (secondary) |
|---|---|---|---|
| slope `s` (M = 0, 9 points) | 103.0 B / object | 99.8 B | 95.5 B |
| `G(0)` (control growth) | 31.79 MiB (≥ 5 MiB) | 28.65 MiB | 27.44 MiB |
| M = 100000: `G` vs `s·(T_end−1)` | 5.50 vs 9.82 MiB → **0.559** (band 0.85–1.15) | 9.50 vs 9.51 → 0.999 | 8.30 vs 9.11 → 0.911 |
| M = 100000: `U_end − U_atcap` | −0.80 MiB (bound ±2 MiB) | −0.81 | −0.80 |
| M = 200000: `G` vs `s·(T_end−1)` | 17.45 vs 19.65 MiB → **0.888** | 19.05 vs 19.03 → 1.001 | 17.85 vs 18.22 → 0.979 |
| M = 200000: `U_end − U_atcap` | +0.03 MiB (bound ±2 MiB) | +0.04 | +0.03 |

| Count / disallow reading | M = 0 | M = 100000 | M = 200000 |
|---|---|---|---|
| JMX after the cap (every 10 directories) | Files 300,302, Blocks 0 at the end | T = 100,000 in all 26 readings from dir 100 on | T = 200,000 in all 14 readings from dir 200 on |
| `touchz` refused with "Exceeded the configured number of objects M in the filesystem." | 0 | **200,302** (prediction 200,302); 0 other errors | **100,302** (100,302); 0 other |
| NameNode log: refused `ClientProtocol.create`, stack at `FSNamesystem.checkFsObjectLimit(FSNamesystem.java:5397)` ← `FSDirWriteFileOp.startFile(…:392)` | 0 | 200,303 (= 200,302 + `/after`; log and rotated `.log.1`) | 100,303 (= 100,302 + `/x`) |

| Other workloads | Reading | Prediction |
|---|---|---|
| 3 (M = 100000): rm one file / `mkdir -p` 51 levels / `touchz /after` | T 99,999 / **100,050** (all 50 levels listed by `ls -d`) / refused "Exceeded … 100000", T 100,050 | 99,999 / 100,050 / refused |
| 4 (M = 200000 namespace, restarted with 100000) | NameNode started (safe mode off), loaded the image + one edits segment, **T = 200,000 with `MaxObjects` = 100000**, `INodeFile` 199,698; `touchz /x` refused "… 100000 …" | starts above M, `/x` refused |
| 2, M = 0 (`put` 15,000 one-byte files) | Files 15,002, Blocks 15,000, 0 errors | 15,002 / 15,000 |
| 2, M = 20000 | Files 10,001, Blocks 9,999, T = 20,000; 5,001 `put` lines "Exceeded the configured number of objects 20000" (5,001 in the NameNode log); `hdfs dfs -count /b` = 9,999 files | T = 20,000, Blocks 9,999 or 10,000, 5,000 ± 1 errors |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers reached the limit and went past it: unit sub-tests made M (+2) refused attempts beyond the cap [observed: `run1/unit/results-<M>.txt`]; cluster capped arms refused 200,302 and 100,302 creates after the cap [observed: `w1m100k/touchz-100000.err.summary`, `w1m200k/touchz-200000.err.summary`]. The knob was live: `getMaxObjects()` = M in every unit setup, JMX `MaxObjects` = M at every cluster reading, 100000 after the workload-4 restart [observed]. Hold-fixed settings: NameNode heap 1 GB ParallelGC, retry cache off, fresh format per arm [observed: `arm.log`, `hdfs-site.xml`, `nn-log-excerpt.txt`]; no checkpoint during workloads (period 86400 s) [observed: `hdfs-site.xml`]. Valid.
2. **Readings.** (a) The frozen heap measure `U` includes EU read after the forced full GC; EU was up to 4.61 MiB (object allocation between `jcmd GC.run` and `jstat`: JMX servlet, attach), against 0.3 MiB for OU across the same baselines [observed: `heap.csv` base rows]. In the M = 100000 arm all three baselines carry 2.8–4.6 MiB of EU, so `U_base` = 31.33 MiB against OU 27.32 MiB, and `G(100000)` under `U` is 5.50 MiB, 0.559 of `s·(T_end−1)`; OU and the histogram's live Total give 0.999 and 0.911 [observed: `selfcheck.txt`]. (b) In the M = 100000 arm the heap fell by 0.86 MiB between dir 150 and dir 200 over the refused remainder (`[B` instances 105,316 → 105,135) [observed: `heap.csv`] — a release, not growth. (c) After the workload-4 restart the NameNode held the same 199,698 `INodeFile`s in 4.27 MiB less OU, with `[B` instances 205,153 → 9,841 [observed: `w1m200k/heap.csv`]; inferred: the load-time name cache (`FSDirectory.java:308, 416, 1624`, `dfs.namenode.name.cache.threshold` = 10) shares the repeated names `f0000`…`f0999` (see §8 findings).
3. **Matched rows.** *Unit:* B2g row 1 "`T_final = M` for M = 1000 and 5000, while M = 0 completes all attempts" — T_final 1,000 / 5,000 in sub-tests 1 and 2, M = 0 completed 10,000 + 10,000 [observed: `results-*.txt`]; with the overshoot and reload readings as predicted (rows 5 and 6 excluded). Direct disallow evidence: each refusal carried the "Exceeded the configured number of objects M" message (only `FSNamesystem.java:5397-5398`), and refused operations left T unchanged [observed: `csv-*.csv`, `selfcheck.txt`]. *Cluster:* **no row matches.** B3g row 1 needs, as amended, exact counts (met: T = M after the cap, `INodeFile` 99,698 / 199,698, 200,302 / 100,302 refusals) **and** `G(M)` within ±15 % of `s·(T_end−1)` **and** a plateau. M = 200000 meets all three (0.888; +0.03 MiB); M = 100000 meets the counts and the plateau (−0.80 MiB) but not the growth band (0.559) [observed: `selfcheck.txt`, the one FAIL line].
4. **Excluded rows.** Unit: row 2 "creates succeed past T = M other than through sub-test 3" (refuting) — excluded: max T over sub-tests 1–2 is exactly M, 0 refused ops changed T. Row 3 "T_final equal for 1000 and 5000, or M never reached" — excluded. Row 4 "M = 0 also stops early" — excluded (0 refused). Row 5 "sub-test 3 does not overshoot" — excluded (+50). Row 6 "sub-test 4 NameNode refuses to start" — excluded (restarted, T = M > M/2). Cluster: row 2 "count stops at M but post-GC `OU` keeps rising over the refused remainder" (refuting for memory) — excluded in both capped arms: `U_end − U_atcap` −0.80 and +0.03 MiB, within ±2 MiB. Row 3 "count exceeds M on single-level operations" (refuting) — excluded: T = M at every reading after the cap; only workload 3's multi-level mkdir went above (row 6, expected). Row 4 "control shows no measurable growth" — excluded (31.79 MiB). Row 5 "count never reaches M" — excluded. Rows 6 and 7 (overshoot by 50; restart with count above M) — both observed, expected readings.
5. **Observed vs. inferred.** (i) The refusals come from `checkFsObjectLimit` [observed for the cluster: the server-side stack trace `FSNamesystem.checkFsObjectLimit(FSNamesystem.java:5397)` in the NameNode log; for the unit tier inferred from the message text, which only that method produces]. (ii) The heap growth in the control is the namespace [inferred: `s` ≈ 100 B per object matches the histogram, `INodeFile` 72 B × 300,000 = 21.6 MB plus one 24 B name `[B` per file]. (iii) The EU part of `U` is not retained heap [inferred: it appears after the forced full GC, is absent from the histogram's live Total taken just before, and varies 0–4.6 MiB between baselines 30 s apart with nothing running].
6. **Deviations and gaps.** Amendments (§1) before any reading; two runbook defects (§3) with restarts. Unit runs in the order 1000, 5000, 0. The cluster arms started at 14:32:20, after the unit M = 1000 run (14:31–14:32) had matched every prediction, while unit M = 5000 and 0 were still running (separate JVMs; no shared state). The five arms ran side by side (amendment). The node copy of `cluster-arm.sh` was replaced at 14:38 (defect-2 fix) while the workload-1 arms ran: bash had already parsed their `case … esac` block, so every workload command ran as first written, but after `esac` bash read the new file at the old byte offset and ran a fragment of its teardown branch (`du`, then the removal of `nn`, `dn`, `tmp` and the distribution copy) and stopped with a syntax error (exit 2) [observed: `w1m*/arm.log` tails]; this happened after the last reading and `stopall`, so no reading was lost, but the workload-1 name directories were not kept. Each client JVM wrote one `NativeCodeLoader` warning to the error files (300 per workload-1 arm); these are excluded from the "other errors" count.
7. **Core question.** The object count followed the knob exactly at both tiers (1,000 / 5,000; 100,000 / 200,000; 20,000), every create past it was refused with the cap's message, and refused creates left the count unchanged (parts 1, 3, 4). The NameNode's retained heap followed the count — about 100 B per namespace object, growing by 28.7 MiB (OU) in the uncapped control and stopping where the count stopped, flat over 200,302 and 100,302 refused creates (parts 3, 4). Under the frozen measure `U` the M = 100000 arm's growth is 0.56 of the slope prediction because of post-GC eden allocation in its three baselines (part 2a), so the cluster tier does not match its frozen row 1, although every other condition of that row holds and the M = 200000 arm meets it fully. The cap is approximate: a multi-level `mkdir -p` overshoots it (+50 at both tiers) and a restart with a lower limit loads the whole namespace (both observed).

**Conclusion (one line):** Unit — B2g row 1 "T_final = M for M = 1000 and 5000, while M = 0 completes all attempts" — **confirmed** (with the predicted overshoot and reload bypass). Cluster — **not confirmed (no matching row)**: counts, disallow and plateau as B3g row 1, but the M = 100000 growth under the frozen `U` is outside its ±15 % band (0.559).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`harness/selfcheck.py run1` re-derives every B2f / B3f comparison from the copied raw files (`run1/selfcheck.txt`: 40 checks, 1 FAIL — "cluster M=100000 G within 15% of s*(T_end-1) :: G/pred = 0.559").

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `run1/unit/results-*.txt` SETUP lines (`getMaxObjects`); `run1/cluster/*/jmx.csv` (`MaxObjects` on every line); `arm.log` NameNode arguments; `hdfs-site.xml` copies; `nn-log-excerpt.txt` "Retry cache on namenode is disabled". |
| 2. Readings | yes | `heap.csv` base rows of all three workload-1 arms re-read: EU 0–4.61 MiB, OU spread ≤ 0.30 MiB; `w1m100k` dir150 → dir200 −0.86 MiB; `w1m200k` w4 row `byteArr=9841`. |
| 3. Matched row | yes (unit) / none (cluster) | Unit: every `RESULT` line equals B2f (`selfcheck.txt` unit lines all OK). Cluster: the FAIL line; re-computed by hand from `w1m100k/heap.csv`: U base mean (30.04 + 31.83 + 32.12)/3 = 31.33 MiB, end 36.82, G = 5.49 MiB; `s` = 103.0 B × 99,999 = 9.82 MiB; 0.559. Not changed to OU after the reading (frozen definition). |
| 4. Excluded rows | yes | Refuting rows of both tables re-checked against `csv-*.csv` (max T, T after refusals) and `jmx.csv` (T after the cap), `heap.csv` (remainder deltas). |
| 5. Observed vs. inferred | yes | NameNode stack trace re-read in `w1m100k/nn-log-exceeded-total.txt` (`checkFsObjectLimit(FSNamesystem.java:5397)` ← `startFile(FSDirWriteFileOp.java:392)`); histogram rows `INodeFile` 72 B each (`hist/hist-dir300-top45.txt`). |
| 6. Deviations and gaps | yes | Freeze 14:23:59 MST before the first test run (unit compile 14:25, attempt 1 run 14:26; `run1/freeze-hashes.txt`, `run1/unit-attempt1/unit-run.log`); re-freezes after each defect show unchanged section hashes; the stray-teardown lines in `w1m0/arm.log`, `w1m100k/arm.log`, `w1m200k/arm.log` come after "no daemon of arm … left". |
| 7. Core question | yes | The answer separates what is observed (count follows the knob, refusals, plateau, OU growth stops) from the frozen verdict (no matching row at cluster tier). |

### 5.2 Run 2?

**No** — 2026-11-25. The cluster tier's mismatch is an instrument property recorded in the raw files (EU in `U`), not a disagreement a by-hand repeat of the same runbook would settle: a run 2 with the same frozen `U` would carry the same eden noise. A re-run with a corrected heap measure (OU or the histogram's live Total) would need a dated amendment of the instrument and a cluster-tier restart; that is left to Jingsong (open call, §8).

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **weak true positive** — unit Confirmed (`caps`), cluster Not confirmed (no matching row), so the class comes from the unit tier alone (rule of 2026-10-29).

**Claim tested (B1):** With `dfs.namenode.max.objects = M > 0`, the NameNode refuses to create namespace objects once `FilesTotal + BlocksTotal` reaches `M`, so the count, and with it the NameNode's retained (post-full-GC) heap held by inodes and blocks, stops growing at `M` (plus the multi-level `mkdir -p` overshoot), while the same workload with `M = 0` keeps growing both.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1 "`T_final = M` for M = 1000 and 5000, while M = 0 completes all attempts" (1,000 / 5,000; 10,000 + 10,000), with the expected overshoot (+50) and reload readings | caps (approximate: multi-level `mkdir -p` overshoot and load-path bypass recorded) | run 1 + self-check | 2026-11-25 |
| Cluster | Not confirmed (no matching row) — B3g row 1's counts (T = M exactly, `INodeFile` 99,698 / 199,698, 200,302 / 100,302 refusals with server-side `checkFsObjectLimit` stacks) and plateau (−0.80 / +0.03 MiB) hold, and M = 200000 meets the growth band (0.888); M = 100000's growth under the frozen `U` is 0.559 of `s·(T_end−1)` (band 0.85–1.15) because its baselines carry 2.8–4.6 MiB of post-GC eden | undetermined (frozen measure); OU and histogram readings, which no row uses, show the heap following the cap | run 1 + self-check | 2026-11-25 |

**Open call for Jingsong.** Read with OU (the observable B3g row 1 names in its filed text) or the histogram's live Total, both arms meet the growth band (OU 0.999 / 1.001; histogram 0.911 / 0.979) and the plateau, and the cluster tier would be **Confirmed — caps**, the class **true positive**. The frozen amendment defined the heap as `U` = OU + EU + S0U + S1U, and under that definition one arm misses; filed strictly as above. Recommendation 7 (§1) is the stage-3 fix.

**Findings beyond the verdict.**
1. **Overshoot, observed:** one `mkdirs` with D missing components passes one check and adds D inodes (+50 over M at both tiers); with `MAX_PATH_DEPTH` 1000 a single call can add up to ≈ 1000 objects past the cap, and each freed slot lets one more such call through.
2. **Load-path bypass, observed:** a NameNode restarted with a limit below its namespace (200,000 objects, limit 100,000; unit 1,000 / 500 and 5,000 / 2,500) loads everything and only refuses new objects; a standby or a restored image is never re-checked.
3. **Memory holder worth an OOM look:** the cap is a count, not bytes. Here each object cost ≈ 100 B (`INodeFile` 72 B + a 24 B name `[B` for a 5-character name, `BlockInfoContiguous` 64 B per block in workload 2); names up to `max-component-length` (255 B), ACLs, xattrs and snapshots make the per-object cost, and so the heap at a given M, several times larger. After a restart the same namespace took 4.27 MiB less (the load-time name cache shared the 1,000 repeated names: `[B` instances 205,153 → 9,841), so heap per object depends on how the namespace was loaded.
4. **Disk side effect of refusals:** the IPC server logs every refused `create` at INFO with a full stack trace (≈ 1.9 KB each): 200,303 refusals wrote 268 MB + 112 MB of NameNode log in about 5 minutes (`w1m100k/nn-log-exceeded-total.txt`, log rotated). A client looping on a full namespace fills the log directory up to the log4j rolling limit (`hadoop.log.maxfilesize` 256 MB × `maxbackupindex` 20 ≈ 5 GB, `log4j.properties:34-35`).
5. Test-utility artifact (unit, no effect on readings): with `SimulatedFSDataset`, every block write logs a `NullPointerException` at `BlockReceiver.releaseAnyRemainingReservedSpace(BlockReceiver.java:315)` (the simulated replica has no `getReplicaInfo()`); 10,000 in the M = 0 run.

**Feedback filed:** section D of `case-amended.md` (with the dated amendments to B2a, B2c (two), B2d, B2e, B2f, B3a, B3c (two), B3d, B3e, B3f, B3g). Not committed: this session writes outside the repo only.

## 9. What stays on the node

`pc72:/mydata/jingsong-s4/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects-run1/` (54 MB): `harness/` (`TestMaxObjectsCap.java`, `unit-run.sh`, `cluster-arm.sh` as fixed for defect 2, `cluster-driver.sh`, `collect.sh`; `freeze-hashes.sh`, `amend.py` and `selfcheck.py` ran here), `logs/unit/` (unit logs, CSV, results, surefire outputs gzipped), `logs/unit-attempt1/`, `logs/excerpts/`, `logs/cluster-*.out`, `cluster/<arm>/{conf,logs,out,pids}` for the five arms (daemon logs gzipped; `out/` holds `arm.log`, `jmx.csv`, `heap.csv`, the full class histograms and `jstat` files, error files), `attempt1-w2m0/`, `attempt1-w2m20k/` (logs of the stopped workload-2 attempt). Deleted: the source copy, MiniDFS directories, every arm's `nn`, `dn`, `tmp`, distribution copy and the workload-2 input files. No process of this run remains (checked with `ps -u jason92 … | awk`, and no listener on the arms' ports); the driver PID file `/mydata/s4/DRIVER-jingsong-h37.pid` was removed after its three drivers had exited; node lock released 15:04:50 MST.

