#!/usr/bin/env bash
# Write $RD/conf: the distribution's shipped conf/ with the pseudo-distributed bring-up (hbase.tmp.dir, distributed)
# and the security properties of README "Configuration". Extra raw <property> elements: EXTRA_SITE_XML.
# Writes $RD/conf-diff.txt (diff against the base distribution's shipped conf).
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
[ -d "$HB/conf" ] || { echo "no distribution at $HB" >&2; exit 1; }
rm -rf "$RD/conf"; mkdir -p "$RD"; cp -r "$HB/conf" "$RD/conf"
S=$RD/conf/hbase-site.xml
sed -i "s#<value>./tmp</value>#<value>$RD/tmp</value>#" "$S"
sed -i '/<name>hbase.cluster.distributed<\/name>/{n;s#<value>false</value>#<value>true</value>#}' "$S"
P() { printf '  <property>\n    <name>%s</name>\n    <value>%s</value>\n  </property>\n' "$1" "$2"; }
SEC=$( {
  echo "  <!-- HBase Kerberos kit (experiments/OOM-exp/hbase/kerberos/README.md) -->"
  P hbase.security.authentication kerberos
  P hbase.security.authorization true
  P hbase.coprocessor.master.classes org.apache.hadoop.hbase.security.access.AccessController
  P hbase.coprocessor.region.classes org.apache.hadoop.hbase.security.access.AccessController
  P hbase.coprocessor.regionserver.classes org.apache.hadoop.hbase.security.access.AccessController
  P hbase.master.kerberos.principal "hbase/_HOST@$REALM"
  P hbase.master.keytab.file "$KEYTAB"
  P hbase.regionserver.kerberos.principal "hbase/_HOST@$REALM"
  P hbase.regionserver.keytab.file "$KEYTAB"
  printf '%s\n' "${EXTRA_SITE_XML:-}"
} )
python3 - "$S" "$SEC" <<'PY'
import sys
p, sec = sys.argv[1], sys.argv[2]
t = open(p).read()
i = t.rindex('</configuration>')
open(p, 'w').write(t[:i] + sec + '\n' + t[i:])
PY
# Hadoop's UGI reads hadoop.security.authentication from core-site.xml on the classpath (new Configuration()),
# not from hbase-site.xml: the shipped conf/ has no core-site.xml, so the kit adds one with just this property.
{ echo '<?xml version="1.0"?>'; echo '<configuration>'; P hadoop.security.authentication kerberos; echo '</configuration>'; } > "$RD/conf/core-site.xml"
diff -r "$HBASE_BASE/conf" "$RD/conf" > "$RD/conf-diff.txt" || true
echo "$(ts) conf written: $RD/conf ($(grep -c '<property>' "$S") properties in hbase-site.xml); diff: $RD/conf-diff.txt"
