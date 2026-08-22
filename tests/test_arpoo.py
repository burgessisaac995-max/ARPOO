from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from arpoo.config import LinuxConfig
from arpoo.models import MemorySnapshot, PressureState, PressureThresholds, decide
from arpoo.platforms.linux import collect_snapshot, set_swappiness


class PolicyTests(unittest.TestCase):
    def _snapshot(
        self,
        available_physical: int,
        available_commit: int,
        platform: str = "linux",
        overcommit_mode: int | None = None,
    ) -> MemorySnapshot:
        return MemorySnapshot(
            platform=platform,
            total_physical_bytes=100,
            available_physical_bytes=available_physical,
            total_commit_bytes=100,
            available_commit_bytes=available_commit,
            overcommit_mode=overcommit_mode,
        )

    def test_healthy_memory_stays_unchanged(self) -> None:
        decision = decide(self._snapshot(60, 60), PressureThresholds())
        self.assertEqual(decision.state, PressureState.HEALTHY)
        self.assertEqual(decision.action, "preserve")

    def test_elevated_memory_requests_conservation(self) -> None:
        decision = decide(self._snapshot(20, 60), PressureThresholds())
        self.assertEqual(decision.state, PressureState.ELEVATED)
        self.assertEqual(decision.target_swappiness, 60)

    def test_critical_commit_headroom_requests_relief(self) -> None:
        decision = decide(self._snapshot(80, 5, platform="windows"), PressureThresholds())
        self.assertEqual(decision.state, PressureState.CRITICAL)
        self.assertEqual(decision.target_swappiness, None)

    def test_linux_heuristic_overcommit_does_not_create_false_pressure(self) -> None:
        decision = decide(self._snapshot(80, 5, overcommit_mode=0), PressureThresholds())
        self.assertEqual(decision.state, PressureState.HEALTHY)

    def test_linux_strict_overcommit_uses_commit_headroom(self) -> None:
        decision = decide(self._snapshot(80, 5, overcommit_mode=2), PressureThresholds())
        self.assertEqual(decision.state, PressureState.CRITICAL)


class LinuxAdapterTests(unittest.TestCase):
    def test_collect_snapshot_reads_proc_style_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            meminfo = root / "meminfo"
            loadavg = root / "loadavg"
            swappiness = root / "swappiness"
            overcommit = root / "overcommit_memory"
            meminfo.write_text(
                "MemTotal:       1000 kB\n"
                "MemAvailable:    250 kB\n"
                "SwapTotal:       500 kB\n"
                "SwapFree:        400 kB\n"
                "CommitLimit:    1400 kB\n"
                "Committed_AS:   1000 kB\n",
                encoding="utf-8",
            )
            loadavg.write_text("1.25 1.00 0.75 2/100 123\n", encoding="utf-8")
            swappiness.write_text("60\n", encoding="utf-8")
            overcommit.write_text("2\n", encoding="utf-8")

            snapshot = collect_snapshot(meminfo, loadavg, swappiness, overcommit)
            self.assertEqual(snapshot.total_physical_bytes, 1000 * 1024)
            self.assertEqual(snapshot.available_commit_bytes, 400 * 1024)
            self.assertEqual(snapshot.load_average_1m, 1.25)
            self.assertEqual(snapshot.current_swappiness, 60)
            self.assertEqual(snapshot.overcommit_mode, 2)

    def test_swappiness_write_is_blocked_without_explicit_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "swappiness"
            path.write_text("60\n", encoding="utf-8")
            result = set_swappiness(80, LinuxConfig(), path, effective_uid=0)
            self.assertEqual(result.status, "blocked")
            self.assertEqual(path.read_text(encoding="utf-8"), "60\n")

    def test_swappiness_write_requires_root(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "swappiness"
            path.write_text("60\n", encoding="utf-8")
            config = LinuxConfig(allow_swappiness_write=True)
            result = set_swappiness(80, config, path, effective_uid=1000)
            self.assertEqual(result.status, "blocked")
            self.assertEqual(path.read_text(encoding="utf-8"), "60\n")


if __name__ == "__main__":
    unittest.main()
