"""Tests d'intégration du branchement de decider() et coordonner_etape() dans la simulation."""

from src.agents import AgentIntersection, GestionnaireVehicules, PhaseCirculation, Vehicule
from src.communication import CoordinateurTrafic
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie
from src.simulation import SimulateurTrafic, StrategieCycleFixe
from src.utils import ScenarioTrafic, executer_experience


def _creer_reseau_adaptatif() -> ReseauRoutier:
    """Crée un réseau simple à 2 intersections principales (I_C1 -> I_C2)."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection("I_OUEST", Position(-100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_C1", Position(0.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_C2", Position(100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_EST", Position(200.0, 0.0)))

    reseau.ajouter_route(
        Route("R_O_C1", "I_OUEST", "I_C1", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C1_C2", "I_C1", "I_C2", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C2_E", "I_C2", "I_EST", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    return reseau


def test_simulateur_mode_adaptatif_local() -> None:
    """Vérifie que mode_adaptatif=True appelle decider() et bascule avant duree_max_vert."""
    reseau = _creer_reseau_adaptatif()
    agent = AgentIntersection(
        "AG_C1",
        "I_C1",
        reseau,
        phase_actuelle=PhaseCirculation.NORD_SUD_VERT,
        duree_min_vert=2.0,
        duree_max_vert=20.0,
        duree_orange=2.0,
    )
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    # Véhicule sur R_O_C1 (axe EST) en attente, axe NORD-SUD vide
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C1", 0, 80.0, "I_EST", Direction.EST))

    sim = SimulateurTrafic(
        reseau=reseau,
        gestionnaire_vehicules=gestionnaire,
        agents={"AG_C1": agent},
        vitesse_vehicule=10.0,
        mode_adaptatif=True,
    )

    # À t=1s (< duree_min_vert=2s), reste en NORD_SUD_VERT
    sim.executer_pas(1.0)
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_VERT

    # À t=2s (>= duree_min_vert=2s), decider() déclenche la bascule vers NORD_SUD_ORANGE
    sim.executer_pas(1.0)
    assert agent.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE


def test_simulateur_avec_coordinateur() -> None:
    """Vérifie que le coordinateur échange des messages et coordonne les agents pendant la simulation."""
    reseau = _creer_reseau_adaptatif()
    ag_c1 = AgentIntersection("AG_C1", "I_C1", reseau, duree_min_vert=2.0, duree_max_vert=20.0)
    ag_c2 = AgentIntersection("AG_C2", "I_C2", reseau, duree_min_vert=2.0, duree_max_vert=20.0)

    coordinateur = CoordinateurTrafic(reseau, seuil_congestion=2)
    coordinateur.enregistrer_agent(ag_c1)
    coordinateur.enregistrer_agent(ag_c2)

    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C1", 0, 60.0, "I_EST", Direction.EST))
    gestionnaire.ajouter_vehicule(Vehicule("V2", "R_O_C1", 0, 80.0, "I_EST", Direction.EST))

    sim = SimulateurTrafic(
        reseau=reseau,
        gestionnaire_vehicules=gestionnaire,
        agents={"AG_C1": ag_c1, "AG_C2": ag_c2},
        vitesse_vehicule=10.0,
        coordinateur=coordinateur,
    )

    sim.executer_pas(2.0)
    assert len(coordinateur.bus.historique) > 0
    assert ag_c1.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE
    assert ag_c2.phase_actuelle == PhaseCirculation.NORD_SUD_ORANGE


def test_experience_comparaison_baseline_vs_coordonne() -> None:
    """Vérifie que executer_experience supporte le mode coordonné sans casser la baseline."""
    reseau = _creer_reseau_adaptatif()
    strategie = StrategieCycleFixe(duree_vert=8.0, duree_orange=2.0)

    res_base = executer_experience(
        ScenarioTrafic("Base", reseau, strategie, nombre_vehicules=4, nombre_cycles=2, graine=42)
    )
    res_coord = executer_experience(
        ScenarioTrafic(
            "Coord",
            reseau,
            strategie,
            nombre_vehicules=4,
            nombre_cycles=2,
            graine=42,
            mode_adaptatif=True,
            utiliser_coordination=True,
            duree_min_vert_adaptatif=2.0,
        )
    )

    assert res_base.metriques.vehicules_generes == 4
    assert res_coord.metriques.vehicules_generes == 4
