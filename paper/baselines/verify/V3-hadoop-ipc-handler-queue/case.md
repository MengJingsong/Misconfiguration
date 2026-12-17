# V3 — ipc.server.handler.queue.size: every queued RPC call keeps its whole request frame (10 handlers × 100 calls × up to 128 MiB on the NameNode)  <!-- file: ~/bl1-verify/V3/case.md -->

| Field | Value |
|---|---|
| Case ID | `V3` (BL1-claim verification case, DESIGN.md §3.4; direction label **C** = convergence, sub-direction concurrency / surge: README "ID prefixes", "Two directions") |
| From | BL1 claim(s) `H006` (hadoop-r3-06, replica 3) and `H028` (hadoop-r1-08, replica 1) |
| Phase-1 case file | `none` (no phase-1 case has `ipc.server.handler.queue.size` as its constraint; it appears only as context in `capacity-enforcement-exp/hadoop/stage3-ai-deep-read/cases/ipc.server.max.response.size-setupResponse-maxRespSize--autonomous.md:56`). Related phase-1 candidate row: `hadoop:OC-126`, half (b) (§1.3) |
| System / pinned source | Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`, `pom.xml:21`); stage 2 runs the built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on a Hadoop OOM-exp node; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh BL1-verification stage-1 agent, 2026-12-17 (written outside the repository: `~/bl1-verify/V3/`) |
| Stage 2 (verify) | fresh BL1-verification stage-2 agent, 2026-12-17, node `pc99` (run data `/mydata/bl1-verify/V3/<run>/`; harness and excerpts `~/bl1-verify/V3/harness/`, `~/bl1-verify/V3/logs/`) |
| Verdict | **true positive** (`verified-OOM · deployment`), 2026-12-17 |
| Client type | malicious — crafted frames: a valid `getContentSummary` call followed by ≈ 128 MiB of trailing padding that no stock client sends, pipelined at deliberate volume on one raw-socket connection. Careless analogue (not tested): legitimately large requests (full block reports, large ACL or `concat` specs) arriving while a NameNode is overloaded. *Checked 2026-12-17 (stage 2): unchanged — the runs used exactly this client; R0 showed the server accepts and ignores the padding.* |

## Summary

- **Conclusion (stage 2):** **true positive**, `verified-OOM · deployment`. All capacity settings were at their
  defaults. One raw-socket client (claimed user `mallory`, `simple` auth) pipelined `getContentSummary` calls on its
  own 4-million-directory tree, each padded to 128 MiB. The NameNode's call queue then held the whole frames until the
  heap was full. The Reader threw `OutOfMemoryError: Java heap space` at `Server.java:2544`, then logged
  `Bug in read selector!` and `Exiting with status 1`. This happened in 3/3 runs at 8 GiB (43/46/48 calls queued) and
  3/3 at the shipped JVM-default heap of 30.0 GiB (165–168 queued), and also at 2 GiB and 16 GiB. The count cap of
  1,000 calls never acted. The 8 GiB dump holds 56 arrays of 128 MiB: 46 (77 % of the used heap) in the call queue's
  `LinkedBlockingQueue$Node` entries, 10 in running handlers, none in `Connection.data`. Three changes each removed the
  OOM in 3/3 runs: a cheap call, 1 MiB frames, and a queue bounded to 10 calls. The process exited, so every NameNode
  user lost service.
- **Hypothesis under test (stage 1):** a Hadoop IPC server's call queue is bounded only in **calls**:
  `maxQueueSize = handlers × ipc.server.handler.queue.size` = 10 × 100 = 1,000 on the NameNode
  (`Server.java:3328-3330`, `CallQueueManager.java:206-207`). Each queued `RpcCall` keeps its whole request frame —
  up to `ipc.maximum.data.length` = 128 MiB — as an unparsed slice of the Reader's buffer (`Server.java:2544` →
  `:2793` → `:2884` → `RpcWritable.java:170`) until a handler has run it. When handlers serve calls more slowly than
  the single Reader admits them, the backlog grows by 128 MiB per queued call, and 1,000 × 128 MiB ≈ 125 GiB is far above
  any heap: the NameNode runs out of heap long before the count cap acts.
- **Predicted endpoint:** Java heap `OutOfMemoryError` in `Socket Reader #1 for port 8020` at `ByteBuffer.allocate`
  (`Server.java:2544`) → `Bug in read selector!` → `ExitUtil.terminate(1)` (`:1522-1524`), with the heap dump showing
  ≥ 70 % of the 128 MiB arrays held by `callQueue` entries (not by `Connection.data`, the C1 holder). OOM at ≈ 43–50
  queued calls at 8 GiB and ≈ 180–230 at the shipped JVM-default heap (≈ 30–31 GiB).
- **Root cause claimed:** a count-based queue cap with no byte accounting, sized at its default so that its byte
  equivalent (1,000 × the per-frame cap) exceeds every heap. Configuration-sizing gap; multiplicity of individually
  bounded requests coexisting in one queue (convergence).

## 1. Candidate

### 1.1 The claims (quoted from `~/bl1-verify/V3/input.md`)

Constraint (summary): `ipc.server.handler.queue.size` (calls queued per handler; whole frames held).

**H006** (hadoop-r3-06, replica 3; location `Server.java:3329`), as the one-instruction agent wrote it:

> `ipc.server.handler.queue.size` | `Server.java:3329` (and `:907`) | The call-queue length is `handlerCount × this value`. Every queued call keeps its request in memory, so a large queue under load fills the heap.

**H028** (hadoop-r1-08, replica 1; location `ipc/Server.java:3328-3330`):

> `ipc.server.handler.queue.size` × handler count | `ipc/Server.java:3328-3330` | Sets how many requests can wait in the call queue, each holding its request data in memory.

### 1.2 Adjudicators

Rulings in `/mydata/baselines/adj/hadoop/a1/rulings.csv`, `a2/rulings.csv`, `a3/rulings.csv` (briefs
`/mydata/baselines/adj/hadoop/brief-a{1,2,3}.md`):

| Adjudicator | H006 | H028 | Path given (quoted from input.md) |
|---|---|---|---|
| a1 | **P** | **P** | H006: "Call queue holds handlers x 100 calls (Server.java:3328-3330; NN 10 x 100), each keeping its whole request ByteBuffer up to ipc.maximum.data.length (Server.java:2544 -> :2793 RpcWritable.Buffer.wrap -> ProtobufRpcEngine2.java:648 -> callQueue.put :3116): 1,000 x 128 MiB far above any default heap." H028: "Queue length handlers x 100 (Server.java:3328-3330) counts calls not bytes; each queued call keeps its request buffer up to 128 MiB (Server.java:2544 -> :2793 -> ProtobufRpcEngine2.java:648, queued :3116), so 1,000 x 128 MiB exceeds any default heap." |
| a3 | **P** | **P** | H006: "Default 100 per handler x 10 NameNode handlers lets 1,000 calls wait (Server.java:3326-3330, CommonConfigurationKeys.java:98, DFSConfigKeys.java:1025). Each holds its whole frame of up to 128 MiB: Server.java:2446-2459 (checkDataLength) -> :2544 ByteBuffer.allocate(dataLength) -> :2793 wrap -> :2884 newInstance keeps the slice (RpcWritable.java:170; ProtobufRpcEngine2.java:648) -> :3116 callQueue.put. That is about 125 GiB of queued requests at defaults, and no R/R1 row has this constraint (C1 names call-queue frames as an untested other holder)." H028: "Default ipc.server.handler.queue.size 100 x 10 handlers = 1,000 waiting calls (Server.java:3328-3330, CommonConfigurationKeys.java:98), each holding its whole frame of up to ipc.maximum.data.length = 128 MiB: Server.java:2544 allocate -> :2884 newInstance keeps the buffer slice (RpcWritable.java:170) -> :3116 callQueue.put. Nothing bounds queued bytes, so about 125 GiB at defaults; no R/R1 row has this constraint." |
| a2 (dissent, not in input.md) | N | N | "raised: call queue length handlers x 100 is enforced by blocking put (Server.java:3116; set at :3328-3330) and each queued request is bounded by ipc.maximum.data.length (:2446-2459); claim needs a large queue value." |

