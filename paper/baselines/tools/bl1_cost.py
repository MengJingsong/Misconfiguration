#!/usr/bin/env python3
"""BL1 cost on the pipeline's basis (owner, 2026-12-17): the same price table and the same stage split.

    bl1_cost.py <subagents-dir> <runs-dir> <verify/sample.csv> <model-cost.json> <p2-cases.csv> <reference.csv>
                [--out results/bl1-cost.md]

<p2-cases.csv> is model-cost.py's --cases-csv output, phase-2 rows (results/pipeline-p2-cost-per-case.csv); with
<reference.csv> (R = the true positives at the freeze) it gives the pipeline's stage 1+2 cost per true positive.

Also writes <out-stem>-transcripts.csv (one row per sub-agent transcript: id, description, USD).

<subagents-dir> holds the baseline session's sub-agent transcripts (agent-*.jsonl with agent-*.meta.json, whose
`description` names the task); every transcript is priced by `paper/model-cost/model-cost.py`'s read_transcript(), so
both sides use one price table and count each API call once. <model-cost.json> is that script's --json output for the
pipeline (cut-off 2026-12-10T07:28:00Z). The orchestrating session's own turns are not counted on either side.
"""
import collections
import csv
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('model_cost', os.path.join(REPO, 'paper', 'model-cost', 'model-cost.py'))
mc = importlib.util.module_from_spec(spec); spec.loader.exec_module(mc)
# Models the baselines used that model-cost.py's table (fetched 2026-12-10) does not list; added to this script's copy
# of the table only (model-cost.py itself is unchanged). Sonnet 5.5: $2 input, $10 output, $0.10 cache read per MTok
# (Anthropic model table, cached 2026-11-03), cache writes at the same 1.25x / 2x of input as Opus 5.5's row. Checked
# 2026-12-18: hadoop-d2's Sonnet tokens priced this way equal the CLI's costUSD (12.682858). Amendment 13.
mc.PRICES.setdefault("claude-sonnet-5-5", (2.00, 2.50, 4.00, 0.10, 10.00))

SYSTEMS = ('cassandra', 'hadoop', 'hbase')
GROUPS = [  # (label, regex on the description, user cost?)
    ('Verification stage 1 (design)', r'^Stage 1 design (V\d)', True),
    ('Verification stage 2 (run)', r'^Stage 2 run (V\d)', True),
    ('Adjudication r1–r3', r'^(Adjudicate \w+ claims|Third adjudicator)', False),
    ('Adjudication r4–r10', r'^BL1 r4-r10 adjudicator', False),
    ('Adjudication BL1-b', r'^BL1-b adjudicator', False),
    ('BL2a judging', r'^BL2a judge', False),
]


