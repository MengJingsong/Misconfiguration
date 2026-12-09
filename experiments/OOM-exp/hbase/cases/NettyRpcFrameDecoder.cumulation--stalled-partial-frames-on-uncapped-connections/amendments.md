# C10 stage-2 amendments and harness fixes (dated; each written before the readings it affects)

The frozen design (§1–§2, sha256 `9fc42ff5…854a`) is unchanged. Items below are a clarification of how a design rule
applies on the node as found (A1) and harness fixes (H1–H2); none changes an arm, a budget, a load, a stop rule or a
prediction.

## A1 — `ulimit -n` as found and C_max (2026-12-09 09:05 UTC, before any valid reading)

- **Found (T-S-1a, 2026-12-09 09:00 UTC):** the login shells on pc82 have `nofile` 1024 soft / 1,048,576 hard, as the
  design expects, but the RegionServer JVM's own soft limit is **1,048,576** (`/proc/<rs>/limits`): HotSpot raises the
  soft `RLIMIT_NOFILE` to the hard limit at start (`-XX:+MaxFDLimit`, on by default on Linux). The design's estimate
  "C_max ≈ 370 with 1024" therefore does not apply on these nodes.
- **Rule kept as written:** C_max = ⌊0.6 × (RS soft `nofile` − RS open fds at the start of the run)⌋, computed per run
  from the measured values (≈ 628,000 at 2 GiB): the RS is never near `EMFILE` (D6 stays out of the way, the purpose of
  C_max), and C_max does not cut the ladder. The limit is left as found (owner question 3). Recorded per run in
  `run.log` and `out/rs-limits.txt`.
- **Attacker's own limit:** the attacker process (Python, started from a 1024-soft shell) raises its own soft
  `RLIMIT_NOFILE` to its hard limit at start, so that its own fd limit cannot cut its connections either (an attacker's
  own choice; not a server setting). Logged in the attacker's `START` line.

## H1 — attacker liveness test blocked (harness defect, 2026-12-09 09:03 UTC)

T-S-1 (first attempt, kept as `runs-invalid/T-S-1a`) stalled after the first bulk connection: the socket kept the 60-s
connect timeout, and Python polls for readability *before* a `recv(…, MSG_PEEK | MSG_DONTWAIT)` on a socket with a
timeout, so the 0.3-s liveness test blocked for 60 s. Fixed by making the socket blocking after connect
(`settimeout(None)`); the `MSG_DONTWAIT` peek then returns at once. The run was stopped and is invalid (no ladder, no
hold); T-S-1 is re-run from a clean start (one extra attempt for a harness failure, §2.7 stopping budget).

## H2 — patched-build classpath (2026-12-09 08:59 UTC, before any run)

`javac` for the intervention class needed `lib/client-facing-thirdparty/*` besides `lib/*` (the design's
`$($H/bin/hbase classpath)` includes both). Fixed in `harness/build-patched.sh`; the diff is the design's
(`harness/c10-stall-close.diff`).
