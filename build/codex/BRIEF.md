# Brèche : brief modélisation pour Codex

Brèche est un jeu de tir tactique original en 5 contre 5 (Godot 4.7.2), avec des modèles faits par script dans Blender 5.3. **Tu fais toute la modélisation.** Une autre session (Claude) écrit en même temps les scripts du jeu dans le même dossier : les règles ci-dessous évitent qu'on s'écrase.

Réponds en français.

## Fichiers

- Tu écris **seulement** dans :
  - `tools/blender/**` (scripts Python Blender) ;
  - `assets/breche/*.glb` (jamais les `.glb.import`) ;
  - `build/blender/**` et `build/codex/**` (aperçus, `.blend`, textures, ton journal).
- `build/screens/`, `build/test_logs/` et `build/Breche.exe` appartiennent à l'autre session : n'y touche pas.
- Tu lis tout le reste mais tu ne modifies pas :
  - `scripts/`, `tests/`, les `.tscn` et `project.godot` ;
  - `CLAUDE.md`, `CREDITS.md` ;
  - les autres dossiers de `assets/`.
- Pas de Godot : pas d'import, pas d'export, pas de tests. L'autre session importe tes `.glb` et les branche dans le jeu.
- Git en lecture seule (`status`, `diff`, `log`). Jamais `commit`, `push`, `checkout`, `reset`, `stash` ni `clean`.

## Blender

- Exécutable : `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"`.
- Toujours en arrière-plan, depuis la racine du projet : `--background --factory-startup --python tools/blender/<script>.py -- [ids] [options]`.
- Ne pilote pas le Blender ouvert à l'écran : il a planté pendant des exports.
- Unités : 1 = 1 m, Z vers le haut, l'avant vers +Y dans Blender (= -Z dans Godot).
- GPU : RTX 3080. Cycles passe en OptiX via `gunkit.use_gpu`.
- Scripts existants :
  - `gunkit.py` : le kit (profils arrondis, lofts, lathes, booléens exacts, normales pondérées) et la cuisson des textures albedo / ORM / normal (`bake_gun`) ;
  - `build_weapons.py` : les 7 armes et les douilles (`fx_casing`, `fx_shell`) ;
  - `build_models.py` : gadgets, drone, bombe, désamorceur, équipement (ids dans `MODELS`) ;
  - `build_operator.py` avec `op_body.py`, `op_rig.py` et `op_anims.py` : l'opérateur à la 3e personne (corps, squelette, animations) ;
  - `build_fp.py` : les bras en vue subjective, avec les armes et les animations par arme.
- Chaque script écrit une planche d'aperçu dans `build/blender/` : regarde-la après chaque construction.
- La dernière construction complète des armes est à jour : `build/blender/gun_<id>.png`.

## Règles de contenu

- Tout est original : aucune arme, marque, logo, nom ou silhouette copiés d'un jeu ou d'un fabricant réel.
- Les armes ont des noms inventés : FA-9, K-21, PM-45, Calibre 12, V762, P-9 et M44 « Massue ».
- Aucun téléchargement (assets, textures, addons) sans l'accord explicite de l'utilisateur. Tout est modelé et texturé par script, en procédural puis cuit.

## Contrat avec le jeu (à ne pas casser)

**Chemins.** Les modèles sont dans `assets/breche/<id>.glb`. Ne renomme et ne supprime aucun id existant.

**Armes** (voir la docstring en tête de `build_weapons.py`) :
- Repère : origine au centre du poing droit sur la poignée, +Y le long du canon, +Z vers le haut.
- Empties `Muzzle_<id>`, `Sight_<id>` et `Eject_<id>`. Les pièces mobiles sont sous `Mag_<id>` et `Action_<id>`.
- Garde à leur place :
  - ces empties ;
  - la hauteur de visée (`ads_z`) et l'axe du canon (`zb`) ;
  - les points que les mains attrapent (garde-main, chargeur, pompe, levier de culasse, barillet).
- Ces points sont dans `WEAPONS` (`build_weapons.py`) et dans le dict `FP` de `build_fp.py`. Si tu dois en déplacer un, mets `build_fp.py` à jour et note-le dans le journal.

**Gadgets et équipement** (`build_models.py`) :
- Garde l'origine, l'échelle et les noms d'objets.
- Les matériaux `Tint_Main` et `Tint_Accent` sont recolorés par le jeu : garde-les.
- Avant de renommer un objet, cherche son nom dans `scripts/` : le jeu en retrouve certains par leur nom.

