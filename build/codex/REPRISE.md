# Reprise : Codex prend tout le projet

Claude n'a plus de quota. Il tenait deux sessions : la session principale (scripts et jeu) et celle qui te pilotait. **Tu reprends tout** : la modélisation (`build/codex/BRIEF.md`, à poursuivre) **et** le jeu.

Les interdits du brief sont levés : tu peux maintenant toucher à `scripts/`, `tests/`, `CLAUDE.md` et `CREDITS.md`, lancer Godot et faire des commits. Le reste du brief reste valable : contrat avec le jeu, Blender uniquement en arrière-plan, contenu original.

L'utilisateur ne veut revenir ni à un jeu qui plante ni à un jeu inachevé. Réponds-lui en français.

## 1. Faire le point avant de toucher à quoi que ce soit

1. Lis `CLAUDE.md` : c'est la mémoire du projet (règles, conventions, commandes, architecture).
2. Lance `git status` et `git diff`. Rien n'est commité depuis `a65003d` : tout le travail récent de Claude est dans le dossier, sans commit. Repère ce qu'il avait commencé :
   - la réécriture de la vue subjective dans `scripts/actors/player.gd` avec `fp_arms.glb` ;
   - des changements dans `assets.gd`, `effects.gd`, `gadgets.gd`, `hud.gd`, `combatant.gd`, `character_visual.gd`, `catalog.gd` et `tests/runner.gd`.
3. Importe, puis lance chaque mode de test pour voir l'état réel (commandes dans `CLAUDE.md`). Godot : `C:\Users\Luffy\Godot\Godot_v4.7.2-stable_win64_console.exe`.
4. Note ce que tu trouves dans `build/codex/JOURNAL.md`, dans une section « Reprise ».

## 2. Règles à garder (détail dans `CLAUDE.md`)

- **Langues :** français à l'utilisateur et dans les docs ; code, noms et commentaires en anglais ; les textes du jeu sont en français, écrits dans le code.
- **Code :** indentation par tabulations. Évite `:=` quand la valeur est un Variant (élément de const, accès de dictionnaire) : type explicitement.
- **Cache des classes :** après l'ajout d'un `class_name`, relance `--headless --path . --import`.
- **Tests :** ils passent par `res://tests/runner.tscn -- <mode>`. Chaque mode doit se fermer tout seul, aucun test ne doit rester bloqué.
- **Contenu :** jeu original, assets CC0 seulement, crédités dans `CREDITS.md`. Aucun téléchargement sans l'accord explicite de l'utilisateur.

## 3. Ce qui restait à faire côté jeu

Cette liste date du 05/12 vers 17 h. Claude a pu avancer depuis : vérifie dans le code.

D'après la session principale, à 17 h 05, ces points sont déjà faits :
- la vue subjective (point 3) : `player.gd` charge `fp_arms.glb` avec un AnimationTree, l'arme est sur l'os `weapon` avec `BONE_TO_GUN`, `Mag_<id>` et `Action_<id>` sont sur `gun_mag` et `gun_action`, et les douilles partent d'`Eject_<id>` ;
- le verre des lunettes (point 2) ;
- un mode de test `fps`, qui couvre les 7 armes.

Il lui restait à importer les GLB de Codex de 16 h 58 à 17 h 05, à les vérifier en jeu et à faire un commit.

L'utilisateur peut être en train de jouer : aucune fenêtre ne doit passer au premier plan. Lance les tests en `--headless`.

1. **Import Godot** des nouveaux `.glb` : armes, bras, douilles et tes nouveaux modèles.
2. **`Assets.gun()`** : remplacer les matériaux `W_Lens` par un verre transparent (`StandardMaterial3D`).
3. **Vue subjective** (`player.gd`) avec `fp_arms.glb`.
   - Nœuds : `fp_arms/FPArmature/Skeleton3D/Arms` et un `AnimationPlayer`.
   - Animations : `<wid>_<Clip>`, avec les clips Idle, Ads, Sprint, Draw, Melee, Throw et Reload, plus Fire pour cal12, v762, p9 et m44. Elles sont toutes importées sans boucle : active la boucle d'Idle, Ads et Sprint dans le code.
   - `AnimationTree` construit en code :
     - Idle et Ads mélangés par `ads` (Blend2) ;
     - Sprint en Blend2 ;
     - un OneShot avec TimeScale pour Fire, Reload, Draw, Melee et Throw, l'animation étant choisie à chaque demande.
   - Arme : sur l'os de l'arme (`BoneAttachment3D`), avec `BONE_TO_GUN = Basis(Vector3(1,0,0), Vector3(0,0,1), Vector3(0,-1,0))`. `Mag_<id>` et `Action_<id>` suivent de la même façon les os `gun_mag` et `gun_action`.
   - Garder le recul, le balancement et le sway procéduraux. La caméra de la vue subjective a un FOV vertical de 64°.
   - Lunette de la V762 en visée complète.
   - Douilles (`fx_casing`, `fx_shell`) éjectées depuis le repère Eject de l'arme.
   - Lancer de gadget, avec la grenade sur l'os `held_l` si possible.
   - L'ancien code lisait `vm_gun.get_meta("height")`, qui n'existe plus : à retirer s'il en reste.
4. **3e personne** : vérifier les nouvelles armes sur l'opérateur (mode `models`).
5. **Effets** (`scripts/effects.gd`) :
   - branche tes `fx_muzzle_*`, `fx_debris_*` et `fx_spark` ;
   - impacts, étincelles, poussière, explosions, brèche, étincelles de la lance thermique, onde de la balise sonar.
6. **Décor** (`scripts/map/house.gd`) : remplace les boîtes de la salle de bain et les plafonniers par tes `bathtub`, `sink_vanity`, `toilet` et `ceiling_light` (`Assets.model`).
7. **Nettoyage** :
   - supprime les anciens dossiers Quaternius (`chars`, `anim`, `guns`) et `uniform.gdshader` (+ `.uid`), seulement quand un grep montre que plus rien ne les référence ;
   - supprime `tests/_probe.*` ;
   - mets à jour `CREDITS.md` et `CLAUDE.md` : chaîne gunkit, commandes Blender, état du projet.
8. **Vérification** :
   - tous les modes de test (`map`, `match`, `play`, `play_def`, `menu`, `nav`, `models`) passent sans erreur ni nouvel avertissement dans la console ;
   - regarde les captures dans `build/screens/` ;
   - exporte l'exe (commande dans `CLAUDE.md`) et vérifie qu'il démarre.
9. **Commit** en français une fois que tout passe. Pas de push : le dépôt GitHub n'existe pas encore.

## 4. Si Claude revient

L'utilisateur te le dira. Reviens alors à la répartition du brief, la modélisation seulement. Note dans le journal tout ce que tu as changé dans `scripts/` et `tests/`, pour que Claude reprenne.
