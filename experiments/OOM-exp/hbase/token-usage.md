# HBase phase 2, wave 1 — measured token use (A16)

*Written 2026-12-09 for `paper/TODO-ATC27.md` A16. Generated from the saved session transcripts by
[`transcript-tokens.py`](../../capacity-enforcement-exp/hbase/transcript-tokens.py); numbers not typed by hand.*

- **Source:** the wave-1 coordinating session `b9e28630-b1af-5560-af50-73b58ae17940` ("HBase phase 2, wave 1",
  2026-12-08 23:38 EST → 2026-12-09 11:48 EST) and its 44 sub-agent transcripts, in
  `~/.claude/projects/-proj-misconfiguration-PG0-git-repos-Misconfiguration/` on the session node (not in the repo).
  Rerun: `transcript-tokens.py <that dir>/b9e28630-b1af-5560-af50-73b58ae17940`.
- **Scope:** 11 cases (stage 1 and stage 2 each), 3-a and 3-b for the 10 cases that reached them (C10 is the retry),
  the B1 and B11 confirm runs, and the coordinating session. Wave-1 planning and triage before 23:38 and the owner-call
  write-ups in other sessions are not included.
- **Model:** every agent ran on the session's model (Opus); no API key, all on the subscription.

## Which number is "tokens"

Three numbers can be called "tokens"; they differ by up to 50×:

| Name here | What it is | Use |
|---|---|---|
| **Final context** | input + cache write + cache read + output of the agent's **last** API call, i.e. how full its context was at the end. This is what the Agent tool reports as `totalTokens` when an agent finishes (checked: equal to the token on two wave-1 agents). | Not a cost. **The "tokens" in `capacity-enforcement-exp/hbase/portability-log.md` and the rates in `hadoop/token-estimate.md` are this number.** |
| **Non-cached** | sum over all API calls of input + cache write + output | the part not served from the prompt cache |
| **Incl. cache reads** | sum over all API calls of input + cache write + cache read + output | everything the model processed; cache reads dominate (each tool call re-reads the whole context) |

## By stage

| Stage | Agents | Consumed, non-cached (M) | Consumed incl. cache reads (M) | Output (M) | Median per agent: non-cached / incl. cache reads (M) | Median final context (M) |
|---|---|---|---|---|---|---|
| 1 — pick and design | 11 | 4.41 | 143.24 | 1.23 | 0.39 / 12.58 | 0.30 |
| 2 — verify (on a node) | 11 | 63.29 | 393.79 | 1.60 | 5.38 / 36.30 | 0.19 |
| 3-a — JIRA check | 10 | 2.23 | 81.91 | 0.39 | 0.22 / 8.64 | 0.23 |
| 3-b — client trigger | 10 | 1.95 | 58.89 | 0.41 | 0.20 / 6.29 | 0.20 |
| 3-b confirm runs (B1, B11; on a node) | 2 | 0.97 | 13.37 | 0.10 | 0.48 / 6.68 | 0.22 |
| coordinating session | 1 | 1.79 | 64.11 | 0.31 | 1.79 / 64.11 | 0.24 |
| **Total** | 44 + coordinator | **74.64** | **755.31** | 4.04 | | |

## Per agent

