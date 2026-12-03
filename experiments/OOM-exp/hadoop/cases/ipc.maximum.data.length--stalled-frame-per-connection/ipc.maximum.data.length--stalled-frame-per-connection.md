# C1 — ipc.maximum.data.length: every stalled RPC connection pins one full-size frame buffer (128 MiB of heap per 11 bytes sent)  <!-- file: hadoop/cases/ipc.maximum.data.length--stalled-frame-per-connection/ipc.maximum.data.length--stalled-frame-per-connection.md -->

| Field | Value |
|---|---|
| Case ID | `C1` = `hadoop:C1` (C = convergence case, sub-direction **multiplicity**; README "ID prefixes") |
| From | `hadoop:OC-25` of the phase 1 OOM candidate list (triage rank 1 of 2026-12-03); same holder as `OC-27` (fully covered) and the reader-buffer half of `OC-126` (§1.2) |
| Phase-1 case file | [`DEFAULT_MAX_LEN-readFields-maxLength--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/DEFAULT_MAX_LEN-readFields-maxLength--autonomous.md) (Jingsong, order 7; its A4 names the IPC frame limit) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-03 (written outside the repository: `~/writeup-hadoop/oom/OC-25/`) |
| Stage 2 (verify) | `pending` (a fresh session) |
| Verdict | `pending` |

## Summary

- **Conclusion:** `pending` (stage 2).
- **Hypothesis under test (stage 1):** a Hadoop IPC server allocates the request-frame buffer at the length the client
  *declares*, as soon as the 4-byte length arrives and before any byte of the frame, any SASL step or any user check
  (`Server.java:2538-2545`). The only check is per frame: `ipc.maximum.data.length` = 128 MiB (`Server.java:2446-2459`).
  The buffer stays referenced from the connection until the frame completes or the connection closes, and a stalled
  connection is never closed below 4000 connections (`closeIdle`, `Server.java:4130-4149`). Connections are unlimited
  by default (`ipc.server.max.connections` = 0). So N unauthenticated TCP connections that each send 11 bytes
  (`hrpc`, 3 header bytes, length 134217728) pin N × 128 MiB of daemon heap; about 15 fill a 2 GiB NameNode heap.
- **Predicted endpoint:** Java heap `OutOfMemoryError` thrown in the IPC thread `Socket Reader #1 for port 8020` at
  `ByteBuffer.allocate` (`Server.java:2544`). The Reader does **not** catch and sleep (the phase-1 row says it does; that
  is the Listener and Responder): `doRead` catches only `Exception` (`:1654`), so the Error reaches `doRunLoop`'s
  `catch (Throwable)` → `ExitUtil.terminate(1, "Bug in read selector!")` (`:1522-1524`) → `System.exit(1)`
  (`ExitUtil.java:270`). The NameNode process exits for every user.
- **Root cause claimed:** a per-frame cap (local control, holds) with no aggregate byte bound and no default bound on
  the number of buffer-holding connections: multiplicity convergence. Interpretation: configuration-sizing gap plus an
  allocation-before-data design (the buffer is sized by a claim, not by bytes received).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md`, Status `open` on 2026-12-03)

> | OC-25 | 2026-11-25 | `DEFAULT_MAX_LEN-readFields-maxLength--autonomous` | autonomous | Heap ByteBuffer of the claimed RPC frame length that every IPC Server connection allocates as soon as it reads the 4-byte length (NameNode, RM, NM and any Hadoop RPC server), before any authentication and before the frame data arrives [details](runs/p1-hadoop-2026-11-24.md#oc-25) | — | open |

Details (`runs/p1-hadoop-2026-11-24.md#oc-25`), in short: `readAndProcess` reads the connection header, then the 4-byte
length, calls `checkDataLength` (rejects only < 0 or > `ipc.maximum.data.length`) and allocates `ByteBuffer.allocate(dataLength)`
before SASL or any RPC; `ipc.server.max.connections` = 0 (unlimited); a partly received frame leaves `rpcCount` = 0, so the
connection is "idle", but `closeIdle` closes nothing below `ipc.client.idlethreshold` = 4000 connections and at most
`ipc.client.kill.max` = 10 per 10 s above it. Size: each connection that sends 11 bytes pins 128 MiB; about 16 fill a
2 GiB NameNode heap. The row also says "the Reader and Responder catch OutOfMemoryError and sleep": checked against the
source in §2.1, this is true of the Listener (`Server.java:1573-1580`) and the Responder (`:1784-1792`) but **not** of the
Reader, which terminates the JVM.

Triage (`runs/triage-2026-12-03.md`, rank 1): "default-reachable: yes (checked: `Server.java:2539-2544`, 128 MiB cap,
connections unlimited)"; single node; daemon NN (also RM, NM, DN IPC, JN, JHS); lowest 3-b level "unauthenticated
client"; suggested run: raw-socket script, minutes, arms connection count vs heap, then RM port 8032; "mind `ulimit -n`
1024 on the client side". Duplicate group: "IPC request intake … → OC-25; OC-27, OC-126". Notes 4 flags OC-25 as a
"long-known class"; `ipc.maximum.data.length` "caps one connection, not the total".

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-25` | per-connection frame buffer allocated at the declared length; stalled connections; any IPC server | yes (primary: NameNode client RPC; supporting arm: ResourceManager client RPC) |
| `OC-27` | same buffer, same trigger (stalled after the length), "8 connections fill 1 GiB" | yes, identical mechanism |
| `OC-126` | (a) the same reader buffers ("32 idle connections declaring 128 MiB pin 4 GiB"); (b) fully read 128 MiB requests queued as raw buffers in the call queue (handlers × 100 = 1,000 entries) | (a) yes; (b) **no** — a different holder (`callQueue` entries after the frame completes), not tested here |

Stage 1 changes no Status in the repository (this session writes outside it); the filing session marks `OC-25`
`picked: C1` and decides `OC-27` / `OC-126` (suggested: `OC-27` `skipped: duplicate (C1)`; `OC-126` stays open for its
call-queue half).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `DEFAULT_MAX_LEN-readFields-maxLength--autonomous` (constraint `Text.DEFAULT_MAX_LEN`, check
  `Text.java:357`). It does not test the IPC frame buffer; its A4 ("Other consumers") cites `ipc.maximum.data.length`
  (134217728, `core-default.xml:2585-2586`) as the bound on token identifier bytes on the RPC path and notes that "the
  RPC buffers/protobuf copies of those bytes are allocated before the check runs". OC-25 was found from that remark.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/DEFAULT_MAX_LEN-readFields-maxLength--autonomous.md`,
  2026-11-25, `pc82`): true positive, `caps` on both tiers — `Text.DEFAULT_MAX_LEN` rejects a 1 GiB identifier claim
  before allocating. Relevant here only as context: the cluster tier ran a NameNode at `-Xmx512m` (G1) and sent
  `cancelDelegationToken` RPCs of a few bytes; it did not hold any connection open or measure the frame buffer.
  Nothing in stage 4 measured OC-25's holder.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-03 (18:20–18:26 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON kept in
