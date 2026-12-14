# Upstream reporting: brief for the advisor meeting (2026-12-14)

*Based on [`FIRST-WAVE.md`](FIRST-WAVE.md) and each draft's Notes (supplementary runs up to 2026-12-12). Nothing has
been sent yet. Chinese version: [`ADVISOR-BRIEF-2026-12-14.zh.md`](ADVISOR-BRIEF-2026-12-14.zh.md).*

**Versions tested:** Cassandra 5.0.9 · Hadoop 3.4.2 · HBase 2.6.7, every capacity setting at its shipped default.
**Shipped heap:** Cassandra min(½ RAM, 31,744 MiB); Hadoop and HBase ¼ RAM, about 30 GiB on 125 GiB nodes.

**Channel rule (O1, 2026-12-10):** no credential needed and holds with security on → private security@ report;
everything else → public JIRA as an OOM bug.

---

## A. Decisions for the advisor

1. **Public JIRA requires a real name, which conflicts with double-blind review.** ASF JIRA self-signup is closed;
   accounts need approval by the project's PMC, with no stated turnaround, and the form requires a real name (no
   anonymous tickets). Options: (a) register with the real name; during review the paper says only "we reported N
   issues, M acknowledged", with no issue keys (check the ATC '27 CFP); (b) file the public JIRAs after submission (no
   replies to these 7 before the deadline). security@ needs no account and is unaffected. If (a), request the account
   now, before the holidays.
2. **Report before submission, and how the paper cites it.** Private reports carry an embargo (often about 90 days).
   The submission is confidential to reviewers and can describe the mechanisms, but the camera-ready and the artifact
   must not publish a working reproduction of an unfixed issue.
3. **Signature on security@ emails.** All are signed with the pseudonym JasonM. Align it with the JIRA name if (a)?
4. **Scope risk of U12 (HBase):** see S5.
5. **Channel for the new candidate S6 (Cassandra 64K range-delete bound).** The confirm run is done and the finding holds.
6. **Forged internode peer (Cassandra B31+B30+U18): first wave or later?** See section D.
7. **Pacing.** Send the six private reports at once, or stagger them? The four Cassandra and HBase reports all go to
   security@apache.org.

---

## B. Private reports (security@)

**S1. Cassandra B13 — a non-reading native-protocol v5 client exhausts direct memory**
- Summary: v5 response frames go to Netty's outbound buffer without an `isWritable()` check. A client that sends but
  never reads makes them pile up until direct memory runs out and the shipped `kill -9` stops the node. Error frames
  on unauthenticated connections pile up too, so **no login is needed**. Shipped heap 3/3. With client-certificate
  TLS, a certificate holder with no role still causes the OOM 3/3; a client without a certificate is refused.
- Notes: claim 5.0.9 only (4.x not tested). CASSANDRA-11082 (open) is about authenticated slow readers, a different
  case. Re-check trunk on the day of sending.

**S2. Cassandra U2 (merged with B9) — stalled pre-authentication frames exhaust direct memory**
- Summary: a client with no account opens many connections, each stopping inside a ~16 MiB frame. With no connection
  cap or idle timeout, the node is killed. CASSANDRA-21755/21756 fix it but are **unreleased and not backported**, and
  they do not cover the B9 path (frames after STARTUP). 4.1.12 reproduces (node killed); 4.0.21 exhausts direct memory
  the same way but the node stays up.
- Notes: the ask is to release 5.0.10 as a security fix, backport to 4.0/4.1, and extend the small cap to every opcode
  until READY. On the day of sending, check that 5.0.10 is still unreleased; otherwise change the ask.

**S3. Hadoop C1 — NameNode IPC allocates a buffer of the client-declared frame length**
- Summary: the IPC Reader allocates a heap array of up to 128 MiB as soon as it reads the 4-byte length, before SASL.
  The limit is per frame, not per sum or connection count. 11 bytes per connection hold 128 MiB, and the Reader's OOM
  makes the NameNode exit. **Also run under Kerberos at the shipped heap:** exit after 201–206 connections, 3/3, the
  same as with simple authentication.
- Notes: HADOOP-9441 (open) reported a single 4 GB frame and HADOOP-9676 capped one frame; the wording stays neutral.
  The mitigation diff is attached. Check HADOOP-19922 on the day of sending.

**S4. Hadoop B32 — the DataNode data-transfer port keeps an incomplete op header**
- Summary: the varint length of the op header and of the SASL step-1 message is unbounded (protobuf default 2 GiB). A
  peer that sends slowly and never finishes has its bytes kept 1:1 in the heap, before any authentication. **Kerberos +
  SASL at the shipped heap:** OOM after 186–196 connections (3/3 readable runs; 2 more runs could not be scored), and
  the DataNode lost its block pool.
- Notes: HDFS-10312 bounded only the block list; the wording stays neutral. Kerberos from a remote host was not run
  (the same by code).