| Agent (description as launched) | API calls | Non-cached (M) | Incl. cache reads (M) | Output (M) | Final context (M) |
|---|---|---|---|---|---|
| Stage 1 design OC-176 (rank 10) | 52 | 0.39 | 9.78 | 0.12 | 0.31 |
| Stage 1 design OC-181 (rank 5) | 64 | 0.41 | 14.92 | 0.11 | 0.35 |
| Stage 1 design OC-196 (rank 4) | 67 | 0.51 | 13.89 | 0.14 | 0.12 |
| Stage 1 design OC-219 (rank 3) | 64 | 0.40 | 12.58 | 0.12 | 0.33 |
| Stage 1 design OC-232 (rank 2) | 75 | 0.39 | 15.72 | 0.11 | 0.32 |
| Stage 1 design OC-243 (rank 8) | 79 | 0.43 | 17.23 | 0.12 | 0.36 |
| Stage 1 design OC-288 (rank 1) | 60 | 0.34 | 10.42 | 0.10 | 0.28 |
| Stage 1 design OC-309 (rank 9) | 55 | 0.36 | 10.38 | 0.10 | 0.30 |
| Stage 1 design OC-314 (rank 6) | 54 | 0.26 | 8.66 | 0.06 | 0.24 |
| Stage 1 design OC-411 (rank 7) | 62 | 0.36 | 11.99 | 0.10 | 0.30 |
| Stage 1 design OC-460 (rank 11) | 90 | 0.56 | 17.67 | 0.15 | 0.13 |
| Stage 2 verify hbase:B1 on pc75 | 99 | 2.55 | 21.33 | 0.11 | 0.33 |
| Stage 2 verify hbase:B11 on pc89 | 177 | 7.82 | 36.30 | 0.16 | 0.17 |
| Stage 2 verify hbase:B2 on pc91 | 233 | 5.38 | 50.39 | 0.19 | 0.25 |
| Stage 2 verify hbase:B3 on pc82 | 120 | 2.64 | 28.55 | 0.14 | 0.36 |
| Stage 2 verify hbase:B4 on pc85 | 216 | 10.29 | 46.44 | 0.17 | 0.19 |
| Stage 2 verify hbase:B6 on pc99 | 133 | 2.31 | 29.57 | 0.12 | 0.36 |
| Stage 2 verify hbase:B9 on pc99 | 189 | 5.07 | 40.06 | 0.16 | 0.17 |
| Stage 2 verify hbase:C10 on pc82 | 112 | 4.60 | 26.31 | 0.11 | 0.33 |
| Stage 2 verify hbase:C7 on pc75 | 171 | 6.70 | 36.37 | 0.15 | 0.16 |
| Stage 2 verify hbase:S8 on pc72 | 170 | 10.28 | 42.18 | 0.13 | 0.08 |
| Stage 2 verify hbase:U5 on pc89 | 168 | 5.64 | 36.28 | 0.16 | 0.15 |
| Stage 3-a JIRA check hbase:B1 | 43 | 0.18 | 5.79 | 0.03 | 0.19 |
| Stage 3-a JIRA check hbase:B11 | 61 | 0.25 | 10.03 | 0.04 | 0.25 |
| Stage 3-a JIRA check hbase:B2 | 48 | 0.19 | 6.85 | 0.03 | 0.20 |
| Stage 3-a JIRA check hbase:B3 | 36 | 0.18 | 5.22 | 0.03 | 0.20 |
| Stage 3-a JIRA check hbase:B4 | 52 | 0.28 | 9.58 | 0.05 | 0.28 |
| Stage 3-a JIRA check hbase:B6 | 60 | 0.21 | 8.89 | 0.04 | 0.22 |
| Stage 3-a JIRA check hbase:B9 | 45 | 0.20 | 6.47 | 0.04 | 0.21 |
| Stage 3-a JIRA check hbase:C7 | 72 | 0.26 | 11.70 | 0.05 | 0.25 |
| Stage 3-a JIRA check hbase:S8 | 54 | 0.25 | 8.98 | 0.04 | 0.25 |
| Stage 3-a JIRA check hbase:U5 | 53 | 0.24 | 8.39 | 0.04 | 0.24 |
| Stage 3-b client check hbase:B1 | 47 | 0.19 | 6.82 | 0.04 | 0.20 |
| Stage 3-b client check hbase:B11 | 42 | 0.23 | 6.63 | 0.06 | 0.22 |
| Stage 3-b client check hbase:B2 | 49 | 0.20 | 7.05 | 0.04 | 0.20 |
| Stage 3-b client check hbase:B3 | 35 | 0.16 | 4.09 | 0.03 | 0.17 |
| Stage 3-b client check hbase:B4 | 50 | 0.22 | 7.57 | 0.05 | 0.21 |
| Stage 3-b client check hbase:B6 | 38 | 0.17 | 5.09 | 0.03 | 0.18 |
| Stage 3-b client check hbase:B9 | 39 | 0.21 | 5.96 | 0.04 | 0.21 |
| Stage 3-b client check hbase:C7 | 27 | 0.18 | 3.58 | 0.04 | 0.19 |
| Stage 3-b client check hbase:S8 | 37 | 0.18 | 5.30 | 0.04 | 0.19 |
| Stage 3-b client check hbase:U5 | 44 | 0.22 | 6.80 | 0.05 | 0.22 |
| B1 3-b confirm runs on pc75 | 45 | 0.49 | 6.50 | 0.04 | 0.20 |
| B11 3-b confirm runs on pc89 | 41 | 0.48 | 6.87 | 0.06 | 0.24 |
| COORDINATOR (main session) | 302 | 1.79 | 64.11 | 0.31 | 0.24 |

## What this means

- **Final context is not a cost.** Stage-2 agents ran longest (100–470 min) yet end with the *smallest* final context
  (median 0.19 M) because their context was compacted; their consumption is the largest by far. So the per-step
  "tokens" in the HBase portability log, and the Hadoop estimate built from them (`hadoop/token-estimate.md`), measure
  context size, not spending, and cannot be compared with the consumption numbers above.
- **HBase phase 1 can be re-measured the same way.** Every HBase session since 2026-12-07 has its transcripts on the
  session node, so phase 1 can be counted with `transcript-tokens.py` too (stage-to-agent mapping by the agents'
  descriptions). **Hadoop cannot:** its work ran before 2026-12-06, and no transcripts from then are on this node.
