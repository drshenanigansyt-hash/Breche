"""The Pavillon showcase (Unreal editor Python, after dump_pavillon.tscn and import_showcase.py):

1. Materials ported from Godot: M_PavWall (scripts/map/wall.gdshader: paint, brick, glazed tile bands,
   wallpaper stripes, wear), M_PavSlab (slab.gdshader: floors, ceilings, ground), M_PavStd (the
   StandardMaterial3D of trims, frames, fences), M_PavTuft (grass), M_PavGrime (dirt decals). One
   instance per Godot material (MI_Pav_M<n>), set on the slots of SM_PavillonShell.
2. The map /Game/Breche/Maps/Pavillon rebuilt from build/ue_src/pavillon/pavillon.json: the shell,
   every model where Godot puts it, doors, room and street lights, decals, grass, plus starts,
   objectives and navigation from build_map.py, sun, sky, fog and post-process.

Godot (x, y up, z) metres -> Unreal (x, z, y) centimetres, as everywhere in the port.
"""
import builtins
import json
import re
import math
import os
import sys
from pathlib import Path

import unreal

sys.path.append(str(Path(__file__).resolve().parent))
builtins.BRECHE_LIB = True
import build_map as bm  # noqa: E402
import pavillon_acoustics as acoustics  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WALL_MATERIAL_ONLY = os.environ.get("BRECHE_ONLY") == "wall_material"
ROOM_ACOUSTICS_ONLY = os.environ.get("BRECHE_ONLY") == "room_acoustics"
RUBBLE_MATERIAL_ONLY = os.environ.get("BRECHE_ONLY") == "rubble_material"
DUMP = {}  # Only the legacy entry point reads Pavillon's manifest.
BASE = "/Game/Breche"
MAT = f"{BASE}/Materials/Pavillon"
assets = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(msg):
	unreal.log(f"BRECHE {msg}")


# ------------------------------------------------------------------ conversions

def conv(v):
	return (v[0], v[2], v[1])


def lin(c, default=(1.0, 1.0, 1.0)):
	"""A Godot `source_color` uniform or albedo colour (sRGB) as linear."""
	if c is None:
		c = default
	f = lambda x: x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
	return unreal.LinearColor(f(c[0]), f(c[1]), f(c[2]), c[3] if len(c) > 3 else 1.0)


def quat_from_rows(m):
	"""FQuat(FMatrix) for a rotation whose rows are the unit X, Y, Z axes."""
	tr = m[0][0] + m[1][1] + m[2][2]
	if tr > 0.0:
		inv_s = 1.0 / math.sqrt(tr + 1.0)
		w = 0.5 / inv_s
		s = 0.5 * inv_s
		return unreal.Quat((m[1][2] - m[2][1]) * s, (m[2][0] - m[0][2]) * s, (m[0][1] - m[1][0]) * s, w)
	i = 0
	if m[1][1] > m[0][0]:
		i = 1
	if m[2][2] > m[i][i]:
		i = 2
	j = (i + 1) % 3
	k = (j + 1) % 3
	s = m[i][i] - m[j][j] - m[k][k] + 1.0
	inv_s = 1.0 / math.sqrt(s)
	q = [0.0] * 4
	q[i] = 0.5 / inv_s
	s = 0.5 * inv_s
	q[3] = (m[j][k] - m[k][j]) * s
	q[j] = (m[i][j] + m[j][i]) * s
	q[k] = (m[i][k] + m[k][i]) * s
	return unreal.Quat(q[0], q[1], q[2], q[3])


def axes(xf):
	"""Unreal X, Y, Z axes (scaled) and location (cm) of a Godot transform [bx, by, bz, origin]."""
	bx, by, bz, o = xf[0:3], xf[3:6], xf[6:9], xf[9:12]
	return [conv(bx), conv(bz), conv(by)], tuple(c * 100.0 for c in conv(o))


def norm(v):
	n = math.sqrt(sum(c * c for c in v)) or 1.0
	return tuple(c / n for c in v), n


def make_transform(rows, loc):
	units, scales = zip(*[norm(r) for r in rows])
	q = quat_from_rows(units)
	return unreal.Transform(unreal.Vector(*loc), q.rotator(), unreal.Vector(*scales))


def ue_transform(xf):
	rows, loc = axes(xf)
	return make_transform(rows, loc)


# ------------------------------------------------------------------ material graph helpers

def fresh_material(name):
	path = f"{MAT}/{name}"
	if assets.does_asset_exist(path):
		m = assets.load_asset(path)
		mel.delete_all_material_expressions(m)
		return m
	return tools.create_asset(name, MAT, unreal.Material, unreal.MaterialFactoryNew())


def expr(m, cls, x, y, **props):
	e = mel.create_material_expression(m, cls, x, y)
	for k, v in props.items():
		e.set_editor_property(k, v)
	return e


def custom(m, code, inputs, outputs, x=0, y=0):
	c = expr(m, unreal.MaterialExpressionCustom, x, y)
	c.set_editor_property("code", code)
	c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
	ins = []
	for name in inputs:
		ci = unreal.CustomInput()
		ci.set_editor_property("input_name", name)
		ins.append(ci)
	c.set_editor_property("inputs", ins)
	outs = []
	for name, kind in outputs:
		co = unreal.CustomOutput()
		co.set_editor_property("output_name", name)
		co.set_editor_property("output_type", kind)
		outs.append(co)
	c.set_editor_property("additional_outputs", outs)
	return c


def tex_object(m, name, default, kind, x, y):
	sampler = {"diff": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "nor": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
		"arm": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind]
	return expr(m, unreal.MaterialExpressionTextureObjectParameter, x, y, parameter_name=name,
		texture=assets.load_asset(default), sampler_type=sampler)


def scalar(m, name, value, x, y):
	return expr(m, unreal.MaterialExpressionScalarParameter, x, y, parameter_name=name, default_value=value)


