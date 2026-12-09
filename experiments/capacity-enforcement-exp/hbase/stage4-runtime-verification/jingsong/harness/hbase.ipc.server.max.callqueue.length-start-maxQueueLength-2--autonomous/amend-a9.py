# Stage-4 o46: adds amendment A9 (after cluster attempt 1) to case-amended.md -> freeze 2. Usage: amend-a9.py <file>
import sys
p = sys.argv[1]; s = open(p).read()
anchor = "**B3b. Knobs.**"
text = """> **A9 (2026-12-08 19:45 EST, after cluster attempt 1 — runbook defect D1; predictions and conclusions unchanged; the
> cluster tier restarts from its beginning as attempt 2).** `conf-rs/hbase-site.xml` also sets
> `hbase.server.bootstrap.request_master_min_interval.secs` = 3600 and `hbase.server.bootstrap.request_master_interval.secs`
> = 3600. Reason: on a cluster with fewer RegionServers than `hbase.client.bootstrap.node.limit` (10), the RegionServer's
> `BootstrapNodeManager` calls the master's `getLiveRegionServers` (`ClientMetaService`) every 30–36 s and retries with
> back-off on failure (`BootstrapNodeManager.java:64-75, 113-157`). That RPC enters the master's general executor, so
> during a hold with a full queue it is rejected and adds to `exceptions.callQueueTooBig` beyond the client's count (attempt
> 1, arm A: server Δ 77 vs client 75; RegionServer log "failed to get live region servers from master …
> CallQueueTooBigException"), and with a non-full queue it would take a slot. The audit missed this background caller; the
> filed design allowed "one background call" for admission but A7 pinned the server counter to the client's count. With
> the poll pushed to ≥ 3600 s after RegionServer start, no background RPC reaches the general executor in any window.
> Validity (A8) adds: the RegionServer `/conf` shows the key at 3600. Bands, counts, timeline and the verdict mapping are
> unchanged; the frozen `analyze.py` is used unchanged on both attempts.
"""
assert s.count(anchor) == 1
s = s.replace(anchor, text + "\n" + anchor, 1)
open(p, "w").write(s)
