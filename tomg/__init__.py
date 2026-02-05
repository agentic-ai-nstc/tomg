"""
Tom MindGames - A framework for AI agents in strategic games.

This package provides agents and gameplay functionality for various strategic games,
with a focus on social deduction games like Mafia.
"""

__version__ = "0.1.0"


# Lazy imports to avoid circular dependencies and missing module issues
def __getattr__(name: str):
    if name == "HumanAgent":
        from tomg.agents.common.human_agent import HumanAgent

        return HumanAgent
    if name == "LLMAgent":
        from tomg.agents.common.llm_agent import LLMAgent

        return LLMAgent
    if name == "AsyncLLMAgent":
        from tomg.agents.common.llm_agent import AsyncLLMAgent

        return AsyncLLMAgent
    if name == "RandomAgent":
        from tomg.agents.common.random_agent import RandomAgent

        return RandomAgent
    if name == "MafiaAgent":
        from tomg.agents.mafia import MafiaAgent

        return MafiaAgent
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AsyncLLMAgent",
    "HumanAgent",
    "LLMAgent",
    "MafiaAgent",
    "RandomAgent",
]