def vector(m, name, value, x, y):
	return expr(m, unreal.MaterialExpressionVectorParameter, x, y, parameter_name=name, default_value=value)


def tex_path(set_name, kind):
	return f"{BASE}/Textures/{set_name}/T_{set_name}_{kind}"


def compile_material(m):
	try:
		mel.recompile_material(m)
	except RuntimeError:
		pass  # no renderer (-nullrhi): compiled when first loaded with one


# HLSL shared by the ported shaders. A Custom node cannot declare functions: they live in a struct.
HELPERS = """
struct BrecheG {
	float grain(float3 p) {
		float3 a = floor(p);
		float3 f = frac(p);
		f = f * f * (3.0 - 2.0 * f);
		float4 o = float4(0.0, 1.0, 113.0, 114.0);
		float d = dot(a, float3(1.0, 113.0, 57.0));
		float4 h0 = frac(sin(d + o) * 43758.5453);
		float4 h1 = frac(sin(d + o + 57.0) * 43758.5453);
		float4 h = lerp(h0, h1, f.z);
		return lerp(lerp(h.x, h.y, f.x), lerp(h.z, h.w, f.x), f.y);
	}
	// OpenGL normal map texel (BC5 or RGB) in a world frame: T along +u, B up in the image.
	float3 world_normal(float4 s, float3 T, float3 B, float3 N, float amount) {
		float2 xy = s.rg * 2.0 - 1.0;
		xy *= amount;
		float z = sqrt(saturate(1.0 - dot(xy, xy)));
		return normalize(T * xy.x + B * xy.y + N * z);
	}
};
BrecheG g;
float3 wpos = float3(WP.x, WP.z, WP.y) * 0.01;
float3 wn = normalize(float3(VN.x, VN.z, VN.y));
float3 an = abs(wn);
"""

WALL_CODE = HELPERS + """
float3 fd = normalize(FrontDir.xyz);
float facing = dot(wn, fd);
float2 uv; float3 T; float3 B;
if (an.x > an.y && an.x > an.z) { float s = sign(wn.x); uv = float2(wpos.z * s, -wpos.y); T = float3(0, 0, s); B = float3(0, 1, 0); }
else if (an.z > an.y) { float s = sign(wn.z); uv = float2(-wpos.x * s, -wpos.y); T = float3(-s, 0, 0); B = float3(0, 1, 0); }
else { uv = wpos.xz; T = float3(1, 0, 0); B = float3(0, 0, -1); }
float h = wpos.y - (wpos.y > 3.15 ? 3.2 : 0.0);
float4 sa = Texture2DSample(TexA, TexASampler, uv * ScaleA);
float4 na = Texture2DSample(NorA, NorASampler, uv * ScaleA);
float4 ra = Texture2DSample(ArmA, ArmASampler, uv * ScaleA);
float4 sb = Texture2DSample(TexB, TexBSampler, uv * ScaleB);
float4 nb = Texture2DSample(NorB, NorBSampler, uv * ScaleB);
float4 rb = Texture2DSample(ArmB, ArmBSampler, uv * ScaleB);
float3 alb; float4 ntex; float3 arm; float namount = 1.0;
bool core = VC.g > 0.5;
bool metal_face = !core && Reinforced * facing > 0.5;
float3 actor_pos = float3(AP.x, AP.z, AP.y) * 0.01;
// The outer skin of the cut exposes metal only on the reinforced side.
bool metal_rim = core && VC.b > 0.5 && Reinforced * dot(wpos - actor_pos, fd) > 0.01;
float mottled = g.grain(wpos * 54.0) * 0.66 + g.grain(wpos * 195.0) * 0.34;
if (metal_rim) {
	alb = lerp(float3(0.18, 0.20, 0.21), float3(0.46, 0.43, 0.39), mottled);
	ntex = float4(0.5, 0.5, 1, 1); arm = float3(1.0, 0.62, 0.78); namount = 0.0;
} else if (metal_face) {
	float2 metal_uv = uv * 0.6;
	alb = Texture2DSample(TexR, TexRSampler, metal_uv).rgb;
	ntex = Texture2DSample(NorR, NorRSampler, metal_uv);
	arm = Texture2DSample(ArmR, ArmRSampler, metal_uv).rgb;
} else if (core) {
	if (WallKind > 0.5 && WallKind < 1.5) {
		float course = wpos.y / 0.082;
		float joint = 0.082 * abs(frac(course) - 0.5);
		alb = lerp(float3(0.28, 0.24, 0.20), float3(0.43, 0.12, 0.052), smoothstep(0.002, 0.008, joint)) * lerp(0.51, 1.28, mottled);
	} else {
		alb = float3(0.78, 0.70, 0.58) * lerp(0.68, 1.17, mottled);
	}
	ntex = float4(0.5, 0.5, 1, 1); arm = float3(0.85, 0.95, 0.0); namount = 0.0;
} else if (facing > 0.5) {
	alb = sa.rgb * TintA.rgb; ntex = na; arm = ra.rgb;
} else {
	alb = sb.rgb * TintB.rgb; ntex = nb; arm = rb.rgb;
	if (facing > -0.5) { alb *= 0.62; arm.g = 0.95; }
}
if (!core && !metal_face && abs(facing) > 0.5) {
	bool side_a = facing > 0.5;
	float band = side_a ? TileHA : TileHB;
	float along = dot(wpos, normalize(cross(float3(0, 1, 0), fd)));
	if (h < band) {
		// Glazed 20 cm tiles: grout, a tone per tile, a glossy face.
		float2 t = float2(along, h) / 0.2;
		float2 f = abs(frac(t) - 0.5);
		float tile = smoothstep(0.488, 0.474, max(f.x, f.y));
		float tone = frac(sin(dot(floor(t), float2(12.9898, 78.233))) * 43758.5453);
		float3 glaze = (side_a ? TileTintA.rgb : TileTintB.rgb) * lerp(0.94, 1.03, tone);
		alb = lerp(float3(0.50, 0.49, 0.46), glaze, tile);
		namount = 0.15;
		arm = float3(lerp(0.55, 1.0, tile), lerp(0.85, 0.1, tile), 0.0);
	} else if ((side_a ? PaperA : PaperB) > 0.0) {
		// Wallpaper: wide two-tone stripes with a fine pinstripe.
		float st = frac(along / 0.16);
		float wide = smoothstep(0.0, 0.015, st) * smoothstep(0.5, 0.485, st);
		float pin = smoothstep(0.01, 0.0, abs(st - 0.75));
		alb *= lerp(0.84, 1.05, wide) * (1.0 - 0.22 * pin);
		namount = 0.4;
	}
	// Wear: grime rising from the floor, a film under the ceiling, damp blooms low on the walls.
	float low = 1.0 - smoothstep(0.0, 0.6, h);
	float high = smoothstep(2.4, 3.0, h);
	float blotch = smoothstep(0.5, 0.8, g.grain(wpos * 0.8) * 0.65 + g.grain(wpos * 3.3) * 0.35);
	float damp = blotch * (1.0 - smoothstep(0.2, 1.5, h)) * (h < band ? 0.3 : 1.0);
	float grime = 0.3 * low * lerp(0.55, 1.0, g.grain(wpos * 5.0)) + 0.16 * high + 0.42 * damp;
	alb *= 1.0 - grime;
	alb = lerp(alb, alb * float3(0.88, 0.93, 0.8), damp * 0.8);
	if (band > 0.0 && abs(h - band) < 0.015) { alb = float3(0.62, 0.62, 0.6); arm.g = 0.3; }
}
float3 n = g.world_normal(ntex, T, B, wn, namount);
NormalOut = float3(n.x, n.z, n.y);
Rough = arm.g;
AO = arm.r;
Metal = (metal_face || metal_rim) ? arm.b : 0.0;
float rim = metal_rim ? 1.0 : (metal_face ? smoothstep(0.25, 1.0, VC.r) : 0.0);
Emission = float3(1.0, 0.29, 0.043) * saturate(EdgeHeat) * rim;
return alb;
"""

