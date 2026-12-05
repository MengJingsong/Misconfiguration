# C1 stage 2, session 2 (2026-12-05) — notes as I go

- Freeze checked: sha256 of §1–§2 = 1c97d912af20…0f9 (matches the stated hash and the repo copy).
- pc99 lock taken 2026-12-05 14:24 MST. No lock, no driver PID file and no process of ours found on arrival.
- Reconstruction: batch `harness/spec-main.txt` ran to completion on 2026-12-03 (batch.log "BATCH DONE" 13:43 MST);
  all 28 run folders (R0, T2G-1..3, CA-1..3, CB-1..3, I1-1..3, RM2G-1..3, T4G-1, T8G-1, T16G-1, Tdef-1..3,
  D2G-1, D8G-1, D16G-1, Ddef-1, I2-1..3) have complete endpoint.txt and run.log ("done; leftover: 0").
  Dumps of T2G-2/3, T4G-1, RM2G-1..3 were analysed (dump-analysis.txt present for all) and deleted
  (deleted-dumps.txt); T2G-1's dump kept. => no rerun needed; this session only analyses and writes §3/§4.
- Analysis: `harness/summarize.py` (previous session) -> logs/summary-all.jsonl; `harness/kcheck.py` (this
  session: k by timing, exit timing, probe around the OOM) -> logs/kcheck-oom-runs.jsonl.
- Session 2 end (2026-12-05): §3/§4 written; no process of ours on pc99; lock removed; data left /mydata/jingsong-oom/C1 ≈ 4.1 GB.
