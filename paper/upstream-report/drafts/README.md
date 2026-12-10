# First-wave report drafts (TODO A3, 2026-12-09) — for the owner's review (O2)

Written by one fresh agent per report from the case, stage 3-a and stage 3-b files only ([`BRIEF.md`](BRIEF.md));
every cited source line checked at the pinned tag. **Nothing has been sent.** Each file starts with "Notes for the owner"
(channel, sources, claims to re-check, open questions, attachments); the report text follows the `---` line. The report
bodies were scanned for names, hosts, paths and internal labels (none found; 2026-12-09).

| Draft | Channel | Existing issue(s) cited |
|---|---|---|
| [`cassandra-B9.md`](cassandra-B9.md) | private, `security@apache.org` | none matches (15013, 20052 … related) |
| [`cassandra-B13.md`](cassandra-B13.md) | private, `security@apache.org` | CASSANDRA-11082 (exact, open) |
| [`cassandra-B19.md`](cassandra-B19.md) | private, `security@apache.org` | CASSANDRA-14997 (exact, open) |
| [`hadoop-B32.md`](hadoop-B32.md) | private, `security@hadoop.apache.org` | HDFS-10312 (limit for block lists only) |
| [`hadoop-C1.md`](hadoop-C1.md) | private, `security@hadoop.apache.org` | HADOOP-9441 (open), HADOOP-9676 (per-frame cap) |
| [`cassandra-B31-B30-U18.md`](cassandra-B31-B30-U18.md) | public JIRA CASSANDRA | 14433, 12005, 3017 |
| [`hadoop-C5.md`](hadoop-C5.md) | public JIRA HDFS | HDFS-47, -2452, -4475, … (related) |
| [`hadoop-U11.md`](hadoop-U11.md) | public JIRA YARN | YARN-1551 (open) |

## Cross-cutting questions for the owner

1. **Attachments (private reports):** every harness script carries internal labels (case IDs, "stage", "3-b") and some
   carry host names or paths; each draft's notes list what to scrub and what never to attach (`run.sh`, `batch.sh`,
   `ctl.sh`). Scrubbed copies can be prepared on request.
2. **Client TLS with client certificates** was never run for the Cassandra pre-auth cases (B9, B13, B19). The Cassandra
   security model assumes the strongest settings; by code it would stop them before any frame is read. Run before sending?
3. **"Requested array size exceeds VM limit"** counts as an OOM only under the 2026-12-06 (Hadoop) ruling; U18 and B30
   rely on it at the shipped heap, B19 had treated it as diagnostic only. Confirm for Cassandra.
4. **Detail in public reports** (C5, U11, forged peer): no byte layouts, but the trigger is named in one sentence each.
5. **Versions:** only 5.0.9 / 3.4.2 were run; older branches are written as "probably affected".
6. **Length:** drafts run 2,000–3,000 words; a security team may prefer a one-page summary with the rest attached.
7. **Before sending:** re-check that each cited issue's status and trunk are unchanged.

## Public-JIRA replacement candidates (2026-12-09, after the OOM-issue framing)

With the results reported as OOM issues, the public part of the first wave is re-chosen for **developer confirmation
that a case is a real, new bug** (W3): `new`, triggerable alone with an ordinary login or user name, and a **documented
setting that claims to bound the memory but does not**. One fresh agent per candidate vetted it on seven criteria and
drafted a one-page public JIRA issue ([`BRIEF-public-1b.md`](BRIEF-public-1b.md)); each file's notes hold the vetting
table, the verdict and the open questions. Report bodies scanned for identity leaks: none. Nothing has been sent.

| Draft | Verdict | Default heap OOM | Documented bound | By-design risk | Main reason |
|---|---|---|---|---|---|
| [`hbase-B1.md`](hbase-B1.md) | **RECOMMEND** | yes (3/3) | strong (`hbase.server.keyvalue.maxsize` "protect the server from OOM") | medium | per-cell cap passes, one Append builds k merged copies; one-line fix tested |
| [`hbase-B3.md`](hbase-B3.md) | **RECOMMEND** | yes (3/3, ≥ 8 connections) | medium (`hbase.ipc.max.request.size` "before allocating any resources", compressed size only) | low–medium | cell-block decompression unbounded before any permission check; fix tested |
| [`hadoop-U4.md`](hadoop-U4.md) | **RECOMMEND** (weak D) | yes (3/3) | weak (ACL entry count, not name length) | medium–low | ACL names never freed, even after removeAcl and delete; 255-char cap tested |
| [`hadoop-U2.md`](hadoop-U2.md) | second wave (strongest) | yes (3/3), caught, NameNode stays up | weak (`ipc.maximum.data.length` "to avoid possible OOMs") | medium | audit StringBuilder never shrinks; only a config workaround tested |
| [`cassandra-U17.md`](cassandra-U17.md) | second wave | no: GC service loss at 31,744 MiB (1 run) | medium (vector "maximum dimension of 8K", not enforced) | medium–high | parser ≈ 84× expansion; diagnostic fix only |
| [`cassandra-R20.md`](cassandra-R20.md) | second wave | not run (≤ 16 GiB) | weak | low–medium | every lexer error message kept; two-line fix tested |
| [`cassandra-B12.md`](cassandra-B12.md) | second wave | not run (≤ 4 GiB) | none (`paxos_cache_size` undocumented) | medium | Paxos cache weigher ignores key bytes |
| [`cassandra-R13.md`](cassandra-R13.md) | second wave | not run (≤ 8 GiB; 16 GiB 1/3) | weak (in-flight limit undocumented) | medium–high | only a config remedy tested; CASSANDRA-20166 partly addresses it in 6.0 |
| [`cassandra-B28.md`](cassandra-B28.md) | second wave | not run (≤ 8 GiB; 12 GiB survives) | none | medium–high | queued trace mutations escape the in-flight limit |

**Proposed public first wave (owner decides in O2):** HBase B1, HBase B3, Hadoop U4, plus Hadoop C5 (already drafted).
Hadoop U11 (`simple` only) and the forged-peer report move to the second wave. The Cassandra login-role cases would
qualify only after a run at the shipped 31,744 MiB heap (none is in A17's re-run list; R20 and U17 are the best bets).

Leads found while vetting, not checked against JIRA and not run (owner to decide whether to follow up):
- HBase: before SASL completes, the SASL frame decoder accepts frames up to `Integer.MAX_VALUE`
  (`NettyRpcServerPreambleHandler.java:83-84`) — a possible no-credential lead on a Kerberos cluster, i.e. a
  `security@` candidate (`hbase-B3.md` notes).
  **Checked by code and JIRA 2026-12-10:** plausible no-credential lead, worth a run on a Kerberos kit; no JIRA match;
  unchanged on master and branch-2 ([`../../../experiments/OOM-exp/hbase/leads/sasl-preauth-frame.md`](../../../experiments/OOM-exp/hbase/leads/sasl-preauth-frame.md)). Not run; owner to decide.
- Cassandra: any login role can read all `system_traces` rows, including other users' query text (`cassandra-B28.md`).
  **Not a case (checked 2026-12-10):** deliberate — `ClientState.java:87` "make system_traces readable by all or else
  tracing will require explicit grants"; an information-exposure question, outside the memory scope of the study.
  Not followed up.
