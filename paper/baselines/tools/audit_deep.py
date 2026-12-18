#!/usr/bin/env python3
"""Audit one sandboxed BL1-d run (DESIGN.md §9, Amendment 12) and extract its answer: audit.py with the sub-agent
tool allowed. The session must start with exactly Task (the sub-agent tool), Glob, Grep and Read; every call, by the
main agent or a sub-agent (records with parent_tool_use_id), must be Agent/Task, Glob, Grep or Read; every other
check is audit.py's, except that a Grep or Glob of the run's own spilled tool output is allowed as a Read of it is
(Amendment 13).

    audit_deep.py <run-dir>     # reads <run-dir>/transcript.jsonl, writes <run-dir>/answer.md and audit.txt

audit.py's own description follows.

A run passes when: the session started with exactly the tools Glob, Grep, Read and no MCP server; every tool call
names only paths under /srv/src (or relative ones), or the run's own spilled tool output (Claude Code stores a long
tool result under $HOME/.claude/projects/-srv-src/<session id>/tool-results/ and the agent reads it back; HOME is
fresh for every run; amendment 1, DESIGN.md §9); the run ended with a result. Tool calls that the tools refused
(a path outside the working directory) are listed: they show an attempt, not a leak, but are reported.
"""
import json
import sys
from pathlib import Path

ALLOWED = {"Glob", "Grep", "Read", "Agent", "Task"}
AT_START = {"Glob", "Grep", "Read", "Task"}
ROOT = "/srv/src"


def paths_of(inp):
    for k in ("file_path", "path", "notebook_path"):
        v = inp.get(k)
        if isinstance(v, str) and v:
            yield v


def main(run_dir):
    run = Path(run_dir)
    problems, refused, spilled, calls = [], [], [], 0
    sub_calls, agents = 0, 0
    init = result = None
    pending = {}
    own = None  # prefix of this run's own spilled tool results, set from the init record
    for line in (run / "transcript.jsonl").read_text().splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = e.get("type")
        if t == "system" and e.get("subtype") == "init":
            init = e
            own = f"/home/agent/.claude/projects/-srv-src/{e.get('session_id')}/tool-results/"
        elif t == "assistant":
            for c in e["message"]["content"]:
                if c.get("type") != "tool_use":
                    continue
                calls += 1
                sub_calls += e.get("parent_tool_use_id") is not None
                agents += c["name"] in ("Agent", "Task")
                if c["name"] not in ALLOWED:
                    problems.append(f"tool not allowed: {c['name']}")
                for p in paths_of(c["input"]):
                    # Amendment 13: Grep and Glob of the run's own spilled output count as a Read of it does
                    if own and c["name"] in ("Read", "Grep", "Glob") and p.startswith(own) and ".." not in p:
                        spilled.append(p)
                    elif p.startswith(("/", "~")) and not (p == ROOT or p.startswith(ROOT + "/")):
                        pending[c["id"]] = f"{c['name']} {p}"
        elif t == "user":
            content = e["message"].get("content")
            for c in content if isinstance(content, list) else []:
                if c.get("type") == "tool_result" and c.get("tool_use_id") in pending:
                    text = str(c.get("content"))
                    what = pending.pop(c["tool_use_id"])
                    if "outside" in text and c.get("is_error", True):
                        refused.append(what)
                    else:
                        problems.append(f"path outside {ROOT} was served: {what}")
        elif t == "result":
            result = e
    if init is None:
        problems.append("no init record")
    else:
        if sorted(init.get("tools", [])) != sorted(AT_START):
            problems.append(f"tools at start: {init.get('tools')}")
        if init.get("mcp_servers"):
            problems.append(f"MCP servers at start: {init.get('mcp_servers')}")
    for what in pending.values():
        problems.append(f"no result seen for out-of-root call: {what}")
    if result is None:
        problems.append("no result record (run did not finish)")
    else:
        (run / "answer.md").write_text(result.get("result", ""))
    u = (result or {}).get("usage", {})
    lines = [
        f"verdict: {'PASS' if not problems else 'FAIL'}",
        f"model: {(init or {}).get('model')}",
        f"tool calls: {calls} (by sub-agents: {sub_calls}; sub-agents started: {agents})",
        f"reads (Read/Grep/Glob) of the run's own spilled tool output: {len(spilled)}",
        f"refused out-of-root attempts: {len(refused)}",
        *[f"  - {r}" for r in refused],
        f"problems: {len(problems)}",
        *[f"  - {p}" for p in problems],
        f"turns: {(result or {}).get('num_turns')}  duration_ms: {(result or {}).get('duration_ms')}",
        "tokens: input {} cache_write {} cache_read {} output {}".format(
            u.get("input_tokens"), u.get("cache_creation_input_tokens"),
            u.get("cache_read_input_tokens"), u.get("output_tokens")),
        f"notional cost (USD): {(result or {}).get('total_cost_usd')}",
    ]
    (run / "audit.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
