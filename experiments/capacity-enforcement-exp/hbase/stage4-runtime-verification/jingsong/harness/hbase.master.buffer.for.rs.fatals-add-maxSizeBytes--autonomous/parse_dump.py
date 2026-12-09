#!/usr/bin/env python3
"""Order 60, cluster tier: summarise the "Recent regionserver aborts:" section of the HMaster /dump page (stdin).
Only lines between the 'Recent regionserver aborts:' header and the next 'Logs' header are read, so WARN lines that
the page's log tail may echo are never counted. Prints key=value lines:
  section=found|missing  fake_headers=<n>  warmup_headers=<n>  index_lines=<n>  min_index=<i|NA>  max_index=<i|NA>
  contiguous=yes|no|NA  max_line_len=<n>
A header is '<timestamp> fake-rs,16020,1 reported a fatal error:'; an index line starts with 8 digits then 'x'."""
import re, sys

HDR_FAKE = re.compile(r'^\S+ fake-rs,16020,1 reported a fatal error:$')
HDR_WARM = re.compile(r'^\S+ warmup-rs,16020,1 reported a fatal error:$')
IDX = re.compile(r'^(\d{8})x')


def summarise(lines):
    state, fake, warm, idx, maxlen = 'before', 0, 0, [], 0
    for raw in lines:
        line = raw.rstrip('\r\n')
        if state == 'after':
            continue  # keep reading to the end (no SIGPIPE to curl)
        if state == 'before':
            if line.strip() == 'Recent regionserver aborts:':
                state = 'in'
            continue
        if state == 'in':
            if line.strip() == 'Logs':
                state = 'after'
                continue
            maxlen = max(maxlen, len(line))
            if HDR_FAKE.match(line):
                fake += 1
            elif HDR_WARM.match(line):
                warm += 1
            else:
                m = IDX.match(line)
                if m:
                    idx.append(int(m.group(1)))
    out = {'section': 'found' if state != 'before' else 'missing', 'section_closed': 'yes' if state == 'after' else 'no',
           'fake_headers': fake, 'warmup_headers': warm, 'index_lines': len(idx),
           'min_index': min(idx) if idx else 'NA', 'max_index': max(idx) if idx else 'NA',
           'contiguous': ('yes' if idx == list(range(min(idx), min(idx) + len(idx))) else 'no') if idx else 'NA',
           'max_line_len': maxlen}
    return out


if __name__ == '__main__':
    for k, v in summarise(sys.stdin).items():
        print('%s=%s' % (k, v))
