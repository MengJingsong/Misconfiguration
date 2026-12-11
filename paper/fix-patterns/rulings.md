# A18 owner rulings on labeller disagreements

*Owner, 2026-12-11: every disagreement of the agreement sample (CODEBOOK §8) ruled as the A18 session recommended.*
`score.py` applies the table below to `labels.jsonl` (the first labels, kept unchanged) to give the final labels used in
`coverage.md`; agreement and κ are computed on the labels before the rulings. Rows: `| group | field | ruled value | reason |`.

| Group | Field | Ruled | Reason (codebook rule) |
|---|---|---|---|
| C-B25 | primary | P7 | B2: the case's conclusion and stage 3-a present `sampler-copy.diff` as the remedy, so it is a fix source (tier T); it drops the reference to slab memory of a discarded memtable, the P7 rule. |
| C-B25 | ledger | partial | §4: a ledger could only refuse further samples, i.e. the operator's legitimate profiling. |
| C-R12 | primary | P4 | P4 boundary clause: the case-text fix (case file :388) makes each queued entry small and bounded, so the existing count limit bounds the bytes. |
| H-batched-listing | primary | P3 | B5: the call-wide sum of the per-path budgets is the part that stops the OOM (the first path still overspends); P1 part noted. |
| C-U8 | ledger | partial | §4: a ledger would refuse a concurrent SELECT JSON of a valid huge vector, a legitimate large request. |
| H-U6 | ledger | partial | §4: a node-wide budget filled by the non-reading connection refuses other users' normal responses until the purge. |
| HB-C7 | ledger | partial | §4: the attack requests are legal cap-size whole-row Gets; stopping the OOM refuses some of them. |
