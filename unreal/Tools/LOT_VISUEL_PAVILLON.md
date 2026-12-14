# Pavillon : renforts et gravats visuels

Deux finitions du portage Unreal, séparées des menus et sans modification des
règles du match :

- La tôle reprend les textures de métal déjà importées. Seul le côté renforcé
  change d’aspect. Le bord métallique peut reprendre la chaleur déjà transmise
  par le jeu.
- Les ouvertures assez grandes laissent des fragments décoratifs sur un sol
  plat. Ils n’ont ni collision ni effet sur la navigation et sont effacés entre
  les manches. Les éclats physiques et les décalques de poussière restent à part.

## Intégration

Compiler le module C++ pour les gravats. Pour la tôle, régénérer uniquement
`M_PavWall`. Depuis la racine du dépôt, sur la machine de build Unreal, adapter
le chemin de l’éditeur si nécessaire et ne pas lancer deux commandlets en même
temps :

```powershell
$Editor = 'C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$Project = (Resolve-Path .\unreal\Breche.uproject).Path
$Script = (Resolve-Path .\unreal\Tools\build_showcase.py).Path
$PreviousMode = $env:BRECHE_ONLY
try {
    $env:BRECHE_ONLY = 'wall_material'
    & $Editor $Project -run=pythonscript "-script=$Script" -unattended -nullrhi -nosound
    if ($LASTEXITCODE -ne 0) { throw "Échec de la génération du matériau : $LASTEXITCODE" }
} finally {
    $env:BRECHE_ONLY = $PreviousMode
}
```

Le script ne reconstruit pas la carte et n’a pas besoin d’un nouvel export
Godot. Vérifier dans le journal que la compilation du matériau n’a pas
d’erreur et que `M_PavWall` est le seul asset volontairement sauvegardé.

## Vérification en jeu

Comparer le même mur avant et après le renfort, des deux côtés. Vérifier que
le côté non renforcé conserve son revêtement. Sur une ouverture déjà prise en
charge par le jeu, vérifier que les fragments reposent au sol, ne bloquent pas
le déplacement et disparaissent à la manche suivante. Les tests sans rendu
ne vérifient pas ces effets.
