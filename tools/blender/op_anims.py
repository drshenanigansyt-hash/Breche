"""Operator animations, computed pose by pose with the toolkit in op_rig.py.

A clip is a function of time returning a pose description (a dict); `solve()` turns it into bone
transforms. Locomotion clips are in place: the game moves the body. All loops end on their first pose.
"""
import math
from mathutils import Vector, Matrix, Quaternion
from op_rig import V, E, Rig, arm_to, leg_to, foot_place, GRIP_R, FORE_L, CUP_L

FPS = 30
CHEST_HEAD = V(0.0, -0.01, 1.2)
BLADE = -14.0  # rifle stance: left shoulder forward


def smooth(u):
	u = min(max(u, 0.0), 1.0)
	return u * u * (3.0 - 2.0 * u)


def lerp(a, b, u):
	return a + (b - a) * u


def wave(t, period, phase=0.0):
	return math.sin(math.tau * (t / period + phase))


def gun_matrix(pos, euler):
	m = E(*euler).to_matrix().to_4x4()
	m.translation = Vector(pos)
	return m


def about(pivot, q):
	"""Rotation q about a point, as a 4x4 matrix."""
	return Matrix.Translation(pivot) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pivot)


# ---------------------------------------------------------------- pose description
# keys: hips (pos), hips_e, spine_e, chest_e, neck_e, head_e (euler degrees),
#   gun: ("chest", matrix, ref_chest_euler) carried by the chest | ("world", matrix)
#   left: "fore" | "cup" | ("gun", frame in gun space) | ("world", frame)
#   feet: {"r": ("gait", shift, pitch, yaw) | ("ankle", pos, foot_euler, toe_euler)}
#   poles: knee_r, knee_l, elbow_r, elbow_l (vectors)

def base_pose():
	return {
		"hips": V(0, 0, 0.93), "hips_e": (0, 0, 0), "spine_e": (0, 0, 0), "chest_e": (0, 0, BLADE),
		"neck_e": (-6, 0, 7), "head_e": (-4, 6, 7),
		"gun": ("chest", rifle_gun(0.0), (0, 0, BLADE)), "left": "fore",
		"feet": {"r": ("gait", V(0.02, -0.06, 0), 0.0, -10.0), "l": ("gait", V(-0.02, 0.08, 0), 0.0, 6.0)},
		"elbow_r": V(1.0, -0.3, -0.9), "elbow_l": V(-0.7, -0.1, -1.0),
	}


def rifle_gun(pitch):
	"""Gun frame for a shouldered rifle aimed `pitch` degrees up, valid for an upright bladed chest."""
	g = gun_matrix((0.07, 0.29, 1.385), (0, 0, 0))
	return about(V(0.12, 0.04, 1.41), E(pitch * 0.6)) @ g


def pistol_gun(pitch):
	g = gun_matrix((0.02, 0.45, 1.4), (0, 0, 0))
	return about(V(0.0, 0.0, 1.42), E(pitch * 0.6)) @ g


def low_ready(swing=0.0):
	return gun_matrix((0.03, 0.27, 1.06 + swing * 0.03), (-38 + swing * 6, 0, 32))


def solve(rig, p):
	rig.reset()
	rig.root("hips", p["hips"], E(*p["hips_e"]))
	rig.fk("spine", E(*p["spine_e"]))
	rig.fk("chest", E(*p["chest_e"]))
	rig.fk("neck", E(*p["neck_e"]))
	rig.fk("head", E(*p["head_e"]))
	g = p["gun"]
	if g[0] in ("chest", "mix"):
		ref = about(CHEST_HEAD, E(*g[2])) @ rig.rest["chest"]
		G = rig.M["chest"] @ ref.inverted() @ g[1]
		if g[0] == "mix":
			G = blend_frames(g[4], [(0.0, G), (1.0, g[3])])
	else:
		G = g[1]
	arm_to(rig, "r", G @ GRIP_R, p["elbow_r"])
	left = p["left"]
	if left == "fore":
		L = G @ FORE_L
	elif left == "cup":
		L = G @ CUP_L
	elif left[0] == "gun":
		L = G @ left[1]
	elif left[0] == "mix":
		L = blend_frames(left[2], [(0.0, G @ FORE_L), (1.0, left[1])])
	else:
		L = left[1]
	arm_to(rig, "l", L, p["elbow_l"])
	turn = p.get("turn", 0.0)
	fwd = E(0, 0, p["hips_e"][2]) @ V(0, 1, 0)
	for side in ("r", "l"):
		f = p["feet"][side]
		sx = 1.0 if side == "r" else -1.0
		pole = p.get("knee_" + side, fwd + E(0, 0, p["hips_e"][2]) @ V(sx * 0.15, 0, 0))
		if f[0] == "gait":
			ankle, q = foot_place(side, f[1], f[2], f[3] + turn, turn)
			toe = E(max(f[2], 0.0), 0, f[3] + turn)
			leg_to(rig, side, ankle, q, toe, pole)
		else:
			leg_to(rig, side, f[1], E(*f[2]), E(*f[3]), pole)
	rig.apply()