SLAB_CODE = HELPERS + """
float2 uv; float3 T; float3 B;
if (an.y > 0.5) { uv = wpos.xz; T = float3(1, 0, 0); B = float3(0, 0, -1); }
else if (an.x > an.z) { uv = float2(wpos.z, -wpos.y); T = float3(0, 0, 1); B = float3(0, 1, 0); }
else { uv = float2(wpos.x, -wpos.y); T = float3(1, 0, 0); B = float3(0, 1, 0); }
float4 st = Texture2DSample(TexTop, TexTopSampler, uv * ScaleTop);
float4 nt = Texture2DSample(NorTop, NorTopSampler, uv * ScaleTop);
float4 rt = Texture2DSample(ArmTop, ArmTopSampler, uv * ScaleTop);
float4 sb = Texture2DSample(TexBottom, TexBottomSampler, uv * ScaleBottom);
float4 nb = Texture2DSample(NorBottom, NorBottomSampler, uv * ScaleBottom);
float4 rb = Texture2DSample(ArmBottom, ArmBottomSampler, uv * ScaleBottom);
float3 alb; float4 ntex; float3 arm; float namount = 1.0;
if (wn.y > 0.5) {
	alb = st.rgb * TintTop.rgb;
	float shade = 0.57 * cos(wpos.x * 0.28 + wpos.z * 0.36) + 0.43 * sin(wpos.x * 0.51 - wpos.z * 0.17);
	alb *= 1.0 + GroundVariation * shade;
	ntex = nt; arm = rt.rgb;
} else {
	alb = sb.rgb * 1.1;
	ntex = nb; arm = rb.rgb;
	alb = lerp(alb, float3(0.80, 0.79, 0.76) * lerp(0.97, 1.02, alb.g), PaintBottom);
	namount = 1.0 - PaintBottom * 0.6;
	arm.g = lerp(arm.g, 0.92, PaintBottom);
}
float3 n = g.world_normal(ntex, T, B, wn, namount);
NormalOut = float3(n.x, n.z, n.y);
Rough = arm.g;
AO = arm.r;
return alb;
"""

STD_CODE = HELPERS + """
float2 uv; float3 T; float3 B;
if (an.y > an.x && an.y > an.z) { uv = wpos.xz; T = float3(1, 0, 0); B = float3(0, 0, -1); }
else if (an.x > an.z) { float s = sign(wn.x); uv = float2(-wpos.z * s, -wpos.y); T = float3(0, 0, -s); B = float3(0, 1, 0); }
else { float s = sign(wn.z); uv = float2(wpos.x * s, -wpos.y); T = float3(s, 0, 0); B = float3(0, 1, 0); }
float4 st = Texture2DSample(Tex, TexSampler, uv * Scale);
float4 nt = Texture2DSample(Nor, NorSampler, uv * Scale);
float4 rt = Texture2DSample(Arm, ArmSampler, uv * Scale);
float3 alb = Color.rgb; float rough = Roughness; float metal = Metallic; float ao = 1.0; float4 ntex = float4(0.5, 0.5, 1, 1);
if (UseTex > 0.5) {
	alb *= st.rgb; rough *= rt.g; metal *= rt.b; ao = rt.r; ntex = nt;
}
float3 n = g.world_normal(ntex, T, B, wn, UseTex);
NormalOut = float3(n.x, n.z, n.y);
Rough = rough;
Metal = metal;
AO = ao;
return alb;
"""

GRIME_CODE = HELPERS + """
float n1 = g.grain(wpos * 1.3) * 0.6 + g.grain(wpos * 4.7) * 0.3 + g.grain(wpos * 17.0) * 0.1;
return saturate(smoothstep(0.35, 0.8, n1)).xxx;
"""

F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3


