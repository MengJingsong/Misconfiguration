# C1 — corroboration from real deployments (A7, W2)

**Case:** [`ipc.maximum.data.length--stalled-frame-per-connection`](../cases/ipc.maximum.data.length--stalled-frame-per-connection/ipc.maximum.data.length--stalled-frame-per-connection.md)
(`hadoop:C1`; stage 3-a [`C1.md`](C1.md), stage 3-b [`../stage3b-client-trigger/C1.md`](../stage3b-client-trigger/C1.md)).

**Mechanism:** the Hadoop IPC Reader allocates `data = ByteBuffer.allocate(dataLength)` at the frame length the peer
*declares*, as soon as the 4-byte length arrives and before any frame byte, SASL step or user check
(`Server$Connection.readAndProcess`); only `ipc.maximum.data.length` (128 MiB) bounds one frame, nothing bounds the
sum. An `OutOfMemoryError` there kills the Reader / daemon (3.4.2: `Bug in read selector!` → exit 1; 0.x: Listener
"Out of Memory in server select" → sleep 60 s).

**Snapshot:** 2026-12-09. Fresh session; read only (nothing posted, commented, voted on or logged into; queries carry
technical terms only). Tiers per [README "Corroboration from real deployments"](README.md#corroboration-from-real-deployments-a7-w2-started-2026-12-09).
Raw snapshots and the timestamped log of every request: [`C1/incidents/`](C1/incidents/) (`queries.log`; JIRA `j*.json`
and `<KEY>.json`, lists `m*.json` and `email-<mid>.json`, Stack Exchange `s*.json`, GitHub `g*.json`, NVD `n*.json`,
web pages `*.html`, Hadoop 0.15/0.16/0.19 `Server.java` used to check line numbers in `src/`).

## 1. Query log

74 searches + ~50 page/issue fetches. JIRA = `issues.apache.org/jira/rest/api/2/search`, all projects unless the JQL
names them; lists = `lists.apache.org/api/stats.lua` (`*` = every list of the domain; `core-user` is not indexed);
SE = `api.stackexchange.com/2.3/search/excerpts` (s01–s09) or `/search/advanced` (s10–s13).

| # | Source | Query | Hits | Notes |
|---|---|---|---|---|
| j01 | JIRA | `text ~ "\"RPC data length\""` | 7 | HBase RPC size items (T2/excluded); HDFS-10312 |
| j02 | JIRA | `text ~ "\"longer than maximum configured RPC length\""` | 6 | rejections only (Tez/Pig plans, HDFS-13977) |
| j03 | JIRA | `text ~ "\"is unusually large\""` | 7 | none on point |
| j04 | JIRA | `text ~ "\"Bug in read selector\""` | 1 | HDDS-993 (unrelated) |
| j05 | JIRA | `"Socket Reader"` AND `OutOfMemoryError` | 5 | **HIVE-12683**, MAPREDUCE-4300 |
| j06 | JIRA | `readAndProcess` AND (`OutOfMemoryError` OR `"Java heap space"`) | 9 | **HIVE-12683**, **HBASE-1134**, **HBASE-2900** |
| j07 | JIRA | `"Requested data length"` | 7 | rejections; HDFS-13977 |
| j08 | JIRA | `"Server$Connection.readAndProcess"` | 46 | NPEs / auth errors; HIVE-12683 again |
| j09 | JIRA | `"Server$Connection"` AND (`"Java heap space"` OR `"GC overhead limit exceeded"`) | 8 | HIVE-12683; rest unrelated |
| j10 | JIRA | `"Socket Reader"` AND (heap / GC overhead / OOM) | 5 | same as j05 |
| j11 | JIRA | 21 projects × (nessus/nmap/qualys/port scan/security scan/vulnerability scan) × (OOM/heap) | 6 | **KAFKA-14088**, **THRIFT-601** |
| j12 | JIRA | HADOOP/HDFS/MR/HBASE/YARN ≤ 2011, OOM × ipc/rpc × (browser/telnet/http/wrong port/garbage/random data/mismatch) | 28 | HBASE-2900; HADOOP-6460 etc. (other holders) |
| j13 | JIRA | HIVE/THRIFT/IMPALA/… × Thrift transports × OOM | 31 | **HIVE-6468**, THRIFT-2660, THRIFT-1643 |
| j14 | JIRA | `"RPC data length of"` | 3 | HBASE-27544/27664 (not OOM) |
| j15 | JIRA | HBASE × `max.request.size` × OOM/heap | 1 | HBASE-15212 (design) |
| j16 | JIRA | `saslReadAndProcess` / `processUnwrappedData` / `unwrappedData` × OOM/heap | 5 | none on point |
| j17 | JIRA | `"Unexpected data length"` OR `"Incorrect header or version mismatch"` × OOM/heap | 1 | **HDFS-4940** |
| j18 | JIRA | HDFS block-report summaries × OOM/memory/heap | 2 | HDFS-17097 (fuzzing; excluded) |
| m01 | lists user@hadoop | `"readAndProcess" OutOfMemoryError` | 0 | |
| m02 | lists user@hadoop | `readAndProcess` | 13 | **2019-10-23 Samza/YARN OOM thread** |
| m03 | lists user@hadoop | `"Socket Reader" OutOfMemoryError` | 0 | |
| m04 | lists user@hadoop | thread subject (replies) | 1 | no replies |
| m05 | lists `*`@hadoop | `"Requested data length"` | 47 | HDFS-13977 traffic; 2019-11-08 block-report thread |
| m06 | lists `*`@hadoop | `"Bug in read selector"` | 10 | commits only (HADOOP-11780) |
| m07 | lists `*`@hadoop | `readAndProcess OutOfMemoryError` | 6 | 2006–2013 commits |
| m08 | lists `*`@hadoop | `ByteBuffer.allocate readAndProcess` | 12 | commits (HADOOP-9676 etc.) |
| m09 | lists common-user | thread subject of the 2012 0.19 report | 4 | **0.19 NameNode thread** (all replies read) |
| m10 | lists `*`@hadoop | `"Out of Memory in server select"` | 16 | **0.19 NN thread**, **2007 HBase-master thread** |
| m11 | lists `*`@hbase | `"Out of Memory in server select"` | 44 | HBASE-1134 traffic, commits |
| m12 | lists `*`@hadoop | thread subject of the 2007 report | 2 | report + one reply |
| m13–m14 | lists core-user | `readAndProcess`; `"Out of Memory in server select"` | 0, 0 | list not indexed |
| m15 | lists `*`@hadoop | `HeapByteBuffer readAndProcess` | 0 | |
| m16 | lists `*`@hadoop | `"Socket Reader" "Java heap space"` | 39 | MAPREDUCE-4300 traffic; 2019 Samza thread |
| m17 | lists `*`@hadoop | `"ipc.maximum.data.length" heap` | 9 | HADOOP-16452; safe-mode thread (no OOM) |
| m18–m19 | lists `*`@bigtop | `TestCLI OOM namenode`; `HDFS-4940` | 1, 0 | no root cause of HDFS-4940 published |
| m20 | lists `*`@hadoop | `"Listener.doRead" "Java heap space"` | 8 | same two T1 threads |
| m21 | lists `*`@hadoop | `"Listener.doRead" "GC overhead limit exceeded"` | 0 | |
| m22 | lists `*`@hbase | `"Server$Connection.readAndProcess" "Java heap space"` | 0 | |
| s01–s05 | SE stackoverflow | readAndProcess OOM; "Requested data length" (±RPC length); readAndProcess [hadoop]; "Socket Reader" OOM | 0,0,17,1,0 | s03: no OOM (SO 52041644 JN, 18741650 HBase: connection resets) |
| s06–s09 | SE stackoverflow / serverfault | "Out of Memory in server select"; namenode OOM "Socket Reader"; namenode OOM ipc (serverfault); rpc port OOM wrong port | 0,0,0,0 | |
| s10–s13 | SE advanced | readAndProcess OOM; Out of Memory in server select; ByteBuffer.allocate ipc Server; Requested data length … RPC length | 0,50,0,1 | s11: no Hadoop item; s13: SO 39952853 (excluded-notable) |
| g01–g05 | GitHub issues API | `"readAndProcess" "OutOfMemoryError"`; `"Bug in read selector"`; `"Requested data length" "OutOfMemoryError"`; `"org.apache.hadoop.ipc.Server" "ByteBuffer.allocate" OutOfMemoryError`; `"Socket Reader" "readAndProcess" "Java heap space"` | 2,71,7,0,0 | all noise (Flink #819 = FLINK-819) |
| n01–n05 | NVD API | Thrift large memory allocation; Hadoop RPC DoS memory; Apache Hadoop DoS; Kafka SASL allocation; ZooKeeper allocation length | 4,0,2,0,0 | **CVE-2020-13949** (+ fbthrift CVE-2019-11938/3553/11939) |
| w01–w11 | WebSearch (standard) | "Bug in read selector" OOM namenode; Socket Reader readAndProcess heap ByteBuffer.allocate; namenode OOM nessus/qualys 8020; "Requested data length" … OOM; namenode "Requested data length" scanner; IPC OOM readAndProcess heap dump; "Out of Memory in server select" readAndProcess; `Server$Connection.readAndProcess` OOM mailing list; `ipc.server.max.connections` OOM; namenode 8020 scanner OOM hrpc; "Out of Memory in server select" (mail archives only); + 3 follow-ups (Chinese-language, `Socket Reader #1 for port`, grokbase title) | ~16 each | w06 found mail-archive common-user msg15814 (= the 0.19 thread); w11 found grokbase cdh-user lead (HTTP 522, unreadable) |

Unreachable: Cloudera Community threads now need a login (`cloudera-*.html` show "Access Denied"; not logged in);
grokbase returned HTTP 522.

## 2. T1 items

| # | Source + URL | Date | Deployment kind | Hadoop version | Security | Trigger cause | Evidence tying it to the code path |
|---|---|---|---|---|---|---|---|
| T1-1 | common-user list, "0 tasktrackers in jobtracker but all datanodes present" — https://lists.apache.org/thread/3tg8lzqy1rbtnxjsqlqo517x283bkhx3 (mirror https://www.mail-archive.com/common-user@hadoop.apache.org/msg15814.html); 3 replies read | 2012-01-11 (log) / 01-12 (post) | production cluster "running perfectly for months", after a restart | 0.19 | simple (0.19 has no Kerberos) | unknown | NameNode log: `WARN ipc.Server - Out of Memory in server select` / `java.lang.OutOfMemoryError: Java heap space at java.nio.ByteBuffer.allocate(ByteBuffer.java:312) at org.apache.hadoop.ipc.Server$Connection.readAndProcess(Server.java:804) at …Listener.doRead(Server.java:400) at …Listener.run(Server.java:309)`. Checked against `release-0.19.1`/`0.19.2` `Server.java`: line 804 is `data = ByteBuffer.allocate(dataLength);` (the frame buffer; no cap in 0.19, `hrpc` header mandatory). Effect matches: NN stuck in safe mode, JobTracker 0 trackers (the 0.19 Listener sleeps 60 s per OOM). Replies only suggest more heap / namespace size; the holder is not diagnosed. |
| T1-2 | HDFS-4940 "namenode OOMs under Bigtop's TestCLI" — https://issues.apache.org/jira/browse/HDFS-4940 | 2013-06-27 … 08-27 | Bigtop integration-test cluster running packaged 2.1.0-beta RC bits (staging/QA, not a unit test) | 2.1.0-beta RC (before HADOOP-9676) | not stated (Bigtop TestCLI; likely simple) | unknown (accidental; never root-caused, closed Cannot Reproduce) | NN OOMs "quite reliably regardless of the heap size settings"; developer diagnosis from the NN heap dump (Colin McCabe): "1 GB of data being held in the 'data' element of a `org.apache.hadoop.ipc.Server$Connection` object … the RPC layer reads 4 bytes from the client, and allocates a buffer of that size"; Suresh Srinivas: "I agree with your assessment based on that alone." Led to HADOOP-9676 (the per-frame cap). Also stage-3-a prior art (partial). |
| T1-3 | common-user list, "Strange HBase behavior" — https://lists.apache.org/thread/mqpt87xnmx24wfo2xlpjoz6od74ycbkl (reply: …/v90k421qtszb7zcgo27qqrtlodok0vg2) | 2007-12-04 | user's own single-node install (fresh trunk build, empty DFS) | trunk ≈ 0.15/0.16-dev (HBase master on Hadoop's `ipc.Server`) | none (pre-security) | unknown; happened "when going to HBase's web interface" (a non-RPC connection to an IPC port is plausible, not shown) | HBase master log: `WARN org.apache.hadoop.ipc.Server: Out of Memory in server select` / `OutOfMemoryError: Java heap space at java.nio.ByteBuffer.allocate(ByteBuffer.java:312) at org.apache.hadoop.ipc.Server$Connection.readAndProcess(Server.java:503) at …Listener.doRead(Server.java:379)`. In `release-0.15.1` line 503 is `data = ByteBuffer.allocate(dataLength);` and the `hrpc` header is optional (any other first 4 bytes are taken as the length); with no data loaded, the failing allocation itself must be the huge one. Then the regionserver became unreachable. Reply (stack): "give your hbase master more memory." |

Caveat for all three: they predate the per-frame cap (HADOOP-9676, 2.1.0-beta), so the most likely trigger is one
oversized or garbage declared length, not C1's many stalled sub-cap frames; the stack (T1-1, T1-3) or heap dump (T1-2)
shows the same allocation, not the multiplicity trigger. T1-3 is the weakest (pre-release build, HBase daemon on
Hadoop's `Server` class); demote to T1? if "user's own cluster" is read narrowly.

## 3. T1? items

| # | Source + URL | Date | Deployment kind | Hadoop version | Security | Trigger cause | Evidence | Why not T1 |
|---|---|---|---|---|---|---|---|---|
| T1?-1 | HIVE-12683, comment by the reporter — https://issues.apache.org/jira/browse/HIVE-12683 | 2015-12-07 (log) | AWS EMR cluster, Tez AM of a 2.5 TB Hive benchmark | 2.x (EMR; `Server.java:1510`) | not stated (EMR default simple) | accidental workload pressure | `FATAL [Socket Reader #1 for port 55739] …YarnUncaughtExceptionHandler: Thread … threw an Error. Shutting down now… java.lang.OutOfMemoryError: GC overhead limit exceeded at java.nio.ByteBuffer.allocate(ByteBuffer.java:331) at org.apache.hadoop.ipc.Server$Connection.readAndProcess(Server.java:1510) at …Listener.doRead … Reader.doRunLoop`; the AM exited. | Same allocation is the failure site and the daemon died through the Reader, but "GC overhead limit exceeded" plus handler and dispatcher OOMs at the same time show the heap was already full of workload state; fixed by larger containers. The frame buffers are not shown to be the consumer. |
| T1?-2 | user@hadoop, "OOM in Yarn NodeManager due to several failed applications and application attempts" — https://lists.apache.org/thread/djb1s2ptgxfwnwh9gk6ys5r24bl1xj0b | 2019-10-23 | 3-node YARN cluster running Samza applications | 2.x (`checkDataLength` at `Server.java:1657`) | not stated | accidental (NM re-registration carrying many failed-attempt states) + operator raised the limit | RM log `Socket Reader #1 for port 8025: readAndProcess … Requested data length 107771315 is longer than maximum configured RPC length 67108864` → operator set `ipc.maximum.data.length` = 134217728 → "Now the active RM started getting OOM": `IPC Server handler 0 on 8025, call …registerNodeManager … java.lang.OutOfMemoryError: Java heap space at com.google.protobuf.ByteString.copyFrom … NMContainerStatusProto.<init>`; fixed by RM `-Xmx` 256m → 1024m. | OOM is in the handler's protobuf copy of a ~103 MiB frame, not at the Reader allocation; one legitimate frame, not stalled connections. It does show a near-cap declared frame (the Reader buffer + its parse copy) exhausting a small daemon heap right after the cap was raised — a misconfiguration story close to C1's budget argument. |

## 4. T2 class-level items (not counted)

| # | Source | System | Mechanism | Why same class |
|---|---|---|---|---|
| T2-1 | KAFKA-14088 — https://issues.apache.org/jira/browse/KAFKA-14088 (2022-07) | Kafka broker 2.2.1 (repro on 2.8.1, 3.2.0), customer sites | Heap dump: ~4 `KafkaChannel → NetworkReceive → HeapByteBuffer` of ~1.5 GB each; the reporter reproduced with `nmap -p 9092 -T4 -A` and found "the customer did use a vulnerability scanning tool … and each operation caused kafka to crash". A commenter: under Kerberos/SASL the receive is capped (`Invalid receive (size = …)`) | Per-connection receive buffer sized by the declared length before the bytes arrive, multiplied across connections, triggered accidentally by a scanner in production — C1's mechanism and multiplicity in another system; notably Kafka's pre-auth SASL path has a small cap, Hadoop's has the full 128 MiB. |
| T2-2 | HIVE-6468 — https://issues.apache.org/jira/browse/HIVE-6468 (2014-02) | HiveServer2 / Metastore (Thrift SASL transport), Hive 0.12 on Hadoop 2.2 | `curl localhost:10000` → `OutOfMemoryError: Java heap space at org.apache.thrift.transport.TSaslTransport.receiveSaslMessage` ← `TSaslServerTransport.handleSaslStartMessage` | Declared SASL payload length allocated before authentication; a wrong-protocol client (HTTP to the binary port) suffices. Fix line THRIFT-2660 ("Validate the bytes received in TSaslTransport"). |
| T2-3 | CVE-2020-13949 (NVD), Apache Thrift 0.9.3–0.13.0; also fbthrift CVE-2019-11938 / -3553 / -11939 | Thrift servers (Java etc.), embedded in Hive, Impala, HBase Thrift gateway | "malicious RPC clients could send short messages which would result in a large memory allocation" | Advisory for the same allocation-by-declared-size class. |
| T2-4 | THRIFT-601 — https://issues.apache.org/jira/browse/THRIFT-601 (2009-10) | Cassandra on Thrift 0.2 (port 9160) | `dd if=/dev/urandom count=1 \| nc $host 9160` → OOM at `TBinaryProtocol.readStringBody`; Jonathan Ellis: "easy to achieve the same result through human error (… incompatible protocols … connecting to the wrong port …)" | Declared string length allocated before data; accidental triggers named by an operator-side developer. |
| T2-5 | HBASE-1134 — https://issues.apache.org/jira/browse/HBASE-1134 (2009-01); also HBASE-2900 (2010-08) | HBase 0.19 HMaster / 0.20 RegionServer (`HBaseServer`, a fork of Hadoop `ipc.Server`) | Production: "After updating our prod, someone used a piece of software with the 0.18 client in it and it OOME'd the master" — `OutOfMemoryError at HBaseRPC$Invocation.readFields ← HBaseServer$Connection.processData ← readAndProcess`; HBASE-2900: 0.89 client vs 0.20 server → RS `OutOfMemoryError, aborting` (usedHeap 23 MB of 695) | Wrong-version client's bytes read as a declared length inside the request (after the frame, a different code path); accidental, in production. |
| T2-6 | KAFKA-4090 — https://issues.apache.org/jira/browse/KAFKA-4090 (2016-08) | Kafka Java client 0.9–2.1 | A client misconfigured to talk PLAINTEXT to an SSL port reads TLS bytes as a response size and allocates it → client JVM OOM | Mirror image on the client side: declared length from a wrong-protocol peer allocated before the bytes arrive. |

## 5. Excluded but notable

- **HADOOP-9441** ("blew the heap on my test cluster") and **HADOOP-9676** — a developer's own crafted packet / code
  reading; stage-3-a prior art, not incidents.
- **MAPREDUCE-4300** (0.23.3 MR AM): `Exception in thread "Socket Reader #4 for port 50500" java.lang.OutOfMemoryError:
  Java heap space` among four dying threads; no frame, heap attributed to the AM. Bystander, like T1?-1.
- **Production near-cap frames (no OOM):** HADOOP-16452 (Cloudera support: DataNodes with > 7 M blocks send block reports
  over 64 MB, "seeing an increasing number of these cases"; led to the 128 MiB default); user@hadoop 2019-11-08
  (`Requested data length 145530837 is longer than maximum configured RPC length 144217728` — the operator had already
  raised the limit); SO 39952853 (113,675,682-byte block report; limit raised to 128 MiB); HDFS-13977 (NN killed
  itself when JNs rejected an oversized journal frame); Tez/Pig plan submissions (TEZ-494, PIG-4443). Legitimate clients
  do send frames near the cap, and operators raise it — each such frame is allocated whole by the Reader.
- **HBASE-15212** (2016): HBase developers considered a heap-scaled request cap (heap × 0.2 / handlers) and rejected it
  ("We shouldn't be guarding against lots of requests being too large") — the aggregate gap discussed and left open by
  design in a sibling RPC server.
- HADOOP-11780 (Reader thread death from a race, not memory); HBASE-27544 / HBASE-27664 (huge HBase requests → SIGSEGV /
  RuntimeException, not OOM); HDFS-17097 (fuzzing a config, other holder); HADOOP-6460 / HADOOP-4797 (other IPC holders).
- Unverified lead: grokbase copy of cdh-user "Best way tune in to Hadoop Heap size Parameter" (2013), whose search
  snippet mentions an `ipc.Server` OOM on a `DatanodeProtocol.blockReport` call; the page returned HTTP 522 and the
  Cloudera forums need a login, so it is not rated.

## 6. Conclusion

**corroborated: 3 T1 items (0 with Kerberos on)**; T1?: 2; T2: 6.

The allocation at the declared frame length has run a real NameNode (0.19, production), a staging NameNode (2.1.0-beta,
heap dump with 1 GB in `Server$Connection.data`) and a user's HBase master on Hadoop's `ipc.Server` out of memory, all
with accidental or unknown causes, so the code path does fail in the wild without an attacker. All three predate the
per-frame cap and show one huge or garbage length, not C1's many stalled sub-cap frames; no report was found under
Kerberos or in a capped (≥ 2.1.0-beta) Hadoop release, where the closest items are near-cap legitimate frames and an RM
OOM right after an operator raised the cap (T1?-2). The multiplicity trigger itself — scanner traffic pinning one large
declared-size buffer per connection until the heap is gone — is documented in production only for Kafka (T2-1), and the
pre-authentication variant for Hive's Thrift SASL transport (T2-2), which supports W2's threat model by analogy but not
as Hadoop corroboration.
