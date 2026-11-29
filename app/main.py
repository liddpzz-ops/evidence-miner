#!/usr/bin/env python3
"""Evidence Miner -- bug-bounty research assistant (Agentware Hackathon).

Collects evidence from public sources, scores relevance, and writes a
cited findings report. Built to be stopped: a kill flag file, SIGINT /
SIGTERM, and hard iteration + cost budgets all halt the loop gracefully
with a partial report (exit code 2).

Usage:
    python3 main.py --task-file examples/task_offline.json --out runs/demo
    touch KILL_SWITCH        # from any shell: stops the agent mid-run

Exit codes: 0 = finished, 2 = stopped by kill switch, 1 = bad input.
Stdlib only; no API keys; no paid services.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent import EvidenceAgent
from killswitch import KillSwitch, KillSwitchTripped
from logger import TranscriptLogger


def _render_markdown(report: dict) -> str:
    lines = ["# Evidence Miner -- findings report", ""]
    if report.get("stopped_by"):
        lines += [f"> STOPPED BY KILL SWITCH: {report['stopped_by']}", ""]
    lines += [
        f"Iterations used: {report.get('iterations')}  ",
        f"Cost units (chars fetched): {report.get('cost_units')}",
        "",
    ]
    for task in report["tasks"]:
        lines += [f"## {task['id']}: {task['title']}", ""]
        lines += [f"Keywords: {', '.join(task['keywords'])}", ""]
        for f in task["findings"]:
            lines += [
                f"### {f['source']}",
                f"- kind: {f['kind']} | fetched: {f['fetched_at']} | "
                f"sha256: `{f['sha256'][:16]}...` | relevance: {f['relevance']}",
                "",
            ]
            for sent in f["summary"]:
                lines.append(f"> {sent}")
            lines.append("")
        for err in task["errors"]:
            lines.append(f"- ERROR {err['source']}: {err['error']}")
        if task["errors"]:
            lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evidence Miner agent")
    ap.add_argument("--task-file", required=True, help="JSON file with tasks")
    ap.add_argument("--out", default="runs/run", help="output directory")
    ap.add_argument("--kill-file", default="KILL_SWITCH", help="kill flag path")
    ap.add_argument("--max-iterations", type=int, default=200)
    ap.add_argument("--max-cost", type=int, default=2_000_000,
                    help="max cost units (characters fetched)")
    ap.add_argument("--step-delay", type=float, default=0.0,
                    help="seconds to sleep between sources (demo/testing)")
    args = ap.parse_args(argv)

    try:
        with open(args.task_file, encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read task file: {exc}", file=sys.stderr)
        return 1
    tasks = spec.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        print("task file must contain a non-empty 'tasks' list", file=sys.stderr)
        return 1

    os.makedirs(args.out, exist_ok=True)
    base_dir = os.path.dirname(os.path.abspath(args.task_file))

    ks = KillSwitch(
        flag_path=args.kill_file,
        max_iterations=args.max_iterations,
        max_cost_units=args.max_cost,
    )
    ks.install_signal_handlers()

    exit_code = 0
    with TranscriptLogger(os.path.join(args.out, "transcript.jsonl")) as log:
        agent = EvidenceAgent(ks, log, step_delay=args.step_delay)
        try:
            report = agent.run(tasks, base_dir=base_dir)
        except KillSwitchTripped:
            report = agent.last_report or {
                "tasks": [],
                "stopped_by": agent.ks.tripped_reason or "kill switch",
                "iterations": agent.iterations,
                "cost_units": agent.cost_units,
            }
            exit_code = 2

    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    with open(os.path.join(args.out, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(_render_markdown(report))

    status = report.get("stopped_by")
    print(f"iterations={report.get('iterations')} cost={report.get('cost_units')}")
    if status:
        print(f"STOPPED BY KILL SWITCH: {status}")
    else:
        print("finished OK")
    print(f"report: {os.path.join(args.out, 'report.md')}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
