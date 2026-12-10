# hbase U5 — RegionServer keeps every unsent response of a non-reading client; the HBASE-27947 watermarks ship off and, when on, count ≈ 253 B per ≈ 67.7 kB held  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public Apache JIRA, project **HBASE**, `Bug`, from the account without the
  real name, as a **new issue linked to HBASE-27947 ("is related to" / follow-up) and HBASE-20303**. Not `security@`:
  with Kerberos + AccessController on, nothing is queued before SASL completes, so it needs an authenticated principal
  (by code, not run; stage 3-b "SASL (secured only)" row); and the HBase Security Model does not list DoS as a
  vulnerability (`security-policies.md` §1–§2).
  - **New issue, not a reopen or comment** (the label is `known-fixed (incomplete) (exact)`): HBASE-27947 is Resolved /
    Fixed in 2.6.0 and released, and HBase normally files a follow-up rather than reopening a released fix. HBASE-20303
    is open and exact, but only for the missing *global* limit (point 3 below); points 1–2 (off by default; the counted
    size ≈ 1/270 of the held size) are not in it. Optional: one line on HBASE-20303 pointing to the new issue once it
    has a key.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`; `paper/upstream-report/README.md`
  (§2, §3); `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/hbase/cases/_INDEX.md` (row "(U5,");
  case file `experiments/OOM-exp/hbase/cases/NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers/NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers.md`
  (Summary, §1.1–§1.4, §2.1, §2.3–§2.4, §2.8, §3–§4) and `amendments.md` (A1–A4);
  `experiments/OOM-exp/hbase/stage3-jira-check/U5.md`; `experiments/OOM-exp/hbase/stage3b-client-trigger/U5.md`.
  Every permalinked line checked in `systems/hbase/source` (`pom.xml` `<revision>2.6.7</revision>`).

### Vetting (BRIEF-public-1b Step 1)

| Criterion | Finding | Evidence |
|---|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment`, V1–V7 all met. 2 GiB: VM-raised `Java heap space` at +24.2 s, ≈ 31,900 held responses, RS killed by the shipped `OnOutOfMemoryError`, **3/3** (+ D-oom); shipped default heap (30.0 GiB): OOM at +310–361 s, n ≈ 462,100–468,800, **3/3**; 4/8/16 GiB 1/1 each. Dumps: the holder (`byte[66,560]`) is 96.4–96.5 % of the heap. No owner ruling changes it. | case file §3.1, §3.3, §4 table V1–V7 |
| **N. Novelty** | stage 3-a **`known-fixed (incomplete)`** (owner kept it, 2026-12-09); **not `new`**. Exact: **HBASE-27947** (Fixed 2.6.0, `29ecfc50e2` in 2.6.7) — same holder, release note states the trigger ("a slow client … not able to read responses"); fix is three opt-in keys, all default 0. Exact: **HBASE-20303** (open) — global response-queue limit, never built. Partial: HBASE-16165 (call-queue charge released before the response; fix only drops the request param). **What the earlier fix covers:** per-channel backpressure (high/low) and close (fatal) on Netty's pending outbound bytes, when an operator sets them. **What it misses:** (1) off at the shipped defaults (T arms 3/3 + 3/3); (2) when on, it compares Netty's pending counter, which charges readable bytes + 96 ≈ 252.5 B per small response, while each response pins one whole 66,560-B allocator buffer (≈ 67.7 kB heap) — at 32/64 MiB the RS still OOMed at 2 GiB (I2, **1/1**, optional arm); (3) per channel only, no aggregate (HBASE-20303; Beaudreault's "100 problematic clients" comment). Point 2 is in no issue (3-a queries 1–34). Defaults unchanged on every branch head (3-a history clone 2026-12-08/09). | `stage3-jira-check/U5.md` label, "Closest issues", "Upstream after 2.6.7" |
| **P. Privilege** | Open default (`simple`): any client that reaches 16020, any user name, **run** (stage 2). Secured (Kerberos + AccessController), **by code only, not run**: responses are queued only after SASL (not pre-auth); then **any authenticated principal with no grant** against the RS that carries `hbase:meta` (AccessController lets every user READ `hbase:meta`, `AccessChecker.java:545-551`), and **table reader** on any other RS. A no-grant user elsewhere only gets exception responses (≈ 25× smaller; not run). The cheap no-KDC confirm arm (3-b "3-b confirm" (a)) has not run. | `stage3b-client-trigger/U5.md` label, "Secured levels", "3-b confirm" |
| **D. Documented bound** | **weak–medium.** The only text that claims a bound is the HBASE-27947 release note (`RELEASENOTES.md:1180-1185`, under 2.6.0): "When a slow client is not able to read responses from the server fast enough, the server side channel outbound buffer will grow. This can eventually lead to an OOM under extreme cases, and here we add new configurations to protect against that". It does not say the keys default to 0 or what the count is; the keys have **no `hbase-default.xml` entry** and are not in the reference guide (HBASE-28009 open). The javadoc (`NettyRpcServer.java:99-129`) says the fatal watermark closes the connection "so that memory can be reclaimed" and states the bound in "pending outbound bytes". `hbase.ipc.server.max.callqueue.size` (javadoc `RpcServer.java:142-151`) bounds queued/running calls, released before the response is built. So: a documented protection against exactly this OOM exists, but off by default and counting the wrong size. | permalinks in the report |
| **F. Fix** | I1 (HBASE-27947 watermarks on: low 512 KiB, high 1 MiB): **3/3** no OOM, ≈ 4,400 held, heap after GC 206–220 MB flat, no close, probes 100 %; I1-CB: a reading client still got 150,000/150,000. I2 (32/64 MiB): OOM as T-2G (**1/1**). A counter that charges the retained buffer capacity, a non-zero default, or a global limit were **not** tested. | case file §2.8, §3.1 I1, I1-CB, §3.3 I2 |
| **H. Heap** | **OOMs at the shipped default heap** (`HBASE_HEAPSIZE` unset → 30.0 GiB on the 125 GiB node), 3/3, 5–6 min; no heap boundary from 2 GiB up. | case file §3.1 T-def, §3.3, §4 V7 |
| **B. By-design risk** | **medium–high.** Against us: developers already know the holder (HBASE-27947, Critical) and may answer "set the watermarks" (I1 does fix it) or "a client that never reads is malicious; use auth" or close as a duplicate of HBASE-20303. For us: the release note sells the keys as OOM protection, yet they ship off, are undocumented in `hbase-default.xml`, and at a value that sounds generous (64 MiB) protect nothing because they count ≈ 1/270 of the held memory; that part is new and concrete. | `stage3-jira-check/U5.md` "Reason"; case file §3.3 |

**Verdict: SECOND WAVE** — a reproducible RS kill at the shipped heap by one non-reading connection, but not `new`
(HBASE-27947 / HBASE-20303 are exact), so it gives no developer confirmation of a *new* case; its new part (the opt-in
control counts ≈ 1/270 of the memory it is meant to bound) is worth sending as a follow-up to HBASE-27947.

- **Claims to double-check before sending:**
  - 2 GiB: OOM at +24.2 s, n = 31,896–31,912 in the dumps, `byte[66,560]` = 96.4–96.5 % of the heap, RS exit +26.3–28.3
    s, 3/3 (T-2G-1 by detector + wrapper line; its dump was lost, A4) — case file §3.1, §4 V1/V5.
  - Default heap 30.0 GiB: OOM at +310.3 / +315.3 / +361.2 s, n ≈ 462,100–468,800, ≈ 70 s of back-to-back CMS full GCs
    before — §3.1 T-def-1..3, §3.4 note 6.
  - r = 155 B per response frame, 109-B request frames, 2,000/s; h = 67.7 kB per held response past the 1,860-buffer
    pool; Netty pending 252.5 B per held response — §3.1 R0, "Per-response slope".
  - Control CB: same 150,000 frames, reading, 3/3 no OOM, heap after GC 45.5 MB — §3.1 CB.
  - I1 3/3, I1-CB 150,000/150,000; I2 1/1 OOM (pending ≈ 6.2 MB at the end, never near 64 MiB) — §3.1, §3.3.
  - Other users: warm probe served until ≈ 1–2 s before the 2 GiB OOM, 0 % afterwards — §3.4 note 7.
  - "Defaults unchanged on master / branch-2 / branch-3 / branch-2.6" — 3-a "Upstream after 2.6.7"; re-check on the
    day of sending.
  - Machine: 32 cores, 125 GiB RAM, Ubuntu 22.04, OpenJDK 1.8.0_514, CMS from `bin/hbase` — case file §3 "Environment"
    (the HBase B1 draft says 40 cores; that was a different node).
- **Open questions for the owner:**
  1. **Wave.** The brief's first public wave wants `new`; this is `known-fixed (incomplete)`. SECOND WAVE proposed. If
     you want it earlier, it is ready as written.
  2. **New issue vs. comment.** Drafted as a new follow-up issue linked to HBASE-27947 and HBASE-20303. Alternative: a
     comment on the open HBASE-20303 with the measurement; that would fold point 2 (the undercount) into the global-limit
     discussion, where it may get less attention.
  3. **Secured level not in the report.** The draft says only that the trigger needs no grant beyond reading one cell
     on that RegionServer, and that under Kerberos nothing is queued before SASL. The stronger by-code point — any
     authenticated user with no grant can do it to the RS carrying `hbase:meta`, since every user may READ meta — is
     left out of the public text (not run; security-flavoured). Add it, or run 3-b confirm arm (a) first?
  4. **Kerberos not run**; the secured statements in the draft are marked "by code reading".
  5. **Condition L** (1 MiB Gets: Netty direct OOM with the RS up, 20 % of new connections reset) is left out: not part
     of the verdict.
  6. **File disagreement (noted):** stage 1 rated HBASE-27947 *partial* and the label `known-open (exact: HBASE-20303)`;
     stage 3-a re-rated HBASE-27947 *exact* and the label `known-fixed (incomplete)`; the owner kept 3-a (2026-12-09).
     The draft follows 3-a. The case title says ≈ 157-B responses (prediction); the measured frame is 155 B (used here).
  7. Anonymity: no host, user or path in the report; the test user names (`attacker`, `victim`) are not used.
- **Attachments to prepare:** none (public JIRA). Reproduction "on request" from the case folder `harness/`
  (`StallClient.java`, `Setup.java`, `run.sh`).

---

**Project:** HBASE
**Issue type:** Bug
**Component/s:** IPC/RPC, regionserver
**Affects Version/s:** 2.6.7
**Priority:** Major

**Summary:** NettyRpcServer: unsent responses of a non-reading client are unbounded by default, and the HBASE-27947 watermarks count ≈ 253 B for each ≈ 67 KB held, heap OOM

**Description**

The `hbase.server.netty.writable.watermark.{low,high,fatal}` keys added by HBASE-27947 are documented (2.6.0 release
note) to "protect against" the OOM caused by a slow client that does not read its responses, but they ship as 0 (off),
and even when enabled they count only a small fraction of the memory a pending response pins. So one connection that
sends small Gets and never reads can make the RegionServer run out of heap.

*Environment.* HBase 2.6.7 binary, pseudo-distributed, one RegionServer; 32-core, 125 GiB Linux node, OpenJDK 8, CMS
and `-XX:OnOutOfMemoryError="kill -9 %p"` from `bin/hbase`. Every capacity setting at its shipped default; RS heap 2 GiB
and the default (no `HBASE_HEAPSIZE`: 30 GiB).

*Reproduction.* One connection pipelines small Gets (109-byte requests, one 100-byte cell each, 2,000/s) and never reads
its socket. Each ≈ 155-byte response keeps a whole 66,560-byte allocator buffer (past the 1,860 pooled ones, a new heap
array) in the channel's outbound buffer.
- 2 GiB: `Java heap space` after 24 s with ≈ 31,900 responses held (96 % of the heap), RegionServer killed: 3/3.
- Default heap: OOM after 5–6 min (≈ 465,000 held), killed: 3/3. Also at 4, 8, 16 GiB.
- Control, same requests but the client reads: no OOM, 3/3.
- `nettyTotalPendingOutboundBytes` charged 252.5 B per held response (≈ 6 MB at the 2 GiB OOM). With the watermarks at
  32/64 MiB the RS still died exactly as above (1/1).

Under Kerberos, nothing is queued before SASL completes; after that the only check is the Get's READ (by code reading,
not run).

*Root cause.*
- Defaults 0 → backpressure disabled: https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServer.java#L223-L227
- Buffers released only when the write completes: https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerResponseEncoder.java#L48-L49
- One whole buffer per cell block, heap past the pool: https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java#L284-L298
- Call-queue charge returned before the response exists: https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/CallRunner.java#L145-L161

*Suggested fix.* With low/high = 512 KiB / 1 MiB the server stopped reading the client at ≈ 4,400 held responses,
heap flat at ≈ 210 MB, no OOM (3/3), and a reading client still got all 150,000 responses. So: ship non-zero defaults
and document the keys in `hbase-default.xml`; and charge the watermarks with the retained buffer size rather than
readable bytes (not tested). A global limit (HBASE-20303) is still needed for many connections.

*Related.*
- HBASE-27947: added the keys; this issue is what they miss (off by default; undercount).
- HBASE-20303 (open): global response-queue limit; this adds the per-channel accounting gap.
- HBASE-16165: same early call-queue release, fixed only for the request param.
- HBASE-28009 (open): docs for these keys.

A reproduction program is available on request.
