"""Game implementations for the Arena framework."""

from tomg.arena.games.CaSiNo import CaSiNo
from tomg.arena.games.SecretMafia import SecretMafia
from tomg.registry import register_env

register_env("CaSiNo-v0", "tomg.arena.games.CaSiNo.env:CaSiNo")
register_env("SecretMafia-v0", "tomg.arena.games.SecretMafia.env:SecretMafia")

__all__ = ["CaSiNo", "SecretMafia"]
