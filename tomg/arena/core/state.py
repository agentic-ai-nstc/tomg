"""Game state management for the Arena framework."""

from dataclasses import dataclass, field
from typing import Any

from tomg.arena.core.types import Message, MessageType


@dataclass
class GameState:
    """Base class for managing game state.

    This provides common functionality for tracking players, turns, phases,
    and message history. Games can extend this with game-specific state.

    Attributes:
        num_players: Total number of players in the game
        current_player: ID of the player whose turn it is
        phase: Current game phase (game-specific string)
        turn: Current turn number
        done: Whether the game has ended
        winners: List of winning player IDs (None if game not done)
        alive_players: Set of player IDs still in the game
        messages: Per-player message history (player_id -> messages)
        game_data: Game-specific state data
    """

    num_players: int
    current_player: int = 0
    phase: str = ""
    turn: int = 0
    done: bool = False
    winners: list[int] | None = None
    win_reason: str = ""

    # Player tracking
    alive_players: set[int] = field(default_factory=set)

    # Message history per player (each player sees different messages)
    messages: dict[int, list[Message]] = field(default_factory=dict)

    # Game-specific data (subclasses can use this or add their own fields)
    game_data: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Initialize player-related state."""
        if not self.alive_players:
            self.alive_players = set(range(self.num_players))
        if not self.messages:
            self.messages = {pid: [] for pid in range(self.num_players)}

    def add_message(
        self,
        content: str,
        msg_type: MessageType,
        from_player: int | None = None,
        to_players: int | list[int] | None = None,
        metadata: dict | None = None,
    ) -> Message:
        """Add a message to the game.

        Args:
            content: Message content
            msg_type: Type of message
            from_player: Sender player ID (None for system)
            to_players: Recipient(s) - int, list[int], or None for broadcast
            metadata: Optional additional data

        Returns:
            The created Message object
        """
        # Normalize to_players to frozenset or None
        if to_players is None:
            to_players_set = None
        elif isinstance(to_players, int):
            to_players_set = frozenset([to_players])
        else:
            to_players_set = frozenset(to_players)

        message = Message(
            type=msg_type,
            content=content,
            from_player=from_player,
            to_players=to_players_set,
            metadata=metadata,
        )

        if to_players_set is None:
            # Broadcast to all players
            for pid in range(self.num_players):
                self.messages[pid].append(message)
        else:
            # Private message to specific players
            for pid in to_players_set:
                if pid in self.messages:
                    self.messages[pid].append(message)

        return message

    def add_system_message(self, content: str, to_players: int | list[int] | None = None) -> Message:
        """Add a system message."""
        return self.add_message(content, MessageType.SYSTEM, to_players=to_players)

    def add_player_message(self, content: str, from_player: int, to_players: int | list[int] | None = None) -> Message:
        """Add a player message."""
        return self.add_message(content, MessageType.PLAYER, from_player=from_player, to_players=to_players)

    def get_messages(self, player_id: int) -> list[Message]:
        """Get all messages visible to a player."""
        return self.messages.get(player_id, [])

    def clear_messages(self, player_id: int | None = None) -> None:
        """Clear messages for a player or all players."""
        if player_id is None:
            for pid in self.messages:
                self.messages[pid] = []
        else:
            self.messages[player_id] = []

    def eliminate_player(self, player_id: int) -> None:
        """Remove a player from the game."""
        self.alive_players.discard(player_id)

    def is_alive(self, player_id: int) -> bool:
        """Check if a player is still in the game."""
        return player_id in self.alive_players

    def get_alive_players(self) -> list[int]:
        """Get sorted list of alive player IDs."""
        return sorted(self.alive_players)

    def set_winners(self, player_ids: list[int], reason: str = "") -> None:
        """Set the game winners and end the game."""
        self.winners = player_ids
        self.win_reason = reason
        self.done = True

    def next_turn(self) -> None:
        """Advance to the next turn."""
        self.turn += 1

    def set_current_player(self, player_id: int) -> None:
        """Set the current player."""
        if player_id not in range(self.num_players):
            raise ValueError(f"Invalid player_id: {player_id}")
        self.current_player = player_id
