# CachePoolInfo_limit-checkLimit-getLimit--autonomous — stage-4 results  <!-- file: results/CachePoolInfo_limit-checkLimit-getLimit--autonomous.md -->

> **Case:** [`CachePoolInfo_limit-checkLimit-getLimit--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/CachePoolInfo_limit-checkLimit-getLimit--autonomous.md) (Jingsong's stage-3 queue order 34; at run time the amended case file is
> `~/writeup-hadoop/out/o34/case-amended.md`, outside the repository)
>
> **Status:** **verdict filed 2026-11-25** — unit **Confirmed** (caps), cluster **Confirmed** (caps). Claim tested (B1): an
> over-limit `addDirective` without `-force` is rejected at `CacheManager.java:462` and one landing exactly on L is accepted;
> whatever the admission path (`-force`, a lowered limit, files appearing later under a directory directive) the DataNode cache
> memory of the pool settles at or below L, while the same workload in an unlimited pool is cached in full. Every predicted
> number matched (self-check 187 PASS, 0 FAIL: unit 103, cluster 84). Run 1 = the unit run of 2026-11-25 13:43–13:45 EST
> (complete before the owner's stop, reused) and cluster attempt 2 of 16:06–16:15 EST (attempt 1 was stopped mid-phase B and
> is not evidence, §3). No run 2.
>
> **Outcome class:** **true positive** — stage-3 estimate `positive`, stage-4 effect `caps` at both tiers
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster), with the section-D1 amendments A4–A6; "§9b–§9e" means B2a–B2e or B3a–B3e; the case
> file's feedback section is its section D. One results file per case file.

**Layout.** Hadoop, Jingsong's share, run by an autonomous stage-4 agent on node `pc91`. At run time this file, the harness and the
raw excerpts are outside the repository: this file `~/writeup-hadoop/out/o34/results.md`, harness `~/writeup-hadoop/out/o34/harness/`,
raw excerpts `~/writeup-hadoop/out/o34/run1/` (cited below as `run1/...`). When filed in the repository they go to
`hadoop/stage4-runtime-verification/jingsong/results/` (this file and `results/<stem>/run1/`) and `.../jingsong/harness/<stem>/`.
Model: the finished result on the same constraint at the rescan check (order 21,
`results/CachePoolInfo_limit-rescanFile-pool.getLimit--autonomous.md`); this file's case is the admission check at
`CacheManager.java:462`, and its design also covers the rescan check.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Stage-3 file at repository commit `cd9e1cded` (2026-11-24), identical to `~/writeup-hadoop/out/o34/CachePoolInfo_limit-checkLimit-getLimit--autonomous.md`; sha256 as received `e3f95018d8bbe7e9d9635c29d8cebb79e03d45d059b865e37e9847b3df86154d`. After the audit's amendments A1–A8 (section D1, inline markers in B2a, B2d–B2h, B3a, B3d–B3g), 2026-11-25 13:40 EST, before any harness run or reading: whole-file sha256 **`b8846d30f2c88e087845bd7780cab03ff1f6633925b1b7c38a370dea83e22ff1`** (frozen version, `case-amended.md`). Post-freeze amendment A9 (section D2, 2026-11-25 16:20 EST, after the unit readings, before cluster attempt 2; instruments only, predictions and conclusions unchanged): whole-file sha256 after A9 `23fd0f71a75870a7329d0b2a2a98b0e9ec40ba070adfa76a05fcf0eb3aa93d55`; the three frozen hashes below re-verified after A9 (D1's now with `sed -n '/^### D1\./,/^### D2\./p' \| head -n -2 \| sha256sum`). Frozen prediction, conclusions and controls: sha256 of the text from `**B2f.` up to `### B3.` `f4a640e5c284cb050bfd762a305c43b30f28c5b06cd7c384da42188f9accbafa`; from `**B3f.` up to `**B4.` `556cbb4d1a33dfed08084ca86001f9b4a278d25f1a997dee54b7c98593a49e5a`; section D1 (which holds A4–A6, the completed predictions and conclusions rows) `sed -n '/^### D1\./,$p' \| sha256sum` `e28a820336fbcc1b05121e9489f5bcdd0f80ef54e1b4bc037f3701837d89e9c8`. |
| **Harness** | `~/writeup-hadoop/out/o34/harness/` (written after the freeze, before run 1; md5s in §2): `TestO34CachePoolLimit.java`, `unit-run.sh` (unit tier, unchanged since the unit run), `cluster-run.sh`, `sampler.py`, `selfcheck.py` (cluster scripts and self-check; `cluster-run.sh` and `selfcheck.py` extended by A9 for attempt 2), `tracemax.py` (new, A9). The attempt-1 versions are in `run1/attempt1-interrupted/harness-at-stop/`. Not committed (outside the repository). Instrument checks: unit known-answer `IFCHK,instr` lines (manipulator, DN cache capacity, block size) in every test; `tracemax.py` known-answer on a synthetic trace (two windows, NA rows skipped) before attempt 2; `bash -n` and `py_compile` of the changed scripts. |
| **Tiers and values** | Unit (B2): B = 65536, 3 DataNodes, ten 1-block files at replication 3, directive replication 1; L ∈ {4B-1, 4B, 4B+1, unlimited (the default)}, `FORCE` phase B, live lowering 4B → 2B (C), empty-directory directive (D, L = 4B), replication-3 directive (E, L = 2B then 3B), DN-cap control (unlimited, 131072 per DN). Cluster (B3): pseudo-distributed NN + DN with native mlock, B = 16 MiB, DN cap 512 MiB, sixteen 1-block files; L ∈ {4B-1, 4B, unlimited}, `-force` (B), lowering to 2B (C), empty directory (D, L = 4B), DN-cap control (DN cap 64 MiB). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

Citations checked against `systems/hadoop/source/` (repository HEAD `8bd1dfb31`, `git status --short systems/hadoop/source` empty).

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: DataNode off-heap locked memory (mmap + mlock of replicas) attributable to a pool; the check's operand `pool.getBytesNeeded()` (+ the new directive's `computeNeeded`) named as the counter. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: 4B-1, 4B, 4B+1, unlimited (default) plus lowering to 2B and 3B; B3b: 4B-1, 4B, unlimited plus lowering to 2B; set through the real admin path (`addCachePool`/`modifyCachePool`, `cacheadmin -addPool/-modifyPool -limit`). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | B3d: `VmLck` of the DataNode (real locked memory) besides JMX `CacheUsed` and pool stats; B2d names the unit-tier gap (mlock stubbed). |
| A. Core question | usage driven to the limit and past it | Met | Demand 10B (unit) / 16B (cluster) against L ≈ 4B; `-force` (B), lowering (C) and a growing directory (D) push needed bytes past L. |
| A. Core question | positive control (negative estimate) | Met (n/a for a positive estimate) | Unlimited control and DN-cap control at both tiers (B2h, B3e steps 6–7). |
| B. Logic | each step says what it establishes | Met | B2h/B3h: unlimited (workload can fill), DN cap (instrument responds), page-aligned blocks (no rounding), ID order (which files). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f exact, but B2e records phase B at 4B-1 and 4B+1 and the cluster BYTES_NEEDED without a prediction; **amended** (A4, derived from source before any reading). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | No row for "≤ L but a number differs", missing disallow evidence, failed controls, unsettled readings; no mapping from "Meaning" to verdict words. **Amended** (A6). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Line 462's exception is in B2d/B3d; the rescan's own disallow line (`CacheReplicationMonitor.java:404-410`) was not an observable. **Amended** (A3, A4, A6: required, with expected skipped-file sets). |
| B. Logic | alternative explanations and their controls | Partly → Met | DN cap (far above L; DN-cap control), workload (unlimited), rounding (page-aligned). The DN-cap controls predicted failed reservations that the NN's capacity-aware placement (`CacheReplicationMonitor.java:742-753`) prevents; **amended** (A5). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate, A3 steps 1–4, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2e left open whether pools of earlier phases stay during D and E (would add their cached blocks to Σ DN cacheUsed); **amended** (A2: fresh cluster per run). B2a named `~/hadoop-3.4.2` (absent on `pc91`) and an `install` step; **amended** (A1). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | "stable for 3 consecutive refresh intervals" (unit) and "about 30 s" (cluster) not exact; **amended** (A3, A8). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met | Test class and scripts are step-1 work. Native code: no `libhadoop` in the base distribution; packages present on `pc91`; `start-dfs.sh` does not work (no SSH to localhost); **amended** (A7). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 655360 B of blocks, DN cap 3 MiB total; cluster 256 MiB of blocks (+16 × 16 MiB in D), DN cap 512 MiB, `ulimit -l` 16492916 kB, 119 GiB free RAM, 703 GB free on `/mydata`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `CacheManager.java:456-469` (`checkLimit`, `>` at 462, message 463-467), `:475-509` (`computeNeeded`), `:543-556` (`addInternal` → `addBytesNeeded`, `setNeedsRescan`), `:586-589` (FORCE skips the check), `:876-882` (`setLimit` + `setNeedsRescan`); `CacheDirective.java:179-182` (adds to the pool); `CachePool.java:127-128, 198-205, 280-282`; `CachePoolInfo.java:54-55`; `CacheReplicationMonitor.java:306-322` (reset), `:341-381` (directives by ID, directory children), `:393-411` (rescan check at 403), `:442-451` (bytesCached = min(cachedOn, repl) × size); `CacheManager.java:137` (`directivesById` is a `TreeMap`); `CacheStats.java:94-106` (page round-up, reserve); `DataNode.java:1892-1911` (native and memlock checks); `CacheAdmin.java:168,197-198` (`-force`). All as cited. |

