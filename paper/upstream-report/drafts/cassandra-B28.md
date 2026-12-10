# cassandra B28 — traced unprepared QUERYs queue their uncut query text on the TRACING stage, bounded by task count only  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public JIRA, project `CASSANDRA` (issues.apache.org/jira). Not `security@`: the
  trigger needs a login role (pre-auth ruled out, `stage3b-client-trigger/B28.md` "3-b confirm"), and the Cassandra security
  model lists authenticated users' resource-exhaustive queries as a residual risk (`security-policies.md` §1).
- **Built from:** `paper/upstream-report/BRIEF.md`, `BRIEF-public-1b.md`, `README.md` (§2, §3), `security-policies.md`;
  `experiments/OOM-exp/cassandra/cases/_INDEX.md` (row "(B28, OC-453)");
  `experiments/OOM-exp/cassandra/cases/tracing_stage_queue_limit--traced-16MiB-query-text-backlog/tracing_stage_queue_limit--traced-16MiB-query-text-backlog.md`
  (Summary, §2.8, §3.1–§3.5, §4); `experiments/OOM-exp/cassandra/stage3-jira-check/B28.md`;
  `experiments/OOM-exp/cassandra/stage3b-client-trigger/B28.md` (code walk and 3-b confirm); source checked in
  `systems/cassandra/source` (5.0.9): `QueryMessage.java:110-111, 116, 135-147`, `QueryProcessor.java:896`,
  `TraceStateImpl.java:76-80, 104-122`, `Stage.java:196-202`, `CassandraRelevantProperties.java:627`, `Message.java:230-249`,
  `conf/cassandra-env.sh:51-66`, `conf/cassandra.yaml:1750-1754`.

### Step 1 — vetting

