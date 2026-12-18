# S09-hbase input — BL1 claim to screen (hbase; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit E (r4-r10, original prompt).

## Claim E077 (hbase-r8-15)

- constraint: REST_THREAD_POOL_TASK_QUEUE_SIZE
- location: hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/RESTServer.java:256-268

Claim text, as the analysis wrote it:

> **15. REST server thread pool** - **Constraint:** maximum 100 threads by default, with the comment "so that REST server doesn't OOM easily". The task queue is unbounded unless `REST_THREAD_POOL_TASK_QUEUE_SIZE` is > 0. - **Code:** `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/RESTServer.java:256-268`.

Adjudicator a1 ruled N with this evidence:

> Thread caps for the REST/Thrift gateways (RESTServer.java:261-271, ThriftServer.java:384-386); the default unbounded Jetty queue holds pending connection jobs, not request data, and no path in src holds request memory beyond the 100 running threads.

Adjudicator a2 ruled P with this evidence:

> Real limit (100 threads, RESTServer.java:261) caps concurrency only: each request body is parsed with a protobuf size limit of Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:61 -> ProtobufMessageHandler.java:85-88), so 100 concurrent bodies can exceed the heap at defaults. The default task queue is unbounded (RESTServer.java:264-270).

Adjudicator a3 ruled P with this evidence:

> hbase.rest.task.queue.size defaults to -1, so the Jetty pool queue is unbounded (RESTServer.java:263-271); and each of the 100 threads parses a body with a size limit of Integer.MAX_VALUE (ProtobufMessageHandler.java:85-88).
