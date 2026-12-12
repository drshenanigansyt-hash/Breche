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

---

## Lot 3 : passe qualité de l'équipement (06/12)

L'équipement de l'opérateur reste en retrait des armes et du drone de démonstration (`build/blender/breche_drone_hd.png`) : gilet, poches et sac ont encore l'air de boîtes, et la combinaison ressemble à du plastique. **Ce rendu du drone est la barre de qualité.** Tu n'es plus tenu de décorer les formes de `gear_pieces` : tu peux les reconstruire.

### Méthode attendue
1. **Haute définition puis cuisson.** Modélise une version détaillée de chaque pièce :
   - coutures, surpiqûres, sangles et bandes d'attache tissées ;
   - rembourrages, plis du tissu, bords roulés, boucles et attaches.
   Utilise subdivision, sculpture, déplacement ou nœuds de géométrie. Cuis ensuite cette version sur la version de jeu avec une cage :
   - normale ;
   - occlusion dans l'ORM ;
   - usure par courbure dans l'albédo, en gris neutre pour les zones Tint.
2. **Silhouettes de tissu.** Des poches aux coins arrondis et gonflés, des rabats qui débordent, un gilet qui épouse le torse, des bretelles rembourrées. Plus aucun pavé à arêtes vives sur les pièces en tissu.
3. **Design original** : un équipement tactique crédible, sans reprendre celui d'un jeu existant, ni logo ni marque.

### Priorités, dans l'ordre
1. Gilet porte-plaques et poches de poitrine.
2. Sac à dos.
3. Ceinture, poche de cuisse et étui.
4. Tissu de la combinaison (`Body_M`, `Body_F`) :
   - coutures, plis aux articulations et trame, cuits en normale et ORM ;
   - un dépliage UV est permis ;
   - positions des sommets et poids inchangés.
5. Casque, gants, genouillères et bottes.

### À garder tel quel
- Le squelette : les 22 os, leurs noms, la pose de repos et les matrices de liaison.
- Les 42 clips.
- Les noms des nœuds `Gear`, `Body_M` et `Body_F`.
- La géométrie et les poids des deux corps.
- Les attaches de chaque pièce à ses os, selon les repères et les règles de pondération de `gear_pieces`. Une nouvelle géométrie reçoit des poids qui suivent ces règles.
- Les noms des matériaux. Albédo des zones `Tint_Main`, `Tint_Accent` et `Tint_Suit` en gris neutre, chroma ≤ 0,06 : le jeu le teinte (lignes `TINT` du test `models`).
- `fp_arms.glb` : pas dans ce lot.

### Budgets
- `Gear` : 35 000 triangles au plus, contre 19 188 aujourd'hui.
- Atlas : jusqu'à 4096 px si la normale l'exige.
- `operator.glb` : 35 Mo au plus, contre 21,8 Mo aujourd'hui.
- Les GLB d'équipement séparés (`helmet.glb`, `vest.glb`…) ne sont plus chargés par le jeu. Les réexporter est facultatif.

### Aperçus aux couleurs du jeu
Teins les rendus comme le fait `Assets.tint` : la carte grise est mise à l'échelle pour que sa moyenne égale la couleur.
- `Tint_Suit` porte la couleur du camp :
  - attaque : (0,45, 0,42, 0,32) ;
  - défense : (0,2, 0,25, 0,34).
- `Tint_Main` : la couleur du camp assombrie de 45 %.
- `Tint_Accent` : la couleur de l'opérateur, par exemple (0,95, 0,45, 0,1) ou (0,2, 0,8, 0,95).
- Rugosité : 0,8 pour Main, 0,6 pour Accent, 0,9 pour Suit.

La planche `build/blender/lot3_before_after.png` montre :
- l'avant et l'après, de face, de dos et de profil ;
- les poses sprint, accroupi, à genou et visée ;
- des gros plans du gilet, du sac et de la ceinture.

### Vérification et journal
- Compare avec la révision `e9582e0`, comme `lot2_fit_verify.py` : os, matrices de liaison, positions et poids des corps, et 42 clips identiques.
- Compte les triangles de chaque partie et mesure la chroma des zones Tint.
- Vérifie qu'aucune pièce ne traverse le corps dans les poses.
- Section « Lot 3 » du journal :
  - ce qui a changé ;
  - les chiffres ;
  - les images ;
  - la liste des GLB réexportés ;
  - une ligne « Retour de Claude » vide.
- Ni scripts du jeu, ni tests, ni Godot, ni commit, ni push.

---

## Lot 4 : six personnages distincts, visages, panneau de couleur (06/12)

Demande de l'utilisateur : un panneau de couleur d'opérateur plus grand sur le gilet, des visages et des opérateurs qui soient de vrais personnages différents. Tous les personnages sont **originaux** : aucun visage de personne réelle, aucun personnage, tenue ou logo d'un jeu existant.

### Les personnages
Ce sont des pistes, garde l'esprit. Les identifiants sont ceux de `scripts/data/catalog.gd`.

