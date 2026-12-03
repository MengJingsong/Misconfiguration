# mapreduce.aggregate.max.num.unique.values — verification solution  <!-- file: cases/mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`UniqValueCount.java:89`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/UniqValueCount.java#L89) — `if (this.numItems <= this.maxNumItems)` in `UniqValueCount.addNextValue` (row unit; this is also the main and only enforcement point) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-03 |
| Estimate | `positive` — the key caps the number of distinct values held in the `TreeMap` of one `UniqValueCount` aggregator, which lives on the heap of the reduce task (and of the map/reduce-side combiner); values past the cap are iterated but not stored, so the aggregator's heap stays at about (cap + 1) × per-entry size. There is a one-entry overshoot (`<=` lets `cap + 1` entries in) and the cap counts entries, not bytes. |
| Ground | — |

Stem parts: constraint `mapreduce.aggregate.max.num.unique.values`; function `addNextValue`; operand
`maxNumItems` (written `this.maxNumItems` at the check).

## A. Constraint trace

**A1. The constraint.**
- Name: `mapreduce.aggregate.max.num.unique.values` (new `org.apache.hadoop.mapreduce` API).
- Kind: configuration key (per-job MapReduce configuration).
- Declared: [`UniqValueCount.java:36-37`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/UniqValueCount.java#L36-L37)
  as `public static final String MAX_NUM_UNIQUE_VALUES = "mapreduce.aggregate.max.num.unique.values"`.
  There is **no** entry in `mapred-default.xml` (grep of all `*-default.xml` files finds none) and
  no deprecation mapping.
- Unit: count of distinct values (strings) per aggregation id, per aggregator instance.
- Default: `Long.MAX_VALUE`, supplied as the `getLong` default at the two readers
  (`ValueAggregatorReducer.java:61-62`, `ValueAggregatorCombiner.java:51-52`); the field default is also
  `Long.MAX_VALUE` (`UniqValueCount.java:43`, `:50`). A value `<= 0` is ignored and leaves the cap at
  `Long.MAX_VALUE` (`UniqValueCount.java:61-64`), i.e. unlimited.
- How set: per job, `-D mapreduce.aggregate.max.num.unique.values=N` on the client command line
  (through `GenericOptionsParser`, `ValueAggregatorJob.java:122-124`), `conf.setLong(...)` in the driver,
  a spec file passed as the 5th argument of `ValueAggregatorJob` (`ValueAggregatorJob.java:149-161`), or
  `mapred-site.xml` on the client. No daemon restart: it is read by each task from the job configuration.
- Read by: the MapReduce task JVMs (`YarnChild`) running `ValueAggregatorReducer` (reduce task) and
  `ValueAggregatorCombiner` (combiner, in map tasks and in reduce-side merges).
- Other sources: the old `org.apache.hadoop.mapred` API reads a different key,
  `aggregate.max.num.unique.values`, in `mapred/lib/aggregate/ValueAggregatorBaseDescriptor.java:111-112`
  and passes it to the same class (`mapred/lib/aggregate/UniqValueCount.java` extends the new one).
  This case covers the new-API key; the old key reaches the same check.

**A2. What it caps.** Task JVM heap: the `TreeMap<Object,Object> uniqItems`
(`UniqValueCount.java:39`, created at `:59`) that holds one `String` key (`val.toString()`) plus a
shared `"1"` value per distinct value seen for one aggregation id. The quantity compared is
`numItems`, set to `uniqItems.size()` after every insertion (`UniqValueCount.java:91`). On JDK 8
(64-bit, compressed oops) one entry is about 40 B (`TreeMap$Entry`) + 24 B (`String`) + 16 B + 2 B ×
length (`char[]`): about 104 B for a 12-character value.

**A3. Mechanism.**
1. Reduce task: for each reduce key, `ValueAggregatorReducer.reduce` reads the cap with
   `getLong(UniqValueCount.MAX_NUM_UNIQUE_VALUES, Long.MAX_VALUE)` (`ValueAggregatorReducer.java:61-62`)
   and creates a fresh aggregator `generateValueAggregator(type, uniqCount)` (`:63-64`), which for type
   `UniqValueCount` is `new UniqValueCount(uniqCount)` (`ValueAggregatorBaseDescriptor.java:115-116`).
   The combiner does the same (`ValueAggregatorCombiner.java:51-54`).
2. The constructor stores the cap if `maxNum > 0` (`UniqValueCount.java:58-65`).
3. Every value is passed to `addNextValue` (`ValueAggregatorReducer.java:65-67`,
   `ValueAggregatorCombiner.java:55-57`). The check
   [`UniqValueCount.java:89`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/UniqValueCount.java#L89)
   `if (this.numItems <= this.maxNumItems)`:
   - true → `uniqItems.put(val.toString(), "1")` and `numItems = uniqItems.size()` (`:90-91`);
   - false → the value is dropped silently (no exception, no counter, no log). The input is still
     iterated to the end.
4. Overshoot: because the test is `<=`, an insertion is allowed while `numItems == maxNumItems`, so
   the map ends with `maxNumItems + 1` entries (confirmed by the project's own test: cap 14 →
   `uniq_count 15`, `TestMapReduceAggregates.java:82,94`). After the cap, the reported count
   (`getReport`, `:98-100`) is `cap + 1`, not the true count.
5. The aggregator is local to one `reduce()` call; it becomes garbage after the key's output is
   written (`ValueAggregatorReducer.java:69-71`), so the bound is per key, per task, at a time.
6. Bypasses: cap `<= 0` or unset → unlimited; `setMaxItems` (`:72-79`) can change it (not called in
   the framework path); `reset()` (`:113-115`) clears the map but not `numItems`, not used by the
   framework. The cap counts entries, not bytes: long values make each entry larger.

**A4. Other consumers.** Same task heap, outside this key: the shuffle in-memory buffers
(`mapreduce.reduce.shuffle.input.buffer.percent`; during the reduce phase in-memory segments are kept
only per `mapreduce.reduce.input.buffer.percent`, default `0.0`, `mapred-default.xml:522-523`), the
map-side sort buffer (`mapreduce.task.io.sort.mb`), other aggregator types in the same job
(`ValueHistogram` keeps its own unbounded `TreeMap` of distinct values; `LongValueSum` etc. are
constant-size), and framework objects. Container memory as a whole is governed by
`mapreduce.{map,reduce}.memory.mb` and `-Xmx` in `mapreduce.{map,reduce}.java.opts`, not by this key.
Disk: the combiner output per key is also capped at `cap + 1` values per combine call, so map output
size on local disk shrinks as a side effect.

**A5. Evidence beyond the source.**
- `TestMapReduceAggregates.java:82,94` (new API) and `TestAggregates.java:76,103` (old API key): cap 14
  produces `uniq_count 15` for 19 distinct values — shows the cap applies end to end and the off-by-one.
- No `mapred-default.xml` entry, no `src/site` documentation of the key in the tree.

## B. Verification solution

**B1. Claim under test.** With `mapreduce.aggregate.max.num.unique.values = c > 0`, a `UniqValueCount`
aggregation over N distinct values retains `min(N, c + 1)` entries, and the reduce task's live heap held
by the aggregator grows with `min(N, c + 1)` (about 104 B per 12-char entry) instead of with N; with
the key unset (or `<= 0`) it grows with N. The claim is wrong if retained entries or heap follow N when
`c << N`.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the tree to local disk
(`rsync -a <source>/ /local/hadoop-3.4.2-s4/`), then:
`cd /local/hadoop-3.4.2-s4 && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient -am install -DskipTests`.
Two tests:
- T1 (direct, heap): `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate/TestUniqValueCountCap.java`.
- T2 (full reducer path, LocalJobRunner in-JVM): `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate/TestUniqValueCountCapJob.java`.
JVM options: surefire default `-Xmx2048m` (`hadoop-project/pom.xml:187`) is enough; run T1 with
`-Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseSerialGC"` so `System.gc()` gives stable readings.

> **Amendment A1 (stage-4 audit, 2026-12-03, before any reading) — node and build.** Run on `pc82`
> (`/mydata/jingsong-s4/mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems-run1/` = `$R`). Replace the `rsync` and the
> `-am install` (which would write into the node's shared `~/.m2`) by `copy-source.sh $R/src` (jingsong `environment.md` §2) and
> **offline module tests** with the 3.4.2 artifacts already in `~/.m2`: `cd $R/src/<module> && mvn -o -B test -Dtest=<Class>`; nothing
> is installed. `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`. T1's JVM options go through `-Dmaven-surefire-plugin.argLine`
> (case-notes environment lesson 1); T1 prints the JVM's `maxMemory` and GC names so the options can be confirmed from inside the test.
> T2 runs with the surefire default argLine. The harness is `~/writeup-hadoop/out/o52/harness/` (copied to `$R/harness/`).

**B2b. Knobs.** The cap `c` via `Configuration.setLong(UniqValueCount.MAX_NUM_UNIQUE_VALUES, c)` and
`ValueAggregatorBaseDescriptor.generateValueAggregator("UniqValueCount", conf.getLong(KEY, Long.MAX_VALUE))`
(the same two calls the reducer makes, `ValueAggregatorReducer.java:61-64`). Values:
unset, `0` (ignored → unlimited), `1000`, `100000`, `1000000` — spanning "no cap", "cap far below N",
"cap at half of N".

**B2c. Workload.** T1: N = 2,000,000 distinct strings `String.format("%012d", i)` wrapped in `Text`
(as the reducer passes `Text`), fed to `addNextValue`. Unbounded: 2,000,000 × ~104 B ≈ 208 MB, well
above noise and under 2 GB. T2: input file of 20,000 lines `%012d`, a descriptor
`UniqDesc extends ValueAggregatorBaseDescriptor` that emits
`generateEntry(UNIQ_VALUE_COUNT, "uniq", new Text(word))` per token, job built like
`TestMapReduceAggregates.java:96-112` (mapper/combiner/reducer = `ValueAggregator*`, 1 reducer,
`mapreduce.framework.name=local`), `c` ∈ {unset, 1000}.

**B2d. Observables and instruments.** T1: `agg.getUniqueItems().size()` (the operand's source) and
retained heap: `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` after
`System.gc()` ×3 before creating the aggregator (baseline) and after feeding all values while still
holding a reference to the aggregator; delta = retained. Optionally cross-check with
`jmap -histo:live <surefire pid> | grep 'java.util.TreeMap$Entry'` during a pause (`Thread.sleep`).
T2: the output line `uniq\t<count>` in `part-r-00000`. Not observable: the exact per-entry byte size
(JVM-layout dependent), hence the tolerance below.

**B2e. Procedure.**
1. Write T1: for each `c`, build the aggregator from a `Configuration` as above, record baseline,
   feed N values, record `size()` and heap delta, print `c,N,size,deltaBytes`, `assert size == min(N, c+1)`
   (unbounded: `N`), drop the reference, GC.
2. Write T2 per B2c; assert the output count.
3. `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestUniqValueCountCap -Dmaven-surefire-plugin.argLine="-Xmx2048m -XX:+UseSerialGC"`
4. `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient test -Dtest=TestUniqValueCountCapJob`
5. Collect the printed lines from `target/surefire-reports/*-output.txt`.

> **Amendment A2 (stage-4 audit, 2026-12-03, before any reading) — arms, repetitions, log lines.** T1 runs these arms in this order,
> each in the same test method, N = 2,000,000 values from a generator (`new Text(String.format("%012d", i))`, nothing retained by
> the caller): `unset`, `0`, `1000`, `100000`, `1000000`, then the same five again (rep 2, B2h), then `D10` (unset cap, N = 2,000,000
> inputs cycling over 10 distinct values `i % 10`, B2h). For each arm: `System.gc()` ×3, baseline `used`; build the aggregator
> from a `Configuration` as in B2b (`unset`: key not set); feed; `System.gc()` ×3; `used` again while the aggregator is still referenced;
> print one line `UNIQCAP arm=<a> rep=<r> c=<c> N=<N> distinct=<d> size=<getUniqueItems().size()> report=<getReport()> deltaBytes=<d>
> bytesPerEntry=<delta/size>`; drop the reference. Assertions are collected and checked after the last arm, so every arm prints.
> `MB` below is 10^6 bytes. T2 (B2c) runs arms `unset` then `1000` and prints `UNIQJOB c=<c> out=<part-r-00000 contents>` plus the
> job counters `Reduce input records`, `Combine input records`, `Combine output records`.
> **Disallow evidence (both tiers):** every value goes through `addNextValue` (A3 step 3), so `N − size` (T1) or
> `Reduce input records − output count` (T2, cluster) distinct values were passed to the check and not stored — the false branch of
> `:89` ran that many times; the check has no log or counter of its own.

**B2f. Predictions.**

| c | size | retained heap delta |
|---|---|---|
| unset | 2,000,000 | ≈ 208 MB (accept 150–300 MB) |
| 0 | 2,000,000 | ≈ 208 MB (cap ignored) |
| 1,000,000 | 1,000,001 | ≈ 104 MB (≈ half of unset, ±25%) |
| 100,000 | 100,001 | ≈ 10 MB |
| 1,000 | 1,001 | < 1 MB (noise) |

T2: unset → `uniq\t20000`; `c = 1000` → `uniq\t1001`.

> **Amendment A3 (stage-4 audit, 2026-12-03, before any reading) — exact bands.** The "≈" cells above are decided as follows
> (MB = 10^6 B; per-entry band 75–150 B is the filed unset band 150–300 MB divided by 2,000,000):
>
> | Arm | size (exact) | deltaBytes band |
> |---|---|---|
> | unset, 0 | 2,000,000 | 150–300 MB (75–150 B/entry) |
> | 1,000,000 | 1,000,001 | 75–150 B/entry (75.0–150.0 MB) **and** delta(1M) / delta(unset, same rep) in 0.375–0.625 (half ± 25%) |
> | 100,000 | 100,001 | 75–150 B/entry (7.5–15.0 MB) |
> | 1,000 | 1,001 | |delta| < 1 MB |
> | D10 | 10 | |delta| < 1 MB |
>
> Repetition check (B2h): for each c, |delta(rep 1) − delta(rep 2)| < 1 MB. T2: `Reduce input records` = 1,001 at c = 1000
> (one map, its combiner emits c + 1) and 20,000 unset; output as above.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| size = min(N, c+1) and delta scales with size (≈ 104 B/entry) | claim confirmed at the mechanism level |
| size = c exactly | off-by-one not present (contradicts A3 step 4, not the claim) |
| size = N for c = 1000 / delta ≈ 208 MB for all c | cap not applied; claim refuted |
| delta not proportional to size (e.g. flat ~208 MB with small size) | memory held elsewhere (values retained by caller); claim's memory part refuted |
| unset/0 case does not reach ≈ 150 MB | workload or measurement broken; not confirmed |
| T2 output ≠ c+1 with cap set | the job-config path does not reach the check; refuted for real jobs |

> **Amendment A4 (stage-4 audit, 2026-12-03, before any reading) — verdict mapping for the unit tier.** First matching row wins.
> Claim tested = B1. Effect wording fixed now.
>
> | Row | Observation (A2/A3 terms) | Verdict — Effect |
> |---|---|---|
> | U0 | a test did not run, errored before printing all arms, or the JVM options are not the ones asked (maxMemory, GC) | Invalid — undetermined (fix, restart tier) |
> | U1 | any capped arm (1000, 100000, 1M) has size = N | **Refuted — does not cap** |
> | U2 | T2 output at c = 1000 ≠ 1001 while T1's sizes are capped | **Refuted — does not cap** (job-config path does not reach the check) |
> | U3 | sizes capped, but delta of the 1000 arm ≥ 150 MB, or delta not ordered with size | **Refuted — does not cap** (count capped, memory held elsewhere) |
> | U4 | unset or 0 delta < 150 MB, D10 fails, or a repetition differs by ≥ 1 MB | Not confirmed — undetermined (limit not reached / instrument broken) |
> | U5 | every size and T2 output exact, every delta in its A3 band, D10 and repetition checks pass | **Confirmed — caps** |
> | U5′ | as U5 but every capped size = c (not c + 1) | **Confirmed — caps**; feedback: no off-by-one (contradicts A3 step 4, not B1) |
> | U6 | anything else (e.g. one delta outside its band with sizes exact) | Not confirmed — undetermined |

**B2h. Controls.** The unset and `0` runs are the positive control (same workload, heap follows N).
Feed the values from a generator, not a pre-built list, so the input itself is not retained. Run each
c twice to show GC noise < 1 MB. A duplicate-values run (N inputs, 10 distinct) should give size 10
and ~0 delta, showing the map counts distinct values only.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed: NameNode, DataNode,
ResourceManager, NodeManager (+ optional JobHistory server). JDK 8. Distribution:
`mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true` from the local copy; unpack to
`$HB=/local/hadoop-base`. Configuration (all on local disk, `$D=/local/s4data`, ≥ 10 GB free):
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$D/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$D/nn`, `dfs.datanode.data.dir=$D/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`,
  `yarn.nodemanager.resource.memory-mb=8192`, `yarn.scheduler.maximum-allocation-mb=4096`,
  `yarn.nodemanager.local-dirs=$D/nm-local`, `yarn.nodemanager.log-dirs=$D/nm-logs`,
  `yarn.nodemanager.delete.debug-delay-sec=3600` (keep container logs for reading GC logs),
  `yarn.nodemanager.vmem-check-enabled=false`.
- `mapred-site.xml`: `mapreduce.framework.name=yarn`, `yarn.app.mapreduce.am.env`,
  `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$HB`.
- `hadoop-env.sh`: `HADOOP_LOG_DIR=$D/logs`, `HADOOP_HEAPSIZE_MAX=1g`.
Test jar (`uniq.jar`, built with `javac -cp $($HB/bin/hadoop classpath)`, `jar cf`):
```java
public class UniqDesc extends org.apache.hadoop.mapreduce.lib.aggregate.ValueAggregatorBaseDescriptor {
  public java.util.ArrayList<java.util.Map.Entry<Text,Text>> generateKeyValPairs(Object k, Object v) {
    java.util.ArrayList<java.util.Map.Entry<Text,Text>> r = new java.util.ArrayList<>();
    for (String w : v.toString().split("\\s+")) if (!w.isEmpty())
      r.add(generateEntry(UNIQ_VALUE_COUNT, "uniq", new Text(w)));
    return r;
  }
}
public class UniqDriver {
  public static void main(String[] a) throws Exception {
    Job j = ValueAggregatorJob.createValueAggregatorJob(a, new Class[]{UniqDesc.class});
    j.setJarByClass(UniqDriver.class);
    System.exit(j.waitForCompletion(true) ? 0 : 1);
  }
}
```
(`createValueAggregatorJob(String[], Class[])`, `ValueAggregatorJob.java:190-212`, sets
`mapreduce.aggregate.descriptor.0=UserDefined,UniqDesc` and parses `-D` options.)

> **Amendment A5 (stage-4 audit, 2026-12-03, before any reading) — node set-up and two instruments.**
> - No build: copy the distribution built on the node (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop`,
>   `$HB=$R/hadoop`, `$D=$R/data`); configuration in `$R/conf` (copied from `$HB/etc/hadoop`, then the B3a values with `localhost`
>   ports at their defaults, checked free first); `HADOOP_LOG_DIR`, `HADOOP_PID_DIR` under `$R`; `JAVA_HOME` = JDK 8 in `hadoop-env.sh`
>   (the containers need it); `ulimit -n 65536` in the starting shell. SSH to `localhost` does not work on the node: replace
>   `start-dfs.sh`/`start-yarn.sh` by `hdfs --daemon start namenode|datanode` and `yarn --daemon start resourcemanager|nodemanager`, one
>   at a time, then `hdfs dfsadmin -safemode wait` and wait (bounded, 120 s) until the NM is RUNNING in `yarn node -list`.
>   The `mapreduce_shuffle` aux service is part of this bring-up. No JobHistory server.
> - The input of B3c is written on local disk with `awk … | split` into `$D/in/` and put to `/in`; the D10 control (B3h) input is
>   4,000,000 lines `printf "%012d\n", i % 10` split the same way, put to `/in10`.
> - **Pause instrument (new).** B3d's sampler every 2 s cannot see the aggregator at its largest: the `TreeMap` grows until the last value
>   and becomes garbage right after `context.write` (A3 step 5), a few seconds after the reduce phase starts. `uniq.jar` therefore also
>   holds `S4PauseComparator extends Text.Comparator` (byte-for-byte the same ordering), set as the **grouping comparator**
>   (`-D mapreduce.job.output.group.comparator.class=S4PauseComparator`). It is used only by the reduce task's `ReduceContextImpl`
>   (once per input record, comparing the current and next key); it counts its calls and, at each call number listed in
>   `-D s4.pause.at=<k1,k2,…>`, prints `S4PAUSE-START k=<k> t=<epoch ms>` to the task's stdout, sleeps `s4.pause.ms` (8000) ms and prints
>   `S4PAUSE-END`. At call k the aggregator holds `min(k − 1, c + 1)` values (call k precedes the addition of value k). The last pause
>   is at k = R − 1 (R = predicted reduce input records, A7), when the aggregator holds `min(R − 2, c + 1)` entries — its largest size
>   to within one entry. The mapper, combiner, reducer and `UniqValueCount` are untouched; the combiners use the sort comparator, not this one.
> - **Sampler.** `jps -v` does not show the attempt ID (a main-class argument), so B3d's `jps -v | awk '/attempt_.*_r_/'` never matches.
>   The sampler finds the reduce JVM with `ps -eo pid,args` (`YarnChild` and `attempt_…_r_`) and loops `jmap -histo:live <pid>` with
>   0.5 s sleeps while the job runs, logging `start-ms end-ms pid TreeMap$Entry-count TreeMap$Entry-bytes`.
> - One job at a time; a job not finished in 900 s is killed (`yarn application -kill`) and the arm recorded as timed out.
> - Arm order: sweep c = 1000, 100000, 1000000, 3000000, unset; D10 (unset, `/in10`); boundary c = 100000, then boundary unset.
>   The grouping comparator is set in every arm (boundary arms with no pauses).

**B3b. Knobs.** Job-level, no restart: `-D mapreduce.aggregate.max.num.unique.values=c`,
c ∈ {unset, 1000, 100000, 1000000, 3000000}. Two heap settings for the reduce task:
- Sweep: `mapreduce.reduce.memory.mb=1536`, `mapreduce.reduce.java.opts="-Xmx1024m -XX:+UseParallelGC -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps"`.
- Boundary: `mapreduce.reduce.memory.mb=512`, `mapreduce.reduce.java.opts="-Xmx256m -verbose:gc -XX:+PrintGCDetails"`, c ∈ {unset, 100000}.
Map side fixed: `mapreduce.map.memory.mb=1536`, `mapreduce.map.java.opts=-Xmx1024m`.

**B3c. Workload.** N = 4,000,000 distinct 12-char tokens, one per line, split in 8 files of 500,000:
`awk 'BEGIN{for(i=0;i<4000000;i++) printf "%012d\n", i}' | split -l 500000 - $D/in/part-`
(≈ 52 MB). All values go to one reduce key (`UniqValueCount:uniq`), so a single aggregator sees
every distinct value that survives the combiners. Unbounded reducer map: 4,000,000 × ~104 B ≈ 416 MB
(> 256 MB boundary heap, < 1024 MB sweep heap). Each map's combiner sees ≤ 500,000 distinct values
(≈ 52 MB, fits 1024 MB). With cap c, each combiner emits ≤ c+1 values, so the reducer sees
≤ min(4M, 8(c+1)) values, still ≥ c+1 distinct whenever c+1 ≤ 4M. Duration: a few minutes per run.

**B3d. Observables and instruments.**
- Reduce-task GC log (container `stdout` under `$D/nm-logs/application_*/container_*_r_*` or
  `yarn logs -applicationId <id> -log_files stdout`): peak "after GC" old-gen occupancy (`ParOldGen: X->Y`)
  during the reduce phase.
- Live entry count: while the reduce attempt runs, every 2 s:
  `pid=$(jps -v | awk '/attempt_.*_r_/{print $1}'); jmap -histo:live $pid | grep 'java.util.TreeMap\$Entry'`
  (keep max count/bytes; `:live` forces a full GC, which slows but does not change the result).
- Job outcome and output: `hdfs dfs -cat /out-c/part-r-00000` → `uniq\t<count>`; task failures with
  `java.lang.OutOfMemoryError` in the reduce attempt's `syslog`/`stderr`.
- Counters (`mapred job -status <id>` / JobHistory): reduce `Total committed heap usage`,
  `Physical memory (bytes) snapshot`, `GC time elapsed` (supporting only; committed heap lags usage).
- Not directly observable: heap held by the aggregator alone (the GC log includes framework objects,
  so use the difference against the c = 1000 run as baseline).

> **Amendment A6 (stage-4 audit, 2026-12-03, before any reading) — observables defined exactly** (sweep and D10 arms; all from
> the one reduce attempt; MB = 10^6 B; GC "K" = 1024 B):
> - **O** — the count in `/out-<arm>/part-r-00000` (`uniq\t<O>`).
> - **R** — job counter `Reduce input records`; also `Combine input/output records` and `Map output records`.
> - **E** — `java.util.TreeMap$Entry` instance count from a `jmap -histo:live` sample that started after `S4PAUSE-START` of the
>   final pause (k = R − 1) and ended before its `S4PAUSE-END` (epoch ms on both sides); the largest such sample. Also recorded:
>   the maximum E over all samples of the reduce JVM.
> - **H** — total heap after GC (`X->Y(Z)` after the young and old parts, i.e. Y) of the last `Full GC (Heap Inspection Initiated GC)`
>   line printed between that `S4PAUSE-START` and `S4PAUSE-END` in the reduce attempt's `stdout`; the `ParOldGen` after-value of the
>   same line is recorded beside it (after a ParallelGC full GC the young generation is normally empty, so they should agree).
>   **ΔH = H(arm) − H(c = 1000 arm).**
> - **Dropped values** = R − O (A2, disallow evidence).
> - Boundary arms: final job state (`mapred job -status` / the client's exit code and last lines), number of failed reduce
>   attempts, and for each failed attempt whether its `syslog`/`stderr`/`stdout` contain `java.lang.OutOfMemoryError` (heap space or
>   GC overhead limit), with the thread/phase it was thrown in (reduce, or the reduce-side in-memory merge's combiner, which builds the
>   same aggregator for the same key); for c = 100000, O.
> - Container logs are kept by `delete.debug-delay-sec=3600` and copied off after each arm.

**B3e. Procedure.**
1. Build the distribution and `uniq.jar`; write the configuration; `hdfs namenode -format`;
   `start-dfs.sh`; `start-yarn.sh`; `jps` shows NN, DN, RM, NM.
2. `hdfs dfs -mkdir -p /in && hdfs dfs -put $D/in/part-* /in/`.
3. Sweep, for each c (omit the `-D` for unset):
   `yarn jar uniq.jar UniqDriver -D mapreduce.aggregate.max.num.unique.values=c -D mapreduce.reduce.memory.mb=1536 -D mapreduce.reduce.java.opts="-Xmx1024m -XX:+UseParallelGC -verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps" -D mapreduce.map.memory.mb=1536 -D mapreduce.map.java.opts=-Xmx1024m /in /out-c 1 textinputformat`
   with the `jmap` sampling loop running in another shell; record output count, max `TreeMap$Entry`
   count/bytes, peak after-GC old gen.
4. Boundary: run unset and c = 100000 with the 512 MB / `-Xmx256m` reduce settings; record job
   success/failure and the exception in the reduce attempt logs.
5. Delete outputs between runs (`hdfs dfs -rm -r /out-*`).
6. Cleanup per B4.

**B3f. Predictions.**

| c | output `uniq` | max live `TreeMap$Entry` in reduce JVM | peak after-GC old gen (above c=1000 run) |
|---|---|---|---|
| unset | 4000000 | ≈ 4,000,000 | ≈ +400 MB (300–550) |
| 3,000,000 | 3000001 | ≈ 3,000,001 | ≈ +310 MB |
| 1,000,000 | 1000001 | ≈ 1,000,001 | ≈ +100 MB |
| 100,000 | 100001 | ≈ 100,001 | ≈ +10 MB |
| 1,000 | 1001 | ≈ 1,000 + framework baseline (< 10,000) | baseline |

Boundary (`-Xmx256m`): unset → reduce attempts fail with `OutOfMemoryError` (Java heap space or GC
overhead limit), job fails after `mapreduce.reduce.maxattempts` (4); c = 100000 → job succeeds with
`uniq\t100001`.

> **Amendment A7 (stage-4 audit, 2026-12-03, before any reading) — exact predictions.** Each map reads 500,000 distinct tokens, spills
> once (≈ 25 MB of map output < the 80 MB spill threshold of the default 100 MB sort buffer), and its combiner emits
> `min(500,000, c + 1)` values; the maps' tokens are disjoint. In the sweep (1024 MB heap) the reduce's in-memory shuffle buffer
> (≈ 0.70 × max heap) holds all map outputs (≤ 140 MB) below its merge threshold, so no reduce-side combine runs. Hence
> R = 8 × min(500,000, c + 1) and the aggregator at the final pause holds s = min(R − 2, c + 1). ΔH band: per entry 75–137.5 B
> (the filed unset band 300–550 MB over 4,000,000 entries) on the s − 1,001 entries above the c = 1000 arm, ± 3 MB baseline noise.
>
> | Arm | O | R (pauses at k) | s | E band | ΔH band |
> |---|---|---|---|---|---|
> | c = 1000 | 1001 | 8,008 (4,000; 8,007) | 1,001 | 1,001–11,001 | 0 (baseline) |
> | c = 100000 | 100001 | 800,008 (400,000; 800,007) | 100,001 | 100,001–110,001 | 4.4–16.6 MB |
> | c = 1000000 | 1000001 | 4,000,000 (1M; 2M; 3M; 3,999,999) | 1,000,001 | 1,000,001–1,010,001 | 71.9–140.4 MB |
> | c = 3000000 | 3000001 | 4,000,000 (same) | 3,000,001 | 3,000,001–3,010,001 | 221.9–415.4 MB |
> | unset | 4000000 | 4,000,000 (same) | 3,999,998 | 3,999,998–4,009,998 | 300–550 MB (filed) |
> | D10 (unset, 10 distinct) | 10 | 80 (79) | 10 | 10–10,010 | −3 to +3 MB |
>
> E's upper margin (10,000) is B3f's "framework baseline (< 10,000)". Boundary (`-Xmx256m`): unset → job FAILED, every failed reduce
> attempt (4 expected) has `OutOfMemoryError` in its logs, either in the reduce or in the reduce-side in-memory merge's combiner (at
> 256 MB the shuffle buffer's merge threshold is ≈ 113 MB, below the ≈ 140 MB of map output, so that combine may run first; both
> are `UniqValueCount` on the same key); c = 100000 → SUCCEEDED, O = 100001, no reduce attempt failed.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| entry count and old gen follow min(N, c+1), output = c+1 | claim confirmed on the real resource |
| unset OOMs at 256 MB, c = 100000 succeeds | cap governs whether the reduce heap fits; confirmed |
| entry count ≈ 4M and old gen ≈ +400 MB for c = 1000 | cap not applied in the daemon path; claim refuted |
| output = c+1 but heap still ≈ +400 MB | count capped but memory held elsewhere; memory part refuted |
| unset run does not exceed baseline by ≥ 300 MB, or does not OOM at 256 MB | workload did not reach the limit (e.g. combiners or input wrong); not confirmed |
| c = 100000 also OOMs at 256 MB | other heap consumers dominate (A4); inconclusive for the cap, revisit settings |

> **Amendment A8 (stage-4 audit, 2026-12-03, before any reading) — verdict mapping for the cluster tier.** First matching row wins;
> claim tested = B1; terms from A6/A7.
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | bring-up failed, a sweep/D10 job failed or timed out, R differs from A7 (pause at the wrong place), or no E sample / no Heap-Inspection GC inside an arm's final pause | Invalid — undetermined (harness defect: fix, restart tier) |
> | K1 | O ≥ 3,999,000 or E ≥ 3,999,000 in the c = 1000 or c = 100000 arm | **Refuted — does not cap** |
> | K2 | O and E in band for the capped arms, but H(c = 1000) − H(D10) ≥ 300 MB or ΔH of c = 100000 ≥ 300 MB | **Refuted — does not cap** (count capped, memory held elsewhere) |
> | K3 | unset ΔH < 300 MB, or boundary unset did not fail with `OutOfMemoryError` | Not confirmed — undetermined (limit not reached) |
> | K4 | boundary c = 100000 fails with `OutOfMemoryError` | Not confirmed — undetermined (other heap consumers dominate) |
> | K5 | every O, R, E, ΔH in its A7 band, D10 control in band, boundary as A7 | **Confirmed — caps** |
> | K6 | anything else (e.g. one ΔH or E outside its band with O exact) | Not confirmed — undetermined |

**B3h. Controls.** The unset run is the positive control: the same job and data drive heap to
≈ +400 MB / OOM when no cap binds. The c = 1000 run gives the framework baseline. Same input, same
map settings and one reducer across runs; `mapreduce.reduce.input.buffer.percent` left at `0.0` so
shuffled data is not kept in heap during reduce. A run with 4,000,000 lines of only 10 distinct values
and no cap should show baseline heap (map counts distinct values).

**B4. Risks and cleanup.** Disk: input ≈ 52 MB, HDFS + intermediate < 2 GB under `$D` on local disk;
never use shared storage. Memory: at most 8 GB for NM containers; check host has ≥ 12 GB free.
Ports: default 9000, 9870, 9864-9867, 8030-8033, 8042, 8088; check free (`ss -ltn`) first. The
`jmap` loop must be stopped (`kill %1`) after each run. Cleanup: `stop-yarn.sh`; `stop-dfs.sh`;
`mapred --daemon stop historyserver` if started; `jps` shows no NameNode, DataNode, ResourceManager,
NodeManager, YarnChild or MRAppMaster; then `rm -rf $D`. Unit tier: build only in the local copy; no
processes left after `mvn` exits (check `jps` for surefire forks).

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/UniqValueCount.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/ValueAggregatorBaseDescriptor.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/ValueAggregatorReducer.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/ValueAggregatorCombiner.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/ValueAggregatorMapper.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/ValueAggregatorJob.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/ValueAggregatorJobBase.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/lib/aggregate/UserDefinedValueAggregatorDescriptor.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/lib/aggregate/ValueAggregatorBaseDescriptor.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/lib/aggregate/UniqValueCount.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/lib/aggregate/ValueAggregatorReducer.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (lines 522-525)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate/TestMapReduceAggregates.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/lib/aggregate/AggregatorTests.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapred/lib/aggregate/TestAggregates.java
- hadoop-mapreduce-project/hadoop-mapreduce-examples/src/main/java/org/apache/hadoop/examples/AggregateWordCount.java (grep only)
- hadoop-project/pom.xml (surefire argLine, line 187)

## D. Stage-4 feedback

**2026-12-03, run 1 on `pc82` (results file `results/mapreduce.aggregate.max.num.unique.values-addNextValue-maxNumItems--autonomous.md`,
written at `~/writeup-hadoop/out/o52/results.md`).** Amendments A1–A8 applied at the audit before any reading (frozen sha256
`5671480ecb8a6f24b7f4f88eb8071f7c11a5fbb3026e0492246fd5be35578cf1`).
- **Unit: Not confirmed** (A4 row U4; Effect undetermined). Every size, report and per-entry delta in band (size = min(N, c + 1);
  93–104 B/entry; 1M/unset ratio 0.48 / 0.50; D10 1.4 KB; T2 `uniq\t20000` / `uniq\t1001`), but the B2h repetition control missed
  for unset (13.2 MB) and 1M (10.4 MB): two baselines in the shared surefire JVM still held the previous arm's objects (`after`
  readings agree within 1.6 KB).
- **Cluster: Confirmed — caps** (A8 row K5). Live `TreeMap$Entry` at the last reduce record 1,984 / 100,984 / 1,000,984 / 3,000,984 /
  4,000,981 for c = 1000 / 100k / 1M / 3M / unset (≈ 983 framework entries + min(R − 2, c + 1)); heap above the c = 1000 run 10.3 /
  103.9 / 311.9 / 416.0 MB (104 B per entry); output c + 1; at `-Xmx256m` unset fails after 4 OOM attempts in
  `UniqValueCount.addNextValue:90` (one attempt's OOM inferred from `YarnUncaughtExceptionHandler:69`), c = 100000 succeeds.
- **Outcome class: undetermined** (unit tier did not settle). Owner call: accepting the unit miss as an instrument artefact gives
  **true positive**.
- The off-by-one (cap c keeps c + 1, A3 step 4) holds at runtime. No refutation; §A/B1 unchanged.
- Recommendations for stage 3: a retained-heap unit test should run one JVM per knob value; a cluster design whose peak is at the
  end of one `reduce()` call needs a way to observe that moment (here a pausing grouping comparator, A5); note that the combiner
  applies the cap per map, so the reported count is c + 1 regardless of which values survive.
