"""Tests unitaires et d'intégration des agents d'intersection (Étape 3)."""

import pytest

from src.agents import (
    AgentIntersection,
    ConfigurationAgentInvalideError,
    ConflitFeuxError,
    EtatFeu,
    GestionnaireVehicules,
    PhaseCirculation,
    TransitionPhaseInvalideError,
    Vehicule,
    valider_absence_conflit,
)
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie


def _creer_reseau_deux_intersections() -> ReseauRoutier:
    """Crée un réseau de test avec deux intersections reliées et des routes entrantes."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection("I_NORD", Position(0.0, 100.0)))
    reseau.ajouter_intersection(Intersection("I_CENTRE", Position(0.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_EST", Position(100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_OUEST", Position(-100.0, 0.0)))

    reseau.ajouter_route(
        Route(
            id="R_NORD_CENTRE",
            origine_id="I_NORD",
            destination_id="I_CENTRE",
            longueur=100.0,
            direction=Direction.SUD,
            voies=(Voie("V0", 0, Direction.SUD),),
        )
    )
    reseau.ajouter_route(
        Route(
            id="R_OUEST_CENTRE",
            origine_id="I_OUEST",
            destination_id="I_CENTRE",
            longueur=100.0,
            direction=Direction.EST,
            voies=(Voie("V0", 0, Direction.EST),),
        )
    )
    reseau.ajouter_route(
        Route(
            id="R_CENTRE_EST",
            origine_id="I_CENTRE",
            destination_id="I_EST",
            longueur=100.0,
            direction=Direction.EST,
            voies=(Voie("V0", 0, Direction.EST),),
        )
    )
    return reseau


def test_creation_agent_valide() -> None:
    """Vérifie la création d'un agent valide et l'état initial de ses feux."""
    reseau = _creer_reseau_deux_intersections()
    agent = AgentIntersection(
        id="AG_CENTRE",
        intersection_id="I_CENTRE",
        reseau=reseau,
        duree_min_vert=5.0,
        duree_max_vert=20.0,
        duree_orange=3.0,
    )

    assert agent.id == "AG_CENTRE"
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_VERT
    assert agent.feux[Direction.NORD] == EtatFeu.VERT
    assert agent.feux[Direction.SUD] == EtatFeu.VERT
    assert agent.feux[Direction.EST] == EtatFeu.ROUGE
    assert agent.feux[Direction.OUEST] == EtatFeu.ROUGE


def test_association_intersection_et_refus_inexistante() -> None:
    """Vérifie l'association à une intersection existante et le rejet si absente ou mal configurée."""
    reseau = _creer_reseau_deux_intersections()

    with pytest.raises(ConfigurationAgentInvalideError):
        AgentIntersection(id="AG_ERR", intersection_id="I_INCONNUE", reseau=reseau)

    with pytest.raises(ConfigurationAgentInvalideError):
        AgentIntersection(id="  ", intersection_id="I_CENTRE", reseau=reseau)

    with pytest.raises(ConfigurationAgentInvalideError):
        AgentIntersection(
            id="AG_DUREES",
            intersection_id="I_CENTRE",
            reseau=reseau,
            duree_min_vert=15.0,
            duree_max_vert=10.0,
        )


def test_transitions_valides_cycle_complet() -> None:
    """Vérifie le cycle complet des transitions valides entre phases."""
    reseau = _creer_reseau_deux_intersections()
    agent = AgentIntersection(
        id="AG_CENTRE",
        intersection_id="I_CENTRE",
        reseau=reseau,
        duree_min_vert=5.0,
        duree_max_vert=20.0,
        duree_orange=3.0,
    )

    agent.mettre_a_jour(5.0)
    agent.transitionner_vers(PhaseCirculation.NORD_SUD_ORANGE)
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE
    assert agent.feux[Direction.NORD] == EtatFeu.ORANGE

    agent.mettre_a_jour(3.0)
    assert agent.phase_actuelle == PhaseCirculation.EST_OUEST_VERT
    assert agent.feux[Direction.EST] == EtatFeu.VERT
    assert agent.feux[Direction.NORD] == EtatFeu.ROUGE

    agent.mettre_a_jour(5.0)
    agent.transitionner_vers(PhaseCirculation.EST_OUEST_ORANGE)
    assert agent.phase_actuelle == PhaseCirculation.EST_OUEST_ORANGE

    agent.mettre_a_jour(3.0)
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_VERT


def test_refus_transitions_interdites() -> None:
    """Vérifie le refus des sauts directs de phase sans passer par l'orange."""
    reseau = _creer_reseau_deux_intersections()
    agent = AgentIntersection(id="AG_CENTRE", intersection_id="I_CENTRE", reseau=reseau)
    agent.mettre_a_jour(6.0)

    with pytest.raises(TransitionPhaseInvalideError):
        agent.transitionner_vers(PhaseCirculation.EST_OUEST_VERT)

    with pytest.raises(TransitionPhaseInvalideError):
        agent.transitionner_vers(PhaseCirculation.EST_OUEST_ORANGE)