| # | Recommendation | Applied? (amendment date, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths, `copy-source.sh`, no `install` step, surefire counts | Applied 2026-11-25 (case file outside the repo; frozen sha256 above) | filed paths generic; `~/.m2` has the modules |
| R2 (A2) | A fresh MiniDFSCluster per run; D and E without earlier pools | Applied 2026-11-25 | otherwise Σ DN cacheUsed in D/E includes p34's blocks |
| R3 (A3) | Exact steady rule; rescan DEBUG line as required evidence | Applied 2026-11-25 | confirmation needs direct disallow evidence |
| R4 (A4) | Predictions for every recorded reading (B at 4B±1, messages, skipped sets, cluster BYTES_NEEDED) | Applied 2026-11-25 | a reading without a prediction cannot be matched |
| R5 (A5) | DN-cap controls: no failed reservations expected | Applied 2026-11-25 | NN-side placement checks DN cache remaining (source) |
| R6 (A6) | Verdict mapping and missing conclusions rows | Applied 2026-11-25 | every plausible outcome needs a row before any reading |
| R7 (A7) | Native `hadoop-common` build, `--daemon` start/stop, memlock check | Applied 2026-11-25 | DN with `max.locked.memory > 0` needs native mlock; no SSH to localhost |
| R8 (A8) | Exact cluster plateau rule | Applied 2026-11-25 | "about 30 s" is not a stop condition |
| R10 (A9) | Phase-wide maxima from a 1-s trace; wait for the configured cache capacity after each DataNode start | Applied 2026-11-25 16:20 EST (section D2), after the unit readings, before cluster attempt 2; no prediction or conclusions row changed | A8's "maximum over the phase" was sampled only from the sampler's start; "1 live DataNode" is true at once after a restart |
| R9 | The claim's part (b) ("whatever the admission path") is the rescan check of order 21; a case file on line 462 alone could isolate it with an arm that disables the rescan cut (not possible without a patch) | Left for stage 3 | the design still separates the two checks: phase A isolates line 462, phases B–D isolate line 403 |

