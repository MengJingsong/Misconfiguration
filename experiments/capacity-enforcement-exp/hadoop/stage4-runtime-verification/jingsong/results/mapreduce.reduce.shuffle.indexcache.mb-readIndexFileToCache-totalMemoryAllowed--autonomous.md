# mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous — stage-4 results  <!-- file: results/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous.md -->

> **Case:** [`mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous.md) (Jingsong's queue, order 44; `IndexCache.java:132`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — 2026-11-25, node `pc72`
>
> **Outcome class:** **true positive** — estimate `positive`, effect `caps` on both tiers (exact entry-count cap; the cap counts only the index payload, so real heap per entry is ≈ 24P + ~345 B)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Written outside the repository (stage-4 worker for Jingsong). Paths below are relative to `~/writeup-hadoop/out/o44/`:
`run1/` holds the small logs copied off the node, `harness/` the instruments, `case-amended.md` the case file with the
dated amendments A1–A9 and section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository HEAD `4619e4a1c`; the case file was last changed in `cd9e1cded`; as filed, sha256 `20fb7ee731ff62458e01f45c878eefbfc2cb035298f17d85883855ed333a05d6` (= `_INDEX.md` §4). **Frozen version (after amendments A1–A9, 2026-11-25 17:52 EST = 15:52 MST, before any reading): `case-amended.md`, sha256 `c20f674bdff0cd9ef38335ed7a6a17b8f4dd8be6930f7b774d595f8d8b602a62`.** Section D added after the run (feedback only): `3112cde9f6459da0e8bb9f5365ce03be980f5549d3093b3057c2fc79d6283a66` — the version for `_INDEX.md`. The frozen-table hashes below are unchanged after D (re-checked). |
| **Frozen tables** | sha256 of `sed -n '/^\*\*B2f\./,/^\*\*B2h\./p' case-amended.md` (unit predictions B2f + A5, conclusions B2g + A5 cont.; 71 lines): **`90c8d624ac726e335192785644f56aad06763fdba93f8e97830d714c05c77cbe`**. Of `sed -n '/^\*\*B3f\./,/^\*\*B3h\./p'` (cluster predictions B3f, conclusions B3g, A9; 63 lines): **`b6b728e30a3f873ab82ea5780a2543382d2d0772418b01366fbc8f0afae71ef0`**. No row is changed after this point. |
| **Harness** | `harness/`: `TestIndexCacheCap.java` (B2, md5 `657b0581`), `unit-run.sh` (`0313ec33`), `cluster-run.sh` (B3 with A6–A9, `58c22a64`), `driver.sh` (sequencing, `3f4c73fc`), `make_amended.py` (writes `case-amended.md` from the filed case file, `51450094`). `selfcheck.py` (`8384419c`, written after the freeze; parses the raw files against the frozen rows). Not committed (outside the repository). Instrument checks before run 1: listed in §2. |
| **Tiers and values** | Unit: Part 1 L = 1 / 2 / 4 / unset (10) MiB, P = 400, N = 400; Part 2 L = 1 / 4, P = 1, N = 60,000; Part 3 L = 0 / 4096 / 2048; two reps. Cluster: NM `mapreduce.reduce.shuffle.indexcache.mb` = 1 / 2 / 4 / unset (10), per-job `-D…=1` with the NM at 4 (PJ), a second job without restart (SJ); SleepJob `-m 400 -r 400 -mt 1 -rt 1`. |
| **Audit bottom line** | **Ready after amendments** (A1–A9, 2026-11-25) |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: NodeManager heap held by the shuffle `IndexCache` (accounted `24 × P` B per entry, `IndexCache.java:191-195`). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met (after A3, A7) | B2b 1/2/4 MiB (+ unset 10 added by A3); B3b 1/2/4, unset made required (A7). |
| A. Core question | real resource measured, not only the counter | Partly | Unit: live class-histogram counts of `IndexInformation`/`SpillRecord` and Part 2 `heapDelta` after full GC (real heap). Cluster: live `jmap -histo:live` instance counts (real objects, not the counter); bytes only as `[B`/Total deltas (informative, A8). Gap: the cluster's per-entry bytes are inferred from counts × the unit tier's layout, not measured per object. |
| A. Core question | usage driven to the limit and past it | Met | 3,840,000 B offered vs 1 / 2 MiB caps (unit and cluster); Part 2 1,440,000 B vs 1 MiB. |
| B. Logic | each step says what it establishes | Met | B2h, B3h (controls), A5/A9 rows. |
| B. Logic | prediction stated in numbers or a clear relation | Met (after A5, A9) | Exact counts, `used`, `evictCalls`, MISS counts; secondary band [324, 424] B (A5). |
| B. Logic | every plausible outcome has a conclusions row | Met (after A5, A9) | Added: counter drift, hidden references, reps differ, below/above cap counts, no re-read seen, sample over bound, invalid job. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met (after A4, A8) | Unit: `evictCalls`/`firstEvictCall` (each call that ran `freeIndexInformation`); cluster: O-MISS re-reads > 400 at L1/L2 vs = 400 at L4/L10u (A8). The filed design had no direct disallow observable on the cluster. |
| B. Logic | alternative explanations and their controls | Met | L4/L10u no-eviction controls (same workload), `checkTotalMemoryUsed`, histogram vs `cache.size()`, per-job `-D` (NM scope), SJ accumulation, two unit reps. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B2g + B3f/B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met (after A1, A2, A4, A6–A8) | `~/hadoop-3.4.2` and `start-dfs.sh` do not exist / work on the node; `reduce` must be 0 for P = 1 (A2); JDK 8 has no `GC.heap_info` (A8). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met (after A4, A7, A8) | Run order and labels, the SJ timing (after PJ), the sampling bound (80 workers on 40 cores). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | `pc72` (`node2.jason92-326665`): distribution `/mydata/jingsong-s4/hadoop-base/.../hadoop-3.4.2/bin/hadoop` present; JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 3.4.2; 706 GB free on `/mydata`; 123 GB RAM available; 40 cores; no Java process of the user (checked 15:46 MST). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: < 30 MB heap in a 2 GiB JVM, KB of files. Cluster: 800 containers of 256 MB, up to ~60 concurrent within 16 GB (A6), tiny map output, a few minutes per job, 6 jobs; NM heap 1 GiB ≫ 4.2 MB of cache. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (`git status` clean): `IndexCache.java:33-34, 37-41` (fields), `:45-47` (`getInt(…, 10) * 1024 * 1024`, log line), `:65-68` (miss → load), `:82-87` (reduce bound, A2), `:102-103, 116` (placeholder, MISS debug line), `:119, 125-130, 132-134` (load, publish, queue, the check), `:178-186` (FIFO `queue.remove()`; empty queue throws `NoSuchElementException`), `:191-195` (`size() × 24`); `SpillRecord.java:63-91, 99-101` (`ByteBuffer.allocate(size)`, `asLongBuffer`); `MapTask.java:87` (24); `MRJobConfig.java:590`; `ShuffleHandler.java:335-343` (2 × cores workers), `:358-400` (`new IndexCache(new JobConf(conf))`), `:421` (once in `serviceStart`), `:322-331` (`stopApplication` does not touch the cache); `ShuffleChannelHandler.java:339-360`; `MapredTestDriver.java:92`; `SleepJob.java:250-275` (options; each map emits `redcount × numReduces` records). Every A5/A9 count recomputed by hand: 1,048,576 / 9,600 → 109; 2,097,152 / 9,600 → 218; 1,048,576 / 24 → 43,690; 4,194,304 / 9,600 → 436; `2048 × 2^20` = 2^31 → `Integer.MIN_VALUE`, `4096 × 2^20` = 2^32 → 0. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths, `copy-source.sh`, no `-am install`, `-Dmaven-surefire-plugin.argLine`, two reps | A1 (2026-11-25) | `~/hadoop-3.4.2` does not exist; the shared `~/.m2` is not installed into; surefire ignores `-DargLine`. |
| 2 | Part 2 `reduce = 0` | A2 | `IndexCache.java:82-87` throws for `reduce >= P`; the design left it open. |
| 3 | Default value (unset, 10 MiB) in Part 1 and as a required cluster run | A3, A7 | Group A: ≥ 3 values incl. the default. |
| 4 | Exact instrument fields incl. a disallow counter (`evictCalls`) and FIFO check | A4 | Direct evidence that the disallow branch ran. |
| 5 | Exact B2f table; B2f/B2g band disagreement (24 + 300–400 vs 330–380) resolved to [324, 424]; missing rows; verdict composition | A5 | Every outcome needs a row; the two texts disagreed before any reading. |
| 6 | Cluster on the node: distribution copy, `--daemon`, fixed NM port, 16 GB / 40 vcores, pmem check off, AM `-Xmx800m`, IndexCache DEBUG | A6 | No SSH to localhost; restarts keep one NodeId; the AM's default `-Xmx1024m` equals its container. |
| 7 | Run order with labels; SJ right after PJ | A7 | B3e step 4 did not say which job SJ follows. |
| 8 | JDK 8 heap reading; O-MISS re-read counter; NM pid; counters | A8 | `GC.heap_info` is JDK 9+; the cluster design had no direct disallow evidence. |
| 9 | B3f/B3g exact with MISS predictions, sample bound 80 for 40 cores, rows for shortfall/excess/no re-read/invalid job | A9 | "≈" and "≤ 2 × cores" must be decidable on this node. |
| 10 | Measure per-entry bytes in the NM (heap dump + object walk) | Left for stage 3 | Counts plus the unit layout settle the claim; a dump parser is not on the node. |
| 11 | Name the per-entry overhead in the doc/upstream (cap counts payload only) | Left for stage 3 (finding if Part 2 confirms) | Not a runbook issue. |

**Agreement criteria** — not applicable unless §5.2 chooses run 2.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25 (node clock MST; session clock EST = MST + 2 h; daemon and surefire log lines UTC = MST + 7 h). Lock taken 15:46:40 MST. Freeze 15:52 MST (17:52 EST). Instrument check (`unit-run.sh --compile-only`, BUILD SUCCESS) 15:54:09–15:54:24 MST. Unit 15:54:28–15:55:24 MST. Cluster 15:55:24–16:32:26 MST (jobs 15:55:51–16:32:11). Lock released 16:33:05 MST. |
| Node | **`pc72`** (`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (surefire JVM, daemons, tasks; `run1/unit/rep*/…-output.txt` `IXCAP,instr`, `run1/cluster/cluster-run.log`) |
| Build tool | Maven 3.6.3; `mvn -B test` in `hadoop-mapreduce-client-core` against `~/.m2` 3.4.2 (A1); nothing installed |
| Local source copy | `copy-source.sh` from `systems/hadoop/source` (`git status` empty) at repository HEAD `4619e4a1c` → `$R/src` (`rel/release-3.4.2`); deleted after the run |
| Distribution (cluster) | `cp -a` of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24); deleted after the run |
| Case-file commit / harness | `cd9e1cded` (+ A1–A9 in `case-amended.md`) / `harness/` outside the repo (md5 in §1; `selfcheck.py` written after the freeze, md5 in §5) |
| JVMs | Unit `-Xmx2048m -XX:+UseParallelGC` (PS Scavenge / PS MarkSweep, confirmed inside). NM `YARN_NODEMANAGER_HEAPSIZE=1024`; 80 netty workers (2 × 40 cores, default) |
| Storage | `/mydata` (local, 706 GB free); nothing on `/proj` |
| Full logs | `run1/` here (8.7 MB; NM DEBUG logs and MISS extracts gzipped). On the node only `$R/{logs,conf,harness}` (8.9 MB) remain |

`$R` = `/mydata/jingsong-s4/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed-run1`.

## 3. Runbook defects

None. Every step ran as amended (A1–A9) on the first attempt.

## 4. Run 1

**Scope:** both tiers, every value in §1. **Command logs:** `run1/driver.log`; unit `run1/unit/unit-run.log`,
`run1/unit/rep{1,2}/mvn-test.log`; cluster `run1/cluster/cluster-run.log`. Raw readings: unit
`run1/unit/rep{1,2}/org.apache.hadoop.mapred.TestIndexCacheCap-output.txt` (`IXCAP` lines and the
`IndexCache created with max memory` log lines); cluster `run1/cluster/<run>.histo-{before,after}.txt.gz` (full
`jmap -histo:live` of the NM), `<run>.samples.txt`, `<run>.client.log`, `<run>.miss-lines.txt.gz`, NM logs
`run1/daemons/nm-<run>.log.gz` (SJ shares `nm-PJ.log.gz`). `run1/cluster/clchk.csv` is the driver's summary, not evidence on
its own; `selfcheck.py` re-parses the raw files.

### 4.1 Readings

**Unit tier** (rep 1; rep 2 identical in every Part 1 and Part 3 line and every Part 2 count; `diff` empty)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Instrument | JDK 1.8.0_514, args `[-Xmx2048m, -XX:+UseParallelGC, -Dixcap.data=…]`, GCs `PS Scavenge/PS MarkSweep`; index file P = 400: 9,608 B, P = 1: 32 B | `IXCAP,instr`, `IXCAP,file` |
| Part 1 L = 1 | allowed 1,048,576; entries = queue = histIndexInfo = histSpillRecord = **109**; used = maxUsed 1,046,400; overAfterCall 0; consistent true; **evictCalls 291, firstEvictCall 109**; FIFO true; badRecords 0 | `IXCAP,part1,L=1` |
| Part 1 L = 2 | allowed 2,097,152; **218**; used = maxUsed 2,092,800; **evictCalls 182, first 218**; all checks as above | `IXCAP,part1,L=2` |
| Part 1 L = 4 (control) | allowed 4,194,304; **400**; used 3,840,000; evictCalls 0 | `IXCAP,part1,L=4` |
| Part 1 unset (default) | allowed **10,485,760**; **400**; used 3,840,000; evictCalls 0 | `IXCAP,part1,L=10u` |
| Part 2 L = 1, P = 1 | **43,690** entries (all four counts); used = maxUsed 1,048,560; consistent; heapDelta 19,498,424 B → **446.3 B/entry** (rep 2: 18,082,696 → **413.9**); histogram class sum 439.9 (rep 2: 415.4) B/entry | `IXCAP,part2,L=1` |
| Part 2 L = 4, P = 1 | **60,000** entries; used 1,440,000; heapDelta 24,044,768 → **400.7 B/entry** (rep 2: 24,934,016 → **415.6**); class sum 396.7 (398.1) | `IXCAP,part2,L=4` |
| Part 2 layout (L = 4, rep 1, per entry from `d[class]`) | `IndexInformation` 16, `SpillRecord` 24, `HeapByteBuffer` 48, `ByteBufferAsLongBufferB` 56, `[B` 40 (`byte[24]`), CHM node 32, LBQ node 24, CHM table 8.7; `String` 24 and `[C` 110 per instance on average, with 66,238 String/`char[]` instances for 60,000 keys (L = 1: 55,300 for 43,690) | `IXCAP,part2` `d[…]` fields |
| Part 3 L = 0 | allowed 0; entries 0 after each of 3 calls; records correct | `IXCAP,part3,L=0` |
| Part 3 L = 4096 | allowed **0** (int wrap); same as L = 0 | `IXCAP,part3,L=4096` |
| Part 3 L = 2048 | allowed **−2,147,483,648**; each call `EXC,java.util.NoSuchElementException` (entries 0, used 0 after) | `IXCAP,part3,L=2048` |
| Log line | `IndexCache created with max memory = ` 1048576 / 2097152 / 4194304 / 10485760 / 1048576 / 4194304 / 0 / 0 / −2147483648 | `rep*/created-lines.txt` |
| Surefire | 3 run, 0 failures, 0 errors (both reps) | `rep*/org.apache.hadoop.mapred.TestIndexCacheCap.txt` |

**Cluster tier** (apps `application_1795647336251_000{1..6}`; SleepJob `-m 400 -r 400 -mt 1 -rt 1`, 340–370 s each)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| 1 MiB | L1 | NM `max memory`; after-job `IndexInformation` / `SpillRecord`; O-MISS lines / distinct; max sample; job | 1,048,576; **109 / 109**; **122,851** / 400; 111 (`SpillRecord` 110); SUCCEEDED, Shuffled Maps 160,000, Failed Shuffles 0 | `nm-L1.log.gz`, `L1.histo-after.txt.gz`, `L1.miss-lines.txt.gz`, `L1.samples.txt`, `L1.client.log` |
| 2 MiB | L2 | same | 2,097,152; **218 / 218**; **85,076** / 400; 219; SUCCEEDED, 160,000, 0 | `*L2*` |
| 4 MiB | L4 | same | 4,194,304; **400 / 400**; **400** / 400; 400; SUCCEEDED, 160,000, 0 | `*L4*` |
| unset (10 MiB) | L10u | same | 10,485,760; **400 / 400**; **400** / 400; 400; SUCCEEDED, 160,000, 0 | `*L10u*` |
| NM 4, job `-D…=1` | PJ | same | 4,194,304 (one `IndexCache created` line in the NM life); **400 / 400**; 400 / 400; 400; SUCCEEDED, 160,000, 0 | `*PJ*`, `nm-PJ.log.gz` |
| NM 4, 2nd job, no restart | SJ | same | **436 / 436**; SJ's own MISS **400** / 400; max sample 436 (10 samples); SUCCEEDED, 160,000, 0 | `*SJ*`, `nm-PJ.log.gz` |
| all | heap (informative, A8) | after-job live `[B` / Total | L1 8,390,104 / 40,028,688; L2 9,470,752 / 39,540,560; L4 11,014,392 / 40,096,568; L10u 13,327,616 / 43,673,400; PJ 11,378,520; SJ 12,262,296. `[B` L2 − L1 = 1,080,648 (109 × 9,616 = 1,048,144); L4 − L1 = 2,624,288 (A8: 2,798,256) | `*.histo-sel.txt` |
| all | daemons | start / teardown | shuffle on 13562 each NM life; 0 Java processes with the run folder after stop | `nm-L1.log.gz`, `leftover-after-stop.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: argLine confirmed from inside [observed: `IXCAP,instr`]; the 1 and 2 MiB arms were offered
   3,840,000 B (> cap) and evicted, the 4 MiB / default arms held all [observed: `IXCAP,part1`]; surefire 3/0/0 twice
   [observed]. Cluster: every NM life logged the intended `max memory` [observed: `nm-*.log.gz`]; all six jobs SUCCEEDED
   with `Shuffled Maps = 160000`, `Failed Shuffles = 0`, so every map index was served through the NM's cache [observed:
   `*.client.log`, 400 distinct MISS map ids per job]; 3.84 MB offered vs 1 / 2 MiB caps. Valid.
2. **Readings.** No outlier in any count. One heap reading is outside the secondary band: rep 1 Part 2 L = 1,
   446.3 B/entry (rep 2 413.9; L = 4 400.7 / 415.6). Its histogram shows 11,610 String/`char[]` instances beyond the 43,690
   keys (L = 4: 6,238), i.e. objects outside the cache counted in the delta [observed: `d[java.lang.String]`]; the
   cache's own classes sum to ≈ 369 B/entry [inferred from the per-class deltas, part 5]. The cluster samples exceed the
   at-rest count by 1–2 during L1/L2 (111 / 110 / 219), the placeholders of A9 [observed: `L1.samples.txt`].
3. **Matched rows.** Unit — **A5 row 1 "Every Part 1 and Part 2 cell of A5's table met in both reps, with `evictCalls` > 0 at
   L = 1, 2 and the L = 4 / 10u controls at 400" → Confirmed (caps)**: all cells exact, evictCalls 291 / 182 / 0 / 0, first
   109 / 218 / −1 / −1, FIFO true, reps identical [observed: `selfcheck.txt`]. Sub-findings: Part 3 matches A5's edge
   predictions (L = 0 and 4096 hold nothing; L = 2048 throws `NoSuchElementException`); the **secondary claim is not
   confirmed** — A5 requires [324, 424] B at both L and rep 1 L = 1 is 446.3 (the other three readings are in band); no
   row says "refuted" (not in [24, 40]). Cluster — **A9 row 1 "After-job counts exactly 109 / 218 / 400 / 400 for L1 / L2 /
   L4 / L10u, O-MISS > 400 at L1 and L2 and = 400 at L4 and L10u, every job complete" → Confirmed (caps)** [observed]. Plus
   **PJ 400** (B3g row 4: the key is NM-scoped, per-job value ignored) and **SJ 436** (B3g row 6: entries of a finished
   application are kept and bounded by the cap).
4. **Excluded rows.** Unit: `overAfterCall` > 0 / `used` > `allowed` (Refuted) — 0 and ≤ allowed in every arm; entries
   above A5 (Refuted) — none; below — none; drift / hidden references — `consistent`, `queue`, histogram all equal;
   default ≠ 10 MiB — 10,485,760; reps differ — no; FIFO false — true; Part 3 edge rows — no. Cluster: count 400 at L1/L2
   (Refuted) — 109 / 218; above the cap count — no; 1–2 below — no; O-MISS = 400 at L1/L2 — 122,851 / 85,076; sample above
   bound — max 111 ≤ 189, 219 ≤ 298, 400 ≤ 400, 436 ≤ 516; PJ 109 — 400; SJ 800 or other — 436; invalid job — none; count 0
   — no.
5. **Observed vs. inferred.** (a) The cluster entry counts are real live objects in the NM heap (`jmap -histo:live`,
   observed); their bytes are inferred as count × (9,616 B array + the unit tier's per-object layout) — supported by the
   `[B` L2 − L1 delta (1,080,648 vs 1,048,144) but not observed per object. (b) "Re-read after eviction" for MISS lines
   beyond 400: inferred from the source (`IndexCache.java:65-68`: a MISS needs `cache.get` to return null; nothing else
   removes entries in a run without errors, `removeMap` has no production caller) — the unit tier observes the same
   branch directly (`evictCalls`). (c) The ≈ 369 B/entry cache layout and the extra Strings in rep 1 L = 1 are inferred
   from the histogram deltas; not load-bearing for the cap verdict.
6. **Deviations and gaps.** A1/A6 use the prebuilt artifacts and distribution instead of the case's builds (same 3.4.2
   code, no patch); NM resources 16 GB / 40 vcores instead of 8 GB / 32 (A6). Per-entry bytes in the NM were not measured
   per object (§1 rec. 10). The secondary heap band was missed by one of four readings (part 3).
7. **Core question.** Usage follows the constraint: in the unit tier the cache holds exactly ⌊L·2^20 / 24P⌋ entries (109 /
   218 at 1 / 2 MiB with 400 offered, 43,690 of 60,000 at 1 MiB with P = 1), and every call past that ran the eviction
   (291 / 182 `evictCalls`), while the 4 MiB and default controls held all 400 (part 3). In the real NodeManager the live
   cache objects after a 400 × 400 job are 109 / 218 / 400 / 400 at 1 / 2 / 4 / default MiB, the eviction shows as
   122,851 / 85,076 index loads against 400 at the non-binding values, and the key is NM-scoped (PJ 400) and bounds
   entries across applications (SJ 436) (parts 1, 3). So the key caps the shuffle index cache — by its payload count: real
   heap per entry is ≈ 24P + ~345 B (part 5c), ≈ 15× the cap for P = 1.

**Conclusion (one line):** Unit — A5 row 1 — **Confirmed** (caps; secondary heap band not confirmed, edges as traced).
Cluster — A9 row 1 with B3g rows 4 and 6 — **Confirmed** (caps; NM-scoped; bounded across applications).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`python3 -I harness/selfcheck.py run1` (md5 in the harness listing below) re-parsed the raw surefire output of both reps,
the full NM histograms, the gzipped NM DEBUG logs (MISS lines counted by job id from the log itself, not from the
driver's extract), the client logs and the samples: **66 PASS, 1 FAIL** (`run1/selfcheck.txt`); the FAIL is rep 1
Part 2 L = 1 heapPerEntry 446.3 ∉ [324, 424] (secondary claim, part 3). Then the raw files were re-opened by hand:

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `rep1/…-output.txt` instr line; `L1.client.log` / `SJ.client.log` "completed successfully", `Shuffled Maps =160000`, `Failed Shuffles=0`; `nm-L1.log.gz` "mapreduce_shuffle listening on port 13562", `max memory = 1048576`; `nm-PJ.log.gz` has one `IndexCache created` line (SJ ran on PJ's NM). |
| 2. Readings | yes | `L1.samples.txt`: 109 entries from 15:58:56, transient 111 / 110 placeholders; rep 1/rep 2 Part 2 `d[java.lang.String]` 55,300 vs 43,690. |
| 3. Matched row | yes | `L1.histo-after.txt.gz` rows 256/320: `SpillRecord` 109, `IndexCache$IndexInformation` 109; first MISS lines `attempt_1795647336251_0001_m_000000_0`; every unit cell re-read against A5. |
| 4. Excluded rows | yes | No other A5/A9/B3g row fits; refuting rows each fail on a reading in part 4. |
| 5. Observed vs. inferred | yes | (a) backed by the `[B` delta, (b) by the source and the unit `evictCalls`; (c) not load-bearing. |
| 6. Deviations and gaps | yes | No defect; deviations do not touch the cache arithmetic. |
| 7. Core question | yes | Follows B1: entries = ⌊cap / 24P⌋ at both tiers, eviction observed, controls hold all; the overhead caveat of the Estimate line is measured (≈ 345 B/entry). |

### 5.2 Run 2?

**No** — 2026-11-25. Both tiers rest on exact, directly observed counts (two unit reps identical; six cluster runs each
exact), the eviction is observed at both tiers, every self-check part holds, and the result neither refutes the case nor
confirms a bypass. The one missed band is a sub-claim with an identified cause.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps on both tiers).

**Claim tested (B1):** with `mapreduce.reduce.shuffle.indexcache.mb = L`, after any shuffle load completes the
NodeManager's index cache's accounted size is ≤ `L × 2^20` B and it holds exactly `min(#distinct maps loaded,
floor(L·2^20 / 24P))` entries, so its heap scales linearly with L; secondary: real heap per entry exceeds `24P` by
≈ 300–400 B.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — A5 row 1 (entries 109 / 218 / 400 / 400 at L = 1 / 2 / 4 / default, `used` 1,046,400 / 2,092,800 / 3,840,000 ≤ cap after every call, `evictCalls` 291 / 182 / 0 / 0; P = 1: 43,690 / 60,000; both reps identical). Sub-findings: edges as traced (0 and 4096 disable the cache, 2048 throws `NoSuchElementException`); secondary heap band **not confirmed** (446.3 / 413.9 / 400.7 / 415.6 B per entry vs [324, 424]) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — A9 row 1 (NM live entries 109 / 218 / 400 / 400 at 1 / 2 / 4 / default MiB; index loads 122,851 / 85,076 / 400 / 400) + B3g rows 4 (PJ 400: per-job value ignored) and 6 (SJ 436: bounded across applications) | caps | run 1 + self-check | 2026-11-25 |

**Positive control** (not required for a positive estimate): the 4 MiB and default arms (all 400 entries, 400 loads) on
the same workload, at both tiers.

**Feedback filed:** `case-amended.md` — amendments A1–A9 (audit) and section D. Not written to the repository (this run
was told not to edit it); to file: copy `case-amended.md` over the case file, this file to
`hadoop/stage4-runtime-verification/jingsong/results/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous.md`,
`run1/` to `results/…--autonomous/run1/`, `harness/` to `harness/…--autonomous/`; update the `_INDEX.md` row (stage 4:
Confirmed — caps, unit + cluster, TP; sha256 of `case-amended.md` with section D), `queue.csv` order 44, `FLOWCHART.md`
counts.

**Notable findings.**
- **Memory holder worth an OOM look — the cap counts payload only.** Each entry costs `24P + ≈ 345 B` of NM heap
  (unit layout: `IndexInformation` 16, `SpillRecord` 24, `HeapByteBuffer` 48, `ByteBufferAsLongBufferB` 56, `byte[]`
  header 16, CHM node 32, LBQ node 24, the 37-char map-id String ≈ 120, table ≈ 9). Measured 400–446 B per entry for
  P = 1 against 24 B accounted: a 1 MiB cap held 18.1–19.5 MB. At the default 10 MiB and single-reducer jobs the NM keeps up
  to 436,906 entries ≈ 160–195 MB, never released (next point). An NM with a small heap serving many 1-reducer jobs is an
  OOM candidate; doc note: the key is "payload MiB", not heap.
- **Entries outlive their application.** `stopApplication` does not touch the cache and `removeMap` has no production
  caller: after PJ finished, its 400 entries stayed, and SJ ended with 36 of them still cached (436). The cache fills to
  the cap over NM uptime and stays full.
- **Key name misleads:** `mapreduce.reduce.…` is read only from the NM's configuration (`yarn-site.xml`/`mapred-site.xml`
  on the NM); a per-job `-D` is ignored (PJ 400), and there is no `mapred-default.xml` entry.
- **FIFO thrashing:** when the job's index payload exceeds the cap, FIFO (not LRU) eviction with 400 reducers re-read
  the index file from disk for 77 % (1 MiB: 122,851 of 160,000 lookups) and 53 % (2 MiB) of lookups. Performance, not
  memory.
- **Int overflow edges confirmed:** `indexcache.mb` = 4096 silently disables the cache (cap wraps to 0), 2048–4095 make
  every shuffle index lookup throw `NoSuchElementException` (a `RuntimeException`, not an `IOException`) — a misconfiguration
  that would fail every fetch from that NM.

**Left on the node `pc72`:** `/mydata/jingsong-s4/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed-run1/`
with `logs/` (unit, cluster, gzipped daemon logs, `driver.log`), `conf/` and `harness/` — 8.9 MB in all; `src/`, `hadoop/`,
`nn/`, `dn/`, `tmp/`, `nm-local/`, `nm-logs/`, `pids/` deleted. No process running (checked 16:33 MST); PID file
`/mydata/s4/DRIVER-jingsong-h44.pid` removed; lock `/mydata/s4/NODE-LOCK` released at 16:33:05 MST.
