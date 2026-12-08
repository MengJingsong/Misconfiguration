# C5 — dfs.data.transfer.max.packet.size: every open write pipeline pins one declared-size packet buffer on the DataNode (16 MiB of heap per 6-byte length prefix, up to 4096 pipelines)  <!-- file: hadoop/cases/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver.md -->

| Field | Value |
|---|---|
| Case ID | `C5` = `hadoop:C5` (C = convergence case, sub-direction **multiplicity**; README "ID prefixes"; wave 1: the number is the triage rank) |
| From | `hadoop:OC-33` of the phase 1 OOM candidate list (triage rank 5 of 2026-12-03); same holder as `OC-38`, `OC-114`, `OC-116`, `OC-117` (all marked `duplicate of OC-33`, owner 2026-12-06; §1.2) |
| Phase-1 case file | [`dfs.data.transfer.max.packet.size-initWritePacketSize-PacketReceiver.MAX_PACKET_SIZE--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/dfs.data.transfer.max.packet.size-initWritePacketSize-PacketReceiver.MAX_PACKET_SIZE--autonomous.md) (Jingsong, order 10; its A4 names the DataNode-side `PacketReceiver(false)` buffer) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (written outside the repository: `~/writeup-hadoop/oom/OC-33/`) |
| Stage 2 (verify) | fresh OOM-agent session working as Jingsong, 2026-12-06, `pc82` (28 runs, ≈ 4.3 h; amendments A1–A4 in [`amendments.md`](amendments.md)) |
| Verdict | **true positive** — `verified-OOM · deployment` (caught xceiver OOM, DataNode up) |
| Client type | malicious — raw Sender.writeBlock streams each declaring a 16 MiB packet then trickling 1 byte every 20 s, ~116-1,297 held at once; declared length far above the data (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). Under the default `simple` auth, trickling
  crafted write pipelines that each declare a 16 MiB packet pin one `byte[16777218]` each on the DataNode heap. The
  k-th stream's xceiver throws a caught `OutOfMemoryError: Java heap space` at `PacketReceiver.java:282`: k = 116
  (3/3) at 2 GiB, 227 at 4 GiB, 415 at 8 GiB, 738 at 16 GiB, and 1,277–1,297 (3/3) at the shipped 30.0 GiB default
  heap. The DataNode stays up with k − 1 buffers pinned, and every later large-packet pipeline fails. Other users'
  64 KiB writes kept working at 2–16 GiB. At the default heap they slowed to 10–17 s or timed out under full-GC
  thrash. There was no exit (O2 not seen). Controls (80 streams; 132 streams at 64 KiB) and the interventions (transfer-
  thread limit 80, which refuses all other writers; I3, allocation grown as bytes arrive) removed the OOM 3/3 each. Stock
  clients writing 16 MiB packets reach the same endpoint (k_L = 116, 116, 115).
- **Hypothesis under test (stage 1):** a DataNode write xceiver allocates its packet buffer at the length the writer
  *declares*, as soon as the 6-byte length prefix of a packet arrives and before any byte of the packet
  (`PacketReceiver.java:142-179`, heap `ByteBuffer.allocate` at `:282` because `BlockReceiver` builds
  `new PacketReceiver(false)`, `BlockReceiver.java:96`). The only check is per packet: payload + header ≤
  `dfs.data.transfer.max.packet.size` = 16 MiB (`PacketReceiver.java:163-169`). The buffer never shrinks and lives as long
  as the block write (`BlockReceiver.close`, `:334`); a writer that sends one byte every < 60 s never hits the read
  timeout (`dfs.client.socket-timeout` = 60 s, `DataXceiver.java:271`). Under the default `simple` auth there is no SASL
  on the data-transfer port and no block token (`dfs.block.access.token.enable` = false). The only aggregate bound is the
  peer count `dfs.datanode.max.transfer.threads` = 4096 (`DataXceiverServer.java:245-250`), and 4096 × 16 MiB = 64 GiB
  is more than any heap the DataNode resolves on these nodes. So N write pipelines that each send a writeBlock request
  and a 6-byte prefix declaring 16 MiB, then trickle bytes, pin N × 16 MiB of DataNode heap; about 104–122 fill a 2 GiB
  DataNode, about 1600–1900 the JVM-default 30 GiB heap.
- **Predicted endpoint:** Java heap `OutOfMemoryError` in the xceiver thread of stream k at `ByteBuffer.allocate`
  (`PacketReceiver.java:282`). `DataXceiver.run` catches `Throwable` and logs `DataXceiver error processing WRITE_BLOCK
  operation` (`DataXceiver.java:303-331`); the DataNode process stays up holding k − 1 buffers. Pre-declared secondary
  outcome: an OOM in another DataNode thread, notably the block-pool actor, which ends the block-pool service and makes the
  DataNode exit (`BPServiceActor.java:921-926` → `DataNode.java:3357-3363`, `:3490-3510`).
- **Root cause claimed:** a per-packet cap (local control, holds) and a peer-count cap sized 32× above the heap,
  with no byte budget across xceivers: multiplicity convergence. Interpretation: configuration-sizing gap (4096 × 16 MiB
  against a heap the system never sizes for it) plus an allocation-before-data design (the buffer is sized by a claim,
  not by bytes received).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md`, 2026-12-06)

> | OC-33 | 2026-11-25 | `dfs.data.transfer.max.packet.size-initWritePacketSize-PacketReceiver.MAX_PACKET_SIZE--autonomous` | autonomous | DataNode BlockReceiver's heap PacketReceiver buffer (curPacketBuf), one per write xceiver [details](runs/p1-hadoop-2026-11-24.md#oc-33) | — | open |

Details (`runs/p1-hadoop-2026-11-24.md#oc-33`), in short: "MAX_PACKET_SIZE caps one packet buffer, not how many exist.
Each BlockReceiver owns a PacketReceiver(false) (BlockReceiver.java:96). After reading only the 6-byte length prefix, it
heap-allocates payloadLen+headerLen bytes, up to MAX = 16 MiB (PacketReceiver.java:144, :166, :173, :282). It allocates
before the payload arrives (read at :179), the buffer never shrinks, and it stays live for the whole block write (closed
at BlockReceiver.java:334). The only bound on how many exist is dfs.datanode.max.transfer.threads = 4096 … Block tokens
are off by default … a writer that sends a header and then stalls under the read timeout, pins 16 MiB of DN heap per
pipeline. Rough size at defaults: 4096 x 16 MiB = 64 GiB worst case. About 60 concurrent 16 MiB-packet writers exhaust a
1 GiB DN heap." Checked against the source in §2.1: correct, with two refinements — the allocation is
`totalLen + 2` bytes (the 2-byte header-length field is not in the checked sum; HDFS-12393), and the count cap is on
**peers** (`DataXceiverServer.peers`), not threads, checked with `>` (so 4097 peers are admitted).

Triage (`runs/triage-2026-12-03.md` §3, rank 5): "default-reachable: yes (checked: block tokens off, 4096 xceivers,
`PacketReceiver` heap buffer)"; single node; daemon DN; lowest 3-b level "unauthenticated client (data-transfer port; no
block token by default)"; "about 64 stalled 16 MiB writers fill 1 GiB; the cap is 4096 x 16 MiB = 64 GiB. A legal client
with `dfs.client-write-packet-size` = 16 MiB does the same. **Run:** a raw `DataTransferProtocol` script or N `hflush`
writers that trickle bytes to beat the 60 s read timeout. Minutes." Duplicate group (§1): "DataNode `PacketReceiver` heap
buffer per write xceiver (≤ 16 MiB each): → OC-33; OC-38, OC-114, OC-116, OC-117." Notes 4 flags nothing for this row.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-33` | per-write-xceiver heap packet buffer at the declared length; stalled/trickling writers | yes (primary: arms T, crafted writer at all-default settings) |
| `OC-38` | same buffer; "size comes from the packet length the client sends"; long-lived `hflush` writers; ~64 writers per GiB | yes, identical mechanism (arm L: stock client) |
| `OC-114` | same buffer, from the `du.reserved` volume-choice case (order 27); "kept at its largest size for the whole block"; ~256 large-packet writers per 4 GiB | yes, identical mechanism |
| `OC-116` | same buffer on write **and append** pipelines (order 28); also the per-packet `checksumBuf` re-allocation (`BlockReceiver.java:685`, ~128 KiB per 16 MiB packet when no checksums are sent) | buffer: yes (create path; append uses the same `BlockReceiver`/`PacketReceiver`, `BlockReceiver.java:231-235`, not run separately); `checksumBuf`: **no** (transient, only on completed packets) |
| `OC-117` | same buffer, one per open write/append pipeline; idle pipelines kept alive by client heartbeats (`DataStreamer.java:911-918`) | yes (arm L relies on exactly those heartbeats) |

