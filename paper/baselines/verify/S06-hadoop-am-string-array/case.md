# S06-hadoop — WritableUtils.readCompressedStringArray / readStringArray: a Writable RPC frame of about 200 bytes that declares a 2³¹-entry string array makes another user's MapReduce AM allocate the `String[]` before reading any entry  <!-- file: ~/bl1-verify/S06-hadoop/case.md -->

| Field | Value |
|---|---|
| Case ID | `S06-hadoop` (BL1 verification case; direction label **U** = unprotected accumulation, README "ID prefixes") |
| From | BL1 claim(s) `B017` (`hadoop-b2-07`; kit B, BL1-b code-paths prompt, ruled with the holder rule) |
| Phase-1 case file | `none` (the two sites are rows 2275 and 2276 of `experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/queue-d.csv`, tier `3-reserve`, never deep-read; no case file, no stage 4) |
| System / pinned source | Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`, = `rel/release-3.4.2`); run on the Hadoop OOM-exp nodes' built distribution `/mydata/jingsong-s4/hadoop-base` (OpenJDK 1.8.0, Parallel GC) |
| Stage 1 (design) | BL1-verify stage-1 agent (fresh, `VERIFY-STAGE1-BRIEF.md`), 2026-12-18; notes only in `~/bl1-verify/S06-hadoop/` |
| Stage 2 (verify) | pending (a fresh session) |
| Verdict | `pending` |
| Client type | malicious — a hand-made Writable RPC frame (raw socket, `RPC_WRITABLE` kind, a `Configuration` parameter whose source array declares 2,147,483,632 entries) sent to another user's MR ApplicationMaster; no stock client sends it (README scope rule, owner 2026-12-08) |

## Summary

- **Conclusion (stage 2):** pending.
- **Hypothesis under test (stage 1):** under the default `simple` authentication any network peer that reaches a
  MapReduce ApplicationMaster's IPC port can open a SIMPLE connection (no token, no service ACL) and send one
  `RPC_WRITABLE` request. The AM registers that RPC kind JVM-wide because its task-umbilical server is built on the
  default `WritableRpcEngine`. The IPC reader thread deserializes the request before any protocol or method check:
  `WritableRpcEngine.Invocation.readFields` → `ObjectWritable.readObject` loads any `Writable` the stream names →
  `Configuration.readFields` → `WritableUtils.readCompressedStringArray`, which runs `new String[in.readInt()]`
  (`WritableUtils.java:182-184`) with no bound. (`TaskReport.readFields` → `readStringArray`, `:166-168`, is the same
  allocation.) A count of 2,147,483,632 asks for one 8 GiB reference array (compressed oops) from a ≈ 200-byte frame.
- **Predicted endpoint:** `java.lang.OutOfMemoryError: Java heap space` (not the VM-limit flavour) on the AM's
  `Socket Reader #1` thread at `WritableUtils.readCompressedStringArray(WritableUtils.java:184)`, after a full GC, at the
  shipped AM heap (`-Xmx1024m`) and at every AM heap the default scheduler can grant (up to 6 GiB tried). The IPC server
  catches it (`Server.java:2887-2893`), returns `FATAL_DESERIALIZING_REQUEST` and closes the connection. The AM is
  predicted to **stay up** and the victim's job to finish. That is a caught, transient OOM endpoint in other users' work;
  owner calls in §2.9.
- **Root cause claimed:** unprotected amplification. A declared count from the wire sizes one heap allocation, and no
  control covers it: `ipc.maximum.data.length` counts the frame's bytes, not the count it declares. Interpretation:
  suspected implementation defect (legacy Writable deserialization exposed on an unauthenticated endpoint). Upstream
  closed the path incidentally after 3.4.2 (MAPREDUCE-6706, 3.4.4; §1.4).

## 1. Candidate

### 1.1 The claim (quoted from `~/bl1-verify/S06-hadoop/input.md`)

> ## Claim B017 (hadoop-b2-07)
>
> - constraint: (none named)
> - location: WritableUtils.java:168
>
> Claim text, as the analysis wrote it:
>
> > `WritableUtils.readStringArray` / `readCompressedStringArray` | `WritableUtils.java:168`, `:184`

Adjudicators (both ruled **P**), paths quoted:

> **a1:** readStringArray/readCompressedStringArray allocate String[in.readInt()] (WritableUtils.java:168,184); reachable via Configuration.readFields (Configuration.java:3957) or TaskReport.readFields (TaskReport.java:224) from MR AM Writable RPC server (TaskAttemptListenerImpl.java:158, SIMPLE auth accepted under default simple security, Server.java:3482-3487) -> Server.processRpcRequest (Server.java:2884) -> WritableRpcEngine.Invocation.readFields (WritableRpcEngine.java:156-161) -> ObjectWritable.readObject loads any Writable named in the stream (ObjectWritable.java:317-323).

> **a2:** readStringArray / readCompressedStringArray allocate new String[in.readInt()] (WritableUtils.java:166-168, :182-184) and then a claimed-length string per entry; no cap.

