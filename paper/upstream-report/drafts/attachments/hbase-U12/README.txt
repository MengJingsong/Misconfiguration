Reproduction for the issue described in the report
(HBase RPC server: first SASL frame before authentication decoded with Integer.MAX_VALUE as the frame limit)

Files
  sasl_preauth_frame_client.py   Opens raw TCP connections to a RegionServer RPC port. On each it sends the 6-byte
                                 connection preamble ("HBas", version 0, auth byte 81 = GSSAPI) and the 4-byte length
                                 of the first SASL frame (2,147,483,632 by default), then filler bytes of that frame.
                                 No credential, ticket or token is sent. Two modes:
                                   complete  --k connections each send the whole declared frame (the last byte of
                                             all of them together), then wait for the server's reply or close.
                                   hold      connections send part of the declared frame, then stop sending and
                                             stay open (held) for --hold seconds; then all are closed.
  suggested-fix-NettyRpcServerPreambleHandler.java.diff
                                 Optional. The change we tested (applies to rel/2.6.7 with git apply or patch -p1):
                                 the pre-authentication SASL frame decoder uses rpcServer.maxRequestSize
                                 (hbase.ipc.max.request.size) instead of Integer.MAX_VALUE as its frame limit.

Requirements
  Python 3, standard library only. No HBase client, configuration, Kerberos principal or ticket is needed on the
  client side. For the hold mode the client needs a few thousand file descriptors (the script raises its soft
  limit to the hard limit; check ulimit -Hn).
  Server used in the report: Apache HBase 2.6.7, one RegionServer, unmodified, OpenJDK 8, with
    hbase.security.authentication = kerberos
    hbase.security.authorization  = true, with org.apache.hadoop.hbase.security.access.AccessController
                                    as master/region/regionserver coprocessor
  every capacity setting at its default (hbase.ipc.max.request.size 256 MiB), started with bin/hbase (whose JVM
  options include -XX:OnOutOfMemoryError="kill -9 %p"). RPC TLS not configured. RegionServer RPC port 16020.
  Use a test cluster only.

1. Heap form (one connection, one completed ~2 GiB frame)
   RegionServer heap 2 GiB with a direct-memory limit above heap + 2 GiB, in hbase-env.sh of the RegionServer:
     export HBASE_HEAPSIZE=2g
     export HBASE_OFFHEAPSIZE=8g
   Then:
     python3 sasl_preauth_frame_client.py --host <regionserver-host> --port 16020 --mode complete --k 1
   The client sends 2,147,483,632 bytes of frame body (a few minutes on a local link), then the last byte.

   What to observe: in the RegionServer log/.out, "java.lang.OutOfMemoryError: Java heap space" on an RPC event-loop
   thread (the copy of the frame into a heap byte[] in NettyHBaseSaslRpcServerHandler.channelRead0), and the process
   killed by the shipped -XX:OnOutOfMemoryError="kill -9 %p" about 3 s after the last byte; every operation of every
   user on that RegionServer then fails. The client's REPLY line shows the connection closed.
   At heap 3 GiB the result was the same; at heap 4 GiB the copy fits and the server survives.

2. Direct form (shipped default heap; many held partial frames)
   No HBASE_HEAPSIZE / HBASE_OFFHEAPSIZE set (JVM default heap, direct limit = heap). Then:
     python3 sasl_preauth_frame_client.py --host <regionserver-host> --port 16020 --mode hold \
         --eloops <2 x cores of the RegionServer host> --ladder-max 2700 --hold 180
   (--eloops is the number of Netty RPC event loops on the server, default 64; --ladder-max must exceed the time
   needed to fill the direct memory.) In the report's setup (JVM default heap about 30 GiB) about 1,270 connections
   were held, reached in about 27 minutes from one client host; with HBASE_HEAPSIZE=4g HBASE_OFFHEAPSIZE=4g it takes
   about 11 minutes.

   What to observe: CONN lines with state "held" in the client output; Netty "OutOfDirectMemoryError" in the
   RegionServer log once the direct limit is reached. The RegionServer stays up. While the connections are held,
   run an authenticated client as another user: a Put of a 256 KiB cell or of a 5 MiB cell fails, while Get 1 KiB,
   Put 1 KiB, Scan 1 MiB and new connections with Get/Scan keep working. Everything recovers when the client closes
   its connections (after --hold seconds).

Controls
  Same bytes in frames below the request-size cap (eight 256 MiB frames, heap-form setup): no error, no impact.
    python3 sasl_preauth_frame_client.py --host <regionserver-host> --port 16020 --mode complete --k 1 \
        --decl 268435456 --repeat 8
  SIMPLE auth byte (refused at the preamble on a Kerberos server): no error, no impact.
    python3 sasl_preauth_frame_client.py --host <regionserver-host> --port 16020 --mode hold --auth 80 \
        --bulk-fixed 1270
  (--bulk-fixed: as many ~2 GiB connection attempts as the direct form holds; each is closed by the server.)
  With the suggested fix applied, the 2 GiB declaration is refused as soon as the length is read
  (TooLongFrameException) and other users' operations are unaffected. --auth 82 (DIGEST) behaves like 81.

How to stop
  Ctrl-C ends the client and closes all its connections; the server frees the buffers. In hold mode the client also
  closes everything after --hold seconds. Restart the RegionServer after it has been killed.

--dry-run prints the plan (mode, auth byte, declared length, connection sizes) and connects to nothing.
--log FILE writes the tab-separated event lines (CONN, PHASE, REPLY, SUMMARY; epoch ms) to FILE instead of stdout.
