# Carte 2 : L'Hôtel des Tilleuls (plan)

Plan rédigé le 10/12/2026. Construction prévue après la remise à zéro de la limite hebdomadaire (13/12/2026).

## Intention

Une grande carte **fermée** : un hôtel de quatre niveaux qui occupe tout son îlot. On joue presque entièrement à l'intérieur. Dehors, il ne reste qu'une cour de livraison et une rue étroite, bordées de murs hauts et de façades voisines aveugles. On ne voit jamais l'horizon, seulement le ciel au-dessus.

| | Le Pavillon | L'Hôtel des Tilleuls |
|---|---|---|
| Emprise | 20 × 14 m | 36 × 24 m |
| Niveaux | 2 | 4 (sous-sol, rez-de-chaussée, 1er, 2e) + toit |
| Surface jouable | environ 560 m² | environ 3 400 m² (6 fois plus) |
| Pièces | 13 | environ 45 |
| Escaliers | 1 | 3 (principal, service, secours) |
| Sites de bombe | 2 | 4 |

Hauteurs : `FLOOR_Y = [-3.2, 0.0, 3.2, 6.4]`, toit à 9,6 m. Murs de 3 m et dalles de 0,2 m, comme au Pavillon.

## Niveaux et pièces

**Sous-sol (-3,2 m)** : parking souterrain (la plus grande pièce, 16 × 12 m, piliers), chaufferie, local technique, lingerie, réserve, cave, couloir de service, monte-charge.

**Rez-de-chaussée (0 m)** : hall d'accueil sur deux niveaux avec galerie au 1er, réception, bar-salon, restaurant, cuisine, plonge, bureau du directeur, vestiaires du personnel, sanitaires, couloir de service.

**1er étage (3,2 m)** : couloir central en U, huit chambres (4 × 5 m, salle d'eau chacune), salle de réunion, salon d'étage, lingerie d'étage, galerie sur le hall.

**2e étage (6,4 m)** : suite (chambre, salon, grande salle de bain), six chambres, salle de sport, local d'entretien.

**Toit (9,6 m)** : terrasse technique (caissons de ventilation, cage d'ascenseur), deux verrières qui donnent sur le 2e étage.

## Sites de bombe (deux pièces chacun)

1. Sous-sol : chaufferie et local technique.
2. Rez-de-chaussée : cuisine et restaurant.
3. 1er étage : salle de réunion et salon d'étage.
4. 2e étage : chambre et salon de la suite.

Chaque site a au moins trois accès (porte, mur destructible, trappe ou verrière), comme au Pavillon.

## Apparitions et entrées

- Attaque : rue (entrée principale), cour de livraison (porte de service, quai, rampe du parking), toit (verrières et escalier de secours).
- Rappel : fenêtres du 1er et du 2e côté cour, depuis le pied de la façade.
- Défense : à l'intérieur, près du site choisi.

## Destruction

- Murs intérieurs des chambres, bureaux et réserves : destructibles (plâtre et montants).
- Façade : brique destructible entre les fenêtres, sauf aux angles.
- Cages d'escalier, gaine d'ascenseur et piliers du parking : béton **indestructible** (nouveau type de mur).
- Trappes au-dessus des sites 1, 2 et 3. Verrières cassables au-dessus du site 4.

## Travail technique, dans l'ordre

| Étape | Contenu | Coût estimé (limite hebdo) |
|---|---|---|
| 1. Cartes multiples | Sortir les constantes de `scripts/map/house.gd` (pièces, murs, escaliers, trappes, sites, apparitions, hauteurs) dans une description de carte. `House` construit depuis cette description. Le Pavillon doit rester identique : mêmes lignes `NAV`, mêmes captures. | 3 à 4 % |
| 2. Choix de la carte | Choix dans le menu, `Match` charge la carte choisie, et les modes de test `map`, `nav` et `match` prennent la carte en argument. | environ 1 % |
| 3. Hôtel nu | Murs, dalles, trois escaliers, trappes, verrières, sites, apparitions, cour et façades voisines, navigation. Les lignes `NAV` doivent finir à 0,00 m depuis chaque apparition vers chaque site. | 6 à 8 % |
| 4. Habillage | Réutiliser les objets de `build_kitchen.py` et `build_rooms.py`. Nouveau script Blender `build_hotel.py` : lits, comptoir de réception, tables et chaises du restaurant, bar, chaudière, rayonnages, piliers. Matériaux par pièce (moquette, carrelage, béton peint). | 6 à 8 % |
| 5. Performance | Masquage par occultation (`OccluderInstance3D` sur dalles et murs porteurs), ombres limitées aux lumières proches, nouveau mode de test `perf` qui mesure les images par seconde. | 2 à 3 % |
| 6. Équilibrage | Bots sur une grande carte (chemins, temps de manche, renforts), match complet entre bots sans blocage. | environ 2 % |

**Total : environ 20 à 26 % de la limite hebdomadaire.** Chaque étape se termine par les 10 modes de test, un commit et un push.

## Points ouverts

- Durée de la phase d'action : 180 s risque d'être court sur une carte six fois plus grande. À mesurer au test `match`, peut-être 210 s.
- Ascenseur : gaine verticale seulement (pas de cabine qui bouge) ou décor fermé.