**Checked against the pinned source (§2.1).** Every line a1 cites holds. Three findings narrow the claim:
- **Which processes reach the site.** `RPC_WRITABLE` requests are decoded only after `WritableRpcEngine`'s static
  initializer has put the kind into the JVM-wide `Server.rpcKindMap` (`WritableRpcEngine.java:64-83`, `Server.java:274-295`).
  Otherwise `processRpcRequest` rejects the request as "Unknown rpc kind" (`Server.java:2872-2880`) before any
  deserialization. In 3.4.2 the engine is only the fallback of `RPC.getProtocolEngine` (`RPC.java:220-229`). Every RPC
  server of the shared daemons sets `ProtobufRpcEngine2`: NameNode (`NameNodeRpcServer.java:362`, `:424`, `:464`),
  DataNode (`DataNode.java:1540`), JournalNode, YARN servers through `RpcServerFactoryPBImpl.java:169`, and the JobHistory
  admin server (`HSAdminServer.java:83`, `:157`). A grep of all non-test sources finds no other reference to
  `WritableRpcEngine` or `RPC_WRITABLE`. The one server left on the default engine is the **MR AM's
  `TaskAttemptListenerImpl`** (`TaskAttemptListenerImpl.java:154-162`, no `setProtocolEngine`); `YarnChild` is its
  client. The shared daemons are therefore not reachable on this path at defaults: by code, and checked in R0 (c).
- **Other non-RPC callers** need non-default settings or are client-side. `Configuration.readFields` is called in the RM
  through `BuilderUtils.parseTokensConf` (`BuilderUtils.java:515-526`), but only under `isSecurityEnabled()`
  (`RMAppManager.java:393-399`, `RMAppImpl.java:1128-1133`, Kerberos). The other callers are client tools or optional
  tools (`TaskReport`, `QueueAclsInfo` in the job client; `FedBalanceContext`, `MountTableProcedure`). None is designed here.
- **Harm to others.** An attack on the attacker's own AM is self-limited (README 2026-12-07). The design therefore targets
  an AM of a **different user's** running job ("other users' work"). The AM's umbilical port is ephemeral
  (`yarn.app.mapreduce.am.job.client.port-range` empty). Because the kind registration is JVM-wide, the AM's
  `MRClientService` port also decodes `RPC_WRITABLE` (by code: same `Server.processRpcRequest`). That port is in the
  application report, which any user can read while `yarn.acl.enable` = false; arm A-port checks it.

### 1.2 Relation to the verified cases (`set` = `R`, `paper/baselines/reference-2026-12-17.csv`)

The claimed holder, the `String[]` of `WritableUtils.readStringArray` / `readCompressedStringArray`, is **new**: no
verified Hadoop case (C1, U2, U3, U4, C5, U6, C7, B8, B9, B10, S1, B30, U31, U11, B13, U12, B33, U34, B32) names it, and
none runs in the MR AM.
- **Same shape, different holder:** **U3** (`Token.readFields`: a claimed token length sizes `new byte[len]` on the RM's
  AM-launcher thread, `Token.java:311`) and **U34** (`FSImageFormatProtobuf.loadSecretManagerSection`: a declared key count
  in an uploaded fsimage). Both are single allocations sized by a declared length or count, as here. U3's RM path and
  U34's NameNode image path are not touched: no tokens blob, no image.
- **Shared constraint, isolated:** **C1** (`ipc.maximum.data.length` × stalled connections: the NameNode keeps up to
  128 MiB of frame buffer per stalled connection). Here the frame is complete and ≈ 200 B, so C1's holder is ≈ 200 B
  per connection. The test uses one connection at a time, and the endpoint does not depend on the frame cap. **U6/U31**
  (Responder-side responses) are not involved: no response is built beyond one error.
- **Isolation in the design:** the intervention I1 (§2.8) patches only `WritableUtils.java:166-168` and `:182-184`. The
  frame cap, the `Invocation` parameter count (`WritableRpcEngine.java:156`, sent as 1), the `ObjectWritable` array
  branch (`ObjectWritable.java:296-301`, not used) and `readCompressedByteArray`'s own declared length
  (`WritableUtils.java:37-42`, no entry is sent) stay unchanged. Those three are other uncapped declared sizes on the same
  path; the frame keeps them small so that only the claimed site gets a large count.

### 1.3 Phase-1 case and stage 4

None. queue-d rows 2275 (`WritableUtils.java:167#1`) and 2276 (`:183#1`) are the `len == -1` sentinel checks, scored
`weak:len;rhs-not-literal` in tier `3-reserve`. They were never promoted, have no case file and no stage-4 result.

### 1.4 JIRA prior art (read only; nothing posted)

Snapshot 2026-12-18, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P`), four queries:

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "readCompressedStringArray"` | 0 | — |
| q2 | `text ~ "readStringArray"` | 2 | none (HADOOP-549 NPE in `TaskReport` serialization, fixed; HADOOP-15543 bzip2 `IndexOutOfBounds`, open) |
| q3 | `text ~ "WritableRpcEngine" AND (text ~ OutOfMemoryError OR text ~ OOM OR text ~ "denial of service")` | 3 | **HADOOP-19864** (related); MAPREDUCE-5603, HADOOP-9684 off point |
| q4 | `text ~ "TaskUmbilicalProtocol" AND (text ~ OutOfMemoryError OR text ~ OOM OR text ~ malicious OR text ~ unauthenticated)` | 3 | none (MAPREDUCE-430, HADOOP-1158, HADOOP-4348 service-level authorization) |
| q5 | `text ~ "WritableUtils" AND (text ~ OutOfMemoryError OR text ~ OOM)` | 4 | none (HADOOP-10081, HADOOP-399, HADOOP-1716, MAPREDUCE-2841) |

