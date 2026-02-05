"""CaSiNo-specific observation payloads."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CaSiNoObsPayload:
    """Game-specific observation fields for CaSiNo."""

    priorities: dict[str, str]
    has_pending_deal: bool
    utterance_count: int
    current_player: int
    deals_proposed: dict[int, int]
