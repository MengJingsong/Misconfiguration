# Yang's phase-2 queue (wave 2)

Rules: [`README.md`](README.md). **Jingsong owns the rows and their order** (adds, removes, reorders, changes
`reserve` to `todo`). **Yang's AI changes only the columns Status … Commit** of a row. Pick = the first `todo` row from
the top; a `reserve` row only under its condition. Status: `todo` · `running` · `done` · `skipped` · `blocked` ·
`reserve`. Hours = real wall-clock hours of the case on the Mac (stage 1 to 3-b), for the 40 h budget.

| Order | System | Candidate | Est. h | Condition / note | Status | Case ID | Started | Finished | Hours | Verdict | Commit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Hadoop | OC-127 | 7–10 | first: measures the Mac speed (HANDOFF-Yang.md §6). Stage 1 written by Jingsong's session as B40 (to-yang.md 2026-12-11 22:40); resume at stage 2 | blocked | B40 | 2026-12-11 | | ≈2.5 (stage 2 queue; total pending) | pending stage 3 | |
| 2 | HBase | OC-409 | 8–11 | | todo | | | | | | |
| 3 | Hadoop | OC-22 | 1–2 or 8–12 | stage 1 first checks reachability with log aggregation off; if unreachable: `skipped`, stop the case | todo | | | | | | |
| 4 | HBase | OC-393 | 9–12 | reserve: take only if OC-22 ended `skipped`, or OC-127's Hours were well below its estimate | reserve | | | | | | |

Environment setup (once, before row 1): see HANDOFF-Yang.md §3; its hours count toward the budget (record them here).

| Setup | Hours | Finished |
|---|---|---|
| Mac environment (JDK 8, Hadoop and HBase builds, smoke tests) | 1.3 | 2026-12-11 (Hadoop from source except CSI; HBase official hadoop3 binary; see to-jingsong 2026-12-11 15:35) |
