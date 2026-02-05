"""Mafia-specific game state."""

from dataclasses import dataclass, field
from typing import Any

from tomg.arena.core.state import GameState
from tomg.arena.games.SecretMafia.phases import Phase
from tomg.arena.games.SecretMafia.roles import Role, Team


@dataclass
class SecretMafiaGameState(GameState):
    """Extended game state for Mafia.

    Attributes:
        phase: Current game phase
        day_number: Current day number (starts at 1)
        player_roles: Mapping of player_id to Role
        pending_kill: Player targeted by Mafia (may be saved by Doctor)
        protected_player: Player protected by Doctor this night
        votes: Current phase votes (player_id -> target_id)
        discussion_rounds: Number of discussion rounds per day
        player_queue: Queue of players to act in current phase
    """

    # Phase tracking
    phase: Phase = Phase.NIGHT_MAFIA
    day_number: int = 1

    # Role assignments
    player_roles: dict[int, Role] = field(default_factory=dict)

    # Night action tracking
    pending_kill: int | None = None
    protected_player: int | None = None

    # Voting
    votes: dict[int, int] = field(default_factory=dict)

    # Discussion settings
    discussion_rounds: int = 3

    # Turn management
    player_queue: list[int] = field(default_factory=list)

    # Error tracking (player_id -> error count for current turn)
    error_counts: dict[int, int] = field(default_factory=dict)

    def get_mafia_players(self) -> list[int]:
        """Get list of all Mafia player IDs."""
        return [pid for pid, role in self.player_roles.items() if role.team == Team.MAFIA]

    def get_village_players(self) -> list[int]:
        """Get list of all Village team player IDs."""
        return [pid for pid, role in self.player_roles.items() if role.team == Team.VILLAGE]

    def get_alive_mafia(self) -> list[int]:
        """Get list of alive Mafia player IDs."""
        return [pid for pid in self.get_mafia_players() if self.is_alive(pid)]

    def get_alive_village(self) -> list[int]:
        """Get list of alive Village player IDs."""
        return [pid for pid in self.get_village_players() if self.is_alive(pid)]

    def get_player_role(self, player_id: int) -> Role:
        """Get the role of a player."""
        return self.player_roles[player_id]

    def is_mafia(self, player_id: int) -> bool:
        """Check if a player is Mafia."""
        return self.player_roles[player_id].team == Team.MAFIA

    def get_alive_doctor(self) -> int | None:
        """Get the alive Doctor player ID, or None if dead/absent."""
        for pid, role in self.player_roles.items():
            if role.name == "Doctor" and self.is_alive(pid):
                return pid
        return None

    def get_alive_detective(self) -> int | None:
        """Get the alive Detective player ID, or None if dead/absent."""
        for pid, role in self.player_roles.items():
            if role.name == "Detective" and self.is_alive(pid):
                return pid
        return None

    def clear_night_state(self) -> None:
        """Clear night-specific state for a new night."""
        self.pending_kill = None
        self.protected_player = None
        self.votes.clear()

    def clear_day_state(self) -> None:
        """Clear day-specific state for a new day."""
        self.votes.clear()

    def tally_votes(self) -> int | None:
        """Tally votes and return the player with most votes, or None if no votes.

        If there's a tie, randomly selects one of the tied players.
        """
        if not self.votes:
            return None

        # Count votes per target
        vote_counts: dict[int, int] = {}
        for target in self.votes.values():
            vote_counts[target] = vote_counts.get(target, 0) + 1

        # Find max votes
        max_votes = max(vote_counts.values())
        top_players = [pid for pid, count in vote_counts.items() if count == max_votes]

        # Randomly choose if tie
        if len(top_players) > 1:
            import random

            return random.choice(top_players)

        return top_players[0]

    def to_dict(self) -> dict[str, Any]:
        """Convert state to dictionary for serialization."""
        return {
            "num_players": self.num_players,
            "current_player": self.current_player,
            "phase": self.phase.name,
            "day_number": self.day_number,
            "turn": self.turn,
            "done": self.done,
            "winners": self.winners,
            "win_reason": self.win_reason,
            "alive_players": sorted(self.alive_players),
            "player_roles": {
                pid: self.player_roles[pid].name for pid in sorted(self.player_roles)
            },
        }
