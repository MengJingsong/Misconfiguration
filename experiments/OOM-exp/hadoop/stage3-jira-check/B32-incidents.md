# B32 — corroboration from real deployments (A7, W2)

**Case:** [`DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver`](../cases/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver.md)
(`hadoop:B32`; stage 3-a [`B32.md`](B32.md), stage 3-b [`../stage3b-client-trigger/B32.md`](../stage3b-client-trigger/B32.md)).

**Mechanism (one line):** on the DataNode transfer port (9866, formerly 50010) every op is
`OpXxxProto.parseFrom(PBHelperClient.vintPrefixed(in))`. The varint length has no cap (shaded protobuf 3 limit 2³¹ − 1;
protobuf-java 2.5.0 before Hadoop 3.3.0 had 64 MiB), and the xceiver keeps every byte of an unfinished header. This
happens before any SASL step or block token, and under SASL data-transfer protection the step-1 SASL message is read the
same way.

**Snapshot:** 2026-12-09. Read only: nothing was posted, commented, voted on or logged into. Queries carry technical
terms only, with a generic User-Agent. Raw responses are in [`B32/incidents/`](B32/incidents/) (`queries.log` lists every
request; `j*.json` JIRA searches, `<KEY>.json` issues, `s*.json` Stack Exchange, `m*.json`/`ml-*.json` lists.apache.org,
`g*.json`/`gh-*.json` GitHub, `CVE-*.json`/`nvd-*.json` advisories). WebSearch results were not snapshotted: their
queries are logged and the pages are cited by URL. Criteria: [README "Corroboration from real deployments (A7, W2)"](README.md#corroboration-from-real-deployments-a7-w2-started-2026-12-09).

**Code fact used below** (3.4.2 tree, `/mydata/jingsong-s4/hadoop-base`): before `vintPrefixed` is reached,
`Receiver.readOp` requires the first two bytes to be the short 28 and then a valid op byte ("Version Mismatch (Expected:
28, Received: N )"). With SASL protection on, `SaslDataTransferServer.doSaslHandshake` first requires the int magic
`0xDEADBEEF` (`SaslDataTransferServer.java:372-374`). Then it reads step 1 with `vintPrefixed` (`:379`). Common foreign
traffic therefore stops at these checks:

| Traffic | First bytes | Value at the check |
|---|---|---|
| HTTP | `GE` | 18245 |
| TLS | `16 03` | 5635 |
| Hadoop IPC | `hr` (from `hrpc`) | 26738 |
| SASL client to a plain DataNode | `DE AD` | −8531 |

## 1. Query log

About 96 requests: 26 JIRA searches, 16 JIRA issue reads, 13 Stack Exchange, 11 lists.apache.org searches plus 2 email
reads, 7 GitHub searches plus 3 issue reads, 3 CVE records, 2 NVD searches, 12 web searches and 1 web fetch. JIRA:
`/rest/api/2/search`, all projects unless a project is named, ≥ 2.5 s apart.

| # | Source | Query | Hits | Notes |
|---|---|---|---|---|
| j1 | JIRA | `text ~ "Version Mismatch" AND text ~ DataXceiver AND (OutOfMemoryError OR heap)` | 0 | — |
| j2 | JIRA | `text ~ "Version Mismatch" AND text ~ DataXceiver` | 9 | HDFS-16632, HDFS-65 read (excluded, §6) |
| j3 | JIRA | `text ~ "\"processing unknown operation\""` | 9 | HDFS-8738, AMBARI-12420 read (monitoring probes, §6) |
| j4 | JIRA | `text ~ vintPrefixed AND (OutOfMemoryError OR "Java heap space")` | 4 | HDFS-11608 (packet-size overflow, client), HBASE-9393 (EOF); Hudi/SystemDS client OOM elsewhere: none on point |
| j5 | JIRA | `text ~ CodedInputStream AND text ~ "\"Java heap space\""` | 3 | FLINK/MAPREDUCE/FLUME: none |
| j6 | JIRA | `text ~ "Receiver.readOp" AND (OOM / heap / GC overhead)` | 0 | — |
| j7 | JIRA | `text ~ InvalidProtocolBufferException AND text ~ DataXceiver` | 0 | — |
| j8 | JIRA | `"Protocol message was too large" AND (DataXceiver OR datanode)` | 4 | HDFS-10312 family (block reports, NameNode): known, not this path |
| j9 | JIRA | `InvalidProtocolBufferException AND ("WRITE_BLOCK operation" OR "READ_BLOCK operation" OR "unknown operation" OR Receiver)` | 74 | first 50 scanned: other systems; FLINK-24923 found (§6) |
| j10 | JIRA | `"DataXceiver error processing" AND (OOM / "Java heap space" / "GC overhead limit")` | 4 | HDFS-3600, HDFS-13393, HDFS-11608, HDFS-16664: other holders |
| j11 | JIRA | `text ~ "\"Expected: 28\""` | 12 | HDFS-16632, HDFS-10247 (libhdfs++), HADOOP-17975; rest noise |
| j12 | JIRA | `1195725856 OR 1195725860 OR 1347375956` ("GET "/"POST" read as a length) | 8 | KAFKA-14199, AMQ-9546, FLINK-24923 read (§5/§6) |
| j13 | JIRA | `readSaslMessage AND (OutOfMemoryError OR heap)` | 0 | — |
| j14 | JIRA | `"instead of deadbeef"` | 1 | HDFS-17625 (libhdfspp SASL handshake): none |
| j15 | JIRA | `project in (HDFS,HADOOP) AND (nessus/qualys/nmap/"port scan"/"security scan"/"vulnerability scan")` | 15 | dependency-CVE scans, HADOOP-7729 (HTTP GET on IPC port): none on 9866 |
| j16 | JIRA | `(opReadBlock/opWriteBlock/opTransferBlock/opBlockChecksum/opRequestShortCircuitFds) AND (OOM / "Java heap space")` | 5 | HDFS-2452 (native thread), HDFS-3600 (direct memory): excluded |
| j17 | JIRA | `(nessus/qualys/nmap/"security scan"/"port scan"/…) AND (OOM / "Java heap space" / summary OOM)` | 14 | THRIFT-601, IGNITE-20756, AMQ-6596 (§5) |
| j18 | JIRA | `"Received: 26738" OR "Received: 18245" OR "Received: 5635" OR "Received: 21331" OR "Received: -8531"` | 1 | HADOOP-17975 |
| j19 | JIRA | `project in (HDFS,HADOOP,AMBARI,HBASE,IMPALA,HIVE,SPARK) AND "Version Mismatch" AND readOp` | 2 | HDFS-16632, HADOOP-17975 |
| j20 | JIRA | `(OpWriteBlockProto/OpReadBlockProto/ClientOperationHeaderProto/DataTransferEncryptorMessageProto) AND (OOM / heap / "too large")` | 1 | HBASE-14790: none |
| j21 | JIRA | `project in (HDFS,HADOOP,HBASE,IMPALA,AMBARI,HIVE,SPARK,FLINK,KYLIN,ACCUMULO,SOLR) AND PBHelperClient AND OutOfMemoryError` | 1 | HBASE-9393: none |
| j22 | JIRA | `(receiveSaslMessage OR readStringBody OR TSaslTransport) AND (OOM / "Java heap space")` | 24 | HIVE-6468 (§5), THRIFT-1643/2660/602/1205 (Thrift class) |
| j23 | JIRA | `"Exiting Datanode" AND (OOM / "Java heap space")` | 0 | — |
| j24 | JIRA | `project in (HDFS,HADOOP) AND DataXceiver AND "GC overhead limit exceeded"` | 0 | — |
| j25 | JIRA | `project in (HDFS,HADOOP,AMBARI,BIGTOP) AND summary ~ datanode AND "Java heap space"` | 1 | HDFS-47 (2008) |
| j26 | JIRA | `project = HDFS AND OutOfMemoryError AND DataXceiver` | 10 | HDFS-47, -162, -2452, -2573, -3600, -4814, -7060, -11608, -13393, -16664: none on this path |
| — | JIRA issues read | HDFS-16632, HDFS-65, HDFS-8738, AMBARI-12420, HDFS-11608, HBASE-9393, FLINK-24923, HDFS-3600, AMQ-9546, HDFS-10247, HADOOP-17975, HDFS-2452, THRIFT-601, IGNITE-20756, HIVE-6468, HIVE-9893 | — | in `B32/incidents/<KEY>.json` |
| s1–s3 | Stack Overflow (`/search/excerpts`) | `"Version Mismatch" DataXceiver`; `"Received: 18245"`; `vintPrefixed OutOfMemoryError` | 0 / 0 / noise | the excerpts endpoint ignored the terms; redone with `/search/advanced` |
| s4 | Stack Overflow | `Version Mismatch DataXceiver` | 2 | Q 22913958, 36430535: "Received: 26738" (wrong-port client, §6) |
| s5 | Stack Overflow | `DataXceiver error processing unknown operation` | 4 | same two, plus 30215825, 60752543: none |
| s6 | Stack Overflow | `vintPrefixed` | 0 | — |
| s7, s9–s11 | Stack Overflow | `datanode DataXceiver Java heap space`; `datanode OutOfMemoryError Java heap space`; `datanode OutOfMemoryError`; `datanode heap DataXceiver` | 0 / 1 / 2 / 0 | Q 57403044 (DirectoryScanner ScanInfo heap: other holder) |
| s8 | Server Fault | `datanode OutOfMemoryError` | 0 | — |
| s12 | Stack Overflow | `datanode port 50010 telnet error` | 2 | none |
| m1 | lists.apache.org `*@hadoop.apache.org` | `vintPrefixed OutOfMemoryError` | 4 | svn commit mails only |
| m2–m4 | lists.apache.org | `"Version Mismatch" DataXceiver`; `"unknown operation" OutOfMemoryError`; `DataXceiver "Java heap space"` | 0 / 0 / 0 | quoted phrases return nothing on this API |
| m5 | lists.apache.org user@ | `Version Mismatch Expected 28` | 1 | 2013 NameNode thread: none |
| m6 | lists.apache.org | `DataXceiver OutOfMemoryError heap` | 41 | "rolling upgrade (2.4.1 to 2.6.0) problem" 2015 read: `unable to create new native thread` (excluded) |
| m7 | lists.apache.org | `datanode scanner nessus` | 0 | — |
| m8 | lists.apache.org | `Version Mismatch 26738` | 12 | hdfs-dev 2015-04-01 "Adding a new name node to federated cluster" read (§6) |
| m9 | lists.apache.org | `DataXceiver unknown operation Version Mismatch` | 100 | commit mails and HADOOP-17975 mails |
| m10, m11 | lists.apache.org | `datanode port scan`; `datanode security scanner crash` | 515 / 26 | first page scanned: build mails, wiki: none |
| g1 | GitHub issues | `vintPrefixed OutOfMemoryError` | 4 | apache/hudi #9973, #12116 read: client `PipelineAck` EOF, OOM elsewhere (excluded) |
| g2, g7 | GitHub issues | `"Version Mismatch (Expected: 28"`; `"Version Mismatch" "Expected: 28"` | noise | phrase not honoured by the API |
| g3, g5 | GitHub issues | `DataXceiver "Java heap space"`; `"DataXceiver error processing" "Java heap space"` | 0 / 0 | — |
| g4 | GitHub issues | `DataXceiverServer OutOfMemoryError` | 1 | apache/ozone PR (different system): none |
| g6 | GitHub issues | `"DataXceiver error processing unknown operation"` | 2 | wgzhao/hdfs #258 read (Kerberized DataNode, §6); kafka-docker-playground #2143: none |
| — | cveawg.mitre.org | CVE-2022-34917, CVE-2020-13949, CVE-2022-3171 | — | §5 |
| n1, n2 | NVD keyword | `hadoop datanode`; `hadoop denial of service` | 3 / 3 | CVE-2012-3376, -2017-3162, -2016-5001, -2014-0229, -2021-37404: no DataNode transfer-port DoS CVE exists |
| w1 | WebSearch | `"DataXceiver" "OutOfMemoryError: Java heap space" "CodedInputStream"` | ~19 | no page with all three terms |
| w2 | WebSearch | `datanode "Version Mismatch (Expected: 28" security scan Nessus OR Qualys OR nmap` | ~16 | none |
| w3, w4 | WebSearch | `HDFS datanode crash OutOfMemoryError after vulnerability scan port 50010 OR 9866`; `"DataXceiverServer" "OutOfMemoryError" "Java heap space" datanode` | ~16 / ~13 | Cloudera "Datanode shut down when running Hive" (writeBlock / BlockReceiver heap OOM, §6), HDFS-7283, HDFS-2573 |
| w5 | WebFetch / curl | the Cloudera thread above | 403 | Cloudera community refuses automated reads; content known only from the search snippet |
| w6–w9 | WebSearch | `"instead of deadbeef from client" datanode`; `"DataXceiver error processing unknown operation" "Version Mismatch" scanner …`; `"DataXceiver error processing" "InvalidProtocolBufferException"`; `HDFS datanode "OutOfMemoryError" "Receiver.readOp" OR "Receiver.processOp"` | ~15 each | none on point (Huawei MRS block-report size limit = HDFS-10312 class) |
| w10 | WebSearch | `漏洞扫描 DataNode 内存溢出 OutOfMemoryError 9866 OR 50010` | 9 | none |
| w11, w12 | WebSearch | `"Version Mismatch (Expected: 28, Received" datanode`; `"Received: 18245" OR "Received: 5635" OR "Received: 26738" …` | ~20 / ~17 | mail-archive copies of the 2015 federation thread and HADOOP-17975 |
| w13 | WebSearch | `HDFS DataNode killed by port scanner or security scan "DataXceiver" heap blog postmortem` | ~17 | HDFS-9572 (monitoring probes on the transfer port): none |

## 2. T1 items

None. No source shows a real deployment where the DataNode op-header parse ran out of memory or blew up the heap. The
searches looked for `vintPrefixed`, `CodedInputStream`, `Receiver.readOp`/`opXxx`, `DataXceiverServer`, "Exiting
Datanode", and the data-transfer SASL step 1 (`readSaslMessage`), each combined with an OOM term.

## 3. T1? items

None. No report shows a DataNode heap OOM whose path is left unstated and could plausibly be this one. Every DataNode
heap OOM report found names another holder:

- per-connection `BufferedInputStream` buffers, 2008, before protobuf (HDFS-47);
- `BlockReceiver`/`writeBlock` (the Cloudera thread);
- DirectoryScanner (Stack Overflow 57403044);
- block-report size (Huawei MRS page, HDFS-10312 family).

Other DataNode reports are a different OOM: native threads (HDFS-2452, HDFS-7283, the 2015 rolling-upgrade thread) or
direct memory (HDFS-3600).

## 4. T2 class-level items

| # | Source | System | Mechanism | Why the same class |
|---|---|---|---|---|
| 1 | [HIVE-6468](https://issues.apache.org/jira/browse/HIVE-6468) (2014; CentOS 6.3, Hive 0.12, Hadoop 2.2; fixed) | HiveServer2 and Metastore, Thrift SASL transport | `curl localhost:10000` → `OutOfMemoryError: Java heap space at TSaslTransport.receiveSaslMessage(TSaslTransport.java:181) ← TSaslServerTransport.handleSaslStartMessage`: the 4-byte SASL frame length is taken from the HTTP bytes and allocated before authentication | A real (user's own) cluster in the Hadoop stack. An accidental foreign request hits a length-prefixed **SASL step-1 message parsed before authentication**, the exact shape of B32's Kerberos/SASL arm (`DataTransferSaslUtil.readSaslMessage` via `vintPrefixed`). |
| 2 | [CVE-2022-34917](https://cveawg.mitre.org/api/cve/CVE-2022-34917) (2022-09-20) | Apache Kafka brokers 2.8.0–3.2.1 | "allows malicious unauthenticated clients to allocate large amounts of memory on brokers … OutOfMemoryException"; "Kafka cluster with SASL authentication: any clients able to establish a network connection … without the need for valid SASL credentials, can trigger the issue" | A vendor advisory for a declared size allocated before authentication, explicitly **not prevented by SASL**, as B32 is not prevented by Kerberos/SASL data-transfer protection. |
| 3 | [AMQ-9546](https://issues.apache.org/jira/browse/AMQ-9546) (2024; ActiveMQ 5.18.3 in Tomcat; Not A Problem) | ActiveMQ OpenWire transport | Production report: the site's **security scanner** made the broker try "Cannot reserve 1195725860 bytes of direct buffer memory" (`GET ` read as a frame length); direct-memory metrics spiked at every scan; the advice was to set `maxFrameSize` | A real, accidental (scanner) trigger of an unbounded declared length on an unauthenticated binary port. Fixed by a configurable cap, like B32's I1 (64 KiB `vintPrefixed` cap). |
| 4 | [CVE-2020-13949](https://cveawg.mitre.org/api/cve/CVE-2020-13949) (Thrift 0.9.3–0.13.0) and [THRIFT-601](https://issues.apache.org/jira/browse/THRIFT-601) (2009, Cassandra on port 9160) | Apache Thrift Java servers (used by Hive, HBase Thrift, older Cassandra) | "malicious RPC clients could send short messages which would result in a large memory allocation". THRIFT-601: `dd if=/dev/urandom count=1 \| nc $host 9160` → `OutOfMemoryError: Java heap space at TBinaryProtocol.readStringBody ← readMessageBegin`. A commenter notes the same "through human error (… connecting to the wrong port …)" and that "it makes port monitoring difficult" | A string length taken from the wire and honoured before any validation. This is B32's `clientName` field read under a declared length, in another RPC library. THRIFT-601 is a developer reproduction on a Cassandra node, so it is listed as class only. |
| 5 | [CVE-2022-3171](https://cveawg.mitre.org/api/cve/CVE-2022-3171) (protobuf-java < 3.21.7/3.20.3/3.19.6/3.16.3) | protobuf-java parser | "Inputs containing multiple instances of non-repeated embedded messages with repeated or unknown fields … resulting in potentially long garbage collection pauses" | The same library and parse entry point (`parseFrom` on untrusted bytes), and the unknown-field angle of B32's UF arm. Parse-time GC pressure, not retained bytes. Hadoop picked it up through HADOOP-18197 (stage 3-a). |

## 5. Excluded but notable

These are real deployments where foreign or mismatched traffic reached the DataNode transfer port. Each stops at the
version or magic check, before `vintPrefixed`, so none counts.

- **Monitoring probes on the transfer port.** These are real clusters: Ambari 2.1 on SLES 11 (Teradata labs host) and
  an IBM BigInsights host. Each probe logged `DataXceiver error processing unknown operation … java.io.EOFException at
  DataInputStream.readShort ← Receiver.readOp`. Sources: [AMBARI-12420](https://issues.apache.org/jira/browse/AMBARI-12420),
  [HDFS-8738](https://issues.apache.org/jira/browse/HDFS-8738) (2015, Hadoop 2.7.1). The log noise was fixed in HDFS-9572.
- **Wrong-port clients and admin commands (Hadoop IPC sent to 50010).** All three logged `Version Mismatch (Expected:
  28, Received: 26738 )` at `Receiver.readOp`:
  - an admin running `dfsadmin -refreshNamenodes` against the transfer port, Hadoop 2.6 federation (hdfs-dev,
    2015-04-01, `ml-0db4r4…json`);
  - Stack Overflow [22913958](https://stackoverflow.com/q/22913958) (2014);
  - Stack Overflow [36430535](https://stackoverflow.com/q/36430535) (2016, Pentaho).
- **Client stream desync.** libhdfspp reading 1 MiB caused `Version Mismatch (Expected: 28, Received: 520 )` in
  `READ_BLOCK` (Hadoop 3.2.0–3.3.2, openEuler). Source: [HDFS-16632](https://issues.apache.org/jira/browse/HDFS-16632),
  2022. This is a real, accidental garbage op stream from a legitimate client. The version check caught it; if it had
  passed, the next bytes would have been parsed as a header length.
- **Security-config mismatch.**
  - [HADOOP-17975](https://issues.apache.org/jira/browse/HADOOP-17975) (2021): a SASL-speaking client sent to a
    non-SASL DataNode gave `Received: -8531` (0xDEAD).
  - [wgzhao/hdfs#258](https://github.com/wgzhao/hdfs/issues/258) (2020): a third-party Go client against a **Kerberized
    DataNode**. Hadoop 2.8.5, `dfs.data.transfer.protection=integrity`. The DataNode logged `EOFException at readInt ←
    SaslDataTransferServer.doSaslHandshake`. Unauthenticated, non-conforming peers do reach the pre-auth SASL read on
    secured DataNodes, but here they stopped at the magic number.
- **Scanner against another product's length-prefixed port.** Nessus traffic was read as
  `TooLongFrameException: Adjusted frame length exceeds 10485760: 1195725860` (`GET ` again); the 10 MiB cap held and
  TLS ended the restarts. Source: [FLINK-24923](https://issues.apache.org/jira/browse/FLINK-24923) (2021, Flink 1.13.2,
  production). It shows how scanner bytes become declared lengths, but no memory was exhausted, so it is not T2.
- **Other DataNode OOMs with other holders.** HDFS-47 (2008, per-connection buffers); the Cloudera thread "Datanode shut
  down when running Hive" (CDH 5.3, `BlockReceiver.receiveBlock ← DataXceiver.writeBlock`, the C5 area, after the header;
  page 403 to automated reads); HDFS-2452, HDFS-7283 and the 2015 rolling-upgrade thread (native threads); HDFS-3600
  (direct memory); Stack Overflow 57403044 (DirectoryScanner).
- **Client-side `vintPrefixed` near an OOM.** [apache/hudi#9973](https://github.com/apache/hudi/issues/9973) and
  [#12116](https://github.com/apache/hudi/issues/12116) show `EOFException at PBHelperClient.vintPrefixed ←
  PipelineAck.readFields` next to an executor OOM. The OOM comes from elsewhere.
- **Advisory databases.** NVD has no CVE for a DataNode transfer-port DoS. CVE-2012-3376 (a block-token bypass under
  Kerberos) is the only DataNode-port CVE.

## 6. Conclusion

**Not corroborated at T1; T1?: 0; T2: 5.**

For W2: foreign traffic accidentally reaches port 9866 in real deployments, on secured clusters too (wgzhao/hdfs#258,
SASL integrity). The sources are monitoring probes, IPC clients pointed at the wrong port, desynced libhdfspp streams,
SASL/non-SASL mismatches and third-party clients. But every report stops at the 2-byte version check (`Received: 26738 /
520 / -8531`) or the SASL magic `0xDEADBEEF`, which run before `vintPrefixed`. Common scanner and HTTP/TLS bytes cannot
pass them, so B32's trigger has not been seen in the wild and needs a hand-crafted `00 1C <op>` (or `DEADBEEF`) preamble.
No report under Kerberos shows the op-header or SASL step-1 parse exhausting memory. The nearest evidence that the class
occurs before authentication is in other systems: HIVE-6468 (a curl request OOMing HiveServer2's SASL step-1 read) and
Kafka CVE-2022-34917 (SASL does not help).
