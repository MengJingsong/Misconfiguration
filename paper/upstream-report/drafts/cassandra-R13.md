# Cassandra R13 — native in-flight limit charges wire bytes; v5 batches of tiny values decode to ≈ 10× that  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public JIRA, project CASSANDRA. Not a security@ case: with
  `PasswordAuthenticator` + `CassandraAuthorizer` on, the trigger needs a login role (pre-auth refuted 3/3,
  `stage3b-client-trigger/R13.md` "3-b confirm").
- **Built from:** `paper/upstream-report/drafts/BRIEF-public-1b.md`, `BRIEF.md`; `paper/upstream-report/README.md` (§2,
  §3), `security-policies.md`; `experiments/OOM-exp/cassandra/cases/_INDEX.md` (row "(R13, retry of B14)");
  case file `experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion.md`
  (§1 B14 context, §2 design, §3 runs, §4 verdict); B14's case file only as quoted in R13 §1 (R13 reuses no B14 run as
  evidence); `stage3-jira-check/R13.md`; `stage3b-client-trigger/R13.md`; `experiments/OOM-exp/cassandra/default-heap/README.md`
  and `paper/TODO-ATC27.md` A17 (shipped heap); source checked in `systems/cassandra/source` (5.0.9).

### Vetting (BRIEF-public-1b step 1)