Stage 1 changes no Status in the repository; the filing session marks `OC-33` `picked: C5` (the four duplicates already
carry `duplicate of OC-33`).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `dfs.data.transfer.max.packet.size-initWritePacketSize-PacketReceiver.MAX_PACKET_SIZE--autonomous`
  (constraint `dfs.data.transfer.max.packet.size`, check `DFSOutputStream.java:251`, the *client-side* clamp of
  `dfs.client-write-packet-size`). Its estimate is `negative` for the client (the first packet bypasses the clamp). Its A4
  ("Other consumers") names the DataNode side: "`BlockReceiver`'s heap `PacketReceiver(false)` buffer, bounded by the DN's
  `:166` check". OC-33 was found from that remark.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/dfs.data.transfer.max.packet.size-initWritePacketSize-PacketReceiver.MAX_PACKET_SIZE--autonomous.md`,
  2026-11-25, `pc72`): **true negative** (does not cap) on both tiers for the client buffer. Relevant here as context:
  (a) the DataNode's per-packet check works — writes whose first packet exceeded 16 MiB failed with
  `Incorrect value for packet payload size: 33553936` / `50724868` in the DN log (the local control of §2.2 D1 rejects
  before allocating); (b) a stock client with `dfs.client-write-packet-size` = 16 MiB wrote successfully (arm L's client
  setting is accepted). Stage 4 ran one writer at a time against a 1 GiB DataNode and never measured the DataNode heap
  or held a pipeline open: nothing in stage 4 measured OC-33's holder.
- **Same-holder phase-1 cases** (OC-114, OC-116/117): `dfs.datanode.du.reserved-doChooseVolume-mostAvailableAmongLowVolumes--autonomous`
  and `dfs.datanode.du.reserved-append-getAvailable--autonomous` (orders 27, 28) are disk-reserve cases; their stage-4
  runs measured disk counters, not the packet buffer.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06 (18:40–18:50 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON in [`jira/`](jira/)
(also `~/writeup-hadoop/oom/OC-33/jira/`).

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "PacketReceiver" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "heap")` | 6 | HDFS-11608, HDFS-12393, HDFS-17630, HDFS-9598 — related (per-packet cap / client buffers) |
| q2 | `text ~ "\"dfs.data.transfer.max.packet.size\""` | 0 | — |
| q3 | `text ~ "MAX_PACKET_SIZE"` | 23 | HDFS-15469 (made the cap configurable), HDFS-11608, HDFS-12393, HDFS-17630; rest client-side packets |
| q4 | `text ~ "\"Incorrect value for packet payload size\""` | 3 | HDFS-11608, HDFS-12393, HDFS-17630 — related |
| q5 | `summary ~ "DataNode" AND (summary ~ "OOM" OR summary ~ "OutOfMemory" OR summary ~ "out of memory")` | 6 | **HDFS-4475**, HDFS-5262, HDFS-7283, HDFS-17953 (pending IBRs), HDFS-4630, HDFS-12679 |
| q6 | `text ~ "\"dfs.datanode.max.transfer.threads\"" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "heap")` | 2 | none on point |
| q7 | `text ~ "xceiver" AND (summary ~ "OOM" OR summary ~ "OutOfMemory" OR summary ~ "memory" OR summary ~ "heap")` | 1 | HDFS-6967 (webhdfs load, Won't Fix) — related |
| q8 | `(summary ~ "denial of service" OR summary ~ "DoS" OR text ~ "\"denial of service\"") AND (text ~ "DataNode" OR text ~ "datanode")` | 8 | none on point |
| q9 | `text ~ "BlockReceiver" AND (text ~ "OutOfMemoryError" OR summary ~ "OOM" OR summary ~ "memory")` | 9 | **HDFS-47**, HDFS-5262, HDFS-3600 (direct memory, Not A Problem), HDFS-162 |
| q10 | `(text ~ "slowloris" OR text ~ "\"slow writer\"" OR text ~ "\"slow client\"") AND (text ~ "DataNode" OR text ~ "xceiver")` | 15 | HDFS-47, HDFS-11260 (slow writer threads not stopped) — related |
| q11 | `text ~ "\"DataXceiver error processing WRITE_BLOCK\"" AND text ~ "OutOfMemoryError"` | 4 | HDFS-3600, HDFS-13393 (OOM logging), HDFS-11608 — related |
| q12 | `(summary ~ "packet" AND (summary ~ "memory" OR summary ~ "heap" OR summary ~ "buffer")) AND project = HDFS` | 1 | HDFS-7445 (libhdfs3 client pool) — none |
| q13 | `(text ~ "\"DataNode is out of memory\"" OR text ~ "\"Will retry in 30 seconds\"")` | 7 | **HDFS-2452**, HDFS-7283, HDFS-12936 |
| q14 | `(text ~ "xcievers" OR text ~ "\"max.transfer.threads\"" OR text ~ "\"transfer threads\"") AND (summary ~ "OOM" OR … "memory" OR "heap")` | 0 | — |
| q15 | `project = HDFS AND text ~ "\"block token\"" AND (text ~ "OutOfMemoryError" OR text ~ "denial")` | 3 | none on point |
| q16 | `project = HDFS AND (summary ~ "DataXceiver" OR summary ~ "xceiver") AND (summary ~ "limit" OR summary ~ "buffer" OR summary ~ "memory")` | 1 | HDFS-7802 (xceiver limit after watcher death) — none |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **HDFS-47** "dead datanodes because of OutOfMemoryError" (2008-02-27) | Resolved, **Not A Problem** (2011-12-29: "This has gone stale … Probably a leak that was fixed?") | DataNodes died with `OutOfMemoryError: Java heap space` in `DataXceiver` threads; `jmap` showed 25,039 `byte[]` holding 918 MB of a 1000 MB heap. Raghu Angadi: "around 500 connections … need around 200MB … another DataNode only needs a few times more connections to run out of memory", "slow writes have bigger penalty in terms of buffer space used … For each client connection, 2 datanodes have 4 buffers". | **partial (historical)**: same holder role (per-write-connection DataNode buffers × open writers) and an OOM; legitimate load, 0.16 code (buffers of `io.file.buffer.size`, before `PacketReceiver` existed); closed without a fix. |
| **HDFS-2452** "OutOfMemoryError in DataXceiverServer takes down the DataNode" (2011-10-17) | Closed, Fixed 0.22.0/0.23.0 | under high load the OOM hit `DataXceiverServer.run` when starting a new `DataXceiver`, which was fatal; the fix catches it, logs "DataNode is out of memory. Will retry in 30 seconds." and sleeps (`DataXceiverServer.java:266-275` in 3.4.2) | related: the DataNode is known to run out of heap "if there is too many transfers" (the code comment); the fix tolerates the OOM, it does not bound the memory per transfer |
| **HDFS-4475** "OutOfMemory by BPServiceActor.offerService() takes down DataNode" (2013-02-06) | Closed, **Invalid** | an OOM (`GC overhead limit exceeded`) in the block-pool actor → "Ending block pool service" → the DataNode shuts down; Suresh Srinivas: "Datanode should shutdown … the right solution here is to configure the process with right heap size" | related: confirms the secondary exit path of §2.1 step 7 and that it is by design |
| HDFS-5262 "HDFS Datanode goes out of memory … when dfs.client.socket-timeout=0" (2013-09-25) | Open | 46 M `BlockReceiver$Packet` in a responder queue | related (different holder, non-default timeout) |
| HDFS-11608 "HDFS write crashed with block size greater than 2 GB" (2017) | Fixed 2.7.4/2.8.2/2.9.0/3.0.0-alpha4 | int overflow in the client's packet size; the DN's `PacketReceiver` check rejected the result | related (the per-packet cap works) |
| HDFS-15469 "Dynamically configure the size of PacketReceiver#MAX_PACKET_SIZE" (2020) | Fixed 3.4.0 | introduces `dfs.data.transfer.max.packet.size` (default unchanged at 16 MiB) "for better stability" | related (the local control of D1) |
| HDFS-12393 "Fix incorrect package length for doRead in PacketReceiver" (2017) | Patch Available (open) | the check omits the 2-byte `HLEN`: `totalLen = payloadLen + headerLen`, the buffer is `totalLen + 2` | related: explains the 16,777,218-byte allocation (§2.4) |
| HDFS-17630, HDFS-11260, HDFS-3600, HDFS-162 | Open / Open / Not A Problem / Cannot Reproduce | `MAX_PACKET_SIZE` initialised to 0; slow writer threads not stopped; DN OOM in direct memory; thousands of open DN sockets | related / none |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` 2026-12-06):
`PacketReceiver.java` and `DataXceiverServer.java` are unchanged; `BlockReceiver.java`/`DataXceiver.java` have 6 commits
(HDFS-17967 encryption-key handling, HDFS-4277 timeout logging, HDFS-17312/17291 metrics, HDFS-17299, HADOOP-19041),
none touching the packet buffer, the per-packet check or the peer limit. No upstream fix after 3.4.2.

Documented? `PacketReceiver.java:47-50` says the per-packet cap "prevents OOMEs when invalid data is sent";
`hdfs-default.xml:4764-4767` describes it as "The max size of any single packet"; `dfs.datanode.max.transfer.threads`
(`:1651-1655`) as "the maximum number of threads to use for transferring data in and out of the DN". Neither warns that
4096 × 16 MiB is unbounded against the heap. Not `documented`.

**Stage-1 prior-art verdict:** no exact issue; **partial (historical) HDFS-47**, closed as stale without a fix on older
code; HDFS-2452 and HDFS-4475 show the DataNode's OOM handling (tolerate in the accept loop; exit if the block-pool actor
is hit). Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **convergence, multiplicity**; technique notes: [`combo-playbook.md`](../../../combo-playbook.md) "multiplicity", [`default-convergence-playbook.md`](../../../default-convergence-playbook.md))

