"""Role definitions for Mafia game."""

from dataclasses import dataclass
from enum import Enum, auto


class Team(Enum):
    """Teams in the Mafia game."""

    VILLAGE = auto()
    MAFIA = auto()


@dataclass(frozen=True)
class Role:
    """Base class for roles in Mafia."""

    name: str
    team: Team
    description: str

    def get_night_action_description(self) -> str | None:
        """Get description of night action, if any."""
        return None


class Villager(Role):
    """Regular villager with no special abilities."""

    def __init__(self):
        super().__init__(
            name="Villager",
            team=Team.VILLAGE,
            description="A regular villager. Your goal is to identify and eliminate all Mafia members through voting during the day.",
        )


class Mafia(Role):
    """Mafia member who can kill at night."""

    def __init__(self):
        super().__init__(
            name="Mafia",
            team=Team.MAFIA,
            description="A Mafia member. Work with your teammates to eliminate villagers and gain majority.",
        )

    def get_night_action_description(self) -> str:
        return "Vote to eliminate a villager during the night."


class Doctor(Role):
    """Doctor who can protect one player each night."""

    def __init__(self):
        super().__init__(
            name="Doctor",
            team=Team.VILLAGE,
            description="The Doctor. Each night, you can protect one player from being killed by the Mafia.",
        )

    def get_night_action_description(self) -> str:
        return "Choose one player to protect from the Mafia tonight."


class Detective(Role):
    """Detective who can investigate one player each night."""

    def __init__(self):
        super().__init__(
            name="Detective",
            team=Team.VILLAGE,
            description="The Detective. Each night, you can investigate one player to learn if they are Mafia.",
        )

    def get_night_action_description(self) -> str:
        return "Choose one player to investigate. You will learn if they are Mafia."


# Role registry for easy lookup
ROLE_CLASSES: dict[str, type[Role]] = {
    "Villager": Villager,
    "Mafia": Mafia,
    "Doctor": Doctor,
    "Detective": Detective,
}


def create_role(role_name: str) -> Role:
    """Create a role instance by name."""
    if role_name not in ROLE_CLASSES:
        raise ValueError(f"Unknown role: {role_name}. Available: {list(ROLE_CLASSES.keys())}")
    return ROLE_CLASSES[role_name]()
