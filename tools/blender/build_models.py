"""Builds Brèche's own game models in Blender and exports them to assets/breche/<id>.glb.

Run from the project root, without opening a Blender window:
    "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --factory-startup
        --python tools/blender/build_models.py [-- id id ...] [-- --no-preview]

Conventions: 1 unit = 1 m, up is +Z, the front of every model faces Blender +Y, which becomes
Godot's forward (-Z) once exported. Materials named "Tint_Main" and "Tint_Accent" are recoloured
in the game (team and operator colours). Everything else keeps its own colour.

Also saves build/blender/breche_models.blend and a preview render build/blender/breche_models.png.
Use --tints-only to rebuild the team-tinted equipment and write the breche_tints preview.
"""
import bpy
import bmesh
import math
import os
import random
import sys
from mathutils import Vector, Matrix, Euler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "assets", "breche")
BUILD = os.path.join(ROOT, "build", "blender")


# ---------------------------------------------------------------- geometry helpers

def T(loc=(0, 0, 0), rot=(0, 0, 0), scale=None):
	m = Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()
	if scale is not None:
		m = m @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
	return m


def frame(x, y, z, loc):
	m = Matrix((x, y, z)).transposed().to_4x4()
	m.translation = Vector(loc)
	return m


class Mesh:
	"""Accumulates primitives into one bmesh, then becomes one object with one material."""

	def __init__(self):
		self.bm = bmesh.new()

	def box(self, dims, loc, rot=(0, 0, 0)):
		bmesh.ops.create_cube(self.bm, size=1.0, matrix=T(loc, rot, dims))
		return self

	def box_m(self, m, dims):
		bmesh.ops.create_cube(self.bm, size=1.0, matrix=m @ Matrix.Diagonal((dims[0], dims[1], dims[2], 1.0)))
		return self

	def cyl(self, r, depth, loc, rot=(0, 0, 0), segs=24, r2=None):
		bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
							  radius2=r if r2 is None else r2, depth=depth, matrix=T(loc, rot))
		return self

	def sphere(self, r, loc, segs=16, scale=(1, 1, 1), rot=(0, 0, 0)):
		bmesh.ops.create_uvsphere(self.bm, u_segments=segs, v_segments=max(6, segs // 2), radius=r, matrix=T(loc, rot, scale))
		return self

	def dome(self, r, loc, segs=24, scale=(1, 1, 1), rot=(0, 0, 0)):
		"""Upper half of a sphere, open at the bottom."""
		before = set(self.bm.verts)
		bmesh.ops.create_uvsphere(self.bm, u_segments=segs, v_segments=segs // 2, radius=r, matrix=Matrix())
		new = [v for v in self.bm.verts if v not in before]
		bmesh.ops.delete(self.bm, geom=[v for v in new if v.co.z < -1e-5], context="VERTS")
		m = T(loc, rot, scale)
		for v in self.bm.verts:
			if v not in before:
				v.co = m @ v.co
		return self

	def torus(self, R, r, loc, rot=(0, 0, 0), seg=32, ring=8, sq=1.0, scale=(1, 1, 1), arc=1.0):
		m = T(loc, rot, scale)
		closed = arc >= 0.999
		n_a = seg if closed else seg + 1
		vs = []
		for i in range(n_a):
			a = i / seg * math.tau * arc
			for j in range(ring):
				b = j / ring * math.tau
				p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * sq * math.sin(b)))
				vs.append(self.bm.verts.new(m @ p))
		for i in range(seg):
			i2 = (i + 1) % n_a
			for j in range(ring):
				j2 = (j + 1) % ring
				self.bm.faces.new((vs[i * ring + j], vs[i2 * ring + j], vs[i2 * ring + j2], vs[i * ring + j2]))
		if not closed:
			self.bm.faces.new([vs[j] for j in range(ring)])
			self.bm.faces.new([vs[seg * ring + j] for j in reversed(range(ring))])
		return self

	def prism(self, profile, depth, loc=(0, 0, 0), rot=(0, 0, 0)):
		"""Profile of (x, z) points, extruded along Y by `depth`, centred."""
		m = T(loc, rot)
		f = [self.bm.verts.new(m @ Vector((x, -depth / 2, z))) for x, z in profile]
		b = [self.bm.verts.new(m @ Vector((x, depth / 2, z))) for x, z in profile]
		self.bm.faces.new(f)
		self.bm.faces.new(list(reversed(b)))
		for i in range(len(profile)):
			j = (i + 1) % len(profile)
			self.bm.faces.new((f[i], f[j], b[j], b[i]))
		return self

	def tube(self, pts, r, sides=8, cap=True):
		"""A round tube along a polyline."""
		pts = [Vector(p) for p in pts]
		rings = []
		for i, p in enumerate(pts):
			d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
			up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
			x = d.cross(up).normalized()
			y = d.cross(x).normalized()
			rings.append([self.bm.verts.new(p + (x * math.cos(k / sides * math.tau) + y * math.sin(k / sides * math.tau)) * r) for k in range(sides)])
		for a, b in zip(rings, rings[1:]):
			for k in range(sides):
				k2 = (k + 1) % sides
				self.bm.faces.new((a[k], a[k2], b[k2], b[k]))
		if cap:
			self.bm.faces.new(list(reversed(rings[0])))
			self.bm.faces.new(rings[-1])
		return self

	def build(self, name, mat, coll, parent, bevel=0.0, segs=1, smooth=True, angle=35.0):
		bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
		me = bpy.data.meshes.new(name)
		self.bm.to_mesh(me)
		self.bm.free()
		me.materials.append(mat)
		for p in me.polygons:
			p.use_smooth = smooth
		if smooth:
			me.set_sharp_from_angle(angle=math.radians(angle))
		o = bpy.data.objects.new(name, me)
		coll.objects.link(o)
		o.parent = parent
		if bevel > 0:
			md = o.modifiers.new("Bevel", "BEVEL")
			md.width = bevel
			md.segments = segs
			md.limit_method = "ANGLE"
			md.angle_limit = math.radians(angle)
			md.harden_normals = True
		return o


def bezier(pts, steps=6):
	"""Smooth polyline through points (Catmull-Rom)."""
	pts = [Vector(p) for p in pts]
	out = []
	for i in range(len(pts) - 1):
		p0 = pts[max(i - 1, 0)]
		p1, p2 = pts[i], pts[i + 1]
		p3 = pts[min(i + 2, len(pts) - 1)]
		for s in range(steps):
			t = s / steps
			out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
	out.append(pts[-1])
	return out


def helix(center, radius, length, turns, axis="Z", steps=16):
	n = int(turns * steps)
	pts = []
	for i in range(n + 1):
		a = i / steps * math.tau
		h = length * i / n - length / 2
		c, s = radius * math.cos(a), radius * math.sin(a)
		p = {"Z": (c, s, h), "X": (h, c, s), "Y": (c, h, s)}[axis]
		pts.append(Vector(center) + Vector(p))
	return pts


def hexbolt(mesh, loc, rot=(0, 0, 0), r=0.0022):
	mesh.cyl(r * 1.4, 0.0006, loc, rot, segs=10)
	off = Vector((0, 0, 0.0011))
	off.rotate(Euler([math.radians(a) for a in rot]))
	mesh.cyl(r, 0.0016, Vector(loc) + off, rot, segs=6)


def text_mesh(body, size, mat, coll, parent, matrix, resolution=12):
	cu = bpy.data.curves.new("Text_" + body, "FONT")
	cu.body = body
	cu.size = size
	cu.align_x = "CENTER"
	cu.align_y = "CENTER"
	cu.resolution_u = resolution
	cu.extrude = 0.0001
	cu.materials.append(mat)
	tmp = bpy.data.objects.new("TmpText", cu)
	bpy.context.scene.collection.objects.link(tmp)
	dg = bpy.context.evaluated_depsgraph_get()
	me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
	bpy.data.objects.remove(tmp, do_unlink=True)
	bpy.data.curves.remove(cu)
	o = bpy.data.objects.new("Text_" + body, me)
	coll.objects.link(o)
	o.parent = parent
	o.matrix_basis = matrix
	return o


# ---------------------------------------------------------------- materials

def gmat(name, color, metal=0.0, rough=0.5, emit=None, strength=1.0):
	m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
	nt = m.node_tree
	nt.nodes.clear()
	out = nt.nodes.new("ShaderNodeOutputMaterial")
	b = nt.nodes.new("ShaderNodeBsdfPrincipled")
	nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
	b.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
	b.inputs["Metallic"].default_value = metal
	b.inputs["Roughness"].default_value = rough
	m.diffuse_color = (color[0], color[1], color[2], 1.0)
	if emit is not None:
		b.inputs["Emission Color"].default_value = (emit[0], emit[1], emit[2], 1.0)
		b.inputs["Emission Strength"].default_value = strength
	return m


G = {}
TEAM_TINTS = {"Tint_Main", "Tint_Accent"}


def make_materials():
	G.update({
		"gunmetal": gmat("G_Gunmetal", (0.05, 0.053, 0.056), 0.5, 0.45),
		"gunmetal2": gmat("G_GunmetalLight", (0.085, 0.088, 0.092), 0.5, 0.5),
		"coyote": gmat("G_Coyote", (0.29, 0.22, 0.14), 0.1, 0.6),
		"olive": gmat("G_Olive", (0.11, 0.12, 0.07), 0.05, 0.6),
		"olive_dark": gmat("G_OliveDark", (0.05, 0.055, 0.035), 0.1, 0.55),
		"orange": gmat("G_Orange", (0.75, 0.22, 0.02), 0.0, 0.45),
		"safety": gmat("G_SafetyYellow", (0.8, 0.5, 0.02), 0.0, 0.5),
		"yellow": gmat("G_HazardYellow", (0.8, 0.55, 0.02), 0.0, 0.5),
		"black": gmat("G_HazardBlack", (0.02, 0.02, 0.02), 0.0, 0.5),
		"stencil": gmat("G_Stencil", (0.75, 0.74, 0.7), 0.0, 0.7),
		"rubber": gmat("G_Rubber", (0.025, 0.025, 0.026), 0.0, 0.85),
		"anod": gmat("G_Anodized", (0.035, 0.036, 0.04), 1.0, 0.35),
		"plastic": gmat("G_Plastic", (0.02, 0.02, 0.022), 0.0, 0.55),
		"polymer": gmat("G_Polymer", (0.04, 0.042, 0.045), 0.0, 0.5),
		"steel": gmat("G_Steel", (0.62, 0.62, 0.64), 1.0, 0.3),
		"steel_dark": gmat("G_SteelDark", (0.25, 0.25, 0.26), 1.0, 0.45),
		"brass": gmat("G_Brass", (0.75, 0.55, 0.25), 1.0, 0.35),
		"copper": gmat("G_Copper", (0.8, 0.4, 0.22), 1.0, 0.35),
		"cable": gmat("G_Cable", (0.012, 0.012, 0.013), 0.0, 0.42),
		"red_wire": gmat("G_RedWire", (0.45, 0.02, 0.02), 0.0, 0.45),
		"blue_wire": gmat("G_BlueWire", (0.02, 0.08, 0.4), 0.0, 0.45),
		"det_cord": gmat("G_DetCord", (0.7, 0.18, 0.04), 0.0, 0.5),
		"glass": gmat("G_Glass", (0.01, 0.012, 0.02), 0.0, 0.05),
		"germanium": gmat("G_Germanium", (0.1, 0.1, 0.11), 0.8, 0.15),
		"ir": gmat("G_IRLed", (0.05, 0.0, 0.0), 0.0, 0.1, (0.7, 0.02, 0.01), 1.5),
		"headlight": gmat("G_Headlight", (0.9, 0.9, 0.9), 0.0, 0.1, (1.0, 0.93, 0.82), 4.0),
		"led_green": gmat("G_LedGreen", (0.0, 0.1, 0.0), 0.0, 0.3, (0.1, 1.0, 0.2), 6.0),
		"led_amber": gmat("G_LedAmber", (0.1, 0.05, 0.0), 0.0, 0.3, (1.0, 0.45, 0.02), 6.0),
		"led_red": gmat("G_LedRed", (0.1, 0.0, 0.0), 0.0, 0.3, (1.0, 0.06, 0.03), 8.0),
		"led_cyan": gmat("G_LedCyan", (0.0, 0.05, 0.08), 0.0, 0.3, (0.2, 0.9, 1.0), 6.0),
		"laser_lens": gmat("G_LaserLens", (0.15, 0.0, 0.0), 0.0, 0.05, (1.0, 0.08, 0.05), 3.0),
		"screen_red": gmat("G_ScreenRed", (0.02, 0.0, 0.0), 0.0, 0.2, (1.0, 0.15, 0.05), 3.0),
		"screen_green": gmat("G_ScreenGreen", (0.0, 0.02, 0.0), 0.0, 0.2, (0.3, 1.0, 0.35), 2.5),
		"glow": gmat("G_ThermalGlow", (0.2, 0.05, 0.0), 0.0, 0.4, (1.0, 0.4, 0.1), 5.0),
		"putty": gmat("G_Putty", (0.62, 0.55, 0.33), 0.0, 0.8),
		"tape": gmat("G_Tape", (0.12, 0.12, 0.11), 0.0, 0.6),
		"main": gmat("Tint_Main", (0.1, 0.1, 0.1), 0.0, 0.85),
		"accent": gmat("Tint_Accent", (0.6, 0.2, 0.1), 0.0, 0.7),
		"webbing": gmat("G_Webbing", (0.05, 0.05, 0.045), 0.0, 0.9),
		"leather": gmat("G_Leather", (0.08, 0.065, 0.05), 0.0, 0.65),
		"sole": gmat("G_Sole", (0.02, 0.02, 0.02), 0.0, 0.9),
		"visor": gmat("G_Visor", (0.02, 0.02, 0.025), 0.6, 0.12),
		"glove": gmat("G_Glove", (0.045, 0.045, 0.05), 0.0, 0.75),
		"thermite": gmat("G_Thermite", (0.35, 0.33, 0.3), 0.2, 0.75),
		"canister": gmat("G_Canister", (0.16, 0.2, 0.12), 0.3, 0.5),
	})


def register_finishes():
	"""Map the original material palette to baked surface finishes."""
	import gunkit as gk

	cloth = {"main", "accent", "coyote", "webbing", "tape", "glove"}
	polished = {"glass", "germanium", "visor"}
	for key, mat in G.items():
		shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
		color = tuple(shader.inputs["Base Color"].default_value[:3])
		metal = shader.inputs["Metallic"].default_value
		rough = shader.inputs["Roughness"].default_value
		if key in polished or shader.inputs["Emission Strength"].default_value > 0:
			# Preserve optical and emissive materials for the corresponding runtime surfaces.
			continue
		wear = tuple(min(0.9, v * 1.55 + 0.016) for v in color)
		if mat.name in TEAM_TINTS:
			color = (0.8, 0.8, 0.8)
			wear = (0.94, 0.94, 0.94)
		grain = "cast"
		bump, edge = 0.14, 0.0007
		if key in cloth:
			grain, bump, edge = "cloth", 0.28, 0.0006
		elif key in {"rubber", "leather", "sole"}:
			grain, bump = "stipple", 0.22
		elif metal >= 0.5:
			grain, bump = "brushed", 0.085
		gk.look(mat.name, color, metal, rough, wear, max(metal, 0.05), max(0.24, rough * 0.82),
				0.53 if metal >= 0.5 else 0.31, grain, grain_scale=0.65, bump=bump, dirt=0.42,
				rough_var=0.11, tone_var=0.19, edge_r=edge)


# ---------------------------------------------------------------- models
# Each builder receives (collection, root empty) and adds its parts under the root.

def drone(c, root):
	"""Four-wheel scout rover. Built facing +X, the root turns it to face +Y."""
	root.rotation_euler = (0, 0, math.radians(90))
	g = G
	bolts = Mesh()
	Mesh().prism([(-0.135, 0.045), (0.125, 0.045), (0.152, 0.07), (0.112, 0.122), (-0.125, 0.122), (-0.15, 0.095), (-0.15, 0.06)], 0.15).build("Hull", g["gunmetal"], c, root, 0.004, 2)
	deck = Mesh()
	for x0, x1 in ((0.04, 0.105), (-0.035, 0.036), (-0.118, -0.039)):
		deck.box((x1 - x0, 0.13, 0.006), ((x0 + x1) / 2, 0, 0.125))
		for x in (x0 + 0.006, x1 - 0.006):
			for y in (-0.059, 0.059):
				hexbolt(bolts, (x, y, 0.1283))
	deck.build("DeckPlates", g["gunmetal2"], c, root, 0.0015, 1)
	grille = Mesh().box((0.05, 0.088, 0.0012), (0.0725, 0, 0.1285))
	grille.build("GrilleBack", g["plastic"], c, root)
	slats = Mesh()
	for i in range(7):
		slats.box((0.0035, 0.082, 0.003), (0.05 + i * 0.0075, 0, 0.1295))
	slats.build("GrilleSlats", g["gunmetal"], c, root, 0.0008, 1)
	for side in (-1, 1):
		Mesh().prism([(-0.12, 0.058), (0.115, 0.058), (0.132, 0.075), (0.105, 0.113), (-0.11, 0.113), (-0.13, 0.095)], 0.006, (0, side * 0.0785, 0)).build("Skirt", g["coyote"], c, root, 0.0015, 1)
		for x in (-0.09, -0.045, 0.0, 0.045, 0.09):
			for z in (0.066, 0.106):
				hexbolt(bolts, (x, side * 0.0818, z), (side * -90, 0, 0))
	gl_rot = (0, -37.6, 0)
	Mesh().box((0.005, 0.14, 0.055), (0.1344, 0, 0.0978), gl_rot).build("GlacisPlate", g["coyote"], c, root, 0.0015, 1)
	band_m = T((0.1486, 0, 0.0859), gl_rot)
	Mesh().box_m(band_m, (0.0012, 0.12, 0.012)).build("HazardBand", g["black"], c, root)
	stripes = Mesh()
	for i in range(7):
		y0 = -0.06 + i * 0.018
		quad = [(y0, -0.006), (y0 + 0.008, -0.006), (y0 + 0.014, 0.006), (y0 + 0.006, 0.006)]
		f = [stripes.bm.verts.new(band_m @ Vector((0.0009, y, z))) for y, z in quad]
		b = [stripes.bm.verts.new(band_m @ Vector((0.0001, y, z))) for y, z in quad]
		stripes.bm.faces.new(f)
		stripes.bm.faces.new(list(reversed(b)))
		for k in range(4):
			stripes.bm.faces.new((f[k], f[(k + 1) % 4], b[(k + 1) % 4], b[k]))
	stripes.build("HazardStripes", g["yellow"], c, root, smooth=False)
	n = Vector((0.793, 0, 0.61))
	u = Vector((-0.61, 0, 0.793))
	for y in (-0.055, 0.055):
		for t in (-0.012, 0.012):
			hexbolt(bolts, Vector((0.1344, y, 0.0978)) + n * 0.0035 + u * t, (0, 52.4, 0))
	text_mesh("BR-07", 0.011, g["stencil"], c, root, frame(Vector((0, 1, 0)), u, n, Vector((0.1344, 0.03, 0.0978)) + n * 0.0027 + u * 0.012), resolution=2)
	Mesh().tube(bezier([(0.128, -0.07, 0.06), (0.16, -0.07, 0.06), (0.176, -0.058, 0.06), (0.176, 0.058, 0.06), (0.16, 0.07, 0.06), (0.128, 0.07, 0.06)], 2), 0.0055, 6).build("BumperBar", g["gunmetal"], c, root)
	Mesh().cyl(0.0085, 0.08, (0.177, 0, 0.06), (90, 0, 0), segs=16).build("BumperRubber", g["rubber"], c, root, 0.002, 1)
	pods = Mesh()
	lens = Mesh()
	for y in (-0.05, 0.05):
		pods.cyl(0.0035, 0.024, (0.172, y, 0.072), segs=10)
		pods.box((0.016, 0.03, 0.018), (0.172, y, 0.09))
		lens.box((0.0015, 0.024, 0.012), (0.1805, y, 0.09))
	pods.build("LightPods", g["plastic"], c, root, 0.002, 1)
	lens.build("HeadlightLens", g["headlight"], c, root)
	# Wheels.
	tire = Mesh().torus(0.049, 0.011, (0, 0, 0), (90, 0, 0), 20, 6, sq=2.0)
	tread = Mesh()
	for k in range(10):
		a = k / 10 * math.tau
		r_hat = Vector((math.cos(a), 0, math.sin(a)))
		t_hat = Vector((-math.sin(a), 0, math.cos(a)))
		for sgn in (-1, 1):
			m = frame(t_hat, Vector((0, 1, 0)), r_hat, r_hat * 0.0615 + Vector((0, sgn * 0.0105, 0))) @ Euler((0, 0, math.radians(sgn * 24))).to_matrix().to_4x4()
			tread.box_m(m, (0.013, 0.02, 0.008))
	rim = Mesh()
	rim.cyl(0.0437, 0.006, (0, 0.017, 0), (90, 0, 0), segs=16, r2=0.039)
	rim.cyl(0.0388, 0.034, (0, -0.002, 0), (90, 0, 0), segs=16)
	for k in range(5):
		a = k / 5 * math.tau + 0.3
		r_hat = Vector((math.cos(a), 0, math.sin(a)))
		t_hat = Vector((-math.sin(a), 0, math.cos(a)))
		rim.box_m(frame(r_hat, Vector((0, 1, 0)), t_hat, r_hat * 0.025 + Vector((0, 0.0165, 0))), (0.028, 0.006, 0.0075))
	hub = Mesh().cyl(0.0135, 0.012, (0, 0.02, 0), (90, 0, 0), segs=12)
	for k in range(5):
		a = k / 5 * math.tau
		hub.cyl(0.0019, 0.0016, (math.cos(a) * 0.0105, 0.027, math.sin(a) * 0.0105), (-90, 0, 0), segs=6)
	cap = Mesh().cyl(0.0078, 0.004, (0, 0.0275, 0), (90, 0, 0), segs=12)
	parts = [(tire, "rubber", 0.0, 1), (tread, "rubber", 0.0, 1), (rim, "anod", 0.0, 1), (hub, "steel", 0.0, 1), (cap, "orange", 0.0, 1)]
	built = []
	for mesh, mat, bev, segs in parts:
		built.append(mesh.build("Wheel_" + mat, g[mat], c, root, bev, segs))
	for i, (x, y) in enumerate(((-0.1, -0.124), (-0.1, 0.124), (0.1, -0.124), (0.1, 0.124))):
		w = bpy.data.objects.new("Wheel_%d" % i, None)
		c.objects.link(w)
		w.parent = root
		w.location = (x, y, 0.066)
		w.rotation_euler = (0, math.radians(37 * (i + 1)), 0 if y > 0 else math.pi)
		for p in built:
			o = p.copy()
			c.objects.link(o)
			o.parent = w
	for p in built:
		bpy.data.objects.remove(p, do_unlink=True)
	# Suspension.
	susp = Mesh()
	arms = Mesh()
	springs = Mesh()
	for x in (-0.1, 0.1):
		for sd in (-1, 1):
			susp.cyl(0.007, 0.022, (x, sd * 0.092, 0.066), (90, 0, 0), segs=12)
			arms.box((0.072, 0.006, 0.012), (x * 0.68, sd * 0.09, 0.062))
			f = 1 if x > 0 else -1
			a = Vector((f * 0.066, sd * 0.0895, 0.062))
			b = Vector((f * 0.022, sd * 0.0895, 0.111))
			mid = (a + b) / 2
			d = (b - a).normalized()
			phi = math.degrees(math.atan2(d.x, d.z))
			susp.cyl(0.0024, 0.064, mid, (0, phi, 0), segs=8)
			arms.cyl(0.0048, 0.03, mid + d * 0.012, (0, phi, 0), segs=12)
			coil = [T(mid - d * 0.006, (0, phi, 0)) @ p for p in helix((0, 0, 0), 0.0068, 0.038, 4, "Z", 4)]
			springs.tube(coil, 0.0011, 3)
	susp.build("SuspensionSteel", g["steel"], c, root)
	arms.build("SuspensionArms", g["gunmetal"], c, root, 0.0012, 1)
	springs.build("Springs", g["orange"], c, root)
	# Retracted sensor mast and camera head.
	sensor = Mesh()
	sensor.cyl(0.026, 0.01, (0, 0, 0.133), segs=20)
	for k in range(8):
		a = k / 8 * math.tau
		hexbolt(bolts, (math.cos(a) * 0.021, math.sin(a) * 0.021, 0.1383), r=0.0016)
	sensor.build("TurretBase", g["gunmetal"], c, root, 0.0015, 1)
	Mesh().cyl(0.018, 0.008, (0, 0, 0.142), segs=16).build("TurretCollar", g["anod"], c, root, 0.001, 1)
	yoke = Mesh()
	yoke.cyl(0.016, 0.006, (0, 0, 0.148), segs=16)
	yoke.box((0.026, 0.074, 0.004), (0, 0, 0.1525))
	for y in (-0.035, 0.035):
		yoke.box((0.026, 0.004, 0.03), (0, y, 0.168))
	yoke.build("Yoke", g["gunmetal"], c, root, 0.0012, 1)
	piv = Mesh()
	for y in (-0.039, 0.039):
		piv.cyl(0.0075, 0.004, (0, y, 0.174), (90, 0, 0), segs=16)
	piv.build("YokePivots", g["steel"], c, root)
	head = bpy.data.objects.new("CamPivot", None)
	c.objects.link(head)
	head.parent = root
	head.location = (0, 0, 0.174)
	head.rotation_euler = (0, math.radians(7), 0)
	Mesh().box((0.072, 0.064, 0.046), (0.006, 0, 0)).build("CamBody", g["gunmetal"], c, head, 0.004, 2)
	fins = Mesh()
	for i in range(9):
		fins.box((0.052, 0.0018, 0.008), (-0.002, -0.024 + i * 0.006, 0.027))
	fins.build("HeatSink", g["anod"], c, head)
	Mesh().box((0.03, 0.068, 0.0035), (0.04, 0, 0.0255), (0, -6, 0)).build("SunVisor", g["coyote"], c, head, 0.001, 1)
	Mesh().box((0.004, 0.058, 0.04), (0.0435, 0, 0)).build("Bezel", g["plastic"], c, head, 0.0012, 1)
	barrels = Mesh()
	barrels.cyl(0.0165, 0.016, (0.053, -0.009, 0), (0, 90, 0), segs=20)
	barrels.cyl(0.0152, 0.004, (0.0625, -0.009, 0), (0, 90, 0), segs=20)
	barrels.cyl(0.0085, 0.012, (0.05, 0.017, 0.006), (0, 90, 0), segs=12)
	barrels.build("LensBarrels", g["anod"], c, head, 0.0008, 1)
	knurl = Mesh().cyl(0.0172, 0.006, (0.0555, -0.009, 0), (0, 90, 0), segs=32)
	for k in range(8):
		a = k / 8 * math.tau
		knurl.box((0.0055, 0.0012, 0.0012), (0.0555, -0.009 + math.cos(a) * 0.0176, math.sin(a) * 0.0176), (math.degrees(a), 0, 0))
	knurl.build("FocusRing", g["plastic"], c, head)
	Mesh().sphere(0.0128, (0.0642, -0.009, 0), 12, (0.22, 1, 1)).build("MainLens", g["glass"], c, head)
	Mesh().cyl(0.0066, 0.0012, (0.0562, 0.017, 0.006), (0, 90, 0), segs=20).build("ThermalWindow", g["germanium"], c, head)
	ir = Mesh()
	for i in range(3):
		for j in range(2):
			ir.cyl(0.0021, 0.0022, (0.0457, 0.011 + i * 0.006, -0.009 - j * 0.0055), (0, 90, 0), segs=8)
	ir.build("IRLeds", g["ir"], c, head)
	Mesh().box((0.003, 0.044, 0.032), (-0.0315, 0, 0)).build("RearPanel", g["plastic"], c, head, 0.0008, 1)
	# Rear deck.
	Mesh().tube(bezier([(-0.1, -0.05, 0.128), (-0.1, -0.05, 0.145), (-0.1, -0.035, 0.158), (-0.1, 0.035, 0.158), (-0.1, 0.05, 0.145), (-0.1, 0.05, 0.128)], 5), 0.0042, 8).build("CarryHandle", g["gunmetal"], c, root)
	Mesh().cyl(0.0064, 0.056, (-0.1, 0, 0.1585), (90, 0, 0), segs=16).build("HandleGrip", g["rubber"], c, root, 0.0015, 1)
	ant = Mesh()
	ant.cyl(0.0058, 0.009, (-0.117, 0.062, 0.1325), segs=16)
	ant.cyl(0.0012, 0.05, (-0.117, 0.062, 0.162), segs=6)
	ant.build("Antenna", g["plastic"], c, root)
	Mesh().sphere(0.0026, (-0.117, 0.062, 0.188), 10, (1, 1, 1.5)).build("AntennaTip", g["orange"], c, root)
	Mesh().cyl(0.0145, 0.008, (-0.07, -0.045, 0.1325), segs=28).build("GPSPuck", g["plastic"], c, root, 0.003, 2)
	Mesh().cyl(0.002, 0.0012, (-0.03, -0.052, 0.1286), segs=8).build("LedGreen", g["led_green"], c, root)
	Mesh().cyl(0.002, 0.0012, (-0.03, -0.045, 0.1286), segs=8).build("LedAmber", g["led_amber"], c, root)
	hardware = bolts.build("Bolts", g["steel"], c, root)
	decimate = hardware.modifiers.new("Hardware detail", "DECIMATE")
	decimate.ratio = 0.18
	# Sub-centimetre rounding comes from the baked bevel. Keep the two largest shell bevels.
	for obj in c.all_objects:
		if obj.type == "MESH" and obj.name not in {"Hull", "CamBody"}:
			for modifier in list(obj.modifiers):
				if modifier.type == "BEVEL":
					obj.modifiers.remove(modifier)


def frag(c, root):
	g = G
	root.scale = (1.35, 1.35, 1.35)
	body = Mesh().sphere(0.031, (0, 0, -0.008), 24, (1, 1, 1.2))
	body.build("Body", g["olive"], c, root)
	grooves = Mesh()
	for z in (-0.026, -0.012, 0.002):
		r = 0.031 * math.sqrt(max(0.0, 1 - ((z + 0.008) / 0.0372) ** 2)) + 0.0004
		grooves.torus(r, 0.0012, (0, 0, z), seg=32, ring=6)
	for k in range(8):
		a = k / 8 * math.tau
		grooves.box((0.0016, 0.0016, 0.05), (math.cos(a) * 0.0305, math.sin(a) * 0.0305, -0.012), (0, 0, math.degrees(a)))
	grooves.build("Grooves", g["olive_dark"], c, root)
	Mesh().torus(0.0255, 0.0022, (0, 0, 0.015), seg=32, ring=6).build("Band", g["safety"], c, root)
	fuze = Mesh()
	fuze.cyl(0.0115, 0.016, (0, 0, 0.033), segs=20)
	fuze.cyl(0.0085, 0.006, (0, 0, 0.044), segs=16)
	fuze.build("Fuze", g["steel_dark"], c, root, 0.0008, 1)
	spoon = Mesh().tube(bezier([(0.004, 0.012, 0.046), (0.004, 0.022, 0.044), (0.004, 0.034, 0.03), (0.004, 0.038, 0.005), (0.004, 0.035, -0.02)], 4), 0.0028, 4)
	spoon.build("Spoon", g["steel"], c, root)
	pin = Mesh()
	pin.cyl(0.0011, 0.028, (0, 0, 0.036), (0, 90, 0), segs=6)
	pin.torus(0.009, 0.0012, (0.024, 0, 0.036), (90, 0, 0), 20, 5)
	pin.build("Pin", g["steel"], c, root)


def impact(c, root):
	g = G
	body = Mesh().cyl(0.035, 0.09, (0, 0, 0), (90, 0, 0), segs=28)
	body.build("Body", g["polymer"], c, root, 0.004, 2)
	ribs = Mesh()
	for y in (-0.03, -0.018, 0.018, 0.03):
		ribs.torus(0.0355, 0.0018, (0, y, 0), (90, 0, 0), 28, 6)
	ribs.build("Ribs", g["plastic"], c, root)
	Mesh().cyl(0.0365, 0.022, (0, 0, 0), (90, 0, 0), segs=28).build("Band", g["safety"], c, root, 0.001, 1)
	head = Mesh()
	head.cyl(0.03, 0.014, (0, 0.051, 0), (90, 0, 0), segs=24, r2=0.022)
	head.cyl(0.02, 0.01, (0, -0.05, 0), (90, 0, 0), segs=20, r2=0.03)
	head.build("Caps", g["steel_dark"], c, root, 0.002, 1)
	Mesh().cyl(0.011, 0.006, (0, 0.061, 0), (90, 0, 0), segs=16).build("Striker", g["orange"], c, root, 0.0015, 1)
	Mesh().box((0.03, 0.0014, 0.01), (0, -0.01, 0.0362)).build("Label", g["stencil"], c, root)


def sonar(c, root):
	g = G
	base = Mesh()
	base.cyl(0.05, 0.012, (0, 0.006, 0), (90, 0, 0), segs=6, r2=0.046)
	base.build("Base", g["gunmetal"], c, root, 0.002, 1)
	claws = Mesh()
	for k in range(3):
		a = k / 3 * math.tau + 0.5
		claws.box((0.012, 0.006, 0.03), (math.cos(a) * 0.046, 0.003, math.sin(a) * 0.046), (0, math.degrees(-a) + 90, 0))
	claws.build("Claws", g["steel_dark"], c, root, 0.001, 1)
	body = Mesh()
	body.cyl(0.04, 0.034, (0, 0.029, 0), (90, 0, 0), segs=28, r2=0.03)
	body.build("Body", g["coyote"], c, root, 0.003, 2)
	grille = Mesh()
	for y in (0.02, 0.028, 0.036):
		r = 0.04 - (y - 0.012) / 0.034 * 0.01 + 0.0006
		grille.torus(r, 0.0011, (0, y, 0), (90, 0, 0), 28, 5)
	grille.build("Grille", g["plastic"], c, root)
	Mesh().cyl(0.026, 0.006, (0, 0.049, 0), (90, 0, 0), segs=24).build("Collar", g["anod"], c, root, 0.001, 1)
	Mesh().sphere(0.019, (0, 0.052, 0), 20, (1, 0.8, 1)).build("Dome", g["led_cyan"], c, root)
	ant = Mesh()
	ant.cyl(0.0016, 0.03, (0.024, 0.06, 0.018), (90, 0, 0), segs=6)
	ant.sphere(0.003, (0.024, 0.075, 0.018), 8)
	ant.build("Antenna", g["plastic"], c, root)


def breach_strip(c, root):
	"""One metre of charge strip, on a wall at y=0 and sticking out toward +Y. Scaled along X in the game."""
	g = G
	Mesh().box((1.0, 0.032, 0.054), (0, 0.016, 0)).build("Putty", g["putty"], c, root, 0.006, 2)
	tape = Mesh()
	for i in range(8):
		tape.box((0.022, 0.036, 0.058), (-0.4375 + i * 0.125, 0.017, 0))
	tape.build("Tape", g["tape"], c, root, 0.002, 4)
	Mesh().cyl(0.0042, 1.0, (0, 0.036, 0.012), (0, 90, 0), segs=8).build("DetCord", g["det_cord"], c, root)
	caps = Mesh()
	for i in range(4):
		x = -0.375 + i * 0.25
		caps.cyl(0.0045, 0.022, (x, 0.036, -0.012), (0, 90, 0), segs=8)
	caps.build("Caps", g["copper"], c, root)


def breach_detonator(c, root):
	g = G
	Mesh().box((0.15, 0.06, 0.11), (0, 0.03, 0)).build("Body", g["olive"], c, root, 0.006, 2)
	Mesh().box((0.11, 0.008, 0.07), (0.0, 0.062, -0.008)).build("Face", g["plastic"], c, root, 0.0015, 1)
	Mesh().box((0.06, 0.002, 0.018), (-0.015, 0.0665, 0.014)).build("Screen", g["screen_red"], c, root)
	keys = Mesh()
	for i in range(3):
		for j in range(3):
			keys.box((0.011, 0.004, 0.008), (-0.032 + i * 0.016, 0.067, -0.012 - j * 0.011))
	keys.build("Keys", g["polymer"], c, root, 0.001, 1)
	Mesh().cyl(0.005, 0.004, (0.037, 0.066, 0.014), (90, 0, 0), segs=12).build("Led", g["led_red"], c, root)
	sw = Mesh()
	sw.box((0.022, 0.012, 0.02), (0.037, 0.068, -0.022))
	sw.build("SwitchGuard", g["orange"], c, root, 0.002, 1)
	ant = Mesh()
	ant.cyl(0.006, 0.012, (0.055, 0.03, 0.061), segs=12)
	ant.cyl(0.0018, 0.07, (0.055, 0.03, 0.1), segs=6)
	ant.build("Antenna", g["plastic"], c, root)
	straps = Mesh()
	for x in (-0.05, 0.05):
		straps.box((0.016, 0.064, 0.114), (x, 0.03, 0))
	straps.build("Straps", g["webbing"], c, root, 0.001, 1)
	Mesh().tube(bezier([(-0.075, 0.03, -0.03), (-0.1, 0.035, -0.04), (-0.14, 0.03, -0.06), (-0.2, 0.025, -0.06)], 4), 0.0025, 6).build("WireRed", g["red_wire"], c, root)
	Mesh().tube(bezier([(-0.075, 0.03, -0.04), (-0.095, 0.03, -0.052), (-0.13, 0.022, -0.07), (-0.19, 0.018, -0.075)], 4), 0.0025, 6).build("WireBlue", g["blue_wire"], c, root)


def breach_pack(c, root):
	"""Charge slab for barricades."""
	g = G
	Mesh().box((0.36, 0.055, 0.26), (0, 0.0275, 0)).build("Slab", g["putty"], c, root, 0.008, 2)
	tape = Mesh()
	for x in (-0.12, 0.12):
		tape.box((0.035, 0.059, 0.264), (x, 0.0275, 0))
	tape.box((0.364, 0.059, 0.035), (0, 0.0275, 0.0))
	tape.build("Tape", g["tape"], c, root, 0.002, 4)
	Mesh().tube(bezier([(-0.16, 0.058, 0.1), (-0.06, 0.062, 0.06), (0.05, 0.06, 0.09), (0.16, 0.058, 0.05)], 9), 0.0045, 12).build("DetCord", g["det_cord"], c, root)
	Mesh().box((0.08, 0.004, 0.03), (0.0, 0.058, -0.08)).build("Label", g["safety"], c, root)


def lance(c, root):
	"""Thermal lance frame: thermite cartridges behind a heating grid, with a control box."""
	g = G
	frame_m = Mesh()
	frame_m.box((0.42, 0.04, 0.03), (0, 0.02, 0.295))
	frame_m.box((0.42, 0.04, 0.03), (0, 0.02, -0.295))
	frame_m.box((0.03, 0.04, 0.62), (0.195, 0.02, 0))
	frame_m.box((0.03, 0.04, 0.62), (-0.195, 0.02, 0))
	frame_m.box((0.36, 0.012, 0.56), (0, 0.006, 0))
	frame_m.build("Frame", g["gunmetal"], c, root, 0.004, 2)
	cart = Mesh()
	for i in range(3):
		for j in range(2):
			cart.cyl(0.042, 0.05, (-0.105 + i * 0.105, 0.04, 0.12 - j * 0.15), (90, 0, 0), segs=20)
	cart.build("Cartridges", g["thermite"], c, root, 0.003, 1)
	caps = Mesh()
	for i in range(3):
		for j in range(2):
			caps.cyl(0.03, 0.008, (-0.105 + i * 0.105, 0.068, 0.12 - j * 0.15), (90, 0, 0), segs=16)
	caps.build("CartridgeCaps", g["steel_dark"], c, root, 0.0015, 1)
	grid = Mesh()
	for i in range(7):
		grid.box((0.006, 0.006, 0.34), (-0.15 + i * 0.05, 0.078, 0.045))
	for j in range(3):
		grid.box((0.33, 0.006, 0.006), (0, 0.079, 0.2 - j * 0.15))
	grid.build("HeatGrid", g["steel"], c, root)
	Mesh().box((0.3, 0.02, 0.05), (0, 0.065, 0.2)).build("GlowBar", g["glow"], c, root, 0.004, 1)
	ctl = Mesh().box((0.2, 0.06, 0.1), (0, 0.06, -0.21))
	ctl.build("ControlBox", g["olive"], c, root, 0.006, 2)
	Mesh().box((0.08, 0.003, 0.03), (-0.04, 0.0915, -0.2)).build("Screen", g["screen_red"], c, root)
	Mesh().cyl(0.006, 0.004, (0.05, 0.092, -0.2), (90, 0, 0), segs=12).build("Led", g["led_red"], c, root)
	handles = Mesh()
	for x in (-0.23, 0.23):
		handles.tube(bezier([(x * 0.86, 0.03, 0.15), (x, 0.06, 0.12), (x, 0.06, -0.12), (x * 0.86, 0.03, -0.15)], 5), 0.008, 8)
	handles.build("Handles", g["rubber"], c, root)
	tanks = Mesh()
	for x in (-0.15, 0.15):
		tanks.cyl(0.022, 0.09, (x, 0.07, -0.215), segs=16)
		tanks.sphere(0.022, (x, 0.07, -0.17), 12, (1, 1, 0.6))
	tanks.build("GasTanks", g["orange"], c, root, 0.0, 1)
	Mesh().tube(bezier([(-0.15, 0.08, -0.16), (-0.12, 0.1, -0.12), (-0.06, 0.09, -0.15), (-0.02, 0.09, -0.16)], 5), 0.004, 6).build("Hose", g["cable"], c, root)


def shield(c, root):
	"""Deployable shield, 1.1 x 1.05 m, front toward +Y, legs behind."""
	g = G
	Mesh().box((1.1, 0.06, 1.05), (0, 0, 0.525)).build("Panel", g["gunmetal2"], c, root, 0.012, 2)
	plates = Mesh()
	bolts = Mesh()
	for i in range(2):
		for j in range(2):
			cx, cz = -0.27 + i * 0.54, 0.27 + j * 0.42
			plates.box((0.5, 0.012, 0.38 if j == 0 else 0.3), (cx, 0.036, cz))
			for dx in (-0.22, 0.22):
				for dz in (-0.15, 0.12):
					hexbolt(bolts, (cx + dx, 0.0425, cz + dz), (-90, 0, 0), 0.006)
	plates.build("ArmorPlates", g["gunmetal"], c, root, 0.004, 1)
	bolts.build("Bolts", g["steel"], c, root)
	Mesh().box((0.36, 0.07, 0.06), (0, 0.005, 0.86)).build("SlitFrame", g["plastic"], c, root, 0.004, 1)
	Mesh().box((0.32, 0.072, 0.032), (0, 0.006, 0.86)).build("SlitGlass", g["glass"], c, root)
	band = Mesh().box((1.0, 0.012, 0.07), (0, 0.035, 1.0))
	band.build("HazardBand", g["black"], c, root, 0.002, 1)
	stripes = Mesh()
	for i in range(12):
		x0 = -0.48 + i * 0.085
		quad = [(x0, -0.035), (x0 + 0.04, -0.035), (x0 + 0.07, 0.035), (x0 + 0.03, 0.035)]
		f = [stripes.bm.verts.new(Vector((x, 0.0418, 1.0 + z))) for x, z in quad]
		b = [stripes.bm.verts.new(Vector((x, 0.04, 1.0 + z))) for x, z in quad]
		stripes.bm.faces.new(f)
		stripes.bm.faces.new(list(reversed(b)))
		for k in range(4):
			stripes.bm.faces.new((f[k], f[(k + 1) % 4], b[(k + 1) % 4], b[k]))
	stripes.build("HazardStripes", g["yellow"], c, root, smooth=False)
	trim = Mesh()
	trim.tube([(-0.55, 0.0, 0.02), (-0.55, 0.0, 1.03), (0.55, 0.0, 1.03), (0.55, 0.0, 0.02)], 0.035, 8, cap=True)
	trim.build("RubberTrim", g["rubber"], c, root)
	legs = Mesh()
	for x in (-0.42, 0.42):
		legs.tube([(x, -0.03, 0.85), (x, -0.42, 0.02)], 0.022, 8)
		legs.box((0.08, 0.12, 0.012), (x, -0.44, 0.006))
		legs.cyl(0.028, 0.03, (x, -0.04, 0.85), (0, 90, 0), segs=16)
	legs.build("Legs", g["gunmetal"], c, root, 0.0, 1)
	grips = Mesh()
	for z in (0.45, 0.7):
		grips.tube(bezier([(-0.12, -0.03, z), (-0.1, -0.09, z), (0.1, -0.09, z), (0.12, -0.03, z)], 4), 0.014, 8)
	grips.build("Grips", g["rubber"], c, root)
	text_mesh("RENFORT 3", 0.06, g["stencil"], c, root, frame(Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0)), (-0.27, 0.0431, 0.12)))


