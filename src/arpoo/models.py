"""Shared telemetry models and explainable pressure policy for ARPOO."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class PressureState(StrEnum):
    """Normalized host-memory pressure classifications."""

    HEALTHY = "healthy"
    ELEVATED = "elevated"
    CRITICAL = "critical"


@dataclass(frozen=True)
class MemorySnapshot:
    """A point-in-time view of host physical and virtual memory."""

    platform: str
    total_physical_bytes: int
    available_physical_bytes: int
    total_commit_bytes: int
    available_commit_bytes: int
    swap_total_bytes: int = 0
    swap_free_bytes: int = 0
    load_average_1m: float | None = None
    current_swappiness: int | None = None
    overcommit_mode: int | None = None
    collected_at: str = ""

    @property
    def physical_free_ratio(self) -> float:
        return self.available_physical_bytes / max(self.total_physical_bytes, 1)

    @property
    def commit_headroom_ratio(self) -> float:
        return self.available_commit_bytes / max(self.total_commit_bytes, 1)

    @property
    def swap_free_ratio(self) -> float | None:
        if self.swap_total_bytes <= 0:
            return None
        return self.swap_free_bytes / self.swap_total_bytes

    @property
    def commit_headroom_is_enforced(self) -> bool:
        """Return whether commit headroom is a hard allocation limit on this host."""

        return self.platform != "linux" or self.overcommit_mode == 2

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PressureThresholds:
    """Configurable percentage thresholds for policy evaluation."""

    healthy_physical_free_ratio: float = 0.30
    healthy_commit_headroom_ratio: float = 0.25
    critical_physical_free_ratio: float = 0.15
    critical_commit_headroom_ratio: float = 0.10

    def validate(self) -> None:
        values = {
            "healthy_physical_free_ratio": self.healthy_physical_free_ratio,
            "healthy_commit_headroom_ratio": self.healthy_commit_headroom_ratio,
            "critical_physical_free_ratio": self.critical_physical_free_ratio,
            "critical_commit_headroom_ratio": self.critical_commit_headroom_ratio,
        }
        for name, value in values.items():
            if not 0 < value < 1:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.critical_physical_free_ratio >= self.healthy_physical_free_ratio:
            raise ValueError("critical physical threshold must be lower than healthy threshold")
        if self.critical_commit_headroom_ratio >= self.healthy_commit_headroom_ratio:
            raise ValueError("critical commit threshold must be lower than healthy threshold")


@dataclass(frozen=True)
class Decision:
    """An explainable policy outcome that may or may not request an action."""

    state: PressureState
    action: str
    reason: str
    target_swappiness: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def utc_now() -> str:
    """Return a stable ISO-8601 UTC timestamp for events."""

    return datetime.now(UTC).isoformat()


def decide(snapshot: MemorySnapshot, thresholds: PressureThresholds) -> Decision:
    """Map normalized telemetry to an explainable policy decision."""

    thresholds.validate()
    physical = snapshot.physical_free_ratio
    commit = snapshot.commit_headroom_ratio
    commit_is_enforced = snapshot.commit_headroom_is_enforced

    if (
        physical < thresholds.critical_physical_free_ratio
        or (commit_is_enforced and commit < thresholds.critical_commit_headroom_ratio)
    ):
        return Decision(
            state=PressureState.CRITICAL,
            action="relieve_pressure",
            target_swappiness=80 if snapshot.platform == "linux" else None,
            reason=(
                "Critical memory pressure: physical free ratio "
                f"{physical:.1%}; commit headroom {commit:.1%}"
                + ("." if commit_is_enforced else " (informational; Linux overcommit is not strict).")
            ),
        )

    if (
        physical < thresholds.healthy_physical_free_ratio
        or (commit_is_enforced and commit < thresholds.healthy_commit_headroom_ratio)
    ):
        return Decision(
            state=PressureState.ELEVATED,
            action="conserve_memory",
            target_swappiness=60 if snapshot.platform == "linux" else None,
            reason=(
                "Elevated memory pressure: physical free ratio "
                f"{physical:.1%}; commit headroom {commit:.1%}"
                + ("." if commit_is_enforced else " (informational; Linux overcommit is not strict).")
            ),
        )

    return Decision(
        state=PressureState.HEALTHY,
        action="preserve",
        reason=(
            "Memory headroom is healthy: physical free ratio "
            f"{physical:.1%}; commit headroom {commit:.1%}"
            + ("." if commit_is_enforced else " (informational; Linux overcommit is not strict).")
        ),
    )
