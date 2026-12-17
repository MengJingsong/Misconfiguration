# HBase B4 — OOM at the shipped default heap? (A11 check, second batch)

Paths below: `REPO` = /proj/misconfiguration-PG0/git-repos/Misconfiguration;
`CDIR` = `REPO/experiments/OOM-exp/hbase/cases/ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes`;
`CASE` = `CDIR/ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes.md`;
`3B` = `REPO/experiments/OOM-exp/hbase/stage3b-client-trigger/B4.md`;
`IDX` = `REPO/experiments/OOM-exp/hbase/cases/_INDEX.md`.

## Draft

- Category: **mixed / conditional** (`REPO/paper/a11-columns/default-heap-draft.md:101`, source `IDX:18`).
- Check reason (`default-heap-draft.md:136`): "index clauses ambiguous or disagree (no – service loss only, no – survives)"; other sources: "case: no – service loss only, no – survives, yes; 3-b: mixed / conditional, no – service loss only, no – survives, yes".

## Proposed

**`mixed / conditional`** (confirm the draft; fix the evidence text): at the shipped 30.0 GiB heap the **RegionServer** has **no OOM 0/6** (GC service loss: old gen full, 100 % STW windows, plus a ZooKeeper-expiry or `YouAreDeadException` abort line in 6/6, the JVM thrashing on until the 30-min cap); the **HMaster** has a **heap OOM 1/3** (`Java heap space` + shipped `kill -9`, T-M-def-3, +536.7 s) and GC service loss 2/3.
If the owner reads the row per the case's main target (the RegionServer), the RS-only category is `no – service loss only` (0/6); the 1/3 HMaster OOM is what makes it mixed. Not `yes` (no daemon ≥ 2/3), not `no – survives` (nothing survived in service).

## Budget actually run

All default arms: victim daemon with no `-Xmx` → **MaxHeapSize 32,210,157,568 B = 30.0 GiB** (CMS, pc85 125 GiB); the non-victim daemons also at 30.0 GiB. Heap endpoint.

| Arm | Daemon | Load | Result |
|---|---|---|---|
| T-def-1..3 | RS | 8 × 256 MiB frames on 8 connections | no OOM 0/3 within 1,800 s; STW 1.00; abort line 3/3 |
| T-def16-1..3 (pre-declared k = 16 escalation) | RS | 16 × 256 MiB | no OOM 0/3 within 1,800 s; abort line 3/3 |
| T-M-def-1..3 | HMaster | 8 × 256 MiB | heap OOM 1/3 (T-M-def-3, +536.7 s); 2/3 none within 1,800 s; ZK-expiry abort line 3/3 |
| I1-def | RS (intervention build) | 8 × 256 MiB | refused, no OOM |

Smaller heaps: RS 2 GiB 5/5, 4 GiB 1/1, 16 GiB 1/1 (4 frames); 8 GiB (2 frames) service loss; HMaster 2 GiB 3/3.

## Deciding quotes