def common_inputs(m, c):
	wp = expr(m, unreal.MaterialExpressionWorldPosition, -1400, -400)
	vn = expr(m, unreal.MaterialExpressionVertexNormalWS, -1400, -300)
	mel.connect_material_expressions(wp, "", c, "WP")
	mel.connect_material_expressions(vn, "", c, "VN")


def wire_outputs(m, c, metal=False):
	mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
	mel.connect_material_property(c, "Rough", unreal.MaterialProperty.MP_ROUGHNESS)
	mel.connect_material_property(c, "AO", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
	mel.connect_material_property(c, "NormalOut", unreal.MaterialProperty.MP_NORMAL)
	if metal:
		mel.connect_material_property(c, "Metal", unreal.MaterialProperty.MP_METALLIC)
	m.set_editor_property("tangent_space_normal", False)


def build_wall():
	for short in ("diff", "nor", "arm"):
		path = tex_path("painted_metal_shutter", short)
		if not assets.does_asset_exist(path):
			raise RuntimeError(f"Missing reinforcement texture: {path}")
	m = fresh_material("M_PavWall")
	ins = ["WP", "VN", "VC", "TexA", "NorA", "ArmA", "TexB", "NorB", "ArmB", "TintA", "TintB", "FrontDir",
		"ScaleA", "ScaleB", "TileHA", "TileHB", "TileTintA", "TileTintB", "PaperA", "PaperB", "WallKind", "TexR", "NorR", "ArmR", "Reinforced", "EdgeHeat", "AP"]
	c = custom(m, WALL_CODE, ins, [("Rough", F1), ("AO", F1), ("NormalOut", F3), ("Metal", F1), ("Emission", F3)])
	common_inputs(m, c)
	ap = expr(m, unreal.MaterialExpressionActorPositionWS, -1400, -500)
	mel.connect_material_expressions(ap, "", c, "AP")
	vc = expr(m, unreal.MaterialExpressionVertexColor, -1400, -200)
	mel.connect_material_expressions(vc, "", c, "VC")
	y = -100
	for side, s in (("A", "plastered_wall_04"), ("B", "plastered_wall_04"), ("R", "painted_metal_shutter")):
		for kind, short in (("Tex", "diff"), ("Nor", "nor"), ("Arm", "arm")):
			mel.connect_material_expressions(tex_object(m, f"{kind}{side}", tex_path(s, short), short, -1400, y), "", c, f"{kind}{side}")
			y += 110
	for name, val in (("TintA", unreal.LinearColor(1, 1, 1, 1)), ("TintB", unreal.LinearColor(1, 1, 1, 1)),
			("FrontDir", unreal.LinearColor(0, 0, 1, 0)), ("TileTintA", lin((0.86, 0.86, 0.86))), ("TileTintB", lin((0.86, 0.86, 0.86)))):
		mel.connect_material_expressions(vector(m, name, val, -1100, y), "", c, name)
		y += 110
	for name, val in (("ScaleA", 0.5), ("ScaleB", 0.5), ("TileHA", 0.0), ("TileHB", 0.0), ("PaperA", 0.0), ("PaperB", 0.0), ("WallKind", 0.0), ("Reinforced", 0.0), ("EdgeHeat", 0.0)):
		mel.connect_material_expressions(scalar(m, name, val, -1100, y), "", c, name)
		y += 80
	wire_outputs(m, c, metal=True)
	mel.connect_material_property(c, "Emission", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
	compile_material(m)
	assets.save_loaded_asset(m, False)
	return m


def build_slab():
	m = fresh_material("M_PavSlab")
	ins = ["WP", "VN", "TexTop", "NorTop", "ArmTop", "TexBottom", "NorBottom", "ArmBottom", "TintTop", "ScaleTop",
		"ScaleBottom", "GroundVariation", "PaintBottom"]
	c = custom(m, SLAB_CODE, ins, [("Rough", F1), ("AO", F1), ("NormalOut", F3)])
	common_inputs(m, c)
	y = -100
	for side in ("Top", "Bottom"):
		for kind, short in (("Tex", "diff"), ("Nor", "nor"), ("Arm", "arm")):
			mel.connect_material_expressions(tex_object(m, f"{kind}{side}", tex_path("plastered_wall_04", short), short, -1400, y), "", c, f"{kind}{side}")
			y += 110
	mel.connect_material_expressions(vector(m, "TintTop", unreal.LinearColor(1, 1, 1, 1), -1100, y), "", c, "TintTop")
	for name, val in (("ScaleTop", 0.5), ("ScaleBottom", 0.4), ("GroundVariation", 0.0), ("PaintBottom", 0.0)):
		y += 80
		mel.connect_material_expressions(scalar(m, name, val, -1100, y), "", c, name)
	wire_outputs(m, c)
	compile_material(m)
	assets.save_loaded_asset(m, False)
	return m


def build_std():
	m = fresh_material("M_PavStd")
	ins = ["WP", "VN", "Tex", "Nor", "Arm", "Color", "Roughness", "Metallic", "Scale", "UseTex"]
	c = custom(m, STD_CODE, ins, [("Rough", F1), ("Metal", F1), ("AO", F1), ("NormalOut", F3)])
	common_inputs(m, c)
	y = -100
	for kind, short in (("Tex", "diff"), ("Nor", "nor"), ("Arm", "arm")):
		mel.connect_material_expressions(tex_object(m, kind, tex_path("plastered_wall_04", short), short, -1400, y), "", c, kind)
		y += 110
	mel.connect_material_expressions(vector(m, "Color", unreal.LinearColor(0.5, 0.5, 0.5, 1), -1100, y), "", c, "Color")
	for name, val in (("Roughness", 0.8), ("Metallic", 0.0), ("Scale", 1.0), ("UseTex", 0.0)):
		y += 80
		mel.connect_material_expressions(scalar(m, name, val, -1100, y), "", c, name)
	wire_outputs(m, c, metal=True)
	compile_material(m)
	assets.save_loaded_asset(m, False)
	return m


def build_tuft():
	m = fresh_material("M_PavTuft")
	vc = expr(m, unreal.MaterialExpressionVertexColor, -500, 0)
	mel.connect_material_property(vc, "", unreal.MaterialProperty.MP_BASE_COLOR)
	r = scalar(m, "Roughness", 0.9, -500, 200)
	mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
	m.set_editor_property("two_sided", True)
	m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
	sss = vector(m, "Subsurface", unreal.LinearColor(0.12, 0.2, 0.04, 1), -500, 350)
	mel.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
	compile_material(m)
	assets.save_loaded_asset(m, False)
	return m


def build_grime():
	m = fresh_material("M_PavGrime")
	m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
	m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
	c = custom(m, GRIME_CODE, ["WP", "VN"], [], -900, 0)
	common_inputs(m, c)
	color = vector(m, "Color", unreal.LinearColor(0.08, 0.07, 0.06, 1), -600, -200)
	mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
	mix = scalar(m, "Mix", 0.5, -600, 200)
	mask = expr(m, unreal.MaterialExpressionComponentMask, -600, 0, r=True, g=False, b=False, a=False)
	mel.connect_material_expressions(c, "", mask, "")
	mul = expr(m, unreal.MaterialExpressionMultiply, -350, 100)
	mel.connect_material_expressions(mask, "", mul, "A")
	mel.connect_material_expressions(mix, "", mul, "B")
	mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_OPACITY)
	rough = scalar(m, "Roughness", 0.95, -350, 300)
	mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
	compile_material(m)
	assets.save_loaded_asset(m, False)
	return m


# ------------------------------------------------------------------ material instances

def res_texture(res, fallback="plastered_wall_04", kind=None):
	"""/Game texture of a res://assets/polyhaven/textures/<set>/<set>_<kind>_2k.jpg path."""
	if not isinstance(res, str) or "/polyhaven/textures/" not in res:
		res = f"res://assets/polyhaven/textures/{fallback}/{fallback}_diff_2k.jpg"
	set_name = res.split("/")[-2]
	if kind is None:
		kind = "nor" if "_nor_gl_" in res else "arm" if "_arm_" in res else "diff"
	return assets.load_asset(tex_path(set_name, kind))


def instance(key, parent, folder=MAT, prefix="MI_Pav"):
	name = f"{prefix}_{key}"
	path = f"{folder}/{name}"
	mi = assets.load_asset(path) if assets.does_asset_exist(path) else tools.create_asset(
		name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
	mi.set_editor_property("parent", parent)
	return mi


def set_tex(mi, name, tex):
	if tex:
		mel.set_material_instance_texture_parameter_value(mi, name, tex)


def set_scalar(mi, name, v, default):
	mel.set_material_instance_scalar_parameter_value(mi, name, float(default if v is None else v))


def set_vector(mi, name, color):
	mel.set_material_instance_vector_parameter_value(mi, name, color)


def wall_instance(key, p, parent, make_instance=instance, texture=res_texture):
	mi = make_instance(key, parent)
	for side in ("a", "b"):
		S = side.upper()
		set_tex(mi, f"Tex{S}", texture(p.get(f"albedo_{side}")))
		set_tex(mi, f"Nor{S}", texture(p.get(f"normal_{side}")))
		set_tex(mi, f"Arm{S}", texture(p.get(f"arm_{side}")))
		set_vector(mi, f"Tint{S}", lin(p.get(f"tint_{side}")))
		set_vector(mi, f"TileTint{S}", lin(p.get(f"tile_tint_{side}"), (0.86, 0.86, 0.86)))
		set_scalar(mi, f"Scale{S}", p.get(f"scale_{side}"), 0.5)
		set_scalar(mi, f"TileH{S}", p.get(f"tile_h_{side}"), 0.0)
		set_scalar(mi, f"Paper{S}", p.get(f"paper_{side}"), 0.0)
	fd = p.get("front_dir") or [0, 0, 1]
	set_vector(mi, "FrontDir", unreal.LinearColor(fd[0], fd[1], fd[2], 0))
	set_scalar(mi, "WallKind", p.get("wall_kind"), 0)
	return mi


def slab_instance(key, p, parent, make_instance=instance, texture=res_texture):
	mi = make_instance(key, parent)
	for side in ("top", "bottom"):
		S = side.capitalize()
		set_tex(mi, f"Tex{S}", texture(p.get(f"albedo_{side}")))
		set_tex(mi, f"Nor{S}", texture(p.get(f"normal_{side}")))
		set_tex(mi, f"Arm{S}", texture(p.get(f"arm_{side}")))
	set_vector(mi, "TintTop", lin(p.get("tint_top")))
	set_scalar(mi, "ScaleTop", p.get("scale_top"), 0.5)
	set_scalar(mi, "ScaleBottom", p.get("scale_bottom"), 0.4)
	set_scalar(mi, "GroundVariation", p.get("ground_variation"), 0.0)
	set_scalar(mi, "PaintBottom", p.get("paint_bottom"), 0.0)
	return mi


def std_instance(key, p, parent, make_instance=instance, texture=res_texture):
	mi = make_instance(key, parent)
	tex = p.get("albedo_texture")
	use = isinstance(tex, str) and "/polyhaven/textures/" in tex
	if use:
		set_tex(mi, "Tex", texture(tex))
		set_tex(mi, "Nor", texture(tex, kind="nor"))
		set_tex(mi, "Arm", texture(tex, kind="arm"))
	set_scalar(mi, "UseTex", 1.0 if use else 0.0, 0)
	set_vector(mi, "Color", lin(p.get("albedo_color"), (0.5, 0.5, 0.5)))
	set_scalar(mi, "Roughness", p.get("roughness"), 0.8)
	set_scalar(mi, "Metallic", p.get("metallic"), 0.0)
	scale = p.get("uv1_scale") or [1, 1, 1]
	set_scalar(mi, "Scale", scale[0], 1.0)
	return mi


def instances(parents):
	out = {}
	for key, info in DUMP["materials"].items():
		kind = info["kind"]
		if kind == "shader" and info["shader"].endswith("wall.gdshader"):
			mi = wall_instance(key, info["params"], parents["wall"])
		elif kind == "shader" and info["shader"].endswith("slab.gdshader"):
			mi = slab_instance(key, info["params"], parents["slab"])
		elif kind == "standard":
			mi = std_instance(key, info, parents["std"])
		else:
			mi = std_instance(key, {}, parents["std"])
		mel.update_material_instance(mi)
		out[key] = mi
	assets.save_directory(MAT, only_if_is_dirty=False, recursive=False)
	log(f"material instances {len(out)}")
	return out


def assign_shell(mis):
	mesh = assets.load_asset(f"{BASE}/Pavillon/Shell/SM_PavillonShell")
	slots = list(mesh.get_editor_property("static_materials"))
	missing = set()
	for i, slot in enumerate(slots):
		name = str(slot.get_editor_property("material_slot_name"))
		# Slot names are the Godot material keys, sometimes with a suffix (M12_3): match the leading key.
		mt = re.match(r"(M\d+)x", name)
		mi = mis.get(mt.group(1)) if mt else None
		if mi is None:
			missing.add(name)
			continue
		slot.set_editor_property("material_interface", mi)
		slots[i] = slot
	mesh.set_editor_property("static_materials", slots)
	assets.save_loaded_asset(mesh, False)
	log(f"shell: {len(slots)} slots, {len(missing)} without a material {sorted(missing)[:8]}")
	return mesh


# ------------------------------------------------------------------ level

def mesh_actor(mesh, xf, label, folder):
	a = actors.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator())
	a.static_mesh_component.set_static_mesh(mesh)
	a.set_actor_transform(xf, False, False)
	a.set_actor_label(label)
	a.set_folder_path(folder)
	return a


def place_shell(mesh):
	a = mesh_actor(mesh, unreal.Transform(), "Pavillon_Coque", "Pavillon")
	a.static_mesh_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)