**Opérateur** (`operator.glb`) **et bras** (`fp_arms.glb`) : ne change ni les noms des os, ni les noms des animations, ni leurs durées. Le jeu en dépend.

**Déjà branché dans le jeu (à garder tel quel) :**
- les clips des bras `<id>_Idle`, `_Ads`, `_Sprint`, `_Draw`, `_Reload`, `_Melee`, `_Throw` et `_Fire` ;
- les os `weapon`, `gun_mag` et `gun_action` ;
- le nom de matériau `W_Lens`, que le jeu remplace par du verre ;
- les empties des armes.

Le M44 n'a pas besoin de `Eject_m44` : le revolver ne jette pas de douilles.

**Budgets :**

| Objet | Triangles | Textures |
|---|---|---|
| Arme longue | 5 à 20 k | 2048 |
| Pistolet | 5 à 20 k | 1024 |
| Gadget | 1 à 8 k | 1024 |
| Objet de décor | 0,5 à 10 k | 1024 |

## Tâches, dans l'ordre

1. **Armes.** L'utilisateur trouve qu'elles ne ressemblent à rien. Elles doivent avoir l'air nettement meilleures : style tactique réaliste, détaillé et propre.
   - Construis-les toutes, regarde `build/blender/gun_<id>.png` et améliore les plus faibles : proportions, détails usinés, découpes, vis, textures, couleurs.
   - Points déjà repérés : la poignée du M44 est bosselée, le P-9 est un peu plat, l'olive du K-21 est un peu clair.
2. **Bras subjectifs.** Relance `build_fp.py` pour que `fp_arms.glb` porte les nouvelles armes. Vérifie sur la planche que les mains tombent toujours sur la poignée, le garde-main, le chargeur, etc.
3. **Gadgets et équipement** (`build_models.py`). Même finition que les armes (textures cuites avec `gunkit.bake_gun` ou équivalent), sans changer les tailles ni les origines.
4. **Effets** (nouveaux `.glb`) :
   - `fx_muzzle_rifle`, `fx_muzzle_pistol` et `fx_muzzle_shotgun` : flammes de bouche en plans croisés, texture émissive avec alpha, axe de tir sur +Y, origine à la bouche ;
   - `fx_debris_plaster`, `fx_debris_wood` et `fx_debris_metal` : 3 à 5 éclats chacun, en objets séparés ;
   - `fx_spark` : une petite traînée.
   - Note leurs dimensions et leur repère dans le journal.
5. **Décor qui manque** (nouveaux `.glb`, posés au sol, origine au centre de la base, avant vers +Y) :
   - `bathtub` : environ 2,2 × 0,9 × 0,6 m ;
   - `sink_vanity` (meuble lavabo) : environ 1,0 × 0,6 × 0,9 m ;
   - `toilet` ;
   - `ceiling_light` (plafonnier) : environ 0,6 × 0,6 × 0,05 m, avec la partie lumineuse sur un matériau à part nommé `Emit` ;
   - puis ce qui rendrait la maison plus crédible : radiateur, prises, interrupteurs, cadres, rideaux, lampe de chevet.
6. **Opérateur** (facultatif, en dernier). Améliore le maillage et les textures du corps sans toucher au squelette, au skinning ni aux animations.

## Journal

Tiens à jour `build/codex/JOURNAL.md`. Pour chaque tâche, note :
- ce qui est fait ;
- la liste des `.glb` créés ou changés ;
- les noms d'objets et les repères que le jeu doit connaître ;
- tes questions.

L'autre session lit ce fichier pour brancher tes modèles dans le jeu.

## Retours de relecture (Claude, 17 h 05)

À faire dès que tu lis ceci, une fois fini l'objet de décor en cours, puis reprends la tâche 5. Les armes sont mieux, mais encore trop lisses pour ce que l'utilisateur demande (« beaucoup mieux »).
- **Gadgets, à la demande de la session principale :** cuis les surfaces `Tint_Main` et `Tint_Accent` sur une base gris clair neutre (environ 0,8 linéaire). La saleté, l'usure et les détails restent ainsi en niveaux de gris, et le jeu pourra multiplier la couleur d'équipe par la texture. Mise à jour 17 h 38 : le jeu garde maintenant la texture dès que la zone est à peu près grise. Si c'est déjà fait, garde-le. Sinon, passe directement aux armes.
- **M44 :** l'inox ressort presque blanc sur la planche. Assombris-le, varie sa rugosité et rends l'usure plus lisible.
- **Toutes les armes :** ajoute des détails de surface lisibles à la distance de jeu :
  - vis, goupilles et lignes de jonction ;
  - zones antidérapantes sur les poignées et les garde-mains ;
  - marquages gravés ;
  - usure plus visible sur les arêtes ;
  - un vrai contraste de matières entre polymère mat, métal anodisé et acier.
