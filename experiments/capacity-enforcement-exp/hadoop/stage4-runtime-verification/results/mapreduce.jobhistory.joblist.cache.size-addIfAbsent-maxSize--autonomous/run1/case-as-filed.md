# mapreduce.jobhistory.joblist.cache.size — verification solution  <!-- file: cases/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HistoryFileManager.java:221`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/HistoryFileManager.java#L221) — `if (cache.size() > maxSize)` in `HistoryFileManager.JobListCache.addIfAbsent` (this is also the main enforcement point) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive` — the key bounds the number of `HistoryFileInfo` entries that the JobHistory server keeps in heap in its job-list cache. Each entry holds about 1–4 KB of heap, so the retained heap of this structure follows `min(#jobs, maxSize)`. Exception: entries whose move to `done` is still pending are never evicted, so the cache can grow past the cap. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.** `mapreduce.jobhistory.joblist.cache.size`, a configuration key. It is declared as
[`JHAdminConfig.MR_HISTORY_JOBLIST_CACHE_SIZE` / `DEFAULT_MR_HISTORY_JOBLIST_CACHE_SIZE = 20000`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/JHAdminConfig.java#L106-L108)
(`MR_HISTORY_PREFIX` = `mapreduce.jobhistory.`). Its `mapred-default.xml` entry is at
`hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml:1940-1944`: value `20000`, "Size of the job list cache".
- **Unit:** number of jobs (cache entries). It is not a byte count.
- **Default:** 20000. The Java constant and the XML value agree.
- **How to set it:** in `mapred-site.xml` on the JobHistory server host, or with `-D` in the server's configuration.
- **Who reads it:** only the JobHistory server (`mapred --daemon start historyserver`), once, at `HistoryFileManager.serviceInit` → `createJobListCache()` (`HistoryFileManager.java:609`, `:746-749`). It becomes `JobListCache.maxSize`.
- **Restart:** a change needs a JobHistory server restart. No `mapred hsadmin -refresh*` command touches it. `refreshJobRetentionSettings` (`JobHistory.java:294-299`) only changes `HistoryFileManager.maxHistoryAge`, not the `maxAge` copied into `JobListCache` (`HistoryFileManager.java:208-212`).
- **Related input:** `mapreduce.jobhistory.max-age-ms` (`JHAdminConfig.java:126-129`, default 604800000) is passed in as `maxAge`. It only decides when move-failed entries may be dropped during eviction.

**A2. What it caps.** It caps JobHistory server heap: the `ConcurrentSkipListMap<JobId, HistoryFileInfo>` inside `JobIdHistoryFileInfoMap` (`HistoryFileManager.java:156-201`). The check compares `cache.size()`, the recorded entry count kept in an `AtomicInteger` (`:159`, `:187-189`), against `maxSize`.

Each entry consists of:
- a `HistoryFileInfo` (`:358-372`) holding three `Path` objects (history, conf and summary file; each is a full URI with strings of roughly 150–250 chars);
- a `JobIndexInfo` (`JobIndexInfo.java:29-38`: user, queue, job name, status strings, `JobId`, longs);
- the skip-list node and key.

Estimated heap per entry: 1–4 KB. At the default 20000 that is about 20–80 MB. At 200000 it is about 0.2–0.8 MB × 1000, a large share of a 1 GB JobHistory server heap. Disk is not involved: eviction only drops the in-memory entry.

**A3. Mechanism.**
1. Entries are added only through `JobListCache.addIfAbsent` (`HistoryFileManager.java:214-288`), which is called from:
   - startup `initExisting` → `addDirectoryToJobListCache` (`:784-818`, `:851-872`). Directories are walked newest first while `!jobListCache.isFull()` (`:796-797`, `isFull` is `size >= maxSize` at `:303-305`), and each directory is added whole (up to 1000 files per serial directory).
   - the periodic and on-demand intermediate scan, `scanIntermediateDirectory(Path)` (`:950-1007`). It runs every `mapreduce.jobhistory.move.interval-ms` (`JobHistory.java:92-94`, `:135`) and on `getAllFileInfo` / `getFileInfo` (`:1068-1082`).
2. After `putIfAbsent` (`:220`), the check [`if (cache.size() > maxSize)`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/HistoryFileManager.java#L221) runs.
   - **False:** nothing happens; the entry stays.
   - **True:** the method iterates keys in ascending `JobId` order, so the oldest cluster timestamp and sequence go first (`:227`), while `cache.size() > maxSize` (`:237`). For each key:
     - entries not move-pending (`IN_DONE`) are removed from the map (`:264-265`) and become garbage unless something else references them;
     - `MOVE_FAILED` entries whose finish time is at or before `now - maxAge` are removed and their files deleted (`:242-251`);
     - every other move-pending entry is skipped and only counted for a warning: `IN_INTERMEDIATE`, and `MOVE_FAILED` entries younger than `maxAge` (`:252-262`, `:269-282`).
3. **Overshoot and bypass paths:**
   - (a) If more than `maxSize` entries are move-pending, the loop runs out of keys and the cache stays above `maxSize`. Nothing else bounds it. Many jobs finishing faster than the moves complete (a slow or failing `done` filesystem) can grow it without limit.
   - (b) Races: `size()` is not updated atomically (`:150-155`, `:221-226`). Several threads may each overshoot by a few entries, or evict too much. The effect is small.
   - (c) `getAllFileInfo` returns `new ArrayList(cache.values())` (`:295-297`), and `CachedHistoryStorage.getAllPartialJobs` builds one `PartialJob` per entry (`CachedHistoryStorage.java:212-227`). These are transient per-request copies, also proportional to the cap.
   - (d) Entries for jobs outside the cache are found on demand through `scanOldDirsForJob` (`:1047-1060`) and are **not** inserted. Lookups therefore do not grow the cache.

**A4. Other consumers.** Other things use JobHistory server heap outside this cap:
- the loaded-job cache, `mapreduce.jobhistory.loadedjobs.cache.size` / `loadedtasks.cache.size` (`CachedHistoryStorage`; full parsed jobs, usually much larger per entry);
- `SerialNumberIndex` (`mapreduce.jobhistory.datestring.cache.size`);
- `userDirModificationTimeMap` and `existingDoneSubdirs` (`HistoryFileManager.java:550-558`);
- per-request `PartialJob` maps and web/REST responses (A3 c);
- delegation-token state store, RPC/HTTP buffers, JVM baseline.

On disk, the history files in HDFS `done` and intermediate dirs are controlled by `max-age-ms` and the cleaner, not by this key.

**A5. Evidence beyond the source.**
- `TestJobListCache.java` (hs module test): `testEviction` checks that with `maxSize=2` the oldest of three mocked entries is evicted. It checks count only, not heap.
- MAPREDUCE-6436 is referenced in the code (`:229-230`) for logging the many move-pending entries that are skipped.
- Hadoop 3.4.2 `mapred-default.xml` docs: https://hadoop.apache.org/docs/r3.4.2/hadoop-mapreduce-client/hadoop-mapreduce-client-core/mapred-default.xml

## B. Verification solution

**B1. Claim under test.**
- The number of job entries held by the JobHistory server's job-list cache, and the heap they retain, equals `min(N, mapreduce.jobhistory.joblist.cache.size)` × (per-entry bytes) once eviction runs, where N is the number of finished jobs whose history is in `done`. When the cap binds, retained heap stays flat as N grows.
- Move-pending (intermediate) entries are exempt and can exceed the cap.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven 3.3+. Copy the tree to local disk: `rsync -a ~/hadoop-3.4.2/ /mydata/<run>/hadoop-src/`.
- Build:
  - `cd /mydata/<run>/hadoop-src && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs -am install -DskipTests -Dmaven.javadoc.skip=true`
- New test file:
  - `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/test/java/org/apache/hadoop/mapreduce/v2/hs/TestJobListCacheHeap.java`, in package `org.apache.hadoop.mapreduce.v2.hs`, so the package-private `JobListCache` and the protected `createHistoryFileInfo` are reachable.
- JVM options:
  - `-Dmaven-surefire-plugin.argLine="-Xmx3g -XX:+UseSerialGC -XX:+HeapDumpOnOutOfMemoryError"` (the property is used at `hadoop-project/pom.xml:187`, `:2469`).
  - SerialGC makes the "live after full GC" readings deterministic.

**B2b. Knobs.**
- `maxSize` (the value the key feeds) ∈ {1000, 10000, 100000}, passed straight to `new HistoryFileManager.JobListCache(maxSize, 604800000L)`. These values span two decades and stay below N, so the cap binds in each.
- Uncapped control: `maxSize = Integer.MAX_VALUE`.
- Bypass run: `maxSize = 10000`.

**B2c. Workload.**
- Insert N = 200,000 distinct entries with `isInDone = true`, built by `hfm.createHistoryFileInfo(...)` on an un-initialised `HistoryFileManager hfm = new HistoryFileManager()`. The constructor only stores fields (`HistoryFileManager.java:366-372`, `:772-777`).
- Entry contents:
  - `JobIndexInfo(submit=now-60000, finish=now, user="user01", jobName=<50-char name>, jobId=MRBuilderUtils.newJobId(1764720000000L, 1, i+1), numMaps=10, numReduces=1, status="SUCCEEDED")`, with queue `"default"`;
  - history path `hdfs://localhost:9000/tmp/hadoop-yarn/staging/history/done/2026/12/03/<serial>/` + `FileNameIndexUtils.getDoneFileName(info)`;
  - conf and summary paths built as in `addDirectoryToJobListCache` (`:861-869`).
- Do not keep any reference to inserted objects in the test.
- Arithmetic: 200,000 ≥ 2 × the largest capped value, so eviction runs on each of the last 100,000+ inserts.
- Bypass run: insert 50,000 entries with `isInDone = false` (`IN_INTERMEDIATE`) into a `maxSize=10000` cache.
- Baseline run: N = 0.

**B2d. Observables and instruments.**
- (1) `cache.size()` and `cache.values().size()` after the inserts.
- (2) Live instance count and bytes of `org.apache.hadoop.mapreduce.v2.hs.HistoryFileManager$HistoryFileInfo` and `org.apache.hadoop.fs.Path`. Take them from `jcmd <own pid> GC.class_histogram`, run through `ProcessBuilder`, which forces a full GC first. The pid is `ManagementFactory.getRuntimeMXBean().getName().split("@")[0]`.
- (3) Used heap after `System.gc()` ×3 via `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`, minus the N=0 baseline. Divide by the retained count to get the per-entry bytes b.
- Print everything as one line per run: `maxSize N size hfiCount pathCount heapDelta`.
- Not observable: exact retained size per entry (shared interned strings). Use the delta.

**B2e. Procedure.**
1. Write `TestJobListCacheHeap` with these methods; each creates its own cache and clears it at the end (`cache = null; System.gc()`):
   - `testBaseline` (N=0)
   - `testCap1000`, `testCap10000`, `testCap100000`
   - `testUncapped`
   - `testIntermediateBypass`
2. `cd /mydata/<run>/hadoop-src && mvn -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs test -Dtest=TestJobListCacheHeap -Dmaven-surefire-plugin.argLine="-Xmx3g -XX:+UseSerialGC"`
3. Collect the printed lines from `target/surefire-reports/*TestJobListCacheHeap-output.txt`.
4. Run the existing `-Dtest=TestJobListCache` as a sanity check.

**B2f. Predictions.**

| Run | `size()` | `HistoryFileInfo` live count | Heap delta |
|---|---|---|---|
| `maxSize=1000` | 1000 | ≈1000 | ≈1000·b |
| `maxSize=10000` | 10000 | ≈10000 | ≈10000·b |
| `maxSize=100000` | 100000 | ≈100000 | ≈100000·b |
| Uncapped | 200000 | ≈200000 | ≈200000·b (about 200–800 MB) |
| Bypass (`maxSize=10000`, 50,000 intermediate) | 50000 | ≈50000 | — |

- b is expected to be 1–4 KB and roughly constant across runs. Heap delta should scale about 10× between consecutive capped values.
- In the uncapped run the heap delta should be about 2× the `100000` run.
- In the bypass run the cap does not bind, and every entry triggers a full scan. Expect a `Waiting to remove IN_INTERMEDIATE state histories ... Total count is ...` warning per insert above 10000, so the run is slow (O(N²) in the worst case). Keep N at 50,000, or use 20,000 if it is too slow.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Size and live count = `min(N, maxSize)`; heap delta ∝ that count | Claim confirmed: the key bounds the heap held by the job list |
| Size ≤ `maxSize` but live `HistoryFileInfo` count ≈ N | Evicted entries are still referenced elsewhere; heap does not follow the cap. Claim refuted |
| Size > `maxSize` for `IN_DONE` entries (beyond a few for races) | Enforcement broken. Claim refuted |
| Capped heap deltas equal to each other and to the uncapped one | The cap does not govern heap. Claim refuted |
| Uncapped run does not grow beyond the 100000 run | Positive control failed; workload or instrument broken; inconclusive |
| Bypass size = 50000 > 10000 | Confirms the documented overshoot path (expected) |

**B2h. Controls.**
- The N=0 baseline removes test-JVM overhead.
- The uncapped run shows that the same workload moves heap when no cap binds.
- Not retaining references in the test rules out the test itself keeping entries alive.
- Counting through the class histogram rather than total heap separates this structure from other allocations.
- SerialGC plus a forced full GC removes floating garbage.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, pseudo-distributed: NameNode, DataNode, ResourceManager, NodeManager, and the JobHistory server.
- Distribution: `cd /mydata/<run>/hadoop-src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. Set `HADOOP_CONF_DIR=/mydata/<run>/conf` and `HADOOP_LOG_DIR=/mydata/<run>/logs`.
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`
  - `hadoop.tmp.dir=/mydata/<run>/tmp`
- `hdfs-site.xml`:
  - `dfs.replication=1`
  - `dfs.namenode.name.dir=/mydata/<run>/nn`
  - `dfs.datanode.data.dir=/mydata/<run>/dn`
- `yarn-site.xml`:
  - `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`
  - `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`
  - `yarn.nodemanager.resource.memory-mb=4096`
  - `yarn.nodemanager.aux-services=mapreduce_shuffle`
- `mapred-site.xml`:
  - `mapreduce.framework.name=yarn`
  - `mapreduce.jobhistory.cleaner.enable=false` (keeps the synthetic files from being cleaned)
  - `mapreduce.jobhistory.max-age-ms=604800000`
  - `mapreduce.jobhistory.joblist.cache.size=<knob>`
  - done and intermediate dirs left at their defaults (`/tmp/hadoop-yarn/staging/history/done` and `done_intermediate`)
- JobHistory server heap: `export MAPRED_HISTORYSERVER_OPTS="-Xms1g -Xmx1g -XX:+UseSerialGC"` in `mapred-env.sh`. A fixed heap makes used-heap readings comparable. The variable is read by `bin/mapred`; also see `conf/mapred-env.sh:34-41`.
- NameNode: `HDFS_NAMENODE_OPTS=-Xmx1g`.

**B3b. Knobs.** `mapreduce.jobhistory.joblist.cache.size` ∈ {2000, 20000 (default), 200000}, set in `mapred-site.xml`. Each change needs a JobHistory server restart (`mapred --daemon stop historyserver; mapred --daemon start historyserver`). The value 200000 is above N, so that run is the not-binding control.

**B3c. Workload.**
- (1) Run one real `yarn jar share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar pi 2 10` to create the history dirs with their real permissions and to prove the normal path works.
- (2) Write N = 100,000 synthetic finished-job history entries into `done` through the HDFS client. Startup loading parses only file names (`initExisting` → `scanDirectoryForHistoryFiles` + `FileNameIndexUtils.getIndexInfo`, `HistoryFileManager.java:851-871`); file contents are not read until a job is opened.
  - Use a small Java generator, `GenJh.java`, compiled against `$(hadoop classpath)` and run with `java -cp $(hadoop classpath):. GenJh 100000`.
  - For i in 1..100000 it builds a `JobIndexInfo`: `jobId = job_1764720000000_<i>`, submit = now−120 s, finish = now−60 s (within `max-age-ms`), user `$USER`, name `synthetic-<i>` padded to 50 chars, queue `default`, status `SUCCEEDED`, maps 10, reduces 1.
  - Path: `/tmp/hadoop-yarn/staging/history/done/` + `JobHistoryUtils.historyLogSubdirectory(jobId, JobHistoryUtils.timestampDirectoryComponent(finish), "%09d")` + `FileNameIndexUtils.getDoneFileName(info)`. Create a zero-byte file there with `fs.create(p).close()`, plus the matching `job_..._<i>_conf.xml` (zero bytes).
  - This gives 100 serial dirs × 1000 jobs, and 200,000 files in HDFS (about 60 MB of NameNode heap).
- Arithmetic:
  - With cap 2000 or 20000, loading stops when the cache is full. The last directory added may push it over, and eviction trims it back to the cap, so `size = cap`.
  - With cap 200000, all 100,000 entries load.
- Duration: about 5–15 min to generate, then about 1 min per JobHistory server start.

**B3d. Observables and instruments.**
- (1) The JobHistory server log line `Existing job initialization finished. X% of cache is occupied.` (`HistoryFileManager.java:815-817`). X × cap / 100 = entry count.
- (2) `jcmd <JHS pid> GC.class_histogram | grep -E 'HistoryFileManager\$HistoryFileInfo|org.apache.hadoop.fs.Path$|JobIndexInfo'`: live instance counts and bytes, after a forced full GC. Find the pid with `jps | grep JobHistoryServer`.
- (3) `jcmd <pid> GC.run; sleep 5; curl -s 'http://localhost:19888/jmx?qry=java.lang:type=Memory'`: `HeapMemoryUsage.used`.
- (4) `curl -s 'http://localhost:19888/ws/v1/history/mapreduce/jobs' | python3 -c 'import json,sys;print(len(json.load(sys.stdin)["jobs"]["job"]))'`: job count visible through the cache, which should equal the cache size.
- Take each reading 3 times, 1 min apart, after startup.
- Not observable directly: per-entry retained size. Derive b = (used − used_baseline) / count.
- Baseline: JobHistory server started on the same configuration with an empty `done` dir, before generation.

**B3e. Procedure.**
1. Build and unpack. Format the NameNode with `hdfs namenode -format`. Run `start-dfs.sh`, then `start-yarn.sh`.
2. Run the pi job (B3c 1), then `mapred --daemon start historyserver` with cap 20000. Confirm the pi job is listed. Then stop the JobHistory server.
3. Empty-done baseline: move the real job's done dir aside (`hdfs dfs -mv /tmp/hadoop-yarn/staging/history/done /tmp/jh-done-real`). Start the JobHistory server and take readings (2)–(3). Stop it.
4. Generate the 100,000 synthetic entries (B3c 2).
5. For each cap in 2000, 20000, 200000:
   - set it in `mapred-site.xml`;
   - start the JobHistory server and wait for the log line (1);
   - take readings (1)–(4);
   - stop the JobHistory server and check with `jps` that it is gone.
6. Optional overshoot check, cap 2000:
   - stop the NodeManager (`yarn --daemon stop nodemanager`), so no new jobs run;
   - with the JobHistory server running, copy 5000 synthetic `.jhist`/`_conf.xml` pairs, with new job ids, into `/tmp/hadoop-yarn/staging/history/done_intermediate/$USER/`, with `mapreduce.jobhistory.done-dir` made read-only first (`hdfs dfs -chmod -R 555 /tmp/hadoop-yarn/staging/history/done`) so moves fail;
   - hit reading (4) to trigger a scan;
   - expect a `MOVE_FAILED` count above 2000 to stay cached, plus the `Waiting to remove MOVE_FAILED ...` warning.
   - Zero-byte intermediate files: `moveToDone` reads the summary file. If that throws, the state becomes `MOVE_FAILED`, which is still a move-pending bypass; treat either outcome as the bypass.
7. Stop everything: `mapred --daemon stop historyserver; stop-yarn.sh; stop-dfs.sh; jps`.

**B3f. Predictions.**

| Cap | Log occupancy | Live `HistoryFileInfo` | REST job count | Heap after GC |
|---|---|---|---|---|
| 2000 | 100% | ≈2000 | 2000 | baseline + ≈2000·b |
| 20000 | 100% | ≈20000 | 20000 | baseline + ≈20000·b (≈20–80 MB) |
| 200000 | 50% | ≈100000 | 100000 | baseline + ≈100000·b (≈100–400 MB) |

- b is 1–4 KB and roughly the same in all three runs.
- Ratio between the 20000 and 2000 runs is about 10; between the 200000 and 20000 runs about 5.
- Overshoot run: cached count > 2000.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Live entries and heap delta track `min(N, cap)` across the three caps | Claim confirmed |
| Live `HistoryFileInfo` ≈ 100000 at cap 2000 or 20000 | Cap does not govern heap. Claim refuted |
| REST count > cap with nothing move-pending | Enforcement broken. Claim refuted |
| Heap delta at 200000 not larger than at 20000 | Positive control failed, or the generator wrote fewer files: check `hdfs dfs -count /tmp/hadoop-yarn/staging/history/done`. Not confirmed |
| Occupancy < 100% at cap 2000 | Files not parsed: name format wrong; fix the generator |
| Overshoot run count > cap | Bypass confirmed as traced in A3 (3a) |

**B3h. Controls.**
- The empty-done baseline removes JobHistory server base heap.
- The cap-200000 run (not binding) is the positive control that the same files move heap.
- The fixed `-Xms`/`-Xmx` heap with SerialGC and forced GC before each reading removes noise.
- `cleaner.enable=false` and recent finish times rule out deletion as the cause of the smaller count.
- The loaded-job cache stays empty because no job is opened in the UI. If it is opened, readings include `CompletedJob` objects; avoid this.

**B4. Risks and cleanup.**
- **Unit tier:** up to 3 GB test heap, so check free memory. The build stays in `/mydata/<run>/hadoop-src`; never build in the shared tree.
- **Cluster tier:** all data under `/mydata/<run>` (a few GB with the build).
  - 200,000 HDFS files: keep the NameNode at `-Xmx1g`.
  - Ports in use: 9000, 9870, 9864/9866/9867, 8088, 8030-8033, 8042, 10020, 19888, 10033. Check they are free first (`ss -ltn`).
- **Cleanup:** `mapred --daemon stop historyserver; stop-yarn.sh; stop-dfs.sh`. Check that `jps` shows no NameNode, DataNode, ResourceManager, NodeManager, JobHistoryServer or surefire JVM. Then `rm -rf /mydata/<run>/{tmp,nn,dn,nm-local,nm-logs}`.

## C. Sources read

hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/HistoryFileManager.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/JobHistory.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/CachedHistoryStorage.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/webapp/HsWebServices.java (grep)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/test/java/org/apache/hadoop/mapreduce/v2/hs/TestJobListCache.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/JHAdminConfig.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/JobIndexInfo.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/FileNameIndexUtils.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-common/src/main/java/org/apache/hadoop/mapreduce/v2/jobhistory/JobHistoryUtils.java
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/resources/mapred-default.xml
hadoop-mapreduce-project/conf/mapred-env.sh
hadoop-mapreduce-project/bin/mapred (grep)
hadoop-project/pom.xml (grep)

## D. Stage-4 feedback

none yet
