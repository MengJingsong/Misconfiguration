# mapreduce.job.split.metainfo.maxsize — verification solution  <!-- file: cases/mapreduce.job.split.metainfo.maxsize-readSplitMetaInfo-maxMetaInfoSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`SplitMetaInfoReader.java:52`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/split/SplitMetaInfoReader.java#L52) — `if (maxMetaInfoSize > 0 && fStatus.getLen() > maxMetaInfoSize)` in `SplitMetaInfoReader.readSplitMetaInfo` (row unit, no helper) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive` — the key caps the size of the split meta-info file that the MapReduce ApplicationMaster will deserialize, so it bounds the AM heap held by the `TaskSplitMetaInfo[]` array and, through `numMapTasks = splits.length`, by the per-map `MapTaskImpl` objects. The cap is indirect: it limits file bytes, not heap bytes. It holds for files that the normal client writes. It does not hold for a hand-made file whose header split count is false (line 67 is not checked), and a value `<= 0` turns it off. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `mapreduce.job.split.metainfo.maxsize`. Kind: configuration key (MapReduce job configuration).
- Declared: [`MRJobConfig.java:125`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L125) (`SPLIT_METAINFO_MAXSIZE`). The Java default is `DEFAULT_SPLIT_METAINFO_MAXSIZE = 10000000L` at `MRJobConfig.java:126`.
- `mapred-default.xml:176-184`: value `10000000`, with the description "The maximum permissible size of the split metainfo file ... No limits if set to -1." The Java constant and the XML value are both 10,000,000, so there is no conflict. Because `mapred-default.xml` is loaded, the XML value is the one `conf.getLong` returns at runtime.
- Unit: bytes (compared with `FileStatus.getLen()`).
- Disabling: any value `<= 0` disables the check (`maxMetaInfoSize > 0 &&` at line 52), not only `-1` as the documentation says.
- How it is set: per job. Use `-Dmapreduce.job.split.metainfo.maxsize=<bytes>` on a `ToolRunner` job, `conf.setLong` in the driver, or `mapred-site.xml` on the client (the client writes it into `job.xml`). The AM reads it from the job's configuration, because `MRAppMaster` loads `job.xml` (`MRAppMaster.java:1673`) and `JobImpl` passes `job.conf` to the reader (`JobImpl.java:1609-1612`).
- Restart: none needed. Each job submission reads the value fresh.
- Reader: the MR ApplicationMaster (`JobImpl.InitTransition.createSplits`, `JobImpl.java:1606-1617`). The in-process `LocalJobRunner` also reads it (`LocalJobRunner.java:537-538`).

**A2. What it caps.**
- Resource: heap of the MR ApplicationMaster JVM, which is a YARN container (default `yarn.app.mapreduce.am.command-opts=-Xmx1024m`, `MRJobConfig.java:746-748`; container `1536` MB, `MRJobConfig.java:727-729`).
- The quantity compared is not heap. It is the byte length of `<staging>/<jobid>/job.splitmetainfo` (`JobSubmissionFiles.java:56-58`) on the job's staging filesystem (HDFS), taken from `fs.getFileStatus(metaSplitFile).getLen()` at line 51.
- Why file length tracks heap: the file holds, for each split, a vint location count, each location string, a vlong start offset and a vlong length (`JobSplit.java:105-122`). Each entry becomes one `SplitMetaInfo` (temporary), one `TaskSplitIndex`, one `TaskSplitMetaInfo` and a fresh `String[]` with fresh `String`s (`SplitMetaInfoReader.java:67-79`). Each entry also becomes one `MapTaskImpl` (`JobImpl.java:1570-1584`), which keeps a reference to its `TaskSplitMetaInfo` (`MapTaskImpl.java:52`). Heap therefore grows linearly with the number of entries, and that number grows linearly with file bytes.
- What it does not cap: disk. The client has already written the file to the staging directory before the AM checks it.

