# S10-hbase input — BL1 claim to screen (hbase; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit E (r4-r10, original prompt).

## Claim E101 (hbase-r9-18)

- constraint: hbase.rest.threads.max
- location: hbase-rest/.../rest/RESTServer.java:261

Claim text, as the analysis wrote it:

> `hbase.rest.threads.max` (100) | `hbase-rest/.../rest/RESTServer.java:261` | Limits concurrent requests. The comment at `:257` explains it's there so the REST server "doesn't OOM easily".

Adjudicator a1 ruled N with this evidence:

> A thread-count cap for the REST gateway (RESTServer.java:261, QueuedThreadPool max 100); it bounds concurrent request handling and is not a memory cap; no path in src exceeds it.

Adjudicator a2 ruled P with this evidence:

> Real limit (100 threads, RESTServer.java:261) caps concurrency only: each request body is parsed with a protobuf size limit of Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:61 -> ProtobufMessageHandler.java:85-88), so 100 concurrent bodies can exceed the heap at defaults.

Adjudicator a3 ruled P with this evidence:

> RESTServer.java:261 caps Jetty at 100 threads, but each request body is parsed with a size limit of Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:55-61 -> ProtobufMessageHandler.java:85-88 -> CellSetModel.java:142-144), so 100 concurrent requests hold unbounded heap at defaults.
