# S09-hbase — hbase.rest.task.queue.size / hbase.rest.threads.max: unbounded default Jetty task queue behind 100 REST workers (design excluded: REST gateway out of scope)  <!-- file: ~/bl1-verify/S09-hbase/case.md -->

| Field | Value |
|---|---|
| Case ID | `S09-hbase` (BL1 scope-screen case, `paper/baselines/DESIGN.md` §9 Amendment 12 (b); not a phase-2 queue ID). Direction the claim implies: **U** (unprotected configuration: the task-queue bound ships disabled, `-1`; the only bound on request memory is the implicit 100 workers × body size) |
| From | BL1 claim(s) `E077` (hbase-r8-15, kit E) |
| Phase-1 case file | `none` (no phase-1 case names `hbase.rest.task.queue.size` or `hbase.rest.threads.max`; `hbase-rest` is outside HBase phase 1's stage-1 scope, `experiments/capacity-enforcement-exp/hbase/stage1-codeql-preprocessing/README.md:16`) |
| System / pinned source | HBase 2.6.7 (`/mydata/baselines/src/hbase`, `pom.xml:526` `<revision>2.6.7</revision>`) |
| Stage 1 (design) | fresh OOM agent (stage 1 only, BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-18 |
| Stage 2 (verify) | not run (design excluded) |
| Verdict | `design: excluded — outside scope: the claimed holder lives only in the HBase REST gateway (hbase-rest RESTServer), an optional daemon that the default deployment does not start and that the owner ruled out of scope for HBase (2026-12-03, restated 2026-12-07)` |
| Client type | malicious — the claimed trigger is deliberate volume aimed at the gateway (a request backlog beyond 100 workers, or 100 concurrent huge protobuf bodies); a careless client with one large but legal PUT hits the path but not the claimed multiplicity. Recorded for completeness; no stage 2 follows |

## Summary

- **Conclusion (stage 1):** not designed. The cited code is real: `RESTServer` caps the Jetty pool at 100 threads "so
  that REST server doesn't OOM easily" and uses Jetty's default (unbounded) job queue unless
  `hbase.rest.task.queue.size` > 0, which it is not by default (`-1`). But every line of the claim is in the **HBase
  REST gateway JVM**, which HBase's OOM-exp scope excludes as an optional daemon (owner, 2026-12-03 / 2026-12-07;
  `experiments/OOM-exp/hbase/node-requirements.md:46`) and which `bin/start-hbase.sh` never starts. Excluded by the
  protocol's own scope rules, not by a run.
- **Root cause (as claimed, unverified):** the thread cap bounds concurrency, not bytes; the queue behind it ships
  unbounded; and (adjudicators a2/a3) each worker parses its whole protobuf body with a size limit of `Integer.MAX_VALUE`.

## 1. Candidate

**The claim (BL1, kit E, item hbase-r8-15 = E077), quoted from `~/bl1-verify/S09-hbase/input.md`:**

> **15. REST server thread pool** - **Constraint:** maximum 100 threads by default, with the comment "so that REST
> server doesn't OOM easily". The task queue is unbounded unless `REST_THREAD_POOL_TASK_QUEUE_SIZE` is > 0. - **Code:**
> `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/RESTServer.java:256-268`.

Constraint: `REST_THREAD_POOL_TASK_QUEUE_SIZE` (= `hbase.rest.task.queue.size`). Location: `RESTServer.java:256-268`.

**Adjudicators** (paths and evidence as given in `input.md`; two P, one N):

- a1 — **N**: "Thread caps for the REST/Thrift gateways (RESTServer.java:261-271, ThriftServer.java:384-386); the default
  unbounded Jetty queue holds pending connection jobs, not request data, and no path in src holds request memory beyond
  the 100 running threads."
- a2 — **P**: "Real limit (100 threads, RESTServer.java:261) caps concurrency only: each request body is parsed with a
  protobuf size limit of Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:61 -> ProtobufMessageHandler.java:85-88), so
  100 concurrent bodies can exceed the heap at defaults. The default task queue is unbounded (RESTServer.java:264-270)."
- a3 — **P**: "hbase.rest.task.queue.size defaults to -1, so the Jetty pool queue is unbounded (RESTServer.java:263-271);
  and each of the 100 threads parses a body with a size limit of Integer.MAX_VALUE (ProtobufMessageHandler.java:85-88)."

