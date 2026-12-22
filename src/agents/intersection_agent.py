"""Agent autonome responsable de la gestion d'une intersection et de ses feux."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from src.agents.exceptions import (
    ConfigurationAgentInvalideError,
    ConflitFeuxError,
    TransitionPhaseInvalideError,
)
from src.agents.vehicle import EtatVehicule
from src.agents.vehicle_manager import GestionnaireVehicules
from src.environment import Direction, ElementInexistantError, ReseauRoutier


class EtatFeu(str, Enum):
    """États possibles d'un feu de circulation pour une direction donnée."""

    VERT = "VERT"
    ORANGE = "ORANGE"
    ROUGE = "ROUGE"


class PhaseCirculation(str, Enum):
    """Phases cycliques d'une intersection garantissant l'absence de conflit orthogonal.

    Cycle des transitions valides :
        NORD_SUD_VERT -> NORD_SUD_ORANGE -> EST_OUEST_VERT -> EST_OUEST_ORANGE -> NORD_SUD_VERT
    """

    NORD_SUD_VERT = "NORD_SUD_VERT"
    NORD_SUD_ORANGE = "NORD_SUD_ORANGE"
    EST_OUEST_VERT = "EST_OUEST_VERT"
    EST_OUEST_ORANGE = "EST_OUEST_ORANGE"

    def est_phase_verte(self) -> bool:
        """Indique si la phase correspond à un feu vert."""
        return self in {PhaseCirculation.NORD_SUD_VERT, PhaseCirculation.EST_OUEST_VERT}

    def est_phase_orange(self) -> bool:
        """Indique si la phase correspond à une phase de transition orange."""
        return self in {PhaseCirculation.NORD_SUD_ORANGE, PhaseCirculation.EST_OUEST_ORANGE}


TRANSITIONS_VALIDES: dict[PhaseCirculation, PhaseCirculation] = {
    PhaseCirculation.NORD_SUD_VERT: PhaseCirculation.NORD_SUD_ORANGE,
    PhaseCirculation.NORD_SUD_ORANGE: PhaseCirculation.EST_OUEST_VERT,
    PhaseCirculation.EST_OUEST_VERT: PhaseCirculation.EST_OUEST_ORANGE,
    PhaseCirculation.EST_OUEST_ORANGE: PhaseCirculation.NORD_SUD_VERT,
}


def feux_pour_phase(phase: PhaseCirculation) -> dict[Direction, EtatFeu]:
    """Retourne l'état des feux par direction correspondant à une phase donnée."""
    mapping: dict[PhaseCirculation, dict[Direction, EtatFeu]] = {
        PhaseCirculation.NORD_SUD_VERT: {
            Direction.NORD: EtatFeu.VERT,
            Direction.SUD: EtatFeu.VERT,
            Direction.EST: EtatFeu.ROUGE,
            Direction.OUEST: EtatFeu.ROUGE,
        },
        PhaseCirculation.NORD_SUD_ORANGE: {
            Direction.NORD: EtatFeu.ORANGE,
            Direction.SUD: EtatFeu.ORANGE,
            Direction.EST: EtatFeu.ROUGE,
            Direction.OUEST: EtatFeu.ROUGE,
        },
        PhaseCirculation.EST_OUEST_VERT: {
            Direction.NORD: EtatFeu.ROUGE,
            Direction.SUD: EtatFeu.ROUGE,
            Direction.EST: EtatFeu.VERT,
            Direction.OUEST: EtatFeu.VERT,
        },
        PhaseCirculation.EST_OUEST_ORANGE: {
            Direction.NORD: EtatFeu.ROUGE,
            Direction.SUD: EtatFeu.ROUGE,
            Direction.EST: EtatFeu.ORANGE,
            Direction.OUEST: EtatFeu.ORANGE,
        },
    }
    return dict(mapping[phase])


