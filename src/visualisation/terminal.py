"""Affichage en temps réel de la grille 3x4 dans le terminal Windows (stdlib uniquement)."""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from typing import Optional

from src.agents import AgentIntersection, EtatFeu, EtatVehicule, GestionnaireVehicules
from src.communication import CoordinateurTrafic
from src.environment import Direction, ReseauRoutier, construire_grille
from src.simulation import SimulateurTrafic, StrategieCycleFixe
from src.utils import CollecteurMetriques, generer_vehicules_aleatoires, identifier_carrefours

ANSI_VERT = "\033[92m"
ANSI_ORANGE = "\033[93m"
ANSI_ROUGE = "\033[91m"
ANSI_GRAS = "\033[1m"
ANSI_RESET = "\033[0m"
ANSI_EFFACER_ECRAN = "\033[H\033[J"

COULEUR_PAR_ETAT_FEU: dict[EtatFeu, str] = {
    EtatFeu.VERT: ANSI_VERT,
    EtatFeu.ORANGE: ANSI_ORANGE,
    EtatFeu.ROUGE: ANSI_ROUGE,
}

_REGEX_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def longueur_visible(texte: str) -> int:
    """Retourne la longueur d'une ligne sans compter les séquences ANSI."""
    return len(_REGEX_ANSI.sub("", texte))


def activer_ansi_windows() -> None:
    """Active le traitement des séquences ANSI dans le terminal Windows."""
    if os.name == "nt":
        os.system("")


def _symbole_feu(etat: EtatFeu, symbole: str, avec_couleur: bool = True) -> str:
    """Formate un symbole de feu coloré en ANSI."""
    if not avec_couleur:
        return symbole
    return f"{COULEUR_PAR_ETAT_FEU[etat]}{symbole}{ANSI_RESET}"


def _compteurs_route(
    reseau: ReseauRoutier,
    gestionnaire: GestionnaireVehicules,
    origine_id: str,
    destination_id: str,
) -> tuple[int, int]:
    """Retourne `(nb_vehicules_actifs, nb_a_l_arret)` sur la route `origine -> destination`."""
    route_id = f"R_{origine_id}_{destination_id}"
    if route_id not in reseau.routes:
        return 0, 0
    total = 0
    arret = 0
    for vehicule in gestionnaire.vehicules_sur_route(route_id):
        if vehicule.est_arrive():
            continue
        total += 1
        if vehicule.etat == EtatVehicule.EN_ATTENTE:
            arret += 1
    return total, arret


def _formater_segment_horizontal(
    reseau: ReseauRoutier,
    gestionnaire: GestionnaireVehicules,
    gauche_id: str,
    droite_id: str,
) -> str:
    """Formate les deux sens d'un segment horizontal sur 10 colonnes visibles."""
    t_est, a_est = _compteurs_route(reseau, gestionnaire, gauche_id, droite_id)
    t_ouest, a_ouest = _compteurs_route(reseau, gestionnaire, droite_id, gauche_id)
    return f" >{t_est}/{a_est} <{t_ouest}/{a_ouest} "[:10].ljust(10)


def _formater_segment_vertical(
    reseau: ReseauRoutier,
    gestionnaire: GestionnaireVehicules,
    haut_id: str,
    bas_id: str,
) -> str:
    """Formate les deux sens d'un segment vertical sur 9 colonnes visibles."""
    t_sud, a_sud = _compteurs_route(reseau, gestionnaire, haut_id, bas_id)
    t_nord, a_nord = _compteurs_route(reseau, gestionnaire, bas_id, haut_id)
    return f"v{t_sud}/{a_sud} ^{t_nord}/{a_nord}"[:9].center(9)


def _formater_carrefour(
    cid: str,
    agent: Optional[AgentIntersection],
    avec_couleur: bool = True,
) -> str:
    """Formate un carrefour `[C12 | -]` sur 8 colonnes visibles."""
    if agent is None:
        feux_str = "? ?"
    else:
        sym_ns = _symbole_feu(agent.feux[Direction.NORD], "|", avec_couleur=avec_couleur)
        sym_eo = _symbole_feu(agent.feux[Direction.EST], "-", avec_couleur=avec_couleur)
        feux_str = f"{sym_ns} {sym_eo}"
    return f"[{cid:<3} {feux_str}]"


