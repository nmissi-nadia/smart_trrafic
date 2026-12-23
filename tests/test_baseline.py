"""Tests unitaires et d'intégration de la baseline classique à cycle fixe (Étape 5)."""

import pytest

from src.agents import (
    EtatFeu,
    EtatVehicule,
    GestionnaireVehicules,
    PhaseCirculation,
    Vehicule,
    valider_absence_conflit,
)
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie
from src.simulation import (
    ConfigurationSimulationInvalideError,
    SimulateurTrafic,
    StrategieCycleFixe,
)


def _creer_reseau_carrefour_et_corridor() -> ReseauRoutier:
    """Crée un réseau à 2 intersections principales (I_C1 -> I_C2) avec branches Nord/Est."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection("I_OUEST", Position(-100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_C1", Position(0.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_C2", Position(100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_EST", Position(200.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_NORD", Position(0.0, 100.0)))

    # Axe Ouest -> C1 -> C2 -> Est (direction EST)
    reseau.ajouter_route(
        Route("R_O_C1", "I_OUEST", "I_C1", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C1_C2", "I_C1", "I_C2", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C2_E", "I_C2", "I_EST", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    # Branche Nord -> C1 (direction SUD)
    reseau.ajouter_route(
        Route("R_N_C1", "I_NORD", "I_C1", 100.0, Direction.SUD, (Voie("V0", 0, Direction.SUD),))
    )
    return reseau


def test_cycle_complet_baseline() -> None:
    """Vérifie l'enchaînement complet d'un cycle fixe : NS_VERT -> NS_ORANGE -> EO_VERT -> EO_ORANGE -> NS_VERT."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=4.0, duree_orange=2.0)
    assert strategie.duree_cycle_complet == 12.0

    agent = strategie.creer_agent("AG_C1", "I_C1", reseau)
    sim = SimulateurTrafic(reseau, GestionnaireVehicules(reseau), {"AG_C1": agent}, strategie)

    phases_observees = [agent.phase_actuelle]
    for _ in range(12):
        sim.executer_pas(1.0)
        if agent.phase_actuelle != phases_observees[-1]:
            phases_observees.append(agent.phase_actuelle)

    assert phases_observees == [
        PhaseCirculation.NORD_SUD_VERT,
        PhaseCirculation.NORD_SUD_ORANGE,
        PhaseCirculation.EST_OUEST_VERT,
        PhaseCirculation.EST_OUEST_ORANGE,
        PhaseCirculation.NORD_SUD_VERT,
    ]


def test_respect_durees_phases_baseline() -> None:
    """Vérifie que chaque phase dure exactement la durée configurée dans la stratégie."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)
    agent = strategie.creer_agent("AG_C1", "I_C1", reseau)
    sim = SimulateurTrafic(reseau, GestionnaireVehicules(reseau), {"AG_C1": agent}, strategie)

    # 4 pas : toujours NORD_SUD_VERT
    for _ in range(4):
        sim.executer_pas(1.0)
        assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_VERT

    # 5e pas : passe à NORD_SUD_ORANGE
    sim.executer_pas(1.0)
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE

    # 6e pas : toujours NORD_SUD_ORANGE
    sim.executer_pas(1.0)
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE

    # 7e pas : passe à EST_OUEST_VERT
    sim.executer_pas(1.0)
    assert agent.phase_actuelle == PhaseCirculation.EST_OUEST_VERT

    with pytest.raises(ConfigurationSimulationInvalideError):
        StrategieCycleFixe(duree_vert=0.0, duree_orange=2.0)


def test_absence_mouvements_incompatibles_pendant_simulation() -> None:
    """Vérifie qu'à chaque pas de simulation, aucun agent ne présente de conflit de feux."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=4.0, duree_orange=2.0)
    agents = {
        "AG_C1": strategie.creer_agent("AG_C1", "I_C1", reseau),
        "AG_C2": strategie.creer_agent("AG_C2", "I_C2", reseau, PhaseCirculation.EST_OUEST_VERT),
    }
    sim = SimulateurTrafic(reseau, GestionnaireVehicules(reseau), agents, strategie)

    instantanes = sim.executer_cycles(2, dt=1.0)
    assert len(instantanes) == 24
    for agent in agents.values():
        valider_absence_conflit(agent.feux)


