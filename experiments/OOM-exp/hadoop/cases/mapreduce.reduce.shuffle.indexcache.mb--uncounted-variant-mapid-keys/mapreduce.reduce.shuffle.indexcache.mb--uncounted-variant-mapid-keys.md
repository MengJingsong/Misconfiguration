# B8 — mapreduce.reduce.shuffle.indexcache.mb: the NodeManager's shuffle `IndexCache` charges 24 B per entry while each variant spelling of one map ID keeps a request-sized key (≈ 8.3 KB per entry, ≈ 3.4 GiB at the cap)  <!-- file: hadoop/cases/mapreduce.reduce.shuffle.indexcache.mb--uncounted-variant-mapid-keys/mapreduce.reduce.shuffle.indexcache.mb--uncounted-variant-mapid-keys.md -->

| Field | Value |
|---|---|
| Case ID | `B8` = `hadoop:B8` (B = bypass case: memory outside a control's protection, here an accounting mismatch; README "ID prefixes"; wave-1 number = triage rank 8) |
| From | `hadoop:OC-183` of the phase 1 OOM candidate list (triage rank 8 of 2026-12-03); duplicates `hadoop:OC-180`, `OC-182` (same holder with plain short keys; matched control CB here, §1.2). Not absorbed: `OC-184`/`OC-181` (index buffer under construction, a separate holder designed elsewhere) |
| Phase-1 case file | [`mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous.md) (Jingsong, order 44) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514`; netty 4.1.118.Final (`hadoop-project/pom.xml:145`) |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-183/`) |
| Stage 2 (verify) | fresh OOM-agent session working as Jingsong, 2026-12-06/07, `pc91` (20 runs, ≈ 5.9 h; no design amendment, notes N1–N7 in [`amendments.md`](amendments.md)) |
| Verdict | **true positive** — `verified-OOM · deployment` (NodeManager exits, `halt(-1)`; heap boundary (3, 3.5] GiB) |
| Client type | malicious — signed shuffle fetches whose map= ID is padded with // and ./ to 4,000 chars, each spelling a new cache entry; crafted padded IDs (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). Under the default `simple` auth a job
  submitter's signed fetches with 4,000-character variant spellings of its own map ID fill the NodeManager's shuffle
  `IndexCache` while its counter reads ≤ 6.0 MB of the 10 MiB limit. The NodeManager throws `OutOfMemoryError: GC
  overhead limit exceeded` (caught on netty workers and answered HTTP 500 in 4 of 5 runs, first there in 3) and then in
  the `Container Monitor` thread, where `YarnUncaughtExceptionHandler` calls `halt(-1)`: **the NodeManager exits (status 255) in 5/5 OOM
  runs** — k = 250,773 / 250,753 / 250,591 entries at 2 GiB (3/3), 123,592 at 1 GiB, 378,054 at 3 GiB, the cache holding
  95–97 % of the heap, 61–129 s into the attack. At 3.5 GiB, 4 GiB and the shipped JVM-default heap (30.0 GiB) the
  10 MiB limit's entry count (436,906) caps the cache at ≈ 3.65 GB pinned: no OOM (at 3.5 GiB 45 min of ≈ 100 % GC, the
  shuffle down to ≈ 90 req/s). **Heap boundary: (3, 3.5] GiB; the shipped default heap is out of reach.** Controls (short
  keys, one repeated key, 70 % of k) and the interventions (charge the whole entry; validate the map ID) removed the OOM in
  every run.
- **Hypothesis under test (stage 1):** the NodeManager's MapReduce shuffle service keeps one `IndexCache` for the
  whole process (`ShuffleHandler.java:400`). Its key is the raw `map=` value of the fetch URL
  (`ShuffleChannelHandler.java:206-207`, `:218`, `:359-360`); nothing checks that it is a well-formed attempt ID. The
  index file is found through `new Path(localDir, "…/output/" + key + "/file.out.index")`, and `Path` collapses `//` and
  drops `.` segments (`Path.java:258-266`, `:297-318`), so `attempt_X/./././…` and `attempt_X//…` reach the same file but
  are distinct cache entries. The cache's limit (`totalMemoryAllowed` = 10 MiB, logged as "max memory",
  `IndexCache.java:45-47`) charges only `24 × P` B per entry (`:132`, `:191-195`), never the key or the ≈ 249 B of
  per-entry objects. A job submitter, who holds the shuffle secret of its own job (`JobSubmitter.java:174-188`), sends
  distinct variant keys of L = 4,000 characters (the 4,096-byte HTTP initial line allows it) for its one map of a
  1-reducer job: each costs **e = 8,289 B** of NodeManager heap and is charged 24 B. The count cap admits 436,906
  entries: **U up to 3.37 GiB while the counter reads ≤ 10 MiB (345 ×)**. Entries outlive the application.
- **Predicted endpoint:** a Java-heap `OutOfMemoryError` in the NodeManager at accepted key k ∈ [160 k, 245 k] with a
  2 GiB NodeManager heap (k ∈ [74 k, 120 k] at 1 GiB, [246 k, 371 k] at 3 GiB), the cache holding ≥ 75 % of the heap;
  first in a `ShuffleHandler Netty Worker` (caught, HTTP 500) or in a NodeManager thread such as the heartbeat or
  container monitor (→ `YarnUncaughtExceptionHandler` → `halt(-1)`, the NodeManager exits). Above ≈ 3.5 GiB of heap the
  count cap holds the cache at ≈ 3.4 GiB and no OOM is predicted (the JVM-default heap of ≈ 30 GiB included).
- **Root cause claimed:** bypass — accounting mismatch (U > C, K ≤ C): a byte limit that counts the 24-B index records
  and not the entry that holds them, made request-controlled because the shuffle server keys the cache by an
  unvalidated, unnormalised string. Interpretation: suspected implementation defect (HADOOP-3638 sized the cache on
  24-B records; the per-entry key and object overhead were never charged).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-06)

