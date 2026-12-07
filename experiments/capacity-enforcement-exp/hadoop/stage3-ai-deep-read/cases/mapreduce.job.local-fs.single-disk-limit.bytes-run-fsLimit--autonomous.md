# mapreduce.job.local-fs.single-disk-limit.bytes — verification solution  <!-- file: cases/mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`Task.java:792`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Task.java#L792) `if (localWritesSize > fsLimit)` in `Task.TaskReporter.DiskLimitCheck.run()` (row unit; this is also the main enforcement point) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive`: a background thread in every task JVM sums the apparent size of the job's application directory on each NodeManager local dir. Once the largest one goes over the limit, the task fails with fast-fail (no retry), the job fails, and the job stops writing to local disk. It is a reactive cap with a bounded overshoot (one check interval plus one progress-report interval of writing), not a preventive one. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.** `mapreduce.job.local-fs.single-disk-limit.bytes`, a per-job configuration key.
It is declared as `MRJobConfig.JOB_SINGLE_DISK_LIMIT_BYTES` at
[`MRJobConfig.java:55-56`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L55-L56).
The Java default `DEFAULT_JOB_SINGLE_DISK_LIMIT_BYTES = -1` is at `MRJobConfig.java:58`, with the comment "negative values disable the limit".
In `mapred-default.xml:74-80` the value is `-1`, described as "per disk". The two defaults agree, so the limit is off by default.
The unit is bytes. The task JVM reads the key from the job conf (`Task.java:768-769`, `Task.java:962-964`).
It is set per job (`-D` on `yarn jar`, the job's `Configuration`, or `mapred-site.xml` on the client). No daemon restart or refresh is needed.
Companion keys:
- `mapreduce.job.local-fs.single-disk-limit.check.interval-ms` (default 5000, `MRJobConfig.java:68-70`, `mapred-default.xml:83`).
- `mapreduce.job.local-fs.single-disk-limit.check.kill-limit-exceed` (default true, `MRJobConfig.java:63-66`, `mapred-default.xml:89`). When it is false, the check only logs.
- `mapreduce.task.progress-report.interval` (`MRJobConfig.java:372`). Its default is `0.01 × mapreduce.task.timeout` = 0.01 × 600000 = 6000 ms (`MRJobConfUtil.java:62-69`). It sets how soon the kill is acted on.

**A2. What it caps.** Local disk used by one MapReduce job on one NodeManager local dir (one disk).
The compared quantity is `localWritesSize`: the largest, over the task's `mapreduce.cluster.local.dir` entries, of `FileUtil.getDU(dir)`.
`getDU` is the recursive sum of `File.length()`, which is the apparent size, not allocated blocks. It skips symlinks (`FileUtil.java:713-730`).
In a YARN task, `mapreduce.cluster.local.dir` is overwritten from the container env `LOCAL_DIRS` (`YarnChild.java:277-281`; uber: `LocalContainerLauncher.java:413-414`).
`LOCAL_DIRS` is the list of application dirs `<yarn.nodemanager.local-dirs[i]>/usercache/<user>/appcache/<appId>` (`ContainerLaunch.java:313-318`, `:1626-1627`).
So the operand counts every file of the whole job on that node and disk:
- all containers' work dirs (including `./tmp`, the JVM tmpdir);
- map spill and final map output files `output/<attempt>/file.out` (`YarnOutputFiles.java:44-57`), which stay until the application finishes;
- reduce-side on-disk shuffle merges;
- APPLICATION-visibility localized resources.

**A3. Mechanism.**
1. `MapTask.run` (`MapTask.java:328`) and `ReduceTask.run` (`ReduceTask.java:330`) call `startReporter` (`Task.java:1020-1023`), which calls `startCommunicationThread` (`Task.java:953-960`).
2. That method calls `startDiskLimitCheckerThreadIfNeeded` (`Task.java:961-975`). It starts the daemon thread "disk limit check thread" only if the limit is `>= 0`.
3. `DiskLimitCheck` reads the limit, local dirs, interval and kill flag in its constructor (`Task.java:766-777`).
4. `run()` (`Task.java:779-813`) loops while the task is not done. For each local dir it computes `getDU` and keeps the maximum (`:784-791`). It then tests
   [`if (localWritesSize > fsLimit)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Task.java#L792).
   - **Over the limit (strictly greater):** the thread builds the message "too much data in local scratch dir=... current size is ... the limit is ...".
     If kill is on, it logs at ERROR and stores the message in `diskLimitCheckStatus` (`:801`). If kill is off, it only logs at WARN.
     In both cases it then `break`s, so monitoring stops for the rest of the task.
   - **Not over:** it sleeps `checkInterval` and checks again. Exceptions are logged and the loop continues (`:808-810`).
5. The communication thread (`Task.java:851-944`) calls `checkTaskLimits()` (`:881`) on every progress-report interval in which the progress flag is set.
   `checkTaskLimits` throws `TaskLimitException` when `diskLimitCheckStatus != null` (`:840-842`).
6. The handler (`:921-931`) calls `umbilical.fatalError(taskId, msg, true)` and then `ExitUtil.terminate(69)`.
7. In the AM, `fatalError` sends `TaskAttemptFailEvent(attempt, fastFail=true)` (`TaskAttemptListenerImpl.java:295-308`).
   `TaskImpl` does not retry a fast-fail attempt (`TaskImpl.java:1077-1078`). With `mapreduce.map/reduce.failures.maxpercent` = 0 the job fails, and the AM kills the job's other tasks.

Gaps and overshoot:
- **Detection latency.** Detection can lag the crossing by up to `checkInterval` plus the `getDU` walk time. The kill can lag a further progress-report interval, and it needs the progress flag to be set. Defaults: about 5 s + 6 s.
  During that time this task and every other task of the job on the node keep writing. The AM kill of sibling tasks adds more time.
- **Kill off.** With kill-limit-exceed false, nothing is capped (log only), and the check never runs again.
- **Per disk, not per node.** The check compares the maximum per disk. A job spread over k local dirs can use up to about k × limit on the node without tripping.
- **Apparent size.** Sparse files count at full length. Blocks held by deleted-but-open files are not counted.
- **Scope.** Only the job's appDir is counted. Container logs (`yarn.nodemanager.log-dirs`), the NodeManager's own files, other jobs, and HDFS are outside it.
- **Leftover files.** A failed job's files remain until the NodeManager deletes the application dir when the app finishes.
- **Uber mode.** `ExitUtil.terminate(69)` would run inside the AM JVM. This is out of scope here: uber mode is off by default.

**A4. Other consumers.** Outside this constraint's control:
- other jobs' appDirs on the same disk;
- NodeManager public and private filecache (`usercache/<user>/filecache`, `filecache`);
- container logs;
- HDFS DataNode blocks if they are on the same disk.

Related but separate checks:
- `mapreduce.task.local-fs.write-limit.bytes` (`Task.java:820-839`) caps the task's own local-FS `BYTES_WRITTEN` counter, not on-disk size.
- NodeManager disk health (`yarn.nodemanager.disk-health-checker.*`) marks disks bad by utilization percentage.

**A5. Evidence beyond the source.**
- Existing unit test `TestTaskProgressReporter#testScratchDirSize` (`hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/TestTaskProgressReporter.java:194-264`). It checks that 1536 bytes against a 1024-byte limit triggers `ExitUtil` termination, that 100 bytes does not, and that kill=false and limit=-1 do not.
- The feature is understood to come from MAPREDUCE-7022 ("Fast fail rogue jobs based on task scratch dir size", https://issues.apache.org/jira/browse/MAPREDUCE-7022). This was not re-read in this session.
- Hadoop 3.4.2 `mapred-default.xml` docs: https://hadoop.apache.org/docs/r3.4.2/hadoop-mapreduce-client/hadoop-mapreduce-client-core/mapred-default.xml

## B. Verification solution

**B1. Claim under test.** With `mapreduce.job.local-fs.single-disk-limit.bytes = L ≥ 0` and kill on, a job whose application directory on one local disk grows past L fails. Its tasks are terminated with exit code 69 and diagnostics "too much data in local scratch dir". The peak size of that directory stays within L plus the bounded overshoot (write rate × (check interval + progress-report interval + kill latency)).
With L = -1, or with kill off, the same workload grows the directory well past L and the job succeeds.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+.
Work on a local copy of the tree, never the shared one: `rsync -a ~/hadoop-3.4.2/ $WORK/hadoop/` with `$WORK` on local disk with at least 20 GB free.
Build: `cd $WORK/hadoop && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests`.
Add the test method below to `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/TestTaskProgressReporter.java` in the copy. It reuses that class's private `DummyTask`, `DummyTaskReporter` and `fakeUmbilical`. Add the imports `java.util.concurrent.atomic.AtomicBoolean` and `java.io.FileOutputStream`.
Default surefire JVM options.

```java
@Test(timeout = 300000)
public void testSingleDiskLimitBoundary() throws Exception {
  final long L = Long.getLong("s4.limit", 1048576L);
  final boolean kill = Boolean.parseBoolean(System.getProperty("s4.kill", "true"));
  final long intervalMs = Long.getLong("s4.interval", 100L);
  final int chunk = 16 * 1024;
  File d1 = new File(TEST_DIR, "s4-d1"), d2 = new File(TEST_DIR, "s4-d2");
  FileUtil.fullyDelete(d1); FileUtil.fullyDelete(d2); d1.mkdirs(); d2.mkdirs();
  JobConf conf = new JobConf();
  conf.setStrings(MRConfig.LOCAL_DIR, "file://" + d1.getAbsolutePath(), "file://" + d2.getAbsolutePath());
  conf.setLong(MRJobConfig.JOB_SINGLE_DISK_LIMIT_BYTES, L);
  conf.setBoolean(MRJobConfig.JOB_SINGLE_DISK_LIMIT_KILL_LIMIT_EXCEED, kill);
  conf.setLong(MRJobConfig.JOB_SINGLE_DISK_LIMIT_CHECK_INTERVAL_MS, intervalMs);
  conf.setLong(MRJobConfig.TASK_PROGRESS_REPORT_INTERVAL, intervalMs);
  ExitUtil.disableSystemExit(); ExitUtil.resetFirstExitException();
  final AtomicBoolean exited = new AtomicBoolean(false);
  Task task = new DummyTask(); task.setConf(conf);
  DummyTaskReporter reporter = new DummyTaskReporter(task);
  reporter.startDiskLimitCheckerThreadIfNeeded();
  Thread t = new Thread(reporter);
  t.setUncaughtExceptionHandler((th, ex) -> { if (ex instanceof ExitUtil.ExitException) exited.set(true); });
  t.start();
  long cap = (L > 0 ? L : 1048576L);
  // Phase 1: 0.75*cap in EACH dir (sum 1.5*cap > L, max 0.75*cap < L); hold 10 intervals.
  byte[] b = new byte[chunk];
  try (FileOutputStream o1 = new FileOutputStream(new File(d1, "f1"));
       FileOutputStream o2 = new FileOutputStream(new File(d2, "f2"))) {
    for (long w = 0; w < cap * 3 / 4; w += chunk) { o1.write(b); o2.write(b); }
  }
  for (int i = 0; i < 10; i++) { reporter.setProgressFlag(); Thread.sleep(intervalMs); }
  System.out.println("S4 phase1 du1=" + FileUtil.getDU(d1) + " du2=" + FileUtil.getDU(d2) + " exited=" + exited.get());
  // Phase 2: grow d1 by one chunk every 10 ms until exit or du1 >= 4*cap.
  long crossNs = -1, exitNs = -1;
  try (FileOutputStream o1 = new FileOutputStream(new File(d1, "f1"), true)) {
    while (!exited.get() && FileUtil.getDU(d1) < 4 * cap) {
      o1.write(b); o1.flush(); reporter.setProgressFlag();
      if (crossNs < 0 && L >= 0 && FileUtil.getDU(d1) > L) crossNs = System.nanoTime();
      Thread.sleep(10);
    }
  }
  if (exited.get()) exitNs = System.nanoTime();
  System.out.println("S4 phase2 L=" + L + " kill=" + kill + " du1_at_stop=" + FileUtil.getDU(d1)
      + " exited=" + exited.get() + " lag_ms=" + (crossNs > 0 && exitNs > 0 ? (exitNs - crossNs) / 1000000 : -1));
  task.done(fakeUmbilical, reporter); reporter.resetDoneFlag(); t.join(1000L);
  FileUtil.fullyDelete(d1); FileUtil.fullyDelete(d2);
}
```

> **Amendment A1 (stage-4 audit, 2026-12-03; B2a, B2e — node paths, no reading involved).** On the stage-4 node
> (`pc72`) there is no `~/hadoop-3.4.2`: the tree is copied with the Jingsong `copy-source.sh` to `$R/src`
> (`$R` = `/mydata/jingsong-s4/mapreduce.job.local-fs.single-disk-limit.bytes-run-fsLimit-run1`). No `-am install`
> (the 3.4.2 artifacts are already in `~/.m2`; never install into the shared `~/.m2`). JDK 8
> (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). Each arm is one `mvn -B -o test` invocation in the
> `hadoop-mapreduce-client-core` module directory (one forked JVM per arm), run by `harness/unit-run.sh`; after each arm the
> module's `target/surefire-reports/*TestTaskProgressReporter*` files are copied to `$R/logs/unit/<arm>/`.
> Arm order: U0 = stock `testScratchDirSize` (harness check, B2e step 4, run first), U1 = (1 MiB, true, 100 ms),
> U2 = (4 MiB, true, 100 ms), U3 = (1 MiB, true, 1000 ms), U4 = (1 MiB, false, 100 ms), U5 = (−1, true, 100 ms).
>
> **Amendment A2 (2026-12-03; B2a test method — instrument only, the workload is unchanged).** (a) The method prints
> `S4 cfg L=… kill=… interval=… stopmult=…` as read inside the forked JVM, so it is observed that surefire passed the
> `-D` user properties (B2b). (b) The phase-2 stop condition is `stopmult × cap` (property `s4.stopmult`, default 4).
> Arm U3 uses `-Ds4.stopmult=8`: at 1000 ms the worst-case lag is about 2 s, and 3 MiB at about 1.56 MB/s
> (16 KiB per ≥ 10.5 ms) also takes about 2 s, so with 4 × cap the writer could stop before the kill and read as "no
> exit". All other arms keep 4. (c) The `S4 phase2` line also prints `du_cross` (du1 at the first write that made it
> exceed L) and `writes` (phase-2 chunk count). The added method is `harness/testSingleDiskLimitBoundary.java`,
> inserted by `harness/unit-run.sh`.

**B2b. Knobs.**
- `s4.limit` L ∈ {1048576 (1 MiB), 4194304 (4 MiB), -1}.
- `s4.kill` ∈ {true, false}. Use false only with L = 1 MiB.
- `s4.interval` ∈ {100, 1000} ms. This sets both the check interval and the progress-report interval, to show how the overshoot scales.
Each is set with `-D` on the mvn command line. Surefire passes command-line user properties to the forked test JVM. If it does not, edit the defaults in the method.

**B2c. Workload.**
- Phase 1 puts 0.75·L in each of two local dirs: the sum is 1.5·L > L, but the per-disk maximum is 0.75·L < L.
- Phase 2 appends 16 KiB every 10 ms (about 1.6 MB/s) to dir 1 only. It reaches L after about 0.25·L / 1.6 MB/s: 0.16 s at 1 MiB, 0.66 s at 4 MiB.
- The writer stops at 4·L when nothing exits, which takes about 2–8 s.

**B2d. Observables and instruments.**
- `FileUtil.getDU` of each dir: the same function as the check, so the operand itself is measured.
- `exited`: the `ExitException` from `ExitUtil.terminate(69)`.
- The lag from crossing to exit.
- The task log lines "too much data in local scratch dir" and "Task exceeded the limits", in `target/surefire-reports/*-output.txt`.
- The `fsLimit` value itself is not printed separately. It appears in the log message.

**B2e. Procedure.**
1. Build per B2a.
2. For each knob set, run `cd $WORK/hadoop && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestTaskProgressReporter#testSingleDiskLimitBoundary -Ds4.limit=<L> -Ds4.kill=<k> -Ds4.interval=<ms>`.
3. Collect the `S4` lines and the log lines from `target/surefire-reports/org.apache.hadoop.mapred.TestTaskProgressReporter-output.txt`.
4. As a sanity check, run the stock `-Dtest=TestTaskProgressReporter#testScratchDirSize` once.

**B2f. Predictions.**

| L | kill | interval | Phase 1 | Phase 2 |
|---|---|---|---|---|
| 1 MiB | true | 100 ms | `exited=false` (du1 = du2 ≈ 786432) | `exited=true`; du1_at_stop in (1048576, 1048576 + 1.6 MB/s × ~0.25 s] ≈ ≤ 1.5 MiB; `lag_ms` ≤ about 2 × interval + 50 ≈ 250 |
| 4 MiB | true | 100 ms | as for 1 MiB | as for 1 MiB, with 4 MiB in place of 1 MiB |
| 1 MiB | true | 1000 ms | `exited=false` | `exited=true`; overshoot grows to ≈ 1.6 MB/s × ≤ 2 s ≈ ≤ 3.2 MB above L; `lag_ms` ≤ about 2100 |
| 1 MiB | false | 100 ms | `exited=false` | `exited=false`; du1_at_stop ≈ 4 MiB; exactly one WARN "too much data" line (the thread stops after it) |
| -1 | true | 100 ms | `exited=false` | `exited=false`; du1_at_stop ≈ 4 MiB; no "too much data" line |

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Kill rows exit, and du1_at_stop is just above L with lag ≈ ≤ 2 intervals | The mechanism works as traced (claim supported) |
| Phase 1 exits (max per dir < L, sum > L) | The check is not per-disk as traced: trace wrong |
| No exit with L ≥ 0, kill on, du1 ≫ L | The check does not enforce the limit: claim wrong |
| Exit with L = -1 or kill off | Something other than this key fired: investigate |
| du1_at_stop ≫ L + rate × 2 intervals | Overshoot larger than traced (for example the progress flag was not set) |

> **Amendment A3 (2026-12-03; B2f made decidable, before any reading).** Exact bounds per arm (cap = L for L > 0, else 1 MiB):
>
> | Arm | Phase 1 (all arms: `exited=false`, du1 = du2 = 0.75·cap = 786,432, or 3,145,728 for U2) | Phase 2 |
> |---|---|---|
> | U1 (1 MiB, kill, 100 ms) | as stated | `exited=true`; 1,048,576 < du1_at_stop ≤ 1,048,576 + 524,288; 0 ≤ `lag_ms` ≤ 250 |
> | U2 (4 MiB, kill, 100 ms) | as stated | `exited=true`; 4,194,304 < du1_at_stop ≤ 4,194,304 + 524,288; 0 ≤ `lag_ms` ≤ 250 |
> | U3 (1 MiB, kill, 1000 ms) | as stated | `exited=true`; 1,048,576 < du1_at_stop ≤ 1,048,576 + 3,355,443 (3.2 MiB); 0 ≤ `lag_ms` ≤ 2100 |
> | U4 (1 MiB, kill off, 100 ms) | as stated | `exited=false`; du1_at_stop = 4,194,304 |
> | U5 (L = −1, 100 ms) | as stated | `exited=false`; du1_at_stop = 4,194,304 |
>
> Log lines in each arm's `*-output.txt`: U1–U3 exactly one `too much data in local scratch dir` line, at ERROR, ending
> `the limit is <L>`, and at least one `Task exceeded the limits` line; U4 exactly one such line at WARN and no
> `Task exceeded the limits`; U5 none of either. U0 (`testScratchDirSize`): `Tests run: 1, Failures: 0, Errors: 0`.
>
> **Amendment A4 (2026-12-03; B2g completed with verdicts, before any reading).** Effect wording fixed here.
>
> | Row | Observation | Verdict — effect |
> |---|---|---|
> | UV0 | U0 fails, an arm prints no `S4` lines, or an `S4 cfg` value differs from the arm's knobs | Invalid: fix, restart the tier |
> | UV1 | every A3 cell holds | **Confirmed — caps** |
> | UV2 | a kill arm (U1–U3) ends `exited=false` with du1_at_stop ≥ 4 × L | **Refuted — does not cap** |
> | UV3 | any phase 1 reads `exited=true` (the sum over dirs, not the per-dir maximum, was compared) | Not confirmed — undetermined (trace wrong) |
> | UV4 | U4 or U5 reads `exited=true` | Not confirmed — undetermined (something else fired) |
> | UV5 | U1–U3 exit, but a du1_at_stop or `lag_ms` is outside A3's bound, or a log-line count differs | Not confirmed — caps (overshoot or path not as traced) |
> | UV6 | none of the above | Not confirmed — undetermined |

**B2h. Controls.**
- L = -1 (the thread is never created) and kill = false: same workload, no termination.
- Phase 1 rules out a sum-over-disks reading.
- Varying the interval separates detection latency from write rate.
- `testScratchDirSize` passing shows the harness is sound.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, pseudo-distributed: NameNode, DataNode, ResourceManager, one NodeManager, plus the JobHistory server (optional).
- JDK 8. Build a distribution in the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then untar `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop`.
- `$RUN` is a local disk with at least 15 GB free.
- `hadoop-env.sh`: `HADOOP_HEAPSIZE_MAX=1g`, `HADOOP_LOG_DIR=$RUN/logs`.
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$RUN/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$RUN/nn`, `dfs.datanode.data.dir=$RUN/dn`.
- `yarn-site.xml`:
  - `yarn.nodemanager.aux-services=mapreduce_shuffle`
  - `yarn.nodemanager.local-dirs=$RUN/nm-local` (exactly **one** dir, so per-disk equals per-node)
  - `yarn.nodemanager.log-dirs=$RUN/nm-logs`
  - `yarn.nodemanager.resource.memory-mb=8192`
  - `yarn.scheduler.minimum-allocation-mb=512`
  - `yarn.nodemanager.vmem-check-enabled=false`
  - `yarn.nodemanager.delete.debug-delay-sec=0`
- `mapred-site.xml`:
  - `mapreduce.framework.name=yarn`
  - `mapreduce.map.memory.mb=1024`, `mapreduce.reduce.memory.mb=1024`, `yarn.app.mapreduce.am.resource.mb=1024`
  - `mapreduce.map.java.opts=-Xmx800m`
  - `mapreduce.job.ubertask.enable=false`
  - `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$RUN/hadoop`
- If the host has less than 10 GB RAM free, reduce `yarn.nodemanager.resource.memory-mb` to 4096 (fewer concurrent maps).

> **Amendment A5 (2026-12-03; B3a, B3e — node setup, no reading involved).** No build: `cp -a` the node's distribution
> (`/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`) to `$R/hadoop` (`$RUN` = `$R`, A1). Configuration in
> `$R/conf` (a `cp -r` of `etc/hadoop`, then the B3a values), `HADOOP_PID_DIR=$R/pids`, `HADOOP_LOG_DIR=$R/logs/daemons`,
> `yarn.nodemanager.local-dirs=$R/nm-local`, `yarn.nodemanager.log-dirs=$R/nm-logs` (log aggregation off, the default).
> Daemons are started one by one (`hdfs --daemon start namenode`, `… datanode`, `yarn --daemon start resourcemanager`,
> `… nodemanager`, `mapred --daemon start historyserver`) from a shell with `ulimit -n 65536`, because SSH to `localhost`
> does not work on the node (no `start-dfs.sh`/`start-yarn.sh`). `hdfs dfsadmin -safemode wait` before teragen; `yarn node
> -list -all` must show one RUNNING node. Every wait loop has a timeout (appDir gone: 180 s; job: 20 min, then
> `yarn application -kill` and the run is Invalid). Stop in the reverse order with `--daemon stop`, then check that no
> NameNode/DataNode/ResourceManager/NodeManager/JobHistoryServer/MRAppMaster/YarnChild process is left. Script:
> `harness/cluster-run.sh`.

**B3b. Knobs.** All are per-job `-D` options; no restart is needed.
- `mapreduce.job.local-fs.single-disk-limit.bytes` ∈ {-1 (control), 536870912 (512 MiB), 1073741824 (1 GiB)}.
- `...check.kill-limit-exceed` ∈ {true, false (with 512 MiB)}.
- `...check.interval-ms` = 1000 and `mapreduce.task.progress-report.interval` = 1000, to tighten the overshoot. Do one extra 512 MiB run with the defaults (5000 / unset, which gives 6000) to show the latency term.

**B3c. Workload.**
- `teragen` 20,000,000 rows = 2.0 GB into HDFS. At a 128 MiB block size that is 15 splits.
- Then `terasort` with 1 reducer. Each map writes about 128 MiB of final map output (`output/<attempt>/file.out`) into the appDir, plus transient spills (`io.sort.mb` 100 → 2 spills and a merge per map). Map outputs stay until the job ends.
- So the appDir grows to about 2 GB or more with no limit. It passes 512 MiB after about 4 maps and 1 GiB after about 8, both reachable well before the job ends.
- Duration: about 2–5 min per run.

**B3d. Observables and instruments.**
- A sampler, every 0.5 s, of `du -sb --apparent-size` (no symlink following, matching `getDU`) on `$RUN/nm-local/usercache/$USER/appcache/application_*`, with timestamps, written to `du-<run>.log`.
- `df -B1 $RUN` as a cross-check.
- Job outcome and diagnostics from `mapred job -status <jobId>` and `yarn application -status <appId>`.
- Attempt list from `mapred job -list-attempt-ids <jobId> MAP failed` and the JHS UI. This shows the failing task has a single attempt (fast-fail).
- Container exit code 69 and the "too much data in local scratch dir" line in `$RUN/nm-logs/<appId>/<container>/syslog`. Use `grep -r "local scratch dir" $RUN/nm-logs`.
- The write rate R is the du slope of the control run.
- Not directly observable: the exact instant the check thread crosses. Infer it from the log timestamp.

> **Amendment A6 (2026-12-03; B3d — observables defined, before any reading).**
> - **Sampler**: every 0.5 s, `<epoch s.ns> <bytes>` with bytes = `du -sb --apparent-size` summed over
>   `$R/nm-local/usercache/$USER/appcache/application_*` (one application at a time; 0 when none), from before
>   submission until the appDir is gone. **peak** = the largest sampled value of the run.
> - **R** (write rate, B3d): from the control run C0, the largest increase of the sampled size over any window of at most
>   5.0 s, divided by 5 s (bytes/s).
> - **Attribution** of a failure: (i) at least one task container `syslog` under `$R/nm-logs/<appId>/` has the ERROR line
>   `too much data in local scratch dir=… the limit is <L>` and a `Task exceeded the limits` line; (ii) the AM `syslog`
>   has `exited : Task exceeded the limits` for that attempt (B3f's "diagnostics" are the attempt diagnostics, which the
>   AM log and the client's task-failure lines carry; the job-level diagnostics may only say "Task failed").
> - **Exit code 69**: the NodeManager log shows `Exit code: 69` for at least one container of the application.
> - **One attempt**: no attempt of the application has attempt number ≥ 1 (`attempt_…_[mr]_NNNNNN_1` or higher) in the AM
>   `syslog`, cross-checked with `mapred job -list-attempt-ids <jobId> MAP|REDUCE failed`.
> - **Job state**: the client's `completed successfully` / `failed with state FAILED` line and `yarn application -status`
>   (Final-State).

**B3e. Procedure.**
1. Format the NameNode, then `start-dfs.sh`, `start-yarn.sh`, `mapred --daemon start historyserver`. Check with `jps`.
2. Generate the input: `yarn jar $RUN/hadoop/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar teragen 20000000 /tg`.
3. For each knob set:
   1. Start the sampler: `while :; do echo "$(date +%s.%N) $(du -sb --apparent-size $RUN/nm-local/usercache/$USER/appcache/application_* 2>/dev/null | tr '\n' ' ')"; sleep 0.5; done > du-<run>.log &`.
   2. Run `yarn jar ...examples-3.4.2.jar terasort -Dmapreduce.job.reduces=1 -Dmapreduce.job.local-fs.single-disk-limit.bytes=<L> -Dmapreduce.job.local-fs.single-disk-limit.check.kill-limit-exceed=<k> -Dmapreduce.job.local-fs.single-disk-limit.check.interval-ms=1000 -Dmapreduce.task.progress-report.interval=1000 /tg /ts-<run>`.
   3. Record the exit status, job state and diagnostics.
   4. Stop the sampler and `hdfs dfs -rm -r -skipTrash /ts-<run>`.
   5. Wait until the appDir is gone before the next run.
4. Order the runs: control (-1) first, to get R and the peak; then 1 GiB; 512 MiB; 512 MiB with kill off; 512 MiB with default intervals.
5. Shut down: `mapred --daemon stop historyserver; stop-yarn.sh; stop-dfs.sh; jps`. Stop the sampler with `kill %1`.

> **Amendment A7 (2026-12-03; B3e step 4 — run names).** C0 = control (L = −1), C1 = 1 GiB, C2 = 512 MiB, C3 = 512 MiB
> kill off, C4 = 512 MiB with default intervals (the two interval `-D`s omitted). C0–C3 pass both 1000 ms `-D`s. Output
> paths `/ts-C0` … `/ts-C4`. Order as step 4.

**B3f. Predictions.**
- **L = -1:** the job succeeds. Peak appDir ≥ 1.8 GB (about 15 × 128 MiB map outputs plus transient spills). No "local scratch dir" lines.
- **L = 512 MiB, kill on, 1 s intervals:**
  - The job ends FAILED. The diagnostics contain "Task exceeded the limits" and "too much data in local scratch dir ... the limit is 536870912".
  - The failed task has 1 attempt (no retry), and its container exit code is 69.
  - The appDir peak satisfies 536870912 < peak ≤ 536870912 + R × (about 2 s + kill latency of about 3 s). This is far below the control peak, and the job never reaches the control's ≥ 1.8 GB.
- **L = 1 GiB:** the same as 512 MiB with 1073741824 in place of 536870912. The peak scales with L (peak₁G − peak₅₁₂M ≈ 512 MiB ± R × 5 s).
- **L = 512 MiB, kill off:** the job succeeds. The peak is the same as the control. WARN lines appear in task syslogs.
- **L = 512 MiB, default intervals:** the job fails. The overshoot is larger, about R × (5 + 6 + kill latency) s.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Limited runs fail with the diagnostics; peak ≈ L + R × (bounded latency), scaling with L; control peak ≥ 1.8 GB | Claim confirmed: usage follows the constraint |
| Limited run succeeds with peak ≥ 1.8 GB, kill on | Claim refuted: the limit does not cap job local-disk usage |
| Job fails but peak ≫ L + R × latency (for example near the control peak) | The cap fires too late to bound usage: positive estimate weakened |
| Failed task retried (more than 1 attempt) | Fast-fail path not as traced: the cap still holds per attempt, but the job-level bound is weaker |
| Kill-off run fails | Something else caps the job (for example NodeManager disk health): investigate |
| Control peak < 512 MiB | Workload did not reach the limit: not confirmed, so increase the teragen size |

> **Amendment A8 (2026-12-03; B3f made decidable, before any reading).** With peak and R as in A6:
> - C0: SUCCEEDED; peak ≥ 1,800,000,000 B; no `local scratch dir` line.
> - C2 (512 MiB): FAILED; attribution (A6) with `the limit is 536870912`; exit code 69 on at least one container; one
>   attempt (A6); 536,870,912 < peak ≤ 536,870,912 + 5 s × R; peak < C0 peak.
> - C1 (1 GiB): as C2 with 1,073,741,824; and |(peak_C1 − peak_C2) − 536,870,912| ≤ 5 s × R.
> - C3 (kill off): SUCCEEDED; peak ≥ 1,800,000,000 B and ≥ 0.8 × C0 peak ("the same as the control", with 20 % for
>   scheduling); at least one WARN `too much data in local scratch dir … the limit is 536870912` line in task syslogs; no
>   `Task exceeded the limits` line.
> - C4 (default intervals): FAILED with attribution (limit 536870912); 536,870,912 < peak ≤ 536,870,912 + 14 s × R
>   (5 + 6 + 3). Informative only (no verdict use): C4's overshoot against C2's, and the lag from the first sample above L
>   to the ERROR line (daemon and task logs are UTC, the node shell MST).
>
> **Amendment A9 (2026-12-03; B3g completed with verdicts, before any reading).**
>
> | Row | Observation | Verdict — effect |
> |---|---|---|
> | K0 | a daemon or the NodeManager not healthy, a limited run's `the limit is` value ≠ its L, a job killed by the 20-min timeout, or no sampler rows | Invalid: fix, restart the tier |
> | K1 | every A8 item holds | **Confirmed — caps** |
> | K2 | C1 or C2 SUCCEEDED with peak ≥ 1,800,000,000 B | **Refuted — does not cap** |
> | K3 | C1 or C2 FAILED but its peak ≥ 0.9 × C0 peak | Not confirmed — does not cap (fires too late) |
> | K4 | C1, C2 (and C4) FAILED with attribution and peaks below 0.9 × C0 peak, but a peak bound of A8 or the C1 − C2 difference misses | Not confirmed — caps (overshoot larger than traced) |
> | K5 | a failed task has more than one attempt | Not confirmed — caps (fast-fail not as traced; per-attempt cap) |
> | K6 | C0 or C3 FAILED | Not confirmed — undetermined (something else caps) |
> | K7 | C0 peak < 1,800,000,000 B | Not confirmed — undetermined (workload missed the control prediction; below 536,870,912 B the limit was never reached) |
> | K8 | a limited run FAILED without attribution or without exit code 69 | Not confirmed — undetermined |
> | K9 | none of the above | Not confirmed — undetermined |
>
> Rows are checked in the order K0, K2, K6, K7, K3, K5, K8, K4, K1, K9; the first that fits is the verdict.

**B3h. Controls.**
- The L = -1 and kill-off runs use the identical workload.
- The single NodeManager local dir removes the per-disk versus per-node ambiguity.
- Check `yarn node -list -all` before and after each run. The NodeManager disk-health checker (default 90% utilization) must not trip: keep `$RUN` below 50% full.
- `mapreduce.task.local-fs.write-limit.bytes` is left at -1, so the other local-write check cannot fire.
- Grep diagnostics for the exact message to attribute the failure to this check.

**B4. Risks and cleanup.**
- **Disk.** About 2 GB in HDFS plus up to about 2.5 GB of appcache per run on `$RUN`. Delete the outputs between runs and `rm -rf $RUN` at the end.
- **Location.** Never place data, logs or a build in the shared tree or on shared storage.
- **Ports.** Default Hadoop ports (9000, 9870, 8088, 8042, 19888) must be free. If another user's cluster is present, change them.
- **Leftover processes.** Stop all daemons and the sampler, then check that `jps` shows no NameNode, DataNode, ResourceManager, NodeManager, JobHistoryServer, MRAppMaster or YarnChild.
- **Unit tier.** It writes at most about 16 MiB under `target/test-dir` of the local copy, and the test deletes it.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Task.java (lines 585, 658, 700-1030)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (50-78, 370-374)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (74-101, 280-284)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/util/MRJobConfUtil.java (62-69)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/JobConf.java (559-561)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FileUtil.java (713-730)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/YarnChild.java (277-358)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/LocalContainerLauncher.java (413-416)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/YarnOutputFiles.java (44-57)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/TaskAttemptListenerImpl.java (295-309)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/job/impl/TaskImpl.java (1070-1095)
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/launcher/ContainerLaunch.java (308-318, 1620-1630)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapred/TestTaskProgressReporter.java (44-60, 160-265)
- https://issues.apache.org/jira/browse/MAPREDUCE-7022 (cited, not fetched)

## D. Stage-4 feedback

**2026-12-03, stage 4 run 1 on `pc72` (results: `~/writeup-hadoop/out/o47/results.md`).** Audit: Ready after amendments A1–A9
(above, dated 2026-12-03), frozen sha256 `c7e4064f69dc15c933cf272766e8c9979b1812258804dbe241a55e9d9d41819f`.

- **Unit tier: Confirmed — caps (UV1).** Kill arms exit just above L (U1 L + 229,376 B, lag 147 ms; U2 L + 212,992 B, 135 ms;
  U3 at 1000 ms L + 2,899,968 B, 1854 ms); phase 1 (sum over dirs 1.5 L, per-dir 0.75 L) never exits; kill off and L = −1 run
  to 4 MiB with one WARN line and no line respectively.
- **Cluster tier: Not confirmed — caps (K5).** C0 (L = −1) peak 4,805,278,010 B, SUCCEEDED; C1 (1 GiB) FAILED, peak
  1,681,380,483 B; C2 (512 MiB) FAILED, peak 929,155,689 B; C3 (kill off) SUCCEEDED, peak 4,824,260,106 B with 17 WARN lines;
  C4 (512 MiB, default intervals) FAILED, peak **12,173,866,613 B (2.53 × C0)**. Every failed task had **4 attempts**, against
  A3 step 7 / B3f's "1 attempt (no retry)".
- **Outcome class: weak true positive** (unit `caps`; cluster not settled). Owner call in the results file §8: C4 shows no cap at the
  default intervals.
- **Trace corrections for stage 3 (A3):** (1) step 7 is wrong for a running attempt: `TaskAttemptImpl`'s RUNNING →
  FAIL_FINISHING_CONTAINER transition on `TA_FAILMSG` (`TaskAttemptImpl.java:322-324`, `MoveContainerToFailedFinishingTransition`
  `:2454-2465`) calls `notifyTaskAttemptFailed(taskAttempt, false)`, dropping `fastFail`, so `TaskImpl` retries up to
  `maxattempts` (4). (2) "Gaps and overshoot" misses the task lifetime: the check thread only sets a status; a task that ends before
  the communication thread's next report wake with progress set (`Task.java:872-881`) is never killed (C4: all 16 maps logged the
  ERROR and then completed). (3) Failed attempts' local files stay until the application ends, so retries under the limit add
  usage (C4's retried reducer).

