"""Tests unitaires et d'intégration du modèle de véhicules (Étape 2)."""

import math
import pytest

from src.agents import (
    CollisionVoieError,
    DeplacementInvalideError,
    EtatVehicule,
    GestionnaireVehicules,
    PositionVehiculeInvalideError,
    Vehicule,
    VehiculeDupliqueError,
)
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie


def _creer_reseau_test() -> ReseauRoutier:
    """Construit un réseau routier de test avec 4 intersections et 3 routes."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection("I1", Position(0.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I2", Position(100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I3", Position(100.0, 100.0)))
    reseau.ajouter_intersection(Intersection("I4", Position(200.0, 0.0)))

    # R1 : I1 -> I2 (EST, 2 voies)
    reseau.ajouter_route(
        Route(
            id="R1",
            origine_id="I1",
            destination_id="I2",
            longueur=100.0,
            direction=Direction.EST,
            voies=(
                Voie("R1_V0", 0, Direction.EST),
                Voie("R1_V1", 1, Direction.EST),
            ),
        )
    )
    # R2 : I2 -> I3 (NORD, 1 voie)
    reseau.ajouter_route(
        Route(
            id="R2",
            origine_id="I2",
            destination_id="I3",
            longueur=100.0,
            direction=Direction.NORD,
            voies=(Voie("R2_V0", 0, Direction.NORD),),
        )
    )
    # R3 : I2 -> I4 (EST, 1 voie)
    reseau.ajouter_route(
        Route(
            id="R3",
            origine_id="I2",
            destination_id="I4",
            longueur=100.0,
            direction=Direction.EST,
            voies=(Voie("R3_V0", 0, Direction.EST),),
        )
    )
    return reseau


def test_creation_vehicule_valide() -> None:
    """Vérifie la création d'un véhicule valide et le calcul de sa position spatiale."""
    reseau = _creer_reseau_test()
    vehicule = Vehicule(
        id="VEH_1",
        route_id="R1",
        voie_index=0,
        progression=25.0,
        destination_id="I3",
        direction=Direction.EST,
    )
    vehicule.valider_dans_reseau(reseau)

    assert vehicule.id == "VEH_1"
    assert vehicule.etat == EtatVehicule.EN_ATTENTE
    assert vehicule.position_spatiale(reseau) == Position(25.0, 0.0)


def test_refus_position_invalide() -> None:
    """Vérifie le rejet de toute position, voie, destination ou identifiant invalide."""
    reseau = _creer_reseau_test()

    # Identifiant vide
    with pytest.raises(PositionVehiculeInvalideError):
        Vehicule("  ", "R1", 0, 0.0, "I3", Direction.EST)

    # Progression négative ou NaN
    with pytest.raises(PositionVehiculeInvalideError):
        Vehicule("V1", "R1", 0, -5.0, "I3", Direction.EST)
    with pytest.raises(PositionVehiculeInvalideError):
        Vehicule("V1", "R1", 0, math.nan, "I3", Direction.EST)

    # Route inexistante
    v_route_inconnue = Vehicule("V1", "R_INCONNUE", 0, 0.0, "I3", Direction.EST)
    with pytest.raises(PositionVehiculeInvalideError):
        v_route_inconnue.valider_dans_reseau(reseau)

    # Destination inexistante
    v_dest_inconnue = Vehicule("V1", "R1", 0, 0.0, "I_INCONNUE", Direction.EST)
    with pytest.raises(PositionVehiculeInvalideError):
        v_dest_inconnue.valider_dans_reseau(reseau)

    # Voie inexistante
    v_voie_inconnue = Vehicule("V1", "R1", 5, 0.0, "I3", Direction.EST)
    with pytest.raises(PositionVehiculeInvalideError):
        v_voie_inconnue.valider_dans_reseau(reseau)

    # Progression supérieure à la longueur de la route
    v_hors_route = Vehicule("V1", "R1", 0, 150.0, "I3", Direction.EST)
    with pytest.raises(PositionVehiculeInvalideError):
        v_hors_route.valider_dans_reseau(reseau)


def test_deplacement_sur_route_accessible() -> None:
    """Vérifie le déplacement sur une route et la transition vers une route connectée."""
    reseau = _creer_reseau_test()
    vehicule = Vehicule("VEH_1", "R1", 0, 60.0, "I3", Direction.EST)

    # Avance sur R1 sans atteindre l'intersection
    vehicule.deplacer(20.0, reseau)
    assert vehicule.progression == 80.0
    assert vehicule.etat == EtatVehicule.EN_CIRCULATION

    # Dépasse R1 et passe sur R2 (accessible depuis I2)
    vehicule.deplacer(50.0, reseau, route_suivante_id="R2")
    assert vehicule.route_id == "R2"
    assert vehicule.progression == 30.0
    assert vehicule.direction == Direction.NORD
    assert vehicule.position_spatiale(reseau) == Position(100.0, 30.0)


