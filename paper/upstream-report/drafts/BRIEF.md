# Brief for the drafting agents (TODO A3, 2026-12-09)

Repo root: `/proj/misconfiguration-PG0/git-repos/Misconfiguration` (below, paths are relative to it).
You draft ONE report. A human (the owner) reviews it and sends it from their own account. **You send nothing**: no email,
no JIRA, no web form, no git commit or push. Do not run anything on remote nodes. Write only your own output file.

## Read first

1. `paper/upstream-report/README.md` (§2 first wave, §3 what a report contains) and
   `paper/upstream-report/security-policies.md` (what each project accepts).
2. Your case: find its row in `experiments/OOM-exp/<system>/cases/_INDEX.md` (search for the case ID, e.g. `(B9,` or
   `(C5,`); the row links the case folder `experiments/OOM-exp/<system>/cases/<folder>/`. Read the case file(s) there
   (design, results, verdict, intervention arm), then `experiments/OOM-exp/<system>/stage3-jira-check/<ID>.md` (related
   issues) and `experiments/OOM-exp/<system>/stage3b-client-trigger/<ID>.md` (who can trigger it). Hadoop also:
   `stage3-jira-check/<ID>-incidents.md` and, for C1, C5, B32, `experiments/OOM-exp/hadoop/kerberos/<ID>/RESULTS.md`.
3. Source at the pinned version: `systems/cassandra/source` (Cassandra 5.0.9, tag `cassandra-5.0.9`) or
   `systems/hadoop/source` (Hadoop 3.4.2, tag `rel/release-3.4.2`). Check every source line you cite there.

## Rules for the text

- **Facts only from those files.** Every number (heap, run counts n/n, sizes, times) must come from them. If the files
  disagree, use the final verdict / owner ruling and note the disagreement for the owner.
- **Framing: an OOM / resource-exhaustion bug**, stated plainly and not overstated ("a client can make the X process run
  out of heap / direct memory"). Do not call it a vulnerability or an attack in a public report; in a private security
  report, describe the impact factually (availability, who can trigger it).
- **Anonymity (double-blind):** no person names, no university, no lab, no hostnames (`pc82`, `ms0617`, `cloudlab`), no
  user names or home paths, no repo paths, no mention of a paper, study, AI, agents or a pipeline. Describe the test
  machine generically ("a 40-core, 125 GiB Linux node, OpenJDK 11"), from the case file.
- Shipped defaults: say that every capacity setting was at its shipped default (unless the case changed one; then say
  which and why).
- English, concise, plain. Code identifiers in backticks. Source lines as GitHub permalinks at the pinned tag
  (`https://github.com/apache/cassandra/blob/cassandra-5.0.9/<path>#L<n>` or
  `https://github.com/apache/hadoop/blob/rel/release-3.4.2/<path>#L<n>`).

## Channel-specific

- **Private security report (security@):** an email body. Subject line + body. Include: summary, affected version(s),
  who can trigger it **with the project's own security settings on** (Cassandra: `PasswordAuthenticator` +
  `CassandraAuthorizer`; Hadoop: Kerberos, SASL, block tokens) and what was actually run vs. argued by code, impact,
  reproduction (steps in prose plus "a reproduction script is attached": name which script file(s) from the case folder
  the owner would attach, do not paste exploit code into the body), root cause with permalinks, the fix the intervention
  arm tested and its result (offered as a suggestion), related public issues and why this differs. Keep it to what the
  team needs to assess the risk, and no more.
- **Public JIRA issue:** fields first (Project, Issue type `Bug`, Component(s), Affects Version/s, suggested Priority),
  then Summary (one line) and Description. **No exploit code and no crafted-frame/packet layouts precise enough to be a
  working exploit for a no-credential trigger**; describe the reproduction at the level of "N connections that each do
  X; at the default heap the process hits OutOfMemoryError after T", plus the matched control. Offer a reproduction "on
  request". Link related issues by key.

## Output file layout

```
# <system> <ID> — <short title>  (DRAFT, not sent)

## Notes for the owner (not part of the report)
- Channel and address / JIRA project:
- Built from: <the files you read>
- Claims to double-check before sending: <bullets, each with the file/section that supports it>
- Open questions for the owner: <bullets; e.g. anything that might reveal identity, disagreement between files>
- Attachments to prepare (private reports only): <script files from the case folder>

---

<the report text exactly as it would be sent>
```

When done, reply with: output path, a 3-line summary, and the open questions.
