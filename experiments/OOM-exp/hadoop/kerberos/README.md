# Kerberos-secured single-node HDFS kit (Hadoop 3.4.2, node `pc26`)

*Set up 2026-12-08 for `paper/TODO-ATC27.md` O5/A7.* This kit lets the Kerberos arms of cases C1, B32 and C5 run
against a secure HDFS. It covers only the environment, the scripts and a smoke test, not the case runs.
Owner rules (2026-12-08): the KDC is Hadoop's own `MiniKdc`, run as an ordinary user JVM. Nothing is installed with apt
for Kerberos. `/etc/krb5.conf` and other system files stay unchanged. Node `pc26` only.

## Node and build

| Item | Value |
|---|---|
| Node | `pc26` = `pc26.cloudlab.umass.edu` (`hostname -f`; Java's canonical name of the local host too), experiment `jason92-331069` (`node1`), Ubuntu 22.04, 40 cores, 251 GiB |
| JDK | `openjdk version "1.8.0_514"` (`/usr/lib/jvm/java-8-openjdk-amd64`), unlimited crypto (`Cipher.getMaxAllowedKeyLength("AES")` = 2147483647) |
| Build | `setup-node.sh` full `mvn install -Pdist`: **`build exit 0 in 1873 s`** (Maven: BUILD SUCCESS, 31:11 min), 2026-12-08; `Hadoop 3.4.2`, 19 YARN jars |
| Distribution | `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (read-only for the kit) |

The first `setup-node.sh` run of 2026-12-08 stopped before the build with `no Hadoop source at .../stage4-runtime-verification/../../../../../systems/hadoop/source`.
Cause: `copy-source.sh` finds the source with a fixed `../../../../../` path. That path was written for the old
`jingsong/` subfolder and has been one level too high since the 2026-12-07 folder merge. The second run set
`HADOOP_SRC=<repo>/systems/hadoop/source` and ran the same full build (no `-rf`). It is **not fixed in the repo**
(other nodes need the same `HADOOP_SRC` until someone fixes it).

**2026-12-09 (owner): everything on `pc26` was deleted** — `/mydata/jingsong-oom/kerberos/` (run data, keytabs, dumps) and
`/mydata/jingsong-s4/` (the Hadoop build). To use the kit again on any node: run
`experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/setup-node.sh` (JDK 8 + Maven, full build, ≈ 30 min
with an empty `~/.m2`), then `start-kdc.sh` and `start-hdfs.sh` as below.

## Layout

Repo (this folder): `kit-env.sh` (sourced by all), `start-kdc.sh`, `make-conf.sh`, `start-hdfs.sh`, `kinit-as.sh`,
`stop-all.sh`, `smoke.sh`, `KitKinit.java`, `BlockTokenCheck.java`.

Node state `/mydata/jingsong-oom/kerberos/` (`$KR`):

| Path | What |
|---|---|
| `kdc/krb5.conf`, `kdc/port`, `kdc/minikdc.properties`, `kdc/minikdc.classpath`, `kdc/work/` | MiniKdc krb5.conf, port, settings, classpath (kerby jars from `~/.m2`), work dir |
| `keytabs/all.keytab` | **one keytab with all principals** (MiniKdc `main` writes one file); remade on every KDC start |
| `ccache/<name>` | ticket caches written by `kinit-as.sh` (deleted by `stop-all.sh` and on KDC start) |
| `conf/` | `HADOOP_CONF_DIR` (rewritten on every `start-hdfs.sh`); `conf-diff.txt` = diff vs the shipped `etc/hadoop` |
| `ssl/` | self-signed `keystore.jks` / `truststore.jks` (CN and SAN `pc26.cloudlab.umass.edu`, `localhost`; password `kitpass1`), made once |
| `name/`, `data/`, `tmp/` | NameNode, DataNode and `hadoop.tmp.dir` (`FRESH=1` wipes them) |
| `logs/`, `pids/` | daemon and KDC logs (`FRESH=1` moves the old ones to `logs/old-<time>/`); PID files `kdc.pid`, `hadoop-jason92-{namenode,datanode}.pid` |
| `classes/`, `smoke/` | compiled helpers; smoke logs `smoke-<time>.log` |

## Usage

```bash
K=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hadoop/kerberos
ssh pc26
$K/start-kdc.sh                                   # MiniKdc, detached; fresh keytab + krb5.conf each start
FRESH=1 NN_HEAP=2g DN_HEAP=2g $K/start-hdfs.sh    # conf, format if needed, NN then DN (hdfs --daemon), wait
$K/smoke.sh                                       # optional
. $K/kit-env.sh; export KRB5CCNAME=$($K/kinit-as.sh victim)   # a client shell as victim (or alice, nn = superuser)
hdfs dfs -ls /user/victim
$K/stop-all.sh                                    # DN, NN, KDC by PID; fails if a kit java process is left
```

- **KDC:** `org.apache.hadoop.minikdc.MiniKdc <workdir> <props> <keytab> <principals>` (`main`), realm
  **`EXAMPLE.COM`**, TCP only, bound to **`localhost`**. The port is random (`kdc.port=0`, or set it with `KDC_PORT=`)
  and recorded in `kdc/port` and in `krb5.conf` (`kdc = localhost:<port>`). The 2026-12-08 runs got 43927, 37989 and 35091.
  Principals: `nn/pc26.cloudlab.umass.edu`, `dn/pc26.cloudlab.umass.edu`, `HTTP/pc26.cloudlab.umass.edu`, `victim`,
  `alice` (an ordinary non-superuser). Each start is a new in-memory KDC with new keys. `start-kdc.sh` therefore
  refuses to start while kit daemons still run, and all old ticket caches become useless.
- **Pointing at the kit's krb5.conf, never `/etc`:** `kit-env.sh` exports `HADOOP_OPTS=-Djava.security.krb5.conf=$KR/kdc/krb5.conf`
  (all `hdfs` commands and daemons; add JVM flags with `HADOOP_OPTS_EXTRA`) and `KRB5_CONFIG`.
- **kinit without krb5-user:** the JDK's `sun.security.krb5.internal.tools.Kinit` is Windows-only and is not in
  OpenJDK 8 on Linux. `kinit-as.sh <name>` runs `KitKinit.java` instead. It uses Kerby's `KrbClient`, which is already
  on MiniKdc's classpath, to get a TGT from the keytab and write an MIT ticket cache. Hadoop's UGI reads that cache
  through `KRB5CCNAME`. A Java client can also log in directly with `UserGroupInformation.loginUserFromKeytab(princ, keytab)`
  (`BlockTokenCheck.java` does this).
- **Enctypes:** the keytab holds `aes128-cts-hmac-sha1-96` and `des3-cbc-sha1` (Kerby's default list). Tickets use
  aes128. The JDK has unlimited crypto, but MiniKdc's `main` cannot add AES256, so **there is no AES256 key**. The
  enctype list was not restricted further.
- **Daemon knobs (per case arm):** `NN_HEAP`, `DN_HEAP` (→ `HADOOP_HEAPSIZE_MAX`, default 2g each; checked: `NN_HEAP=3g DN_HEAP=1g`
  gave `-Xmx3g` / `-Xmx1g`), `NN_OPTS` / `DN_OPTS` (→ `HDFS_NAMENODE_OPTS` / `HDFS_DATANODE_OPTS`, e.g. GC log, heap dump),
  `NOFILE` (ulimit -n of the daemon), and `DAEMON_WRAP`, a prefix for the daemon start command (e.g. the harnesses'
  `sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=... --gid=... --`). The kit passes its environment
  explicitly through `/usr/bin/env`, so a sudo wrapper keeps it. Extra case properties go in `EXTRA_CORE_XML` /
  `EXTRA_HDFS_XML` as raw `<property>` elements. `RD=<dir>` puts conf, name, data, tmp and logs in a per-run folder.
  The KDC, keytab, SSL files and PIDs stay in `$KR`.
- After `start-hdfs.sh`: 1 live DataNode, out of safe mode, `/tmp` (1777), `/user/victim` and `/user/alice` owned by
  their users. Superuser = `jason92`, the OS user running the daemons; `nn/...` maps to it.

## Configuration: change from the stage-2 bring-up

The stage-2 harnesses (C1, B32, C5 `run.sh`) set only `fs.defaultFS=hdfs://<fqdn>:8020`, `hadoop.tmp.dir`,
`dfs.namenode.name.dir`, `dfs.datanode.data.dir` and `dfs.replication=1`. The kit keeps those five and adds only:

| File | Property | Value |
|---|---|---|
| core-site | `hadoop.security.authentication` | `kerberos` |
| core-site | `hadoop.security.authorization` | `true` (service-level ACLs: shipped `hadoop-policy.xml`, all `*`) |
| core-site | `hadoop.rpc.protection` | `authentication` (= shipped default, written explicitly) |
| core-site | `hadoop.security.auth_to_local` | `RULE:[2:$1/$2@$0]([nd]n/.*@EXAMPLE\.COM)s/.*/jason92/`, `RULE:[2:$1/$2@$0](HTTP/.*@EXAMPLE\.COM)s/.*/jason92/`, `DEFAULT` (`hadoop kerbname`: `nn/pc26...@EXAMPLE.COM to jason92`, `victim@EXAMPLE.COM to victim`) |
| hdfs-site | `dfs.block.access.token.enable` | `true` |
| hdfs-site | `dfs.namenode.kerberos.principal` / `dfs.datanode.kerberos.principal` | `nn/_HOST@EXAMPLE.COM` / `dn/_HOST@EXAMPLE.COM` |
| hdfs-site | `dfs.namenode.keytab.file` / `dfs.datanode.keytab.file` / `dfs.web.authentication.kerberos.keytab` | `$KR/keytabs/all.keytab` |
| hdfs-site | `dfs.namenode.kerberos.internal.spnego.principal`, `dfs.web.authentication.kerberos.principal` | `HTTP/_HOST@EXAMPLE.COM` |
| hdfs-site | `dfs.data.transfer.protection` | `authentication` (SASL on data transfer = the documented no-root secure DataNode) |
| hdfs-site | `dfs.http.policy` | `HTTPS_ONLY` (required with SASL and non-privileged ports) |
| ssl-server.xml / ssl-client.xml | keystore / truststore location, password, type `jks` | `$KR/ssl/*.jks` |

Everything else is the shipped default, including the DataNode ports: data `9866`, IPC `9867` and HTTPS `9865` are
all non-privileged, with no jsvc and no root. The NameNode uses RPC `8020` and HTTPS `9871`. **HTTP ports 9870 and
9864 are closed** (connection refused). Every capacity setting stays at the shipped value. `hdfs getconf`:
`ipc.maximum.data.length=134217728`, `ipc.server.max.connections=0`, `dfs.data.transfer.max.packet.size=16777216`,
`dfs.datanode.max.transfer.threads=4096`, `dfs.encrypt.data.transfer=false`.

## Smoke test (cycle 3, 2026-12-08, `FRESH=1 NN_HEAP=3g DN_HEAP=1g`; log `$KR/smoke/smoke-20261208-211456.log`)

Times are MST, Hadoop log stamps are UTC (+7 h). Earlier cycles 1 (`smoke-20261208-211149.log`) and 2 gave the same results.

| Check | Result | Key line |
|---|---|---|
| (a) `victim` (TGT from keytab via `kinit-as.sh`) mkdir/put/ls/get/cmp/rm of a 3,000,000-byte file | **PASS** 21:15:08 | `TGT for victim@EXAMPLE.COM enctype aes128-cts-hmac-sha1-96`; `-rw-r--r-- 1 victim supergroup 3000000 ... /user/victim/smoke/payload`; `get == put` |
| (b) same command, no ticket (`KRB5CCNAME` → missing file) | **PASS** (refused) 21:15:10 | `org.apache.hadoop.security.AccessControlException: Client cannot authenticate via:[TOKEN, KERBEROS]` |
| (c) client with `-D hadoop.security.authentication=simple`, `HADOOP_USER_NAME=victim` | **PASS** (refused by NN) 21:15:12 | `mkdir: SIMPLE authentication is not enabled.  Available:[TOKEN, KERBEROS]` |
| (d) DataNode log: Kerberos login, block tokens, SASL required | **PASS** 21:15:20 | `Login successful for user dn/pc26.cloudlab.umass.edu@EXAMPLE.COM using keytab file all.keytab`; `Block token params received from NN: for block pool BP-216296194-... keyUpdateInterval=600 min(s), tokenLifetime=600 min(s)`; for the raw non-SASL client of E0: `Failed to read expected SASL data transfer protection handshake from client at /198.22.255.36:54580` |
| (e) write without a valid block token (`BlockTokenCheck.java`, as `alice`; a raw DataTransferProtocol client built from the stock classes `SaslDataTransferClient` + `Sender`, bypassing `DFSOutputStream`) | **PASS** 21:15:15 (5/5) | E0 plain `writeBlock` without SASL → `Connection reset`; E1 SASL with a tampered token password → `DIGEST-MD5: digest response format violation. Mismatched response.`; E2 `writeBlock` with an empty token → `ERROR_ACCESS_TOKEN` (DN: `Block token verification failed: op=WRITE_BLOCK ... Unable to de-serialize block token identifier for user=null`); E3 with another block's READ token → `ERROR_ACCESS_TOKEN` (DN: `... access modes=[READ] ... doesn't apply to block ...`); E4 its own WRITE token (control) → `SUCCESS` |
| info: raw socket to NN 8020, no credentials | — | header `hrpc` v9 with authProtocol NONE → NN answers `SIMPLE authentication is not enabled.  Available:[TOKEN, KERBEROS]` and closes; with authProtocol SASL (`0xDF`) and then a 1 MiB frame length → connection held open, no reply in 3 s |
| JMX over HTTPS without credentials | works | `curl -sk https://pc26.cloudlab.umass.edu:9865/jmx?...DataNodeInfo` → `"XceiverCount" : 0`; NN `:9871` → `"NumLiveDataNodes" : 1` |

Other checks: `alice` gets `Access denied for user alice. Superuser privilege is required for operation datanodeReport`.
`alice` also cannot `chown /tmp`, while the `nn` principal can. `start-kdc.sh` and `start-hdfs.sh` run a second time
print "already running" and change nothing.

**Stop (21:15:25–28 and again at 21:15:36):** `DataNode pid 24774 stopped`, `NameNode pid 24624 stopped`, `KDC pid 24278 stopped`.
An independent check followed: `pgrep -u jason92 -a -x java` returned nothing, 0 sockets were listening on
8020/9866/9867/9865/9871/35091, and `pids/` was empty. The node lock `/mydata/s4/NODE-LOCK` was left in place.

## Notes for the case agents (C1, B32, C5)

- **Harness changes needed:** the old `run.sh` files use `HADOOP_USER_NAME=victim` and `http://<h>:9870|9864/jmx`.
  Under this kit a client user is a ticket (`KRB5CCNAME=$(kinit-as.sh victim)`, or a keytab login in Java probes),
  and JMX is `curl -sk https://<h>:9871|9865/jmx` (no SPNEGO on `/jmx`). Admin steps use `kinit-as.sh nn`.
  `hdfs dfsadmin -safemode wait` and the `mkdir`/`chown` calls also need a ticket.
- **C1 (NN 8020, `ipc.maximum.data.length`):** an unauthenticated raw client still gets past the connection header if
  it declares authProtocol SASL (`0xDF`). `Server.Connection.readAndProcess` then reads the 4-byte length, checks it
  only against `ipc.maximum.data.length` and allocates `ByteBuffer.allocate(dataLength)` **before any SASL exchange**.
  The smoke probe saw the connection held open. Whether many such frames OOM the NN is the case agent's measurement.
  authProtocol NONE is refused at once.
- **B32 / C5 (DN 9866):** every DataTransferProtocol connection must first complete the SASL handshake (`DIGEST-MD5`
  with a block token as the credential: E0, E1). Only then is the op header read (B32's `vintPrefixed`), and only after
  that the packets (C5). So the trigger needs a Kerberos principal that can get *some* block token from the NN, e.g.
  `alice` creating or reading her own file. The SASL handshake accepts any valid token, not one for the target block
  (E2/E3 passed SASL with block 2's token). The per-op token check (`checkAccess`) runs inside `writeBlock`/`readBlock`
  after the op header has been parsed. Use `SaslDataTransferClient.socketSend(...)` as in `BlockTokenCheck.java`, then
  write raw bytes to the returned streams. With `dfs.data.transfer.protection=authentication`, the SASL streams after
  the handshake are not wrapped (QOP `auth`), so the raw bytes go through as they are.
- The DN data port is the shipped `0.0.0.0:9866`; DN IPC `9867`, DN HTTPS `9865`. KDC port changes on each start (`$KR/kdc/port`).
- MiniKdc keeps tickets valid 24 h (`max.ticket.lifetime=86400000`); block tokens last 600 min. Re-run `kinit-as.sh` for longer runs.
