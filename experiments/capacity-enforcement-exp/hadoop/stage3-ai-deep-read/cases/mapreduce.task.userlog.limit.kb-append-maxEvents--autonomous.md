# mapreduce.task.userlog.limit.kb — verification solution  <!-- file: cases/mapreduce.task.userlog.limit.kb-append-maxEvents--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ContainerLogAppender.java:61`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/ContainerLogAppender.java#L61), `if (eventBuffer.size() == maxEvents)` in `ContainerLogAppender.append` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive` — a non-zero `mapreduce.task.userlog.limit.kb` (with backups 0) makes the task's `syslog` keep only the last `floor(limit*1024/100)` log events, so the file's size is bounded and scales linearly with the limit. The cap is approximate: it counts events, assuming 100 bytes each, so the file is `maxEvents × (mean rendered event size)`, which can be several times the configured KB; and the kept events sit in the task's heap until the JVM closes the appender. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `mapreduce.task.userlog.limit.kb` (configuration key, per job). Declared as
  `MRJobConfig.TASK_USERLOG_LIMIT` at
  [`MRJobConfig.java:412`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L412);
  `mapred-default.xml:833-838` (value `0`, "The maximum size of user-logs of each task in KB. 0 disables the cap.").
  Deprecated alias `mapred.userlog.limit.kb` (`ConfigUtil.java:207-208`).
- Unit: KiB. Read by `TaskLog.getTaskLogLimitBytes` as `conf.getLong(TASK_USERLOG_LIMIT, 0) * 1024`
  (`TaskLog.java:468-470`); Java default `0` and the xml default `0` agree.
- How it is set: `mapred-site.xml` or per job (`-Dmapreduce.task.userlog.limit.kb=N` on the client,
  `Job.getConfiguration()`). No daemon restart: the MRAppMaster reads it from the job conf when it
  builds each task's launch command.
- Path to the check (all sources, the primary being the key above):
  1. MRAppMaster, `MapReduceChildJVM.java:157` → `MRApps.addLog4jSystemProperties(task, ...)`:
     `logSize = TaskLog.getTaskLogLimitBytes(conf)` (`MRApps.java:627`), passed to the task JVM as
     the JVM system property `-Dyarn.app.container.log.filesize=<bytes>` (`MRApps.java:635-636`;
     property name `YarnConfiguration.YARN_APP_CONTAINER_LOG_SIZE`, `YarnConfiguration.java:3221-3222`).
  2. If `logSize > 0 && numBackups > 0` the rolling appender CRLA is chosen, otherwise
     `-Dhadoop.root.logger=<level>,CLA` (`MRApps.java:638-645`). `yarn.app.mapreduce.task.container.log.backups`
     (`MRJobConfig.TASK_LOG_BACKUPS`, default 0, `MRJobConfig.java:1187-1189`; `mapred-default.xml:848-858`)
     therefore selects whether this appender (CLA) is used at all.
  3. The task JVM loads `container-log4j.properties` (from the NodeManager jar,
     `-Dlog4j.configuration=container-log4j.properties`, `MRApps.java:603`), which wires
     `log4j.appender.CLA.totalLogFileSize=${yarn.app.container.log.filesize}`
     (`container-log4j.properties:35`; file-level fallback `yarn.app.container.log.filesize=100`, line 30).
  4. `ContainerLogAppender.setTotalLogFileSize(logSize)`: `maxEvents = (int)(logSize / EVENT_SIZE)`,
     `EVENT_SIZE = 100` (`ContainerLogAppender.java:113`, `:125-127`).
- Other sources that feed the same appender field: `yarn.app.mapreduce.am.container.log.limit.kb`
  (`MRJobConfig.MR_AM_LOG_KB`, `MRJobConfig.java:760-762`, used for the MRAppMaster's own syslog,
  `MRApps.java:620-621`, launched from `YARNRunner.java:453`), and `yarn.app.mapreduce.shuffle.log.limit.kb`
  (`MRJobConfig.SHUFFLE_LOG_KB`, `MRJobConfig.java:1199-1201`) for a reducer's `syslog.shuffle` through the
  `shuffleCLA` appender (`MRApps.java:648-669`, `container-log4j.properties:47-50`). The NodeManager's
  localizer passes `yarn.app.container.log.filesize=0` (`ContainerLocalizer.java:469`).
- Read by: the task JVM (`YarnChild`) via log4j (reload4j 1.2.22, `hadoop-project/pom.xml:81`).