def place_models():
	count = 0
	for i, m in enumerate(DUMP["models"]):
		mid = Path(m["src"]).stem
		mesh = assets.load_asset(f"{BASE}/Decor/{mid}/SM_{mid}")
		if mesh is None:
			log(f"model missing {mid}")
			continue
		a = mesh_actor(mesh, ue_transform(m["xf"]), f"{mid}_{i}", "Decor")
		comp = a.static_mesh_component
		comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
		if mid in ("hedge", "tree_a", "tree_b", "bush", "potted_plant_01"):
			comp.set_collision_profile_name("NoCollision" if mid in ("bush", "potted_plant_01") else "BlockAll")
		count += 1
	log(f"models placed {count}")


def place_doors():
	door_cls = unreal.load_class(None, "/Script/Breche.BrecheDoor")
	for i, d in enumerate(DUMP["doors"]):
		xf = ue_transform(d["xf"])
		a = actors.spawn_actor_from_class(door_cls, xf.translation, xf.rotation.rotator())
		a.set_actor_label(f"Porte_{i}")
		a.set_folder_path("Portes")
		a.set_editor_property("width", d["width"] * 100.0)
		a.set_editor_property("height", d["height"] * 100.0)
		a.set_editor_property("start_open", bool(d["open"]))
		a.set_editor_property("swing", -1.0 if float(d.get("swing", 1.0)) < 0.0 else 1.0)
	log(f"doors {len(DUMP['doors'])}")