# ---------------------------------------------------------------- locomotion

def gait(t, T, vel, stance, step_h, hips_h, bob, sway, turn=0.0, run=False, back_shift=0.0):
	"""Feet and hips for a cycle of length T at velocity vel (x right, y forward), feet in phase opposition.
	`turn`: the hips face that many degrees toward the left of the aim (side steps)."""
	speed = vel.length
	d = vel.normalized() if speed > 1e-6 else V(0, 1, 0)
	D = speed * T * stance
	f_rel = d.dot(E(0, 0, turn) @ V(0, 1, 0))
	roll_scale = f_rel if f_rel >= 0.0 else 0.5 * f_rel
	toe_off = -32.0 if run else -24.0
	feet = {}
	for side, off in (("r", 0.0), ("l", 0.5)):
		sx = 1.0 if side == "r" else -1.0
		ph = (t / T + off) % 1.0
		centre = V(0, back_shift, 0)
		if ph < stance:
			u = ph / stance
			shift = centre + d * (D * (0.5 - u))
			lift = 0.0
			if u < 0.18:
				pitch = lerp(12.0, 0.0, smooth(u / 0.18))
			elif u > 0.62:
				pitch = lerp(0.0, toe_off, smooth((u - 0.62) / 0.38))
			else:
				pitch = 0.0
		else:
			u = (ph - stance) / (1.0 - stance)
			shift = centre + d * (D * (-0.5 + smooth(u)))
			lift = step_h * math.sin(math.pi * u) ** 0.8
			pitch = lerp(toe_off, 12.0, smooth(u))
		feet[side] = ("gait", shift + V(0, 0, lift), pitch * roll_scale, sx * -6.0)
	# Hips: two bumps per cycle (highest at mid-stance when walking, lowest when running).
	phase = t / T - stance * 0.5
	h = hips_h + (-1.0 if run else 1.0) * bob * math.cos(math.tau * 2.0 * phase)
	x = sway * math.cos(math.tau * phase)
	yaw = 5.0 * f_rel * math.sin(math.tau * phase)
	roll = -3.0 * math.cos(math.tau * phase)
	return feet, V(x, 0, h), yaw, roll


def loco_clip(vel, T, stance, step_h, hips_h, bob, sway, lean, run=False, turn=0.0, crouch=False, back_shift=0.0):
	def clip(t):
		p = base_pose()
		feet, hips, yaw, roll = gait(t, T, vel, stance, step_h, hips_h, bob, sway, turn, run,
									 back_shift - (0.03 if crouch else 0.0))
		p["feet"] = feet
		p["turn"] = turn
		p["hips"] = hips
		if crouch:
			p["hips_e"] = (-16.0, roll * 0.5, yaw + turn)
			p["spine_e"] = (13.0, -roll * 0.3, -yaw * 1.6 - turn)
		else:
			p["hips_e"] = (lean, roll, yaw + turn)
			p["spine_e"] = (-lean * 0.8, -roll * 0.6, -yaw * 1.6 - turn)
		bounce = math.cos(math.tau * 2.0 * (t / T))
		p["chest_e"] = (bounce * (1.5 if run else 0.6), 0, BLADE)
		return p
	return clip


def idle(t):
	p = base_pose()
	b = wave(t, 2.0)
	p["hips"] = V(0.0, 0.0, 0.925 + 0.004 * b)
	p["chest_e"] = (1.2 * b, 0, BLADE)
	p["head_e"] = (-4 + 1.5 * wave(t, 2.0, 0.3), 6, 7 + 2.0 * wave(t, 2.0, 0.1))
	p["feet"] = {"r": ("gait", V(0.03, -0.07, 0), 0.0, -14.0), "l": ("gait", V(-0.03, 0.09, 0), 0.0, 8.0)}
	return p