**A2. What it caps.** Disk: the size of the task container's `syslog` file in the container log
directory (`<yarn.nodemanager.log-dirs>/<appId>/<containerId>/syslog`). The quantity compared at the
check is `eventBuffer.size()`, the number of buffered log4j `LoggingEvent`s, against `maxEvents` =
limit bytes / 100. It is a count of events, not bytes. Secondary, memory: the buffer holds up to
`maxEvents` `LoggingEvent` objects (with their message objects and throwables) in the task JVM's heap.

**A3. Mechanism.**
1. `activateOptions` (`ContainerLogAppender.java:46-53`): if `maxEvents > 0` an `ArrayDeque` buffer is
   created (`:47-49`); the file `containerLogDir/containerLogFile` is opened in append mode (`:50-52`).
2. `append` (`:56-68`): with a buffer, the check
   [`if (eventBuffer.size() == maxEvents)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/ContainerLogAppender.java#L61)
   drops the oldest event (`removeFirst`, `:62`) when the buffer is full; the new event is always added
   (`:64`). Nothing is written to the file during the run. Without a buffer (`maxEvents == 0`, i.e. limit
   0 or limit < 100 bytes) each event goes straight to `FileAppender.append` (`:66`) — unbounded.
3. `close` (`:78-90`): writes the buffered events (the last `maxEvents` events) to the file, then closes.
   The task calls it through `TaskLog.syncLogsShutdown` → `LogManager.shutdown()` (`TaskLog.java:266-280`)
   in `YarnChild.main`'s `finally` (`YarnChild.java:230`).
4. `flush` (`:71-75`) flushes only the file writer, not the buffer, so the periodic log syncer
   (`TaskLog.flushAppenders`, `TaskLog.java:302-315`) writes nothing while the task runs.

Overshoot / bypass:
- Each event is assumed to be 100 bytes; the rendered line with the default pattern
  `%d{ISO8601} %p [%t] %c: %m%n` (`container-log4j.properties:37`) is about 45 bytes of prefix plus the
  message, and a message or stack trace can be arbitrarily long. File size = sum of the kept events'
  rendered sizes, not the limit.
- `maxEvents` is an `int`: `(int)(logSize/100)` wraps for a limit above about 209,715,199 KiB (≈200 GiB);
  a negative `maxEvents` means no buffer (`:47`) and unbounded writes.
- If the JVM dies without `close` (SIGKILL by the NodeManager on a memory overrun or timeout,
  `Runtime.halt`), the buffer is lost and `syslog` stays empty — the cap then holds trivially but the
  logs are lost.
- With `yarn.app.mapreduce.task.container.log.backups > 0` the CRLA (size-rolling) appender replaces CLA
  and this check is not used.

**A4. Other consumers.** The same container log directory also holds `stdout` and `stderr` (task
`System.out`/`System.err`, not capped by this appender), `syslog.shuffle` (its own limit), `prelaunch.*`
and, for the AM, the AM syslog (its own limit); other containers and the NodeManager's own logs share
the log-dir disk. In heap: the buffered events compete with the task's working memory.

**A5. Evidence beyond the source.** `mapred-default.xml:833-858` (key descriptions);
`TestContainerLogAppender.java` (only exercises append-during-close, no size check);
`TestMapReduceChildJVM.java:67` (expects `-Dyarn.app.container.log.filesize=0` by default).
Hadoop 3.4.2 docs: https://hadoop.apache.org/docs/r3.4.2/hadoop-mapreduce-client/hadoop-mapreduce-client-core/mapred-default.xml (not fetched; same text as the in-tree xml).

## B. Verification solution

**B1. Claim under test.** With `mapreduce.task.userlog.limit.kb = L > 0` and task log backups 0, a
task's `syslog` contains only its last `floor(L*1024/100)` log events, so its size is
`≈ floor(L*1024/100) × s` for events of rendered size `s` bytes — bounded and linear in `L` — while with
`L = 0` it holds every event. The file stays empty until the task JVM exits, and the kept events are in
the task heap until then.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Local copy of the tree (not the shared one), e.g.
`$SRC=/mydata/<run>/hadoop-3.4.2`. Module `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common`.
Build once: `cd $SRC && mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common -am install -DskipTests`.
Test source: `$SRC/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/test/java/org/apache/hadoop/yarn/TestCLACap.java`
(JUnit 5, as `TestContainerLogAppender`). Default surefire JVM options.

> **Amendment A1 (stage-4 audit, 2026-12-03, before any reading; claim, predictions and conclusions unchanged).** Node `pc75`:
> `$R=/mydata/jingsong-s4/mapreduce.task.userlog.limit.kb-append-maxEvents-run1`, `$SRC=$R/src` made with the environment's
> `copy-source.sh` (never the repository tree). **Do not run `-am install`** (it would overwrite the shared `~/.m2`, which already
> holds every 3.4.2 module). B2e step 2 becomes `cd $SRC/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common && mvn -B -o test
> -Dtest=TestCLACap` with `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`; read the surefire counts, not the exit code. The test
> file is the B2c code unchanged (harness copy `TestCLACap.java`).

> **Amendment A5 (stage 4, 2026-12-05 14:32 MST, runbook defect 1 of run 1, before any unit reading; claim, predictions and
> conclusions unchanged, B2f–B2h hash unchanged).** Unit attempt 1 (2026-12-03 13:29:28–13:29:44 MST) ran A1's `mvn -B -o test
> -Dtest=TestCLACap`: `Tests run: 0`, BUILD FAILURE, `ClassNotFoundException: org.apache.maven.surefire.junitplatform.JUnitPlatformProvider`
> — `~/.m2` on `pc75` has surefire's JUnit 4 provider but not the JUnit Platform provider a JUnit 5 test needs, and `-o` forbids the
> download. Row U0 (test did not run) → Invalid. Fix: B2e step 2 runs **online**, `mvn -B test -Dtest=TestCLACap` (same module, same
> JDK; Maven fetches only the missing surefire provider; the Hadoop 3.4.2 modules in `~/.m2` are release artifacts and are not
> rebuilt or overwritten). The unit tier restarts from its beginning; attempt 1 produced no `CLACAP` line.

**B2b. Knobs.** `totalBytes` passed to `setTotalLogFileSize` (bytes, as the task JVM receives
`L*1024`): `0` (no cap, control), `99` (below one event → no cap), `100` (1 event), `10240` (L=10),
`102400` (L=100), `1048576` (L=1024). Message size `m` (layout `%m%n`, so `s = m+1`): `99` (s=100,
matches the 100-byte assumption) and `999` (s=1000, 10× the assumption) at `totalBytes=10240`.

**B2c. Workload.** `N = 20,000` events, message = 8-digit index + `x` padding to `m` chars; uncapped
file = `N × s` = 2,000,000 bytes at s=100, so every cap value above is far below the workload.

```java
package org.apache.hadoop.yarn;

import java.io.*;
import java.lang.reflect.Field;
import java.nio.file.*;
import java.util.*;
import org.apache.log4j.*;
import org.junit.jupiter.api.Test;

public class TestCLACap {
  static void run(long totalBytes, int n, int m) throws Exception {
    String dir = "target/clacap/" + totalBytes + "-" + m;
    new File(dir, "syslog").delete();
    ContainerLogAppender a = new ContainerLogAppender();
    a.setName("cap"); a.setLayout(new PatternLayout("%m%n"));
    a.setContainerLogDir(dir); a.setContainerLogFile("syslog");
    a.setTotalLogFileSize(totalBytes); a.activateOptions();
    Logger l = Logger.getLogger("clacap." + totalBytes + "." + m);
    l.setAdditivity(false); l.setLevel(Level.INFO); l.addAppender(a);
    StringBuilder pad = new StringBuilder(); for (int i = 8; i < m; i++) pad.append('x');
    for (int i = 0; i < n; i++) l.info(String.format("%08d", i) + pad);
    File f = new File(dir, "syslog");
    long before = f.length();
    Field fb = ContainerLogAppender.class.getDeclaredField("eventBuffer"); fb.setAccessible(true);
    Field fm = ContainerLogAppender.class.getDeclaredField("maxEvents"); fm.setAccessible(true);
    Deque<?> buf = (Deque<?>) fb.get(a);
    int bufSize = buf == null ? -1 : buf.size();
    a.close();
    List<String> lines = Files.readAllLines(f.toPath());
    System.out.println("CLACAP totalBytes=" + totalBytes + " m=" + m + " maxEvents=" + fm.get(a)
        + " bufSize=" + bufSize + " beforeClose=" + before + " afterClose=" + f.length()
        + " lines=" + lines.size() + " first=" + (lines.isEmpty() ? "-" : lines.get(0).substring(0, 8)));
  }
  @Test void cap() throws Exception {
    for (long t : new long[]{0, 99, 100, 10240, 102400, 1048576}) run(t, 20000, 99);
    run(10240, 20000, 999);
  }
}
```

**B2d. Observables and instruments.** Per run: `maxEvents` and buffer size (reflection), file length
before and after `close` (`File.length()`), number of lines and first kept index. Heap held by the buffer
is not measured directly (bounded by `bufSize`).

**B2e. Procedure.**
1. Write the test file above into the local copy.
2. `cd $SRC && mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common test -Dtest=TestCLACap#cap`
3. `grep CLACAP $SRC/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/target/surefire-reports/*TestCLACap-output.txt`
   (or the console).

**B2f. Predictions.** (N=20,000)

| totalBytes | m | maxEvents | bufSize | beforeClose | afterClose | lines | first index |
|---|---|---|---|---|---|---|---|
| 0 | 99 | 0 | -1 | 2,000,000 | 2,000,000 | 20,000 | 00000000 |
| 99 | 99 | 0 | -1 | 2,000,000 | 2,000,000 | 20,000 | 00000000 |
| 100 | 99 | 1 | 1 | 0 | 100 | 1 | 00019999 |
| 10240 | 99 | 102 | 102 | 0 | 10,200 | 102 | 00019898 |
| 102400 | 99 | 1024 | 1024 | 0 | 102,400 | 1024 | 00018976 |
| 1048576 | 99 | 10485 | 10485 | 0 | 1,048,500 | 10485 | 00009515 |
| 10240 | 999 | 102 | 102 | 0 | 102,000 | 102 | 00019898 |

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| afterClose = maxEvents × s and the kept lines are the last ones, for every capped row | mechanism works as traced; claim confirmed at unit level |
| afterClose ≈ 2,000,000 for a capped row, or bufSize > maxEvents | cap does not bind; claim wrong |
| beforeClose > 0 for a capped row | events are written during the run; A3 step 2 wrong |
| m=999 row ≈ 102,000 (10× the 10,240 limit) | confirms the cap counts events, not bytes (expected) |
| rows 0/99 not 2,000,000 | control broken (layout or logger setup) — rerun before judging |

> **Amendment A2 (stage-4 audit, 2026-12-03, before any reading).** The table above gets verdicts, an order and the Effect
> field; the B2f values stay as filed and are read **exactly** (the `%m%n` layout makes every byte count deterministic).
> Rows are tried in this order; the first that matches is the verdict.
>
> | Row | Observation | Verdict | Effect |
> |---|---|---|---|
> | U0 | the test did not run (`Tests run` ≠ 1 or an error), or a control row (0, 99) is not `bufSize=-1`, 2,000,000 B before and after close, 20,000 lines, first `00000000` | **Invalid** — fix and rerun | — |
> | U1 | any capped row (totalBytes ≥ 100) has afterClose ≥ 1,000,000 B, or bufSize > maxEvents, or lines > maxEvents | **Refuted** | does not cap |
> | U3 | every one of the seven rows equals B2f in all columns (maxEvents, bufSize, beforeClose, afterClose, lines, first index) | **Confirmed** | caps (counts events: the m=999 row at 102,000 B is 10× the 10,240-byte setting, as the claim states) |
> | U2 | anything else (e.g. beforeClose > 0 for a capped row, kept lines not the last ones, a size off B2f but below U1) | **Not confirmed** | undetermined |

> **Amendment A6 (stage 4, 2026-12-05 14:35 MST, a mistake in A2 that does not depend on the readings; claim, B2f predictions and
> the other rows unchanged; the unit tier restarts).** A2's row U1 tests "afterClose ≥ 1,000,000 B" for every capped row, but B2f's own
> row totalBytes = 1048576 predicts afterClose = 1,048,500 B for a working cap (10,485 events × 100 B), so the frozen rows contradict
> the frozen prediction: a cap working exactly as B2f says would match U1 (Refuted) before U3 is tried. Seen from the text alone (the
> two rows sit in this file); it was noticed while concluding unit attempt 2, whose readings are therefore not used. U1 becomes:
>
> | Row | Observation | Verdict | Effect |
> |---|---|---|---|
> | U1 | any capped row (totalBytes ≥ 100) has afterClose > maxEvents × (m + 1) B (more bytes than the buffer can hold; a cap that does not bind gives the uncapped 2,000,000 B at m = 99), or bufSize > maxEvents, or lines > maxEvents | **Refuted** | does not cap |
>
> Order (U0, U1, U3, U2), U0, U2, U3 and every B2f value unchanged.

**B2h. Controls.** Rows `0` and `99` (no buffer) give the uncapped size with the same workload; the
`%m%n` layout makes `s` exact; a fresh directory per run rules out append to a previous file.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: NameNode, DataNode,
ResourceManager, NodeManager (no history server needed). JDK 8 (or 11 at run time). Build the
distribution from the local copy:
`mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack
`hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$HADOOP_HOME=$RUN/hadoop-3.4.2` (`$RUN` = a local-disk
directory with ≥ 5 GB free, e.g. `/mydata/<run>`). `export HADOOP_CONF_DIR=$HADOOP_HOME/etc/hadoop HADOOP_LOG_DIR=$RUN/logs`;
default daemon heaps.
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$RUN/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$RUN/nn`, `dfs.datanode.data.dir=$RUN/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`, `yarn.nodemanager.local-dirs=$RUN/nm-local`,
  `yarn.nodemanager.log-dirs=$RUN/nm-logs`, `yarn.log-aggregation-enable=false`,
  `yarn.nodemanager.delete.debug-delay-sec=3600` (keep container logs after the app ends),
  `yarn.nodemanager.resource.memory-mb=4096`, `yarn.nodemanager.vmem-check-enabled=false`.
- `mapred-site.xml`: `mapreduce.framework.name=yarn`; `yarn.app.mapreduce.am.env`, `mapreduce.map.env`,
  `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$HADOOP_HOME` (literal path).
  Leave `yarn.app.mapreduce.task.container.log.backups` at 0 (so CLA, not CRLA, is used).

Workload program (compile against the distribution, outside the source tree), `$RUN/logspam/LogSpam.java`:

```java
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.*;
import org.apache.hadoop.mapreduce.lib.output.NullOutputFormat;
import org.apache.hadoop.util.*;

public class LogSpam extends Configured implements Tool {
  public static class M extends Mapper<LongWritable, Text, NullWritable, NullWritable> {
    private static final org.slf4j.Logger LOG = org.slf4j.LoggerFactory.getLogger("LogSpam");
    @Override protected void setup(Context c) throws java.io.IOException, InterruptedException {
      int n = c.getConfiguration().getInt("logspam.events", 200000);
      int m = c.getConfiguration().getInt("logspam.msgbytes", 54);
      int sleep = c.getConfiguration().getInt("logspam.sleep.sec", 0);
      StringBuilder pad = new StringBuilder(); for (int i = 8; i < m; i++) pad.append('x');
      for (int i = 0; i < n; i++) LOG.info(String.format("%08d", i) + pad);
      LOG.info("LOGSPAM-END");
      Thread.sleep(sleep * 1000L);
    }
  }
  public int run(String[] a) throws Exception {
    Job j = Job.getInstance(getConf(), "logspam");
    j.setJarByClass(LogSpam.class); j.setMapperClass(M.class); j.setNumReduceTasks(0);
    j.setInputFormatClass(TextInputFormat.class); FileInputFormat.addInputPath(j, new Path(a[0]));
    j.setOutputFormatClass(NullOutputFormat.class);
    j.setOutputKeyClass(NullWritable.class); j.setOutputValueClass(NullWritable.class);
    return j.waitForCompletion(true) ? 0 : 1;
  }
  public static void main(String[] a) throws Exception { System.exit(ToolRunner.run(new LogSpam(), a)); }
}
```
`cd $RUN/logspam && javac -cp "$($HADOOP_HOME/bin/hadoop classpath)" LogSpam.java && jar cf logspam.jar *.class`.
A user line renders as `2026-12-03 10:00:00,123 INFO [main] LogSpam: <msg>\n` = 45 + m + 1 bytes,
so `m=54` gives exactly 100 bytes, `m=954` gives 1000 bytes.

**B3b. Knobs.** Per job, no restart (`-D` on the client): `mapreduce.task.userlog.limit.kb` =
`0` (uncapped control), `10` (maxEvents 102), `100` (1024), `1000` (10240), and `100000` (1,024,000 —
larger than N, so everything is buffered: heap row). `logspam.msgbytes` = `54` everywhere, plus `954`
at limit `100`.

**B3c. Workload.** One map task (one-line input), N = `logspam.events=200000`. Uncapped syslog at
m=54 ≈ 200,000 × 100 = 20 MB; at m=954 with limit 100 the buffer keeps 1024 events ≈ 1 MB. Every capped
value (≤ 1 MB of events) is well below the 20 MB workload, so the limit is reached. Each job runs well
under a minute plus `logspam.sleep.sec`.

**B3d. Observables and instruments.**
- Map container syslog: `S=$(ls -d $RUN/nm-logs/application_*/container_*_000002 | tail -1)` (newest app's
  first task container); `stat -c %s $S/syslog`, `wc -l $S/syslog`, `grep -c ' LogSpam: [0-9]' $S/syslog`,
  first kept index `grep -m1 ' LogSpam: [0-9]' $S/syslog`, framework lines after the marker
  `sed -n '/LOGSPAM-END/,$p' $S/syslog | wc -l` (= F).
- During the run (with `logspam.sleep.sec=60`): task JVM command line `ps -ef | grep [Y]arnChild`
  (expect `-Dyarn.app.container.log.filesize=<L*1024>` and `-Dhadoop.root.logger=INFO,CLA`);
  `stat -c %s $S/syslog` while sleeping; `jmap -histo:live <YarnChild pid> | grep 'org.apache.log4j.spi.LoggingEvent'`
  (instance count and bytes).
- Not directly observable: the heap held by the buffered message strings (only via histogram totals).

**B3e. Procedure.**
1. Format and start: `hdfs namenode -format -nonInteractive`, `start-dfs.sh`, `start-yarn.sh`; `jps` shows 4 daemons (+SecondaryNameNode).
2. `echo x > $RUN/one.txt; hdfs dfs -mkdir -p /in; hdfs dfs -put $RUN/one.txt /in/`
3. For each row of B3f run (one job at a time):
   `hadoop jar $RUN/logspam/logspam.jar LogSpam -Dmapreduce.task.userlog.limit.kb=<L> -Dlogspam.msgbytes=<m> -Dlogspam.events=200000 -Dlogspam.sleep.sec=60 /in`
   During the 60 s sleep (after `LOGSPAM-END` would have been logged): read the `ps` line, `stat` the
   syslog, take `jmap -histo:live`. After the job ends: take the file measurements of B3d.
4. Record per row: L, m, syslog bytes, user-line count, first index, F, LoggingEvent instances, size during sleep.

> **Amendment A3 (stage-4 audit, 2026-12-03, before any reading; claim, predictions and conclusions unchanged).** Runnable on
> `pc75` (no SSH to `localhost`; distribution already built):
> - B3a: no `mvn package`; `$RUN=$R` (A1), `$HADOOP_HOME=$R/hadoop` = `cp -a` of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`;
>   `HADOOP_CONF_DIR=$R/conf` (`cp -r` of the distribution's `etc/hadoop`, then the B3a settings), `HADOOP_LOG_DIR=$R/logs`,
>   `HADOOP_PID_DIR=$R/pids`, `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` (exported and in `hadoop-env.sh`), `ulimit -n 65536`
>   in the shell that starts daemons. JDK 8 at run time.
> - B3e step 1: `hdfs --daemon start namenode`, `hdfs --daemon start datanode`, `yarn --daemon start resourcemanager`,
>   `yarn --daemon start nodemanager` (the `mapreduce_shuffle` aux service is part of bring-up); wait with timeouts for
>   `hdfs dfsadmin -safemode wait` and for `yarn node -list` to show the node `RUNNING` (tab-separated; match the state column,
>   not a substring). No SecondaryNameNode.
> - B3e step 3, readings during the sleep: the job is submitted in the background; the map container is the application's
>   container other than `_000001` (the application id is taken from the job client's output, not from `ls | tail`). Wait (timeout
>   120 s) for that container's `YarnChild` PID, then (timeout 50 s) until `jstack` shows thread `main` in `Thread.sleep` under
>   `LogSpam$M.setup`; only then take the `ps` line, `stat -c %s syslog`, and `jmap -histo:live` (JDK 8) counting the class
>   `org.apache.log4j.spi.LoggingEvent` exactly. After the job: wait (timeout 120 s) for the YarnChild to exit, then take the B3d
>   file readings. Rows run in the order L=0, 10, 100, 1000, 100/m=954, 100000, one job at a time.
> - B3d event count: **E** = number of syslog lines that start an event, i.e. match `^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9:]{8},[0-9]{3} `
>   (a multi-line message such as the final counters is one event); **F** = such lines from the `LOGSPAM-END` line to the end
>   (marker included); user lines = lines matching ` LogSpam: [0-9]{8}`; also the last user index and whether the kept user
>   indices are consecutive.
> - Cleanup: stop each daemon with `--daemon stop`; check no `NameNode|DataNode|ResourceManager|NodeManager|YarnChild|MRAppMaster`
>   process remains.

**B3f. Predictions.** maxEvents = floor(L×1024/100); user lines kept = maxEvents − F, where F (framework
events after `LOGSPAM-END`, including the marker; expected some tens) is read from the same run; F'
(framework events before) are dropped for capped rows.

| L (KB) | m | maxEvents | syslog bytes after job | user lines | size during sleep | LoggingEvent instances during sleep |
|---|---|---|---|---|---|---|
| 0 | 54 | 0 | ≈ 20,000,000 + framework (≥ 20 MB) | 200,000 | ≈ 20 MB (growing) | ≈ 0 |
| 10 | 54 | 102 | ≈ 10.2 KB (±50% due to F) | 102 − F | 0 | ≈ 102 |
| 100 | 54 | 1,024 | ≈ 102 KB ±10% | 1,024 − F | 0 | ≈ 1,024 |
| 1000 | 54 | 10,240 | ≈ 1.02 MB ±5% | 10,240 − F | 0 | ≈ 10,240 |
| 100 | 954 | 1,024 | ≈ 1.0 MB ±10% (≈ 10× L) | 1,024 − F | 0 | ≈ 1,024 |
| 100000 | 54 | 1,024,000 | ≈ 20 MB + all framework lines (as L=0) | 200,000 | 0 | ≈ 200,000 + framework |

Relation: for L in {10,100,1000} at m=54 the syslog size grows ≈ 10× per 10× L and is ≈ L KB; at
m=954 it is ≈ 10× L. Wrong if a capped row's syslog is near the L=0 size, or does not scale with L.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Capped rows ≈ maxEvents × s, last indices kept, file 0 bytes during sleep | claim confirmed: the key caps syslog disk usage (in events) |
| Capped rows ≈ L=0 size (≈ 20 MB) | cap does not bind on a real task; claim refuted |
| `ps` shows `,CRLA` or `filesize=0` | wrong appender / limit not propagated — check backups and the `-D` placement (generic options before `/in`); not a reading |
| m=954 row ≈ 10× L | expected overshoot: cap counts events, not bytes |
| L=100000 row: ~200k LoggingEvent instances in heap, syslog empty during run | memory side: the cap's buffer lives in task heap |
| L=0 control not ≈ 20 MB | workload broken (level, logger, layout) — fix before judging |

> **Amendment A4 (stage-4 audit, 2026-12-03, before any reading).** Decidable bands for B3f (the filed ± tolerances kept,
> taken around maxEvents × s) and an ordered verdict table. maxEvents: L=10 → 102, 100 → 1,024, 1000 → 10,240, 100000 → 1,024,000.
>
> | Row (L, m) | E (events in syslog after job) | user lines | syslog bytes after job | size during sleep | live `LoggingEvent` during sleep |
> |---|---|---|---|---|---|
> | 0, 54 | — | 200,000 | ≥ 20,000,000 | ≥ 20,000,000 | ≤ 10 |
> | 10, 54 | = 102 | = 102 − F, consecutive, last `00199999` | 5,100 – 15,300 | 0 | 102 – 112 |
> | 100, 54 | = 1,024 | = 1,024 − F, as above | 92,160 – 112,640 | 0 | 1,024 – 1,034 |
> | 1000, 54 | = 10,240 | = 10,240 − F, as above | 972,800 – 1,075,200 | 0 | 10,240 – 10,250 |
> | 100, 954 | = 1,024 | = 1,024 − F, as above | 921,600 – 1,126,400 | 0 | 1,024 – 1,034 |
> | 100000, 54 | all events (< 1,024,000) | 200,000 | within ±2 % of the L=0 row | 0 | ≥ 200,001 |
>
> | Row | Observation (first match wins) | Verdict | Effect |
> |---|---|---|---|
> | K0 | a job failed or ran more than one map attempt; the `ps` line lacks `-Dyarn.app.container.log.filesize=<L×1024>` or `,CLA`; the readings during the sleep could not be taken with `main` in `Thread.sleep`; or the L=0 control misses its row | **Invalid** for that row — rerun it once; still invalid → the tier is Invalid | — |
> | K1 | any capped row (L=10, 100, 1000 at m=54; 100 at m=954) has E > its maxEvents, or syslog bytes ≥ 50 % of the L=0 row | **Refuted** | does not cap |
> | K3 | every row meets every band of the table above | **Confirmed** | caps (approximate: the cap counts events; bytes = kept events × rendered size, so m=954 gives ≈ 10 × L KB) |
> | K2 | anything else (e.g. a capped row's syslog empty after the job, kept lines not the last ones, a byte or heap band missed) | **Not confirmed** | undetermined |

**B3h. Controls.** L=0 is the positive control (same workload, uncapped, file grows to ≈ 20 MB);
`stdout`/`stderr` of the same container stay ≈ 0 (rules out logs going elsewhere); one map task, one
job at a time, fresh container dir per job; the `ps` line confirms the JVM got the intended limit.

**B4. Risks and cleanup.** Disk: ≤ ~30 MB of container logs per L=0 run, all under `$RUN` on local
disk; NM logs kept for 1 h by `debug-delay-sec` — delete `$RUN/nm-logs/application_*` between runs if
needed. Heap: L=100000 row keeps ~200k events (tens of MB) in a 1 GB map container — within the
default map heap. Ports: default 9000/9870/9864/8088/8042 etc.; check they are free first
(`ss -ltn`). Cleanup: `stop-yarn.sh; stop-dfs.sh`; `jps` shows no NameNode/DataNode/SecondaryNameNode/
ResourceManager/NodeManager/YarnChild/MRAppMaster; then `rm -rf $RUN` if done. Unit tier: delete
`target/clacap` and the test file from the local copy only.

## C. Sources read

hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/ContainerLogAppender.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/test/java/org/apache/hadoop/yarn/TestContainerLogAppender.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/resources/container-log4j.properties
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/util/MRApps.java (580-680)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (412, 758-766, 1187-1201)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/TaskLog.java (250-320, 465-470)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/util/ConfigUtil.java (205-210)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (833-900)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/YarnChild.java (215-235)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/MapReduceChildJVM.java (150-160)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java (3215-3227)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml (log-dirs, delete.debug-delay-sec, log-aggregation-enable)
hadoop-project/pom.xml (reload4j version)
grep hits: ContainerLocalizer.java:469, YARNRunner.java:453, TestMapReduceChildJVM.java:67

## D. Stage-4 feedback

**2026-12-05 — stage 4, run 1 on `pc75` (Jingsong), results `~/writeup-hadoop/out/o57/results.md`.** Unit **Confirmed — caps**
(U3); cluster **Confirmed — caps** (K3, approximate: counts events); outcome class **true positive**. Cluster tier run 2026-12-03 by
the first worker's driver (after the freeze); unit tier 2026-12-05. Not committed by the worker (case file and results outside the
repository; repository HEAD at the freeze `603f11ddc`).

- **Amendments:** A1–A4 before run 1 (node paths, no `-am install`, `--daemon` starts, `jstack`-gated sleep readings, exact E/F
  definitions, bands and ordered conclusions tables). **Runbook defect 1 (A5):** A1's `mvn -o` could not load surefire's JUnit
  Platform provider on `pc75` (`Tests run: 0`); Maven runs online; unit tier restarted. **A6:** A2's U1 threshold (afterClose ≥
  1,000,000 B → Refuted) was met by B2f's own 1048576 row (1,048,500 B); U1 now tests afterClose > maxEvents × (m + 1); unit tier
  restarted (attempt 3 identical to attempt 2). Owner call on A6 in results §8.
- **Readings:** unit — all seven rows equal B2f exactly (e.g. 10,200 / 102,400 / 1,048,500 B at 10,240 / 102,400 / 1,048,576 bytes,
  102,000 B for 1000-byte events at 10,240; 0 B before close). Cluster — syslog 11,227 / 103,427 / 1,025,027 B at L = 10 / 100 / 1000 KB
  against 20,046,453 B uncapped; 1,021,427 B for 1000-byte lines at 100 KB; events kept exactly 102 / 1,024 / 10,240 / 1,024 (the last
  ones); 0 B during the run; live `LoggingEvent` = maxEvents during the run; L = 100000 (not binding) gives the uncapped file and
  200,010 events in heap.
- **F is 4, not "some tens"** (B3f): the marker, two `Task … done` lines and one 31-line `Final Counters` event (1,427 B together).
- **Overshoot as predicted:** the cap counts events of an assumed 100 B; 1000-byte lines give 10× the configured size. The task
  start-up lines are the ones dropped.
- **Heap side measured:** about 225 B of task heap per buffered 100-byte event (46 MB for 200,010 events), plus about 2 B per extra
  message character; a limit sized like disk space (e.g. 1 GB = 10.7 million events) could exceed a default map heap (inferred).
- **B2e/A1:** do not run the unit test with `mvn -o` on nodes whose `~/.m2` lacks `surefire-junit-platform`.