`~/writeup-hadoop/oom/OC-25/jira/`.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "\"ipc.maximum.data.length\""` | 12 | HADOOP-19922 (related), HADOOP-16452 / HDFS-6756 (default 64 → 128 MiB), HADOOP-13039 (docs); rest are block-report sizing |
| q2 | `text ~ "readAndProcess" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 1 | none (HADOOP-565) |
| q3 | `text ~ "\"ipc.server.max.connections\""` | 0 | — |
| q4 | `text ~ "\"Bug in read selector\""` | 0 | — |
| q5 | `text ~ "ByteBuffer.allocate" AND text ~ "dataLength"` | 1 | HDFS-4940 (NN OOMs under Bigtop TestCLI; Cannot Reproduce; linked from HADOOP-9676) — related |
| q6 | `text ~ "\"Requested data length\""` | 3 | none on point |
| q7 | `(summary ~ "RPC" OR summary ~ "IPC") AND (summary ~ "OOM" OR summary ~ "OutOfMemory" OR summary ~ "out of memory")` | 2 | HADOOP-6460 (2009 ipc Server leak, fixed), HDFS-17096 (reader thread count) — related |
| q8 | `(summary ~ "denial of service" OR summary ~ "DoS" OR text ~ "\"denial of service\"") AND (text ~ "RPC" OR text ~ "IPC")` | 12 | **HADOOP-9441**, **HADOOP-10099**, HDFS-945, YARN-1545 |
| q9 | `summary ~ "max connections" OR … "maximum connections" OR "connection limit" OR "limit connections" OR "number of connections"` | 23 | **HADOOP-9137**; HADOOP-12861, HADOOP-18389 related |
| q10 | `text ~ "slowloris" OR (text ~ "idle connections" AND text ~ "heap") OR (summary ~ "RPC" AND summary ~ "buffer" AND (summary ~ "memory" OR summary ~ "heap"))` | 7 | none on point |
| q11 | `summary ~ "maximum RPC"` | 2 | **HADOOP-9676**, HADOOP-13039 |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **HADOOP-9441** "Denial of Service in IPC Server.java" (2013-03-28) | **Open**, unresolved, 1 comment | "The IPC packet specifies the size (32bit int) of the protobuf payload and that size is directly used to create a buffer … clients are able to allocate 4G of memory on the heap (which in my case, blew the heap on my test cluster)." | **partial**: same holder (`Connection.data`), trigger = one oversized frame. That trigger is now capped at 128 MiB per frame (HADOOP-9676); multiplicity across connections is not discussed. |
| **HADOOP-9676** "make maximum RPC buffer size configurable" (2013-06-28) | Closed, **Fixed** in 2.1.0-beta (in 3.4.2: `checkDataLength`, `Server.java:2446-2459`) | "the RPC server just allocates however much memory the client asks for … This would prevent a rogue client from bringing down the NameNode … with a few requests for 2 GB buffers." | **partial**: same holder; the fix caps each frame, not the number of frames held at once. For this trigger it is a fix that does not cover the mechanism (stage-3-a wording: known-fixed (incomplete)). |
| HADOOP-10099 "Reduce chance for RPC denial of service" (2013-11-13) | Open | "A RPC server may accept an unlimited number of connections …"; Daryn Sharp: "Malicious clients are the real problem." | related (unlimited connections; no memory holder named) |
| HADOOP-9137 "Support connection limiting in IPC server" (2012-11-30) | Closed, Fixed 2.7.0 | adds `ipc.server.max.connections` for fd exhaustion (HDFS-4233); Colin McCabe: "The default should be either no limit or something very large." | related: the aggregate count control exists but **ships disabled** (default 0, kept on purpose) |
| HADOOP-19922 "Add configurable warn threshold for large IPC RPC request data length" (2026-06-18) | Open, PR #8553 under review | a WARN for large but legal request lengths | related (logging only; does not bound memory) |
| HADOOP-18389, HDFS-945, YARN-1545 | Open / Duplicate / Open | JN OOM from a stacked `responseQueue` (OC-28's holder); general NN / YARN DoS umbrellas | related |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, `Server.java`, trunk head 2026-12-03): 15
commits, none touching `checkDataLength` or the frame allocation (subjects: slow-RPC log, token negotiation, access-token
header, metrics, WritableRPCEngine removal). No upstream fix after 3.4.2.

Documented? `core-default.xml:2586-2590` says frames larger than the limit "are rejected … immediately to avoid possible
OOMs" (it presents the per-frame cap as the OOM protection); `ipc.server.max.connections` (`:3848-3853`) is described as
an fd-exhaustion control. Neither warns that N connections × the frame limit is unbounded. Not `documented`.

**Stage-1 prior-art verdict:** no exact issue for the multiplicity trigger; **partial, open (HADOOP-9441)**, and the
shipped per-frame fix (HADOOP-9676) does not cover it. Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **convergence, multiplicity**; technique notes: [`combo-playbook.md`](../../../combo-playbook.md) "multiplicity", [`default-convergence-playbook.md`](../../../default-convergence-playbook.md))

