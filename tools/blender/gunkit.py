"""Gun-making kit for build_weapons.py: smooth profiles, lofts, lathes, boolean cuts, and the texture bake.

Every gun is modelled from parts that each carry a "look" material (base colour, metal, roughness, how its
edges wear, its grain). bake_gun() then turns the whole gun into one texture set with Cycles:
	albedo  (colour with worn edges, dirt in the creases and ambient occlusion),
	orm     (G roughness, B metallic, the glTF layout),
	normal  (tangent space: rounded edges from the Bevel node and the grain of each material),
and gives every baked part one material using them. Glass, reticles and fibre optics stay unbaked.
"""
import bpy
import bmesh
import math
import os
from array import array
from mathutils import Vector, Matrix

import build_models as bm

LOOKS = {}
CUTTERS = "GunCutters"


# ---------------------------------------------------------------- 2D profiles

def fillet(pts, radii, steps=4):
	"""Closed polygon of 2D points with each corner rounded (radii: one number or one per corner)."""
	n = len(pts)
	if not isinstance(radii, (list, tuple)):
		radii = [radii] * n
	P = [Vector(p) for p in pts]
	out = []
	for i in range(n):
		r = radii[i]
		p, a, b = P[i], P[i - 1], P[(i + 1) % n]
		u, v = a - p, b - p
		la, lb = u.length, v.length
		if r <= 0 or la < 1e-6 or lb < 1e-6:
			out.append(p.copy())
			continue
		u.normalize()
		v.normalize()
		ang = math.acos(max(-1.0, min(1.0, u.dot(v))))
		if ang > math.pi - 0.02 or ang < 0.02:
			out.append(p.copy())
			continue
		d = min(r / math.tan(ang / 2), la * 0.49, lb * 0.49)
		re = d * math.tan(ang / 2)
		t1, t2 = p + u * d, p + v * d
		c = p + (u + v).normalized() * (re / math.sin(ang / 2))
		a1 = math.atan2(t1.y - c.y, t1.x - c.x)
		a2 = math.atan2(t2.y - c.y, t2.x - c.x)
		da = a2 - a1
		while da > math.pi:
			da -= math.tau
		while da < -math.pi:
			da += math.tau
		for k in range(steps + 1):
			t = a1 + da * k / steps
			out.append(Vector((c.x + re * math.cos(t), c.y + re * math.sin(t))))
	return [(q.x, q.y) for q in out]


def rrect(w, h, r, steps=3, cx=0.0, cy=0.0):
	"""Rounded rectangle centred on (cx, cy), counter-clockwise."""
	x, y = w / 2, h / 2
	return fillet([(cx - x, cy - y), (cx + x, cy - y), (cx + x, cy + y), (cx - x, cy + y)], r, steps)


def rtrap(w_bot, w_top, h, r, steps=3, cy=0.0):
	"""Rounded trapezoid (narrower or wider at the top), centred on x = 0."""
	return fillet([(-w_bot / 2, cy - h / 2), (w_bot / 2, cy - h / 2), (w_top / 2, cy + h / 2), (-w_top / 2, cy + h / 2)], r, steps)


def oval(w, h, n=20, cx=0.0, cy=0.0, sq=1.0):
	"""Ellipse; sq > 1 squares it off (superellipse)."""
	out = []
	for k in range(n):
		a = k / n * math.tau
		c, s = math.cos(a), math.sin(a)
		x = math.copysign(abs(c) ** (1.0 / sq), c)
		y = math.copysign(abs(s) ** (1.0 / sq), s)
		out.append((cx + x * w / 2, cy + y * h / 2))
	return out


