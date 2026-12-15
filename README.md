<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner_dark.png">
  <img src="docs/images/banner_light.png" width="100%" alt="Suivre les feux en Australie depuis l'espace, par Med Salim Gharsellaoui et Nour Abed. À droite, une carte de l'Australie faite de carrés : la couleur suit le nombre de détections de 2023 à 2025, et le nord est le plus marqué.">
</picture></p>

Un lakehouse local, construit sur les détections de feux que publie la NASA. Il range **4 136 747 lignes réelles** dans 14 tables Delta Lake, répond à cinq questions sur les feux de végétation en Australie, et garde l'ancien chiffre lisible quand une correction arrive.

Tout tourne sur un ordinateur portable, sans cloud, sans Java et sans Spark. **Une seule commande reconstruit tout en 5 minutes.**

<a href="https://www.python.org"><img src="docs/images/badge_python.svg" alt="Python 3.12"></a>
<a href="https://delta.io"><img src="docs/images/badge_delta.svg" alt="Delta Lake, paquet deltalake 1.6.6"></a>
<a href="https://duckdb.org"><img src="docs/images/badge_duckdb.svg" alt="DuckDB 2.0.0"></a>
<a href="https://github.com/seaweedfs/seaweedfs"><img src="docs/images/badge_seaweedfs.svg" alt="SeaweedFS 4.48"></a>
<a href="https://arrow.apache.org"><img src="docs/images/badge_pyarrow.svg" alt="PyArrow 26.0.1"></a>

