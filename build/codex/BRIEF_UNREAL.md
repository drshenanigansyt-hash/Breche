# Brief Codex : portage de Brèche sous Unreal Engine (13/12/2026)

Demande de l'utilisateur : refaire le jeu sous Unreal Engine (dernière version), moitié du travail pour Claude, moitié pour Codex. La version Godot reste dans le dépôt et reste la référence : chaque comportement se vérifie contre `scripts/`.

## Répartition

**Claude** écrit le code C++ du jeu (`unreal/Source/Breche/`) : règles du match, personnages, armes, bots, portes, murs destructibles, gadgets, HUD provisoire. Il ne peut ni compiler ni lancer Unreal (pas de Windows ni de GPU de son côté).

**Codex** fait tout ce qui passe par l'éditeur et la machine Windows : installation, compilation et correction des erreurs de build, import des modèles et des sons, matériaux, animations, carte, éclairage, effets Niagara, interface UMG, tests en jeu, empaquetage. Codex peut corriger le C++ de Claude quand ça ne compile pas ou quand c'est faux à l'usage : il note chaque correction dans le journal pour que Claude la reprenne.

Exception à la règle habituelle : pour ce portage, Codex touche au moteur, compile et peut commiter et pousser sur `claude/focused-turing-icprbg`, avec des commits ciblés (`unreal/` et `build/codex/` seulement).

## Ce qui existe (phase 1, Claude)

