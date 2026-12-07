# mapreduce.reduce.shuffle.merge.percent — verification solution  <!-- file: cases/mapreduce.reduce.shuffle.merge.percent-closeInMemoryFile-mergeThreshold--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MergeManagerImpl.java:330`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/MergeManagerImpl.java#L330) — `if (commitMemory >= mergeThreshold)` in `closeInMemoryFile` (the given line is the enforcement point; no helper) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-03 |
| Estimate | `undetermined` — the check is a merge-to-disk **trigger**, not a cap: it bounds the bytes committed in memory since the last merge started (`commitMemory < mergeThreshold + one map output`), but the shuffle memory actually held (`usedMemory`, reduce heap) is hard-capped by `memoryLimit` (`mapreduce.reduce.shuffle.input.buffer.percent`) in `reserve()`. Held memory follows `merge.percent` only while the in-memory merger drains faster than the fetchers fill; when fetching outruns merging it saturates at `memoryLimit` whatever `merge.percent` is. Which regime holds is a run-time rate question. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.** `mapreduce.reduce.shuffle.merge.percent`; configuration key (per job). Declared
[`MRJobConfig.java:544`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L544)
(`SHUFFLE_MERGE_PERCENT`), Java default `DEFAULT_SHUFFLE_MERGE_PERCENT = 0.66f` (`MRJobConfig.java:545`);
`mapred-default.xml:503-511`, value `0.66` (same, no conflict; the xml value is what `getFloat` returns since
`mapred-default.xml` is loaded as a default resource, and it equals the Java fallback). Unit: fraction of
`memoryLimit` (dimensionless). Derived limit: `mergeThreshold = (long)(memoryLimit * merge.percent)`
(`MergeManagerImpl.java:204-206`), where the other sources are
- `memoryLimit = (long)(mapreduce.reduce.memory.totalbytes [default Runtime.maxMemory()] * mapreduce.reduce.shuffle.input.buffer.percent [0.70])` (`MergeManagerImpl.java:165-177`; `MRJobConfig.java:536-539`; `mapred-default.xml:513-519`). `mapreduce.reduce.memory.totalbytes` is a test hook (comment at `:174`), no default in xml.
- No range check on `merge.percent` itself, but the constructor throws `RuntimeException("Invalid configuration: maxSingleShuffleLimit should be less than mergeThreshold")` if `maxSingleShuffleLimit >= mergeThreshold` (`MergeManagerImpl.java:214-219`), with `maxSingleShuffleLimit = memoryLimit * mapreduce.reduce.shuffle.memory.limit.percent` (default 0.25, `MergeManagerImpl.java:75-76,181-201`). So with defaults the usable range is `0.25 < merge.percent`; values > 1.0 are accepted (threshold above `memoryLimit`).
Set in `mapred-site.xml` (cluster default) or per job (`-Dmapreduce.reduce.shuffle.merge.percent=...` on the `yarn jar` command line / `JobConf`). Read once per reduce attempt when the `MergeManagerImpl` is constructed (`Shuffle.java:82-87`), so a change applies to the next job; no daemon restart. Process: the reduce task JVM (YarnChild in a NodeManager container).

**A2. What it caps.** Resource: reduce-task JVM heap occupied by in-memory shuffled map outputs (one `byte[]` per map output, `InMemoryMapOutput.java:60` → `BoundedByteArrayOutputStream`). Quantity compared at the check: `commitMemory`, the bytes of map outputs committed to memory since the last in-memory merge was started (`MergeManagerImpl.java:327`, reset at `:337`). It is not the total held memory; that is `usedMemory` (reserved bytes, `:310`, released by `unreserve` `:315-317`), which is compared against `memoryLimit`, not against `mergeThreshold` (`:292`). Indirect disk effect: each triggered merge writes one merged file of ≈ the merged batch size to the reduce's local dirs (`:466-469`, via `MapOutputFile.getInputFileForWrite`); `merge.percent` changes the number and size of those files, not the total bytes written (all in-memory data is written to disk eventually when `mapreduce.reduce.input.buffer.percent` = 0, `finalMerge` `:700-760`).

