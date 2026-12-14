# Souris : réglage et vérification

Le même chiffre dans les options donne environ deux fois moins de rotation
qu'avant, et le curseur permet de descendre à 0,01 ou de remonter jusqu'à 0,80.
Par exemple, 0,12 est le nouveau point de départ ; 0,24 retrouve le coefficient
en vue normale d'avant le patch. Le réglage sauvegardé n'est pas effacé.
La vitesse évolue avec la transition de visée plutôt que de sauter à mi-chemin.

Sur une nouvelle exécution (hors de l'éditeur de préférence), essayer 0,12.
Faire un déplacement latéral d'environ 10 cm, puis le répéter lentement et
rapidement, à deux limites d'images par seconde différentes. L'angle doit
rester proche pour une distance identique, quel que soit le champ de vision
en vue normale. Refaire le mouvement en passant en visée et en en sortant :
le changement doit être progressif. Vérifier que le réglage survit au
redémarrage. Le test C++ autonome couvre les coefficients et les bornes, pas
la chaîne d'entrée du moteur ni le comportement du pilote de la souris.
