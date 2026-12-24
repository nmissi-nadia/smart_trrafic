"""Tests unitaires et d'intégration de la grille routière 3x4 (construire_grille)."""

from src.agents import AgentIntersection, GestionnaireVehicules, Vehicule, valider_absence_conflit
from src.environment import Direction, construire_grille
from src.simulation import SimulateurTrafic, StrategieCycleFixe
from src.utils import (
    ScenarioTrafic,
    executer_experience,
    generer_vehicules_aleatoires,
    identifier_carrefours,
    identifier_points_bord,
)


def test_structure_grille_3x4() -> None:
    """Vérifie les 12 carrefours à 4 branches, les 14 points de bord et les 62 routes."""
    reseau = construire_grille(lignes=3, colonnes=4, longueur=100.0)
    reseau.valider_coherence()

    carrefours = identifier_carrefours(reseau)
    bords = identifier_points_bord(reseau)

    assert len(carrefours) == 12
    assert carrefours == sorted(f"C{i}" for i in range(1, 13))
    assert len(bords) == 14
    assert len(reseau.intersections) == 26
    assert len(reseau.routes) == 62

    for cid in carrefours:
        assert len(reseau.obtenir_routes_entrantes(cid)) == 4
        assert len(reseau.obtenir_routes_sortantes(cid)) == 4
        assert len(reseau.obtenir_voisins(cid)) == 4

    for bid in bords:
        assert len(reseau.obtenir_routes_entrantes(bid)) == 1
        assert len(reseau.obtenir_routes_sortantes(bid)) == 1


def test_destinations_atteignables_et_sans_demi_tour() -> None:
    """Vérifie que les véhicules partent d'une entrée vers une autre sortie sans demi-tour."""
    reseau = construire_grille()
    bords = set(identifier_points_bord(reseau))
    gestionnaire = generer_vehicules_aleatoires(
        reseau=reseau,
        nombre_vehicules=10,
        graine=42,
        depart_entrees_uniquement=True,
    )

    assert len(gestionnaire.vehicules) == 10
    for vehicule in gestionnaire.vehicules.values():
        route = reseau.obtenir_route(vehicule.route_id)
        assert route.origine_id in bords
        assert vehicule.destination_id in bords
        assert vehicule.destination_id != route.origine_id

    # Vérifie l'absence de demi-tour immédiat dans SimulateurTrafic
    agents = {
        f"AG_{cid}": AgentIntersection(f"AG_{cid}", cid, reseau)
        for cid in identifier_carrefours(reseau)
    }
    sim = SimulateurTrafic(reseau, gestionnaire, agents)
    route_suiv = sim._trouver_route_suivante(
        origine_id="C1",
        destination_finale_id="B_N_1",
        intersection_precedente_id="B_N_1",
    )
    # Comme B_N_1 est l'intersection précédente, le demi-tour direct C1 -> B_N_1 est interdit
    assert route_suiv != "R_C1_B_N_1"


def test_agents_uniquement_sur_carrefours_et_aucun_conflit() -> None:
    """Vérifie qu'aucun agent n'est placé au bord et qu'aucun feu n'est en conflit."""
    reseau = construire_grille()
    strategie = StrategieCycleFixe(duree_vert=4.0, duree_orange=2.0)

    carrefours = identifier_carrefours(reseau)
    agents = {
        f"AG_{cid}": strategie.creer_agent(f"AG_{cid}", cid, reseau)
        for cid in carrefours
    }
    assert len(agents) == 12
    for bid in identifier_points_bord(reseau):
        assert f"AG_{bid}" not in agents

    sim = SimulateurTrafic(reseau, GestionnaireVehicules(reseau), agents, strategie)
    for _ in range(12):
        sim.executer_pas(1.0)
        for agent in agents.values():
            valider_absence_conflit(agent.feux)


def test_arrivees_continues_reproductibles_sur_grille() -> None:
    """Vérifie les arrivées continues à taux réglable et la reproductibilité avec graine fixe."""
    reseau_1 = construire_grille()
    reseau_2 = construire_grille()
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)

    s1 = ScenarioTrafic(
        nom="Grille continue",
        reseau=reseau_1,
        strategie=strategie,
        nombre_vehicules=4,
        nombre_cycles=2,
        vitesse_vehicule=20.0,
        graine=123,
        taux_arrivee=0.5,
        depart_entrees_uniquement=True,
        utiliser_coordination=True,
        duree_min_vert_adaptatif=2.0,
    )
    s2 = ScenarioTrafic(
        nom="Grille continue",
        reseau=reseau_2,
        strategie=strategie,
        nombre_vehicules=4,
        nombre_cycles=2,
        vitesse_vehicule=20.0,
        graine=123,
        taux_arrivee=0.5,
        depart_entrees_uniquement=True,
        utiliser_coordination=True,
        duree_min_vert_adaptatif=2.0,
    )

    r1 = executer_experience(s1)
    r2 = executer_experience(s2)

    assert r1.metriques == r2.metriques
    assert r1.metriques.vehicules_generes > 4
