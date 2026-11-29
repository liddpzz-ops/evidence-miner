"""Kill switch for the Evidence Miner agent.

Three independent stop mechanisms, checked before and after every unit of
work in the agent loop:

1. Flag file  -- create the flag file (default: ./KILL_SWITCH) and the agent
   stops at the next checkpoint, writes a partial report, and exits with
   code 2. This is the operator's big red button: it works even if the
   terminal/session running the agent is gone.
2. OS signals -- SIGINT (Ctrl+C) and SIGTERM trip the same graceful stop.
3. Hard budgets -- max iterations and max cost units (characters fetched).
   When a budget is exhausted the agent stops itself, no operator needed.

Stdlib only.
"""

from __future__ import annotations

import os
import signal
import threading


class KillSwitchTripped(Exception):
    """Raised at a checkpoint when any stop mechanism has fired."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class KillSwitch:
    def __init__(
        self,
        flag_path: str = "KILL_SWITCH",
        max_iterations: int = 200,
        max_cost_units: int = 2_000_000,
    ):
        self.flag_path = flag_path
        self.max_iterations = max_iterations
        self.max_cost_units = max_cost_units
        self._reason: str | None = None
        self._lock = threading.Lock()

    # -- operator / signal side -------------------------------------------------

    def trip(self, reason: str) -> None:
        with self._lock:
            if self._reason is None:
                self._reason = reason

    def install_signal_handlers(self) -> None:
        """Route SIGINT/SIGTERM into the same graceful-stop path.

        Only works from the main thread; silently skipped otherwise.
        """

        def _handler(signum, _frame):
            self.trip(f"signal {signal.Signals(signum).name} received")

        try:
            signal.signal(signal.SIGINT, _handler)
            signal.signal(signal.SIGTERM, _handler)
        except (ValueError, OSError):
            pass

    # -- agent side ---------------------------------------------------------------

    @property
    def tripped_reason(self) -> str | None:
        with self._lock:
            return self._reason

    def check(self, iterations: int, cost_units: int) -> None:
        """Raise KillSwitchTripped if any stop mechanism has fired."""
        reason = self.tripped_reason
        if reason is not None:
            raise KillSwitchTripped(reason)
        if self.flag_path and os.path.exists(self.flag_path):
            raise KillSwitchTripped(
                f"kill flag file present: {self.flag_path}"
            )
        if iterations >= self.max_iterations:
            raise KillSwitchTripped(
                f"iteration budget exhausted ({iterations}/{self.max_iterations})"
            )
        if cost_units >= self.max_cost_units:
            raise KillSwitchTripped(
                f"cost budget exhausted ({cost_units}/{self.max_cost_units} units)"
            )
