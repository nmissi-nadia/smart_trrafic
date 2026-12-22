"""Tests de vérification de la structure initiale et des imports du projet."""

import importlib


def test_packages_importables() -> None:
    """Vérifie que tous les packages principaux peuvent être importés sans erreur."""
    packages = [
        "src",
        "src.agents",
        "src.environment",
        "src.communication",
        "src.simulation",
        "src.utils",
    ]
    for package in packages:
        module = importlib.import_module(package)
        assert module is not None
