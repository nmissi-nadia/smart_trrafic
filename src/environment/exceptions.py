"""Exceptions spécifiques à la modélisation de l'environnement urbain."""


class ErreurReseau(Exception):
    """Exception de base pour toute erreur liée au réseau routier."""


class ElementInexistantError(ErreurReseau):
    """Levée lorsqu'une intersection ou une route référencée n'existe pas."""


class ElementDupliqueError(ErreurReseau):
    """Levée lorsqu'un identifiant ou une position unique est déjà utilisé."""


class ValidationReseauError(ErreurReseau):
    """Levée lorsqu'une règle de cohérence structurelle ou spatiale est violée."""
