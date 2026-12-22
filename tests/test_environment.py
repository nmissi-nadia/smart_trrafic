"""Tests unitaires du modèle de l'environnement urbain (Étape 1)."""

import math
import pytest

from src.environment import (
    Direction,
    ElementDupliqueError,
    ElementInexistantError,
    Intersection,
    Position,
    ReseauRoutier,
    Route,
    ValidationReseauError,
    Voie,
)


def _creer_voie(identifiant: str = "V1", index: int = 0, direction: Direction = Direction.EST) -> Voie:
    """Crée une voie valide pour les tests."""
    return Voie(id=identifiant, index=index, direction=direction)


def _creer_reseau_minimal() -> ReseauRoutier:
    """Construit un petit réseau valide de 3 intersections et 2 routes."""
    reseau = ReseauRoutier()
    i1 = Intersection(id="I1", position=Position(0.0, 0.0))
    i2 = Intersection(id="I2", position=Position(100.0, 0.0))
    i3 = Intersection(id="I3", position=Position(100.0, 100.0))
    reseau.ajouter_intersection(i1)
    reseau.ajouter_intersection(i2)
    reseau.ajouter_intersection(i3)

    r1 = Route(
        id="R1",
        origine_id="I1",
        destination_id="I2",
        longueur=100.0,
        direction=Direction.EST,
        voies=(_creer_voie("R1_V0", 0, Direction.EST),),
    )
    r2 = Route(
        id="R2",
        origine_id="I2",
        destination_id="I3",
        longueur=100.0,
        direction=Direction.NORD,
        voies=(_creer_voie("R2_V0", 0, Direction.NORD),),
    )
    reseau.ajouter_route(r1)
    reseau.ajouter_route(r2)
    return reseau


def test_creation_reseau_valide() -> None:
    """Vérifie la création correcte d'un réseau avec intersections, routes et voies."""
    reseau = _creer_reseau_minimal()
    reseau.valider_coherence()

    assert len(reseau.intersections) == 3
    assert len(reseau.routes) == 2
    assert reseau.obtenir_intersection("I1").position == Position(0.0, 0.0)
    assert reseau.obtenir_route("R1").longueur == 100.0


def test_identifiants_et_positions_uniques_intersections() -> None:
    """Vérifie qu'on ne peut pas ajouter deux intersections avec le même ID ou la même position."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection(id="I1", position=Position(0.0, 0.0)))

    with pytest.raises(ElementDupliqueError):
        reseau.ajouter_intersection(Intersection(id="I1", position=Position(50.0, 0.0)))

    with pytest.raises(ElementDupliqueError):
        reseau.ajouter_intersection(Intersection(id="I2", position=Position(0.0, 0.0)))


def test_absence_connexion_vers_elements_inexistants() -> None:
    """Vérifie qu'une route ne peut pas référencer une intersection inexistante."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection(id="I1", position=Position(0.0, 0.0)))

    route_dest_absente = Route(
        id="R1",
        origine_id="I1",
        destination_id="I_INCONNUE",
        longueur=50.0,
        direction=Direction.EST,
        voies=(_creer_voie("V1", 0, Direction.EST),),
    )
    with pytest.raises(ElementInexistantError):
        reseau.ajouter_route(route_dest_absente)

    route_orig_absente = Route(
        id="R2",
        origine_id="I_INCONNUE",
        destination_id="I1",
        longueur=50.0,
        direction=Direction.OUEST,
        voies=(_creer_voie("V1", 0, Direction.OUEST),),
    )
    with pytest.raises(ElementInexistantError):
        reseau.ajouter_route(route_orig_absente)