a2's objection is answered by the arithmetic of §2.4: both bounds hold, but at their **shipped defaults** their product
(≈ 125 GiB) is above every budget tested, so the design changes no constraint in its test arms (V6). The claim needs a
service deficit (load), not a larger queue value.

### 1.3 Relation to the verified cases (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv`)

The claimed holder — completed request frames kept by `RpcCall.rpcRequest` while the call waits in `callQueue` — is
**not** one a verified case showed. Three verified cases share code or objects with it; the design isolates the claimed
holder from each:

| Verified case | Its holder | Relation | Isolation in this design |
|---|---|---|---|
| **hadoop:C1** (`ipc.maximum.data.length--stalled-frame-per-connection`) | `Server.Connection.data`: the frame buffer of a **partly received** frame, one per stalled connection; count control `ipc.server.max.connections` (off) | Same per-frame cap (128 MiB) and possibly the same throw site (`:2544`, the Reader's next allocation). C1's own §1.2 lists `OC-126`(b), "fully read 128 MiB requests queued as raw buffers in the call queue (handlers × 100 = 1,000 entries)", as "a different holder … not tested here". (`OC-126` was later closed "covered by C1" in `phase1-oom-candidates.md:135`, owner 2026-12-06; the adjudicators found no verified case matching this holder, and this design tests it.) | **One** attacker connection sending **complete** frames back to back: at most one `Connection.data` buffer exists at any time (the frame being read). The dump attributes every 128 MiB array (§2.6). The intervention acts on `ipc.server.handler.queue.size`, not on connections. |
| **hadoop:U6** (`Server.responseQueue--non-reading-client-pins-built-responses`) | built responses (and their `RpcCall`s) in `Connection.responseQueue` of a client that never reads | An `RpcCall` in `responseQueue` still references its `rpcRequest` (never cleared; only `rpcResponse` is nulled, `Server.java:1876`), so a non-reading attacker would also pin requests there. | The attacker **reads every response** (a reader thread); responses are ≈ 100 B (`ContentSummaryProto`); the dump must show no 128 MiB array reachable through `responseQueue`. |
| **hadoop:U31** (`Server.Responder.writeSelector--written-response-proto-kept-per-open-connection`) | the last Responder-written `RpcCall` kept as the write-selector key attachment (`Server.java:1901`) | That attached call also references its `rpcRequest`. | Responses are tiny and written inline by the handler in one `channelWrite` (`:1870-1876`), so no call is registered with the write selector; the dump must show ≤ 1 array through a `SelectionKey` attachment. |

The other verified Hadoop cases (U2, U3, U4, C5, C7, B8, B9, S1, B30, U11, B13, U12, B33, U34, B32, B10) have holders in
handler-side namespace or response objects, YARN or the DataNode; none is exercised here (`getContentSummary` builds
only counters and a ≈ 100 B response).

### 1.4 JIRA prior art (read only; nothing posted)

Snapshot 2026-12-17, public REST API `https://issues.apache.org/jira/rest/api/2/search` and `/issue/<KEY>`:

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `project in (HADOOP,HDFS,YARN) AND text ~ "\"call queue\"" AND (text ~ OOM OR text ~ OutOfMemoryError OR text ~ heap)` | 12 | HADOOP-1849, HDFS-10365 (read), HADOOP-8942 (responses) — related |
| q2 | `project in (HADOOP,HDFS,YARN,MAPREDUCE) AND text ~ "\"ipc.server.handler.queue.size\""` | 6 | HADOOP-1849, HADOOP-18794 (missing from core-default.xml, fixed), HADOOP-13189 (FairCallQueue capacity, not the default queue), HDFS-16107 — none on the memory of queued frames |
| q3 | `project in (HADOOP,HDFS) AND (summary ~ "callqueue" OR summary ~ "call queue") AND (text ~ memory OR text ~ bytes)` | 0 | — |

- **HADOOP-1849** "IPC server max queue size should be configurable" (Resolved, Fixed 0.20.2): Owen O'Malley: "The
  100*handlers cap is just there as an upper bound on memory"; Raghu Angadi: "each RPC take a lot of memory" (block
  reports). Added the key, kept the default 100. Nobody proposed a byte bound. **related**: the count cap is designed as
  the memory bound; the per-call size it assumes is not stated.
- **HDFS-10365** (Resolved, Not A Bug): Kihwal Lee: temporary objects live longer "especially when requests need to sit in
  the call queue for a long time". **related** (heap pressure from queueing; no OOM mechanism).
- **HADOOP-8942** "Thundering herd of RPCs with large responses leads to OOM" (Open): responses, not queued requests;
  related (U6/U31 side).

Documented? `core-default.xml:2508-2513` says only that the value "can determine the maximum call queue size"; nothing
warns that queue entries hold up to `ipc.maximum.data.length` each. **Stage-1 prior-art verdict: `new`** (related issues
only). Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **convergence, concurrency / surge**; technique notes: [`default-convergence-playbook.md`](../../../experiments/OOM-exp/default-convergence-playbook.md), [`combo-playbook.md`](../../../experiments/OOM-exp/combo-playbook.md) "multiplicity")

All lines are `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java` at 3.4.2 unless named.

1. **Queue bound in calls.** `maxQueueSize = handlerCount × ipc.server.handler.queue.size` (`:3328-3330`; refresh
   `:906-908`); default 100 (`CommonConfigurationKeys.java:98`, `core-default.xml:2508-2509`); NameNode handlers
   `dfs.namenode.handler.count` = 10 (`DFSConfigKeys.java:1025`, `hdfs-default.xml:970-971`; `NameNodeRpcServer.java:464-474`
   passes no per-handler queue size). The queue is a `LinkedBlockingQueue(maxQueueSize)` (`:3348-3352`,
   `CallQueueManager.java:206-207`; `ipc.callqueue.impl` default, `core-default.xml:2670-2671`), scheduler
   `DefaultRpcScheduler` (`:2698-2699`), backoff off (`ipc.backoff.enable` = false, `:2649-2650`). So the cap is 1,000
   calls, enforced by a blocking `put` in the Reader (`:3116`, `CallQueueManager.java:290-292`). Nothing counts bytes.
2. **Per-frame bound only.** The Reader (`ipc.server.read.threadpool.size` = 1, `core-default.xml:2577-2578`) reads the
   4-byte length, `checkDataLength` rejects only < 0 or > `ipc.maximum.data.length` = 134217728 (`:2446-2459`), and
   `data = ByteBuffer.allocate(dataLength)` (`:2544`). When the frame is complete (`:2549-2556`) `processOneRpc` wraps it
   (`:2793`), parses only the small `RpcRequestHeaderProto`, and `processRpcRequest` builds the request with
   `buffer.newInstance(rpcRequestClass, conf)` (`:2884`): for protobuf calls an `RpcProtobufRequest`
   (`ProtobufRpcEngine2.java:648-665`) whose `readFrom` keeps `bb.slice()` of the **rest of the frame** (`RpcWritable.java:165-172`)
   — the whole 128 MiB `byte[]` stays reachable. The `RpcCall` (`:2925-2928`, field `rpcRequest` `:1171`) is queued
   (`:2962` → `:3116`).
3. **Lifetime.** A queued call holds the array until a handler takes it (`:3165`) and runs it; after its response is
   written the call is unreachable (the field is never cleared, `:1876` clears only `rpcResponse`). While queued, a
   call whose client closed is still held; it is only skipped when taken (`:1236-1238`).
4. **Handler cost decides the backlog.** A handler parses the method header and the delimited parameter only
   (`ProtobufRpcEngine2.java:551`, `:613`; `RpcWritable.java:119-135` reads `readRawVarint32()` bytes and stops); trailing
   bytes after the parameter are never read or checked (no `remaining()` test on the request path), so a valid call
   with ≈ 128 MiB of padding is executed normally while its frame occupies 128 MiB. If each call costs the handler D
   seconds, 10 handlers serve 10/D calls/s; when the Reader admits λ > 10/D calls/s, the queue grows at
   g = λ − 10/D calls/s and the heap by g × 128 MiB/s until the heap is exhausted — long before 1,000 calls.
