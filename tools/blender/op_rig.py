"""Operator skeleton and a small posing toolkit (forward kinematics, two-bone IK, hands on the gun).

The character faces +Y, up is +Z and its right side is +X (in Godot: faces -Z, right is +X).
Rotations given as Euler angles are in degrees, in armature space:
	x = pitch (positive tilts a vertical bone backward, raises a forward-pointing one),
	y = roll (positive tilts the top toward +X, the character's right),
	z = yaw (positive turns toward the character's left).
"""
import math
import bpy
from mathutils import Vector, Matrix, Quaternion, Euler


def V(x, y, z):
	return Vector((x, y, z))


def E(x=0.0, y=0.0, z=0.0):
	"""Armature-space rotation: roll (Y) first, then pitch (X), then yaw (Z)."""
	return Euler((math.radians(x), math.radians(y), math.radians(z)), "YXZ").to_quaternion()


def frame_from(y_axis, z_hint, origin):
	"""Bone-style frame: Y along y_axis, Z as close as possible to z_hint."""
	y = y_axis.normalized()
	z = (z_hint - y * z_hint.dot(y)).normalized()
	x = y.cross(z).normalized()
	m = Matrix.Identity(4)
	m.col[0] = (x.x, x.y, x.z, 0.0)
	m.col[1] = (y.x, y.y, y.z, 0.0)
	m.col[2] = (z.x, z.y, z.z, 0.0)
	m.col[3] = (origin.x, origin.y, origin.z, 1.0)
	return m


def mirror_x(p):
	return (-p[0], p[1], p[2])


# name, head, tail, parent, connected, roll hint (the bone's Z axis points toward it)
_RIGHT = [
	("shoulder_r", (0.025, 0.0, 1.39), (0.165, -0.015, 1.405), "chest", False, (0, 1, 0)),
	("upper_arm_r", (0.165, -0.015, 1.405), (0.374, 0.008, 1.205), "shoulder_r", True, (0, 1, 0)),
	("forearm_r", (0.374, 0.008, 1.205), (0.546, 0.06, 1.017), "upper_arm_r", True, (0, 1, 0)),
	("hand_r", (0.546, 0.06, 1.017), (0.606, 0.078, 0.952), "forearm_r", True, (-1, 0, 0)),
	("thigh_r", (0.09, 0.0, 0.92), (0.095, 0.015, 0.5), "hips", False, (0, 1, 0)),
	("shin_r", (0.095, 0.015, 0.5), (0.095, -0.01, 0.085), "thigh_r", True, (0, 1, 0)),
	("foot_r", (0.095, -0.01, 0.085), (0.095, 0.115, 0.025), "shin_r", True, (0, 0, 1)),
	("toe_r", (0.095, 0.115, 0.025), (0.095, 0.185, 0.02), "foot_r", True, (0, 0, 1)),
]

SKELETON = [
	("hips", (0, 0, 0.95), (0, 0, 1.05), None, False, (0, -1, 0)),
	("spine", (0, 0, 1.05), (0, -0.01, 1.2), "hips", True, (0, -1, 0)),
	("chest", (0, -0.01, 1.2), (0, -0.01, 1.43), "spine", True, (0, -1, 0)),
	("neck", (0, -0.01, 1.43), (0, 0.0, 1.53), "chest", True, (0, -1, 0)),
	("head", (0, 0.0, 1.53), (0, 0.0, 1.75), "neck", True, (0, -1, 0)),
]
for _b in _RIGHT:
	SKELETON.append(_b)
for _b in _RIGHT:
	_name = _b[0][:-2] + "_l"
	_parent = _b[3][:-2] + "_l" if _b[3].endswith("_r") else _b[3]
	_hint = (-_b[5][0], _b[5][1], _b[5][2])
	SKELETON.append((_name, mirror_x(_b[1]), mirror_x(_b[2]), _parent, _b[4], _hint))

# Bones under the aim layer in the game (the locomotion keeps hips, spine and legs).
UPPER = ["chest", "neck", "head", "shoulder_l", "upper_arm_l", "forearm_l", "hand_l",
		 "shoulder_r", "upper_arm_r", "forearm_r", "hand_r", "weapon"]


# ---------------------------------------------------------------- hands on the gun
# The gun frame: origin in the centre of the right fist on the pistol grip, Y along the barrel,
# Z up, X to the right. Hand frames below are given in that gun frame.

