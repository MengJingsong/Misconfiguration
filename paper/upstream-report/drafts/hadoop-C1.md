# Hadoop C1 — NameNode IPC reader buffers × stalled connections  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner decision 2026-12-17 (O2):** sent from the owner's own university address and signed with the real name
  (replaces the pseudonym); plain-text version for pasting in [`outbox/`](outbox/README.md) (regenerate after edits).
  Pre-send re-check of issues and code done 2026-12-17 (`outbox/README.md`).

- **Owner review 2026-12-12 (O2):** the Kerberos arm was then also run at the shipped heap (2026-12-12, pc72,
  `experiments/OOM-exp/hadoop/kerberos/C1-shipped/`: 3/3, k = 201–206, exit 1; NONE control refused 32/32), and the
  body says so; the mitigation diff is now attached and named in the body. Open questions
  below settled as suggested: HADOOP-9441 / 9676 framing confirmed; both machines described generically; RM result
  kept (simple only); incident material not added; no disclosure date proposed. On the day of sending: re-check trunk,
  HADOOP-19922 (open PR?) and HADOOP-9441 (still open?).

- **Channel and address:** private security report, email to `security@hadoop.apache.org` (`security-policies.md` §1;
  owner exception of 2026-12-10 in `README.md` §2). Not public JIRA.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`; `paper/upstream-report/README.md` §2–§3;
  `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/hadoop/cases/_INDEX.md` (C1 row);
  `experiments/OOM-exp/hadoop/cases/ipc.maximum.data.length--stalled-frame-per-connection/ipc.maximum.data.length--stalled-frame-per-connection.md`
  (design §2, runs §3, conclusion §4) and its `harness/` (`ipc_stalled_frames.py`, `i2/server-i2.diff`);
  `experiments/OOM-exp/hadoop/kerberos/C1/RESULTS.md` (+ `DESIGN.md` §2 for the Kerberos configuration list);
  `experiments/OOM-exp/hadoop/stage3-jira-check/C1.md`; `experiments/OOM-exp/hadoop/stage3-jira-check/C1-incidents.md`;
  `experiments/OOM-exp/hadoop/stage3b-client-trigger/C1.md`; source `systems/hadoop/source` (pom version 3.4.2), every
  cited line re-read there.
- **Claims to double-check before sending:**
  - Kerberos result: 3/3, k = 15 at 2 GiB, exit status 1, no NameNode byte and no audit line on any of the client's
    connections, victim 0/8 after; negative check NONE refused 32/32 with no buffer — `kerberos/C1/RESULTS.md`
    "Verdict" and "Per-run results".
  - Kerberos configuration list (authorization on, `hadoop.rpc.protection=authentication`, block tokens, SASL data
    transfer, `HTTPS_ONLY`) — `kerberos/C1/DESIGN.md` lines 44–45 and `stage3b-client-trigger/C1.md` "Kerberos arm / Setup".
  - Simple-auth numbers: k = 15/15/15 at 2 GiB, 30 at 4 GiB, ≈ 117 at 16 GiB, ≈ 206–209 at the JVM-default heap
    (30.0 GiB), 8 GiB Reader dies but process stays up; CA 9 conn. / CB 19 × 1 MiB / I1 limit 9 / I2 0 OOM 3/3; RM 3/3
    k = 15; per-connection 134,217,744 B at n = 1, 10, 52, 108, 192 — case file §3.1, §3.2, §4.
  - OOM 7.0–7.5 s after the first connection at 2 GiB under Kerberos — `kerberos/C1/RESULTS.md` predictions table.
  - "No change after 3.4.2 in these lines" is from a trunk snapshot of **2026-12-03** — `stage3-jira-check/C1.md`
    "Upstream after 3.4.2". Re-check trunk on the send date.
  - `hadoop.rpc.protection` = `integrity`/`privacy` and the ResourceManager under Kerberos were **not run**; the report
    says so (argued from code: the allocation precedes any SASL step, so QOP cannot matter).
  - The other IPC servers (DataNode IPC, NodeManager, JournalNode, JobHistoryServer) were not run; the report says
    "same `Server` class, not tested".
- **Open questions for the owner:**
  - **3-a label wording.** The task brief names HADOOP-9441 as the "known-fixed (incomplete)" issue. In the stage 3-a
    file HADOOP-9441 is still **open/unresolved**; the fix that shipped is **HADOOP-9676** (per-frame cap, 2.1.0-beta),
    and the "incomplete" judgment is about that fix. The draft says: HADOOP-9441 reported the holder (one 4 GB frame),
    HADOOP-9676 capped one frame, and neither bounds the sum. Confirm this framing.
  - The heap figures come from two different test machines (simple-auth runs on a 125 GiB node, Kerberos runs on a
    40-core 251 GiB node). The 2 GiB Kerberos runs do not depend on machine size; the shipped-heap results (simple, and
    Kerberos since 2026-12-12) are both from 125 GiB nodes (30.0 GiB default heap). OK to state both generically?
  - The ResourceManager result (3/3) is simple-auth only. Kept in, labelled as such. Keep or drop?
  - The 2 GiB main heap is an explicit choice (the shipped `hadoop-env.sh` sets none); the default-heap run is the
    shipped setting. Phrased that way; check.
  - Anonymity: the attachment scripts contain no host names, user names or paths (grep checked), but
    `kerberos/C1/harness/ipc_stalled_frames.py`'s docstring says "C1 attacker" and "Kerberos arm (2026-12-08) change from the stage-2
    copy", and it has diagnostic options (`--histo-at`, `--histo-cmd`, `--pid`). Suggest stripping the docstring to one
    neutral line and dropping those options before attaching. Do not attach `run.sh`/`batch.sh` (they name the run
    layout and node paths).
  - Disclosure timing: the paper must not publish the reproduction before a fix release (README §4 "Embargo"). The
    email offers coordination; add your preferred date if any.
  - Related-incident material (`C1-incidents.md`: 0.19 production NameNode OOM at the same allocation, HDFS-4940 heap
    dump) is left out to keep the report short; add one sentence if you want to show the path fails in the wild.
- **Attachments to prepare (private report):** prepared 2026-12-10 in [`attachments/hadoop-C1/`](attachments/hadoop-C1/): scrubbed `ipc_stalled_frames.py` (diagnostic options removed), optional `suggested-mitigation-Server.java.diff` (was `i2/server-i2.diff`, tags stripped), and `README.txt`; `SCRUB-NOTES.md` there is **not** to be attached. `NnProbe.java` not prepared (not needed). Report body renamed to match (2026-12-10).

---

**To:** security@hadoop.apache.org
**Subject:** Hadoop IPC Server: unauthenticated clients can exhaust NameNode heap via declared frame length on stalled connections (also with Kerberos)

Hello Hadoop security team,

I would like to report a resource-exhaustion problem in the Hadoop IPC server (`org.apache.hadoop.ipc.Server`) that lets a
client with no credentials make the NameNode run out of Java heap and exit. It also holds on a Kerberos-secured NameNode.

**Summary**

The IPC Reader allocates a heap buffer of the frame length the client *declares*, as soon as the 4-byte length after the
connection header arrives, before any byte of the frame, any SASL step or any user check. `ipc.maximum.data.length`
(128 MiB) bounds each frame, but nothing bounds the sum across connections: `ipc.server.max.connections` is 0 (unlimited)
by default, and the idle-connection scan does nothing below `ipc.client.idlethreshold` = 4000 connections. A client that
opens TCP connections to the NameNode RPC port, sends 11 bytes on each (connection header plus a 134,217,728-byte length)
and then sends nothing more pins one 128 MiB heap array per connection. When the heap is full, the
`OutOfMemoryError` in the Reader thread reaches `catch (Throwable)` → `ExitUtil.terminate(1, "Bug in read selector!")`, and the
NameNode process exits.

**Affected version**

Tested: Apache Hadoop 3.4.2 (release tarball built from `rel/release-3.4.2`). The mechanism is unchanged on trunk
(checked 2026-12-17; the allocation is now at `Server.java:2651`). The per-frame cap exists since 2.1.0-beta (HADOOP-9676); I expect earlier 2.x/3.x
releases to behave the same, but only 3.4.2 was tested.

**Who can trigger it (with security on)**

Anyone with TCP reach to the NameNode client RPC port (`fs.defaultFS`, 8020), i.e. the port every HDFS client and every
task container must reach. No account, principal, ticket, token or RPC call is needed.

- *Run, Kerberos:* single-node HDFS with `hadoop.security.authentication=kerberos` (SIMPLE disabled),
  `hadoop.security.authorization=true`, `hadoop.rpc.protection=authentication`, block tokens, SASL data transfer and
  `dfs.http.policy=HTTPS_ONLY`; NameNode heap 2 GiB; all IPC capacity settings at their shipped defaults. The client held
  no Kerberos credential and sent the connection header with the SASL auth-protocol byte (−33). Result 3/3: the 15th
  connection threw `OutOfMemoryError: Java heap space` at `Server.java:2544` in the IPC Reader, the NameNode logged
  `Bug in read selector!` and exited with status 1, about 7 seconds after the first connection. The NameNode sent no byte on
  any of these connections before the OOM, and the security audit log had no success or failure line for any of them (the
  legitimate Kerberos logins were logged). A Kerberos-authenticated user making calls once per second had every call fail
  afterwards (`Connection refused`). The same bytes with the NONE auth byte are refused at once (`SIMPLE authentication is
  not enabled`) and allocate nothing (1/1), so it is the SASL header that reaches the allocation. I also ran the
  Kerberos configuration at the shipped default heap (no `-Xmx`; the JVM default resolved to 30.0 GiB on a 125 GiB
  host): with no credential the NameNode ran out of memory in the IPC Reader and exited after 201–206 stalled
  connections (3/3), the same count as with simple authentication below (206–209); the NONE byte was again refused
  (32/32) with nothing allocated.
- *Run, default `simple` authentication:* the same with auth byte NONE (all settings at shipped defaults).
- *Argued from code, not run:* `hadoop.rpc.protection` = `integrity` or `privacy` makes no difference, since the buffer is
  allocated before the first SASL message is read; there is no TLS on Hadoop IPC in 3.4.2.

**Impact**

The NameNode exits, so the whole HDFS namespace is unavailable to all users, DataNodes and running jobs until an operator
restarts it, and the same connections can take it down again right after the restart. The cost is low: under 3 KB of data
and a few dozen to a few hundred open connections. Measured (simple auth, single node, OpenJDK 8 with the default Parallel
GC, 125 GiB Linux machine), the NameNode exited at connection:

| NameNode heap | Failing connection |
|---|---|
| 2 GiB | 15 (3/3) |
| 4 GiB | 30 |
| 16 GiB | ≈ 117 |
| no `-Xmx` (shipped `hadoop-env.sh`; JVM default = 30.0 GiB on that machine) | ≈ 206–209 (3/3) |

At 8 GiB the Reader thread died while trying to exit (`GC overhead limit exceeded` inside `ExitUtil.terminate`); the process
stayed up with no IPC Reader, and every RPC client timed out until the process was killed. Heap dumps and histograms show
the cause directly: live `byte[]` = n × 134,217,744 B (+ ≈ 2 MB) at n = 1, 10, 52, 108 and 192 stalled connections, each array
referenced by `Server$Connection.data`, 97–98 % of the used heap at the OOM. The ResourceManager (port 8032, same `Server`
class) fails the same way (simple auth, 2 GiB, 3/3, 15th connection). DataNode IPC, NodeManager, JournalNode and
JobHistoryServer use the same code but were not tested. The fatal log line names no peer address.

**Reproduction**

A reproduction script is attached (`ipc_stalled_frames.py`, Python 3 standard library only). Steps:

1. Start a NameNode (Kerberos or simple) with default IPC settings and a fixed heap, e.g. `HADOOP_HEAPSIZE_MAX=2g`.
2. Run the script against the NameNode RPC port with `--auth -33` (SASL byte; for a Kerberos NameNode) or `--auth 0`
   (simple), `--n 32`, default declared length 134217728, 0.25 s between connections. Each connection sends only the
   11-byte header + length and then stays open.
3. Watch the NameNode log: after about 15 connections at 2 GiB, `OutOfMemoryError: Java heap space` in
   `Socket Reader #1 for port 8020` at `Server$Connection.readAndProcess(Server.java:2544)`, then `Bug in read selector!`
   and `Exiting with status 1`.

