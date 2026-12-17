# V6 input — BL1 claim(s) to verify (hbase)

Constraint (summary): hbase.rest.threads.max / hbase.rest.task.queue.size (uncapped request body per worker)

## Claim H011 (hbase-r2-14, replica 2)

- constraint: hbase.rest.threads.max; hbase.rest.task.queue.size
- location: RESTServer.java:261-271

Claim text, as the one-instruction agent wrote it:

> **`hbase.rest.threads.max`** (default 100) / **`hbase.rest.task.queue.size`** (default -1, meaning an unbounded Jetty queue). The comment says the thread cap is "so that REST server doesn't OOM easily". The unbounded default queue is itself an OOM risk. | `RESTServer.java:261-271`

Adjudicator a2 ruled P (plausible, matches no verified case) with this path:

> The 100-thread cap does not bound request memory: each REST worker parses its whole body with a protobuf size limit of Integer.MAX_VALUE (ProtobufMessageBodyConsumer.java:55-61 -> ProtobufMessageHandler.java:85-88), so 100 concurrent large bodies far exceed what the cap implies; queued jobs are unbounded at the default -1 (RESTServer.java:264-271).

Adjudicator a3 ruled P (plausible, matches no verified case) with this path:

> RESTServer.java:261-271 caps workers at 100 (the comment says so that REST does not OOM), with the Jetty task queue unbounded at -1. Each worker parses an uncapped request body: ProtobufMessageBodyConsumer.java:59 -> ProtobufMessageHandler.java:85-88 (CodedInputStream size limit Integer.MAX_VALUE) -> CellSetModel.java:142 builds every row and cell, so 100 concurrent large bodies exceed what the thread cap implies.
