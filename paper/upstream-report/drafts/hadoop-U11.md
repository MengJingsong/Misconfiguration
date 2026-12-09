# Hadoop U11 — ResourceManager keeps application kill diagnostics of any length  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public Apache JIRA, project **YARN** (issues.apache.org/jira), filed as a `Bug`
  (OOM), from the account without the real name (README §2, row 8; channel decision 2026-12-10: U11 is not in the five
  `security@` cases). Link YARN-1551 (main), and YARN-3692, YARN-6125/YARN-6967, YARN-1545, YARN-1547, YARN-6285.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`; `paper/upstream-report/README.md` (§2, §3);
  `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/hadoop/cases/_INDEX.md` (U11 row);
  `experiments/OOM-exp/hadoop/cases/RMAppImpl.diagnostics--client-kill-message-retained-per-completed-app/RMAppImpl.diagnostics--client-kill-message-retained-per-completed-app.md`
  (§1–§4) and its `amendments.md` (N1–N8) and `harness/i1/kill-diag-cap.diff`;
  `experiments/OOM-exp/hadoop/stage3-jira-check/U11.md`; `experiments/OOM-exp/hadoop/stage3-jira-check/U11-incidents.md`
  (header and query log only); `experiments/OOM-exp/hadoop/stage3b-client-trigger/U11.md`. Every permalinked line was
  checked in `systems/hadoop/source` (root `pom.xml` version 3.4.2).
- **Claims to double-check before sending:**
  - k₁ = 28 / 28 / 28 at 2 GiB; 53 / 107 / 196 at 4 / 8 / 16 GiB (1 run each); 371 / 446 / 371 at the JVM-default 30.0 GiB,
    5.6–8.3 min after the first kill; 58 kills of 127 Mi characters at 30.0 GiB (1 run) — case file §3.1 rows T-2G, T-4G/8G/16G,
    T-def, A-max; §4.
  - +67.1 MB retained per kill, exactly two `char[16,777,329]` per killed application (L = M + 113) held by
    `RMAppImpl.diagnostics` and the `String` shared by the two `eventCausingFinalSaving` fields — §3.1 R0 and T-2G rows,
    `amendments.md` N4.
  - First OOM on the `AsyncDispatcher` thread inside `RMAppManager$ApplicationSummary.logAppSummary`, "Exiting, bbye..",
    exit status 255 — §3.1 T-2G and T-def rows, `amendments.md` N5.
  - REST kill as `dr.who`, 2 GiB, k₁ = 22, 1 run, exit 255, retained prefix "…killed by user dr.who with diagnostic
    message: " — §3.1 A-REST-1 row; stage 3-b "Lower level".
  - Controls: 19 kills flat for 600 s (3/3); 62 kills with no message, ≈ 9 KB per application (3/3); 1,200 kills with
    65,536-character messages, count cap evicts, old generation 280 MiB (3/3) — §3.1 CA, CB, CC rows.
  - Fix: I1 3/3 no OOM at 62 kills, ≈ 0.27 MB per kill; I1-CW: 100-character message kept whole — §3.1 I1, I1-CW rows,
    `harness/i1/kill-diag-cap.diff`. I2 (`max-completed-applications` = 10) 1/1 no OOM — §3.1 I2 row.
  - Restarted RM (recovery off) held none of the earlier applications, 13 restarts, up in 4.2–6.2 s — §3.1 "After the exit".
  - A-UNREG: 3/3 OOM at 30 unregisters at 2 GiB; `BoundedAppender` arrays of capacity 16,777,216 with length 65,536 —
    §3.1 A-UNREG row.
  - Kerberos statements are **code reading only** (stage 3-b "`simple` auth vs Kerberos"); not run.
  - Trunk unchanged after 3.4.2 on these lines — stage 3-a "Upstream after 3.4.2" (history clone, 2026-12-08).
- **Open questions for the owner:**
  1. **How far "unauthenticated" is shown.** Only the *kill* step ran as `dr.who` over REST (A-REST, 1 run); the applications
     in that run were submitted over RPC under a claimed user name. The REST *submit* step as `dr.who` is code reading
     (stage 3-b; the proposed "A-REST-full" confirm run was not done). The draft says this plainly. Run A-REST-full first, or
     send as is?
  2. **Endpoint detail in a public issue.** The draft names the documented REST endpoint and its `diagnostics` field and the
     message size, but gives no request body, script or sequence of calls. Since the trigger needs no credentials under
     `simple`, check this is at the level you want (BRIEF: "no exploit code").
  3. **YARN-1551 as "partial" vs "related"** (stage 3-a owner flag 1). The draft treats YARN-1551 as the issue this one
     extends (a server-side limit asked for in review, never committed) and states what is new. If you rate it "related",
     the text still works; only the "known-open" framing in the notes changes.
  4. **Scope of the report.** The draft is about the kill path; the unregister path (A-UNREG; YARN-1547, YARN-6125/6967) is
     one short "same holder" paragraph. The per-request list copies (A-LIST, OC-237; YARN-6285, Patch Available) are left
     out; they could go as a comment on YARN-6285 or a separate issue. Your call.
  5. **Disagreement between files (numbers only, no impact):** the case file's title line still gives the *predicted*
     k₁ (≈ 20 at 2 GiB, ≈ 320 at the default heap); the measured values (28; 371–446) are used here (§3.1, §4). The
     `ApplicationACLsManager` lines are given as `:104-107` (case file) and `:105-107` (stage 3-b); the `return true` is at
     line 106, which the draft links.
  6. **Fix ownership.** The suggested patch is a minimal diagnostic change (cut to the last 65,536 characters in
     `forceKillApplication`); the other two suggestions in the text (bound `RMAppImpl.diagnostics` itself; release
     `eventCausingFinalSaving` after the final state is saved) are marked untested. Keep or drop them?
- **Attachments to prepare (private reports only):** none (public JIRA; reproduction "on request" only — if asked, the
  owner would share `KillFlood.java` and `run.sh` from the case folder's `harness/`, after deciding question 1/2).

---

**Project:** YARN
**Issue type:** Bug
**Component/s:** resourcemanager
**Affects Version/s:** 3.4.2
**Suggested priority:** Major
**Links:** relates to YARN-1551, YARN-3692, YARN-6125, YARN-6967; is part of the theme of YARN-1545 / YARN-1547

**Summary:** ResourceManager keeps a killed application's client-supplied diagnostics twice with no size limit; a few dozen
kills with long messages exhaust the RM heap and the RM exits

**Description:**

*Summary*

`ApplicationClientProtocol.forceKillApplication` (and the REST `PUT /ws/v1/cluster/apps/{appid}/state` with a
`diagnostics` field, YARN-3692) accept a client diagnostics string of any length. The ResourceManager appends it to the kill
message without a length check and then keeps that message **twice per killed application** for as long as the application
is retained: once as the `String` referenced by both `eventCausingFinalSaving` fields (application and attempt), and once
copied into `RMAppImpl.diagnostics`, an unbounded `StringBuilder`. The only retention control,
`yarn.resourcemanager.max-completed-applications` = 1000, counts applications, not bytes, and
`yarn.app.attempt.diagnostics.limit.kc` never sees the kill message.

As a result a client can make the ResourceManager run out of Java heap by submitting applications and killing each with a
long diagnostics message. With 16 Mi-character messages each kill retains about 67 MB, and the RM threw
`java.lang.OutOfMemoryError: Java heap space` on its central `AsyncDispatcher` thread and exited (status 255) after 28 kills
at a 2 GiB heap and after 371–446 kills at the JVM-default heap of 30 GiB — far below the 1000-application cap. With
recovery off (the default) the restarted RM has forgotten every user's applications.

Shown under the default `simple` authentication with YARN ACLs off (details and what changes with Kerberos below).

*Environment*

- Hadoop 3.4.2 binary built from `rel/release-3.4.2`, unmodified. Single node: one ResourceManager and one NodeManager,
  no HDFS needed.
- A 125 GiB Linux node (Ubuntu 22.04), OpenJDK 8 (1.8.0_514), the JDK default Parallel GC; the shipped `hadoop-env.sh` /
  `yarn-env.sh` (no GC or OOM flags added except GC logging and, at 2 and 4 GiB, a heap dump on OOM).
- Every capacity setting at its shipped default (`max-completed-applications` 1000, `limit.kc` 64,
  `ipc.maximum.data.length` 128 MiB, client thread count 50, shipped `capacity-scheduler.xml`), `hadoop.security.authentication`
  = `simple`, `yarn.acl.enable` = false, `yarn.resourcemanager.recovery.enabled` = false. Only host names and local
  directories were set. RM heap set with `YARN_RESOURCEMANAGER_HEAPSIZE` to 2, 4, 8 and 16 GiB, and left unset for the JVM
  default (¼ of RAM, 30.0 GiB here).

*Reproduction (description; a reproduction is available on request)*

One client, one request in flight at a time: submit an application to the `default` queue with an unmanaged AM (so it needs
no container and one kill request completes it), then kill it with `YarnClient.killApplication(appId, diagnostics)` where
`diagnostics` is 16,777,216 ASCII characters (a ≈ 16.8 MB request, well inside the 128 MiB RPC limit); repeat. The client
never reads the killed applications back. A second client checks cluster metrics every second to see whether other users
are served.

Results (k₁ = applications killed when the RM failed):

| RM heap | Runs | k₁ | Outcome |
|---|---|---|---|
| 2 GiB | 3 | 28, 28, 28 | OOM, RM exits 255 (≈ 33 s after the first kill) |
| 4 / 8 / 16 GiB | 1 each | 53 / 107 / 196 | OOM, RM exits 255 |
| JVM default (30.0 GiB) | 3 | 371, 446, 371 | OOM, RM exits 255 (5.6–8.3 min after the first kill) |
| JVM default, 127 Mi-character messages (≈ 133 MB requests) | 1 | 58 | OOM, RM exits 255 |
| 2 GiB, kill over REST as the default static web user `dr.who` (no `user.name`) | 1 | 22 | OOM, RM exits 255 |

In every failing run the first error is

```
FATAL ... AsyncDispatcher: Error in dispatcher thread
java.lang.OutOfMemoryError: Java heap space
    ... RMAppManager$ApplicationSummary.logAppSummary(RMAppManager.java:270)
    ... RMAppManager.logApplicationSummary(RMAppManager.java:277)
    ... RMAppManager.handle(RMAppManager.java:742)