**[La vidéo](#la-vidéo)** · [Les livrables](#les-livrables) · [Ce que disent les données](#ce-que-disent-les-données) · [Architecture](#architecture) · [Six démonstrations](#six-démonstrations) · [Installation](#installation) · [Limites](#limites)

## La vidéo

<a href="livrables/Demo.mp4"><img src="docs/images/video.gif" width="100%" alt="Extraits accélérés de la vidéo : le pipeline de bronze à gold, la saison des feux, une correction simulée avec la comparaison avant et après, puis la carte des détections."></a>

**[Ouvrir la vidéo](livrables/Demo.mp4)** : 4 min 58 s, avec voix et sous-titres. GitHub affiche la page du fichier : cliquez sur « View raw » pour le télécharger.

<details>
<summary>Le sommaire de la vidéo</summary>

| Moment | Ce que l'on voit |
|---|---|
| 0:00 | L'équipe et le sujet |
| 0:20 | Pourquoi un chiffre publié aujourd'hui peut changer dans trois mois |
| 0:50 | Un nouveau lot traverse bronze, silver et gold, avec deux colonnes de plus |
| 2:10 | Une requête SQL, puis son graphique : quand a lieu la saison des feux ? |
| 3:10 | Une correction arrive : MERGE, puis comparaison avant et après |
| 4:10 | Le taux de rejet, le catalogue et le lignage |
| 4:45 | Les sources des données |

Les lignes des terminaux viennent de commandes exécutées le 15 décembre 2026, puis redessinées. La voix est une voix de synthèse. Son texte complet est dans [`docs/video_script.md`](docs/video_script.md).

</details>

## Les livrables

| Livrable | Contenu |
|---|---|
| **1. [Le guide d'installation](livrables/Installation%20Guide%20By%20Med%20Salim%20%26%20Nour%20Abed.pdf)** | PDF, 8 pages. D'un dossier vide à un lakehouse qui répond |
| **2. [La présentation](livrables/Presentation%20by%20Nour%20Abed%20%26%20Med%20Salim.pdf)** et le code | PDF, 20 diapositives : les choix, les données, les résultats, les risques. Le code est ce dépôt |
| **3. [La vidéo](livrables/Demo.mp4)** | 4 min 58 s : un lot, une requête, une correction et son audit |

## Ce que disent les données

Six requêtes SQL, une par question. Elles lisent seulement la couche gold. Cliquez sur une question pour voir son graphique.

> [!IMPORTANT]
> **Une détection n'est pas un feu.** Une ligne est un pixel chaud, vu pendant un passage du satellite. Un même feu donne plusieurs lignes.

<details open>
<summary><b>Quand a lieu la saison des feux ?</b> Le pic tombe en octobre, les trois années.</summary>
<br>
<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/s1-season_dark.png">
  <img src="docs/images/s1-season_light.png" width="700" alt="Détections par mois. En octobre : 552 492 en 2023, 199 546 en 2024 et 312 788 en 2025.">
</picture></p>

C'est la fin de la saison sèche dans le nord tropical. Les années ne se ressemblent pas pour autant : 2023 compte 68 % de détections de plus que 2024.

[Requête](sql/scenarios/S1_fire_season.sql) · [Résultat](outputs/scenarios/S1_fire_season.csv)

</details>

<details open>
<summary><b>Où sont les zones les plus actives ?</b> La moitié des détections tient dans 12 % de la carte.</summary>
<br>
<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/s2-map_dark.png">
  <img src="docs/images/s2-map_light.png" width="700" alt="Carte de l'Australie en carrés de 1 degré. Les cinq carrés les plus actifs sont tous dans le nord tropical.">
</picture></p>

90 carrés sur 770 portent la moitié des détections. Les cinq premiers, numérotés sur la carte, sont entre 12° S et 17° S. Un carré mesure environ 100 km : un chiffre publié ne désigne jamais un terrain précis.

[Requête](sql/scenarios/S2_active_places.sql) · [Résultat](outputs/scenarios/S2_active_places.csv)

</details>

<details>
<summary><b>Quelle est la puissance des feux, de jour et de nuit ?</b> Le jour, une détection est environ quatre fois plus puissante.</summary>
<br>
<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/s3-power_dark.png">
  <img src="docs/images/s3-power_light.png" width="700" alt="Puissance moyenne par détection, mois par mois, de jour et de nuit. Le maximum est de 30,4 MW en février 2024, de jour.">
</picture></p>

En moyenne par année : 14,60 à 17,05 MW le jour, 3,71 à 4,48 MW la nuit.

[Requête](sql/scenarios/S3_day_night_power.sql) · [Résultat](outputs/scenarios/S3_day_night_power.csv)

</details>

<details>
<summary><b>Feux de végétation, ou autres sources de chaleur ?</b> 99 % des détections vérifiées sont des feux de végétation présumés.</summary>
<br>
<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/s4-types_dark.png">
  <img src="docs/images/s4-types_light.png" width="700" alt="Pour 2023, 2024 et 2025, 99 carrés sur 100 sont des feux de végétation. La semaine de 2026 n'est pas encore classée.">
</picture></p>

Les 46 759 détections de la semaine en temps réel n'ont pas encore de type. Nous gardons ce vide : un zéro voudrait dire « feu de végétation », sans preuve.

[Requête](sql/scenarios/S4_detection_types.sql) · [Résultat](outputs/scenarios/S4_detection_types.csv)

</details>

<details>
<summary><b>Cette semaine, plus ou moins que les années passées ?</b> Plus qu'en 2024 et 2025, loin derrière 2023.</summary>
<br>
<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/s5-week_dark.png">
  <img src="docs/images/s5-week_light.png" width="700" alt="Détections du 6 au 12 décembre : 68 472 en 2023, 42 670 en 2026, 25 269 en 2025 et 19 761 en 2024.">
</picture></p>

Du 6 au 12 décembre 2026, nous comptons 42 670 détections : 69 % de plus que les mêmes jours de 2025, et 38 % de moins qu'en 2023.

[Requête](sql/scenarios/S5_week_vs_past_years.sql) · [Résultat](outputs/scenarios/S5_week_vs_past_years.csv)

</details>

<details>
<summary><b>Quel chiffre avions-nous publié avant la correction ?</b> L'ancien chiffre reste lisible.</summary>
<br>
<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/s6-audit_dark.png">
  <img src="docs/images/s6-audit_light.png" width="700" alt="Autres sources fixes, mois par mois en 2025, avant et après la correction. Chaque mois augmente.">
</picture></p>

Autres sources fixes en 2025 : 10 691 avant, 11 275 après. L'écart est de 584, le nombre exact de lignes corrigées. Le lot de correction est simulé.

[Requête](sql/scenarios/S6_audit_time_travel.sql) · [Résultat](outputs/scenarios/S6_audit_time_travel.csv)

</details>

## Architecture

<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture_dark.png">
  <img src="docs/images/architecture_light.png" width="100%" alt="De gauche à droite : les fichiers de la NASA, la zone de dépôt, puis le stockage SeaweedFS avec les couches bronze, silver et gold et cinq tables de gouvernance, et enfin les six analyses. Cinq étapes numérotées : télécharge, ajoute, nettoie, agrège, interroge.">
</picture></p>

Chaque barre est une partition, et sa hauteur est le vrai nombre de lignes. Bronze garde les fichiers tels quels. Silver donne une clé à chaque détection, applique sept règles et met les lignes refusées en quarantaine. Gold prépare les chiffres à publier.

## Six démonstrations

| Démonstration | Ce que nous avons mesuré | Preuve |
|---|---|---|
| **1. Le schéma change** | Bronze passe de 16 à 18 colonnes. Les anciennes lignes lisent `NULL`, jamais 0 | [sortie](outputs/demos/demo_1_schema_evolution.txt) |
| **2. Une correction arrive** | MERGE : 584 lignes modifiées, 0 ajoutée. Le chiffre est comparé entre deux versions de gold | [sortie](outputs/demos/demo_2_merge_audit.txt) |
| **3. Une demande d'effacement** | 59 lignes supprimées par clé dans bronze et silver, puis détruites par VACUUM, et inscrites dans un registre | [sortie](outputs/demos/demo_3_gdpr_erasure.txt) |
| **4. Une ligne invalide** | Une écriture de 2 lignes, dont 1 invalide, est refusée en entier | [sortie](outputs/demos/demo_4_check_constraint.txt) |
| **5. L'historique d'une table** | Chaque version, son opération et ses nombres, avec notre commentaire | [sortie](outputs/demos/demo_5_history_silver_detections.txt) |
| **6. L'optimisation** | 16 petits fichiers deviennent 1. Avec Z-order, une requête sur une zone lit 164,4 Mo au lieu de 389,9 Mo | [sortie](outputs/demos/demo_6_optimize.txt) |

### Ce qui est réel, ce qui est simulé

| Élément | Statut |
|---|---|
| Les 4 fichiers de la NASA, et leur différence de schéma | Réel |
| Le lot de correction, 584 lignes | **Simulé**, avec `SIMULATED` dans son nom |
| La demande d'effacement, 59 lignes | **Simulée**, avec `SIMULATED` dans son nom |
| L'ordre d'arrivée des fichiers, temps réel d'abord | Notre choix |

## Chaque chiffre a sa preuve

| Mesure | Valeur | Preuve |
|---|---|---|
| Données chargées | 4 136 747 lignes réelles, 340 Mo de CSV, 4 fichiers de la NASA | [manifeste](data/landing/_manifest.json) |
| Qualité | 7 règles, 472 lignes rejetées sur 4 137 331 lues (0,0114 %), toutes gardées en quarantaine | [rapport](outputs/governance/quality_report.txt) |
| Reconstruction complète, depuis un lakehouse vide | 21 étapes sur 21 en 309 secondes | [résumé](outputs/golden_run/summary.txt) |
| Même reconstruction, dans une copie neuve du dépôt | 21 étapes sur 21 en 312 secondes, 13 tables sur 13 identiques aux nôtres | [comparaison](outputs/fresh_clone/fresh_clone_test.txt) |
| Second fichier temps réel, chargé par MERGE dans une autre copie | 6 239 détections ajoutées, 0 modifiée, 33 047 inchangées, 412 rejetées : les nombres prévus | [essai](outputs/live_check/live_merge_test.txt) |
| Mémoire | 3 037 Mo au maximum, pour une limite de 8 000 Mo | [mesure](outputs/run/memory.txt) |
| Écritures simultanées, sur des tables d'essai | 40 ajouts gardés sur 40. Sur une même ligne, le second programme reçoit une erreur : aucune mise à jour n'est perdue | [essai](outputs/lab/concurrent_writes.txt) |

## Installation

Il faut Python 3.12, Git et 4 Go libres. Le [guide d'installation](livrables/Installation%20Guide%20By%20Med%20Salim%20%26%20Nour%20Abed.pdf) explique chaque étape, avec les erreurs possibles.

**Windows, terminal 1.** Le stockage : ce terminal reste ouvert.

```powershell
git clone https://github.com/MedSalimGh/Nasa-FireGuard-DataLakehouse.git
cd Nasa-FireGuard-DataLakehouse
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/make_env.py
python scripts/start_storage.py
```

**Windows, terminal 2.** Dans le même dossier : les données, puis toute la reconstruction.

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/00_check_env.py                 # doit finir par ENV OK
python scripts/01_download_data.py --yearly
python scripts/golden_run.py --yes             # doit finir par GOLDEN RUN OK
```

<details>
<summary><b>Sous Linux ou macOS</b></summary>

Terminal 1 :

```bash
git clone https://github.com/MedSalimGh/Nasa-FireGuard-DataLakehouse.git
cd Nasa-FireGuard-DataLakehouse
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/make_env.py
python scripts/start_storage.py
```

Terminal 2, dans le même dossier :

```bash
source .venv/bin/activate
python scripts/00_check_env.py                 # doit finir par ENV OK
python scripts/01_download_data.py --yearly
python scripts/golden_run.py --yes             # doit finir par GOLDEN RUN OK
```

</details>

<details>
<summary><b>Toutes les commandes, une par une</b></summary>

| Commande | Rôle | Dernière ligne attendue |
|---|---|---|
| `python scripts/00_check_env.py` | Vérifie les versions, le fichier `.env` et le stockage | `ENV OK` |
| `python scripts/01_download_data.py --live` | Garde une copie du fichier temps réel de la NASA | |
| `python scripts/01_download_data.py --yearly` | Télécharge les années vérifiées 2025, 2024 et 2023 | |
| `python scripts/01_download_data.py --verify` | Compare les fichiers au manifeste (empreintes SHA-256) | `All files match the manifest.` |
| `python scripts/run_pipeline.py` | Bronze, silver puis gold, pour chaque nouveau lot | `PIPELINE OK` |
| `python scripts/06_demo_1_schema_evolution.py` | Démonstration 1 : le schéma change | `DEMO 1 OK` |
| `python scripts/make_correction_batch.py` | Construit le lot de correction **simulé** | |
| `python scripts/06_demo_2_merge_audit.py` | Démonstration 2 : MERGE, puis audit | `DEMO 2 OK` |
| `python scripts/06_demo_4_check_constraint.py` | Démonstration 4 : une ligne invalide | `DEMO 4 OK` |
| `python scripts/06_demo_6_optimize.py` | Démonstration 6 : compaction et Z-order | `DEMO 6 OK` |
| `python scripts/06_demo_3_gdpr_erasure.py` | Démonstration 3 : effacement (RGPD, article 17) et VACUUM | `DEMO 3 OK` |
| `python scripts/06_demo_5_history.py` | Démonstration 5 : l'historique commenté | `DEMO 5 OK` |
| `python scripts/05_run_scenarios.py` | Les six requêtes : CSV et graphiques | `SCENARIOS OK` |
| `python scripts/07_build_catalog.py` | Génère le catalogue des tables | `CATALOG OK` |
| `python scripts/08_quality_report.py` | Compare le journal de qualité et la quarantaine | `QUALITY REPORT OK` |
| `python scripts/09_trace_lineage.py` | Remonte d'un chiffre gold jusqu'au fichier brut | `LINEAGE TRACE OK` |
| `python scripts/golden_run.py --yes` | Vide le lakehouse et rejoue tout ce qui précède | `GOLDEN RUN OK` |
| `python scripts/inspect_table.py <table>` | Affiche le schéma, la version et quelques lignes d'une table | |
| `python scripts/reset_lakehouse.py` | Vide le lakehouse. Les fichiers bruts restent | |

L'ordre des démonstrations compte. La 3 passe après la 6, car VACUUM détruit d'anciens fichiers. La 5 passe en dernier, pour montrer tout l'historique.

</details>

<details>
<summary><b>Ce que contient chaque dossier</b></summary>

```
├── requirements.txt       versions exactes
├── .env.example           modèle du fichier .env (le vrai n'est jamais dans le dépôt)
├── docker-compose.yml     une autre façon de lancer le stockage
├── data/landing/          zone de dépôt : manifeste, fichier temps réel, lot de correction simulé
├── data/live_check/       second fichier temps réel, pour l'essai du MERGE seulement
├── data/requests/         demande d'effacement simulée
├── src/lakehouse/         le code : stockage, bronze, silver, règles, gold, gouvernance, catalogue
├── scripts/               une commande par étape
├── sql/                   les 4 requêtes des tables gold et les 6 requêtes des questions
├── lab/                   les concepts rejoués sur de petites tables
├── outputs/               les preuves : la sortie réelle de chaque étape
├── docs/                  le contexte, les données, les scénarios, le mode d'emploi
├── livrables/             les trois livrables
└── tools/                 les essais : copie neuve du dépôt, second fichier temps réel
```

</details>

## Limites

- **Un seul ordinateur, un seul programme qui écrit.** Nous n'avons pas essayé avec plusieurs machines.
- **L'effacement n'est pas complet.** Le CSV brut de la zone de dépôt contient encore les lignes effacées. Un vrai effacement devrait aussi nettoyer ce fichier.
- **Après VACUUM, les anciennes versions de bronze et de silver ne se relisent plus.** Le lignage dit toujours quelle version a produit un chiffre, mais on ne peut plus la rejouer.
- **Un seul fichier temps réel dans les tables livrées.** Le second est chargé dans une copie à part, pour ne pas changer les chiffres du rendu. L'essai se refait avec `python tools/live_merge_test.py`.
- **macOS n'est pas testé.** L'installation fonctionne sous Windows 11. Nour l'a testée sous Linux et avec Docker. Personne en dehors de l'équipe n'a encore suivi le guide.

## Pour aller plus loin

| Document | Contenu |
|---|---|
| [Contexte](docs/context.md) et [scénarios](docs/scenarios.md) | Le problème, les questions, les réponses et leurs limites |
| [Source des données](docs/data_source.md) et [dictionnaire](docs/data_dictionary.md) | Qui publie, sous quelles conditions, et le sens de chaque colonne |
| [Catalogue](outputs/catalog/catalog.md) | Les 14 tables, décrites par un script qui lit le lakehouse |
| [Mode d'emploi](docs/RUNBOOK.md) | Les commandes, les pannes et leurs solutions |

## Équipe

**Med Salim Gharsellaoui** et **Nour Abed**. Projet Data Lakehouse, I3 Data Engineering, rendu du 15 décembre 2026.

La [matrice des contributions](docs/contributions.md) dit qui a fait et vérifié quoi. La [déclaration d'usage de l'IA](docs/ai_usage.md) dit ce que l'IA a fait.

## Sources et crédits

**Données.** [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/), produit VIIRS 375 m Active Fire, satellite NOAA-20. Merci à la NASA pour les données de FIRMS (Fire Information for Resource Management System), un service du système LANCE de la NASA. Les données sont fournies « en l'état ».

**Étude de cas.** Le service DEA Hotspots de Geoscience Australia. Nous ne travaillons pas pour ce service et nos fichiers ne viennent pas de lui.

**Références.**

- M. Armbrust et al., [Delta Lake: High-Performance ACID Table Storage over Cloud Object Stores](https://www.vldb.org/pvldb/vol13/p3411-armbrust.pdf), PVLDB 13(12), 2020.
- M. Armbrust, A. Ghodsi, R. Xin, M. Zaharia, [Lakehouse: A New Generation of Open Platforms that Unify Data Warehousing and Advanced Analytics](https://www.cidrdb.org/cidr2021/papers/cidr2021_paper17.pdf), CIDR 2021.
- Règlement (UE) 2016/679 (RGPD), [article 17, droit à l'effacement](https://eur-lex.europa.eu/legal-content/FR/TXT/?uri=CELEX:32016R0679).