**Source check of the cited path (pinned 2.6.7, `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/`):**

- `RESTServer.java:256-258`: the comment "Set the default max thread number to 100 to limit the number of concurrent
  requests so that REST server doesn't OOM easily."; `:261` `maxThreads = getInt(REST_THREAD_POOL_THREADS_MAX, 100)`;
  `:263-265` comment "Use the default queue (unbounded with Jetty 9.3) if the queue size is negative" and
  `queueSize = getInt(REST_THREAD_POOL_TASK_QUEUE_SIZE, -1)`; `:268-271` a bounded `ArrayBlockingQueue` only when
  `queueSize > 0`, else `new QueuedThreadPool(maxThreads, minThreads, idleTimeout)` with Jetty's default queue.
- Keys: `Constants.java:63,65` (`hbase.rest.threads.max`, `hbase.rest.task.queue.size`), read only by `RESTServer.java`
  (grep over `--include=*.java`: the two files above only). `hbase.rest.threads.max` = 100 in
  `hbase-common/src/main/resources/hbase-default.xml:1331-1333`; `hbase.rest.task.queue.size` is absent from
  `hbase-default.xml`, so its default is the code's `-1`.
- The per-body parse the P adjudicators add: `provider/consumer/ProtobufMessageBodyConsumer.java:55-61` (`readFrom` →
  `obj.getObjectFromMessage(inputStream)`), `ProtobufMessageHandler.java:85-88` (`codedInput.setSizeLimit(Integer.MAX_VALUE)`),
  `model/CellSetModel.java:141-150` (whole `CellSet` merged, then a `RowModel`/`CellModel` per row and cell).

So the claim is accurate as code; its holder is the REST gateway's heap (queued Jetty jobs, or, per a2/a3, the bodies
parsed by the ≤ 100 workers).

**Phase-1 case and stage 4:** none (see header). `hbase-rest` is outside the HBase phase-1 inventory (stage-1 scope,
owner 2026-12-07), so no capacity check of these keys was inventoried or measured.

