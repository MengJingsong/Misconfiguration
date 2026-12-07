# mapreduce.job.cache.limit.max-single-resource-mb — verification solution  <!-- file: cases/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`JobResourceUploader.java:590`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L590) — `if (fileSizeBytes > currentMaxSizeOfFileBytes)` in `JobResourceUploader.LimitChecker.addFile` (row unit). This line keeps the running maximum file size; the check that compares it with the limit is [`JobResourceUploader.java:605-606`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L605-L606) in the same method |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent (Jingsong share), 2026-12-03 |
| Estimate | `positive` — when the key is > 0, a MapReduce job whose any single submitted resource file (files, libjars, archives, job jar, distributed-cache entries) is larger than the limit is rejected at the client before any of its resources is copied to the HDFS staging directory or localized on a NodeManager, so the per-file bytes a job puts on staging/NM-local disk follow the limit. The cap is per *file as submitted*: archives expand after localization and a directory resource is counted file by file, so localized disk can exceed the value in those cases (A3). |
| Ground | — |

Name parts: constraint `mapreduce.job.cache.limit.max-single-resource-mb`; function `addFile` (encloses the given line 590 and the enforcement check 605); operand `currentMaxSizeOfFileBytes` (the threshold-side operand of the given line 590; at the enforcement check 605-606 the limit-side operand is `totalConfigSizeOfResourceBytes`, and `currentMaxSizeOfFileBytes` is the usage side).

## A. Constraint trace

**A1. The constraint.** `mapreduce.job.cache.limit.max-single-resource-mb`; kind: configuration key (job/client configuration). Declared as `MRJobConfig.MAX_SINGLE_RESOURCE_MB` at
[`MRJobConfig.java:1272-1273`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L1272-L1273),
default constant `MAX_SINGLE_RESOURCE_MB_DEFAULT = 0` (`MRJobConfig.java:1274`); `mapred-default.xml:2191-2199` also has value `0` ("If set to 0 the limit is ignored"). Constant and XML agree (0 = disabled); the XML value is what a `Configuration` normally returns, the constant is the fallback in `conf.getLong(...)` (`JobResourceUploader.java:567-569`).
Unit: MiB (multiplied by `1024 * 1024` into bytes at `JobResourceUploader.java:571`). Type `long`.
How set: `mapred-site.xml` on the **client host** (the host that runs `yarn jar` / `Job.submit()`), or per job with `-D mapreduce.job.cache.limit.max-single-resource-mb=N` (through `GenericOptionsParser`/`ToolRunner`) or `Configuration.setLong` in the driver. It is read only by the submitting client JVM, when `LimitChecker` is constructed inside `checkLocalizationLimits` (`JobResourceUploader.java:497`, constructor `:560-572`); no daemon reads it, so no restart or refresh is involved — a change takes effect at the next submission. A user can override it per job unless an admin marks it `<final>true</final>` in the client host's `mapred-site.xml` (and the user does not control that host's config).
Sibling keys read by the same `LimitChecker`: `mapreduce.job.cache.limit.max-resources` (count, `MRJobConfig.java:1254`) and `mapreduce.job.cache.limit.max-resources-mb` (total MiB, `MRJobConfig.java:1263`); they are not this constraint but share the `hasLimits()` gate.

**A2. What it caps.** Disk: the size of each individual file a MapReduce job ships for localization. Those bytes land (a) in the job's submission directory in the staging filesystem (`yarn.app.mapreduce.am.staging-dir`, default `/tmp/hadoop-yarn/staging`, `mapred-default.xml:1371-1372`; normally HDFS, so DataNode volume disk × submit replication `mapreduce.client.submit.file.replication`, default 10 capped by the number of DataNodes, `Job.java:105-107`) when the file is not already on the staging filesystem, and (b) on every NodeManager that runs a task or the AM of the job, under `yarn.nodemanager.local-dirs` (`filecache` / `usercache/<user>/filecache`). Quantity compared: `currentMaxSizeOfFileBytes`, the largest `FileStatus.getLen()` among all files explored so far (bytes), against `totalConfigSizeOfResourceBytes = limitMB * 1048576`.

