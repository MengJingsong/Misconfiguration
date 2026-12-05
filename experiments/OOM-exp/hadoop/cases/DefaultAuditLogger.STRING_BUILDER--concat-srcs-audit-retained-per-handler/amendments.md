# U2 stage-2 amendments (recorded 2026-12-03 14:13 EST, before any reading)

A1 (2026-12-03, before R0): the 600 s end hold stays for T-2G and CA (their predictions are about pinning and
flatness over the hold). For CB and I1 the hold is 120 s, and for the upward-search and supporting arms (T-4G, T-8G,
T-16G, T-def, T-2G-ascii, A147, A-greedy) 180 s. Reason: the 4 h stage-2 cap (the design's own budget is 6 h of node
time). CB and I1 predict no retention per call (heap after GC back to B); any retention would still show in the
end-of-hold class histogram. Arm order: R0, T-2G x3, CA x3, CB x3, I1 x3, then T-4G, T-8G, T-16G, T-def x1, T-2G-ascii,
A147, A-greedy as time allows; T-def x3 and I2 only if time remains.
Implementation note (not a design change): the attacker reads the serving handler of each call from the NameNode
log's terse exception line right after the reply (used for CA's stop rule: k_A distinct ACE handlers).
Harness fix (before readings): R0 attempt 1 (runs/r0) sent no call: the self-check refused ser = 128E + |trg proto| > W - 256 (the design's E leaves the target field's 3-20 B outside the 256 B allowance). Check relaxed to ser <= W - 128 (frame still < W: RPC headers ~110 B). Rerun as r0b.
k1 fixed (2026-12-03 12:28, after t2g-1, before controls): k1 = 3 (first OOM reply at call 3), k_h1 = 2 (handlers 9, 6 served ACE); CA stop rule k_A = max(1, floor(0.7*2)) = 1 distinct fat handler.
A2 (2026-12-05, stage-2 session 2, after all readings; no design change): session 1's detached batch driver finished
every arm of spec1.txt on 2026-12-03 (BATCH DONE 14:53 MST); session 2 re-ran nothing and only analysed. The heap dumps
of t4g, ascii-1, a147 and greedy are kept on pc91 as evidence (session-2 instruction) instead of being deleted after
analysis as §2.7 says; the three T-2G dumps had already been deleted by session 1 (analyses kept). I2 not run (optional).