def box2d(r):
	b = unreal.Box2D(unreal.Vector2D(r[0], r[1]), unreal.Vector2D(r[2], r[3]))
	b.set_editor_property("is_valid", True)
	return b


def place_walls(mis, dump=None):
	"""Destructible walls and hatches (ABrecheWall): cells, openings and material as Godot's Destructible."""
	wall_cls = unreal.load_class(None, "/Script/Breche.BrecheWall")
	kinds = [unreal.BrecheWallKind.WALL, unreal.BrecheWallKind.EXTERIOR, unreal.BrecheWallKind.FLOOR, unreal.BrecheWallKind.BARRICADE]
	walls = (DUMP if dump is None else dump)["walls"]
	for i, w in enumerate(walls):
		xf = ue_transform(w["xf"])
		a = actors.spawn_actor_from_class(wall_cls, xf.translation, xf.rotation.rotator())
		a.set_actor_label(f"Mur_{i}_{w['name']}")
		a.set_folder_path("Murs")
		a.set_editor_property("kind", kinds[w["kind"]])
		a.set_editor_property("width_m", float(w["width"]))
		a.set_editor_property("height_m", float(w["height"]))
		a.set_editor_property("thickness_m", float(w["thickness"]))
		a.set_editor_property("reinforceable", bool(w["reinforceable"]))
		a.set_editor_property("material", mis[w["material"]])
		a.set_editor_property("openings", [box2d(r) for r in w["openings"]])
	log(f"walls {len(walls)}")


def place_lights(dump=None):
	rooms = 0
	for i, l in enumerate((DUMP if dump is None else dump)["lights"]):
		rows, loc = axes(l["xf"])
		forward = norm(tuple(-c for c in rows[1]))[0]  # Godot lights shine along -Z: the Unreal Y row
		rot = unreal.MathLibrary.make_rot_from_x(unreal.Vector(*forward))
		if l["type"] == "DirectionalLight3D":
			continue  # the sun is set up in lighting()
		if l["type"] == "SpotLight3D":
			if l.get("specular", 1.0) == 0.0:
				continue  # Godot's fake bounce from the floor: Lumen bounces the real light
			a = actors.spawn_actor_from_class(unreal.SpotLight, unreal.Vector(*loc), rot)
			c = a.get_component_by_class(unreal.SpotLightComponent)
			c.set_editor_property("outer_cone_angle", min(float(l["angle"]), 80.0))
			c.set_editor_property("inner_cone_angle", float(l["angle"]) * 0.45)
			c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
			c.set_editor_property("intensity", float(l["energy"]) * 360.0)
			c.set_editor_property("source_radius", 12.0)
			rooms += 1
		else:
			a = actors.spawn_actor_from_class(unreal.PointLight, unreal.Vector(*loc), unreal.Rotator())
			c = a.get_component_by_class(unreal.PointLightComponent)
			c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
			c.set_editor_property("intensity", float(l["energy"]) * 620.0)
			c.set_editor_property("source_radius", 8.0)
		c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
		rgb = [int(min(1.0, x) * 255) for x in l["color"][:3]]
		c.set_editor_property("light_color", unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))  # keywords: FColor is stored BGRA
		c.set_editor_property("attenuation_radius", float(l["range"]) * 100.0 * 1.3)
		c.set_editor_property("cast_shadows", bool(l["shadow"]))
		c.set_editor_property("volumetric_scattering_intensity", 0.6)
		a.set_actor_label(f"Lumiere_{i}")
		a.set_folder_path("Lumieres")
	log(f"room lights {rooms}")


