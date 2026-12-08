# B33 — RMAppImpl.submissionContext (stale proto): every completed or killed application keeps its whole AM launch context in the ResourceManager heap after YARN-65's cleanup, bounded only by count (1,000 completed applications), so a job submitter's submitted-and-killed applications fill the heap (≈ 8 at 2 GiB, ≈ 137 at the JVM default)  <!-- file: hadoop/cases/RMAppImpl.submissionContext--stale-proto-launch-context-kept-per-completed-app/RMAppImpl.submissionContext--stale-proto-launch-context-kept-per-completed-app.md -->

| Field | Value |
|---|---|
| Case ID | `B33` = `hadoop:B33` (B = bypass case, renamed from `U33` by the owner 2026-12-08 — reclassified as bypass (accounting mismatch: `max-completed-applications` counts applications, not bytes, and YARN-65's release leaves the parsed proto); the stage-2 text below keeps the original wording. Original note: U = unprotected-accumulation case: memory no control's contract covers; README "ID prefixes"; next free Hadoop number after B32, §1.5) |
| From | `hadoop:OC-270` of the phase 1 OOM candidate list (added 2026-12-07 from U12's §4 owner note (a), owner approval 2026-12-07) |
| Phase-1 case file | none (a phase-2 lead from U12; U12's phase-1 case is [`mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/mapreduce.job.cache.limit.max-resources-addFile-maxNumOfResources--autonomous.md), a client-side count limit that does not touch this holder) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read at `systems/hadoop/source/` of this repository, unmodified); built distribution on `pc72`: `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (checked 2026-12-07, read only); OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (source reading, read-only JIRA queries and a read-only look at `pc72`; nothing run against any Hadoop daemon) |
| Stage 2 (verify) | fresh OOM-agent stage-2 session working as Jingsong, 2026-12-07/08, on `pc72` only (lock 21:51–01:47 MST; 21 runs; no design amendment, notes N1–N12; §3–§4) |
| Verdict | **true positive** — `verified-OOM · deployment` (§4) |
| Client type | malicious — repeated submit+complete of apps whose AM launch context holds 699,050 bogus local resources or 986,894 env entries (16 MiB each); pathological requests sized to the limit (owner rule 2026-12-08) |

**Domain:** ResourceManager Java heap (one budget; no direct memory, no container). **Direction:** unprotected accumulation
· retention (count-only retention of a residue that YARN-65's release step was meant to drop; §2.1). **Regime:** default
(shipped `*-default.xml` and `capacity-scheduler.xml`, bring-up settings only, `simple` auth, RM recovery off). **Main
budget:** 2 GiB RM heap (V7 ideal); upward 4, 8, 16 GiB and the JVM default (no heap variable: ¼ of RAM, 30.0 GiB on
`pc72`). **Isolated variable:** k_done, the number of completed (killed) applications, at a fixed AM launch context of
16 MiB of wire. **Node needs:** `pc72` only (125.8 GiB, 40 cores, 703 GiB free on `/mydata`); RM + 1 NodeManager, no HDFS;
≈ 4.5 h of node time planned (cap 6.0 h), ≤ 23 runs.

## Summary

- **Hypothesis under test.** When a YARN application ends (KILLED, FINISHED or FAILED), `RMAppImpl.FinalTransition` calls
  `clearUnusedFields` (`RMAppImpl.java:1515`, `:1897-1900`), the YARN-65 fix that was written to drop the AM launch
  context of completed applications. It calls `submissionContext.setAMContainerSpec(null)`, and in
  `ApplicationSubmissionContextPBImpl` that only clears the builder (`:327-334`, `maybeInitBuilder` `:176-182`): the
  `proto` field, which the RPC parse filled (`:87-92`), still references the parsed message with the whole AM
  `ContainerLaunchContext` (local resources, environment, commands, service data, tokens) until a `getProto()` that no RM
  path calls on a completed application. The decoded AM environment also stays in `RMAppImpl.applicationSchedulingEnvs`
  (`:153`, `:515-520`). The completed application stays in `RMContext` until 1,000 newer applications complete
  (`yarn.resourcemanager.max-completed-applications`, `RMAppManager.java:344-369`) — a count with no byte bound. U12
  measured the residue: **181.5 MB of heap per completed application** whose context carries 16 MiB of minimal
  local-resource entries (10.8 × its wire bytes; the same as a pending one), so the count cap's byte ceiling is
  1,000 × 181.5 MB ≈ 181.5 GB, far above any heap a node here can give (§2.4).
- **Predicted endpoint:** a job submitter submits such applications one at a time and kills each at once (no waiting, no AM
  share needed); the RM heap grows by ≈ 181.5 MB per completed application and nothing frees it until an
  `OutOfMemoryError` at **k_done ≈ 8 at 2 GiB (band 7–11)**, ≈ 18 / 37 / 75 at 4 / 8 / 16 GiB and **≈ 137 at the shipped
  30.0 GiB default heap (band 113–170)**, every value ≤ 17 % of the 1,000 completed applications kept, so the cap never
  evicts one. First, most likely, caught in the IPC handler parsing the next submission (the RM stays up with its heap
  pinned, other users' calls stall: O1), or escaping in another thread / the IPC Reader, after which the RM halts or exits
  (O2). Both are OOM endpoints (owner ruling 2026-12-06). With recovery off a restart forgets every application.
- **Root cause claimed:** an incomplete release (YARN-65, fixed in 2.9.0/3.0.0-beta1, in 3.4.2): the cleanup nulls the AM
  spec through the record API, which works for a builder-made context (the fix's unit test builds it that way) but not
  for an RPC-parsed one, whose stale `proto` keeps everything; and the only retention bound for completed applications
  counts them. Interpretation: suspected implementation defect (known-fixed, incomplete; stage 3-a decides).
- **What this case adds to U12.** U12's verdict rests on *queued* applications (behind another user's application holding the AM share);
  its arm T-done (submitted-and-killed, k_done = 8 at 2 GiB 3/3) and one I2 run were supporting evidence for this holder. Here the
  completed-application claim gets its own V1–V7: the default-heap arm U12 dropped (A1), a nearest control of completed
  applications (CA-done), the intervention ×3 (I2), the count cap's analysis and two cap checks (CS-done: 1,200 tiny
  completed apps plateau; I3: a cap sized for the bytes), the upward heaps, and two supporting paths U12 did not run:
  applications that **finish normally with no other user's application** (A-FIN, unmanaged AM) and the decoded-env residue
  (A-ENV-done, I2-ENV) (§1.2).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-07)

> | OC-270 | 2026-12-07 | none | phase-2 (U12) | ResourceManager completed applications keep their whole AM launch context: when an application ends, YARN-65's `clearUnusedFields` calls `setAMContainerSpec(null)`, which clears only the PB builder; the parsed `ApplicationSubmissionContextPBImpl.proto` still references the whole AM spec (local resources, environment), and the decoded env stays in `applicationSchedulingEnvs`. Bounded by count only (`yarn.resourcemanager.max-completed-applications` = 1,000), not by size: a job submitter's applications submitted and killed at once (no pending state, no AM share needed) leave ≈ 10.8 × their wire bytes each. Verified inside U12 as its arm T-done (k_done = 8 at 2 GiB, 3/3; U12's I2 release-at-completion build removes it); OC-259's completed-app part names the same holder. Proposed in U12's §4 owner note (a); added on the owner's approval. [details](../../../OOM-exp/hadoop/cases/RMAppImpl.submissionContext--am-launch-context-kept-per-app/RMAppImpl.submissionContext--am-launch-context-kept-per-app.md) | CP-14, CP-15, CP-1 | open (owner answer relayed by session misconfiguration-ab, 2026-12-07) |

**Checked against the source (§2.1) and U12's records; corrections and additions to the row:**
- **The residue is the whole AM spec, not only local resources:** `amContainerSpec_` in the stale proto holds every field of
  the parsed `ContainerLaunchContextProto` (`yarn_protos.proto:818-828`). The cached `amContainer` wrapper is nulled
  (`:333`), so the record API reports no spec (`getAMContainerSpec()` reads the builder, `:314-324`) while the bytes stay
  reachable: `RMAppImpl.submissionContext` (final, `RMAppImpl.java:139`) → `proto` → `amContainerSpec_`, and the attempt's
  `RMAppAttemptImpl.submissionContext` points to the same object (U12 §2.1 step 3). U12's T-done dump shows exactly this
  chain for eight KILLED applications (699,050 entries each, wrapper null).
- **Why YARN-65's test did not see it:** `TestRMAppTransitions` builds its context with `new ApplicationSubmissionContextPBImpl()`
  (builder mode; `TestRMAppTransitions.java:409` at the pin) and asserts `getAMContainerSpec() == null` after finish
  (`:1345-1418`); in builder mode `proto` is the default instance, so clearing the builder is enough. Only a context that
  arrived over RPC (`new ApplicationSubmissionContextPBImpl(proto)`, `viaProto = true`) keeps the stale message.
- **Applies to every final state:** `FinalTransition` (`RMAppImpl.java:1503-1517`) is the common transition of KILLED,
  FINISHED and FAILED (`AppKilledTransition extends FinalTransition`, `:1438`). The killed path is the cheapest trigger (one
  `killApplication` per application); A-FIN checks the normal FINISHED path.
- **The env part:** `applicationSchedulingEnvs` (a decoded `HashMap` of the AM environment, `RMAppImpl.java:153`, `:515-520`)
  is not touched by `clearUnusedFields`; U12's R0 measured r_done_ENV = 186.3 MB per completed ENV16 application (80 MB of
  r_ENV = 266.1 MB released, the rest kept in the stale proto's `environment_` and the decoded map).
- **The state store does not add or remove anything here at defaults:** recovery is off (`yarn-default.xml:505-510`), the RM
  uses `NullRMStateStore` (`ResourceManager.java:825-836`); see §2.4 for the store with recovery on (out of scope).

### 1.2 Relation to U12 (duplication, stated honestly)

| | U12 (`RMAppImpl.submissionContext--am-launch-context-kept-per-app`) | B33 (this case) |
|---|---|---|
| Holder | the same object graph: `RMAppImpl.submissionContext` → parsed proto → AM CLC | the same graph, reached **after completion** through the stale `proto` |
| Lifetime / bound | while pending or running: count `maximum-applications` = 10,000 | after completion: count `max-completed-applications` = 1,000 |
| Precondition | another user's running application holds the queue's 10 % AM share, so the crafted ones wait | none: each application is submitted and killed (or finishes) at once; no pending state, no AM share |
| Defect | no RM-side bound on the size of a kept submission context (YARN-1546 open; YARN-8972's check only in the Router) | the YARN-65 release step is incomplete on the RPC path, and the completed-app bound counts apps, not bytes |
| Fix / intervention | I1: RM-side 1 MB context-size check | I2: rebuild the proto (and drop the decoded env) at completion — U12's `harness/i2/release-on-finish.diff`, unchanged |
| Prior art (stage 3-a) | `new`, YARN-1546 possible partial | YARN-65 / YARN-6524 same holder, fixed (incomplete) — a different label (§1.4) |
| Evidence already filed | V1–V7 for pending apps; for completed apps: T-done-2G 3/3 (k_done = 8, 8, 8; one RM halt, exit 255), I2 1/1, R0 (r_done_LR = r₀), one dump (eight KILLED apps, 699,050 entries each via `submissionContext.proto`) | — |
| Evidence missing for the completed-app claim | (none needed for U12's verdict) | **V1 at the shipped default heap** (T-done-def dropped by U12's amendment A1), upward heaps, **V2** (no completed-app control ran: U12's CA and CS were pending apps, CB never created an `RMAppImpl`), **V4 ≥ 3 runs** (I2 ran once), the cap's own check, the FINISHED path, the env residue |

**Conclusion on duplication.** The completed-application mechanism is *observed* in U12 (T-done-2G 3/3) but only as a
supporting arm; U12's verdict and Result line rest on pending applications. A separate case is warranted because (a) the
defect, its fix and its JIRA history differ (YARN-65's incomplete release vs. a missing size bound), so stage 3-a and the
paper count it differently; (b) the trigger needs no pending state and no other user's application (a weaker precondition);
(c) the claim lacks V1 at the default heap, any V2 control and V4 ×3. This case therefore **re-runs T-done-2G ×3 on its own
node** (cheap, ≈ 15 min, so V1 does not depend on cross-node equivalence), adds what is missing, and cites U12's T-done
runs as prior evidence and the basis of its predictions. If the owner prefers to fold it into U12 instead (owner call 1,
§2.9), the arms below become a dated U12 amendment with no other change and the candidate row reads `duplicate of OC-198
(U12 arm T-done)`.

### 1.3 Phase-1 case and stage 4

None. OC-270 is a phase-2 lead (Agent `phase-2 (U12)`); no phase-1 case names `max-completed-applications` or the stale
proto, and no stage-4 run measured this holder. U12's R0 (8 GiB, diagnostic) and T-done runs are the only prior
measurements: r_done_LR = 181.5 MB (= r₀), r_done_ENV = 186.3 MB, histograms after 2/4/6/8 killed apps 394.8 / 758.1 /
1121.8 / 1485.3 MB (U12 §3.1–§3.2).

### 1.4 JIRA prior art (read-only; nothing posted)

U12's §1.4 (snapshot 2026-12-07 20:20–20:33 UTC, raw JSON in U12's `jira/`) applies and is not repeated; its rows on point
here are q1 (`clearUnusedFields`: 0 hits), q10 (`max-completed-applications` × memory: YARN-65, YARN-4464, YARN-7150), q12
(`setAMContainerSpec`: YARN-65, YARN-5028, YARN-7786). Added for this case: snapshot **2026-12-08 04:41–04:43 UTC**, public
REST API `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 3 s apart (`scripts/jq.sh`, copied from U12); raw
JSON in `jira/` here (`q1.json`–`q8.json`, issue files `<KEY>.json`, `snapshot.txt`). `P` = `project in (HADOOP, HDFS, YARN,
MAPREDUCE)`.

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `P AND text ~ "clearUnusedFields"` | 0 | — (re-check of U12 q1) |
| q2 | `project = YARN AND summary ~ ("completed applications"/"finished apps"/"completed apps"/"finished applications") AND summary ~ (memory/footprint/heap/OOM)` | 4 | **YARN-65**, **YARN-6524**, YARN-7150, YARN-6565 (AMRMProxy, off point) |
| q3 | `P AND text ~ "maybeInitBuilder"` | 24 | none on point (PBImpl builder bugs: YARN-2731, YARN-8548, YARN-2103, YARN-12076; YARN-7786 = YARN-65's NPE regression) |
| q4 | `P AND text ~ "viaProto" AND (memory/leak/heap)` | 12 | none (YARN-6523 heartbeat credentials, YARN-4647 thread safety, …) |
| q5 | `project = YARN AND text ~ "ApplicationSubmissionContextPBImpl"` | 33 | none on point (YARN-7386 duplicate strings, YARN-8972 Router size check, YARN-10779 tag case, YARN-4976 NPE) |
| q6 | `project = YARN AND text ~ "AMContainerSpec" AND (memory/heap/OOM/footprint)` | 3 | YARN-65, YARN-6982, YARN-5028 |
| q7 | `project = YARN AND text ~ "max-completed-applications" AND (OutOfMemoryError/OOM)` | 0 | — |
| q8 | `project = YARN AND text ~ "applicationSchedulingEnvs"` | 2 | YARN-7494, YARN-11026 (origin of the env copy; related) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`; YARN-65 from U12's `jira/YARN-65.json`):

| Issue | State | What it says | Match (stage-3-a scale, stage-1 reading) |
|---|---|---|---|
| **YARN-65** "Reduce RM app memory footprint once app has completed" (2012-03-08) | **Fixed** 2.9.0 / 3.0.0-beta1 / 3.1.0 (commit `06e5a7b5cf1`, 2017-09-26; `git merge-base --is-ancestor 06e5a7b5cf1 rel/release-3.4.2` = true in `~/jira-s3/hadoop-history.git`) | "the `submissionContext` in RMAppImpl contains references to protocolbuffer objects … that probably aren't necessary to keep around once the application has completed"; the committed fix sets `AMContainerSpec` to null in `FinalTransition` (Rohith Sharma K S, 2017-08-10: "setting AMContainerSpec to null rather than setting individual fields") | **exact holder, fix incomplete**: the fix is in 3.4.2 but does not release the parsed proto, which still holds the spec (U12 R0 and T-done dump) → candidate label **known-fixed (incomplete)** (playbook stage 3-a step 4). Not a positive control: the pinned version still has the defect |
| **YARN-6524** "Avoid storing unnecessary information in the Memory for the finished apps" (2017-04-25) | Resolved, **Duplicate** of YARN-65 | "around 9k finished apps each with 257 LocalResource amounting to 108 kbytes per app … nearly taking ~ 0.8 GB of memory. In Low end machines this would create resource crunch in RM" | **exact holder** (finished apps' AM local resources on the RM heap, memory symptom, no OOM); closed into YARN-65 |
| YARN-6982 "Potential issue on setting AMContainerSpec#tokenConf to null before app is completed" | Fixed 2.9.0 / 3.0.0-beta1 | review fallout of YARN-65 (clear only after completion) | related |
| YARN-5028 "RMStateStore should trim down app state for completed applications" | Fixed | the store's copy of a completed application gets a pruned context (`RMStateStore.java:311-335`) — the store side was fixed by building a new context, the in-memory side was not | related (shows the store copy is pruned; §2.4) |
| YARN-7150 "Yarn crash [max number of completed apps kept in memory met]" (2017-09-03) | Open | RM slow with 10,000 completed apps and 4.7 MB `getApplications` responses; reply: "expected behavior" | related (symptom with completed apps; no holder or root cause) |
| YARN-4464 | Fixed 3.0.0-alpha2 | default 10,000 → 1,000 completed apps (recovery time) | related (the count cap and its default) |
| YARN-12076 "Fix incorrect field mappings in YARN protobuf record implementations" (2026-11-29) | Fixed 3.4.4 / 3.5.1 / 3.6.0 | wrong field in eight PBImpl accessors/clearers; `ApplicationSubmissionContextPBImpl` not among them | none (checked because it is a recent PBImpl clearing fix) |

**Git after the pin:** at `trunk` = `4593f374309` (2026-12-08) `clearUnusedFields` (`RMAppImpl.java:1897-1900`) and
`ApplicationSubmissionContextPBImpl.setAMContainerSpec` (`:327-334`) are unchanged; `git log rel/release-3.4.2..trunk` lists
no commit on `ApplicationSubmissionContextPBImpl.java` or `RMAppManager.java`, and on `RMAppImpl.java` only YARN-11765 (+ its
revert), YARN-11759 and YARN-11708 (off point). No upstream fix after 3.4.2.

**Documented?** `yarn-default.xml:852-856` ("The maximum number of completed applications RM keeps.") and `:569-582` (the
state-store twin, about recovery time) bound completed applications by count; nothing warns that a completed application's
launch context stays on the heap or about its size. Not `documented`.

**Stage-1 prior-art verdict:** **known-fixed (incomplete)** candidate (exact holder YARN-65, YARN-6524; the fix in the pinned
version does not cover the RPC-parsed form). Picked as a normal candidate, not a positive control (the defect is present in
3.4.2). Stage 3-a decides.

### 1.5 Case ID

Hadoop case numbers in use (committed and untracked, checked 2026-12-07 with `grep -rhoE "hadoop:[UBCSR][0-9]+"` over
`experiments/` and `paper/`, the case folders' headers, `_INDEX.md`, and `git log --all`): C1, S1, U2, U3, U4, C5, U6, C7, B8,
B9, B10, U11, U12, B13, B30, U31, B32 (B32 = OC-269, untracked folder `DataTransfer.vintPrefixed--…`). `B31` and `C32` appear
only as alternative-prefix remarks inside U31's and B32's files; `C30` inside B30's. **Next free number: 33.**
**Prefix U** (unprotected accumulation): the holder has no control whose contract covers its bytes — the completed-app cap
counts applications (K ≤ 1,000 holds), YARN-65's `clearUnusedFields` is a footprint cleanup, not a capacity control — so by
the protocol's *Classification by measurement* ("no applicable control") this is unprotected accumulation · retention, the
same reading U11 (count-only retention of killed applications' messages) and U12 used. The bypass sub-direction "ownership /
release defect" (B) also describes the root cause (an intended release that leaves a residue per cycle); owner call 2
(§2.9) can re-label it `B33` with no other change.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — retention** (count-only bound, incomplete release); technique notes: [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) "Picking and sizing" for the count × size product against each heap, [`bypass-playbook.md`](../../../bypass-playbook.md) "Ownership/release defect" for the residue per fill/complete cycle and the restored-release intervention)

Paths below as U12: RM = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/`,
PB = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/api/records/impl/pb/` (3.4.2).

1. **Submit and parse** (as U12 §2.1 steps 1–2). `submitApplication` on port 8032; the IPC Reader admits a frame
   ≤ `ipc.maximum.data.length` = 134217728 B; the handler parses the `SubmitApplicationRequestProto` into a tree of copied
   `ByteString`s and nested messages; `ClientRMService.submitApplication` size-checks only `tokensConf` (12,800 B);
   `RMAppManager.createAndPopulateNewRMApp` creates the `RMAppImpl` with the `ApplicationSubmissionContextPBImpl(proto)`
   (`viaProto = true`, PB `:87-92`) and puts it into `rmContext.getRMApps()` (RM `RMAppManager.java:572`). The constructor
   copies the decoded AM environment into `applicationSchedulingEnvs` (`rmapp/RMAppImpl.java:515-520`).
2. **Kill (or finish).** `killApplication` → `RMAppImpl` `KILL` from ACCEPTED → `KILLING` → the attempt is killed →
   `FINAL_SAVING` (the `NullRMStateStore` save is a no-op) → `KILLED` through `AppKilledTransition`, which extends
   `FinalTransition` (`:1438`, `:1503-1517`). A finishing unmanaged AM takes the same `FinalTransition` (FINISHED).
3. **The release that does not release.** `FinalTransition` calls `clearUnusedFields` (`:1515`, `:1897-1900`):
   `submissionContext.setAMContainerSpec(null)` → `maybeInitBuilder()` (PB `:176-182`: `viaProto` is true, so
   `builder = newBuilder(proto)` and `viaProto = false`) → `builder.clearAmContainerSpec()` → `amContainer = null`
   (PB `:327-334`). The field `proto` (PB `:66-67`) is not touched; it is replaced only by `getProto()` / `mergeLocalToProto()`
   (`:104-109`, `:168-174`), which `hashCode`, `equals` and `toString` also call (`:111-128`). No RM path calls them on a
   completed application at defaults (U12 §1.1; the store's `pruneAppState` builds a *new* context for the store's copy,
   `recovery/RMStateStore.java:281-282`, `:311-335`). `setLogAggregationContext(null)` (`:1899`) is the same. The decoded
   `applicationSchedulingEnvs` is not touched.
4. **Retention by count.** `FinalTransition` sends `APP_COMPLETED` (`:1533-1534`); `RMAppManager.handle` (`RMAppManager.java:740-744`)
   runs `finishApplication` (`:295-307`: appends the id to the `LinkedList completedApps`, `:109`), `logApplicationSummary`
   (`:276`) and `checkAppNumCompletedLimit` (`:344-369`): only while `completedApps.size() > maxCompletedAppsInMemory`
   (= `yarn.resourcemanager.max-completed-applications` = 1000, `:133-135`, `YarnConfiguration.java:1132-1134`,
   `yarn-default.xml:852-856`) is the oldest id removed from `rmContext.getRMApps()` (and the ACL manager). Nothing else —
   no timer, no size — removes a completed `RMAppImpl`; a restart does (recovery off). The state-store loop above it
   (`:346-357`, `maxCompletedAppsInStateStore` = the same 1,000, capped at the in-memory value, `:136-142`) removes the
   store's record only.
5. **Per-application residue** (U12, measured): LR16 context (16,777,209 B CLC, 699,050 minimal local-resource entries) →
   **r_done = 181.5 MB** per completed application (= r₀ of a pending one: nothing released); ENV16 (986,894 env entries) →
   r_done_ENV = 186.3 MB. A small application (9-byte CLC) costs ≈ 12 KB (U12 CS: 0.28 MB for 24 apps).
6. **Failure path** (U12 §2.1 step 6 and its §3.3 notes 2–3): an OOM in an IPC handler is caught and returned to the caller
   (RM up); one in the IPC Reader → `ExitUtil.terminate(1, "Bug in read selector!")` (common `ipc/Server.java:1522-1524`);
   one in the `AsyncDispatcher` → RM shutdown; any other uncaught OOM → `YarnUncaughtExceptionHandler` → `halt(-1)` (U12
   T-done-2G-2: exit 255). With `NullRMStateStore` a restarted RM has no applications.

**Direction and interpretation.** The only bound on how many residues coexist is a count (`max-completed-applications`,
K ≤ 1,000), whose byte ceiling is 1,000 × r_done, and r_done is the client's choice up to the 128 MiB frame (≈ 1.45 GB per
application at the frame limit, ×10.8). No control's contract covers the residue's bytes, and the step meant to drop it
(YARN-65) leaves it reachable. By the protocol: **unprotected accumulation · retention**, interpretation: suspected
implementation defect (incomplete fix of YARN-65). The isolated variable is **k_done** at a fixed context (16 MiB of wire);
the budget varies by arm.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 completed-app residue** (the holder) | parsed `ApplicationSubmissionContextProto` → `amContainerSpec_` (`localResources_`, `environment_`, commands, service data, tokens) held by the stale `ApplicationSubmissionContextPBImpl.proto` of `RMAppImpl.submissionContext` (and `RMAppAttemptImpl.submissionContext`, same object); released only when the app leaves `rmContext.getRMApps()` | **none** in bytes (YARN-65's `clearUnusedFields` is meant to drop it; ineffective for an RPC-parsed context) | one per completed application | D2 (count only) | until 1,000 newer completions, or an RM restart | RM heap |
| **D1b decoded env** (A-ENV-done) | `RMAppImpl.applicationSchedulingEnvs` (`HashMap` of interned Strings, `:153`, `:515-520`) | none | one per application | D2 | as D1 | RM heap |
| **D2 completed-app cap** | `RMAppManager.completedApps` / `checkAppNumCompletedLimit` (`:344-369`) | **1,000 applications** (`yarn.resourcemanager.max-completed-applications`, count) | per RM | the only retention control; byte ceiling 1,000 × r_done | — | — |
| **D2b state-store twin** | `yarn.resourcemanager.state-store.max-completed-applications` = `${max-completed-applications}` = 1,000 (`yarn-default.xml:569-582`) | count, store records only | per RM | `NullRMStateStore` at defaults: no copy; with recovery on, the store keeps a *pruned* context per completed app (YARN-5028), on disk/ZK, not on the heap | — | — |
| **D3 request frame** | `Server.Connection` data buffer + the handler's parse | `ipc.maximum.data.length` = 134217728 B per frame (hard, wire bytes) | per call; 50 handlers (`yarn.resourcemanager.client.thread-count`) | — | per call | bounds one context's wire bytes, not D1 (≈ 10.8× the wire on the heap, kept after the call) |
| **D4 application count** | CapacityScheduler `maximum-applications` | 10,000 pending + running | per RM / queue / user | counts live apps; completed ones leave it | — | not reached (≤ 1 crafted app live at a time) |
| **D5 AM share** | `maximum-am-resource-percent` = 0.1 → 1024 MiB | scheduling | per queue | not needed for D1: killed apps never wait; the occupier keeps the crafted AMs from being launched on the NM in the submit→kill window (§2.5) | — | — |
| **D6 `tokensConf`** | `ClientRMService.java:641-653` | 12,800 B | per submission | a different CLC field | — | — |
| **D7 Router ASC check** | `RouterServerUtil.checkAppSubmissionContext` | `yarn.router.asc-interceptor-max-size` = 1MB | per submission through a Router | not deployed (no Router, `yarn.federation.enabled` = false) | — | — |

Existing verdicts used as leads only: U12 measured D1 (R0, T-done-2G, I2) on `pc82`; U11 measured D2's eviction
(CC: 1,000-app plateau, eviction lines) on `pc91`. Every row was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Node and build:** `pc72` (`pc72.cloudlab.umass.edu`; checked read-only on 2026-12-07: no `/mydata/s4/NODE-LOCK`, no Java
  process, `/mydata/jingsong-oom/` = `B13`, `U3`, `U4` only), Ubuntu 22.04, kernel `5.15.0-203-generic`, 131,943,324 kB
  (125.8 GiB) RAM, 40 cores, `/mydata` 703 GiB free, an 8 GiB swap partition (1.3 MB used). Hadoop 3.4.2 distribution
  `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (RM jar `share/hadoop/yarn/hadoop-yarn-server-resourcemanager-3.4.2.jar`
  present), copied per stage-2 session to `/mydata/jingsong-oom/B33/hadoop` (unpatched); I2 uses a separate copy
  `hadoop-i2` with one replaced jar (§2.8). `~/.m2/repository` on `pc72` (1.7 GB) for the offline module build. Record
  `swapon --show`, the RM's cgroup and `memory.max` (none expected).
- **JDK and GC:** OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); no GC flag in the shipped `yarn-env.sh` →
  Parallel GC (`UseParallelGC := true`); JVM default `MaxHeapSize` = **32,210,157,568 B (30.0 GiB)** on `pc72` (`java
  -XX:+PrintFlagsFinal -version`, 2026-12-07), the same as U12's `pc82`. No `-Xms`. Record `jcmd <pid> VM.flags` per budget.
- **Capacity constraints (all at shipped defaults in T, CA-done, CS-done, A-FIN, A-ENV-done; V6):** none bounds D1. Record from
  the RM's `/conf` (`getconf.txt`): `yarn.resourcemanager.max-completed-applications` 1000 and
  `yarn.resourcemanager.state-store.max-completed-applications` `${…}` = 1000; `ipc.maximum.data.length` 134217728;
  `yarn.resourcemanager.client.thread-count` 50; `yarn.scheduler.capacity.maximum-applications` 10000 and
  `maximum-am-resource-percent` 0.1 (shipped `capacity-scheduler.xml`, copied unchanged);
  `yarn.resourcemanager.delegation-token.max-conf-size-bytes` 12800; `yarn.scheduler.minimum-allocation-mb` 1024,
  `maximum-allocation-mb` 8192; `yarn.nodemanager.resource.memory-mb` -1 → 8192; `yarn.resourcemanager.am.max-attempts` 2;
  `yarn.resourcemanager.recovery.enabled` false (`NullRMStateStore`); `yarn.acl.enable` false; `hadoop.security.authentication`
  simple; `yarn.federation.enabled` false; system-metrics publisher and timeline service off. None derives from the heap.
  **Changed only in an intervention arm** (V6 exception): I3 sets `yarn.resourcemanager.max-completed-applications` = 4.
- **Bring-up settings (environment, not capacity):** as U12 — `yarn.resourcemanager.hostname=<node FQDN>`,
  `yarn.nodemanager.local-dirs`, `yarn.nodemanager.log-dirs`, `hadoop.tmp.dir`, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR`
  under the run folder; `fs.defaultFS` stays `file:///` (no HDFS: no crafted AM is launched). No aux service. Full
  `*-site.xml` diffs kept per run (`conf-diff.txt`).
- **Instrumentation flags (no effect before the failure):** `YARN_RESOURCEMANAGER_OPTS="-Xloggc:<run>/gc-rm.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`. No `HeapDumpOnOutOfMemoryError` in any run
  (each 2 GiB OOM dump took U12 ≈ 35 min to analyse); one **live** dump (`jmap -dump:live`) at the end of CA-done-1's hold
  (≈ 0.8 GB), analysed with U12's `dump-analyze.sh` and deleted.
- **Budget (V7): the RM Java heap**, set per arm with `YARN_RESOURCEMANAGER_HEAPSIZE` (`yarn-env.sh:37`, applied as `-Xmx` by
  `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*: **2 GiB** (main, the standing rule's ideal; a small
  production RM), **4, 8, 16 GiB** (upward search), **JVM default** (no heap variable, as shipped: 30.0 GiB on `pc72`; the
  largest budget). R0-done runs at 8 GiB as a diagnostic calibration, not a V-run. Direct memory: not involved.
  Container/cgroup: none (the RM is not containerised by default).
- **Bystanders:** NodeManager `YARN_NODEMANAGER_HEAPSIZE=1g`; client JVMs (driver `-Xmx4g`, probe and occupier AM
  `-Xmx256m`), all recorded.

### 2.4 Ceiling arithmetic and the 1,000-application cap

- **C (contract):** none for D1. D2's implied byte ceiling = 1,000 × r_done, with r_done set by the client.
- **Per-application residue (U12, measured on the same build and JDK):** r_done (LR16) = **181.5 MB** (R0: r_done_LR = r₀ =
  181.5 MB; T-done-2G-1 histograms +181.7 MB per killed app); r_done_ENV = 186.3 MB; small app ≈ 12 KB. Baseline B₀ =
  31.5–31.9 MB (RM + 1 NM + the occupier). Fraction of the heap reached at the OOM, f (U12 §3.3 note 5): 0.69 at 2 GiB, 0.77
  at 4 GiB and above.
- **Bytes kept by the full completed-app list at shipped defaults:**

  | Context per app (wire) | r_done | × 1,000 completed apps (D2 full) | vs. the shipped default heap (30.0 GiB, usable ≈ 24.8 GB) |
  |---|---|---|---|
  | small (9 B CLC) | ≈ 12 KB | ≈ 12 MB | cap holds |
  | YARN-6524's cluster (257 local resources ≈ 108 KB heap) | ≈ 0.11 MB | ≈ 0.11 GB | cap holds |
  | 2.3 MB of minimal entries (≈ 95,000 entries) | ≈ 24.8 MB | ≈ 24.8 GB | the break-even at the default heap |
  | **16 MiB, LR16 (this design)** | **181.5 MB** | **≈ 181.5 GB (169 GiB)** | **7.3 × the usable default heap**; 122 × the usable 2 GiB heap |
  | ≈ 128 MiB (the frame limit; one parse ≈ 1.4 GB transient) | ≈ 1.45 GB | ≈ 1.45 TB | — |

  **The cap does not bound the residue at any heap a node here can run.** 1,000 LR16 residues fit only in a heap of
  (B₀ + 1,000 r_done + one parse in flight)/0.77 ≈ 236 GB ≈ **220 GiB**; the JVM default reaches that only on a node with
  ≥ 880 GiB of RAM. Turned around, the largest residue per application that 1,000 completed applications can hold without
  an OOM is (f·H − B₀)/1,000: **1.45 MB at 2 GiB** (≈ 134 KB of minimal-entry wire, or ≈ 4,200 MapReduce `file://` cache files
  at ≈ 344 heap bytes each), 3.3 / 6.6 / 13.2 MB at 4 / 8 / 16 GiB, **24.8 MB at the 30.0 GiB default** (≈ 2.3 MB of wire, or
  ≈ 72,000 cache files). Ordinary applications are far below it (hence YARN-6524's 0.8 GB for 9,000 apps); a job submitter
  who chooses the context size is not. So this is a run, not a false positive or skip.
- **Prediction for k_done = completed applications kept when the first OOM occurs** (U12's formula k̂_H = ⌊(0.80·H − B₀)/r⌋,
  band ±20 %, which bracketed all of U12's measured k₁ and k_done; R0-done refines it with this node's r_done and B₀):

  | H | k̂ (band) | U12 measured (same payload) | kmax (stop, = 2 × band top, < 1,000) | share of the 1,000 cap at the band top |
  |---|---|---|---|---|
  | 2 GiB | **9 (7–11)** | k_done = 8, 8, 8 (T-done-2G); pending k₁ = 8, 8, 8 | 22 | 1.1 % |
  | 4 GiB | 18 (14–22) | pending 18 | 44 | 2.2 % |
  | 8 GiB | 37 (30–45) | pending 36 | 90 | 4.5 % |
  | 16 GiB | 75 (60–91) | pending 73 | 182 | 9.1 % |
  | JVM default 30.0 GiB | **141 (113–170)** | pending 136, 137, 137 (T-done-def not run, U12 A1) | 340 | 17 % |

  Every band is ≤ 170 ≪ 1,000: D2 never evicts a crafted application before the OOM (no "max number of completed apps kept
  in memory met" line is expected in any T run). **A-ENV-done** (ENV16, r_done_ENV 186.3 MB): k̂(2 GiB) = 9, band 6–11
  (U12's pending A-ENV gave 6 at r_ENV = 266 MB). **A-FIN** (LR16, FINISHED): the T band, 7–11.
- **Controls against the same arithmetic:** CA-done k_A = ⌊0.6 × min k_done(T-done-2G)⌋ (point 4): live ≈ B₀ + 4 × 181.5 ≈
  0.76 GB ≈ 0.51 of the 2 GiB OOM point (f·H ≈ 1.48 GB), inside the 30 % margin; CS-done 1,200 small completed apps: plateau at
  B₀ + 1,000 × 12–25 KB ≈ 44–57 MB from the 1,001st completion on, 200 eviction lines (+ 0 for the occupier, which is still
  running); I2 (2 × k_done = 16 LR16 apps): ≤ 0.1 MB each → ≈ B₀; I3 (cap = 4): live oscillates between B₀ + 4 r and B₀ + 5 r
  ≈ 0.76–0.94 GB, 12 eviction lines.
- **The state store (out of the default scope).** Recovery is off by default (`yarn-default.xml:505-510`; `NullRMStateStore`,
  `ResourceManager.java:825-836`), so no store copy exists. With recovery on (non-default): the store writes the original
  context for a live application (heap only transiently while serialising), and on completion replaces it with a *pruned*
  context (YARN-5028, `RMStateStore.java:281-282`, `:311-335`: id, resource, queue, name, priority, tags, type, unmanaged flag,
  ACLs; no local resources or environment); after a restart the recovered completed applications are rebuilt from the
  pruned record and carry no residue. The in-memory residue of applications completed since the start is the same as with
  recovery off. No arm runs recovery on (the stored copy cannot raise the heap above the recovery-off case).
- **Ratio to the counted bytes:** per completed application the RPC layer counts ≈ 16.8 MB (`ReceivedBytes`), D2 counts 1, the
  RM keeps ≈ 181.5 MB.

### 2.5 Workload and environment

- **Node and layout:** `pc72` only; take `/mydata/s4/NODE-LOCK` (HANDOFF rules; owner `jingsong-B33-oom-stage2`) after checking
  that no lock exists and no Java process runs; single node, pseudo-distributed (environment.md §4: daemons one by one, never
  `start-yarn.sh`): **RM + 1 NM, no HDFS**. Run data under `/mydata/jingsong-oom/B33/<run>/`, never `/proj`; never touch
  `/mydata/jingsong-oom/{B13,U3,U4}`. Fresh configuration, state and log directories for every run (clean start).
- **Harness: U12's, reused** (copied into this folder's `harness/` and to `/mydata/jingsong-oom/B33/harness/`): `run.sh`,
  `batch.sh`, `chain.sh`, `SubmitCtx.java`, `OccupierAM.java`, `RmProbe.java`, `sampler.py`, `dump-analyze.sh`,
  `summarize.py`, `excerpt.sh`, `build-jar.sh` + `i2/apply.py` (U12's `release-on-finish` patch, unchanged). Changes allowed
  (implementation, not design; record each in `amendments.md` as a note): `BASE=/mydata/jingsong-oom/B33`, PID file
  `/mydata/s4/DRIVER-jingsong-B33.pid`, application names `u33-<arm>-…`; `run.sh` switches `SITE_EXTRA` (extra `yarn-site`
  properties: I3), `OCC=0` (no occupier: A-FIN; the probe then skips the occupier report), `LIVEDUMP=1` (live dump at the
  end of the hold: CA-done-1), `HOLDHISTO=1` (class histogram at the start of the hold as well as the end: CA-done); the
  endpoint summary also counts "max number of completed apps kept in memory met" lines; `sampler.py` adds `AppsCompleted`
  to the QueueMetrics fields. A-FIN's driver: a `--unmanaged-finish` mode of `SubmitCtx` built from U11's
  `harness/UnregFlood.java` flow (submit an unmanaged AM with the LR16 CLC, wait for LAUNCHED, `getAMRMToken`, register and
  `finishApplicationMaster(SUCCEEDED, "", "")` as the attempt's UGI, wait for FINISHED).
- **RM start** as U12: foreground under an exit-status wrapper (`rm<tag>.exit`), NM with `yarn --daemon start nodemanager`,
  wait for 1 RUNNING node (8192 MiB, 8 vcores).
- **Occupier (workload condition, all arms except A-FIN).** User `alice` runs U12's `OccupierAM` application (AM 1024 MiB,
  heartbeat 1 s, no containers), which holds the queue's 1024 MiB AM share. It is **not needed for the residue** (killed
  applications never wait): it keeps each crafted application in ACCEPTED during the ≈ 0.2 s between submit and kill so that
  no crafted AM container is allocated and launched on the NM (the NM would localize 699,050 nonexistent resources: OC-200's
  holder, outside this case), and it keeps the setup equivalent to U12's T-done. A-FIN needs no occupier (unmanaged AMs get
  no container) and runs without one: a run with no other user's application.
- **Driver** `SubmitCtx` (`HADOOP_USER_NAME=mallory`, `-Xmx4g`), payloads as U12 §2.5: `--payload lr --kb 16384` (LR16:
  699,050 minimal local-resource entries, CLC 16,777,209 B, the same proto object for every application), `--payload env`
  (ENV16, keys distinct per application), `--payload small` (9-byte CLC). Mode `--kill`: per application
  `createApplication` → `submitApplication` (returns at ACCEPTED) → `killApplication` → wait KILLED → next, with no pause,
  until `--count N`, the endpoint (a `RemoteException` naming `OutOfMemoryError`, the RM unreachable for 30 s, or the sampler's
  OOM flag), `kmax` (§2.4) or the arm's time cap. Per application it logs sequence, id, CLC bytes, submit and kill times,
  final state. Client-only settings as U12 (`yarn.resourcemanager.connect.max-wait.ms=10000`, `retry-interval.ms=1000`,
  `yarn.client.application-client-protocol.poll-timeout-ms=120000`; U12 notes N1, N11).
- **Victim probe** `RmProbe` (`HADOOP_USER_NAME=victim`): every 1 s `getYarnClusterMetrics()` and `getApplicationReport(occupier)`
  (A-FIN: cluster metrics only), epoch ms, latency, outcome; from 30 s before the driver to 30 s after the hold or the RM's
  exit. The occupier logs its own heartbeat latency (a second victim reading: another user's running application).
- **Sequence per run** (U12 §2.5): configure → RM → NM → 1 RUNNING node → occupier RUNNING (not A-FIN) → sampler, `jstat`,
  probe → class histogram (B per run) → 30 s baseline → driver → endpoint or count → 120 s hold after an endpoint (or the
  arm's hold) → stop the RM if up and restart it once at the same heap after an endpoint (must come up < 60 s with no
  applications: recovery off) → stop everything, trim the run folder, copy small logs.
- **R0-done calibration (1 run, 8 GiB, diagnostic; recorded before any T run):** occupier up; histogram → B₀; submit + kill
  2 × LR16 → KILLED + 30 s → histogram → **r_done_LR** = ΔU/2; then ordinary reads of the killed applications (`yarn
  application -status` = `getApplicationReport` for both, `GET /ws/v1/cluster/apps`, the web page `/cluster/app/<id>`) →
  histogram (do ordinary reads release the residue? predicted: no, they use getters that do not rebuild the proto); submit +
  kill 2 × ENV16 → KILLED + 30 s → histogram → **r_done_ENV**; hold 300 s → histogram (no time-based release). Gives the
  refined k̂_H = ⌊(0.80·H − B₀)/r_done_LR⌋ (±20 %) used for the T bands, and kmax = 2 × the refined band top.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <rm pid> 1000` (EU, OU, YGC, FGC, FGCT); `gc-rm.log` (each GC; old occupancy after each full GC = live floor) | 1 s / each GC | yes |
| **U, holder** | `jcmd GC.class_histogram`: before the driver (every run), R0-done (each step), **T-done-2G-1 after every completed application** (diagnostic aid: forces a full GC; runs 2–3 without it show whether k_done moved), CA-done at the start and end of the hold, CS-done every 200 apps and at the end, I2/I3/I2-ENV at the end; one **live dump** at the end of CA-done-1's hold, analysed with `dump-analyze.sh` (`jhat`, histogram + OQL per `RMAppImpl`: state, `submissionContext.proto.amContainerSpec_.localResources_`/`environment_` sizes, cached `amContainer`, `applicationSchedulingEnvs` size), then deleted (size and sha256 prefix kept). Run `jhat` only when no RM run is active (memory: ≤ 64 GB jhat heap) | per step | yes |
| **U, process** | `/proc/<pid>/status` VmRSS, VmHWM | 1 s | yes |
| **K (counted side)** | RM JMX (`http://<host>:8088/jmx`): `QueueMetrics,q0=root,q1=default` (`AppsSubmitted`, `AppsPending`, `AppsRunning`, `AppsKilled`, `AppsCompleted`, `AppsFailed`, `AMResourceLimitMB`), `ClusterMetrics`, `RpcActivityForPort8032` (`ReceivedBytes`, `RpcProcessingTimeAvgTime`, `CallQueueLength`), `JvmMetrics`; the D2 counter = number of completed apps kept (`GET /ws/v1/cluster/apps?states=KILLED,FINISHED,FAILED` count at the end of the hold) and the RM log's "max number of completed apps kept in memory met" lines | 2 s / end | it is the counted side (apps, wire bytes) |
| **Endpoint** | RM `.log` and `rm1.out`: first `OutOfMemoryError` with thread and stack; "Bug in read selector!"; "Error in dispatcher thread"; "Halting due to Out Of Memory Error..."; `rm1.exit`; the driver's `RemoteException`; `dmesg` (no kernel OOM kill expected) | after the run | — |
| **Service (other users)** | probe success rate, latency p50/p99/max, first failure; occupier (alice's running application) heartbeat latency; GC log for the 90 %-STW-over-60 s criterion; after an endpoint, the restarted RM's application list (alice's application forgotten) | 1 s | — |
| **Driver** | per application: CLC bytes, submit and kill latency, final state; per run: k_done = applications that reached KILLED (or FINISHED) before the first OOM line | per app | — |

Clocks: one node; daemon logs UTC, the sampler, driver and probe write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** R0-done: r_done_LR = 181.5 MB ± 2 %; the reads leave the heap unchanged (± 1 MB);
r_done_ENV ≈ 186 MB; nothing released over 300 s. In each T-done run at 2 GiB: each submission returns in ≈ 0.8–1.0 s,
each kill completes in ≈ 0.2 s (`AppsPending` back to 0, `AppsKilled` = n); OU after the next full GC steps up by ≈ 181.5 MB
per completed application and never falls; T-done-2G-1's histograms read ≈ B₀ + n × 181.5 MB with
`StringLocalResourceMapProto` ≈ n × 699,050; no eviction line; full GCs from n ≈ 5 on; at **k_done ∈ [7, 11] (point 8)** the
parse of the next submission fails with `OutOfMemoryError: GC overhead limit exceeded` (or `Java heap space`) in `IPC Server
handler … on default port 8032`, caught (driver: `RemoteException(java.lang.OutOfMemoryError)`) — O1 — or the OOM escapes in
another thread (8030 handler, `RMAppLifetimeMonitor`, dispatcher) and the RM halts (exit 255) or exits — O2. The probe and
the occupier's heartbeats slow to seconds or tens of seconds during the full GCs. The restarted RM comes up with no
applications. At 4 / 8 / 16 GiB: k_done in 14–22 / 30–45 / 60–91, at 16 GiB possibly via the IPC Reader (exit 1). At the
JVM default heap: k_done ∈ [113, 170] (point ≈ 137, as U12's pending T-def) after ≈ 13–25 min of full-GC thrash, client
resends of the last submission after the 120 s RPC timeout (U12 N11), O1 or O2, possibly a wedged shutdown (killed after the
hold, U12 T-def-3).

| # | Observation | Reading |
|---|---|---|
| O1 | OOM (caught in an IPC handler, or in another thread with the RM still up) at k_done in band; histogram/dump: the completed applications' residue ≥ 80 % of the live heap | **mechanism confirmed; OOM endpoint** (caught counts, owner 2026-12-06) → with V1–V7 `verified-OOM · deployment` → true positive |
| O2 | as O1, then the RM exits (halt 255, `ExitUtil` 1, dispatcher shutdown) | the same, stronger endpoint: record the thread and exit status |
| O3 | R0-done: r_done_LR < 0.5 × 181.5 MB (completed applications release the context on this node) | holder refuted, contradicting U12: stop after R0-done (no T runs), record, report to the owner; verdict decided with the owner (false positive if confirmed by a second R0) |
| O4 | eviction lines before k_done, or the residue released by an ordinary read or after a hold | the count cap or a read path bounds it: record; false positive if the load was reached |
| O5 | a crafted AM container is allocated/launched or localized by the NM, an application does not reach KILLED, or the occupier is not RUNNING | invalid run: fix and rerun |
| O6 | first OOM while parsing with the residue < 50 % of the live heap | a transient single-request OOM, not this mechanism: record; lower the per-app payload by a dated amendment |
| O7 | O1/O2 with k_done outside the refined ±20 % band | O1/O2 with the arithmetic corrected (record r_done, B₀, f, the heap layout) |
| O8 | at a large budget: ≥ 90 % STW for ≥ 60 s for ≥ 20 min without an OOM by the cap | service loss at that budget (verified-gap there); the largest OOM budget is the boundary |
| O9 | k_done reaches kmax with no OOM | refutes the arithmetic at that heap: record the live floor; retry unless O4 explains it |

**Stopping budget.** Per run: the endpoint + 120 s hold + restart check, or the arm's count and hold; time caps from the first
crafted submission: 15 min (2–8 GiB), 25 min (16 GiB), 45 min (JVM default; then O8 or O9); an RM wedged after the hold gets
SIGTERM, then SIGKILL after 30 s (U12 `stop_pid`). **Whole stage 2: ≤ 23 runs, ≈ 4.5 h of node time planned, cap 6.0 h from
taking the lock to releasing it** (estimate from U12's measured run lengths: 2 GiB ≈ 5 min, CA ≈ 6 min + hold, 4/8 GiB ≈
6 min, 16 GiB ≈ 16 min, JVM default ≈ 28 min, up to 50 min if wedged):

| Step | Runs | Planned |
|---|---|---|
| copy the distribution, compile the harness, `copy-source.sh` + offline build of the I2 jar | — | 25 min |
| R0-done (8 GiB) | 1 | 12 min |
| T-done-2G | 3 | 16 min |
| CA-done (+ the live-dump analysis of CA-done-1) | 3 | 33 min |
| I2 | 3 | 15 min |
| T-done-def | 3 | 90 min (worst case 150) |
| I3 | 1 | 6 min |
| T-done-4G, -8G, -16G | 3 | 28 min |
| CS-done | 1 | 15 min |
| A-FIN, A-ENV-done, I2-ENV | 3 | 18 min |
| cleanup and trimming | — | 10 min |
| **total** | **21** (+ ≤ 2 reruns for O5) | **≈ 4.5 h** (≤ 5.5 h with three wedged default-heap runs) |

**Run order:** R0-done → T-done-2G ×3 → CA-done ×3 → I2 ×3 → T-done-def ×3 → I3 → T-done-4G → T-done-8G → T-done-16G →
CS-done → A-FIN → A-ENV-done → I2-ENV. If the cap nears, drop from the end (I2-ENV, A-ENV-done, A-FIN, CS-done, T-done-16G,
T-done-8G, T-done-4G, I3); V1–V4's required arms (T-done-2G ×3, T-done-def ×3, CA-done ×3, I2 ×3) come first and are not
dropped. No escalation after an OOM beyond the listed budgets.

**Cleanup.** After every run: no Hadoop daemon, YARN container, driver, probe, occupier, `jstat` or `jhat` left (`ps -eo
pid,args | grep -E '[R]esourceManager|[N]odeManager|[O]ccupierAM|[S]ubmitCtx|[j]hat'`), NM local dirs, tmp, staging and pid
dirs deleted, dumps analysed then deleted. At the end: lock and PID files removed; the distribution copies (`hadoop/`,
`hadoop-i2/`) and the source copy deleted (re-creatable); `/mydata/jingsong-oom/B33/` trimmed to logs, GC logs,
histograms, records and the diff; report what is left. `/mydata/jingsong-oom/{B13,U3,U4}` untouched.

### 2.8 Controls and intervention

All at 2 GiB unless stated, same build and flags, fresh state, occupier and probe running (A-FIN: no occupier).

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **R0-done** calibration | 1 | defaults, 8 GiB (diagnostic) | §2.5 | r_done_LR ≈ 181.5 MB, reads release nothing, r_done_ENV ≈ 186 MB, no release over 300 s; refined k̂_H; no OOM |
| **T-done-2G** test | 3 | defaults | LR16 applications submitted and killed one at a time, until the endpoint (kmax 22) | O1/O2 3/3 at k_done ∈ [7, 11] (R0-refined ±20 %); run 1 histograms +181.5 MB per app, flat |
| **T-done-4G, -8G, -16G** upward | 1 each | defaults | as T-done-2G (kmax 44 / 90 / 182) | O1/O2 at 14–22 / 30–45 / 60–91 |
| **T-done-def** shipped heap | 3 | defaults, no heap variable (30.0 GiB) | as T-done-2G (kmax 340) | O1/O2 3/3 at k_done ∈ [113, 170] (point ≈ 137) after full-GC thrash — the largest budget; 0 eviction lines |
| **CA-done** fewer completed apps (V2, nearest) | 3 | defaults | k_A = ⌊0.6 × min k_done(T-done-2G)⌋ LR16 apps submitted and killed, then a 300 s hold | no OOM; live floor B₀ + k_A·r_done (≈ 0.76 GB at k_A = 4), equal (± 1 %) in the histograms at the start and end of the hold; probe ≥ 99 %, p99 < 2 s; run 1's live dump: k_A KILLED `RMAppImpl`s each holding 699,050 entries through `submissionContext.proto`, cached `amContainer` null, ≥ 90 % of the dump |
| **CS-done** tiny contexts, more completed apps than the cap (supporting; the cap at work) | 1 | defaults | 1,200 `--payload small` apps submitted and killed | no OOM; 200 eviction lines; live plateau B₀ + 12–25 MB from the 1,001st completion on; 1,000 apps listed as KILLED at the end; probe ≥ 99 % |
| **I2** release at completion (V4) | 3 | diagnostic build: `clearUnusedFields` also calls `getProto()` (rebuilds the proto from the cleared builder) and assigns a new empty `applicationSchedulingEnvs`; U12's `harness/i2/release-on-finish.diff` and `apply.py` unchanged, built offline on a `copy-source.sh` copy (`mvn -o -q -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager package -DskipTests -Dmaven.javadoc.skip=true`), the jar replacing the shipped one in `hadoop-i2/`. The unmodified build must give O1/O2 (T-done-2G) | 16 LR16 apps submitted and killed (2 × k_done) | no OOM 3/3; all 16 KILLED; live at the end ≈ B₀ (residue < 0.1 MB per app; U12 I2-1: 31.71 MB); `ReceivedBytes` ≈ 268.5 MB as on the stock build; `getApplicationReport` of every killed app still returns state KILLED, name, user and queue (the fix keeps reports working); probe ≥ 99 % |
| **I3** the count sized for the bytes (supporting intervention; constraint changed in an intervention arm) | 1 | `yarn.resourcemanager.max-completed-applications` = 4 | 16 LR16 apps submitted and killed | no OOM; 12 eviction lines; live floor oscillates B₀ + 4–5 r_done (0.76–0.94 GB), end histogram B₀ + 4 r_done: the completed-app list is the residue's only root, and the count cap protects only when sized for r |
| **A-FIN** normal finish, no other user's application (supporting) | 1 | defaults, **no occupier** | LR16 **unmanaged-AM** applications: submit, register, `finishApplicationMaster(SUCCEEDED)`, wait FINISHED, next; until the endpoint (kmax 22) | O1/O2 at k_fin ∈ [7, 11]; `AppsCompleted` = k_fin, `AppsKilled` 0; no NM container launched |
| **A-ENV-done** env payload, completed (supporting) | 1 | defaults | ENV16 apps submitted and killed, until the endpoint (kmax 22) | O1/O2 at k_done ∈ [6, 11]; submissions ≈ 6 s each (env decode) |
| **I2-ENV** release at completion, env payload (supporting) | 1 | I2 build | 2 × A-ENV-done's k_done ENV16 apps submitted and killed (14 if A-ENV-done was not run) | no OOM; live at the end ≈ B₀ (both the stale proto's `environment_` and the decoded map released) |

**V-mapping:** V1 = T-done-2G 3/3 and T-done-def 3/3 (T-done-4G/8G/16G 1/1 each for the upward search); V2 = CA-done 3/3
(nearest: the same payload and path, fewer completed apps, held), CS-done (the cap at work with tiny contexts) and, as
recorded prior evidence on the same build, U12's CB/CS; V3 = R0-done histograms, T-done-2G-1's per-app histograms,
CA-done's histograms and live dump (the residue via the stale proto of KILLED applications) against K (`AppsKilled`,
`AppsCompleted`, completed apps kept < 1,000, no eviction lines, `ReceivedBytes`; no byte counter for D1); V4 = I2 3/3 at
matched load (I3, I2-ENV supporting); V5 = the first OOM line with thread and stack, the GC log, T-done-2G-1's histogram at
k_done, CA-done-1's dump for the holder path; V6 = every capacity setting at its default in T-done, CA-done, CS-done,
A-FIN, A-ENV-done (`getconf.txt`); V7 = 2 GiB (ideal) up to the JVM-default 30.0 GiB.

### 2.9 Owner calls and open points (not design changes)

**Blocking owner calls: none.** Open points and calls that do not block stage 2:

1. **Separate case or U12 amendment.** Recommended: separate (§1.2: different defect, fix and JIRA history; weaker precondition;
   V1 at the default heap, V2 and V4 ×3 missing in U12). If the owner folds it into U12, these arms run as a dated U12
   amendment (A2) with no other change, OC-270 reads `duplicate of OC-198 (U12 arm T-done)` and B33 is not used.
2. **Prefix U or B.** U (no byte control; count-only retention, as U11/U12) is used; if the owner prefers the bypass label
   "ownership / release defect" (YARN-65's release that leaves a residue), file as `B33` with no other change.
3. **The occupier** is kept for equivalence with U12 and to keep crafted AMs off the NM between submit and kill; it is not a
   precondition of the residue (A-FIN runs without any other user's application). A no-occupier kill arm was not designed
   because a crafted AM that the scheduler allocates in the ≈ 0.2 s window would be localized by the NM (OC-200's holder, a
   different daemon), confounding the run.
4. **Recovery on** (non-default) is analysed in §2.4 (the store keeps a pruned context; recovery rebuilds no residue) and not
   run; OC-259's ZooKeeper part stays out of scope (as in U12).
5. **Larger contexts** (e.g. 64 MiB, ≈ 0.73 GB per app, k_done ≈ 34 at the default heap) would shorten the default-heap runs but
   change the per-parse transient and break equivalence with U12's measured r; not designed.
6. **Stage 3-a pointers:** YARN-65 (fixed in 3.4.2, incomplete for RPC-parsed contexts) and its duplicate YARN-6524 (exact
   holder); expected label `known-fixed (incomplete)` (stage 3-a decides).

Stage 3-b note (not part of the design): every step of T-done is a job submitter's action at the lowest Hadoop level that
submits (under `simple` auth any claimed user name with `yarn.acl.enable` = false: submit to `default`, kill its own
applications; A-FIN: run its own unmanaged AM). The ResourceManager is the victim (every user of the cluster; probe and
occupier measure other users; with recovery off a restart forgets every application). The attacker's k_done applications
must stay among the last 1,000 completed ones: on a busy cluster whose other users complete fewer than ≈ 1,000 − k_done
applications during the attack (≈ 1 min at 2 GiB, ≈ 15–25 min at the default heap), the cap never reaches them.

`sha256 of §1–§2 at freeze: 932d0047d50c95e483b02110af6954ef26deee779e7574217357524c7d91515a` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran in one fresh OOM-agent session working as Jingsong on 2026-12-07/08, on `pc72` only (node lock
`/mydata/s4/NODE-LOCK`, owner `jingsong-B33-oom-stage2`, taken 21:51:52 MST, after checking that no lock existed and no
Java process ran). It checked the freeze first (sha256 of §1–§2 = `932d0047…7d91515a`, equal to the stated hash), copied
the distribution and the source (`copy-source.sh`), built the I2 jar (U12's `release-on-finish` patch, the same diff, 33 s
offline build), then ran **21 runs** in sequential batches (`harness/spec-r0.txt`, `spec-t2g.txt`, `spec-main.txt`,
`spec-tail1.txt`, `spec-tail2.txt`; 21:56–01:45 MST; 3 h 56 min of node time from lock to release, within the 6.0 h cap).
**Design amendments after the freeze:** none; [`amendments.md`](amendments.md) holds the implementation notes N1–N12.

**Harness** (`harness/`; copy on the node under `/mydata/jingsong-oom/B33/harness/`): U12's, reused as §2.5 says, with the
allowed changes (N1–N3): `run.sh` (one run: fresh configuration and state, RM in the foreground under an exit-status
wrapper, NM with `--daemon`, records, occupier (`OCC=0`: none), `jstat -gc` at 1 s, `sampler.py` (1 s `VmRSS`/`VmHWM`, 2 s
RM JMX incl. `AppsKilled`/`AppsCompleted`, OOM flag from the RM log), victim probe, driver with the endpoint/cap watch, holds,
the completed-application count at the end of the hold (`GET /ws/v1/cluster/apps?states=KILLED,FINISHED,FAILED`),
`HOLDHISTO`/`ENDHISTO`/`LIVEDUMP`/`REPORTS`/`SITE_EXTRA` switches, restart check, endpoint extraction incl. the eviction-line
count, dump analysis; `MODE=r0done` for R0-done), `batch.sh` + `chain.sh` + the spec files (sequential; PID file
`/mydata/s4/DRIVER-jingsong-B33.pid`), `SubmitCtx.java` (driver, §2.5; `--kill`, `--unmanaged-finish` for A-FIN),
`OccupierAM.java`, `RmProbe.java`, `build-jar.sh` + `i2/apply.py` (diff `i2/release-on-finish.diff`, U12's, unchanged),
`dump-analyze.sh` (JDK 8 `jhat`: histogram and an OQL walk of every `RMAppImpl` → `submissionContext.proto.amContainerSpec_`),
`summarize.py` (one JSON line per run, `logs/<run>/summary.json`; all in `logs/summary-all.jsonl`), `excerpt.sh`. Run data on
`pc72` under `/mydata/jingsong-oom/B33/runs/<run>/`; excerpts per run in `logs/<run>/`.

**Environment (recorded per run).** `pc72` (`hostname -f` = `pc72.cloudlab.umass.edu`; the JVM names it
`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04, kernel `5.15.0-203-generic`, 125.8 GiB RAM
(128,850 MiB), 40 cores, an 8 GiB swap partition (1.3 MB used; not used by the RM: its RSS high-water mark stayed ≤ 2.6 GiB at 2 and 8 GiB, ≤ 16.7 GiB at 16 GiB and ≤ 31.8 GiB at the default heap, of 125.8 GiB). Hadoop 3.4.2 from
`/mydata/jingsong-s4/hadoop-base`, copied to `/mydata/jingsong-oom/B33/hadoop` (unpatched) and `hadoop-i2` (the RM jar
replaced: sha256 `da5dab3b…` vs the shipped `cf9bfb75…`). OpenJDK `1.8.0_514` (`25.514-b01`), `+UseParallelGC`, no `-Xms`.
The RM ran in the login session's cgroup (`memory.max` = `max`, `memory.swap.max` = `max`: no container limit). RM command
line = the `yarn resourcemanager` one plus `-Xmx<heap>` from `YARN_RESOURCEMANAGER_HEAPSIZE` (none at the JVM default) and
the §2.3 GC-log flags (`cmdline.txt`); no heap-dump-on-OOM flag in any run. `conf-diff.txt`: `hadoop.tmp.dir`,
`yarn.resourcemanager.hostname`, `yarn.nodemanager.local-dirs` / `log-dirs` only (I3 adds
`yarn.resourcemanager.max-completed-applications` = 4); `capacity-scheduler.xml` as shipped. Resolved settings from the RM's
`/conf` (`getconf.txt`) = §2.3: `ipc.maximum.data.length` 134217728, `client.thread-count` 50, **`max-completed-applications`
1000** (I3: 4), `delegation-token.max-conf-size-bytes` 12800, `minimum-allocation-mb` 1024, `maximum-allocation-mb` 8192,
`resource.memory-mb` -1 (NM registered with 8192 MiB, 8 vcores), `am.max-attempts` 2, `recovery.enabled` false (so
`NullRMStateStore`, whatever `store.class` names), `yarn.acl.enable` false, `simple` auth, `federation.enabled` false,
system-metrics publisher and timeline service off, CapacityScheduler, `fs.defaultFS` `file:///`; queue `root.default`
`AMResourceLimitMB` = 1024 (JMX), `AppsRunning` = 1 (the occupier; in A-FIN only the current unmanaged application) and `AppsPending` = 0 in every run (no crafted
application ever waited). Resolved heap layout (`VM.flags`, `jstat` OC): 2 GiB → old capacity 1365.5 MiB; 4 GiB → 2731 MiB;
8 GiB → 5461.5 MiB; 16 GiB → 10923 MiB; JVM default `MaxHeapSize` = 32,210,157,568 B (30.0 GiB), old grows to 20479 MiB. **B**
(histogram before the driver, every run) = 31.72–31.86 MB (34.17 MB in A-FIN, which has no occupier).

### 3.1 R0-done calibration (8 GiB, diagnostic; recorded before any T run, `logs/r0done/calibration-r0done.txt`)

| Step | Live heap (class histogram) | Reading |
|---|---|---|
| occupier up, before the driver | 31,861,520 B | **B₀ = 31.9 MB** |
| + 2 × LR16 (16,777,209 B CLC, 699,050 entries each) submitted and killed, KILLED + 30 s | 395,085,328 B | **r_done_LR = 181.6 MB per completed application** (prediction 181.5 ± 2 %): `StringLocalResourceMapProto` 1,398,101 = 2 × 699,050 + 1; submit 0.71 / 0.74 s, kill 0.21 / 0.23 s |
| ordinary reads of the two killed apps (`yarn application -status` ×2: State KILLED; web page `/cluster/app/<id>` ×2; `GET /ws/v1/cluster/apps`) | 396,215,280 B | **+1.1 MB, nothing released** (`StringLocalResourceMapProto` unchanged; the small rise is the web UI's first page render; prediction "± 1 MB") |
| + 2 × ENV16 (16,777,207 B, 986,894 entries each) submitted and killed, KILLED + 30 s | 767,821,984 B | **r_done_ENV = 185.8 MB** (U12 186.3): `StringStringMapProto` 1,973,791 = 2 × 986,894 + 3; submit 2.3 / 4.1 s |
| 300 s hold | 768,037,648 B | +0.2 MB: no time-based release |

So r_done_LR / 181.5 MB = 1.00 (O3 not triggered); 4 KILLED applications listed, 0 eviction lines. Refined k̂_H =
⌊(0.80·H − B₀)/r_done_LR⌋ = **9 at 2 GiB, 18 / 37 / 75 at 4 / 8 / 16 GiB, 141 at the JVM default** — equal to the design's
k̂ at every heap, so the design's bands (7–11, 14–22, 30–45, 60–91, 113–170) and kmax (22, 44, 90, 182, 340) were used
unchanged (N7).

### 3.2 Runs and readings

"k_done" = crafted applications that reached KILLED (A-FIN: FINISHED) before the first OOM; every crafted LR16 submission
carried the same 16,777,209-byte CLC. In every crafted run `AppsPending` stayed 0 (each application was killed within
0.20–0.24 s of being accepted) and no crafted AM container was allocated or launched (the NM started only the occupier's AM
container; in T-done-def-1 also the occupier's second attempt when the RM went down; none in A-FIN) — O5 never triggered.
Probe = victim calls OK/total from the first crafted submission to the end of the hold (two calls per second; baseline
62–64/62–64 OK, p50 2–4 ms, p99 114–159 ms in every run); after a restart the probe's `getApplicationReport(occupier)` fails
with `ApplicationNotFoundException` (the restarted RM forgot it), which the after-counts include. No kernel or cgroup OOM kill
(`dmesg`) in any run. After every endpoint the harness stopped rm1 (if still up) and restarted the RM at the same heap: it came
up in **5.25–5.76 s with an empty application list** every time (recovery off). **No "max number of completed apps kept in
memory met" line in any run at the shipped cap** (only CS-done and I3, below, reach the cap).

| Run(s) | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| T-done-2G-1..3 | **T-done-2G** | 2 GiB | LR16 apps submitted and killed one at a time (kmax 22) | **O1 3/3 at k_done = 8 / 8 / 8** (band 7–11): `OutOfMemoryError: GC overhead limit exceeded` while parsing submission 9, caught in `IPC Server handler 42 / 7 / 44 on default port 8032` (`WARN ipc.Server: … submitApplication`; top frames `ByteString.copyFrom` / `GeneratedMessageV3$Builder.getParentForChildren` ← `StringLocalResourceMapProto$Builder.mergeFrom` ← `CodedInputStream$ArrayDecoder.readMessage`); the driver gets `RemoteException(java.lang.OutOfMemoryError)`; RM up after the 120 s hold, still listing the 8 KILLED apps; stopped by SIGTERM (143) | OOM 63 / 70 / 78 s after the first submission (submission 9 in full GCs); run-1 histograms after each **killed** app: 213.2, 394.6, 576.4, 758.2, 939.9, 1121.7, 1303.5, **1485.3 MB** (+181.7 MB per app, flat; = U12's T-done-2G-1 and its pending T-2G-1 to ± 0.2 MB); 56–57 full GCs, old 1365.5/1365.5 MiB at the end; `ReceivedBytes` 151.0 MB (9 × 16.8 MB); `AppsKilled` 8, 0 eviction lines; probe 331–343/376–388 OK, p99 4.1–6.3 s, max 19.1–27.8 s; occupier heartbeats p99 4.6–18.9 s, max 19.1–28.2 s |
| CA-done-1..3 | **CA-done** (V2, k_A = ⌊0.6 × 8⌋ = 4) | 2 GiB | 4 LR16 apps submitted and killed, 300 s hold | **none** 3/3 | live at the start / end of the hold **758.16 / 758.28, 758.21 / 758.49, 758.34 / 758.18 MB** (= B + 4 × 181.6 MB; start = end ± 0.04 %), old max 723 MiB of 1365.5, 6–7 full GCs; 4 KILLED listed, `ReceivedBytes` 67.2 MB; probe 616–624/616–624, p99 6–8 ms, max 3.2–10.2 s (each > 1 s call coincides with the harness's own full GCs: the hold-start/end histograms and run 1's live dump); occupier heartbeats p99 9–52 ms. **Run 1's live dump** (1,059,774,497 B, analysed, deleted): 20.1 M objects, 675.6 MB; the four **KILLED** `RMAppImpl`s each `lr=699050` through `submissionContext.proto.amContainerSpec_.localResources_`, cached `amContainer` wrapper **null** (`clearUnusedFields` ran), `applicationSchedulingEnvs` 0; the occupier's (running) wrapper cached; the local-resource classes (`LocalResourceProto` 173.4 MB, `URLProto` 159.4 MB, `[B` 120.3 MB, `StringLocalResourceMapProto` 103.5 MB, `LiteralByteString` 67.1 MB) = **92 % of the dump** |
| I2-1..3 | **I2** release at completion (V4; diagnostic build) | 2 GiB | 16 LR16 apps submitted and killed (2 × k_done) | **none** 3/3 | all 16 KILLED ×3; live at the end **31.70 / 31.69 / 31.70 MB (= B 31.74–31.79 MB)**: residue per completed app < 0.01 MB against 181.6 MB on the stock build (I2-1: 232 MB in the old generation before the end histogram's full GC, 31.7 MB after it); old max 1073–1206 MiB of transient parse garbage, 5–6 full GCs; `ReceivedBytes` 268.5 MB (16 × 16.8 MB, 1.8 × T-done-2G's); `getApplicationReport` of every killed app (`REPORTS=1`, N8): **16/16 State KILLED, name, user `mallory`, queue `root.default`** in each run; probe 318–322/318–322, p99 5–13 ms, max 7–404 ms. The stock build gives O1 at k_done = 8 with the same load (T-done-2G) |
| T-done-def-1..3 | **T-done-def** shipped heap | JVM default = **30.0 GiB** | as T-done-2G (kmax 340) | **2/3 OOM, both O2, at k_done = 137 / 137; run 3 O8 at k_done = 137** (band 113–170, k̂ 141): run 1 — first OOM `Java heap space` in the IPC **Reader** ("Bug in read selector!", `Server.java:2544`) 1,257 s after the first submission, caught `GC overhead limit exceeded` in `IPC Server handler 26 / 45 on default port 8032` the same second, then `ExitUtil: Exiting with status 1: Bug in read selector!` (logged at 1,843 s), **exit status 1** at 1,991 s; run 2 — Reader OOM (`Server.java:2544`) at 660 s, then an uncaught `GC overhead limit exceeded` in `IPC Server handler 45 on default port 8031` (the NM resource-tracker port) → `YarnUncaughtExceptionHandler` "Shutting down now", `Halt with status -1`, "Halting due to Out Of Memory Error...", **exit 255** at 1,287 s; run 3 — **no `OutOfMemoryError` within the 45-min cap**: back-to-back full GCs (≈ 100 % of wall time for the 2,240 s from the 137th completion to the cap, 298 full GCs, 2,738 s of full-GC time), no victim call answered after ≈ 10 min, RM ignored SIGTERM and was SIGKILLed (137) after the hold (N11) | each run: 137th application KILLED 377 / 403 / 460 s after the first submission (submissions 136–137 took 33–104 s in full GCs), then 4.3–37 min of full-GC thrash; old generation 20479 MiB full; RSS high-water 31.6–31.8 GiB; `ReceivedBytes` 2.30–2.32 GB (≈ 137 × 16.8 MB); `AppsKilled` 136–137, 0 eviction lines; stock-client resends after the 120 s RPC timeout (`SocketTimeoutException` in `driver.err`, U12 N11); probe 298–348/306–398 OK, p99 32–35 s, max 65–98 s (run 3: one call timed out after 1,331 s); occupier heartbeats p99 34–67 s, max 59–77 s; run 1: the occupier's AM attempt 1 was killed as the RM went down and a second attempt launched |
| I3-1 | **I3** the count sized for the bytes (supporting; constraint changed in an intervention arm) | 2 GiB | `max-completed-applications` = 4 (`getconf.txt`: 4 [yarn-site.xml]); 16 LR16 apps submitted and killed | **none** | **12 eviction lines** ("max number of completed apps kept in memory met: maxCompletedAppsInMemory = 4", + 12 of the state-store twin, which resolves to 4 as well); 4 KILLED listed at the end; old gen after the full GCs during the load 723–897 MiB (= 0.76–0.94 GB, B + 4–5 r_done); end histogram **758.5 MB = B + 4 × 181.7 MB**; 9 full GCs; `ReceivedBytes` 268.5 MB; probe 282/282, p99 1.0 s, max 1.1 s |
| T-done-4G-1, -8G-1 | upward | 4, 8 GiB | as T-done-2G (kmax 44 / 90) | **O1 at k_done = 18 / 36** (bands 14–22 / 30–45) | caught `GC overhead limit exceeded` in `IPC Server handler 0 / 47 on default port 8032` (parse of the next submission) 104 / 170 s after the first submission; RM up after the hold; 54 / 52 full GCs; `ReceivedBytes` 318.8 / 620.8 MB; probe 320/366 and 370/392 OK, p99 11.3 / 8.4 s, max 50.0 / 65.3 s; occupier heartbeats max 50.0 / 48.7 s |
| T-done-16G-1 | upward | 16 GiB | as T-done-2G (kmax 182) | **O2 at k_done = 72** (band 60–91): first OOM `Java heap space` in the IPC Reader allocating the next 16 MiB frame (`ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)` ← `Listener$Reader.doRunLoop(:1505)`), "Bug in read selector!" → `ExitUtil: Exiting with status 1`; **exit status 1** | OOM 300 s, exit 500 s after the first submission; 31 full GCs (420 s); `ReceivedBytes` 1.22 GB; probe 220/252, p99 22.6 s, max 42.3 s; occupier heartbeats max 131.7 s |
| CS-done-1 | **CS-done** tiny contexts past the cap (supporting) | 2 GiB | 1,200 `--payload small` (9-byte CLC) apps submitted and killed | **none** | all 1,200 KILLED; **200 eviction lines**; **1,000 KILLED listed** at the end; histograms after 200 / 400 / 600 / 800 / 1,000 / 1,200 apps: 33.10 / 34.33 / 35.79 / 37.26 / **38.72 / 38.74 MB**, end 38.70 MB: ≈ 7.0 KB per small completed app, **flat from the 1,000th on** (design: plateau B₀ + 12–25 MB; measured B + 7.0 MB); submit 4 ms p50; probe 794/794, p99 5 ms |
| A-FIN-1 | **A-FIN** normal finish, **no other user's application** (supporting) | 2 GiB | LR16 **unmanaged-AM** apps: submit, attempt LAUNCHED (7–159 ms), register, `finishApplicationMaster(SUCCEEDED)`, FINISHED, next (kmax 22); no occupier | **O1 at k_fin = 8** (band 7–11): caught `GC overhead limit exceeded` in `IPC Server handler 2 on default port 8032` parsing submission 9, 71 s after the first submission; RM up after the hold | `AppsCompleted` 8, `AppsKilled` 0; no NM container in the whole run; B 34.17 MB (no occupier); 60 full GCs; `ReceivedBytes` 151.0 MB; probe (cluster metrics only) 191/191, p99 11.5 s, max 28.3 s |
| A-ENV-done-1 | **A-ENV-done** env payload, completed (supporting) | 2 GiB | ENV16 apps (986,894 env entries, keys distinct per app) submitted and killed (kmax 22) | **O2 at k_done = 8** (band 6–11): first OOM `GC overhead limit exceeded` uncaught in `IPC Server handler 4 on default port 8031` (also 8030 handler 20, 8032 handler 5) → `YarnUncaughtExceptionHandler` → halt, **exit 255** 181 s after the first submission | submissions 6.6 s p50, max 19.3 s (the RM decodes the env into `applicationSchedulingEnvs`); 68 full GCs; `ReceivedBytes` 151.0 MB; probe 186/228, p99 29.4 s, max 50.8 s; occupier heartbeats max 49.3 s |
| I2-ENV-1 | **I2-ENV** release at completion, env payload (supporting; diagnostic build) | 2 GiB | 16 ENV16 apps submitted and killed (2 × A-ENV-done's k_done, N12) | **none** | all 16 KILLED; live at the end **32.17 MB (B 31.74 MB; +0.03 MB per app** against 185.8 MB on the stock build: the stale proto's `environment_` and the decoded map both released); old gen full transiently (1365.5 MiB, 6 full GCs: the env decode's parse garbage); 16/16 reports KILLED with name, user, queue; probe 590/590, p99 114 ms, max 1.7 s |

**U vs K.** The only byte bound on the path, `ipc.maximum.data.length`, counts each request's wire bytes (16.8 MB of 134 MB);
the counts count applications (`AppsKilled` / `AppsCompleted` 8–137, completed apps kept 4–137 ≤ 1,000 at the shipped cap,
`maximum-applications` 10,000 counts only live ones, `AppsPending` 0); nothing counts the retained bytes. U (class histograms,
the CA-done-1 dump): **181.6–181.7 MB of heap per completed application = 10.8 × its wire bytes**, the same as a pending one
(U12's r₀ = 181.5 MB), flat across 1–8 completed applications at 2 GiB and over CA-done's 300 s holds, and kept through
`submissionContext.proto` after the record API reports no AM spec. The same wire volume with the proto rebuilt at completion
(I2: 268.5 MB received) leaves the heap at B, and the count cap removes the residue only when sized for it (I3: 4 apps ≈ 0.76 GB).

### 3.3 Deviations from the design and notes

1. **No design amendment.** Implementation notes N1–N12 in [`amendments.md`](amendments.md), all written before the readings
   they affect (N11 is an observation).
2. **T-done-def-3 is O8, not O1/O2 (N11).** The third default-heap run completed the same 137 applications but then stayed in
   back-to-back full GCs for the rest of the 45-min cap without any thread logging an `OutOfMemoryError` (the parse of
   submission 138 never finished and never failed); the RM served no one from ≈ 10 min on and ignored SIGTERM. That is the
   design's service-loss row O8 at this budget for this run; runs 1–2 reached an OOM (O2) and exited. The verdict's V1 rests on
   T-done-2G 3/3; at the default heap the Result line states 2/3 OOM + 1/3 service loss.
3. **The Reader path (T-done-def-1/2, T-done-16G).** As in U12 (its §3.3 note 2): at large heaps the IPC Reader that
   allocates the next 16 MiB frame is the first thread to fail and `Listener.Reader` turns it into `ExitUtil.terminate(1,
   "Bug in read selector!")`; T-done-def-2 halted first through an uncaught OOM in the 8031 handler (exit 255). Both are O2.
4. **Exit takes minutes.** `ExitUtil` runs the shutdown hooks in full-GC thrash: T-done-16G 200 s, T-done-def-1 734 s from the
   first OOM to the process exit, T-done-def-2 627 s (halt).
5. **f (fraction of the heap reached).** Live heap at the OOM ≈ B + k_done·r_done: 1.48 GB of 2.15 GB (0.69) at 2 GiB, 3.30 GB
   of 4.29 GB (0.77) at 4 GiB, 6.57 GB (0.76) at 8 GiB, 13.11 GB (0.76) at 16 GiB, 24.9 GB of 32.2 GB (0.77) at the default;
   every k_done inside its band and within one application of U12's pending k₁ (8, 18, 36, 73, 136–137) (O7 not triggered).
6. **CS-done's plateau is lower than designed** (B + 7.0 MB against B₀ + 12–25 MB): a small *completed* application costs
   ≈ 7 KB here (U12's 12 KB was a pending one); the cap's behaviour (200 evictions, 1,000 kept, flat) is as predicted.
7. **Dumps.** One heap dump (CA-done-1's live dump) was analysed with `jhat` (5.7 min) and deleted: 1,059,774,497 B, sha256
   prefix `a3ec019dece35b32` (`logs/cadone-1/deleted-dumps.txt`). No heap-dump-on-OOM flag in any run.

**Left on the node (`pc72`, 2026-12-08 01:47 MST):** no process of ours (no Hadoop daemon, YARN container, driver, probe,
occupier, sampler, `jstat` or `jhat`); the node lock `/mydata/s4/NODE-LOCK` and the driver PID file
`/mydata/s4/DRIVER-jingsong-B33.pid` removed (lock released 01:47:47 MST); no heap dump. `/mydata/jingsong-oom/B33/` = **64 MB**:
`runs/` (21 run folders, trimmed to logs, GC logs, `jstat`/sampler/probe logs, histograms and records; NM local dirs, tmp,
staging and pid dirs deleted), `excerpts/` (= this folder's `logs/`), `harness/`, `batch.log`, the build log and the I2 diff.
The distribution copies (`hadoop/`, `hadoop-i2/`) and the source copy (`src/`) were deleted (re-creatable from
`/mydata/jingsong-s4/hadoop-base`, `copy-source.sh` and `harness/build-jar.sh`). `/mydata/jingsong-oom/{B13,U3,U4}` and the
other users' folders under `/mydata/s4/` were not touched.

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment` — V1 T-done-2G 3/3 (k_done = 8, 8, 8, caught OOM); T-done-def at
  the shipped 30.0 GiB default heap 2/3 OOM (k_done = 137, 137; Reader OOM → exit 1, uncaught handler OOM → halt 255) + 1/3
  service loss at k_done = 137 (≈ 100 % full GC for 37 min, no OOM line by the 45-min cap); T-done-4G/8G/16G 1/1 each (18,
  36, 72; 16 GiB exit 1); A-FIN 1/1 (k_fin = 8, FINISHED apps, no other user's application) and A-ENV-done 1/1 (k_done = 8,
  halt 255) supporting; V2 CA-done 3/3 without OOM (4 completed apps, live flat at B + 4 r_done over 300 s), CS-done 1/1 (the cap
  at work: 1,200 tiny apps, 200 evictions, flat at B + 7 MB); V3 class histograms and the CA-done-1 dump (181.6 MB per completed
  app, 10.8 × its wire bytes, held through the stale `submissionContext.proto` of KILLED apps whose record API reports no AM spec,
  92 % of the dump) against the counted side (`AppsKilled`/`AppsCompleted`, completed apps kept ≤ 137 of 1,000, 0 eviction
  lines, `ReceivedBytes`; no byte counter); V4 I2 3/3 without OOM at 2 × k_done (proto rebuilt at completion: residue < 0.01 MB
  per app, reports intact), I2-ENV 1/1 and I3 1/1 (cap = 4: 12 evictions, heap held at B + 4 r_done) supporting; V5 the first
  OOM with thread and stack (the caught 8032-handler parse, the IPC Reader at `Server.java:2544`, the uncaught 8031 handler),
  the GC logs, T-done-2G-1's histogram at k_done and the CA-done-1 dump; V6 every capacity setting at its default
  (`getconf.txt`, shipped `capacity-scheduler.xml`; only I3 changes the cap); V7 2 GiB (ideal) up to the JVM default heap —
  no boundary found: every budget tested reached the endpoint (one default-heap run as service loss).
- **Reason:** when a YARN application ends, the ResourceManager's `RMAppImpl.FinalTransition` runs YARN-65's
  `clearUnusedFields`, which calls `setAMContainerSpec(null)` on the submission context; for a context that arrived over RPC
  that only clears the protobuf builder, and the parsed `ApplicationSubmissionContextPBImpl.proto` still references the whole AM
  `ContainerLaunchContext` (and the decoded AM environment stays in `applicationSchedulingEnvs`). The completed application is
  kept until 1,000 newer ones complete, a count with no byte bound. Under the default `simple` authentication with ACLs off, a
  job submitter submits applications whose AM context carries 16 MiB of minimal local-resource entries (well under the 128 MiB
  RPC frame limit, the only byte bound) and kills each one at once — no waiting, no AM share and no other user needed; each
  killed (or normally finished) application keeps 181.6 MB of RM heap, 10.8 × its wire bytes. Eight completed applications
  fill a 2 GiB RM (the IPC handler parsing the next submission fails with `OutOfMemoryError`, caught, the RM stays up with its
  heap pinned and other users' calls stall for up to 28 s), 18 / 36 / 72 fill 4 / 8 / 16 GiB, and 137 the shipped 30 GiB default,
  where the RM thrashes for 4–37 min (other users' calls up to 98 s, then none) and then terminates itself (IPC Reader OOM → exit 1;
  an uncaught handler OOM → halt 255) or stays wedged in full GC; with recovery off the restarted RM has forgotten every
  application, including other users'. Fewer completed applications (CA-done) hold flat below the endpoint, rebuilding the proto at
  completion (I2) removes the residue, and only a cap sized for the bytes (I3, 4 apps) bounds it. Interpretation: unprotected
  accumulation (count-only retention of an incomplete release); a suspected implementation defect — YARN-65's fix, in 3.4.2,
  covers only builder-made contexts (stage 3-a pointer: YARN-65, YARN-6524; expected label `known-fixed (incomplete)`).
- **For retry:** not applicable.
- **Owner notes:** (a) owner calls 1 and 2 of §2.9 are still open: this was run as a separate case with prefix U as designed
  (recommended: separate — different defect, fix and JIRA history, weaker precondition, and now its own V1 at the default heap,
  V2 and V4 ×3); folding it into U12 or relabelling it `B33` changes no reading; (b) T-done-def-3 reached service loss, not an
  OOM line, within the 45-min cap (N11): the Result line says 2/3 OOM + 1/3 service loss at the default heap; (c) no new holder:
  the CA-done-1 dump is 92 % the claimed local-resource residue, and A-ENV-done/I2-ENV confirm the env part; the shape is
  covered by clue pattern CP-14 (retention past the end of life), already cited by the candidate row; (d) at the RM's exit in
  T-done-def-1 another user's running application (the occupier) lost its AM attempt before the restart forgot it; (e) at the
  default heap the RM may not exit at all (T-done-def-3 ignored SIGTERM, U12's T-def-3 wedged 39 min): an operator sees an RM
  that answers nothing rather than a crash.
