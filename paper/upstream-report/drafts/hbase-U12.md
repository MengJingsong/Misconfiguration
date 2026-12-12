# HBase U12 — pre-authentication SASL frame of up to 2 GiB on a Kerberos-secured RegionServer  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** send to security@ (owner agreed), **but keep the scope risk below for the review
  with the advisor**: DoS is in neither list of the HBase Security Model, so a "hardening, file in JIRA" redirect is
  likely; at the shipped heap the effect is service loss for larger writes, not a process exit (RS kill only at heap
  ≤ 3 GiB). Body updated: regression stated explicitly (HBASE-15212 cap removed by HBASE-27185); Put 1 KiB 105/112
  stated; one line on the audit log printing the handler instead of the client address. HMaster not run ("same code,
  not tested"); no disclosure date. RPC TLS arm run 2026-12-12 on pc75 (`experiments/OOM-exp/hbase/rpc-tls/`, 10 counted runs,
  all as predicted): its result is the "With HBase RPC TLS" paragraph in the body. Attachments prepared 2026-12-12 in `attachments/hbase-U12/` (SCRUB-NOTES.md not to be attached).

- **Channel and address:** private email to `security@apache.org` (HBase SECURITY.md and Security Model:
  "Please do not use JIRA or any public channel for security reports"; `security-policies.md` §1). Not public JIRA.
- **Is it in scope of the HBase Security Model?** (hbase.apache.org/security-model, read 2026-12-10.) *For:* it needs
  **no insecure configuration** — it holds with Kerberos + AccessController on, the setting the model requires
  ("Vulnerability reports that assume or require an insecure configuration … are not valid" does not apply); and it
  contradicts the model's own client boundary, "Authentication (Kerberos/SASL) verifies client identity before any
  operations are permitted … Unauthenticated clients are rejected": here an unauthenticated peer makes the server buffer
  up to 2 GiB per connection before it is rejected. *Against:* denial of service is **in neither list** — the "considered a
  vulnerability" list names authentication/authorization bypass, data corruption, cross-user access, RCE and credential
  exposure; the "not considered" list does not name DoS either. The model also assumes a trusted network perimeter
  ("should not be directly exposed to the public internet"), so the attacker is an untrusted host or compromised process
  *inside* it. The team may answer "hardening, please file in JIRA" (the model sends hardening reports to JIRA). The
  email ends by offering exactly that, so a redirect costs nothing. My reading: send privately (no credential, security
  on, RS kill at small heaps), but expect a possible redirect.
- **Built from:** the case file
  `experiments/OOM-exp/hbase/cases/NettyHBaseSaslRpcServerHandler.preauth-frame--no-credential-sasl-token-up-to-2GiB/…md`
  (Summary, §2.1, §2.3–§2.4, §2.8, §3.1, §3.3, §3.5, §4) and its `harness/u12-sasl-cap.diff`;
  `experiments/OOM-exp/hbase/stage3-jira-check/U12.md`; `experiments/OOM-exp/hbase/stage3b-client-trigger/U12.md`;
  `experiments/OOM-exp/hbase/leads/sasl-preauth-frame.md`; `paper/upstream-report/README.md` §0; source `~/hbase-2.6.7`
  and the history clone (every cited line re-read at `rel/2.6.7`).
- **Reporting standard (README §0):** met by the **direct-memory form** at the shipped default heap (≈ 30 GiB, 3/3):
  service loss for other users' larger writes, **not** a process exit. The **heap kill** holds only at RS heap ≤ 3 GiB with
  a direct limit set above heap + 2 GiB (2 GiB/8 GiB 3/3, 3 GiB 1/1, 4 GiB 0/1); it rides along, stated plainly as such.
