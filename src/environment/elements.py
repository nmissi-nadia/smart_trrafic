"""Éléments structurels du réseau routier urbain : voies, routes et intersections."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from src.environment.exceptions import ValidationReseauError
from src.environment.spatial import Direction, Position


def _valider_identifiant(identifiant: str, nom_champ: str) -> None:
    """Vérifie qu'un identifiant est une chaîne non vide."""
    if not isinstance(identifiant, str) or not identifiant.strip():
        raise ValidationReseauError(f"L'identifiant '{nom_champ}' ne peut pas être vide.")


@dataclass(frozen=True)
class Voie:
    """Représente une voie de circulation appartenant à une route."""

    id: str
    index: int
    direction: Direction
    directions_autorisees: frozenset[Direction] | None = None

    def __post_init__(self) -> None:
        _valider_identifiant(self.id, "Voie.id")
        if self.index < 0:
            raise ValidationReseauError(
                f"L'index de la voie '{self.id}' doit être >= 0 (reçu {self.index})."
            )
        if self.directions_autorisees is None:
            object.__setattr__(self, "directions_autorisees", frozenset({self.direction}))
        elif not self.directions_autorisees:
            raise ValidationReseauError(
                f"La voie '{self.id}' doit autoriser au moins une direction."
            )


@dataclass(frozen=True)
class Route:
    """Représente une route orientée reliant deux intersections."""

    id: str
    origine_id: str
    destination_id: str
    longueur: float
    direction: Direction
    voies: tuple[Voie, ...]

    def __post_init__(self) -> None:
        _valider_identifiant(self.id, "Route.id")
        _valider_identifiant(self.origine_id, "Route.origine_id")
        _valider_identifiant(self.destination_id, "Route.destination_id")

        if self.origine_id == self.destination_id:
            raise ValidationReseauError(
                f"La route '{self.id}' ne peut pas relier une intersection à elle-même ('{self.origine_id}')."
            )
        if not math.isfinite(self.longueur) or self.longueur <= 0:
            raise ValidationReseauError(
                f"La longueur de la route '{self.id}' doit être strictement positive et finie (reçu {self.longueur})."
            )
        if not self.voies:
            raise ValidationReseauError(
                f"La route '{self.id}' doit comporter au moins une voie."
            )

        ids_voies: set[str] = set()
        index_voies: set[int] = set()
        for voie in self.voies:
            if voie.id in ids_voies:
                raise ValidationReseauError(
                    f"Identifiant de voie dupliqué '{voie.id}' dans la route '{self.id}'."
                )
            if voie.index in index_voies:
                raise ValidationReseauError(
                    f"Index de voie dupliqué {voie.index} dans la route '{self.id}'."
                )
            if voie.direction != self.direction:
                raise ValidationReseauError(
                    f"La voie '{voie.id}' ({voie.direction.value}) ne correspond pas à la direction "
                    f"de la route '{self.id}' ({self.direction.value})."
                )
            ids_voies.add(voie.id)
            index_voies.add(voie.index)


@dataclass
class Intersection:
    """Représente une intersection du réseau urbain située à une position donnée."""

    id: str
    position: Position
    directions_autorisees: frozenset[Direction] = field(
        default_factory=lambda: frozenset(Direction)
    )

    def __post_init__(self) -> None:
        _valider_identifiant(self.id, "Intersection.id")
        if not self.directions_autorisees:
            raise ValidationReseauError(
                f"L'intersection '{self.id}' doit autoriser au moins une direction."
            )
