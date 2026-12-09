#!/usr/bin/env python3
"""Extract the §2.3 capacity keys from the running RS's /conf XML (absent = code default, not in any xml)."""
import sys, xml.etree.ElementTree as ET
KEYS = ["hbase.server.keyvalue.maxsize", "hbase.client.keyvalue.maxsize", "hbase.ipc.max.request.size",
        "hbase.ipc.server.max.callqueue.size", "hbase.table.max.rowsize", "hbase.regionserver.handler.count",
        "hbase.hregion.memstore.flush.size", "hbase.hregion.memstore.block.multiplier",
        "hbase.regionserver.global.memstore.size", "hfile.block.cache.size", "hbase.hregion.memstore.mslab.enabled",
        "hbase.hregion.memstore.mslab.chunksize", "hbase.hregion.memstore.mslab.max.allocation",
        "hbase.hregion.compacting.memstore.type", "hbase.region.store.parallel.put.limit", "hbase.quota.enabled",
        "hbase.ipc.warn.response.size", "hbase.wal.provider", "hbase.server.allocator.pool.enabled",
        "hbase.server.allocator.buffer.size", "hbase.server.allocator.max.buffer.count",
        "hbase.security.authentication", "hbase.security.authorization", "hbase.cluster.distributed",
        "hbase.tmp.dir", "hbase.rootdir", "hbase.unsafe.stream.capability.enforce", "zookeeper.session.timeout"]
props = {}
for p in ET.parse(sys.argv[1]).getroot().iter("property"):
    props[p.findtext("name")] = (p.findtext("value"), p.findtext("source"))
for k in KEYS:
    v = props.get(k)
    print(f"{k} = {v[0]!s}  [{v[1]}]" if v else f"{k} = (absent: code default)")
