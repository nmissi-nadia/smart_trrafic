# État d'avancement du projet (Étapes 0 à 6 — Sans Reinforcement Learning)

**Projet :** Gestion intelligente du trafic urbain — *Cooperative Multi-Agent System*  
**Niveau :** Master 2 Data Science & Analytics  
**État actuel :** Étapes 0 à 6 implémentées, documentées et validées par **50 tests automatisés (`pytest`)**.

---

## 1. Vue d'ensemble de l'architecture

Le projet repose sur une architecture **modulaire orientée objet** conçue pour éviter toute dépendance circulaire entre composants :

```mermaid
flowchart TD
    MAIN["main.py (Démonstration globale)"] --> ENV["src/environment (Réseau routier)"]
    MAIN --> AGT["src/agents (Véhicules & Agents d'intersection)"]
    MAIN --> COM["src/communication (Bus & Coordinateur)"]
    MAIN --> SIM["src/simulation (Baseline & Moteur temporel)"]
    MAIN --> UTL["src/utils (Métriques & Expérimentation)"]

    AGT --> ENV
    COM --> AGT
    COM --> ENV
    SIM --> AGT
    SIM --> ENV
    UTL --> SIM
    UTL --> AGT
    UTL --> ENV
```

---

## 2. Réalisations détaillées par étape

