# Crédits

Brèche est un jeu original. Tous les assets externes sont sous licence **CC0** (domaine public).

- **Poly Haven** (polyhaven.com) : modèles 3D (mobilier, voitures bâchées, lampadaires, caméras, accessoires), textures PBR (murs, sols, briques, bois, métal) et ciel HDRI.
- Modèles propres au projet, faits dans Blender par des scripts et exportés dans `assets/breche/` :
  - opérateurs (corps, squelette, animations) : `tools/blender/build_operator.py` ;
  - armes (formes et textures cuites) : `tools/blender/build_weapons.py` et `tools/blender/gunkit.py` ;
  - bras en vue subjective et leurs animations par arme : `tools/blender/build_fp.py` ;
  - gadgets, drone, bombe, désamorceur, équipement : `tools/blender/build_models.py`.
- Sons : synthétisés par le projet (`tools/gen_sounds.py`), aucun enregistrement extérieur.
- Moteur : Godot Engine 4.7 (licence MIT).