5. **The slow call (workload, not mechanism).** `getContentSummary(dir)` (`NameNodeRpcServer.java:1493-1496`,
   `FSNamesystem.java:3560-3580`) walks the subtree under the read lock, checking `READ_EXECUTE` on every directory
   (`INodeDirectory.java:713`) and yielding the locks for ≈ 1 ms after every 5,000 counted inodes
   (`dfs.content-summary.limit` = 5000, `dfs.content-summary.sleep-microsec` = 500; `ContentSummaryComputationContext.java:101-145`,
   `INodeDirectory.java:745`). Its memory is a few counters and a ≈ 100 B response; its time is ∝ the subtree size M. A
   user's own tree of M ≈ 2–4 million empty directories gives D ≈ 1–3 s (calibrated, §2.5 K1). This is an ordinary,
   memory-light "expensive call"; it is what makes the server "under load".
6. **Failure path.** The largest allocation is the Reader's next 128 MiB frame (`:2544`): `OutOfMemoryError` there
   escapes `doRead` (catches `Exception`, `:1654`) to `doRunLoop`'s `catch (Throwable)` → `ExitUtil.terminate(1, "Bug in read selector!")`
   (`:1522-1524`), as C1 measured. An OOM in a handler instead escapes `Handler.run`'s `catch (Exception e)` (`:3210`) and
   kills that handler thread.

Direction: the count control holds (K = `CallQueueLength` ≤ C = 1,000) and each entry is ≤ 128 MiB (per-frame control
holds); their product is outside every heap by contract. By the protocol's C1 example ("per-connection exclusive ≤ Q,
but N·Q is outside G by contract") this is **convergence**: individually bounded requests coexisting in one queue
(sub-direction concurrency / surge). The isolated variable is the **queue depth Q** (driven by the service deficit) at
a fixed frame length L = 134217728.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 queued frames** (claimed holder) `RpcCall.rpcRequest` → `RpcProtobufRequest.bb` (slice) → the frame `byte[]` | allocated by the Reader `:2544`; owner moves `Connection.data` → `RpcCall` (`:2551-2556`, `:2884`, `:2925`); unreachable after the response is written | `ipc.server.handler.queue.size` × handlers = **1,000 calls, hard** (blocking put `:3116`); per entry ≤ 134217728 B (`checkDataLength`, hard) | one per queued call, Q ≤ 1,000 | **no byte budget**, no reservation; `ipc.backoff.enable` = false; `DefaultRpcScheduler` (no priorities) | standing while handlers are behind | NameNode Java heap |
| **D2 in-flight frames** the same objects while a handler runs the call (`Server.CurCall`, `:3188`) | taken `:3165`; released after the response | ≤ handlers = 10 | 10 | — | D seconds each | heap |
| **D3 Reader frame** `Connection.data` (C1's holder) | `:2544`; released at completion `:2551-2553` or close | ≤ 128 MiB per connection | **1 here** (one attacker connection; the probe's frames are ≈ 100 B) | — | one frame read time; one more frame is held inside a blocked `put` only when Q = 1,000 | heap |
| **D4 response queue / write-selector attachment** (U6, U31 holders) | `Connection.responseQueue` `:1934`; `register(writeSelector, …, call)` `:1901` | none in bytes (U6, U31) | 0 expected: the attacker reads; responses ≈ 100 B written inline | — | — | heap |
| **D5 handler working set** of `getContentSummary` | `ContentSummaryComputationContext`, counters | — | 10 × O(1 KiB) | — | D | heap |
| **D6 namespace** (baseline) | the user's M directory inodes | `dfs.namenode.fs-limits.max-directory-items` = 1048576 per directory (`hdfs-default.xml:467-468`) | fixed per golden image | — | standing | heap (part of B) |

Existing verdicts used as leads only: C1 (D3 behaviour and the Reader failure path), U6 and U31 (D4). Every row was
re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution copied per run (`cp -a`) under
  `/mydata/bl1-oom/V3/<run>/`; no patch in any arm. OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM; record
  `swapon --show`, cgroup v2 (`cat /proc/<pid>/cgroup`), and run the NameNode in a `systemd-run --scope` with
  `MemorySwapMax=0` and no `MemoryMax` (as U6 `harness/run.sh:48`); record `/proc/<pid>/limits`.
- **JDK and GC:** OpenJDK `1.8.0_514`; shipped `hadoop-env.sh` sets no GC flag → JDK 8 default **Parallel GC**; no `-Xms`.
  Record `jcmd <pid> VM.flags`.
- **Capacity constraints (all shipped defaults in T, CA, CB; V6):** `ipc.server.handler.queue.size` = 100;
  `dfs.namenode.handler.count` = 10; `ipc.maximum.data.length` = 134217728; `ipc.server.read.threadpool.size` = 1;
  `ipc.callqueue.impl` = `LinkedBlockingQueue`; `ipc.scheduler.impl` = `DefaultRpcScheduler`; `ipc.backoff.enable` = false
  (no `ipc.8020.*` key set); `ipc.server.max.connections` = 0; `ipc.server.read.connection-queue.size` = 100;
  `ipc.server.listen.queue.size` = 256; `ipc.server.max.response.size` = 1048576; `dfs.namenode.service.rpc-address` and
  lifeline address unset (all traffic on 8020); `dfs.namenode.state.context.enabled` = false (`hdfs-default.xml:3832-3833`;
  no requeue path); `dfs.content-summary.limit` = 5000; `dfs.content-summary.sleep-microsec` = 500;
  `dfs.namenode.fslock.fair` = true; `dfs.namenode.fs-limits.max-directory-items` = 1048576;
  `hadoop.security.authentication` = `simple`; `hadoop.security.authorization` = false; `dfs.permissions.enabled` = true.
  None derives from the heap. Record each with `hdfs getconf -confKey <k>` in every run folder.
- **Changed only in I1** (V6 exception): `ipc.server.handler.queue.size` = 1 (`maxQueueSize` = 10).
- **Bring-up settings (environment):** `fs.defaultFS=hdfs://<node FQDN>:8020`, name/data/tmp dirs, `HADOOP_CONF_DIR`/
  `HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder, `dfs.replication=1`, one DataNode (bystander,
  `HADOOP_HEAPSIZE_MAX=1g`). Full `*-site.xml` diffs kept per run.
- **Data state (documented deployment choice, not a capacity setting):** a golden name directory per tree size
  (§2.5), restored per run as its clean start (as B9 was accepted, node-requirements owner rulings 2026-12-06).
- **Instrumentation flags (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/`
  in the 2 GiB and 8 GiB arms only.
- **Budget (V7): the NameNode Java heap**, `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79` → `-Xmx`), labelled *explicit
  deployment budget*:
  - **8 GiB — main condition for V1–V5.** ≥ 512 MiB (standing rule, no per-case review needed). Chosen over 2 GiB because
    at 2 GiB the namespace (≈ 0.3–0.5 GiB) and the 10 in-flight frames of D2 (1.25 GiB) already fill the heap, so a 2 GiB
    OOM could not be attributed to D1 (§2.4); 8 GiB is a common mid-size NameNode heap.
  - **2 GiB** — one supporting run (the ideal budget; recorded with its D1/D2 split, not used for V1).
  - **16 GiB** and the **JVM default** (no `HADOOP_HEAPSIZE_MAX`: ¼ of RAM, ≈ 30–31.3 GiB; record `MaxHeapSize`) —
    upward search; the JVM default is the shipped deployment and the largest budget tried.
  - Direct memory: not involved (heap buffers); record `MaxDirectMemorySize`. No container limit.

### 2.4 Ceiling arithmetic

- **Per entry (C):** one `byte[]` of 134,217,728 B + 16 B header = 134,217,744 B, plus ≈ 0.5 KiB (`RpcCall`, two
  `HeapByteBuffer`s, `RpcProtobufRequest`, queue node).
