"""
Battle strategy AI – evaluates territories and suggests optimal attack
and defence actions for a given player.

Scoring factors
---------------
- **Adjacency bonus**: owned neighbouring hexes increase the strategic
  value of a territory.
- **Vulnerability**: low-defence territories are easier to conquer.
- **Resource value**: higher XP-value territories are more attractive.
- **Opponent threat**: enemy neighbours increase urgency for defence.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

import h3

logger = logging.getLogger(__name__)


class BattleStrategyAI:
    """
    Heuristic strategy engine for territory attack/defence decisions.

    Parameters
    ----------
    territories : list[dict]
        Each dict must contain at minimum:
        ``h3_index``, ``owner_id``, ``defense_points``, ``xp_value``.
        Additional keys (``capture_count``, ``center_lat``, ``center_lng``)
        are used when available.
    user_id : int
        The ID of the player requesting strategy advice.
    """

    def __init__(self, territories: List[Dict[str, Any]], user_id: int) -> None:
        self.territories = territories
        self.user_id = user_id

        # Build a fast lookup: h3_index → territory dict
        self._index_map: Dict[str, Dict[str, Any]] = {
            t["h3_index"]: t for t in territories
        }

        # Pre-compute sets for owned / enemy / unclaimed
        self._owned: set[str] = set()
        self._enemy: set[str] = set()
        self._unclaimed: set[str] = set()

        for t in territories:
            idx = t["h3_index"]
            owner = t.get("owner_id")
            if owner == user_id:
                self._owned.add(idx)
            elif owner is not None:
                self._enemy.add(idx)
            else:
                self._unclaimed.add(idx)

    # ── Adjacency helpers ──────────────────────────────────────────────

    def _get_neighbours(self, h3_index: str) -> set[str]:
        """Return the set of immediate H3 neighbours (k=1 ring, excl. center)."""
        ring = h3.grid_disk(h3_index, 1)
        return ring - {h3_index}

    def _count_owned_neighbours(self, h3_index: str) -> int:
        """Count how many immediate neighbours are owned by the user."""
        return len(self._get_neighbours(h3_index) & self._owned)

    def _count_enemy_neighbours(self, h3_index: str) -> int:
        """Count how many immediate neighbours are owned by opponents."""
        return len(self._get_neighbours(h3_index) & self._enemy)

    # ── Territory evaluation ───────────────────────────────────────────

    def evaluate_territory(self, territory: Dict[str, Any]) -> float:
        """
        Score a territory for strategic value.

        The higher the score the more attractive it is for action (either
        attack or defence depending on ownership).

        Scoring formula
        ~~~~~~~~~~~~~~~
        ``score = adjacency_bonus + vulnerability + resource_value + threat``

        Components:
        - adjacency_bonus : owned_neighbours × 20
        - vulnerability   : (100 − defense_points) × 0.5
        - resource_value  : xp_value × 10
        - opponent_threat : enemy_neighbours × 15
        """
        h3_index = territory["h3_index"]
        defense = territory.get("defense_points", 10)
        xp_value = territory.get("xp_value", 10)

        owned_neighbours = self._count_owned_neighbours(h3_index)
        enemy_neighbours = self._count_enemy_neighbours(h3_index)

        adjacency_bonus = owned_neighbours * 20.0
        vulnerability = (100 - min(defense, 100)) * 0.5
        resource_value = xp_value * 10.0
        opponent_threat = enemy_neighbours * 15.0

        score = adjacency_bonus + vulnerability + resource_value + opponent_threat
        return round(score, 2)

    # ── Strategy suggestions ───────────────────────────────────────────

    def suggest_actions(
        self, max_suggestions: int = 3
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Generate attack and defence recommendations.

        Returns
        -------
        dict
            ``attack``  – list of up to *max_suggestions* enemy/unclaimed
                          territories to take, each with ``h3_index``,
                          ``score``, and ``reasoning``.
            ``defend``  – list of up to *max_suggestions* owned
                          territories most in need of reinforcement.
        """
        attack_candidates: List[Tuple[str, float, str]] = []
        defend_candidates: List[Tuple[str, float, str]] = []

        for t in self.territories:
            h3_index = t["h3_index"]
            owner = t.get("owner_id")
            score = self.evaluate_territory(t)
            defense = t.get("defense_points", 10)
            xp_value = t.get("xp_value", 10)

            owned_neighbours = self._count_owned_neighbours(h3_index)
            enemy_neighbours = self._count_enemy_neighbours(h3_index)

            if owner == self.user_id:
                # Consider for defence if it has enemy neighbours or low defense
                if enemy_neighbours > 0 or defense < 30:
                    reasons: List[str] = []
                    if enemy_neighbours > 0:
                        reasons.append(
                            f"{enemy_neighbours} enemy neighbour(s) nearby"
                        )
                    if defense < 30:
                        reasons.append(
                            f"low defense ({defense} pts)"
                        )
                    if xp_value > 10:
                        reasons.append(
                            f"high-value territory ({xp_value} XP)"
                        )
                    reasoning = "Defend: " + "; ".join(reasons)
                    defend_candidates.append((h3_index, score, reasoning))

            elif owner is not None:
                # Enemy territory – attack candidate
                reasons_atk: List[str] = []
                if owned_neighbours > 0:
                    reasons_atk.append(
                        f"{owned_neighbours} allied neighbour(s) for adjacency bonus"
                    )
                if defense < 30:
                    reasons_atk.append(
                        f"weakly defended ({defense} pts)"
                    )
                if xp_value > 10:
                    reasons_atk.append(
                        f"high XP reward ({xp_value})"
                    )
                if not reasons_atk:
                    reasons_atk.append("strategic expansion opportunity")
                reasoning_atk = "Attack: " + "; ".join(reasons_atk)
                attack_candidates.append((h3_index, score, reasoning_atk))

            else:
                # Unclaimed – easy capture
                reasons_unc: List[str] = ["unclaimed territory"]
                if owned_neighbours > 0:
                    reasons_unc.append(
                        f"{owned_neighbours} adjacent allied hex(es)"
                    )
                reasoning_unc = "Capture: " + "; ".join(reasons_unc)
                attack_candidates.append((h3_index, score, reasoning_unc))

        # Sort by score descending and take top suggestions
        attack_candidates.sort(key=lambda c: c[1], reverse=True)
        defend_candidates.sort(key=lambda c: c[1], reverse=True)

        attack_results = [
            {"h3_index": h, "score": s, "reasoning": r}
            for h, s, r in attack_candidates[:max_suggestions]
        ]
        defend_results = [
            {"h3_index": h, "score": s, "reasoning": r}
            for h, s, r in defend_candidates[:max_suggestions]
        ]

        return {
            "attack": attack_results,
            "defend": defend_results,
        }

    # ── Opponent analysis ──────────────────────────────────────────────

    def evaluate_opponent(
        self, opponent_territories: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Evaluate an opponent's strength based on their territory portfolio.

        Parameters
        ----------
        opponent_territories : list[dict]
            Subset of territories owned by a specific opponent.

        Returns
        -------
        dict
            ``territory_count``  – number of territories held
            ``total_defense``    – sum of defense points
            ``avg_defense``      – average defense per territory
            ``total_xp_value``   – sum of XP values across territories
            ``threat_level``     – ``"high"`` | ``"medium"`` | ``"low"``
        """
        if not opponent_territories:
            return {
                "territory_count": 0,
                "total_defense": 0,
                "avg_defense": 0.0,
                "total_xp_value": 0,
                "threat_level": "low",
            }

        territory_count = len(opponent_territories)
        total_defense = sum(
            t.get("defense_points", 10) for t in opponent_territories
        )
        avg_defense = total_defense / territory_count if territory_count else 0.0
        total_xp_value = sum(
            t.get("xp_value", 10) for t in opponent_territories
        )

        # Threat classification
        if territory_count >= 10 and avg_defense >= 40:
            threat_level = "high"
        elif territory_count >= 5 or avg_defense >= 25:
            threat_level = "medium"
        else:
            threat_level = "low"

        return {
            "territory_count": territory_count,
            "total_defense": total_defense,
            "avg_defense": round(avg_defense, 1),
            "total_xp_value": total_xp_value,
            "threat_level": threat_level,
        }
