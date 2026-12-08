# Progress — hadoop:OC-268 phase-2 case (coordinator log), case ID number 34

Coordinator: subagent of the parent session (session node pc63), started 2026-12-08. Owner approval: 2026-12-07.
Owner rule for this case (2026-12-07): counts **only with stable reproduction** (every restart fails, 3/3).
Stage 2 node: **pc85 only**; lock `/mydata/s4/NODE-LOCK`; run data `/mydata/jingsong-oom/<case ID>/` on pc85
(leave `S1`, `S1-holder`, `U31` there alone). Build `/mydata/jingsong-s4/hadoop-base` on pc85.
No git add/commit/push/stash/checkout/reset; no edits to FLOWCHART.md, PAPER-PLAN.md or any candidate list.

| Step | State | Notes |
|---|---|---|
| 0. Read docs, pick ID, create folder | done 2026-12-08 | next free number 34 (used 1–13, 30–33; B32 = OC-269, B33 = OC-270, both untracked, other sessions); pc85 free at start (no lock, no java) |
| 1. Stage 1 design (fresh agent) | done 2026-12-08 | case **U34**; agent a21bcff7592ce176b; JIRA: new (20 queries); findings F1 (no fallback to an older txid at all), F2 (INODE section required, else NPE), F3 (layout version checked only on rollback); harness `mkimage.py`, `ImgCheck.java` |
| 1b. Freeze (sha256 of §1–§2) | done 2026-12-08 | `dd21363c…5c77d70e`, re-computed by coordinator, matches |
| 2. Stage 2 on pc85 (separate fresh agent) | done 2026-12-08 01:01 MST | 28 runs, 1 h 42 min node time; amendments A1–A3; **true positive** (9/9 starts at 2 GiB, 9/9 at 30.0 GiB) |
| 3. File verdict (§3, §4, `_INDEX.md` row), `paper/results.py --check` | done 2026-12-08 | §3/§4 by the stage-2 agent; row filed by the parent session; JIRA/Client `pending` |
| 4. Clean-up check on pc85 (no Hadoop, lock released, run dir trimmed) | done 2026-12-08 | no JVM, `/mydata/s4/` empty, `/mydata/jingsong-oom/U34` 24M |

## Run state (update before any pause)

Stage 2 finished 2026-12-08 01:01 MST; pc85 released (lock removed 01:00:46 MST).

2026-12-08 (pc85 time 23:17 MST 12-07): pc85 checked free (no lock, no java). Stage-2 agent launched in the background
(fresh agent, internal agent id ae6ab20b4d963aacc). It takes the lock itself, records A1 (coordinator answers to §2.11)
in `amendments.md`, and writes its run state at the end of `amendments.md` if it stops early. To resume after a pause:
read `amendments.md` "Run state", check `ssh pc85 'cat /mydata/s4/NODE-LOCK/owner; pgrep -af java'`, then continue.