def crouch_idle(t):
	p = base_pose()
	b = wave(t, 2.0)
	p["hips"] = V(0.0, -0.04, 0.6 + 0.004 * b)
	p["hips_e"] = (-16.0, 0, 0)
	p["spine_e"] = (13.0, 0, 0)
	p["chest_e"] = (1.0 * b, 0, BLADE)
	p["feet"] = {"r": ("gait", V(0.05, -0.16, 0), -18.0, -12.0), "l": ("gait", V(-0.04, 0.12, 0), 0.0, 6.0)}
	p["knee_r"] = V(0.25, 1.0, -0.2)
	p["knee_l"] = V(-0.2, 1.0, 0.3)
	return p


def sprint(t):
	T = 0.62
	p = loco_clip(V(0, 5.4, 0), T, 0.3, 0.2, 0.86, 0.025, 0.012, -9.0, run=True, back_shift=-0.12)(t)
	swing = wave(t, T, 0.25)
	p["gun"] = ("chest", low_ready(swing), (0, 0, 0))
	p["chest_e"] = (-6.0, 0, 8.0 * swing)
	p["neck_e"] = (4.0, 0, -4.0 * swing)
	p["head_e"] = (6.0, 0, -4.0 * swing)
	p["elbow_r"] = V(0.8, -0.6, -0.8)
	p["elbow_l"] = V(-0.8, -0.4, -0.8)
	return p


# ---------------------------------------------------------------- aim poses (upper body layer)

def aim_clip(pitch, lean, pistol=False):
	def clip(t):
		p = base_pose()
		b = wave(t, 1.0)
		p["hips"] = V(0, 0, 0.925)
		if pistol:
			p["chest_e"] = (pitch * 0.4 + 0.5 * b, lean * 20.0, -4.0)
			p["neck_e"] = (pitch * 0.3, lean * 5.0, 2.0)
			p["head_e"] = (pitch * 0.3, lean * 4.0, 2.0)
			p["gun"] = ("chest", pistol_gun(pitch), (0, 0, -4.0))
			p["left"] = "cup"
			p["elbow_r"] = V(0.9, -0.2, -1.0)
			p["elbow_l"] = V(-0.9, -0.2, -1.0)
		else:
			p["chest_e"] = (pitch * 0.4 + 0.6 * b, lean * 20.0, BLADE)
			p["neck_e"] = (pitch * 0.28 - 6.0, lean * 4.0, 7.0)
			p["head_e"] = (pitch * 0.32 - 4.0, 6.0 + lean * 4.0, 7.0)
			p["gun"] = ("chest", rifle_gun(pitch), (0, 0, BLADE))
		return p
	return clip


# ---------------------------------------------------------------- actions

def keyed(t, keys):
	"""Interpolates a list of (time, value) with smoothstep; values are numbers, tuples or Vectors."""
	if t <= keys[0][0]:
		return keys[0][1]
	for (t0, a), (t1, b) in zip(keys, keys[1:]):
		if t <= t1:
			u = smooth((t - t0) / max(t1 - t0, 1e-6))
			if isinstance(a, tuple):
				return tuple(lerp(x, y, u) for x, y in zip(a, b))
			return lerp(a, b, u)
	return keys[-1][1]


def hand_frame(pos, direction, palm):
	from op_rig import frame_from
	return frame_from(Vector(direction), Vector(palm), Vector(pos))


