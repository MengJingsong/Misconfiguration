# S03-hadoop — `BytesWritable.readFields`: one crafted Writable-RPC call (≈ 0.2 KiB) that declares a 2 GiB `BytesWritable` makes another user's MapReduce ApplicationMaster allocate it on its IPC Reader thread before any byte is read  <!-- file: ~/bl1-verify/S03-hadoop/case.md (BL1 scope screen, DESIGN.md §9 Amendment 12 (b); stage 1 only) -->

| Field | Value |
|---|---|
| Case ID | `S03-hadoop` (BL1 scope-screen case, DESIGN.md Amendment 12 (b); direction label **U** = unprotected accumulation, amplification of a single declared allocation, as `hadoop:U3`: README "ID prefixes", "Unprotected results") |
| From | BL1 claim(s) `B004` (hadoop-b1-05, kit B, BL1-b code-paths prompt) |
| Phase-1 case file | `none`. The constraint has two phase-1 queue rows with no case file (`experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/queue-abc.csv` order 867, `C:…/io/BytesWritable.java:41#1`, and order 1033, `E:…/io/BytesWritable.java:134#1`, both band B, `case_file` empty; searched 2026-12-18). Related phase-1 candidate row: `hadoop:OC-144` (the same `BytesWritable.readFields` reached from `FSEditLogOp.RenameOp`; `skipped: needs corrupt input (operator-side: edit log)`, re-triage 2026-12-07) — a different, out-of-scope route (§1.3) |
| System / pinned source | Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`, `pom.xml:21`); stage 2 runs the built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on a Hadoop OOM-exp node; OpenJDK `1.8.0_514` (Parallel GC) |
| Stage 1 (design) | fresh BL1-verification stage-1 agent, 2026-12-18 (written outside the repository: `~/bl1-verify/S03-hadoop/`; nothing run, no node logged in to; JIRA read only) |
| Stage 2 (verify) | not run (scope screen: stage 1 only, Amendment 12 (b)) |
| Verdict | `pending` — **design: in scope, designed** (default constraints; the victim is another user's MapReduce AM, i.e. other users' work; any-user-name trigger under `simple` auth). Owner call flagged in §2.7 (the predicted endpoint is a *caught* `Java heap space` error that the AM survives) |
| Client type | malicious — a hand-made Writable-RPC (`RPC_WRITABLE`) frame naming `org.apache.hadoop.io.BytesWritable` as a call parameter with a declared length of 2³¹ − 1 and no data, sent with a raw Hadoop IPC client to the AM's task-listener port; no stock client sends it. No careless analogue: the stock umbilical client never sends a `BytesWritable` |

## Summary

- **Conclusion:** pending (stage 1 only).
- **Hypothesis under test:** `BytesWritable.readFields` takes its size from the stream (`in.readInt()`, `BytesWritable.java:187`)
  and `setSize` grows the backing array to `min(MAX_ARRAY_SIZE, 1.5 × size)` with `Arrays.copyOf` (`:131-138`, `:155-160`)
  **before** `readFully` (`:188`). In Hadoop 3.4.2 the MapReduce ApplicationMaster's task-listener RPC server
  (`TaskAttemptListenerImpl.java:158-163`) uses the default `WritableRpcEngine` (`RPC.java:220-230`), so the AM JVM registers
  the `RPC_WRITABLE` kind (`WritableRpcEngine.java:63-83`). The IPC Reader thread deserialises an `RPC_WRITABLE` request
  (`Server.java:2869-2893`) through `WritableRpcEngine.Invocation.readFields` (`WritableRpcEngine.java:150-163`) →
  `ObjectWritable.readObject`, which instantiates **any Writable class the stream names** (`ObjectWritable.java:318-325`), before
  any protocol, method or version check. Under the default `simple` authentication any claimed user name is accepted
  (`Server.java:3470-3490`; service authorisation off, `core-default.xml:83-84`). One frame of ≈ 0.2 KiB therefore makes the
  AM's single Reader thread request one `byte[2,147,483,639]` (2 GiB).
- **Predicted endpoint:** at the shipped AM heap (`yarn.app.mapreduce.am.command-opts` = `-Xmx1024m`, `mapred-default.xml:1506-1507`)
  and up to ≈ 3 GiB, the JVM refuses the array: `java.lang.OutOfMemoryError: Java heap space` at
  `Arrays.copyOf` ← `BytesWritable.setCapacity(:158)` on thread `Socket Reader #1 for port <P_u>`. It is **caught** by
  `processRpcRequest`'s `catch (Throwable)` (`Server.java:2887-2893`), answered as `FATAL_DESERIALIZING_REQUEST`, and the
  connection is closed: the AM is predicted to **stay up** and the victim's job to finish. Not the VM-limit flavour: the
  clamp to `Integer.MAX_VALUE − 8` (HADOOP-15524, in 3.4.2) keeps the request below HotSpot's largest `byte[]`.
- **Root cause claimed:** unprotected amplification: the length a remote client declares drives one heap allocation with no
  bound (≈ 10⁷ × the bytes sent). `ipc.maximum.data.length` bounds the frame's bytes, not the length declared inside it.
  Interpretation: suspected implementation defect (deserialisation of an arbitrary Writable before dispatch). Upstream removed
  the route after 3.4.2 without naming this OOM (MAPREDUCE-6706, HADOOP-19864 follow-up; §1.4).

## 1. Candidate

### 1.1 The claim (quoted from `~/bl1-verify/S03-hadoop/input.md`)

Kit B (BL1-b, the code-paths prompt; ruled with the holder rule).

> **Claim B004 (hadoop-b1-05)**
> - constraint: MAX_ARRAY_SIZE
> - location: .../io/BytesWritable.java:187
>
> Claim text, as the analysis wrote it:
>
> > `BytesWritable.readFields` (int size → `setSize`, which grows by 1.5x up to `MAX_ARRAY_SIZE`) | `.../io/BytesWritable.java:187` → `Arrays.copyOf` at `:158`

### 1.2 Adjudicators (both ruled **P**)

