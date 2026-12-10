# cassandra U17 — vector literal in an unprepared statement parsed into ≈ 168 B of heap per element  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public JIRA, project `CASSANDRA` (issues.apache.org). Not a security@ case:
  with `PasswordAuthenticator` + `CassandraAuthorizer` it needs a login (pre-auth QUERYs are refused before the parse,
  `stage3b-client-trigger/U17.md` "3-b confirm", S0A and claims table).
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`; `paper/upstream-report/README.md`
  (§2, §3); `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/cassandra/cases/_INDEX.md` (U17 row);
  `experiments/OOM-exp/cassandra/cases/vector_dimensions--vector-literal-per-element-parse/vector_dimensions--vector-literal-per-element-parse.md`
  (Summary, §1, §2, A1, A2, §3, §4); `experiments/OOM-exp/cassandra/stage3-jira-check/U17.md`;
  `experiments/OOM-exp/cassandra/stage3b-client-trigger/U17.md` (analysis and "3-b confirm"); `paper/TODO-ATC27.md` A17;
  source `systems/cassandra/source` (`build.xml` `base.version` 5.0.9). Every permalink line was checked there.

### Vetting (BRIEF-public-1b step 1)

| Criterion | Finding |
|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment` (case §4). V1 T 3/3 OOM at 2 GiB, N = 2; V2 hex-blob control 0/3 (10/10 written), N = 1 control 0/3; V3 D1 b = 168.2 B/element, T1 dump 98 % in the claimed classes; V4 intervention 0/3; V5 OOME in `BufferedTokenStream.fetch`/`Lexer.emit` under `Cql_Parser.listLiteral`; V6 directories-only `yaml.diff`; V7 2 GiB, largest failing 8 GiB 3/3, 12 GiB 3/5. Documented-limit form W (793 × 8,192-dim vectors, one single-partition batch) 3/3 vs WC2 0/3, WI 0/3. No owner ruling recorded. |
| **N. Novelty** | stage 3-a label **`new`** (`stage3-jira-check/U17.md`). Re-read the listed issues: CASSANDRA-18730 adds the dimension guardrail (ships −1, schema-time only) — the missing control, not this defect; CASSANDRA-19959 (open, untriaged) is a static-analysis list of ten "unbounded collection" sites including `Sets$Literal.prepare`, no vector, no parser/token holder, no reproduction — closest, but not the same defect (worth linking); CASSANDRA-12618 is a **bound** list with a malformed count (different holder, fixed); 21139 (7.0 only, excludes INSERT), 20052 (frame check this passes), 8254, 18813, 18504, 20141 unrelated. None is the same defect. Unchanged on `cassandra-5.0`, 6.0 and trunk (3-a "Fixed in a newer version?"). |
| **P. Privilege** | **login role, no grants — confirmed 1/1** (3-b `T-NG-1`: `PasswordAuthenticator` + `CassandraAuthorizer`, role with no permission, `INSERT INTO nosuch.t …`, N = 2, OOM at ≈ +4.6 s, 2 GiB; parse happens before the keyspace lookup and `MODIFY` check). Not pre-auth (protocol check, S0A). At shipped `AllowAllAuthenticator`, anyone who reaches 9042. |
| **D. Documented bound** | **Medium.** Strong for the element count, but not a memory statement: `doc/modules/cassandra/pages/reference/vector-data-type.adoc:15` "Vectors are limited to a maximum dimension of 8K (2^13) items." — not enforced (`VectorType.java:89` checks only `dimension <= 0`; `vector_dimensions_fail_threshold` ships −1, `cassandra.yaml:2183-2186` "Default -1 to disable"). Weak (implied) for memory: `cassandra.yaml:1040-1044` "The maximum size of allowed frame. Frame (requests) larger than this will be rejected as invalid. The default is 16MiB." — a 13 MB request passes and costs ≈ 1.09 GB of heap. The in-flight limits are not documented in `cassandra.yaml`. Note: the batch form (W) OOMs within the documented 8K limit, so enforcing 8K alone would not fix it. |
| **F. Fix** | V4: patched `QueryMessage` admitting unprepared QUERYs with ≥ 1 MiB of text one at a time: **0/3 OOM**, 10/10 answered (same write-timeout class as N = 1), second request one parse later (10.1–11.8 s); WI (batch form) 0/3, 10/10. It is a diagnostic patch; a real fix (element/token cap per statement, or charging parse memory) is not tested. |
| **H. Heap** | OOM shown at **2 GiB 3/3** (N = 2), 4 GiB 1/1 (N = 5), **8 GiB 3/3** (N = 9), 12 GiB 3/5 (N = 13; 2/5 GC service loss). At 16 GiB (N = 17) and at the **shipped default heap 31,744 MiB** (N = 32, the G1 default on the 125 GiB node; A17) **no OOM within 600 s, 1/1 each**: GC service loss (≥ 90 % STW over 813 s at 31,744 MiB, 0 of 32 requests answered). The case already used 31,744 MiB (case §2 budgets, run B31), not 15,872 MiB, so no A17 relabel is needed. |
| **B. By-design risk** | **Medium–high.** Cassandra's security model lists "authenticated users executing resource-exhaustive queries" as a residual risk (`security-policies.md` §1), and developers may answer "use prepared statements / set `vector_dimensions_fail_threshold`". Counter-arguments in the report: the docs promise 8K and the code accepts 6.5 M; the guardrail is schema-time only, skips superusers and the anonymous default user, and does nothing for the parse-only form (unknown keyspace) or the 8K batch form; the amplification (≈ 84× the counted bytes) happens before any permission check. |

