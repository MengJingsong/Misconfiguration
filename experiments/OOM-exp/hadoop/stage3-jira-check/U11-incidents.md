# U11 — corroboration from real deployments (A7, W2)

**Case:** [`RMAppImpl.diagnostics--client-kill-message-retained-per-completed-app`](../cases/RMAppImpl.diagnostics--client-kill-message-retained-per-completed-app/RMAppImpl.diagnostics--client-kill-message-retained-per-completed-app.md)
(`hadoop:U11`; arms A-UNREG and A-LIST; stage 3-a [`U11.md`](U11.md), stage 3-b [`../stage3b-client-trigger/U11.md`](../stage3b-client-trigger/U11.md)).

**Mechanism:** the YARN ResourceManager keeps each completed application's diagnostics (the client's kill message twice:
the `eventCausingFinalSaving` event `String` and the unbounded `RMAppImpl.diagnostics` `StringBuilder`; for A-UNREG also the
attempt's `BoundedAppender` array and the unregister event) with no byte cap until 1,000 newer applications complete
(`yarn.resourcemanager.max-completed-applications`); large messages → RM `OutOfMemoryError: Java heap space` on the
`AsyncDispatcher` (ApplicationSummary logging) → RM exit. A-LIST: every `getApplications` / `/ws/v1/cluster/apps` / RM web
UI apps page copies every kept application's diagnostics into a per-request report.