def reload_rifle(t):
	p = base_pose()
	p["hips"] = V(0, 0, 0.925)
	tilt = keyed(t, [(0.0, 0.0), (0.25, 1.0), (2.05, 1.0), (2.4, 0.0)])
	g = rifle_gun(0.0)
	g = about(V(0.1, 0.25, 1.3), E(-12.0 * tilt, -25.0 * tilt, 10.0 * tilt)) @ Matrix.Translation(V(0, 0, -0.08 * tilt)) @ g
	p["gun"] = ("chest", g, (0, 0, BLADE))
	p["head_e"] = (-4 - 14 * tilt, 6 - 6 * tilt, 7)
	# Left hand, in gun space: magazine, pull, pouch (world), magwell, seat, charging handle, foregrip.
	mag = hand_frame((-0.02, 0.04, -0.17), (0.2, 0.3, 0.95), (1, 0, 0))
	pulled = hand_frame((-0.02, 0.04, -0.32), (0.2, 0.3, 0.95), (1, 0, 0))
	charge = hand_frame((-0.07, -0.13, 0.03), (0.6, 0.2, 0.4), (1, 0, 0))
	charged = hand_frame((-0.08, -0.22, 0.03), (0.6, 0.2, 0.4), (1, 0, 0))
	fore = FORE_L
	keys = [(0.0, fore), (0.3, mag), (0.55, pulled), (0.95, "pouch"), (1.25, pulled), (1.5, mag), (1.62, mag),
			(1.85, charge), (2.0, charged), (2.4, fore)]
	pouch = hand_frame((-0.08, 0.08, -0.38), (0.1, 0.2, 1.0), (1, 0, 0))
	frames = [(k, pouch if v == "pouch" else v) for k, v in keys]
	p["left"] = ("gun", blend_frames(t, frames))
	p["elbow_l"] = V(-0.8, -0.3, -0.8)
	return p


def blend_frames(t, keys):
	if t <= keys[0][0]:
		return keys[0][1]
	for (t0, a), (t1, b) in zip(keys, keys[1:]):
		if t <= t1:
			u = smooth((t - t0) / max(t1 - t0, 1e-6))
			loc = a.translation.lerp(b.translation, u)
			q = a.to_quaternion().slerp(b.to_quaternion(), u)
			m = q.to_matrix().to_4x4()
			m.translation = loc
			return m
	return keys[-1][1]


def reload_pistol(t):
	p = aim_clip(-25.0, 0.0, True)(0.0)
	tilt = keyed(t, [(0.0, 0.0), (0.2, 1.0), (1.35, 1.0), (1.6, 0.0)])
	g = pistol_gun(-25.0 * (1 - tilt))
	g = Matrix.Translation(V(0.0, -0.12 * tilt, -0.1 * tilt)) @ about(V(0.02, 0.45, 1.4), E(10.0 * tilt, -20.0 * tilt, 0)) @ g
	p["gun"] = ("chest", g, (0, 0, -4.0))
	belt = hand_frame((-0.2, -0.35, -0.38), (0.1, 0.3, -1.0), (1, 0, 0))
	under = hand_frame((-0.01, -0.06, -0.2), (0.1, 0.25, 1.0), (1, 0, 0))
	seat = hand_frame((-0.01, -0.06, -0.13), (0.1, 0.25, 1.0), (1, 0, 0))
	slide = hand_frame((-0.03, 0.03, 0.07), (0.5, 0.1, 0.6), (0.4, 0, -1))
	racked = hand_frame((-0.03, -0.05, 0.07), (0.5, 0.1, 0.6), (0.4, 0, -1))
	keys = [(0.0, CUP_L), (0.4, belt), (0.7, under), (0.85, seat), (1.05, slide), (1.2, racked), (1.6, CUP_L)]
	p["left"] = ("gun", blend_frames(t, keys))
	p["head_e"] = (-10 * tilt, 0, 2)
	return p


def throw(t):
	p = base_pose()
	p["hips"] = V(0, 0, 0.925)
	turn = keyed(t, [(0.0, 0.0), (0.3, 1.0), (0.45, -1.0), (0.7, -0.7), (0.9, 0.0)])
	p["chest_e"] = (keyed(t, [(0.0, 0.0), (0.3, 6.0), (0.5, -10.0), (0.9, 0.0)]), 0, BLADE + 22.0 * turn)
	p["neck_e"] = (-2, 0, -10.0 * turn)
	p["head_e"] = (0, 0, -8.0 * turn)
	g = low_ready(0.0)
	p["gun"] = ("chest", Matrix.Translation(V(0.12, -0.04, 0.0)) @ g, (0, 0, BLADE))
	p["elbow_r"] = V(1.0, -0.5, -0.6)
	start = hand_frame((-0.12, 0.25, 1.25), (0.3, 0.5, 0.5), (0.3, 0.2, -1))
	back = hand_frame((-0.3, -0.18, 1.62), (0.0, 0.3, 1.0), (0, 1, 0))
	release = hand_frame((-0.08, 0.5, 1.5), (0.1, 1.0, 0.3), (0, 0, -1))
	follow = hand_frame((0.08, 0.42, 1.05), (0.3, 0.6, -0.7), (-0.3, 0, -1))
	keys = [(0.0, start), (0.3, back), (0.45, release), (0.65, follow), (0.9, start)]
	p["left"] = ("world", blend_frames(t, keys))
	p["elbow_l"] = V(-1.0, -0.4, -0.4)
	return p


