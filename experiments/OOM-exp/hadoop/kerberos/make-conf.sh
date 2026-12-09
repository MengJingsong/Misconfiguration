#!/usr/bin/env bash
# (Re)write the secure HADOOP_CONF_DIR ($RD/conf) from the distribution's shipped etc/hadoop.
# Only bring-up settings (as the stage-2 harnesses) + the security settings; every capacity setting stays shipped.
# Extra properties (a case's arm) go in EXTRA_CORE_XML / EXTRA_HDFS_XML as raw <property> elements.
set -euo pipefail
. "$(dirname "$0")/kit-env.sh"
[ -s "$KEYTAB" ] || { echo "no keytab $KEYTAB: run start-kdc.sh first" >&2; exit 1; }
C=$RD/conf
mkdir -p "$RD"/{name,data,tmp,logs} "$KR/ssl"
rm -rf "$C"; mkdir -p "$C"
cp -r "$HD/etc/hadoop/." "$C/"
# self-signed TLS for dfs.http.policy=HTTPS_ONLY (made once, kept across KDC restarts)
SP=kitpass1
if [ ! -s "$KR/ssl/keystore.jks" ]; then
  keytool -genkeypair -noprompt -alias "$FQDN" -keyalg RSA -keysize 2048 -validity 3650 \
    -dname "CN=$FQDN, OU=kit, O=kit, C=US" -ext "SAN=dns:$FQDN,dns:localhost" \
    -keystore "$KR/ssl/keystore.jks" -storetype JKS -storepass $SP -keypass $SP 2>> "$KR/ssl/keytool.log"
  keytool -exportcert -noprompt -alias "$FQDN" -keystore "$KR/ssl/keystore.jks" -storepass $SP -file "$KR/ssl/cert.pem" -rfc 2>> "$KR/ssl/keytool.log"
  keytool -importcert -noprompt -alias "$FQDN" -file "$KR/ssl/cert.pem" -keystore "$KR/ssl/truststore.jks" \
    -storetype JKS -storepass $SP 2>> "$KR/ssl/keytool.log"
fi
p() { echo "<property><name>$1</name><value>$2</value></property>"; }
cat > "$C/core-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
<!-- bring-up (as the stage-2 harnesses) -->
$(p fs.defaultFS "hdfs://$FQDN:8020")
$(p hadoop.tmp.dir "$RD/tmp")
<!-- security (Kerberos kit) -->
$(p hadoop.security.authentication kerberos)
$(p hadoop.security.authorization true)
$(p hadoop.rpc.protection authentication)
<property><name>hadoop.security.auth_to_local</name><value>
RULE:[2:\$1/\$2@\$0]([nd]n/.*@EXAMPLE\.COM)s/.*/$DUSER/
RULE:[2:\$1/\$2@\$0](HTTP/.*@EXAMPLE\.COM)s/.*/$DUSER/
DEFAULT
</value></property>
${EXTRA_CORE_XML:-}
</configuration>
EOF
cat > "$C/hdfs-site.xml" <<EOF
<?xml version="1.0"?>
<configuration>
<!-- bring-up (as the stage-2 harnesses) -->
$(p dfs.namenode.name.dir "$RD/name")
$(p dfs.datanode.data.dir "$RD/data")
$(p dfs.replication 1)
<!-- security (Kerberos kit); DataNode ports stay the shipped non-privileged 9866/9865/9867 -->
$(p dfs.block.access.token.enable true)
$(p dfs.namenode.kerberos.principal "nn/_HOST@$REALM")
$(p dfs.namenode.keytab.file "$KEYTAB")
$(p dfs.namenode.kerberos.internal.spnego.principal "HTTP/_HOST@$REALM")
$(p dfs.datanode.kerberos.principal "dn/_HOST@$REALM")
$(p dfs.datanode.keytab.file "$KEYTAB")
$(p dfs.web.authentication.kerberos.principal "HTTP/_HOST@$REALM")
$(p dfs.web.authentication.kerberos.keytab "$KEYTAB")
$(p dfs.data.transfer.protection authentication)
$(p dfs.http.policy HTTPS_ONLY)
${EXTRA_HDFS_XML:-}
</configuration>
EOF
cat > "$C/ssl-server.xml" <<EOF
<?xml version="1.0"?>
<configuration>
$(p ssl.server.keystore.location "$KR/ssl/keystore.jks")
$(p ssl.server.keystore.password $SP)
$(p ssl.server.keystore.keypassword $SP)
$(p ssl.server.keystore.type jks)
$(p ssl.server.truststore.location "$KR/ssl/truststore.jks")
$(p ssl.server.truststore.password $SP)
$(p ssl.server.truststore.type jks)
</configuration>
EOF
cat > "$C/ssl-client.xml" <<EOF
<?xml version="1.0"?>
<configuration>
$(p ssl.client.truststore.location "$KR/ssl/truststore.jks")
$(p ssl.client.truststore.password $SP)
$(p ssl.client.truststore.type jks)
</configuration>
EOF
diff -r "$HD/etc/hadoop" "$C" > "$RD/conf-diff.txt" || true
echo "$(ts) conf written: $C (diff vs shipped: $RD/conf-diff.txt)"
