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

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| Table B2f matches | Claim supported at the mechanism level: the check bounds staged bytes at `L` MiB with a strict `>` boundary. |
| O at L=64 accepted, staged 67,108,865 | Claim wrong: the check does not fire (e.g. limit not read, or check bypassed). |
| A at L=64 rejected | Boundary is `≥`, not `>` — claim's boundary wrong (cap still holds, tighter). |
| O at L=64 rejected but stagedLength > 0 | Copy happens before the check — the cap does not prevent usage; claim wrong. |
| O at L=0 rejected | Another limit is set (check MAX_RESOURCES/MAX_SINGLE_RESOURCE_MB) — invalid run. |
| U rejected | Size accounting larger than expected (e.g. directory sizes counted) — trace mismatch. |

**B2h. Controls.** L=0 run with the same over-limit set (positive control that usage moves with the workload when uncapped); sibling limits held at 0; random content so file sizes are exact; independent Σ computed in the test; fresh submit dir per case so earlier copies are not counted.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed HDFS + YARN from the tag. Build in the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`; unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. JDK 8 (or 11). `export HADOOP_HOME=/mydata/<run>/hadoop HADOOP_CONF_DIR=/mydata/<run>/conf HADOOP_LOG_DIR=/mydata/<run>/logs HADOOP_HEAPSIZE_MAX=1g`. Configuration (all on local disk with ≥ 5 GB free):
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`; `hadoop.tmp.dir=/mydata/<run>/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`; `dfs.namenode.name.dir=/mydata/<run>/nn`; `dfs.datanode.data.dir=/mydata/<run>/dn`.
- `yarn-site.xml`: `yarn.nodemanager.aux-services=mapreduce_shuffle`; `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`; `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`; `yarn.nodemanager.resource.memory-mb=4096`; `yarn.scheduler.minimum-allocation-mb=256`; `yarn.nodemanager.vmem-check-enabled=false`; `yarn.nodemanager.delete.debug-delay-sec=3600` (keeps app-level localized files after the job for measurement; `yarn-default.xml:1396`).
- `mapred-site.xml`: `mapreduce.framework.name=yarn`; `yarn.app.mapreduce.am.resource.mb=1024`; `mapreduce.map.memory.mb=512`; `mapreduce.reduce.memory.mb=512`; `mapreduce.client.submit.file.replication=1`; `yarn.app.mapreduce.am.env`, `mapreduce.map.env`, `mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$HADOOP_HOME` (literal path). Do **not** set the target key here; it is passed per job.
Daemons: NameNode, DataNode, ResourceManager, NodeManager (no history server needed).

**B3b. Knobs.** `-Dmapreduce.job.cache.limit.max-resources-mb=L`, L ∈ {0, 64}, per job on the `yarn jar` command line (no restart; the examples driver uses `ToolRunner`). Also `-Dmapreduce.task.files.preserve.failedtasks=true` on every job so the AM does not delete the staging dir at job end (`MRAppMaster.java:586-595,615-620`), letting the staged bytes be measured after completion.

**B3c. Workload.** `hadoop-mapreduce-examples-3.4.2.jar wordcount` on a tiny input (`/in/small.txt`, a few lines), with `-files` pointing at local random files. Let J = `stat -c %s $HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar` (the job jar, counted by the check). Check J < 15,728,640; if not, shrink fX accordingly. Files (random bytes, `head -c <n> /dev/urandom > <f>` in `/mydata/<run>/res/`): f1,f2,f3 of 16,777,216 B; fA of (15,728,640 + 1,048,576 − J) = 16,777,216 − J B; fO of 16,777,216 − J + 1 B. Totals with the jar: U = 50,331,648 + J; A = 3×16,777,216 + (16,777,216 − J) + J = 67,108,864; O = 67,108,865. Archive overshoot case Z: `head -c 209715200 /dev/zero > zeros.bin; tar czf z.tgz zeros.bin` (200 MiB of zeros; the gzip archive is far below 64 MiB — record its size Zc), submitted with `-archives file:///mydata/<run>/res/z.tgz` at L=64; Σ = Zc + J. Each job runs well under a minute.

Commands (one per case, distinct output dirs):
```
yarn jar $HADOOP_HOME/share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar wordcount \
  -Dmapreduce.job.cache.limit.max-resources-mb=<L> -Dmapreduce.task.files.preserve.failedtasks=true \
  -files file:///mydata/<run>/res/f1,file:///mydata/<run>/res/f2,file:///mydata/<run>/res/f3[,file:///mydata/<run>/res/fA|fO] \
  /in/small.txt /out/<case>-L<L>
```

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

none yet
