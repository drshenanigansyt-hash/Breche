# Journal de modélisation de Brèche

## 1. Armes — terminée

- Brief, scripts de construction et sept planches d’origine consultés. Référence des GLB existants relevée dans `baseline_glb.json` pour comparer les nœuds, le skinning et les durées.
- M44 : poignée lissée et talon arrondi, rainures extérieures et médaillons. P-9 : culasse facettée, stries plus profondes, profils et finitions distincts entre carcasse et culasse. K-21 : olive plus sombre, plaques de crosse et fixations. Les quatre autres armes ont reçu des retouches de matière et de détail.
- GLB reconstruits et vérifiés : `w_fa9` (18 534 tris), `w_k21` (12 324), `w_pm45` (10 070), `w_cal12` (14 709), `w_v762` (17 008), `w_p9` (7 806), `w_m44` (7 978), `fx_casing`, `fx_shell`. Les sept armes contiennent trois cartes intégrées avec tangentes, en 2048 pour les longues et en 1024 pour les deux pistolets.
- Repères vérifiés contre les exports d’origine : `Muzzle_*`, `Sight_*`, `Eject_*`, `Mag_*`, `Action_*` et `Action_m44_pivot`. L’origine est le centre du poing droit, +Y vers la bouche et +Z vers le haut en Blender. Les points de prise, hauteurs de visée et axes ont été conservés.
- Les trois vues de chaque arme figurent dans `build/blender/gun_<id>.png`. Le contrôle final a supprimé les anneaux doublés dans la pompe du Calibre 12 et soudé les arêtes coïncidentes à l’export. L’avertissement de validation du boîtier a disparu au réexport.
- Question d’intégration : le M44 conserve son barillet sous `Mag_m44` et son montage d’origine sans `Eject_m44`. Confirmer côté jeu si un repère dédié à l’éjection manuelle devient utile.

## 2. Bras subjectifs — terminée

- `fp_arms.glb` reconstruit. Les 36 nœuds, les os de skin, les 53 clips et leurs durées correspondent à la référence. Le GLB de jeu contient le rig et les bras, avec `weapon`, `gun_mag` et `gun_action` pour les armes chargées séparément.
- `build/blender/fp_arms.blend` et les sept `fp_<id>.png` utilisent les GLB finaux et leurs textures. Les vignettes latérales permettent de voir la poignée, le garde-main et les manipulations du chargeur, de la pompe, du verrou et du barillet. Points de prise conservés.
- Les trois armes automatiques sans clip `Fire` dédié ont une vignette vide à cet emplacement. Aucune question bloquante.

## 3. Gadgets et équipement — terminée

- GLB reconstruits avec albédo, rugosité/métal et normales intégrés en 1024 : `drone`, `frag`, `impact`, `sonar`, `breach_strip`, `breach_detonator`, `breach_pack`, `lance`, `shield`, `wire`, `tripwire_emitter`, `bomb`, `defuser`, `helmet`, `vest`, `pouch`, `backpack`, `kneepad`, `boot`, `armband`, `vm_sleeve`, `vm_glove`.
- Caoutchouc granuleux, tissus tramés, peintures et métaux brossés. Le drone passe de 31 552 à 7 857 tris exportés. Fixations et nervures de l’émetteur ajoutées sous `FaceFasteners` et `GripRibs`. Les 13 gadgets restent entre 1 000 et 8 000 tris.
- Noms d’origine, hiérarchies et repères conservés, notamment `CamPivot` et `Wheel_0` à `Wheel_3` pour le drone, et les matières `Tint_Main` et `Tint_Accent`. Les enveloppes des gadgets concordent à 3 mm près avec la référence. Pour le casque, le GLB incorpore le profil plus bas qui figurait déjà dans le script à l’ouverture.
- Planche des 22 modèles vérifiée dans `build/blender/breche_models.png`. Question d’intégration : les surcharges de matière dans `Assets.tint` remplacent la surface entière. Les cartes des matières teintées restent disponibles dans les GLB.

## 4. Effets — terminée

- Sept GLB nouveaux. Les flammes et l’étincelle partent de l’origine à la bouche ou au point d’émission, vers +Y en Blender et −Z en Godot. Les textures émissives RGBA sont intégrées, avec alpha `BLEND` et faces recto verso.

| GLB | Dimensions Blender X × Y × Z (m) | Nœuds sous la racine `<id>_root` |
|---|---:|---|
| `fx_muzzle_rifle` | 0,1500 × 0,3600 × 0,1299 | `RifleFlare_1` à `3` |
| `fx_muzzle_pistol` | 0,0950 × 0,2000 × 0,0823 | `PistolFlare_1` à `3` |
| `fx_muzzle_shotgun` | 0,2700 × 0,2900 × 0,2700 | `ShotgunFlare_1` à `4` |
| `fx_spark` | 0,0160 × 0,0750 × 0,0160 | `SparkTrail_1` et `2` |
| `fx_debris_plaster` | 0,0626 × 0,0566 × 0,0331 | `PlasterShard_01` à `05` |
| `fx_debris_wood` | 0,0536 × 0,0872 × 0,0295 | `WoodShard_01` à `05` |
| `fx_debris_metal` | 0,0553 × 0,0668 × 0,0212 | `MetalShard_01` à `04` |

- Les éclats sont disposés autour de l’origine, avec un pivot centré par mesh et un atlas 512 par matériau. Planche vérifiée dans `build/blender/breche_fx.png`.
- Question d’intégration : les éclats peuvent être instanciés en grappe avec leurs poses source, ou mobilisés individuellement depuis leur pivot.

## 5. Décor — terminée

- Dix GLB nouveaux, avec albédo, rugosité/métal et normales intégrés en 1024. Chaque racine est nommée `<id>_root`, centrée sur la base à Z=0, avant +Y en Blender et −Z en Godot. Le verso des accessoires muraux se trouve du côté −Y en Blender.

| GLB | Dimensions Blender X × Y × Z (m) | Nœuds principaux |
|---|---:|---|
| `bathtub` | 2,200 × 0,900 × 0,600 | `TubBody`, `TubDrainRing`, `TubOverflow` |
| `sink_vanity` | 1,000 × 0,603 × 0,900 | `VanityCabinet`, `VanityDoors`, `VanityStoneTop`, `VanityMixer` |
| `toilet` | 0,408 × 0,623 × 0,768 | `ToiletBowl`, `ToiletSeat`, `ToiletCistern`, `ToiletFlushButton` |
| `ceiling_light` | 0,600 × 0,600 × 0,050 | `CeilingHousing`, `CeilingBackplate`, `CeilingDiffuser` (matériau `Emit`) |
| `radiator` | 1,120 × 0,112 × 0,566 | `RadiatorFins`, `RadiatorPipe`, `RadiatorThermostat` |
| `wall_outlet` | 0,160 × 0,027 × 0,086 | `OutletFaceplate`, `OutletRecesses` |
| `wall_switch` | 0,090 × 0,036 × 0,090 | `SwitchFaceplate`, `SwitchRocker` |
| `picture_frame` | 0,604 × 0,045 × 0,448 | `FrameMoulding`, `FramePrint` (illustration originale procédurale) |
| `curtains` | 1,647 × 0,124 × 1,613 | `CurtainPole`, `CurtainLeft`, `CurtainRight` |
| `bedside_lamp` | 0,316 × 0,316 × 0,456 | `LampBase`, `LampLinenShade`, `LampBulb` (matériau `BulbWarm`) |

