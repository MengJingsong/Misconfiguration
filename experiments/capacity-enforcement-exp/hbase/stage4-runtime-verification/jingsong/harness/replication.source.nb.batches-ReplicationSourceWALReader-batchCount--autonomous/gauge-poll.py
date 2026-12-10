#!/usr/bin/env python3
"""Read A's replication buffer gauge source.walReaderEditsBufferUsage from the RS /jmx servlet (port 16230).

measure-lib's attach jmx/poll cannot read it: the attribute name contains '.', which the helper treats as a
composite-data path ('source not found'); see lessons. Usage:
  gauge-poll.py once                 -> prints the value or NA
  gauge-poll.py poll SECONDS OUT.tsv -> 1 s samples 'epoch_ms<TAB>value' (NA for an unreadable sample)
"""
import json
import sys
import time
import urllib.request

URL = 'http://localhost:16230/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication'
KEY = 'source.walReaderEditsBufferUsage'


def read():
    try:
        with urllib.request.urlopen(URL, timeout=5) as r:
            beans = json.loads(r.read().decode())['beans']
        return str(int(beans[0][KEY]))
    except Exception:  # noqa: BLE001 - an unreadable sample is NA, never the previous value
        return 'NA'


if sys.argv[1] == 'once':
    print(read())
else:
    secs, out = int(sys.argv[2]), sys.argv[3]
    with open(out, 'w') as f:
        f.write('epoch_ms\t%s\n' % KEY)
        t0 = time.time()
        while time.time() - t0 < secs:
            t = time.time()
            f.write('%d\t%s\n' % (int(t * 1000), read()))
            f.flush()
            time.sleep(max(0.0, 1.0 - (time.time() - t)))
