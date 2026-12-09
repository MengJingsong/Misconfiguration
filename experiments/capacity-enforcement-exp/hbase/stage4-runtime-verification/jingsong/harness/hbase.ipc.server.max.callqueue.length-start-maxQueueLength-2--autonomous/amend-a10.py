# Stage-4 o46: adds amendment A10 (after cluster attempt 2) to case-amended.md -> freeze 3. Usage: amend-a10.py <file>
import sys
p = sys.argv[1]; s = open(p).read()
anchor = "**B3b. Knobs.**"
text = """> **A10 (2026-12-08 20:15 EST, after cluster attempt 2 — runbook defects D2 and D3; predictions and conclusions
> unchanged; the cluster tier restarts from its beginning as attempt 3).** (a) `conf-rs/hbase-site.xml` also sets
> `hbase.hfile.compaction.discharger.interval` = 3600000. Reason: every arm restarts on the same data dir, so on every
> third start the RegionServer compacts `hbase:meta` (3 store files); the `CompactedHFilesCleaner` chore (period 120 s,
> `HRegionServer.java:2212`) then archives the compacted files about 120 s after the RegionServer starts, inside the hold
> window, and `HStore.reportArchivedFilesForQuota` (`HStore.java:2423-2447`) calls the master's `ReportFileArchival`
> (`HRegionServer.java:4078-4092`), a general-executor RPC. A diagnostic arm with the master's `RpcServer` at TRACE
> (`cluster-run.sh diag`, not a measured arm) listed every request header: in the hold window only `CreateTable` and
> one `ReportFileArchival` (120 s after RegionServer start); `RegionServerReport` goes to the report executor. Attempt 2:
> arms A and B (meta compaction at start) read server Δ `callQueueTooBig` 76 / 61 against the client's 75 / 60, arms
> without a compaction exact. With the chore pushed to 3600 s no RegionServer RPC other than `RegionServerReport`
> reaches the master in any window. (b) The A9 validity check piped `curl` into `grep -q` under `pipefail`; on a match
> `grep` exits first and `curl` returns 23, so every attempt-2 arm was marked INVALID although the RegionServer `/conf`
> held the value (no bootstrap warning in any arm). The check now saves the RegionServer `/conf` to `rs-conf.xml` and
> greps the file; validity also requires the discharger interval at 3600000. Bands, counts, timeline and the verdict
> mapping are unchanged; the frozen `analyze.py` is used unchanged on all attempts.
"""
assert s.count(anchor) == 1
s = s.replace(anchor, text + "\n" + anchor, 1)
open(p, "w").write(s)