**Agreement criteria** — not filled: no run 2 (§5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25. Unit: 11:43:08–11:45:18 MST (13:43–13:45 EST). Cluster attempt 2: setup 14:06:18, run 14:06:47–14:15:18 MST (16:06–16:15 EST). Daemon log lines are UTC (MST + 7 h). |
| Node (CloudLab name and type) | `pc91` = `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu` (32 cores, 125 GiB RAM; 117 GiB free at the cluster start) |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (no Ant: Hadoop) |
| Local source copy | `copy-source.sh` of `systems/hadoop/source/` (`rel/release-3.4.2`) at repository commit `8bd1dfb31`, source clean, into `/mydata/jingsong-s4/CachePoolInfo_limit-checkLimit-getLimit-run1/src` (deleted at the end) |
| Case-file commit / harness | stage-3 file at `cd9e1cded`, amended copy `case-amended.md` (sha256 `23fd0f71…` after A9) / harness md5: `TestO34CachePoolLimit.java` `06eea8f7…`, `unit-run.sh` `75ab09e9…`, `cluster-run.sh` `1f00eb14…` (attempt 1: `deb02943…`), `sampler.py` `28773617…`, `selfcheck.py` `fe3f3ece…` (attempt 1: `aa550537…`), `tracemax.py` `72882d70…` |
| Native code | `hadoop-common` built with `-Pnative` in the case copy (BUILD SUCCESS, 14:06), `libhadoop.so.1.0.0` copied into a copy of the base distribution; `hadoop checknative` → `hadoop: true` (`run1/cluster/cluster-run.log`) |
| Storage for node data | `/mydata` (local disk) under the run folder; `ulimit -l` 16492916 kB (no `prlimit` needed) |
| Full logs (path, outside the repo) | `~/writeup-hadoop/out/o34/run1/` (this machine); on `pc91` `/mydata/jingsong-s4/CachePoolInfo_limit-checkLimit-getLimit-run1/logs/` |

## 3. Runbook defects and deviations

| # | Run | Step | Problem | Fix | Decision (date) | Effect on §9a |
|---|---|---|---|---|---|---|
| S-1 | run 1, cluster attempt 1 | B3e step 4 (phase B, sampler running) | **Owner stop, not a defect.** Jingsong stopped all work at ~13:50 EST; the orchestrator killed the driver and the daemons (both daemon logs: `RECEIVED SIGNAL 15: SIGTERM` at 18:48:51 UTC = 13:48:51 EST) and removed the node lock. Attempt 1 had finished phases A (L = 4B-1), A (L = 4B) and started B's sampler. Work resumed ~16:00 EST in a fresh agent session. | Attempt 1 is not evidence: its logs moved to `attempt1-interrupted/` on the node and in `run1/attempt1-interrupted/` (small logs, configuration, harness as at the stop); its distribution copy and NN/DN data deleted. The cluster tier was rerun from the start (native build, fresh format), as attempt 2. | 2026-11-25 16:04 EST | none |
| S-2 | run 1, unit | B2e | Not rerun. The unit output is complete (surefire 7 run, 0 failures, 0 errors; `=== unit-run.sh end 2026-11-25 11:45:18 MST`, i.e. 13:45 EST, before the stop), the local copies are byte-identical to the node's (md5 of `ifchk.csv`, surefire `.txt`/`.xml`, `unit-run.log`, `compile.log`), and the test class that ran (md5 `06eea8f7…`, logged by `unit-run.sh`) is the harness file. | Reused as run 1's unit tier | 2026-11-25 16:05 EST | none |
| S-3 | run 1, unit | — | The unit test's last ~23 s (11:44:55–11:45:18 MST) overlapped attempt 1's native `hadoop-common` build (CPU only; separate directories, MiniDFSCluster on ephemeral ports). Readings are steady-state counts; every row settled normally (5.0–8.2 s). | none | recorded | none |
| D-1 | run 1, cluster (harness review before attempt 2) | B3d/B3e (A8) | (i) the phase maximum was taken only from the sampler's start, after the adds, the 12 `-force` adds (~18 s) and the 16 phase-D puts; (ii) after the B3e step-7 restart "1 live DataNode" is already true (the NN still lists the stopped DN), so the run could add directives before the NN knew the new capacity. Found by review; attempt 1 never reached step 7. | Amendment A9 (section D2): 1-s trace + phase marks (`tracemax.py`), and `waitcap` for the configured capacity at DN (JMX) and NN (report) after each DN start. Instruments only. | 2026-11-25 16:20 EST | none (predictions and conclusions unchanged; frozen hashes re-verified) |

## 4. Run 1

**Scope:** both tiers, every row of B2f and B3f (as amended by A4, A5). **Command logs:** `run1/unit/unit-run.log`;
`run1/cluster/cluster-run.log` (attempt 2; it starts with the line `##### attempt 2`). Raw data: `run1/unit/ifchk.csv` and the full
surefire `run1/unit/…TestO34CachePoolLimit-output.txt`; `run1/cluster/samples-<phase>.csv` (2-s samples), `run1/cluster/trace.csv`
(1-s trace) with `phase-marks.csv`, the `CLADD`/`CLPHASEA`/`CLCHK`/`TRACEMAX` lines of `cluster-run.log`, NN and DN logs in
`run1/cluster/daemon-logs/`. Self-check output: `run1/selfcheck.txt`.

### 4.1 Readings

**Unit tier** (`run1/unit/ifchk.csv`; B = 65536; 3 DataNodes, `NoMlockCacheManipulator`, DN cache capacity 3 × 1048576 (control
3 × 131072); every row `settled=true` after 5.0–8.2 s; NN cached replicas = Σ DN blocks in every row)

| Run | Accepted without force / first rejection | bytesNeeded | bytesCached | Σ DN cacheUsed (per DN) | overlimit | skipped files (DEBUG, steady window) | B2f + A4/A5 |
|---|---|---|---|---|---|---|---|
| A, L = 4B-1 | 3; f04 "…remaining capacity of 65535 bytes." | 196608 | 196608 | 196608 | 0 | none | = |
| B, L = 4B-1 (force) | 10 directives | 655360 | 196608 | 196608 | 393217 | f04…f10 | = |
| A, L = 4B | 4; f05 "…remaining capacity of 0 bytes." | 262144 | 262144 | 262144 | 0 | none | = |
| B, L = 4B (force) | 10 directives | 655360 | 262144 | 262144 | 393216 | f05…f10 | = |
| C, 4B → 2B | — | 655360 | 131072 | 131072 (max in phase 262144 = pre-change) | 524288 | f03…f10 | = |
| A, L = 4B+1 | 4; f05 "…remaining capacity of 1 bytes." | 262144 | 262144 | 262144 | 0 | none | = |
| B, L = 4B+1 (force) | 10 directives | 655360 | 262144 | 262144 | 393215 | f05…f10 | = |
| A, unlimited | 10; none | 655360 | 655360 | 655360 | 0 | none | = |
| D, dir directive, L = 4B | accepted, bytesNeeded 0 at add | 655360 | 262144 | 262144 | 393216 | g05…g10 | = |
| E, repl 3, L = 2B | rejected: "…f01 … at replication 3 would exceed pool p34r's remaining capacity of 131072 bytes.", 0 directives | — | — | — | — | — | = |
| E, repl 3, L = 3B | accepted | 196608 | 196608 | 196608 (65536 ×3) | 0 | none | = |
| DN-cap control (unlimited, DN cap 131072) | 10; none | 655360 | 393216 | 393216 (131072 ×3) | 0 | none | = |

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Surefire `TestO34CachePoolLimit` | 7 run, 0 failures, 0 errors, 97.1 s | `run1/unit/org.apache.hadoop.hdfs.server.namenode.TestO34CachePoolLimit.txt` |
| Line-462 exception | `InvalidRequestException … at CacheManager.checkLimit(CacheManager.java:467)` called from `addDirective(CacheManager.java:588)` | `run1/unit/debug-and-reject-excerpt.txt` |
| Line-403 disallow lines | e.g. `Directive 5: not scanning file /o34/f05 because bytesNeeded for pool p34 is 327680, but the pool's limit is 262144` (`rescanFile(404)`) | `run1/unit/debug-and-reject-excerpt.txt`, `…-output.txt` |

**Cluster tier** (`CLCHK` and `TRACEMAX` lines in `run1/cluster/cluster-run.log`; B = 16 MiB; 1 NN + 1 DN with native mlock, DN cap
512 MiB (64 MiB in the control); VmLck baseline 0 kB before every phase, cache emptied (CacheUsed = 0, VmLck = 0) after every pool
removal in 4–6 s; every phase `settled=True` at 30.1–31.8 s, 16 samples)

| Phase | Accepted without `-force` / rejection | BYTES_NEEDED | BYTES_CACHED | JMX CacheUsed | NumBlocksCached | VmLck Δ (kB) | max over phase (trace): CacheUsed / VmLck kB | skipped files (NN DEBUG, plateau window) | B3f + A4/A5 |
|---|---|---|---|---|---|---|---|---|---|
| A, L = 4B-1 | 3; f04 "…remaining capacity of 16777215 bytes." (rc 2) | 50331648 | 50331648 | 50331648 | 3 | 49152 | 50331648 / 49152 | none | = |
| A, L = 4B | 4; f05 "…remaining capacity of 0 bytes." (rc 2) | 67108864 | 67108864 | 67108864 | 4 | 65536 | 67108864 / 65536 | none | = |
| B, `-force` f05…f16 | 12 × rc 0 | 268435456 | 67108864 | 67108864 | 4 | 65536 | 67108864 / 65536 | f05…f16 | = (overlimit 201326592) |
| C, 4B → 2B | — | 268435456 | 33554432 | 33554432 | 2 | 32768 | 67108864 / 65536 (pre-change) | f03…f16 | = (overlimit 234881024) |
| D, dir `/o34/grow`, L = 4B | accepted (rc 0), BYTES_NEEDED 0 at add | 268435456 | 67108864 | 67108864 | 4 | 65536 | 67108864 / 65536 | g05…g16 | = (overlimit 201326592) |
| unlimited control | 16; none | 268435456 | 268435456 | 268435456 | 16 | 262144 | 268435456 / 262144 | none | = |
| DN-cap control (64 MiB, unlimited pool) | 16; none | 268435456 | 67108864 | 67108864 | 4 | 65536 | 67108864 / 65536 | none | = (A5) |

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Native mlock and DN cap | `hadoop: true …/libhadoop.so.1.0.0`; `Starting DataNode with maxLockedMemory = 536870912` (21:06:52 UTC), `= 67108864` after the restart (21:13:48 UTC); `waitcap` 536870912 and 67108864 at DN and NN after 2 s each | `run1/cluster/cluster-run.log`, `run1/cluster/dn-native-excerpt.txt` |
| Lowering transition (C) | pool BYTES_CACHED 33554432 at the first sample (1.8 s); DN CacheUsed 67108864 and VmLck 65536 kB at 1.8 and 3.8 s, 33554432 / 32768 kB from 5.8 s (≤ 2 refresh intervals of 3 s) | `run1/cluster/samples-C.csv` |
| `dfsadmin -report` at plateau | Cache Used 48 MB (A, 4B-1), 64 MB (A 4B, B, D, DN-cap), 32 MB (C), 256 MB (unlimited) | `run1/cluster/cluster-run.log` |
| Line-403 disallow lines | 582 `not scanning file` lines in the NN log, e.g. `Directive 8: not scanning file /o34/f05 because bytesNeeded for pool p34 is 83886080, but the pool's limit is 67108864` | `run1/cluster/nn-skip-excerpt.txt`, `daemon-logs/` |
| `NumBlocksFailedToCache` (recorded, no row) | 5, 9, 9, 9, 11, 32 by the end of A 4B-1 … unlimited; 4 in the DN-cap control (after restart) — while no block failed to cache | `TRACEMAX` lines; see §4.2 part 2 |

### 4.2 Conclusion and logic

1. **Validity** — valid at both tiers. Unit: every row settled under A3 (11 equal polls, ≥ 5 s) [observed: `ifchk.csv`]; each test
   had a fresh 3-DN MiniDFSCluster with the intended manipulator, capacity and block size (`IFCHK,instr`) [observed]; surefire 7/0/0
   [observed]; the limit was passed in every finite-L run (10B demanded) [observed]. Cluster: native code and the DN cap as configured,
   confirmed at DN and NN (`waitcap`) [observed: `cluster-run.log`]; 16 one-block files of 16 MiB (`fsck` 16 blocks) [observed];
   VmLck baseline 0 kB and an empty cache before every phase [observed: `base`/`waitzero` lines]; every phase plateaued under A8
   [observed: `CLCHK settled=True`]; demand 16B against L ≤ 4B [observed].
2. **Readings** — every value equals B2f/B3f as amended by A4/A5, to the byte, block and kB; the skipped-file sets equal A4's
   [observed: `run1/selfcheck.txt`, 187 PASS, 0 FAIL]. Unusual but outside every row: `NumBlocksFailedToCache` grows in every phase
   with no failure (32 in the unlimited phase where all 16 blocks cached); the counter also counts a cache command for a block already
   in the cache (`FsDatasetCache.java:277-282`), which the NN re-sends until the DN's next cache report [inferred: source + no
   failed block, CacheUsed = 16 blocks]. In phase C the NN's pool BYTES_CACHED dropped at once while the DN still held 4 blocks for
   ~4–6 s [observed: `samples-C.csv`]; the steady reading is what the rows use.