### Étape 0 — Initialisation du projet
- Mise en place de l'arborescence modulaire (`src/`, `tests/`, `main.py`, `README.md`, `.gitignore`, `requirements.txt`).
- Environnement validé sous **Python 3.10.8** et suivi de version **Git** sur la branche `main`.
- Dépendances minimales (`pytest>=7.0.0`, le cœur du système s'appuyant sur la bibliothèque standard Python).

### Étape 1 — Environnement urbain (`src/environment/`)
- **Représentation spatiale (`spatial.py`) :**
  - `Direction` (`NORD`, `SUD`, `EST`, `OUEST`) et méthode `opposee()`.
  - `Position(x, y)` immuable avec validation de finitude, calcul de distance euclidienne (`distance_vers`) et vérification de cohérence géométrique (`est_coherente_avec_direction`).
- **Éléments structurels (`elements.py`) :**
  - `Voie` : identifiant unique, index $\ge 0$, direction et directions autorisées.
  - `Route` : route orientée (`origine_id != destination_id`, `longueur > 0`, au moins 1 voie).
  - `Intersection` : nœud spatialisé avec `directions_autorisees`.
- **Graphe routier (`network.py`) :**
  - `ReseauRoutier` : ajout validé d'intersections et de routes, détection des doublons et éléments inexistants (`exceptions.py`), requêtes d'accessibilité (`obtenir_voisins`, `obtenir_routes_sortantes`, `obtenir_routes_entrantes`, `obtenir_routes_accessibles`).

### Étape 2 — Modélisation des véhicules (`src/agents/vehicle.py`, `vehicle_manager.py`)
- **`Vehicule` :** identifiant unique, position sur route/voie (`route_id`, `voie_index`, `progression`), `destination_id`, `direction` et état (`EtatVehicule` : `EN_ATTENTE`, `EN_CIRCULATION`, `ARRIVE`).
- **Déplacements :** progression sur la route, transition uniquement vers des routes accessibles et connectées, détection automatique de l'arrivée à destination, calcul de `position_spatiale()`.
- **`GestionnaireVehicules` :** gestion de plusieurs véhicules simultanément et prévention des superpositions sur une même voie (`distance_securite`, avec annulation du déplacement en cas de `CollisionVoieError`).

### Étape 3 — Agents d'intersection (`src/agents/intersection_agent.py`)
- Chaque carrefour est géré par un **`AgentIntersection`** autonome disposant de :
  - **Perception locale (`PerceptionLocale`) :** routes entrantes/sortantes et comptage des véhicules actifs en attente par direction.
  - **Durées configurables :** `duree_min_vert`, `duree_max_vert`, `duree_orange`.
  - **Automate d'états sûr :**

```mermaid
stateDiagram-v2
    [*] --> NORD_SUD_VERT
    NORD_SUD_VERT --> NORD_SUD_ORANGE : "t >= duree_min_vert (force a duree_max_vert)"
    NORD_SUD_ORANGE --> EST_OUEST_VERT : "t >= duree_orange"
    EST_OUEST_VERT --> EST_OUEST_ORANGE : "t >= duree_min_vert (force a duree_max_vert)"
    EST_OUEST_ORANGE --> NORD_SUD_VERT : "t >= duree_orange"
```

- **Sécurité :** `valider_absence_conflit` interdit toute combinaison activant simultanément les axes orthogonaux Nord-Sud et Est-Ouest (`ConflitFeuxError`).

### Étape 4 — Communication et coordination multi-agent (`src/communication/`)
- **Découplage complet :** les agents ne détiennent aucune référence directe entre eux ; tous les échanges passent par identifiants via **`BusMessages`** et des **`Message`** immuables (`ETAT_TRAFIC`, `DEMANDE_PRIORITE`, `ACCORD_COORDINATION`).
- **`CoordinateurTrafic` :**
  - Identifie les agents voisins amont et aval (`obtenir_agents_voisins`).
  - Diffuse la perception locale aux voisins (`diffuser_etat_trafic`).
  - Applique une règle coopérative simple de priorité/délestage sans jamais modifier directement l'état d'un autre agent.

```mermaid
sequenceDiagram
    participant AG2 as "AG_C2 (Intersection aval)"
    participant BUS as "BusMessages"
    participant AG1 as "AG_C1 (Intersection amont)"

    AG2->>BUS: "ETAT_TRAFIC (attente=2)"
    AG2->>BUS: "DEMANDE_PRIORITE (attente=2 >= seuil)"
    BUS-->>AG1: "recevoir('AG_C1')"
    Note over AG1: "Si axe vert vide et t >= duree_min_vert"
    AG1->>AG1: "transitionner_vers(NORD_SUD_ORANGE)"
```

### Étape 5 — Baseline classique et moteur de simulation (`src/simulation/`)
- **`StrategieCycleFixe` (`baseline.py`) :** contrôle déterministe à durées fixes (`duree_vert`, `duree_orange`), servant de référence sans apprentissage automatique.
- **`SimulateurTrafic` (`simulator.py`) :**
  - Fait évoluer les feux et valide l'absence de conflit à chaque pas.
  - Déplace les véhicules de l'avant vers l'arrière sur chaque voie en respectant la `distance_securite`.
  - Autorise la traversée au feu `VERT` et bloque les véhicules à la ligne d'arrêt au feu `ROUGE` ou `ORANGE`.
  - Calcule l'itinéraire déterministe par parcours en largeur (BFS).

### Étape 6 — Métriques et expérimentation (`src/utils/`)
- **`CollecteurMetriques` (`metrics.py`) :** observe chaque pas et calcule les métriques réelles (`ResultatMetriques`) avec leurs unités :
  - `vehicules_generes`, `vehicules_arrives`, `vehicules_restants` (`véhicules`)
  - `temps_attente_moyen` (`s`)
  - `temps_parcours_moyen` (`s`, ou `None` si 0 arrivée)
  - `longueur_moyenne_file`, `longueur_maximale_file` (`véhicules`)
  - `debit_circulation` (`veh/s`)
  - `nombre_arrets` (`événements`)
- **`experiments.py` :** `ScenarioTrafic`, génération reproductible par graine aléatoire (`random.Random(graine)`), `executer_experience`, `exporter_resultats_json` et `formater_resume`.

```mermaid
flowchart LR
    PAS["executer_pas(dt)"] --> FEUX["1. Mise a jour feux + verif conflits"]
    FEUX --> VEH["2. Deplacement vehicules (avant -> arriere)"]
    VEH --> OBS["3. CollecteurMetriques.enregistrer_pas()"]
    OBS --> RES["4. ResultatMetriques + Export JSON"]
```

---

## 3. État actuel de la réalisation et vérification

- **Démonstration globale :** `python main.py` exécute successivement l'initialisation du réseau, la coordination multi-agent et l'évaluation de deux scénarios baseline (trafic fluide vs dense).
- **Suite de tests (`python -m pytest -v`) :** **50/50 tests PASSED** répartis sur :
  - `tests/test_structure.py` (1 test)
  - `tests/test_environment.py` (7 tests)
  - `tests/test_vehicles.py` (8 tests)
  - `tests/test_intersection_agent.py` (8 tests)
  - `tests/test_coordination.py` (8 tests)
  - `tests/test_baseline.py` (9 tests)
  - `tests/test_metrics.py` (9 tests)
- **Prochaines étapes prévues :**
  - **Étape 7 :** Introduction du Reinforcement Learning.
  - **Étape 8 :** Comparaison expérimentale finale (Baseline classique vs Coordination heuristique vs RL).
