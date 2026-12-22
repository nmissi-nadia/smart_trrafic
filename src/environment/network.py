"""Gestion du graphe du réseau routier urbain et validations de cohérence."""

from __future__ import annotations

from typing import Optional

from src.environment.elements import Intersection, Route
from src.environment.exceptions import (
    ElementDupliqueError,
    ElementInexistantError,
    ValidationReseauError,
)
from src.environment.spatial import Direction, Position


class ReseauRoutier:
    """Modélise le réseau routier urbain sous forme de graphe orienté spatialisé."""

    def __init__(self) -> None:
        self._intersections: dict[str, Intersection] = {}
        self._positions_occupees: dict[Position, str] = {}
        self._routes: dict[str, Route] = {}
        self._routes_sortantes: dict[str, list[str]] = {}
        self._routes_entrantes: dict[str, list[str]] = {}

    @property
    def intersections(self) -> dict[str, Intersection]:
        """Retourne une copie du dictionnaire des intersections indexées par ID."""
        return dict(self._intersections)

    @property
    def routes(self) -> dict[str, Route]:
        """Retourne une copie du dictionnaire des routes indexées par ID."""
        return dict(self._routes)

    def ajouter_intersection(self, intersection: Intersection) -> None:
        """Ajoute une intersection au réseau en vérifiant l'unicité de son ID et de sa position."""
        if intersection.id in self._intersections:
            raise ElementDupliqueError(
                f"Une intersection avec l'identifiant '{intersection.id}' existe déjà."
            )
        if intersection.position in self._positions_occupees:
            existante = self._positions_occupees[intersection.position]
            raise ElementDupliqueError(
                f"La position {intersection.position} est déjà occupée par l'intersection '{existante}'."
            )

        self._intersections[intersection.id] = intersection
        self._positions_occupees[intersection.position] = intersection.id
        self._routes_sortantes[intersection.id] = []
        self._routes_entrantes[intersection.id] = []

    def ajouter_route(self, route: Route) -> None:
        """Ajoute une route orientée entre deux intersections existantes après validation."""
        if route.id in self._routes:
            raise ElementDupliqueError(
                f"Une route avec l'identifiant '{route.id}' existe déjà."
            )
        if route.origine_id not in self._intersections:
            raise ElementInexistantError(
                f"L'intersection d'origine '{route.origine_id}' de la route '{route.id}' n'existe pas."
            )
        if route.destination_id not in self._intersections:
            raise ElementInexistantError(
                f"L'intersection de destination '{route.destination_id}' de la route '{route.id}' n'existe pas."
            )

        for route_id_existante in self._routes_sortantes[route.origine_id]:
            route_existante = self._routes[route_id_existante]
            if route_existante.destination_id == route.destination_id:
                raise ElementDupliqueError(
                    f"Une route relie déjà '{route.origine_id}' à '{route.destination_id}' "
                    f"('{route_existante.id}')."
                )

        origine = self._intersections[route.origine_id]
        destination = self._intersections[route.destination_id]

        if route.direction not in origine.directions_autorisees:
            raise ValidationReseauError(
                f"La direction {route.direction.value} de la route '{route.id}' n'est pas autorisée "
                f"au départ de l'intersection '{origine.id}'."
            )

        if not origine.position.est_coherente_avec_direction(
            destination.position, route.direction
        ):
            raise ValidationReseauError(
                f"La direction {route.direction.value} de la route '{route.id}' est géométriquement "
                f"incohérente entre {origine.position} et {destination.position}."
            )

        self._routes[route.id] = route
        self._routes_sortantes[route.origine_id].append(route.id)
        self._routes_entrantes[route.destination_id].append(route.id)

    def obtenir_intersection(self, intersection_id: str) -> Intersection:
        """Retourne l'intersection correspondant à `intersection_id`."""
        if intersection_id not in self._intersections:
            raise ElementInexistantError(
                f"L'intersection '{intersection_id}' est introuvable dans le réseau."
            )
        return self._intersections[intersection_id]

    def obtenir_route(self, route_id: str) -> Route:
        """Retourne la route correspondant à `route_id`."""
        if route_id not in self._routes:
            raise ElementInexistantError(
                f"La route '{route_id}' est introuvable dans le réseau."
            )
        return self._routes[route_id]

    def obtenir_routes_sortantes(self, intersection_id: str) -> list[Route]:
        """Retourne la liste des routes partant de l'intersection donnée."""
        self.obtenir_intersection(intersection_id)
        return [self._routes[rid] for rid in self._routes_sortantes[intersection_id]]

    def obtenir_routes_entrantes(self, intersection_id: str) -> list[Route]:
        """Retourne la liste des routes arrivant à l'intersection donnée."""
        self.obtenir_intersection(intersection_id)
        return [self._routes[rid] for rid in self._routes_entrantes[intersection_id]]

    def obtenir_voisins(self, intersection_id: str) -> list[Intersection]:
        """Retourne les intersections directement atteignables depuis `intersection_id`."""
        routes_sortantes = self.obtenir_routes_sortantes(intersection_id)
        return [self._intersections[route.destination_id] for route in routes_sortantes]

    def obtenir_routes_accessibles(
        self, intersection_id: str, direction: Optional[Direction] = None
    ) -> list[Route]:
        """Retourne les routes sortantes accessibles depuis `intersection_id`.

        Si `direction` est précisée, filtre les routes selon cette direction et vérifie
        qu'elle est autorisée au niveau de l'intersection.
        """
        intersection = self.obtenir_intersection(intersection_id)
        if direction is not None and direction not in intersection.directions_autorisees:
            return []

        routes_accessibles: list[Route] = []
        for route in self.obtenir_routes_sortantes(intersection_id):
            if route.direction not in intersection.directions_autorisees:
                continue
            if direction is not None and route.direction != direction:
                continue
            routes_accessibles.append(route)
        return routes_accessibles

    def valider_coherence(self) -> None:
        """Effectue une vérification globale de la cohérence du réseau routier."""
        positions_vues: set[Position] = set()
        for intersection in self._intersections.values():
            if intersection.position in positions_vues:
                raise ValidationReseauError(
                    f"Position dupliquée détectée à {intersection.position}."
                )
            positions_vues.add(intersection.position)

        for route in self._routes.values():
            if route.origine_id not in self._intersections:
                raise ElementInexistantError(
                    f"Route '{route.id}' : origine '{route.origine_id}' inexistante."
                )
            if route.destination_id not in self._intersections:
                raise ElementInexistantError(
                    f"Route '{route.id}' : destination '{route.destination_id}' inexistante."
                )
            origine = self._intersections[route.origine_id]
            destination = self._intersections[route.destination_id]
            if route.direction not in origine.directions_autorisees:
                raise ValidationReseauError(
                    f"Route '{route.id}' : direction {route.direction.value} non autorisée à '{origine.id}'."
                )
            if not origine.position.est_coherente_avec_direction(
                destination.position, route.direction
            ):
                raise ValidationReseauError(
                    f"Route '{route.id}' : incohérence spatiale entre '{origine.id}' et '{destination.id}'."
                )
