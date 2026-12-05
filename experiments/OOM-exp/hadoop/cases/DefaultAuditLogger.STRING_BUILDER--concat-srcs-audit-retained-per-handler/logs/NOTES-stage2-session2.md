# Stage-2 session 2 notes (2026-12-05)
- Found: the detached batch driver (spec1.txt) of session 1 ran to completion on 2026-12-03 (BATCH DONE 14:53 MST):
  all 21 runs of spec1 + r0b are complete on pc91 (/mydata/jingsong-oom/U2/runs). No arm re-run in this session.
- Node lock taken 2026-12-05 14:24 MST. No processes of ours were running.
- Summary of all runs: logs/summary/summary.jsonl (harness/summarize.py), GC STW per 60 s: harness/gcstw.py.
- T-2G dumps were analysed and deleted in session 1 (dump-analysis.txt kept); t4g/ascii-1/greedy/a147 dumps kept,
  analysed in this session with harness/dump-analyze.sh (results in logs/<run>/dump-analysis.txt).
lock released Sat Dec  5 04:31:24 PM EST 2026
