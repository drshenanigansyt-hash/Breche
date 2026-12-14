# Pavillon : correctifs jeu et rendu

- Effet de départ : une seule lumière chaude, brève et sans ombres, à la place du double nuage blanc générique. Les marques et sons de surface restent actifs ; les particules génériques d'impact/sang sont désactivées en attendant des effets dédiés.
- Verre des optiques : les seules surfaces de lentille deviennent translucides ; le réticule et le boîtier ne changent pas.
- Portes : rotation plafonnée à 90°, collision ajustée au panneau sans les poignées, sens de rotation repris de Godot.
- Souris : l'entrée de l'axe reste à gain 1 avant les calculs du jeu ; le maximum passe de 0,80 à 2,40, sans effacer le choix enregistré.
- Graphismes : Haute garde Lumen et les ombres virtuelles à 85 % de résolution interne par défaut. Ultra rétablit les réglages d'éclairage plus lourds et le lancer de rayons matériel sur une carte compatible ; une résolution choisie manuellement est conservée.
- Ragdolls : limite le mouvement initial, évite l'impulsion sur chaque os et conserve la collision des corps avec le décor.

Après compilation de BrecheEditor, exécuter séquentiellement `repair_optic_glass.py`
puis `repair_pavillon_door_swings.py` via UnrealEditor-Cmd.exe
(`-run=pythonscript -script=<chemin absolu> -unattended -nullrhi -nosound`).
Le script portes contrôle l'identité et la position des panneaux avant de sauvegarder.
Il faut l'export d'origine de Pavillon dans `build/ue_src/pavillon/pavillon.json`.

Recompiler et empaqueter Win64. Vérifier les quatre optiques, un couloir sombre,
plusieurs ouvertures de portes, des corps qui se stabilisent, et la souris entre
0,12 et 2,40. Mesurer le temps d'image à caméra égale sur Haute et Ultra ;
un test sans rendu ne mesure pas les FPS.
