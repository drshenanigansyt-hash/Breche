# Brèche : mémoire du projet

Jeu de tir tactique original en 5 contre 5 (attaque / défense, murs destructibles, renforts, barricades, opérateurs à gadgets, drones, caméras, désamorceur à poser sur une bombe), fait avec **Godot 4.7.2**. Version 1 : solo contre des bots, une carte.

## Règles de contenu

- Jeu **original** : aucun nom, opérateur, carte, arme, logo ou son d'un jeu existant. Les mécaniques peuvent ressembler au genre, pas le contenu.
- Assets : packs **CC0** seulement (Poly Haven), crédités dans `CREDITS.md`. Tout le reste (opérateurs, armes, bras, gadgets) est modélisé dans Blender par les scripts de `tools/blender/`. Sons générés par `tools/gen_sounds.py`.
- Higgsfield : ne l'utiliser qu'après avoir vérifié au moins 3 fois que c'est vraiment nécessaire (décision de l'utilisateur, 04/12/2026). Pas utilisé pour l'instant.
- Tout autre téléchargement d'assets demande l'accord explicite de l'utilisateur.

## Conventions

- Docs et textes du jeu en français. Code, noms et commentaires en anglais. La langue des échanges suit la demande de l'utilisateur.
- Indentation par tabulations.
- Godot portable : `C:\Users\Luffy\Godot\Godot_v4.7.2-stable_win64_console.exe`. L'archive locale `Godot_v4.7.2-stable_export_templates.tpz` fournit les modèles Windows. L'export de reprise utilise la copie autonome dans `build/codex/godot-export/`.
- Après l'ajout d'un `class_name`, lancer `--headless --path . --import` pour rafraîchir le cache des classes.
- Éviter `:=` quand la valeur est un Variant (éléments de const, accès de dictionnaire) : typer explicitement.
- Les tests passent par la scène `res://tests/runner.tscn` (le mode `--script` ne charge pas l'autoload `Assets`). Chaque mode se ferme tout seul (limite de temps réelle) : un test ne doit jamais rester bloqué.

## Commandes (depuis la racine du projet)

- Jouer : `Godot_v4.7.2-stable_win64.exe --path .`
- Tests : `python tools\run_tests.py [modes] [--shots]`. Par défaut sans fenêtre ni son (`--headless`) : logique et erreurs de script seulement. Avec `--shots`, fenêtre hors écran et sans focus, captures dans `build/screens/`. **Ne jamais ouvrir de fenêtre de test au premier plan, ni avec du son** (l'utilisateur joue pendant ce temps). Journaux dans `build/test_logs/`. Modes : `map`, `match` (match complet entre bots, accéléré, résumé dans la console), `play` (attaquant : drone, vue subjective, charge de brèche, bots vus de face), `play_def` (défenseur : caméras, renfort), `fps` (bras en vue subjective avec chaque arme : hanche, visée, tir, rechargement, lancer, coup, sprint), `menu`, `models` (modèles propres sur une grille, gadgets posés, opérateur équipé de face, de dos, tête, puis les six opérateurs côte à côte et un gros plan de chaque visage ; lignes `CAST` : maillages affichés par opérateur), `nav` (chemins des apparitions vers chaque bombe : chaque ligne `NAV` doit finir à 0,00 m).
- Modèles Blender, toujours en `--background` (l'export par le MCP Blender a fait planter l'interface ; le MCP sert seulement à montrer) : `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --factory-startup --python tools/blender/<script>.py -- [ids] [options]`, puis relancer l'import Godot. Scripts :
  - `build_models.py` : gadgets, drone, bombe, désamorceur, équipement (sans ids : tout ; `--no-preview` ; `--tints-only` pour la cuisson neutre des équipements recolorables) ;
  - `build_operator.py` (avec `op_body.py`, `op_rig.py`, `op_anims.py`) : l'opérateur, son squelette et ses animations (`operator.glb`). `--finish-existing` renouvelle la finition du tissu sur le maillage sauvegardé ;
  - `build_lot3.py` (avec `lot3_equipment.py`, `lot3_export.py`, `lot3_preview.py`) : passe qualité de l'équipement porté et du tissu des corps, sculptés puis cuits sur la version de jeu (atlas 2048 `Equipement` et `Uniforme`). Part de `build/blender/operator.blend` et exporte dans `build/blender/lot3/` ; `--sources`, `--reuse-cloth` ;
  - `build_lot4.py` (avec `lot4_costumes.py`, `lot4_faces.py`, `lot4_portrait_mesh.py`, `lot4_tailoring.py`, `lot4_surfaces.py`, `lot4_preview.py`) : les six personnages (tenues `Gear_<id>`, têtes `Head_<id>` et `Head_recrue_m/f`, atlas de visages `Tetes_albedo`, corps coupés au col). Part de `build/blender/lot3/operator.blend` et exporte dans `build/blender/lot4/` ; `--reuse-atlas`. Catalogue des maillages : `build/codex/operators.json` ; vérification contre l'opérateur précédent : `build/codex/lot4_verify.py` ;
  - `build_weapons.py` (avec `gunkit.py`) : les 7 armes, douilles et cartouches (`w_<id>.glb`, `fx_casing.glb`, `fx_shell.glb`), textures cuites sur GPU (Cycles) et planches `build/blender/gun_<id>.png` ; options `--no-bake`, `--no-export`, `--no-preview` ;
  - `build_fp.py` : bras en vue subjective et leurs animations par arme (`fp_arms.glb`, clips `<arme>_Idle/Ads/Sprint/Draw/Reload/Melee/Throw/Fire`). `--use-exported-weapons` charge les armes déjà exportées ; `--only fa9,p9`, `--no-preview` ;
  - `build_fx.py` : flammes de bouche (`fx_muzzle_pistol/rifle/shotgun`), étincelle (`fx_spark`), éclats (`fx_debris_plaster/wood/metal`). `--muzzles-only` renouvelle les textures des flammes ;
  - `build_decor.py` : décor de la maison (baignoire, meuble-vasque, WC, plafonnier, radiateur, prise, interrupteur, cadre, rideaux, lampe de chevet).
- Répartition (décidée par l'utilisateur le 05/12/2026, rétablie le 06/12 après la reprise de Codex pendant la coupure de Claude) : **Codex** fait toute la modélisation (`tools/blender/`, `assets/breche/*.glb`, `build/blender/`, `build/codex/`), avec son brief `build/codex/BRIEF.md` et son journal `build/codex/JOURNAL.md` (à lire avant d'intégrer un modèle). **Claude** fait les scripts, le jeu, Godot (import, tests, export), la doc et les commits, et ne lance pas les scripts Blender.
- Dans `build/`, seuls les documents de Codex (`build/codex/*.md`, `.py`, `.txt`, `.json`, `.jpg`) et les planches d'aperçu `build/blender/*.png` sont suivis par git ; l'exe, les captures, les journaux, les `.blend` et les copies de Godot restent hors du dépôt.
- Export : `Godot_..._console.exe --headless --path . --export-release "Windows Desktop" build/Breche.exe` (un seul fichier, pck intégré).
- Sons : `python tools\gen_sounds.py [--force]` (Python dans `%LOCALAPPDATA%\Programs\Python\Python314\python.exe`).
- Tests ciblés : `python tools/run_tests.py destruction rappel` vérifie les impacts, la collision des brèches, les renforts, la montée et le franchissement des fenêtres.

## Architecture

- `scripts/assets.gd` (autoload `Assets`) : couches physiques et de rendu, chemins, réglages (`user://settings.cfg`), touches (codes physiques : ZQSD sur AZERTY), chargement des modèles, matériaux, armes, animations, sons.
- `scripts/data/catalog.gd` (`Catalog`) : armes, opérateurs, gadgets, noms des bots.
- `scripts/map/house.gd` (`House`) : la carte « Le Pavillon » construite par le code (pièces, murs en panneaux de ~2 m, trappes, escalier, toits, mobilier Poly Haven et décor propre (`_wall_decor` : radiateurs, prises, interrupteurs, cadres, rideaux ; les objets accrochés tombent quand leur mur est détruit), sites de bombes, apparitions, caméras), navigation (navmesh + liens pour fenêtres, trous et trappes).
- `scripts/map/destructible.gd` (`Destructible`) conserve les cellules de collision et leurs dégâts pour les murs, trappes et barricades. `scripts/map/wall_skin.gd` reconstruit la surface autour des impacts traversants et des découpes : un contour fin et irrégulier (marching squares, 4 échantillons par côté de cellule, bruit fixe par mur), seulement sur les cellules proches d'une cassure ; la grille de 25 cm reste celle des collisions, des dégâts et de la navigation. La tranche montre ses couches cassées à des profondeurs différentes (enduit et plaque, rangs de briques, tôle de renfort tordue), les murs intérieurs ont des montants en bois (entiers dans un petit trou, cassés dans une brèche) et la peinture s'écaille autour des trous (`COLOR.r` dans `wall.gdshader`). Des débris sans physique restent au sol et sur les bords (36 au plus par mur, `Effects.shard`). Les bords exposent les couches de plâtre, bois, maçonnerie ou acier. Les morceaux isolés des parois fragiles tombent. Les brèches assez larges au sol alimentent les liens de navigation.
- Rappel en attaque au pied de certaines fenêtres d'étage, face à la façade. Espace accroche la corde, avancer et reculer changent la hauteur, les déplacements latéraux ajustent la position, Espace franchit une fenêtre dégagée et F lâche la corde. Une barricade intacte bloque le franchissement.
- `scripts/actors/` : `Combatant` (vie, armes, gadgets, hitboxes tête/corps, tirs qui traversent les murs fragiles), `Player` (vue subjective, bras animés `fp_arms.glb` en SubViewport avec AnimationTree, arme sur l'os `weapon`, chargeur et culasse sur `gun_mag` / `gun_action`, douilles, lunette, interactions maintenues, drone, caméras, spectateur), `Bot` (IA : vision, réaction selon la difficulté, chemins, brèche, pose, renforts, barricades, gadgets, tir sur drones), `CharacterVisual` (opérateur `operator.glb` en tenue : `build(op_id, ...)` garde le corps, la tête `Head_<look>` et l'équipement `Gear_<look>` de l'opérateur selon les champs `look` et `body` du catalogue, ou l'équipement commun `Gear` si le modèle n'en a pas ; le tirage `female` ne sert qu'à la recrue ; arme sur la main, AnimationTree), `Weapon`.
- `tools/blender/build_models.py` : modèles propres (1 unité = 1 m, Z vers le haut, avant vers +Y Blender = -Z Godot). Les matériaux `Tint_Main` / `Tint_Accent` / `Tint_Suit` sont recolorés dans Godot (`Assets.tint`) : la carte de couleur cuite reste sous la teinte si la zone qu'elle couvre est grise neutre (lignes `TINT` du test `models`), sinon elle est retirée ; `Assets.model(id)` instancie `assets/breche/<id>.glb`.
- Armes : repère du poing sur la poignée, canon vers +Y Blender (-Z Godot). Vides `Muzzle_<id>`, `Sight_<id>` (sur la ligne de visée), `Eject_<id>` ; pièces mobiles sous `Mag_<id>` et `Action_<id>`. Un matériau cuit `W_Gun_<id>` par arme ; `W_Lens` devient du verre transparent dans `Assets.gun()`. Os vers arme : `BONE_TO_GUN` (Player, CharacterVisual).
- `scripts/effects.gd` (`Effects`) gère les flammes et les éclairs de bouche par type d'arme, les douilles, les impacts persistants, la poussière de brèche et les éclats de plâtre, de bois ou de métal.
- `scripts/gadgets/gadgets.gd` (`Gadgets`) : charge de brèche, lance thermique, balise sonar, grenades (frag, impact), bouclier, barbelés, fil d'alarme, drones, caméras de sécurité.
- `scripts/match.gd` (`Match`) : manches (sélection, préparation 45 s, action 180 s, désamorceur 45 s), changement de camp après la 3e manche, premier à 4, renforts (10, +4 avec Rempart), désamorceur porté/lâché/récupéré, repérage, renseignement des caméras, défenseurs repérés dehors.
- `scripts/ui/hud.gd` (`Hud`) et `scripts/main.gd` (menus, sélection d'opérateur, pause, options, fin de match).

## État et suite

- Fait : boucle complète solo contre bots, 6 opérateurs, 7 armes, 8 gadgets + drones + caméras, destruction, renforts, barricades, HUD, menus, sons générés. Tous les modèles du jeu (opérateur et ses animations, armes texturées, bras en vue subjective animés par arme, gadgets, douilles, effets, décor de la maison) sont faits dans Blender par script.
- Prochaine grande étape prévue : multijoueur en ligne.
- Dépôt GitHub public `drshenanigansyt-hash/Breche` (remote `origin`, branche `main`) : pousser après chaque commit (décision de l'utilisateur, 06/12/2026). Une fois le dépôt indexé par Graphify, passer par Graphify pour les questions sur le code (économie de tokens).
