# mapreduce.task.spill.files.count.limit — verification solution  <!-- file: cases/mapreduce.task.spill.files.count.limit-incrementNumSpills-spillFilesCountLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MapTask.java:2051`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java#L2051) (`if(spillFilesCountLimit != SPILL_FILES_COUNT_UNBOUNDED_LIMIT_VALUE && numSpills > spillFilesCountLimit)`, lines 2051-2052), in `MapTask.MapOutputBuffer.incrementNumSpills()` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive`. The key caps the number of map-side spill files one map task attempt writes to the NodeManager local dirs. Each spill file is a disk-significant object (about `io.sort.mb × spill.percent` of serialized map output). When the count passes the limit the attempt fails, so a failing attempt leaves at most `L+1` spill files on disk, and the spill bytes it can write are bounded by about `(L+1) × S`, where `S` is the size of one spill. The cap is indirect: it counts files, not bytes (see A3 bypasses). |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

Paths below are abbreviated:
- `core/` = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/`.
- `app/` = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/`.
- `MapTask.java` = `core/mapred/MapTask.java`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `mapreduce.task.spill.files.count.limit`.
- **Kind:** configuration key, per job.
- **First declared:** as the string constant `MRJobConfig.SPILL_FILES_COUNT_LIMIT` at [`MRJobConfig.java:326`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L326).
- **Default entry:** `mapred-default.xml:65-72`, value `-1`, described as "Number of spill files that can be created by a MapTask. After breaching this, task will fail … -1 … no limit".
- **Unit:** a count of spill files per map task attempt.
- **Default and how it is derived:** the Java default is `SPILL_FILES_COUNT_LIMIT_DEFAULT = -1` (`MapTask.java:960`). The value that means "unbounded" is `SPILL_FILES_COUNT_UNBOUNDED_LIMIT_VALUE = -1` (`MapTask.java:961`). The two defaults agree. When `mapred-default.xml` is loaded (always, in a task JVM), its `-1` is what `job.getInt` sees.
- **Read where:** `MapOutputBuffer.init` reads it with `job.getInt(JobContext.SPILL_FILES_COUNT_LIMIT, SPILL_FILES_COUNT_LIMIT_DEFAULT)` (`MapTask.java:990-991`). `JobContext` extends `MRJobConfig` (`core/mapreduce/JobContext.java:39`). Any negative value other than `-1` makes `init` throw `IOException("Invalid value …")` (`MapTask.java:996-1000`).
- **How it is set:**
  - in `mapred-site.xml`, for all jobs submitted with that client configuration;
  - per job, with `-Dmapreduce.task.spill.files.count.limit=N` on a `Tool` command line or `conf.setInt` before submission.
- **Restart:** none. The value travels in `job.xml` and is read when each map task's `MapOutputBuffer` is initialized.
- **Read by:** the map task JVM (`YarnChild`), or the local job runner. No daemon reads it.
- **Other sources that shape the bound:** spill size is set by `mapreduce.task.io.sort.mb` (`MRJobConfig.java:321`, default 100) and `mapreduce.map.sort.spill.percent` (`MRJobConfig.java:414`, default 0.80).

**A2. What it caps.**
- **Resource:** local disk under the NodeManager local dirs, through `mapreduce.cluster.local.dir`.
  - Under YARN, `YarnChild` sets `mapreduce.cluster.local.dir` to the container's `LOCAL_DIRS` (`app/mapred/YarnChild.java:279-280`), which are `<yarn.nodemanager.local-dirs>/usercache/<user>/appcache/<appId>`.
  - YARN spill file names: `<attemptId>_spill_<N>.out` (`app/mapred/YarnOutputFiles.java:45`, `:154-158`).
  - Local-runner and unit spill file names: `output/spill<N>.out` (`core/mapred/MROutputFiles.java:130`).