def test_respect_durees_minimales_et_maximales() -> None:
    """Vérifie l'interdiction de quitter avant duree_min_vert et la bascule à duree_max_vert."""
    reseau = _creer_reseau_deux_intersections()
    agent = AgentIntersection(
        id="AG_CENTRE",
        intersection_id="I_CENTRE",
        reseau=reseau,
        duree_min_vert=5.0,
        duree_max_vert=12.0,
        duree_orange=3.0,
    )

    # Avant duree_min_vert : transition refusée
    agent.mettre_a_jour(4.0)
    with pytest.raises(TransitionPhaseInvalideError):
        agent.transitionner_vers(PhaseCirculation.NORD_SUD_ORANGE)

    # Atteint duree_max_vert : passage automatique à l'orange
    agent.mettre_a_jour(8.0)
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE
    assert agent.temps_ecoule_phase == 0.0

    # Avant duree_orange : transition vers vert suivant refusée
    agent.mettre_a_jour(2.0)
    with pytest.raises(TransitionPhaseInvalideError):
        agent.transitionner_vers(PhaseCirculation.EST_OUEST_VERT)


def test_absence_conflit_mouvements_incompatibles() -> None:
    """Vérifie qu'aucune combinaison incompatible de feux n'est acceptée."""
    feux_conflictuels = {
        Direction.NORD: EtatFeu.VERT,
        Direction.SUD: EtatFeu.ROUGE,
        Direction.EST: EtatFeu.VERT,
        Direction.OUEST: EtatFeu.ROUGE,
    }
    with pytest.raises(ConflitFeuxError):
        valider_absence_conflit(feux_conflictuels)

    feux_orange_conflictuel = {
        Direction.NORD: EtatFeu.ORANGE,
        Direction.SUD: EtatFeu.ROUGE,
        Direction.EST: EtatFeu.ROUGE,
        Direction.OUEST: EtatFeu.ORANGE,
    }
    with pytest.raises(ConflitFeuxError):
        valider_absence_conflit(feux_orange_conflictuel)


def test_independance_etats_agents() -> None:
    """Vérifie que l'évolution d'un agent n'affecte pas l'état d'un autre agent."""
    reseau = _creer_reseau_deux_intersections()
    agent_1 = AgentIntersection(
        id="AG_1",
        intersection_id="I_CENTRE",
        reseau=reseau,
        duree_min_vert=5.0,
        duree_max_vert=10.0,
    )
    agent_2 = AgentIntersection(
        id="AG_2",
        intersection_id="I_EST",
        reseau=reseau,
        duree_min_vert=5.0,
        duree_max_vert=10.0,
    )

    agent_1.mettre_a_jour(10.0)
    assert agent_1.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE
    assert agent_2.phase_actuelle == PhaseCirculation.NORD_SUD_VERT
    assert agent_2.temps_ecoule_phase == 0.0


def test_fonctionnement_simultane_plusieurs_agents() -> None:
    """Vérifie la perception locale et la décision indépendante de plusieurs agents."""
    reseau = _creer_reseau_deux_intersections()
    gestionnaire = GestionnaireVehicules(reseau)
    # Véhicule sur R_OUEST_CENTRE (direction EST) en attente devant I_CENTRE
    gestionnaire.ajouter_vehicule(
        Vehicule("V1", "R_OUEST_CENTRE", 0, 80.0, "I_EST", Direction.EST)
    )
    # Véhicule sur R_CENTRE_EST (direction EST) en attente devant I_EST
    gestionnaire.ajouter_vehicule(
        Vehicule("V2", "R_CENTRE_EST", 0, 90.0, "I_EST", Direction.EST)
    )

    ag_centre = AgentIntersection("AG_CENTRE", "I_CENTRE", reseau, duree_min_vert=5.0)
    ag_est = AgentIntersection("AG_EST", "I_EST", reseau, duree_min_vert=5.0)

    # Avancer le temps au-delà de duree_min_vert
    ag_centre.mettre_a_jour(6.0)
    ag_est.mettre_a_jour(6.0)

    p_centre = ag_centre.percevoir(gestionnaire)
    p_est = ag_est.percevoir(gestionnaire)

    assert p_centre.vehicules_en_attente_par_direction[Direction.EST] == 1
    assert p_centre.vehicules_en_attente_par_direction[Direction.SUD] == 0
    assert p_est.vehicules_en_attente_par_direction[Direction.EST] == 1

    # Les deux agents décident de passer à NORD_SUD_ORANGE car l'axe NS est vide et EO a du trafic
    assert ag_centre.decider(p_centre) == PhaseCirculation.NORD_SUD_ORANGE
    assert ag_est.decider(p_est) == PhaseCirculation.NORD_SUD_ORANGE
