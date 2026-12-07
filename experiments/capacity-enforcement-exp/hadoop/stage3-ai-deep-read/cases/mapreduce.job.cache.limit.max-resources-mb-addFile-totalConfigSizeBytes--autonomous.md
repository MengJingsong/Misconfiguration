# mapreduce.job.cache.limit.max-resources-mb — verification solution  <!-- file: cases/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`JobResourceUploader.java:594`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L594) — `if (totalConfigSizeBytes > 0 && totalSizeBytes > totalConfigSizeBytes)` in `LimitChecker.addFile` (unit kind: row) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive` — with `L > 0`, job submission fails before any resource is copied when the summed stored length of all localization resources exceeds `L` MiB, so the bytes a job puts into the staging directory and into NodeManager local caches for localization (as stored, i.e. before archive unpacking) are bounded by `L` MiB per replica / per node. Default `0` disables the cap; archives are counted compressed. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `mapreduce.job.cache.limit.max-resources-mb` (exact key; no placeholder).
- Kind: configuration key (MapReduce job / client configuration).
- First declared: [`MRJobConfig.java:1263`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L1263) (`MAX_RESOURCES_MB`), default constant `MAX_RESOURCES_MB_DEFAULT = 0` at `MRJobConfig.java:1264`. `mapred-default.xml:2181-2189` documents the same default `0` ("If set to 0 the limit is ignored"). Constant and XML agree; at runtime the `mapred-default.xml` value (0) is what `conf.getLong` returns when the key is not set elsewhere, and the constant is the fallback only if the default resource is not loaded — both give 0.
- Unit: MiB (multiplied by `1024 * 1024` into `totalConfigSizeBytes`, `JobResourceUploader.java:570`).
- How set: `mapred-site.xml` on the **submitting client**, or per job (`-Dmapreduce.job.cache.limit.max-resources-mb=N` through `ToolRunner`/`GenericOptionsParser`, or `job.getConfiguration().setLong(...)`). No daemon reads it; no restart or refresh is involved — it takes effect at the next submission. An administrator can mark it `<final>true</final>` in the client's `mapred-site.xml` to stop `-D` overrides, but a user with their own client configuration can always set it.
- Reader: the job client process (`JobSubmitter` → `JobResourceUploader`), in `LimitChecker`'s constructor (`JobResourceUploader.java:563-566`).
- Siblings in the same checker (not the target): `mapreduce.job.cache.limit.max-resources` (count, `MRJobConfig.java:1254`) and `mapreduce.job.cache.limit.max-single-resource-mb` (per file, `MRJobConfig.java:1272-1273`).

**A2. What it caps.** Disk: the total size of the resources a single MapReduce job submits for localization — distributed-cache files and archives (`mapreduce.job.cache.files`, `mapreduce.job.cache.archives`), `-files`, `-libjars`, `-archives` (`tmpfiles`/`tmpjars`/`tmparchives`), shared-cache-programmatic resources, and the job jar. These bytes are (a) copied into the job's staging directory on the default FS (`yarn.app.mapreduce.am.staging-dir`, default `/tmp/hadoop-yarn/staging`, `mapred-default.xml:1371-1372`), when they are not already on that FS, and (b) downloaded by each NodeManager that runs a task of the job into `yarn.nodemanager.local-dirs` (filecache/usercache). The compared quantity is `totalSizeBytes`, the running sum of `FileStatus.getLen()` of every regular file reached (directories walked recursively), `JobResourceUploader.java:588-589,627,636`.

