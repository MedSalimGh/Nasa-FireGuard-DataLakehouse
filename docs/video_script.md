# Script de la vidéo de démonstration (livrable 3)

La vidéo : [`livrables/Demo.mp4`](../livrables/Demo.mp4). Elle dure 4 min 58 s et elle a des sous-titres.

Ce document donne, pour chaque plan, ce que l'on voit, les commandes montrées et le texte exact de la voix.
Les sept plans et leurs temps sont ceux du sujet. La vidéo ne montre ni schéma d'architecture ni choix technique.

## Comment la vidéo est faite

| Ce que l'on voit ou entend | D'où cela vient |
|---|---|
| Le terminal | Les commandes ont vraiment tourné le 15 décembre 2026, sur une copie du projet. Chaque ligne de sortie a été enregistrée avec son heure. La vidéo redessine ces lignes dans un terminal plus lisible. **Ce n'est pas une capture de la fenêtre.** |
| La vitesse | Elle est écrite en haut à droite du terminal : « vitesse réelle », ou « accéléré ×2 » |
| Les surlignages | Ils suivent les mots de la voix. Le texte surligné est cherché dans la vraie ligne : s'il n'y est pas, l'outil s'arrête |
| Les cartes et les graphiques | Les fichiers de résultats de `outputs/scenarios/` |
| La voix | Une voix de synthèse : Piper, voix française « siwis » (corpus SIWIS, licence CC BY 4.0). Elle est fabriquée sur notre ordinateur |

## Vue d'ensemble

| Plan | Temps | Contenu | Commandes montrées |
|---|---|---|---:|
| 1 | 0:00 à 0:20 | Titre | aucune |
| 2 | 0:20 à 0:50 | Le problème et les questions | aucune |
| 3 | 0:50 à 2:10 | Un nouveau lot arrive, de bronze à gold | 3 |
| 4 | 2:10 à 3:10 | Une analyse : quand a lieu la saison des feux ? | 1 |
| 5 | 3:10 à 4:10 | Une correction, puis l'audit | 3 |
| 6 | 4:10 à 4:45 | Qualité, catalogue, lignage, limites | 3 |
| 7 | 4:45 à 5:00 | Conclusion et sources | aucune |

Le dernier plan s'arrête à 4:58, deux secondes avant la limite.

## Plan 1. Titre

**À l'écran.** Le titre, les deux noms et la carte de l'Australie. Chaque carré de la carte est une vraie case de 1 degré : plus il est foncé, plus il y a de détections.

**La voix.**

| Temps | Texte |
|---|---|
| 0:01 | Bonjour. Nous sommes Med Salim Gharsellaoui et Nour Abed. |
| 0:05 | Voici notre lakehouse. Il suit les feux de végétation en Australie depuis l'espace, avec les détections du satellite NOAA-20, publiées par la NASA. |
| 0:14 | Quatre millions de détections, quatorze tables, et tout tourne sur un ordinateur portable. |

## Plan 2. Le problème et les questions

**À l'écran.** Une ligne de temps : le passage du satellite, le fichier en temps réel, puis le fichier vérifié. Les cinq questions et la question d'audit.

**La voix.**

| Temps | Texte |
|---|---|
| 0:20 | Un service public publie la carte des points chauds. Son problème : un chiffre publié aujourd'hui peut changer dans trois mois. |
| 0:27 | D'abord, la NASA publie un fichier en temps réel, sans vérification, trois heures après le passage du satellite. |
| 0:34 | Deux à trois mois plus tard, elle publie un fichier vérifié : des valeurs changent, et deux colonnes s'ajoutent. |
| 0:40 | Comment garder un historique fiable, que l'on peut contrôler ? |
| 0:44 | Le lakehouse répond à cinq questions, et à une question d'audit : quel chiffre avions-nous publié avant une correction ? |

## Plan 3. Un nouveau lot arrive, de bronze à gold

**À l'écran.** Le terminal. Sous le terminal, trois dessins suivent les couches : les lignes de bronze, celles de silver avec les 3 lignes rejetées, les douze mois de gold. Puis l'évolution de schéma.

| Commande | Vitesse |
|---|---|
| `python scripts/run_pipeline.py --list` | réelle |
| `python scripts/run_pipeline.py --batch std_2025` | ×2 |
| `python scripts/06_demo_1_schema_evolution.py` | ×2 |

**La voix.**