`unreal/` : projet C++ `Breche`, module unique.
- `Core/BrecheSettings.h` : **le contrat entre le code et le contenu**. Chaque asset est nommé par son identifiant Godot dans *Project Settings > Game > Brèche* (sons `shot_rifle`, `step_wood`...; armes `fa9`...; modèles `door`, `smoke`...; effets `muzzle_<arme>`, `impact_<surface>`, `blood`, `burst_wood`, `dust`; trous de balle par surface). Une entrée vide = l'effet est sauté, le jeu tourne quand même. Remplir ces tables, c'est ton travail ; enregistre-les dans `Config/DefaultGame.ini`.
- `Core/BrecheGameMode` : manches (préparation 45 s, action 180 s, élimination ou temps écoulé, changement de camp après la 3e, premier à 4), apparitions sur les `PlayerStart` tagués `Attack` / `Defense`, objectifs = acteurs tagués `Objective`, sol lu dans le `PhysicalMaterial` (nom `PM_Wood` → `wood`), intérieur = un toit au-dessus.
- `Actors/BrecheCombatant` : vie, armes, zones touchées et blessures, suppression, tir qui traverse portes et murs (interface `IBrecheBulletTarget`), poupée de chiffon à la mort (asset physique de l'opérateur), arme qui tombe.
- `Actors/BrechePlayer` : vue subjective, bras `fp_arms` sur la caméra, ZQSD (AZERTY par défaut, `bAzerty`), inertie, sprint, accroupi (bascule), penché A/E, visée, recul par motif avec récupération, tremblement, portes (F). Entrées créées dans le code : pas d'asset d'entrée à faire.
- `Actors/BrecheBot` : vision, réaction par niveau, rafales, rechargement, ouïe, suppression, attaque vers l'objectif, défense autour, déplacements sur le navmesh.
- `Actors/BrecheDoor` : porte battante, origine sur les gonds au sol, vantail le long de +X, mise à l'échelle de l'embrasure (`Width`, `Height`), balles traversantes, coups, explosions.
- `UI/BrecheHUD` : HUD provisoire dessiné sur le canevas (à remplacer par UMG).
- Canaux de collision dans `Config/DefaultEngine.ini` : `Bullet`, `Hitbox`, `Barricade`, `Prop`, `Gadget`, `Sight` ; profils `BrecheHitbox`, `BrecheDoor`, `BrecheProp`.

## Phase 1 : à faire par Codex

1. **Installer** : Unreal Engine, dernière version 5.x par l'Epic Games Launcher, avec Visual Studio 2022 (charge « Développement de jeux en C++ », SDK Windows). Mettre `EngineAssociation` de `unreal/Breche.uproject` sur la version installée (Claude a mis `5.7` par défaut). Git LFS installé (`git lfs install`) : `unreal/.gitattributes` met `.uasset` et `.umap` dans LFS.
2. **Compiler** : clic droit sur `Breche.uproject` > *Generate Visual Studio project files*, puis build `BrecheEditor Win64 Development`. Corriger les erreurs (Claude n'a pas pu compiler). Chaque correction dans le journal, avec le message d'erreur.
3. **Importer** dans `/Game/Breche/` (Interchange glTF) :
   - `assets/breche/operator.glb` en `SkeletalMesh` avec ses 42 clips ; un `PhysicsAsset` dont les corps sont sur les os de `CharacterVisual.RAGDOLL` (`hips`, `spine`, `chest`, `head`, `upper_arm_*`, `forearm_*`, `thigh_*`, `shin_*`) ; un socket ou os `weapon` sur la main ; pieds à l'origine, face vers +X Unreal.
   - un Animation Blueprint `ABP_Operator` : locomotion (marche, course, accroupi, penché) à partir des clips, visée en `AimPitch` (le C++ le met à jour en degrés sur `ABrecheCombatant`), rechargement, mort. Les variables à lire sur le pion : `GetVelocity`, `bCrouching`, `Lean`, `bAiming`, `AimPitch`, `Weapon().Reloading()` (exposer en `UFUNCTION` si besoin : demande-le à Claude par le journal ou ajoute-le toi-même).
   - `fp_arms.glb` en `SkeletalMesh` + `ABP_Arms` (clips `<arme>_Idle/Ads/Sprint/Draw/Reload/Melee/Throw/Fire`), os `weapon` pour l'arme.
   - les 7 `w_<id>.glb` en `StaticMesh` avec sockets `Muzzle`, `Sight`, `Eject` (les vides `Muzzle_<id>`... du glb).
   - `door.glb` en un seul `StaticMesh` : origine sur les gonds au sol, vantail le long de +X, hauteur sur +Z (corriger la rotation à l'import si besoin), collision en boîte simple.
   - `smoke.glb`, `frag.glb` et les autres gadgets en `StaticMesh`.
   - les sons de `sounds/` en `SoundWave`, une `SoundAttenuation` par défaut avec occlusion activée (remplace les bus `Muffled` de Godot) et une réverbération par pièce (`AudioVolume`).
   - matériaux : les atlas cuits passent tels quels ; refaire `Tint_Main/Accent/Suit` en matériaux paramétrés (couleur d'équipe et d'opérateur).
4. **Carte de test** `/Game/Breche/Maps/Pavillon` (nom attendu par `DefaultEngine.ini`) : pour la phase 1, une maquette grise de la maison (plan d'après `scripts/map/house.gd` : pièces, portes, escalier), `NavMeshBoundsVolume`, 5 `PlayerStart` tagués `Attack` dehors et 5 tagués `Defense` dedans, 2 acteurs tagués `Objective` (sites de bombe), quelques `ABrecheDoor` dans les embrasures, `PhysicalMaterial` `PM_Wood`, `PM_Tile`, `PM_Concrete`, `PM_Grass` sur les sols. Éclairage Lumen, ciel `assets/polyhaven/hdri/farmland_overcast_4k.hdr` en `HDRIBackdrop` ou `SkyLight` capturé.
5. **Remplir `UBrecheSettings`** avec tout ce qui précède.
6. **Effets** Niagara minimaux : `muzzle_<arme>`, `impact_plaster/wood/tile/masonry/earth`, `blood`, `burst_wood`, `dust`. Décalques de trous de balle par surface.
7. **Test** : PIE (*Play in Editor*) puis une build `Development` empaquetée. Vérifier : on apparaît en attaquant, les bots bougent, voient, tirent, meurent en poupée de chiffon, les manches s'enchaînent, les portes s'ouvrent au F et devant les bots, une balle traverse une porte. Captures dans `build/screens/unreal/` (hors dépôt) et une planche `build/blender/ue_phase1.png`.

**Ne jamais lancer de test au premier plan ni avec du son** (l'utilisateur joue pendant ce temps) : PIE en fenêtre séparée réduite, ou `UnrealEditor-Cmd.exe ... -game -nullrhi` pour la logique, `-RenderOffscreen` pour les captures, `-nosound`.

## Phases suivantes (pour mémoire)

- **Phase 2 (Claude)** : la carte construite par le code comme dans `house.gd` (ou par Codex à la main si c'est plus simple : à décider ensemble dans le journal), murs destructibles (`destructible.gd`, `wall_skin.gd` : grille de cellules de 25 cm, maillage dynamique `UDynamicMeshComponent` / Geometry Script), renforts, barricades, désamorceur, sites de bombe.
- **Phase 2 (Codex)** : décor de la maison (meubles Poly Haven, décor Blender), matériaux des murs (papier peint, carrelage : `wall.gdshader`), saleté, poussière, post-traitement (vignettage, grain, profondeur de champ en visée).
- **Phase 3 (Claude)** : gadgets (charge, lance, sonar, grenades, fumigène, bouclier, barbelés, fil), drones, caméras, bots qui brèchent et posent.
- **Phase 3 (Codex)** : menus UMG (accueil, sélection d'opérateur → `ABrecheGameMode::ChooseOperator`, options, pause, fin de match), HUD UMG complet, modèles des gadgets dans le jeu, empaquetage `Shipping`.

## Livraison phase 1

- Section « Unreal phase 1 » dans `build/codex/JOURNAL.md` : version d'Unreal installée, chaque erreur de compilation et sa correction, chemins des assets, ce qui marche et ce qui ne marche pas en jeu, une ligne « Retour de Claude » vide.
- Commit et push sur `claude/focused-turing-icprbg` : `unreal/` (sans `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`) et `build/codex/`.
- Attention au quota Git LFS de GitHub (1 Go gratuit) : n'importer que ce qui sert, textures en 2048 sauf l'opérateur ; signaler la taille de `unreal/Content/` dans le journal.
