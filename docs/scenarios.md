# Les six scénarios d'analyse

> Document en français : il nourrit les diapositives 10 à 15 du livrable 2.
> Chaque scénario lit **uniquement la couche gold**. La requête est dans `sql/scenarios/`, le résultat et le graphique dans `outputs/scenarios/`.
> Tous les chiffres ci-dessous viennent de `outputs/scenarios/scenarios_run.txt` (exécution du 14 décembre 2026).
> Commande : `python scripts/05_run_scenarios.py`
>
> **À relire par vous.** Les interprétations sont des brouillons rédigés avec l'aide d'une IA à partir des résultats réels. Vérifiez-les et reformulez-les avec vos mots.

**Rappel de vocabulaire.** Une détection est un pixel chaud vu par le satellite lors d'un passage. Ce n'est pas un feu : un même feu donne plusieurs détections.

| # | Question | Table gold | Fonction lakehouse montrée |
|---|---|---|---|
| S1 | Quand a lieu la saison des feux ? | `gold/daily_activity` | — |
| S2 | Où sont les zones les plus actives ? | `gold/cell_monthly` | — |
| S3 | Quelle puissance, de jour et de nuit ? | `gold/daynight_monthly` | — |
| S4 | Feux de végétation ou autres sources ? | `gold/type_monthly` | **Évolution de schéma** |
| S5 | La semaine en cours face aux années passées ? | `gold/daily_activity` | — |
| S6 | Quel chiffre avant et après la correction ? | `gold/type_monthly`, deux versions | **Voyage dans le temps** |

---

## S1 · Quand a lieu la saison des feux, et comment l'activité change-t-elle d'une année à l'autre ?

**Requête :** `sql/scenarios/S1_fire_season.sql` · **Résultat :** `S1_fire_season.csv` (36 lignes : 12 mois × 3 années) · **Graphique :** `S1_fire_season.png`

| Année | Détections | Mois du pic | Détections du pic | Part d'août à novembre | Part au nord du tropique |
|---|---:|---|---:|---:|---:|
| 2023 | 1 782 337 | octobre | 552 492 (31,0 % de l'année) | 62,5 % | 78,9 % |
| 2024 | 1 059 319 | octobre | 199 546 (18,8 %) | 54,5 % | 80,0 % |
| 2025 | 1 247 801 | octobre | 312 788 (25,1 %) | 54,1 % | 79,6 % |

**Interprétation.**
Le pic tombe en octobre pour les trois années : c'est la fin de la saison sèche dans le nord tropical.
Environ 80 % des détections sont au nord du tropique du Capricorne, donc le rythme national est celui des savanes du nord, pas celui des feux d'été du sud.
Un second pic, plus petit, apparaît en mai, au début de la saison sèche.
L'activité varie beaucoup d'une année à l'autre : 2023 compte 68 % de détections de plus que 2024, et 2025 en compte 18 % de plus que 2024.

**Limite.**
Un nombre de détections n'est ni un nombre de feux ni une surface brûlée.
Les feux d'été du sud (décembre à février) pèsent peu dans ce comptage (11 à 15 % de l'année), alors qu'ils peuvent être les plus graves.
Sept jours n'ont aucune détection dans les fichiers de la NASA (du 19 au 22 juillet 2023, le 30 septembre 2023, les 4 et 5 février 2024) : nous n'en connaissons pas la cause.

---

## S2 · Où sont les zones les plus actives ?

**Requête :** `sql/scenarios/S2_active_places.sql` · **Résultat :** `S2_active_places.csv` (770 lignes : un carré de 1° par ligne) · **Graphique :** `S2_active_places.png`

| Rang | Coin sud-ouest du carré | Détections (2023 à 2025) | Part du total |
|---:|---|---:|---:|
| 1 | 17° S, 125° E | 35 671 | 0,87 % |
| 2 | 13° S, 134° E | 35 443 | 0,87 % |
| 3 | 13° S, 133° E | 34 711 | 0,85 % |
| 4 | 14° S, 132° E | 34 611 | 0,85 % |
| 5 | 17° S, 130° E | 34 515 | 0,84 % |

