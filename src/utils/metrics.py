"""Collecte d'événements et calcul des métriques de performance du trafic."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from src.agents import EtatVehicule, GestionnaireVehicules


@dataclass(frozen=True)
class ResultatMetriques:
    """Ensemble des métriques mesurées lors d'une simulation.

    Unités :
        - vehicules_generes, vehicules_arrives, vehicules_restants : véhicules
        - temps_attente_moyen : secondes (s)
        - temps_parcours_moyen : secondes (s), ou None si aucun véhicule n'est arrivé
        - longueur_moyenne_file, longueur_maximale_file : véhicules
        - debit_circulation : véhicules / seconde (veh/s)
        - nombre_arrets : événements de blocage
        - duree_simulation : secondes (s)
    """

    vehicules_generes: int
    vehicules_arrives: int
    vehicules_restants: int
    temps_attente_moyen: float
    temps_parcours_moyen: Optional[float]
    longueur_moyenne_file: float
    longueur_maximale_file: int
    debit_circulation: float
    nombre_arrets: int
    duree_simulation: float


class CollecteurMetriques:
    """Observe l'état des véhicules à chaque pas et calcule les métriques réelles."""

    def __init__(self) -> None:
        self._vehicules_vus: set[str] = set()
        self._temps_entree: dict[str, float] = {}
        self._temps_arrivee: dict[str, float] = {}
        self._temps_attente: dict[str, float] = {}
        self._etat_precedent: dict[str, EtatVehicule] = {}
        self._nombre_arrets: int = 0
        self._files_totales_par_pas: list[int] = []
        self._max_file_route: int = 0
        self._temps_simule: float = 0.0

    def enregistrer_pas(
        self, gestionnaire: GestionnaireVehicules, dt: float, temps_courant: float
    ) -> None:
        """Collecte les observations de tous les véhicules à l'issue d'un pas de durée `dt`."""
        self._temps_simule = temps_courant
        en_attente_par_route: dict[str, int] = {}
        total_en_attente_pas = 0

        for vehicule in gestionnaire.vehicules.values():
            if vehicule.id not in self._vehicules_vus:
                self._vehicules_vus.add(vehicule.id)
                self._temps_entree[vehicule.id] = max(0.0, temps_courant - dt)
                self._temps_attente[vehicule.id] = 0.0

            etat_prec = self._etat_precedent.get(vehicule.id)

            if vehicule.etat == EtatVehicule.EN_ATTENTE:
                self._temps_attente[vehicule.id] += dt
                total_en_attente_pas += 1
                en_attente_par_route[vehicule.route_id] = (
                    en_attente_par_route.get(vehicule.route_id, 0) + 1
                )
                if etat_prec != EtatVehicule.EN_ATTENTE:
                    self._nombre_arrets += 1

            if vehicule.est_arrive() and vehicule.id not in self._temps_arrivee:
                self._temps_arrivee[vehicule.id] = temps_courant

            self._etat_precedent[vehicule.id] = vehicule.etat

        self._files_totales_par_pas.append(total_en_attente_pas)
        if en_attente_par_route:
            max_route_pas = max(en_attente_par_route.values())
            if max_route_pas > self._max_file_route:
                self._max_file_route = max_route_pas

    def calculer_resultats(self, gestionnaire: GestionnaireVehicules) -> ResultatMetriques:
        """Calcule les métriques finales à partir des données réellement observées."""
        tous_vehicules = gestionnaire.vehicules
        for vid in tous_vehicules:
            if vid not in self._vehicules_vus:
                self._vehicules_vus.add(vid)
                self._temps_attente[vid] = 0.0

        nb_generes = len(self._vehicules_vus)
        nb_arrives = sum(1 for v in tous_vehicules.values() if v.est_arrive())
        nb_restants = nb_generes - nb_arrives

        if nb_generes > 0:
            temps_attente_moyen = sum(self._temps_attente.values()) / nb_generes
        else:
            temps_attente_moyen = 0.0

        if nb_arrives > 0:
            durees_parcours = [
                self._temps_arrivee[vid] - self._temps_entree.get(vid, 0.0)
                for vid in self._temps_arrivee
            ]
            temps_parcours_moyen: Optional[float] = sum(durees_parcours) / len(durees_parcours)
        else:
            temps_parcours_moyen = None

        if self._files_totales_par_pas:
            longueur_moyenne_file = sum(self._files_totales_par_pas) / len(
                self._files_totales_par_pas
            )
        else:
            longueur_moyenne_file = 0.0

        debit = (nb_arrives / self._temps_simule) if self._temps_simule > 0 else 0.0

        return ResultatMetriques(
            vehicules_generes=nb_generes,
            vehicules_arrives=nb_arrives,
            vehicules_restants=nb_restants,
            temps_attente_moyen=temps_attente_moyen,
            temps_parcours_moyen=temps_parcours_moyen,
            longueur_moyenne_file=longueur_moyenne_file,
            longueur_maximale_file=self._max_file_route,
            debit_circulation=debit,
            nombre_arrets=self._nombre_arrets,
            duree_simulation=self._temps_simule,
        )