def melee(t):
	p = base_pose()
	p["hips"] = V(0, 0, 0.925)
	push = keyed(t, [(0.0, 0.0), (0.12, -0.4), (0.26, 1.0), (0.36, 1.0), (0.6, 0.0)])
	p["chest_e"] = (-6.0 * max(push, 0.0), 0, BLADE - 14.0 * push)
	g = rifle_gun(0.0)
	g = Matrix.Translation(V(0, 0.22 * push, 0.05 * max(push, 0.0))) @ about(V(0.07, 0.29, 1.385), E(12.0 * max(push, 0.0), 0, 0)) @ g
	p["gun"] = ("chest", g, (0, 0, BLADE))
	return p


def hit(t):
	p = base_pose()
	p["hips"] = V(0, 0, 0.925)
	k = keyed(t, [(0.0, 0.0), (0.07, 1.0), (0.35, 0.0)])
	p["chest_e"] = (7.0 * k, -3.0 * k, BLADE + 5.0 * k)
	p["head_e"] = (-4 + 10.0 * k, 6, 7 - 8.0 * k)
	p["gun"] = ("chest", about(V(0.12, 0.04, 1.41), E(6.0 * k, 0, 4.0 * k)) @ rifle_gun(0.0), (0, 0, BLADE))
	return p


def kneel_work(t):
	p = base_pose()
	b = wave(t, 2.0)
	p["hips"] = V(0.0, -0.06, 0.5 + 0.005 * b)
	p["hips_e"] = (-12.0, 0, 0)
	p["spine_e"] = (-10.0, 0, 0)
	p["chest_e"] = (-14.0 + b, 0, 0)
	p["neck_e"] = (-10.0, 0, 0)
	p["head_e"] = (-12.0, 0, 0)
	p["feet"] = {
		"r": ("ankle", V(0.11, -0.38, 0.14), (-62.0, 0, 0), (0, 0, 0)),
		"l": ("gait", V(-0.02, 0.3, 0), 0.0, 4.0),
	}
	p["knee_r"] = V(0.1, 1.0, -1.2)
	p["knee_l"] = V(-0.2, 1.0, 0.6)
	g = gun_matrix((0.24, 0.2, 0.6), (-55, 0, 6))
	p["gun"] = ("world", g)
	p["elbow_r"] = V(1.0, -0.6, -0.4)
	x = 0.04 * math.sin(math.tau * t / 1.0)
	y = 0.03 * math.cos(math.tau * t / 1.0)
	z = 0.02 * max(0.0, math.sin(math.tau * t / 0.5))
	p["left"] = ("world", hand_frame((-0.08 + x, 0.4 + y, 0.12 + z), (0.25, 1.0, -0.4), (0, 0.2, -1)))
	p["elbow_l"] = V(-1.0, -0.2, -0.5)
	return p


def stand_work(t):
	p = base_pose()
	b = wave(t, 0.8)
	p["hips"] = V(0.0, -0.02, 0.92)
	p["chest_e"] = (-8.0 + 2.0 * b, 0, -6.0)
	p["neck_e"] = (-4.0, 0, 3.0)
	p["head_e"] = (2.0, 0, 3.0)
	p["gun"] = ("world", gun_matrix((0.25, 0.1, 0.86), (-72, 0, 8)))
	p["elbow_r"] = V(1.0, -0.5, -0.3)
	push = 0.04 * max(0.0, math.sin(math.tau * t / 0.8))
	p["left"] = ("world", hand_frame((-0.08, 0.42 + push, 1.25), (0.1, 0.2, 1.0), (0, 1, 0)))
	p["elbow_l"] = V(-1.0, -0.3, -0.6)
	p["feet"] = {"r": ("gait", V(0.03, -0.12, 0), 0.0, -12.0), "l": ("gait", V(-0.02, 0.12, 0), 0.0, 4.0)}
	return p