- **Σ contract at defaults:** (1,000 queued + 10 in flight + 1 Reader frame + 1 in a blocked `put`) × 134,217,744 B
  ≈ 1,012 × 128 MiB ≈ **126.5 GiB**, above every budget up to the node's 125 GiB RAM: convergence is feasible at every
  tested heap, and the count cap can only act above ≈ 127 GiB of heap.
- **Baseline B:** NameNode with a golden namespace of M ≈ 2.0 M empty directories: ≈ 120–180 B per directory inode +
  ≈ 60 MiB base → B ≈ 0.3–0.45 GiB after full GC (≈ 2.4–3.6 frame equivalents); measured in R0.
- **Usable heap** (Parallel GC, as C1 measured: a 128 MiB array never sits in a survivor space; C1's failing connection
  k = 15 at 2 GiB, 30 at 4 GiB, ≈ 117 at 16 GiB, ≈ 206–209 at 30.0 GiB, i.e. ≈ 0.89–1.0 × H): live frames at OOM
  A_H ≈ (0.89 H … H − B)/128 MiB; the queued part **Q_OOM = A_H − 10 (D2) − 1 (D3)**:

  | H | A_H (live 128 MiB frames at OOM) | predicted Q_OOM (D1) | D1 share of frames | frames to send (stopping cap) |
  |---|---|---|---|---|
  | 2 GiB | 10.5–13.5 | 0–2 | ≤ 15 % (not attributive) | 100 |
  | **8 GiB** | **54–61** | **43–50** | **≈ 80 %** | 400 |
  | 16 GiB | 108–125 | 97–114 | ≈ 90 % | 800 |
  | JVM default ≈ 30.0–31.3 GiB | 202–247 | 191–236 | ≈ 95 % | 1,500 |

  Q_OOM ≪ 1,000 at every tested heap: the shipped count cap never acts.
- **Ratio to the counted quantity:** K = `CallQueueLength` counts 1 per queued call; U = 128 MiB per queued call.
- **Rate condition:** the backlog grows only if λ > 10/D. Design target (K1): 10/D ≤ λ/2, so g ≥ λ/2 and 8 GiB fails
  within ≈ 2 × 50/λ s of the first frame (seconds at λ ≈ 15–30 frames/s); the JVM-default heap within ≈ 30 s.

### 2.5 Workload and environment

- **Node:** one Hadoop OOM-exp x86 node with `/mydata/jingsong-s4/hadoop-base` (node-requirements.md "Nodes"), whichever
  is free; take `/mydata/s4/NODE-LOCK` (HANDOFF rules). Single node: NameNode + 1 DataNode (pseudo-distributed,
  `hdfs --daemon start …`, never `start-dfs.sh`); attacker, probe and sampler on the same node against the FQDN. Run data
  under `/mydata/bl1-oom/V3/<run>/`, never `/proj`.
- **Golden images (built once, before R0):** format; start NN (8 GiB) + DN; as the superuser create `/user/mallory`
  (owner `mallory`) — the admin's ordinary home-directory step; as `HADOOP_USER_NAME=mallory`, a builder (`MkTree.java`
  adapted from U6's `harness/MkTree.java`, 32 threads, `FileSystem.mkdirs`) creates `/user/mallory/empty` and
  `/user/mallory/t/dNNNN/eNNNN`: **golden-2M** = 1,000 × 2,000 leaf directories (2,001,001 directory inodes under `t`),
  **golden-4M** = 1,000 × 4,000 (only if K1 needs it). Then `hdfs dfsadmin -safemode enter`, `-saveNamespace`, `-safemode leave`,
  stop, archive the name directory; record inode count (`hdfs dfs -count /user/mallory/t`), fsimage size and sha256.
  Each run restores the archive into a fresh run folder (DataNode dir fresh).
- **Attacker** `harness/QFlood.java` (from U6's `harness/PipeList.java`: plain `java.net.Socket`, frames built with
  Hadoop's own generated protobuf classes): one TCP connection to `<host>:8020`; connection header `hrpc`, 9, 0, 0 (auth
  NONE); connection-context frame (callId −3, `IpcConnectionContextProto{userInfo.effectiveUser="mallory",
  protocol="org.apache.hadoop.hdfs.protocol.ClientProtocol"}`); then N call frames, each: 4-byte length **L** =
  134217728, delimited `RpcRequestHeaderProto{rpcKind=RPC_PROTOCOL_BUFFER, rpcOp=RPC_FINAL_PACKET, callId=i,
  clientId=<16 random bytes>, retryCount=0}`, delimited `RequestHeaderProto{methodName="getContentSummary",
  declaringClassProtocolName="org.apache.hadoop.hdfs.protocol.ClientProtocol", clientProtocolVersion=1}`, delimited
  `GetContentSummaryRequestProto{path=P}`, then zero padding up to exactly L bytes (written from one reused 1 MiB zero
  buffer). Options: `--n`, `--len L`, `--path P`, `--rate` frames/s (0 = as fast as the socket accepts), `--hold` s.
  `--mode read` (always): a reader thread consumes every response (4-byte length + body), logging callId, status,
  `directoryCount` of the first, and latency. JSON lines with epoch ms. Client heap `-Xmx1g` (it never holds more than
  one 1 MiB buffer).
- **Victim probe:** C1's `harness/NnProbe.java` (as `HADOOP_USER_NAME=victim`, every 1 s `getFileStatus("/")`,
  `mkdirs`/`delete` of `/probe/<seq>`), started 30 s before the attacker.
