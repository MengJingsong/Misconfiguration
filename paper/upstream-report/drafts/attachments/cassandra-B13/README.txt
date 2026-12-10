Reproduction for the issue described in the report
(native protocol v5: response frames held without limit for a client that does not read)

Files
  v5_nonreading_client.py  Opens N protocol v5 connections, sends QUERY messages in paced waves and never reads
                           the replies. Can run without credentials (--preauth: AUTHENTICATE is never answered)
                           or as a login role (--user/--password).
  v5_preauth_check.py      One connection: STARTUP v5, AUTHENTICATE not answered, a few QUERY messages; prints the
                           server's replies and whether the connection stays open.
  driver_path.py           Helper used by both: puts the Python driver bundled in the Cassandra distribution
                           (lib/cassandra-driver-internal-only-*.zip) on sys.path, used only to encode v5 frames.

Requirements
  Python 3.9 or later. No packages to install. CASSANDRA_HOME must point to an Apache Cassandra 5.0.9 binary
  distribution (the directory that contains lib/).
  Server used in the report: one Cassandra 5.0.9 node, unmodified, with
    authenticator: PasswordAuthenticator
    authorizer: CassandraAuthorizer
  all other cassandra.yaml settings at their shipped defaults, started with -Xmx2G -XX:MaxDirectMemorySize=2G
  (a 2 GiB direct limit gives a result in minutes; the time scales with the direct limit). Client on the same host.

1. Check the unauthenticated replies (optional)
     export CASSANDRA_HOME=/path/to/apache-cassandra-5.0.9
     python3 v5_preauth_check.py --host 127.0.0.1 --port 9042
   Expected: STARTUP -> AUTHENTICATE (PasswordAuthenticator); each QUERY -> ERROR 0x000a
   "Unexpected message QUERY, expecting SASL_RESPONSE"; after 2 s the connection is still open.

2. Run the non-reading client without credentials (the setup in the report)
     export CASSANDRA_HOME=/path/to/apache-cassandra-5.0.9
     python3 v5_nonreading_client.py --host 127.0.0.1 --port 9042 --preauth --same-request \
         --conns 16 --per-conn 2400000 --per-wave 6000 --period 1 --mode stall --stop-file ./stop.flag
   16 connections, each sends 6,000 small QUERY messages per second (about 96,000/s in total) on a connection that
   never authenticated, and never reads. Every message is refused with a small error reply; the replies are not read.
   The query text does not matter here (it is never executed); the default refers to a keyspace that need not exist.

   What to observe on the node:
     - JMX java.nio:type=BufferPool,name=direct MemoryUsed rises steadily; the networking buffer pool logs
       "Maximum memory usage reached (128MiB) for networking buffer pool" once.
     - At the direct limit: "OutOfMemoryError: Direct buffer memory" from BufferPool.allocate on a native transport
       event loop in system.log, then the JVM is ended by the shipped -XX:OnOutOfMemoryError="kill -9 %p".
       In our runs (8-core node, 2 GiB direct) this took about 345 s.
     - For a quicker check that the memory follows unread replies, watch direct MemoryUsed for a minute and stop.

   Variant with a login role (no grants needed; system_schema is readable by every role):
     python3 v5_nonreading_client.py --user someuser --password somepass \
         --query 'SELECT * FROM system_schema.columns' --conns 16 --per-conn 5000 --per-wave 20 --period 1

How to stop
  Create the stop file (touch ./stop.flag): the client closes all connections and exits. Ctrl-C also works.
  Restart the node after it has been killed. Remove ./stop.flag before the next run.

--dry-run prints the encoded STARTUP and one QUERY request and exits without connecting.
