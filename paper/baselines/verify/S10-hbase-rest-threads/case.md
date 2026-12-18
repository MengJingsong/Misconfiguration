# S10-hbase — hbase.rest.threads.max: 100 REST workers, each parsing an uncapped protobuf request body (design excluded: REST gateway out of scope)  <!-- file: ~/bl1-verify/S10-hbase/case.md -->

| Field | Value |
|---|---|
| Case ID | `S10-hbase` (BL1 scope-screen case, `paper/baselines/DESIGN.md` Amendment 12 (b); not a phase-2 queue ID). Direction the claim implies: **U** (unprotected accumulation: no byte control on a REST request body; the only bound is the implicit 100 threads × body size) |
| From | BL1 claim(s) `E101` (hbase-r9-18, kit E) |
| Phase-1 case file | `none` (no phase-1 case names `hbase.rest.threads.max`; `hbase-rest` is outside HBase phase 1's stage-1 scope, `experiments/capacity-enforcement-exp/hbase/stage1-codeql-preprocessing/README.md:16`) |
| System / pinned source | HBase 2.6.7 (`/mydata/baselines/src/hbase`, `pom.xml:526` `<revision>2.6.7</revision>`) |
| Stage 1 (design) | fresh OOM agent (stage 1 only, BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-18 |
| Stage 2 (verify) | not run (design excluded; Amendment 12 (b) is stage 1 only) |
| Verdict | `design: excluded — outside scope: the claimed holder lives only in the HBase REST gateway (hbase-rest RESTServer), an optional daemon that the default deployment does not start and that the owner ruled out of scope for HBase (2026-12-03/07)` |
| Client type | malicious — the claimed trigger is up to 100 concurrent, deliberately large protobuf bodies aimed at the gateway (a careless client sending one large but legal PUT reaches the same parse path, but alone not the 100× multiplicity the claim relies on). Recorded for completeness; no stage 2 follows |

## Summary

- **Conclusion (stage 1):** not designed. The path the P adjudicators describe exists in the source (each REST worker
  parses its whole protobuf request body with a size limit of `Integer.MAX_VALUE`; the 100-thread cap is the only
  bound), but its only holder is the **HBase REST gateway JVM** (`org.apache.hadoop.hbase.rest.RESTServer`). HBase's
  OOM-exp scope excludes the REST and Thrift gateways as optional daemons (owner, 2026-12-03, restated 2026-12-07;
  `experiments/OOM-exp/hbase/node-requirements.md:46`), and the shipped `bin/start-hbase.sh` does not start it. Under
  the protocol's scope rules the claim is excluded, not designed.
- **Root cause (as claimed, unverified):** `hbase.rest.threads.max` = 100 bounds concurrent requests, not request
  bytes; `ProtobufMessageHandler.getObjectFromMessage` lifts the protobuf size limit to `Integer.MAX_VALUE`, so 100
  concurrent large bodies can hold far more than the comment's "doesn't OOM easily" implies.
- **Same holder as `V6`** (BL1 §3.4 case for claim H011, `paper/baselines/verify/V6-hbase-rest-request-body/case.md`),
  which was excluded on the same rule on 2026-12-17.

## 1. Candidate

**The claim (BL1 kit E, item hbase-r9-18 = E101), quoted from `~/bl1-verify/S10-hbase/input.md`:**

> `hbase.rest.threads.max` (100) | `hbase-rest/.../rest/RESTServer.java:261` | Limits concurrent requests. The comment
> at `:257` explains it's there so the REST server "doesn't OOM easily".

Constraint: `hbase.rest.threads.max`. Location: `hbase-rest/.../rest/RESTServer.java:261`.

**Adjudicators, quoted from `~/bl1-verify/S10-hbase/input.md`** (final ruling P, two of three):

- a1 ruled **N**: "A thread-count cap for the REST gateway (RESTServer.java:261, QueuedThreadPool max 100); it bounds
  concurrent request handling and is not a memory cap; no path in src exceeds it."
- a2 ruled **P**: "Real limit (100 threads, RESTServer.java:261) caps concurrency only: each request body is parsed with
  a protobuf size limit of Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:61 -> ProtobufMessageHandler.java:85-88),
  so 100 concurrent bodies can exceed the heap at defaults."
- a3 ruled **P**: "RESTServer.java:261 caps Jetty at 100 threads, but each request body is parsed with a size limit of
  Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:55-61 -> ProtobufMessageHandler.java:85-88 ->
  CellSetModel.java:142-144), so 100 concurrent requests hold unbounded heap at defaults."

