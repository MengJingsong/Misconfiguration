# OOM-exp — HBase case index

Master status table for every OOM-exp HBase case (prepared 2026-12-09). Same columns and vocabulary as the
[Cassandra](../../cassandra/cases/_INDEX.md) and [Hadoop](../../hadoop/cases/_INDEX.md) indexes: **Verdict** is the
playbook's true positive / false positive / retry (or `stage 1` while the design waits for its run); **Status** keeps the
protocol status as detail. Case folders are flat, `cases/<constraint or holder>--<short mechanism>/`. IDs use the README
prefixes and are written `hbase:<ID>` where they could be confused with another system's case; in wave 1 the number is
the candidate's wave-1 rank ([`../wave1-plan.md`](../wave1-plan.md)), so numbers can have gaps. Default deployment, nodes
and 3-b levels: [`../node-requirements.md`](../node-requirements.md). `paper/results.py` reads this table.

| Case | Mechanism | Regime | Status | Verdict | Result (one line) | Link | Phase-1 case file | JIRA (stage 3-a) | Client (stage 3-b) |
|---|---|---|---|---|---|---|---|---|---|
