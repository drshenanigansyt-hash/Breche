"""First-person arms: a rig with fingers, sleeves and gloves, and the animations of every weapon.

Run from the project root (no Blender window):
	"C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --factory-startup
		--python tools/blender/build_fp.py [-- --no-preview] [--only fa9,p9]

Armature space is the camera's: the eye at the origin, looking along +Y, +Z up, +X to the right
(in Godot: looking along -Z). Bones "weapon", "gun_mag" and "gun_action" carry the gun, its magazine
(or shell, or cylinder) and its slide (or pump, or bolt, or hammer); "held_l" is the palm of the left
hand (a thrown gadget). Clips are named <weapon>_<Clip>: Idle, Ads, Sprint, Draw, Reload, Melee, Throw,
and Fire for the guns with a visible action (pump, bolt, slide, cylinder).
Writes assets/breche/fp_arms.glb, build/blender/fp_arms.blend and contact sheets build/blender/fp_<id>.png.
"""
import bpy
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import build_models as bm
from build_models import Mesh, gmat, bezier
import build_weapons as bw
from op_rig import V, E, frame_from, Rig

FPS = 30
OUT = bm.OUT
BUILD = bm.BUILD
G = bm.G

# ---------------------------------------------------------------- skeleton (rest: arms forward, palms down)

SHOULDER = V(0.18, -0.08, -0.24)
ELBOW = V(0.2, 0.17, -0.38)
WRIST = V(0.17, 0.42, -0.36)
KNUCKLE = V(0.166, 0.507, -0.36)
PALM_DOWN = V(0, 0, -1)
HAND_LEN = 0.087

# Hand space: x toward the thumb side, y from the wrist to the knuckles, z out of the palm.
FINGERS = {
	"index": ((0.025, 0.086, 0.004), 5.0, (0.043, 0.046), 0.0095),
	"middle": ((0.008, 0.089, 0.003), 0.0, (0.047, 0.05), 0.0098),
	"ring": ((-0.01, 0.086, 0.004), -5.0, (0.044, 0.046), 0.0093),
	"pinky": ((-0.026, 0.078, 0.006), -11.0, (0.035, 0.037), 0.0083),
}
THUMB = ((0.024, 0.02, 0.012), [(0.55, 0.62, 0.55), (0.35, 0.82, 0.45), (0.25, 0.9, 0.36)], (0.042, 0.034, 0.03), 0.011)
FREE = ("root", "weapon", "gun_mag", "gun_action")
GUN_REST = V(0.115, 0.27, -0.205)


def side_pt(p, s):
	return V(p.x if s == "r" else -p.x, p.y, p.z)


def hand_rest(s):
	w, k = side_pt(WRIST, s), side_pt(KNUCKLE, s)
	return frame_from(k - w, PALM_DOWN, w)


def hand_local(s, x, y, z):
	"""A point given in hand space (x toward the thumb), in armature space at rest."""
	ts = 1.0 if s == "r" else -1.0
	H = hand_rest(s)
	return H @ V(x * ts, y, z)


def hand_dir(s, x, y, z):
	ts = 1.0 if s == "r" else -1.0
	return (hand_rest(s).to_3x3() @ V(x * ts, y, z)).normalized()


def build_armature():
	arm = bpy.data.armatures.new("FPArmature")
	obj = bpy.data.objects.new("FPArmature", arm)
	bpy.context.scene.collection.objects.link(obj)
	bpy.context.view_layer.objects.active = obj
	bpy.ops.object.mode_set(mode="EDIT")
	eb = arm.edit_bones

	def bone(name, head, tail, parent=None, hint=(0, 0, -1), connect=False, deform=True):
		b = eb.new(name)
		b.head = head
		b.tail = tail
		b.align_roll(Vector(hint))
		if parent:
			b.parent = eb[parent]
			b.use_connect = connect
		b.use_deform = deform
		return b

	bone("root", (0, 0, 0), (0, 0.05, 0), None, (0, 0, 1), deform=False)
	for s in ("r", "l"):
		sh, el, wr, kn = side_pt(SHOULDER, s), side_pt(ELBOW, s), side_pt(WRIST, s), side_pt(KNUCKLE, s)
		bone("upper_arm_" + s, sh, el, "root")
		bone("forearm_" + s, el, wr, "upper_arm_" + s, connect=True)
		bone("hand_" + s, wr, kn, "forearm_" + s, connect=True)
		palm = hand_dir(s, 0, 0, 1)
		for f, (base, splay, lens, _r) in FINGERS.items():
			p = hand_local(s, *base)
			d = hand_dir(s, math.sin(math.radians(splay)), math.cos(math.radians(splay)), 0)
			prev = "hand_" + s
			for i, L in enumerate(lens):
				name = "%s_%d_%s" % (f, i + 1, s)
				bone(name, p, p + d * L, prev, palm, connect=i > 0)
				p = p + d * L
				prev = name
		base, dirs, lens, _r = THUMB
		p = hand_local(s, *base)
		prev = "hand_" + s
		for i, (dv, L) in enumerate(zip(dirs, lens)):
			d = hand_dir(s, *dv)
			name = "thumb_%d_%s" % (i + 1, s)
			bone(name, p, p + d * L, prev, hand_dir(s, -0.8, 0.0, 0.6), connect=i > 0)
			p = p + d * L
			prev = name
		c = hand_local(s, 0, 0.05, 0.035)
		bone("held_" + s, c, c + hand_dir(s, 0, 1, 0) * 0.05, "hand_" + s, palm, deform=False)
	g = GUN_REST
	bone("weapon", g, g + V(0, 0.1, 0), "root", (0, 0, 1), deform=False)
	bone("gun_mag", g, g + V(0, 0.1, 0), "weapon", (0, 0, 1), deform=False)
	bone("gun_action", g, g + V(0, 0.1, 0), "weapon", (0, 0, 1), deform=False)
	bpy.ops.object.mode_set(mode="OBJECT")
	for pb in obj.pose.bones:
		pb.rotation_mode = "QUATERNION"
	return obj


class FPRig(Rig):
	def local(self, n, q):
		"""Rotates bone n by q in its own frame (finger curls)."""
		P = self.P(n)
		self._place(n, P.to_3x3() @ q.to_matrix(), P.translation)

	def put(self, n, m):
		self._place(n, m.to_3x3(), m.translation)

	def apply(self):
		for n in self.obj.pose.bones.keys():
			if n not in self.M:
				self.M[n] = self.P(n)
		for n, pb in self.obj.pose.bones.items():
			b = self.basis(n)
			q = b.to_quaternion()
			if q.dot(pb.rotation_quaternion) < 0.0:
				q.negate()
			pb.rotation_quaternion = q
			pb.location = b.translation if n in FREE else Vector()


