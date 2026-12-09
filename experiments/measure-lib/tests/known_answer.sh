#!/usr/bin/env bash
# known_answer.sh NODE [JAVA_HOME...] : run the offline parser tests here and the live known-answer test on NODE with JDK 8 and 11,
# under the node lock; nothing is left running. Results: <repo>/experiments/measure-lib/tests/results/<node>-<date>/
set -euo pipefail
N=$1
LIBT=$(cd "$(dirname "$0")" && pwd)
OUT=$LIBT/results/$N-$(date +%F); mkdir -p "$OUT"
python3 "$LIBT/test_parsers.py" | tee "$OUT/parsers.txt"
ssh "$N" "mkdir /mydata/s4/NODE-LOCK && echo 'jingsong measure-lib known-answer $(date)' > /mydata/s4/NODE-LOCK/owner"
trap 'ssh "$N" "rm -rf /mydata/s4/NODE-LOCK"' EXIT
rc=0
shift; JDKS=${*:-/usr/lib/jvm/java-8-openjdk-amd64 /usr/lib/jvm/java-11-openjdk-amd64}
for J in $JDKS; do
  tag=$(basename $J)
  ssh "$N" "sudo mkdir -p /mydata/jingsong-measure && sudo chown \$USER /mydata/jingsong-measure; python3 $LIBT/known_answer.py $J /mydata/jingsong-measure/$tag" \
    | tee "$OUT/live-$tag.txt" || rc=1
  scp -q "$N:/mydata/jingsong-measure/$tag/known-answer.json" "$OUT/live-$tag.json" || true
done
ssh "$N" "python3 $LIBT/../jvm.py leftovers" > "$OUT/leftovers-after.json" || { echo "LEFTOVERS on $N"; rc=1; }
ssh "$N" "sudo rm -rf /mydata/jingsong-measure"
exit $rc
