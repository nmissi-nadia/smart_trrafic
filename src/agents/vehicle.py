"""Modèle de véhicule circulant sur le réseau routier urbain."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from src.agents.exceptions import (
    DeplacementInvalideError,
    PositionVehiculeInvalideError,
)
from src.environment import Direction, ElementInexistantError, Position, ReseauRoutier, Route


class EtatVehicule(str, Enum):
    """États possibles d'un véhicule dans le réseau."""

    EN_ATTENTE = "EN_ATTENTE"
    EN_CIRCULATION = "EN_CIRCULATION"
    ARRIVE = "ARRIVE"


@dataclass
class Vehicule:
    """Représente un véhicule circulant sur une voie d'une route du réseau."""

    id: str
    route_id: str
    voie_index: int
    progression: float
    destination_id: str
    direction: Direction
    etat: EtatVehicule = EtatVehicule.EN_ATTENTE
    prioritaire: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise PositionVehiculeInvalideError("L'identifiant du véhicule ne peut pas être vide.")
        if not isinstance(self.route_id, str) or not self.route_id.strip():
            raise PositionVehiculeInvalideError("L'identifiant de route du véhicule ne peut pas être vide.")
        if not isinstance(self.destination_id, str) or not self.destination_id.strip():
            raise PositionVehiculeInvalideError("L'identifiant de destination ne peut pas être vide.")
        if self.voie_index < 0:
            raise PositionVehiculeInvalideError(
                f"L'index de voie du véhicule '{self.id}' doit être >= 0 (reçu {self.voie_index})."
            )
        if not math.isfinite(self.progression) or self.progression < 0:
            raise PositionVehiculeInvalideError(
                f"La progression du véhicule '{self.id}' doit être finie et >= 0 (reçu {self.progression})."
            )
        if not isinstance(self.prioritaire, bool):
            raise PositionVehiculeInvalideError(
                f"L'attribut 'prioritaire' du véhicule '{self.id}' doit être un booléen."
            )

    def valider_dans_reseau(self, reseau: ReseauRoutier) -> Route:
        """Vérifie que la position, la voie, la direction et la destination sont valides."""
        try:
            route = reseau.obtenir_route(self.route_id)
        except ElementInexistantError as exc:
            raise PositionVehiculeInvalideError(
                f"Véhicule '{self.id}' : la route '{self.route_id}' n'existe pas dans le réseau."
            ) from exc

        try:
            reseau.obtenir_intersection(self.destination_id)
        except ElementInexistantError as exc:
            raise PositionVehiculeInvalideError(
                f"Véhicule '{self.id}' : la destination '{self.destination_id}' n'existe pas."
            ) from exc

        indices_valides = {voie.index for voie in route.voies}
        if self.voie_index not in indices_valides:
            raise PositionVehiculeInvalideError(
                f"Véhicule '{self.id}' : la voie d'index {self.voie_index} n'existe pas sur '{route.id}'."
            )

        if self.progression > route.longueur:
            raise PositionVehiculeInvalideError(
                f"Véhicule '{self.id}' : progression {self.progression} > longueur {route.longueur} de '{route.id}'."
            )

        if self.direction != route.direction:
            raise PositionVehiculeInvalideError(
                f"Véhicule '{self.id}' : direction {self.direction.value} incompatible avec "
                f"la route '{route.id}' ({route.direction.value})."
            )

        if route.destination_id == self.destination_id and math.isclose(
            self.progression, route.longueur
        ):
            self.etat = EtatVehicule.ARRIVE

        return route

    def position_spatiale(self, reseau: ReseauRoutier) -> Position:
        """Calcule la position 2D interpolée du véhicule le long de sa route actuelle."""
        route = self.valider_dans_reseau(reseau)
        origine = reseau.obtenir_intersection(route.origine_id).position
        destination = reseau.obtenir_intersection(route.destination_id).position
        ratio = self.progression / route.longueur
        x = origine.x + (destination.x - origine.x) * ratio
        y = origine.y + (destination.y - origine.y) * ratio
        return Position(x, y)

    def est_arrive(self) -> bool:
        """Indique si le véhicule a atteint sa destination finale."""
        return self.etat == EtatVehicule.ARRIVE

    def est_prioritaire(self) -> bool:
        """Indique si le véhicule est prioritaire (ambulance, police, pompiers)."""
        return self.prioritaire

    def deplacer(
        self,
        distance: float,
        reseau: ReseauRoutier,
        route_suivante_id: Optional[str] = None,
        voie_suivante_index: int = 0,
    ) -> None:
        """Fait avancer le véhicule d'une distance donnée en respectant la topologie du réseau."""
        if self.est_arrive():
            raise DeplacementInvalideError(
                f"Le véhicule '{self.id}' est déjà arrivé à destination '{self.destination_id}'."
            )
        if not math.isfinite(distance) or distance <= 0:
            raise DeplacementInvalideError(
                f"La distance de déplacement doit être strictement positive et finie (reçu {distance})."
            )

        route_actuelle = self.valider_dans_reseau(reseau)
        nouvelle_progression = self.progression + distance

        if nouvelle_progression < route_actuelle.longueur:
            self.progression = nouvelle_progression
            self.etat = EtatVehicule.EN_CIRCULATION
            return

        # Le véhicule atteint l'intersection de fin de route
        if route_actuelle.destination_id == self.destination_id:
            self.progression = route_actuelle.longueur
            self.etat = EtatVehicule.ARRIVE
            return

        # Intersection intermédiaire atteinte
        if route_suivante_id is None:
            self.progression = route_actuelle.longueur
            self.etat = EtatVehicule.EN_ATTENTE
            return

        surplus = nouvelle_progression - route_actuelle.longueur
        self._transitionner_vers_route(
            reseau=reseau,
            intersection_id=route_actuelle.destination_id,
            route_suivante_id=route_suivante_id,
            voie_suivante_index=voie_suivante_index,
            progression_initiale=surplus,
        )

    def _transitionner_vers_route(
        self,
        reseau: ReseauRoutier,
        intersection_id: str,
        route_suivante_id: str,
        voie_suivante_index: int,
        progression_initiale: float,
    ) -> None:
        """Valide et effectue le passage sur une route accessible depuis `intersection_id`."""
        routes_accessibles = {
            r.id: r for r in reseau.obtenir_routes_accessibles(intersection_id)
        }
        if route_suivante_id not in routes_accessibles:
            raise DeplacementInvalideError(
                f"Véhicule '{self.id}' : la route '{route_suivante_id}' n'est pas accessible "
                f"depuis l'intersection '{intersection_id}'."
            )

        route_suivante = routes_accessibles[route_suivante_id]
        indices_voies = {v.index for v in route_suivante.voies}
        if voie_suivante_index not in indices_voies:
            raise DeplacementInvalideError(
                f"Véhicule '{self.id}' : la voie {voie_suivante_index} n'existe pas sur '{route_suivante_id}'."
            )

        self.route_id = route_suivante.id
        self.voie_index = voie_suivante_index
        self.direction = route_suivante.direction

        if progression_initiale >= route_suivante.longueur:
            if route_suivante.destination_id == self.destination_id:
                self.progression = route_suivante.longueur
                self.etat = EtatVehicule.ARRIVE
            else:
                self.progression = route_suivante.longueur
                self.etat = EtatVehicule.EN_ATTENTE
        else:
            self.progression = progression_initiale
            self.etat = EtatVehicule.EN_CIRCULATION