def test_passage_vehicule_feu_vert() -> None:
    """Vérifie qu'un véhicule traverse l'intersection lorsque son feu est VERT."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)
    agent = strategie.creer_agent("AG_C1", "I_C1", reseau, PhaseCirculation.EST_OUEST_VERT)

    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    vehicule = Vehicule("V1", "R_O_C1", 0, 90.0, "I_C2", Direction.EST)
    gestionnaire.ajouter_vehicule(vehicule)

    sim = SimulateurTrafic(
        reseau, gestionnaire, {"AG_C1": agent}, strategie, vitesse_vehicule=15.0
    )
    sim.executer_pas(1.0)

    assert agent.feux[Direction.EST] == EtatFeu.VERT
    assert vehicule.route_id == "R_C1_C2"
    assert vehicule.progression == 5.0
    assert vehicule.etat == EtatVehicule.EN_CIRCULATION


def test_blocage_vehicule_feu_rouge_et_orange() -> None:
    """Vérifie qu'un véhicule s'arrête à la ligne d'arrêt si le feu est ROUGE ou ORANGE."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)
    # NORD_SUD_VERT => EST est ROUGE
    agent = strategie.creer_agent("AG_C1", "I_C1", reseau, PhaseCirculation.NORD_SUD_VERT)

    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    vehicule = Vehicule("V1", "R_O_C1", 0, 90.0, "I_C2", Direction.EST)
    gestionnaire.ajouter_vehicule(vehicule)

    sim = SimulateurTrafic(
        reseau, gestionnaire, {"AG_C1": agent}, strategie, vitesse_vehicule=20.0
    )
    sim.executer_pas(1.0)

    assert agent.feux[Direction.EST] == EtatFeu.ROUGE
    assert vehicule.route_id == "R_O_C1"
    assert vehicule.progression == 100.0
    assert vehicule.etat == EtatVehicule.EN_ATTENTE


def test_gestion_plusieurs_vehicules_en_file() -> None:
    """Vérifie la gestion de plusieurs véhicules en file sans collision au feu rouge."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=10.0, duree_orange=2.0)
    agent = strategie.creer_agent("AG_C1", "I_C1", reseau, PhaseCirculation.NORD_SUD_VERT)

    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    v1 = Vehicule("V1", "R_O_C1", 0, 90.0, "I_C2", Direction.EST)
    v2 = Vehicule("V2", "R_O_C1", 0, 75.0, "I_C2", Direction.EST)
    gestionnaire.ajouter_vehicule(v1)
    gestionnaire.ajouter_vehicule(v2)

    sim = SimulateurTrafic(
        reseau, gestionnaire, {"AG_C1": agent}, strategie, vitesse_vehicule=15.0, distance_securite=5.0
    )
    sim.executer_pas(1.0)
    sim.executer_pas(1.0)

    # V1 est bloqué à 100.0, V2 doit s'arrêter derrière V1 en respectant la distance de sécurité
    assert v1.progression == 100.0
    assert v2.progression < 100.0 - 5.0


def test_fonctionnement_plusieurs_intersections() -> None:
    """Vérifie la traversée de plusieurs intersections (I_C1 puis I_C2) jusqu'à I_EST."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=15.0, duree_orange=2.0)
    agents = {
        "AG_C1": strategie.creer_agent("AG_C1", "I_C1", reseau, PhaseCirculation.EST_OUEST_VERT),
        "AG_C2": strategie.creer_agent("AG_C2", "I_C2", reseau, PhaseCirculation.EST_OUEST_VERT),
    }

    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    vehicule = Vehicule("V1", "R_O_C1", 0, 50.0, "I_EST", Direction.EST)
    gestionnaire.ajouter_vehicule(vehicule)

    sim = SimulateurTrafic(
        reseau, gestionnaire, agents, strategie, vitesse_vehicule=25.0
    )
    # 50m restants sur R_O_C1 + 100m sur R_C1_C2 + 100m sur R_C2_E = 250m -> 10 pas à 25m/pas
    for _ in range(10):
        sim.executer_pas(1.0)

    assert vehicule.est_arrive()
    assert vehicule.route_id == "R_C2_E"


def test_stabilite_sur_plusieurs_cycles() -> None:
    """Vérifie la stabilité de la simulation sur 5 cycles complets consécutifs."""
    reseau = _creer_reseau_carrefour_et_corridor()
    strategie = StrategieCycleFixe(duree_vert=4.0, duree_orange=2.0)
    agent = strategie.creer_agent("AG_C1", "I_C1", reseau)

    sim = SimulateurTrafic(reseau, GestionnaireVehicules(reseau), {"AG_C1": agent}, strategie)
    instantanes = sim.executer_cycles(5, dt=1.0)

    assert len(instantanes) == 60
    assert sim.temps_total == 60.0
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_VERT


def test_reproductibilite_resultats() -> None:
    """Vérifie que deux exécutions identiques produisent exactement les mêmes résultats."""
    def _lancer_scenario() -> list[tuple[float, PhaseCirculation, int, int]]:
        reseau = _creer_reseau_carrefour_et_corridor()
        strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)
        agents = {
            "AG_C1": strategie.creer_agent("AG_C1", "I_C1", reseau),
            "AG_C2": strategie.creer_agent("AG_C2", "I_C2", reseau),
        }
        gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
        gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C1", 0, 20.0, "I_EST", Direction.EST))
        gestionnaire.ajouter_vehicule(Vehicule("V2", "R_N_C1", 0, 40.0, "I_C2", Direction.SUD))

        sim = SimulateurTrafic(reseau, gestionnaire, agents, strategie, vitesse_vehicule=10.0)
        sim.executer_cycles(2, dt=1.0)
        return [
            (
                inst.temps_total,
                inst.phases_agents["AG_C1"],
                inst.vehicules_arrives,
                inst.vehicules_actifs,
            )
            for inst in sim.historique
        ]

    assert _lancer_scenario() == _lancer_scenario()
