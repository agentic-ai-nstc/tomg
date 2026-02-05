"""
Agents module for Tom MindGames.

This module contains various AI agents for different games.
"""

from tomg.agents.common import HumanAgent, RandomAgent
from tomg.agents.common.llm_agent import LLMAgent
from tomg.registry import register_agent

register_agent("human@v1", "tomg.agents.common.human_agent:HumanAgent")
register_agent("random@v1", "tomg.agents.common.random_agent:RandomAgent")
register_agent("llm@v1", "tomg.agents.common.llm_agent:LLMAgent")

__all__ = ["HumanAgent", "LLMAgent", "RandomAgent"]
