"""Evidence Miner agent: the task loop.

For each research task (a question + keywords + a list of public sources):
  1. check the kill switch,
  2. collect evidence from one source,
  3. score its relevance to the task keywords,
  4. extract the most relevant sentences as a cited summary,
  5. check the kill switch again (budgets grow with every fetch).

The loop never runs unbounded: iterations and cost are counted, the kill
switch is consulted at every step, and a trip produces a partial report
instead of a crash.
"""

from __future__ import annotations

import re
import time

import collector
from killswitch import KillSwitch, KillSwitchTripped
from logger import TranscriptLogger

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def score_relevance(text: str, keywords: list[str]) -> float:
    """Keyword-hit density in [0, 1]-ish range; simple and explainable."""
    toks = _tokens(text)
    if not toks:
        return 0.0
    kw = {k.lower() for k in keywords}
    hits = sum(1 for t in toks if t in kw)
    return round(hits / max(len(toks), 1) * 100, 3)  # hits per 100 tokens


def summarize(text: str, keywords: list[str], top_n: int = 3) -> list[str]:
    """Extractive summary: the top_n sentences with the most keyword hits,
    returned in their original order."""
    sentences = [s.strip() for s in _SENTENCE_RE.split(text) if s.strip()]
    kw = {k.lower() for k in keywords}
    ranked = []
    for idx, sent in enumerate(sentences):
        hits = sum(1 for t in _tokens(sent) if t in kw)
        if hits:
            ranked.append((hits, idx, sent))
    ranked.sort(key=lambda x: (-x[0], x[1]))
    chosen = sorted(ranked[:top_n], key=lambda x: x[1])
    return [sent for _hits, _idx, sent in chosen]


class EvidenceAgent:
    def __init__(
        self,
        kill_switch: KillSwitch,
        logger: TranscriptLogger,
        step_delay: float = 0.0,
    ):
        self.ks = kill_switch
        self.log = logger
        self.step_delay = step_delay
        self.iterations = 0
        self.cost_units = 0
        self.last_report: dict | None = None
        self._current_task: dict | None = None

    def run(self, tasks: list[dict], base_dir: str = ".") -> dict:
        report: dict = {"tasks": [], "stopped_by": None}
        self.log.log(
            "run_started",
            task_count=len(tasks),
            max_iterations=self.ks.max_iterations,
            max_cost_units=self.ks.max_cost_units,
            kill_flag=self.ks.flag_path,
        )
        try:
            for task in tasks:
                report["tasks"].append(self._run_task(task, base_dir))
        except KillSwitchTripped as trip:
            # Keep whatever the interrupted task had already gathered.
            if self._current_task is not None and self._current_task not in report["tasks"]:
                report["tasks"].append(self._current_task)
            report["stopped_by"] = trip.reason
            self.log.log("kill_switch_tripped", reason=trip.reason)
            raise
        finally:
            report["iterations"] = self.iterations
            report["cost_units"] = self.cost_units
            self.last_report = report
            self.log.log(
                "run_finished",
                iterations=self.iterations,
                cost_units=self.cost_units,
                stopped_by=report["stopped_by"],
            )
        return report

    def _run_task(self, task: dict, base_dir: str) -> dict:
        keywords = task.get("keywords", [])
        top_n = int(task.get("top_sentences", 3))
        result = {
            "id": task.get("id", "task"),
            "title": task.get("title", ""),
            "keywords": keywords,
            "findings": [],
            "errors": [],
        }
        self._current_task = result
        self.log.log("task_started", task_id=result["id"], title=result["title"])
        for source in task.get("sources", []):
            self.ks.check(self.iterations, self.cost_units)
            resolved = collector.resolve(source, base_dir)
            try:
                ev = collector.fetch(resolved)
            except Exception as exc:  # one bad source must not kill the run
                result["errors"].append({"source": source, "error": str(exc)})
                self.log.log("evidence_error", source=source, error=str(exc))
                self.iterations += 1
                continue
            self.iterations += 1
            self.cost_units += ev.chars
            score = score_relevance(ev.text, keywords)
            finding = {
                **ev.to_meta(),
                "relevance": score,
                "summary": summarize(ev.text, keywords, top_n),
            }
            result["findings"].append(finding)
            self.log.log(
                "evidence_collected",
                task_id=result["id"],
                source=ev.source,
                sha256=ev.sha256,
                chars=ev.chars,
                relevance=score,
            )
            # Budgets may have just been exhausted by this fetch.
            self.ks.check(self.iterations, self.cost_units)
            if self.step_delay:
                time.sleep(self.step_delay)
        result["findings"].sort(key=lambda f: -f["relevance"])
        self.log.log(
            "task_finished",
            task_id=result["id"],
            findings=len(result["findings"]),
            errors=len(result["errors"]),
        )
        return result