def wire(c, root):
	"""Concertina wire across 1.9 m, with end stakes."""
	g = G
	rng = random.Random(3)
	coil = helix((0, 0, 0.22), 0.21, 1.86, 9, "X", 20)
	Mesh().tube(coil, 0.0022, 5, cap=True).build("Coil", g["steel"], c, root, smooth=True)
	barbs = Mesh()
	for i in range(0, len(coil) - 1, 3):
		p = coil[i]
		d = (coil[i + 1] - p).normalized()
		for s in (-1, 1):
			a = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
			barbs.box_m(frame(a, d.cross(a).normalized(), d, p), (0.018, 0.0014, 0.0014))
	barbs.build("Barbs", g["steel"], c, root, smooth=False)
	lines = Mesh()
	for y, z in ((-0.2, 0.06), (0.0, 0.43), (0.2, 0.06)):
		lines.tube([(-0.95, y, z), (-0.3, y, z - 0.01), (0.3, y, z - 0.01), (0.95, y, z)], 0.0016, 5)
	lines.build("LineWires", g["steel_dark"], c, root)
	stakes = Mesh()
	for x in (-0.95, 0.95):
		stakes.box((0.04, 0.008, 0.52), (x, 0, 0.24))
		stakes.box((0.008, 0.04, 0.52), (x, 0, 0.24))
		stakes.box((0.07, 0.07, 0.01), (x, 0, 0.005))
	stakes.build("Stakes", g["olive_dark"], c, root, 0.0015, 1)