# ---------------------------------------------------------------- body: sleeves, gloves, watch

def loft(m, pts, radii, sides=16, squash=1.0):
	"""Tube through pts with a radius per point (rings flattened by `squash` along their local Z)."""
	rings = []
	n = len(pts)
	for i, p in enumerate(pts):
		d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
		ref = V(0, 0, 1) if abs(d.z) < 0.9 else V(1, 0, 0)
		x = d.cross(ref).normalized()
		y = x.cross(d).normalized()
		ring = []
		for k in range(sides):
			a = k / sides * math.tau
			ring.append(m.bm.verts.new(p + (x * math.cos(a) + y * math.sin(a) * squash) * radii[i]))
		rings.append(ring)
	for a, b in zip(rings, rings[1:]):
		for k in range(sides):
			k2 = (k + 1) % sides
			m.bm.faces.new((a[k], a[k2], b[k2], b[k]))
	return m


def capsule(m, a, b, r, segs=12):
	"""Cylinder from a to b with round ends."""
	d = b - a
	m.cyl(r, d.length, (a + b) / 2, (0, 0, 0), segs=segs)
	last = list(m.bm.verts)[-2 * segs:]
	rot = V(0, 0, 1).rotation_difference(d.normalized()).to_matrix().to_4x4()
	c = (a + b) / 2
	for v in last:
		v.co = c + rot.to_3x3() @ (v.co - c)
	m.sphere(r, a, segs)
	m.sphere(r, b, segs)
	return m


def smooth(u):
	u = min(max(u, 0.0), 1.0)
	return u * u * (3.0 - 2.0 * u)


def arc_weights(s, p):
	"""Sleeve weights from where p lies along shoulder > elbow > wrist > knuckles."""
	pts = [side_pt(SHOULDER, s) - (side_pt(ELBOW, s) - side_pt(SHOULDER, s)).normalized() * 0.08,
		   side_pt(SHOULDER, s), side_pt(ELBOW, s), side_pt(WRIST, s), side_pt(KNUCKLE, s)]
	best, best_s, acc = 1e9, 0.0, 0.0
	marks = []
	for a, b in zip(pts, pts[1:]):
		ab = b - a
		u = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
		d = (a + ab * u - p).length
		if d < best:
			best, best_s = d, acc + ab.length * u
		acc += ab.length
		marks.append(acc)
	s_el, s_wr = marks[1], marks[2]
	a = smooth((best_s - s_el + 0.045) / 0.09)
	b = smooth((best_s - s_wr + 0.018) / 0.036)
	return {"upper_arm_" + s: 1.0 - a, "forearm_" + s: a * (1.0 - b), "hand_" + s: a * b}


PARTS = []


def add_part(m, name, mat, weights, bevel=0.0, segs=1, smooth_angle=35.0):
	o = m.build(name, mat, bpy.context.scene.collection, None, bevel, segs, angle=smooth_angle)
	if o.modifiers:
		dg = bpy.context.evaluated_depsgraph_get()
		me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
		old = o.data
		o.modifiers.clear()
		o.data = me
		bpy.data.meshes.remove(old)
	groups = {}
	for v in o.data.vertices:
		w = weights(v.co) if callable(weights) else {weights: 1.0}
		for bname, val in w.items():
			if val < 0.003:
				continue
			if bname not in groups:
				groups[bname] = o.vertex_groups.new(name=bname)
			groups[bname].add([v.index], val, "REPLACE")
	PARTS.append(o)
	return o


