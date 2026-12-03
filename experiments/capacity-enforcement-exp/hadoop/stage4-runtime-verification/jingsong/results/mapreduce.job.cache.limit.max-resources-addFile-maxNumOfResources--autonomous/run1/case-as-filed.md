# mapreduce.job.cache.limit.max-resources — verification solution  <!-- file: cases/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`JobResourceUploader.java:599`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L599-L600): `if (maxNumOfResources > 0 && totalNumberOfResources > maxNumOfResources)` in `LimitChecker.addFile` (the method that directly encloses it; it is also the main enforcement point) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `negative`. The check caps the **number** of files a MapReduce job submits for localization, not their bytes; a job under the count limit can still upload and localize arbitrarily many bytes, so neither HDFS staging usage nor NodeManager local-dir usage follows this key. |
| Ground | The limit-side operand counts objects (one per leaf file, `totalNumberOfResources++` at `JobResourceUploader.java:588`) and the file size never enters this comparison. The bytes are capped only by the sibling keys `mapreduce.job.cache.limit.max-resources-mb` and `mapreduce.job.cache.limit.max-single-resource-mb` (checks at `:594` and `:605`), which are separate and default to 0 (off). The disk used by N resources ranges from about 0 to N × (any file size), so the count does not bound a memory- or disk-significant quantity. |

## A. Constraint trace