def tripwire_emitter(c, root):
	"""Laser emitter for the doorway alarm; the lens looks toward +X."""
	g = G
	Mesh().box((0.045, 0.055, 0.09), (0, 0, 0)).build("Body", g["olive"], c, root, 0.005, 2)
	Mesh().box((0.012, 0.06, 0.07), (-0.026, 0, 0)).build("Mount", g["polymer"], c, root, 0.002, 1)
	Mesh().cyl(0.012, 0.012, (0.027, 0, 0.018), (0, 90, 0), segs=16).build("LensBarrel", g["anod"], c, root, 0.001, 1)
	Mesh().cyl(0.0085, 0.002, (0.0335, 0, 0.018), (0, 90, 0), segs=16).build("Lens", g["laser_lens"], c, root)
	Mesh().cyl(0.0035, 0.003, (0.0235, 0.0, -0.025), (0, 90, 0), segs=10).build("Led", g["led_red"], c, root)
	Mesh().cyl(0.012, 0.02, (0, 0, -0.054), segs=16).build("BatteryCap", g["plastic"], c, root, 0.002, 1)
	Mesh().cyl(0.0012, 0.05, (-0.012, 0.015, 0.07), segs=6).build("Antenna", g["plastic"], c, root)
	bolts = Mesh()
	ribs = Mesh()
	for y in (-0.018, 0.018):
		for z in (-0.033, 0.033):
			hexbolt(bolts, (0.022, y, z), (0, 90, 0), 0.0019)
	for z in (-0.033, -0.026, -0.019, -0.012, -0.005):
		ribs.box((0.031, 0.0025, 0.003), (-0.002, 0.028, z))
	bolts.build("FaceFasteners", g["steel_dark"], c, root)
	ribs.build("GripRibs", g["rubber"], c, root, 0.0007, 2)