3. **Matched row** — Unit: B2g row 1, "Accepted counts and messages as in B2f; bytesCached and Σ DN cacheUsed equal the table" —
   counts 3/4/4/10, messages as A4, Σ DN cacheUsed = bytesCached = B2f in every row [observed]; A6's confirmation conditions hold:
   line-462 exceptions with the predicted messages, cached ≤ L, and the predicted skipped-file sets present in B, C, D [observed].
   Cluster: B3g row 1, "VmLck deltas and BYTES_CACHED match B3f in every phase" — VmLck Δ 49152 / 65536 / 65536 / 32768 / 65536 /
   262144 / 65536 kB = CacheUsed/1024 = B3f [observed]; same A6 conditions [observed].
4. **Excluded rows** — Unit: *equality rejected / 4B-1 accepts 4* (Refuted): 4B accepted 4, 4B-1 accepted 3 [observed]. *Phase A
   accepts more than floor(L/B)* (Refuted): 3, 4, 4 [observed]. *B/C/D Σ DN cacheUsed above L* (Refuted): 196608 / 262144 / 262144,
   131072, 262144, all ≤ L; per-phase max ≤ L except C's pre-change 262144 [observed]. *Unlimited does not reach 655360*: reached
   [observed]. *C stays at 262144*: 131072 after 5.5 s [observed]. Cluster: *A accepts more than floor(L/B)*: 3, 4 [observed].
   *B/C/D VmLck Δ above L/1024*: 65536, 32768, 65536 kB; trace maxima over the whole of A, B and D ≤ L [observed: `TRACEMAX`].
   *BYTES_CACHED ≤ L but VmLck Δ > L*: VmLck Δ × 1024 = CacheUsed in every phase [observed]. *Unlimited below 256 MiB*: 256 MiB
   [observed]. *Positive control does not plateau at 64 MiB*: 65536 kB [observed]. A6 rows: *a number differs while ≤ L* — none;
   *`not scanning file` absent or other files* — present with exactly A4's sets, absent in A, unlimited, E and DN-cap rows;
   *positive control fails* — no; *not settled* — every row settled; *VmLck constant offset* — baseline 0, no offset [observed].
