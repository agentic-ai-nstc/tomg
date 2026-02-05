"""Agent protocol for the Arena framework."""

from typing import Protocol, runtime_checkable

from tomg.arena.core.types import Action, Observation


@runtime_checkable
class Agent(Protocol):
    """Protocol defining how an agent interacts with the environment.

    Any class that implements `__call__` with the correct signature
    is considered an Agent, regardless of inheritance.

    Example:
        class MyAgent:
            def __call__(self, observation: Observation) -> Action:
                return VoteAction(player_id=observation.player_id, target=...)

        agent: Agent = MyAgent()
        action = agent(observation)  # callable syntax
    """

    def __call__(self, observation: Observation) -> Action:
        """Decide on an action given the current observation."""
        ...
