"""Tests unitaires et d'intégration de la coordination multi-agent (Étape 4)."""

import math
import pytest

from src.agents import (
    AgentIntersection,
    GestionnaireVehicules,
    PhaseCirculation,
    Vehicule,
)
from src.communication import (
    AgentNonEnregistreError,
    BusMessages,
    CoordinateurTrafic,
    DestinataireInvalideError,
    Message,
    MessageInvalideError,
    TypeMessage,
)
from src.environment import Direction, Intersection, Position, ReseauRoutier, Route, Voie


def _creer_reseau_trois_intersections() -> ReseauRoutier:
    """Crée un corridor urbain à 3 intersections : I1 -> I2 -> I3."""
    reseau = ReseauRoutier()
    reseau.ajouter_intersection(Intersection("I1", Position(0.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I2", Position(100.0, 0.0)))
    reseau.ajouter_intersection(Intersection("I3", Position(200.0, 0.0)))

    reseau.ajouter_route(
        Route(
            id="R12",
            origine_id="I1",
            destination_id="I2",
            longueur=100.0,
            direction=Direction.EST,
            voies=(Voie("V0", 0, Direction.EST),),
        )
    )
    reseau.ajouter_route(
        Route(
            id="R23",
            origine_id="I2",
            destination_id="I3",
            longueur=100.0,
            direction=Direction.EST,
            voies=(Voie("V0", 0, Direction.EST),),
        )
    )
    return reseau


def test_envoi_message() -> None:
    """Vérifie l'envoi d'un message valide sur le bus et son archivage dans l'historique."""
    bus = BusMessages()
    bus.enregistrer_agent("AG_1")
    bus.enregistrer_agent("AG_2")

    msg = Message(
        expediteur_id="AG_1",
        destinataire_id="AG_2",
        type_message=TypeMessage.ETAT_TRAFIC,
        contenu={"vehicules_en_attente": 3},
        horodatage=1.0,
    )
    bus.envoyer(msg)

    assert len(bus.historique) == 1
    assert bus.historique[0] == msg
    assert len(bus.consulter_boite("AG_2")) == 1


def test_reception_message() -> None:
    """Vérifie que le destinataire reçoit ses messages dans l'ordre et que la boîte se vide."""
    bus = BusMessages()
    bus.enregistrer_agent("AG_1")
    bus.enregistrer_agent("AG_2")

    m1 = Message("AG_1", "AG_2", TypeMessage.ETAT_TRAFIC, {"step": 1}, horodatage=1.0)
    m2 = Message("AG_1", "AG_2", TypeMessage.DEMANDE_PRIORITE, {"step": 2}, horodatage=2.0)
    bus.envoyer(m1)
    bus.envoyer(m2)

    recus = bus.recevoir("AG_2")
    assert recus == [m1, m2]
    assert bus.recevoir("AG_2") == []


def test_validation_destinataire() -> None:
    """Vérifie le rejet d'un message vers un destinataire inconnu ou expéditeur non enregistré."""
    bus = BusMessages()
    bus.enregistrer_agent("AG_1")

    msg_dest_inconnu = Message(
        expediteur_id="AG_1",
        destinataire_id="AG_INCONNU",
        type_message=TypeMessage.ETAT_TRAFIC,
        contenu={},
    )
    with pytest.raises(DestinataireInvalideError):
        bus.envoyer(msg_dest_inconnu)

    msg_exp_inconnu = Message(
        expediteur_id="AG_FANTOME",
        destinataire_id="AG_1",
        type_message=TypeMessage.ETAT_TRAFIC,
        contenu={},
    )
    with pytest.raises(AgentNonEnregistreError):
        bus.envoyer(msg_exp_inconnu)


def test_gestion_messages_invalides() -> None:
    """Vérifie le rejet des messages mal formés (auto-envoi, champs vides, horodatage invalide)."""
    with pytest.raises(MessageInvalideError):
        Message("AG_1", "AG_1", TypeMessage.ETAT_TRAFIC, {})

    with pytest.raises(MessageInvalideError):
        Message("  ", "AG_2", TypeMessage.ETAT_TRAFIC, {})

    with pytest.raises(MessageInvalideError):
        Message("AG_1", "", TypeMessage.ETAT_TRAFIC, {})

    with pytest.raises(MessageInvalideError):
        Message("AG_1", "AG_2", "INVALIDE", {})  # type: ignore[arg-type]

    with pytest.raises(MessageInvalideError):
        Message("AG_1", "AG_2", TypeMessage.ETAT_TRAFIC, None)  # type: ignore[arg-type]

    with pytest.raises(MessageInvalideError):
        Message("AG_1", "AG_2", TypeMessage.ETAT_TRAFIC, {}, horodatage=-1.0)

    with pytest.raises(MessageInvalideError):
        Message("AG_1", "AG_2", TypeMessage.ETAT_TRAFIC, {}, horodatage=math.nan)


def test_echange_entre_agents_voisins() -> None:
    """Vérifie l'identification des voisins et l'échange concret d'état entre AG_1 et AG_2."""
    reseau = _creer_reseau_trois_intersections()
    coordinateur = CoordinateurTrafic(reseau, seuil_congestion=2)

    ag1 = AgentIntersection("AG_1", "I1", reseau)
    ag2 = AgentIntersection("AG_2", "I2", reseau)
    ag3 = AgentIntersection("AG_3", "I3", reseau)

    coordinateur.enregistrer_agent(ag1)
    coordinateur.enregistrer_agent(ag2)
    coordinateur.enregistrer_agent(ag3)

    # AG_1 n'est voisin que de AG_2 ; AG_2 est voisin de AG_1 (amont) et AG_3 (aval)
    assert coordinateur.obtenir_agents_voisins("AG_1") == ["AG_2"]
    assert coordinateur.obtenir_agents_voisins("AG_2") == ["AG_1", "AG_3"]

    gestionnaire = GestionnaireVehicules(reseau)
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R12", 0, 50.0, "I3", Direction.EST))
    gestionnaire.ajouter_vehicule(Vehicule("V2", "R12", 0, 80.0, "I3", Direction.EST))

    envoyes = coordinateur.diffuser_etat_trafic("AG_2", gestionnaire_vehicules=gestionnaire, horodatage=1.0)
    # AG_2 a 2 véhicules en attente (>= seuil 2), donc envoie ETAT_TRAFIC + DEMANDE_PRIORITE à AG_1 et AG_3
    assert len(envoyes) == 4
    recus_ag1 = coordinateur.bus.recevoir("AG_1")
    assert [m.type_message for m in recus_ag1] == [
        TypeMessage.ETAT_TRAFIC,
        TypeMessage.DEMANDE_PRIORITE,
    ]
    assert recus_ag1[0].contenu["vehicules_en_attente"] == 2


def test_absence_modification_non_autorisee_autre_agent() -> None:
    """Vérifie que l'envoi/réception de messages ne modifie jamais l'état interne d'un autre agent."""
    reseau = _creer_reseau_trois_intersections()
    coordinateur = CoordinateurTrafic(reseau, seuil_congestion=1)

    ag1 = AgentIntersection("AG_1", "I1", reseau, duree_min_vert=5.0)
    ag2 = AgentIntersection("AG_2", "I2", reseau, duree_min_vert=5.0)
    coordinateur.enregistrer_agent(ag1)
    coordinateur.enregistrer_agent(ag2)

    # La diffusion par AG_2 ne doit pas modifier phase/feux/temps de AG_1
    phase_initiale_ag1 = ag1.phase_actuelle
    feux_initiaux_ag1 = dict(ag1.feux)
    coordinateur.diffuser_etat_trafic("AG_2")

    assert ag1.phase_actuelle == phase_initiale_ag1
    assert ag1.feux == feux_initiaux_ag1

    # Même lors d'une coordination complète, si AG_1 n'a pas atteint duree_min_vert (0 < 5), il ne change pas
    coordinateur.coordonner_etape()
    assert ag1.phase_actuelle == PhaseCirculation.NORD_SUD_VERT


def test_fonctionnement_simultane_plusieurs_agents() -> None:
    """Vérifie la coordination simultanée de 3 agents sans dépendance circulaire."""
    reseau = _creer_reseau_trois_intersections()
    coordinateur = CoordinateurTrafic(reseau, seuil_congestion=2)

    ag1 = AgentIntersection("AG_1", "I1", reseau, duree_min_vert=5.0)
    ag2 = AgentIntersection("AG_2", "I2", reseau, duree_min_vert=5.0)
    ag3 = AgentIntersection("AG_3", "I3", reseau, duree_min_vert=5.0)

    for ag in (ag1, ag2, ag3):
        coordinateur.enregistrer_agent(ag)
        ag.mettre_a_jour(6.0)

    gestionnaire = GestionnaireVehicules(reseau)
    gestionnaire.ajouter_vehicule(Vehicule("V1", "R12", 0, 70.0, "I3", Direction.EST))
    gestionnaire.ajouter_vehicule(Vehicule("V2", "R12", 0, 90.0, "I3", Direction.EST))

    transitions = coordinateur.coordonner_etape(gestionnaire_vehicules=gestionnaire, horodatage=6.0)
    # AG_2 a 2 véhicules sur R12 (EST) et 0 sur NS -> passe à NORD_SUD_ORANGE
    # AG_1 et AG_3 reçoivent la priorité de AG_2 et n'ont aucune charge -> passent aussi à NORD_SUD_ORANGE
    assert transitions["AG_2"] == PhaseCirculation.NORD_SUD_ORANGE
    assert transitions["AG_1"] == PhaseCirculation.NORD_SUD_ORANGE
    assert transitions["AG_3"] == PhaseCirculation.NORD_SUD_ORANGE


def test_coherence_apres_coordination() -> None:
    """Vérifie la cohérence globale des feux et des boîtes de réception après coordination."""
    reseau = _creer_reseau_trois_intersections()
    coordinateur = CoordinateurTrafic(reseau)
    ag1 = AgentIntersection("AG_1", "I1", reseau, duree_min_vert=5.0)
    ag2 = AgentIntersection("AG_2", "I2", reseau, duree_min_vert=5.0)
    coordinateur.enregistrer_agent(ag1)
    coordinateur.enregistrer_agent(ag2)

    ag1.mettre_a_jour(5.0)
    ag2.mettre_a_jour(5.0)
    coordinateur.coordonner_etape(horodatage=5.0)

    coordinateur.valider_coherence_globale()
    # Toutes les boîtes ont été consommées lors du cycle de coordination
    assert coordinateur.bus.consulter_boite("AG_1") == []
    assert coordinateur.bus.consulter_boite("AG_2") == []
