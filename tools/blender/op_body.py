"""Operator body (combat suit and balaclava, male and female builds) and the gear worn over it,
skinned to the skeleton of op_rig.py. The body is modelled with metaballs, then decimated."""
import math
import os
from array import array
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
import build_models as bmod
from build_models import Mesh, G, gmat
from op_rig import V, frame_from

MB_FACTOR = 0.67  # visible radius of a lone metaball / its radius (stiffness 2, threshold 0.6)


class Blobs:
	def __init__(self, name):
		self.mb = bpy.data.metaballs.new(name)
		self.mb.resolution = 0.011
		self.mb.render_resolution = 0.011
		self.mb.threshold = 0.6
		self.obj = bpy.data.objects.new(name, self.mb)
		bpy.context.scene.collection.objects.link(self.obj)

	def ball(self, c, r):
		e = self.mb.elements.new(type="BALL")
		e.co = Vector(c)
		e.radius = r / MB_FACTOR
		e.stiffness = 2.0
		return e

	def ellipsoid(self, c, rx, ry, rz, rot=None):
		r = max(rx, ry, rz)
		e = self.mb.elements.new(type="ELLIPSOID")
		e.co = Vector(c)
		e.radius = r / MB_FACTOR
		e.size_x, e.size_y, e.size_z = rx / r, ry / r, rz / r
		e.stiffness = 2.0
		if rot is not None:
			e.rotation = rot
		return e

	def limb(self, a, ra, b, rb, n=None):
		a, b = Vector(a), Vector(b)
		length = (b - a).length
		n = n or max(3, int(length / (min(ra, rb) * 0.7)) + 1)
		for i in range(n):
			u = i / (n - 1)
			self.ball(a.lerp(b, u), ra + (rb - ra) * u)

	def to_mesh(self, name, ratio):
		bpy.context.view_layer.update()
		dg = bpy.context.evaluated_depsgraph_get()
		me = bpy.data.meshes.new_from_object(self.obj.evaluated_get(dg))
		me.name = name
		obj = bpy.data.objects.new(name, me)
		bpy.context.scene.collection.objects.link(obj)
		rm = obj.modifiers.new("Remesh", "REMESH")
		rm.mode = "VOXEL"
		rm.voxel_size = 0.009
		rm.use_smooth_shade = True
		md = obj.modifiers.new("Decimate", "DECIMATE")
		md.ratio = ratio
		bpy.context.view_layer.update()
		dg = bpy.context.evaluated_depsgraph_get()
		me2 = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
		obj.modifiers.clear()
		me2.validate(clean_customdata=False)
		obj.data = me2
		bpy.data.meshes.remove(me)
		me2.name = name
		for p in me2.polygons:
			p.use_smooth = True
		bpy.data.objects.remove(self.obj, do_unlink=True)
		return obj


