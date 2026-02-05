"""Human agent for interactive play."""

from collections.abc import Callable

from tomg.arena.core.types import (
    Action,
    ChatAction,
    InvestigateAction,
    Observation,
    ProtectAction,
    SkipAction,
    VoteAction,
)

RenderFn = Callable[[Observation], str]


class HumanAgent:
    """Human agent that supports text or structured observations."""

    def __init__(self, name: str = "Human", render: RenderFn | None = None):
        self.name = name
        self.render = render

    def __call__(self, observation: Observation | str) -> Action | str:
        """Display observation and prompt for action."""
        if isinstance(observation, str):
            return self._handle_text(observation)
        return self._handle_structured(observation)

    def _handle_text(self, observation: str) -> str:
        print("\n\n+++ +++ +++")
        return input(f"Current observations: {observation}\nPlease enter the action: ")

    def _handle_structured(self, observation: Observation) -> Action:
        if self.render is not None:
            rendered = self.render(observation)
            print(rendered)
        else:
            self._print_default(observation)

        action_str = input("> ").strip()
        return self._parse_action(action_str, observation.player_id)

    def _print_default(self, observation: Observation) -> None:
        print(f"\n{'=' * 50}")
        print(f"{self.name} (Player {observation.player_id})")
        phase = _get_payload_value(observation, "phase")
        alive_players = _get_payload_value(observation, "alive_players")
        print(f"Phase: {phase} | Turn: {observation.turn}")
        print(f"Alive players: {alive_players}")
        print("=" * 50)

        print("\nMessages:")
        for msg in observation.messages:
            prefix = f"[Player {msg.from_player}]" if msg.from_player is not None else "[System]"
            print(f"  {prefix} {msg.content}")

        print(f"\nValid actions: {[a.__name__ for a in observation.valid_actions]}")
        print("\nEnter action:")
        print("  - chat <message>")
        print("  - vote <player_id>")
        print("  - protect <player_id>")
        print("  - investigate <player_id>")
        print("  - skip")

    def _parse_action(self, action_str: str, player_id: int) -> Action:
        if not action_str:
            return SkipAction(player_id=player_id)

        parts = action_str.split(maxsplit=1)
        action_name = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else None

        if action_name == "chat" and arg:
            return ChatAction(player_id=player_id, message=arg)
        if action_name == "vote" and arg and arg.isdigit():
            return VoteAction(player_id=player_id, target=int(arg))
        if action_name == "protect" and arg and arg.isdigit():
            return ProtectAction(player_id=player_id, target=int(arg))
        if action_name == "investigate" and arg and arg.isdigit():
            return InvestigateAction(player_id=player_id, target=int(arg))
        if action_name == "skip":
            return SkipAction(player_id=player_id)
        print(f"Invalid action: {action_str}, defaulting to skip")
        return SkipAction(player_id=player_id)


def _get_payload_value(observation: Observation, key: str):
    if observation.payload is None:
        return None
    if isinstance(observation.payload, dict):
        return observation.payload.get(key)
    return getattr(observation.payload, key, None)
