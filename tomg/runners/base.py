"""Base runner for game execution."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from tomg.arena import Action, Agent, Env, Observation


@dataclass
class GameResult:
    """Result of a single game execution.

    Attributes:
        game_id: Unique identifier for this game
        success: Whether the game completed without errors
        winners: List of winning player IDs
        win_reason: Description of why the game ended
        total_turns: Number of turns played
        duration_seconds: Time taken to run the game
        player_roles: Mapping of player IDs to their roles (if applicable)
        error: Error message if the game failed
        metadata: Additional game-specific data
    """

    game_id: str
    success: bool = False
    winners: list[int] = field(default_factory=list)
    win_reason: str = ""
    total_turns: int = 0
    duration_seconds: float = 0.0
    player_roles: dict[int, str] = field(default_factory=dict)
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class BatchResult:
    """Result of running multiple games.

    Attributes:
        total_games: Number of games attempted
        successful_games: Number of games completed successfully
        results: List of individual game results
        start_time: When the batch started
        end_time: When the batch ended
        duration_seconds: Total time for the batch
    """

    total_games: int
    successful_games: int
    results: list[GameResult]
    start_time: str
    end_time: str
    duration_seconds: float


class BaseRunner(ABC):
    """Abstract base class for game runners.

    Subclasses must implement:
        - create_env(): Create and return the game environment
        - create_agents(): Create and return agents for all players

    The runner handles the game loop, error handling, and result collection.

    Example:
        class MafiaRunner(BaseRunner):
            def create_env(self) -> Env:
                return SecretMafia(
                    num_players=self.config.get("num_players", 6),
                    mafia_ratio=self.config.get("mafia_ratio", 0.25),
                )

            def create_agents(self, num_players: int) -> dict[int, Agent]:
                return {i: RandomAgent(seed=i) for i in range(num_players)}

        runner = MafiaRunner(config={"num_players": 6, "seed": 42})
        result = runner.run()
    """

    def __init__(self, config: dict[str, Any]) -> None:
        """Initialize the runner with configuration.

        Args:
            config: Configuration dictionary. Expected keys:
                - num_players: Number of players in the game
                - seed: Optional random seed for reproducibility
                - game_id: Optional game identifier (auto-generated if not provided)
        """
        self.config = config

    @abstractmethod
    def create_env(self) -> Env:
        """Create and return the game environment.

        Returns:
            Configured Env instance ready for reset()
        """

    @abstractmethod
    def create_agents(self, num_players: int) -> dict[int, Agent]:
        """Create agents for all players.

        Args:
            num_players: Number of agents to create

        Returns:
            Dictionary mapping player_id to Agent instance
        """

    def on_game_start(self, _env: Env, _agents: dict[int, Agent]) -> None:
        """Hook called when a game starts. Override for custom logic."""
        return

    def on_turn_start(
        self,
        _env: Env,
        _player_id: int,
        _observation: Observation,
        _timestamp: datetime,
    ) -> None:
        """Hook called after observation is obtained, before agent acts."""
        return

    def on_turn_end(
        self,
        _env: Env,
        _player_id: int,
        _observation: Observation,
        _action: Action,
        _info: dict[str, Any],
        _action_timestamp: datetime,
    ) -> None:
        """Hook called after env.step() completes."""
        return

    def on_game_end(self, _env: Env, _result: GameResult) -> None:
        """Hook called when a game ends. Override for custom logic."""
        return

    def run(self, game_id: str | None = None) -> GameResult:
        """Execute a single game.

        Args:
            game_id: Optional identifier for this game run

        Returns:
            GameResult containing the outcome and statistics
        """
        if game_id is None:
            game_id = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

        num_players = self.config.get("num_players", 6)
        seed = self.config.get("seed")

        result = GameResult(game_id=game_id)
        start_time = datetime.now()
        self._current_game_id = game_id
        self._current_game_start_time = start_time

        env: Env | None = None
        try:
            # Setup
            env = self.create_env()
            agents = self.create_agents(num_players)
            env.reset(seed=seed)

            self.on_game_start(env, agents)

            # Game loop
            while not env.is_done():
                player_id, observation = env.get_observation()
                obs_timestamp = datetime.now()
                self.on_turn_start(env, player_id, observation, obs_timestamp)
                action = agents[player_id](observation)
                action_timestamp = datetime.now()
                _, info = env.step(action)
                self.on_turn_end(env, player_id, observation, action, info, action_timestamp)

            # Collect results
            info = env.close()
            result.success = True
            result.winners = info.get("winners", []) or []
            result.win_reason = info.get("win_reason", "")
            result.total_turns = info.get("total_turns", 0)
            result.metadata = info

            # Extract player roles if available
            if hasattr(env, "state") and hasattr(env.state, "player_roles"):
                result.player_roles = {
                    pid: str(role) for pid, role in env.state.player_roles.items()
                }

        except Exception as e:
            result.success = False
            result.error = str(e)
            result.metadata["exception_type"] = type(e).__name__

        result.duration_seconds = (datetime.now() - start_time).total_seconds()

        if env is not None:
            self.on_game_end(env, result)

        return result

    def run_batch(self, num_games: int) -> BatchResult:
        """Execute multiple games.

        Args:
            num_games: Number of games to run

        Returns:
            BatchResult containing all game results and statistics
        """
        start_time = datetime.now()
        results: list[GameResult] = []

        for i in range(num_games):
            game_id = f"{start_time.strftime('%Y%m%d_%H%M%S')}_{i:04d}"
            result = self.run(game_id=game_id)
            results.append(result)

        end_time = datetime.now()
        successful = sum(1 for r in results if r.success)

        return BatchResult(
            total_games=num_games,
            successful_games=successful,
            results=results,
            start_time=start_time.isoformat(),
            end_time=end_time.isoformat(),
            duration_seconds=(end_time - start_time).total_seconds(),
        )
