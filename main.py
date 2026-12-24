"""Point d'entrée principal : démonstration visuelle en grille ASCII (Étapes 1 à 6, sans RL).

Affiche dans le terminal :
1. La topologie du réseau sous forme de grille 2D lisible.
2. L'évolution pas à pas des feux aux intersections et des véhicules sur les routes.
3. Un exemple de coordination multi-agent (Étape 4).
4. Les métriques comparatives de la baseline à cycle fixe (Étapes 5 et 6).
"""

from __future__ import annotations

from src.agents import AgentIntersection, EtatFeu, GestionnaireVehicules, PhaseCirculation, Vehicule
from src.communication import CoordinateurTrafic
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie
from src.simulation import SimulateurTrafic, StrategieCycleFixe
from src.utils import ScenarioTrafic, executer_experience, formater_resume


def construire_reseau_demonstration() -> ReseauRoutier:
    """Construit un corridor urbain à 2 carrefours principaux (I_C1 et I_C2)."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection("I_OUEST", Position(-100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_C1", Position(0.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_C2", Position(100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_EST", Position(200.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_NORD_1", Position(0.0, 100.0)))
    reseau.ajouter_intersection(Intersection("I_NORD_2", Position(100.0, 100.0)))

    reseau.ajouter_route(
        Route("R_O_C1", "I_OUEST", "I_C1", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C1_C2", "I_C1", "I_C2", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C2_E", "I_C2", "I_EST", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_N1_C1", "I_NORD_1", "I_C1", 100.0, Direction.SUD, (Voie("V0", 0, Direction.SUD),))
    )
    reseau.ajouter_route(
        Route("R_N2_C2", "I_NORD_2", "I_C2", 100.0, Direction.SUD, (Voie("V0", 0, Direction.SUD),))
    )

    reseau.valider_coherence()
    return reseau


def _etat_court(etat: EtatFeu) -> str:
    """Retourne un code court pour l'état d'un feu (V=Vert, O=Orange, R=Rouge)."""
    return {EtatFeu.VERT: "V", EtatFeu.ORANGE: "O", EtatFeu.ROUGE: "R"}[etat]


def _cellules_route_horizontale(
    route_id: str, gestionnaire: GestionnaireVehicules, nb_cases: int = 10
) -> str:
    """Représente une route horizontale de 100m sous forme de cases avec les véhicules."""
    cases = ["." for _ in range(nb_cases)]
    for vehicule in gestionnaire.vehicules_sur_route(route_id):
        if vehicule.est_arrive():
            continue
        idx = min(nb_cases - 1, max(0, int((vehicule.progression / 100.0) * (nb_cases - 1))))
        cases[idx] = vehicule.id[-1]
    return "".join(cases)


def _cellules_route_verticale(
    route_id: str, gestionnaire: GestionnaireVehicules, nb_lignes: int = 4
) -> list[str]:
    """Représente une route verticale de 100m sous forme de lignes avec les véhicules."""
    lignes = ["|" for _ in range(nb_lignes)]
    for vehicule in gestionnaire.vehicules_sur_route(route_id):
        if vehicule.est_arrive():
            continue
        idx = min(nb_lignes - 1, max(0, int((vehicule.progression / 100.0) * (nb_lignes - 1))))
        lignes[idx] = vehicule.id[-1]
    return lignes


def afficher_grille(
    temps: float,
    gestionnaire: GestionnaireVehicules,
    ag_c1: AgentIntersection,
    ag_c2: AgentIntersection,
) -> None:
    """Affiche une vue en grille 2D du réseau, des feux et des véhicules."""
    r_n1 = _cellules_route_verticale("R_N1_C1", gestionnaire)
    r_n2 = _cellules_route_verticale("R_N2_C2", gestionnaire)
    r_oc = _cellules_route_horizontale("R_O_C1", gestionnaire)
    r_cc = _cellules_route_horizontale("R_C1_C2", gestionnaire)
    r_ce = _cellules_route_horizontale("R_C2_E", gestionnaire)

    feu_c1 = f"NS:{_etat_court(ag_c1.feux[Direction.NORD])}/EO:{_etat_court(ag_c1.feux[Direction.EST])}"
    feu_c2 = f"NS:{_etat_court(ag_c2.feux[Direction.NORD])}/EO:{_etat_court(ag_c2.feux[Direction.EST])}"

    print(f"\n[t = {temps:4.1f} s]  Feux C1=({feu_c1})  |  Feux C2=({feu_c2})")
    print("                     [I_N1]                  [I_N2]")
    for i in range(4):
        print(f"                       {r_n1[i]}                       {r_n2[i]}")
    print("                       v                       v")
    print(f"[I_O] --{r_oc}--> [I_C1] --{r_cc}--> [I_C2] --{r_ce}--> [I_E]")

    for v in sorted(gestionnaire.vehicules.values(), key=lambda x: x.id):
        print(
            f"  * {v.id} : route={v.route_id:<7} pos={v.progression:5.1f}m "
            f"dest={v.destination_id:<7} [{v.etat.value}]"
        )


def demonstrer_grille_simulation(reseau: ReseauRoutier) -> None:
    """Exécute une courte simulation visuelle pas à pas avec décisions coordonnées."""
    print("\n--- [Étapes 1 à 5] Simulation visuelle sur grille (Mode Adaptatif & Coordonné) ---")
    print("Légende : '.' = route libre | '1','2','3' = véhicules V1,V2,V3 | V=Vert, O=Orange, R=Rouge")

    ag_c1 = AgentIntersection(
        "AG_C1",
        "I_C1",
        reseau,
        phase_actuelle=PhaseCirculation.NORD_SUD_VERT,
        duree_min_vert=2.0,
        duree_max_vert=10.0,
        duree_orange=2.0,
    )
    ag_c2 = AgentIntersection(
        "AG_C2",
        "I_C2",
        reseau,
        phase_actuelle=PhaseCirculation.EST_OUEST_VERT,
        duree_min_vert=2.0,
        duree_max_vert=10.0,
        duree_orange=2.0,
    )

    coordinateur = CoordinateurTrafic(reseau, seuil_congestion=2)
    coordinateur.enregistrer_agent(ag_c1)
    coordinateur.enregistrer_agent(ag_c2)

    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C1", 0, 50.0, "I_EST", Direction.EST))
    gestionnaire.ajouter_vehicule(Vehicule("V2", "R_N1_C1", 0, 20.0, "I_EST", Direction.SUD))
    gestionnaire.ajouter_vehicule(Vehicule("V3", "R_C1_C2", 0, 40.0, "I_EST", Direction.EST))

    sim = SimulateurTrafic(
        reseau=reseau,
        gestionnaire_vehicules=gestionnaire,
        agents={"AG_C1": ag_c1, "AG_C2": ag_c2},
        vitesse_vehicule=20.0,
        coordinateur=coordinateur,
    )

    afficher_grille(0.0, gestionnaire, ag_c1, ag_c2)
    for _ in range(8):
        sim.executer_pas(1.0)
        afficher_grille(sim.temps_total, gestionnaire, ag_c1, ag_c2)


def demonstrer_coordination(reseau: ReseauRoutier) -> None:
    """Illustre un échange de messages et une coordination entre AG_C1 et AG_C2."""
    print("\n--- [Étape 4] Démonstration de coordination multi-agent ---")
    coordinateur = CoordinateurTrafic(reseau, seuil_congestion=2)
    ag_c1 = AgentIntersection("AG_C1", "I_C1", reseau, duree_min_vert=5.0)
    ag_c2 = AgentIntersection("AG_C2", "I_C2", reseau, duree_min_vert=5.0)

    coordinateur.enregistrer_agent(ag_c1)
    coordinateur.enregistrer_agent(ag_c2)
    ag_c1.mettre_a_jour(6.0)
    ag_c2.mettre_a_jour(6.0)

    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    gestionnaire.ajouter_vehicule(Vehicule("V_DEMO_1", "R_C1_C2", 0, 70.0, "I_EST", Direction.EST))
    gestionnaire.ajouter_vehicule(Vehicule("V_DEMO_2", "R_C1_C2", 0, 85.0, "I_EST", Direction.EST))

    transitions = coordinateur.coordonner_etape(
        gestionnaire_vehicules=gestionnaire, horodatage=6.0
    )
    print(f"Voisins de AG_C2 : {coordinateur.obtenir_agents_voisins('AG_C2')}")
    print(f"Messages transmis sur le bus : {len(coordinateur.bus.historique)}")
    print(
        f"Transitions coordonnées : "
        f"AG_C1={transitions['AG_C1'].value if transitions['AG_C1'] else 'AUCUNE'}, "
        f"AG_C2={transitions['AG_C2'].value if transitions['AG_C2'] else 'AUCUNE'}"
    )


def demonstrer_baseline_et_metriques(reseau: ReseauRoutier) -> None:
    """Compare la baseline à cycle fixe et le mode adaptatif coordonné (Étape 6)."""
    print("\n--- [Étape 6] Comparaison Baseline (Cycle Fixe) vs SMA Coordonné ---")
    strategie = StrategieCycleFixe(duree_vert=8.0, duree_orange=2.0)

    configs = [
        ("Scénario Dense - Baseline Cycle Fixe", 12, False, False),
        ("Scénario Dense - SMA Adaptatif Coordonné", 12, True, True),
    ]

    for nom, nb_veh, adaptatif, coordination in configs:
        scenario = ScenarioTrafic(
            nom=nom,
            reseau=reseau,
            strategie=strategie,
            nombre_vehicules=nb_veh,
            nombre_cycles=3,
            vitesse_vehicule=10.0,
            graine=42,
            mode_adaptatif=adaptatif,
            utiliser_coordination=coordination,
            duree_min_vert_adaptatif=2.0,
        )
        print()
        print(formater_resume(executer_experience(scenario)))


def main() -> None:
    """Point d'entrée principal de démonstration (sans Reinforcement Learning)."""
    print("=========================================================================")
    print("  Système Multi-Agents Coopératif — Trafic Urbain (Étapes 1 à 6, sans RL)")
    print("=========================================================================")

    reseau = construire_reseau_demonstration()
    demonstrer_grille_simulation(reseau)
    demonstrer_coordination(reseau)
    demonstrer_baseline_et_metriques(reseau)


if __name__ == "__main__":
    main()
