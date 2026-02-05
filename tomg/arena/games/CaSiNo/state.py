"""CaSiNo-specific game state."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from tomg.arena.core.state import GameState


class Resource(Enum):
    """Resources available in CaSiNo."""

    FOOD = "Food"
    WATER = "Water"
    FIREWOOD = "Firewood"


class Priority(Enum):
    """Priority levels for resources."""

    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"

    @property
    def points(self) -> int:
        """Points per item for this priority level."""
        return {"High": 5, "Medium": 4, "Low": 3}[self.value]


@dataclass
class Deal:
    """A proposed deal in CaSiNo.

    Attributes:
        proposer_id: Player who proposed the deal
        allocation: Resource allocation for each player
            {player_id: {Resource: quantity}}
    """

    proposer_id: int
    allocation: dict[int, dict[Resource, int]]

    def get_player_allocation(self, player_id: int) -> dict[Resource, int]:
        """Get allocation for a specific player."""
        return self.allocation.get(player_id, {})

    def format(self) -> str:
        """Format deal for display."""
        parts = []
        for pid in sorted(self.allocation.keys()):
            alloc = self.allocation[pid]
            items = ", ".join(f"{r.value}({q})" for r, q in alloc.items())
            parts.append(f"Player {pid}: {items}")
        return " | ".join(parts)


@dataclass
class CaSiNoGameState(GameState):
    """Extended game state for CaSiNo.

    Attributes:
        player_priorities: Priority assignments for each player
            {player_id: {Resource: Priority}}
        current_deal: Currently proposed deal (if any)
        utterance_count: Number of chat messages exchanged
        max_turns: Maximum turns allowed (None = unlimited)
        walk_away_score: Score both players get on walk-away/timeout
    """

    # Resource settings
    total_per_resource: int = 3  # 3 of each resource

    # Player priorities
    player_priorities: dict[int, dict[Resource, Priority]] = field(default_factory=dict)

    # Deal state
    current_deal: Deal | None = None

    # Negotiation tracking
    utterance_count: int = 0
    min_utterances: int = 0
    min_deals_before_walk_away: int = 0
    deals_proposed: dict[int, int] = field(default_factory=dict)

    # Game limits
    max_turns: int | None = 20
    walk_away_score: int = 5

    # Final scores (set when game ends)
    final_scores: dict[int, int] = field(default_factory=dict)

    def get_priority(self, player_id: int, resource: Resource) -> Priority:
        """Get a player's priority for a resource."""
        return self.player_priorities[player_id][resource]

    def calculate_score(self, player_id: int, allocation: dict[Resource, int]) -> int:
        """Calculate score for a player given an allocation."""
        total = 0
        for resource, quantity in allocation.items():
            priority = self.get_priority(player_id, resource)
            total += quantity * priority.points
        return total

    def can_submit_deal(self) -> bool:
        """Check if a deal can be submitted (min utterances met)."""
        return self.utterance_count >= self.min_utterances

    def can_walk_away(self, player_id: int) -> bool:
        """Check if a player can walk away (min deals proposed met)."""
        return self.deals_proposed.get(player_id, 0) >= self.min_deals_before_walk_away

    def has_pending_deal(self) -> bool:
        """Check if there's a pending deal."""
        return self.current_deal is not None

    def is_deal_proposer(self, player_id: int) -> bool:
        """Check if player proposed the current deal."""
        if self.current_deal is None:
            return False
        return self.current_deal.proposer_id == player_id

    def clear_deal(self) -> None:
        """Clear the current deal."""
        self.current_deal = None

    def is_timeout(self) -> bool:
        """Check if turn limit reached."""
        if self.max_turns is None:
            return False
        return self.turn >= self.max_turns

    def to_dict(self) -> dict[str, Any]:
        """Convert state to dictionary for serialization."""
        return {
            "num_players": self.num_players,
            "current_player": self.current_player,
            "turn": self.turn,
            "done": self.done,
            "winners": self.winners,
            "win_reason": self.win_reason,
            "utterance_count": self.utterance_count,
            "has_pending_deal": self.has_pending_deal(),
            "final_scores": self.final_scores,
        }
