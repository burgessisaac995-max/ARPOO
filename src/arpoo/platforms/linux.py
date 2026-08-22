"""Linux-specific telemetry and guarded virtual-memory controls."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from ..config import LinuxConfig
from ..models import MemorySnapshot, utc_now

MEMINFO_PATH = Path("/proc/meminfo")
LOADAVG_PATH = Path("/proc/loadavg")
SWAPPINESS_PATH = Path("/proc/sys/vm/swappiness")
OVERCOMMIT_PATH = Path("/proc/sys/vm/overcommit_memory")


@dataclass(frozen=True)
class ActionResult:
    """The result of a requested platform action."""

    status: str
    message: str
    changed: bool = False


def _read_meminfo(path: Path = MEMINFO_PATH) -> dict[str, int]:
    """Parse Linux /proc/meminfo values and convert KiB to bytes."""

    values: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, value = line.split(":", maxsplit=1)
        fields = value.split()
        if not fields:
            continue
        multiplier = 1024 if len(fields) > 1 and fields[1] == "kB" else 1
        values[key] = int(fields[0]) * multiplier
    return values


def collect_snapshot(
    meminfo_path: Path = MEMINFO_PATH,
    loadavg_path: Path = LOADAVG_PATH,
    swappiness_path: Path = SWAPPINESS_PATH,
    overcommit_path: Path = OVERCOMMIT_PATH,
) -> MemorySnapshot:
    """Collect normalized memory, swap, commit, and load telemetry from Linux."""

    values = _read_meminfo(meminfo_path)
    total_physical = values["MemTotal"]
    available_physical = values.get("MemAvailable", values.get("MemFree", 0))
    total_commit = values.get("CommitLimit", total_physical + values.get("SwapTotal", 0))
    committed = values.get("Committed_AS", 0)
    available_commit = max(total_commit - committed, 0)
    load_average = float(loadavg_path.read_text(encoding="utf-8").split()[0])

    try:
        swappiness = int(swappiness_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        swappiness = None

    try:
        overcommit_mode = int(overcommit_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        overcommit_mode = None

    return MemorySnapshot(
        platform="linux",
        total_physical_bytes=total_physical,
        available_physical_bytes=available_physical,
        total_commit_bytes=total_commit,
        available_commit_bytes=available_commit,
        swap_total_bytes=values.get("SwapTotal", 0),
        swap_free_bytes=values.get("SwapFree", 0),
        load_average_1m=load_average,
        current_swappiness=swappiness,
        overcommit_mode=overcommit_mode,
        collected_at=utc_now(),
    )


def set_swappiness(
    target: int,
    config: LinuxConfig,
    path: Path = SWAPPINESS_PATH,
    effective_uid: int | None = None,
) -> ActionResult:
    """Set `vm.swappiness` only after explicit policy and privilege checks."""

    config.validate()
    if not config.allow_swappiness_write:
        return ActionResult(
            status="blocked",
            message="linux.allow_swappiness_write is false; no kernel setting was changed.",
        )
    if not config.min_swappiness <= target <= config.max_swappiness:
        return ActionResult(
            status="blocked",
            message=(
                f"Requested swappiness {target} is outside the configured allow-list "
                f"[{config.min_swappiness}, {config.max_swappiness}]."
            ),
        )
    uid = os.geteuid() if effective_uid is None else effective_uid
    if uid != 0:
        return ActionResult(
            status="blocked",
            message="Root privileges are required to update vm.swappiness.",
        )

    previous = path.read_text(encoding="utf-8").strip()
    if previous == str(target):
        return ActionResult(
            status="unchanged",
            message=f"vm.swappiness is already {target}.",
        )

    path.write_text(f"{target}\n", encoding="utf-8")
    return ActionResult(
        status="applied",
        message=f"Changed vm.swappiness from {previous} to {target}.",
        changed=True,
    )