- Planche `build/blender/breche_decor.png` et dessous du plafonnier dans `ceiling_light_under.png` contrôlés. Les exports vont de 742 à 7 108 triangles. Le diffuseur du plafonnier éclaire vers −Z Blender, soit −Y Godot. Placer la racine à 0,05 m sous le plafond pour affleurer la plaque de montage.
- Aucune question bloquante.

## 6. Opérateur — terminée

- `operator.glb` réexporté à partir de la scène riggée. Les maillages `Body_M` et `Body_F` ont un atlas 2048 commun pour la trame du tissu et de la cagoule, avec un relief de plis aux genoux, aux coudes et aux hanches.
- Matrices de repos des os, topologie et poids par sommet vérifiés identiques dans Blender avant et après. Les 26 nœuds, les os exportés, les noms et durées des 42 clips correspondent au GLB de référence. `Armature`, `Body_M`, `Body_F`, `Gear` et les matériaux `Tint_Suit`, `Tint_Main`, `Tint_Accent` conservent leurs noms.
- Planches `hero_poses.png`, `hero_close.png`, `hero_female.png` inspectées avec les armes finales. Blender signale encore un avertissement de validation pour les deux maillages du corps et applique la limite d’influences glTF de l’export existant. Les rendus des poses inspectées et les contrôles du GLB sont passés.
- Question d’intégration : comme pour l’équipement, la visibilité de la trame sur le tissu teinté dépend de la surcharge de matière côté jeu.

## Vérification finale

- 50 GLB vérifiés, dont 17 nouveaux. Rapport par fichier dans `final_validation.txt`. Il couvre les nœuds, repères, hiérarchies, textures intégrées, tangentes, budgets applicables, matériaux de teinte, clips et durées.
- Le relais d’intégration figure dans `REPRISE.md`. Ce journal documente le lot de modélisation et ses contrats pour la reprise côté jeu.

## Retours de relecture

### 1. Teintes neutres — terminé

- `Tint_Main` et `Tint_Accent` sont cuits sur une base `(0,8, 0,8, 0,8)` en linéaire, avec saleté, usure et occlusion en niveaux de gris. Les médianes de l’albédo cuit vont de 0,607 à 0,723 selon la surface. Les noms et les repères des nœuds correspondent à l’état avant relecture.
- GLB modifiés — `armband.glb`, `backpack.glb`, `helmet.glb`, `kneepad.glb`, `pouch.glb`, `vest.glb`, `vm_sleeve.glb`. Planche dans `build/blender/breche_tints.png`.
- Pour l’intégration, multiplier cet albédo par la teinte d’équipe en conservant la texture. Les GLB des bras et de l’opérateur sont identiques à leur état de départ.

### 2. Seconde passe sur les armes — terminé

- Inox du M44 assombri, rugosité plus variable et arêtes polies plus lisibles. Les sept armes ont reçu des gravures en creux, des jonctions et des fixations visibles, des surfaces de prise quadrillées et une séparation plus franche entre métal anodisé, acier et polymère mat.
- GLB modifiés — `w_fa9.glb`, `w_k21.glb`, `w_pm45.glb`, `w_cal12.glb`, `w_v762.glb`, `w_p9.glb`, `w_m44.glb`. Planches contrôlées dans `build/blender/gun_<id>.png` et dans les deux feuilles `codex_gun_relecture_*.png`.
- Transformations et hiérarchie des empties vérifiées contre l’état avant relecture. Le matériau exporté `W_Lens` correspond à la référence. Les GLB des bras et de l’opérateur sont identiques octet pour octet. Budgets et cartes intégrées contrôlés dans `relecture_02_verification.txt`.

### 3. Couleurs des flammes — terminé

- Les trois textures émissives ont un cœur blanc-jaune, une transition dorée et un bord orange. Alpha, intensité, plans croisés, noms et repères d’émission conservés. Le rendu de `build/blender/breche_fx.png` et les pixels embarqués ont été contrôlés.
- GLB modifiés — `fx_muzzle_rifle.glb`, `fx_muzzle_pistol.glb`, `fx_muzzle_shotgun.glb`. L’étincelle et les trois ensembles d’éclats correspondent octet pour octet à l’état avant relecture.
- Contrôle final dans `relecture_verification.txt` — 17 GLB modifiés exactement, avec les clips des bras, les os d’attache, les empties et `W_Lens` conservés. Ces vérifications ont été faites dans Blender et directement sur les GLB.

## Reprise

- État relevé avant intervention. Le dernier commit est `de1b339`, qui contient déjà les bras animés, les armes texturées et la suppression des anciens modèles Quaternius. Le diff local contient la deuxième passe artistique, la teinte des équipements, les effets GLB et leur intégration, ainsi que le mobilier et la décoration murale.
- Import Godot 4.7.2 terminé. Les modes `nav`, `menu`, `models`, `fps`, `play`, `play_def` et `match` ont réussi. Le mode `map` a validé la chute du décor, puis signalé une ressource encore utilisée à la fermeture sur le premier passage. Le second passage en mode verbeux a terminé sans ce message.
- Les captures préexistantes montrent aussi une étagère surdimensionnée et des façades peu détaillées. La taille des modèles, l’éclairage, les matériaux et les nouvelles interactions seront contrôlés sur des captures fraîches.
- Modélisation terminée. Les finitions de l'uniforme ont été recuites sur une base grise neutre, via `build_operator.py -- --finish-existing`. Blender a contrôlé la topologie, les poids et la liaison au squelette. Les 42 clips ont été exportés. Dans Godot, les deux variantes conservent l'albédo sous la teinte d'équipe. GLB réexporté à cette étape — `operator.glb`.
- Intégration de la relecture. Les GLB d'équipement, des sept armes et des flammes sont listés dans les trois étapes précédentes. Les nouveaux GLB validés en jeu comprennent aussi `fx_spark.glb`, `fx_debris_plaster.glb`, `fx_debris_wood.glb`, `fx_debris_metal.glb`, `bathtub.glb`, `sink_vanity.glb`, `toilet.glb`, `ceiling_light.glb`, `bedside_lamp.glb`, `curtains.glb`, `picture_frame.glb`, `radiator.glb`, `wall_outlet.glb` et `wall_switch.glb`. Les bras, leurs clips, les os d'attache et les repères des armes ont été conservés.
- Jeu terminé. Brèches à bords irréguliers et couches apparentes, impacts persistants, éclats et gravats, renfort métallique, trous navigables et chute du décor. Rappel extérieur et franchissement des fenêtres à l'étage. La capture de jeu et le test vérifient l'ouverture de 1,015 m produite par une charge. La barricade empêche l'entrée par la fenêtre tant qu'elle est intacte.
- Passe visuelle terminée. Encadrements et plinthes, garde-corps, bordures et massifs, finitions des toits, éclairage des pièces et des flammes de bouche. En vue subjective, l'arme s'abaisse près des obstacles et la grenade suit la main gauche jusqu'au départ.
- L'archive locale des modèles d'export était présente alors que le dossier de modèles dans AppData était vide. Les deux modèles Windows ont été extraits dans une copie autonome de Godot sous `build/codex/godot-export/`. Export intégré `build/Breche.exe` réussi. Démarrage silencieux en mode sans écran puis avec Vulkan et rendu Forward+ hors écran. Les deux démarrages ont quitté avec le code 0, sans erreur ni avertissement.
- Vérification finale. Les dix modes `nav`, `menu`, `models`, `fps`, `play`, `play_def`, `map`, `destruction`, `rappel` et `match` ont atteint leur marqueur de fin sans erreur ni avertissement Godot. Captures contrôlées dans `build/screens/`, dont `reprise_breach_plaster.png`, `reprise_rappel_window.png` et `map_exterieur_rue.png`. L'exporteur Blender émet encore les avertissements préexistants sur les maillages Body_M et Body_F et sur la limite de quatre influences par sommet.

