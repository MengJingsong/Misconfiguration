# hbase:B11 stage 3-b confirm runs — running notes (2026-12-09, pc89)

- 09:22 MST node lock `/mydata/s4/NODE-LOCK` taken (owner `jingsong-hbase-oom B11 … stage3b-confirm Wed Dec 9 09:22:21 AM MST 2026`);
  no java, no listener on 2181/16000–16030 before. `/mydata/jingsong-oom-hbase/U5/` not touched.
- Harness (repo `harness/`, node `/mydata/jingsong-oom-hbase/B11/harness/`): `B11Acl.java` (grants, ACL checks, no-grant
  stream), `confirm-run.sh` (from stage 2's `run.sh`), `confirm-batch.sh`, `confirm-spec-hc.txt`, `confirm-spec.txt`.
  Stage-2 files unchanged. Runs in `/mydata/jingsong-oom-hbase/B11/runs/confirm-*`; driver log `B11/batch.log`.
- 09:26 premise check `confirm-HC-acl` started (tiny loads).
- 09:28 HC done: ACL checks 8/8 as expected; writer 3/3 1 MiB puts OK; nogrant 2,955/2,955 1-cell puts DENIED at prePut; RS up, node clean.
- 11:28 main batch `confirm-spec.txt` started (confirm-a-1..3, confirm-b-1..3; HPROF=1).
- 09:37 arm (a) done: confirm-a-1/2/3 RS exits +9.7/+23.8/+23.8 s after GO, OOM thread regionserver/pc89:16020 in generateCallInfoMap:253 (hprof) in all three; arm (b) running.
- 09:39 confirm-b-1: RS exit +8.6 s after GO; 8 puts sent (4 DENIED, 4 in flight); OOM thread regionserver/pc89:16020 in TextFormat builder growth under the heartbeat (builder char[268,450,750] 'region {' = MutateRequest); handler 29 in markComplete:221.
- 09:45 batch done: confirm-b-2 +37.6 s (127 sent, 123 DENIED), confirm-b-3 +22.5 s (63 sent, 59 DENIED); same OOM thread/frames; all leftovers clean; excerpts copied to logs/confirm-*/; lock released 09:45; B11.md section '3-b confirm runs (2026-12-09)' written.