def place_decals(dump=None):
	grime = assets.load_asset(f"{MAT}/M_PavGrime")
	decals = (DUMP if dump is None else dump)["decals"]
	for i, d in enumerate(decals):
		rows, loc = axes(d["xf"])
		units, scales = zip(*[norm(r) for r in rows])
		# Godot decals project along their -Y (Unreal: Z row), Unreal decals along +X.
		decal_rows = [tuple(-c for c in units[2]), units[0], tuple(-c for c in units[1])]
		xf = make_transform(decal_rows, loc)
		size = d["size"]
		a = actors.spawn_actor_from_class(unreal.DecalActor, xf.translation, xf.rotation.rotator())
		c = a.decal
		c.set_editor_property("decal_material", grime)
		c.set_editor_property("decal_size", unreal.Vector(size[1] * scales[2] * 50.0, size[0] * scales[0] * 50.0, size[2] * scales[1] * 50.0))
		c.set_editor_property("fade_screen_size", 0.002)
		a.set_actor_label(f"Salete_{i}")
		a.set_folder_path("Salete")
	log(f"decals {len(decals)}")


def place_grass():
	holder = actors.spawn_actor_from_class(unreal.Actor, unreal.Vector(0, 0, 0), unreal.Rotator())
	holder.set_actor_label("Herbe_Touffes")
	holder.set_folder_path("Pavillon")
	tuft_mat = assets.load_asset(f"{MAT}/M_PavTuft")
	total = 0
	by_mesh = {}
	for mm in DUMP["multimesh"]:
		by_mesh.setdefault(mm["name"], []).extend(mm["instances"])
	for name, xfs in by_mesh.items():
		mesh = assets.load_asset(f"{BASE}/Pavillon/Grass_{name}/SM_Grass_{name}")
		if mesh is None:
			continue
		mesh.set_material(0, tuft_mat)
		assets.save_loaded_asset(mesh, False)
		transforms = [ue_transform(x) for x in xfs]
		unreal.BrecheEditorTools.add_instances(holder, mesh, transforms, 4500.0, False)
		total += len(transforms)
	log(f"grass tufts {total}")


def glowing_fixtures():
	"""Interchange keeps the glTF emissive strength (about 2): under Unreal's physical exposure a lamp
	shade then looks unlit. Lit surfaces of the decor glow like Godot's (emission energy x 30)."""
	mel = unreal.MaterialEditingLibrary
	n = 0
	for p in unreal.EditorAssetLibrary.list_assets("/Game/Breche/Decor", recursive=True, include_folder=False):
		o = unreal.EditorAssetLibrary.load_asset(p)
		if not isinstance(o, unreal.MaterialInstanceConstant):
			continue
		names = [str(x) for x in mel.get_vector_parameter_names(o)]
		if "EmissiveFactor" not in names:
			continue
		f = mel.get_material_instance_vector_parameter_value(o, "EmissiveFactor")
		if f.r + f.g + f.b < 0.01:
			continue
		strength = mel.get_material_instance_scalar_parameter_value(o, "EmissiveStrength")
		if strength < 20.0:  # not raised yet
			mel.set_material_instance_scalar_parameter_value(o, "EmissiveStrength", max(strength, 1.0) * 30.0)
			unreal.EditorAssetLibrary.save_loaded_asset(o)
		n += 1
	unreal.log(f"BRECHE glowing materials {n}")


