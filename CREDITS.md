# Crédits

Brèche est un jeu original. Tous les assets externes sont sous licence **CC0** (domaine public).

- **Poly Haven** (polyhaven.com) : modèles 3D (mobilier, voitures bâchées, lampadaires, caméras, accessoires), textures PBR (murs, sols, briques, bois, métal) et ciel HDRI (`farmland_overcast`, 4K).
- Modèles propres au projet, faits dans Blender par des scripts et exportés dans `assets/breche/` :
  - opérateurs (corps, squelette, animations) : `tools/blender/build_operator.py` ;
  - équipement porté par l'opérateur, cuit depuis des sources haute définition : `tools/blender/build_lot3.py` et `tools/blender/lot3_equipment.py` ;
  - tenues, visages et coiffures des six opérateurs : `tools/blender/build_lot4.py` et ses modules `lot4_*.py` ;
  - armes (formes et textures cuites) : `tools/blender/build_weapons.py` et `tools/blender/gunkit.py` ;
  - bras en vue subjective et leurs animations par arme : `tools/blender/build_fp.py` ;
  - gadgets, drone, bombe, désamorceur, équipement : `tools/blender/build_models.py` ;
  - effets (flammes de bouche, étincelles, éclats) : `tools/blender/build_fx.py` ;
  - décor de la maison (salle de bain, plafonniers, radiateurs, prises, interrupteurs, cadres avec illustration procédurale, rideaux, lampes) : `tools/blender/build_decor.py`.
- Le Pavillon, son tracé de circulation, ses encadrements, garde-corps et surfaces de rupture sont générés par les scripts dans `scripts/map/`. Les marques d'impact, les nuages de poussière et la corde de rappel sont générés dans Godot.
- Sons synthétisés par le projet (`tools/gen_sounds.py`).
- Moteur : Godot Engine 4.7 (licence MIT).
