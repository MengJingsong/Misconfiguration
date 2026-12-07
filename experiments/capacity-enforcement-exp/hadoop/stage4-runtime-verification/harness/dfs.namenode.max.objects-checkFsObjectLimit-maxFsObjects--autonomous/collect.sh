#!/usr/bin/env bash
# Collects small raw excerpts of the cluster arms into $R/logs/excerpts/<arm>/ (copied to run1/cluster/ afterwards).
set -uo pipefail
R=/mydata/jingsong-s4/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects-run1
for a in w1m0 w1m100k w1m200k w2m0 w2m20k; do
  A=$R/cluster/$a; O=$A/out; X=$R/logs/excerpts/$a
  mkdir -p "$X/hist"
  cp "$O"/jmx.csv "$O"/heap.csv "$O"/counts.txt "$O"/arm.log "$O"/format.log "$X/" 2>/dev/null
  cp "$O"/w3-*.err "$O"/w4-x.err "$O"/mkdir-*.err "$X/" 2>/dev/null
  cp "$O"/jstat-*.txt "$X/hist/" 2>/dev/null
  for h in "$O"/hist-*.txt; do head -45 "$h" > "$X/hist/$(basename "$h" .txt)-top45.txt"; grep -E 'namenode\.INode|BlockInfo|^Total' "$h" >> "$X/hist/$(basename "$h" .txt)-top45.txt"; done
  for e in "$O"/touchz-*.err "$O"/put-*.err; do
    [ -f "$e" ] || continue
    { echo "file=$(basename "$e") lines=$(wc -l < "$e") exceeded=$(grep -c 'Exceeded the configured number of objects' "$e") nativeloader=$(grep -c 'NativeCodeLoader' "$e") other_not_nativeloader=$(grep -v 'Exceeded the configured number of objects' "$e" | grep -vc 'NativeCodeLoader')"
      echo "--- distinct Exceeded messages:"; grep 'Exceeded' "$e" | sort | uniq -c
      echo "--- other lines (first 5):"; grep -v 'Exceeded the configured number of objects' "$e" | grep -v NativeCodeLoader | head -5
      echo "--- first 3 lines:"; head -3 "$e"; echo "--- last 3 lines:"; tail -3 "$e"; } > "$X/$(basename "$e").summary"
  done
  NL=$(ls "$A"/logs/hadoop-*-namenode-*.log 2>/dev/null | head -1)
  if [ -n "$NL" ]; then
    { echo "namenode log $(basename "$NL"): $(wc -l < "$NL") lines; 'Exceeded' lines: $(grep -c 'Exceeded the configured number of objects' "$NL")"
      echo "--- first 3 'Exceeded' lines:"; grep 'Exceeded the configured number of objects' "$NL" | head -3 | cut -c1-300
      echo "--- last 2 'Exceeded' lines:"; grep 'Exceeded the configured number of objects' "$NL" | tail -2 | cut -c1-300
      echo "--- ERROR lines:"; grep ' ERROR ' "$NL" | cut -c1-250
      echo "--- startup / load lines:"; grep -E 'STARTUP_MSG: Starting|Loaded image|Loading .* INodes|Edits file .* of size|Successfully loaded|Retry cache on namenode is|maxFsObjects|Finished loading FSImage|Safe mode is OFF|Leaving safe mode' "$NL" | cut -c1-250
    } > "$X/nn-log-excerpt.txt"
  fi
done
du -sh "$R/logs/excerpts"
