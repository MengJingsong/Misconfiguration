# U12 — RMAppImpl.submissionContext: every queued application keeps its whole AM launch context in the ResourceManager heap, bounded only per request (128 MiB of wire) and per count (10,000 apps), so one job submitter's pending applications fill the heap  <!-- file: hadoop/cases/RMAppImpl.submissionContext--am-launch-context-kept-per-app/RMAppImpl.submissionContext--am-launch-context-kept-per-app.md -->

| Field | Value |
|---|---|
| Case ID | `U12` = `hadoop:U12` (U = unprotected-accumulation case: memory no control's contract covers; README "ID prefixes"; number 12 = triage rank 12 of the extended wave 1, node-requirements.md ruling of 2026-12-06) |
| From | `hadoop:OC-198` of the phase 1 OOM candidate list (triage 2026-12-06 rank 2, wave-1 rank 12); duplicates `hadoop:OC-196` and `hadoop:OC-259`, already closed as "duplicate of OC-198" (owner 2026-12-06); what of them this design covers is in §1.2 |
| Phase-1 case file | [`mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous.md) (Jingsong, order 50; its stage-5 draft named this RM holder) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read at `systems/hadoop/source/` of this repository, unmodified); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (nothing run on any node; JIRA read-only) |
| Stage 2 (verify) | fresh OOM-agent stage-2 session working as Jingsong, 2026-12-07, on `pc82` (13:42–19:46 MST; 27 runs; one amendment A1; §3–§4) |
| Verdict | **true positive** — `verified-OOM · deployment` (§4) |
| Client type | malicious — submitApplication with an AM launch context of 699,050 bogus local-resource entries (16 MiB) per app, repeated; pathological request sized to the frame limit (owner rule 2026-12-08) |

**Domain:** ResourceManager Java heap (one budget; no direct memory, no container). **Direction:** unprotected accumulation
· retention, with a wire-to-heap amplification (§2.1). **Regime:** default (shipped `*-default.xml` and
`capacity-scheduler.xml`, bring-up settings only, `simple` auth, RM recovery off). **Main budget:** 2 GiB RM heap (V7 ideal);
upward 4, 8, 16 GiB and the JVM default (no heap variable: ¼ of RAM, 30.0 GiB on a 125 GiB node). **Node needs:** 1 x86
node with the 3.4.2 build and 125 GiB RAM (the JVM-default RM heap must resolve to 30.0 GiB), ≥ 32 cores, ≈ 25 GiB free on
`/mydata`; RM + 1 NodeManager only (no HDFS); ≈ 5.5 h of node time (cap 6.5 h), ≤ 32 runs.

## Summary

- **Conclusion (stage 2): true positive, `verified-OOM · deployment`.** On `pc82` at shipped defaults (`simple` auth), one job
  submitter queued applications behind another user's running application; each carried an AM launch context of 16 MiB of
  minimal local-resource entries and cost the RM **181.5 MB of heap** (10.8 × its wire bytes). The RM hit `OutOfMemoryError`
  at **k₁ = 8 queued applications at 2 GiB (3/3)**, 18 / 36 / 73 at 4 / 8 / 16 GiB and **136–137 at the shipped 30.0 GiB
  default heap (3/3)**, every one inside the R0-refined band: first in the IPC handler parsing the next submission (caught; the RM
  stays up in full-GC thrash, other users' calls taking up to 61 s at 2 GiB and 326 s at the default heap), and at 16 GiB and in two default-heap runs
  then in an IPC Reader, after which the RM terminated itself (exit 1) or wedged in its own shutdown. The restarted RM had
  forgotten every application (recovery off). Applications **submitted and killed at once** do the same (k_done = 8 at 2 GiB, 3/3; one run halted the RM, exit 255): YARN-65's cleanup leaves the whole AM spec in the stale PB `proto`. Controls without OOM: 4 queued apps held 300 s (3/3), the same
  16 MiB requests rejected before an `RMAppImpl` exists (3/3). Intervention: the Router's 1 MB context-size check run in the
  RM (I1) rejects every crafted submission and keeps the heap at B (3/3) while small apps and a stock MR job still pass.
- **Root cause (stage 2):** the RM keeps each waiting application's whole parsed submission context (`RMAppImpl.submissionContext`
  → `proto` → `amContainerSpec_`) and no control bounds its bytes, per application or in total: the 128 MiB RPC frame limit
  counts one request's wire bytes, `maximum-applications` (10,000) and `max-completed-applications` (1,000) count applications,
  and the 1 MB size check upstream wrote for this (YARN-8972) runs only in the optional Router. For completed applications, `clearUnusedFields` (YARN-65) clears only the `ApplicationSubmissionContextPBImpl` builder, not the parsed `proto` that still holds the AM spec, and leaves the decoded environment in `applicationSchedulingEnvs`.
- **Hypothesis under test (stage 1).** The ResourceManager keeps each submitted application's whole
  `ApplicationSubmissionContext` — including the AM `ContainerLaunchContext` (local resources, environment, commands,
  service data, tokens) — for as long as the application is pending or running (`RMAppImpl.submissionContext`,
  `RMAppImpl.java:139`, `:450`). Nothing on the RM bounds the size of that context: `ClientRMService.submitApplication`
  checks only the 12,800-byte `tokensConf` (`ClientRMService.java:641-653`); the only byte bound is the RPC frame limit
  `ipc.maximum.data.length` = 128 MiB per request (`Server.java:2452-2455`), which charges wire bytes; and the counts that
  bound how many contexts are kept (CapacityScheduler `maximum-applications` = 10,000 pending + running; 1,000 completed
  apps) do not look at their size. Applications beyond the queue's 10 % AM share wait in ACCEPTED with their context
  (`AbstractLeafQueue.java:876-890`). A protobuf context of many small entries is also ≈ 11× larger on the heap than on
  the wire (one local resource: 24 wire bytes, ≈ 261 heap bytes in 7 objects; §2.4). So one job submitter that queues
  applications whose AM context carries 16 MiB of small local-resource entries makes the RM hold ≈ 180 MB per
  application, and **k ≈ 9 queued applications fill a 2 GiB RM heap (band 6–12), k ≈ 141 the shipped 30.0 GiB default
  (93–188)**, far below every count limit.
- **Predicted endpoint:** `java.lang.OutOfMemoryError` (`Java heap space` or `GC overhead limit exceeded`) in the RM after
  k₁ accepted applications — first, most likely, in the `IPC Server handler … on default port 8032` that parses
  submission k₁ + 1 (caught by `ipc.Server`, the client gets a `RemoteException`; the RM stays up with its heap pinned by
  the queued contexts: O1), possibly followed by an OOM in the `AsyncDispatcher` or another RM thread, which shuts the RM
  down or halts it (O2). Either is an OOM endpoint (owner ruling 2026-12-06). Every user of the cluster loses the RM; with
  recovery off (default) a restart forgets every application.
- **Second claim (arm T-done).** When an application ends, `clearUnusedFields` calls
  `submissionContext.setAMContainerSpec(null)` (`RMAppImpl.java:1897-1900`, from YARN-65), but in the PB implementation that
  only clears the builder: the parsed `proto` field still references the original message with the whole AM spec until
  `getProto()` is called again (`ApplicationSubmissionContextPBImpl.java:104-109`, `:168-182`, `:327-334`), and nothing calls
  it on a completed app with the default `NullRMStateStore`. The decoded AM environment is kept anyway in
  `RMAppImpl.applicationSchedulingEnvs` (`:153`, `:515-520`), which is never cleared. If the R0 calibration confirms either
  residue, applications that are **submitted and killed at once** (no pending state, no AM share needed) fill the heap
  through the 1,000-entry completed-app list.
- **Root cause claimed:** no RM-side bound on the bytes of the submission contexts it keeps — per application or in total.
  The 1 MB `ApplicationSubmissionContext` size check that upstream wrote for this DoS (YARN-8972) lives only in the optional
  Router (`RouterServerUtil.java:685-706`, `yarn.router.asc-interceptor-max-size`), YARN-1546 ("Prevent DoS of
  ApplicationClientProtocol by putting in limits", naming "unbounded submit-app payload: … ContainerLaunchContext fields")
  is open since 2013, and the MapReduce cache-count limits are client-side and off (`mapreduce.job.cache.limit.*` = 0).
  Interpretation: suspected design gap / implementation defect (unprotected accumulation).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-07)

> | OC-198 | 2026-12-03 | `mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous` | autonomous | ResourceManager RMAppImpl.submissionContext AM ContainerLaunchContext localResources (all N distributed-cache resources of each pending/running MR app) [details](runs/p1-hadoop-2026-11-24.md#oc-198) | — | open |

> | OC-196 | 2026-12-03 | `mapreduce.job.cache.limit.max-resources-mb-addFile-totalConfigSizeBytes--autonomous` | guided | Job's full local-resource map in ContainerLaunchContext copies: RM RMAppImpl submission context (pending/running apps) and NM ContainerImpl.launchContext + resourceSet per container [details](runs/p1-hadoop-2026-11-24.md#oc-196) | ['CP-1', 'CP-7', 'CP-12', 'CP-15'] | duplicate of OC-198 (triage 2026-12-06; owner 2026-12-06) |

> | OC-259 | 2026-12-06 | `yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous` | autonomous | RM heap: RMAppImpl.submissionContext of apps in RMContext (pending, and the 1,000 completed incl. apps rejected by StoreLimitException) [details](runs/p1-hadoop-2026-11-24.md#oc-259) | — | duplicate of OC-198 (triage 2026-12-06; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-198`): "YARNRunner adds every cache file/archive to the AM launch context
(YARNRunner.java:553,562); RMAppImpl keeps it (RMAppImpl.java:139,450) and clears the AM spec only in FinalTransition
(RMAppImpl.java:1515,1897-1899). No RM count/size check; only ipc.maximum.data.length=128 MiB per submission
(core-default.xml:2586); the per-job count key is off by default. ~0.5-1 KB heap per resource: a job with 100k cache files
~50-100 MB of RM heap; 20-40 such jobs pending/running at once (CapacityScheduler admits up to 10,000) ~1-4 GB." OC-196 adds
the NodeManager copies; OC-259 adds "the 1,000 completed incl. apps rejected by StoreLimitException" (ZooKeeper store).

Triage (`runs/triage-2026-12-06.md`, rank 2): default-reachable "yes (checked: only `tokensConf` is size-checked at submit,
`ClientRMService.java:641-655`; context kept until the app ends, `RMAppImpl.java:139`, `:450`, `:1897-1900`)"; single node;
daemon RM; lowest 3-b level "job submitter"; "Size: up to 128 MiB per app as protobuf bytes. More once the environment is
decoded into Strings … About 10–16 pending apps fill a 2 GiB RM heap (estimate). Apps past the default 10 % AM-resource share
wait in ACCEPTED, so they stay. … Run: minutes. Arm: finished apps. `clearUnusedFields` drops the AM spec, but the PB object
may keep the original proto (not checked)". Notes 7: "the per-app sizes are estimates. I did not check whether finished apps
keep the original proto."

