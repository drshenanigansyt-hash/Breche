# Brèche : mémoire du projet

Jeu de tir tactique original en 5 contre 5 (attaque / défense, murs destructibles, renforts, barricades, opérateurs à gadgets, drones, caméras, désamorceur à poser sur une bombe), fait avec **Godot 4.7.2**. Version 1 : solo contre des bots, une carte.

## Règles de contenu

- Jeu **original** : aucun nom, opérateur, carte, arme, logo ou son d'un jeu existant. Les mécaniques peuvent ressembler au genre, pas le contenu.
- Assets : packs **CC0** seulement (Poly Haven, Quaternius), crédités dans `CREDITS.md`. Sons générés par `tools/gen_sounds.py`.
- Higgsfield : ne l'utiliser qu'après avoir vérifié au moins 3 fois que c'est vraiment nécessaire (décision de l'utilisateur, 04/12/2026). Pas utilisé pour l'instant.
- Tout autre téléchargement d'assets demande l'accord explicite de l'utilisateur.

## Conventions

- Parler **français** à l'utilisateur. Docs en français ; code, noms et commentaires en anglais. Textes du jeu en français, écrits directement dans le code.
- Indentation par tabulations.
- Godot portable : `C:\Users\Luffy\Godot\Godot_v4.7.2-stable_win64_console.exe` (modèles d'export installés dans `%APPDATA%\Godot\export_templates\4.7.2.stable`).
- Après l'ajout d'un `class_name`, lancer `--headless --path . --import` pour rafraîchir le cache des classes.
- Éviter `:=` quand la valeur est un Variant (éléments de const, accès de dictionnaire) : typer explicitement.
- Les tests passent par la scène `res://tests/runner.tscn` (le mode `--script` ne charge pas l'autoload `Assets`). Chaque mode se ferme tout seul (limite de temps réelle) : un test ne doit jamais rester bloqué.

## Commandes (depuis la racine du projet)

- Jouer : `Godot_v4.7.2-stable_win64.exe --path .`
- Tests (captures dans `build/screens/`) : `Godot_..._console.exe --path . res://tests/runner.tscn -- <mode>` avec `map`, `match` (match complet entre bots, accéléré, résumé dans la console), `play` (attaquant : drone, vue subjective, visée, charge de brèche, bots vus de face), `play_def` (défenseur : caméras, renfort), `menu`, `models` (modèles propres sur une grille, gadgets posés, opérateur équipé de face, de dos, tête), `nav` (chemins des apparitions vers chaque bombe : chaque ligne `NAV` doit finir à 0,00 m).
- Modèles Blender : `"C:\Program Files\Blender Foundation\Blender 5.3lender.exe" --background --factory-startup --python tools/blender/build_models.py -- [ids] [--no-preview]` (sans ids : tout ; écrit `assets/breche/<id>.glb`, puis `build/blender/breche_models.blend` et une planche de contrôle `.png`). Relancer ensuite l'import Godot. Toujours en mode `--background` : l'export par le MCP Blender a fait planter l'interface.
- Export : `Godot_..._console.exe --headless --path . --export-release "Windows Desktop" build/Breche.exe` (un seul fichier, pck intégré).
- Sons : `python tools\gen_sounds.py [--force]` (Python dans `%LOCALAPPDATA%\Programs\Python\Python314\python.exe`).

## Architecture

- `scripts/assets.gd` (autoload `Assets`) : couches physiques et de rendu, chemins, réglages (`user://settings.cfg`), touches (codes physiques : ZQSD sur AZERTY), chargement des modèles, matériaux, armes, animations, sons.
- `scripts/data/catalog.gd` (`Catalog`) : armes, opérateurs, gadgets, noms des bots.
- `scripts/map/house.gd` (`House`) : la carte « Le Pavillon » construite par le code (pièces, murs en panneaux de ~2 m, trappes, escalier, toits, mobilier Poly Haven, sites de bombes, apparitions, caméras), navigation (navmesh + liens pour fenêtres, trous et trappes).
- `scripts/map/destructible.gd` (`Destructible`) : surfaces en cellules de 0,25 m (mur, mur extérieur, trappe, barricade), balles qui traversent, découpes, explosions, renfort métallique.
- `scripts/actors/` : `Combatant` (vie, armes, gadgets, hitboxes tête/corps, tirs qui traversent les murs fragiles), `Player` (vue subjective, arme en SubViewport, interactions maintenues, drone, caméras, spectateur), `Bot` (IA : vision, réaction selon la difficulté, chemins, brèche, pose, renforts, barricades, gadgets, tir sur drones), `CharacterVisual` (corps Quaternius en tenue, équipement suivant les os sans leur échelle, AnimationTree), `Weapon`.
- `tools/blender/build_models.py` : modèles propres (1 unité = 1 m, Z vers le haut, avant vers +Y Blender = -Z Godot). Les matériaux `Tint_Main` / `Tint_Accent` sont recolorés dans Godot (`Assets.tint`) ; `Assets.model(id)` instancie `assets/breche/<id>.glb`.
- `scripts/gadgets/gadgets.gd` (`Gadgets`) : charge de brèche, lance thermique, balise sonar, grenades (frag, impact), bouclier, barbelés, fil d'alarme, drones, caméras de sécurité.
- `scripts/match.gd` (`Match`) : manches (sélection, préparation 45 s, action 180 s, désamorceur 45 s), changement de camp après la 3e manche, premier à 4, renforts (10, +4 avec Rempart), désamorceur porté/lâché/récupéré, repérage, renseignement des caméras, défenseurs repérés dehors.
- `scripts/ui/hud.gd` (`Hud`) et `scripts/main.gd` (menus, sélection d'opérateur, pause, options, fin de match).

## État et suite

- Fait : boucle complète solo contre bots, 6 opérateurs, 7 armes, 8 gadgets + drones + caméras, destruction, renforts, barricades, HUD, menus, sons générés.
- Prochaine grande étape prévue : multijoueur en ligne.
- Dépôt GitHub privé à créer par l'utilisateur et à ajouter à l'app GitHub de Graphify ; pousser à chaque étape une fois qu'il existe.