def body_blobs(name, female):
	"""Shapes of the body in the rest pose (A-pose), operator facing +Y."""
	b = Blobs(name)
	w = 0.9 if female else 1.0  # shoulder and chest width
	h = 1.06 if female else 1.0  # hips
	m = 0.9 if female else 1.0  # limbs
	# Pelvis, belly, chest, back.
	b.ellipsoid((0, -0.005, 0.93), 0.155 * h, 0.11, 0.12)
	for s in (-1, 1):
		b.ball((s * 0.068 * h, -0.055, 0.885), 0.083 * h)
	b.ellipsoid((0, 0.005, 1.07), 0.135 * (w + h) / 2, 0.1, 0.1)
	b.ellipsoid((0, 0.0, 1.25), 0.155 * w, 0.11, 0.13)
	b.ellipsoid((0, 0.005, 1.33), 0.16 * w, 0.1, 0.09)
	for s in (-1, 1):
		if female:
			b.ball((s * 0.06, 0.075, 1.29), 0.06)
		else:
			b.ellipsoid((s * 0.068, 0.055, 1.31), 0.075, 0.06, 0.06)
		b.ellipsoid((s * 0.085 * w, -0.06, 1.3), 0.07, 0.05, 0.1)
	b.ellipsoid((0, -0.025, 1.39), 0.15 * w, 0.075, 0.06)
	# Neck and head (balaclava).
	b.limb((0, -0.005, 1.4), 0.074 * m, (0, 0.008, 1.53), 0.064 * m)
	b.ellipsoid((0, 0.012, 1.64), 0.088 * m, 0.1, 0.107)
	b.ellipsoid((0, 0.045, 1.58), 0.068 * m, 0.068, 0.05)
	b.ellipsoid((0, 0.02, 1.6), 0.08 * m, 0.08, 0.06)
	b.ball((0, 0.103, 1.628), 0.016)
	b.ball((0, -0.035, 1.66), 0.075 * m)
	for s in (-1, 1):
		b.ellipsoid((s * 0.082 * m, 0.0, 1.635), 0.014, 0.025, 0.03)
		# Shoulders and arms (A-pose, matching op_rig).
		sh = V(s * 0.165 * w, -0.015, 1.405)
		el = V(s * 0.374, 0.008, 1.205)
		wr = V(s * 0.546, 0.06, 1.017)
		b.ball(V(s * 0.185 * w, -0.012, 1.385), 0.068 * m)
		b.limb(sh, 0.058 * m, el, 0.043 * m)
		b.limb(el, 0.045 * m, wr, 0.031 * m)
		b.ball(el.lerp(wr, 0.25) + V(0, 0.0, 0.0), 0.05 * m)
		b.limb(wr, 0.031 * m, wr + (wr - el).normalized() * 0.05, 0.03 * m, 3)
		# Legs.
		hip = V(s * 0.09, 0.0, 0.9)
		knee = V(s * 0.095, 0.015, 0.5)
		ankle = V(s * 0.095, -0.01, 0.1)
		b.limb(hip, 0.092 * h, knee, 0.058 * m)
		b.ball(hip.lerp(knee, 0.3) + V(s * 0.01, 0.01, 0), 0.085 * h)
		b.limb(knee, 0.055 * m, ankle, 0.038 * m)
		b.ball(V(s * 0.095, -0.025, 0.37), 0.058 * m)
		b.limb(ankle, 0.04 * m, V(s * 0.095, 0.115, 0.04), 0.034 * m, 4)
		b.limb(V(s * 0.095, 0.115, 0.04), 0.034 * m, V(s * 0.095, 0.18, 0.035), 0.028 * m, 3)
		b.ball(V(s * 0.095, -0.03, 0.05), 0.03 * m)
	return b


# ---------------------------------------------------------------- gear

def glove(c, root, side):
	"""A gloved hand closed on a grip, in the hand bone's frame (Y toward the knuckles, Z the palm side)."""
	g = G
	sx = 1.0 if side == "r" else -1.0
	Mesh().box((0.082, 0.095, 0.038), (0, 0.045, 0.0)).build("Palm", g["glove"], c, root, 0.014, 2)
	fingers = Mesh()
	for i in range(4):
		x = sx * (0.03 - i * 0.02) if side == "r" else sx * (0.03 - i * 0.02)
		ln = (0.9, 1.0, 0.96, 0.82)[i]
		fingers.torus(0.024 * ln, 0.0095, (x, 0.092, 0.022), (0, 90, 0), 12, 8, arc=0.7)
	fingers.build("Fingers", g["glove"], c, root)
	knuckles = Mesh()
	for i in range(4):
		knuckles.sphere(0.0105, (sx*(0.03-i*0.02), 0.087-i*0.0016, -0.022), 10, (0.91, 1.24, 0.77))
	knuckles.build("Knuckles", g["polymer"], c, root)
	thumb = Mesh().tube([(sx * 0.04, 0.02, 0.0), (sx * 0.05, 0.06, 0.02), (sx * 0.03, 0.085, 0.04)], 0.012, 8)
	thumb.build("Thumb", g["glove"], c, root)
	Mesh().cyl(0.042, 0.06, (0, -0.012, 0.0), (90, 0, 0), segs=16).build("Cuff", g["glove"], c, root, 0.004, 1)
	Mesh().box((0.05, 0.03, 0.006), (0, 0.035, -0.021)).build("BackPad", g["main"], c, root, 0.003, 1)


def belt(c, root):
	g = G
	Mesh().torus(0.15, 0.018, (0, 0, 0), seg=40, ring=6, sq=2.2, scale=(1.08, 0.8, 1)).build("Belt", g["webbing"], c, root)
	Mesh().box((0.055, 0.014, 0.04), (0, 0.128, 0)).build("Buckle", g["plastic"], c, root, 0.003, 1)
	Mesh().box((0.035, 0.006, 0.019), (0, 0.137, 0)).build("Latch", g["gunmetal2"], c, root, 0.003, 2)


