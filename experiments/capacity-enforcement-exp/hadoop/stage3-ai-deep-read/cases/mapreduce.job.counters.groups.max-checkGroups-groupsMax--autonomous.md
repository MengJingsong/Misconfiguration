# mapreduce.job.counters.groups.max — verification solution  <!-- file: cases/mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`Limits.java:117`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/counters/Limits.java#L117) — `if (size > groupsMax)` in `Limits.checkGroups(int)` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive` — the key bounds the number of user (non-framework) counter-group objects that one `Counters` instance can hold to `groupsMax + 1` in the task JVM, and to `groupsMax` in what the MR ApplicationMaster accepts over the umbilical RPC; the AM's (and JobHistory server's) heap for retained counter groups therefore follows the key. Each group is small (hundreds of bytes), so the effect is visible per group and in aggregate over many task attempts, not as a large per-task saving. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `mapreduce.job.counters.groups.max`; kind: configuration key (int, a count of counter groups).
- First declared: [`MRJobConfig.java:660`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L660) (`COUNTER_GROUPS_MAX_KEY`), default constant `COUNTER_GROUPS_MAX_DEFAULT = 50` at `MRJobConfig.java:661`.
- `*-default.xml`: **no entry** for this key in `mapred-default.xml` (only `mapreduce.job.counters.max` = 120 at `mapred-default.xml:1356-1360`). So the Java default 50 is what applies unless a site/job file sets it; there is no constant-vs-XML conflict.
- Read once per JVM into the static `Limits.GROUPS_MAX` (`Limits.java:49`) by `Limits.init(Configuration)` (`Limits.java:40-53`); `isInited` makes later `init` calls no-ops (`Limits.java:41,52`), so a JVM never re-reads it.
- Which configuration each process uses (important):
  - **Task JVM (`YarnChild`)**: `Limits.init(job)` with the job's `job.xml` (`YarnChild.java:82-83`), so a per-job `-D mapreduce.job.counters.groups.max=N` or the submitter's `mapred-site.xml` value applies.
  - **MR ApplicationMaster, JobHistory server, clients**: nobody calls `Limits.init` with a conf, so the first getter calls `init(null)` → `new JobConf()` (`Limits.java:42-44,69-73`), which loads only the default resources `mapred-default.xml`, `mapred-site.xml`, `yarn-default.xml`, `yarn-site.xml` from the classpath (`ConfigUtil.java:41-46`). The AM adds `job.xml` only as an instance resource (`MRAppMaster.java:1672-1673`), so the **AM ignores the per-job value** and uses the `mapred-site.xml` found on its classpath (the NM host's `HADOOP_CONF_DIR`).
- How set: `mapred-site.xml` (all JVMs) or per-job `-D` (task JVMs only). No daemon restart for AM/tasks (each job starts new JVMs); the JobHistory server reads it at its own first use, so it needs a restart to pick up a change. Not refreshable.
- Related: `mapreduce.job.counters.max` (`MRJobConfig.java:651-652`, default 120) caps the counter count per `Counters` object through the same `Limits` instance; group/counter name lengths are capped by `mapreduce.job.counters.group.name.max` (128) and `mapreduce.job.counters.counter.name.max` (64) (`MRJobConfig.java:654-658`, applied in `Limits.filterName`, `Limits.java:83-93`).

**A2. What it caps.** The number of **user counter groups** (groups in `AbstractCounters.groups`, i.e. not framework/file-system groups, which live in the unchecked `fgroups` map, `AbstractCounters.java:69-72`) in one `Counters` object. The compared quantity is `size = groups.size() + 1` (the group about to be added). The resource is JVM heap: each group is an `AbstractCounterGroup` subclass with name/display-name strings and a `ConcurrentSkipListMap` of counters (`AbstractCounterGroup.java:49-58`). Holders: the task's own `Counters` (task heap), the AM's per-attempt `reportedStatus.counters` (`TaskAttemptImpl.java:1337,1474`; built from the task's report at `TaskAttemptListenerImpl.java:439-440`) and job aggregates (`JobImpl.java:794-818,1781-1811`), and the JobHistory server's parsed job (`EventReader.java:188-193`).

**A3. Mechanism.**
1. Every `AbstractCounters` has its own `Limits` instance (`AbstractCounters.java:90`), shared with all its groups.
2. A new user group is checked at three sites before it is inserted: `addGroup(G)` (`AbstractCounters.java:130-131`), `getGroup(String)` — the path behind `findCounter(group, name)`, `Reporter.incrCounter`, `Context.getCounter` (`AbstractCounters.java:212-232`, via `mapred/Counters.java:479` and `Task.java:703-721`) — and `readFields` (deserialization, `AbstractCounters.java:310-316`).
3. The check, [`Limits.java:117`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/counters/Limits.java#L117): `if (size > groupsMax)` records `firstViolation = new LimitExceededException("Too many counter groups: " + size + " max=" + groupsMax)` (`Limits.java:118-119`) but — unlike `checkCounters` (`Limits.java:103`) — **does not throw**. The caller then inserts the group anyway (`AbstractCounters.java:131,232,316`).
4. Any later `checkGroups` or `checkCounters` on the same `Limits` throws `new LimitExceededException(firstViolation)` (`Limits.java:96-98,113-115`). Adding a counter calls `incrCounters → checkCounters` (`AbstractCounterGroup.java:76-79`; `Limits.java:107-110`), and `addCounter` puts the counter **before** the check (`AbstractCounterGroup.java:77-78`).
5. Net effect per path:
   - `findCounter("gN","c")` for the (`groupsMax`+1)-th new group: the group is inserted, its first counter is inserted, then the exception is thrown. The object holds **`groupsMax + 1`** user groups; further new group names throw before insertion (`AbstractCounters.java:231` throws on the second violation). `TestCounters.testMaxGroups` encodes exactly this (`hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/TestCounters.java:116-129`).
   - `readFields` (AM receiving a task status, JHS not involved): for the (`groupsMax`+1)-th group `checkGroups` records the violation, then `group.readFields` adds its first counter → `incrCounters` throws (`AbstractCounterGroup.java:168-176`) before `groups.put` (`AbstractCounters.java:316`). So a payload with more than `groupsMax` user groups is **rejected**; an accepted payload has at most `groupsMax` user groups.
   - In the AM the exception escapes `TaskStatus.readFields` (`TaskStatus.java:486,489`) inside RPC parameter deserialization; the IPC server logs "Unable to read call parameters" and answers `FATAL_DESERIALIZING_REQUEST` (`Server.java:2888-2893`). The task's reporter thread counts it as a communication exception; after 3 failures it logs "Last retry, killing" and calls `System.exit(65)` (`Task.java:852,934-940`). The attempt fails.
6. Bypasses / overshoots:
   - Overshoot by one group in the creating `Counters` (step 5).
   - The copy constructor `AbstractCounters(AbstractCounters, factory)` inserts groups without `checkGroups` (`AbstractCounters.java:105-118`); the AM uses it to convert every accepted task report (`TaskAttemptListenerImpl.java:439-440`), so the conversion is bounded only by what `readFields` accepted.
   - Framework and file-system groups are never counted (`AbstractCounters.java:127-129,226-229`).
   - After a group violation, each further `findCounter` on an existing group with a new counter name still inserts the counter before throwing (`AbstractCounterGroup.java:77-78`) — counters, not groups, can keep growing in a caller that catches and retries.
   - Per-job value vs AM value can differ (A1): a job with `-D …groups.max=5000` lets tasks build 2000 groups, but an AM on the default 50 rejects those reports.
   - AM job-level aggregation (`incrAllCounters`, `AbstractCounters.java:342-351`, via `addGroup`) applies the AM's limit again; an aggregate that reaches `groupsMax`+1 groups throws (relevant only when tasks use different group names that each pass individually).

**A4. Other consumers.** Counter objects in the same heaps outside this key: framework/file-system groups (fixed set), the counter count (`mapreduce.job.counters.max`), name lengths (128/64 chars), job history events written by the AM (`JobHistoryEventHandler`, Avro `JhCounters`), task status strings/diagnostics, and everything else in the AM/JHS heap (task/attempt objects, splits, configuration). The JHS re-applies its own site limit when it parses a `.jhist` (`EventReader.java:188-193` → `addGroup`).

**A5. Evidence beyond the source.**
- In-tree test `TestCounters.testMaxGroups` (`hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/TestCounters.java:116-129`): the (`max`+1)-th group's `findCounter` throws.
- `DeprecatedProperties.md:223` (only `mapreduce.job.counters.limit` → `mapreduce.job.counters.max`; nothing for groups).
- Hadoop Streaming docs on `reporter:counter:<group>,<counter>,<amount>` (`hadoop-tools/hadoop-streaming/src/site/markdown/HadoopStreaming.md.vm:560`), the path a streaming user would hit this limit through.
- No JIRA or external doc consulted.

## B. Verification solution

**B1. Claim under test.** With `mapreduce.job.counters.groups.max = g` and a workload that tries to create `G > g` user counter groups (counter-count limit raised out of the way), a `Counters` object never holds more than `g + 1` user groups in the creating JVM, and the AM never retains more than `g` user groups per accepted task report; so retained counter-group heap scales with `min(G, g+1)`, not with `G`. With `g ≥ G` all `G` groups are held and heap grows with `G`.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the source tree to local disk (`rsync -a <source>/ $W/hadoop-3.4.2/`, `$W` on local disk, e.g. under the run directory). Build: `cd $W/hadoop-3.4.2 && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests -Dmaven.javadoc.skip=true`. Add the test below as `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/counters/TestGroupsMaxProbe.java` in the copy. Surefire runs it in a fresh JVM with `-Xmx2048m` (`hadoop-project/pom.xml:187`, `reuseForks=false` at `:2467`). Knobs are passed as environment variables (inherited by the forked JVM), one `mvn` invocation per knob value, because `Limits` reads the key once per JVM.

> **Amendment A1 (stage 4, 2026-12-03; environment, before any reading).** Node `pc91`; run folder
> `R=/mydata/jingsong-s4/mapreduce.job.counters.groups.max-checkGroups-groupsMax-run1`, `$W` = `$R`. The source copy is made with
> `copy-source.sh $R/src` (environment.md §2), not `rsync`. **No `-am install`** (it would install into the shared `~/.m2`): the
> module's 3.4.2 dependencies are already in `~/.m2`, so the test runs with `mvn -B -o test -Dtest=…` inside
> `$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core`, `JAVA_HOME` = JDK 8. Each arm's
> `target/surefire-reports/*TestGroupsMaxProbe*` is copied to `$R/logs/unit/<arm>/` and the `mvn` output to `$R/logs/unit/mvn-<arm>.log`;
> each `mvn` is bounded by `timeout 900`. Script: `harness/unit-run.sh`.

```java
package org.apache.hadoop.mapreduce.counters;

import java.io.*;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.mapreduce.CounterGroup;
import org.apache.hadoop.mapreduce.Counters;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.junit.Assert;
import org.junit.BeforeClass;
import org.junit.Test;

public class TestGroupsMaxProbe {
  static int env(String k, int d) { String v = System.getenv(k); return v == null ? d : Integer.parseInt(v); }
  static final int GMAX = env("PROBE_GMAX", 50), G = env("PROBE_G", 2000),
      K = env("PROBE_K", 200), CMAX = env("PROBE_CMAX", 1000000);
  static final String MODE = System.getenv().getOrDefault("PROBE_MODE", "run");
  static final String FILE = System.getenv("PROBE_FILE");   // serialized Counters with G groups

  @BeforeClass public static void init() {
    Configuration conf = new Configuration(false);
    conf.setInt(MRJobConfig.COUNTER_GROUPS_MAX_KEY, GMAX);
    conf.setInt(MRJobConfig.COUNTERS_MAX_KEY, CMAX);
    Limits.init(conf);                       // must run before anything touches Limits
    Assert.assertEquals(GMAX, Limits.getGroupsMax());
    Assert.assertEquals(CMAX, Limits.getCountersMax());
  }

  static int userGroups(Counters c) {
    int n = 0; for (CounterGroup g : c) if (g.getName().startsWith("probe.g")) n++; return n;
  }
  /** returns index i (0-based) at which findCounter threw, or -1 */
  static int fill(Counters c) {
    for (int i = 0; i < G; i++) {
      try { c.findCounter("probe.g" + i, "c").increment(1); }
      catch (LimitExceededException e) {
        Throwable r = e; while (r.getCause() != null) r = r.getCause();
        System.out.println("PROBE exception at i=" + i + " root=" + r.getMessage());
        return i;
      }
    }
    return -1;
  }
  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  @Test public void findCounterPath() throws Exception {
    if (!"run".equals(MODE)) return;
    Counters c = new Counters();
    int at = fill(c);
    System.out.println("PROBE gmax=" + GMAX + " G=" + G + " cmax=" + CMAX + " throwAt=" + at
        + " userGroups=" + userGroups(c) + " violation=" + c.limits().violation());
  }

  @Test public void heapPerInstance() throws Exception {
    if (!"run".equals(MODE)) return;
    long before = usedAfterGc();
    List<Counters> keep = new ArrayList<>();
    for (int k = 0; k < K; k++) { Counters c = new Counters(); fill(c); keep.add(c); }
    long after = usedAfterGc();
    System.out.println("PROBE gmax=" + GMAX + " G=" + G + " K=" + K + " groupsPerInstance="
        + userGroups(keep.get(0)) + " heapDelta=" + (after - before)
        + " bytesPerInstance=" + (after - before) / K);
    Assert.assertEquals(K, keep.size());
  }

  @Test public void readFieldsPath() throws Exception {
    if ("write".equals(MODE)) {                 // run once with PROBE_GMAX >= PROBE_G
      Counters c = new Counters(); Assert.assertEquals(-1, fill(c));
      try (DataOutputStream out = new DataOutputStream(new FileOutputStream(FILE))) { c.write(out); }
      System.out.println("PROBE wrote " + userGroups(c) + " groups to " + FILE);
      return;
    }
    if (FILE == null || !new File(FILE).exists()) return;
    Counters r = new Counters();
    String outcome = "accepted";
    try (DataInputStream in = new DataInputStream(new FileInputStream(FILE))) { r.readFields(in); }
    catch (LimitExceededException e) { outcome = "rejected: " + e; }
    System.out.println("PROBE readFields gmax=" + GMAX + " outcome=" + outcome
        + " userGroupsInPartialObject=" + userGroups(r));
  }
}
```

The `fill` loop's `System.out` line prints only on the first exception per instance; in `heapPerInstance` that is K lines — acceptable (or redirect test output, which surefire does to `target/surefire-reports/*-output.txt`).

**B2b. Knobs.** `PROBE_GMAX` ∈ {10, 50 (default), 500, 5000} with `PROBE_G=2000`, `PROBE_CMAX=1000000` (so `mapreduce.job.counters.max` never binds), `PROBE_K=200`. 50 is the shipped default; 10 and 500 bracket it; 5000 > G is the "limit not binding" arm. Set by environment variable per `mvn` run (it becomes the `Configuration` passed to `Limits.init`).

> **Amendment A2 (stage 4, 2026-12-03; workload sizing, before any reading).** B2d expects "GC noise of a few MB", but at K = 200 the
> heap deltas of the g = 10 and g = 50 arms (≈ 200 × (11 … 51) groups × a few hundred B ≈ 1–5 MB) and of control (a) (200 × 30 groups
> ≈ 2.5 MB, to be compared at ±10 %) are of that size. K is therefore set per arm so that each delta is tens of MB or more; the
> per-instance prediction is unchanged: **K = 2000** at g = 10 and g = 50, **K = 800** at g = 500, **K = 200** at g = 5000 (B2c's
> heap arithmetic), **K = 10000** in control (a) (both arms), K = 200 in control (b). The controls run without `PROBE_FILE`
> (`readFieldsPath` returns). Arm names: W (writer), U10, U50, U500, U5000, CA50, CA500 (control a), CB (control b), run in this order.

**B2c. Workload.** `fill` creates groups `probe.g0 … probe.g1999`, one counter each. With CMAX = 10⁶, the counter count (≤ 2001) never reaches the counter limit, so only the group check can stop it; for g < 2000 the group check is reached at i = g. `heapPerInstance` retains K = 200 such objects: at g = 5000 that is 200 × 2000 = 400,000 groups + 400,000 counters, a few hundred MB at most, inside the 2 GB test heap. `readFieldsPath` reads one serialized `Counters` with 2000 groups.

**B2d. Observables and instruments.** From `PROBE` lines in `target/surefire-reports/org.apache.hadoop.mapreduce.counters.TestGroupsMaxProbe-output.txt`: `throwAt` (index of the failing `findCounter`), `userGroups` (the check's operand side: `groups.size()` restricted to probe groups), the recorded violation message, `bytesPerInstance` (heap used after 3× `System.gc()` from `MemoryMXBean`, delta / K), and the `readFields` outcome and partial group count. Not directly observable: exact shallow/retained size per group (only the delta of total used heap; GC noise of a few MB is expected, which is why K = 200).

**B2e. Procedure.**
1. Build (B2a), add the test file.
2. `cd $W/hadoop-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core`
3. Writer run: `PROBE_MODE=write PROBE_GMAX=5000 PROBE_G=2000 PROBE_FILE=$W/counters-2000.bin mvn test -Dtest=TestGroupsMaxProbe#readFieldsPath`
4. For each g in 10 50 500 5000: `PROBE_GMAX=$g PROBE_G=2000 PROBE_K=200 PROBE_CMAX=1000000 PROBE_FILE=$W/counters-2000.bin mvn test -Dtest=TestGroupsMaxProbe`, then copy the `-output.txt` to `$W/unit-g$g.txt`.
5. Controls: (a) `PROBE_G=30` with g = 50 and g = 500; (b) `PROBE_GMAX=5000 PROBE_CMAX=100 PROBE_G=2000`.
6. `grep PROBE $W/unit-*.txt`.

**B2f. Predictions.**

| g (G = 2000, CMAX = 10⁶) | throwAt | userGroups | violation message | readFields of 2000-group file | bytesPerInstance |
|---|---|---|---|---|---|
| 10 | 10 | 11 | `Too many counter groups: 11 max=10` | rejected, partial object 10 groups | ≈ a + 11·b |
| 50 | 50 | 51 | `… 51 max=50` | rejected, 50 groups | ≈ a + 51·b |
| 500 | 500 | 501 | `… 501 max=500` | rejected, 500 groups | ≈ a + 501·b; 7×–11× the g = 50 value |
| 5000 | −1 | 2000 | null | accepted, 2000 groups | ≈ a + 2000·b; 3×–4.5× the g = 500 value |

(a = fixed per-object overhead, b = per group-with-one-counter bytes, expected a few hundred bytes to ~1 KB.) Controls: G = 30 → throwAt −1, 30 groups and the same bytesPerInstance (±10 %) at g = 50 and 500; CMAX = 100 → throwAt 100 with root message `Too many counters: 101 max=100`, i.e. the counter limit, not the group limit. The claim is wrong if userGroups exceeds g + 1, if `readFields` accepts more than g groups, or if bytesPerInstance does not change with g while G is fixed.

> **Amendment A3 (stage 4, 2026-12-03; decidable predictions, before any reading).** The B2f items are decided as follows.
> (1) For g ∈ {10, 50, 500}: `throwAt` = g, `userGroups` = g + 1, `violation=` ends with `Too many counter groups: <g+1> max=<g>`,
> `readFields` outcome `rejected` with `userGroupsInPartialObject` = g. For g = 5000: `throwAt=-1`, `userGroups=2000`, `violation=null`,
> `outcome=accepted`, `userGroupsInPartialObject=2000`. W prints `PROBE wrote 2000 groups`.
> (2) Heap: with bpi = `bytesPerInstance`, **R1 = bpi(U500) / bpi(U50) ∈ [7, 11]** and **R2 = bpi(U5000) / bpi(U500) ∈ [3, 4.5]**. The
> "≈ a + n·b" cells are explanatory, not separate conditions.
> (3) Controls: CA50 and CA500 each `throwAt=-1`, `userGroups=30`, and |bpi(CA50) − bpi(CA500)| ≤ 0.10 × min(bpi(CA50), bpi(CA500));
> CB `throwAt=100`, `userGroups=101`, `PROBE exception` root `Too many counters: 101 max=100`.
> (4) Every arm's surefire summary is `Failures: 0, Errors: 0` (the `@BeforeClass` asserts that `Limits` holds the arm's g and CMAX).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| userGroups = g+1, throwAt = g for g < G; 2000 at g = 5000 | Mechanism as traced (overshoot of one); claim holds at the operand level |
| bytesPerInstance ratio tracks (g+1) ratios within the ranges in B2f | Heap held for counter groups follows the key; claim confirmed |
| userGroups > g+1 or throwAt ≠ g | Check bypassed on the `findCounter` path; claim wrong |
| readFields accepts > g groups | AM-side rejection does not happen; trace of A3 step 5 wrong |
| bytesPerInstance flat across g | Groups too small to matter or measurement too noisy; claim not confirmed (increase K) |
| G = 30 control differs between g = 50 and 500 | Something other than the group limit changes the heap; readings invalid |
| CMAX = 100 control throws with a groups message | The counter limit was not out of the way; redo with larger CMAX |

> **Amendment A4 (stage 4, 2026-12-03; verdict rows, before any reading).** Rows are checked in this order; the first that fits is the
> unit verdict.
>
> | Row | Condition | Verdict — effect |
> |---|---|---|
> | UV0 | a `PROBE` line missing, a test failure/error, W did not write 2000 groups, CB throws with a groups message (B2g row 7), or control (a) differs by > 10 % (B2g row 6) | Invalid — undetermined |
> | UV1 | at some g < G: `userGroups` > g + 1 or `throwAt` > g (B2g row 3), or `readFields` accepts or keeps > g groups (row 4) | **Refuted — does not cap** |
> | UV2 | every A3 (1) item, R1 and R2 in their bands, controls as A3 (3) | **Confirmed — caps** |
> | UV3 | R1 < 1.5 and R2 < 1.5 (flat, B2g row 5) | Not confirmed — undetermined |
> | UV4 | every A3 (1) item holds, but R1 or R2 is outside its band (and not UV3) | Not confirmed — caps |
> | UV5 | anything else | Not confirmed — undetermined |

**B2h. Controls.** G < g arm (limit irrelevant → no change), counter-limit arm (distinguishes the two limits), `Assert` in `@BeforeClass` that `Limits` actually holds g (rules out an earlier static init), fixed K and GC-before-measure on both sides of the delta.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: NameNode, DataNode, ResourceManager, NodeManager (no JobHistory server, so a `.jhist` parse limit does not interfere). Build the distribution in the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop` (`$RUN` = a local-disk run directory with ≥ 10 GB free). `export HADOOP_HOME=$RUN/hadoop HADOOP_CONF_DIR=$RUN/conf HADOOP_LOG_DIR=$RUN/logs HADOOP_PID_DIR=$RUN/pids JAVA_HOME=<jdk8>`; copy `$HADOOP_HOME/etc/hadoop/*` into `$RUN/conf`, then set:
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$RUN/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$RUN/nn`, `dfs.datanode.data.dir=$RUN/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`, `yarn.nodemanager.resource.memory-mb=8192`, `yarn.nodemanager.local-dirs=$RUN/nm-local`, `yarn.nodemanager.log-dirs=$RUN/nm-logs`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.delete.debug-delay-sec=3600` (keep container logs).
- `mapred-site.xml`: `mapreduce.framework.name=yarn`; `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$RUN/hadoop`; `yarn.app.mapreduce.am.resource.mb=1024`, `yarn.app.mapreduce.am.command-opts=-Xmx768m`; `mapreduce.map.memory.mb=512`, `mapreduce.map.java.opts=-Xmx384m`, same for reduce; **`mapreduce.job.counters.max=1000000`**; **`mapreduce.job.counters.groups.max=<knob>`**.
- `hdfs namenode -format`, `start-dfs.sh`, `start-yarn.sh`; `jps` shows NameNode, DataNode, SecondaryNameNode, ResourceManager, NodeManager.

> **Amendment A5 (stage 4, 2026-12-03; environment, before any reading).** On `pc91` SSH to localhost fails and the distribution is
> already built: copy `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` to `$R/hadoop` (no new build), configuration in
> `$R/conf` as above, then `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode|datanode`,
> `hdfs dfsadmin -safemode wait` (≤ 180 s), `yarn --daemon start resourcemanager|nodemanager`, wait ≤ 120 s for one RUNNING node.
> No SecondaryNameNode and no JobHistory server. `ulimit -n 65536` in the starting shell. **`yarn.scheduler.minimum-allocation-mb=512`**:
> B3c's arithmetic (8 × 512 MB + AM 1 GB in 8 GB) needs it; at the default 1024 MB only 7 maps fit at once. The probe jar is compiled
> with JDK 8 `javac -cp "$(hadoop classpath)"`; each job runs under `timeout 600`; the sampler stops itself after 900 s; between arms
> the driver waits ≤ 120 s for no `MRAppMaster`/`YarnChild`. Arm names B0 (baseline), G5000, G500, G50, D, in this order.
> Script: `harness/cluster-run.sh` (with `harness/driver.sh` running both tiers).

Workload jar (`$RUN/probe/GroupsProbe.java`, compiled with `javac -cp $(hadoop classpath) -d $RUN/probe/classes GroupsProbe.java && jar cf $RUN/probe/probe.jar -C $RUN/probe/classes .`):

```java
import java.io.IOException;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.*;
import org.apache.hadoop.mapreduce.lib.output.*;
import org.apache.hadoop.util.*;

public class GroupsProbe extends Configured implements Tool {
  public static class M extends Mapper<LongWritable, Text, Text, NullWritable> {
    @Override protected void setup(Context ctx) throws InterruptedException {
      int g = ctx.getConfiguration().getInt("probe.groups", 2000);
      long sleepMs = ctx.getConfiguration().getLong("probe.sleep.ms", 5);
      int made = 0; String err = "none";
      for (int i = 0; i < g; i++) {
        try { ctx.getCounter("probe.g" + i, "c").increment(1); made = i + 1; }
        catch (RuntimeException e) { err = e.toString(); break; }
        ctx.progress(); if (sleepMs > 0) Thread.sleep(sleepMs);
      }
      System.err.println("PROBE made=" + made + " err=" + err);
      long hold = ctx.getConfiguration().getLong("probe.hold.ms", 40000);
      for (long t = 0; t < hold; t += 1000) { ctx.progress(); Thread.sleep(1000); }
    }
    @Override protected void map(LongWritable k, Text v, Context ctx) throws IOException, InterruptedException {
      ctx.write(new Text("k"), NullWritable.get());
    }
  }
  public static class R extends Reducer<Text, NullWritable, Text, NullWritable> {
    @Override protected void setup(Context ctx) throws InterruptedException {
      Thread.sleep(ctx.getConfiguration().getLong("probe.reduce.hold.ms", 30000));
    }
  }
  public int run(String[] a) throws Exception {
    Job job = Job.getInstance(getConf(), "groups-probe");
    job.setJarByClass(GroupsProbe.class);
    job.setMapperClass(M.class); job.setReducerClass(R.class); job.setNumReduceTasks(1);
    job.setInputFormatClass(NLineInputFormat.class); NLineInputFormat.setNumLinesPerSplit(job, 1);
    job.setOutputKeyClass(Text.class); job.setOutputValueClass(NullWritable.class);
    FileInputFormat.addInputPath(job, new Path(a[0])); FileOutputFormat.setOutputPath(job, new Path(a[1]));
    return job.waitForCompletion(true) ? 0 : 1;
  }
  public static void main(String[] a) throws Exception { System.exit(ToolRunner.run(new GroupsProbe(), a)); }
}
```

`ctx.progress()` is needed because the task sends its counters only when the progress flag is set; otherwise it sends a counter-less ping (`Task.java:855-891`).

**B3b. Knobs.** `mapreduce.job.counters.groups.max` in `$RUN/conf/mapred-site.xml` ∈ {50 (default), 500, 5000}; G = `probe.groups` = 2000 throughout, plus a baseline G = 0. Change by editing `mapred-site.xml` between jobs; no daemon restart (AM and task JVMs are new per job and load the site file / `job.xml`). Arm D (per-job vs AM value): site value 50, job submitted with `-D mapreduce.job.counters.groups.max=5000`.

**B3c. Workload.** `printf '%s\n' 1 2 3 4 5 6 7 8 > in.txt; hdfs dfs -mkdir -p /probe && hdfs dfs -put in.txt /probe/in` → 8 maps. Each map creates 2000 groups at ~5 ms each (~10 s; 500 groups reached at ~2.5 s, 50 at ~0.25 s), holds 40 s calling `progress()` (status updates every `mapreduce.task.progress-report.interval` = 3 s default), then 1 reducer holds 30 s. 8 maps × 512 MB + AM 1 GB + reducer 512 MB fits in 8 GB. Retained in the AM in the g = 5000 arm: 8 × 2000 = 16,000 user groups (plus aggregates), which is what makes AM heap move. Per arm about 2 min.

Command per arm: `yarn jar $RUN/probe/probe.jar GroupsProbe -D probe.groups=2000 -D mapreduce.map.maxattempts=1 -D mapreduce.reduce.maxattempts=1 -D mapreduce.job.reduce.slowstart.completedmaps=1.0 /probe/in /probe/out-<arm> 2>&1 | tee $RUN/client-<arm>.log`

**B3d. Observables and instruments.**
- AM retained counter groups: AM pid from `jps -l | grep MRAppMaster`; every 5 s during the job: `jmap -histo:live <pid> | grep -E 'org.apache.hadoop.mapreduce.Counters\$GenericGroup|org.apache.hadoop.mapreduce.counters.GenericCounter'` (instances, bytes) → `$RUN/am-histo-<arm>.txt`, with a timestamp; plus `jcmd <pid> GC.heap_info` for used heap after the `:live` full GC. Record the maximum instance count and bytes per arm.
- Task side: `PROBE made=… err=…` from each map container's `stderr` under `$RUN/nm-logs/application_*/container_*/`; "Communication exception" / "Last retry, killing" in container `syslog`; container exit status in the AM log.
- AM side: AM container `syslog` grep for `Unable to read call parameters`, `Too many counter groups`, `LimitExceededException`.
- Job outcome: client log (SUCCEEDED/FAILED, counters printed on success: number of `probe.g*` groups).
- Not observable directly: the exact per-attempt group count the AM holds (only class-wide instance counts; aggregates and transient objects are included — `:live` removes garbage).

> **Amendment A6 (stage 4, 2026-12-03; instruments, before any reading).** (a) The JDK 8 `jcmd` has no `GC.heap_info`; the AM's used
> heap after the `:live` GC is the `Total` bytes of the same `jmap -histo:live` output (live objects after the full GC it forces).
> (b) One sampler line every 5 s: GG = instances of `org.apache.hadoop.mapreduce.Counters$GenericGroup`, its bytes, the instances and
> bytes of `org.apache.hadoop.mapreduce.counters.GenericCounter`, the instances of `org.apache.hadoop.mapred.Counters$GenericGroup`
> (old-API copies, informational) and TOTAL. **P(arm) = max GG**, **T(arm) = max TOTAL**; **B = P(B0)**, **H0 = T(B0)**. (c) There is
> no JobHistory server, so the client may not print counters: the job outcome is `Final-State` of `yarn application -status`, and
> "2000 `probe.g*` groups" is read from the client log if printed, else as the number of distinct `probe.g<N>` group names in the job's
> `.jhist` (staging `history/done_intermediate`). (d) Map `PROBE` lines from each map container's `stderr`; `Communication exception` /
> `Last retry, killing` from container `syslog`; exit status from the AM syslog or NodeManager log (`Exit code: 65`).

**B3e. Procedure.**
1. Build, configure, format, start (B3a); compile the probe jar; put the input (B3c).
2. Baseline: site g = 50, run with `-D probe.groups=0`, sample AM histo.
3. For g in 5000 500 50: set `mapreduce.job.counters.groups.max=$g` in `$RUN/conf/mapred-site.xml`; start the sampler loop in the background (`while pid=$(jps -l | awk '/MRAppMaster/{print $1}'); [ -z "$pid" ] || { date +%s; jmap -histo:live $pid | grep -E '…'; jcmd $pid GC.heap_info; }; sleep 5; done` bounded to 5 min with `timeout 300`); submit the job (B3c); after it ends stop the sampler; collect logs.
4. Arm D: site g = 50; submit with `-D mapreduce.job.counters.groups.max=5000`.
5. Between arms: `hdfs dfs -rm -r -f /probe/out-*`; `jps` shows no `MRAppMaster`/`YarnChild` left.
6. Teardown (B4).

**B3f. Predictions.**

| Arm | Maps' PROBE line | AM log / task log | Job | AM peak live `mapreduce.Counters$GenericGroup` |
|---|---|---|---|---|
| baseline G = 0 | made=0 | nothing | SUCCEEDED | < 50 |
| g = 5000 (> G) | made=2000 err=none | nothing | SUCCEEDED, 2000 `probe.g*` groups printed | ≈ 16,000 (8 × 2000) up to ≈ 24,000 with job aggregates; AM used heap above baseline by roughly 16,000 × (0.3–1 KB) ≈ 5–16 MB |
| g = 500 | made=500 err=…LimitExceededException… | AM: "Unable to read call parameters" with "Too many counter groups: 501 max=500"; task: 3× "Communication exception", "Last retry, killing", exit 65 | FAILED | ≤ 8 × 500 = 4,000 (only reports accepted before group 501 existed; likely far fewer) |
| g = 50 | made=50 | as above with "51 max=50" | FAILED | ≤ 400 |
| D: site 50, job −D 5000 | made=2000 err=none | AM rejects reports ("… max=50") — AM ignores the per-job value | FAILED | ≤ 400 |

The claim is wrong if in the g = 500 or 50 arm the AM holds more than 8 × g user groups (or a map reports made > g), or if arm D succeeds (AM honoured the per-job value). The design is ineffective (not a refutation) if the g = 5000 arm does not show the AM count rising above baseline.

> **Amendment A7 (stage 4, 2026-12-03; decidable bounds, before any reading).**
> - **B0:** every map `made=0 err=none`; `Final-State` SUCCEEDED; B < 50.
> - **G5000:** all 8 maps `made=2000 err=none`; no `Too many counter groups` in the AM syslog; SUCCEEDED; 2000 distinct `probe.g*`
>   groups; **P ≥ 14,400** (0.9 × 8 × 2000); **T − H0 ≥ 4,000,000 B** (the 5 MB low end of B3f less 20 %). "Up to ≈ 24,000" is
>   explanatory, not a condition.
> - **G500 and G50 (g = 500, 50):** every map that printed a `PROBE` line has `made=<g>` and an `err` naming `LimitExceededException`
>   (at least one such map); the AM syslog has ≥ 1 `Unable to read call parameters` whose exception says
>   `Too many counter groups: <g+1> max=<g>`; ≥ 1 map attempt logs `Last retry, killing` and exits 65; FAILED;
>   **P ≤ 19 × (g + 1) + B**. This bound replaces "≤ 8 × g": the class-wide count also holds, per attempt, the coalesced pending status
>   (`TaskAttemptListenerImpl.java:385-386,480`) beside `reportedStatus` (`TaskAttemptImpl.java:2507-2511`), i.e. up to 2 × 8 copies of an
>   accepted report of ≤ g groups, and the job's final aggregates (`JobImpl.java:1793-1811`: `fullCounters`, `finalMapCounters`,
>   `finalReduceCounters`, ≤ g + 1 groups each), which B3d says are included; read against "8 × 501", aggregates alone could refute.
> - **D:** every map `made=2000 err=none`; the AM rejects with `Too many counter groups: 51 max=50`; FAILED; **P ≤ 19 × 51 + B**.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| g = 5000 count ≈ 8 × 2000 and heap above baseline; g = 500 ≤ 4,000; g = 50 ≤ 400 | AM heap for counter groups follows the key; claim confirmed |
| made = g at every g < G | Task-side cap at g (+1 held) as traced |
| AM peak count at g = 500 > 8 × 501 | AM accepted oversize reports; claim wrong |
| Jobs at g < G SUCCEED with > g groups printed | Limit not enforced end-to-end; claim wrong |
| Arm D succeeds | AM reads the job value; A1 wrong (claim's mechanism detail wrong, cap still may hold) |
| g = 5000 count not above baseline | Workload did not reach the AM (e.g. no progress flag, status not sent); readings not confirmed — fix workload |
| Tasks fail at g = 5000 | Some other limit (counters.max, memory) bound; check logs, readings invalid |

> **Amendment A8 (stage 4, 2026-12-03; verdict rows, before any reading).** Rows are checked in this order; the first that fits is the
> cluster verdict.
>
> | Row | Condition | Verdict — effect |
> |---|---|---|
> | K0 | bring-up failed, a job hit its 600-s timeout, B0 not SUCCEEDED or B ≥ 50, or tasks failed in G5000 (B3g last row) | Invalid — undetermined |
> | K1 | G5000: P < 14,400 or T − H0 < 4,000,000 B (the positive control did not move, B3g row 6) | Not confirmed — undetermined |
> | K2 | G500 or G50: a map `made` > g, or the job SUCCEEDED with > g `probe.g*` groups, or P > 19 × (g + 1) + B (B3g rows 3–4) | **Refuted — does not cap** |
> | K3 | every A7 item of G5000, G500, G50 and D holds (the AM applies its site value; A1 as traced) | **Confirmed — caps** |
> | K4 | as K3 for G5000, G500 and G50, but D SUCCEEDED (B3g row 5: the AM read the per-job value) | **Confirmed — caps** (A1's per-job detail wrong) |
> | K5 | G500 and G50 FAILED with every map `made=<g>` and P within its bound, but another A7 log item differs | Not confirmed — caps |
> | K6 | anything else | Not confirmed — undetermined |

**B3h. Controls.** Baseline G = 0 (AM count without probe groups); the g = 5000 arm is the positive control showing the same workload does move AM heap when the cap does not bind; arm D separates the task-side and AM-side values; `mapreduce.job.counters.max=1000000` rules out the counter limit; `maxattempts=1` keeps attempt count fixed at 8 maps; `jmap -histo:live` removes unreachable (rejected) objects so only retained groups are counted.

**B4. Risks and cleanup.** Unit tier: build only in the local copy; ≤ 2 GB test heap; delete `$W/counters-2000.bin` after. Cluster tier: all data/logs under `$RUN` on local disk (never shared storage); default ports 9000, 9870, 9864-9867, 8088, 8030-8033, 8040, 8042, 13562 must be free — if another run on the host uses them, move them in the site files; `jmap -histo:live` forces full GCs in the AM (fine for a probe). Cleanup: `stop-yarn.sh; stop-dfs.sh`; `jps` must show none of NameNode, DataNode, SecondaryNameNode, ResourceManager, NodeManager, MRAppMaster, YarnChild (kill leftovers by pid); stop any sampler loop; then `rm -rf $RUN/{nn,dn,tmp,nm-local}` after copying logs and readings.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/counters/Limits.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/counters/AbstractCounters.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/counters/AbstractCounterGroup.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/counters/CounterGroupFactory.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/counters/LimitExceededException.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (lines 640-670)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/Counters.java (GenericGroup)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Counters.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/Task.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/TaskStatus.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/jobhistory/EventReader.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/util/ConfigUtil.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/YarnChild.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapred/TaskAttemptListenerImpl.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/MRAppMaster.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/job/impl/JobImpl.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/job/impl/TaskAttemptImpl.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/job/impl/TaskImpl.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/TypeConverter.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/TestCounters.java
- hadoop-tools/hadoop-streaming/src/main/java/org/apache/hadoop/streaming/PipeMapRed.java
- hadoop-tools/hadoop-streaming/src/site/markdown/HadoopStreaming.md.vm (line 560)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java (lines 2885-2895)
- hadoop-common-project/hadoop-common/src/site/markdown/DeprecatedProperties.md (line 223)
- hadoop-project/pom.xml (surefire argLine, reuseForks)

## D. Stage-4 feedback

**2026-12-03 — stage 4 run 1 (Jingsong, `pc91`; results `~/writeup-hadoop/out/o51/results.md`).** Amendments A1–A8 made at the audit,
before any reading (frozen sha256 `20b91a863e7d1dba90fdabecd237189557f2bbf280d47e97e06fb5c1a9102dc5`).
- **Verdicts:** unit **Not confirmed — caps** (UV4); cluster **Not confirmed — undetermined** (K6). Outcome class **undetermined**
  (estimate `positive`). Owner call: read without the two misses below, unit UV2 and cluster K3 (Confirmed — caps) → true positive.
- **Unit:** operand exact at every g (`throwAt` = g, `userGroups` = g + 1, `readFields` rejects with g groups; g = 5000 accepts 2000);
  controls as predicted. bpi 5,002 / 11,933 / 142,740 / 561,193 B at g = 10 / 50 / 500 / 5000: R2 = 3.93 (in band), **R1 = 11.96
  (band 7–11 missed, reproducible to 0.1 % in replicates)**. The used-heap delta carries arm-dependent offsets of several MB
  (control CB −4.07 MB with 101 groups per instance; U10 negative under Serial GC), so ratios of small-arm deltas are not a sound
  observable. Recommendation: predict and test the per-group slope from large arms (≈ 279 B per group here), or measure retained size
  with a histogram of the counter classes.
- **Cluster:** AM live `mapreduce.Counters$GenericGroup` 16,008 (= 8 × 2001) at g = 5000 (20,016 with the final aggregates), **0** at
  g = 500, 50 and in arm D; every limited arm's reports rejected (`Unable to read call parameters … Too many counter groups: 501 max=500`
  / `51 max=50`), tasks exit 65 after `Last retry, killing`, jobs FAILED; arm D shows the AM ignores the per-job value (A1 confirmed).
  **The maps made g − 1 (499 / 49), not g:** `CounterGroupFactory.java:58-59` registers only `TaskCounter` and `JobCounter` as framework
  groups, so `File Input Format Counters` (created when a map opens its split, before `setup`) is a counted generic group. A3 step 6
  ("framework and file-system groups are never counted") is right, but the trace and B3f should count the input/output-format groups
  as user groups. The task still held exactly g + 1 user groups, as B1 says.
- **Findings for stage 5 / upstream (check JIRA first):** input/output-format counter groups consume the user's group budget; a per-job
  raise is ignored by the AM and fails the job; the failure reaches the client only as `Task failed task_…_m_000000` (the reason is in the
  AM's WARN stack traces and the task's `Communication exception` lines).
