"""Exceptions spécifiques à la modélisation et au déplacement des véhicules."""


class ErreurVehicule(Exception):
    """Exception de base pour toute erreur liée aux véhicules."""


class VehiculeDupliqueError(ErreurVehicule):
    """Levée lorsqu'un identifiant de véhicule est déjà enregistré."""


class PositionVehiculeInvalideError(ErreurVehicule):
    """Levée lorsque la position initiale ou la configuration d'un véhicule est invalide."""


class DeplacementInvalideError(ErreurVehicule):
    """Levée lorsqu'un véhicule tente un déplacement illégal ou hors réseau."""


class CollisionVoieError(ErreurVehicule):
    """Levée lorsqu'un véhicule tente d'occuper une position déjà prise sur la même voie."""