def lighting(dump=None, center=(1000, 700), preview=False):
	sun_dump = next(l for l in (DUMP if dump is None else dump)["lights"] if l["type"] == "DirectionalLight3D")
	rows, _ = axes(sun_dump["xf"])
	forward = norm(tuple(-c for c in rows[1]))[0]
	sun = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 3000), unreal.MathLibrary.make_rot_from_x(unreal.Vector(*forward)))
	sun.set_actor_label("Soleil")
	sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
	sc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
	sc.set_editor_property("intensity", 7.5 * (float(sun_dump["energy"]) / 1.14 if preview else 1.0))
	rgb = dict(zip(("r", "g", "b"), (round(max(0, min(1, c)) * 255) for c in sun_dump["color"][:3]))) if preview else {"r": 255, "g": 245, "b": 230}
	sc.set_editor_property("light_color", unreal.Color(**rgb, a=255))  # Godot sun (1.0, 0.96, 0.9)
	sc.set_editor_property("light_source_angle", float(sun_dump.get("angular_distance", 1.2)))
	sc.set_editor_property("volumetric_scattering_intensity", 1.4)
	sc.set_editor_property("atmosphere_sun_light", False)
	sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(*center, 800), unreal.Rotator())
	sky.set_actor_label("Ciel")
	kc = sky.get_component_by_class(unreal.SkyLightComponent)
	kc.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
	kc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
	kc.set_editor_property("cubemap", assets.load_asset(f"{BASE}/Environment/HDR_FarmlandOvercast"))
	kc.set_editor_property("intensity", 1.25)
	kc.set_editor_property("real_time_capture", False)
	dome = mesh_actor(assets.load_asset("/Engine/BasicShapes/Sphere"), unreal.Transform(unreal.Vector(*center, 0), unreal.Rotator(), unreal.Vector(3000, 3000, 3000)), "Ciel_HDRI", "Ciel")
	dc = dome.static_mesh_component
	dc.set_material(0, assets.load_asset(f"{BASE}/Materials/M_Sky"))
	dc.set_collision_profile_name("NoCollision")
	dc.set_editor_property("cast_shadow", False)
	dc.set_editor_property("affect_distance_field_lighting", False)
	dc.set_editor_property("visible_in_ray_tracing", False)
	fog = actors.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(*center, 0), unreal.Rotator())
	fog.set_actor_label("Brume")
	fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
	# Fog stops at 200 m: the HDRI dome keeps its distant fields and trees, as in Godot.
	for k, v in (("fog_density", 0.006), ("fog_height_falloff", 0.25), ("fog_cutoff_distance", 20000.0), ("enable_volumetric_fog", True),
			("volumetric_fog_scattering_distribution", 0.6), ("volumetric_fog_extinction_scale", 0.6),
			("fog_inscattering_luminance", unreal.LinearColor(0.55, 0.6, 0.66, 1.0))):
		try:
			fc.set_editor_property(k, v)
		except Exception as e:
			log(f"fog {k}: {e}")
	pp = actors.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(*center, 300), unreal.Rotator())
	pp.set_actor_label("Post")
	pp.set_editor_property("unbound", True)
	s = pp.get_editor_property("settings")
	for k, v in (
			("override_motion_blur_amount", True), ("motion_blur_amount", 0.0),
			("override_auto_exposure_method", True), ("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM),
			("override_auto_exposure_bias", True), ("auto_exposure_bias", -0.2),
			("override_auto_exposure_min_brightness", True), ("auto_exposure_min_brightness", -1.5),
			("override_auto_exposure_max_brightness", True), ("auto_exposure_max_brightness", 3.0),
			("override_auto_exposure_speed_up", True), ("auto_exposure_speed_up", 2.0),
			("override_auto_exposure_speed_down", True), ("auto_exposure_speed_down", 1.0),
			("override_bloom_intensity", True), ("bloom_intensity", 0.45),
			("override_vignette_intensity", True), ("vignette_intensity", 0.32),
			("override_film_grain_intensity", True), ("film_grain_intensity", 0.08),
			("override_scene_fringe_intensity", True), ("scene_fringe_intensity", 0.15),
			("override_lumen_scene_lighting_quality", True), ("lumen_scene_lighting_quality", 2.0),
			("override_lumen_scene_detail", True), ("lumen_scene_detail", 2.0),
			("override_lumen_final_gather_quality", True), ("lumen_final_gather_quality", 2.0),
			("override_lumen_reflection_quality", True), ("lumen_reflection_quality", 2.0),
			("override_lumen_max_trace_distance", True), ("lumen_max_trace_distance", 8000.0),
			("override_color_saturation", True), ("color_saturation", unreal.Vector4(1.04, 1.04, 1.04, 1.0)),
			("override_color_contrast", True), ("color_contrast", unreal.Vector4(1.06, 1.06, 1.06, 1.0)),
			("override_ambient_occlusion_intensity", True), ("ambient_occlusion_intensity", 0.6),
		):
		if preview and "lumen_" in k:
			continue  # Leave costly Lumen quality controls to project scalability.
		try:
			s.set_editor_property(k, v)
		except Exception as e:
			log(f"post {k}: {e}")
	pp.set_editor_property("settings", s)


def prepare_rubble_material():
	path = f"{BASE}/Materials/M_Grey"
	material = assets.load_asset(path)
	if not isinstance(material, unreal.Material):
		raise RuntimeError(f"Missing base material for rubble: {path}")
	if not material.get_editor_property("used_with_instanced_static_meshes"):
		mel.set_base_material_usage(material, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
		compile_material(material)
		if not assets.save_loaded_asset(material, False):
			raise RuntimeError(f"Unable to save: {path}")


def main():
	global DUMP
	if RUBBLE_MATERIAL_ONLY:
		prepare_rubble_material()
		log("rubble material ready without rebuilding the Pavillon map")
		return
	if WALL_MATERIAL_ONLY:
		build_wall()
		log("wall material saved without rebuilding the Pavillon map")
		return
	if ROOM_ACOUSTICS_ONLY:
		les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
		if not les.load_level(bm.MAP):
			raise RuntimeError("load_level failed")
		count = acoustics.place_room_reverb(bm.ROOMS, bm.FLOOR_Y, bm.WALL_H, actors)
		if not les.save_current_level():
			raise RuntimeError("save_current_level failed")
		log(f"room acoustics saved ({count} volumes); map geometry unchanged")
		return
	DUMP = json.loads((ROOT / "build" / "ue_src" / "pavillon" / "pavillon.json").read_text(encoding="utf-8"))
	parents = {"wall": build_wall(), "slab": build_slab(), "std": build_std()}
	build_tuft()
	build_grime()
	mis = instances(parents)
	shell = assign_shell(mis)
	les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
	if not les.load_level(bm.MAP):
		raise RuntimeError("load_level failed")
	for a in actors.get_all_level_actors():
		if not isinstance(a, (unreal.WorldSettings, unreal.Brush)) or isinstance(a, unreal.Volume):
			actors.destroy_actor(a)
	place_shell(shell)
	place_models()
	place_doors()
	place_walls(mis)
	place_lights()
	place_decals()
	place_grass()
	bm.starts()
	bm.objectives()
	bm.navigation()
	glowing_fixtures()
	lighting()
	acoustics.place_room_reverb(bm.ROOMS, bm.FLOOR_Y, bm.WALL_H, actors)
	les.save_current_level()
	log(f"showcase map saved {bm.MAP}, {len(actors.get_all_level_actors())} actors")


if __name__ == "__main__":
	main()
