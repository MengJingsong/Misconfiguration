# Composability: blind relabel agreement (20 cases, seed 20261217)

Generated from `labels.jsonl` (first labeller, 85 cases) and `relabels.jsonl` (blind relabeller, 20 cases).

| Field | Raw agreement | Cohen kappa |
|---|---|---|
| footprint | 0.65 | 0.49 |
| footprint (R and C merged) | 0.75 | 0.54 |
| r_class | 0.80 | 0.63 |
| size_control | 0.80 | 0.25 |
| composable | 0.80 | 0.65 |

## Disagreements

| Group | Field | First | Relabel |
|---|---|---|---|
| C-B19 | footprint | X | T |
| C-B19 | r_class | unclear | high |
| C-B19 | composable | unclear | single-only |
| C-B20 | r_class | high | low |
| C-B23 | footprint | C | R |
| C-R18 | footprint | T | X |
| C-R18 | size_control | yes | coarse |
| C-R23 | footprint | X | C |
| C-R23 | composable | unclear | yes |
| C-R7 | footprint | T | C |
| C-R7 | r_class | high | unclear |
| C-R7 | composable | single-only | unclear |
| C-U15 | footprint | C | R |
| C-U8 | footprint | C | T |
| C-U8 | r_class | low | high |
| C-U8 | size_control | yes | coarse |
| C-U8 | composable | yes | single-only |
| C-U9 | size_control | coarse | yes |
| H-U34 | size_control | yes | no |

## First-labeller totals (85 cases)

single-only 31, unclear 10, yes 44
