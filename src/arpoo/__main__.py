"""Command-line interface for ARPOO."""

from __future__ import annotations

import argparse
import json
import logging
import signal
import sys
import time
from pathlib import Path

from .config import AppConfig, load_config
from .orchestrator import append_event, run_once


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="arpoo",
        description="Augmented RAM Paging Orchestrator",
    )
    parser.add_argument("--config", type=Path, help="Path to a JSON configuration file.")
    parser.add_argument(
        "--once",
        action="store_true",
        help="Collect one snapshot, evaluate policy, and exit.",
    )
    parser.add_argument(
        "--mode",
        choices=("observe", "manage"),
        help="Override the configured mode. Observe is the secure default.",
    )
    parser.add_argument(
        "--print-json",
        action="store_true",
        help="Print each structured event to standard output.",
    )
    return parser.parse_args()


def _with_mode(config: AppConfig, mode: str | None) -> AppConfig:
    if mode is None:
        return config
    overridden = AppConfig(
        mode=mode,
        interval_seconds=config.interval_seconds,
        log_file=config.log_file,
        thresholds=config.thresholds,
        linux=config.linux,
    )
    overridden.validate()
    return overridden


def _emit(config: AppConfig, print_json: bool) -> None:
    event = run_once(config)
    append_event(event, config.log_file)
    payload = json.dumps(event.as_dict(), indent=2, sort_keys=True)
    if print_json:
        print(payload)
    else:
        print(
            f"ARPOO {event.decision.state}: {event.decision.reason} "
            f"Action result: {event.action_result.status}."
        )


def main() -> int:
    """Run one cycle or operate as a signal-aware service loop."""

    args = _arguments()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = _with_mode(load_config(args.config), args.mode)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        logging.error("Invalid configuration: %s", error)
        return 2

    if args.once:
        try:
            _emit(config, args.print_json)
            return 0
        except (OSError, RuntimeError, ValueError) as error:
            logging.error("ARPOO cycle failed: %s", error)
            return 1

    stopping = False

    def stop(_signal: int, _frame: object) -> None:
        nonlocal stopping
        stopping = True
        logging.info("Stopping ARPOO after the current sleep interval.")

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    logging.info("ARPOO started in %s mode with %ss interval.", config.mode, config.interval_seconds)
    while not stopping:
        try:
            _emit(config, args.print_json)
        except (OSError, RuntimeError, ValueError) as error:
            logging.exception("ARPOO cycle failed: %s", error)
        for _ in range(config.interval_seconds):
            if stopping:
                break
            time.sleep(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
