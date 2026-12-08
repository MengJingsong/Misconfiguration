# U18 progress

| Field | Value |
|---|---|
| Case ID | U18 (from `cassandra:OC-86`; duplicates OC-93, OC-512) |
| Case file | [`ByteBufferUtil.read--forged-peer-declared-length-internode.md`](ByteBufferUtil.read--forged-peer-declared-length-internode.md) |
| Stage 1 (design) | done 2026-12-07 23:25 EST; §1–§2 frozen, §3–§4 pending; nothing run on any node |
| Freeze hash | `7e85ff9bf3494e57b45e5543b8e6c58fea13fed1f7febbe2a652e71b62729e4f` (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> \| sha256sum`) — re-checked 2026-12-07 23:23 EST, matches |
| Stage 2 (verify) | **done** 2026-12-08 01:00 EST (fresh session, node0.jason92-330682): **true positive** — VM-limit flavour `verified-OOM · deployment` (2026-12-06 ruling); heap-space flavour OOM ≤ 2,032 MiB, alive at 2,048 (owner call) |
| `_INDEX.md` row | not added (by instruction) |

## Stage 2 log

| Time (EST) | Phase / arm | Runs | Outcome | On pc82 now | Next |
|---|---|---|---|---|---|
| 23:24 | A: lock, layout, yaml bring-up edits, patched build (`ant jar`, 14 s, `U18_CAP` in iv jar 3, base 0), harness, S0 | — | S0 PASS (all 7 vectors + 6 vints) | lock `/mydata/s4/NODE-LOCK` (this session); `/mydata/s4/u18/{cassandra,cassandra-iv,harness,runs}` | R0 |
| 23:29 | B: R0 (2,048 MiB, C-64, JFR) | running | — | queue driver PID in `/mydata/s4/DRIVER-u18.pid` | phase C |
| 23:31 | B: R0 done | 1 | S1 pass, S2 pass (recv 3 / proc 3 / err 0), **S3 pass** (ErrorCount 1, `EOFException` stack through `ReadResponse.java:327`, JFR 67,108,880 B `byte[]` at `ByteBufferUtil.read:449` on `Messaging-EventLoop-3-1`), post-W processed (6), probe 231/231. **B = 89,326 KiB (87.2 MiB, 6 regions)** | — | phase C |
| 23:52 | C round 1 (2,048 MiB) | 6 | T-VM OOM-VM (death 7.1 s after send, dump 1.16 GB); **T-heap alive** (1.9 GiB allocated: 122 humongous regions, then `EOFException`; O3); C-W alive; C-768 alive (JFR 805,306,384 B); I-VM, I-heap alive (`U18 diagnostic` EOF) | queue `runs/q-c.txt` (rounds 2–3) | finish C; T-heap boundary (O3) handled as amendment before phase E |
| 00:00 (12-08) | **A1 recorded** (before any phase-E reading): T-heap survived at 2,048 MiB in r1 and r2 (O3; B = 87 MiB leaves 122 free regions), so the upward ladder (2,304 → 4,096) cannot find a failing heap. Phase E is run **downward** at the same L_H: 1,792 MiB (112 regions < 122) then 16-MiB bisection between the largest failing and 2,048, then 2 more runs at the largest failing heap; T-heap-def at 31,744 as designed | C: 9 of 18 done | phase C rounds 2–3, then D (chained) | E (downward), F |
| 00:25 (12-08) | C done (2,048 MiB, 18 runs) | 18 | **T-VM OOM-VM 3/3** (`Requested array size exceeds VM limit`, kill -9, exit 137, 7.0–7.1 s send→death incl. 1.16–1.19 GB dump; OOM thread `ByteBufferUtil.read:449` ← `ReadResponse.java:327` 3/3); **T-heap alive 3/3** (O3); C-W alive 3/3; C-768 alive 3/3 (JFR 805,306,384 B at `read:449`); I-VM, I-heap alive 3/3 (`U18 diagnostic` EOF, post-W processed 6, probe 100 %) | D queue | D |
| 00:34 (12-08) | D done | 4 | **T-VM-def (31,744 MiB) OOM-VM 3/3** (3.35–3.39 s, no dump); **T-VM-8G OOM-VM 1/1** (1.95 s) | ladder (A1) | E |
| 00:36 (12-08) | E (A1 ladder) started; a coordinator message at 00:36 reported a usage-limit pause around 00:00; checked: every run completed normally (all classes valid, no invalid/other), drivers alive, lock held — no amendment needed | THL_1792: **OOM-heap** (0.98 s) | `ladder.sh` (THL_1920 running), then `phase-f.sh` chained | finish E, F; write §3/§4 |
| 00:51 (12-08) | E done (A1) | 8 | T-heap OOM-heap at 1,792 / 1,920 / 1,984 / 2,016 MiB (1/1 each) and **2,032 MiB 3/3**; 2,048 alive (phase C, 3/3) → largest failing **2,032**, smallest surviving 2,048; T-heap-def (31,744) alive (JFR 2,040,109,488 B at `read:449`) | `phase-f.sh` | F |
| 00:55 (12-08) | F done | 2 | I-P0 OOM-VM (0.65 s); **O-multi** (31,744 MiB, 17 conns × L_H) **OOM-heap** 1/1 (1,952 humongous regions = 16 arrays live, 17th refused; 5.45 s) | nothing | cleanup |
| 00:56 (12-08) | Cleanup | — | excerpts copied to `logs/`; on pc82 deleted `cassandra/`, `cassandra-iv/`, all `runs/*/logs/`, dumps (3, analysed) and JFR files; `/mydata/s4/u18` = 6.0 MB (harness, run summaries); no java/cassandra/python process of this session; driver PID files removed; **lock released** | nothing | — |
| 01:00 (12-08) | §3, §4, header Stage 2 / Verdict and the Summary conclusion bullet written; freeze hash re-checked (matches) | 33 total | — | nothing | coordinator: `_INDEX.md` row |
