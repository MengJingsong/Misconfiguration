# OOM-exp — Hadoop case index

Master status table for every OOM-exp Hadoop case (started 2026-12-03). Same columns and vocabulary as the
[Cassandra index](../../cassandra/cases/_INDEX.md): **Verdict** is the playbook's true positive / false positive /
retry (or `stage 1` while the design waits for its run); **Status** keeps the protocol status as detail. Case folders are
flat, `cases/<constraint or holder>--<short mechanism>/`. IDs use the README prefixes and are written `hadoop:<ID>`
where they could be confused with a Cassandra case; in wave 1 (triage of 2026-12-03) the number is the candidate's
triage rank, so numbers can have gaps. Default deployment, nodes and 3-b levels:
[`../node-requirements.md`](../node-requirements.md).

| Case | Mechanism | Regime | Status | Verdict | Result (one line) | Link | Phase-1 case file | JIRA (stage 3-a) | Client (stage 3-b) |
|---|---|---|---|---|---|---|---|---|---|
| `ipc.maximum.data.length` × stalled connections — NameNode RPC reader buffers (C1, from `hadoop:OC-25`; covers OC-27) | convergence · multiplicity | default | candidate (stage 1, frozen `1c97d912…`) | stage 1 | pending — design: N stalled connections each declare a 128 MiB frame; predicted NameNode OOM and exit at k = 12–16 (2 GiB heap) | [`ipc.maximum.data.length--stalled-frame-per-connection`](ipc.maximum.data.length--stalled-frame-per-connection/ipc.maximum.data.length--stalled-frame-per-connection.md) | `DEFAULT_MAX_LEN-readFields-maxLength` (order 7) | pending (stage-1 prior art: HADOOP-9441 open, HADOOP-9676 partial) | pending |
| `DefaultAuditLogger` STRING_BUILDER × denied concat audits — per-handler audit builders retained (U2, from `hadoop:OC-145`; covers OC-147) | unprotected accumulation | default | candidate (stage 1, frozen `ad1fdc97…`) | stage 1 | pending — design: denied `concat` to `/` with escaped control-character sources grows each IPC handler's audit StringBuilder ≈ 23.5× the request and keeps it; predicted handler OOM at call 4–5 (2–16 GiB) | [`DefaultAuditLogger.STRING_BUILDER--concat-srcs-audit-retained-per-handler`](DefaultAuditLogger.STRING_BUILDER--concat-srcs-audit-retained-per-handler/DefaultAuditLogger.STRING_BUILDER--concat-srcs-audit-retained-per-handler.md) | `MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC` | pending (stage-1 prior art: none — `new`) | pending |
