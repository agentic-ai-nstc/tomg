"""Core data types for the Arena framework.

This module defines structured types for messages, actions, and observations
that provide clear separation between system and player content.
"""

from dataclasses import dataclass, field
from enum import Enum, auto


class MessageType(Enum):
    """Type of message in the game."""

    SYSTEM = auto()  # System messages (rules, events, results). Use to_player for private.
    PLAYER = auto()  # Player speech during discussion


ActionClass = (
    type["ChatAction"]
    | type["SkipAction"]
    | type["VoteAction"]
    | type["ProtectAction"]
    | type["InvestigateAction"]
    | type["DealAction"]
    | type["AcceptAction"]
    | type["RejectAction"]
    | type["WalkAwayAction"]
    | type["CustomAction"]
)


@dataclass(frozen=True, slots=True)
class Message:
    """A structured message in the game.

    This provides clear separation between system and player messages,
    eliminating ambiguity about message sources.

    Attributes:
        type: The type of message (SYSTEM or PLAYER)
        content: The message content
        from_player: Player ID who sent this (None for system messages)
        to_players: Target player IDs (None for broadcast to all)
        metadata: Optional additional data (e.g., phase info, timestamp)
    """

    type: MessageType
    content: str
    from_player: int | None = None
    to_players: frozenset[int] | None = None  # None = broadcast to all
    metadata: dict | None = None

    def is_from_system(self) -> bool:
        """Check if this message is from the system."""
        return self.from_player is None

    def is_broadcast(self) -> bool:
        """Check if this message is broadcast to all players."""
        return self.to_players is None

    def is_private(self) -> bool:
        """Check if this message is private (sent to specific players)."""
        return self.to_players is not None

    def is_visible_to(self, player_id: int) -> bool:
        """Check if this message is visible to a specific player."""
        if self.to_players is None:
            return True  # Broadcast
        return player_id in self.to_players


@dataclass(frozen=True, slots=True)
class ChatAction:
    """Send a chat message."""

    player_id: int
    message: str


@dataclass(frozen=True, slots=True)
class SkipAction:
    """Skip/pass the turn."""

    player_id: int


@dataclass(frozen=True, slots=True)
class VoteAction:
    """Vote for a player."""

    player_id: int
    target: int


@dataclass(frozen=True, slots=True)
class ProtectAction:
    """Protect a player."""

    player_id: int
    target: int


@dataclass(frozen=True, slots=True)
class InvestigateAction:
    """Investigate a player."""

    player_id: int
    target: int


@dataclass(frozen=True, slots=True)
class DealAction:
    """Propose a deal allocation."""

    player_id: int
    allocation: dict[str, int]


@dataclass(frozen=True, slots=True)
class AcceptAction:
    """Accept the current deal."""

    player_id: int


@dataclass(frozen=True, slots=True)
class RejectAction:
    """Reject the current deal."""

    player_id: int


@dataclass(frozen=True, slots=True)
class WalkAwayAction:
    """Exit negotiation."""

    player_id: int


@dataclass(frozen=True, slots=True)
class CustomAction:
    """Game-specific action with custom payload."""

    player_id: int
    name: str
    payload: dict | None = None


Action = (
    ChatAction
    | SkipAction
    | VoteAction
    | ProtectAction
    | InvestigateAction
    | DealAction
    | AcceptAction
    | RejectAction
    | WalkAwayAction
    | CustomAction
)


@dataclass(slots=True)
class Observation[TPayload]:
    """Observation for a specific player at a specific point in time.

    This represents what a player can see, including messages and valid actions.

    Attributes:
        player_id: The player this observation is for
        messages: List of messages visible to this player
        valid_actions: List of action classes the player can take
        turn: Current turn number
        payload: Optional game-specific data
    """

    player_id: int
    messages: list[Message] = field(default_factory=list)
    valid_actions: list[ActionClass] = field(default_factory=list)
    turn: int = 0
    payload: TPayload | None = None
    action_prompt: str = ""  # Dynamic prompt for current action (not stored in game state)

    def add_message(self, message: Message) -> None:
        """Add a message to this observation."""
        self.messages.append(message)

    def can_take_action(self, action_cls: ActionClass) -> bool:
        """Check if player can take a specific action class."""
        return action_cls in self.valid_actions
