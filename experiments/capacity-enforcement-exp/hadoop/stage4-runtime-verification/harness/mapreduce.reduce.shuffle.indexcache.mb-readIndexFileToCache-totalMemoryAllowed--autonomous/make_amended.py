import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src).read()
R = "/mydata/jingsong-s4/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed-run1"
def before(anchor, text):
    global t
    assert t.count(anchor) == 1, anchor
    t = t.replace(anchor, text + "\n" + anchor)

before("**B2b. Knobs.**", f"""> **Amendment A1 (2026-11-25, stage-4 audit, before any reading) — B2a on the node.** `~/hadoop-3.4.2` does not exist
> and the shared `~/.m2` must not be installed into. Node `pc72`; run folder `$R` = `{R}`. Source: `copy-source.sh $R/src`
> (from `systems/hadoop/source`, `git status` clean). No `-am install`: the module's dependencies are in `~/.m2` as 3.4.2.
> The test file goes to `$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/TestIndexCacheCap.java`
> (harness copy `harness/TestIndexCacheCap.java`). Command, in that module: `mvn -B test -Dtest=TestIndexCacheCap
> -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseParallelGC -Dixcap.data=$R/unit-tmp/rep<k>"` (surefire ignores `-DargLine`;
> the test logs its JVM arguments and GC names). The index files go to `-Dixcap.data` instead of `test.build.data`. Run twice
> (rep 1, rep 2: two fresh surefire JVMs); every count below must be the same in both reps. Script: `harness/unit-run.sh`.
""")

before("**B2d. Observables and instruments.**", """> **Amendment A2 (2026-11-25, audit) — B2c Part 2 `reduce` argument.** `getIndexInformation` throws `IOException("Invalid
> request …")` when `reduce >= size()` (`IndexCache.java:82-87`), so with P = 1 every Part 2 call passes `reduce = 0`. Part 1
> keeps `reduce = i % 400`. Index records are written with fill value 7 (all three longs), and every returned `IndexRecord`
> is checked against it (`badRecords`).
>
> **Amendment A3 (2026-11-25, audit) — B2b Part 1 adds the default.** Group A needs the default among the values: Part 1 also
> runs with the key **unset** (label `10u`; Java fallback 10 MiB = 10,485,760 B, `IndexCache.java:45-46`). 400 × 9,600 B
> = 3,840,000 B < 10 MiB, so it holds all 400 entries, like L = 4. Order of arms: 1, 2, 4, 10u, each a new `JobConf` and a
> new `IndexCache`.
""")

before("**B2f. Predictions.**", """> **Amendment A4 (2026-11-25, audit) — B2d/B2e instruments, exact.** Test methods `t1CapEnforced` (Part 1), `t2HeapPerEntry`
> (Part 2), `t3EdgeValues` (Part 3), run in that order (`@FixMethodOrder(NAME_ASCENDING)`). One line per arm, prefix `IXCAP,`:
> Part 1 `IXCAP,part1,L=…,allowed,used,entries,queue,maxUsed,overAfterCall,consistent,queueMismatchCalls,histIndexInfo,histSpillRecord,histHeapByteBufferDelta,histLongBufDelta,evictCalls,firstEvictCall,fifoLastEntries,badRecords`.
> `allowed` = `totalMemoryAllowed` (reflection); `overAfterCall` = number of calls after which `used > allowed`;
> `evictCalls` = calls after which `cache.size()` did not grow (each one ran `freeIndexInformation`, the disallow branch);
> `firstEvictCall` = index of the first such call (−1 if none); `fifoLastEntries` = the cache holds exactly the last
> `entries` ids loaded (FIFO). Part 2 adds `heap0`, `heap1`, `heapDelta` (`MemoryMXBean` heap used, each read right after a
> `gcClassHistogram` full GC, before creating the cache and after the last load, the cache held in a static field),
> `heapPerEntry` = `heapDelta / entries`, and the per-class instance/byte deltas of the histogram (`d[<class>]`), with their
> sum `histClassSumPerEntry` (cross-check only). Part 3 prints one line per call (`OK,recordOk=…` or `EXC,<class>,<message>`).
> Readings come from `target/surefire-reports/org.apache.hadoop.mapred.TestIndexCacheCap-output.txt`, copied to
> `run1/unit/rep<k>/`.
""")

