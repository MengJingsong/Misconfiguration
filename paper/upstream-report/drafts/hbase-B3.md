# HBase B3 — RPC server inflates a client-compressed request cell block with no size bound, heap OOM  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** HBASE-30672 (public, 2026-12-10, Patch Available, 2.6.8) added to Related: it
  limits the named classes but `DefaultCodec` still passes (lead file above); re-check its status and PR #9039 on the
  day of sending. Settled as suggested: keep the `DefaultCodec` name; no reproduction code in the
  public issue (no-credential under `simple`; private on request); Kerberos statement stays "by code, not run"; build
  details not added. The two side observations (client-named class instantiated via `Class.forName` after SASL but before
  the service ACL; inflated block echoed in `GetServerInfo`) **never go into public JIRA**; the first is checked
  separately by code and JIRA (lead file `experiments/OOM-exp/hbase/leads/client-class-instantiation.md`). The pre-SASL
  frame lead below became U12. On the day of sending: re-check master / branch-2 / branch-2.6; convert to JIRA markup.

- Channel and address / JIRA project: public Apache JIRA, project **HBASE**, issue type Bug (`BRIEF-public-1b.md`).
  **Not a `security@` case:** with HBase's security settings on (Kerberos, `hbase.ipc.server.fallback-to-simple-auth-allowed`
  at its default false) the trigger needs a principal that completes SASL. Checked at 2.6.7 for this draft:
  a SIMPLE preamble on a secured server is refused with `AccessDeniedException("Authentication is required")`
  (`ServerRpcConnection.java:792-800`); with SASL the preamble handler installs only the SASL decoder/handler
  (`NettyRpcServerPreambleHandler.java:81-88`), and the RPC frame decoder, connection header (where the compressor is
  named) and `processRequest` are reached only after `saslServer.isComplete()` (`NettyHBaseSaslRpcServerHandler.java:65-79`
  → `conn.setupHandler()`). The registry and security preambles (`ServerRpcConnection.java:755-766`) answer and close or
  wait; they do not reach the cell-block decoder. So it needs no credentials **only** under the shipped `simple`
  authentication, which the HBase Security Model puts out of scope ("assume or require an insecure configuration").
  File from the account without the real name.
- Built from: `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`; `paper/upstream-report/README.md` §1–§4;
  `paper/upstream-report/security-policies.md` §1–§2; `experiments/OOM-exp/hbase/cases/_INDEX.md` (B3 row); the case file
  `experiments/OOM-exp/hbase/cases/CellBlockBuilder.decompress--client-named-compressor-inflates-request-cell-block/CellBlockBuilder.decompress--client-named-compressor-inflates-request-cell-block.md`
  (header table, Summary, §2.2, §2.3, §2.8, §3.0–§3.3, §4) and its `amendments.md` (A1, A2);
  `experiments/OOM-exp/hbase/stage3-jira-check/B3.md` (and the issue JSON for HBASE-15212, -14598, -26604, -15177, -16165,
  -27112 in `stage3-jira-check/B3/`, re-read for compression/decompression mentions); `experiments/OOM-exp/hbase/stage3b-client-trigger/B3.md`.
  Source lines checked in `systems/hbase/source` (2.6.7): `ServerRpcConnection.java:191, 201, 537, 581-591, 622, 755-800`,
  `CellBlockBuilder.java:261-305` (TODO `:296`, `new ByteBufferOutputStream` `:298`, `IOUtils.copy` `:299`),
  `NettyRpcFrameDecoder.java:78`, `ByteBufferOutputStream.java:39`, `RpcServer.java:142-153, 196, 285-294, 302-304, 377`,
  `NettyRpcServerPreambleHandler.java:81-93`, `NettyHBaseSaslRpcServerHandler.java:54-79`, `conf/hbase-policy.xml:24-28`,
  `RELEASENOTES.md:9242-9244`.

### Step 1 — vetting

