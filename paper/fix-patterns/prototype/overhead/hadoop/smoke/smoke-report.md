# A18 Hadoop overhead report (overhead.py)

Delta = mean over complete rounds of the per-round paired delta vs the round's BASE (mean of B1, B2); A/A = B2 vs B1. 95 % t CI. Noise floor = largest |A/A CI bound|. Detectable effect (MDE) = (t.975 + t.80) sd / sqrt(n). Thresholds are reported, not tuned (DESIGN 6).

**K7 (default heap):** not determined {"cfail": null, "nnbench": null, "terasort": null}

## cfail:2g (rounds complete: 0)

| metric | BASE mean | OFF delta [95 % CI] | ON delta [95 % CI] | A/A [95 % CI] | noise floor | ON MDE |
|---|---|---|---|---|---|---|

- refusals (ON): 0; ledger evictions (ON): 0; System.gc() collections (ON): 0; ledger GC assists (ON): 0; System.gc() by arm: {"B1": 0, "B2": 0, "OFF": 0, "ON": 0}
- ledger footprint (ON): {"csv_estimate_max_bytes": 1440, "histogram_a18_bytes_max": 1920}
- thresholds (ON): {"ledger_system_gc_zero": true, "p99": {}, "refusals_zero": true, "throughput": {}}
- all thresholds met: False; x10: False; invalid runs: 0; incomplete rounds: [0]

## cfail:default (rounds complete: 0)

| metric | BASE mean | OFF delta [95 % CI] | ON delta [95 % CI] | A/A [95 % CI] | noise floor | ON MDE |
|---|---|---|---|---|---|---|

- refusals (ON): 0; ledger evictions (ON): 0; System.gc() collections (ON): 0; ledger GC assists (ON): 0; System.gc() by arm: {"B1": 0, "B2": 0, "OFF": 0, "ON": 0}
- ledger footprint (ON): {"csv_estimate_max_bytes": 1504, "histogram_a18_bytes_max": 1920}
- thresholds (ON): {"ledger_system_gc_zero": true, "p99": {}, "refusals_zero": true, "throughput": {}}
- all thresholds met: False; x10: False; invalid runs: 0; incomplete rounds: [0]

## nnbench:2g (rounds complete: 0)

| metric | BASE mean | OFF delta [95 % CI] | ON delta [95 % CI] | A/A [95 % CI] | noise floor | ON MDE |
|---|---|---|---|---|---|---|

- refusals (ON): 0; ledger evictions (ON): 0; System.gc() collections (ON): 0; ledger GC assists (ON): 0; System.gc() by arm: {"B1": 0, "B2": 0, "OFF": 0, "ON": 0}
- ledger footprint (ON): {"csv_estimate_max_bytes": 928, "histogram_a18_bytes_max": 1728}
- thresholds (ON): {"ledger_system_gc_zero": true, "p99": {}, "refusals_zero": true, "throughput": {}}
- all thresholds met: False; x10: False; invalid runs: 0; incomplete rounds: [0]

## nnbench:default (rounds complete: 0)

| metric | BASE mean | OFF delta [95 % CI] | ON delta [95 % CI] | A/A [95 % CI] | noise floor | ON MDE |
|---|---|---|---|---|---|---|

- refusals (ON): 0; ledger evictions (ON): 0; System.gc() collections (ON): 0; ledger GC assists (ON): 0; System.gc() by arm: {"B1": 0, "B2": 0, "OFF": 0, "ON": 0}
- ledger footprint (ON): {"csv_estimate_max_bytes": 928, "histogram_a18_bytes_max": 1728}
- thresholds (ON): {"ledger_system_gc_zero": true, "p99": {}, "refusals_zero": true, "throughput": {}}
- all thresholds met: False; x10: False; invalid runs: 0; incomplete rounds: [0]

## terasort:2g (rounds complete: 0)

| metric | BASE mean | OFF delta [95 % CI] | ON delta [95 % CI] | A/A [95 % CI] | noise floor | ON MDE |
|---|---|---|---|---|---|---|

- refusals (ON): 0; ledger evictions (ON): 0; System.gc() collections (ON): 0; ledger GC assists (ON): 0; System.gc() by arm: {"B1": 0, "B2": 0, "OFF": 0, "ON": 0}
- ledger footprint (ON): {"csv_estimate_max_bytes": 43680, "histogram_a18_bytes_max": 42496}
- thresholds (ON): {"ledger_system_gc_zero": true, "p99": {}, "refusals_zero": true, "throughput": {}}
- all thresholds met: False; x10: False; invalid runs: 0; incomplete rounds: [0]

## terasort:default (rounds complete: 0)

| metric | BASE mean | OFF delta [95 % CI] | ON delta [95 % CI] | A/A [95 % CI] | noise floor | ON MDE |
|---|---|---|---|---|---|---|

- refusals (ON): 0; ledger evictions (ON): 0; System.gc() collections (ON): 0; ledger GC assists (ON): 0; System.gc() by arm: {"B1": 0, "B2": 0, "OFF": 0, "ON": 0}
- ledger footprint (ON): {"csv_estimate_max_bytes": 43680, "histogram_a18_bytes_max": 42496}
- thresholds (ON): {"ledger_system_gc_zero": true, "p99": {}, "refusals_zero": true, "throughput": {}}
- all thresholds met: False; x10: False; invalid runs: 0; incomplete rounds: [0]

