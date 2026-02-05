"""Mafia-specific observation payloads."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SecretMafiaObsPayload:
    """Game-specific observation fields for Mafia."""

    role: str | None
    day_number: int
    phase: str
    alive_players: list[int]
