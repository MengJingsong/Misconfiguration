All 11 auditors are running in the background:

1. Memtables and commit log
2. Caches, buffer pools and SSTable I/O
3. Networking and streaming
4. Request path and guardrails
5. Compaction, repair and hints
6. Secondary indexes
7. A sweep of all 328 system properties
8. Environment, JVM options, scripts and packaging
9. Tools and clients
10. Observability
11. A `Config.java`/`DatabaseDescriptor` cross-check

When they finish, I'll spot-check their file:line citations against the source, remove the overlaps between slices, and give you one consolidated list.