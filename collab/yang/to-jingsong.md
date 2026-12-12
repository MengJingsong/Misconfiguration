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

## 2026-12-11 21:00 — OC-127 — BLOCKING
Stage 1 (design) for OC-127 was stopped by the model's safety classifier before any file was written: the design
asks for a client that sends ~128 MiB ACL requests to a local NameNode to test whether it runs out of memory. Nothing
was run, no daemon was started, nothing is in the repo for this case. Row 1 is `blocked` in `QUEUE.md`.
Options: (a) you write or review the stage-1 design for OC-127 yourself and I continue from it at stage 2; (b) you
rule that the stage-1 design goes ahead with a stated scope (a local, single-user NameNode on the Mac, no other
users), and I retry it on a model that accepts it; (c) skip OC-127 and start OC-409 (row 2). The OC-409 design may
meet the same classifier, so it would be reported the same way if so.
Recommendation: (a), since it keeps the Mac hours on the first row and you own the scope call.

## 2026-12-12 02:10 — OC-127 (B40) — BLOCKING
Stage 2 ran on Yang's Mac (20 counted arms, 23:26 to 02:00; the record is in the case file §3–§4, per-arm summaries in
`stage2-runs/`). Readings: A shape OOMs at 1, 2, 4 and 8 GiB; the matched control CA does not; I1 rejects every attacker
call before the decode with no OOM; X-OFF and X-NON OOM on every call. At 2, 4 and 8 GiB the first OOM is the **Reader
thread** (`Server$Connection.readAndProcess`, `Bug in read selector!`), so the NameNode exits (O2). I2 is not run and
T-8G-U is not reached. Verdict not set; stage 3-a and 3-b are waiting on these calls. Row 1 is `blocked`.

Owner calls:
(a) The upward-search stop rule failed (the attacker sees only a broken pipe after the NameNode dies), so T-4G-A and
T-8G-A ran steps after their OOM. N* is read from the NameNode logs. Accept that, or rerun both after the fix
(stop on `OutOfMemoryError` in the NameNode log)? Recommendation: accept; the post-OOM steps add no N* information.
(b) T-8G-U: every step from N = 2 timed out at 300 s with no OOM. Rerun with a longer cap, or record it as "not reached"?
Recommendation: rerun once with a 600 s step cap (the design's per-call cap), since it is the only U-shape result at 8 GiB.
(c) Does the Reader-site OOM count as O2 (the worse endpoint) for the verdict? The design's O2 row says it does.
Recommendation: yes, record the site and the exit.
(d) I2 (16 MiB frames, supporting only): run it, or drop it? Recommendation: drop it; it adds nothing the I1 arms do not show.

Commit: this entry's commit on branch-yang (case file §3–§4, `stage2-runs/`, QUEUE row 1).