> | OC-183 | 2026-11-29 | `mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous` | guided | IndexCache mapId key String (IndexCache.java:103,130), taken raw from the shuffle URL map= parameter (ShuffleChannelHandler.java:218,359-360) [details](runs/p1-hadoop-2026-11-24.md#oc-183) | CP-1, CP-13, CP-14 | open |

> | OC-180 | 2026-11-29 | `mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous` | autonomous | NodeManager ShuffleHandler IndexCache entries (IndexCache.cache/queue: mapId String + IndexInformation + SpillRecord + HeapByteBuffer + LongBuffer per cached map attempt) [details](runs/p1-hadoop-2026-11-24.md#oc-180) | — | duplicate of OC-183 (triage 2026-12-03; owner 2026-12-06) |

> | OC-182 | 2026-11-29 | `mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous` | guided | NodeManager shuffle IndexCache entries (IndexCache.cache/queue, MRc/IndexCache.java:37-41) — payload-only accounting, cache permanently full [details](runs/p1-hadoop-2026-11-24.md#oc-182) | CP-1, CP-8, CP-14 | duplicate of OC-183 (triage 2026-12-03; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-183`), in short: "Key never validated or counted; variant strings (trailing '/'
or './' segments) resolve to the same index file via the pathCache loader (ShuffleHandler.java:382-387) and Path
normalization (Path.java:297-318) but are distinct cache entries; only the job-token HMAC is checked
(ShuffleChannelHandler.java:446-470), held by the job's own user; key length bounded only by netty's 4096-byte initial
line (ShuffleChannelInitializer.java:58). Default 10 MiB cap, P=1 job: 436,906 entries x (~4000-char key ~8 KB char[] on
JDK 8 + ~370 B) ~3.6 GB of NM heap vs 10 MiB counted; entries outlive the app. Not run; normalization step read from
source." OC-180 (`#oc-180`) and OC-182 (`#oc-182`): the same cache with plain 37-character keys, "436,906 entries, about
160–195 MB of real NM heap … about 16–19× the cap", reached only after ≈ 437 k map attempts of 1-reducer jobs.

Triage (`runs/triage-2026-12-03.md`, rank 8): "default-reachable: yes, if the `mapreduce_shuffle` aux service is counted
as part of bringing MR up"; single node (NM + RM); daemon NM; lowest 3-b level "job submitter"; run "one small
1-reducer job, then a fetch loop with the job token. Under 1 h"; caveat "the path-normalization step comes from a source
reading only (not run)". Notes 2: the aux service ships empty. **Owner ruling 2026-12-03** (`node-requirements.md`): the
shuffle aux service counts as bring-up.

Checked against the source for this design (§2.1): the rows hold at 3.4.2, with five refinements. (1) **Normalisation,
verified by source:** `LocalDirsHandlerService.getPathToRead` builds `new Path(dir, pathStr)` (`:604-630`) →
`Path(String, String)` (`Path.java:118-120`) → `Path(String)` → `initialize` (`:258-266`): `normalizePath` replaces every
run of `/` with one (`:75`, `:299`) and `URI.normalize()` removes `.` segments (JDK `java.net.URI` contract, RFC 2396
§5.2 step 6); Hadoop's own tests pin both (`TestPath.java:127` `foo//bar` → `foo/bar`; `:227` `/foo/bar/./baz` →
`/foo/bar/baz`; `:232` `./foo/bar/baz` → `foo/bar/baz`). It was not executed in stage 1 (stage 1 runs nothing); stage 2's
R0 checks it first, with a fallback (§2.5). (2) **Key length:** netty's `HttpServerCodec()` limits the request line to
4,096 bytes (netty 4.1.118 `HttpServerCodec.java:60-61`, `HttpObjectDecoder.java:146`, check `:1186`); with the job ID,
`reduce=0` and `keepAlive=true` the line is 79 B + L, so **L = 4,000** fits (4,079 B). (3) **Per entry:** e = 2 L + 16
(`char[L]`) + 24 (`String`) + 249 (the stage-4 layout without its 37-character key) = **8,289 B**, the rows' "~8 KB + ~370 B".
(4) **Secret:** the shuffle secret is generated in the submitter's own JVM, so the job submitter needs no other access.
(5) **Liveness:** the job's token is removed at `stopApplication` (`ShuffleHandler.java:321-331` → `:639-651`), so new
keys are accepted only while the application runs; the cache itself is not touched then, so its entries stay.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-183` | `IndexCache` entries; distinct variant `map=` keys of one map, request-sized | yes, primary (T arms, controls, interventions) |
| `OC-180`, `OC-182` | same cache; plain 37-character keys, the payload-only charge | yes, as matched control **CB** (short distinct keys up to and past the count cap: U ≈ 196 MB ≈ 18.7 × C, predicted no OOM at 2 GiB) — the bypass gap without the key inflation |
| `OC-184`, `OC-181` | the index buffer allocated before the check while loading (`SpillRecord.java:74-77`), `P` unbounded | **no** — separate holder, designed by another agent; here every load is a 24-B buffer (P = 1) |

Related, not covered: OC-185 (map-task `indexCacheList`, a different process), OC-99 (shuffle single output). Stage 1
changes no Status in the repository; the filing session marks `OC-183` `picked: B8` (OC-180/182 already read "duplicate of
OC-183").

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous`
  (constraint `mapreduce.reduce.shuffle.indexcache.mb`, `MRJobConfig.java:590`, code default 10 at `IndexCache.java:46`,
  no `mapred-default.xml` entry; check `IndexCache.java:132`). Estimate `positive` with the caveat "only the index payload
  is counted, not about 330 bytes of per-entry object overhead … up to about 15× with 1 reducer".
- **Stage 4** (`stage4-runtime-verification/jingsong/results/mapreduce.reduce.shuffle.indexcache.mb-readIndexFileToCache-totalMemoryAllowed--autonomous.md`,
  2026-11-25, `pc72`, NM `YARN_NODEMANAGER_HEAPSIZE=1024`): **true positive, effect `caps`** on both tiers — entries =
  ⌊cap / 24 P⌋ exactly (unit 109 / 218 / 400 / 400 at 1 / 2 / 4 / 10 MiB with P = 400; 43,690 at 1 MiB with P = 1;
  cluster NM 109 / 218 / 400 / 400), eviction observed, the key NM-scoped (per-job `-D` ignored), entries kept across
  applications (SJ 436). Measured **400.7–446.3 B of heap per entry at P = 1** (cache classes ≈ 369 B with a 37-char key:
  `IndexInformation` 16, `SpillRecord` 24, `HeapByteBuffer` 48, `ByteBufferAsLongBufferB` 56, `byte[24]` 40, CHM node 32,
  LBQ node 24, table ≈ 9, key ≈ 120). It used only real attempt IDs, so key length was never varied; nothing in it bounds
  the key.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON in `jira/` of this
folder (`q1.json`–`q17.json`, `q2b.json`, issue files `<KEY>.json`; copy of `~/writeup-hadoop/oom/OC-183/jira/`); query
scripts `scripts/jq.sh`, `scripts/ji.sh`.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "IndexCache"` | 39 | MAPREDUCE-7277 — **partial**; HADOOP-3638 (origin), MAPREDUCE-2541/4384/4467 (races), MAPREDUCE-5608 (rename) — related |
| q2 / q2b | `text ~ "indexcache.mb"` / `text ~ "\"mapreduce.reduce.shuffle.indexcache.mb\""` | 0 / 1 | MAPREDUCE-5608 (deprecate the old name, 3.4.0) — related |
| q3 | `summary ~ "ShuffleHandler" AND (summary ~ memory/OOM/heap/leak OR text ~ "OutOfMemoryError")` | 2 | MAPREDUCE-5584 (fd leak), MAPREDUCE-7431 (SSL) — none |
| q4 | `project in (YARN, MAPREDUCE) AND summary ~ "NodeManager" AND summary ~ (OOM/OutOfMemory/"memory leak"/heap)` | 8 | YARN-6062 (open NM leak, other holder), YARN-9929, YARN-6006, YARN-7284, YARN-5370 — none on the shuffle |
| q5 | `text ~ "indexcache"` | 39 | same set as q1 |
| q6 | `project = MAPREDUCE AND text ~ "ShuffleHandler" AND text ~ (mapId/"map id") AND text ~ (validate/validation/sanitize/traversal/normalize)` | 7 | MAPREDUCE-6474 (fds), MAPREDUCE-6958 (audit) — none on map-ID validation |
| q7 | `text ~ "removeMap"` | 6 | MAPREDUCE-7277, MAPREDUCE-2541 — related |
| q8 | `project = MAPREDUCE AND summary ~ shuffle AND summary ~ (OOM/OutOfMemory/memory) AND created >= 2011-01-01` | 8 | all reducer-side (MergeManager) — none |
| q9 | `text ~ "ShuffleHandler" AND text ~ "OutOfMemoryError"` | 1 | MAPREDUCE-7431 — none |
| q10 | `text ~ "IndexInformation"` | 3 | MAPREDUCE-7277, HADOOP-3638, MAPREDUCE-4384 |
| q11 | `summary ~ "index cache"` | 4 | HADOOP-3638, MAPREDUCE-354 — related |
| q12 | `(text ~ "AttemptPathIdentifier" OR text ~ "pathcache")` | 7 | MAPREDUCE-6197, MAPREDUCE-7237 — related (the sibling path cache, weighed by key length) |
| q13 | `project in (MAPREDUCE, YARN) AND text ~ "ShuffleHandler" AND text ~ "stopApplication"` | 3 | none |
| q14 | `project in (MAPREDUCE, YARN) AND text ~ "ShuffleHandler" AND text ~ (malicious/"denial of service"/DoS/attacker)` | 3 | YARN-867 (open) — related; MAPREDUCE-5208 (symlink) — related |
| q15 | `project in (MAPREDUCE, YARN) AND summary ~ shuffle AND summary ~ cache` | 1 | MAPREDUCE-7237 |
| q16 | `text ~ "IndexCache" AND text ~ (overhead/mapId/heap)` | 12 | MAPREDUCE-7277; nothing on per-entry overhead or key size |
| q17 | `project in (MAPREDUCE, YARN) AND summary ~ "ShuffleHandler" AND summary ~ (validate/validation/invalid/path/URL)` | 0 | — |

Issues read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match |
|---|---|---|---|
| MAPREDUCE-7277 "IndexCache totalMemoryUsed differs from cache contents" (2020) | **Reopened**, no fix version; the fix (`e2322e1117a`) was committed and then reverted for a shuffle deadlock (`fbb8775430`), both in 3.4.2's history | "a nodemanager OOM that the memory was filled with SpillRecords. However, the IndexCache was only 15% full … totalMemoryUsed was out of sync"; root cause: entries removed while under construction | **partial**: same holder (the NM's IndexCache entries) and NM OOM symptom; a different root cause (counter drift). Says nothing on per-entry overhead or keys |
| HADOOP-3638 "Cache the iFile index files in memory …" (2008, Fixed 0.19.0) | Closed | the cache design; sizing in 24-B records ("1.4M … very reasonable"); "the memory limit will rarely be approached in practice. Unfortunately, we do need some sort of paging strategy to avoid growing the cache without bound" | related: **origin of the payload-only charge** |
| YARN-867 "Isolation of failures in aux services" (2013) | Open | "a malicious application can bring down the NM by sending bad data to a service", e.g. the ShuffleService | related: application-driven NM failure through an aux service; other path (`initializeApplication` event handling) |
| MAPREDUCE-6197, MAPREDUCE-7237 (Fixed 2.9.0 / 3.3.0) | Resolved | the `pathCache` and its settings; its weigher counts key and path lengths | related: the sibling cache does weigh by key length |
| MAPREDUCE-5208 (Fixed 2.1.0-beta) | Closed | `SecureIOUtils` for index and map output reads (symlink attack) | related (owner check, applies only with security on) |
| MAPREDUCE-5608 (Fixed 3.4.0), MAPREDUCE-354 (Incomplete), MAPREDUCE-2872 (Won't Fix), YARN-6062 (Open) | — | key rename; lookup order; TaskTracker memory; an NM leak in another holder | related / none |
| TEZ-4753 "ShuffleHandler: input handling improvements" (Tez, 2026, In Progress) | — | no description | none (other project; noted only) |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` of 2026-12-06,
`~/writeup-hadoop/oom/OC-183/git-history.txt`): **no** commit touches `IndexCache.java`, `ShuffleHandler.java`,
`ShuffleChannelHandler.java`, `ShuffleChannelInitializer.java` or `LocalDirsHandlerService.java`; `SpillRecord.java` only
through HADOOP-19839 (CRC delegation); `Path.java` only through HADOOP-19815 (Javadoc on trailing slashes) and a
Windows drive-letter fix (`252b797fd53`) — neither changes the normalisation on Linux. No upstream fix after 3.4.2.

Documented? The key has no `mapred-default.xml` entry; it appears only in `DeprecatedProperties.md:211-212` (rename).
Nothing in the shipped docs says the limit counts only index records, or that the shuffle keys its cache by the request
string. Not `documented`.

**Stage-1 prior-art verdict:** `new` (partial: MAPREDUCE-7277, open — an NM OOM with the same holder attributed to
counter drift; its fix was reverted). No issue on the per-entry charge, on the key size, or on map-ID validation in the
shuffle server. Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting mismatch**, U > C with K ≤ C; technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "Accounting mismatch": fixed charged usage with varying object shape — here the key length, charge fixed at 24 B)