Paths: `PacketReceiver.java` is `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/`;
`BlockReceiver.java`, `DataXceiver.java`, `DataXceiverServer.java`, `DataNode.java`, `BPServiceActor.java`,
`BPOfferService.java` are `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/`; all at 3.4.2.

1. **Accept.** `DataXceiverServer.run` accepts every connection on the transfer port (`dfs.datanode.address` 9866) and
   refuses only when `curXceiverCount > maxXceiverCount` (`DataXceiverServer.java:240-250`). The count is the
   `DataNodeActiveXceiversCount` gauge, incremented per **peer** in `addPeer` and decremented in `closePeer`
   (`:329-353`); `maxXceiverCount` = `dfs.datanode.max.transfer.threads` = 4096 (`:189-191`; `DFSConfigKeys.java:978`;
   `hdfs-default.xml:1651-1652`). Each connection gets its own `DataXceiver` thread (`:252-254`).
2. **No authentication.** `SaslDataTransferServer.receive` returns the raw streams when data-transfer encryption is off
   and security is off (`SaslDataTransferServer.java:117-126`; `dfs.encrypt.data.transfer` = false,
   `hadoop.security.authentication` = `simple`, `core-default.xml:119-120`). `checkAccess` checks a block token only if
   `datanode.isBlockTokenEnabled` (`DataXceiver.java:1440-1452`), which follows the NameNode's
   `dfs.block.access.token.enable` = false (`DataNode.java:2116`; `DFSConfigKeys.java:1059`; `hdfs-default.xml:634-635`).
   The read timeout for the whole first op is `dnConf.socketTimeout` = `dfs.client.socket-timeout` = 60,000 ms
   (`DataXceiver.java:266-272`; `DNConf.java:146-147`; `HdfsConstants.java:156`; `hdfs-default.xml:4624-4625`).
3. **Pipeline set-up.** `writeBlock` (`DataXceiver.java:679`) with stage `PIPELINE_SETUP_CREATE` sets the reservation
   estimate if the block length is 0 (`:756-757`), builds a `BlockReceiver` (`:775`), which calls `createRbw` (an RBW
   replica, files open, `BlockReceiver.java:218-226`) and notifies the NameNode of a receiving block; the DataNode sends
   the connect-ack (`DataXceiver.java:904-914`) and enters `receiveBlock` (`:920`), which starts a `PacketResponder`
   thread (`BlockReceiver.java:1005-1008`) and loops `while (receivePacket() >= 0)` (`:1011`).
4. **Allocation before data.** `receivePacket` → `packetReceiver.receiveNextPacket(in)` (`BlockReceiver.java:551-553`),
   where `packetReceiver = new PacketReceiver(false)` (`:96`, heap buffers; initial buffer 6 B, `PacketReceiver.java:87-90`).
   `doRead` reads the 6-byte prefix (`:142-144`), takes `payloadLen` (int) and `headerLen` (short), rejects only
   `payloadLen < 4`, `headerLen < 0` and `totalLen = payloadLen + headerLen > MAX_PACKET_SIZE` (`:146-169`;
   `MAX_PACKET_SIZE` = `dfs.data.transfer.max.packet.size` = 16,777,216, read once per JVM, `:80-85`;
   `HdfsClientConfigKeys.java:244-247`; `hdfs-default.xml:4764-4765`), then calls
   `reallocPacketBuf(6 + payloadLen − 4 + headerLen)` (`:173-174`) → `ByteBuffer.allocate(atLeastCapacity)` (`:282`): a
   heap `byte[]` of `totalLen + 2` bytes, zero-filled, **before a single byte of the packet has arrived**. Only then does it
   read the packet (`doReadFully`, `:179`; `IOUtils.readFully` on the stream, `:214-226`).
5. **Retention.** The buffer is a field of the `PacketReceiver` (`:63`), reallocated only when a later packet is larger
   (`:276-277`) — it never shrinks — and dropped only when the `BlockReceiver` is closed and the xceiver ends
   (`BlockReceiver.java:334`, `:1088`; `DataXceiver.java:965-970`). While the packet is incomplete the xceiver blocks in
   `readFully`; each read waits at most 60 s, so a writer that sends ≥ 1 byte every < 60 s is never timed out. No other
   timer applies to a receiving pipeline with no downstream: the `PacketResponder` waits on its ack queue without a
   timeout (`:1367`). (A stock `DataStreamer` sends heartbeat packets every `socketTimeout/2` = 30 s to keep idle pipelines
   alive, `DataStreamer.java:911-918`; arm L uses them.)
6. **Multiplicity.** Every write pipeline repeats steps 1–5: N pipelines pin N × 16,777,240 B (a `byte[16777218]`,
   16 B array header, 8-byte aligned) plus a few KiB of per-pipeline objects. Nothing sums them; the peer limit admits
   up to 4097 pipelines = 64.0 GiB of declared buffers.
7. **Failure path.** When the heap cannot hold the next 16 MiB array, `ByteBuffer.allocate` throws
   `OutOfMemoryError: Java heap space` in that xceiver thread. `receiveBlock`'s `finally` closes the receiver
   (`BlockReceiver.java:1080-1089`); the Error reaches `DataXceiver.run`'s `catch (Throwable t)` → `LOG.error("…DataXceiver
   error processing WRITE_BLOCK operation src: … dst: …", t)` (`DataXceiver.java:303-331`) → `closePeer` (`:342`). The
   failing stream's own buffer was never allocated, so the k − 1 held buffers stay: the DataNode keeps running at a full
   heap. Other threads that allocate then may also get an OOM (or `GC overhead limit exceeded`, Parallel GC's default
   `UseGCOverheadLimit`): the accept loop catches it and sleeps 30 s (`DataXceiverServer.java:266-275`); the block-pool
   actor does **not** (`offerService` is wrapped in `catch (Exception)`, `BPServiceActor.java:912-917`): the Error reaches
   `catch (Throwable)` → "Unexpected exception in block pool" → "Ending block pool service" → `cleanUp` (`:921-926`,
   `:640-646`) → `BPOfferService.shutdownActor` → `DataNode.shutdownBlockPool` (`BPOfferService.java:467-478`,
   `DataNode.java:2147-2148`) → `join()` sees no block-pool threads and stops (`DataNode.java:3357-3363`) →
   `secureMain`'s `finally` → "Exiting Datanode", `terminate(0)` (`:3490-3510`). That path is HDFS-4475 (by design).

