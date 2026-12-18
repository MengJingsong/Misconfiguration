# cassandra U2 — stalled pre-STARTUP 16 MiB frames × unlimited connections kill the node; upstream fix not released  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner decision 2026-12-17 (O2):** sent from the owner's own university address and signed with the real name
  (replaces the pseudonym); plain-text version for pasting in [`outbox/`](outbox/README.md) (regenerate after edits).
  Pre-send re-check of issues and code done 2026-12-17 (`outbox/README.md`).

- **Owner review 2026-12-12 (O2): merged with B9 into this one email.** Body rewritten: U2 (stalled frame before
  `STARTUP`, fixed unreleased by 21755/21756) is the main part; B9 path (a) (frames after `STARTUP` → `AUTHENTICATE`,
  not covered by 21755; 5.0.9 run 1/1 with auth on at the automatic direct limit, `stage3b-client-trigger/B9.md`
  `HS-auto`, `PA-1`) replaces the earlier "by code only" gap paragraph; B9 path (b) (`OPTIONS` before `STARTUP`) is one
  sentence, since 21755 covers it. Client-cert TLS result added. Ask: release 5.0.10 as a security fix, backport to
  4.0/4.1, extend the small cap to every opcode until READY. Main results are the auth-on runs (n = 1 each); B9's
  aarch64 3/3 with control and connection-bound arm listed as repeatability. `cassandra-B9.md` is no longer sent on its
  own. 4.0/4.1: run 2026-12-12 on pc34 (`experiments/OOM-exp/cassandra/old-branches/README.md`, frozen design):
  4.1.12 REPRODUCED (path 1 3/3, path 2 1/1, control survived); 4.0.21 PARTIAL by the frozen rule (direct memory
  exhausted 3/3 + 1/1, node not killed because 4.0's JVMStabilityInspector does not escalate Netty's error).
  On the day of sending: re-check that 5.0.10 is still unreleased (else change the ask) and 21755/21756 fix versions.

- **2026-12-10, client-certificate TLS run (pc26, shipped heap, `require_client_auth: true`;
  `../../../experiments/OOM-exp/cassandra/client-cert-tls/README.md`):** a client holding a valid certificate but no role took the node down 3/3 (Netty direct OOM at ~83 s, k* = 830–833, new connections 0 %, kill -9). A client with no certificate is stopped at
  the TLS handshake 3/3. The report body's "not tested under client-certificate TLS" line should be replaced by this result.