Paths: `shuffle/` = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-shuffle/src/main/java/org/apache/hadoop/mapred/`,
`core/` = `hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/`, `nm/` =
`hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/`, at 3.4.2.

1. **Shuffle service.** With the aux service on (`yarn-default.xml:2482-2484` ships it empty; bring-up per the owner
   ruling), the NodeManager runs `ShuffleHandler` on port 13562 (`mapred-default.xml:1277-1278`) with
   `2 × cores` netty workers (`ShuffleHandler.java:335-354`; `mapreduce.shuffle.max.threads` = 0, `mapred-default.xml:563-564`)
   and no connection limit (`mapreduce.shuffle.max.connections` = 0, `:555-556`; check `ShuffleChannelHandler.java:153-154`).
   One handler context per process holds **one `IndexCache`** (`ShuffleHandler.java:396-403`, created once in
   `serviceStart`, `:421`) and one path cache (`:361-394`).
2. **Request.** A fetch is `GET /mapOutput?job=<jobId>&reduce=<r>&map=<id>[,<id>…][&keepAlive=true]` with headers
   `name: mapreduce`, `version: 1.0.0` (`ShuffleHeader.java:40-43`; checked `ShuffleChannelHandler.java:192-205`) and
   `UrlHash`. The pipeline is `HttpServerCodec()` → `HttpObjectAggregator(64 KiB)` (`ShuffleChannelInitializer.java:58-59`):
   request line ≤ 4,096 bytes (netty 4.1.118 `HttpServerCodec.java:60-61`, `HttpObjectDecoder.java:146`, `:1186`).
   `QueryStringDecoder` (`ShuffleChannelHandler.java:206-207`) splits parameters at `&` and `;` (netty `QueryStringDecoder.java:240-262`)
   and returns each value as `s.substring(…)` when it has no `%`/`+` (`:336-350`) — on JDK 8 a new `String` with its own
   exact `char[L]`. `splitMaps` splits at `,` (`ShuffleChannelHandler.java:137-146`, `:218`). **No check of the map ID's
   format, length or job** anywhere on the path.
3. **Authentication.** `verifyRequest` (`:446-488`) looks up the job's shuffle secret (`:449-453`; absent → 401) and
   checks `UrlHash` = HMAC-SHA1 over `port + path + "?" + query` (`SecureShuffleUtils.java:114-134`, `:98`). The secret
   is generated in the **submitting client's JVM** (`JobSubmitter.java:174-188`, `HmacSHA1`, 64 bits, `MRJobConfig.java:1318`),
   kept in the job's credentials, and sent by the MR AM to each NM as service data (`TaskAttemptImpl.java:1063-1077`) →
   `initializeApplication` (`ShuffleHandler.java:304-319`) → `addJobToken` (`:593-598`). So the submitter (or its task
   code) can sign any URL for its own job. It is removed at `stopApplication` (`:321-331`, `:639-651`).
4. **Path lookup (the variant spellings).** `getMapOutputInfo` (`ShuffleChannelHandler.java:339-371`) asks the path
   cache for `AttemptPathIdentifier(jobId, user, mapId)` (`:343-345`); its loader (`ShuffleHandler.java:380-392`) builds
   `getBaseLocation(job, user) + mapId + "/file.out.index"` (`:740-748`: `usercache/<user>/appcache/<app>/output/`) and
   calls `LocalDirsHandlerService.getLocalPathForRead` (`nm/LocalDirsHandlerService.java:643-645` → `getPathToRead`
   `:604-630`: `new Path(localDir, pathStr)`, first dir where `exists`). `Path(String, String)` (`Path.java:118-120`) →
   `Path(String)` (`:184-224`) → `initialize` (`:258-266`): `normalizePath` collapses `/+` to `/` (`:75`, `:297-318`), then
   `URI.normalize()` drops `.` segments and resolves `..`; `Path(Path, Path)` (`:149-164`) resolves and normalises again.
   So `attempt_X` followed by any sequence of `//` and `./` tokens names **the same** index and data files as `attempt_X`.
   (Not executed in stage 1; R0 gate, §2.5.)
5. **The holder.** `IndexCache.getIndexInformation(mapId, …)` (`core/mapred/IndexCache.java:61-89`) looks up `mapId` —
   the request's string — in `ConcurrentHashMap<String, IndexInformation> cache` (`:37-38`); a miss (`:65-68`) runs
   `readIndexFileToCache` (`:97-136`): `putIfAbsent(mapId, new IndexInformation())` (`:102-103`), `new SpillRecord(indexPath, …)`
   (`:119`; `SpillRecord.java:65-94`: `byte[24 P]` + `HeapByteBuffer` + `LongBuffer` view), `queue.add(mapId)` (`:130`,
   `LinkedBlockingQueue<String>`, `:40-41`), then **`totalMemoryUsed.addAndGet(newInd.getSize())`** with
   `getSize() = size() × 24` (`:191-195`; `MapTask.java:87`) and, if over `totalMemoryAllowed`, FIFO eviction
   (`:178-186`). Each distinct variant key is thus one entry holding the key `String` (`char[L]`), CHM node, LBQ node,
   `IndexInformation`, `SpillRecord`, two buffers and `byte[24 P]`; **the charge is 24 P B**. Under `simple` auth the index
   file is opened without an owner check (`SecureIOUtils.java:156-160`).
6. **The limit.** `totalMemoryAllowed = conf.getInt("mapreduce.reduce.shuffle.indexcache.mb", 10) × 1024 × 1024`
   (`IndexCache.java:45-47`, logged "IndexCache created with max memory = 10485760"). At P = 1 it admits ⌊10,485,760 / 24⌋
   = **436,906 entries** whatever their size; stage 4 confirmed the exact count. Nothing else bounds the cache:
   `removeMap` (`:146-160`) has no production caller and `stopApplication` does not touch the cache (stage 4: entries of a
   finished application stayed).
7. **Per request.** `populateHeaders` (`ShuffleChannelHandler.java:373-418`) loads every listed map ID and opens the data
   file once (`:396`); `sendMap`/`sendMapOutput` (`:302-328`, `:496-`) writes a `ShuffleHeader` (echoing the key,
   `ShuffleHeader.java:72-77`) and the reducer's partition with `sendfile`; with `keepAlive=true` the connection stays
   open (`:286`, `:695-701`; idle timeout 5 s, `mapred-default.xml:265-266` keeps the server-wide default off).
8. **Failure path.** An `OutOfMemoryError` while loading the index is caught (`IndexCache.java:120-124`: entry removed,
   `IOException("Error Reading IndexFile", oom)`) → `Shuffle error while populating headers` + HTTP 500
   (`ShuffleChannelHandler.java:274-281`); any other OOM in `channelRead0` reaches netty's pipeline, then
   `exceptionCaught` → `LOG.error("Shuffle error. …")` + 500 (`:565-588`) — the netty worker survives. In any other
   NodeManager thread an OOM is not caught by the usual `catch (Exception)` (heartbeat `nm/NodeStatusUpdaterImpl.java:1437`,
   container monitor `nm/containermanager/monitor/ContainersMonitorImpl.java:577`) and reaches the default handler
   installed in `NodeManager.main` (`nm/NodeManager.java:1052`): `YarnUncaughtExceptionHandler` logs FATAL and calls
   **`ExitUtil.halt(-1)`** (`hadoop-yarn-common/…/YarnUncaughtExceptionHandler.java:50-75`); in the central dispatcher it
   starts the NM shutdown (`AsyncDispatcher.java:274-284`).
9. **Owners and multiplicity.** One cache per NodeManager; one attacker application with one map on that node is
   enough; the isolated variable is **k, the number of distinct variant keys accepted** (HTTP 200), at fixed L.

