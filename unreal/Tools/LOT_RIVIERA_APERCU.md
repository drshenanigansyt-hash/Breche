# Riviera : première visite visuelle dans Unreal

Ce lot s'ajoute à `breche-unreal-four-map-exports.patch`. Utiliser la version
locale de Godot qui contient les quatre cartes et leurs ressources originales.
Aucun fichier de la carte Pavillon, des menus ou du packaging n'est remplacé.
Les nouveaux assets vont dans `/Game/Breche/MapSources/riviera`, et la visite
dans `/Game/Breche/Maps/Previews/RivieraPreview`.

Depuis la racine du dépôt, après avoir compilé la cible `BrecheEditor` :

```powershell
godot --headless --path . res://unreal/Tools/godot/dump_pavillon.tscn -- --map=riviera
python unreal/Tools/riviera_preview.py
$ue = "C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$project = (Resolve-Path unreal/Breche.uproject).Path
$importer = (Resolve-Path unreal/Tools/import_riviera_preview.py).Path
$builder = (Resolve-Path unreal/Tools/build_riviera_preview.py).Path
& $ue $project -run=pythonscript "-script=$importer" -unattended -AllowCommandletRendering -RenderOffscreen -nosound -log
# Vérifier le message « Riviera import complete » avant de construire.
& $ue $project -run=pythonscript "-script=$builder" -unattended -SCCProvider=None -nullrhi -nosound -log
# Vérifier le message « Riviera preview saved ».
```

Ouvrir ensuite **RivieraPreview** dans l'éditeur et piloter l'une des six
caméras sous **Vues_Godot**. Play démarre la visite depuis le parvis, avec
un mode de visite sans match Brèche. F2 change de caméra, F1 reprend le vol.
Les panneaux gardent leurs données mais régénèrent leur géométrie à l'ouverture
en jeu, sans sauvegarder les collisions temporaires qui bloquaient le commandlet. Comparer les pièces, les
sols et les matériaux des façades sous les angles d'origine avant de
l'ajouter au jeu. Les panneaux reprennent les ouvertures exportées et les
35 portes leur position, leurs dimensions et leur sens d'ouverture.

Le décor réutilise les GLB d'origine, non Nanite pour ne pas imposer le
même traitement à tous les matériaux transparents. Les murs, sols et
plafonds réutilisent les shaders Pavillon avec leurs propres paramètres
et textures, dans des instances propres à Riviera. Les traces de saleté
et le ciel utilisent l'adaptation Unreal existante, pas les pixels exacts
de Godot. Le décor n'a pas encore de collision de jeu, les portes ne sont
pas interactives en visite, et il n'y a pas de sélection de carte, de
navigation des bots ou d'objectifs de match.

L'importeur saute les assets de Riviera présents. Après un changement des
sources, valider dans une copie propre ou réimporter les assets Riviera
concernés dans l'éditeur. Pour rafraîchir la visite construite, définir
`BRECHE_REBUILD_PREVIEW=1` uniquement pour la commande du builder : il
remplace les acteurs qu'il a générés mais préserve les ajouts manuels.
Si un premier essai échoue après création du niveau vide, supprimer
seulement cet aperçu vide avant de retenter; sans balises d'appartenance,
le builder refuse d'écraser le niveau.

Précontrôle exécuté avec le vrai export Riviera : 27 matériaux référencés
par la coque, 267 définitions, 9 jeux de textures, 38 GLB de décor pour
389 placements, 240 panneaux, 35 portes, 6 vues. Les scripts Python et
leurs tests ont été exécutés hors Unreal. L'import Interchange et le niveau
.UMAP ont aussi été générés sous Unreal 5.9 sur Windows. Pour un exécutable,
inclure les deux niveaux au cook :

~~~text
-map=/Game/Breche/Maps/Pavillon+/Game/Breche/Maps/Previews/RivieraPreview
~~~

Lancer la visite avec `Breche.exe /Game/Breche/Maps/Previews/RivieraPreview`.
Le paramètre `-BrechePreviewTest` capture automatiquement les six vues, puis
quitte; `-BrechePreviewOutput=<dossier>` sélectionne le dossier des PNG.