def death_clip(forward=True):
	s = 1.0 if forward else -1.0
	def clip(t):
		p = base_pose()
		if forward:
			hips = keyed(t, [(0.0, (0, 0, 0.925)), (0.35, (0, 0.05, 0.6)), (0.7, (0, 0.12, 0.42)), (1.05, (0, 0.5, 0.16)), (1.3, (0, 0.52, 0.13))])
			hips_e = keyed(t, [(0.0, (0, 0, 0)), (0.35, (-10, 3, 5)), (0.7, (-28, 5, 8)), (1.05, (-86, 8, 12)), (1.3, (-90, 8, 12))])
			spine_e = keyed(t, [(0.0, (0, 0, 0)), (0.35, (-14, 0, 0)), (0.7, (-26, 0, 0)), (1.05, (-4, 0, 0)), (1.3, (0, 0, 0))])
			head_e = keyed(t, [(0.0, (-4, 6, 7)), (0.5, (-20, 0, 0)), (1.05, (30, 0, 40)), (1.3, (35, 0, 55))])
		else:
			hips = keyed(t, [(0.0, (0, 0, 0.925)), (0.3, (0, -0.08, 0.66)), (0.65, (0, -0.32, 0.32)), (0.95, (0, -0.46, 0.14)), (1.2, (0, -0.48, 0.12))])
			hips_e = keyed(t, [(0.0, (0, 0, 0)), (0.3, (14, -3, 0)), (0.65, (40, -5, -5)), (0.95, (86, -6, -8)), (1.2, (90, -6, -8))])
			spine_e = keyed(t, [(0.0, (0, 0, 0)), (0.3, (8, 0, 0)), (0.65, (10, 0, 0)), (0.95, (2, 0, 0)), (1.2, (0, 0, 0))])
			head_e = keyed(t, [(0.0, (-4, 6, 7)), (0.4, (18, 0, 0)), (0.95, (-25, 0, -30)), (1.2, (-20, 0, -45))])
		p["hips"] = V(*hips)
		p["hips_e"] = hips_e
		p["spine_e"] = spine_e
		p["chest_e"] = (spine_e[0] * 0.6, 0, BLADE * (1.0 - smooth(t / 0.6)))
		p["neck_e"] = (0, 0, 0)
		p["head_e"] = head_e
		hip_q = E(*hips_e)
		down = hip_q @ V(0, 0, -1)
		fwd = hip_q @ V(0, 1, 0)
		u = smooth(t / (1.05 if forward else 0.95))
		for side in ("r", "l"):
			sx = 1.0 if side == "r" else -1.0
			hip_joint = V(*hips) + hip_q @ V(sx * 0.09, 0, -0.03)
			if forward:
				# Knees fold under, then the legs stretch out behind.
				knee_ground = V(sx * 0.12, 0.1 + (0.05 if side == "r" else -0.05), 0.12)
				lying = hip_joint + down * 0.82 + V(sx * 0.05, 0, 0)
				lying.z = 0.1
				a1 = V(sx * 0.11, -0.05 if side == "r" else 0.04, 0.085)
				a2 = V(sx * 0.12, -0.32, 0.14)
				ankle = keyed(t, [(0.0, a1), (0.35, a1), (0.7, a2), (1.05, lying), (1.3, lying)])
				foot_e = keyed(t, [(0.0, (0, 0, 0)), (0.5, (-40, 0, 0)), (1.05, (-80, 0, 0)), (1.3, (-82, 0, 0))])
				p["knee_" + side] = fwd + V(sx * 0.2, 0, 0) - V(0, 0, 0.6 * u)
			else:
				a1 = V(sx * 0.11, -0.05 if side == "r" else 0.04, 0.085)
				a2 = V(sx * 0.16, 0.18 if side == "r" else 0.05, 0.085)
				lying = hip_joint + down * 0.8 + V(sx * 0.08, 0, 0)
				lying.z = 0.11
				ankle = keyed(t, [(0.0, a1), (0.3, a2), (0.65, a2), (0.95, lying), (1.2, lying)])
				foot_e = keyed(t, [(0.0, (0, 0, 0)), (0.65, (10, 0, 0)), (0.95, (70, 0, sx * -20)), (1.2, (75, 0, sx * -25))])
				p["knee_" + side] = fwd + V(sx * 0.3, 0, 0.3 * u)
			p["feet"][side] = ("ankle", ankle, foot_e, foot_e)
		# The gun drops with the right hand toward the ground beside the body; the left hand lets go.
		g_end = gun_matrix((0.45 * s, 0.75 if forward else -0.3, 0.06), (-4, 90 * s, 40))
		k = smooth((t - 0.2) / (1.0 if forward else 0.9))
		p["gun"] = ("mix", rifle_gun(0.0), (0, 0, BLADE), g_end, k)
		if forward:
			end = hand_frame((-0.35, 1.1, 0.08), (-0.3, 0.8, 0.0), (0, 0, -1))
		else:
			end = hand_frame((-0.5, -0.5, 0.06), (-0.6, -0.4, 0.0), (0, 0, 1))
		p["left"] = ("mix", end, smooth((t - 0.15) / 0.8))
		p["elbow_r"] = V(1.0, 0.0, -0.5)
		p["elbow_l"] = V(-1.0, 0.0, -0.5)
		return p
	return clip


