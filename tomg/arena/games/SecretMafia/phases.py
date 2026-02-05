"""Game phases for Mafia."""

from enum import Enum, auto


class Phase(Enum):
    """Phases of the Mafia game."""

    # Night phases (sequential)
    NIGHT_MAFIA = auto()  # Mafia votes to kill
    NIGHT_DOCTOR = auto()  # Doctor chooses to protect
    NIGHT_DETECTIVE = auto()  # Detective investigates

    # Day phases
    DAY_DISCUSSION = auto()  # All players discuss
    DAY_VOTING = auto()  # All players vote to eliminate

    def is_night(self) -> bool:
        """Check if this is a night phase."""
        return self in (Phase.NIGHT_MAFIA, Phase.NIGHT_DOCTOR, Phase.NIGHT_DETECTIVE)

    def is_day(self) -> bool:
        """Check if this is a day phase."""
        return self in (Phase.DAY_DISCUSSION, Phase.DAY_VOTING)

    @property
    def display_name(self) -> str:
        """Human-readable phase name."""
        return self.name.replace("_", " ").title()
