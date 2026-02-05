"""Environment abstraction for the Arena framework."""

from abc import ABC, abstractmethod
from typing import Any

from tomg.arena.core.state import GameState
from tomg.arena.core.types import Action, ActionClass, Observation


class Env(ABC):
    """Abstract base class for game environments.

    This defines the interface that all game environments must implement.
    It follows a similar pattern to OpenAI Gym but adapted for multi-agent
    text-based games with structured actions.

    Subclasses should:
    1. Initialize game-specific state in reset()
    2. Implement game logic in step()
    3. Define what each player can see in get_player_observation()
    4. Define valid action classes per phase in get_valid_actions()
    """

    state: GameState

    @abstractmethod
    def reset(self, seed: int | None = None) -> None:
        """Reset the environment to initial state.

        Args:
            seed: Optional random seed for reproducibility
        """

    @abstractmethod
    def step(self, action: Action) -> tuple[bool, dict[str, Any]]:
        """Execute an action and advance the game state.

        Args:
            action: The action to execute

        Returns:
            Tuple of (done, info) where:
            - done: Whether the game has ended
            - info: Additional information about the step
        """

    def get_observation(self) -> tuple[int, Observation]:
        """Get the current observation for the active player.

        Returns:
            Tuple of (player_id, observation)
        """
        player_id = self.get_current_player()
        return player_id, self.get_player_observation(player_id)

    @abstractmethod
    def get_player_observation(self, player_id: int) -> Observation:
        """Get the current observation for a specific player.

        Args:
            player_id: The player to get observation for

        Returns:
            Observation containing visible state for this player
        """

    @abstractmethod
    def get_valid_actions(self, player_id: int) -> list[ActionClass]:
        """Get valid action classes for a player in current state.

        Args:
            player_id: The player to check

        Returns:
            List of action classes the player can currently take
        """

    def get_current_player(self) -> int:
        """Get the ID of the player whose turn it is."""
        return self.state.current_player

    def is_done(self) -> bool:
        """Check if the game has ended."""
        return self.state.done

    def get_winners(self) -> list[int] | None:
        """Get the winning player IDs, or None if game not done."""
        return self.state.winners

    def get_alive_players(self) -> list[int]:
        """Get list of players still in the game."""
        return self.state.get_alive_players()

    def get_phase(self) -> str:
        """Get the current game phase."""
        return self.state.phase

    def get_turn(self) -> int:
        """Get the current turn number."""
        return self.state.turn

    @abstractmethod
    def render(self) -> str | None:
        """Render a human-facing view of the environment."""

    def close(self) -> dict[str, Any]:
        """Clean up and return final game info.

        Returns:
            Dictionary containing final game state, winners, etc.
        """
        return {
            "winners": self.state.winners,
            "win_reason": self.state.win_reason,
            "total_turns": self.state.turn,
            "final_alive": self.state.get_alive_players(),
        }