CLIPS = [
	# name, seconds, loop, function
	("Idle", 2.0, True, idle),
	("Walk_F", 0.8, True, loco_clip(V(0, 2.0, 0), 0.8, 0.56, 0.11, 0.88, 0.012, 0.025, -3.0)),
	("Walk_B", 0.8, True, loco_clip(V(0, -2.0, 0), 0.8, 0.56, 0.1, 0.88, 0.012, 0.025, 2.0)),
	("Walk_L", 0.8, True, loco_clip(V(-2.0, 0, 0), 0.8, 0.56, 0.1, 0.88, 0.01, 0.015, 0.0, turn=40.0)),
	("Walk_R", 0.8, True, loco_clip(V(2.0, 0, 0), 0.8, 0.56, 0.1, 0.88, 0.01, 0.015, 0.0, turn=-40.0)),
	("Jog_F", 0.68, True, loco_clip(V(0, 3.6, 0), 0.68, 0.38, 0.17, 0.85, 0.022, 0.015, -6.0, run=True)),
	("Jog_B", 0.68, True, loco_clip(V(0, -3.6, 0), 0.68, 0.4, 0.15, 0.85, 0.02, 0.015, 4.0, run=True)),
	("Jog_L", 0.68, True, loco_clip(V(-3.6, 0, 0), 0.68, 0.4, 0.15, 0.85, 0.02, 0.012, -2.0, run=True, turn=50.0)),
	("Jog_R", 0.68, True, loco_clip(V(3.6, 0, 0), 0.68, 0.4, 0.15, 0.85, 0.02, 0.012, -2.0, run=True, turn=-50.0)),
	("Sprint", 0.62, True, sprint),
	("Crouch_Idle", 2.0, True, crouch_idle),
	("Crouch_F", 0.85, True, loco_clip(V(0, 1.75, 0), 0.85, 0.62, 0.08, 0.6, 0.008, 0.02, 0.0, crouch=True)),
	("Crouch_B", 0.85, True, loco_clip(V(0, -1.75, 0), 0.85, 0.62, 0.08, 0.6, 0.008, 0.02, 0.0, crouch=True)),
	("Crouch_L", 0.85, True, loco_clip(V(-1.75, 0, 0), 0.85, 0.62, 0.08, 0.6, 0.008, 0.015, 0.0, crouch=True, turn=35.0)),
	("Crouch_R", 0.85, True, loco_clip(V(1.75, 0, 0), 0.85, 0.62, 0.08, 0.6, 0.008, 0.015, 0.0, crouch=True, turn=-35.0)),
	("Kneel_Work", 2.0, True, kneel_work),
	("Stand_Work", 1.6, True, stand_work),
	("Reload", 2.4, False, reload_rifle),
	("Reload_Pistol", 1.6, False, reload_pistol),
	("Throw", 0.9, False, throw),
	("Melee", 0.6, False, melee),
	("Hit", 0.35, False, hit),
	("Death_F", 1.3, False, death_clip(True)),
	("Death_B", 1.2, False, death_clip(False)),
]
for _pn, _pitch in (("D", -60.0), ("M", 0.0), ("U", 60.0)):
	for _ln, _lean in (("L", -1.0), ("C", 0.0), ("R", 1.0)):
		CLIPS.append(("Aim_%s_%s" % (_ln, _pn), 1.0, True, aim_clip(_pitch, _lean)))
		CLIPS.append(("PAim_%s_%s" % (_ln, _pn), 1.0, True, aim_clip(_pitch, _lean, True)))
