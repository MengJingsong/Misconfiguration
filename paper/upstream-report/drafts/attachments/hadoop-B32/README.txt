Reproduction for the issue described in the report
(HDFS DataNode data-transfer port: op header / SASL step-1 message length read without a limit and held per connection)

Files
  HeaderStall.java                            Stand-alone client (plain JDK, no Hadoop classes, no credentials) for
                                              the DataNode data-transfer port. Modes:
                                                enc   : SASL step-1 message (magic DE AD BE EF) declaring a ~2 GiB
                                                        payload field, then --x bytes of it (secure DataNode)
                                                stall : READ_BLOCK op header declaring a ~2 GiB clientName field,
                                                        then --x bytes of it (simple authentication)
                                                uf    : READ_BLOCK op header followed by repeated unknown fields
  suggested-mitigation-PBHelperClient.java.diff Optional. The cap we tested in PBHelperClient.vintPrefixed (applies to
                                              rel/release-3.4.2 with patch -p1): refuse a declared length above
                                              64 KiB. A diagnostic patch, not a final design.

Requirements
  Java 8 or later (javac + java). Build: javac HeaderStall.java
  Server used in the report: Apache Hadoop 3.4.2, one NameNode and one DataNode, all capacity settings at their
  defaults, DataNode heap HADOOP_HEAPSIZE_MAX=2g for a quick result.
    secure case : Kerberos, block access tokens on, dfs.data.transfer.protection=authentication,
                  dfs.encrypt.data.transfer=false, non-privileged DataNode ports, HTTPS_ONLY
    simple case : hadoop.security.authentication=simple
  The client host needs only TCP access to the DataNode port 9866; no Hadoop configuration or credentials.

Commands (reported setup)
  Secure DataNode (SASL step-1 message):
    java HeaderStall --host 127.0.0.1 --port 9866 --mode enc --cap 32 --x 134217728 --gap 0.25 --trickle 0 \
        --post 300 --post-gap 2 --post-x 1048576 --hold 0 --tcap 600 --recover 60 --log headerstall.jsonl
  simple authentication (plain READ_BLOCK op header; one byte per connection every 20 s keeps each 60 s read
  timeout from firing):
    java HeaderStall --host 127.0.0.1 --port 9866 --mode stall --cap 32 --x 134217728 --gap 0.25 --trickle 20 \
        --post 300 --post-gap 2 --post-x 1048576 --hold 0 --tcap 600 --recover 60 --log headerstall.jsonl
  The client opens one connection every 0.25 s, sends the preamble and 128 MiB of the declared field on each, and
  keeps the connections open; after --cap connections it opens one more every 2 s with 1 MiB each for 300 s, then
  closes everything. For a larger DataNode heap raise --cap (about 185 connections filled a 30 GiB heap).

What to observe
  DataNode log, at about the 15th connection with a 2 GiB heap:
    java.lang.OutOfMemoryError: Java heap space (or GC overhead limit exceeded) in a DataXceiver thread, while
    the declared message is parsed (the message is read through PBHelperClient.vintPrefixed in both modes);
  then OutOfMemoryErrors in other DataNode threads; in our secure runs the DataNode process exited.
  Controls (no OutOfMemoryError): --cap 9 --post 0 --hold 300 (fewer connections), or --cap 31 --x 1048576
  --post 0 --hold 300 (same declared length, only 1 MiB sent per connection).

How to stop
  Ctrl-C closes all connections; otherwise the client closes them itself at the end of the post/hold phase and
  exits after --recover seconds. The DataNode frees the memory when the connections close, unless it has already
  exited; restart it in that case.

--dry-run 1 prints the preamble of the chosen mode and connects to nothing (e.g. java HeaderStall --mode enc --dry-run 1).