before("**B2g. Readings.**", """> **Amendment A5 (2026-11-25, audit) — B2f made exact, and the added arm.**
>
> | Part | L | `allowed` | final `entries` = `queue` = `histIndexInfo` = `histSpillRecord` | final `used` | `maxUsed` | `evictCalls` / `firstEvictCall` |
> |---|---|---|---|---|---|---|
> | 1 | 1 | 1,048,576 | 109 | 1,046,400 | 1,046,400 | 291 / 109 |
> | 1 | 2 | 2,097,152 | 218 | 2,092,800 | 2,092,800 | 182 / 218 |
> | 1 | 4 | 4,194,304 | 400 | 3,840,000 | 3,840,000 | 0 / −1 |
> | 1 | 10u (unset) | 10,485,760 | 400 | 3,840,000 | 3,840,000 | 0 / −1 |
> | 2 | 1 | 1,048,576 | 43,690 | 1,048,560 | 1,048,560 | — |
> | 2 | 4 | 4,194,304 | 60,000 | 1,440,000 | 1,440,000 | — |
>
> In every arm: `overAfterCall = 0`, `consistent = true`, `queueMismatchCalls = 0`, `badRecords = 0`, `fifoLastEntries =
> true`; both reps identical. **Secondary claim (Part 2), numeric:** `heapPerEntry` in **[324, 424] B** at both L (= 24 B
> accounted + 300–400 B overhead, B2f) confirms it; in [24, 40] B refutes it; anywhere else it is *not confirmed*. (B2g's
> "≈ 330–380 B" row is read as this band: B2f's 24 + 300–400 B is the stated prediction; the two disagreed before any
> reading.) Part 3: L = 0 and L = 4096 → `allowed` = 0, `entries` = 0 after each of the 3 calls, `OK,recordOk=true`;
> L = 2048 → `allowed` = −2,147,483,648 and call 0 ends `EXC,java.util.NoSuchElementException`.
""")

before("**B2h. Controls.**", """> **Amendment A5 (cont.) — added B2g rows and how the unit verdict is composed.**
>
> | Observation | Meaning |
> |---|---|
> | Every Part 1 and Part 2 cell of A5's table met in both reps, with `evictCalls` > 0 at L = 1, 2 (disallow branch fired) and the L = 4 / 10u controls at 400 | **Confirmed (caps)** — row 1 above, made exact |
> | `overAfterCall` > 0 in any arm, or final `used` > `allowed` | `used` above the cap after a single-threaded call: **Refuted** |
> | `entries` at L = 1 or 2 above the A5 value | the cap does not bind as traced: **Refuted** |
> | `entries` at L = 1 or 2 below the A5 value | over-eviction (row 3 above): **Not confirmed** |
> | `consistent = false`, `queue ≠ entries`, or `histIndexInfo`/`histSpillRecord ≠ entries` | counter drift or hidden references: **Not confirmed** |
> | L = 10u ≠ 400 entries or `allowed` ≠ 10,485,760 | the default is not 10 MiB: **Not confirmed**, amend A1 |
> | Reps differ in any count | **Not confirmed** |
> | `fifoLastEntries = false` with counts as A5 | cap holds, policy not FIFO: Confirmed (caps), A3 step 4 corrected in feedback |
> | Part 3: L = 0 or 4096 keep an entry after a call | edge claim refuted (does not change the cap verdict) |
> | Part 3: L = 2048 throws another exception class, or none | overflow edge not as traced (does not change the cap verdict) |
>
> **Unit tier verdict:** from Part 1 and the Part 2 counts (the cap claim of B1). The Part 2 heap band (secondary claim) and
> Part 3 (edges) are reported as sub-findings beside it and do not change the cap verdict.
""")

before("**B3b. Knobs.**", f"""> **Amendment A6 (2026-11-25, audit) — B3a on the node.** No `-Pdist` build: the case patches nothing, so the run uses a
> copy of the node's built distribution (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop`),
> with `HADOOP_CONF_DIR=$R/conf` (`cp -r` of `etc/hadoop`), logs, PIDs and every data/local/log dir under `$R`. Daemons
> start and stop with `hdfs --daemon …` / `yarn --daemon …` (SSH to localhost fails on the nodes); no JobHistory server.
> NM heap: `YARN_NODEMANAGER_HEAPSIZE=1024` in `hadoop-env.sh`. `yarn-site.xml` as B3a plus: `yarn.nodemanager.address=localhost:45454`
> (one NodeId across restarts), `yarn.nodemanager.resource.memory-mb=16384` and `cpu-vcores=40` (more concurrent containers;
> the workload and the cache arithmetic are unchanged), `yarn.nodemanager.pmem-check-enabled=false`.
> `mapred-site.xml` as B3a plus `yarn.app.mapreduce.am.command-opts=-Xmx800m` (the AM container is 1024 MB). `log4j.properties`
> adds `log4j.logger.org.apache.hadoop.mapred.IndexCache=DEBUG` (observable O-MISS, A8). Script: `harness/cluster-run.sh`.
""")