**A1. The constraint.** `mapreduce.job.cache.limit.max-resources`. It is a configuration key, declared as
`MRJobConfig.MAX_RESOURCES` at
[`MRJobConfig.java:1254`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java#L1254),
with the Java default `MAX_RESOURCES_DEFAULT = 0` at `MRJobConfig.java:1255`. Its `mapred-default.xml` entry is at
`hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml:2171-2179`
with value `0`. The two defaults agree, and 0 means "limit ignored" (`mapred-default.xml:2176-2177`, javadoc `MRJobConfig.java:1248-1253`).
- Unit: a count of resources (files). It is an `int`, read with `conf.getInt` (`JobResourceUploader.java:561-563`).
- How to set it: in the job configuration on the **submitting client**. That can be `mapred-site.xml` on the client host, `-Dmapreduce.job.cache.limit.max-resources=N` on a ToolRunner command line, or `Configuration.setInt` in the driver.
- Reader: only the submitting client process reads it (`JobSubmitter` → `JobResourceUploader`). No daemon reads it, so no restart or refresh is needed and each submission takes the value in force at that moment.
- Sibling keys read by the same `LimitChecker`: `mapreduce.job.cache.limit.max-resources-mb` (`MRJobConfig.java:1263-1264`) and `mapreduce.job.cache.limit.max-single-resource-mb` (`MRJobConfig.java:1272-1274`). Both default to 0. They are separate constraints, not part of this one.

**A2. What it caps.** It caps the count of leaf files, `totalNumberOfResources`, that one MapReduce job declares for localization. That count covers distributed-cache files and archives, `-files`, `-libjars`, `-archives`, and the job jar. Each file counts once whatever its size, and an archive counts once however many entries it unpacks to. The quantity compared is `totalNumberOfResources` (usage side) against `maxNumOfResources` (limit side). No byte quantity is involved. The resources whose number it limits do consume disk in two places:
- the HDFS staging directory `${yarn.app.mapreduce.am.staging-dir}/<user>/.staging/<jobId>/{files,libjars,archives}`, where the uploader copies them;
- the NodeManager `yarn.nodemanager.local-dirs`, under `usercache/<user>/filecache` and `appcache/<app>/filecache`, where the NM localizes them for each container.

The constraint bounds neither of those byte totals.

**A3. Mechanism.**
1. `JobSubmitter.submitJobInternal` calls `copyAndConfigureFiles(job, submitJobDir)` (`JobSubmitter.java:195`). That calls `JobResourceUploader.uploadResources` (`JobSubmitter.java:98`), which calls `uploadResourcesInternal` (`JobResourceUploader.java:132-139`).
2. `uploadResourcesInternal` creates the staging directory (`:173`), collects `tmpfiles`/`tmpjars`/`tmparchives`, the shared-cache lists and the job jar (`:182-193`), and calls `checkLocalizationLimits` (`:198`) **before** any upload (`uploadFiles`/`uploadLibJars`/`uploadArchives` at `:205-210`).
3. `checkLocalizationLimits` (`:493-532`) builds a `LimitChecker` (`:497`). Its constructor reads the key (`:561-563`). If all three limits are ≤ 0, `hasLimits()` (`:583-585`) is false and the method returns at once (`:498-501`); with defaults nothing is checked. Otherwise it calls `explorePath` on every path in `mapreduce.job.cache.files`, `mapreduce.job.cache.archives`, files, libjars, archives and the job jar (`:509-531`).
4. `explorePath` (`:618-638`) gets the `FileStatus`. It recurses into directories (`:629-634`), so each leaf file counts, and calls `limitChecker.addFile(path, status.getLen())` for each file (`:636`).
5. `addFile` (`:587-610`) increments `totalNumberOfResources` (`:588`) and adds the length to `totalSizeBytes` (`:589`). It first runs the total-MB check (`:594`), then **the target check**
   [`JobResourceUploader.java:599-600`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java#L599-L600):
   `if (maxNumOfResources > 0 && totalNumberOfResources > maxNumOfResources)`.
   It then runs the single-resource-MB check (`:605`).
6. Outcomes:
   - **True:** `throw new IOException(MAX_RESOURCE_ERR_MSG + " (Max: N).")` (`:601-602`). The exception propagates out of `submitJobInternal`. In its `finally`, `status == null`, so the staging directory is deleted (`JobSubmitter.java:259-264`). Nothing has been uploaded yet and the job never reaches YARN. HDFS keeps an empty directory only briefly, and the NM localizes nothing.
   - **False:** the job is submitted. Every resource is then copied to staging (`copyRemoteFiles`, `:665ff`, unless it is already on the submit FS) and later localized by the NM, at whatever total size.
7. Bypasses and overshoot:
   - A single archive counts as 1 but can unpack to many files and bytes.
   - The job's own submission files (`job.xml`, `job.split`, `job.splitmetainfo`, tokens) are not counted.
   - Resources a task fetches itself are not counted.
   - Directories are counted per leaf file. "Assumes no symlinks" (`:614-617`).
   - The check is client-side only, so a custom client that skips `JobSubmitter` (or another YARN application type) is not subject to it.
   - Between files, a count of K allows K × (unbounded size) bytes.

**A4. Other consumers.** The same disk is also used by:
- On the NodeManager local-dirs: other applications' localized resources; MapReduce intermediate output (spills, map outputs) in `appcache`; container logs if the log-dirs share the volume.
- In HDFS staging: the job's split files, `job.xml` and the history files.

The NM localizer cache is trimmed only by `yarn.nodemanager.localizer.cache.target-size-mb` (default 10240) every `yarn.nodemanager.localizer.cache.cleanup.interval-ms` (600000) (`yarn-default.xml:1456-1470`), and that trim covers PUBLIC/PRIVATE resources only. The size-side job limits are `mapreduce.job.cache.limit.max-resources-mb` and `max-single-resource-mb`.

**A5. Evidence beyond the source.**
- Existing unit tests `TestJobResourceUploader#testAtResourceLimit`/`#testOverResourceLimit` (`TestJobResourceUploader.java:109-133`) exercise only the count with a mocked `FileStatus`. `testNoLimitsWithResources` (`:96-107`) uses 10 MB resources with no limit. None relates the count to bytes.
- `mapred-default.xml:2171-2199` (descriptions of the three keys).
- The JIRA that introduced the limits (MAPREDUCE-6690, "Limit the number of resources a single map reduce job can submit for localization"), cited from memory and not fetched. The design does not depend on it.

## B. Verification solution

**B1. Claim under test.** With `mapreduce.job.cache.limit.max-resources` = K fixed and the job's resource count ≤ K, the bytes a job writes to HDFS staging and localizes onto NodeManager local-dirs grow in proportion to the per-file size and are not bounded by any function of K. The key only decides accept or reject by count. The claim is refuted if staging or localized bytes stay bounded (or the job is rejected) as file size grows while the count stays ≤ K.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.3+.
- Copy the source tree to local disk, for example `rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/`, and work only in that copy.
- Build: `cd /mydata/<run>/src && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core -am install -DskipTests`.
- New test file (in the copy only): `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestMaxResourcesBytes.java`, in package `org.apache.hadoop.mapreduce`. That package lets the test use the package-private constructor `JobResourceUploader(FileSystem, boolean)` (`JobResourceUploader.java:70`) and `checkLocalizationLimits` (`:493`).
- Test classpath: `MiniDFSCluster` is available through the test-scope `hadoop-hdfs` test-jar (`hadoop-mapreduce-client-core/pom.xml:55-60`). The existing `TestJobResourceUploaderWithSharedCache.java:83-91,205-213,285-299` uses the same pattern; copy its setup.
- JVM: the default surefire options. Set `-Dtest.build.data=/mydata/<run>/testdata` so the MiniDFSCluster data lands on local disk.

**B2b. Knobs.**
- `mapreduce.job.cache.limit.max-resources` K ∈ {0, 4, 8}. 0 is the default/off case. 4 equals the resource count of the workload (3 files + 1 job jar). 8 has slack.
- File size S ∈ {1, 16, 128} MB per `-files` entry. This is the free variable the claim says K does not bound.
- Positive control knob: `mapreduce.job.cache.limit.max-resources-mb` = 100 (K = 0).
- Count control: K = 3 (one below the count).

All are set with `jobConf.setInt`/`setLong` before `uploadResources`.

**B2c. Workload.**
- Create 3 local files `f1..f3` of S MB each (real bytes, written with a `FileOutputStream` loop, not sparse) and a small job jar of a few KB (`makeJar` as in the shared-cache test).
- Set `jobConf.set("tmpfiles", "file://.../f1,file://.../f2,file://.../f3")`, `jobConf.setJar(jar)`, and `fs.defaultFS` = the MiniDFSCluster URI. Use `new Job(jobConf)` with `setJobID(new JobID("o50", n))`.
- Call `new JobResourceUploader(dfsFs, false).uploadResources(job, new Path("/staging/o50-n"))`.
- Resource count = 4.
  - K = 4: `4 > 4` is false, so the job is accepted at every S.
  - K = 3: `4 > 3` is true, so it is rejected.
- Bytes uploaded = 3S + jar: about 3 MB, 48 MB and 384 MB.
- With `max-resources-mb` = 100: 3 × 128 MB = 384 MB > 100 MB, so it is rejected; 3 × 16 = 48 MB < 100 MB, so it is accepted.

**B2d. Observables and instruments.**
- Outcome: exception or no exception, and the exception message (`MAX_RESOURCE_ERR_MSG` vs `MAX_TOTAL_RESOURCE_MB_ERR_MSG`).
- Bytes in HDFS staging after the call: `dfsFs.getContentSummary(stagingDir).getLength()`. This is logical bytes; the MiniDFS replication is 1.
- The count operand `totalNumberOfResources` lives in a private object created inside the call, so it is not directly observable. Infer it from the setup (4), and confirm it via the K = 3 rejection versus the K = 4 acceptance.
- Print one line per case: `K, S, MBcap, outcome, stagingBytes`.

**B2e. Procedure.**
1. Write `TestMaxResourcesBytes` with a `@BeforeClass` MiniDFSCluster (1 DN) and a parameterised helper `run(K, S, mbCap)`. The helper creates the files under `target/o50-tmp`, runs `uploadResources` in a try/catch, records the outcome and `getContentSummary` of the staging dir (0 if absent), deletes the staging dir and the local files, and logs the line.
2. Cases, in this order:
   - (K=0, S=1/16/128): baseline.
   - (K=4, S=1/16/128): the claim.
   - (K=8, S=128).
   - (K=3, S=1): count control.
   - (K=0, mbCap=100, S=16 and S=128): positive control.
3. Run `mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core test -Dtest=TestMaxResourcesBytes -Dtest.build.data=/mydata/<run>/testdata`.
4. Collect the lines from `target/surefire-reports/*TestMaxResourcesBytes-output.txt`.

**B2f. Predictions.**

| K | S (MB) | MB cap | outcome | staging bytes |
|---|---|---|---|---|
| 0 | 1 / 16 / 128 | 0 | accepted | ≈ 3S MB + jar (≈ 3 / 48 / 384 MB) |
| 4 | 1 / 16 / 128 | 0 | accepted | same as K=0 at each S, ≈ 3S MB + jar |
| 8 | 128 | 0 | accepted | ≈ 384 MB + jar |
| 3 | 1 | 0 | rejected, `maximum number of submitted resources (Max: 3)` | 0 (dir deleted or empty) |
| 0 | 16 | 100 | accepted | ≈ 48 MB |
| 0 | 128 | 100 | rejected, `maximum size of submitted resources (Max: 100MB)` | 0 |

- At fixed K = 4, staging bytes scale about 128× from S = 1 to S = 128.
- Bytes at K = 4 equal bytes at K = 0 within the jar size.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| K=4 accepted at every S, staging bytes ≈ 3S (scaling with S); MB-cap case rejected at S=128 | Usage flat with respect to K while the positive control binds: **claim confirmed** (negative estimate holds). |
| K=4 rejected or staging bytes bounded at large S (for example a fixed ceiling independent of S) | Usage follows the count key: **claim refuted**. |
| Staging bytes differ between K=0 and K=4 at the same S by more than the jar size | The key affects bytes: claim refuted, or a confound to investigate. |
| K=3 not rejected | The limit was never reached or the key is not read (wrong conf object): **not confirmed**; fix the setup. |
| MB-cap control not rejected at S=128 | The positive control did not move: **not confirmed**. |
| Staging bytes 0 for accepted cases | Files not copied (the submit FS equals the source FS, `copyRemoteFiles` returns early at `:675-677`): setup error, not confirmed. |

**B2h. Controls.**
- K=0 vs K=4 at the same S isolates the key.
- K=3 shows the key is live in this setup (the limit is reachable).
- The MB-cap rejection shows a byte-bounding mechanism on the same workload and path does bind.
- Source files are on `file://` and staging is on `hdfs://`, so the upload really copies (`FileUtil.compareFs` differs).
- Real (non-sparse) files make content-summary bytes equal the logical size.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB RAM and ≥ 10 GB free on local `/mydata`, running pseudo-distributed HDFS (NameNode and 1 DataNode) and YARN (ResourceManager and 1 NodeManager). No JobHistory server is needed.
- Build from the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop` (`$HH`).
- `HADOOP_HEAPSIZE_MAX=1g` in `etc/hadoop/hadoop-env.sh`, and `HADOOP_LOG_DIR=/mydata/<run>/logs`.

Configuration:
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=/mydata/<run>/tmp`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=/mydata/<run>/nn`, `dfs.datanode.data.dir=/mydata/<run>/dn`.
- `yarn-site.xml`:
  - `yarn.nodemanager.aux-services=mapreduce_shuffle`
  - `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`, `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`
  - `yarn.nodemanager.resource.memory-mb=4096`
  - `yarn.nodemanager.delete.debug-delay-sec=600`, so the appcache stays inspectable after the job
  - `yarn.nodemanager.localizer.cache.cleanup.interval-ms=3600000`, so no cache trim during the run
- `mapred-site.xml`: `mapreduce.framework.name=yarn`, `yarn.app.mapreduce.am.env`/`mapreduce.map.env`/`mapreduce.reduce.env` = `HADOOP_MAPRED_HOME=$HH`.

**B3b. Knobs.**
- Client-side only, given with `-D` on the job command line; no restart is needed.
- `mapreduce.job.cache.limit.max-resources` K ∈ {0, 4, 3}.
- Per-file size S ∈ {1, 64, 512} MB for 3 `-files` entries.
- Positive control: `-Dmapreduce.job.cache.limit.max-resources-mb=200` with K=0.

**B3c. Workload.**
- Sleep job from the jobclient tests jar, which goes through ToolRunner (`SleepJob.java:35,44`) so `-files` and `-D` are parsed:
  `$HH/bin/yarn jar $HH/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep -Dmapreduce.job.cache.limit.max-resources=K -files /mydata/<run>/in/f1,/mydata/<run>/in/f2,/mydata/<run>/in/f3 -m 1 -r 0 -mt 90000`.
- Resource count = 3 files + 1 job jar = 4, so K=4 is at the limit and passes; K=3 is over and rejected.
- Files are made with `head -c ${S}M /dev/urandom > fN`.
- Bytes: 3 × 512 MB = 1.5 GB staged in HDFS and localized once onto the NM (< 10 GB free).
- Each run takes about 2 minutes.

**B3d. Observables and instruments.**
- Client exit code and stderr (`grep "maximum number of submitted resources"`).
- HDFS staging bytes while the map sleeps: `hdfs dfs -du -s /tmp/hadoop-yarn/staging/$USER/.staging/<jobId>`. Sample every 10 s with a loop until the job ends; take the maximum.
- NM localized bytes: `du -sb /mydata/<run>/nm-local/usercache/$USER/filecache /mydata/<run>/nm-local/usercache/$USER/appcache`, sampled every 10 s; take the maximum minus the pre-run baseline.
- Also `df -B1 /mydata` before and during.
- The count operand itself is not observable at this tier; only accept or reject is.

**B3e. Procedure.**
1. `hdfs namenode -format`, `start-dfs.sh`, `start-yarn.sh`. Check with `jps` that NameNode, DataNode, ResourceManager and NodeManager are up. Run `hdfs dfs -mkdir -p /user/$USER`.
2. Create f1..f3 at S = 1 MB.
3. For K in 0, 4, 3, for this S:
   - record the baseline `du` values;
   - start the sampler in the background;
   - submit the job;
   - record the exit code, the maximum staging bytes and the maximum localized-bytes delta;
   - stop the sampler;
   - `rm -rf /mydata/<run>/nm-local/usercache/$USER/filecache/*` between runs (no containers running) so each run re-localizes.
4. Repeat step 3 for S = 64 and S = 512 (K = 3 only needs S = 1).
5. Positive control: K=0 with `-Dmapreduce.job.cache.limit.max-resources-mb=200` at S = 64 (192 MB, accepted) and at S = 512 (1.5 GB, rejected).
6. Run `stop-yarn.sh` and `stop-dfs.sh`. Check that `jps` shows only `Jps`.

**B3f. Predictions.**

| K | S (MB) | MB cap | job | max staging bytes | localized-bytes delta |
|---|---|---|---|---|---|
| 0 | 1 / 64 / 512 | 0 | succeeds | ≈ 3S MB + jar + job.xml/splits | ≈ 3S MB + jar |
| 4 | 1 / 64 / 512 | 0 | succeeds | same as K=0 per S (≈ 3 / 192 / 1536 MB) | same as K=0 per S |
| 3 | 1 | 0 | fails at submit (`(Max: 3)`), no application id | 0 | 0 |
| 0 | 64 | 200 | succeeds | ≈ 192 MB | ≈ 192 MB |
| 0 | 512 | 200 | fails at submit (`maximum size ... (Max: 200MB)`) | 0 | 0 |

At K=4 the bytes grow about 512× from S=1 to S=512; K puts no ceiling on them.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| K=4 succeeds at all S with staging and localized bytes ≈ 3S; MB-cap control rejects at S=512 | Usage flat with respect to K while the byte cap binds: **claim confirmed**. |
| K=4 fails at large S, or bytes plateau independently of S | Usage follows the count key: **claim refuted**. |
| K=4 bytes differ from K=0 bytes at the same S beyond noise (~job.xml size) | The key affects usage: refuted or confounded; investigate. |
| K=3 succeeds | The key was not applied (no ToolRunner, `-D` misplaced) or the limit was not reached: **not confirmed**. |
| MB-cap control does not reject at S=512 | Positive control did not move: **not confirmed**. |
| Localized delta ≈ 0 for successful runs | Resources were served from an existing cache or the wrong dir was sampled: setup error, not confirmed. |

**B3h. Controls.**
- K=0 vs K=4 at the same S isolates the key.
- K=3 proves the limit is reachable and the key is read.
- The MB-cap run is the positive control: the same workload on the same path is stopped where a byte cap binds.
- Clearing `filecache` between runs and the long cleanup interval prevent cross-run caching and trim effects.
- Shared cache is off by default, so all resources go through staging.

**B4. Risks and cleanup.**
- Disk: at most about 1.5 GB in HDFS plus 1.5 GB localized plus 1.5 GB of input files, all under `/mydata/<run>`, never shared storage.
- Ports: the default 9000/9870/9864/8088/8042. Check they are free first (`ss -ltn`).
- Memory: daemons at 1 GB heap each, plus 2 containers at ≤ 1.5 GB.
- Cleanup:
  - `stop-yarn.sh; stop-dfs.sh`, then `jps` (only `Jps` left), and kill any leftover `MRAppMaster`/`YarnChild`;
  - `rm -rf /mydata/<run>/{in,nm-local,nm-logs,dn,nn,tmp,logs}`.
- Unit tier: the MiniDFSCluster shuts down in `@AfterClass`. Remove `target/o50-tmp` and `/mydata/<run>/testdata`, and leave the shared source tree untouched.

## C. Sources read

- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobResourceUploader.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/MRJobConfig.java (1244-1276)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/JobSubmitter.java (91-98, 145, 150-264)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml (1371-1380, 2171-2190)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploader.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/test/java/org/apache/hadoop/mapreduce/TestJobResourceUploaderWithSharedCache.java
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/pom.xml (40-75)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/mapreduce/SleepJob.java (35, 44)
- hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/test/java/org/apache/hadoop/test/MapredTestDriver.java (92-94)
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml (1456-1470)

## D. Stage-4 feedback

none yet
