Reproduction for the issues described in the report
(native protocol v4: large request frames from clients without credentials held in Netty direct memory)

Files
  v4_frames_client.py      Client without credentials. Sends about 15 MiB protocol v4 frames:
                             --mode exec : EXECUTE frames after STARTUP -> AUTHENTICATE (the challenge is never answered)
                             --mode opt  : OPTIONS frames with a large body, sent before STARTUP
                           Commands: burst (all connections send one frame at once), half (each connection sends a
                           frame minus its last byte and stays silent), probe (single-connection checks).
  cql_v4.py                Protocol v4 helpers imported by v4_frames_client.py (keep both files in one directory).
  prelogin_stall_client.py Opens connections paced at a fixed rate; on each, sends a v4 header declaring a
                           16,777,207-byte body and then all but the last byte, never sends STARTUP, and holds the
                           connection.
  v4_preauth_probe.py      Optional. One line per check of what the port answers before authentication.

Requirements
  Python 3.6 or later, standard library only. Linux client (the burst/half commands bind source addresses
  127.0.1.1, 127.0.1.2, ... which are loopback addresses on Linux; use --src-prefix none for a remote server).
  The half and prelogin commands open about 1,100 connections: raise the open-file limit first (ulimit -n 100000).
  Server used in the report: one Apache Cassandra 5.0.9 node, unmodified, with
    authenticator: PasswordAuthenticator
    authorizer: CassandraAuthorizer
  all other cassandra.yaml settings at their shipped defaults; client on the same host. JVM sizes per step below.

Steps (all without credentials)

  0. Optional checks:
       python3 v4_preauth_probe.py 127.0.0.1 9042
       python3 v4_frames_client.py probe --host 127.0.0.1 --port 9042 --out .
     Expected: a 15 MiB OPTIONS frame before STARTUP is answered with SUPPORTED and the connection stays open; a
     15 MiB EXECUTE after STARTUP is answered with "Unexpected message EXECUTE, expecting SASL_RESPONSE" only once
     it has been received completely, and the connection stays open; a partially sent frame gets no reply.

  1. Burst (heap 4 GiB, -XX:MaxDirectMemorySize=1280M):
       python3 v4_frames_client.py burst --mode exec --conns 128 --per-src 8 --window 45 --rate 6 --host 127.0.0.1
     and, on a fresh node, the same with --mode opt (frames sent before STARTUP).
     Observe: io.netty.util.internal.OutOfDirectMemoryError in system.log within about a second of BURST_START,
     followed by the forced heap OutOfMemoryError and the shipped -XX:OnOutOfMemoryError="kill -9 %p".

  2. Half-sent frames (MaxDirectMemorySize left to cassandra-env.sh; the report's node resolved 15,872 MiB):
       ulimit -n 100000
       python3 v4_frames_client.py half --mode exec --conns 1100 --per-src 8 --senders 32 --hold 120 --host 127.0.0.1
     Observe: Netty's direct counter fills ("failed to allocate ... (used: N, max: N)") a few seconds after
     SEND_START, then the JVM is killed. With fewer connections (e.g. --conns 8 --hold 60 --complete) the
     connections and the memory stay held for the whole hold time and are released only when the last byte arrives.

  3. Stalled frames before STARTUP:
       ulimit -n 100000
       python3 prelogin_stall_client.py partial 127.0.0.1 9042 256 16777207 10 60     (heap 4 GiB, direct 2 GiB)
       python3 prelogin_stall_client.py partial 127.0.0.1 9042 1120 16777207 10 60    (automatic heap and direct sizes)
     Arguments: mode, host, port, maximum connections, declared body length, connections per second, hold seconds.
     Observe: each held connection pins about 16 MiB of Netty direct memory; at the limit the node logs
     OutOfDirectMemoryError and is killed (about 106 connections at 2 GiB direct, about 911 at 15,872 MiB direct).
     Control: python3 prelogin_stall_client.py partial 127.0.0.1 9042 50 16777207 10 60 holds 50 frames and the
     node stays up.

How to stop
  Ctrl-C stops any of the scripts; closing the client process closes its connections and the server releases the
  held memory, as long as the node has not been killed already. burst stops by itself after --window seconds,
  half after --hold seconds, prelogin_stall_client.py after its hold time. Restart the node after it has been killed.

--dry-run (v4_frames_client.py, prelogin_stall_client.py) prints the frame that would be sent and connects to nothing.