All lines are `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java` at 3.4.2 unless named.

1. **Accept.** The Listener accepts every connection (`doAccept`, `:1616-1638`); `connectionManager.register` refuses
   only when `isFull()`, which is "disabled when maxConnections <= 0" (`:4088-4091`, `:4097-4100`); default
   `ipc.server.max.connections` = 0 (`core-default.xml:3848-3849`). The connection is handed to one Reader
   (`ipc.server.read.threadpool.size` = 1, `core-default.xml:2577`; `:3336-3340`).
2. **Header.** `readAndProcess` (`:2478`) reads 4 bytes (`hrpc`) and the 3 header bytes (version 9, service class,
   auth protocol; `RpcConstants.java:59,70`; auth protocol `NONE` = 0, `SASL` = -33, `:1958-1960`). For `NONE` under
   `simple` auth nothing else is checked (`initializeAuthContext`, `:2567-2590`); then `continue` (`:2536`).
3. **Allocation before data.** The next 4 bytes are the frame length: `checkDataLength(dataLength)` rejects only
   `< 0` or `> maxDataLength` (`:2446-2459`; `maxDataLength` = `ipc.maximum.data.length` = 134217728,
   `:3323-3324`, `core-default.xml:2585`), then `data = ByteBuffer.allocate(dataLength)` (`:2544`): a heap `byte[]` of
   the declared length, zero-filled by the JVM, before a single byte of the frame has arrived. `channelRead` returns 0
   and `readAndProcess` returns (`:2547-2563`). The 11 bytes received are all that `ReceivedBytes` counts (`:3943-3949`).
