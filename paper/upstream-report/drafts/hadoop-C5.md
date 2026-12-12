# Hadoop C5 — DataNode `PacketReceiver` buffer per trickling write pipeline, heap OOM  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** added a ~30-line stock-client reproduction to the body (from the case
  `harness/HflushWriters.java`, logging and phases removed; compiles against the 3.4.2 client jars, not re-run in this
  form); the hand-crafted `XceiverStall.java` stays private on request. Settled as suggested: no-NameNode path left out;
  detail level kept; priority Major; privileged-port Kerberos stated as not tested; HDFS-47 as related; finalizer remark
  kept. Account line ("without the real name") waits on the JIRA real-name decision (`FIRST-WAVE.md`). On the day of
  sending: re-check trunk; convert to JIRA markup.

- Channel and address / JIRA project: public Apache JIRA, project **HDFS**, issue type Bug (README §2 row 5; channel
  decision of 2026-12-10: C5 is not in the five `security@` cases). File from the account without the real name.
- Built from: `paper/upstream-report/drafts/BRIEF.md`; `paper/upstream-report/README.md` §2–§3;
  `paper/upstream-report/security-policies.md` §1–§2; `experiments/OOM-exp/hadoop/cases/_INDEX.md` (C5 row);
  the case file `experiments/OOM-exp/hadoop/cases/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver/dfs.data.transfer.max.packet.size--declared-packet-buffer-per-write-xceiver.md`
  (Summary, §2.5, §2.8, §3, §3.1, §3.2, §4), its `amendments.md` (A2) and `harness/i3/packetreceiver-i3.diff`;
  `experiments/OOM-exp/hadoop/stage3-jira-check/C5.md` and `C5-incidents.md` §6;
  `experiments/OOM-exp/hadoop/stage3b-client-trigger/C5.md`; `experiments/OOM-exp/hadoop/kerberos/C5/RESULTS.md`.
  Source lines checked in `systems/hadoop/source` (3.4.2): `PacketReceiver.java:47-51, 118-119, 142-179, 276-283, 309-317`,
  `BlockReceiver.java:96`, `DataXceiverServer.java:244-250, 266-276`, `DataXceiver.java:271, 299, 303-305, 1447-1453`,
  `hdfs-default.xml:1651-1656, 4764-4768`.
- Claims to double-check before sending:
  - k = 116 (3/3) at 2 GiB, 227 / 415 / 738 at 4 / 8 / 16 GiB, 1,277 / 1,297 / 1,278 at the JVM-default 30.0 GiB heap;
    115 × `byte[16777218]` in the 2 GiB dumps; per-stream `byte[]` = 16,777,240 B — case file §3.1 table and "Per-stream slope".
  - Shipped-heap service effect (full-GC thrash, STW 0.42–0.91 over the post-endpoint phase, probe p99 up to 17.2 s, probe
    P 95/98, 122/122, 26/36) — case file §3.1 rows Tdef-1..3 and §3.2 item 2. The report says "up to about 17 s or timed out".
  - Controls CA (80 streams × 16 MiB, 0/3 OOM, heap flat) and CB (132 streams × 64 KiB, 0/3 OOM, max heap after GC 45 MiB) —
    §3.1 rows CA, CB.
  - I1 (`dfs.datanode.max.transfer.threads` = 80): 0/3 OOM, probe 0/150 in P; I3 (64 KiB initial, grow as bytes arrive):
    0/3 OOM, 251 streams held, max heap after GC 54 MiB, probe 150/150 — §3.1 rows I1, I3; §4 V4.
  - Stock-client arm L (`dfs.client-write-packet-size` = 16 MiB, `hflush`, idle): k_L = 116 / 116 / 115 — §3.1 row L2G.
  - Kerberos: K-ANY 3/3 k = 116, first OOM 35.1–35.7 s, 115 arrays in each dump; victim probe never failed, p99 2.0–4.0 s
    vs baseline ≈ 1.45 s; K-NOCRED: 24/24 attempts refused before allocation — `kerberos/C5/RESULTS.md` Verdict, K-ANY,
    K-NOCRED, Victim probe effect.
  - Trunk unchanged after 3.4.2 for these lines (as of the 2026-12-08 history clone) — `stage3-jira-check/C5.md`
    "Upstream after 3.4.2". Re-check trunk on the day of sending.
  - The finalizer delay on release (buffers freed only after finalization + another full GC) — `amendments.md` A2 reading,
    case §3.2 item 4. Included as a side remark; drop it if you want the report shorter.