| Temps | Texte |
|---|---|
| 0:51 | Place à la démonstration. Le lakehouse contient déjà la semaine en temps réel. Un nouveau lot arrive : l'année 2025, vérifiée. |
| 1:00 | Une seule commande lance tout le pipeline. |
| 1:05 | D'abord, bronze. Le pipeline contrôle l'empreinte du fichier, puis ajoute les lignes telles quelles : 1 247 851 lignes dans le fichier, et autant dans la table. |
| 1:18 | Regardez cette ligne : deux colonnes nouvelles, instrument et type. La table passe de seize à dix-huit colonnes, sans réécrire les anciens fichiers. |
| 1:28 | Ensuite, silver. Sept règles de qualité s'appliquent. Trois lignes en double partent en quarantaine, avec leur motif. |
| 1:36 | Enfin, gold. Douze mois sont recalculés. À chaque fois, un contrôle : le total de gold est égal à celui de silver. |
| 1:47 | Et si un fichier n'a pas le bon schéma ? Par défaut, Delta Lake le refuse. Avec une option, il l'accepte : c'est à nous de décider. |
| 1:56 | Dernier détail : en temps réel, le type n'existe pas encore. Nous gardons un vide, pas un zéro. Avec un zéro, 46 759 détections deviendraient des feux de végétation, sans preuve. |

**Ce qui est surligné.**

| Dans le terminal | Ce que cela montre |
|---|---|
| `rows in the raw file: 1,247,851`, `rows in bronze for this batch: 1,247,851`, `equal: True` | Bronze garde tout ce qui arrive |
| `NEW columns added to the table: instrument, type`, `columns of the table now: 18` | La table accepte deux colonnes nouvelles |
| `rows in quarantine: 3`, puis la règle `R1` | Trois lignes en double sont mises de côté, pas effacées |
| `equal to silver: True`, quatre fois | Les quatre tables gold comptent les mêmes détections que silver |
| `PIPELINE OK` | Tous les contrôles sont passés |
| `REFUSED`, puis `accepted, version 1` | Par défaut, la table refuse un autre schéma. L'option est un choix |
| `NULL stays NULL`, `NULL becomes 0`, `46,759` | Zéro veut dire « feu de végétation » chez la NASA. Un vide veut dire « pas encore connu » |

## Plan 4. Une analyse : quand a lieu la saison des feux ?

**À l'écran.** Le fichier SQL `sql/scenarios/S1_fire_season.sql`, puis le terminal et le graphique des trois années. La part du nord, l'écart entre 2023 et 2024, et un dessin de la limite.

| Commande | Vitesse |
|---|---|
| `python scripts/05_run_scenarios.py --only S1` | réelle |

**La voix.**

| Temps | Texte |
|---|---|
| 2:11 | Première question : quand a lieu la saison des feux ? |
| 2:15 | La requête est un fichier SQL. Elle lit une seule table gold, et additionne les détections, mois par mois. |
| 2:22 | Le résultat : pour les trois années, le pic tombe en octobre. |
| 2:27 | En 2023, octobre porte 31 % des détections de l'année. En 2024, 19 %. En 2025, 25 %. |
| 2:39 | Environ huit détections sur dix sont au nord du tropique du Capricorne. Le rythme national est donc celui de la saison sèche du nord, pas celui des feux d'été du sud. |
| 2:50 | Mais les années ne se ressemblent pas : 2023 compte 68 % de détections de plus que 2024. |
| 2:58 | Une limite : une détection n'est pas un feu. C'est un point chaud, vu lors d'un passage du satellite. Un même feu peut en donner plusieurs. Ce n'est donc ni un nombre de feux, ni une surface brûlée. |

**Ce qui est surligné.**

| Dans le terminal | Ce que cela montre |
|---|---|
| `FROM daily_activity`, `sum(detections)`, `GROUP BY acq_year, month` | L'analyse lit une seule table gold |
| `peak 2023-10`, `peak 2024-10`, `peak 2025-10` | Le pic tombe en octobre, les trois années |
| `31.0 % of the year`, `18.8 %`, `25.1 %` | Le poids d'octobre change beaucoup |
| `north of the tropic 78.9 %`, `80.0 %`, `79.6 %` | Huit détections sur dix sont dans le nord |

## Plan 5. Une correction, puis l'audit

**À l'écran.** Les 584 détections corrigées, une par carré. Le MERGE dans le terminal, le tableau avant et après, puis l'historique de la table. L'étiquette « lot simulé » reste visible pendant toute la correction.