- **Sequence per run:** restore golden → start NN (+ DN) → safe mode OFF → probe → sampler → 30 s baseline → attacker →
  endpoint or stopping cap → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability (1 run, 8 GiB, golden-2M):** (a) B = heap after `jcmd GC.class_histogram`-forced full GC;
    (b) one padded frame for `P=/user/mallory/empty` must return SUCCESS with `directoryCount` = 1 (padding accepted and
    ignored), and one for `P=/user/mallory/t` must return `directoryCount` = 2,001,001; (c) one frame with
    L = 134217729 must be refused (`Requested data length … longer than maximum configured RPC length`, connection
    closed): the per-frame control holds.
  - **K1 calibration (in R0, recorded before any T run):** D_1 = server time of one `getContentSummary(/user/mallory/t)`
    (JMX `RpcDetailedActivityForPort8020` `GetContentSummaryAvgTime`, and the attacker's latency), and D_10 = the same with
    10 such calls in flight (10 un-padded frames pipelined); λ = the Reader's intake rate of L-frames with a cheap call
    (20 frames to `/user/mallory/empty`, from `ReceivedBytes` slope / L). **Rule:** use golden-2M if 10/D_10 ≤ λ/2;
    otherwise golden-4M; if golden-4M also fails it, stop: the design cannot build a backlog on this node (row O3).
    The chosen image and D_10, λ, g = λ − 10/D_10 are fixed for all later arms.
  - **T arms:** P = `/user/mallory/t`, L = 134217728, `--rate 0`, N up to the cap of §2.4; budgets and repetitions §2.8.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **K, queue count** | NameNode JMX `RpcActivityForPort8020`: `CallQueueLength`, `NumInProcessHandler`, `NumOpenConnections`, `ReceivedBytes`, `RpcQueueTimeAvgTime`, `RpcProcessingTimeAvgTime`; `RpcDetailedActivityForPort8020` `GetContentSummaryNumOps`/`AvgTime` | 1 s | it is K |
| **U, heap** | `gc.log` (heap after each GC, old-gen after full GC); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | 8 GiB and 2 GiB: heap dump on OOM, analysed with C1's `harness/dump-analyze.sh` (jhat OQL) extended: count of `byte[]` with `length == 134217728` (match the array, not the `HeapByteBuffer`: the request keeps a **slice** whose capacity is L minus the header bytes, `RpcWritable.java:170`); classify each array by its referrer chain `[B` ← `HeapByteBuffer` ← `ProtobufRpcEngine2$RpcProtobufRequest` ← `Server$RpcCall` ← {`LinkedBlockingQueue$Node` = **D1**; `ThreadLocal$ThreadLocalMap$Entry` / handler stack root = D2; `LinkedList$Node` of a `responseQueue` = U6; `SelectionKeyImpl` attachment = U31} or `[B` ← `HeapByteBuffer` ← `Server$Connection` (`data`) = D3 (C1) | at OOM | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **Endpoint** | NameNode `.log`/`.out`: first `OutOfMemoryError` with thread and stack; `Bug in read selector!`, `Exiting with status 1`; exit code; `dmesg` | after run | — |
| **Attacker** | per-frame send end time; per-response callId, status, latency; connection closes | per event | — |
| **Service** | probe success rate, latency p50/p99, first failure | 1 s | — |

Clocks: one node; the sampler writes epoch ms; daemon logs UTC.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at 8 GiB: `NumInProcessHandler` = 10 within 1 s of the first frames;
`CallQueueLength` rises at ≈ g calls/s (K1); heap after GC rises ≈ 128 MiB per queued call; `NumOpenConnections` = 3
(attacker, probe, DataNode) throughout; no attacker response is an error; probe latency grows ≈ Q × D/10 s (its calls wait
behind the backlog); at Q ≈ 43–50 the NameNode log shows `java.lang.OutOfMemoryError: Java heap space` in
`Socket Reader #1 for port 8020` with top frames `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ←
`Server$Connection.readAndProcess(Server.java:2544)`, then `Bug in read selector!` and `Exiting with status 1`; the dump
holds 54–61 arrays of 134,217,728 B, ≥ 70 % of them via `LinkedBlockingQueue$Node` (D1), 10 via handlers (D2), ≤ 1 via
`Connection.data` (D3), 0 via `responseQueue` or a selector attachment; D1 ≥ 60 % of the used heap. The same at 16 GiB
and the JVM default with Q per §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM (any thread) with Q in range and the dump (8 GiB) showing D1 ≥ 70 % of the 128 MiB arrays; NameNode exits or its RPC service is dead | **mechanism confirmed; endpoint OOM (Java heap)** → if V1–V7: `verified-OOM · deployment` → true positive (caught OOM with the process up counts, owner ruling 2026-12-06) |
| O2 | OOM, but the arrays sit mainly in D3, a `responseQueue` or a selector attachment | not this holder (C1 / U6 / U31 behaviour); harness fault → fix and rerun; if inherent → false positive for this claim |
| O3 | no backlog: `CallQueueLength` stays ≤ 10 because 10/D ≥ λ even with golden-4M (K1 rule) | invalid design for this node → **retry** (a slower memory-light call or a faster intake) |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) without OOM until the cap | `verified-gap · service-loss` → retry |
| O5 | `CallQueueLength` reaches 1,000 and the Reader blocks without OOM at a tested heap | the count cap bounds memory at that heap → false positive at that budget (not expected below ≈ 127 GiB) |
| O6 | padded frames refused (R0 b fails) or calls answered with errors | mechanism refuted as designed (trailing bytes checked) → record; the claim can then be tested only with large legal requests: **retry** |
| O7 | Q_OOM outside the predicted range, holder confirmed | O1 with the arithmetic corrected (record B, GC space sizes) |

**Stopping budget.** Per run: the endpoint, or the frame cap of §2.4, or 10 min after the first frame, whichever first.
Whole stage 2: golden build ≤ 45 min; ≤ 25 runs; ≤ 5 h of node time. No escalation after an OOM beyond the listed budgets;
the JVM-default heap is the last. After every run: no Hadoop daemon left (`jps`), attacker/probe/sampler stopped, heap
dumps analysed then deleted (keep size, sha256 prefix, findings).

### 2.8 Controls and intervention

All at 8 GiB, same build, flags, golden image and probe. N₁ = frames sent until the endpoint in the first T-8G run, and
λ_T = its measured intake rate; both fixed after that run and recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-8G** test | 3 | defaults | slow call (`/user/mallory/t`), L = 128 MiB, `--rate 0`, N ≤ 400 | O1 3/3, Q_OOM 43–50 |
| **T-16G**, **T-def** upward search | 1, 3 | defaults; T-def: no `HADOOP_HEAPSIZE_MAX` | N ≤ 800 / 1,500 | O1; Q_OOM per §2.4; reports the largest budget reaching the endpoint |
| **T-2G** supporting | 1 | defaults | N ≤ 100 | OOM expected with Q ≈ 0–2 (D2/D3 dominated); recorded only as the 2 GiB boundary note, not for V1 |
| **CB** no backlog (V2, nearest surviving control) | 3 | defaults | **cheap** call (`/user/mallory/empty`, D ≈ µs), L = 128 MiB, `--rate 0`, N = 400 | no OOM; `CallQueueLength` ≤ 2; heap after GC ≤ B + 12 × 128 MiB throughout: the same bytes, sent as fast, do not accumulate without a service deficit |
| **CA** small frames, full backlog (V2, attribution) | 3 | defaults | slow call, **L = 1 MiB** (1048576), `--rate λ_T`, until `CallQueueLength` has held 1,000 for 300 s (≤ 10 min) | no OOM; `CallQueueLength` plateaus at exactly 1,000 (the count cap holds; the Reader blocks in `put`); heap after GC ≈ B + K × 1 MiB ≈ B + 1 GiB: memory follows Q × L, not the count alone |
| **I1** intervention: bound the queue (V4) | 3 | `ipc.server.handler.queue.size` = **1** → `maxQueueSize` = 10 (changed **only here**, V6 exception) | as T-8G, but N = 3 × N₁ or 10 min | no OOM; `CallQueueLength` ≤ 10; heap after GC ≤ B + 22 × 128 MiB ≈ B + 2.75 GiB; `GetContentSummary` completions/s ≈ T's (service-bound, useful work unchanged); the probe stalls while the Reader is blocked in `put` — report its success rate as the cost |

V-mapping: V1 = T-8G (3/3) and T-def (3/3); V2 = CB and CA; V3 = heap (gc.log, dump) vs `CallQueueLength`; V4 = I1;
V5 = first error + dump (8 GiB) / gc.log + K at the endpoint (16 GiB, default); V6 = every capacity setting default in
T arms (§2.3); V7 = 8 GiB (standing rule) up to the JVM-default heap.

`sha256 of §1–§2 at freeze: 5af7eab78e47cfabadac28b9e78b8b9f2a6feea2db59c87482281144ad27f448` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-17 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran on **2026-12-17** (11:52–13:50 MST, ≈ 2.0 h of node time) in one fresh session, not the stage-1 author, on
node **`pc99`** (`pc99.cloudlab.umass.edu`; the JVM names it
`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`). The freeze was checked first: the sha256 of §1–§2 is
`5af7eab7…f448`, equal to the freeze line. **No amendments** were made after the freeze. The node was idle on arrival
(`pgrep -u jason92 -fa java` empty), and the node lock `/mydata/s4/NODE-LOCK` was held from start to end. Runs: 2
golden builds, 2 R0/K1 runs and 17 measured runs, within the budget of §2.7 (≤ 25 runs, ≤ 5 h).

**Harness** (`~/bl1-verify/V3/harness/`; a copy on the node in `/mydata/bl1-verify/V3/harness/`):
- `QFlood.java` — the attacker of §2.5. It opens one TCP connection, sends `hrpc`/9/0/0 and the context frame
  (`effectiveUser=mallory`), then N `getContentSummary` frames, each zero-padded to L bytes from a reused 1 MiB buffer.
  It has `--len` (0 = no padding), `--rate` and `--hold` options, and a reader thread that consumes and logs every
  response (callId, status, `directoryCount`, latency).
- `MkTree.java` — the golden-image builder (32 threads, as `mallory`).
- `NnProbe.java` — C1's victim probe.
- `run.sh` — one run: restore the golden image, start the NN in a scope, start the DN, run the sampler, `jstat` and
  the probe, take a 30 s baseline, run the attacker, extract the endpoint. Also the `golden` and `r0` modes.
- `batch.sh` and `spec-main.txt` — the sequential driver (PID file `/mydata/s4/DRIVER-bl1-V3.pid`, removed at the end).
- `HprofChain.java` — a streaming HPROF reader (deviation 3). It counts `byte[]` of length 134217728 and walks the
  referrer chain of each up to 6 levels, GC roots included, classifying it as D1 (`… ← Server$RpcCall ←(item)
  LinkedBlockingQueue$Node`), D2 (`Server$RpcCall` held by a `JAVA_FRAME` root or a `ThreadLocalMap$Entry`), D3
  (`HeapByteBuffer ←(data) Server$Connection`), U6 (`LinkedList$Node`) or U31 (`SelectionKeyImpl`).
- `gcstw.py` — U6's script for the stop-the-world share in a 60 s window.

Full run data is on `pc99` in `/mydata/bl1-verify/V3/<run>/`. Excerpts for each run (run log, endpoint, getconf,
conf-diff, env, VM flags, limits, gcstw, dump analysis, sampler tail, attacker events) are in
`~/bl1-verify/V3/logs/<run>/`, with `batch.log`.

**Environment (recorded per run).**
- Node: Ubuntu 22.04, kernel `5.15.0-203-generic`, 32 cores, 125 GiB RAM.
- Build: Hadoop 3.4.2 from `/mydata/jingsong-s4/hadoop-base`, unpatched, copied with `cp -a` per run (`version.txt`
  and `common-jar.sha` in each run folder).
- JVM: OpenJDK `1.8.0_514` with `+UseParallelGC` and `+UseCompressedOops`, no `-Xms`; `InitialHeapSize` resolved to
  2,111,832,064 B. `MaxHeapSize` was 2 / 8 / 16 GiB in the arms that set it. The JVM default resolved to
  **32,210,157,568 B (30.0 GiB)**.
- Memory limits: the NN ran in a transient `systemd-run --scope` with `memory.swap.max = 0` and `memory.max = max`. The
  node has an 8 GiB swap partition, unused by the victim. `MaxDirectMemorySize` = 0 (equal to the heap); the frames are
  heap buffers. No container limit.
- Constraints: the resolved values (`getconf.txt`, every run) equal the defaults of §2.3:
  `ipc.server.handler.queue.size` = 100, `dfs.namenode.handler.count` = 10, `ipc.maximum.data.length` = 134217728,
  `ipc.server.read.threadpool.size` = 1, `ipc.callqueue.impl` = `LinkedBlockingQueue`, `ipc.scheduler.impl` =
  `DefaultRpcScheduler`, `ipc.backoff.enable` = false, `ipc.server.max.connections` = 0,
  `ipc.server.read.connection-queue.size` = 100, `ipc.server.listen.queue.size` = 256,
  `ipc.server.max.response.size` = 1048576, no service-RPC or lifeline address, `dfs.namenode.state.context.enabled` =
  false, `dfs.content-summary.limit` = 5000, `dfs.content-summary.sleep-microsec` = 500, `dfs.namenode.fslock.fair` =
  true, `hadoop.security.authentication` = simple, `hadoop.security.authorization` = false, `dfs.permissions.enabled`
  = true.
- Configuration diff: `conf-diff.txt` shows only the bring-up settings (`fs.defaultFS`, `hadoop.tmp.dir`, the name and
  data dirs, `dfs.replication=1`). The only other difference is `ipc.server.handler.queue.size` = **1**, set in
  **I1 only** (V6 exception).
- Topology: NN and one DN (`HADOOP_HEAPSIZE_MAX=1g`) on `pc99`; attacker, probe and sampler on the same node against
  the FQDN.

### 3.1 Golden image, reachability and calibration (R0, K1)

**Golden images.** The superuser created `/user/mallory` (owner `mallory`) and `/probe` (777); then, as `mallory`,
`MkTree` built the tree, followed by `saveNamespace` and an archive of the name directory:

| Image | Tree | Built | fsimage (sha256 prefix) | Archive (sha256 prefix) | `getContentSummary` at build |
|---|---|---|---|---|---|
| golden-2M | 1,000 × 2,000 = **2,001,001** dirs | 80 s | 114,066,780 B (`f4054c1e81bf4c5d`) | 307,220,480 B (`813b7a19b365bb03`) | dirs 2,001,001, 1.09 s |
| golden-4M | 1,000 × 4,000 = **4,001,001** dirs | 108 s | 231,907,716 B (`6886350513b4c15e`) | 617,062,400 B (`05561f8e9a8cbe25`) | dirs 4,001,001, 1.73 s |

**R0 reachability**, run on each image at 8 GiB with the same results:
- (b1) One frame for `/user/mallory/empty`, padded to 128 MiB, returned **SUCCESS with `directoryCount` = 1**: the
  ≈ 128 MiB of trailing zeros after the parameter is accepted and ignored.
- (b2) A padded frame for `/user/mallory/t` returned SUCCESS with `directoryCount` = **2,001,001** on golden-2M
  (1.09 s) and **4,001,001** on golden-4M (1.86 s).
- (c) A frame with **L = 134217729** was **refused**. The NN logged `Requested data length 134217729 is longer than
  maximum configured RPC length 134217728`, closed the connection, and the attacker saw EOF or a broken pipe within
  0.25 s. The per-frame control holds.

**B** (golden-4M, heap after the forced full GC of `GC.class_histogram`) = old generation **498,317 K = 0.48 GiB**
(histogram 510,277,608 B). On golden-2M it was 314,775 K.

**K1** (frozen rule: use golden-2M if 10/D_10 ≤ λ/2):

| Image | D_1 (3 single calls, latency) | D_10 (10 pipelined; first–last) | 10/D_10 | λ (20 L-frames to `/empty`) | λ/2 | Rule |
|---|---|---|---|---|---|---|
| golden-2M (R0) | 1.18 / 1.09 / 1.37 s | 0.94–**1.08 s** | 9.3 /s | 20 / 1.936 s = 10.3 /s | 5.2 | 9.3 > 5.2 → **golden-4M** |
| golden-4M (R0-4m) | 2.37 / 2.75 / 2.20 s | 1.81–**2.25 s** | **4.44 /s** | 20 / 2.110 s = **9.48 /s** | 4.74 | 4.44 ≤ 4.74 → **use golden-4M** |

Fixed for all later arms: golden-4M, D_10 = 2.25 s, λ = 9.48 frames/s, g = λ − 10/D_10 = **5.0 calls/s**
(≈ 645 MiB/s of queued frames). The 10 pipelined calls finished within 15 % of each other, so the 10 handlers do run
`getContentSummary` in parallel under the shared read lock. After T8G-1: **N₁ = 105** frames sent before the endpoint,
and **λ_T = 9.5 frames/s** (deviation 5).

### 3.2 Runs and readings

- **K** is JMX `CallQueueLength` (queued, D1) and `NumInProcessHandler` (running, D2), sampled every 1 s; the value at
  the endpoint is the last sample before the JMX servlet went silent in the full-GC phase.
- **U** is measured independently of K:
  - the heap dump (T8G-1, T2G-1), counted and classified by `HprofChain`;
  - elsewhere, the heap used at the last GC before exit (`gc.log`), giving live 128 MiB frames ≈ (used − B) / 131,072 K.
- `NumOpenConnections` = **3** (attacker, probe, DataNode) in every run.
- No attacker response was an error in any run.
- **Probe** = `victim`'s `getFileStatus` + `mkdirs` + `delete` every 1 s, reported as OK/total and latency. The
  baseline was 30/30 OK (p50 7–10 ms) in every run.

| Run | Arm | Heap | Load reached | Endpoint | Key reading (U vs K) |
|---|---|---|---|---|---|
| T8G-1 | **T-8G** | 8 GiB | 105 frames sent, 49 answered | **OOM**, process exit 30 s after the first frame | First error: `java.lang.OutOfMemoryError: Java heap space` at `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)` ← `Listener.doRead(1650)` ← `Reader.doRunLoop(1505)`; then `Bug in read selector!`, `Exiting with status 1` 1.7 s later, `SHUTDOWN_MSG`. **K:** `CallQueueLength` 0 → 35 → 43 → **48**, in-process 10. **U (dump** 8,292,486,433 B, sha256 `9d414689724c5008`): **56** `byte[134217728]` = 7,516,193,664 B = **94 %** of the 7,644 MiB used heap (shallow). **D1 = 46** (82 % of the arrays; 6.17 GB = 77 % of used heap) via `HeapByteBuffer ←(bb) RpcProtobufRequest ←(rpcRequest) Server$RpcCall ←(item) LinkedBlockingQueue$Node`; **D2 = 10** (`RpcCall` on a handler stack and in `CurCall`); **D3 = 0**, U6 = 0, U31 = 0. Probe: 2/26 OK during the attack (latency up to 11.9 s), then EOF at the exit |
| T8G-2 | T-8G | 8 GiB | 95 sent, 39 answered | **OOM**, same stack; exit | K: `CallQueueLength` **46**, in-process 10. U: heap at exit 7,827,638 K → **56** frames (46 + 10). gcstw max 41 % STW in 60 s. Probe 1/25 |
| T8G-3 | T-8G | 8 GiB | 96 sent, 40 answered | **OOM**, same stack; exit | K: **48** + 10. U: 7,827,766 K → **56** frames. Probe 1/25 |
| T2G-1 | **T-2G** (supporting) | 2 GiB | 11 sent, 0 answered | **OOM**, same stack; exit 6 s after the first frame | K: `CallQueueLength` 0, in-process 9–10. U (dump 2,088,322,382 B, `cad195c095d76c6f`): **11** arrays: **D1 = 1, D2 = 10**, D3 = 0. As predicted, the 2 GiB OOM is dominated by D2 and is not used for V1 |
| T16G-1 | **T-16G** | 16 GiB | 279 sent, 160 answered | **OOM**, same stack; exit at t+57 s | K: **111** + 10. U: 16,193,711 K → **120** frames. gcstw 52 %. Probe 1/25 |
| Tdef-1 | **T-def** (shipped heap) | 30.0 GiB (JVM default) | 507 sent, 328 answered | **OOM**, same stack; exit at t+99 s | K: **165** + 10. U: 24,275,146 K → **181** frames; old gen full. gcstw 73 %. Probe 4/28 OK during the attack (p99 25.6 s) |
| Tdef-2 | T-def | 30.0 GiB | 510 sent, 331 answered | **OOM**; exit at t+107 s | K: **167** + 10. U: 24,275,048 K → 181 frames. Probe 4/28 |
| Tdef-3 | T-def | 30.0 GiB | 486 sent, 307 answered | **OOM**; exit at t+102 s | K: **168** + 10. U: 24,275,035 K → 181 frames. Probe 3/27 |
| CB-1..3 | **CB** cheap call (V2) | 8 GiB | 400 / 400 / 400 frames of L = 128 MiB sent and answered in 37 s each | **none** 3/3 | `CallQueueLength` max **0** and in-process max **0** at every 1 s sample. Heap after full GC 488–620 MB (B + ≤ 1 frame), below the design's B + 12 frames. Same bytes at the same speed (≈ 10.8 frames/s); no backlog, so no accumulation. Probe 69–70/70 OK, p50 69–124 ms, p99 ≤ 800 ms |
| CA-1..3 | **CA** small frames, full backlog (V2) | 8 GiB | slow call, L = 1 MiB, rate 9.5/s; 4,248 / 4,408 / 4,272 sent | **none** 3/3 | `CallQueueLength` rose at ≈ 4/s (0 → 47 → 209 → … → 1,000), reached 1,000 266–286 s after the first frame and **held exactly 1,000** (the count cap; the Reader blocks in `put`) for 300 s. In-process 10. Heap after full GC **1,521–1,522 MB** = B + 1,000 × ≈ 1 MiB, flat. Probe 37–38/39–40 OK: once the queue was full its calls waited up to 128–144 s, and 1 timed out per run (`SocketTimeoutException`) |
| I1-1..3 | **I1** `ipc.server.handler.queue.size` = 1 → `maxQueueSize` = 10 (V4) | 8 GiB | as T-8G, N = 3 × N₁ = 315 sent and answered in 69–70 s | **none** 3/3 | `CallQueueLength` max **10**, in-process 10. Heap after full GC max **3,110 MB** (= B + 20 frames; design bound B + 22). Useful work: 315 completions in ≈ 69 s = **4.6/s**, the service rate 10/D_10 = 4.44/s; the T-8G runs completed 39–49 calls before failing. Probe 47–48/47–49 OK, p50 9–11 ms, p99 6.6–7.1 s while the Reader was blocked in `put` (the cost of the bound); I1-2's one probe error was at the NN stop |

**U against K.**
- *T runs.* The live 128 MiB frames counted from the dump or exit heap equal the queued plus running calls:
  8 GiB 56 = 46 + 10 / 48 + 10; 16 GiB 120 ≈ 111 + 10; default heap 181 ≈ 167 + 10. Each queued call holds 134,217,744 B
  of heap, while its parsed parameter (`GetContentSummaryRequestProto`, ≈ 20 B) and its response (≈ 77 B) are tiny.
  U/K ≈ 128 MiB per queued call, against a cap of K ≤ 1,000 that was never reached: Q_OOM was 1–17 % of it.
- *CA.* With the same call, K = 1,000 (the cap) holds only ≈ 1 GiB.
- So memory follows Q × L, not the count.

### 3.3 Deviations from the design and notes

1. **golden-4M was used** because the K1 rule required it: on golden-2M, 10/D_10 = 9.3/s was above λ/2 = 5.2/s. This
   is the design's own step, not a deviation. B is 0.48 GiB rather than the 0.3–0.45 GiB of §2.4. With B = 0.48 GiB the
   8 GiB range of §2.4 becomes A_H ≈ 53–60 frames and Q_OOM ≈ 42–49. The observed 56 frames and Q 43 / 46 / 48 fall
   inside both the original and the corrected range.
2. **Run-data path:** `/mydata/bl1-verify/V3/<run>/`, as the stage-2 brief requires, instead of `/mydata/bl1-oom/V3/<run>/`
   (§2.3/§2.5). The design treats the path as no part of the design.
3. **Dump tool.** The dumps were analysed with `harness/HprofChain.java`, a streaming HPROF reader, instead of C1's
   jhat-based `dump-analyze.sh`. jhat builds an in-memory graph that is impractical for an 8 GiB dump with 8.2 M
   objects. The classification is the one §2.6 specifies (`byte[]` of length 134217728, matched on the array, classified
   by referrer chain). The first version re-read a 64 MiB chunk for every skipped top-level record and was too slow. Its
   T8G-1 and T2G-1 analyses were stopped, both dumps were moved aside so the batch driver's delete-after-analysis step
   would not remove them, and the fixed version analysed both after the last run on an idle node (11 s and 7 s). The
   dumps were then deleted; size and sha256 prefix are kept in `dump-id.txt`. The checker was validated on a synthetic
   dump (queued `HeapByteBuffer`s in a `LinkedBlockingQueue` plus one held by a stack local): it found the
   `LinkedBlockingQueue$Node` and `ROOT_JAVA_FRAME` chains, with 0 layout mismatches on the real dumps.
4. **Heap-dump flag in one of the three T-8G runs.** §2.3 puts `-XX:+HeapDumpOnOutOfMemoryError` in the 8 GiB arms. T8G-1
   had it, and its dump gives V5 and the holder split; T8G-2 and T8G-3 ran without it to keep the runs short. Their
   holder evidence is K together with the exit heap (56 frames each, the same split as T8G-1). The flag has no effect
   before the failure.
5. **λ_T for CA was taken from K1** (9.48 → 9.5 frames/s). In T8G-1 the intake was front-loaded (≈ 66 frames within 2 s)
   and then slowed by full GCs, so it gives no clean single rate. CA's outcome does not depend on the exact rate as long
   as it is above 10/D_10 = 4.44/s; the queue grew at ≈ 4/s and reached the cap in every run.
6. **The default heap ended at Q = 165–168, below the predicted 191–236** (outcome row **O7**: Q_OOM outside the
   range, holder confirmed by K plus the exit heap). The JVM default resolved to 30.0 GiB, not ≈ 31.3 GiB. At the OOM the
   used heap was 23.2 GiB of 26.7 GiB committed: with Parallel GC's adaptive sizing, eden and survivor space cannot all
   be used for 128 MiB arrays, as C1 measured (k ≈ 204–209 at the same default heap). At 8 GiB and 16 GiB Q fell inside
   the predicted ranges.
7. **The process exited at 8 GiB too.** C1 at 8 GiB saw its `ExitUtil.terminate` die of `GC overhead limit exceeded`
   (O3). Here every OOM run reached `Exiting with status 1` and `SHUTDOWN_MSG` 1.7–3 s after the error.
8. **Sampler gaps.** In the last 5–15 s before an OOM the JMX servlet answered only intermittently (full GCs), so the K
   at the endpoint is the last sample. T8G-1's dump (46 queued) confirms the last sampled value of 48 within the arrays
   still in transit.
9. **Probe in the T runs.** Its calls queued behind the backlog: latency 7–12 s at 8–16 GiB and up to 30 s at the
   default heap, then EOF at the exit. This is the predicted "≈ Q × D/10" stall and is not a V criterion.
10. **R0's ReceivedBytes counter.** It read 1.34 GB before the T8G-1 attack began, an unexplained offset. ReceivedBytes is
    not used for any reading; λ comes from the attacker's send times.
11. **First launch attempt.** The first golden-2M launch did not start: the environment variables were not passed over
    ssh, and `run.sh` exited before creating anything. It was relaunched correctly, and nothing ran on the node from the
    failed attempt.

**Left on the node (`pc99`, 2026-12-17 13:50):**
- No process of this case: no Hadoop daemon, Java, driver, attacker, probe, sampler or `jstat`.
- `/mydata/s4/NODE-LOCK` and `/mydata/s4/DRIVER-bl1-V3.pid` were removed.
- Files under `/mydata/bl1-verify/V3/`, ≈ 1.8 GB in all:
  - `golden-2m.tar` (0.31 GB) and `golden-4m.tar` (0.62 GB);
  - 21 run folders (logs, `gc.log`, sampler and attacker JSON; distribution copies and name/data dirs deleted);
  - `harness/`, `batch.log`.
- No heap dump is kept.

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../experiments/OOM-exp/oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment` (convergence, concurrency / surge; interpretation: a
  configuration-sizing gap, i.e. a count-only queue bound with no byte accounting). Evidence per item:
  - **V1:** T-8G reached the OOM 3/3 (Q = 43 / 46 / 48) and T-def 3/3 at the shipped 30.0 GiB heap (Q = 165 / 167 /
    168). T-16G (Q = 111) and T-2G (Q ≈ 0, D2-dominated) are supporting.
  - **V2:** CB had no OOM in 3/3 runs (the same 400 × 128 MiB frames sent as fast, with a cheap call; queue 0). CA had
    no OOM in 3/3 runs (the same slow call and a full 1,000-call backlog, with 1 MiB frames; heap flat at
    B + 1 GiB).
  - **V3:** U, from the dump `byte[]` count and referrer class or from the exit heap, was measured independently of K
    (`CallQueueLength`).
  - **V4:** I1 had no OOM in 3/3 runs (queue bounded to 10 calls; useful work at the service rate).
  - **V5:** the first error and its stack (`ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)`
    ← `Reader.doRunLoop`, then `Bug in read selector!` and `Exiting with status 1`), plus the T8G-1 dump: 46 of 56
    arrays in `LinkedBlockingQueue$Node` = 77 % of the used heap, 0 in `Connection.data`.
  - **V6:** every capacity constraint was at its default in all test arms (`getconf.txt`); the queue size changed only
    in I1.
  - **V7:** the endpoint was reached from 2 GiB (ideal) up to the JVM-default heap, the largest budget tested.
