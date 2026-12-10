#!/usr/bin/env bash
# TGT for a kit principal from the keytab into $KR/ccache/<name> (KitKinit.java, Kerby KrbClient; no krb5-user).
# Usage: kinit-as.sh <hbase|victim|alice>   prints the cache path; use as KRB5CCNAME=<path>
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
N=${1:?usage: kinit-as.sh <short name>}
mkdir -p "$KR/ccache"
CC=$(cc "$N")
"$J8/bin/java" -cp "$KR/classes:$MJAR:$(cat "$CPF")" KitKinit "$(dirname "$KRB5")" "$KEYTAB" "$(princ "$N")" "$CC" \
  > "$CC.log" 2>&1 || { cat "$CC.log" >&2; exit 1; }
chmod 600 "$CC"
echo "$CC"
