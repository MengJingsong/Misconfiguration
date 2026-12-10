# Kerberos-secured single-node HBase kit (HBase 2.6.7, node `pc85`)

*Set up 2026-12-10 for OOM-exp case `hbase:U12` (pre-auth SASL frame lead,
[`../leads/sasl-preauth-frame.md`](../leads/sasl-preauth-frame.md); owner approval to run it on `pc85`, 2026-12-10).*
This kit brings up one HBase 2.6.7 (ZooKeeper, HMaster, RegionServer) with Kerberos authentication and the
AccessController, on one node, with Hadoop's `MiniKdc` as the KDC. It covers the environment, the scripts and a smoke
test only, not the case runs. Same owner rules as the Hadoop kit ([`../../hadoop/kerberos/README.md`](../../hadoop/kerberos/README.md)):
the KDC is an ordinary user JVM, nothing is installed with apt for Kerberos, `/etc/krb5.conf` and other system files
stay unchanged.

## Node and build

| Item | Value |
|---|---|
| Node | `pc85` = `pc85.cloudlab.umass.edu` (`hostname -f`; `hostname` is `node1.jason92-330682...`, used only in log file names), Ubuntu 22.04.2, kernel 5.15.0-203, 32 cores, 125 GiB RAM, 8 GiB swap partition (unused), cgroup v2 |
| JDK | `openjdk version "1.8.0_514"` (`/usr/lib/jvm/java-8-openjdk-amd64`; the default `java` on the node is 11, not used) |
| HBase | the HBase stage-4 build `/mydata/jingsong-s4-hbase/hbase-2.6.7` (read-only; the kit copies it), Netty `hbase-shaded-netty-4.1.14` = Netty 4.1.131.Final |
| MiniKdc | `~/.m2/repository/org/apache/hadoop/hadoop-minikdc/3.4.2/hadoop-minikdc-3.4.2.jar`; its runtime classpath (Kerby 2.x, 24 jars) is resolved offline from the node's Hadoop 3.4.2 build tree `/mydata/jingsong-s4/hadoop-base` (`mvn -o dependency:build-classpath`) |
| `ulimit -n` | RegionServer: 1,048,576 (`/proc/<pid>/limits`); an ssh shell: 1024 soft (the U12 attacker raises its own soft limit to the hard one) |

## Layout

Repo (this folder): `kit-env.sh` (sourced by all), `start-kdc.sh`, `make-conf.sh`, `start-hbase.sh`, `kinit-as.sh`,
`stop-all.sh`, `smoke.sh`, `KitKinit.java` (copied unchanged from the Hadoop kit), `KitClient.java`, `raw_sasl_probe.py`,
`smoke-logs/` (the smoke log of 2026-12-10, lines cut at 400 characters).

Node state, default `KR=/mydata/jingsong-oom-hbase/U12/kit` (override `KR` for another case):