def collar(c, root):
	Mesh().torus(0.066, 0.012, (0, 0, 0), seg=28, ring=6, sq=1.8, scale=(1, 1.05, 1)).build("Collar", G["main"], c, root)


def thigh_pocket(c, root):
	g = G
	for y in (-0.044, 0.044):
		Mesh().box((0.006, 0.011, 0.09), (-0.015, y, -0.009)).build("PocketWelt", g["webbing"], c, root, 0.002, 1)
	Mesh().box((0.03, 0.12, 0.14), (0, 0, 0)).build("Pocket", g["main"], c, root, 0.008, 2)
	Mesh().box((0.034, 0.124, 0.03), (0.001, 0, 0.058)).build("PocketFlap", g["main"], c, root, 0.005, 1)


def elbow_pad(c, root):
	"""Pad seen along its Z axis (normal), long along Y (the arm)."""
	Mesh().sphere(0.04, (0, 0, 0), 14, (1, 1.15, 0.5)).build("ElbowPad", G["polymer"], c, root)
	for y in (-0.018, 0.018):
		Mesh().tube([(-0.027, y, 0.01), (0, y, 0.020), (0.027, y, 0.01)], 0.0025, 6).build("PadRib", G["rubber"], c, root)


def holster(c, root):
	g = G
	Mesh().tube([(0.020, -0.032, 0.065), (0.022, -0.032, -0.047), (0.022, -0.020, -0.069),
				 (0.021, 0.020, -0.069)], 0.003, 6).build("ShellRim", g["rubber"], c, root)
	Mesh().box((0.04, 0.09, 0.17), (0, 0, 0)).build("Holster", g["polymer"], c, root, 0.008, 2)
	Mesh().box((0.03, 0.035, 0.07), (0, 0.03, 0.11), (20, 0, 0)).build("PistolGrip", g["gunmetal"], c, root, 0.006, 1)
	Mesh().box((0.06, 0.004, 0.25), (-0.022, 0, 0.0)).build("LegStrap", g["webbing"], c, root)


def shoulder_patch(c, root):
	Mesh().tube([(0.002, -0.019, 0.019), (0.002, 0.019, 0.019), (0.002, 0.019, -0.014),
				 (0.002, 0, -0.022), (0.002, -0.019, -0.014), (0.002, -0.019, 0.019)], 0.002, 6).build("PatchEdge", G["webbing"], c, root)
	Mesh().box((0.004, 0.045, 0.05), (0, 0, 0)).build("Patch", G["accent"], c, root, 0.002, 1)


# Each piece: (builder, armature-space frame, weights: one bone (rigid) or a tuple of bones taken from the body).
def gear_pieces(arm):
	rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
	pieces = [
		(bmod.helmet, Matrix.Translation((0, 0.006, 1.676)), "head"),
		(bmod.vest, Matrix.Translation((0, 0.0, 1.25)), ("spine", "chest", "shoulder_l", "shoulder_r")),
		(bmod.backpack, Matrix.Translation((0, -0.215, 1.22)), "chest"),
		(belt, Matrix.Translation((0, 0.0, 0.985)), ("hips", "spine")),
		(collar, Matrix.Translation((0, -0.005, 1.44)), ("chest", "neck")),
	]
	for s, side in ((1, "r"), (-1, "l")):
		pieces.append((bmod.pouch, Matrix.Translation((s * 0.185, 0.03, 0.955)) @ Matrix.Rotation(math.radians(-s * 70), 4, "Z"), "hips"))
		pieces.append((bmod.kneepad, Matrix.Translation((s * 0.095, 0.085, 0.49)), ("thigh_" + side, "shin_" + side)))
		pieces.append((bmod.boot, Matrix.Translation((s * 0.095, 0.074, 0.06)), ("shin_" + side, "foot_" + side, "toe_" + side)))
		pieces.append((lambda c, r, sd=side: glove(c, r, sd), rest["hand_" + side], "hand_" + side))
		up = rest["upper_arm_" + side]
		elbow = rest["forearm_" + side].translation
		pieces.append((elbow_pad, frame_from(up.col[1].xyz, V(0, -1, 0), elbow + V(0, -0.035, 0.0)), ("upper_arm_" + side, "forearm_" + side)))
	pieces.append((thigh_pocket, Matrix.Translation((-0.178, 0.005, 0.72)) @ Matrix.Rotation(math.radians(-10), 4, "Y"), ("thigh_l",)))
	pieces.append((holster, Matrix.Translation((0.176, 0.0, 0.66)) @ Matrix.Rotation(math.radians(8), 4, "Y"), "thigh_r"))
	# Armband on the left upper arm: ring axis along the arm, patch on the outer side.
	arm_l = rest["upper_arm_l"].col[1].xyz.normalized()
	out_l = V(0, 1, 0).cross(arm_l).normalized()
	mid_l = rest["upper_arm_l"].translation + arm_l * 0.11
	pieces.append((bmod.armband, frame_from(out_l, arm_l, mid_l), ("upper_arm_l", "shoulder_l")))
	# Team patch on the right upper arm.
	arm_r = rest["upper_arm_r"].col[1].xyz.normalized()
	out_r = arm_r.cross(V(0, 1, 0)).normalized()
	mid_r = rest["upper_arm_r"].translation + arm_r * 0.1 + out_r * 0.052
	pieces.append((shoulder_patch, axes_xz(out_r, -arm_r, mid_r), ("upper_arm_r", "shoulder_r")))
	return pieces


