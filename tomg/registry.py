"""Registry for game environments and agents."""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

EnvCreator = Callable[..., Any]
AgentCreator = Callable[..., Any]


@dataclass(frozen=True)
class EnvSpec:
    id: str
    entry_point: EnvCreator | str
    kwargs: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AgentSpec:
    id: str
    entry_point: AgentCreator | str
    supported_games: set[str] | None = None
    kwargs: dict[str, Any] = field(default_factory=dict)


ENV_REGISTRY: dict[str, EnvSpec] = {}
AGENT_REGISTRY: dict[str, AgentSpec] = {}
_STATE: dict[str, bool] = {"loaded": False}


def load_all() -> None:
    if _STATE["loaded"]:
        return

    importlib.import_module("tomg.agents")
    importlib.import_module("tomg.arena.games")

    _STATE["loaded"] = True


def _load_entry_point(entry_point: str) -> Callable[..., Any]:
    module_name, attr_name = entry_point.split(":")
    module = importlib.import_module(module_name)
    return getattr(module, attr_name)


def register_env(env_id: str, entry_point: EnvCreator | str, kwargs: dict[str, Any] | None = None) -> None:
    if env_id in ENV_REGISTRY:
        raise ValueError(f"Duplicate env id: {env_id}")
    ENV_REGISTRY[env_id] = EnvSpec(id=env_id, entry_point=entry_point, kwargs=kwargs or {})


def register_agent(
    agent_id: str,
    entry_point: AgentCreator | str,
    *,
    supported_games: set[str] | None = None,
    kwargs: dict[str, Any] | None = None,
) -> None:
    if agent_id in AGENT_REGISTRY:
        raise ValueError(f"Duplicate agent id: {agent_id}")
    AGENT_REGISTRY[agent_id] = AgentSpec(
        id=agent_id,
        entry_point=entry_point,
        supported_games=supported_games,
        kwargs=kwargs or {},
    )


def spec_env(env_id: str) -> EnvSpec:
    return ENV_REGISTRY[env_id]


def spec_agent(agent_id: str) -> AgentSpec:
    return AGENT_REGISTRY[agent_id]


def make_env(env_id: str | EnvSpec, **kwargs: Any) -> Any:
    env_spec = env_id if isinstance(env_id, EnvSpec) else ENV_REGISTRY.get(env_id)
    if env_spec is None:
        if isinstance(env_id, str) and ":" in env_id:
            module_name, real_id = env_id.split(":", 1)
            importlib.import_module(module_name)
            env_spec = ENV_REGISTRY.get(real_id)
        if env_spec is None:
            raise ValueError(f"Unknown env id: {env_id}")
    entry_point = env_spec.entry_point
    env_cls = entry_point if callable(entry_point) else _load_entry_point(entry_point)
    params = {**env_spec.kwargs, **kwargs}
    return env_cls(**params)


def make_agent(agent_id: str | AgentSpec, *, game_id: str | None = None, **kwargs: Any) -> Any:
    agent_spec = agent_id if isinstance(agent_id, AgentSpec) else AGENT_REGISTRY.get(agent_id)
    if agent_spec is None:
        if isinstance(agent_id, str) and ":" in agent_id:
            module_name, real_id = agent_id.split(":", 1)
            importlib.import_module(module_name)
            agent_spec = AGENT_REGISTRY.get(real_id)
        if agent_spec is None:
            raise ValueError(f"Unknown agent id: {agent_id}")
    if game_id and agent_spec.supported_games is not None and game_id not in agent_spec.supported_games:
        raise ValueError(f"Agent {agent_spec.id} does not support game {game_id}")
    entry_point = agent_spec.entry_point
    agent_cls = entry_point if callable(entry_point) else _load_entry_point(entry_point)
    params = {**agent_spec.kwargs, **kwargs}
    return agent_cls(**params)


def pprint_registry() -> str:
    envs = ", ".join(sorted(ENV_REGISTRY.keys()))
    agents = ", ".join(sorted(AGENT_REGISTRY.keys()))
    return f"envs=[{envs}]\nagents=[{agents}]"
