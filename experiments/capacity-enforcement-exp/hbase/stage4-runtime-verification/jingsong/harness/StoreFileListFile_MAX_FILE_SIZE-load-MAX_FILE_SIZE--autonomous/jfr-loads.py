#!/usr/bin/env python3
"""o102: allocation events from `jfr print --json --events jdk.ObjectAllocationOutsideTLAB,jdk.ObjectAllocationInNewTLAB`.

Usage: jfr-loads.py <alloc.json>
Prints one line per allocation event whose stack contains StoreFileListFile.load (any overload),
then a summary line (last line, tab-separated):
  jfr_ok=<1|0> events_total=<n> big_total=<n events >= 1 MiB> load_events=<n> load_sizes=<comma list or ->
  load_lines=<comma list of the StoreFileListFile.load frame line numbers or ->
  load_big_events / load_big_sizes / load_big_lines: the same, only events with allocationSize >= 1 MiB
jfr_ok=0 when the file is missing, empty or not parseable (a failed instrument, never 'no event').
"""
import json
import sys

MIB = 1 << 20


def frames(ev):
    st = ev.get('values', {}).get('stackTrace') or {}
    return st.get('frames') or []


def main():
    path = sys.argv[1]
    try:
        doc = json.load(open(path))
        events = doc['recording']['events']
    except Exception as e:  # noqa: BLE001
        print(f'jfr_ok=0\tevents_total=NA\tbig_total=NA\tload_events=NA\tload_sizes=NA\tload_lines=NA\tload_big_events=NA\tload_big_sizes=NA\tload_big_lines=NA\terror={type(e).__name__}')
        return
    total = len(events)
    big = 0
    sizes, lines, bsizes, blines = [], [], [], []
    for ev in events:
        v = ev.get('values', {})
        size = int(v.get('allocationSize', 0))
        if size >= MIB:
            big += 1
        hit = None
        for fr in frames(ev):
            m = fr.get('method', {})
            t = (m.get('type') or {}).get('name', '')
            if t.endswith('StoreFileListFile') and m.get('name') == 'load':
                hit = fr
                break
        if hit is not None:
            cls = (v.get('objectClass') or {}).get('name', '?')
            print(f"LOAD type={ev.get('type')} size={size} class={cls} line={hit.get('lineNumber')} "
                  f"thread={(v.get('eventThread') or {}).get('javaName')} time={v.get('startTime')}")
            sizes.append(str(size))
            lines.append(str(hit.get('lineNumber')))
            if size >= MIB:
                bsizes.append(str(size))
                blines.append(str(hit.get('lineNumber')))
    print(f"jfr_ok=1\tevents_total={total}\tbig_total={big}\tload_events={len(sizes)}\t"
          f"load_sizes={','.join(sizes) or '-'}\tload_lines={','.join(lines) or '-'}\t"
          f"load_big_events={len(bsizes)}\tload_big_sizes={','.join(bsizes) or '-'}\tload_big_lines={','.join(blines) or '-'}")


if __name__ == '__main__':
    main()
