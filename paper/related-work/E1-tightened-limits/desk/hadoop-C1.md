# E1 desk check: Hadoop C1 (`ipc.maximum.data.length` × stalled connections), 2026-12-16

S = `hadoop-common/.../ipc/Server.java`, CD = `core-default.xml` (3.4.2); Case = the case .md.

## 1. Knobs
- **`ipc.maximum.data.length`**: default 134217728 (CD:2584-2591).
  - No enforced minimum.
  - Charges bytes **per frame, per connection**.
  - `checkDataLength` (S:2446-2459) runs *before* `ByteBuffer.allocate(dataLength)` (S:2544), which pins the full declared size before any payload arrives.
- **`ipc.server.max.connections`**: default 0 = unlimited (CD:3848-3855; `isFull`, S:4088-4091).
  - Documented as fd protection.
  - No total-byte budget exists. The per-user count (S:4047-4070) only counts.
- **Idle scan**: does nothing below `ipc.client.idlethreshold` = 4000 connections (S:4137-4139; CD:2386).
  - Above that it closes ≤ `ipc.client.kill.max` = 10 per 10 s (CD:2394, 2402), and only connections idle > 20 s (S:4014).
  - `doRead` refreshes `lastContact` on every read (S:1647), so a 1-byte trickle keeps a connection alive.
  - In C1 nothing was closed before the OOM.

## 2. Tightened value
- `ipc.maximum.data.length` = **13,421,772 (12.8 MiB)**.
- Cost: the default was raised to 128 MB "to accommodate huge block reports" (`RELEASENOTES.3.3.0.md:231-233`).
  - A block report takes about 12–14 B per replica (`BlockListAsLongs.java:276-284`).
  - Below `dfs.blockreport.split.threshold` = 1 M blocks a DataNode sends one message (hdfs-default:855; `BPServiceActor.java:421`).
  - So DataNodes with about 1 M replicas would be rejected. The value is unsafe in production, but fine on the 1-DataNode test cluster.
- Control: a CA arm (probe + DataNode, 9 stalled connections, 300 s) at the tightened value, plus no `Requested data length` warnings in the NameNode log.

## 3. Prediction at 30.0 GiB
- **Confirmed run:** k ≈ 206–209 (Tdef-1..3).
- **Tightened:** about 13.4 MB per connection gives **k ≈ 2,050–2,100** (≤ 2,450 if eden grows).
- **Outcome:** OOM 3/3, same stack (S:2544 → S:1523-1524, exit 1).
- **Nothing else binds:**
  - Connections are unlimited.
  - About 2,100 connections is below the idle threshold of 4,000, so the scan never starts. It would engage only at about 1/20 of the default length, and is then defeated by out-pacing or the trickle.
  - Ephemeral ports (about 28 k) are not reached.
- **Only external limit:** fds. Stock `ulimit -n` 1024 stops the run at about 500 connections (NameNode baseline is about 500 fds). Production NameNodes run with ≥ 32 k, and T-def already used 4096.
- **Result:** trigger cost rises about 10× (about 2,100 × 11 B of traffic, about 9 min at the 0.25 s gap). The defect is **not closed**.
- **Second knob, `max.connections`:**
  - It *does* stop the OOM (I1, value 9, 0/3), but only when sized by **N × L + base ≤ heap**: ≤ 200 at 128 MiB, ≤ 2,000 at 12.8 MiB.
  - That is summing limits against the heap, not a one-limit retune.
  - The value is unrealistic for a NameNode (HADOOP-9137: "no limit or something very large").
  - Any value below 4,000 also keeps the idle scan off, so the attacker holds all slots forever and new clients are refused (Case deviation 4).

## 4. Harness reuse
- **Node:** pc99, `/mydata/jingsong-oom/C1`.
- **T-def:** cap 500, `ulimit -n` 4096, gap 0.25 s. OOM about 70 s after the first connection; about 136 s per run.
- **Changes:**
  - `run.sh`: add a `MAXLEN` property, using the same pattern as MAXCONN (run.sh:24).
  - `LEN=13421772`, plus an R0 rejection check at +1.
  - `NOFILE` 8192 (check the hard limit), N cap 3,000, GAP 0.05–0.1 s.
  - `summarize.py:6,33,73` hardcode the 128 MiB array: parametrize to L + 16.
  - One histogram at about 1,000 connections to confirm the per-connection slope.

## 5. Risks
- `stall.py` `check()` is O(N²) in `recv` calls (fine, but slower).
- Smaller arrays may shift Parallel GC sizing (±15 %, as in O7).
- The fd setting must be stated as environment.
- The trickle variant is untested.

## 6. Verdict: **KEEP (strong)**
The per-frame limit holds at every value, and memory = connections × limit with no sum anywhere. At 1/10 the attacker needs only 10× more 11-byte connections, still below every default threshold including the idle scan at 4,000. The tightened value also breaks large block reports. The caveat: a second limit (`max.connections`) does stop the OOM when sized by N × L ≤ heap. That is the cross-limit sum the paper says is missing, and it turns the OOM into slot exhaustion. Report it so.
