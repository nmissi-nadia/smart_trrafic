# Gestion intelligente du trafic urbain — Cooperative Multi-Agent System

Projet académique (Master 2 IAD) visant à concevoir et simuler un système multi-agents coopératif pour la régulation intelligente du trafic urbain.

## Objectifs du projet

- Modéliser un réseau routier urbain composé d'intersections, de voies et de flux de véhicules.
- Concevoir des agents autonomes et coopératifs capables d'échanger des informations et de coordonner leurs décisions pour réduire la congestion.
- Évaluer les performances du système à l'aide de métriques de trafic (temps d'attente, débit, longueur des files).

> **Note :** Ce dépôt est actuellement à l'**Étape 0 (Initialisation du projet)**. Aucune logique de simulation, d'apprentissage par renforcement ou d'interface graphique n'est implémentée à ce stade.

## Prérequis

- **Python** : version `3.10` ou supérieure.
- **Git** : pour le suivi de version.

## Installation

```bash
# Cloner le dépôt (si applicable)
git clone <url-du-depot>
cd smart_trrafic

# (Optionnel) Créer et activer un environnement virtuel
python -m venv .venv
# Sous Windows (PowerShell) :
.venv\Scripts\Activate.ps1
# Sous Linux / macOS :
source .venv/bin/activate

# Installer les dépendances minimales
pip install -r requirements.txt
```

## Architecture du projet

```text
smart_trrafic/
├── .gitignore              # Règles d'exclusion Git
├── main.py                 # Point d'entrée principal de l'application
├── README.md               # Documentation générale du projet
├── requirements.txt        # Dépendances Python minimales
├── src/                    # Code source principal
│   ├── __init__.py
│   ├── agents/             # Définition des agents coopératifs
│   │   └── __init__.py
│   ├── communication/      # Protocoles et messages inter-agents
│   │   └── __init__.py
│   ├── environment/        # Modélisation du réseau routier et du trafic
│   │   └── __init__.py
│   ├── simulation/         # Moteur d'exécution et boucle temporelle
│   │   └── __init__.py
│   └── utils/              # Outils transverses (configuration, logs, métriques)
│       └── __init__.py
└── tests/                  # Suite de tests unitaires et d'intégration
    ├── __init__.py
    └── test_structure.py   # Vérification de l'importabilité des packages
```

## Responsabilités des modules

- **`src/agents/`** : Regroupe les modèles d'agents du système (par exemple : agents feux de circulation, agents véhicules, agents coordinateurs), leurs états internes, leurs perceptions et leurs règles de décision coopérative.
- **`src/environment/`** : Représente l'environnement urbain (graphe routier, intersections, voies, feux, génération et déplacement des véhicules) et fournit les primitives d'observation et d'action.
- **`src/communication/`** : Gère les mécanismes d'échange d'informations entre agents (format des messages, canaux/bus de communication, protocoles de négociation et de coordination).
- **`src/simulation/`** : Orchestre le cycle de vie de la simulation (initialisation, pas de temps discrets, ordonnancement des agents et collecte des états).
- **`src/utils/`** : Fournit les utilitaires transverses tels que le chargement de configuration, la journalisation et le calcul des indicateurs de performance.
- **`tests/`** : Contient les tests automatisés garantissant la fiabilité et la non-régression de chaque module.
- **`main.py`** : Point d'entrée unique destiné à lancer une exécution configurée du système lors des prochaines étapes.

## Vérification rapide

```bash
# Vérifier les imports des packages
python -c "import src, src.agents, src.environment, src.communication, src.simulation, src.utils"

# Exécuter les tests
pytest
```