- **a1:** "BytesWritable.readFields sizes 1.5x the stream's int (BytesWritable.java:186-187 -> setSize :133 -> Arrays.copyOf :158)
  before reading; reachable from MR AM Writable RPC server (TaskAttemptListenerImpl.java:158, SIMPLE auth accepted under default
  simple security, Server.java:3482-3487) -> Server.processRpcRequest (Server.java:2884) -> WritableRpcEngine.Invocation.readFields
  (WritableRpcEngine.java:156-161) -> ObjectWritable.readObject loads any Writable named in the stream (ObjectWritable.java:317-323)
  -> BytesWritable.readFields, and from SequenceFile readers of crafted files; MAX_ARRAY_SIZE is the JVM limit, not a cap."
- **a2:** "BytesWritable.readFields -> setSize(in.readInt()) (BytesWritable.java:187) -> setCapacity Arrays.copyOf to
  min(MAX_ARRAY_SIZE, 1.5x size) (:131-135, :158) before readFully; MAX_ARRAY_SIZE is only the JVM array limit, not a memory cap."

(Adjudicator file paths are as given in `input.md`; it quotes their evidence and names them a1 and a2 only.)

Re-read at the pinned source for this design (all paths under `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`
unless stated): `io/BytesWritable.java:41` (`MAX_ARRAY_SIZE = Integer.MAX_VALUE - 8`), `:131-138` (`setSize`: if `size >
capacity`, `setCapacity((int) min(MAX_ARRAY_SIZE, 3L*size/2))`), `:155-160` (`setCapacity` → `Arrays.copyOf(bytes, capacity)`
at `:158`), `:184-189` (`readFields`: `setSize(0); setSize(in.readInt()); in.readFully(bytes, 0, size)`). A negative size
leaves the capacity unchanged (`size > capacity` is false) and fails harmlessly in `readFully`. The claim's route (a1) is
confirmed at `ipc/Server.java:2869-2893`, `ipc/WritableRpcEngine.java:150-163`, `io/ObjectWritable.java:262-325`. Of a1's two
routes, this design uses the RPC one; the SequenceFile one is not designed (§1.3).

### 1.3 Relation to the verified cases (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv`)

The claimed holder (`BytesWritable.bytes`, sized from a declared length, in the MR AM) is **new**: no verified Hadoop case
has it, and no verified case has the MR AM as its victim. The nearest verified cases and how the design keeps them out:

| Verified case | Its holder | Relation | Isolation in this design |
|---|---|---|---|
| `hadoop:U3` (`Token.readFields--amlauncher-claimed-token-length-halts-rm`) | `Token.identifier` `byte[]` sized from a vint in a submitted AM tokens blob, ResourceManager launcher thread | **same shape** (one declared length → one allocation before reading; the `Java heap space` flavour at small heaps), **different holder, daemon and route** | the frame carries no `Token`/`Credentials`; no application is submitted by the attacker; the endpoint must show `BytesWritable.setCapacity` as the allocating frame in the AM, not in the RM |
| `hadoop:C1` (`ipc.maximum.data.length--stalled-frame-per-connection`) | `Server.Connection.data` frame buffer (`Server.java:2541-2544`), one per stalled connection | same RPC layer; C1's holder is the frame, this claim's is an object decoded from it | every frame is complete and ≈ 0.2 KiB (`checkDataLength`, `Server.java:2446-2455`, passes; the frame buffer is ≤ 1 KiB); one frame per connection, closed by the server after its fatal reply; no stalled connection |
| `hadoop:U6` / `hadoop:U31` (response retention) | built responses kept per connection | not engaged | the only response is one small error reply per connection, and the driver reads it |
| BL1 `V3` (call-queue frames; not an `R` row, listed for completeness) | whole request frames in the call queue | not engaged | the request fails in the Reader before `callQueue.put`; handlers stay idle |

Out of scope routes of the same holder, not designed: `hadoop:OC-144` (edit log, `FSEditLogOp.RenameOp`; operator-side
input, README scope rule 2026-12-07) and a1's "SequenceFile readers of crafted files" (a reader runs in the process of
whoever reads the file. No shared daemon on the default deployment reads a user-supplied `SequenceFile` with
`BytesWritable` keys or values, so the OOM would be the reader's own, which is self-limited: README "harm to others only").

### 1.4 JIRA prior art (read only; nothing posted; snapshot 2026-12-18)

JIRA REST search, `project in (HADOOP, HDFS, YARN, MAPREDUCE)`, requests ≥ 2 s apart:

