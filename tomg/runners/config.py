"""Runner config schema and loader."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(slots=True)
class RunConfig:
    num_games: int = 1
    seed: int | None = None
    output_dir: str | None = None
    log_level: str = "info"
    random_seat: bool = False
    text_mode: bool = False
    save_replay: bool = False


@dataclass(slots=True)
class EnvConfig:
    id: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentConfig:
    name: str
    type: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    player_id: int | None = None


@dataclass(slots=True)
class RunnerConfig:
    version: int
    run: RunConfig
    env: EnvConfig
    agents: list[AgentConfig]
    suites: list[dict[str, Any]] | None = None

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> RunnerConfig:
        run_raw = dict(raw.get("run", {}))
        env_raw = dict(raw.get("env", {}))
        env_params = dict(env_raw.get("params", {}))
        if "render_mode" not in env_params and "render_mode" in run_raw:
            env_params["render_mode"] = run_raw.pop("render_mode")
        if "render_mode" not in env_params and "render" in run_raw:
            render = bool(run_raw.pop("render"))
            env_params["render_mode"] = "text" if render else None
        if env_params:
            env_raw["params"] = env_params
        raw = dict(raw)
        raw["env"] = env_raw
        run = RunConfig(**run_raw)
        env = EnvConfig(**raw["env"])
        agents = [AgentConfig(**agent) for agent in raw.get("agents", [])]
        version = raw.get("version", 1)
        suites = raw.get("suites")
        return cls(
            version=version,
            run=run,
            env=env,
            agents=agents,
            suites=suites,
        )

    @classmethod
    def from_yaml(cls, path: str | Path) -> RunnerConfig:
        path = Path(path)
        with path.open("r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle) or {}
        return cls.from_dict(raw)

    def validate(self) -> None:
        if self.suites:
            raise ValueError("suites are reserved for future use and not supported yet")
        if "num_players" not in self.env.params:
            raise ValueError("env.params.num_players is required")
        num_players = int(self.env.params["num_players"])
        if len(self.agents) != num_players:
            raise ValueError(
                f"agents count ({len(self.agents)}) must match num_players ({num_players})"
            )
        for idx, agent in enumerate(self.agents):
            if not agent.type:
                raise ValueError(f"agents[{idx}] must define type")
