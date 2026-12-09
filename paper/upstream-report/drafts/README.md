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