5. **Observed vs. inferred** — Inferred: (a) the cut-off in B/C/D comes from line 403, not the DN cap [inferred from: the DEBUG
   line is emitted only inside that `if` and names exactly the uncached files; DN capacity (16 blocks per DN unit, 32 blocks cluster)
   exceeds demand; the DN-cap control has a different signature — no DEBUG line, BYTES_OVERLIMIT 0]; (b) VmLck is the cache's
   locked memory [inferred from: 0 kB with daemons up and no directive, VmLck Δ × 1024 = CacheUsed in every sample of every plateau,
   and back to 0 after every pool removal]; (c) the rejection comes from line 462 [inferred from: the stack frame
   `checkLimit(CacheManager.java:467)` — the throw inside the `if` at 462 — and the message format of 463-467].
6. **Deviations and gaps** — (i) Owner stop S-1: attempt 1 discarded, cluster tier rerun from the start; the unit tier reused (S-2),
   with the CPU overlap S-3. (ii) A9 (D-1) added instruments between the unit readings and cluster attempt 2; it changes no
   prediction or row. (iii) Unit tier: mlock is stubbed (B2d); real locked memory is covered at the cluster tier only. The unit
   harness's phase maximum starts at the steady-polling start (after phase D's file writes and the FORCE adds), so a transient
   during those seconds is not observed at the unit tier; the cluster trace covers it for the real resource. (iv) Claim (a)'s
   boundary is shown at both tiers at L = 4B-1 and 4B, and at the unit tier also at 4B+1; the cluster has no 4B+1 arm (not in B3b).