**A3. Mechanism.**
1. Fetcher gets a map output header and calls `merger.reserve(mapId, decompressedLength, id)` (`Fetcher.java:538`). In `reserve` (`MergeManagerImpl.java:264-304`): outputs larger than `maxSingleShuffleLimit` go straight to disk (`:268-275`); if `usedMemory > memoryLimit` it returns `null` = WAIT (`:292-297`; fetcher logs "MergeManager returned status WAIT", `Fetcher.java:547-550`); otherwise `unconditionalReserve` adds `requestedSize` to `usedMemory` and allocates the buffer (`:306-312`). Only one reservation can overshoot `memoryLimit` (comment `:280-290`), so `usedMemory ≤ memoryLimit + maxSingleShuffleLimit`.
2. After the bytes are read, `InMemoryMapOutput.commit()` → `closeInMemoryFile` (`InMemoryMapOutput.java:113-116`, `MergeManagerImpl.java:321`): the output is added to `inMemoryMapOutputs`, `commitMemory += size` (`:327`).
3. **The check:** [`if (commitMemory >= mergeThreshold)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/MergeManagerImpl.java#L330) (`:330`). True: logs "Starting inMemoryMerger's merge since commitMemory=… > mergeThreshold=…. Current usedMemory=…", hands **all** current in-memory outputs to the `InMemoryMerger` (`startMerge`, mergeFactor `Integer.MAX_VALUE`, `:336`, `MergeThread.java:57-72`) and resets `commitMemory = 0` (`:337`). False: nothing; the output stays in memory.
4. The `InMemoryMerger` thread merges the batch into one on-disk file (`MergeManagerImpl.java:443-516`). Memory is released only as each `InMemoryReader` is closed during the merge (`InMemoryReader.java:140-145` → `unreserve`), i.e. mostly near the end of the merge for interleaved keys. `usedMemory` therefore does not drop at the trigger.
5. Fetchers block in `merger.waitForResource()` (= `inMemoryMerger.waitForMerge()`, `MergeManagerImpl.java:258-261`) only **between hosts** (`Fetcher.java:195-196`); inside one `copyFromHost` a fetcher keeps fetching up to 20 maps (`ShuffleSchedulerImpl.java:67,476`) and is stopped only by the WAIT of step 1.
Overshoot/bypass: `commitMemory` can exceed `mergeThreshold` by up to one map output (check is after the add). New fetches during a merge keep `usedMemory` growing to `memoryLimit` (+ one overshoot) irrespective of `mergeThreshold`. Merges queue (`pendingToBeMerged`) if a new trigger fires while one is running. The comment "Can hang if mergeThreshold is really low" (`:329`) refers to the case `maxSingleShuffleLimit >= mergeThreshold`, which the constructor now rejects (`:214-219`). Outputs > `maxSingleShuffleLimit` bypass memory entirely. Optional memory-to-memory merger (`mapreduce.reduce.merge.memtomem.enabled`, default false, `:221-229`) reserves its output unconditionally (`:405-406`), bypassing the `memoryLimit` check.

**A4. Other consumers.** Same heap: the reduce function and its objects; the final in-memory retain (`mapreduce.reduce.input.buffer.percent`, `getMaxInMemReduceLimit` `:684-693`); merge I/O buffers; the memory-to-memory merger output; Hadoop RPC/umbilical, counters, codecs. Same disk: on-disk map outputs larger than `maxSingleShuffleLimit` (`:268-275`), `OnDiskMerger` outputs (`:358`, `:519+`), final-merge spill (`:735-760`), the map side's spills, container logs.

**A5. Evidence beyond the source.** `TestMergeManager#testMemoryMerge` (`hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/task/reduce/TestMergeManager.java:51-121`) drives `reserve`/`commit` with a stubbed merge thread and checks merges are triggered and WAIT is returned — confirms the mechanism, no memory measurement. `mapred-default.xml:503-511` description ("usage threshold at which an in-memory merge will be initiated"). Hadoop 3.4.2 docs `mapred-default.xml` page (https://hadoop.apache.org/docs/r3.4.2/hadoop-mapreduce-client/hadoop-mapreduce-client-core/mapred-default.xml) carries the same text; not fetched.

## B. Verification solution

**B1. Claim under test.** (i) An in-memory merge starts when, and only when, `commitMemory` reaches `mergeThreshold = memoryLimit × merge.percent`, with `commitMemory` at the trigger in `[mergeThreshold, mergeThreshold + one map output)`. (ii) The peak shuffle memory held (`usedMemory`, and the reduce heap live set) rises with `merge.percent` when merging keeps pace with fetching, but is bounded by `memoryLimit + maxSingleShuffleLimit` and is independent of `merge.percent` when fetching outruns merging. The estimate turns on which of the two regimes a normal job is in; stage 4 settles it with both.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the tree to local disk (`rsync -a <source>/ /mydata/<run>/hadoop-src/`). Module `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core`. Build: `cd /mydata/<run>/hadoop-src && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests`. New test class `src/test/java/org/apache/hadoop/mapreduce/task/reduce/TestMergeThresholdProbe.java` in the copy (same package, so it can subclass `MergeManagerImpl` and use the package-private `InMemoryMapOutput.getArrayStream()`). Run: `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestMergeThresholdProbe`. Default surefire JVM options suffice (buffers ≤ 11 MB in total).

**B2b. Knobs.** `MRJobConfig.REDUCE_MEMORY_TOTAL_BYTES = 10,000,000`, `SHUFFLE_INPUT_BUFFER_PERCENT = 1.0` → `memoryLimit L = 10,000,000`; `SHUFFLE_MEMORY_LIMIT_PERCENT = 0.05` → `maxSingleShuffleLimit = 500,000`. Vary `SHUFFLE_MERGE_PERCENT ∈ {0.10, 0.30, 0.50, 0.66, 0.90, 1.00}` → `mergeThreshold T = 1,000,000 … 10,000,000` (all > 500,000, so the constructor accepts them). Positive control: `REDUCE_MEMORY_TOTAL_BYTES = 5,000,000` (L = 5,000,000) at `merge.percent = 0.66`. Set on a fresh `JobConf` per case.

**B2c. Workload.** Copy the stub pattern of `TestMergeManager` (`StubbedMergeManager`, `TestMergeThread`, `TestExceptionReporter`, lines 123-205): a `MergeManagerImpl<Text,Text>` subclass whose `createInMemoryMerger()` returns a probe merge thread. Each map output is `s = 100,000` bytes (`reserve(null, 100000, 0)`, fill with `fillOutput`, `commit()`); 200 outputs = 20,000,000 bytes = 2 × L, so every threshold is crossed at least twice. Two merger modes:
- **Mode FAST (merge keeps pace):** the probe's `merge(inputs)` records `Σ input.getSize()` and the manager's `usedMemory` (read by reflection: `Field f = MergeManagerImpl.class.getDeclaredField("usedMemory"); f.setAccessible(true)`), then calls `manager.unreserve(input.getSize())` for each input. The driver calls `mgr.waitForResource()` after every `commit()`, so each merge finishes before the next fetch.
- **Mode SLOW (fetch outruns merge):** the probe's `merge` records the same values then blocks on a `CountDownLatch` that the driver releases only after a `reserve` has returned `null` (WAIT); after release it unreserves its inputs. The driver does not call `waitForResource` and keeps reserving/committing until it gets `null`, records peak `usedMemory`, releases the latch, waits, and continues to 200 outputs (retrying a `null` reserve after `waitForResource()`).
After every `reserve` the driver reads `usedMemory` and keeps its maximum.

**B2d. Observables and instruments.** Per case: `mergeThreshold` and `memoryLimit` (from the `MergerManager:` INFO line or by reflection on the fields `mergeThreshold`, `memoryLimit`); for each merge, batch bytes (= `commitMemory` at the trigger) and `usedMemory` at merge start; number of merges; peak `usedMemory`; number of `null` reserves. Print one CSV line per case to stdout (`mode,mergePercent,L,T,merges,minBatch,maxBatch,peakUsed,waits`). Not observed: real heap (the tier measures the accounting operand only).

**B2e. Procedure.**
1. Write the test with a parameter loop over modes × merge.percent (+ the control), each case in a fresh manager; `@Test(timeout=60000)`.
2. Build and run as in B2a; collect `target/surefire-reports/org.apache.hadoop.mapreduce.task.reduce.TestMergeThresholdProbe-output.txt`.
3. Tabulate the CSV lines.

**B2f. Predictions.** With `s = 100,000`, `n_T = ceil(T/s)`:
- FAST: each batch = `n_T × s` exactly, i.e. in `[T, T+s)` (0.10 → 1,000,000; 0.30 → 3,000,000; 0.50 → 5,000,000; 0.66 → 6,600,000; 0.90 → 9,000,000; 1.00 → 10,000,000); merges = `floor(200 / n_T)` (20, 6, 4, 3, 2, 2); peak `usedMemory` = batch size (≤ T + s), so it rises linearly with merge.percent; waits = 0 for merge.percent ≤ 1.0 (at 1.00 the batch reaches exactly L = 10,000,000, never `> L`, so no WAIT).
- SLOW: first batch as in FAST; peak `usedMemory` = `L + s = 10,100,000` (first value strictly above L) for every merge.percent; one or more WAITs per case. Control (L = 5,000,000, 0.66): peak = 5,100,000.
- Wrong if: a batch outside `[T, T+s)`; a merge triggered with `commitMemory < T`; in SLOW, peak depending on merge.percent or exceeding `L + maxSingleShuffleLimit`; in FAST, peak not tracking T.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| FAST batches in `[T, T+s)`, peak ∝ merge.percent | part (i) and the "keeps pace" half of (ii) hold |
| SLOW peak = L + s for all merge.percent; control peak = 5,100,000 | the hard bound is `memoryLimit`, not `merge.percent`; trigger does not cap held memory |
| SLOW peak varies with merge.percent | claim (ii) wrong: threshold governs held memory even when merge is slow |
| A batch < T, or merge never triggered although Σ commits ≥ T | claim (i) wrong (check not as traced) |
| Peak > L + maxSingleShuffleLimit | overshoot beyond the traced bound: mechanism differs |
| Control peak unchanged from L = 10,000,000 case | the measurement does not see the limit: not confirmed |

**B2h. Controls.** Same output size and count across cases; fresh manager per case; the stub merge isolates the threshold from disk I/O; the `memoryLimit` control shows the instrument moves when a known cap binds; a case at merge.percent = 0.05 (< memory.limit.percent) must throw the constructor's "Invalid configuration" — confirms the knob is read.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: NameNode, DataNode, ResourceManager, NodeManager (JobHistory server optional). JDK 8. Build from the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. Daemon heaps: `HADOOP_HEAPSIZE_MAX=1g` in `etc/hadoop/hadoop-env.sh`. All data/logs on local disk with ≥ 15 GB free:
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=/mydata/<run>/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=/mydata/<run>/nn`, `dfs.datanode.data.dir=/mydata/<run>/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`, `yarn.nodemanager.resource.memory-mb=8192`, `yarn.nodemanager.resource.cpu-vcores=8`, `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`, `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.delete.debug-delay-sec=3600` (keep container dirs/logs).
- `mapred-site.xml`: `mapreduce.framework.name=yarn`, `yarn.app.mapreduce.am.env`/`mapreduce.map.env`/`mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=/mydata/<run>/hadoop`, `mapreduce.reduce.memory.mb=1536`, `mapreduce.reduce.java.opts=-Xmx1024m -XX:+UseParallelGC -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:<LOG_DIR>/gc.log` (on JDK 11: `-Xlog:gc*:file=<LOG_DIR>/gc.log`), `mapreduce.map.memory.mb=1024`.
- `HADOOP_LOG_DIR=/mydata/<run>/logs`.
With `-Xmx1024m`, `Runtime.maxMemory()` is somewhat below 1 GiB (ParallelGC excludes one survivor space); expect `memoryLimit ≈ 0.70 × ~0.95 GiB ≈ 700 MB`, `maxSingleShuffleLimit ≈ 175 MB`. Use the exact values from the reduce syslog line `MergerManager: memoryLimit=…`.

**B3b. Knobs.** Per job (`-D` on the command line, no restart): `mapreduce.reduce.shuffle.merge.percent ∈ {0.30, 0.50, 0.66, 0.90}` (0.30 > memory.limit.percent 0.25, so all valid). Regime knob: **P (fetch paced by maps)** `mapreduce.job.reduce.slowstart.completedmaps=0.05` and `mapreduce.job.running.map.limit=1` (one map at a time, so map outputs arrive slowly); **F (fetch at full speed)** `mapreduce.job.reduce.slowstart.completedmaps=1.0` (all outputs ready before the shuffle). Positive control: regime F, merge.percent 0.66, `mapreduce.reduce.shuffle.input.buffer.percent=0.35` vs default 0.70. Optional boundary: merge.percent 0.20 (< 0.25) → reduce attempt must fail with "Invalid configuration".

**B3c. Workload.** `teragen` 2 GB, then `terasort` with one reducer:
`hadoop jar share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar teragen -Ddfs.blocksize=16777216 -Dmapreduce.job.maps=8 20000000 /tg` (20,000,000 × 100 B = 2,000,000,000 B, 16 MiB blocks → ≈120 input splits).
`hadoop jar …examples-3.4.2.jar terasort -Dmapreduce.job.reduces=1 -Dmapreduce.reduce.shuffle.merge.percent=<p> <regime -D options> /tg /ts-<p>-<regime>` (delete `/ts-*` between runs: `hdfs dfs -rm -r -skipTrash /ts-*`).
Arithmetic: each map output ≈ 16.8 MB decompressed (167,772 records × ~102 B in IFile), well under `maxSingleShuffleLimit ≈ 175 MB`, so all go in memory; total ≈ 2.0 GB ≈ 3 × `memoryLimit`, so every threshold (T ≈ 210–630 MB) is crossed several times (≈ 3–10 merges). Duration: a few minutes per run (regime P longer, ≈ 120 serial maps). 8 runs + 2 control runs.

**B3d. Observables and instruments.**
- Reduce container syslog, `/mydata/<run>/nm-logs/<appId>/<container>_…_000…/syslog` of the reduce container (or `yarn logs -applicationId <id>` if aggregation enabled): `MergerManager: memoryLimit=…, maxSingleShuffleLimit=…, mergeThreshold=…`; every `closeInMemoryFile -> map-output of size: S, …, commitMemory -> C, usedMemory ->U` (C printed before adding S); every `Starting inMemoryMerger's merge since commitMemory=C > mergeThreshold=T. Current usedMemory=U`; count of `MergeManager returned status WAIT`. From these: batch sizes at triggers, peak `usedMemory` (max U), WAIT count. Extract with `grep -o 'usedMemory ->[0-9]*' syslog | cut -d'>' -f2 | sort -n | tail -1` etc.
- Actual resource: reduce JVM heap. (a) GC log `gc.log` in the same container log dir: maximum heap occupancy **after** each young/full GC (live set upper bound) during the shuffle phase; (b) `jstat -gc <pid> 1000 > /mydata/<run>/jstat-<run>.txt` on the reduce YarnChild (`jps -l | grep YarnChild`; the reduce is the one with `_r_` in its `ps` args), sampled 1 s for the shuffle phase: OU+EU+S0U+S1U max. (c) `grep VmHWM /proc/<pid>/status` at the end of shuffle (RSS; weak, since the JVM may keep touched heap pages).
- Merge disk output: `du -sb /mydata/<run>/nm-local/usercache/*/appcache/<appId>/` sampled every 2 s and `ls` count of `*.merged` files (in-memory merge outputs carry `Task.MERGED_OUTPUT_PREFIX`).
- Shuffle end/time from the job counters (`mapred job -status <jobId>` or history UI) to tell the regimes apart.
Not observable directly: `commitMemory` between log lines (it is in the logs per commit, sufficient); exact heap attributable to shuffle buffers (live-set after GC minus the baseline before the shuffle is the proxy).

**B3e. Procedure.**
1. Format and start: `bin/hdfs namenode -format`, `sbin/start-dfs.sh`, `sbin/start-yarn.sh`; `jps` shows NameNode, DataNode, SecondaryNameNode, ResourceManager, NodeManager.
2. Run `teragen` once (B3c).
3. For each regime (P, F) and each p in {0.30, 0.50, 0.66, 0.90}: start `terasort`; when the reduce YarnChild appears, start `jstat` (loop: `while ! pid=$(jps -m | awk '/YarnChild.*_r_/{print $1}'); do sleep 1; done` — if `jps -m` lacks the attempt id, use `ps -ef | grep 'attempt_.*_r_'`); after completion stop `jstat`, copy the reduce container's `syslog` and `gc.log` into `/mydata/<run>/results/<regime>-<p>/`, extract the B3d numbers.
4. Control runs (regime F, p = 0.66, input.buffer.percent 0.35 and 0.70).
5. Optional boundary run p = 0.20: expect the reduce attempts to fail with "Invalid configuration: maxSingleShuffleLimit should be less than mergeThreshold".
6. Tabulate per run: L, T, number of merges, min/max batch at trigger, peak `usedMemory`, WAITs, peak live heap after GC, number/size of merged files.
7. Cleanup (B4).

**B3f. Predictions.** Let L, T, s from the logs (L ≈ 700 MB, s ≈ 16.8 MB).
- All runs: every trigger's C (after adding S) in `[T, T + s)`; number of in-memory merges ≈ `2.0 GB / T` (±1); merged-file sizes ≈ T each; total bytes written by merges ≈ 2.0 GB minus what remains at the end, independent of p.
- Regime P: peak `usedMemory` ≈ T + a few s, rising with p (0.30 → ≈ 210 MB + …, 0.90 → ≈ 630 MB + …), always ≤ L + s; WAITs ≈ 0 for p ≤ 0.66; peak live heap after GC rises with p by roughly the same difference (≈ 400 MB between 0.30 and 0.90).
- Regime F: if fetch outruns merge, peak `usedMemory` ≈ L + ≤ s for all p ≥ the p at which `p/(1−p) ≥ merge rate / fetch rate`, WAIT count > 0, and peak live heap nearly flat across p; if merge keeps up even here, F looks like P. Either way peak `usedMemory ≤ L + maxSingleShuffleLimit`.
- Control (F, 0.66): input.buffer.percent 0.35 → L halves (≈ 350 MB) and peak `usedMemory`/live heap drop by ≈ 350 MB.
- Wrong if: triggers with C < T; peak `usedMemory` > L + maxSingleShuffleLimit; peak independent of p in regime P; peak tracks p exactly in regime F while WAITs occur.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Triggers at C ∈ [T, T+s), merges ≈ 2.0 GB / T | the check works as traced (claim i) |
| P: peak usedMemory and live heap rise with p; F: flat ≈ L with WAITs | trigger shapes memory only when merge keeps pace; cap is `memoryLimit` → supports a `negative` on "merge.percent caps memory" for loaded shuffles, `positive` only as a soft bound in paced shuffles |
| Both P and F: peak rises with p, no WAITs | usage follows merge.percent in practice (estimate → `positive`) |
| Both P and F: peak ≈ L regardless of p | usage does not follow merge.percent (estimate → `negative`) |
| Control: peak does not drop with input.buffer.percent 0.35 | instruments do not see the shuffle buffer: not confirmed |
| Peak usedMemory > L + maxSingleShuffleLimit | unknown bypass (e.g. memtomem enabled by accident): investigate |
| Heap live set rises with p but usedMemory does not (or vice versa) | accounting and real heap diverge; report both |

**B3h. Controls.** Same teragen input for all runs; one reducer; same heap; regime knobs kept identical across p; baseline heap taken before the first fetch (from gc.log before the first `closeInMemoryFile` timestamp); the input.buffer.percent control shows the instruments move when the known cap binds; `mapreduce.reduce.merge.memtomem.enabled` left at false (check job conf `job.xml`); compression of map output off (default `mapreduce.map.output.compress=false`) so decompressed sizes equal fetched sizes.

**B4. Risks and cleanup.** Unit tier: builds only in the local copy; test class added to the copy only; no daemons. Cluster tier: ≈ 2 GB HDFS + ≈ 2 GB map output + ≈ 2 GB reduce merges + 2 GB terasort output per run (delete outputs between runs) → keep ≥ 15 GB free on `/mydata`; never use shared storage. Ports: 9000, 9870, 9864-9867, 8088, 8030-8033, 8040-8042, 13562 (shuffle) — check free with `ss -ltn` first. Memory: NM 8 GB + daemons ≈ 5 GB → host needs ≥ 16 GB. Cleanup: `sbin/stop-yarn.sh`, `sbin/stop-dfs.sh`, (`bin/mapred --daemon stop historyserver` if started), kill any `jstat` loops, `jps` shows nothing of this run; then `rm -rf /mydata/<run>/{tmp,nn,dn,nm-local}` after copying results.

## C. Sources read

hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/MergeManagerImpl.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/MergeThread.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/InMemoryMapOutput.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/InMemoryReader.java (lines 135-150)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/Fetcher.java (lines 185-215, 530-560)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/LocalFetcher.java (grep)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/Shuffle.java (grep)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/ShuffleSchedulerImpl.java (grep)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/MapHost.java (grep)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (lines 505-545)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/task/reduce/TestMergeManager.java

## D. Stage-4 feedback

none yet