def build_arms(arm):
	bm.make_materials()
	suit = gmat("Tint_Suit", (0.2, 0.2, 0.18), 0.0, 0.9)
	glove, poly, accent = G["glove"], G["polymer"], G["accent"]
	for s in ("r", "l"):
		sh, el, wr = side_pt(SHOULDER, s), side_pt(ELBOW, s), side_pt(WRIST, s)
		back = sh - (el - sh).normalized() * 0.08
		path = bezier([back, sh, el, wr - (wr - el).normalized() * 0.03], 10)
		total = sum((b - a).length for a, b in zip(path, path[1:]))
		radii, acc = [], 0.0
		for i, p in enumerate(path):
			if i:
				acc += (p - path[i - 1]).length
			u = acc / total
			r = np.interp(u, [0.0, 0.18, 0.45, 0.55, 0.68, 1.0], [0.062, 0.06, 0.05, 0.048, 0.05, 0.039])
			radii.append(float(r))
		sl = loft(Mesh(), path, radii, 20, 0.9)
		add_part(sl, "Sleeve_" + s, suit, lambda p, s=s: arc_weights(s, p))
		folds = Mesh()
		fdir = (wr - el).normalized()
		for k, r in ((0.05, 0.05), (0.08, 0.05), (0.2, 0.046), (0.215, 0.044)):
			c = el + fdir * k
			folds.torus(r, 0.004, c, (0, 0, 0), 20, 6, sq=1.4)
			last = list(folds.bm.verts)[-120:]
			rot = V(0, 0, 1).rotation_difference(fdir).to_matrix()
			for v in last:
				v.co = c + rot @ (v.co - c)
		udir = (el - sh).normalized()
		for k, r in ((0.17, 0.054), (0.21, 0.052)):
			c = sh + udir * k
			folds.torus(r, 0.004, c, (0, 0, 0), 20, 6, sq=1.4)
			last = list(folds.bm.verts)[-120:]
			rot = V(0, 0, 1).rotation_difference(udir).to_matrix()
			for v in last:
				v.co = c + rot @ (v.co - c)
		add_part(folds, "Folds_" + s, suit, lambda p, s=s: arc_weights(s, p))
		# Glove: cuff, palm, thumb pad, knuckle guard, a strip in the operator's colour.
		H = hand_rest(s)
		cuff = loft(Mesh(), [wr - fdir * 0.05, wr - fdir * 0.02, wr + fdir * 0.012], [0.043, 0.042, 0.037], 20, 0.85)
		add_part(cuff, "Cuff_" + s, glove, lambda p, s=s: arc_weights(s, p))
		strap = Mesh()
		strap.box((0.092, 0.022, 0.07), (0, -0.012, 0))
		strap.bm.transform(H)
		add_part(strap, "Strap_" + s, G["webbing"], "hand_" + s, 0.006, 2)
		palm = Mesh()
		palm.box((0.08, 0.094, 0.032), (0, 0.044, 0.0))
		palm.bm.transform(H)
		add_part(palm, "Palm_" + s, glove, "hand_" + s, 0.012, 3)
		ts = 1.0 if s == "r" else -1.0
		pad = Mesh()
		pad.sphere(1.0, (0, 0, 0), 14, (0.017, 0.03, 0.013))
		pad.bm.transform(H @ Matrix.Translation(V(0.021 * ts, 0.032, 0.012)) @ Matrix.Rotation(math.radians(-25 * ts), 4, "Z"))
		add_part(pad, "ThumbPad_" + s, glove, "hand_" + s)
		kg = Mesh()
		kg.box((0.074, 0.022, 0.009), (0, 0.083, -0.019))
		for i in range(4):
			kg.box((0.014, 0.016, 0.006), ((0.025 - i * 0.017), 0.083, -0.024))
		kg.bm.transform(H)
		add_part(kg, "Knuckles_" + s, poly, "hand_" + s, 0.003, 1)
		bp = Mesh()
		bp.box((0.05, 0.034, 0.005), (0, 0.04, -0.017))
		bp.bm.transform(H)
		add_part(bp, "BackStrip_" + s, accent, "hand_" + s, 0.002, 1)
		# Fingers: two rigid segments each, a hard pad on the first.
		segs = Mesh()
		pads = Mesh()
		Hb = arm.data.bones
		for f, (_b, _sp, lens, r) in FINGERS.items():
			for i in range(2):
				b = Hb["%s_%d_%s" % (f, i + 1, s)]
				a, t = b.head_local.copy(), b.tail_local.copy()
				rr = r if i == 0 else r * 0.92
				m = Mesh()
				capsule(m, a, t - (t - a).normalized() * (0.0 if i else rr * 0.3), rr)
				add_part(m, b.name, glove, b.name)
				if i == 0:
					z = b.matrix_local.to_3x3() @ V(0, 0, 1)
					c = (a + t) / 2 - z * (rr + 0.0015)
					pm = Mesh()
					pm.box((rr * 1.7, (t - a).length * 0.55, 0.004), (0, 0, 0))
					M = b.matrix_local.copy()
					M.translation = c
					pm.bm.transform(M)
					add_part(pm, "Pad_" + b.name, poly, b.name, 0.0015, 1)
		for i in range(3):
			b = Hb["thumb_%d_%s" % (i + 1, s)]
			a, t = b.head_local.copy(), b.tail_local.copy()
			r = (0.0135, 0.0112, 0.0102)[i]
			add_part(capsule(Mesh(), a, t, r), b.name, glove, b.name)
		if s == "l":
			# Watch on the left wrist, on the back of the forearm.
			wc = wr - fdir * 0.04
			band = loft(Mesh(), [wc - fdir * 0.011, wc + fdir * 0.011], [0.0455, 0.0445], 20, 0.85)
			add_part(band, "WatchBand", poly, "forearm_l")
			up = V(0, 0, 1)
			face = Mesh()
			face.box((0.034, 0.03, 0.012), (0, 0, 0))
			M = frame_from(fdir, up, wc + up * 0.04)
			face.bm.transform(M)
			add_part(face, "WatchFace", poly, "forearm_l", 0.003, 1)
			scr = Mesh()
			scr.box((0.024, 0.022, 0.002), (0, 0, 0.0055))
			scr.bm.transform(M)
			add_part(scr, "WatchScreen", G["screen_green"], "forearm_l")
	# One mesh, skinned.
	for o in bpy.context.scene.objects:
		o.select_set(False)
	for o in PARTS:
		o.select_set(True)
	bpy.context.view_layer.objects.active = PARTS[0]
	bpy.ops.object.join()
	arms = bpy.context.view_layer.objects.active
	arms.name = "Arms"
	arms.data.name = "Arms"
	arms.parent = arm
	md = arms.modifiers.new("Armature", "ARMATURE")
	md.object = arm
	tris = sum(len(p.vertices) - 2 for p in arms.data.polygons)
	print("ARMS", len(arms.data.vertices), "verts", tris, "tris")
	return arms


# ---------------------------------------------------------------- hand shapes (degrees: first, second segment)

SHAPES = {
	"grip": {"index": (22, 30), "middle": (82, 88), "ring": (86, 88), "pinky": (88, 84), "thumb": (18, 38, 30)},
	"fore": {"index": (42, 38), "middle": (48, 42), "ring": (52, 45), "pinky": (56, 48), "thumb": (4, 18, 15)},
	"cup": {"index": (58, 50), "middle": (62, 56), "ring": (64, 58), "pinky": (66, 58), "thumb": (12, 22, 12)},
	"mag": {"index": (62, 55), "middle": (66, 60), "ring": (70, 62), "pinky": (74, 62), "thumb": (28, 22, 18)},
	"pinch": {"index": (45, 50), "middle": (72, 78), "ring": (80, 82), "pinky": (85, 82), "thumb": (32, 30, 26)},
	"open": {"index": (8, 6), "middle": (8, 6), "ring": (10, 8), "pinky": (12, 8), "thumb": (0, 4, 4)},
	"fist": {"index": (92, 100), "middle": (94, 100), "ring": (95, 100), "pinky": (96, 100), "thumb": (36, 42, 32)},
	"hold": {"index": (55, 50), "middle": (60, 55), "ring": (64, 58), "pinky": (68, 60), "thumb": (30, 30, 20)},
}


def shape_mix(a, b, u):
	A = SHAPES[a] if isinstance(a, str) else a
	B = SHAPES[b] if isinstance(b, str) else b
	return {k: tuple(x + (y - x) * u for x, y in zip(A[k], B[k])) for k in A}


def curl(rig, s, shape):
	sh = SHAPES[shape] if isinstance(shape, str) else shape
	for f in FINGERS:
		for i in (0, 1):
			rig.local("%s_%d_%s" % (f, i + 1, s), Quaternion((1, 0, 0), math.radians(sh[f][i])))
	for i in range(3):
		rig.local("thumb_%d_%s" % (i + 1, s), Quaternion((1, 0, 0), math.radians(sh["thumb"][i])))


# ---------------------------------------------------------------- hand placements (gun space)

