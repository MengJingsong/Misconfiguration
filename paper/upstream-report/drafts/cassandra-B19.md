# Cassandra B19 — v3/v4 LZ4 body: declared length allocated before any check  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address:** private email to `security@apache.org` (Cassandra's SECURITY.md), per the 2026-12-10 owner
  exception in `paper/upstream-report/README.md` (B19 goes privately and cites CASSANDRA-14997; no comment on the
  public issue).
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`; `paper/upstream-report/README.md` (§2, §3);
  `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/cassandra/cases/_INDEX.md` (B19 row);
  `experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/…md`
  (§1.4, §2.1, §2.8, §3.1, §3.3, §3.4, §3.7, §4) and its `harness/b19-diagnostic.patch`;
  `experiments/OOM-exp/cassandra/stage3-jira-check/B19.md`; `experiments/OOM-exp/cassandra/stage3b-client-trigger/B19.md`
  (incl. the "3-b confirm" section) and `stage3b-client-trigger/logs/B19/` (`summary.txt`, `T2-AUTH-r1/outcome.txt`,
  `V-yaml.diff`); source `systems/cassandra/source` (`build.xml:36` base.version 5.0.9). Every permalink line was
  checked there.
- **Disagreement between files (please resolve before sending):** the task brief and `security-policies.md` §2 ("B19
  pre-auth by code with that arm described") say the pre-auth claim with authentication on is argued by code only.
  That is **out of date**: `stage3b-client-trigger/B19.md` "3-b confirm (…, 2026-11-23)" records **one run (1/1)**
  with `PasswordAuthenticator` + `CassandraAuthorizer` in which a client that never authenticated killed the node with
  one 22-byte frame; the logs exist (`stage3b-client-trigger/logs/B19/T2-AUTH-r1/outcome.txt`: `auth=on | OOM
  [java.lang.OutOfMemoryError: Java heap space]`, `STARTUP -> AUTHENTICATE … (left unanswered: no credentials)`). The
  draft states what was run (1/1 with auth on; 3/3 with the shipped authenticator) and what is argued by code only
  (multi-node repetition, the VM-limit variant under auth, v3, client TLS). `security-policies.md` §2 row 2–4 should be
  corrected to say B19 was confirmed 1/1.
- **Claims to double-check before sending:**
  - 3/3 heap OOM in 0.3–0.4 s from one 22-byte frame, declared length 2,040,109,465, 2 GiB heap, live heap 78–84 MiB
    — case file §3.3 (T2_r1–r3), §3.7.
  - Control 0/3: 50 frames declaring 64 MiB, fresh connection each, node alive — case file §3.3 (C2_r1–r3).
  - Intervention 0/3 OOM with normal queries served; also refused valid 32 MiB bodies — case file §3.3 (I2 rows and
    the paragraph below the table), `harness/b19-diagnostic.patch`.
  - Auth-on run: 1/1, AUTHENTICATE left unanswered, OOM thread `Compressor.java:184` ← `Envelope$Decompressor.decode:539`,
    heap dump safepoint 0.45 s after the frame, JVM gone 2.26 s after the frame, tenant 0 % ok afterwards, no
    `system.log`/`debug.log` line — `stage3b-client-trigger/B19.md` "3-b confirm", Run table and "Operator visibility".
  - VM-limit variant (declared 2^31−1 at a 15,872 MiB heap → `Requested array size exceeds VM limit`, killed 0.3 s
    after the frame, 1 run, shipped authenticator) — case file §3.4 (S_vm). Not re-run with auth on.
  - Test node: aarch64, 8 cores, 62 GiB RAM, OpenJDK 11.0.33, G1 — case file §3.1; 3-b confirm "Setup".
  - Capacity settings all at shipped defaults; only environment keys (addresses, directories, cluster name) and, in
    the confirm, the three auth lines changed — case file §2.3, §3.7 V6; `logs/B19/T2-AUTH-r1/V-yaml.diff`.
  - CASSANDRA-14997 title, Open/unresolved since 2019-01-24, uncommitted 2019 patch whose author noted
    `Integer.MAX_VALUE` would still tip the node over — `stage3-jira-check/B19.md`. **Please re-read the issue page
    before sending** to confirm that it indeed does not mention pre-authentication reachability (the draft says "as
    far as we can see"), and that its status is unchanged.
  - Related issues 15556, 20052, 15299/13304 — `stage3-jira-check/B19.md` table.
- **Open questions for the owner:**
  - The heap was set to 2 GiB (the study's budget), not the shipped auto-sized heap. The draft says so, and cites the
    one VM-limit run at 15.5 GiB to show larger heaps do not help. OK, or drop the VM-limit sentence (it is one run,
    and not under auth)?
  - Cassandra's security model assumes its strongest settings. Client-to-node TLS (`client_encryption_options`) was
    **not** enabled in any run; with `require_client_auth: true` an attacker would need a client certificate. The
    draft states this as a limit. Should it be run before sending (cheap: one frame)?
  - Condition T (valid LZ4 bodies charged at their compressed size, U/K ≈ 287; `new`, needs a logged-in data role per
    3-b) is left out of the body except one sentence under the fix suggestion. Report T separately (public JIRA, it
    needs credentials), or mention it here?
  - Only protocol v4 and LZ4 were run; v3 and Snappy are code reading (`_INDEX.md` title says v3/v4; Snappy not
    covered by the case). The draft says "v3 by code".
  - Only 5.0.9 was checked; the draft does not claim 4.0/4.1/trunk. Check trunk/4.x `Compressor.java` before sending
    if you want to list more affected versions.
  - The OOM-to-kill step relies on the shipped `-XX:OnOutOfMemoryError=kill -9 %p`; fine to state as shipped behaviour.
  - Anonymity: the attachment scripts carry identifying text (see below). No names, hosts or paths in the body.
- **Attachments to prepare (private report only):** from
  `experiments/OOM-exp/cassandra/stage3b-client-trigger/logs/B19/harness/`: `B19AuthClient.java` (raw protocol-v4
  client; the `bogus <L>` mode without `-Duser/-Dpass` is the pre-auth trigger; needs `lz4-java` from the
  distribution's `lib/`). Optionally `B19Victim.java` (tenant load) and the case's
  `harness/b19-diagnostic.patch` (only the `Compressor.java` hunk is the suggested fix; drop the `PreV5Handlers.java`
  hunk or keep it labelled as diagnostic). **Scrub before attaching:** the header comment of `B19AuthClient.java`
  names the test host (`ms0625`), "3-b confirm", "stage-2" and the case ID; `-Dhost` default `127.0.0.19`; the patch
  carries "B19" in its identifiers and message; `ctl.sh`/`run.sh` contain node paths and user names, do not attach
  them.

---

**To:** security@apache.org
**Subject:** Apache Cassandra: unauthenticated client can exhaust the heap with one compressed v4 frame (LZ4 declared length, cf. CASSANDRA-14997)

Hello,

We would like to report privately an out-of-memory issue in Apache Cassandra's native protocol (CQL) server. It is
already tracked in public as CASSANDRA-14997, but we believe that issue understates its reach: the allocation happens
before authentication, so with `PasswordAuthenticator` and `CassandraAuthorizer` enabled a client without any
credentials can still kill a node with a single 22-byte frame. We have not published anything about it.

**Summary**

On a protocol v4 (and, by code, v3) connection that requested `COMPRESSION: lz4` in STARTUP,
`LZ4Compressor.decompress` reads the uncompressed length from the first 4 bytes of the client's frame body and calls
`CBUtil.allocator.heapBuffer(uncompressedLength)` before any validation. The frame-size limit
(`native_transport_max_frame_size`) and the in-flight limits only see the compressed length, and the decompressor
runs before authentication is checked. One frame with a 13-byte body declaring an uncompressed length of
~1.9 GiB makes the node throw `OutOfMemoryError: Java heap space`, and the shipped `-XX:OnOutOfMemoryError="kill -9 %p"`
then kills it.

**Affected version**

Tested: 5.0.9. Every capacity setting (`native_transport_max_frame_size`, `native_transport_max_request_data_in_flight`,
`…_per_ip`, connection limits, rate limiting) was at its shipped default; only addresses, directories and, for the
authentication run, the authenticator/authorizer were changed. We did not check other branches; CASSANDRA-14997 has
been open since January 2019, so older releases are probably affected too. Protocol v5 is not affected (per-frame
compression, no client-declared whole-message length).

**Who can trigger it, with authentication on**

Anyone who can reach the native transport port. With `authenticator: PasswordAuthenticator` and
`authorizer: CassandraAuthorizer`, the server answers a STARTUP carrying `COMPRESSION: lz4` with AUTHENTICATE, but it
has already set the connection's compressor
([StartupMessage.java#L88-L103](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/messages/StartupMessage.java#L88-L103),
then [#L123-L124](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/messages/StartupMessage.java#L123-L124)).
The next compressed frame is decompressed in the Netty pipeline
([Envelope.java#L539](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Envelope.java#L539))
before the message is decoded and before the connection-stage check that rejects requests on an unauthenticated
connection ([Dispatcher.java#L412](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Dispatcher.java#L412)).
No role, password, schema or data is needed.

What we ran and what is argued from the code:

- Run, shipped authenticator (`AllowAllAuthenticator`): 3 of 3 runs.
- Run, `PasswordAuthenticator` + `CassandraAuthorizer`: 1 of 1 run. The attacker connection received AUTHENTICATE and
  never answered it; a separate, legitimate role with its own keyspace was serving 40 requests/s at the time. We
  confirmed beforehand that authentication was enforced (a QUERY without login, including a small valid
  LZ4-compressed one, was refused with "Unexpected message QUERY, expecting SASL_RESPONSE").
- Argued by code, not run: that the same frame kills every node of a multi-node cluster (we ran a single node); the
  v3 path (shares the pre-v5 pipeline); the variant at large heaps under authentication (below).
- Not tested: client-to-node TLS. With `client_encryption_options` requiring client certificates, an attacker would
  first need a valid certificate; without client-certificate authentication we expect no difference, but did not run it.

**Impact**

Availability. The node the client connects to dies within about half a second of the frame; all its client
connections drop and it stays down until an operator restarts it, and the frame can be re-sent at once. In the
authenticated run, the legitimate role went from 100 % successful requests to 0 % within about 1.1 s of the frame.
Nothing about the frame, the connection or the OOM is written to `system.log` or `debug.log`; only the JVM's stdout
banner and the heap dump show it, and no authenticated identity exists for the connection.

A larger heap does not avoid it: in one diagnostic run (shipped authenticator) at a 15.5 GiB heap, one frame declaring
2^31−1 bytes produced `OutOfMemoryError: Requested array size exceeds VM limit`, which the shipped
`OnOutOfMemoryError` handler also turns into `kill -9`, 0.3 s after the frame.

**Reproduction**

Test node: an 8-core aarch64 Linux node with 62 GiB RAM, OpenJDK 11.0.33 (G1), a single Cassandra 5.0.9 node with
the heap set to 2 GiB (`-Xmx2048M`), shipped JVM options otherwise (including `HeapDumpOnOutOfMemoryError` and
`OnOutOfMemoryError=kill -9 %p`), client on the same host.

1. Open a TCP connection to port 9042 and send a protocol v4 STARTUP with `{CQL_VERSION: 3.0.0, COMPRESSION: lz4}`.
   With `PasswordAuthenticator`, the server answers AUTHENTICATE; do not answer it.
2. Send one v4 frame with the COMPRESSED flag set (opcode QUERY) whose 13-byte body starts with a 4-byte big-endian
   length of 2,040,109,465 followed by 9 zero bytes (22 bytes on the wire).
3. The node throws `java.lang.OutOfMemoryError: Java heap space` with the allocating thread in
   `Compressor$LZ4Compressor.decompress` (`Compressor.java:184`) ← `Envelope$Decompressor.decode` (`Envelope.java:539`),
   writes a heap dump and is killed. Results: 3/3 at the shipped authenticator (0.3–0.4 s from the frame to the OOM;
   live heap 78–84 MiB, i.e. the single requested array is the cause), 1/1 with authentication on (heap-dump
   safepoint 0.45 s after the frame).

Control: 50 frames declaring 64 MiB each, on fresh connections 200 ms apart, are each rejected with
`LZ4Exception: Malformed input` after a transient allocation, and the node stays up (3/3). So the failure is the size of
the single client-declared allocation, not frame volume.

A reproduction client is attached (`B19AuthClient.java`, a raw protocol-v4 client; the `bogus <L>` mode without
credentials sends the frame above). Please keep it private until a fix is released.

**Root cause** (links at `cassandra-5.0.9`)

- The declared length is read from the client's body and allocated with no bound:
  [Compressor.java#L175-L184](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Compressor.java#L175-L184)
  (`heapBuffer(uncompressedLength)` at
  [#L184](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Compressor.java#L184)).
  The mismatch check after decompression
  ([#L188-L190](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Compressor.java#L188-L190))
  comes too late.
- The frame-size cap applies to the compressed body only:
  [Envelope.java#L429](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Envelope.java#L429)
  (`MAX_TOTAL_LENGTH` = `native_transport_max_frame_size`,
  [#L197](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Envelope.java#L197)).
- The decompressor is installed in the legacy (v3/v4) pipeline after STARTUP and runs on every compressed frame once
  a compressor is set, ahead of the message decoder, the in-flight charge and the authentication-stage check:
  [PipelineConfigurator.java#L392](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L392),
  [Envelope.java#L516-L541](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Envelope.java#L516-L541),
  [PreV5Handlers.java#L153](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PreV5Handlers.java#L153),
  [Dispatcher.java#L412](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Dispatcher.java#L412).

**Suggested fix (tested)**

Validate the declared length before allocating, e.g. in `LZ4Compressor.decompress`, right after reading it:

```java
if (uncompressedLength < 0 || uncompressedLength > DatabaseDescriptor.getNativeTransportMaxFrameSize())
{
    compressed.release();
    throw new ProtocolException("declared uncompressed length " + uncompressedLength + " exceeds native_transport_max_frame_size");
}
```

With this check the same frame was refused with a `ProtocolException` and the node stayed up (3/3); normal queries
were still served. Note that it also refuses valid compressed requests whose decompressed body exceeds
`native_transport_max_frame_size` (we saw this with a valid 32 MiB body), so you may prefer a separate bound, or
reserving the declared length against the in-flight limits before allocating. A related observation, which we can
report separately: the in-flight limits charge the compressed size of a v3/v4 body while its decompressed buffer is
held until the response is written; a check before the allocation would also be the place to charge the decompressed
size. Not tested: refusing compressed frames until the connection has authenticated would also remove the
pre-authentication exposure, independently of the bound.

**Related public issues**

- CASSANDRA-14997 "OOM or segmentation fault tipping node over on erroneous uncompressed lengths" (Open since
  2019-01-24): the same allocation and the same trigger. It describes the input as an erroneous length set by a client
  using compression; as far as we can see it does not note that the path is reached before authentication, so that
  enabling authentication does not protect a node, and that one 22-byte frame is enough. Its 2019 patch was never
  committed, and its author noted it would not cover `Integer.MAX_VALUE`. We have not commented on it publicly.
- CASSANDRA-15556 (fixed in 4.0): JVM crash on corrupted LZ4 streams; does not bound the allocation size.
- CASSANDRA-20052 (fixed in 4.1.8 / 5.0.3): limits message size on protocol v5 only; the v3/v4 LZ4 path is unchanged.

We are happy to provide more detail or test a patch.

Regards,
