"""Définition des messages échangés entre les agents d'intersection."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from enum import Enum

from src.communication.exceptions import MessageInvalideError


class TypeMessage(str, Enum):
    """Types de messages supportés par le protocole de communication."""

    ETAT_TRAFIC = "ETAT_TRAFIC"
    DEMANDE_PRIORITE = "DEMANDE_PRIORITE"
    ACCORD_COORDINATION = "ACCORD_COORDINATION"


@dataclass(frozen=True)
class Message:
    """Message immuable échangé entre deux agents via le bus de communication."""

    expediteur_id: str
    destinataire_id: str
    type_message: TypeMessage
    contenu: dict[str, object]
    horodatage: float = 0.0
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise MessageInvalideError("L'identifiant du message ne peut pas être vide.")
        if not isinstance(self.expediteur_id, str) or not self.expediteur_id.strip():
            raise MessageInvalideError("L'identifiant de l'expéditeur ne peut pas être vide.")
        if not isinstance(self.destinataire_id, str) or not self.destinataire_id.strip():
            raise MessageInvalideError("L'identifiant du destinataire ne peut pas être vide.")
        if self.expediteur_id == self.destinataire_id:
            raise MessageInvalideError(
                f"Un agent ne peut pas s'envoyer un message à lui-même ('{self.expediteur_id}')."
            )
        if not isinstance(self.type_message, TypeMessage):
            raise MessageInvalideError(
                f"Type de message invalide : {self.type_message!r}."
            )
        if not isinstance(self.contenu, dict):
            raise MessageInvalideError("Le contenu du message doit être un dictionnaire.")
        if not math.isfinite(self.horodatage) or self.horodatage < 0:
            raise MessageInvalideError(
                f"L'horodatage doit être fini et >= 0 (reçu {self.horodatage})."
            )
