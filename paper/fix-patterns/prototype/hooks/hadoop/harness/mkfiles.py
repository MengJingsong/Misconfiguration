#!/usr/bin/env python3
# B13 (case file §2.5): create N empty files in <dir> named "stderr.STDERR.<7-digit j>." + "x" up to 255 characters
# (both pattern alternatives match each name; no ':'). O_CREAT|O_EXCL, close. Prints "B13 MADE <count> <seconds>".
# Exit 3 with "B13 MAKE-FAILED ..." on any creation error (ENOSPC, htree full): the run is invalid (O8).
# A18 addition: optional 3rd argument "L1,L2,..." = name lengths cycled per file (j mod k), for the F2 measurement
# of the H-B13 per-character size (h13-measure.sh); without it every name is 255 characters, as in the case.
import os, sys, time
d, n = sys.argv[1], int(sys.argv[2])
lens = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 and sys.argv[3] else [255]
t0 = time.time(); made = 0
try:
    for j in range(n):
        name = "stderr.STDERR.%07d." % j
        name = name + "x" * (lens[j % len(lens)] - len(name))
        os.close(os.open(os.path.join(d, name), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644))
        made += 1
except OSError as e:
    print("B13 MAKE-FAILED %d %.1f %s" % (made, time.time() - t0, e), flush=True)
    sys.exit(3)
print("B13 MADE %d %.1f" % (made, time.time() - t0), flush=True)
