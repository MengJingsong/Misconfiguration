# hadoop U31 — IPC Responder keeps each kept-open connection's last written response (`RpcCall.rv`); NameNode heap OOM  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** added the Kerberos-by-code sentence and a "confirm with one connection and a heap
  dump" paragraph (no code; the stock client cannot trigger it because it reads at once; the single-connection form is
  derived from the runs' heap dumps, not run alone). Settled as suggested: opens with the regression; wording fits both
  labels; new issue linking HADOOP-8986 and HDFS-13665; "about 2 s" kept; no stock-client claim; other daemons kept as
  code-only. Account line waits on the JIRA real-name decision (`FIRST-WAVE.md`). On the day of sending: check the
  affected-version list, re-check trunk, convert to JIRA markup.

- **Channel and address / JIRA project:** public JIRA, project **HADOOP** (Hadoop Common), component `ipc`. Not
  `security@`: under Kerberos the trigger needs a real principal (by code, see P), so the "holds with security on **and**
  needs no credentials" stop rule does not apply.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`, `paper/upstream-report/README.md`,
  `security-policies.md`; `experiments/OOM-exp/hadoop/cases/_INDEX.md` row `(U31,`; case file
  `experiments/OOM-exp/hadoop/cases/Server.Responder.writeSelector--written-response-proto-kept-per-open-connection/Server.Responder.writeSelector--written-response-proto-kept-per-open-connection.md`
  (Summary, §3.1–§3.11, §4) and `amendments.md` (A2, A6); `experiments/OOM-exp/hadoop/stage3-jira-check/U31.md` and its
  `U31/HADOOP-8986.json`, `U31/HDFS-13665.json`; `experiments/OOM-exp/hadoop/stage3b-client-trigger/U31.md`. There is **no**
  `stage3-jira-check/U31-incidents.md` and **no** `kerberos/U31/` folder. Source lines checked in `systems/hadoop/source`
  (`rel/release-3.4.2`): `Server.java` 1175, 1208–1211, 1262, 1322–1325, 1810, 1875–1876, 1898–1901, 1827–1839 (`doPurge`),
  4088–4091, 4130–4138; `core-default.xml` 2385–2391, 2516–2522, 2560–2566, 3847–3855; `hdfs-default.xml` 484–490.

### Step 1 — vetting

