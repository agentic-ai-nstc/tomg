"""Text interface defaults for Mafia."""

from __future__ import annotations

import re

from tomg.arena.core.types import (
    Action,
    ChatAction,
    InvestigateAction,
    MessageType,
    Observation,
    ProtectAction,
    SkipAction,
    VoteAction,
)


class SecretMafiaTextRenderer:
    """Default text renderer for Mafia."""

    def render(self, observation: Observation) -> str:
        role = observation.payload.role if observation.payload else None
        day_number = observation.payload.day_number if observation.payload else 0
        role_line = f"Role: {role}" if role else "Role: Unknown"
        phase = observation.payload.phase if observation.payload else None
        alive_players = observation.payload.alive_players if observation.payload else None

        messages = []
        for msg in observation.messages:
            sender = "SYSTEM" if msg.type == MessageType.SYSTEM else f"PLAYER {msg.from_player}"
            messages.append(f"[{sender}] {msg.content}")

        actions = ", ".join(a.__name__ for a in observation.valid_actions) or "None"
        prompt = observation.action_prompt or ""

        parts = [
            f"You are Player {observation.player_id}.",
            f"Phase: {phase} | Turn: {observation.turn} | Day: {day_number}",
            f"Alive players: {alive_players}",
            role_line,
            "",
            "Messages:",
            *messages,
            "",
            f"Valid actions: {actions}",
        ]
        if prompt:
            parts.append(f"Prompt: {prompt}")
        parts.append("Use formats like: VOTE <player_id>, PROTECT <player_id>, INVESTIGATE <player_id>, CHAT <message>, SKIP")
        return "\n".join(parts).strip()


class SecretMafiaActionParser:
    """Default text action parser for Mafia."""

    def parse(self, text: str, player_id: int, observation: Observation) -> Action:
        text = text.strip()
        if not text:
            raise ValueError("Empty action text")

        lowered = text.lower()

        if lowered in {"skip", "pass"}:
            return SkipAction(player_id=player_id)

        if lowered.startswith("vote"):
            target = _extract_int(text)
            if target is None:
                raise ValueError("VOTE requires a target player id")
            return VoteAction(player_id=player_id, target=target)

        if lowered.startswith("protect"):
            target = _extract_int(text)
            if target is None:
                raise ValueError("PROTECT requires a target player id")
            return ProtectAction(player_id=player_id, target=target)

        if lowered.startswith(("investigate", "check")):
            target = _extract_int(text)
            if target is None:
                raise ValueError("INVESTIGATE requires a target player id")
            return InvestigateAction(player_id=player_id, target=target)

        if lowered.startswith(("chat ", "say ", "message ")):
            message = text.split(" ", 1)[1].strip()
            if not message:
                raise ValueError("CHAT requires a message")
            return ChatAction(player_id=player_id, message=message)

        # If only chat is valid, treat any text as chat.
        if ChatAction in observation.valid_actions:
            return ChatAction(player_id=player_id, message=text)

        raise ValueError(f"Unrecognized action: {text}")


def _extract_int(text: str) -> int | None:
    match = re.search(r"\d+", text)
    if not match:
        return None
    return int(match.group(0))