def rendre_grille_terminal(
    simulateur: SimulateurTrafic,
    attente_moyenne: float = 0.0,
    avec_couleur: bool = True,
) -> str:
    """Génère le rendu texte complet de la grille 3x4 en lisant le simulateur sans le modifier."""
    reseau: ReseauRoutier = simulateur._reseau  # noqa: SLF001 (lecture seule)
    gestionnaire: GestionnaireVehicules = simulateur._gestionnaire  # noqa: SLF001
    agents_par_intersection: dict[str, AgentIntersection] = {
        agent.intersection_id: agent
        for agent in simulateur._agents.values()  # noqa: SLF001
    }

    lignes_sortie: list[str] = []
    titre = "=== Trafic Urbain 3x4 (C1..C12) | Feux: | NS, - EO | Routes: total/arret ==="
    lignes_sortie.append(titre[:100])

    # En-tête bords Nord (N1..N4 alignés au-dessus des 4 colonnes)
    entete_nord = " " * 13 + (" " * 10).join(f"{'N' + str(c + 1):^8}" for c in range(4))
    lignes_sortie.append(entete_nord)

    # Segments verticaux du bord Nord vers la ligne 0
    seg_nord = " " * 13 + (" " * 9).join(
        _formater_segment_vertical(reseau, gestionnaire, f"B_N_{c + 1}", f"C{c + 1}")
        for c in range(4)
    )
    lignes_sortie.append(seg_nord)

    # 3 lignes de carrefours
    for r in range(3):
        bord_o = f"O{r + 1} "
        bord_e = f" E{r + 1}"
        c_row = [f"C{r * 4 + c + 1}" for c in range(4)]

        morceaux = [
            bord_o,
            _formater_segment_horizontal(reseau, gestionnaire, f"B_O_{r + 1}", c_row[0]),
        ]
        for c in range(4):
            cid = c_row[c]
            morceaux.append(
                _formater_carrefour(
                    cid, agents_par_intersection.get(cid), avec_couleur=avec_couleur
                )
            )
            if c < 3:
                morceaux.append(
                    _formater_segment_horizontal(reseau, gestionnaire, cid, c_row[c + 1])
                )
            else:
                morceaux.append(
                    _formater_segment_horizontal(reseau, gestionnaire, cid, f"B_E_{r + 1}")
                )
        morceaux.append(bord_e)
        lignes_sortie.append("".join(morceaux))

        # Segments verticaux vers la ligne suivante ou le bord Sud
        if r < 2:
            c_suiv = [f"C{(r + 1) * 4 + c + 1}" for c in range(4)]
            seg_v = " " * 13 + (" " * 9).join(
                _formater_segment_vertical(reseau, gestionnaire, c_row[c], c_suiv[c])
                for c in range(4)
            )
        else:
            seg_v = " " * 13 + (" " * 9).join(
                _formater_segment_vertical(reseau, gestionnaire, c_row[c], f"B_S_{c + 1}")
                for c in range(4)
            )
        lignes_sortie.append(seg_v)

    # Pied bords Sud (S1..S4)
    pied_sud = " " * 13 + (" " * 10).join(f"{'S' + str(c + 1):^8}" for c in range(4))
    lignes_sortie.append(pied_sud)

    # Compteurs en bas
    tous_vehicules = list(gestionnaire.vehicules.values())
    nb_arrives = sum(1 for v in tous_vehicules if v.est_arrive())
    nb_en_attente = sum(1 for v in tous_vehicules if v.etat == EtatVehicule.EN_ATTENTE)
    nb_actifs = len(tous_vehicules) - nb_arrives

    lignes_sortie.append("-" * 88)
    lignes_sortie.append(
        f"Temps: {simulateur.temps_total:5.1f}s | Arrives: {nb_arrives:3d} | "
        f"En attente: {nb_en_attente:3d} | Actifs: {nb_actifs:3d} | "
        f"Attente moy: {attente_moyenne:5.2f}s"
    )
    return "\n".join(lignes_sortie)


