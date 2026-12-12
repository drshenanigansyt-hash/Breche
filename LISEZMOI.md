# Brèche

Jeu de tir tactique en 5 contre 5 : une équipe attaque une maison pour poser un désamorceur sur une bombe, l'autre la défend. Les murs se cassent, se renforcent, les portes se barricadent. Version 1 : solo, vous et 4 bots contre 5 bots.

## Lancer le jeu

- Version exportée : double-cliquer sur `build/Breche.exe`.
- Depuis les sources : `C:\Users\Luffy\Godot\Godot_v4.7.2-stable_win64.exe --path C:\Users\Luffy\Breche`.

## Déroulement d'une partie

1. Choisissez votre camp de départ et la difficulté, puis « Lancer la partie ».
2. Avant chaque manche : opérateur, arme principale, et point d'apparition (attaque) ou site à défendre (défense).
3. **Préparation (45 s)** : l'attaque cherche l'objectif avec ses drones ; la défense renforce les murs (maintenir F devant un mur), barricade portes et fenêtres et pose ses gadgets. Touche N : écourter la préparation.
4. **Action (3 min)** : l'attaque pose le désamorceur sur la bombe A ou B (maintenir F, 7 s) ; la défense doit l'en empêcher ou le désactiver (7 s).
5. Une manche se gagne en éliminant l'autre équipe, à la fin du temps (défense), ou quand le désamorceur tient 45 s (attaque). Première équipe à 4 manches ; changement de camp après la 3e.

## Commandes (positions du clavier : sur AZERTY, avancer = Z)

| Touche | Action |
|---|---|
| Z Q S D | se déplacer |
| Maj | sprint |
| C / Ctrl | s'accroupir |
| Espace | escalader un rebord, sauter (drone) |
| A / E | se pencher |
| Clic gauche / droit | tirer / viser |
| R | recharger |
| F | ouvrir / fermer une porte |
| F (maintenir) | renforcer, barricader, poser / désactiver le désamorceur |
| V | coup de crosse (casse les barricades et les murs fragiles, enfonce les portes) |
| & / é (1 / 2) | arme principale / secondaire |
| " / ' (3 / 4) | gadget d'opérateur / gadget secondaire |
| ( (5) | drone (attaque) ou caméras (défense) |
| T | marquer un ennemi ou un endroit |
| Tab | scores |
| Échap | pause |

## Opérateurs

- Attaque : **TORCHE** (lance thermique qui ouvre les murs renforcés, charges de brèche), **RADAR** (balises sonar, grenades), **RECRUE** (charge de brèche, fumigènes).
- Défense : **REMPART** (boucliers, barbelés, renforce 2× plus vite, +4 renforts), **GRELOT** (fils d'alarme, grenades d'impact), **RECRUE**.

## Réalisme

- **Son** : pas différents selon le sol (carrelage, parquet, béton, herbe) et l'allure (accroupi presque muet, course bruyante), réception d'une chute. Les sons entendus à travers un mur sont étouffés, à travers deux murs encore plus. Chaque pièce a sa réverbération. Les tirs laissent un écho : court à l'intérieur, long roulement dehors, entendu de loin.
- **Tir** : chaque arme a son recul répétable (montée, puis dérive à droite ou à gauche selon l'arme) ; après une rafale le canon redescend en partie, et tirer la souris vers le bas compense. Une balle qui passe près claque et siffle, trouble la visée et assombrit les bords de l'écran (suppression) ; les bots aussi la subissent.
- **Blessures** : une balle dans la jambe fait boiter (plus lent, pas de sprint), dans le bras fait trembler la visée et monter le recul, jusqu'à la fin de la manche. Les membres encaissent un peu moins que le torse.
- **Corps** : les morts tombent en poupée de chiffon, poussés par le dernier impact ; l'arme tombe de la main.
- **Mouvement** : élan au départ et au freinage, léger balancement de la tête en marchant, tassement à la réception.
- **Décor** : portes battantes (F pour ouvrir ou fermer, les bots ouvrent celles qui les gênent, les balles les traversent, coups de crosse et explosions les brisent), cartons, caisse, chaise de bureau et extincteur qui se poussent, se renversent sous les balles et volent aux explosions. Impacts propres à chaque sol (carrelage, bois, béton).
- **Fumigène** (Recrue en attaque) : un épais nuage pendant 18 s que ni les joueurs ni les bots ne voient au travers.
- **Image** : rendu filmique (AgX : les fenêtres et le ciel passent au blanc en douceur au lieu de saturer), ciel HDRI en 4K, reflets des sols brillants, ombres plus douces, saleté au pied des murs et usure devant les portes, poussière qui flotte dans la lumière, vignettage et grain léger. En visant, l'arrière-plan derrière le point visé devient flou.
- **Qualité graphique** (Options) : Basse, Moyenne, Haute (par défaut), et Ultra avec éclairage global en temps réel (SDFGI).

## Ce qui manque encore

Multijoueur en ligne (prochaine étape), autres cartes, progression, classement, éditeur de touches. Voir `CLAUDE.md` pour les détails techniques.