Direction: the per-packet control holds (U ≤ C per pipeline: one buffer of ≤ MAX + 2 B); the aggregate count control
exists and is on, but its contract capacity (4097 × 16 MiB = 64 GiB) is above every heap the DataNode resolves on these
nodes (≤ 30 GiB, §2.3), and no byte budget exists. By the protocol's table (U ≤ C in every domain; ΣU + baseline >
budget) this is **convergence, multiplicity**; not a bypass. The isolated variable is the **number of buffer-holding
write pipelines** N at a fixed declared length L = 16,777,216 (`totalLen`).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 packet buffer** `PacketReceiver.curPacketBuf` of each `BlockReceiver` | `ByteBuffer.allocate(totalLen + 2)` `PacketReceiver.java:282` via `:173`; owned by the `BlockReceiver` of one write xceiver; replaced only by a larger packet; dropped at receiver close/xceiver end | `totalLen ≤ dfs.data.transfer.max.packet.size` = 16,777,216 B, **hard, per packet** (`:163-169`); reject → `IOException("Incorrect value for packet payload size")`, xceiver ends | one per write pipeline (create, append, recovery, replication); pipelines bounded only by D2 | **none in bytes**: no reservation, no counter; `BytesWritten`/`PacketsReceived` count only completed packets | standing while the writer trickles (indefinitely); one read timeout (60 s) per silent gap | DataNode Java heap (`-Xmx` per arm); not direct memory (`useDirectBuffers` = false) |
| **D2 peer count** `DataXceiverServer.peers` | `addPeer` `:329-340`; `closePeer` `:344-353` | `dfs.datanode.max.transfer.threads` = **4096**, checked `> max` at accept (`:245-250`): **4097** peers; enabled, a count not a byte cap | per DataNode | 4097 × 16 MiB = 64.0 GiB of D1 | — | (threads: 2 per write pipeline, `DataXceiver` + `PacketResponder`; fds ≈ 3 per pipeline: socket, block and meta file) |
| **D3 read timeout** `peer.setReadTimeout(socketTimeout)` | `DataXceiver.java:266-272` | `dfs.client.socket-timeout` = 60,000 ms per blocking read | per pipeline | releases D1 only for a writer silent ≥ 60 s; a 1-byte trickle every < 60 s keeps it | — | — |
| **D4 per-replica disk reservation** `reservedForReplicas` | `createRbw` → `setBytesToReserve(b.getNumBytes())` (`FsVolumeImpl.java:1307`), estimate `dfs.blocksize` if the request says 0 (`DataXceiver.java:756-757`) | volume `getAvailable()` subtracts it (`FsVolumeImpl.java:474-482`); `createRbw` fails when no volume has room (`FsDatasetImpl.java:1639`) | per RBW replica | **disk, not memory**: it bounds N by free disk / per-file block size (§2.3, environment) | until the replica finalizes or the pipeline ends | disk only |
| **D5 OOM handlers** | xceiver `DataXceiver.java:303-331` (log, close that peer); accept loop `DataXceiverServer.java:266-275` (log, sleep 30 s); block-pool actor `BPServiceActor.java:921-926` (end service → DataNode exits) | not a control: they act after an OOM, in their own thread | — | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 on the same constraint (§1.3) shows the DN's per-packet check
rejects > 16 MiB before allocating; it says nothing about the sum. Every row above was re-read at the pinned source.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run
  (`cp -a … /mydata/jingsong-oom/C5/<run>/hadoop`); no patch in any arm except the optional I3. OS Ubuntu 22.04, kernel
  `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`, `ulimit -a`, `cat /proc/sys/kernel/threads-max`, the daemon's
  cgroup and its `memory.max` (none expected).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`); shipped `hadoop-env.sh` sets no GC
  flag → JDK 8 server default **Parallel GC** with `UseAdaptiveSizePolicy` and `UseGCOverheadLimit`; record
  `jcmd <pid> VM.flags` (MaxHeapSize, NewSize/OldSize, compressed oops, ThreadStackSize). No `-Xms`.
- **Capacity constraints (all at shipped defaults in every T, CA, CB, L arm; V6):** `dfs.data.transfer.max.packet.size`
  = 16777216 (DN; read once per JVM); `dfs.datanode.max.transfer.threads` = 4096; `dfs.client.socket-timeout` = 60000;
  `dfs.block.access.token.enable` = false; `dfs.encrypt.data.transfer` = false; `dfs.data.transfer.protection` = empty
  (`hdfs-default.xml:2610-2611`); `dfs.blocksize` = 134217728 (`:739-740`; the DN's estimate only, T sends the per-file
  block size); `dfs.datanode.du.reserved` = 0; `dfs.datanode.data.write.bandwidthPerSec` = 0;
  `dfs.datanode.socket.write.timeout` = 480000; `dfs.namenode.fs-limits.min-block-size` = 1048576 (`:475-476`);
  `hadoop.security.authentication` = `simple`. None derives from the heap. Record each with `hdfs getconf -confKey` in the
  run folder.
- **Bring-up settings (environment, not capacity):** as C1 — `fs.defaultFS=hdfs://<node FQDN>:8020`, `hadoop.tmp.dir`,
  `dfs.namenode.name.dir`, `dfs.datanode.data.dir` (on `/mydata`), `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR`
  under the run folder, `dfs.replication=1` (one DataNode). After safe mode: `hdfs dfs -mkdir -p /tmp /user/victim`,
  `hdfs dfs -chmod 1777 /tmp`, `hdfs dfs -chown victim /user/victim` as the formatting user (the usual world-writable
  `/tmp` of a deployed cluster). Full `*-site.xml` diffs kept in the run folder.
- **Client-side choices (not DataNode constraints; recorded):** arm T creates its files with a per-file block size of
  33554432 (32 MiB, ≥ the declared packet; a `create` argument any client chooses) so that each stalled pipeline reserves
  32 MiB of disk (D4) and the NameNode's scheduled-size check (`DatanodeDescriptor.java:816-840`; `blockSize ×
  blocksScheduled`, rolled every 10 min, `:69`, `:877-884`) does not refuse targets before the heap fills. Arm L sets the
  client's own `dfs.client-write-packet-size` = 16777216 (its maximum legal value, stage-4 accepted) — **owner call** in §2.8.
- **Environment limits (recorded, not capacity):** `ulimit -n 16384` in the DataNode's and the attacker's shells in every
  arm (≈ 3 fds per pipeline: ≈ 5,600 at the predicted k at the default heap; C1 raised it to 4096 for the same reason);
  `ulimit -u` and `threads-max` recorded (≈ 2 threads per pipeline). Free space on `/mydata` ≥ 1.2 × cap × 64 MiB before
  each arm (default-heap arm: ≥ 200 GiB): otherwise D4 or the NameNode's space check ends the load (O6).
- **Instrumentation flags (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
  -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in the 2 GiB and 4 GiB
  arms only; set through `HDFS_DATANODE_OPTS`.
- **Budget (V7): the DataNode's Java heap**, set with `HADOOP_HEAPSIZE_MAX` in the DataNode's start shell
  (`hadoop-env.sh:76-79`, applied as `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal value; DataNode heaps of 1–4 GiB are the common deployed range. Main condition for V1–V5.
  - **4, 8, 16 GiB** — upward search.
  - **JVM default** (no `HADOOP_HEAPSIZE_MAX`, as shipped) — ¼ of RAM; C1 measured `MaxHeapSize` = 32,210,157,568 B
    (30.0 GiB) on these nodes (record it again). The largest budget tried. Still below D2's 64 GiB, so the endpoint should
    come before the peer limit.
  - Direct memory: not involved (heap buffers); record `MaxDirectMemorySize`. Container/cgroup: none.
- **NameNode** (bystander): `HADOOP_HEAPSIZE_MAX=4g`, recorded; it holds N under-construction files (negligible).

### 2.4 Ceiling arithmetic

- **C (contract) per pipeline:** declared `totalLen` ≤ 16,777,216 → buffer 16,777,218 B → `byte[]` 16,777,240 B
  (+ 48 B `HeapByteBuffer`), plus per-pipeline objects (`DataXceiver`, `BlockReceiver`, `PacketResponder`, two `Thread`s,
  two 512-byte stream buffers — `DFSUtilClient.getSmallBufferSize` = min(4096/2, 512) — replica, streams, peer):
  estimated ≤ 16 KiB, **measured in CB** (§2.8).
- **Σ contract capacity at defaults:** 4097 × 16,777,240 B = 68.7 GB (64.0 GiB) + ≤ 64 MiB of objects. Feasibility: >
  every budget of §2.3, including the JVM default (30.0 GiB).
- **Baseline B:** fresh-format DataNode with an empty block pool; heap after full GC expected 30–80 MiB (measured in R0).
- **Prediction of the failing pipeline k** (the stream whose allocation throws). Parallel GC: a 16 MiB array lives in
  eden, a survivor space or old; the usable fraction for such arrays is about 0.85–0.97 H (C1 measured 0.875 H at 2 GiB
  and 0.887 H at 30 GiB with 128 MiB arrays; 16 MiB arrays pack tighter). k = ⌊(usable − B) / 16.02 MiB⌋ + 1:

  | H | usable (0.85 H … 0.97 H) | predicted k | streams to try (stopping cap) |
  |---|---|---|---|
  | 2 GiB | 1741 … 1987 MiB | **104–122** | 192 |
  | 4 GiB | 3482 … 3973 MiB | 213–246 | 384 |
  | 8 GiB | 6963 … 7946 MiB | 430–495 | 768 |
  | 16 GiB | 13926 … 15892 MiB | 865–991 | 1536 |
  | default 30.0 GiB | 26112 … 29798 MiB | 1626–1860 | 2600 (< 4097, D2 not reached) |

  Reachable combination: only D1 grows (plus ≤ 16 KiB per pipeline); nothing else in the DataNode grows with N except
  native thread stacks (outside the heap) and the NameNode's file count (other process).
