"""Module des agents coopératifs (véhicules, et ultérieurement feux et coordinateurs)."""

from src.agents.exceptions import (
    CollisionVoieError,
    DeplacementInvalideError,
    ErreurVehicule,
    PositionVehiculeInvalideError,
    VehiculeDupliqueError,
)
from src.agents.vehicle import EtatVehicule, Vehicule
from src.agents.vehicle_manager import GestionnaireVehicules

__all__ = [
    "CollisionVoieError",
    "DeplacementInvalideError",
    "ErreurVehicule",
    "EtatVehicule",
    "GestionnaireVehicules",
    "PositionVehiculeInvalideError",
    "Vehicule",
    "VehiculeDupliqueError",
]
