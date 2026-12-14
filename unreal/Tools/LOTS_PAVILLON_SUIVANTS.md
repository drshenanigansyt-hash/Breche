# Pavillon : continuité des manches, gravats, acoustique et vérification

## Changements

- Les portes ouvertes ou cassées retrouvent leur état initial au changement de
  manche. Le test `door_restore` vérifie la désactivation puis la restauration
  d’une porte temporaire, hors de la carte.
- **N** écourte la préparation à trois secondes. **Tab** affiche les scores
  cumulés pendant la manche ; le tableau s’ouvre aussi à la fin de la manche.
- Les gravats décoratifs reprennent une palette adaptée au plâtre, à la brique,
  au bois ou au métal. Le nombre maximal de fragments et leur absence de
  collision sont conservés.
- Les pièces reçoivent une réverbération de proximité, légère pour les petites
  pièces et plus longue dans les grands espaces. Unreal applique la réverbération
  selon la position de l’auditeur ; ce n’est pas le routage par source de Godot.
- Le lanceur de tests Unreal contrôle les résultats écrits dans le journal, même
  si Unreal quitte avec le code 0. Un contrôle absent, un échec, un résumé
  manquant ou un délai dépassé fait échouer la commande.

## Préparer les assets dans Unreal 5.9

Compiler le module C++ puis, sur la machine de build, lancer ces deux opérations
en série depuis la racine du dépôt. Elles n’ont pas besoin d’un nouvel export
Godot. La première prépare uniquement `M_Grey` ; la seconde enregistre les
volumes audio dans le Pavillon, sans reconstruire sa géométrie. Vérifier que
le bon niveau est chargé et qu’il n’y a pas d’édition concurrente de la carte.

```powershell
$Editor = 'C:\Program Files\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$Project = (Resolve-Path .\unreal\Breche.uproject).Path
$Script = (Resolve-Path .\unreal\Tools\build_showcase.py).Path
$PreviousMode = $env:BRECHE_ONLY
try {
    foreach ($Mode in @('rubble_material', 'room_acoustics')) {
        $env:BRECHE_ONLY = $Mode
        & $Editor $Project -run=pythonscript "-script=$Script" -unattended -nullrhi -nosound
        if ($LASTEXITCODE -ne 0) { throw "Échec de ${Mode} : $LASTEXITCODE" }
    }
} finally {
    $env:BRECHE_ONLY = $PreviousMode
}
```

Si `ATT_Default` ne transmet pas de signal à la réverbération, activer
**Enable Reverb Send** sur cet asset avant de générer les volumes. Examiner les
journaux de l’éditeur et les références d’assets avant le prochain empaquetage.

## Recette

```powershell
python .\unreal\Tools\run_unreal_smoke.py --editor $Editor
```

Ce test ne lance pas de fenêtre de jeu ni de son. Pour valider les finitions
dans une session distincte, vérifier une porte remisée au début de la manche
suivante, essayer **N** en préparation puis **Tab** en jeu, comparer les gravats de deux matériaux et écouter le passage entre
l’extérieur, une petite pièce et un grand espace. Les tests à rendu nul ne
valident pas l’apparence ni l’acoustique.
