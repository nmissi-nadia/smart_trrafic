"""Coordination coopérative entre agents d'intersection voisins."""

from __future__ import annotations

from typing import Optional

from src.agents import (
    AgentIntersection,
    GestionnaireVehicules,
    PhaseCirculation,
    TRANSITIONS_VALIDES,
    valider_absence_conflit,
)
from src.communication.bus import BusMessages
from src.communication.exceptions import (
    AgentNonEnregistreError,
    ConflitCoordinationError,
)
from src.communication.messages import Message, TypeMessage
from src.environment import Direction, ReseauRoutier


class CoordinateurTrafic:
    """Orchestre la communication et la coordination entre agents d'intersection voisins.

    Les agents ne détiennent aucune référence directe les uns vers les autres :
    tous les échanges passent par `BusMessages`, évitant ainsi toute dépendance circulaire.
    """

    def __init__(
        self,
        reseau: ReseauRoutier,
        bus: Optional[BusMessages] = None,
        seuil_congestion: int = 2,
    ) -> None:
        if seuil_congestion < 1:
            raise ConflitCoordinationError(
                f"Le seuil de congestion doit être >= 1 (reçu {seuil_congestion})."
            )
        self._reseau = reseau
        self._bus = bus if bus is not None else BusMessages()
        self._seuil_congestion = seuil_congestion
        self._agents: dict[str, AgentIntersection] = {}
        self._intersection_vers_agent: dict[str, str] = {}

    @property
    def bus(self) -> BusMessages:
        """Retourne le bus de messages utilisé par le coordinateur."""
        return self._bus

    @property
    def agents(self) -> dict[str, AgentIntersection]:
        """Retourne une copie du dictionnaire des agents enregistrés."""
        return dict(self._agents)

    def enregistrer_agent(self, agent: AgentIntersection) -> None:
        """Enregistre un agent d'intersection et l'inscrit sur le bus de messages."""
        if agent.id in self._agents:
            raise ConflitCoordinationError(
                f"Un agent avec l'identifiant '{agent.id}' est déjà enregistré."
            )
        if agent.intersection_id in self._intersection_vers_agent:
            existant = self._intersection_vers_agent[agent.intersection_id]
            raise ConflitCoordinationError(
                f"L'intersection '{agent.intersection_id}' est déjà gérée par '{existant}'."
            )
        self._agents[agent.id] = agent
        self._intersection_vers_agent[agent.intersection_id] = agent.id
        self._bus.enregistrer_agent(agent.id)

    def obtenir_agents_voisins(self, agent_id: str) -> list[str]:
        """Identifie les agents associés aux intersections voisines (amont et aval)."""
        if agent_id not in self._agents:
            raise AgentNonEnregistreError(f"Agent '{agent_id}' inconnu du coordinateur.")

        intersection_id = self._agents[agent_id].intersection_id
        voisins_ids: set[str] = set()

        for voisin_aval in self._reseau.obtenir_voisins(intersection_id):
            if voisin_aval.id in self._intersection_vers_agent:
                voisins_ids.add(self._intersection_vers_agent[voisin_aval.id])

        for route_entrante in self._reseau.obtenir_routes_entrantes(intersection_id):
            if route_entrante.origine_id in self._intersection_vers_agent:
                voisins_ids.add(self._intersection_vers_agent[route_entrante.origine_id])

        voisins_ids.discard(agent_id)
        return sorted(voisins_ids)

    def diffuser_etat_trafic(
        self,
        agent_id: str,
        gestionnaire_vehicules: Optional[GestionnaireVehicules] = None,
        horodatage: float = 0.0,
    ) -> list[Message]:
        """Permet à un agent de percevoir son état local et de le partager à ses voisins."""
        if agent_id not in self._agents:
            raise AgentNonEnregistreError(f"Agent '{agent_id}' inconnu du coordinateur.")

        agent = self._agents[agent_id]
        perception = agent.percevoir(gestionnaire_vehicules)
        total_attente = sum(perception.vehicules_en_attente_par_direction.values())
        voisins = self.obtenir_agents_voisins(agent_id)

        messages_envoyes: list[Message] = []
        for voisin_id in voisins:
            msg_etat = Message(
                expediteur_id=agent.id,
                destinataire_id=voisin_id,
                type_message=TypeMessage.ETAT_TRAFIC,
                contenu={
                    "intersection_id": agent.intersection_id,
                    "phase": perception.phase_actuelle.value,
                    "vehicules_en_attente": total_attente,
                    "details_directions": {
                        d.value: n
                        for d, n in perception.vehicules_en_attente_par_direction.items()
                    },
                },
                horodatage=horodatage,
            )
            self._bus.envoyer(msg_etat)
            messages_envoyes.append(msg_etat)

            if total_attente >= self._seuil_congestion:
                msg_prio = Message(
                    expediteur_id=agent.id,
                    destinataire_id=voisin_id,
                    type_message=TypeMessage.DEMANDE_PRIORITE,
                    contenu={
                        "intersection_id": agent.intersection_id,
                        "vehicules_en_attente": total_attente,
                        "phase_souhaitee": perception.phase_actuelle.value,
                    },
                    horodatage=horodatage,
                )
                self._bus.envoyer(msg_prio)
                messages_envoyes.append(msg_prio)

        return messages_envoyes

    def coordonner_etape(
        self,
        gestionnaire_vehicules: Optional[GestionnaireVehicules] = None,
        horodatage: float = 0.0,
    ) -> dict[str, Optional[PhaseCirculation]]:
        """Exécute un cycle complet de communication et de décision coordonnée.

        Chaque agent reste seul maître de son état et ne modifie jamais celui d'un autre.
        """
        # 1. Perception locale et diffusion aux voisins
        perceptions = {}
        for agent_id in sorted(self._agents.keys()):
            agent = self._agents[agent_id]
            perceptions[agent_id] = agent.percevoir(gestionnaire_vehicules)
            self.diffuser_etat_trafic(
                agent_id,
                gestionnaire_vehicules=gestionnaire_vehicules,
                horodatage=horodatage,
            )

        # 2. Réception des messages et propositions de décision
        propositions: dict[str, Optional[PhaseCirculation]] = {}
        messages_recus_par_agent: dict[str, list[Message]] = {}
        for agent_id in sorted(self._agents.keys()):
            agent = self._agents[agent_id]
            messages_recus = self._bus.recevoir(agent_id)
            messages_recus_par_agent[agent_id] = messages_recus
            propositions[agent_id] = self._evaluer_decision_coordonnee(
                agent=agent,
                perception=perceptions[agent_id],
                messages_recus=messages_recus,
            )

        # 3. Application des transitions par chaque agent sur lui-même uniquement
        transitions_appliquees: dict[str, Optional[PhaseCirculation]] = {}
        for agent_id, phase_cible in propositions.items():
            agent = self._agents[agent_id]
            if phase_cible is not None and self._peut_transitionner(agent):
                agent.transitionner_vers(phase_cible)
                transitions_appliquees[agent_id] = phase_cible
            else:
                transitions_appliquees[agent_id] = None

        self.valider_coherence_globale()
        return transitions_appliquees

    def _evaluer_decision_coordonnee(
        self,
        agent: AgentIntersection,
        perception: object,
        messages_recus: list[Message],
    ) -> Optional[PhaseCirculation]:
        """Applique les règles simples de coordination à partir des messages reçus."""
        decision_locale = agent.decider(perception)  # type: ignore[arg-type]

        # Recherche d'une demande de priorité d'un voisin plus chargé
        charge_locale = sum(perception.vehicules_en_attente_par_direction.values())  # type: ignore[attr-defined]
        priorite_voisin_critique = any(
            msg.type_message == TypeMessage.DEMANDE_PRIORITE
            and int(msg.contenu.get("vehicules_en_attente", 0)) > charge_locale
            for msg in messages_recus
        )

        if priorite_voisin_critique and agent.phase_actuelle.est_phase_verte():
            if self._peut_transitionner(agent) and charge_locale == 0:
                return TRANSITIONS_VALIDES[agent.phase_actuelle]

        return decision_locale

    @staticmethod
    def _peut_transitionner(agent: AgentIntersection) -> bool:
        """Vérifie si les contraintes de durée de l'agent autorisent une transition."""
        if agent.phase_actuelle.est_phase_verte():
            return agent.temps_ecoule_phase >= agent.duree_min_vert
        return agent.temps_ecoule_phase >= agent.duree_orange

    def valider_coherence_globale(self) -> None:
        """Vérifie qu'après coordination tous les agents respectent l'absence de conflit."""
        for agent in self._agents.values():
            valider_absence_conflit(agent.feux)
