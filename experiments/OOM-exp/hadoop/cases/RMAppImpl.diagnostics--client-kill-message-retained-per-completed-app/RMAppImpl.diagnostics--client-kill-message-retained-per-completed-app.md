# U11 — RMAppImpl.diagnostics: every killed application keeps its client-chosen kill message twice in the ResourceManager heap until 1,000 newer applications complete; a job submitter's kills with 16 Mi-character messages fill any RM heap (≈ 20 kills at 2 GiB, ≈ 320 at the JVM default)  <!-- file: hadoop/cases/RMAppImpl.diagnostics--client-kill-message-retained-per-completed-app/RMAppImpl.diagnostics--client-kill-message-retained-per-completed-app.md -->

| Field | Value |
|---|---|
| Case ID | `U11` = `hadoop:U11` (U = unprotected-accumulation case: memory no control bounds; README "ID prefixes") |
| From | `hadoop:OC-238` of the phase 1 OOM candidate list (triage 2026-12-06 rank 1; owner 2026-12-06: wave-1 rank 11); its duplicate `hadoop:OC-236` (already closed as a duplicate of OC-238) is covered by arm A-UNREG; `hadoop:OC-237` (triage rank 7, the per-request app-list copies) is covered by arm A-LIST on the same harness (§1.2) |
| Phase-1 case file | [`yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous.md) (Jingsong, order 58); stage 4: [`results/…--autonomous.md`](../../../../capacity-enforcement-exp/hadoop/stage4-runtime-verification/jingsong/results/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous.md) (true positive, `caps only on some paths (bypass)`, 2026-12-05) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read at `systems/hadoop/source/` of this repository, unmodified, root `pom.xml` version 3.4.2); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on the node; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (source reading and read-only JIRA queries only; no node touched, nothing run) |
| Stage 2 (verify) | fresh OOM-agent session working as Jingsong, 2026-12-07, on `pc91` (34 runs incl. 1 aborted and rerun, 13:41–17:19 MST; §3) |
| Verdict | **true positive** — `verified-OOM · deployment` (§4) |
| Client type | malicious — killApplication with a 16 Mi-character diagnostic message per kill, repeated over many own apps; pathological value sized to the frame limit (owner rule 2026-12-08) |

**Domain:** ResourceManager Java heap (one budget; no direct memory, no container). **Regime:** default (shipped
`*-default.xml`, `capacity-scheduler.xml` as shipped, `simple` auth, recovery off; bring-up settings only). **Main
budgets:** 2 GiB (standing-rule ideal) for V1–V5 and the controls, then 4/8/16 GiB and the JVM-default heap (≈ 30.0 GiB on a
125 GiB node). **Isolated variable:** the number k of applications killed with a message of M characters, at fixed M.

## Summary

- **Conclusion (stage 2): true positive, `verified-OOM · deployment`.** On `pc91` (Hadoop 3.4.2, JDK 8, every capacity setting at its default) a job submitter's kills with 16 Mi-character messages made the RM throw `OutOfMemoryError` on its `AsyncDispatcher` thread and exit (`exit=255`) after **k₁ = 28 kills at 2 GiB (3/3)** and **371 / 446 / 371 at the shipped 30.0 GiB default heap (3/3)** (53 / 107 / 196 at 4 / 8 / 16 GiB), far below the 1,000-application cap; each kept kill holds two `char[M + 113]` (+67.1 MB), as the dumps show. Controls without OOM 3/3 each: 19 kills (CA), no message (CB), 64 Ki-character messages at 1,200 kills (CC: plateau 1,000 apps, 280 MiB). The intervention (I1, kill message cut to 64 Ki characters in the RM) gave no OOM 3/3 with the same 62 kills. Arms: A-UNREG 3/3 OOM (1 exit, 2 caught with the heap pinned); A-MANAGED and A-REST (unauthenticated `dr.who`) exit; **A-LIST (OC-237)** c = 16 `getApplications` on 1,000 kept apps → RM exit 3/3, c = 2 0/9, I2-L (cap 100) 1/1 no OOM. Amendments: none to the design (notes N1–N8).
- **Hypothesis under test (stage 1).** `killApplication` (`ApplicationClientProtocol.forceKillApplication`, and the REST
  `PUT /ws/v1/cluster/apps/{id}/state`) takes an optional client diagnostics string (YARN-3692, 2.8.0). The RM checks no
  length (`ClientRMService.java:828-832`): it builds `"Application <id> was killed by user <u> at <ip> with diagnostic
  message: " + M characters` and sends it as the event's message. That one `String` is kept by the finished attempt
  (`RMAppAttemptImpl.eventCausingFinalSaving`, `:199`, `:1355`) and by the application (`RMAppImpl.eventCausingFinalSaving`,
  `:189`, `:1303`, through the forwarded `ATTEMPT_KILLED` event), neither ever reset; and `AppKilledTransition` copies it into the
  unbounded `RMAppImpl.diagnostics` `StringBuilder` (`:143`, `:1445`). So every killed application holds **two full char
  arrays of the message, R ≈ 4·M bytes** (JDK 8 UTF-16), for as long as the RM keeps the application. The only bound on
  how many are kept is a **count**: `yarn.resourcemanager.max-completed-applications` = 1,000 (`RMAppManager.java:344-370`);
  `yarn.app.attempt.diagnostics.limit.kc` (64 KC) caps the attempt's diagnostics *length* and the stored attempt record, and
  the kill path never passes through it; `ipc.maximum.data.length` (128 MiB) bounds one message per call. With M = 16 Mi
  characters (a 16.8 MB request) R ≈ 64 MiB, so 1,000 kept applications would be ≈ 63 GiB: the count cap cannot hold any
  realistic heap.
- **Predicted endpoint:** a job submitter submits applications to the default queue and kills each one with a 16 Mi-character
  message, one at a time. The RM heap grows by R ≈ 64 MiB per kill and nothing is ever freed, until a
  `java.lang.OutOfMemoryError` (Java heap space or GC overhead limit exceeded) at **k₁ ≈ 21 kills at 2 GiB (band 16–31)**,
  ≈ 42 (4 GiB), ≈ 85 (8 GiB), ≈ 170 (16 GiB) and **≈ 320 at the JVM-default heap (band 315–479)**, every k₁ far below the
  1,000-application cap. The first OOM is either on the `RM Event dispatcher` / scheduler dispatcher thread (`AsyncDispatcher`
  / `EventDispatcher` → `System.exit(-1)`) or by the default handler (`YarnUncaughtExceptionHandler` → halt): **the RM exits**;
  or caught in an IPC handler (the attacker's kill call fails with a remote `OutOfMemoryError`), with the RM up and its heap
  pinned. Both are OOM endpoints (owner ruling 2026-12-06). Recovery is off, so a restart clears the heap and every user's
  application history.
- **Controls and intervention:** CA (same message, 0.7 k₁ kills: flat for 10 min), CB (the same kills with no message: +22 KB
  per app), CC (1,200 kills with 64 Ki-character messages, the size the attempt cap allows: the 1,000-application cap evicts
  and the heap plateaus at ≈ 0.27 GiB); I1 (the kill message cut to the attempt limit, 65,536 characters, in a diagnostic
  build) and I2 (`max-completed-applications` = 10) remove the OOM. Arms A-UNREG (the AM-unregister path, OC-236: the attempt's
  `BoundedAppender` keeps capacity M and the unregister event keeps the message), A-LIST (OC-237: concurrent `getApplications`
  copies every kept application's diagnostics), A-MANAGED, A-REST, A-max (M = 127 Mi characters, ≈ 40 kills at the default
  heap) and optional A-REC (recovery on, non-default).
- **Root cause claimed:** unprotected accumulation (retention). A client-chosen string is retained per application with no
  byte bound; the only retention control counts applications, and the per-application cap that exists
  (`limit.kc`) was written for the state store (YARN-6125/6967) and covers neither the application-level diagnostics nor
  the retained events. Interpretation: suspected implementation defect (a reviewer asked for a hard limit on the kill
  reason in 2013, YARN-1551; the feature shipped in YARN-3692 without one, §1.4).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-07)

> | OC-238 | 2026-12-05 | `yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous` | guided | ResourceManager per-app retained diagnostics: RMAppAttemptImpl BoundedAppender backing StringBuilder array, RMAppAttemptImpl.eventCausingFinalSaving (RMAppAttemptUnregistrationEvent / KILL event), RMAppImpl.eventCausingFinalSaving and the unbounded RMAppImpl.diagnostics [details](runs/p1-hadoop-2026-11-24.md#oc-238) | CP-1, CP-14, CP-10, CP-6, CP-11, CP-7, CP-13 | open |

> | OC-236 | 2026-12-05 | `yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous` | autonomous | RMAppAttemptImpl of each retained finished attempt: BoundedAppender diagnostics StringBuilder backing char[] (capacity >= M) and eventCausingFinalSaving (RMAppAttemptUnregistrationEvent holding the AM's full diagnostics string) [details](runs/p1-hadoop-2026-11-24.md#oc-236) | — | duplicate of OC-238 (triage 2026-12-06; owner 2026-12-06) |

> | OC-237 | 2026-12-05 | `yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous` | autonomous | Per-request app-list copies: ClientRMService.getApplications ApplicationReport list and RMWebServices.getApps AppInfo list, each holding getDiagnostics().toString() of every retained app [details](runs/p1-hadoop-2026-11-24.md#oc-237) | — | open |

Details (`runs/p1-hadoop-2026-11-24.md#oc-238`), in short: "BoundedAppender appends the whole message before cutting, and
StringBuilder.delete never shrinks the array (BoundedAppender.java:99-111). The finished attempt also keeps the raw unregister
event in eventCausingFinalSaving, never reset … Client kill diagnostics (ClientRMService.java:828-837) reach the same
never-reset events, and in NEW/SUBMITTED the unbounded RMAppImpl.diagnostics … M is bounded only by ipc.maximum.data.length =
128 MB. App count is bounded only by max-completed-applications = 1000 plus running apps. Rough size: … ~10 apps with ~100 MB
messages fill a 4 GB RM heap. Any app submitter can do this (an unmanaged AM needs no container). An RM restart clears it."

Triage (`runs/triage-2026-12-06.md`, rank 1): "default-reachable: yes (checked: no length check on kill diagnostics,
`ClientRMService.java:827-836`; unbounded `RMAppImpl.diagnostics`, `:143`, `:1445`; event kept, `:1303`)"; single node (RM + 1
NM); lowest 3-b level "job submitter"; "a 127 MiB ASCII message is about 254 MB as a JDK 8 String. It is kept at least twice
(builder and event), and three times from ACCEPTED (the attempt's builder too), so about 0.5–0.75 GB per killed app … About
3–4 kills fill a 2 GiB RM heap … Arms are kills vs heap, then the unregister path with an unmanaged AM." Rank 7 (OC-237):
"Best run as an arm of rank 1."

**Checked against the source (§2.1), corrections to the rows:**
- **Two copies in every state, not three.** The kill path never appends to the attempt's `BoundedAppender`: the attempt's
  `KILL` transitions (`RMAppAttemptImpl.java:224`, `:247`, `:266`, `:288`, `:317`, `:334`, `:364`, `:398`) run
  `BaseFinalTransition` / `FinalTransition` / `KillAllocatedAMTransition`, none of which touches `diagnostics`
  (`:1470-1530`, `:1650-1666`, `:1758-1786`), and `rememberTargetTransitionsAndStoreState` stores nothing for `KILL`
  (`:1403-1404`). The two `eventCausingFinalSaving` fields hold events that share **one** `String` (the attempt `KILL` event
  carries the application's `KILL` message, `RMAppImpl.java:1451-1463`; `ATTEMPT_KILLED` forwards `event.getDiagnosticMsg()`,
  `RMAppAttemptImpl.java:1497-1506`). The second copy is `RMAppImpl.diagnostics`. So R = 2 × (2L + 16) B + the application's
  own objects, L = M + ≈ 112 (the RM's prefix). The 2-copies figure matches stage 4's unregister measurement (arm A:
  2 × `char[1,048,576]` per app, §1.3).
- **The kill and the unregister messages are not cut by `limit.kc` in the heap:** the kill message never reaches the attempt
  appender, and the unregister message is appended whole before the cut and the array is never shrunk (stage 4).
- **The stock client resends the message.** `YarnClientImpl.killApplication` repeats `forceKillApplication` every
  200 ms until the response says the kill is complete (`YarnClientImpl.java:543-583`), which for a managed AM is only once
  the final state is stored (`ClientRMService.java:814-816`, `:839-840`; `RMAppImpl.java:1665-1670`); each resend makes a new
  event with a new copy that the `KILLING`/`FINAL_SAVING` states ignore (`RMAppImpl.java:321`, `:363`): transient only. For
  an unmanaged AM the first response is "complete" (`:839-840`), so one message per application. The main arm uses
  unmanaged-AM applications for this reason (one request per kill, no AM container); A-MANAGED shows managed ones.
- **The REST path has no 128 MiB frame.** `PUT /ws/v1/cluster/apps/{id}/state` with `{"state":"KILLED","diagnostics":…}`
  calls the same `forceKillApplication` in-process (`RMWebServices.java:1251-1282`, `:1542-1563`); under `simple` auth the
  static web user `dr.who` may do it (`:355-358` forbids the static user only when security is on; ACLs off). Arm A-REST.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-238` (primary) | `RMAppImpl.diagnostics` + the shared message `String` in both `eventCausingFinalSaving` fields; client `killApplication` with diagnostics, any pre-final state | yes: T arms (unmanaged AMs, RPC), A-MANAGED (managed AMs), A-REST (REST, `dr.who`), A-max (largest message) |
| `OC-238` attempt holders = `OC-236` | `RMAppAttemptImpl.diagnostics` (`BoundedAppender`, capacity M after the cut) + `RMAppAttemptUnregistrationEvent` in `eventCausingFinalSaving`; AM `finishApplicationMaster` with diagnostics | yes: arm **A-UNREG** (3 runs at 2 GiB) — a bypass of `limit.kc` in the heap (stage 4: U ≫ C, K ≤ C) |
| `OC-237` | per-request copies of every kept application's diagnostics in `getApplications` (`RMAppImpl.java:752`) and `/ws/v1/cluster/apps` (`AppInfo.java:181`) | yes: arm **A-LIST** (3 runs, on CC's end state: 1,000 kept applications at the attempt-cap size), A-LIST-REST (1 run), I2-L (intervention). Its standalone shape is used: diagnostics of the size the 64 KC attempt cap allows, no oversized message |
| `OC-239` | duplicate of OC-237 (closed) | as OC-237 |

The filing session marks `OC-238` and `OC-237` `picked: U11` (OC-236 and OC-239 are already closed as duplicates).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous` (constraint `limit.kc` = 64 → 65,536
  characters, check `BoundedAppender.java:107`; read per attempt at `RMAppAttemptImpl.java:545-582`). Its estimate: the key
  bounds the attempt record written to the state store, "the RM heap held by the live `StringBuilder` is not bounded".
- **Stage 4** (Jingsong, 2026-12-05, `pc82`, RM `-Xmx2g`, **Serial** GC, `FileSystemRMStateStore`, unmanaged AMs that register
  and unregister with an M-character message): outcome **true positive**, `caps only on some paths (bypass)` at both tiers. The
  stored attempt record is exactly `L·1024` + header (1,099 B at L = 1 and 65,613 B at the default for an 8 MB message);
  the RM heap follows M: 40 finished attempts with 1 M-character messages hold **168.6 MB at L = 1 (4,214,045 B per app = two
  `char[1,048,576]` + 19.7 KB)**, 336 MB when the cap does not bind (four copies), 1.0 MB for 1 K-character messages (25,405 B
  per app). Stage 4 did not test the kill path, the heap at any other size, or an OOM. These numbers are the priors for R and
  r₀ (§2.4).

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-07 (20:20–20:33 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON in `jira/` here
(`q1.json`–`q15.json`, issue files `<KEY>.json`); query script `scripts/jq.sh`. q7 and q12 were re-run after JQL
reserved-word errors (`size`, `limit` quoted); the files hold the final runs.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "killApplication" AND text ~ "diagnostics"` | 7 | **YARN-1551**, **YARN-3692**; MAPREDUCE-5648 (MR side), YARN-1446/513/1445, MAPREDUCE-5502 off point |
| q2 | `text ~ "forceKillApplication" AND (OutOfMemoryError/OOM/heap/memory)` | 0 | — |
| q3 | `project = YARN AND text ~ diagnostics AND summary ~ (OOM/OutOfMemory/"out of memory"/heap/memory) AND text ~ (ResourceManager/RM)` | 4 | none (YARN-8609 NM container statuses; YARN-4449, YARN-7580, YARN-1985) |
| q4 | `text ~ "eventCausingFinalSaving"` | 1 | none (YARN-891 introduced the field) |
| q5 | `text ~ "BoundedAppender"` | 4 | **YARN-6125**, **YARN-6967** (attempt cap); YARN-7115 move, HADOOP-17110 off point |
| q6 | `text ~ "yarn.app.attempt.diagnostics.limit.kc"` | 2 | none (YARN-9521, YARN-7748) |
| q7 | `project = YARN AND summary ~ diagnostics AND summary ~ (large/huge/"long"/"size"/"limit"/truncate/unbounded/memory)` | 5 | YARN-6125, YARN-6967, YARN-9974 (dup), **YARN-416**, YARN-11699 off point |
| q8 | `project = YARN AND summary ~ "kill" AND summary ~ (message/reason/diagnostic/diagnostics)` | 6 | YARN-3692, YARN-5053 (prefix with user and host), YARN-4111 (dup); rest off point |
| q9 | `project = YARN AND (summary ~ "completed applications" OR text ~ "max-completed-applications") AND text ~ (memory/OOM/heap)` | 42 | **YARN-65**, **YARN-4464**, YARN-7150; rest off point |
| q10 | `project = YARN AND summary ~ (ResourceManager/RM) AND summary ~ (OOM/OutOfMemory/"out of memory")` | 0 | — |
| q11 | `project = YARN AND text ~ "RMAppImpl" AND text ~ diagnostics AND text ~ (OOM/OutOfMemoryError/heap/memory)` | 21 | none on point (recovery and reporting issues) |
| q12 | `project = YARN AND text ~ "finishApplicationMaster" AND text ~ diagnostics AND text ~ (large/"size"/"limit"/OOM/memory)` | 2 | none (YARN-4142, YARN-5162) |
| q13 | `project = YARN AND text ~ "ApplicationSummary" AND text ~ diagnostics` | 4 | none |
| q14 | `project = YARN AND summary ~ ("denial of service"/DoS)` | 5 | **YARN-1545** umbrella, **YARN-1546**, **YARN-1547**; YARN-1548, YARN-8972 |
| q15 | `project = YARN AND text ~ "getApplications" AND text ~ (OOM/OutOfMemoryError/"heap")` | 3 | none (YARN-7266, YARN-1197, YARN-2594) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **YARN-1551** "Allow user-specified reason for killApplication" (2013-12-30) | **Open** | Vinod Kumar Vavilapalli on the first patch: "we should have a hard-limit on the string size … I'm tracking limits on several such fields at YARN-1545 so it'll be great to not add anymore unlimited buffers starting now"; later: the client "will keep sending the kill-signal and the corresponding reason multiple times till RM acknowledges". The patch (with a cap) was never committed. | **related**: the unbounded kill reason as a DoS risk in review, no memory report, never fixed |
| **YARN-3692** "Allow REST API to set a user generated message when killing an application" (2015-05-20) | Resolved, **Fixed** 2.8.0 / 3.0.0-alpha2 (commit `d0372dc6131`) | Added `KillApplicationRequest.diagnostics`, `YarnClient.killApplication(appId, diagnostics)` and the REST `diagnostics` field; no length check in the 51 comments | **related**: the feature that created the trigger, in 3.4.2 (the code at `ClientRMService.java:828-832` is its) |
| **YARN-6125** / **YARN-6967** "attempt's diagnostic message should have a maximum size" / "… thoroughly" (2017) | Fixed 2.9.0 / 3.0.0-alpha4 and 3.0.0-beta1 | `BoundedAppender` and `limit.kc` for `RMAppAttemptImpl.diagnostics` and the stored attempt record, motivated by ZooKeeper store size ("diagnostic message can grow unbounded … over 1MB"); YARN-8691 (dup of 6967): a 200 MB Spark unregister message | **related**: the cap this case shows does not cover the kill path or the heap capacity; no OOM, no app-level diagnostics |
| **YARN-1547** "Prevent DoS of ApplicationMasterProtocol by putting in limits" (2013) | **Patch Available** (open) | lists "Diagnostics, final trackingURL in FinishApplicationMasterRequest" as a DoS point | **related** for A-UNREG (the field named as unbounded; no holder or OOM) |
| **YARN-1546** / **YARN-1545** (2013) | Open | ApplicationClientProtocol DoS points (submit payload, token buffers) / umbrella "bounding buffers, lists etc." | related: the umbrella under which the kill reason limit was asked for |
| **YARN-65** "Reduce RM app memory footprint once app has completed" (2012) | Fixed 2.9.0 / 3.0.0-beta1 / 3.1.0 | `clearUnusedFields` (drops the AM spec of completed apps, `RMAppImpl.java:1897-1900`) | related: completed-app memory, a different holder |
| **YARN-4464** "Lower the default max applications stored in the RM and store" (2015) | Fixed 3.0.0-alpha2 | 10,000 → 1,000 (recovery time) | related: the count cap and its default |
| YARN-416 "Limiting the Diagnostic related data on Application Overview Page" (2013) | Open | UI prints diagnostics unbounded | related (display only) |
| YARN-7150 "Yarn crash [max number of completed apps kept in memory met]" (2017) | Open | `Large response size 4742320 for … getApplications` after the cap was met; answered "expected behaviour" | related to A-LIST (large list responses), no root cause |

Git history (no clone of `~/jira-s3/hadoop-history.git` on this session's machine; GitHub `apache/hadoop` commits API and raw
trunk files read instead, 2026-12-07): since 2025-06-01 `ClientRMService.java` has YARN-12056 (app-filter locking) and
YARN-12039 (container reports), `RMAppAttemptImpl.java` HADOOP-19670 and its revert, `RMAppImpl.java` and `RMAppManager.java`
none. Trunk still has `trimToNull(request.getDiagnostics())` appended unbounded (`ClientRMService.java:832-836`),
`private final StringBuilder diagnostics` (`RMAppImpl.java:143`), `eventCausingFinalSaving = event` (`:1303`) and the append in
`AppKilledTransition` (`:1445`). No upstream fix after 3.4.2. (Stage 3-a should repeat the ancestry check in the history clone.)

Documented? `yarn-default.xml:852-856` describes `max-completed-applications` as "The maximum number of completed applications
RM keeps" (a count, no memory note); `:4317-4330` presents `limit.kc` as limiting "the diagnostics message of an application
attempt … to prevent YARN from overwhelming ZooKeeper". Nothing documents that a kill message is kept per application or that
its size is unbounded. Not `documented`.

**Stage-1 prior-art verdict:** `new` — no issue reports RM heap retention of kill (or unregister) diagnostics or an RM OOM from
them; the closest (YARN-1551 open review comment, YARN-3692, YARN-6125/6967, YARN-1547) are related. Picked as a normal
candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — retention**, with a count-only retention cap; technique notes: [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) for the k-at-fixed-size dial and the heap sweep, [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" for A-UNREG)

Paths below: RM = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/`
(3.4.2); line numbers are of that tree.

1. **Kill call (no length check).** `ClientRMService.forceKillApplication` (RM `ClientRMService.java:776-841`): looks up the
   application, checks `MODIFY_APP` access (`:803-813`; with `yarn.acl.enable` = false `ApplicationACLsManager.checkAccess`
   returns true for everyone, `hadoop-yarn-common/.../security/ApplicationACLsManager.java:104-107`), returns at once if the
   final state is already stored (`:814-816`), then builds `message = "Application " + id + " was killed by user " + user
   [+ " at " + ip] [+ " with diagnostic message: " + trimToNull(request.getDiagnostics())]` (`:818-832`) and dispatches
   `new RMAppKillByClientEvent(appId, message.toString(), …)` (`:834-836`). It returns `isKillCompleted = unmanagedAM`
   (`:839-840`). The only bound on the diagnostics is the RPC frame, `ipc.maximum.data.length` = 134217728 B
   (`hadoop-common/.../ipc/Server.java:2452-2455`, `:3323-3324`); the request body is parsed from a byte array with no
   protobuf size limit (`RpcWritable.java:120-135`). The REST `PUT …/state` calls the same method in-process
   (`webapp/RMWebServices.java:1251-1282`, `:1542-1563`), without the frame.
2. **Application in a pre-final state** (`RMAppImpl.java` state table `:200-397`). From NEW_SAVING / SUBMITTED, `KILL` →
   `FINAL_SAVING` with `FinalSavingTransition(AppKilledTransition)` (`:232-235`, `:252-255`): `rememberTargetTransitions` stores
   the kill event in `eventCausingFinalSaving` (`:1299-1304`). From ACCEPTED / RUNNING, `KILL` → `KILLING` with
   `KillAttemptTransition` (`:274-275`, `:305-306`), which forwards the same message to the attempt as an `RMAppAttemptEvent
   KILL` (`:1451-1463`). The attempt (any pre-final state, e.g. `LAUNCHED` for an unmanaged AM, `:363-367`) runs
   `FinalSavingTransition`: `eventCausingFinalSaving = event` (`rmapp/attempt/RMAppAttemptImpl.java:1351-1356`; stored record
   gets no diagnostics for `KILL`, `:1403-1404`), then after the (null) store save `BaseFinalTransition` sends
   `RMAppFailedAttemptEvent(ATTEMPT_KILLED, event.getDiagnosticMsg())` (`:1497-1506`) — the same `String`. The application in
   `KILLING` takes `ATTEMPT_KILLED` → `FINAL_SAVING` (`RMAppImpl.java:340-343`) and keeps that event in its own
   `eventCausingFinalSaving` (`:1303`); the stored application record gets the full message as `diags` (`:1320-1324`;
   `NullRMStateStore` drops it, recovery off).
3. **Second copy.** On `APP_UPDATE_SAVED`, `FinalStateSavedTransition` (`:1200-1219`) runs `AppKilledTransition` with the saved
   event: `app.diagnostics.append(event.getDiagnosticMsg())` (`:1438-1449`). `diagnostics` is a plain `StringBuilder`
   (`:143`); appending L characters to an empty builder sizes its array to exactly L (JDK 8 `AbstractStringBuilder`
   `newCapacity = max(2·16+2, L)`). `FinalTransition` (`:1503-1517`) then removes the app from the scheduler, sends
   `APP_COMPLETED` and `clearUnusedFields` (`:1897-1900`: the AM spec and log-aggregation context only).
4. **Retention.** `RMAppManager` on `APP_COMPLETED` (`RMAppManager.java:740-744`) adds the id to `completedApps`, logs the
   `ApplicationSummary` (which includes `diagnostics`, `:257`, formatted with escaping into a new builder, `:166-195`) and runs
   `checkAppNumCompletedLimit` (`:344-370`): only when more than `maxCompletedAppsInMemory` = 1,000 (`:133-135`;
   `yarn-default.xml:852-856`) completed apps exist is the oldest removed from `rmContext.getRMApps()`. Until then the
   `RMAppImpl` — and through it both char arrays and the attempt — stays reachable. Nothing else trims `diagnostics` or resets
   either `eventCausingFinalSaving`. Recovery is off by default (`yarn-default.xml:508-509`), so only a restart frees it
   (`ResourceManager.java:822-836`: `NullRMStateStore`).
5. **Per-application footprint.** L = M + P, P ≈ 112 (`"Application "` 12 + id 30 + `" was killed by user "` 20 + user + `" at "`
   4 + IP + `" with diagnostic message: "` 26). Retained: one `String` (`char[L]`, 2L + 16 B) shared by the two events, one
   `char[L]` in the builder, and the application's other objects r₀ (≈ 21 KB, stage 4 arm C less its two 1 K-character
   copies). **R(M) = 4L + 32 + r₀ ≈ 4M + 21.8 KB.**
6. **Fatal paths at the heap limit.** The RM's `RM Event dispatcher` is an `AsyncDispatcher` (`ResourceManager.java:487-488`)
   whose `dispatch` catches `Throwable` and, with `exitOnDispatchException` = true by default (`AsyncDispatcher.java:93`),
   starts a thread that calls `System.exit(-1)` (`:274-286`, `:398-405`); the scheduler's `EventDispatcher` does the same
   (`EventDispatcher.java:52`, `:85-98`); any other thread's uncaught `OutOfMemoryError` reaches
   `YarnUncaughtExceptionHandler` (`ResourceManager.java:1776-1777`) → `ExitUtil.halt(-1)`. IPC handlers catch `Throwable` per
   call and return it to the caller (`Server.java`, as in U2/U4); the RM then stays up.
7. **A-UNREG path (OC-236).** `DefaultAMSProcessor.finishApplicationMaster` (`:450-463`) sends
   `RMAppAttemptUnregistrationEvent(request.getDiagnostics())`; the attempt keeps it in `eventCausingFinalSaving` and
   `AMUnregisteredTransition` appends it whole to the `BoundedAppender` (`RMAppAttemptImpl.java:1868-1930`), whose cut
   (`hadoop-yarn-common/.../util/BoundedAppender.java:99-111`) leaves the array at capacity M. The application's own copy is
   the attempt's capped `getDiagnostics()` (≤ 65,611 characters). R_U ≈ 4M + ≈ 0.3 MB.
8. **A-LIST path (OC-237).** `ClientRMService.getApplications` (`:871-1010`) has no default limit (`request.getLimit()` =
   `Long.MAX_VALUE`) and builds one `ApplicationReport` per kept application, each with `getDiagnostics().toString()`
   (`RMAppImpl.java:752`, `:877-890`: a fresh copy of the builder); the response is serialized whole. REST
   `/ws/v1/cluster/apps` copies it into each `AppInfo` (`webapp/dao/AppInfo.java:181`). Up to 50 client handlers
   (`yarn.resourcemanager.client.thread-count`, `yarn-default.xml:85-86`) build at once.

Direction (protocol, *Classification by measurement*): no control's contract covers D1/D2 (§2.2). The retention control that
exists counts applications (K ≤ 1,000), and its byte ceiling is 1,000 × R(M), which the client sets; `limit.kc` bounds a
different field. By the protocol this is **unprotected accumulation** (no applicable control; the only bound is implicit:
count cap × frame size). A-UNREG is a **bypass** of `limit.kc` in the heap (U = capacity M ≫ C = 65,536 characters, K =
`length()` ≤ C + header; stage 4). A-LIST is a per-request amplification of the retained set (OC-237).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 `RMAppImpl.diagnostics`** | `StringBuilder.value` grown by `AppKilledTransition` (`RMAppImpl.java:1445`); owner `RMAppImpl`; released when the app leaves `rmContext.getRMApps()` | **none** (no length check, no trim) | one per application | none (D5 counts apps) | until 1,000 newer completions, or restart | RM heap |
| **D2 kill message `String`** | `message.toString()` in `ClientRMService.java:835`; held by `RMAppAttemptImpl.eventCausingFinalSaving` (`:199`) and `RMAppImpl.eventCausingFinalSaving` (`:189`), never reset | **none** | one per application (shared by both fields) | none | as D1 | RM heap |
| **D3 attempt `BoundedAppender`** (A-UNREG) | `RMAppAttemptImpl.diagnostics` (`:187`, `:550`) | `limit.kc` × 1024 = 65,536 characters on `length()`; capacity unbounded | one per attempt (≤ `am.max-attempts` = 2 per app) | none | as D1 | RM heap |
| **D4 unregister event** (A-UNREG) | `RMAppAttemptUnregistrationEvent` in `eventCausingFinalSaving` | none | one per attempt | none | as D1 | RM heap |
| **D5 completed-app cap** | `RMAppManager.completedApps` / `checkAppNumCompletedLimit` (`:344-370`) | **1,000 applications** (count), `max-completed-applications`; state-store twin `state-store.max-completed-applications` = same | per RM | the only retention control; byte ceiling = 1,000 × R(M) | — | — |
| **D6 request frame** | `Server.Connection` data buffer | `ipc.maximum.data.length` = 134217728 B per frame (hard) | per call | — | per call | bounds M ≤ ≈ 134.2 M characters per kill (RPC only; REST has no frame) |
| **D7 transients** | kill decode in the IPC handler (frame M B, `ByteString` M B, decoded `String` 2M B, message builder ≤ 2·2L B, final 2L B); `ApplicationSummary` on the dispatcher (≈ 3–5 copies of 2L B); `getApplications` / REST lists (per call ≈ Σ apps 3L B) | none | per call; 50 client handlers; 1 dispatcher | none | per call | RM heap (D7 sets the margin T, §2.4) |
| **D8 pending/active apps** | CapacityScheduler `maximum-applications` = 10,000 (`capacity-scheduler.xml:17`) | count | per queue | — | while not finished | not reached (one app in flight) |

Existing verdicts used as leads only (stage 4 measured D3+D4 at 2 GiB, Serial GC, 40 apps). Every row was re-read at the pinned
source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, one read-only copy per arm family under
  `/mydata/jingsong-oom/U11/dist/` (unmodified for every arm except I1, which uses a second copy with one patched jar, §2.8).
  Per run a fresh `conf/`, log, pid and tmp directory under `/mydata/jingsong-oom/U11/<run>/`. OS Ubuntu 22.04, kernel
  `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`, the RM's cgroup and `memory.max` (no limit expected).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). Shipped `hadoop-env.sh` / `yarn-env.sh` set
  no GC flag and no `OnOutOfMemoryError`/`ExitOnOutOfMemoryError`, so the JDK 8 server default **Parallel GC** applies
  (`NewRatio` = 2: young max H/3, old max ≈ 2H/3; `UseGCOverheadLimit` on). Record `jcmd <pid> VM.flags` (`MaxHeapSize`,
  `MaxNewSize`, `OldSize`). No `-Xms`. (Stage 4 used Serial GC; this case uses the shipped default.)
- **Capacity constraints (all at shipped defaults; V6), recorded with `yarn getconf -confKey` or from the defaults files:**
  `yarn.resourcemanager.max-completed-applications` = 1000; `yarn.resourcemanager.state-store.max-completed-applications` =
  1000; `yarn.app.attempt.diagnostics.limit.kc` = 64; `ipc.maximum.data.length` = 134217728; `ipc.maximum.response.length` =
  134217728 (client side); `yarn.resourcemanager.client.thread-count` = 50; `yarn.resourcemanager.scheduler.client.thread-count`
  = 50; `yarn.resourcemanager.am.max-attempts` = 2; `yarn.scheduler.capacity.maximum-applications` = 10000 and
  `maximum-am-resource-percent` = 0.1 (shipped `capacity-scheduler.xml`, copied unchanged); `yarn.resourcemanager.recovery.enabled`
  = false (A-REC only: true, labelled); `yarn.acl.enable` = false; `hadoop.security.authentication` = simple;
  `hadoop.http.authentication.simple.anonymous.allowed` = true; `yarn.timeline-service.enabled` = false and
  `yarn.system-metrics-publisher.enabled` = false (no publisher copies). None derives from the heap.
- **Bring-up settings (environment, not capacity):** `yarn.resourcemanager.hostname=<node FQDN>`, `yarn.nodemanager.local-dirs`,
  `yarn.nodemanager.log-dirs`, `hadoop.tmp.dir`, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder. **No
  HDFS** (`fs.defaultFS` = `file:///`; unmanaged AMs and the kill path need no DFS); no aux service. Full `*-site.xml` diffs
  kept per run.
- **Logging:** the RM runs with the daemon logger `HADOOP_ROOT_LOGGER=INFO,RFA` (what `yarn --daemon` sets) even when started
  in the foreground wrapper, so the `ApplicationSummary` lines (one per kill, each ≈ M characters) go to a rolling file capped
  at 21 × 256 MB (`log4j.properties:34-40`; the summary logger is `${hadoop.root.logger}`, `:183`, `:196`); record it. The log directory is deleted after each run once
  excerpts (`cut -c1-400`) are kept.
- **Instrumentation flags (no effect before the failure):** `YARN_RESOURCEMANAGER_OPTS="-Xloggc:<run>/gc-rm.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` in the 2 GiB and 4 GiB arms only.
- **Budget (V7): the RM Java heap**, set per arm with `YARN_RESOURCEMANAGER_HEAPSIZE` (→ `HADOOP_HEAPSIZE_MAX`, `bin/yarn:167-168`, → `-Xmx`,
  `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*: **2 GiB** (main, standing rule's ideal), **4, 8,
  16 GiB** (upward search) and the **JVM default** (no heap variable, as shipped: ¼ of RAM, 30.0 GiB on these nodes per C1;
  record it) — the shipped deployment and the largest budget. Direct memory: not involved. Container: none.
- **NodeManager** (bystander, registered as in the default deployment; unmanaged AMs use no container): `YARN_NODEMANAGER_HEAPSIZE=1g`;
  in A-MANAGED it runs the AM containers.
- **Clients:** driver JVM `-Xmx4g` (it builds strings up to 133 M characters for A-max), probe `-Xmx512m`; client-only retry
  settings `yarn.resourcemanager.connect.max-wait.ms=10000`, `…retry-interval.ms=1000` (not server constraints).

### 2.4 Ceiling arithmetic

- **C (contract):** none for D1/D2. The implicit ceiling is D5 × D6: 1,000 × R(M_max) ≈ 1,000 × 508 MiB ≈ 496 GiB, and
  1,000 × R(M_T) ≈ 62.5 GiB — above every heap this node can give (the shipped default is 30.0 GiB). The count cap
  bounds the heap only when R(M) ≤ (usable heap) / 1,000 — at 2 GiB, M ≲ 0.3 M characters; at the default heap, M ≲ 5 M.
- **Message sizes used:** M_T = 16,777,216 characters (16 Mi; a ≈ 16.8 MB request, 1/8 of the frame limit, so transients stay
  small next to the heap); M_C = 65,536 (the attempt cap's size); M = 0 (no message); M_max = 133,169,152 (127 Mi, the largest
  round size under the frame: 133,169,152 + ≈ 300 B header < 134,217,728).
- **Per-application R** (L = M + 112; char arrays 2L + 16 B; r₀ ≈ 21.3 KB, measured in R0/CB):

  | M | L | 2 × (2L + 16) | R ≈ | 1,000 apps (cap) |
  |---|---|---|---|---|
  | 0 (CB) | ≈ 112 | 480 B | ≈ 21.8 KB | ≈ 21 MiB |
  | 65,536 (CC) | 65,648 | 262,656 B | ≈ 0.284 MB (0.271 MiB) | **≈ 271 MiB** (cap holds) |
  | 16,777,216 (T) | 16,777,328 | 67,109,344 B | **≈ 67.13 MB (64.02 MiB)** | ≈ 62.5 GiB (cap cannot hold) |
  | 133,169,152 (A-max) | 133,169,264 | 532,677,088 B | ≈ 532.7 MB (508.0 MiB) | ≈ 496 GiB |

- **Baseline B:** fresh RM, one registered NM, no apps: 60–120 MiB after full GC (measured in R0). **Transient margin T** at
  the moment of failure (D7, one kill in flight + its summary): 6–10 × M bytes ≈ 100–160 MiB at M_T; ≈ 0.8–1.3 GiB at M_max.
- **k₁ = number of completed kills when the OOM occurs** (Parallel GC; lower edge: everything retained fits only the old
  generation, `⌊(OldMax − B_max − T_max)/R⌋`; upper edge: the whole heap holds retained data, `⌈(H − B_min)/R⌉`; point
  estimate `(OldMax − 90 MiB)/R + 1`):

  | H | OldMax ≈ | k₁ band (M_T) | point | k₁ band (M_max) |
  |---|---|---|---|---|
  | 2 GiB | 1,365 MiB | **16–31** | ≈ 21 | — (not run: one kill's transients ≈ 1 GiB) |
  | 4 GiB | 2,731 MiB | 38–63 | ≈ 42 | — |
  | 8 GiB | 5,461 MiB | 80–127 | ≈ 85 | — |
  | 16 GiB | 10,923 MiB | 166–255 | ≈ 170 | — |
  | JVM default ≈ 30.0 GiB | ≈ 20,480 MiB | **315–479** | ≈ 320 | **37–60** (point ≈ 41) |

  Every k₁ < 1,000, so D5 never removes an application before the OOM. The largest heap predicted to reach the endpoint: **any
  heap** (k₁ grows linearly with H and stays < 1,000 up to H ≈ 62 GiB at M_T and ≈ 490 GiB at M_max).
- **Controls against the same arithmetic:** CA = ⌊0.7 × min k₁(T-2G)⌋ kills (≈ 14 → ≈ 0.9 GiB + B, ≥ 30 % below OldMax);
  CB 62 kills × 21.8 KB ≈ 1.4 MB; CC 1,200 kills → plateau at 1,000 × 0.284 MB ≈ 271 MiB + B from k = 1,000 on; I1 62 kills ×
  0.284 MB ≈ 18 MB; I2 ≤ 11 × 64 MiB + B ≈ 0.8 GiB.
- **A-LIST (OC-237) per call on CC's state** (1,000 apps × L_C): each report's diagnostics copy 131,312 B + its share of the
  serialized response ≈ 65.7 KB + report objects ≈ 2–4 KB → **≈ 200 MB per call (band 150–300)**; free heap ≈ H − B −
  271 MiB ≈ 1.6–1.7 GiB at 2 GiB → about 6–10 concurrent calls exhaust it (OC-237 row: 7–10). Test c = 16, control c = 2
  (≈ 0.3–0.6 GB). Response ≈ 66 MB < the client's 128 MiB `ipc.maximum.response.length`. I2-L (`max-completed-applications`
  = 100): ≈ 20 MB per call, c = 16 ≈ 0.3 GB.
- **Ratio to the counted bytes:** per kill the RPC layer counts ≈ M + 300 B (`ReceivedBytes`), the RM keeps ≈ 4M B per kill
  and K (completed apps) counts 1.

### 2.5 Workload and environment

- **Node:** one x86 node with the built distribution (§2.3), 125 GiB RAM (the default heap must resolve to 30.0 GiB),
  ≥ 32 cores; take `/mydata/s4/NODE-LOCK` (HANDOFF rules); nothing else measured on it. Single node, pseudo-distributed: RM + 1
  NM (environment.md §4: daemons started one by one, never `start-yarn.sh`); driver and probe on the same node against the
  node's FQDN. Run data under `/mydata/jingsong-oom/U11/<run>/`, never `/proj`. Fresh configuration, state and log
  directories for every run (clean start).
- **RM start:** foreground under a wrapper so the exit status is recorded (as U3): `setsid bash -c 'HADOOP_ROOT_LOGGER=INFO,RFA
  yarn resourcemanager > <run>/rm.out 2>&1; echo "exit=$? $(date +%s%3N)" > <run>/rm.exit' &`; record the `ps` line. NM:
  `yarn --daemon start nodemanager`. Wait until `yarn node -list` shows 1 RUNNING node. (`yarn node -list` does not list apps.)
- **Driver** `harness/KillFlood.java` (compiled against `$(yarn classpath)`, `HADOOP_USER_NAME=mallory`, one long-lived
  `YarnClient`), per application i = 1, 2, …:
  1. `createApplication()`; `ApplicationSubmissionContext`: name `u11-<arm>-<i>`, queue `default`, `setUnmanagedAM(true)`
     (A-MANAGED: false, AM resource 1024 MiB / 1 vcore, AM command `sleep 600`), empty launch context; `submitApplication`
     (returns once the app is past SUBMITTED, `YarnClientImpl.java:340-356`).
  2. Build the message: `"U11." + i (6 digits) + "."` + letters `a`–`z` cycling + `"TAILEND"`, total M characters (ASCII, no
     whitespace, `,`, `=` or `\`, so neither `trimToNull` nor the summary escaping changes its length).
  3. `killApplication(appId, message)` (arms with M = 0: `killApplication(appId)`); A-REST instead `curl -X PUT
     -H 'Content-Type: application/json' --data-binary @body.json http://<fqdn>:8088/ws/v1/cluster/apps/<id>/state` with no
     `user.name` (the static user `dr.who`).
  4. Wait until the RM JMX `Hadoop:service=ResourceManager,name=QueueMetrics,q0=root,q1=default` `AppsKilled` = i (poll 100 ms,
     ≤ 30 s) — never `getApplicationReport` or `getApplications` on killed apps (each would copy the message, D7). Log epoch ms of
     submit, kill call return and KILLED, the call's outcome and `ReceivedBytes`.
  It stops at the first of: a call fails (log the exception class and message; a remote `OutOfMemoryError` is an endpoint
  reading), `AppsKilled` does not advance in 30 s, the RM is unreachable for 10 s, the arm's k_max (§2.7), or 30 min wall
  time. One request in flight at a time (no concurrency in T arms).
- **A-UNREG driver** `harness/UnregFlood.java`: per application, submit with `setUnmanagedAM(true)`, poll the owner's
  `getApplicationReport` until `getAMRMToken()` is set (attempt LAUNCHED; the app has no diagnostics yet), add the token to a
  UGI for `appattempt_…`, `AMRMClient.registerApplicationMaster("", 0, "")`, then `unregisterApplicationMaster(SUCCEEDED,
  message(M_T), null)` (it repeats until unregistered), wait for `AppsCompleted` = i. Equivalent to stage 4's `BigDiagAM` +
  `UnmanagedAMLauncher` (`stage4-runtime-verification/jingsong/harness/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous/`),
  in one process.
- **A-LIST driver** `harness/ListBurst.java`: `HADOOP_USER_NAME=reader`; c threads, each its own `YarnClient`, each one
  `getApplications()` (all states, no limit) at the same start time (barrier); logs per call latency, outcome, number of
  reports and response size. A-LIST-REST: c concurrent `curl -s -o /dev/null -w '%{http_code} %{size_download}'
  http://<fqdn>:8088/ws/v1/cluster/apps` (no user).
- **Victim probe** `harness/RmProbe.java` (`HADOOP_USER_NAME=victim`, own `YarnClient`): every 1 s `getClusterMetrics()` and
  an HTTP GET of `/ws/v1/cluster/info`; every 10 s submit one unmanaged app and kill it **without** a message; logs epoch ms,
  latency and outcome. It never lists applications (that would be A-LIST's holder). Starts 30 s before the driver, stops at the
  end of the hold.
- **Sampler** (§2.6) from RM start to the end of the run.
- **Sequence per run:** configure → start RM (wrapper) → start NM → 1 RUNNING node → (R0 and the first run per budget) baseline
  `jcmd GC.class_histogram` → sampler + probe → 30 s baseline → driver → endpoint or k_max → hold 120 s (CA: 600 s) with probe →
  record RM state (alive? `rm.exit`) → T runs: if alive, `jstack` + one victim kill; then stop and **restart the RM once at the
  same heap**, check it comes up in 60 s with no kept applications (recovery off) → stop everything, copy small logs, delete the
  run's RM logs and dumps after analysis.
- **R0 reachability and calibration (1 run, 2 GiB):** (a) 3 kills with M = 0 and 6 kills with M_T, `GC.class_histogram`
  before and after → `char[]` bytes per M_T kill (predicted 67,109,344 B ± 0.5 %) and r₀; (b) one `GC.heap_dump` after (a)
  (≈ 0.6 GB) → 12 `char[16,777,328]` (2 per killed app), referrers per §2.6; (c) one A-UNREG application → +≈ 67.4 MB and
  `getApplicationAttemptReport` diagnostics length 65,611 (the K side) for that one app; (d) `ReceivedBytes` per kill; B.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <rm pid> 1000` (EU, OU, YGC, FGC, FGCT) — OU after each full GC grows by ≈ R per kill; `gc-rm.log` (each GC, stopped time) | 1 s / each GC | yes |
| **U, holder** | `jcmd GC.class_histogram` (live; forces a full GC, so only between kills: R0 before/after, CA at the end of its hold, CB, CC at the plateau): `[C` bytes and instances, `RMAppImpl`/`RMAppAttemptImpl`/`RMAppFailedAttemptEvent` counts. Heap dump at OOM (2 and 4 GiB) and in R0: count `char[]` with length L_T (= 2 × kept kills ± 1 in flight); for a sample of 3, the referrer chain — `StringBuilder.value` ← `RMAppImpl.diagnostics`, `String.value` ← `RMAppFailedAttemptEvent.diagnosticMsg` ← `RMAppImpl.eventCausingFinalSaving` and ← `RMAppAttemptEvent.diagnosticMsg` ← `RMAppAttemptImpl.eventCausingFinalSaving` — with a small hprof parser (`harness/hprof-big.py`, as S1's `hprof-oome.py`) | at OOM / listed points | yes |
| **U, process** | `/proc/<pid>/status` VmRSS, VmHWM | 1 s | yes |
| **K** | completed apps kept: JMX `QueueMetrics` `AppsKilled`/`AppsCompleted` and the RM log lines "max number of completed apps kept in memory met" (expect none in T); per-call bytes: JMX `RpcActivityForPort8032` `ReceivedBytes` (8030 in A-UNREG); the attempt cap's counter: `getApplicationAttemptReport` diagnostics length (R0 (c) and the last A-UNREG app before the endpoint only) | 1 s / once | the counted side |
| **Endpoint** | RM `.log`: `FATAL … AsyncDispatcher: Error in dispatcher thread` + `Exiting, bbye..`, or `EventDispatcher` error, or `YarnUncaughtExceptionHandler … threw an Error` + "Halting due to Out Of Memory Error..." (`rm.out`), with the first `OutOfMemoryError` stack; `rm.exit`; IPC handler OOMs logged by the RM and the driver's `RemoteException(java.lang.OutOfMemoryError)`; `dmesg` (no kernel OOM-kill expected); JMX/jstat after a caught OOM | after the run | — |
| **Service** | probe log: success rate, latency p50/p99, first failure; GC log STW share per 60 s window (service-loss criterion) | 1 s | — |
| **Driver** | per kill: i, app id, M, submit/kill/KILLED epoch ms, outcome | per kill | — |

Clocks: one node; daemon logs UTC, shell logs local — sampler, driver and probe write epoch ms. Long log lines: every grep on the
RM log uses `grep -a … | cut -c1-400`.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at 2 GiB: every kill call returns `isKillCompleted = true` in < 1 s and
the app is KILLED; OU after full GCs rises by 64.0 MiB ± 3 % per kill and never falls; no "max number of completed apps" line;
the probe succeeds at ≥ 99 % with p99 < 2 s until the last few kills, when full GCs lengthen; at **k₁ ∈ [16, 31] (≈ 21)** the
first `java.lang.OutOfMemoryError` (`Java heap space` or `GC overhead limit exceeded`) appears, most likely while the next kill
is decoded or appended — in an `IPC Server handler … on 8032` (the driver's kill fails with a remote `OutOfMemoryError`) or on
the `RM Event dispatcher` (`AsyncDispatcher` FATAL → `Exiting, bbye..` → RM exit, `rm.exit` = 255). If it is caught first, the
heap stays ≥ 95 % full after full GC (nothing can be freed), the next allocation in another thread (dispatcher, scheduler,
NM-heartbeat handler, a probe call) fails within the 120 s hold, and the RM exits or stays up with the probe failing or
≥ 90 % STW. The 2 GiB dump shows `char[16,777,328]` × 2·(k₁ ± 1) holding ≥ 85 % of the used heap via the chains of §2.6. The
restarted RM comes up clean (recovery off) with an empty application list. The same at 4/8/16 GiB and the default heap with k₁
in the §2.4 bands.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM with k₁ in the band, the dump/histogram shows 2 `char[L]` per kept kill via D1/D2 (≥ 85 % of used heap), RM exits (dispatcher/scheduler `System.exit`, or halt) | **mechanism confirmed; endpoint OOM + process exit** → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | as O1 but the OOM is caught (IPC handler / Reader / Jetty) and the RM stays up through the hold with the heap pinned; report whether other users' calls are served (probe) | **OOM endpoint, process up** (owner ruling 2026-12-06: counts) → true positive if V1–V7 |
| O3 | no OOM by k_max, sustained ≥ 90 % STW over ≥ 60 s | service loss, not OOM: `verified-gap · service-loss` → retry |
| O4 | applications are removed before k₁ ("max number of completed apps" lines) or the heap step per kill ≪ R (the message is not retained) | mechanism refuted at defaults → false positive if the load was reached |
| O5 | kill rejected (frame too large, access, app state), driver OOM, or AppsKilled does not advance | invalid run: fix the harness and rerun |
| O6 | first OOM in a thread not named above | record the thread and the process outcome; O1/O2 by the process outcome |
| O7 | O1/O2 with k₁ outside its band | O1/O2 with the arithmetic corrected (record `VM.flags`, B, measured R) |

**Stopping budget.** Per run: the endpoint plus the hold, or k_max = ⌈1.5 × band upper edge⌉ kills (2 GiB: 47; 4: 95; 8: 191;
16: 383; default: 719 — all < 1,000; A-max default: 90), or 30 min wall time from the first kill (default-heap runs: 45 min,
since full GCs of a 20 GiB old generation take seconds each). Whole stage 2: **≤ 40 runs, ≈ 5.5 h of node time (cap 7 h)**:
harness compile + I1 build ≈ 30 min; R0 10 min; T-2G 3 × 6; T-4G/8G/16G 6 + 8 + 12; T-def 3 × 15; A-max 10; CA 3 × 14; CB
3 × 4; CC+A-LIST 3 × 12; A-LIST-REST 12; I1 3 × 5 + I1-CW 3; I2 5; I2-L 10 (more if run 3×); A-UNREG 3 × 6; A-MANAGED 8;
A-REST 6; optional A-REC 15. No escalation after an OOM beyond the listed budgets; the JVM-default heap is the last budget.
After every run: no Hadoop daemon or container left (`ps -eo pid,cmd | grep -E '[R]esourceManager|[N]odeManager'`), driver,
probe and sampler stopped, dumps analysed then deleted (keep size, sha256 prefix and findings), RM log directories deleted after
excerpts.

### 2.8 Controls and intervention

All at 2 GiB unless stated, same build and flags, fresh state, probe running, unmanaged-AM applications killed over RPC unless
stated.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | kills at M_T until the endpoint (k_max 47) | O1 or O2 at k₁ ∈ [16, 31] 3/3; dump per §2.7; RM restart clean |
| **T-4G, T-8G, T-16G** upward | 1 each | defaults | as T-2G (k_max 95 / 191 / 383) | O1/O2 at k₁ ∈ [38, 63] / [80, 127] / [166, 255] (dump at 4 GiB) |
| **T-def** shipped heap | 3 | defaults, no heap variable (≈ 30.0 GiB) | as T-2G (k_max 719) | O1/O2 at k₁ ∈ [315, 479] 3/3 — the largest budget; no dump |
| **A-max** fewest kills | 1 | defaults, JVM-default heap | kills at M_max (k_max 90) | O1/O2 at k₁ ∈ [37, 60] |
| **CA** low multiplicity (V2, nearest) | 3 | defaults, H = 2 GiB | ⌊0.7 × min k₁(T-2G)⌋ kills at M_T, then 600 s hold, then `GC.class_histogram` | no OOM; OU flat (± 2 %) through the hold; histogram `[C` ≥ 2·k × 33.5 MB; probe ≥ 99 %, p99 < 2 s; < 90 % STW in every 60 s window |
| **CB** same kills, no message (V2, attribution) | 3 | defaults, H = 2 GiB | 62 kills, `killApplication(appId)` (M = 0) | no OOM; heap step ≤ 30 KB per kill (≤ 2 MB total); probe ≥ 99 % |
| **CC** message of the attempt cap's size; the count cap at work (V2) | 3 (each also hosts A-LIST) | defaults, H = 2 GiB | 1,200 kills at M_C = 65,536 | no OOM; OU after full GC rises ≈ 0.27 MiB per kill to k = 1,000, then flat at ≈ 271 MiB + B; 200 "max number of completed apps kept in memory met" lines (k = 1,001–1,200) |
| **I1** intervention: cut the kill message (V4) | 3 | diagnostic build: in `ClientRMService.forceKillApplication` keep only the last `yarn.app.attempt.diagnostics.limit.kc` × 1024 = 65,536 characters of the client's diagnostics before building the message (the cut `BoundedAppender` already applies to attempt diagnostics). Diff saved as `harness/i1/kill-diag-cap.diff`; built with `mvn -o -q -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager package -DskipTests -Dmaven.javadoc.skip=true` on a `copy-source.sh` copy; the jar replaces `share/hadoop/yarn/hadoop-yarn-server-resourcemanager-3.4.2.jar` in a separate distribution copy (check `yarn classpath`). The unmodified build must still give O1/O2 (T-2G). | 62 kills at M_T (2 × the band's upper edge) | no OOM; heap step ≈ 0.28 MB per kill (≤ 20 MB total); 62/62 KILLED; probe ≥ 99 % |
| **I1-CW** throughput check | 1 | I1 build | 5 kills at M = 100 and 5 at M_T; then `getApplicationReport` of each | every kill completes; M = 100 messages kept whole; M_T messages kept as their last 65,536 characters (ending `TAILEND`) — the bound does not stop legitimate kills or messages |
| **I2** supporting intervention: bound the count to the bytes (constraint changed in an intervention arm) | 1 | `yarn.resourcemanager.max-completed-applications` = 10 | 62 kills at M_T | no OOM; OU oscillates ≤ 11 × 64 MiB + B; 52 "max number … met" lines; shows the count cap protects only when sized for R |
| **A-UNREG** second trigger (OC-236 holders) | 3 | defaults, H = 2 GiB | unmanaged AMs register and unregister with M_T until the endpoint (k_max 47) | O1/O2 at k₁ ∈ [16, 31]; dump: per app one `char[]` of length M_T in the `BoundedAppender`'s builder (capacity M_T, length ≤ 65,611 — U ≫ C, K ≤ C) and one in `RMAppAttemptUnregistrationEvent` |
| **A-LIST** per-request copies (OC-237) | 3 (on CC's end state, same runs) | defaults, H = 2 GiB | after CC's 1,200 kills and a 60 s hold: one burst c = 1 (measures the per-call heap step), three bursts c = 2 (control, 30 s apart), then one burst c = 16 | c = 1: heap step 150–300 MB; c = 2: 0/3 OOM, all calls return 1,000 reports; c = 16: OOM (caught in ≥ 1 IPC handler: remote `OutOfMemoryError` to some callers; RM up or exits if it spreads) 3/3 runs |
| **A-LIST-REST** | 1 | as A-LIST | after CC: c = 2 then c = 16 concurrent unauthenticated `GET /ws/v1/cluster/apps` | c = 2 no OOM; c = 16 OOM in Jetty threads (HTTP 500) or spreading as above |
| **I2-L** intervention for A-LIST | 1 (3 if time allows) | `yarn.resourcemanager.max-completed-applications` = 100 | as A-LIST | no OOM at c = 16; every call returns 100 reports |
| **A-MANAGED** managed AMs | 1 | defaults, H = 2 GiB, NM runs AM containers | managed apps (AM `sleep 600`), each killed right after submit with `killApplication(appId, M_T)` (the client resends until the final state is stored) | O1/O2 at k₁ ∈ [16, 31]; driver logs the number of resends per kill |
| **A-REST** unauthenticated kill path | 1 | defaults, H = 2 GiB | as T-2G but each kill by REST `PUT …/state` as `dr.who` | every PUT accepted (HTTP 200/202); O1/O2 at k₁ ∈ [14, 31] (JSON parsing adds transients) |
| **A-REC** (optional, last; non-default, labelled) | 1 | H = 2 GiB, `yarn.resourcemanager.recovery.enabled=true`, default `FileSystemRMStateStore` under the run folder (a deployment choice HA setups make) | ⌊0.6 × min k₁(T-2G)⌋ kills at M_T; record each app's state file size; restart the RM at 2 GiB | record whether the restarted RM recovers (its `RMAppImpl.recover` appends each stored message, `RMAppImpl.java:946-947`) or OOMs during recovery (a restart loop); no prediction is load-bearing |

**V-mapping:** V1 = T-2G 3/3 and T-def 3/3 (k₁ in band); V2 = CA (nearest), CB, CC (3 each); V3 = histograms (R0, CA, CB,
CC) and dumps (R0, T-2G, T-4G, A-UNREG) — two `char[L]` per kept kill held by D1/D2 — against K (completed apps < 1,000, no
eviction lines; attempt-cap length ≤ 65,611 in A-UNREG; `ReceivedBytes` ≈ M per kill); V4 = I1 3/3 with I1-CW for throughput,
I2 supporting; V5 = first OOM stack + `rm.exit` + `rm.out` + GC log + dump (2 GiB); V6 = every capacity setting default in T
and control arms (§2.3); V7 = 2 GiB (standing rule) up to the JVM-default heap. OC-237 (A-LIST): V1 3/3, V2 the c = 2 bursts in
the same runs, V4 I2-L (1–3 runs; status carries the run count).

### 2.9 Owner calls and open points

No call blocks stage 2: every step is an ordinary client action under the default deployment (applications on the default
queue, the public `killApplication(appId, diagnostics)` API and REST field, unmanaged AMs as a client choice), and the
message is a request field within the RPC limit (crafted client input is in scope, owner ruling 2026-12-06). Open points,
none blocking:

1. **OC-237 is folded in as arm A-LIST** and its row marked `picked: U11` with OC-238; if the owner wants OC-237 as its own
   case, A-LIST stays here as a supporting arm and the row goes back to `open`.
2. **A-REC needs RM recovery on** (non-default); it is optional and labelled, and nothing in the verdict depends on it.

Stage 3-b note (not part of the design): every T step is a **job submitter** action (submit to the default queue, kill one's
own application); with `yarn.acl.enable` = false any user name may also kill — and attach a message to — any other user's
pending or running application, and the REST kill works as the static web user `dr.who` (an unauthenticated client;
A-REST). The ResourceManager is the victim (every YARN user; with recovery off a restart also forgets every application).

`sha256 of §1–§2 at freeze: d62e72b2720425f53d3befbdce23e7106ee9d807b9fc8a6b989b8c59621c02db` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran in one fresh OOM-agent session working as Jingsong on 2026-12-07, on `pc91` only (node lock
`/mydata/s4/NODE-LOCK`, owner `jingsong-U11-oom-stage2`, held 13:41–17:19 MST; no other Hadoop daemon on the node). It
checked the freeze first (sha256 of §1–§2 by the stated `awk` command = `d62e72b2…c02db`, equal to the stated hash),
built the I1 jar, then ran **34 runs** in four sequential batches (`harness/spec-r0.txt`, `spec-t2g.txt`, `spec-main.txt`,
`spec-extra.txt`; 13:49–17:13 MST, ≈ 3.5 h of node time including the build: within the ≤ 40 runs / ≈ 5.5 h (cap 7 h) of
§2.7). One run (`alistrest-1`) was aborted by a harness bug and rerun as `alistrest-2` (N6). Every arm of §2.8 ran,
including the optional A-REC. **Amendments to §2 after the freeze: none that change a load, a budget, a configuration, a
control or the intervention**; harness notes and prediction corrections N1–N8 in [`amendments.md`](amendments.md).

**Harness** (`harness/`; copy on the node under `/mydata/jingsong-oom/U11/harness/`): `run.sh` (one run: fresh
configuration and state, RM in the foreground under an exit-status wrapper, NM with `--daemon`, records, `jstat -gc` at 1 s,
1 s sampler of `VmRSS`/`VmHWM` and RM JMX, victim probe, driver, holds, A-LIST bursts, RM restart, endpoint extraction, RM-log
excerpts, dump analysis), `batch.sh` + the four spec files (sequential; PID file `/mydata/s4/DRIVER-jingsong-U11.pid`,
removed at the end of each batch), `KillFlood.java` (§2.5 driver; N1, N3), `UnregFlood.java` (A-UNREG), `ListBurst.java`
(A-LIST), `RmProbe.java` (victim probe), `dump-analyze.sh` (JDK 8 `jhat`: histogram, every `char[]` ≥ 10⁶, the referrers of
those arrays, of the big `String`s and `StringBuilder`s, of the events and `BoundedAppender`s that hold them),
`summarize.py` (one JSON line per run; all readings in `logs/summary-all.jsonl`), `collect.sh` (excerpts),
`i1/kill-diag-cap.diff` + `i1/apply-i1.py` (I1 patch). Run data on `pc91` under `/mydata/jingsong-oom/U11/runs/<run>/`
(RM logs and dumps deleted after excerpts and analysis, see "Left on the node"); excerpts per run in `logs/<run>/`.

**Environment (recorded per run).** `pc91` (`hostname -f` = `pc91.cloudlab.umass.edu`; the JVM names it
`node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04, kernel `5.15.0-203-generic`, 125.8 GiB RAM, an
8 GiB swap partition (0 B used at every run start). Hadoop 3.4.2 from `/mydata/jingsong-s4/hadoop-base`, copied to
`/mydata/jingsong-oom/U11/dist/hadoop` (unpatched; RM jar sha256 `0a1eb709…`) and `dist/hadoop-i1` (I1 RM jar only, sha256
`4ae44f70…`; built in 23 s with the §2.8 `mvn -o -q -pl … package` on a `copy-source.sh` copy, `logs/i1-build.txt`). OpenJDK
`1.8.0_514` (`25.514-b01`), `+UseParallelGC`, no `-Xms`. The RM ran in the login session's cgroup (`memory.max` = `max`,
`memory.swap.max` = `max`: no container limit). RM command line = the `yarn` one plus `-Xmx<heap>` from
`YARN_RESOURCEMANAGER_HEAPSIZE` (none for the default heap) and the §2.3 GC-log flags (+ heap dump on OOM in the 2 and 4 GiB
arms), logging to `RFA` (`cmdline.txt` per run). `conf-diff.txt`: `hadoop.tmp.dir`, `yarn.resourcemanager.hostname`,
`yarn.nodemanager.local-dirs`/`log-dirs` only (plus `max-completed-applications` = 10 in I2, = 100 in I2-L and
`recovery.enabled` = true in A-REC). Resolved settings from the RM's own `/conf` (`getconf.txt` per run) = §2.3 exactly:
`max-completed-applications` 1000 and its state-store twin `${…}` = 1000, `limit.kc` 64, `ipc.maximum.data.length` and
`ipc.maximum.response.length` 134217728, client and scheduler thread counts 50, `am.max-attempts` 2, `recovery.enabled` false,
`yarn.acl.enable` false, `simple` auth, anonymous HTTP allowed, timeline and system-metrics publisher off, CapacityScheduler
(`root.default` `maxAMLimitPercentage` 10.0), `fs.defaultFS` `file:///`, `resource.memory-mb` -1 (NM registered 8192 MiB).
Resolved heap layout (`VM.flags`, GC log): 2 GiB → `MaxNewSize` 682.5 MiB, old capacity **1365.5 MiB**; 4 GiB → old 2731 MiB;
8 GiB → 5461.5 MiB; 16 GiB → 10923 MiB; JVM default `MaxHeapSize` = 32,210,157,568 B (**30.0 GiB**), `MaxNewSize` 10.0 GiB,
old **20479 MiB**. **B** (live heap by histogram before the driver, 20 runs) = 33.9–34.2 MB (`char[]` 9.3 MB).

### 3.1 Runs and readings

k = applications the driver saw KILLED (FINISHED in A-UNREG) before the endpoint; one more kill was in flight at every
OOM. "Exit" = `rm1.exit` (wrapper). Probe = victim `getClusterMetrics` calls OK/total over the run (each run also had an
HTTP `/cluster/info` and an unmanaged submit + kill every 10 s; their rates are in `summary-all.jsonl`). The old generation is
read after full GCs (GC log). In every T/A run below that exited, the RM wrote `exit=255`, `SHUTDOWN_MSG` follows the
dispatcher's "Exiting, bbye.." and no kernel or cgroup OOM kill appears in `dmesg`.

| Run(s) | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability, calibration | 2 GiB | (a) 3 kills M = 0, 6 kills M_T; (b) live dump; (c) 1 A-UNREG app | none (by design) | every kill one request, `isKillCompleted` true, KILLED in 5–184 ms; histogram `char[]` 9.32 → 9.83 MB (a, M = 0) → **412.5 MB** after 6 M_T kills: **67.11 MB per kill** (predicted 2 × (2L + 16) = 67,109,348 B); (b) dump 456 MB, `char[]` 412.3 MB: exactly **12 `char[16,777,329]`** (L = M + 113, N4): 6 held by a `String` whose referrers are one `RMAppFailedAttemptEvent` (← `RMAppImpl`) and one `RMAppAttemptEvent` (← `RMAppAttemptImpl`), 6 by a `StringBuilder` ← `RMAppImpl` (`diagnostics`); (c) one unregister with M_T: `char[]` **+67.32 MB**, the attempt's and the app's `getDiagnostics()` length **65,612** (the K side, `limit.kc`); B = 34.1 MB; probe 88/88 |
| T-2G-1..3 | **T-2G** | 2 GiB | kills at M_T, one at a time | **O1 3/3**: `OutOfMemoryError: Java heap space` on the **`AsyncDispatcher` thread** ("Error in dispatcher thread") inside `RMAppManager$ApplicationSummary.logAppSummary(RMAppManager.java:270)` ← `logApplicationSummary(:277)` ← `RMAppManager.handle(:742)` (log4j encoding the next app's summary line), then "Exiting, bbye..", **`exit=255`** | **k₁ = 28 / 28 / 28** (band 16–31, point ≈ 21: O7, the young generation also fills: at the last full GCs `PSYoungGen` held 0.53–0.61 GiB of retained data besides old 1,337–1,343 MiB of 1,365.5); exit 6.9–7.2 s after the 28th KILLED; 33 s from the first kill; no "max number of completed apps" line; dumps (analysed, deleted; 2.06 GB each): **56 `char[16,777,329]` = 2 × 28** (1.88 GB, 92 % of the dump's 2.04 GB of objects) with the R0 referrer chains, plus one `String` (16,778,018) held by a log4j `LoggingEvent` and its 33.6 M-character `StringBuffer` (the summary in progress, D7); 35 `RMAppImpl`; probe 76/76 until the exit (one call 25 s during the last full GCs in run 1); worst 60 s STW 19–20 % |
| T-4G-1, T-8G-1, T-16G-1 | upward | 4, 8, 16 GiB | as T-2G | **O1** 1/1 each, same thread and frames; `exit=255` | **k₁ = 53 / 107 / 196** (bands 38–63 / 80–127 / 166–255); 4 GiB dump: **106 `char[16,777,329]` = 2 × 53**; worst 60 s STW 33 / 31 / 49 %; probe 111/111, 154/154, 234/234 (max 26 s near the end) |
| T-def-1..3 | **T-def** shipped heap | JVM default **30.0 GiB** | as T-2G (k_max 719) | **O1 3/3**: `Java heap space` on the `AsyncDispatcher` thread, top frames `Arrays.copyOf` ← `StringBuffer.append` ← log4j `PatternParser$LiteralPatternConverter.format` ← `PatternLayout.format` (the summary line again); `exit=255` | **k₁ = 371 / 446 / 371** (band 315–479), 5.6 / 8.3 / 6.6 min after the first kill; old generation after the last full GCs 20,472 of 20,479 MiB; `ReceivedBytes` 6.16–7.48 GB (16.78 MB per kill); worst 60 s STW 75 / 88 / 81 % (below the 90 % service-loss criterion); probe 345/345, 472/472, 405/405 (p99 2.9–4.2 s, max 5–7.5 s) until the exit; VmRSS max 31.6–32.1 GB |
| A-max-1 | fewest kills | JVM default 30.0 GiB | kills at M_max = 133,169,152 characters (a 133.2 MB request each) | **O1**: same thread and frames; `exit=255` | **k₁ = 58** (band 37–60); 6.3 min; `ReceivedBytes` 7.72 GB = 133.2 MB per kill (under the 128 MiB frame); kill calls 0.9–5.3 s |
| CA-1..3 | **CA** low multiplicity (V2) | 2 GiB | ⌊0.7 × 28⌋ = **19** kills at M_T, 600 s hold | **none** 3/3 | old after full GC **1,281.5 / 1,283.3 / 1,295.5 MiB, flat through the hold** (jstat OU identical every 60 s, no GC); end histogram `char[]` **1,285.0 MB** (+1,275.7 MB = 19 × 67.14 MB) with 84 `RMAppImpl` (19 + the probe's 65); `ReceivedBytes` 318.9 MB (16.78 MB per kill); probe 648–649 OK of 648–649, p99 3–7 ms; worst 60 s STW 3–4 % |
| CB-1..3 | **CB** same kills, no message (V2) | 2 GiB | 62 kills, `killApplication(appId)` | **none** 3/3 | histogram `char[]` +0.61–0.63 MB and total +0.69–0.72 MB over 78 applications (**≈ 9 KB per app**, predicted ≤ 30 KB; r₀ ≈ 9 KB, not 21.8 KB); old after full GC 33.2 MiB; probe 155–156/155–156 |
| CC-1..3 | **CC** messages of the attempt cap's size, count cap at work (V2) | 2 GiB | 1,200 kills at M_C = 65,536 (3 min) | **none** 3/3 during the kills and the 60 s hold (the A-LIST c = 16 burst afterwards is A-LIST's reading) | **239–243 "max number of completed apps kept in memory met" lines** (= completed − 1,000, probe apps included); plateau histogram **1,000 `RMAppImpl`, `char[]` 267.6 MB** (+258 MB), old after the full GC **280 MiB** (predicted ≈ 271 MiB + B); probe OK, p99 ≤ 9 ms during CC |
| A-LIST in CC-1..3 | **A-LIST** per-request copies (OC-237) | 2 GiB | on CC's end state: `getApplications()` c = 1, then c = 2 three times 30 s apart, then c = 16 | **c = 16: OOM 3/3** → RM `exit=255` 3/3; **c = 2: 0/9 bursts** | c = 1 and every c = 2 call: 1,000 reports, response **64.2–64.9 MB** serialized, 0.65–0.82 s; c = 16: 3 / 10 / 3 callers got `RemoteException` `GC overhead limit exceeded` or `Java heap space` (caught in IPC handlers serving `getApplications`), the rest `ConnectException` after the exit; first uncaught OOM: run 1 `JvmPauseMonitor$Monitor` (`GC overhead limit exceeded`, `JvmPauseMonitor.java:135`), run 3 `IPC Server handler 1 on default port 8030`; then `YarnUncaughtExceptionHandler` → "Halting due to Out Of Memory Error..." → exit 255, 21 s (run 1) after the burst started; also Jetty (`EatWhatYouKill`) and NM-heartbeat handlers. The per-call heap step was not resolved: no GC fell inside the c = 1 call (N7) |
| A-LIST-REST (alistrest-2) | unauthenticated list | 2 GiB | after CC (1,200 kills, 233 eviction lines, plateau `char[]` 267.3 MB): c = 2, then c = 16 `GET /ws/v1/cluster/apps` (no user) | c = 2 none; **c = 16 OOM** | c = 2: HTTP 200, 65.2 MB each, 0.5–0.6 s; c = 16: **6 × HTTP 500** (`ServletException: java.lang.OutOfMemoryError: Java heap space` in Jetty, `RMWebServices` listing), 10 connections dropped (code 000) at the exit; `rm1.out` "Halting due to Out Of Memory Error..." → `exit=255`, 17 s after the burst (the halting thread's name fell outside the excerpt cap, N7) |
| I1-1..3 | **I1** kill message cut to 65,536 characters (diagnostic build) | 2 GiB | 62 kills at M_T (2 × the band's upper edge) | **none** 3/3 | 62/62 KILLED, kill calls 0.13–0.29 s; `ReceivedBytes` **1.040 GB** (the full 16.8 MB requests arrive); histogram `char[]` **+16.87–16.89 MB** for 62 kills + 17 probe apps (≈ 0.27 MB per kill, predicted 0.28); old after full GC 45 MiB; probe 168–169/168–169, p99 ≤ 28 ms. The unmodified build gives O1 with the same load (T-2G) |
| I1-CW-1 | **I1-CW** throughput | 2 GiB | 5 kills at M = 100, 5 at M_T, `getApplicationReport` each | none | every kill completes; M = 100 kept whole (diagnostics 213 = 100 + 113 characters, ends `TAILEND`); M_T kept as its last 65,536 characters (diagnostics 65,649, ends `TAILEND`) — the bound stops neither the kill nor a normal message |
| I2-1 | **I2** count cap sized for R (`max-completed-applications` = 10) | 2 GiB | 62 kills at M_T | none | **73 eviction lines** (62 + 21 probe apps − 10); old after full GC peaked **783 MiB** (≈ 11 × 64 MiB + B, as predicted) and fell to 30 MiB when probe apps without a message displaced the last kills; probe 207/207 |
| I2-L-1 | **I2-L** (`max-completed-applications` = 100) | 2 GiB | as A-LIST | **none** | 1,149 eviction lines; every call c = 1, 2, 2, 2 and **16/16 at c = 16** returned **100 reports** (5.3–6.1 MB, ≤ 0.31 s); old after full GC ≤ 53 MiB; 1 run (the design allowed 1–3) |
| A-UNREG-1..3 | **A-UNREG** second trigger (OC-236 holders) | 2 GiB | unmanaged AMs register and unregister with M_T | **OOM 3/3**: run 1 **O1** — `GC overhead limit exceeded` first in `IPC Server handler 43 on default port 8031` outside the per-call catch (`CallQueueManager.take` ← `Server$Handler.run(Server.java:3165)`) → `YarnUncaughtExceptionHandler` → halt, `exit=255`, 77 s after the 30th FINISHED (≈ 100 % STW before, probe one call 92 s); runs 2, 3 **O2** — the 31st `finishApplicationMaster` gets `RemoteException: Java heap space` (caught in `IPC Server handler 45/46 on default port 8030` while parsing `FinishApplicationMasterRequestProto`, `ByteString.copyFrom`), **RM stays up** through the 120 s hold with old at 1,337 MiB (98 %) and serves the probe (every metrics call and every submit + kill OK) | **k₁ = 30 / 30 / 30** (band 16–31); dumps (analysed, deleted): **60 `char[16,777,216]` = 2 × 30** — 30 `StringBuilder`s with **capacity 16,777,216 and length 65,536** each held by a `BoundedAppender` ← `RMAppAttemptImpl` (**U ≫ C, K ≤ C**: the `limit.kc` cut keeps the length, not the array) and 30 message `String`s; `ReceivedBytes` on 8030 520.1 MB for 31 unregisters (runs 2, 3) |
| A-MANAGED-1 | managed AMs (`sleep 600`) | 2 GiB | kills right after submit at M_T, client resend loop | **O1**: dispatcher OOM as T; `exit=255` | **k₁ = 23**; **2 sends per kill** (the first answer is "not complete" for a managed AM; the resend's copy is transient); kill loop 0.47–0.99 s; dump **46 `char[16,777,329]` = 2 × 23** |
| A-REST-1 | unauthenticated kill path | 2 GiB | as T-2G but `curl -X PUT …/apps/<id>/state` with `{"state":"KILLED","diagnostics":…}`, no `user.name` | **O1**: dispatcher OOM as T; `exit=255` | every PUT accepted (KILLED in 0.3–0.7 s); **k₁ = 22** (band 14–31); dump **44 `char[16,777,310]`**: L = M + 94 = "Application " + id + " was killed by user " + **`dr.who`** + " with diagnostic message: " (no " at <ip>": the REST call is in-process) — the static web user killed another user's applications |
| A-REC-1 | optional: recovery on (`recovery.enabled` = true, default `FileSystemRMStateStore` under the run folder; labelled non-default) | 2 GiB | 16 kills at M_T, 120 s hold, RM stopped and restarted at 2 GiB, 300 s watch | no OOM | the state store held one **16,777,472-B record per killed app** (store 270.7 MB, 146 files); the restarted RM recovered the applications (KILLED, with diagnostics) and stayed up 300 s; during recovery a full GC found old at **1,372,106 K of 1,398,272 K (98 %)**, then 541 MiB (one 33.6 MB copy per recovered app). With 16 apps at 2 GiB the recovery just fitted; no prediction was load-bearing |
| alistrest-1 | aborted (N6) | 2 GiB | CC kills done, c = 2 burst done | — | the REST burst's `wait` blocked on the run's own background jobs; stopped by hand 12 min later, no reading used; rerun as alistrest-2 |

**After the exit (every O1 run).** The NodeManager stays up and retries the RM; every client call fails or hangs until the
RM is restarted. The restarted RM (same heap, same configuration, recovery off) came up in 4.2–6.2 s in all 13 restarts;
its application list held **none** of the killed applications (`appsSubmitted` = 1–2: only the probe's next submission,
whose id was taken from the old RM before it died) — with recovery off, the attacker's applications **and every other
user's application history** are gone.

**U vs K.** U, per kill: `char[]` +67.11–67.14 MB (R0, CA histograms), 2 arrays per kept kill in every dump (R0, T-2G ×3,
T-4G, A-MANAGED, A-REST), A-UNREG +67.32 MB per app. K: the retention control counts applications (**no** eviction line in
any T, CA, A-UNREG, A-MANAGED or A-REST run; k₁ ≤ 446 < 1,000), the RPC layer counts the request bytes (`ReceivedBytes`
16.78 MB per M_T kill, 133.2 MB per M_max kill; ≈ ¼ of U), and the attempt cap's counter reads 65,612 characters for an app
whose attempt keeps a 16,777,216-character array (R0 (c), A-UNREG dumps). U/K per kill ≈ 4.0 (bytes kept per byte received);
per kept application the count cap's byte ceiling is 1,000 × 67.1 MB ≈ 62.5 GiB.

### 3.2 Deviations from the design and notes

1. **k₁ above the point estimate** (O7, arithmetic corrected): at 2 GiB k₁ = 28 (point ≈ 21, band 16–31): with Parallel GC the
   retained arrays also stay in the young generation (0.5–0.6 GiB of `PSYoungGen` survived the last full GCs), so the usable
   heap is closer to the band's upper edge `⌈(H − B)/R⌉` = 32. The same holds at every heap: 53 (4 GiB), 107 (8), 196 (16),
   371–446 (30 GiB), all inside the bands.
2. **First OOM on the dispatcher, in the summary log line** (N5): the D7 transient (`ApplicationSummary` of the kill just
   completed, ≈ 3–5 × 2L bytes) is what fails, on the `AsyncDispatcher` thread, whose handler exits the JVM (`exit=255`).
   §2.7's O1 row; no IPC-handler OOM came first in any T run. In A-UNREG (the event is an unregister) the first OOM was an IPC
   handler: caught (O2, 2 runs) or outside the per-call catch → halt (O1, 1 run).
3. **CA headroom.** CA ran at ⌊0.7 × 28⌋ = 19 kills as frozen; with k₁ = 28 that leaves the old generation 94–95 % full after
   full GC (1,281–1,296 MiB of 1,365.5) rather than the ≥ 30 % margin §2.4 expected from k₁ ≈ 21 — but the heap as a whole is
   64 % used and the reading (flat for 600 s, no OOM, probe p99 ≤ 7 ms) is what V2 asks for.
4. **r₀ ≈ 9 KB, not 21.8 KB** (CB): an unmanaged application that is killed keeps less than stage 4's registered and
   unregistered one. R changes by 13 KB of 67 MB.
5. **ReceivedBytes per kill** comes from the 1 s sampler, not the driver (N2). **A-LIST per-call heap step** (c = 1, predicted
   150–300 MB) was not resolved: no GC fell inside the 0.65 s call, and `jstat` at 1 s does not separate it from the probe (N7).
   The c = 2 / c = 16 readings, which are A-LIST's V2 and V1, do not depend on it.
6. **A-LIST-REST** needed a rerun (N6); its halting thread is not in the excerpts (N7).
7. **Dumps.** Every heap dump was analysed with `jhat` and deleted (size and sha256 prefix in `logs/<run>/deleted-dumps.txt`):
   R0 `cc60dcec…`; T-2G `9614c089…` and two more; T-4G; A-UNREG ×3; CC/A-LIST ×3, A-LIST-REST, A-MANAGED, A-REST.

**Left on the node (`pc91`, 2026-12-07 17:19 MST):** no process of ours (no Hadoop daemon, YARN container, driver, probe,
`jstat` or `jhat`); the node lock and the driver PID files removed; no heap dump. `/mydata/jingsong-oom/U11/` 79 MB:
`runs/` (34 run folders trimmed to small logs, GC logs, `jstat`/sampler/probe/driver logs, RM-log excerpts and records; the RM
logs, NM local dirs and tmp dirs deleted), `excerpts/` (= this folder's `logs/`), `harness/`, `batch.log`, `i1-build.log`. The
two distribution copies and the I1 source copy were deleted (re-creatable from `/mydata/jingsong-s4/hadoop-base` and
`harness/i1/kill-diag-cap.diff`).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment` — V1 T-2G 3/3 (k₁ = 28) and T-def 3/3 at the shipped 30.0 GiB
  default heap (k₁ = 371 / 446 / 371), plus T-4G/8G/16G 1/1 (53, 107, 196) and A-max 1/1 (58 kills of 127 Mi characters);
  V2 CA 3/3 (19 kills, flat 600 s), CB 3/3 (no message, ≈ 9 KB per app) and CC 3/3 (64 Ki-character messages: the count cap
  evicts and the heap plateaus at 280 MiB) without OOM; V3 histograms (+67.1 MB per kill) and dumps (exactly 2 `char[L]` per
  kept kill, held by `RMAppImpl.diagnostics` and the shared message `String` of the two `eventCausingFinalSaving` events)
  against K (applications counted, never more than 446 < 1,000, no eviction; 16.78 MB received per kill); V4 I1 3/3 no OOM at
  62 kills (≈ 0.27 MB per kill) with I1-CW still killing and keeping normal messages, I2 supporting; V5 the first
  `OutOfMemoryError` on the `AsyncDispatcher` thread with its stack, "Exiting, bbye..", `exit=255`, the GC logs and the 2 GiB
  and 4 GiB dumps; V6 every capacity setting at its default (`getconf.txt` from the RM's `/conf`); V7 2 GiB (ideal) up to the
  JVM-default heap: the largest budget tested still reaches the endpoint. **Arms:** A-UNREG (OC-236's holders) 3/3 OOM (1 exit,
  2 caught with the RM up and its heap pinned), with the `BoundedAppender` bypass shown in the heap (capacity 16,777,216 vs
  length 65,536); A-MANAGED 1/1 and A-REST 1/1 (unauthenticated `dr.who`) exit 255; **A-LIST (OC-237)** `verified-OOM ·
  deployment` with V1 3/3 (c = 16 → RM exit), V2 0/9 c = 2 bursts, V4 I2-L 1/1 (one run, as the design allowed).
- **Reason:** under the default `simple` authentication with YARN ACLs off, any client may kill an application on the default
  queue and attach a diagnostics string of any length up to the 128 MiB RPC frame (no limit at all over REST).
  `ClientRMService.forceKillApplication` checks no length; the resulting message is kept by the finished application twice —
  once as the `String` that both `eventCausingFinalSaving` fields reference and once copied into the unbounded
  `RMAppImpl.diagnostics` `StringBuilder` — for as long as the RM keeps the application. The only retention control,
  `yarn.resourcemanager.max-completed-applications` = 1,000, counts applications, and `yarn.app.attempt.diagnostics.limit.kc`
  covers neither the kill message nor (for the unregister path) the array behind the attempt's builder. A job submitter who
  submits unmanaged-AM applications and kills each with a 16 Mi-character message therefore adds 67.1 MB of retained heap per
  kill, and the ResourceManager runs out of heap after 28 kills at 2 GiB and 371–446 at the shipped 30 GiB default — far below
  the 1,000-application cap. The first `OutOfMemoryError` is thrown on the RM's central dispatcher while it logs the next
  application summary; its handler exits the JVM, every YARN user loses the RM, and with recovery off every running and
  completed application is forgotten. The same kills with no message (CB), at 70 % of the count (CA), with messages of the size
  the attempt cap allows (CC), with the message cut to that size in the RM (I1) or with a count cap sized for the bytes (I2)
  leave the RM up. Interpretation: unprotected accumulation (retention; no byte bound, count-only cap) and a suspected
  implementation defect — the feature (YARN-3692) shipped without the hard limit a reviewer asked for on the kill reason
  (YARN-1551, open), and the attempt-level cap (YARN-6125/6967) was written for the state store.
- **For retry:** not applicable.
- **Owner notes:** (a) A-LIST (OC-237) is verified on the same harness; its intervention ran once (I2-L 1/1), as the design
  allowed (1–3), so its V4 rests on one run; (b) A-REST shows the kill and the message also work as the unauthenticated static
  web user `dr.who` on another user's applications (stage 3-b input); (c) A-REC (recovery on, a non-default deployment choice):
  the store keeps each message (16.8 MB per app) and the restarted RM re-reads it into its heap — 16 apps at 2 GiB recovered
  with a 98 % full-GC peak, so a larger kept set would likely make the restarted RM fail during recovery (not run: no
  escalation beyond the design); (d) each kill also writes its message into the RM log (`ApplicationSummary`, ≈ 6 GB of RM
  log at the default heap) — a disk effect, out of scope; (e) no new holder beyond the design's.