Total : 4 089 457 détections vérifiées dans 770 carrés.

**Interprétation.**
Les détections sont très concentrées : 90 carrés, soit 12 % des carrés, portent la moitié des détections.
Les carrés entièrement situés au nord de 23° S en portent 78,1 %.
Les cinq carrés les plus actifs sont tous dans le nord : la région du Kimberley en Australie-Occidentale et le nord du Territoire du Nord (repérage fait à la main sur une carte, à vérifier).
Pour un service de suivi, cela indique où regarder en priorité pendant la saison sèche.

**Limite.**
Un carré de 1° mesure environ 100 km de côté : c'est une maille grossière, choisie pour qu'un chiffre gold ne désigne jamais un terrain précis.
Les carrés n'ont pas tous la même surface : ils sont plus étroits dans le sud.
Une zone avec beaucoup de détections n'est pas forcément la zone où les dégâts sont les plus importants.

---

## S3 · Quelle est la puissance des feux, de jour et de nuit ?

**Requête :** `sql/scenarios/S3_day_night_power.sql` · **Résultat :** `S3_day_night_power.csv` (72 lignes : 36 mois × jour ou nuit) · **Graphique :** `S3_day_night_power.png`

| Année | Détections de jour | Puissance moyenne de jour | Détections de nuit | Puissance moyenne de nuit |
|---|---:|---:|---:|---:|
| 2023 | 1 078 601 | 17,05 MW | 703 736 | 4,48 MW |
| 2024 | 694 302 | 14,60 MW | 365 017 | 3,71 MW |
| 2025 | 790 175 | 15,67 MW | 457 626 | 3,93 MW |

La puissance est la FRP (Fire Radiative Power) : la puissance de chaleur que le pixel rayonne, en mégawatts.

**Interprétation.**
Une détection de jour est environ quatre fois plus puissante qu'une détection de nuit, chaque année.
62,7 % des détections sont faites de jour : le satellite passe en début d'après-midi, quand l'air est chaud et sec, puis vers 1 h 30 du matin, quand les feux faiblissent.
La puissance moyenne de jour varie aussi avec la saison : elle est la plus forte en été austral (30,4 MW en février 2024) et la plus faible en hiver (9,5 MW en juin 2025).
Le capteur sature plus souvent de jour (11 à 15 % des détections) que de nuit (1 à 2 %).

