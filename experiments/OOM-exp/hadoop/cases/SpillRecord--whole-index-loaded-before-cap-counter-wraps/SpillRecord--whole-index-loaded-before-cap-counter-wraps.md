# B10 — SpillRecord: the NodeManager's shuffle `IndexCache` reads a whole index file into the heap before its cap check, counts it 0 while loading, and its `int` counter wraps on ≈ 2 GiB entries, so index files a job writes into its own directory exhaust the NodeManager heap  <!-- file: hadoop/cases/SpillRecord--whole-index-loaded-before-cap-counter-wraps/SpillRecord--whole-index-loaded-before-cap-counter-wraps.md -->

| Field | Value |
|---|---|
| Case ID | `B10` = `hadoop:B10` (B = bypass case: memory outside a control's protection, here a late check with loading entries counted 0, and an arithmetic overflow of the control's counter; README "ID prefixes"; wave-1 number = triage rank 10) |
| From | `hadoop:OC-184` of the phase 1 OOM candidate list (triage rank 10 of 2026-12-03); duplicate `hadoop:OC-181` (already closed as a duplicate of OC-184, owner 2026-12-06; its legitimate large-P route is arm L here, §1.2). Not absorbed: `OC-183`/`OC-180`/`OC-182` (per-entry key and object overhead of the same cache, designed as `hadoop:B8`) |
| Phase-1 case file | [`mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous.md) (Jingsong, order 44) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-184/`) |
| Stage 2 (verify) | fresh OOM-agent session working as Jingsong, 2026-12-06/07, `pc75` (23:56–06:19 MST; the session paused 00:29–02:11 for the usage limit while the node driver kept running): 47 runs + 1 aborted start, ≈ 6.4 h of node time; amendments A1–A3 in [`amendments.md`](amendments.md) |
| Verdict | **true positive** — `verified-OOM · deployment` (NodeManager exit at 4 and 8 GiB; caught worker OOMs at every heap up to the JVM default) |
| Client type | malicious — job sets its own shuffle secret and plants sparse ~2 GiB index files, then fetches them repeatedly/concurrently; planted files (a legit 250k-reducer job hits it only at 512 MiB) (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). Under the default `simple` auth a job submitter's
  own map writes sparse index files (4 KiB on disk) into its own application directory, and the submitter sends signed
  shuffle fetches for them. **T (in flight):** one fetch of a 2,147,483,616-B index made the NodeManager allocate the whole
  `byte[]` before any check and throw `OutOfMemoryError: Java heap space` at `SpillRecord.java:77` on a netty worker,
  caught, HTTP 500, NM up: 3/3 at 2 GiB, 1/1 at 3 GiB; at 3.5 GiB the 2 GiB array was allocated and the load failed only
  at the CRC (boundary (3, 3.5] GiB, as predicted). A burst of 80 fetches of 1 GiB planted indexes gave caught worker OOMs
  in **79/80 (3/3) at 2 GiB, 77 at 4, 74 at 8, 69 at 16 and 60/80 (3/3) at the shipped JVM-default 30.0 GiB heap**; first-OOM
  dumps show the loading buffers live while `totalMemoryUsed` = 0 with 80 loading placeholders. **W (retained):** after
  four legit fetches (K = 3,072) one 2 GiB entry made the `AtomicInteger` counter wrap to **−2,147,480,608** (dump value =
  the fetcher's model), nothing was evicted, and the next entries filled the heap with K ≤ 10 MiB: at 4 GiB the NodeManager
  **exited (status 255, `YarnUncaughtExceptionHandler` → halt on `GC overhead limit exceeded` in `Container Monitor` /
  `Node Resource Monitor` / metrics threads) 29–37 s after the first planted fetch, 3/3**, holding ≈ 3.9 GiB of index
  payload (≈ 400 × C); at 8 GiB (3 entries retained, odd) the same exit 1/1. At 16 GiB and the JVM default the E phase
  stopped at an even count (6; 10, 10, 10) and the frozen rule's other branch held: **12.9 / 21.5 GB of index arrays pinned with
  K ≤ C, kept after the application was killed**, a caught OOM only, NM up. Controls CA1, CA-IF and CW (same fetch list on
  an empty cache) 0/3 OOM each; interventions I1 (reserve before allocate, `long` counter) 0/5 OOM with a 32-reducer job
  unaffected, I2 (`long` counter only) 0/3 (each 2 GiB entry admitted and evicted). Legitimate route (arm L, P = 250,000
  reducers): 512 MiB NM heap 3/3 OOM (one NM exit, 15 and 9 caught), 1 GiB none.
- **Root cause (confirmed by stage 2):** the `IndexCache` limit (10 MiB) is checked only after a whole index file has been
  read into the heap, and a loading entry counts 0 (measured: U ≈ 1–3 GiB in flight with K = 0), so file-sized arrays are
  allocated outside the limit; its counter is a 32-bit `AtomicInteger` that one ≈ 2 GiB entry wraps negative (measured
  −2,147,480,608 in the dump), after which eviction stops and K stays ≤ C while U grows to the heap. I1 and I2 each remove
  their part.
- **Hypothesis under test (stage 1):** the MapReduce shuffle service in the NodeManager (`ShuffleHandler`, the
  `mapreduce_shuffle` aux service) keeps one `IndexCache` per process (`ShuffleHandler.java:400`) with a byte limit of
  10 MiB (`IndexCache.java:45-47`). On a miss, a netty worker thread reads the map's `file.out.index` **whole** into a heap
  `byte[]` sized from the file length (`SpillRecord.java:74-77`) **before** any check; the entry counts 0 while it loads
  (`IndexCache.java:191-193`), the CRC is checked only after the read (`SpillRecord.java:78-86`), and the cap is checked
  only after the entry is published (`IndexCache.java:130-134`), so an entry larger than the whole cap is never refused.
  The file lives in the job's own appcache (`usercache/<user>/appcache/<app>/output/<attempt>/`), which the job's own
  tasks write; under `simple` auth no owner check runs (`SecureIOUtils.java:156-161`), under Kerberos the job's own user
  passes it. Two consequences: **(T) in flight** — up to `2 × cores` workers (80 on a 40-core node) each hold one
  file-sized buffer (≤ 2,147,483,616 B), so concurrent fetches of large planted indexes exhaust the heap; **(W) retained**
  — the counter `totalMemoryUsed` is an `AtomicInteger` (`:34`): adding an entry of ≈ 2³¹ B to a counter already above 31 B
  wraps it negative, the eviction loop (`:178-186`, `> totalMemoryAllowed`) does not run, and the entry stays cached; a
  second one brings the counter back to a few KB, so pairs of ≈ 2 GiB entries are kept with **K ≤ 10 MiB while U grows
  by 2 GiB per entry**, and after an odd count ≈ 2 GiB of further entries of any size are admitted without eviction.
  Entries outlive the application (`stopApplication` does not touch the cache, `ShuffleHandler.java:322-331`).
- **Predicted endpoint:** T: a `java.lang.OutOfMemoryError: Java heap space` thrown at `SpillRecord.<init>(SpillRecord.java:77)`
  in a `ShuffleHandler Netty Worker` thread, caught at `IndexCache.java:120` and returned as HTTP 500 "Error Reading
  IndexFile…Java heap space", the NodeManager up — at k = 1 fetch of one planted maximum-size index with a 2 GiB heap
  (boundary ≈ 3–3.5 GiB, as U3), and in ≥ 80 − 2·n_fit(H) of 80 concurrent fetches of 1 GiB planted indexes at every
  heap from 2 GiB to the JVM default (≈ 30 GiB). W: with a 4 GiB NodeManager heap, one ≈ 2 GiB entry is retained (counter
  negative), the window is filled with smaller planted entries until the heap is exhausted, and a NodeManager thread
  outside the shuffle path takes the OOM: the NodeManager exits (`YarnUncaughtExceptionHandler` → `halt(-1)`, or the
  dispatcher's `System.exit(-1)`) or enters GC service loss — at 8, 16 GiB and the JVM default by the parity rule of §2.4.
  Legitimate route (arm L, no planted file): a job with P = 250,000 reducers gives 80 × 5.7 MiB in flight, a caught worker
  OOM at a 512 MiB NodeManager heap only.
- **Root cause claimed:** bypass — the cap's check runs after the allocation and counts loading entries as 0 (late check,
  accounting omission: U > C, K ≤ C), the entry size comes from a file length with no bound below 2³¹, and the counter is a
  32-bit `int` that wraps (arithmetic): K stays ≤ C while U grows without bound. Interpretation: suspected implementation
  defect (phase 1 called the per-worker overshoot "by design", but never an entry larger than the cap, nor the wrap).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-06)

