"""Représentation spatiale et directions de circulation du réseau urbain."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from src.environment.exceptions import ValidationReseauError


class Direction(str, Enum):
    """Directions cardinales de circulation dans un repère cartésien.

    Convention :
        - NORD  : +y
        - SUD   : -y
        - EST   : +x
        - OUEST : -x
    """

    NORD = "NORD"
    SUD = "SUD"
    EST = "EST"
    OUEST = "OUEST"

    def opposee(self) -> Direction:
        """Retourne la direction opposée à la direction courante."""
        opposees = {
            Direction.NORD: Direction.SUD,
            Direction.SUD: Direction.NORD,
            Direction.EST: Direction.OUEST,
            Direction.OUEST: Direction.EST,
        }
        return opposees[self]


@dataclass(frozen=True)
class Position:
    """Coordonnées spatiales 2D d'un élément dans le réseau urbain."""

    x: float
    y: float

    def __post_init__(self) -> None:
        if not (math.isfinite(self.x) and math.isfinite(self.y)):
            raise ValidationReseauError(
                f"Les coordonnées doivent être des nombres finis (reçu x={self.x}, y={self.y})."
            )

    def distance_vers(self, autre: Position) -> float:
        """Calcule la distance euclidienne entre cette position et une autre."""
        return math.hypot(autre.x - self.x, autre.y - self.y)

    def est_coherente_avec_direction(self, destination: Position, direction: Direction) -> bool:
        """Vérifie que le déplacement vers `destination` correspond à `direction`."""
        dx = destination.x - self.x
        dy = destination.y - self.y
        if direction == Direction.NORD:
            return dy > 0
        if direction == Direction.SUD:
            return dy < 0
        if direction == Direction.EST:
            return dx > 0
        if direction == Direction.OUEST:
            return dx < 0
        return False