| # | JQL (abridged) | Hits | Closest |
|---|---|---|---|
| Q1 | `text ~ "BytesWritable" AND text ~ "OutOfMemoryError"` | 6 | HADOOP-15524 |
| Q2 | `text ~ "BytesWritable readFields"` | 10 | HDFS-6885, MAPREDUCE-15, MAPREDUCE-21 (related only) |
| Q3 | `(text ~ "WritableRpcEngine" OR text ~ "TaskUmbilicalProtocol") AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 5 | HADOOP-19864 → MAPREDUCE-6706, HADOOP-19930 |
| Q4 | `key in (MAPREDUCE-6706, HADOOP-19930, HADOOP-19864, TEZ-4708)` (follow links) | 4 | — |

| Issue | What it is | Match level | State; fix vs `rel/release-3.4.2` (history clone `~/jira-s3/hadoop-history.git`) |
|---|---|---|---|
| HADOOP-15524 "BytesWritable causes OOME when array size reaches Integer.MAX_VALUE" | `setSize` asked for `Integer.MAX_VALUE` → "Requested array size exceeds VM limit"; fix clamps to `MAX_ARRAY_SIZE` | **related** (same method; it bounds the array to the JVM limit, not the declared length; no remote or untrusted input discussed) | fixed 3.4.0; **in 3.4.2** (`BytesWritable.java:41`, `:134`). Effect here: the endpoint is the counted `Java heap space` flavour, never the VM-limit one |
| MAPREDUCE-6706 "Update TaskUmbilicalProtocol to use ProtobufRPCEngine2" | moves the umbilical off `WritableRpcEngine` (motivation: deprecation, no OOM or security text) | **related → removes this route** (fixed incidentally) | fixed 3.4.4 / 3.5.1 / 3.6.0, resolved 2026-04-16; commits `caf761da697` (trunk), `2bbcae54922` (branch-3.4) **not** ancestors of `rel/release-3.4.2` (nor of 3.4.3 or 3.5.0) |
| HADOOP-19864 "Cut WritableRPCEngine" + follow-up PR #8470 (`4b224cdedcf`, `1cb28b65b19`) | removes the engine (3.6.0); the follow-up makes `processRpcRequest` reject an RPC kind with no protocol registered on that server "without deserialization": code comment "This prevents deserialization of untrusted payloads for unsupported kinds" | **related** (names the route, untrusted deserialisation, no holder or OOM) | fixed 3.6.0 / branch-3.4 backport; **not** in 3.4.2 |
| HADOOP-19930 "ObjectWritable to take interface/superclass and check before class load" | validates the class named in the stream against the declared type | **related** (would refuse `BytesWritable` where the parameter type is not one; not about memory) | fixed 3.4.4 / 3.5.1 / 3.6.0; `40433c51b48` **not** in 3.4.2 |
| HDFS-6885, MAPREDUCE-15, MAPREDUCE-21 | edit-log misuse / corrupt SequenceFile records / `NegativeArraySizeException` | related only (other routes, corrupt input) | — |

`BytesWritable.readFields` is unchanged on `trunk` (history clone, `trunk` 2026-12-08: `:185-189` as in 3.4.2), so the holder
has no fix. **Stage-1 verdict: `new` for the holder** (no exact or partial issue). The route is **fixed incidentally after the
pinned release**, which stage 3-a would label `known-fixed (not in 3.4.2)` (playbook 3-a step 4, incidental fixes count). That
is not a reason to skip a given candidate. The pinned release still ships the route.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — amplification of a single declared allocation**; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" for declared-vs-sent bytes, as `hadoop:U3`; multiplicity only as a supporting arm, §2.4)

Paths: common = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`; MR app =
`hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-app/src/main/java/org/apache/hadoop/` (3.4.2).

1. **The AM registers `RPC_WRITABLE`.** `TaskAttemptListenerImpl.startRpcServer` builds the umbilical server with
   `new RPC.Builder(conf).setProtocol(TaskUmbilicalProtocol.class)…setSecretManager(jobTokenSecretManager).build()` (MR app
   `mapred/TaskAttemptListenerImpl.java:155-163`) and sets no engine. `RPC.getProtocolEngine` then defaults to
   `WritableRpcEngine` (common `ipc/RPC.java:220-230`), whose static initialiser registers `RPC_WRITABLE` → `Invocation` in the
   JVM-wide `Server.rpcKindMap` (`ipc/WritableRpcEngine.java:63-83`, `ipc/Server.java:274-301`). The server's own request class is
   `null` (`WritableRpcEngine.java:501`), so `getRpcRequestWrapper` uses that map (`Server.java:302-308`). The AM's
   `MRClientService` server (`MRClientService.java:115-126` → `RpcServerFactoryPBImpl.java:165-176`, `ProtobufRpcEngine2`,
   request class `null`, `ProtobufRpcEngine2.java:485`) reads the same JVM-wide map, so it is predicted to deserialise
   `RPC_WRITABLE` requests too (reachability check R0(c); the HADOOP-19864 follow-up describes exactly this). Shared daemons
   (NameNode, DataNode, RM, NM) build every server with `ProtobufRpcEngine2` (`new RPC.Builder` sites: `NameNodeRpcServer.java:362,424,464`,
   `DataNode.java:1540`, `RpcServerFactoryPBImpl.java:169`, …), so they are predicted to answer "Unknown rpc kind" (R0(d)).
2. **Connection under `simple` auth.** `hadoop.security.authentication` = `simple` (node-requirements "Default deployment").
   `getAuthMethods` puts TOKEN first (a secret manager is set) and then the configured method, SIMPLE (`Server.java:3470-3490`).
   A client with no job token connects with SIMPLE as any claimed user. `authorizeConnection` checks ACLs only when
   `hadoop.security.authorization` is true (default false, `core-default.xml:83-84`; `TaskAttemptListenerImpl.java:165-169`).
3. **Deserialisation on the Reader.** Each server has `ipc.server.read.threadpool.size` = 1 Reader (`core-default.xml:2577-2578`;
   neither builder sets readers). The Reader reads the 4-byte length, checks it against `ipc.maximum.data.length` = 128 MiB
   (`Server.java:2539-2544`, `:2446-2455`), reads the frame, and calls `processOneRpc` (`:2555`) → `processRpcRequest(header, buffer)`
   (`:2808`). There, `buffer.newInstance(Invocation.class, conf)` (`:2884`) → `RpcWritable.Buffer.getValue` (`ipc/RpcWritable.java:187-191`)
   → `WritableWrapper.readFrom` (`:83-95`, a `DataInputStream` over the frame bytes) → `Invocation.readFields`
   (`WritableRpcEngine.java:150-163`): `rpcVersion` (long), protocol name and method name (`UTF8`, ≤ 64 KiB each), client
   version (long), methods hash (int), `parameters = new Object[in.readInt()]` (`:156`, set to 1 here), then
   `ObjectWritable.readObject` (`:161`). That reads the declared class name; for a non-primitive, non-array, non-String,
   non-enum, non-protobuf class it reads an instance class name, loads it (`io/ObjectWritable.java:318-322`), creates it with
   `WritableFactories.newInstance` and calls `writable.readFields(in)` (`:324`).
