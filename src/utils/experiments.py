"""Gestion des scénarios expérimentaux, génération reproductible et export des résultats."""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from src.agents import (
    AgentIntersection,
    CollisionVoieError,
    GestionnaireVehicules,
    PhaseCirculation,
    Vehicule,
)
from src.communication import CoordinateurTrafic
from src.environment import ReseauRoutier
from src.simulation import SimulateurTrafic, StrategieCycleFixe
from src.utils.metrics import CollecteurMetriques, ResultatMetriques


@dataclass(frozen=True)
class ScenarioTrafic:
    """Configuration complète d'un scénario expérimental reproductible."""

    nom: str
    reseau: ReseauRoutier
    strategie: StrategieCycleFixe
    nombre_vehicules: int
    nombre_cycles: int
    dt: float = 1.0
    vitesse_vehicule: float = 10.0
    distance_securite: float = 5.0
    graine: Optional[int] = None
    mode_adaptatif: bool = False
    utiliser_coordination: bool = False
    duree_min_vert_adaptatif: Optional[float] = None


@dataclass(frozen=True)
class ResultatExperience:
    """Résultat complet d'une expérience de simulation."""

    nom_scenario: str
    graine: Optional[int]
    metriques: ResultatMetriques


def _atteignable(reseau: ReseauRoutier, depart: str, arrivee: str) -> bool:
    """Indique si une suite de routes mène de `depart` à `arrivee`."""
    vus, pile = {depart}, [depart]
    while pile:
        for route in reseau.obtenir_routes_accessibles(pile.pop()):
            if route.destination_id not in vus:
                vus.add(route.destination_id)
                pile.append(route.destination_id)
    return arrivee in vus


def generer_vehicules_aleatoires(
    reseau: ReseauRoutier,
    nombre_vehicules: int,
    graine: Optional[int] = None,
    distance_securite: float = 5.0,
) -> GestionnaireVehicules:
    """Génère des véhicules valides de façon reproductible à partir d'une graine aléatoire."""
    gestionnaire = GestionnaireVehicules(reseau, distance_securite=distance_securite)
    if nombre_vehicules <= 0:
        return gestionnaire

    rng = random.Random(graine)
    routes_disponibles = sorted(reseau.routes.values(), key=lambda r: r.id)
    if not routes_disponibles:
        return gestionnaire

    generes = 0
    tentatives = 0
    max_tentatives = nombre_vehicules * 50

    while generes < nombre_vehicules and tentatives < max_tentatives:
        tentatives += 1
        route = rng.choice(routes_disponibles)
        voie = rng.choice(route.voies)
        # Chercher les destinations atteignables depuis la fin de cette route
        destinations_possibles = sorted(
            iid
            for iid in reseau.intersections
            if iid != route.origine_id and _atteignable(reseau, route.destination_id, iid)
        )
        if not destinations_possibles:
            continue

        destination_id = rng.choice(destinations_possibles)
        progression = round(rng.uniform(0.0, max(0.0, route.longueur - 1.0)), 2)

        vehicule = Vehicule(
            id=f"VEH_{generes + 1}",
            route_id=route.id,
            voie_index=voie.index,
            progression=progression,
            destination_id=destination_id,
            direction=route.direction,
        )
        try:
            gestionnaire.ajouter_vehicule(vehicule)
            generes += 1
        except CollisionVoieError:
            continue

    return gestionnaire