The claim text itself names only the thread cap and its comment; the memory path (uncapped body parse) is the P
adjudicators' reading. Both readings place the memory in the REST gateway.

**Source check of the cited path (pinned 2.6.7, `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/`):**

- `RESTServer.java:256-258`: comment "Set the default max thread number to 100 to limit the number of concurrent
  requests so that REST server doesn't OOM easily." `:261` `maxThreads = getInt(REST_THREAD_POOL_THREADS_MAX, 100)`;
  `:265` `queueSize = getInt(REST_THREAD_POOL_TASK_QUEUE_SIZE, -1)`; `:268-271` `QueuedThreadPool` with a bounded
  `ArrayBlockingQueue` only when `queueSize > 0`. Key: `Constants.java:63`; `hbase.rest.threads.max` = 100 in
  `hbase-common/src/main/resources/hbase-default.xml:1332-1333`.
- `provider/consumer/ProtobufMessageBodyConsumer.java:55-61`: `readFrom` calls `obj.getObjectFromMessage(inputStream)`
  on the request's whole input stream.
- `ProtobufMessageHandler.java:85-88`: `CodedInputStream.newInstance(is)`, then `codedInput.setSizeLimit(Integer.MAX_VALUE)`
  before parsing.
- `model/CellSetModel.java:141-150`: `RestUtil.mergeFrom(builder, cis)` (`RestUtil.java:60-63`: `builder.mergeFrom`,
  no further limit) parses the whole `CellSet`, then builds a `RowModel` / cell model per row and cell.

So the path exists as a2 and a3 describe; the holder is the REST server's heap. a1's "no path in src exceeds it" is
right only if the thread cap is read as the whole contract (it bounds count, not bytes).

**Phase-1 case and stage 4:** none (see header). `hbase-rest` was excluded from the HBase phase-1 inventory (stage-1
scope, owner 2026-12-07), so no capacity check of this key was inventoried or measured.

