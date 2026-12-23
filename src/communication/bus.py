"""Bus de communication asynchrone découplant les échanges entre agents."""

from __future__ import annotations

from collections import deque

from src.communication.exceptions import (
    AgentNonEnregistreError,
    DestinataireInvalideError,
)
from src.communication.messages import Message


class BusMessages:
    """Centralise l'envoi et la réception des messages entre agents enregistrés."""

    def __init__(self) -> None:
        self._boites: dict[str, deque[Message]] = {}
        self._historique: list[Message] = []

    @property
    def agents_enregistres(self) -> set[str]:
        """Retourne l'ensemble des identifiants d'agents enregistrés sur le bus."""
        return set(self._boites.keys())

    @property
    def historique(self) -> list[Message]:
        """Retourne une copie de l'historique complet des messages transmis."""
        return list(self._historique)

    def enregistrer_agent(self, agent_id: str) -> None:
        """Enregistre un agent sur le bus de communication."""
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise AgentNonEnregistreError("L'identifiant de l'agent ne peut pas être vide.")
        if agent_id not in self._boites:
            self._boites[agent_id] = deque()

    def envoyer(self, message: Message) -> None:
        """Valide l'expéditeur et le destinataire puis dépose le message dans la boîte cible."""
        if message.expediteur_id not in self._boites:
            raise AgentNonEnregistreError(
                f"Expéditeur '{message.expediteur_id}' non enregistré sur le bus."
            )
        if message.destinataire_id not in self._boites:
            raise DestinataireInvalideError(
                f"Destinataire '{message.destinataire_id}' inconnu ou non enregistré sur le bus."
            )

        self._boites[message.destinataire_id].append(message)
        self._historique.append(message)

    def recevoir(self, agent_id: str) -> list[Message]:
        """Récupère et vide l'ensemble des messages en attente pour `agent_id`."""
        if agent_id not in self._boites:
            raise AgentNonEnregistreError(
                f"Agent '{agent_id}' non enregistré sur le bus."
            )
        boite = self._boites[agent_id]
        messages = list(boite)
        boite.clear()
        return messages

    def consulter_boite(self, agent_id: str) -> list[Message]:
        """Consulte les messages en attente pour `agent_id` sans les supprimer."""
        if agent_id not in self._boites:
            raise AgentNonEnregistreError(
                f"Agent '{agent_id}' non enregistré sur le bus."
            )
        return list(self._boites[agent_id])