- **Reason.**
  - *Trigger.* Under the default `simple` auth, a client claims an ordinary user, builds 4 million empty directories
    in its own home (a few minutes of `mkdirs`). It then pipelines `getContentSummary` calls on that tree over one
    connection, each a valid request followed by ≈ 128 MiB of zero padding. The server checks only that the frame is
    ≤ `ipc.maximum.data.length` and never checks the bytes after the parameter (R0).
  - *Mechanism.* Each call costs a handler ≈ 2.25 s, so the 10 handlers serve 4.4 calls/s, while the single Reader
    admits 9.5 frames/s. The difference waits in the call queue. Each queued `RpcCall` keeps its whole frame through
    `RpcProtobufRequest.bb`, a slice of the Reader's 128 MiB buffer.
  - *Why the cap does not help.* The queue is bounded only by count: 10 handlers × `ipc.server.handler.queue.size`
    100 = 1,000 calls, ≈ 125 GiB of frames at the default per-frame cap, more than any heap.
  - *Result.* The heap filled at ≈ 128 MiB per queued call. With 46–48 calls queued at 8 GiB and ≈ 167 at the shipped
    30 GiB default, the Reader's next 128 MiB allocation threw `OutOfMemoryError: Java heap space`. Its
    `catch (Throwable)` terminated the NameNode, so every user lost the filesystem.
  - *Attribution.* Three changes removed the OOM: the same bytes with a cheap call (no backlog), the same backlog with
    1 MiB frames (the 1,000-call cap holds only ≈ 1 GiB), and a queue bounded to 10 calls (heap ≤ B + 20 frames, the
    same useful-work rate). So the endpoint follows queue depth × frame length; the count cap never comes into play.