def bomb(c, root):
	"""Bomb case on the floor, screen facing +Y."""
	g = G
	Mesh().box((0.55, 0.38, 0.2), (0, 0, 0.1)).build("Case", g["olive_dark"], c, root, 0.02, 2)
	ribs = Mesh()
	for x in (-0.2, -0.07, 0.07, 0.2):
		ribs.box((0.025, 0.386, 0.04), (x, 0, 0.14))
	ribs.build("Ribs", g["olive_dark"], c, root, 0.006, 1)
	latch = Mesh()
	for x in (-0.15, 0.15):
		latch.box((0.06, 0.02, 0.05), (x, 0.195, 0.15))
	latch.build("Latches", g["steel_dark"], c, root, 0.003, 1)
	tanks = Mesh()
	for i, y in enumerate((-0.11, 0.0, 0.11)):
		tanks.cyl(0.05, 0.42, (0, y, 0.25), (0, 90, 0), segs=24)
		tanks.sphere(0.05, (0.21, y, 0.25), 16, (0.4, 1, 1))
		tanks.sphere(0.05, (-0.21, y, 0.25), 16, (0.4, 1, 1))
	tanks.build("Tanks", g["canister"], c, root)
	straps = Mesh()
	for x in (-0.13, 0.13):
		straps.box((0.04, 0.36, 0.012), (x, 0, 0.306))
		straps.box((0.04, 0.012, 0.1), (x, 0.18, 0.255))
		straps.box((0.04, 0.012, 0.1), (x, -0.18, 0.255))
	straps.build("Straps", g["webbing"], c, root, 0.002, 1)
	ctl = Mesh().box((0.22, 0.06, 0.12), (0.0, 0.17, 0.26))
	ctl.build("ControlBox", g["gunmetal"], c, root, 0.006, 2)
	Mesh().box((0.15, 0.004, 0.05), (-0.01, 0.2015, 0.275)).build("Screen", g["screen_red"], c, root)
	keys = Mesh()
	for i in range(4):
		keys.box((0.02, 0.006, 0.012), (-0.06 + i * 0.03, 0.202, 0.228))
	keys.build("Keys", g["polymer"], c, root, 0.001, 1)
	Mesh().cyl(0.006, 0.006, (0.09, 0.202, 0.28), (90, 0, 0), segs=12).build("Led", g["led_red"], c, root)
	wires = [("red_wire", [(0.11, 0.17, 0.3), (0.18, 0.14, 0.33), (0.22, 0.05, 0.31), (0.22, -0.05, 0.3)]),
			 ("blue_wire", [(0.1, 0.16, 0.31), (0.15, 0.1, 0.35), (0.12, 0.0, 0.32), (0.08, -0.1, 0.31)]),
			 ("cable", [(-0.11, 0.17, 0.3), (-0.17, 0.12, 0.34), (-0.2, 0.0, 0.31), (-0.14, -0.11, 0.31)])]
	for mat, pts in wires:
		Mesh().tube(bezier(pts, 6), 0.005, 6).build("Wire_" + mat, g[mat], c, root)
	text_mesh("DANGER", 0.035, g["stencil"], c, root, frame(Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0)), (0.0, 0.1905, 0.06)))


