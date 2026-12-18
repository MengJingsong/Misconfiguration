# Outbox: plain-text emails ready to paste (first three security@ reports)

Generated 2026-12-17 from the drafts' report part (everything after the `---` line) with a small Markdown-to-text
converter (kept outside the repo). **Regenerate from the `.md` draft after any edit; do not edit the `.txt` by hand.**
Owner decision 2026-12-17: sent from the owner's own university address and signed with the real name.

| Send order | File | To | Attach (one file at a time, from `../attachments/<dir>/`) |
|---|---|---|---|
| 1 | [`hadoop-C1.txt`](hadoop-C1.txt) | security@hadoop.apache.org | `hadoop-C1/`: `ipc_stalled_frames.py`, `suggested-mitigation-Server.java.diff`, `README.txt` |
| 2 (a day later) | [`cassandra-B13.txt`](cassandra-B13.txt) | security@apache.org | `cassandra-B13/`: `v5_nonreading_client.py`, `driver_path.py`, `v5_preauth_check.py`, `README.txt` |
| 3 | [`cassandra-U2.txt`](cassandra-U2.txt) | security@apache.org | `cassandra-B9-U2/`: `prelogin_stall_client.py`, `v4_frames_client.py`, `cql_v4.py`, `v4_preauth_probe.py`, `README.txt` |

How to send:
1. New email from your own address. Copy the `Subject:` line into the subject field, and everything below the blank
   line after it into the body (plain text; turn off rich text if the client allows).
2. Attach the listed files one by one. **Never** attach `SCRUB-NOTES.md`, a folder, or a zip named after a folder.
3. Do not CC anyone else; do not mention the paper.
4. After sending, tell the AI the date (and later any reply) so it can update `../../README.md` §6, TODO O2 and the log.

Pre-send checks done 2026-12-17 (re-check if sending later than about a week):
- CASSANDRA-11082 Open; CASSANDRA-21755 and 21756 Fixed for 5.0.10 / 6.0-alpha3, 5.0.10, 4.0.22 and 4.1.13 not released;
  CASSANDRA-19535 Cannot Reproduce.
- `cassandra-5.0` and trunk: no `isWritable()` in `transport/` (B13); the post-STARTUP decoder still bounds only STARTUP
  (`Envelope.java:273-277`, U2 path 2).
- HADOOP-9441 Open, HADOOP-19922 Open, HADOOP-9676 Fixed 2.1.0-beta; Hadoop trunk still allocates at the declared length
  (`Server.java:2651`) and exits on a Reader error (`:1626-1627`).
- Attachments scanned for internal identifiers (case IDs, node names, paths, names): none found.
