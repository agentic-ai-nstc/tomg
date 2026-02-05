"""Mafia game environment."""

import random
from typing import Any

from tomg.arena.core.env import Env
from tomg.arena.core.types import (
    Action,
    ActionClass,
    ChatAction,
    InvestigateAction,
    MessageType,
    Observation,
    ProtectAction,
    VoteAction,
)
from tomg.arena.games.SecretMafia.phases import Phase
from tomg.arena.games.SecretMafia.roles import Detective, Doctor, Mafia, Role, Team, Villager
from tomg.arena.games.SecretMafia.state import SecretMafiaGameState
from tomg.arena.games.SecretMafia.types import SecretMafiaObsPayload


class SecretMafia(Env):
    """Mafia (Secret Mafia) game environment.

    A social deduction game where Mafia members try to eliminate villagers
    while villagers try to identify and vote out the Mafia.

    Game flow:
    1. Night: Mafia votes to kill → Doctor protects → Detective investigates
    2. Day: Discussion rounds → Voting to eliminate
    3. Repeat until one team wins

    Win conditions:
    - Village wins: All Mafia eliminated
    - Mafia wins: Mafia equals or outnumbers villagers
    """

    MIN_PLAYERS = 6
    MAX_PLAYERS = 15

    def __init__(
        self,
        num_players: int = 6,
        mafia_ratio: float = 0.25,
        discussion_rounds: int = 3,
        error_tolerance: int = 1,
        render_mode: str | None = None,
    ):
        """Initialize Mafia environment.

        Args:
            num_players: Number of players in the game
            mafia_ratio: Ratio of Mafia to total players (default 0.25)
            discussion_rounds: Number of discussion rounds per day
            error_tolerance: Number of invalid moves before player is eliminated
        """
        if num_players < self.MIN_PLAYERS:
            raise ValueError(f"Mafia requires at least {self.MIN_PLAYERS} players")
        if num_players > self.MAX_PLAYERS:
            raise ValueError(f"Mafia supports at most {self.MAX_PLAYERS} players")

        self.num_players = num_players
        self.mafia_ratio = mafia_ratio
        self.discussion_rounds = discussion_rounds
        self.error_tolerance = error_tolerance
        self.render_mode = render_mode
        self.state: SecretMafiaGameState

    def get_text_interface(self):
        """Return the default text renderer and parser for this game."""
        from tomg.arena.games.SecretMafia.text import SecretMafiaActionParser, SecretMafiaTextRenderer

        return SecretMafiaTextRenderer(), SecretMafiaActionParser()

    def render(self) -> str | None:
        """Render the current player observation."""
        mode = self.render_mode
        if mode is None or mode == "none":
            return None
        if mode in ("text", "human"):
            renderer, _ = self.get_text_interface()
            observation = self.get_player_observation(self.state.current_player)
            return renderer.render(observation)
        raise ValueError(f"Unsupported render mode: {mode}")

    def reset(self, seed: int | None = None) -> None:
        """Reset the game with the configured number of players."""
        if seed is not None:
            random.seed(seed)

        # Initialize state
        self.state = SecretMafiaGameState(
            num_players=self.num_players,
            discussion_rounds=self.discussion_rounds,
        )

        # Assign roles
        self._assign_roles(self.num_players)

        # Send initial prompts to all players
        self._send_role_prompts()

        # Start night phase
        self.state.phase = Phase.NIGHT_MAFIA
        self._setup_phase()

    def _assign_roles(self, num_players: int) -> None:
        """Assign roles to players."""
        num_mafia = max(1, round(num_players * self.mafia_ratio))

        # Build role pool
        role_pool: list[Role] = []
        role_pool.extend([Mafia() for _ in range(num_mafia)])
        role_pool.append(Doctor())
        role_pool.append(Detective())

        # Fill remaining with villagers
        num_villagers = num_players - len(role_pool)
        role_pool.extend([Villager() for _ in range(num_villagers)])

        # Shuffle and assign
        random.shuffle(role_pool)
        for pid, role in enumerate(role_pool):
            self.state.player_roles[pid] = role

    def _send_role_prompts(self) -> None:
        """Send initial role information to each player."""
        for pid in range(self.state.num_players):
            role = self.state.player_roles[pid]
            prompt = self._build_role_prompt(pid, role)
            self.state.add_message(
                content=prompt,
                msg_type=MessageType.SYSTEM,
                to_players=pid,
            )

    def _build_role_prompt(self, player_id: int, role: Role) -> str:
        """Build the initial prompt for a player."""
        lines = [
            f"Welcome to Mafia! You are Player {player_id}.",
            f"Your role: {role.name}",
            f"Team: {role.team.name}",
            f"Description: {role.description}",
            "",
            f"Players in this game: {list(range(self.state.num_players))}",
        ]

        # Add teammate info for Mafia
        if role.team == Team.MAFIA:
            teammates = [p for p in self.state.get_mafia_players() if p != player_id]
            if teammates:
                lines.append(f"Your Mafia teammates: {teammates}")

        lines.extend(
            [
                "",
                "Game rules:",
                f"- During Day, there are {self.discussion_rounds} discussion rounds, then voting.",
                "- During Night, special roles take their actions.",
                "- Village wins when all Mafia are eliminated.",
                "- Mafia wins when they equal or outnumber the Village.",
            ]
        )

        return "\n".join(lines)

    def _setup_phase(self) -> None:
        """Set up the current phase (queue players, send prompts)."""
        phase = self.state.phase

        if phase == Phase.NIGHT_MAFIA:
            self._setup_night_mafia()
        elif phase == Phase.NIGHT_DOCTOR:
            self._setup_night_doctor()
        elif phase == Phase.NIGHT_DETECTIVE:
            self._setup_night_detective()
        elif phase == Phase.DAY_DISCUSSION:
            self._setup_day_discussion()
        elif phase == Phase.DAY_VOTING:
            self._setup_day_voting()

        # Set current player from queue
        if self.state.player_queue:
            self.state.current_player = self.state.player_queue.pop(0)

    def _setup_night_mafia(self) -> None:
        """Set up Mafia night phase."""
        mafia = self.state.get_alive_mafia()
        targets = [p for p in self.state.get_alive_players() if p not in mafia]

        for pid in mafia:
            self.state.add_message(
                content=f"Night has fallen. Mafia, choose a victim to eliminate.\nValid targets: {targets}",
                msg_type=MessageType.SYSTEM,
                to_players=pid,
            )

        self.state.player_queue = mafia.copy()
        random.shuffle(self.state.player_queue)

    def _setup_night_doctor(self) -> None:
        """Set up Doctor night phase."""
        doctor = self.state.get_alive_doctor()
        if doctor is None:
            # No alive doctor, skip to next phase
            self._advance_phase()
            return

        targets = [p for p in self.state.get_alive_players() if p != doctor]
        self.state.add_message(
            content=f"Doctor, choose a player to protect tonight.\nValid targets: {targets}",
            msg_type=MessageType.SYSTEM,
            to_players=doctor,
        )
        self.state.player_queue = [doctor]

    def _setup_night_detective(self) -> None:
        """Set up Detective night phase."""
        detective = self.state.get_alive_detective()
        if detective is None:
            # No alive detective, skip to day
            self._advance_phase()
            return

        targets = [p for p in self.state.get_alive_players() if p != detective]
        self.state.add_message(
            content=f"Detective, choose a player to investigate.\nValid targets: {targets}",
            msg_type=MessageType.SYSTEM,
            to_players=detective,
        )
        self.state.player_queue = [detective]

    def _setup_day_discussion(self) -> None:
        """Set up day discussion phase."""
        alive = self.state.get_alive_players()

        # Shuffle once, repeat for all rounds
        order = alive.copy()
        random.shuffle(order)
        self.state.player_queue = order * self.discussion_rounds

        self.state.add_system_message(f"Day {self.state.day_number} begins. Alive players: {alive}")

    def _setup_day_voting(self) -> None:
        """Set up day voting phase."""
        alive = self.state.get_alive_players()
        self.state.add_system_message(f"Voting phase. Choose a player to eliminate.\nValid targets: {alive}")

        self.state.player_queue = alive.copy()
        random.shuffle(self.state.player_queue)

    def step(self, action: Action) -> tuple[bool, dict[str, Any]]:
        """Execute an action and advance game state."""
        info: dict[str, Any] = {"valid": True}

        # Validate action
        valid, error = self._validate_action(action)
        if not valid:
            info["valid"] = False
            info["error"] = error

            # Track error count for this player
            pid = action.player_id
            self.state.error_counts[pid] = self.state.error_counts.get(pid, 0) + 1
            errors = self.state.error_counts[pid]

            if errors <= self.error_tolerance:
                # Allow retry - don't advance to next player
                remaining = self.error_tolerance - errors
                self.state.add_message(
                    content=f"Invalid action: {error}. You have {remaining} attempt(s) remaining.",
                    msg_type=MessageType.SYSTEM,
                    to_players=pid,
                )
                info["retries_remaining"] = remaining
            else:
                # Exceeded tolerance - eliminate this player
                self.state.error_counts[pid] = 0
                info["retries_remaining"] = 0
                info["eliminated"] = True
                self._eliminate_player(pid, "was eliminated for too many invalid actions")
                if not self.state.done:
                    self._next_player()

            return self.state.done, info

        # Handle action based on phase
        self._handle_action(action)

        # Reset error count on successful action
        self.state.error_counts[action.player_id] = 0

        # Advance turn and move to next player
        if not self.state.done:
            self.state.next_turn()
        self._next_player()

        return self.state.done, info

    def _validate_action(self, action: Action) -> tuple[bool, str]:
        """Validate an action. Returns (valid, error_message)."""
        pid = action.player_id
        phase = self.state.phase

        if pid != self.state.current_player:
            return False, f"Not your turn. Current player: {self.state.current_player}"

        if not self.state.is_alive(pid):
            return False, "You are not alive"

        # Phase-specific validation
        if phase == Phase.DAY_DISCUSSION:
            if not isinstance(action, ChatAction):
                return False, "You can only chat during discussion"
            if not action.message:
                return False, "Chat requires a message"

        elif phase == Phase.DAY_VOTING:
            if not isinstance(action, VoteAction):
                return False, "You must vote during voting phase"
            if action.target not in self.state.get_alive_players():
                return False, f"Invalid target: {action.target}"

        elif phase == Phase.NIGHT_MAFIA:
            if not isinstance(action, VoteAction):
                return False, "Mafia must vote for a target"
            targets = [p for p in self.state.get_alive_players() if not self.state.is_mafia(p)]
            if action.target not in targets:
                return False, f"Invalid target: {action.target}"

        elif phase == Phase.NIGHT_DOCTOR:
            if not isinstance(action, ProtectAction):
                return False, "Doctor must choose someone to protect"
            if action.target not in self.state.get_alive_players():
                return False, f"Invalid target: {action.target}"

        elif phase == Phase.NIGHT_DETECTIVE:
            if not isinstance(action, InvestigateAction):
                return False, "Detective must choose someone to investigate"
            if action.target not in self.state.get_alive_players():
                return False, f"Invalid target: {action.target}"

        return True, ""

    def _handle_action(self, action: Action) -> None:
        """Handle a valid action."""
        phase = self.state.phase
        pid = action.player_id

        if phase == Phase.DAY_DISCUSSION:
            # Broadcast chat to all players
            self.state.add_player_message(
                content=action.message,
                from_player=pid,
            )

        elif phase == Phase.DAY_VOTING:
            self.state.votes[pid] = action.target
            self.state.add_player_message(f"I vote to eliminate Player {action.target}.", from_player=pid)

        elif phase == Phase.NIGHT_MAFIA:
            self.state.votes[pid] = action.target
            # Only broadcast to Mafia members
            self.state.add_message(
                content=f"I vote to kill Player {action.target}.",
                msg_type=MessageType.PLAYER,
                from_player=pid,
                to_players=self.state.get_alive_mafia(),
            )

        elif phase == Phase.NIGHT_DOCTOR:
            self.state.protected_player = action.target
            self.state.add_message(
                content=f"I choose to protect Player {action.target}.",
                msg_type=MessageType.PLAYER,
                from_player=pid,
                to_players=pid,
            )

        elif phase == Phase.NIGHT_DETECTIVE:
            target = action.target
            is_mafia = self.state.is_mafia(target)
            result = "IS" if is_mafia else "is NOT"
            self.state.add_message(
                content=f"Investigation result: Player {target} {result} a Mafia member.",
                msg_type=MessageType.SYSTEM,
                to_players=pid,
            )

    def _next_player(self) -> None:
        """Move to next player or advance phase."""
        if self.state.player_queue:
            self.state.current_player = self.state.player_queue.pop(0)
        else:
            self._resolve_phase()

    def _resolve_phase(self) -> None:
        """Resolve current phase and advance to next."""
        phase = self.state.phase

        if phase == Phase.DAY_VOTING:
            self._resolve_day_voting()
        elif phase == Phase.NIGHT_MAFIA:
            self._resolve_mafia_voting()

        if not self.state.done:
            self._advance_phase()

    def _resolve_day_voting(self) -> None:
        """Resolve day voting and eliminate player."""
        target = self.state.tally_votes()
        self.state.votes.clear()

        if target is None:
            raise RuntimeError("No votes recorded during voting phase - this should not happen")

        self._eliminate_player(target, "was eliminated by vote")

    def _resolve_mafia_voting(self) -> None:
        """Resolve Mafia voting (store pending kill)."""
        target = self.state.tally_votes()
        self.state.votes.clear()

        if target is None:
            raise RuntimeError("No votes recorded during Mafia night phase - this should not happen")

        self.state.pending_kill = target

    def _resolve_night(self) -> None:
        """Resolve night actions (kill, protect) at end of night."""
        target = self.state.pending_kill

        if target is None:
            raise RuntimeError("No pending kill after Mafia phase - this should not happen")

        if target == self.state.protected_player:
            self.state.add_system_message("The Mafia attacked, but the Doctor saved the target! No one was killed.")
        else:
            self._eliminate_player(target, "was killed by the Mafia during the night")

        # Clear night state
        self.state.clear_night_state()

    def _eliminate_player(self, player_id: int, reason: str) -> None:
        """Eliminate a player and check win condition."""
        self.state.eliminate_player(player_id)
        self.state.add_system_message(f"Player {player_id} {reason}.")
        self._check_win_condition()

    def _check_win_condition(self) -> None:
        """Check if game has ended."""
        alive_mafia = len(self.state.get_alive_mafia())
        alive_village = len(self.state.get_alive_village())

        if alive_mafia == 0:
            village_team = self.state.get_village_players()
            self.state.set_winners(village_team, "All Mafia eliminated. Village wins!")
        elif alive_mafia >= alive_village:
            mafia_team = self.state.get_mafia_players()
            self.state.set_winners(mafia_team, "Mafia reached parity. Mafia wins!")

    def _advance_phase(self) -> None:
        """Advance to the next phase."""
        phase = self.state.phase
        doctor_alive = self.state.get_alive_doctor() is not None
        detective_alive = self.state.get_alive_detective() is not None

        if phase == Phase.NIGHT_MAFIA:
            if doctor_alive:
                self.state.phase = Phase.NIGHT_DOCTOR
            elif detective_alive:
                self.state.phase = Phase.NIGHT_DETECTIVE
            else:
                self._resolve_night()
                self.state.phase = Phase.DAY_DISCUSSION

        elif phase == Phase.NIGHT_DOCTOR:
            if detective_alive:
                self.state.phase = Phase.NIGHT_DETECTIVE
            else:
                self._resolve_night()
                self.state.phase = Phase.DAY_DISCUSSION

        elif phase == Phase.NIGHT_DETECTIVE:
            self._resolve_night()
            self.state.phase = Phase.DAY_DISCUSSION

        elif phase == Phase.DAY_DISCUSSION:
            self.state.phase = Phase.DAY_VOTING

        elif phase == Phase.DAY_VOTING:
            self.state.phase = Phase.NIGHT_MAFIA
            self.state.day_number += 1
            self.state.clear_night_state()

        if not self.state.done:
            self._setup_phase()

    def get_player_observation(self, player_id: int) -> Observation:
        """Get observation for a player."""
        messages = self.state.get_messages(player_id)
        valid_actions = self.get_valid_actions(player_id)
        action_prompt = self._get_action_prompt(player_id)
        visible_phase = self._get_visible_phase(player_id)

        return Observation(
            player_id=player_id,
            messages=messages,
            valid_actions=valid_actions,
            turn=self.state.turn,
            payload=SecretMafiaObsPayload(
                role=self.state.player_roles[player_id].name if player_id in self.state.player_roles else None,
                day_number=self.state.day_number,
                phase=visible_phase,
                alive_players=self.state.get_alive_players(),
            ),
            action_prompt=action_prompt,
        )

    def _get_visible_phase(self, player_id: int) -> str:
        """Get phase name visible to a player (hides night sub-phases from non-active players)."""
        phase = self.state.phase

        if phase == Phase.DAY_DISCUSSION:
            return "Day Discussion"
        if phase == Phase.DAY_VOTING:
            return "Day Voting"

        # Night phases - only show detail to the active role
        if phase == Phase.NIGHT_MAFIA:
            if self.state.is_mafia(player_id):
                return "Night - Mafia"
            return "Night"

        if phase == Phase.NIGHT_DOCTOR:
            if self.state.get_alive_doctor() == player_id:
                return "Night - Doctor"
            return "Night"

        if phase == Phase.NIGHT_DETECTIVE:
            if self.state.get_alive_detective() == player_id:
                return "Night - Detective"
            return "Night"

        return "Night"

    def _get_action_prompt(self, player_id: int) -> str:
        """Generate dynamic action prompt for a player (not stored in game state)."""
        if player_id != self.state.current_player:
            return "Waiting for other players..."

        if not self.state.is_alive(player_id):
            return "You have been eliminated."

        phase = self.state.phase
        alive = self.state.get_alive_players()

        if phase == Phase.DAY_DISCUSSION:
            return "Discussion phase. Share your thoughts with the group."

        if phase == Phase.DAY_VOTING:
            return f"Voting phase. Choose a player to eliminate. Valid targets: {alive}"

        if phase == Phase.NIGHT_MAFIA:
            targets = [p for p in alive if not self.state.is_mafia(p)]
            return f"Mafia night phase. Choose a victim to eliminate. Valid targets: {targets}"

        if phase == Phase.NIGHT_DOCTOR:
            targets = [p for p in alive if p != player_id]
            return f"Doctor night phase. Choose a player to protect. Valid targets: {targets}"

        if phase == Phase.NIGHT_DETECTIVE:
            targets = [p for p in alive if p != player_id]
            return f"Detective night phase. Choose a player to investigate. Valid targets: {targets}"

        return ""

    def get_valid_actions(self, player_id: int) -> list[ActionClass]:
        """Get valid action classes for a player."""
        if player_id != self.state.current_player:
            return []
        if not self.state.is_alive(player_id):
            return []

        phase = self.state.phase

        if phase == Phase.DAY_DISCUSSION:
            return [ChatAction]
        if phase == Phase.DAY_VOTING:
            return [VoteAction]
        if phase == Phase.NIGHT_MAFIA:
            if self.state.is_mafia(player_id):
                return [VoteAction]
        elif phase == Phase.NIGHT_DOCTOR:
            if self.state.get_alive_doctor() == player_id:
                return [ProtectAction]
        elif phase == Phase.NIGHT_DETECTIVE:
            if self.state.get_alive_detective() == player_id:
                return [InvestigateAction]

        return []