| Criterion | Finding | Evidence |
|---|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment`; V1–V7 met. 2 GiB RS, one request: OOM → `kill -9` 3/3 (refused single allocation); 4 and 5 GiB 1/1 each, 6 GiB survives; shipped default heap 30.0 GiB, 32 connections × 4 requests: 3/3; boundary k = 4 survives, k = 8 killed (1/1), k = 12 killed (1/1); HMaster at 2 GiB 1/1 (side arm); matched controls 0/3 at each heap; intervention 0/3 at each heap. No owner ruling changes the verdict. | case file §4 V1–V7 table, §3.1 |
| **N. Novelty** | stage 3-a **`new`** (32 JQL queries; "bomb" + compress: 0 hits). Re-read the closest: HBASE-15212 (created `hbase.ipc.max.request.size`, checks frame length only; no comment mentions compression); HBASE-14598 (2 GiB `ByteBufferOutputStream` cap, response path); HBASE-26604 (same `decompress` method, ThreadLocal buffer reuse for GC, Won't Fix, no size bound); HBASE-15177 (origin of the multiplier, GC change); HBASE-16165 (call-queue bytes ≠ heap, response holder); HBASE-27112 (Netty limits, no change). None is the same defect. Branch heads (master, branch-3, branch-2, branch-2.6 as of 2026-12-08/09) unchanged. | `stage3-jira-check/B3.md` label, "Closest issues", "Upstream after 2.6.7"; JSON re-read 2026-12-09 |
| **P. Privilege** | Shipped `simple` auth: any host that reaches 16020/16000, any claimed user name — **confirmed** (stage 2 ran it as `mallory`, separate victim user). With Kerberos: **any authenticated principal, no grant** — **by code only, not run** (inflation runs on the event loop before dispatch, so before every AccessController / `rpcPreCheck` / quota check; the only connection gate, the service ACL `security.client.protocol.acl`, ships as `*`). Not pre-auth under Kerberos (re-checked, see channel note). | `stage3b-client-trigger/B3.md` label, threat-model walk, "`simple` auth vs Kerberos"; `_INDEX.md` B3 row (ruling 9, owner 2026-12-09) |
| **D. Documented bound** | **Medium: strong wording, weak placement.** `RELEASENOTES.md:9244` (HBASE-15212, HBase 2.0.0 release notes, shipped in 2.6.7): "Adds a configuration parameter "hbase.ipc.max.request.size" which defaults to 256MB to protect the server against very large incoming RPC requests. All requests larger than this size will be immediately rejected before allocating any resources (memory allocation, etc)." Javadoc of the call-queue cap (`RpcServer.java:142-145`): "Maximum size in bytes of the currently queued and running Calls … Set this size with "hbase.ipc.server.max.callqueue.size"." Neither key is in `hbase-default.xml`; no reference guide in the 2.6.7 tree; the current online guide (`rpc.mdx`) says nothing on memory or size bounds. Both limits are applied to the compressed (on-wire) size only. | `stage3-jira-check/B3.md` "Documented: no"; source lines above |
| **F. Fix** | V4 intervention (diagnostic build): bound the decompressed cell block at `hbase.ipc.max.request.size`, checked before every buffer growth → no OOM **3/3 at 2 GiB and 3/3 at 30 GiB**; 387/387 bombs rejected with an error reply, 99/99 following normal compressed calls `OK`, other user's probe ≥ 99 %. | case file §2.8 (diff), §3.1 rows I-2G, I-def, §3.2 "Interventions", §4 V4 |
| **H. Heap** | **OOMs at the shipped default heap** (`HBASE_HEAPSIZE` unset → JDK 8 ergonomics 30.0 GiB on the 125 GiB node) with ≥ 8 concurrent connections (32 used for V1: 3/3, ≈ 67 MB sent; dump: 32 inflation buffers = 28.4 GiB, 99.8 % of the heap). One request alone kills heaps up to 5 GiB. | case file Summary, §3.1 T-def, S2, S1; §4 V7 |
| **B. By-design risk** | **Low–medium.** For: the code itself carries the TODO (`CellBlockBuilder.java:296`), the release note promises rejection "before allocating any resources", and the amplification is ≈ 1,810× against both request controls, so "configure X" has no X to point at (no setting bounds the inflated size). Against: developers may answer "malicious client; enable Kerberos" or "don't let untrusted clients name a compressor"; the default-heap case needs ≥ 8 deliberate concurrent connections. | case file §4 Reason; stage 3-a "Documented" |

**Verdict: RECOMMEND** — `new`, verified 3/3 at the shipped default heap with matched controls and a tested fix, needs
credentials once HBase security is on (so public JIRA is the right channel), and the documented request-size limit
(release note of HBASE-15212) visibly does not bound it.

- Claims to double-check before sending:
  - "≈ 2.09 MB request", "2 GiB + 1 MiB of zeros", "3/3 at 2 GiB, exit after 5–6 s" — case file §3.0 Payloads, §3.1 T-2G-1..3 (exit +5.10–5.63 s).
  - "4 and 5 GiB killed by one request, 6 GiB survives (`BufferOverflowException` reply)" — §3.1 S1-4G, S1-5G, S1-6G.
  - "≈ 3.5 GiB of old generation per request while the server counts ≈ 2 MB (≈ 1,800×)" — §3.1 "U versus K" (3,607.8 MiB; ratio ≈ 1,810×).
  - "30.0 GiB, 32 connections × 4 requests (≈ 67 MB sent), 3/3, OOM between ≈ 27 s and ≈ 160 s, after full-GC thrash; 8 connections enough, 4 survive" — §3.1 T-def-1..3 (exits +26.67 / +138.0 / +245.45 s, the last including an 82.5 s heap dump; OOM ≈ +158–163 s), S2-k4, S2-k8.
  - "Other clients' operations time out, then are refused" — §3.1 T-def-1/2 probe columns (timeouts from +40–41.6 s).
  - "HMaster dies the same way" — §3.1 M-1 (1/1, side arm, not a V1 condition).
  - Matched control (same header, same frame size within 0.031 %, ≈ 2 MB of valid KeyValue cells) 0/3 + 0/3 — §3.0 Payloads, §3.1 C-2G, C-def, amendment A1.
  - Intervention 0/3 + 0/3, 387/387 rejected, 99/99 controls OK — §3.2 "Interventions".
  - Unchanged on master/branch-2/branch-2.6 — `stage3-jira-check/B3.md` "Upstream after 2.6.7" (heads of 2026-12-08/09); re-check on the day of sending.
  - Kerberos statement is by code reading only — `stage3b-client-trigger/B3.md`; the report says so.
- Open questions for the owner:
  - **Detail level.** Under the shipped `simple` auth this is a no-credential trigger, so the text gives no frame layout and
    no method name; it does name the compressor class (`DefaultCodec`) because that is the stock client option
    (`hbase.client.rpc.compressor`) and developers need it to see the path. Remove it if you want the text vaguer.
  - The test machine is described as "40-core, 125 GiB, OpenJDK 8"; the distribution was built against Hadoop 3
    (`hadoop-common-3.4.3` jar), no Hadoop native library (pure-Java zlib inflater). Not stated in the report; add if asked.
  - **Lead outside B3 (not checked against JIRA, not run):** before SASL completes, the server's SASL frame decoder is
    `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, …)` (`NettyRpcServerPreambleHandler.java:83-84`), so a
    **pre-auth** peer on a Kerberos cluster may have up to ≈ 2 GiB per connection accumulated in Netty before
    `evaluateResponse` sees it (proportional to bytes sent, no amplification). If it holds, it would be a `security@`
    candidate, not part of this report.
  - Two side observations of stage 3-b / §3.3 note 8 stay out of the report (arbitrary no-arg constructor via
    `Class.forName` of the client's class names, after SASL but before the service ACL; the echo of a ≤ 2 GiB inflated block
    in the `GetServerInfo` response). No JIRA check was done for them.
  - The default-heap figure (30.0 GiB) is the JVM ergonomic default on a 125 GiB node, not an HBase constant; the report
    says so.
- Attachments to prepare: none (public issue; reproduction "on request": `harness/CellBomb.java` with `harness/run.sh` would
  be what is shared privately if a developer asks).

---

**Project:** HBASE  
**Issue type:** Bug  
**Component/s:** IPC/RPC, regionserver  
**Affects Version/s:** 2.6.7 (code unchanged on master and branch-2)  
**Priority (suggested):** Major

**Summary:** RPC server decompresses a client-compressed request cell block with no size limit; a ≈ 2 MB request can take ≈ 3.5 GiB of RegionServer heap

**Description**

`hbase.ipc.max.request.size` is documented to reject large requests "before allocating any resources (memory allocation, etc)" (HBASE-15212 release note), but the decompressed size of a request's cell block is not bounded by it (or by `hbase.ipc.server.max.callqueue.size`, or any other limit), so any client that can open an RPC connection can make a RegionServer or HMaster run out of heap.

*Environment.* One 40-core, 125 GiB Linux node, OpenJDK 8 with the shipped CMS settings; ZooKeeper, HMaster and one RegionServer from the 2.6.7 binary distribution, shipped `simple` authentication; every capacity setting at its shipped default. RegionServer heap: 2 GiB, and the default (`HBASE_HEAPSIZE` unset, i.e. 30.0 GiB from JVM ergonomics on this node).

*Reproduction.* The client names `org.apache.hadoop.io.compress.DefaultCodec` as its cell-block compressor in the connection header and sends requests of ≈ 2.09 MB whose cell block inflates to 2 GiB of zeros.
- 2 GiB heap: one such request → `OutOfMemoryError: Java heap space` on a Netty event-loop thread in `CellBlockBuilder.decompress`, the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` fires, RegionServer gone after 5–6 s: 3/3. One request also kills 4 and 5 GiB heaps; at 6 GiB it ends in `BufferOverflowException`.
- Default 30 GiB heap: 32 connections × 4 such requests (≈ 67 MB sent) → full-GC thrash, other clients' operations time out, then OOM and exit: 3/3. 8 connections are enough; 4 survive.
- Per request the old generation grows ≈ 3.5 GiB while the server counts ≈ 2 MB received and 0 bytes of call-queue size.
- Matched control (same header, same frame size, a cell block that inflates to ≈ 2 MB of KeyValues): no OOM, 3/3 at each heap.
- The HMaster runs the same code and died the same way at 2 GiB.

With Kerberos the client must first authenticate, but (by code reading, not run) needs no permission: the inflation runs on the event loop before the call is dispatched, so before any AccessController or quota check.

*Root cause.*
- Compressor class taken from the client's connection header: https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java#L201
- Whole block inflated in `processRequest`, before dispatch: https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java#L622
- Unbounded copy into a doubling heap buffer (see the TODO): https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/CellBlockBuilder.java#L296-L299
- Both limits use the compressed size: https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java#L78 and https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java#L537

*Suggested fix.* Bound the decompressed size (we used `hbase.ipc.max.request.size`), checked before each buffer growth, and fail the call. On a patched build: no OOM 3/3 at each heap, every oversized block rejected with an error reply, normal compressed calls unaffected.

*Related.* HBASE-15212 added the cap but checks only the frame length. HBASE-14598 caps one buffer at 2 GiB (response path), which does not bound the heap a request takes. HBASE-26604 touched the same method for GC reuse only (Won't Fix). HBASE-16165: call-queue bytes ≠ heap held, for responses. HBASE-30672 (Patch Available) restricts which classes the connection header may name; `DefaultCodec` stays allowed, so the decompressed size is still unbounded.

A reproduction program is available on request.