| id | camp | couleur | corps | rôle et silhouette |
|---|---|---|---|---|
| `torche` | attaque | orange | M | Spécialiste de l'ouverture lourde à la lance thermique. Écran facial de soudeur relevé sur le casque, manchettes et tablier en cuir épais, gros gants, réservoir compact sur le dos. Visage marqué, la quarantaine, barbe courte. |
| `radar` | attaque | cyan | F | Éclaireuse rapide (armure 1, vitesse 3). Équipement léger : harnais de poitrine sans plaques, casque léger ou casquette avec casque audio et micro, petit sac de transmission à antenne souple. Visage jeune, cheveux attachés. |
| `rempart` | défense | jaune | M | Ingénieur blindé (armure 3, vitesse 1). Le plus massif : épaulières, col et protège-bas-ventre, plaques épaisses, casque lourd à visière, ceinture à outils. Visage large, plus âgé, moustache, cheveux ras. |
| `grelot` | défense | rouge | F | Piégeuse aux fils d'alarme. Équipement moyen, bobines de fil et petites clochettes à la ceinture, bonnet ou capuche courte au lieu du casque, pinces et outils fins. Visage trentaine, tresse. |
| `recrue` | les deux | gris | M ou F | Le kit standard actuel (lot 3), sert aux deux camps. Deux visages, `Head_recrue_m` et `Head_recrue_f`, avec le même équipement. |

Chacun doit se reconnaître à sa silhouette seule, en ombre chinoise, à 15 m.

### Panneau de couleur
Chaque opérateur porte une zone `Tint_Accent` bien visible :
- sur la poitrine, de 20 × 15 cm environ, ou l'équivalent sur le casque et les épaules ;
- plus le brassard.
Vérifie qu'on le lit à 15 m (comme `lecture.png`).

### Contrat avec le jeu, dans `operator.glb`
- **Inchangés :**
  - le squelette : 22 os, noms, pose de repos, matrices de liaison ;
  - les 42 clips ;
  - les nœuds `Body_M` et `Body_F` : leur géométrie et leurs poids, sauf la tête.
- **Tête des corps :** tu peux retirer la tête mannequin des deux corps, au-dessus du col. Le cou, le col et tout le reste gardent leurs sommets et leurs poids.
- **Nouveaux maillages, tous liés au même `Skeleton3D` :**
  - `Gear_<id>` pour `torche`, `radar`, `rempart`, `grelot` et `recrue` ;
  - `Head_<id>` pour `torche`, `radar`, `rempart` et `grelot`, plus `Head_recrue_m` et `Head_recrue_f`.
  - La tête, avec cheveux et coiffe portée, suit les os de la tête et du cou. Le couvre-chef peut aller dans `Gear_<id>`.
- **Le maillage `Gear` d'aujourd'hui disparaît :** il devient `Gear_recrue`, avec le grand panneau.
- **Matériaux :**
  - `Tint_Main`, `Tint_Accent` et `Tint_Suit` gardent leurs noms et un albédo gris neutre, chroma ≤ 0,06 ;
  - peau, cheveux, yeux et cuir ont leurs propres matériaux, non teintés, par exemple `Skin_<id>` et `Hair_<id>`.
- **Fiche pour le jeu :** écris `build/codex/operators.json`. Pour chaque id, donne :
  - le corps (`M` ou `F` ; pour `recrue`, les deux) ;
  - les noms des maillages ;
  - une description d'une phrase.

### Budgets
- Par opérateur : `Gear_<id>` ≤ 35 000 triangles, `Head_<id>` ≤ 8 000 avec les cheveux.
- Partage les textures : un atlas commun pour les pièces communes (poches, boucles, sangles), un atlas des têtes.
- `operator.glb` reste sous 45 Mo (GitHub avertit au-delà de 50).

### Ordre de travail et livraison
0. Le lot 3 est commité (`dcdb483`), et `assets/breche/operator.glb` est libre. Garde les noms d'images du lot 3, `Equipement_*` et `Uniforme_*`, et nomme les nouvelles images dans le même esprit, par exemple `Tetes_*`.
1. Travaille dans `build/blender/lot4/` et exporte d'abord ton GLB là.
2. **Ne remplace `assets/breche/operator.glb` qu'à la fin, après toutes les vérifications.** Juste avant, lance `git status --porcelain assets/breche/operator.glb`. S'il n'est pas vide, la session principale n'a pas encore commité le lot 3 : attends en vérifiant toutes les minutes, 40 min au plus. Si ça ne se libère pas, laisse le GLB dans `build/blender/lot4/` et note-le dans le journal.
3. Planches aux couleurs du jeu (voir le lot 3 pour la teinte) :
   - `build/blender/lot4_lineup.png` : les six, de face et de dos ;
   - `build/blender/lot4_faces.png` : les six visages en gros plan, casque porté et tête nue si possible ;
   - `build/blender/lot4_silhouettes.png` : les ombres chinoises.
