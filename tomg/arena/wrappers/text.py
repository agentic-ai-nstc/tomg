"""Text interface wrapper for Arena environments.

This module provides a wrapper that adds text rendering and parsing capabilities
to any Arena environment, enabling LLM agents to interact via natural language.
"""

from typing import Any, Protocol, runtime_checkable

from tomg.arena.core.env import Env
from tomg.arena.core.types import Action, Observation


@runtime_checkable
class TextRenderer(Protocol):
    """Protocol for rendering Observations to text.

    Implementations should convert structured game state into
    natural language prompts suitable for LLM agents.

    Example:
        class SecretMafiaTextRenderer:
            def render(self, observation: Observation) -> str:
                return f"You are Player {observation.player_id}..."
    """

    def render(self, observation: Observation) -> str:
        """Convert an Observation to a text prompt.

        Args:
            observation: The structured observation to render

        Returns:
            A text prompt suitable for an LLM agent
        """
        ...


@runtime_checkable
class ActionParser(Protocol):
    """Protocol for parsing text responses into Actions.

    Implementations should extract structured actions from
    natural language responses produced by LLM agents.

    Example:
        class SecretMafiaActionParser:
            def parse(self, text: str, player_id: int, observation: Observation) -> Action:
                # Parse "I vote for Player 3" -> VoteAction(player_id=..., target=3)
                ...
    """

    def parse(self, text: str, player_id: int, observation: Observation) -> Action:
        """Parse a text response into a structured Action.

        Args:
            text: The text response from an agent
            player_id: The player taking the action
            observation: Current observation (for context and validation)

        Returns:
            A structured Action

        Raises:
            ValueError: If the text cannot be parsed into a valid action
        """
        ...


class TextEnvWrapper:
    """Wrapper that adds a text interface to an Arena environment.

    This wrapper follows the Gym wrapper style by overriding
    get_observation() and step() to operate on text, while still
    exposing the underlying structured environment via `unwrapped`.

    The wrapper exposes the renderer and parser so that agents
    can use them directly if needed.

    Example:
        env = SecretMafia()
        wrapper = TextEnvWrapper(env)  # uses game defaults

        # Text interface uses the standard API
        wrapper.reset()
        player_id, text_obs = wrapper.get_observation()

        # Additional helpers
        prompt = wrapper.render_observation(player_id=0)
        wrapper.step("I vote for Player 3")

    Attributes:
        env: The wrapped environment (structured)
        renderer: TextRenderer for converting observations to text
        parser: ActionParser for converting text to actions
    """

    def __init__(
        self,
        env: Env,
        renderer: TextRenderer | None = None,
        parser: ActionParser | None = None,
    ) -> None:
        """Initialize the wrapper.

        Args:
            env: The environment to wrap
            renderer: Renderer for converting observations to text
            parser: Parser for converting text responses to actions
        """
        self.env = env

        if renderer is None or parser is None:
            default_renderer, default_parser = self._resolve_defaults(env)
            renderer = renderer or default_renderer
            parser = parser or default_parser

        if renderer is None or parser is None:
            raise ValueError("TextEnvWrapper requires a renderer and parser (or game defaults).")

        self.renderer = renderer
        self.parser = parser
        self.render_mode = getattr(env, "render_mode", None)

    @staticmethod
    def _resolve_defaults(env: Env) -> tuple[TextRenderer | None, ActionParser | None]:
        if hasattr(env, "get_text_interface"):
            renderer, parser = env.get_text_interface()
            return renderer, parser
        if hasattr(env, "text_renderer") and hasattr(env, "text_parser"):
            return env.text_renderer, env.text_parser
        return None, None

    # -------------------------------------------------------------------------
    # Proxied Env methods
    # -------------------------------------------------------------------------

    def reset(self, seed: int | None = None) -> None:
        """Reset the environment to initial state."""
        return self.env.reset(seed)

    def render(self) -> str | None:
        """Render the current observation as text."""
        mode = self.render_mode
        if mode is None or mode == "none":
            return None
        if mode not in ("text", "human"):
            raise ValueError(f"Unsupported render mode: {mode}")
        player_id = self.env.get_current_player()
        return self.render_observation(player_id)

    def step(self, action: str) -> tuple[bool, dict[str, Any]]:
        """Parse a text action and advance the game state."""
        player_id = self.env.get_current_player()
        # Parsers should prefer observation.payload when present.
        observation = self.env.get_player_observation(player_id)
        parsed = self.parser.parse(action, player_id, observation)
        return self.env.step(parsed)

    def get_observation(self) -> tuple[int, str]:
        """Get the current observation for the active player as text."""
        player_id, observation = self.env.get_observation()
        return player_id, self.renderer.render(observation)

    def get_valid_actions(self, player_id: int) -> list:
        """Get valid action types for a player in current state."""
        return self.env.get_valid_actions(player_id)

    def get_current_player(self) -> int:
        """Get the ID of the player whose turn it is."""
        return self.env.get_current_player()

    def is_done(self) -> bool:
        """Check if the game has ended."""
        return self.env.is_done()

    def get_winners(self) -> list[int] | None:
        """Get the winning player IDs, or None if game not done."""
        return self.env.get_winners()

    def get_alive_players(self) -> list[int]:
        """Get list of players still in the game."""
        return self.env.get_alive_players()

    def get_phase(self) -> str:
        """Get the current game phase."""
        return self.env.get_phase()

    def get_turn(self) -> int:
        """Get the current turn number."""
        return self.env.get_turn()

    def close(self) -> dict[str, Any]:
        """Clean up and return final game info."""
        return self.env.close()

    @property
    def state(self):
        """Access the underlying game state."""
        return self.env.state

    @property
    def unwrapped(self) -> Env:
        """Access the underlying structured environment."""
        return self.env

    # -------------------------------------------------------------------------
    # Text interface methods
    # -------------------------------------------------------------------------

    def render_observation(self, player_id: int) -> str:
        """Render the current observation for a player as text.

        Renderers should prefer observation.payload when present.
        """
        observation = self.env.get_player_observation(player_id)
        return self.renderer.render(observation)

    def parse_action(self, text: str, player_id: int) -> Action:
        """Parse a text response into an Action.

        Args:
            text: The text response from an agent
            player_id: The player taking the action

        Returns:
            A structured Action

        Raises:
            ValueError: If the text cannot be parsed into a valid action
        """
        observation = self.env.get_player_observation(player_id)
        return self.parser.parse(text, player_id, observation)

    def step_with_text(self, text: str, player_id: int) -> tuple[bool, dict[str, Any]]:
        """Parse text and execute as an action in one call."""
        action = self.parse_action(text, player_id)
        return self.env.step(action)
