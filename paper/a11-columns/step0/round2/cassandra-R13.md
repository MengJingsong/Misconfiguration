# Cassandra R13 — OOM at the shipped default heap? (A11 check, batch 2)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CASE` = `REPO/experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion.md`;
`3B` = `REPO/experiments/OOM-exp/cassandra/stage3b-client-trigger/R13.md`;
`IDX` = `REPO/experiments/OOM-exp/cassandra/cases/_INDEX.md`;
`DRAFT` = `REPO/paper/a11-columns/default-heap-draft.md`.

## Draft

- Category: **not run at default**, "Default run at": – (`DRAFT:44`, source `CASE:588`, evidence "… loss in the other 2/3 (the node would resolve 31,744 MiB ) | yes |").
- Check reason (`DRAFT:114`): "index row silent; from case file".

## Proposed

**`not run at default`** (confirm the draft).

The budget search stopped at **16 GiB heap** (16,384 MiB, ≈ half the shipped 31,744 MiB): heap OOM 1/3, GC service loss
(STW ≥ 99 % over ≥ 180 s) without OOM 2/3, each run cut at a 300 s hold. The draft's "31,744 MiB" token is the V7 row's remark
"(the node would resolve 31,744 MiB)", not a run.

Nothing at 16 GiB carries over to 31,744 MiB:
1. the load scales with the heap: the admitted requests are set by the in-flight limit heap/10 (14 at 2 GiB, 58 at 8 GiB, 116 at 16 GiB), and the 16 GiB step already needed N = 128 connections; 31,744 MiB would need ≈ 2× that, never run;
2. the 16 GiB runs were cut by the 300 s hold (2/3 ended "no OOM by the hold end" in back-to-back Full GCs).

Neither the 1/3 OOM (at a heap below the default) nor the 2/3 service loss can be read as the default's outcome.

## Budget actually run

| Run | Heap | Direct | Result |
|---|---|---|---|
| T (P2) ×3 (verified arm) | 2 GiB | auto 15,872 MiB | heap OOM 3/3 |
| P4 ×3 | 4 GiB | auto 15,872 MiB | heap OOM 3/3 |
| P8 ×3 | 8 GiB | auto 15,872 MiB | heap OOM 3/3 (largest heap failing every time) |
| P16-1..3 (N = 128, 300 s hold) | 16 GiB | auto 15,872 MiB | heap OOM 1/3; GC service loss 2/3 |
| 31,744 MiB heap | — | — | never run |

Heap endpoint; direct (frames, Netty) stayed far below 15,872 MiB ("competing endpoint only", `CASE:177`). B9 trap: the 15,872 MiB in R13 is only the direct limit.

## Deciding quotes

- `CASE:20-21`: "capping in-flight at one request survived **0/3**. Budget search: 4 GiB 3/3, **8 GiB 3/3**, 16 GiB OOM 1/3 and GC" / "service loss 2/3. aarch64 (m400) only."
- `CASE:219-222`: "`cassandra-env.sh` would resolve heap = 31,744 MiB and" / "`MaxDirectMemorySize` = 15,872 MiB for this node; with a hand-set heap the direct limit stays 15,872 MiB." / "**Budgets:** heap 2 GiB (ideal), then 4, 8 and 16 GiB (upward search); …"
- `CASE:204` (limits table): "| 16 GiB | 1,717,986,918 | 429,496,729 | 14,736,433 | 116 | — | — |" (global in-flight heap/10, per IP heap/40, 116 admitted requests)
- `CASE:511`: "| P16-2 | 16 G / P / 128, no dump | **GC service loss** for the rest of the hold (STW 99–100 % over the 60/120/180 s before the hold end, `stw.py`; heap 16,292–16,361 MiB after every Full GC from +90 s), no OOM by the hold end (300 s); SIGTERM ignored, SIGKILL by `run.sh` 60 s later | …"
- `CASE:578`: "| P, 16 GiB, N = 128, no dump | P16-1..3 | heap OOM 1/3; GC service loss (STW ≥ 99 % over ≥ 180 s) 2/3 | budget search: boundary (OOM intermittent) |"
- `CASE:588` (V7): "Budget search: 4 GiB OOM 3/3, **8 GiB OOM 3/3** (largest budget failing every time), 16 GiB OOM 1/3 with GC service loss in the other 2/3 (the node would resolve 31,744 MiB) | yes |"
- `CASE:619-622`: "At 16 GiB (116 admitted, 39–59 NTR threads in the build) the heap reached 16.3 GiB after every Full GC in all three" / "runs, but only one allocation failed inside the 300 s hold; … 8 GiB is the largest heap that failed 3/3; 16 GiB is the" / "boundary where the endpoint turns into service loss with intermittent OOM, as B14 saw at 8 GiB."
- `3B:23`: "| Environment | single node, 2 GiB; 4 and 8 GiB 3/3; 16 GiB OOM 1/3 + GC service loss 2/3 | — | No fault, restart or diagnostic aid in the test arm. |"
- `3B:78`: "| Budget (V7, as the verified arm) | heap 2 GiB (`-Xms2G -Xmx2G`, G1, region 16 MiB), direct auto 15,872 MiB, …" (3-b ran only 2 GiB)
- `IDX:133`: "fails 3/3 up to 8 GiB, 1/3 at 16 GiB"

## Conflicts and resolution

1. **Keyword hit "31,744 MiB" and "yes" in `CASE:588`.** That row states what the node *would* resolve; the "yes" is the V7-met column. No run at 31,744 MiB exists. The draft already chose `not run at default`; confirmed.
2. **Would `boundary below default` or `mixed / conditional` fit?** `boundary below default` needs a no-OOM reading at the default (as C10, U10); there is none. `mixed / conditional` would describe the 16 GiB step, which is below the default. So `not run at default`; the 16 GiB result belongs in the evidence text ("largest heap run 16 GiB: OOM 1/3, GC service loss 2/3 within a 300 s hold").
3. **Paper use:** on machines whose shipped heap is ≤ 8 GiB (RAM ≤ 16 GiB) it fails 3/3 as shipped; this is the "X GiB" statement, not a default-heap reading.

## Confidence

**High.**
