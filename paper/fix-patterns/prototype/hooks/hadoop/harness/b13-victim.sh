#!/bin/bash
# A18 H-B13 victim container (DESIGN 5.0, A23): records each launch, then exits 1 so that the retry policy of the
# victim's distributed-shell request relaunches it after the retry interval (30 s). Writes nothing to stderr.
# Optional 2nd argument VFILES (test only, default 0): on the first launch make VFILES short-named files
# ("stderr.v.<j>") in the container's log dir, so that each failure's listing is larger than the reclaim margin
# (used by the D1 node-wide reclaim smoke; the normal probe has VFILES=0).
VF=${2:-0}; d=${LOG_DIRS%%,*}
if [ "$VF" -gt 0 ] && [ ! -e "$d/.victim-made" ]; then
  for j in $(seq $VF); do : > "$d/stderr.v.$j"; done; touch "$d/.victim-made"
fi
echo "$(date +%s%3N) $CONTAINER_ID launch" >> "${1:?launch log}"
echo "victim launch ok"
exit 1