- **Claims to double-check before sending:**
  - Heap form: fill 274–278 s, RS gone 2.9–3.4 s after the last byte, `Java heap space` at
    `NettyHBaseSaslRpcServerHandler.java:58` (heap-dump stack) — case §3.3 heap table; 3 GiB 1/1, 4 GiB 0/1 — §3.5.
  - Direct form: S (4/4 GiB) 1,209–1,231 connections, 4.07 GB, ≈ 11 min; shipped default (D = 29.81 GiB) 1,267–1,280
    connections, 31.6–31.7 GB, 26–28 min; Put 256 KiB and Put 5 MiB 0/112–0/180, every other op 100 % (one run had
    Put 1 KiB at 105/112); recovery 100 % in R — §3.3 direct table. The report says "small operations unaffected";
    the 105/112 is the only exception — keep or mention?
  - Controls: 8 × 256 MiB frames 0/3; SIMPLE byte 0/6; patched build 0/6 (I-H at X, I-D at S only; **not run at the
    shipped default**) — §3.3, §4 V2/V4.
  - DIGEST byte 82 the same (1/1, optional arm) — §3.5.
  - **Versions** (stage 3-a, by code from git): uncapped decoder since HBASE-27185 (2.6.0, 3.0.0-alpha-4); 2.4.x and 2.5.x
    (to 2.5.16) cap the frame at 256 MiB. Only 2.6.7 was run. Re-check the four branch heads on the send date
    (2026-12-08/09 snapshot: unchanged).
  - Test machine: one 32-core, 125 GiB x86-64 node, OpenJDK 8u514 (CMS, `bin/hbase`'s default), MiniKdc. Stated generically.
- **Open questions for the owner:**
  - Stage 3-a label is `regression` (HBASE-15212's cap undone for this frame by HBASE-27185). The report names both
    issues neutrally ("since the 2.6 rewrite"); confirm you want the regression framing in the text.
  - HMaster (port 16000) runs the same code but was **not run**; the report says "by code, not tested". Run arm M first?
  - RPC TLS: **run** (2026-12-12, heap form only): shipped `supportplaintext=true` → plaintext peer kills the RS 3/3;
    `supportplaintext=false` + NEED → no-cert peer refused at the handshake 3/3, peer with any CA-signed cert and no
    Kerberos still kills the RS 3/3; control 1/1 clean. The direct form under TLS was not run (same code path).
    For the advisor review: this strengthens "holds with security on" but also shows a TLS-NEED cluster narrows the
    attacker to certificate holders.
  - The audit line on refused frames prints the handler object, not the client address (`clientIP = this.toString()`,
    `NettyHBaseSaslRpcServerHandler.java:90`). Left out of the report (logging, not memory); add one line?
  - Disclosure timing (README §4 "Embargo"): the email offers coordination; add a date if you want one.
- **Attachments to prepare (private report):** a scrubbed copy of `harness/u12_attacker.py` (docstring says "OOM-exp
  hbase:U12", "design §2.5", "stage 2", "A2", arm names T-D/C-D/I-H; reduce to the `complete` and `hold` modes with a
  neutral docstring) and `harness/u12-sasl-cap.diff` with the "U12 intervention (diagnostic build only)" comment removed;
  a short `README.txt` (how to run against a test cluster). Do **not** attach `run.sh`, `batch.sh`, `spec.txt`,
  `analyze.py` or the Kerberos kit (node names, paths, run layout). Not prepared yet.

---

**To:** security@apache.org
**Subject:** Apache HBase 2.6.x: unauthenticated client can make a Kerberos-secured RegionServer buffer a SASL frame of up to 2 GiB (memory exhaustion before authentication)

Hello,

I would like to report a memory-exhaustion problem in the HBase RPC server that a client **with no credentials** can
trigger on a Kerberos-secured cluster.

**Summary.** After the 6-byte connection preamble with the GSSAPI (or DIGEST) auth byte, which is accepted without any
credential (`ServerRpcConnection.processPreamble`), the first SASL frame is decoded by
`LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4)`
([`NettyRpcServerPreambleHandler.java#L82-L85`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcServerPreambleHandler.java#L82-L85)).
`hbase.ipc.max.request.size` (256 MiB) is applied only by the decoder installed after SASL. Netty buffers the declared
frame (up to ≈ 2 GiB) in direct memory, and on completion it is copied into a heap `byte[]`
([`NettyHBaseSaslRpcServerHandler.java#L57-L59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyHBaseSaslRpcServerHandler.java#L57-L59))
before the SASL server rejects it. There is no connection limit and no idle timeout before authentication.

This is a regression: until 2.5.x this frame went through `NettyRpcFrameDecoder(maxRequestSize)`, so HBASE-15212's
256 MiB cap applied to it; the 2.6 rewrite of the Netty request decoding (HBASE-27185, 2.6.0 and 3.0.0-alpha-4) gave
it its own uncapped decoder. Unchanged on master, branch-3, branch-2 and branch-2.6 as of 2026-12-09.

**Tested.** HBase 2.6.7, one RegionServer, Kerberos (`hbase.security.authentication=kerberos`) + AccessController, every
capacity setting at its default, OpenJDK 8. The client held no principal, ticket or token.

**Impact, by heap.**

1. *Shipped default heap* (no `HBASE_HEAPSIZE`; JVM default ≈ 30 GiB on a 125 GiB machine, direct limit = heap): about
   1,270 connections that each stop inside a declared 2 GiB frame fill Netty's direct memory to the JVM limit
   (`OutOfDirectMemoryError`, ≈ 27 minutes from one client host). The RegionServer stays up, but **another authenticated
   user's** operations that need new direct memory fail for as long as the connections are held: Put of a 256 KiB cell
   and Put of a 5 MiB cell **0 %** success (3/3 runs). The same user's Get 1 KiB, Put 1 KiB, Scan 1 MiB and new
   connections with Get/Scan kept working (all 100 %, except Put 1 KiB at 105/112 in one run). Everything recovered when the attacker closed its connections. Same at
   heap 4 GiB / direct 4 GiB (3/3, ≈ 11 minutes).
2. *Small heap with a larger direct limit* (heap 2 GiB, `HBASE_OFFHEAPSIZE=8g`): **one** connection completing one
   2,147,483,632-byte frame → `OutOfMemoryError: Java heap space` on an RPC event-loop thread, and the shipped
   `-XX:OnOutOfMemoryError="kill -9 %p"` kills the RegionServer about 3 s later; all operations of all users on it fail
   (3/3; also at heap 3 GiB, 1/1). At heap 4 GiB the copy fits and the server survives, so this form needs RS heap
   ≤ 3 GiB and a direct limit above heap + 2 GiB.

Controls: the same 2 GiB sent as eight 256 MiB frames (0/3), and the same program with the SIMPLE auth byte (refused
at the preamble, 0/6), caused no error and no impact. The DIGEST byte behaves like GSSAPI (1/1). The HMaster uses the
same code (not tested).

**With HBase RPC TLS.** We repeated the small-heap form with RPC TLS enabled (`hbase.server.netty.tls.enabled=true`,
2.6.7, TLS 1.2, OpenSSL provider, Kerberos and AccessController still on). With the shipped
`hbase.server.netty.tls.supportplaintext=true`, a plaintext peer with no certificate and no Kerberos credential still
killed the RegionServer (3/3). With `supportplaintext=false` and the default client-auth mode (NEED), a peer without a
client certificate was refused during the TLS handshake (3/3), but a peer holding any client certificate signed by the
cluster's CA and no Kerberos credential still reached the pre-authentication SASL decoder and killed the RegionServer
3.7–4.0 s after sending one 2 GiB frame (3/3). The certificate is not used as an HBase identity before SASL. TLS client
authentication therefore narrows the attacker from any network peer to the holder of a trusted certificate, but does
not replace a size limit on the pre-authentication frame.

**Suggested fix (tested).** Bound the pre-authentication frame, e.g. by the existing request-size limit (or a much
smaller SASL-specific limit, since real tokens are a few KiB):

```diff
-        new LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4);
+        new LengthFieldBasedFrameDecoder(rpcServer.maxRequestSize, 0, 4, 0, 4);
```

With this change the 2 GiB declaration is refused as soon as the length is read (`TooLongFrameException`): 0/3 for the
heap form and 0/3 for the direct form (at 4 GiB), all other users' operations 100 %. Stalled frames *below* the cap
remain bounded only by the connection count; a timeout for unauthenticated connections would close that too (not
tested).

**Logging.** The audit line for a refused SASL frame prints the handler object instead of the client address
(`clientIP = this.toString()`,
[`NettyHBaseSaslRpcServerHandler.java#L90`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyHBaseSaslRpcServerHandler.java#L90)),
so an operator cannot tell from the logs where such connections come from.

**Related issues:** HBASE-15212 (request-size cap), HBASE-27185 (Netty decoder rewrite), HBASE-26708 (post-auth SASL
buffering). None reports the pre-authentication frame.

Attached: `sasl_preauth_frame_client.py` (reproduction script, Python 3 standard library), `README.txt` (how to run it
against a test cluster) and `suggested-fix-NettyRpcServerPreambleHandler.java.diff` (the patch above). If you consider this hardening rather than
a vulnerability under the HBase security model, I am happy to file it in JIRA instead; I can also coordinate on
disclosure timing.

Best regards,
JasonM