def valider_absence_conflit(feux: dict[Direction, EtatFeu]) -> None:
    """Vérifie qu'aucune paire de directions orthogonales n'est simultanément non-rouge."""
    axe_ns_actif = any(
        feux.get(d, EtatFeu.ROUGE) != EtatFeu.ROUGE
        for d in (Direction.NORD, Direction.SUD)
    )
    axe_eo_actif = any(
        feux.get(d, EtatFeu.ROUGE) != EtatFeu.ROUGE
        for d in (Direction.EST, Direction.OUEST)
    )
    if axe_ns_actif and axe_eo_actif:
        raise ConflitFeuxError(
            "Combinaison de feux incompatible : les axes Nord-Sud et Est-Ouest "
            "ne peuvent pas être actifs simultanément."
        )


@dataclass(frozen=True)
class PerceptionLocale:
    """Instantané des informations locales perçues par un agent d'intersection."""

    intersection_id: str
    routes_entrantes: tuple[str, ...]
    routes_sortantes: tuple[str, ...]
    vehicules_en_attente_par_direction: dict[Direction, int]
    phase_actuelle: PhaseCirculation
    temps_ecoule_phase: float


@dataclass
class AgentIntersection:
    """Agent autonome gérant les feux et les phases d'une intersection donnée."""

    id: str
    intersection_id: str
    reseau: ReseauRoutier
    phase_actuelle: PhaseCirculation = PhaseCirculation.NORD_SUD_VERT
    duree_min_vert: float = 5.0
    duree_max_vert: float = 30.0
    duree_orange: float = 3.0
    temps_ecoule_phase: float = 0.0
    feux: dict[Direction, EtatFeu] = field(init=False)
    derniere_perception: Optional[PerceptionLocale] = field(default=None, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ConfigurationAgentInvalideError("L'identifiant de l'agent ne peut pas être vide.")
        if not isinstance(self.intersection_id, str) or not self.intersection_id.strip():
            raise ConfigurationAgentInvalideError("L'identifiant de l'intersection ne peut pas être vide.")

        try:
            self.reseau.obtenir_intersection(self.intersection_id)
        except ElementInexistantError as exc:
            raise ConfigurationAgentInvalideError(
                f"Agent '{self.id}' : l'intersection '{self.intersection_id}' n'existe pas dans le réseau."
            ) from exc

        for nom, valeur in (
            ("duree_min_vert", self.duree_min_vert),
            ("duree_max_vert", self.duree_max_vert),
            ("duree_orange", self.duree_orange),
        ):
            if not math.isfinite(valeur) or valeur <= 0:
                raise ConfigurationAgentInvalideError(
                    f"Agent '{self.id}' : '{nom}' doit être > 0 et fini (reçu {valeur})."
                )

        if self.duree_max_vert < self.duree_min_vert:
            raise ConfigurationAgentInvalideError(
                f"Agent '{self.id}' : duree_max_vert ({self.duree_max_vert}) "
                f"doit être >= duree_min_vert ({self.duree_min_vert})."
            )
        if not math.isfinite(self.temps_ecoule_phase) or self.temps_ecoule_phase < 0:
            raise ConfigurationAgentInvalideError(
                f"Agent '{self.id}' : temps_ecoule_phase doit être >= 0 et fini."
            )

        self.feux = feux_pour_phase(self.phase_actuelle)
        valider_absence_conflit(self.feux)

    def transitionner_vers(self, nouvelle_phase: PhaseCirculation) -> None:
        """Effectue une transition vers `nouvelle_phase` si elle est valide et autorisée par la durée."""
        phase_attendue = TRANSITIONS_VALIDES[self.phase_actuelle]
        if nouvelle_phase != phase_attendue:
            raise TransitionPhaseInvalideError(
                f"Agent '{self.id}' : transition interdite de {self.phase_actuelle.value} "
                f"vers {nouvelle_phase.value} (attendu : {phase_attendue.value})."
            )

        if self.phase_actuelle.est_phase_verte() and self.temps_ecoule_phase < self.duree_min_vert:
            raise TransitionPhaseInvalideError(
                f"Agent '{self.id}' : durée minimale du feu vert non atteinte "
                f"({self.temps_ecoule_phase:.2f}s < {self.duree_min_vert:.2f}s)."
            )

        if self.phase_actuelle.est_phase_orange() and self.temps_ecoule_phase < self.duree_orange:
            raise TransitionPhaseInvalideError(
                f"Agent '{self.id}' : durée de la phase orange non atteinte "
                f"({self.temps_ecoule_phase:.2f}s < {self.duree_orange:.2f}s)."
            )

        nouveaux_feux = feux_pour_phase(nouvelle_phase)
        valider_absence_conflit(nouveaux_feux)
        self.phase_actuelle = nouvelle_phase
        self.feux = nouveaux_feux
        self.temps_ecoule_phase = 0.0

    def mettre_a_jour(self, dt: float) -> None:
        """Fait avancer le temps interne de l'agent et applique les transitions obligatoires."""
        if not math.isfinite(dt) or dt <= 0:
            raise ConfigurationAgentInvalideError(
                f"Le pas de temps dt doit être > 0 et fini (reçu {dt})."
            )

        self.temps_ecoule_phase += dt

        if self.phase_actuelle.est_phase_orange() and self.temps_ecoule_phase >= self.duree_orange:
            self.transitionner_vers(TRANSITIONS_VALIDES[self.phase_actuelle])
        elif self.phase_actuelle.est_phase_verte() and self.temps_ecoule_phase >= self.duree_max_vert:
            self.transitionner_vers(TRANSITIONS_VALIDES[self.phase_actuelle])

    def percevoir(
        self, gestionnaire_vehicules: Optional[GestionnaireVehicules] = None
    ) -> PerceptionLocale:
        """Collecte les informations locales autour de l'intersection associée."""
        routes_entrantes = self.reseau.obtenir_routes_entrantes(self.intersection_id)
        routes_sortantes = self.reseau.obtenir_routes_sortantes(self.intersection_id)

        compteurs: dict[Direction, int] = {d: 0 for d in Direction}
        if gestionnaire_vehicules is not None:
            for route in routes_entrantes:
                actifs = [
                    v
                    for v in gestionnaire_vehicules.vehicules_sur_route(route.id)
                    if v.etat != EtatVehicule.ARRIVE
                ]
                compteurs[route.direction] += len(actifs)

        perception = PerceptionLocale(
            intersection_id=self.intersection_id,
            routes_entrantes=tuple(r.id for r in routes_entrantes),
            routes_sortantes=tuple(r.id for r in routes_sortantes),
            vehicules_en_attente_par_direction=compteurs,
            phase_actuelle=self.phase_actuelle,
            temps_ecoule_phase=self.temps_ecoule_phase,
        )
        self.derniere_perception = perception
        return perception

    def decider(self, perception: PerceptionLocale) -> Optional[PhaseCirculation]:
        """Prend une décision locale simple basée sur les durées et l'attente locale.

        Retourne la prochaine phase souhaitée ou `None` si la phase courante est maintenue.
        """
        if self.phase_actuelle.est_phase_orange():
            if self.temps_ecoule_phase >= self.duree_orange:
                return TRANSITIONS_VALIDES[self.phase_actuelle]
            return None

        if self.temps_ecoule_phase >= self.duree_max_vert:
            return TRANSITIONS_VALIDES[self.phase_actuelle]

        if self.temps_ecoule_phase < self.duree_min_vert:
            return None

        # Si l'axe vert est vide et que l'axe rouge a du trafic, basculer vers l'orange
        compteurs = perception.vehicules_en_attente_par_direction
        attente_ns = compteurs[Direction.NORD] + compteurs[Direction.SUD]
        attente_eo = compteurs[Direction.EST] + compteurs[Direction.OUEST]

        if self.phase_actuelle == PhaseCirculation.NORD_SUD_VERT and attente_ns == 0 and attente_eo > 0:
            return TRANSITIONS_VALIDES[self.phase_actuelle]
        if self.phase_actuelle == PhaseCirculation.EST_OUEST_VERT and attente_eo == 0 and attente_ns > 0:
            return TRANSITIONS_VALIDES[self.phase_actuelle]

        return None