**Checked against the source (§2.1); corrections and additions to the rows:**
- **Per-resource heap.** It depends on the string lengths, not on a fixed 0.5–1 KB: a minimal local-resource entry is 24
  bytes on the wire and ≈ 261 bytes of heap (7 objects: map entry, key `ByteString` + `byte[]`, `LocalResourceProto`,
  `URLProto`, file `ByteString` + `byte[]`); a MapReduce cache-file entry with a 45-character `file://` path is ≈ 92 wire
  bytes and ≈ 344 heap bytes. 100k MapReduce cache files are therefore ≈ 35 MB of RM heap per job, not 50–100 MB (§2.4).
- **128 MiB per app is not the useful size.** One 128 MiB submission of minimal entries parses into ≈ 1.4 GB inside one IPC
  handler: at 2 GiB that is a single-request OOM, a different mechanism (transient parse) from the retention this case
  claims. The design queues 16 MiB contexts (≈ 180 MB each), so the heap fills with retained contexts while each parse stays
  well below it (§2.4, row O6 guards the distinction).
- **The environment** is decoded in the `RMAppImpl` constructor (`RMAppImpl.java:515-520`) through
  `ContainerLaunchContextPBImpl.initEnv`, which weak-interns every key and value (`ContainerLaunchContextPBImpl.java:387-398`),
  and is copied again into each scheduler attempt's `AppSchedulingInfo.applicationSchedulingEnvs` (`AppSchedulingInfo.java:104`,
  `:124`; `SchedulerApplicationAttempt.java:239`). Local resources, commands, service data and tokens are never decoded by the
  RM before a launch (only `AMLauncher.java:197` reads the spec), so they stay as parsed protobuf objects.
