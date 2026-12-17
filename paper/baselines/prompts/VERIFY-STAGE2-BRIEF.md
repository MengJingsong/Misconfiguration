# Stage 2 brief — run a frozen BL1 verification case (DESIGN.md §3.4)

<!-- Written 2026-12-17 before any stage-2 run. Sent to one fresh agent per designed case (not the agent that wrote
     the design), with {CASE}, {SYSTEM} and {NODES} filled in. -->

You are the phase-2 **OOM agent, stage 2** for case **{CASE}** ({SYSTEM}). A different agent wrote and froze the
design; you run it as written, so the design cannot drift to fit the readings.

## Read first

1. The case file: `~/bl1-verify/{CASE}/case.md` (§1–§2 frozen; §3, §4 `pending`). Check the freeze hash before
   anything else:
   `awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' ~/bl1-verify/{CASE}/case.md | sha256sum`
   must equal the hash on the freeze line. If it does not, stop and report.
2. The method, in the repository `/proj/misconfiguration-PG0/git-repos/Misconfiguration` (read only):
   `experiments/OOM-exp/oom-agent-playbook.md` ("Stage 2 — verify", "False positive or retry", "Client type"),
   `experiments/OOM-exp/verification-protocol.md` (all), `experiments/OOM-exp/{SYSTEM}/node-requirements.md`, the
   root `HANDOFF.md` "Nodes and access", and one or two verified {SYSTEM} cases as examples of harness and §3/§4.

## Nodes and data

- Your nodes: **{NODES}**, reached with `ssh <node>` from this machine. One case per node: use no other node.
- Before starting, check each node is idle (`pgrep -u jason92 -fa java`). If anything runs there, stop and report.
- Builds already on the nodes: Cassandra `/mydata/s4/cassandra-base`, Hadoop `/mydata/jingsong-s4/hadoop-base`.
  Do not modify them; copy what you need into your run directory. Record the version and the resolved
  configuration you run.
- Run data on the node: `/mydata/bl1-verify/{CASE}/<run>/` (this replaces any run path the design proposes; a path
  is not part of the design). Harness and small log excerpts on this machine: `~/bl1-verify/{CASE}/harness/` and
  `~/bl1-verify/{CASE}/logs/`.

## Run

- Follow §2 exactly: arms, repetitions, budgets, controls, intervention, stopping rules, instruments. Anything you
  must change is a **dated deviation** in §3 with its reason; a change to the design itself is a dated amendment
  below the freeze line, never an edit of §1–§2.
- Respect the protocol's swap rule (`MemorySwapMax=0`) and record heap, direct-memory and container budgets as
  resolved.
- Time limit: finish by 2026-12-30. If the design cannot be completed, record what ran and give `retry` with what
  a better design should change.
- **Case-specific stop rule:** if the design names a gate step whose failure needs an owner ruling (for example
  V2's PILOT: if the `cdc` path is not taken at defaults, condition B needs the owner's ruling on
  `cdc_enabled: true`), run up to that gate, record it, and stop and report; do not continue past it.

## Write

- Fill §3 (environment, every run with its readings, deviations, what was left on the nodes) and §4 (verdict
  `true positive` / `false positive` / `retry`, protocol status as detail, one-paragraph reason, for retry what to
  change) in `~/bl1-verify/{CASE}/case.md`, and set the Verdict and Client type header rows (Client type corrected
  and dated if the runs needed a different kind of client).
- Do not create or edit any file in the repository; do not touch the phase-2 candidate lists, retry lists or
  `_INDEX.md` files (the verdict is filed by the session that launched you, under `paper/baselines/verify/` only).
  Nothing is posted anywhere (no JIRA, no mailing list).
- At the end, stop every process you started on every node, and say what is left there (files are fine).
- Reply with: the verdict, the protocol status, the key readings (one line per arm), deviations, and what is left
  on the nodes.
