# Analysis scripts at freeze (order 49, 2026-12-08)

| File | sha256 | Known-answer inputs (harness/known-answer/) | Expected | Actual |
|---|---|---|---|---|
| analyze_unit.py | aa43862a251150711ce66a568b249ca02ca0c7590eff9cb7ca0b02bfdb340052 | unit-pass-instcheck.txt, unit-pass-run.txt | Confirmed — caps (B2g row 1) | same |
| | | unit-overshoot.txt (a write passes above F) | Refuted (B2g row 2) | same |
| | | unit-ignored-capped.txt | Refuted (B2g row 2 / row 4: ignored arm capped) | same |
| | | unit-probe-closed.txt (online probe sees a closed channel) | Partial (a non-core band missed) | same |
| | | unit-malformed.txt (garbled O49S line) | Not confirmed (row 3) | same |
| | | unit-missing-arm.txt (online arm absent) | Not confirmed (row 3) | same |
| | | real pre-freeze instcheck (run1/instcheck-unit/lines.txt, N=24) | every band PASS (66) | 66 PASS, Confirmed — caps; WARN X checked by hand = 4R / 8R |
| analyze_cluster.py | 5aede237545faac29011c33a704cb6ab07184af17bcf79c97729ce1d7d9cbc5a | cl-pass | Confirmed — caps (B3g row 1) | same |
| | | cl-x-over (WARN X = F + 2 MiB) | Refuted (row 2) | same |
| | | cl-pending-over (one JMX sample > F + R_MAX) | Refuted (row 2) | same |
| | | cl-not-released (240 calls held at 128 MiB) | Refuted (row 4) | same |
| | | cl-counter-mismatch | Partial (cnt) | same |
| | | cl-jmx-na (JMX read returns an error record) | Not confirmed (row 3) | same |
| | | real pre-freeze instcheck (run1/instcheck-cluster/, F=0 and 16 MiB, K=48) | every band PASS (19) | 19 PASS; X from the RS log, counter from JMX, calls/[B from the live histogram checked by hand |
| known-answer.py | 3fa2fe3989ea4d7ded42e2b5b1a8cd756ec4baeefa27c67dff5dd514a5665197 | builds all of the above and compares verdicts | KNOWN-ANSWER: ALL OK | ALL OK (run1/known-answer-check.txt) |
| jmxpoll.py | d54ba0c41bd17aca0f6ddd6973bd1becdd460a5502f7180e3d8463677520df6e | instrument (no verdict); checked in the cluster instcheck (47 polls per arm, error records kept) | — | — |
