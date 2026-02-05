"""CaSiNo (CampSite Negotiation) game environment."""

import random
from typing import Any

from tomg.arena.core.env import Env
from tomg.arena.core.types import (
    AcceptAction,
    Action,
    ActionClass,
    ChatAction,
    DealAction,
    MessageType,
    Observation,
    RejectAction,
    WalkAwayAction,
)
from tomg.arena.games.CaSiNo.state import CaSiNoGameState, Deal, Priority, Resource
from tomg.arena.games.CaSiNo.types import CaSiNoObsPayload


class CaSiNo(Env):
    """CaSiNo (CampSite Negotiation) game environment.

    A two-player negotiation game where players split three types of resources
    (Food, Water, Firewood) with different personal priorities.

    Based on the CaSiNo dataset paper:
    "CaSiNo: A Corpus of Campsite Negotiation Dialogues for Automatic Negotiation Systems"

    Game flow:
    1. Players take turns sending messages or proposing deals
    2. When a deal is proposed, opponent can Accept, Reject, or counter-propose
    3. Game ends when: deal accepted, walk-away, or turn limit reached

    Actions:
    - CHAT: Send a negotiation message
    - DEAL: Propose a resource allocation (via metadata)
    - ACCEPT: Accept the current deal
    - REJECT: Reject the current deal
    - WALK_AWAY: Exit negotiation (both get walk_away_score)
    """

    NUM_PLAYERS = 2
    RESOURCE_QUANTITY = 3  # 3 of each resource

    def __init__(
        self,
        num_players: int = NUM_PLAYERS,
        max_turns: int | None = 20,
        min_utterances: int = 0,
        walk_away_score: int = 5,
        min_deals_before_walk_away: int = 0,
        render_mode: str | None = None,
    ):
        """Initialize CaSiNo environment.

        Args:
            num_players: Number of players in the game (must be 2)
            max_turns: Maximum turns (None = unlimited)
            min_utterances: Minimum chat messages before deal submission allowed
            walk_away_score: Score both players get on walk-away/timeout
            min_deals_before_walk_away: Minimum deals a player must propose before walking away
        """
        if num_players != self.NUM_PLAYERS:
            raise ValueError(f"CaSiNo is a {self.NUM_PLAYERS}-player game")

        self.num_players = num_players
        self.max_turns = max_turns
        self.min_utterances = min_utterances
        self.walk_away_score = walk_away_score
        self.min_deals_before_walk_away = min_deals_before_walk_away
        self.render_mode = render_mode
        self.state: CaSiNoGameState

    def get_text_interface(self):
        """Return the default text renderer and parser for this game."""
        from tomg.arena.games.CaSiNo.text import CaSiNoActionParser, CaSiNoTextRenderer

        return CaSiNoTextRenderer(), CaSiNoActionParser()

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
        """Reset the game."""
        if seed is not None:
            random.seed(seed)

        # Initialize state
        self.state = CaSiNoGameState(
            num_players=self.num_players,
            max_turns=self.max_turns,
            min_utterances=self.min_utterances,
            walk_away_score=self.walk_away_score,
            min_deals_before_walk_away=self.min_deals_before_walk_away,
        )

        # Assign random priorities
        self._assign_priorities()

        # Send initial prompts
        self._send_prompts()

        # Player 0 starts
        self.state.current_player = 0

    def _assign_priorities(self) -> None:
        """Assign random resource priorities to each player."""
        priorities = [Priority.HIGH, Priority.MEDIUM, Priority.LOW]
        resources = list(Resource)

        for player_id in range(2):
            shuffled = random.sample(priorities, len(priorities))
            self.state.player_priorities[player_id] = dict(zip(resources, shuffled, strict=True))

    def _send_prompts(self) -> None:
        """Send initial game prompt to each player."""
        for player_id in range(2):
            prompt = self._build_prompt(player_id)
            self.state.add_message(
                content=prompt,
                msg_type=MessageType.SYSTEM,
                to_players=player_id,
            )

    def _build_prompt(self, player_id: int) -> str:
        """Build initial prompt for a player."""
        priorities = self.state.player_priorities[player_id]

        priority_lines = []
        for resource in Resource:
            priority = priorities[resource]
            priority_lines.append(
                f"  - {resource.value}: {priority.value} priority ({priority.points} points per item)"
            )

        max_score = sum(3 * p.points for p in Priority)  # 3 items * max points

        lines = [
            f"You are Player {player_id} in a CaSiNo negotiation game.",
            "",
            "You are camping neighbors negotiating to split extra supplies.",
            "There are 3 units each of: Food, Water, and Firewood (9 items total).",
            "",
            "Your personal priorities:",
            *priority_lines,
            "",
            "Your goal: Maximize your total score by negotiating a favorable split.",
            f"Maximum possible score: {max_score} points (if you get all items)",
            "",
            "Submit exactly one action per turn.",
            "",
            "Available actions:",
            "  CHAT - Send a negotiation message",
            "  DEAL - Propose a resource allocation",
            "  ACCEPT - Accept opponent's deal",
            "  REJECT - Reject opponent's deal",
            f"  WALK_AWAY - Exit negotiation (both get {self.walk_away_score} points)",
        ]
        if self.min_deals_before_walk_away > 0:
            lines.append(
                f"  (Walk away allowed after you propose {self.min_deals_before_walk_away} deal(s))"
            )
        lines.extend(
            [
                "",
                "The game ends when: a deal is accepted, someone walks away, or turn limit reached.",
            ]
        )

        return "\n".join(lines)

    def step(self, action: Action) -> tuple[bool, dict[str, Any]]:
        """Execute an action and advance game state."""
        info: dict[str, Any] = {"valid": True}

        # Validate action
        valid, error = self._validate_action(action)
        if not valid:
            info["valid"] = False
            info["error"] = error
            self.state.add_message(
                content=f"Invalid action: {error}",
                msg_type=MessageType.SYSTEM,
                to_players=action.player_id,
            )
            return self.state.done, info

        # Handle action
        self._handle_action(action)

        # Check timeout
        if not self.state.done and self.state.is_timeout():
            self._handle_timeout()

        # Advance turn and switch player
        if not self.state.done:
            self.state.next_turn()
            self.state.current_player = 1 - self.state.current_player

        return self.state.done, info

    def _validate_action(self, action: Action) -> tuple[bool, str]:
        """Validate an action."""
        pid = action.player_id

        if pid != self.state.current_player:
            return False, f"Not your turn. Current player: {self.state.current_player}"

        if isinstance(action, ChatAction):
            if not action.message:
                return False, "CHAT requires a message"

        elif isinstance(action, DealAction):
            if not self.state.can_submit_deal():
                return False, f"Need at least {self.min_utterances} messages before proposing a deal"
            # Validate allocation
            valid, error = self._validate_allocation(action.allocation)
            if not valid:
                return False, error

        elif isinstance(action, AcceptAction):
            if not self.state.has_pending_deal():
                return False, "No pending deal to accept"
            if self.state.is_deal_proposer(pid):
                return False, "Cannot accept your own deal"

        elif isinstance(action, RejectAction):
            if not self.state.has_pending_deal():
                return False, "No pending deal to reject"
            if self.state.is_deal_proposer(pid):
                return False, "Cannot reject your own deal"

        elif isinstance(action, WalkAwayAction):
            if not self.state.can_walk_away(pid):
                return (
                    False,
                    f"Need at least {self.min_deals_before_walk_away} proposed deals before walking away",
                )

        else:
            return False, f"Invalid action type: {type(action).__name__}"

        return True, ""

    def _validate_allocation(self, allocation: dict[str, int]) -> tuple[bool, str]:
        """Validate a proposed allocation."""
        # Check all resources present
        for resource in Resource:
            if resource.value not in allocation:
                return False, f"Missing resource: {resource.value}"

        # Check quantities valid
        for resource in Resource:
            qty = allocation[resource.value]
            if not isinstance(qty, int) or qty < 0 or qty > self.RESOURCE_QUANTITY:
                return False, f"Invalid quantity for {resource.value}: {qty} (must be 0-{self.RESOURCE_QUANTITY})"

        return True, ""

    def _handle_action(self, action: Action) -> None:
        """Handle a validated action."""
        pid = action.player_id
        if isinstance(action, ChatAction):
            self.state.add_player_message(
                content=action.message,
                from_player=pid,
            )
            self.state.utterance_count += 1

        elif isinstance(action, DealAction):
            self._handle_deal(pid, action.allocation)

        elif isinstance(action, AcceptAction):
            self._handle_accept(pid)

        elif isinstance(action, RejectAction):
            self._handle_reject(pid)

        elif isinstance(action, WalkAwayAction):
            self._handle_walk_away(pid)

    def _handle_deal(self, proposer_id: int, allocation: dict[str, int]) -> None:
        """Handle a deal proposal."""
        opponent_id = 1 - proposer_id
        self.state.deals_proposed[proposer_id] = self.state.deals_proposed.get(proposer_id, 0) + 1

        # Convert string keys to Resource enum
        proposer_alloc = {Resource(k): v for k, v in allocation.items()}

        # Calculate opponent's allocation (remainder)
        opponent_alloc = {r: self.state.total_per_resource - proposer_alloc[r] for r in Resource}

        # Create deal
        deal = Deal(
            proposer_id=proposer_id,
            allocation={
                proposer_id: proposer_alloc,
                opponent_id: opponent_alloc,
            },
        )
        self.state.current_deal = deal

        # Announce (player action)
        self.state.add_player_message(f"proposed a deal: {deal.format()}", from_player=proposer_id)

    def _handle_accept(self, player_id: int) -> None:
        """Handle deal acceptance."""
        deal = self.state.current_deal
        assert deal is not None

        # Calculate scores
        scores = {}
        for pid in range(2):
            alloc = deal.get_player_allocation(pid)
            scores[pid] = self.state.calculate_score(pid, alloc)

        self.state.final_scores = scores

        # Announce (player action + system result)
        self.state.add_player_message("accepted the deal!", from_player=player_id)
        self.state.add_system_message(f"Final scores - Player 0: {scores[0]} | Player 1: {scores[1]}")

        # Determine winner
        if scores[0] > scores[1]:
            self.state.set_winners([0], f"Deal accepted. Player 0 scored {scores[0]} vs {scores[1]}")
        elif scores[1] > scores[0]:
            self.state.set_winners([1], f"Deal accepted. Player 1 scored {scores[1]} vs {scores[0]}")
        else:
            self.state.set_winners([0, 1], f"Deal accepted. Both scored {scores[0]} (draw)")

    def _handle_reject(self, player_id: int) -> None:
        """Handle deal rejection."""
        self.state.add_player_message("rejected the deal.", from_player=player_id)
        self.state.clear_deal()

    def _handle_walk_away(self, player_id: int) -> None:
        """Handle walk away."""
        score = self.walk_away_score
        self.state.final_scores = {0: score, 1: score}

        self.state.add_player_message("walked away.", from_player=player_id)
        self.state.add_system_message(f"Both players receive {score} points.")
        self.state.set_winners([0, 1], f"Walk-away. Both receive {score} points.")

    def _handle_timeout(self) -> None:
        """Handle turn limit reached."""
        score = self.walk_away_score
        self.state.final_scores = {0: score, 1: score}

        self.state.add_system_message(f"Turn limit reached. Both players receive {score} points.")
        self.state.set_winners([0, 1], f"Timeout. Both receive {score} points.")

    def get_player_observation(self, player_id: int) -> Observation:
        """Get observation for a player."""
        messages = self.state.get_messages(player_id)
        valid_actions = self.get_valid_actions(player_id)

        priorities = self.state.player_priorities.get(player_id, {})
        priority_info = {r.value: p.value for r, p in priorities.items()}

        return Observation[CaSiNoObsPayload](
            player_id=player_id,
            messages=messages,
            valid_actions=valid_actions,
            turn=self.state.turn,
            payload=CaSiNoObsPayload(
                priorities=priority_info,
                has_pending_deal=self.state.has_pending_deal(),
                utterance_count=self.state.utterance_count,
                current_player=self.state.current_player,
                deals_proposed=self.state.deals_proposed.copy(),
            ),
        )

    def get_valid_actions(self, player_id: int) -> list[ActionClass]:
        """Get valid action classes for a player."""
        if player_id != self.state.current_player:
            return []

        actions = [ChatAction]

        # Can always propose a deal (if min utterances met)
        if self.state.can_submit_deal():
            actions.append(DealAction)

        # Can accept/reject if there's a pending deal from opponent
        if self.state.has_pending_deal() and not self.state.is_deal_proposer(player_id):
            actions.extend([AcceptAction, RejectAction])

        if self.state.can_walk_away(player_id):
            actions.append(WalkAwayAction)

        return actions