def axes_xz(x_axis, z_hint, origin):
	"""Frame with X along x_axis and Z as close as possible to z_hint."""
	x = x_axis.normalized()
	z = (z_hint - x * z_hint.dot(x)).normalized()
	y = z.cross(x)
	m = Matrix.Identity(4)
	m.col[0] = (x.x, x.y, x.z, 0.0)
	m.col[1] = (y.x, y.y, y.z, 0.0)
	m.col[2] = (z.x, z.y, z.z, 0.0)
	m.col[3] = (origin.x, origin.y, origin.z, 1.0)
	return m


def bake_piece(fn, matrix):
	"""Builds a gear piece and returns a list of (mesh in armature space)."""
	c = bpy.data.collections.new("tmp_gear")
	bpy.context.scene.collection.children.link(c)
	root = bpy.data.objects.new("tmp_root", None)
	c.objects.link(root)
	root.matrix_world = matrix
	fn(c, root)
	bpy.context.view_layer.update()
	dg = bpy.context.evaluated_depsgraph_get()
	out = []
	for o in list(c.objects):
		if o.type != "MESH":
			continue
		me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
		me.transform(o.matrix_world)
		out.append(me)
	for o in list(c.objects):
		bpy.data.objects.remove(o, do_unlink=True)
	bpy.data.collections.remove(c)
	return out


# ---------------------------------------------------------------- weights

def auto_weights(arm, obj):
	for o in bpy.context.scene.objects:
		o.select_set(False)
	obj.select_set(True)
	arm.select_set(True)
	bpy.context.view_layer.objects.active = arm
	bpy.ops.object.parent_set(type="ARMATURE_AUTO")
	obj.select_set(False)
	arm.select_set(False)
	missing = sum(1 for v in obj.data.vertices if len(v.groups) == 0)
	print("WEIGHTS", obj.name, len(obj.data.vertices), "verts,", missing, "without weights")


def body_sampler(body):
	me = body.data
	verts = [v.co.copy() for v in me.vertices]
	polys = [list(p.vertices) for p in me.polygons]
	tree = BVHTree.FromPolygons(verts, polys)
	names = [g.name for g in body.vertex_groups]
	weights = []
	for v in me.vertices:
		weights.append({names[g.group]: g.weight for g in v.groups})
	return tree, polys, verts, weights


def sample_weights(sampler, p):
	tree, polys, verts, weights = sampler
	loc, _n, idx, _d = tree.find_nearest(p)
	acc = {}
	tot = 0.0
	for vi in polys[idx]:
		k = 1.0 / max((verts[vi] - loc).length, 1e-4)
		tot += k
		for name, w in weights[vi].items():
			acc[name] = acc.get(name, 0.0) + w * k
	return {n: w / tot for n, w in acc.items() if w / tot > 0.01}