def construire_parser() -> argparse.ArgumentParser:
    """Construit le parseur d'arguments CLI pour la visualisation terminal."""
    parser = argparse.ArgumentParser(
        description="Visualisation en grille 3x4 dans le terminal (sans dépendance externe)."
    )
    parser.add_argument(
        "--strategie",
        choices=["fixe", "adaptatif", "coordonne"],
        default="fixe",
        help="Stratégie de contrôle des feux (défaut: fixe).",
    )
    parser.add_argument(
        "--vehicules",
        type=int,
        default=40,
        help="Nombre initial de véhicules générés aux entrées (défaut: 40).",
    )
    parser.add_argument(
        "--graine",
        type=int,
        default=42,
        help="Graine aléatoire pour la reproductibilité (défaut: 42).",
    )
    parser.add_argument(
        "--vitesse-affichage",
        type=float,
        default=0.5,
        help="Pause en secondes entre chaque pas (défaut: 0.5).",
    )
    parser.add_argument(
        "--pas-a-pas",
        action="store_true",
        help="Attend l'appui sur Entrée à chaque pas de simulation.",
    )
    parser.add_argument(
        "--cycles",
        type=int,
        default=2,
        help="Nombre de cycles de simulation à exécuter (défaut: 2).",
    )
    return parser


def lancer_visualisation(argv: Optional[list[str]] = None) -> None:
    """Exécute la simulation sur la grille 3x4 avec rafraîchissement terminal sur place."""
    args = construire_parser().parse_args(argv)
    activer_ansi_windows()

    reseau = construire_grille(lignes=3, colonnes=4, longueur=100.0)
    strategie = StrategieCycleFixe(duree_vert=5.0, duree_orange=2.0)

    carrefours = identifier_carrefours(reseau)
    agents: dict[str, AgentIntersection] = {}
    est_adaptatif = args.strategie in {"adaptatif", "coordonne"}

    for cid in carrefours:
        aid = f"AG_{cid}"
        if est_adaptatif:
            agents[aid] = AgentIntersection(
                id=aid,
                intersection_id=cid,
                reseau=reseau,
                duree_min_vert=2.0,
                duree_max_vert=strategie.duree_vert,
                duree_orange=strategie.duree_orange,
            )
        else:
            agents[aid] = strategie.creer_agent(aid, cid, reseau)

    coordinateur: Optional[CoordinateurTrafic] = None
    if args.strategie == "coordonne":
        coordinateur = CoordinateurTrafic(reseau)
        for aid in sorted(agents.keys()):
            coordinateur.enregistrer_agent(agents[aid])

    gestionnaire = generer_vehicules_aleatoires(
        reseau=reseau,
        nombre_vehicules=args.vehicules,
        graine=args.graine,
        depart_entrees_uniquement=True,
    )

    simulateur = SimulateurTrafic(
        reseau=reseau,
        gestionnaire_vehicules=gestionnaire,
        agents=agents,
        strategie=strategie,
        vitesse_vehicule=20.0,
        coordinateur=coordinateur,
        mode_adaptatif=(args.strategie == "adaptatif"),
    )

    collecteur = CollecteurMetriques()
    dt = 1.0
    nb_pas = max(1, int(round((args.cycles * strategie.duree_cycle_complet) / dt)))

    for _ in range(nb_pas):
        simulateur.executer_pas(dt)
        collecteur.enregistrer_pas(gestionnaire, dt=dt, temps_courant=simulateur.temps_total)
        metriques = collecteur.calculer_resultats(gestionnaire)

        ecran = rendre_grille_terminal(
            simulateur, attente_moyenne=metriques.temps_attente_moyen
        )
        sys.stdout.write(ANSI_EFFACER_ECRAN + ecran + "\n")
        sys.stdout.flush()

        if args.pas_a_pas:
            input("Appuyez sur Entrée pour le pas suivant...")
        elif args.vitesse_affichage > 0:
            time.sleep(args.vitesse_affichage)


if __name__ == "__main__":
    lancer_visualisation()
