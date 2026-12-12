# C-B8 FX run — amendments (mechanics only)

Design: `paper/fix-patterns/fix-arms/C-B8/FX-design.md` (freeze sha256 701e8b55…f806 verified 2026-12-11 20:48 MST;
fx.diff e27c2674…f355 verified). No load, arm, prediction or threshold was changed.

## AM1 (2026-12-11 20:50 MST, before any run) — driver wait pattern excludes its own PID
§6 gives the wait pattern `^bash harness/(batch-fx|arm3)\.sh`. Applied literally, `batch-fx.sh` matches itself and
would wait forever. The driver matches the pattern against `ps -eo pid=,args=` with its own PID removed.

## AM2 (2026-12-11 20:50 MST, before any run) — order if t-1 does not OOM but t-2 does
§8 says: t-1 OOM → `fx-1, t-2, fx-2, t-3, fx-3`; t-1 and t-2 both start → stop. It does not give the order when t-1
starts and t-2 OOMs. The driver then runs `fx-1, fx-2, t-3, fx-3` (same runs, t-2 already done). Only used if that
case arises (see RESULTS.md).

## AM3 (2026-12-11 20:50 MST, before any run) — collect.sh JVM-arguments excerpt
The original `collect.sh` reads the JVM arguments line from run `cal1`, which does not exist here; it reads it from
the first run of this batch instead. Excerpt only.

## Note (no change) — patched classes compiled without `-g`
The frozen javac command (§2 step 3) has no `-g`, so the 8 replaced `CommitLogReplayer*` classes carry no
local-variable table (class files 10-30 % smaller than the ant-built ones). Behaviour is unchanged; log lines emitted
from `CommitLogReplayer` itself may show a missing line number. The design's checks (sha, javap call, entry count) pass.

## Note (no change) — driver mechanics implementing §8
The driver checks the node-time cap (lock time + 1.5 h = 22:18:54 MST) before each run, the `$B/STOP` file, and the
§8 validity items per run (jar sha + count 1, two `max=2147483648 swap.max=0` lines, n > 0 sstables removed,
`remaining Data.db: 0`, `Replaying seen`), rerunning an invalid run once as `<id>b`.