def hand_at(pc, direction, normal):
	"""Hand frame from the palm centre, the fingers' direction and the palm's normal."""
	n = Vector(normal).normalized()
	d = Vector(direction)
	d = (d - n * d.dot(n)).normalized()
	return frame_from(d, n, Vector(pc) - d * 0.045)


def fore_at(y, z, r):
	"""Left hand under a round support of radius r centred at (0, y, z), fingers around its right side."""
	n = V(0.55, 0, 0.83).normalized()
	return hand_at(V(0, y, z) - n * (r + 0.012), (0.62, 0.67, -0.41), n)


GRIP = hand_at((0.021, -0.021, 0.0), (0, 0.94, -0.34), (-1, 0, 0.05))
CUP = hand_at((-0.036, 0.004, -0.028), (0.05, 0.5, -0.86), (1, 0, 0.12))

FP = {
	"fa9": {"fore": fore_at(0.29, 0.078, 0.027), "mag_hand": hand_at((-0.024, 0.1, -0.058), (0, 0.6, -0.8), (1, 0, 0)),
			"mag_dir": V(0, 0.22, -1), "charge": hand_at((-0.012, -0.14, 0.12), (0.5, 0.1, -0.85), (0.3, 0.9, 0.1))},
	"k21": {"fore": fore_at(0.17, 0.072, 0.03), "mag_hand": hand_at((-0.024, -0.13, -0.06), (0, 0.6, -0.8), (1, 0, 0)),
			"mag_dir": V(0, 0.1, -1), "charge": hand_at((-0.045, 0.14, 0.1), (0.3, 0.5, -0.8), (1, 0, 0.1))},
	"pm45": {"fore": fore_at(0.21, 0.062, 0.022), "mag_hand": hand_at((-0.022, 0.072, -0.08), (0, 0.55, -0.84), (1, 0, 0)),
			 "mag_dir": V(0, 0, -1), "charge": hand_at((-0.04, 0.12, 0.09), (0.3, 0.6, -0.75), (1, 0, 0.1))},
	"cal12": {"fore": fore_at(0.285, 0.056, 0.021), "mag_hand": hand_at((-0.004, 0.06, 0.008), (0.1, 1.0, 0.0), (0, 0, 1)),
			  "mag_dir": V(0, 0, -1), "pump": 0.085},
	"v762": {"fore": fore_at(0.25, 0.057, 0.024), "mag_hand": hand_at((-0.023, 0.088, -0.002), (0, 0.6, -0.8), (1, 0, 0)),
			 "mag_dir": V(0, 0, -1), "knob": V(0.047, -0.086, 0.05)},
	"p9": {"mag_hand": hand_at((0.0, -0.045, -0.105), (0.1, 0.974, -0.227), (0, 0.227, 0.974)),
		   "mag_dir": V(0, -0.227, -0.974), "rack": hand_at((-0.004, 0.0, 0.106), (0.95, 0.3, 0.0), (0, 0, -1))},
	"m44": {"mag_hand": hand_at((-0.045, 0.02, 0.066), (0.0, 1.0, -0.15), (1, 0, 0)), "mag_dir": V(0, 0, -1)},
}
for _k, _v in bw.WEAPONS.items():
	FP[_k].update(_v)
	FP[_k]["long"] = _v["kind"] not in ("pistol", "revolver")


def gun_frame(pos, euler=(0, 0, 0)):
	m = E(*euler).to_matrix().to_4x4()
	m.translation = Vector(pos)
	return m


def about(pivot, q):
	return Matrix.Translation(pivot) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pivot)


def lerp(a, b, u):
	return a + (b - a) * u


def keyed(t, keys):
	if t <= keys[0][0]:
		return keys[0][1]
	for (t0, a), (t1, b) in zip(keys, keys[1:]):
		if t <= t1:
			u = smooth((t - t0) / max(t1 - t0, 1e-6))
			if isinstance(a, tuple):
				return tuple(lerp(x, y, u) for x, y in zip(a, b))
			return lerp(a, b, u)
	return keys[-1][1]


def blend(a, b, u):
	loc = a.translation.lerp(b.translation, u)
	q = a.to_quaternion().slerp(b.to_quaternion(), u)
	m = q.to_matrix().to_4x4()
	m.translation = loc
	return m


def frames_at(t, keys):
	"""keys: (time, 4x4 frame); smoothstep between them."""
	if t <= keys[0][0]:
		return keys[0][1]
	for (t0, a), (t1, b) in zip(keys, keys[1:]):
		if t <= t1:
			return blend(a, b, smooth((t - t0) / max(t1 - t0, 1e-6)))
	return keys[-1][1]


def wave(t, period, phase=0.0):
	return math.sin(math.tau * (t / period + phase))


# ---------------------------------------------------------------- gun placements (camera space)

def hip(w, t=0.0):
	if w["long"]:
		g = gun_frame((0.125, 0.29, -0.16), (0.5, -1.0, 3.0))
	else:
		g = gun_frame((0.075, 0.36, -0.14), (1.0, -2.0, 2.5))
	b = wave(t, 2.0)
	return Matrix.Translation(V(0, 0, 0.0025 * b)) @ about(g.translation, E(0.4 * wave(t, 2.0, 0.2), 0, 0.3 * wave(t, 4.0))) @ g


def ads(w, t=0.0):
	dist = 0.24 if w["long"] else 0.4
	g = gun_frame((0, dist, -w["ads_z"]))
	return Matrix.Translation(V(0.0006 * wave(t, 1.0, 0.25), 0, 0.0008 * wave(t, 1.0))) @ g


def lowered(w):
	if w["long"]:
		return gun_frame((0.15, 0.17, -0.55), (-62, 10, 30))
	return gun_frame((0.12, 0.2, -0.5), (-70, 0, 20))


def left_default(w):
	return w["fore"] if w["long"] else CUP


def pose(w, G, **kw):
	p = {"gun": G, "right": None, "left": None, "shape_r": "grip", "shape_l": "fore" if w["long"] else "cup",
		 "mag": None, "action": None, "elbow_r": V(1.0, -0.25, -1.0), "elbow_l": V(-1.0, -0.15, -1.0)}
	p.update(kw)
	return p


