# E1 desk check: Cassandra B13 (OC-57)

SRC = cassandra-src (5.0.9); CASE = `cases/networking_cache_size--v5-stalled-client-frame-overflow/…md`; A17 = `default-heap/B13/`. DD = DatabaseDescriptor.java.

## 1. Knobs (heap 31,744 MiB)

| Knob | Default | Range | Charges | Checked where |
|---|---|---|---|---|
| `networking_cache_size` | min(128, heap/16) = **128 MiB** (DD:573-574) | MiB ≥ 0, no documented minimum (yaml:729-738) | 8 MiB pool slabs | BufferPool.java:443 refuses a slab; then `LocalPool.get` :923 → `allocate` :233-239 does an unchecked `allocateDirect`, the OOM site (:238) |
| `native_transport_max_request_data_in_flight` | heap/10 = **3,174 MiB** (DD:649-651) | bytes, not in yaml; ≥ max_message_size only if that is set explicitly (DD:910-915) | request bytes (≈ 80 B/SELECT) | acquired at receive (CQLMessageHandler:200/223); **released at framing** (Flusher:255-256 → CQLMessageHandler:500-510), right after `flushLargeMessage` (:163-199) queues the frames |
| `…_per_ip` | heap/40 = **793.6 MiB** (DD:654-656) | same | same | same |
| `native_transport_receive_queue_capacity` | 1 MiB/channel (Config:302) | bytes | inbound bytes (AbstractMessageHandler:419) | receive side |
| `native_transport_max_frame_size` | 16 MiB | 1–2047 MiB (yaml:1039-1044, DD:619-622) | inbound frames (Envelope:197) | outbound frames fixed at 128 KiB (Flusher:47-49) |
| `MaxDirectMemorySize` | heap/2 = **15,872 MiB** (cassandra-env.sh:60-62) | any | JDK direct reservation | `Bits.reserveMemory`: the endpoint |

Other settings, none of which stops this:
- `native_transport_idle_timeout` is off by default. Its all-idle handler (PipelineConfigurator:247-256) would not fire anyway, because the client writes every second.
- Rate limiting is off and only slows requests.
- Connection limits are unlimited, and one connection is enough.
- The 8/32 KiB water mark (PipelineConfigurator:139) is hard-coded and only flips a flag.

**No knob charges response frames** (CASE:134-148).

## 2. Tightened values

The values are `networking_cache_size: 12MiB` (one 8 MiB slab), `in_flight: 317MiB`, `per_ip: 79MiB`, `receive_queue_capacity: 104857B`, `max_frame_size: 1MiB`.
- All are valid, and the derived max_message_size stays at 16 MiB (DD:3237-3244).
- Normal operation is not broken: overflow frames are freed as soon as they are written (CASE:116-120). The only thing lost is v4 requests over 1 MiB.
- Normal control: the existing `drain` mode (stage-2 `D_r1`: 16 reading clients, U_F 48.6 MiB, logs/summary.txt). Run at the tightened config with R = 620, expecting NONE, U_F < 100 MiB and probe ≥ 90 %.

## 3. Prediction (trigger unchanged, default heap/direct)

- The trigger passes every check. Requests are 80 B each, `RequestsSize` read 0.0 MiB in every run (A17 RESULTS.md:31; CASE:429), and in flight there are at most 128 × 80 B against a 79 MiB budget.
- **Expected: `NIO-NET` 3/3 at ≈ 285 s.** U_F ≈ 15,815 MiB ≈ 2,000 × the 8 MiB pool limit, and K ≤ 8 MiB, so this is still a bypass.
- A smaller pool only changes how frames split between pooled and overflow memory. Stage 4 measured the same 183 MiB direct rise at every `networking_cache_size` from 16 to 128 MiB (CASE:52-62).
- There is no fallback to heap: the overflow is always off-heap (BufferPool:923).
- Setting `networking_cache_size` to 0 only removes the "Maximum memory usage reached" log line (:445).
- Lowering `MaxDirectMemorySize` only makes the OOM come sooner. Already measured: direct 2,048 → 38 s (3/3), 4,096 → 74 s, 7,936 → 143 s (logs/summary.txt). The tightened 1,587 MiB would give ≈ 28 s, so no new run is needed for this knob.

## 4. Harness

The A17 harness can be reused with config changes only:
- `ctl.sh gen` (:16-36) needs the extra yaml lines.
- The V6 "yaml diff = environment keys only" check needs the E1 keys whitelisted.
- The expected startup line becomes "12.000MiB for networking", and C = 8 MiB in the bypass reading.
- `verdict.py` defaults (31,744 / 15,872) are unchanged.

Queue: `T auto stall 16 620 853` ×3 plus the drain control; the 155/conn stall control is optional. The A17 run was on pc91 (x86_64, 125 GiB), with the endpoint at ≈ 285 s and ≈ 7 min per lifetime. The 4-run queue took ≈ 32 min (RESULTS.md:7).

## 5. Risks

- With one slab shared with the inbound buffers, the extra `allocateDirect` churn (`Bits` calls `System.gc()`) might cost CPU in drain mode. This is unlikely at 16/s.
- Netty's separate counter (dU_N ≤ 528 MiB) is far from the limit, so a competing endpoint is unlikely.
- An instcheck should confirm that the template load (64 KiB rows) and the probe pass the tightened inbound limits.

## 6. Verdict: KEEP (strong)

The source shows that every byte knob on this path charges something other than the memory held: pool slabs, inbound request bytes or inbound frames. Request permits are returned before the frames are written. Tightening every limit together therefore leaves the held frames, and only the JDK direct counter (the endpoint) sees them. Stage 4 already showed that the total does not depend on `networking_cache_size`. I see no plausible way tightening stops the OOM; only the code intervention did (0/3). The arm is cheap (≈ 30–40 min on pc91, config only) and backs both paper sentences, and the drain control answers the "does tightening break normal use" objection.