- Open questions for the owner:
  - **How far to describe the `simple`-auth trigger.** The run-verified path under `simple` is "any user name" (blocks
    obtained from the NameNode as a claimed user; under `simple` the user name is not verified, so any client). Stage 3-b
    argues *by code only* that even the NameNode step can be skipped (invented block id under a block-pool id that the
    DataNode's anonymous `/jmx` publishes); that arm (T-noNN) was **not run**. I left that path out of the public text and
    wrote only "any client that can reach the DataNode transfer port; no credential is checked under `simple`". Add the
    code-only no-NameNode remark if you want it, but it makes the no-credential recipe more explicit.
  - The level of detail "6-byte packet-length prefix declaring 16 MiB, then 1 byte every 20 s" is the core of the
    reproduction. I kept it at "declare a maximal packet and send its bytes slower than the 60 s read timeout" and led
    with the stock-client reproduction (arm L), which needs no hand-crafted frames. Under Kerberos the trigger needs a
    principal, so this is not a no-credential recipe there; under `simple` it is, but `simple` is documented as insecure.
    Confirm this level is acceptable for public JIRA.
  - Priority: I suggest **Major** (caught OOM, DataNode stays up; full service loss only at the default heap under GC
    thrash). Raise to Critical only if you want to stress the shipped-heap result.
  - The Kerberos run used `dfs.data.transfer.protection=authentication` (SASL, unprivileged port); the privileged-port
    variant was not run (RESULTS "Deviations"). The report says so.
  - Stage 3-a carries an owner flag on HDFS-47 (partial vs related). The report links it as "related, earlier and different
    holder"; no conflict with the `new` label in the text.
  - Anonymity: the test machine is described generically; no hostnames, paths or names appear in the report text.
- Attachments to prepare (private reports only): none (public JIRA; reproduction "on request"). If a committer asks, the
  candidates are `harness/HflushWriters.java` (stock-client arm, least sensitive) first, `harness/XceiverStall.java` only
  privately.

---

**Project:** HDFS
**Issue type:** Bug
**Component(s):** datanode
**Affects Version/s:** 3.4.2 (trunk has the same code as of 2026-12-08)
**Suggested priority:** Major

**Summary:** DataNode: every slow write pipeline pins a full-size `PacketReceiver` heap buffer (up to `dfs.data.transfer.max.packet.size` = 16 MiB) before any packet data arrives; no aggregate limit, heap OutOfMemoryError

**Description:**

*Problem*

On a DataNode, each write pipeline's `BlockReceiver` owns a heap `PacketReceiver`. When a packet's length prefix arrives,
`PacketReceiver.doRead` checks the declared length against `dfs.data.transfer.max.packet.size` (16 MiB by default) and then
immediately allocates a buffer of the full declared length, before any byte of the packet body has been received. The
buffer is kept while the rest of the packet arrives, for as long as the pipeline stays open. A writer that declares a
large packet and then sends its bytes slower than the read timeout (`dfs.client.socket-timeout`, 60 s) keeps 16 MiB of
DataNode heap pinned per pipeline while sending almost nothing.

The per-packet cap holds, but nothing bounds the sum over pipelines. The only aggregate limit is the peer count
`dfs.datanode.max.transfer.threads` = 4096, i.e. up to 64 GiB of declared buffers, which is more than typical DataNode
heaps. So enough concurrent slow pipelines make the DataNode run out of heap:

- The pipeline whose allocation fails gets `java.lang.OutOfMemoryError: Java heap space` at
  `ByteBuffer.allocate` ← `PacketReceiver.reallocPacketBuf(PacketReceiver.java:282)` ← `doRead(:173)` ←
  `receiveNextPacket(:119)` ← `BlockReceiver.receivePacket(:553)` ← `receiveBlock(:1011)` ←
  `DataXceiver.writeBlock(:920)` ← … ← `DataXceiver.run(:299)`, caught and logged as
  `DataXceiver error processing WRITE_BLOCK operation`.
- The DataNode process stays up and stays registered with the NameNode, with the earlier buffers still pinned. Every
  later pipeline that needs a large packet buffer fails the same way.
- At the default heap, the DataNode then spends most of its time in full GC, and other clients' writes through it slow
  to many seconds or time out.

The DataNode's own metrics do not show the memory: `BytesWritten` and `PacketsReceived` do not move for these pipelines;
only `DataNodeActiveXceiversCount` rises by one per pipeline.

*Who can trigger it*

- Default configuration (`hadoop.security.authentication=simple`, block tokens off, no data-transfer SASL): any client
  that can reach the DataNode transfer port. In our runs the client obtained ordinary blocks from the NameNode under an
  arbitrary user name (not verified under `simple`) and wrote to a world-writable directory.
- Kerberos with block tokens and `dfs.data.transfer.protection=authentication`: any authenticated principal with an
  ordinary home directory and no other grant. It uses only the WRITE block tokens the NameNode issues for its own files,
  so the same OOM is reached unchanged. A peer without credentials is refused before the allocation (raw request, empty
  token and forged token were all rejected). The privileged-port secure variant was not tested.
- A stock `DFSClient` also reaches it: writers with the client-side setting `dfs.client-write-packet-size` = 16 MiB
  that each write one full packet, `hflush`, and then stay idle (heartbeats keep the pipeline open).

*Reproduction (summary; a stock-client program is below)*

Environment: Hadoop 3.4.2 binary build, single node (one NameNode, one DataNode), a 40-core, 125 GiB Linux node, OpenJDK 8
with the Parallel GC. Every capacity setting at its shipped default (`dfs.data.transfer.max.packet.size` = 16777216,
`dfs.datanode.max.transfer.threads` = 4096, `dfs.client.socket-timeout` = 60000, block tokens off, `simple` auth). The
DataNode heap was set to 2, 4, 8 and 16 GiB in a scaling series, and left unset (JVM default, 30.0 GiB on this machine)
for the shipped-default case. A second client wrote, read and deleted a 64 KiB file through the same DataNode every 2 s
to observe the effect on other users.

Load: N write pipelines opened 0.25 s apart, each for a block of an ordinary new file. Each pipeline sends the
`writeBlock` request, then the length of one maximal 16 MiB packet, then keeps the connection alive by sending packet
bytes slower than the 60 s read timeout. Each pipeline sends a few hundred bytes in total.

Results (k = the pipeline whose allocation threw):

| DataNode heap | Runs | k | Notes |
|---|---|---|---|
| 2 GiB | 3/3 OOM | 116, 116, 116 | heap dump: 115 × `byte[16777218]`, each held by `HeapByteBuffer` ← `PacketReceiver.curPacketBuf` ← `BlockReceiver`; other client's writes all succeeded while the pipelines were held |
| 4 GiB | 1/1 | 227 | 226 arrays in the dump |
| 8 GiB | 1/1 | 415 | |
| 16 GiB | 1/1 | 738 | other client's p99 13.1 s |
| 30.0 GiB (JVM default) | 3/3 OOM | 1,277, 1,297, 1,278 | DataNode then in full-GC thrash (≥ 90 % stopped in the worst 60 s); other client's writes took up to about 17 s or timed out |
| 2 GiB, Kerberos (ordinary principal) | 3/3 OOM | 116, 116, 116 | first OOM 35–36 s after the start; same stack; 115 arrays in each dump |
| 2 GiB, stock `DFSClient`, `dfs.client-write-packet-size` = 16 MiB | 3/3 OOM | 116, 116, 115 | those writers fail with `All datanodes ... are bad` |

Live `byte[]` grows by exactly 16,777,240 B per open pipeline (measured at 1, 60, 115, 226 and 1,200 pipelines). The
DataNode never exited and no thread other than the failing xceiver hit an OOM.

Matched controls at 2 GiB, 3 runs each, no OOM:
- 80 such pipelines (about 70 % of k): heap after GC ≈ 1.3 GiB, flat over a 300 s hold.
- 132 pipelines (k + 16) declaring a 64 KiB packet instead of 16 MiB: heap after GC 45 MiB.

So the memory follows declared packet size × number of open pipelines, not the number of connections alone.

Stock-client reproduction (the `DFSClient` row above; standard client API and one client-side setting, run against a
DataNode with `HADOOP_HEAPSIZE_MAX=2g`, N = 130):

```java
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;

public class IdleFullPacketWriters {
  public static void main(String[] args) throws Exception {
    String nn = args[0];                                   // e.g. hdfs://namenode:8020
    int n = Integer.parseInt(args[1]);                     // ~130 at a 2 GiB DataNode heap
    Configuration conf = new Configuration();
    conf.setInt("dfs.client-write-packet-size", 16777216); // client side: one 16 MiB packet
    FileSystem fs = FileSystem.get(URI.create(nn), conf);
    byte[] buf = new byte[16_646_656];                     // one full first packet
    new Random(1).nextBytes(buf);
    List<FSDataOutputStream> open = new ArrayList<>();
    for (int i = 0; i < n; i++) {
      FSDataOutputStream s = fs.create(new Path("/tmp/idle-writers/w" + i), true, 4096, (short) 1, 33554432L);
      s.write(buf);
      s.hflush();                                          // then stay idle; heartbeats keep the pipeline open
      open.add(s);
      Thread.sleep(250);
    }
    Thread.sleep(300_000);                                 // hold; watch the DataNode log and heap
  }
}
```

*Root cause (3.4.2)*

- `BlockReceiver` uses a heap `PacketReceiver`:
  https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/BlockReceiver.java#L96
- `doRead` reads only the length prefix, checks the per-packet cap, then allocates the declared length before reading the
  packet:
  https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/PacketReceiver.java#L142-L179
  (cap at #L165-L169, allocation request at #L173, read at #L179)
- `reallocPacketBuf` → `ByteBuffer.allocate`:
  https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/PacketReceiver.java#L276-L283
- The cap is documented in code as the OOM protection ("This prevents OOMEs when invalid data is sent"), but it is per
  packet only:
  https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/PacketReceiver.java#L47-L51
- The only aggregate bound is the xceiver count:
  https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiverServer.java#L244-L250
- The OOM is caught per xceiver:
  https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiver.java#L303-L305
- Neither `dfs.data.transfer.max.packet.size` ("The max size of any single packet") nor `dfs.datanode.max.transfer.threads`
  in `hdfs-default.xml` mentions the memory cost of their product.

Side remark: after the pipelines close, the buffers are freed only after `PacketReceiver.finalize()` has run and a
further full GC (#L309-L317), so the heap does not drop right away. This is not a leak (it did return to baseline), but
it delays recovery.

*Suggested fix (tested on a patched build)*

Allocate the packet buffer for what has arrived, not for what was declared: in `PacketReceiver.doRead`, allocate at most
64 KiB up front and grow the buffer (doubling, up to the declared length) only as packet bytes arrive. On a 3.4.2 build
patched this way, at 2 GiB, 3/3 runs had no OOM with 251 such pipelines held open (more than twice k), heap after GC 54 MiB
(≈ 117 KB per pipeline), and the other client's writes all succeeded. Normal writers that send full packets promptly
pay only the reallocations. A DataNode-wide byte budget for packet buffers would be a complementary fix; we did not test
one.

For comparison, lowering `dfs.datanode.max.transfer.threads` (to 80 at 2 GiB) also prevented the OOM (3/3), but the held
pipelines then used up every slot and all of the other client's writes failed while they were held (0 of 150), so it is
not a workaround.

*Related issues*

- HDFS-47 (2008, closed stale as Not A Problem): DataNode OOM attributed to per-connection buffers × slow writers, on
  0.16-era fixed-size `BufferedInputStream` buffers; same idea, different holder, never root-caused.
- HDFS-2452 (fixed): catches the OOM in `DataXceiverServer` and sleeps 30 s; it tolerates the error but bounds nothing.
- HDFS-4475 (Invalid): DataNode exit after an OOM in `BPServiceActor`; not observed here.
- HDFS-15469 (fixed in 3.4.0): made the per-packet cap configurable; nothing on the sum over pipelines.
- HDFS-12393 (Patch Available): the `totalLen` check omits the 2-byte header length, which is why the buffers are
  `byte[16777218]`; no memory aspect.
- HDFS-17973 (open): proposes an opt-in write buffer with its own total limit; that limit would not cover `PacketReceiver`.
- HDFS-6967 (Won't Fix): per-connection buffers × connections OOM a DataNode, but in WebHDFS (Jetty), a different path.

We found no existing issue about a DataNode buffer sized by the writer's declared packet length and allocated before the
data arrives, or about the sum of these buffers over open write pipelines.
