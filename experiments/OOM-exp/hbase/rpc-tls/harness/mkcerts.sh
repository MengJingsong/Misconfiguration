#!/usr/bin/env bash
# U12 RPC-TLS run: throwaway test PKI (kept on the node only, never committed). Usage: mkcerts.sh <dir>
# test CA "u12-test-ca"; certs (RSA 2048, 30 days), all signed by the test CA, each with
#   SAN DNS:<fqdn>, DNS:localhost, IP:127.0.0.1, IP:<every address of `hostname -I`>
#   (2.6.7 verifies the peer's address against the certificate on both sides by default:
#    hbase.server.netty.tls.verify.client.hostname=true, hbase.client.netty.tls.verify.server.hostname=true)
#   server   EKU serverAuth,clientAuth  daemons (HMaster, RS; also their internal RPC clients) + the hbase admin client
#   victim   EKU clientAuth             the legitimate Kerberos victim client
#   attacker EKU clientAuth             the attacker in the STRICT-CERT arm (no Kerberos principal exists for it)
#   rogue    EKU clientAuth             signed by a second CA "u12-rogue-ca" the server does not trust (checks only)
# Outputs: <name>.pem/.key (PEM, for Python), <name>.p12 (PKCS12, key+cert+CA chain, for Java), trust.jks (test CA only),
#          pw (store password, random).
set -euo pipefail
D=${1:?dir}; mkdir -p "$D"; cd "$D"
FQDN=$(hostname -f)
PW=$(head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 20); echo "$PW" > pw; chmod 600 pw
SAN="DNS:$FQDN,DNS:localhost,IP:127.0.0.1"; for ip in $(hostname -I); do SAN="$SAN,IP:$ip"; done
J8=/usr/lib/jvm/java-8-openjdk-amd64
mkca() { openssl req -x509 -newkey rsa:2048 -nodes -keyout "$1.key" -out "$1.pem" -days 30 -subj "/CN=$1" \
  -addext basicConstraints=critical,CA:TRUE -addext keyUsage=critical,keyCertSign,cRLSign 2>/dev/null; }
mkcert() { # name ca eku
  openssl req -newkey rsa:2048 -nodes -keyout "$1.key" -out "$1.csr" -subj "/CN=$1" 2>/dev/null
  printf 'subjectAltName=%s\nextendedKeyUsage=%s\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\n' "$SAN" "$3" > "$1.ext"
  openssl x509 -req -in "$1.csr" -CA "$2.pem" -CAkey "$2.key" -CAcreateserial -out "$1.pem" -days 30 -sha256 -extfile "$1.ext" 2>/dev/null
  # legacy PBE/MAC so that JDK 8 reads the store regardless of its PBES2 support
  openssl pkcs12 -export -name "$1" -in "$1.pem" -inkey "$1.key" -certfile "$2.pem" -out "$1.p12" -passout "pass:$PW" \
    -keypbe PBE-SHA1-3DES -certpbe PBE-SHA1-3DES -macalg sha1
  rm -f "$1.csr" "$1.ext"
}
mkca u12-test-ca; mkca u12-rogue-ca
mkcert server u12-test-ca serverAuth,clientAuth
mkcert victim u12-test-ca clientAuth
mkcert attacker u12-test-ca clientAuth
mkcert rogue u12-rogue-ca clientAuth
rm -f trust.jks; "$J8/bin/keytool" -importcert -noprompt -alias u12-test-ca -file u12-test-ca.pem -keystore trust.jks \
  -storetype JKS -storepass "$PW" >/dev/null 2>&1
chmod 600 ./*.key ./*.p12
for n in server victim attacker rogue; do
  echo "$n: $(openssl x509 -in $n.pem -noout -subject -issuer -ext subjectAltName,extendedKeyUsage 2>/dev/null | tr '\n' ' ' | tr -s ' ')"
  "$J8/bin/keytool" -list -keystore $n.p12 -storetype PKCS12 -storepass "$PW" 2>/dev/null | grep -c PrivateKeyEntry | sed "s/^/  $n.p12 JDK8-readable PrivateKeyEntry count: /"
done
"$J8/bin/keytool" -list -keystore trust.jks -storepass "$PW" 2>/dev/null | grep -i trustedCertEntry | sed 's/^/  trust.jks: /'