- **Ratio to the counted bytes:** per pipeline the DataNode receives ≈ 400 B (writeBlock request + 6-byte prefix + trickle)
  and counts 0 B in `BytesWritten`/`PacketsReceived`, against 16 MiB of heap: U/K(bytes) = ∞ (K = 0), U per byte received
  ≈ 4 × 10⁴. The disk counter D4 reserves 32 MiB per pipeline and is the only counter that moves.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99`, whichever is free; take `/mydata/s4/NODE-LOCK` (HANDOFF rules).
  Single node: NameNode + 1 DataNode (pseudo-distributed, environment.md §4: `hdfs namenode -format -nonInteractive`,
  `hdfs --daemon start namenode|datanode`, each with its own `HADOOP_HEAPSIZE_MAX`); attacker and probe on the same node
  against the node's FQDN. Run data under `/mydata/jingsong-oom/C5/<run>/`, never `/proj`. Fresh format for every run.
- **Attacker** `harness/XceiverStall.java` (compiled with `javac -cp $(hadoop classpath)`, run with
  `HADOOP_USER_NAME=attacker`, `-Xmx512m`, one JVM, one `DistributedFileSystem` for its `ClientProtocol`). For i = 1…N:
  1. `create("/tmp/c5/f<i>", 0644, clientName, CREATE, createParent, replication 1, blockSize 33554432, …)` and
     `addBlock(…, fileId, …)` on the NameNode → `LocatedBlock` (bpid, block id, GS, DataNode, storage ID);
  2. open a TCP connection to the block's DataNode transfer address, and send `Sender.writeBlock(...)` exactly as
     `DataStreamer.java:1917-1927` does (block with `numBytes` = 33554432, empty block token, the client name, targets =
     the located nodes, stage `PIPELINE_SETUP_CREATE`, pipelineSize 1, minBytesRcvd 0, maxBytesRcvd 0, newGS 0, CRC32C/512,
     default caching strategy, no lazy persist, no pinning, storage IDs);
  3. read the vint-prefixed `BlockOpResponseProto` connect-ack (expect `SUCCESS`);
  4. send the 6-byte prefix: `payloadLen` = L − 25 (int), `headerLen` = 25 (short), so `totalLen` = L (T: L = 16,777,216);
  5. keep the socket and send nothing more except the trickle.
  Gap `--gap` 0.25 s between streams. One trickle thread writes 1 byte (`0x00`) to every open stream every 20 s (< D3's
  60 s). One lease thread calls `renewLease(clientName, null)` every 20 s (keeps the NameNode from recovering the blocks,
  which would stop the writers). A poll thread detects server-side closes (EOF/reset). Log per stream: send time, file,
  block id, ack status, local port, server-close time. **Phases:** A — open streams until the cap or the first server-side
  close of a stream that sent its prefix (the client-visible endpoint); P — 300 s: hold and trickle every live stream and
  open one new stream every 5 s (pre-declared post-endpoint pressure: what a persistent attacker does; measures repeat
  OOMs and the victim); R — close all streams, observe 60 s of recovery. Parameters: `--n`, `--len`, `--gap`, `--hold`,
  `--post`, `--trickle`.
- **Victim probe** `harness/DnProbe.java` (`HADOOP_USER_NAME=victim`, one long-lived `FileSystem`, default client
  settings): every 2 s create `/user/victim/p<seq>`, write 64 KiB, `hflush`, close, read it back, delete; log timestamp,
  latency per step and outcome. Starts 30 s before the attacker; stops at the end of R or 60 s after the DataNode exits.
- **Sequence per run:** format → start NN, then DN → wait for safe mode OFF and 1 live DataNode → `/tmp`, `/user/victim`
  → start sampler → start probe → 30 s baseline → attacker A, P, R → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability and per-packet check (1 run, 2 GiB):** (a) one stream at L = 16,777,216, `jcmd <pid>
    GC.class_histogram` before and 10 s after: `byte[]` total +16,777,240 B ± 1 KiB, `DataNodeActiveXceiversCount` +1;
    (b) one stream at L = 16,777,217: DN log `Incorrect value for packet payload size: 16777192`, attacker sees the close,
    `byte[]` unchanged (U ≤ C per pipeline); (c) one stream at L = 16,777,216 **without** trickle: the DN closes it at
    60 ± 2 s with a `SocketTimeoutException` (D3), while stream (a), trickled, is still open at 150 s; (d) measures B.
  - **T arms (test):** phases A/P/R at L = 16,777,216; budgets and repetitions in §2.8.
  - **L arm (supporting, stock client):** `harness/HflushWriters.java` (stock `DFSClient`, `HADOOP_USER_NAME=attacker`,
    client `dfs.client-write-packet-size` = 16777216, `-Xmx4g`): for i = 1…N open `/tmp/c5/w<i>` (block size 33554432),
    write 16,646,656 B (exactly one full first packet: 32,513 chunks × 512 B), `hflush`, keep the stream open (the
    `DataStreamer` sends heartbeat packets every 30 s); gap 0.25 s; same phases.
  - **T-noNN (optional supporting, for stage 3-b):** as T but without the NameNode: invented block ids under the
    DataNode's block-pool id (read from `http://<host>:9864/jmx`, `DataNodeInfo`); the NameNode will order the unknown
    replicas invalidated, which deletes their files but does not stop the writers (`FsDatasetImpl.java:2320-2380`, no
    `stopWriter`). Prediction: the same k as T at 2 GiB.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | DataNode `gc.log` (heap after each GC, old-gen occupancy after full GC); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | 2 and 4 GiB: heap dump on OOM → count of `byte[]` of length 16,777,218 and their path to GC roots (`HeapByteBuffer.hb` ← `PacketReceiver.curPacketBuf` ← `BlockReceiver.packetReceiver`); `jcmd GC.class_histogram` at N = 60 (D2G) and at N = 1500 (Ddef) in one diagnostic run per budget (forces a full GC, so not in the V1 runs) | at OOM / once | yes |