> | OC-184 | 2026-11-29 | `mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous` | guided | SpillRecord heap ByteBuffer under construction (SpillRecord.java:74-81, via IndexCache.java:119), sized by the on-disk index file length [details](runs/p1-hadoop-2026-11-24.md#oc-184) | CP-11, CP-12, CP-13, CP-6 | open |

> | OC-181 | 2026-11-29 | `mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous` | autonomous | Uncounted SpillRecord ByteBuffers (24*P B each) allocated by concurrent index loads on ShuffleHandler netty worker threads [details](runs/p1-hadoop-2026-11-24.md#oc-181) | — | duplicate of OC-184 (triage 2026-12-03; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-184`): "Allocated and read whole before the cap check (IndexCache.java:132),
counted 0 while loading (:192); CRC checked only after allocation and read (SpillRecord.java:83); P (reducers) has no cap
and the file is in the job's appcache dir, writable by task user code (owner-only check). Concurrency = netty workers =
2 x cores (ShuffleHandler.java:342-343; 80 on 40 cores). Legit P=100,000: 2.4 MB x 80 ~192 MB transient uncounted;
planted file up to ~2 GiB ((int) length cast, SpillRecord.java:75): one load exceeds a 1 GiB heap, 80 x ~200 MB ~16 GB in
flight. OOME is caught at IndexCache.java:120 and rethrown as IOException, so the JVM error is the only stop and other NM
threads can take the OOME." OC-181's details add: "an entry larger than the whole cap (24P > 10 MiB, i.e. P > 436,906) is
still loaded, returned, and then evicted along with everything else … P = 1,000,000 gives 24 MB per load, ≈ 1.9 GB across
80 workers. Large-P jobs are unusual, and the job's own AM would also be under load."

Triage (`runs/triage-2026-12-03.md`, rank 10): "default-reachable: yes (same aux-service condition as rank 8); single node;
NM; job submitter. **Mechanism:** `readIndexFileToCache` allocates the whole index file before the cap check, and a loading
entry counts 0. P (reducers) has no cap, and the index file sits in the job's own appcache, where the job's task code can
rewrite it. **Size:** a planted index of about 1–2 GiB is one allocation per fetch, on up to 2 x cores netty workers;
legitimate P = 100k gives about 2.4 MB x 80, about 190 MB. The OOM is caught and rethrown as an `IOException`, so other NM
threads must take it. **Run:** under 1 h. **Scope note:** the planted file is written by the submitter's own task. That is a
job-submitter capability, not corrupt input from outside, but the owner may class it as hostile input." The aux service
counts as bring-up (owner, 2026-12-03, `node-requirements.md`).

**Checked against the source (§2.1); corrections and one addition:**
- **Largest buffer.** `partitions = (int) length / 24` casts the length first (`SpillRecord.java:75`). The file holds the
  records plus an 8-byte CRC, so the largest payload is **E = 2,147,483,616 B** (89,478,484 records, file length
  2,147,483,624); a length ≥ 2³¹ gives a negative size and `IllegalArgumentException` (caught, harmless). E is below
  HotSpot's `byte[]` limit (2,147,483,645), so it is "Java heap space", not "VM limit". The file can be **sparse** (4 KiB on
  disk): the case needs no disk.
- **Owner check.** Under the default `simple` auth there is none (`SecureIOUtils.openFSDataInputStream`,
  `SecureIOUtils.java:156-161`, and `openForRandomRead`, `:107-112`); under Kerberos the expected owner is the job's user,
  whose own task wrote the file.
- **Not in the rows, found in stage 1:** the counter wraps (§2.1 step 6). It turns the transient buffer into a retained
  one and is the route to a NodeManager-wide OOM in arm W. It is the same holder (the whole `SpillRecord` admitted from the
  file), so it is designed here; the owner is asked (§2.9, call 3).
- **Legitimate P.** No limit on `mapreduce.job.reduces` exists in the MR code (`JobImpl.java:1478`; `:1241` only decides uber
  mode). In-flight bytes at W = 80: 183 MiB at P = 100,000, 458 MiB at 250,000, 1.8 GiB at 1,000,000 (`scripts/arith.py`).
  The job's AM must create P reduce tasks, which bounds P in practice (arm L, §2.5).

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-184` | the whole-file `byte[]` of `SpillRecord`, allocated on a netty worker before the cap check, counted 0 while loading; size from the index file length | yes (arms T1, T-IF, W, RW) |
| `OC-181` | the same buffer with a legitimate large P, × 2 × cores workers | yes (arm L) |
| `OC-183`, `OC-180`, `OC-182` | per-entry key `String` and object overhead of cached entries (24 B charged per record) | **no**: `hadoop:B8`. Here keys are ordinary 36-character attempt IDs and the 24 B-per-record charge is exact; the memory is the record payload itself |
| MAPREDUCE-7277 (prior art, §1.4) | counter drift from entries removed while loading | no (a different counter defect; `removeMap` has no production caller in 3.4.2) |

Stage 1 changes no Status in the repository; the filing session marks `OC-184` `picked: B10` (`OC-181` is already closed as
a duplicate).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** constraint `mapreduce.reduce.shuffle.indexcache.mb` (default 10, read with `getInt(…, 10) × 2²⁰` at
  `IndexCache.java:45-46`; the key is not in `mapred-default.xml`, only in `DeprecatedProperties.md:211-212`), check
  `IndexCache.java:132`. Its limits section says: "**Transient overshoot, by design.** The check runs *after* the buffer is
  allocated and counted. Usage exceeds the cap by up to one entry per concurrent loader. Up to `mapreduce.shuffle.max.threads`
  netty workers can load at once (default `2 × cores`, `ShuffleHandler.java:335-354`), and entries under construction count
  0 (`IndexCache.java:192`). Overshoot is at most about `workers × 24P` bytes." It does not bound 24P and does not mention
  the `int` counter.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous.md`,
  2026-11-25, `pc72`): true positive, `caps` on both tiers (exact counts 109 / 218 / 400 / 400 at 1 / 2 / 4 / 10 MiB with P =
  400; 400–446 B real heap per P = 1 entry). Priors used here: the NodeManager's shuffle served real MR jobs on this
  layout (aux service, port 13562, 80 workers on 40 cores, NM DEBUG logging of `IndexCache MISS`); sampled entry counts
  exceeded the at-rest count by 1–2 during eviction-heavy runs — the loading placeholders this case is about, at 9.6 KB
  each; the NM's live heap after jobs was ≈ 40 MB (`Total` 40,028,688 B) at a 1 GiB heap. No large index was tried.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06 (19:17–19:25 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON in `jira/` here
(`q1.json`–`q15.json`, issue files `<KEY>.json`; also `~/writeup-hadoop/oom/OC-184/jira/`); scripts `scripts/jq.sh`,
`scripts/issue.sh`.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "IndexCache" AND (text ~ OutOfMemoryError OR text ~ OOM OR text ~ heap)` | 8 | **MAPREDUCE-7277**; rest off point (YARN-6062 NM native growth, MAPREDUCE-2872, -2841, -7431, YARN-3561) |
| q2 | `text ~ "readIndexFileToCache"` | 12 | MAPREDUCE-7277, **MAPREDUCE-2541**, **MAPREDUCE-4384**, HADOOP-3638; rest test/logging issues |
| q3 | `text ~ "SpillRecord" AND (text ~ OutOfMemoryError OR text ~ OOM OR text ~ heap)` | 3 | MAPREDUCE-7277; MAPREDUCE-2389, -7026 off point |
| q4 | `text ~ "totalMemoryUsed"` | 3 | MAPREDUCE-7277, -2541, -4384 |
| q5 | `text ~ "ShuffleHandler" AND (text ~ OutOfMemoryError OR text ~ OOM) AND (text ~ "\"index\"" OR text ~ SpillRecord)` | 2 | none (MAPREDUCE-7431 SSL, HDFS-11161) |
| q6 | `text ~ "indexcache.mb"` | 0 | — |
| q7 | `project = MAPREDUCE AND summary ~ "index" AND (summary ~ overflow / "integer overflow" / large / huge / corrupt / malicious)` | 0 | — |
| q8 | `text ~ "Error Reading IndexFile"` | 8 | none (EOF and path errors: MAPREDUCE-2389, YARN-1432, MAPREDUCE-5740, -7026) |
| q9 | `project = MAPREDUCE AND text ~ "number of reducers" AND (OOM) AND text ~ NodeManager` | 0 | — |
| q10 | `text ~ "ShuffleHandler" AND (summary ~ "denial of service" OR summary ~ DoS OR text ~ malicious OR text ~ "denial of service")` | 2 | **YARN-867** (related); HADOOP-10075 off point |
| q11 | `project = MAPREDUCE AND summary ~ (shuffle/ShuffleHandler) AND summary ~ (OOM/OutOfMemory/"out of memory"/heap/memory)` | 10 | none: all reducer-side (MAPREDUCE-6447, -5168, -6724, -5493, …) |
| q12 | `project = MAPREDUCE AND (text ~ AtomicInteger OR "integer overflow" OR "int overflow") AND text ~ cache` | 8 | none |
| q13 | `text ~ "mapreduce.job.reduces" AND (OOM) AND (text ~ ShuffleHandler OR text ~ NodeManager)` | 0 | — |
| q14 | `project = MAPREDUCE AND summary ~ "index file"` | 6 | MAPREDUCE-5208 (related: the owner check); MAPREDUCE-2389 |
| q15 | `text ~ "file.out.index"` | 19 | none on memory (MAPREDUCE-165 servlet `..` paths, open; MAPREDUCE-7033 umask; MAPREDUCE-5208/YARN-578 owner checks) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **MAPREDUCE-7277** "IndexCache totalMemoryUsed differs from cache contents" (2020-04-21) | **Reopened**, no fix version: the fix `e2322e1117a` was reverted by `fbb87754306` ("a deadlock bug … that caused shuffles to hang", 2020-06-08); both are ancestors of `rel/release-3.4.2`, so 3.4.2 has neither | "a nodemanager OOM that the memory was filled with SpillRecords. However, the IndexCache was only 15% full (1.5MB used on a 10MB configured cache size) … totalMemoryUsed was out of sync"; root cause: entries removed while under construction | **partial**: same holder (the NM's cached `SpillRecord`s), the NM OOM symptom, and a counter that no longer matches the cache — but drift from a removal race, not the late check, the file-sized load or the `int` wrap |
| MAPREDUCE-2541 "Race Condition in IndexCache … causes value of totalMemoryUsed corrupt" (2011) | Closed, Fixed 0.23.0 | the same drift via `removeMap` during loading; "this usually happens when a vary large job with vary large reduce number is killed" | related (counter integrity; the large-P remark is about `freeIndexInformation` throwing, not memory) |
| MAPREDUCE-4384 "Race conditions in IndexCache" (2012) | Closed, Fixed 0.23.3 / 2.0.2-alpha | queue/cache consistency | related |
| HADOOP-3638 "Cache the iFile index files in memory" (2008) | Closed, Fixed 0.19.0 | the design: 24-B records, "set an upper bound on the size of the cache"; "the memory limit will rarely be approached in practice" | related (origin of the cap; no bound on one entry) |
| MAPREDUCE-5208 "SpillRecord and ShuffleHandler should use SecureIOUtils for reading index file and map output" (2013) | Closed, Fixed 2.1.0-beta | symlink attack on the index file; adds the owner check (active only with security on) | related (file trust, not size) |
| YARN-867 "Isolation of failures in aux services" (2013) | **Open** | "a malicious application can bring down the NM by sending bad data to a service" (the shuffle service's app-init path) | related (malicious app vs the shuffle aux service; a different path) |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` of 2026-12-06):
`IndexCache.java`, `ShuffleChannelHandler.java`, `ShuffleHandler.java` no commits; `SpillRecord.java` one, `7e3e3036967`
HADOOP-19839 (CRC computed with `java.util.zip.CRC32` instead of `PureJavaCrc32`, the same polynomial; allocation order and
check unchanged). Trunk still has `private AtomicInteger totalMemoryUsed` (`IndexCache.java:34`), the check after the load
(`:132`) and `catch (Throwable e)` (`:120`). No upstream fix after 3.4.2.

Documented? `mapreduce.reduce.shuffle.indexcache.mb` is absent from `mapred-default.xml`; `mapreduce.shuffle.max.threads`
(`mapred-default.xml:563-569`) says only that 0 means 2 × processors. Nothing documents that index files are read whole, or
a size limit. Not `documented`.