def _hand(wrist, direction, palm):
	return frame_from(Vector(direction), Vector(palm), Vector(wrist))


# Right hand closed on the pistol grip: palm toward the grip (-X), knuckles forward and down.
GRIP_R = _hand((0.042, -0.028, 0.036), (-0.3, 0.55, -0.75), (-1, 0, 0.1))
# Left hand under the handguard of a long gun, palm up and slightly right.
FORE_L = _hand((-0.035, 0.195, -0.03), (0.45, 0.85, 0.2), (0.35, 0.0, 1.0))
# Left hand wrapped around the right hand on a pistol.
CUP_L = _hand((-0.07, -0.035, -0.02), (0.6, 0.6, -0.45), (1.0, 0.0, 0.15))


def build_armature(name="Armature"):
	"""Creates the armature object (rest pose: A-pose) with a weapon bone in the right hand."""
	arm = bpy.data.armatures.new(name)
	obj = bpy.data.objects.new(name, arm)
	bpy.context.scene.collection.objects.link(obj)
	bpy.context.view_layer.objects.active = obj
	bpy.ops.object.mode_set(mode="EDIT")
	eb = arm.edit_bones
	for bname, head, tail, parent, connected, hint in SKELETON:
		b = eb.new(bname)
		b.head = head
		b.tail = tail
		b.align_roll(Vector(hint))
		if parent:
			b.parent = eb[parent]
			b.use_connect = connected
	hand = eb["hand_r"].matrix.copy()
	w = hand @ GRIP_R.inverted()
	b = eb.new("weapon")
	b.head = w.translation
	b.tail = w.translation + w.col[1].xyz * 0.2
	b.align_roll(w.col[2].xyz)
	b.parent = eb["hand_r"]
	b.use_deform = False
	bpy.ops.object.mode_set(mode="OBJECT")
	for pb in obj.pose.bones:
		pb.rotation_mode = "QUATERNION"
	return obj


class Rig:
	"""Armature-space pose solver. Bones are posed parents first; `basis()` gives Blender's local pose."""

	def __init__(self, obj):
		self.obj = obj
		bones = obj.data.bones
		self.rest = {b.name: b.matrix_local.copy() for b in bones}
		self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
		self.length = {b.name: b.length for b in bones}
		self.rel = {}
		for b in bones:
			p = self.parent[b.name]
			self.rel[b.name] = self.rest[p].inverted() @ self.rest[b.name] if p else self.rest[b.name].copy()
		self.M = {}

	def reset(self):
		self.M = {}

	def P(self, n):
		"""Where bone n is if it has no local rotation (follows its posed parent)."""
		p = self.parent[n]
		return self.M[p] @ self.rel[n] if p else self.rel[n].copy()

	def head(self, n):
		return self.M[n].translation.copy()

	def tail(self, n):
		return self.M[n] @ Vector((0.0, self.length[n], 0.0))

	def axis(self, n, i):
		return self.M[n].col[i].xyz.normalized()

	def _place(self, n, rot3, origin):
		m = rot3.to_4x4()
		m.translation = origin
		self.M[n] = m

	def fk(self, n, q=None):
		"""Rotates bone n by q (armature space) about its head, on top of its parent's motion."""
		P = self.P(n)
		if q is None:
			self.M[n] = P
			return
		self._place(n, q.to_matrix() @ P.to_3x3(), P.translation)

	def absolute(self, n, q):
		"""Gives bone n the armature-space orientation q @ rest, at the head its parent puts it."""
		P = self.P(n)
		self._place(n, q.to_matrix() @ self.rest[n].to_3x3(), P.translation)

	def root(self, n, pos, q):
		self._place(n, q.to_matrix() @ self.rest[n].to_3x3(), Vector(pos))

	def aim(self, n, direction, twist=0.0):
		"""Swings bone n (smallest rotation) so its Y axis points along `direction`."""
		P = self.P(n)
		d = direction.normalized()
		q = P.col[1].xyz.normalized().rotation_difference(d)
		if twist:
			q = Quaternion(d, math.radians(twist)) @ q
		self._place(n, q.to_matrix() @ P.to_3x3(), P.translation)

	def frame(self, n, m):
		"""Bone n takes the orientation of frame m (Y along the bone), at the head its parent puts it."""
		P = self.P(n)
		self._place(n, m.to_3x3(), P.translation)

	def ik(self, upper, lower, target, pole):
		"""Two-bone IK: the end of `lower` toward target, the middle joint bent toward pole."""
		s = self.P(upper).translation
		a = self.length[upper]
		b = self.length[lower]
		dv = target - s
		d = min(max(dv.length, abs(a - b) + 1e-4), a + b - 1e-4)
		u = dv.normalized()
		n = pole - u * pole.dot(u)
		if n.length < 1e-6:
			n = Vector((0, 0, 1)) - u * u.z
		n.normalize()
		ca = (a * a + d * d - b * b) / (2 * a * d)
		sa = math.sqrt(max(0.0, 1.0 - ca * ca))
		mid = s + u * (a * ca) + n * (a * sa)
		self.aim(upper, mid - s)
		self.aim(lower, s + u * d - mid)

	def basis(self, n):
		p = self.parent[n]
		if p:
			return self.rel[n].inverted() @ self.M[p].inverted() @ self.M[n]
		return self.rest[n].inverted() @ self.M[n]

	def apply(self):
		"""Writes the solved pose into the armature's pose bones."""
		for n, pb in self.obj.pose.bones.items():
			if n not in self.M:
				self.M[n] = self.P(n)
		for n, pb in self.obj.pose.bones.items():
			b = self.basis(n)
			q = b.to_quaternion()
			prev = pb.rotation_quaternion
			if q.dot(prev) < 0.0:
				q.negate()
			pb.rotation_quaternion = q
			pb.location = b.translation if self.parent[n] is None else Vector()