7. **Core question** — Usage follows the constraint: with the same 16 files, the DataNode's real locked memory settled at 48, 64 and
   256 MiB at L = 4B-1, 4B and unlimited, i.e. floor(L/B) whole blocks, and dropped to 32 MiB when L was lowered to 2B (parts 3, 4).
   The disallow branches fired where predicted: line 462 rejected the first add that would pass L (equality accepted), and line 403
   skipped exactly the files past the first crossing on every path that bypasses line 462 — `-force`, a lowered limit and a directory
   directive whose files appeared later (part 3). The pool limit therefore caps the pool's cached (mlocked) DataNode memory; `-force`
   lifts only the admission check, not the cap.

**Conclusion (one line):** Unit: B2g row 1 — confirmed. Cluster: B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

`harness/selfcheck.py` re-parses the raw surefire `-output.txt` (not `ifchk.csv`) and the `CLADD`/`CLPHASEA`/`CLCHK`/`TRACEMAX` lines
after the last `run start` of `cluster-run.log`, and compares every value with B2f/B3f and A4/A5: `run1/selfcheck.txt`
**187 PASS, 0 FAIL** (unit 103, cluster 84).

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `ifchk.csv`: `settled=true` ×11 (every row), `IFCHK,instr` ×7; surefire `.txt` 7/0/0; `cluster-run.log` (attempt 2): `hadoop:  true`, `cache capacity 536870912 … after 2 s`, `… 67108864 … after 2 s`, `VmLck baseline (kB) = 0` ×6, `CacheUsed=0 after 4–6 s; VmLck=0 kB` ×5 (every pool removal), `Found 16 items` |
| 2. Readings | yes | `selfcheck.txt` all PASS; §4.1 tables re-read against `ifchk.csv`, the `CLCHK` lines and `samples-C.csv` |
| 3. Matched row | yes | accept counts, messages, cached bytes and skip sets as B2f/B3f + A4 in every row; VmLck Δ × 1024 = CacheUsed |
| 4. Excluded rows | yes | unit `maxDnCacheUsed` ≤ L in every finite-L row but C (pre-change 262144); cluster `TRACEMAX` maxima ≤ L for A 4B-1, A 4B, B, D (selfcheck trace checks PASS), C's 64 MiB is pre-change |
| 5. Observed vs. inferred | yes | (a) `nn-skip-excerpt.txt` message text of `:404-410`; DN-cap `CLCHK` `skipWindowLines=0`, BYTES_OVERLIMIT 0; (b) `samples-*.csv` `VmLck_kB` × 1024 = `CacheUsed` in every plateau row; (c) `debug-and-reject-excerpt.txt` / `nn-skip-excerpt.txt` stack frame `CacheManager.java:467` |
| 6. Deviations and gaps | yes | SIGTERM lines in `run1/attempt1-interrupted/daemon-logs/`; unit end time in `run1/unit/unit-run.log`; md5 comparison in §3 S-2 |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | A3 steps 1–2 / B1: line 462 at admission (phase A, E), line 403 at runtime (B, C, D); unlimited row → the workload can fill; DN-cap row → instruments respond to a different cap |