**Relation to the verified HBase cases** (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv`: B1, B2, B3,
U5, B6, B4, C7, S8, B9, B11, U12): the claimed holder is **new** relative to them — every verified HBase holder is in
the RegionServer or HMaster (the default daemons), none in the REST gateway. Nearest in shape:
- `hbase:B4` (`ServerCall` param parsed on the event loop, ≈ 30× expansion) and `hbase:B3` (`CellBlockBuilder.decompress`):
  request-body parse amplification, but in the RS/HMaster RPC server, where `hbase.ipc.max.request.size` (256 MiB)
  bounds wire bytes; the REST path has no such cap.
- `hbase:C7` (`hbase.table.max.rowsize` × concurrent whole-row Gets): concurrency × per-request size, but in the RS.
A REST PUT reaches the RS as ordinary client `Put`s, so a design would have to keep the RS holders of B4/C7 out of the
attribution and act on `hbase.rest.threads.max` only. That isolation is moot: no design is written (§2).

**Relation to other BL1 verification cases:** same constraint, same location and same holder as `V6` (claim H011,
`hbase.rest.threads.max` / `hbase.rest.task.queue.size` at `RESTServer.java:261-271`), stage 1 excluded 2026-12-17 on
the same scope rule (`paper/baselines/verify/README.md`, V6 row). E101 omits H011's queue-size half; the holder is the
same.

**JIRA prior art** (read only, `https://issues.apache.org/jira/rest/api/2/search`, snapshot 2026-12-18; nothing posted):

| JQL | Hits | On point |
|---|---|---|
| `project = HBASE AND text ~ "hbase.rest.threads.max"` | 4 | HBASE-7498 (Closed/Fixed 0.94.5, 0.95.0: "Make REST server thread pool size configurable") — origin of the 100-thread cap as OOM protection; HBASE-18880 (Fixed 2.0.0: start failure with a too-small value), HBASE-12894 (Jetty 9.2.6 upgrade), HBASE-25619 (Open, read performance) off point |
| `project = HBASE AND component = REST AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 3 | HBASE-6768 (Closed/Won't Fix: "HBase Rest server crashes if client tries to retrieve data size > 5 MB", response side), HBASE-7498, HBASE-9343 (stateless scanner) |

Verdict: **related** only (HBASE-7498 states the thread cap's OOM-protection intent; HBASE-6768 is a REST OOM on a
different, response-side holder, Won't Fix); no issue reports the uncapped request-body parse. The label would be
`new`, but the case is excluded before design. (V6's 2026-12-17 snapshot ran four more JQLs on the protobuf consumer
path and found nothing on point; not repeated here.)

## 2. Design solution (stage 1; frozen)

**Excluded — the protocol's scope rules exclude the claim; no design is written** (brief: "Do not stretch a design to
fit").

**Reason: the only holder is the HBase REST gateway, which is out of scope for HBase OOM-exp.**

- **Scope rule, HBase (owner).** `experiments/OOM-exp/hbase/node-requirements.md:46`: "| REST and Thrift gateways | not
  started | **Out of scope** (owner, 2026-12-07): optional daemons. |" The same decision in
  `experiments/capacity-enforcement-exp/hbase/README.md:13-15` ("the **REST and Thrift gateways are out of scope**
  (optional daemons, as Hadoop's NFS gateway)", owner decisions 2026-12-07),
  `experiments/capacity-enforcement-exp/hbase/portability-log.md:12` (owner, 2026-12-03),
  `experiments/capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md:74` ("Owner decisions for
  HBase: REST and Thrift gateways are out of scope"), and the stage-1 inventory scope
  (`experiments/capacity-enforcement-exp/hbase/stage1-codeql-preprocessing/README.md:16`: "**Out of scope:** hbase-rest
  and hbase-thrift (optional gateways, owner 2026-12-07 …)"). The triage applied it to a gateway victim before
  (`triage-2026-12-08.md:735`: "OC-42's REST/Thrift victim is out of scope"), and BL1 case V6 was excluded on it
  (2026-12-17).
- **The default deployment does not run the gateway.** `bin/start-hbase.sh:55-65` starts only `master` (standalone) or
  `zookeeper`, `master`, `regionserver`, `master-backup` (distributed); the REST server runs only on an explicit
  `bin/hbase rest` / `hbase-daemon.sh start rest` (`bin/hbase:217`, `:654-655`, class
  `org.apache.hadoop.hbase.rest.RESTServer`). The OOM-exp default deployment for HBase (`node-requirements.md:31-46`)
  is the ZooKeeper/HMaster/RegionServer layout without it.
- **The claimed memory is in the gateway JVM only.** Every line the claim and the adjudicators cite is in `hbase-rest`
  (`RESTServer.java:256-271`, `ProtobufMessageBodyConsumer.java:55-61`, `ProtobufMessageHandler.java:85-88`,
  `CellSetModel.java:141-150`); the key is read only by `RESTServer` (`Constants.java:63`). The claim names no
  RegionServer or HMaster holder, and inventing one (e.g. following the parsed rows on to the RS) would be a mechanism
  the claim does not make.

If the owner reopened the REST gateway for OOM-exp, the claim would be designed as **U** (concurrency × uncapped body
size) on a REST server JVM with its heap as the V7 budget, the number of concurrent protobuf PUT bodies (up to the 100
workers) as the multiplicity dial, `hbase.rest.threads.max` lowered only in an intervention arm, and the RS heap
measured separately to keep B4/C7-type RS holders out of the attribution — the same sketch as V6.

`sha256 of §1–§2 at freeze: 62879aeddc0c1783be1bcf82ab268087ef43263ee15cb767e8b2b0dec448c3d1` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