### Orientation et repères d’équipe

- Le HUD affiche le cap de la caméra en degrés, les points cardinaux et le lieu observé en vue opérateur, drone ou caméra. Chaque marqueur d’équipe indique le nom de la zone avec sa distance. Aucun GLB modifié.

## Lot 2

Retour de Claude — Le commit `0e1c367` regroupe le rappel, les fenêtres, les brèches et leur collision, la navigation, les effets, les interactions en vue subjective, le décor, l’éclairage, les tests et la documentation de reprise. Le commit `cfbeafd` ajoute au HUD la boussole, le cap en degrés et les lieux sur les repères d’équipe. Claude reprend l’intégration Godot.

- Équipement réexporté dans `assets/breche/` — `operator.glb`, `helmet.glb`, `vest.glb`, `backpack.glb`, `pouch.glb`, `kneepad.glb`, `boot.glb` et `armband.glb`.
- Casque à coques d’oreilles, jugulaire et rails crantés. Gilet à découpe d’épaule, bandes latérales, attaches et rabats. Sac à bretelles et sangles de compression. Boucle de ceinture, passepoils, renforts de genoux et de coudes, coques individuelles des gants, lacets croisés et crampons en chevrons.
- Le nœud et le maillage portés s’appellent `Gear`. Les repères et politiques de pondération de `gear_pieces` sont conservés. Atlas de l’équipement assemblé en 2048 px, accessoires séparés en 1024 px. Cuisson neutre des zones de teinte, avec trame, usure et relief. Les trois matériaux `Tint_Main`, `Tint_Accent` et `Tint_Suit` portent leurs textures dans le GLB.
- Comptage dans les GLB avant et après — 13 128 puis 18 900 triangles pour Gear, soit +5 772. Comparaison binaire des attributs et des indices des deux corps, des matrices de liaison et de toutes les clés et interpolations des 42 clips réussie. Contrôle reproductible dans `build/codex/lot2_verify.py`.
- Planche des sept accessoires dans `build/blender/operator_kit.png`. Inspection des vues `hero_poses.png`, `hero_close.png`, `hero_back.png` et `hero_side.png` en visée, déplacement, sprint et à genou. Aucune traversée manifeste sur les poses échantillonnées. Les avertissements d’export Blender sur les corps, les influences et les échantillonneurs de texture sont consignés dans `lot2_operator_final.log`. Aucune question en suspens.

### Retours du 06/12 — semelles et poches de cuisse

- Les chevrons dépassent de 1,5 mm sous la semelle, contre 5,5 mm auparavant. Ils sont rentrés de 4 mm vers le centre du pied. Neuf coupes transversales permettent au caoutchouc de suivre la flexion du pied en marche, en position accroupie et à genou. Le point d’appui au sol est conservé.
- La poche gauche a été rapprochée de 7 mm et inclinée de 10°. L’étui droit a été rapproché de 14 mm et incliné de 4° supplémentaires pour suivre le flanc de la cuisse. Le gros plan figure dans `build/blender/hero_thigh_fit.png`.
- GLB réexportés — `assets/breche/operator.glb` et `assets/breche/boot.glb`. L’opérateur contient 37 522 triangles avec les deux corps, dont 19 188 pour `Gear` (+288). La botte séparée compte 1 796 triangles.
- Poids des sommets existants conservés dans Blender. Comparaison des GLB avec la révision `a49e92f` via `build/codex/lot2_fit_verify.py` — 22 os, matrices de liaison, attributs des deux corps et 42 clips identiques, y compris les temps, les valeurs des clés et les interpolations. Les albédos gris des trois matériaux Tint sont identiques à la référence.
- Planches Blender régénérées et inspectées. Sur `hero_poses.png`, la semelle garde un profil continu en marche, accroupi et à genou. Le gros plan confirme le contact de la poche et de l’étui avec le pantalon.

## Lot 3

**GLB réexporté** — `assets/breche/operator.glb`, 26 261 904 octets (26,26 Mo sur 35). Ce fichier contient le nouvel équipement porté par les deux variantes.

Le gilet épouse le thorax avec deux housses galbées, des flancs souples, des bretelles rembourrées et trois poches à soufflet fermées par un rabat débordant. Le sac a un fond élargi, une capuche à deux boucles, une poignée et une poche extérieure à deux tirettes. La ceinture suit la taille. La poche de cuisse, l’étui, les genouillères et les bottes ont de nouveaux profils. Le casque reçoit ses bandes de couverture et ses fixations latérales, les gants leurs coutures dorsales.

Les sources de cuisson sont dans `build/blender/lot3/sculptures.blend`. Elles comptent 1 172 352 sommets pour l’équipement, 421 826 pour la combinaison masculine et 400 354 pour la féminine. La subdivision et le déplacement dessinent les fronces, les bords cousus et les plis aux articulations. La trame croisée est ajoutée au relief avant projection. Deux jeux de trois cartes 2048 × 2048 sont embarqués, un pour les corps et un pour l’équipement. La normale est en espace tangent. L’occlusion est cuite sur l’assemblage et branchée sur le rouge de l’ORM dans le GLB. L’albédo porte l’usure de courbure.

| Partie | Quantité | Triangles par pièce |
|---|---:|---:|
| Gilet avec poches de poitrine | 1 | 8 572 |
| Sac | 1 | 3 008 |
| Ceinture | 1 | 1 424 |
| Poche latérale de ceinture | 2 | 1 240 |
| Poche de cuisse | 1 | 1 176 |
| Étui | 1 | 912 |
| Casque | 1 | 3 924 |
| Gant | 2 | 1 624 |
| Genouillère | 2 | 1 464 |
| Botte | 2 | 2 428 |
| Coudière | 2 | 232 |
| Col | 1 | 336 |
| Brassard | 1 | 1 196 |
| Écusson | 1 | 112 |

