"""Tests unitaires et d'intégration des métriques et expérimentations (Étape 6)."""

import json
from pathlib import Path

from main import construire_reseau_demonstration
from src.agents import GestionnaireVehicules, PhaseCirculation, Vehicule
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie
from src.simulation import StrategieCycleFixe
from src.utils.experiments import generer_vehicules_aleatoires
from src.utils import (
    CollecteurMetriques,
    ScenarioTrafic,
    executer_experience,
    exporter_resultats_json,
    formater_resume,
)


def _creer_reseau_evaluation() -> ReseauRoutier:
    """Crée un réseau urbain simple pour l'évaluation des scénarios."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection("I_OUEST", Position(-100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_CENTRE", Position(0.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_EST", Position(100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I_NORD", Position(0.0, 100.0)))

    reseau.ajouter_route(
        Route("R_O_C", "I_OUEST", "I_CENTRE", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_C_E", "I_CENTRE", "I_EST", 100.0, Direction.EST, (Voie("V0", 0, Direction.EST),))
    )
    reseau.ajouter_route(
        Route("R_N_C", "I_NORD", "I_CENTRE", 100.0, Direction.SUD, (Voie("V0", 0, Direction.SUD),))
    )
    return reseau


def test_verification_formules_metriques() -> None:
    """Vérifie l'exactitude arithmétique des formules sur des données contrôlées."""
    reseau = _creer_reseau_evaluation()
    gestionnaire = GestionnaireVehicules(reseau)
    v1 = Vehicule("V1", "R_O_C", 0, 50.0, "I_CENTRE", Direction.EST)
    gestionnaire.ajouter_vehicule(v1)

    collecteur = CollecteurMetriques()
    # Pas 1 (t=1.0) : V1 en attente
    collecteur.enregistrer_pas(gestionnaire, dt=1.0, temps_courant=1.0)
    # Pas 2 (t=2.0) : V1 avance puis arrive
    v1.deplacer(50.0, reseau)
    collecteur.enregistrer_pas(gestionnaire, dt=1.0, temps_courant=2.0)

    res = collecteur.calculer_resultats(gestionnaire)
    assert res.vehicules_generes == 1
    assert res.vehicules_arrives == 1
    assert res.vehicules_restants == 0
    assert res.temps_attente_moyen == 1.0
    assert res.temps_parcours_moyen == 2.0
    assert res.longueur_moyenne_file == 0.5
    assert res.longueur_maximale_file == 1
    assert res.debit_circulation == 0.5
    assert res.nombre_arrets == 1


def test_valeurs_limites_metriques() -> None:
    """Vérifie les valeurs limites lorsque aucun pas ou aucune arrivée n'a lieu."""
    reseau = _creer_reseau_evaluation()
    gestionnaire = GestionnaireVehicules(reseau)
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C", 0, 0.0, "I_EST", Direction.EST))

    collecteur = CollecteurMetriques()
    res = collecteur.calculer_resultats(gestionnaire)

    assert res.vehicules_generes == 1
    assert res.vehicules_arrives == 0
    assert res.vehicules_restants == 1
    # Aucun véhicule arrivé -> temps_parcours_moyen ne doit pas être fixé artificiellement à 0
    assert res.temps_parcours_moyen is None
    assert res.debit_circulation == 0.0


def test_simulation_sans_vehicule() -> None:
    """Vérifie une simulation complète avec 0 véhicule."""
    reseau = _creer_reseau_evaluation()
    scenario = ScenarioTrafic(
        nom="Vide",
        reseau=reseau,
        strategie=StrategieCycleFixe(duree_vert=4.0, duree_orange=2.0),
        nombre_vehicules=0,
        nombre_cycles=1,
    )
    resultat = executer_experience(scenario)
    m = resultat.metriques

    assert m.vehicules_generes == 0
    assert m.vehicules_arrives == 0
    assert m.vehicules_restants == 0
    assert m.temps_attente_moyen == 0.0
    assert m.temps_parcours_moyen is None
    assert m.longueur_moyenne_file == 0.0
    assert m.longueur_maximale_file == 0
    assert m.debit_circulation == 0.0
    assert m.nombre_arrets == 0


def test_simulation_un_seul_vehicule() -> None:
    """Vérifie une simulation avec 1 véhicule traversant I_CENTRE au vert."""
    reseau = _creer_reseau_evaluation()
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C", 0, 0.0, "I_EST", Direction.EST))

    scenario = ScenarioTrafic(
        nom="Un seul véhicule",
        reseau=reseau,
        strategie=StrategieCycleFixe(duree_vert=15.0, duree_orange=2.0),
        nombre_vehicules=1,
        nombre_cycles=1,
        vitesse_vehicule=20.0,
    )
    resultat = executer_experience(
        scenario,
        gestionnaire_personnalise=gestionnaire,
        phases_initiales={"I_CENTRE": PhaseCirculation.EST_OUEST_VERT},
    )
    m = resultat.metriques

    assert m.vehicules_generes == 1
    assert m.vehicules_arrives == 1
    assert m.vehicules_restants == 0
    assert m.temps_attente_moyen == 0.0
    assert m.temps_parcours_moyen == 10.0
    assert m.nombre_arrets == 0