- **Quantity compared with the limit:** `numSpills`, the number of spill files this `MapOutputBuffer` has written (`MapTask.java:937`). It is incremented once per completed spill file.
- **Bytes on disk:** not compared at all. The byte bound follows from the count times the size of each spill.

**A3. Mechanism.**
1. `init` reads the limit and validates it (`MapTask.java:990-1000`). It sizes the sort buffer as `kvbuffer = byte[sortmb<<20]` (`:1009-1011`). The spill trigger is `softLimit = kvbuffer.length * spillper` (`:1021`).
2. `collect` serializes records into `kvbuffer`. When data plus 16-byte metadata (`METASIZE`, `:928`) use up `softLimit`, `startSpill()` signals the `SpillThread` (`:1601-1614`, `:1552-1586`).
3. `SpillThread` runs `sortAndSpill()` (`:1566`). That method:
   - creates spill file `numSpills` via `mapOutputFile.getSpillFileForWrite(numSpills, size)` (`:1627-1629`);
   - writes every partition's sorted records to it (`:1640-1691`);
   - writes or caches the spill index (`:1698-1709`);
   - logs "Finished spill N" and calls `incrementNumSpills()` (`:1710-1711`).
4. A record too large for the buffer goes to `spillSingleRecord` (`:1206-1208`, `:1725-1787`). It writes a separate spill file and also calls `incrementNumSpills()` (`:1787`).
5. The final `flush()` spills what is left with `sortAndSpill()` on the map thread (`:1516`), then calls `mergeParts()` (`:1538`).
6. The check, in `incrementNumSpills()` (`:2049-2057`):
   - `++numSpills` (`:2050`);
   - then [`if(spillFilesCountLimit != SPILL_FILES_COUNT_UNBOUNDED_LIMIT_VALUE && numSpills > spillFilesCountLimit)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java#L2051-L2052) throws `IOException("Too many spill files got created, control it with mapreduce.task.spill.files.count.limit, current value: L, current spill count: n")`.
7. **Outcomes.**
   - **False:** nothing happens, and spilling continues.
   - **True, raised on the `SpillThread`:** the exception is stored in `sortSpillException` (`:1567-1568`). The next `collect()` or `flush()` calls `checkSpillException()` (`:1110`, `:1498`, `:1588-1598`) and throws `IOException("Spill failed", …)`. That fails `map()`. `YarnChild` catches it (`app/mapred/YarnChild.java:187`, `reportError` `:212`, `:235-251`) and the attempt is FAILED, then retried up to `mapreduce.map.maxattempts` (default 4).
   - **True, raised in `flush()`:** the exception propagates directly.
   - **In both cases** `mergeParts()` never runs, so no `file.out` is written. The spill files already written stay in the app-cache dir until the NodeManager removes the application's local dirs (after `yarn.nodemanager.delete.debug-delay-sec`, default 0).
8. **Overshoot.** The check runs after the file is closed, so a failing attempt leaves exactly `L+1` spill files.
9. **Bypasses.** The count does not bound bytes:
   - **(a) `spillSingleRecord`:** a spill holding one huge record can be any size (`:1725-1787`).
   - **(b) Buffer settings:** the size of each spill scales with `io.sort.mb × spill.percent` (up to 2047 MB, `:1001-1004`). Compression and a combiner shrink it.
   - **(c) Final output:** a successful attempt with `numSpills ≤ L` also writes the merged `file.out`, about the sum of the spills. The spills are deleted only after the merge (`:2015-2017`), so peak usage is about 2× the map output.
   - **(d) Intermediate merge files:** `Merger.merge` writes these when `numSpills > mapreduce.task.io.sort.factor` (default 10, `:1967-1975`). They are not counted.
   - **(e) Map-only jobs:** with 0 reduces, `DirectMapOutputCollector` is used (`:455-457`, `:814`) and nothing is checked.
   - **(f) Replacement collectors:** a different `mapreduce.job.map.output.collector.class` (for example a native collector) bypasses the check.
   - **(g) Scope:** the limit applies per attempt. Concurrent maps on a node, and retries, multiply the usage.

**A4. Other consumers.** Other users of the same NodeManager local dirs, none governed by this key:
- reduce-side shuffle on-disk segments and merges (`MergeManagerImpl`);
- localized resources (`filecache`, `usercache/<user>/filecache`);
- the job jar and `job.xml` copies;
- container logs if `yarn.nodemanager.log-dirs` shares the disk;
- HDFS DataNode volumes on the same disk.

Related caps that act on bytes instead of counts:
- `mapreduce.job.local-fs.single-disk-limit.bytes` (`mapred-default.xml:75`, read in `core/mapred/Task.java:768-775`);
- `mapreduce.task.local-fs.write-limit.bytes` (`mapred-default.xml:2134`);
- the NodeManager disk health checker.

**A5. Evidence beyond the source.**
- MAPREDUCE-7457, "Limit number of spill files getting created" (https://issues.apache.org/jira/browse/MAPREDUCE-7457). The issue says rogue applications that wrote large amounts of spill data filled node disks, and asks to fail tasks that create too many spill files. I found it through a search result (mail-archive copy: https://www.mail-archive.com/mapreduce-issues@hadoop.apache.org/msg96469.html). The ticket text I saw does not name the key, so the link between the issue and this key is inferred from the matching title and behavior.
- The Tez twin, TEZ-4518 (https://issues.apache.org/jira/browse/TEZ-4518).
- Existing tests in `hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/TestMapTask.java`:
  - `testSpillFilesCountLimitInvalidValue` (`:105-128`) checks that `-2` is rejected;
  - `testSpillFilesCountBreach` (`:130-170`) sets `numSpills = 2`, limit 2, and calls `incrementNumSpills` by reflection. It checks only the message and writes no data.

## B. Verification solution

**B1. Claim under test.** With `mapreduce.task.spill.files.count.limit = L ≥ 0`, a map task attempt whose sort-and-spill output would need more than `L` spill files fails after writing exactly `L+1` spill files and no merged `file.out`. Its local-disk spill bytes are then about `(L+1) × S` (`S` = bytes per spill) and grow linearly with `L`. With `L = -1` the same workload writes all `N` spills plus `file.out` (peak about `2 × N × S`).

### B2. Unit tier

**B2a. Environment and build.**
- **Setup:** Linux, JDK 8, Maven 3.3+. Work in a private copy of the tag on local disk (for example `cp -a <tag copy> $WORK/hadoop-3.4.2`), never in the shared tree.
- **Build:** `cd $WORK/hadoop-3.4.2 && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests -Dmaven.javadoc.skip=true`.
- **Test source:** new file `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/TestSpillCountDisk.java`, in package `org.apache.hadoop.mapred` so it can read the package-private `MapOutputBuffer.numSpills`.
- **JVM:** the surefire default heap is enough (the sort buffer is 1 MiB).
- **Data directory:** set `-Dtest.build.data=$WORK/unit-data` (local disk, at least 200 MB free).

**B2b. Knobs.**
- **Varied:** `mapreduce.task.spill.files.count.limit` ∈ {`-1`, `0`, `2`, `5`, `10`}.
  - `-1` is the unbounded control.
  - `0` is the edge case: the first spill already breaches.
  - `2`, `5` and `10` give a linear series below the unbounded spill count `N ≈ 48`.
- **Fixed:**
  - `mapreduce.task.io.sort.mb = 1`, so spills are small and many;
  - `mapreduce.map.sort.spill.percent = 0.8` (default);
  - `mapreduce.task.io.sort.factor = 100`, so there are no intermediate merge files in the control;
  - `mapreduce.map.output.compress = false`;
  - no combiner;
  - `JobConf.setNumReduceTasks(1)`.
- **How set:** all on the `JobConf` in the test (`conf.setInt(MRJobConfig.SPILL_FILES_COUNT_LIMIT, L)`). Each limit uses a fresh local dir `testRoot/L<value>` (`conf.set(MRConfig.LOCAL_DIR, …)`).

**B2c. Workload.**
- **Records:** 40,000 records, collected with `mob.collect(new Text(10-char key), new Text(990-char value), 0)`. The key/value classes are set with `conf.setMapOutputKeyClass(Text.class)` and `setMapOutputValueClass(Text.class)`. Use random keys from a seeded `Random` so the sort does real work.
- **Per-record size:** serialized key 11 B plus value 992 B makes 1,003 B of data. With 16 B of metadata, each record costs about 1,019 B of buffer.
- **Spill size:** `softLimit = 0.8 × 1,048,576 = 838,860 B`, so a spill holds about 823 records. That is about 0.83 MB of IFile data (each record adds 2 B of vint lengths, plus a 4-byte checksum per segment).
- **Total:** 40,000 records ≈ 40 MB of map output, so `N ≈ 48` spills with no limit. Every finite `L` in B2b is well below `N`, so the limit is reached and passed.
- **Mock setup:** copy `TestMapTask.testShufflePermissions` (`TestMapTask.java:75-102`):
  - `MROutputFiles` as the `MapOutputFile`;
  - a mocked `MapTask` returning it, a `TaskAttemptID` and a `Progress`;
  - a mocked `TaskReporter` whose `getCounter` returns `new Counters.Counter()`;
  - `mob.init(ctx)`.
- **Per run:**
  1. Collect in a loop, catching `IOException`.
  2. If no exception, call `mob.flush()`. A finite limit can also be breached at `flush()`.
  3. Record the results (B2d).

**B2d. Observables and instruments.**
- **Primary, the check's own operand:** `mob.numSpills` after the run, and the exception message (it carries `current spill count`).
- **Disk:**
  - list `<localdir>/output/` and count `spill*.out` files;
  - sum their sizes (`java.io.File.length()`);
  - record the size of `output/file.out` (present only in a successful run);
  - log the per-spill sizes to get `S`.
- **Control peak:** in the `-1` run, the spills are deleted at the end of `mergeParts`. Record the sum of spill sizes just before calling `flush()` (spill thread idle; `numSpills` read under no contention after `spillDone`). Also run a variant that calls `flush()` with a background sampler thread listing `output/` every 50 ms, to catch the peak `spills + file.out`.
- **Also note:** the record index at which `collect` threw, and the elapsed time.
- **Not directly observable:** bytes written for a spill that was in progress when the thread died. This cannot happen here, because the check runs after the file is closed.

**B2e. Procedure.**
1. Write `TestSpillCountDisk` with one `@Test` that loops over the limits in B2b. For each limit:
   - (a) make a fresh local dir;
   - (b) build the `JobConf` and `MapOutputBuffer`;
   - (c) run the workload;
   - (d) print one line: `L, threw(Y/N), where(collect/flush), numSpills, spillFiles, spillBytes, fileOutBytes, peakBytes, S_min/S_max`;
   - (e) `FileUtil.fullyDelete` the dir.

   After a failure the spill thread is a daemon (`MapTask.java:1069`) blocked in `spillReady.await()`. Leave it or interrupt it through reflection on `spillThread`.
2. Run: `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestSpillCountDisk -Dtest.build.data=$WORK/unit-data`.
3. Read the printed table from `target/surefire-reports/org.apache.hadoop.mapred.TestSpillCountDisk-output.txt`.
4. As a sanity check, also run the existing `-Dtest=TestMapTask`.

**B2f. Predictions.**

| L | Threw | numSpills | spill files on disk | spill bytes | file.out |
|---|---|---|---|---|---|
| -1 | no | N ≈ 48 (40-56) | 0 after flush | ≈ 40 MB before flush; peak ≈ 80 MB during merge | ≈ 40 MB |
| 0 | yes, "Spill failed" from `collect` (cause: "Too many spill files … current value: 0, current spill count: 1") | 1 | 1 | ≈ S ≈ 0.83 MB | absent |
| 2 | yes | 3 | 3 | ≈ 3S ≈ 2.5 MB | absent |
| 5 | yes | 6 | 6 | ≈ 6S ≈ 5 MB | absent |
| 10 | yes | 11 | 11 | ≈ 11S ≈ 9 MB | absent |

Spill bytes at failure should equal `(L+1) × S` within one spill's variation (±10%). Every per-spill size `S` should lie within ±10% of `0.8 × io.sort.mb` worth of data, minus metadata (≈ 0.83 MB).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Finite L: failure with exactly L+1 spill files, bytes ≈ (L+1)·S, no `file.out`; L=-1: N spills, `file.out` present | claim confirmed: the count bounds spill-file disk usage |
| Finite L: more than L+1 spill files, or spill bytes much larger than (L+1)·S | claim refuted: the check does not bound files/bytes as traced |
| Finite L < N but the run succeeds with `file.out` | claim refuted (check not reached; for example the value was not read) |
| L=-1 control also fails, or N ≤ 10 | workload did not exercise the boundary: not confirmed; enlarge the records or reduce `io.sort.mb` |
| Spill bytes do not grow with L (flat across 2, 5, 10) | the count-to-bytes link is broken: refutes the disk part of the claim |

**B2h. Controls.**
- The `L=-1` run uses the same data and seed, and shows that the workload really produces N > 10 spills, and how many bytes it writes when uncapped.
- `L = N + 10` (for example 60) must behave like `-1`, which shows the limit only acts when reached.
- Fixed seed and fixed record sizes keep `S` the same across runs.
- `io.sort.factor = 100` removes intermediate merge files from the control.
- Compression and combiner are off, so the spill size is not data-dependent.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, pseudo-distributed, JDK 8 (or 11 to run), at least 4 cores, 8 GB RAM, and at least 5 GB free on a local disk `$RUN` (for example `/mydata/<user>/o46`).
- **Build:** in a private copy of the tag, `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop`.
- **Daemons:** NameNode, DataNode, ResourceManager, NodeManager. The JobHistory server is optional.
- **`hadoop-env.sh`:** `HADOOP_HEAPSIZE_MAX=1g`, `HADOOP_LOG_DIR=$RUN/logs`.
- **`core-site.xml`:** `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$RUN/tmp`.
- **`hdfs-site.xml`:**
  - `dfs.replication=1`;
  - `dfs.namenode.name.dir=$RUN/nn`;
  - `dfs.datanode.data.dir=$RUN/dn`.
- **`yarn-site.xml`:**
  - `yarn.nodemanager.aux-services=mapreduce_shuffle`;
  - `yarn.nodemanager.local-dirs=$RUN/nm-local` (a single dir, so all spills are in one place);
  - `yarn.nodemanager.log-dirs=$RUN/nm-logs`;
  - `yarn.nodemanager.resource.memory-mb=4096`;
  - `yarn.nodemanager.delete.debug-delay-sec=600`, which keeps the app-cache dir after the job so the files left behind can be counted;
  - `yarn.nodemanager.vmem-check-enabled=false`.
- **`mapred-site.xml`:**
  - `mapreduce.framework.name=yarn`;
  - `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$RUN/hadoop`.
- **Start:** `hdfs namenode -format`, `start-dfs.sh`, `start-yarn.sh`.

**B3b. Knobs.**
- **Varied, per job with `-D`:** `mapreduce.task.spill.files.count.limit` ∈ {`-1`, `4`, `8`, `16`, `64`}. No restart is needed.
  - `-1` is the unbounded control.
  - `4`, `8` and `16` are below the unbounded count `N ≈ 28`.
  - `64` is above `N`, so the limit is not binding.
- **Fixed per job:**
  - `mapreduce.task.io.sort.mb=10`;
  - `mapreduce.task.io.sort.factor=100`;
  - `mapreduce.map.output.compress=false`;
  - `mapreduce.map.maxattempts=1`, so one attempt and one set of files;
  - `mapreduce.job.reduces=1`;
  - `mapreduce.input.fileinputformat.split.minsize=268435456`, so the whole input goes to one map.

**B3c. Workload.**
- **Input:** `teragen` writes 2,000,000 rows (200 MB) as one file in one block:

  `hadoop jar $EX teragen -Dmapreduce.job.maps=1 -Ddfs.blocksize=268435456 2000000 /tin`

  `$EX` is `share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar`.
- **Job per limit:** `terasort` (Text key 10 B, Text value 90 B, so 102 B serialized plus 16 B metadata = 118 B of buffer per record).
- **Spill size:** `softLimit = 0.8 × 10 MiB = 8,388,608 B`, about 71,000 records per spill. Each spill file is about 7.4 MB (104 B per record in IFile).
- **Total:** 2,000,000 records gives `N ≈ 28` spills and a merged `file.out` of about 208 MB. The limits 4, 8 and 16 are reached partway through the map.
- **Duration:** each job takes about 1-3 minutes.

**B3d. Observables and instruments.**
- **Disk sampler**, started before each job and stopped after it:

  `while :; do t=$(date +%s.%N); find $RUN/nm-local/usercache -name '*_spill_*.out' -printf '%s\n' 2>/dev/null | awk -v t=$t '{s+=$1;n++} END{print t, n+0, s+0}'; sleep 0.2; done > $RUN/sample-L<value>.txt`

  It records the number of spill files and the total spill bytes over time. A second column set does the same for `file.out` (`-path '*/output/*' -name file.out`).
  - Peak spill bytes = max of column 3.
  - Peak total = max over time of (spill + `file.out`).
- **Post-run:** because of the 600 s debug delay, the app-cache dir survives the job. Count and list the files left behind: `find $RUN/nm-local/usercache/*/appcache/<appId> -name '*_spill_*.out' -printf '%f %s\n'`.
- **Job outcome:** read the job status and the map attempt diagnostics with `mapred job -status <jobId>`, and from the attempt's `syslog` under `$RUN/nm-logs/<appId>/<containerId>/`. Grep the syslog for:
  - `Too many spill files got created … current value: L, current spill count: L+1`;
  - `Finished spill k`.
- **Counters (successful runs):** `SPILLED_RECORDS`, `MAP_OUTPUT_MATERIALIZED_BYTES`.
- **Not observable:** writes in flight between 0.2 s samples. Peaks between samples are covered by the file sizes left behind (failure runs) and by the `file.out` size (control).

**B3e. Procedure.**
1. Build and unpack, write the configuration, format the NameNode and start the daemons. Check with `jps`.
2. Run `teragen` (B3c) and check `hdfs dfs -du -s /tin` ≈ 200,000,000 B.
3. For each `L` in -1, 64, 4, 8, 16:
   1. Start the sampler.
   2. Run:

      ```
      hadoop jar $EX terasort -Dmapreduce.task.spill.files.count.limit=L -Dmapreduce.task.io.sort.mb=10 \
        -Dmapreduce.task.io.sort.factor=100 -Dmapreduce.map.output.compress=false -Dmapreduce.map.maxattempts=1 \
        -Dmapreduce.job.reduces=1 -Dmapreduce.input.fileinputformat.split.minsize=268435456 /tin /tout-L
      ```

   3. Stop the sampler.
   4. Record the job state, the post-run file listing and the syslog lines.
   5. Run `hdfs dfs -rm -r -skipTrash /tout-L`.
   6. Wait for, or manually remove, the app-cache dir before the next run so samples do not mix. Alternatively, filter the sampler by appId.
4. Stop the daemons (B4).

**B3f. Predictions.**

| L | Job | spill files at end of map | peak spill bytes | `file.out` |
|---|---|---|---|---|
| -1 | SUCCEEDED | N ≈ 28 (24-32), all deleted after merge | ≈ N·S ≈ 208 MB; peak total ≈ 2× ≈ 416 MB during merge | ≈ 208 MB |
| 64 | SUCCEEDED, same as -1 | same as -1 | same as -1 | same |
| 4 | FAILED (map attempt "Too many spill files … current value: 4, current spill count: 5") | 5 left behind | ≈ 5·S ≈ 37 MB | absent |
| 8 | FAILED | 9 | ≈ 9·S ≈ 67 MB | absent |
| 16 | FAILED | 17 | ≈ 17·S ≈ 126 MB | absent |

Relation: for finite `L < N`, peak spill bytes = `(L+1) × S` (±10%), where `S` is the mean spill size measured in the `-1` run. The failure comes after `L+1` "Finished spill" log lines.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| L=4/8/16: failed map, L+1 spill files, bytes ≈ (L+1)·S, no `file.out`; -1 and 64 succeed with ≈ 28 spills and `file.out` | claim confirmed: the count caps local spill disk use per attempt |
| A finite L < N job succeeds, or more than L+1 spill files are present | claim refuted |
| Peak spill bytes does not scale with L+1 | the count does not translate into bytes as predicted: refutes the disk part |
| Control (-1) has N ≤ 16 or does not reach ≈ 200 MB | workload too small; boundary not exercised: not confirmed |
| Two map tasks ran (split not honoured) | invalid run; fix `split.minsize`/blocksize and rerun |

**B3h. Controls.**
- The `-1` and `64` runs on the same input show that the workload needs N > 16 spills and how much disk it uses uncapped. `64` also shows the key is inert when not reached.
- `maxattempts=1` removes retries, which would multiply the files.
- One local dir and one map task tie the files to one attempt.
- Compression off and `io.sort.factor=100` remove data-dependent spill sizes and intermediate merge files.
- The `syslog` message with the exact `current value` confirms that the failure came from this check and not from disk-full or memory.

**B4. Risks and cleanup.**
- **Disk:** the unit tier uses less than 100 MB under `$WORK/unit-data`. The cluster tier uses about 0.2 GB in HDFS plus up to about 0.45 GB of spills and merge output per run, all under `$RUN` on local disk. Never point any data or log directory at shared storage.
- **Ports:** NameNode 9000/9870, RM 8088, NM 8042, shuffle 13562. Check that they are free beforehand.
- **Cleanup:**
  - `stop-yarn.sh`;
  - `stop-dfs.sh`;
  - `mapred --daemon stop historyserver` if started;
  - kill the sampler loops;
  - `jps` must show no NameNode/DataNode/ResourceManager/NodeManager/YarnChild/MRAppMaster;
  - `rm -rf $RUN/nm-local $RUN/nm-logs $RUN/tmp $RUN/nn $RUN/dn` when done.
- The 600 s debug delay keeps app-cache dirs on disk until the NodeManager deletes them, or until they are removed by hand.
- In the unit tier, failed buffers leave daemon spill threads that end with the test JVM.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java (lines 300-460, 760-830, 864-1110, 1195-1215, 1485-1800, 1855-2060)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (lines 321-326, 414)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobContext.java (line 39)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (lines 41-92, 187, 654, 2134)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MROutputFiles.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapOutputFile.java (line 44)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Task.java (lines 768-775)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/TestMapTask.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/YarnOutputFiles.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/YarnChild.java (lines 187-251, 279-342)
- hadoop-mapreduce-project/hadoop-mapreduce-examples/src/main/java/org/apache/hadoop/examples/RandomWriter.java, terasort/TeraGen.java, terasort/TeraSort.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml (yarn.nodemanager.delete.debug-delay-sec)
- https://issues.apache.org/jira/browse/MAPREDUCE-7457 (via search result and https://www.mail-archive.com/mapreduce-issues@hadoop.apache.org/msg96469.html)
- https://issues.apache.org/jira/browse/TEZ-4518 (search result)

## D. Stage-4 feedback

none yet
