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

> **A1 (stage 4, 2026-12-03, before any reading) — B2a on the stage-4 node.** Source copy with
> `copy-source.sh /mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which
> already holds every 3.4.2 module; the test runs with `mvn -B test` inside the hs module of the copy. The surefire argLine is
> passed as `-Dmaven-surefire-plugin.argLine="-Xmx3g -XX:+UseSerialGC"` and checked from inside the test (max heap ≥ 2.5 GB, GC
> beans `Copy` + `MarkSweepCompact`).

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

> **A2 (stage 4, 2026-12-03, before any reading) — B2b–B2e made decidable.**
> - **One JVM per arm.** Each method runs in its own surefire JVM (`mvn -B test -Dtest=TestJobListCacheHeap#<method>`, one
>   invocation per arm, order: Baseline, Cap1000, Cap10000, Cap100000, Uncapped, IntermediateBypass), because before/after
>   readings in one shared JVM carry earlier arms' objects. `testCap*`/`testUncapped`/`testBaseline` keep their B2e names.
> - **Inside each JVM:** warm-up (2,000 `IN_DONE` entries into a throw-away `JobListCache(100, maxAge)`, then dropped, so the
>   classes and the eviction path are loaded); reading **before**; inserts; reading **after** while the test still holds the
>   cache (not the entries). A reading = `jcmd <own pid> GC.class_histogram` (forces a full GC) → instance counts of
>   `HistoryFileManager$HistoryFileInfo`, `org.apache.hadoop.fs.Path`, `java.net.URI`, `JobIndexInfo`, `JobIdPBImpl`,
>   `ConcurrentSkipListMap$Node` and the histogram `Total` bytes; then `System.gc()` ×3 and `MemoryMXBean` used heap.
> - **Heap delta D** (the B2d (3) observable for the verdict) = histogram `Total` bytes after − before in the same JVM (live
>   bytes after a full GC); the `MemoryMXBean` delta is printed as a secondary reading. b = D / `size()`.
> - **Entries** as B2c, except that the cached `JobIndexInfo` is `FileNameIndexUtils.getIndexInfo(<done file name>)`, as the
>   server builds it (`HistoryFileManager.java:859`), so its strings are per entry, not shared literals. Intermediate entries use
>   `.../history/done_intermediate/user01/<name>`.
> - **Bypass arm N = 20,000** (not 50,000), fixed by arithmetic before running: every insert above the cap walks all keys with
>   a `get` each, about 40,000 × 30,000 = 1.2·10⁹ skip-list lookups at 50,000 against 1.5·10⁸ at 20,000.
> - The test also prints the lowest and highest job sequence number left in the cache (oldest-first eviction) and
>   the line `JLC,<arm>,maxSize,N,size,valuesSize,hfi0,hfi1,path0,path1,uri0,uri1,jii0,jii1,jid0,jid1,node0,node1,total0,total1,D,used0,used1,Du,b,minSeq,maxSeq,insertMs,maxMemory,gc`.
> - Wall-clock cap per arm 20 min (`timeout`); the IN_INTERMEDIATE warnings are counted in the surefire output after the
>   arm's `JLC-BEGIN` marker.

> **A9 (stage 4, 2026-12-03 12:59 MST, runbook defect 1 of run 1; claim, bands and rows unchanged) — B2d instrument.** In
> the first unit attempt the N = 0 baseline arm read D = −3,201,552 B (histogram `Total` 5,937,256 B before, 2,735,704 B
> after; row U0, Invalid): objects alive at the first full GC (finalizable objects such as the first attach's process
> streams and jar inflaters) were freed only by a later GC. Fix: every histogram reading is preceded by `System.gc()` +
> `System.runFinalization()` ×3, one histogram is taken right after JVM start (attach) and one discarded histogram
> ("settle") just before the "before" reading; the top 12 histogram rows of each reading are printed (`JLC-HTOP`). The unit
> tier restarts from its beginning with all six arms; the first attempt's logs are kept as `logs/unit-attempt1/`.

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

