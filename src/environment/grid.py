"""Générateur de réseau routier urbain en grille à double sens."""

from __future__ import annotations

from src.environment.elements import Intersection, Route, Voie
from src.environment.exceptions import ValidationReseauError
from src.environment.network import ReseauRoutier
from src.environment.spatial import Direction, Position


def _ajouter_route_double_sens(
    reseau: ReseauRoutier,
    id_a: str,
    id_b: str,
    longueur: float,
    direction_ab: Direction,
) -> None:
    """Ajoute deux routes orientées opposées entre `id_a` et `id_b`."""
    direction_ba = direction_ab.opposee()
    reseau.ajouter_route(
        Route(
            id=f"R_{id_a}_{id_b}",
            origine_id=id_a,
            destination_id=id_b,
            longueur=longueur,
            direction=direction_ab,
            voies=(Voie(id=f"R_{id_a}_{id_b}_V0", index=0, direction=direction_ab),),
        )
    )
    reseau.ajouter_route(
        Route(
            id=f"R_{id_b}_{id_a}",
            origine_id=id_b,
            destination_id=id_a,
            longueur=longueur,
            direction=direction_ba,
            voies=(Voie(id=f"R_{id_b}_{id_a}_V0", index=0, direction=direction_ba),),
        )
    )


def construire_grille(
    lignes: int = 3,
    colonnes: int = 4,
    longueur: float = 100.0,
) -> ReseauRoutier:
    """Construit une grille urbaine à `lignes * colonnes` carrefours à 4 branches.

    Par défaut (`lignes=3`, `colonnes=4`, `longueur=100.0`) :
        - 12 carrefours (`C1` à `C12`), chacun relié à 4 branches (N, S, E, O).
        - 14 points d'entrée/sortie au bord (`B_N_*`, `B_S_*`, `B_O_*`, `B_E_*`).
        - 62 routes orientées (31 segments à double sens).
    """
    if lignes < 1 or colonnes < 1:
        raise ValidationReseauError(
            f"La grille doit avoir au moins 1 ligne et 1 colonne (reçu {lignes}x{colonnes})."
        )

    reseau = ReseauRoutier()
    carrefours: dict[tuple[int, int], str] = {}

    # 1. Création des carrefours internes C1..C(lignes*colonnes)
    for r in range(lignes):
        for c in range(colonnes):
            cid = f"C{r * colonnes + c + 1}"
            carrefours[(r, c)] = cid
            pos = Position(x=(c + 1) * longueur, y=(lignes - r) * longueur)
            reseau.ajouter_intersection(Intersection(id=cid, position=pos))

    # 2. Création des points d'entrée/sortie au bord
    bords_nord = [f"B_N_{c + 1}" for c in range(colonnes)]
    bords_sud = [f"B_S_{c + 1}" for c in range(colonnes)]
    bords_ouest = [f"B_O_{r + 1}" for r in range(lignes)]
    bords_est = [f"B_E_{r + 1}" for r in range(lignes)]

    for c, bid in enumerate(bords_nord):
        reseau.ajouter_intersection(
            Intersection(id=bid, position=Position(x=(c + 1) * longueur, y=(lignes + 1) * longueur))
        )
    for c, bid in enumerate(bords_sud):
        reseau.ajouter_intersection(
            Intersection(id=bid, position=Position(x=(c + 1) * longueur, y=0.0))
        )
    for r, bid in enumerate(bords_ouest):
        reseau.ajouter_intersection(
            Intersection(id=bid, position=Position(x=0.0, y=(lignes - r) * longueur))
        )
    for r, bid in enumerate(bords_est):
        reseau.ajouter_intersection(
            Intersection(id=bid, position=Position(x=(colonnes + 1) * longueur, y=(lignes - r) * longueur))
        )

    # 3. Connexions horizontales à double sens (bords Ouest/Est et entre carrefours)
    for r in range(lignes):
        _ajouter_route_double_sens(reseau, bords_ouest[r], carrefours[(r, 0)], longueur, Direction.EST)
        for c in range(colonnes - 1):
            _ajouter_route_double_sens(
                reseau, carrefours[(r, c)], carrefours[(r, c + 1)], longueur, Direction.EST
            )
        _ajouter_route_double_sens(
            reseau, carrefours[(r, colonnes - 1)], bords_est[r], longueur, Direction.EST
        )

    # 4. Connexions verticales à double sens (bords Nord/Sud et entre carrefours)
    for c in range(colonnes):
        _ajouter_route_double_sens(reseau, bords_nord[c], carrefours[(0, c)], longueur, Direction.SUD)
        for r in range(lignes - 1):
            _ajouter_route_double_sens(
                reseau, carrefours[(r, c)], carrefours[(r + 1, c)], longueur, Direction.SUD
            )
        _ajouter_route_double_sens(
            reseau, carrefours[(lignes - 1, c)], bords_sud[c], longueur, Direction.SUD
        )

    reseau.valider_coherence()
    return reseau