| **U, process** | `/proc/<pid>/status` VmRSS and Threads; `ls /proc/<pid>/fd \| wc -l` | 1 s / 5 s | yes |
| **K, counters** | DataNode JMX `http://<host>:9864/jmx`: `DataNodeActivity-*` `DataNodeActiveXceiversCount`, `BytesWritten`, `PacketsReceived`, `WriteBlockOpNumOps`, `DatanodeNetworkErrors`; `DataNodeInfo` `XceiverCount`; `FSDatasetState` `Remaining` (D4) | 1 s | it is K |
| **DataNode liveness** | NameNode JMX `:9870/jmx` `FSNamesystem` `NumLiveDataNodes`/`NumDeadDataNodes`, `NameNodeInfo` `LiveNodes` (lastContact); DN pid | 5 s | — |
| **Endpoint** | DataNode `.log` and `.out`: first `OutOfMemoryError` with thread name and stack; `DataXceiver error processing WRITE_BLOCK`; `DataNode is out of memory. Will retry in 30 seconds.`; `Unexpected exception in block pool`; `Ending block pool service`; `Exiting Datanode`; `SHUTDOWN_MSG`; exit status; `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Service** | probe log: success rate, p50/p99 latency, first failure | 2 s | — |
| **Attacker** | per-stream send, ack and server-close times; NameNode RPC latencies | per stream | — |
| **Disk** | `df -B1 /mydata` | 30 s | — |

Clocks: all on one node; the sampler writes epoch ms; daemon logs are UTC.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at H = 2 GiB: heap after GC rises by 16.0 MiB ± 0.1 MiB per stream;
`DataNodeActiveXceiversCount` +1 per stream (+ the probe's short-lived ones); `BytesWritten` and `PacketsReceived` do not
move for attacker streams; `Remaining` falls by 32 MiB per stream; no attacker stream is closed by the DataNode before k;
the probe keeps working (latency within 2× baseline, except during full-GC pauses in the last seconds) until k. At stream
k ∈ [104, 122] the DataNode log shows `java.lang.OutOfMemoryError: Java heap space` in that stream's `DataXceiver`
thread ("… Receiving block BP-…") with top frames `HeapByteBuffer.<init>` ← `ByteBuffer.allocate` ←
`PacketReceiver.reallocPacketBuf(PacketReceiver.java:282)` ← `PacketReceiver.doRead(:173)` ←
`PacketReceiver.receiveNextPacket(:119)` ← `BlockReceiver.receivePacket(BlockReceiver.java:553)` ←
`BlockReceiver.receiveBlock(:1011)` ← `DataXceiver.writeBlock(DataXceiver.java:920)` ← `Receiver.opWriteBlock` ←
`Receiver.processOp` ← `DataXceiver.run`, logged as `DataXceiver error processing WRITE_BLOCK operation`; the attacker
sees that stream closed; the dump holds k − 1 `byte[16777218]` reachable from `PacketReceiver.curPacketBuf`, ≥ 90 % of
the used heap. The DataNode process stays up. In phase P every new stream gets the same caught OOM; the probe degrades
(failed writes or > 10 s latencies) while the attacker holds; whether another thread takes an OOM is recorded (O2). In R
the heap returns to ≈ B after the next full GC and the probe recovers if the DataNode is still up (no leak: release on
close). The same holds at every larger budget with k per §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM in the xceiver at `PacketReceiver.java:282`, caught and logged at `DataXceiver.java:331`, k in range, dump shows the holder, DataNode up | **mechanism confirmed; endpoint OOM (Java heap), caught in the xceiver** → if V1–V7: `verified-OOM · deployment` → true positive (as U2: the process survives with the heap pinned; owner call, §2.8) |
| O2 | as O1, and an OOM (or `GC overhead limit exceeded`) in another thread: block-pool actor → `Ending block pool service` → `Exiting Datanode`; or the accept loop's 30 s sleep; or responder/scanner/Jetty threads | O1 plus the stronger service effect; record the thread, time after k, and whether the process exits |
| O3 | first OOM in a thread other than the xceiver (e.g. `GC overhead limit exceeded` in the block-pool actor or Jetty) while the holder fills the heap | OOM confirmed with the holder (V5 needs the first error + dump); record the thread and the process outcome |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) without any OOM until the cap | `verified-gap · service-loss` → retry |
| O5 | the DataNode closes trickled streams before k, or heap per stream ≪ 16 MiB (lazy allocation) | mechanism refuted at defaults → false positive if the load was reached |
| O6 | load ends before k for an environment reason: `Too many open files`, `unable to create new native thread`, `DiskOutOfSpaceException`/NameNode "does not have enough … space", or `Xceiver count … exceeds the limit` | invalid for that run (record which); fix the environment item (§2.3) and rerun; the peer limit cannot be the reason below 4097 |
| O7 | k outside the predicted range but the holder confirmed | O1 with the arithmetic corrected (record B, GC space sizes, per-stream overhead from CB) |
| O8 | the connect-ack is not `SUCCESS` or the NameNode refuses `create`/`addBlock` | invalid (harness or environment); fix and rerun |

**Stopping budget.** Per run: phase A ends at the endpoint or the cap of §2.4; P is 300 s; R is 60 s; a run is aborted
15 min after the last stream if neither happened. Whole stage 2: ≤ 30 runs, ≤ 7 h of node time. No escalation beyond the
listed budgets and phases; the JVM-default heap is the last budget. After every run: no Hadoop daemon or harness JVM left
(`jps`, `ps … DataNode|NameNode|XceiverStall|HflushWriters|DnProbe`), heap dumps analysed then deleted (keep size, sha256
prefix, findings), run folder data (blocks) deleted, node lock released.

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build, same flags, fresh format, probe running. k₁ = the failing stream of the
first T run at 2 GiB; fixed after that run and recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | A: N up to 192 at L = 16 MiB; P; R | O1 (or O2) in 3/3, k ∈ [104, 122] |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | caps 384 / 768 / 1536 | O1/O2, k per §2.4 |
| **T-def** shipped heap | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (≈ 30.0 GiB) | cap 2600 | O1/O2 in 3/3, k ≈ 1626–1860; reports the largest budget that reaches the endpoint |
| **D2G, Ddef** diagnostic histograms | 1 each | as T-2G / T-def | histogram at N = 60 / 1500, then on | `byte[]` = N × 16,777,240 B + baseline ± 0.5 %; not V1 runs |
| **CA** low multiplicity (V2) | 3 | defaults, H = 2 GiB | N_A = ⌊0.7 × (k₁ − 1)⌋ streams at L = 16 MiB, trickled, hold 300 s, no P-phase new streams | no OOM; heap after GC = B + N_A × 16 MiB, flat over the hold (< 1 MiB/min); no server close (D3 beaten); probe ≥ 99 % success |
| **CB** matched count, small declared size (V2, attribution) | 3 | defaults, H = 2 GiB | N = k₁ + 16 streams at L = 65,536 (the default client packet scale), trickled, hold 300 s | no OOM; heap rise ≈ N × (65,560 B + overhead): memory follows the declared length, not the stream count; **gives the per-pipeline overhead** used in §2.4 |
| **I1** intervention: bound multiplicity (V4) | 3 | H = 2 GiB, DataNode `dfs.datanode.max.transfer.threads` = N_A (a constraint changed **only in this arm**, V6 exception) | as T-2G (N up to 192) | no OOM; `DataNodeActiveXceiversCount` ≤ N_A + 1; DN log `Xceiver count … exceeds the limit of concurrent xceivers: N_A` for the excess; heap ≤ B + (N_A + 1) × 16 MiB; the probe's new connections are refused while the attacker holds the slots: the protection works **by refusing useful work** — report the probe success rate as the throughput cost |
| **I3** (optional, diagnostic build) | 3 if time | patch `PacketReceiver.doRead` to allocate `min(needed, 64 KiB)` and grow the buffer as bytes arrive (diff saved, separate distribution copy; the unpatched build must still give O1) | as T-2G | no OOM; heap rise ≈ N × 64 KiB; probe unaffected |
| **L-2G** supporting, stock client | 3 | defaults on every daemon, H = 2 GiB; client `dfs.client-write-packet-size` = 16777216 | N up to 192 `hflush` writers, one full 16 MiB packet each, idle with heartbeats | O1 at k_L ≈ k₁ (DN buffer `byte[]` ≈ 16,776,760 B); the client sees pipeline errors ("All datanodes … are bad") for stream k_L. **Owner call:** whether the client's own packet-size setting counts as client behaviour (as the 3-b "job submitter … configuration" level suggests) or as a non-default constraint; the verdict rests on T alone |
| **T-noNN** (optional) | 1 | as T-2G, no NameNode RPCs (§2.5) | N up to 192 | O1, k ≈ k₁ (informs stage 3-b's "unauthenticated client" level) |

V-mapping: V1 = T-2G (3/3) and T-def (3/3); V2 = CA and CB; V3 = heap/dump/histogram vs `DataNodeActiveXceiversCount`/
`BytesWritten`/`PacketsReceived`; V4 = I1 (I3 if run); V5 = first error + dump (2, 4 GiB) / GC log + histogram (larger);
V6 = every capacity setting default in T arms (§2.3); V7 = 2 GiB (standing rule) up to the JVM-default heap.

**Owner calls to note (no change to the design):** (1) as U2, the endpoint O1 is a *caught* OOM with the DataNode up and
its heap pinned; the design records O2 if a fatal thread is hit; (2) arm L's client setting (above); (3) `ulimit -n 16384`
and the 32 MiB per-file block size of T are environment/client choices (§2.3).

`sha256 of §1–§2 at freeze: 243f9b69f47583fd492bdabf251e19c41c38e57b64a68d9eff9a8acf870671c6` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 was run by a fresh OOM-agent session working as Jingsong on **2026-12-06** on `pc82`. Times below are pc82's
clock (MST); daemon logs are UTC. The session checked the freeze first (sha256 of §1–§2 = `243f9b69…`, the stated hash),
took the node lock `/mydata/s4/NODE-LOCK` at 13:01, ran R0 at 13:05, and finished the last run at 17:20: **28 runs,
≈ 4.3 h of node time**, within the ≤ 30 runs / ≤ 7 h budget of §2.7. An API usage limit stopped the session for ≈ 1.5 h
(14:58–16:12). The detached batch driver kept running and lost no run. Amendments after the freeze: **A1–A4** in
[`amendments.md`](amendments.md) (instruments and one histogram point; no change to load, arms, constraints or budgets),
plus k₁ fixed after T2G-1 as §2.8 prescribes.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom/C5/harness/`): `XceiverStall.java` (attacker, §2.5:
NameNode `create` + `addBlock`, raw `Sender.writeBlock`, connect-ack, 6-byte prefix, 1-byte trickle every 20 s, lease
renewal every 20 s, a reader thread per stream to detect server closes, phases A/P/R), `DnProbe.java` (victim probe, §2.5;
an iteration with no answer in 30 s is logged `TIMEOUT`), `HflushWriters.java` (arm L), `run.sh` (one run: fresh format,
NameNode with a 4 GiB heap, then the DataNode in a transient systemd scope, samplers, probe, attacker, endpoint
extraction, block data deleted), `batch.sh` + `spec-r0.txt`, `spec-1.txt`, `spec-main.txt` (sequential driver, PID file
`/mydata/s4/DRIVER-jingsong-C5.pid`, removed at the end; each heap dump is analysed and then deleted), `dump-analyze.sh`
(JDK 8 `jhat` + OQL: `byte[]` by length, holder chain), `summarize.py` (one JSON line per run), `excerpt.sh`, and `i3/` (I3
patch `packetreceiver-i3.diff` and the patched `PacketReceiver.java`). Excerpts for every run are in [`logs/`](logs/)`<run>/`,
and every reading is in `logs/summary-all.jsonl`.

