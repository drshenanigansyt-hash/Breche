class_name Catalog
extends RefCounted
## Weapons, operators and gadgets. Every name here is original to this game.

enum Side { ATTACK, DEFENSE }

## model: "q:<name>" = Quaternius gun FBX, "ph:<name>" = Poly Haven glTF.
## spread/recoil in degrees, rpm = rounds per minute, range = metres before damage falloff.
## drift: the pattern of sustained fire, where the muzzle wanders sideways (x recoil_h per shot), one
## value per 8 shots: the same every spray, so it can be learnt and pulled against.
const WEAPONS := {
	"fa9": {
		"name": "FA-9", "kind": "Fusil d'assaut", "length": 0.88,
		"damage": 41.0, "rpm": 740.0, "mag": 30, "reserve": 150, "reload": 2.5, "auto": true,
		"pellets": 1, "spread": 1.6, "ads_spread": 0.15, "recoil": 0.55, "recoil_h": 0.28,
		"range": 32.0, "wall_damage": 1.0, "zoom": 1.4, "sound": "shot_rifle", "drift": [0.25, 0.9, -0.75, 0.5],
	},
	"k21": {
		"name": "K-21", "kind": "Carabine bullpup", "length": 0.78,
		"damage": 37.0, "rpm": 820.0, "mag": 30, "reserve": 150, "reload": 2.3, "auto": true,
		"pellets": 1, "spread": 1.5, "ads_spread": 0.12, "recoil": 0.45, "recoil_h": 0.3,
		"range": 30.0, "wall_damage": 1.0, "zoom": 1.5, "sound": "shot_rifle", "drift": [-0.2, -0.85, 0.65, -0.4],
	},
	"pm45": {
		"name": "PM-45", "kind": "Pistolet-mitrailleur", "length": 0.62,
		"damage": 31.0, "rpm": 880.0, "mag": 32, "reserve": 160, "reload": 2.1, "auto": true,
		"pellets": 1, "spread": 1.4, "ads_spread": 0.2, "recoil": 0.4, "recoil_h": 0.32,
		"range": 20.0, "wall_damage": 0.8, "zoom": 1.25, "sound": "shot_smg", "drift": [0.4, -0.7, 0.85, -0.55],
	},
	"cal12": {
		"name": "Calibre 12", "kind": "Fusil à pompe", "length": 0.95,
		"damage": 18.0, "rpm": 75.0, "mag": 7, "reserve": 35, "reload": 3.4, "auto": false,
		"pellets": 8, "spread": 4.5, "ads_spread": 3.2, "recoil": 3.2, "recoil_h": 0.8,
		"range": 9.0, "wall_damage": 2.5, "zoom": 1.15, "sound": "shot_shotgun", "drift": [0.0],
	},
	"v762": {
		"name": "Verrou 7.62", "kind": "Fusil à verrou", "length": 1.05,
		"damage": 95.0, "rpm": 48.0, "mag": 5, "reserve": 30, "reload": 3.0, "auto": false,
		"pellets": 1, "spread": 3.0, "ads_spread": 0.0, "recoil": 3.5, "recoil_h": 0.4,
		"range": 60.0, "wall_damage": 2.0, "zoom": 2.6, "sound": "shot_heavy", "drift": [0.0],
	},
	"p9": {
		"name": "P-9", "kind": "Pistolet", "length": 0.21,
		"damage": 34.0, "rpm": 400.0, "mag": 15, "reserve": 60, "reload": 1.7, "auto": false,
		"pellets": 1, "spread": 1.2, "ads_spread": 0.2, "recoil": 1.1, "recoil_h": 0.3,
		"range": 15.0, "wall_damage": 0.7, "zoom": 1.2, "sound": "shot_pistol", "drift": [0.15],
	},
	"m44": {
		"name": "Massue .44", "kind": "Revolver", "length": 0.3,
		"damage": 62.0, "rpm": 150.0, "mag": 6, "reserve": 30, "reload": 2.6, "auto": false,
		"pellets": 1, "spread": 1.4, "ads_spread": 0.15, "recoil": 2.6, "recoil_h": 0.5,
		"range": 20.0, "wall_damage": 1.5, "zoom": 1.25, "sound": "shot_heavy", "drift": [-0.2],
	},
}