def solve(rig, w, p):
	rig.reset()
	rig.root("root", (0, 0, 0), Quaternion())
	G = p["gun"]
	rig.put("weapon", G)
	R = p["right"] if p["right"] is not None else G @ GRIP
	arm_fp(rig, "r", R, p["elbow_r"])
	curl(rig, "r", p["shape_r"])
	L = p["left"] if p["left"] is not None else G @ left_default(w)
	arm_fp(rig, "l", L, p["elbow_l"])
	curl(rig, "l", p["shape_l"])
	mag = p["mag"]
	if isinstance(mag, str) and mag == "hand":
		rig.put("gun_mag", rig.M["hand_l"] @ w["mag_hand"].inverted())
	else:
		rig.put("gun_mag", G @ (mag if mag is not None else Matrix()))
	act = p["action"]
	rig.put("gun_action", G @ (act if act is not None else Matrix()))
	rig.apply()


def arm_fp(rig, s, Hf, pole):
	up, fo, ha = "upper_arm_" + s, "forearm_" + s, "hand_" + s
	rig.ik(up, fo, Hf.translation, pole)
	f = rig.M[fo].to_3x3()
	rel = (f.inverted() @ Hf.to_3x3()).to_quaternion()
	twist = rel.to_swing_twist("Y")[1]
	rig._place(fo, f @ Quaternion((0, 1, 0), twist * 0.5).to_matrix(), rig.M[fo].translation)
	rig.frame(ha, Hf)


# ---------------------------------------------------------------- clips

def c_idle(w):
	return lambda t: pose(w, hip(w, t))


def c_ads(w):
	return lambda t: pose(w, ads(w, t))


def c_sprint(w):
	T = 0.62
	def clip(t):
		sw = wave(t, T)
		up = abs(math.cos(math.pi * t / T * 2.0))
		if w["long"]:
			g = gun_frame((0.1 + 0.012 * sw, 0.25, -0.235 + 0.012 * up), (-16 + 3 * up, 24, 34 + 4 * sw))
		else:
			g = gun_frame((0.11 + 0.012 * sw, 0.28, -0.26 + 0.012 * up), (-36 + 3 * up, 4, 16 + 4 * sw))
		return pose(w, g, elbow_r=V(1.0, -0.6, -0.7))
	return clip


def c_draw(w):
	def clip(t):
		u = smooth(t / 0.45)
		g = blend(lowered(w), hip(w), u)
		return pose(w, g)
	return clip


def c_melee(w):
	def clip(t):
		k = keyed(t, [(0.0, 0.0), (0.1, -0.25), (0.22, 1.0), (0.32, 1.0), (0.6, 0.0)])
		h = hip(w)
		if w["long"]:
			g = Matrix.Translation(V(-0.07 * k, 0.13 * k, 0.04 * k)) @ about(h.translation, E(6 * k, -18 * k, 32 * k)) @ h
		else:
			g = Matrix.Translation(V(-0.06 * k, 0.1 * k, -0.04 * k)) @ about(h.translation, E(-35 * k, 0, 25 * k)) @ h
		return pose(w, g)
	return clip


def c_throw(w):
	def clip(t):
		k = keyed(t, [(0.0, 0.0), (0.15, 1.0), (0.72, 1.0), (0.9, 0.0)])
		h = hip(w)
		g = Matrix.Translation(V(0.07 * k, -0.05 * k, -0.13 * k)) @ about(h.translation, E(-10 * k, 25 * k, -12 * k)) @ h
		home = g @ left_default(w)
		hold = hand_at((-0.12, 0.3, -0.17), (0.3, 0.8, 0.3), (0.3, -0.2, 0.9))
		wind = hand_at((-0.24, 0.06, 0.04), (0.2, 0.5, 0.8), (0.2, -0.9, 0.2))
		release = hand_at((-0.05, 0.5, -0.02), (0.1, 1.0, 0.1), (0.0, 0.1, -1.0))
		follow = hand_at((0.02, 0.36, -0.3), (0.1, 0.6, -0.8), (0.0, 0.6, 0.4))
		L = frames_at(t, [(0.0, home), (0.15, hold), (0.33, wind), (0.45, release), (0.6, follow), (0.9, home)])
		shape = shape_mix("hold", "open", smooth((t - 0.42) / 0.06)) if t < 0.75 else shape_mix("open", "fore" if w["long"] else "cup", smooth((t - 0.75) / 0.15))
		return pose(w, g, left=L, shape_l=shape, elbow_l=V(-1.0, -0.6, -0.4))
	return clip


def tilt(w, t, keys, euler, move):
	"""The gun turned toward the camera for a reload: k (0..1) from keys."""
	k = keyed(t, keys)
	h = hip(w)
	return Matrix.Translation(V(*move) * k) @ about(h.translation, E(euler[0] * k, euler[1] * k, euler[2] * k)) @ h


def c_reload_mag(w):
	"""Box magazine: out, to the pouch, back, in, then the charging handle or the bolt."""
	T = w["reload"]
	kind = w["kind"]
	def clip(t):
		u = t / T
		if kind == "bullpup":
			G = tilt(w, u, [(0, 0), (0.1, 1), (0.88, 1), (1, 0)], (6, 22, 28), (-0.07, 0.1, 0.07))
		elif kind == "bolt":
			G = tilt(w, u, [(0, 0), (0.08, 1), (0.88, 1), (1, 0)], (8, 20, 14), (-0.04, 0.02, 0.04))
		else:
			G = tilt(w, u, [(0, 0), (0.1, 1), (0.88, 1), (1, 0)], (9, 18, 12), (-0.03, 0.03, 0.06))
		if kind != "bolt":
			k = keyed(u, [(0.74, 0.0), (0.8, 1.0), (0.9, 1.0), (0.98, 0.0)])
			G = Matrix.Translation(V(0.02 * k, 0.08 * k, -0.03 * k)) @ G
		MH = w["mag_hand"]
		md = w["mag_dir"].normalized()
		pulled = Matrix.Translation(md * 0.2) @ MH
		pouch = hand_at((-0.26, 0.12, -0.62), (0.2, 0.6, -0.77), (1, 0, 0))
		fore = w["fore"]
		keys = [(0.0, G @ fore), (0.12, G @ MH), (0.2, G @ MH), (0.3, G @ pulled), (0.45, pouch), (0.5, pouch),
				(0.63, G @ pulled), (0.7, G @ MH), (0.73, G @ Matrix.Translation(V(0, 0, 0.012)) @ MH), (0.76, G @ MH)]
		mag = "hand" if 0.2 <= u < 0.7 else None
		shape_l = "mag"
		action = None
		right = None
		shape_r = "grip"
		if kind == "bolt":
			# Then the right hand works the bolt.
			keys += [(0.86, G @ fore), (1.0, G @ fore)]
			a, R, _ = bolt_cycle(w, G, (u - 0.66) / 0.3)
			action, right, shape_r = a, R, ("pinch" if R is not None else "grip")
		else:
			ch = w["charge"]
			keys += [(0.82, G @ ch), (0.86, G @ Matrix.Translation(V(0, -0.06, 0)) @ ch), (0.9, G @ Matrix.Translation(V(0, -0.06, 0)) @ ch), (1.0, G @ fore)]
			if 0.78 < u < 0.92:
				shape_l = "pinch"
		if u < 0.06 or u > 0.93:
			shape_l = "fore"
		L = frames_at(u, keys)
		return pose(w, G, left=L, shape_l=shape_l, mag=mag, action=action, right=right, shape_r=shape_r,
					elbow_l=V(-1.0, -0.3, -0.8))
	return clip