Controls (all 3/3, no OOM, 2 GiB, 300 s hold): 9 such connections (heap flat, no connection closed by the server); 19
connections declaring 1 MiB each (heap rose ≈ 33 MiB), so memory follows the declared length times the number of stalled
connections.

**Root cause (permalinks at `rel/release-3.4.2`)**

- Allocation at the declared length, before any frame byte:
  [`Server.java#L2541-L2544`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L2541-L2544)
  (`checkDataLength(dataLength); data = ByteBuffer.allocate(dataLength);`). The buffer is released only when the frame is
  complete ([`#L2549-L2553`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L2549-L2553))
  or the connection closes.
- The only check is per frame:
  [`checkDataLength`, `#L2446-L2459`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L2446-L2459);
  `ipc.maximum.data.length` = 134217728 ([`core-default.xml#L2585-L2591`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/resources/core-default.xml#L2585-L2591),
  whose description presents it as the OOM protection).
- Under Kerberos, the SASL auth byte passes the connection header without any check:
  [`initializeAuthContext`, `#L2567-L2592`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L2567-L2592)
  refuses only NONE when SIMPLE is disabled (`#L2577-L2586`); `SASL` falls to `default: break` (`#L2588-L2589`). The next
  4 bytes are then taken as the length of the SASL negotiation frame and allocated by the same lines above.
- No aggregate bound: connection limit disabled when `maxConnections <= 0`
  ([`#L4088-L4091`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L4088-L4091);
  `ipc.server.max.connections` = 0, [`core-default.xml#L3848-L3854`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/resources/core-default.xml#L3848-L3854),
  described as a file-descriptor control); the idle scan stops while fewer than `ipc.client.idlethreshold` (4000)
  connections exist ([`closeIdle`, `#L4130-L4149`, break at `#L4138`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L4130-L4149)).
- The Reader's OOM exits the JVM: `doRead` catches only `Exception`
  ([`#L1654`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1654)),
  so the Error reaches `catch (Throwable re)` → `ExitUtil.terminate(1, "Bug in read selector!")`
  ([`#L1522-L1524`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java#L1522-L1524)).

**Mitigations tested (offered as suggestions)**

1. *Allocate as bytes arrive.* A patch that allocates at most 64 KiB up front at `Server.java:2544` and grows the buffer
   (doubling, up to the declared length) only as frame bytes are actually received: 32 stalled connections at 2 GiB, 3/3
   no OOM, heap rose ≈ 15 MiB, a concurrent user was unaffected. This removes the gap between bytes received and bytes
   allocated, before and after authentication. The test patch is attached (`suggested-mitigation-Server.java.diff`,
   against `rel/release-3.4.2`; a diagnostic change, not a reviewed design). A smaller pre-authentication cap on the first frame of a SASL connection (the negotiation messages are small)
   would also close the unauthenticated path.
2. *Connection limit (configuration only).* `ipc.server.max.connections` = 9 at 2 GiB: 3/3 no OOM (connections beyond 9
   were reset). This only works when the limit × 128 MiB fits in the heap, and it refuses new legitimate clients while the
   slots are held, so it is a workaround, not a fix.

An aggregate byte budget for in-progress frames (or a timeout for partially received frames) would be another option;
not tested.

**Related public issues and why this is different**

- HADOOP-9441 "Denial of Service in IPC Server.java" (open since 2013): reports the same buffer, triggered by **one**
  frame declaring ~4 GB.
- HADOOP-9676 "make maximum RPC buffer size configurable" (fixed in 2.1.0-beta): added the per-frame cap
  (`checkDataLength`, now `ipc.maximum.data.length`). It answers the single-oversized-frame case of HADOOP-9441, but it
  bounds one frame, not the number of frames held at once; every frame here is within the cap (a 134,217,729-byte length
  is correctly rejected before allocation). HDFS-4940 (NameNode OOM with 1 GB held in `Server$Connection.data`, closed
  Cannot Reproduce) is the same holder with an unknown trigger.
- HADOOP-9137 added `ipc.server.max.connections` for file-descriptor exhaustion, disabled by default; HADOOP-10099 (open)
  notes the unlimited connection count in general. Neither names this memory holder.
- HADOOP-19922 (open PR) adds a warning for large frame lengths; logging only.

None of these covers many within-cap frames held on stalled connections, the pre-authentication reach under Kerberos, or
the Reader OOM terminating the daemon. Because the trigger needs no credential on a Kerberos cluster, I am reporting it
here rather than on JIRA. It also matches the special case in the "Resource Exhaustion" section of Hadoop's
`SECURITY.md`: "Where a single low-cost request forces a disproportionate resource cost on a service and so degrades it
for other users (an amplification attack), this SHALL be considered a vulnerability rather than a bug". Here 11 bytes
from a caller with no credential pin 128 MiB of NameNode heap, and a few hundred such connections make the NameNode exit.

I am happy to provide more detail (heap dump analysis, logs, the test patch) and to coordinate on disclosure timing.

Best regards,
Jingsong Meng
The Ohio State University
