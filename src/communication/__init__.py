"""Module de communication et de coordination inter-agents."""

from src.communication.bus import BusMessages
from src.communication.coordinator import CoordinateurTrafic
from src.communication.exceptions import (
    AgentNonEnregistreError,
    ConflitCoordinationError,
    DestinataireInvalideError,
    ErreurCommunication,
    MessageInvalideError,
)
from src.communication.messages import Message, TypeMessage

__all__ = [
    "AgentNonEnregistreError",
    "BusMessages",
    "ConflitCoordinationError",
    "CoordinateurTrafic",
    "DestinataireInvalideError",
    "ErreurCommunication",
    "Message",
    "MessageInvalideError",
    "TypeMessage",
]
