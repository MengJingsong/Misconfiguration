#!/usr/bin/env bash
# Get a TGT for a kit principal from the keytab into the ticket cache $KR/ccache/<name>, without the krb5-user
# package: KitKinit.java (Kerby's KrbClient, on MiniKdc's classpath). Usage: kinit-as.sh <nn|dn|HTTP|victim|alice>
# Prints the cache path. Then: KRB5CCNAME=$KR/ccache/<name> hdfs dfs ...   (source kit-env.sh for PATH/conf/krb5.conf)
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
N=${1:?usage: kinit-as.sh <short name>}
mkdir -p "$KR/ccache"
CC=$(cc "$N")
[ -f "$KR/classes/KitKinit.class" ] || "$J8/bin/javac" -nowarn -d "$KR/classes" -cp "$MJAR:$(cat "$CPF")" "$KIT/KitKinit.java"
"$J8/bin/java" -cp "$KR/classes:$MJAR:$(cat "$CPF")" KitKinit "$(dirname "$KRB5")" "$KEYTAB" "$(princ "$N")" "$CC" \
  > "$CC.log" 2>&1 || { cat "$CC.log" >&2; exit 1; }
chmod 600 "$CC"
echo "$CC"