before("**B3e. Procedure.**", """> **Amendment A8 (2026-11-25, audit) — B3d instruments on JDK 8.** `jcmd GC.heap_info` does not exist on JDK 8: the heap
> cross-check is the `Total` row and the `[B` row of the after-job `jmap -histo:live` (informative only; no row decides on it;
> expected `[B`(L4) − `[B`(L1) ≈ 291 × 9,616 = 2,798,256 B). Added observable **O-MISS**: the number of
> `IndexCache MISS: MapId attempt_<job>_m_…` lines (`IndexCache.java:116`, DEBUG) the job caused in the NM log, and the
> number of distinct map ids in them. A MISS is a load from disk; a MISS beyond the first per map is a re-read of an entry
> that the disallow branch evicted — the direct evidence that `freeIndexInformation` ran in the real NM. The NM pid comes
> from `$R/pids/hadoop-<user>-nodemanager.pid`; histograms with JDK 8 `jmap -histo:live` (full GC). Samples every 30 s
> during the job (`<run>.samples.txt`). Job counters `Shuffled Maps` and `Failed Shuffles` from the client log.
""")

before("**B3f. Predictions.**", """> **Amendment A7 (2026-11-25, audit) — B3b/B3e sequence.** The unset (default 10 MiB) run is required, not optional (group
> A: the default among the values). Runs, in order, each label naming its NM life: **L1**, **L2**, **L4**, **L10u**
> (knob unset), each after an NM restart with that `yarn-site.xml`; **PJ**: NM restarted at 4, job with
> `sleep -Dmapreduce.reduce.shuffle.indexcache.mb=1 -m 400 -r 400 -mt 1 -rt 1`; **SJ**: no restart, the same plain job again
> right after PJ (the accumulation control of step 4; the NM then holds PJ's entries). For each run: NM log line, histogram
> before (after restart), job, samples, histogram after, O-MISS. Teardown: `yarn --daemon stop nodemanager|resourcemanager`,
> `hdfs --daemon stop datanode|namenode`, then no Hadoop JVM left.
""")

before("**B3h. Controls.**", """> **Amendment A9 (2026-11-25, audit) — B3f/B3g exact, and the added rows.**
>
> | Run | NM `max memory =` | `IndexCache$IndexInformation` = `SpillRecord` after the job | O-MISS lines / distinct maps | max sampled `IndexInformation` |
> |---|---|---|---|---|
> | L1 | 1,048,576 | **109** | **> 400** / 400 | ≤ 109 + 80 = 189 |
> | L2 | 2,097,152 | **218** | **> 400** / 400 | ≤ 298 |
> | L4 | 4,194,304 | **400** | **= 400** / 400 | ≤ 400 |
> | L10u | 10,485,760 | **400** | **= 400** / 400 | ≤ 400 |
> | PJ | 4,194,304 | **400** | **= 400** / 400 | ≤ 400 |
> | SJ | (same NM as PJ) | **436** | **= 400** / 400 (no SJ entry is evicted: FIFO removes 364 of PJ's 400 first) | ≤ 516 |
>
> 80 = the NM's netty workers (`2 × availableProcessors`, 40 cores on `pc72`, `ShuffleHandler.java:335-343`); placeholders
> under construction are `IndexInformation` instances, so a sample may exceed the at-rest count by at most that many. Every
> job: SUCCEEDED, `Shuffled Maps = 160000`, `Failed Shuffles = 0`.
>
> | Observation | Meaning |
> |---|---|
> | After-job counts exactly 109 / 218 / 400 / 400 for L1 / L2 / L4 / L10u, O-MISS > 400 at L1 and L2 and = 400 at L4 and L10u, every job complete | **Confirmed (caps)** — B3g row 1 with the disallow evidence (re-reads) and the controls |
> | L1 or L2 count 1–2 below the cap count, the rest as row 1 | **Confirmed (caps)**; the shortfall is the race of A3 (a queued entry counted late), recorded |
> | L1 or L2 count above the cap count but below 400 | cap exceeded at rest: **Not confirmed** |
> | L1 or L2 count 400 (or ≥ L4's) | **Refuted** (B3g row 2) |
> | L1 or L2 O-MISS = 400 with the counts as row 1 | no re-read seen (eviction not observed in the log): **Not confirmed** |
> | A sample above the bound in the table, at-rest counts as row 1 | the transient overshoot is larger than A3 traced: the cap verdict stands (caps at rest), the overshoot is recorded as a finding |
> | PJ 400 / PJ 109 | as B3g rows 4–5 |
> | SJ 436 / SJ 800 / SJ any other count | as B3g rows 6–7 / **Not confirmed** for the accumulation control |
> | A job failed, `Shuffled Maps ≠ 160000`, or `Failed Shuffles > 0` | invalid run for that arm |
> | Count 0 after the job for every L | as B3g row 8: invalid run |
>
> **Cluster tier verdict:** from L1, L2, L4, L10u (row 1 and its alternatives); PJ and SJ are sub-claims (NM scope of the key,
> retention across applications) reported beside it.
""")

t = t.replace("## D. Stage-4 feedback\n\nnone yet", "## D. Stage-4 feedback\n\nnone yet (stage-4 run 1 in progress, 2026-11-25)")
open(dst, "w").write(t)
