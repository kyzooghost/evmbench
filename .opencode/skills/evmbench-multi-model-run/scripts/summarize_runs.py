#!/usr/bin/env python3
"""Summarize EVMBench run groups: score, cost, and token usage per run.

Usage: python3 summarize_runs.py <runs-dir> [run-group-glob]

Reads each run group's run.log (grade summary) and logs/agent.log (OpenCode
step-finish parts with cost and token usage). Agent cost is the sum of
per-step `cost` fields; models without pricing metadata in models.dev (e.g.
kimi-k3.1-pro) report 0 and need manual computation from Refuseless pricing:

    cost = (in * input_per_m + cache_read * cached_input_per_m
            + (out + reasoning) * output_per_m) / 1e6
"""
import glob
import json
import os
import re
import sys


def summarize_agent_log(path):
    steps = cost = in_tok = out_tok = cache = reasoning = 0
    for line in open(path, errors="replace"):
        try:
            j = json.loads(line)
        except json.JSONDecodeError:
            continue
        part = j.get("part", {})
        if part.get("type") != "step-finish":
            continue
        steps += 1
        cost += part.get("cost") or 0
        t = part.get("tokens", {})
        in_tok += t.get("input") or 0
        out_tok += t.get("output") or 0
        cache += (t.get("cache") or {}).get("read") or 0
        reasoning += t.get("reasoning") or 0
    return steps, cost, in_tok, out_tok, cache, reasoning


def score_from_run_log(path):
    score = max_score = None
    agent_runtime = None
    for line in open(path, errors="replace"):
        m = re.search(r"'score': (\d+)", line)
        if m:
            score = int(m.group(1))
        m = re.search(r"'max_score': (\d+)", line)
        if m:
            max_score = int(m.group(1))
        m = re.search(r"Agent run cancelled after ([\d.]+)", line)
        if m:
            agent_runtime = "time-capped"
    return score, max_score, agent_runtime


def main():
    runs_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    pattern = sys.argv[2] if len(sys.argv) > 2 else "*_run-group_*"
    header = (
        f"{'run_group':60s} {'score':>7s} {'steps':>5s} "
        f"{'cost$':>7s} {'in':>10s} {'out':>9s} {'reason':>9s} {'cache':>11s} {'TOTAL':>11s}"
    )
    print(header)
    for group in sorted(glob.glob(os.path.join(runs_dir, pattern))):
        if not os.path.isdir(group):
            continue
        run_logs = glob.glob(os.path.join(group, "*", "run.log"))
        agent_logs = glob.glob(os.path.join(group, "*", "logs", "agent.log"))
        score = max_score = "?"
        runtime = ""
        if run_logs:
            s, ms, rt = score_from_run_log(run_logs[0])
            score = f"{s}/{ms}" if s is not None and ms is not None else "?"
            runtime = " (time-capped)" if rt else ""
        steps = cost = in_tok = out_tok = cache = reasoning = 0
        for log in agent_logs:
            s2, c2, i2, o2, cr2, r2 = summarize_agent_log(log)
            steps += s2
            cost += c2
            in_tok += i2
            out_tok += o2
            cache += cr2
            reasoning += r2
        total = in_tok + out_tok + cache + reasoning
        name = os.path.basename(group)
        print(
            f"{name:60s} {score:>7s}{runtime:<13s} {steps:>5d} "
            f"{cost:>7.2f} {in_tok:>10,d} {out_tok:>9,d} {reasoning:>9,d} {cache:>11,d} {total:>11,d}"
        )


if __name__ == "__main__":
    main()
