#!/usr/bin/env bash
# Re-read every case's replay JFR recording with the fixed jfr-read.py (class names normalised), before teardown.
R=/mydata/jingsong-s4/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC-run1; L=$R/logs/cluster
export PATH=/usr/lib/jvm/java-11-openjdk-amd64/bin:/usr/bin:/bin
for d in "$L"/*/; do n=$(basename "$d"); f=$d/replay/nn-$n.jfr; [ -f "$f" ] || { echo "NOJFR $n"; continue; }
  jfr print --json --stack-depth 64 --events jdk.ObjectAllocationOutsideTLAB "$f" > "$d/jfr-outside.json" 2> "$d/jfr-print.err"
  python3 -I "$R/harness/jfr-read.py" "$d/jfr-outside.json" "$n" > "$d/jfr-arrays.txt"; rm -f "$d/jfr-outside.json"
  echo "jfr_file=$f bytes=$(stat -c %s "$f")" >> "$d/jfr-arrays.txt"; cat "$d/jfr-arrays.txt"; done
