## Items (R = 8 in scope; 0 out of scope)

| Item | a-existing | b1-r1 | b1-r2 | b2 | stage-1 units in its method (band, read?) | stage 4 |
|---|---|---|---|---|---|---|
| `DEFAULT_DFS_CLIENT_CACHE_SIZE@DFSClientCache.<init>` | — | yes (undetermined) | yes (positive) | yes (positive) | none | — |
| `DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE@DFSClientCache.<init>` | — | yes (positive) | yes (positive) | yes (positive) | none | — |
| `DUMP_WRITE_WATER_MARK@OpenFileCtx$Dumper.run` | yes (positive) | yes (positive) | yes (positive) | yes (positive) | A*, A* | caps |
| `DUMP_WRITE_WATER_MARK@OpenFileCtx.waitForDump` | yes (positive) | yes (positive) | yes (positive) | yes (positive) | A*, A*, A | caps |
| `RpcCallCache.maxEntries@RpcCallCache$1.removeEldestEntry` | — | yes (negative) | yes (positive) | yes (positive) | none | — |
| `nfs.max.open.files@OpenFileCtxCache.put` | yes (positive) | yes (positive) | yes (positive) | yes (positive) | B, A* | caps |
| `nfs.rtmax@RpcProgramNfs3.read` | — | yes (positive) | yes (positive) | yes (positive) | D, D, C, D, D, D, C, D, C, D | — |
| `nfs.rtmax@RpcProgramNfs3.readlink` | — | yes (negative) | yes (negative) | yes (negative) | B, D, D | — |

(* = unit already read by stage 3)

## Per condition

| Condition | Claims | not-a-check | Items in R found | Recall | Stage-4 items right/with stage 4 |
|---|---|---|---|---|---|
| a-existing | 5 | 0 | 3 | 3/8 | 3/3 |
| b1-r1 | 13 | 5 | 8 | 8/8 | 3/3 |
| b1-r2 | 12 | 4 | 8 | 8/8 | 3/3 |
| b2 | 13 | 5 | 8 | 8/8 | 3/3 |
| a-complete (predicted: an A–C unit in the item's method) | | | 5 | 5/8 | |

Adjudicator disagreements: 0 []
