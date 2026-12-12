#!/usr/bin/env bash
# Runs every test group on one JDK. Usage: ./run-tests.sh <JAVA_HOME> <label>
# Output: test-output/<label>.txt; exit status non-zero if any group fails.
set -uo pipefail
cd "$(dirname "$0")"
JH=${1:?JAVA_HOME}; LABEL=${2:?label}
J="$JH/bin/java"
CP=a18-ledger.jar:build/test-classes
OUT=test-output/$LABEL.txt
TMP=$(mktemp -d /tmp/a18-ledger-tests.XXXXXX)
mkdir -p test-output; : > "$OUT"
rc=0
run() {  # run <name> <jvm args...> -- <test args...>
  local name=$1; shift
  local jvm=(); while [ "$1" != "--" ]; do jvm+=("$1"); shift; done; shift
  echo "### $name: java ${jvm[*]} a18.ledger.LedgerTests $*" | tee -a "$OUT"
  if ! timeout 600 "$J" "${jvm[@]}" -Da18.test.tmp="$TMP" -cp "$CP" a18.ledger.LedgerTests "$@" >> "$OUT" 2>&1; then
    rc=1; echo "### $name: FAILED" | tee -a "$OUT"
  fi
}
"$J" -version 2>&1 | tee -a "$OUT"
echo "jar sha256: $(sha256sum a18-ledger.jar | cut -d' ' -f1)" | tee -a "$OUT"
run unit-parallel    -Xmx512m -XX:+UseParallelGC          -- unit
run unit-g1          -Xmx512m -XX:+UseG1GC                -- unit
run unit-cms         -Xmx512m -XX:+UseConcMarkSweepGC     -- unit
run disable-explicit-gc -Xmx512m -XX:+DisableExplicitGC   -- disable-explicit-gc
run breaker-parallel -Xmx256m -XX:+UseParallelGC          -- breaker
run breaker-cms      -Xmx256m -XX:+UseConcMarkSweepGC     -- breaker
run breaker-g1       -Xmx256m -XX:+UseG1GC                -- breaker
run static-persite   -Xmx256m -Da18.mode=PERSITE -Da18.budget=64m -Da18.out="$TMP/static" -- static PERSITE
run bench-off        -Xmx256m -Da18.mode=OFF              -- bench-off
run bench-d1         -Xmx256m -Da18.mode=D1 -Da18.budget=128m -Da18.out="$TMP/bench-d1" -- bench-d1
echo "### summary ($LABEL)" | tee -a "$OUT"
grep -E '^### .*FAILED|^== RESULT|RESULT bench' "$OUT" | tee -a "$OUT.summary"
mv "$OUT.summary" "test-output/$LABEL.summary.txt"
rm -rf "$TMP"
exit $rc