4. **Retention.** `data` is cleared only when the frame is complete (`:2550-2553`) or the connection closes. A
   connection with no complete call has `rpcCount` = 0, i.e. `isIdle()` (`:2147-2149`). The idle scan
   (`closeIdle(false)`, every `ipc.client.connection.idle-scan-interval.ms` = 10 s, `:4130-4149`) breaks out
   immediately while `size() < idleScanThreshold` = `ipc.client.idlethreshold` = 4000 (`:4138`; `core-default.xml:2386`),
   and above it closes at most `ipc.client.kill.max` = 10 connections idle for > 2 × 10 s (`:4014`, `:4142-4146`). No
   read timeout applies to a non-blocking channel; TCP keepalive (`:1623`) only detects a dead peer (kernel default 2 h).
5. **Multiplicity.** Every stalled connection repeats steps 2–4: N connections pin N × 134,217,744 B (128 MiB + 16 B
   array header, JDK 8 compressed oops). Nothing sums them.
6. **Failure path.** When the heap cannot hold the next 128 MiB array, `ByteBuffer.allocate` throws
   `OutOfMemoryError: Java heap space` in the Reader thread. `doRead` catches `InterruptedException` and `Exception`
   only (`:1641-1666`); the Error propagates to `Reader.doRunLoop`'s `catch (Throwable re)` → `LOG.error("Bug in read
   selector!", re)` → `ExitUtil.terminate(1, "Bug in read selector!")` (`:1522-1524`), which logs "Exiting with status 1"
   and calls `System.exit(1)` (`hadoop-common/.../util/ExitUtil.java:233-271`, exit at `:270`). The Listener's and
   Responder's OOM handlers (sleep 60 s, `closeIdle(true)`; `:1573-1580`, `:1784-1792`) do not run on this path.
7. **Every IPC server.** The same `Server` class serves the NameNode client RPC (`fs.defaultFS` port 8020), the
   ResourceManager (8030–8033), NodeManager, DataNode IPC, JournalNode and JobHistoryServer. Under Kerberos the first
   frame after the header is the SASL negotiation, read by the same code: the allocation still precedes authentication
   (not tested here; a note for stage 3-b).