**A3. Mechanism.**
1. `JobSubmitter.submitJobInternal` → `copyAndConfigureFiles` (`JobSubmitter.java:195`) → `JobResourceUploader.uploadResources` (`JobSubmitter.java:98`, `JobResourceUploader.java:132-139`).
2. `uploadResourcesInternal` creates the (empty) submit dir (`JobResourceUploader.java:174`), collects `tmpfiles`, `tmpjars`, `tmparchives`, the job jar and shared-cache lists (`:183-195`), then calls `checkLocalizationLimits` at `:198` — **before** any `uploadFiles/uploadLibJars/uploadArchives/uploadJobJar` (`:205-211`).
3. `checkLocalizationLimits` (`:493-532`) builds a `LimitChecker` (`:497`; reads the key at `:563-566`, computes `totalConfigSizeBytes = maxSizeMB * 1024 * 1024` at `:570`). If no limit is set (`hasLimits()` false, `:583-585`) it returns at once (`:498-501`). Otherwise it calls `explorePath` for every DC file, DC archive, file, libjar, archive and the job jar (`:508-531`); `explorePath` (`:618-637`) qualifies scheme-less paths as local, stats them (cached in `statCache`), recurses into directories, and calls `addFile(path, status.getLen())` (`:636`) for files.
4. `addFile` adds the length (`:589`), then the check: [`JobResourceUploader.java:594`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L594-L597) `if (totalConfigSizeBytes > 0 && totalSizeBytes > totalConfigSizeBytes)` → `throw new IOException(MAX_TOTAL_RESOURCE_MB_ERR_MSG + " (Max: " + maxSizeMB + "MB).")` (message text "This job has exceeded the maximum size of submitted resources", `:553-554`).
5. Outcomes: **over** (strictly greater than `L × 1048576` bytes) → the IOException propagates out of `submitJobInternal`; its `finally` sees `status == null` and deletes the submit dir (`JobSubmitter.java:259-264`). Nothing has been copied, no application is submitted to the RM, no NM localizes anything. **At or under** → upload proceeds normally. The check is cumulative, so it fires at the first resource that pushes the sum over; equality passes.
6. Bypasses / overshoot:
   - `L = 0` (default) or negative → no cap.
   - Archives are counted at stored (compressed) length; the NM unpacks them (`-archives`, DC archives, and the job jar, which is localized as a pattern/archive), so NM local-dir usage can exceed `L` by the expansion ratio.
   - Not counted: `job.xml`, split files (`job.split`, `job.splitmetainfo`), the log4j file added by `addLog4jToDistributedCache` (`:212`, `:793`) and the credentials file — written to staging after or outside the check.
   - Physical disk = logical bytes × replication in HDFS staging (`mapreduce.client.submit.file.replication`, default 10, `mapred-default.xml:762-763`, capped by live DataNodes) and × number of NMs that localize the job; the cap is on logical per-job bytes, not per host or across jobs.
   - Only jobs submitted through `JobSubmitter` are checked; other YARN applications (distributed shell, Spark, ...) and data a task reads/writes at runtime are not governed.
   - Sizes are read from `FileStatus` at submission time; a file that grows between the check and the copy is copied at its new size (race, not practically relevant).

**A4. Other consumers.** HDFS staging also holds job.xml, splits, the job history/conf files; NM local dirs hold other jobs' caches, container work dirs, intermediate map output (`yarn.nodemanager.local-dirs`) and logs (`yarn.nodemanager.log-dirs`). The NM-wide cache size is governed separately by `yarn.nodemanager.localizer.cache.target-size-mb` and cleanup interval, and disk health by the NM disk checker — none is this constraint.

**A5. Evidence beyond the source.**
- `TestJobResourceUploader#testAtResourcesMBLimit` / `#testOverResourcesMBLimit` (`hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploader.java:135-161`): 7 resources × 1 MB, limit 7 passes, 8 resources fail.
- `TestMRJobs#testSleepJobWithLocalResourceUnderLimit` / `#testSleepJobWithLocalResourceSizeOverLimit` / `#testSleepJobWithLocalResourceCheckAndRemoteJar` (`hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/v2/TestMRJobs.java:245-290`): end-to-end through `MiniMRYarnCluster`.
- `mapred-default.xml:2171-2199` descriptions.
- The limits were introduced by Apache JIRA MAPREDUCE-6690 ("Limit the number of resources a single map reduce job can submit for localization"), https://issues.apache.org/jira/browse/MAPREDUCE-6690 (cited from memory of the issue; not re-read in this session).

## B. Verification solution

**B1. Claim under test.** With `mapreduce.job.cache.limit.max-resources-mb = L > 0`, a MapReduce job whose localization resources (DC files/archives, `-files`, `-libjars`, `-archives`, job jar) sum to more than `L × 1048576` bytes is rejected at submission with "This job has exceeded the maximum size of submitted resources (Max: L MB)." and leaves zero bytes of those resources in staging and on NodeManager local dirs; a job at or under that sum is accepted and its staged/localized resource bytes (stored form) equal the summed size ≤ `L` MiB. With `L = 0` the same over-limit job is accepted.

### B2. Unit tier

**B2a. Environment and build.** Linux, JDK 8, Maven ≥ 3.3. Copy the source to local disk (`rsync -a <source>/ /mydata/<run>/hadoop-3.4.2/`), never build in the shared tree. Build: `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests -Dmaven.javadoc.skip=true`. Add a new test class `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestCacheLimitMbProbe.java` in the copy (package `org.apache.hadoop.mapreduce` so the package-private constructor `JobResourceUploader(FileSystem, boolean)`, `JobResourceUploader.java:70`, is accessible). The module already has `hadoop-hdfs` test-jar (`pom.xml:57-59`), so `MiniDFSCluster` is available (as used in `TestJobResourceUploaderWithSharedCache.java:90`). Run: `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestCacheLimitMbProbe`. Default surefire JVM options suffice; set `-Dtest.build.data=/mydata/<run>/unit-data` so MiniDFSCluster data stays on local disk.