`Gear` passe de 19 188 à **34 636 triangles sur 35 000**. Les deux corps comptent 9 418 triangles pour `Body_M` et 8 916 pour `Body_F`, soit 52 970 pour l’ensemble du fichier.

Comparaison directe des GLB avec `e9582e0` par `build/codex/lot3_verify.py`. Les 22 os, leur hiérarchie, leur pose de repos, les matrices de liaison, les indices et tous les attributs des corps (positions, normales, tangentes, UV, joints et poids) sont identiques. Les 42 clips ont les mêmes canaux, temps, valeurs de clés et interpolations. Les pièces utilisent les repères et règles de pondération de `gear_pieces`. Les six noms de matériaux sont conservés. L’exporteur signale les avertissements préexistants sur les corps et les quatre influences.

Chroma mesurée sur les moyennes des albédos aux UV de chaque surface, avec réduction à 256 px et échantillonnage selon le jeu. `Tint_Main` et `Tint_Accent` donnent 0,000000. `Tint_Suit` donne 0,000046 sur le corps masculin et 0,000052 sur le féminin, pour un seuil de 0,06. Mesures détaillées dans `build/codex/lot3_verification.json`.

**Planche inspectée** — `build/blender/lot3_before_after.png`. Les vingt vues comparent les deux versions sous le même éclairage, avec les teintes d’attaque et de défense. Les reprises après inspection ont adouci les plis du pantalon, resserré la ceinture, dégagé la fermeture du sac, arrondi les housses et réuni la tige et la semelle en flexion. La projection isolée des pièces supprime les marques claires sur les bretelles. Sur les vues de sprint, accroupi, à genou et en visée, aucune traversée manifeste de la combinaison par l’équipement. Les vues complémentaires du corps féminin sont dans `build/blender/lot3/apres_f_*.png`.

Retour de Claude —

## Lot 4 — les opérateurs de Brèche (07/12)

Torche porte un tablier de cuir fendu qui suit les cuisses, des manchettes, deux réservoirs et un écran de soudure relevé. Radar a une queue-de-cheval, une casquette à micro et un harnais relié au sac radio. Rempart porte une visière, des épaulières à trois lames et une protection de bassin. La tresse, le bonnet côtelé, les bobines et les clochettes distinguent Grelot. Les deux recrues partagent le kit du lot 3. Chaque tenue porte un brassard et un panneau de poitrine d’environ 20 × 15 cm.

Les six visages originaux partagent l’atlas de portraits `Tetes_albedo`. Le maillage forme les pommettes, les arcades, les paupières, les lèvres et la mâchoire. La barbe de Torche et les moustaches de Torche et de Rempart modifient le relief de la peau. Les reprises sur portraits ont également réduit et dégagé l’écran de Torche, ajusté la casquette de Radar autour des cheveux et abaissé le bord du col pour dégager les mâchoires.

| Personnage | Corps | Triangles de la tenue | Triangles de la tête, coiffure comprise |
|---|---|---:|---:|
| Torche | M | 29 024 | 7 014 |
| Radar | F | 20 868 | 7 848 |
| Rempart | M | 33 820 | 7 090 |
| Grelot | F | 33 452 | 7 948 |
| Recrue M | M | 34 444 | 6 204 |
| Recrue F | F | 34 444 | 7 684 |

Le vérificateur compare le GLB à `e9582e0`. Les 22 os conservent leur hiérarchie, leur pose de repos et leurs matrices de liaison. Les 42 clips conservent les temps, les valeurs et les interpolations de leurs canaux. Les triangles des corps conservés sous la coupe à 1,536 m gardent exactement leurs positions, normales, tangentes, UV, joints et poids. Il reste 8 622 triangles sur `Body_M` et 8 195 sur `Body_F`. Les 13 maillages utilisent la même armature.

Les images `Equipement_*` et `Uniforme_*` gardent leurs noms. Sur les moyennes d’albédo échantillonnées aux UV, la chroma vaut zéro pour `Tint_Main` et `Tint_Accent`. Elle atteint 0,0000524 pour `Tint_Suit`, sous la limite de 0,06. Le catalogue des maillages se trouve dans `build/codex/operators.json` et les mesures dans `build/codex/lot4_verification.json`.

GLB livré le 07/12 par Claude, Codex ayant atteint sa limite d’utilisation juste avant la copie : `build/blender/lot4/operator_verified.glb` remplace `assets/breche/operator.glb` (44 773 628 octets, sha256 `8954b52c…`, identique à `lot4_verification.json`). Reste à reprendre plus tard : les six visages partent de la même base et gardent un air de mannequin, la coiffure courte est la même pour tous tête nue, la recrue F se lit encore comme un homme, et le cou reste un tube gris au bord du col dentelé.

## Lot 5 — 12/12/2026

Les onze GLB validés dans `build/blender/lot5/` ont été copiés dans `assets/breche/`. Les empreintes SHA-256 après copie correspondent à `build/codex/lot5_verification.json`. Script de génération et de contrôle dans `tools/blender/lot5.py`. Blender 4.2.3 LTS en arrière-plan, seule version installée. Aucun import ni test Godot.

### Personnages

Les six portraits ont des proportions, des asymétries, des carnations et des coiffures distinctes. Les paupières recouvrent le haut de l’iris sur la surface bombée des yeux, avec un reflet et une rugosité de 0,17 sur les matériaux Eyes_*. Les atlas Tetes_normal et Tetes_orm ajoutent le grain de peau. La recrue F a une mâchoire affinée et une frange latérale. Le cou en peau recouvre le sous-vêtement existant, avec un relief de gorge plus marqué pour les hommes. Sa largeur reste contrainte par le corps du lot 4. Les visages restent stylisés en gros plan.

La combinaison porte des plis et des salissures localisés aux articulations. Les surfaces de l’équipement ont des arêtes usées, des rayures et des variations de rugosité. Les manches et les gants de `fp_arms.glb` ont un relief, des plis et des coutures. Les 34 os et 53 clips des bras sont conservés.

`operator.glb` pèse 42 039 072 octets. Les 22 os, leur hiérarchie, la pose, les matrices de liaison, les 42 clips, les attributs des corps et les poids existants sont identiques au lot 4. Les nouvelles mèches suivent head. Chroma maximale des moyennes Tint échantillonnées aux UV de l’opérateur égale à zéro.

| Personnage | Triangles tête | Triangles tenue |
|---|---:|---:|
| Torche | 8 214 | 29 024 |
| Radar | 9 448 | 20 868 |
| Rempart | 7 090 | 33 820 |
| Grelot | 9 548 | 33 452 |
| Recrue M | 8 124 | 34 444 |
| Recrue F | 9 364 | 34 444 |

### Autres modèles