def bolt_delta(w, angle, back):
	zb = w["zb"]
	return Matrix.Translation(V(0, -back, 0)) @ about(V(0, 0, zb), Quaternion((0, 1, 0), math.radians(angle)))


def knob_hand(w):
	k = w["knob"]
	return hand_at(k + V(0.024, -0.012, 0.004), (-0.25, 0.7, -0.67), (-1, 0, 0.15))


def bolt_cycle(w, G, u):
	"""u 0..1: right hand to the knob, up, back, forward, down, back to the grip. Returns (action, right, None)."""
	if u <= 0.0 or u >= 1.0:
		return None, None, None
	ang = keyed(u, [(0.18, 0.0), (0.3, -62.0), (0.66, -62.0), (0.78, 0.0)])
	back = keyed(u, [(0.3, 0.0), (0.45, 0.078), (0.52, 0.078), (0.66, 0.0)])
	D = bolt_delta(w, ang, back)
	on_knob = G @ D @ knob_hand(w)
	R = frames_at(u, [(0.0, G @ GRIP), (0.16, on_knob), (0.8, on_knob), (1.0, G @ GRIP)]) if (u < 0.16 or u > 0.8) else on_knob
	return D, R, None


def c_fire_bolt(w):
	def clip(t):
		G = hip(w)
		u = (t - 0.12) / 1.0
		a, R, _ = bolt_cycle(w, G, u)
		G2 = tilt(w, u, [(0, 0), (0.15, 1), (0.85, 1), (1, 0)], (4, 14, 6), (-0.02, 0.0, 0.02))
		a, R, _ = bolt_cycle(w, G2, u)
		return pose(w, G2, action=a, right=R, shape_r="pinch" if R is not None else "grip", elbow_r=V(1.0, -0.4, -0.8))
	return clip


def c_fire_pump(w):
	def clip(t):
		G = hip(w)
		k = keyed(t, [(0.0, 0.0), (0.2, 0.0), (0.34, 1.0), (0.42, 1.0), (0.56, 0.0)])
		D = Matrix.Translation(V(0, -w["pump"] * k, 0))
		G = about(G.translation, E(0, 4 * k, 2 * k)) @ G
		return pose(w, G, action=D, left=G @ D @ w["fore"])
	return clip


def c_reload_shells(w):
	T = w["reload"]
	def clip(t):
		u = t / T
		G = tilt(w, u, [(0, 0), (0.08, 1), (0.88, 1), (1, 0)], (10, 38, 8), (-0.05, 0.02, 0.05))
		SH = w["mag_hand"]
		below = Matrix.Translation(V(0, -0.01, -0.06)) @ SH
		pouch = hand_at((-0.24, 0.1, -0.6), (0.2, 0.6, 0.77), (1, 0, 0))
		keys = [(0.0, G @ w["fore"])]
		n, start, span = 4, 0.08, 0.2
		mag = None
		for i in range(n):
			c0 = start + i * span
			keys += [(c0 + 0.05, pouch), (c0 + 0.11, G @ below), (c0 + 0.15, G @ SH), (c0 + 0.17, G @ below)]
			if c0 + 0.05 <= u < c0 + 0.15:
				mag = "hand"
		keys += [(1.0, G @ w["fore"])]
		L = frames_at(u, keys)
		shape = "pinch" if 0.08 < u < 0.9 else "fore"
		return pose(w, G, left=L, shape_l=shape, mag=mag, elbow_l=V(-1.0, -0.5, -0.6))
	return clip


def c_fire_slide(w):
	def clip(t):
		k = keyed(t, [(0.0, 0.0), (0.03, 1.0), (0.1, 0.0)])
		return pose(w, hip(w), action=Matrix.Translation(V(0, -0.035 * k, 0)))
	return clip


def c_reload_pistol(w):
	T = w["reload"]
	def clip(t):
		u = t / T
		G = tilt(w, u, [(0, 0), (0.1, 1), (0.88, 1), (1, 0)], (14, 16, 10), (-0.05, 0.0, 0.04))
		md = w["mag_dir"].normalized()
		MH = w["mag_hand"]
		under = Matrix.Translation(md * 0.09) @ MH
		belt = hand_at((-0.25, 0.08, -0.6), (0.2, 0.6, -0.77), (1, 0, 0))
		rack = w["rack"]
		racked = Matrix.Translation(V(0, -0.045, 0)) @ rack
		keys = [(0.0, G @ CUP), (0.12, belt), (0.32, belt), (0.5, G @ under), (0.6, G @ MH), (0.66, G @ MH),
				(0.74, G @ rack), (0.8, G @ racked), (0.84, G @ racked), (1.0, G @ CUP)]
		L = frames_at(u, keys)
		if u < 0.05:
			mag = None
		elif u < 0.35:
			f = (u - 0.05) * T
			mag = Matrix.Translation(md * min(0.5 * 9.8 * f * f + 0.02, 0.8))
		elif u < 0.6:
			mag = "hand"
		else:
			mag = None
		slide = keyed(u, [(0.74, 0.0), (0.8, 0.045), (0.82, 0.045), (0.845, 0.0)])
		shape = "cup" if u < 0.06 or u > 0.92 else ("mag" if u < 0.7 else "pinch")
		return pose(w, G, left=L, shape_l=shape, mag=mag, action=Matrix.Translation(V(0, -slide, 0)), elbow_l=V(-1.0, -0.4, -0.7))
	return clip


def crane(w, angle):
	return about(V(0, 0, 0.043), Quaternion((0, 1, 0), math.radians(angle)))


