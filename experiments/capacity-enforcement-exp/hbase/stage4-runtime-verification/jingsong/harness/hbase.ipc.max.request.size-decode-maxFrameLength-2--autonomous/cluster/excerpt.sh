#!/bin/bash
# Copies small text excerpts of a cluster out-dir (node) to a local run1/ folder: everything except logs/ and
# rs.log.copy; put-*.out without the echoed 1 MiB byte array.  Usage (on pc63): excerpt.sh <node-dir> <local-dir>
set -e
src=$1; dst=$2; mkdir -p "$dst"
rsync -a --exclude logs/ --exclude rs.log.copy --exclude 'put-*.out' --exclude 'histo/' pc72:"$src"/ "$dst"/
for f in $(ssh pc72 "cd $src && find . -name 'put-*.out'"); do
  mkdir -p "$dst/$(dirname "$f")"
  ssh pc72 "grep -av 'Java::byte\[1048576\]: \[' '$src/$f' | cut -c1-400" > "$dst/$f"
done
du -sh "$dst"