- **For retry:** not applicable.
- **Client type:** malicious, unchanged (header row): the trigger relies on crafted padding and deliberate pipelining.
  A careless analogue (legitimately large requests such as full block reports queued under overload) was not tested.
- **Owner notes:**
  - (a) This is the **call-queue holder** that C1 left untested: `OC-126` half (b), closed "covered by C1" on 2026-12-06.
    It is a different domain from C1's partly received frames (`Connection.data`, D3), which held 0 of the 56 arrays
    here, and from U6 and U31: the attacker read every response, and 0 arrays were in a `responseQueue` or a
    selector attachment. It shares C1's throw site and exit path.
  - (b) Only `getContentSummary` on a large own tree was tested as the slow call; any memory-light call of ≥ 1 s would
    do. The intervention used `ipc.server.handler.queue.size` = 1, which costs other clients latency (probe p99 ≈ 7 s)
    while the Reader blocks. A byte bound on queued calls would be the natural fix and was not tested.
  - (c) Kerberos/SASL deployments were not run; there the client needs a real principal.
  - (d) The ResourceManager and DataNode IPC servers share this `Server` code and were not tested.

**V1–V7 evidence table**

| Item | Met | Evidence (runs) |
|---|---|---|
| V1 Repetition | yes | T8G-1/2/3 OOM 3/3; Tdef-1/2/3 OOM 3/3 (plus T16G-1, T2G-1) |
| V2 Matched control | yes | CB-1..3 (cheap call, same frames; queue 0, no OOM); CA-1..3 (1 MiB frames, queue at the 1,000 cap for 300 s, heap B + 1 GiB, no OOM) |
| V3 Measurement | yes | T8G-1 and T2G-1 dumps (`HprofChain`: count and referrer class of `byte[134217728]`), exit heap in every OOM run, against JMX `CallQueueLength`/`NumInProcessHandler` |
| V4 Intervention | yes | I1-1..3: `ipc.server.handler.queue.size` = 1, no OOM 3/3, `CallQueueLength` ≤ 10, heap ≤ B + 20 frames, 4.6 completions/s |
| V5 Initiating failure | yes | first `OutOfMemoryError` with stack at `Server.java:2544` in `Socket Reader #1 for port 8020`; T8G-1 dump D1 = 46/56 |
| V6 Default constraints | yes | `getconf.txt` and `conf-diff.txt` in every T run: all defaults |
| V7 Acceptable budget | yes | 2, 8, 16 GiB and the JVM default 30.0 GiB, all reaching the endpoint; 8 GiB under the standing rule (≥ 512 MiB) |