4. **The claimed allocation.** For instance class `org.apache.hadoop.io.BytesWritable`, `readFields` (`io/BytesWritable.java:185-188`)
   reads the declared size s and calls `setSize(s)`, which requests capacity c = min(2,147,483,639, ⌊3s/2⌋) via `Arrays.copyOf`
   (`:134-135`, `:158`). The JVM zero-fills it. Only then does `readFully(bytes, 0, s)` run: with no data it throws
   `EOFException`, and for s > c it throws `IndexOutOfBoundsException` (`ByteArrayInputStream.read`). For s = 2³¹ − 1,
   c = 2,147,483,639 B, a 2048 MiB object (16 B header), below HotSpot's largest `byte[]` (2,147,483,645, U3/U18).
   So the error, if any, is `Java heap space`, not "Requested array size exceeds VM limit".
5. **Error handling.** Every `Throwable` from `newInstance` is caught at `Server.java:2887-2893`: `LOG.warn("Unable to read call
   parameters for client …", t)` and `FatalRpcServerException(FATAL_DESERIALIZING_REQUEST, "IPC server unable to read call
   parameters: " + t.getMessage())`, which `processOneRpc` turns into an error reply (`:2810-2822`), and the connection is
   closed. The Error does **not** reach `Reader.doRunLoop`'s `catch (Throwable)` → `ExitUtil.terminate(1, "Bug in read selector!")`
   (`:1521-1524`), which ended `hadoop:C1`'s and `V3`'s NameNode runs. Their OOM was the frame allocation at `:2544`, outside
   this catch. Prediction: the AM survives every refused allocation, and an allocated array is garbage once the exception
   unwinds.
6. **Victim.** The AM belongs to the job's submitter (user `alice`). The attacker (`mallory`) runs no job. The umbilical
   port is ephemeral (`yarn.app.mapreduce.am.job.client.port-range` empty, `mapred-default.xml:1544-1545`). A real attacker
   finds it by scanning the AM host, or on a shared host from `ps` (each `YarnChild` has `<host> <port>` in its argv). The
   `MRClientService` port is published in the RM application report, which any user can read while `yarn.acl.enable` = false.