def defuser(c, root):
	"""Defuser device dropped on the bomb, orange so it reads from afar."""
	g = G
	Mesh().box((0.24, 0.16, 0.12), (0, 0, 0.1)).build("Housing", g["orange"], c, root, 0.012, 2)
	Mesh().box((0.25, 0.17, 0.03), (0, 0, 0.045)).build("Base", g["gunmetal"], c, root, 0.006, 1)
	legs = Mesh()
	for x in (-0.1, 0.1):
		for y in (-0.06, 0.06):
			legs.cyl(0.012, 0.035, (x, y, 0.0175), segs=12, r2=0.006)
	legs.build("Legs", g["steel_dark"], c, root, 0.0, 1)
	Mesh().box((0.13, 0.006, 0.055), (-0.03, 0.082, 0.11)).build("ScreenFrame", g["plastic"], c, root, 0.002, 1)
	Mesh().box((0.115, 0.002, 0.042), (-0.03, 0.0855, 0.11)).build("Screen", g["screen_green"], c, root)
	Mesh().cyl(0.007, 0.006, (0.075, 0.083, 0.125), (90, 0, 0), segs=12).build("Led", g["led_amber"], c, root)
	Mesh().cyl(0.009, 0.006, (0.075, 0.083, 0.095), (90, 0, 0), segs=12).build("Button", g["plastic"], c, root)
	Mesh().tube(bezier([(-0.08, 0.0, 0.16), (-0.08, 0.0, 0.2), (-0.05, 0.0, 0.225), (0.05, 0.0, 0.225), (0.08, 0.0, 0.2), (0.08, 0.0, 0.16)], 5), 0.011, 10).build("Handle", g["rubber"], c, root)
	ant = Mesh()
	ant.cyl(0.008, 0.016, (0.095, -0.055, 0.168), segs=12)
	ant.cyl(0.0022, 0.12, (0.095, -0.055, 0.236), segs=6)
	ant.build("Antenna", g["plastic"], c, root)
	vents = Mesh()
	for i in range(5):
		vents.box((0.004, 0.1, 0.008), (0.1215, 0, 0.07 + i * 0.013))
		vents.box((0.004, 0.1, 0.008), (-0.1215, 0, 0.07 + i * 0.013))
	vents.build("Vents", g["gunmetal"], c, root)
	Mesh().box((0.1, 0.004, 0.02), (0.0, -0.081, 0.13)).build("Stripe", g["stencil"], c, root)


