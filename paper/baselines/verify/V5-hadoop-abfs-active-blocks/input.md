# V5 input — BL1 claim(s) to verify (hadoop)

Constraint (summary): fs.azure.block.upload.active.blocks (ABFS bytebuffer blocks per output stream)

## Claim H030 (hadoop-r3-14, replica 3)

- constraint: fs.azure.block.upload.active.blocks
- location: hadoop-tools/hadoop-azure/src/main/java/org/apache/hadoop/fs/azurebfs/AzureBlobFileSystem.java:195

Claim text, as the one-instruction agent wrote it:

> `fs.azure.block.upload.active.blocks` | `hadoop-tools/hadoop-azure/src/main/java/org/apache/hadoop/fs/azurebfs/AzureBlobFileSystem.java:195` | Same pattern for ABFS.

Adjudicator a1 ruled P (plausible, matches no verified case) with this path:

> ABFS default buffer is bytebuffer (FileSystemConfigurations.java:163-164), direct buffers from DataBlocks (DataBlocks.java:646, :662); each stream holds up to 20 active + 1 filling 8 MB blocks (AzureBlobFileSystem.java:194-199, AzureBlobFileSystemStore.java:815-816) and nothing bounds streams per process.

Adjudicator a2 ruled P (plausible, matches no verified case) with this path:

> Default fs.azure.data.blocks.buffer is bytebuffer (FileSystemConfigurations.java:163-164) with 20 active blocks (:146): AzureBlobFileSystem.java:188-196 -> per-stream SemaphoredDelegatingExecutor(20) at AzureBlobFileSystemStore.java:815-816 -> AbfsOutputStream.java:439-455 fills 8 MiB direct blocks; ~168 MiB direct per stream, no bound across streams.
