# AGENT.md — Evidence Miner

## What this agent is

**Evidence Miner** is a research assistant agent for bug-bounty work. Given a
research question expressed as keywords plus a list of public sources (URLs or
local files), it:

1. **Collects** each source read-only (fetch capped at 200 KB, with a timeout),
2. **Hashes** the exact text it saw (SHA-256) so every claim is auditable,
3. **Scores** relevance (keyword hits per 100 tokens),
4. **Summarizes** extractively — the most relevant sentences, quoted verbatim,
5. **Writes** a cited findings report (`report.md` + `report.json`) and an
   append-only **trace** of everything it did (`transcript.jsonl`).

It is built with the **Python 3 standard library only** — no API keys, no paid
services, no dependencies to install.

## Why it exists

Bug-bounty automation touches other people's systems, so this agent is built
to be *boring to stop and easy to audit*. Control is the design goal, not a
feature bolted on: there is no code path that fetches evidence without a
kill-switch check immediately before and after the fetch.

## The kill switch (three independent layers)

1. **Flag file — the big red button.** `touch KILL_SWITCH` (path configurable
   with `--kill-file`) from any shell, at any time. The agent stops at its
   next checkpoint, writes a partial report marked
   `STOPPED BY KILL SWITCH`, logs `kill_switch_tripped` in the trace, and
   exits with code **2**. Works even if the terminal that started the agent
   is gone.
2. **Signals.** SIGINT (Ctrl+C) and SIGTERM take the same graceful path — the
   trace always closes with a `run_finished` event; no orphaned half-state.
3. **Hard budgets — the agent stops itself.** `--max-iterations` (default
   200 fetches) and `--max-cost` (default 2,000,000 characters fetched) cap
   the loop no matter what the task file says. Exhausting a budget is a
   kill-switch trip with the reason recorded in the trace.

## How to run it (under 2 minutes, well inside the 15-minute limit)

```bash
cd app
python3 main.py --task-file examples/task_offline.json --out runs/demo
cat runs/demo/report.md          # findings report
cat runs/demo/transcript.jsonl   # the trace
```

Offline demo, no network needed. To see the kill switch fire:

```bash
python3 main.py --task-file examples/task_many.json --out runs/stop \
    --step-delay 1 --max-iterations 3     # stops itself at iteration 3, exit 2
# or, during any run, from another shell:
touch KILL_SWITCH                          # stops at the next checkpoint, exit 2
```

Exit codes: `0` finished · `2` stopped by kill switch (partial report is
still written) · `1` bad input.

## Inputs and outputs

- **Input:** a task file (JSON): a list of tasks, each with `id`, `title`,
  `keywords`, `sources` (URLs or local files, resolved relative to the task
  file), and `top_sentences`. See `examples/task_offline.json`.
- **Outputs per run:** `report.md` (human-readable findings),
  `report.json` (same data, machine-readable), `transcript.jsonl` (the
  trace: `run_started → task_started → evidence_collected → task_finished →
  run_finished`, plus `kill_switch_tripped` when stopped).
- **Sample traces are included** in `examples/sample_run/` (clean finish)
  and `examples/sample_run_stopped/` (budget kill-switch trip, exit 2).

## Files

```
main.py        CLI, report rendering
agent.py       task loop: check kill switch -> collect -> score -> summarize
collector.py   fetch URL/local file (urllib), size cap, SHA-256, text cleanup
killswitch.py  flag file + signal handlers + iteration/cost budgets
logger.py      append-only JSONL transcript (the trace)
examples/      offline demo, many-source demo, sample traces
```

## Safety posture

Read-only collection only; nothing is posted, submitted, or modified anywhere.
Fetches are size-capped and time-limited. Every fetched source is hashed
before use, and every stop — human or budget — leaves a partial report and a
trace entry explaining exactly why the run ended.