**Snapshot:** 2026-12-09. Read only (nothing posted, commented, voted, no account or login); queries carry technical terms
only. Tier criteria: [README "Corroboration from real deployments (A7, W2)"](README.md#corroboration-from-real-deployments-a7-w2-started-2026-12-09).
Raw snapshots (JIRA JSON, list e-mails, search results, NVD JSON, the Cloudera HTML that did load) in [`U11/incidents/`](U11/incidents/)
(file names = query ids below or issue keys; `mail-<id>.json` for list e-mails). WebSearch results were not saved (tool output only).

## 2. Query log

JIRA = `issues.apache.org/jira/rest/api/2/search` (≥ 2.2 s apart). ML = `lists.apache.org/api/stats.lua` (2010–2026).
SO = `api.stackexchange.com` search/advanced. GH = `api.github.com/search/issues` (unauthenticated). WS = WebSearch (standard).

| # | Source | Query | Hits | Notes |
|---|---|---|---|---|
| j1 | JIRA | `project in (YARN,MAPREDUCE,HADOOP) AND text~"OutOfMemoryError" AND text~"diagnostics" AND text~"ResourceManager"` | 1 | YARN-261, unrelated |
| j2 | JIRA | YARN,MAPREDUCE `text~"\"Java heap space\"" AND text~"ResourceManager"` | 5 | YARN-7163 (see §6), YARN-5523 (NM) |
| j3 | JIRA | YARN `text~"diagnostics" AND (text~"OOM" OR text~"heap")` | 10 | **YARN-8609** (NM OOM, 27 MB container diagnostics → T2) |
| j4 | JIRA | YARN summary (OOM/OutOfMemory/heap) AND summary (RM/ResourceManager) | 0 | |
| j5 | JIRA | YARN `summary~"OOM"` | 22 | **YARN-9739** (AppsBlock may cause RM OOM → T1?), YARN-9067, YARN-8609 |
| j6 | JIRA | YARN `summary~"OutOfMemoryError"` | 3 | NM / DistributedShell only |
| j7 | JIRA | YARN+downstream `text~"getApplications" AND (OOM/OutOfMemoryError/heap)` | 4 | none on the path |
| j8 | JIRA | YARN+downstream `text~"\"ws/v1/cluster/apps\"" AND (OOM/…/heap)` | 0 | |
| j9 | JIRA | YARN+downstream `text~"RMAppImpl" AND ("heap dump"/OutOfMemoryError/"Java heap space")` | 2 | YARN-7386 (dup strings; already in 3-a) |
| j10 | JIRA | YARN,MR,SPARK,TEZ,FLINK diagnostics AND (huge/"too large"/"very large") | 47 | YARN-6125/6967/8609/9847, **MAPREDUCE-1482** (T2) |
| j11 | JIRA | downstream `unregisterApplicationMaster`/`finishApplicationMaster` + diagnostic + large/size | 3 | **SPARK-25174** (200 MB unregister message) |
| j12 | JIRA | YARN diagnostics AND (znode / jute.maxbuffer / "Packet len") | 8 | YARN-9974, 9847, 9498, 6825, 5006 |
| j13 | JIRA | YARN `"Large response size"` | 4 | YARN-7150, YARN-6115 |
| j14 | JIRA | YARN diagnostics AND "heap dump" | 1 | unrelated |
| j15 | JIRA | YARN summary diagnostics AND (size/limit/large/long/truncate/memory) | 5 | YARN-416, 6125, 6967, 9974 |
| j16 | JIRA | TEZ,SPARK,FLINK,OOZIE,HIVE,MR summary (diagnostics/failure reason/…) AND (OOM/memory/large/…) | 19 | SPARK-25174; TEZ-2946 (UI display) |
| j17 | JIRA | FLINK exception history / failure cause AND OOM/heap | 12 | none on mechanism |
| j18 | JIRA | SPARK errorMessage/failure reason/stack trace AND summary OOM/memory | 18 | **SPARK-4906** (T2) |
| j19 | JIRA | MAPREDUCE,TEZ diagnostics AND OOM/memory AND AM/JHS | 6 | none |
| j20 | JIRA | YARN diagnostic AND ("RM heap"/"RM memory"/"memory footprint"/"heap usage") | 3 | none |
| j21 | JIRA | `key in (YARN-4357, YARN-9571, YARN-4988)` | 3 | UI slowness / purging / ordering; no OOM |
| j22 | JIRA | YARN (appsTableData/AppsBlock) AND (OOM/memory/heap) | 12 | YARN-9739, YARN-7163 |
| j23 | JIRA | downstream diagnostics + YARN + summary truncate/too long/limit/huge | 6 | none |
| j24 | JIRA | FLINK exception/failure + OOM/memory + JobManager + history/retained | 0 | |
| iss | JIRA issue reads | YARN-8609, 6967, 6125, 8691, 9974, 6825, 9739, 11276, 6285, 7150, 9847, 7163, 9498, 6115, 416, 10116, 7580, 2368; SPARK-25174, SPARK-4906; MAPREDUCE-1482, 1943 | 22 | full description + comments |
| m1–m2 | ML user@hadoop | `ResourceManager OutOfMemoryError "heap space"`, `OutOfMemoryError ResourceManager` (date param wrong) | 0 | re-run as m3 |
| m3 | ML user@hadoop | `OutOfMemoryError` | 58 | no RM-diagnostics thread |
| m4 | ML user@hadoop | `max-completed-applications` | 1 | 2017 RM GC thread (§6) |
| m5 | ML user@hadoop | `resourcemanager heap` | 106 | **"ResourceManager webapp code runs OOM" (2013-10-22) → T1?** |
| m6 | ML user@hadoop | `diagnostics jute.maxbuffer` | 0 | |
| m7 | ML user@hadoop | `AppsBlock` | 0 | |
| m8 | ML yarn-dev | `ResourceManager OOM` | 26 | JIRA notifications (YARN-4852, 7163, 8609, 9739); "RM Suddenly gets killed" (2013, no cause) |
| m9–m13 | ML user@hadoop | `diagnostics huge`; `diagnostics OutOfMemoryError resourcemanager`; `killApplication diagnostics`; `"cluster/apps" slow`; `ResourceManager "Java heap space"` | 1/0/0/0/3 | nothing on the path |
| s1–s5 | SO | `resourcemanager OutOfMemoryError`; `resource manager heap diagnostics`; `yarn resource manager out of memory`; `yarn application diagnostics too large`; `jute.maxbuffer ZKRMStateStore` | 1/3/21/2/0 | all container/driver OOMs; nothing on the RM path |
| g1–g3 | GH | `"ResourceManager" "Java heap space"`; `"jute.maxbuffer" yarn diagnostics`; `"unregisterApplicationMaster" diagnostics large` | 38/0/0 | g1 noise (games, Logstash, …) |
| n1–n2 | NVD | keyword `Hadoop YARN ResourceManager`; `Apache Hadoop YARN` | 0/11 | no YARN DoS / memory CVE (NM leaks, container-executor, ZKConfigurationStore) |
| w1–w12 | WS | RM OOM + RMAppImpl diagnostics; RM heap dump RMAppImpl diagnostics StringBuilder; "Yarn Resource Manager Halts with java.lang.OutOfMemoryError"; RM OOM ApplicationSummary; completed apps + large diagnostics + max-completed-applications; `/ws/v1/cluster/apps` OOM/GC overhead; two Chinese-term queries (RM OOM diagnostics 过大 / 内存溢出 堆 dump); AppsBlock OOM; RMAppsBlock/getApplications "Java heap space"; RM crashed huge diagnostics znode | ~16 each | only YARN-4852 (RMNodeImpl), YARN-65, YARN-9565, YARN-10895, YARN-2368, Cloudera threads, Huawei/Alibaba vendor docs |
| c1–c6 | Cloudera community (curl) + one web-fetch agent (5 URLs) | threads 197459, 60907, 65698, 228387, 129751, article 248583; Alibaba EMR "fix a YARN defect" | — | Cloudera threads 403 or landing page only (not readable); 248583 = native-thread OOM (unrelated); Alibaba = YARN-4946 completed-app accumulation, no OOM |

About 75 queries/reads in total.

## 3. T1 items

None. No report found from a real deployment where the ResourceManager ran out of heap with diagnostics (kill message,
AM unregister/failure diagnostics, or the per-request copies of them) shown as the holder by a stack trace, heap
histogram, log line or developer diagnosis.

## 4. T1? items

| Source + URL | Date | Deployment | Hadoop version | Security | Cause | Main / arm | Evidence | Why not T1 |
|---|---|---|---|---|---|---|---|---|
| user@hadoop "ResourceManager webapp code runs OOM", https://lists.apache.org/thread/5vkmvcjm9bq6w5rp3h6swhc2l0rldv6r (`mail-5vkmvcjm….json`) | 2013-10-22 | user's production RM (company cluster) | 2.x (2013; default max-completed-applications then 10,000) | unknown | accidental (many kept apps, UI use) | **arm A-LIST** (RM web UI app list; sibling of getApplications) | "We are noticing the RM running out of memory in the webapp code. It happens in `org.apache.hadoop.yarn.server.resourcemanager.webapp.AppsBlock.renderBlock(Block html)`. The StringBuilder object `appsTableData` grows too large … while appending AppInfo." Committer's answer: lower `yarn.resourcemanager.max-completed-applications`. Each `AppInfo` copies the app's diagnostics (`AppInfo.java:181` at 3.4.2: `this.diagnostics = app.getDiagnostics().toString()`); at 3.4.2 `AppsBlock` goes through `getApplications` (`AppsBlock.java:130`). | Real RM OOM in the per-request app-list copy over count-retained apps, but the report does not show diagnostics as the bulk (the growing builder is the table JSON, which carries no diagnostics column); no heap histogram. |
| YARN-9739 "appsTableData in AppsBlock may cause OOM", https://issues.apache.org/jira/browse/YARN-9739 | 2019-08-12 (open) | engineer of a large production operator (same reporter as YARN-9974's production cluster) | 3.x era (not stated) | unknown | accidental | **arm A-LIST** | "If we have many users list the applications, it may cause RM OOM"; their local fix is a cache. | One line, "may cause"; no stack, histogram or incident detail; diagnostics not named. |
| YARN-6285 "Add option to set max limit on ResourceManager for ApplicationClientProtocol.getApplications", https://issues.apache.org/jira/browse/YARN-6285 | 2017-03-03 (Patch Available) | production, > 3,000 nodes | 2.7-era (not stated) | unknown | accidental (users omit `limit`) | **arm A-LIST** | "`/ws/v1/cluster/apps` … can return 150MB data which have 944 applications … generate lots of garbage on ResourceManager which caused long time GC"; jstack: `RMAppImpl.createAndGetApplicationReport(RMAppImpl.java:631)` ← `ClientRMService.getApplications`; `"GetApplicationsAvgTime" : 3868.0`; a server cap of 50/400 fixed their GC. | Same per-request copy path, but GC pressure, not OOM, and the reporter says the bulk was ResourceRequests and log-aggregation reports, not diagnostics. |

## 5. T2 class-level items (not counted)

| Source | System | Mechanism | Why same class |
|---|---|---|---|
| MAPREDUCE-1482, https://issues.apache.org/jira/browse/MAPREDUCE-1482 (2010, fixed) | Hadoop 1 JobTracker | "Task diagnostic information can be very large at times eating up Jobtracker's memory"; fix caps task diagnostics and state string at 1,024 chars. Tsz-wo Sze: "all RPC api with String parameters have this problem since it does not prevent the client putting a large string". | Per-task diagnostic string retained by the master with no byte cap — the MR1 ancestor of `RMAppImpl.diagnostics`. |
| MAPREDUCE-1943, https://issues.apache.org/jira/browse/MAPREDUCE-1943 (2010, fixed) | Hadoop 1 JobTracker | "issues in production clusters wherein users abuse counters, statusreport messages and split sizes … This leads to jobtracker going out of memory and being unresponsive"; adds limits on the status-report length etc. | Real production OOM of the master from user-chosen per-job strings/records kept for the job's lifetime. |
| SPARK-4906, https://issues.apache.org/jira/browse/SPARK-4906 (2014, resolved) | Spark driver/master UI listener | "Spark master was OOMing with a lot of stack traces retained in JobProgressListener … `TaskUIData.errorMessage` … ~10kb … accounted for 0.5GB of heap". | Retained per-task failure message, count-bounded only — same holder shape (error text kept per finished unit). |
| YARN-8609, https://issues.apache.org/jira/browse/YARN-8609 (2018, dup of YARN-3998) | YARN NodeManager (2.7.2) | NM OOM: 135 MB of container statuses, "the diagnostics of 5 containers are very large(27M)"; Jason Lowe: "the NM could OOM just tracking container diagnostics". | Same daemon family and the same kind of string (container diagnostics, which also feed the AM attempt's diagnostics in the RM), different holder and daemon. |

## 6. Excluded but notable

**Real deployments with the accidental large-diagnostics input, but a state-store (ZooKeeper) symptom, not heap** —
evidence that the U11 input (huge diagnostics reaching the RM) occurs accidentally in production:

| Source | Date | Deployment / version / security | Input | Symptom |
|---|---|---|---|---|
| YARN-6125 | 2017-01-26 | vendor field experience (2.7-era) | attempt diagnostics "over 1MB … a repeated stack trace from Spark, one for each of many, many retries" | ZK store issues; led to `limit.kc` |
| YARN-6967 | 2017-08-08 | production (2.8.1) | "a Spark application throws a large exception message, which is too large for ZooKeeper" | "both the AppMaster and the ResourceManager keep trying and failing, making the RM irresponsive" |
| YARN-8691 + SPARK-25174 | 2018-08-21 | production (Hadoop 2.7.3, Spark 2.1.1) | **A-UNREG input**: SparkSQL codegen failure, unregister message "about 200MB" (≈ 2 million lines) | "crashing the rm's ZKRMStateStore"; AM hangs on unregister |
| YARN-9847 | 2019-09-20 | large production operator; **Kerberos on** (RM log: "ZooKeeperSaslClient: Client will use GSSAPI as SASL mechanism") | "an app attempt sent huge diagnostic info data from AM to RM as its failure diagnostics" | ZK `Len error`, RM retries 999 times and crashes; fixed by YARN-6967 |
| YARN-9498 | 2019-04-19 | production (2.7.2) | attempt failed with "a very long diagnostic message(5M)" | ZK connection loss, "YARN cluster down" |
| YARN-9974 | 2019-11-13 | production RM-HA cluster | "Large diagnostics" in stored app state | RM recovery failed (NPE parsing attempt state) |

None of these reports RM heap use, a heap histogram or an OOM; they are counted neither as T1 nor T1?.

**Other RM heap/GC reports on different holders:** YARN-7163 (2017, Kerberos-secured HA RM "crashes with heap space OOM";
heap held by a stale `RMContext` via `RMAuthenticationFilter` — a leak, not diagnostics); YARN-4852 (RMNodeImpl
`nodeUpdateQueue`, 8 GB RM OOM); YARN-9067, YARN-10467/10895, YARN-9565 (other leaks); user@hadoop 2017-08-29 "Recommendation
for Resourcemanager GC configuration" (40 GB RM heap, `max-completed-applications` = 100000, Full GC > 30 s → ZK session
FATAL; retention by count, no diagnostics named). **App-list size without OOM:** YARN-7150 (production, "Large response size
4742320 for call … getApplications" once the completed-app cap was met; RM stalled, no OOM), YARN-6115 (Slider clients
calling unfiltered getApplications, "potentially leading to memory issues"), YARN-11276 (10 MB getApps responses →
LRU cache). **Display only:** YARN-416, TEZ-2946 (huge RM diagnostics fill the UI). **Kill-message trigger:** no report of
a large or repeated `killApplication` diagnostics message in any source (YARN-1551 / YARN-3692 remain review-only, per 3-a).

## 7. Conclusion

**Not corroborated at T1; T1?: 3 (all arm A-LIST); T2: 4.**

No real-deployment report shows the RM heap filled by retained or copied application diagnostics, and nothing at all
was found for the main trigger (large kill messages). The input itself is clearly seen accidentally in the wild: six
production reports (2017–2019) describe 1–200 MB AM failure/unregister diagnostics reaching the RM (one, YARN-9847, on a
Kerberos-secured cluster), but each surfaced as a ZooKeeper state-store failure, which YARN-6125/6967 then capped for the
store only — so for W2 the strongest real-world support is "huge diagnostics reach a Kerberized RM by accident", while the
heap outcome rests on our own runs; the app-list arm (A-LIST) has three plausible but unproven real RM OOM/GC reports
(2013 web UI OOM, YARN-9739, YARN-6285), security mode unknown.
