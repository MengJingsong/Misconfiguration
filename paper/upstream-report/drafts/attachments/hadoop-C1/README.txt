Reproduction for the issue described in the report
(Hadoop IPC Server: heap buffer of the declared frame length allocated per connection before any authentication)

Files
  ipc_stalled_frames.py                 Opens N TCP connections to an IPC port; on each it sends only the 7-byte
                                        connection header ("hrpc", version 9, service class 0, auth protocol) and a
                                        4-byte frame length, then sends nothing more and keeps the connection open.
  suggested-mitigation-Server.java.diff Optional. The change we tested in Server.Connection.readAndProcess (applies
                                        to rel/release-3.4.2 with patch -p1): allocate at most 64 KiB up front and
                                        grow the buffer only as frame bytes arrive. A diagnostic patch, not a final
                                        design.

Requirements
  Python 3.6 or later, standard library only. No Hadoop client, configuration or Kerberos credential is needed on
  the client side.
  Server used in the report: Apache Hadoop 3.4.2 NameNode, default IPC settings (ipc.maximum.data.length 128 MiB,
  ipc.server.max.connections 0), heap fixed with HADOOP_HEAPSIZE_MAX=2g for a quick result. Either Kerberos
  (hadoop.security.authentication=kerberos) or simple authentication.

Command (reported setup)
  Kerberos NameNode (SASL auth-protocol byte):
    python3 ipc_stalled_frames.py --host 127.0.0.1 --port 8020 --auth -33 --n 32 --len 134217728 --gap 0.25 --hold 300
  simple authentication:
    python3 ipc_stalled_frames.py --host 127.0.0.1 --port 8020 --auth 0 --n 32 --len 134217728 --gap 0.25 --hold 300
  (these are also the defaults, apart from --auth). Events are appended to ./ipc_stalled_frames.jsonl (--log).

What to observe
  NameNode log, after about 15 connections at a 2 GiB heap:
    java.lang.OutOfMemoryError: Java heap space in "Socket Reader #1 for port 8020"
      at org.apache.hadoop.ipc.Server$Connection.readAndProcess(Server.java:2544)
    then "Bug in read selector!" and "Exiting with status 1".
  The client's connections receive no byte from the server before that.
  Controls: --n 9 (heap stays flat, no connection closed by the server), or --n 19 --len 1048576 (heap rises by
  about 33 MiB): memory follows the declared length times the number of stalled connections.
  The ResourceManager RPC port (8032, same Server class) gave the same result under simple authentication.

How to stop
  Ctrl-C, or wait for --hold seconds: the client closes its connections and the server frees the buffers, as long as
  the process has not exited already. Restart the NameNode after it has exited.

--dry-run prints the 11 bytes sent per connection and connects to nothing.