def build_gear(arm, body, mats):
	"""All gear in one skinned mesh, weights from the body or rigid on one bone."""
	sampler = body_sampler(body)
	me = bpy.data.meshes.new("Gear")
	obj = bpy.data.objects.new("Gear", me)
	bpy.context.scene.collection.objects.link(obj)
	bm = bmesh.new()
	dl = bm.verts.layers.deform.verify()
	slot = {}
	groups = {}
	for b in arm.data.bones:
		if b.use_deform:
			groups[b.name] = obj.vertex_groups.new(name=b.name).index
	for fn, matrix, policy in gear_pieces(arm):
		for pm in bake_piece(fn, matrix):
			n0 = len(bm.verts)
			f0 = len(bm.faces)
			bm.from_mesh(pm)
			bm.verts.ensure_lookup_table()
			bm.faces.ensure_lookup_table()
			for f in bm.faces[f0:]:
				m = pm.materials[f.material_index] if len(pm.materials) else None
				key = m.name if m else "none"
				if key not in slot:
					slot[key] = len(slot)
					me.materials.append(m)
				f.material_index = slot[key]
			for v in bm.verts[n0:]:
				d = v[dl]
				d.clear()
				if isinstance(policy, tuple):
					ws = {n: w for n, w in sample_weights(sampler, v.co).items() if n in policy}
					total = sum(ws.values())
					if total < 1e-4:
						ws = {policy[0]: 1.0}
						total = 1.0
					for name, w in ws.items():
						d[groups[name]] = w / total
				else:
					d[groups[policy]] = 1.0
			bpy.data.meshes.remove(pm)
	bmesh.ops.triangulate(bm, faces=[face for face in bm.faces if len(face.verts) > 4])
	bm.to_mesh(me)
	bm.free()
	obj.parent = arm
	md = obj.modifiers.new("Armature", "ARMATURE")
	md.object = arm
	print("GEAR", len(me.vertices), "verts", len(me.polygons), "faces", len(me.materials), "materials")
	return obj


# ---------------------------------------------------------------- build and export

def build(arm):
	bmod.make_materials()
	suit = gmat("Tint_Suit", (0.2, 0.2, 0.18), 0.0, 0.9)
	balaclava = gmat("G_Balaclava", (0.025, 0.025, 0.027), 0.0, 0.95)
	bodies = []
	for name, female in (("Body_M", False), ("Body_F", True)):
		blobs = body_blobs("MB" + name[-1], female)
		body = blobs.to_mesh(name, 0.16)
		body.data.materials.append(suit)
		body.data.materials.append(balaclava)
		for p in body.data.polygons:
			p.material_index = 1 if p.center.z > 1.47 else 0
		auto_weights(arm, body)
		tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
		print("BODY", name, tris, "tris")
		bodies.append(body)
	gear = build_gear(arm, bodies[0], None)
	return bodies, gear


def tailor(body):
	"""Shape fabric folds on the existing vertices after transfer of the rig weights."""
	mesh = body.data
	if mesh.get("breche_tailored"):
		return
	normals = [v.normal.copy() for v in mesh.vertices]
	for v, normal in zip(mesh.vertices, normals):
		x, y, z = v.co
		a = abs(x)
		pants = math.exp(-((a - .112) / .096) ** 4)
		knee = math.exp(-((z - .515 - .11 * y) / .077) ** 2)
		hip = math.exp(-((z - .805 + .23 * y) / .079) ** 2)
		arm = math.exp(-((a - .387) / .083) ** 2 - ((z - 1.194) / .150) ** 2)
		leg_folds = 0.0025 * math.sin(181 * z + 24 * y + 31 * a) * (knee + .60 * hip) * pants
		elbow_folds = 0.0026 * math.sin(143 * (z - .32 * a) + 32 * y) * arm
		outer_seam = .00135 * math.exp(-(y / .013) ** 2 - ((z - .64) / .23) ** 4)
		outer_seam *= max(0.0, min(1.0, (a - .107) / .056))
		v.co += normal * (leg_folds + elbow_folds + outer_seam)
	mesh.update()
	mesh["breche_tailored"] = True


def skin_signature(arm):
	"""Record bind matrices, polygons and vertex groups without inspecting positions."""
	bones = tuple((b.name, tuple(tuple(row) for row in b.matrix_local)) for b in arm.data.bones)
	meshes = []
	for obj in sorted(arm.children, key=lambda item: item.name):
		if obj.type == "MESH":
			meshes.append((obj.name, tuple(g.name for g in obj.vertex_groups),
						   tuple(tuple((g.group, g.weight) for g in v.groups) for v in obj.data.vertices),
						   tuple(tuple(p.vertices) for p in obj.data.polygons)))
	return bones, tuple(meshes)


