"""Runners module for executing games with configurable agents."""

from tomg.runners.base import BaseRunner, GameResult
from tomg.runners.config import RunnerConfig
from tomg.runners.config_runner import ConfigRunner

__all__ = [
    "BaseRunner",
    "ConfigRunner",
    "GameResult",
    "RunnerConfig",
]