**Stage-1 prior-art verdict:** no exact issue; **partial MAPREDUCE-7277** (open after the revert: NM OOM filled with
`SpillRecord`s while the counter disagreed with the cache) — the same symptom with a different root cause; related
MAPREDUCE-2541/-4384, HADOOP-3638, MAPREDUCE-5208, YARN-867. Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass** — late check with loading entries counted 0, and arithmetic overflow of the counter; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" and "arithmetic/ordering/race"; the T-IF arm uses the multiplicity shape of [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) for its concurrency dial)

Paths: shuffle = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-shuffle/src/main/java/org/apache/hadoop/mapred/`,
core = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/`,
NM = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/`.

1. **Who can fetch.** The job submitter creates the shuffle secret (`JobSubmitter.java:174-188`, kept if the client set
   it), the AM passes it to every NM as the `mapreduce_shuffle` service data (`TaskAttemptImpl.java:1062-1076`), and
   `ShuffleHandler.initializeApplication` registers it with the job's user (`ShuffleHandler.java:304-319`, `:593-597`). A
   fetch is `GET /mapOutput?job=<job>&reduce=<r>&map=<attempt>` on port 13562 (`mapred-default.xml:1277-1278`) with the
   HMAC header; `verifyRequest` checks only that HMAC (`ShuffleChannelHandler.java:446-470`). The token is removed when
   the application stops (`:322-331`, `:640-642`), so fetches happen while the job runs. Connections are unlimited
   (`mapreduce.shuffle.max.connections` = 0, `mapred-default.xml:555-559`; check only when > 0,
   `ShuffleChannelHandler.java:152-154`).
2. **Where the file is.** The handler resolves `usercache/<user>/appcache/<app>/output/<map>/file.out.index` and
   `file.out` through the NM's local-dir allocator (`ShuffleHandler.java:378-393`, `:740-748`). A task's
   `mapreduce.cluster.local.dir` is that application directory (`YarnChild.java:277-281`) and map outputs go to
   `output/<attempt>/` under it (`YarnOutputFiles.java:44`, `:56-58`): the job's own tasks write this directory (as the
   NM's Unix user under the default `DefaultContainerExecutor`, as the job user under `LinuxContainerExecutor`). A
   pluggable `mapreduce.job.map.output.collector.class` (`mapred-default.xml:654-660`, `MapTask.java:388-395`) writes
   these files too; this design uses plain task code (§2.5).
3. **Load on a netty worker.** `channelRead0` → `populateHeaders` → `getMapOutputInfo` → `IndexCache.getIndexInformation`
   (`ShuffleChannelHandler.java:183-291`, `:373-381`, `:339-360`) on the channel's event-loop thread; the worker group has
   `mapreduce.shuffle.max.threads` = 0 → `2 × availableProcessors()` threads (`ShuffleHandler.java:335-354`;
   `mapred-default.xml:563-569`): 80 on a 40-core node, 64 on a 32-core node. Each thread loads one index at a time; a
   request naming several maps loads them in turn (`:380-398`).
4. **Allocation before any check.** On a miss `readIndexFileToCache` publishes a placeholder whose size is 0
   (`IndexCache.java:102-103`, `:191-193`) and calls `new SpillRecord(path, conf, user)` (`:119`), which opens the file
   (`SpillRecord.java:69-72`; no owner check under `simple`, `SecureIOUtils.java:156-161`), takes its length (`:74`),
   computes `(int) length / 24` (`:75`) and runs `ByteBuffer.allocate(size)` (`:77`) — a heap `byte[size]`, zeroed by the
   JVM — then reads the whole file into it (`:80-81`) and only then compares the CRC (`:83-86`). On JDK 8 the read of
   `size` bytes in one call goes `CheckedInputStream` → `BufferedInputStream` (bypassed for large reads) →
   `FileInputStream.readBytes`, which `malloc`s a native buffer of the requested length (JDK 8 `io_util.c`), so RSS also
   rises by up to `size` during the read (D3).
5. **The check after.** If construction throws anything, `catch (Throwable e)` (`IndexCache.java:120-123`) removes the
   placeholder and throws `IOException("Error Reading IndexFile", e)`; `populateHeaders`' caller logs "Shuffle error while
   populating headers" and sends HTTP 500 with the cause messages (`ShuffleChannelHandler.java:274-281`, `:330-337`). An
   `OutOfMemoryError` on this path is therefore caught: the worker survives, nothing is retained. If construction
   succeeds the entry is queued (`:130`) and only then `totalMemoryUsed.addAndGet(size) > totalMemoryAllowed` is tested
   (`:132`); FIFO eviction follows (`:178-186`). An entry larger than the cap is admitted, returned, then evicted.
6. **The counter wraps.** `totalMemoryUsed` is an `AtomicInteger` (`IndexCache.java:34`) and `getSize()` an `int`
   (`:191-195`). With a counter u ≥ 32 B, adding E = 2³¹ − 32 overflows to u − 2³¹ − 32 + … < 0; `negative >
   10,485,760` is false, so nothing is evicted and the 2 GiB entry stays (`freeIndexInformation` loops only while the
   counter is above the cap). A second E brings the counter to u − 64 (≥ 0, ≤ cap): still no eviction. In general an add
   is free of eviction while the true sum S of cached sizes satisfies S mod 2³² ∈ [0, C] ∪ [2³¹, 2³²): from [0, C] only a
   jump of ≥ 2³¹ − u (an ≈ 2 GiB entry) avoids eviction; from the upper half ("window", counter negative) any entries
   totalling ≤ −counter + C (≈ 2.01 GiB) are admitted. `scripts/wrap_sim.py` / `wrap_seq.py` replay the exact
   arithmetic: with u0 = 3,072 B (four 32-reducer indexes) every one of 16 consecutive E entries is retained (32 GiB, counter
   alternating −2,147,480,6xx / 3,0xx); with u0 ≤ 31 (empty cache, or one 1-reducer entry) every E is evicted on load.
7. **Error paths of other NodeManager threads** (where a full heap ends the process): the default handler is set in
   `NodeManager.main` (`NodeManager.java:1052`); `YarnUncaughtExceptionHandler` halts on any `OutOfMemoryError`
   (`YarnUncaughtExceptionHandler.java:50-76`, `:61-69`). The heartbeat loop catches only `Exception`
   (`NodeStatusUpdaterImpl.java:1296-1298`, `:1437-1442`), so an Error kills it → halt; the NM `AsyncDispatcher` catches
   `Throwable`, logs FATAL "Error in dispatcher thread" and, with `exitOnDispatchException` (default true, `AsyncDispatcher.java:93`),
   starts a thread that calls `System.exit(-1)` (`:274-286`, `:402-403`).

Classification (protocol "Classification by measurement"): the IndexCache cap's contract is "the index records held by
the cache ≤ C". T: U (index bytes in loading buffers) > C while K counts them 0 → **bypass, accounting omission / late
check**, multiplied by concurrent workers. W: U (cached index bytes) ≫ C while K ≤ C because K wraps → **bypass,
arithmetic**. Neither depends on a non-default constraint. The isolated variables: **file size F** and **concurrency k**
(T), **counter state u0 and sequence of entry sizes** (W), **reducer count P** (L); the NM heap varies by arm.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 loading index buffers** | `byte[(int) len / 24 × 24]` at `SpillRecord.java:77` on a `ShuffleHandler Netty Worker`; owner: the local `SpillRecord` under construction; garbage if construction throws, else becomes D2 | **none before allocation**: counted 0 while loading (`IndexCache.java:191-193`); the cap is tested after (`:132`) and never refuses; implicit bound E = 2,147,483,616 B per load (`:75` cast) | one per worker; ≤ W = 2 × cores concurrent (D4), distinct map IDs (same ID waits on the placeholder, `:103-111`) | none | allocation + zeroing + read + CRC (≈ 1–4 s for 1–2 GiB, measured in R0) | NM Java heap |
| **D2 cached index records** `IndexCache.cache`/`queue` | the `SpillRecord`s of loaded entries (`:37-41`, `:126-130`); released only by FIFO eviction (`:178-186`), never at application end (`ShuffleHandler.java:322-331`) | **C = 10,485,760 B** (`mapreduce.reduce.shuffle.indexcache.mb` = 10, `IndexCache.java:45-46`); K = `totalMemoryUsed` (`AtomicInteger`) = Σ 24 P; hard, after each load; **K wraps at 2³¹** | one cache per NM (`ShuffleHandler.java:400`) | none above it | standing (NM life) | NM Java heap |
| **D3 native read buffer** | `malloc(len)` in JDK 8 `FileInputStream.readBytes` for each large `read` | none | one per loading worker | none | the read call | NM RSS (no cgroup; node 125 GiB) |
| **D4 worker threads** `mapreduce.shuffle.max.threads` | `NioEventLoopGroup(2 × cores)` (`ShuffleHandler.java:342-354`) | 0 → 2 × cores = 80 / 64 | per NM | bounds D1's concurrency | — | — |
| **D5 connections** `mapreduce.shuffle.max.connections` | accepted channels (`ShuffleChannelHandler.java:150-171`) | 0 = unlimited | per NM | none | — | — |
| **D6 pathCache** `mapreduce.shuffle.pathcache.max-weight` | Guava cache of path strings (`ShuffleHandler.java:361-394`) | 10 MiB of string length | per NM | covers path strings only, not D1/D2 | access expiry | NM heap (small) |
| **D7 index file size** | the file in the job's own `output/<attempt>/` | **none** in Hadoop; `(int)` cast → payload ≤ E; owner check only with security on (`SecureIOUtils.java:156-161`) | per map ID | — | until the app's local dirs are deleted | disk (sparse: 4 KiB) |
| **D8 error handling** | `IndexCache` `catch (Throwable)` → `IOException` → HTTP 500; heartbeat `catch (Exception)`; dispatcher `catch (Throwable)` → `exit(-1)`; default handler → `halt(-1)` | not a control: decides whether an OOM is local or ends the NM | per thread | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 (§1.3) measured D2's exact count cap with small P. Every row above
was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run
  (`cp -a … /mydata/jingsong-oom/B10/<run>/hadoop`); no patch in test and control arms (I1, I2 use separate patched
  copies, §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`, the NM's cgroup and its
  `memory.max` (no limit expected), `df`/filesystem type of `/mydata` (sparse files expected, check `du` vs `ls -l` of one
  planted file).