**Environment (recorded per run).** `pc82` (`hostname -f` = `pc82.cloudlab.umass.edu`; the JVM calls it
`node1.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, Ubuntu 22.04, kernel `5.15.0-203-generic`,
125.8 GiB RAM, 8 GiB swap partition (unused). The 3.4.2 distribution from `/mydata/jingsong-s4/hadoop-base` was copied
to `/mydata/jingsong-oom/C5/hadoop` and left unpatched; I3 used the separate copy `hadoop-i3`. OpenJDK `1.8.0_514`,
`+UseParallelGC`, `+UseCompressedOops`, no `-Xms` (InitialHeapSize 2,111,832,064 B). The DataNode JVM ran in a transient
systemd scope with `memory.max = max` and `memory.swap.max = 0`, as C1 did. `MaxDirectMemorySize` = 0 (= heap). MaxHeapSize
was 2,147,483,648 / 4 / 8 / 16 GiB per arm, and **32,210,157,568 B (30.0 GiB)** at the JVM default. `ulimit -n` 16384 in
the DataNode and attacker shells, `ulimit -u` 515,082, `threads-max` 1,030,165; `/mydata` had ≈ 650–700 GB free before
every run. `getconf.txt` in every run folder shows every §2.3 capacity constraint at its default
(`dfs.data.transfer.max.packet.size` 16777216, `dfs.datanode.max.transfer.threads` 4096, `dfs.client.socket-timeout`
60000, block tokens off, no encryption or SASL protection, `simple` auth, `du.reserved` 0, …). The one exception is
`dfs.datanode.max.transfer.threads` = 80 in I1. `conf-diff.txt` shows only the bring-up settings of §2.3. **B** (the
DataNode heap after the last full GC before the attack) = 25.4–25.5 MiB in every run.

### 3.1 Runs and readings

**k** is the attacker stream whose allocation threw. It is read from the `src:` port of the first `OutOfMemoryError` in
the DataNode log, matched to the attacker's per-stream log, and cross-checked against the dump (count of
`byte[16777218]` + 1) where a dump exists. **Probe**: OK / total iterations, then p50 / p99 of one create-write-hflush-
close-read-delete cycle in ms. The baseline before the attack was 15–16/15–16 with p50 ≈ 437 ms in every run (the
≈ 400 ms is the client's `completeFile` back-off). **P** = the 300 s post-endpoint phase of §2.5: hold, trickle, and one
new stream every 5 s. "STW" is the fraction of wall time stopped by GC over P.

| Run | Arm | Heap | Load reached | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability | 2 GiB | (a) 1 stream at L = 16,777,216, trickled; (b) 1 at L + 1; (c) 1 at L, no trickle | none (by design) | (b) closed by the DataNode **12 ms** after its prefix, DN log `Incorrect value for packet payload size: 16777192` (the per-packet check rejects before allocating); (c) closed **60.10 s** after its prefix by `SocketTimeoutException: 60000 millis timeout` (D3); (a), trickled, still open at 150 s; probe 102/102. The `byte[]` histogram totals were too noisy for check (a) (A1) |
| R0b | reachability (A1) | 2 GiB | as R0, plus live dumps | none | live dumps: before **0** `byte[16777218]`; 10 s after (a) **1**, held by `HeapByteBuffer` ← `PacketReceiver.curPacketBuf` ← `BlockReceiver` (1 `BlockReceiver`, 1 `PacketResponder`); after (b) still 1 (U ≤ C per pipeline); 10 s after (a) closed **0**; (b) 12 ms, (c) 60.10 s as in R0 |
| T2G-1 | **T-2G** | 2 GiB | 117 sent in A, then 59 in P | **OOM** `Java heap space` at `ByteBuffer.allocate` ← `PacketReceiver.reallocPacketBuf(PacketReceiver.java:282)` ← `doRead(:173)` ← `receiveNextPacket(:119)` ← `BlockReceiver.receivePacket(:553)` ← `receiveBlock(:1011)` ← `DataXceiver.writeBlock(:920)` ← `Receiver.processOp` ← `DataXceiver.run(:299)`, logged as `DataXceiver error processing WRITE_BLOCK operation`; **DataNode up** | **k = 116** (port; dump 1,983,301,496 B: **115** `byte[16777218]`); attacker saw stream 116 closed (EOF) 33.8 s into the attack; 61 caught OOMs in all (streams 116, 117 and every one of the 59 P streams); no other thread hit an OOM, no block-pool end, no exit; `DataNodeActiveXceiversCount` max 119; `BytesWritten`/`PacketsReceived` grew only by the probe's traffic (+1 MiB / +48 in A); `Remaining` fell 3,680 MiB = 115 × 32 MiB (D4); probe A 17/17, **P 151/151** (p99 1.1 s), R 29/30; STW 0.10 |
| T2G-2 | T-2G | 2 GiB | 117 + 59 | OOM, same stack, caught; DN up | **k = 116**; dump: 115 arrays, 115/115 `HeapByteBuffer` ← `PacketReceiver` ← `BlockReceiver`; probe P 150/150 (p99 1.0 s); STW 0.10 |
| T2G-3 | T-2G | 2 GiB | 117 + 59 | OOM, same stack, caught; DN up | **k = 116**; dump: 115 arrays, chain `PacketReceiver` (115) ← `BlockReceiver` (116) ← `PacketResponder`/`DataXceiver` ← `Daemon`; probe P 150/150 (p99 1.7 s); STW 0.11; A2 end-of-R live dump: 0 arrays, old gen 24.6 MiB |
| CA-1..3 | **CA** low multiplicity | 2 GiB | N_A = ⌊0.7 × 115⌋ = **80** streams, trickled, held 300 s | **none** 3/3 | max heap after full GC 1,317 MiB (predicted B + 80 × 16 MiB ≈ 1,305 MiB); old gen 1,116 / 1,132 / 1,088 MiB at both the start and the end of the hold (slope **0.0 MiB/min**); **0** server closes (D3 beaten); probe P **150/150** in each run (p99 ≤ 452 ms); STW 0.002 |
| CB-1..3 | **CB** small declared size | 2 GiB | k₁ + 16 = **132** streams at L = 65,536, held 300 s | **none** 3/3 | max heap after full GC **45 MiB** (vs 1,868 MiB with 115 streams at 16 MiB); old 25–45 MiB, flat; A3 histogram at N = 132 (CB-2, CB-3): live 47.24 / 47.23 MB against 33.27 MB before the attack (R0b) → ≈ 106 KB per pipeline including its 65,560 B buffer; 0 closes; probe P 150/150 (p99 ≤ 449 ms) |
| I1-1..3 | **I1** `dfs.datanode.max.transfer.threads` = 80 | 2 GiB | 192 attempted in A, 59 in P | **none** 3/3 | `DataNodeActiveXceiversCount` max **81** (the check is `>`): 81 attacker streams held, 111 refused in A and 170 in all (EOF before the connect-ack; DN log `Xceiver count 81 exceeds the limit of concurrent xceivers: 80`); max heap after full GC 1,323 MiB (≈ B + 81 × 16 MiB), old flat; **probe 0/150 in P**: every write failed (`could only be written to 0 of the 1 minReplication nodes`) while the attacker held the slots, and 30/30 in R after the release. The limit stops the OOM **by refusing useful work** |
| T4G-1 | **T-4G** | 4 GiB | 228 + 59 | OOM, same stack, caught; DN up | **k = 227** (predicted 213–246); dump 3,849,681,000 B: **226** arrays, 226/226 via `PacketReceiver` ← `BlockReceiver`; probe P 150/150 (p99 1.5 s) |
| T8G-1 | **T-8G** | 8 GiB | 416 + 59 | OOM, same stack, caught; DN up | **k = 415** (predicted 430–495: O7); at the endpoint old gen 5,593 MB, young 1,366 MB; probe P 144/144 (p99 5.2 s); STW 0.15 |
| T16G-1 | **T-16G** | 16 GiB | 739 + 59 | OOM, same stack, caught; DN up | **k = 738** (predicted 865–991: O7); old 11,185 MB, young 2,821 MB; probe P 134/134 (p99 13.1 s); STW 0.29 |
| Tdef-1 | **T-def** shipped heap | 30.0 GiB | 1,278 + 52 | OOM, same stack, caught; DN up | **k = 1,277**; DataNode RSS 43.6 GiB, 8,540 fds, 2,728 threads; after the endpoint the DataNode was in full-GC thrash: STW 0.59 over P, ≥ 90 % in the worst 60 s window (the protocol's service-loss criterion); probe A 168/169 (p99 7.6 s), **P 95/98** (p99 13.7 s, 3 `TIMEOUT`s of 30 s), R 0/2; 1 P stream timed out waiting for the connect-ack |
| Tdef-2 | T-def | 30.0 GiB | 1,298 + 59 | OOM, same stack, caught; DN up | **k = 1,297**; at the endpoint old gen 20,970,496 K (20.0 GiB), young 0.98 GB; STW 0.42 (worst 60 s window ≥ 0.9); probe P 122/122 (p99 **17.2 s**), R 21/21 (p99 13.7 s) |
| Tdef-3 | T-def | 30.0 GiB | 1,278 + 14 | OOM, same stack, caught; DN up | **k = 1,278**; STW **0.91** over P; probe **P 26/36** (10 `TIMEOUT`s), R 0/2; 4 P streams timed out waiting for the connect-ack |
| L2G-1..3 | **L** stock client, `dfs.client-write-packet-size` = 16 MiB | 2 GiB | 116 / 116 / 115 writers with one full packet each, `hflush`ed, idle with heartbeats | OOM, same stack, caught; DN up; the writer gets `IOException: All datanodes [...] are bad. Aborting...` | **k_L = 116, 116, 115**; dumps: **115 / 115 / 114** `byte[16776739]` (one full 16,646,656-byte packet + checksums + header), held by `PacketReceiver` ← `BlockReceiver`; `BytesWritten` +1.70 GB (these writers do send their data); 59 later writers in P fail the same way; probe P 150/150, 149/149, 150/150 |
| D2G-1 | diagnostic histogram | 2 GiB | histogram at stream 60, then on to 114 | OOM, same stack, caught; k = 113 | at N = 60 live `byte[]` = **1,011,455,904 B = 60 × 16,777,240 + 4.82 MB**; total live 1,035,095,848 B (97.7 % in the arrays) → per-pipeline overhead besides the buffer ≲ 30 KB |
| Ddef-1 | diagnostic histogram (A4) | 30.0 GiB | histogram at stream 1,200, then on to 1,293 | OOM, same stack, caught; **k = 1,292** | at N = 1,200 live `byte[]` = **20,158,296,696 B = 1,200 × 16,777,240 + 25.6 MB** = 99.8 % of 20.20 GB live; probe P 56/57 (p99 10.9 s, `TIMEOUT`s) |
| I3-1..3 | **I3** diagnostic build (`PacketReceiver.doRead` allocates ≤ 64 KiB and doubles only as bytes arrive; [`harness/i3/packetreceiver-i3.diff`](harness/i3/packetreceiver-i3.diff), separate distribution copy, DataNode classpath checked) | 2 GiB | 192 in A (cap) + 59 in P, all held | **none** 3/3 | all **251** streams held (0 server closes); max heap after full GC **54 MiB** (vs 1,868 MiB for 115 streams on the unmodified build, which gives O1 in T-2G 3/3) → ≈ 117 KB per held stream; old 25–26 MiB at the start and end of the hold; probe P 150/150 (p99 ≤ 449 ms); STW 0.003–0.004 |

**Per-stream slope (U vs K).** Live `byte[]` = n × 16,777,240 B + 4–26 MB at n = 1 (R0b), 60 (D2G), 115 (T-2G dumps),
226 (T4G dump) and 1,200 (Ddef). Every trickled stream that sent its 6-byte prefix holds exactly one zero-filled
`byte[16777218]`, reached from `HeapByteBuffer` ← `PacketReceiver.curPacketBuf` ← `BlockReceiver.packetReceiver`. The
DataNode's own counters do not see these bytes. `BytesWritten` and `PacketsReceived` move only with the probe's traffic
(attacker streams: 0 B and 0 packets; ≈ 400 B received per stream against 16 MiB held). `DataNodeActiveXceiversCount`
rises by one per stream. The only counter that moves with the attack is D4's disk reservation (`Remaining` −32 MiB per
stream). No trickled stream was closed by the DataNode before k in any run (CA: 0 closes in 300 s).

### 3.2 Deviations from the design and notes

1. **k below the predicted range at 8 GiB, 16 GiB and the JVM default** (row **O7**: holder confirmed by the D2G/Ddef
   histograms and the dumps). At the endpoint, Parallel GC's adaptive size policy had kept the young generation small
   (0.6 GB at 2 GiB, 1.4 GB at 8 GiB, 2.8 GB at 16 GiB, 1.0 GB at 30 GiB), so the space usable for 16 MiB arrays was
   ≈ 0.65–0.81 H, not the 0.85–0.97 H of §2.4. At 30 GiB the arrays filled the 20.0 GiB old generation: k = 1,277–1,297
   instead of 1,626–1,860. At 2 and 4 GiB, k fell inside the predicted ranges (116 in 104–122; 227 in 213–246).
2. **Other users kept service at 2–16 GiB.** The design predicted that the probe would degrade while the attacker holds
   (§2.7). That did not happen at 2, 4, 8 or 16 GiB: the probe's 64 KiB writes kept fitting in the remaining headroom
   (probe 134–151 OK of 134–151 in P, p99 1.0–13.1 s, rising with the heap). Only new writers whose packet buffer does
   not fit fail: the attacker's P streams and arm L's 16 MiB-packet writers (`All datanodes … are bad`). At the
   **shipped default heap** the DataNode went into full-GC thrash after the endpoint (STW 0.42–0.91 over P, the ≥ 90 % /
   60 s service-loss criterion met in the worst window of every T-def run). Other users' writes then took up to 17 s or
   timed out (probe P 95/98, 122/122, 26/36; Ddef 56/57). The DataNode process never exited and the NameNode never
   marked it dead.
3. **No secondary endpoint (O2) in any run.** Every OOM was in an xceiver at `PacketReceiver.java:282` and was caught.
   No block-pool actor OOM, no `DataNode is out of memory` in the accept loop, no `GC overhead limit exceeded`, no exit.
   No kernel or cgroup OOM kill (`dmesg`).
4. **Release on close is delayed by finalization (A2).** In T2G-1/T2G-2 the heap after the last full GC of the 60 s R
   window was still 1.77–1.80 GB, although every xceiver had ended with `Premature EOF`. `PacketReceiver` has a
   `finalize()`, so a buffer is freed only after the finalizer thread has run and another full GC has followed. With
   `GC.run` + `GC.run_finalization` (end-of-R dumps from T2G-3 on), every dump-enabled arm returned to B with 0 arrays.
   This is not a leak. The 176 abandoned RBW replicas keep their terminated writer thread and its `DataXceiver` (a few KB
   each) until replica recovery.
5. **Instruments amended** (A1: R0's histogram totals carry ≈ 10 MB of finalizable noise, so R0b used live dumps; A3:
   CB had no full GC, so a histogram at N = 132 was added; A4: Ddef's histogram point moved from 1,500 to 1,200, below
   the measured k). The load, arms, constraints and budgets are as frozen.
6. **P-phase connect-ack timeouts at the default heap.** 1, 0 and 4 P streams in Tdef-1..3 got no connect-ack within the
   attacker's 60 s read timeout while the DataNode thrashed. Fewer P streams reached the allocation (14–59), so the OOM
   counts there (15–61) are lower. Not an O6 condition: the load ended at the endpoint, not before it.
7. **Not run:** T-noNN (optional). I3 (optional) ran 3 times on the diagnostic build (no OOM in 3/3 with 251 held streams; on this build a stream holds ≈ 117 KB instead of 16 MiB).
8. **Dumps.** All were analysed and then deleted, as §2.7 says. Size and sha256 prefix are in `logs/deleted-dumps.txt`:
   T2G-1 `b771eff0…`, T2G-2 `51d50cc4…`, T2G-3 `2c1a9656…`, T4G-1 `8a9699d0…`, L2G-1..3 `e096142f…`, `15af71e2…`,
   `2a77d8e2…`, plus the small R0b and end-of-R live dumps.

**Left on the node (`pc82`):** see §4 "Node state".

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md); a caught OOM counts, owner
  ruling of 2026-12-06).
- **Protocol status (detail):** `verified-OOM · deployment`. V1: T-2G 3/3 (k = 116, 116, 116) and T-def 3/3 at the
  shipped heap (k = 1,277, 1,297, 1,278); T-4G, T-8G and T-16G 1/1 each, all O1. V2: CA 3/3 and CB 3/3, no OOM. V3:
  dump and histogram bytes (n × 16,777,240 B held by `PacketReceiver` ← `BlockReceiver`) against `BytesWritten` and
  `PacketsReceived` (0 for the attack) and one xceiver per stream. V4: I1 3/3 no OOM, at the cost of refusing every
  other writer (probe 0/150); I3 (diagnostic build, allocation grown as bytes arrive) 3/3 no OOM, with 251 streams held and every probe write served (150/150). V5: the first error with its thread and stack (`ByteBuffer.allocate` ←
  `PacketReceiver.reallocPacketBuf(PacketReceiver.java:282)` ← … ← `DataXceiver.run`), plus dumps at 2 and 4 GiB showing
  k − 1 arrays at 97–98 % of the used heap. V6: every capacity constraint at its default in all test arms
  (`getconf.txt`). V7: from 2 GiB (ideal) up to the JVM default heap (30.0 GiB), the largest budget, which still reaches
  the endpoint. Supporting arm L: the stock client at its maximum legal packet size reaches the same endpoint at
  k_L = 116, 116, 115 (2 GiB).
- **Reason:** under the default `simple` authentication there is no SASL on the DataNode's transfer port and no block
  token. A client that gets an ordinary block from the NameNode (`create` + `addBlock` on `/tmp`), sends a `writeBlock`
  request and then only the 6-byte packet-length prefix declaring 16 MiB makes the write xceiver allocate a zero-filled
  16 MiB heap buffer before any packet byte arrives. The buffer is kept for the whole pipeline. `dfs.data.transfer.max.packet.size`
  caps each packet (R0: L + 1 is rejected before allocating), and a 1-byte trickle every 20 s beats the 60 s read
  timeout. The only aggregate bound is the 4,096-peer limit, i.e. 64 GiB of declared buffers, above every heap the
  DataNode resolves. The heap therefore fills at exactly one 16 MiB array per stream (CA: flat for 300 s). The 116th
  stream at 2 GiB (≈ 1,280th at the shipped 30 GiB default) throws `OutOfMemoryError: Java heap space` in its xceiver,
  where `DataXceiver.run` catches it. The **DataNode stays up** with k − 1 buffers pinned, and every new pipeline that
  needs a large packet buffer fails the same way (attacker streams, and stock 16 MiB-packet writers). At 2–16 GiB other
  users' small writes kept working. At the shipped default heap the DataNode sat in full-GC thrash after the endpoint,
  and other users' writes slowed to 10–17 s or timed out (partial loss of service). It never exited, because no
  block-pool actor OOM occurred. The same streams declaring 64 KiB (CB) and the transfer-thread limit (I1) remove the
  OOM, so the endpoint follows declared length × stream count. Interpretation: a multiplicity gap (a per-packet cap
  with no byte budget across xceivers; the peer cap is sized 32× above the heap) plus allocation sized by a claim
  rather than by bytes received.
- **For retry:** not applicable.
- **Owner notes:** (a) arm L's client setting (`dfs.client-write-packet-size` = 16 MiB, the largest legal value):
  client behaviour or a non-default constraint? The verdict rests on the T arms alone. (b) The endpoint is a caught OOM
  with the DataNode up; the stronger exit endpoint (O2) was not observed in 28 runs. (c) The §2.4 usable-heap fraction
  was too high at large heaps (O7); the corrected k is reported. (d) T-noNN (no NameNode RPCs, stage 3-b's lowest level)
  was not run.
- **Node state:** `pc82` after the last run (2026-12-06, checked ≈ 17:30 MST): no process of ours (Hadoop daemon, harness JVM, `jhat`, driver); node lock `/mydata/s4/NODE-LOCK` and `/mydata/s4/DRIVER-jingsong-C5.pid` removed; all heap dumps deleted after analysis. `/mydata/jingsong-oom/C5/` holds ≈ 79 MB: `runs/` (28 run folders with logs only; block data, name dirs and per-run conf copies deleted), `harness/` (sources, classes, specs), `excerpts/` (= this folder's `logs/`), `i3-build/` (the compiled I3 class), `batch.log`, `deleted-dumps.txt`. The two distribution copies (`hadoop/`, `hadoop-i3/`, 1.1 GB each) were deleted. They can be recreated from `/mydata/jingsong-s4/hadoop-base` plus `harness/i3/`.
