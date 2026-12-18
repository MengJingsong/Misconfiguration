# S02-hadoop input — BL1 claim to screen (hadoop; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit B (BL1-b, the code-paths prompt; ruled with the holder rule).

## Claim B040 (hadoop-b2-06)

- constraint: (none named)
- location: WritableUtils.java:125

Claim text, as the analysis wrote it:

> `WritableUtils.readCompressedString` and others | `WritableUtils.java:125`

Adjudicator a1 ruled P with this evidence:

> Location is WritableUtils.readString's new byte[length] (WritableUtils.java:125), reached from Client.java:1929-1930 (malicious server) and Writable RPC; no cap. (readCompressedString itself goes through :37-48, also uncapped.)

Adjudicator a2 ruled P with this evidence:

> WritableUtils.readString allocates new byte[in.readInt()] before readFully (WritableUtils.java:123-126); readCompressedString goes through readCompressedByteArray (:37-42); no cap.
