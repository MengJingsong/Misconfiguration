# V4 — CachedHistoryStorage.loadedJobCache: the JobHistory server's loaded-job cache counts jobs (5), not tasks; each cached job is held whole (every task, attempt and counters object), so a few large jobs viewed in turn fill any JHS heap  <!-- file (proposed): hadoop/cases/CachedHistoryStorage.loadedJobCache--count-only-cache-of-whole-parsed-jobs/CachedHistoryStorage.loadedJobCache--count-only-cache-of-whole-parsed-jobs.md; drafted at ~/bl1-verify/V4/case.md -->

| Field | Value |
|---|---|
| Case ID | `V4` (BL1 verification case, DESIGN.md §3.4); design direction label **U** (unprotected accumulation: here an unprotected *configuration*, the task-weighted controls ship off and the only bound is a job count; README "ID prefixes") |
| From | BL1 claim(s) `H023` (hadoop-r3-11, replica 3) and `H037` (hadoop-r1-12, replica 1), each ruled **P** by adjudicators a1 and a2 (`~/bl1-verify/V4/input.md`) |
| Phase-1 case file | none with `mapreduce.jobhistory.loadedjobs.cache.size` as its constraint. The same holder is the open phase-1 lead `hadoop:OC-202` (duplicates OC-204, OC-218), found from [`mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/cases/mapreduce.job.counters.groups.max-checkGroups-groupsMax--autonomous.md) (order 51; stage 4: outcome class `undetermined`, owner call reads it as true positive; that case's constraint is `counters.groups.max`, not this cache) |
| System / pinned source | Hadoop 3.4.2 (root `pom.xml` version 3.4.2), read at `/mydata/baselines/src/hadoop` (unmodified); built distribution `/mydata/jingsong-s4/hadoop-base` on the nodes; OpenJDK 8 |
| Stage 1 (design) | BL1-verification stage-1 agent, 2026-12-17 (source reading and read-only JIRA REST queries only; no node touched, nothing run) |
| Stage 2 (verify) | pending (a fresh session) |
| Verdict | `pending` |
| Client type | careless — ordinary users run large MapReduce jobs (no task-count limit at defaults) and anyone opens their job pages; the trigger request is one ordinary job-page GET. The T arms substitute scaled copies of a real job's history (written into the job user's own intermediate-done directory, as the AM does) for hours of real jobs; arms F and A-REAL check that substitution. If stage 2's verdict rests on the scaled copies alone, stage 2 records `malicious` (planted history files, any user name), dated (owner rule 2026-12-08) |

**Domain:** JobHistory server (JHS) Java heap (one budget; no direct memory, no container). **Regime:** default (shipped
`*-default.xml`, `mapred-env.sh` as shipped, `simple` auth; bring-up settings only). **Main budgets:** 2 GiB (standing-rule
ideal) for V1–V5 and the controls, then 4 and 8 GiB and the JVM default heap (≈ 30.0 GiB on a 125 GiB node); 512 MiB for the
real-job arm. **Isolated variable:** k, the number of distinct large jobs whose full view is requested, at a fixed job size N
(tasks per job), with N fixed per heap from the calibration.

## Summary

- **Conclusion (stage 2):** pending.
- **Hypothesis under test.** Every full view of a finished MapReduce job (web job page, REST `GET /ws/v1/history/mapreduce/jobs/{id}`,
  `mapred job -status`) makes the JHS parse the job's whole `.jhist` into a `CompletedJob` that holds one `TaskInfo`, one
  `TaskAttemptInfo` per attempt and up to two `Counters` objects per task, plus `CompletedTask` / `CompletedTaskAttempt`
  wrappers (`CompletedJob.java:370-401`, `:337-361`; `JobHistoryParser.java:245-376`). The parsed job is kept in
  `CachedHistoryStorage.loadedJobCache`, bounded **by job count only**: `maximumSize(loadedjobs.cache.size = 5)`
  (`CachedHistoryStorage.java:80-82`, `:108-113`). The two task-aware controls ship off: `loadedtasks.cache.size` is empty
  (`mapred-default.xml:1955-1975`; `CachedHistoryStorage.java:84-98`) and `loadedjob.tasks.max` = -1
  (`mapred-default.xml:2213-2217`; `HistoryFileManager.java:528-531`); a job's task count is unbounded
  (`mapreduce.job.max.map` = -1). So the cache's byte ceiling is 5 × (largest job), which the jobs' size sets.
- **Predicted endpoint:** with jobs of N tasks such that one job holds J ≈ (OldMax − B)/3.5 of heap, viewing k distinct jobs one
  after another leaves k·J live; the JHS throws `OutOfMemoryError` (Java heap space or GC overhead limit exceeded) at
  **k₁ = 4 (band 3–6)**, at every heap (N scales with the heap), while the count cap (5) never evicts. Most likely the OOM is
  caught in the Jetty thread that is loading (HTTP 500; the JHS stays up with k₁ − 1 jobs pinned and every further large-job
  view fails); if it lands in a thread without a handler, `YarnUncaughtExceptionHandler` halts the JHS
  (`YarnUncaughtExceptionHandler.java:61-69`). Both are OOM endpoints (owner ruling 2026-12-06).
- **Controls and intervention:** CA (the same large jobs, only 2 distinct, viewed repeatedly: no OOM), CB (12 distinct jobs of
  N/10 tasks: the count cap holds, no OOM); I1 `loadedjobs.cache.size` = 1 and I2 the documented fix `loadedtasks.cache.size` = N
  (intervention arms only) remove the OOM with the same 6-job sequence; I3 `loadedjob.tasks.max` (optional) removes it by not
  parsing tasks at all (service cost recorded).
- **Root cause claimed:** unprotected configuration — a count-based retention cap over objects whose size is set by the jobs; the
  task-weighted cap that fixes it (MAPREDUCE-6622) and the per-job task limit (MAPREDUCE-6652) ship disabled. Prior art says
  this is known and documented (§1.4); interpretation: configuration-sizing gap with documented, opt-in mitigations.

## 1. Candidate

### 1.1 The BL1 claims (quoted from `~/bl1-verify/V4/input.md`)

Constraint (summary): `mapreduce.jobhistory.loadedjobs.cache.size` (count of loaded jobs; each holds all its tasks).

**Claim H023** (hadoop-r3-11, replica 3); constraint `mapreduce.jobhistory.loadedjobs.cache.size`; location
`hadoop-mapreduce-project/.../hs/CachedHistoryStorage.java:80`:

> `mapreduce.jobhistory.loadedjobs.cache.size` | `hadoop-mapreduce-project/.../hs/CachedHistoryStorage.java:80` | Fully loaded jobs are cached in the JobHistoryServer. Big jobs × a large cache size means OOM.

- a1 (P): "Cache bound is a job count (default 5, CachedHistoryStorage.java:80-82, :108-112), but each cached job is loaded whole
  with all tasks and counters (CompletedJob.java:370-399, loadAllTasks :337); 5 large jobs exceed the default JHS heap."
- a2 (P): "Count-only cache: CachedHistoryStorage.java:80-82 (default 5 jobs) -> :108-112 maximumSize by count when
  loadedtasks.cache.size is unset -> loadJob :169 -> CompletedJob.java:105,370-381 parses all tasks/attempts of each job; 5 very
  large jobs exceed the JHS heap at defaults."

**Claim H037** (hadoop-r1-12, replica 1); constraint `mapreduce.jobhistory.loadedjobs.cache.size; loadedtasks.cache.size`;
location `hs/CachedHistoryStorage.java:80-90`:

> `mapreduce.jobhistory.loadedjobs.cache.size` / `loadedtasks.cache.size` | `hs/CachedHistoryStorage.java:80-90` | The cache size is a count of jobs (or tasks), not bytes. A few very large jobs can fill the JobHistoryServer's heap.

- a1 (P): "Cache counts jobs (default 5) unless loadedtasks.cache.size is set (CachedHistoryStorage.java:80-112); each job is
  loaded whole with all tasks (CompletedJob.java:370-399), so a few large jobs exceed the JHS heap with defaults."
- a2 (P): "CachedHistoryStorage.java:80-82 (default 5 jobs) -> :108-112 Guava cache bounded by count only when
  loadedtasks.cache.size is unset (default) -> loadJob :169 -> CompletedJob.java:105,370-381 loads every task/attempt; a few very
  large jobs exceed the JHS heap at defaults."

Both claims name the same constraint, holder and mechanism (H037 also names the task-weighted alternative, which ships off);
this one case covers both. The claim text "a large cache size" (H023) is not needed: the design keeps the default 5.

### 1.2 Relation to the verified cases

The verified Hadoop cases (`set` = `R` in `paper/baselines/reference-2026-12-17.csv`: C1, U2, U3, U4, C5, U6, C7, B8, B9, B10,
S1, B30, U31, U11, B13, U12, B33, U34, B32) are NameNode, DataNode, ResourceManager and NodeManager holders. **None is in the
JobHistory server and none involves `CachedHistoryStorage`, `CompletedJob` or a `.jhist` parse: the claimed holder is new.**
The nearest in shape is U11 (RM `RMAppImpl.diagnostics`: a count-only retention cap, 1,000 apps, over objects whose size the
client sets), a different daemon, holder and constraint. Isolation from the verified holders: the victim is the JHS process
alone (its own JVM and heap budget; no RM, NM, NN or DN code shares it); HDFS daemons on the node are bystanders that serve the
history files, are not measured and see only file reads; the requests touch no verified path (no RPC frame trickling, no
non-reading client, no concat/xattr/ACL calls). The intervention acts on the claimed constraint itself
(`mapreduce.jobhistory.loadedjobs.cache.size`, I1) and on its documented alternative (`loadedtasks.cache.size`, I2). The
phase-1 lead `hadoop:OC-202` (open, triage 2026-12-06 rank 4; the owner ruled on 2026-12-06 that the JHS is part of the default
deployment, `node-requirements.md`) is the same holder; a V4 verdict should be written back to it by the session that files the
case (not by this stage-1 agent).

### 1.3 Phase-1 case and stage 4

No phase-1 case has this constraint. OC-202 came from the stage-5 draft of the `counters.groups.max` case (order 51), whose stage 4
measured per-group counter costs in the MR AM (≈ 270 B per one-counter group), not the JHS; no stage-4 run touched the JHS
("JDK 8 `jcmd`; no JHS", that case's checklist row 6). Prior footprint figures: the shipped doc rate "for every 100k of cache
size, set the heap size of the Job History Server to 1.2GB" (`mapred-default.xml:1967-1969`; ≈ 12.6 KB per task), 690 B–2 KB per
task in 0.23 (MAPREDUCE-3057 comments), and 20–35 KB per attempt with counters at the per-object caps (OC-204, estimate).

### 1.4 JIRA prior art (read-only REST queries, 2026-12-17T18:06Z; nothing posted)

| JQL | Hits |
|---|---|
| `project in (HADOOP,HDFS,YARN,MAPREDUCE) AND text ~ "loadedjobs.cache.size"` | 2 |
| `… AND text ~ "loadedtasks.cache.size"` | 1 |
| `… AND text ~ "loadedjob.tasks.max"` | 0 |
| `… AND text ~ "CachedHistoryStorage"` | 32 |
| `… AND text ~ "UnparsedJob"` | 2 |
| `project = MAPREDUCE AND text ~ "JobHistoryServer" AND text ~ "OutOfMemoryError"` | 2 |
| `project = MAPREDUCE AND summary ~ "history server" AND (summary ~ "OOM" OR … "OutOfMemory" OR … "memory" OR … "heap")` | 1 |
| `project = MAPREDUCE AND text ~ "loaded job cache" AND text ~ "heap"` | 7 |

| Issue | State | On point |
|---|---|---|
| MAPREDUCE-3057 "Job History Server goes of OutOfMemory with 1200 Jobs and Heap Size set to 10 GB" | Closed, Fixed 0.23.0 | the original OOM; fix = default loaded-job cache cut from 2000 to 5 ("The way we limit the cache-size is by #jobs but not their memory usage in JHS, that is the problem here") |
| MAPREDUCE-6622 "Add capability to set JHS job cache to a task-based limit" | Closed, Fixed 2.6.5/2.7.3/2.8.0/3.0.0-alpha1 | exactly this mechanism ("when multiple jobs are very large … the JHS can lock up and spend all its time in GC"); fix = `loadedtasks.cache.size`, **opt-in, ships empty** in 3.4.2 |
| MAPREDUCE-6652 "Add configuration property to prevent JHS from loading jobs with a task count greater than X" | Resolved, Fixed 2.9.0/3.0.0-alpha1 | `loadedjob.tasks.max`, **opt-in, ships -1** |
| YARN-10061 "job historyserver old gen may be 100% when too many jobs load history" | Open | the symptom in production (old gen 100%, repeated job-page loads) |
| MAPREDUCE-6222 "Add server-side pagination to JobHistoryServer tasks page" | Won't Fix | 60k-task jobs (≈ 500 MB `.jhist`) hang the JHS while loading |
| MAPREDUCE-6847 "Job history server should release jobs from cache after a fixed duration" | Won't Fix | related |

Verdict for stage 1: **known, with opt-in fixes in the pinned version and documented** (`mapred-default.xml:1965-1973` gives the
heap rule for the task-weighted cache, which is off). Per the playbook, opt-in fixes count as fixes at stage 3-a; that does not
exclude the claim under the stage-1 rules (the endpoint needs no non-default constraint), so the case is designed. Stage 3-a
decides the label.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — unprotected configuration**, count-only retention cap; technique notes: [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) for the k-at-fixed-size dial and the heap sweep)

Paths: HS = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-hs/src/main/java/org/apache/hadoop/mapreduce/v2/hs/`;
JH = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/jobhistory/`.

1. **Trigger (any viewer).** REST `GET /ws/v1/history/mapreduce/jobs/{jobid}` (`HS webapp/HsWebServices.java:238-249`) calls
   `AMWebServices.getJobFromJobIdString` → `JobHistory.getJob` (`HS JobHistory.java:222-223`) → `CachedHistoryStorage.getFullJob`
   (`HS CachedHistoryStorage.java:195-209`) **before** the access check (`HsWebServices.java:245-246`); an anonymous request
   (`hadoop.http.authentication.simple.anonymous.allowed` = true, `core-default.xml:3157-3158`) has `remoteUser` = null and
   `hasAccess` returns true (`:105-112`); `mapreduce.cluster.acls.enabled` = false anyway (`mapred-default.xml:1137-1139`). Then
   `new JobInfo(job)` (`webapp/dao/JobInfo.java:86-133`) runs `countTasksAndAttempts` (`:273-…`), which calls `job.getTasks()` and
   every `task.getAttempts()`, so every `CompletedTask` and `CompletedTaskAttempt` is built and kept in the job
   (`HS CompletedJob.java:332-361`; `HS CompletedTask.java:146-170`). The web job page and `HSClientProtocol` calls
   (`HistoryClientService.java:221-231`) reach the same `getJob`.
2. **Load.** On a cache miss Guava calls `loadJob` (`CachedHistoryStorage.java:169-188`) → `HistoryFileInfo.loadJob`
   (`HS HistoryFileManager.java:479-486`): `isOversized()` is false because `maxTasksForLoadedJob` = -1 (`:528-531`, `:600-602`;
   `JHAdminConfig.java:275-277`), so it builds `new CompletedJob(...)` (`CompletedJob.java:95-106`), which parses the whole file
   (`:370-401`, `JobHistoryParser.parse`, `JH JobHistoryParser.java:98-123`). The parser keeps per task a `TaskInfo`
   (`:369-376`) with `counters` (`:347-353`), per attempt a `TaskAttemptInfo` with its own `counters`, host, status strings
   (`:274-345`), in `tasksMap` and `completedTaskAttemptsMap` (`:477-478`); counters are rebuilt per event
   (`JH EventReader.java:188-203`; names are interned, values and objects are not). A parse exception aborts the load
   (`CompletedJob.java:382-392`), so a history file must be valid.
3. **Retention.** The cache is `CacheBuilder.maximumSize(loadedJobCacheSize).concurrencyLevel(1)` with `loadedJobCacheSize` =
   `mapreduce.jobhistory.loadedjobs.cache.size` = 5 (`CachedHistoryStorage.java:80-82`, `:108-113`; `JHAdminConfig.java:114-116`;
   `mapred-default.xml:1946-1953`). The task-weighted branch (`:114-141`) is used only when `loadedtasks.cache.size` is set
   (`:84-98`; ships empty, `mapred-default.xml:1955-1975`). Nothing else releases a cached job: no expiry, no size weigher, no
   heap check. A load that fails (e.g. with an `OutOfMemoryError`) inserts nothing and evicts nothing.
4. **No bound on job size.** `mapreduce.job.max.map` = -1 (`mapred-default.xml:140-144`); counters are capped per object
   (`mapreduce.job.counters.max` = 120, `groups.max` = 50, `:1356-1360`), not per job; a real job's map count is bounded only by
   the 10 MB split meta-info (≈ 1.4 M empty splits, OC-212 stage 4). So J (bytes per cached job) ≈ b × N, N unbounded.
5. **Fatal paths.** An `Error` thrown by the loader reaches the Jetty request thread (Guava `ExecutionError`), which answers HTTP
   500; the JHS stays up. An uncaught OOM in a thread without a handler reaches `YarnUncaughtExceptionHandler`
   (`JobHistoryServer.java:213`) → `ExitUtil.halt(-1)` (`YarnUncaughtExceptionHandler.java:61-69`).

Direction (protocol, *Classification by measurement*): the only control on D1 counts jobs and holds (K ≤ 5 = C in its own unit);
no control's contract covers the bytes of D2 at defaults (the two that would, `loadedtasks.cache.size` and
`loadedjob.tasks.max`, are disabled). By the protocol this is **unprotected configuration** (a control exists but ships
disabled), with the count cap as the multiplier.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 loaded-job cache** | Guava `LocalCache` in `CachedHistoryStorage.loadedJobCache` (`:57`, `:108-113`) | **5 jobs** (count, `maximumSize`), LRU eviction on insert | one per JHS | the only retention bound; byte ceiling = 5 × J_max | until evicted by a 6th successful load, or restart | JHS heap |
| **D2 parsed job graph** | `CompletedJob` → `JobInfo.tasksMap`/`completedTaskAttemptsMap`, `TaskInfo`, `TaskAttemptInfo`, ≤ 2 `Counters` per task, `CompletedTask`/`CompletedTaskAttempt`, their maps (`CompletedJob.java:83-89`, `:337-361`; `JobHistoryParser.java:245-376`, `:452-480`) | **none at defaults** (`loadedtasks.cache.size` empty; `loadedjob.tasks.max` = -1; counters per object only) | one per cached job (≤ 5) plus one per in-flight load | none | as D1 | JHS heap |
| **D3 in-flight loads** | the graph being parsed, Avro decoder objects (`EventReader.java:66-104`) | none; one load per job (`HistoryFileInfo.loadJob` is `synchronized`) | one per distinct job requested at once; Jetty pool (`hadoop.http.max.threads` unset → Jetty default, `HttpServer2.java:746-747`) | none | per request | JHS heap; T arms use one request at a time |
| **D4 job-list cache** | `HistoryFileManager.JobListCache` of `HistoryFileInfo` (`joblist.cache.size` = 20000, `JHAdminConfig.java:106-108`) | count | per JHS | — | standing | small (≈ 5 KB per entry, OC-224 stage 4; ≤ 20 entries here) |
| **D5 per-request output** | `JobInfo` DAO and JSON (a few hundred bytes for the job resource) | none | per request | — | per request | negligible for the job resource (not the tasks resource) |

Existing verdicts are leads only; every row was read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, unmodified, for every arm (I1–I3 change only
  configuration). Fresh `conf/`, log, pid and tmp directories per run under `/mydata/jingsong-oom/V4/<run>/`; the history files
  (data state) are generated once per size and reused read-only by every run of that size (§2.5). OS Ubuntu 22.04, kernel
  `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show` (keep the JHS at 0 swap: `systemd-run --user --scope -p
  MemorySwapMax=0`), the cgroup and `memory.max` (no limit expected).
- **JDK and GC:** OpenJDK 8 as installed (record `java -version`); the shipped `hadoop-env.sh` / `mapred-env.sh` set no GC flag, so
  the JDK 8 server default **Parallel GC** applies (`NewRatio` = 2: old max ≈ 2H/3; `UseGCOverheadLimit` on). Record
  `jcmd <pid> VM.flags`. No `-Xms`.
- **Capacity constraints (all at shipped defaults in test and control arms; V6), recorded with `mapred getconf`/`hdfs getconf
  -confKey` or the defaults files:** `mapreduce.jobhistory.loadedjobs.cache.size` = 5; `mapreduce.jobhistory.loadedtasks.cache.size`
  = empty; `mapreduce.jobhistory.loadedjob.tasks.max` = -1; `mapreduce.jobhistory.joblist.cache.size` = 20000;
  `mapreduce.jobhistory.max-age-ms` = 604800000; `mapreduce.jobhistory.move.interval-ms` = 180000;
  `mapreduce.jobhistory.move.thread-count` = 3; `mapreduce.jobhistory.jhist.format` = binary (`mapred-default.xml:2071-2073`);
  `mapreduce.job.max.map` = -1; `mapreduce.job.counters.max` = 120; `mapreduce.job.counters.groups.max` = 50;
  `mapreduce.job.split.metainfo.maxsize` = 10000000; `hadoop.http.max.threads` unset; `mapreduce.cluster.acls.enabled` = false;
  `hadoop.security.authentication` = simple; `hadoop.http.authentication.simple.anonymous.allowed` = true. None derives from the heap.
- **Bring-up settings (environment, not capacity):** `fs.defaultFS=hdfs://<fqdn>:9000`, `dfs.replication=1`, NameNode/DataNode
  directories, `hadoop.tmp.dir`, `mapreduce.jobhistory.address`/`webapp.address` on the node's FQDN (ports 10020/19888 as shipped),
  `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder; for job generation (F, A-REAL) also `yarn.resourcemanager.hostname`,
  NM local/log dirs, `mapreduce.framework.name=yarn` and `yarn.nodemanager.aux-services=mapreduce_shuffle` (owner ruling
  2026-12-03). History directories are the shipped `${yarn.app.mapreduce.am.staging-dir}/history/{done_intermediate,done}` under
  `/tmp/hadoop-yarn/staging`. Full `*-site.xml` diffs kept per run.
- **Instrumentation flags (no effect before the failure):** `MAPRED_HISTORYSERVER_OPTS="-Xloggc:<run>/gc-jhs.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` at 512 MiB,
  2 GiB and 4 GiB only.
- **Budget (V7): the JHS Java heap**, set per arm with `HADOOP_JOB_HISTORYSERVER_HEAPSIZE` (→ `HADOOP_HEAPSIZE_MAX`,
  `bin/mapred:77-78`; `mapred-env.sh:31-36`, shipped commented out) → `-Xmx`, labelled *explicit deployment budget*: **2 GiB**
  (main), **4 and 8 GiB** (upward search), the **JVM default** (no heap variable, as shipped: ¼ of RAM, ≈ 30.0 GiB on these nodes;
  record `MaxHeapSize`) as the shipped deployment and largest budget, and **512 MiB** (the standing rule's minimum) for the real-job
  arm only. Direct memory: not involved. Container: none.
- **Bystanders (not measured):** NameNode and DataNode with `HDFS_NAMENODE_OPTS`/`HDFS_DATANODE_OPTS` `-Xmx4g` (serve multi-GB history
  files); for F/A-REAL generation only, RM (`-Xmx4g`) and NMs (shipped resources) — all stopped before the measured runs except NN/DN.
- **Clients:** `curl` for the trigger and the probe; the generator JVM `-Xmx8g`.

### 2.4 Ceiling arithmetic

- **C (contract):** D1 = 5 jobs; no byte contract on D2. Byte ceiling of the cache = 5 × J_max with J_max ≈ b × 1.4 M tasks for a
  real job (≈ 17 GB at b = 12.6 KB), i.e. ≈ 85 GB: above every heap the node can give. The count cap bounds the heap only when
  J ≤ (usable heap)/6 (5 cached + 1 loading).
- **Per-job footprint J(N) = b·N + j₀**, b = live bytes per task (one map task, one attempt, two `Counters`, the wrappers and map
  entries), j₀ = per-job fixed part (job counters, conf-free; ≈ 0.1–1 MB). Prior **b = 12.6 KB** (the doc rate, `mapred-default.xml:1967`),
  band 5–35 KB (MAPREDUCE-3057; OC-204). **R0 measures b** (and b_real in F); N below is then recomputed from the measured b.
- **Baseline B:** fresh JHS with ≤ 20 entries in the job-list cache, after full GC: prior 80 MiB (band 50–120), measured in R0.
- **Sizing rule (frozen):** for heap H, OldMax ≈ ⌊2H/3⌋ (record from `VM.flags`), U_H = OldMax − B, **J_T = U_H / 3.5**,
  **N_T(H) = ⌈(J_T − j₀)/b⌉**. Then the retained set after the k-th distinct load is B + k·J_T:

  | H | OldMax ≈ | J_T | N_T at b = 12.6 KB | B + k·J_T as % of OldMax, k = 1…6 |
  |---|---|---|---|---|
  | 512 MiB (A-REAL) | 341 MiB | 75 MiB | ≈ 6,200 | 45, 67, 89, 111, 133, 155 |
  | **2 GiB** | 1,365 MiB | 367 MiB | **≈ 30,600** (band 11,000–77,000 over b's band) | 33, 60, 87, 113, 140, 167 |
  | 4 GiB | 2,731 MiB | 757 MiB | ≈ 63,000 | 31, 58, 86, 114, 142, 169 |
  | 8 GiB | 5,461 MiB | 1,537 MiB | ≈ 128,000 | 30, 58, 86, 114, 142, 170 |
  | JVM default ≈ 30.0 GiB | ≈ 20,480 MiB | ≈ 5,830 MiB | ≈ 485,000 | 29, 57, 86, 114, 143, 171 |

- **k₁ (number of the distinct load during which the OOM occurs):** point **4** (B + 4J > OldMax and the cap never evicts);
  band **3–6**: 3 only if parse transients (D3, ≤ 0.15 J expected) push the third load over; 6 is the last load of the sequence,
  where B + 6J ≈ 1.67 × OldMax > H, so even a heap whose young generation keeps part of the live set (upper edge: live ≤ H)
  cannot hold it. k = 5 with live ≈ 1.40 × OldMax ≈ 0.94 H can survive only in a GC-thrash state (O3 reading).
- **Controls against the same arithmetic:** CA (2 distinct jobs) ≤ B + 2J + transients ≈ 60–67 % of OldMax (≥ 30 % margin); CB (12
  jobs of N_T/10) ≤ B + 6·J/10 ≈ 23 %; I1 (`loadedjobs.cache.size` = 1) ≤ B + 2J ≈ 60 % (one cached + one loading); I2
  (`loadedtasks.cache.size` = N_T: each job weighs N_T, so one job fits) ≤ B + 2J; I3 (`loadedjob.tasks.max` = N_T − 1) ≈ B.
- **Ratio to the counted quantity:** K counts 1 per job; U grows by ≈ J ≈ 0.29 × U_H per count.
- **History files:** binary `.jhist`, prior 1.5–4 KB per task → ≈ 50–120 MB per 2 GiB-size job, ≈ 0.7–2 GB per default-heap job;
  six files per size; total < 20 GB of HDFS over all sizes.

### 2.5 Workload and environment

- **Node:** one x86 phase-1 Hadoop node (`pc91`, `pc82`, `pc72`, `pc75` or `pc99`), 125 GiB RAM (the default heap must resolve to
  ≈ 30.0 GiB), take `/mydata/s4/NODE-LOCK` (HANDOFF rules); nothing else measured on it. Measured runs: NN + DN (bystanders) + JHS
  (victim) on that node, daemons started one by one (`hdfs --daemon start namenode|datanode`; the JHS in the foreground under a
  wrapper so its exit status is recorded: `setsid bash -c 'mapred historyserver > <run>/jhs.out 2>&1; echo "exit=$? $(date
  +%s%3N)" > <run>/jhs.exit' &`). F and A-REAL job generation additionally runs an RM and NMs (on this node and, to shorten it, NMs
  on up to four other phase-1 nodes of the same LAN; record the topology); all YARN daemons are stopped before any measured run.
- **Seed job S1 (real):** `hadoop jar share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep -m 10 -r 0
  -mt 1 -rt 1` as user `alice` (`HADOOP_USER_NAME=alice`), default queue, every setting default. Its AM writes
  `done_intermediate/alice/<job>.jhist`, `<job>_conf.xml`, `<job>.summary`. Keep a copy of the three files (before the JHS moves them).
- **Generator `harness/JhistScale.java`** (in package `org.apache.hadoop.mapreduce.jobhistory`, compiled against `$(hadoop classpath)`
  so it may call the package-private `EventWriter.write`, `JH EventWriter.java:68`, `:91`; no Hadoop class is modified). Input:
  the seed `.jhist`, N, a new job id `job_<ts>_<seq>`, user. It reads the seed with `EventReader`, writes in binary format: each
  job-level event once with the new job id (`JOB_INITED` totalMaps = N; `JOB_FINISHED` finishedMaps = N, same aggregate counters),
  and for i = 0 … N−1 one copy of the seed's first map task group (`TASK_STARTED`, `MAP_ATTEMPT_STARTED`, `MAP_ATTEMPT_FINISHED`,
  `TASK_FINISHED`) with task id `…_m_<i>` and attempt `…_m_<i>_0`, times shifted by i ms, the seed's counters, host and status
  unchanged. File name from `FileNameIndexUtils.getDoneFileName` with numMaps = N, numReduces = 0, status SUCCEEDED and finish time
  = generation time (it must be within `max-age-ms` = 7 days of every run, `HistoryFileManager.java:976-982`); the seed's
  `_conf.xml` copied under the new id; the `.summary` rewritten from the seed's with the new id and N. **Validation per file**
  (outside the JHS): `JobHistoryParser.parse()` in the generator JVM returns N tasks, N attempts and no parse exception.
- **Staging (data state, once per size):** the files are written as `alice` into `done_intermediate/alice/` (exactly where and as
  whom the AM writes them); a short-lived JHS at 8 GiB (not a measured run) moves them to `done/YYYY/MM/DD/<serial>/` on its scan
  (`HistoryFileManager.java:401-465`, `:950-1000`); check with `hdfs dfs -ls -R …/done`. Each measured run then starts a fresh JHS
  that finds them at start-up (`initExisting`, `:784-811`). Sets per heap H: **L1…L6** (six jobs of N_T(H) tasks) and, at 2 GiB,
  **S1…S12** (twelve jobs of ⌈N_T(2 GiB)/10⌉ tasks).
- **Trigger driver `harness/view-seq.sh`:** for each job id of the arm's sequence, one `curl -s -o <run>/resp-<i>.json -w '%{http_code}
  %{time_total}' -H 'Accept: application/json' http://<fqdn>:19888/ws/v1/history/mapreduce/jobs/<id>` (no `user.name`: the
  anonymous user), timeout 15 min per request (default heap: 30 min); log epoch ms at send and completion, HTTP code, `mapsTotal`
  in the response. Then 30 s idle before the next id. One request in flight at a time. It stops at the first non-200 response
  (record it; the endpoint reading), a timeout, the JHS unreachable for 10 s, or the end of the sequence.
- **Victim probe `harness/jhs-probe.sh`** (another user): every 1 s `GET /ws/v1/history/info`, every 10 s `GET
  /ws/v1/history/mapreduce/jobs?limit=20` (the job list: partial jobs only, D4, no full load). It never opens a job (that would
  load or evict D1). Logs epoch ms, latency, code.
- **Sequence per run:** configure → start NN, DN (already holding the staged files) → start JHS (wrapper) → wait for
  "Existing job initialization finished" → `GC.class_histogram` (baseline, R0 and the first run per heap) → sampler + probe → 30 s
  → driver → endpoint or end of sequence → **hold 120 s** (CA: 600 s) with probe → if the JHS is alive: one `GET` of the first job
  viewed (cached: served?) and one `GET` of a 10-task job (S-sized seed copy, `X1`: does a small view still work, and does it evict a
  large job?) → `jstack` → stop the JHS; **restart once at the same heap** and check it comes up within 120 s and serves the job list
  (the cache is not persisted) → stop everything, copy small logs, delete JHS log directories and dumps after analysis.
- **R0 calibration (1 run, 2 GiB, before fixing N):** staged jobs of N = 2,000 and 10,000 synthetic tasks and the 10-task seed; view
  each with a `GC.class_histogram` (live) before and after → **b** = Δ live bytes / ΔN between the two sizes, j₀, B; one
  `GC.heap_dump` after the 10,000-task view → the dominator path `CachedHistoryStorage.loadedJobCache` → `CompletedJob` →
  `JobInfo.tasksMap` holds ≥ 90 % of the Δ; class counts `JobHistoryParser$TaskInfo` = `$TaskAttemptInfo` = `CompletedTask` =
  `CompletedTaskAttempt` = N (± seed tasks); parse time per 10k tasks. N_T(H) is then fixed for every H by §2.4's rule and recorded
  (a dated note, not an amendment: the rule is frozen, the number is a reading).

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <jhs pid> 1000` (EU, OU, YGC, FGC, FGCT); `gc-jhs.log` (each GC, stopped time); OU after each full GC rises ≈ J per load | 1 s / each GC | yes |
| **U, holder** | `jcmd GC.class_histogram` (live; forces a full GC, only between loads: R0, CA, CB, I1, and T runs after loads 1 and 2 only): `[J`/`[C`/`HashMap$Node` bytes, counts of `CompletedJob`, `JobHistoryParser$TaskInfo`, `$TaskAttemptInfo`, `org.apache.hadoop.mapreduce.Counters`, `CompletedTask`, `CompletedTaskAttempt`. Heap dump at OOM (512 MiB, 2, 4 GiB) and in R0: number of `CompletedJob` instances reachable from `loadedJobCache` and each one's retained size (`harness/hprof-jhs.py`, as S1/U11's hprof parsers) | at listed points | yes |
| **U, process** | `/proc/<pid>/status` VmRSS, VmHWM | 1 s | yes |
| **K** | jobs the cache holds: from the JHS log, one "Loading job: <id> from file" line per miss (`CompletedJob.java:99`) and the driver's sequence (Guava evicts silently; K = min(distinct loads completed, cache size)); D4 entries from the job-list response | per request | the counted side |
| **Endpoint** | JHS `.log`/`jhs.out`: the first `java.lang.OutOfMemoryError` with thread and stack; Jetty 500s and the driver's HTTP code; "Halting due to Out Of Memory Error..." and `jhs.exit`; `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Service** | probe log: success rate, p50/p99 latency, first failure; GC log STW share per 60 s window (service-loss criterion: ≥ 90 % over ≥ 60 s) | 1 s | — |
| **Driver** | per request: i, job id, N, send/complete epoch ms, code, `mapsTotal` | per request | — |

Clocks: one node; scripts write epoch ms; daemon logs in local time are converted.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at 2 GiB with N = N_T(2 GiB): loads 1 and 2 return HTTP 200 with `mapsTotal` = N
in tens of seconds each; OU after full GC rises by J_T ± 15 % per load and never falls; the probe succeeds ≥ 99 % with p99 < 2 s
except during full GCs; load 3 returns 200 with long full GCs (old gen ≈ 87 %); **during load 4** (band 3–6) the first
`OutOfMemoryError` (`Java heap space` or `GC overhead limit exceeded`) appears in the Jetty thread that is parsing (driver gets
HTTP 500); the JHS stays up, its heap after full GC stays at ≈ B + 3J (the failed load's partial graph is freed), the probe keeps
working or slows, and any further large-job view fails the same way. X1 (a 10-task job) is served and, with fewer than 5 jobs
cached, evicts nothing. Less likely: the OOM reaches a thread without a handler and the JHS halts (`jhs.exit` = 255). The dump at
OOM shows k₁ − 1 complete `CompletedJob` graphs (plus one partial) holding ≥ 85 % of the used heap through D1. The restarted JHS
comes up clean. The same at 4/8 GiB and the default heap, with N scaled.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM at k₁ ∈ [3, 6], dump/histogram show the cached `CompletedJob` graphs (≥ 85 % of used heap) held by `loadedJobCache`, JHS halts | **mechanism confirmed; OOM + process exit** → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | as O1, but the OOM is caught (Jetty 500) and the JHS stays up with the heap pinned; record whether the probe and X1 are served | **OOM endpoint, process up** (owner ruling 2026-12-06: counts) → true positive if V1–V7 |
| O3 | all 6 loads, or load 5, finish with no OOM but ≥ 90 % STW over ≥ 60 s | service loss, not OOM: `verified-gap · service-loss` → retry (next design: larger N at the same k, or k = 6 concurrent) |
| O4 | OU does not grow by ≈ J per load (the graph is not retained), or a "Loading job" line appears again for a job already viewed with < 5 jobs viewed (the cache evicts before 5) | mechanism refuted at defaults → false positive if the load was reached |
| O5 | a load fails with a parse error or 404, the staged jobs are not found, or the driver times out without an OOM | invalid run: fix the harness or staging and rerun |
| O6 | the first OOM in a thread not named above | record thread and process outcome; O1/O2 by the process outcome |
| O7 | O1/O2 with k₁ outside its band | O1/O2 with the arithmetic corrected (record `VM.flags`, B, measured b) |

**Stopping budget.** Per run: the endpoint plus the 120 s hold, or the end of the arm's sequence, or 15 min per request (default heap:
30 min) and 60 min per run (default heap: 120 min). Whole stage 2: **≤ 30 measured runs and ≈ 9 h of node time (cap 12 h)**:
harness compile and validation 30 min; seed job and R0 30 min; generation and staging of all sets ≈ 1 h (default-heap set ≈ 30
min of it); T-2G 3 × 10 min; T-4G 15, T-8G 25, T-def 1 × 90 (3 × if time allows); CA 3 × 15; CB 3 × 10; I1 3 × 15; I2 1–3 × 15; I3
1 × 10; F + A-REAL generation ≈ 1.5–2 h (5 nodes) and runs 5 × 10. No escalation after an OOM beyond the listed budgets; the JVM-default
heap is the last budget. After every run: no Hadoop daemon or YARN container left except the NN/DN of the next run
(`ps -eo pid,cmd | grep -E '[J]obHistoryServer|[R]esourceManager|[N]odeManager|[N]ameNode|[D]ataNode'` at the end of the case),
driver, probe and sampler stopped, dumps analysed then deleted (keep size, sha256 prefix and findings), staged history files deleted
at the end of the case.

### 2.8 Controls and intervention

All at 2 GiB with N = N_T(2 GiB) unless stated; same build, flags and staged files; fresh JHS per run; probe running.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | view L1, L2, …, L6 once each, in order | O1/O2 at k₁ ∈ [3, 6] (point 4) 3/3; dump; restart clean |
| **T-4G, T-8G** upward | 1 each | defaults, sets of N_T(4 GiB), N_T(8 GiB) | as T-2G | O1/O2 at k₁ ∈ [3, 6] (dump at 4 GiB) |
| **T-def** shipped heap | 1 (3 if time allows) | defaults, no heap variable (≈ 30.0 GiB), set of N_T(default) | as T-2G | O1/O2 at k₁ ∈ [3, 6] — the largest budget; no dump |
| **CA** low multiplicity (V2, nearest) | 3 | defaults, H = 2 GiB | view L1, L2, L1, L2, … (10 views), then 600 s hold, then `GC.class_histogram` | no OOM; exactly 2 "Loading job" lines; OU flat (± 3 %) through the hold at ≈ B + 2J; histogram shows 2 `CompletedJob` with 2N `TaskInfo`; probe ≥ 99 %, p99 < 2 s; < 90 % STW in every 60 s window |
| **CB** small jobs, count cap at work (V2, size dial) | 3 | defaults, H = 2 GiB | view S1 … S12 once each | no OOM; 12 loads; histogram after S12: 5 `CompletedJob` (the cap evicts), heap ≤ B + 0.6 J |
| **I1** intervention: bound the count (V4) | 3 | `mapreduce.jobhistory.loadedjobs.cache.size` = 1 (intervention arm; constraint changed only here) | the T sequence L1 … L6, then L1 … L6 again (12 views) | no OOM; 12/12 HTTP 200 with `mapsTotal` = N; 12 "Loading job" lines (every view reloads: record the latency cost); OU after full GC ≤ B + 2J |
| **I2** intervention: the documented task-weighted fix (V4, supporting) | 1 (3 if time allows) | `mapreduce.jobhistory.loadedtasks.cache.size` = N_T(2 GiB) (`loadedjobs.cache.size` then ignored, `mapred-default.xml:1949-1951`) | as I1 | as I1: no OOM, one job cached at a time |
| **I3** intervention: per-job task limit (optional) | 1 | `mapreduce.jobhistory.loadedjob.tasks.max` = N_T(2 GiB) − 1 | as T-2G | no OOM; responses come from `UnparsedJob` (no task data: the job page's task counts are missing — record that the bound stops the job view, i.e. useful work) |
| **F** fidelity of the scaled files | 1 (2 GiB) | defaults; one **real** sleep job of N_F = 5,000 maps (as the seed job, `-m 5000`) and one synthetic job of 5,000 tasks from S1 | view each, `GC.class_histogram` before/after | b_real and b_syn within ± 15 % of each other; same class counts per task |
| **A-REAL** careless trigger with real jobs | 3 + CA-REAL 1 + I1-REAL 1 | defaults, **H = 512 MiB**; six **real** sleep jobs R1…R6 of N_R = N_T(512 MiB) maps computed with b_real | as T-2G on R1…R6 (CA-REAL: R1, R2 alternating; I1-REAL: `loadedjobs.cache.size` = 1) | O1/O2 at k₁ ∈ [3, 6] 3/3; CA-REAL and I1-REAL no OOM |

**V-mapping:** V1 = T-2G 3/3 (and T-def, T-4G, T-8G as the upward search; A-REAL 3/3 for the careless form); V2 = CA (nearest: same
jobs, multiplicity 2) and CB (same cap, small jobs), 3 runs each; V3 = histograms (R0, CA, CB, I1, T after loads 1–2) and dumps
(R0, T at OOM) — `CompletedJob` graphs held by `loadedJobCache` — against K (jobs counted by the cache ≤ 5, from the load lines);
V4 = I1 3/3, I2 supporting (I3 optional, with its service cost); V5 = first OOM stack + `jhs.out`/`jhs.exit` + GC log + dump (2 GiB);
V6 = every capacity setting default in T, CA, CB, F and A-REAL (§2.3); V7 = 2 GiB (standing rule) up to the JVM-default heap; 512 MiB
for A-REAL (the standing minimum).

### 2.9 Owner calls and open points

No call blocks stage 2: the JHS is part of the default deployment (owner ruling 2026-12-06), every capacity setting stays at its
default in the test arms, and the trigger is one ordinary or anonymous job-view request. Open points, none blocking:

1. **Scaled history files.** The T arms use history files generated from a real job's own events (one task group repeated with new
   ids, written where and as whom the AM writes them), because six real jobs of 30k–485k tasks take days on these nodes. F and
   A-REAL test the substitution with real jobs at 5,000–6,200 maps. If the owner judges that the scaled files are planted input, the
   T verdict is read under the malicious-client rule (a user writing into its own intermediate-done directory under `simple` auth;
   in scope since 2026-12-07) and the Client type row is corrected by stage 2, dated.
2. **Known and documented.** The mechanism is MAPREDUCE-3057 / MAPREDUCE-6622 with opt-in mitigations in 3.4.2 and a documented heap
   rule (§1.4); stage 3-a will likely label it `known-fixed (opt-in, in 3.4.2)` or `documented`. That affects the label, not whether
   the OOM occurs at defaults.
3. **Write-back:** the session that files the case also writes the verdict to `hadoop:OC-202` (same holder; OC-204 and OC-218 are its
   duplicates).

Stage 3-b note (not part of the design): the view needs no credentials (anonymous REST/web under `simple` auth; `hasAccess` returns
true for an anonymous request, `HsWebServices.java:105-112`), so the trigger is an **unauthenticated client** once large jobs exist;
making the large jobs needs a **job submitter** (real jobs) or **any user name** (history files written into its own
`done_intermediate/<user>` directory). The JobHistory server is the victim (all users' job history views); a restart clears the cache.

`sha256 of §1–§2 at freeze: 1627115b83f7d028f63f45c31ae9498b5932aac975b700a9bd8f12059e6ce203` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-17 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
