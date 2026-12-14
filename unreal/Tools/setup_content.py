"""Sets up the imported content (Unreal editor Python, rerunnable, after import_assets.py):

- PHYS_Operator, the ragdoll of CharacterVisual.RAGDOLL (UBrecheEditorTools.BuildRagdoll, C++);
- ABP_Operator and ABP_Arms: Animation Blueprints on UBrecheOperatorAnim / UBrecheArmsAnim, which evaluate
  the clips in code; the blueprints only list the clips;
- M_Tint and MI_Tint_* on the Tint_Main / Tint_Accent / Tint_Suit slots (team colours set by the C++);
- ATT_Default (attenuation with occlusion), PM_Wood / PM_Tile / PM_Concrete / PM_Grass;
- M_BulletHole and one decal instance per surface, M_Sky, minimal Niagara effects;
- the [/Script/Breche.BrecheSettings] section of Config/DefaultGame.ini.

	UnrealEditor-Cmd.exe unreal/Breche.uproject -run=pythonscript -script=unreal/Tools/setup_content.py
		-unattended -nosplash -nullrhi -nosound
"""
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
BASE = "/Game/Breche"
OP = f"{BASE}/Characters/Operator"
ARMS = f"{BASE}/Characters/Arms"
MAT = f"{BASE}/Materials"
FX = f"{BASE}/FX"
WEAPONS = ["cal12", "fa9", "k21", "m44", "p9", "pm45", "v762"]
PROPS = ["door", "smoke", "frag", "impact", "breach_pack", "breach_strip", "breach_detonator", "lance",
	"sonar", "shield", "wire", "tripwire_emitter", "drone", "bomb", "defuser", "fx_casing", "fx_shell"]

assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary


def log(msg):
	unreal.log(f"BRECHE {msg}")


def fresh(path, cls, factory):
	"""The asset at `path`: an earlier run's copy is reused (emptied when it is a material; deleting and
	recreating fails while the package is still in memory), else a new one."""
	if assets.does_asset_exist(path):
		a = assets.load_asset(path)
		if isinstance(a, unreal.Material):
			mel.delete_all_material_expressions(a)
		return a
	folder, name = path.rsplit("/", 1)
	return tools.create_asset(name, folder, cls, factory)


def compile_material(m):
	"""Without a renderer (-nullrhi) materials compile when first loaded with one instead."""
	try:
		mel.recompile_material(m)
	except RuntimeError:
		pass


def save(*objs):
	for o in objs:
		assets.save_loaded_asset(o, False)


# ------------------------------------------------------------------ characters

def ragdoll():
	mesh = assets.load_asset(f"{OP}/SK_Operator")
	pa = unreal.BrecheEditorTools.build_ragdoll(mesh, f"{OP}/PHYS_Operator")
	save(pa, mesh)
	log(f"ragdoll {pa.get_path_name() if pa else None}")


def clips(folder):
	out = {}
	for p in assets.list_assets(f"{folder}/Anims", recursive=False, include_folder=False):
		a = assets.load_asset(p)
		if isinstance(a, unreal.AnimSequenceBase):
			out[a.get_name()] = a
	return out


def anim_blueprint(path, skeleton, parent, clip_folder):
	f = unreal.AnimBlueprintFactory()
	f.set_editor_property("target_skeleton", skeleton)
	f.set_editor_property("parent_class", parent)
	bp = fresh(path, unreal.AnimBlueprint, f)
	unreal.BlueprintEditorLibrary.compile_blueprint(bp)
	cdo = unreal.get_default_object(bp.generated_class())
	table = clips(clip_folder)
	cdo.set_editor_property("clips", table)
	unreal.BlueprintEditorLibrary.compile_blueprint(bp)
	save(bp)
	log(f"{path}: {len(table)} clips")
	return bp


def anim_blueprints():
	op = assets.load_asset(f"{OP}/SK_Operator")
	arms = assets.load_asset(f"{ARMS}/SK_Arms")
	anim_blueprint(f"{OP}/ABP_Operator", op.get_editor_property("skeleton"), unreal.BrecheOperatorAnim, OP)
	anim_blueprint(f"{ARMS}/ABP_Arms", arms.get_editor_property("skeleton"), unreal.BrecheArmsAnim, ARMS)


