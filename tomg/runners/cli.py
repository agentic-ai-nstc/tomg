"""CLI for running games from a YAML config."""

from __future__ import annotations

import argparse

from dotenv import load_dotenv

from tomg.registry import load_all
from tomg.runners.config import RunnerConfig
from tomg.runners.config_runner import ConfigRunner


def main() -> int:
    load_dotenv()
    load_all()
    parser = argparse.ArgumentParser(description="Run games from a YAML config.")
    parser.add_argument("--config", required=False, help="Path to runner YAML config")
    parser.add_argument(
        "--list",
        action="store_true",
        help="List registered environments and agents, then exit",
    )
    args = parser.parse_args()

    if args.list:
        from tomg.registry import pprint_registry

        print(pprint_registry())
        return 0

    if not args.config:
        parser.error("the following arguments are required: --config (unless --list is used)")

    config = RunnerConfig.from_yaml(args.config)
    runner = ConfigRunner(config)
    runner.run_batch()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
