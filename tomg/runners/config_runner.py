"""Runner implementation driven by a YAML config."""

from __future__ import annotations

import json
import logging
import random
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from tomg.arena import Agent, Env
from tomg.arena.wrappers.text import TextEnvWrapper
from tomg.registry import make_agent, make_env
from tomg.runners.base import BaseRunner, BatchResult, GameResult
from tomg.runners.config import RunnerConfig
from tomg.runners.recorders import GameRecorder


class ConfigRunner(BaseRunner):
    """Runner that builds env/agents from a RunnerConfig."""

    def __init__(self, config: RunnerConfig) -> None:
        config.validate()
        self.runner_config = config
        super().__init__({"num_players": config.env.params["num_players"], "seed": config.run.seed})
        self._rng = random.Random(config.run.seed)
        self._logger = logging.getLogger("tomg.runner")
        self._save_replay = config.run.save_replay
        self._output_dir = self._resolve_output_dir()
        self._recorder: GameRecorder | None = None
        self._agent_specs_by_seat: dict[int, Any] = {}
        self._record_games = False
        self._configure_logging()

    def _configure_logging(self) -> None:
        level = getattr(logging, self.runner_config.run.log_level.upper(), logging.INFO)
        logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(message)s", force=True)

    def create_env(self) -> Env:
        env = make_env(self.runner_config.env.id, **self.runner_config.env.params)
        if self.runner_config.run.text_mode:
            env = TextEnvWrapper(env)
        return env

    def create_agents(self, num_players: int) -> dict[int, Agent]:
        specs = sorted(self.runner_config.agents, key=lambda a: (a.player_id is None, a.player_id))
        agents = [make_agent(spec.type, game_id=self.runner_config.env.id, **spec.params) for spec in specs]
        if len(agents) != num_players:
            raise ValueError("agents count mismatch with num_players")
        if self.runner_config.run.random_seat:
            seats = list(range(num_players))
            self._rng.shuffle(seats)
            self._agent_specs_by_seat = dict(zip(seats, specs, strict=False))
            return dict(zip(seats, agents, strict=False))
        self._agent_specs_by_seat = dict(enumerate(specs))
        return dict(enumerate(agents))

    def on_game_start(self, env: Env, agents: dict[int, Agent]) -> None:
        self._logger.info("Game start with %s agents", len(agents))
        self._recorder = None
        if self._record_games and self._output_dir:
            self._recorder = GameRecorder(self._output_dir, self._current_game_id)
            self._recorder.start(
                {
                    "game_id": self._current_game_id,
                    "env_id": self.runner_config.env.id,
                    "env_params": self.runner_config.env.params,
                    "agents": [
                        {
                            "name": spec.name,
                            "type": spec.type,
                            "params": spec.params,
                            "player_id": player_id,
                        }
                        for player_id, spec in sorted(self._agent_specs_by_seat.items())
                    ],
                    "seed": self.runner_config.run.seed,
                    "start_time": self._current_game_start_time.isoformat(timespec="milliseconds"),
                }
            )
        self._render(env)

    def on_turn_start(self, env: Env, player_id: int, observation: Any, timestamp: datetime) -> None:
        self._logger.debug("Turn start, player=%s", player_id)
        self._logger.debug("Observation:\n%s", self._format_observation(observation))
        if self._recorder:
            if isinstance(observation, str):
                turn = env.get_turn()
                phase = env.get_phase()
            else:
                turn = observation.turn
                phase = self._payload_value(observation, "phase") or env.get_phase()
            self._recorder.record_turn_start(
                turn=turn,
                phase=phase,
                player_id=player_id,
                observation=observation,
                timestamp=timestamp,
            )

    def on_turn_end(
        self,
        env: Env,
        player_id: int,
        _observation: Any,
        action: Any,
        info: dict[str, Any],
        timestamp: datetime,
    ) -> None:
        self._logger.debug("Turn end, player=%s", player_id)
        self._logger.debug("Action: %s", action)
        if self._recorder:
            self._recorder.record_turn_end(action=action, info=info, timestamp=timestamp)
        self._render(env)

    def on_game_end(self, _env: Env, result: GameResult) -> None:
        self._logger.info(
            "Game result id=%s success=%s winners=%s turns=%s reason=%s",
            result.game_id,
            result.success,
            result.winners,
            result.total_turns,
            result.win_reason,
        )
        if self._recorder:
            self._recorder.finish(
                result=result,
                reward=self._build_reward(_env, result),
                end_time=datetime.now(),
            )
            self._recorder = None
        if not result.success and result.error:
            self._logger.error("Game error: %s (%s)", result.error, result.metadata.get("exception_type"))

    def _render(self, env: Env) -> None:
        rendered = env.render()
        if rendered:
            self._logger.info("Render:\n%s", rendered)

    def _format_observation(self, observation: Any) -> str:
        if isinstance(observation, str):
            return observation
        parts = [
            f"player_id={observation.player_id}",
            f"turn={observation.turn}",
            f"phase={self._payload_value(observation, 'phase')}",
            f"alive_players={self._payload_value(observation, 'alive_players')}",
            f"valid_actions={[cls.__name__ for cls in observation.valid_actions]}",
        ]
        messages = []
        for msg in observation.messages[-10:]:
            sender = f"Player {msg.from_player}" if msg.from_player is not None else "System"
            messages.append(f"[{sender}] {msg.content}")
        if messages:
            parts.append("messages:")
            parts.extend(messages)
        return "\n".join(parts)

    @staticmethod
    def _payload_value(observation: Any, key: str) -> Any:
        if observation.payload is None:
            return None
        if isinstance(observation.payload, dict):
            return observation.payload.get(key)
        return getattr(observation.payload, key, None)

    @staticmethod
    def _build_reward(env: Env, result: GameResult) -> dict[int, int] | None:
        if hasattr(env, "state") and hasattr(env.state, "final_scores") and env.state.final_scores:
            return {int(pid): int(score) for pid, score in env.state.final_scores.items()}
        num_players = getattr(env.state, "num_players", None) if hasattr(env, "state") else None
        if num_players is None:
            return None
        winners = set(result.winners or [])
        if not winners:
            return dict.fromkeys(range(num_players), 0)
        if len(winners) == num_players:
            return dict.fromkeys(range(num_players), 0)
        return {pid: 1 if pid in winners else -1 for pid in range(num_players)}

    def _result_to_json(self, result: GameResult) -> dict[str, Any]:
        return {
            "game_id": result.game_id,
            "success": result.success,
            "winners": result.winners,
            "win_reason": result.win_reason,
            "total_turns": result.total_turns,
            "duration_seconds": result.duration_seconds,
            "player_roles": result.player_roles,
            "error": result.error,
            "metadata": result.metadata,
        }

    def _resolve_output_dir(self) -> Path | None:
        if not self.runner_config.run.output_dir:
            return None
        return Path(self.runner_config.run.output_dir)

    def run_batch(self, num_games: int | None = None) -> BatchResult:
        num_games = num_games or self.runner_config.run.num_games
        base_output_dir = self._resolve_output_dir()
        batch_dir: Path | None = None
        if self._save_replay and num_games > 1 and base_output_dir:
            batch_dir = base_output_dir / f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        results_path = (batch_dir or base_output_dir) / "results.jsonl" if base_output_dir else None
        previous_output_dir = self._output_dir
        self._output_dir = batch_dir or base_output_dir
        previous_record_games = self._record_games
        self._record_games = bool(self._save_replay and base_output_dir)

        results: list[GameResult] = []
        start_time = datetime.now()
        self._logger.info("Batch start num_games=%s env_id=%s", num_games, self.runner_config.env.id)
        try:
            for _ in range(num_games):
                result = self.run()
                results.append(result)
                if results_path:
                    results_path.parent.mkdir(parents=True, exist_ok=True)
                    with results_path.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(self._result_to_json(result), ensure_ascii=False))
                        handle.write("\n")
        finally:
            self._output_dir = previous_output_dir
            self._record_games = previous_record_games
        end_time = datetime.now()
        successful = sum(1 for r in results if r.success)
        self._logger.info(
            "Batch end successful=%s/%s duration_seconds=%.2f",
            successful,
            num_games,
            (end_time - start_time).total_seconds(),
        )
        if batch_dir:
            batch_dir.mkdir(parents=True, exist_ok=True)
            batch_summary = {
                "batch_id": batch_dir.name,
                "total_games": num_games,
                "successful_games": successful,
                "start_time": start_time.isoformat(timespec="milliseconds"),
                "end_time": end_time.isoformat(timespec="milliseconds"),
                "duration_seconds": (end_time - start_time).total_seconds(),
            }
            config_payload = {
                "config": asdict(self.runner_config),
                "batch": batch_summary,
            }
            with (batch_dir / "config.json").open("w", encoding="utf-8") as handle:
                json.dump(config_payload, handle, ensure_ascii=False, indent=2)

        return BatchResult(
            total_games=num_games,
            successful_games=successful,
            results=results,
            start_time=start_time.isoformat(),
            end_time=end_time.isoformat(),
            duration_seconds=(end_time - start_time).total_seconds(),
        )
