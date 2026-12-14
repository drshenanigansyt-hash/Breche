# Pavillon : caméra spectateur

Après l'élimination, la caméra suit un coéquipier vivant en vue externe.
Souris : orbite horizontale ; clic gauche/droit : coéquipier suivant/précédent.
Si la cible est éliminée, la caméra passe à un autre coéquipier. Sans cible,
elle reste au point de vue de l'élimination (plutôt que de monter au-dessus du
corps comme dans Godot). La manche suivante rétablit la première personne.

Patch de code basé sur `3418d1b` ; aucun asset ni export Godot à régénérer.

1. Appliquer le patch, puis compiler le projet Unreal comme d'habitude.
2. Exécuter le test silencieux des menus :
   `python unreal/Tools/run_unreal_smoke.py --editor "<chemin vers UnrealEditor-Cmd.exe>" --suite menus`.
   `menu_spectate` contrôle la sélection initiale, les boucles dans les deux sens,
   le changement automatique de cible et l'invisibilité des bras.
   `menu_spectate_reset` vérifie le retour à la première personne.
3. En jeu avec rendu : après une élimination, tourner autour d'un coéquipier
   proche d'un mur, d'une porte et d'un angle ; vérifier que la caméra se
   rapproche sans traverser l'obstacle. Essayer les deux clics, la pause et
   Tab, puis vérifier que le HUD affiche le nom du coéquipier suivi.

Le lanceur Python a été testé en environnement sans Unreal ; les contrôles
dans le moteur et le rendu restent à exécuter.