> **A3 (stage 4, 2026-12-03, before any reading) — B2f as bands.** `≈` replaced by:
> - Capped arms (1000, 10000, 100000; one thread, so the B2 race cannot occur): `size()` = `values().size()` = maxSize exactly;
>   live `HistoryFileInfo` after − before ∈ [maxSize, maxSize + 10]; `Path` after − before ∈ [3·maxSize, 3·maxSize + 30];
>   lowest sequence left = N − maxSize + 1, highest = N.
> - Uncapped: `size()` = 200,000; `HistoryFileInfo` delta ∈ [200,000, 200,010].
> - Heap: D(10000)/D(1000) ∈ [8, 12]; D(100000)/D(10000) ∈ [8, 12]; D(uncapped)/D(100000) ∈ [1.8, 2.2]; b of each of the four
>   arms within ±25 % of their median b. b = 1–4 KB is the filed estimate: a b outside it is recorded in section D as a miss of
>   the A2 sizing, not as a verdict criterion.
> - Baseline (N = 0): |D| ≤ 5 % of D(1000) (instrument offset).
> - Bypass (maxSize 10000, N = 20,000 `IN_INTERMEDIATE`): `size()` = 20,000; `HistoryFileInfo` delta ∈ [20,000, 20,010];
>   10,000 `Waiting to remove IN_INTERMEDIATE` warnings, the last with `Total count is 20000`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Size and live count = `min(N, maxSize)`; heap delta ∝ that count | Claim confirmed: the key bounds the heap held by the job list |
| Size ≤ `maxSize` but live `HistoryFileInfo` count ≈ N | Evicted entries are still referenced elsewhere; heap does not follow the cap. Claim refuted |
| Size > `maxSize` for `IN_DONE` entries (beyond a few for races) | Enforcement broken. Claim refuted |
| Capped heap deltas equal to each other and to the uncapped one | The cap does not govern heap. Claim refuted |
| Uncapped run does not grow beyond the 100000 run | Positive control failed; workload or instrument broken; inconclusive |
| Bypass size = 50000 > 10000 | Confirms the documented overshoot path (expected) |

