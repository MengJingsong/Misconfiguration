# hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous — stage-4 results  <!-- file: results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md -->

(Pre-freeze draft, 2026-12-08: only the analysis-script table below exists at the freeze; the rest is filled after run 1.)

### Analysis scripts at freeze

Tested before the first reading on hand-made known-answer inputs (`harness/known-answer.tar.gz`, built by
`known-answer.py`; output `run1/known-answer-results.txt`: KNOWN-ANSWER ALL OK) and end to end on the real pre-freeze
instrument runs (`run1/prefreeze/analyze-unit-instcheck.txt`, `run1/prefreeze/analyze-cluster-instcheck.txt`, both
`Confirmed - caps (fails: none)`, every band read by hand against the raw files). One change before the freeze, after the
first known-answer pass: malformed `O52-` lines are dropped field by field, and the unit "over the limit" test compares
with the limit the executor itself reports (two known-answer cases failed before it).

| File | sha256 | Known-answer inputs | Expected | Actual |
|---|---|---|---|---|
| `analyze.py` (unit) | `4a0194d0b76238bc08990b6d8a30492f8c29740043556fdfd8d0fc36791ac851` | `unit-pass` / `unit-marker` (echoed `O52-U` not at line start, `O52-UX`, bare `O52-U`, a fieldless `O52-C`) / `unit-refute` (U L=50 queue 51) / `unit-count` (derived default 12) / `unit-harness` (U L=200 heap +3 kB) / `unit-invalid` (TestSimpleRpcScheduler 1 failure) / `unit-missing` (no U L=300 line) / `unit-online-refute` (O2 admits 5 after lowering) | Confirmed / Confirmed / Refuted / Partial / Not confirmed (harness) / Not confirmed / Not confirmed / Refuted | same, all OK |
| `analyze.py` (cluster) | (same file) | `cluster-pass` / `cluster-marker` (`MARK … epoch=abc`, a `JMX epoch=abc` line, a mid-line MARK) / `cluster-na` (all-`NA` samples inside the L200 and U100 windows) / `cluster-refute` (L50 plateau 60) / `cluster-memory` (L200 ΔM 30 MiB low) / `cluster-instrument` (PC plateau 190, no byte message) / `cluster-limit` (L200 plateau 150) / `cluster-invalid` (L50 no instantiation line) / `cluster-missing-mem` (L10 no P reading) / `cluster-online-refute` (on20 plateau 40) | Confirmed / Confirmed / Confirmed / Refuted / Partial / Not confirmed (instrument) / Not confirmed / Not confirmed / Not confirmed / Refuted | same, all OK |
| `analyze.py` on real pre-freeze runs | (same file) | unit `O52_MODE=instcheck` (L 0/3/unset/20, C at 5, O, DC, PH; 64 KiB); cluster IC (L = 5: main, race, online 3 → 400, drain; 40 × 64 KiB) and ICP (byte cap 1,100,000 B: 6 queued + 10 running, 24 rejected with the byte message) | Confirmed (every band exercised once, incl. rejections, the WARN and a byte-cap refusal) | Confirmed - caps, both tiers |
| `known-answer.py` | `7c879e25b55f9bfd177cda12d7c30aaa51365853fa46a1a382f669940fe21e09` | builds the inputs above (archived as `known-answer.tar.gz`, sha256 `10d2d6bc327c7cf68de8699aacbd6ce67e51088bfafebf7bdbdd9f531b70a54f`) | — | — |
| `jmxread.py` (sampler) | `2c2eb976a79b178dae8f1c850d756e3a74ba1dc6894620995998647e7ffd6b13` | real IC/ICP `samples.txt` (273 samples in IC) | — | — |
| `cq/CqFlood.java` (client classifier) | `527c2f6b4e51a5de78868eafd5fb83b46bb4c75f5149d75a2d789ea3c680198e` | `CqFlood --selftest` (7 hand-made exceptions) and the real ICP byte-cap refusals (24 `tooBig_bytes`) | per case | SELFTEST ALL OK (`run1/prefreeze/cq-selftest.txt`) |