**A3. Mechanism.**
1. Client: `JobSubmitter.writeSplits` (`JobSubmitter.java:201`, log line "number of splits:N" at `:203`) calls `JobSplitWriter.createSplitFiles` (`JobSplitWriter.java:60-90`). That writes `job.split` and then `job.splitmetainfo` (`writeJobSplitMetaInfo`, `JobSplitWriter.java:175-189`): header `META-SPL`, vint version 1, vint `numSplits`, then one `SplitMetaInfo.write` per split. Locations per split are trimmed to `mapreduce.job.max.split.locations` (default 15, `JobSplitWriter.java:117-134`, `:152-165`). This client has no check on the file size.
2. AM: `MRAppMaster.serviceStart` sends `JOB_INIT` synchronously (`MRAppMaster.java:1258-1262`). `JobImpl.InitTransition.transition` calls `createSplits` (`JobImpl.java:1476`), which calls `SplitMetaInfoReader.readSplitMetaInfo`.
3. `readSplitMetaInfo` reads the limit (`SplitMetaInfoReader.java:47-48`) and stats the meta file (`:51`). Then it runs **the check**: [`SplitMetaInfoReader.java:52`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/split/SplitMetaInfoReader.java#L52) `if (maxMetaInfoSize > 0 && fStatus.getLen() > maxMetaInfoSize)`.
   - **Limit exceeded** (`len > limit`): the method throws `IOException("Split metadata size exceeded <limit>. Aborting job <id>")` (`:53-54`) before opening the file. `createSplits` wraps the exception in a `YarnRuntimeException` (`JobImpl.java:1613-1615`). `InitTransition` catches it, adds the diagnostic "Job init failed : ..." and stays in `NEW` (`JobImpl.java:1520-1527`). `MRAppMaster` then sees `initFailed` (`MRAppMaster.java:1267`) and sends `JOB_INIT_FAILED` (`:1297-1299`), so the job goes to FAIL_ABORT and then FAILED. No split array is built and no `MapTaskImpl` is created.
   - **Within the limit** (`len <= limit`, or limit `<= 0`): the method opens the file, checks the header and version (`:56-66`), reads `numSplits` (`:67`), allocates `new TaskSplitMetaInfo[numSplits]` (`:68-69`) and fills it (`:70-79`). `InitTransition` then sets `numMapTasks` (`JobImpl.java:1477`), allocates the completion-event lists sized by it (`:1498-1503`) and creates one `MapTaskImpl` per split (`:1515`, `:1570-1584`).
4. The comparison is strict (`>`): a file of exactly `limit` bytes is accepted.

Bypasses and overshoot:
- (a) `numSplits` comes from the file header and is not checked against the file length (`:67`, with the in-code comment `//TODO: check for insane values`). A crafted meta file of a few bytes with a header count of, say, 50,000,000 passes the length check. It then makes the AM allocate an array of about 200 MB (4-byte compressed references) before an `EOFException`. Each declared location count (`JobSplit.java:106-107`) is a similar unchecked allocation.
- (b) A limit `<= 0` disables the check.
- (c) The cap is on file bytes. Heap per file byte is a multiplier (roughly 15–20× for empty-location splits; see B2f), so the default 10 MB still allows about 1.43 M empty splits and their `MapTaskImpl` objects, which can exceed a 1 GB AM heap. The cap bounds heap only up to that factor.
- (d) The client reads nothing against this limit. It writes the files (disk on the staging FS) whatever the setting.

**A4. Other consumers.**
- The same AM heap also holds:
  - the job configuration (`job.xml`);
  - the reduce tasks (`createReduceTasks`, driven by `mapreduce.job.reduces` and not covered by this key);
  - task-attempt objects, counters, completion events and job-history event queues;
  - the AM's RPC and web services.
- `mapreduce.job.max.map` (default `-1`, `MRJobConfig.java:629-631`) is a client-side check on the number of maps (`JobSubmitter.java:205-209`). It bounds the same objects by count, and it is off by default.
- `mapreduce.job.max.split.locations` limits locations per split at write time.
- The staging disk used by `job.split` and `job.splitmetainfo` is not governed by any of these.

**A5. Evidence beyond the source.**
- MAPREDUCE-1943, "Implement limits on per-job JobConf, Counters, StatusReport, Split-Sizes" (https://issues.apache.org/jira/browse/MAPREDUCE-1943; listed in the in-tree release changelog). This is where the split meta-info limit came from.
- MAPREDUCE-2760, "mapreduce.jobtracker.split.metainfo.maxsize typoed in mapred-default.xml" (https://issues.apache.org/jira/browse/MAPREDUCE-2760; `CHANGELOG.0.23.0.md:674`).
- MAPREDUCE-4871, "AM uses mapreduce.jobtracker.split.metainfo.maxsize but mapred-default has mapreduce.job.split.metainfo.maxsize" (https://issues.apache.org/jira/browse/MAPREDUCE-4871; `CHANGELOG.2.1.0-beta.md:331`). This confirms that the AM reads today's key name.
- Existing tests: `TestJobSplitWriter` (`hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/split/TestJobSplitWriter.java`) round-trips `JobSplitWriter` and `SplitMetaInfoReader` on the local FS. No existing test exercises the size limit.
- The JIRA pages were not fetched. Titles are taken from the in-tree changelogs.

## B. Verification solution

**B1. Claim under test.**
1. The MR AM builds the split meta-info array and the per-map task objects only when `len(job.splitmetainfo) <= mapreduce.job.split.metainfo.maxsize` (or the limit is `<= 0`). Otherwise the job fails at init with "Split metadata size exceeded", and the AM heap holds no `TaskSplitMetaInfo` or `MapTaskImpl` instances for the job.
2. With the limit off, the AM heap taken by those objects grows linearly with the split count, and so with the meta file length, until the AM runs out of heap.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 (HotSpot, for `com.sun.management.ThreadMXBean`), Maven 3.3+.
- Copy the tag to local disk first: `rsync -a <source>/ /mydata/<run>/hadoop-src/`.
- Build the module and its dependencies: `cd /mydata/<run>/hadoop-src && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test file: `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/split/TestSplitMetaInfoMaxSize.java`, in package `org.apache.hadoop.mapreduce.split` so it can use the package-private `JobSplit.META_SPLIT_FILE_HEADER`/`META_SPLIT_VERSION`.
- The JVM uses the surefire argLine from `hadoop-project/pom.xml:187` (`-Xmx2048m -XX:+HeapDumpOnOutOfMemoryError`). Set `-Dtest.build.data=/mydata/<run>/testdata` so files go to local disk.

**B2b. Knobs.**
`conf.setLong("mapreduce.job.split.metainfo.maxsize", L)` on the `Configuration` passed to `readSplitMetaInfo`. Let `len` be the measured length of the meta file for N = 200,000.

| Value of L | Why |
|---|---|
| `len - 1` | just under the boundary |
| `len` | the boundary |
| `len + 1` | just over the boundary |
| `10000000` (unset, default) | default behaviour |
| `0` | undocumented disable |
| `-1` | documented disable |
| `len / 2` | well under the boundary |

**B2c. Workload.**
1. Inside the test, define `static class EmptySplit extends InputSplit implements Writable`: `write`/`readFields` do nothing, `getLength()` returns 0, `getLocations()` returns `new String[0]`. This mirrors the sleep job's split.
2. Write N splits with `JobSplitWriter.createSplitFiles(submitDir, conf, FileSystem.getLocal(conf), splits)` as in `TestJobSplitWriter`, for N ∈ {10,000, 100,000, 200,000}.
3. Each empty split takes 1 (vint 0) + 3–5 (vlong offset) + 1 (vlong 0) bytes of meta file. That gives `len ≈ 6–7 × N + 13` bytes, about 1.2 MB at N = 200,000. Read the exact value with `fs.getFileStatus(JobSubmissionFiles.getJobSplitMetaFile(submitDir)).getLen()`.
4. **Bypass case:** write a meta file by hand with `META_SPLIT_FILE_HEADER`, `WritableUtils.writeVInt(out, 1)` and `WritableUtils.writeVInt(out, 50_000_000)`, and nothing after (14 bytes total). Read it with `L = 10000000`.

**B2d. Observables and instruments.**
For each call, record:
- whether `IOException` "Split metadata size exceeded" is thrown;
- `infos.length` when no exception is thrown;
- bytes allocated by the calling thread during the call: `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())` read before and after (call `setThreadAllocatedMemoryEnabled(true)` first);
- retained heap: `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()` twice, with the returned array still referenced, minus the same reading taken before the call.

Print one line per case: `N, len, L, thrown, infos.length, allocBytes, retainedBytes`. Heap use inside the AM itself is not observable in this tier; B3 covers it.

**B2e. Procedure.**
1. Write the test with one `@Test` per (N, L) combination, or a loop that prints a CSV line per combination. Delete `TEST_DIR` in `finally`.
2. Run `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestSplitMetaInfoMaxSize -Dtest.build.data=/mydata/<run>/testdata`.
3. Collect the CSV lines from `target/surefire-reports/*-output.txt`.
4. Run the bypass case last, in its own `@Test`, expecting `EOFException`. Record allocBytes.

**B2f. Predictions.**
Rejected cases (an exception is thrown):
- `L = len - 1` and `L = len / 2` throw "Split metadata size exceeded <L>".
- allocBytes is under 1 MB at every N, because the file is never opened.

Accepted cases:
- `L ∈ {len, len + 1, 10000000, 0, -1}` return `infos.length == N`.
- Per split, allocation is at least about 100 bytes: `TaskSplitMetaInfo` 32 + `TaskSplitIndex` 24 + temporary `SplitMetaInfo` 32 + `String[0]` 16 + 4-byte array slot, with compressed oops.
- So allocBytes ≥ 100 × N, i.e. ≥ 20 MB at N = 200,000, which is about 15–20× `len`.
- retainedBytes ≥ about 60 × N, i.e. ≥ 12 MB at N = 200,000.
- Both are linear in N across 10k / 100k / 200k.

Bypass case:
- The read passes the length check (14 ≤ 10,000,000).
- allocBytes ≥ 200,000,000 (the `TaskSplitMetaInfo[50,000,000]` array), followed by `EOFException`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Exception exactly when `len > L` with `L > 0`; tiny allocation then; allocation ∝ N when accepted | Claim 1 confirmed at unit level |
| No exception at `L = len - 1` | Claim wrong: the check does not bind as traced |
| Exception at `L = len` | Boundary is `>=`, not `>`: the trace is wrong in detail (claim still holds in substance) |
| Large allocation (∝ N) even when the exception is thrown | Claim wrong: memory is spent before the check |
| allocBytes does not grow with N in accepted cases | Heap is not proportional to the file: the cap is not memory-significant; revisit the estimate |
| `L = 0` throws | The `> 0` guard was misread |
| Bypass allocates about 200 MB | Confirms that the cap can be bypassed through the header count (a known gap, does not refute claim 1 for client-written files) |

**B2h. Controls.**
- The same N and the same file are read under every L, so only L changes.
- The accepted cases at `L = -1` act as the positive control: they show that the reader really allocates in proportion to N.
- Run `System.gc()` before each case.
- Repeat each case three times and use the median.
- Allocation is measured per thread, so other threads do not pollute it.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host in pseudo-distributed mode (≥ 8 GB RAM free, ≥ 10 GB local disk under `/mydata/<run>`), JDK 8.
- Build: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` in the local copy. Unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`.
- Daemons: NameNode, DataNode, ResourceManager, NodeManager (JobHistory server optional).

| File | Setting |
|---|---|
| `core-site.xml` | `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=/mydata/<run>/tmp` |
| `hdfs-site.xml` | `dfs.replication=1`, `dfs.namenode.name.dir=/mydata/<run>/nn`, `dfs.datanode.data.dir=/mydata/<run>/dn` |
| `yarn-site.xml` | `yarn.nodemanager.aux-services=mapreduce_shuffle`, `yarn.nodemanager.resource.memory-mb=8192`, `yarn.scheduler.maximum-allocation-mb=8192`, `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`, `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.delete.debug-delay-sec=600` (keeps AM logs) |
| `mapred-site.xml` | `mapreduce.framework.name=yarn`, `mapreduce.am.max-attempts=1`, `yarn.app.mapreduce.am.env`/`mapreduce.map.env`/`mapreduce.reduce.env`=`HADOOP_MAPRED_HOME=/mydata/<run>/hadoop` |
| `hadoop-env.sh` | `HADOOP_LOG_DIR=/mydata/<run>/logs` |

- Client heap: `export HADOOP_CLIENT_OPTS=-Xmx2g`.
- AM JVM: `-Dyarn.app.mapreduce.am.command-opts="-Xmx2048m -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:<LOG_DIR>/gc.log"` and `-Dyarn.app.mapreduce.am.resource.mb=3072`. On JDK 11 use `-Xlog:gc*:file=<LOG_DIR>/gc.log` instead.
- Workload jar: `share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar`, program `sleep` (`MapredTestDriver.java:92`).

**B3b. Knobs.**
Primary knob: `-Dmapreduce.job.split.metainfo.maxsize` per job (no restart). With N = 200,000 maps:

| Value | Why |
|---|---|
| `1000000` | below len ≈ 1,198,638; predicted to fail at init |
| `10000000` | default; predicted to pass |
| `-1` | disabled; predicted to pass |

Secondary run, the protection case: N = 2,000,000 (len ≈ 13.65 MB) with an AM heap of `-Xmx512m`, at the default limit and at `-1`.

**B3c. Workload.**
`yarn jar $JT sleep -Dmapreduce.job.split.metainfo.maxsize=<L> -Dmapreduce.task.files.preserve.failedtasks=true <AM opts above> -m <N> -r 0 -mt 1 -rt 1`

- `SleepJob.EmptySplit` (`SleepJob.java:61-66`) has no locations and zero length. Its split file entry is 48 bytes (class name of 47 chars + 1-byte length) and its meta entry is 6–7 bytes.
- Computed meta length: 598,638 B for N = 100,000; 1,198,638 B for N = 200,000; 6,649,112 B for N = 1,000,000; 13,649,112 B for N = 2,000,000. The 10 MB default is crossed at about N = 1,478,500.
- Accepted jobs would go on to launch N map containers. Kill each accepted job as soon as the measurement is taken (`yarn application -kill <appId>`). Each run lasts about 1–3 minutes.

**B3d. Observables and instruments.**
- The exact meta file length: `hdfs dfs -stat %b /tmp/hadoop-yarn/staging/$USER/.staging/<jobId>/job.splitmetainfo`. Take it while the job runs, or afterwards in a failed job (preserved by `mapreduce.task.files.preserve.failedtasks=true`, `MRAppMaster.java:586-595`).
- The client log line "number of splits:N".
- The AM syslog under `/mydata/<run>/nm-logs/<appId>/<container_..._000001>/syslog`:
  - "Split metadata size exceeded" and "Job init failed", or
  - "Input size for job ... Number of splits = N" (`JobImpl.java:1585-1586`).
- Final state and diagnostics: `yarn application -status <appId>`.
- AM heap:
  - Find the AM pid with `jps -l | grep MRAppMaster`.
  - Poll every 0.5 s: `jcmd <pid> GC.class_histogram | grep -E 'JobSplit\$TaskSplitMetaInfo|MapTaskImpl|TaskSplitIndex'` for instance counts, and `jstat -gc <pid>` for OU/EU.
  - Take the peak of "heap after GC" from `gc.log`.
- Run the NodeManager and the jobs as the same OS user, so that `jcmd` can attach. A failing AM may exit within seconds; if no histogram is caught, the GC log and the absence of the "Number of splits" line stand in.

**B3e. Procedure.**
1. Format the NameNode, then `start-dfs.sh` and `start-yarn.sh`. Run `hdfs dfs -mkdir -p /user/$USER`.
2. Baseline: N = 100 with the limit at its default. Record AM heap after GC (H0) and the histogram.
3. For L in (1000000, 10000000, -1), with N = 200,000:
   - submit the sleep job;
   - start the jcmd/jstat poll loop when the AM pid appears;
   - wait for "Job init failed" or "Number of splits";
   - for an accepted job, take a final `jcmd GC.class_histogram` and `jstat -gc`, then kill the application;
   - record the meta length, outcome, instance counts and peak heap after GC.
4. Positive control for scaling: L = -1 with N ∈ {50,000, 100,000, 200,000}. Record heap after GC once init is done.
5. Protection run: AM `-Xmx512m`, N = 2,000,000, L = default and then L = -1. Record the outcome (clean init failure versus `OutOfMemoryError` / GC overhead in the AM syslog, or AM container exit).
6. Clean up as in B4.

**B3f. Predictions.**

| Case | Outcome | AM heap |
|---|---|---|
| L = 1,000,000, N = 200,000 | FAILED, diagnostic "Split metadata size exceeded 1000000" | 0 `TaskSplitMetaInfo`, 0 `MapTaskImpl`; peak heap after GC ≈ H0 (within ±20 MB) |
| L = 10,000,000 or -1, N = 200,000 | Init succeeds | Exactly 200,000 `TaskSplitMetaInfo` (+1 static `EMPTY_TASK_SPLIT`) and 200,000 `MapTaskImpl`; heap after GC − H0 ≥ 40 MB (task objects dominate) |
| Scaling (L = -1) | — | Heap after GC − H0 grows about linearly in N (ratio of the 200k delta to the 100k delta between 1.6 and 2.4) |
| Protection, L = default | FAILED cleanly at init with "Split metadata size exceeded 10000000" (13.65 MB > 10 MB) | — |
| Protection, L = -1 | AM tries to build 2 M tasks in 512 MB: `OutOfMemoryError` / GC overhead, or init taking minutes | Heap at its maximum |

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Failure with no task objects at L < len; task objects = N and heap ∝ N when L ≥ len or L ≤ 0 | Claim confirmed: the key gates AM heap for split metadata and tasks |
| Init succeeds at L = 1,000,000 with N = 200,000 (len ≈ 1.2 MB) | Claim wrong: the key does not bind (check whether the key reached the job conf; see B3h) |
| Heap grows ∝ N at L = 1,000,000 even though init fails | Claim wrong: memory is spent before the check |
| Heap does not grow with N at L = -1 | Positive control did not move: the setup cannot show a cap; not confirmed |
| At 2 M, the default limit fails cleanly while -1 OOMs | The cap prevents an AM OOM in practice (strongest confirmation) |
| Both protection runs OOM | The cap does not protect: claim refuted |
| Both protection runs pass | The heap was too large to show the effect; inconclusive |

**B3h. Controls.**
- Same N, jar and AM heap across the L values; only L changes.
- Confirm in each job's `job.xml` (on the AM's NM local dir or the staging dir) that `mapreduce.job.split.metainfo.maxsize` has the intended value.
- Use `mapreduce.am.max-attempts=1` so that a retry does not double the readings.
- Use the N = 100 baseline for the fixed AM overhead.
- The L = -1 scaling series is the positive control showing that this workload moves AM heap.
- Kill each accepted job immediately, so that container launches do not add heap through task attempts.

**B4. Risks and cleanup.**
- Unit tier: test files go under `/mydata/<run>/testdata` and are deleted in `finally`. The bypass test allocates about 200 MB inside a 2 GB surefire heap.
- Cluster tier: all data and logs go under `/mydata/<run>`. The split file for N = 2 M is about 96 MB on HDFS.
- Ports used: 9000, 9870, 9864/9866, 8088, 8030–8033, 8040/8042, plus ephemeral ports for the AM. Check that they are free before starting.
- Kill accepted sleep jobs with `yarn application -kill`, and list any leftovers with `yarn application -list`.
- Afterwards:
  - run `stop-yarn.sh` and `stop-dfs.sh`, and `mapred --daemon stop historyserver` if it was started;
  - check with `jps` that no NameNode, DataNode, ResourceManager, NodeManager, MRAppMaster or YarnChild is left, and `kill` any stragglers;
  - run `hdfs dfs -rm -r /tmp/hadoop-yarn/staging` before stopping;
  - remove `/mydata/<run>/{tmp,nn,dn,nm-local,nm-logs}` when done.
- Never build in, or write to, the shared source tree.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/split/SplitMetaInfoReader.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/split/JobSplit.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/split/JobSplitWriter.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (lines 123-126, 328-330, 629-631, 727-748, 1092)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobSubmissionFiles.java (52-58)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobSubmitter.java (grep: 201-209, 316)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (140-184)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/split/TestJobSplitWriter.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/job/impl/JobImpl.java (1434-1626)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/job/impl/MapTaskImpl.java (40-52)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/MRAppMaster.java (586-620, 1255-1300, 1673)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapred/LocalJobRunner.java (530-542)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/SleepJob.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/test/MapredTestDriver.java (92)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/WritableUtils.java (277-360)
- hadoop-common-project/hadoop-common/src/site/markdown/release/*/CHANGELOG*.md (MAPREDUCE-1943, -2760, -4871 entries)
- hadoop-project/pom.xml (187)
- https://issues.apache.org/jira/browse/MAPREDUCE-1943, https://issues.apache.org/jira/browse/MAPREDUCE-2760, https://issues.apache.org/jira/browse/MAPREDUCE-4871 (cited from the changelogs, not fetched)

## D. Stage-4 feedback

none yet