def helmet(c, root):
	"""Helmet shell. Origin at the base of the dome, as the game attaches it."""
	g = G
	Mesh().dome(0.118, (0, 0, 0), 32, (1, 1.12, 0.78)).build("Shell", g["main"], c, root)
	inner = Mesh().dome(0.112, (0, 0, -0.001), 24, (1, 1.12, 0.74))
	bmesh.ops.reverse_faces(inner.bm, faces=inner.bm.faces[:])
	inner.build("Liner", g["webbing"], c, root)
	Mesh().torus(0.116, 0.0055, (0, 0, 0.002), seg=48, ring=8, scale=(1, 1.12, 1)).build("Rim", g["main"], c, root)
	rails = Mesh()
	for s in (-1, 1):
		rails.box((0.008, 0.09, 0.014), (s * 0.113, 0.0, 0.032), (0, s * -18, 0))
		for i in range(5):
			rails.box((0.009, 0.006, 0.018), (s * 0.117, (i - 2) * 0.017, 0.032))
		Mesh().sphere(0.032, (s * 0.108, -0.015, -0.029), 14, (0.50, 1.06, 1.26)).build("EarCup", g["polymer"], c, root)
		Mesh().tube([(s * 0.103, 0.046, -0.003), (s * 0.085, 0.059, -0.055),
					 (s * 0.046, 0.055, -0.098), (0, 0.055, -0.103)], 0.0045, 6).build("ChinWeb", g["webbing"], c, root)
	rails.build("Rails", g["polymer"], c, root, 0.002, 1)
	mount = Mesh()
	for s in (-1, 1):
		mount.box((0.008, 0.012, 0.047), (s * 0.020, 0.123, 0.038), (-25, s * 12, 0))
	mount.box((0.04, 0.014, 0.032), (0, 0.128, 0.045), (-25, 0, 0))
	mount.box((0.022, 0.02, 0.012), (0, 0.137, 0.03))
	mount.build("NVGMount", g["polymer"], c, root, 0.002, 1)
	Mesh().box((0.06, 0.04, 0.004), (0, -0.03, 0.093), (12, 0, 0)).build("Patch", g["accent"], c, root, 0.001, 1)
	straps = Mesh()
	for s in (-1, 1):
		straps.box((0.006, 0.018, 0.06), (s * 0.11, 0.0, -0.028))
	straps.build("Straps", g["webbing"], c, root)
	goggle = Mesh()
	goggle.box((0.17, 0.018, 0.034), (0, 0.128, -0.03))
	goggle.build("GoggleFrame", g["polymer"], c, root, 0.006, 2)
	lenses = Mesh()
	for s in (-1, 1):
		lenses.box((0.066, 0.004, 0.024), (s * 0.039, 0.1375, -0.03), (0, 0, s * -8))
	lenses.build("GoggleLenses", g["visor"], c, root, 0.003, 1)
	Mesh().torus(0.1, 0.004, (0, 0.012, -0.03), seg=48, ring=6, sq=2.0, scale=(1, 1.2, 1)).build("GoggleStrap", g["webbing"], c, root)