def executer_experience(
    scenario: ScenarioTrafic,
    gestionnaire_personnalise: Optional[GestionnaireVehicules] = None,
    phases_initiales: Optional[dict[str, PhaseCirculation]] = None,
) -> ResultatExperience:
    """Exécute un scénario de trafic complet et retourne les métriques mesurées."""
    if gestionnaire_personnalise is not None:
        gestionnaire = gestionnaire_personnalise
    else:
        gestionnaire = generer_vehicules_aleatoires(
            reseau=scenario.reseau,
            nombre_vehicules=scenario.nombre_vehicules,
            graine=scenario.graine,
            distance_securite=scenario.distance_securite,
        )

    agents: dict[str, AgentIntersection] = {}
    est_adaptatif = scenario.mode_adaptatif or scenario.utiliser_coordination
    duree_min_vert = (
        scenario.duree_min_vert_adaptatif
        if scenario.duree_min_vert_adaptatif is not None
        else min(2.0, scenario.strategie.duree_vert)
    )

    for intersection_id in sorted(scenario.reseau.intersections.keys()):
        agent_id = f"AG_{intersection_id}"
        phase_init = (
            phases_initiales.get(intersection_id, PhaseCirculation.NORD_SUD_VERT)
            if phases_initiales
            else PhaseCirculation.NORD_SUD_VERT
        )
        if est_adaptatif:
            agents[agent_id] = AgentIntersection(
                id=agent_id,
                intersection_id=intersection_id,
                reseau=scenario.reseau,
                phase_actuelle=phase_init,
                duree_min_vert=duree_min_vert,
                duree_max_vert=scenario.strategie.duree_vert,
                duree_orange=scenario.strategie.duree_orange,
            )
        else:
            agents[agent_id] = scenario.strategie.creer_agent(
                agent_id=agent_id,
                intersection_id=intersection_id,
                reseau=scenario.reseau,
                phase_initiale=phase_init,
            )

    coordinateur: Optional[CoordinateurTrafic] = None
    if scenario.utiliser_coordination:
        coordinateur = CoordinateurTrafic(scenario.reseau)
        for agent_id in sorted(agents.keys()):
            coordinateur.enregistrer_agent(agents[agent_id])

    simulateur = SimulateurTrafic(
        reseau=scenario.reseau,
        gestionnaire_vehicules=gestionnaire,
        agents=agents,
        strategie=scenario.strategie,
        vitesse_vehicule=scenario.vitesse_vehicule,
        distance_securite=scenario.distance_securite,
        coordinateur=coordinateur,
        mode_adaptatif=scenario.mode_adaptatif,
    )

    collecteur = CollecteurMetriques()
    duree_totale = scenario.nombre_cycles * scenario.strategie.duree_cycle_complet
    nombre_pas = max(1, int(round(duree_totale / scenario.dt)))

    for _ in range(nombre_pas):
        simulateur.executer_pas(scenario.dt)
        collecteur.enregistrer_pas(
            gestionnaire=gestionnaire,
            dt=scenario.dt,
            temps_courant=simulateur.temps_total,
        )

    metriques = collecteur.calculer_resultats(gestionnaire)
    return ResultatExperience(
        nom_scenario=scenario.nom,
        graine=scenario.graine,
        metriques=metriques,
    )


def exporter_resultats_json(resultat: ResultatExperience, chemin_fichier: str | Path) -> Path:
    """Exporte les résultats d'une expérience au format JSON."""
    cible = Path(chemin_fichier)
    cible.parent.mkdir(parents=True, exist_ok=True)
    donnees = {
        "nom_scenario": resultat.nom_scenario,
        "graine": resultat.graine,
        "metriques": asdict(resultat.metriques),
    }
    cible.write_text(json.dumps(donnees, indent=2, ensure_ascii=False), encoding="utf-8")
    return cible


def formater_resume(resultat: ResultatExperience) -> str:
    """Génère un résumé textuel lisible des métriques mesurées."""
    m = resultat.metriques
    parcours_str = (
        f"{m.temps_parcours_moyen:.2f} s"
        if m.temps_parcours_moyen is not None
        else "N/A (aucun véhicule arrivé)"
    )
    return (
        f"=== Résumé : {resultat.nom_scenario} (graine={resultat.graine}) ===\n"
        f"- Durée simulée         : {m.duree_simulation:.2f} s\n"
        f"- Véhicules générés     : {m.vehicules_generes} véhicules\n"
        f"- Véhicules arrivés     : {m.vehicules_arrives} véhicules\n"
        f"- Véhicules restants    : {m.vehicules_restants} véhicules\n"
        f"- Temps d'attente moyen : {m.temps_attente_moyen:.2f} s\n"
        f"- Temps parcours moyen  : {parcours_str}\n"
        f"- Longueur moy. file    : {m.longueur_moyenne_file:.2f} véhicules\n"
        f"- Longueur max. file    : {m.longueur_maximale_file} véhicules\n"
        f"- Débit de circulation  : {m.debit_circulation:.4f} veh/s\n"
        f"- Nombre d'arrêts       : {m.nombre_arrets} événements"
    )
