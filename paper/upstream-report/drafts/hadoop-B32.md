# Hadoop B32 — DataNode keeps never-finished op headers whole (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** signed with the pseudonym `JasonM` (all security@ emails). Open questions below
  settled as suggested: HDFS-10312 kept in the neutral factual framing; both nodes described generically; arm F sentence
  kept ("seen once"); unknown-field caveat kept; no disclosure date; length kept. Kerberos shipped-heap arm run 2026-12-12 on pc72
  (`experiments/OOM-exp/hadoop/kerberos/B32-shipped/`): 3 PASS / 2 INVALID (rerun rule used, amendment A1), plain-header
  control refused 32/32; the body now states it. On the day of sending: re-check trunk / branch-3.4 / branch-3.5 and the `setSizeLimit` grep.

- **Channel and address:** private security report, email to `security@hadoop.apache.org` (`security-policies.md` §1;
  README §2 row 6, channel decision 2026-12-10). Not to JIRA. Keep the reproduction private until a fix release.
- **Built from:**
  - `paper/upstream-report/drafts/BRIEF.md`, `paper/upstream-report/README.md` §2–§3, `paper/upstream-report/security-policies.md`
  - `experiments/OOM-exp/hadoop/cases/_INDEX.md` row B32
  - `experiments/OOM-exp/hadoop/cases/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver.md`
    (Summary, §2.1, §2.5, §2.8, §3, §3.1, §3.2, §4)
  - `experiments/OOM-exp/hadoop/kerberos/B32/RESULTS.md` (Verdict, Environment, Per-run results, Owner calls)
  - `experiments/OOM-exp/hadoop/stage3-jira-check/B32.md`, `B32-incidents.md` (§6)
  - `experiments/OOM-exp/hadoop/stage3b-client-trigger/B32.md` (incl. "Confirm run 2026-12-08" and "Kerberos arm")
  - Source lines checked in `systems/hadoop/source` (3.4.2): `PBHelperClient.java:525-536`, `Receiver.java:151`,
    `DataTransferSaslUtil.java:209-212`, `SaslDataTransferServer.java:114-136, 372-379, 393-394`,
    `DataXceiver.java:236, 266-272, 587, 592`, `DataXceiverServer.java:244-249`, `NioInetPeer.java:52`,
    `BlockListAsLongs.java:153, 404`.
- **Claims to double-check before sending:**
  - Kerberos counts "6 runs, k = 15 in all 6, DataNode exited 6/6; strict 5/6, lenient 5/5 (one run set aside)":
    `kerberos/B32/RESULTS.md` Verdict + Owner call 1 (owner ruling 2026-12-09). The report gives both counts and the reason.
  - "Plain op header refused within 0.066 s under SASL protection (32/32)": RESULTS.md, KPLAIN-1 row.
  - Kerberos configuration (`dfs.data.transfer.protection=authentication`, block tokens on, non-privileged ports, HTTPS,
    `dfs.encrypt.data.transfer=false`): RESULTS.md "Environment".
  - "Victim's own xceiver OOMed inside its legitimate SASL handshake" (KSASL1-2, -5, -6): RESULTS.md per-run table;
    stage3b B32.md "Kerberos arm".
  - Shipped-heap numbers (30.0 GiB, k = 183–185 after ≈ 24.8 GB; 81–91 % of the fill in full GC; 12–21 probe timeouts)
    are from **`simple` auth** runs (case §3.1, §4); the LAN run (k = 173 after 23.18 GB, NameNode marked the DataNode dead
    briefly) and the unknown-field LAN run (1.36 GB, dead after 630 s) are from stage3b "Confirm run 2026-12-08", **one run
    each, `simple` auth**. The report says so. Kerberos at the shipped heap: `kerberos/B32-shipped/RESULTS.md` (3 readable
    runs of 5; the 2 INVALID runs reached the same state but their attacker OOM line had no stack).
  - Block-tokens-on (TOK) and encrypted-transfer (ENC) arms: one run each, `simple` auth, no KDC (stage3b B32-sec).
  - I1 fix result (3/3, 182/182 refused, largest legitimate header 181 B): case §3.1 I1 row, §4 V4. Tested on the plain
    op-header path under `simple` only; not on the SASL step-1 path (same function, by code). The report says "by code".
  - "Unchanged on trunk, branch-3.4, branch-3.5" is as of the 2026-12-08 snapshot (stage3-jira-check/B32.md "Upstream after 3.4.2").
  - "Since 3.3.0" (protobuf 3 upgrade, HADOOP-16557, 64 MiB → 2³¹ − 1 default): stage3-jira-check/B32.md and case §1.1 (e);
    versions before 3.4.2 were **not run**. The report says "tested 3.4.2" and gives 3.3.0+ as a code/history reading.
  - HDFS-10312: the only `setSizeLimit` calls in 3.4.2 are `BlockListAsLongs.java:153` and `:404` (re-checked by grep).