| Criterion | Finding |
|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment` (bypass, accounting omission); V1–V7 all "yes" (case §3.4). Stage 2 (x86, auth off): OOM 3/3 at 2 GiB with N = 2 (79–141 s), 3/3 at 4 GiB and 3/3 at 8 GiB with N = 8 (5–15 s); untraced control 0/3 (2 GiB) and 0/3 (8 GiB); 12 GiB survives 0/1 (count cap binds). 3-b confirm with `PasswordAuthenticator` + `CassandraAuthorizer` (aarch64, 2 GiB): no-grant role, one address, N = 4 → OOM 2/2; N = 2 survived 0/1 (rate balance on the slower node). |
| **N. Novelty** | stage 3-a **`new`** (`stage3-jira-check/B28.md`). Re-read the listed issues: none is the same defect. CASSANDRA-13157 (open) calls trace strings an unnecessary memory/IO overhead per request, no queue, no OOM; 10444 / 8303 (open) ask for a server-side switch against client tracing because of dropped `_TRACE`; 12750 is the drop side of the cap; 1123 / 4672 designed the 1000-task queue; 12754 set the wait to 0 for latency; 11719 cut bound values to 1000 chars but not the query text. Owner alternative on file: `known-open (partial: CASSANDRA-13157)`. |
| **P. Privilege** | **login role, no grants**, confirmed by run (3-b confirm, 2/2 at N = 4; `LIST ALL PERMISSIONS` 0 rows). Pre-auth excluded by run (0 trace tasks before login, also for a 16 MB frame). Any statement text works (`USE system`, a missing keyspace, a parse error, an unauthorized SELECT all queue both copies; probes in 3-b "Claims"). |
| **D. Documented bound** | **none.** The only bound is the hard-coded `withQueueLimit(1000)` (tasks) in `Stage.java:200`, documented nowhere. At 5.0.9 `cassandra.yaml` mentions tracing only as `trace_type_query_ttl` ("TTL for different trace types used during logging of the repair process", `:1750-1752`); `NEWS.txt:2350-2351`, `cqlsh.adoc:291-294` and `native_protocol_v4.spec:132-137` describe tracing with no cost, size or queue statement (3-a "Documented": no). The native in-flight byte limits (`native_transport_max_request_data_in_flight[_per_ip]`, `Config.java:295-298`) are not in the shipped yaml or `doc/` at 5.0.9 (grep), and they release the charge at response flush, so a user could at most *infer* they bound request memory (weak at best). **Fails the public-1b "documented bound" criterion.** |
| **F. Fix** | V4: a 64 MiB byte bound on queued trace mutations (drop + count as `_TRACE` beyond it; patch in case §2.8) → **0/3 at 2 GiB, 0/3 at 8 GiB**, every request answered (throughput −31 % / −35 % vs untraced control, case §3.3). Optional config arm: `-Dcassandra.wait_for_tracing_events_timeout_secs=10` → 0/1. |
| **H. Heap** | **Not at the shipped default heap of a large node.** OOM shown at explicitly set heaps of 2, 4 and 8 GiB (G1); 12 GiB survives because the 1000-task cap holds ≈ 500 copies of 16 MB ≈ 7.8 GiB. The shipped `cassandra-env.sh` sets heap = min(½ RAM, 31,744 MiB under G1; TODO A17), so the test node's default would be 31,744 MiB (not run; by the arithmetic above it would survive this payload; the parse-error variant ≈ 10.4 GiB is still below it, untested). A node with ≤ 16 GiB RAM gets ≤ 8 GiB by default and is in the failing range, as is any node run with an explicit `MAX_HEAP_SIZE` ≤ 8 GiB — but no run used an auto-sized heap. |
| **B. By-design risk** | **medium–high.** Likely answers: "tracing is a diagnostic feature; don't trace 16 MB queries", "duplicate of CASSANDRA-10444 / 8303 (disable client tracing)", or "authenticated resource exhaustion is a known residual risk". Counter-points: no server-side switch exists, the payload is a valid query within the 16 MiB frame limit, the bytes escape the in-flight limit that covers the same request, and the queue limit was chosen for small events (CASSANDRA-1123). |

**Verdict: SECOND WAVE** — a confirmed, `new` OOM a no-grant login role can trigger alone, but no documented setting claims
to bound this memory (D = none) and it was shown only at heaps ≤ 8 GiB, not at the 31,744 MiB shipped default of a large node,
so it does not meet the public-1b first-wave criteria; it stays a good second-wave report.

- **Claims to double-check before sending:**
  - 3/3 at 2, 4, 8 GiB; controls 0/3; intervention 0/3 at 2 and 8 GiB; 12 GiB survives; queue 64–77 % of the dump while its
    task count was 152–810: case file §3.3, §3.4, §4.
  - Auth-on 2/2 at N = 4, one source address, 15.8 s / 16.6 s; N = 2 0/1: `stage3b-client-trigger/B28.md` "3-b confirm", Runs.
  - "Nothing in the docs bounds or warns about it": `stage3-jira-check/B28.md` "Documented" plus my grep of `conf/` and `doc/`.
  - Permalinks checked against the local 5.0.9 tree; spot-check on GitHub at `cassandra-5.0.9`.
  - JIRA component name `Observability/Tracing`: my assumption, check the component list when filing.
- **Open questions for the owner:**
  - The heap statement: the report says "explicitly set heaps of 2–8 GiB; equals the shipped default on nodes with ≤ 16 GiB
    RAM; a 12 GiB heap survived". OK, or run one arm at the auto-sized heap of a ≤ 16 GiB node (or the parse-error
    variant at 12 GiB) first?
  - Novelty label: keep `new`, or rate CASSANDRA-13157 partial (then link it as the parent instead of "related")?
  - The two run sets are on different machines (stage 2: 40-core x86, auth off, N = 2; 3-b: 8-core aarch64, auth on, N = 4).
    The report states both briefly; fine?
  - Side finding not put in the report: any login role can read all `system_traces` rows (3-b "Claims", last row). Report
    separately or leave out?
  - Sending account (double-blind, README §4).
- **Attachments to prepare:** none (public report; reproduction "on request").

---

**Project:** Cassandra (CASSANDRA)
**Issue type:** Bug
**Component/s:** Observability/Tracing
**Affects Version/s:** 5.0.9
**Priority:** Normal

**Summary:** Tracing: traced QUERYs queue two uncut copies of the query text on the TRACING stage, bounded only by task count (1000), causing heap OOM

**Description**

The TRACING stage queue is limited to 1000 *tasks*, not bytes, and a traced request does not wait for its trace writes, so
the query text copied into queued trace mutations is not bounded by the native in-flight limit or by any other limit. A
client with an ordinary login and no grants can make the node run out of heap.

*Environment.* Cassandra 5.0.9 single node, 40-core 125 GiB x86_64 Linux, OpenJDK 11, G1. Every capacity setting at its
shipped default; heap set explicitly to 2, 4 and 8 GiB (a heap the shipped `cassandra-env.sh` picks on nodes with ≤ 16 GiB
RAM). A 12 GiB heap survived (see below).

*Reproduction.* Each connection loops an unprepared, traced (frame flag `0x02`) QUERY of 16,000,000 bytes: `USE <ks>`
followed by a long comment, within the 16 MiB frame limit. At 2 GiB, 2 connections: `OutOfMemoryError: Java heap space`
3/3 after 79–141 s; the same frames untraced 0/3. At 4 and 8 GiB, 8 connections: 3/3 each, after 5–15 s; untraced at 8 GiB
0/3. Heap dumps: 64–77 % of the heap in trace mutations queued on TRACING, while the queue held 152–810 of its 1000 tasks,
no `_TRACE` was dropped and the in-flight counter stayed ≤ 122 MiB. With `PasswordAuthenticator` + `CassandraAuthorizer`, a
LOGIN role with no permissions (4 connections from one address, smaller aarch64 node, 2 GiB) failed 2/2. At 12 GiB the
1000-task cap is reached first (≈ 7.8 GiB of copies) and the node survives.

*Root cause.* For a traced QUERY, the whole query text is stored in the session parameters
([QueryMessage.java#L110-L111](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/messages/QueryMessage.java#L110-L111),
[#L135-L147](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/messages/QueryMessage.java#L135-L147))
and again in the `"Parsing {}"` event
([QueryProcessor.java#L896](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/QueryProcessor.java#L896)),
both before authorization. Each is submitted to the single-thread TRACING stage
([TraceStateImpl.java#L104-L110](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/tracing/TraceStateImpl.java#L104-L110));
the request does not wait for them at the default `wait_for_tracing_events_timeout_secs` = 0
([#L76-L80](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/tracing/TraceStateImpl.java#L76-L80)),
so its in-flight charge is released while the copies stay queued; the queue limit counts tasks
([Stage.java#L196-L202](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/concurrent/Stage.java#L196-L202)).
One tracing thread writing 16 MB mutations falls behind a few connections.

*Suggested fix.* Bound queued trace work in bytes. A test build that drops (and counts as `_TRACE`) any trace mutation that
would push queued trace bytes above 64 MiB removed the OOM (0/3 at 2 GiB, 0/3 at 8 GiB), and every request was still answered.
Truncating the traced query text (as CASSANDRA-11719 did for bound values) would also help.

*Related.* CASSANDRA-13157: per-request overhead of trace strings, no queue or OOM. CASSANDRA-10444 / CASSANDRA-8303: a
server-side switch for client tracing (dropped `_TRACE`, not memory). CASSANDRA-12750: drops at the count cap. CASSANDRA-1123:
introduced the 1000-task queue for small events. CASSANDRA-12754: wait default 0, for latency.

A reproduction program is available on request.