def test_simulation_plusieurs_vehicules() -> None:
    """Vérifie l'évaluation avec plusieurs véhicules sur le réseau."""
    reseau = _creer_reseau_evaluation()
    scenario = ScenarioTrafic(
        nom="Multi-véhicules",
        reseau=reseau,
        strategie=StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0),
        nombre_vehicules=6,
        nombre_cycles=2,
        vitesse_vehicule=15.0,
        graine=42,
    )
    resultat = executer_experience(scenario)
    m = resultat.metriques

    assert m.vehicules_generes == 6
    assert m.vehicules_arrives + m.vehicules_restants == 6
    assert m.duree_simulation == 28.0


def test_verification_temps_attente() -> None:
    """Vérifie le calcul réel du temps d'attente lorsqu'un véhicule est bloqué au rouge."""
    reseau = _creer_reseau_evaluation()
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    # Placé juste devant I_CENTRE (90m), vitesse=10m/s -> atteint 100m au pas 1
    # I_CENTRE démarre en NORD_SUD_VERT (5s) + NORD_SUD_ORANGE (2s) = 7s de rouge pour EST
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C", 0, 90.0, "I_EST", Direction.EST))

    scenario = ScenarioTrafic(
        nom="Attente feu rouge",
        reseau=reseau,
        strategie=StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0),
        nombre_vehicules=1,
        nombre_cycles=2,
        vitesse_vehicule=10.0,
    )
    resultat = executer_experience(scenario, gestionnaire_personnalise=gestionnaire)
    m = resultat.metriques

    assert m.vehicules_arrives == 1
    # Bloqué aux pas t=1..6 (6.0s), puis traverse dès le passage au vert à t=7.0s
    assert m.temps_attente_moyen == 6.0
    assert m.nombre_arrets == 1
    assert m.longueur_maximale_file == 1


def test_verification_debit_circulation() -> None:
    """Vérifie le calcul exact du débit (véhicules arrivés / durée totale)."""
    reseau = _creer_reseau_evaluation()
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R_O_C", 0, 50.0, "I_CENTRE", Direction.EST))
    gestionnaire.ajouter_vehicule(Vehicule("V2", "R_N_C", 0, 50.0, "I_CENTRE", Direction.SUD))

    scenario = ScenarioTrafic(
        nom="Débit",
        reseau=reseau,
        strategie=StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0),
        nombre_vehicules=2,
        nombre_cycles=1,  # durée = 14.0s
        vitesse_vehicule=10.0,
    )
    resultat = executer_experience(scenario, gestionnaire_personnalise=gestionnaire)
    m = resultat.metriques

    assert m.vehicules_arrives == 2
    assert m.duree_simulation == 14.0
    assert m.debit_circulation == 2.0 / 14.0


def test_reproductibilite_avec_meme_graine() -> None:
    """Vérifie que deux répétitions avec la même graine donnent exactement les mêmes métriques."""
    reseau_1 = _creer_reseau_evaluation()
    reseau_2 = _creer_reseau_evaluation()
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)

    s1 = ScenarioTrafic("Scénario A", reseau_1, strategie, nombre_vehicules=5, nombre_cycles=2, graine=123)
    s2 = ScenarioTrafic("Scénario A", reseau_2, strategie, nombre_vehicules=5, nombre_cycles=2, graine=123)

    r1 = executer_experience(s1)
    r2 = executer_experience(s2)

    assert r1.metriques == r2.metriques


def test_export_resultats_json_et_resume(tmp_path: Path) -> None:
    """Vérifie l'export JSON des résultats et la génération du résumé lisible."""
    reseau = _creer_reseau_evaluation()
    scenario = ScenarioTrafic(
        nom="Export Test",
        reseau=reseau,
        strategie=StrategieCycleFixe(duree_vert=4.0, duree_orange=2.0),
        nombre_vehicules=3,
        nombre_cycles=1,
        graine=7,
    )
    resultat = executer_experience(scenario)

    fichier_json = exporter_resultats_json(resultat, tmp_path / "resultat.json")
    assert fichier_json.exists()

    contenu = json.loads(fichier_json.read_text(encoding="utf-8"))
    assert contenu["nom_scenario"] == "Export Test"
    assert contenu["graine"] == 7
    assert contenu["metriques"]["vehicules_generes"] == 3

    resume = formater_resume(resultat)
    assert "Export Test" in resume
    assert "Temps d'attente moyen" in resume
    assert "Débit de circulation" in resume


def test_generation_destinations_atteignables() -> None:
    """Chaque véhicule généré doit pouvoir rejoindre sa destination."""
    reseau = construire_reseau_demonstration()
    for graine in range(200):
        gestionnaire = generer_vehicules_aleatoires(reseau, 12, graine=graine)
        assert len(gestionnaire.vehicules) == 12
        for vehicule in gestionnaire.vehicules.values():
            depart = reseau.obtenir_route(vehicule.route_id).destination_id
            vus, pile = {depart}, [depart]
            while pile:
                for route in reseau.obtenir_routes_accessibles(pile.pop()):
                    if route.destination_id not in vus:
                        vus.add(route.destination_id)
                        pile.append(route.destination_id)
            assert vehicule.destination_id in vus, (graine, vehicule.id)
