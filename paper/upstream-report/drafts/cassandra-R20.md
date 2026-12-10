# cassandra R20 — CQL lexer keeps one error message per unlexable character  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **2026-12-10, A17 re-run at the shipped 31,744 MiB heap:** no heap OOM (0/3); the node spends ≥ 90 % of 702–708 s in
  stop-the-world GC with 99.3 % of the heap live and answers nothing until the client stops (`../../../experiments/OOM-exp/cassandra/default-heap/R20/RESULTS.md`).
  Under the reporting standard this draft cannot say "OOM at the default"; if sent, reword as a service-loss report.

- **Channel and address / JIRA project:** public Apache JIRA, project **CASSANDRA**, `Bug`. Not a `security@` case: the
  holder needs a logged-in connection (stage 3-b confirm: a QUERY before `AUTH_RESPONSE` is refused with `0x000A` without
  lexing), so it does not hold with security settings on and no credentials.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`; `paper/upstream-report/README.md` (§2:
  R20 listed in the second wave); `experiments/OOM-exp/cassandra/cases/_INDEX.md` (rows U6, R15, R20);
  `experiments/OOM-exp/cassandra/cases/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB/ErrorCollector_errorMsgs--humongous-trigger-matched-set-4GiB.md`
  (§1.2 U6/R15 readings, §2.1–2.4, §2.8, §3.1–3.3, §4); `experiments/OOM-exp/cassandra/stage3-jira-check/R20.md`;
  `experiments/OOM-exp/cassandra/stage3b-client-trigger/R20.md` (incl. "3-b confirm"); `experiments/OOM-exp/cassandra/default-heap/README.md`
  (A17: R20 is not in the re-run list); `paper/TODO-ATC27.md` A17. Source lines checked in `systems/cassandra/source`
  (5.0.9).

### Vetting (BRIEF-public-1b step 1)

| Criterion | Finding |
|---|---|
| **V. Verdict** | `true positive`, `verified-OOM · deployment`, V1–V7 met (case §4.1–4.2). 4 GiB: test `T4` heap OOM **3/3** (4.3 / 17.9 / 4.9 s after the trigger); comment-payload control `C4` **0/3**; keep-first-message build `I4` **0/3**. Budget search: 8 GiB **3/3**, 16 GiB **1/1**, 2 GiB 1/1 (diagnostic). Stage 3-b confirm with `PasswordAuthenticator` + `CassandraAuthorizer`: OOM **1/1** at 4 GiB on another node. No owner ruling involved. |
| **N. Novelty** | Stage 3-a label `new` (`stage3-jira-check/R20.md`). Related only: CASSANDRA-7111 (added the snippet logic in `ErrorCollector`, nothing on retention), -7569 (IOOBE in snippet building), -17655 (open, humongous allocations from large partitions), -11428 (introduced the thread-local decode buffer). None reports the message list or a syntax-error query exhausting heap. Re-read of the table: none is the same defect. |
| **P. Privilege** | Any role with `LOGIN` and **no grants**; confirmed by a run (stage 3-b "3-b confirm", `T4A-1`, 1/1; the attacker role was refused SELECT/MODIFY/CREATE and still filled the heap). Parsing (`QueryMessage.java:116`) precedes any permission check. Pre-auth alone does not reach the lexer. |
| **D. Documented bound** | **Weak.** `native_transport_max_frame_size` (`conf/cassandra.yaml:1040-1044`): "The maximum size of allowed frame. Frame (requests) larger than this will be rejected as invalid. The default is 16MiB." A reader would take that as bounding what one request costs; one 16 MiB QUERY holds ≈ 2.2 GB. The in-flight byte limits `native_transport_max_request_data_in_flight[_per_ip]` (heap/10, heap/40; `DatabaseDescriptor.java:649-657`) do count requests, but only their wire bytes (U/K 64–88), and they are **not documented** in the 5.0.9 `cassandra.yaml`, `cassandra_latest.yaml` or `doc/` (only a `CHANGES.txt` line). No guardrail limits query length. |
| **F. Fix** | V4 `I4-1..3`: keep only the first message (the only one ever thrown); same error to clients; **0/3 OOM** under the identical load and triggers (after-GC ≤ 1,419 MiB, STW 1 %). Patch is two lines in `ErrorCollector` (case §2.8). |
| **H. Heap** | **Not shown at the shipped default.** The 5.0.9 default under G1 is 31,744 MiB on the 125 GiB test node (TODO A17). OOM shown at **4 GiB** (V-set, 3/3), **8 GiB** 3/3 and **16 GiB** 1/1 (H × 12; there only the second, pre-sent trigger wave ended in OOM — the whole-frame first wave was answered after 131–278 s). Never run at 31,744 MiB; R20 is not in A17's re-run list. Without a following large request the outcome is ≥ 90 % STW GC thrash, not an OOM (U6, R15 `S1`). |
| **B. By-design risk** | **Low–medium.** The retention itself is hard to defend (only `getFirst()` is ever used; fix is trivial and behavior-preserving). Risk points: (1) the OOM needs a second large request during the thrash and is shown only at ≤ 16 GiB, so a reply may be "lower `native_transport_max_frame_size` / that is GC tuning"; (2) an authenticated user sending 16 MiB garbage queries may be called "abusive client, use auth/rate limits". |

**Verdict: SECOND WAVE** — new, one-line fix, any login with no grants, and a clear defect, but the OOM is shown only at
heaps up to 16 GiB (half the 31,744 MiB shipped default) and the documented bound is weak (frame size; the in-flight
limits are undocumented and count wire bytes only); promote to the first wave if an A17-style run at 31,744 MiB (≈ H × 24
plus a pre-sent trigger, still ≤ the per-IP limit by the case's §2.4 scaling) reproduces it.

- **Claims to double-check before sending:**
  - 4 GiB `T4` 3/3, `C4` 0/3, `I4` 0/3, 4.3–17.9 s after the trigger — case §3.2 V-set table, §4.2.
  - Messages 92.5 % of the `T4-1` dump, ≈ 138 B per character, K = 50,331,621 B, U/K ≈ 88 — case §3.2 "`T4-1` dump".
  - 8 GiB 3/3 (H × 6), 16 GiB 1/1 (H × 12, pre-sent second wave) — case §3.2 budget table, §3.3.
  - Auth confirm (login, no grants) OOM 1/1 at 4 GiB, aarch64 8-core 62 GiB node, OOME thrown by the commit-log sync
    thread 94 s after the trigger (not the trigger's buffer), messages 90.9 % — stage 3-b "Run `T4A-1`". The draft says
    "a different machine" without details.
  - Thrash without OOM at 2/4 GiB without the trigger — case §1.2 (U6, R15 `S1`).
  - Permalinks: `ErrorCollector.java` L52, L81, L90, L98–L101; `CQLFragmentParser.java` L66, L80; `CBUtil.java` L107;
    `QueryMessage.java` L116; `conf/cassandra.yaml` L1040–L1044 (checked in the local 5.0.9 tree).
- **Open questions for the owner:**
  1. Heap: send with "shown at 4/8/16 GiB, not at the 31,744 MiB default", or run R20 at 31,744 MiB first (A17)?
  2. The V-set ran with `AllowAllAuthenticator` (shipped); the auth run was one run on a different (aarch64) node with a
     different OOME thread. The draft reports both plainly; OK?
  3. R15 condition B (PREPARE with 8.39 M bind markers, parse before the 65,535 check; `new`, true positive) is a
     separate parser defect in the same area; file separately or mention as related? The draft does not mention it.
  4. The comment-payload control shows the frame size alone is harmless; the draft names "a character the lexer does not
     accept" but not which one. Fine for a login-only bug?
- **Attachments to prepare:** none (public issue; reproduction on request).

---

**Project:** CASSANDRA  **Issue type:** Bug  **Component(s):** CQL/Interpreter, Messaging/Client
**Affects Version/s:** 5.0.9  **Suggested priority:** Normal

**Summary:** CQL lexer: `ErrorCollector` keeps one error message per unlexable character, so a 16 MiB query holds ≈ 2 GB of heap

**Description**

`native_transport_max_frame_size` is documented to limit a request to 16 MiB, but the heap a request uses while its
query is parsed is not bounded by it (or by any other limit): the lexer's error list grows by one message per bad
character, so a client with any login role and no grants can make the coordinator run out of heap.

*Environment.* Single node, 40-core, 125 GiB x86_64 Linux, OpenJDK 11, G1 as shipped, `-Xms = -Xmx = 4G`; every
capacity setting at its shipped default.

*Reproduction.* One client opens three connections and on each sends a 16 MiB QUERY made only of a character the CQL
lexer does not accept. After-GC heap reaches ≈ 3,970 of 4,096 MiB and the node spends ≥ 90 % of the time in Full GCs.
About 30 s later the client sends three ordinary 16 MiB QUERYs (a comment). Result: `OutOfMemoryError: Java heap space`
3/3, 4–18 s after those requests (the shipped `kill -9` follows). The heap dump is 92.5 % error messages (≈ 138 B per
character, ≈ 2.2 GB per query), while the in-flight byte limit counts 50 MB. Matched control (same sizes, comment
payload, same follow-up requests): 0/3. The same load scaled with the heap fails 3/3 at 8 GiB and 1/1 at 16 GiB (not
tried at the 31,744 MiB default). With `PasswordAuthenticator` + `CassandraAuthorizer` and a role with no grants the
result was the same (1/1, different machine). Without the follow-up requests the node stays in a GC stall instead.

*Root cause.*
- Every message is appended to an unbounded list: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/ErrorCollector.java#L52, https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/ErrorCollector.java#L81, https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/ErrorCollector.java#L90
- Only the first is ever used: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/ErrorCollector.java#L98-L101
- The list lives until the whole input is lexed: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/CQLFragmentParser.java#L66-L80
- The failing allocation was a later request's decode buffer: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CBUtil.java#L107

*Suggested fix.* Keep only the first message (or stop lexing after the first error). A build that adds a message only
when the list is empty returned the same error to clients and survived the same test 3/3.

*Related.* CASSANDRA-7111 and CASSANDRA-7569 changed the message snippet, not retention. CASSANDRA-17655 is about
humongous allocations from large partitions. CASSANDRA-11428 introduced the decode buffer; it is not the holder here.

A reproduction program is available on request.