def test_directions_autorisees_et_coherence_spatiale() -> None:
    """Vérifie le respect des directions autorisées et de la géométrie du réseau."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(
        Intersection(
            id="I1",
            position=Position(0.0, 0.0),
            directions_autorisees=frozenset({Direction.EST}),
        )
    )
    reseau.ajouter_intersection(Intersection(id="I2", position=Position(0.0, 100.0)))
    reseau.ajouter_intersection(Intersection(id="I3", position=Position(100.0, 0.0)))

    # Direction NORD non autorisée depuis I1
    route_non_autorisee = Route(
        id="R_NORD",
        origine_id="I1",
        destination_id="I2",
        longueur=100.0,
        direction=Direction.NORD,
        voies=(_creer_voie("V1", 0, Direction.NORD),),
    )
    with pytest.raises(ValidationReseauError):
        reseau.ajouter_route(route_non_autorisee)

    # Direction EST déclarée alors que I3 est à l'est mais testons OUEST (incohérence géométrique)
    reseau.ajouter_intersection(
        Intersection(
            id="I4",
            position=Position(-100.0, 0.0),
            directions_autorisees=frozenset({Direction.EST, Direction.OUEST}),
        )
    )
    route_incoherente = Route(
        id="R_INCOH",
        origine_id="I4",
        destination_id="I3",
        longueur=200.0,
        direction=Direction.OUEST,  # I3 est à x=100 > -100, donc vers l'EST
        voies=(_creer_voie("V1", 0, Direction.OUEST),),
    )
    with pytest.raises(ValidationReseauError):
        reseau.ajouter_route(route_incoherente)


def test_detection_routes_invalides() -> None:
    """Vérifie la détection des routes mal formées ou dupliquées."""
    # Boucle sur la même intersection
    with pytest.raises(ValidationReseauError):
        Route(
            id="R_BOUCLE",
            origine_id="I1",
            destination_id="I1",
            longueur=10.0,
            direction=Direction.NORD,
            voies=(_creer_voie("V1", 0, Direction.NORD),),
        )

    # Longueur nulle ou négative ou infinie
    for longueur_invalide in (0.0, -25.0, math.inf, math.nan):
        with pytest.raises(ValidationReseauError):
            Route(
                id="R_LEN",
                origine_id="I1",
                destination_id="I2",
                longueur=longueur_invalide,
                direction=Direction.EST,
                voies=(_creer_voie("V1", 0, Direction.EST),),
            )

    # Sans voie
    with pytest.raises(ValidationReseauError):
        Route(
            id="R_SANS_VOIE",
            origine_id="I1",
            destination_id="I2",
            longueur=50.0,
            direction=Direction.EST,
            voies=(),
        )

    # Voie avec direction incohérente par rapport à la route
    with pytest.raises(ValidationReseauError):
        Route(
            id="R_VOIE_DIR",
            origine_id="I1",
            destination_id="I2",
            longueur=50.0,
            direction=Direction.EST,
            voies=(_creer_voie("V1", 0, Direction.SUD),),
        )

    # Route dupliquée entre deux mêmes intersections
    reseau = _creer_reseau_minimal()
    route_doublon = Route(
        id="R_DOUBLON",
        origine_id="I1",
        destination_id="I2",
        longueur=100.0,
        direction=Direction.EST,
        voies=(_creer_voie("V1", 0, Direction.EST),),
    )
    with pytest.raises(ElementDupliqueError):
        reseau.ajouter_route(route_doublon)

    # ID de route déjà existant
    route_id_doublon = Route(
        id="R1",
        origine_id="I3",
        destination_id="I1",
        longueur=141.4,
        direction=Direction.OUEST,
        voies=(_creer_voie("V1", 0, Direction.OUEST),),
    )
    with pytest.raises(ElementDupliqueError):
        reseau.ajouter_route(route_id_doublon)


def test_accessibilite_voisins_et_routes() -> None:
    """Vérifie la récupération des voisins, routes entrantes/sortantes et accessibles."""
    reseau = _creer_reseau_minimal()

    voisins_i1 = reseau.obtenir_voisins("I1")
    assert [v.id for v in voisins_i1] == ["I2"]

    sortantes_i2 = reseau.obtenir_routes_sortantes("I2")
    assert [r.id for r in sortantes_i2] == ["R2"]

    entrantes_i2 = reseau.obtenir_routes_entrantes("I2")
    assert [r.id for r in entrantes_i2] == ["R1"]

    accessibles_est = reseau.obtenir_routes_accessibles("I1", Direction.EST)
    assert [r.id for r in accessibles_est] == ["R1"]

    accessibles_nord = reseau.obtenir_routes_accessibles("I1", Direction.NORD)
    assert accessibles_nord == []

    # I3 est un cul-de-sac
    assert reseau.obtenir_voisins("I3") == []
    assert reseau.obtenir_routes_accessibles("I3") == []


def test_cas_limites_et_particuliers() -> None:
    """Teste les cas limites : réseau vide, éléments introuvables, valeurs invalides."""
    reseau_vide = ReseauRoutier()
    reseau_vide.valider_coherence()
    assert reseau_vide.intersections == {}
    assert reseau_vide.routes == {}

    with pytest.raises(ElementInexistantError):
        reseau_vide.obtenir_intersection("INEXISTANTE")

    with pytest.raises(ElementInexistantError):
        reseau_vide.obtenir_route("INEXISTANTE")

    with pytest.raises(ElementInexistantError):
        reseau_vide.obtenir_voisins("INEXISTANTE")

    # Coordonnées infinies ou NaN
    with pytest.raises(ValidationReseauError):
        Position(math.nan, 0.0)

    # Identifiant vide
    with pytest.raises(ValidationReseauError):
        Intersection(id="   ", position=Position(0.0, 0.0))

    # Index de voie négatif ou dupliqué
    with pytest.raises(ValidationReseauError):
        Voie(id="V_NEG", index=-1, direction=Direction.NORD)

    with pytest.raises(ValidationReseauError):
        Route(
            id="R_DUP_IDX",
            origine_id="I1",
            destination_id="I2",
            longueur=50.0,
            direction=Direction.EST,
            voies=(
                _creer_voie("V1", 0, Direction.EST),
                _creer_voie("V2", 0, Direction.EST),
            ),
        )

    # Directions opposées
    assert Direction.NORD.opposee() == Direction.SUD
    assert Direction.EST.opposee() == Direction.OUEST
    assert Position(0.0, 0.0).distance_vers(Position(3.0, 4.0)) == 5.0