def test_refus_deplacement_hors_reseau() -> None:
    """Vérifie le refus des déplacements invalides ou vers des routes non connectées."""
    reseau = _creer_reseau_test()
    vehicule = Vehicule("VEH_1", "R1", 0, 80.0, "I4", Direction.EST)

    # Distance <= 0 ou infinie
    with pytest.raises(DeplacementInvalideError):
        vehicule.deplacer(0.0, reseau)
    with pytest.raises(DeplacementInvalideError):
        vehicule.deplacer(-10.0, reseau)

    # Transition vers une route inexistante ou non connectée depuis I2 (R1 part de I1, pas I2)
    with pytest.raises(DeplacementInvalideError):
        vehicule.deplacer(30.0, reseau, route_suivante_id="R_INCONNUE")
    with pytest.raises(DeplacementInvalideError):
        vehicule.deplacer(30.0, reseau, route_suivante_id="R1")


def test_respect_directions_circulation() -> None:
    """Vérifie le respect de la direction de la route par le véhicule."""
    reseau = _creer_reseau_test()
    vehicule = Vehicule("VEH_1", "R1", 0, 10.0, "I3", Direction.NORD)

    with pytest.raises(PositionVehiculeInvalideError):
        vehicule.valider_dans_reseau(reseau)


def test_detection_arrivee_destination() -> None:
    """Vérifie le passage à ARRIVE et le blocage de tout déplacement ultérieur."""
    reseau = _creer_reseau_test()
    vehicule = Vehicule("VEH_1", "R1", 0, 70.0, "I2", Direction.EST)

    vehicule.deplacer(40.0, reseau)
    assert vehicule.est_arrive()
    assert vehicule.etat == EtatVehicule.ARRIVE
    assert vehicule.progression == 100.0

    with pytest.raises(DeplacementInvalideError):
        vehicule.deplacer(10.0, reseau)


def test_gestion_plusieurs_vehicules() -> None:
    """Vérifie la gestion simultanée de plusieurs véhicules dans le gestionnaire."""
    reseau = _creer_reseau_test()
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)

    v1 = Vehicule("V1", "R1", 0, 0.0, "I2", Direction.EST)
    v2 = Vehicule("V2", "R1", 0, 20.0, "I2", Direction.EST)
    v3 = Vehicule("V3", "R2", 0, 0.0, "I3", Direction.NORD)

    gestionnaire.ajouter_vehicule(v1)
    gestionnaire.ajouter_vehicule(v2)
    gestionnaire.ajouter_vehicule(v3)

    # Identifiant dupliqué refusé
    with pytest.raises(VehiculeDupliqueError):
        gestionnaire.ajouter_vehicule(Vehicule("V1", "R3", 0, 0.0, "I4", Direction.EST))

    assert len(gestionnaire.vehicules_sur_route("R1", voie_index=0)) == 2
    assert not gestionnaire.tous_arrives()

    gestionnaire.deplacer_vehicule("V2", 80.0)
    gestionnaire.deplacer_vehicule("V1", 100.0)
    gestionnaire.deplacer_vehicule("V3", 100.0)
    assert gestionnaire.tous_arrives()


def test_absence_superposition_interdite_entre_vehicules() -> None:
    """Vérifie qu'aucun véhicule ne peut se superposer à un autre sur la même voie."""
    reseau = _creer_reseau_test()
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)

    v1 = Vehicule("V1", "R1", 0, 50.0, "I3", Direction.EST)
    gestionnaire.ajouter_vehicule(v1)

    # Ajout dans la zone de sécurité sur la même voie interdit
    v_trop_proche = Vehicule("V2", "R1", 0, 53.0, "I3", Direction.EST)
    with pytest.raises(CollisionVoieError):
        gestionnaire.ajouter_vehicule(v_trop_proche)

    # Sur une autre voie (index=1) de la même route, c'est autorisé
    v_autre_voie = Vehicule("V3", "R1", 1, 50.0, "I3", Direction.EST)
    gestionnaire.ajouter_vehicule(v_autre_voie)

    # Déplacement menant à une collision sur la même voie interdit (avec rollback de l'état)
    v_derriere = Vehicule("V4", "R1", 0, 30.0, "I3", Direction.EST)
    gestionnaire.ajouter_vehicule(v_derriere)
    with pytest.raises(CollisionVoieError):
        gestionnaire.deplacer_vehicule("V4", 20.0)

    # La position de V4 doit être restée inchangée après le rollback
    assert gestionnaire.obtenir_vehicule("V4").progression == 30.0


def test_attribut_prioritaire_vehicule() -> None:
    """Vérifie la gestion de l'attribut de priorité pour les véhicules d'urgence."""
    reseau = _creer_reseau_test()

    vehicule_standard = Vehicule("V_STD", "R1", 0, 10.0, "I3", Direction.EST)
    vehicule_standard.valider_dans_reseau(reseau)
    assert vehicule_standard.prioritaire is False
    assert vehicule_standard.est_prioritaire() is False

    ambulance = Vehicule("AMB_1", "R1", 0, 20.0, "I3", Direction.EST, prioritaire=True)
    ambulance.valider_dans_reseau(reseau)
    assert ambulance.prioritaire is True
    assert ambulance.est_prioritaire() is True

    with pytest.raises(PositionVehiculeInvalideError):
        Vehicule("V_ERR", "R1", 0, 0.0, "I3", Direction.EST, prioritaire="oui")  # type: ignore[arg-type]
