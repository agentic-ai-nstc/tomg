"""Text interface defaults for CaSiNo."""

from __future__ import annotations

import json

from tomg.arena.core.types import (
    AcceptAction,
    Action,
    ChatAction,
    DealAction,
    MessageType,
    Observation,
    RejectAction,
    WalkAwayAction,
)
from tomg.arena.games.CaSiNo.state import Resource

CASINO_SYSTEM_PROMPT = """You are a skilled negotiator in a camping supplies negotiation game.

Game Context:
- You and your opponent are camping neighbors dividing extra supplies
- There are 3 units each of: Food, Water, and Firewood
- Each player values items differently (High/Medium/Low priority)
- Your goal is to maximize your score through negotiation

Available Actions:
1. [Deal: Food(X) Water(Y) Firewood(Z)] - Propose an allocation (X+Y+Z must equal the total for each resource)
2. [Accept] - Accept the opponent's pending deal
3. [Reject] - Reject the opponent's pending deal
4. [Walk-Away] - Exit negotiation (both players get 5 points)
5. Free text - Chat and negotiate with your opponent

Strategy Tips:
- Start by understanding your priorities from the observation
- Engage in dialogue to learn what your opponent values
- Propose deals that give you high-value items while offering them items you value less
- Be willing to compromise to reach a mutually beneficial agreement
- Watch for pending deals and respond appropriately

IMPORTANT: Your response should be ONLY the action you want to take. Do not include explanations or reasoning in your response."""


class CaSiNoTextRenderer:
    """Default text renderer for CaSiNo."""

    def render(self, observation: Observation) -> str:
        messages = []
        for msg in observation.messages:
            if msg.type == MessageType.SYSTEM:
                sender = "SYSTEM"
                content = msg.content
            else:
                sender = f"PLAYER {msg.from_player}"
                content = msg.content
            messages.append(f"[{sender}] {content}")

        action_formats: dict[type[Action], str] = {
            ChatAction: "CHAT <message>",
            DealAction: "DEAL Food=1 Water=1 Firewood=1",
            AcceptAction: "ACCEPT",
            RejectAction: "REJECT",
            WalkAwayAction: "WALK_AWAY",
        }
        formats = [action_formats[action] for action in observation.valid_actions if action in action_formats]
        actions_line = ", ".join(formats) if formats else "None"

        parts = [
            *messages,
            f"Valid actions (use these formats; choose exactly one): {actions_line}",
        ]
        return "\n".join(parts).strip()


class CaSiNoActionParser:
    """Default text action parser for CaSiNo."""

    def parse(self, text: str, player_id: int, observation: Observation) -> Action:
        text = text.strip()
        if not text:
            raise ValueError("Empty action text")

        lowered = text.lower()

        if lowered.startswith("accept"):
            return AcceptAction(player_id=player_id)
        if lowered.startswith("reject"):
            return RejectAction(player_id=player_id)
        if lowered.startswith("walk"):
            return WalkAwayAction(player_id=player_id)

        if lowered.startswith("deal"):
            allocation_text = text.split(" ", 1)[1].strip() if " " in text else ""
            allocation = _parse_allocation(allocation_text)
            return DealAction(player_id=player_id, allocation=allocation)

        if lowered.startswith(("chat ", "say ", "message ")):
            message = text.split(" ", 1)[1].strip()
            if not message:
                raise ValueError("CHAT requires a message")
            return ChatAction(player_id=player_id, message=message)

        if ChatAction in observation.valid_actions:
            return ChatAction(player_id=player_id, message=text)

        raise ValueError(f"Unrecognized action: {text}")


def _parse_allocation(text: str) -> dict[str, int]:
    if not text:
        raise ValueError("DEAL requires an allocation")

    allocation: dict[str, int] = {}

    if text.startswith("{") and text.endswith("}"):
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("DEAL allocation must be a JSON object")
        allocation = {str(k): int(v) for k, v in data.items()}
    else:
        items = [token for token in text.replace(",", " ").split() if token]
        for item in items:
            if "=" in item:
                key, value = item.split("=", 1)
            elif ":" in item:
                key, value = item.split(":", 1)
            else:
                raise ValueError("DEAL allocation items must be key=value")
            allocation[key.strip()] = int(value.strip())

    normalized: dict[str, int] = {}
    for resource in Resource:
        matched_key = None
        for key in allocation:
            if key.lower() == resource.value.lower():
                matched_key = key
                break
        if matched_key is None:
            raise ValueError(f"Missing resource: {resource.value}")
        normalized[resource.value] = allocation[matched_key]

    return normalized
