"""Module des agents coopératifs (agents d'intersection, véhicules et coordinateurs)."""

from src.agents.exceptions import (
    CollisionVoieError,
    ConfigurationAgentInvalideError,
    ConflitFeuxError,
    DeplacementInvalideError,
    ErreurAgent,
    ErreurVehicule,
    PositionVehiculeInvalideError,
    TransitionPhaseInvalideError,
    VehiculeDupliqueError,
)
from src.agents.intersection_agent import (
    TRANSITIONS_VALIDES,
    AgentIntersection,
    EtatFeu,
    PerceptionLocale,
    PhaseCirculation,
    feux_pour_phase,
    valider_absence_conflit,
)
from src.agents.vehicle import EtatVehicule, Vehicule
from src.agents.vehicle_manager import GestionnaireVehicules

__all__ = [
    "AgentIntersection",
    "CollisionVoieError",
    "ConfigurationAgentInvalideError",
    "ConflitFeuxError",
    "DeplacementInvalideError",
    "ErreurAgent",
    "ErreurVehicule",
    "EtatFeu",
    "EtatVehicule",
    "GestionnaireVehicules",
    "PerceptionLocale",
    "PhaseCirculation",
    "PositionVehiculeInvalideError",
    "TRANSITIONS_VALIDES",
    "TransitionPhaseInvalideError",
    "Vehicule",
    "VehiculeDupliqueError",
    "feux_pour_phase",
    "valider_absence_conflit",
]
