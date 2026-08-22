"""Configuration loading and validation for ARPOO."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import PressureThresholds


@dataclass(frozen=True)
class LinuxConfig:
    """Controls that govern ARPOO's Linux actuator."""

    allow_swappiness_write: bool = False
    min_swappiness: int = 10
    max_swappiness: int = 80

    def validate(self) -> None:
        if not 0 <= self.min_swappiness <= 200:
            raise ValueError("linux.min_swappiness must be between 0 and 200")
        if not 0 <= self.max_swappiness <= 200:
            raise ValueError("linux.max_swappiness must be between 0 and 200")
        if self.min_swappiness > self.max_swappiness:
            raise ValueError("linux.min_swappiness cannot exceed linux.max_swappiness")


@dataclass(frozen=True)
class AppConfig:
    """The full ARPOO runtime configuration."""

    mode: str = "observe"
    interval_seconds: int = 30
    log_file: str = "~/.local/state/arpoo/events.jsonl"
    thresholds: PressureThresholds = PressureThresholds()
    linux: LinuxConfig = LinuxConfig()

    def validate(self) -> None:
        if self.mode not in {"observe", "manage"}:
            raise ValueError("mode must be either 'observe' or 'manage'")
        if self.interval_seconds < 5:
            raise ValueError("interval_seconds must be at least 5")
        self.thresholds.validate()
        self.linux.validate()


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name, {})
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be a JSON object")
    return value


def load_config(path: str | Path | None) -> AppConfig:
    """Load ARPOO JSON configuration, or return secure observe-mode defaults."""

    if path is None:
        config = AppConfig()
        config.validate()
        return config

    with Path(path).expanduser().open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        raise ValueError("configuration root must be a JSON object")

    thresholds = PressureThresholds(**_section(data, "thresholds"))
    linux = LinuxConfig(**_section(data, "linux"))
    config = AppConfig(
        mode=data.get("mode", "observe"),
        interval_seconds=data.get("interval_seconds", 30),
        log_file=data.get("log_file", "~/.local/state/arpoo/events.jsonl"),
        thresholds=thresholds,
        linux=linux,
    )
    config.validate()
    return config
