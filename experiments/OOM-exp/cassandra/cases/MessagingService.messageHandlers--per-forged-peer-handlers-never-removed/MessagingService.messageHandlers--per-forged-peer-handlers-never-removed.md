# B31 (OC-739) — MessagingService.messageHandlers: every distinct `from` claimed in an internode handshake leaves an `InboundMessageHandlers` with 14 JMX MBeans that is never removed  <!-- file: cassandra/cases/MessagingService.messageHandlers--per-forged-peer-handlers-never-removed/MessagingService.messageHandlers--per-forged-peer-handlers-never-removed.md -->

| Field | Value |
|---|---|
| Case ID | `B31` (B = bypass case, renamed from `U20` by the owner 2026-12-08 — reclassified as bypass (release defect: per-peer handler state sits outside every internode limit and is released only for gossip members); the stage-2 text below keeps the original wording. Original note: U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"). Kind: **multiplicity** (the number of distinct claimed peers) with a **release defect** (release exists only for gossip members). ID reserved by the coordinator after U18 = OC-86 and B30 = OC-738; no other `B31` exists under `experiments/OOM-exp/cassandra/` (grep, 2026-12-08 00:57 EST: the only `B31…` strings are the run names `U2048a`/`U2048b` of the commit-log replay case's harness) |
| From | `cassandra:OC-739` of the phase 1 OOM candidate list |
| Phase-1 case file | `none` (the row came from the phase-2 re-triage of 2026-12-07) |
| System / pinned source | Cassandra 5.0.9 (`systems/cassandra/source/`, `build.xml:36` `base.version` 5.0.9), OpenJDK 11.0.33.1, x86_64 node `pc89` |
| Interface / threat level | internode port 7000 (`storage_port`), **network peer (no credentials)** (owner rules of 2026-12-07, README "malicious users", "harm to others only", "reachable interfaces") |
| Sibling cases | [U18](../ByteBufferUtil.read--forged-peer-declared-length-internode/ByteBufferUtil.read--forged-peer-declared-length-internode.md) (OC-86): its handshake analysis (§2.1 steps 1–2, §2.5 A–B) and its forged-peer client `harness/u18peer.py` are reused unchanged. [B30](../Message.deserializeParams--forged-peer-declared-count-before-size-check/Message.deserializeParams--forged-peer-declared-count-before-size-check.md) (OC-738): structure of this design. Both kept one fixed `from` per JVM on purpose, so neither exercises this holder |
| Stage 1 (design) | OOM-agent stage-1 subagent on `pc63`, 2026-12-08 00:55–01:20 EST; nothing run on any node (read-only `ssh pc89` state checks only; the driver below was exercised against a 30-line local fake acceptor on `pc63` loopback, not against Cassandra) |
| Stage 2 (verify) | fresh stage-2 subagent on `pc63` driving `pc89`, 2026-12-08 01:17–05:10 EST; §3–§4 |
| Verdict | **true positive** (`verified-OOM · deployment` at 2,048 MiB) |
| Client type | malicious — ~144,500 handshake-only internode connections from one host, each claiming a new forged from address; forged peers repeated for no purpose (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive.** Handshake-only connections from one unauthenticated host, each claiming a new
  TEST-NET `from` and closed after the 12-byte `Accept` (no message), killed the node **3/3 at 2 GiB** (`Java heap space` →
  shipped `kill -9`, exit 137) at 144,520–144,545 claimed peers, 640–681 s after the first handshake. R0b measured **14,149 B and
  exactly 14 MBeans per claimed peer**; the dumps hold 144,554–144,568 `InboundMessageHandlers` and 87.7 % of live bytes in the
  per-peer metric/JMX classes; the OOM thread is an event loop inside `setupMessagingPipeline`. The same 367,000 handshakes with
  one `from` (3/3) and 73,000 distinct peers (3/3, held at 1,045 MiB with no release) left the node serving; releasing a
  non-member's set at its last close removed the endpoint (3/3, every handshake accepted). The node never contacted a forged
  address. Side finding: an O(n) `Collections.min` per handshake saturates the internode event loops and makes the attack
  take ≈ 10 min (owner note). At 8 GiB (1 run) the state kept growing linearly (314,939 peers, 4.3 GiB) but the 1-h cap ended the run before the OOM.
- **Hypothesis under test (stage 1):** a host that can open TCP to a node's `listen_address:7000` sends only the 19-byte
  internode `Initiate`, reads the 12-byte `Accept` and closes, each time claiming a different `from` (address × port).
  For every new `from` the node creates, in the event-loop task that wrote the `Accept`, an `InboundMessageHandlers`
  (`net/MessagingService.java:670-681`, called from `net/InboundConnectionInitiator.java:508`) with 14 metrics, each a
  codahale registry entry and a platform JMX MBean (`metrics/InternodeInboundMetrics.java:55-68`), plus a messaging-version
  entry (`InboundConnectionInitiator.java:472`). Closing the connection removes only the per-connection handler
  (`net/InboundMessageHandlers.java:165-170`); the per-peer set is removed only by `Gossiper.removeEndpoint`
  (`gms/Gossiper.java:740`, `:743`), which never runs for an address gossip does not know. Predicted ≈ 21 KB (12–35 KB) of
  live heap per forged peer, so ≈ 95,000 handshakes (57,000–167,000) fill a 2 GiB heap: `Java heap space`, then the shipped
  `-XX:OnOutOfMemoryError="kill -9 %p"` ends the node for every client.
- **Root cause claimed:** unprotected accumulation by multiplicity: the number of distinct inbound peers is bounded by
  nothing (the key is attacker-chosen, 2⁴⁸ IPv4 address × port values), each costs a fixed per-peer metric/JMX object graph,
  and the only release path is tied to gossip membership, on an interface that ships without authentication.

## 1. Candidate

### 1.1 The row (quoted)

Phase 1 OOM candidate list
([`phase1-oom-candidates.md`](../../../../capacity-enforcement-exp/cassandra/stage5-oom-clue-find/phase1-oom-candidates.md),
line 748, read 2026-12-08 01:00 EST; read only, not edited):

> | OC-739 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | Per-forged-peer inbound handlers never removed: every distinct handshake `from` (attacker-chosen, `HandshakeProtocol.java:173`) gets a new `InboundMessageHandlers` via `computeIfAbsent` (`MessagingService.java:670-681`) with an `InternodeInboundMetrics` of 14 gauges, each also a JMX MBean (`InternodeInboundMetrics.java:53-68`; `CassandraMetricsRegistry.java:155-160`, `:229-262`). Only `Gossiper.removeEndpoint` removes them (`MessagingService.java:520-525`; `Gossiper.java:743`), so forged addresses stay forever. No limit on internode connections or peers. Network peer (no credentials): est. 15-50 KB per forged peer (to measure), ~70,000 handshakes of ~30 bytes fill a 2 GiB heap. [details](runs/interfaces-2026-12-07.md#4-new-per-forged-peer-inbound-handlers-kept-forever-proposed-oc-739) | — | open |

The proposing analysis
([`runs/interfaces-2026-12-07.md`](../../../../capacity-enforcement-exp/cassandra/stage5-oom-clue-find/runs/interfaces-2026-12-07.md)
§4 and §8 item 2, commit c339a8c40) was treated as a hypothesis. Every `file:line` below was re-read in
`systems/cassandra/source/`. Its claims hold, with these precisions:
1. **No frame is needed.** The handlers are created during the handshake, after the `Initiate` alone: `initiate()` writes the
   `Accept` (`InboundConnectionInitiator.java:338-344`) and then, in the same decode call, `setupMessagingPipeline`
   (`:361`, `:468-526`) calls `getInbound(from)` (`:508`). §8 item 2's "loop handshakes … closing each connection" is
   therefore the whole trigger; each handshake is 19 bytes out and 12 bytes back.
2. The 14 registrations are `InternodeInboundMetrics.java:55-68` (`:53` builds the name factory); `release()` is `:71-87`.
3. `versions.set(from, …)` (`InboundConnectionInitiator.java:472`) also recomputes `minClusterVersion` with
   `Collections.min` over every entry (`net/EndpointMessagingVersions.java:45-52`): O(n) CPU per handshake, n = distinct
   peers so far (a cost, not a memory holder; §2.1 step 10).
4. Size: my own estimate is ≈ 21 KB per peer (§2.4), inside the row's 15–50 KB; not measured until R0.

### 1.2 Relation to other rows and cases

| Row / case | Holder | Relation to B31 |
|---|---|---|
| OC-86 / **U18**, OC-738 / **B30** | one transient array per message | **distinct holder; same interface and client.** Both used one fixed `from` per JVM (U18 §2.5 "so each JVM creates exactly one forged-peer handler set, OC-739's holder, and it stays small"). B31 reuses U18's `u18peer.py` unchanged and adds a thin multi-handshake driver (§2.5 E) |
| OC-740 (forged gossip state) | gossip `endpointStateMap` | not tested. B31 sends no gossip message, so no state is applied (§2.1 step 9) |
| OC-404 / **U14** (`per-table-metrics-heap--empty-long-named-table-ddl`, true positive) | per-name metrics, `ObjectName`s and name strings | **same holder class** (eager per-name metrics/JMX state no budget counts), different owner (claimed peer vs table), trigger (handshake vs DDL) and role (network peer vs DDL role). U14's measurements (≈ 1.0–1.6 KB per MBean, OOM at 98 % live at 2 GiB) anchor §2.4; its `Jmx.java` (`MBEANCOUNT`) and `HprofScan.java` are reused |

### 1.3 Phase-1 case and stage-4 result

None. OC-739 was proposed by the 2026-12-07 re-triage, not by a phase-1 case: there is no constraint, check or stage-4
measurement to cite. No capacity setting claims the holder (§2.2).

### 1.4 JIRA prior art (read only; nothing posted)

REST API `https://issues.apache.org/jira/rest/api/2/search`, `project = CASSANDRA`, requests ≥ 2.5 s apart, snapshot
2026-12-08 00:59–01:08 EST. U18 §1.4's general internode-authentication queries are not repeated.

| # | JQL (after `project = CASSANDRA AND`) | Hits |
|---|---|---|
| Q1 | `text ~ "InboundMessageHandlers"` | 50 (first 15 skimmed: none on point) |
| Q2 | `text ~ "InternodeInboundMetrics"` | 1 (CASSANDRA-14572, virtual tables) |
| Q3 | `text ~ "removeInbound"` | 0 |
| Q4 | `text ~ "inbound metrics" AND text ~ "leak"` | 1 (CASSANDRA-15066) |
| Q5 | `text ~ "InboundConnection" AND text ~ "metrics" AND text ~ "leak"` | 0 |
| Q6 | `text ~ "messageHandlers"` | 15 (pre-4.0 streaming/`MessagingService`; none on point) |
| Q7 | `text ~ "internode" AND text ~ "handshake" AND text ~ "leak"` | 5 |
| Q8 | `summary ~ "metrics" AND summary ~ "leak"` | 0 |
| Q9 | `text ~ "MBean" AND text ~ "leak" AND text ~ "endpoint"` | 11 |
| Q10 | `text ~ "EndpointMessagingVersions"` | 3 (CASSANDRA-15946, -19178, -18657) |
| Q11 | `text ~ "InternodeOutboundMetrics" AND text ~ "leak"` | 0 |
| Q12 | `text ~ "internode" AND text ~ "spoof"` | 1 (CASSANDRA-18428, encryption-options equality) |
| Q13 | `text ~ "handshake" AND text ~ "OutOfMemoryError" AND text ~ "internode"` | 0 |
| Q14 | `text ~ "InboundConnection" AND text ~ "removenode"` | 0 |
| Q15 | `text ~ "inbound" AND text ~ "metrics" AND text ~ "not removed"` | 9 (none on point) |
| Q16 | `text ~ "minClusterVersion"` | 0 |
| Q17 | `text ~ "InboundConnection" AND text ~ "JMX"` | 0 |
| Q18 | `text ~ "metrics" AND text ~ "removed node" AND text ~ "internode"` | 19 (first 15 skimmed: none on point) |
| Q19 | `text ~ "MBean" AND text ~ "OutOfMemoryError" AND text ~ "metrics"` | 0 |
| Q20 | `text ~ "internode_authenticator" AND text ~ "unauthenticated"` | 2 (CASSANDRA-17661, -20052) |
| Q21 | `text ~ "Connection" AND text ~ "metrics" AND text ~ "never removed"` | 32 (first 15 skimmed) |
| Q22 | `summary ~ "internode" AND summary ~ "metrics"` | 1 (CASSANDRA-16193) |

Read (`/rest/api/2/issue/<KEY>`): CASSANDRA-15066 (comments grepped for "inbound metric" and "leak"), -14888, -16193,
-17661.

| Issue | State | What it reports | Match to B31 |
|---|---|---|---|
| CASSANDRA-15066 "Improvements to Internode Messaging" (2019) | Fixed 4.0 | the 4.0 rewrite that introduced per-peer `InboundMessageHandlers` and their metrics; its "leak" comments are about **outbound** connections to logically dead endpoints ("today these would effectively leak connections") | **related**: origin of the holder; inbound per-peer state not discussed |
| CASSANDRA-14888 "Several mbeans are not unregistered when dropping a keyspace and table" (2018) | Fixed 4.0 | metrics/MBeans left behind after DROP | **related**: same defect class (per-name metrics not released), different holder and trigger |
| CASSANDRA-16193 "Add tests for Messaging/Internode metrics" (2020) | Open | no tests for internode metrics | related only |
| CASSANDRA-17661 "certificate based internode authentication" (2022) | Fixed 5.0 | `MutualTlsInternodeAuthenticator`, opt-in | **related**: the opt-in admission control that would refuse a forged peer; off by default (`AllowAllInternodeAuthenticator`) |
| CASSANDRA-19178, -18657 | Open | `EndpointMessagingVersions` / preferred IP after an IP change | related only (the versions map) |

**Verdict:** no issue reports per-peer inbound handlers, their metrics/MBeans or the versions entry being kept for
addresses that never join gossip, from a forged peer or otherwise. Stage 1 finds **no exact or partial match** (`new` at this
level). Nothing is fixed in or after 5.0.9, so the case is not a positive control. The label is decided in stage 3-a.

## 2. Design solution (stage 1; frozen)

Technique notes: [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) and README
"Multiplicity" (vary the number of memory-holding owners; here owners are claimed peers), and
[`bypass-playbook.md`](../../../bypass-playbook.md) "Ownership/release defect" (residual live state per cycle; here one
connect/close cycle per new `from`). **Why U, not B or C:** no control claims to bound the number of inbound peers or their
per-peer state. The receive reserves charge message bytes (none are sent), the file-descriptor limit bounds open
connections (each is closed), and the handshake timeout bounds pending handshakes only (cancelled at `:470`). By the
protocol's table this is unprotected accumulation; the release defect (removal tied to gossip membership) is why it
accumulates. The **isolated variable is N, the number of distinct claimed `from` values** (one handshake each, connection
closed after the `Accept`); the per-peer footprint u is fixed by the code; the heap varies by arm. Interpretation: suspected
implementation defect (per-peer state keyed by an unauthenticated, attacker-chosen identity with no eviction) on an
interface that ships without authentication.

### 2.1 Mechanism (checked in `systems/cassandra/source`, 5.0.9; paths under `src/java/org/apache/cassandra/` unless `conf/`)

1. **Reach: as U18 §2.1 step 1.** `storage_port: 7000` (`conf/cassandra.yaml:960`); `listen_address` (`:981`) set to the
   node's LAN address as a bring-up setting; `ClientAuthenticationHandler` (`net/InboundConnectionInitiator.java:135`,
   `:220-269`) asks `AllowAllInternodeAuthenticator` (`config/DatabaseDescriptor.java:179`) with the socket address only;
   `internode_encryption: none` (`conf/cassandra.yaml:1648`) → `UNENCRYPTED` pipeline with `RejectSslHandler`
   (`InboundConnectionInitiator.java:119-123`).
2. **`Initiate` decode** (`net/HandshakeProtocol.java:141-188`, byte layout U18 §2.5 A): legacy version ≥ 12 (`:154`), max
   version ≥ 12 (`:161`), then **`from = inetAddressAndPortSerializer.deserialize(in, min)`** (`:173`;
   `locator/InetAddressAndPort.java:407-425`): a size byte (6 = IPv4 + port, 18 = IPv6 + port), the address bytes and a
   16-bit port (0–65535), turned into an address with `InetAddress.getByAddress(bytes)` (no DNS lookup). CRC32 computed by the
   sender (`:175-178`). The **map key is the whole `InetAddressAndPort`** (address × port), so `from` can vary by port alone.
3. **`initiate()`** (`InboundConnectionInitiator.java:312-363`): `isEncryptionRequired(from)` (`:320`, `:365-368`) is false
   (`optional` defaults to true; `shouldEncrypt` returns false for `none`, `config/EncryptionOptions.java:702-708`). The
   **`Accept(12, 12)` is written first** (`:338-344`), then, the version ranges overlapping, `setupMessagingPipeline(initiate.from,
   12, initiate.acceptVersions.max, …)` (`:361`) runs in the same event-loop task.
4. **`setupMessagingPipeline`** (`:468-526`): cancels the handshake timeout (`:470`); **`versions.set(from, max)`** (`:472`;
   `EndpointMessagingVersions.java:45-52`: `NonBlockingHashMap.put`, then `minClusterVersion = Collections.min(versions.values())`);
   builds the frame decoder (`:483-505`); **`settings.handlers.apply(from)`** (`:508`) = `MessagingService::getInbound`
   (`MessagingService.java:314`; `InboundConnectionSettings.java:195`) → **`messageHandlers.computeIfAbsent(from, …)`**
   (`MessagingService.java:670-681`; the map is `MessagingServiceMBeanImpl.java:39`, a `ConcurrentHashMap`) → new
   `InboundMessageHandlers`; `createHandler` adds this connection's `InboundMessageHandler` to it (`InboundMessageHandlers.java:135-157`);
   INFO `"{} messaging connection established, version = {}, framing = {}, encryption = {}"` (`:510-514`); the message handler
   joins the pipeline (`:516`). **No check** compares `from` with the socket's address, the node's own address, the seeds, gossip
   membership, the cluster or a count. **Handlers exist once the `Accept` has been written: no frame or message is needed.**
5. **Per-peer state built by the constructor** (`InboundMessageHandlers.java:106-133`): an endpoint reserve
   `ResourceLimits.Concurrent` (`:119`) and its `WaitQueue` (`:121`); four `InboundCounters` (`:55-58`); four callback objects
   (`:127-130`), each from `makeMessageCallbacks`, which asks `MessagingMetrics.internodeLatencyRecorder(peer)`
   (`metrics/MessagingMetrics.java:114-121`; keyed by **datacenter**: `SimpleSnitch` (`conf/cassandra.yaml:1556`) returns the
   same datacenter for every address, so this map does not grow); a `CopyOnWriteArrayList` of handlers (`:69`); and
   **`new InternodeInboundMetrics(peer, this)`** (`:132`).
6. **`InternodeInboundMetrics`** (`metrics/InternodeInboundMetrics.java:50-69`): a `DefaultNameFactory("InboundConnection",
   peer.getHostAddressAndPortForJMX())` (`:53`; scope e.g. `192.0.2.1_1024`), **14 `MetricName` fields** (`:30-43`) and **14
   gauges** (`:55-68`), each through `CassandraMetricsRegistry.register(MetricName, Metric)` (`metrics/CassandraMetricsRegistry.java:155-167`):
   a codahale `MetricRegistry` entry keyed by `getMetricName()` (`:871-874`, a new string) and `registerMBean` (`:234-263`), which
   wraps the gauge in a `JmxGauge` and registers it on the **platform MBean server** (`utils/MBeanWrapper.java:173-175`) under a
   new `ObjectName` (`getMBeanName()`, `:902-913`). **14 MBeans per peer.**
7. **Connection close** (FIN from the client): `AbstractMessageHandler.channelInactive` (`net/AbstractMessageHandler.java:490-501`)
   → `onHandlerClosed` (`InboundMessageHandlers.java:165-170`): removes this connection's handler and absorbs its counters.
   The `InboundMessageHandlers`, its 14 metrics/MBeans and the `versions` entry **stay**. The channel leaves the channel group on
   close (`InboundConnectionInitiator.java:106`, netty `DefaultChannelGroup`).
8. **The only release** is `MessagingService.removeInbound` (`:520-525`: `messageHandlers.remove` + `releaseMetrics` →
   `InternodeInboundMetrics.release`, `:71-87`) together with `versions.reset` (`EndpointMessagingVersions.java:54-60`). Both are
   called only from `Gossiper.removeEndpoint` (`gms/Gossiper.java:718-746`; `:740`, `:743`), which runs for endpoints gossip
   knows (the status check walks `endpointStateMap`, `:1148-1176`; `replacedEndpoint`, `:799-806`; `removeEndpoint` via
   `StorageService`, `service/StorageService.java:3546-3549`). A `from` that never gossips is never in `endpointStateMap`, so its
   state stays until the JVM exits. No other code removes `messageHandlers` entries (repository grep: `MessagingService.java:522`
   is the only `remove`).
9. **Does the node contact a forged `from`?** Not on this path (predicted 0 packets): (a) the `Accept` goes back on the accepted
   socket to its real source; (b) no message is processed, so no verb handler replies and no callback fires; outbound
   pools are made only when sending (`getOutbound`, `MessagingService.java:662-668`); (c) `FailureDetector.report` is called
   only by the Gossiper on gossip messages (`Gossiper.java:1418`, `:1430`, `:1782`); `endpointStateMap` is filled only by gossip;
   (d) no name lookups: `InetAddress.getByAddress`, `getHostAddress` and `SocketFactory.addressId` (`net/SocketFactory.java:319-325`)
   use literals; (e) the snitch is `SimpleSnitch`; the dynamic snitch scores only response latencies; (f) hints only for write
   targets. Containment does not rely on this prediction (§2.5 C): forged addresses are TEST-NET only, the node is a
   single-node cluster, and an iptables `REJECT` counts any packet to them.
10. **Every per-`from` structure on the path:**

    | Structure | Created at | Per `from`? | Released when |
    |---|---|---|---|
    | `messageHandlers` entry + `InboundMessageHandlers` (counters, callbacks, endpoint `Limit`, `WaitQueue`, handler list) | `MessagingService.java:676-681` | **yes** | `Gossiper.removeEndpoint` only |
    | 14 metrics: `MetricName`s, registry entries, `JmxGauge` MBeans, `ObjectName`s | `InternodeInboundMetrics.java:53-68` | **yes** | `removeInbound` only |
    | `versions` entry (`NonBlockingHashMap`), plus O(n) `Collections.min` per handshake | `InboundConnectionInitiator.java:472` | **yes** | `Gossiper.removeEndpoint` only |
    | `InboundMessageHandler`, channel, pipeline, frame decoder | per connection | no | at close (`InboundMessageHandlers.java:168`) |
    | DC latency recorder | `MessagingMetrics.java:116-119` | no (per datacenter) | — |
    | outbound `OutboundConnections` / `InternodeOutboundMetrics` (`type=Connection`) | only on send | not created | — |
    | `FailureDetector` arrival windows, `Gossiper.endpointStateMap`, snitch scores, hints | gossip / responses / writes only | not created | — |
    | one INFO log line per connection | `:510-514` | per connection | disk: `system.log`/`debug.log` roll at 50 MB, 5 GB cap (`conf/logback.xml:36-41`); async queue 1,024 events (`:67-69`) |

    Not tested (noted only): a forged `Initiate` may claim any max version, and `versions.set` stores it; on a node running
    messaging version 13 a forged 12 lowers `minClusterVersion`, which switches serialization paths (`db/rows/Cell.java:92-98`).
    At the shipped `storage_compatibility_mode: CASSANDRA_4` (`conf/cassandra.yaml:2320`) the node's own version is 12, so the
    driver's 12 changes nothing. A streaming-type `Initiate` (`:359`, `:431-466`) does not call `getInbound`; not used.
11. **Endpoint.** Live heap grows by u per new `from` until a full GC cannot place an allocation: `OutOfMemoryError: Java heap space`
    on whichever thread allocates; HotSpot writes the heap dump (`-XX:+HeapDumpOnOutOfMemoryError`, `conf/jvm-server.options:120`)
    and runs `-XX:OnOutOfMemoryError="kill -9 %p"` (`conf/cassandra-env.sh:209`, passed by `bin/cassandra`), as in U18/B30 (exit
    137). G1 (`conf/jvm11-server.options:63`, 16-MiB regions `:66`) has no GC-overhead limit, so a stretch of back-to-back full GCs
    may precede the OOM (U14 reached 98 % live heap at 2 GiB before its OOM).

### 2.2 Protection map (fixed before readings)

| Domain | Allocation and owner; release | Local contract (C) | Counter (K) | Scope and multiplicity | Lifetime | At the limit |
|---|---|---|---|---|---|---|
| **D1 per-peer handler set (claimed)** | `InboundMessageHandlers` + 14 metrics/MBeans + map entries (§2.1 steps 4–6), owned by `MessagingService.messageHandlers`, the codahale registry and the platform MBean server; released only by `Gossiper.removeEndpoint` | **none** (no cap on peers, MBeans or registry size) | none on the node; the attacker's count of distinct `from`; `getMBeanCount()` / 14 as an observable | one set per distinct claimed `from`; N unbounded (address × port keys) | standing until JVM exit | heap OOM → `kill -9` |
| D1' versions entry | `EndpointMessagingVersions.versions` | none | — | per `from` | as D1 | part of D1; O(n) CPU per handshake |
| D2 per-connection objects (not claimed) | handler, channel, pipeline, decoder | — | — | per open connection; the driver keeps ≤ 16 open | released at close | measured by C-fixed (same handshakes, one `from`) |
| D3 receive reserves | `acquireCapacity` | 4 MiB per connection, 128 MiB per endpoint, 512 MiB global (`config/Config.java:256-261`), on-wire message bytes | message bytes | per message | — | no message is sent: not involved. The per-endpoint `Limit` object is itself part of D1 |
| D4 file descriptors | open sockets | `ulimit -n` (harness: 100,000, as U18; hard 1,048,576 on `pc89`) | open fds | per open connection | until close | bounds open connections, not peers |
| D5 handshake timeout | `HandshakeProtocol.TIMEOUT_MILLIS` = 3 × rpc timeout (`net/HandshakeProtocol.java:53`) | per pending handshake | — | per connection | cancelled at `InboundConnectionInitiator.java:470` | not a bound on completed handshakes |
| D6 admission | handshake and authenticator | `AllowAllInternodeAuthenticator`, encryption none | — | any host reaching 7000 | — | admits the forged peer (U18 D6) |
| D7 logs | one INFO line per connection | rolling 50 MB files, 5 GB cap; async queue 1,024 events | — | per connection | disk | disk, not heap; bounded queue |
| D8 error handling | `OnOutOfMemoryError=kill -9 %p`; `JVMStabilityInspector` | not a control: the first OOM ends the node | — | per node | — | — |

Aliases: the 14 `ObjectName`s are referenced from both the `JmxGauge` and the MBean server's repository entry (one object each);
the `from` object is the key of `messageHandlers` and `versions` and the `peer` field (one object).

### 2.3 Configuration and budget audit (shipped defaults on `pc89`)

**As U18 §2.3**, every row (authenticator, encryption, `storage_compatibility_mode: CASSANDRA_4` → messaging 12, internode
limits, G1 with 16-MiB regions, `AlwaysPreTouch`, `-ea`, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError="kill -9 %p"`,
shipped GC log, `MAX_HEAP_SIZE` per arm with `-Xms = -Xmx`), with these node values and deltas:

| Setting | Class | Value (resolved) and source |
|---|---|---|
| `listen_address`, `seed_provider.seeds` | **bring-up** (environment) | `10.10.1.3`, `"10.10.1.3:7000"` (`pc89`'s LAN address, `enp4s0f0np0`); everything else in `conf/` shipped (`cluster_name: 'Test Cluster'`, `endpoint_snitch: SimpleSnitch` `:1556`, dynamic snitch on). `rpc_address` stays `localhost` (probe on 127.0.0.1:9042). Single-node cluster: the seed is the node itself |
| internode event loops | default | `-Dcassandra.internode-event-threads` unset → available processors = **32** (`net/SocketFactory.java:86`, `:192`) |
| **Shipped default heap on `pc89`** | budget | `free -m` total **128,850 MiB** (read 2026-12-07 22:58 MST) → ½ = 64,425 > `heap_limit` 31,744 (`UseConcMarkSweepGC` only commented, so `USING_CMS` ≠ 0, `conf/cassandra-env.sh:53-57`, `:99-100`) → **`-Xms31744M -Xmx31744M`**, **`-XX:MaxDirectMemorySize=15872M`** (`:58-62`, `:131-158`), as U18 on `pc82`. Stage 2 records `free -m` and `jcmd VM.flags` |
| GC threads | JVM default | `ParallelGCThreads` = 23, `ConcGCThreads` = 6 for 32 CPUs (record from `VM.flags`) |
| `UseCompressedOops` | JVM default | on at every heap used (≤ 31,744 MiB) |
| Attacker host sysctls (`pc89`, run-scoped, restored at cleanup) | **environment** (attacker side) | `net.ipv4.tcp_tw_reuse` 2 → **1** and `net.ipv4.ip_local_port_range` `32768 60999` → **`10240 65000`** (read 2026-12-07 22:58 MST): with the default 2, reuse applies only to 127/8 addresses, and the client closes first, so its TIME_WAIT would cap the rate at ≈ 28,000 / 60 s ≈ 470 handshakes/s. Affects only outgoing client sockets; record before/after |
| iptables `OUTPUT` (`pc89`, run-scoped, removed at cleanup) | environment (containment, instrument) | §2.5 C: `REJECT` for the three TEST-NET /24s; counting rules for DNS from the run user's uid. `pc89` had no rules (`-P OUTPUT ACCEPT`, 2026-12-07 22:58 MST) |
| Instrumentation | instrumentation | heap dumps on (shipped) at 2,048 MiB, `-XX:-HeapDumpOnOutOfMemoryError` (`JVM_EXTRA_OPTS`) above it; JMX poll every 2 s; `jcmd GC.class_histogram` (forces a full GC) only in R0 and at the end of surviving runs, after the readings |
| Intervention property | intervention arms only | `JVM_EXTRA_OPTS=-Dcassandra.u20.release_unknown_peer=true` on the separate patched build (§2.8) |

**V6.** No capacity constraint is changed in any test arm; the yaml changes are the two bring-up settings.
**V7 (written before readings).** As U18 §2.3: heaps ≥ 512 MiB need no review; **2,048 MiB** is the ideal budget (what
`cassandra-env.sh` resolves for a 4 GiB node) and carries every V arm; **8,192 MiB** is a common explicit `MAX_HEAP_SIZE` and
the upward search step; **31,744 MiB** is what `pc89` resolves (the shipped deployment), optional (§2.7 drop order). Direct
memory and containers are not budgets here. **Endpoint:** a plain heap OOM from accumulation (`Java heap space` after full GCs);
no special ruling is needed (unlike U18/B30's single refused allocation).

### 2.4 Ceiling arithmetic

**Per-peer footprint u (predicted, JDK 11, compressed oops, Latin-1 strings; R0 measures it).**

| Part | Objects | ≈ bytes |
|---|---|---|
| per gauge (× 14) | `MetricName` (32) + its MBean-name string (≈ 92 chars, 136); registry key string (≈ 75 chars, 120) + `ConcurrentHashMap$Node` (32); gauge lambda (16); `ObjectName` (≈ 850: canonical-name string, two `Property[3]` arrays and 3 `Property`, a 3-entry `HashMap` of key/value substrings); `JmxGauge` (24); MBean repository entry (key-list string ≈ 104, `HashMap$Node` 32, `NamedObject` 24, `StandardMBeanSupport` ≈ 32) | ≈ 1,440 → **≈ 20,100** |
| per peer, once | `InternodeInboundMetrics` (72), `InboundMessageHandlers` (≈ 120), 4 `InboundCounters` (320), 4 callbacks (128), `ResourceLimits.Concurrent` + `WaitQueue` (≈ 130), `CopyOnWriteArrayList` (56), `InetAddressAndPort` + holder + `Inet4Address` + bytes (≈ 120), scope string (≈ 48), map nodes in `messageHandlers` and `versions` (≈ 60) | **≈ 1,050** |
| **u** | | **≈ 21 KB (21,500 B); range 12–35 KB** (U14: ≈ 1.0–1.6 KB per MBean incl. strings; `MetricName`s retained here, unlike U14) |

- **C (contract) for D1:** none. **K:** 19 bytes sent and 12 received per handshake; 0 messages, 0 bytes in any node counter.
  U/K ≈ 21,500 / 31 ≈ 700 bytes retained per byte exchanged, for ever.
- **Baseline B:** live heap after a histogram-forced full GC, idle node, sentinel connection open (R0). U18 measured
  **87.2 MiB at 2,048 MiB** on the same build on `pc82`; expected ≈ 90 MiB here.
- **Predicted OOM point** N\*(H) = (H − B) / u, death expected in [0.85, 1.05] × N\* (U14: OOM at 98 % live):

  | Heap H (MiB) | N\* at u = 21.5 KB (B = 90 MiB) | range (u = 35 → 12 KB) | flood time at 2,000/s | role |
  |---|---|---|---|---|
  | 2,048 | **≈ 95,500** | 57,300 – 167,000 | ≈ 48 s (+ GC tail) | V arms |
  | 8,192 | ≈ 395,000 | 237,000 – 691,000 | ≈ 3.3 min | T-8G (upward search) |
  | 31,744 (shipped, `pc89`) | **≈ 1,543,000** | 926,000 – 2,700,000 | ≈ 13 min (more: §2.7) | T-def (optional) |

- **Key space:** `mixed` mode enumerates 762 TEST-NET hosts × ports 1024–65535 = 49,158,144 distinct `from` (§2.5 E), 18 × the
  largest N above. `port` mode (one address, ports only) gives 64,512 and is used in R0 step 1 to show that a port alone makes a
  new peer.
- **CPU side cost (not claimed):** `Collections.min` over n entries per handshake: ≈ 0.3 ms at n = 95,500, ≈ 5 ms at 1.5 M, on
  one of 32 event loops; ≈ N²/2 entry visits in all (≈ 4.6 × 10⁹ at 2,048 MiB, ≈ 1.2 × 10¹² at 31,744 MiB, ≈ 1 CPU-hour spread
  over 32 loops). It slows the T-def flood, not the 2,048-MiB arms.

### 2.5 Workload, environment and procedure

**A. Node, lock, layout.** Victim **`pc89` only** (`node2.jason92-330682`, x86_64, 32 cores, 125 GiB RAM (128,850 MiB), `/mydata`
753 GiB with 707 GiB free, LAN IP **10.10.1.3**, Ubuntu 22.04, OpenJDK 11.0.33.1, clock in MST; read 2026-12-07 22:58 MST).
Base build `/mydata/s4/cassandra-base` (copy-source.sh + `ant jar` by the coordinator; stock jar
`build/apache-cassandra-5.0.9-SNAPSHOT.jar`, md5 `8dd1e5c9fce8b29b933e721988c7abd8` read 2026-12-08 01:05 EST; never modified).
**Lock:** `/mydata/s4/NODE-LOCK` is held by the coordinator (owner file: "B31 (cassandra:OC-739) coordinator: node setup …, then
B31 stage 2") and handed to stage 2; stage 2 rewrites `owner` (`B31 stage 2, <session>, <start EST>`) and never runs without it.
Driver PID in `/mydata/s4/DRIVER-u20.pid`. **Run root `/mydata/s4/u20/`:** `cassandra/` (= `cp -a` of the base; in its
`conf/cassandra.yaml` only `listen_address: 10.10.1.3` and `seeds: "10.10.1.3:7000"`; `yaml.diff`; md5 of every `conf/` file),
`cassandra-iv/` (§2.8), `harness/`, `runs/<run-id>/`. Every run starts clean (`rm -rf <build>/data <build>/logs`, fresh run folder).
**Preflight before every run** as U18 (no `CassandraDaemon`; ports 7000/7199/9042 free; `/mydata` ≥ 60 GiB free; `MemAvailable` ≥
40 GiB; `uname -a`, `java -version`, `free -m`, `nproc`, `swapon --show`, jar md5s, `/mydata/s4/` listing), plus: the five
iptables rules present (§C), the two sysctls at their run values, no leftover `u20flood.py` process. Never touch other cases'
folders.

**B. Attacker placement: on `pc89` itself (chosen), pinned outside most of the victim's CPUs.** Reasons: (1) the code path does
not depend on where the TCP connection comes from (the authenticator accepts every socket address and `from` is never
compared with it, §2.1 steps 1, 4), so a remote host adds nothing to the mechanism; (2) the forged peer, probe and
instruments then share one clock and one lock, as in U18/B30; (3) the rate needs the run-scoped sysctls of §2.3, which
are acceptable on the locked victim node but not on `pc63`, which other live sessions share; (4) `pc63` → `pc89` over the
LAN works (both are in experiment `jason92-330682`, `10.10.1.1` → `10.10.1.3`) and is kept as the optional **X-LAN** arm
(§2.7) to show a separate host does the same. **Keeping the attacker outside the victim's budget:** the budget is the JVM heap
(V7), which the attacker cannot touch; its processes run under `taskset -c 28-31` (4 of 32 CPUs; the JVM is not pinned), and
the sampler records their CPU and RSS every 5 s (predicted ≤ 4 cores, ≤ 400 MB RSS for 16 workers). If `systemd-run --user
--scope -p CPUQuota=400% -p MemoryMax=2G` works on `pc89`, stage 2 may wrap the driver in it as well (record which).

**C. Containment of the forged addresses (every run).** Phase A adds, and cleanup removes (`-D` with the same arguments until
`sudo iptables -S OUTPUT | grep -c u20` is 0):

```
sudo iptables -I OUTPUT 1 -d 192.0.2.0/24    -m comment --comment u20-testnet -j REJECT
sudo iptables -I OUTPUT 1 -d 198.51.100.0/24 -m comment --comment u20-testnet -j REJECT
sudo iptables -I OUTPUT 1 -d 203.0.113.0/24  -m comment --comment u20-testnet -j REJECT
sudo iptables -I OUTPUT 1 -p udp --dport 53 -m owner --uid-owner $(id -u) -m comment --comment u20-dns
sudo iptables -I OUTPUT 1 -p tcp --dport 53 -m owner --uid-owner $(id -u) -m comment --comment u20-dns
```

Every forged `from` is in the RFC 5737 TEST-NET ranges (never real hosts; `pc89`'s default route is public, so without the
rule a packet would leave the node). `REJECT` fails any connect at once instead of leaving retries in flight. The packet
counters (`sudo iptables -L OUTPUT -v -x -n`, before and after each run) are the **outbound-to-forged-address instrument**
(predicted Δ = 0), backed by `ss -tan state syn-sent` sampled every 5 s (filtered to the three ranges) and by the count of
outbound `type=Connection` MBeans (`InternodeOutboundMetrics`, `metrics/InternodeOutboundMetrics.java:122`) before and after.
The DNS rules only count (no target): queries by the run user's processes, JVM included (predicted Δ ≈ 0). The cluster is the
node alone (seed = itself), so there is no real peer to gossip anything to. `sudo -n` works on `pc89` (checked 2026-12-07
22:58 MST).

**D. Start (per run)** as U18 §2.5 "Start" with `W=/mydata/s4/u20`: `env MAX_HEAP_SIZE=<H>M CASSANDRA_LOG_DIR=$R/logs
CASSANDRA_HEAPDUMP_DIR=$R JVM_EXTRA_OPTS="<extra>" setsid nohup systemd-run --user --scope -p MemorySwapMax=0 --unit=u20-<id> --
bash -c 'bin/cassandra -f > $R/stdout.log 2>&1; echo "exit=$? $(date +%s%3N)" > $R/exit.txt'` with `ulimit -n 100000`; wait ≤ 300 s
(≤ 600 s at 31,744 MiB, `AlwaysPreTouch`) for `Starting listening for CQL clients`; record `jcmd VM.flags`, `VM.command_line`.
If the `systemd-run` guard fails on `pc89`, start without it and record that (it is a guard, not a budget).

**E. Clients (Python 3 stdlib, `python3 -I`).**
- **`harness/u18peer.py`** = U18's file **copied unchanged** (sha256 `350c1a98515ad47b2ccc268b56aea1cd229d7fb1f987a2fbd250b9f5b98aeec6`,
  from `../ByteBufferUtil.read--forged-peer-declared-length-internode/harness/u18peer.py` as of 2026-12-08 01:00 EST). Used two
  ways: (1) as the **sentinel** well-formed peer, through its own CLI: `--host 10.10.1.3 --from 192.0.2.20:7000 --pre-w 3 --kind W
  --post-w 0 --hold-s 7200 --go-file $R/go --go-timeout-s 7200` (3 W frames, waits; on `go` 3 more W frames; stays connected);
  (2) as a library for the driver (`initiate`, `crc32s`, `recv_exact`).
- **`harness/u20flood.py`**, the only new protocol-side code: a thin multi-handshake driver around `u18peer.py`, listed below
  verbatim (sha256 `2176f5e0bf4ddb60bd48b5ff472b23cc07c64fe8da6be019488430b2cde2b61a`). Handshake i of `[start, start + count)` claims `from_of(mode, i)`: `mixed` = TEST-NET host
  `i mod 762` and port `1024 + i div 762`; `port` = `198.51.100.20:(1024 + i)`; `fixed` = `192.0.2.21:7000`. Worker w of W
  takes `i = start + w, start + w + W, …`, paced at rate/W per second (rate 0 = unpaced). Per handshake: connect, `Initiate`,
  read the 12-byte `Accept`, require `Accept(12, 12)` with a valid CRC, then close (`fin`, the default: an ordinary close;
  `rst`: `SO_LINGER` 0, which makes the node log an ERROR per connection, so not used in any arm; `keep`: leave open,
  exploratory only, not used). **No message frame is ever sent.** Output: `START`, per worker `PROG w= done= last=<from>
  ok= refused= timeout= error= badaccept= t=` every `--log-every` handshakes, `WSTOP` (stop file, or 50 refused in a row =
  the node is gone), `FINAL`. Its `import` needs the explicit `sys.path` line because `-I` leaves the script's directory out.
  **Self-test S0** (offline): `u20flood.py --selftest` prints `S0 … PASS` (U18's `Initiate` vector for 192.0.2.86:7000 is
  reproduced; 200,000 `mixed` indices give 200,000 distinct `from`), and `u18peer.py --selftest` prints `S0 PASS`. Expected
  `Initiate` vectors: `mixed` 0 → 192.0.2.1:1024 `ca552dfa0c0c0c1206c00002010400bc86e862`; `mixed` 762 → 192.0.2.1:1025
  `ca552dfa0c0c0c1206c00002010401cb81d8f4`; `port` 0 → 198.51.100.20:1024 `ca552dfa0c0c0c1206c6336414040088fe006d`; `fixed` →
  192.0.2.21:7000 `ca552dfa0c0c0c1206c00002151b580f433496`. Stage 1 ran the self-test and a mechanics check against a local
  fake acceptor on `pc63` loopback (5,000 handshakes, 8 workers, unpaced: 0.9 s, all `ok`; 2,000 at `--rate 1000`: 2.07 s;
  no listener: `WSTOP … reason=refused` after 50).

```python
#!/usr/bin/env python3
"""B31 multi-handshake driver (design §2.5 E). A thin wrapper around U18's u18peer.py, copied unchanged next to this file;
only its initiate(), crc32s() and recv_exact() are used. Python 3 stdlib; run with python3 -I (the script's directory is
put on sys.path explicitly because -I leaves it out).

  u20flood.py --selftest
  u20flood.py --host 10.10.1.3 --port 7000 --mode {mixed,port,fixed} --start 0 --count N --workers 8 --rate R
              [--close {fin,rst,keep}] [--timeout-s 10] [--stop-file F] [--max-refused 50]

Handshake i (start <= i < start+count) claims from_of(mode, i); worker w takes i = start+w, start+w+W, ... at rate R/W per
second (R = 0: unpaced). Per handshake: connect, Initiate (19 B), read the 12-B Accept, check it is Accept(12, 12) with a
valid CRC, close (fin: normal close; rst: SO_LINGER 0; keep: leave open). No message frame is ever sent.
"""
import argparse, multiprocessing as mp, os, socket, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from u18peer import initiate, crc32s, recv_exact

HOSTS = (['192.0.2.%d' % h for h in range(1, 255)] + ['198.51.100.%d' % h for h in range(1, 255)]
         + ['203.0.113.%d' % h for h in range(1, 255)])                 # 762 TEST-NET hosts (RFC 5737)
def from_of(mode, i):
    if mode == 'mixed': return HOSTS[i % 762], 1024 + i // 762          # address x port, 49,158,144 keys
    if mode == 'port':  return '198.51.100.20', 1024 + i                # port only, i < 64,512
    return '192.0.2.21', 7000                                           # fixed: one claimed peer
ACC = struct.pack('>II', 12, 12)
KEPT = []

def now(): return int(time.time() * 1000)
def one(a, ip, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.settimeout(a.timeout_s)
        if a.close == 'rst': s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.connect((a.host, a.port))
        s.sendall(initiate(ip, port))
        acc = recv_exact(s, 12, a.timeout_s)
        if acc[:8] != ACC or struct.unpack('>I', acc[8:])[0] != crc32s(acc[:8]): return 'badaccept'
        if a.close == 'keep': KEPT.append(s); s = None
        return 'ok'
    except ConnectionRefusedError: return 'refused'
    except socket.timeout: return 'timeout'
    except (EOFError, OSError): return 'error'
    finally:
        if s is not None: s.close()

def worker(a, w):
    c = dict(ok=0, refused=0, timeout=0, error=0, badaccept=0); n = 0; run_refused = 0
    idx = range(a.start + w, a.start + a.count, a.workers)
    gap = a.workers / a.rate if a.rate > 0 else 0.0; t0 = time.time()
    for k, i in enumerate(idx):
        if gap: 
            d = t0 + k * gap - time.time()
            if d > 0: time.sleep(d)
        ip, port = from_of(a.mode, i)
        r = one(a, ip, port); c[r] += 1; n += 1
        run_refused = run_refused + 1 if r == 'refused' else 0
        if n % a.log_every == 0 or n == len(idx) or run_refused >= a.max_refused:
            print('PROG w=%d done=%d last=%s:%d %s t=%d' % (w, n, ip, port, ' '.join('%s=%d' % kv for kv in c.items()), now()), flush=True)
        if run_refused >= a.max_refused:
            print('WSTOP w=%d reason=refused t=%d' % (w, now()), flush=True); break
        if a.stop_file and k % 100 == 0 and os.path.exists(a.stop_file):
            print('WSTOP w=%d reason=stopfile t=%d' % (w, now()), flush=True); break
    if a.close == 'keep' and KEPT:
        print('KEEP w=%d open=%d t=%d' % (w, len(KEPT), now()), flush=True); time.sleep(a.keep_s)

def selftest():
    ok = initiate('192.0.2.86', 7000).hex() == 'ca552dfa0c0c0c1206c00002561b587d9f070f'
    print('S0 u18 initiate vector %s' % ('OK' if ok else 'FAIL'))
    for mode, i in (('mixed', 0), ('mixed', 761), ('mixed', 762), ('mixed', 99999), ('port', 0), ('port', 999), ('fixed', 5)):
        ip, port = from_of(mode, i); print('S0 %s %d -> %s:%d %s' % (mode, i, ip, port, initiate(ip, port).hex()))
    keys = {from_of('mixed', i) for i in range(200000)}; ok &= len(keys) == 200000
    print('S0 mixed 0..199999 distinct=%d' % len(keys)); print('S0 %s' % ('PASS' if ok else 'FAIL')); return 0 if ok else 1

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--selftest', action='store_true')
    p.add_argument('--host', default='10.10.1.3'); p.add_argument('--port', type=int, default=7000)
    p.add_argument('--mode', choices=['mixed', 'port', 'fixed'], default='mixed')
    p.add_argument('--start', type=int, default=0); p.add_argument('--count', type=int, default=1000)
    p.add_argument('--workers', type=int, default=8); p.add_argument('--rate', type=float, default=0)
    p.add_argument('--close', choices=['fin', 'rst', 'keep'], default='fin'); p.add_argument('--keep-s', type=float, default=60)
    p.add_argument('--timeout-s', type=float, default=10); p.add_argument('--stop-file')
    p.add_argument('--max-refused', type=int, default=50); p.add_argument('--log-every', type=int, default=1000)
    a = p.parse_args()
    if a.selftest: return selftest()
    if a.mode == 'port' and a.start + a.count > 64512: p.error('port mode: start+count <= 64512')
    print('START mode=%s start=%d count=%d workers=%d rate=%g close=%s first=%s:%d t=%d' % ((a.mode, a.start, a.count, a.workers, a.rate, a.close) + from_of(a.mode, a.start) + (now(),)), flush=True)
    ps = [mp.Process(target=worker, args=(a, w)) for w in range(a.workers)]
    for x in ps: x.start()
    for x in ps: x.join()
    print('FINAL t=%d' % now(), flush=True); return 0

if __name__ == '__main__':
    sys.exit(main())
```

- **`harness/u18probe.py`** (victim probe, "other users"), U18's, unchanged: native protocol v4 to 127.0.0.1:9042, `SELECT
  release_version FROM system.local` every 500 ms.
- **Instrument code reused unchanged:** U14's
  [`Jmx.java`](../per-table-metrics-heap--empty-long-named-table-ddl/harness/Jmx.java) (U18's `get`/`query`/`poll` plus the
  `MBEANCOUNT` pseudo-bean = `getMBeanCount()`), U14's [`HprofScan.java`](../per-table-metrics-heap--empty-long-named-table-ddl/harness/HprofScan.java)
  (one-pass Java HPROF class histogram; its U14-specific markers are ignored), U14's `gcshare.py` (service-loss criterion from
  `gc.log`), U18's `hprof_oome_thread.py` (OOM thread stack).

**F. Self-tests.** **S0** offline (E). **S1** (every run): sentinel `HANDSHAKE_OK conn=0 use=12` and the `system.log` INFO line
`192.0.2.20:7000… messaging connection established, version = 12, framing = CRC`. **S2** (every run): after the 3 pre-W frames,
JMX `org.apache.cassandra.metrics:type=InboundConnection,scope=192.0.2.20_7000,name=` `ReceivedCount` = `ProcessedCount` = 3,
`ErrorCount` = 0, `CorruptFrames*` = 0. **S3** (R0 only, path): after R0 step 1, `MBEANCOUNT` rose by 14 × 1,000 = 14,000
(± 5), `jcmd GC.class_histogram` shows `org.apache.cassandra.net.InboundMessageHandlers` = 1,001 instances (1,000 forged +
sentinel), `ss -tn state established '( sport = :7000 )'` shows only the sentinel's connection (record the count), the bean
`…scope=198.51.100.20_1024,name=ReceivedCount` exists with value 0 (made by a handshake that carried no message), and
`system.log` has 1,001 `messaging connection established` lines. If S1/S2 fail, nothing is flooded and the run is `invalid`.
If S3 fails because the MBean count does not move, R0 repeats step 1 with one W frame per connection before the close
(fallback **F1**, a dated amendment: §2.1 step 4 would then be wrong); if it still does not move, the case stops as
`blocked (path)`.

**G. Per-run sequence (driver `harness/run.sh`** = U18's [`run.sh`](../ByteBufferUtil.read--forged-peer-declared-length-internode/harness/run.sh)
**with these changes):** usage `run.sh <run-id> <base|iv|ivp0> <heap MiB> <mode mixed|fixed> <count> <hold-s> <cap-s> [r0]`;
`W=/mydata/s4/u20`; host `10.10.1.3`; sentinel scope `192.0.2.20_7000`; property `-Dcassandra.u20.release_unknown_peer=true` for
`iv`; `-XX:-HeapDumpOnOutOfMemoryError` above 2,048 MiB.
1. lock held → preflight → iptables counters and sysctls recorded (`pre`) → clean start → `VM.flags`;
2. probe on; **JMX poll** `java -cp $H Jmx 7199 poll 2000 1000000 $R/jmx.stop MBEANCOUNT x java.lang:type=Memory HeapMemoryUsage
   "java.lang:type=GarbageCollector,name=G1 Old Generation" CollectionCount "java.lang:type=GarbageCollector,name=G1 Old
   Generation" CollectionTime "java.lang:type=GarbageCollector,name=G1 Young Generation" CollectionTime > $R/jmx-poll.csv`;
   **sampler** every 5 s → `$R/sampler.csv`: daemon `ps -o rss=,stat=,%cpu=`, attacker `ps` (sum over `u20flood.py` PIDs: %CPU,
   RSS), `ss -s` totals, `ss -tan state syn-sent` lines to the TEST-NET ranges, `ss -tn state established '( sport = :7000 )'`
   count; 20 s idle;
3. sentinel on (`u18peer.py`, E); S1/S2 as U18 (`jmx-pre.txt`); count `type=Connection` beans (`Jmx query
   "org.apache.cassandra.metrics:type=Connection,*" Value`, few names) → `conn-pre.txt`;
4. **flood**: `taskset -c 28-31 python3 -I $H/u20flood.py --host 10.10.1.3 --port 7000 --mode <mode> --start 0 --count <count>
   --workers 16 --rate 2000 --close fin --log-every 250 --stop-file $R/flood.stop > $R/flood.log`; `t_flood` = its `START`;
5. **death watch** every 50 ms (`kill -0`) from `t_flood` until death, or until the flood's `FINAL` + `<hold-s>`, or `<cap-s>`
   after `t_flood` (then `touch flood.stop`);
6. survivors: `echo go > $R/go` (sentinel sends 3 W) → after 5 s JMX `jmx-post.txt` (sentinel `ProcessedCount` must be 6),
   `MBEANCOUNT`, `conn-post.txt`; then, **after the readings**, `jcmd GC.class_histogram` (top 80 → `histo-end.txt`) and
   `GC.heap_info`;
7. probe off 30 s after the endpoint or the hold; stop the poll and sampler; stop the daemon by PID (SIGTERM, SIGKILL after
   30 s); iptables counters and sysctls (`post`); classify. Classes: **`OOM-heap`** (`stdout.log` matches
   `java.lang.OutOfMemoryError: Java heap space` in either the `java.lang…` or the `# java.lang…` form, never the option echo;
   JVM gone; `exit.txt` = 137); **`OOM-other`** (another `OutOfMemoryError` text, recorded verbatim); **`alive`**; **`invalid`**
   (S1/S2 failed, corrupt frames > 0, daemon did not start, port busy, flood never started); **`other`** (describe). Also
   record the service-loss criterion (≥ 90 % of wall time in STW pauses over ≥ 60 s, `gcshare.py`) as a secondary reading.

**H. R0 (calibration, 2,048 MiB, stock, not a reading; also the gate).** `run.sh … r0`, sequence G steps 1–3, then instead of
one flood, steps at **N = 0, 1,000, 5,000, 20,000** distinct `from` and one fixed-`from` step; at each step, 15 s after the
flood's `FINAL`: `MBEANCOUNT`, `jcmd GC.class_histogram` (forces a full GC; whole output kept), `jcmd GC.heap_info`, the `ss`
counts, the iptables counters.

| Step | Flood | N after | Check |
|---|---|---|---|
| 0 | none | 0 | B = histogram total (and `GC.heap_info` used); MBean count M0 |
| 1 | `--mode port --start 0 --count 1000 --rate 1000` | 1,000 | **S3**; port alone makes a new peer |
| 2 | `--mode mixed --start 0 --count 4000` | 5,000 | |
| 3 | `--mode mixed --start 4000 --count 15000` | 20,000 | |
| 4 | `--mode fixed --count 5000` | 20,000 (+1 fixed) | MBeans + 14 only; histogram Δ ≤ 2 MiB (per-connection objects are released) |
| 5 | 60 s idle, then histogram | 20,000 | nothing released with time |

Outputs: **u** = least-squares slope of histogram total bytes on N over steps 0–3 (bytes per forged peer); per-class slopes
(top 15; predicted `byte[]`, `String`, `javax.management.ObjectName`, `HashMap$Node`, `ObjectName$Property`/`Property[]`,
`CassandraMetricsRegistry$MetricName`, `CassandraMetricsRegistry$JmxGauge`, `com.sun.jmx.mbeanserver.NamedObject`,
`StandardMBeanSupport`, `ConcurrentHashMap$Node`, `InboundCounters`, `InboundMessageHandlers`, lambda classes); MBeans per peer
(predicted 14.0); `InboundMessageHandlers` instances = N + 1 (+ 1 after step 4); probe success through all steps; iptables Δ.
**Gate:** S1–S3 pass, MBeans per peer in 14 ± 0.2, u ≥ 2 KB. If u < 2 KB (MBean slope 14 notwithstanding), stop and report:
the retention is too small for the design's N (owner call). **Amendment A1 (recorded in this file before any phase-C
reading, with time):** B, u, and the frozen counts N\*(H) = (H − B) / u, **N_T = ⌈2.5 × N\*(2,048)⌉** and **N_half = ⌊0.5 ×
N\*(2,048)⌋** (rounded to 1,000), **N_8G = ⌈2.5 × N\*(8,192)⌉**, **N_def = ⌈1.5 × N\*(31,744)⌉**, and the predicted death window
[0.85, 1.05] × N\*(H). No reading of phases C–E may change them.

**I. Order of runs** (stock build unless I; heap in MiB; dumps on only at 2,048):

| Phase | Runs | Arms |
|---|---|---|
| A | — | lock hand-over, preflight, layout, yaml edit, iptables rules, sysctls, patched build in the background (§2.8), harness copy, S0 |
| B | 1 | **R0** (§H; ≈ 12 min). Gate; then **A1** |
| C | 12 | at 2,048, round-robin × 3: **T** (`mixed`, N_T, hold 300 s, cap 1,800 s), **C-fixed** (`fixed`, N_T, hold 300, cap 1,800), **C-half** (`mixed`, N_half, hold 300, cap 1,800), **I** (patched, property on, `mixed`, N_T, hold 300, cap 1,800) |
| D | 1 | **T-8G** at 8,192 (`mixed`, N_8G, hold 900, cap 3,600; dumps off) |
| E (optional, drop first) | ≤ 3 | **I-P0** × 1 (patched build **without** the property, 2,048, T workload, dumps off: must reproduce `OOM-heap`); **X-LAN** × 1 (2,048, T workload sent from `pc63`, §2.7); **T-def** × 1 at 31,744 (`mixed`, N_def, hold 1,800, cap 9,000; dumps off) |

Disk: three 2-GB dumps at most (T arms), at most two on disk at a time (analysed, then deleted; keep size, sha256 prefix and
findings); `system.log` + `debug.log` grow ≈ 0.5 KB per handshake (≈ 120 MB per T run, rolled by logback); run logs trimmed at
cleanup. Stop the queue if `/mydata` free < 60 GiB.

### 2.6 Instruments (U independent of K)

| What | How | When | Independent of K? |
|---|---|---|---|
| **Endpoint** | `stdout.log` OOM banner and HotSpot's `Executing /bin/sh -c "kill -9 <pid>"`, `exit.txt` = 137, PID gone (50-ms poll), no shutdown sequence in `system.log`; t_death − t_flood | every run | — |
| **U, growth** | `gc.log` heap after each GC (Young/Mixed/Full `->XM(HM)`), JMX `HeapMemoryUsage` every 2 s, G1 Old/Young `CollectionCount`/`CollectionTime` | every run | yes |
| **U, composition** | R0 histograms (slope per class); `histo-end.txt` in survivors (C-fixed, C-half, I); in the T arms at 2,048 the OOM **heap dump** → `HprofScan.java` (bytes per class; `InboundMessageHandlers` instance count = N at death; predicted ≥ 70 % of live bytes in the per-peer classes listed in §2.5 H) and `hprof_oome_thread.py` (the OOM thread and its stack: any thread; recorded, not predicted) | R0, survivors, T | yes |
| **Owner count** | `MBEANCOUNT` every 2 s: (M − M0) / 14 = peers held; histogram `InboundMessageHandlers` count | every run | count side |
| **K, attacker side** | `flood.log`: handshakes attempted, `ok` (valid `Accept`), `refused`, `timeout`, `error`, `badaccept` per worker; achieved rate | every run | the driver's side |
| **Connections are closed** | `ss` established count on `:7000` (sentinel only), `ss -s` TIME_WAIT on the client side | every run | — |
| **Outbound to forged addresses** | iptables `u20-testnet` packet counters Δ; `ss` SYN-SENT to TEST-NET; `type=Connection` MBean count Δ; `u20-dns` counters Δ | every run | — |
| **Attacker resources** | sampler: `u20flood.py` %CPU and RSS (sum), pinned CPUs 28–31 | every run | — |
| **Victim process** | sampler: daemon RSS and state | every run | — |
| **Service ("other users")** | `u18probe.py`: success rate, p50/p99, first failure after t_flood; sentinel `ProcessedCount` 3 → 6 after the flood | every run | — |
| **Path (I arms)** | `debug.log` count of `B31 diagnostic: released inbound handlers of` (predicted ≈ count) | I, I-P0 (0) | — |

Sampling: growth is ≈ 1 MiB per 50 peers; at 2,000 handshakes/s ≈ 40 MiB/s, so a 2-s JMX sample and per-GC `gc.log` lines resolve
it. The only forced GCs are R0's histograms and the end-of-run histogram of survivors, after their readings.

### 2.7 Predicted response, outcome rows and stopping budget

| Arm (heap MiB) | Runs | Predicted endpoint | Predicted readings |
|---|---|---|---|
| **T** (2,048) | 3 | **OOM-heap 3/3** at N_death ∈ [0.85, 1.05] × N\*(2,048) (≈ 81,000–100,000 at u = 21.5 KB), ≤ 10 min after t_flood | heap after GC rises ≈ u per peer to ≥ 95 % of H; MBean count − M0 ≈ 14 N; back-to-back `Pause Full (G1 …)` before the banner; dump: `InboundMessageHandlers` ≈ N_death, per-peer classes ≥ 70 % of live bytes; iptables Δ 0; probe fails from death on |
| **C-fixed** (2,048) | 3 | **alive 3/3** | the same N_T handshakes accepted, one `from`: MBeans + 14 once; heap after GC ≈ B (≤ B + 32 MiB) all run; `histo-end` `InboundMessageHandlers` = 2; probe ≥ 99 %; sentinel 6 |
| **C-half** (2,048) | 3 | **alive 3/3** | N_half peers held: MBeans + 14 N_half; heap after GC plateaus at ≈ B + u N_half (≈ 0.5 H) after the flood and stays there through the 300-s hold (no release); probe ≥ 99 %; sentinel 6 |
| **I** (2,048, patched, property on) | 3 | **alive 3/3** | every handshake gets its `Accept` (`ok` = N_T: no refusal); MBean count back to M0 + 14 (sentinel) within seconds of the flood's end; heap after GC ≈ B; `B31 diagnostic: released …` ≈ N_T lines; sentinel 6 (its set is kept while it is connected); probe ≥ 99 % |
| **T-8G** (8,192) | 1 | OOM-heap at ≈ N\*(8,192) | as T, no dump |
| I-P0 (optional) | 1 | OOM-heap | the patched build is stock without the property |
| X-LAN (optional) | 1 | OOM-heap | as T, attacker on `pc63` |
| T-def (optional) | 1 | OOM-heap at ≈ N\*(31,744), or GC service loss first | full GCs of a 31-GiB live set take tens of seconds; flood slower (§2.4 CPU note) |

**X-LAN (optional).** The pc89 driver runs G steps 1–3, writes `$R/READY`, and waits for `$R/flood.done`; the stage-2 session
starts `python3 -I u20flood.py --host 10.10.1.3 …` (T arguments, no `taskset`) on `pc63` from a scratch copy (not the repo),
without changing any `pc63` sysctl, so after the first ≈ 28,000 handshakes TIME_WAIT at `pc63`'s default port range and `tcp_tw_reuse` limits it to ≈ 470/s (≈ 5–8 min for
N_T); it copies `flood.log` back and touches `flood.done`. Death watch as G step 5.

**Outcome rows.**

| # | Observation | Reading |
|---|---|---|
| O1 | T: `OOM-heap`, exit 137, N_death in the A1 window, dump dominated by the per-peer classes | mechanism confirmed; OOM endpoint + node loss |
| O2 | T alive at N_T, MBean count = 14 N_T, heap after GC < 90 % of H | u smaller than R0's slope; recheck, then retry with a larger N (amendment) |
| O3 | the MBean count stops growing below N_T while handshakes are `ok` | some removal or cap exists: refuted; find and cite it |
| O4 | the node stops answering handshakes (`timeout`) and the probe fails, no OOM by the cap | GC service loss: record the criterion; `verified-gap · service-loss` at best → retry |
| O5 | an OOM other than `Java heap space`, or before N reaches 0.5 N\* | record it; attribution check against the dump |
| O6 | iptables `u20-testnet` or SYN-SENT > 0, or `type=Connection` beans grow | the node contacts forged peers: a finding; containment held (REJECT); record which path; the run stays valid unless its memory is dominated by outbound state |
| O7 | a control or I arm reaches OOM | attribution fails → retry unless a recorded harness error explains it |
| O8 | I arm: `ok` < N_T or sentinel < 6 | the intervention stops useful work: V4 not met |
| O9 | S1/S2 fail, `badaccept` > 0, corrupt frames | `invalid`: fix the harness, rerun |

**Stopping budget.** Per run: death, or the flood's `FINAL` + hold, or the cap after t_flood (2,048: hold 300 s, cap 1,800 s;
8,192: 900 / 3,600; 31,744: 1,800 / 9,000); start ≤ 300 s (≤ 600 s at 31,744). A run classed `invalid` or `other` is rerun once;
a second failure of the same slot is reported, not retried. Whole stage 2: ≤ 25 runs, **≤ 5 h of node time after the lock is
acquired** (estimate: A ≈ 25 min with the patched build overlapping; B ≈ 12 min; C: 3 T runs × ≈ 5 min + 9 surviving runs × ≈ 9.5 min
≈ 1.7 h; D ≈ 20 min; core ≈ 2.6 h; E: I-P0 ≈ 6 min, X-LAN ≈ 15 min, T-def ≈ 1–2.5 h). No escalation after an OOM beyond the listed arms. **Drop order if short of time:** (1) T-def; (2) X-LAN;
(3) I-P0; (4) T-8G. Phases B and C are never dropped; if they cannot all run, the verdict is `retry`.

**False positive or retry (playbook).**
- **True positive:** T reaches `OOM-heap` 3/3 at 2,048 (O1); C-fixed and C-half alive 3/3; I alive 3/3 with full throughput;
  S0–S3 passed; V1–V7 hold.
- **False positive:** with S1–S3 passed, the per-peer retention is real but bounded: the MBean count or heap after GC plateaus
  below 70 % of H while handshakes keep succeeding (O3), or R0 measures u < 2 KB with F1 tried.
- **Retry:** anything else: O2 after a recheck, O4, O5 without attribution, O7, persistent `invalid`.

**Deviations policy.** Any change to N, rates, holds, arms or code after the freeze is a dated amendment in this section with its
reason, written before the readings it affects (A1 is planned). Harness bugs found in R0 may be fixed before phase C (record
the diff). If the sysctls cannot be set, run without them (≈ 470 handshakes/s after the first ≈ 28,000) and extend the caps
in proportion (amendment).

**Cleanup (end of stage 2).** Stop every process the runs started (daemon, flood, sentinel, probe, JMX poll, sampler,
background build), checked with `ps -u $(id -un) -o pid=,args=` filtered with `awk`; delete the five iptables rules (`-D` with
the same arguments until `iptables -S OUTPUT | grep -c u20` is 0); restore `net.ipv4.tcp_tw_reuse` and
`net.ipv4.ip_local_port_range` to the values recorded in phase A; remove `/mydata/s4/DRIVER-u20.pid`; release
`/mydata/s4/NODE-LOCK` (only if this session holds it, or hand it back as the coordinator says). Trim `/mydata/s4/u20/` to
`runs/*/` small logs (≤ 200 MB in all: `flood.log`, `jmx-poll.csv`, `sampler.csv`, `result.txt`, `driver.txt`, histograms, `gc.log`
tails, `system.log` excerpts with the counts of connection lines) and `harness/`; delete `cassandra/`, `cassandra-iv/`, every
`data/`, dump and full log. Copy excerpts to this folder's `logs/` and the harness to `harness/`. Nothing is left running; on
X-LAN also no process on `pc63`.

### 2.8 Controls and intervention

- **C-fixed (same handshakes, one peer; V2):** the same driver, rate, workers, close mode, heap, build and number of handshakes
  (N_T) as T, but every handshake claims `192.0.2.21:7000`. It keeps everything per connection (TCP, `Initiate`, `Accept`,
  pipeline, handler, INFO line, `versions.set`) and removes only the distinctness of `from`. Predicted flat heap.
- **C-half (distinct peers below the OOM point; V2):** T's workload stopped at N_half = 0.5 × N\*(2,048): shows the state is
  retained (plateau, no release over 300 s) and the node still serves (probe, sentinel), i.e. the endpoint is reached by the
  count, not by any single handshake.
- **Intervention I (release the per-peer set of an address gossip does not know once its last connection closes; V4).**
  Smallest correct change: the release `Gossiper.removeEndpoint` already performs (`removeInbound` + `versions.reset`), applied
  when the last inbound connection of a non-member peer closes. It removes only the exact handlers object (`remove(key, value)`),
  so a newer set for the same address stays; a gossip member keeps its set (the stock behaviour); an open connection keeps its
  set (the sentinel). A real fix might instead authenticate peers (CASSANDRA-17661, opt-in) or cap unknown peers; this patch is
  diagnostic. Gated by `-Dcassandra.u20.release_unknown_peer` (default false: the patched build without it is stock, I-P0).
  Exact diff (save as `harness/u20-iv.diff`; sha256 `7d1ac470f6fd63d10f40a8da64bf4b4b33dfeeb20de06b117486994064192089`); stage 1 checked it with `git apply --check` and applied it to
  copies of the two pinned files (scratch git repo on `pc63`, not the repo source); the result matched the intended edit. It was
  **not compiled** (no JDK 11 `javac` on `pc63`); stage 2 builds it.

```diff
diff --git a/src/java/org/apache/cassandra/net/InboundMessageHandlers.java b/src/java/org/apache/cassandra/net/InboundMessageHandlers.java
index c7b9463..e348fde 100644
--- a/src/java/org/apache/cassandra/net/InboundMessageHandlers.java
+++ b/src/java/org/apache/cassandra/net/InboundMessageHandlers.java
@@ -162,11 +162,17 @@ public final class InboundMessageHandlers
         metrics.release();
     }
 
+    // B31 diagnostic (intervention I, OC-739): once the last inbound connection of a peer that gossip does not know closes,
+    // drop its handlers, its 14 metrics and its messaging version, as Gossiper.removeEndpoint does for a removed member
+    static final boolean U20_RELEASE = Boolean.getBoolean("cassandra.u20.release_unknown_peer");
+
     private void onHandlerClosed(AbstractMessageHandler handler)
     {
         assert handler instanceof InboundMessageHandler;
         handlers.remove(handler);
         absorbCounters((InboundMessageHandler)handler);
+        if (U20_RELEASE && handlers.isEmpty() && !org.apache.cassandra.gms.Gossiper.instance.isKnownEndpoint(peer))
+            MessagingService.instance().u20RemoveUnknownInbound(peer, this);
     }
 
     @VisibleForTesting
diff --git a/src/java/org/apache/cassandra/net/MessagingService.java b/src/java/org/apache/cassandra/net/MessagingService.java
index 94586b4..e9430d9 100644
--- a/src/java/org/apache/cassandra/net/MessagingService.java
+++ b/src/java/org/apache/cassandra/net/MessagingService.java
@@ -524,6 +524,17 @@ public class MessagingService extends MessagingServiceMBeanImpl implements Messa
             handlers.releaseMetrics();
     }
 
+    // B31 diagnostic (intervention I, OC-739): remove this exact handlers object only (a newer one for the same peer stays)
+    void u20RemoveUnknownInbound(InetAddressAndPort from, InboundMessageHandlers handlers)
+    {
+        if (messageHandlers.remove(from, handlers))
+        {
+            handlers.releaseMetrics();
+            versions.reset(from);
+            logger.debug("B31 diagnostic: released inbound handlers of {} (not a gossip member, no open connection)", from);
+        }
+    }
+
     /**
      * Closes any current open channel/connection to the endpoint, but does not cause any message loss, and we will
      * try to re-establish connections immediately
```

  It uses only members that exist in 5.0.9: `MessagingService.instance()`, `messageHandlers` and `versions`
  (`MessagingServiceMBeanImpl.java:39`, `:41`), `releaseMetrics()` (`InboundMessageHandlers.java:160-163`), `reset`
  (`EndpointMessagingVersions.java:54`), `Gossiper.isKnownEndpoint` (`gms/Gossiper.java:967-970`, `endpointStateMap.containsKey`)
  and `MessagingService`'s `logger` (`:209`). **Build (stage 2, on `pc89`, as U18 §2.8):** `cp -a /mydata/s4/cassandra-base
  /mydata/s4/u20/cassandra-iv`; in it `git apply harness/u20-iv.diff` (or `patch -p1`); `rm -f`
  `build/classes/main/org/apache/cassandra/net/InboundMessageHandlers*.class` and `…/net/MessagingService*.class`; `ant jar >
  build-iv.log 2>&1` (never in `cassandra-base`); the two yaml bring-up edits. Check `javap -p -c -classpath
  build/apache-cassandra-5.0.9-SNAPSHOT.jar org.apache.cassandra.net.InboundMessageHandlers | grep -c u20RemoveUnknownInbound` ≥ 1
  in the iv tree and 0 in `cassandra/`; record both jar md5s. Fallback if `ant` fails: `javac -g --release 11 -cp
  'build/apache-cassandra-5.0.9-SNAPSHOT.jar:lib/*'` the two files, `jar uf` their classes into the iv jar, same `javap` check.
  Run I with `JVM_EXTRA_OPTS=-Dcassandra.u20.release_unknown_peer=true`; the original failure (T) runs on the unmodified
  `cassandra/`.
  **I prediction:** O-rows of §2.7 row I. Race note: if a new connection for the same `from` arrives while the last one closes,
  the new handler may join an object already released (metrics unregistered); it still works and is dropped at its own close.
  No arm reuses a `from` except C-fixed, which runs on the stock build.
- **Classification by measurement (D1):** C = none; U = u × N (measured by heap after GC, histograms and dumps); K = N distinct
  claimed peers, each 31 bytes on the wire, 0 messages → **unprotected accumulation (multiplicity, release defect)**.
- **V mapping:** V1 = T 3/3 (2,048); V2 = C-fixed 3/3, C-half 3/3; V3 = heap after GC, R0 slopes and T dumps vs the attacker's
  peer count and `MBEANCOUNT`; V4 = I 3/3 with full throughput (I-P0 optional); V5 = banner, `exit.txt`, dump class histogram and
  OOM-thread stack, `gc.log` full GCs; V6 = defaults (§2.3); V7 = 2,048 MiB, upward search T-8G (1 run), shipped 31,744 MiB
  optional.

### 2.9 Threat model (stage 3-b note) and open owner calls

- **3-b:** privilege **network peer (no credentials)**; interface port 7000 (`storage_port`) at shipped defaults
  (`AllowAllInternodeAuthenticator`, `internode_encryption: none`). Network position: any host that can open TCP to the node's
  `listen_address:7000` (a LAN host; in a multi-node cluster `listen_address` must be routable). Reach: **alone**: only
  handshakes, no message, no schema, no gossip state; one TCP connection of 31 bytes per forged peer. Blast radius: the node it
  connects to dies for every client and replica set it serves; repeatable against every node (no state on the attacker side, no
  rate limit; a restarted node starts empty and fills again). **Visibility:** one INFO `messaging connection established` line
  per handshake naming the forged `from` and the real source (`SocketFactory.addressId`), and `InboundConnection` MBeans per
  forged peer in JMX (`nodetool`/virtual table `system_views.internode_inbound` list them); nothing at WARN or above before the
  OOM. Unlike U18/B30, the trigger is a stream of protocol-valid handshakes, each indistinguishable from a peer that connects and
  goes away.
- **Owner calls / stage-2 decisions:** (1) attacker on `pc89` with the run-scoped sysctls (chosen, §2.5 B) — or on `pc63` only
  (then expect ≈ 470/s after the first 28,000 and longer caps); (2) whether T-def (up to ≈ 2.5 h at the shipped 31,744 MiB) runs;
  (3) the label U (chosen: no control bounds peers) vs B (release defect, if `removeInbound`'s gossip-only caller is read as the
  intended release control); (4) the X-LAN arm uses `pc63`, which other live sessions share (a light Python process, no sysctl
  change). Not tested: `keep` (connections left open: fd-bound, per-connection memory on top), `rst` closes, IPv6 `from`
  (18-byte form, same map), the streaming handshake, a forged max version on a version-13 node.

`sha256 of §1–§2 at freeze: 34c867f3bdb54751e9547ff88ad9104c28d0902466fcee7e4568deeb5aa2dd22` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-08 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

### 3.0 Amendments after the freeze (dated; each written before the readings it affects)

- **A0 (2026-12-08 01:22 EST, harness, before R0).** (a) `harness/Jmx.java` = U18's file plus U14's two `MBEANCOUNT` lines (the
  design names U14's file as "U18's get/query/poll plus the MBEANCOUNT pseudo-bean"; U14's own copy lacks U18's per-bean error
  handling in `query`, which the `type=Connection,*` count needs). (b) `run.sh` wraps the flood in `systemd-run --user --scope -p
  CPUQuota=400% -p MemoryMax=2G` around `taskset -c 28-31` (the design's optional guard; it works on `pc89`). (c) A run-scoped
  `sudo tcpdump -i any -n port 53` (`/mydata/s4/u20/dns/dns.txt`) added beside the `u20-dns` counters: the counters count queries
  by any uid-20001 process (JVM, `jcmd`, JMX clients), so the capture is needed to see **which names** are looked up; per run,
  `post.sh` counts queries naming a TEST-NET address (`dns-run.txt`). Instrument only.
- **A0' (2026-12-08 01:32 EST, harness fix found in R0, before R0b and phase C).** The first R0 attempt (`R0`, kept as a record) ran
  the JMX **pattern query** `org.apache.cassandra.metrics:type=Connection,*` inside every R0 step, after the histogram. The MBean
  server's pattern match makes each `ObjectName` cache its key-property `HashMap` (≈ 550 B per MBean; R0 step 4's histogram held
  209,722 new `HashMap`s = the 209,720 MBeans step 3 had added, +110 MiB), so later histograms carried an instrument-made
  ≈ 7.7 KB per peer. Fix: the pattern query runs only before the first histogram and after the last reading (R0), and after
  `histo-end` in survivors (§2.5 G step 6 order otherwise unchanged). The R0 calibration was rerun as **R0b**, which A1 uses.
  Also: every run now executes a frozen copy of `run.sh` (`queue.sh`), after R0's driver failed at its classify stage because
  I copied a new `run.sh` over the file it was reading (readings were complete; the daemon was stopped by hand, exit 143).
- **A0'' (precision of §2.5 H, no design change).** `mixed` host index 273 is `198.51.100.20`, so `mixed` keys `198.51.100.20:1024+k`
  repeat 5 of step 1's `port`-mode keys in step 2 and 20 in step 3. Distinct N after steps 1–3 is **1,000 / 4,995 / 19,975**
  (checked by enumeration); the slope uses these. Phase C–E runs start from a fresh JVM and one mode each, so their N is exact.
- **A1 (2026-12-08 01:38 EST, from R0b; frozen before any phase-C reading).** B = **72,048,968 B (68.7 MiB)** (step-0 histogram
  total; `GC.heap_info` used 84.7 MiB). u = **14,149 B per forged peer** (least-squares slope of the histogram total on N, steps
  0–3; point estimates 14,006 / 15,334 / 14,179). MBeans per peer 14.000. Gate: S1–S3 pass, 14 ± 0.2, u ≥ 2 KB → **PASS**.
  Frozen counts (N\*(H) = (H − B)/u; N_T, N_half, N_8G, N_def rounded to 1,000 in the direction the design gives):

  | Heap H (MiB) | N\*(H) | death window [0.85, 1.05] × N\* | arm count |
  |---|---|---|---|
  | 2,048 | **146,684** | **124,682 – 154,018** | **N_T = 367,000** (T, C-fixed, I), **N_half = 73,000** (C-half) |
  | 8,192 | 602,013 | 511,711 – 632,114 | **N_8G = 1,506,000** |
  | 31,744 | 2,347,441 | 1,995,325 – 2,464,813 | **N_def = 3,522,000** |

  At 2,000 handshakes/s (R0b step 3: 15,000 in 7.5 s), N_T takes ≈ 184 s and the predicted death is ≈ 62–77 s after t_flood.
  No reading of phases C–E changes these.

### 3.1 Environment (stage 2, 2026-12-08 01:17 EST onward)

| Item | Value |
|---|---|
| Session | fresh stage-2 subagent on `pc63`, driving `pc89` over ssh; lock `/mydata/s4/NODE-LOCK` owner rewritten 01:17:00 EST |
| Victim / attacker | `pc89` (`node2.jason92-330682`, Ubuntu 22.04, Linux 5.15.0-203-generic, x86_64, 32 cores, 128,850 MiB, swap 8 GiB partition unused (daemon scope `MemorySwapMax=0`), `/mydata` 707 GiB free); attacker on `pc89` (`systemd-run --user --scope -p CPUQuota=400% -p MemoryMax=2G` + `taskset -c 28-31`); no other node used |
| JDK / build | OpenJDK 11.0.33.1; Ant 1.10.12; stock `cassandra/` = `cp -a /mydata/s4/cassandra-base` (jar md5 `8dd1e5c9fce8b29b933e721988c7abd8`); patched `cassandra-iv/` = same + `harness/u20-iv.diff` (sha256 `7d1ac470…2089`, `git apply` clean), `ant jar` BUILD SUCCESSFUL (4 source files recompiled), jar md5 `42928715ecb03a454ae33d2d5f8268a3`; `javap` `u20RemoveUnknownInbound`: 1 in iv (`InboundMessageHandlers`, `MessagingService`), 0 in stock |
| yaml | `listen_address: 10.10.1.3`, `seeds: "10.10.1.3:7000"` (bring-up); all other `conf/` files shipped (md5s per run in `conf-md5.txt`) |
| Resolved JVM (2,048 MiB runs, `vm-flags.txt`) | `-Xms2048M -Xmx2048M`, G1, `G1HeapRegionSize=16M`, `G1NewSizePercent=50`, `MaxGCPauseMillis=300`, `InitiatingHeapOccupancyPercent=70`, **`ParallelGCThreads=32`, `ConcGCThreads=32`** (set by shipped `conf/cassandra-env.sh:181-183` to the core count; §2.3 had predicted the JVM defaults 23/6, a prediction slip, not a setting change), `MaxDirectMemorySize=15872M`, `AlwaysPreTouch`, `UseCompressedOops`, `HeapDumpOnOutOfMemoryError` (2,048 only), `OnOutOfMemoryError="kill -9 %p"` |
| Run-scoped system changes (restored at cleanup, §3.4) | originals read 01:19 EST: `net.ipv4.tcp_tw_reuse = 2`, `net.ipv4.ip_local_port_range = 32768 60999`, iptables `OUTPUT` policy ACCEPT, no rules. Run values: `tw_reuse 1`, `port_range 10240 65000`, 5 rules (§2.5 C); plus `sudo tcpdump -i any -n port 53` (A0 c) |
| Harness (`harness/`) | `u20flood.py` (sha256 `2176f5e0…`, = design), `u18peer.py`/`u18probe.py` (U18, unchanged; `u18peer` sha256 `350c1a98…`), `Jmx.java` (A0 a), `HprofScan.java` (U14's, plus optional extra class names for `named`, 01:38 EST), `hprof_oome_thread.py`, `gcshare.py` (unchanged), `run.sh` (§2.5 G/H), `queue.sh`, `post.sh`, `r0analyze.py`, `summarize.py`, `threadcpu.py` (passive `/proc` per-thread-group CPU, from Cf1 on), `fetch.sh`; S0 `PASS` (both) |
| Smoke test | `smoke1` 01:19–01:22 EST (stock, 2,048, 100 `fixed` handshakes): start 67 s, S1/S2 pass, 100/100 ok, MBEANCOUNT +14, sentinel 6, probe 139/139, exit 143 on SIGTERM |

### 3.2 R0 calibration (stock, 2,048 MiB; not a reading; gate)

**R0 (first attempt, 01:22–01:31 EST, not used):** S1/S2/S3 passed and the MBean count moved exactly as below, but the JMX pattern
query inside each step inflated later histograms (A0'); its contaminated slope (15,767 B/peer, fixed step +110 MiB) is kept in
`logs/R0/r0analyze-contaminated.txt` only. Driver failed at classify (A0'); daemon stopped by hand, exit 143.

**R0b (01:32–01:37 EST, used for A1):** start 61 s; S1 (sentinel `HANDSHAKE_OK conn=0 use=12`, log line `192.0.2.20:7000 …
messaging connection established, version = 12, framing = CRC`) and S2 (sentinel `ReceivedCount` = `ProcessedCount` = 3,
`ErrorCount` 0, corrupt frames 0) pass; floods at the design's rates (step 3: 15,000 in 7.5 s = 2,000/s), every handshake `ok`.

| Step | Flood | distinct forged N | MBEANCOUNT | histogram total (B) | `InboundMessageHandlers` | `:7000` established | SYN-SENT TEST-NET | testnet pkts |
|---|---|---|---|---|---|---|---|---|
| 0 | — | 0 | 12,011 | 72,048,968 (68.7 MiB; `GC.heap_info` used 84.7 MiB) | 1 | 1 (sentinel) | 0 | 0 |
| 1 | `port` 0–999 @ 1,000/s | 1,000 | 26,011 (**+14,000**) | 86,054,584 | 1,001 | 1 | 0 | 0 |
| 2 | `mixed` 0–3,999 | 4,995 (A0'') | 81,941 | 148,642,792 | 4,996 | 1 | 0 | 0 |
| 3 | `mixed` 4,000–18,999 | 19,975 | 291,661 | 355,274,712 | 19,976 | 1 | 0 | 0 |
| 4 | `fixed` × 5,000 | 19,975 + 1 | 291,675 (**+14**) | 355,289,552 (**+14.8 KB**) | 19,977 | 1 | 0 | 0 |
| 5 | 60 s idle | 19,976 | 291,675 | 355,307,096 (+17.5 KB) | 19,977 | 1 | 0 | 0 |

- **S3 pass:** MBEANCOUNT +14,000 after 1,000 `port`-mode handshakes; 1,001 handlers; only the sentinel connection open;
  `…scope=198.51.100.20_1024,name=ReceivedCount` = **0** (made by a handshake that carried no message); 1,001
  `messaging connection established` lines. A **port alone** makes a new peer. F1 not needed.
- **u = 14,149 B per forged peer** (least-squares slope over steps 0–3; point estimates 14,006 / 15,334 / 14,179); **14.000 MBeans
  per peer**; handlers = N + 1 at every step. Fixed `from` (step 4): +14 MBeans once, +14.8 KB in all for 5,000 handshakes (per-
  connection objects are released). Idle 60 s: nothing released. Gate **PASS** → A1 (§3.0).
- **Per-class slopes** (bytes/peer, instances/peer, share of u): `byte[]` 5,972 (61.95, 42.2 %); `String` 1,463 (60.95, 10.3 %);
  `ObjectName$Property` 1,008 (42, 7.1 %); `ObjectName$Property[]` 896 (28, 6.3 %); `HashMap$Node` 511 (16, 3.6 %);
  `ConcurrentHashMap$Node` 448 (14); `CassandraMetricsRegistry$MetricName` 448 (14); `ObjectName` 448 (14);
  `ManyToOneConcurrentLinkedQueue` 392 (1, 2.8 %: the endpoint `WaitQueue`'s queue, not itemised in §2.4); `JmxGauge`,
  `StandardMBeanSupport`, `NamedObject` 336 each (14); `InboundCounters` 320 (4); `HashMap$Node[]` 152; `InboundMessageHandlers`
  136 (1). Top 15 = 13,202 B (93.3 % of u). §2.4's estimate (21.5 KB) was 1.5 × the measurement, inside its 12–35 KB range.
- Probe 395/395; iptables testnet Δ 0; DNS capture: 51 queries during the run, **none naming a TEST-NET address** (all for the
  node's own names); outbound `type=Connection` beans 0 before and after. Daemon stopped (SIGTERM, exit 143).

### 3.3 Phase C: 2,048 MiB, round-robin × 3 (01:38–03:50 EST)

Every run: fresh `rm -rf data logs`, start 60–67 s, S1/S2 pass (sentinel `ReceivedCount` = `ProcessedCount` = 3, errors 0, corrupt 0),
M0 = 12,011 MBeans (sentinel included), outbound `type=Connection` beans 0 before (and after, survivors), iptables
`u20-testnet` Δ **0** packets, SYN-SENT to TEST-NET **0** in every 5-s sample, DNS capture **0** queries naming a TEST-NET
address (every query was for the node's own names; `u20-dns` UDP counter +7…+11 per run from those). Attacker: 16 workers,
CPU ≤ 44 % of the 4 pinned cores, RSS ≤ 180 MiB; client TIME_WAIT ≤ 27,236. Peers held = (MBEANCOUNT − M0)/14 at the last
JMX sample before death (T) or after the hold (survivors).

| Run | Arm | Class | t_death − t_flood (OOM ≈) | handshakes ok | peers held | heap after GC | Full GCs | dump / `histo-end` | probe (after t_flood) | sentinel |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 | T, `mixed` N_T | **OOM-heap**, exit 137 | 666 s (≈ 597 s; dump 69 s) | 144,593 (217/s avg) | **144,545** | 2,012 / 2,048 MiB at the end | 239 | 2.84 GB dump: IMH 144,568, per-peer classes **87.7 %** of 1,978 MiB live (91.3 % with R0b's top 15) | 1,056/1,124; first fail +533 s | — |
| Cf1 | C-fixed, N_T | **alive** | — | 367,000 (2,000/s, 183.5 s) | **1** | 71 MiB | 1 (forced) | IMH 2; total 71.4 MiB | 1,038/1,038 | 6 |
| Ch1 | C-half, N_half | **alive** | — | 73,000 (1,194/s) | **73,000.0** | **1,043 → 1,045 MiB** (hold, then forced) | 2 | IMH 73,001; total 1,046 MiB | 796/796 | 6 |
| I1 | I (patched, property on), N_T | **alive** | — | **367,000** (1,584/s; 0 refused) | max 50.6 during, **0** after | 73 MiB | 1 (forced) | IMH 1 (sentinel); total 73.7 MiB | 1,134/1,134 | 6 |
| T2 | T | **OOM-heap**, exit 137 | 681 s (≈ 583 s; dump 98 s) | 144,597 (212/s) | **144,542** | 2,012 / 2,048 MiB | 285 | IMH 144,568; per-peer classes 87.7 % | 1,061/1,127; first fail +535 s | — |
| Cf2 | C-fixed | **alive** | — | 367,000 (2,000/s) | 1 | 71 MiB | 1 (forced) | IMH 2 | 1,038/1,038 | 6 |
| Ch2 | C-half | **alive** | — | 73,000 (1,173/s) | 73,000.0 | 963 MiB (Full GC during the flood) → 1,045 MiB | 2 | IMH 73,001; total 1,046 MiB | 798/798 | 6 |
| I2 | I | **alive** | — | 367,000 (1,580/s; 0 refused) | max 48.7, 0 after | 73 MiB | 1 (forced) | IMH 1; total 73.7 MiB | 1,135/1,135 | 6 |
| T3 | T | **OOM-heap**, exit 137 | 640 s (≈ 613 s; dump 27 s) | 144,308 (226/s) | **144,520** | 2,007 / 2,048 MiB | 190 | IMH 144,554; per-peer classes 87.7 % | 1,068/1,126; first fail +539 s | — |
| Cf3 | C-fixed | **alive** | — | 367,000 (2,000/s) | 1 | 71 MiB | 1 (forced) | IMH 2 | 1,038/1,038 | 6 |
| Ch3 | C-half | **alive** | — | 73,000 (943/s) | 73,000.0 | 1,045 MiB | 2 | IMH 73,001; total 1,046 MiB | 829/829 | 6 |
| I3 | I | **alive** | — | 367,000 (1,594/s; 0 refused) | max 52.8, 0 after | 73 MiB | 1 (forced) | IMH 1; total 73.7 MiB | 1,131/1,131 | 6 |

**Readings across phase C.**
- **T (V1): 3/3 `OOM-heap`** (`java.lang.OutOfMemoryError: Java heap space` in `stdout.log`, HotSpot dump, `# Executing /bin/sh -c
  "kill -9 <pid>"`, exit 137, no shutdown sequence). Peers held at death **144,520–144,545**, inside the A1 window
  [124,682, 154,018] (0.985 × N\*). In all three dumps the OOM-initiating thread is an internode event loop in the handshake
  itself: `FrameDecoderCrc.create` ← `InboundConnectionInitiator$Handler.setupMessagingPipeline:493` ← `initiate:361` ←
  `decode:308`. Dumps: 1,978 MiB live (shallow), the §2.5 H per-peer classes **87.7 %** (≥ 70 % predicted), with R0b's top 15
  91.3 %; IMH 144,554–144,568, `InternodeInboundMetrics` the same, 2.04 M `ObjectName` and 2.02 M `MetricName` (≈ 14 per peer). Time: the flood ran at ≈ 1,400 new peers/s for the first ≈ 40 s, then the rate fell roughly as 1/N (§3.5), so
  death came 640–681 s after t_flood (design guess ≤ 10 min; not a criterion). Service: back-to-back `Pause Full` from
  ≈ 2,008 MiB after GC; probe first failure 533–539 s after t_flood (≈ 50–75 s before the OOM); the protocol's service-loss
  criterion (≥ 90 % STW over ≥ 60 s) is met for exactly one whole minute in T1 (96 %) and T2 (93 %), not in T3 (82 %). The
  endpoint is the OOM.
- **C-fixed (V2): 3/3 `alive`.** The same 367,000 handshakes (same driver, rate, close, heap, build) with one claimed `from` keep
  14 MBeans once, 71 MiB after GC (= B), IMH 2: per-connection state is released; only distinct `from` values accumulate.
- **C-half (V2): 3/3 `alive`.** 73,000 peers held exactly (MBEANCOUNT), after-GC heap 1,043–1,045 MiB (B + u × N_half
  predicted 1,054 MiB; 0.51 H), flat through the 300-s hold and the forced end-of-run GC (no release with time), probe
  100 %, sentinel 6.
- **I (V4): 3/3 `alive` with full throughput**: every one of the 367,000 handshakes got its `Accept` (`ok` = N_T, 0 refused,
  1,580–1,594/s: below C-fixed's 2,000/s (the driver's cap), because each handshake still builds and then unregisters the
  14-MBean set, but above the stock build's 943–1,194/s for distinct peers in C-half); ≤ 53 forged peers held at any 2-s sample,
  MBEANCOUNT back to M0 after the flood; after-GC 73 MiB; **367,001** `B31 diagnostic: released inbound handlers of …` lines
  per run (all forged peers, then the sentinel's own set at its close at run end); sentinel 6; probe 100 %.
- **Forged addresses are never contacted (all runs, R0b included):** iptables `u20-testnet` Δ 0 packets, SYN-SENT to TEST-NET 0,
  outbound `type=Connection` beans 0 before and after, and no DNS query names a TEST-NET address. O6 not observed.

### 3.5 Side observation: the per-handshake O(n) CPU cost throttles the flood (not a memory holder)

Instruments added after T1/Ch1 (§3.0-style dated notes in PROGRESS: `threadcpu.py` from Cf1, two `jcmd Thread.print` at t_flood + 45 s
in `mixed` runs from T2). Peers held vs time after t_flood (MBEANCOUNT):

| Run | +10 s | +30 s | +60 s | +120 s | +240 s | +360 s | +480 s | +560 s |
|---|---|---|---|---|---|---|---|---|
| T1 | 18,931 | 47,334 | 65,606 | 87,081 | 112,714 | 130,199 | 142,929 | 144,545 |
| T2 | 18,871 | 47,245 | 65,626 | 87,069 | 112,845 | 130,447 | 142,350 | 144,541 |
| T3 | 19,013 | 47,137 | 65,404 | 86,740 | 112,410 | 130,034 | 142,778 | 144,520 |

The curves are near N ∝ √t (dN/dt ≈ k/N, k ≈ 1.75 × 10⁷) until the heap is full. The attacker is not the limit (≤ 44 % of its 4 cores;
16 connections waiting for their `Accept`). `Messaging-EventLoop` threads use **≈ 30 of 32 cores** during distinct-peer floods (T2, T3,
Ch1; GC threads < 0.5 core until the heap fills), against **≈ 0.5 core** for 2,000 fixed-peer handshakes/s (Cf1). Thread dumps
(T2, 2 × at t_flood + 45 s, ≈ 65,000 peers): 28–31 RUNNABLE event loops are in `EndpointMessagingVersions.set:50` →
`Collections.min` → `NonBlockingHashMap$SnapshotV.next` → `get` → `InetSocketAddress.equals`, called from
`setupMessagingPipeline:472`. So §1.1 item 3's O(n) `Collections.min` per handshake is real and dominant: ≈ 30 core × 1 s /
≈ 250 handshakes ≈ 0.1 s of CPU per handshake at n ≈ 100,000, far above §2.4's 0.3 ms estimate (each snapshot step is a hash
lookup, not an array read). Consequences: (1) it slows the attack (≈ 10 min to OOM at 2,048 MiB instead of ≈ 1 min; quadratic
in the target N for larger heaps, §3.6); (2) while it lasts, the internode event loops are saturated, which in a real cluster
would delay every peer's internode traffic (not measured here: single-node cluster; the CQL probe on port 9042 stayed at 100 %
until the heap filled). The patched build (I) still shows event loops in `Collections.min` (I2 dumps) and ≈ 24 cores, most
likely because removed `NonBlockingHashMap` keys stay as tombstoned slots that the snapshot walks; that is CPU only, and V4's
memory reading is unaffected. Owner note (§4), not a memory candidate.

### 3.6 Phases D–E (03:47–05:05 EST)

**Plan note written before the readings (PROGRESS 02:26 EST):** T1's curve (dN/dt ≈ k/N, k ≈ 1.75 × 10⁷) puts N\*(8,192) = 602,013
at ≈ 2.9 h of flood, so T-8G at its design cap (3,600 s) was expected to end `alive` with ≈ 350,000 peers still rising. Kept as
designed. **Dropped for time, in the design's drop order: T-def (1) and X-LAN (2).** I-P0 (3) ran.

| Run | Arm | Class | handshakes / peers held | heap after GC | other readings |
|---|---|---|---|---|---|
| T8G | T at 8,192 MiB, N_8G = 1,506,000, hold 900, cap 3,600, dumps off | **alive at the cap** (`cap_reached`) | **314,939** peers at the end readings (histo-end IMH 314,939; MBEANCOUNT 4,420,989), 315,616 at the poll's last change 24 s later (the workers check the stop file every 100 handshakes, so ≈ 689 more were added after the cap; MBEANCOUNT never decreased in 1,842 samples); peers vs time 118 k (+275 s), 182 k (+875 s), 251 k (+2,075 s), 314 k (+3,575 s), i.e. ≈ √t; 87 handshakes/s at the end | **4,263 MiB** of 8,192 after the forced full GC (B + u × N = 4,318 MiB predicted) | 2 Full GCs (1 forced); event loops ≈ 31 cores the whole hour; probe 7,307/7,308 (one timeout at the cap); sentinel 6; testnet Δ 0, SYN-SENT 0, DNS TEST-NET 0; exit 143 at stop |
| IP0 | patched build **without** the property (jar md5 `42928715…`, `release_unknown_peer` absent from the command line), 2,048 MiB, T workload, dumps off | **OOM-heap**, exit 137 (`Java heap space`, `kill -9`) | 144,586 ok; **144,505** peers held at death; t_death − t_flood **536 s** (no dump to write) | 2,007–2,023 / 2,048 MiB | 104 Full GCs; 0 `B31 diagnostic` lines; probe first fail +533 s; testnet Δ 0, DNS TEST-NET 0: the patched build is stock without the property |

T-8G reading: the per-peer state keeps accumulating at the same u per peer at 8 GiB (no plateau, no release); the endpoint was
not reached within the cap because the accepted rate is CPU-bound (§3.5), not because the holder stops growing. At this rate
N\*(8,192) needs ≈ 2.9 h and N\*(31,744) ≈ 2 days of flood from this client pattern (t ≈ N²/2k; GC at full heap adds more).

### 3.7 Deviations from the frozen design (all recorded)

1. A0–A0'' (§3.0): `Jmx.java` union; flood wrapped in a CPU/memory scope; DNS capture added; the JMX pattern query moved out of
   the measured window and R0 rerun as R0b; exact distinct N in R0.
2. Instruments added during phase C (dated in PROGRESS; none changes N, rate, hold, arms or code under test): `HprofScan` extra
   class names (01:38, before T1's dump was read), `threadcpu.py` (from Cf1, 01:50), two `jcmd Thread.print` at t_flood + 45 s
   in `mixed` runs (from T2, 02:10; one safepoint each), zipped rolled logs counted (02:21), `ivp0` dumps off (02:35, design
   §2.5 I).
3. My error: `run.sh` overwritten under the running R0 driver (R0 classify failed, readings complete; then frozen per-run copies).
4. Not run: T-def and X-LAN (time; design drop order 1–2). §2.3's predicted GC thread counts (23/6) differ from the shipped
   `cassandra-env.sh` (32/32): a prediction slip, not a setting change.
5. Observed vs predicted, not deviations: time to OOM 640–681 s (design guess ≤ 10 min) and flood rate far below 2,000/s for
   distinct peers (§3.5); u = 14,149 B (prediction 21.5 KB, range 12–35 KB).

### 3.8 Cleanup and final node state (05:01:58 EST)

`harness/cleanup.sh` (output in `logs/cleanup.txt`): no process of the run user left on `pc89` (no java, no driver, flood,
sentinel, probe, poll, sampler or tcpdump; no `u20` systemd scope); ports 7000/7199/9042 free; the five iptables rules deleted
(`iptables -S OUTPUT` = `-P OUTPUT ACCEPT` only, as found); `net.ipv4.tcp_tw_reuse = 2` and `net.ipv4.ip_local_port_range =
32768 60999` restored (the values read at 01:19 EST); `/mydata/s4/DRIVER-u20*.pid` removed; `cassandra/` and `cassandra-iv/`,
every run's `logs/` (gc/system/debug logs), `stdout.log` and all heap dumps deleted (the three 2.8-GB T-arm dumps were analysed and
deleted right after each run; T8G/IP0 had none). **Left on `pc89`:** `/mydata/s4/u20/` **12 MB** (`runs/` 11 MB of per-run small
files and the frozen `*.run.sh` copies, `harness/` 160 KB, `dns/dns.txt` 252 KB, `build-iv.log`), `/mydata/s4/cassandra-base`
(469 MB, kept as instructed) and `/mydata/s4/setup-logs` (188 KB, the coordinator's); `/mydata` 707 GiB free. **Lock
`/mydata/s4/NODE-LOCK` released** 05:01:58 EST, after everything above. Node time used 01:17–05:02 EST (3 h 45 min of the 5-h
budget); 16 runs (R0, R0b, 12 × phase C, T8G, IP0) + smoke (≤ 25). Excerpts of every run are in `logs/<run>/` (each file < 1 MB), the DNS tally in
`logs/dns-summary.txt` (1,860 capture lines 01:26–05:01 EST, 0 queries naming a TEST-NET address).

## 4. Conclusion (stage 2)

**Verdict: true positive.**

| Condition | Protocol status (detail) |
|---|---|
| **T** — internode handshakes from one unauthenticated host, each claiming a new `from` (address × port), each connection closed after the 12-byte `Accept`, no message sent; 2,048 MiB heap, shipped defaults | **`verified-OOM · deployment`** (OOM endpoint `Java heap space` + shipped `kill -9`); **3/3 at 2,048 MiB** at 144,520–144,545 claimed peers (A1 window 124,682–154,018); T-8G (8,192 MiB): `alive` at the 1-h cap with 314,939 peers held (4,263 MiB after GC) and still rising, endpoint not reached in time (CPU-bound rate, §3.6) |
| C-fixed / C-half / I | alive 3/3 / 3/3 / 3/3 (I with every handshake accepted); I-P0 (patched build without the property) OOM-heap 1/1 |

**Protocol status:** `verified-OOM · deployment`, V1–V7 met:
- **V1** met: T 3/3 `OOM-heap` from clean starts at 2,048 MiB.
- **V2** met: C-fixed 3/3 alive (same 367,000 handshakes, one `from`: +14 MBeans, heap after GC = B); C-half 3/3 alive (73,000
  peers held, plateau 1,045 MiB, no release over 300 s).
- **V3** met: U measured independently of K: R0b slope u = 14,149 B per claimed peer (histogram, 14.000 MBeans per peer); heap
  after GC and MBEANCOUNT track the attacker's distinct `from` count in every arm; the T dumps hold 144,554–144,568
  `InboundMessageHandlers` with 87.7 % of live bytes in the per-peer classes. K = 19 bytes sent, 12 received per peer, 0
  messages, 0 bytes in any node counter.
- **V4** met: I (release the per-peer set of a non-gossip peer when its last inbound connection closes) 3/3 alive with all
  367,000 handshakes accepted, ≤ 53 peers held at a time, heap after GC 73 MiB, 367,001 release lines. I-P0 (same jar, property off) reproduced `OOM-heap` (1/1, 144,505 peers), so the survival is due to the release, not the build.
- **V5** met: `java.lang.OutOfMemoryError: Java heap space` then `kill -9` (exit 137) in every T run; the OOM-initiating thread is a
  `Messaging-EventLoop` in `InboundConnectionInitiator$Handler.setupMessagingPipeline:493` (`FrameDecoderCrc.create`), the
  handshake path itself; dumps at failure show the claimed holder; `gc.log` shows 190–285 back-to-back `Pause Full` at
  2,007–2,012 of 2,048 MiB before the banner.
- **V6** met: every capacity setting shipped; the yaml carries only `listen_address`/`seeds` (bring-up); the two sysctls were
  changed on the attacker side only (client ports/TIME_WAIT reuse) and restored.
- **V7** met at **2,048 MiB** (the ideal budget). Upward search: T-8G at 8,192 MiB did not reach the endpoint within the design's 1-h cap (314,939 peers, still rising at the same u, no plateau or release), so the largest budget with a reached endpoint is 2,048 MiB; the reason is the attack's CPU-bound rate (§3.5), not a bound on the holder. The shipped 31,744 MiB (T-def) was not run
  (dropped first by the design's drop order for time; §3.6).

**Reason.** At shipped Cassandra 5.0.9 defaults (only `listen_address`/`seeds` set for bring-up), a process on the node's LAN
address opened TCP connections to `10.10.1.3:7000`, sent the 19-byte internode `Initiate` claiming a different TEST-NET
`from` each time, read the 12-byte `Accept(12, 12)` and closed: no credential (`AllowAllInternodeAuthenticator`, no
encryption) and no message frame. For every new `from` the node built, inside the handshake, an `InboundMessageHandlers` with
an `InternodeInboundMetrics` of 14 gauges, each a codahale registry entry and a platform MBean (R0b: exactly 14.000 MBeans and
14,149 bytes of live heap per claimed peer; a port alone makes a new peer), plus a messaging-version entry; closing the
connection released only the per-connection handler. The only release, `Gossiper.removeEndpoint`, never ran for the forged
addresses, so the per-peer sets stayed (C-half: 73,000 sets held at 1,045 MiB through a 300-s hold). After ≈ 144,500 claimed
peers the 2 GiB heap was full: back-to-back full GCs, the CQL probe failing ≈ 535 s after the flood began, then
`OutOfMemoryError: Java heap space` thrown on an internode event loop in `setupMessagingPipeline` and the shipped
`-XX:OnOutOfMemoryError="kill -9 %p"` ended the node, 3/3, 640–681 s after the first handshake. The same 367,000 handshakes
claiming one `from` left the heap at its 71 MiB baseline (3/3), and releasing a non-member's set when its last connection
closes removed the endpoint with every handshake still accepted (3/3). The node never sent a packet to, opened a connection
to, or looked up a forged address (iptables, `ss`, outbound beans, DNS capture: all zero).

**Limits of attribution.** One node (`pc89`, x86_64), single-node cluster; the attacker ran on the victim host and reached it
through its LAN address (X-LAN from a separate host was dropped for time; the code never compares `from` with the socket
address, §2.1). The forged addresses were TEST-NET only. Time to OOM is set by a CPU cost rather than by memory: each handshake
recomputes `minClusterVersion` with `Collections.min` over all versions entries (§3.5), so the accepted rate falls roughly as
1/N and the T arm needs ≈ 10 min at 2 GiB; at larger heaps the time grows quadratically with the target N (§3.6). The
intervention is diagnostic (a real fix might authenticate peers, cap or expire unknown peers); with it the CPU cost remains.
T-8G is one run that did not reach the endpoint; the claim above 2 GiB rests on its linear growth (B + u × N held at 4.3 GiB), not on an observed OOM.

**Owner notes.** (1) Label: U (chosen; no control bounds the number of claimed peers) vs B (release defect, if
`removeInbound`'s gossip-only caller is read as the intended release). (2) Stage 3-b level as designed: **network peer (no
credentials)**, alone, one 31-byte exchange per claimed peer, ≈ 145,000 of them for a 2 GiB node. (3) **CPU side finding (not a
memory holder):** `EndpointMessagingVersions.set` → `Collections.min` per handshake (`InboundConnectionInitiator.java:472`,
`net/EndpointMessagingVersions.java:45-52`) costs ≈ 0.1 s of event-loop CPU per handshake at ≈ 100,000 claimed peers and
saturated 30 of 32 internode event loops during every distinct-peer flood (§3.5): an O(n²) CPU amplification on the same
unauthenticated interface, which in a real cluster would delay all internode traffic; it also bounds this OOM's speed. The
owner may want it as a separate (non-OOM) note. (4) The OOM was not reached at 8 GiB within the design's 1-h cap because of
(3), not because the state stopped growing (§3.6); a longer T-8G or T-def run would need ≈ 3 h and ≈ 2 days of flood (t ≈ N*²/2k)
respectively at this rate.

## How an attacker reaches storage_port 7000 (owner 2026-12-08)

*Added 2026-12-08 at the owner's request.* The owner ruled that TCP reach to the storage port is the **network position of
the level `network peer (no credentials)`, not a condition**, and asked how a malicious client gets that position. Line
numbers below are in the stage-2 source copy `systems/cassandra/source` (Cassandra 5.0.9, `build.xml:36`) and were checked
there on 2026-12-08. Items marked *(not checked here)* are general deployment knowledge, not verified in this repository.

**What the shipped configuration leaves open.**

- **No internode authentication.** `internode_authenticator` is commented out in the shipped yaml, which names
  `AllowAllInternodeAuthenticator` (`conf/cassandra.yaml:1005-1008`). The code default is the same class
  (`config/DatabaseDescriptor.java:179`), and it returns `true` for every peer (`auth/AllowAllInternodeAuthenticator.java:30-33`).
- **No internode encryption.** `server_encryption_options.internode_encryption: none` (`conf/cassandra.yaml:1648`) and
  `require_client_auth: false` (`:1671`). The yaml itself calls this default "an insecure configuration" (`:1631`).
- **Only a comment guards the port.** The yaml says of `storage_port: 7000` (`:960`): "you should not expose this port to the
  internet. Firewall it if needed" (`:959`). The shipped security page warns that "an out-of-the-box Cassandra installation
  presents a large attack surface" and that "Malicious users able to access internode communication and JMX ports" can craft
  internode messages (`doc/modules/cassandra/pages/managing/operating/security.adoc:10-20`).
- **The port must be routable in any real cluster.** `listen_address` ships as `localhost` (`conf/cassandra.yaml:981`), but the
  yaml says "You _must_ change this if you want multiple nodes to be able to communicate!" (`:969`). Every multi-node
  cluster therefore binds 7000 to an address that its peers, and anything else that can route to that address, can reach.

**Realistic ways a malicious client gets TCP reach to 7000.**

1. **Flat network or VPC.** Application hosts and the nodes share one subnet, LAN or VPC with no port filtering between
   them; 7000 is then as reachable as the native port 9042. How common this is was not surveyed (deployment-dependent).
2. **Kubernetes with no NetworkPolicy.** Without a NetworkPolicy, any pod in the cluster can open TCP to any other pod, so any
   tenant or application pod reaches the Cassandra pod's 7000 *(Kubernetes default behaviour; not checked here)*.
3. **A compromised or shared application host in the same network.** Whoever controls one application server, or shares a
   multi-tenant host with it, inherits its network position *(not checked here)*.
4. **Hosts that legitimately speak the internode protocol.** `sstableloader` streams to every node's storage port
   (`--storage-port`, "port used for internode communication (default 7000)",
   `doc/modules/cassandra/pages/managing/tools/sstable/sstableloader.adoc:40-41`;
   `doc/modules/cassandra/pages/managing/operating/bulk_loading.adoc:115-116`, sample output to `…:7000` at `:234-241`).
   Bulk-loading and ETL hosts are therefore routinely given 7000, and a user with a shell on such a host has the position.
5. **Cloud security groups that open the cluster's ports to the app tier.** A rule that admits a port range, or all
   traffic from the application security group, includes 7000 alongside 9042 *(not checked here)*. With
   `Ec2MultiRegionSnitch` the yaml tells the operator to "open the storage_port or ssl_storage_port on the public IP
   firewall" (`conf/cassandra.yaml:1535-1540`).

**What blocks it** (none is on by default):

- **Firewall or security-group rules** that admit only the member nodes' addresses to 7000 (and to 7001 where
  `legacy_ssl_storage_port_enabled` is on). The connection never opens.
- **Internode mTLS:** `internode_encryption: all` with `require_client_auth: true` and a truststore holding only the
  cluster's certificates. The server SSL context then requires a client certificate
  (`security/AbstractSslContextFactory.java:187-188`). Encryption with `require_client_auth: false` does not block (any TLS
  client completes the handshake), and `dc`/`rack` encryption is not a reliable block because it trusts the claimed `from`
  (stage-3b B30 and B31, mitigation tables).
- **A non-default internode authenticator:** `MutualTlsInternodeAuthenticator` (ships, opt-in; it requires the mTLS
  settings above, `auth/MutualTlsInternodeAuthenticator.java:216-222`) or a site-written `IInternodeAuthenticator` with an
  address allow-list. The authenticator is asked with the real socket address before the handshake is decoded
  (`net/InboundConnectionInitiator.java:230-262`), so a forged `from` does not help.
- **Not a block:** native-protocol `PasswordAuthenticator` and the authorizers; the internode path never consults them.

**This case (B31).** The attack needs volume, not one frame: ≈ 144,500 handshake-only connections, each claiming a new
`from`, filled a 2,048 MiB heap in stage 2, all from one source address. There is no internode connection or peer limit
(stage-3b B31 §2), so one host with any of the positions above is enough; at the 212–226 new peers/s averaged in stage 2
the flood takes roughly 11 minutes (arithmetic from those readings), long enough for flow monitoring to notice if any
watches 7000. Stage 2 ran the flood on the victim host against its LAN address (`10.10.1.3:7000`); a run from a separate
attacker host is the proposed 3-b confirm C1, not yet made.
