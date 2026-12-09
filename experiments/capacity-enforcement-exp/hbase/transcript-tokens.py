#!/usr/bin/env python3
"""Token use of one Claude Code session and its sub-agents, read from the saved transcripts.

Usage: transcript-tokens.py ~/.claude/projects/<project>/<session-id>
Prints one '|'-separated row per sub-agent (description from its .meta.json) and one for the
coordinating session itself: API calls, input, cache_write, cache_read, output, final_context.

- Each assistant message is counted once (the last transcript record of a message id carries its usage).
- final_context = input + cache_write + cache_read + output of the agent's last API call. This is the number
  the Agent tool reports as "totalTokens" when an agent finishes (checked on two wave-1 agents: equal to the
  token); it is the context size at the end, NOT the tokens the agent consumed.
- consumed (processed) = sum over all calls of input + cache_write + cache_read + output;
  non-cached = the same without cache_read.
Transcripts on the session node exist from 2026-12-06 on, so only work done since then can be measured.
"""
import collections, glob, json, os, sys

KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")

def usage(path):
    by_msg = {}
    for line in open(path):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") != "assistant":
            continue
        m = d.get("message", {})
        if m.get("usage"):
            by_msg[m.get("id") or d.get("uuid")] = m["usage"]
    t = collections.Counter()
    for u in by_msg.values():
        for k in KEYS:
            t[k] += u.get(k) or 0
    last = list(by_msg.values())[-1] if by_msg else {}
    t["final_context"] = sum(last.get(k) or 0 for k in KEYS)
    t["calls"] = len(by_msg)
    return t

def main(sess):
    sess = sess.rstrip("/").removesuffix(".jsonl")
    rows = []
    for meta in sorted(glob.glob(os.path.join(sess, "subagents", "*.meta.json"))):
        desc = json.load(open(meta)).get("description", "?")
        rows.append((desc, usage(meta[: -len(".meta.json")] + ".jsonl")))
    rows.append(("COORDINATOR (main session)", usage(sess + ".jsonl")))
    print("agent|calls|input|cache_write|cache_read|output|final_context")
    for desc, t in rows:
        print("|".join([desc] + [str(t[k]) for k in ("calls",) + KEYS + ("final_context",)]))

if __name__ == "__main__":
    main(sys.argv[1])