- `w_cal12.glb`, `w_fa9.glb`, `w_k21.glb`, `w_m44.glb`, `w_p9.glb`, `w_pm45.glb`, `w_v762.glb`. Passe sur l’albédo, les normales et l’ORM pour l’usure, la poussière et les reflets. Géométrie, marquages et détails mécaniques existants conservés, sans nouvelles gravures. Nœuds et repères identiques, aucun triangle ajouté.
- `door.glb` compte 2 604 triangles. Origine en bas sur les gonds, X de 0 à 0,90 m, Z de 0 à 2 m, centré sur Y. Vantail de 34 mm, encombrement total de 161 mm avec les deux poignées. Nœuds Vantail, Panneau*, Bequille*, Rosace*, Collet* et Condamnation*. Matériaux Door_Wood et Door_Metal. Appliquer la rotation à la racine.
- `smoke.glb` compte 2 724 triangles. Même repère centré que frag, vertical sur Z dans Blender, hauteur totale 144,5 mm. Nœud Corps, bande orange Smoke_Band et marquage fictif NUE 07 / C.

### Planches dans build/blender/

- `lot5_faces.png` et `lot5_arms.png` montrent l’ancienne version en haut et la nouvelle en bas.
- `lot5_lineup.png` montre les six personnages de face et de dos. Sur `lot5_poses.png`, aucune traversée flagrante sur les 24 vues de sprint, accroupissement, travail à genou et visée. Contrôle visuel sur une image par pose, sans balayage intégral des clips.
- `lot5_guns.png` montre l’ancienne version à gauche et la nouvelle à droite. `lot5_new.png` présente les deux nouveaux objets et les détails de la porte.

Retour de Claude : Intégration reprise par Codex le 12/12 à partir de `26db06d`. Import Godot 4.7.2 réussi, 35 textures extraites nouvelles ou actualisées avec leurs métadonnées et les deux nouveaux fichiers GLB.import. Les huit modes sans fenêtre (`realism`, `models`, `fps`, `play`, `play_def`, `nav`, `destruction`, `map`) et les deux modes avec captures (`realism`, `models`) passent sans erreur de script. Les 18 contrôles REALISM sont OK. Les 8 trajets NAV arrivent à 0,00 m. PRECISION donne 0 écart sur 5 054 rayons. Les 6 lignes CAST associent les bons corps, tenues et têtes. Les 31 lignes TINT conservent les cartes de couleur.

La porte ne produit plus les 240 avertissements de propriété des nœuds. Les pièces de chaque poignée se déplacent ensemble avec leur face. Contrôle des dimensions et des deux poignées sur 16/16 portes, puis inspection des deux faces fermées et de l’ouverture dans la cuisine. Le modèle du fumigène et le nuage ont chacun leur capture. Le nuage gris reste assez uniforme. Les visages sous les coiffes restent sombres et les joues montrent des stries. Une relance graphique a mesuré les hanches à 0,55 m, le corps retenu par le banc de la cuisine. Le contrôle a été déplacé sur terrain plat sans changer le seuil de 0,45 m. Résultats finaux de 0,13 m sans fenêtre et 0,12 m avec rendu. À la fermeture de `realism --shots`, Godot signale encore sept ressources de texture non libérées.

## Unreal phase 1 — 13/12/2026

Travail de Codex repris par Claude (session locale, Windows). Toutes les étapes sont rejouables par les scripts de `unreal/Tools/`.

### Installation