def c_fire_revolver(w):
	def clip(t):
		turn = keyed(t, [(0.0, 0.0), (0.05, 0.0), (0.2, 60.0)])
		D = about(V(0, 0, 0.0655), Quaternion((0, 1, 0), math.radians(-turn)))
		h = keyed(t, [(0.0, 0.0), (0.02, 1.0), (0.2, 0.0)])
		H = about(V(0, -0.035, 0.07), Quaternion((1, 0, 0), math.radians(-8 * h)))
		return pose(w, hip(w), mag=D, action=H)
	return clip


def c_reload_revolver(w):
	T = w["reload"]
	def clip(t):
		u = t / T
		up = keyed(u, [(0.3, 0.0), (0.38, 1.0), (0.46, 0.0)])
		G = tilt(w, u, [(0, 0), (0.1, 1), (0.88, 1), (1, 0)], (16, 28, 10), (-0.05, 0.0, 0.05))
		G = about(G.translation, E(38 * up, 0, 0)) @ G
		ang = keyed(u, [(0.14, 0.0), (0.24, -82.0), (0.8, -82.0), (0.88, 0.0)])
		D = crane(w, ang)
		MH = w["mag_hand"]
		push = hand_at((-0.03, -0.06, 0.04), (0.2, 0.9, 0.0), (0, 1, 0.2))
		pouch = hand_at((-0.26, 0.1, -0.6), (0.2, 0.6, -0.77), (1, 0, 0))
		keys = [(0.0, G @ CUP), (0.12, G @ MH), (0.26, G @ D @ MH), (0.3, G @ D @ push), (0.4, G @ D @ push),
				(0.52, pouch), (0.58, pouch), (0.7, G @ D @ push), (0.74, G @ D @ MH), (0.88, G @ MH), (1.0, G @ CUP)]
		L = frames_at(u, keys)
		shape = "cup" if u < 0.05 or u > 0.93 else ("pinch" if 0.45 < u < 0.72 else "mag")
		return pose(w, G, left=L, shape_l=shape, mag=D, elbow_l=V(-1.0, -0.4, -0.7))
	return clip


def clips_for(wid):
	w = FP[wid]
	k = w["kind"]
	out = [("Idle", 2.0, True, c_idle(w)), ("Ads", 1.0, True, c_ads(w)), ("Sprint", 0.62, True, c_sprint(w)),
		   ("Draw", 0.45, False, c_draw(w)), ("Melee", 0.6, False, c_melee(w)), ("Throw", 0.9, False, c_throw(w))]
	if k in ("rifle", "bullpup", "smg", "bolt"):
		out.append(("Reload", w["reload"], False, c_reload_mag(w)))
	elif k == "shotgun":
		out.append(("Reload", w["reload"], False, c_reload_shells(w)))
	elif k == "pistol":
		out.append(("Reload", w["reload"], False, c_reload_pistol(w)))
	else:
		out.append(("Reload", w["reload"], False, c_reload_revolver(w)))
	if k == "shotgun":
		out.append(("Fire", 0.8, False, c_fire_pump(w)))
	elif k == "bolt":
		out.append(("Fire", 1.2, False, c_fire_bolt(w)))
	elif k == "pistol":
		out.append(("Fire", 0.14, False, c_fire_slide(w)))
	elif k == "revolver":
		out.append(("Fire", 0.25, False, c_fire_revolver(w)))
	return [("%s_%s" % (wid, n), secs, loop, fn) for n, secs, loop, fn in out]


def make_actions(arm, wids):
	rig = FPRig(arm)
	arm.animation_data_create()
	made = []
	for wid in wids:
		for name, secs, loop, fn in clips_for(wid):
			act = bpy.data.actions.new(name)
			act.use_fake_user = True
			arm.animation_data.action = act
			n = max(2, round(secs * FPS))
			for f in range(n + 1):
				t = (f / n) * secs
				if loop and f == n:
					t = 0.0
				solve(rig, FP[wid], fn(t))
				for pb in arm.pose.bones:
					pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
					if pb.name in FREE:
						pb.keyframe_insert("location", frame=f, group=pb.name)
			slot = arm.animation_data.action_slot
			arm.animation_data.action = None
			track = arm.animation_data.nla_tracks.new()
			track.name = name
			strip = track.strips.new(name, 0, act)
			if slot is not None and hasattr(strip, "action_slot"):
				strip.action_slot = slot
			track.mute = True
			made.append((name, act, n, slot))
	return made


# ---------------------------------------------------------------- preview: what the player sees