- **Channel and address / JIRA project:** private email to `security@apache.org` (Cassandra `SECURITY.md`;
  `security-policies.md` §1). The case needs no credentials and holds with `PasswordAuthenticator` +
  `CassandraAuthorizer` on (run, 2/2), so under your 2026-12-10 rule it goes to security@, not to public JIRA.
  **Strong suggestion: do not send it on its own. Merge it into the B9 email (`cassandra-B9.md`), or send it as a
  follow-up in the same thread.** B9's run (b) ("`OPTIONS` frames with a large body sent before `STARTUP`") and its
  half-sent variant use the same holder (the pre-STARTUP `Envelope.Decoder` cumulation buffer) and the same escalation.
  The B9 draft does **not** cite CASSANDRA-21755 or CASSANDRA-21756. Both are now fixed on `cassandra-5.0`. Its fix
  idea "a v4 counterpart of the v5 pre-READY guard … a read timeout for a partially received frame" has partly
  landed upstream. B9's draft should be updated either way (see the open questions).
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`, `paper/upstream-report/README.md`,
  `security-policies.md`; `experiments/OOM-exp/cassandra/cases/_INDEX.md` (row "(U2, OC-21)"); case file
  `cases/native_transport_max_concurrent_connections--prelogin-frame-multiplicity/…prelogin-frame-multiplicity.md`
  (Summary, §2.5, §2.8, §3, §4); `stage3-jira-check/U2.md`; `stage3b-client-trigger/U2.md` (analysis and the 3-b
  confirm with auth on); 5.0.9 source in `systems/cassandra/source` (`build.xml` base.version 5.0.9; every 5.0.9 line
  cited below was checked there). **Upstream state checked live on 2026-12-10** (read-only): GitHub API and raw files
  for `apache/cassandra` (commit `5f11d4bd5c`, its diff, compare against branches and tags, `CHANGES.txt` of
  `cassandra-4.0/4.1/5.0/6.0/trunk`, `PipelineConfigurator.java` and `AuthenticationTimeoutHandler.java` at
  `cassandra-5.0` head, the 4.0.21/4.1.12 tags), and JIRA REST (CASSANDRA-21755, -21756, project versions).

### (a) Which upstream change fixes it, where it is, does it cover U2

| Question | Answer (evidence) |
|---|---|
| Fixing issue / commit | **CASSANDRA-21755** "NTR STARTUP options are retained and exposed … before authentication, with no sanitization or size limits". Resolved/Fixed 2026-11-18, fix versions **5.0.10, 6.0-alpha3** (JIRA REST). Commit **`5f11d4bd5c27b1b9c711efb43fc15dda6b643065`** "Harden client STARTUP options" (committed 2026-11-18). Stage 3-a says "committed 2026-10"; the commit and resolution dates are 2026-11-18. This is minor, but use 11-18. |
| The hunk that removes U2 | `PipelineConfigurator`: the initial handler now gets `new Envelope.Decoder(StartupMessage.maxEncodedSize())` ("applying that limit to every opcode, not just STARTUP, bounds what an unauthenticated connection can make the server buffer"). `Envelope.Decoder.decode` checks the declared length against that cap **before** it buffers the body, and then discards the body. Default cap = 9 + 2 + 64 × (2 + 256 + 2 + 1024) = **82,187 B**. It falls back to the 16 MiB frame size if any of the three `cassandra.startup_client_option.*` properties is set to −1. |
| Branches containing it | `cassandra-5.0` (head is 36 commits ahead of it, 0 behind), `cassandra-6.0` and `trunk` all contain it (GitHub compare). `CHANGES.txt`: listed under 5.0.10 on `cassandra-5.0`, under 6.0-alpha3 on `cassandra-6.0`, and on `trunk`. |
| Released? | **No.** Tag `cassandra-5.0.9` is 152 commits behind it. Newest tags: `cassandra-5.0.9`, `cassandra-6.0-alpha2`. JIRA versions 5.0.10 and 6.0-alpha3 have `released: false`. **No released version of any branch contains it.** |
| 4.0 / 4.1 | **Not fixed**: `cassandra-4.0` and `cassandra-4.1` are diverged from the commit and have no 21755 entry in `CHANGES.txt` (next versions 4.0.22 and 4.1.13 are unreleased). By code they are affected: 4.0.21 and 4.1.12 build the initial handler with an uncapped `new Envelope.Decoder()` (`PipelineConfigurator.java` L238 / L261), use a pooled direct child allocator, and route the error to `JVMStabilityInspector.inspectThrowable`, which forces a heap OOM. **Not run.** |
| Companion fix | **CASSANDRA-21756** "Adding authentication timeout". Stage 3-a (2026-11-24) recorded it as open; it is **now Resolved**, fix versions 5.0.10, 6.0-alpha3, 7.0. Commit `e8f7a79fdd` on `cassandra-5.0` (2026-11-26). It adds `native_transport_auth_timeout`, **default 15000 ms**: an `AuthenticationTimeoutHandler` in the initial pipeline closes any connection that is not READY after 15 s, "regardless of connection activity". It is also unreleased. **Update `stage3-jira-check/U2.md` and `stage3b-client-trigger/U2.md`, which say it is open.** |
| Does the fix fully cover U2? | **Yes for U2's trigger** (a stalled frame before STARTUP): with 21755 the buffer is ≤ 82,187 B per connection, and with 21756 a connection lasts at most 15 s. At 82 KiB × 15 s the direct limit is out of reach. **No for the class (by code, not run).** After STARTUP, a v4 connection that has not authenticated runs the legacy pipeline, and its decoder (`newEnvelopeDecoder()` = `new Envelope.Decoder(maxFrameSize, StartupMessage.maxEncodedSize())`) caps only STARTUP. Any other opcode (for example `AUTH_RESPONSE`) may still declare up to 16 MiB and be buffered before any check (in 5.0.9 too: B9 run (a) did exactly this with auth on). On the 5.0 branch, the 15 s auth timeout bounds how long each such frame is held. To keep the limit full, a client then needs ≈ D / 15 s of upload bandwidth: ≈ 1.1 Gbit/s at a 2 GiB direct limit, ≈ 8.9 Gbit/s at 15,872 MiB. That is my arithmetic, not a measurement. The fix that would close the class is to apply the small cap to every opcode until the connection is READY, as v5 does for multi-frame messages. |

### (b) Security settings on

**Confirmed by a run, not only by code** (`stage3b-client-trigger/U2.md`, "3-b confirm"). Settings:
`authenticator: PasswordAuthenticator` and `authorizer: CassandraAuthorizer`. Everything else was shipped, including
`AllowAllNetworkAuthorizer` and client encryption off. The attacker had no role and never sent STARTUP.

- T-B-1 (4 GiB heap / 2 GiB direct): k* = 106, OODME +10.6 s, `kill -9` rc 137.
- T-A-1 (automatic budget, 31,744 / 15,872 MiB): k* = 911, OODME +91.1 s, killed 357 s later after a 13.1 GB dump.
- Each run is n = 1 and matches stage 2.
- Controls C-2 (50 frames, 60 s) and C-1 (120 s) survived.
- A `victim` login role was unaffected until the OODME, then got 0–0.1 %.
- Not tested: client TLS with `require_client_auth` (by code, it stops the client before any frame), and an attacker on a
  separate host.

→ It needs no credentials with security on, so it goes to the security@ channel (your rule), not to JIRA.

### Vetting table

| Criterion | Finding |
|---|---|
| V. Verdict | **True positive**, `verified-OOM · deployment` (case §4). V1: AT1–3 3/3 (k* 927), AU1 1/1 uninstrumented, BT1–3 3/3 (106), M1 1/1 (447). V2: AC1–3 3/3 (448 frames), AX1 1/1. V4: AI1–3 3/3. V5–V7 met (case §4 table). |
| N → Fix status (replaces "new") | `known-fixed (not in release) (partial)`: CASSANDRA-21755 / `5f11d4bd5c` (+ CASSANDRA-21756 / `e8f7a79fdd`). On `cassandra-5.0` (5.0.10), `cassandra-6.0` (6.0-alpha3) and `trunk`. **In no released version; not on 4.0/4.1.** Covers U2's exact trigger; does not cover the post-STARTUP pre-auth v4 frame (by code). 21755 reports the heap-held options map, not direct memory, and no OOM or node kill. The kill is the part the public issue lacks. |
| P. Privilege | **Pre-auth, no credentials**, alone, one source address. Confirmed 2/2 with `PasswordAuthenticator` + `CassandraAuthorizer` (3-b confirm). |
| D. Documented bound | **None.** `conf/cassandra.yaml` L1046–1052: "The maximum number of concurrent client connections. The default is -1, which means unlimited." (and `_per_ip`). L1040–1044: the 16 MiB frame size limits one frame only. L1059–1067: "Idle connection timeouts are disabled by default." Nothing says that frames × connections are held in direct memory before authentication. This is an unprotected-configuration case, not a broken bound. |
| F. Fix | Tested: `native_transport_max_concurrent_connections: 512` removed the endpoint 3/3 (511 held, 609 refused). The cost: new legitimate connections were refused for up to 115 s while the limit was full. That shows the cause, not a safe default: at 2 GiB direct, 512 would not be enough (k* = 106). Upstream's fix (cap before STARTUP plus the auth timeout) is the better fix and is the one to ask for. |
| H. Heap | Fails at the **shipped automatic budget** (`cassandra-env.sh` on a ≥ 64 GiB host: 31,744 MiB heap / 15,872 MiB direct), 4/4 stage 2 + 1/1 auth on. Also 2 GiB direct 3/3 (+1/1 auth on) and 8 GiB direct 1/1. |
| B. By-design risk | **Low** on substance: upstream already fixed it, and the 21755 commit names this exact holder. The real risk is **"already public / already fixed, wait for 5.0.10"**: 21755's public discussion states the pre-auth 16 MiB × connections shape, so the team may not treat it as a new security report. What may move them is the node kill (not in 21755), the 4.0/4.1 branches, and the post-STARTUP gap. |

**Verdict: RECOMMEND**, but only **merged with B9 into one security@ thread**, not as a separate first-wave
report. The evidence is strong (run with auth on, no credentials, shipped budget) and the ask is cheap and concrete
(release 5.0.10 as a security fix, backport to 4.0/4.1, close the post-STARTUP gap). It adds **nothing to W3**: it is
not a new defect, so a reply confirms severity, not novelty, and the paper should count it as `known-fixed`. If you do
not merge, it is **SECOND WAVE**: 5.0.10 may simply ship first.

- **Claims to double-check before sending:**
  - Upstream state (commit containment, `CHANGES.txt`, JIRA versions unreleased, 21756 resolved, auth-timeout default
    15000 ms) was read on **2026-12-10**. Re-check on the day you send: if 5.0.10 is out, change the ask to "please
    announce / backport to 4.0 and 4.1".
  - The 4.0/4.1 claim and the post-STARTUP gap are **by code only, not run**, and the email says so. If you want to
    claim the gap firmly, a short run against a `cassandra-5.0` head build (STARTUP, then a stalled 16 MiB
    `AUTH_RESPONSE` header) would settle it.
  - Run numbers: auth-on runs from `stage3b-client-trigger/U2.md` (Runs table). The other numbers are from case file
    §3 and §4. The machine descriptions are generic: the auth-on node was 40-core x86_64, 125 GiB RAM, OpenJDK 11; the
    stage-2 node was 32-core x86_64, 125 GiB, OpenJDK 11.
  - Permalinks: line numbers checked in the local 5.0.9 tree. Spot-check on GitHub at `cassandra-5.0.9`.
- **Open questions for the owner:**
  - Merge into B9 or send separately? If you merge: add 21755/21756 to B9's "Related public issues", and state that
    B9's pre-STARTUP path (b) is fixed on the 5.0 branch but its post-STARTUP path (a) is not.
  - Framing: you asked for "the fix … is not in any 5.0.x release; please backport". Strictly, 21755 **is** already
    on the `cassandra-5.0` branch (for 5.0.10); it is just unreleased. So the email asks to *release* it (5.0.10) as a
    security fix and to *backport* it to 4.0/4.1. OK?
  - The stage 3-a / 3-b files are outdated on CASSANDRA-21756 (now fixed, 5.0.10). They are not changed here (I write
    only this file). Someone should update them and the `_INDEX.md` row text.
  - Sending account (double-blind, README §4).
- **Attachments to prepare:** prepared 2026-12-10, shared with B9, in [`attachments/cassandra-B9-U2/`](attachments/cassandra-B9-U2/): scrubbed `prelogin_stall_client.py`, optional `v4_preauth_probe.py`, plus B9's client, and `README.txt` (step 3 has the command); `SCRUB-NOTES.md` there is **not** to be attached. Report body renamed to match (2026-12-10).

---

**To:** security@apache.org
**Subject:** Apache Cassandra: unauthenticated clients can kill a node with stalled native-protocol v4 frames; CASSANDRA-21755/21756 fixes unreleased, not on 4.0/4.1, and not covering frames after STARTUP

Hello Cassandra security team,

CASSANDRA-21755 notes that an unauthenticated client can make a node buffer up to 16 MiB per connection, for any number
of connections. Its fix (`5f11d4bd5c`) and the authentication timeout of CASSANDRA-21756 (`e8f7a79fdd`) are on
`cassandra-5.0` for 5.0.10 and on 6.0/trunk, but neither is in any released version, and neither is on `cassandra-4.0` or
`cassandra-4.1`. I measured what the public issue does not state: on 5.0.9 this kills the node, with
`PasswordAuthenticator` and `CassandraAuthorizer` on, and also with client-certificate TLS for a client that holds a
certificate but no role. I also found a second path, after `STARTUP`, that the 21755 cap does not cover.

I would like to ask you to consider:

1. releasing these fixes (5.0.10) as a security fix;
2. backporting them to 4.0 and 4.1;
3. extending the small pre-authentication frame cap to every opcode until the connection is READY (path 2 below).

**Common mechanism (5.0.9, every capacity setting at its shipped default).** On protocol v4, a request frame of up to
`native_transport_max_frame_size` (16 MiB) is accumulated whole in Netty's pooled direct memory before Cassandra looks
at it: before authentication, before the connection-stage check, and before `native_transport_max_request_data_in_flight`
is charged. Connections are unlimited and there is no idle timeout by default, so a client that sends a frame minus its
last byte holds about 16 MiB of direct memory per connection for as long as it wants. At Netty's direct limit, the
`OutOfDirectMemoryError` reaches `JVMStabilityInspector`, which forces a heap OOM, and the shipped `kill -9 %p` ends the JVM.

**Path 1: stalled frame before `STARTUP`** (what 21755 / 21756 fix on the 5.0 branch)

A client with no role opens connections to the native port. On each one it sends a v4 header declaring a ≈ 16 MiB body,
then all but the last byte, and never sends `STARTUP`.

- Auth on (40-core x86_64, OpenJDK 11): 106 connections at 4 GiB heap / 2 GiB direct (10.6 s), 911 at the automatic
  budget (31,744 / 15,872 MiB, 91 s). The node was killed in both runs. A logged-in role on the same node was served
  normally until the error, then got nothing.
- Client-certificate TLS (`client_encryption_options.enabled: true`, `require_client_auth: true`, same authenticator
  and authorizer, automatic budget): a client with a valid certificate and no role killed the node in 3/3 runs
  (Netty direct OOM at about 83 s, 830–833 connections; new connections 0 % from then on). A client without a
  certificate was refused at the TLS handshake in 3/3 runs.
- Shipped `AllowAllAuthenticator`: 927 connections at the automatic budget, killed 4/4; 106 at 2 GiB direct, 3/3.
  Control: 448 held frames survived 3/3. `native_transport_max_concurrent_connections: 512` prevented the failure 3/3.

A large `OPTIONS` frame sent before `STARTUP` is read whole and answered in the same way (run with auth on, 1/1); it is
covered by the same fix.

**Path 2: stalled frame after `STARTUP` → `AUTHENTICATE`** (not covered by the 21755 cap)

After `STARTUP`, an unauthenticated v4 connection runs the legacy pipeline, whose decoder caps only `STARTUP`. Any
other opcode (I used `EXECUTE`) may declare up to 16 MiB and is buffered whole before the stage check refuses it
("Unexpected message EXECUTE, expecting SASL_RESPONSE").

- Auth on, automatic direct limit (15,872 MiB, 40-core x86_64, 125 GiB RAM): about 1,000 connections from 138 source
  addresses each completed `STARTUP` → `AUTHENTICATE`, sent an ≈ 15 MiB `EXECUTE` frame minus its last byte, and stayed
  silent. Netty's counter was full (`used: 16642998272, max: 16642998272`) 6.24 s after the start and the JVM was
  killed at 8.98 s (1/1). A separate check held 8 such frames for 60 s: the server kept the connections and the
  memory (about 160 MiB) the whole time.
- Auth on, burst (heap 4 GiB, direct 1,280 MiB): 128 connections each sent one complete ≈ 15 MiB `EXECUTE` frame at
  the same moment; direct OOM after 0.65 s, JVM killed at 2.87 s (1/1).
- Repeatability (8-core aarch64, shipped `AllowAllAuthenticator`, heap 4 GiB, direct 1,280 MiB, 128 connections ×
  one 15 MiB request): killed **3/3**; the in-flight counter held only 75–180 MiB of its 409.6 MiB limit and no
  connection had been paused. Control (same frames over 32 connections) survived 3/3; the same 128 requests over 8
  connections survived 3/3 with all requests completed.
- A legitimate role on its own table (20 operations/s) had 99–100 % success before each run, 8–62 % during, and 0 %
  after the kill until an operator restart.

On the 5.0 branch head (by reading, not run), the 15 s authentication timeout of 21756 limits how long each such
frame is held, but about 1 Gbit/s (2 GiB direct) to 9 Gbit/s (15.5 GiB) of client upload could keep the limit full.
Applying the small cap to every opcode until the connection is READY, as protocol v5 already does for multi-frame
messages ([`CQLMessageHandler.java#L537-L548`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CQLMessageHandler.java#L537-L548)),
would close it.

