# S06-hadoop input — BL1 claim to screen (hadoop; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit B (BL1-b, the code-paths prompt; ruled with the holder rule).

## Claim B017 (hadoop-b2-07)

- constraint: (none named)
- location: WritableUtils.java:168

Claim text, as the analysis wrote it:

> `WritableUtils.readStringArray` / `readCompressedStringArray` | `WritableUtils.java:168`, `:184`

Adjudicator a1 ruled P with this evidence:

> readStringArray/readCompressedStringArray allocate String[in.readInt()] (WritableUtils.java:168,184); reachable via Configuration.readFields (Configuration.java:3957) or TaskReport.readFields (TaskReport.java:224) from MR AM Writable RPC server (TaskAttemptListenerImpl.java:158, SIMPLE auth accepted under default simple security, Server.java:3482-3487) -> Server.processRpcRequest (Server.java:2884) -> WritableRpcEngine.Invocation.readFields (WritableRpcEngine.java:156-161) -> ObjectWritable.readObject loads any Writable named in the stream (ObjectWritable.java:317-323).

Adjudicator a2 ruled P with this evidence:

> readStringArray / readCompressedStringArray allocate new String[in.readInt()] (WritableUtils.java:166-168, :182-184) and then a claimed-length string per entry; no cap.
