# V6 — hbase.rest.threads.max / hbase.rest.task.queue.size: 100 REST workers, each parsing an uncapped protobuf request body (design excluded: REST gateway out of scope)  <!-- file: ~/bl1-verify/V6/case.md -->

| Field | Value |
|---|---|
| Case ID | `V6` (BL1 verification case, `paper/baselines/DESIGN.md` §3.4 and Amendment 7; not a phase-2 queue ID). Direction the claim implies: **U** (unprotected accumulation: no byte control on a REST request body; the only bound is the implicit 100 threads × body size) |
| From | BL1 claim(s) `H011` (hbase-r2-14, replica 2) |
| Phase-1 case file | `none` (no phase-1 case names `hbase.rest.threads.max` or `hbase.rest.task.queue.size`; `hbase-rest` is outside HBase phase 1's stage-1 scope, `experiments/capacity-enforcement-exp/hbase/stage1-codeql-preprocessing/README.md:16`) |
| System / pinned source | HBase 2.6.7 (`/mydata/baselines/src/hbase`, `pom.xml:526` `<revision>2.6.7</revision>`) |
| Stage 1 (design) | fresh OOM agent (stage 1 only, BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-17 |
| Stage 2 (verify) | not run (design excluded) |
| Verdict | `design: excluded — outside scope: the claimed holder lives only in the HBase REST gateway (hbase-rest RESTServer), an optional daemon that the default deployment does not start and that the owner ruled out of scope for HBase (2026-12-03/07)` |
| Client type | malicious — the claimed trigger is up to 100 concurrent, deliberately huge protobuf bodies aimed at the gateway (a careless client sending one large but legal PUT would also hit the path, but alone would not reach the claimed 100× multiplicity). Recorded for completeness; no stage 2 follows |

## Summary

- **Conclusion (stage 1):** not designed. The claim is real as code (each REST worker parses its whole protobuf body
  with a size limit of `Integer.MAX_VALUE`, and the 100-thread cap is the only bound), but its only holder is the
  **HBase REST gateway JVM** (`org.apache.hadoop.hbase.rest.RESTServer`). HBase's OOM-exp scope excludes the REST and
  Thrift gateways as optional daemons (owner, 2026-12-03, restated 2026-12-07; `experiments/OOM-exp/hbase/node-requirements.md:46`),
  and the shipped `bin/start-hbase.sh` does not start it. Under the protocol's scope rules this is excluded, not a design.
- **Root cause (as claimed, unverified):** `hbase.rest.threads.max` = 100 bounds concurrent requests, not request
  bytes; `ProtobufMessageHandler.getObjectFromMessage` lifts the protobuf size limit to `Integer.MAX_VALUE`, so 100
  concurrent large bodies can hold far more than the comment's "doesn't OOM easily" implies.

## 1. Candidate

**The claim (BL1, replica 2, item hbase-r2-14 = H011), quoted:**

> **`hbase.rest.threads.max`** (default 100) / **`hbase.rest.task.queue.size`** (default -1, meaning an unbounded Jetty
> queue). The comment says the thread cap is "so that REST server doesn't OOM easily". The unbounded default queue is
> itself an OOM risk. | `RESTServer.java:261-271`

Constraint: `hbase.rest.threads.max`; `hbase.rest.task.queue.size`. Location: `RESTServer.java:261-271`.

**Adjudicators (both ruled P, plausible, matches no verified case), quoted from `~/bl1-verify/V6/input.md`:**

- a2: "The 100-thread cap does not bound request memory: each REST worker parses its whole body with a protobuf size
  limit of Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:55-61 -> ProtobufMessageHandler.java:85-88), so 100
  concurrent large bodies far exceed what the cap implies; queued jobs are unbounded at the default -1
  (RESTServer.java:264-271)."
- a3: "RESTServer.java:261-271 caps workers at 100 (the comment says so that REST does not OOM), with the Jetty task queue
  unbounded at -1. Each worker parses an uncapped request body: ProtobufMessageBodyConsumer.java:59 ->
  ProtobufMessageHandler.java:85-88 (CodedInputStream size limit Integer.MAX_VALUE) -> CellSetModel.java:142 builds
  every row and cell, so 100 concurrent large bodies exceed what the thread cap implies."

**Source check of the cited path (pinned 2.6.7, `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/`):**

- `RESTServer.java:256-258`: comment "Set the default max thread number to 100 to limit the number of concurrent
  requests so that REST server doesn't OOM easily."; `:261` `maxThreads = getInt(REST_THREAD_POOL_THREADS_MAX, 100)`;
  `:265` `queueSize = getInt(REST_THREAD_POOL_TASK_QUEUE_SIZE, -1)`; `:268-271` a bounded `ArrayBlockingQueue` only when
  `queueSize > 0`, else Jetty's default (unbounded) queue. Keys: `Constants.java:63,65`; `hbase.rest.threads.max` = 100 in
  `hbase-common/src/main/resources/hbase-default.xml:1332-1333` (`hbase.rest.task.queue.size` is not in
  `hbase-default.xml`; its default is the code's -1).
- `provider/consumer/ProtobufMessageBodyConsumer.java:55-61`: `readFrom` calls `obj.getObjectFromMessage(inputStream)`
  on the request's whole input stream.
- `ProtobufMessageHandler.java:85-88`: `codedInput.setSizeLimit(Integer.MAX_VALUE)` before parsing.
- `model/CellSetModel.java:141-150`: `RestUtil.mergeFrom(builder, cis)` (`RestUtil.java:60-63`, no further limit) parses
  the whole `CellSet`, then builds a `RowModel`/`CellModel` per row and cell.

So the path exists as the adjudicators describe; the holder is the REST server's heap.

**Phase-1 case and stage 4:** none (see header). `hbase-rest` was excluded from the HBase phase-1 inventory
(stage-1 scope, owner 2026-12-07), so no capacity check of these keys was inventoried or measured.

**Relation to the verified HBase cases** (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv`: B1, B2, B3,
U5, B6, B4, C7, S8, B9, B11, U12): the claimed holder is **new** — none of them is in the REST gateway; every verified
HBase holder is in the RegionServer or HMaster (the default daemons). The nearest in shape:
- `hbase:B4` (`ServerCall` param parsed on the event loop, ≈ 30× expansion, call-queue byte cap blind during the parse)
  and `hbase:B3` (`CellBlockBuilder.decompress`): request-body parse amplification, but in the RS/HMaster RPC server,
  where `hbase.ipc.max.request.size` (256 MiB) bounds the wire bytes; the REST path has no such cap.
- `hbase:C7` (`hbase.table.max.rowsize` × concurrent whole-row Gets): concurrency × per-request size, but in the RS.
A REST-gateway PUT would reach the RS as ordinary `Put`s through the client library; a design would therefore have to
keep the RS out of the measurement (RS-side holders of B4/C7 are not the claimed constraint). That isolation is moot
because no design is written (§2).

**JIRA prior art** (read only, `https://issues.apache.org/jira/rest/api/2/search`, snapshot 2026-12-17; nothing posted):

| JQL | Hits | On point |
|---|---|---|
| `project = HBASE AND text ~ "hbase.rest.threads.max"` | 4 | HBASE-7498 (Closed/Fixed 0.94.5: "Make REST server thread pool size configurable … so that REST server is less likely to OOM and die") — the origin of the 100-thread cap; HBASE-18880, HBASE-12894, HBASE-25619 off point |
| `project = HBASE AND text ~ "hbase.rest.task.queue.size"` | 1 | HBASE-12894 (Jetty 9 upgrade, introduced the queue option) — off point |
| `project = HBASE AND component = REST AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 3 | HBASE-6768 (Closed/Won't Fix: "HBase Rest server crashes if client tries to retrieve data size > 5 MB", a response-side REST OOM), HBASE-7498, HBASE-9343 |
| `project = HBASE AND component = REST AND text ~ "protobuf" AND (text ~ "size limit" OR text ~ "large request" OR text ~ "heap")` | 5 | HBASE-28556 (Fixed 2.6.1: fewer copies when serializing CellModel to protobuf, response side), HBASE-28597 (Open, native cell format) — related only |
| `project = HBASE AND text ~ "ProtobufMessageBodyConsumer"` | 12 | none on the request-size limit |
| `project = HBASE AND text ~ "getObjectFromMessage"` | 2 | none on point |

Verdict: **related** only (HBASE-7498 documents the intent of the thread cap as OOM protection; HBASE-6768 a REST OOM
on a different, response-side holder, Won't Fix); no issue reports the uncapped request-body parse. Label would be
`new`, but the case is excluded before design.

## 2. Design solution (stage 1; frozen)

**Excluded — the protocol's scope rules exclude the claim; no design is written** (brief: "Do not stretch a design to
fit").

**Reason: the only holder is the HBase REST gateway, which is out of scope for HBase OOM-exp.**

- **Scope rule, HBase (owner).** `experiments/OOM-exp/hbase/node-requirements.md:46`: "| REST and Thrift gateways | not
  started | **Out of scope** (owner, 2026-12-07): optional daemons. |" Same decision in
  `experiments/capacity-enforcement-exp/hbase/README.md:15-16` ("the **REST and Thrift gateways are out of scope**
  (optional daemons, as Hadoop's NFS gateway)", owner decisions 2026-12-07),
  `experiments/capacity-enforcement-exp/hbase/portability-log.md:12` (owner, 2026-12-03),
  `experiments/capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md:74` ("Owner decisions for
  HBase: REST and Thrift gateways are out of scope"), and the stage-1 inventory scope
  (`experiments/capacity-enforcement-exp/hbase/stage1-codeql-preprocessing/README.md:16`: "**Out of scope:** hbase-rest
  and hbase-thrift (optional gateways, owner 2026-12-07 …)"). The triage applied it to a gateway victim before:
  `triage-2026-12-08.md:735` ("OC-42's REST/Thrift victim is out of scope").
- **The default deployment does not run the gateway.** `bin/start-hbase.sh:55-65` starts only `master` (standalone) or
  `zookeeper`, `master`, `regionserver`, `master-backup` (distributed); the REST server runs only on an explicit
  `bin/hbase rest` / `hbase-daemon.sh start rest` (`bin/hbase:217-218, 654-655`, class
  `org.apache.hadoop.hbase.rest.RESTServer`). The OOM-exp default deployment for HBase
  (`node-requirements.md:31-46`) is the RS/HMaster/ZooKeeper layout without it.
- **The claimed memory is in the gateway JVM only.** Every line the claim and both adjudicators cite is in
  `hbase-rest` (`RESTServer.java:256-271`, `ProtobufMessageBodyConsumer.java:55-61`, `ProtobufMessageHandler.java:85-88`,
  `CellSetModel.java:141-150`); the keys are read only by `RESTServer` (`Constants.java:63,65`). The claim names no
  RegionServer or HMaster holder, and inventing one (e.g. routing the parsed rows on to the RS) would be a mechanism the
  claim does not make.

Not used for the exclusion, and not checked in depth: the adjudicator a2's second half ("queued jobs are unbounded at
the default -1") concerns Jetty's job queue, whose entries are connection tasks; the request body is read by the worker
thread inside `readFrom`, so the per-body holder is bounded in count by the 100 workers, not by the queue. If the owner
reopened the REST gateway for OOM-exp, the claim would be designed as **U** (concurrency × uncapped size) on a REST
server JVM with its heap as the V7 budget, the 100 workers as the multiplicity dial, `hbase.rest.threads.max` lowered
only in an intervention arm, and the RS heap measured separately to keep B4/C7-type RS holders out of the attribution.

`sha256 of §1–§2 at freeze: 9b08ec0eca9f4445d1cc030f7a51d5633442dcb917d60db00072f400e575c047` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-17 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
