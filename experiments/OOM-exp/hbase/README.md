# OOM-exp — HBase

The **HBase** instance of `OOM-exp` (Target 3: resource exhaustion), HBase 2.6.7. Prepared 2026-12-09; wave 1 approved by
the owner on 2026-12-09 (`paper/TODO-ATC27.md` O4). No case has run yet.

**Start here:**
- [`node-requirements.md`](node-requirements.md) — nodes, the default deployment (shipped 2.6.7 defaults, `simple` auth,
  heap set per arm), what counts as an endpoint, the stage 3-b levels for HBase and the stage 3-a JIRA/git sources.
- [`wave1-plan.md`](wave1-plan.md) — the 11 approved candidates, their order, node-time estimates, and the brief for the
  session that runs the wave.

The method is system-agnostic and documented once at the experiment root:
[`../README.md`](../README.md) (scope rules), [`../oom-agent-playbook.md`](../oom-agent-playbook.md) (stage 1 pick and
design, stage 2 verify, stage 3-a/3-b), [`../_TEMPLATE-case.md`](../_TEMPLATE-case.md),
[`../verification-protocol.md`](../verification-protocol.md) (V1–V7).

**Inputs:** the HBase phase-1 OOM candidate list
[`../../capacity-enforcement-exp/hbase/stage5-oom-clue-find/phase1-oom-candidates.md`](../../capacity-enforcement-exp/hbase/stage5-oom-clue-find/phase1-oom-candidates.md),
its triage and ranking [`runs/triage-2026-12-08.md`](../../capacity-enforcement-exp/hbase/stage5-oom-clue-find/runs/triage-2026-12-08.md)
(§3 rank, mechanism, privilege and client type per holder; §4 the owner rulings 1–8), and
[`phase2-retry-list.md`](phase2-retry-list.md). Case folders go under `cases/<stem>/`, indexed in
[`cases/_INDEX.md`](cases/_INDEX.md); stage 3-a and 3-b files under `stage3-jira-check/` and `stage3b-client-trigger/`
(created with the first checked case).