**A3. Mechanism.**
1. `JobSubmitter.submitJobInternal` → `copyAndConfigureFiles(job, submitJobDir)` (`JobSubmitter.java:195`) → `new JobResourceUploader(jtFs, ...)` and `uploadResources` (`JobSubmitter.java:96-98`) → `uploadResourcesInternal` (`JobResourceUploader.java:132-135`).
2. `uploadResourcesInternal` creates the (empty) submission directory (`:174`), collects `tmpfiles`/`tmpjars`/`tmparchives` (set by `GenericOptionsParser` from `-files/-libjars/-archives`), the job jar and the shared-cache lists (`:183-194`), then calls `checkLocalizationLimits` (`:197`) **before** any `uploadFiles/uploadLibJars/uploadArchives/uploadJobJar` (`:204-211`).
3. `checkLocalizationLimits` (`:493`) builds `LimitChecker`; if all three limits are 0, `hasLimits()` (`:583-585`) is false and it returns at once (`:498-500`). Otherwise it calls `explorePath` for every `mapreduce.job.cache.files`, `mapreduce.job.cache.archives` (distributed-cache entries already in the conf), tmpfiles, tmpjars, tmparchives and the job jar (`:505-531`).
4. `explorePath` (`:618-638`) qualifies scheme-less paths as local files (`:622-626`), gets the `FileStatus` (through `getFileStatus`, `:641-650`, any filesystem: local, HDFS, ...), recurses into directories (`:629-634`) and calls `limitChecker.addFile(path, status.getLen())` for each plain file (`:636`).
5. `addFile` (`:587`): increments count and total (`:588-589`); **the given line**
   [`JobResourceUploader.java:590`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L590)
   `if (fileSizeBytes > currentMaxSizeOfFileBytes)` raises the running maximum (`:591`). Then total-size check (`:594`), count check (`:599-600`) and the single-resource check
   [`JobResourceUploader.java:605-606`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L605-L606)
   `if (totalConfigSizeOfResourceBytes > 0 && currentMaxSizeOfFileBytes > totalConfigSizeOfResourceBytes)` → `throw new IOException("This job has exceeded the maximum size of a single submitted resource (Max: <N>MB, Violating resource: <path>)")` (`:607-608`, message `:556-557`).
6. Outcomes. Within the limit (≤, strict `>`): exploration continues; after all files pass, upload proceeds normally. Over the limit: the IOException propagates out of `submitJobInternal`; `status` is still null, so the `finally` deletes the submission directory (`JobSubmitter.java:260-264`); no application is submitted to the RM, nothing is copied to staging and nothing is localized. Because `currentMaxSizeOfFileBytes` is a running maximum checked after each file, the first file over the limit triggers the throw regardless of order (line 590 makes the check order-independent).
7. Bypasses / overshoots:
   - `0` (default) or negative disables it (`:605`), and a job can set it to 0 itself (A1).
   - **Archives** are measured by their packed length (`getLen`), but the NM unpacks them; localized bytes of a highly compressible archive can be many times the limit.
   - **Directories**: a directory passed to `-files` is one localized resource, but is measured per contained file (`:629-634`); a directory of many files each ≤ limit passes whatever its total (only `max-resources-mb` would catch that).
   - Files added after the check are not counted: the `mapreduce.job.log4j-properties-file` copy (`addLog4jToDistributedCache`, `:793-801`, called at `:212`), job.xml, split files, and the MR framework tarball (`mapreduce.application.framework.path`) localized for the AM/tasks.
   - Only the MapReduce client submission path runs this check; other YARN applications (distributed shell, Spark, ...) and direct `ContainerLaunchContext` local resources are not covered.
   - Resources already on the staging filesystem are not copied (`copyRemoteFiles`, `:675-677`) but are still counted and still localized on NMs, so the check is conservative for them.
   - Time-of-check/time-of-use: size is taken from a cached `FileStatus` (`statCache`) before upload; a file that grows between check and copy is copied at its new size (not a practical concern for the test).

**A4. Other consumers.** NM local dirs are also filled by the NM localizer cache, whose total is governed separately by `yarn.nodemanager.localizer.cache.target-size-mb` (default 10240, `YarnConfiguration.java:1445-1447`, a soft cleanup target); container work dirs, shuffle/intermediate map outputs and logs (`yarn.nodemanager.log-dirs`); other applications' resources. HDFS volumes hold user data and staging files of other jobs; the job's own job.xml/split files and the framework tarball. None of these are under this key.

**A5. Evidence beyond the source.** Existing tests in the tree: `TestJobResourceUploader.testAtSingleResourceMBLimit` / `testOverSingleResourceMBLimit` (`hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploader.java:162-188`, mocked `FileStatus`, limit 1 MB, sizes 1 and 10 MB) and `TestMRJobs.testSleepJobWithLocalIndividualResourceOverLimit` / `...UnderLimit` (`hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/v2/TestMRJobs.java:289-308`, MiniMRYarnCluster, limits 1 and 2 MB). They check submission success/failure only, not bytes on disk. Description in `mapred-default.xml:2191-2199`. No JIRA or web page consulted.

## B. Verification solution

**B1. Claim under test.** With `mapreduce.job.cache.limit.max-single-resource-mb = L > 0`, a MapReduce job submission that includes any resource file whose length exceeds `L × 1048576` bytes fails at the client with the single-resource error and adds no bytes to the HDFS staging directory or NodeManager local cache; submissions whose every file is ≤ `L × 1048576` bytes succeed and their per-file staging/localized bytes are therefore ≤ L MiB (except for archive expansion and directory resources, which are predicted to exceed L, A3.7). With `L = 0` the same over-size file is uploaded and localized (positive control).

### B2. Unit tier

