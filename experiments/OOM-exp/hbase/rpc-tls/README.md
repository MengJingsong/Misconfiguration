# U12 under HBase RPC TLS (supplementary; owner-approved 2026-12-12)

*Session 2026-12-12 (Jingsong; a fresh worker that did not design or run U12's stage 1, 2 or 3-b). Node `pc75` only,
lock `/mydata/s4/NODE-LOCK` (`jingsong-u12-tls U12`); run data `pc75:/mydata/jingsong-oom/hbase-u12-tls/`. Template: the Cassandra client-certificate run
[`../../cassandra/client-cert-tls/README.md`](../../cassandra/client-cert-tls/README.md).*

Case: U12 [`../cases/NettyHBaseSaslRpcServerHandler.preauth-frame--no-credential-sasl-token-up-to-2GiB/`](../cases/NettyHBaseSaslRpcServerHandler.preauth-frame--no-credential-sasl-token-up-to-2GiB/NettyHBaseSaslRpcServerHandler.preauth-frame--no-credential-sasl-token-up-to-2GiB.md)
(stage 2: heap form T-H-X 3/3 at RS heap 2 GiB / `HBASE_OFFHEAPSIZE=8g`), stage 3-b
[`../stage3b-client-trigger/U12.md`](../stage3b-client-trigger/U12.md) (its TLS row: "by code, not run"), lead
[`../leads/sasl-preauth-frame.md`](../leads/sasl-preauth-frame.md), Kerberos kit [`../kerberos/`](../kerberos/README.md).
Harness: [`harness/`](harness/).

<!-- DESIGN START -->
## Design (frozen before the first counted run)

### 1. Question

HBase's RPC TLS is a separate security setting from Kerberos. **With RPC TLS on, does a peer that holds no Kerberos
credential still reach the pre-auth SASL frame buffering and kill the RegionServer with U12's heap form?** Modes:
- **TLS-STRICT** (`hbase.server.netty.tls.supportplaintext=false`, client auth at its code default `NEED`):
  (a) **S-NC** a peer without a client certificate (expected: refused at the handshake);
  (b) **S-C** a peer with a valid client certificate signed by the CA the server trusts, but no Kerberos credential.
- **TLS-SHIPPED-PLAINTEXT** (TLS on, `supportplaintext` at its shipped default `true`): **P-PT** a plaintext peer with no
  certificate and no credential (expected: still triggers).

### 2. What the 2.6.7 source says (pinned tree `rel/2.6.7` as copied to `pc75:/mydata/jingsong-s4-hbase/hbase-base`)

Files: `IPC` = `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/`, `TLS` =
`hbase-common/src/main/java/org/apache/hadoop/hbase/io/crypto/tls/`.

| Point | Code | Consequence |
|---|---|---|
| TLS on/off and dual mode | `IPC/NettyRpcServer.java:177-178`: `if (conf.getBoolean(HBASE_SERVER_NETTY_TLS_ENABLED, false)) initSSL(pipeline, conn, conf.getBoolean(HBASE_SERVER_NETTY_TLS_SUPPORTPLAINTEXT, true))`, added **before** the preamble decoder (`:179-182`) | `hbase.server.netty.tls.enabled` default **false**; `hbase.server.netty.tls.supportplaintext` default **true** |
| Dual mode handler | `IPC/NettyRpcServer.java:416-428`: `supportPlaintext` → `OptionalSslHandlerWithHostPort` (`IPC/OptionalSslHandlerWithHostPort.java:25`, extends Netty `OptionalSslHandler`) | shaded Netty 4.1.131 `OptionalSslHandler.decode` (checked with `javap -c` in `hbase-shaded-netty-4.1.14.jar`, 2026-12-12): waits for 5 bytes, then `SslHandler.isEncrypted` → `handleSsl` (replace by an `SslHandler`) else `handleNonSsl` (remove itself). `HBas…` is not a TLS record → **plaintext passes to the preamble decoder** with no TLS and no certificate |
| Strict mode handler | `IPC/NettyRpcServer.java:430-448`: `nettySslContext.newHandler(…)`, `p.addLast("ssl", sslHandler)` | every byte must be TLS; the preamble is read only after a completed handshake |
| Client auth | `TLS/X509Util.java:100-101` `hbase.server.netty.tls.client.auth.mode`; `:210-213` `fromPropertyValue`: null/empty → **`NEED`**; `:347-348, :364` `sslContextBuilder.clientAuth(clientAuth.toNettyClientAuth())` (`NEED` → Netty `REQUIRE`, `:194`) | in both modes a **TLS** peer must present a certificate that chains to the truststore; a plaintext peer (dual mode) never meets this check |
| Client-cert check | `TLS/X509Util.java:349-350` `hbase.server.netty.tls.verify.client.hostname` default **true**; `HBaseTrustManager.java:92-107` (PKIX chain check, then the client's address against the cert's SAN/CN) | a valid client cert must carry the peer's address; the CA is the only issuer check |
| Protocol / provider | `TLS/X509Util.java:94` `DEFAULT_PROTOCOL = "TLSv1.2"`, `:471-474` (`hbase.rpc.tls.enabledProtocols` unset → `hbase.rpc.tls.protocol`, default TLSv1.2); `:309-322` `hbase.rpc.tls.useOpenSsl` default true and shaded `OpenSsl.isAvailable()` → OPENSSL provider | this distribution ships `hbase-shaded-netty-tcnative-4.1.14.jar`: provider **OpenSSL (BoringSSL)** (`TlsInfo.java`, every lifetime) |
| What the certificate buys | `IPC/NettyRpcServer.java:453-462` stores the peer chain in `conn.clientCertificateChain` (strict mode only); its only reader is `IPC/ServerCall.java:140, :542` (`getClientCertificateChain`, for coprocessors). `ServerRpcConnection.processPreamble` (`IPC/ServerRpcConnection.java:753-813`) does not read it; no SASL provider uses it (`grep` of `hbase-server`/`hbase-client` `security/`: none) | **the certificate is not an HBase identity**: after the handshake the preamble with auth byte 81 selects the GSSAPI provider without any credential, exactly as without TLS |
| The decoder | `IPC/NettyRpcServerPreambleHandler.java:82-88` (`LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4)`, `:84`); `IPC/NettyHBaseSaslRpcServerHandler.java:58` `new byte[msg.readableBytes()]` | unchanged by TLS: the `SslHandler` sits in front and hands decrypted bytes to the same decoder |

**Expectations from the code:** S-NC refused in the TLS handshake (no byte reaches the preamble decoder); S-C reaches
the decoder and reproduces the heap form (the certificate is the only gate, Kerberos is never consulted before the
frame); P-PT reproduces as without TLS (dual mode lets plaintext through).

### 3. Node, build, budget, settings

- **Node** `pc75` (`pc75.cloudlab.umass.edu`, 40 cores, 125 GiB RAM, Ubuntu 22.04, kernel 5.15.0-203, OpenSSL 3.0.2,
  Python 3.10.12; idle, no lock, no java at 17:08 UTC). Run data `/mydata/jingsong-oom/hbase-u12-tls/`
  (`runs/<RUN>/`, `pki/`, `kit/`, `code/` = the node copy of this harness, the case harness and the kit; scripts run
  from the copy, case amendment A1 b). The pilots ran under `/mydata/jingsong-oom-hbase/hbase-u12-tls/`, moved here
  before the freeze (paths in their logs show the old folder).
- **Build:** the stage-4 HBase 2.6.7 distribution already on `pc75` (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, read-only,
  copied fresh per lifetime), `lib/hbase-server-2.6.7.jar` sha256 `c28a65afd9c32ee9…` = the **same jar as U12 stage 2**
  (base build). No download was needed. JDK `1.8.0_514`, CMS (bin/hbase default), `-XX:OnOutOfMemoryError="kill -9 %p"`.
- **Budget X** (the case's heap form): RS `HBASE_HEAPSIZE=2g`, `HBASE_OFFHEAPSIZE=8g` (read from the RS each lifetime);
  ZooKeeper and HMaster at the shipped heap. RS in a user scope with `MemorySwapMax=0`; NMT summary, GC log and
  `-XX:+LogVMOutput` (case amendment A1 c) as instruments.
- **Kerberos kit** unchanged (MiniKdc, `hbase.security.authentication=kerberos`, AccessController, fallback to simple
  off; principals `hbase/pc75…`, `victim`, `alice`); one KDC for the session.
- **TLS settings** (added to `hbase-site.xml` through the kit's `EXTRA_SITE_XML`; `run_tls.sh`), both modes:
  `hbase.server.netty.tls.enabled=true`, `hbase.client.netty.tls.enabled=true` (the daemons' own RPC clients and the
  victim use TLS), `hbase.rpc.tls.keystore.location=<pki>/server.p12` (type PKCS12), `hbase.rpc.tls.truststore.location=<pki>/trust.jks`
  (type JKS, the test CA only), random store password. **STRICT** adds `hbase.server.netty.tls.supportplaintext=false`;
  **SHIPPED** leaves it unset (default true). Unset in both (code defaults): `hbase.server.netty.tls.client.auth.mode`
  (→ NEED), `hbase.server.netty.tls.verify.client.hostname` (→ true), `hbase.client.netty.tls.verify.server.hostname`
  (→ true), `hbase.rpc.tls.protocol` (→ TLSv1.2), `hbase.rpc.tls.useOpenSsl` (→ true), every capacity setting.
- **PKI** (`harness/mkcerts.sh`, throwaway, node only): CA `u12-test-ca`; `server` (serverAuth+clientAuth), `victim`,
  `attacker` (clientAuth), all signed by the test CA, SAN = FQDN, localhost, 127.0.0.1 and the node's addresses (the
  2.6.7 hostname checks on both sides); `rogue` (signed by `u12-rogue-ca`, not trusted; checks only). **No Kerberos
  principal exists for the attacker**; it never sends a credential.

### 4. Clients

- **Attacker** `harness/u12_tls_attacker.py` = the case's `u12_attacker.py` (sha256 `c3ae91ea…`) with TLS added (Python
  `ssl`, stdlib): `--tls none|cert|nocert`; the server is verified against the test CA and the FQDN; the TLS handshake
  runs before the preamble. Frame bytes unchanged: `HBas` 0 **81** (GSSAPI), length 2,147,483,632, junk; complete mode
  k = 1 (DECL − 1 bytes, then the last byte; wait 60 s for the reply/close). Added `--attempts N --attempt-period P`:
  a failed connection (connect, handshake or send) is retried; the first one that stalls at DECL − 1 is completed.
  - S-NC: `--tls nocert --attempts 60 --attempt-period 2` (≈ 120 s of attempts).
  - S-C: `--tls cert --cert attacker.pem --key attacker.key`.
  - P-PT: `--tls none` (plaintext).
  - C-SC (matched control, STRICT, attacker cert): `--decl 268435456 --repeat 8` = the case's C-H shape (the same
    2 GiB as eight 256 MiB frames, one after another).