def vest(c, root):
	"""Plate carrier around the torso; front toward +Y. Outer size about 0.41 x 0.4 x 0.43."""
	g = G
	body = Mesh()
	body.prism([(-0.15, -0.15), (-0.12, -0.166), (0.12, -0.166), (0.15, -0.15),
				(0.155, 0.082), (0.105, 0.162), (-0.105, 0.162), (-0.155, 0.082)], 0.05, (0, 0.125, 0))
	body.box((0.31, 0.05, 0.35), (0, -0.13, 0.01))
	for s in (-1, 1):
		body.box((0.05, 0.24, 0.17), (s * 0.165, 0, -0.07))
		body.box((0.065, 0.27, 0.07), (s * 0.1, 0, 0.19))
	body.build("Carrier", g["main"], c, root, 0.012, 2)
	Mesh().box((0.27, 0.026, 0.22), (0, 0.16, 0.03)).build("PlatePocket", g["accent"], c, root, 0.008, 2)
	molle = Mesh()
	for s in (-1, 1):
		for z in (-0.12, -0.075, -0.03):
			molle.box((0.007, 0.21, 0.022), (s * 0.192, 0, z))
		for x in (0.04, 0.095):
			for i in range(6):
				molle.box((0.003, 0.004, 0.008), (s*x, 0.179, -0.06 + 0.025*i))
	for z in (-0.06, -0.035, -0.01, 0.015, 0.04, 0.065):
		molle.box((0.27, 0.006, 0.011), (0, 0.175, z))
	for z in (-0.06, -0.025, 0.01):
		molle.box((0.27, 0.006, 0.011), (0, -0.158, z))
	molle.build("Molle", g["webbing"], c, root)
	pouches = Mesh()
	for x in (-0.085, 0.0, 0.085):
		pouches.box((0.07, 0.045, 0.1), (x, 0.195, -0.105))
	pouches.build("MagPouches", g["main"], c, root, 0.006, 2)
	flaps = Mesh()
	for x in (-0.085, 0.0, 0.085):
		flaps.box((0.074, 0.05, 0.02), (x, 0.196, -0.052))
		flaps.box((0.054, 0.008, 0.038), (x, 0.218, -0.070), (-8, 0, 0))
		m = Mesh().box((0.073, 0.007, 0.009), (x, 0.218, -0.115))
		m.build("Keeper", g["webbing"], c, root, 0.002, 1)
	flaps.build("Flaps", g["main"], c, root, 0.004, 1)
	buckles = Mesh()
	for x in (-0.085, 0.0, 0.085):
		buckles.box((0.022, 0.006, 0.018), (x, 0.222, -0.062))
	for s in (-1, 1):
		buckles.box((0.03, 0.012, 0.024), (s * 0.1, 0.14, 0.18))
	buckles.build("Buckles", g["plastic"], c, root, 0.002, 1)
	Mesh().tube(bezier([(-0.05, -0.155, 0.15), (-0.04, -0.18, 0.19), (0.04, -0.18, 0.19), (0.05, -0.155, 0.15)], 4), 0.009, 8).build("DragHandle", g["webbing"], c, root)
	Mesh().box((0.06, 0.035, 0.12), (0.19, 0.02, -0.06)).build("RadioPouch", g["main"], c, root, 0.006, 2)
	ant = Mesh()
	ant.cyl(0.005, 0.02, (0.2, 0.02, 0.01), segs=8)
	ant.cyl(0.0022, 0.16, (0.2, 0.02, 0.1), segs=6)
	ant.build("RadioAntenna", g["plastic"], c, root)


def pouch(c, root):
	g = G
	Mesh().tube([(-0.036, 0.028, 0.040), (-0.031, 0.032, 0.027), (0.031, 0.032, 0.027),
				 (0.036, 0.028, 0.040)], 0.002, 6).build("FlapBinding", g["webbing"], c, root)
	Mesh().box((0.085, 0.055, 0.1), (0, 0, -0.005)).build("Body", g["main"], c, root, 0.008, 2)
	Mesh().box((0.09, 0.06, 0.022), (0, 0.001, 0.046)).build("Flap", g["main"], c, root, 0.005, 1)
	Mesh().box((0.022, 0.006, 0.02), (0, 0.031, 0.036)).build("Buckle", g["plastic"], c, root, 0.002, 1)
	Mesh().box((0.06, 0.004, 0.01), (0, 0.0285, -0.02)).build("Strap", g["webbing"], c, root)


def backpack(c, root):
	"""Assault pack worn on the back: its outside faces -Y (away from the body)."""
	g = G
	Mesh().box((0.28, 0.12, 0.33), (0, 0, 0)).build("Body", g["main"], c, root, 0.03, 2)
	Mesh().box((0.2, 0.04, 0.17), (0, -0.075, -0.06)).build("FrontPocket", g["main"], c, root, 0.015, 2)
	straps = Mesh()
	for x in (-0.09, 0.09):
		straps.tube([(x, 0.017, 0.155), (x, 0.063, 0.14), (x, 0.073, 0.065),
					 (x * 1.26, 0.068, -0.071), (x * 1.3, 0.045, -0.128)], 0.011, 8)
		for z in (-0.078, 0.085):
			straps.box((0.014, 0.12, 0.019), (x / 0.09 * 0.14, 0, z), (9, 0, 0))
		straps.box((0.03, 0.135, 0.012), (x, 0, 0.13))
		straps.box((0.03, 0.135, 0.012), (x, 0, -0.12))
	for z in (-0.02, 0.05):
		straps.box((0.286, 0.012, 0.02), (0, -0.062, z))
	straps.build("Straps", g["webbing"], c, root, 0.002, 1)
	buckles = Mesh()
	for x in (-0.09, 0.09):
		buckles.box((0.035, 0.012, 0.025), (x, -0.1, -0.03))
	buckles.build("Buckles", g["plastic"], c, root, 0.002, 1)
	Mesh().tube(bezier([(-0.05, 0.0, 0.16), (-0.04, 0.0, 0.2), (0.04, 0.0, 0.2), (0.05, 0.0, 0.16)], 4), 0.008, 8).build("Handle", g["webbing"], c, root)
	Mesh().cyl(0.035, 0.14, (0.16, 0.0, -0.06), segs=16).build("Bottle", g["polymer"], c, root, 0.004, 1)
	Mesh().box((0.06, 0.004, 0.04), (0, -0.0965, 0.0)).build("Patch", g["accent"], c, root, 0.001, 1)


def kneepad(c, root):
	g = G
	for z in (-0.022, 0.021):
		Mesh().tube([(-0.041, 0.019, z), (-0.028, 0.026, z+0.006), (0.028, 0.026, z+0.006),
					 (0.041, 0.019, z)], 0.003, 6).build("CapRib", g["rubber"], c, root)
	Mesh().sphere(0.055, (0, 0.005, 0), 20, (1, 0.45, 1.1)).build("Cap", g["polymer"], c, root)
	Mesh().box((0.06, 0.006, 0.025), (0, 0.03, 0.0)).build("Logo", g["main"], c, root, 0.002, 1)
	straps = Mesh()
	for z in (-0.04, 0.04):
		straps.box((0.12, 0.05, 0.018), (0, -0.015, z))
	straps.build("Straps", g["webbing"], c, root, 0.003, 1)


def sole_flex_cuts(mesh):
	"""Cut across each tread row so the rubber can follow the flexing foot."""
	bm = bmesh.new()
	bm.from_mesh(mesh)
	for row in range(9):
		y = -0.12 + row * 0.03
		bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
							   dist=1e-6, plane_co=(0, y, 0), plane_no=(0, 1, 0))
	bm.to_mesh(mesh)
	bm.free()


