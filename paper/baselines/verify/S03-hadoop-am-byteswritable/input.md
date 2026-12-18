# S03-hadoop input — BL1 claim to screen (hadoop; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit B (BL1-b, the code-paths prompt; ruled with the holder rule).

## Claim B004 (hadoop-b1-05)

- constraint: MAX_ARRAY_SIZE
- location: .../io/BytesWritable.java:187

Claim text, as the analysis wrote it:

> `BytesWritable.readFields` (int size → `setSize`, which grows by 1.5x up to `MAX_ARRAY_SIZE`) | `.../io/BytesWritable.java:187` → `Arrays.copyOf` at `:158`

Adjudicator a1 ruled P with this evidence:

> BytesWritable.readFields sizes 1.5x the stream's int (BytesWritable.java:186-187 -> setSize :133 -> Arrays.copyOf :158) before reading; reachable from MR AM Writable RPC server (TaskAttemptListenerImpl.java:158, SIMPLE auth accepted under default simple security, Server.java:3482-3487) -> Server.processRpcRequest (Server.java:2884) -> WritableRpcEngine.Invocation.readFields (WritableRpcEngine.java:156-161) -> ObjectWritable.readObject loads any Writable named in the stream (ObjectWritable.java:317-323) -> BytesWritable.readFields, and from SequenceFile readers of crafted files; MAX_ARRAY_SIZE is the JVM limit, not a cap.

Adjudicator a2 ruled P with this evidence:

> BytesWritable.readFields -> setSize(in.readInt()) (BytesWritable.java:187) -> setCapacity Arrays.copyOf to min(MAX_ARRAY_SIZE, 1.5x size) (:131-135, :158) before readFully; MAX_ARRAY_SIZE is only the JVM array limit, not a memory cap.