**Affected versions.** Tested: 5.0.9, 4.1.12 and 4.0.21 (official binaries, unmodified, shipped settings plus
`PasswordAuthenticator` and `CassandraAuthorizer`, automatic budget: 8 GiB heap / 7,987 MiB direct on 4.x).
- 4.1.12 (Java 11): both paths reproduce. The node logs the same Netty `OutOfDirectMemoryError` and is killed by the
  shipped `kill -9` (path 1: 3/3, at about 42 s with 418 connections; path 2: 1/1, after about 1 s). A matched
  control holding 50 frames survived.
- 4.0.21 (Java 8): the same traffic exhausts Netty's direct memory in the same way (path 1: 3/3 at about 42 s with
  418 connections; path 2: 1/1), but 4.0's `JVMStabilityInspector` does not escalate Netty's error, so the node keeps
  running with all of its direct memory held by unauthenticated connections and its log flooded with errors.

**Root cause (5.0.9):**
- uncapped initial decoder: [`PipelineConfigurator.java#L265`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L265);
  legacy pipeline after `STARTUP`: [`PipelineConfigurator.java#L391`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L391);
- whole body accumulated before any check: [`Envelope.java#L428-L442`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Envelope.java#L428-L442);
  pooled direct allocator: [`CBUtil.java#L60`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CBUtil.java#L60);
- stage check only after decode: [`ServerConnection.java#L61-L83`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/ServerConnection.java#L61-L83),
  in-flight limit charged after decode: [`PreV5Handlers.java#L82-L88`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PreV5Handlers.java#L82-L88);
- escalation: [`PreV5Handlers.java#L368`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PreV5Handlers.java#L368),
  [`JVMStabilityInspector.java#L193-L206`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/JVMStabilityInspector.java#L193-L206);
- no connection limit or idle timeout by default: [`Config.java#L289-L290`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/Config.java#L289-L290),
  [`Config.java#L139`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/Config.java#L139).

**Reproduction.** Scripts attached (Python standard library only): `prelogin_stall_client.py` (path 1),
`v4_frames_client.py` with `cql_v4.py` (path 2, and the `OPTIONS` variant), optional `v4_preauth_probe.py`;
`README.txt` has the commands.

**Related:** CASSANDRA-21755, CASSANDRA-21756 (above); CASSANDRA-15013 (v4 in-flight limit, charged after decode);
CASSANDRA-20052 (v5 message size; v4 is a different path); CASSANDRA-8086 (connection limit, off by default);
CASSANDRA-12034 (direct OOM escalated by design).

Thank you. Please let me know if you need more detail or the run logs.

Best regards,
Jingsong Meng
The Ohio State University