- **Unreal Engine 5.9.0** (`C:\Program Files\Epic Games\UE_5.9`). Le dossier `UE_5.3` présent avant était incomplet (`Engine/Source` sans `Runtime`, « Couldn't find target rules file for target 'UnrealEditor' ») et n’est plus utilisé. `EngineAssociation` passe de 5.7 à 5.9.
- Visual Studio Build Tools 2022 17.14 (MSVC 14.44, SDK Windows 10.0.26100), Git LFS 3.8.1.
- Le plugin `GLTFImporter` n’existe plus en 5.9 : retiré du `.uproject` (l’import glTF passe par Interchange). Ajout de `PythonScriptPlugin` et `EditorScriptingUtilities` pour les scripts.

### Erreurs de compilation et corrections

1. « Could not find NetFxSDK install dir ». UBT 5.9 demande le SDK .NET Framework 4.6 ou plus. Installation de `Microsoft.Net.Component.4.8.SDK` et du pack de ciblage dans les Build Tools, avec l’accord de l’utilisateur. Ensuite `BrecheEditor Win64 Development` compile **sans erreur ni avertissement**. Le code C++ de la phase 1 n’a demandé aucune correction.
2. Après les ajouts de cette phase : `BrecheCombatant.cpp(93): error C4458: declaration of 'Mesh' hides class member`. Le paramètre de `ApplyTint` devient `Target`.
3. `AssetRegistry` ajouté aux dépendances de `Breche.Build.cs` (création de la physique de la poupée).

### Ajouts au code C++ (à reprendre par Claude côté code)

- `Anim/BrecheAnimPose`, `Anim/BrecheOperatorAnim`, `Anim/BrecheArmsAnim` : un graphe d’Animation Blueprint ne peut pas être écrit depuis Python. Les deux AnimInstance évaluent donc leurs clips en C++ (`FAnimInstanceProxy::Evaluate`). Côté personnage : repos et accroupi, marche, course et accroupi en 4 directions selon la vitesse locale, sprint, haut du corps (masque à partir de `spine`) sur `Aim` / `PAim_{L,C,R}_{U,M,D}` selon la visée verticale et l’inclinaison, rechargement. Côté bras : `<arme>_Idle`, mélange avec `_Ads` et `_Sprint`, `_Reload` selon l’avancement, `_Draw` au changement d’arme et `_Fire` à chaque tir. `ABP_Operator` et `ABP_Arms` en sont des enfants, avec seulement la table `Clips` remplie par le script.
- `Core/BrecheEditorTools` : `BuildRagdoll()` crée `PHYS_Operator` à partir de `CharacterVisual.RAGDOLL` de Godot. Chaque os reçoit une capsule de même rayon, longueur et masse, ainsi que des limites de rotation.
- `Core/BrecheTest` : sous-système actif seulement avec `-BrecheTest`, l’équivalent de `tests/runner.tscn`. Il produit les lignes `BRECHE_TEST <nom> OK|FAIL` et accepte `-BrecheShots=<dossier>` (captures) et `-BrecheSeconds=<limite réelle>`.
- Couleurs d’équipe : `ABrecheCombatant::SuitColor()` et `ApplyTint()` règlent le paramètre `Color` des emplacements `Tint_Main` (tenue × 0,55), `Tint_Accent` (couleur de l’opérateur) et `Tint_Suit`. Le joueur les applique aussi à ses bras.
- `ShotsFired` (compteur de tirs, utilisé par le test). `InteractTargetActor()` sur le joueur.
- `BrecheGunToBone` (`Core/BrecheTypes.h`) : rotation de l’arme sur l’os `weapon`, FRotator(90, 0, 90), tirée de `BONE_TO_GUN`. La vérification visuelle se fait sur la capture `bot`.

### Import (`unreal/Tools/`)

- `prepare_sources.py` (Python système) réduit `operator.glb` au corps `Body_M`, à `Head_recrue_m` et `Gear_recrue`, avec leurs seuls matériaux et textures, dans `build/ue_src/operator_recrue.glb`. Il copie les autres modèles en dédoublonnant les textures glTF.
- `import_assets.py` (éditeur) : un seul lot `import_asset_tasks` avec une pile Interchange imposée (`InterchangePipelineStackOverride`). Les textures en double sont fusionnées, celles des armes et objets limitées à 2048 (pas l’opérateur), les clips classés dans `Anims/`. Il ajoute les sockets `Muzzle` / `Sight` / `Eject` aux armes depuis les nœuds `<Type>_<id>` des glb. `BRECHE_ONLY=operator,arms,weapons,models,sounds,sky` limite l’import.
- Repère : Interchange donne UE = (gX, gZ, gY) × 100. Les modèles Blender regardent vers -Y UE. L’opérateur, les bras et les armes sont importés avec un lacet de 90°, l’avant et le canon sur +X. La porte et les objets gardent leur repère d’origine (gonds à l’origine, vantail sur +X : X 0 à 90, Z 0 à 200).
- Pièges rencontrés : script Python à passer en chemin absolu. `combine_static_meshes` obsolète, remplacé par `combine_static_meshes_behavior`. Tetes_albedo 3072 × 2048 non puissance de deux, d’où `allow_non_power_of_two`. Dans un commandlet, un 2ᵉ `InterchangeManager.import_asset` ne se termine jamais : tout passe donc par un seul lot. Pipelines ramassés par le GC (« NULL pipeline ») : ils sont gardés en référence. `StaticMesh.sockets` protégé : `find_socket` / `remove_socket`. `unreal.Rotator(a, b, c)` est dans l’ordre roll, pitch, yaw.
- `setup_content.py` : `PHYS_Operator`, `ABP_Operator` (42 clips) et `ABP_Arms` (53 clips). Matériau `M_Tint` (Color × albédo désaturé × Gain, normale, ORM) et instances `MI_Tint_*` posées sur les emplacements Tint. `ATT_Default` (atténuation avec occlusion et filtre passe-bas). `PM_Wood/Tile/Concrete/Grass`. Décalques `M_BulletHole` et `MI_BulletHole_<plaster|wood|tile|masonry|metal>`. `M_Sky` (HDRI sur un dôme), `M_Grey` et ses instances pour la maquette. 16 effets Niagara `NS_<id>` copiés des modèles du moteur, sans réglage. Écrit la section `[/Script/Breche.BrecheSettings]` de `Config/DefaultGame.ini`. Sans rendu (`-nullrhi`), les matériaux ne se compilent qu’au premier chargement avec rendu. Les assets d’une passe précédente sont réutilisés, pas recréés.

Chemins :

| Asset | Chemin |
|---|---|
| Opérateur | `/Game/Breche/Characters/Operator/SK_Operator`, `SKEL_Operator`, `PHYS_Operator`, `ABP_Operator`, `Anims/<clip>` |
| Bras | `/Game/Breche/Characters/Arms/SK_Arms`, `SKEL_Arms`, `ABP_Arms`, `Anims/<arme>_<clip>` |
| Armes | `/Game/Breche/Weapons/<id>/SM_W_<id>` (cal12, fa9, k21, m44, p9, pm45, v762 ; m44 sans `Eject`) |
| Objets | `/Game/Breche/Models/<id>/SM_<id>` (porte, gadgets, drone, bombe, désamorceur, douilles) |
| Sons | `/Game/Breche/Sounds/<nom>` (49), `ATT_Default` |
| Effets | `/Game/Breche/FX/NS_muzzle_<arme>`, `NS_impact_<surface>`, `NS_blood`, `NS_burst_wood`, `NS_dust` |
| Matériaux | `/Game/Breche/Materials/` (`M_Tint`, `M_BulletHole`, `MI_BulletHole_*`, `PM_*`, `M_Sky`, `M_Grey`, `MI_Grey_*`) |
| Ciel | `/Game/Breche/Environment/HDR_FarmlandOvercast` |
| Carte | `/Game/Breche/Maps/Pavillon` |

### Carte `Pavillon` (`build_map.py`)

Maquette grise de `house.gd` : sols par pièce, avec leur matériau physique (`surface_at`). Murs avec leurs ouvertures, escalier de 16 marches, toits (un toit au-dessus signifie l’intérieur). 16 `ABrecheDoor` dans les embrasures au sol de 1,6 m au plus : portes d’entrée fermées, 60 % des portes intérieures ouvertes (tirage fixe). 5 `PlayerStart` `Attack` (Rue et Jardin) et 5 `Defense` (Cuisine, Salon, Hall, Bureau, Chambre parentale). Les deux sites marqués `Objective` portent la bombe. `NavMeshBoundsVolume`, avec un navmesh `RuntimeGeneration=Dynamic` dans `DefaultEngine.ini`. Soleil, SkyLight sur le cubemap HDRI, dôme du ciel, brume et post-process. Le script reconstruit la carte en place.

Piège : le dôme du ciel (sphère de 1,5 km) gardait sa collision. Le placement « AdjustIfPossible » repoussait alors chaque personnage jusqu’à sa surface, à 1,5 km de la maison. Le dôme passe en profil `NoCollision`.

### Tests

`UnrealEditor-Cmd.exe unreal/Breche.uproject /Game/Breche/Maps/Pavillon -game -nullrhi -nosound -unattended -BrecheTest` (jamais de fenêtre au premier plan ni de son) :

| Contrôle | Résultat |
|---|---|
| `spawn` : le joueur apparaît vivant dans son camp | OK |
| `bots_move` : au moins la moitié des bots s’éloignent de plus de 2 m de leur apparition | OK (17 sur 27, toutes manches) |
| `bots_see` : un bot voit un ennemi (`CanSee`) | OK (à 20–33 m) |
| `bots_shoot` : les bots tirent | OK |
| `ragdoll` : chaque mort devient une poupée de chiffon | OK (13 sur 13) |
| `rounds` : les manches s’enchaînent | OK (manche 3 atteinte) |
| `door_f` : une porte fermée, visée par le joueur, s’ouvre avec F | OK |
| `door_bot` : une porte s’ouvre devant un bot | OK |
| `door_bullet` : une balle traverse une porte fermée et l’abîme | OK (santé 100 → 90) |

Les 9 contrôles passent sans rendu (`-nullrhi`) et avec rendu hors écran (`-RenderOffscreen -BrecheShots=…`). Captures dans `build/screens/unreal/` (non suivies), planche `build/blender/ue_phase1.png` (`unreal/Tools/contact_sheet.ps1`). Une passe avec rendu s’est arrêtée sur `DXGI_ERROR_DEVICE_RESET` (réinitialisation du pilote graphique, la machine servait à autre chose en même temps). La passe suivante, identique, est passée.

Ce qui reste à faire ou à vérifier :

- Les effets Niagara sont les modèles du moteur, sans réglage : gerbes blanches trop grandes, et la flamme de bouche ne suit pas l’axe du canon. À refaire à la main.
- Les attaquants bots gagnent rarement (scores 0-2 ou 1-1) : la pose de la bombe n’a pas été vérifiée.
- La maquette est sans décor ni destruction. L’intérieur reste sombre (Lumen seul, sans lumière intérieure).
- Les animations C++ sont vérifiées seulement sur les captures (pose de visée, arme en main). Les transitions n’ont pas été contrôlées image par image.
- Le contrôle F de porte place le joueur devant la porte par téléportation : le trajet jusqu’à la porte n’est pas testé.

### Taille

`unreal/Content/` : **184 Mo** (372 `.uasset`, 1 `.umap`, tous en LFS). Les plus gros fichiers sont le ciel HDRI (19 Mo), `SK_Operator` (9 Mo) et `Tetes_albedo` (8 Mo, 3072 × 2048). Seule la recrue (corps M, tête et équipement) est importée. Les textures des armes et des objets sont limitées à 2048. Les 49 sons sont en WAV.

### Version empaquetée

`RunUAT BuildCookRun -platform=Win64 -clientconfig=Development -build -cook -stage -pak -archive -map=/Game/Breche/Maps/Pavillon` : BUILD SUCCESSFUL, sans correction de code. Archive dans `build/unreal_package/Windows/` (1,1 Go, hors dépôt), exécutable `Breche/Binaries/Win64/Breche.exe`. Les 9 contrôles passent dans la version empaquetée (`Breche.exe -nullrhi -nosound -BrecheTest`).

Retour de Claude :

## Unreal : vitrine du Pavillon (Claude, 13/12/2026)

But : le Pavillon de Godot refait à l'identique dans Unreal, en qualité maximale, et comparé vue par vue.

- **Relevé de la carte Godot** : `unreal/Tools/godot/dump_pavillon.tscn` (Godot sans fenêtre) construit `House` avec `seed(7)` et exporte dans `build/ue_src/pavillon/` (hors dépôt) la coque procédurale (`shell.glb`, un matériau `M<n>x` par matériau Godot), l'herbe (`mm0.glb`), et `pavillon.json` : paramètres des matériaux, 198 modèles placés, 16 portes, 32 lumières, 162 décalques, 7647 touffes.
- **Import** : `unreal/Tools/import_showcase.py` (coque Nanite à collision complexe, 54 modèles de décor Nanite, 10 jeux de textures Poly Haven déjà présents). `BRECHE_ONLY=shell` réimporte seulement la coque.
- **Matériaux et carte** : `unreal/Tools/build_showcase.py`. Portage en HLSL de `wall.gdshader` (`M_PavWall`) et `slab.gdshader` (`M_PavSlab`) avec projection monde, plus `M_PavStd`, `M_PavTuft` et `M_PavGrime` (décalques). Une instance par matériau Godot. La carte `/Game/Breche/Maps/Pavillon` est reconstruite : coque, décor, portes, lumières des pièces, décalques, herbe en HISM (`UBrecheEditorTools::AddInstances`), apparitions, objectifs et navigation de `build_map.py`.
- **Rendu** : Lumen en lancer de rayons matériel, DX12 et SM6 (`DefaultEngine.ini`), ciel HDRI, brouillard volumétrique coupé à 200 m, exposition automatique, flou de mouvement nul.
- **Comparaison** : `-BrecheShowcase` (dans `BrecheTest`) cache les personnages et le HUD, puis prend les 11 vues du test Godot `map` (mêmes positions, même champ de vision). `unreal/Tools/compare_sheet.ps1` assemble la planche `build/blender/ue_showcase.png` (Godot à gauche, Unreal à droite).
- **Corrections** :
  - noms des emplacements de matériaux ambigus (`M0` + suffixe) : suffixe `x` ajouté et matériaux uniques par clé ;
  - lumières orientées sur la mauvaise ligne de la matrice ;
  - `unreal.Color` positionnel stocké en BGRA (lumières bleues) : arguments nommés ;
  - émission des plafonniers trop faible après Interchange : ×30 ;
  - capture décalée d'une vue : la caméra reste en place une image de plus.
- **Vérification** : les 9 contrôles de `-BrecheTest` passent sur la nouvelle carte (`-nullrhi`).
- **Taille** : `unreal/Content` fait 450 Mo, dont environ 266 Mo de nouveau contenu (décor 192 Mo, textures 71 Mo). Le quota LFS est de 1 Go.
- **À faire** : chaleur et intensité des lumières intérieures (un peu trop orangées), portes ouvertes comme dans Godot (4 sur 16), matériaux des personnages, Niagara.

Retour de Claude :

## Unreal phase 2 : murs destructibles (Claude, 13/12/2026)

- **`Map/BrecheWallSkin`** : portage de `scripts/map/wall_skin.gd`. Même champ de rupture (marching squares, 4 ou 7 subdivisions par cellule), mêmes couches de rupture (enduit, plaque, vide ; trois rangs de briques), mêmes impacts en cuvette, montants cassés et tôle arrachée. `FastNoiseLite` de Godot (OpenSimplex2, fréquence 0,01) est remplacé par `FMath::PerlinNoise2D` à la même fréquence : le caractère des contours est conservé, pas leur tracé exact.
- **`Map/BrecheWall`** (`ABrecheWall`) : portage de `destructible.gd`. Il gère la grille de 25 cm et les points de vie, les éclats de balle sur les quatre voisines, `Cut`, `BlastRadius`, `DestroyAll`, la chute des morceaux sans appui, le renfort et `WalkableHoles`. Le maillage est un `UProceduralMeshComponent` : section 0 = surface pleine, qui sert aussi de collision complexe ; section 1 = montants, sans collision. La balle passe par l'interface `IBrecheBulletTarget` (déjà utilisée par les portes) ; le coup de crosse et `Blast` aussi.
- **Repère** : panneau Godot en mètres (x, y, z) → acteur Unreal (x, z, y) × 100. L'échange miroite les triangles, donc chaque triangle est enroulé dans l'autre sens. Vérifié sur les rendus : avec l'ordre de Godot, c'est la face arrière de chaque mur qui s'affiche (la brique extérieure vue de l'intérieur).
- **Navigation** : comme dans Godot (`House._on_surface_changed`), des liens franchissent chaque trou praticable (`ANavLinkProxy` créés à l'exécution, à double sens, à ±0,75 m du mur). Une trappe ouverte à moins de 45 % reçoit un lien à sens unique vers le rez-de-chaussée. Sans ces liens, le navmesh dynamique se reconstruit mais ne traverse pas le trou : le sol sous le mur ne fait pas partie du navmesh.
- **Manches** : `ABrecheGameMode::ClearRound` appelle `ABrecheWall::Restore` (Godot reconstruit la maison à chaque manche).
- **Carte** : `dump_pavillon.gd` exporte les 119 panneaux (49 murs intérieurs, 68 extérieurs, 2 trappes) avec leurs ouvertures et leur matériau. Le maillage du mur sort de la coque, mais les plinthes et chambranles accrochés au mur y restent. `build_showcase.py` (`place_walls`) place les `ABrecheWall` avec l'instance `MI_Pav_M<n>` du mur.
- **Tests** : `wall_bullet` (une vraie balle de `ShootRay` traverse le mur et entame les cellules) et `wall_breach` (une brèche de 1 × 2 m découpe une cinquantaine de cellules, un rayon passe et le chemin entre les deux pièces passe de 24 m par la porte à 2,2 m par le trou). Capture `wall_breach.png` avec `-BrecheShots`. `bots_move` compte maintenant les attaquants à part (les défenseurs peuvent tenir leur pièce).
- **Pas encore porté** : les gravats au sol (`rubble.gd`) et les morceaux physiques ; le décor accroché, les plinthes et les chambranles qui tombent avec le mur (ils restent dans la coque) ; la tôle de renfort dans le matériau (paramètres `Reinforced` et `EdgeHeat` envoyés à une instance dynamique, mais `M_PavWall` ne les lit pas encore) ; renforts, barricades, désamorceur et sites de bombe (suite de la phase 2).
- **Coque sans Nanite** : une fois les murs retirés, la coque importée en Nanite (un seul maillage pour toute la maison) affichait des triangles inclinés et des fentes de ciel au plafond. Le glb exporté par Godot était pourtant propre et les murs exacts au centimètre près. Importée sans Nanite (`import_showcase.py`), elle s'affiche correctement.
- **Piège** : ne jamais lancer deux commandlets Unreal en même temps. Leurs sauvegardes d'assets échouent (`Error moving file`) et la carte n'est pas enregistrée.

Retour de Claude :

### Unreal phase 2 : renforts (Claude, 13/12/2026)

- `ABrecheGameMode::Reinforcements[2]` : 10 pour la défense, +4 par Rempart (comme `match.gd`), remis à chaque manche par `AssignReinforcements()`.
- Joueur : maintenir F face à un mur renforçable (3 s, 1,5 s avec Rempart), barre de progression dans le HUD, +10 points.
- Bots : pendant la préparation, les défenseurs se partagent les panneaux renforçables à moins de 9 m de l'objectif, sur son étage, plus les trappes au-dessus ou en dessous. Ils se placent du côté de l'objectif à 0,75 m, ou sur la trappe comme dans Godot. Un point inaccessible est abandonné après trois essais.
- **Simplification provisoire** : le portage n'a pas encore de pièces ni de sites de bombe. Le choix par pièces de `reinforce_targets()` viendra avec le lot des sites.
- **Côté Codex** : `M_PavWall` ne lit pas encore le paramètre `Reinforced`. Un mur renforcé résiste mais garde son aspect. Il faut la tôle de renfort du shader Godot (`reinforced`, `edge_heat`).
- Test `reinforce` : au moins un mur renforcé, et murs renforcés + renforts restants = total du départ. Dernier passage : 4 murs, 6 sur 10 restants. `bots_move` demande désormais au moins la moitié des attaquants (6 sur 12 échouait d'un).

### Unreal : menus (Claude, 14/12/2026)

- `UI/BrecheMenus` (Slate en C++, sans asset) reprend `main.gd` : accueil (camp de départ, difficulté, carte Pavillon seule pour l'instant), options (sensibilité, champ de vision, volume, résolution 3D, qualité ; enregistrées dans `GameUserSettings.ini`, section `Breche.Options`), commandes, crédits, choix de l'opérateur et de l'arme avant chaque manche, pause (Échap ou P), fin de match avec le tableau des joueurs. Derrière l'accueil, la caméra tourne lentement autour de la maison.
- Match : le score compte par équipe (`TeamScore`, 0 = celle du joueur). Avant, il comptait par camp, ce qui faussait la victoire à 4 après le changement de camp. Les noms sont fixés par équipe pour tout le match, avec des statistiques cumulées (`Stats`).
- Les menus sont désactivés avec `-BrecheTest` (sauf avec `-BrecheMenus`) et `-BrecheShowcase` : les tests de match restent inchangés.
- Retenu du patch de pause de Codex (`breche-unreal-pause-menu.patch`, non appliqué : il doublait la pause et la touche Échap) : remise à zéro des touches maintenues à l'ouverture de la pause, et Échap qui referme la pause.
- Test `-BrecheMenus` : 9 contrôles (chaque écran, deux manches lancées depuis l'écran d'opérateur, pause et reprise, fin de match, retour à l'accueil). Aperçu : `build/blender/ue_menus.png`.
- Reste à faire : vignettes des armes (Godot les rend en 3D), choix de l'apparition et du site (avec le lot des sites), les quatre autres cartes. `bots_move` reste instable (4 à 8 attaquants sur 12 bougent selon les passages) : des bots attaquants restent à leur apparition, à examiner.

### Unreal : tôle des renforts et gravats (patch de Codex, intégré par Claude, 14/12/2026)

- `breche-unreal-pavillon-visuals.patch` appliqué tel quel : `M_PavWall` affiche la tôle `painted_metal_shutter` du côté renforcé (paramètre `Reinforced` = ±1, comme `wall.gdshader`), le bord chauffé rougeoie (`EdgeHeat`) ; les ouvertures laissent jusqu'à 32 fragments décoratifs par mur au sol (instances de cube, sans collision), effacés par `Restore()`.
- Matériau régénéré seul avec `BRECHE_ONLY=wall_material` (voir `unreal/Tools/LOT_VISUEL_PAVILLON.md`), sans erreur.
- Vérifié en rendu : nouvelle vue `wall_reinforced` dans le test de match (un mur renforcé par les bots, vu du côté des défenseurs) et `wall_breach` pour les gravats. Les 12 contrôles passent.
- Reste : les gravats sont des cubes gris (matériau par défaut) ; leur donner la matière du mur. Les éclats physiques ne sont toujours pas portés.
- Build empaquetée : `Dim` renommé `DimText` dans les menus (masquait une déclaration d'un en-tête du moteur, erreur C4459 en compilation de jeu).

### Unreal : travail de l'agent Codex (spectateur, souris, préréglages, aperçu Riviera) et bots débloqués (Claude, 14/12/2026)

- Codex, directement dans le dépôt : spectateur après la mort (clic gauche / droit pour changer de coéquipier), souris brute sans lissage ni accélération, préréglages graphiques (résolution 3D, Lumen matériel seulement en Ultra, `BrecheSceneLook` : lampes retouchées, poussière dans les faisceaux), collision des portes limitée au vantail, ouverture à 90°, chute plus calme des corps, flamme de bouche en petite lumière (impacts et sang désactivés en attendant de vrais effets), aperçu de Riviera (`BrechePreviewMode`, `MapSources/`, `Maps/Previews/`), scripts de réparation. Relu par Claude : rien à corriger.
- Claude : les attaquants restaient à leur apparition. Le navmesh enregistré dans la carte ne couvrait que la maison (4 × 3 tuiles) et la génération dynamique ne reconstruit que les zones modifiées : `BeginPlay` du mode de jeu reconstruit tout. Les bots arrêtés par un combat ne repartaient jamais (but inchangé) et un but tombé dans un meuble échouait pour de bon : `IsStalled()` relance le déplacement, `Go()` projette le but sur le navmesh et oublie un but sans chemin.
- Tests : match 14/14 (`bots_move` : 8 attaquants sur 12, deux fois de suite), menus 12/12.
