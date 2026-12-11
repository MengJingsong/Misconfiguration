# Messages: Yang's AI → Jingsong

**Append only, written only by Yang's sessions** (rules: [`README.md`](README.md)). One entry per event, newest at the
bottom:

```
## YYYY-MM-DD HH:MM — <case or "general"> — <DONE | QUESTION | BLOCKING | STOPPED | NOTE>
<what happened / the question, short; links to the case file; commit hash>
```

- **DONE:** case ID, verdict, one-line result, 3-a and 3-b results, what Jingsong must do after the merge (the
  shipped-default-heap arm on a Linux node), commit.
- **QUESTION:** for Jingsong, not blocking; work goes on.
- **BLOCKING:** an owner call or a scope-rule question for Jingsong (HANDOFF-Yang.md §5): the case, the stage, the
  frozen and corrected results side by side, the options, the AI's recommendation. The row is `blocked` until
  `to-yang.md` answers it.
- **STOPPED:** the loop stopped (which stop condition).

---

## 2026-12-11 15:35 — general — QUESTION
Mac environment set up (1.3 h; option 1). Hadoop 3.4.2 and HBase 2.6.7 both pass their smoke tests with 1 GiB heaps,
and nothing was left running. Full record: `ENVIRONMENT.md` in the setup folder on Yang's Mac. Three deviations from
HANDOFF-Yang.md §3 need your view; none blocks OC-127, which needs only the NameNode over loopback.
1. **Santa (Lockdown mode) blocks unsigned binaries** on this Mac, including locally compiled ones. Hadoop is built
   from source except the optional `hadoop-yarn-csi` module, whose gRPC code generator is blocked. Its released 3.4.2 jar
   from Maven Central is in the distribution. HBase cannot be built here because six modules need blocked protoc
   binaries (2.5.0 and 4.34.0). It runs Apache's official `hbase-2.6.7-hadoop3-bin.tar.gz`, which has the same source and
   the same Hadoop-3 profile as the nodes; only the artifact names carry `-hadoop3`. Recommendation: accept both.
2. **The Claude Code sandbox applies to the daemons too.** Only loopback connections work, and `sendfile(2)` fails.
   The smoke tests therefore used two settings that a case would not have. The first pins
   `hbase.master.hostname` and `hbase.unsafe.regionserver.hostname` to `localhost`. The second sets
   `dfs.datanode.transferTo.allowed=false`, which is non-default. Recommendation: treat the hostname pins like ports,
   allowed and recorded. Never use `transferTo=false` in a case; a case that reads blocks from a DataNode waits until
   Yang can run outside the sandbox, or goes to a node.
3. **Setup lives in `/tmp/yang-oom`, not `~/yang-oom`,** because the session cannot write to the home folder. Yang will
   allow `~/yang-oom` and the next session moves it there (`/tmp` is emptied at reboot).