- `IDX:18`: "shipped default 30.0 GiB: no RS OOM 0/6 (8 and 16 concurrent 256 MiB frames, 100 % STW), but the RS is lost without OOM 6/6 (full-GC thrash, then a ZooKeeper-expiry or `YouAreDeadException` abort at +137–425 s; ≈ 24 % of another user's gets served, mostly before the first failure), HMaster OOM exit 1/3 and ZooKeeper-expiry abort in the other 2/3"
- `CASE:11` (Verdict): "at the shipped 30.0 GiB default heap service loss without OOM at the RegionServer 0/6, HMaster exit 1/3"
- `CASE:598-599`: "**32,210,157,568 B (30.0 GiB)** with / no `-Xmx` (T-def, I1-def, T-M-def, T-def16; = the shipped default, ¼ of RAM; the design's "≈ 31.2 GiB" is this value)"
- `CASE:662` (T-def-1): "**none within 1,800 s: service loss** (O5) | … old gen 28,804/28,804 MiB, heap 30,526.7 MiB after every late full GC; 19 full GCs (12 failures); STW 1.00 … stopped by `kill -9` after the budget, no OOM line"
- `CASE:666` (T-def16-1..3): "**none within 1,800 s: service loss** (O5) 3/3 | 16 attacking channels … stopped by `kill -9` after the budget, no OOM line"
- `CASE:671` (T-M-def-1..3): "**heap exit 1/3** (T-M-def-3 +536.7 s); T-M-def-1, -2 none within 1,800 s (O5) | … T-M-def-3: 5 full GCs (3 failures), last 29,959.6 → 29,957.6 MiB, then `Java heap space` + `kill -9` at +536.7 s"
- `CASE:713` (Correction 2026-12-09): "at the shipped 30.0 GiB heap the RegionServer had no OOM in 0/6 runs but was lost in 6/6: full-GC thrash, then a ZooKeeper-expiry abort (T-def-1, T-def-2, T-def16-1) or a `YouAreDeadException` abort (T-def-3, T-def16-2, T-def16-3), at +137–425 s after the last byte; the HMaster exited on OOM (`kill -9`) in T-M-def-3 and aborted on ZooKeeper expiry in all three T-M-def runs."
- `CASE:739`: "At the shipped 30.0 GiB default heap the RegionServer did not reach the OOM within the 30-min budget with 8 or with 16 concurrent 256 MiB frames (0/6): … the JVM ran back-to-back full GCs (17–23 per run, 60-s windows at 100 % stop-the-world) that each left ≈ 190 MiB of the young generation free, so the parses crept on … The HMaster at the same heap exited 1/3 (+537 s) and stalled 2/3."
- `3B:115-117`: "Each time the JVM did not / exit: the event loops went on parsing through full GCs until the harness's `kill -9` at the end of the 30-min budget / (T-M-def-3 exited by OOM at +537 s)."
- Raw log `CDIR/logs/T-M-def-3/master-vm-pid3219531.oom.txt:2-4`: "# java.lang.OutOfMemoryError: Java heap space / # -XX:OnOutOfMemoryError="kill -9 %p" / #   Executing /bin/sh -c "kill -9 3219531"..."

## Conflicts and resolution

1. **"no – service loss only" vs "no – survives" vs "yes".** "survives" is from the controls (C1, C2) and I1; "service loss" is the RS 0/6 and HMaster 2/3; "yes" is the HMaster 1/3 and the ≤ 16 GiB OOMs. At 30.0 GiB the A11-relevant outcomes are RS 0/6 OOM + HMaster 1/3 OOM → mixed.
2. **The RS "abort" is not an OOM.** The abort lines are ZooKeeper session expiry / `YouAreDeadException` caused by the GC pauses; the RS JVM kept thrashing (no exit) until the harness `kill -9` at the 30-min cap, no `OutOfMemoryError` line (`CASE:662`, `:666`; `3B:115-117`). That is `no – service loss only` for the RS (the daemon is unusable and has declared itself aborted, but no OOM error).
3. **HMaster OOM came after its own abort line.** In T-M-def-3 the ZooKeeper-expiry `ABORTING master` line is at 12:30:20 UTC (`CDIR/logs/T-M-def-3/endpoint.txt`, victim log line 346), ≈ +309 s after the last byte (`3B:112` table: "+427 / +455 / +309 s"), and the `Java heap space` + `kill -9` at +536.7 s. So the HMaster was already aborting when it OOMed. It is still a heap OOM at the shipped heap (1/3), but weaker than an OOM in service.
4. **Cut short by a time cap.** RS and HMaster non-OOM runs ended at the 30-min budget with the old gen full and parses still creeping on (`CASE:739`), so an OOM later cannot be excluded; recorded as "no OOM within 1,800 s". The load was scaled (8 and the pre-declared 16 frames; "8 frames already demand 60–66 GiB against a 30 GiB heap", `3B:84`), so the non-OOM is not from too little load but from GC throttling the parses.

## Conditions (flag)

- The 1/3 OOM is at the HMaster, not the RegionServer; the paper should not cite B4 as "RS OOM at the shipped heap".
- Unauthenticated raw-RPC frame under the open default (`simple` auth); not pre-auth under Kerberos (`IDX:18` 3-b column).

## Confidence

**High** on the readings; **medium-high** on `mixed / conditional` (alternative: `no – service loss only` if the owner scores only the RegionServer, or treats an OOM after the abort line as not counting).