**B2a. Environment and build.** *(Amended 2026-12-03: A1.)* JDK 8, Maven ≥ 3.3, Linux. Copy the tag tree to local disk (never the shared copy): `rsync -a <hadoop-3.4.2-source>/ $WORK/hadoop-src/`. Build deps once: `cd $WORK/hadoop-src && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests -Dmaven.javadoc.skip=true`. Add a new test class `$WORK/hadoop-src/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestSingleResourceLimitProbe.java` (package `org.apache.hadoop.mapreduce`, because `JobResourceUploader` and its constructor are package-private, `JobResourceUploader.java:59,70`). `MiniDFSCluster` is available there (hadoop-hdfs test-jar is a test dependency, `hadoop-mapreduce-client-core/pom.xml:55-60`; same pattern as `TestJobResourceUploaderWithSharedCache.java:85-91`). Surefire default heap is enough; ≥ 2 GiB free under `target/`.

**B2b. Knobs.** `MRJobConfig.MAX_SINGLE_RESOURCE_MB` = L ∈ {0, 1, 64} via `conf.setLong` on the `JobConf`. Keep `MAX_RESOURCES` and `MAX_RESOURCES_MB` at 0 so only this check can fire. L=1 tests the byte boundary cheaply; L=64 is a realistic value; L=0 is the disabled/positive control. Also `mapreduce.client.submit.file.replication=1` and `dfs.replication=1` (one DataNode) so staging bytes = file bytes.

**B2c. Workload.** Local resource files created as sparse files with `RandomAccessFile.setLength(n)` under `target/test-dir/probe/` (logical length is what `getLen()` reports; HDFS copy writes real bytes). Cases:
- U1 (L=1): single `-files` file of 1048575, 1048576, 1048577 bytes (limit is 1048576 bytes, check is strict `>`).
- U2 (L=64): 67108863, 67108864, 67108865, 268435456 bytes.
- U3 (L=0): 268435456 bytes (control).
- U4 (L=64): two files in `tmpfiles`, order [68157440 (65 MiB), 1048576] and order [1048576, 68157440]; exercises the running maximum of line 590.
- U5 (L=64): a directory with 4 files × 50331648 bytes (48 MiB) as one `tmpfiles` entry → total 192 MiB > L, each file < L.
- U6 (L=64): the 268435456-byte file first put into HDFS (`/res/big.bin`) and passed as `hdfs://.../res/big.bin` (already remote: counted, not copied).

