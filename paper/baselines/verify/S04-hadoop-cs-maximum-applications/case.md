# S04-hadoop — `yarn.scheduler.capacity.maximum-applications` (10,000): the count bounds pending and running applications, not the bytes each one keeps in `RMAppImpl.submissionContext`, so a few queued applications with large AM launch contexts fill the ResourceManager heap at k ≪ 10,000  <!-- file: ~/bl1-verify/S04-hadoop/case.md (BL1 scope screen, DESIGN.md §9 Amendment 12 (b); stage 1 only) -->

| Field | Value |
|---|---|
| Case ID | `S04-hadoop` (BL1 scope-screen case, DESIGN.md Amendment 12 (b); direction label **U** = unprotected accumulation, retention, as `hadoop:U12`: README "ID prefixes", "Unprotected results") |
| From | BL1 claim(s) `D071` (hadoop-d2-169, kit D, BL1-d run `hadoop-d2`) |
| Phase-1 case file | `none` (no phase-1 Hadoop case has `yarn.scheduler.capacity.maximum-applications`, `<queue>.maximum-applications` or `global-queue-max-application` as its constraint; searched `experiments/capacity-enforcement-exp/hadoop/` 2026-12-18: the key appears only in stage-5 run notes and in stage-4 copies of `capacity-scheduler.xml`). The holder's phase-1 lineage is `hadoop:U12`'s (`mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous`, a client-side count that does not touch this holder) |
| System / pinned source | Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`); stage 2 runs the built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on a Hadoop OOM-exp node; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh BL1-verification stage-1 agent, 2026-12-18 (written outside the repository: `~/bl1-verify/S04-hadoop/`; nothing run, no node logged in to; JIRA read only) |
| Stage 2 (verify) | not run (scope screen: stage 1 only, Amendment 12 (b)) |
| Verdict | `pending` — **design: in scope, designed** (default constraints, shared daemon, job-submitter trigger). The claimed holder is the one `hadoop:U12` verified (`verified-OOM · deployment`); the design adds only the claimed constraint as the isolated dial (§1.3) |
| Client type | malicious — the trigger is a job submitter's applications whose AM launch context carries 16 MiB of minimal bogus local-resource entries each, submitted repeatedly behind another user's running application (pathological requests sized for the heap, as `hadoop:U12`). Careless analogue (not designed as the test arm): a stock MapReduce job with very many distributed-cache files; `hadoop:U12`'s arm ST did not reach the RM (§1.3) |

## Summary

- **Hypothesis under test (stage 1).** `yarn.scheduler.capacity.maximum-applications` = 10,000
  (`CapacitySchedulerConfiguration.java:99`, `:194`, `:503-507`; `capacity-scheduler.xml:17-22`, "Maximum number of
  applications that can be pending and running") and its per-queue forms (`<queue>.maximum-applications`, `:525-530`;
  `global-queue-max-application`, `:2074-2080`; resolved in `AbstractLeafQueue.java:205-211`, `:2438-2492`) count
  **applications**. Each pending or running application keeps its whole parsed `ApplicationSubmissionContext`, AM
  `ContainerLaunchContext` included, in `RMAppImpl.submissionContext` (`RMAppImpl.java:139`, `:450`), and no RM check
  bounds its bytes (only the 128 MiB RPC frame per request). So the heap the count lets the RM hold is
  10,000 × an unbounded per-application size. A job submitter that queues applications with 16 MiB AM contexts (≈ 181.5 MB
  of heap each, `hadoop:U12` R0) fills a 2 GiB RM heap at **k₁ ≈ 8 queued applications** and the shipped 30.0 GiB
  JVM-default heap at **k₁ ≈ 137**: 0.08–1.4 % of the count.
- **What this case adds to `hadoop:U12`.** The claim names the count, so the design makes the count the dial:
  - a matched control **at** the count: 10,000 ordinary applications show what the count implies for ordinary contexts;
  - an intervention **on** the count alone (I-MA), whose prediction comes from the source. The count is checked after the
    `RMAppImpl` exists (`RMAppManager.java:562-576` before `CapacityScheduler.java:1029-1036`, `:1118-1126`). A rejected
    application goes FAILED through `FinalTransition` → `clearUnusedFields` (`RMAppImpl.java:223-251`, `:1503-1517`,
    `:1897-1900`), which leaves the stale proto (`hadoop:B33`), and it stays among the 1,000 completed applications. So
    lowering the count alone is predicted **not** to stop the OOM;
  - the count sized together with `max-completed-applications` (I-MA+MC), predicted to stop it;
  - `hadoop:U12`'s RM-side 1 MB context-size bound (I1) as the causal V4 intervention.
- **Predicted endpoint:** `java.lang.OutOfMemoryError` in the RM (first, most likely, caught in the `IPC Server handler … on
  default port 8032` parsing the next submission; possibly then the RM exits). Every user of the cluster loses the RM, and
  with recovery off (the default) a restarted RM forgets every application.
- **Relation to verified cases:** the **same holder as `hadoop:U12`** (`RMAppImpl.submissionContext`, the same
  `RMAppImpl.java:139`, `:450` the adjudicators cite; U12's protection-map row D4 *is* this claim's constraint, measured at
  `AppsPending` 8–137 against 10,000). The completed-application side is **`hadoop:B33`**. No new holder is claimed or
  designed.

## 1. Candidate

### 1.1 The claim (input `~/bl1-verify/S04-hadoop/input.md`)

**Claim D071** (hadoop-d2-169, kit D; constraint `yarn.scheduler.capacity.maximum-applications`; location
`CapacitySchedulerConfiguration.java:506; AbstractLeafQueue.java:2440-2446`). Claim text, as the analysis wrote it:

> - `yarn.scheduler.capacity.maximum-applications` (10000), `<queue>.maximum-applications`, `global-queue-max-application` **H** - Location: `CapacitySchedulerConfiguration.java:506,525,2079`, `AbstractLeafQueue.java:2440-2446`

**Adjudicators** (both ruled P):

- a1: "The 10,000-application count (CapacitySchedulerConfiguration.java:506, AbstractLeafQueue.java:2440-2446) bounds apps,
  not bytes: each pending app keeps its whole submission context in RMAppImpl.submissionContext (RMAppImpl.java:139, :450)
  with no size bound beyond the 128 MiB RPC frame, so RM heap can exceed what the count implies."
- a2: "maximum-applications (10,000) counts apps only (CapacitySchedulerConfiguration.java:506; AbstractLeafQueue.java:2440-2446);
  each admitted app keeps its whole submission context in RMAppImpl.submissionContext (RMAppImpl.java:139, :450) with no byte
  bound, so heap is not bounded by the count at defaults."

**What the claim itself states.** The claim is one line in a list: three settings, their default (10000), a mark **H** and
four locations. It gives no holder and no mechanism. The holder and the path come from the adjudicators, who both name
`RMAppImpl.submissionContext`. This design tests the claim with the adjudicators' path and adds no other mechanism.

**Checked against the pinned source (2026-12-18):**

- `CapacitySchedulerConfiguration.java:503-507` `getMaximumSystemApplications()` = `yarn.scheduler.capacity.maximum-applications`
  (`:99-100`), default `DEFAULT_MAXIMUM_SYSTEM_APPLICATIIONS` = 10000 (`:194`); `:525-530` the per-queue key (default
  `UNDEFINED`); `:2074-2080` `global-queue-max-application` (default `UNDEFINED`). The claim's `:506` and `:2079` are inside
  these getters; `:525` is the per-queue getter.
- `AbstractLeafQueue.java:205-211` and `:2438-2468` `updateMaximumApplications`: with neither per-queue key set,
  `maxApplications` = 10,000 × the queue's absolute capacity (= 1.0 for `root.default` in the shipped file) = 10,000; the
  claim's `:2440-2446` is that computation. `:2482-2492`: per user = min(10,000, 10,000 × 100/100 × 1) = 10,000 at the default
  user limit and factor.
- **Where the count is checked:** `CapacityScheduler.addApplication` (`:1024`) rejects with `APP_REJECTED` when
  `isSystemAppsLimitReached()` (`:1029-1036`, `:2512-2518`: root's pending + active ≥ 10,000), and
  `queue.submitApplication` → `validateSubmitApplication` (`:1118-1126`; `AbstractLeafQueue.java:639-683`, queue `:654-660`,
  user `:667-672`) throws `AccessControlException` → `APP_REJECTED`. Both run on the scheduler's `APP_ADDED` event, sent by
  `RMAppImpl`'s `AddApplicationToSchedulerTransition` (`RMAppImpl.java:1181-1191`), that is after `RMAppManager` has built the
  `RMAppImpl` with the parsed `submissionContext` and put it into `rmContext.getRMApps()` (`RMAppManager.java:562-576`).
- **A rejected application:** `NEW` / `NEW_SAVING` / `SUBMITTED` --`APP_REJECTED`--> `FINAL_SAVING` → `FAILED`
  (`RMAppImpl.java:223-226`, `:238-240`, `:248-251`), whose `FinalTransition` (`:1503-1517`) calls `clearUnusedFields`
  (`:1515`, `:1897-1900`: `setAMContainerSpec(null)`, which leaves the parsed `proto`: `hadoop:B33`, verified) and
  `handleAppFinished` → `APP_COMPLETED` → `RMAppManager.finishApplication` (`:295-305`) adds it to `completedApps`, evicted only
  past `yarn.resourcemanager.max-completed-applications` = 1000 (`:344-369`, `:735-745`). So the count's rejection does not
  release the context it was meant to keep out; it moves it to the completed list.
- **Retention while pending:** `RMAppImpl.submissionContext` is final (`RMAppImpl.java:139`), assigned at `:450`; the
  CapacityScheduler keeps applications past the queue's 10 % AM share in ACCEPTED (`hadoop:U12` §2.1 step 4,
  `AbstractLeafQueue.java:876-890`, `maximum-am-resource-percent` 0.1).

### 1.2 Phase-1 case and stage 4

No phase-1 case has this constraint (header row). No stage-4 measurement of `maximum-applications` exists.

### 1.3 Relation to the verified cases (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv`)

