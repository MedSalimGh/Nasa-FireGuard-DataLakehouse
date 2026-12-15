# Contexte métier et problématique

> Ce document est en français : il nourrit les diapositives 2 et 3 du livrable 2.
> Les chiffres viennent des fichiers réels et des sorties du pipeline (dossier `outputs/`).

## 1. L'organisation (étude de cas)

**Geoscience Australia** est une agence publique du gouvernement australien.
Son service **DEA Hotspots** publie une carte des points chauds que les satellites détectent sur le pays.

Nous prenons le rôle de ce service comme **étude de cas**.
Nous ne travaillons pas pour lui. Nos fichiers viennent de la NASA, pas de ce service.

## 2. La situation

- Décembre 2026 : c'est l'été en Australie, donc la saison des feux dans le sud du pays.
- Deux satellites de suivi des feux viennent de s'arrêter : les données feux de Suomi NPP ont pris fin le 2 novembre 2026, et Terra a cessé d'observer le 1er décembre 2026 (source : FAQ de NASA FIRMS, lue le 13 décembre 2026).
- Le service doit donc garder un historique fiable alors que ses sources changent.

## 3. Les données

- Éditeur : **NASA FIRMS** (Fire Information for Resource Management System).
- Produit : **VIIRS 375 m Active Fire**, satellite **NOAA-20**, zone Australie.
- Une ligne = une **détection** : un pixel chaud d'environ 375 m, vu pendant un passage du satellite.

**Attention au vocabulaire.** Une détection n'est pas un feu.
Un même feu donne plusieurs lignes : plusieurs pixels, plusieurs passages.
Tous nos chiffres comptent des « détections ». Aucun ne compte des « feux » ni des « surfaces brûlées ».

## 4. La problématique

> **« Comment Geoscience Australia peut-elle suivre l'activité des feux de végétation en Australie à partir des détections satellitaires publiées par la NASA (FIRMS), de façon fiable, historisée et auditable ? »**

## 5. Pourquoi ce contexte demande un lakehouse

| Propriété demandée par l'énoncé | Dans nos données | Preuve |
|---|---|---|
| Les données arrivent par lots | Un fichier « temps réel » des 7 derniers jours, que la NASA remplace à chaque mise à jour (toutes les 60 minutes, d'après sa FAQ). Puis un fichier vérifié par pays et par année | `data/landing/_manifest.json` |
| Le volume est réel | 4 136 747 lignes réelles, 340 Mo de CSV : trois années vérifiées (2023, 2024, 2025) et une semaine temps réel | `data/landing/_manifest.json` |
| Les données sont corrigées | La NASA remplace les données temps réel par des données vérifiées après 2 à 3 mois. Elle a aussi corrigé la colonne `type` en mai 2025 et reconstruit ses fichiers | FAQ et guide utilisateur de la NASA ; dates des fichiers dans le manifeste |
| Le format change | Fichier temps réel : 13 colonnes. Fichier vérifié : 15 colonnes (`instrument` et `type` en plus). Les codes de `confidence` et de `version` diffèrent aussi | `outputs/profiling/schema_diff.md` |
| Un effacement peut être demandé | Il n'y a aucune personne dans ces données. Mais une détection sur un terrain privé peut désigner son propriétaire. Nous **simulons** une demande d'effacement sur un petit carré de terrain, et nous le disons | `outputs/demos/demo_3_gdpr_erasure.txt` |

Le dernier point est le plus faible de ce jeu de données. Nous l'assumons dans les diapositives.

## 6. Les questions métier

L'énoncé demande 3 à 5 questions. Voici les nôtres, et le scénario qui répond à chacune.

| # | Question | Scénario | Table gold lue |
|---|---|---|---|
| Q1 | Quand a lieu la saison des feux, et comment l'activité change-t-elle d'une année à l'autre ? | S1 | `gold/daily_activity` |
| Q2 | Où sont les zones les plus actives ? | S2 | `gold/cell_monthly` |
| Q3 | Quelle est la puissance des feux, de jour et de nuit ? | S3 | `gold/daynight_monthly` |
| Q4 | Quelles détections sont des feux de végétation, et lesquelles sont d'autres sources de chaleur ? | S4 | `gold/type_monthly` |
| Q5 | Comment la semaine en cours se compare-t-elle aux mêmes jours des années passées ? | S5 | `gold/daily_activity` |

Un sixième scénario (S6) répond à une question d'audit : « Quel chiffre avons-nous publié avant la correction, et quel chiffre publions-nous après ? »
Les scénarios S4 et S6 montrent chacun une fonction du lakehouse : l'évolution de schéma et le voyage dans le temps.

## 7. Ce qui est réel et ce qui est simulé

L'énoncé autorise la simulation si elle est annoncée. Voici la liste complète.

| Élément | Réel ou simulé |
|---|---|
| Le fichier temps réel gelé et les trois fichiers annuels | **Réel** (NASA FIRMS) |
| La différence de schéma : 13 et 15 colonnes, codes différents | **Réel** |
| L'ordre d'arrivée dans notre lakehouse : le temps réel d'abord, l'historique ensuite | Notre choix, annoncé |
| Le lot de correction de la démonstration 2 | **Simulé et annoncé.** Il imite la vraie correction de la NASA de mai 2025 : des lignes passent du type 0 au type 2. Le fichier s'appelle `SIMULATED_correction_2025_type.csv` |
| La demande d'effacement de la démonstration 3 | **Simulée et annoncée.** Elle vise les lignes réelles d'un petit carré de terrain |
| Les deux tables de référence (`dim_satellite`, `dim_detection_type`) | Saisies par nous à partir des listes de codes officielles de la NASA |

## 8. Pourquoi cet ordre : le temps réel d'abord

- Dans la vie réelle, la donnée temps réel arrive en premier. La donnée vérifiée suit 2 à 3 mois plus tard, avec deux colonnes de plus.
- Un service de suivi des feux commence par ce qui brûle maintenant. Il charge ensuite l'historique vérifié pour comparer avec les saisons passées.
- Les colonnes `instrument` et `type` **apparaissent** donc dans la couche bronze avec le deuxième lot. C'est ce que demande la démonstration 1.
- Les deux formes de fichiers sont réelles. Seul l'ordre d'arrivée est notre choix.
