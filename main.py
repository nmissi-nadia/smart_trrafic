"""Point d'entrée principal : démonstration du système multi-agents sans RL (Étapes 1 à 6).

Ce script illustre l'état actuel du projet :
1. Construction et validation du réseau routier urbain (Étape 1).
2. Création des véhicules et des agents d'intersection autonomes (Étapes 2 et 3).
3. Échange de messages et coordination entre agents voisins (Étape 4).
4. Évaluation de la baseline classique à cycle fixe et calcul des métriques (Étapes 5 et 6).
"""

from __future__ import annotations

from src.agents import AgentIntersection, GestionnaireVehicules, Vehicule
from src.communication import CoordinateurTrafic
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie
from src.simulation import StrategieCycleFixe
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

    # Axe principal Ouest -> C1 -> C2 -> Est
    reseau.ajouter_route(
        Route("R_O_C1", "I_OUEST", "I_C1", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C1_C2", "I_C1", "I_C2", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C2_E", "I_C2", "I_EST", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    # Branches perpendiculaires Nord -> C1 et Nord -> C2
    reseau.ajouter_route(
        Route("R_N1_C1", "I_NORD_1", "I_C1", 100.0, Direction.SUD, (Voie("V0", 0, Direction.SUD),))
    )
    reseau.ajouter_route(
        Route("R_N2_C2", "I_NORD_2", "I_C2", 100.0, Direction.SUD, (Voie("V0", 0, Direction.SUD),))
    )

    reseau.valider_coherence()
    return reseau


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

    print(f"Voisins de AG_C2 : {coordinateur.obtenir_agents_voisins('AG_C2')}")
    print(
        f"Phases avant coordination : AG_C1={ag_c1.phase_actuelle.value}, "
        f"AG_C2={ag_c2.phase_actuelle.value}"
    )

    transitions = coordinateur.coordonner_etape(
        gestionnaire_vehicules=gestionnaire, horodatage=6.0
    )
    print(f"Messages transmis sur le bus : {len(coordinateur.bus.historique)}")
    print(
        f"Transitions appliquées : "
        f"AG_C1={transitions['AG_C1'].value if transitions['AG_C1'] else 'AUCUNE'}, "
        f"AG_C2={transitions['AG_C2'].value if transitions['AG_C2'] else 'AUCUNE'}"
    )


def demonstrer_baseline_et_metriques(reseau: ReseauRoutier) -> None:
    """Exécute la baseline classique sur deux scénarios et affiche les métriques."""
    print("\n--- [Étapes 5 & 6] Évaluation de la baseline classique (Cycle Fixe) ---")
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)

    scenarios = [
        ScenarioTrafic(
            nom="Scénario 1 - Trafic fluide",
            reseau=reseau,
            strategie=strategie,
            nombre_vehicules=4,
            nombre_cycles=3,
            vitesse_vehicule=10.0,
            graine=42,
        ),
        ScenarioTrafic(
            nom="Scénario 2 - Trafic dense",
            reseau=reseau,
            strategie=strategie,
            nombre_vehicules=12,
            nombre_cycles=3,
            vitesse_vehicule=10.0,
            graine=42,
        ),
    ]

    for scenario in scenarios:
        resultat = executer_experience(scenario)
        print()
        print(formater_resume(resultat))


def main() -> None:
    """Point d'entrée principal de démonstration (sans Reinforcement Learning)."""
    print("=================================================================")
    print("  Système Multi-Agents Coopératif — Trafic Urbain (Étapes 1 à 6) ")
    print("=================================================================")

    reseau = construire_reseau_demonstration()
    print(
        f"\n[Étape 1] Réseau initialisé : {len(reseau.intersections)} intersections, "
        f"{len(reseau.routes)} routes."
    )

    demonstrer_coordination(reseau)
    demonstrer_baseline_et_metriques(reseau)


if __name__ == "__main__":
    main()
