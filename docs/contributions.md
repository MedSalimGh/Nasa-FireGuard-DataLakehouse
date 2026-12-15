# Matrice de contribution

> Rempli par l'équipe le 14/12/2026, revu le 15/12/2026. Ce tableau est repris sur la diapositive 20 (annexe B) de la présentation.

**Légende.** R = responsable : a dirigé et validé le travail fait avec l'IA. V = vérifie : relance, relit, teste. Nous vérifions tout à deux.

| Tâche | Où cela se voit dans le dépôt | Med Salim Gharsellaoui | Nour Abed |
|---|---|:---:|:---:|
| Cadrage : contexte métier, problématique, questions | `docs/context.md`, diapositive 2 | R V | R V |
| Choix et étude du jeu de données | `docs/data_source.md`, `docs/data_dictionary.md`, `outputs/profiling/` | R V | R V |
| Zone de dépôt et ingestion bronze | `scripts/01_download_data.py`, `src/lakehouse/bronze.py` | R V | V |
| Silver : clé technique, règles de qualité, quarantaine | `src/lakehouse/silver.py`, `src/lakehouse/rules.py` | R V | V |
| Pipeline en une commande | `scripts/run_pipeline.py`, `scripts/golden_run.py` | R V | V |
| Six démonstrations lakehouse | `scripts/06_demo_*.py`, `outputs/demos/`, diapositives 16 à 18 | R V | V |
| Tables gold | `sql/gold/`, `src/lakehouse/gold.py` | V | R V |
| Six scénarios : requêtes, graphiques, interprétations | `sql/scenarios/`, `docs/scenarios.md`, diapositives 10 à 15 | V | R V |
| Gouvernance : catalogue, qualité, lignage, registre | `scripts/07_…`, `08_…`, `09_…`, `outputs/governance/`, `outputs/catalog/` | V | R V |
| Guide d'installation, tests sous Linux et avec Docker | `livrables/Installation Guide By Med Salim & Nour Abed.pdf`, `docker-compose.yml` | V | R V |
| Présentation | `livrables/Presentation by Nour Abed & Med Salim.pdf` | R V | R V |
| Vidéo de démonstration | `docs/video_script.md`, `livrables/Demo.mp4` | R V | R V |

## Part de l'IA

Le code, les exécutions et le premier jet des documents ont été produits avec un assistant d'IA.
Le détail est dans [`ai_usage.md`](ai_usage.md) et sur la diapositive 20.
Dans le tableau ci-dessus, n'écrire R ou V que pour un travail réellement fait par la personne : une décision prise, un texte relu ou réécrit, une commande relancée et vérifiée.