| Criterion | Finding | Evidence |
|---|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment`, frozen row O1; V1–V7 all met. Test P at 2 GiB heap OOM **3/3** (+25.0, +23.2, +25.3 s); matched control C′ (same 15.78 MB body as 64 blobs, same admission/decode/rejection, in-flight counter at its cap throughout) **0/3**; intervention (in-flight 16 MiB) **0/3**. Login-role confirm: **3/3** (+ 1/1 with 5 source addresses). | case file §3.4 V-table, §4; `stage3b-client-trigger/R13.md` Runs table |
| **N. Novelty** | stage 3-a **`new`** by owner ruling 2026-11-23 (first filed `known-fixed (not in 5.0.9)`, partial). Re-read: **CASSANDRA-20166** (Fixed 6.0 only) is the closest — same holder (per-value `ByteBuffer` in prepared batch decode), framed as allocation cost; its fix drops the wrapper but keeps one `byte[]` per value and the wire-byte charge, so it reduces (≈ halves per-value heap, by the 3-a estimate) but does not bound the expansion and does not touch the accounting. Not the same defect, but close enough that developers may treat this as "mostly addressed in 6.0". 20052 (message size), 8518/15013 (the limit itself), 7402 (no request-heap metric), 19959 (generic list) are related only. | `stage3-jira-check/R13.md` "Owner ruling", "Closest issues", "Reason" |
| **P. Privilege** | **login role with no grants** (any authenticated role; random statement ids, no schema, no prepared statement), **confirmed** 3/3 at 2 GiB with `PasswordAuthenticator` + `CassandraAuthorizer`. Needs ≥ 5 source addresses at 2 GiB (per-IP limit heap/40 = 3 requests; 1 address: no OOM in 180 s, D-ip1). Pre-auth refuted: multi-frame messages are refused before auth (`CQLMessageHandler.java:537-547`). Under the shipped `AllowAllAuthenticator`, anyone who reaches the native port. | `stage3b-client-trigger/R13.md` "3-b confirm", label (updated) |
| **D. Documented bound** | **weak (bordering on none).** `native_transport_max_request_data_in_flight[_per_ip]` is **not in the shipped `conf/cassandra.yaml`**, not in `doc/` or `NEWS.txt`; `CHANGES.txt:2097` only says "Prevent client requests from blocking on executor task queue (CASSANDRA-15013)". The only in-tree description is the MBean comment "sets limits on number of concurrent requests in flights in number of bytes" (`StorageServiceMBean.java:681`). The memory-bound intent is implied by the name ("request data in flight") and by the default being sized as a heap fraction (`maxMemory()/10`, `/40`, `DatabaseDescriptor.java:651,656`), not stated. `batch_size_fail_threshold` (documented in yaml) runs only after decode, so it does not protect here either. | checked in source; `stage3-jira-check/R13.md` "Documented: no" |
| **F. Fix** | Only a **configuration** intervention was tested: `native_transport_max_request_data_in_flight: 16MiB` (one request at a time) → **0/3** at 2 GiB, response rate 0.25/s (N = 1 reference 0.23/s); on the control payload it cut throughput from 6.8/s to 0.49/s (ICp2-1, n = 1). No code fix was run. The code-fix ideas in the report (charge by decoded size / value count; decode values as slices) are mine, untested. | case file §2.8, §3.3, §3.4 |
| **H. Heap** | **Only below the shipped default.** OOM 3/3 at 2, 4 and 8 GiB (`MAX_HEAP_SIZE` set by hand); at 16 GiB OOM **1/3**, the other 2/3 sustained Full-GC service loss (STW ≥ 99 % over ≥ 180 s). **Never run at the shipped default** — on the 62 GiB test node `cassandra-env.sh` under G1 resolves **31,744 MiB** (TODO A17; case file §2.3). R13 is not in the A17 re-run list (`default-heap/README.md`). The login-role confirm ran at 2 GiB only. | case file §3.3, §3.4 (V7 row); `default-heap/README.md` |
| **B. By-design risk** | **medium-high.** (1) The only tested remedy is "configure the in-flight limit lower", which invites "works as designed, tune the setting" (even though that costs ≈ 14× throughput on ordinary large requests). (2) Cassandra's security model lists authenticated users' resource-exhaustive requests as a residual risk. (3) CASSANDRA-20166 already reduces the expansion in 6.0. (4) The setting is undocumented, so there is no written contract to point at. (5) Not shown at the shipped heap; aarch64 only; client and server on one node. In favour: the requests are ones the server rejects anyway (batch too large / unprepared), the payload is under every documented size limit, and the fix-side argument (the reserve is sized as a heap fraction but counts wire bytes) is simple. | above rows; `security-policies.md` §1 |

**Verdict: SECOND WAVE** — a clean, confirmed, `new` login-role OOM, but the bounding setting is undocumented (weak D),
the OOM is shown only at 2–8 GiB (not at the shipped 31,744 MiB), and the only tested remedy is a configuration change,
so the by-design risk is too high for the first public wave.

- **Claims to double-check before sending:**
  - 3/3, 0/3, 0/3, +23–25 s, 14 admitted × 14,736,433 B = 206,310,062 B ≤ 214,748,364 B, heap 2,035–2,041 MiB after Full
    GC, dump 93.7 % decoded-request objects: case file §3.3, §3.4, §4.
  - Login-role 3/3 (+ D-ip5 1/1), ≥ 5 addresses, D-ip1 survives: `stage3b-client-trigger/R13.md` Runs table.
  - Budget search 4 GiB 3/3, 8 GiB 3/3, 16 GiB 1/3 + 2/3 service loss: case file §3.4.
  - "≈ 72 B of heap per 5-byte value" is the stage-1 estimate (§2.1); the measured whole-request ratio is U/K ≈ 10 (§3.3).
    The report uses "≈ 10×".
  - Permalink lines checked in the local 5.0.9 tree; spot-check on GitHub at `cassandra-5.0.9`.
  - Component name `Messaging/Client`: confirm it exists in the CASSANDRA JIRA component list.
- **Open questions for the owner:**
  - **Heap (A17):** send only after a re-run at the shipped 31,744 MiB (with a login role)? At 16 GiB it already turned
    into Full-GC service loss in 2/3; at 31,744 MiB the outcome may be service loss rather than OOM. The draft says plainly
    that the heap was set by hand.
  - Platform: all runs on an 8-core aarch64 node, client and server on the same host. An x86 re-run would make the report
    more convincing (case file §4 "What a better design would add").
  - Should the report ask for the setting to be documented in `cassandra.yaml` as a second point, or keep it to the
    accounting gap?
  - Mentioning CASSANDRA-20166 up front invites "fixed in 6.0"; the draft states why it does not bound the expansion.
- **Attachments to prepare:** none (public JIRA; reproduction "on request").

---

**Project:** CASSANDRA
**Issue type:** Bug
**Component(s):** Messaging/Client
**Affects Version/s:** 5.0.9
**Priority (suggested):** Normal

**Summary:** Native transport in-flight limit counts wire bytes, but v5 batches of tiny bound values decode to ≈ 10× that on the heap, causing OOM

**Description**

`native_transport_max_request_data_in_flight` (default heap/10, per IP heap/40) appears intended to limit how much
request data the node holds, but it charges each request's wire body size, while `BatchMessage` decode copies every bound
value into its own `byte[]` plus `HeapByteBuffer`. For batches of many tiny values the decoded request is ≈ 10× its
charge, and nothing else bounds that, so a client with a login role and no grants can make the coordinator run out of heap.

*Environment:* single node, 8-core aarch64 Linux, 62 GiB RAM, OpenJDK 11, Cassandra 5.0.9 with the shipped
`cassandra.yaml`; every capacity setting at its shipped default. Heap set by hand to 2 GiB (G1); also 4, 8 and 16 GiB.
Not yet run at the shipped default heap for this machine (31,744 MiB).

*Reproduction:* 16 v5 connections from at least 5 source addresses, each looping one ≈ 15.8 MB LOGGED batch at a time:
55,000 prepared INSERTs with 52 one-byte or int values each (≈ 2.86 M values) over two partitions. At 2 GiB: OOM 3/3
within ≈ 25 s, during decode, before any batch-size check or write. The in-flight counter stays under its limit
(14 × 14.7 MB = 206 MB ≤ 215 MB) while the heap holds ≈ 2 GiB of decoded values (dump: 94 % `HeapByteBuffer`/`byte[1]`
and value lists). Matched control, same body size as 64 large blobs, counter at its cap throughout: 0/3, heap ≤ 110 MiB.
4 and 8 GiB: OOM 3/3; 16 GiB: OOM 1/3, back-to-back Full GCs in 2/3. With `PasswordAuthenticator` +
`CassandraAuthorizer`, a role without permissions using random statement ids: OOM 3/3 at 2 GiB.

*Root cause:*
- Charge = wire body bytes: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CQLMessageHandler.java#L605 ; defaults https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/DatabaseDescriptor.java#L651
- Decode on the event loop: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CQLMessageHandler.java#L390
- One buffer per value: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/messages/BatchMessage.java#L71 , https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CBUtil.java#L480
- Batch size checked only after decode and build: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/statements/BatchStatement.java#L439

*Suggested fix:* charge the reserve by an estimate of the decoded size (e.g. per bound value overhead), or decode values
as slices of the received buffer. Tested only as a workaround: in-flight limit 16 MiB (one request at a time) removed the
OOM 0/3, but cut throughput on ordinary large batches ≈ 14×. The setting is also missing from `cassandra.yaml`.

*Related:*
- CASSANDRA-20166 (6.0): removes the per-value `ByteBuffer`, keeps a `byte[]` per value and the wire-byte charge; reduces, does not bound.
- CASSANDRA-20052: 16 MiB message cap; this payload is below it.
- CASSANDRA-15013 / CASSANDRA-8518: introduced the in-flight byte limit; this is its unit.
- CASSANDRA-7402: no metric of request heap.

A reproduction program is available on request.
