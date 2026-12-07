# Stage 3 — Hadoop

One folder for both Hadoop queues (the per-person folders `jingsong/` and `yang/` were merged on 2026-12-07; both names
remain as links to this folder so older paths still resolve).

| Queue | Rows | Run by | Method |
|---|---|---|---|
| [`queue-abc.csv`](queue-abc.csv) | bands A, B, C of [`../stage2-ai-preprocessing/bands.csv`](../stage2-ai-preprocessing/bands.csv), plus the extension A–C units (orders 750–1746) | Jingsong | autonomous case file per unit |
| [`queue-d.csv`](queue-d.csv) | band D, ordered by the triage rule in [`../PROCEDURE.md`](../PROCEDURE.md) | Yang | recheck; a promoted unit gets an autonomous case file |

Contents, mirroring Cassandra: `cases/`, [`_INDEX.md`](_INDEX.md) (one index for both queues), the Hadoop
[`playbook-autonomous.md`](playbook-autonomous.md) and [`_TEMPLATE-autonomous.md`](_TEMPLATE-autonomous.md), and the
queue scripts (`make-abc-queue.py`, `append-ext-to-queue.py`, `make-d-queue.py`).
Method: [`../../stage3-ai-deep-read/`](../../stage3-ai-deep-read/). Citations pinned to `rel/release-3.4.2`.
