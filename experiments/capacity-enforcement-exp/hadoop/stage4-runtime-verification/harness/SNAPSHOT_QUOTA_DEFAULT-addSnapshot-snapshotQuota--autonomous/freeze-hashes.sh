#!/bin/bash
# (copied from order 33) Frozen hashes: whole amended case file and each predictions/conclusions block (B2f, B2g, B3f, B3g).
f=${1:-case-amended.md}
sha256sum "$f"
for s in B2f B2g B3f B3g; do
  printf "%s " $s
  awk -v s="**$s." 'index($0,s)==1{p=1} p&&/^\*\*B[0-9][a-h]\./&&index($0,s)!=1{p=0} p' "$f" | sha256sum | cut -c1-16
done