- **Finished apps (the triage's open question), read but not run:** `setAMContainerSpec(null)` runs `maybeInitBuilder()` and
  `builder.clearAmContainerSpec()` and nulls the cached wrapper (`ApplicationSubmissionContextPBImpl.java:327-334`,
  `:176-182`); the `proto` field, filled by the RPC parse (`:87-92`), is replaced only by `getProto()`/`mergeLocalToProto()`
  (`:104-109`, `:168-174`), which `hashCode`, `equals` and `toString` also call (`:113`, `:121`, `:128`). No RM path found
  calls them on a completed application with the default `NullRMStateStore` (`ResourceManager.java:835`; the store's
  `pruneAppState` builds a new context for the store's copy only, `RMStateStore.java:311-335`). So a completed application
  probably keeps its whole AM spec through the stale `proto`, and certainly keeps the decoded environment in
  `RMAppImpl.applicationSchedulingEnvs` (`:153`), which `clearUnusedFields` does not touch. R0 measures both (§2.5);
  arm T-done follows the result.
- **Count limits act after the object exists** (as the triage says): the `RMAppImpl` is created and put into `RMContext`
  (`RMAppManager.java:562-576`) before the scheduler's `maximum-applications` check; an application over the limit becomes
  FAILED and stays as a completed app (OC-259's point). The design stays far below 10,000 (k ≤ 200), so this is not used.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-198` | RM `RMAppImpl.submissionContext` → AM CLC `localResources` of pending/running apps | **yes (primary):** arms T (crafted minimal entries through the public `YarnClient` API) and ST (stock MapReduce client, 200,000 distributed-cache files per job) |
| `OC-196` RM part | same RM holder | yes (same as OC-198) |
| `OC-196` NM part | `ContainerImpl.launchContext` + `ResourceSet` per container on the NodeManager | **no**: that is open row `OC-200` (a separate holder); here no crafted application is ever launched |
| `OC-259` pending part | RM heap: submission contexts of pending apps | yes (as OC-198), plus the completed-app residue (arm T-done) |
| `OC-259` ZooKeeper part | apps rejected by `StoreLimitException` kept among completed apps | **no**: needs `yarn.resourcemanager.recovery.enabled=true` with `ZKRMStateStore` and a ZooKeeper server (non-default; node-requirements.md) |

Stage 1 marks `OC-198` `picked: U12` in the candidate list; `OC-196` and `OC-259` are already closed as duplicates.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous` (order 50; constraint
  `mapreduce.job.cache.limit.max-resources`, default 0 = off; check `JobResourceUploader.java:599-600` in `LimitChecker.addFile`,
  reached only when one of the three cache limits is > 0, `:498-501`). Stage-3 estimate `negative` (the key counts files, not
  bytes). It is a **client-side** MapReduce check: the RM never reads the key, and any YARN client (or an MR client that leaves
  it at 0) submits any number of local resources.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous.md`,
  2026-12-03): "weak true negative" (unit: does not cap; cluster: undetermined); it measured HDFS staging and NodeManager
  local-dir bytes. It did not look at the RM heap. No prior measurement of this holder exists.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-07, 20:20–20:33 UTC, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P`), requests ≥ 3 s apart. Raw JSON in `jira/` here (`q1.json`–`q16.json`,
issue files `<KEY>.json`); query script `scripts/jq.sh`.

| # | JQL (after `P AND` unless it names a project) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "clearUnusedFields"` | 0 | — |
| q2 | `text ~ "submissionContext" AND (OutOfMemoryError OR OOM OR heap)` | 2 | MAPREDUCE-2649 (2011, finished apps on the RM), YARN-7386 (duplicate strings, incl. `ContainerLaunchContextPBImpl.environment`) — related |
| q3 | `project = YARN AND text ~ "ContainerLaunchContext" AND summary ~ (size/large/memory/limit)` | 4 | **YARN-1546**, YARN-1548, **YARN-8972**, **YARN-65** |
| q4 | `text ~ "ContainerLaunchContext" AND (OutOfMemoryError OR OOM)` | 4 | none (YARN-8849, YARN-6523, YARN-2934, YARN-5501) |
| q5 | `text ~ "applicationSchedulingEnvs"` | 2 | YARN-7494 (introduced the scheduling envs, 3.2.0), YARN-11026 — related (origin of the env copy) |
| q6 | `project = YARN AND summary ~ (ResourceManager/RM) AND summary ~ (OOM/OutOfMemory/"out of memory"/"memory leak")` | 2 | YARN-3857 (RM leak in SIMPLE mode, client-token secrets, fixed), YARN-11808 (opportunistic requests) — none |
| q7 | `summary ~ ("distributed cache"/"local resources"/localResources) AND summary ~ (memory/OOM/heap/number/limit/many)` | 8 | **MAPREDUCE-6690** (client-side limits), **YARN-5192** (server-side localization limits, open); rest NM localization |
| q8 | `text ~ "mapreduce.job.cache.limit.max-resources"` | 0 | — |
| q9 | `project = YARN AND summary ~ ("submission context"/ApplicationSubmissionContext) AND summary ~ (size/large/limit/memory/OOM)` | 2 | YARN-8972, **YARN-3934** |
| q10 | `project = YARN AND text ~ "max-completed-applications" AND (memory/OOM/heap)` | 41 | YARN-65, YARN-4464 (default 10,000 → 1,000), YARN-7150; rest off point |
| q11 | `project = YARN AND summary ~ ("pending applications"/"accepted applications"/"pending apps") AND summary ~ (memory/OOM/heap)` | 0 | — |
| q12 | `text ~ "setAMContainerSpec"` | 12 | YARN-65, YARN-5028 (store trims completed apps), YARN-7786 (YARN-65 regression, NPE) — related |
| q13 | `project = YARN AND text ~ "localResources" AND text ~ "ResourceManager" AND (OutOfMemoryError/heap)` | 0 | — |
| q14 | `text ~ "distributed cache" AND text ~ "ResourceManager" AND (OutOfMemoryError/OOM)` | 0 | — |
| q15 | `project = YARN AND summary ~ (DoS/"denial of service")` | 5 | YARN-1545 umbrella, YARN-1546, YARN-1547, YARN-1548, YARN-8972 |
| q16 | `project = YARN AND text ~ "ApplicationSubmissionContext" AND (OutOfMemoryError/OOM)` | 2 | none (YARN-2934, YARN-9761) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale, stage-1 reading) |
|---|---|---|---|
| **YARN-1546** "Prevent DoS of ApplicationClientProtocol by putting in limits" (2013-12-27) | **Open**, 0 comments | "Unbounded submit-app playload: queueName, ContainerLaunchContext fields etc in ApplicationSubmissionContext" | **partial at most**: names the unbounded CLC payload on submit as a DoS point (the trigger), but no holder, no retention, no memory |
| **YARN-8972** "[Router] Add support to prevent DoS attack over ApplicationSubmissionContext size" (2018-11-05) | Fixed 3.4.0 (in 3.4.2) | a Router interceptor rejects an ASC whose serialized size ≥ `yarn.router.asc-interceptor-max-size` = 1MB (`RouterServerUtil.java:685-706`, `yarn-default.xml:5213-5220`); "Since its optional lets add this" (Bibin Chundatt, 2018-11-07) | **related**: the bound exists, but only in the optional Router (federation off by default, `yarn-default.xml:3746-3747`); the RM itself has none. Basis of intervention I1 |
| **YARN-65** "Reduce RM app memory footprint once app has completed" (2012-03-08) | Fixed 2.9.0 / 3.0.0-beta1 (commit `06e5a7b5cf1`, 2017-09-26; in 3.4.2) | "the `submissionContext` in RMAppImpl contains references to protocolbuffer objects … that probably aren't necessary to keep around once the application has completed"; the fix added `clearUnusedFields` (`setAMContainerSpec(null)`) | **related** for the pending claim (completed apps only); for arm T-done, if R0 shows the stale `proto` keeps the AM spec, the fix is **incomplete** (stage 3-a decides) |
| **YARN-3934** "Application with large ApplicationSubmissionContext can cause RM to exit when ZK store is used" (2015-07-17) | Open | a job "that refers to lots of distributed cache files with long HDFS path" exceeds the ZooKeeper znode limit; "As of now there are no checks for the size of ApplicationSubmissionContext while processing submitApplication in RM" (Sunil G) | **related**: same trigger (large CLC from many cache files), different holder and endpoint (ZK store write failure, non-default store) |
| MAPREDUCE-6690 "Limit the number of resources a single map reduce job can submit for localization" (2016-05-06) | Fixed 2.9.0 / 3.0.0-alpha1 | client-side limits (the phase-1 constraint); "There should be a separate effort to enforce limits at the YARN layer on the server side" → YARN-5192 | related (client side, off by default) |
| YARN-5192 "Limit the number of resources a container can localize" (2016-06-02) | Open, 0 comments | server-side localization limits for the NodeManager | related (NM localization, not RM memory) |
| YARN-4464, YARN-5028, YARN-7386, YARN-7494 | Fixed | lower `max-completed-applications` (memory and recovery time), trim the store copy of completed apps, intern env strings, add scheduling envs | related (background for T-done and the env copies) |

Git history after the pin: the local history clone `~/jira-s3/hadoop-history.git` is not on the stage-1 node; GitHub's API
(`/repos/apache/hadoop/commits?sha=trunk&since=2025-07-01`, read on 2026-12-07) lists **no** commit on `RMAppImpl.java`,
`RMAppManager.java` or `ApplicationSubmissionContextPBImpl.java`, and two unrelated ones on `ClientRMService.java` (YARN-12056
filter locking, YARN-12039 container report lookup). No upstream fix after 3.4.2; stage 3-a re-checks with the history clone.

Documented? `core-default.xml:2585-2591` presents `ipc.maximum.data.length` as the protection "to avoid possible OOMs";
`capacity-scheduler.xml:17-22` bounds "Maximum number of applications that can be pending and running" by count;
`yarn-default.xml:854-855` bounds completed applications by count; nothing documents that each pending application's launch
context stays on the RM heap or warns about its size. Not `documented`.

**Stage-1 prior-art verdict:** `new`, with YARN-1546 (open) as a possible **partial** (stage 3-a decides). Picked as a normal
candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — retention**, with a wire-to-heap amplification; technique notes: [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) "Picking and sizing" for the count × size product, [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" for wire bytes vs heap bytes)

Paths below: RM = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/`,
PB = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/api/records/impl/pb/`,
common = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/` (3.4.2).

1. **Wire and parse.** `submitApplication` arrives on the RM client port 8032 (50 handlers, `yarn.resourcemanager.client.thread-count`).
   The IPC Reader rejects a frame longer than `ipc.maximum.data.length` = 134217728 (common `ipc/Server.java:2452-2455`) and
   otherwise reads it into one heap buffer; the handler parses it with a `CodedInputStream` over that array, without aliasing
   (common `ipc/RpcWritable.java:125-129`), so every `string`/`bytes` field becomes its own copied `ByteString` and every
   nested message its own object (YARN protos are `proto2`, `yarn_protos.proto:25`; `ContainerLaunchContextProto` `:818-828`,
   `StringLocalResourceMapProto` `:865-868`, `LocalResourceProto` `:232-240`, `URLProto` `:212-218`, `StringStringMapProto` `:870-873`).
2. **Submit checks.** `ClientRMService.submitApplication` (RM `ClientRMService.java:580-700`) checks tags, the flow-run tag, a
   duplicate id, the **`tokensConf` size** (`:641-653`, 12,800 B), null queue/name/type and reservation ACLs; it reads nothing
   else of the AM spec. `RMAppManager.submitApplication` (`RMAppManager.java:383-417`) → `createAndPopulateNewRMApp`
   (`:444-589`): placement, `validateAndCreateResourceRequest` (`:467`; the AM resource must fit the maximum allocation,
   `:693-697`), priority, then `new RMAppImpl(…, submissionContext, …)` (`:562-570`) put into `rmContext.getRMApps()` (`:572`)
   and the ACL manager (`:585-586`). Under `simple` auth only `START` is sent (`:400-406`); the context's tokens are not parsed.
3. **Retention.** `RMAppImpl.submissionContext` (final, `RMAppImpl.java:139`, assigned `:450`) holds the
   `ApplicationSubmissionContextPBImpl` whose `proto` is the parsed message (PB `ApplicationSubmissionContextPBImpl.java:66-67`,
   `:87-92`); `RMAppAttemptImpl` keeps the same reference (`rmapp/attempt/RMAppAttemptImpl.java:157`, `:527`). The constructor
   decodes the AM environment into `applicationSchedulingEnvs` (`:153`, `:515-520`; weak-interned in PB
   `ContainerLaunchContextPBImpl.java:387-398`), which the scheduler copies per attempt (`scheduler/AppSchedulingInfo.java:104`,
   `:124`). Nothing else of the AM spec is read before a launch (`amlauncher/AMLauncher.java:197`).
4. **Pending state.** The CapacityScheduler activates an application only while the queue's AM usage fits
   `maximum-am-resource-percent` = 0.1 of the cluster (`capacity-scheduler.xml:25-31`; 0.1 × 8192 MiB → 1024 MiB after
   normalising, U3 measured `AMResourceLimitMB` = 1024), except that the first is always activated
   (`scheduler/capacity/AbstractLeafQueue.java:876-890`). Every later application waits in ACCEPTED, with its whole context,
   until an AM slot frees — up to `maximum-applications` = 10,000 pending + running (`capacity-scheduler.xml:17-22`,
   `CapacitySchedulerConfiguration.java:194`), 10,000 per user at the default user limit and factor. No lifetime limit is
   set by default.
5. **Completion (arm T-done).** `FinalTransition` (`RMAppImpl.java:1503-1517`) calls `clearUnusedFields` (`:1515`,
   `:1897-1900`): `setAMContainerSpec(null)` clears the builder only (PB `:327-334`, `maybeInitBuilder` `:176-182`); the stale
   `proto` keeps the AM spec until a `getProto()` (`:104-109`, `:168-174`); `applicationSchedulingEnvs` is not cleared.
   `RMAppManager` keeps the last 1,000 completed applications in `RMContext` (`yarn-default.xml:854-855`;
   `RMAppManager.java:295-305`, `:344-366`).
6. **Failure path.** An OOM in an IPC handler is caught (common `ipc/Server.java:1244-1248`) and returned to that caller; an
   OOM in the RM's central `AsyncDispatcher` stops it and starts the RM shutdown (`exitOnDispatchException` = true,
   `hadoop-yarn-common/.../event/AsyncDispatcher.java:93`, `:274-285`); an OOM that escapes any other thread reaches
   `YarnUncaughtExceptionHandler` (set at `ResourceManager.java:1777`), which halts the JVM on any `OutOfMemoryError`
   (`YarnUncaughtExceptionHandler.java:61-69`). With recovery off (default, `yarn-default.xml:508-509`; `NullRMStateStore`,
   `ResourceManager.java:835`) a restarted RM has no applications.

**Direction and interpretation.** No control's contract covers the retained bytes. The frame limit charges one request's
wire bytes (and the heap is ≈ 11× the wire for minimal local-resource entries: an accounting mismatch against the only byte
bound there is); the count controls (10,000 pending + running, 1,000 completed) count applications; the AM share delays
activation and so lengthens retention; the `tokensConf` check and the Router's 1 MB check cover a different field and an
absent daemon. The only bound is implicit — 10,000 × 128 MiB × ≈ 11 ≈ 15 TB of heap — so by the protocol this is
**unprotected accumulation** (retention), interpretation: design gap / suspected implementation defect (YARN-1546 open; the
upstream size check exists only in the Router). The isolated variable is **k, the number of queued applications**, at a
fixed per-application context (16 MiB of wire); the budget varies by arm.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 retained submission contexts** (the holder) | parsed `ApplicationSubmissionContextProto` tree (AM CLC: `localResources_`, `environment_`, …) + decoded env Strings/maps, owned by `RMAppImpl.submissionContext` / `applicationSchedulingEnvs` / `AppSchedulingInfo`; released when the app leaves `RMContext` | **none** in bytes | one per application; k pending apps (bounded only by D4) | none | standing: while pending/running (AM share full: indefinitely) | RM Java heap |
| **D2 completed-app residue** | stale `proto` (if kept) + `applicationSchedulingEnvs` of completed apps | `yarn.resourcemanager.max-completed-applications` = 1000 (count) | one per completed app | count only | until evicted by the 1,001st completion or an RM restart | RM heap |
| **D3 request frame** | `Server.Connection` data buffer (C1's D1) + the handler's parse | `ipc.maximum.data.length` = 134217728 B per frame (hard, wire bytes) | per call; 50 handlers | — | per call | covers one request's wire bytes, **not** D1 (retained after the call, ≈ 11× the wire for small entries) |
| **D4 application count** | CapacityScheduler `maximum-applications` | 10,000 pending + running (system and per queue; per user 10,000) | per RM | counts apps, not bytes; checked after `RMAppImpl` exists | — | — |
| **D5 AM share** | `maximum-am-resource-percent` (`AbstractLeafQueue.java:876-890`) | 0.1 → 1024 MiB on one 8 GiB NM | per queue | a scheduling control: keeps apps pending (lengthens D1) | — | — |
| **D6 `tokensConf`** | `ClientRMService.java:641-653` | 12,800 B | per submission | a different CLC field | — | — |
| **D7 MR client cache limits** | `JobResourceUploader.checkLocalizationLimits` (`:493-532`) | `mapreduce.job.cache.limit.max-resources` / `-mb` / `max-single-resource-mb` = 0 (off) | per MR job, client side | none on the RM; any YARN client bypasses them | — | — |
| **D8 Router ASC check** | `RouterServerUtil.checkAppSubmissionContext` | `yarn.router.asc-interceptor-max-size` = 1MB | per submission through a Router | not deployed (no Router; `yarn.federation.enabled` = false) | — | — |

Existing verdicts used as leads only: U3 (same RM, same nodes) measured the resolved heap layout and B; nothing measured D1.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per stage-2 session to
  `/mydata/jingsong-oom/U12/hadoop` (unpatched; I1 and I2 use separate copies with one replaced jar, §2.8). OS Ubuntu 22.04,
  kernel `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`, the RM's cgroup and `memory.max` (none expected).
- **JDK and GC:** OpenJDK `1.8.0_514`; no GC flag in the shipped `yarn-env.sh` → Parallel GC (U3: 2 GiB → old 1365.5 MiB,
  young 682.5 MiB; JVM default `MaxHeapSize` = 32,210,157,568 B). Record `jcmd <pid> VM.flags` per budget. No `-Xms`.
- **Capacity constraints (all at shipped defaults; V6):** none bounds D1. Record from the RM's `/conf` (`getconf.txt`):
  `ipc.maximum.data.length` 134217728; `yarn.resourcemanager.client.thread-count` 50; `yarn.scheduler.capacity.maximum-applications`
  10000 and `maximum-am-resource-percent` 0.1 (shipped `capacity-scheduler.xml`, copied unchanged);
  `yarn.resourcemanager.max-completed-applications` 1000; `yarn.resourcemanager.delegation-token.max-conf-size-bytes` 12800;
  `yarn.scheduler.minimum-allocation-mb` 1024, `maximum-allocation-mb` 8192; `yarn.nodemanager.resource.memory-mb` -1 → 8192
  (`detect-hardware-capabilities` false); `yarn.resourcemanager.am.max-attempts` 2; `yarn.am.liveness-monitor.expiry-interval-ms`
  900000; `yarn.resourcemanager.recovery.enabled` false (except optional arm A-rec); `yarn.acl.enable` false;
  `hadoop.security.authentication` simple; `yarn.federation.enabled` false; `yarn.system-metrics-publisher.enabled` false;
  `yarn.timeline-service.enabled` false; MR client side (ST only): `mapreduce.job.cache.limit.max-resources`, `-mb`,
  `max-single-resource-mb` 0. None derives from the heap.
- **Bring-up settings (environment, not capacity):** `yarn.resourcemanager.hostname=<node FQDN>`, `yarn.nodemanager.local-dirs`,
  `yarn.nodemanager.log-dirs`, `hadoop.tmp.dir`, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder;
  `fs.defaultFS` stays `file:///` (no HDFS: no crafted application is launched, the occupier needs no DFS). ST's client only:
  `mapreduce.framework.name=yarn`, `yarn.app.mapreduce.am.staging-dir=<run>/staging` (the MR jobs are never launched). No aux
  service. Full `*-site.xml` diffs kept per run.
- **Instrumentation flags (no effect before the failure):** `YARN_RESOURCEMANAGER_OPTS="-Xloggc:<run>/gc-rm.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` only in runs 2–3 of T-2G and in T-done-2G run 1.
- **Budget (V7): the RM Java heap**, set per arm with `YARN_RESOURCEMANAGER_HEAPSIZE` (`yarn-env.sh:37`; applied as `-Xmx`
  by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*: **2 GiB** (main, the standing rule's ideal; a small
  production RM); **4, 8, 16 GiB** (upward search); **JVM default** (no heap variable, as shipped: 30.0 GiB on 125 GiB; the
  largest budget). R0 runs at 8 GiB as a diagnostic calibration, not a V-run. Direct memory: not involved. Container/cgroup:
  none (the RM is not containerised by default).
- **Bystanders:** NodeManager `YARN_NODEMANAGER_HEAPSIZE=1g`; client JVMs (driver `-Xmx4g`, probe and occupier AM `-Xmx256m`),
  all recorded.

### 2.4 Ceiling arithmetic

- **C (contract):** none for D1. Implicit: 10,000 apps × 128 MiB wire × amplification.
- **Per-entry cost (JDK 8, compressed oops, protobuf 3.23 generated messages; a-priori estimate, R0 measures it).**
  - **LR16 payload (arm T):** one local resource = key `r` + 4 base-36 characters, `URLProto{file = "/" + 4 characters}`,
    `type = FILE`, `visibility = APPLICATION`, no size/timestamp: **24 wire bytes**. Heap: map entry message 40 B + key
    `ByteString` 24 + `byte[5]` 24 + `LocalResourceProto` 64 + `URLProto` 56 + file `ByteString` 24 + `byte[5]` 24 + list slot
    ≈ 5 → **≈ 261 B** (≈ 10.9× the wire). 16 MiB of context → 699,050 entries → **r_LR ≈ 182 MB per application** (band
    150–240 MB: object padding, list slack, per-message unknown-field sets).
  - **ENV16 payload (arm A-ENV; T-done if R0 rules so):** one env entry = key `e` + 2-char app sequence + 4 characters,
    value 4 characters: **17 wire bytes**, 986,895 entries per 16 MiB. Heap while pending: entry message 40 + key and value
    Strings (56 + 48; the parsed `ByteString`s become garbage once decoded) + two weak-interner entries ≈ 80 + three
    `HashMap` copies (CLC wrapper, `RMAppImpl`, `AppSchedulingInfo`) ≈ 111 → **≈ 335 B**, **r_ENV ≈ 331 MB** (250–420).
    Completed: `RMAppImpl` map 37 + Strings 104 + interner 80 (+ entry 40 + slot 5 if the stale `proto` stays) →
    **r_done_ENV ≈ 218–263 MB**.
  - **ST (stock MR client):** one cache file `file:///mydata/jingsong-oom/U12/cache/dNN/fNNNNNN` (≈ 45-character path, link
    name `fNNNNNN`), with scheme, port −1, size, timestamp, type, visibility: ≈ 92 wire bytes, ≈ 344 heap bytes; 200,000 files
    → ≈ 18 MB of wire and **r_ST ≈ 69 MB per job** (55–90 MB).
- **Baseline B:** fresh RM with one NM and the occupier application: 35–45 MB (U3 measured 33–34 MB with no application).
- **Usable heap:** long-lived small objects reach f·H before the OOM, f ∈ [0.70, 0.88] under Parallel GC (U4 ≈ 0.70 and C7
  ≈ 0.84 at 2 GiB, C7 ≈ 0.76 at the default heap). The submission in flight needs another r while it parses.
- **Prediction (a priori) for k₁ = applications accepted before the first OOM**, k₁ ≈ ⌊(f·H − B)/r⌋; point = f 0.80,
  r 182 MB, B 40 MB:

  | H | T (LR16) band | point | A-ENV (ENV16) | ST (200k cache files) |
  |---|---|---|---|---|
  | 2 GiB | **6–12** | 9 | 3–7 (point 5) | 16–33 (point 24) |
  | 4 GiB | 12–24 | 18 | — | — |
  | 8 GiB | 24–50 | 37 | — | — |
  | 16 GiB | 49–100 | 75 | — | — |
  | JVM default 30.0 GiB | **93–188** | 141 | — | — |

  **Refined before the T runs** (R0 calibration): k̂_H = ⌊(0.80·H − B₀)/r₀⌋ with R0's measured r₀ and B₀; a T run within
  ±20 % of k̂_H confirms the arithmetic; outside it, O7. Every value is ≤ 2 % of the 10,000-application limit.
- **T-done:** if R0 finds the stale `proto` kept (r_done_LR ≥ 0.5 r_LR), T-done uses LR16 with the T band; else ENV16 with
  k_done(2 GiB) ∈ [5, 8] and (default heap) [85, 129], all ≤ the 1,000 completed applications kept.
- **Matched control CA:** k_A = ⌊0.6 × min k₁(2 GiB of the T runs)⌋ (point 5): live ≈ B + 5 × 182 MB ≈ 0.95 GB, ≈ 0.55 of the
  2 GiB threshold, inside the 30 % margin.
- **Controls CB and CS:** CB sends 2 × min k₁ of the same 16 MiB requests that the RM rejects before an `RMAppImpl` exists:
  the same wire and parse volume, retention zero; CS queues 3 × min k₁ applications with a ≈ 300-byte context: ≈ 30–60 KB
  each (app, attempt, scheduler app) → < 2 MB in total.
- **Ratio to the counted bytes:** T sends k₁ × 16.0 MiB (`ReceivedBytes` on port 8032; ≈ 150 MB at 2 GiB, ≈ 2.4 GB at the
  default heap) against ≈ 11× that on the heap; no counter charges D1.

### 2.5 Workload and environment

- **Node:** one free x86 node with the build (node-requirements.md: `pc91`, `pc82`, `pc72`, `pc75`, `pc99`, or another with the
  same build and 125 GiB); take `/mydata/s4/NODE-LOCK` (HANDOFF rules). Single node, pseudo-distributed (environment.md §4:
  daemons started one by one, never `start-yarn.sh`): **RM + 1 NM, no HDFS**. Run data under `/mydata/jingsong-oom/U12/<run>/`,
  never `/proj`. Fresh configuration, state and log directories for every run (clean start).
- **RM start** as U3: foreground under a wrapper that records the exit status (`setsid bash -c 'yarn resourcemanager >
  <run>/rm.out 2>&1; echo "exit=$? $(date +%s%3N)" > <run>/rm.exit' &`); NM with `yarn --daemon start nodemanager`; wait for 1
  RUNNING node (8192 MiB, 8 vcores).
- **Occupier (workload condition: the AM share is in use, as on any busy cluster).** User `alice` (`HADOOP_USER_NAME`) submits
  one application whose AM is `harness/OccupierAM.java`: it registers with `AMRMClientAsync`, heartbeats every 1 s, requests
  no container and runs until killed; AM resource 1024 MiB; launch command `$JAVA_HOME/bin/java -Xmx256m -cp
  <harness jar>:$(yarn classpath) OccupierAM` (absolute local paths on the single node; no localization). It holds the queue's
  1024 MiB AM limit, so every later application stays pending (check: `AppsRunning` = 1, the crafted apps in ACCEPTED with
  diagnostics "Queue's AM resource limit exceeded"). Fallback if it cannot run: the stock distributed shell (`-shell_command
  "sleep 10800"`, staging under the run folder). The occupier also logs its heartbeat latency (a victim reading).
- **Driver** `harness/SubmitCtx.java` (compiled with `javac -cp $(yarn classpath)`, run with `HADOOP_USER_NAME=mallory`,
  `-Xmx4g`): builds the `ContainerLaunchContextProto` once with the shaded protobuf builders of the distribution
  (`YarnProtos.ContainerLaunchContextProto.newBuilder()`) and wraps it in `ContainerLaunchContextPBImpl`; then per
  application: `YarnClient.createApplication()`, `ApplicationSubmissionContext` (name `u12-<arm>-<seq>`, queue `default`, AM
  resource 1024 MiB / 1 vcore, default attempts), `submitApplication`. Payloads:
  - `--payload lr --kb 16384` (T, CA, CB, I1, T-done if LR): entries as §2.4 until the CLC's serialized size reaches
    16,777,216 B (± one entry); commands `["sleep 1"]`; the same proto object for every application (each RM parse makes new
    objects);
  - `--payload env --kb 16384` (A-ENV; T-done if ENV): entries as §2.4, keys prefixed with the application's sequence so
    every application's env is distinct (the interner shares equal strings);
  - `--payload small` (CS, I1-CS): commands `["sleep 1"]` only (≈ 300 B);
  - `--am-mb 9216` (CB): the AM request exceeds `maximum-allocation-mb` 8192, so `validateAndCreateResourceRequest` throws
    `InvalidResourceRequestException` before an `RMAppImpl` exists (`RMAppManager.java:467`, `:693-697`), after the full parse;
  - `--kill` (T-done): after `submitApplication` returns, wait for ACCEPTED, `killApplication`, wait for KILLED, then the next.
  It submits sequentially with no pause, until `--count N` or the endpoint (a `RemoteException` naming `OutOfMemoryError`, the
  RM unreachable for 30 s, or the sampler's endpoint flag) or the arm's cap, and logs per application: sequence, application
  id, CLC serialized bytes, submit start and end (epoch ms), outcome. Client-only retry settings as U3
  (`yarn.resourcemanager.connect.max-wait.ms=10000`, `retry-interval.ms=1000`).
- **Stock-client driver** `harness/StockMrSubmit.java` (arm ST; `HADOOP_USER_NAME=mallory`): per job, the stock
  `org.apache.hadoop.mapreduce.SleepJob` from `hadoop-mapreduce-client-jobclient-3.4.2-tests.jar` (`createJob(1, 0, 1, 1, 1, 1)`),
  `job.addCacheFile(URI)` for N = 200,000 existing empty files (`/mydata/jingsong-oom/U12/cache/d00..d19/f000000..`, 10,000 per
  directory, created once), `job.submit()` (the stock `JobSubmitter` → `YARNRunner` → `MRApps.setupDistributedCache` puts all of
  them into the AM CLC, `YARNRunner.java:553`); repeat until the endpoint or 40 jobs.
- **Victim probe** `harness/RmProbe.java` (U3's; `HADOOP_USER_NAME=victim`): every 1 s `getYarnClusterMetrics()` and
  `getApplicationReport(occupier)`, epoch ms, latency, outcome. Starts 30 s before the driver; stops 30 s after the end of the hold
  or the RM's exit.
- **Sequence per run:** configure → start RM → start NM → 1 RUNNING node → occupier RUNNING → sampler and probe → 30 s
  baseline → driver → endpoint, or `--count` reached plus the arm's hold → 120 s hold after an endpoint (RM state, probe, GC log)
  → stop the RM (if up) and restart it once at the same heap: it must come up in < 60 s with no applications (recovery off) →
  stop everything, copy small logs.
- **R0 calibration (1 run, 8 GiB, diagnostic):** occupier up; histogram (`jcmd GC.class_histogram`) → B₀; submit 2 × LR16 →
  histogram → r₀ = ΔU/2 and the class counts (`YarnProtos$StringLocalResourceMapProto` ≈ 2 × 699,050, `LocalResourceProto`,
  `URLProto`, `LiteralByteString`, `byte[]`); submit 2 × ENV16 → histogram → r_ENV; kill all four, wait for KILLED + 30 s →
  histogram → **r_done_LR and r_done_ENV** (the residue kept by completed apps); also the per-submission time and
  `ReceivedBytes`. Decides T-done's payload (§2.4) and gives k̂_H; recorded before any T run.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <rm pid> 1000` (EU, OU, YGC, FGC, FGCT); `gc-rm.log` (each GC; `Full GC (Ergonomics)`/`(Allocation Failure)`, old occupancy after each full GC = live floor) | 1 s / each GC | yes |
| **U, holder** | `jcmd GC.class_histogram`: R0 (each step), **T-2G run 1 after every accepted application** (diagnostic aid: forces a full GC; runs 2–3 without it show whether k₁ moved), CA at the end of the hold, T-done-2G run 1 after every 2 applications; heap dump on OOM (T-2G runs 2–3, T-done-2G run 1; analysed with `jhat -J-Xmx64g` or the class histogram of the dump, then deleted, size and sha256 prefix kept) | per step | yes |
| **U, process** | `/proc/<pid>/status` VmRSS, VmHWM | 1 s | yes |
| **K (counted side)** | RM JMX `http://<host>:8088/jmx`: `QueueMetrics,q0=root,q1=default` (`AppsSubmitted`, `AppsPending`, `AppsRunning`, `AppsKilled`, `AMResourceLimitMB`), `ClusterMetrics`, `RpcActivityForPort8032` (`ReceivedBytes`, `RpcProcessingTimeAvgTime`, `CallQueueLength`), `JvmMetrics` (`MemHeapUsedM`, `GcTimeMillis`) | 2 s | it is the counted side (apps, wire bytes) |
| **Endpoint** | RM `.log` and `rm.out`: first `OutOfMemoryError` with thread and stack; "Error in dispatcher thread"; "Halting due to Out Of Memory Error..."; `rm.exit`; driver's `RemoteException`; `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Service** | probe: success rate, latency p50/p99, first failure; occupier heartbeat latency; GC log for the 90 %-STW-over-60 s criterion | 1 s | — |
| **Driver** | per application: CLC bytes, submit latency, outcome; per run: k₁ = applications accepted before the first OOM line | per app | — |

Clocks: one node; daemon logs UTC, the sampler, driver and probe write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at 2 GiB: every submission returns in ≈ 0.5–2 s and the application
waits in ACCEPTED (`AppsPending` = n); after each one OU steps up by ≈ r (≈ 180 MB) at the next young GC and stays there
(full GCs reclaim nothing of it; the histogram after application n shows ≈ n × 699,050 `StringLocalResourceMapProto` and
≈ B + n·r live); the GC log shows full GCs from n ≈ 5 on; at **k₁ ∈ [6, 12]** (R0-refined ±20 %) the parse of the next
submission fails with `OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in `IPC Server handler N on default
port 8032`, caught (the driver gets `RemoteException` … `OutOfMemoryError`); the RM then either stays up with ≈ 90 % of the
live heap in the queued contexts, the probe slowed or failing during full GCs (O1), or a second OOM in `AsyncDispatcher event
handler` or another thread shuts it down / halts it (O2). The dump (runs 2–3) shows the k₁ `RMAppImpl`s retaining ≥ 80 % of
the live heap through `submissionContext` → `proto` → `amContainerSpec_` → `localResources_`. The restarted RM comes up clean
with no applications (alice's occupier is forgotten too). T-4G … T-def follow the table of §2.4, the default-heap runs after
minutes of full-GC thrash.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM (caught in an IPC handler, or in another thread with the RM still up) at k₁ in band, dump/histogram: queued contexts ≥ 80 % of live heap | **mechanism confirmed; OOM endpoint** (caught counts, owner 2026-12-06) → with V1–V7 `verified-OOM · deployment` → true positive |
| O2 | as O1, then the RM exits (dispatcher shutdown, or halt with status 255) | the same, stronger endpoint: record which thread and the exit status |
| O3 | the RM rejects the large submissions or caps the retained bytes (an RM-side check this reading missed) | mechanism refuted at defaults → false positive if the load was reached |
| O4 | per-app retained heap r₀ ≪ the estimate (< 20 MB for LR16: the RM releases or never keeps the parsed tree) | holder refuted → false positive for T (T-done/A-ENV recorded separately) |
| O5 | the crafted applications are activated or launched (no occupier, AM share not full), or the NM localizes them | invalid run: fix the occupier and rerun |
| O6 | first OOM while parsing with retained contexts < 50 % of the live heap | a single-request (transient) OOM, not this mechanism: record; lower the per-app payload by a dated amendment |
| O7 | O1/O2 with k₁ outside the refined ±20 % | O1 with the arithmetic corrected (record r₀, B₀, f, the heap layout) |
| O8 | at a large budget: ≥ 90 % STW for ≥ 60 s for ≥ 20 min without an OOM | service loss at that budget (verified-gap there); the largest OOM budget is the boundary |

**Stopping budget.** Per run: the endpoint plus the 120 s hold and the restart check, or the arm's count and hold; caps of
15 min (2–8 GiB), 25 min (16 GiB) and 45 min (default heap) from the first crafted submission (then O8 or O3/O4). Whole stage
2: **≤ 32 runs, ≈ 5.5 h of node time, cap 6.5 h**, including ≈ 20 min to copy the distribution, compile the harness and build
the I1 and I2 jars (`mvn -o -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager package
-DskipTests -Dmaven.javadoc.skip=true` on a `copy-source.sh` copy). Run order: R0 → T-2G ×3 → CA ×3 → CB ×3 → I1 ×3 + I1-CS →
T-4G, 8G, 16G → T-def ×3 → T-done-2G ×3 → CS → A-ENV → ST → T-done-def → I2 → A-rec; if the cap nears, drop from the end
(A-rec, I2, T-done-def, ST, A-ENV). No escalation after an OOM beyond the listed budgets. After every run: no Hadoop daemon,
container, driver, probe, occupier or `jstat` left (`ps -eo pid,cmd | grep -E '[R]esourceManager|[N]odeManager|[O]ccupierAM'`),
heap dumps analysed then deleted.

### 2.8 Controls and intervention

All at 2 GiB unless stated, same build and flags, fresh state, occupier and probe running.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **R0** calibration | 1 | defaults, 8 GiB (diagnostic) | §2.5 | r₀, r_ENV, r_done_LR, r_done_ENV, B₀, k̂_H; no OOM |
| **T-2G** test | 3 | defaults | LR16 applications, pending, until the endpoint | O1/O2 in 3/3 at k₁ ∈ [6, 12] (refined ±20 %) |
| **T-4G, -8G, -16G** upward | 1 each | defaults | as T-2G | O1/O2 at 12–24, 24–50, 49–100 |
| **T-def** shipped heap | 3 | defaults, no heap variable (30.0 GiB) | as T-2G | O1/O2 in 3/3 at k₁ ∈ [93, 188] (point 141), after full-GC thrash — the largest budget |
| **CA** fewer apps (V2, nearest) | 3 | defaults | k_A = ⌊0.6 × min k₁(T-2G)⌋ LR16 applications, then a 300 s hold | no OOM; live floor flat at B + k_A·r₀ through the hold (histogram at the end); probe ≥ 99 % |
| **CB** same bytes, not retained (V2) | 3 | defaults | 2 × min k₁ LR16 submissions with `--am-mb 9216` (rejected before an `RMAppImpl` exists) | no OOM; every submission `InvalidResourceRequestException`; `ReceivedBytes` ≈ 2 k₁ × 16 MiB as in T; old generation back to ≈ B after each full GC; `AppsSubmitted` unchanged |
| **CS** many small apps (supporting) | 1 | defaults | 3 × min k₁ `--payload small` applications, pending, 120 s hold | no OOM; Δ live < 5 MB |
| **I1** intervention: an RM-side context-size bound (V4) | 3 | diagnostic build: `ClientRMService.submitApplication` runs the Router's check (`RouterServerUtil.checkAppSubmissionContext`, 1 MB, `RouterServerUtil.java:685-706`) right after the `tokensConf` check (`:653`) and throws `YarnException` when `((ApplicationSubmissionContextPBImpl) ctx).getProto().getSerializedSize() ≥ 1048576`. Diff `harness/i1/asc-size-cap.diff`; the patched `hadoop-yarn-server-resourcemanager-3.4.2.jar` replaces the shipped one in a separate distribution copy. The unmodified build must still give O1/O2 | 2 × min k₁ LR16 submissions | no OOM; every submission rejected ("The size of the ApplicationSubmissionContext … is above the limit"), `AppsSubmitted` unchanged, heap flat after GC, probe ≥ 99 % |
| **I1-CS** throughput check | 1 | I1 build | `--payload small` × 3 min k₁ and one stock MR job with 100 cache files (`StockMrSubmit`, N = 100) | all accepted and pending as on the stock build: the bound does not stop ordinary submissions |
| **T-done-2G** completed apps (second claim) | 3 | defaults | submit + kill at once, payload by R0 (LR16 if r_done_LR ≥ 0.5 r₀, else ENV16), until the endpoint | O1/O2 in 3/3 at k_done ∈ the §2.4 band, the killed apps' residue dominating the dump; if R0 found no residue (both < 5 MB), T-done is not run (recorded) |
| **T-done-def** | 1 | defaults, JVM default heap | as T-done-2G | O1/O2 at the §2.4 band (≤ 1,000 completed) |
| **A-ENV** env payload, pending (supporting) | 1 | defaults | ENV16 applications, pending, until the endpoint | O1/O2 at k₁ ∈ [3, 7] |
| **ST** stock MapReduce client (supporting) | 1 | defaults (MR client limits 0) | `StockMrSubmit`, 200,000 cache files per job, jobs pending, until the endpoint or 40 jobs | O1/O2 at 16–33 jobs; histogram/dump: `LocalResourceProto` ≈ k × 200,000 |
| **I2** release at completion (supporting, only if T-done reaches O1/O2) | 1 | diagnostic build: `clearUnusedFields` also calls `((ApplicationSubmissionContextPBImpl) submissionContext).getProto()` after `setAMContainerSpec(null)` and clears `applicationSchedulingEnvs`; diff `harness/i2/release-on-finish.diff` | T-done-2G load, 2 × its k_done | no OOM; residue per completed app < 0.1 MB |
| **A-rec** (optional, last) | 1 | 2 GiB, `yarn.resourcemanager.recovery.enabled=true`, default `FileSystemRMStateStore` under the run folder (a non-capacity deployment choice, labelled) | T load to the endpoint, then restart the RM at the same heap (30 s after the exit or a kill), 10 min watch | record whether recovery re-reads the stored contexts and OOMs the restarted RM (a crash loop); no prediction is load-bearing |

**V-mapping:** V1 = T-2G 3/3 and T-def 3/3 (T-4G/8G/16G 1/1 each for the upward search); V2 = CA 3 and CB 3 (CS supporting);
V3 = histograms (R0, T-2G run 1, CA) and dumps (T-2G runs 2–3) of the retained contexts vs the counted side (`AppsPending`,
`ReceivedBytes`; no byte counter for D1); V4 = I1 3/3 with I1-CS for throughput (I2 for the completed-app arm); V5 = first OOM
line with thread and stack + dump (runs 2–3) + histogram at k₁ − 1 (run 1) + GC log; V6 = every capacity setting at its
default in T, T-done, CA, CB, CS (§2.3); V7 = 2 GiB (ideal) up to the JVM-default 30.0 GiB.

### 2.9 Owner calls and open points (not design changes)

**Blocking owner calls: none.** Open points stage 2 should know, none needing a ruling before the run:

1. **Crafted context shape.** The T arms send minimal local-resource entries (paths that do not exist) through the public
   `YarnClient` API; the RM never looks at them while the application is pending. This is a job submitter's own submission
   context, the class the 2026-12-06 ruling put in scope ("crafted client input", U3's tokens blob). Arm ST shows the same
   holder through the stock MapReduce client with real files.
2. **Pending behind a full AM share.** The occupier is ordinary workload (another user's running application), not a changed
   constraint: `maximum-am-resource-percent` stays 0.1. Arm T-done does not need it (killed applications never wait).
3. **OC-200** (the NodeManager copy of the same launch context) stays open; nothing here launches a crafted application.
4. **Stage 3-a pointers:** YARN-1546 (open; possible partial), YARN-8972 (Router-only bound), and for T-done YARN-65 (whose fix
   would be incomplete if the stale `proto` is kept).

Stage 3-b note (not part of the design): every step of T and T-done is a job submitter's action at the lowest Hadoop level
that submits (under `simple` auth any claimed user name with `yarn.acl.enable` = false: submit to `default`, kill its own
applications); the RM is the victim (every user of the cluster; with recovery off a restart forgets every application).

`sha256 of §1–§2 at freeze: 5d55b3dcaf7cc883f3c8adba77aa6a5cb2f1feb669392b280b606a6b19712648` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran in one fresh OOM-agent session working as Jingsong on 2026-12-07, on `pc82` only (node lock
`/mydata/s4/NODE-LOCK`, owner `jingsong-U12-oom-stage2`, taken 13:42 MST). It checked the freeze first (sha256 of §1–§2 =
`5d55b3dc…2712648`, equal to the stated hash), copied the distribution and the source (`copy-source.sh`), built the I1 and I2
jars, then ran **27 runs** in sequential batches (`harness/spec-r0.txt`, `spec-t2g.txt`, `spec-main.txt`,
`spec-tail1.txt`, `spec-tail2.txt`; 13:52–19:45 MST; 6 h 04 min of node time from lock to release including the builds and four heap-dump analyses,
within the 6.5 h cap). **Design amendments after the freeze:** one (A1, cap: T-done-def and A-rec not run), see
[`amendments.md`](amendments.md), which also holds implementation notes N1–N13.

**Harness** (`harness/`; copy on the node under `/mydata/jingsong-oom/U12/harness/`): `run.sh` (one run: fresh configuration
and state, RM in the foreground under an exit-status wrapper, NM with `--daemon`, records, occupier, `jstat -gc` at 1 s,
`sampler.py` (1 s `VmRSS`/`VmHWM`, 2 s RM JMX, OOM flag from the RM log), victim probe, driver with the endpoint/cap watch,
120 s hold, restart check, endpoint extraction, dump analysis), `batch.sh` + `chain.sh` + the spec files (sequential; PID file
`/mydata/s4/DRIVER-jingsong-U12.pid`), `SubmitCtx.java` (driver, §2.5), `OccupierAM.java`, `RmProbe.java`,
`StockMrSubmit.java` (ST / I1-CS), `mkcache.sh` (200,000 empty cache files), `build-jar.sh` + `i1/apply.py`, `i2/apply.py`
(diagnostic builds; diffs `i1/asc-size-cap.diff`, `i2/release-on-finish.diff`), `dump-analyze.sh` (JDK 8 `jhat`: histogram
and an OQL walk of every `RMAppImpl` → `submissionContext.proto.amContainerSpec_.localResources_` / `environment_`, the cached
`amContainer` wrapper and `applicationSchedulingEnvs`), `summarize.py` (one JSON line per run; all in
`logs/summary-all.jsonl`), `excerpt.sh`. Run data on `pc82` under `/mydata/jingsong-oom/U12/runs/<run>/`; excerpts per run in
`logs/<run>/`.

**Environment (recorded per run).** `pc82` (`hostname -f` = `pc82.cloudlab.umass.edu`; the JVM names it
`node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04, kernel `5.15.0-203-generic`, 125.8 GiB RAM,
40 cores, an 8 GiB swap partition (780 KB used; not used by the RM: its RSS high-water mark stayed ≤ 2.4 GiB at 2 GiB and
≤ 31.9 GiB at the default heap, of 125.8 GiB). Hadoop 3.4.2 from `/mydata/jingsong-s4/hadoop-base`, copied to
`/mydata/jingsong-oom/U12/hadoop` (unpatched), `hadoop-i1` and `hadoop-i2` (one RM jar replaced each). OpenJDK `1.8.0_514`
(`25.514-b01`), `+UseParallelGC`, no `-Xms`. The RM ran in the login session's cgroup (`memory.max` = `max`, `memory.swap.max`
= `max`: no container limit). RM command line = the `yarn resourcemanager` one plus `-Xmx<heap>` from
`YARN_RESOURCEMANAGER_HEAPSIZE` (none at the JVM default) and the §2.3 GC-log flags (+ heap dump in T-2G runs 2–3 and T-done-2G
run 1) (`cmdline.txt`). `conf-diff.txt`: `hadoop.tmp.dir`, `yarn.resourcemanager.hostname`, `yarn.nodemanager.local-dirs` /
`log-dirs` only; `capacity-scheduler.xml` as shipped. Resolved settings from the RM's `/conf` (`getconf.txt`) = §2.3:
`ipc.maximum.data.length` 134217728, `client.thread-count` 50, `max-completed-applications` 1000,
`delegation-token.max-conf-size-bytes` 12800, `minimum-allocation-mb` 1024, `maximum-allocation-mb` 8192,
`resource.memory-mb` -1 (NM registered with 8192 MiB, 8 vcores), `am.max-attempts` 2, liveness expiry 900000,
`recovery.enabled` false, `yarn.acl.enable` false, `simple` auth, `federation.enabled` false, system-metrics publisher and
timeline service off, CapacityScheduler, MR client cache limits 0, `fs.defaultFS` `file:///`; queue `root.default`
`AMResourceLimitMB` = 1024 (JMX), `AppsRunning` = 1 (the occupier) in every run, the crafted applications ACCEPTED
(`AppsPending` = their count). Resolved heap layout (`VM.flags`, `jstat` OC): 2 GiB → old capacity 1365.5 MiB, young ≤ 682.5 MiB;
4 GiB → old 2731 MiB; 8 GiB → 5461.5 MiB; 16 GiB → 10923 MiB; JVM default `MaxHeapSize` = 32,210,157,568 B (30.0 GiB), old
grows to 20479 MiB. **B** (histogram before the driver, every run) = 31.5–31.9 MB.

### 3.1 R0 calibration (8 GiB, diagnostic; recorded before any T run, `logs/r0/calibration-r0.txt`)

| Step | Live heap (class histogram) | Reading |
|---|---|---|
| occupier up, before the driver | 31,855,184 B | **B₀ = 31.9 MB** |
| + 2 × LR16 (16,777,209 B CLC, 699,050 entries each), pending | 394,892,704 B | **r₀ = 181.5 MB per application** (a priori 182 MB): 10.8 × the wire bytes; submit 0.76–0.97 s |
| + 2 × ENV16 (16,777,207 B, 986,894 entries each), pending | 927,144,784 B | **r_ENV = 266.1 MB** (a priori 331 MB; values shared by the interner across apps, N4) |
| the 2 LR16 apps killed, KILLED + 30 s | 927,603,904 B | **r_done_LR = r₀** (nothing released) |
| the 2 ENV16 apps killed, KILLED + 30 s | 767,450,984 B | **r_done_ENV = 186.3 MB** (80 MB per app released) |
| diagnostic live dump after the readings (N6) | 686 MB of objects | the killed LR apps' `submissionContext.proto.amContainerSpec_.localResources_` = 699,050 entries each, cached `amContainer` wrapper null; the killed ENV apps' `proto` environment 986,894 entries and `applicationSchedulingEnvs` 986,894 each |

So r_done_LR / r₀ = 1.00 ≥ 0.5 → **T-done uses LR16** with the T band; refined k̂_H = ⌊(0.80·H − B₀)/r₀⌋ = **9 at 2 GiB
(±20 %: 7–11)**, 18 (14–22) at 4 GiB, 37 (30–45) at 8 GiB, 75 (60–91) at 16 GiB, **141 (113–170) at the JVM default**.

### 3.2 Runs and readings

"k₁" = applications accepted (submit returned, state ACCEPTED) before the first OOM; every crafted submission carried the
same 16,777,209-byte CLC. Probe = victim calls OK/total from the first crafted submission to the end of the hold (two calls per
second; baseline 62–64/62–64 OK, p50 3–4 ms, p99 115–138 ms in every run). No kernel or cgroup OOM kill (`dmesg`) in any run.
After every endpoint the harness stopped rm1 (if up) and restarted the RM at the same heap: it came up in **5.2–5.8 s with
an empty application list** every time (recovery off): the occupier (another user's running application) and all queued
applications were forgotten.

| Run(s) | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| T-2G-1..3 | **T-2G** | 2 GiB | LR16 apps, pending behind the occupier | **O1 3/3 at k₁ = 8 / 8 / 8** (refined band 7–11): `OutOfMemoryError: GC overhead limit exceeded` while parsing submission 9, caught in `IPC Server handler 2 / 43 / 9 on default port 8032` (`WARN ipc.Server: … submitApplication`; top frames in `YarnProtos$URLProto$Builder.buildPartial`, `LocalResourceProto$Builder.getResourceFieldBuilder` … ← `ContainerLaunchContextProto$Builder.mergeFrom` ← `ApplicationSubmissionContextProto$Builder.mergeFrom` ← `SubmitApplicationRequestProto.parsePartialFrom`); the driver gets `RemoteException(java.lang.OutOfMemoryError)`; RM still up after the 120 s hold (stopped by SIGTERM, 143). Run 3: a caught OOM in Jetty's `ManagedSelector` (web server) first, then the handler | OOM 56–64 s after the first submission (submission 9 took 44–78 s in full GCs); run 1 histograms after each app: 213.1, 394.6, 576.5, 758.2, 940.0, 1121.8, 1303.6, **1485.4 MB** (+181.8 MB per app, flat; `StringLocalResourceMapProto` = 5,592,401 = 8 × 699,050 + 1 class object); 55–72 full GCs, old 1365.5/1365.5 MiB at the end; `ReceivedBytes` 151.0 MB (9 × 16.8 MB); `AppsPending` 8; dumps (runs 2–3, analysed, deleted): 44.2 M objects, 1.481 / 1.482 GB, `StringLocalResourceMapProto` **6,249,296 / 6,246,530** = 8 × 699,050 + 656,896 / 654,130 of the ninth parse; the local-resource classes (`LocalResourceProto` 387 MB, `URLProto` 356 MB, `[B` 282 MB, `StringLocalResourceMapProto` 231 MB, `LiteralByteString` 150 MB) = 95 % of the dump, the eight queued contexts ≈ 85 %; OQL: the eight crafted `RMAppImpl`s each `lr=699050` through `submissionContext.proto.amContainerSpec_.localResources_`. Probe 331–339/376–384 OK, p99 3.3–6.3 s, max 30.5–61.2 s; occupier heartbeats max 30.5–72.2 s |
| CA-1..3 | **CA** (k_A = ⌊0.6 × 8⌋ = 4) | 2 GiB | 4 LR16 apps, 300 s hold | **none** 3/3 | live at the end of the hold **758.2 MB** ×3 (= B + 4 × 181.6 MB), old max 723.1 MiB of 1365.5, 5 full GCs; `AppsPending` 4; probe 610/610 ×3, p99 5–7 ms, max 1.0–1.1 s; occupier heartbeats max 1.5 s |
| CB-1..3 | **CB** same requests, rejected before an `RMAppImpl` exists | 2 GiB | 16 LR16 submissions with a 9216 MiB AM | **none** 3/3 | all 16 `InvalidResourceRequestException` ("requested resource is greater than maximum allowed allocation", after the full parse); **`ReceivedBytes` 268.5 MB** (16 × 16.8 MB, 1.8 × T-2G's); `AppsPending` 0; live at the end **31.5–31.7 MB (= B)**; old max 870–987 MiB of transient garbage, 4 full GCs; probe 354–358/354–358, p99 6–10 ms |
| I1-1..3 | **I1** RM-side 1 MB ASC check (diagnostic build) | 2 GiB | 16 LR16 submissions | **none** 3/3 | all 16 rejected: `YarnException: The size of the ApplicationSubmissionContext of the application … is above the limit 1 MB, size = 16777292 B.` (`ClientRMService.submitApplication`, the patched check); `AppsPending` 0; `ReceivedBytes` 268.5 MB; live at the end **31.5–31.6 MB (= B)**; old max 959–1004 MiB transient; probe 356–358/356–358, p99 6–7 ms. The unmodified build gives O1 at k₁ = 8 with the same payload (T-2G) |
| I1-CS-1 | **I1-CS** throughput | 2 GiB | I1 build: 24 small apps (9-byte CLC) + one stock MR job with 100 cache files | none | all 25 accepted and pending (`AppsPending` 25), the MR job submitted in 3.0 s; live 32.3 MB; probe 252/252 — the bound does not stop ordinary submissions |
| T-4G-1, T-8G-1 | upward | 4, 8 GiB | as T-2G | **O1 at k₁ = 18 / 36** (k̂ 18 / 37) | caught `GC overhead limit exceeded` in `IPC Server handler 20 / 8 on default port 8032` (parse of the next submission); RM up after the hold; 55 / 52 full GCs; `ReceivedBytes` 318.8 / 620.8 MB; probe p99 10.7 / 10.3 s, max 30.4 / 56.7 s |
| T-16G-1 | upward | 16 GiB | as T-2G | **O2 at k₁ = 73** (k̂ 75): first OOM `Java heap space` in the IPC **Reader** allocating the 16 MiB frame of submission 74 (`ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)` ← `Listener$Reader.doRunLoop(:1505)`), logged "Bug in read selector!", then **`ExitUtil: Exiting with status 1: Bug in read selector!`** (`Server.java:1522-1524`) 62 s later; caught OOMs in the 8032 and 8030 handlers, Jetty and `Thread-1` during the shutdown; **exit status 1** 732 s after the first submission (shutdown hooks timed out in full GCs) | OOM 373 s after the first submission; 84 full GCs (602 s); `ReceivedBytes` 1.24 GB; probe 200/250, p99 47.7 s, max 63.6 s; occupier heartbeats max 286 s |
| T-def-1..3 | **T-def** shipped heap | JVM default = **30.0 GiB** | as T-2G | **O1/O2 3/3 at k₁ = 136 / 137 / 137** (refined band 113–170, k̂ 141): run 1 O1 — caught `GC overhead limit exceeded` in four 8032 handlers (the stock client re-sent submission 137 after each 120 s RPC socket timeout, N11), RM up but not answering after the hold, SIGTERM ignored for 30 s → SIGKILL; run 2 O2 — three handlers, then a Reader OOM (`GC overhead limit exceeded`) → "Bug in read selector!" → **exit status 1** 1,438 s after the first submission; run 3 O2 — first OOM `Java heap space` in the Reader (`Server.java:2544`) → `Exiting with status 1` logged, but the JVM stayed in full-GC thrash inside its own shutdown for 39 min (171 full GCs; probe calls timing out after 1,331 s) until the harness killed it after the 45-min cap | OOM 1,017 / 815 / 496 s after the first submission, after ≈ 13–25 min of full-GC thrash (74–171 full GCs, 1,287–1,875 s of full-GC time); old generation 20479 MiB full; RSS high-water 31.9 GiB; `ReceivedBytes` 2.37–2.38 GB; probe p99 158 / 70 / 34 s, max 326 / 222 / 56 s; occupier heartbeats max 359 / 271 / 56 s |
| T-done-2G-1..3 | **T-done-2G** completed applications (second claim) | 2 GiB | LR16 apps submitted and killed at once (each KILLED in ≈ 0.2 s; `AppsPending` 0) | **O1/O2 3/3 at k_done = 8 / 8 / 8** (T band 7–11): runs 1 and 3 O1 — caught `GC overhead limit exceeded` in `IPC Server handler 10 / 16 on default port 8032` parsing submission 9, RM up after the hold; run 2 O2 — the OOM escaped in `IPC Server handler 37 on default port 8030` (the AM heartbeat port) and the `RMAppLifetimeMonitor` thread → `YarnUncaughtExceptionHandler` "Shutting down now..." → `Halt with status -1`, "Halting due to Out Of Memory Error...", **exit 255** | run-1 histograms after 2 / 4 / 6 / 8 **killed** apps: 394.8 / 758.1 / 1121.8 / **1485.3 MB** — the same as pending apps (T-2G-1: 394.6 / 758.2 / 1121.8 / 1485.4); dump (run 1, analysed, deleted): 44.3 M objects, 1.483 GB, `StringLocalResourceMapProto` 6,257,660 = 8 × 699,050 + 665,260 in flight; OQL: the eight **KILLED** `RMAppImpl`s each `lr=699050` through `submissionContext.proto.amContainerSpec_.localResources_` while the cached `amContainer` wrapper is null (`clearUnusedFields` ran); 56–79 full GCs; `ReceivedBytes` 151.0 MB; probe 337/382, 80/122, 330/376 OK, p99 3.2 / 29.4 / 8.0 s |
| CS-1 | **CS** many small apps (supporting) | 2 GiB | 24 small apps (9-byte CLC), pending, 120 s hold | none | live 31.74 → **32.01 MB (Δ 0.28 MB** for 24 apps, < 5 MB); `AppsPending` 24; probe 246/246, p99 5 ms |
| A-ENV-1 | **A-ENV** env payload, pending (supporting) | 2 GiB | ENV16 apps (986,894 env entries, keys distinct per app), pending | **O1 at k₁ = 6** (band 3–7): caught `GC overhead limit exceeded` in `IPC Server handler 33 on default port 8032` | submissions 6.0 s p50 (the RM decodes and interns every entry, `RMAppImpl` constructor); `ReceivedBytes` 117.5 MB; 58 full GCs; probe 369/414, p99 4.0 s, max 56.9 s |
| ST-1 | **ST** stock MapReduce client (supporting) | 2 GiB | `StockMrSubmit`, 200,000 `file://` cache files per job | **invalid / blocked** (not an O-row reading) | job 1 never reached the RM: the stock client's preparation reads each local cache file's permissions by forking `ls -ld` (`RawLocalFileSystem$DeprecatedRawLocalFileStatus.loadPermissionInfoByNonNativeIO`, no native Hadoop library in this build; `jstack` at 9 min); stopped by the agent after 9.5 min (the arm's 15-min cap would not have sufficed); `ReceivedBytes` 0.14 MB, `AppsPending` 0. The stock MR path itself was shown with 100 cache files in I1-CS |
| I2-1 | **I2** release at completion (supporting; diagnostic build) | 2 GiB | 16 LR16 apps submitted and killed at once (2 × k_done) | **none** | all 16 KILLED; live at the end **31.71 MB (= B 31.78 MB**: residue per completed app < 0.1 MB, against 181.5 MB on the stock build); old max 1082 MiB of transient garbage, 5 full GCs; `ReceivedBytes` 268.5 MB; probe 268/268, p99 17 ms. The stock build gives O1/O2 at k_done = 8 with the same load (T-done-2G) |

**U vs K.** The only byte bound on the path, `ipc.maximum.data.length`, counts each request's wire bytes (16.8 MB of
134 MB); the counts (`AppsPending` 8–137, `maximum-applications` 10,000, `max-completed-applications` 1,000) count
applications; nothing counts the retained bytes. U (class histograms, dumps): **181.5–181.8 MB of heap per queued or
killed application = 10.8 × its wire bytes**, flat across 1–8 applications at 2 GiB and in CA's 300 s holds. The same wire
volume without retention (CB, I1: 268.5 MB received, 1.8 × T-2G's) leaves the heap at B.

### 3.3 Deviations from the design and notes

1. **A1 (dated amendment, cap):** see `amendments.md`.
2. **The Reader path (T-16G, T-def-2, T-def-3).** At large heaps the first or a later OOM can hit the IPC Reader that allocates
   the next 16 MiB request frame; Hadoop's `Listener.Reader` turns any `Throwable` into `ExitUtil.terminate(1, "Bug in read
   selector!")`. The design predicted O2 only via the `AsyncDispatcher` or `YarnUncaughtExceptionHandler`; the reading (O2,
   the RM exits) is the same.
3. **Exit takes minutes.** `ExitUtil.terminate` runs the shutdown hooks; in full-GC thrash they time out one by one (T-16G:
   5.0 min; T-def-2: 6.2 min; T-def-3: not finished after 39 min, killed). The RM serves nothing in that window (probe calls time out).
4. **Client retries (N11).** At the default heap the RM took more than the client's 120 s RPC timeout to answer submission
   137, and the stock YARN client re-sent the same request (`RetryInvocationHandler … SocketTimeoutException`), so up to four
   parses of the same 16 MiB request overlapped. k₁ counts accepted applications only.
5. **f (fraction of the heap reached).** Live heap at the OOM ≈ B + k₁·r₀: 1.49 GB of 2.15 GB (0.69) at 2 GiB, 3.30 GB of
   4.29 GB (0.77) at 4 GiB, 6.57 GB (0.77) at 8 GiB, 13.28 GB (0.77) at 16 GiB, 24.7–24.9 GB of 32.2 GB (0.77) at the default;
   every k₁ inside the refined ±20 % band (O7 not triggered).
6. **Dumps.** Every heap dump was analysed with `jhat` and deleted (size and sha256 prefix in `logs/<run>/deleted-dumps.txt`):
   R0 (diagnostic, N6) `fd8f3bbd…`, T-2G-2 `64c8945e…`, T-2G-3 `572c2dcc…`, T-done-2G-1 `0207b4ae…`.

**Left on the node (`pc82`, 2026-12-07 19:46 MST):** no process of ours (no Hadoop daemon, YARN container, driver, probe, occupier, `jstat` or `jhat`); the node lock, the driver and chain PID files removed; no heap dump (four analysed and deleted). `/mydata/jingsong-oom/U12/` = **59 MB**: `runs/` (27 run folders, trimmed to logs, GC logs, `jstat`/sampler/probe logs, histograms and records; NM local dirs, tmp, staging and pid dirs deleted), `excerpts/` (= this folder's `logs/`), `harness/`, `batch.log`, `calibration-r0.txt`, build logs and the two diffs. The three distribution copies (`hadoop/`, `hadoop-i1/`, `hadoop-i2/`), the source copy and the 200,000 cache files were deleted (re-creatable from `/mydata/jingsong-s4/hadoop-base`, `copy-source.sh`, `harness/build-jar.sh` and `harness/mkcache.sh`).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment` — V1 T-2G 3/3 (k₁ = 8, 8, 8), T-def 3/3 at the shipped 30.0 GiB
  default heap (k₁ = 136, 137, 137), T-4G/8G/16G 1/1 each (18, 36, 73), T-done-2G 3/3 (k_done = 8, 8, 8); V2 CA 3/3 (4 apps, 300 s) and CB 3/3
  (the same 16 MiB requests, not retained) without OOM, CS 1/1 (24 small apps, Δ 0.28 MB); V3 class histograms and dumps of the retained contexts
  (181.5–181.8 MB per application, 10.8 × its wire bytes; dumps: the k₁ crafted `RMAppImpl`s each hold 699,050 entries through
  `submissionContext.proto`, ≈ 85 % of the dump) against the counted side (`AppsPending`, `ReceivedBytes`; no byte counter);
  V4 I1 3/3 without OOM (every 16 MiB submission rejected by the RM-side 1 MB ASC check, heap at B), I1-CS still accepting
  small applications and a stock MR job; I2 1/1 without OOM (residue < 0.1 MB per completed app) for the completed-application arm; V5 the first OOM with thread and stack
  (the caught `IPC Server handler … on default port 8032` parse, or the IPC Reader at `Server.java:2544` followed by
  `ExitUtil` exit status 1), the GC logs (55–171 full GCs before it), the run-1 histogram at k₁ and the dumps; V6 every
  capacity setting at its default (`getconf.txt`, shipped `capacity-scheduler.xml`); V7 2 GiB (ideal) up to the JVM default
  heap — no boundary found: every budget tested reached the endpoint.
- **Reason:** under the default `simple` authentication any user can submit YARN applications to the `default` queue, and
  the ResourceManager size-checks only the 12,800-byte `tokensConf` of an application's AM `ContainerLaunchContext`. It keeps
  the parsed submission context of every application in `RMAppImpl.submissionContext` while the application waits, and an
  application waits indefinitely once another user's running application holds the queue's 10 % AM share. A context of
  16 MiB of minimal local-resource entries — well under the 128 MiB RPC frame limit, the only byte bound — is 181.5 MB of RM
  heap (10.8 × the wire bytes), and the 10,000-application limit counts applications, not bytes. One job submitter therefore
  fills the RM heap with 8 queued applications at 2 GiB and 136–137 at the shipped 30 GiB default (every budget in between
  in its predicted band): the RM's IPC handlers fail with `OutOfMemoryError` while parsing the next submission and the RM
  stops serving every user (probe calls up to 326 s, the occupier's heartbeats up to 359 s); at 16 GiB and in two of three
  default-heap runs an IPC Reader then hits the OOM and the RM terminates itself (exit 1, or wedged in its own shutdown). With
  recovery off the restarted RM has forgotten every application, including other users'. The same requests rejected before
  an `RMAppImpl` exists (CB) and an RM-side 1 MB context-size check (I1, the Router's YARN-8972 check moved into the RM)
  leave the heap at B, so the endpoint follows the retained contexts alone. **Completed applications keep it too (T-done):** when an application ends, YARN-65's `clearUnusedFields` calls `setAMContainerSpec(null)`, which clears only the PB builder; the parsed `proto` still references the whole AM spec (R0 and the T-done dump: killed apps keep all 699,050 entries, the decoded environment stays in `applicationSchedulingEnvs`), so 8 submitted-and-killed applications OOM a 2 GiB RM exactly like 8 pending ones, needing no AM share and no waiting, within the 1,000 completed applications the RM keeps; rebuilding the proto at completion (I2) removes the residue. Interpretation: unprotected
  accumulation (retention with a ≈ 11× wire-to-heap amplification); a design gap / suspected implementation defect — the
  upstream size check exists only in the optional Router, and YARN-1546 (limits on the submit payload) is open.
- **For retry:** not applicable.
- **Owner notes:** (a) **new holder for the owner (proposed, not added to the candidate list):** completed applications keep their whole AM launch context through the stale `ApplicationSubmissionContextPBImpl.proto` after YARN-65's `clearUnusedFields` (and the decoded env in `applicationSchedulingEnvs`); bounded by count only (`max-completed-applications` = 1,000); verified here as arm T-done (k_done = 8 at 2 GiB, 3/3; I2 removes it); OC-259's completed-app part names the same holder; (b) arm ST is invalid (the stock client's per-file `ls -ld` forks on `file://` cache files kept job 1 from reaching the RM in 9.5 min); the stock MR path was shown only with 100 cache files (I1-CS); a run with cache files on HDFS (no fork per file) would close it; (c) not run (A1, cap): T-done-def and the optional A-rec; (d) the endpoint is reached at every budget tested, 2 GiB to the shipped 30.0 GiB default, with k₁ ≤ 137 applications (1.4 % of `maximum-applications`); at large heaps the RM spends 13–25 min in full-GC thrash first (other users' calls up to 326 s) and may wedge in its own `ExitUtil` shutdown (T-def-3: 39 min until killed).