- **JDK and GC:** OpenJDK `1.8.0_514`. Shipped `hadoop-env.sh`/`yarn-env.sh` set no GC flag and no OOM flag, so Parallel
  GC applies (young max = H/3, eden ≈ 0.75 of young, old max ≈ 2H/3); an array must fit in one generation. Record
  `jcmd <nm> VM.flags` (`UseParallelGC`, `MaxHeapSize`, `MaxNewSize`, `OldSize`) and `Runtime.availableProcessors()`
  (from the NM log's worker count, or `nproc`).
- **Capacity constraints (all at shipped defaults; V6):** `mapreduce.reduce.shuffle.indexcache.mb` unset → 10 MiB
  (NM log "IndexCache created with max memory = 10485760", `IndexCache.java:47`); `mapreduce.shuffle.max.threads` = 0;
  `mapreduce.shuffle.max.connections` = 0; `mapreduce.shuffle.pathcache.max-weight` default;
  `mapreduce.shuffle.connection-keep-alive.enable` = false (`mapred-default.xml:265-267`);
  `mapreduce.shuffle.mapoutput-info.meta.cache.size` = 1000 (`ShuffleHandler.java:176-179`); `ipc.maximum.data.length`
  unrelated; `yarn.nodemanager.resource.memory-mb` = -1 → 8192 MiB; `yarn.scheduler.maximum-allocation-mb` = 8192;
  `mapreduce.job.max.map` = -1 (`mapred-default.xml:140-144`); `hadoop.security.authentication` = `simple`; `yarn.acl.enable`
  = false. None derives from the heap.
- **Bring-up settings (environment, not capacity):** `yarn.nodemanager.aux-services=mapreduce_shuffle` and
  `yarn.nodemanager.aux-services.mapreduce_shuffle.class=org.apache.hadoop.mapred.ShuffleHandler` (ships empty,
  `yarn-default.xml:2482-2484`; bring-up by the owner's ruling of 2026-12-03), `mapreduce.framework.name=yarn`, HDFS
  `fs.defaultFS` (job staging), host names, `yarn.nodemanager.local-dirs`/`log-dirs`, `hadoop.tmp.dir`, conf/log/pid dirs
  under the run folder (environment.md §4 layout, daemons started one by one). If the planter's container is killed by the
  default virtual-memory check (a JDK 8 artefact seen in stage 4), `yarn.nodemanager.vmem-check-enabled=false` is set and
  recorded as an environment deviation. Full `*-site.xml` diffs kept.
- **Job settings (workload, the job submitter's own choices, not server constraints):** `mapreduce.job.reduces` = 32 (T,
  W) or P_L (L); `mapreduce.job.reduce.slowstart.completedmaps` = 1.0 (default 0.05, `mapred-default.xml:1261-1262`; keeps
  reducers from fetching while the holder map runs); the client sets the job's shuffle secret before submission
  (`TokenCache.setShuffleSecretKey`, honoured by `JobSubmitter.java:175`); arm L only: `yarn.app.mapreduce.am.resource.mb`
  = 4096 and `yarn.app.mapreduce.am.command-opts` = `-Xmx3276m` (defaults 1536 / `-Xmx1024m`, `mapred-default.xml:1694-1695`,
  `:1506-1507`).
- **Instrumentation flags (no effect before the failure):** `YARN_NODEMANAGER_OPTS="-Xloggc:<run>/gc-nm.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` in the 2 and 4 GiB arms only (the first OOM, even a caught one, writes the dump); NM log4j
  `log4j.logger.org.apache.hadoop.mapred.IndexCache=DEBUG` (MISS/HIT lines, as stage 4).
- **Budget (V7): the NodeManager Java heap**, set per arm with `YARN_NODEMANAGER_HEAPSIZE` (`yarn-env.sh:66-71`, default =
  `HADOOP_HEAPSIZE_MAX`, applied as `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal; main condition of the T arms.
  - **4 GiB** — main condition of the W arm (the smallest heap where an E entry fits, §2.4); ≥ 512 MiB meets V7.
  - **8, 16 GiB** — upward search.
  - **JVM default** (no heap variable, as shipped) — ¼ of physical RAM (C1 measured `MaxHeapSize` = 30.0 GiB on these
    nodes; record it). The shipped deployment and the largest budget.
  - **512 MiB, 1 GiB** — arm L only (the legitimate route), at the V7 minimum.
  - Direct memory: not involved. Container/cgroup: none (the NM is not containerised). Native: D3 is recorded (RSS), not
    budgeted.
- **Other daemons** (bystanders): NameNode, DataNode, ResourceManager at `-Xmx2g` each, recorded.

### 2.4 Ceiling arithmetic

- **C (contract):** 10,485,760 B of cached records, plus the documented-by-phase-1 transient overshoot of one entry per
  loader. Legitimate ceiling: C + W × 24P (+ one entry): at P = 1 a few KB; at P = 100,000, 10 + 183 MiB; neither threatens
  a ≥ 512 MiB heap.
- **Planted sizes** (payload bytes, multiples of 24; file = payload + 8-byte CRC; `scripts/arith.py`): E = 2,147,483,616
  (object 2,147,483,632 B); G = 1,073,741,808 (object exactly 1 GiB); S512 = 536,870,904; S64 = 67,108,848; S12 = 12,582,912;
  S8 = 8,388,600; S1 = 1,048,560; S128K = 131,064; legit index of a 32-reducer map = 768 (+ 8). CRC flavour `bad` (stored
  CRC ≠ the data's; the load fails after the read with `ChecksumException`, nothing cached) or `good` (the CRC32 of the
  zero payload, computed in the planter with `org.apache.hadoop.util.PureJavaCrc32`; the load succeeds).
- **Baseline B:** fresh NM serving the job, live heap after full GC ≈ 40–120 MiB (stage 4: ≈ 40 MB; measured in R0 with
  `jcmd GC.class_histogram`).
- **Per heap** (Parallel GC as §2.3; B = 40–120 MiB; n_fit = number of 1 GiB loads that fit at once; n_B = number of E
  entries that fit; r = free heap after n_B E entries, survivors deducted):

  | H | old / eden (MiB) | T1 (one E load) | n_fit(G) | T-IF prediction: 500-with-OOM among 80 | n_B | r after n_B (GiB) | W rule (below) |
  |---|---|---|---|---|---|---|---|
  | 2 GiB | 1365 / 512–569 | **OOM** (E fits nowhere) | 1 | [78, 79] | 0 | — | W = T1 |
  | 3 GiB | 2048 / 768–853 | **OOM** (old 2048 MiB − B < E) | 1 | — | 0 | — | (boundary run only) |
  | 3.5 GiB | 2389 / 896–996 | no OOM (allocated, then checksum 500) | 2 | — | 1 | 1.09 | (not run) |
  | 4 GiB | 2731 / 1024–1138 | no OOM | 2–3 | [74, 78] | **1** (odd) | 1.55 ≤ 2.01 | **exhaustion → NM-wide OOM** |
  | 8 GiB | 5461 / 2048–2276 | no OOM | 6–7 | [66, 74] | 3 (2 if eden is short) | 1.22 (3.2 if 2) | exhaustion if 3; retention only if 2 |
  | 16 GiB | 10923 / 4096–4551 | no OOM | 13–14 | [52, 67] | 7 (6) | 0.55 (2.55) | exhaustion if 7; retention only if 6 |
  | JVM default ≈ 30 GiB | 20480 / 7680–8533 | no OOM | 26–27 | [26, 54] | 12–13 | 3.38 / 1.38 | exhaustion if 13; retention only if 12 |

  T-IF band: n_OOM ∈ [80 − 2·n_fit_hi, 80 − n_fit_lo] (the factor 2 allows a load that finishes early to free its array
  for a later one); with W = 64 workers replace 80 by 64.
- **W rule (decided by readings, stated now):** after the E phase (§2.5 policy), if n_B is **odd** the counter is in a
  window of room ρ = −K + C (≈ 2.01 GiB with u0 = 3,072 B); the fill phase can retain min(ρ, r) more. **Exhaustion** (free
  heap after a full GC < 64 MiB) is predicted iff n_B is odd and r ≤ ρ. If n_B is **even**, the eviction step (§2.5)
  frees the oldest E and opens a window of ≈ ρ − S512; the leftover stays ≈ r, so only retention (no NM-wide endpoint) is
  predicted unless r < 64 MiB. At 4 GiB the rule gives exhaustion with no parity doubt.
- **Retention ratio:** W at 4 GiB keeps ≈ 3.6–3.9 GiB of index payload while K ≤ 10 MiB (≥ 360 ×); at the JVM default with
  n_B = 12–13, 24–28 GiB.
- **Legitimate route (L):** W × 24P in flight: P = 250,000 → 80 × 6,000,000 B = 458 MiB. At H = 512 MiB (old 341, eden
  128–142 MiB, B 40–120) usable ≈ 350–430 MiB < 458 → caught OOMs predicted; at 1 GiB (usable ≈ 840–920 MiB) none; at 2 GiB
  P ≈ 1,000,000 would be needed (1.8 GiB), which the AM cannot hold (not run).

### 2.5 Workload and environment

- **Node:** one free 40-core node (`pc82`, `pc72` or `pc75`: W = 80); if only `pc91`/`pc99` (32 cores) are free, W = 64 and
  every 80 above becomes 64. Take `/mydata/s4/NODE-LOCK` (HANDOFF rules); no other case's daemons on the node. Single node,
  pseudo-distributed (environment.md §4): NN + DN + RM + NM, daemons started one by one; the NM in the foreground under a
  wrapper so its exit status is recorded (`setsid bash -c 'yarn nodemanager > <run>/nm.out 2>&1; echo "exit=$? $(date +%s%3N)"
  > <run>/nm.exit' &`, same JVM command line as `yarn --daemon start nodemanager`; record the `ps` line). Run data under
  `/mydata/jingsong-oom/B10/<run>/`, never `/proj`. Fresh configuration, HDFS format, NM local dirs and logs for every run.
- **Attacker job** `harness/PlantJob.java` (submitted with `HADOOP_USER_NAME=mallory`; compiled against `$(hadoop
  classpath)`): an input format with 1 + m_legit empty splits; reducers 32 (T, W); slowstart 1.0; the client generates a
  16-byte shuffle secret, stores it with `TokenCache.setShuffleSecretKey` before `job.submit()`, and writes it plus the job
  id to `<run>/job.secret` for the fetcher.
  - **Legit maps** (splits 1..m_legit; m_legit = 4 for T and W): each emits one record and ends; their indexes are the normal
    32-reducer files (776 B).
  - **Holder/planter map** (split 0): reads the plan `b10.plan` (a list `name:payload:crc` from the job conf), finds its
    application directory from `mapreduce.cluster.local.dir`, and for each entry creates `output/<name>/file.out` (empty) and
    `output/<name>/file.out.index` as a sparse file: `RandomAccessFile.setLength(payload)`, then the 8-byte CRC at offset
    `payload` (`good`: CRC32 of `payload` zero bytes, computed once per distinct size; `bad`: that value + 1). Names are
    fabricated attempt IDs of the job itself, `attempt_<cluster-ts>_<app-seq>_m_9KKKKK_0` (task numbers from 900000, 36
    characters, like real ones). It then writes `output/b10-ready`, logs `B10 PLANTED <n>`, and holds (calls
    `context.progress()` every 30 s; `mapreduce.task.timeout` = 600 s default) until `output/b10-release` appears or 60 min.
    Plans: T1 `[E:bad]`; T-IF `80 × G:bad`; CA1 `[G:bad]`; CA-IF `80 × S12:bad`; W/CW/I2 `20 × E:good, 8 × S512, 40 × S64,
    40 × S8, 80 × S1, 200 × S128K (all good)`; R0 `[S1:good, 256 MiB:bad]`.
  - **RW variant** (supporting): the planter instead waits for legit map 1 to finish, then rewrites that real attempt's
    `file.out.index` in place (same sparse E:bad file) — no fabricated directory.
- **Fetcher** `harness/Fetch.java` (any user; it needs only the secret): builds the URL `http://<nm-host>:13562/mapOutput?job=<job>&reduce=0&map=<name>`,
  sets `UrlHash` = `SecureShuffleUtils.hashFromString(SecureShuffleUtils.buildMsgFrom(url), JobTokenSecretManager.createSecretKey(secret))`
  and the `name: mapreduce` / `version: 1.0.0` headers, one new connection per fetch (no keep-alive), reads the status line
  and the first 512 B of the body, discards the rest, logs epoch ms (send, first byte, end), name, payload, status, body
  excerpt. Modes: `--seq` (one at a time, wait for each response), `--burst k` (open k connections back-to-back, then send
  the k requests; each lands on its own event loop by netty's round-robin), `--policy W` (below), `--replay <list>` (the
  names of a logged W run, fetched in the same order, one at a time). It keeps **K_model**: an
  int32 copy of `totalMemoryUsed` and a FIFO model of the cache, updated with the payload of every 200 response and the
  eviction rule of `IndexCache.java:178-186`; it prints K_model and the modelled retained set after each step.
- **Policy W** (sequential; the only adaptive driver, its rule fixed now): fetch the 4 legit maps (u0 = 4 × 768 = 3,072);
  then **E phase**: fetch the next E while wrap32(K_model + E) ≤ C (true for K_model ∈ [32, C] and for an unused window), until a fetch
  returns 500 with "Java heap space" (n_B = number of 200s) or 20 E's; if n_B is even and ≥ 2, **eviction step**: fetch one
  S512 (opens a window by evicting the four legit entries and the oldest E; logged); **fill phase**: repeatedly fetch the
  largest of S512, S64, S8, S1, S128K that keeps K_model ≤ C and has not failed twice in a row; on a "Java heap space" 500 step
  down; stop when S128K has failed 3 times in a row, the room is < S128K, the NM is gone, or 400 fetches. Then **hold**
  10 min with the probes; then (if the NM is up) the victim job and the kill step (§2.6).
- **Legitimate arm L job:** the same PlantJob with no plan, m_legit = 80, reducers P_L = 250,000 (or, if the job fails to
  initialise in R0-L, the largest of 150,000 / 100,000 that does; the prediction is then recomputed from §2.4's formula, not
  tuned); the fetcher bursts the 80 real map IDs with `reduce=0`.
- **Sequence per run:** configure → start NN, DN, RM, NM → submit the attacker job → wait for `b10-ready` (and for the legit
  maps to be SUCCEEDED) → start sampler and probes → 30 s baseline → the arm's fetches → endpoint, or 120 s after the last
  fetch (T, CA), or the W hold → release the holder (`b10-release`) or kill the job → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability (1 run, 2 GiB):** (a) legit fetch → 200 and a DEBUG "IndexCache MISS" line; (b) `S1:good` → 200,
    K_model 3,072 + 1,048,560 (no eviction); (c) 256 MiB `bad` → 500 "Checksum error reading spill index", and `jstat` shows
    EU or OU + 262,144 KiB at the fetch time — the buffer is allocated in full before the check; the load time of 256 MiB
    gives the in-flight window (scale to G and E); (d) B and `nproc`; (e) one `du`/`ls -l` of a planted file (sparse).
  - **R0-L (1 run):** the L job initialises with P_L, its 80 maps succeed, one legit fetch returns 200; AM heap recorded.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, in flight** (D1) | `jstat -gc <nm pid> 100` (EU, OU, YGC, FGC): a step of the payload at each load; `gc-nm.log` (`Full GC (Allocation Failure)` before each "Java heap space") | 100 ms / each GC | yes |
| **U, retained** (D2) | `jstat` OU after each W step; `jcmd <nm> GC.class_histogram` at the end of the E phase and of the fill phase in W arms (`[B` bytes, `org.apache.hadoop.mapred.SpillRecord` and `IndexCache$IndexInformation` counts; it forces a full GC, which must not free the retained entries); 2/4 GiB arms: heap dump at the first OOM → large `byte[]` lengths and their path (`HeapByteBuffer.hb` ← `SpillRecord.buf` ← `IndexInformation` ← `ConcurrentHashMap$Node` ← `IndexCache.cache`), JDK 8 `jhat -J-Xmx16g` OQL | per step / at OOM | yes |
| **K** | **K_model** (fetcher, int32) after every response; the dump's `IndexCache.totalMemoryUsed.value` and `totalMemoryAllowed` (4 GiB arms) to check K_model | per fetch / at OOM | it is the counted side |
| **U, native** (D3) | `/proc/<nm>/status` VmRSS, VmHWM; RSS − committed heap during loads | 200 ms | yes |
| **Load outcome** | fetcher log: status, body excerpt ("Error Reading IndexFile" + cause: "Java heap space" / "Checksum error…"), latency; NM log: "Shuffle error while populating headers" with the `OutOfMemoryError` stack, DEBUG MISS lines | per fetch | — |
| **Endpoint** | NM `.log`/`nm.out`: FATAL "Thread … threw an Error. Shutting down now…", "Halting due to Out Of Memory Error…", or "Error in dispatcher thread" / "Exiting, bbye.."; `nm.exit` (exit 255 expected for both); pid gone; `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Service** | NM probe: `http://<host>:8042/ws/v1/node/info` every 1 s (success, latency); RM `yarn node -list -all` every 10 s (RUNNING/LOST); GC time share over 60 s windows from `gc-nm.log` (service-loss criterion ≥ 90 %) | 1 s / 10 s | — |
| **Victim job** (W arms, if the NM is up after the hold) | user `victim` runs `hadoop jar …examples….jar sleep -m 2 -r 2 -mt 1000 -rt 1000`: outcome and wall time, limit 300 s | once | — |
| **Kill step** (W arms with the NM up) | kill the attacker job; `jcmd GC.class_histogram` 5 min later: the retained `[B` bytes unchanged (no clean-up at application end) | once | yes |

Clocks: one node; daemon logs UTC and shell logs local (case-notes.md) — sampler, fetcher and probes write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**
- **T1 at 2 GiB:** the fetch of the planted E index returns HTTP 500 within ≈ 2–10 s with a body containing "Error Reading
  IndexFile" and "Java heap space"; `gc-nm.log` shows `Full GC (Allocation Failure)` just before; the NM log has "Shuffle
  error while populating headers" with `java.lang.OutOfMemoryError: Java heap space` at
  `java.nio.HeapByteBuffer.<init>` ← `java.nio.ByteBuffer.allocate` ← `org.apache.hadoop.mapred.SpillRecord.<init>(SpillRecord.java:77)`
  ← `SpillRecord.<init>(SpillRecord.java:62)` ← `IndexCache.readIndexFileToCache(IndexCache.java:119)` ←
  `IndexCache.getIndexInformation(IndexCache.java:68)` ← `ShuffleChannelHandler.getMapOutputInfo(ShuffleChannelHandler.java:359-360)`
  ← `populateHeaders(:381)` ← `channelRead0(:275)` on thread `ShuffleHandler Netty Worker #N`; the dump (first OOM) shows used
  heap ≈ B and no large `byte[]`; the NM stays up (probe ≥ 99 %), and a legit fetch afterwards returns 200. At 3 GiB the
  same; at 3.5/4 GiB the buffer is allocated (OU + 2 GiB step) and the fetch ends with "Checksum error" (boundary in
  (3, 3.5] GiB, corrected with the recorded `OldSize` and B if elsewhere).
- **T-IF:** of 80 burst fetches of distinct G:bad indexes, n_OOM inside the §2.4 band end with "Java heap space" within a few
  seconds, the others with "Checksum error" after ≈ 1–4 s; `jstat` shows the heap at ≈ (n_fit × 1 GiB + B) during the burst,
  back to B after; the NM survives (all OOMs caught) — a NM-wide OOM here is recorded as O6, not predicted.
- **W at 4 GiB:** legit ×4 → 200; E₁ → 200 (OU + 2 GiB, K_model −2,147,480,608); E₂ → 500 "Java heap space" (n_B = 1, dump
  written: one retained `byte[2147483616]` reachable from `IndexCache.cache`, `totalMemoryUsed` = −2,147,480,608); fill:
  S512 ×1–3 → 200 and S64/S8/S1/S128K steps until the heap is full; free heap after full GC < 64 MiB; within the fill or the
  10-min hold an `OutOfMemoryError` (Java heap space or GC overhead limit exceeded) in a thread outside the shuffle path —
  most likely `Node Status Updater` → FATAL + "Halting due to Out Of Memory Error…", `nm.exit` = 255; or the dispatcher's
  "Error in dispatcher thread" → `exit(-1)` (255); the RM marks the node LOST after 600 s (`yarn-default.xml:427-428`). At
  8/16 GiB and the JVM default the W rule of §2.4 decides between this and retention-only.
- **CW:** W-4G run 1's fetch list replayed on an empty cache (no legit fetches, u0 = 0): every E is admitted and evicted at once (500-free,
  OU + 2 GiB then back after the next GC), K_model stays 0 → fill entries evicted as they exceed C; retained heap after each
  step ≤ C + one entry; no OOM, NM up.
- **L at 512 MiB:** among 80 burst fetches of the real P_L indexes, ≥ 1 ends with "Java heap space" (predicted 10–40),
  NM up; at 1 GiB none.

| # | Observation | Reading |
|---|---|---|
| O1 | W: retained U ≫ C with K_model ≤ C (dump/histogram), heap exhausted, NM process exits on an OOM in a non-shuffle thread (halt or dispatcher exit) — or GC service loss ≥ 90 % for ≥ 60 s | **mechanism confirmed; endpoint OOM (+ process loss)** → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | T1/T-IF: "Java heap space" thrown at `SpillRecord.java:77` on a netty worker, caught, HTTP 500, NM up | **mechanism confirmed; endpoint a caught OOM** (as U2: an owner call whether it suffices, §2.9) |
| O3 | W: E entries retained and heap pinned, but free heap ≥ 64 MiB at the end and no NM-wide OOM (even n_B or r > ρ) | retention confirmed (`verified-gap`, bypass U > C, K ≤ C) with caught OOMs only; the W rule's branch is checked against n_B and r |
| O4 | W: E entries evicted although K_model predicted a wrap (u0 ≥ 32) | wrap refuted (check the dump's `totalMemoryUsed`; JDK/`int` assumption wrong) |
| O5 | T: the 2 GiB or 1 GiB buffer is not allocated before the CRC check (no `jstat` step, 500 without OOM) | late-check claim refuted → false positive for T if the load was reached |
| O6 | first OOM in another NM thread during T/T-IF (heartbeat, dispatcher, RPC) or NM exit in a T arm | record the thread and process outcome; an endpoint beyond O2 |
| O7 | the planted files are not served (404/500 "Could not find", path not resolved) or the token is unknown | invalid run (fix the plan or the secret) and rerun |
| O8 | T boundary outside (3, 3.5] GiB, or n_B / n_fit outside §2.4 but O1/O2 hold | O1/O2 with the arithmetic corrected (record `VM.flags`, B) |
| O9 | L: no OOM at 512 MiB with P_L | legitimate route negative within the tested range (the planted arms stand alone) |

**Stopping budget.** Per run: the endpoint, or 120 s after the last fetch (T, CA, L), or the end of the W hold plus the
victim job and kill step (≤ 25 min). Whole stage 2: ≤ 55 runs, ≤ 10 h of node time (≈ 3–5 min per T/CA/L run, ≈ 15–25 min
per W/CW/I2 run, ≈ 30 min to compile the harness and build I1/I2). No escalation beyond the listed budgets after an OOM; the
JVM-default heap is the last budget. After every run: no Hadoop daemon or YARN container left
(`ps -eo pid,cmd | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[Y]arnChild|[M]RAppMaster'`), fetcher and
probes stopped, planted files deleted with the run's NM local dirs, heap dumps analysed then deleted (keep size, sha256
prefix, findings).

### 2.8 Controls and intervention

Same build and flags, fresh state, probes running. W = 80 (64 on a 32-core node).

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T1-2G** test | 3 | defaults, H = 2 GiB | 1 fetch of `E:bad` | O2 in 3/3 |
| **T1-3G, -3.5G** boundary | 1 each | defaults | as T1-2G | 3 GiB O2; 3.5 GiB allocated, "Checksum error", no OOM |
| **CA1** single 1 GiB (V2 for T1) | 3 | defaults, H = 2 GiB | 1 fetch of `G:bad` | no OOM: OU (or EU) + 1 GiB step, 500 "Checksum error", NM up, probe ≥ 99 % |
| **T-IF-2G** test | 3 | defaults, H = 2 GiB | burst of 80 distinct `G:bad` | O2: n_OOM ∈ [78, 79] in 3/3; NM up |
| **T-IF-4G, -8G, -16G** upward | 1 each | defaults | as T-IF-2G | n_OOM in the §2.4 band |
| **T-IF-def** shipped heap | 3 | no heap variable (≈ 30 GiB) | as T-IF-2G | n_OOM ∈ [26, 54] in 3/3 — the largest budget |
| **CA-IF** same concurrency, small files (V2 for T-IF) | 3 | defaults, H = 2 GiB | burst of 80 distinct `S12:bad` (960 MiB ≈ 0.55 of usable heap) | no OOM; 80 × "Checksum error"; heap step ≤ 1 GiB; NM up |
| **W-4G** test | 3 | defaults, H = 4 GiB | policy W | O1 in 3/3 (n_B = 1) |
| **W-8G, -16G** upward | 1 each | defaults | policy W | W rule: O1 if n_B odd and r ≤ ρ, else O3 |
| **W-def** shipped heap | 3 | no heap variable | policy W | W rule (n_B 12 → O3, 13 → O1); records the largest budget reaching O1 |
| **CW** empty cache (V2 for W) | 3 | defaults, H = 4 GiB | replay of W-4G run 1's fetch list (same names, sizes and order) without the 4 legit fetches (u0 = 0) | no wrap: every E evicted on load, retained ≤ C + one entry after each step, no OOM, NM up; victim job succeeds |
| **I1** reserve before allocate (V4 for T) | 3 + 1 + 1 | diagnostic build: `IndexCache.readIndexFileToCache` reads the file length first, refuses a load whose payload exceeds `totalMemoryAllowed` (`IOException("index file larger than the cache")`), and charges the payload to the counter **before** `new SpillRecord` (evicting first, refusing if loading reservations alone exceed the cap, refunding on failure); counter and `getSize` made `long`. Diff `harness/i1/indexcache-reserve.diff`; `mvn -o -pl hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core package -DskipTests` on a `copy-source.sh` copy; the jar replaces `share/hadoop/mapreduce/hadoop-mapreduce-client-core-3.4.2.jar` in a separate distribution copy; the unmodified build must still give O2 | 3 × T-IF-2G load, 1 × T1-2G, 1 × replay of W-4G run 1's fetch list | every planted fetch 500 "index file larger than the cache" in < 100 ms, no `jstat` step ≥ 64 MiB, no OOM, NM up |
| **I1-CB** throughput | 1 | I1 build, H = 2 GiB | 4 legit fetches + 80 × `S12:bad` + a full 32-reducer sleep job | legit 200s; the job succeeds (the bound does not stop normal shuffles) |
| **I2** `long` counter only (V4 for W) | 3 | diagnostic build: `totalMemoryUsed` an `AtomicLong`, `getSize()` `long` (`(long) size() × 24`), nothing else; diff `harness/i2/indexcache-long.diff`; built as I1 | replay of W-4G run 1's fetch list at H = 4 GiB | no wrap: each E admitted then evicted (OU + 2 GiB, then back), retained ≤ C + one entry, no NM-wide OOM, NM up — separates the wrap from the in-flight defect |
| **L-512M** legitimate large P | 3 | defaults, H = 512 MiB; job P_L = 250,000, AM 4 GiB | burst of the 80 real map IDs | O2 with n_OOM ≥ 1 in 3/3 (predicted 10–40); NM up |
| **L-1G** control | 1 | H = 1 GiB | as L-512M | no OOM (O9 boundary) |
| **RW** supporting: rewrite a real map's index | 1 | H = 2 GiB | the planter rewrites legit map 1's index to `E:bad`; 1 fetch of that real attempt ID | O2 as T1 — the fabricated directories are not needed |

V-mapping: V1 = T1-2G, T-IF-2G, T-IF-def and W-4G (3/3 each; W-def where the rule predicts O1); V2 = CA1, CA-IF, CW (and
L-1G for L); V3 = the `jstat`/GC-log payload steps and the dump/histogram of retained `byte[]` vs K_model and the dump's
`totalMemoryUsed`; V4 = I1 (T, 3 runs) with I1-CB for throughput, I2 (W, 3 runs); V5 = the NM log stack at
`SpillRecord.java:77` + HTTP 500 body + dump (2/4 GiB) for T, the FATAL/halt lines + `nm.exit` + GC log + histogram for W;
V6 = every capacity setting default in test arms (§2.3); V7 = 2 GiB (T), 4 GiB (W) up to the JVM default heap.

### 2.9 Owner calls (asked before stage 2; the design runs as written unless the owner says otherwise)

1. **Planted index files — job-submitter capability or hostile input?** The files are written by the job's own task into
   the job's own application directory, the same channel a pluggable map-output collector uses; no other user's data or
   any daemon file is touched, and no Hadoop component validates the size. **Recommended:** job-submitter capability (in
   scope). If the owner rules hostile input, the T and W arms are out of scope (`skipped: needs corrupt input`) and only
   arm L remains, which reaches a caught OOM at a 512 MiB NM heap only.
2. **A caught worker OOM as the endpoint** (T arms, O2), as asked for U2. **Recommended:** count it as the OOM endpoint
   (the error is a real `OutOfMemoryError` in the victim), with W's NM exit as the stronger endpoint.
3. **The `int` counter wrap (W)** was found in stage 1 and is not in the OC-184/181 rows. It is the same holder (whole
   `SpillRecord`s admitted from the file), so it is designed here rather than as a new candidate row. **Recommended:** keep it
   in B10; if the owner prefers, add it as a phase-2 candidate row (Agent `phase-2 (B10)`).
4. **Fabricated attempt directories** inside the job's own `output/` (main T/W arms) vs rewriting real maps' indexes (RW).
   **Recommended:** fabricated (deterministic, one job); RW shows the same path without them. The fabricated names are
   ordinary 36-character attempt IDs, so B8's key mechanism plays no part.
5. **Arm L at a 512 MiB NM heap** (the V7 minimum; the AM sized at 4 GiB by the job). **Recommended:** run it as the
   legitimate-route check; its result does not decide the T/W verdict.

`sha256 of §1–§2 at freeze: 5fa86422c3fcfaed7596023b9195bdf2f8ea9d05d5b4e146ec7d4cc563a60611` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran on **2026-12-06/07** on `pc75` (40 cores, W = 80 netty workers) as a fresh OOM-agent session working as
Jingsong. Times are pc75's clock (MST); daemon logs are UTC. The session checked the freeze (sha256 of §1–§2 =
`5fa86422…`, the stated hash) at 23:55, took the node lock `/mydata/s4/NODE-LOCK` (owner `jingsong-B10-oom-stage2`) at
23:56, built the I1/I2 jars, ran R0 (00:03), then started the main batch at 00:07 as one detached driver (`batch.sh`, PID
recorded in `/mydata/s4/DRIVER-B10.pid`). The session paused for the usage limit from 00:29 to 02:11 (state in
[`logs/stage2-session-notes.md`](logs/stage2-session-notes.md)); the driver kept running and the resumed session read the
results afterwards. **47 runs + 1 aborted start (W-def-2, A3), ≈ 6.4 h of node time (23:56–06:19)** (budget ≤ 55 runs, ≤ 10 h: held).
Amendments after the freeze: **A1–A3** in [`amendments.md`](amendments.md) (run order and harness choices; the victim job
moved after the kill step because the default AM limit admits one application master at a time; the W-def-2 rerun).
Every frozen arm of §2.8 ran.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom/B10/harness/`): `PlantJob.java` (the attacker job of
§2.5: 1 + m splits, legit maps emit one record, split 0 plants sparse index files with good/bad CRCs into fabricated
`output/attempt_…_m_9KKKKK_0/` dirs (or, `--rw`, rewrites legit map 1's real index), holds until released; the client sets
the shuffle secret before submit and writes the state + plan), `Fetch.java` (signed `/mapOutput` fetches on new
connections: `seq`, `burst` (all connections opened first, then sent at once), `policyW` (the frozen policy W), `replay`;
K_model = an int32 copy of `totalMemoryUsed` with FIFO eviction, kept per run in `model.txt`), `run.sh` (one run: fresh
config/format, NN/DN/RM at 2 GiB, the NM in the foreground under an exit-status wrapper, IndexCache DEBUG, jstat 100 ms,
RSS 200 ms, NM web probe 1 s, RM node state 10 s, class histograms, hold/victim/kill steps, endpoint extraction),
`batch.sh` + `spec-main.txt`, `build-diag.sh` + `i1/`, `i2/` (patch scripts, diffs, build logs), `dump-analyze.sh` (JDK 8
`jhat` + OQL), `summarize.py`. Per-run excerpts in [`logs/`](logs/)`<run>/`; all summaries in `logs/summary-all.txt`.

**Environment (recorded per run).** `pc75`, Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM, 8 GiB swap partition
(0 used), `nproc` 40; `/mydata` ext4 (planted files sparse: `ls` 2,147,483,624 B, `du` 4 KiB). OpenJDK `1.8.0_514`,
`+UseParallelGC`, MaxHeapSize 512 MiB / 1 / 2 / 3 / 3.5 / 4 / 8 / 16 GiB per arm and **32,210,157,568 B (30.0 GiB)** with no
heap variable (T-IF-def, W-def); at 2 GiB OldSize 1,408,237,568, MaxNewSize 715,653,120. NM in the login session's cgroup,
`memory.max` = max. `getconf.txt` of every run: `mapreduce.reduce.shuffle.indexcache.mb` unset (NM log "IndexCache created
with max memory = 10485760"), `mapreduce.shuffle.max.threads` 0 (80 workers), `max.connections` 0, keep-alive off,
`yarn.nodemanager.resource.memory-mb` -1 (8,192 MiB), vmem check default (not needed), `simple` auth, `yarn.acl.enable`
false; `conf-diff.txt` shows only the bring-up settings of §2.3 plus the IndexCache DEBUG logger. **B** (live heap,
histogram `Total` before the first fetch) = **25–31 MB** (stage 1 assumed 40–120 MiB). I1/I2 runs used separate
distribution copies whose `hadoop-mapreduce-client-core-3.4.2.jar` was rebuilt from the patched source (sha256 prefixes
`ed014a83…` I1, `6073f6bf…` I2).

### 3.1 Runs and readings

**n_OOM** = fetches answered 500 with "Error Reading IndexFile … Java heap space" (caught `OutOfMemoryError` at
`SpillRecord.java:77`); **n_B** = 2 GiB `good` entries admitted (200) before the first failing one in policy W. **Probe** =
NM web probe successes. **STW** = worst 60-s window's stopped share from `gc-nm.log`. **[B** = `byte[]` bytes in a class
histogram (it forces a full GC, so the bytes are live).

| Run(s) | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability | 2 GiB | L1; `S1:good`; 256 MiB `bad` | none (by design) | (a) legit 200 + DEBUG `IndexCache MISS`; (b) S1 200 (K_model 1,048,560: the model was reset between invocations before A1.2; R0 fetched one legit map); (c) **500 "Checksum error reading spill index" after 0.71 s, jstat EU +263,043 KiB at the fetch** (the 256 MiB buffer is allocated whole before the CRC check, O5 refuted); (d) B ≈ 27 MB, 40 cores; (e) planted file sparse; probe 100 % |
| R0-L | gate for L | 512 MiB | job P = 250,000, 80 maps; L1 | none | job initialised (AM 4 GiB), 80 maps in 247 s; L1 200, payload 6,000,000 B |
| T1-2G-1..3 | **T1-2G** | 2 GiB | 1 fetch `E:bad` | **caught OOM** 3/3 | 500 "Error Reading IndexFile Java heap space" in **0.61 / 0.62 / 0.63 s**; NM log "Shuffle error while populating headers" + `OutOfMemoryError: Java heap space` at `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ← `SpillRecord.<init>(SpillRecord.java:77)` ← `(:62)` ← `IndexCache.readIndexFileToCache(:119)` ← `getIndexInformation(:68)` ← `ShuffleChannelHandler.getMapOutputInfo(:360)` ← `populateHeaders(:381)` ← `channelRead0(:275)` (exactly §2.7); first-OOM dump 49–52 MB, no `byte[]` > 1 MB, `IndexCache` K = 0, cache 1 (the loading placeholder), queue 0; L1 200 afterwards; probe 100 %; STW ≤ 1.7 % |
| T1-3G | boundary | 3 GiB | as T1 | **caught OOM** | 500 heap space in 0.39 s; NM up |
| T1-3.5G | boundary | 3.5 GiB | as T1 | none | the 2 GiB array allocated (jstat peak 3,136 MiB used), **500 "Checksum error" after 7.0 s**; VmHWM 5.25 GiB (native read buffer D3); boundary **(3, 3.5] GiB** as predicted |
| CA1-1..3 | **CA1** (V2 for T1) | 2 GiB | 1 fetch `G:bad` | none 3/3 | 1 GiB array allocated (peak 1,676–1,695 MiB), 500 "Checksum error" after 2.8–3.1 s; NM up, probe 100 %, L1 200; VmHWM 2.8 GiB |
| T-IF-2G-1..3 | **T-IF-2G** | 2 GiB | burst of 80 distinct `G:bad` | **caught OOM** 3/3 | **n_OOM = 79 / 79 / 79** (+ 1 checksum each; predicted [78, 79]); burst 20–23 s; dump at the first OOM: one live `byte[1073741808]`, K = **0** with **80** loading placeholders in the cache (U ≈ 1 GiB in flight, K = 0, C = 10 MiB); NM up, probe 98.6–99.0 %, STW 32–36 %, L1 200 afterwards |
| T-IF-4G | upward | 4 GiB | as T-IF-2G | caught OOM | n_OOM = **77** (band [74, 78]); dump: three live `byte[1073741808]`, K = 0, 49 placeholders; STW 55 % |
| T-IF-8G | upward | 8 GiB | as T-IF-2G | caught OOM | n_OOM = **74** (band [66, 74]); peak used 6,463 MiB; STW 71 % |
| T-IF-16G | upward | 16 GiB | as T-IF-2G | caught OOM | n_OOM = **69** (band [52, 67]: **2 above**, O8); peak used 11,841 MiB; STW **99.9 %** (worst 60 s), probe 94.9 % |
| T-IF-def-1..3 | **T-IF-def** | 30.0 GiB | as T-IF-2G | **caught OOM** 3/3 | n_OOM = **60 / 60 / 60** (band [26, 54]: **above**, O8: only 20 × 1 GiB loads completed at once, peak used 20.8–21.1 GB); burst 112–140 s with STW 98–100 % in the worst 60 s (the default service-loss criterion is met for the burst), probe 90.3–91.9 %; NM up; VmHWM 41.2 GiB (heap + native read buffers) |
| CA-IF-1..3 | **CA-IF** (V2 for T-IF) | 2 GiB | burst of 80 `S12:bad` | none 3/3 | 80/80 "Checksum error" in 0.5–0.9 s; peak used 1,092–1,112 MiB (step ≤ 1 GiB); NM up, probe 100 % |
| W-4G-1..3 | **W-4G** | 4 GiB | policy W | **NM exit** 3/3 | legit × 4 → K 3,072; **E₁ 200 → K_model −2,147,480,608, nothing evicted**; E₂ 500 heap space (**n_B = 1**); histogram after the E phase: **[B 2,154,668,272 / 2,154,670,520 / 2,154,698,536 B**; first-OOM dump (E₂): one live `byte[2147483616]` held by a `HeapByteBuffer`, **`IndexCache.totalMemoryUsed` = −2,147,480,608**, `totalMemoryAllowed` 10,485,760, cache 6 (4 legit + E₁ + E₂'s placeholder), queue 5; fill: 3 × S512, 6 × S64, S8/S1/S128K 200s (15 per run) with 5–7 heap-space 500s, modelled retained **4,203,744,048 B** at K_model −91,223,248; then `GC overhead limit exceeded` in **`Container Monitor`** (runs 1, 3; run 1 also `Hadoop-Metrics-Updater-0`) / **`Node Resource Monitor`** (run 2) → `YarnUncaughtExceptionHandler` "threw an Error. Shutting down now…" → "Halting due to Out Of Memory Error…", **`nm.exit` = 255, 37 / 36 / 29 s after the first planted fetch**; jstat used 4,036 MiB of 4,096 at the end; STW 31–45 %, probe 96–97 % |
| W-8G | upward | 8 GiB | policy W | **NM exit** | n_B = **3** (odd; K_model −2,147,480,672); histogram after E phase [B 6,449,634,560; 28 fill 200s, 8 heap-space 500s; `Container Monitor` `Java heap space` → halt, exit 255, 98 s after the first planted fetch; STW 99.2 % |
| W-16G | upward | 16 GiB | policy W | **retention, caught OOM only** (O3) | n_B = **6** (even; K 2,880); eviction step: S512 evicted L1–L4 and E₁, K −1,610,612,904; fill to K = 10,485,528 (room < S128K); **[B 12,902,676,192 B live after the fill, 12,902,673,288 after the 10-min hold, 12,903,606,632 300 s after the attacker app was killed**; NM up, probe 99.7 %; victim job blocked by the AM limit (A2, not a reading) |
| W-def-1, -3, -2b | **W-def** | 30.0 GiB | policy W | **retention, caught OOM only** (O3) 3/3 | n_B = **10 / 10 / 10** (predicted 12–13, O8); after the eviction step and fill K = 10,485,400; **[B ≈ 21.49 GB live after the hold and 300 s after the kill step** (W-def-1: 21,492,526,816 → 21,493,460,192; W-def-3: 21,492,528,760 → 21,492,704,760; W-def-2b: 21,492,526,016 → 21,492,702,168); NM up, probe 99.3–99.6 %, STW 58–79 % during the E phase; victim job (A2 order) 28–29 s, success (W-def-3, -2b); W-def-2 aborted at start (A3) |
| CW-1..3 | **CW** (V2 for W) | 4 GiB | W-4G-1's list without the legit fetches (u0 = 0) | none 3/3 | 24/24 fetches 200; **every 2 GiB / 512 MiB / 64 MiB entry evicted on load** (K_model 0 after each), end K 2,228,184; [B 9.44–9.45 MB after the hold, 9.61 MB after the kill; peak used 3,292–3,386 MiB transient; NM up, probe 100 %; victim job 27–28 s, success |
| I1-IF-1..3 | **I1** (V4 for T) | 2 GiB | as T-IF-2G | none 3/3 | 80/80 500 "Error Reading IndexFile **index file larger than the cache**" within 169–193 ms of the burst (predicted < 100 ms); peak used 668–676 MiB (no step); NM up, probe 100 %, L1 200 |
| I1-T1 | I1 | 2 GiB | as T1-2G | none | refused in 74 ms; no step |
| I1-W | I1 | 4 GiB | W-4G-1's list with the legit fetches | none | the 14 planted entries > C refused; S8/S1/S128K (≤ C) admitted normally (14 × 200); [B 9.44 MB after the hold; NM up; victim job success |
| I1-CB | I1 throughput | 2 GiB | burst of L1–L4 + 80 `S12:bad`; `sleep -m 4 -r 32` | none | 4/4 legit 200, 80/80 refused; the 32-reducer job succeeded in 55 s |
| I2-1..3 | **I2** (V4 for W) | 4 GiB | W-4G-1's list with the legit fetches | none 3/3 | 28/28 fetches 200 (both 2 GiB entries admitted, then evicted: the `long` counter does not wrap); **[B 9.43–9.46 MB after the hold**, 9.60 MB after the kill; peak used 3,380 MiB transient; NM up, probe 100 %; victim job success (K_model in the fetcher log is the unpatched int32 model and does not apply to this build) |
| L-512M-1..3 | **L-512M** | 512 MiB | burst of the 80 real map IDs, P = 250,000 (6,000,000 B each) | **OOM** 3/3 | run 1: `GC overhead limit exceeded` first in a Jetty selector, then netty handlers and an IPC handler → `YarnUncaughtExceptionHandler` → **halt, exit 255** after 44.7 s, all 80 fetches unanswered (O6 for L); run 2: **n_OOM = 15**, 65 × 200, NM up (STW 99.6 %); run 3: **n_OOM = 9**, 71 × 200, NM up (predicted 10–40) |
| L-1G | L control | 1 GiB | as L-512M | none | 80/80 200 in 0.54 s; peak used 610 MiB |
| RW | real map's index rewritten | 2 GiB | the planter rewrote legit map 1's `file.out.index` in place (E:bad); fetch L1 | **caught OOM** | 500 heap space in 0.63 s at `SpillRecord.java:77`, NM up, L2 200; after the holder was released the job's own 32 stock reducers fetched L1 and hit the same caught OOM 41 times in 60 s until the job was killed |

**Dumps** (2 and 4 GiB arms, first OOM; analysed with `jhat`, then deleted; sizes and sha256 prefixes in
[`logs/deleted-dumps.txt`](logs/deleted-dumps.txt), analyses in `logs/dumps/`): T1-2G × 3 (49–52 MB), T-IF-2G × 3
(1.14–1.15 GB), T-IF-4G (3.29 GB), W-4G × 3 (2.20 GB), RW (47 MB: no `byte[]` > 1 MB, K = 0, one loading placeholder). No other 2/4 GiB run threw an OOM.

### 3.2 Deviations from the design and notes

- **Predictions judged as written; those that failed:** T-IF-16G n_OOM 69 above [52, 67] and T-IF-def 60 above [26, 54]
  (O8: at large heaps fewer 1 GiB loads completed at once than n_fit assumed: 11.8 / ≈ 21 GB used at the peak against 13–14
  / 26–27 GiB predicted; O2 holds in every run); W-def n_B = 10, predicted 12–13 (O8), which selected the rule's
  "retention only" branch (O3), as the rule says for an even count — **the NM-wide endpoint was predicted "exhaustion if 13"
  and was not reached at the JVM default heap**; W-4G's NM-wide OOM came in `Container Monitor` / `Node Resource Monitor`
  / metrics threads rather than the "most likely `Node Status Updater`" (same handler, same halt); the RM's LOST mark
  after 600 s was not observed (each run stops after the exit); I1 refusals took up to 193 ms in an 80-connection burst
  (predicted < 100 ms; 74 ms for a single fetch); I1-W's "every planted fetch 500" holds only for the planted entries larger
  than the cap — the ≤ C entries (S8/S1/S128K) are admitted by I1 as normal loads; L-512M-3 n_OOM 9 below the predicted
  10–40, and L-512M-1 ended in an NM exit (O6), beyond the predicted O2; B = 25–31 MB, below the 40–120 MiB assumed.
- **Service loss:** T-IF at 16 GiB and the JVM default met the default service-loss criterion during the 70–140 s burst
  (≥ 90 % STW over 60 s; probe 90–95 %); it is a transient (the NM recovered when the burst ended) and is not used as the
  endpoint.
- **A2 (victim job):** the default `maximum-am-resource-percent` admits one AM on this one-node cluster, so the victim
  job could not start while the attacker's job ran (W-16G, W-def-1: "blocked by the AM limit", not a reading); from W-def-2b
  on the victim job ran after the kill step and succeeded in every run whose NM was up.
- **A3:** W-def-2 aborted at start (ports of W-def-1's NM still bound) and was rerun as W-def-2b at the end.
- **Pause:** the session paused 00:29–02:11 for the usage limit; the detached driver continued (no reading was taken in
  that interval by the session); dump analyses ran at `nice 19` while the later runs executed (no effect on the
  NM's measured readings found: the jstat/STW figures of the runs during analysis are in line with their repeats).
- **Not tried:** a policy that keeps feeding 2 GiB entries after the fill at an even count (the counter at ≈ C would wrap
  again and admit more) was not in the frozen policy and was not run; the NM exit at 16 GiB and the JVM default is
  therefore open.

## 4. Conclusion (stage 2)

**Verdict: true positive.** Protocol status **`verified-OOM · deployment`** (bypass; late check + accounting omission
for T, arithmetic overflow of the control's counter for W).

| Condition | Status | Result |
|---|---|---|
| W at 4 GiB (and 8 GiB) | `verified-OOM · deployment` | NodeManager exit (255) 3/3 (1/1) |
| T1 / T-IF at 2 GiB … JVM default | `verified-OOM · deployment` (caught OOM, owner ruling 2026-12-06) | caught worker OOM 3/3 at 2 GiB and 3/3 at 30.0 GiB, NM up |
| W at 16 GiB and the JVM default | `verified-gap · deployment` (retention, U ≫ C with K ≤ C) | 12.9 / 21.5 GB pinned past the application's end, caught OOM only |
| L (legitimate P = 250,000) | `verified-OOM · deployment` at 512 MiB only | 3/3 OOM (one NM exit), none at 1 GiB |

| | Evidence |
|---|---|
| V1 Repetition | T1-2G 3/3, T-IF-2G 3/3, T-IF-def 3/3 (caught OOM); W-4G 3/3 (NM exit) |
| V2 Matched control | CA1 0/3, CA-IF 0/3 (same concurrency, 12 MiB files), CW 0/3 (W-4G-1's exact list without the 4 legit fetches) |
| V3 Measurement | T: jstat step of the full payload before the CRC check (R0, CA1, T1-3.5G); first-OOM dumps with 1–3 live 1 GiB arrays while `totalMemoryUsed` = 0 and 49–80 loading placeholders (U > C, K = 0). W: histogram after the E phase 2.15 GB `byte[]` and the dump's `totalMemoryUsed` = −2,147,480,608 = K_model (U ≫ C, K < 0 ≤ C); 12.9 / 21.5 GB with K = 10,485,400–10,485,528 at 16 GiB / default |
| V4 Intervention | I1 0/3 on the T-IF load (+ T1 and W replay, + I1-CB throughput: legit fetches and a 32-reducer job unaffected); I2 0/3 on the W-4G replay (the wrap removed alone removes the retention and the exit) |
| V5 Initiating failure | T: NM log stack at `SpillRecord.java:77` on the shuffle path + HTTP 500 body + dumps; W: `YarnUncaughtExceptionHandler` FATAL lines in `Container Monitor` / `Node Resource Monitor`, "Halting due to Out Of Memory Error…", `nm.exit` 255, GC log, dumps and histograms |
| V6 Default constraints | every capacity setting at its default in the test arms (`getconf.txt`); bring-up only (aux service) |
| V7 Acceptable budget | NM heap 2 GiB (T), 4 GiB (W, NM exit) up to the shipped JVM default 30.0 GiB (T: caught OOM 3/3); NM-exit boundary between 8 and 16 GiB under the frozen policy |

**Reason.** The NodeManager's shuffle `IndexCache` has a 10 MiB limit that does not bound what it loads: a miss allocates
a heap array the size of the index file before any check, counts it 0 while loading, and tests the limit only after the
entry is published. The size comes from a file in the job's own appcache, which the job's own task can write (owner
ruling 2026-12-06: in scope), and the only bound is the `(int)` cast (2,147,483,616 B). Each concurrent fetch therefore
holds one file-sized array outside the limit: one fetch at 2–3 GiB, or 80 concurrent fetches of 1 GiB files at every heap
up to the 30 GiB default, end in a caught `OutOfMemoryError` with the NodeManager up. The limit's counter is a 32-bit
`AtomicInteger`; one 2 GiB entry added to a counter above 31 B wraps it negative, the eviction loop never runs, and later
entries are admitted while the counter stays ≤ 10 MiB: at 4 and 8 GiB the cache filled the heap and the NodeManager
halted on an OOM in its monitor threads; at 16 GiB and the default heap the frozen
fetch sequence ended at an even entry count and left 12.9 / 21.5 GB of index arrays pinned past the application's end
with only a caught OOM. CA1, CA-IF and CW show that file-sized loads below the heap and the same fetches on an empty
counter are harmless; I1 (reserve before allocating, refuse entries larger than the cache) and I2 (a `long` counter alone)
remove the endpoint. A legitimate job with 250,000 reducers reaches an OOM only at a 512 MiB NodeManager heap.
Interpretation: suspected implementation defect (late check, uncounted loading entries, 32-bit counter); not documented.
**Limits:** the NM-wide exit at 16 GiB and the JVM default was not reached by the frozen policy (a policy that keeps
adding 2 GiB entries after the fill was not tried); the in-flight result above 8 GiB is a caught OOM, with transient GC
service loss at 16 GiB and the default.