| Path | What |
|---|---|
| `kdc/krb5.conf`, `kdc/port`, `kdc/minikdc.properties`, `kdc/minikdc.classpath`, `kdc/work/` | MiniKdc krb5.conf, port, settings, classpath, work dir |
| `keytabs/all.keytab` | one keytab with every principal (remade on every KDC start) |
| `ccache/<name>` | ticket caches written by `kinit-as.sh` |
| `classes/` | compiled `KitKinit`, `KitClient` (and a case's own clients) |
| `run/` (`RD`, overridable) | `conf/` (`HBASE_CONF_DIR`, rewritten on every start; `conf-diff.txt` = diff vs the shipped `conf/`), `tmp/` (`hbase.tmp.dir`, `FRESH=1` wipes it), `logs/`, `pids/` |
| `hbase/` (`HB`, overridable) | the distribution copy the daemons run from (copied from the base on first start) |
| `smoke/` | smoke logs `smoke-<time>.log` |

## Usage

```bash
K=/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/OOM-exp/hbase/kerberos
ssh pc85        # check and take /mydata/s4/NODE-LOCK first (HANDOFF.md)
$K/start-kdc.sh                                  # MiniKdc, detached; fresh keytab + krb5.conf each start
FRESH=1 RS_HEAP=2g $K/start-hbase.sh             # conf, then ZK, HMaster, RS (hbase-daemon.sh); waits for the master
$K/smoke.sh                                      # optional
. $K/kit-env.sh; export KRB5CCNAME=$($K/kinit-as.sh victim)   # a client shell as victim (or alice; hbase = superuser)
java $KRBOPT -cp "$(kitcp)" KitClient putget kitsmoke
HBASE_ONLY=1 $K/stop-all.sh                      # RS, HMaster, ZK by PID; keeps the KDC (keys stay valid)
$K/stop-all.sh                                   # the same plus the KDC; exits 1 if a kit JVM or listener is left
```

- **KDC:** `org.apache.hadoop.minikdc.MiniKdc` `main`, realm **`EXAMPLE.COM`**, TCP, bound to `localhost`, random port
  (recorded in `kdc/port`; 38135 on 2026-12-10). Principals: **`hbase/pc85.cloudlab.umass.edu`** (HMaster and
  RegionServer; short name `hbase` = the HBase superuser, since the daemons log in as it), **`victim`**, **`alice`**
  (ordinary principals, no grants). Keys: `aes128-cts-hmac-sha1-96` and `des3-cbc-sha1` (Kerby defaults; no AES256).
  Tickets last 24 h. Each start is a new KDC with new keys, so `start-kdc.sh` refuses to start while kit daemons run.
- **krb5.conf without `/etc`:** every JVM gets `-Djava.security.krb5.conf=$KR/kdc/krb5.conf` (`$KRBOPT`) through
  `HBASE_ZOOKEEPER_OPTS`, `HBASE_MASTER_OPTS`, `HBASE_REGIONSERVER_OPTS` (never `HBASE_OPTS`: if `HBASE_OPTS` is set,
  `bin/hbase` drops its CMS default) and on the client command line.
- **kinit without krb5-user:** `kinit-as.sh <name>` (`KitKinit.java`, Kerby `KrbClient`) writes an MIT ticket cache; the
  HBase client's UGI reads it through `KRB5CCNAME`. A Java client can also log in from the keytab
  (`UserGroupInformation.loginUserFromKeytab`), as the U12 victim client does.
- **Daemon knobs (per case arm):** `RS_HEAP` / `RS_OFFHEAP` → `HBASE_HEAPSIZE` / `HBASE_OFFHEAPSIZE` of the RegionServer
  only (unset = shipped default: no `-Xmx`, direct = heap); `RS_OPTS` / `MASTER_OPTS` (extra JVM flags, e.g. NMT, GC log,
  heap dump); `RS_WRAP` (a command prefix for the RS start, e.g. `systemd-run --user --scope -q -p MemorySwapMax=0 --`);
  `EXTRA_SITE_XML` (raw `<property>` elements, for control or intervention arms only); `RD`, `HB` (a per-run folder and
  distribution copy). ZooKeeper and the HMaster run at the shipped default heap.
- `start-hbase.sh` refuses to start while any HBase/ZooKeeper JVM or a listener on 2181/16000–16039 exists (one case per
  node), and prints the daemons' `Login successful for user hbase/pc85.cloudlab.umass.edu@EXAMPLE.COM using keytab`.

## Configuration: changes from the shipped defaults

The bring-up is the one of [`../node-requirements.md`](../node-requirements.md) (shipped `conf/`, `hbase.tmp.dir` → the
run folder, `hbase.cluster.distributed=true`, the shipped `hbase.unsafe.stream.capability.enforce=false` kept). The kit
adds only security settings (none is a capacity constraint):

| File | Property | Value | Why |
|---|---|---|---|
| hbase-site | `hbase.security.authentication` | `kerberos` | secured cluster (the lead's precondition) |
| hbase-site | `hbase.security.authorization` | `true` | AccessController enforcement |
| hbase-site | `hbase.coprocessor.master.classes`, `hbase.coprocessor.region.classes`, `hbase.coprocessor.regionserver.classes` | `org.apache.hadoop.hbase.security.access.AccessController` | the reference guide's secure-operation setup (no `TokenProvider`: DIGEST still reaches its SASL server, smoke (e)) |
| hbase-site | `hbase.master.kerberos.principal`, `hbase.regionserver.kerberos.principal` | `hbase/_HOST@EXAMPLE.COM` | server principals |
| hbase-site | `hbase.master.keytab.file`, `hbase.regionserver.keytab.file` | `$KR/keytabs/all.keytab` | server keytab |
| core-site (new file in the run's conf) | `hadoop.security.authentication` | `kerberos` | Hadoop's UGI reads it only from `core-site.xml` on the classpath; set only in hbase-site, the daemons stayed `jason92 (auth:SIMPLE)` and the RS could not report to the master ("Found no valid authentication method from options", first start 2026-12-10 06:13) |

Left at the shipped defaults, among others: `hbase.ipc.server.fallback-to-simple-auth-allowed` (**false**),
`hbase.rpc.protection` (`authentication`), `hbase.ipc.max.request.size` (256 MiB), `hbase.rpc.server.impl` (Netty),
`hbase.netty.rpcserver.allocator` (pooled), `hbase.netty.worker.count` (0 → 2 × cores), every capacity setting, and
`hbase.security.authentication.ui` (`simple`: the info servers on 16010/16030, including `/jmx` and `/conf`, answer
without SPNEGO, which the samplers use). **ZooKeeper is not secured** (no JAAS file, so HBase's
`ZKAuthentication.isSecureZooKeeper` is false and znodes keep open ACLs); this only concerns the ZooKeeper port, not
the RPC path the kit is for. Record it if a case touches ZooKeeper.

## Smoke test (2026-12-10 06:18 UTC, `RS_HEAP=2g`; log `smoke-logs/smoke-20261210-061812.log`)

| Check | Result | Key line |
|---|---|---|
| KDC up, daemons log in from the keytab | **PASS** | `KDC up: ... port 38135`; master and RS: `Login successful for user hbase/pc85.cloudlab.umass.edu@EXAMPLE.COM using keytab file all.keytab`; `HBase up after 16s ... numRegionServers=1`; `System coprocessor org.apache.hadoop.hbase.security.access.AccessController loaded` |
| (a) `hbase` (kinit'd) creates `kitsmoke`, grants RW to `victim` | **PASS** | `LOGIN hbase/pc85...@EXAMPLE.COM (auth:KERBEROS)`; `SETUP-OK ... user=victim, ... actions=READ,WRITE` |
| (b) `victim` (kinit'd) Put/Get of 1 KiB, twice | **PASS** | `PUTGET-OK put 723 ms, get 18 ms, 1024 B`; `PUTGET-OK put 628 ms, get 18 ms`; RS: `Connection from ... sasl=true, ugi=victim@EXAMPLE.COM (auth:KERBEROS)` |
| (c) `alice` (kinit'd, no grant) Put | **PASS** (denied) | `AccessDeniedException: Insufficient permissions (user=alice@EXAMPLE.COM, scope=default:kitsmoke, ... action=WRITE)` (`AccessController.prePut`) |
| (c2) no ticket (Kerberos client, empty cache) | **PASS** (refused) | `LOGIN jason92 (auth:SIMPLE)`; `Found no valid authentication method from options` |
| (d) a SIMPLE client as `victim` | **PASS** (refused) | `SIMPLE-REFUSED after 3341 ms: ... ConnectionClosedException: Connection closed` |
| (e) raw socket, no credentials, preamble auth 81 (GSSAPI) + one 16-byte junk SASL frame | **PASS** (SASL decoder reached) | reply 64 B, status 1 (ERROR), `javax.security.sasl.SaslException` / `GSS initiate failed`, closed by the server after 11 ms; RS: `ERROR ... NettyHBaseSaslRpcServerHandler: Error when doing SASL handshade, provider=...GssSaslServerAuthenticationProvider` with `GSSException: Defective token detected (Mechanism level: GSSHeader did not find the right tag)` at `NettyHBaseSaslRpcServerHandler.channelRead0(NettyHBaseSaslRpcServerHandler.java:60)`; `Auth failed for ...: Unknown` |
| (e) the same with auth 82 (DIGEST) | **PASS** (SASL decoder reached) | reply 89 B, status 1, `DIGEST-MD5 must not have an initial response`, closed after 21 ms; RS: `provider=...DigestSaslServerAuthenticationProvider` |
| (e) preamble auth 80 (SIMPLE), nothing after | **PASS** (refused at the preamble) | reply 99 B: an RPC error response `org.apache.hadoop.hbase.security.AccessDeniedException` / `Authentication is required`, closed after 3 ms |
| (e) preamble auth 81, no frame | info | no reply in 3 s, connection kept open (the SASL decoder waits for a frame; no idle timeout) |
| RS after (e) | up | `authenticationSuccesses 8, authenticationFailures 2` (IPC JMX) |

No frame larger than 16 bytes was sent and no memory was read. `KitClient.java`'s exception text was shortened (1500 →
400 characters) after the smoke run; nothing else changed.

**Also checked 2026-12-10 (U12 stage-1 harness check, no attacker):** the U12 victim client (`U12Control`, keytab login as
`victim`) did setup and a 20-s probe: every op 100 % (`warm:get1k/put1k/scan1m/put256k/put5m` 20/20, `cold:get1k/scan1m`
4/4); the sampler reads the IPC bean (`nettyDirectMemoryUsage` 125,829,120 at idle, `authenticationFailures`). The U12
intervention build (`harness/build-patched.sh`, jar sha256 `1950a1ab3d0826eb`; base `c28a65afd9c32ee9`) passed the same
Put/Get and 16-byte GSSAPI checks, and a 10-byte probe declaring a 2,147,483,632-byte frame got
`TooLongFrameException: Adjusted frame length exceeds 268435456: 2147483636 - discarded` at once.

**Stop (06:29:44–50 UTC):** `RegionServer ... stopped`, `HMaster ... stopped`, `ZooKeeper ... stopped`, `KDC ... stopped`;
`nothing of the kit left: no HBase/ZooKeeper/MiniKdc JVM, no listener on 2181, 16000-16039 or KDC port 38135`;
`pgrep -u jason92 java` empty. The node lock `/mydata/s4/NODE-LOCK` (`jingsong-sasl U12 2026-12-10`) was removed.
Left on the node: `/mydata/jingsong-oom-hbase/U12/` (`kit/` state and logs, `src/a/` pinned source, `hbase-patched/`
406 MiB for the U12 intervention arms).

## Notes for case agents

- Re-run `start-kdc.sh` at the start of a session (the KDC is in memory; keys change on every start). A case's run
  script can keep one KDC for all its runs and restart only the HBase daemons (`HBASE_ONLY=1 stop-all.sh`).
- The HMaster sometimes needs longer than 30 s to stop on TERM; `stop-all.sh` then kills it (`killed (-9)`), which is
  harmless for a fresh `FRESH=1` start.
- Raw pre-auth clients need no ticket: the preamble `HBas`, version 0, auth byte 81 or 82 reaches the SASL negotiation
  decoder (`NettyRpcServerPreambleHandler.java:82-88`); auth byte 80 is refused because fallback to simple auth is off.
