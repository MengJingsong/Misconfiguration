# U4 stage-2 amendments and implementation notes (stage 2, 2026-12-06)

**Design amendments after the freeze: none.** Every arm, repetition, budget, control and intervention of §2.8 ran as
frozen on `pc72` (k₁ = 17 from T-2G run 1, recorded before the controls: k_B = ⌊0.7 × 16⌋ = 11, k_s = k₁ − 4 = 13).

Implementation notes (not design changes), each before the readings it affects:

- **N1 (16:27–16:50 MST, harness).** `dump-analyze.sh` was rewritten twice: after R0 (its jhat histogram parse returned
  nothing and jhat's `root()` returned empty paths) and after T-2G run 1 (the walk of `SerialNumberManager.USER`'s tables
  used `heap.forEachObject` with a class name, which jhat rejects; replaced by a `select … where s.name == 'USER'` query; and
  `run.sh` looked for the wrong pattern before deleting a dump, so T-2G runs 1–2 kept theirs). T-2G run 1's dump was
  re-analysed with the fixed query, then deleted; run 2's dump likewise. The fixed scripts were installed with an atomic
  `mv` between runs. Readings are unaffected: the counts of `char[786432]`, their referrers and the edit buffers came from
  the first version as well.
- **N2 (R0, design §2.5 step R0).** The per-length counts of R0 (a), (c), (d) (`char[786432]` = 56, 56, 168; `byte[67108864]`)
  were taken from `jmap -dump:live` dumps (R0 is a diagnostic run; the design names "the dump" as the source of per-length
  counts), analysed and deleted. The class histograms of every phase were taken twice in a row (two full GCs).
- **N3 (all runs).** The attacker's `--check` (`getAclStatus` of the directory) runs after call 1 and once after the last
  call (after the endpoint and the `--after-oom` calls in the T arms, before the hold), as §2.5 lists; it is a 44 MB reply
  and is logged as `check` lines, not as calls.
- **N4 (all runs).** The `-XX:+HeapDumpOnOutOfMemoryError` flag was set in every 2 and 4 GiB run, controls included (§2.3
  "in the 2 and 4 GiB arms"); it writes a dump only on an OOM.
- **N5 (2026-12-06 20:14 MST, a second fresh stage-2 session took over; the first session's agent had stopped, its
  detached driver kept running and lost no run).** At hand-over, 18 runs were done (r0 … t4g, t8g ending) and t16g,
  tdef-1..3, a125 were queued; the budget of §2.7 (≤ 30 runs, ≤ 10 h of node time from 16:16, i.e. until 02:16 on
  2026-12-07) holds for the whole queue (≈ 3.5 h estimated), so nothing was cut. Because time allows, the two optional
  repeats of RS-E that §2.8 lists ("1 (3 if time)") were appended to the node's `spec-main.txt` (rse-2, rse-3; same line
  as rse-1), before any of them ran: 25 runs in all. No change to load, arms, constraints or budgets. The repository copy
  of `harness/spec-main.txt` is replaced by the node's full spec at filing.
- **N6 (2026-12-07 00:03 MST, A125 dump analysis; instrument only).** `run.sh` passes the name length `LEN` to
  `dump-analyze.sh`, which a125's spec line leaves at 786,432, so in A125 (16-character names) the per-length queries
  count names of the wrong length. The histogram, the `SerialNumberManager` table counts and the byte[]/char[] length
  queries had finished (`USER` 11,431,508 entries) when the JavaScript walk of both 11.4 M-entry tables had run 30 min
  without adding information (it would report 0 long names and the `baseCount` already read). That `jhat` (PID 23047, our
  own) was stopped by PID; the remaining queries returned empty, `run.sh` recorded the dump's size and sha256 prefix and
  deleted it as for every run. The holder reading of A125 rests on its live end histogram and the dump histogram.