| Commande | Vitesse |
|---|---|
| `python scripts/run_pipeline.py --batch corr_2025_SIMULATED` | ×2 |
| `python scripts/05_run_scenarios.py --only S6` | réelle |
| `python scripts/06_demo_5_history.py` | réelle |

**La voix.**

| Temps | Texte |
|---|---|
| 3:11 | Maintenant, une donnée change. Un lot de correction arrive : 584 détections de 2025 ne sont pas des feux de végétation, mais des sources fixes. |
| 3:22 | Ce lot est simulé, et nous l'annonçons. Il imite une vraie correction de la NASA. |
| 3:28 | Le pipeline fait un MERGE. Chaque ligne est retrouvée par son identifiant, puis mise à jour : 584 lignes modifiées, aucune ajoutée, en une seule transaction. |
| 3:41 | Alors, quel chiffre avions-nous publié avant ? |
| 3:45 | Nous lisons la même table à deux versions : c'est le voyage dans le temps. Avant, 10 691 sources fixes. Après, 11 275. L'écart est bien de 584, et le total de l'année ne bouge pas. |
| 4:01 | L'historique garde la trace : l'opération, le lot, la date, et les lignes touchées. Un chiffre publié reste explicable. |

**Ce qui est surligné.**

| Dans le terminal | Ce que cela montre |
|---|---|
| `MERGE`, `updated 584`, `inserted 0` | Les lignes sont corrigées, aucune n'est ajoutée |
| `10,691 before`, `11,275 after`, `(+584)` | Le chiffre publié avant la correction se lit encore |
| `version 37`, `version 49` | Deux versions de la même table, lues par la même requête |
| `12-14 06:32:31`, `MERGE`, `corr_2025_SIMULATED`, `584 updated, 0 inserted` | L'historique dit quand, quoi, avec quel lot, et combien de lignes |

Le MERGE du terminal est rejoué le 15 décembre sur la copie. L'audit et l'historique montrent le lakehouse complet : son MERGE date du 14 décembre, comme dans nos fichiers de preuve.

## Plan 6. Qualité, catalogue, lignage, limites

**À l'écran.** Le taux de rejet de chaque lot, la liste des quatorze tables, le chemin d'un chiffre gold jusqu'au fichier brut, puis les limites et la suite.

| Commande | Vitesse |
|---|---|
| `python scripts/08_quality_report.py` | réelle |
| `python scripts/07_build_catalog.py` | ×12 |
| `python scripts/09_trace_lineage.py` | ×3 |

**La voix.**

| Temps | Texte |
|---|---|
| 4:10 | La qualité se mesure : 472 lignes rejetées sur plus de quatre millions, soit 0,01 %. Aucune n'est perdue : elles sont en quarantaine. |
| 4:22 | Le catalogue se génère tout seul : quatorze tables, leurs colonnes, leurs versions. |
| 4:30 | Et le lignage remonte d'un chiffre gold jusqu'au fichier brut. |
| 4:35 | Nos limites : un seul ordinateur, un seul programme qui écrit. La suite : effacer aussi le fichier brut, et planifier le pipeline. |

**Ce qui est surligné.**

| Dans le terminal | Ce que cela montre |
|---|---|
| `472`, `0.0114 %` | Le taux de rejet de tous les lots |
| `14 tables in all` | Le catalogue contient toutes les tables, avec leur version et leurs colonnes |
| `gold number 1,022`, `raw files unchanged: True` | Un chiffre gold se retrouve ligne par ligne, et les fichiers bruts n'ont pas changé |

## Plan 7. Conclusion et sources

**À l'écran.** La phrase de conclusion, les sources des données, les noms, et trois mentions : terminal redessiné, données simulées, voix de synthèse.

**La voix.**

| Temps | Texte |
|---|---|
| 4:46 | En résumé : une commande va du fichier brut à l'indicateur, et chaque chiffre s'explique. |
| 4:52 | Les données viennent de NASA FIRMS. Merci de votre attention. |

## Ce que nous avons vérifié, et ce que nous n'avons pas vérifié

- Les commandes du plan 3, de l'analyse, de l'audit, de la qualité et du lignage ont aussi été rejouées sur un clone neuf du dépôt : `outputs/fresh_clone/fresh_clone_test.txt`, partie 9.
- Les chiffres dits par la voix viennent des sorties enregistrées et des fichiers de preuve.
- Le moment de chaque mot est une estimation. Un surlignage peut arriver un peu avant ou un peu après le mot.
- Le texte et la vidéo ont été faits avec l'aide de l'IA.