def boot(c, root):
	"""Combat boot, toe toward +Y, shaft above the ankle. About 0.12 x 0.28 x 0.17."""
	g = G
	prof = [(-0.13, -0.032), (0.125, -0.032), (0.135, -0.012), (0.12, 0.012), (0.05, 0.03), (-0.01, 0.06), (-0.03, 0.105), (-0.075, 0.112), (-0.125, 0.105), (-0.14, 0.02)]
	Mesh().prism(prof, 0.105, rot=(0, 0, 90)).build("Upper", g["leather"], c, root, 0.012, 2)
	Mesh().prism([(-0.135, 0.1), (-0.025, 0.093), (-0.028, 0.108), (-0.075, 0.115), (-0.128, 0.108)], 0.11, rot=(0, 0, 90)).build("Collar", g["webbing"], c, root, 0.004, 1)
	sole = Mesh()
	sole.box((0.115, 0.275, 0.026), (0, -0.002, -0.046))
	outsole = sole.build("Sole", g["sole"], c, root, 0.006, 1)
	evaluated = outsole.evaluated_get(bpy.context.evaluated_depsgraph_get())
	flex_mesh = bpy.data.meshes.new_from_object(evaluated)
	base_mesh = outsole.data
	outsole.modifiers.clear()
	outsole.data = flex_mesh
	bpy.data.meshes.remove(base_mesh)
	sole_flex_cuts(flex_mesh)
	# Overlap the leather upper when the toe flexes independently of the heel.
	for vertex in flex_mesh.vertices:
		vertex.co.z += 0.012 * (vertex.co.z + 0.059) / 0.026
	lugs = Mesh()
	for i in range(9):
		for s in (-1, 1):
			lugs.box((0.047, 0.015, 0.0028), (s * 0.027, -0.12 + i * 0.03, -0.0591), (0, 0, s * 19))
	lugs.build("Lugs", g["sole"], c, root, 0.0006, 1)
	Mesh().box((0.11, 0.05, 0.03), (0, 0.11, -0.012)).build("ToeCap", g["rubber"], c, root, 0.01, 2)

	def instep(y):
		if y >= -0.01:
			return 0.03 + (0.05 - y) / 0.06 * 0.03
		return 0.06 + (-0.01 - y) / 0.02 * 0.045

	laces = Mesh()
	for i in range(6):
		y = 0.045 - i * 0.014
		for s in (-1, 1):
			laces.tube([(s * 0.028, y, instep(y)), (0, y-0.005, instep(y-0.005)+0.004),
						(-s * 0.028, y-0.011, instep(y-0.011))], 0.0022, 6)
	laces.build("Laces", g["webbing"], c, root)
	Mesh().box((0.03, 0.01, 0.025), (0, -0.135, 0.11)).build("PullTab", g["webbing"], c, root, 0.002, 1)


def armband(c, root):
	g = G
	for z in (-0.010, 0.010):
		Mesh().torus(0.065, 0.002, (0, 0, z), seg=32, ring=5, sq=3.2).build("Binding", g["webbing"], c, root)
	Mesh().torus(0.064, 0.009, (0, 0, 0), seg=32, ring=8, sq=3.2).build("Band", g["accent"], c, root)
	Mesh().box((0.04, 0.006, 0.035), (0, 0.072, 0)).build("Patch", g["main"], c, root, 0.002, 1)


def vm_sleeve(c, root):
	"""First-person forearm: 1 m along Y (scaled to the arm length in the game), hand toward +Y."""
	g = G
	Mesh().cyl(0.04, 0.9, (0, -0.05, 0), (90, 0, 0), segs=20, r2=0.044).build("Sleeve", g["main"], c, root, 0.008, 1)
	folds = Mesh()
	for y, r in ((-0.35, 0.044), (-0.2, 0.043), (-0.05, 0.042), (0.12, 0.041), (0.28, 0.0405)):
		folds.torus(r, 0.004, (0, y, 0), (90, 0, 0), 20, 6, sq=1.6)
	folds.build("Folds", g["main"], c, root)
	Mesh().cyl(0.0385, 0.16, (0, 0.43, 0), (90, 0, 0), segs=20).build("Cuff", g["glove"], c, root, 0.006, 1)
	Mesh().box((0.03, 0.012, 0.035), (0, 0.37, 0.036)).build("Watch", g["polymer"], c, root, 0.003, 1)


def vm_glove(c, root):
	"""Gloved hand closed on a grip, about 0.07 x 0.1 x 0.085."""
	g = G
	Mesh().box((0.07, 0.07, 0.05), (0, -0.01, 0.01)).build("Palm", g["glove"], c, root, 0.015, 2)
	fingers = Mesh()
	for i in range(4):
		x = -0.026 + i * 0.0175
		fingers.torus(0.017, 0.0085, (x, 0.028, -0.006), (0, 90, 0), 12, 8, arc=0.62)
	fingers.build("Fingers", g["glove"], c, root)
	Mesh().box((0.066, 0.03, 0.014), (0, 0.022, 0.032)).build("KnuckleGuard", g["polymer"], c, root, 0.005, 1)
	thumb = Mesh().tube(bezier([(0.034, -0.02, 0.0), (0.045, 0.0, -0.01), (0.04, 0.025, -0.022)], 4), 0.011, 8)
	thumb.build("Thumb", g["glove"], c, root)
	Mesh().box((0.074, 0.02, 0.054), (0, -0.05, 0.005)).build("Strap", g["webbing"], c, root, 0.004, 1)


MODELS = [
	("drone", drone), ("frag", frag), ("impact", impact), ("sonar", sonar),
	("breach_strip", breach_strip), ("breach_detonator", breach_detonator), ("breach_pack", breach_pack),
	("lance", lance), ("shield", shield), ("wire", wire), ("tripwire_emitter", tripwire_emitter),
	("bomb", bomb), ("defuser", defuser),
	("helmet", helmet), ("vest", vest), ("pouch", pouch), ("backpack", backpack),
	("kneepad", kneepad), ("boot", boot), ("armband", armband), ("vm_sleeve", vm_sleeve), ("vm_glove", vm_glove),
]


# ---------------------------------------------------------------- export and preview

# These assets were originally published from individual builds. Keep their
# node names even when a different collection takes the same name first.
LEGACY_NAMES = {
	"shield": {"Bolts", "HazardBand", "HazardStripes"},
	"bomb": {"ControlBox", "Keys", "Led", "Ribs", "Screen", "Straps"},
	"helmet": {"Straps"},
	"boot": {"Collar"},
	"armband": {"Band", "Patch.001"},
}


def export(c):
	import gunkit as gk

	vl = bpy.context.view_layer
	vl.active_layer_collection = vl.layer_collection.children[c.name]
	path = os.path.join(OUT, c.name + ".glb")
	triangulation = gk.export_tangents(c.all_objects)
	renamed = []
	materials = {slot.material for obj in c.all_objects for slot in obj.material_slots if slot.material}

	def export_name(block, name, registry):
		if block.name == name:
			return
		source = registry.get(name)
		if source:
			renamed.append((source, source.name))
			source.name = "_ExportSource_" + name
		renamed.append((block, block.name))
		block.name = name

	try:
		for mat in materials:
			if name := mat.get("breche_export_name"):
				export_name(mat, name, bpy.data.materials)
		parts = {obj.name.split(".")[0]: obj for obj in c.all_objects}
		for name in sorted(LEGACY_NAMES.get(c.name, ())):
			export_name(parts[name.split(".")[0]], name, bpy.data.objects)
		bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_active_collection=True, export_tangents=True,
								  export_apply=True, export_yup=True, export_cameras=False, export_lights=False)
	finally:
		for mat, name in reversed(renamed):
			mat.name = name
		for obj, modifier in triangulation:
			obj.modifiers.remove(modifier)
	return path


def stats(c):
	dg = bpy.context.evaluated_depsgraph_get()
	tris = 0
	lo = Vector((1e9, 1e9, 1e9))
	hi = -lo
	for o in c.all_objects:
		if o.type != "MESH":
			continue
		ev = o.evaluated_get(dg)
		me = ev.to_mesh()
		me.calc_loop_triangles()
		tris += len(me.loop_triangles)
		for v in me.vertices:
			p = ev.matrix_world @ v.co
			lo = Vector(map(min, lo, p))
			hi = Vector(map(max, hi, p))
		ev.to_mesh_clear()
	return tris, hi - lo, lo


def main():
	sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
	import gunkit as gk
	from asset_preview import sheet

	argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
	want = [a for a in argv if not a.startswith("--")]
	do_preview = "--no-preview" not in argv
	stats_only = "--stats-only" in argv
	tints_only = "--tints-only" in argv
	os.makedirs(OUT, exist_ok=True)
	os.makedirs(BUILD, exist_ok=True)
	basename = "breche_tints" if tints_only else "breche_models"
	if "--operator-kit" in argv:
		basename = "operator_kit"
		want = ["helmet", "vest", "backpack", "pouch", "kneepad", "boot", "armband"]
	blend_path = os.path.join(BUILD, basename + ".blend")
	if "--reexport" in argv:
		bpy.ops.wm.open_mainfile(filepath=blend_path)
		for name, _ in MODELS:
			if not want or name in want:
				c = bpy.data.collections[name]
				print("REEXPORTED", export(c), flush=True)
		return
	for o in list(bpy.data.objects):
		bpy.data.objects.remove(o, do_unlink=True)
	make_materials()
	do_bake = not stats_only and "--no-bake" not in argv
	if do_bake:
		register_finishes()
	scn = bpy.context.scene
	built = []
	for name, fn in MODELS:
		if want and name not in want and not tints_only:
			continue
		c = bpy.data.collections.new(name)
		scn.collection.children.link(c)
		root = bpy.data.objects.new(name + "_root", None)
		c.objects.link(root)
		fn(c, root)
		if tints_only:
			if want and name not in want:
				continue
			if not any(slot.material and slot.material.name in TEAM_TINTS
					   for obj in c.all_objects for slot in obj.material_slots):
				continue
		bpy.context.view_layer.update()
		if stats_only:
			tris, size, low = stats(c)
			print("MODEL", name, tris, tuple(size), tuple(low), flush=True)
			continue
		if do_bake:
			gk.bake_gun(c, root, 1024, os.path.join(BUILD, "model_textures"), preserve_objects=True, samples=16)
		path = export(c)
		tris, size, low = stats(c)
		print("MODEL %-18s %6d tris  %.3f x %.3f x %.3f m  %s (%d KB)" % (name, tris, size.x, size.y, size.z, os.path.basename(path), os.path.getsize(path) // 1024), flush=True)
		built.append((c, root, size, low))
	if stats_only:
		return
	bpy.ops.wm.save_as_mainfile(filepath=blend_path)
	if do_preview and built:
		sheet(built, basename, columns=4 if tints_only else 6, size=(390, 320))
	print("BUILD DONE", len(built))


if __name__ == "__main__":
	main()
