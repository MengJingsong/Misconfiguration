# Progress — hadoop:OC-270 phase-2 case (coordinator log)

Coordinator: subagent session on pc63, started 2026-12-07 (owner approval 2026-12-07). Stage 2 node: **pc72 only**.
Run data: `/mydata/jingsong-oom/<case ID>/` on pc72 (leave `B13`, `U3`, `U4` alone). Node lock `/mydata/s4/NODE-LOCK`.
No git add/commit/stash/checkout/reset; no edits to FLOWCHART.md, PAPER-PLAN.md or any candidate list.

## State (update at every step)

| Step | State | Notes |
|---|---|---|
| 0 orient | done 2026-12-07 | pc72 free at start (no lock, no java; `/mydata/jingsong-oom/` = B13, U3, U4). U12 already ran T-done-2G (k_done = 8, 3/3) and I2; T-done-def not run (U12 amendment A1). Highest Hadoop case number seen: B32 (OC-269, untracked). |
| 1 stage-1 design (fresh agent) | done 2026-12-07 | Case ID **B33**; case file written; verdict path = run (1,000 × r_done ≈ 181.5 GB ≫ any heap). Arms: R0-done 8G, T-done 2G×3 / 4G / 8G / 16G / def×3, CA-done×3, CS-done (1,200 tiny apps), I2×3, I3 (cap=4), A-FIN, A-ENV-done, I2-ENV. Cap 6.0 h. |
| 2 freeze check | done 2026-12-07 | sha256 `932d0047…7d91515a` recomputed by coordinator, matches. Candidate row should read `picked: B33` (parent session edits candidate list). |
| 3 stage-2 run on pc72 (separate fresh agent) | done 2026-12-08 01:47 MST | 21 runs, lock held 21:51–01:47 MST (3 h 56 min of 6.0 h cap); no design amendment (notes N1–N12 in `amendments.md`). **true positive**, verified-OOM · deployment. A usage-limit pause around 00:30 EST did not stop the runs. |
| 4 file verdict (§3, §4, `_INDEX.md` row, `paper/results.py --check`) | done 2026-12-08 | §3/§4 by stage-2 agent; freeze hash rechecked after the fill; B33 row inserted after U12's (other sessions' U12 move and U34 row left as found); `results.py --check` exit 0. Parent still to do: OC-270 candidate row → `true positive (B33)`; FLOWCHART/PAPER-PLAN at commit. |
| 5 node cleanup check (nothing running, lock released, run folder trimmed) | done 2026-12-08 01:52 MST | pc72: no lock, no driver PID, no java/jhat/jstat/driver; no hprof; `/mydata/jingsong-oom/B33` = 64M; B13/U3/U4 untouched. |

## Resume notes
- If resumed after a pause: read this table, check pc72 (`cat /mydata/s4/NODE-LOCK`, `ps -eo pid,args | grep java`),
  and the case file's §2 freeze hash / §3 state before starting the next pending step.