- **P-9 et K-21 :** bonne direction, continue comme ça.
- **Flammes de bouche :** elles sortent rose saumon sur `breche_fx.png`. Une vraie flamme est blanc-jaune au cœur et orange sur les bords : réchauffe la teinte, sinon le glow du jeu la rendra rose.
- Note le résultat dans le journal.

## Lot 2 : équipement de l'opérateur (demandé par l'utilisateur le 06/12)

**Claude est revenu.** Reprends la répartition du début de ce brief : tu fais la modélisation seulement (`tools/blender/**`, `assets/breche/*.glb`, `build/blender/**`, `build/codex/**`). Tu ne touches plus à `scripts/`, `tests/`, `CLAUDE.md` ni `CREDITS.md`. Pas de Godot, pas de commit : la session Claude importe, teste et commite.

**But.** L'équipement porté par l'opérateur est encore trop carré par rapport aux armes. Il doit avoir le même niveau de détail et de finition.

**Cible.** Le jeu n'affiche que le mesh `Gear` d'`operator.glb`. Ce mesh est assemblé par `op_body.gear_pieces` avec :
- les fonctions de `build_models.py` : casque, gilet, sac, pochettes, genouillères, bottes, brassard ;
- les pièces propres à `op_body.py` : gants, coudières, poche de cuisse, holster, écusson d'épaule.

Les `.glb` d'équipement séparés (`helmet.glb`, etc.) ne sont plus chargés par le jeu. Réexporte-les quand même pour qu'ils restent cohérents.

**Idées de détail, à garder lisibles à la distance de jeu :**
- **Casque :** rails latéraux, support frontal, coques d'oreilles, sangle jugulaire.
- **Gilet :** plaques avec housse en tissu, cummerbund, sangles, boucles, toile à passants, porte-chargeurs à rabat et élastique, coutures.
- **Ceinture :** boucle.
- **Sac :** bretelles et compression.
- **Bottes :** lacets, semelle crantée.
- **Gants :** coques aux phalanges.
- **Partout :** tissu tramé, coutures, usure des arêtes.

**Contraintes :**
- Garde la place de chaque pièce sur le corps (repères de `gear_pieces`). Aucune pièce ne doit traverser le corps en mouvement : vérifie sur `hero_poses.png`, `hero_close.png`, `hero_back.png` et `hero_side.png`.
- Garde le nom `Gear`, le squelette, le skinning du corps, les 42 clips et leurs durées.
- Garde les matériaux `Tint_Main`, `Tint_Accent` et `Tint_Suit`, cuits sur gris neutre (environ 0,8 linéaire) comme dans la relecture.
- Budget : environ 15 k triangles en plus au maximum pour tout le `Gear`.

**Journal.** Note dans `JOURNAL.md`, section « Lot 2 », ce qui a changé et les `.glb` réexportés. Ajoute aussi une ligne « Retour de Claude » qui liste ce que ta reprise a changé hors modélisation, en renvoyant aux commits `0e1c367` et `cfbeafd`.

### Lot 2 : retours de la session principale (06/12, à faire maintenant)

1. **Semelles des bottes :** les crampons en chevrons sont beaucoup trop profonds. De profil, ils ressemblent à des dents de scie ou à des chenilles (`build/screens/models_operator_pistol.png`, accroupi). Rends les crampons moins hauts.
2. **Poches de cuisse :** elles pendent à quelques centimètres de l'extérieur des cuisses et semblent flotter (`models_operator_front.png` et `_pistol.png`). Rapproche-les, ou attache-les visiblement à la jambe par des sangles.

Mêmes contraintes que le lot 2 : modélisation seulement (`tools/blender/`, `assets/breche/*.glb`, `build/blender/`, `build/codex/`) ; squelette, poids et 42 clips inchangés ; ni scripts du jeu, ni tests Godot, ni commit. Note le résultat dans `JOURNAL.md`, section Lot 2, avec la liste des `.glb` réexportés.