| Criterion | Finding | Evidence |
|---|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment`; V1–V7 met. T-def 3/3 at the JVM-default 30.0 GiB heap (first `OutOfMemoryError: GC overhead limit exceeded` in IPC handlers, caught, process up) at k = 3,209 / 3,212 / 3,209 kept-open connections, 867–890 s after start; ladder 8 GiB k = 847, 2 GiB k = 209; controls CB (2,246 connections) 0/3, CA (closed after the answer, 3,950 connections) 0/3 | case §3.3–§3.5, §4; `_INDEX.md` row |
| **N. Novelty** | **Not `new`.** 3-a label `known-fixed (incomplete) (exact: HADOOP-8986)` (on the merits 3-a says `regression`, owner flag 1). **What HADOOP-8986 covered:** after the last byte of a partially written response, the Responder nulls the serialized buffer (`call.rpcResponse = null`, `Server.java:1875-1876`); in 2012 that buffer was the call's only reference to the response, so the fix freed all of it. **What it misses:** it never detaches the `RpcCall` from the write-selector key (`register(writeSelector, OP_WRITE, call)`, `:1901`; after the write only `interestOps(0)`, `:1810`), i.e. exactly the "call object is never removed from the SelectionKey" the issue names. Since HDFS-13665 (3.3.0; backported to 2.10.0, 3.1.3, 3.2.1) every `RpcCall` holds the response object in `rv` (`:1175`, set `:1210` via `:1262`, read `:1322-1325`, never cleared), so the still-attached call again keeps the whole response tree (≈ 2.6 × the serialized bytes). No open issue, no report of the return (q1–q32); trunk, branch-3.4 and branch-3.5 unchanged. **Reopen or new?** HADOOP-8986 is **Closed** (fix versions 2.0.3-alpha / 0.23.5, released; no activity since 2014); Apache Hadoop does not reopen issues whose fix has shipped, and the defect returned through a different change. **Recommend a new issue** linked to HADOOP-8986 ("relates to" / regression) and HDFS-13665 ("is caused by"); no comment on the closed issue needed. | `stage3-jira-check/U31.md` (Label, Reason, owner flags 1–3, "Upstream after 3.4.2"); `U31/HADOOP-8986.json` (Closed / Fixed), `U31/HDFS-13665.json` (Resolved / Fixed 3.3.0) |
| **P. Privilege** | **any user name** under `simple` (claimed non-superuser name + READ on one legal ≈ 10,000-block file, its own or, under the default umask, anyone's), alone. **Run** under `simple` only (stage 2 as `attacker`; 3-b is analysis only). **Kerberos: by code, not run** — any authenticated principal, no grant: the Responder path is the same after SASL; with the default `hadoop.rpc.protection` = `authentication` responses are not wrapped, and with `integrity`/`privacy` `wrapWithSasl` (`Server.java:3641ff`) rewrites only `rpcResponse`, `rv` stays; secure mode's block tokens make each located block larger (larger tree per connection, not measured). No unauthenticated path: WebHDFS answers through Jetty and never reaches the Responder. | `stage3b-client-trigger/U31.md` (label, "`simple` auth vs Kerberos", "Lower level") |
| **D. Documented bound** | **None** (at most weak). No setting claims to bound this memory. Closest: `ipc.server.purge.interval` "Define how often calls are cleaned up in the server" (`core-default.xml:2560-2566`) — but `doPurge` (`Server.java:1827-1839`) only acts on calls still in the response queue, which is empty here; `ipc.server.max.connections` (`:3847-3855`) is documented for file descriptors and defaults to 0 = no limit; `ipc.client.idlethreshold` 4,000 (`:2385-2391`) only starts idle scans above 4,000 connections; `ipc.server.max.response.size` (`:2516-2522`) only resets the handler buffer / logs. **Fails the 1b criterion** ("a documented setting claims to bound the memory"); the report's claim is instead "a fixed leak is back". | `stage3-jira-check/U31.md` "Documented: no"; source lines checked |
| **F. Fix** | I1, one added line `call.rv = null` after the last byte (next to `:1876`): 0/3 OOM at 3,950 kept-open connections (23 % above T-def's k), 0 trees, live heap = baseline + ≤ 2 MiB, all 7,900 responses delivered whole. Note 6: `key.attach(null)` after `interestOps(0)` would also free the ≈ 1.5 kB `RpcCall` shell per connection (not tested). | case §3.6, §4 note 6 |
| **H. Heap** | OOM **at the shipped default** (JVM-default 30.0 GiB on a 125 GiB node, no `HADOOP_HEAPSIZE_MAX`), 3/3; also at 8 and 2 GiB. Condition: the single-call shape needs ≈ 3,210 sockets; NameNode ran with `nofile` 65,536 (`prlimit`, A2). At the OS-default 1,024 a batched-listing variant (TB, 1 supporting run) reached the default-heap OOM with ≤ 34 sockets. | case §3.1, §3.3, §3.11; A2; 3-b "File descriptors" |
| **B. By-design risk** | **Low.** The same holder was accepted and fixed as a bug in HADOOP-8986; the fix is one line with no lost work (I1); nothing documents the retention. Residual risk (medium for this part): reviewers may say "≈ 3,200 slow-reading, kept-open connections from one user is abuse; set `ipc.server.max.connections` / use FairCallQueue", and the verdict rests on a raw-socket client that reads late (stock client on loopback retained on 75/300 connections, ST, supporting; on a real network not run). | case §3.9–§3.10, §4 note 3; 3-b "3-b confirm" |

**Verdict: SECOND WAVE** — a strong, cheap-to-confirm bug (regression of a fixed leak, OOM at the shipped default heap,
one-line fix tested), but it is not `new` and no documented setting claims to bound the memory, so it fails two of the 1b
first-wave criteria; the owner may still promote it, since it is likely the quickest of the Hadoop cases to be acknowledged.

### Claims to double-check before sending

- "Affects 3.3.0 and later, and 2.10.0 / 3.1.3 / 3.2.1": `stage3-jira-check/U31.md` (HDFS-13665 row, "Why `regression`").
- k = 3,209 / 3,212 / 3,209, 867–890 s, 7.28 MiB per connection, 2,960,215 B per answer: case §3.2, §3.3.
- Probe (other user) timed out from ≈ 5 min before the OOM; DataNode declared dead in 2 of 3 runs: case §3.3 "Service".
- Controls and I1 counts: case §3.4–§3.6.
- Machine: 32 cores, 125 GiB, OpenJDK 1.8.0_514 (case §3.1; the `_INDEX.md` row does not state the core count).
- Kerberos statement is code reading only (3-b); say so if asked.

### Open questions for the owner

1. **Template deviation:** the 1b first sentence ("`<setting>` is documented to limit …") does not fit — no setting
   documents a bound. The draft opens with the regression instead. OK?
2. **`regression` vs `known-fixed (incomplete)`** (3-a owner flag 1) — the report text says "regression of HADOOP-8986,
   introduced by HDFS-13665", which is accurate under either label; the paper label is the owner's call.
3. **New issue vs comment on HADOOP-8986:** recommended new issue with links (above). Commenting on a closed 2012 issue is
   unlikely to be seen.
4. **Reproduction detail:** the draft says the client "starts reading each answer about 2 s after the server starts
   writing it". This is an authenticated-user case (any user name / any principal), so the public-JIRA "no exploit detail
   for no-credential triggers" rule does not strictly apply, but you may want it vaguer ("reads slowly").
5. **ST-net (stock client across a real network)** recommended by 3-b but not run; the report does not claim the stock
   client triggers it, only that a client which drains later than the handler writes does.
6. **Other daemons** (RM, NodeManager, JournalNode, JobHistory share `Server.Responder`): code-only note, mentioned in one
   clause; drop if you prefer only measured claims.

### Attachments to prepare

None (public report; reproduction "on request": `harness/KeepConn.java` and the driver from the case folder, if asked).

---

**Project:** HADOOP (Hadoop Common)
**Issue type:** Bug
**Component(s):** ipc
**Affects Version/s:** 3.4.2 (code unchanged on trunk; the retention exists since 3.3.0, 3.2.1, 3.1.3, 2.10.0)
**Suggested Priority:** Major

**Summary:** IPC Server keeps the whole response object (`RpcCall.rv`) of each connection's last partially written call after it is sent; many open connections exhaust the NameNode heap

**Description:**

HADOOP-8986 fixed the IPC `Server$Call` that stays attached to the Responder's write-selector key after a partial write by
clearing `call.rpcResponse` once the last byte is sent. Since HDFS-13665 the call also holds the response object in `rv`,
which is never cleared, so the attached call again keeps the whole response for the life of the connection. Open
connections are not limited by default, so a client with any user name can make the NameNode run out of heap.

*Environment:* Hadoop 3.4.2, one NameNode and one DataNode on a 32-core, 125 GiB Linux node, OpenJDK 8, `simple`
authentication; every capacity setting at its shipped default (`ipc.server.max.connections` 0, `ipc.client.idlethreshold`
4000, `dfs.namenode.fs-limits.max-blocks-per-file` 10000); NameNode at the JVM-default heap (30.0 GiB); NameNode open-file
limit 65,536.

*Reproduction:* one non-superuser opens ordinary RPC connections and on each calls `getBlockLocations` on a legal
10,000-block file it can read (2.96 MB per answer), starts reading each answer about 2 s after the server begins writing it,
reads it in full, and keeps the connection open and idle (32 connections in flight). Each kept connection retains 7.28 MiB
of heap (heap dumps: reachable only via the key's attachment → `RpcCall.rv`). After
≈ 3,210 connections (3,209 / 3,212 / 3,209; 867–890 s) the IPC handlers fail with `OutOfMemoryError: GC overhead limit
exceeded` (3/3). Other users' calls timed out from about 5 minutes before the OOM until the end of the run, and in 2 of 3
runs the DataNode was declared dead. At 8 GiB / 2 GiB heaps the OOM comes at 847 / 209 connections. Controls: 2,246 kept
connections (0/3 OOM, heap flat) and 3,950 connections each closed after its answer (0/3).

*Root cause (rel/release-3.4.2, `Server.java`):*
- partial write registers the call as the key's attachment: [L1901](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1901)
- after the last byte only `rpcResponse` is cleared: [L1875-L1876](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1875-L1876); the key stays registered with `interestOps(0)`: [L1810](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1810)
- `rv` field and its only setter (called for every call): [L1175](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1175), [L1208-L1211](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1208-L1211), [L1262](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1262)

The same code serves the other Hadoop IPC daemons (not tested). Under Kerberos the path is the same for any
authenticated principal that can read one large file (by code, not run).

*Suggested fix:* also clear `call.rv` (`call.rv = null`) next to `call.rpcResponse = null`. With that one-line change:
3,950 kept-open connections, no retained responses, heap at baseline, all 7,900 responses delivered, no OOM (3/3).

*Related issues:*
- HADOOP-8986 (fixed 2.0.3-alpha): same holder; its fix covers only the serialized buffer, the defect returned via `rv`.
- HDFS-13665 (3.3.0): introduced `rv` (moved serialization into `doResponse`) without a matching release.
- HADOOP-18389 (open): calls queued unsent per connection; here the queue is empty and the response fully sent.

*Confirming it without a load test:* on one connection, call `getBlockLocations` on a 10,000-block file (≈ 3 MB answer)
from a client that does not read its socket for about 2 s, so the Responder's first write is partial, then read the
answer in full and keep the connection open and idle. A heap dump (`jmap -dump:live`) of the NameNode then shows the
answer object reachable only from the connection's `SelectionKey` attachment → `RpcCall.rv`. This is the retention path
our heap dumps showed in every kept connection of the runs above; the single-connection form was not run on its own.
The load-test program is available on request.
