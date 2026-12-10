#!/usr/bin/env bash
# Throwaway PKI for the client-cert-TLS arms (never committed; lives in $PKI on the node).
#   mkcerts.sh <pki-dir>
# Makes: ca.{key,pem} (the trusted CA); server.{key,pem} (CN/SAN 127.0.0.1, signed by the CA) -> keystore.jks;
#        truststore.jks (the CA only); client certs signed by the CA, extendedKeyUsage clientAuth:
#        attacker.{key,pem}, probe.{key,pem}, admin.{key,pem};
#        rogue-ca.{key,pem} + rogue.{key,pem} (a client cert from a CA the server does NOT trust; smoke check only).
# Store passwords: in $PKI/storepass (random).
set -euo pipefail
P=$1; mkdir -p "$P"; cd "$P"
SP=$(head -c 18 /dev/urandom | base64 | tr -dc A-Za-z0-9); echo "$SP" > storepass; chmod 600 storepass
subj(){ echo "/O=cct-test/CN=$1"; }
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.pem -days 30 -subj "$(subj test-ca)" 2>/dev/null
openssl req -x509 -newkey rsa:2048 -nodes -keyout rogue-ca.key -out rogue-ca.pem -days 30 -subj "$(subj rogue-ca)" 2>/dev/null
sign(){ # name ca ext
  openssl req -newkey rsa:2048 -nodes -keyout "$1.key" -out "$1.csr" -subj "$(subj "$1")" 2>/dev/null
  printf '%s\n' "$3" > "$1.ext"
  openssl x509 -req -in "$1.csr" -CA "$2.pem" -CAkey "$2.key" -CAcreateserial -out "$1.pem" -days 30 -extfile "$1.ext" 2>/dev/null
  rm -f "$1.csr" "$1.ext"
}
sign server ca "subjectAltName=IP:127.0.0.1,DNS:localhost
extendedKeyUsage=serverAuth"
for c in attacker probe admin; do sign $c ca "extendedKeyUsage=clientAuth"; done
sign rogue rogue-ca "extendedKeyUsage=clientAuth"
openssl pkcs12 -export -in server.pem -inkey server.key -certfile ca.pem -name server -out server.p12 -passout pass:"$SP"
rm -f keystore.jks truststore.jks
keytool -importkeystore -noprompt -srckeystore server.p12 -srcstoretype PKCS12 -srcstorepass "$SP" \
        -destkeystore keystore.jks -deststoretype JKS -deststorepass "$SP" -destkeypass "$SP" 2>&1 | grep -v Warning || true
keytool -importcert -noprompt -alias test-ca -file ca.pem -keystore truststore.jks -storetype JKS -storepass "$SP" 2>&1 | tail -1
for c in server attacker probe admin rogue; do
  echo "$c: $(openssl x509 -in $c.pem -noout -subject -issuer | tr '\n' ' ') verify-against-ca: $(openssl verify -CAfile ca.pem $c.pem 2>&1 | tail -1)"
done
keytool -list -keystore keystore.jks -storepass "$SP" 2>/dev/null | grep -E "Entry|entries"
keytool -list -keystore truststore.jks -storepass "$SP" 2>/dev/null | grep -E "Entry|entries"
chmod 600 *.key *.p12 *.jks