> **A4 (stage 4, 2026-12-03, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | U0 | an arm missing or its test errored; argLine not applied (A1 check); baseline \|D\| > 5 % of D(1000) | Invalid — fix and re-run the tier |
> | U1 | positive control failed: uncapped `size()` ≠ 200,000 or D(uncapped) ≤ 1.1 × D(100000) | Not confirmed — undetermined |
> | U2 | a capped arm has `size()` > maxSize | Refuted — does not cap (enforcement broken) |
> | U3 | a capped arm's `HistoryFileInfo` delta > 1.1 × maxSize, or D(100000) < 2 × D(1000) | Refuted — does not cap (heap does not follow the cap) |
> | U4 | every A3 capped/uncapped band holds **and** the bypass arm keeps `size()` > 10000 with the warnings | **Confirmed — caps only on some paths (bypass)** |
> | U5 | every A3 capped/uncapped band holds, the bypass arm `size()` ≤ 10000 | Confirmed — caps (B1's bypass sentence refuted; to section D) |
> | U6 | anything else (a band missed without U2/U3) | Not confirmed — undetermined |
>
> `caps only on some paths (bypass)` counts as `caps` for the outcome class (README "Outcome class").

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

> **A5 (stage 4, 2026-12-03, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> the node's built `hadoop-base` (`cp -a .../hadoop-dist/target/hadoop-3.4.2 /mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1/hadoop`), configuration in `/mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1/conf`
> (`cp -r etc/hadoop`), logs/PIDs/data under `/mydata/jingsong-s4/mapreduce.jobhistory.joblist.cache.size-addIfAbsent-maxSize-run1`. SSH to localhost does not work on the nodes: every daemon starts and stops
> with `hdfs --daemon …`, `yarn --daemon …`, `mapred --daemon … historyserver` (also in B3e steps 1 and 7 and B4). `ulimit -n
> 65536` in the starting shell; `hdfs dfsadmin -safemode wait` before writing. Added settings: `yarn.nodemanager.vmem-check-enabled=false`,
> `HADOOP_MAPRED_HOME` in `yarn.app.mapreduce.am.env`/`mapreduce.map.env`/`mapreduce.reduce.env`. `MAPRED_HISTORYSERVER_OPTS="-Xms1g
> -Xmx1g -XX:+UseSerialGC"` and `HDFS_NAMENODE_OPTS=-Xmx1g` go in the run's `mapred-env.sh`/`hadoop-env.sh`.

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

> **A6 (stage 4, 2026-12-03, before any reading) — B3c–B3e made decidable.**
> - **Generator** `GenJh.java` as B3c (8 writer threads; `mode=done` for step 4, `mode=intermediate` for step 6), finish time
>   = now − 60 s, so the date directory is the node's local date. Check after step 4: `hdfs dfs -count` of `done` shows
>   100,000 `.jhist` + 100,000 `_conf.xml` files.
> - **Step 2:** the JobHistory server is started before the pi job; after the job, a REST call (reading 4) triggers the
>   intermediate scan; wait (≤ 180 s) until the pi `.jhist` is under `done`; then stop the server. Step 3's baseline is then
>   taken with all four readings, like every arm (the REST count is 0).
> - **Readings per arm (and baseline):** wait ≤ 300 s for the B3d (1) log line and the web port; then three rounds 60 s apart,
>   each (2) histogram (`jcmd … GC.class_histogram`: counts of `HistoryFileInfo`, `Path`, `URI`, `JobIndexInfo`, `JobIdPBImpl`,
>   `ConcurrentSkipListMap$Node`, and the `Total` bytes), (3) `GC.run` + 5 s + JMX `HeapMemoryUsage.used`, (4) REST count.
> - **Heap delta D** for the verdict = median over the three rounds of the histogram `Total` bytes − the baseline's median
>   (live bytes after a full GC, the same procedure in every arm, so like is compared with like); the JMX delta is secondary
>   (it carries young-generation allocations made in the 5 s). b = D / live `HistoryFileInfo` count.
> - **Step 6 (overshoot), run, at cap 2000, amended:** the JobHistory server runs as the HDFS superuser, so `chmod 555` would not
>   make moves fail. Instead a namespace quota equal to the current name count is set on `done`
>   (`hdfs dfsadmin -setQuota <count> …/done`; quotas apply to the superuser), so `makeDoneSubdir`/rename fail and the
>   entries become `MOVE_FAILED`. 5,000 new jobs (sequence 200,001–205,000, finish now − 60 s, `.jhist` + `_conf.xml`, no
>   summary) are written to `done_intermediate/$USER/`; then reading (4) (scan), wait 60 s, then readings (2) and (4) and
>   the counts of `Error while trying to move a job to done` and `Waiting to remove MOVE_FAILED`/`IN_INTERMEDIATE` lines. Quota
>   cleared and the server stopped afterwards.
> - Every wait has a timeout; the whole tier runs from `cluster-run.sh` with a log.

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

> **A7 (stage 4, 2026-12-03, before any reading) — B3f as bands.**
> - Log occupancy (B3d 1): `100.0%` at 2000 and 20000, `50.0%` at 200000.
> - Live `HistoryFileInfo` (median of three): [2000, 2010], [20000, 20010], [100000, 100010]. REST count exactly 2000 / 20000 /
>   100000.
> - Heap: D(20000)/D(2000) ∈ [7.5, 12.5]; D(200000)/D(20000) ∈ [4, 6]; b of each arm within ±30 % of the median of the three b.
>   b = 1–4 KB is the filed estimate (recorded in section D if missed, not a verdict criterion).
> - Step 6: REST count and live `HistoryFileInfo` after the scan = 5000 (every new entry `MOVE_FAILED` and kept, the 2000
>   `IN_DONE` entries evicted), > 2000; `Error while trying to move a job to done` for the new jobs; at least one
>   `Waiting to remove` warning.
>
> **A8 (stage 4, 2026-12-03, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Observation | Verdict — Effect |
> |---|---|---|
> | K0 | generator count ≠ 100,000 `.jhist`; a server did not log the B3d (1) line or open its port within 300 s; baseline missing | Invalid — fix and re-run the tier |
> | K1 | occupancy < 100 % at cap 2000 | Invalid — file names not parsed; fix the generator |
> | K2 | positive control failed: REST count at 200000 ≠ 100000, or D(200000) ≤ 1.1 × D(20000) | Not confirmed — undetermined |
> | K3 | live `HistoryFileInfo` > 1.1 × cap at cap 2000 or 20000 | Refuted — does not cap |
> | K4 | REST count > cap at 2000 or 20000 (nothing move-pending in steps 3–5) | Refuted — does not cap (enforcement broken) |
> | K5 | every A7 band of steps 3–5 holds and step 6 keeps more than 2000 entries | **Confirmed — caps only on some paths (bypass)** |
> | K6 | every A7 band of steps 3–5 holds; step 6 keeps ≤ 2000 or could not make moves fail | Confirmed — caps (bypass not shown at this tier; to section D) |
> | K7 | anything else | Not confirmed — undetermined |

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

**2026-12-03 — stage 4, run 1 on `pc82` (Jingsong), results `~/writeup-hadoop/out/o56/results.md`.** Unit **Confirmed — caps only
on some paths (bypass)** (U4); cluster **Confirmed — caps only on some paths (bypass)** (K5); outcome class **true positive**. Not
committed by the worker (case file and results outside the repository; repository HEAD at the run `be5528a7e`).

- **Amendments before run 1:** A1–A8 (node paths and `--daemon` starts, one JVM per unit arm, histogram live bytes as the heap
  instrument, bands, complete conclusions tables, step 6 with a namespace quota). **Runbook defect 1 (A9):** the unit N = 0 arm read
  D = −3.2 MB (finalizable objects alive at the first full GC); fixed by settling finalizers before every histogram; the unit tier
  restarted; bands unchanged.
- **Readings:** unit D = 4.92 / 47.76 / 476.16 / 948.79 MB for maxSize 1000 / 10000 / 100000 / uncapped at N = 200,000 (sizes and
  live `HistoryFileInfo` exactly the cap; oldest ids evicted); cluster D = 9.87 / 95.09 / 473.24 MB at cap 2000 / 20000 / 200000 over
  100,000 jobs (live entries 2000 / 20000 / 100000, occupancy 100 / 100 / 50 %). Bypass shown at both tiers: 20,000
  `IN_INTERMEDIATE` entries in a 10,000 cache; 5,000 `MOVE_FAILED` entries kept at cap 2000.
- **Per-entry size is 4.7–4.9 KB, not 1–4 KB** (A2, B2f, B3f): about 0.45 KB of fixed objects plus the `char[]` of the three URI
  path strings. At the default 20,000 the cache holds about 95 MB, not 20–80 MB.
- **B3e step 6:** `chmod -R 555` on `done` does not make moves fail when the server runs as the HDFS superuser; a namespace quota
  on `done` does (A6).
- **B2c/B3c generator:** `JobIndexInfo`'s default start time −1 is written as `…-default--1.jhist`, which `getIndexInfo` cannot
  parse (one WARN per entry, 34 MB of log per 100,000 entries); set a start time in synthetic names.
- **B2a/B3a:** do not `-am install` into the shared `~/.m2`; use `--daemon` starts (no SSH to localhost on the nodes).