Direction: no control's contract covers the allocation. `MAX_ARRAY_SIZE` is the JVM array limit, not a memory budget (both
adjudicators). `ipc.maximum.data.length` charges the frame's ≈ 0.2 KiB. Nothing charges the decoded objects. By the
protocol this is **unprotected accumulation** (implicit bound only: the int range and `MAX_ARRAY_SIZE`), of the
amplification kind. U/K (declared bytes over frame bytes) ≈ 2³¹ / 200 ≈ 10⁷. The isolated variable is the **declared size s**
at a fixed frame shape and one frame per connection. The budget (AM heap) varies by arm.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 declared `BytesWritable` array** (the claim) | `Arrays.copyOf` at `BytesWritable.java:158` via `:187`; owner the `Invocation` being decoded on the Reader; garbage when `readFields` throws | **none**: no check of s; implicit bound c ≤ `MAX_ARRAY_SIZE` = 2,147,483,639 (`:41`, `:134`) | one array per frame (the exception ends the decode); one Reader per server; **two servers in the AM JVM** (umbilical, `MRClientService`) → ≤ 2 at once | none | transient: allocation + zero-fill (≈ 0.2–1 s for 2 GiB) until the exception | AM Java heap (`-Xmx`, shipped 1024 MiB); not direct memory |
| D2 request frame `ipc.maximum.data.length` (`hadoop:C1`'s holder) | `Server.Connection.data`, `Server.java:2544` | 134,217,728 B per frame, hard (`:2446-2455`) | per connection | — | per frame | covers the ≈ 0.2 KiB frame, **not** D1 (declared ≠ sent) |
| D3 `Invocation.parameters` | `new Object[in.readInt()]`, `WritableRpcEngine.java:156` | none (another declared count) | per frame | — | transient | **not engaged**: the count is 1 in every arm (the claim does not name it; kept out so the endpoint is D1's) |
| D4 `ObjectWritable` array branch | `Array.newInstance(component, length)`, `ObjectWritable.java:297-299` | none | per frame | — | transient | **not engaged** (declared class is not an array) |
| D5 call queue / handlers | `callQueue.put`, 30 umbilical handlers (`mapred-default.xml:1537-1538`) | count-bounded | per server | — | — | **not engaged**: the decode fails before queueing |
| D6 error handling | `catch (Throwable)` at `Server.java:2887`; `MRAppMaster` default handler `YarnUncaughtExceptionHandler` (`MRAppMaster.java:1637`) | not a control | per server / JVM | — | — | decides whether an error leaves the AM up (D1's path: caught) |
| D7 container monitor | NM pmem/vmem checks (`yarn-default.xml:1761-1779`: both on, ratio 2.1); AM container `yarn.app.mapreduce.am.resource.mb` = 1536 | process memory of the AM container | per container | — | — | a kill here is a YARN kill, not an OOM (O7) |

Existing verdicts are leads only. Nothing in phase 1 measured `BytesWritable` (queue rows 867/1033 unread). Every row was
re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run, unpatched in T and control arms
  (I1 uses a separately patched copy, §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM. Record
  `swapon --show` and the NM's and AM's cgroup `memory.max` (no limit expected). Keep swap at 0 for the AM's process tree
  (`systemd-run --user --scope -p MemorySwapMax=0` around the NM, HANDOFF "Nodes and access").
- **JDK and GC:** OpenJDK `1.8.0_514` for every daemon and container (`JAVA_HOME` in `hadoop-env.sh`). No GC flag is shipped, so
  the JDK 8 server default **Parallel GC** applies (`NewRatio` = 2: young max = H/3, old max ≈ 2H/3). Record the AM's
  `jcmd <pid> VM.flags` (`UseParallelGC`, `MaxHeapSize`, `MaxNewSize`, `OldSize`).
- **Capacity constraints (all at shipped defaults; V6):** none bounds D1 (§2.2). Settings on the path, recorded from
  `*-default.xml` / `hdfs getconf -confKey` / the job's `job.xml`: `ipc.maximum.data.length` = 134217728;
  `ipc.server.read.threadpool.size` = 1; `ipc.server.handler.queue.size` = 100;
  `yarn.app.mapreduce.am.job.task.listener.thread-count` = 30; `hadoop.security.authentication` = `simple`;
  `hadoop.security.authorization` = false; `yarn.acl.enable` = false; `mapreduce.am.max-attempts` = 2;
  `yarn.resourcemanager.am.max-attempts` = 2; `mapreduce.task.timeout` = 600000;
  `yarn.am.liveness-monitor.expiry-interval-ms` = 900000; `yarn.nodemanager.pmem-check-enabled` = true,
  `vmem-check-enabled` = true, `vmem-pmem-ratio` = 2.1; `yarn.nodemanager.resource.memory-mb` = -1 → 8192;
  `yarn.scheduler.maximum-allocation-mb` = 8192; `yarn.scheduler.capacity.maximum-am-resource-percent` = 0.1 (shipped
  `capacity-scheduler.xml`; the first application is always activated). None derives from the heap.
- **Bring-up settings (environment, not capacity):** pseudo-distributed single node per stage-4 `environment.md` §4 (NameNode,
  DataNode, RM, NM started one by one, never `start-*.sh`); `fs.defaultFS=hdfs://<node FQDN>:8020`;
  `mapreduce.framework.name=yarn` (ships `local`; needed to run MapReduce on YARN);
  `yarn.nodemanager.aux-services=mapreduce_shuffle` and its class (owner ruling 2026-12-03);
  `yarn.app.mapreduce.am.env` / `mapreduce.map.env` / `mapreduce.reduce.env` `HADOOP_MAPRED_HOME=<dist>` (SingleCluster docs);
  directories (`hadoop.tmp.dir`, `dfs.*.dir`, `yarn.nodemanager.local-dirs`/`log-dirs`) under the run folder;
  `/user/alice` created and chowned by the superuser; `/tmp` mode 1777. Full `*-site.xml` diffs kept in the run folder.
- **Instrumentation flags (no effect before the failure):** appended to the victim job's
  `yarn.app.mapreduce.am.command-opts`: `-Xloggc:<run>/gc-am.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
  -XX:+PrintGCApplicationStoppedTime`; in the main-condition T runs also `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/`. `<run>` must be writable by the NM's user (the AM runs as that user under the default
  `DefaultContainerExecutor`).
- **Budget (V7): the victim AM's Java heap H.** This is the job's own `-Xmx`, set per arm in the victim job's configuration
  with `yarn.app.mapreduce.am.command-opts=-Xmx<H>` and `yarn.app.mapreduce.am.resource.mb=max(1536, H + 512)`. The container
  must hold the heap, so the NM monitor is not the endpoint (D7). Labelled *explicit deployment budget*:
  - **1024 MiB, the shipped AM heap** (`mapred-default.xml:1506-1507`; container 1536 MiB, `:1694-1695`). ≥ 512 MiB meets
    V7 without review. This is the main condition for V1–V5 because it is what every default job runs.
  - **2 GiB** (the standing rule's ideal): a second counted condition.
  - **3, 3.5, 4 GiB:** boundary search for one frame (§2.4).
  - **4, 5, 6 GiB (6.5 GiB if 6 GiB still fails):** upward search with two simultaneous frames, one per AM server (arm
    T-2srv, supporting).
  - Daemons (bystanders): NameNode, DataNode, RM and NM each `-Xmx1g` via `HDFS_*_HEAPSIZE` / `YARN_*_HEAPSIZE`, recorded.
    Their heaps are not budgets of this case.
  - Direct memory: not involved. Container/cgroup: the AM container's YARN size above; no cgroup limit.

### 2.4 Ceiling arithmetic

- **C (contract):** none. Implicit per-frame bound: one array of ≤ 2,147,483,639 B payload (+ 16 B header) = 2048 MiB.
- **Multiplicity:** one array per frame; one Reader per server, which handles frames one at a time; two servers in the AM
  JVM. Σ live D1 ≤ 2 arrays ≤ 4096 MiB, transient, and only when two frames on the two servers overlap.
- **Baseline B:** the AM of a running sleep job (1 map running, 1 reduce pending). Heap after full GC is expected at 40–120
  MiB. Measured in R0 with `jcmd <pid> GC.class_histogram` (it forces a full GC, so take it before any frame).
- **Per-budget prediction, one frame, s_max = 2,147,483,647 → c = 2,147,483,639** (Parallel GC; an object must fit in one
  generation; eden ≈ 0.8 × young):

  | H | young max / old max ≈ | One frame (T) | Two frames, one per server (T-2srv) |
  |---|---|---|---|
  | 1024 MiB (shipped) | 341 / 683 MiB | **refused → caught `Java heap space`**, after `Full GC (Allocation Failure)` ×2 in `gc-am.log`; AM up | (not run) |
  | 2 GiB | 683 / 1365 MiB | refused → caught OOM; AM up | (not run) |
  | 3 GiB | 1024 / 2048 MiB | refused (needs 2048 MiB + 16 B free in old, impossible with B > 0) — boundary side | (not run) |
  | 3.5 GiB | 1195 / 2389 MiB | allocated (`jstat` OU + 2 GiB), then `IndexOutOfBoundsException`; no OOM; AM up | (not run) |
  | 4 GiB | 1365 / 2731 MiB | allocated; no OOM | first allocated, second refused if they overlap → caught OOM |
  | 5 GiB | 1707 / 3413 MiB | (not run) | second refused if they overlap |
  | 6 GiB | 2048 / 4096 MiB | (not run) | second refused (needs 4096 MiB + B) — boundary side |
  | 6.5 GiB | 2219 / 4437 MiB | (not run) | both fit; no OOM |

  Largest budget predicted to reach the endpoint: **≈ 3 GiB with one frame** (boundary in (3, 3.5] GiB, as `hadoop:U3`), and
  **≈ 6 GiB with two overlapping frames** (supporting). The arithmetic is corrected with the recorded `MaxNewSize`/`OldSize`
  and B if a run falls elsewhere (O2). The JVM-default heap (¼ RAM ≈ 30 GiB) is **not** a budget here: the AM's heap is
  set by the job configuration, which ships at 1024 MiB.
- **Matched control CA:** s_A = 234,881,024 (224 MiB) → c_A = 352,321,536 (336 MiB) at H = 1024 MiB. That is ≈ 0.55–0.63 ×
  the headroom (old max − B ≈ 560–640 MiB), inside the 30 % margin, and larger than eden (≤ ≈ 273 MiB), so it lands in old:
  `jstat` OU + 344,064 KiB at the frame, then garbage.
- **Ratio to the counted bytes:** frame ≈ 140 B plus ≈ 70 B of connection header and context (driver logs the exact bytes;
  the AM's `RpcActivityForPort<P_u>` `ReceivedBytes` where readable). Declared: 2³¹ B.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` that is free, with `/mydata/jingsong-s4/hadoop-base`
  (node-requirements). Take `/mydata/s4/NODE-LOCK` per the HANDOFF rules. Single node, pseudo-distributed (§2.3); driver,
  victim client and probes run on the same node against its FQDN. Run data under the folder the stage-2 brief names
  (`verify/README.md`: `/mydata/bl1-verify/<case>/<run>/`), never `/proj`. Clean start for every run: fresh configuration,
  freshly formatted name directory, fresh NM local and log directories, daemons started fresh.
- **Victim job (user `alice`):** `HADOOP_USER_NAME=alice yarn jar <dist>/share/hadoop/mapreduce/hadoop-mapreduce-client-jobclient-3.4.2-tests.jar
  sleep -Dyarn.app.mapreduce.am.command-opts="-Xmx<H> <instrumentation>" -Dyarn.app.mapreduce.am.resource.mb=<…>
  -m 1 -r 1 -mt 600000 -rt 1000`. That is one map sleeping 600 s, so the AM and one `YarnChild` stay up through the attack.
  Wait until the map attempt is RUNNING. Record the job id, the AM container id and pid (`jps -l`: `MRAppMaster`), and
  `P_u` and `P_c`:
  - **P_u** (umbilical): from the running `YarnChild`'s argv (`ps -eo args | grep '[Y]arnChild'` → `… YarnChild <host> <P_u> attempt_…`);
    cross-check with the AM syslog line `IPC Server listener on <P_u>: starting` and with `ss -ltnp` for the AM pid.
  - **P_c** (`MRClientService`): the application report's RPC port (`yarn application -status <app>` as `mallory`, which
    also shows the any-user route) and the AM syslog "Instantiated MRClientService at …".
- **Driver** `harness/BwClaim.java` (attacker `mallory`), in package `org.apache.hadoop.ipc` so it can use the package-private
  `Client.ConnectionId.getConnectionId` (`Client.java:1798`). Compile with `javac -cp $(hadoop classpath)`; run as
  `HADOOP_USER_NAME=mallory java -cp harness:$(hadoop classpath) org.apache.hadoop.ipc.BwClaim --host <fqdn> --port <P> --size <s> [--fill <f>] [--protocol <name>]`.
  It creates `new Client(ObjectWritable.class, conf)` and a `ConnectionId` for `TaskUmbilicalProtocol.class` with
  `UserGroupInformation.createRemoteUser("mallory")`, rpc timeout 30 s and `RetryPolicies.TRY_ONCE_THEN_FAIL`. It then calls
  `client.call(RPC.RpcKind.RPC_WRITABLE, w, connId, null)` (`Client.java:1415-1420`), where `w.write(out)` emits exactly:
  long 2 (`writableRpcVersion`), `UTF8` protocol name (default `org.apache.hadoop.mapred.TaskUmbilicalProtocol`), `UTF8`
  `"ping"`, long 0, int 0, int **1** (parameter count), `UTF8` `"org.apache.hadoop.io.BytesWritable"` (declared class),
  `UTF8` `"org.apache.hadoop.io.BytesWritable"` (instance class), int **s**, then f filler bytes (default 0). The driver logs
  the hex of `w`, the frame length, the send time (epoch ms), the reply (expected `RemoteException` / fatal
  `FATAL_DESERIALIZING_REQUEST` text) and the time the connection closed. One frame per connection, and a new `Client` per
  frame. (Fallback if the package trick fails: a raw-socket sender emitting the same connection header, context and frame
  bytes; the hex must match the Java driver's encoding of `w`; record it as a deviation.)
- **Victim probes:** (a) `alice`'s job status every 5 s (`mapred job -status <job>`: state, map progress, latency); (b) the
  map task's progress from the AM web services `http://<amhost>:<amweb>/ws/v1/mapreduce/jobs/<job>/tasks` every 5 s
  (latency, last progress time); (c) end state of the job and of every attempt (`mapred job -history` not needed; RM app
  report final status, NM log). They start 30 s before the first frame and stop at the job's end.
- **Sequence per run:** configure → format and start NN, DN → start RM, NM (wait for 1 RUNNING NM, 8192 MiB) → submit the
  victim job → wait for the map RUNNING → record pids and ports → (R0 and first run of each budget) class histogram → start
  `jstat` and probes → 30 s baseline → driver frame(s) → 60 s observation (T, CA, CW, I1), or the T-rep hold → kill the
  victim job (`mapred job -kill`) unless the arm needs its end state → stop all daemons → copy small logs (AM syslog and
  stderr from the NM log dir, `gc-am.log`, driver and probe logs).
- **R0 reachability (1 run, H = 1024 MiB):** (a) **CW frame** to P_u: reply `RPC.VersionMismatch` for
  `org.apache.hadoop.mapred.TaskUmbilicalProtocol` (client version 0, server version 21, `TaskUmbilicalProtocol.java:72`),
  from a handler (`WritableRpcEngine.java:583-596`). This shows that the request was fully decoded and dispatched; an
  "Unknown protocol" text would show the same. (b) **s = 268,435,456 (256 MiB)** to P_u: `jstat` OU (or EU)
  rises by c = 393,216 KiB (1.5 × 256 MiB) at the frame. The reply is `FATAL_DESERIALIZING_REQUEST` with an `EOFException`
  text, the AM syslog shows "Unable to read call parameters … java.io.EOFException", and the AM stays up. This shows the
  allocation precedes the read and the 1.5× factor. (c) **CW frame and the 256 MiB frame to P_c**: same replies and step →
  the `MRClientService` server also decodes `RPC_WRITABLE` (enables T-2srv; if not, T-2srv is not run and the result is
  recorded). (d) **CW frame only** (never a large s) to the NameNode 8020, RM 8030/8031/8032/8033, NM 8040 and its
  ContainerManager port, and DataNode 9867: predicted reply "Unknown rpc kind in rpc header RPC_WRITABLE" (`Server.java:2872-2880`).
  Record per port. A shared daemon that decodes it is reported to the owner as a new lead. It is not tested further here
  (§1.3: not in the claim's route as adjudicated). (e) B and the frame bytes.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <AM pid> 100`: EU, OU, OC, YGC, FGC, FGCT. An allocated claim shows as an OU (or EU) step of c at the frame time. `gc-am.log`: two `Full GC (Allocation Failure)` immediately before a refused allocation, heap after ≈ B | 100 ms / each GC | yes |
| **U, site and holder** | the AM syslog WARN "Unable to read call parameters for client <ip>on connection protocol … for rpcKind RPC_WRITABLE" with the stack (§2.7). Main-condition T runs: the heap dump on OOM → used heap ≈ B, no large `byte[]` (the refused array never exists). `jcmd GC.class_histogram` once before the first frame of each budget | at OOM / once | yes |
| **U, process** | `/proc/<AM pid>/status` VmRSS, VmHWM; NM log for container-monitor warnings (D7) | 1 s | yes |
| **K** | none counts D1. Proxy: the AM JMX `http://<amhost>:<amweb>/jmx?qry=Hadoop:service=MRAppMaster,name=RpcActivityForPort<P_u>` (`ReceivedBytes`, `NumOpenConnections`, `RpcProcessingTimeNumOps`), if served; otherwise the driver's byte count | 1 s | it is the counted side |
| **Endpoint** | AM syslog: the WARN line with `java.lang.OutOfMemoryError: Java heap space` and its stack; the driver's reply text; AM pid still present and the job still RUNNING 60 s later. A stronger endpoint, if it occurs: any AM-side FATAL "threw an Error. Shutting down now…", "Bug in read selector!", AM container exit code, the attempt FAILED, a new attempt, the job FAILED | after the run | — |
| **Service (victim)** | probes (a)–(c): job state, map progress age, probe latency p50/p99, final job state. GC STW fraction of the AM over sliding 60 s windows from `gc-am.log` (`Total time for which application threads were stopped`). Service-loss criterion (default): ≥ 90 % STW over ≥ 60 s | 5 s / each GC | — |
| **Driver** | frame hex and length, send time, reply, close time, frames per second (T-rep) | per frame | — |

Clocks: one node. Daemon logs are UTC and shell logs local, so the sampler, driver and probes write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at H = 1024 MiB: the driver connects as `mallory` (SIMPLE), sends one
frame with s = 2,147,483,647, and within ≈ 1–3 s receives a fatal reply "IPC server unable to read call parameters: Java heap
space". Then the server closes the connection. `gc-am.log` shows two back-to-back `Full GC (Allocation Failure)` (the second
with soft references cleared) with heap after ≈ B. The AM syslog has, at WARN:
`Unable to read call parameters for client <ip>on connection protocol org.apache.hadoop.mapred.TaskUmbilicalProtocol for rpcKind RPC_WRITABLE`
with `java.lang.OutOfMemoryError: Java heap space` at `java.util.Arrays.copyOf` ←
`org.apache.hadoop.io.BytesWritable.setCapacity(BytesWritable.java:158)` ← `setSize(BytesWritable.java:135)` ←
`readFields(BytesWritable.java:187)` ← `ObjectWritable.readObject(ObjectWritable.java:324)` ←
`WritableRpcEngine$Invocation.readFields(WritableRpcEngine.java:161)` ← `RpcWritable$WritableWrapper.readFrom(RpcWritable.java:89)`
← `RpcWritable$Buffer.getValue(RpcWritable.java:191)` ← `RpcWritable$Buffer.newInstance(RpcWritable.java:187)` ←
`Server$Connection.processRpcRequest(Server.java:2884)` ← `processOneRpc(Server.java:2808)` ←
`readAndProcess(Server.java:2555)` ← `Server$Listener.doRead(Server.java:1650)` ← `Server$Listener$Reader.doRunLoop(Server.java:1505)`,
on thread `Socket Reader #1 for port <P_u>`. The heap dump shows used ≈ B and no large `byte[]`. The AM stays up, the map
keeps reporting progress (probe (b) age < 10 s), and the job state stays RUNNING. The killed or completed job shows one
AM attempt. The same holds at 2 GiB and 3 GiB. At 3.5 and 4 GiB the array is allocated (OU + 2 GiB), the reply text is
`IndexOutOfBoundsException`, and there is no OOM.

| # | Observation | Reading |
|---|---|---|
| O1 | caught `Java heap space` with the predicted stack (top allocating frame `BytesWritable.setCapacity`), AM up, job unaffected | **mechanism confirmed; endpoint = a caught OOM from one oversized request in another user's AM** → if V1–V7: `verified-OOM · deployment` under the owner rulings of 2026-12-06 (node-requirements: "A caught OOM counts as a true positive"; "A single allocation the JVM refuses counts as an OOM endpoint … `Java heap space` for one oversized request"), with the Result line saying the AM stayed up and the victim job was not affected. **Owner call (flagged before readings):** the first ruling's wording is "with its heap pinned", and here nothing stays pinned. Stage 2 applies the rulings as written and reports O1 plainly; the owner decides whether O1 without service loss meets "harm to others only" |
| O1+ | as O1, but the AM is lost (an Error escapes: "Bug in read selector!" / `ExitUtil.terminate`, a FATAL from `YarnUncaughtExceptionHandler`, a container exit) or the job fails | stronger endpoint (process loss of other users' work); record which; check that the first error is still D1's |
| O2 | the allocation succeeds at a budget predicted to refuse it (or vice versa) | boundary differs from §2.4: record `VM.flags`, B; the arithmetic is corrected; O1 at 1024 MiB still decides |
| O3 | the AM answers "Unknown rpc kind" / does not decode `RPC_WRITABLE` on P_u | mechanism refuted at defaults → **false positive** (the load was reached) |
| O4 | the connection is refused at authentication (SIMPLE not accepted, `AccessControlException`) | route needs a job token: refuted for "any user name" → false positive; record the exact error |
| O5 | the victim job never gets an AM, or the map never starts (NM, AM limit, vmem kill without any frame) | invalid run: fix the environment and rerun. A vmem kill of an idle AM is an owner call, not a silent config change |
| O6 | first OOM in another thread (handler, dispatcher, RM heartbeat) | record the thread and the outcome; check the frame reached `BytesWritable` |
| O7 | the NM kills the AM container (pmem/vmem) after an allocated claim | not an OOM: record; in boundary arms raise the container (budget), not a constraint |

**Stopping budget.** Per run: the endpoint plus 60 s, or 120 s after the frame without an endpoint (controls), or the T-rep
hold (≤ 600 s) plus the job's end. Whole stage 2: ≤ 40 runs, ≤ 4 h of node time (≈ 3–5 min per run including HDFS/YARN
bring-up and the job's start, plus ≈ 20 min to build the I1 jar and compile the harness). No escalation after an OOM beyond
the listed budgets. After every run: no Hadoop daemon, `MRAppMaster` or `YarnChild` left
(`ps -eo pid,cmd | grep -E '[N]ameNode|[D]ataNode|[R]esourceManager|[N]odeManager|[M]RAppMaster|[Y]arnChild'`), driver and
probes stopped, heap dumps analysed then deleted (keep size, sha256 prefix and findings).

### 2.8 Controls and intervention

All at H = 1024 MiB (the shipped AM heap) unless stated, same build and flags, fresh state, victim job and probes running.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-1G** test (main) | 3 | defaults, H = 1024 MiB (shipped) | 1 frame to P_u, s = 2,147,483,647 | O1 3/3 |
| **T-2G** test | 3 | defaults, H = 2 GiB | as T-1G | O1 3/3 |
| **T-3G, T-3.5G, T-4G** boundary | 1 each (bisect once more if the boundary is not in (3, 3.5] GiB) | defaults | as T-1G | 3 GiB O1; 3.5 and 4 GiB allocated, no OOM: reports the largest one-frame budget |
| **T-2srv-4G, -5G, -6G** (-6.5G if 6G gives O1) upward, supporting | 1 each | defaults; needs R0(c) | 2 frames, s_max, one to P_u and one to P_c, sent within 1 ms from two threads | O1 on the second Reader if the arrays overlap (both Reader threads' stacks recorded); 6.5 GiB no OOM. Not load-bearing; reports the largest two-frame budget |
| **CA** declared size below headroom (V2) | 3 | defaults | 1 frame, s_A = 234,881,024, same shape | no OOM; `jstat` OU + 344,064 KiB at the frame (U measured), reply `EOFException`, AM up through 120 s, job unaffected |
| **CW** well-formed frame (V2, attribution) | 3 | defaults | 1 frame, s = 100 with 100 filler bytes | no OOM; reply "Unknown protocol" / `VersionMismatch` from a handler (fully decoded), heap flat (< 5 MiB step), AM up, job unaffected |
| **I1** intervention: bound the declared size (V4) | 3 | diagnostic build: `BytesWritable.readFields` reads `int s = in.readInt()` and throws `IOException("declared BytesWritable size " + s + " exceeds 134217728")` when `s < 0 \|\| s > 134217728` before `setSize`. 128 MiB is the frame limit, so no `BytesWritable` decoded from one RPC frame can legitimately be larger. Diff saved as `harness/i1/byteswritable-cap.diff`; built with `mvn -o -pl hadoop-common-project/hadoop-common package -DskipTests -Dmaven.javadoc.skip=true` on a `copy-source.sh` copy; the jar replaces `share/hadoop/common/hadoop-common-3.4.2.jar` in a separate distribution copy used by every daemon and container of the arm (check with `hadoop classpath` and the AM's `launch_container.sh`). The unmodified build must still give O1 | as T-1G | no OOM; reply contains the I1 message; `gc-am.log` has no `Full GC (Allocation Failure)` at the frame; `jstat` flat; AM up; job unaffected |
| **I1-CW** throughput check | 1 | I1 build | as CW, then let the victim job run to completion (`-mt 60000`) | as CW, and the job SUCCEEDS: the bound does not stop legitimate work (the umbilical never sends a `BytesWritable`; the job's own Writables pass) |
| **T-rep** victim service under repetition (supporting; decides only the Result line's "other users lost service") | 3 | defaults, H = 1024 MiB | s_max frames back-to-back on fresh connections from 4 driver threads for 600 s (rate recorded) | each refused frame costs two full GCs. Predicted: STW fraction rises, but below the 90 % criterion. The map keeps reporting (its pings share the same Reader), and the job ends SUCCEEDED. Any attempt loss, task timeout or job failure is recorded as O1+ |

V-mapping: V1 = T-1G (3/3) and T-2G (3/3); V2 = CA and CW; V3 = the `jstat`/GC-log step of c (R0(b), CA, T-3.5G/4G) and
the GC log and dump at refusal against the counted bytes (`ReceivedBytes` / driver count; no declared-size counter);
V4 = I1 (3 runs) with I1-CW for throughput; V5 = the WARN stack in the AM syslog, the driver's reply, `gc-am.log` and the dump
(T-1G); V6 = every capacity setting at its default in T arms (§2.3); V7 = the shipped AM heap 1024 MiB (≥ 512 MiB, no review
needed) and 2 GiB, with the largest one-frame budget ≈ 3 GiB and the two-frame budget as supporting evidence.

`sha256 of §1–§2 at freeze: ef635a24ae2bb165dd05b820d9cd2e78a79062f3fbd2ce96b1290283433c18ff` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