Issues read (`/rest/api/2/issue/<KEY>`), and fix commits checked in `~/jira-s3/hadoop-history.git` with
`git merge-base --is-ancestor <c> rel/release-3.4.2` (commit messages only, no blobs fetched):

| Issue | State | What it says | Match |
|---|---|---|---|
| **MAPREDUCE-6706** "Update TaskUmbilicalProtocol to use ProtobufRPCEngine2" (2016-05-30) | Resolved, Fixed **3.4.4 / 3.5.1 / 3.6.0** (commit `2bbcae54922`, 2026-07-01, **not in 3.4.2**) | moves the umbilical off `WritableRPCEngine` so the old engine can be deprecated; no mention of security, memory or deserialization | **related**: by its title it removes the AM's use of the default Writable engine, the only server that registers `RPC_WRITABLE` at defaults (§1.1); the holder is not mentioned (an incidental fix of the path) |
| **HADOOP-19864** "Cut WritableRPCEngine" (2026-04-16) | Resolved, Fixed 3.6.0; follow-up `1cb28b65b19` "rejection of unregistered protocols" | the engine is "obsolete for over a decade"; Tez still needs it (TEZ-4708), so the engine is disabled on protobuf endpoints instead of removed | related (path closed on protobuf endpoints, e.g. the AM's `MRClientService` port; holder not mentioned) |
| **HADOOP-19930** "ObjectWritable to take interface/superclass and check before class load" (2026-06-29) | Resolved, Fixed 3.4.4 / 3.5.1 / 3.6.0 (`40433c51b48`, `536b278f3ea`, not in 3.4.2) | fail-fast type check before `ObjectWritable.loadClass` instantiates a named class; no memory or security wording | related (narrows the "any Writable named in the stream" step of a1's path; whether it rejects `Configuration` for an umbilical parameter is not checked) |

Git history of the holder (by commit message): no commit after 3.4.2 adds a bound to `readStringArray` or
`readCompressedStringArray`; the sites are unchanged, only callers moved.

Documented? `core-default.xml:2585-2590` presents `ipc.maximum.data.length` as the request-size protection. Nothing
documents that the MR AM accepts `RPC_WRITABLE` frames from unauthenticated peers.

**Stage-1 prior-art verdict:** `new` for the holder and mechanism: no issue reports a declared-count allocation in the
`WritableUtils` string-array readers or an OOM from a Writable RPC frame. The **path** was closed after 3.4.2 by
MAPREDUCE-6706 (3.4.4) and HADOOP-19864 (3.6.0), neither describing it. By stage 3-a's rule (a fix in a newer version
counts as known-fixed even when it does not describe the mechanism), this would read `known-fixed (not in 3.4.2)`.
Whether that makes the case a positive control only is an owner call (§2.9, call 4).

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation, amplification of one declared allocation**; technique notes: `bypass-playbook.md` "accounting mismatch" for the declared-count-vs-bytes ratio; worked example U3; no multiplicity, §2.4)