# ------------------------------------------------------------------ materials

def expr(mat, cls, x, y):
	return mel.create_material_expression(mat, cls, x, y)


def tex_param(mat, name, default, x, y, sampler=None):
	t = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
	t.set_editor_property("parameter_name", name)
	t.set_editor_property("texture", unreal.load_asset(default))
	if sampler is not None:
		t.set_editor_property("sampler_type", sampler)
	return t


def neutral_linear_texture():
	path = f"{MAT}/T_TintNeutralLinear"
	if assets.does_asset_exist(path):
		t = assets.load_asset(path)
	else:
		t = assets.duplicate_asset("/Engine/EngineResources/WhiteSquareTexture", path)
	if not isinstance(t, unreal.Texture2D):
		raise RuntimeError(f"Unable to create neutral packed texture: {path}")
	if t.get_editor_property("srgb"):
		t.set_editor_property("srgb", False)
		if not assets.save_loaded_asset(t, False):
			raise RuntimeError(f"Unable to save: {path}")
	elif not assets.save_loaded_asset(t, True):
		raise RuntimeError(f"Unable to save: {path}")
	return path

def master_tint():
	"""Team colour over the baked maps: BaseColor = Color x greyscale albedo x Gain (Godot _tinted keeps a
	neutral colour map under the tint, scaled so its mean comes out as the tint)."""
	m = fresh(f"{MAT}/M_Tint", unreal.Material, unreal.MaterialFactoryNew())
	color = expr(m, unreal.MaterialExpressionVectorParameter, -800, -200)
	color.set_editor_property("parameter_name", "Color")
	color.set_editor_property("default_value", unreal.LinearColor(0.5, 0.5, 0.45, 1))
	gain = expr(m, unreal.MaterialExpressionScalarParameter, -800, 0)
	gain.set_editor_property("parameter_name", "Gain")
	gain.set_editor_property("default_value", 2.0)
	base = tex_param(m, "BaseColorTexture", "/Engine/EngineResources/WhiteSquareTexture", -800, 150)
	grey = expr(m, unreal.MaterialExpressionDesaturation, -500, 150)
	mel.connect_material_expressions(base, "RGB", grey, "")
	mul1 = expr(m, unreal.MaterialExpressionMultiply, -300, -100)
	mel.connect_material_expressions(color, "", mul1, "A")
	mel.connect_material_expressions(grey, "", mul1, "B")
	mul2 = expr(m, unreal.MaterialExpressionMultiply, -150, -100)
	mel.connect_material_expressions(mul1, "", mul2, "A")
	mel.connect_material_expressions(gain, "", mul2, "B")
	mel.connect_material_property(mul2, "", unreal.MaterialProperty.MP_BASE_COLOR)
	normal = tex_param(m, "NormalTexture", "/Engine/EngineMaterials/DefaultNormal", -800, 450, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
	mel.connect_material_property(normal, "RGB", unreal.MaterialProperty.MP_NORMAL)
	orm = tex_param(m, "MetallicRoughnessTexture", neutral_linear_texture(), -800, 750, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
	rough = expr(m, unreal.MaterialExpressionScalarParameter, -500, 650)
	rough.set_editor_property("parameter_name", "Roughness")
	rough.set_editor_property("default_value", 0.85)
	rmul = expr(m, unreal.MaterialExpressionMultiply, -300, 700)
	mel.connect_material_expressions(orm, "G", rmul, "A")
	mel.connect_material_expressions(rough, "", rmul, "B")
	mel.connect_material_property(rmul, "", unreal.MaterialProperty.MP_ROUGHNESS)
	mel.connect_material_property(orm, "B", unreal.MaterialProperty.MP_METALLIC)
	m.set_editor_property("used_with_skeletal_mesh", True)
	compile_material(m)
	save(m)
	return m


def texture_of(mi, kind):
	"""A texture of the imported glTF material instance: kind 'BaseColor', 'Normal' or 'MetallicRoughness'."""
	if not isinstance(mi, unreal.MaterialInstance):
		return None
	for name in mel.get_texture_parameter_names(mi.get_base_material()):
		if kind.lower() in str(name).lower():
			t = mel.get_material_instance_texture_parameter_value(mi, name)
			if t:
				return t
	return None


def tint_slots(mesh_path, master):
	mesh = assets.load_asset(mesh_path)
	folder = mesh_path.rsplit("/", 1)[0]
	mats = list(mesh.get_editor_property("materials"))
	done = []
	for i, slot in enumerate(mats):
		name = str(slot.get_editor_property("material_slot_name"))
		if not name.startswith("Tint_"):
			continue
		old = slot.get_editor_property("material_interface")
		mi = fresh(f"{folder}/MI_{name}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
		mi.set_editor_property("parent", master)
		for kind, param in (("BaseColor", "BaseColorTexture"), ("Normal", "NormalTexture"), ("MetallicRoughness", "MetallicRoughnessTexture")):
			t = texture_of(old, kind)
			if t:
				mel.set_material_instance_texture_parameter_value(mi, param, t)
		mel.update_material_instance(mi)
		save(mi)
		slot.set_editor_property("material_interface", mi)
		mats[i] = slot
		done.append(name)
	mesh.set_editor_property("materials", mats)
	save(mesh)
	log(f"tint {mesh_path}: {done}")


def bullet_hole():
	m = fresh(f"{MAT}/M_BulletHole", unreal.Material, unreal.MaterialFactoryNew())
	m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
	m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
	uv = expr(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
	center = expr(m, unreal.MaterialExpressionConstant2Vector, -900, 150)
	center.set_editor_property("r", 0.5)
	center.set_editor_property("g", 0.5)
	core = expr(m, unreal.MaterialExpressionSphereMask, -600, 0)
	core.set_editor_property("attenuation_radius", 0.22)
	core.set_editor_property("hardness_percent", 70.0)
	mel.connect_material_expressions(uv, "", core, "A")
	mel.connect_material_expressions(center, "", core, "B")
	ring = expr(m, unreal.MaterialExpressionSphereMask, -600, 250)
	ring.set_editor_property("attenuation_radius", 0.48)
	ring.set_editor_property("hardness_percent", 20.0)
	mel.connect_material_expressions(uv, "", ring, "A")
	mel.connect_material_expressions(center, "", ring, "B")
	rim = expr(m, unreal.MaterialExpressionVectorParameter, -600, -250)
	rim.set_editor_property("parameter_name", "Rim")
	rim.set_editor_property("default_value", unreal.LinearColor(0.35, 0.33, 0.3, 1))
	dark = expr(m, unreal.MaterialExpressionConstant3Vector, -600, -400)
	dark.set_editor_property("constant", unreal.LinearColor(0.02, 0.018, 0.016, 1))
	lerp = expr(m, unreal.MaterialExpressionLinearInterpolate, -300, -250)
	mel.connect_material_expressions(rim, "", lerp, "A")
	mel.connect_material_expressions(dark, "", lerp, "B")
	mel.connect_material_expressions(core, "", lerp, "Alpha")
	mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)
	opacity = expr(m, unreal.MaterialExpressionMax, -300, 100)
	mel.connect_material_expressions(core, "", opacity, "A")
	ringw = expr(m, unreal.MaterialExpressionMultiply, -450, 250)
	mel.connect_material_expressions(ring, "", ringw, "A")
	half = expr(m, unreal.MaterialExpressionConstant, -600, 450)
	half.set_editor_property("r", 0.6)
	mel.connect_material_expressions(half, "", ringw, "B")
	mel.connect_material_expressions(ringw, "", opacity, "B")
	mel.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY)
	rough = expr(m, unreal.MaterialExpressionConstant, -300, 300)
	rough.set_editor_property("r", 0.9)
	mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
	compile_material(m)
	save(m)
	rims = {"plaster": (0.55, 0.53, 0.5), "wood": (0.33, 0.2, 0.1), "tile": (0.45, 0.45, 0.45),
		"masonry": (0.4, 0.22, 0.16), "metal": (0.25, 0.25, 0.27)}
	out = {}
	for surface, c in rims.items():
		mi = fresh(f"{MAT}/MI_BulletHole_{surface}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
		mi.set_editor_property("parent", m)
		mel.set_material_instance_vector_parameter_value(mi, "Rim", unreal.LinearColor(c[0], c[1], c[2], 1))
		mel.update_material_instance(mi)
		save(mi)
		out[surface] = mi
	return out


def sky_material():
	"""The HDRI on a sky dome: unlit, seen from inside, sampled along the view direction."""
	m = fresh(f"{MAT}/M_Sky", unreal.Material, unreal.MaterialFactoryNew())
	m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
	m.set_editor_property("two_sided", True)
	cam = expr(m, unreal.MaterialExpressionCameraVectorWS, -700, 0)
	neg = expr(m, unreal.MaterialExpressionMultiply, -500, 0)
	mel.connect_material_expressions(cam, "", neg, "A")
	minus = expr(m, unreal.MaterialExpressionConstant, -700, 150)
	minus.set_editor_property("r", -1.0)
	mel.connect_material_expressions(minus, "", neg, "B")
	cube = expr(m, unreal.MaterialExpressionTextureSampleParameterCube, -300, 0)
	cube.set_editor_property("parameter_name", "Sky")
	cube.set_editor_property("texture", assets.load_asset(f"{BASE}/Environment/HDR_FarmlandOvercast"))
	mel.connect_material_expressions(neg, "", cube, "UVs")
	mel.connect_material_property(cube, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
	compile_material(m)
	save(m)
	return m


def physical_materials():
	out = {}
	for name, friction in (("Wood", 0.7), ("Tile", 0.5), ("Concrete", 0.8), ("Grass", 0.9)):
		pm = fresh(f"{MAT}/PM_{name}", unreal.PhysicalMaterial, unreal.PhysicalMaterialFactoryNew())
		pm.set_editor_property("friction", friction)
		save(pm)
		out[name] = pm
	return out


def grey_materials():
	"""Flat greybox materials for the map: one per floor surface, walls, ground."""
	m = fresh(f"{MAT}/M_Grey", unreal.Material, unreal.MaterialFactoryNew())
	mel.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
	color = expr(m, unreal.MaterialExpressionVectorParameter, -400, 0)
	color.set_editor_property("parameter_name", "Color")
	color.set_editor_property("default_value", unreal.LinearColor(0.5, 0.5, 0.5, 1))
	mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
	rough = expr(m, unreal.MaterialExpressionScalarParameter, -400, 200)
	rough.set_editor_property("parameter_name", "Roughness")
	rough.set_editor_property("default_value", 0.85)
	mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
	compile_material(m)
	save(m)
	colors = {"Wood": (0.42, 0.3, 0.2), "Tile": (0.62, 0.64, 0.64), "Concrete": (0.36, 0.36, 0.35),
		"Grass": (0.17, 0.26, 0.1), "Wall": (0.72, 0.7, 0.66), "Brick": (0.5, 0.26, 0.2), "Roof": (0.3, 0.17, 0.14),
		"Road": (0.16, 0.16, 0.17)}
	for name, c in colors.items():
		mi = fresh(f"{MAT}/MI_Grey_{name}", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
		mi.set_editor_property("parent", m)
		mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(c[0], c[1], c[2], 1))
		mel.update_material_instance(mi)
		save(mi)


# ------------------------------------------------------------------ sound and effects

def attenuation():
	att = fresh(f"{BASE}/Sounds/ATT_Default", unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
	s = att.get_editor_property("attenuation")
	values = {
		"attenuate": True, "spatialize": True, "falloff_distance": 3000.0,
		"attenuation_shape_extents": unreal.Vector(100.0, 0.0, 0.0),
		"enable_occlusion": True, "occlusion_low_pass_filter_frequency": 1200.0,
		"occlusion_volume_attenuation": 0.45, "occlusion_interpolation_time": 0.15,
		"occlusion_trace_channel": unreal.CollisionChannel.ECC_VISIBILITY,
		"attenuate_with_lpf": True, "lpf_radius_min": 1500.0, "lpf_radius_max": 4000.0,
	}
	for k, v in values.items():
		try:
			s.set_editor_property(k, v)
		except Exception as e:
			log(f"attenuation {k}: {e}")
	att.set_editor_property("attenuation", s)
	save(att)
	return att


# Effect id -> engine Niagara template. Phase 1: the templates as they are (one look for all, colour and
# size to be tuned by hand in the editor later).
EFFECTS = {**{f"muzzle_{w}": "DirectionalBurst" for w in WEAPONS},
	**{f"impact_{s}": "DirectionalBurst" for s in ("plaster", "wood", "tile", "masonry", "earth", "metal")},
	"blood": "DirectionalBurst", "burst_wood": "RadialBurst", "dust": "SimpleExplosion"}


def effects():
	out = {}
	for eid, template in EFFECTS.items():
		path = f"{FX}/NS_{eid}"
		if assets.does_asset_exist(path):
			out[eid] = assets.load_asset(path)
			continue
		# The engine plugin's templates are not in the commandlet's asset registry: load, then copy.
		src = unreal.load_asset(f"/Niagara/DefaultAssets/Templates/Systems/{template}.{template}")
		dup = tools.duplicate_asset(f"NS_{eid}", FX, src) if src else None
		if dup:
			out[eid] = dup
		else:
			log(f"effect {eid}: no template {template}")
	assets.save_directory(FX, only_if_is_dirty=False, recursive=True)
	log(f"effects {len(out)}")
	return out


# ------------------------------------------------------------------ settings

def soft(obj):
	return obj.get_path_name() if obj else ""


def settings(holes, fx):
	"""Writes the [/Script/Breche.BrecheSettings] section of Config/DefaultGame.ini (keys as the C++ reads them)."""
	op_abp = assets.load_asset(f"{OP}/ABP_Operator")
	arms_abp = assets.load_asset(f"{ARMS}/ABP_Arms")
	lines = [
		"[/Script/Breche.BrecheSettings]",
		"bAzerty=True",
		"MouseSensitivity=0.12",
		"VerticalFov=85.0",
		f"OperatorMesh={OP}/SK_Operator.SK_Operator",
		f"OperatorAnimClass={op_abp.generated_class().get_path_name()}",
		f"ArmsMesh={ARMS}/SK_Arms.SK_Arms",
		f"ArmsAnimClass={arms_abp.generated_class().get_path_name()}",
		f"DefaultAttenuation={BASE}/Sounds/ATT_Default.ATT_Default",
	]
	def table(key, pairs):
		# A TMap in an ini file: one line, ((Key, Value), ...).
		lines.append(f"{key}=(" + ",".join(f'("{k}", "{v}")' for k, v in pairs) + ")")

	table("WeaponMeshes", [(w, f"{BASE}/Weapons/{w}/SM_W_{w}.SM_W_{w}") for w in WEAPONS])
	table("Models", [(p, f"{BASE}/Models/{p}/SM_{p}.SM_{p}") for p in PROPS])
	sounds = []
	for s in sorted(assets.list_assets(f"{BASE}/Sounds", recursive=False, include_folder=False)):
		a = assets.load_asset(s)
		if isinstance(a, unreal.SoundWave):
			sounds.append((a.get_name(), a.get_path_name()))
	table("Sounds", sounds)
	table("Effects", [(k, v.get_path_name()) for k, v in sorted(fx.items())])
	table("HoleDecals", [(k, v.get_path_name()) for k, v in sorted(holes.items())])
	ini = ROOT / "unreal" / "Config" / "DefaultGame.ini"
	text = ini.read_text(encoding="utf-8")
	head = text.split("[/Script/Breche.BrecheSettings]")[0].rstrip()
	head = head.replace("; Asset paths: filled by Codex once the models, sounds and effects are imported (Project Settings > Game > Brèche).", "; Asset paths: written by unreal/Tools/setup_content.py (Project Settings > Game > Brèche).")
	ini.write_text(head + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
	log(f"settings: {len(lines)} lines in {ini.name}")


def main():
	ragdoll()
	anim_blueprints()
	master = master_tint()
	tint_slots(f"{OP}/SK_Operator", master)
	tint_slots(f"{ARMS}/SK_Arms", master)
	holes = bullet_hole()
	sky_material()
	physical_materials()
	grey_materials()
	attenuation()
	fx = effects()
	settings(holes, fx)
	log("setup done")


if __name__ == "__main__":
	main()