## gadget ids: see GADGETS. armor 1..3 (health), speed 1..3.
## look: the character in operator.glb (meshes Gear_<look>, Head_<look>); body: "M" or "F", "" for either.
const OPERATORS := {
	"torche": {
		"look": "torche", "body": "M",
		"name": "TORCHE", "side": Side.ATTACK, "armor": 2, "speed": 2, "color": Color(0.95, 0.45, 0.1),
		"primaries": ["fa9", "cal12"], "secondaries": ["p9"],
		"unique": "lance", "unique_count": 1, "extra": "breach", "extra_count": 2,
		"bio": "Spécialiste de l'ouverture lourde. Sa lance thermique découpe même les murs renforcés.",
	},
	"radar": {
		"look": "radar", "body": "F",
		"name": "RADAR", "side": Side.ATTACK, "armor": 1, "speed": 3, "color": Color(0.2, 0.8, 0.95),
		"primaries": ["k21", "v762"], "secondaries": ["m44"],
		"unique": "sonar", "unique_count": 2, "extra": "frag", "extra_count": 2,
		"bio": "Éclaireuse rapide. Ses balises sonar révèlent les défenseurs à travers les murs.",
	},
	"recrue_atk": {
		"look": "recrue", "body": "",
		"name": "RECRUE", "side": Side.ATTACK, "armor": 2, "speed": 2, "color": Color(0.6, 0.65, 0.7),
		"primaries": ["fa9", "k21", "cal12"], "secondaries": ["p9"],
		"unique": "breach", "unique_count": 1, "extra": "smoke", "extra_count": 2,
		"bio": "Polyvalent, sans gadget spécial. Une charge de brèche en plus et deux fumigènes.",
	},
	"rempart": {
		"look": "rempart", "body": "M",
		"name": "REMPART", "side": Side.DEFENSE, "armor": 3, "speed": 1, "color": Color(0.85, 0.75, 0.2),
		"primaries": ["pm45", "cal12"], "secondaries": ["p9"],
		"unique": "shield", "unique_count": 2, "extra": "wire", "extra_count": 2,
		"bio": "Ingénieur blindé. Renforce deux fois plus vite, apporte 4 renforts et pose des boucliers.",
	},
	"grelot": {
		"look": "grelot", "body": "F",
		"name": "GRELOT", "side": Side.DEFENSE, "armor": 2, "speed": 2, "color": Color(0.85, 0.25, 0.3),
		"primaries": ["pm45", "cal12"], "secondaries": ["m44"],
		"unique": "tripwire", "unique_count": 3, "extra": "impact", "extra_count": 2,
		"bio": "Piégeuse. Ses fils d'alarme sonnent et trahissent les attaquants qui passent.",
	},
	"recrue_def": {
		"look": "recrue", "body": "",
		"name": "RECRUE", "side": Side.DEFENSE, "armor": 2, "speed": 2, "color": Color(0.6, 0.65, 0.7),
		"primaries": ["pm45", "cal12", "k21"], "secondaries": ["p9"],
		"unique": "wire", "unique_count": 1, "extra": "impact", "extra_count": 2,
		"bio": "Polyvalent, sans gadget spécial. Un barbelé en plus.",
	},
}

const GADGETS := {
	"lance": {"name": "Lance thermique", "hint": "Posez-la sur un mur, même renforcé : 5 s plus tard, il est ouvert."},
	"sonar": {"name": "Balise sonar", "hint": "Lancez-la : elle révèle les ennemis à 9 m pendant 9 s."},
	"breach": {"name": "Charge de brèche", "hint": "Posez sur un mur ou une barricade, puis réappuyez pour faire sauter."},
	"frag": {"name": "Grenade", "hint": "Explose 3 s après le lancer."},
	"shield": {"name": "Bouclier déployable", "hint": "Couvert pare-balles posé devant vous."},
	"wire": {"name": "Barbelés", "hint": "Ralentit fortement les attaquants qui le traversent."},
	"tripwire": {"name": "Fil d'alarme", "hint": "À poser dans une porte : sonne et révèle l'attaquant qui passe."},
	"impact": {"name": "Grenade d'impact", "hint": "Explose au contact : ouvre les murs fragiles."},
	"smoke": {"name": "Fumigène", "hint": "Un épais nuage pendant 18 s : personne ne voit au travers."},
}

const ATTACK_ROSTER := ["torche", "radar", "recrue_atk"]
const DEFENSE_ROSTER := ["rempart", "grelot", "recrue_def"]
const BOT_NAMES := ["Lynx", "Orage", "Silex", "Cobalt", "Brume", "Faucon", "Givre", "Tison", "Zinc", "Ardoise", "Mistral", "Pivert"]


static func health_for(armor: int) -> float:
	return [100.0, 100.0, 115.0, 130.0][armor]


static func speed_for(speed: int) -> float:
	return [1.0, 0.94, 1.02, 1.1][speed]


static func roster(side: int) -> Array:
	return ATTACK_ROSTER if side == Side.ATTACK else DEFENSE_ROSTER
