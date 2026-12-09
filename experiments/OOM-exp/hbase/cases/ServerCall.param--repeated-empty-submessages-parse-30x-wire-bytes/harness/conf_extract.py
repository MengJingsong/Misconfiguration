#!/usr/bin/env python3
"""Extract the §2.4 capacity keys (hbase:B4) from the running RS's /conf XML (absent = code default, not in any xml)."""
import sys, xml.etree.ElementTree as ET
KEYS = ["hbase.ipc.max.request.size", "hbase.ipc.server.max.callqueue.size", "hbase.ipc.server.max.callqueue.length",
        "hbase.regionserver.handler.count", "hbase.master.handler.count", "hbase.ipc.server.callqueue.handler.factor",
        "hbase.netty.worker.count", "hbase.netty.rpcserver.allocator", "hbase.server.netty.writable.watermark.low",
        "hbase.server.netty.writable.watermark.high", "hbase.quota.enabled", "hbase.security.authentication",
        "hbase.security.authorization", "hbase.rpc.server.impl", "hbase.cluster.distributed", "hbase.tmp.dir",
        "hbase.rootdir", "hbase.unsafe.stream.capability.enforce"]
props = {}
for p in ET.parse(sys.argv[1]).getroot().iter("property"):
    props[p.findtext("name")] = (p.findtext("value"), p.findtext("source"))
for k in KEYS:
    v = props.get(k)
    print(f"{k} = {v[0]!s}  [{v[1]}]" if v else f"{k} = (absent: code default)")
