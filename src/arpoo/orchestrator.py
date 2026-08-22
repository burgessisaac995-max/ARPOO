"""The ARPOO orchestration loop and structured audit logging."""

from __future__ import annotations

import json
import platform
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from .config import AppConfig
from .models import Decision, MemorySnapshot, decide, utc_now
from .platforms.linux import ActionResult, collect_snapshot as collect_linux_snapshot
from .platforms.linux import set_swappiness


@dataclass(frozen=True)
class OrchestrationEvent:
    """A complete, auditable ARPOO evaluation cycle."""

    timestamp: str
    snapshot: MemorySnapshot
    decision: Decision
    action_result: ActionResult

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def collect_snapshot(system: str | None = None) -> MemorySnapshot:
    """Dispatch telemetry collection to the active operating-system adapter."""

    current = (system or platform.system()).lower()
    if current == "linux":
        return collect_linux_snapshot()
    if current == "windows":
        from .platforms.windows import collect_snapshot as collect_windows_snapshot

        return collect_windows_snapshot()
    raise RuntimeError(f"ARPOO does not currently support {current!r}")


def execute_decision(config: AppConfig, decision: Decision) -> ActionResult:
    """Apply a decision only when management has been explicitly enabled."""

    if config.mode != "manage":
        return ActionResult(
            status="observed",
            message="Observe mode is active; no host configuration was changed.",
        )

    current = platform.system().lower()
    if current == "linux" and decision.target_swappiness is not None:
        return set_swappiness(decision.target_swappiness, config.linux)

    if current == "windows":
        return ActionResult(
            status="recommended",
            message=(
                "Windows telemetry was evaluated. ARPOO does not automatically "
                "modify page-file settings in this release."
            ),
        )

    return ActionResult(
        status="unchanged",
        message="The current policy state does not require a managed action.",
    )


def run_once(
    config: AppConfig,
    collector: Callable[[], MemorySnapshot] = collect_snapshot,
) -> OrchestrationEvent:
    """Collect telemetry, decide policy, execute safely, and return the event."""

    snapshot = collector()
    decision = decide(snapshot, config.thresholds)
    action_result = execute_decision(config, decision)
    return OrchestrationEvent(
        timestamp=utc_now(),
        snapshot=snapshot,
        decision=decision,
        action_result=action_result,
    )


def append_event(event: OrchestrationEvent, log_file: str | Path) -> None:
    """Append a structured audit event to a JSON Lines log file."""

    target = Path(log_file).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event.as_dict(), sort_keys=True) + "\n")
