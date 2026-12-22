"""Gestionnaire de flotte de véhicules et prévention des superpositions sur les voies."""

from __future__ import annotations

import math
from typing import Optional

from src.agents.exceptions import (
    CollisionVoieError,
    DeplacementInvalideError,
    PositionVehiculeInvalideError,
    VehiculeDupliqueError,
)
from src.agents.vehicle import EtatVehicule, Vehicule
from src.environment import ReseauRoutier


class GestionnaireVehicules:
    """Centralise les véhicules du réseau et garantit l'absence de superposition sur les voies."""

    def __init__(self, reseau: ReseauRoutier, distance_securite: float = 0.0) -> None:
        if not math.isfinite(distance_securite) or distance_securite < 0:
            raise PositionVehiculeInvalideError(
                f"La distance de sécurité doit être finie et >= 0 (reçu {distance_securite})."
            )
        self._reseau = reseau
        self._distance_securite = distance_securite
        self._vehicules: dict[str, Vehicule] = {}

    @property
    def vehicules(self) -> dict[str, Vehicule]:
        """Retourne une copie du dictionnaire des véhicules indexés par ID."""
        return dict(self._vehicules)

    def ajouter_vehicule(self, vehicule: Vehicule) -> None:
        """Ajoute un véhicule après validation de son ID, de sa position et de la voie."""
        if vehicule.id in self._vehicules:
            raise VehiculeDupliqueError(
                f"Un véhicule avec l'identifiant '{vehicule.id}' existe déjà."
            )

        vehicule.valider_dans_reseau(self._reseau)
        self._verifier_absence_superposition(vehicule)
        self._vehicules[vehicule.id] = vehicule

    def obtenir_vehicule(self, vehicule_id: str) -> Vehicule:
        """Retourne le véhicule correspondant à `vehicule_id`."""
        if vehicule_id not in self._vehicules:
            raise DeplacementInvalideError(
                f"Le véhicule '{vehicule_id}' est introuvable."
            )
        return self._vehicules[vehicule_id]

    def vehicules_sur_route(
        self, route_id: str, voie_index: Optional[int] = None
    ) -> list[Vehicule]:
        """Retourne les véhicules actuellement présents sur une route (et optionnellement une voie)."""
        return [
            v
            for v in self._vehicules.values()
            if v.route_id == route_id and (voie_index is None or v.voie_index == voie_index)
        ]

    def deplacer_vehicule(
        self,
        vehicule_id: str,
        distance: float,
        route_suivante_id: Optional[str] = None,
        voie_suivante_index: int = 0,
    ) -> None:
        """Déplace un véhicule en annulant la transition en cas de superposition sur la voie."""
        vehicule = self.obtenir_vehicule(vehicule_id)

        etat_precedent = (
            vehicule.route_id,
            vehicule.voie_index,
            vehicule.progression,
            vehicule.direction,
            vehicule.etat,
        )

        vehicule.deplacer(
            distance=distance,
            reseau=self._reseau,
            route_suivante_id=route_suivante_id,
            voie_suivante_index=voie_suivante_index,
        )

        try:
            self._verifier_absence_superposition(vehicule)
        except CollisionVoieError:
            (
                vehicule.route_id,
                vehicule.voie_index,
                vehicule.progression,
                vehicule.direction,
                vehicule.etat,
            ) = etat_precedent
            raise

    def tous_arrives(self) -> bool:
        """Indique si tous les véhicules enregistrés sont arrivés à destination."""
        return bool(self._vehicules) and all(
            v.est_arrive() for v in self._vehicules.values()
        )

    def _verifier_absence_superposition(self, cible: Vehicule) -> None:
        """Vérifie qu'aucun autre véhicule actif n'occupe la même position/zone de sécurité."""
        if cible.etat == EtatVehicule.ARRIVE:
            return

        for autre in self._vehicules.values():
            if autre.id == cible.id or autre.etat == EtatVehicule.ARRIVE:
                continue
            if autre.route_id != cible.route_id or autre.voie_index != cible.voie_index:
                continue

            ecart = abs(autre.progression - cible.progression)
            if ecart <= self._distance_securite or math.isclose(ecart, 0.0):
                raise CollisionVoieError(
                    f"Superposition détectée sur '{cible.route_id}' (voie {cible.voie_index}) "
                    f"entre '{cible.id}' (pos={cible.progression}) et '{autre.id}' (pos={autre.progression})."
                )