**Limite.**
La moyenne est calculée par détection, pas par feu.
Elle utilise la somme des puissances divisée par le nombre de détections qui ont une valeur : la médiane, elle, ne peut pas être recombinée entre plusieurs lignes gold.
Quand le capteur sature, la puissance mesurée est moins sûre.
Les heures de passage sont approximatives (heure locale déduite de l'heure UTC des fichiers).

---

## S4 · Quelles détections sont des feux de végétation, et lesquelles sont d'autres sources de chaleur ?

**Fonction lakehouse : évolution de schéma.** La colonne `type` n'existe que dans les fichiers vérifiés.

**Requête :** `sql/scenarios/S4_detection_types.sql` · **Résultat :** `S4_detection_types.csv` (10 lignes) · **Graphique :** `S4_detection_types.png`

| Période | Détections | Type 0 : feu de végétation présumé | Type 2 : autre source terrestre fixe | Type 3 : en mer | Pas encore classé |
|---|---:|---:|---:|---:|---:|
| 2023 · vérifié | 1 782 337 | 99,18 % | 0,76 % | 0,06 % | — |
| 2024 · vérifié | 1 059 319 | 98,90 % | 1,02 % | 0,08 % | — |
| 2025 · vérifié | 1 247 801 | 99,03 % | 0,90 % | 0,07 % | — |
| 2026 · temps réel | 46 759 | — | — | — | 100 % |

**Interprétation.**
Environ 99 % des détections vérifiées sont des feux de végétation présumés.
Le 1 % restant vient de sources fixes, par exemple des sites industriels, et de quelques installations en mer.
Les 46 759 détections de la semaine en cours n'ont pas encore de type : la NASA ne les classe que 2 à 3 mois plus tard.
Nous les comptons donc à part, dans « pas encore classé ». Si nous avions remplacé la valeur absente par 0, elles seraient toutes devenues des « feux de végétation », y compris les quelque 1 % qui n'en sont pas.

**Limite.**
Le chiffre de 2025 inclut notre lot de correction **simulé** : 584 lignes sont passées du type 0 au type 2 (sans lui : 0,86 % au lieu de 0,90 %).
Le classement de la NASA peut lui-même changer : elle a corrigé cette colonne en mai 2025.
Aucun volcan actif (type 1) n'apparaît dans ces fichiers.

---

## S5 · Comment la semaine en cours se compare-t-elle aux mêmes jours des années passées ?

**Requête :** `sql/scenarios/S5_week_vs_past_years.sql` · **Résultat :** `S5_week_vs_past_years.csv` (28 lignes : 7 jours × 4 années) · **Graphique :** `S5_week_vs_past_years.png`

| Année | Détections du 6 au 12 décembre | Nature des données |
|---|---:|---|
| 2023 | 68 472 | vérifiées |
| 2024 | 19 761 | vérifiées |
| 2025 | 25 269 | vérifiées |
| 2026 | 42 670 | temps réel, non vérifiées |

**Interprétation.**
La semaine en cours est plus active que les mêmes jours de 2024 et de 2025 : +69 % par rapport à 2025.
Elle reste nettement en dessous de 2023 (−38 %).
Par rapport à la moyenne des trois années passées (37 834), l'écart n'est que de +13 %.
Cette moyenne est donc un repère fragile : entre 2024 et 2023, les mêmes jours varient de 1 à 3,5.

**Limite.**
Nous comparons des données temps réel à des données vérifiées : le traitement de la NASA n'est pas le même.
Le jour le plus récent du fichier temps réel, le 13 décembre, est écarté par prudence. Nous n'avons pas prouvé qu'il est incomplet : ses passages vont de 02 h 19 à 17 h 04 UTC, comme ceux des autres jours.
Trois années ne suffisent pas pour définir une « normale ».

---

## S6 · Quel chiffre avons-nous publié avant la correction, et quel chiffre publions-nous après ?

**Fonction lakehouse : voyage dans le temps.** La même table gold est lue à deux versions.

**Requête :** `sql/scenarios/S6_audit_time_travel.sql` · **Résultat :** `S6_audit_time_travel.csv` (36 lignes) · **Graphique :** `S6_audit_time_travel.png`

Le script trouve les deux versions dans le journal de lignage (`meta/lineage_log`) : la version 37 de `gold/type_monthly` est la dernière avant le lot de correction, la version 49 est la première après.

| Type (année 2025) | Version 36 : avant | Version 48 : après | Écart |
|---|---:|---:|---:|
| 0 · feu de végétation présumé | 1 236 285 | 1 235 701 | −584 |
| 2 · autre source terrestre fixe | 10 691 | 11 275 | +584 |
| 3 · en mer | 872 | 872 | 0 |
| Total | 1 247 848 | 1 247 848 | 0 |

**Interprétation.**
Le lot de correction a déplacé 584 détections du type 0 vers le type 2, soit +5,5 % pour le type 2, sans changer le total de l'année.
Les deux chiffres restent disponibles : la version 37 dit ce que nous avons publié avant, la version 49 ce que nous publions après.
Un auditeur peut relancer la même requête sur les deux versions et retrouver l'écart, mois par mois (de +19 en décembre à +88 en avril).
C'est ce qui rend un chiffre publié défendable : on peut dire quand il a changé, de combien, et à cause de quel lot.

**Limite.**
Le lot de correction est **simulé et annoncé** : il imite une vraie correction de la NASA, mais ce n'est pas un fichier de la NASA.
Le voyage dans le temps reste possible sur gold parce que nous ne purgeons pas ses anciennes versions.
Sur bronze et silver, la purge faite pour l'effacement (démonstration 3) a supprimé les anciennes versions : on ne peut plus y remonter.
