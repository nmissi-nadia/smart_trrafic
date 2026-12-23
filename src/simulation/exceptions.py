"""Exceptions spécifiques au moteur de simulation et à la stratégie baseline."""


class ErreurSimulation(Exception):
    """Exception de base pour toute erreur liée à la simulation du trafic."""


class ConfigurationSimulationInvalideError(ErreurSimulation):
    """Levée lorsque les paramètres de simulation ou de stratégie sont invalides."""
