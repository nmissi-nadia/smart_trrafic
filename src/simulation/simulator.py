"""Moteur de simulation temporelle intégrant réseau, agents et véhicules."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Optional

from src.agents import (
    AgentIntersection,
    CollisionVoieError,
    EtatFeu,
    EtatVehicule,
    GestionnaireVehicules,
    PhaseCirculation,
    Vehicule,
    valider_absence_conflit,
)
from src.communication import CoordinateurTrafic
from src.environment import ReseauRoutier
from src.simulation.baseline import StrategieCycleFixe
from src.simulation.exceptions import ConfigurationSimulationInvalideError


@dataclass(frozen=True)
class InstantaneSimulation:
    """Résumé déterministe de l'état du système à un instant donné."""

    temps_total: float
    nombre_pas: int
    phases_agents: dict[str, PhaseCirculation]
    vehicules_arrives: int
    vehicules_actifs: int


class SimulateurTrafic:
    """Exécute la simulation pas à pas avec une stratégie de contrôle classique."""

    def __init__(
        self,
        reseau: ReseauRoutier,
        gestionnaire_vehicules: GestionnaireVehicules,
        agents: dict[str, AgentIntersection],
        strategie: Optional[StrategieCycleFixe] = None,
        vitesse_vehicule: float = 10.0,
        distance_securite: float = 5.0,
        coordinateur: Optional[CoordinateurTrafic] = None,
        mode_adaptatif: bool = False,
    ) -> None:
        if not math.isfinite(vitesse_vehicule) or vitesse_vehicule <= 0:
            raise ConfigurationSimulationInvalideError(
                f"La vitesse des véhicules doit être > 0 et finie (reçu {vitesse_vehicule})."
            )
        if not math.isfinite(distance_securite) or distance_securite < 0:
            raise ConfigurationSimulationInvalideError(
                f"La distance de sécurité doit être >= 0 et finie (reçu {distance_securite})."
            )
        if not agents:
            raise ConfigurationSimulationInvalideError(
                "La simulation nécessite au moins un agent d'intersection."
            )

        self._reseau = reseau
        self._gestionnaire = gestionnaire_vehicules
        self._agents = dict(agents)
        self._agents_par_intersection: dict[str, AgentIntersection] = {
            agent.intersection_id: agent for agent in agents.values()
        }
        self._strategie = strategie if strategie is not None else StrategieCycleFixe()
        self._vitesse = vitesse_vehicule
        self._distance_securite = distance_securite
        self._coordinateur = coordinateur
        self._mode_adaptatif = mode_adaptatif
        self._temps_total = 0.0
        self._nombre_pas = 0
        self._historique: list[InstantaneSimulation] = []

    @property
    def temps_total(self) -> float:
        """Retourne le temps simulé cumulé."""
        return self._temps_total

    @property
    def nombre_pas(self) -> int:
        """Retourne le nombre de pas de simulation exécutés."""
        return self._nombre_pas

    @property
    def historique(self) -> list[InstantaneSimulation]:
        """Retourne la liste des instantanés enregistrés à chaque pas."""
        return list(self._historique)

    def executer_pas(self, dt: float = 1.0) -> InstantaneSimulation:
        """Exécute un pas de simulation de durée `dt`."""
        if not math.isfinite(dt) or dt <= 0:
            raise ConfigurationSimulationInvalideError(
                f"Le pas de temps dt doit être > 0 et fini (reçu {dt})."
            )

        # 1. Mise à jour des agents d'intersection et vérification de sécurité
        for agent_id in sorted(self._agents.keys()):
            agent = self._agents[agent_id]
            agent.mettre_a_jour(dt)
            valider_absence_conflit(agent.feux)

        # 1b. Décisions adaptatives locales ou coordonnées (si activées)
        if self._coordinateur is not None:
            self._coordinateur.coordonner_etape(
                gestionnaire_vehicules=self._gestionnaire,
                horodatage=self._temps_total + dt,
            )
        elif self._mode_adaptatif:
            for agent_id in sorted(self._agents.keys()):
                agent = self._agents[agent_id]
                perception = agent.percevoir(self._gestionnaire)
                phase_cible = agent.decider(perception)
                if phase_cible is not None:
                    agent.transitionner_vers(phase_cible)
                    valider_absence_conflit(agent.feux)

        # 2. Déplacement des véhicules (de l'avant vers l'arrière sur chaque voie)
        distance_pas = self._vitesse * dt
        vehicules_actifs = [
            v for v in self._gestionnaire.vehicules.values() if not v.est_arrive()
        ]
        # Tri déterministe : route_id, voie_index, puis progression décroissante
        vehicules_actifs.sort(
            key=lambda v: (v.route_id, v.voie_index, -v.progression, v.id)
        )

        for vehicule in vehicules_actifs:
            self._avancer_vehicule(vehicule, distance_pas)

        self._temps_total += dt
        self._nombre_pas += 1

        instantane = self._creer_instantane()
        self._historique.append(instantane)
        return instantane

    def executer_cycles(self, nombre_cycles: int, dt: float = 1.0) -> list[InstantaneSimulation]:
        """Exécute un nombre donné de cycles complets de feux."""
        if nombre_cycles < 1:
            raise ConfigurationSimulationInvalideError(
                f"Le nombre de cycles doit être >= 1 (reçu {nombre_cycles})."
            )
        duree_totale = nombre_cycles * self._strategie.duree_cycle_complet
        nombre_pas = math.ceil(duree_totale / dt)
        resultats: list[InstantaneSimulation] = []
        for _ in range(nombre_pas):
            resultats.append(self.executer_pas(dt))
        return resultats

    def _avancer_vehicule(self, vehicule: Vehicule, distance_souhaitee: float) -> None:
        """Fait avancer un véhicule en respectant les feux et les véhicules devant lui."""
        route = self._reseau.obtenir_route(vehicule.route_id)
        distance_max_voie = self._distance_libre_devant(vehicule, distance_souhaitee)

        if distance_max_voie <= 0:
            vehicule.etat = EtatVehicule.EN_ATTENTE
            return

        nouvelle_progression = vehicule.progression + distance_max_voie

        # Cas 1 : reste sur la route avant la ligne d'arrêt
        if nouvelle_progression < route.longueur:
            self._gestionnaire.deplacer_vehicule(vehicule.id, distance_max_voie)
            return

        # Cas 2 : atteint l'extrémité de la route
        if route.destination_id == vehicule.destination_id:
            self._gestionnaire.deplacer_vehicule(vehicule.id, distance_max_voie)
            return

        # Vérifie l'état du feu à l'intersection de sortie de la route
        feu = self._etat_feu_pour_route(route.destination_id, route.direction)
        if feu != EtatFeu.VERT:
            # Feu rouge ou orange : arrêt strict à la ligne d'arrêt (route.longueur)
            distance_jusqu_arret = route.longueur - vehicule.progression
            if distance_jusqu_arret > 0:
                self._gestionnaire.deplacer_vehicule(vehicule.id, distance_jusqu_arret)
            vehicule.etat = EtatVehicule.EN_ATTENTE
            return

        # Feu vert : recherche la route suivante vers la destination (sans demi-tour)
        route_suivante_id = self._trouver_route_suivante(
            origine_id=route.destination_id,
            destination_finale_id=vehicule.destination_id,
            intersection_precedente_id=route.origine_id,
        )
        if route_suivante_id is None:
            distance_jusqu_arret = route.longueur - vehicule.progression
            if distance_jusqu_arret > 0:
                self._gestionnaire.deplacer_vehicule(vehicule.id, distance_jusqu_arret)
            vehicule.etat = EtatVehicule.EN_ATTENTE
            return

        try:
            self._gestionnaire.deplacer_vehicule(
                vehicule.id,
                distance_max_voie,
                route_suivante_id=route_suivante_id,
            )
        except CollisionVoieError:
            # Si la route suivante est encombrée à l'entrée, s'arrêter avant l'intersection
            distance_jusqu_arret = route.longueur - vehicule.progression
            if distance_jusqu_arret > 0:
                self._gestionnaire.deplacer_vehicule(vehicule.id, distance_jusqu_arret)
            vehicule.etat = EtatVehicule.EN_ATTENTE

    def _distance_libre_devant(self, vehicule: Vehicule, distance_souhaitee: float) -> float:
        """Calcule la distance maximale franchissable sans violer la distance de sécurité."""
        vehicules_voie = self._gestionnaire.vehicules_sur_route(
            vehicule.route_id, voie_index=vehicule.voie_index
        )
        devant = [
            autre.progression
            for autre in vehicules_voie
            if autre.id != vehicule.id
            and not autre.est_arrive()
            and autre.progression > vehicule.progression
        ]
        if not devant:
            return distance_souhaitee

        prochain_obstacle = min(devant)
        marge = prochain_obstacle - vehicule.progression - self._distance_securite - 1e-6
        return max(0.0, min(distance_souhaitee, marge))

    def _etat_feu_pour_route(self, intersection_id: str, direction: object) -> EtatFeu:
        """Retourne l'état du feu pour une direction à une intersection donnée."""
        agent = self._agents_par_intersection.get(intersection_id)
        if agent is None:
            return EtatFeu.VERT
        return agent.feux[direction]  # type: ignore[index]

    def _trouver_route_suivante(
        self,
        origine_id: str,
        destination_finale_id: str,
        intersection_precedente_id: Optional[str] = None,
    ) -> Optional[str]:
        """Recherche déterministe (BFS) de la prochaine route accessible sans demi-tour."""
        if origine_id == destination_finale_id:
            return None

        file: deque[tuple[str, Optional[str]]] = deque([(origine_id, None)])
        visites: set[str] = {origine_id}

        while file:
            courant, premiere_route = file.popleft()
            routes_accessibles = sorted(
                self._reseau.obtenir_routes_accessibles(courant),
                key=lambda r: r.id,
            )
            for route in routes_accessibles:
                if (
                    premiere_route is None
                    and intersection_precedente_id is not None
                    and route.destination_id == intersection_precedente_id
                ):
                    continue
                prochaine_etape = premiere_route if premiere_route is not None else route.id
                if route.destination_id == destination_finale_id:
                    return prochaine_etape
                if route.destination_id not in visites:
                    visites.add(route.destination_id)
                    file.append((route.destination_id, prochaine_etape))
        return None

    def _creer_instantane(self) -> InstantaneSimulation:
        """Construit un instantané immuable de l'état courant."""
        tous_vehicules = self._gestionnaire.vehicules.values()
        arrives = sum(1 for v in tous_vehicules if v.est_arrive())
        actifs = sum(1 for v in tous_vehicules if not v.est_arrive())
        return InstantaneSimulation(
            temps_total=self._temps_total,
            nombre_pas=self._nombre_pas,
            phases_agents={
                aid: self._agents[aid].phase_actuelle for aid in sorted(self._agents.keys())
            },
            vehicules_arrives=arrives,
            vehicules_actifs=actifs,
        )
