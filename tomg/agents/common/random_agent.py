"""Random agent for baseline testing."""

import random

from tomg.arena.core.types import (
    AcceptAction,
    Action,
    ChatAction,
    DealAction,
    InvestigateAction,
    Observation,
    ProtectAction,
    RejectAction,
    SkipAction,
    VoteAction,
    WalkAwayAction,
)


class RandomAgent:
    """An agent that takes random valid actions."""

    def __init__(self, seed: int | None = None):
        self.rng = random.Random(seed)

    def __call__(self, observation: Observation) -> Action:
        """Take a random valid action."""
        if not observation.valid_actions:
            return SkipAction(player_id=observation.player_id)

        action_cls = self.rng.choice(observation.valid_actions)

        # For actions that need a target, pick a random alive player (not self)
        if action_cls in (VoteAction, ProtectAction, InvestigateAction):
            alive_players = _get_payload_value(observation, "alive_players") or []
            valid_targets = [p for p in alive_players if p != observation.player_id]
            if valid_targets:
                target = self.rng.choice(valid_targets)
            else:
                # No valid targets, skip instead
                return SkipAction(player_id=observation.player_id)
            if action_cls is VoteAction:
                return VoteAction(player_id=observation.player_id, target=target)
            if action_cls is ProtectAction:
                return ProtectAction(player_id=observation.player_id, target=target)
            return InvestigateAction(player_id=observation.player_id, target=target)

        # For chat, generate a placeholder message
        if action_cls is ChatAction:
            message = f"Random message from player {observation.player_id}"
            return ChatAction(player_id=observation.player_id, message=message)

        if action_cls is DealAction:
            priorities = _get_payload_value(observation, "priorities") or {}
            allocation = {}
            if priorities:
                for key in priorities:
                    allocation[key] = self.rng.randint(0, 3)
            else:
                allocation = {"Food": 0, "Water": 0, "Firewood": 0}
            return DealAction(player_id=observation.player_id, allocation=allocation)

        if action_cls is AcceptAction:
            return AcceptAction(player_id=observation.player_id)
        if action_cls is RejectAction:
            return RejectAction(player_id=observation.player_id)
        if action_cls is WalkAwayAction:
            return WalkAwayAction(player_id=observation.player_id)

        return SkipAction(player_id=observation.player_id)


def _get_payload_value(observation: Observation, key: str):
    if observation.payload is None:
        return None
    if isinstance(observation.payload, dict):
        return observation.payload.get(key)
    return getattr(observation.payload, key, None)