| R row | Holder | Relation |
|---|---|---|
| **`hadoop:U12`** (`verified-OOM · deployment`, group `H-RM-launch-context`, JIRA 3-a `known-fixed (incomplete)`) | `RMAppImpl.submissionContext` of **pending** applications (whole AM `ContainerLaunchContext`) | **Same holder, same code locations** (`RMAppImpl.java:139`, `:450`) as the adjudicators' path. U12's protection map lists this claim's constraint as row **D4** ("counts apps, not bytes; checked after `RMAppImpl` exists"), resolved at 10,000 in every run. U12's results already answer the claim at defaults: OOM at k₁ = 8 (2 GiB, 3/3) … 136–137 (JVM default 30.0 GiB, 3/3), "1.4 % of `maximum-applications`" (U12 §4 owner note (d)); small applications cost ≈ 12 KB each (U12 CS-1: Δ 0.28 MB for 24) |
| **`hadoop:B33`** (`verified-OOM · deployment`, same group) | the same context kept by **completed** applications through the stale PB `proto` after YARN-65's `clearUnusedFields` | the claim does not name it, but it decides the I-MA prediction: applications the count rejects become completed applications (§1.1) |
| `hadoop:U11` | `RMAppImpl.diagnostics` of completed applications | same class, different field; not involved |
| other Hadoop R rows | NameNode, DataNode, NodeManager, JobHistory holders | not involved |

