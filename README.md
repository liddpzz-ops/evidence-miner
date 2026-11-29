# Evidence Miner

A research assistant agent for bug-bounty work, built for the **Agentware
Hackathon**. Given a research question (keywords) plus a list of public
sources (URLs or local files), it collects each source read-only, hashes the
exact text it saw (SHA-256), scores relevance, and writes a cited findings
report with a full audit trace — while being **trivially stoppable** at all
times via a layered kill switch and hard budgets.

**Python 3 standard library only.** No API keys, no paid services, no
dependencies to install.

## Quick start

```bash
cd app
python3 main.py --task-file examples/task_offline.json --out runs/demo
cat runs/demo/report.md          # findings report
cat runs/demo/transcript.jsonl   # the trace
```

Offline demo, no network needed. Exit codes: `0` finished · `2` stopped by
kill switch (a partial report is still written) · `1` bad input.

## The kill switch (three independent layers)

1. **Flag file:** `touch KILL_SWITCH` from any shell, at any time — the agent
   stops at its next checkpoint, writes a partial report marked
   `STOPPED BY KILL SWITCH`, and exits with code 2.
2. **Signals:** SIGINT / SIGTERM take the same graceful path; the trace
   always closes cleanly.
3. **Hard budgets:** `--max-iterations` (default 200 fetches) and
   `--max-cost` (default 2,000,000 characters fetched) make the agent stop
   itself, with the reason recorded in the trace.

## More

See [`app/AGENT.md`](app/AGENT.md) for the full description: inputs/outputs,
file layout, sample traces (`app/examples/sample_run/` and
`app/examples/sample_run_stopped/`), and the safety posture.

## License

MIT — see [LICENSE](LICENSE).