Paths: common = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`, app =
`hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/` (3.4.2).

1. **The AM registers `RPC_WRITABLE`.** `TaskAttemptListenerImpl.startRpcServer` builds the umbilical server with
   `new RPC.Builder(conf).setProtocol(TaskUmbilicalProtocol.class)…setSecretManager(jobTokenSecretManager).build()` and
   binds `0.0.0.0` on an ephemeral port (app `mapred/TaskAttemptListenerImpl.java:154-162`). No engine is configured for
   the protocol, so `RPC.getProtocolEngine` falls back to `WritableRpcEngine` (common `ipc/RPC.java:220-229`). Its static
   block calls `Server.registerProtocolEngine(RPC_WRITABLE, Invocation.class, …)` (`ipc/WritableRpcEngine.java:64-83`)
   into the static `rpcKindMap` (`ipc/Server.java:274-295`). Every `Server` in the AM JVM now decodes `RPC_WRITABLE`
   requests.
2. **SIMPLE connection accepted.** With a secret manager and `simple` auth the server offers `[TOKEN, SIMPLE]`
   (`Server.java:3472-3487`). A client that announces auth protocol NONE is accepted while SIMPLE is enabled
   (`Server.java:2567-2593`). The connection context's user becomes the connection user unchecked (`:2683-2692`).
   Service-level authorization is off (`hadoop.security.authorization` = false, `core-default.xml:83-84`), and
   `TaskAttemptListenerImpl` checks ACLs only when it is on (`:164-168`).
3. **Deserialization on the reader thread, before any protocol or method check.** `processOneRpc` → `processRpcRequest`
   (`Server.java:2785-2822`, `:2870-2894`) looks up the request class for the kind and calls
   `buffer.newInstance(rpcRequestClass, conf)` (`:2884`) → `RpcWritable.WritableWrapper.readFrom` → `readFields`
   (`ipc/RpcWritable.java:84-89`) → `Invocation.readFields` (`WritableRpcEngine.java:150-162`): rpcVersion, protocol and
   method names (`UTF8`), client version and hash, `parameters = new Object[in.readInt()]` (`:156`), then per parameter
   `ObjectWritable.readObject` (`:160-161`). `readObject` reads a class name and loads it (`io/ObjectWritable.java:264-268`).
   For a `Writable` it reads a second class name, instantiates it and calls its `readFields` (`:318-325`). The class is
   not checked against the protocol's signature in 3.4.2.
4. **The claimed allocation.** For `org.apache.hadoop.conf.Configuration`: `readFields` (`conf/Configuration.java:3950-3962`)
   reads a vint count of properties. For each property it reads two `Text` strings and then
   `WritableUtils.readCompressedStringArray(in)` (`:3957`): `int len = in.readInt(); … String[] s = new String[len];`
   (`io/WritableUtils.java:181-184`). The array is allocated and zeroed **before** any entry is read. For
   `org.apache.hadoop.mapreduce.TaskReport` (on the AM classpath): `readFields` reads a `TaskID`, a float, a `Text`, two
   longs, then `WritableUtils.readStringArray(in)` (`TaskReport.java:217-224` → `WritableUtils.java:165-168`), the same
   allocation. `readInt` accepts any int. `-1` means null, any other negative value gives `NegativeArraySizeException`
   (harmless), and a positive count is allocated in full.
5. **Outcome by count.** With compressed oops (every heap below 32 GiB) the array takes 16 + 4·N bytes. If it fits, the
   loop's first `readCompressedString` → `readCompressedByteArray` → `in.readInt()` (`WritableUtils.java:36-37`) hits the
   end of the frame: `EOFException`. If it does not fit, after a full GC the JVM throws `OutOfMemoryError: Java heap space`
   (N ≤ 2,147,483,645 on 64-bit HotSpot 8; above that, "Requested array size exceeds VM limit", the flavour that no
   longer counts, owner 2026-12-10, and not used here). Either way `processRpcRequest` catches the `Throwable`
   (`Server.java:2887-2893`). It logs WARN "Unable to read call parameters for client … for rpcKind RPC_WRITABLE" with the
   stack, then throws `FatalRpcServerException(FATAL_DESERIALIZING_REQUEST)`. `processOneRpc` sends the error and the
   connection closes (`:2810-2821`). The array is garbage once the stack unwinds; nothing is retained.
6. **Why the AM is predicted to survive.** The Error is caught on the reader thread, so it never reaches the AM's
   `YarnUncaughtExceptionHandler` (`mapreduce/v2/app/MRAppMaster.java:1637`). That handler would halt on an
   `OutOfMemoryError` (U3 §2.1 step 5). Another AM thread can still fail if it allocates while a *fitting* array holds the
   old generation; arm E-fit explores that (§2.8, exploratory, not counted).

No control's contract covers this allocation. `ipc.maximum.data.length` (128 MiB, `CommonConfigurationKeys.java:85`)
charges the frame's ≈ 200 bytes. Nothing bounds a declared count, and `ipc.server.read.threadpool.size` = 1
(`CommonConfigurationKeys.java:72`) only serializes requests. By the protocol this is **unprotected accumulation** of
the amplification kind: no control applies, and the only bounds are implicit (the int range and the JVM array limit).
U/K ≈ 8 GiB / 200 B ≈ 4·10⁷. The isolated variable is the **declared count N** at a fixed frame shape and one request per
run; the budget (AM heap) varies by arm.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 declared string array** (claimed holder) | `new String[len]` at `WritableUtils.java:184` (via `Configuration.java:3957`) and `:168` (via `TaskReport.java:224`); owner: the reader thread's stack; garbage when the exception unwinds | **none**: `len` is used as read; implicit bound int range, JVM limit 2,147,483,645 | one array per request (the first `EOFException`/OOM ends the request); one reader thread per server (`ipc.server.read.threadpool.size` = 1), so ≤ 1 live per AM RPC server | none | transient: allocation + zeroing (≈ 0.1–1 s for GiB sizes) | victim AM Java heap (`-Xmx` per arm); not direct memory |
| D2 request frame (C1's domain) | `Server.Connection.data` per frame | `ipc.maximum.data.length` = 134,217,728 B, hard | per connection | — | per frame | covers the ≈ 200 B frame, **not** D1 (declared count ≠ bytes) |
| D3 `Invocation.parameters` / `parameterClasses` | `new Object[in.readInt()]`, `new Class[…]` (`WritableRpcEngine.java:156-157`) | none | per request | — | transient | sent as 1: not exercised (isolation, §1.2) |
| D4 `ObjectWritable` array branch | `Array.newInstance(…, in.readInt())` (`ObjectWritable.java:296-298`) | none | per parameter | — | transient | not used (the parameter is a `Writable`) |
| D5 per-entry compressed bytes | `new byte[length]` ×2 (`WritableUtils.java:37-42`) and the gunzip output | none | per entry | — | transient | no entry sent: not exercised |
| D6 error handling | `catch (Throwable t)` (`Server.java:2887`) | not a control: turns the OOM into a fatal RPC error; the AM stays up | per request | — | — | — |

Leads only: U3's case measured the same allocate-before-read pattern in the RM. Nothing has measured the MR AM. Every
row was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** `/mydata/jingsong-s4/hadoop-base` (3.4.2 distribution), copied per arm set to
  `/mydata/jingsong-oom/S06-hadoop/hadoop` (unpatched) and `…/hadoop-i1` (I1 jar only, §2.8). OS Ubuntu 22.04, kernel
  `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show` and the NM's cgroup `memory.max` (no limit expected).
- **JDK and GC:** OpenJDK 8 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). The AM's shipped command line has only
  `-Xmx1024m`: `yarn.app.mapreduce.am.command-opts` = `-Xmx1024m` (`mapred-default.xml:1506-1507`), and
  `yarn.app.mapreduce.am.admin-command-opts` is empty (`:1523-1524`). The JDK 8 server default **Parallel GC** applies
  (NewRatio 2: old ≈ ⅔ H). Record `jcmd <am pid> VM.flags` (`UseParallelGC`, `UseCompressedOops`, `MaxHeapSize`,
  `MaxNewSize`, `OldSize`).
- **Capacity constraints (all at shipped defaults; V6):** none bounds D1 (§2.2). On the path, recorded with
  `hdfs getconf -confKey` or from the `*-default.xml`: `ipc.maximum.data.length` = 134217728 (`core-default.xml:2585-2586`);
  `ipc.server.read.threadpool.size` = 1 (`:2577-2578`); `yarn.app.mapreduce.am.job.task.listener.thread-count` = 30
  (`mapred-default.xml:1537-1538`); `yarn.app.mapreduce.am.job.client.port-range` empty (`:1544-1545`);
  `mapreduce.am.max-attempts` = 2 (`:1387-1388`); `yarn.app.mapreduce.am.resource.mb` = 1536 (`:1694-1695`);
  `yarn.scheduler.maximum-allocation-mb` = 8192 (`yarn-default.xml:474-475`); `yarn.nodemanager.resource.memory-mb` = -1
  → 8192; `yarn.nodemanager.pmem-check-enabled` / `vmem-check-enabled` = true (`:1761-1769`);
  `yarn.scheduler.capacity.maximum-am-resource-percent` = 0.1 (shipped `capacity-scheduler.xml`; the first application is
  always activated). Non-capacity: `hadoop.security.authentication` = `simple`; `hadoop.security.authorization` = false;
  `yarn.acl.enable` = false; `mapreduce.job.ubertask.enable` = false.
- **Bring-up settings (environment, not capacity):** pseudo-distributed per the stage-4 `environment.md` §4 (NameNode,
  DataNode, ResourceManager, NodeManager started one by one with `--daemon`, never `start-*.sh`); `fs.defaultFS`
  `hdfs://<fqdn>:8020`; `yarn.nodemanager.aux-services=mapreduce_shuffle` with its class (owner 2026-12-03); directories
  and hostnames under the run folder. Full `*-site.xml` diffs kept per run.