def finish(arm, bodies, build_dir):
	"""Bake cloth at rest on proxies so the skinned mesh data stays linked to the armature."""
	import gunkit as gk

	before = skin_signature(arm)
	suit = gk.look("Tint_Suit", (.8, .8, .8), rough=.81, grain="cloth", grain_scale=.67,
				   bump=.26, dirt=.29, rough_var=.14, tone_var=.24, edge_r=.00075)
	mask = gk.look("G_Balaclava", (.029, .034, .032), rough=.79, grain="cloth", grain_scale=.93,
				   bump=.29, dirt=.19, rough_var=.12, tone_var=.22, edge_r=.00055)
	collection = bpy.data.collections.new("OperatorCloth")
	bpy.context.scene.collection.children.link(collection)
	copies = []
	for i, body in enumerate(bodies):
		tailor(body)
		proxy = bpy.data.objects.new(body.name + "_Bake", body.data.copy())
		collection.objects.link(proxy)
		proxy.location.x = i * 1.45
		proxy.data.materials[0] = suit
		proxy.data.materials[1] = mask
		copies.append(proxy)
	bpy.context.view_layer.update()
	gk.bake_gun(collection, None, 2048, os.path.join(build_dir, "operator_textures"), preserve_objects=True, samples=24)
	suit_baked, mask_baked = copies[0].data.materials[:]
	suit_baked.diffuse_color = (.122, .144, .108, 1)
	mask_baked.diffuse_color = (.029, .034, .032, 1)
	for body, proxy in zip(bodies, copies):
		assert len(body.data.loops) == len(proxy.data.loops), body.name
		coords = array("f", [0.0]) * (len(body.data.loops) * 2)
		proxy.data.uv_layers.active.uv.foreach_get("vector", coords)
		uv = body.data.uv_layers.get("UVMap") or body.data.uv_layers.new(name="UVMap")
		uv.uv.foreach_set("vector", coords)
		body.data.materials[0] = suit_baked
		body.data.materials[1] = mask_baked
		mesh = proxy.data
		bpy.data.objects.remove(proxy, do_unlink=True)
		bpy.data.meshes.remove(mesh)
	bpy.data.collections.remove(collection)
	for source, baked, name in ((suit, suit_baked, "Tint_Suit"), (mask, mask_baked, "G_Balaclava")):
		if source.users:
			source.name = name + "_Source"
		else:
			bpy.data.materials.remove(source)
		baked.name = name
	assert skin_signature(arm) == before, "Operator skinning or topology changed"
	print("SKIN VERIFIED", *(body.name for body in bodies), flush=True)


def finish_gear(gear, build_dir):
	"""Bake the assembled kit on a rest-space copy, retaining the original weights."""
	import gunkit as gk

	bmod.register_finishes()
	collection = bpy.data.collections.new("OperatorGear")
	bpy.context.scene.collection.children.link(collection)
	copy = bpy.data.objects.new("GearBake", gear.data.copy())
	collection.objects.link(copy)
	visor = G["visor"]
	for slot in copy.material_slots:
		if slot.material == visor:
			slot.material = G["polymer"]
	bpy.context.view_layer.update()
	gk.bake_gun(collection, None, 2048, os.path.join(build_dir, "operator_textures"), preserve_objects=True, samples=16)
	assert len(copy.data.loops) == len(gear.data.loops)
	coords = array("f", [0.0]) * (len(copy.data.loops) * 2)
	copy.data.uv_layers.active.uv.foreach_get("vector", coords)
	uv = gear.data.uv_layers.new(name="KitUV")
	uv.uv.foreach_set("vector", coords)
	gear.data.uv_layers.active = uv
	uv.active_render = True
	for index, slot in enumerate(gear.material_slots):
		if slot.material == visor:
			continue
		source = slot.material
		material = copy.material_slots[index].material
		if source.name in bmod.TEAM_TINTS:
			name = source.name
			source.name = name + "_GearSource"
			material.name = name
		slot.material = material
	mesh = copy.data
	bpy.data.objects.remove(copy, do_unlink=True)
	bpy.data.meshes.remove(mesh)
	bpy.data.collections.remove(collection)


def export(arm, path):
	for o in bpy.context.scene.objects:
		o.select_set(False)
	for o in [arm] + [c for c in arm.children if c.type == "MESH"]:
		o.select_set(True)
	bpy.context.view_layer.objects.active = arm
	bpy.ops.export_scene.gltf(
		filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True, export_tangents=True,
		export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
		export_def_bones=False, export_anim_single_armature=True, export_cameras=False, export_lights=False,
		export_skins=True, export_morph=False)
	print("EXPORTED", path)
