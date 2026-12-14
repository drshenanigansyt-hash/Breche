# Portage des cartes : export Godot et import de la coque

Le portage conserve les identifiants `pavillon`, `riviera`, `depot`,
`meridien` et `canopee`. L'ancienne commande sans argument exporte toujours
Pavillon. Les autres cartes exigent la version Godot qui les contient
(`House.configure`, `venues.gd`, `campus.gd` et leurs ressources originales).

```powershell
godot --headless --path . res://unreal/Tools/godot/dump_pavillon.tscn -- --map=riviera
python unreal/Tools/map_export.py riviera
$env:BRECHE_MAP = "riviera"
$script = (Resolve-Path unreal/Tools/import_showcase.py).Path
& "<UnrealEditor-Cmd.exe>" (Resolve-Path unreal/Breche.uproject).Path -run=pythonscript "-script=$script" -unattended -nullrhi -nosound
Remove-Item Env:BRECHE_MAP
```

Chaque export écrit sa propre coque GLB, ses éventuels lots d'instances et
son manifeste, dans `build/ue_src/<id>/`. Le manifeste donne aussi les pièces,
étages, limites, départs, sites, caméras et vides de plancher. Un export
incomplet ne publie pas de manifeste. Le précontrôle refuse les GLB manquants
et les références de pièces invalides avant d'importer.

Pour les quatre nouvelles cartes, l'import ci-dessus pose uniquement la
coque et les lots d'instances sous `/Game/Breche/MapSources/<id>`, sans toucher
aux dossiers de Pavillon. Il ne crée ni niveau jouable, ni matériaux de
carte, ni acteurs interactifs. L'importeur historique de Pavillon reste
inchangé dans sa portée.

## Vérifié

Godot 4.7.2 et le validateur ont accepté les cinq exports. Pavillon donne
119 panneaux et 198 placements de modèles, comme dans la version précédente.
Riviera : 22 pièces, 2 sites, 240 panneaux ; Dépôt : 22, 2, 234 ;
Méridien : 42, 4, 548 ; Canopée : 42, 4, 552. Pour le test de la géométrie
des deux dernières cartes, les deux images de panorama absentes du dossier
de référence ont été remplacées dans une copie de test uniquement, jamais
dans le patch ni dans les ressources livrées. Réexporter avec les originaux.
L'import Unreal et le rendu des nouvelles cartes restent à vérifier.