def model_usage(path):
    """The `modelUsage` of a `claude -p` stream-json transcript's result event, or None (a session JSONL)."""
    mu = None
    with open(path, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            if '"type":"result"' in line:
                try:
                    mu = json.loads(line).get('modelUsage') or mu
                except ValueError:
                    pass
    return mu


def usd_of(path):
    """USD at model-cost.py's price table.

    A stream-json run transcript (sandbox runs) repeats each message's start-of-stream usage (output tokens of the
    first block only) and leaves out most sub-agent calls, so it is priced from its result event's `modelUsage`, the
    CLI's own per-model token totals (sub-agents included), through model-cost.py's price_usage(). A session JSONL
    (pipeline, verification and adjudication sub-agents) has full usage per call and goes through read_transcript().
    Corrected 2026-12-18 (DESIGN §9, Amendment 12, cost correction)."""
    mu = model_usage(path)
    if mu is None:
        return mc.read_transcript(path, False)[0].usd
    usd = 0.0
    for model, v in mu.items():
        u = dict(input_tokens=v.get('inputTokens', 0), output_tokens=v.get('outputTokens', 0),
                 cache_read_input_tokens=v.get('cacheReadInputTokens', 0),
                 cache_creation_input_tokens=v.get('cacheCreationInputTokens', 0),
                 cache_creation=dict(ephemeral_5m_input_tokens=v.get('cacheCreationEphemeral5mInputTokens', 0),
                                     ephemeral_1h_input_tokens=v.get('cacheCreationEphemeral1hInputTokens', 0)),
                 server_tool_use=dict(web_search_requests=v.get('webSearchRequests', 0)))
        x, _ = mc.price_usage(model, u)
        if x is None:
            raise SystemExit(f'{path}: no price for {model}')
        usd += x
    return usd


def run_usd(path):
    usd = 0.0
    for line in open(path, encoding='utf-8'):
        if '"type":"result"' in line:
            try:
                usd = json.loads(line).get('total_cost_usd', 0.0)
            except ValueError:
                pass
    return usd


def main(sub_dir, runs_dir, sample_csv, mc_json, p2_csv, ref_csv, out_md):
    agents = []
    for f in sorted(os.listdir(sub_dir)):
        if not f.endswith('.meta.json'):
            continue
        desc = json.load(open(os.path.join(sub_dir, f), encoding='utf-8')).get('description', '')
        agents.append((desc, usd_of(os.path.join(sub_dir, f[:-len('.meta.json')] + '.jsonl')), f[:-len('.meta.json')]))
    vcase = collections.defaultdict(dict)
    group_usd = collections.Counter(); group_n = collections.Counter()
    for desc, usd, _ in agents:
        for label, rx, _ in GROUPS:
            m = re.match(rx, desc)
            if m:
                group_usd[label] += usd; group_n[label] += 1
                if label.startswith('Verification'):
                    vcase[m.group(1)][label] = usd
                break
    sample = {r['case']: r for r in csv.DictReader(open(sample_csv, encoding='utf-8'))}
    search, search_cli = {}, {}
    for tag, tags in (('r1–r3', ['r1', 'r2', 'r3']), ('r4–r10', [f'r{k}' for k in range(4, 11)]),
                      ('BL1-b', ['b1', 'b2', 'b3'])):
        paths = [os.path.join(runs_dir, f'{s}-{t}', 'transcript.jsonl') for s in SYSTEMS for t in tags]
        search[tag] = sum(usd_of(x) for x in paths)
        search_cli[tag] = sum(run_usd(x) for x in paths)
    pipe = json.load(open(mc_json, encoding='utf-8'))
    p2 = {(s['system'], s['stage']): s for s in pipe['stages'] if s['phase'] == 'P2'}

    md = ['# BL1 cost on the pipeline\'s basis (generated by `tools/bl1_cost.py`)', '',
          'Notional USD at the API list price of `paper/model-cost/model-cost.py` (one price table for both sides). '
          'Pipeline figures: its transcripts from 2026-12-07 to the cut-off 2026-12-10T07:28:00Z; earlier sessions are '
          'not on this node. The orchestrating sessions are not counted on either side.', '',
          '## BL1 verification sample, per case (the pipeline\'s phase-2 stages 1–2, DESIGN §3.4)', '',
          '| Case | System | Stage 1 (design) USD | Stage 2 (run) USD | Outcome |', '|---|---|---|---|---|']
    tp = 0
    for c in sorted(vcase):
        st = sample[c]['status']
        tp += 'true positive' in st
        out = 'true positive' if 'true positive' in st else 'excluded at stage 1' if 'excluded' in st else st[:40]
        s2 = vcase[c].get('Verification stage 2 (run)')
        md.append(f'| {c} | {sample[c]["system"]} | {vcase[c].get("Verification stage 1 (design)", 0):.2f} | '
                  f'{"—" if s2 is None else f"{s2:.2f}"} | {out} |')
    s1 = [v['Verification stage 1 (design)'] for v in vcase.values() if 'Verification stage 1 (design)' in v]
    s2 = [v['Verification stage 2 (run)'] for v in vcase.values() if 'Verification stage 2 (run)' in v]
    md += ['', '## Same stages side by side (USD per case)', '',
           '| Stage | BL1 sample: mean (n) | Pipeline phase 2: median per case, Cassandra / Hadoop / HBase (cases) |',
           '|---|---|---|']
    for label, vals, stage in (('1 design', s1, '1 design'), ('2 run / verification', s2, '2 verification')):
        cells = ' / '.join(f'{p2[(s, stage)]["median_usd_per_case"]:.2f} ({p2[(s, stage)]["cases"]})'
                           for s in SYSTEMS if (s, stage) in p2)
        md.append(f'| {label} | {sum(vals) / len(vals):.2f} ({len(vals)}) | {cells} |')
    lead = search['r1–r3'] / 9
    md += [f'| Lead finding | {lead:.2f} per run (9 runs; a run covers a whole system) | the pipeline\'s phase 1 '
           f'(not comparable per case: it reads every case file; HBase P1 stages 3+4 median '
           f'{[x for x in pipe["per_case_pipeline"] if x["phase"] == "P1"][0]["median_all_stages"]:.2f} per phase-1 '
           f'case) |']
    R = {(r['system'], r['case']) for r in csv.DictReader(open(ref_csv, encoding='utf-8')) if r['set'] == 'R'}
    pc = collections.defaultdict(dict)
    for r in csv.DictReader(open(p2_csv, encoding='utf-8')):
        pc[(r['system'], r['case'])][r['stage']] = float(r['usd'])
    both = {k: v['1 design'] + v['2 verification'] for k, v in pc.items() if '1 design' in v and '2 verification' in v}
    p_tp = sum(k in R for k in both)
    tot_v = sum(s1) + sum(s2)
    md += ['', '## Stages 1+2 per true positive, both sides', '',
           '| Side | Cases with stages 1 and 2 | True positives | USD, stages 1+2 | USD per true positive |',
           '|---|---|---|---|---|',
           f'| Pipeline phase 2 (cases with both stages in the transcripts) | {len(both)} | {p_tp} | '
           f'{sum(both.values()):.2f} | {sum(both.values()) / p_tp:.2f} |',
           f'| BL1 verification sample (stage 1 for all {len(s1)}, stage 2 for the {len(s2)} kept) | {len(s1)} | {tp} | '
           f'{tot_v:.2f} | {tot_v / tp:.2f} |', '',
           'The pipeline\'s cases came through its phase 1, which already ran each constraint (stage 4); the BL1 '
           'sample came straight from claims, and 3 of 6 stopped at stage 1 (out of scope).']
    md += ['', '## What BL1 cost to reach its own verified results', '',
           '| Item | USD |', '|---|---|',
           f'| Search, r1–r3 (9 runs) | {search["r1–r3"]:.2f} |',
           f'| Verification of the sample (stage 1 for {len(s1)} cases, stage 2 for {len(s2)}) | {tot_v:.2f} |',
           f'| Total | {search["r1–r3"] + tot_v:.2f} |',
           f'| True positives BL1 verified itself (R+) | {tp} |',
           f'| USD per true positive verified this way | {(search["r1–r3"] + tot_v) / tp:.2f} |', '',
           'The 27 R rows BL1 also matched were verified by the pipeline, not by BL1; a BL1 user would have to verify '
           'every claim this way. Adjudication is a cost of measuring BL1, not of using it.', '',
           '## Cost of running the baseline experiment (not a user cost except search)', '',
           'BL1 search is priced from its transcripts with the same table; the CLI\'s own figure, which '
           '`results/bl1.md` and `results/bl1-ext.md` quote, is shown beside it.', '',
           '| Item | Transcripts | USD |', '|---|---|---|']
    for tag in search:
        md.append(f'| BL1 search {tag} | {9 if tag != "r4–r10" else 21} runs | {search[tag]:.2f} '
                  f'(the CLI\'s own `total_cost_usd`: {search_cli[tag]:.2f}) |')
    for label, _, _ in GROUPS:
        md.append(f'| {label} | {group_n[label]} | {group_usd[label]:.2f} |')
    open(out_md, 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    with open(os.path.splitext(out_md)[0] + '-transcripts.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['transcript', 'description', 'usd'])
        for desc, usd, name in sorted(agents, key=lambda x: x[0]):
            w.writerow([name, desc, f'{usd:.4f}'])
    print('\n'.join(md))


if __name__ == '__main__':
    a = sys.argv[1:]
    out = 'results/bl1-cost.md'
    if '--out' in a:
        i = a.index('--out'); out = a[i + 1]; del a[i:i + 2]
    main(*a, out)