**S5. HBase U12 — a Kerberos RegionServer buffers a pre-authentication SASL frame of up to 2 GiB**
- Summary: the first SASL frame is decoded with an `Integer.MAX_VALUE` cap. 2.5 had a 256 MiB cap that the 2.6
  rewrite (HBASE-27185) dropped, so this is **a regression**. At the shipped heap, about 1,270 unauthenticated
  connections fill direct memory and other users' large writes fail 100 %; at RS heap ≤ 3 GiB the RegionServer is
  killed. **RPC TLS:** with plaintext allowed (the default) the RS still dies 3/3; with plaintext off and client
  certificates required, peers without a certificate are refused, but any holder of a CA-signed certificate without
  Kerberos still kills it 3/3. A one-line fix was tested.
- **Risk (advisor call):** HBase's security model lists denial of service in neither category, so a "file it in JIRA"
  redirect is likely; at the shipped heap the effect is service loss, not a process exit.

**S6 (new). Cassandra 64K range-delete bound — the flush fails and every restart fails**
- Summary: a role with only `MODIFY` sends one range delete with a 65,536-byte bound. It is accepted with no warning
  (the same value in an INSERT is rejected). Under the shipped `storage_compatibility_mode: CASSANDRA_4` the table's
  flush hits an assertion, and **after a drain both restarts exited with code 3** during commit-log replay. The only
  ways out are deleting the commit log (data loss) or switching to `UPGRADING` (a one-way step). Controls under
  `UPGRADING`/`NONE` are fine. The INSERT form was fixed in 2016 (CASSANDRA-11882); the range-delete path was missed,
  and there is no public issue.
- Notes: not an OOM but a failure that survives restart, so security@ is recommended by the README's restart test; no
  draft yet. Trunk defaults (`NONE`) are not affected; 4.x is affected by code. **Never mention it in any public report
  (B16 included) until decided.**

---

## C. Public JIRA (all wait on decision A1)

| # | Case | Summary | Who can trigger it | Notes |
|---|---|---|---|---|
| P1 | HBase B1 | One Append repeating `addColumn` on the same column k times builds k merged 10 MiB copies; RS killed 3/3 at the shipped heap (k = 6,000) | A user with WRITE | A WRITE-only user sees the old value in the Append result: **an information-exposure lead, never in public JIRA** |
| P2 | HBase B3 | A client-compressed cell block is decompressed without a size cap; a ~2 MB request takes 3.5 GiB of heap, and 8 connections cause the OOM 3/3 at the shipped heap | Any client that can open an RPC connection (simple auth) | Related: HBASE-30672 (Patch Available). The two side findings (`Class.forName` instantiation, `GetServerInfo` echo) **stay private**; no code attached |
| P3 | Hadoop C5 | Each slow write pipeline holds a full 16 MiB packet buffer, with no total cap; OOM 3/3 after ~1,280 pipelines | Any writer (any Kerberos principal too) | Stock-API reproduction attached (compiles; not run in this form) |
| P4 | Hadoop U4 | ACL entry names are unbounded and kept in a global table forever; OOM 3/3 after ~280–310 `setAcl` calls, reloaded on restart | The owner of any directory | The documented 32-entry bound is weak; the case rests on the names never being freed |
| P5 | Hadoop S1+B30 | `getBatchedListing` resets the location budget for each path; one call causes the OOM 3/3 | Any user | The default-heap OOM needs a file built with `concat`; legal files reach only ~69 % GC (stated in the body) |
| P6 | Hadoop U31 | The IPC Responder never clears `rv`, a regression of HADOOP-8986; OOM 3/3 after ~3,210 connections | Any user name | The stock client cannot trigger it; no code, a heap-dump check is given instead |
| P7 | Cassandra B16 | Range-tombstone bounds escape the read limits; 6 retrying clients cause the OOM 3/3 at the shipped heap | A role with MODIFY + SELECT | **Never mention the 65,536-byte flush failure (S6)** |

Common notes: on the day of sending, re-check trunk and the cited issues and convert to JIRA wiki markup; attach files
one by one (the folder names carry internal case IDs).

---

## D. Not yet in the first wave

- **Cassandra B31+B30+U18 (forged internode peer):** no credential needed under the shipped AllowAll internode
  authentication. U18 and B30 cause the OOM 3/3 at the shipped heap; B31 was not run at it. Cassandra's security model
  assumes internode mTLS, so the draft targets public JIRA; with mTLS it should not hold (code reading only).
- **Availability-only cases without an OOM (R20, U17, B23):** report them in the second wave or not, undecided.
- **Withdrawn:** Cassandra B19 (no OOM at the shipped heap; already public as CASSANDRA-14997).
- **Second wave:** Hadoop U2, C7, U11, B9 (`concat`); HBase U5; Cassandra U17, R13, B12, B28.

## E. Sending

- Nothing is sent automatically; every report is sent by hand from our own accounts.
- security@: a plain-text email with the scrubbed files from `attachments/` (not `SCRUB-NOTES.md`).
- After sending, log the date and replies in the tracking table (`../README.md` §6).