# ---------------------------------------------------------------- arms and legs

def arm_to(rig, side, hand_frame, pole):
	"""Shoulder follows a little, the arm reaches the wrist of hand_frame, the hand takes its orientation."""
	sh, up, fo, ha = "shoulder_" + side, "upper_arm_" + side, "forearm_" + side, "hand_" + side
	P = rig.P(sh)
	wrist = hand_frame.translation
	reach = (wrist - P.translation)
	rest_dir = P.col[1].xyz.normalized()
	# Clavicle: up to 12 degrees toward the hand.
	q = rest_dir.rotation_difference((rest_dir + reach.normalized() * 0.22).normalized())
	rig._place(sh, q.to_matrix() @ P.to_3x3(), P.translation)
	rig.ik(up, fo, wrist, pole)
	# Forearm takes half of the hand's twist about the forearm axis.
	f = rig.M[fo].to_3x3()
	h = hand_frame.to_3x3()
	rel = (f.inverted() @ h).to_quaternion()
	swing_twist = rel.to_swing_twist("Y")
	twist = swing_twist[1]
	rig._place(fo, f @ Quaternion((0, 1, 0), twist * 0.5).to_matrix(), rig.M[fo].translation)
	rig.frame(ha, hand_frame)
	if side == "r":
		rig.fk("weapon")


def leg_to(rig, side, ankle, foot_q, toe_q, pole):
	rig.ik("thigh_" + side, "shin_" + side, ankle, pole)
	rig.absolute("foot_" + side, foot_q)
	rig.absolute("toe_" + side, toe_q)


# Rest offsets used to place the feet (right side; mirrored for the left).
ANKLE = V(0.095, -0.01, 0.085)
BALL = V(0.095, 0.115, 0.025)
HEEL = V(0.095, -0.05, 0.0)


def foot_place(side, shift, pitch, yaw=0.0, home_turn=0.0):
	"""Ankle position for a foot moved by `shift` (flat-foot displacement), pitched about the ball
	(pitch < 0, heel up) or the heel (pitch > 0, toe up), and turned by `yaw` about its heel.
	home_turn turns the foot's home spot about the body's vertical axis (hips turned)."""
	sx = 1.0 if side == "r" else -1.0
	ankle = V(ANKLE.x * sx, ANKLE.y, ANKLE.z)
	ball = V(BALL.x * sx, BALL.y, BALL.z)
	heel = V(HEEL.x * sx, HEEL.y, HEEL.z)
	q = E(pitch, 0, yaw)
	pivot = ball if pitch < 0 else heel
	turn = E(0, 0, yaw)
	home = E(0, 0, home_turn) @ heel
	pivot_w = home + shift + turn @ (pivot - heel)
	return pivot_w + q @ (ankle - pivot), q
