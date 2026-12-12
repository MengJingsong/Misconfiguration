# A18 option A, H-U2 FX run: amendments (instruments / mechanics only)

All recorded 2026-12-11 (MST on pc91) by the run agent. None touches loads, arms, predictions or thresholds.

- M1 (20:50, before any run): the frozen `spec-fx.txt` (six FX lines + the control, §3) was kept as written, and run as
  two consecutive batch files on the same driver script: `spec-1-ctl.txt` (line 1, control) and `spec-2-fx.txt`
  (lines 2-7). Reason: the stop rule D7 (no FX run if the control shows no OOM) needs the control read before the FX
  runs start; one batch would have started fx2g-1 automatically. Order and specs are unchanged. Two driver PIDs were
  recorded in the lock file (826145, 848700).
- M2 (20:50): the §6 guard in `run.sh` also rejects any arm name other than `T-2G` / `FX-*` (exit 4), so no arm outside
  §3 can run from this harness. No run hit the guard.
- M3 (21:02): a small helper `collect.sh` (on the node, `$B/collect.sh`) runs `summarize.py` and `gcstw.py` and copies
  the per-run excerpts into `$B/excerpts/<run>/`. Readings are those of the frozen instruments.
- Note (no change): the FX jar's uncompressed size differs from stock (17,972,402 vs 18,015,287 B) most likely because the eight
  `FSNamesystem*.class` files were recompiled with plain `javac` (javac default debug info `-g:source,lines`, while the Maven build uses full `-g`); entry count is
  the same (2,456), as §2 step 5 requires.