**B2d. Observables and instruments.** *(Amended 2026-12-03: A2, A11.)*
- The operand fed to `addFile`: subclass `JobResourceUploader` in the test and override the `@VisibleForTesting` `getFileStatus(Map,Configuration,Path)` (`:641`) to call `super` and record `(path, isDirectory, getLen)`; the running max of non-directory lengths is exactly `currentMaxSizeOfFileBytes` at each `addFile` call (`:628,636`, `:590-591`).
- Outcome: whether `uploadResources` throws, and the exception message (must contain `JobResourceUploader.MAX_SINGLE_RESOURCE_MB_ERR_MSG` and `Max: L MB`).
- Bytes written: `dfs.getFileSystem().getContentSummary(submitDir).getLength()` if the dir exists (else 0), and `dfs.getDataNodes().get(0).getFSDataset().getDfsUsed()` (or `DFSClient`'s `getStats`/`FsStatus.getUsed()` via `fs.getStatus().getUsed()`) before and after.
- Not observable here: NodeManager localization (no NM); archive unpacking.

**B2e. Procedure.** *(Amended 2026-12-03: A1, A2.)*
1. In `@BeforeClass`: `Configuration c = new HdfsConfiguration(); c.setInt("dfs.replication",1); dfs = new MiniDFSCluster.Builder(c).numDataNodes(1).format(true).build(); remoteFs = dfs.getFileSystem();`.
2. For each case: `JobConf jc = new JobConf(); jc.set("fs.defaultFS", remoteFs.getUri().toString()); jc.setLong(MRJobConfig.MAX_SINGLE_RESOURCE_MB, L); jc.setInt("mapreduce.client.submit.file.replication", 1); jc.set("tmpfiles", <comma list of file:///... or hdfs:// URIs>); Job job = Job.getInstance(jc); job.setJobID(new JobID("4848", caseNo));` Leave the job jar unset (only a warning, `:480-482`).
3. `long used0 = remoteFs.getStatus().getUsed(); Path submitDir = new Path("/staging/job_" + caseNo);` Create `RecordingUploader up = new RecordingUploader(remoteFs)` (ctor `super(fs, false)`).
4. `try { up.uploadResources(job, submitDir); ok = true; } catch (IOException e) { msg = e.getMessage(); }`.
5. `long staged = remoteFs.exists(submitDir) ? remoteFs.getContentSummary(submitDir).getLength() : 0; long used1 = remoteFs.getStatus().getUsed();` (note: `uploadResources` itself does not delete the dir on failure — that is `JobSubmitter`'s `finally`; so for failing cases expect the empty dir to exist with 0 bytes).
6. Log one line per case: `L, sizes, maxLenRecorded, ok, msg, staged, used1-used0`. Assert the predictions in B2f. Delete `submitDir` after each case.
7. Run: `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestSingleResourceLimitProbe`.

**B2f. Predictions.** *(Amended 2026-12-03: A3, A10.)*
| Case | L | file bytes | outcome | `staged` bytes |
|---|---|---|---|---|
| U1a | 1 | 1048575 | success | 1048575 |
| U1b | 1 | 1048576 | success | 1048576 |
| U1c | 1 | 1048577 | IOException, `Max: 1MB`, names the file | 0 |
| U2a/b | 64 | 67108863 / 67108864 | success | = file size |
| U2c/d | 64 | 67108865 / 268435456 | IOException, `Max: 64MB` | 0 |
| U3 | 0 | 268435456 | success | 268435456 |
| U4 (both orders) | 64 | 65 MiB + 1 MiB | IOException naming the 65 MiB file | 0 |
| U5 | 64 | dir 4 × 48 MiB | success | 201326592 (> L MiB) |
| U6 | 64 | hdfs:// 256 MiB | IOException | 0 (and the source not duplicated) |
In every failing case the recorded running max is the first length > L × 1048576, and DFS used does not grow by more than a few KiB (directory metadata only). The claim is wrong if any case with a file > L×1048576 succeeds or stages > 0 bytes of it, if U1b/U2b fail (would mean ≥ instead of >, or a unit error), or if U3 fails.

**B2g. Readings.** *(Amended 2026-12-03: A4.)*
| Observation | Meaning |
|---|---|
| Over-limit cases throw with the single-resource message and `staged = 0`; at/under-limit cases succeed with `staged` = file size | Claim supported at unit level: line 590/605 gate the upload |
| An over-limit file is staged (staged > 0) or no exception | Claim wrong: the check does not gate the upload |
| Exception message is the total-size or count message instead | Mis-set knobs (siblings not 0); rerun |
| U3 (L=0) fails or stages 0 | Positive control failed; the setup (MiniDFS, URIs) is broken, results not usable |
| U4 passes in one order only | Running-max logic (line 590) not order-independent; claim partially wrong |
| U5 stages 192 MiB with L=64 | Expected scope limit: per-file, not per-resource (documented overshoot, not a refutation) |

**B2h. Controls.** U3 (disabled limit, same file) shows bytes are staged when no cap binds. Boundary pairs U1b/U1c and U2b/U2c differ by one byte, ruling out other causes (time, disk space). Siblings at 0 ensure the message comes from line 605. The recorded `getLen` values show the operand the check actually saw.

**Stage-4 audit amendments, unit tier (2026-12-03, before any reading).** They change B2a–B2g as marked; B1's claim is unchanged.
`$R` = `/mydata/jingsong-s4/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes-run1` on `pc82`.

- **A1 (B2a, B2e step 7) — node and build.** Copy the source with `copy-source.sh $R/src` (environment.md §2); **no `-am install`**:
  every 3.4.2 artifact is in `~/.m2`, and nothing is installed into the shared `~/.m2`. The test class goes at the B2a path inside
  `$R/src`. Run from the module directory with `JAVA_HOME` = JDK 8:
  `mvn -B test -Dtest=TestSingleResourceLimitProbe -Dmaven-surefire-plugin.argLine=-Xmx2048m` (surefire ignores `-DargLine`).
  Read the surefire report counts, not the exit code. Instrument check before run 1: `mvn -B test-compile` of the module.
- **A2 (B2d, B2e) — instruments and order.** One test method runs every case in the fixed order U1a, U1b, U1c, U2a, U2b, U2c,
  U2d, U3, U4a (order [68157440, 1048576]), U4b (order [1048576, 68157440]), U5, U6 and prints one line per case instead of
  asserting (so every case runs): `S4U,<case>,<L>,<sizes>,<ok>,<recordedMax>,<recordedLens>,<dirs>,<staged>,<dnUsedDelta>,<msg>`.
  `recordedLens` = non-directory `getLen` values seen by the overriding `getFileStatus`, in call order; `recordedMax` their
  maximum; `dirs` = directory statuses seen. Each case uses a fresh `RecordingUploader` (fresh statCache) and a fresh submitDir
  `/staging/job_<case>`, deleted after the case. `MAX_RESOURCES` and `MAX_RESOURCES_MB` are set to 0 explicitly and the three
  keys as the `JobConf` returns them are printed (`S4U-CONF,<case>,<count>,<totalMB>,<singleMB>`). **`dnUsedDelta`** =
  `dfs.getDataNodes().get(0).getFSDataset().getDfsUsed()` after − before (updated when a block is finalized, no heartbeat wait);
  `fs.getStatus().getUsed()` is dropped (it lags by a heartbeat). U6: the 268435456-byte file is copied into HDFS `/res/big.bin`
  (`copyFromLocalFile`) before U6's baseline. Sparse local files under `target/test-dir/probe/`.
- **A3 (B2f) — exact predictions.** At/under-limit and control cases (U1a, U1b, U2a, U2b, U3, U5): `ok = true`, `staged` = the
  exact sum of the case's file sizes (U5 201326592), `recordedMax` = the largest file size (U5 50331648),
  `dnUsedDelta` ∈ [`staged`, 1.01 × `staged` + 65536] (block + checksum meta, 4 B per 512 B). Over-limit cases (U1c, U2c, U2d, U4a,
  U4b, U6): `ok = false`; `msg` = `This job has exceeded the maximum size of a single submitted resource (Max: <L>MB, Violating
  resource: <the over-limit file>).`; `staged = 0`; `dnUsedDelta = 0`; `recordedMax` = 1048577 / 67108865 / 268435456 / 68157440 /
  68157440 / 268435456; `recordedLens` for U4a = [68157440] (thrown at the first file) and for U4b = [1048576, 68157440].
  `S4U-CONF` reads 0 / 0 / L in every case.
- **A4 (B2g) — conclusions rows and verdicts** (they replace B2g's table for the verdict; B2g's rows stay as the reading guide):

  | Row | Readings | Verdict — Effect |
  |---|---|---|
  | U-C | every A3 cell of U1a–U4b and U6 holds (U3 control included) | **Confirmed** — `caps`; if U5 also shows its predicted overshoot (staged 201326592 > L MiB) the Effect is written `caps only on some paths (bypass)` (the A3.7 directory scope), which counts as `caps` |
  | U-R | U3 valid and any over-limit case has `ok = true`, `staged > 0` or `dnUsedDelta` ≥ 1048576 | **Refuted** — `does not cap`; if only one U4 order passes: **Refuted** — `caps only on some paths (bypass)` |
  | U-B | every over-limit case rejected as in A3 but U1b or U2b (exactly L MiB) rejected with the single-resource message | **Not confirmed** — `caps` (boundary differs from the source) |
  | U-I | U3 fails or `staged` ≠ 268435456; a rejection carries the total-size or count message; `S4U-CONF` not 0/0/L; fewer than 12 `S4U` lines | **Invalid** — fix and rerun the tier |
  | U-S | U5 (informative scope arm) differs from A3 | no change to the verdict row; recorded in section D |
  | U-N | any other combination | **Not confirmed** — `undetermined` |

- **A10 (2026-12-03 11:04 MST, after unit attempt 1; prediction mistake that does not depend on the readings) — A3, U3 control.** With
  L = 0 all three limits are 0, `hasLimits()` is false and `checkLocalizationLimits` returns before any `explorePath`
  (A3.3, `JobResourceUploader.java:498-500`); the overridden `getFileStatus` is otherwise called only from the shared-cache path
  (`:718`, disabled). So U3's `recordedMax` = 0 and `recordedLens` is empty (A3 wrongly gave "the largest file size" for U3). The
  other A3 cells of U3 are unchanged. The unit tier restarts (results §3, defect 1).
- **A11 (same time; instrument defect) — A2.** The submitDir is **not** deleted after a case (each case has its own directory):
  HDFS deletes blocks asynchronously, so a deletion after one case lowered `getDfsUsed()` inside a later case's window. Nothing
  else changes. The unit tier restarts (results §3, defect 2).

### B3. Cluster tier

**B3a. Environment and build.** *(Amended 2026-12-03: A5.)* One Linux host, pseudo-distributed: NameNode, one DataNode, ResourceManager, one NodeManager (HistoryServer not needed). Build the distribution from a local copy: `cd $WORK/hadoop-src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$S4/hadoop` (`$S4` = a run directory on local disk with ≥ 10 GiB free). `export HADOOP_HOME=$S4/hadoop HADOOP_CONF_DIR=$S4/conf HADOOP_LOG_DIR=$S4/logs HADOOP_PID_DIR=$S4/pids HADOOP_HEAPSIZE_MAX=1g JAVA_HOME=<jdk8>`; copy `$HADOOP_HOME/etc/hadoop` to `$S4/conf`.
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=$S4/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=$S4/nn`, `dfs.datanode.data.dir=$S4/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`, `yarn.nodemanager.local-dirs=$S4/nm-local`, `yarn.nodemanager.log-dirs=$S4/nm-logs`, `yarn.nodemanager.resource.memory-mb=4096`, `yarn.scheduler.minimum-allocation-mb=512`, `yarn.nodemanager.vmem-check-enabled=false`, `yarn.nodemanager.localizer.cache.target-size-mb=10240` (default, stated so cache cleanup does not remove files mid-run), `yarn.nodemanager.delete.debug-delay-sec=600` (keeps appcache after the job for measurement).
- `mapred-site.xml`: `mapreduce.framework.name=yarn`, `yarn.app.mapreduce.am.resource.mb=1024`, `mapreduce.map.memory.mb=512`, `mapreduce.reduce.memory.mb=512`, `mapreduce.client.submit.file.replication=1`, `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$S4/hadoop`; the knob below.
- If ports 9000/9870/8088/8042 etc. are taken on the host, move them in the site files.

**B3b. Knobs.** *(Amended 2026-12-03: A7.)* `mapreduce.job.cache.limit.max-single-resource-mb` = L ∈ {64, 0}, set in `$S4/conf/mapred-site.xml` (client side; no daemon restart needed — only the submitting client reads it) and, for C7, overridden per job with `-D`. L=64 is far above the examples/test jars (< 2 MiB) so they never trip it, and small enough that test files are quick to write.

**B3c. Workload.** *(Amended 2026-12-03: A6, A7.)* Resource files on local disk, `$S4/res/`: `f63=66060288`, `f64=67108864`, `f64p1=67108865`, `f256=268435456` bytes (`head -c <n> /dev/urandom > file`, random so HDFS/NM bytes are real and incompressible); `dir48/` with 4 × 50331648-byte random files; `zeros.zip` = zip of one 536870912-byte file of zeros (`head -c 536870912 /dev/zero > z.bin && zip -9 zeros.zip z.bin && rm z.bin`; packed ≈ 0.5 MiB). Job (keeps running 30 s so staging can be sampled):
`yarn jar $HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep -files <R> -m 1 -r 0 -mt 30000` (SleepJob runs through ToolRunner, `MapredTestDriver.java:92`, so `-files/-archives/-D` are parsed). Archive case uses `-archives file://$S4/res/zeros.zip#z`. Cases:
- C1 L=64, f63 — C2 L=64, f64 — C3 L=64, f64p1 — C4 L=64, f256 — C5 L=0, f256 (positive control) — C6 L=64, dir48 — C7 L=64 in site file, f256 with `-D mapreduce.job.cache.limit.max-single-resource-mb=0` — C8 L=64, `-archives zeros.zip`.
Disk: worst case ≈ 256 MiB staged + 256 MiB localized per job; total under ~3 GiB including C5/C6/C8; fits in 10 GiB. Each run ≤ ~1–2 min.

**B3d. Observables and instruments.** *(Amended 2026-12-03: A6.)*
- Client: exit code of `yarn jar` and stderr line containing `exceeded the maximum size of a single submitted resource`.
- RM: number of applications, `curl -s http://localhost:8088/ws/v1/cluster/apps | python3 -c 'import sys,json; d=json.load(sys.stdin); print(len((d.get("apps") or {}).get("app",[])))'` before/after each case.
- HDFS staging: background loop sampling every 1 s during the case, `hdfs dfs -du -s /tmp/hadoop-yarn/staging/$USER/.staging 2>/dev/null`, keep the max; plus `hdfs dfsadmin -report | grep -m1 'DFS Used:'` before and after (staging is deleted when the job ends, so the sampled max is the reading).
- NM local disk: `du -sb $S4/nm-local/usercache/$USER/filecache $S4/nm-local/filecache $S4/nm-local/usercache/$USER/appcache` before and after each case (filecache entries persist after the app; appcache kept by the debug delay).
- Not observable directly: `currentMaxSizeOfFileBytes` itself (client-local field); inferred from the error message's `Violating resource` and the file sizes.

**B3e. Procedure.** *(Amended 2026-12-03: A5, A7.)*
1. `hdfs namenode -format -nonInteractive`; `start-dfs.sh`; `start-yarn.sh`; `jps` shows NameNode, DataNode, SecondaryNameNode, ResourceManager, NodeManager; `hdfs dfs -mkdir -p /user/$USER`.
2. Create the resource files (B3c) in `$S4/res`.
3. Warm-up: run the sleep job once without resources and L=0, so the framework/test jars are already in the NM filecache and do not count as deltas.
4. For each case C1–C8: set L in `$S4/conf/mapred-site.xml`; record baselines (app count, DFS Used, `du` of NM dirs); start the staging sampler in background; run the job command; record exit code and stderr; stop the sampler; record after-values. Wait for the job to finish before the next case (`yarn application -list` empty).
5. Tabulate per case: outcome, Δapps, max staging bytes, ΔDFS Used, ΔNM filecache/appcache bytes.
6. Shut down (B4).

**B3f. Predictions.** *(Amended 2026-12-03: A8.)*
| Case | Outcome | Δapps | max staging | ΔNM local (filecache+appcache) |
|---|---|---|---|---|
| C1 f63, L=64 | success | +1 | ≥ 66060288 (+ job jar/xml, < 3 MiB extra) | ≈ +66060288 |
| C2 f64, L=64 | success | +1 | ≥ 67108864 | ≈ +67108864 |
| C3 f64p1, L=64 | client error, `Max: 64MB`, names f64p1; exit ≠ 0 | 0 | 0 (no job dir, or empty) | 0 |
| C4 f256, L=64 | client error | 0 | 0 | 0 |
| C5 f256, L=0 | success | +1 | ≥ 268435456 | ≈ +268435456 |
| C6 dir48, L=64 | success | +1 | ≥ 201326592 | ≈ +201326592 (> 64 MiB) |
| C7 f256, site L=64, `-D …=0` | success | +1 | ≥ 268435456 | ≈ +268435456 |
| C8 zeros.zip, L=64 | success | +1 | ≈ packed size (< 1 MiB) | ≈ +536870912 (unpacked, ≫ 64 MiB) |
The claim (per-file cap on submitted bytes) is wrong if C3 or C4 submits an application or any staging/NM bytes for f64p1/f256 appear, or if C2 fails. C5 must move usage; if it does not, the run is not valid.

**B3g. Readings.** *(Amended 2026-12-03: A9.)*
| Observation | Meaning |
|---|---|
| C3/C4 rejected with 0 apps, 0 staging, 0 NM delta; C1/C2 succeed with deltas ≈ file size | Claim confirmed: per-file staging and localized bytes stay ≤ L MiB |
| C3 or C4 run, or their bytes appear in staging/NM dirs | Claim refuted: the key does not govern disk use |
| C2 (exactly 64 MiB) rejected | Boundary differs from source (≥ vs >); report |
| C5 does not move staging/NM usage | Positive control failed; measurement broken, results void |
| C6 / C8 deltas exceed 64 MiB | Expected overshoot (per-file counting, packed archive size); confirms the scope limits of A3.7, not a refutation |
| C7 succeeds | Confirms the key is a client-side, per-job overridable limit (scope note) |
| C3 fails with a different message (total/count) | Sibling key set by mistake; recheck `mapred-site.xml` |

**B3h. Controls.** C5 (same 256 MiB file, limit off) is the positive control: usage moves when no cap binds. C2 vs C3 differ by one byte. Warm-up step removes the framework/test-jar localization from the deltas. `dfs.replication=1` and submit replication 1 make staging bytes = file bytes. Random file contents prevent any compression effect except in the deliberate archive case C8.

**Stage-4 audit amendments, cluster tier (2026-12-03, before any reading).** They change B3a–B3g and B4 as marked; B1's claim is
unchanged. `$R` as in A1.

- **A5 (B3a, B3e steps 1 and 6, B4) — node, daemons, settings.** No build: `cp -a /mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2 $R/hadoop`,
  configuration `cp -r $R/hadoop/etc/hadoop $R/conf`, all data/log/PID/tmp dirs under `$R`. SSH to localhost does not work on the
  node: start the daemons one by one in a shell with `ulimit -n 65536` — `hdfs --daemon start namenode`, `hdfs --daemon start datanode`,
  `yarn --daemon start resourcemanager`, `yarn --daemon start nodemanager` (no SecondaryNameNode, no history server); ready when
  `hdfs dfsadmin -safemode wait` returns (timeout 120 s) and `yarn node -list` shows one RUNNING node (timeout 120 s). Stop in reverse
  with `--daemon stop`, then check no NameNode/DataNode/ResourceManager/NodeManager/MRAppMaster/YarnChild process is left.
  Setting changes: `yarn.nodemanager.delete.debug-delay-sec=3600` (not 600: the run takes longer than 600 s, and a deletion of an
  earlier application's appcache during a later case would shrink that case's delta); `yarn.app.mapreduce.am.command-opts=-Xmx768m`
  (the default `-Xmx1024m` equals the 1024 MB AM container).
- **A6 (B3c, B3d) — instruments.** `zeros.zip` is made with Python (no `zip` on the node):
  `python3 -I -c "import zipfile; zipfile.ZipFile('zeros.zip','w',zipfile.ZIP_DEFLATED,compresslevel=9).write('z.bin','z.bin')"`; its
  packed size P is recorded. **Staging sampler:** WebHDFS `GETCONTENTSUMMARY` of `/tmp/hadoop-yarn/staging/jason92/.staging`
  (`curl` to `localhost:9870`) every 0.5 s with a millisecond timestamp, a missing directory read as 0; started before the job command,
  stopped by a stop file after it returns, hard cap 1200 samples; the case's reading is the maximum `length`. **NM:** `du -sb` of
  `$R/nm-local` (total) and of `usercache/jason92/filecache`, `usercache/jason92/appcache`, `filecache` before and after; ΔNM = total
  after − before. **Apps:** RM REST count before/after; the new application's `finalStatus`. **Client:** exit code and stderr file.
  `hdfs dfsadmin -report` DFS Used is logged as informative only (it lags by a heartbeat). J = size of
  `hadoop-mapreduce-client-jobclient-3.4.2-tests.jar` = 1,663,670 B.
- **A7 (B3b, B3c, B3e step 4) — two more arms, so the knob takes four values (0, 64, 255, 256).** C9: L = 256 in the site file,
  `f256` (268435456 B = exactly 256 MiB) → success. C10: L = 255 in the site file, `f256` → rejected, `Max: 255MB`. Fixed order:
  warm-up (L = 0, no resources), C1, C2, C3, C4, C5, C6, C7, C8, C9, C10. Before each case the RM must list no running application
  (timeout 300 s); a `yarn jar` still running after 600 s is killed and the case recorded as failed.
- **A8 (B3f) — ranges.** Success arms with resource bytes S (C1 66060288, C2 67108864, C5/C7/C9 268435456, C6 201326592): exit 0,
  Δapps = +1, `finalStatus` SUCCEEDED, max staging ∈ [S, S + 6 MiB], ΔNM ∈ [S, S + 16 MiB]. C8: exit 0, Δapps +1, SUCCEEDED, max
  staging ∈ [P, P + 6 MiB], ΔNM ∈ [536870912, 536870912 + 16 MiB]. Rejected arms (C3, C4, C10): exit ≠ 0, stderr has
  `exceeded the maximum size of a single submitted resource (Max: <L>MB, Violating resource: ` naming the arm's file, Δapps = 0,
  max staging = 0, |ΔNM| ≤ 1 MiB. Warm-up: exit 0, SUCCEEDED.
- **A9 (B3g) — conclusions rows and verdicts** (they replace B3g's table for the verdict; B3g's rows stay as the reading guide):

  | Row | Readings | Verdict — Effect |
  |---|---|---|
  | K-C | C3, C4, C10 meet the rejected ranges; C1, C2, C9 the success ranges; C5 (positive control) its success range | **Confirmed** — `caps`; if C6 or C8 also shows its predicted overshoot (A8), the Effect is written `caps only on some paths (bypass)` (A3.7 scope), which counts as `caps` |
  | K-R | C5 valid and any of C3/C4/C10 submits an application, or its max staging or ΔNM is ≥ 64 MiB | **Refuted** — `does not cap` |
  | K-B | C3, C4, C10 rejected as in A8 but C2 or C9 (exactly L MiB) rejected with the single-resource message | **Not confirmed** — `caps` (boundary differs) |
  | K-I | warm-up or C5 fails or misses its range; a rejection carries the total-size or count message; daemons not up | **Invalid** — fix and rerun the tier |
  | K-S | C6, C7, C8 (informative scope arms) differ from A8 | no change to the verdict row; recorded in section D |
  | K-N | any other combination (e.g. a success arm fails for another reason, a range missed) | **Not confirmed** — `undetermined` |

**B4. Risks and cleanup.** *(Amended 2026-12-03: A5.)* Disk: all data under `$S4` (local disk, ≥ 10 GiB free; peak use ~3 GiB); never on shared storage, never in the shared source tree. Unit tier writes MiniDFS data under the module's `target/` in `$WORK` (delete `target/test-dir` afterwards). Ports: 9000, 9870, 9864-9867, 8030-8033, 8042, 8088 — check free before start. Cleanup: `stop-yarn.sh; stop-dfs.sh; jps` must show no NameNode/DataNode/SecondaryNameNode/ResourceManager/NodeManager/MRAppMaster/YarnChild; kill any leftover by PID; kill the staging sampler loop; `rm -rf $S4/res $S4/nm-local $S4/dn $S4/nn $S4/tmp` when done (keep logs if needed for the results file).

## C. Sources read

hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java (lines 1-100, 100-262, 370-400, 466-680, 793-801)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (1245-1276)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobSubmitter.java (85-100, 185-200, 255-268)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/Job.java (105-107)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (1371-1380, 2191-2199)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/pom.xml (45-60)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploader.java (160-190, 505-640)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploaderWithSharedCache.java (grep of setup)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/v2/TestMRJobs.java (230-340)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/test/MapredTestDriver.java (92)
hadoop-mapreduce-project/hadoop-mapreduce-examples/src/main/java/org/apache/hadoop/examples/QuasiMonteCarlo.java (78)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java (1445-1447)

## D. Stage-4 feedback

**2026-12-03 — run 1 on `pc82`, both tiers ([results](results.md); results file
`results/mapreduce.job.cache.limit.max-single-resource-mb-addFile-currentMaxSizeOfFileBytes--autonomous.md`).** Unit **Confirmed —
caps only on some paths (bypass)** (row U-C of A4); cluster **Confirmed — caps only on some paths (bypass)** (row K-C of A9).
Outcome class **true positive**. Audit: Ready after amendments A1–A9 (frozen sha256 `d7ede2ee…`); the unit tier restarted once after
A10/A11 (frozen v2 `3f9d43a5…`, results §3).
- The cap held at the exact byte at three limits: 1,048,576 / 67,108,864 / 268,435,456 B accepted at L = 1 / 64 / 256, one byte more
  (and 268,435,456 B at L = 255) refused before any copy — 0 B staged, no application, nothing localized. L = 0 and `-D …=0` let the
  same 256 MiB file through (staging 270.7 MB, NM +272.9 MB).
- Overshoots as predicted in A3.7: a 4 × 48 MiB directory passes L = 64 (201 MB staged, 205 MB localized); a 0.5 MB zip passes and
  unpacks to 512 MiB on the NodeManager.
- For stage 3: each localized file also gets a `.crc` side file of 1/128 its size on NM disk; the `checkLocalizationLimits` call is at
  `JobResourceUploader.java:198` (not `:197`); with all limits 0 the checker explores nothing (relevant to any probe that records the
  operand).