def import_preview_gun(wid):
	"""Use the delivered mesh and embedded maps in the animation preview."""
	name = "w_" + wid
	before = set(bpy.data.objects)
	bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + ".glb"))
	collection = bpy.data.collections.new(name)
	bpy.context.scene.collection.children.link(collection)
	for obj in sorted(set(bpy.data.objects) - before, key=lambda o: o.name):
		for old_collection in list(obj.users_collection):
			old_collection.objects.unlink(obj)
		collection.objects.link(obj)
		for material in obj.material_slots:
			if not material.material or not material.material.use_nodes:
				continue
			tree = material.material.node_tree
			shader = next((node for node in tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
			if shader and shader.inputs["Base Color"].is_linked:
				image_node = shader.inputs["Base Color"].links[0].from_node
				if image_node.type == "TEX_IMAGE":
					tree.nodes.active = image_node
	return collection, collection.objects[name + "_root"]


def attach_guns(arm, wids, use_exports=False):
	if not use_exports:
		bw.materials()
	arm.data.pose_position = "REST"
	bpy.context.view_layer.update()
	guns = {}
	for wid in wids:
		if use_exports:
			c, root = import_preview_gun(wid)
		else:
			c, root = bw.build_one("w_" + wid, bw.WEAPONS[wid]["fn"])
		bpy.context.view_layer.update()
		for part, bone in (("Mag_", "gun_mag"), ("Action_", "gun_action")):
			e = bpy.data.objects.get(part + wid)
			if e is None:
				continue
			e.parent = arm
			e.parent_type = "BONE"
			e.parent_bone = bone
			e.matrix_world = arm.matrix_world @ arm.data.bones[bone].matrix_local
		root.parent = arm
		root.parent_type = "BONE"
		root.parent_bone = "weapon"
		root.matrix_world = arm.matrix_world @ arm.data.bones["weapon"].matrix_local
		guns[wid] = c
	arm.data.pose_position = "POSE"
	return guns


def preview(arm, made, guns, wids, use_exports=False):
	scn = bpy.context.scene
	scn.render.engine = "BLENDER_WORKBENCH"
	scn.display.shading.light = "STUDIO"
	scn.display.shading.color_type = "TEXTURE" if use_exports else "MATERIAL"
	scn.display.shading.show_shadows = False
	scn.display.shading.show_cavity = True
	w, h = 640, 360
	scn.render.resolution_x, scn.render.resolution_y = w, h
	world = bpy.data.worlds.new("W")
	world.color = (0.32, 0.34, 0.36)
	scn.world = world
	cd = bpy.data.cameras.new("Eye")
	cd.sensor_fit = "VERTICAL"
	cd.angle_y = math.radians(64.0)
	cd.clip_start = 0.01
	cam = bpy.data.objects.new("Eye", cd)
	scn.collection.objects.link(cam)
	cam.rotation_euler = (math.radians(90), 0, 0)
	scn.camera = cam
	by_name = {m[0]: m for m in made}
	tmp = os.path.join(BUILD, "_fp.png")
	shots = [("Idle", 0.0), ("Ads", 0.0), ("Sprint", 0.25), ("Draw", 0.4), ("Reload", 0.12), ("Reload", 0.25),
			 ("Reload", 0.5), ("Reload", 0.68), ("Reload", 0.84), ("Fire", 0.45), ("Melee", 0.4), ("Throw", 0.35),
			 ("Idle", 0.0), ("Reload", 0.35), ("Reload", 0.72), ("Fire", 0.53)]
	for wid in wids:
		for other, c in guns.items():
			for o in c.all_objects:
				o.hide_render = other != wid
		for e in ("Mag_", "Action_"):
			for other in guns:
				o = bpy.data.objects.get(e + other)
				if o:
					for ch in [o] + list(o.children_recursive):
						ch.hide_render = other != wid
		cols, rows = 4, 4
		sheet = np.zeros((rows * h, cols * w, 4), dtype=np.float32)
		for i, (clip, u) in enumerate(shots):
			name = "%s_%s" % (wid, clip)
			if i == 15 and name not in by_name:
				name = "%s_Reload" % wid
				u = 0.86
			if name not in by_name:
				continue
			_n, act, n, slot = by_name[name]
			arm.animation_data.action = act
			if slot is not None:
				arm.animation_data.action_slot = slot
			scn.frame_set(round(n * u))
			if i >= 12:
				gun = arm.matrix_world @ arm.pose.bones["weapon"].matrix
				target = gun @ V(0, 0.105 if FP[wid]["long"] else 0.01, 0.022)
				side = 1 if i == 13 else -1
				cam.location = target + gun.to_3x3() @ V(0.52 * side, 0.18, 0.14)
				cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
				cd.type = "ORTHO"
				cd.ortho_scale = 0.73 if FP[wid]["long"] else 0.51
			else:
				cam.location = (0, 0, 0)
				cam.rotation_euler = (math.radians(90), 0, 0)
				cd.type = "PERSP"
			scn.render.filepath = tmp
			bpy.ops.render.render(write_still=True)
			img = bpy.data.images.load(tmp)
			px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
			bpy.data.images.remove(img)
			r, cidx = i // cols, i % cols
			y0 = (rows - 1 - r) * h
			sheet[y0:y0 + h, cidx * w:(cidx + 1) * w] = px
		out = bpy.data.images.new("fp_" + wid, cols * w, rows * h, alpha=True)
		out.pixels = sheet.ravel()
		out.filepath_raw = os.path.join(BUILD, "fp_%s.png" % wid)
		out.file_format = "PNG"
		out.save()
		print("SHEET", wid)
	arm.animation_data.action = None


def showreel(arm, made, guns, wids):
	"""An NLA track playing every clip of every weapon in turn, the matching gun shown (for viewing the .blend)."""
	scn = bpy.context.scene
	track = arm.animation_data.nla_tracks.new()
	track.name = "Showreel"
	order = ["Draw", "Idle", "Ads", "Fire", "Reload", "Melee", "Throw", "Sprint"]
	frame = 0
	spans = []
	for wid in wids:
		start = frame
		for clip in order:
			for name, act, n, slot in made:
				if name != "%s_%s" % (wid, clip):
					continue
				reps = 2 if clip in ("Idle", "Sprint") else 1
				for _r in range(reps):
					st = track.strips.new("%s_%d" % (name, frame), frame, act)
					if slot is not None and hasattr(st, "action_slot"):
						st.action_slot = slot
					frame += n + 1
		spans.append((wid, start, frame - 1))
	for wid, a, b in spans:
		objs = list(guns[wid].all_objects)
		for e in ("Mag_", "Action_"):
			o = bpy.data.objects.get(e + wid)
			if o:
				objs += [o] + list(o.children_recursive)
		for o in set(objs):
			for f, hidden in ((0, True), (a, False), (b + 1, True)):
				o.hide_viewport = hidden
				o.hide_render = hidden
				o.keyframe_insert("hide_viewport", frame=f)
				o.keyframe_insert("hide_render", frame=f)
	scn.frame_start = 0
	scn.frame_end = frame - 1
	print("SHOWREEL", frame, "frames")


def export(arm, arms, path):
	for o in bpy.context.scene.objects:
		o.select_set(False)
	arm.select_set(True)
	arms.select_set(True)
	bpy.context.view_layer.objects.active = arm
	bpy.ops.export_scene.gltf(
		filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True,
		export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
		export_def_bones=False, export_anim_single_armature=True, export_cameras=False, export_lights=False,
		export_skins=True, export_morph=False)
	print("EXPORTED", path, os.path.getsize(path) // 1024, "KB")


def main():
	argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
	wids = list(bw.WEAPONS.keys())
	if "--only" in argv:
		wids = argv[argv.index("--only") + 1].split(",")
	os.makedirs(OUT, exist_ok=True)
	os.makedirs(BUILD, exist_ok=True)
	for o in list(bpy.data.objects):
		bpy.data.objects.remove(o, do_unlink=True)
	bpy.context.scene.render.fps = FPS
	arm = build_armature()
	arms = build_arms(arm)
	made = make_actions(arm, wids)
	print("CLIPS", len(made))
	if "--only" not in argv:
		export(arm, arms, os.path.join(OUT, "fp_arms.glb"))
	use_exports = "--use-exported-weapons" in argv
	guns = attach_guns(arm, wids, use_exports)
	if "--no-preview" not in argv:
		preview(arm, made, guns, wids, use_exports)
	showreel(arm, made, guns, wids)
	bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BUILD, "fp_arms.blend"))
	print("FP DONE")


if __name__ == "__main__":
	main()