Direction: the per-connection control (`checkDataLength`) holds (U ≤ C per connection); the aggregate is uncovered by
contract (no byte budget; the count control ships off; the idle scan starts at 4000). By the protocol's C1 example
("per-connection exclusive ≤ Q, but N·Q is outside G by contract") this is **multiplicity convergence**; the disabled
count limit is recorded as an *unprotected configuration* of the aggregate, not a bypass. The isolated variable is the
**number of buffer-holding connections** N at a fixed claim L = 134217728.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 frame buffer** `Server.Connection.data` | `ByteBuffer.allocate(dataLength)` `:2544`, owned by the `Connection`; released at frame completion (`:2553`) or close | `checkDataLength`: 0 ≤ L ≤ `ipc.maximum.data.length` = 134217728 B, **hard, per frame**; reject → IOException, connection closed (`:2446-2459`, `doRead` `:1654-1666`) | one per connection at a time; connections unbounded (D2) | **none in bytes**: no reservation, no global counter; call queue and FairCallQueue/backoff act on *calls*, and no call exists yet | standing while the client stalls (indefinitely below 4000 connections) | NameNode Java heap (`-Xmx` per arm); not direct memory (heap buffer) |
| **D2 connection count** `ConnectionManager` | `register` `:4097`; `close` | `ipc.server.max.connections` = **0 = disabled** (`:4088-4091`) — unprotected configuration | per server port | — | — | (fds: `ulimit -n` 1024, an OS limit, not a memory control) |
| **D3 idle scan** `closeIdle(false)` | timer, 10 s | closes ≤ 10 idle connections (> 20 s without contact) per scan, **only while ≥ 4000 connections** | per server | at 4000 connections D1 can already hold 4000 × 128 MiB = 500 GiB | — | — |
| **D4 pending-accept bounds** | listen backlog `ipc.server.listen.queue.size` = 256 (`core-default.xml:2535`); reader queue `ipc.server.read.connection-queue.size` = 100 (`:2569`) | bound connections not yet registered | per server | do not bound registered connections | transient | — |
| **D5 OOM handlers** | Listener `:1573-1580` (sleep 60 s, `closeIdle(true)`), Responder `:1784-1792` (sleep 60 s); Reader `:1522-1524` (terminate JVM) | not a control: they act after an OOM, in their own thread only | — | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 on `Text.DEFAULT_MAX_LEN` (§1.3) shows a capped field; it says
nothing about D1. Every row above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run (`cp -a … /mydata/jingsong-oom/C1/<run>/hadoop`); no patch in test and control arms. OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM, no swap expected (record `swapon --show`), cgroup v2 with no memory limit on the daemon (record `cat /proc/<pid>/cgroup` and the unit's `memory.max`).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). Shipped `hadoop-env.sh` sets no GC flag, so the JDK 8 server default **Parallel GC** applies; record `jcmd <pid> VM.flags` (UseParallelGC, MaxHeapSize, NewSize/OldSize, compressed oops). No `-Xms` (shipped: `HADOOP_HEAPSIZE_MIN` unset).
- **Capacity constraints (all at shipped defaults; V6):** `ipc.maximum.data.length` = 134217728; `ipc.server.max.connections` = 0; `ipc.client.idlethreshold` = 4000; `ipc.client.kill.max` = 10; `ipc.client.connection.maxidletime` = 10000 (server uses 2 × = 20 s); `ipc.client.connection.idle-scan-interval.ms` = 10000; `ipc.server.read.threadpool.size` = 1; `ipc.server.read.connection-queue.size` = 100; `ipc.server.listen.queue.size` = 256; `ipc.server.handler.queue.size` = 100; `dfs.namenode.handler.count` = 10; `hadoop.security.authentication` = `simple` (`core-default.xml:119`). None derives from the heap. Record the resolved values with `hdfs getconf -confKey <k>` in each run folder.
- **Bring-up settings (environment, not capacity):** `fs.defaultFS=hdfs://<node FQDN>:8020`, `hadoop.tmp.dir`, `dfs.namenode.name.dir`, `dfs.datanode.data.dir`, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder, `dfs.replication=1` (one DataNode; a documented pseudo-distributed choice, not a capacity setting of D1–D4). RM arm: `yarn.resourcemanager.hostname=<node FQDN>`. Full `*-site.xml` diffs kept in the run folder.
- **Instrumentation flags (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in the 2 GiB and 4 GiB arms only.
- **Budget (V7): the victim's Java heap**, set with `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79`, applied as `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal value; a small production NameNode (a few million blocks) runs at this size. Main condition for V1–V5.
  - **4, 8, 16 GiB** — upward search.
  - **JVM default** (no `HADOOP_HEAPSIZE_MAX`, as shipped) — resolves to ¼ of physical RAM, ≈ 31.3 GiB on these nodes (record `MaxHeapSize`). This is the shipped deployment of node-requirements.md and the largest budget tried.
  - Direct memory: not involved (heap `ByteBuffer`); record `MaxDirectMemorySize` (default = heap). Container/cgroup: none (the NameNode is not run in a container in the default deployment).
- **DataNode** (bystander, not the victim): `HADOOP_HEAPSIZE_MAX=1g`, recorded.

### 2.4 Ceiling arithmetic

- **C (contract) per connection:** 134,217,728 B payload + 16 B header = 134,217,744 B per `byte[]` (+ ~48 B `HeapByteBuffer`, ~1 KiB `Connection` and NIO objects).
- **Σ contract capacity at defaults:** unbounded for N < 4000 (D2 off, D3 inactive); at N = 4000, 536.9 GB. Feasibility holds for any heap a node can run.
- **Baseline B:** fresh-format NameNode with one DataNode and an empty namespace; heap after full GC expected 40–100 MiB (measured in step R0).
- **Prediction of the failing connection k** (the connection whose allocation throws). Parallel GC at `-Xmx` H with default `NewRatio=2`, `SurvivorRatio=8`: old ≈ ⅔ H, eden ≈ ½ of young; a 128 MiB array lives in old or eden, never in a survivor space. Usable ≈ H − 2 survivor spaces ≈ 0.89 H to H, minus B, minus per-space fragmentation (< 1 buffer per space):

  | H | usable buffers (0.89 H − B … H − B) / 128 MiB | predicted k (OOM at connection k) | connections to try (stopping cap) |
  |---|---|---|---|
  | 2 GiB | 13.4 … 15.6 | **12–16** | 32 |
  | 4 GiB | 27.7 … 31.6 | 26–32 | 64 |
  | 8 GiB | 56 … 63.6 | 54–64 | 128 |
  | 16 GiB | 113 … 127.6 | 110–128 | 256 |
  | default ≈ 31.3 GiB | 222 … 250 | 215–251 | 500 |

  Reachable combination: only D1 grows; nothing else in the NameNode grows with N beyond ~1–2 KiB per connection (≤ 0.5 MiB at N = 250).
- **Ratio to the counted bytes:** `ReceivedBytes` + 11 B per attacking connection vs + 128 MiB of heap: U/K ≈ 1.2 × 10⁷.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (32–40 cores, 125 GiB), whichever is free; take `/mydata/s4/NODE-LOCK` (HANDOFF rules; `pc99`'s lock of 2026-11-24 must be confirmed stale first). Single node: NameNode + 1 DataNode (pseudo-distributed, environment.md §4: `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode|datanode`); the attacker and the victim probe run on the same node against the node's FQDN. Run data under `/mydata/jingsong-oom/C1/<run>/`, never `/proj`. Fresh format for every run (clean start).
- **Attacker** `harness/stall.py` (Python 3, `python3 -I`, standard library only): for i = 1…N, open a TCP connection to `<host>:8020`, send `b"hrpc" + bytes([9, 0, 0]) + struct.pack(">i", L)` (11 bytes; version 9, service class 0, auth protocol NONE), keep the socket open and send nothing more; wait `--gap` 0.25 s between connections; log per connection: timestamp, local port, and whether the server has closed it (non-blocking `recv` returns `b""` or a reset). After the last connection, hold all sockets for `--hold` seconds (test arms: until the endpoint or 300 s; controls: 300 s), then close them. Parameters: `--n`, `--len` (default 134217728), `--gap`, `--hold`, `--port`. Client fds: N + a few ≤ 1024 up to the 16 GiB arm; for the default-heap arm raise `ulimit -n` to 4096 in the attacker's and the NameNode's shells (environment deviation, recorded; the NameNode's own baseline is ~400–600 fds).
- **Victim probe** `harness/NnProbe.java` (compiled with `javac -cp $(hadoop classpath)`, runs with `HADOOP_USER_NAME=victim`, one long-lived `FileSystem`): every 1 s `getFileStatus("/")`, `mkdirs("/probe/<seq>")`, `delete("/probe/<seq>")`, logging timestamp, latency and outcome. It starts 30 s before the attacker and stops at the end of the hold or 30 s after the NameNode exits. It is a second, legitimate user whose service the attack affects.
- **Sequence per run:** format → start NN (+ DN) → wait for safe mode OFF (`hdfs dfsadmin -safemode get`) → start probe → start sampler → 30 s baseline → attacker → endpoint or hold end → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability and per-frame check (1 run, 2 GiB):** one connection with L = 134217728, then a full GC by `jcmd <pid> GC.class_histogram` before and 10 s after: `byte[]` total must rise by ≈ 134,217,744 B and `NumOpenConnections` by 1; then one connection with L = 134217729: the NameNode log must show `Requested data length 134217729 is longer than maximum configured RPC length 134217728` and the attacker must see the close; `byte[]` total unchanged (the local control rejects before allocating: U ≤ C per connection). Also measures B.
  - **T arms (test):** N up to the stopping cap at L = 134217728; budgets and repetitions in §2.8.
  - **RM arm (supporting, generality):** ResourceManager alone (`yarn --daemon start resourcemanager`, `HADOOP_HEAPSIZE_MAX=2g`), attacker on port 8032, same L, stopping cap 32; no probe beyond `yarn application -list` every 5 s.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap after each GC, full-GC old-gen occupancy); `jstat -gc <pid> 1000` (JDK 8) | each GC / 1 s | yes |
| **U, holder** | 2 and 4 GiB: heap dump on OOM → count of `byte[]` of 134,217,744 B and their path to GC roots (`HeapByteBuffer` ← `Server$Connection.data`); all arms: `jcmd GC.class_histogram` once at N = k_pred,low − 2 in one designated diagnostic run per budget (forces a full GC, so not in the V1 runs) | at OOM / once | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, count** | NameNode JMX `http://<host>:9870/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020`: `NumOpenConnections`, `ReceivedBytes`, `NumDroppedConnections` (RM: `:8088/jmx`, `RpcActivityForPort8032`) | 1 s | it is K |
| **Endpoint** | NameNode `.log` and `.out`: first `OutOfMemoryError` with thread name and stack, `Bug in read selector!`, `Exiting with status 1`, `SHUTDOWN_MSG`; process exit code (`HADOOP_PID_DIR` pid gone); `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Service** | probe log: success rate, latency p50/p99, first failure time | 1 s | — |
| **Attacker** | per-connection send time and server-close detection | per connection | — |

Clocks: all on one node; daemon logs are UTC and shell logs local (case-notes.md) — the sampler writes epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at H = 2 GiB: heap after GC rises by 128 MiB ± 1 MiB per attacking
connection; `NumOpenConnections` rises by 1 each, `ReceivedBytes` by 11 each; no connection is closed by the server;
the probe keeps working (latency within 2× baseline) until k; at connection k ∈ [12, 16] the NameNode log shows
`java.lang.OutOfMemoryError: Java heap space` in `Socket Reader #1 for port 8020` with top frames `HeapByteBuffer.<init>`
← `ByteBuffer.allocate` ← `Server$Connection.readAndProcess(Server.java:2544)` ← `Server$Listener.doRead` ←
`Reader.doRunLoop`, then `Bug in read selector!` and `Exiting with status 1`; the process is gone within seconds; the
probe fails from then on (connection refused). The dump holds k − 1 arrays of 134,217,744 B reachable from
`Server$Connection.data`, ≥ 85 % of the used heap. The same holds at every larger budget with k per §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM in the Reader at `:2544`, NameNode exits status 1, k in range, dump shows the holder | **mechanism confirmed; endpoint OOM (Java heap) + process exit** → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | first OOM in another thread (handler, `FSEditLogAsync`, Jetty, timer) while the holder fills the heap | OOM confirmed with the holder (V5 needs the first error + dump); record the thread and whether the process stays up |
| O3 | Reader dies without exit (e.g. `LOG.error` itself throws), process up, port 8020 deaf | OOM evidenced in `.out`/log → OOM endpoint with service loss; record |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) without an OOM until the cap | `verified-gap · service-loss` → retry |
| O5 | the server closes stalled connections before k, or heap per connection ≪ 128 MiB (lazy allocation) | mechanism refuted at defaults → false positive if the load was reached |
| O6 | fd exhaustion (`Too many open files` on accept) before k | invalid for that run: raise `ulimit -n` (environment) and rerun |
| O7 | k outside the predicted range but the holder confirmed | O1 with the arithmetic corrected (record B and GC space sizes) |

**Stopping budget.** Per run: the endpoint, or the connection cap of §2.4, or 15 min after the last connection,
whichever first. Whole stage 2: ≤ 30 runs, ≤ 4 h of node time. No escalation after an OOM beyond the listed budgets;
the JVM-default heap is the last budget. After every run: no Hadoop daemon left (`jps`, `ps … NameNode|DataNode|ResourceManager`),
attacker and probe stopped, heap dumps analysed then deleted (keep size, sha256 prefix, findings).

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build, same flags, fresh format, probe running. k₁ = the failing connection of
the first T run at 2 GiB; fixed after that run and recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | N up to 32, L = 128 MiB | O1 in 3/3 |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | N up to 64 / 128 / 256 | O1, k per §2.4 |
| **T-def** shipped heap | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (≈ 31.3 GiB), `ulimit -n` 4096 | N up to 500 | O1 in 3/3, k ≈ 215–251; reports the largest budget that reaches the endpoint |
| **CA** low multiplicity (V2) | 3 | defaults, H = 2 GiB | N_A = ⌊0.7 × (k₁ − 1)⌋ connections, L = 128 MiB, hold 300 s | no OOM; heap after GC = B + N_A × 128 MiB, flat over the hold (< 1 MiB/min); no server close (shows D3 inactive); probe ≥ 99 % success |
| **CB** matched claim (V2, attribution) | 3 | defaults, H = 2 GiB | N = k₁ + 4 connections, L = 1 MiB (1048576), hold 300 s | no OOM; heap rise ≈ (k₁ + 4) MiB: memory follows the declared length, not the connection count |
| **I1** intervention: bound multiplicity (V4) | 3 | H = 2 GiB, `ipc.server.max.connections` = N_A (a constraint changed **only in this arm**, V6 exception) | same as T-2G (N up to 32) | no OOM; `NumOpenConnections` ≤ N_A; `NumDroppedConnections` and attacker-side closes = the excess; record the probe: its connection is also refused while the attacker holds all N_A slots, so the protection works **by refusing useful work** — report the probe success rate as the throughput cost |
| **I2** (optional, diagnostic build) | 3 if time | patch `Server.java:2544` to allocate `min(dataLength, 64 KiB)` and grow the buffer as bytes arrive (diff saved, separate distribution copy; the unpatched build must still give O1) | same as T-2G | no OOM; heap rise ≈ N × 64 KiB; probe unaffected |
| **RM-2G** supporting | 3 | ResourceManager, defaults, H = 2 GiB, port 8032 | N up to 32 | O1 on the RM (`Socket Reader #1 for port 8032`, exit 1) |

V-mapping: V1 = T-2G (3/3) and T-def; V2 = CA and CB; V3 = heap/dump/histogram vs `NumOpenConnections`/`ReceivedBytes`;
V4 = I1 (I2 if run); V5 = first error + dump (2 GiB) / GC log + histogram (larger); V6 = every capacity setting
default in T arms (§2.3); V7 = 2 GiB (standing rule) up to the JVM default heap.

`sha256 of §1–§2 at freeze: 1c97d912af20a2f3f6ef5ae71a96e889d83fd344582643565cbb65b7a7aad0f9` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-03 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