4. Vérifie :
   - squelette, clips, corps (hors tête) et poids, comparés à `e9582e0` ;
   - triangles par maillage ;
   - chroma des zones Tint ;
   - aucune traversée en sprint, accroupi, à genou et en visée, pour chaque opérateur.
5. Section « Lot 4 » du journal :
   - ce qui a changé ;
   - les chiffres ;
   - les images ;
   - le GLB livré, et où il se trouve ;
   - une ligne « Retour de Claude » vide.
6. Ni scripts du jeu, ni Godot, ni commit, ni push.

---

## Lot 5 : opérateurs et armes plus réalistes, fumigène, porte (12/12)

Demande de l'utilisateur : des opérateurs et des armes qui aient l'air plus réels. Le jeu a reçu entre-temps une passe de réalisme (rendu AgX, ciel 4K, reflets, profondeur de champ en visée, poupées de chiffon à la mort) : les modèles sont maintenant ce qui fait le plus « jeu vidéo » à l'écran.

### 1. Visages et têtes (priorité)
Les points laissés ouverts à la fin du lot 4 :
- les six visages partent de la même base et gardent un air de mannequin : proportions, nez, bouche, oreilles et rides différents pour chacun, asymétrie légère, pores et grain de peau cuits dans la normale et la rugosité, une peau moins uniforme (rougeurs, cernes, barbe naissante pour les hommes) ;
- yeux : globe, iris et reflet humide (matériau à part, rugosité basse), paupières qui couvrent le haut de l'iris ;
- la coiffure courte est la même pour tous tête nue : une coupe par personnage ;
- la recrue F se lit encore comme un homme : traits, coiffure et silhouette du visage à reprendre ;
- le cou est un tube gris au bord du col dentelé : un cou en peau avec la pomme d'Adam pour les hommes, raccordé proprement sous le col.

### 2. Tissu et équipement
- Combinaison : plis plus marqués aux coudes, genoux et hanches, coutures visibles, usure et salissure aux genoux, aux coudes et aux poignets (en gris neutre dans les zones Tint).
- Équipement : usure des bords, poussière, éraflures sur les plaques et le casque, boucles métalliques qui accrochent la lumière.

### 3. Armes
Les sept armes et `fp_arms.glb` :
- usure aux arêtes (métal nu qui apparaît sous la peinture ou le bronzage), traces de manipulation sur les poignées, poussière dans les creux, rugosité variée par pièce (métal usiné, polymère, caoutchouc) ;
- vis, goupilles, rainures et marquages gravés **inventés** (aucune marque ni modèle réel) ;
- bras en vue subjective : gants avec coutures et plis aux articulations, manches avec du volume, poignets non tubulaires.

### 4. Deux nouveaux modèles
- `smoke.glb` : la grenade fumigène (le jeu prend aujourd'hui `frag` allongé et peint en gris-vert). Cylindre avec levier et goupille, bande de couleur, inscriptions inventées. Même repère que `frag`.
- `door.glb` : une porte intérieure à panneaux, peinte en blanc cassé, avec poignées des deux côtés. Origine sur l'axe des gonds en bas, vantail le long de +X, épaisseur centrée sur Y = 0 (Z vers le haut). Largeur 0,9 m, hauteur 2,0 m : le jeu la met à l'échelle de chaque embrasure (de 1,06 à 1,46 m de large, 2,18 m de haut). Un seul matériau cuit `Door_Wood` et un `Door_Metal` pour les poignées.

### À garder tel quel
- Tout le contrat des lots 3 et 4 : squelette (22 os, noms, pose de repos, matrices de liaison), 42 clips, noms des maillages et des matériaux, chroma des zones Tint ≤ 0,06.
- **Les noms des os comptent plus que jamais :** les poupées de chiffon (`CharacterVisual.RAGDOLL`) s'accrochent à `hips`, `spine`, `chest`, `head`, `upper_arm_*`, `forearm_*`, `thigh_*` et `shin_*`.
- Armes : empties, `ads_z`, axe du canon et points de prise inchangés (voir plus haut).

### Budgets
- `operator.glb` reste sous 48 Mo. Têtes ≤ 10 000 triangles avec cheveux et yeux.
- Armes : 20 % de triangles en plus au plus ; atlas jusqu'à 4096 px.
- `smoke.glb` ≤ 3 000 triangles, `door.glb` ≤ 4 000.

### Livraison
1. Travaille dans `build/blender/lot5/`, n'écrase les GLB de `assets/breche/` qu'à la fin, vérifications faites.
2. Planches aux couleurs du jeu : `build/blender/lot5_faces.png` (avant / après, gros plans), `build/blender/lot5_lineup.png`, `build/blender/lot5_guns.png` (chaque arme, avant / après), `build/blender/lot5_new.png` (fumigène, porte).
3. Vérifications comme au lot 4 (squelette, clips, poids, triangles, chroma, traversées en sprint, accroupi, à genou et en visée).
4. Section « Lot 5 » du journal, avec une ligne « Retour de Claude » vide.
5. Ni scripts du jeu, ni Godot, ni commit, ni push.
