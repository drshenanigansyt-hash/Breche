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
| F (maintenir) | renforcer, barricader, poser / désactiver le désamorceur |
| V | coup de crosse (casse les barricades et les murs fragiles) |
| & / é (1 / 2) | arme principale / secondaire |
| " / ' (3 / 4) | gadget d'opérateur / gadget secondaire |
| ( (5) | drone (attaque) ou caméras (défense) |
| T | marquer un ennemi ou un endroit |
| Tab | scores |
| Échap | pause |

## Opérateurs

- Attaque : **TORCHE** (lance thermique qui ouvre les murs renforcés, charges de brèche), **RADAR** (balises sonar, grenades), **RECRUE**.
- Défense : **REMPART** (boucliers, barbelés, renforce 2× plus vite, +4 renforts), **GRELOT** (fils d'alarme, grenades d'impact), **RECRUE**.

## Ce qui manque encore

Multijoueur en ligne (prochaine étape), autres cartes, progression, classement, éditeur de touches. Voir `CLAUDE.md` pour les détails techniques.