**B2b. Knobs.** `MRJobConfig.MAX_RESOURCES_MB` (`L`) ∈ {0, 64} set with `conf.setLong` on the job's configuration. 64 MiB is small enough to build quickly and large enough to sit well above per-file filesystem overhead. Keep `MAX_RESOURCES` and `MAX_SINGLE_RESOURCE_MB` at 0 so only the target check can fire. Set `mapreduce.client.submit.file.replication=1` (one DataNode) so logical = physical bytes.

**B2c. Workload.** In `@BeforeClass` start `MiniDFSCluster` (1 DN). Create local files under `/mydata/<run>/unit-data/res/` filled with random bytes (`java.util.Random` with fixed seed, so archives cannot compress them away): `f1..f3` of 16,777,216 B each, a job jar `job.jar` of exactly 1,048,576 B (any bytes; it is only stat'ed and copied), and a filler `fX` whose size makes the total hit the boundary. Totals (B = 67,108,864 = 64 MiB):
- U (under): f1,f2,f3 + jar = 3×16,777,216 + 1,048,576 = 51,380,224 < B.
- A (at): U + fX with |fX| = B − 51,380,224 = 15,728,640 → total = 67,108,864 = B (passes, `>` is strict).
- O (over by 1): U + fX' with |fX'| = 15,728,641 → total = 67,108,865 = B + 1.
- Ordering variant O2: same as O but list fX' first in `tmpfiles`, to show the cumulative check fires on the resource that crosses (independent of order, total is what matters).
For each case: `Job job = Job.getInstance(conf)`; `conf.set("tmpfiles", <comma-separated file:// URIs>)`; `job.setJar(<file:// jar path>)`; new `JobResourceUploader(dfs.getFileSystem(), false)`; `Path submitDir = new Path("/staging/" + caseName)`; call `uploader.uploadResources(job, submitDir)` in a try/catch.

> **Stage-4 amendment A1 (2026-12-03, audit, before any reading) — B2a on the node.** Node `pc75`, run folder
> `R=/mydata/jingsong-s4/mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous-run1`. Source: `copy-source.sh $R/src` (not `rsync` of the shared tree). **No `-am install`** (never install into the
> shared `~/.m2`; all 3.4.2 artifacts are already there): run `mvn -o -B test -Dtest=TestCacheLimitMbProbe` inside
> `$R/src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core` with `JAVA_HOME` = JDK 8. The
> test reads its data directory from the environment variable `CACHELIM_DATA` (= `$R/unit-data`) and starts
> `MiniDFSCluster` with `new MiniDFSCluster.Builder(conf, new File($CACHELIM_DATA, "dfs"))` (surefire may not pass `-D`
> user properties; `-Dtest.build.data` is not relied on). `tmpfiles`, `mapreduce.client.submit.file.replication=1` and the
> knob are set on `job.getConfiguration()` (`Job.getInstance(conf)` copies `conf`). The test is
> `harness/TestCacheLimitMbProbe.java` (copied into the source copy), driven by `harness/unit-run.sh`.
>
> **Stage-4 amendment A2 (2026-12-03, audit) — B2b/B2c/B2e: a dose-response over four knob values, readings printed.** Group A
> needs ≥ 3 knob values including the default, with usage compared across them. Added arms, each at the boundary and one byte
> past it: **L = 16** — A16 = {jar, fX} = 16,777,216 B, O16 = {jar, fX'} = 16,777,217 B; **L = 128** — A128 = {f1..f7, jar, fX}
> = 134,217,728 B, O128 = {f1..f7, jar, fX'} = 134,217,729 B; **L = 0** — O128@0 (the O128 set). `f4..f7` are 16,777,216 B of
> seeded random bytes like `f1..f3`. Arm order (one `@Test`, fixed order, one fresh `submitDir` and a fresh `Job` per arm; no
> assertion stops the run, every arm prints one line): U64, A64, O64, O2-64, O64@0, A16, O16, A128, O128, O128@0. Each arm
> prints `CACHELIM,<arm>,<L>,<sumBytes>,<limitBytes>,<outcome>,<message>,<topFrame>,<stagedLength>,<spaceConsumed>,<filesLen>,<jarLen>`
> where `sumBytes` = Σ `localFs.getFileStatus(p).getLen()` over the arm's files and jar (computed by the test), `topFrame` =
> class#method of the exception's first stack frame (direct evidence the disallow branch fired), `stagedLength`/`spaceConsumed`
> = `getContentSummary(submitDir)`, `filesLen` = length of `submitDir/files` (0 if absent), `jarLen` = length of
> `submitDir/job.jar` (0 if absent). B2e step 4 is replaced by the run folder's bulk cleanup at the end of the run.

**B2d. Observables and instruments.**
- Outcome: exception or not; exception message (assert contains `JobResourceUploader.MAX_TOTAL_RESOURCE_MB_ERR_MSG` and "(Max: 64MB)").
- The check's operand: `totalSizeBytes` is a private field of a private class and cannot be read directly; compute it independently in the test as Σ `localFs.getFileStatus(p).getLen()` and log it alongside `L × 1048576`. Optionally call `uploader.checkLocalizationLimits(conf, files, libjars, archives, jar, new HashMap<>())` (`:493`, `@VisibleForTesting`) separately to isolate the check from the copies.
- Usage: `dfs.getFileSystem().getContentSummary(submitDir).getLength()` and `.getSpaceConsumed()` after the call (0 / directory absent if rejected — note `uploadResources` itself does not delete the empty submit dir; `JobSubmitter` does, `JobSubmitter.java:259-264`, so in the unit tier an empty dir with length 0 is expected on rejection).
- Not observable here: NM localization (no NM in this tier).

**B2e. Procedure.**
1. Copy tree, build as B2a.
2. Write `TestCacheLimitMbProbe` with one `@Test` per (case, L) pair: (U,64), (A,64), (O,64), (O2,64), (O,0). Each uses a fresh `submitDir`. Log `case, L, sumBytes, limitBytes, outcome, message, stagedLength, spaceConsumed`.
3. Run the test command; collect the log from `target/surefire-reports/TestCacheLimitMbProbe-output.txt`.
4. `rm -rf /mydata/<run>/unit-data` afterwards.

**B2f. Predictions.**
| Case | L | Σ bytes | Outcome | stagedLength |
|---|---|---|---|---|
| U | 64 | 51,380,224 | accepted | 51,380,224 (files dir + job.jar) |
| A | 64 | 67,108,864 | accepted | 67,108,864 |
| O | 64 | 67,108,865 | IOException "…maximum size of submitted resources (Max: 64MB)." | 0 |
| O2 | 64 | 67,108,865 | same IOException | 0 |
| O | 0 | 67,108,865 | accepted (check disabled by `hasLimits()` false) | 67,108,865 |
`spaceConsumed` = `stagedLength` × 1 with replication 1.

> **Stage-4 amendment A3 (2026-12-03, audit) — B2f for the added arms and observables.**
>
> | Arm | L | Files | sumBytes | Outcome | stagedLength = spaceConsumed | filesLen / jarLen |
> |---|---|---|---|---|---|---|
> | A16 | 16 | jar, fX | 16,777,216 | accepted | 16,777,216 | 15,728,640 / 1,048,576 |
> | O16 | 16 | jar, fX' | 16,777,217 | IOException "…maximum size of submitted resources (Max: 16MB)." | 0 | 0 / 0 |
> | A128 | 128 | f1..f7, jar, fX | 134,217,728 | accepted | 134,217,728 | 133,169,152 / 1,048,576 |
> | O128 | 128 | f1..f7, jar, fX' | 134,217,729 | IOException "(Max: 128MB)." | 0 | 0 / 0 |
> | O128@0 | 0 | as O128 | 134,217,729 | accepted | 134,217,729 | 133,169,153 / 1,048,576 |
>
> For the filed arms: `filesLen` = stagedLength − 1,048,576 and `jarLen` = 1,048,576 when accepted; 0 / 0 when rejected.
> Every rejected arm's `topFrame` is `org.apache.hadoop.mapreduce.JobResourceUploader$LimitChecker#addFile`. `sumBytes` equals
> the Σ column of B2f / this table for every arm (checks the workload, not the claim).

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| Table B2f matches | Claim supported at the mechanism level: the check bounds staged bytes at `L` MiB with a strict `>` boundary. |
| O at L=64 accepted, staged 67,108,865 | Claim wrong: the check does not fire (e.g. limit not read, or check bypassed). |
| A at L=64 rejected | Boundary is `≥`, not `>` — claim's boundary wrong (cap still holds, tighter). |
| O at L=64 rejected but stagedLength > 0 | Copy happens before the check — the cap does not prevent usage; claim wrong. |
| O at L=0 rejected | Another limit is set (check MAX_RESOURCES/MAX_SINGLE_RESOURCE_MB) — invalid run. |
| U rejected | Size accounting larger than expected (e.g. directory sizes counted) — trace mismatch. |

> **Stage-4 amendment A4 (2026-12-03, audit) — B2g completed, with the verdict for each row.** Rows are read in order;
> the first that applies is the result.
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | the test did not run all ten arms, or any `sumBytes` differs from its table value | Invalid (fix, restart the tier) |
> | U1 | a control arm (O64@0, O128@0) is rejected or its stagedLength ≠ sumBytes | Invalid (another limit active, or the copy path not taken) |
> | U2 | any over arm (O64, O2-64, O16, O128) is accepted, or is rejected with stagedLength > 0 | **Refuted — does not cap** |
> | U3 | a rejected arm's message lacks "maximum size of submitted resources" or the right "(Max: L MB)", or its topFrame is not `LimitChecker#addFile` | Not confirmed — undetermined (another check fired) |
> | U4 | all over arms rejected with 0 staged, but an at/under arm (U64, A64, A16, A128) is rejected or stages ≠ sumBytes | Not confirmed — caps (the boundary or the accounting differs from B1) |
> | U5 | every arm matches B2f and A3 | **Confirmed — caps** (staged bytes ≤ L MiB at three limits, strict `>` boundary, disallow branch observed) |
> | U6 | anything else | Not confirmed — undetermined |

**B2h. Controls.** L=0 run with the same over-limit set (positive control that usage moves with the workload when uncapped); sibling limits held at 0; random content so file sizes are exact; independent Σ computed in the test; fresh submit dir per case so earlier copies are not counted.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed HDFS + YARN from the tag. Build in the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. JDK 8 (or 11). `export HADOOP_HOME=/mydata/<run>/hadoop HADOOP_CONF_DIR=/mydata/<run>/conf HADOOP_LOG_DIR=/mydata/<run>/logs HADOOP_HEAPSIZE_MAX=1g`. Configuration (all on local disk with ≥ 5 GB free):
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`; `hadoop.tmp.dir=/mydata/<run>/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`; `dfs.namenode.name.dir=/mydata/<run>/nn`; `dfs.datanode.data.dir=/mydata/<run>/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`; `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`; `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`; `yarn.nodemanager.resource.memory-mb=4096`; `yarn.scheduler.minimum-allocation-mb=256`; `yarn.nodemanager.vmem-check-enabled=false`; `yarn.nodemanager.delete.debug-delay-sec=3600` (keeps app-level localized files after the job for measurement; `yarn-default.xml:1396`).
- `mapred-site.xml`: `mapreduce.framework.name=yarn`; `yarn.app.mapreduce.am.resource.mb=1024`; `mapreduce.map.memory.mb=512`; `mapreduce.reduce.memory.mb=512`; `mapreduce.client.submit.file.replication=1`; `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$HADOOP_HOME` (literal path). Do **not** set the target key here; it is passed per job.
Daemons: NameNode, DataNode, ResourceManager, NodeManager (no history server needed).

> **Stage-4 amendment A5 (2026-12-03, audit) — B3a on the node.** No build: copy the built distribution
> (`cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop`) and `cp -r` its `etc/hadoop` to
> `$R/conf`; `/mydata/<run>` = `$R`. JDK 8 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), `ulimit -n 65536` in the
> starting shell, `HADOOP_PID_DIR=$R/pids`. SSH to `localhost` does not work on the node: B3e step 1's `start-dfs.sh` /
> `start-yarn.sh` and B4's `stop-*.sh` are replaced by `hdfs --daemon start|stop namenode|datanode` and
> `yarn --daemon start|stop resourcemanager|nodemanager`, each followed by a bounded wait (`dfsadmin -safemode wait` with a
> timeout; the NM registered, `yarn node -list` shows 1 RUNNING node) before the next. The MapReduce shuffle service
> (`yarn.nodemanager.aux-services=mapreduce_shuffle`) is cluster bring-up. Also set
> `yarn.nodemanager.aux-services.mapreduce_shuffle.class=org.apache.hadoop.mapred.ShuffleHandler`. Every job runs under
> `timeout 300`. Harness: `harness/cluster-run.sh` (run by `harness/driver.sh`).

**B3b. Knobs.** `-Dmapreduce.job.cache.limit.max-resources-mb=L`, L ∈ {0, 64}, per job on the `yarn jar` command line (no restart; the examples driver uses `ToolRunner`). Also `-Dmapreduce.task.files.preserve.failedtasks=true` on every job so the AM does not delete the staging dir at job end (`MRAppMaster.java:586-595,615-620`), letting the staged bytes be measured after completion.

**B3c. Workload.** `hadoop-mapreduce-examples-3.4.2.jar wordcount` on a tiny input (`/in/small.txt`, a few lines), with `-files` pointing at local random files. Let J = `stat -c %s $HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar` (the job jar, counted by the check). Check J < 15,728,640; if not, shrink fX accordingly. Files (random bytes, `head -c <n> /dev/urandom > <f>` in `/mydata/<run>/res/`): f1,f2,f3 of 16,777,216 B; fA of (15,728,640 + 1,048,576 − J) = 16,777,216 − J B; fO of 16,777,216 − J + 1 B. Totals with the jar: U = 50,331,648 + J; A = 3×16,777,216 + (16,777,216 − J) + J = 67,108,864; O = 67,108,865. Archive overshoot case Z: `head -c 209715200 /dev/zero > zeros.bin; tar czf z.tgz zeros.bin` (200 MiB of zeros; the gzip archive is far below 64 MiB — record its size Zc), submitted with `-archives file:///mydata/<run>/res/z.tgz` at L=64; Σ = Zc + J. Each job runs well under a minute.

Commands (one per case, distinct output dirs):
```
yarn jar $HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar wordcount \
  -Dmapreduce.job.cache.limit.max-resources-mb=<L> -Dmapreduce.task.files.preserve.failedtasks=true \
  -files file:///mydata/<run>/res/f1,file:///mydata/<run>/res/f2,file:///mydata/<run>/res/f3[,file:///mydata/<run>/res/fA|fO] \
  /in/small.txt /out/<case>-L<L>
```

> **Stage-4 amendment A6 (2026-12-03, audit) — B3b/B3c/B3e: a third knob value, an order variant, exact measurements.**
> Group A needs ≥ 3 knob values including the default: added **L = 32** arms A32 = `-files f1,fA` (16,777,216 + 16,777,216 − J
> + J = 33,554,432 B with the jar) and O32 = `-files f1,fO` (33,554,433 B). B3e step 5's order variant is run (O64r =
> `-files fO,f1,f2,f3` at L = 64). Fixed order: U64, A64, O64, O64r, A32, O32, O0 (positive control), Z64. Every job gets
> `-Dmapreduce.job.cache.limit.max-resources-mb=<L> -Dmapreduce.task.files.preserve.failedtasks=true`, a fresh output dir,
> and `/in/small.txt` (one line, "a b c a"). Measurements after each job (and before the first):
> - **client**: exit code; stderr lines with `exceeded the maximum size of submitted resources`; the job ID line.
> - **apps**: `yarn application -list -appStates ALL` count (header lines excluded).
> - **staged counted bytes**: for each staging job dir not present before the job (`hdfs dfs -ls /tmp/hadoop-yarn/staging/$USER/.staging`),
>   `hdfs dfs -du -s <dir>/files` (or `<dir>/archives` for Z) + `hdfs dfs -stat %b <dir>/job.jar`; the whole job dir's `-du -s` is recorded too.
> - **NM counted bytes**: Σ `stat -c %s` of regular files under `$R/nm-local/usercache/*/filecache` and
>   `$R/nm-local/usercache/*/appcache/*/filecache` that did not exist before the job and whose basename is one of the job's
>   `-files` basenames (Z: `zeros.bin`), i.e. this job's localized copies of the counted resources excluding `job.jar`; plus
>   `du -sb $R/nm-local` before/after (recorded, not predicted). The localized `job.jar` directory size is recorded, not predicted.
> - **HDFS**: `hdfs dfs -du -s /` before/after (recorded, not predicted).
> J is measured as `stat -c %s` of the examples jar and must equal the staged `job.jar` length of every accepted job.

**B3d. Observables and instruments.**
- Client exit code and stderr (grep `exceeded the maximum size of submitted resources`).
- Whether an application reached the RM: `yarn application -list -appStates ALL` count before/after.
- Staged bytes: `hdfs dfs -du -s /tmp/hadoop-yarn/staging/$USER/.staging/job_*` per job (logical bytes of files/, libjars/, archives/, job.jar, job.xml, splits) and `hdfs dfs -du -s .../files` and `.../job.jar` for the counted part only; plus `hdfs dfs -ls` of the job dir. Total HDFS usage: `hdfs dfs -du -s /` and `hdfs dfsadmin -report | grep 'DFS Used:'` before/after each job.
- NM local-dir bytes: `du -sb /mydata/<run>/nm-local` before/after each job, and per app `du -sb /mydata/<run>/nm-local/usercache/$USER/appcache/<appId>/filecache /mydata/<run>/nm-local/usercache/$USER/filecache`.
- Not directly observable: the in-process `totalSizeBytes`; inferred from Σ of `stat -c %s`. Physical block files on the DN include `.meta` checksums (~0.8 % of data), so compare with `hdfs dfs -du` (logical), not `du` on `dn/`.

**B3e. Procedure.**
1. Build, unpack, write config (B3a). `hdfs namenode -format -nonInteractive`; `start-dfs.sh`; `start-yarn.sh`; `jps` shows NameNode, DataNode, ResourceManager, NodeManager.
2. `hdfs dfs -mkdir -p /in /tmp; echo "a b c a" | hdfs dfs -put - /in/small.txt`. Create resource files (B3c); record J, Zc and all `stat -c %s`.
3. Baselines: `hdfs dfs -du -s /`, `du -sb /mydata/<run>/nm-local`, app count.
4. Run, in order, each followed by the B3d measurements: (U, L=64), (A, L=64), (O, L=64), (O, L=0) [positive control], (Z, L=64) [archive overshoot]. Between jobs record new staging job dirs (`hdfs dfs -ls /tmp/hadoop-yarn/staging/$USER/.staging`).
5. Optional repeat of (O, L=64) with fO listed first in `-files` (order independence).
6. Teardown (B4).

**B3f. Predictions.**
| Case | L | Σ counted | Client result | New app at RM | Staged counted bytes (files/ + job.jar) | NM local-dir increase from this job's resources |
|---|---|---|---|---|---|---|
| U | 64 | 50,331,648 + J | success | yes | 50,331,648 + J | ≈ 50,331,648 + unpacked jar size (job jar is unpacked) |
| A | 64 | 67,108,864 | success | yes | 67,108,864 | ≈ 50,331,648 + (16,777,216 − J) + unpacked jar |
| O | 64 | 67,108,865 | fails, stderr "This job has exceeded the maximum size of submitted resources (Max: 64MB)." | no | 0 (no staging job dir remains) | 0 |
| O | 0 | 67,108,865 | success | yes | 67,108,865 | ≈ 67,108,865 − J + unpacked jar |
| Z | 64 | Zc + J | success | yes | Zc + J | ≥ 209,715,200 (unpacked zeros.bin) — exceeds L |
The relation that matters: for every accepted job with L=64, staged counted bytes ≤ 67,108,864; the over-limit job stages 0 bytes and creates no app; with L=0 the same set stages > 67,108,864. Case Z shows the NM-side unpacked usage is not bounded by L (stated limit of the cap, not a refutation of the claim, which is about stored bytes).

> **Stage-4 amendment A7 (2026-12-03, audit) — B3f made exact for every arm.**
>
> | Arm | L | Resources | Σ counted | Client | New apps | Staged counted bytes | NM counted bytes |
> |---|---|---|---|---|---|---|---|
> | U64 | 64 | -files f1,f2,f3 | 50,331,648 + J | exit 0 | +1 | 50,331,648 + J | 50,331,648 |
> | A64 | 64 | -files f1,f2,f3,fA | 67,108,864 | exit 0 | +1 | 67,108,864 | 67,108,864 − J |
> | O64 | 64 | -files f1,f2,f3,fO | 67,108,865 | exit ≠ 0, stderr "…maximum size of submitted resources (Max: 64MB)." | +0 | no new staging job dir (0) | 0 |
> | O64r | 64 | -files fO,f1,f2,f3 | 67,108,865 | as O64 | +0 | 0 | 0 |
> | A32 | 32 | -files f1,fA | 33,554,432 | exit 0 | +1 | 33,554,432 | 33,554,432 − J |
> | O32 | 32 | -files f1,fO | 33,554,433 | exit ≠ 0, "(Max: 32MB)." | +0 | 0 | 0 |
> | O0 | 0 | -files f1,f2,f3,fO | 67,108,865 | exit 0 | +1 | 67,108,865 | 67,108,865 − J |
> | Z64 | 64 | -archives z.tgz | Zc + J | exit 0 | +1 | Zc + J | `zeros.bin` 209,715,200 (> 67,108,864) |
>
> "Staged counted bytes" and "NM counted bytes" are exact (A6 definitions); the NM-local-dir and HDFS totals are recorded only.

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| Matches B3f | Claim confirmed: the key caps the per-job stored localization bytes in staging and NM caches. |
| (O, L=64) succeeds and stages 67,108,865 B | Claim refuted: the limit does not govern usage on the real client path. |
| (O, L=64) fails but a staging job dir with files/ remains, or an app appears at RM | Upload or submission happens before/despite the check — claim refuted for usage. |
| (A, L=64) fails | Boundary is inclusive or extra bytes counted (e.g. another resource such as log4j counted) — trace incomplete; cap still holds. |
| (O, L=0) fails | Some other limit set in the client config — invalid run, fix config. |
| (O, L=0) succeeds but staged bytes much lower than Σ | Resources were not copied (already on default FS) — workload invalid; use `file://` paths. |
| Z's NM unpacked size ≤ L | Archive is counted unpacked — contradicts the trace's overshoot claim (cap tighter than predicted). |

> **Stage-4 amendment A8 (2026-12-03, audit) — B3g completed, with the verdict for each row.** Rows in order; first that applies.
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | a daemon not up, an accepted arm's job did not succeed (exit ≠ 0 without the limit message), or a staged `job.jar` ≠ J | Invalid (fix, restart the tier) |
> | K1 | the positive control O0 fails, or its staged or NM counted bytes differ from A7 | Invalid (another limit in the client config, or resources not copied) |
> | K2 | an over arm (O64, O64r, O32) exits 0, or leaves a new staging job dir, a new app, or new NM copies of its files | **Refuted — does not cap** |
> | K3 | an over arm's stderr lacks the message with the right "(Max: L MB)" | Not confirmed — undetermined (another check fired) |
> | K4 | over arms rejected cleanly, but an at/under arm (U64, A64, A32) is rejected or its staged/NM counted bytes differ from A7 | Not confirmed — caps |
> | K5 | U64…O0 match A7 and Z64 matches A7 (unpacked `zeros.bin` on the NM > L MiB) | **Confirmed — caps only on some paths (bypass)**: stored per-job resource bytes in staging and NM caches are capped at L MiB; NM disk for an unpacked archive is not (the bypass named in A3.6) |
> | K6 | U64…O0 match A7 but Z64 does not (no unpacked copy, or its size ≤ L MiB, or Z64 fails) | Confirmed — caps (Z informative: the archive overshoot was not shown) |
> | K7 | anything else | Not confirmed — undetermined |

**B3h. Controls.** Positive control (O, L=0): same files move staged and localized bytes beyond 64 MiB when uncapped. Sibling keys (`max-resources`, `max-single-resource-mb`) left at default 0 on every job. Replication 1 so logical = physical. `preserve.failedtasks=true` on every job (equal conditions) so staging is measured after completion. Random file contents so sizes and copies are exact. Fresh output dirs per job. Per-app filecache measurement separates this job's localization from other NM disk use.

**B4. Risks and cleanup.** Disk: ≤ ~1 GB total (200 MiB zeros + unpacked copy, ~0.3 GB of random files plus their staged and localized copies), all under `/mydata/<run>/`; nothing on shared storage. Ports: 9000, 9870, 9866/9864, 8088, 8030-8033, 8040/8042 — check they are free (`ss -ltn`) before start. Memory: daemons 1 GB heap each, containers ≤ 4 GB NM total. Cleanup: `stop-yarn.sh; stop-dfs.sh`; `jps` must show no NameNode/DataNode/ResourceManager/NodeManager/MRAppMaster/YarnChild; kill any leftover with `kill <pid>`; `rm -rf /mydata/<run>/{nn,dn,nm-local,nm-logs,tmp,res,logs,unit-data}`. Unit tier: MiniDFSCluster shuts down in `@AfterClass`; check `jps` for stray surefire JVMs.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java (70-81, 125-230, 282-300, 415-440, 485-640, 793)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (1245-1276, 328-330)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (762-764, 1371-1373, 2171-2199)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobSubmitter.java (91-98, 185-200, 255-266)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/Job.java (105-107)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/JobConf.java (618-628)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploader.java (130-161, 455-480)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploaderWithSharedCache.java (80-130)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/pom.xml (47-60)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/v2/TestMRJobs.java (235-290, method names only)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/mapreduce/v2/app/MRAppMaster.java (584-620)
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml (1396-1397)
- https://issues.apache.org/jira/browse/MAPREDUCE-6690 (cited, not fetched)

## D. Stage-4 feedback

**2026-12-03 — stage 4, run 1 on `pc75` (Jingsong's share), results: `~/writeup-hadoop/out/o49/results.md`.** Audit: Ready after
amendments A1–A8 (above, dated 2026-12-03, made before any reading; frozen sha256 `142579d698d89f92c52c819b4370cf9418f3efe2edaeccfd2f5c1324a9927fc2`).
- **Unit tier: Confirmed — caps** (A4 row U5). At L = 16 / 64 / 128 the set of exactly L MiB staged L MiB and the set of L MiB + 1 byte
  was refused with "(Max: L MB)." from `LimitChecker#addFile` with 0 bytes staged; L = 0 staged both over-limit sets in full.
- **Cluster tier: Confirmed — caps only on some paths (bypass)** (A8 row K5). `wordcount` with `-files`: staged counted bytes
  50,613,281 (U64), 67,108,864 (A64), 33,554,432 (A32), 67,108,865 only at L = 0; O64, O64r, O32 exited 255 with the message, no staging
  dir, no app, no NM copy. NM copies equalled the staged resource bytes. Z64: a 203,653 B `-archives` tarball passed L = 64 and the NM
  unpacked 209,715,200 B — the archive-expansion bypass of A3.6.
- **Outcome class: true positive.** No runbook defect. Scope note for stage 3: the cap is per job and per submission (the NM private
  cache keeps each accepted job's copies; NM-wide use is `yarn.nodemanager.localizer.cache.target-size-mb`'s); a refused submission still
  takes an application ID from the RM.