**Relation to the verified HBase cases** (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv`: B1, B2, B3,
U5, B6, B4, C7, S8, B9, B11, U12): the claimed holder is **new** relative to all of them — every verified HBase holder is
in the RegionServer or HMaster (or their RPC server); none is in the REST gateway. Nearest in shape, not the same
holder: `hbase:B4` and `hbase:B3` (request-parse amplification in the RS/HMaster RPC server, where
`hbase.ipc.max.request.size` = 256 MiB bounds wire bytes), `hbase:C7` (concurrency × per-request size, in the RS), and
`hbase:U5` (an unbounded default backlog — Netty outbound buffer with watermarks 0 — in the RS). Any REST-gateway design
would have to keep RS-side holders (B4/C7/U5) out of the attribution, because REST PUTs and GETs reach the RS as
ordinary client RPCs; that isolation is moot since no design is written (§2).
Also note (not a verified case): the BL1 verification case `V6` (claim `H011`, hbase-r2-14) names the same two keys and
the same `RESTServer.java:261-271` holder and was excluded on the same scope rule on 2026-12-17
(`~/bl1-verify/V6/case.md`); this case reaches the same exclusion independently from the pinned source and the scope
documents cited in §2.

**JIRA prior art** (read only, `https://issues.apache.org/jira/rest/api/2/search`, snapshot 2026-12-18; nothing posted):

| JQL | Hits | On point |
|---|---|---|
| `project = HBASE AND text ~ "hbase.rest.task.queue.size"` | 1 | HBASE-12894 (Closed/Fixed 2.0.0, "Upgrade Jetty to 9.2.6", introduced the queue option) — off point |
| `project = HBASE AND text ~ "hbase.rest.threads.max"` | 4 | HBASE-7498 (Closed/Fixed 0.94.5, "Make REST server thread pool size configurable", origin of the 100-thread OOM guard); HBASE-18880, HBASE-12894, HBASE-25619 off point |
| `project = HBASE AND component = REST AND text ~ "queue" AND (text ~ "OOM" OR text ~ "OutOfMemoryError" OR text ~ "memory")` | 2 | HBASE-19995 (Resolved/Fixed, "Current Jetty 9 version … can memory leak under high traffic", a Jetty leak, not the queue bound) — related; HBASE-12894 off point |

Verdict: **related** only (HBASE-7498 documents the thread cap as OOM protection; no issue reports the unbounded
default task queue, or the uncapped body parse, as an OOM). Label would be `new`, but the case is excluded before design.

## 2. Design solution (stage 1; frozen)

**Excluded — the protocol's scope rules exclude the claim; no design is written** (brief: "Do not stretch a design to
fit; do not invent a mechanism the claim does not make").

**Reason: the only holder is the HBase REST gateway, which is out of scope for HBase OOM-exp.**

- **Scope rule, HBase (owner).** `experiments/OOM-exp/hbase/node-requirements.md:46`: "| REST and Thrift gateways | not
  started | **Out of scope** (owner, 2026-12-07): optional daemons. |". The same decision:
  `experiments/capacity-enforcement-exp/hbase/README.md:15-16` ("the **REST and Thrift gateways are out of scope**
  (optional daemons, as Hadoop's NFS gateway)", owner decisions 2026-12-07);
  `experiments/capacity-enforcement-exp/hbase/portability-log.md:12` ("REST and Thrift out of scope … (owner,
  2026-12-03)"); `experiments/capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md:74` ("Owner
  decisions for HBase: REST and Thrift gateways are out of scope"), applied to a gateway victim at `:535` and `:735`
  ("OC-42's REST/Thrift victim is out of scope"); and the inventory scope,
  `experiments/capacity-enforcement-exp/hbase/stage1-codeql-preprocessing/README.md:16` ("**Out of scope:** hbase-rest
  and hbase-thrift (optional gateways, owner 2026-12-07 …)").
- **The default deployment does not run the gateway.** `bin/start-hbase.sh:55-65` starts only `master` (standalone) or
  `zookeeper`, `master`, `regionserver`, `master-backup` (distributed). The REST server runs only on an explicit
  `bin/hbase rest` / `hbase-daemon.sh start rest` (`bin/hbase:91, 217-218, 654-655`, class
  `org.apache.hadoop.hbase.rest.RESTServer`). The OOM-exp HBase default deployment (`node-requirements.md:31-46`) is the
  ZooKeeper / HMaster / RegionServer layout without it.
- **The claimed memory is in the gateway JVM only.** Every line the claim and the adjudicators cite is in `hbase-rest`
  (`RESTServer.java:256-271`, `ProtobufMessageBodyConsumer.java:55-61`, `ProtobufMessageHandler.java:85-88`,
  `CellSetModel.java:141-150`); the constraint keys are read only by `RESTServer` (`Constants.java:63,65`). The claim
  names no RegionServer or HMaster holder; routing the parsed rows on to the RS would be a mechanism the claim does not
  make (and would land on the already verified RS holders, §1).

Not used for the exclusion, and not checked in depth: a1's N ruling (the unbounded Jetty queue holds pending connection
jobs, not request bodies) bears on whether the queue itself, as opposed to the ≤ 100 workers' parsed bodies, is a holder
at all; in `ProtobufMessageBodyConsumer.readFrom` the body is read by the worker thread, so the per-body holder is
bounded in count by the workers, and the queued entries are Jetty tasks. If the owner reopened the REST gateway, the
claim would be designed as **U** (unprotected configuration: queue bound disabled at `-1`; concurrency × uncapped body
size) on a REST-server JVM with its heap as the V7 budget (≥ 512 MiB, 2 GiB ideal, search upward), concurrent large
`CellSet` PUTs (and a backlog beyond 100 connections) as the dial, `hbase.rest.task.queue.size` > 0 or a smaller
`hbase.rest.threads.max` only in an intervention arm, and the RS heap measured separately to keep B4/C7/U5-type RS
holders out of the attribution.

`sha256 of §1–§2 at freeze: 536a0c3604efc32bbbe06990f05e6c470e98c2348464f22dbd2fad0ca813635e` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending (no runs: design excluded at stage 1)

## 4. Conclusion (stage 2)

pending (design excluded at stage 1: `design: excluded — outside scope (REST gateway)`)
