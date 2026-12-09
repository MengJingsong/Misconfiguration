#!/usr/bin/env python3
"""Extract the design §2.3 capacity keys from the running RS's /conf XML (absent = code default, not in any xml)."""
import sys, xml.etree.ElementTree as ET
KEYS = ["hbase.hregion.memstore.mslab.enabled", "hbase.hregion.memstore.mslab.chunksize",
        "hbase.hregion.memstore.mslab.max.allocation", "hbase.hregion.memstore.chunkpool.maxsize",
        "hbase.hregion.memstore.chunkpool.initialsize", "hbase.regionserver.offheap.global.memstore.size",
        "hbase.regionserver.global.memstore.size", "hbase.regionserver.global.memstore.size.lower.limit",
        "hbase.hregion.memstore.flush.size", "hbase.hregion.memstore.block.multiplier",
        "hbase.regionserver.optionalcacheflushinterval", "hbase.server.thread.wakefrequency",
        "hbase.regionserver.flush.per.changes", "hbase.regionserver.maxlogs", "hbase.hregion.compacting.memstore.type",
        "hfile.block.cache.size", "hbase.regionserver.regionSplitLimit", "hbase.regionserver.region.split.policy",
        "hbase.regionserver.handler.count", "hbase.regionserver.executor.openregion.threads",
        "hbase.ipc.max.request.size", "hbase.ipc.server.max.callqueue.size", "hbase.namespace.quota.maxregions",
        "hbase.security.authentication", "hbase.security.authorization", "hbase.cluster.distributed",
        "hbase.tmp.dir", "hbase.rootdir", "hbase.unsafe.stream.capability.enforce", "hbase.wal.provider"]
props = {}
for p in ET.parse(sys.argv[1]).getroot().iter("property"):
    props[p.findtext("name")] = (p.findtext("value"), p.findtext("source"))
for k in KEYS:
    v = props.get(k)
    print(f"{k} = {v[0]!s}  [{v[1]}]" if v else f"{k} = (absent: code default)")
