# C5 — corroboration from real deployments (A7, W2; snapshot 2026-12-09)

**Case:** [`dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver`](../cases/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver.md)
(`hadoop:C5`; stage 3-a [`C5.md`](C5.md) `new`; stage 3-b [`../stage3b-client-trigger/C5.md`](../stage3b-client-trigger/C5.md), Kerberos arm confirmed).

**Mechanism in one line.** Each DataNode write xceiver's `BlockReceiver` owns a heap `PacketReceiver(false)`. On the
6-byte length prefix it allocates the packet length the writer *declares* (≤ `dfs.data.transfer.max.packet.size` =
16 MiB, `ByteBuffer.allocate` in `reallocPacketBuf`) before any packet byte arrives, and it keeps that buffer while the packet
trickles in. Many slow or stalled pipelines (bounded only by 4096 transfer threads) → `OutOfMemoryError: Java heap space` at
`PacketReceiver` (`doRead` → `reallocPacketBuf`), caught by `DataXceiver.run` ("DataXceiver error processing WRITE_BLOCK
operation"). The DataNode stays up under heap pressure or full-GC thrash.

**Criteria:** tiers T1 / T1? / T2 / excluded as defined in [README.md, "Corroboration from real deployments (A7, W2)"](README.md#corroboration-from-real-deployments-a7-w2-started-2026-12-09).
Read only: nothing was posted, commented, voted on or logged into. Queries used technical terms only. Raw snapshots and
the full query log are in [`C5/incidents/`](C5/incidents/) (`queries.log`; `jira-j*.json`, `ml-m*.json`, `se-s*.json`,
`gh-g*.json`, issue/CVE JSON, HTML pages). Downloaded pages were treated as data only.

## 1. Query log

About 109 requests in all: 21 JIRA searches, 16 JIRA/issue reads, 13 list searches + 2 email reads, 12 Stack Exchange
searches + 1 body fetch, 8 GitHub issue searches + 1 gist, 15 WebSearch queries, 1 WebFetch (403), about 20 page,
Wayback and CVE fetches. JIRA = `issues.apache.org/jira/rest/api/2/search` (≥ 2.5 s apart). Lists = `lists.apache.org/api/stats.lua`
(`d=lte=30y`). SE = `api.stackexchange.com/2.3/search/{excerpts,advanced}`. GH = `api.github.com/search/issues`
(unauthenticated; `gh` CLI not installed). WS = WebSearch tool, standard mode.

| # | Source | Query | Hits | Notes |
|---|---|---|---|---|
| j1 | JIRA (all projects) | `text ~ "PacketReceiver" AND (text ~ "OutOfMemoryError" OR text ~ "\"Java heap space\"")` | 1 | HDFS-11608 (client OOM; DN rejected the packet) |
| j2 | JIRA (HBASE, HIVE, SPARK, FLUME, AMBARI, IMPALA, ACCUMULO, KAFKA, FLINK, PHOENIX, OOZIE, SOLR, TEZ, SQOOP, STORM, NIFI) | `(PacketReceiver OR BlockReceiver) AND (OutOfMemoryError OR OOM OR "Java heap space")` | 3 | HBASE-14790, AMBARI-22873, AMBARI-14714: none |
| j3 | JIRA | `"DataXceiver error processing WRITE_BLOCK" AND (OutOfMemoryError OR "Java heap space" OR "GC overhead")` | 4 | HDFS-3600 (T1?), HDFS-13393, HDFS-11608, HDFS-16664 |
| j4 | JIRA | `receivePacket AND (OutOfMemoryError OR "Java heap space" OR "GC overhead")` | 2 | HDFS-3600, HDFS-11608 |
| j5 | JIRA | `"Incorrect value for packet payload size"` | 3 | HDFS-17630, HDFS-12393, HDFS-11608 (as in stage 3-a) |
| j6 | JIRA (downstream, as j2 + BIGTOP, KYLIN) | `DataXceiver AND (OutOfMemoryError OR "Java heap space")` | 1 | HBASE-14735: none |
| j7 | JIRA HBASE | `datanode AND xceiver AND (OutOfMemoryError OR "Java heap space" OR heap)` | 3 | HBASE-24 (DN OOME from many open *readers*), HBASE-823, HBASE-5074 |
| j8 | JIRA HDFS, HADOOP | `"slow writer" AND (heap OR OutOfMemoryError OR OOM OR memory)` | 2 | none |
| j9 | JIRA HDFS, HADOOP | `("too many open files" OR "open streams" OR "open output streams") AND datanode AND ("Java heap space" OR "GC overhead")` | 0 | — |
| j10 | JIRA | `DataXceiver AND "Java heap space"` | 2 | HDFS-47 (T1?), HDFS-11608 |
| j11 | JIRA | `"GC overhead limit exceeded" AND (BlockReceiver OR PacketReceiver OR DataXceiver)` | 0 | — |
| j12 | JIRA | `BlockReceiver AND "Java heap space"` | 2 | HDFS-47, HDFS-11608 |
| j13 | JIRA (downstream) | `summary ~ datanode AND (OutOfMemoryError OR "heap space" OR OOM)` | 1 | HBASE-24 |
| j14 | JIRA HDFS ≥ 2014 | `summary ~ datanode AND summary ~ (GC OR heap OR memory) AND (write OR pipeline)` | 2 | HDFS-14702, HDFS-8859 (replica map): none |
| j15 | JIRA HDFS, HADOOP | `"heap dump" AND datanode AND ("byte[]" OR PacketReceiver OR BlockReceiver)` | 8 | none on point (HDFS-17916 client byte arrays; HADOOP-6460 IPC → T2-like, not used) |
| j16 | JIRA HDFS, HADOOP | `("full GC" OR "long GC") AND datanode AND (xceiver OR BlockReceiver OR "write pipeline")` | 6 | HDFS-6967 (T2); rest none |
| j17 | JIRA | `receiveBlock AND (OutOfMemoryError OR "heap space")` | 3 | HDFS-3600, HDFS-11608, HDFS-162 |
| j18 | JIRA | `DataXceiver AND "GC overhead limit exceeded"` | 0 | — |
| j19 | JIRA HDFS | `datanode AND ("slow client(s)" OR "stuck/hung pipeline" OR stalled) AND (heap OR OutOfMemoryError)` | 4 | HDFS-47; HDFS-9239, -9924, -1795 none |
| j20 | JIRA HDFS, HADOOP | `(SaslDataTransferServer OR "dfs.data.transfer.protection") AND (OutOfMemoryError OR "heap space" OR OOM)` | 0 | no Kerberos/SASL-era DN OOM report |
| j21 | JIRA HDFS, HADOOP | `kerberos AND datanode AND "Java heap space"` | 1 | HDFS-10756: none |
| r | JIRA issue reads | HDFS-3600, -11608, -13393, -5500, -14945, -2573, -7283, -5262, -6967, HBASE-24, HDDS-10816, HDDS-1486, KAFKA-4090 (JGRP-2135 on issues.redhat.com: moved, not read); HDFS-47, -2452, -162 read from stage 3-a's `C5/` | — | full text, comments |
| m1 | lists `*@hadoop.apache.org` | `PacketReceiver OutOfMemoryError` | 5 | commit mails only |
| m2–m4 | lists user@, hdfs-user@, common-user@hadoop | `"Java heap space" DataXceiver` | 0 / 0 / 5 | 2007 MR-task OOM threads: none |
| m5–m7 | same three lists | `OutOfMemoryError DataXceiver` | 4 each | one thread (2015 rolling upgrade 2.4.1→2.6.0): `unable to create new native thread` → excluded |
| m8 | user@hbase | `OutOfMemoryError DataXceiver` | 2 | 2008 "More Hbase exceptions": native-thread OOM in `BlockReceiver.receiveBlock` → excluded |
| m9–m10 | hdfs-dev@, user@hadoop | `OutOfMemoryError BlockReceiver` | 1 / 4 | Jenkins mail; same 2015 thread |
| m11–m13 | user@hadoop, user@hbase | `PacketReceiver`; `PacketReceiver heap`; `"heap space" datanode write` | 3 / 0 / 2 | none on point |
| s1–s3 | SE excerpts, stackoverflow | `PacketReceiver OutOfMemoryError`; `"DataXceiver error processing WRITE_BLOCK" OutOfMemoryError`; `BlockReceiver.receivePacket "Java heap space"` | 0 | — |
| s4–s7 | SE excerpts, SO / serverfault | `PacketReceiver`; `datanode OutOfMemoryError DataXceiver` (SO); `datanode OutOfMemoryError` (SF); `datanode "Java heap space" write` | 50 / 0 / 0 / 1 | unrelated (networking; EMR MR task OOM) |
| s8–s11 | SE advanced | `PacketReceiver.doReadFully`; `DataXceiver OutOfMemoryError`; `datanode heap space WRITE_BLOCK`; SF `datanode heap` | 0 | — |
| s12 | SE advanced, SO | `DataXceiver` | 28 | 8 bodies read: none shows a DN heap OOM; Q49345768 is a unit-test minicluster (excluded) |
| g1–g8 | GitHub issues | `"PacketReceiver" "OutOfMemoryError"`; `"DataXceiver error processing WRITE_BLOCK" "heap space"`; `"BlockReceiver.receivePacket" "OutOfMemoryError"`; `"PacketReceiver.doRead" datanode`; `datanode "Java heap space" "DataXceiver"`; `"dfs.client-write-packet-size" OutOfMemoryError`; `PacketReceiver OutOfMemoryError datanode`; `DataXceiver OutOfMemoryError WRITE_BLOCK` | 1,0,0,0,0,0,0,1 | unrelated (a JBoss PR; HDFS-16664 PR) |
| w1 | WS | `"PacketReceiver" "OutOfMemoryError: Java heap space" datanode` | ~19 | Cloudera 24133 (read: excluded, see §5); HDFS-162, HDFS-7283, HDFS-2573 |
| w2 | WS | `"DataXceiver error processing WRITE_BLOCK operation" "java.lang.OutOfMemoryError: Java heap space"` | ~20 | Cloudera 173843 (T1?), Aliyun 560352 (excluded) |
| w3 | WS | `"reallocPacketBuf" OutOfMemoryError` | ~13 | none Hadoop; JGRP-2135 (class idea, not read) |
| w4 | WS | `"PacketReceiver.doReadFully" OutOfMemoryError heap datanode` | ~17 | Tencent 1404118 (Premature EOF, thread limit: excluded), STORM-2158, KAFKA-664 (not used) |
| w5 | WS | `datanode OutOfMemoryError PacketReceiver receivePacket 内存溢出 DataXceiver` | ~16 | HDFS-5500 (read: excluded-notable) |
| w6 | WS | `datanode "OutOfMemoryError" many concurrent writers HBase WAL Flume HDFS sink datanode heap BlockReceiver` | ~18 | mail-archive core-dev msg22375/22761/15616 = HDFS-162 thread (read: native OOM) |
| w7 | WS | `"BlockReceiver.receivePacket" "OutOfMemoryError"` | ~13 | none Hadoop |
| w8 | WS | `"dfs.client-write-packet-size" datanode heap OutOfMemory large packet` | ~18 | HDFS-7276 (client side), Huawei ALM-14008 (generic) |
| w9 | WS | `"java.lang.OutOfMemoryError" "at org.apache.hadoop.hdfs.protocol.datatransfer.PacketReceiver"` | ~17 | Cloudera 52471 (client OOM: excluded), cnblogs, wikimedia (other daemons) |
| w10 | WS | `datanode heap dump byte[] PacketReceiver BlockReceiver xceivers full GC write pipelines memory` | ~18 | generic GC/heap-dump docs |
| w11 | WS | `hbase regionserver datanode "OutOfMemoryError: Java heap space" "DataXceiver" writeBlock mailing list` | ~19 | Cloudera blog (redirected; not read) |
| w12 | WS | `cdh-user groups.google.com datanode "Java heap space" DataXceiver WRITE_BLOCK` | ~16 | Cloudera HPROF thread (T1?) |
| w13 | WS | `"Multiple HPROF files are getting generated with hdfs user" datanode` | ~15 | same thread; read via Wayback (m-p/54394); WebFetch f1 got 403 |
| w14 | WS | `"Incorrect value for packet payload size" datanode` | ~14 | none (HADOOP-3006 only) |
| w15 | WS | `Flume HDFS sink many open files datanode OutOfMemoryError heap xceiver slow writers` | ~19 | Flume-side issues only |
| v | CVE API (cveawg.mitre.org) | CVE-2022-34917, CVE-2020-13949, CVE-2021-37137 | 3 | T2 |
| p | pages / Wayback | Cloudera 24133, 173843, 52471, 54394 (Wayback `id_`); Aliyun 560352; Tencent 1404118; Huawei mrs_01_1705, ALM-14008; IBM 7258878, 966849; cnblogs; wikimedia P4868; mail-archive ×5; gist | — | read as data |

## 2. T1 items

None. No report from a real deployment shows an `OutOfMemoryError` thrown from `PacketReceiver` (`doRead` /
`reallocPacketBuf` / `doReadFully`), or a heap histogram dominated by `PacketReceiver` packet buffers. No report names
the per-pipeline declared-size buffer as the holder.

## 3. T1? items (same daemon and symptom, plausibly the same path, not shown)

| Source + URL | Date | Deployment kind | Hadoop version | Security | Trigger cause | Evidence (short) | Why not T1 |
|---|---|---|---|---|---|---|---|
| HDFS-47 "dead datanodes because of OutOfMemoryError", https://issues.apache.org/jira/browse/HDFS-47 (snapshot in stage 3-a `C5/HDFS-47.json`) | 2008-02-27 | production grid (MR jobs: maps stream 40–60 DFS files and write 2 each; reduces write ~70 files) | 0.16 trunk nightly (#810) | unknown (pre-security era, so simple) | accidental (load: many concurrent, slow writers) | `DataXceiver: java.lang.OutOfMemoryError: Java heap space at java.io.BufferedInputStream.<init>` in `DataNode$DataXceiver`. `jmap -histo`: 25,039 `[B` = 918,792,056 B of a 1000 MB heap. Developer diagnosis (R. Angadi): "around 500 connections … need around 200MB … only needs a few times more connections to run out of memory", "Most of these are writing new blocks", "slow writes have bigger penalty in terms of buffer space used". | Predecessor code (0.16): the holder is a fixed-size per-connection stream buffer (`io.file.buffer.size`), not the writer-declared `PacketReceiver` buffer. The root cause was never confirmed (closed stale, Not A Problem, 2011). Same role and same multiplicity, different code. |
| HDFS-3600 "DataNode is not responding After throwing java.lang.OutOfMemoryError: Direct buffer memory", https://issues.apache.org/jira/browse/HDFS-3600 (`C5/incidents/HDFS-3600.json`) | 2012-07-04 | tester's own 1 NN + 4 DN cluster, 10-thread write/append/read client for 4 h (QA stress, not production) | 2.0.0-alpha | unknown | accidental (sustained write load) | `DataXceiver error processing WRITE_BLOCK operation … java.lang.OutOfMemoryError: Direct buffer memory at … sun.nio.ch.Util.getTemporaryDirectBuffer … BlockReceiver.readToBuf(BlockReceiver.java:405) … readNextPacket(:452) … receivePacket(:511) … DataXceiver.writeBlock(:464)`. DN marked dead, GC still running. | Same packet-read step of the write path, but **direct** memory: the JDK's per-thread temporary direct buffer for socket reads, with `-XX:MaxDirectMemorySize=1G` and `-XX:+DisableExplicitGC`. Not heap, not the declared-size heap buffer (pre-`PacketReceiver` code). Resolved by removing `DisableExplicitGC` (Not A Problem). QA stress cluster. |
| HDFS-5262 "HDFS Datanode goes out of memory and HBase Regionserver hangs when dfs.client.socket-timeout=0", https://issues.apache.org/jira/browse/HDFS-5262 (`C5/incidents/HDFS-5262.json`) | 2013-09-25 | user's HBase-on-HDFS cluster (RegionServer co-located with DataNode, CentOS 6.2) | 2.0.5-alpha | simple (inferred: RegionServer log "executing as NULL principal") | accidental (client misconfiguration `dfs.client.socket-timeout=0`) | DN "heap size just blows up in a very short span of time". `jmap`: 46,054,779 → 50,504,594 `org.apache.hadoop.hdfs.server.datanode.BlockReceiver$Packet` (1.8 → 2.0 GB) plus `LinkedList$Entry`; full GCs of 10–15 s, increasing. | Same write-receive loop (`BlockReceiver.receivePacket` enqueues these `Packet` objects into the `PacketResponder` ack queue), but a **different holder**: unbounded ack-queue growth, not the declared-size `PacketReceiver` buffer. Issue still Open. |
| Cloudera Community "Datanode Failures: DataXceiver error processing WRITE_BLOCK/READ_BLOCK operation", https://community.cloudera.com/t5/Support-Questions/Datanode-Failures-DataXceiver-error-processing-WRITE-BLOCK/td-p/173843 (Wayback 2026-03-07, `C5/incidents/cloudera-173843-wayback.html`) | 2017-03-24 | production HDP cluster, 11 nodes | HDP 2.4.3 | unknown | unknown (busy cluster) | Frequent `DataXceiver error processing WRITE_BLOCK operation` with `dfs.datanode.max.transfer.threads` = 16384. Attached log: `JvmPauseMonitor … GC pool 'ConcurrentMarkSweep' … time=44419ms`. "4 out of 8 data nodes have been restarted in the last 6 hours", "the datanodes crashed". Hortonworks: "Try increasing the DataNode heap size … until the GC pauses go away." | Heap pressure and full-GC thrash with write-pipeline errors and a transfer-thread limit 4× the default. No OOM stack or histogram, so the holder is not shown. |
| Cloudera Community "Multiple HPROF files are getting generated with hdfs user", https://community.cloudera.com/t5/Support-Questions/Multiple-HPROF-files-are-getting-generated-with-hdfs-user/m-p/54394 (Wayback 2025-01-16, `C5/incidents/cloudera-54394-wayback.html`) | 2017-05-03 | user's 3-node Cloudera Manager cluster on Azure (wget crawling + SparkR) | CDH (version not stated in the text read) | unknown | unknown | The DataNode wrote repeated OOM heap dumps (`.hprof`, owner hdfs) that filled `/`. Its log on all 3 nodes: `DataXceiver error processing WRITE_BLOCK` with `65000 millis timeout … to mirror` and `Premature EOF from inputStream at … PacketReceiver.doReadFully(PacketReceiver.java:213) … BlockReceiver.receivePacket(BlockReceiver.java:500)`. DN heap 1 GB; raising it to 3 GB stopped the dumps. | The OOM stack is not quoted. The PacketReceiver frames belong to I/O errors, not the OOM. The poster also had a "block count more than threshold" warning, so replica-map growth is an equally good explanation. |

Kerberos: none of the five states that security was on. HDFS-5262 is simple by inference. The rest are unknown, and
HDFS-47 predates Hadoop security.

## 4. T2 class-level items (≤ 6; not counted for C5)

| Source | System | Mechanism | Why the same class |
|---|---|---|---|
| CVE-2022-34917 "Unauthenticated clients may cause OutOfMemoryError on Apache Kafka Brokers", https://kafka.apache.org/cve-list (`C5/incidents/CVE-2022-34917.json`) | Kafka broker 2.8.0–3.2.2 | Malicious unauthenticated clients make the broker allocate large buffers. With SASL on, no valid credentials are needed. Only TLS client auth stops it. | A per-connection buffer sized from what the client claims, allocated before authentication. Like C5 under `simple` auth (no SASL, no block token), any client that can connect can trigger it. |
| CVE-2020-13949, Apache Thrift 0.9.3–0.13.0 (`C5/incidents/CVE-2020-13949.json`; references cite HBase Thrift issues) | Thrift Java servers (embedded in HBase/Hive Thrift servers) | "malicious RPC clients could send short messages which would result in a large memory allocation" | Short input, large allocation sized from a declared length: the same pre-data allocation pattern as C5's 6-byte prefix → 16 MiB. |
| CVE-2021-37137, Netty Snappy frame decoder (`C5/incidents/CVE-2021-37137.json`) | Netty (used by many Java servers) | "doesn't restrict the chunk length … may buffer reserved skippable chunks until the whole chunk was received" | A buffer keyed to a declared chunk length and **held until the whole chunk arrives**: C5's "buffer pinned while the packet trickles in". |
| HDFS-6967 "DNs may OOM under high webhdfs load", https://issues.apache.org/jira/browse/HDFS-6967 (`C5/incidents/HDFS-6967.json`) | Hadoop DataNode, WebHDFS (Jetty) path; real deployment (jobs with 2–5k mappers) | Unbounded accepted connections, each "heavy with buffers". "We saw up to 20k jetty requests queued up while the DN was in the throes of GC". The DN gets declared dead. | Same daemon, different code path: per-connection buffers × unbounded connections → DN OOM / full GC in production. Won't Fix (superseded by the Netty rewrite). |
| KAFKA-4090 "JVM runs into OOM if (Java) client uses a SSL port without setting the security protocol", https://issues.apache.org/jira/browse/KAFKA-4090 (`C5/incidents/KAFKA-4090.json`) | Kafka Java client; real user reports (0.9.0.1, 0.10.0.1, 2.1.0) | A misconfigured client reads TLS bytes as a 4-byte size prefix and allocates that much heap → OOM | An **accidental**, real-world trigger of declared-length allocation: shows the class is reached by misconfiguration, not only by attackers. (Client side.) |

## 5. Excluded but notable

- **Cloudera Community 24133** "Datanode shut down when running Hive" (CDH 5.3, 3 nodes, 2015-01-28;
  `C5/incidents/cloudera-24133-wayback.html`). Search engines' summaries call this a heap OOM at `PacketReceiver.doReadFully`.
  It is not one. The OOM is in `DirectoryScanner.getDiskReport` (DN heap 186–348 MB with ~340k blocks). The `PacketReceiver`
  frames are a separate `Premature EOF from inputStream` on WRITE_BLOCK. Different holder (block count).
- **HDFS-162** / core-dev thread (2008, 0.16–0.18, 24-node log-processing grid and EC2): thousands of open DN sockets, 4,538
  threads, native `OutOfMemoryError: requested 16 bytes for CHeapObj-new. Out of swap space?`, Java frames in
  `DataNode$BlockReceiver.receiveBlock` ← `DataXceiver.writeBlock`. Closest "many write pipelines" story, but native/thread
  memory, not heap; Cannot Reproduce.
- **HDFS-5500** (Yahoo-scale production, 2013): DN OOM. `DataXceiverServer` caught it repeatedly (the HDFS-2452
  catch-and-sleep), then its thread died and clients hung on connect. No holder is named, and nothing ties it to the write path.
- **Native-thread OOMs on the write path** (excluded: thread limits, not heap): HDFS-7283, HDFS-13393 (`DataXceiver error processing WRITE_BLOCK … unable to create new native thread`,
  2017 sample from Cloudera), HDFS-2452 (0.22 high-load test), user@hadoop 2015 rolling-upgrade thread (xceivers 8192,
  thousands of CLOSE_WAIT), user@hbase 2008 "More Hbase exceptions", HBASE-24 (many open readers).
- **HDFS-11608** (2017, developer reproduction on an Ambari dev VM): the *client* OOMed building a ~2 GB packet. The
  DataNode's per-packet check rejected the packet (`Incorrect value for packet payload size: 2147483128` at
  `PacketReceiver.doRead`). This shows the per-packet cap working, and it is a developer reproduction.
- Client-side or other-daemon OOMs (Cloudera 52471 reducer `DataStreamer`, IBM 966849 Spark driver, Aliyun 560352 block
  count, Tencent 1404118 thread limit, SO 49345768 unit-test minicluster): not the DataNode write path.
- **A developer statement against the trigger being common:** in HDFS-6967 (2014), Daryn Sharp writes: "Unlike data streamer connections, thousands
  of webhdfs connections will quickly OOM a DN." So on a large production fleet, data-transfer connections were not seen
  as a heap risk.

## 6. Conclusion

**not corroborated at T1; T1?: 5; T2: 5** (no T1 item; 0 with Kerberos on).

For W2: no public report from a real deployment shows the C5 holder (a writer-declared `PacketReceiver` heap buffer)
filling a DataNode heap, accidentally or maliciously, and no report comes from a Kerberos cluster. The nearest real
evidence is older or adjacent. HDFS-47 (2008) is the same multiplicity on predecessor fixed-size buffers. HDFS-5262 is a
real write-path heap blow-up with a different holder, caused by a client misconfiguration. The rest are DataNode heap or
GC distress next to WRITE_BLOCK errors, with no holder shown. So the case's real-world exposure rests on the experiments
and the code argument. The class it belongs to (allocation sized from a declared length before the data arrives) is
well attested elsewhere: Kafka CVE-2022-34917, Thrift CVE-2020-13949, Netty CVE-2021-37137, and accidental KAFKA-4090.