def resample(poly, n):
	"""The same closed polygon with n points spaced evenly along it (so lofts can bridge any two)."""
	P = [Vector(p) for p in poly]
	segs = [(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
	total = sum((b - a).length for a, b in segs)
	out = []
	for k in range(n):
		d = total * k / n
		for a, b in segs:
			L = (b - a).length
			if d <= L or (a, b) == segs[-1]:
				t = 0.0 if L < 1e-9 else min(d / L, 1.0)
				q = a.lerp(b, t)
				out.append((q.x, q.y))
				break
			d -= L
	return out


# ---------------------------------------------------------------- 3D parts

class K(bm.Mesh):
	"""bm.Mesh with the shapes guns need."""

	def slab(self, prof, width, x=0.0, m=None):
		"""A profile of (y, z) points extruded along X, `width` wide, centred on x."""
		m = m or Matrix()
		L = [self.bm.verts.new(m @ Vector((x - width / 2, y, z))) for y, z in prof]
		R = [self.bm.verts.new(m @ Vector((x + width / 2, y, z))) for y, z in prof]
		self.bm.faces.new(L)
		self.bm.faces.new(list(reversed(R)))
		n = len(prof)
		for i in range(n):
			j = (i + 1) % n
			self.bm.faces.new((L[i], L[j], R[j], R[i]))
		return self

	def loft(self, rings, cap=True, closed=True):
		"""Bridges rings of 3D points (same count, same winding); closed=False leaves the rings open strips."""
		R = [[self.bm.verts.new(Vector(p)) for p in ring] for ring in rings]
		n = len(rings[0])
		for a, b in zip(R, R[1:]):
			for k in range(n if closed else n - 1):
				k2 = (k + 1) % n
				self.bm.faces.new((a[k], a[k2], b[k2], b[k]))
		if cap and closed:
			self.bm.faces.new(list(reversed(R[0])))
			self.bm.faces.new(R[-1])
		return self

	def loft_y(self, sections, n=None, m=None, cap=True):
		"""sections: (y, x_centre, z_centre, profile of (x, z)) along +Y. Profiles are resampled to n points."""
		m = m or Matrix()
		n = n or max(len(s[3]) for s in sections)
		rings = []
		for y, xc, zc, prof in sections:
			pr = resample(prof, n) if len(prof) != n else prof
			rings.append([m @ Vector((xc + px, y, zc + pz)) for px, pz in pr])
		return self.loft(rings, cap)

	def sweep(self, path, prof, up=(0, 0, 1), n=None, scales=None, cap=True):
		"""A profile of (x, z) points carried along a 3D path, kept square to it; scales: one per path point."""
		path = [Vector(p) for p in path]
		n = n or len(prof)
		pr = resample(prof, n) if len(prof) != n else prof
		rings = []
		upv = Vector(up)
		for i, p in enumerate(path):
			d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
			x = d.cross(upv).normalized()
			z = x.cross(d).normalized()
			s = scales[i] if scales else 1.0
			sx, sz = (s, s) if not isinstance(s, (tuple, list)) else s
			rings.append([p + x * px * sx + z * pz * sz for px, pz in pr])
		return self.loft(rings, cap)

	def lathe(self, prof, loc=(0, 0, 0), rot=(0, 0, 0), segs=24, spin=0.0, m=None):
		"""Revolves a profile of (y, r) points about the Y axis, then places it (bm.T(loc, rot) or m)."""
		m = m or bm.T(loc, rot)
		rings = []
		for y, r in prof:
			rings.append([m @ Vector((r * math.cos(k / segs * math.tau + math.radians(spin)), y,
									  r * math.sin(k / segs * math.tau + math.radians(spin)))) for k in range(segs)])
		return self.loft(rings, True)

	def ring(self, prof, loc=(0, 0, 0), rot=(0, 0, 0), segs=24, m=None):
		"""Revolves a closed profile of (y, r) points about the Y axis: a ring, nut or eyecup with a hole."""
		m = m or bm.T(loc, rot)
		R = []
		for y, r in prof:
			R.append([self.bm.verts.new(m @ Vector((r * math.cos(k / segs * math.tau), y, r * math.sin(k / segs * math.tau)))) for k in range(segs)])
		n = len(R)
		for i in range(n):
			a, b = R[i], R[(i + 1) % n]
			for k in range(segs):
				k2 = (k + 1) % segs
				self.bm.faces.new((a[k], a[k2], b[k2], b[k]))
		return self

	def plate(self, prof, z0, z1, m=None):
		"""A profile of (x, y) points extruded along Z from z0 to z1 (seen from above)."""
		m = m or Matrix()
		B = [self.bm.verts.new(m @ Vector((x, y, z0))) for x, y in prof]
		Tp = [self.bm.verts.new(m @ Vector((x, y, z1))) for x, y in prof]
		self.bm.faces.new(list(reversed(B)))
		self.bm.faces.new(Tp)
		n = len(prof)
		for i in range(n):
			j = (i + 1) % n
			self.bm.faces.new((B[i], B[j], Tp[j], Tp[i]))
		return self

	def ylathe(self, prof, x=0.0, z=0.0, segs=24, spin=0.0):
		"""Lathe along the gun's Y axis through (x, z)."""
		return self.lathe(prof, (x, 0, z), (0, 0, 0), segs, spin)

	def pin(self, x, y, z, r, depth=0.004, side=1, segs=12):
		"""A pin or screw head seen on a side of the gun (side = 1 right, -1 left)."""
		self.cyl(r, depth, (x + side * depth / 2, y, z), (0, 90, 0), segs=segs)
		return self

	def picatinny(self, y0, y1, z, width=0.021, x=0.0, m=None, pitch=0.01):
		"""Accessory rail on top: a dovetail body and its square teeth, base at height z."""
		m = m or Matrix()
		L = y1 - y0
		w = width
		prof = [(-w * 0.32, 0.0), (w * 0.32, 0.0), (w * 0.32, 0.0015), (w / 2, 0.0035), (w / 2, 0.0062), (w * 0.4, 0.0072),
				(-w * 0.4, 0.0072), (-w / 2, 0.0062), (-w / 2, 0.0035), (-w * 0.32, 0.0015)]
		self.loft_y([(y0, x, z, prof), (y1, x, z, prof)], m=m)
		n = int(L / pitch)
		off = (L - n * pitch) / 2
		tooth = [(-w / 2, 0.0), (w / 2, 0.0), (w * 0.44, 0.003), (-w * 0.44, 0.003)]
		for i in range(n):
			yc = y0 + off + (i + 0.5) * pitch
			self.loft_y([(yc - pitch * 0.27, x, z + 0.0066, tooth), (yc + pitch * 0.27, x, z + 0.0066, tooth)], m=m)
		return self


def part(mesh, name, look, coll, parent, bevel=0.0, segs=2, smooth=True, angle=35.0):
	"""Builds a K into an object with the look material and a bevel (limited by angle)."""
	return mesh.build(name, look_mat(look), coll, parent, bevel, segs, smooth, angle)


def cutter_coll():
	c = bpy.data.collections.get(CUTTERS)
	if c is None:
		c = bpy.data.collections.new(CUTTERS)
		bpy.context.scene.collection.children.link(c)
	return c


def cut(obj, mesh, union=False):
	"""Cuts a K out of an object (exact boolean, after its bevel); union=True welds it on instead."""
	bmesh.ops.recalc_face_normals(mesh.bm, faces=mesh.bm.faces[:])
	me = bpy.data.meshes.new(obj.name + "_cut")
	mesh.bm.to_mesh(me)
	mesh.bm.free()
	if obj.active_material:
		me.materials.append(obj.active_material)
	for p in me.polygons:
		p.use_smooth = False
	co = bpy.data.objects.new(obj.name + "_cutter", me)
	cutter_coll().objects.link(co)
	co.hide_render = True
	co.display_type = "WIRE"
	md = obj.modifiers.new("Cut", "BOOLEAN")
	md.operation = "UNION" if union else "DIFFERENCE"
	md.solver = "EXACT"
	md.use_self = True
	md.object = co
	return obj


def realize(obj):
	"""Applies every modifier (bevel, cuts) and gives the result weighted normals."""
	wn = obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
	wn.keep_sharp = True
	wn.weight = 60
	dg = bpy.context.evaluated_depsgraph_get()
	me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
	old = obj.data
	obj.modifiers.clear()
	obj.data = me
	if old.users == 0:
		bpy.data.meshes.remove(old)
	return obj


def clear_cutters():
	c = bpy.data.collections.get(CUTTERS)
	if c is None:
		return
	for o in list(c.objects):
		me = o.data
		bpy.data.objects.remove(o, do_unlink=True)
		if me and me.users == 0:
			bpy.data.meshes.remove(me)


# ---------------------------------------------------------------- looks (materials)

def look(name, base, metal=0.0, rough=0.5, wear=None, wear_metal=1.0, wear_rough=0.3, wear_amount=0.0,
		 grain="matte", grain_scale=1.0, bump=0.15, dirt=0.6, rough_var=0.12, tone_var=0.12, bake=True,
		 emit=None, strength=1.0, edge_r=0.0012, wear_range=(0.42, 0.62)):
	"""Registers a look and returns its material (Principled preview colours until the bake)."""
	LOOKS[name] = {"base": base, "metal": metal, "rough": rough, "wear": wear or base, "wear_metal": wear_metal,
				   "wear_rough": wear_rough, "wear_amount": wear_amount, "grain": grain, "grain_scale": grain_scale,
				   "bump": bump, "dirt": dirt, "rough_var": rough_var, "tone_var": tone_var, "bake": bake,
				   "emit": emit, "strength": strength, "edge_r": edge_r, "wear_range": wear_range}
	return bm.gmat(name, base, metal, rough, emit, strength)


def look_mat(name):
	return bpy.data.materials[name]


def _n(nt, kind, x=0, y=0, **inputs):
	node = nt.nodes.new(kind)
	node.location = (x, y)
	for k, v in inputs.items():
		node.inputs[k].default_value = v
	return node


def _math(nt, op, a, b=None, clamp=False):
	node = nt.nodes.new("ShaderNodeMath")
	node.operation = op
	node.use_clamp = clamp
	for i, v in enumerate((a, b)):
		if v is None:
			continue
		if isinstance(v, (int, float)):
			node.inputs[i].default_value = v
		else:
			nt.links.new(v, node.inputs[i])
	return node.outputs[0]


def _sock(coll, ident):
	for s in coll:
		if s.identifier == ident:
			return s
	raise KeyError(ident)


def _mix(nt, fac, a, b):
	"""Colour mix a -> b by fac (sockets or values)."""
	node = nt.nodes.new("ShaderNodeMix")
	node.data_type = "RGBA"
	node.blend_type = "MIX"
	ins = node.inputs
	for sock, v in ((_sock(ins, "Factor_Float"), fac), (_sock(ins, "A_Color"), a), (_sock(ins, "B_Color"), b)):
		if isinstance(v, (int, float)):
			sock.default_value = v
		elif isinstance(v, tuple):
			sock.default_value = (v[0], v[1], v[2], 1.0)
		else:
			nt.links.new(v, sock)
	return _sock(node.outputs, "Result_Color")


def _mulcol(nt, col, fac):
	node = nt.nodes.new("ShaderNodeMix")
	node.data_type = "RGBA"
	node.blend_type = "MULTIPLY"
	_sock(node.inputs, "Factor_Float").default_value = 1.0
	nt.links.new(col, _sock(node.inputs, "A_Color"))
	b = _sock(node.inputs, "B_Color")
	if isinstance(fac, (int, float)):
		b.default_value = (fac, fac, fac, 1.0)
	else:
		nt.links.new(fac, b)
	return _sock(node.outputs, "Result_Color")


def _lerp(nt, a, b, t):
	"""a + (b - a) * t for floats (a, b values; t socket)."""
	return _math(nt, "ADD", _math(nt, "MULTIPLY", t, b - a), a)


def _bake_tree(mat, L, pass_name, image):
	"""Rewrites a look's material as the shader for one bake pass, its target image the active node."""
	nt = mat.node_tree
	nt.nodes.clear()
	out = _n(nt, "ShaderNodeOutputMaterial", 1200, 0)
	tc = _n(nt, "ShaderNodeTexCoord", -1400, 0)
	gs = L["grain_scale"]
	# Fine grain, a broader breakup for the wear, and the pattern of the grain itself.
	fine = _n(nt, "ShaderNodeTexNoise", -1100, 300, Scale=900.0 * gs, Detail=4.0, Roughness=0.6)
	nt.links.new(tc.outputs["Object"], fine.inputs["Vector"])
	broad = _n(nt, "ShaderNodeTexNoise", -1100, 0, Scale=60.0, Detail=6.0, Roughness=0.65)
	nt.links.new(tc.outputs["Object"], broad.inputs["Vector"])
	g = L["grain"]
	tone = fine.outputs["Fac"]
	height = fine.outputs["Fac"]
	if g == "stipple":
		vor = _n(nt, "ShaderNodeTexVoronoi", -1100, -300, Scale=1400.0 * gs)
		vor.feature = "F1"
		nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
		height = _math(nt, "POWER", vor.outputs["Distance"], 0.6)
	elif g == "checkered":
		mapping = _n(nt, "ShaderNodeMapping", -1260, -300)
		mapping.inputs["Rotation"].default_value = (math.radians(42), math.radians(18), 0.0)
		nt.links.new(tc.outputs["Object"], mapping.inputs["Vector"])
		waves = []
		for i, axis in enumerate(("Y", "Z")):
			wave = _n(nt, "ShaderNodeTexWave", -1050, -300 - 160 * i, Scale=150.0 * gs)
			wave.bands_direction = axis
			nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
			waves.append(wave.outputs["Fac"])
		height = _math(nt, "MINIMUM", *waves)
		tone = _lerp(nt, 0.18, 0.84, height)
	elif g == "wood":
		mp = _n(nt, "ShaderNodeMapping", -1250, -300)
		mp.inputs["Scale"].default_value = (14.0 * gs, 1.2 * gs, 14.0 * gs)
		nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
		dist = _n(nt, "ShaderNodeTexNoise", -1100, -500, Scale=4.0, Detail=3.0)
		nt.links.new(mp.outputs["Vector"], dist.inputs["Vector"])
		wave = _n(nt, "ShaderNodeTexWave", -950, -300, Scale=6.0, Distortion=6.0, Detail=4.0)
		wave.wave_type = "RINGS"
		wave.rings_direction = "Y"
		vadd = nt.nodes.new("ShaderNodeVectorMath")
		vadd.operation = "ADD"
		nt.links.new(mp.outputs["Vector"], vadd.inputs[0])
		nt.links.new(dist.outputs["Color"], vadd.inputs[1])
		nt.links.new(vadd.outputs[0], wave.inputs["Vector"])
		tone = wave.outputs["Fac"]
		height = wave.outputs["Fac"]
	elif g == "brushed":
		mp = _n(nt, "ShaderNodeMapping", -1250, -300)
		mp.inputs["Scale"].default_value = (2500.0 * gs, 20.0 * gs, 2500.0 * gs)
		nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
		br = _n(nt, "ShaderNodeTexNoise", -1100, -300, Scale=1.0, Detail=2.0)
		nt.links.new(mp.outputs["Vector"], br.inputs["Vector"])
		tone = br.outputs["Fac"]
		height = br.outputs["Fac"]
	elif g == "cast":
		cast = _n(nt, "ShaderNodeTexNoise", -1100, -300, Scale=260.0 * gs, Detail=8.0, Roughness=0.7)
		nt.links.new(tc.outputs["Object"], cast.inputs["Vector"])
		height = cast.outputs["Fac"]
	elif g == "cloth":
		weft = _n(nt, "ShaderNodeTexWave", -1100, -300, Scale=125.0 * gs, Distortion=0.25)
		warp = _n(nt, "ShaderNodeTexWave", -1100, -500, Scale=125.0 * gs, Distortion=0.25)
		weft.bands_direction = "Z"
		warp.bands_direction = "X"
		for thread in (weft, warp):
			nt.links.new(tc.outputs["Object"], thread.inputs["Vector"])
		height = _math(nt, "MULTIPLY", weft.outputs["Fac"], warp.outputs["Fac"])
		tone = _lerp(nt, 0.2, 0.65, height)
	# Edges: how far the rounded (Bevel node) normal leans from the surface normal.
	bev = _n(nt, "ShaderNodeBevel", -1100, -700)
	bev.samples = 8
	bev.inputs["Radius"].default_value = L["edge_r"]
	geo = _n(nt, "ShaderNodeNewGeometry", -1100, -900)
	dot = nt.nodes.new("ShaderNodeVectorMath")
	dot.operation = "DOT_PRODUCT"
	nt.links.new(bev.outputs["Normal"], dot.inputs[0])
	nt.links.new(geo.outputs["Normal"], dot.inputs[1])
	edge = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", 1.0, dot.outputs["Value"]), 9.0, clamp=True)
	# Occlusion: open space around (ao) and tight creases (cavity).
	ao = _n(nt, "ShaderNodeAmbientOcclusion", -1100, -1100, Distance=0.03)
	ao.samples = 16
	cav = _n(nt, "ShaderNodeAmbientOcclusion", -1100, -1300, Distance=0.004)
	cav.samples = 16
	crease = _math(nt, "SUBTRACT", 1.0, cav.outputs["AO"])
	# Wear where the edges are, broken up by the broad noise.
	wv = _math(nt, "ADD", _math(nt, "MULTIPLY", edge, L["wear_amount"]), _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", broad.outputs["Fac"], 0.5), 0.7))
	wear = _n(nt, "ShaderNodeMapRange", -500, 200)
	wear.interpolation_type = "SMOOTHSTEP"
	wear.inputs["From Min"].default_value, wear.inputs["From Max"].default_value = L["wear_range"]
	nt.links.new(wv, wear.inputs["Value"])
	wear = wear.outputs["Result"]
	if L["wear_amount"] <= 0:
		wear = _math(nt, "MULTIPLY", broad.outputs["Fac"], 0.0)
	dirt = _math(nt, "MULTIPLY", crease, L["dirt"], clamp=True)
	if pass_name == "albedo":
		col = _mix(nt, wear, tuple(L["base"]), tuple(L["wear"]))
		tv = L["tone_var"]
		col = _mulcol(nt, col, _math(nt, "ADD", _math(nt, "MULTIPLY", tone, 2 * tv), 1.0 - tv))
		soil = (0.012, 0.012, 0.012) if mat.name in bm.TEAM_TINTS or mat.name == "Tint_Suit" else (0.012, 0.011, 0.01)
		col = _mix(nt, _math(nt, "MULTIPLY", dirt, 0.75), col, soil)
		aom = _math(nt, "ADD", _math(nt, "MULTIPLY", ao.outputs["AO"], 0.55), 0.45)
		col = _mulcol(nt, col, aom)
		em = _n(nt, "ShaderNodeEmission", 1000, 0, Strength=1.0)
		nt.links.new(col, em.inputs["Color"])
		nt.links.new(em.outputs[0], out.inputs["Surface"])
	elif pass_name == "orm":
		r = _lerp(nt, L["rough"], L["wear_rough"], wear)
		r = _math(nt, "ADD", r, _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", tone, 0.5), L["rough_var"] * 2))
		r = _math(nt, "ADD", r, _math(nt, "MULTIPLY", dirt, 0.25), clamp=True)
		mt = _lerp(nt, L["metal"], L["wear_metal"], wear)
		comb = _n(nt, "ShaderNodeCombineColor", 800, 0, Red=1.0)
		nt.links.new(r, comb.inputs["Green"])
		nt.links.new(mt, comb.inputs["Blue"])
		em = _n(nt, "ShaderNodeEmission", 1000, 0, Strength=1.0)
		nt.links.new(comb.outputs[0], em.inputs["Color"])
		nt.links.new(em.outputs[0], out.inputs["Surface"])
	else:
		bump = _n(nt, "ShaderNodeBump", 600, -400, Strength=L["bump"], Distance=0.0004)
		nt.links.new(height, bump.inputs["Height"])
		nt.links.new(bev.outputs["Normal"], bump.inputs["Normal"])
		bsdf = _n(nt, "ShaderNodeBsdfPrincipled", 900, 0)
		nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
		nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
	tex = _n(nt, "ShaderNodeTexImage", 1200, 400)
	tex.image = image
	nt.nodes.active = tex
	tex.select = True


def baked_material(name, alb, orm, nrm):
	m = bpy.data.materials.new(name)
	nt = m.node_tree
	nt.nodes.clear()
	out = _n(nt, "ShaderNodeOutputMaterial", 600, 0)
	b = _n(nt, "ShaderNodeBsdfPrincipled", 300, 0)
	nt.links.new(b.outputs[0], out.inputs["Surface"])
	ta = _n(nt, "ShaderNodeTexImage", -300, 300)
	ta.image = alb
	nt.links.new(ta.outputs["Color"], b.inputs["Base Color"])
	to = _n(nt, "ShaderNodeTexImage", -300, 0)
	to.image = orm
	sep = _n(nt, "ShaderNodeSeparateColor", 0, 0)
	nt.links.new(to.outputs["Color"], sep.inputs[0])
	nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])
	nt.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
	tn = _n(nt, "ShaderNodeTexImage", -300, -300)
	tn.image = nrm
	nm = _n(nt, "ShaderNodeNormalMap", 0, -300)
	nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
	nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
	m.diffuse_color = (0.2, 0.2, 0.2, 1)
	return m


def export_tangents(objects):
	"""Prepare UV meshes for MikkTSpace, which accepts only triangles and quads."""
	modifiers = []
	for obj in objects:
		if obj.type != "MESH" or not obj.data.uv_layers:
			continue
		modifier = obj.modifiers.new("Export tangents", "TRIANGULATE")
		modifier.min_vertices = 5
		modifier.keep_custom_normals = True
		modifiers.append((obj, modifier))
	return modifiers


# ---------------------------------------------------------------- bake

def use_gpu(scn):
	scn.render.engine = "CYCLES"
	prefs = bpy.context.preferences.addons["cycles"].preferences
	for kind in ("OPTIX", "CUDA"):
		try:
			prefs.compute_device_type = kind
			prefs.get_devices()
			devs = [d for d in prefs.devices if d.type == kind]
			if devs:
				for d in prefs.devices:
					d.use = d.type == kind
				scn.cycles.device = "GPU"
				return kind
		except Exception:
			pass
	scn.cycles.device = "CPU"
	return "CPU"


def _select_only(objs):
	vl = bpy.context.view_layer
	for o in vl.objects:
		o.select_set(False)
	for o in objs:
		o.select_set(True)
	vl.objects.active = objs[0]


def _join(objs):
	if len(objs) < 2:
		return objs[0]
	_select_only(objs)
	with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs, selected_editable_objects=objs):
		bpy.ops.object.join()
	return objs[0]


def _atlas_proxy(collection, objects):
	"""Bake all source parts at once and retain each original loop for UV transfer."""
	copies = []
	first = 0
	for obj in objects:
		mesh = obj.data.copy()
		if not mesh.uv_layers:
			mesh.uv_layers.new(name="UVMap")
		ids = mesh.attributes.new("AtlasCorner", "INT", "CORNER")
		last = first + len(mesh.loops)
		ids.data.foreach_set("value", array("i", range(first, last)))
		first = last
		proxy = bpy.data.objects.new(obj.name + "_Atlas", mesh)
		collection.objects.link(proxy)
		proxy.matrix_world = obj.matrix_world
		copies.append(proxy)
	proxy = _join(copies)
	return proxy


def _transfer_atlas_uv(proxy, objects):
	mesh = proxy.data
	count = len(mesh.loops)
	ids = array("i", [0]) * count
	mesh.attributes["AtlasCorner"].data.foreach_get("value", ids)
	coords = array("f", [0.0]) * (count * 2)
	mesh.uv_layers.active.uv.foreach_get("vector", coords)
	ordered = coords[:]
	for loop, original in enumerate(ids):
		ordered[original * 2: original * 2 + 2] = coords[loop * 2: loop * 2 + 2]
	offset = 0
	for obj in objects:
		n = len(obj.data.loops) * 2
		obj.data.uv_layers.active.uv.foreach_set("vector", ordered[offset:offset + n])
		offset += n


def bake_gun(c, root, size=2048, tex_dir=None, *, preserve_objects=False, samples=48):
	"""Realize, unwrap and bake one collection. Guns join meshes within each moving part."""
	scn = bpy.context.scene
	use_gpu(scn)
	meshes = [o for o in c.all_objects if o.type == "MESH"]
	for o in meshes:
		realize(o)
	clear_cutters()
	baked = [o for o in meshes if o.active_material and LOOKS.get(o.active_material.name, {}).get("bake", False)]
	if not baked:
		return [], None
	groups = {}
	for o in baked:
		key = o.name if preserve_objects else (o.parent.name if o.parent else "")
		groups.setdefault(key, []).append(o)
	objs = []
	for key, os_ in groups.items():
		for o in os_:
			while o.data.uv_layers:
				o.data.uv_layers.remove(o.data.uv_layers[0])
			o.data.uv_layers.new(name="UVMap")
		j = _join(os_)
		if not preserve_objects:
			j.name = (key.split("_")[0] if key != root.name else "Body") + "_" + c.name
		objs.append(j)
	proxy = _atlas_proxy(c, objs) if preserve_objects and len(objs) > 1 else None
	targets = [proxy] if proxy else objs
	# Others hidden from the rays while this gun bakes.
	hidden = []
	for o in scn.objects:
		if o.users_collection and (c not in o.users_collection or (proxy and o in objs)) and not o.hide_render:
			o.hide_render = True
			hidden.append(o)
	_select_only(targets)
	bpy.ops.object.mode_set(mode="EDIT")
	bpy.ops.mesh.select_all(action="SELECT")
	bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.002, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
	try:
		bpy.ops.uv.select_all(action="SELECT")
		bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
	except RuntimeError as e:
		print("PACK SKIPPED", e)
	bpy.ops.object.mode_set(mode="OBJECT")
	scn.cycles.samples = samples
	scn.cycles.use_denoising = False
	scn.render.bake.margin = 8
	scn.render.bake.use_clear = True
	imgs = {}
	mats = sorted({ms.material for o in targets for ms in o.material_slots if ms.material}, key=lambda m: m.name)
	for pass_name, colorspace in (("albedo", "sRGB"), ("orm", "Non-Color"), ("normal", "Non-Color")):
		img = bpy.data.images.new("%s_%s" % (c.name, pass_name), size, size, alpha=False)
		img.colorspace_settings.name = colorspace
		if pass_name == "normal":
			img.generated_color = (0.5, 0.5, 1.0, 1.0)
		for m in mats:
			_bake_tree(m, LOOKS[m.name], pass_name, img)
		_select_only(targets)
		if pass_name == "normal":
			bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=8, use_clear=True)
		else:
			bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
		if tex_dir:
			os.makedirs(tex_dir, exist_ok=True)
			img.filepath_raw = os.path.join(tex_dir, img.name + ".png")
			img.file_format = "PNG"
			img.save()
		imgs[pass_name] = img
	if proxy:
		_transfer_atlas_uv(proxy, objs)
		mesh = proxy.data
		bpy.data.objects.remove(proxy, do_unlink=True)
		bpy.data.meshes.remove(mesh)
	final = baked_material(c.name.replace("w_", "W_Gun_") + ("_Baked" if preserve_objects else ""),
						   imgs["albedo"], imgs["orm"], imgs["normal"])
	tints = {}
	for o in objs:
		if preserve_objects:
			for slot in o.material_slots:
				name = slot.material.name
				if not name.startswith("Tint_"):
					slot.material = final
					continue
				if name not in tints:
					tint = final.copy()
					tint.name = f"{name}_{c.name}"
					tint["breche_export_name"] = name
					tints[name] = tint
				slot.material = tints[name]
		else:
			o.data.materials.clear()
			o.data.materials.append(final)
	for m in mats:
		# Back to a plain preview so the next gun can bake with it again.
		L = LOOKS[m.name]
		bm.gmat(m.name, L["base"], L["metal"], L["rough"], L["emit"], L["strength"])
	for o in hidden:
		o.hide_render = False
	return objs, final
