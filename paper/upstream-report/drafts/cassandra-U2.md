# cassandra U2 — stalled pre-STARTUP 16 MiB frames × unlimited connections kill the node; upstream fix not released  (DRAFT, not sent)

## Notes for the owner (not part of the report)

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
**Subject:** Apache Cassandra: unauthenticated stalled frames kill a node in all released versions; CASSANDRA-21755/21756 fixes unreleased and not on 4.0/4.1

Hello Cassandra security team,

CASSANDRA-21755 notes that an unauthenticated client can make a node buffer up to 16 MiB per connection, for any number
of connections. Its fix (`5f11d4bd5c`) and the authentication timeout of CASSANDRA-21756 (`e8f7a79fdd`) are on
`cassandra-5.0` for 5.0.10 and on 6.0/trunk, but neither is in any released version, and neither is on `cassandra-4.0` or
`cassandra-4.1`. I measured what the public issue does not state: on 5.0.9 this kills the node. Please consider releasing
these fixes as a security fix and backporting them to 4.0 and 4.1.

**Trigger (5.0.9, every capacity setting at its shipped default, `PasswordAuthenticator` + `CassandraAuthorizer` on).**
A client with no role opens connections to the native port. On each one it sends a v4 header declaring a ≈ 16 MiB body,
then all but the last byte, and never sends `STARTUP`. Each connection pins one 16 MiB chunk of Netty pooled direct
memory that no Cassandra counter charges. By default there is no connection limit and no idle timeout. At Netty's direct
limit, the `OutOfDirectMemoryError` reaches `JVMStabilityInspector`, which forces a heap OOM, and the shipped
`kill -9 %p` ends the JVM.

**Results** (single node, one source address):
- Auth on (40-core x86_64, OpenJDK 11): 106 connections at 4 GiB heap / 2 GiB direct (10.6 s), 911 at the automatic
  budget (31,744 / 15,872 MiB, 91 s). The node was killed in both runs. A logged-in role on the same node was served
  normally until the error, then got nothing.
- Shipped `AllowAllAuthenticator`: 927 connections at the automatic budget, killed 4/4; 106 at 2 GiB direct, 3/3.
  Control: 448 held frames survived 3/3. `native_transport_max_concurrent_connections: 512` prevented the failure 3/3.

**Root cause (5.0.9):**
[`PipelineConfigurator.java#L265`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L265)
(uncapped initial decoder),
[`Envelope.java#L441`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Envelope.java#L441),
[`CBUtil.java#L60`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CBUtil.java#L60),
[`PreV5Handlers.java#L368`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PreV5Handlers.java#L368),
[`Config.java#L289-L290`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/Config.java#L289-L290).

**Coverage of the fix** (by reading, not tested). On the 5.0 branch head, the initial decoder refuses any pre-`STARTUP`
envelope above `StartupMessage.maxEncodedSize()` (82,187 B by default) before buffering it, so this trigger is
closed. One gap remains: after `STARTUP`, the legacy v4 decoder caps only `STARTUP`, so an unauthenticated client can
still declare a 16 MiB frame (e.g. `AUTH_RESPONSE`) and stall it. The 15 s auth timeout limits how long each frame is
held, but about 1 Gbit/s (2 GiB direct) to 9 Gbit/s (15.5 GiB) of client upload could keep the limit full. Applying the
small cap to every opcode until the connection is READY would close this gap. 4.0.21 and 4.1.12 have the same uncapped
initial decoder and the same escalation (by code).

A reproduction script is attached (`prelogin_stall_client.py`, Python standard library).

**Related:** CASSANDRA-8086 (connection limit, off by default); CASSANDRA-12034 (direct OOM escalated by design).

Thank you.
