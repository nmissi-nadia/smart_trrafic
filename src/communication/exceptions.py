"""Exceptions spécifiques à la communication et à la coordination multi-agent."""


class ErreurCommunication(Exception):
    """Exception de base pour toute erreur liée aux échanges inter-agents."""


class MessageInvalideError(ErreurCommunication):
    """Levée lorsqu'un message est mal formé ou contient des champs invalides."""


class DestinataireInvalideError(ErreurCommunication):
    """Levée lorsque le destinataire d'un message est inconnu ou non enregistré."""


class AgentNonEnregistreError(ErreurCommunication):
    """Levée lorsqu'un agent tente d'utiliser le bus sans y être enregistré."""


class ConflitCoordinationError(ErreurCommunication):
    """Levée lorsqu'une incohérence de coordination est détectée."""