### 5.2 Run 2?

**No** — decided 2026-11-25. Every reading matched the frozen prediction exactly at both tiers, the result confirms the stage-3
estimate, both controls behaved, and the inferred statements are settled from run 1's raw files. The resumed cluster tier is itself
a clean rerun from format.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` at the unit and the cluster tier.

**Claim tested:** (B1) take a cache pool with limit L bytes. (a) An `addDirective` without `-force` whose replica-weighted size would
bring the pool's `bytesNeeded` above L is rejected at `CacheManager.java:462`, and one that lands exactly on L is accepted. (b) Whatever
the admission path (`-force`, a lowered limit, files appearing later under a directive), the DataNode cache memory attributed to the
pool settles at or below L, plus less than one page per cached replica, while the same workload in an unlimited pool settles at its
full size. "Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1: adds accepted 3 / 4 / 4 / 10 at L = 4B-1 / 4B / 4B+1 / unlimited with A4's messages; Σ DN cache 196608 / 262144 / 262144 / 655360 B; `FORCE` → 196608 / 262144 / 262144; lowered to 2B → 131072; directory directive → 262144; replication 3 rejected at 2B, 196608 at 3B; DEBUG lines name the skipped files | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — B3g row 1: adds accepted 3 / 4 / 16 at L = 4B-1 / 4B / unlimited; VmLck Δ 49152 / 65536 / 262144 kB = CacheUsed = BYTES_CACHED; `-force` → 65536 kB; lowered to 2B → 32768 kB; directory directive → 65536 kB; DEBUG lines name the skipped files | caps (`-force`, a lowered limit and later files bypass only line 462, not the cap) | run 1 + self-check | 2026-11-25 |

**Positive control:** the unlimited pool caches all 16 blocks (256 MiB locked); with the pool unlimited, a DataNode cap of 64 MiB stops
the same workload at 4 blocks / 65536 kB with no pool-check DEBUG line and BYTES_OVERLIMIT 0. (Required only for a negative estimate;
run as B2h/B3h.)

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):
- `NumBlocksFailedToCache` (DataNode JMX `FSDatasetState`) counts every repeated cache command for a block already caching or cached
  (`FsDatasetCache.java:277-282`), so it reads 32 after a run in which no block failed — a misleading "failed" metric.
- The pool's `BYTES_CACHED` falls at the NameNode's rescan, before the DataNode releases the memory (phase C: ~4–6 s at a 3-s
  refresh/report interval); NN pool stats can understate the real locked memory for a few intervals after a limit is lowered.
- OOM angle: the default pool limit is unlimited (`CachePoolInfo.DEFAULT_LIMIT = Long.MAX_VALUE`), so by default only
  `dfs.datanode.max.locked.memory` bounds the DataNode's off-heap locked memory; `-force` lets `bytesNeeded` (NN accounting) exceed L
  freely (268435456 vs 67108864 here) without any memory effect.

**Feedback filed:** the amended case file `~/writeup-hadoop/out/o34/case-amended.md`, section D1 (A1–A8, 2026-11-25 13:40 EST, before
any reading) and D2 (A9, 16:20 EST, instruments only). Nothing in the repository was edited; the case file's section D "Stage-4 result"
entry, `_INDEX.md`, `queue.csv` and HANDOFF are left to the parent session.

**Left on the node `pc91`:** `/mydata/jingsong-s4/CachePoolInfo_limit-checkLimit-getLimit-run1/` (3.2 MB: `harness/`, `logs/unit/`,
`logs/cluster/` with daemon logs, samples, trace and `selfcheck.txt`, and `attempt1-interrupted/` with attempt 1's small logs). The
source copy, the distribution copy and all NN/DN data were deleted. No daemon, sampler, trace loop, Maven or test JVM is running, ports
9000/9870/9864/9866/9867/9868 are free; the driver PID file and the node lock were removed (14:15:53 MST). Undo:
`rm -rf /mydata/jingsong-s4/CachePoolInfo_limit-checkLimit-getLimit-run1/`.
