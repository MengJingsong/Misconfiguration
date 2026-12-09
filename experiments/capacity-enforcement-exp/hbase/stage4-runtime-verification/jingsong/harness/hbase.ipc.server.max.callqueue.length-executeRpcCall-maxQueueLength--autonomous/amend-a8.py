#!/usr/bin/env python3
"""Stage-4 o44: insert amendment A8 (2026-12-08, after cluster attempt 1) into case-amended.md (freeze 2).
Usage: amend-a8.py <case-amended.md (freeze 1)> <out>. A8 goes right after A6 (before **B3h. Controls.**)."""
import sys

A8 = """
> **Stage-4 amendment A8 (2026-12-08 18:37 EST, after cluster attempt 1; instrument, B3d/A5 and A6; runbook defect D1).**
> Cluster attempt 1 found that the A5 memory reading (histogram `Total`) can include a transient that has nothing to do
> with the cap: every RegionServer report (`hbase.regionserver.msginterval`, 3 s, `HRegionServer.java:649`) builds its
> task list with `TaskMonitor.getTasks()` (`HRegionServer.java:1580`), which clones every RPC handler status
> (`TaskMonitor.java:224-229`); the clone calls `generateCallInfoMap()` (`MonitoredRPCHandlerImpl.java:55-60, 230-255`),
> which renders each running call's request with `param.toString()` — a protobuf text dump of a `MutateRequest` holding a
> 4 MiB value. While a report is being built, about 30 MiB of `char[]` per running handler is live, so a histogram that
> falls in that interval reads ~120 MiB high in `[C` (attempt 1, arm A: `[C` 5.7 → 127.7 MB at P, back to 5.8 MB at
> P2). This was missed by the audit; it changes no prediction. **Fix:** the memory reading ΔM of A5/A6 (M1 at P and P2,
> M2 at DRAIN, M3 slope) is the live-histogram **`[B` bytes** (the instrument the case filed in B3d), not `Total`;
> `Total` is recorded only. The text dump can make one transient `byte[4194304]` live at a reading (attempt 1, arm A:
> `[B` P − P2 = 4,194,320 B); the +16 MiB upper allowance of A6 already covers it. Bands, held counts, slope band and
> verdict mapping of A6 are unchanged (the per-call object allowance only widens the upper bound). Analysis script
> `analyze-a8.py` (= `analyze.py` with that one change; known-answer inputs `known-answer-a8/`, incl. a case with a
> +120 MiB non-`[B` transient); the frozen `analyze.py` is kept and run beside it. **The cluster tier restarts from its
> beginning (attempt 2: all six arms) under this freeze; attempt 1 is reported in the results (§3, §4) and not used
> for the verdict.** The unit tier is unaffected (its readings stand under freeze 1).
"""


def main(src, dst):
    t = open(src).read()
    i = t.index("**B3h. Controls.**")
    t = t[:i] + A8.lstrip("\n") + "\n" + t[i:]
    open(dst, "w").write(t)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
