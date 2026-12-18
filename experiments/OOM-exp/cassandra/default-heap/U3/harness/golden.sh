#!/usr/bin/env bash
# Golden data load lifetime (stage 2 §2.5, A11 shape) or instcheck node. Adapted from stage 2's golden.sh. Changes:
#  - tables: s16m (8 x M = 15,500,000 ints, appends of 100,000 = stage 2's chunk) and r16m (8 x 15,500,000 clustering rows,
#    UNLOGGED batches of 1,000, 32 in flight per process) only; loaded with one process per partition (loadsetp/loadrowsp)
#  - load heap 24G, guard 48G (a load lifetime, not a reading); check reads of k = 0 after compaction
#  - mode "shake": the small instcheck tables sz (8 x 10^4 items) and rz (8 x 10^4 rows) for the pre-freeze instcheck runs
# usage: bash golden.sh golden | shake
set -uo pipefail
MODEG=$1
source /mydata/jingsong-oom/a11-U3/harness/lib.sh
D=$R/$MODEG; N=$D/node; L=$D/logs
[ -e "$D" ] && { echo "exists: $D"; exit 2; }
mkdir -p "$N"/{data,commitlog,hints,saved_caches,cdc_raw,conf} "$L/clients"
preflight
note "GOLDEN mode=$MODEG start_epoch=$(date +%s)"
{ hostname; uname -r; nproc; free -b; df -B1 /mydata | tail -1; java -version 2>&1; python3 --version; swapon --show; } > "$L/env.txt" 2>&1
cp -R "$C/conf/." "$N/conf/"; write_yaml "$N" ""
ulimit -n 100000
client() { log "+ u3client.py $*"; local r; r=$(python3 -I "$H/u3client.py" "$@" 2>>"$L/client.err" | grep '^RESULT'); note "${r:-RESULT missing (see client.err)}"; }
trap 'stop_node; note "END end_epoch=$(date +%s) daemons_left=$(my_daemons | wc -l)"' EXIT
if [ "$MODEG" = golden ]; then
  start_node "$N" 24G 48G a11u3-golden
  client setup
  client loadsetp s16m 15500000 100000 8
  client loadrowsp r16m 15500000 8
  log "+ flush"; NT flush u3 >> "$L/commands.log" 2>&1
  for t in s16m r16m; do log "+ compact $t"; (cd "$C" && timeout 3600 bin/nodetool compact u3 $t) >> "$L/commands.log" 2>&1; done
  (cd "$C" && timeout 120 bin/nodetool tablestats u3) > "$L/tablestats.txt" 2>&1
  note "SIZES $(grep -E 'Table: |SSTable count:|Space used \(live\):|Number of partitions' "$L/tablestats.txt" | sed 's/^[[:space:]]*//' | tr '\n' ';')"
  client check s16m set 0
  client check r16m rows 0
  log "+ drain"; (cd "$C" && timeout 600 bin/nodetool drain) >> "$L/commands.log" 2>&1
  stop_node
  mkdir -p "$D/data"; cp -a "$N/data/." "$D/data/"; rm -rf "$D/data/saved_caches"
  note "GOLDEN data du=$(du -sb "$D/data" | cut -f1) commitlog_files=$(ls "$N/commitlog" | wc -l)"
  rm -rf "$N/data" "$N/commitlog" "$N/hints" "$N/saved_caches" "$N/cdc_raw"
else
  start_node "$N" 2G 16G a11u3-shake
  client setup
  client loadset sz 10000 10000 8
  client loadrowsp rz 10000 8
  NT flush u3 >> "$L/commands.log" 2>&1
  (cd "$C" && timeout 300 bin/nodetool drain) >> "$L/commands.log" 2>&1
  stop_node
  mkdir -p "$D/data"; cp -a "$N/data/." "$D/data/"; rm -rf "$D/data/saved_caches"
  note "GOLDEN data du=$(du -sb "$D/data" | cut -f1)"
  rm -rf "$N/data" "$N/commitlog" "$N/hints" "$N/saved_caches" "$N/cdc_raw"
fi
