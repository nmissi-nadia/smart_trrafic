"""Stratégie classique déterministe à cycle fixe (baseline sans apprentissage)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from src.agents import AgentIntersection, PhaseCirculation, TRANSITIONS_VALIDES
from src.environment import ReseauRoutier
from src.simulation.exceptions import ConfigurationSimulationInvalideError


@dataclass(frozen=True)
class StrategieCycleFixe:
    """Stratégie de contrôle des feux à durées fixes et déterministes.

    Chaque axe (Nord-Sud, puis Est-Ouest) dispose d'une durée de feu vert fixe
    suivie d'une phase de transition orange fixe.
    """

    duree_vert: float = 10.0
    duree_orange: float = 3.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.duree_vert) or self.duree_vert <= 0:
            raise ConfigurationSimulationInvalideError(
                f"La durée du feu vert doit être > 0 et finie (reçu {self.duree_vert})."
            )
        if not math.isfinite(self.duree_orange) or self.duree_orange <= 0:
            raise ConfigurationSimulationInvalideError(
                f"La durée du feu orange doit être > 0 et finie (reçu {self.duree_orange})."
            )

    @property
    def duree_cycle_complet(self) -> float:
        """Retourne la durée totale d'un cycle complet (2 phases vertes + 2 phases oranges)."""
        return 2.0 * (self.duree_vert + self.duree_orange)

    def creer_agent(
        self,
        agent_id: str,
        intersection_id: str,
        reseau: ReseauRoutier,
        phase_initiale: PhaseCirculation = PhaseCirculation.NORD_SUD_VERT,
    ) -> AgentIntersection:
        """Instancie un AgentIntersection configuré pour le cycle fixe."""
        return AgentIntersection(
            id=agent_id,
            intersection_id=intersection_id,
            reseau=reseau,
            phase_actuelle=phase_initiale,
            duree_min_vert=self.duree_vert,
            duree_max_vert=self.duree_vert,
            duree_orange=self.duree_orange,
        )

    def decider_phase(self, agent: AgentIntersection) -> PhaseCirculation | None:
        """Retourne la phase suivante uniquement lorsque la durée fixe est atteinte."""
        if agent.phase_actuelle.est_phase_verte() and agent.temps_ecoule_phase >= self.duree_vert:
            return TRANSITIONS_VALIDES[agent.phase_actuelle]
        if agent.phase_actuelle.est_phase_orange() and agent.temps_ecoule_phase >= self.duree_orange:
            return TRANSITIONS_VALIDES[agent.phase_actuelle]
        return None