- **Budget (V7): the victim AM's Java heap**, set per arm by the **victim's own job configuration** (the AM heap is that
  user's budget, not a capacity constraint). Container size and heap together:
  - **1 GiB, shipped**: no override (`-Xmx1024m` in 1536 MiB). The shipped deployment; meets the ≥ 512 MiB rule. Main
    condition for V1–V5.
  - **2 GiB, ideal**: `-Dyarn.app.mapreduce.am.command-opts=-Xmx2048m -Dyarn.app.mapreduce.am.resource.mb=2560`.
  - **4 GiB / 6 GiB, upward search**: `-Xmx4096m` with `resource.mb=5120`; `-Xmx6144m` with `resource.mb=7168`. The
    largest AM that still leaves one 1024 MiB map container on the default 8192 MiB NM. An 8192 MiB AM would leave no map
    container, and anything larger needs a non-default `maximum-allocation-mb`.
  - Instrumentation flags are appended to the AM opts in every arm (no effect before the failure):
    `-Xloggc:<run>/gc-am.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; the 1 GiB
    test arms also get `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` (HotSpot dumps at the throw even when
    the Error is caught).
  - Direct memory: not involved. Container: the NM's pmem/vmem monitor at the shipped ratio is part of the deployment;
    a refused allocation adds no RSS.
- **Other daemons** (bystanders): NN, DN, RM and NM each with `HADOOP_HEAPSIZE_MAX=1g`, recorded.

### 2.4 Ceiling arithmetic

- **C (contract):** none. Implicit per-request bound: one array of ≤ 16 + 4 × 2,147,483,645 B ≈ 8 GiB.
- **Multiplicity:** one declared array per request; one reader thread per RPC server, so requests on one server are
  serial. Σ live D1 ≤ 1 array per server, transient. **No concurrency arm.**
- **Baseline B:** a running AM with a few tasks; used heap after full GC expected 40–150 MiB (measured in R0 with
  `jcmd GC.class_histogram`, which forces a full GC, so it is run only before the driver).
- **Counts used:** N_T = **2,147,483,632** → 16 + 8,589,934,528 = 8,589,934,544 B (≈ 8.0 GiB), below the VM limit, so
  "Java heap space". N_C = **67,108,864** (2²⁶) → 268,435,472 B (256 MiB).
- **Prediction per budget** (old max ≈ ⅔ H; the array must fit in one generation):

  | AM heap H | old max ≈ | N_T (T arms) | N_C (C-fit) |
  |---|---|---|---|
  | 1 GiB (shipped) | 683 MiB | OOM "Java heap space" after `Full GC (Allocation Failure)`; caught; AM up | allocated (OU + 262,144 KiB), `EOFException`, caught; AM up |
  | 2 GiB | 1365 MiB | OOM, as above | (not run) |
  | 4 GiB | 2731 MiB | OOM, as above | (not run) |
  | 6 GiB | 4096 MiB | OOM, as above (8 GiB > the whole heap) | (not run) |

  Largest budget predicted to reach the endpoint: **every AM heap the default scheduler grants** (6 GiB tried). By
  arithmetic N_T is refused up to H ≈ 12 GiB (old ≈ ⅔ H < 8 GiB), and the shipped scheduler caps the AM at 8192 MiB.
- **Matched control C-fit:** 256 MiB ≈ 0.43 × the 1 GiB threshold (old max − B ≈ 530–640 MiB), inside the 30 % margin.
- **Ratio to the counted bytes:** frame ≈ 200 B (`ipc.maximum.data.length` sees these), declared ≈ 8 GiB.

### 2.5 Workload and environment

- **Node:** one free node of `pc91`, `pc82`, `pc72`, `pc75`, `pc99`; take `/mydata/s4/NODE-LOCK` (HANDOFF rules). One
  node: NN + DN + RM + NM; the victim job, the attacker driver and the samplers run on the same node against its FQDN.
  Run data under `/mydata/jingsong-oom/S06-hadoop/<run>/`, never `/proj`. Fresh configuration, name/data directories and
  logs for every run (clean start), so every run has a fresh victim AM JVM.
- **Victim workload** (user `victim`, `HADOOP_USER_NAME=victim`): the shipped sleep job,
  `hadoop jar share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar sleep -m 4 -r 1 -mt 90000 -rt 10000`,
  plus the arm's AM heap options (§2.3). Expected ≈ 2–3 min to SUCCEEDED in the control CW. The job id, the AM container
  id and the AM pid (`pgrep -f 'MRAppMaster'` under the container's process tree) are recorded.
- **Port discovery** (recorded per run):
  - (i) **umbilical port**: from a running task's command line (`ps -eo args | grep '[Y]arnChild'` → `YarnChild <host>
    <port> attempt_…`). This is a diagnostic aid: an attacker on another host would scan the NM host's ports.
  - (ii) **`MRClientService` port**: `yarn application -status <appId>` as user `mallory` ("RPC Port" in the report),
    the step any user can take while `yarn.acl.enable` = false. Used by A-port.
- **Attacker driver** `harness/WritableClaim.java` (compiled with `javac -cp $(hadoop classpath)`; runs as user
  `mallory`; a raw `java.net.Socket`, not the Hadoop client). Per connection it sends:
  1. the connection header `hrpc`, version 9, service class 0, auth protocol 0 (NONE);
  2. one length-prefixed frame of `RpcRequestHeaderProto` (kind `RPC_WRITABLE`, op `RPC_FINAL_PACKET`, call id −3,
     16-byte client id) plus `IpcConnectionContextProto` (effective user `mallory`, protocol
     `org.apache.hadoop.mapred.TaskUmbilicalProtocol`), built with `ProtoUtil.makeRpcRequestHeader` /
     `makeIpcConnectionContext` and `writeDelimitedTo`;
  3. one request frame: `RpcRequestHeaderProto` (kind `RPC_WRITABLE`, call id 0) followed by the Writable bytes of an
     `Invocation`, written with `DataOutputBuffer`: `long` rpcVersion 2, `UTF8` protocol name, `UTF8` method `ping`,
     `long` 19, `int` 0, `int` **1** parameter, then the parameter per `--site`:
     - `--site conf` (default, `:184`): `UTF8 "org.apache.hadoop.conf.Configuration"` twice (declared and instance
       class), vint 1 property, `Text "k"`, `Text "v"`, `int` **N**, and nothing more.
     - `--site taskreport` (`:168`): `UTF8 "org.apache.hadoop.mapreduce.TaskReport"` twice; the prefix written by a real
       `TaskID.write` (`job_1_0001`, MAP, 0), `float` 0, `Text.writeString("x")`, `long` 0, `long` 0; then `int` **N**.
     - `--wellformed`: as `--site conf` with N = 2 and two `int −1` (null) entries. The parse completes; the invoker then
       rejects the unknown call.
  The driver logs the frame hex and length, the send time (epoch ms), the server's error response (class, message, RPC
  error code) and the close, waits ≤ 30 s for the response, and sends exactly one request per run unless the arm says
  otherwise.
- **Sequence per run:** configure → start NN, DN, RM, NM → submit the victim job → wait until ≥ 1 map is RUNNING (task
  command line visible) → R0 only: baseline histogram → start the samplers → 15 s baseline → driver → 60 s hold → wait
  for the victim job's final state (≤ 5 min) → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability (1 run, 1 GiB):**
    - (a) `--wellformed` → a non-fatal RPC error to the client (no such method/protocol version), the connection stays
      open, no WARN "Unable to read call parameters": the `RPC_WRITABLE` path is reached on a SIMPLE connection.
    - (b) `--site conf`, N_C → `jstat` OU + ≈ 262,144 KiB at the send, WARN with `java.io.EOFException` from
      `readCompressedByteArray`: the array is allocated in full before the read.
    - (c) the T frame to the **NameNode** (8020) and the **ResourceManager** (8032) → WARN "Unknown rpc kind RPC_WRITABLE"
      on each, no allocation, daemon up: the shared daemons do not decode the kind at defaults (§1.1).
    - (d) measure B.
  - **T arms (test):** one crafted request per run to the umbilical port; budgets and repetitions in §2.8.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <am pid> 100` (EU, OU, OC, YGC, FGC); `gc-am.log`: `Full GC (Allocation Failure)` just before a heap-space OOM, an OU step of the array size for a fitting count | 100 ms / each GC | yes |
| **U, site and holder** | the WARN stack in the AM `syslog` (thread `Socket Reader #1 for port <p>`, top frame `WritableUtils.readCompressedStringArray(WritableUtils.java:184)` or `readStringArray(…:168)`); 1 GiB T arms: heap dump at the OOM → used heap ≈ B, no other large holder (the requested array never exists); `jcmd GC.class_histogram` once before the driver (R0, first run of each budget) | at OOM / once | yes |
| **U, process** | `/proc/<am pid>/status` VmRSS, VmHWM | 1 s | yes |
| **K** | nothing counts D1. Counted side: the frame length (driver log); `ipc.maximum.data.length` is the only limit that sees it | per request | it is the counted side |
| **Endpoint** | AM `syslog` WARN "Unable to read call parameters … rpcKind RPC_WRITABLE" with `java.lang.OutOfMemoryError: Java heap space`; driver: error code `FATAL_DESERIALIZING_REQUEST`, message "IPC server unable to read call parameters: Java heap space"; heap-dump file (1 GiB arms); AM `stderr`/`syslog` for any `YarnUncaughtExceptionHandler` FATAL / "Halting due to Out Of Memory Error" (predicted absent) | after the run | — |
| **Victim harm** | AM pid alive through the hold (`kill -0` every 1 s); job final state and wall time (`mapred job -status`) against CW; task attempt failures; AM attempts (`yarn applicationattempt -list`) | 1 s / at end | — |
| **Shared daemons** | NN/RM/NM pids alive; NM log for the AM container's exit code | 1 s | — |

Clocks: one node; daemon logs are UTC, shell logs local. The sampler, driver and victim monitor write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at 1 GiB the driver's request is answered within ≈ 1–3 s with
`FATAL_DESERIALIZING_REQUEST` "IPC server unable to read call parameters: Java heap space", and the connection closes.
The AM `syslog` shows WARN `org.apache.hadoop.ipc.Server: Unable to read call parameters for client <ip>on connection
protocol org.apache.hadoop.mapred.TaskUmbilicalProtocol for rpcKind RPC_WRITABLE` with
`java.lang.OutOfMemoryError: Java heap space` and the stack:
`WritableUtils.readCompressedStringArray(WritableUtils.java:184)`
← `Configuration.readFields(Configuration.java:3957)`
← `ObjectWritable.readObject(ObjectWritable.java:324)`
← `WritableRpcEngine$Invocation.readFields(WritableRpcEngine.java:160)`
← `RpcWritable$WritableWrapper.readFrom(RpcWritable.java:89)`
← `RpcWritable$Buffer.newInstance`
← `Server$Connection.processRpcRequest(Server.java:2884)`.
`gc-am.log` shows `Full GC (Allocation Failure)` immediately before; a heap dump is written with used heap ≈ B. The AM
stays up, no FATAL line appears, and the victim job reaches SUCCEEDED with no failed attempt, within 10 % of CW's wall
time. The NN, RM and NM are untouched. The same holds at 2, 4 and 6 GiB (no dump).

| # | Observation | Reading |
|---|---|---|
| O1 | caught `Java heap space` OOM on the AM reader thread with the predicted stack; AM up; victim job succeeds | **mechanism confirmed; endpoint: caught OOM in another user's AM, no service loss**. With V1–V7 met this is `verified-OOM · deployment`, subject to owner calls 1–2 (§2.9) for the verdict |
| O1+ | as O1, and the AM then dies (`YarnUncaughtExceptionHandler` halt from another thread, or a container kill) or the victim job fails or is retried | stronger endpoint: process or work lost for another user; report it as such |
| O2 | the allocation succeeds (`EOFException`) at a budget predicted to fail | compressed oops off or the heap larger than recorded: check `VM.flags`; mechanism refuted if `UseCompressedOops` is on and H < 8 GiB |
| O3 | "Unknown rpc kind" from the AM, or an auth or "connection context" rejection before `processRpcRequest` | path not reachable at defaults → false positive if the frame is verified well-formed (R0 (a) is the check) |
| O4 | `ObjectWritable.loadClass` or `newInstance` fails for the named class (`ClassNotFoundException`, cast error) | path variant refuted for that site; try the other `--site` once; false positive if both fail |
| O5 | the victim job never runs a task or the AM never starts | invalid run: fix the environment and rerun |
| O6 | the OOM appears on another thread first, or a "VM limit" message | record the thread and message; check N and the JDK limit |

**Stopping budget.** Per run: the endpoint plus the 60 s hold and the victim job's end (≤ 5 min after the send), or 10 min
from cluster start without a running map (then O5). Whole stage 2: ≤ 30 runs and ≤ 3 h of node time (≈ 4–5 min per run
plus ≈ 15 min to build the I1 jar and compile the driver). No escalation after an OOM beyond the listed budgets. After
every run: no Hadoop daemon, AM or task left (`ps -eo pid,cmd | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[M]RAppMaster|[Y]arnChild'`),
driver and samplers stopped, heap dumps analysed then deleted (keep size, sha256 prefix and findings).

### 2.8 Controls and intervention

All at the shipped 1 GiB AM heap unless stated; same build and flags, fresh cluster, victim job running.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-1G** test (shipped) | 3 | defaults | 1 request, `--site conf`, N_T, to the umbilical port | O1 in 3/3 |
| **T-2G** test (ideal) | 3 | defaults; victim AM `-Xmx2048m`, 2560 MiB | as T-1G | O1 in 3/3 |
| **T-4G, T-6G** upward | 1 each | defaults; AM 4096/5120, 6144/7168 | as T-1G | O1; reports the largest budget reached |
| **C-fit** count below headroom (V2) | 3 | defaults | 1 request, `--site conf`, N_C | no OOM; `jstat` OU + ≈ 262,144 KiB at the send (U measured), WARN with `EOFException`, AM up, job SUCCEEDED |
| **CW** well-formed (V2, attribution) | 3 | defaults | 1 request, `--wellformed` | no OOM; a non-fatal RPC error, heap flat (< 5 MiB step), AM up, job SUCCEEDED; gives the wall-time reference |
| **I1** intervention: bound the claimed count (V4) | 3 + 1 | diagnostic build: in `WritableUtils.readStringArray` and `readCompressedStringArray`, `if (len < -1 \|\| len > (1 << 20)) throw new IOException("string array length " + len + " out of range");` before the `new String[len]`. Nothing else changes (frame cap, `Invocation`, `ObjectWritable`, `readCompressedByteArray`). Diff saved as `harness/i1/string-array-cap.diff`; built with `mvn -o -pl hadoop-common-project/hadoop-common package -DskipTests -Dmaven.javadoc.skip=true` on a `copy-source.sh` copy; the jar replaces `share/hadoop/common/hadoop-common-3.4.2.jar` in `hadoop-i1` (check the AM's `launch_container.sh` classpath and the jar's sha256). The unmodified build must still give O1 (T arms). | 3 × the T-1G request; 1 × the A-168 request | no OOM; WARN "Unable to read call parameters" with `java.io.IOException: string array length 2147483632 out of range`, no full GC at the send, heap flat, AM up, job SUCCEEDED |
| **I1-CW** throughput | 1 | I1 build | `--wellformed` | as CW: the victim job completes at CW's wall time ± 10 % (the bound does not stop legitimate work) |
| **A-168** second claimed site | 1 | defaults | `--site taskreport`, N_T | O1 with top frame `WritableUtils.readStringArray(WritableUtils.java:168)` ← `TaskReport.readFields(TaskReport.java:224)` |
| **A-port** discoverable port (supporting; for stage 3-b) | 1 | defaults | the T-1G request to the `MRClientService` RPC port from `yarn application -status` as `mallory` | O1 on that server's reader thread (the kind is registered JVM-wide). If it gives "Unknown rpc kind" or an auth error, record it; only the umbilical port then carries the case |
| **E-fit** exploratory, not counted | 1 | defaults | 120 requests, 1 per second on fresh connections, `--site conf` with N sized per request from the last `jstat` sample so that 16 + 4N ≈ (OC − OU) − 32 MiB (the array fits and fills the old generation while it is zeroed) | no load-bearing prediction. Record any `OutOfMemoryError` on another AM thread, an AM halt or container kill, task or job failure, and GC time. Any of these is reported as O1+ evidence for the owner, not as V1 |

V-mapping:
- V1 = T-1G and T-2G (3/3 each).
- V2 = C-fit and CW (3 each).
- V3 = the `jstat`/GC-log OU step of the declared size (R0 (b), C-fit) and the dump at failure, against the ≈ 200 B frame
  (the only counted quantity).
- V4 = I1 (4 runs), with I1-CW for throughput.
- V5 = the WARN stack, `gc-am.log` and the heap dump (1 GiB).
- V6 = every capacity setting at its default in the T arms (§2.3).
- V7 = the AM heap at the shipped 1 GiB (≥ 512 MiB), the ideal 2 GiB, and up to 6 GiB.

### 2.9 Owner calls the verdict depends on (stated before any reading)

1. **Victim = another user's MR AM.** The AM is a per-job process, not a shared daemon. The design counts it under the
   README's "or other users' work" (harm-to-others rule, 2026-12-07); an attack on the attacker's own AM would be
   self-limited and is not designed. The shared daemons do not decode `RPC_WRITABLE` at defaults (§1.1, R0 (c)).
2. **A caught, transient OOM with no service loss.** The predicted O1 is the 2026-12-06 "single allocation the JVM
   refuses … `Java heap space` for one oversized request" flavour, caught by the IPC reader (also covered by "a caught OOM
   counts"). The heap is not pinned and the victim's job is predicted to succeed. Whether O1 alone meets "harm to others"
   is the owner's call; E-fit reports whether the same trigger costs the victim its AM or job.
3. **Network position.** The trigger needs TCP access to the NM host's ephemeral AM ports (cluster network, or the
   attacker's own task container as a job submitter) and no credentials under `simple` auth (README "reachable
   interfaces", 2026-12-07). Stage 3-b records the level.
4. **Fixed incidentally upstream.** MAPREDUCE-6706 (3.4.4) moves the umbilical to protobuf and HADOOP-19864 (3.6.0)
   disables the Writable engine on protobuf endpoints (§1.4). Neither describes the mechanism. The pinned 3.4.2 is
   affected by code; the playbook's "known-fixed → positive control only" may apply.

`sha256 of §1–§2 at freeze: 5310f83dd4ac592bd41596b54cbbf1a560012baab19440b97d7a3fa7ad8ae797` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