**Verdict: SECOND WAVE** — new, confirmed with an ordinary login and no grants, cleanly controlled, but at the shipped
default heap it gave GC service loss rather than an OOM (n = 1), the documented 8K limit is a dimension limit rather than
a memory limit, and the security model's "resource-exhaustive queries" residual risk makes a "works as designed" answer
fairly likely; send it after the first public wave has a response.

### Claims to double-check before sending

- 2 GiB: T 3/3, C1 (hex) 0/3 with 10/10 written, C2 (N = 1) 0/3, I 0/3 with 10/10 answered — case §3 "Runs", §4 table.
- 168 B per element, ≈ 1.09 GB per 13.0 MB request, U/K ≈ 84 — case §3 "D1" and A1.
- Batch form: 793 × 8,192-dim, W 3/3, WC2 0/3, WI 0/3 — case §3 "Runs", A1.
- Budget results 4/8/12/16 GiB, 31,744 MiB — case §3 "Runs" (B rows), "V7".
- Login role with no grants, unknown keyspace, OOM ≈ 4.6 s, 1/1 — 3-b "Run `T-NG-1`".
- Every VEC request at 6.5 M ends in a write timeout (≈ 5 s parse + prepare > 2 s), so the write is never applied — case
  §3 "Response class". The report says so.
- Machine: x86_64, 40 hardware threads, 125 GiB, OpenJDK 11 — case §3 "Environment"; generic only.

### Open questions for the owner

- **Verdict choice.** Recommendation is SECOND WAVE; if the owner wants a stronger first public wave, U17 is the
  cleanest of the login-only Cassandra cases (new, confirmed, controls and batch form). Decide.
- **Default-heap wording.** The report states that at the shipped default heap the node stops answering (continuous
  full GC) without an OOM within 10 minutes (n = 1). A re-run at 31,744 MiB ×3 (A17) would strengthen it; U17 is not in
  A17's re-run list.
- **JIRA component.** Suggested `CQL/Interpreter` (+ `Feature/Vector Search`); check the current component list.
- **Affected versions:** only 5.0.9 was run; 3-a says the code is unchanged on `cassandra-5.0`, 6.0 and trunk (by
  inspection, 2026-11-24). The draft says so.
- **Whether to link CASSANDRA-19959** (a static-analysis list naming `Sets$Literal.prepare`); the draft links it as related.
- **Batch form detail:** it relies on the single-partition batch not being size-checked; stated plainly, not as a trick.
- Nothing identifying in the text; harness labels (`u17`, `nosuch`) are not used.

---

**Project:** CASSANDRA
**Issue type:** Bug
**Component/s:** CQL/Interpreter, Feature/Vector Search
**Affects Version/s:** 5.0.9
**Priority:** Normal

**Summary:** Vector literal in an unprepared statement is parsed into ~168 bytes of heap per element; documented 8K dimension limit not enforced, a login role can OOM the coordinator

**Description:**

Vectors are documented as "limited to a maximum dimension of 8K (2^13) items" and requests are limited by `native_transport_max_frame_size` (16 MiB), but the heap used to parse and prepare a vector literal in an unprepared statement is not bounded by either (or by any other limit), so a client with a login role and no grants can make the coordinator run out of heap.

*Environment.* Single node, 5.0.9, x86_64 Linux (40 hardware threads, 125 GiB), OpenJDK 11, shipped G1 options. Every capacity setting at its shipped default (`vector_dimensions_fail_threshold: -1`). Heap 2 GiB unless stated.

*Reproduction.* Table `(pk int PRIMARY KEY, v vector<tinyint, 6500000>)` (accepted). Two connections each send one unprepared `INSERT … VALUES (0, [0,0,…,0])` with 6.5 M elements: 13.0 MB, under the frame and mutation limits. Result: `OutOfMemoryError: Java heap space` 3/3, in the first round. Controls: the same bytes as one blob literal 0/3; one such INSERT alone 0/3 (each times out after ~5 s of parsing, so the write is never applied). Measured ~168 B of heap per element against the ~2 B per element that every check counts. Within the documented limit, 793 × 8,192-dimension INSERTs in one single-partition unlogged batch: 3/3, alone 0/3. With `PasswordAuthenticator` + `CassandraAuthorizer`, a role with no grants sending the INSERT to a keyspace that does not exist: OOM in ~5 s (1/1); the literal is parsed before the keyspace lookup and permission check. Larger heaps: OOM at 8 GiB 3/3 (9 connections), 12 GiB 3/5; at 16 GiB and at the default heap on this machine (31,744 MiB, 32 connections) no OOM within 10 minutes, but continuous full GC and no request answered.

*Root cause.*
- Every token is kept, then `listLiteral` creates a `String` + `Constants.Literal` per element: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/CQLFragmentParser.java#L67-L76, https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/antlr/Parser.g#L1572-L1575
- Prepare adds a `Term` and a 1-byte `ByteBuffer` per element: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/Vectors.java#L127-L140
- The dimension is only checked to be positive: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/marshal/VectorType.java#L89

*Suggested fix.* Tested: admitting unprepared QUERYs of ≥ 1 MiB text one at a time removed the OOM (0/3, all requests answered; batch form 0/3). A lasting fix could enforce the documented dimension limit and cap literal elements per statement (not tested).

*Related.* CASSANDRA-18730: dimension guardrail, off by default, schema-time only, not for superusers. CASSANDRA-19959: generic list of unbounded collections (`Sets.Literal.prepare`), no parser or vector case. CASSANDRA-12618: malformed bound-list count, different holder.

A reproduction program is available on request.
