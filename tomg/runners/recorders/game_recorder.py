"""Game recorder for structured game.json outputs."""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from tomg.arena.core.types import Message
from tomg.runners.base import GameResult


class GameRecorder:
    """Record a single game's data into a game.json file."""

    def __init__(self, output_dir: Path, game_id: str) -> None:
        self._game_id = game_id
        self._output_dir = output_dir
        self._game_dir = output_dir
        self._game_path = output_dir / f"game_{game_id}.json"
        self._data: dict[str, Any] = {"meta": {}, "turns": [], "result": {}}

    def start(self, meta: dict[str, Any]) -> None:
        self._data["meta"] = meta

    def record_turn_start(
        self,
        *,
        turn: int,
        phase: str,
        player_id: int,
        observation: Any,
        timestamp: datetime,
    ) -> None:
        self._data["turns"].append(
            {
                "turn": turn,
                "phase": phase,
                "player_id": player_id,
                "observation": self._serialize_observation(observation),
                "action": None,
                "timestamp_observation": timestamp.isoformat(timespec="milliseconds"),
                "timestamp_action": None,
                "valid": None,
                "error": None,
            }
        )

    def record_turn_end(
        self,
        *,
        action: Any,
        info: dict[str, Any],
        timestamp: datetime,
    ) -> None:
        if not self._data["turns"]:
            return
        entry = self._data["turns"][-1]
        entry["action"] = self._serialize_action(action)
        entry["timestamp_action"] = timestamp.isoformat(timespec="milliseconds")
        if info:
            entry["valid"] = info.get("valid")
            entry["error"] = info.get("error")

    def finish(
        self,
        *,
        result: GameResult,
        reward: dict[int, int] | None,
        end_time: datetime,
    ) -> None:
        self._data["result"] = {
            "success": result.success,
            "winners": result.winners,
            "win_reason": result.win_reason,
            "reward": reward,
            "error_msg": result.error,
            "exception_type": result.metadata.get("exception_type"),
        }
        self._data["meta"]["end_time"] = end_time.isoformat(timespec="milliseconds")
        self._data["meta"]["duration_seconds"] = result.duration_seconds
        self._write()

    def _write(self) -> None:
        self._game_dir.mkdir(parents=True, exist_ok=True)
        path = self._game_path
        if path.exists():
            stem = path.stem
            suffix = path.suffix
            idx = 1
            while True:
                candidate = path.with_name(f"{stem}_{idx}{suffix}")
                if not candidate.exists():
                    path = candidate
                    break
                idx += 1
        with path.open("w", encoding="utf-8") as handle:
            json.dump(self._data, handle, ensure_ascii=False, indent=2)

    @staticmethod
    def _normalize(value: Any) -> Any:
        if is_dataclass(value):
            return {k: GameRecorder._normalize(v) for k, v in asdict(value).items()}
        if isinstance(value, Enum):
            if isinstance(value.value, (str, int, float, bool)):
                return value.value
            return value.name
        if isinstance(value, dict):
            return {str(k): GameRecorder._normalize(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [GameRecorder._normalize(v) for v in value]
        if isinstance(value, set):
            return [GameRecorder._normalize(v) for v in sorted(value)]
        return value

    @staticmethod
    def _serialize_message(message: Message) -> dict[str, Any]:
        return {
            "type": message.type.name,
            "content": message.content,
            "from_player": message.from_player,
            "to_players": sorted(message.to_players) if message.to_players is not None else None,
            "metadata": message.metadata,
        }

    @classmethod
    def _serialize_observation(cls, observation: Any) -> dict[str, Any]:
        if isinstance(observation, str):
            return {"text": observation}
        messages = [cls._serialize_message(msg) for msg in observation.messages]
        valid_actions = [action.__name__ for action in observation.valid_actions]
        payload = cls._normalize(observation.payload) if observation.payload is not None else None
        payload_dict = payload if isinstance(payload, dict) else {}
        phase = payload_dict.get("phase")
        alive_players = payload_dict.get("alive_players")
        return {
            "player_id": observation.player_id,
            "messages": messages,
            "valid_actions": valid_actions,
            "turn": observation.turn,
            "payload": payload,
            "phase": phase,
            "alive_players": alive_players,
        }

    @classmethod
    def _serialize_action(cls, action: Any) -> dict[str, Any]:
        if action is None:
            return {"type": None, "payload": None}
        if is_dataclass(action):
            payload = cls._normalize(asdict(action))
        elif hasattr(action, "__dict__"):
            payload = cls._normalize(vars(action))
        else:
            payload = cls._normalize(action)
        return {"type": action.__class__.__name__, "payload": payload}