- **Open questions for the owner:**
  - **HDFS-10312 framing.** The 3-a label is `known-fixed (incomplete)` by your ruling; the agent's own label was `new`
    (HDFS-10312 is about block reports being *too large to decode* and the fix *raises* the limit there). The report
    presents it as "the only place Hadoop sets an explicit protobuf size limit; the DataNode transfer path got none", which
    is accurate either way. Say if you want it framed more strongly as "an incomplete fix".
  - **Stage-2 test node** had 32 cores (case §3 "Environment" and line 279); the 2 GiB Kerberos node had 40 cores, 251 GiB (the Kerberos shipped-heap runs used a 125.8 GiB node). The
    report describes both generically. The Kerberos realm `EXAMPLE.COM` (MiniKdc) is generic and kept.
  - **Arm F (secondary)** — a single *completed* 256 MiB `clientName` leaves ≈ 533 MiB pinned after the client leaves (1 run,
    holder not dump-confirmed). I mention it in one sentence because the suggested cap also covers it; drop it if you want
    the report narrower.
  - **Unknown-field residue:** the case's own arithmetic says a 64 KiB cap alone may not bound the unknown-field variant at
    4,096 connections (≈ 4.4 GiB at ≈ 17×; I1-UF not run). The report offers this as a caveat to the suggested fix.
  - **Identity in attachments:** the harness comments contain internal labels ("U32 attacker (design §2.5)", "3-b B32-sec
    arm ENC", "B32 Kerberos arm (A7)", `U32_MAX_VINT_PREFIXED_LEN`, "OOM-exp case U32"). Strip these before attaching.
    `run.sh`/`batch.sh` contain node paths and user names: do **not** attach them; the prose steps replace them.
  - Disclosure timing/embargo vs. the paper (README §4) is not addressed in the body; add a sentence if you agree dates with them.
- **Attachments to prepare (private report only), after scrubbing comments:** prepared 2026-12-10 in [`attachments/hadoop-B32/`](attachments/hadoop-B32/): scrubbed `HeaderStall.java` (modes `stall`, `uf`, `enc` only), optional `suggested-mitigation-PBHelperClient.java.diff` (was `i1/pbhelperclient-i1.diff`, `U32_*` renamed, instrument line dropped), and `README.txt`; `SCRUB-NOTES.md` there is **not** to be attached. `DnProbe.java` not prepared; dropped from the report body (2026-12-10). The "complete op headers" control is described but not runnable from the scrubbed program.

---

**To:** security@hadoop.apache.org
**Subject:** HDFS DataNode: unauthenticated peer can exhaust DataNode heap through an unbounded op header / SASL step-1 message on the data-transfer port (3.4.2, also with Kerberos + SASL data-transfer protection)

Hello Hadoop security team,

We would like to report privately a resource-exhaustion issue in the HDFS DataNode. A TCP client that holds no
credential at all can make a DataNode run out of Java heap through the data-transfer port (`dfs.datanode.address`,
default 9866). This also holds on a Kerberos-secured DataNode with SASL data-transfer protection and block tokens, because
the message that exhausts memory is parsed before any authentication step.

**Summary**

Every DataTransferProtocol op, and the first SASL message of the data-transfer handshake, is read with
`parseFrom(PBHelperClient.vintPrefixed(in))`. `vintPrefixed` reads a varint length from the peer and only wraps the
stream in a `LimitInputStream` of that length; there is no upper bound. The shaded protobuf-java 3.25.5 that Hadoop ships
has a default size limit of 2³¹ − 1, and Hadoop does not set a smaller one on this path. When a peer declares a large
`bytes`/`string` field (≈ 2 GiB) and sends its bytes slowly, protobuf keeps every byte received so far in 4 KiB chunks on
the xceiver thread's stack until the field is complete. The field is never completed, so the DataNode keeps the bytes as
long as the connection stays open. One connection can hold up to ≈ 2 GiB; the only aggregate bound is
`dfs.datanode.max.transfer.threads` (4,096). DataNode heap use grows with the bytes the peer sends (measured ≈ 1.00 heap
byte per wire byte), until the DataNode throws `OutOfMemoryError`.

**Affected versions**

- Tested: Apache Hadoop 3.4.2 (release tarball build, OpenJDK 8), shaded protobuf `hadoop-shaded-protobuf_3_25` 1.4.0
  (protobuf-java 3.25.5).
- By code: `vintPrefixed` and the parse sites are unchanged on trunk, `branch-3.4` and `branch-3.5` (checked 2026-12-08).
  The unbounded default dates from the move to protobuf 3 in 3.3.0 (HADOOP-16557); with protobuf-java 2.5.0, each message
  was limited to 64 MiB by the library default (still not a bound on the sum over 4,096 connections). We did not test
  releases before 3.4.2.
- Every capacity setting was at its shipped default (`dfs.datanode.max.transfer.threads` 4096, `dfs.client.socket-timeout`
  60000, `dfs.datanode.socket.write.timeout` 480000, `dfs.data.transfer.max.packet.size` 16 MiB). Only the DataNode heap
  size was set for some runs (below).

**Who can trigger it, with security on**

Anyone who can open a TCP connection to a DataNode's data-transfer port. Every HDFS client host must be able to reach that
port, since block reads and writes go directly to DataNodes. No Kerberos principal, ticket, keytab, delegation token, block
token, user name, block-pool id or NameNode call is needed.

What we ran:

1. **Kerberos + SASL data-transfer protection (the no-root secure DataNode setup).** `hadoop.security.authentication=kerberos`,
   `hadoop.security.authorization=true`, `dfs.block.access.token.enable=true`, `dfs.data.transfer.protection=authentication`,
   `dfs.encrypt.data.transfer=false`, `dfs.http.policy=HTTPS_ONLY`, non-privileged DataNode ports; MiniKdc; one NameNode
   and one DataNode with a 2 GiB heap; a legitimate Kerberos user (`victim@EXAMPLE.COM`) writing and reading small files
   every 2 s. The client ran as a plain Java program with only its own two class files on the classpath, no Hadoop jars,
   no krb5 configuration and no ticket. It sent the SASL magic number and then a step-1 `DataTransferEncryptorMessageProto`
   declaring a ≈ 2 GiB `payload`, followed by 128 MiB of payload bytes per connection, then nothing more.
   - In all 6 runs the DataNode threw `OutOfMemoryError` when the 15th connection was filling (≈ 1.95 GB sent, 10–13 s
     after the start), and the DataNode process exited ("Exiting Datanode") 2–247 s later. The DataNode sent 0 bytes to any
     of these connections before the OOM, logged no block-token or SASL refusal for them, and never timed them out.
   - In 5 of the 6 runs the first OOM on an attacker connection was logged with the stack
     `CodedInputStream.readRawBytesSlowPathRemainingChunks` ← `DataTransferSaslUtil.readSaslMessage` ←
     `readSaslMessageWithHandshakeSecret` ← `SaslDataTransferServer.doSaslHandshake` (step 1) ← `getSaslStreams` ←
     `receive` ← `DataXceiver.run`. In the sixth run that OOM was printed without any stack frames (in the same
     millisecond the victim's xceiver and the DataNode's command processor also threw OOM, and HotSpot omits the backtrace
     once its preallocated OOM objects are used), so the code path cannot be read from that run's log, although its heap
     dump and thread dump match the other runs (15 chunk lists; 14 threads still in step 1). Counted strictly, that is 5 of
     6 runs with the stack confirmed; setting the unreadable run aside, 5 of 5.
   - Legitimate Kerberos users were affected: their writes failed with "could only be written to 0 of the 1 minReplication
     nodes", in three runs the xceivers serving the legitimate user threw OOM inside their own SASL handshake, and after
     the exit every request failed.
   - Control on the same Kerberos DataNode: the same attack with a plain op header instead of the SASL message was refused
     at once (32/32 connections closed within 0.066 s, "Received 1c51ff instead of deadbeef"; no OOM, 10.2 MB of live `byte[]`). So SASL
     protection is in force; the memory is consumed while reading the SASL step-1 message itself.
2. **Block tokens on, without SASL (the path a privileged-port secure DataNode takes).** `simple` auth with
   `dfs.block.access.token.enable=true`, 2 GiB heap, one run. A complete `READ_BLOCK` with no token was refused with
   `ERROR_ACCESS_TOKEN`, but an unfinished op header was held and the DataNode reached OOM at the 15th connection; the
   token check was never reached.
3. **Encrypted transfer** (`dfs.encrypt.data.transfer=true` plus block tokens, `simple` auth, one run): the same step-1
   stall reached OOM at the 15th connection inside `doSaslHandshake`, followed by OOMs in the accept loop, the DataNode's
   IPC handlers and its IPC client to the NameNode.

By code only: with Kerberos and a privileged transfer port, `receive` skips SASL
([SaslDataTransferServer.java#L127-L131](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/sasl/SaslDataTransferServer.java#L127-L131))
and the op header is parsed before the block-token check, as in run 2.

**Impact**

Availability of the DataNode and of other users' reads and writes on it. The peer needs bytes roughly equal to the
DataNode's heap, can hold them indefinitely, and can repeat this on every DataNode.

- 2 GiB DataNode heap, Kerberos + SASL protection: DataNode process exited in 6/6 runs (above).
- The shipped heap (no heap size set, JVM default 30.0 GiB on a 125.8 GiB host), Kerberos + SASL protection: OOM inside
  SASL handshake step 1 after 186–196 connections (≈ 25 GB sent over loopback) in 3 of 3 readable runs (two more runs
  reached the same state but could not be scored); the DataNode lost its block pool or logged "Exiting Datanode" in 4 of
  5 runs, and a legitimate client's reads all failed afterwards. The same plain op header was refused (32/32).
- 2 GiB heap, `simple` auth (default security): OOM at the 15th connection in 3/3 runs; the accept loop and then the
  block-pool service ran out of memory ("Exiting Datanode"; process exit in 1 of 3, otherwise a JVM without a block pool),
  other users' writes refused. One connection alone was enough to reach OOM (after 1.65 GB).
- The shipped heap (no heap size set, the JVM default of 30.0 GiB on a 125.8 GiB host; `simple` auth): OOM in 3/3 runs
  after 183–185 connections (≈ 24.8 GB sent over loopback). The DataNode stayed up but spent 81–91 % of the fill and
  28–61 % of the following 5 minutes in full GC, and a legitimate client's operations timed out 12–21 times per run. In
  one run from a second host over 1 Gb/s (OOM after 23.18 GB), the NameNode marked the DataNode dead for a short time.
- Unknown length-delimited fields cost ≈ 17.9 heap bytes per wire byte. With them, 125.8 MB of wire bytes filled a 2 GiB
  DataNode (3/3, `simple`), and in one run at the shipped 30 GiB heap from a second host, 1.36 GB in 2.7 minutes left the
  DataNode in continuous full GC; the NameNode declared it dead 630 s later, all writes by another user were refused, and
  it stayed in that state after the client disconnected, until it was stopped.

We did not run Kerberos from a remote host; by code the mechanism is the same.
Nothing persists on disk; a DataNode restart recovers it.

**Reproduction (a reproduction program is attached)**

Attached: `HeaderStall.java` (a stand-alone JDK client; modes `enc` for the SASL step-1 message, `stall` for a plain
`READ_BLOCK` op header, `uf` for the unknown-field variant). Any HDFS client that writes and reads a small file serves as the legitimate
workload.

1. Start a NameNode and one DataNode from the 3.4.2 distribution, all capacity settings at default. For the secure case,
   use the Kerberos + `dfs.data.transfer.protection=authentication` settings listed above; heap 2 GiB
   (`HADOOP_HEAPSIZE_MAX=2g`) gives a quick result.
2. Optionally run a legitimate client that writes and reads a small file every few seconds.
3. From any host that reaches port 9866, with no Hadoop configuration or credentials, run the client in `enc` mode
   (secure DataNode) or `stall` mode (`simple` auth): it opens connections every 0.25 s, sends the preamble declaring a
   ≈ 2 GiB field and then 128 MiB of field bytes per connection, and keeps the connections open (in `stall` mode it sends
   one byte per connection every 20 s, which keeps each 60 s per-read timeout from firing; in `enc` mode no keep-alive
   byte is needed, see below).
4. Expected at 2 GiB: `OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in the DataNode log at the
   ≈ 15th connection, in the stack above; then OOMs in other DataNode threads and, under Kerberos in our runs, DataNode
   exit.
5. Controls we ran: fewer connections (9 × 128 MiB, held 300 s), the same declared length with only 1 MiB sent (31
   connections), and complete op headers (31 connections) gave no OOM (3/3 each).

**Root cause** (permalinks at `rel/release-3.4.2`)

- `vintPrefixed` reads a varint length and returns `new LimitInputStream(input, size)` with only `assert size >= 0`:
  [PBHelperClient.java#L525-L536](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocolPB/PBHelperClient.java#L525-L536).
- Every op starts with `OpXxxProto.parseFrom(vintPrefixed(in))`, before the client name, block-pool lookup or block-token
  check, e.g. `READ_BLOCK`:
  [Receiver.java#L151](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/Receiver.java#L151);
  the token is checked later in `readBlock`:
  [DataXceiver.java#L592](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiver.java#L592).
- With SASL protection, `doSaslHandshake` checks the magic number and then reads step 1
  ([SaslDataTransferServer.java#L372-L379](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/sasl/SaslDataTransferServer.java#L372-L379))
  via `DataTransferEncryptorMessageProto.parseFrom(vintPrefixed(in))`
  ([DataTransferSaslUtil.java#L209-L212](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/sasl/DataTransferSaslUtil.java#L209-L212));
  the SASL mechanism first sees the payload only after the parse
  ([SaslDataTransferServer.java#L393-L394](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/sasl/SaslDataTransferServer.java#L393-L394)).
- No read timeout during the SASL handshake: the peer's input stream is created with timeout 0
  ([NioInetPeer.java#L52](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/net/NioInetPeer.java#L52)),
  and the xceiver sets `dfs.client.socket-timeout` only after `receive` returns
  ([DataXceiver.java#L236](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiver.java#L236),
  [#L266-L272](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiver.java#L266-L272)).
  In our Kerberos runs the connections were held 124–247 s with no byte sent after the fill and were never timed out. On
  the plain op path the 60 s timeout applies per read, so one byte every 20 s keeps a header open.
- In protobuf-java 3.25.5, a large field whose bytes are not yet available is read by
  `CodedInputStream.readRawBytesSlowPathRemainingChunks` into a list of 4,096-byte arrays until it is complete (the
  allocation at `CodedInputStream.java:2945` in the shaded jar), so memory follows the bytes received, not the declared
  length.
- The only aggregate limit is the xceiver count
  ([DataXceiverServer.java#L244-L249](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiverServer.java#L244-L249)).

**Suggested fix (tested)**

We tested a cap in `vintPrefixed`: throw an `IOException` when the declared length is above 64 KiB, deployed on the
DataNode only (attached diff). On the plain op-header path at 2 GiB (`simple` auth), 3/3 runs had no OOM: 182/182 attacker
connections were refused within 0.07 s, the DataNode heap after full GC stayed at 24.4 MiB, and the legitimate client
succeeded in 150/150 operations. The largest legitimate length seen in that traffic was 181 bytes. Because the SASL
step-1 message goes through the same function, the cap also covers the secure path by code (not run with the cap).

Points to consider for a product fix:

- 64 KiB is well above the op headers we observed; headers carrying several `DatanodeInfoProto`s and tokens (e.g.
  striped block groups) are larger, so a configurable limit may be preferable.
- By arithmetic only, a 64 KiB cap may not bound the unknown-field variant across 4,096 connections (≈ 17× amplification);
  discarding unknown fields on these parses (`CodedInputStream.discardUnknownFields()`) or a smaller cap would.
- A read timeout during the SASL handshake would stop connections being held with no traffic.
- `vintPrefixed` is also used on the client side to read DataNode responses and pipeline acks; the same cap would protect
  clients from a misbehaving DataNode.
- Related, seen once: a single *completed* `READ_BLOCK` with a 256 MiB `clientName` triggered a second OOM in the
  xceiver's `finally` block before `closePeer`, leaving ≈ 533 MiB pinned after the client left. The cap above also
  prevents this.

**Related public issues and why this differs**

- **HDFS-10312** (fixed, in 3.4.2) made the NameNode decode block reports with an explicit protobuf size limit
  (`CodedInputStream.setSizeLimit(ipc.maximum.data.length)`); those two calls in `BlockListAsLongs` are the only
  `setSizeLimit` calls in the 3.4.2 HDFS and Common sources. That fix applies the limit to block-list decoding only. The
  DataNode data-transfer op headers and SASL handshake messages never got an explicit limit, and after the protobuf-3
  upgrade the library default no longer supplies one.
- **HADOOP-16557** (protobuf 3.7.1 upgrade, 3.3.0) changed the library default from 64 MiB to 2³¹ − 1; the issue and its
  release note do not mention the size limit.
- **HDFS-2058 / HDFS-7988** introduced `vintPrefixed` and its `LimitInputStream` wrapper; neither discusses a bound on
  the declared length.
- **HADOOP-18197 / HADOOP-19289** (protobuf CVE upgrades, e.g. CVE-2021-22569, CVE-2024-7254) fix parser bugs; they add no
  size limit, and this issue is reproducible on the patched 3.25.5.
- **HDFS-2452** (accept-loop OOM handling) tolerates an OOM in the accept loop; it bounds nothing.

We found no public report of an unbounded op-header or SASL step-1 parse on the DataNode transfer port.

We are happy to provide more detail or rerun with a proposed patch. We have not shared this issue publicly.

Best regards,
JasonM