```

followed by `Exiting, bbye..` (at the default heap the top frames are log4j formatting the same summary line). No
"max number of completed apps kept in memory met" line appears before the failure. Until the exit the other client was
served normally; afterwards every client call fails until the RM is restarted, and the restarted RM (recovery off) came up
with none of the earlier applications (13 restarts).

Where the memory is: class histograms show `char[]` growing by 67.1 MB per kill; heap dumps at 2 and 4 GiB contain exactly
**two `char[16,777,329]` per killed application** (16,777,216 characters plus the RM's 113-character prefix "Application …
was killed by user … at … with diagnostic message: "), about 92 % of the heap at the 2 GiB OOM. One array belongs to a
`String` referenced by an `RMAppFailedAttemptEvent` (← `RMAppImpl.eventCausingFinalSaving`) and an `RMAppAttemptEvent`
(← `RMAppAttemptImpl.eventCausingFinalSaving`); the other to the `StringBuilder` `RMAppImpl.diagnostics`. In the REST run the
prefix reads "…was killed by user dr.who with diagnostic message: ".

Matched controls (2 GiB, 3 runs each, no OOM): the same 16 Mi-character kills stopped at 19 (≈ 70 % of 28): old generation
flat for 600 s; 62 kills with **no** message: ≈ 9 KB retained per application; 1,200 kills with 65,536-character messages
(the size the attempt limit allows): the 1000-application cap evicts and the old generation levels off at 280 MiB.

*Root cause (3.4.2)*

1. No length check on the client's kill diagnostics:
   [`ClientRMService.java#L828-L836`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/ClientRMService.java#L828-L836)
   appends `trimToNull(request.getDiagnostics())` and dispatches `RMAppKillByClientEvent` with the whole message. The REST
   path calls the same method in-process
   ([`RMWebServices.java#L1282`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/webapp/RMWebServices.java#L1282),
   [`#L1558-L1563`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/webapp/RMWebServices.java#L1558-L1563)),
   so there the message is not even bounded by `ipc.maximum.data.length`.
2. The event is kept: `eventCausingFinalSaving = event` in
   [`RMAppImpl.java#L1303`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppImpl.java#L1303)
   (field [`#L189`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppImpl.java#L189))
   and in
   [`RMAppAttemptImpl.java#L1355`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/attempt/RMAppAttemptImpl.java#L1355)
   (field [`#L199`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/attempt/RMAppAttemptImpl.java#L199));
   neither is reset after the final state is saved. Both events carry the same message `String`.
3. The message is copied again: `AppKilledTransition` does `app.diagnostics.append(event.getDiagnosticMsg())`
   ([`RMAppImpl.java#L1445`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppImpl.java#L1445))
   into a plain, unbounded `StringBuilder`
   ([`#L143`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppImpl.java#L143)).
4. Retention is bounded by count only:
   [`RMAppManager.java#L360-L369`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/RMAppManager.java#L360-L369)
   removes an application only when more than `max-completed-applications`
   ([`yarn-default.xml#L854`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml#L854),
   1000) have completed. At ≈ 67 MB per application the cap would only hold the heap above ≈ 62.5 GiB (≈ 496 GiB with
   messages near the RPC frame limit; unbounded over REST).
5. The failure is fatal: the `OutOfMemoryError` is thrown while the next `ApplicationSummary` line is built on the
   dispatcher thread
   ([`RMAppManager.java#L742`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/RMAppManager.java#L742)),
   whose `catch (Throwable)` starts the shutdown
   ([`AsyncDispatcher.java#L274-L286`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/event/AsyncDispatcher.java#L274-L286)).

`yarn.app.attempt.diagnostics.limit.kc` (YARN-6125 / YARN-6967) bounds the attempt's diagnostics for the state store; the
kill message never passes through it.

The same holder also has a second entry point: an AM's `finishApplicationMaster` diagnostics. They are appended whole to the
attempt's `BoundedAppender` and then cut with `StringBuilder.delete`
([`BoundedAppender.java#L105-L110`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/BoundedAppender.java#L105-L110)),
which keeps the length at 65,536 but not the backing array; the unregister event is kept in `eventCausingFinalSaving` too.
With 16 Mi-character unregister messages a 2 GiB RM failed with `OutOfMemoryError` after 30 applications in 3/3 runs (in one
the RM halted; in two the error was caught in an IPC handler and the RM stayed up with its heap 98 % full); dumps showed
`StringBuilder`s of capacity 16,777,216 and length 65,536.

*Who can trigger it*

- Default `simple` authentication, YARN ACLs off (what was run): any client that reaches the RM client port can submit to the
  default queue under any user name and kill. Over REST, the kill ran as the default static web user `dr.who` with no user
  name at all, on applications owned by another user (with ACLs off any caller may kill any application,
  [`ApplicationACLsManager.java#L106`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/server/security/ApplicationACLsManager.java#L106)).
  By code, REST application submission (enabled by default) passes the same check, so the whole sequence needs no user
  name; we ran the submissions over RPC.
- With Kerberos (by code, **not run**): the REST static user is refused once security is on
  ([`RMWebServices.java#L355`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/webapp/RMWebServices.java#L355)),
  and RPC needs a principal. Nothing else on the path changes: the message is handled the same way, `yarn.acl.enable` stays
  false by default, the shipped default queue allows any user to submit, and even with ACLs on the shipped `yarn.admin.acl`
  = `*` lets everyone pass the application ACL check. Enabling ACLs and narrowing the admin ACL would stop users from killing
  other users' applications, but the reproduction only kills its own. So under Kerberos any authenticated user who may
  submit to a queue can still trigger it.

*Relation to existing issues*

- **YARN-1551** (open) proposed the user-specified kill reason; in its review a server-side hard limit on the string size was
  requested so as not to add more unlimited buffers (under YARN-1545), and the capped patch was never committed.
  **YARN-3692** (fixed in 2.8.0) then shipped the kill diagnostics, RPC and REST, without a limit. This issue adds the
  measured consequence: the message is retained twice per killed application, the count-only completed-application cap
  does not bound it, and at shipped defaults (including the default heap) the RM runs out of heap and exits; plus a tested
  fix.
- **YARN-6125 / YARN-6967** (fixed in 2.9.0 / 3.0.0) limit attempt diagnostics for the state store; they do not cover the kill
  path, `RMAppImpl.diagnostics`, the retained events, or the `BoundedAppender`'s backing array.
- **YARN-1547** (Patch Available) lists `FinishApplicationMasterRequest` diagnostics as a DoS point (the second entry point
  above). YARN-65 reduced completed-application memory (AM spec only); YARN-4464 lowered the cap to 1000 for recovery time.
- The relevant code is unchanged on trunk as of 2026-12-08.

*Suggested fix (tested)*

Cut the client's kill diagnostics in `ClientRMService.forceKillApplication` to the last
`yarn.app.attempt.diagnostics.limit.kc` × 1024 characters (65,536 by default, the same limit and the same keep-the-tail rule
`BoundedAppender` applies to attempt diagnostics) before building the message. With that one change (≈ 10 lines) and the
same load (62 kills of 16 Mi characters, more than twice the failing count) at 2 GiB: no OOM in 3/3 runs, ≈ 0.27 MB retained
per kill; kills still complete, and a 100-character message is kept whole. Separately, setting
`max-completed-applications` to 10 also avoided the OOM (1 run), which shows the count cap only protects when it is sized for
the bytes each application can hold.

Possible further hardening (not tested): bound `RMAppImpl.diagnostics` itself (other code paths also append to it), apply a
real capacity bound in the unregister path (copy or `trimToSize` after the cut), and release `eventCausingFinalSaving` once the
final state is saved.

A reproduction (client program and run script) is available on request.