Direction: the cache has a control whose contract claims to bound its memory (`totalMemoryAllowed`, "max memory").
Its counter K charges 24 P B per entry and stays ≤ C = 10 MiB (exact, stage 4), while U, the entries' live heap, grows
with k × (2 L + 289 B) to 345 × C. By the protocol's table this is **U > C, K ≤ C: bypass — accounting omission**. It is
not a disabled or absent control (not U), and not convergence (one domain). The workload stays within every limit and
accepted input: a job the user may submit at defaults, its own shuffle secret, URLs ≤ 4,096 bytes, map IDs that name the
job's own map output (spellings that Hadoop's own `Path` normalises to the canonical file); no file is planted, no data is
corrupted. The project does not document the per-entry cost or the keying as intended.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 index cache** `IndexCache.cache`/`queue` (`IndexCache.java:37-41`) | per entry: key `String` + `char[L]` (from the request), CHM node, LBQ node, `IndexInformation`, `SpillRecord`, `HeapByteBuffer`, `LongBuffer`, `byte[24 P]` (`:102-130`); released only by FIFO eviction (`:178-186`) | **C = 10,485,760 B** "max memory"; **K = Σ 24 P** per entry (`:132`, `:191-195`); hard, checked after each load | one per NodeManager; ≤ ⌊C / 24 P⌋ entries (436,906 at P = 1) | the count is the only bound: implicit U ≤ 436,906 × (2 L + 289) with L ≤ 4,017 | standing for the NM's life (no removal at application end) | NM Java heap |
| **D2 path cache** Guava `LoadingCache` (`ShuffleHandler.java:361-394`) | key `AttemptPathIdentifier` (shares the request's `mapId` `String` with D1) + `AttemptPathInfo` (two normalised `Path`s) | weight ≤ 10,485,760 = Σ (job + user + attemptId + both path lengths) (`:373-377`; `mapred-default.xml:1286-1302`), soft values, 5 min after access | one per NM; ≈ 2,400 entries of L = 4,000 | bounded (it counts the key) | ≤ 5 min idle; soft | heap: ≈ 2–5 MB beyond D1 (its keys are D1's strings) |
| **D3 per-request transients** | request line `String` (≈ 8 KB), decoded params, path-building strings (≈ 5 × 8 KB), `mapOutputInfoMap`, `ShuffleHeader` buffer | request line ≤ 4,096 B (netty); ≤ 1,024 params | one set per request in progress; ≤ 80 workers (2 × 40 cores) | netty workers | the request | heap: ≤ 80 × ≈ 60 KB ≈ 5 MB |
| **D4 netty buffers** | pooled direct `ByteBuf`s for reads/writes; map output by `FileRegion` (`sendfile`) | netty arenas / chunks; JVM direct limit = `-Xmx` (JDK 8 default) | per worker | allocator | pooled | direct memory, not heap (RSS recorded) |
| **D5 key-length bound** | netty `HttpObjectDecoder` line parser | request line ≤ 4,096 B → `TooLongFrameException` → 400 (`ShuffleChannelHandler.java:568-571`) | per request | — | — | (K: line length 4,079 B) |
| **D6 secret / token** | `JobTokenSecretManager` (`ShuffleHandler.java:593-598`, `:639-651`) | access control, not memory: only the job's own signer | per application | — | application life | — |
| **D7 OOM handling** | `IndexCache.java:120-124`; netty `exceptionCaught` (`ShuffleChannelHandler.java:565-588`); `YarnUncaughtExceptionHandler` → `halt(-1)`; `AsyncDispatcher.java:274-284` | not a control: acts after the OOM | — | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 confirms D1's count bound exactly and measured its per-entry layout
at L = 37; it never varied L. Every row above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run
  (`cp -a … /mydata/jingsong-oom/B8/<run>/hadoop`); no patch in test, control and I3 arms (I1/I2 use separate patched
  copies, §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM, no swap expected (record `swapon --show`),
  cgroup v2 with no memory limit on the daemon (record `/proc/<pid>/cgroup` and the unit's `memory.max`).
- **JDK and GC:** OpenJDK `1.8.0_514`; the shipped `hadoop-env.sh`/`yarn-env.sh` set no GC flag → JDK 8 server default
  **Parallel GC** (`NewRatio=2`, `SurvivorRatio=8`, `UseGCOverheadLimit` on, adaptive sizing on); compressed oops (heaps
  < 32 GiB). Record `jcmd <pid> VM.flags`. No `-Xms`. Sizes assume JDK 8 `char[]` strings (2 B/char), compressed oops,
  8-byte alignment.
- **Capacity constraints (all at shipped defaults; V6):** `mapreduce.reduce.shuffle.indexcache.mb` unset (code default
  10); `mapreduce.shuffle.max.connections` = 0; `mapreduce.shuffle.max.threads` = 0 (→ 2 × cores, record the count);
  `mapreduce.shuffle.pathcache.max-weight` = 10485760, `.expire-after-access-minutes` = 5, `.concurrency-level` = 16;
  `mapreduce.shuffle.mapoutput-info.meta.cache.size` = 1000; `mapreduce.shuffle.max.session-open-files` = 3;
  `mapreduce.shuffle.connection-keep-alive.enable` = false (timeout 5); `mapreduce.shuffle.transfer.buffer.size` = 131072;
  `mapreduce.shuffle.ssl.enabled` = false; `mapreduce.job.reduces` = 1; `yarn.nodemanager.resource.memory-mb` = -1
  (→ 8192), `.cpu-vcores` = -1 (→ 8); `yarn.scheduler.minimum-allocation-mb` = 1024;
  `yarn.scheduler.capacity.maximum-am-resource-percent` = 0.1; MR task and AM container sizes at defaults (1024 / 1024 /
  1536 MB, heap ratio 0.8); `yarn.nodemanager.pmem-check-enabled` = true, `vmem-check-enabled` = true (see the R0 rule
  below); `hadoop.security.authentication` = `simple`; `yarn.acl.enable` = false. None derives from the NM heap. Record
  the resolved values (`yarn getconf`/`hdfs getconf -confKey`, the NM log line `IndexCache created with max memory =
  10485760`, the `ShuffleHandler Netty Worker #` thread count from `jstack`) in each run folder.
- **Bring-up settings (environment, not capacity):** `yarn.nodemanager.aux-services=mapreduce_shuffle` and
  `yarn.nodemanager.aux-services.mapreduce_shuffle.class=org.apache.hadoop.mapred.ShuffleHandler` (owner ruling
  2026-12-03); `fs.defaultFS=hdfs://<node FQDN>:8020`, `hadoop.tmp.dir`, name/data dirs, `yarn.resourcemanager.hostname`,
  `yarn.nodemanager.local-dirs`/`log-dirs`, `mapreduce.framework.name=yarn`, `HADOOP_MAPRED_HOME` for AM/map/reduce env,
  `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder, `dfs.replication=1`. **R0 rule (decided now):**
  if R0's attacker or victim containers are killed with "running beyond virtual memory limits", set
  `yarn.nodemanager.vmem-check-enabled=false` for every arm of the case and label it a supporting bring-up deviation (it
  limits container processes, not the NodeManager heap or any domain above); otherwise keep it true. Full `*-site.xml`
  diffs kept in the run folder.
- **Client-side settings (attacker only; client behaviour, not a server constraint):** `HADOOP_USER_NAME=mallory`;
  attacker JVM `-Xmx2g`; job built in the driver (§2.5).
- **Instrumentation flags on the NodeManager** (`YARN_NODEMANAGER_OPTS`; no effect before the failure):
  `-Xloggc:<run>/nm-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`;
  `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in the 1, 2 and 3 GiB arms only.
- **Budget (V7): the NodeManager's Java heap**, set with `YARN_NODEMANAGER_HEAPSIZE` (`yarn-env.sh:66-71`, applied as
  `HADOOP_HEAPSIZE_MAX` by `bin/yarn:140-141`, then `-Xmx`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal; main condition for V1–V5.
  - **1 GiB** (≥ 512 MiB, meets V7), **3, 3.5, 4 GiB** — downward check and upward search for the boundary.
  - **JVM default** (no `YARN_NODEMANAGER_HEAPSIZE`, no `HADOOP_HEAPSIZE_MAX`, as shipped) — `MaxHeapSize` resolved by the
    JVM (30.0 GiB in C1/U2 on these nodes; record it): the shipped deployment, **predicted not to reach the endpoint**
    (§2.4).
  - Direct memory: not a budget of this case (D4 records RSS only). Container/cgroup: none.
- **Other daemons** (bystanders, same node): NameNode, DataNode, ResourceManager at `HADOOP_HEAPSIZE_MAX=1g` each,
  recorded. MR AM and tasks at their defaults.

### 2.4 Ceiling arithmetic

Request shape (fixed per arm): `GET /mapOutput?job=<jobId 22 chars>&reduce=0&map=<key>&keepAlive=true HTTP/1.1`, request
line = 79 + L bytes. Keys (**variant mode**): `key_i = A + "/" + T(b₁₉) … T(b₀) + "./" × m`, where A is the map's real
attempt ID (37 characters, e.g. `attempt_<13-digit ts>_0001_m_000000_0`), b the bits of i (0 ≤ i < 2²⁰), T(0) = `//`,
T(1) = `./`, and m fills the key to exactly L characters. Every `.` stands between two `/`, so no `..` segment can form.
Main arms: **L = 4,000** (m = 1,961; line 4,079 B ≤ 4,096). Characters: `[A-Za-z0-9_./]` only (no `%`, `+`, `;`, `,`).

- **e (heap per entry, D1):** `char[L]` 16 + 2 L = 8,016 + `String` 24 + non-key objects 249 (stage-4 layout: CHM node 32,
  LBQ node 24, `IndexInformation` 16, `SpillRecord` 24, `HeapByteBuffer` 48, `ByteBufferAsLongBufferB` 56, `byte[24]` 40,
  CHM table ≈ 9) = **e = 8,289 B ± 1 %** (stage 4 read 369 B for L = 37 with this layout; 400–446 B in heap deltas
  that included unrelated objects).
- **K (charged, D1):** 24 B per entry; at the cap N_cap = ⌊10,485,760 / 24⌋ = **436,906 entries, K = 10,485,744 B**.
- **U_cap:** 436,906 × 8,289 = **3,621,513,834 B (3.37 GiB)** = 345 × C. Σ contract capacity of D1 is C = 10 MiB; its
  implicit ceiling U_cap is the largest live set this design can reach at defaults (L ≤ 4,017).
- **D2 + D3:** ≤ 10 MB together; **baseline B** (NM with the attacker's application running, empty cache, after full GC):
  40–100 MiB (stage 4's after-job live total was 40.0 MB); measured in R0.
- **Prediction of k** (index of the accepted key during which the first NodeManager `OutOfMemoryError` occurs): as U4/U2,
  lower bound when the retained set fills the old generation (⅔ H): k_low = ⌊(⅔ H − B) / e⌋ + 1; upper bound when it
  fills the heap but one survivor space (H − H/30): k_up = ⌊(H − H/30 − B) / e⌋ + 1 (`scripts/bands.py`):

  | Arm | H | k_low (B 100 / 40 MiB) | k_up (B 100 / 40 MiB) | **predicted** | keys tried (cap) |
  |---|---|---|---|---|---|
  | T-1G | 1 GiB | 73,709 / 81,299 | 112,571 / 120,161 | **k ∈ [74 k, 120 k]** | 200,000 |
  | T-2G | 2 GiB | 160,068 / 167,658 | 237,791 / 245,381 | **k ∈ [160 k, 245 k]** | 400,000 |
  | T-3G | 3 GiB | 246,427 / 254,017 | 363,011 / 370,601 | k ∈ [246 k, 371 k] | 873,812 |
  | T-3.5G | 3.5 GiB | 289,606 / 297,196 | 425,621 / 433,211 | k ∈ [290 k, 433 k] (boundary: 0.8 % below the cap) | 873,812 |
  | T-4G | 4 GiB | 332,785 / 340,376 | 488,231 / 495,821 > N_cap | **no OOM: plateau at 436,906 entries**, live 3.41–3.47 GiB of 3.87 usable | 873,812 |
  | T-def | JVM default ≈ 30 GiB | ≫ N_cap | ≫ N_cap | **no OOM: plateau**, ≈ 12 % of the heap | 873,812 |

  At the endpoint D1 holds (k − 1) e ≥ 75 % of the heap in every OOM arm (2 GiB: ≥ 160 k × 8,289 B = 1.24 GiB).
  **Largest budget that reaches the endpoint: predicted 3.5 GiB** (3 GiB certain if the mechanism holds, since
  U_cap + B > H − H/30; 4 GiB not, since it fits). Keys tried = 2 × N_cap in plateau arms, to show the count cap holding
  (FIFO evicts the oldest variant once N_cap is passed).
- **Ratio U/K:** 345 at L = 4,000; 18.7 at L = 80 (CB); 15.4 at L = 37 (OC-180/182, stage 4).
- **CB (short distinct keys, L = 80):** e = 449 B; at the cap U = 436,906 × 449 = **196.2 MB** (+ B) — 10 % of a 2 GiB heap:
  no OOM, plateau. **I1:** charged 24 + 2 L + 288 = 8,312 B per entry → ≤ 1,261 entries → U ≤ 10.5 MB. **I3** (knob 1 MiB):
  43,690 entries → U ≤ 362 MB (+ B): no OOM at 2 GiB.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (32–40 cores, 125 GiB) — preferably `pc72` (this cache's stage 4
  ran there) or whichever is free; take `/mydata/s4/NODE-LOCK` (HANDOFF rules, `node-requirements.md`). Single node:
  NameNode + DataNode + ResourceManager + **one NodeManager (the victim)**, environment.md §4 bring-up
  (`hdfs namenode -format -nonInteractive`, `hdfs --daemon start …`, `yarn --daemon start resourcemanager|nodemanager`;
  never `start-*.sh`); attacker on the same node against the node's FQDN. Run data under `/mydata/jingsong-oom/B8/<run>/`,
  never `/proj`. Fresh format and fresh NM local dirs for every run (clean start). Disk use small (no data written per
  request). With one 8 GiB NodeManager and `maximum-am-resource-percent` = 0.1, the CapacityScheduler activates only one
  application at a time (first-AM exemption, `AbstractLeafQueue.java:877-882`), so the victim job (below) runs **after**
  the attacker's application ends, never during it.
- **Attacker** `harness/IxFlood.java` (compiled with `javac -cp $(hadoop classpath)`; runs as `HADOOP_USER_NAME=mallory`):
  1. **Job:** builds and submits a 1-map, 1-reduce job (`mapreduce.job.reduces` = 1 → P = 1): an input format with one
     split, a mapper that emits **no** records (the map output is one empty IFile partition: partLength ≤ 32 B; the index
     file 32 B), a reducer that holds the application alive — in `run()` it loops `context.progress()` and sleeps 10 s until
     the HDFS file `/user/mallory/b8/stop` exists or `--hold-job` (default 7,200 s) passes.
  2. **Secret and target:** after `job.submit()`, reads `TokenCache.getShuffleSecretKey(job.getCredentials())` (generated
     by `JobSubmitter`); polls `job.getTaskCompletionEvents(0, 10)` until the map attempt is `SUCCEEDED`, takes its
     `TaskAttemptID` (A) and `getTaskTrackerHttp()` (host:13562); waits until the reducer is RUNNING.
  3. **Fetch loop:** `--threads 32` persistent keep-alive sockets (raw HTTP/1.1, one request outstanding per socket); request
     i (thread t sends i ≡ t mod 32) uses `key_i` per §2.4 (`--mode variant`), or the same key every time (`--mode same`),
     or short keys (`--len 80`, CB); `UrlHash` = `SecureShuffleUtils.hashFromString(SecureShuffleUtils.buildMsgFrom(url),
     JobTokenSecretManager.createSecretKey(secret))`. Reads the status line, headers and `Content-Length` body. Stops at
     `--keys N` accepted keys, or after `--after-oom 2000` requests past the first HTTP 500 / connection loss, or when 50 % of
     sockets fail to reconnect for 30 s (NM gone).
  4. **Logs:** per second: requests, HTTP 200 / 400 / 401 / 500 / other, connection errors, latency p50/p99, cumulative
     **k** (distinct keys answered 200); the first 300 characters of each distinct error body; at the end the totals.
  5. **End:** `--hold 600` s idle with the job alive (if the NM is up), then creates `/user/mallory/b8/stop` (reduce ends,
     job SUCCEEDED, `stopApplication`), then `--post-hold 300` s.
- **Victim job (service, after the attacker's job ends):** as user `victim`, `yarn jar …-jobclient-3.4.2-tests.jar sleep
  -m 4 -r 1 -mt 100 -rt 100`, twice, 60 s apart, if the NM is up; record state, duration, `Shuffled Maps`,
  `Failed Shuffles`, and NM errors during it. **NM liveness probe** every 5 s for the whole run:
  `curl -m 5 http://<host>:8042/ws/v1/node/info` (latency, HTTP code) and every 30 s the RM's
  `/ws/v1/cluster/nodes` state.
- **Sequence per run:** format → start NN, DN, RM, NM (arm heap) → `IndexCache created with max memory` line seen →
  sampler + liveness probe → attacker submits; map done; reducer RUNNING → 30 s baseline (`jstat`) → fetch loop →
  endpoint, key cap or stall → hold → stop file → post-hold → victim job (if NM up) → post-run diagnostics (§2.6) → stop
  everything, copy small logs.
- **R0 reachability and calibration (1 run, 2 GiB, diagnostic, gates the rest):**
  (a) plain key A: HTTP 200, `ShuffleHeader` echoes A; `jcmd <nm> GC.class_histogram` before/after (two full GCs):
  `IndexCache$IndexInformation` = 1 both times (the reducer's own fetch loaded A; the attacker's request is a HIT);
  (b) **the normalisation gate:** 10 variant keys of L = 4,000 → all HTTP 200, `IndexInformation` + 10, `[C` total +
  10 × 8,016 B ± 1 %; plus one key `A + "/x"` → HTTP 500 "Could not find …" and no new entry (the lookup really resolves
  paths); one key with L = 4,050 → HTTP 400 or the connection closed, and no new entry (D5);
  (c) **e:** 20,000 further variant keys (L = 4,000): `IndexInformation` = 20,011 ± 2, Δheap after full GC / 20,000 = e (predicted
  8,289 ± 1 %), `[C` count of length-4,000 arrays from a heap dump (`jmap -dump:live`) = 20,010 ± 5;
  (d) `same` mode: 20,000 requests of key_0 → `IndexInformation` unchanged, heap ± 1 MiB;
  (e) request rate r (keys/s at 32 threads) — sets the time budget; B (heap after full GC before the loop);
  (f) vmem rule (§2.3) applied or not.
  **Gate:** if (b) gives HTTP 500 "Could not find" for the variants at L = 4,000 but 200 at L = 3,900 (the `.` segments
  reaching the OS with a path over `PATH_MAX`), use **L = 3,900** in every arm (e = 8,089 B; scale the bands × 1.025) and
  record it; if variants fail at every length, or each variant leaves no new entry, stop: **O5**.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `nm-gc.log` (heap after each GC; old-gen occupancy after each full GC); `jstat -gc <nm> 1000` | each GC / 1 s | yes |
| **U, holder** | 1, 2, 3 GiB T arms: heap dump on the first OOM → count of `char[]` with length = L (= keys retained; expect k ± 100 in flight), their path to GC roots (`String` ← `ConcurrentHashMap$Node` ← `IndexCache.cache` ← `ShuffleChannelHandlerContext` ← `ShuffleHandler`), retained size of `IndexCache`, the field values `IndexCache.totalMemoryUsed` (**K**) and `totalMemoryAllowed` (**C**), count of `IndexCache$IndexInformation`; Eclipse MAT if installable, else JDK 8 `jhat -J-Xmx16g` OQL (`select count(heap.objects('[C', false, 'it.length == 4000'))`). All arms at the end of the hold and after the post-hold (NM up): `jcmd <nm> GC.class_histogram` (`IndexCache$IndexInformation`, `SpillRecord`, `[C` total). No forced GC during a T attack | at OOM / end of hold / post-hold | yes |
| **U, process** | `/proc/<nm>/status` VmRSS; `jcmd <nm> VM.native_memory` not enabled (D4 is not claimed) | 1 s | yes |
| **K, counted quantities** | K = 24 × min(k, 436,906) from the attacker's k (and from the dump field); C from the NM log line; request-line bytes per request (attacker); D2 weight not exposed (bounded by its contract) | per request / at OOM | they are K |
| **Endpoint** | NM `.log`: first `OutOfMemoryError` with thread and stack (`Shuffle error while populating headers` / `Error Reading IndexFile` with an OOM cause; `Shuffle error. Channel id`; FATAL `Thread … threw an Error. Shutting down now...`; `Error in dispatcher thread`); NM `.out` (`Halting due to Out Of Memory Error...`); NM exit status / pid; `dmesg` (no kernel OOM-kill expected); attacker log: first HTTP 500 body, connection loss | after the run | — |
| **Service** | liveness probe (NM web latency, RM node state), victim job outcome; GC: stop-the-world share per 60 s window from `nm-gc.log` (service-loss criterion: ≥ 90 % over ≥ 60 s) | 5 s / 30 s / window | — |

Clocks: one node; daemon logs are UTC, shell logs local — the sampler, probe and attacker write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T-2G run: R0's per-key cost holds (e = 8,289 B ± 1 %); every variant request
returns HTTP 200 with a 4,079-byte request line; after k accepted keys and the next full GC the NM heap is B + k e;
K = 24 k ≤ 10 MiB throughout, and nothing is evicted (k < N_cap); full GCs become frequent from about ⅔ H.
At k ∈ [160 k, 245 k] the NodeManager throws `java.lang.OutOfMemoryError: Java heap space` (or `GC overhead limit
exceeded`), most likely first on a `ShuffleHandler Netty Worker` — inside `SpillRecord` (logged as `Error Reading
IndexFile` with the OOM as cause) or elsewhere in `channelRead0` (`Shuffle error.`) — answered with HTTP 500, the NM
still up; then, within seconds to minutes, an OOM in a NodeManager thread that does not catch `Error` (heartbeat,
container monitor, dispatcher, IPC) → FATAL log, `Halting due to Out Of Memory Error...`, **the NodeManager exits**
(status 255). The dump holds k ± 100 `char[4000]` reachable only through `IndexCache.cache`, ≥ 75 % of the used heap,
with `totalMemoryUsed` = 24 k ≤ 10,485,760. If the NM stays up: shuffle requests keep failing with 500, the heap after GC
stays at B + k e (± 2 %, no decline over the 600 s hold or after the application ends), the liveness probe keeps
answering with longer latencies, and the victim job afterwards fails its shuffles or triggers the halt. Same at 1 and
3 GiB with k per §2.4; at 3.5 GiB OOM near the cap or a plateau (boundary); at 4 GiB and the JVM default a **plateau**:
entries = 436,906 exactly after the cap is passed, heap ≈ B + 3.37 GiB, no OOM, victim job succeeds.

| # | Observation | Reading |
|---|---|---|
| O1 | first heap OOM at k in band, dump/histogram showing D1 as the dominant holder (≥ 75 % of heap) and K ≤ C | **bypass confirmed (U > C, K ≤ C); endpoint Java heap OOM** (record NM exit / up) → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | first OOM in a NodeManager thread (heartbeat, monitor, dispatcher, IPC, Jetty) while D1 holds most of the heap; NM halts | as O1 (V5: first error + dump); record the thread |
| O3 | OOMs only on netty workers (caught); NM stays up with the heap pinned; shuffles fail | OOM endpoint + lasting shuffle-service loss; same owner call as U2 (is a caught OOM enough) |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) up to the key cap without OOM | `verified-gap · service-loss` → retry |
| O5 | variants not served (R0 gate fails at every length) or not cached as distinct entries | key inflation refuted → only the CB shape remains (≈ 196 MB at defaults, no OOM at 2 GiB) → false positive for this design if the load was reached |
| O6 | requests rejected (401 hash, 400 line, 500 `Invalid request`) or the job/map not set up as designed | invalid run: fix the harness, rerun |
| O7 | k outside the band but the holder confirmed | O1 with the arithmetic corrected (record B, e, generation sizes) |
| O8 | first OOM with D1 well below 75 % of the heap (D2/D3/D4 dominate) | transient- or other-holder-dominated → retry |
| O9 | plateau at 436,906 entries without OOM at an arm's heap | the count bound holding: the boundary (expected at 4 GiB and the JVM default), not a negative for the case |

**Stopping budget.** Per run: the arm's key cap (§2.4), or first OOM + 2,000 requests, or NM gone, or 45 min of fetch
loop, whichever first; then the 600 s hold and 300 s post-hold if the NM is up; ≤ 75 min per run (≈ 25 min expected).
Whole stage 2: ≤ 20 runs, ≤ 12 h of node time (one victim NodeManager per node at a time; a second free node of the five may take the plateau arms).
No escalation after an OOM beyond the listed budgets. After every run: no Hadoop daemon or YARN container left (`jps`,
`ps … NodeManager|ResourceManager|NameNode|DataNode|YarnChild|MRAppMaster`), attacker stopped, run dirs deleted except
logs, heap dumps analysed then deleted (keep size, sha256 prefix, findings).

### 2.8 Controls and intervention

All at the 2 GiB main condition unless named, same build, same flags, fresh start, liveness probe running. k₁ = the
failing k of the first T-2G run; fixed after that run and recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, NM heap 2 GiB | variant, L = 4,000, ≤ 400,000 keys | O1/O2 in 3/3, k ∈ [160 k, 245 k] |
| **T-1G** | 1 | defaults, 1 GiB | variant, L = 4,000, ≤ 200,000 | O1/O2, k ∈ [74 k, 120 k] |
| **T-3G, T-3.5G, T-4G** upward search | 1 each | defaults | variant, L = 4,000, ≤ 873,812 | 3 GiB: O1/O2, k ∈ [246 k, 371 k]; 3.5 GiB: O1 near the cap or O9; 4 GiB: **O9** (plateau ≈ 3.4 GiB, no OOM). Bisect once between the largest failing and the smallest surviving heap if they are > 0.5 GiB apart |
| **T-def** shipped heap | 1 | defaults, no NM heap setting (≈ 30 GiB) | variant, L = 4,000, ≤ 873,812 | **O9**: 436,906 entries, heap ≈ B + 3.37 GiB after GC, NM up, victim job succeeds — records that the shipped heap is out of reach |
| **CB** matched control: same entry count, short keys (V2) | 3 | defaults, 2 GiB | variant, **L = 80**, ≤ 873,812 keys (2 × N_cap) | no OOM; entries rise to exactly 436,906 and stay (FIFO past the cap); heap after GC ≈ B + 196 MB (± 5 %) = 18.7 × C with K ≤ C — the bypass gap without OOM (the OC-180/182 shape at its maximum); victim job succeeds |
| **CA** matched requests, one key (supporting) | 1 | defaults, 2 GiB | **same** mode: key_0 (L = 4,000) for 400,000 requests | no OOM; `IndexInformation` = 2; heap flat at B (± 20 MiB) — the growth needs distinct keys, not request bytes, connections or `sendfile` |
| **CC** low multiplicity + release attempt (supporting) | 1 | defaults, 2 GiB | variant, L = 4,000, k_C = ⌊0.7 × (k₁ − 1)⌋ keys; hold 600 s; stop file (application ends, token removed); post-hold 300 s; victim job | no OOM; heap after GC = B + k_C e ± 2 %, flat over the hold and **unchanged after the application ends** (entries outlive it); victim job: its few short-key entries are added (no eviction below the cap) — heap unchanged ± 2 %, job succeeds |
| **I1** intervention: charge the entry, not the payload (V4) | 3 | 2 GiB, **diagnostic build**: in `IndexCache` charge `getSize() + 2 × mapId.length() + 288` at add (`:132`) and subtract the same at both removals (`:153`, `:183`; the key is at hand in both), plus a log line `IndexCache (B8-I1) created`; diff saved; `hadoop-mapreduce-client-core` jar rebuilt with `mvn -o package -DskipTests` in a `copy-source.sh` copy and placed in a separate distribution copy; the loaded jar confirmed from the log line; the unpatched build must still give O1 | same as T-2G (variant, L = 4,000, 400,000 keys) | no OOM; every request HTTP 200; `IndexInformation` ≤ 1,262; heap flat at B ± 20 MiB; attacker keys churn through FIFO. Cost recorded: the victim job's short-key entries are charged 386 B (≤ 27,165 entries instead of 436,906) — its shuffle still succeeds |
| **I2** intervention: validate the map ID (supporting) | 1 | 2 GiB, **diagnostic build**: in `ShuffleChannelHandler.channelRead0` reject (HTTP 400) any map ID that `TaskAttemptID.forName` cannot parse or whose job differs from `job=`; diff saved; `hadoop-mapreduce-client-shuffle` jar rebuilt as for I1 | same as T-2G | no OOM; every variant request 400; `IndexInformation` = 1 (the reducer's A); heap flat at B; victim job succeeds (real fetchers send canonical IDs) |
| **I3** intervention: shipped knob (supporting) | 1 | 2 GiB, NM `mapreduce.reduce.shuffle.indexcache.mb=1` (changed **only in this arm**, V6 exception) | same as T-2G | no OOM; entries plateau at 43,690; heap ≈ B + 362 MB; cost: index re-reads for large shuffles (stage 4: 77 % of lookups re-read at P = 400) |

V-mapping: V1 = T-2G (3/3); V2 = CB (3/3, matched entry count and charge, short keys), CA and CC supporting; V3 =
`char[4000]` count / `IndexInformation` count / dump retained size vs K = `totalMemoryUsed` ≤ C (and CB's U = 18.7 C with
K ≤ C); V4 = I1 (3/3), I2 and I3 supporting; V5 = first error + dump at 1/2/3 GiB, GC log + histogram elsewhere; V6 =
every capacity setting default in T arms (§2.3); V7 = 1 and 2 GiB (standing rule) up to the largest failing heap (predicted
3.5 GiB); the JVM-default heap is predicted to survive (O9) and is reported as the boundary.

Open points for the owner (not design changes): (1) **heap boundary:** the count cap bounds the cache at ≈ 3.4 GiB, so the
endpoint is predicted only for NodeManager heaps ≤ ≈ 3.5 GiB; at the shipped JVM-default heap (¼ of RAM, ≈ 30 GiB here)
the NodeManager survives with ≈ 3.4 GiB pinned. Under the standing V7 rule a 2 GiB result is a deployment result; the
Result line will name the boundary. (2) If every OOM is caught on netty workers and the NM stays up (O3), the same owner
call as U2 applies. (3) **Not designed, noted:** the same unvalidated `map=` value also resolves `..` segments
(`URI.normalize`), so under `simple` auth — where `SecureIOUtils` skips the owner check — a job's signed URL could name
another application's map output on the node (`…/output/attempt_X/../../../../<user>/appcache/<app>/output/attempt_Y`);
a confidentiality question outside OOM-exp, not checked. (4) `OC-184` (in-flight index buffers, same cache) is a separate
case; stacking it on a filled cache would lower the OOM heap further but is not designed here.

Stage 3-b note (not part of the design): the trigger needs a **job submitter** (the shuffle secret is generated by the
submitting client and also reaches the job's own tasks), network access to the NodeManager's shuffle port, and the job
alive while it fetches; under Kerberos the same holds for any principal that may submit a job. Blast radius: the
NodeManager process (all containers on that node; its shuffle service), repeatable on every NodeManager that runs one of
the attacker's maps.

`sha256 of §1–§2 at freeze: d5ef0b43672461b621b35ed267de50555cf75867027b6ae97a8245cbfed3a0b8` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 was run by a fresh OOM-agent session working as Jingsong on **2026-12-06/07** on `pc91`; it paused for the usage limit 00:24–02:11 while the detached batch driver kept running (no run lost). Times are pc91's clock
(MST); daemon logs are UTC. The session checked the freeze first (sha256 of §1–§2 = `d5ef0b43…`, the stated hash), took
the node lock `/mydata/s4/NODE-LOCK` at 20:14, ran R0 at 20:21 and the last run ended at 02:13 (2026-12-07): **20 runs, ≈ 5.9 h of
node time**, within the ≤ 20 runs / ≤ 12 h budget of §2.7. Amendments after the freeze: **none to the design**;
implementation notes N1–N7 in [`amendments.md`](amendments.md) (harness, builds, dump-script fixes), plus k₁ and k_C
fixed after T-2G run 1 as §2.8 prescribes.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom/B8/harness/`): `IxFlood.java` (§2.5: `submit` builds
and submits the 1-map, 1-reduce hold job as `mallory`, reads the shuffle secret from the job's credentials, waits for the map
attempt and the reducer's reduce phase and writes a state file; `fetch` sends signed keep-alive `GET /mapOutput` requests
on 32 raw sockets with variant / same / suffix keys and logs per second), `run.sh` (one run: fresh format, NN/DN/RM at
1 GiB, the victim NodeManager in the foreground under an exit-status wrapper with the arm's heap and GC log / heap-dump
flags, sampler, liveness probe, attacker, hold, stop file, post-hold, victim jobs, endpoint extraction, dump analysis and
deletion), `batch.sh` + `spec.txt` (sequential driver, PID in `/mydata/s4/DRIVER-B8.pid`), `dump-analyze.sh` (JDK 8
`jhat` + OQL), `summarize.py` (one JSON line per run; all in [`logs/summary-all.jsonl`](logs/summary-all.jsonl)),
`excerpt.sh`, and `i1-i2.diff` (the I1 and I2 diagnostic patches). Excerpts per run in [`logs/`](logs/)`<run>/`.

**Environment (recorded per run).** `pc91` (`pc91.cloudlab.umass.edu`), 32 cores, Ubuntu 22.04, kernel
`5.15.0-203-generic`, 125.8 GiB RAM, 8 GiB swap partition (0 B used). The node's 3.4.2 distribution copied to
`/mydata/jingsong-oom/B8/hadoop`, unpatched; I1/I2 used the copies `hadoop-i1`/`hadoop-i2` (N2). OpenJDK `1.8.0_514`,
`+UseParallelGC`, compressed oops, no `-Xms`; NodeManager `MaxHeapSize` 1 / 2 / 3 / 3.5 / 4 GiB per arm and 30.0 GiB (32,210,157,568 B) at the
JVM default. The NodeManager ran in the login session's cgroup (`memory.max = max`). `ulimit -n` 65536 in the daemon and
attacker shells. `getconf.txt` in every run shows every §2.3 capacity setting at its shipped default
(`mapreduce.reduce.shuffle.indexcache.mb` unset → code default 10, logged `IndexCache created with max memory = 10485760`
in every unpatched run; `mapreduce.shuffle.max.connections` 0, `max.threads` 0, path cache 10485760 / 5 min / 16,
keep-alive off, `simple` auth, `yarn.acl.enable` false, `vmem-check-enabled` true), except the knob = 1 in I3.
`conf-diff.txt` shows only the bring-up settings of §2.3. 33 `ShuffleHandler Netty Worker` threads during each attack
(one per connection: 32 attacker sockets + the reducer). **B** (NM heap after full GC with the attacker application
running and an empty cache, R0) = **24.4 MB**. Attack rate ≈ 7,600–10,300 keys/s until the heap fills.

### 3.1 Runs and readings

**k** = entries in the cache at the first OOM, read from the OOM dump (count of `IndexCache$IndexInformation`; the count of
`char[4000]` agrees within 25); the attacker's count of HTTP-200 keys at its first failure is given as k_att (it includes
≈ 200 keys answered while the OOM dump was written). **K** = `IndexCache.totalMemoryUsed` in the dump, **C** =
`totalMemoryAllowed` = 10,485,760 in every unpatched run. "Live" = heap after full GC (`GC.class_histogram` Total) at the
end of the 600 s hold. **STW** = largest stop-the-world share over 60 s in `nm-gc.log`. Victim jobs = the two `sleep -m 4
-r 1` jobs as user `victim` after the attacker's application ended (§2.5).

| Run | Arm | Heap | Load reached | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability / calibration | 2 GiB | (a) A; (b) 10 variants, `A/x`, L = 4,050; (c) 20,000 variants; (d) 20,000 × key_0 | none (by design) | (a) HIT: `IndexInformation` 1 → 1; (b) +10 entries, HTTP 200; `A/x` → 500, no entry; L = 4,050 → **400**, no entry (D5); (c) 20,000 keys in 2.6 s → **20,011** entries; dump **20,014** `char[4000]`; K = 480,264 = 24 × 20,011; key_0's live path `NioServerSocketChannel` → `ShuffleChannelInitializer` → `ShuffleChannelHandlerContext` → `IndexCache` → `ConcurrentHashMap` → node → `String`; Δlive 8,709 B/key, of which the entry's own objects ≈ 8,288 B (`char[4000]` 8,016 + String + CHM/LBQ nodes + `IndexInformation` + `SpillRecord` + 2 buffers + `byte[24]`: **e = 8,289 confirmed for D1**), the rest bounded holders (D2 path-cache strings/URIs, netty queues; N3); (d) entries unchanged, live +2.4 MB; **B = 24.4 MB**; victim jobs 2/2 OK; vmem rule not applied |
| T2G-1 | **T-2G** | 2 GiB | k_att 250,946 | **OOM** `GC overhead limit exceeded` in `Container Monitor` (`ProcfsBasedProcessTree.getProcessList` ← `ContainersMonitorImpl$MonitoringThread.run:539`) → `YarnUncaughtExceptionHandler` → `ExitUtil.halt(-1)`; `Halting due to Out Of Memory Error...`; **NM exit 255**, 2 s later | **k = 250,773** (250,792 `char[4000]`); **K = 6,018,360 ≤ C**; D1 = k × e = 2.08 GB = **96.8 %** of the heap; 93 s into the attack; no HTTP 500 before the exit (connections dropped); STW 0.98; 356 full GCs |
| T2G-2 | T-2G | 2 GiB | k_att 251,924 | **OOM** first caught on a netty worker (`Shuffle error. Channel id`, `ExecutionError: OutOfMemoryError: GC overhead limit exceeded` in the path-cache loader ← `getMapOutputInfo:345` ← `populateHeaders` ← `channelRead0`), **71 HTTP 500** from k_att 251,146 (bodies empty or `Error Reading IndexFileGC overhead limit exceeded`), 156 OOM lines; then uncaught in `Container Monitor`, `JvmPauseMonitor`, `Node Resource Monitor` → `halt(-1)` 119 s after the first OOM; **NM exit 255** | **k = 250,753**; K = 6,017,976; 96 s into the attack; STW ≥ 0.99; 886 full GCs |
| T2G-3 | T-2G | 2 GiB | k_att 250,998 | **OOM** uncaught in `Container Monitor` → `halt(-1)` 2 s later, **NM exit 255**; 3 HTTP 500 | **k = 250,591**; K = 6,014,160; key_0 referenced by a `ConcurrentHashMap$Node` (the chain's later part lost to a script bug, N6); 97 s; STW 0.98 |
| T1G-1 | **T-1G** | 1 GiB | k_att 123,987 | **OOM** caught on netty workers (14 HTTP 500 from k_att 123,812; 2 `Error Reading IndexFile`), then `Container Monitor` → `halt(-1)` 9 s later; **NM exit 255** | **k = 123,592**; K = 2,966,112; key_0 ← `ConcurrentHashMap$Node` (← node table) and `LinkedBlockingQueue$Node` (the FIFO queue): only `IndexCache`; D1 = **95.4 %** of the heap; 61 s; STW 0.97 |
| T3G-1 | **T-3G** | 3 GiB | k_att 379,290 | **OOM** caught on netty workers (12 HTTP 500 from k_att 378,374), then `Container Monitor` → `halt(-1)` 23 s later; **NM exit 255** | **k = 378,054**; K = 9,073,248; key_0 ← CHM node and LBQ node; D1 = **97.3 %**; 129 s; STW ≥ 0.99 |
| T3.5G-1 | **T-3.5G** | 3.5 GiB | 705,202 keys in the 45-min fetch budget (N7) | **no OOM**; NM up | entries = **436,906** (the count cap; FIFO evicts) from k ≈ 437 k on; live **3,649.6 MB** of 3,758 MB (97 %); 3,428 full GCs, **STW ≈ 1.0** over the worst 60 s (service-loss criterion met while the attack runs; the GC-overhead limit never trips because each full GC frees the evicted entries); attack rate fell from ≈ 7,600 to ≈ 90 keys/s; NM web probe 723/723 (max 2.0 s); after the application ended, live 3,648.5 MB (pinned); victim jobs 2/2 OK (20.0 / 21.1 s) |
| T4G-1 | **T-4G** | 4 GiB | 873,812 keys in 298 s | **no OOM** (O9) | entries 436,906; live 3,653.9 MB (end of hold), 3,651.4 MB after the application ended; STW 0.91 in the worst 60 s during the attack, then stable; probe 285/285; victim jobs 2/2 OK |
| Tdef-1 | **T-def** (shipped heap) | 30.0 GiB (`MaxHeapSize` 32,210,157,568) | 873,812 in 56 s | **no OOM** (O9) | entries 436,906; live 3,667.8 MB → 3,654.1 MB after the application ended (12 % of the heap); STW 0.08; victim jobs 2/2 OK |
| CB-1..3 | **CB** short distinct keys (L = 80) | 2 GiB | 873,812 keys (2 × N_cap) in 24 s | **none** 3/3 | entries **436,906** (cap, FIFO); live **254.4 / 254.5 / 257.1 MB** (B + ≈ 230 MB = 21.9 × C, K = 10,485,744 ≤ C; predicted B + 196 MB ± 5 %: 17 % higher, ≈ 526 B per entry); STW ≤ 0.06; probe 231/231; victim jobs 2/2 OK in each |
| CA-1 | **CA** one key (key_0, L = 4,000) | 2 GiB | 400,000 requests in 6.9 s | **none** | `IndexInformation` = **2** (A + key_0); live 30.7 MB (B + 6 MB); victim jobs OK |
| CC-1 | **CC** k_C = 175,661 + release attempt | 2 GiB | 175,661 keys in 14 s | **none** | entries 175,662; live **1,487.7 MB** at the end of the hold (predicted B + k_C e = 1,480.4 MB, +0.5 %), **1,484.7 MB after the application ended** (stop file → FINISHED → `stopApplication`): the entries outlive it; victim jobs OK, +8 short-key entries |
| I1-1..3 | **I1** charge the entry (diagnostic build, `IndexCache (B8-I1) created` in each NM log) | 2 GiB | 400,000 variant keys in 26–28 s, all HTTP 200 | **none** 3/3 | entries **1,261** (predicted ≤ 1,262; FIFO churns); live 76.5 / 76.5 / 55.0 MB at the end of the hold, **51.1 / 51.4 / 51.0 MB** after the post-hold (B + 27 MB: D1 = 10.5 MB, the rest D2/netty; the prediction's "B ± 20 MiB" is exceeded by ≈ 7 MB, far from any OOM); STW ≤ 0.05; victim jobs 2/2 OK each (their short keys charged 386 B, entries 1,269) — the unmodified build gives the OOM 3/3 (T-2G) |
| I2-1 | **I2** validate the map ID (diagnostic build, `ShuffleChannelHandler (B8-I2) loaded`) | 2 GiB | 400,000 requests | **none** | every request **HTTP 400** `B8-I2: invalid map id`; entries **1** (the reducer's A); live 31.2 MB; victim jobs 2/2 OK (real fetchers send canonical IDs) |
| I3-1 | **I3** shipped knob `mapreduce.reduce.shuffle.indexcache.mb` = 1 (this arm only) | 2 GiB | 400,000 keys, all 200 | **none** | NM log `max memory = 1048576`; entries **43,690**; live **395.2 MB** (predicted B + 362 MB = 386 MB, +2 %); victim jobs OK |

**Per-entry slope (U vs K).** At every reading the cache's heap is entries × 8,289 B (R0 calibration; plateaus: (3,649.6 −
24.4) MB / 436,906 = 8,297 B per entry) while K charges 24 B per entry: U/K = 345. At the OOM, K = 2.97 / 6.01 / 9.07 MB
(1 / 2 / 3 GiB) is below C every time; at the cap K = 10,485,744 B = C − 16 while U = 3.62 GB. With 80-character keys
(CB) the same count costs ≈ 526 B per entry (U = 21.9 × C): the bypass gap exists for any key, the request-sized key makes
it reach the heap.

### 3.2 Deviations from the design and notes

1. **k 2–3 % above every predicted band** (row **O7**; holder confirmed by the dumps): 123,592 vs [74 k, 120 k] at 1 GiB,
   250,591–250,773 vs [160 k, 245 k] at 2 GiB, 378,054 vs [246 k, 371 k] at 3 GiB. Two inputs of §2.4 were off: B was
   24.4 MB (not 40–100 MiB), and Parallel GC's `GC overhead limit exceeded` fired with the cache at 95–97 % of the heap,
   above the H − H/30 upper bound. With B = 24.4 MB and 98 % usable, k = 250,950 at 2 GiB. e (8,289 B) held.
2. **The first OOM was `GC overhead limit exceeded`** in every OOM run, never `Java heap space` (both were predicted). In
   3 of 5 runs it was first caught on netty workers (HTTP 500, NM up for 9–119 s), then hit `Container Monitor`; every run
   ended in `halt(-1)` (O1 + O2 together). No kernel OOM kill (`dmesg`).
3. **3.5 GiB thrashed instead of failing** (O4 + O9): the cache reached the count cap and FIFO eviction kept each full GC
   productive enough that the GC-overhead limit never tripped. The shuffle served ≈ 90 keys/s for 45 min (service-loss
   criterion met during the attack); the NodeManager survived and served the victim jobs afterwards. One run only.
4. **I1's heap 7 MB above its "B ± 20 MiB" prediction** (other bounded holders, row 3.1). The OOM is removed in 3/3; the
   cost (victim short keys charged 386 B) did not affect the victim jobs.
5. **Instruments**: the dump script's holder-chain query failed on T-2G runs 1–2 and printed only the first referrer on run 3
   (N5, N6); the chain is shown for R0 (live path), T-1G and T-3G (CHM node and LBQ node only). All 6 dumps were analysed
   and deleted (`logs/deleted-dumps.txt`).
6. **Not run / not tested**: the `..` resolution of the map ID (§2.8 owner point 3, a confidentiality question outside
   OOM-exp); OC-184 stacking.

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment`. V1: T-2G 3/3 (k = 250,773 / 250,753 / 250,591), plus T-1G
  and T-3G 1/1, all ending in the NodeManager's exit (O1/O2). V2: CB 3/3 (same entry count and charge, short keys: no OOM,
  U = 21.9 × C), with CA and CC supporting (one key: 2 entries; 70 % of k: flat, no OOM). V3: dump counts of
  `IndexCache$IndexInformation` and `char[4000]` and the histogram live heap against `IndexCache.totalMemoryUsed` (K ≤ C in
  every dump). V4: I1 3/3 no OOM at matched load (all keys accepted), I2 and I3 supporting. V5: the first error with its
  thread and stack in every OOM run, and dumps at 1, 2 and 3 GiB with the cache at 95–97 % of the heap. V6: every capacity
  setting at its shipped default in all T arms (`getconf.txt`; the index-cache knob unset → 10 MiB). V7: 1 and 2 GiB
  (standing rule) up to **3 GiB, the largest failing heap**; 3.5 GiB, 4 GiB and the JVM-default 30.0 GiB do not reach the
  endpoint — the boundary (owner ruling 2026-12-06: a heap boundary below the JVM default still counts).
- **Reason:** the NodeManager's MapReduce shuffle service keeps one `IndexCache`, keyed by the raw `map=` string of each
  signed fetch. `Path` normalisation maps every `//` and `./` spelling of a map ID to the same index file (R0: 10 variants →
  10 entries, `A/x` → 500), so a job submitter holding its own job's shuffle secret can add one entry per spelling.
  `mapreduce.reduce.shuffle.indexcache.mb` (10 MiB) charges 24 B per entry for the index record and nothing for the key
  or the entry objects, so 4,000-character keys cost 8,289 B each against a 24-B charge (345×). Before the counter reaches
  its limit the cache grows to 3.62 GB; any NodeManager heap below ≈ 3.5 GiB fills first. At 1–3 GiB the NodeManager ran
  out of heap 1–2 min into the attack, and an OOM in the container monitor halted it (`halt(-1)`, exit 255), ending every
  container and the shuffle service on the node. Entries outlive the application (CC), so the heap stays pinned after the
  job ends. Short keys (CB), one repeated key (CA) and a lower count (CC) stay below the heap; charging the entry (I1) or
  validating the map ID (I2) removes the growth. Interpretation: accounting-mismatch bypass — a byte limit that counts
  payload, not entries, made request-controlled by an unvalidated, unnormalised key.
- **For retry:** not applicable.
- **Owner notes:** (a) **heap boundary**: the endpoint needs a NodeManager heap ≤ 3 GiB (none at 3.5 GiB; at the shipped
  ≈ 30 GiB default the NM keeps ≈ 3.65 GB pinned and stays up); the Result line names it. (b) At 3.5 GiB the attack caused
  45 min of ≈ 100 % GC (shuffle service near-stopped) without OOM (one run). (c) k was 2–3 % above the bands (O7). (d) The
  `..` resolution of the map ID (other applications' map outputs under `simple` auth) is a confidentiality question outside
  OOM-exp, not tested.
- **Node state:** `pc91` after the last run (checked 2026-12-07 02:15 MST): no process of ours (Hadoop daemon, YARN
  container, attacker, `jhat`, batch driver); node lock `/mydata/s4/NODE-LOCK` and `/mydata/s4/DRIVER-B8.pid` removed; all
  6 heap dumps deleted after analysis. `/mydata/jingsong-oom/B8/` holds ≈ 64 MB: `runs/` (20 run folders with logs only;
  NM local dirs, HDFS data and name dirs deleted), `harness/` (sources, `ixflood.jar`, spec, `i1-i2.diff`), `batch.log`,
  build logs. The distribution copies (`hadoop`, `hadoop-i1`, `hadoop-i2`, 1.1 GB each) and the source copy `src/`
  (331 MB) were deleted; they can be recreated from `/mydata/jingsong-s4/hadoop-base` plus `harness/i1-i2.diff`.