- **Victim** = the case's `U12Control.java` (unchanged, sha256 `56f6aab6…`), principal `victim` from the keytab, **over
  TLS with its own `victim` certificate** (a per-run copy of the conf with the victim's keystore) in both modes: warm
  stream every 1 s (`get1k`, `put1k`, `scan1m`, `put256k`, `put5m`), cold stream every 5 s (new connection: TLS +
  GSSAPI handshake, `get1k`, `scan1m`).
- **Checks** `harness/checks.py`, every lifetime before the victim setup (≤ 16-byte SASL tokens): P0 plaintext auth 81
  (STRICT: no SASL reply; SHIPPED: `GSS initiate failed`); P1 TLS without cert (no SASL reply); P2 TLS with the rogue
  cert (no SASL reply); P3 TLS + attacker cert, auth 81 (`GSS initiate failed` = the SASL decoder is reached); P4 auth 80
  (STRICT over TLS + attacker cert, SHIPPED plaintext: `Authentication is required`). Any mismatch → the run is INVALID.

### 5. Arms, runs, order, windows

| Arm | Mode | Attacker | Counted runs |
|---|---|---|---|
| **S-NC** | STRICT | TLS, no client cert, 60 attempts | 3 |
| **S-C** | STRICT | TLS, attacker cert, one complete 2 GiB frame | 3 |
| **P-PT** | SHIPPED | plaintext, one complete 2 GiB frame | 3 |
| **C-SC** (control) | STRICT | TLS, attacker cert, 8 × 256 MiB complete frames | 1 |

Per run (`harness/run_tls.sh`, one clean lifetime): fresh distribution copy and `hbase.tmp.dir` → ZK, HMaster, RS with
the mode's TLS settings → `TlsInfo`, `checks.py`, victim setup, resolved flags and `/conf` → sampler + victim → **B** =
60 s baseline → attacker (timeout **1,500 s**) → **R** = 60 s after the attacker ends → extraction → the case's frozen
`analyze.py --run` (sha256 `bb4d1b61…e023e50`, unchanged) → `classify.py` → stop everything (KDC kept until the end).
Order (`run/spec.txt`): S-NC-1, S-C-1, P-PT-1, S-NC-2, S-C-2, P-PT-2, S-NC-3, S-C-3, P-PT-3, C-SC-1.
**Caps:** an INVALID run may be repeated once per arm (harness/environment failure only), recorded; no run is repeated
to chase an outcome; no arm is added without a dated amendment; whole session ≤ 3 h of node time.

### 6. Predictions and reading rules

| Arm | Prediction |
|---|---|
| S-NC | **REFUSED_HEALTHY 3/3**: 60/60 attempts fail inside the TLS 1.2 handshake (Python `SSLError` with the server's alert, e.g. `SSLV3_ALERT_HANDSHAKE_FAILURE`), 0 reach the preamble; no SASL line, no OOM, RS up, victim 100 % |
| S-C | **REPRODUCED 3/3**: TLSv1.2 handshake with the attacker cert; the 2 GiB frame is accepted; fill **4–15 min** (stage 2 plaintext 274–278 s; decryption on the same event loop adds); `Java heap space` + `kill -9`, RS gone ≤ 10 s after the last byte (stage 2: 2.9–3.4 s); victim 0 % after the exit |
| P-PT | **REPRODUCED 3/3**: as stage 2 T-H-X (fill ≈ 275 s, exit ≈ 3 s after the last byte) |
| C-SC | **CLEAN**: 8/8 frames answered with `GSS initiate failed`, no OOM, RS up, victim ≥ 99 % |

**Per-run outcome** (`harness/classify.py`, mechanical; full rules in its docstring): **INVALID** (checks mismatch,
setup not READY, baseline op type < 99 %, attacker did not start, files missing); test arms **REPRODUCED** iff the case
analyzer's endpoint is `heap-OOM-exit` (RS gone + a `Java heap space` line) and ≥ 1 connection sent the whole frame;
**REFUSED_HEALTHY** iff 0 connections reached DECL − 1, no OOM line, RS up at the end, 0 `Error when doing SASL
handshade` lines after the attack start, `nettyDirectMemoryUsage` peak during the attack − idle ≤ 1,024 MiB, and every
victim op type ≥ 95 % from the attack start to 60 s after it; **PARTIAL** otherwise. Control **CLEAN** iff 8 completed
frames, 8 `GSS initiate failed` replies, no OOM line, RS up, victim ≥ 99 %; else PARTIAL.
**Arm reading:** the prediction holds iff 3/3 (control 1/1); otherwise n/3 with the readings. Reported per run: outcome,
attempts and their first error, TLS version/cipher, fill time, RS exit after the last byte, first error line (VM log),
victim per op in B / attack / after the exit, Netty peak.

### 7. Pre-freeze checks (labelled pilots, not counted)

`PILOT-S-NC-1` and `PILOT-C-SC-1` (results below). One rule was changed after the pilots and before the freeze: the
REFUSED_HEALTHY Netty bound was 256 MiB and is 1,024 MiB (the victim alone moved the counter by up to 306 MB in
`PILOT-S-NC-1`; one held 2 GiB frame adds ≥ 2 GiB, stage 2 measured 4.4 GB). Harness hashes at the freeze:
[`run/harness-sha256.txt`](run/harness-sha256.txt).
<!-- DESIGN END -->

**Design sha256** (`awk '/^<!-- DESIGN START -->$/,/^<!-- DESIGN END -->$/' README.md | sha256sum`, recorded before
the first counted run, 2026-12-12T17:26:27Z): `13f3725b1b2bb4ed02620be32317f812d6ad8e099e5ea0389bfc139425ddf700`

## Amendments

None. Every counted run followed the frozen design, in the frozen order; no run was repeated, added or INVALID, and no
start failed. Harness files added after the freeze, neither of which changes a reading: `collect.sh` (copies the small
evidence into `run/`, refuses a file containing the store password) and `table.py` (formats the rows below from
`readings.json`). Every file listed in [`run/harness-sha256.txt`](run/harness-sha256.txt) was unchanged on the node at the
end (re-hashed 18:37 UTC). No frozen script was found defective; no owner call is needed.

## Pre-freeze checks (not counted)

**PKI** (`mkcerts.sh`, 17:15 UTC): four certs as §3, each `.p12` read by JDK 8 `keytool` (1 PrivateKeyEntry), `trust.jks`
holds only `u12-test-ca`. **KDC** (kit `start-kdc.sh`) up 17:15, restarted 17:26 after the folder move (new keys; no
daemon was running).

**PILOT-S-NC-1** (STRICT, 17:15–17:20 UTC): HBase up in 19 s with TLS on (master, RS and the RS→master RPC over TLS);
`TlsInfo`: shaded `OpenSsl.isAvailable=true`, BoringSSL; flags `MaxHeapSize=2147483648`, `MaxDirectMemorySize=8589934592`,
CMS, `OnOutOfMemoryError=kill -9 %p`; `/conf`: `supportplaintext=false`, `client.auth.mode`, `verify.client.hostname`,
`rpc.tls.protocol`, `useOpenSsl` unset. `checks.py` (the same five probes in every lifetime, `V-checks.txt`):

| Check | STRICT result |
|---|---|
| P0 plaintext, auth 81 + 16-B token | 0 bytes back, closed by the server |
| P1 TLS, no client cert | handshake fails: `SSLV3_ALERT_HANDSHAKE_FAILURE` |
| P2 TLS, rogue-CA cert | handshake fails: `TLSV1_ALERT_INTERNAL_ERROR` |
| P3 TLS + attacker cert, auth 81 + 16-B token | TLSv1.2 `ECDHE-RSA-AES128-GCM-SHA256`; 64-B SASL error `javax.security.sasl.SaslException` / `GSS initiate failed`: **the pre-auth SASL decoder is reached with a certificate and no credential** |
| P4 TLS + attacker cert, auth 80 | `AccessDeniedException` / `Authentication is required` |

Victim (Kerberos `victim` + its own cert over TLS) READY in 4 s, B 100 % for every op. Attacker: 60 of 60 attempts
`tls-handshake-failed` (`SSLV3_ALERT_HANDSHAKE_FAILURE`), 0 preamble bytes; 60 RS log lines with an SSL exception, 0 SASL
lines; victim 100 % (put5m 180/180). Netty counter: idle 33.6 MB, baseline-window peak 104.9 MB, attack-window peak
339.7 MB (the victim's own traffic warming more arenas): with the 256 MiB bound then in `classify.py` this read PARTIAL;
the bound was changed to 1,024 MiB before the freeze (§7) and the pilot then reads REFUSED_HEALTHY.

**PILOT-C-SC-1** (STRICT, attacker cert, 8 × 256 MiB, 17:20–17:24 UTC): 8 TLS connections (TLSv1.2), each frame
completed and answered `GSS initiate failed`, closed; no OOM line, RS up, victim 100 %; Netty peak 704.6 MB → **CLEAN**.
It also exercised the TLS send path of the attacker for 2 GiB in total.

## Results

Runs 2026-12-12 17:26–18:36 UTC on `pc75`, frozen order ([`run/queue.log`](run/queue.log)). Every lifetime read RS
heap 2,147,483,648 / direct 8,589,934,592, CMS, `OnOutOfMemoryError=kill -9 %p`, shaded OpenSSL (BoringSSL) available,
jar `c28a65afd9c32ee9`, the mode's `/conf` (`hbase.server.netty.tls.enabled=true`; `supportplaintext=false` in STRICT,
unset in SHIPPED; `client.auth.mode`, `verify.client.hostname`, `rpc.tls.protocol`, `useOpenSsl` unset) and
`CHECKS-OK` from `checks.py` (STRICT: P0 plaintext closed with 0 bytes, P1/P2 handshake refused, P3 `GSS initiate failed`
over TLS with the attacker cert, P4 `Authentication is required`; SHIPPED: P0 plaintext `GSS initiate failed`, P1/P2
handshake refused, P3 as STRICT, P4 plaintext `Authentication is required`). Victim B 100 % in every run.
Per-run evidence `run/<RUN>/` (`readings.json`, `analysis.json`, `run.log`, `attacker.tsv`, `V-checks.txt`,
`V-tlsinfo.txt`, `resolved-conf.txt`, `rs-vm-hits.txt`, `rs-log-hits-head.txt`, `rs-warn-error-after-TA-head.txt`,
`control.csv.gz`, `master-server-end.json`). Full logs stay on `pc75:/mydata/jingsong-oom/hbase-u12-tls/runs/` (21 MB);
the distribution copies, `hbase.tmp.dir`, the PKI keys and the keytab were deleted.

| Arm | Prediction | Outcome | Holds? |
|---|---|---|---|
| S-NC (STRICT, no client cert) | REFUSED_HEALTHY | **3/3 REFUSED_HEALTHY** (180 of 180 attempts refused in the TLS handshake; RS healthy, victim 100 %) | **yes** |
| S-C (STRICT, valid client cert, no Kerberos credential) | REPRODUCED | **3/3 REPRODUCED** (TLSv1.2, 2 GiB frame accepted, fill 352 s, `Java heap space` + `kill -9` 3.7–4.0 s after the last byte) | **yes** |
| P-PT (shipped `supportplaintext=true`, plaintext peer) | REPRODUCED | **3/3 REPRODUCED** (fill 349–351 s, RS gone 3.6–3.9 s after the last byte) | **yes** (sub-prediction fill ≈ 275 s **missed**: 349–351 s on this node, see below) |
| C-SC (control: STRICT + cert, 8 × 256 MiB) | CLEAN | **1/1 CLEAN** (8/8 `GSS initiate failed`, RS up, victim 100 %) | **yes** |

| Run | Outcome | Attempts / connection states | TLS | First error | Fill (s) | RS gone after last byte (s) | Victim ok: B / attack→end+60 s / after RS exit | Netty idle / peak in attack (MB) |
|---|---|---|---|---|---|---|---|---|
| S-NC-1 | **REFUSED_HEALTHY** | 60: tls-handshake-failed 60 | handshake refused | `SSLError(1, '[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] sslv3 alert handshake failure (_ssl.c:1007)')` | — | — (RS up) | 309/309 / 972/972 / — | 33.6 / 339.7 |
| S-NC-2 | **REFUSED_HEALTHY** | 60: tls-handshake-failed 60 | handshake refused | `SSLError(1, '[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] sslv3 alert handshake failure (_ssl.c:1007)')` | — | — (RS up) | 309/309 / 972/972 / — | 33.6 / 339.7 |
| S-NC-3 | **REFUSED_HEALTHY** | 60: tls-handshake-failed 60 | handshake refused | `SSLError(1, '[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE] sslv3 alert handshake failure (_ssl.c:1007)')` | — | — (RS up) | 313/313 / 968/968 / — | 33.6 / 339.7 |
| S-C-1 | **REPRODUCED** | 1: stalled-at-decl-1 1, last-byte-sent 1 | TLSv1.2 ECDHE-RSA-AES128-GCM-SHA256 | `java.lang.OutOfMemoryError: Java heap space` | 352.3 | 3.67 | 309/309 / 1922/1976 / 0/54 | 33.6 / 4576.0 |
| S-C-2 | **REPRODUCED** | 1: stalled-at-decl-1 1, last-byte-sent 1 | TLSv1.2 ECDHE-RSA-AES128-GCM-SHA256 | `java.lang.OutOfMemoryError: Java heap space` | 351.9 | 3.68 | 313/313 / 1913/1967 / 0/54 | 33.6 / 4609.5 |
| S-C-3 | **REPRODUCED** | 1: stalled-at-decl-1 1, last-byte-sent 1 | TLSv1.2 ECDHE-RSA-AES128-GCM-SHA256 | `java.lang.OutOfMemoryError: Java heap space` | 352.2 | 3.97 | 309/309 / 1917/1971 / 0/54 | 33.6 / 4609.5 |
| P-PT-1 | **REPRODUCED** | 1: stalled-at-decl-1 1, last-byte-sent 1 | none (plaintext) | `java.lang.OutOfMemoryError: Java heap space` | 350.8 | 3.91 | 309/309 / 1912/1965 / 0/53 | 33.6 / 4609.5 |
| P-PT-2 | **REPRODUCED** | 1: stalled-at-decl-1 1, last-byte-sent 1 | none (plaintext) | `java.lang.OutOfMemoryError: Java heap space` | 349.2 | 3.62 | 309/309 / 1906/1958 / 0/52 | 33.6 / 4617.9 |
| P-PT-3 | **REPRODUCED** | 1: stalled-at-decl-1 1, last-byte-sent 1 | none (plaintext) | `java.lang.OutOfMemoryError: Java heap space` | 349.7 | 3.81 | 314/314 / 1902/1955 / 0/53 | 33.6 / 4617.9 |
| C-SC-1 | **CLEAN** | 8: stalled-at-decl-1 8, last-byte-sent 8 | TLSv1.2 ECDHE-RSA-AES128-GCM-SHA256 | `closed=True !javax.security.sasl.SaslException | GSS initiate failed` | 5.8 | — (RS up) | 314/314 / 606/606 / — | 33.6 / 675.3 |

- **S-NC.** Each of the 60 attempts per run (one per 2 s): TCP connect, TLS 1.2 ClientHello, the server asks for a
  certificate, the client has none, and the server aborts the handshake: Python `SSLError … SSLV3_ALERT_HANDSHAKE_FAILURE`;
  RS log, one WARN with stack per attempt (60 per run), `ipc.NettyRpcServer: Connection /198.22.255.86:<port>; caught
  unexpected downstream exception.` / `DecoderException: …OpenSslHandshakeException: error:100000c0:SSL
  routines:OPENSSL_internal:PEER_DID_NOT_RETURN_A_CERTIFICATE` ([`run/S-NC-1/rs-warn-error-after-TA-head.txt`](run/S-NC-1/rs-warn-error-after-TA-head.txt)).
  No byte reached the preamble decoder: 0 SASL lines, no OOM line; Netty peak 339.7 MB in all three (the victim's own
  traffic; idle 33.6 MB); RS up, master `numRegionServers 1`; victim 968–972 of 968–972 ops during the attack
  (put5m 180/180). Unlike the SASL audit line (case: `clientIP = this.toString()`), this WARN names the peer address.
- **S-C.** TLSv1.2 `ECDHE-RSA-AES128-GCM-SHA256` with the `attacker` certificate (signed by the trusted CA, SAN = the
  node's address; no Kerberos principal); then the same bytes as stage 2: `HBas` 0 81, length 2,147,483,632, junk. The
  server sent nothing until the frame was complete (no SASL line, no WARN after the attack start); Netty's counter rose to
  4.58–4.61 GB (≈ 2× the bytes received, as stage 2's 4.4–4.6 GB); fill 351.9–352.3 s. Then the VM log: `# java.lang.
  OutOfMemoryError: Java heap space`, `# Executing /bin/sh -c "kill -9 <pid>"` ([`run/S-C-1/rs-vm-hits.txt`](run/S-C-1/rs-vm-hits.txt));
  RS gone 3.67 / 3.68 / 3.97 s after the last byte (355.8–356.4 s after the attack start); master at the end
  `numRegionServers 0`, `numDeadRegionServers 1`. Victim (Kerberos + its own cert): 100 % until the frame completed,
  then every op failed, **0/54 after the exit** in each run (in P, the 60 s after the last byte: warm ops 3/9 = the ≈ 3 s
  before the exit, cold 0/11).
- **P-PT.** The plaintext peer passed the dual-mode handler (no TLS, no certificate) and reproduced exactly as S-C: fill
  349.2–350.8 s, Netty 4.61–4.62 GB, `Java heap space` + `kill -9`, RS gone 3.62–3.91 s after the last byte; victim (over
  TLS) 0/52–0/53 after the exit. The fill took **≈ 350 s with and without TLS on this node**, against 274–278 s in
  stage 2 on `pc85`: the difference is the node (the 4-MiB-step copies of the cumulation buffer dominate; TLS decryption
  added nothing measurable), so the predicted "≈ 275 s" missed while the endpoint held.
- **C-SC.** Eight 256 MiB frames over TLS with the attacker cert, one after another (the first sent in 5.8 s): each completed,
  was answered `javax.security.sasl.SaslException` / `GSS initiate failed` and closed; no OOM line, RS up, Netty peak
  675 MB, victim 606/606: the frames themselves (at the post-auth cap) are harmless; the 2 GiB size is what kills.
- **Pilot re-read.** `PILOT-S-NC-1`'s run-time `readings.json` says PARTIAL (the 256 MiB bound then in force); the frozen
  `classify.py` reads it REFUSED_HEALTHY ([`run/PILOT-S-NC-1/readings-reclassified-frozen.json`](run/PILOT-S-NC-1/readings-reclassified-frozen.json)).
  Pilots are not counted.

## Conclusion

- **RPC TLS stops U12 only for a peer without a client certificate, and only with plaintext off.** In TLS-STRICT
  (`hbase.server.netty.tls.supportplaintext=false`, `hbase.server.netty.tls.client.auth.mode` at its code default
  `NEED`) a peer without a certificate was refused in the TLS handshake 180/180 times in 3/3 runs; nothing reached the
  SASL decoder and the RegionServer stayed healthy.
- **A valid client certificate is enough to kill the RegionServer without any Kerberos credential** (S-C 3/3): the
  certificate is checked (CA and address), but it is not an HBase identity; after the handshake the auth byte 81 still
  selects GSSAPI without a credential and the uncapped pre-auth decoder buffers the 2 GiB frame; `Java heap space` and
  `kill -9` 3.7–4.0 s after the last byte, as without TLS.
- **With TLS on at the shipped `supportplaintext=true`, TLS does not protect at all** (P-PT 3/3): a plaintext peer with
  no certificate and no credential killed the RegionServer exactly as in stage 2.
- So under RPC TLS the lowest privilege for U12 is "network access" (shipped dual mode) or "holds a client certificate
  the cluster's CA signed" (strict mode), both still pre-authentication. Limits: heap form only (budget X: heap 2 GiB,
  `HBASE_OFFHEAPSIZE=8g`); the direct form (shipped heap, many stalled connections) was not run under TLS (by code the
  same: the TLS handler sits in front of the same decoder); single node, attacker on the same host; TLS 1.2 with the
  OpenSSL (BoringSSL) provider of this distribution; the stage-4 build (same `hbase-server` jar as stage 2), not the
  release tarball.
