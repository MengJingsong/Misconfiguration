# Stage 4 — Hadoop

One folder for the stage-4 runs of every Hadoop case file (the per-person folders `jingsong/` and `yang/` were merged on
2026-12-07; both names remain as links to this folder so older paths still resolve).

Contents, mirroring Cassandra: `results/`, `harness/<case>/`, [`case-notes.md`](case-notes.md),
[`retry-list.md`](retry-list.md) (phase-1 retry list, 2026-12-07), and the node environments, which stay per person
because each has its own nodes and run-data directory: [`environment-jingsong.md`](environment-jingsong.md)
(`/mydata/jingsong-s4/`, with [`setup-node.sh`](setup-node.sh)) and [`environment-yang.md`](environment-yang.md)
(`/mydata/yang-s4/`); [`copy-source.sh`](copy-source.sh) is shared. Verifies the cases in
[`../stage3-ai-deep-read/`](../stage3-ai-deep-read/). Method: [`../../stage4-runtime-verification/`](../../stage4-runtime-verification/).