**So:** the claimed holder is **not new**. It is `hadoop:U12`'s verified holder, seen from U12's count row D4. Isolating a
new holder (brief, Amendment 9) does not apply. What the claim adds is a statement about the count control. The design
therefore keeps U12's test arm (to verify at this claim's own run) and puts its controls and interventions on the claimed
constraint (§2.8). The protocol does not exclude the claim:

- every constraint is at its default in the test arm;
- the victim is a shared daemon (the RM);
- the trigger is a job submitter's own submissions, in scope as crafted client input (node-requirements ruling 2026-12-06,
  README 2026-12-07);
- no bound in the source stops it at defaults (U12 measured it).

**Owner note (not a design change):** because the test arm repeats U12's, the owner may prefer to give D071 U12's verdict
instead of spending node time on stage 2. This design is for the case where stage 2 is wanted.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-18, public REST API `https://issues.apache.org/jira/rest/api/2/search`, read with a web-fetch tool (no
raw JSON kept):

| # | JQL | Hits | On point |
|---|---|---|---|
| j1 | `project in (YARN) AND text ~ "maximum-applications" AND (text ~ OutOfMemoryError OR text ~ OOM OR text ~ heap)` | 8 | none (YARN-371, YARN-5139, YARN-5501, YARN-2069, YARN-2928, YARN-11171, YARN-3561, YARN-5125: scheduling, umbrellas, startup) |
| j2 | `project in (YARN) AND summary ~ "pending applications" AND (summary ~ memory OR summary ~ heap OR summary ~ OOM)` | 0 | — |
| j3 | `project in (YARN) AND summary ~ "maximum applications"` | 8 | related only: YARN-8945 (Patch Available) and YARN-11232 (Won't Fix), on how the count is computed; lifetime and diagnostics issues (YARN-8573, YARN-9790, YARN-6125, YARN-11708); AM-share activation (YARN-474, YARN-2637) |

For the holder, `hadoop:U12` §1.4 (snapshot 2026-12-07, 16 queries, raw JSON in its `jira/`) found:

- **YARN-1546** (open): "unbounded submit-app payload … ContainerLaunchContext fields". A possible partial match.
- **YARN-8972** (fixed 3.4.0): a 1 MB ApplicationSubmissionContext size check, in the optional Router only.
- **YARN-65**: the completed-app cleanup, which B33 shows is incomplete.
- **YARN-3934** (open): a large ApplicationSubmissionContext with the ZooKeeper store.

Its stage 3-a label is `known-fixed (incomplete)` (reference CSV row 72). No issue reports that the count leaves a
rejected application's context on the heap. **Stage-1 prior-art reading:** the holder is known (U12 / B33 lineage). For the
count itself the reading is `none`. The claim is designed as a normal candidate, not as a positive control: YARN-8972's fix
is not in the RM.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — retention**, with a wire-to-heap amplification; technique notes: [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) for the count × size product, [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" for apps vs bytes)

Paths: RM = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/`
(3.4.2, `/mydata/baselines/src/hadoop`).

1. **Submit and keep.** `ClientRMService.submitApplication` checks only `tokensConf` (12,800 B) of the AM spec
   (`ClientRMService.java:641-653`). `RMAppManager.createAndPopulateNewRMApp` builds `new RMAppImpl(…, submissionContext, …)`
   and puts it into `RMContext` (`RMAppManager.java:562-576`). `RMAppImpl.submissionContext` (`RMAppImpl.java:139`, `:450`)
   holds the parsed proto with the whole AM `ContainerLaunchContext`. The only byte bound is the 128 MiB RPC frame
   (`ipc.maximum.data.length`), on one request's wire bytes. A minimal local-resource entry is 24 wire bytes and ≈ 261 heap
   bytes, so 16 MiB of context is ≈ 181.5 MB of heap (U12 R0, 10.8×).
2. **The claimed count.** On the scheduler's `APP_ADDED`, `CapacityScheduler.addApplication` (`:1024`) checks the system
   count (`:1029-1036`, `:2512-2518`), then the queue's and the user's (`:1118-1126`; `AbstractLeafQueue.java:654-660`,
   `:667-672`). With the shipped file, all three are 10,000 (`AbstractLeafQueue.java:2438-2492`). It counts pending + active
   applications (`AbstractLeafQueue.java:398-401`), never bytes.
3. **Pending.** Past the queue's AM share (0.1 → 1024 MiB on one 8 GiB NM), applications wait in ACCEPTED with their
   context (`AbstractLeafQueue.java:876-890`).
4. **Rejection keeps the bytes.** An application over the count is already an `RMAppImpl`. `APP_REJECTED` →
   `FINAL_SAVING` → `FAILED`; then `FinalTransition` → `clearUnusedFields`, which clears only the PB builder (B33), and
   `completedApps` keeps the application until 1,000 newer ones complete (`RMAppImpl.java:223-251`, `:1503-1517`,
   `:1897-1900`; `RMAppManager.java:295-305`, `:344-369`).
5. **Failure path** (U12 §2.1 step 6):
   - an OOM in an IPC handler is caught and returned to the caller (`ipc/Server.java:1244-1248`);
   - an OOM in `AsyncDispatcher` shuts the RM down;
   - an OOM elsewhere halts the JVM (`YarnUncaughtExceptionHandler.java:61-69`);
   - with recovery off, a restart forgets every application.

**Direction and interpretation.** The claimed control's contract is a count ("Maximum number of applications that can be
pending and running", `capacity-scheduler.xml:17-22`); it makes no byte claim. No control's contract covers the retained
bytes, so by the protocol this is **unprotected accumulation** (an implicit bound: 10,000 × up to 128 MiB × ≈ 11 ≈ 15 TB),
as U12. If the owner instead reads the count as the holder's control (as for B33's reclassification of
`max-completed-applications`), the same observations read as **bypass, accounting mismatch** (U > C in bytes, K ≤ C in
apps). Interpretation: configuration-sizing gap and suspected implementation defect (no RM-side size bound; the count is
checked after retention). **Isolated variable:** k, the number of queued applications, at a fixed 16 MiB of wire per
application. The count is the second dial (I-MA, I-MA+MC, C-count).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 retained submission contexts** (holder) | parsed `ApplicationSubmissionContextProto` tree (`amContainerSpec_.localResources_` …) owned by `RMAppImpl.submissionContext` (+ `RMAppAttemptImpl`'s reference, env copies); released when the app leaves `RMContext` | none in bytes | one per application | none | while pending/running; after completion through the stale proto (D2) | RM Java heap |
| **D4 claimed count** | `maximum-applications` (system `CapacityScheduler.java:2512-2518`, queue / user `AbstractLeafQueue.java:654-672`) | **10,000 applications** pending + active (system, `root.default`, per user) | per RM / queue / user | counts apps; checked **after** D1 exists; a rejected app moves to D2 | — | its byte ceiling is 10,000 × r: ≈ 1.8 TB at r = 181.5 MB |
| **D2 completed-app residue** | stale `proto` of completed and **rejected** apps (B33) | `yarn.resourcemanager.max-completed-applications` = 1000 (count) | one per completed app | count only | until the 1,001st completion or a restart | RM heap |
| **D3 request frame** | IPC `Connection` buffer and the handler's parse | `ipc.maximum.data.length` = 134217728 B per frame (wire bytes) | per call; 50 handlers (`yarn.resourcemanager.client.thread-count`) | one request's wire bytes, not D1 | per call | RM heap (transient) |
| **D5 AM share** | `maximum-am-resource-percent` 0.1 | 1024 MiB on one 8 GiB NM | per queue | scheduling only; keeps apps pending | — | — |
| **D6 `tokensConf`** | `ClientRMService.java:641-653` | 12,800 B | per submission | a different field | — | — |
| **D8 Router ASC check** | `RouterServerUtil.checkAppSubmissionContext` (`yarn.router.asc-interceptor-max-size` 1MB) | 1 MB per submission | through a Router only | not deployed (`yarn.federation.enabled` false) | — | basis of I1 |

Existing verdicts used as leads only: U12 (D1, D4, D3 measured on `pc82`), B33 (D2).

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied to `/mydata/bl1-verify/S04-hadoop/hadoop`
  (unpatched); I1 uses a separate copy `hadoop-i1` with U12's patched `hadoop-yarn-server-resourcemanager-3.4.2.jar`
  (diff `experiments/OOM-exp/hadoop/cases/RMAppImpl.submissionContext--am-launch-context-kept-per-app/harness/i1/asc-size-cap.diff`,
  rebuilt from a `copy-source.sh` copy, `mvn -o -pl …/hadoop-yarn-server-resourcemanager package -DskipTests`). Record OS,
  kernel, RAM, `swapon --show`, the RM's cgroup `memory.max`.
- **JDK and GC:** OpenJDK `1.8.0_514`; no GC flag in the shipped `yarn-env.sh` → Parallel GC; record `jcmd <pid> VM.flags`
  per budget; no `-Xms`.
- **Capacity constraints (V6), all at shipped defaults in T, T-8G, T-def, CA and C-count.** Recorded from the RM's `/conf`:
  - **`yarn.scheduler.capacity.maximum-applications` 10000** (the claim), with no per-queue key and no
    `global-queue-max-application`. JMX and the RM log line "update max app related, maxApplications=10000,
    maxApplicationsPerUser=10000" (`AbstractLeafQueue.java:2473-2479`) give the resolved values;
  - `maximum-am-resource-percent` 0.1 (`capacity-scheduler.xml` copied unchanged);
  - `yarn.resourcemanager.max-completed-applications` 1000;
  - `ipc.maximum.data.length` 134217728;
  - `yarn.resourcemanager.client.thread-count` 50;
  - `yarn.resourcemanager.delegation-token.max-conf-size-bytes` 12800;
  - `yarn.scheduler.minimum-allocation-mb` 1024, `maximum-allocation-mb` 8192;
  - `yarn.nodemanager.resource.memory-mb` -1 → 8192;
  - `yarn.resourcemanager.recovery.enabled` false; `yarn.acl.enable` false; `simple` auth; `yarn.federation.enabled` false;
    timeline service off.

  None derives from the heap.
- **Changed only in intervention arms (V6 exception):**
  - I-MA: `yarn.scheduler.capacity.maximum-applications` = 3 (in `capacity-scheduler.xml`);
  - I-MA+MC: that, plus `yarn.resourcemanager.max-completed-applications` = 2 (the state-store twin resolves to 2 through
    `${…}`);
  - R0 step b (calibration, not a V-run): `maximum-applications` = 2.
- **Bring-up (environment):** U12 §2.3: `yarn.resourcemanager.hostname`, NM local/log dirs, `hadoop.tmp.dir`, conf/log/pid dirs
  under the run folder; `fs.defaultFS` `file:///` (no HDFS: no crafted application is launched). Full `*-site.xml` diffs per run.
- **Instrumentation flags:** `-Xloggc:<run>/gc-rm.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
  -XX:+PrintGCApplicationStoppedTime`. `-XX:+HeapDumpOnOutOfMemoryError` only in T-2G runs 2–3 and I-MA run 1.
- **Budget (V7): the RM Java heap** via `YARN_RESOURCEMANAGER_HEAPSIZE`, *explicit deployment budget*:
  - **2 GiB** (main, the standing rule's ideal);
  - **8 GiB** (upward step);
  - **the JVM default** (no heap variable, as shipped: ¼ of RAM = 30.0 GiB on a 125 GiB node; the largest budget).

  No direct-memory or container budget is involved (the RM is not containerised).
- **Bystanders:** NodeManager `YARN_NODEMANAGER_HEAPSIZE=1g`; driver `-Xmx4g`; probe and occupier AM `-Xmx256m`.

### 2.4 Ceiling arithmetic

- **C (claimed contract):** 10,000 applications. The bytes it allows are 10,000 × r, so it is no bound in bytes.
- **r (per queued LR16 application):** U12 R0 measured r₀ = 181.5 MB (16,777,209-byte CLC, 699,050 entries). Rejected
  applications: r_rej ≈ r₀ predicted (the stale proto, B33: r_done_LR = r₀). R0 here re-measures both.
- **B (baseline, occupier up):** ≈ 32 MB (U12: 31.5–31.9 MB). **Usable fraction f** ≈ 0.80 (Parallel GC; U12 refined band ±20 %).
- **Prediction for k₁** (applications accepted before the first OOM), k̂ = ⌊(0.80·H − B)/r⌋, and k₁ / 10,000:

  | H | k̂ (band ±20 %) | U12 measured | k₁ / 10,000 |
  |---|---|---|---|
  | 2 GiB | **9 (7–11)** | 8, 8, 8 | 0.08 % |
  | 8 GiB | 37 (30–45) | 36 | 0.4 % |
  | JVM default 30.0 GiB | **141 (113–170)** | 136, 137, 137 | 1.4 % |

- **What the count implies for ordinary applications (arm C-count):** a small application (9-byte CLC) costs ≈ 12 KB
  (U12 CS-1). 9,999 of them next to the occupier come to **≈ 117 MB (band 60–300 MB)**. Live ≈ B + 0.12 GB is far below
  f·2 GiB = 1.72 GB, so the count protects a 2 GiB heap for ordinary contexts. It does not protect it for a context 15,000×
  larger.
- **I-MA (count = 3: the occupier + 2 crafted pending):** if r_rej ≈ r₀, live after n crafted submissions is
  ≈ B + n·r₀ whatever the count, so the OOM stays at n ≈ 9 (7–11) at 2 GiB. If r_rej < 0.1 r₀ (rejection releases),
  live ≈ B + 2 r₀ ≈ 0.40 GB and there is no OOM.
- **I-MA+MC (count 3, completed 2):** live ≤ B + (2 pending + 2 completed + 1 in flight) × r₀ ≈ 0.94 GB < 1.72 GB:
  no OOM, with a margin of 45 %.
- **Matched control CA:** k_A = ⌊0.6 × min k₁(T-2G)⌋ (point 4–5). Live ≈ B + 4·r₀ ≈ 0.76 GB, 44 % of the threshold.
- **Wire vs heap:** T sends k₁ × 16.8 MB (`ReceivedBytes` ≈ 151 MB at 2 GiB) against ≈ 11× that on the heap; the counted
  side is `AppsPending` (≤ 137) against 10,000.

### 2.5 Workload and environment

- **Node:** one free x86 Hadoop OOM-exp node with the 3.4.2 build and 125 GiB (`pc91`, `pc82`, `pc72`, `pc75`, `pc99`;
  node-requirements.md). Take `/mydata/s4/NODE-LOCK` (HANDOFF rules), one measured experiment on the node at a time. Single
  node, pseudo-distributed, **RM + 1 NM, no HDFS**. Daemons are started one by one, never `start-yarn.sh`. Run data under
  `/mydata/bl1-verify/S04-hadoop/<run>/`. Fresh configuration, state and log directories for every run (clean start).
- **Harness:** copy (read only) U12's harness from
  `experiments/OOM-exp/hadoop/cases/RMAppImpl.submissionContext--am-launch-context-kept-per-app/harness/` to the node's
  `/mydata/bl1-verify/S04-hadoop/harness/`. Edit only that copy; nothing in the repository is changed. It holds:
  - `run.sh` (one run: RM in the foreground under an exit-status wrapper, NM `--daemon`, occupier, `jstat`, `sampler.py`,
    probe, driver with the endpoint/cap watch, 120 s hold, restart check);
  - `SubmitCtx.java` (`--payload lr --kb 16384`, `--payload small`, `--count N`);
  - `OccupierAM.java`, `RmProbe.java`, `dump-analyze.sh`, `summarize.py`.

  Two additions for this case:
  1. `run.sh --cs-conf <file>`: puts a given `capacity-scheduler.xml` / `yarn-site.xml` override into the run's conf
     directory (for I-MA, I-MA+MC and R0 step b);
  2. `SubmitCtx --threads T` for C-count only. With T = 16 threads it submits directly through
     `ApplicationClientProtocol.submitApplication` (`ClientRMProxy`). This skips `YarnClientImpl`'s 200 ms state poll
     (`YarnClientImpl.java:342-376`; `yarn.client.application-client-protocol.poll-interval-ms` 200), so 10,000 submissions
     take minutes. It logs each outcome.

  Record the changes as a diff in the stage-2 harness folder.
- **Occupier (workload condition, as U12):** user `alice` runs one application whose AM (`OccupierAM`, 1024 MiB, no
  containers) holds the queue's 1024 MiB AM share, so every later application stays ACCEPTED ("Queue's AM resource limit
  exceeded"). Check: `AppsRunning` = 1, `AMResourceLimitMB` = 1024.
- **Driver:** user `mallory`, `-Xmx4g`. Per application: `createApplication`, a context (queue `default`, AM 1024 MiB /
  1 vcore, commands `["sleep 1"]`), `submitApplication`, sequential, until `--count N`, the endpoint or the cap.
  - **LR16 payload** (T, CA, I-MA, I-MA+MC, I1): 699,050 minimal local-resource entries, CLC 16,777,209 B (± one entry).
  - **small payload** (C-count): CLC ≈ 9 B.

  The driver logs per application: sequence, id, CLC bytes, submit start/end (epoch ms), outcome, and the RM state after
  submit (`ACCEPTED`, or `FAILED` with the diagnostics, e.g. "Maximum system application limit reached" or "Queue root.default
  already has N applications").
- **Victim probe** (`RmProbe`, user `victim`): every 1 s `getYarnClusterMetrics()` and `getApplicationReport(occupier)`,
  latency and outcome.
- **Sequence per run** (U12 §2.5): configure → RM → NM → 1 RUNNING node → occupier RUNNING → sampler and probe → 30 s
  baseline → driver → endpoint (or count + hold) → 120 s hold → stop the RM, restart it once at the same heap (it must come up
  in < 60 s with no applications) → stop everything, copy small logs.
- **R0 calibration** (1 run, 8 GiB, diagnostic, recorded before any T run):
  - **step a** (defaults): occupier up → histogram (`jcmd GC.class_histogram`) → B₀; submit 2 LR16 → histogram →
    r₀ = ΔU/2;
  - **step b** (fresh RM, `maximum-applications` = 2, i.e. the occupier + 1 crafted): submit 3 LR16 → 1 ACCEPTED,
    2 FAILED (rejected) → wait FAILED + 30 s → histogram → **r_rej** = (ΔU − r₀)/2, and the class counts
    (`StringLocalResourceMapProto` ≈ 3 × 699,050 if the rejected keep their context). Record the rejection message and
    `AppsSubmitted` / `AppsFailed`.

  R0 fixes k̂_H (§2.4) and the I-MA prediction row (IMA-a or IMA-b, §2.7) before any V-run.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <rm pid> 1000`; `gc-rm.log` (old occupancy after each full GC = live floor) | 1 s / each GC | yes |
| **U, holder** | `jcmd GC.class_histogram`: R0 (each step), T-2G run 1 after every accepted application (forces a full GC; runs 2–3 without it), CA, C-count and I-MA+MC at the end of the hold, I-MA run 1 after every 2 submissions; heap dump on OOM (T-2G runs 2–3, I-MA run 1), analysed with `dump-analyze.sh` (OQL walk of every `RMAppImpl` → `submissionContext.proto.amContainerSpec_.localResources_` and its state, so pending, rejected and completed holders are told apart), then deleted (size and sha256 prefix kept) | per step | yes |
| **U, process** | `/proc/<pid>/status` VmRSS, VmHWM | 1 s | yes |
| **K (the claimed count)** | RM JMX `QueueMetrics,q0=root,q1=default`: `AppsSubmitted`, `AppsPending`, `AppsRunning`, `AppsFailed`, `AppsKilled`, `AMResourceLimitMB`; `ClusterMetrics`; RM log "update max app related, maxApplications=…" and every rejection line; `RpcActivityForPort8032` `ReceivedBytes`; `JvmMetrics` | 2 s | the counted side (applications; wire bytes) |
| **Endpoint** | RM `.log`, `rm.out`: first `OutOfMemoryError` with thread and stack; "Error in dispatcher thread"; "Halting due to Out Of Memory Error"; `rm.exit`; driver `RemoteException`; `dmesg` | after the run | — |
| **Service** | probe success rate, p50/p99/max latency; occupier heartbeat latency; GC log (90 % STW over 60 s criterion) | 1 s | — |

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**

- **T-2G:** each LR16 submission returns in ≈ 1 s and waits in ACCEPTED. The live floor steps up by ≈ 181.5 MB per
  application. At k₁ ∈ [7, 11] (R0-refined ±20 %; U12: 8), the parse of the next submission fails with `OutOfMemoryError`
  (`Java heap space` or `GC overhead limit exceeded`) in an `IPC Server handler … on default port 8032`, caught, and the
  driver gets `RemoteException`. The RM either stays up in full-GC thrash (O1) or then exits (O2). `AppsPending` = k₁
  against `maxApplications` = 10,000, and no rejection line appears.
- **Dumps:** the k₁ queued contexts hold ≥ 80 % of the live heap.
- **T-8G:** 30–45. **T-def:** 113–170, after minutes of full-GC thrash (U12: 13–25 min).
- **C-count:** 9,999 small applications ACCEPTED; submissions 10,000–10,010 rejected ("Maximum system application limit
  reached" or the queue message). Live floor B + 60–300 MB, no OOM, probe ≥ 99 %.
- **I-MA:** as IMA-a below unless R0 step b says otherwise.

| # | Observation | Reading |
|---|---|---|
| O1 | T: OOM (caught) at k₁ in band, `AppsPending` = k₁ ≪ 10,000, queued contexts ≥ 80 % of live heap | **claim confirmed at defaults** (the count never acts; the heap holds far more than the count's ordinary-context ceiling); with V1–V7 → `verified-OOM · deployment` → true positive |
| O2 | as O1, then the RM exits or halts | the same, stronger endpoint; record thread and exit status |
| O3 | the RM rejects the large submissions or caps their retained bytes (a check this reading missed), or `maxApplications` resolves below k₁ | claim refuted at defaults → false positive if the load was reached |
| O4 | r₀ ≪ estimate (< 20 MB per LR16 app) | holder refuted → false positive |
| O5 | crafted applications activated or launched (occupier missing, AM share not full) | invalid run: fix and rerun |
| O6 | first OOM while parsing with retained contexts < 50 % of live heap | single-request transient OOM, not this mechanism; lower the payload by a dated amendment |
| O7 | O1/O2 with k₁ outside the refined ±20 % | O1 with the arithmetic corrected |
| O8 | at the default heap ≥ 90 % STW for ≥ 60 s for ≥ 20 min without OOM | service loss there (verified-gap at that budget); the largest OOM budget is the boundary |
| **IMA-a** | I-MA: OOM persists at n ≈ k₁ total crafted submissions, ≥ 1 of them rejected by the count, rejected apps' contexts in the dump | **the claimed count cannot bound the holder at any value by itself**: it acts after retention, and rejection moves the bytes to the completed list (B33). Attribution: the claimed constraint is not the protective control. This **does not change the verdict on the claim**: the claim says the count does not bound the bytes |
| **IMA-b** | I-MA: no OOM, rejected apps release their contexts (r_rej < 0.1 r₀) | the count protects only when sized for the bytes (≤ ⌊(f·H − B)/r⌋ apps); 10,000 is not. The claim holds at defaults as in O1 |

**Stopping budget.**

- **Per run:** the endpoint plus the 120 s hold and the restart check, or the arm's count and hold.
- **Caps:** 15 min (2 GiB, 8 GiB), 45 min (default heap), 30 min (C-count) from the first driver submission.
- **Whole stage 2: ≤ 21 runs, ≈ 5 h of node time, cap 6 h**, including ≈ 25 min to copy the distribution, compile the harness
  and build the I1 jar.
- **Run order:** R0 → T-2G ×3 → CA ×3 → I1 ×3 → I-MA ×3 → I-MA+MC ×3 → C-count ×1 → T-8G ×1 → T-def ×3. If the cap nears,
  drop from the end, keeping at least one T-def run, then C-count and T-8G.
- No escalation after an OOM beyond the listed budgets. After every run no Hadoop daemon, driver, probe, occupier or `jstat`
  is left. Heap dumps are analysed, then deleted.

### 2.8 Controls and intervention

All at 2 GiB unless stated; same build, flags, occupier and probe; fresh state.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **R0** calibration | 1 | 8 GiB, diagnostic; step a defaults, step b `maximum-applications` = 2 | §2.5 | B₀, r₀, r_rej; no OOM |
| **T-2G** test | 3 | defaults (count 10,000) | LR16 apps, pending, until the endpoint | O1/O2 3/3 at k₁ ∈ [7, 11] (R0-refined), no count rejection |
| **T-8G** upward | 1 | defaults | as T-2G | O1/O2 at 30–45 |
| **T-def** shipped heap | 3 | defaults, no heap variable (30.0 GiB) | as T-2G | O1/O2 3/3 at 113–170: the largest budget |
| **CA** fewer apps (V2, nearest surviving) | 3 | defaults | k_A = ⌊0.6 × min k₁(T-2G)⌋ LR16 apps, 300 s hold | no OOM; live floor flat at B + k_A·r₀; probe ≥ 99 % |
| **C-count** the count reached with ordinary contexts (V2, supporting: what the count implies) | 1 | defaults | 10,010 small-payload submissions (`--threads 16`), 120 s hold | 9,999 ACCEPTED + occupier = 10,000; the rest rejected by the count; no OOM; live floor B + 60–300 MB; histogram at the end |
| **I1** intervention on the holder (V4, causal) | 3 | diagnostic build `hadoop-i1`: `ClientRMService.submitApplication` rejects a context whose serialized size ≥ 1 MB (U12's `asc-size-cap.diff`, the Router's YARN-8972 check in the RM); the unmodified build must still give O1/O2 | 2 × min k₁ LR16 submissions | no OOM 3/3; every submission rejected before an `RMAppImpl` exists; live ≈ B; probe ≥ 99 %; small apps still accepted (the occupier and a 24-small-app check at the end of run 1) |
| **I-MA** intervention on the claimed count alone (attribution) | 3 | `yarn.scheduler.capacity.maximum-applications` = 3 | 2 × min k₁ LR16 submissions | IMA-a (predicted: OOM at ≈ k₁ total submissions, 2 ACCEPTED, the rest FAILED by the count, the dump shows the FAILED apps' contexts) or IMA-b as fixed by R0 |
| **I-MA+MC** the count sized for the bytes, on both lists (V4, on the claimed constraint) | 3 | `maximum-applications` = 3 and `yarn.resourcemanager.max-completed-applications` = 2 | 2 × min k₁ LR16 submissions | no OOM 3/3; 2 ACCEPTED; the rest FAILED and evicted ("max number of completed apps kept in memory met"); live floor ≤ B + 4 r₀ ≈ 0.76 GB (+ 1 in flight); throughput: the rejection rate is recorded (every crafted submission past 2 fails: the count protects by refusing work, which I1 does not) |

**V-mapping:**

- V1: T-2G 3/3 and T-def 3/3 (T-8G 1/1 for the upward search).
- V2: CA 3/3 (C-count supporting).
- V3: histograms and dumps of the retained contexts against the counted side (`AppsPending`, `maxApplications`,
  `ReceivedBytes`).
- V4: I1 3/3 (holder) and I-MA+MC 3/3 (claimed constraint sized with the completed cap); I-MA records whether the count
  alone can protect.
- V5: the first OOM line with thread and stack, plus the dump (T-2G runs 2–3), the histogram at k₁ − 1 (run 1) and the GC log.
- V6: every capacity setting at its default in T, T-8G, T-def, CA and C-count (§2.3).
- V7: 2 GiB (ideal) up to the JVM-default 30.0 GiB.

### 2.9 Owner calls and open points (not design changes)

**Blocking owner calls: none.**

1. **Overlap with `hadoop:U12`.** T, CA and I1 repeat U12's arms on the same holder. The claim-specific readings are
   C-count, I-MA and I-MA+MC. If the owner gives D071 U12's verdict instead, stage 2 is not needed (§1.3).
2. **Direction label.** The design uses U, as U12. If the owner reads the count as the holder's control (as for B33), the
   label is B (accounting mismatch); no arm changes.
3. **Crafted context shape and pending state** as U12 §2.9 points 1–2: minimal bogus local resources through the public
   `YarnClient` API; another user's running application holds the AM share.
4. **Stage 3-b note** (not part of the design): every T step is a job submitter's action (under `simple` auth any claimed
   user name, `yarn.acl.enable` false). The victim is the RM, so every user of the cluster is affected.

`sha256 of §1–§2 at freeze: 8e5499e28ad91d89aba540ca02dd7363c71ed570de647ca0f73e1b71c130ea03` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
