"""Tests unitaires et d'intégration de la visualisation terminal (stdlib uniquement)."""

from src.agents import GestionnaireVehicules, PhaseCirculation, Vehicule
from src.environment import Direction, construire_grille
from src.simulation import SimulateurTrafic, StrategieCycleFixe
from src.utils import identifier_carrefours
from src.visualisation import construire_parser, lancer_visualisation, rendre_grille_terminal
from src.visualisation.terminal import ANSI_ROUGE, ANSI_VERT, longueur_visible


def _creer_simulateur_3x4() -> SimulateurTrafic:
    """Crée un simulateur sur la grille 3x4 avec un véhicule roulant et un bloqué."""
    reseau = construire_grille(lignes=3, colonnes=4, longueur=100.0)
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)
    agents = {
        f"AG_{cid}": strategie.creer_agent(
            f"AG_{cid}", cid, reseau, phase_initiale=PhaseCirculation.NORD_SUD_VERT
        )
        for cid in identifier_carrefours(reseau)
    }
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=5.0)
    gestionnaire.ajouter_vehicule(
        Vehicule("V1", "R_B_N_1_C1", 0, 20.0, "B_S_1", Direction.SUD)
    )
    gestionnaire.ajouter_vehicule(
        Vehicule("V2", "R_B_O_1_C1", 0, 95.0, "B_E_1", Direction.EST)
    )
    sim = SimulateurTrafic(reseau, gestionnaire, agents, strategie, vitesse_vehicule=10.0)
    sim.executer_pas(1.0)
    return sim


def test_rendu_grille_largeur_et_contenu() -> None:
    """Vérifie C1..C12, les couleurs ANSI, les compteurs et la largeur <= 100 colonnes."""
    sim = _creer_simulateur_3x4()
    rendu = rendre_grille_terminal(sim, attente_moyenne=0.5, avec_couleur=True)

    assert ANSI_VERT in rendu
    assert ANSI_ROUGE in rendu
    for i in range(1, 13):
        assert f"C{i}" in rendu

    # V2 est à l'arrêt sur R_B_O_1_C1 (1/1), V1 roule sur R_B_N_1_C1 (1/0)
    assert "1/1" in rendu
    assert "1/0" in rendu
    assert "Temps:   1.0s" in rendu
    assert "Arrives:   0" in rendu
    assert "En attente:   1" in rendu
    assert "Attente moy:  0.50s" in rendu

    for ligne in rendu.splitlines():
        assert longueur_visible(ligne) <= 100


def test_rendu_ne_modifie_pas_simulateur() -> None:
    """Vérifie que rendre_grille_terminal lit le simulateur sans jamais le modifier."""
    sim = _creer_simulateur_3x4()

    temps_avant = sim.temps_total
    pas_avant = sim.nombre_pas
    vehicules_avant = {
        vid: (v.route_id, v.progression, v.etat)
        for vid, v in sim._gestionnaire.vehicules.items()
    }
    agents_avant = {
        aid: (a.phase_actuelle, dict(a.feux), a.temps_ecoule_phase)
        for aid, a in sim._agents.items()
    }

    _ = rendre_grille_terminal(sim, attente_moyenne=1.0)

    assert sim.temps_total == temps_avant
    assert sim.nombre_pas == pas_avant
    assert {
        vid: (v.route_id, v.progression, v.etat)
        for vid, v in sim._gestionnaire.vehicules.items()
    } == vehicules_avant
    assert {
        aid: (a.phase_actuelle, dict(a.feux), a.temps_ecoule_phase)
        for aid, a in sim._agents.items()
    } == agents_avant


def test_cli_options_et_execution() -> None:
    """Vérifie le parseur CLI et l'exécution complète sans erreur."""
    args = construire_parser().parse_args(
        [
            "--strategie",
            "coordonne",
            "--vehicules",
            "40",
            "--graine",
            "42",
            "--vitesse-affichage",
            "0.5",
            "--pas-a-pas",
        ]
    )
    assert args.strategie == "coordonne"
    assert args.vehicules == 40
    assert args.graine == 42
    assert args.vitesse_affichage == 0.5
    assert args.pas_a_pas is True

    # Exécution rapide sans pause
    lancer_visualisation(
        [
            "--strategie",
            "adaptatif",
            "--vehicules",
            "10",
            "--graine",
            "42",
            "--vitesse-affichage",
            "0",
            "--cycles",
            "1",
        ]
    )
