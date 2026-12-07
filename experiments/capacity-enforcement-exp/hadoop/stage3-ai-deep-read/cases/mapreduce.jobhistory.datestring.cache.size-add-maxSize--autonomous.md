# mapreduce.jobhistory.datestring.cache.size — verification solution  <!-- file: cases/mapreduce.jobhistory.datestring.cache.size-add-maxSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HistoryFileManager.java:117`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/HistoryFileManager.java#L117) — `if (cache.size() > maxSize)` in `SerialNumberIndex.add(String, String)` (nested class `HistoryFileManager.SerialNumberIndex`) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive` — the check strictly bounds the number of keys of the JobHistory server's on-heap serial-number index (`TreeMap<String, Set<String>>`) to `maxSize`, evicting the smallest key on every overflow, so the index's heap (roughly 0.25–0.3 KB per key, tens of MB at the 200000 default) follows the key. Caveats: it does not bound the per-key date sets, and an eviction that hits the key just inserted throws an NPE (A3). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `mapreduce.jobhistory.datestring.cache.size` (configuration key). Declared as
  `JHAdminConfig.MR_HISTORY_DATESTRING_CACHE_SIZE = MR_HISTORY_PREFIX + "datestring.cache.size"`
  at [`JHAdminConfig.java:79-80`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/JHAdminConfig.java#L79-L80),
  with `MR_HISTORY_PREFIX = "mapreduce.jobhistory."` (`JHAdminConfig.java:33`) and the Java default
  `DEFAULT_MR_HISTORY_DATESTRING_CACHE_SIZE = 200000` (`JHAdminConfig.java:81`).
- `mapred-default.xml` entry: `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml:1933-1938`,
  value `200000`, description "Size of the date string cache. Effects the number of directories
  which will be scanned to find a job." The Java constant and the XML value agree (200000); with
  `mapred-default.xml` loaded (JobConf/JHS configuration) the XML value is the one read, but it is
  the same number.
- Unit: number of distinct **serial-number keys** (a serial key is the first 6 digits of the
  9-digit zero-padded job sequence number, i.e. `jobId.getId() / 1000`; `JobHistoryUtils.java:111`,
  `JobHistoryUtils.java:384-388`, `HistoryFileManager.java:590-593`). Not bytes.
- How set: `mapred-site.xml` read by the JobHistory server (a JVM `-D` in
  `MAPRED_HISTORYSERVER_OPTS` is a system property, not a Hadoop configuration value, so use
  `mapred-site.xml`); in-process users can `conf.setInt`. Read once in `HistoryFileManager.serviceInit`
  (`HistoryFileManager.java:611-613`); the field is never re-assigned, and `mapred hsadmin`
  has no refresh for it (only `-refreshAdminAcls`, `-refreshLoadedJobCache`,
  `-refreshJobRetentionSettings`, ... in `HSAdmin.java:78-82`), so a change needs a JHS restart.
- Reader: the MapReduce JobHistory server (`JobHistory.serviceInit` → `HistoryFileManager.init`,
  `JobHistory.java:96-99`). Also any in-process user of `HistoryFileManager` (tests).

**A2. What it caps.** JobHistory-server heap held by `HistoryFileManager.serialNumberIndex`
(`HistoryFileManager.java:546`), a `TreeMap<String, Set<String>>` mapping a 6-digit serial
directory name to the set of `yyyy/mm/dd` date directories that contain that serial
(`HistoryFileManager.java:105-111`). The quantity compared is `cache.size()` — the number of
distinct serial keys — against `maxSize`. Per key (64-bit JVM, compressed oops, JDK 8): TreeMap
entry ~40 B, key `String` ~56 B (from `Path.getName()`, not interned), `HashSet` 16 B +
`HashMap` 48 B + table of 16 slots ~80 B + one `HashMap.Node` ~32 B per date; the date strings
are interned (`JobHistoryUtils.java:398`, `:441`) and shared. ≈ 270 B per key with one date, i.e.
≈ 54 MB at the 200000 default, ≈ 27 MB at 100000. The index exists so `scanOldDirsForJob` can
find the done-dir directories of a job that is not in the job-list cache
(`HistoryFileManager.java:1049-1067`, called from `getFileInfo` at `:1088`).

**A3. Mechanism.**
1. `serviceInit` builds `new SerialNumberIndex(conf.getInt(MR_HISTORY_DATESTRING_CACHE_SIZE, 200000))`
   (`HistoryFileManager.java:611-613`; constructor stores `maxSize`, `:109-112`).
2. Keys are added in two places, both via `addDirectoryToSerialNumberIndex` (`:831-849`), which
   parses the serial part (`Path.getName()`) and date part (`getTimestampPartFromPath`) and calls
   `serialNumberIndex.add(serialPart, timestampPart)` (`:847`):
   - at startup, `initExisting()` (`:784-793`, called from `JobHistory.serviceInit`,
     `JobHistory.java:99`) globs every `done/*/*/*/*` directory (`findTimestampedDirectories`,
     `:905-909`, tail `"/*/*/*"` from `JobHistoryUtils.java:445-449`), sorts them by path, and
     adds each one;
   - at runtime, `HistoryFileInfo.moveToDone()` adds the target directory of each finished job
     before moving it (`:439-440`).
3. `SerialNumberIndex.add` (synchronized, `:114-128`): if the serial key is new, it is put with
   an empty `HashSet`; then the check
   [`if (cache.size() > maxSize)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/HistoryFileManager.java#L117)
   — when true, it logs an ERROR "Dropping <key> from the SerialNumberIndex ..." and removes
   `cache.firstKey()`, the lexicographically smallest serial (`:118-123`). When false nothing is
   evicted. Then the date string is added to that key's set (`:126-127`).
4. Because `add` is synchronized, adds at most one key and removes one when over, after every
   `add` the key count is ≤ `maxSize` (strict `>`: `maxSize` keys are kept). `remove`
   (`:130-138`, called by the cleaner at `:1217`) only shrinks it.
5. Outcome at the limit: the smallest serial is forgotten; `scanOldDirsForJob` then returns
   `null` for jobs in that serial bucket (`:1052-1054`), so they are no longer findable unless in
   the job-list cache. No overshoot of the key count.
6. Edge/bypass paths:
   - **Self-eviction NPE.** If the new key is itself the smallest key, it is the one removed at
     `:123`, and `cache.get(serialPart)` at `:126` returns `null` → `NullPointerException` at
     `:127`. The key count still stays ≤ `maxSize`. At runtime this happens when a job with a low
     sequence number (for example after an RM restart, serial `000000`) finishes while the index is
     full of higher serials; the `Throwable` is caught in `moveToDone` (`:459-461`), logged as
     "Error while trying to move a job to done", and the job is marked `MOVE_FAILED` (stays in the
     intermediate directory). At startup an NPE would propagate out of `initExisting` and fail
     `JobHistory.serviceInit` (only `IOException` is caught at `JobHistory.java:100`), but the
     sorted insertion order (`:789`) normally makes each new key larger than the evicted ones.
     With `maxSize <= 0` every new key is evicted on insertion and every `add` of a new key NPEs.
   - **Per-key sets are not bounded.** A key's `HashSet` grows by one date for every day that
     serial directory exists; bounded only by retention (`mapreduce.jobhistory.max-age-ms`, the
     cleaner removing dirs via `remove`, `:1217`), not by this key.
   - The natural key space is at most 10^6 (6 digits) while job numbers stay below 10^9, so caps
     ≥ 10^6 never bind.

**A4. Other consumers.** In the same JHS heap, outside this cap: the job-list cache
(`mapreduce.jobhistory.joblist.cache.size`, default 20000, `JobListCache`, `:203-310`), the
loaded-job cache (`CachedHistoryStorage`, `mapreduce.jobhistory.loadedjobs.cache.size` /
`loadedtasks.cache.size`), `existingDoneSubdirs` (`Set<Path>`, `:550`, grown by
`makeDoneSubdir`, `:1125-1145`), and the transient `List<FileStatus>` of all timestamped dirs
built at startup (`:786`), which is O(number of done dirs) regardless of this cap. On disk, each
eviction writes one ERROR log line (~200 B) to the JHS log.

**A5. Evidence beyond the source.** `mapred-default.xml:1933-1938` description only. No test in
`hadoop-mapreduce-client-hs/src/test` sets `datestring.cache.size` or inspects
`serialNumberIndex` (grep). No JIRA relied on.

## B. Verification solution

**B1. Claim under test.** The number of keys in the JobHistory server's `SerialNumberIndex`
never exceeds `mapreduce.jobhistory.datestring.cache.size`, so for N distinct serial
directories the index holds min(N, cap) keys and its heap is ≈ 270 B × min(N, cap); usage does
not follow N once N > cap.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the tree to local disk
(`rsync -a <tag-copy>/ /mydata/<run>/hadoop-src/`), never build in the shared copy. Module
`hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs`. New test file
`src/test/java/org/apache/hadoop/mapreduce/v2/hs/TestSerialNumberIndexCap.java` (package
`org.apache.hadoop.mapreduce.v2.hs`, JUnit 4 like `TestJobListCache.java:27`). Build:
`mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs -am install -DskipTests`;
run: `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs test -Dtest=TestSerialNumberIndexCap -DargLine="-Xmx1g"`.

> **Amendment A1 (2026-12-03, stage-4 audit; B2a, B2e — runbook only).** Node `pc72`, run folder
> `R=/mydata/jingsong-s4/mapreduce.jobhistory.datestring.cache.size-add-maxSize-run1`. Source: `copy-source.sh $R/src` (repository `systems/hadoop/source`, `git status` clean). Do **not** run
> `-am install` (it writes the shared `~/.m2`; every module is already there as `3.4.2`). In the module directory run
> `mvn -B -o test -Dtest=TestSerialNumberIndexCap -Dmaven-surefire-plugin.argLine="-Xmx1g -XX:+UseParallelGC"` (surefire
> ignores `-DargLine`); the test prints a `JVM` line (max heap, GC names, `java.version`) to confirm it. Test 1's directories go
> under `$R/unit-tmp/` (not the shared `/tmp`), recreated per cap and removed after the test. Read surefire counts, not the
> exit code. Test methods run in name order (`@FixMethodOrder(NAME_ASCENDING)`); a first method `t0` checks the instruments
> (A2) on known objects: 10,000 `new HashSet<String>()` must give ΔHashSet = 10,000 ± 10, and one ERROR line containing
> "from the SerialNumberIndex" sent to the `HistoryFileManager` logger must be counted once.

**B2b. Knobs.** `mapreduce.jobhistory.datestring.cache.size` set on a `Configuration`
(`conf.setInt`), values: 1000, 4999, 5000, 5001, 200000 (default) for test 1 (N = 5000, brackets
the boundary on both sides of the strict `>`); 25000, 100000, 200000, 1000000 for test 2
(N = 250000; 1000000 is the non-binding positive control).

**B2c. Workload.**
- Test 1 (full path through `initExisting`): local filesystem (`fs.defaultFS=file:///`),
  `mapreduce.jobhistory.done-dir=file:///tmp/o55-unit/done`,
  `mapreduce.jobhistory.intermediate-done-dir=file:///tmp/o55-unit/inter`. Before `init`, create
  N = 5000 empty directories `done/2026/12/03/%06d` for i = 1..5000 (`java.nio.file.Files.createDirectories`).
  Then `HistoryFileManager hfm = new HistoryFileManager(); hfm.init(conf); hfm.initExisting();`
  (package-private, same package). 5000 distinct serials vs cap 1000 → 4000 evictions.
- Test 2 (heap per key): get the class via
  `Class.forName("org.apache.hadoop.mapreduce.v2.hs.HistoryFileManager$SerialNumberIndex")`,
  `getDeclaredConstructor(int.class)` + `setAccessible(true)`, and `add(String,String)` by
  reflection. Call `add(String.format("%06d", i), "2026/12/03".intern())` for i = 1..250000.
- Test 3 (edge checks, cap 1000): after test-2-style fill with 000001..001000, call
  `add("000000","2026/12/03")` → expect `NullPointerException` (InvocationTargetException cause)
  and key count still 1000 without "000000". Then on a fresh index (cap 10), call
  `add("000005", d)` for 1000 distinct date strings `String.format("%04d/01/01", y)` → key count 1,
  that key's set size 1000 (cap does not bound values).

**B2d. Observables and instruments.** Read `serialNumberIndex` from `hfm` via
`HistoryFileManager.class.getDeclaredField("serialNumberIndex")` and its `cache` field
(`SortedMap`) via reflection: `size()`, `firstKey()`, `lastKey()`. Count of log lines containing
"from the SerialNumberIndex" (attach a log4j appender or grep the surefire output file
`target/surefire-reports/*-output.txt`). For test 2: heap used after
`System.gc()` ×3 + 200 ms sleep, via `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`,
taken before creating the index and after filling it, keeping a strong reference to the index.
Not observable directly: exact retained bytes (GC noise ~±5 MB).

> **Amendment A2 (2026-12-03, stage-4 audit; B2d instruments, before any reading).** (a) Drop lines are counted in-process by
> a log4j 1.x appender on the `org.apache.hadoop.mapreduce.v2.hs.HistoryFileManager` logger that counts events whose message
> contains "from the SerialNumberIndex" (reset per cap); a grep of the surefire output file is the cross-check. (b) Test 2's
> heap reading is the in-JVM class histogram of live objects (`com.sun.management:type=DiagnosticCommand`, operation
> `gcClassHistogram`, which forces a full GC like `jcmd GC.class_histogram`), not the `MemoryMXBean` used-heap delta, whose
> offsets in one shared JVM are several MB. Per cap a fresh index; the previous one is released before the baseline
> histogram; the second histogram is taken right after the fill with the index strongly referenced. Readings: ΔTotal bytes and
> Δ instances of `java.util.TreeMap$Entry` and `java.util.HashSet`. The `MemoryMXBean` delta is printed as well, informational
> only. Output lines start with `T0`, `T1`, `T2`, `T3a`, `T3b`.

**B2e. Procedure.**
1. Copy tree, write the test (three `@Test` methods; test 1 parameterised by a loop over caps,
   deleting and recreating `/tmp/o55-unit` per cap and `hfm.stop()` after each).
2. Build and run as in B2a; print one line per cap: `cap, N, size, firstKey, lastKey, dropLines`
   and for test 2 `cap, N, heapDeltaBytes, heapDelta/size`.
3. `rm -rf /tmp/o55-unit`.

**B2f. Predictions.**
- Test 1 (N = 5000): cap 1000 → size 1000, firstKey `004001`, lastKey `005000`, 4000 drop lines;
  cap 4999 → 4999, firstKey `000002`, 1 drop line; cap 5000 → 5000, 0 drops; cap 5001 and
  200000 → 5000, 0 drops.
- Test 2 (N = 250000): size = 25000 / 100000 / 200000 / 250000 for caps 25000 / 100000 /
  200000 / 1000000; heap delta ≈ 270 B × size (±30%): ≈ 7 MB / 27 MB / 54 MB / 68 MB; heap
  delta / size roughly constant across caps.
- Test 3: NPE, size stays 1000, `000000` absent; value set of the single key = 1000.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| size = min(N, cap) for every cap, drops = max(0, N − cap) | claim holds for the operand |
| size > cap for any cap < N | claim wrong: the check does not bound the index |
| heap delta ∝ min(N, cap), flat in N above cap, ~constant per key | heap follows the cap (claim holds for memory) |
| heap delta at cap 25000 ≈ heap delta at cap 1000000 | memory does not follow the key count (claim wrong for memory) |
| cap 1000000 heap delta does not rise above cap 200000 | positive control failed; the workload did not move heap enough — not confirmed |
| Test 3: no NPE / size 1001 | A3 edge analysis wrong (re-trace) |

> **Amendment A3 (2026-12-03, stage-4 audit; B2f, B2g made decidable, before any reading).** Items:
> - **U1** test 1, per cap exactly (size / firstKey / lastKey / drops): 1000 → 1000 / `004001` / `005000` / 4000;
>   4999 → 4999 / `000002` / `005000` / 1; 5000 → 5000 / `000001` / `005000` / 0; 5001 and 200000 → 5000 / `000001` / `005000` / 0.
> - **U2** test 2: size exactly 25000 / 100000 / 200000 / 250000; ΔTreeMap$Entry and ΔHashSet each within ±100 of size.
> - **U3** test 2: ΔTotal within [0.7 × 270 B × size − 1 MiB, 1.3 × 270 B × size + 1 MiB] for every cap.
> - **U4** ΔTotal / size: max / min across the four caps ≤ 1.3.
> - **U5** positive control: ΔTotal(1000000) ≥ 1.1 × ΔTotal(200000) and ΔTreeMap$Entry(1000000) ≥ 249,900.
> - **U6** test 3a: `NullPointerException` (cause of the reflective call), size 1000 after it, `000000` absent; test 3b: key
>   count 1, that key's set size 1000.
>
> Rows, first match wins (verdict — effect):
> - **UV0** Invalid — the test did not run (compile error, 0 tests), `t0` failed, or the `JVM` line differs from A1.
> - **UV1** Refuted — does not cap: size > cap for any cap < N (tests 1, 2, 3a), or ΔTreeMap$Entry at cap 25000 ≥ 0.9 × 250000.
> - **UV2** Not confirmed — undetermined: positive control U5 failed.
> - **UV3** Confirmed — caps: U1–U5 hold (U1's drops are the disallow-branch evidence). U6 is reported apart: if it holds, the
>   self-eviction NPE and the unbounded per-key date sets are confirmed caveats outside B1 (which is about the key count) and
>   the effect stays `caps`; if it fails without an overshoot, A3.6's edge analysis is wrong (feedback), the row stays.
> - **UV4** Not confirmed — undetermined: U1, U2 and U5 hold, U3 or U4 missed (counts follow the cap, heap band missed).
> - **UV5** Not confirmed — undetermined: any other combination.

**B2h. Controls.** Non-binding cap (5001, 200000, 1000000) with the same N shows the workload
does reach N keys. The boundary values 4999/5000/5001 test the strict `>`. Heap baseline taken
in the same JVM right before filling; three GCs before each reading.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: NameNode, DataNode,
JobHistory server (ResourceManager + NodeManager only for step 9). Build a distribution from the
local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack
`hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. JDK 8. Base directory
`/mydata/<run>/` on local disk with ≥ 5 GB free.
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:<nnport>` (pick a free port, check `ss -ltn`),
  `hadoop.tmp.dir=/mydata/<run>/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=/mydata/<run>/nn`,
  `dfs.datanode.data.dir=/mydata/<run>/dn`; NN/DN ports moved off defaults if shared host.
- `mapred-site.xml`: `mapreduce.framework.name=yarn`, `mapreduce.jobhistory.done-dir=/o55/done`,
  `mapreduce.jobhistory.intermediate-done-dir=/o55/inter`,
  `mapreduce.jobhistory.cleaner.enable=false` (so no directory is removed during the run),
  `mapreduce.jobhistory.address`, `.webapp.address`, `.admin.address` on free ports,
  `mapreduce.jobhistory.datestring.cache.size=<knob>`.
- `yarn-site.xml` (step 9 only): `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`,
  `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`, `yarn.nodemanager.resource.memory-mb=4096`,
  `yarn.nodemanager.aux-services=mapreduce_shuffle`, free ports.
- `hadoop-env.sh`/`mapred-env.sh`: `HADOOP_LOG_DIR=/mydata/<run>/logs`,
  `HADOOP_PID_DIR=/mydata/<run>/pids`, `HDFS_NAMENODE_OPTS=-Xmx1g`,
  `HADOOP_JOB_HISTORYSERVER_HEAPSIZE=1g` (mapped to `HADOOP_HEAPSIZE_MAX`, `bin/mapred:77-78`).

> **Amendment A4 (2026-12-03, stage-4 audit; B3a, B3e — runbook only).** Node `pc72`, run folder `R` as A1. No build:
> `cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop` (the node's full build of the same source).
> Configuration in `$R/conf` (`cp -r` of `etc/hadoop`). Ports: `fs.defaultFS=hdfs://localhost:9000`, JHS defaults
> 10020/19888/10033, RM/NM defaults (all free on `pc72` at the audit, `ss -ltn`). `start-dfs.sh`/`start-yarn.sh`/`stop-*.sh` are
> replaced by `hdfs --daemon start|stop namenode|datanode` and `yarn --daemon start|stop resourcemanager|nodemanager` (SSH to
> localhost fails on the nodes), with `ulimit -n 65536` in the starting shell. For step 9, `mapred-site.xml` adds
> `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$R/hadoop` and
> `mapreduce.am.max-attempts=1`; `yarn-site.xml` adds `yarn.nodemanager.vmem-check-enabled=false`. The JHS heap is set by
> exporting `HADOOP_JOB_HISTORYSERVER_HEAPSIZE=1g` in the starting shell. Before each JHS start the arm's value is written to
> `mapred-site.xml` and printed with `hdfs getconf -confKey mapreduce.jobhistory.datestring.cache.size`; after each stop the
> JHS `.log`/`.out` are moved to `logs/jhs-<arm>.*`. Arm order: B0 (empty done dir, cap 200000); create the directories;
> C1M, C200K, C100K, C25K; step 9 at C25K (RM + NM started, then the JHS) and then at C1M with the same RM, so the second
> `pi` job is `job_…_0002`, also serial `000000`; the first job, if left in `/o55/inter` at C25K, is retried by the C1M JHS and
> should move too. Timeouts: JHS ready line 20 min, directory creation 40 min, `pi` 10 min; step-9 wait 240 s after the job
> ends. Teardown per B4 with `--daemon stop`.

**B3b. Knobs.** `mapreduce.jobhistory.datestring.cache.size` in `mapred-site.xml`: 1000000
(non-binding positive control), 200000 (default), 100000, 25000. Each change: edit the file and
restart the JHS (`mapred --daemon stop historyserver; mapred --daemon start historyserver`).
Plus a baseline run with an empty done dir at the default.

**B3c. Workload.** N = 250000 distinct serial directories in HDFS under one date directory,
`/o55/done/2026/12/03/000001` … `/o55/done/2026/12/03/250000` (today's date; any valid
`yyyy/mm/dd` works with the cleaner off). Created once through the normal client path in batches:
`seq -f '/o55/done/2026/12/03/%06g' 1 250000 | xargs -n 2000 hdfs dfs -mkdir -p` (125 client
calls, ~5–10 min). 250000 > every binding cap; 250000 < the default directory-item limit
(1048576). The JHS reads them at startup through `initExisting` (`HistoryFileManager.java:784-793`);
startup lists each empty dir once for the job-list cache, expect 1–5 min. Optional real-job step
(9): `yarn jar share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar pi 2 10`, whose job
number `0001` has serial `000000`.

**B3d. Observables and instruments.**
- JHS ready: log line "Existing job initialization finished" in
  `/mydata/<run>/logs/hadoop-*-historyserver-*.log`.
- Live object counts: `jcmd <jhs-pid> GC.class_histogram` (forces a full GC) — rows
  `java.util.HashSet` and `java.util.TreeMap$Entry`; each index key adds exactly one of each.
  Report Δ vs the baseline run.
- Heap used: `jcmd <jhs-pid> GC.run` then `jcmd <jhs-pid> GC.heap_info` (or `jstat -gc <pid>`
  old-gen used OU), 3 samples 30 s apart, median; Δ vs baseline.
- `grep -c "from the SerialNumberIndex" <jhs log>` = evictions.
- Step 9: `grep "Error while trying to move a job to done" -A3 <jhs log>` and
  `hdfs dfs -ls -R /o55/inter /o55/done/*/*/*/000000`.
- Not directly observable: the index's retained bytes alone (no dominator analysis without a heap
  dump; optionally `jmap -dump:live,format=b,file=/mydata/<run>/jhs.hprof <pid>` and open in a
  heap analyser, retained size of the `HistoryFileManager$SerialNumberIndex` instance).

> **Amendment A5 (2026-12-03, stage-4 audit; B3d instruments, before any reading).** Reading point: the ready line
> ("Existing job initialization finished") + 60 s; then 3 samples 30 s apart, each `jcmd <pid> GC.class_histogram` (full GC,
> live objects): instances of the rows named exactly `java.util.HashSet` and `java.util.TreeMap$Entry`, and the `Total` bytes;
> `jstat -gc` OU after each (informational). Per arm the median of the 3; Δ = arm median − B0 median. Heap used is the
> histogram `Total` (live after a full GC), not `GC.heap_info`/OU (which carry garbage and young-generation noise of several MB).
> Evictions = `grep -c "from the SerialNumberIndex"` in the arm's JHS log. Control lines: "Found <n> directories to load"
> (0 at B0, 250000 otherwise) and "% of cache is occupied" (0.0%).

**B3e. Procedure.**
1. Build, unpack, write configs (B3a). `hdfs namenode -format`; `start-dfs.sh`; `jps` shows NN, DN.
2. `hdfs dfs -mkdir -p /o55/done /o55/inter`.
3. Baseline: cap 200000, `mapred --daemon start historyserver`; wait for the ready line; wait
   60 s; take B3d histogram + heap readings; stop JHS.
4. Create the N = 250000 directories (B3c); `hdfs dfs -count /o55/done/2026/12/03` → 250001 dirs.
5. For cap in 1000000, 200000, 100000, 25000: set cap, start JHS, wait for ready + 60 s, take
   readings and the eviction count; truncate/rename the JHS log; stop JHS.
6. Check `jps` shows no JobHistoryServer between runs.
7. (Optional heap dump at cap 25000 and 1000000 for retained size.)
8. Record results.
9. Real-job side check (cap 25000, then cap 1000000): `start-yarn.sh`, start JHS, run the `pi`
   job, wait `mapreduce.jobhistory.move.interval-ms` (default 180 s) + 60 s; inspect log and
   directories; `stop-yarn.sh`.
10. Cleanup (B4).

**B3f. Predictions.** Relative to the baseline (keys = 0):
- ΔHashSet ≈ ΔTreeMap$Entry ≈ 250000 / 200000 / 100000 / 25000 for caps 1000000 / 200000 /
  100000 / 25000 (± a few hundred from other JHS objects).
- Δheap used ≈ 270 B × that (±30%): ≈ 68 / 54 / 27 / 7 MB.
- Eviction log lines = 0 / 50000 / 150000 / 225000.
- Step 9: at cap 25000 the index holds `225001..250000`; serial `000000` is new and smallest →
  log "Error while trying to move a job to done" with `java.lang.NullPointerException` at
  `HistoryFileManager$SerialNumberIndex.add`; the job's `.jhist` stays under `/o55/inter`;
  key count unchanged. At cap 1000000 the job moves to `/o55/done/<date>/000000/` and no NPE.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| ΔHashSet = min(250000, cap) and Δheap ∝ it, evictions = 250000 − cap | claim holds: JHS heap for the index follows the key |
| ΔHashSet ≈ 250000 at cap 25000 (or Δheap equal across caps) | claim wrong: the key does not bound the index/heap |
| cap 1000000 Δheap not larger than cap 200000, or ΔHashSet ≈ 0 | positive control failed (dirs not read / wrong done-dir) — not confirmed |
| Step 9 NPE + job left in intermediate at cap 25000, normal move at 1000000 | self-eviction path (A3.6) confirmed; cap still held |
| Step 9 normal move at cap 25000 and key count 25001 | overshoot path exists; claim wrong |

> **Amendment A6 (2026-12-03, stage-4 audit; B3f, B3g made decidable, before any reading).** With K = min(250000, cap):
> - **C1** ΔHashSet and ΔTreeMap$Entry each within ±1000 of K (250000 / 200000 / 100000 / 25000).
> - **C2** evictions exactly 0 / 50000 / 150000 / 225000.
> - **C3** ΔTotal within [0.7 × 270 B × K − 2 MiB, 1.3 × 270 B × K + 2 MiB] (2 MiB: daemon instrument allowance).
> - **C4** positive control: "Found 250000 directories" in every arm after creation, ΔHashSet(C1M) ≥ 240000 and
>   ΔTotal(C1M) > ΔTotal(C200K).
>
> Rows, first match wins (verdict — effect):
> - **K0** Invalid: an arm's JHS did not reach the ready line, the printed cap differs from the arm's, or "Found" ≠ 250000.
> - **K1** Refuted — does not cap: ΔHashSet or ΔTreeMap$Entry > cap + 1000 at a binding cap, or ΔTotal(C25K) ≥ 0.8 × ΔTotal(C1M),
>   or step 9's S2 below.
> - **K2** Not confirmed — undetermined: positive control C4 failed.
> - **K3** Confirmed — caps: C1, C2, C3 hold for every arm (C2 is the disallow-branch evidence).
> - **K4** Not confirmed — undetermined: C1 and C2 hold, C3 missed.
> - **K5** Not confirmed — undetermined: any other combination.
>
> Step 9 (side check, reported apart): **S1** self-eviction confirmed — at C25K the JHS log has "Dropping 000000 from the
> SerialNumberIndex" and "Error while trying to move a job to done" with `java.lang.NullPointerException` at
> `HistoryFileManager$SerialNumberIndex.add`, no other "Dropping" line after the ready line, and the job's `.jhist` is still
> under `/o55/inter`; at C1M the job(s) are under `/o55/done/<date>/000000/` and no NPE. **S2** overshoot — the job moves
> normally at C25K and no "Dropping" line follows the ready line (counts as K1). **S2'** the job moves at C25K and another serial is
> dropped — cap holds, A3.6's edge analysis wrong (feedback). **S3** not settled (the job did not run or got another serial).

**B3h. Controls.** Same N and same HDFS namespace for every cap; only the key changes, with a
JHS restart each time. Non-binding cap 1000000 is the positive control showing the workload moves
heap. Baseline with empty done dir removes JHS fixed overhead. Cleaner disabled so no directory
is removed mid-run. Job-list cache stays empty (dirs contain no `.jhist`), so it does not
contribute (check: JHS log "0.0% of cache is occupied").

**B4. Risks and cleanup.** Unit tier: `/tmp/o55-unit` (5000 empty dirs) removed after the test;
build only in the local copy. Cluster tier: all data and logs under `/mydata/<run>/`; the eviction
logging at cap 25000 writes ~225000 ERROR lines (~50 MB) per start — keep ≥ 1 GB free for
`HADOOP_LOG_DIR`. 250000 HDFS inodes cost ~100 MB of NameNode heap (1 GB given). Ports: use free
non-default ports on a shared host. Teardown: `mapred --daemon stop historyserver`,
`stop-yarn.sh`, `stop-dfs.sh`; `jps` must show none of NameNode, DataNode, ResourceManager,
NodeManager, JobHistoryServer; then `rm -rf /mydata/<run>/{nn,dn,tmp,nm-local,nm-logs,logs,pids,*.hprof}`.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/HistoryFileManager.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/JobHistory.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/client/HSAdmin.java (grep)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/JHAdminConfig.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/JobHistoryUtils.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/test/java/org/apache/hadoop/mapreduce/v2/hs/TestHistoryFileManager.java, TestJobListCache.java (headers)
- hadoop-mapreduce-project/bin/mapred, hadoop-mapreduce-project/conf/mapred-env.sh (grep)
- BUILDING.txt (via playbook citations)

## D. Stage-4 feedback

**2026-12-05 — stage 4, run 1 on `pc72` (Jingsong; run 2026-12-03, evaluated 2026-12-05), results `~/writeup-hadoop/out/o55/results.md`.**
Unit **Confirmed — caps** (UV3); cluster **Confirmed — caps** (K3; step 9 S1); outcome class **true positive**. Not committed by the
worker (case file and results outside the repository; repository HEAD at the run `6eb1f3302`).

- **Amendments before run 1:** A1–A6 (node paths, no `-am install`, surefire argLine property, `--daemon` starts, in-process drop
  counter and class-histogram live bytes as the heap instrument, reading point, decidable items U1–U6 / C1–C4 and complete rows).
  No runbook defect; no tier restarted.
- **Readings:** unit ΔTotal = 6.71 / 27.20 / 54.35 / 67.95 MB for caps 25000 / 100000 / 200000 / 1000000 at N = 250,000 (keys and
  Δ`TreeMap$Entry`/Δ`HashSet` exactly min(N, cap); smallest serials evicted); test 1 exact at caps 1000 / 4999 / 5000 / 5001 / 200000.
  Cluster ΔTotal = 68.11 / 54.39 / 27.21 / 6.78 MB for caps 1000000 / 200000 / 100000 / 25000 over 250,000 serial directories,
  evictions exactly 0 / 50000 / 150000 / 225000. Per key 268–272 B at both tiers (estimate 0.25–0.3 KB held).
- **A3.6 self-eviction confirmed at runtime (step 9 S1):** at cap 25000 a `pi` job with serial `000000` failed to move with the NPE at
  `:127`, stayed in the intermediate directory and was retried, failing again, at the next scan; at cap 1000000 it moved. The first
  failed attempt deleted the job's `.summary` file. U6 confirmed the NPE and the unbounded per-key date set in the unit tier.
- **B3c start-up time (audit recommendation 8):** each JHS start with 250,000 empty serial directories took 237–281 s, independent of
  the cap (the evictions themselves take 3 s); plan the cluster tier's time for it (about 27 min of the 68-min cluster tier here).
- **B4 log volume:** 48 MB of eviction ERROR lines per start at cap 25000 (as predicted).
- **Harness:** the cluster evaluator, written before the readings, read the sample fields from the wrong column; fixed in the parser
  only (criteria unchanged). Record the JHS heap flag (`jcmd <pid> VM.flags`) in each arm; this run did not.
