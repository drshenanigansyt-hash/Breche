"""Builds Brèche's seven weapons in Blender, bakes their textures and exports them to assets/breche/w_<id>.glb.

Run from the project root (no Blender window, the bake uses the GPU when Cycles finds one):
	"C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --factory-startup
		--python tools/blender/build_weapons.py [-- id id ...] [--no-preview] [--no-bake]
--update-scene rebuilds the selected collections within the saved weapons scene.

Gun frame (the same as the operator's weapon bone): origin in the centre of the right fist closed on the
pistol grip, +Y along the barrel, +Z up, +X to the right. Exported, the barrel points along Godot's -Z.
Each gun holds empties "Muzzle_<id>", "Sight_<id>" (on the line of sight) and "Eject_<id>" (ejection port),
and moving parts under the empties "Mag_<id>" (magazine, shell or cylinder) and "Action_<id>" (slide,
pump, bolt or hammer). Their vertices are in gun space: the empties sit at the origin.
The parts are modelled with gunkit (profiles, lofts, lathes, boolean cuts), then baked into one texture set
per gun (gunkit.bake_gun). WEAPONS lists what the first-person animations need (tools/blender/build_fp.py).
"""
import bpy
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector, Matrix
import build_models as bm
import gunkit as gk
from build_models import T, bezier, text_mesh
from gunkit import K, cut, fillet, rrect, rtrap

ROOT = bm.ROOT
OUT = bm.OUT
BUILD = bm.BUILD
TEX = os.path.join(BUILD, "gun_textures")
W = {}


def materials():
	"""The looks guns are made of (gunkit.look: colour, metal, roughness, edge wear, grain)."""
	L = gk.look
	W.update({
		"black": L("W_Black", (0.024, 0.027, 0.031), 0.62, 0.41, (0.27, 0.29, 0.31), 0.94, 0.29, 0.75, "cast", bump=0.11, tone_var=0.21, wear_range=(0.16, 0.58), edge_r=0.002),
		"black2": L("W_Black2", (0.048, 0.053, 0.057), 0.45, 0.47, (0.26, 0.28, 0.29), 0.86, 0.34, 0.63, "cast", bump=0.11, wear_range=(0.22, 0.62)),
		"anod": L("W_Anod", (0.027, 0.032, 0.040), 0.87, 0.27, (0.36, 0.37, 0.39), 1.0, 0.25, 0.68, "brushed", bump=0.085, wear_range=(0.20, 0.58), edge_r=0.0018),
		"polymer": L("W_Polymer", (0.037, 0.040, 0.043), 0.0, 0.78, (0.076, 0.079, 0.081), 0.0, 0.62, 0.49, "cast", 0.7, 0.18, tone_var=0.17),
		"polystip": L("W_PolyStip", (0.025, 0.027, 0.028), 0.0, 0.76, (0.073, 0.075, 0.077), 0.0, 0.61, 0.37, "checkered", grain_scale=0.77, bump=0.64, tone_var=0.45, rough_var=0.17),
		"rubber": L("W_Rubber", (0.022, 0.022, 0.023), 0.0, 0.86, None, 0.0, 0.8, 0.0, "stipple", 0.7, 0.3, rough_var=0.05),
		"steel": L("W_Steel", (0.28, 0.285, 0.30), 0.98, 0.39, (0.55, 0.57, 0.60), 1.0, 0.24, 0.52, "brushed", bump=0.08, tone_var=0.22, wear_range=(0.19, 0.57)),
		"steeldark": L("W_SteelDark", (0.06, 0.061, 0.064), 0.75, 0.4, (0.45, 0.45, 0.46), 1.0, 0.24, 0.65, "brushed", bump=0.03),
		"bright": L("W_Bright", (0.6, 0.6, 0.61), 1.0, 0.2, None, 1.0, 0.2, 0.0, "brushed", bump=0.02),
		"stainless": L("W_Stainless", (0.137, 0.151, 0.169), 0.93, 0.46, (0.44, 0.46, 0.49), 0.99, 0.28, 0.70, "brushed", bump=0.095, rough_var=0.25, tone_var=0.21, dirt=0.56, wear_range=(0.16, 0.55), edge_r=0.0023),
		"brass": L("W_Brass", (0.7, 0.48, 0.2), 1.0, 0.3, (0.85, 0.65, 0.35), 1.0, 0.15, 0.4, "matte", bump=0.02),
		"lead": L("W_Lead", (0.3, 0.3, 0.31), 0.6, 0.55, None, 0.6, 0.5, 0.0, "cast", bump=0.05),
		"olive": L("W_Olive", (0.043, 0.059, 0.026), 0.0, 0.65, (0.09, 0.106, 0.051), 0.0, 0.53, 0.48, "cast", bump=0.13),
		"olivestip": L("W_OliveStip", (0.029, 0.042, 0.017), 0.0, 0.82, (0.076, 0.090, 0.043), 0.0, 0.57, 0.41, "checkered", grain_scale=0.8, bump=0.67, tone_var=0.43),
		"gunmetal": L("W_Gunmetal", (0.068, 0.081, 0.095), 0.86, 0.29, (0.29, 0.32, 0.36), 0.95, 0.26, 0.66, "brushed", bump=0.09, tone_var=0.24, rough_var=0.18, wear_range=(0.17, 0.58), edge_r=0.0018),
		"graphite": L("W_Graphite", (0.045, 0.049, 0.047), 0.0, 0.73, (0.079, 0.083, 0.079), 0.0, 0.58, 0.45, "cast", bump=0.15, tone_var=0.17),
		"rubber_fine": L("W_RubberFine", (0.026, 0.024, 0.023), 0.0, 0.85, grain="checkered", grain_scale=0.79, bump=0.62, dirt=0.27, rough_var=0.14, tone_var=0.38),
		"tan": L("W_Tan", (0.29, 0.214, 0.128), 0.0, 0.67, (0.49, 0.38, 0.26), 0.0, 0.50, 0.62, "cast", 0.6, 0.19, tone_var=0.18, wear_range=(0.24, 0.65)),
		"tanstip": L("W_TanStip", (0.208, 0.142, 0.071), 0.0, 0.77, (0.43, 0.32, 0.2), 0.0, 0.58, 0.35, "checkered", grain_scale=0.72, bump=0.62, tone_var=0.48),
		"wood": L("W_Wood", (0.13, 0.058, 0.026), 0.0, 0.4, (0.22, 0.11, 0.05), 0.0, 0.32, 0.45, "wood", bump=0.06, tone_var=0.18),
		"woodcheck": L("W_WoodCheckering", (0.085, 0.035, 0.014), 0.0, 0.60, (0.19, 0.077, 0.027), 0.0, 0.43, 0.32, "checkered", grain_scale=0.66, bump=0.6, tone_var=0.43),
		"blued": L("W_Blued", (0.03, 0.034, 0.045), 0.9, 0.26, (0.5, 0.5, 0.52), 1.0, 0.2, 0.75, "brushed", bump=0.03),
		"hull": L("W_ShellHull", (0.42, 0.035, 0.022), 0.0, 0.45, (0.55, 0.12, 0.08), 0.0, 0.4, 0.3, "matte", bump=0.08),
		"mark": L("W_Marking", (0.43, 0.42, 0.39), 0.0, 0.63, None, 0.0, 0.6, 0.0, "matte", dirt=0.2),
		"etched": L("W_Etched", (0.26, 0.265, 0.27), 0.62, 0.68, grain="brushed", bump=0.08, dirt=0.32, tone_var=0.18),
		"white": L("W_SightDot", (0.85, 0.85, 0.8), 0.0, 0.5, None, 0.0, 0.5, 0.0, "matte", dirt=0.0),
		"lens": L("W_Lens", (0.02, 0.05, 0.08), 0.6, 0.05, bake=False),
		"dot": L("W_Reticle", (0.2, 0.0, 0.0), 0.0, 0.3, emit=(1.0, 0.05, 0.03), strength=12.0, bake=False),
		"fiber": L("W_Fiber", (0.3, 0.1, 0.0), 0.0, 0.3, emit=(1.0, 0.45, 0.05), strength=5.0, bake=False),
		"tritium": L("W_Tritium", (0.1, 0.3, 0.1), 0.0, 0.3, emit=(0.3, 1.0, 0.4), strength=2.0, bake=False),
	})


# ---------------------------------------------------------------- shared parts

def P(mesh, name, key, c, parent, bevel=0.0, segs=2, smooth=True, angle=35.0):
	return gk.part(mesh, name, W[key].name, c, parent, bevel, segs, smooth, angle)


def grip_loft(m, top, rake, length, width, depth, steps=18, n=28, swell=0.05, flare=0.06, rounded_end=False):
	"""Pistol grip: oval sections along an axis raked back by `rake` degrees from (y, z) = top, downwards.
	Rounder at the back (palm), narrower at the front (fingers)."""
	rk = math.radians(rake)
	c0 = Vector((0.0, top[0], top[1]))
	d = Vector((0.0, -math.sin(rk), -math.cos(rk)))
	fwd = Vector((0.0, math.cos(rk), -math.sin(rk)))
	rings = []
	for i in range(steps + 1):
		t = i / steps
		p = c0 + d * (length * t)
		sw = 1.0 + swell * math.sin(math.pi * min(t / 0.85, 1.0))
		fl = 1.0 + flare * max(0.0, (t - 0.86) / 0.14)
		heel = 1.0 - 0.13 * (max(0.0, (t - 0.88) / 0.12) ** 2) if rounded_end else 1.0
		ring = []
		for k in range(n):
			a = k / n * math.tau
			ca, sa = math.cos(a), math.sin(a)
			x = math.copysign(abs(ca) ** 0.8, ca) * width / 2 * sw * fl
			if sa >= 0:
				f = (sa ** 0.85) * depth / 2 * fl
			else:
				f = -((-sa) ** 0.7) * depth / 2 * sw * fl
			ring.append(p + heel * (Vector((x, 0, 0)) + fwd * f))
		rings.append(ring)
	return m.loft(rings)


def grip_end(top, rake, length):
	rk = math.radians(rake)
	return Vector((0.0, top[0] - math.sin(rk) * length, top[1] - math.cos(rk) * length))


def loop(m, pts, t=0.0045, wx=0.009, steps=5):
	"""A flat bar bent along points in the YZ plane (trigger guards): `t` thick in the plane, `wx` wide."""
	return m.sweep(bezier(pts, steps), rrect(t, wx, min(t, wx) * 0.45, 2), up=(1, 0, 0))


def blade(m, pts):
	"""A trigger blade."""
	return m.sweep(bezier(pts, 5), rrect(0.0032, 0.0065, 0.0014, 2), up=(1, 0, 0))


def marking(c, parent, text, size, y, z, x, right=False, target=None):
	side = 1 if right else -1
	face = x - side * 0.00046 if target else x + side * 0.0003
	if right:
		mat = Matrix(((0, 0, 1, face), (1, 0, 0, y), (0, 1, 0, z), (0, 0, 0, 1)))
	else:
		mat = Matrix(((0, 0, -1, face), (-1, 0, 0, y), (0, 1, 0, z), (0, 0, 0, 1)))
	label = text_mesh(text, size, W["etched" if target else "mark"], c, parent, mat, resolution=3)
	if target:
		glyph = K()
		glyph.bm.from_mesh(label.data)
		for v in glyph.bm.verts:
			u, h, depth = v.co
			v.co = mat @ Vector((u, h, depth * 4.5 + 0.00035))
		cut(target, glyph)
	return label


def side_insert(c, parent, name, key, x, y, z, length, height, thickness=0.0018):
	"""A shallow exterior trim panel with a bevel visible at game distance."""
	return P(K().slab(rrect(length, height, min(height * 0.29, 0.003), 2, cx=y, cy=z), thickness, x=x),
			 name, key, c, parent, 0.00052, 1)


def empty(c, root, name, loc=(0, 0, 0)):
	o = bpy.data.objects.new(name, None)
	o.empty_display_size = 0.02
	c.objects.link(o)
	o.parent = root
	o.location = loc
	return o


def ridged(y0, y1, r, depth=0.0008, pitch=0.002):
	"""Lathe profile of a knurled-looking knob: rings every `pitch`."""
	out = [(y0, r - depth * 2)]
	y = y0
	while y + pitch <= y1 + 1e-6:
		out += [(y + pitch * 0.1, r), (y + pitch * 0.5, r), (y + pitch * 0.6, r - depth), (y + pitch * 0.95, r - depth)]
		y += pitch
	out.append((y1, r - depth * 2))
	return out


def curved_mag(c, parent, key, y0, y1, z_top, drop, curve, width=0.0235, ribs=True):
	"""Curved box magazine hanging from (y0..y1, z_top), `drop` long, its bottom `curve` further forward."""
	n = 10
	front = [(y1 + curve * (i / n) ** 2, z_top - drop * i / n) for i in range(n + 1)]
	back = [(y0 + curve * (i / n) ** 2 - 0.004 * i / n, z_top - drop * i / n - 0.006 * i / n) for i in range(n + 1)]
	poly = front + list(reversed(back))
	rad = [0.0] * len(poly)
	rad[n] = 0.004
	rad[n + 1] = 0.004
	body = P(K().slab(fillet(poly, rad, 3), width), "Mag", key, c, parent, 0.0025, 2)
	fb, bb = Vector(front[-1]), Vector(back[-1])
	t = (fb - bb).normalized()
	nrm = Vector((t.y, -t.x))
	if nrm.y > 0:
		nrm = -nrm
	plate = [bb - t * 0.004 + nrm * -0.004, fb + t * 0.005 + nrm * -0.004, fb + t * 0.005 + nrm * 0.011, bb - t * 0.004 + nrm * 0.011]
	P(K().slab(fillet([(p.x, p.y) for p in plate], 0.003, 2), width + 0.005), "MagPlate", key, c, parent, 0.002, 2)
	if ribs:
		rm = K()
		for s in (0.62, 0.7, 0.78):
			fy = y1 + curve * s * s
			by = y0 + curve * s * s - 0.004 * s
			z = z_top - drop * s
			rm.slab(fillet([(by + 0.002, z - 0.0015), (fy - 0.002, z - 0.0015), (fy - 0.002, z + 0.0015), (by + 0.002, z + 0.0015)], 0.001, 1), width + 0.0012)
		P(rm, "MagRibs", key, c, parent, 0.0006, 1)
	ym = (y0 + y1) / 2
	rnd = K().lathe([(ym - 0.03, 0.0027), (ym + 0.016, 0.0027), (ym + 0.027, 0.0019), (ym + 0.033, 0.0006)], loc=(0, 0, z_top + 0.003), segs=10)
	P(rnd, "TopRound", "brass", c, parent)
	return body


def pocket(obj, dims, loc, rot=(0, 0, 0)):
	"""Cuts a box-shaped pocket."""
	return cut(obj, K().box(dims, loc, rot))


def fasteners(c, parent, points, name="PanelFasteners"):
	"""Visible workshop hardware on exterior covers, in gun space."""
	rims, sockets = K(), K()
	for x, y, z, radius in points:
		side = math.copysign(1, x)
		rims.pin(x, y, z, radius, 0.0007, side, 12)
		sockets.pin(x + side * 0.00065, y, z, radius * 0.51, 0.00012, side, 6)
	P(rims, name, "steeldark", c, parent, 0.00012, 1)
	P(sockets, name + "Sockets", "black", c, parent)


def flash_hider(c, root, y0, y1, zb, key="black", r=0.0118, bore=0.0058, slots=3):
	m = K().ylathe([(y0, r * 0.75), (y0 + 0.002, r * 0.95), (y0 + 0.004, r), (y1 - 0.005, r), (y1 - 0.001, r * 0.9), (y1, r * 0.78)], z=zb, segs=28)
	o = P(m, "FlashHider", key, c, root, 0.0008, 1)
	cm = K().cyl(bore, 0.06, (0, y1, zb), (90, 0, 0), segs=16)
	for i in range(slots):
		a = i * 180.0 / slots + 90.0
		cm.box((0.04, (y1 - y0) * 0.6, 0.0026), (0, y1 - (y1 - y0) * 0.27, zb), (0, a, 0))
	cut(o, cm)
	return o


def brake(c, root, y0, y1, zb, key="black", r=0.0135, ports=3, bore=0.006):
	m = K().ylathe([(y0, r * 0.8), (y0 + 0.003, r), (y1 - 0.004, r), (y1, r * 0.86)], z=zb, segs=28)
	o = P(m, "Brake", key, c, root, 0.0008, 1)
	cm = K().cyl(bore, 0.06, (0, y1, zb), (90, 0, 0), segs=16)
	span = (y1 - y0) * 0.7
	for i in range(ports):
		y = y0 + (y1 - y0) * 0.18 + span * (i + 0.5) / ports
		cm.slab(rrect(span / ports * 0.62, r * 0.8, 0.002, 2, cx=y, cy=zb), 0.05)
	for i in range(2):
		cm.cyl(0.0022, 0.03, (0, y0 + (y1 - y0) * (0.3 + 0.3 * i), zb + 0.015), segs=10)
	cut(o, cm)
	return o


def _interp(tbl, y):
	for (y0, v0), (y1, v1) in zip(tbl, tbl[1:]):
		if y0 <= y <= y1:
			t = (y - y0) / (y1 - y0)
			return v0 + (v1 - v0) * t
	return tbl[0][1] if y < tbl[0][0] else tbl[-1][1]


# ---------------------------------------------------------------- weapons

def fa9(c, root):
	"""FA-9 assault rifle: flat-top receiver, slotted octagonal handguard, holographic sight, sand furniture."""
	zb = 0.078
	# Lower receiver, its magazine well open at the bottom.
	low = K().slab(fillet([(-0.1, 0.058), (0.142, 0.058), (0.138, 0.024), (0.142, -0.004), (0.057, -0.004), (0.057, 0.03),
						   (-0.06, 0.03), (-0.1, 0.037)], [0.002, 0.003, 0.004, 0.003, 0.003, 0.004, 0.008, 0.004], 3), 0.03)
	lo = P(low, "Lower", "black", c, root, 0.0018, 2)
	cm = K().box((0.0245, 0.07, 0.05), (0, 0.095, -0.004))
	cm.slab(rrect(0.018, 0.009, 0.003, 2, cx=-0.075, cy=0.041), 0.004, x=-0.016)
	cut(lo, cm)
	pins = K()
	for y, z, r in ((-0.085, 0.047, 0.0034), (0.13, 0.05, 0.0034), (0.03, 0.043, 0.0022), (0.006, 0.045, 0.0022)):
		pins.pin(0.015, y, z, r, 0.002, 1).pin(-0.015, y, z, r, 0.002, -1)
	P(pins, "Pins", "steel", c, root, 0.0005, 1)
	ctl = K()
	ctl.slab(fillet([(-0.044, 0.043), (-0.022, 0.05), (-0.022, 0.055), (-0.044, 0.049)], 0.002, 2), 0.0022, x=-0.0162)
	ctl.pin(-0.0162, -0.03, 0.047, 0.004, 0.002, -1)
	ctl.pin(0.015, 0.05, 0.041, 0.0045, 0.003, 1)
	ctl.slab(fillet([(0.046, 0.047), (0.064, 0.047), (0.064, 0.055), (0.046, 0.053)], 0.0015, 2), 0.002, x=-0.0161)
	P(ctl, "Controls", "black2", c, root, 0.0006, 1)
	P(loop(K(), [(0, 0.058, 0.031), (0, 0.057, 0.008), (0, 0.048, 0.0), (0, 0.014, -0.001), (0, 0.004, 0.006)]), "Guard", "black", c, root)
	P(blade(K(), [(0, 0.032, 0.031), (0, 0.036, 0.018), (0, 0.033, 0.006)]), "Trigger", "steel", c, root)
	P(grip_loft(K(), (-0.0093, 0.035), 17, 0.125, 0.031, 0.047), "Grip", "tanstip", c, root, 0.0, 1)
	# Upper receiver: ejection port with the bolt carrier inside, dust cover open, forward assist, rail.
	up = K().loft_y([(-0.1, 0, zb, rrect(0.031, 0.042, 0.005, 3)), (0.165, 0, zb, rrect(0.031, 0.042, 0.005, 3))])
	uo = P(up, "Upper", "black", c, root, 0.0012, 1)
	pocket(uo, (0.012, 0.052, 0.017), (0.0215, 0.043, 0.08))
	P(K().ylathe([(0.0, 0.0128), (0.09, 0.0128)], x=0.0, z=0.08, segs=20), "Carrier", "steeldark", c, root)
	P(K().slab(fillet([(0.016, 0.058), (0.068, 0.058), (0.068, 0.0705), (0.016, 0.0705)], 0.0015, 1), 0.0015, x=0.0168), "DustCover", "black2", c, root, 0.0004, 1)
	P(K().slab(fillet([(-0.014, 0.071), (0.006, 0.071), (0.0, 0.093), (-0.014, 0.096)], 0.003, 2), 0.006, x=0.0165), "Deflector", "black", c, root, 0.001, 1)
	fa = K().lathe([(-0.016, 0.0045), (-0.009, 0.0048), (-0.0085, 0.0068), (0.012, 0.0068), (0.016, 0.004)], (0.0185, -0.046, 0.087), (0, 0, 23.6), segs=16)
	P(fa, "ForwardAssist", "black", c, root, 0.0005, 1)
	P(K().picatinny(-0.097, 0.162, 0.099), "Rail", "black", c, root, 0.0004, 1)
	ch = K().plate(fillet([(-0.006, -0.095), (0.006, -0.095), (0.006, -0.117), (0.023, -0.121), (0.023, -0.131), (-0.023, -0.131),
						   (-0.023, -0.121), (-0.006, -0.117)], 0.002, 2), 0.091, 0.099)
	P(ch, "ChargingHandle", "black2", c, root, 0.001, 1)
	# Handguard: octagon with slots on five faces, rail on top.
	oct_ = fillet([(0.0292 * math.cos(math.radians(22.5 + 45 * k)), 0.0292 * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)], 0.006, 2)
	hg = P(K().loft_y([(0.168, 0, zb, oct_), (0.43, 0, zb, oct_)]), "Handguard", "tan", c, root, 0.0012, 1)
	cm = K()
	for a in (0, 45, 90, 135, 180):
		for y in (0.205, 0.255, 0.305, 0.355, 0.398):
			cm.slab(rrect(0.03, 0.0075, 0.0037, 3), 0.012, x=0.027, m=T((0, y, zb), (0, a, 0)))
	cut(hg, cm)
	for s in (-1, 1):
		side_insert(c, root, "HandguardGripStrip", "rubber_fine", s * 0.0246, 0.286, zb - 0.019, 0.133, 0.007, 0.0030)
		fasteners(c, root, [(s * 0.0155, y, 0.079, 0.00265) for y in (-0.079, 0.145)], "ReceiverScrews")
	P(K().picatinny(0.172, 0.425, zb + 0.0262), "HandguardRail", "black", c, root, 0.0004, 1)
	P(K().ylathe([(0.16, 0.026), (0.162, 0.0305), (0.17, 0.0305), (0.172, 0.027)], z=zb, segs=24), "BarrelNut", "black", c, root, 0.0006, 1)
	P(K().ylathe([(0.428, 0.026), (0.43, 0.0272), (0.434, 0.0272), (0.436, 0.012)], z=zb, segs=24), "EndCap", "black", c, root, 0.0006, 1)
	qd = P(K().pin(-0.0292, 0.395, zb - 0.004, 0.0068, 0.005, -1, 16), "QD", "black", c, root, 0.0006, 1)
	cut(qd, K().pin(-0.0335, 0.395, zb - 0.004, 0.0035, 0.004, -1, 12))
	P(K().slab(fillet([(0.402, 0.1112), (0.424, 0.1112), (0.424, 0.1175), (0.404, 0.116)], 0.002, 2), 0.018), "FoldedSight", "black", c, root, 0.0008, 1)
	P(K().slab(fillet([(-0.092, 0.1062), (-0.068, 0.1062), (-0.07, 0.1128), (-0.092, 0.1128)], 0.002, 2), 0.019), "FoldedRear", "black", c, root, 0.0008, 1)
	P(K().ylathe([(0.425, 0.0098), (0.505, 0.0098)], z=zb, segs=20), "Barrel", "steeldark", c, root)
	flash_hider(c, root, 0.5, 0.548, zb)
	# Stock on its buffer tube.
	P(K().ylathe([(-0.103, 0.0152), (-0.305, 0.0152), (-0.308, 0.013)], z=0.072, segs=24), "BufferTube", "black", c, root)
	nut = P(K().ylathe([(-0.112, 0.0178), (-0.1, 0.0178)], z=0.072, segs=24), "CastleNut", "black", c, root, 0.0006, 1)
	cm = K()
	for a in (0, 90, 180, 270):
		cm.box((0.006, 0.006, 0.05), (0, -0.1, 0.072), (0, a + 45, 0))
	cut(nut, cm)
	sp = [(-0.195, 0.09), (-0.338, 0.106), (-0.338, -0.046), (-0.322, -0.05), (-0.212, 0.046), (-0.195, 0.05)]
	st = P(K().slab(fillet(sp, [0.006, 0.008, 0.004, 0.006, 0.012, 0.004], 4), 0.044), "Stock", "tan", c, root, 0.006, 3)
	cm = K().slab(fillet([(-0.236, 0.038), (-0.312, 0.038), (-0.312, -0.026)], 0.006, 3), 0.06)
	cm.slab(rrect(0.026, 0.0065, 0.003, 2, cx=-0.32, cy=0.09), 0.06)
	cut(st, cm)
	pad = P(K().slab(fillet([(-0.336, 0.107), (-0.352, 0.107), (-0.354, 0.09), (-0.354, -0.042), (-0.35, -0.051), (-0.336, -0.048)], 0.004, 2), 0.046),
			"ButtPad", "rubber", c, root, 0.003, 2)
	cm = K()
	for i in range(12):
		cm.box((0.06, 0.004, 0.0028), (0, -0.354, -0.034 + 0.011 * i))
	cut(pad, cm)
	P(K().slab(fillet([(-0.2, 0.044), (-0.228, 0.042), (-0.226, 0.036), (-0.2, 0.039)], 0.002, 2), 0.012), "StockLever", "black2", c, root, 0.0008, 1)
	for s in (-1, 1):
		P(K().slab(fillet([(-0.331, 0.096), (-0.212, 0.083), (-0.226, 0.066), (-0.331, 0.069)], 0.004, 2), 0.003, x=s * 0.0217),
		  "CheekInsert", "graphite", c, root, 0.001, 1)
	# Holographic sight: hood with a see-through window, the reticle inside.
	P(K().slab(fillet([(-0.035, 0.1052), (0.07, 0.1052), (0.07, 0.116), (-0.035, 0.117)], 0.002, 2), 0.03), "OpticBase", "anod", c, root, 0.001, 1)
	hood = K().loft_y([(-0.035, 0, 0.139, rrect(0.042, 0.05, 0.007, 3)), (0.07, 0, 0.139, rrect(0.042, 0.05, 0.007, 3))])
	ho = P(hood, "Optic", "anod", c, root, 0.0012, 1)
	cut(ho, K().loft_y([(-0.05, 0, 0.1405, rrect(0.033, 0.029, 0.004, 3)), (0.09, 0, 0.1405, rrect(0.033, 0.029, 0.004, 3))]))
	P(K().lathe([(0.0, 0.0078), (0.007, 0.0078), (0.008, 0.0068)], (0.021, 0.03, 0.124), (0, 0, -90), segs=16), "BatteryCap", "anod", c, root, 0.0005, 1)
	P(K().box((0.006, 0.004, 0.005), (-0.009, -0.036, 0.122)).box((0.006, 0.004, 0.005), (0.009, -0.036, 0.122)), "Buttons", "rubber", c, root, 0.0008, 1)
	P(K().slab(fillet([(0.0, 0.106), (0.03, 0.106), (0.03, 0.113), (0.0, 0.113)], 0.002, 2), 0.004, x=-0.0168), "OpticLever", "black2", c, root, 0.0008, 1)
	fasteners(c, root, [(s * 0.0206, y, 0.149, 0.0028) for s in (-1, 1) for y in (-0.021, 0.053)])
	P(K().box((0.034, 0.0012, 0.03), (0, 0.06, 0.1405)), "OpticGlass", "lens", c, root)
	dot = K().sphere(0.0011, (0, 0.0595, 0.139), 8)
	for a in range(8):
		v = Vector((0.0075, 0, 0))
		v.rotate(Matrix.Rotation(a * math.tau / 8, 3, "Y"))
		dot.box((0.0016, 0.0004, 0.0007), (v.x, 0.0595, 0.139 + v.z), (0, a * 45.0, 0))
	P(dot, "Reticle", "dot", c, root)
	marking(c, root, "FA-9", 0.0145, 0.1, 0.031, -0.015, target=lo)
	marking(c, root, "BRECHE ARMS  5.56", 0.0042, 0.04, 0.066, -0.0155)
	mag = empty(c, root, "Mag_fa9")
	curved_mag(c, mag, "polymer", 0.063, 0.127, 0.035, 0.18, 0.04)
	empty(c, root, "Muzzle_fa9", (0, 0.548, zb))
	empty(c, root, "Sight_fa9", (0, -0.02, 0.139))
	empty(c, root, "Eject_fa9", (0.022, 0.043, 0.082))
	empty(c, root, "Action_fa9")


def k21(c, root):
	"""K-21 bullpup carbine: one-piece olive shell, magazine behind the grip, tunnel sight on top."""
	zb = 0.082
	top = [(-0.405, 0.113), (-0.37, 0.118), (0.12, 0.118), (0.19, 0.112), (0.215, 0.1), (0.23, 0.087), (0.236, 0.078)]
	bot = [(-0.405, -0.046), (-0.37, -0.046), (-0.3, -0.02), (-0.17, 0.032), (0.07, 0.032), (0.088, 0.04), (0.2, 0.04), (0.225, 0.046), (0.236, 0.056)]
	wid = [(-0.405, 0.044), (-0.3, 0.046), (-0.17, 0.05), (0.0, 0.052), (0.2, 0.05), (0.236, 0.042)]
	ys = [-0.405, -0.398, -0.385, -0.37, -0.34, -0.3, -0.26, -0.22, -0.17, -0.13, -0.08, 0.0, 0.07, 0.088, 0.13, 0.17, 0.2, 0.215, 0.226, 0.232, 0.236]
	secs = []
	for y in ys:
		t, b, w = _interp(top, y), _interp(bot, y), _interp(wid, y)
		r = 0.012 if -0.4 < y < 0.23 else 0.009
		if y <= -0.405 or y >= 0.236:
			w, t, b = w - 0.004, t - 0.002, b + 0.002
		r = min(r, (t - b) * 0.36)
		secs.append((y, 0, (t + b) / 2, rtrap(w, w - 0.008, t - b, r, 4)))
	sh = P(K().loft_y(secs, n=40), "Shell", "olive", c, root, 0.0, 1)
	cm = K().box((0.026, 0.072, 0.03), (0, -0.135, 0.032))
	cm.box((0.014, 0.062, 0.022), (0.0265, -0.128, 0.087))
	cm.box((0.01, 0.12, 0.0055), (-0.026, 0.115, 0.1))
	cm.slab(rrect(0.03, 0.008, 0.004, 3, cx=-0.375, cy=0.095), 0.08)
	for i in range(4):
		cm.slab(rrect(0.012, 0.004, 0.0018, 2, cx=0.13 + i * 0.022, cy=0.096), 0.08)
	for sx in (1, -1):
		cm.slab(rrect(0.16, 0.05, 0.012, 4, cx=-0.265, cy=0.052), 0.004, x=sx * 0.0228)
		cm.slab(rrect(0.07, 0.02, 0.006, 3, cx=0.0, cy=0.078), 0.004, x=sx * 0.0248)
	cut(sh, cm)
	P(K().slab(fillet([(-0.075, 0.114), (0.19, 0.114), (0.212, 0.108), (0.2, 0.121), (-0.06, 0.124), (-0.075, 0.121)], 0.003, 2), 0.036),
	  "TopCover", "black2", c, root, 0.0015, 2)
	for s in (-1, 1):
		panel = P(K().slab(fillet([(-0.347, 0.075), (-0.185, 0.075), (-0.201, 0.044), (-0.323, 0.034), (-0.347, 0.042)], 0.008, 3), 0.004, x=s * 0.0211),
				  "StockInset", "anod", c, root, 0.0008, 1)
		fasteners(c, root, [(s * 0.0232, -0.326, 0.064, 0.004), (s * 0.0237, -0.205, 0.06, 0.0035)], "ShellFasteners")
		marking(c, root, "K-21", 0.014, -0.265, 0.056, s * 0.0231, right=s > 0, target=panel)
	P(K().slab(fillet([(-0.1, 0.026), (0.088, 0.026), (0.095, 0.048), (-0.092, 0.048)], [0.004, 0.006, 0.003, 0.003], 2), 0.0545),
	  "TriggerHousing", "polymer", c, root, 0.002, 2)
	P(K().ylathe([(-0.16, 0.016), (-0.095, 0.016)], x=0.008, z=0.087, segs=20), "Bolt", "steeldark", c, root)
	zc = (top[0][1] + bot[0][1]) / 2
	hh = top[0][1] - bot[0][1]
	pd = P(K().loft_y([(-0.405, 0, zc, rrect(0.046, hh + 0.003, 0.01, 4)), (-0.419, 0, zc, rrect(0.045, hh + 0.002, 0.012, 4))], n=40),
		   "ButtPad", "rubber", c, root, 0.0, 1)
	cm = K()
	for i in range(13):
		cm.box((0.06, 0.004, 0.003), (0, -0.419, -0.035 + 0.012 * i))
	cut(pd, cm)
	fe = P(K().slab(rrect(0.112, 0.032, 0.008, 3, cx=0.155, cy=0.074), 0.0535), "ForeGrip", "rubber_fine", c, root, 0.0015, 2)
	cm = K()
	for z in (0.066, 0.074, 0.082):
		cm.box((0.06, 0.1, 0.0022), (0, 0.155, z))
	cut(fe, cm)
	knob = K().lathe([(0.0, 0.0042), (0.012, 0.0042), (0.014, 0.0065), (0.023, 0.0065), (0.025, 0.005)], (-0.022, 0.14, 0.1), (0, 0, 90), segs=16)
	P(knob, "ChargeKnob", "black", c, root, 0.0005, 1)
	P(K().cyl(0.0058, 0.058, (0, 0.022, 0.052), (0, 90, 0), segs=16), "Selector", "black", c, root, 0.0008, 1)
	P(grip_loft(K(), (-0.009, 0.04), 17, 0.13, 0.032, 0.048), "Grip", "olivestip", c, root, 0.0, 1)
	P(loop(K(), [(0, 0.076, 0.04), (0, 0.072, -0.028), (0, 0.052, -0.075), (0, 0.005, -0.092), (0, -0.045, -0.088)], 0.008, 0.016, 6),
	  "GuardLoop", "olive", c, root)
	P(blade(K(), [(0, 0.036, 0.034), (0, 0.04, 0.02), (0, 0.037, 0.008)]), "Trigger", "black2", c, root)
	P(K().ylathe([(0.225, 0.0108), (0.335, 0.0108)], z=zb, segs=20), "Barrel", "steeldark", c, root)
	P(K().ylathe([(0.226, 0.017), (0.238, 0.017), (0.241, 0.013)], z=zb, segs=24), "Collar", "black", c, root, 0.0006, 1)
	brake(c, root, 0.332, 0.378, zb)
	# Tunnel sight on a raised base.
	P(K().slab(fillet([(-0.07, 0.12), (0.13, 0.12), (0.118, 0.127), (-0.058, 0.127)], 0.003, 2), 0.03), "SightBase", "black2", c, root, 0.0015, 2)
	hs = [(-0.066, 0, 0.143, rrect(0.04, 0.047, 0.01, 4)), (-0.058, 0, 0.143, rrect(0.038, 0.045, 0.009, 4)),
		  (0.115, 0, 0.143, rrect(0.038, 0.045, 0.009, 4)), (0.125, 0, 0.143, rrect(0.042, 0.05, 0.01, 4))]
	ts = P(K().loft_y(hs, n=32), "Optic", "anod", c, root, 0.0, 1)
	cut(ts, K().cyl(0.0128, 0.25, (0, 0.03, 0.143), (90, 0, 0), segs=32))
	P(K().ring([(-0.084, 0.0132), (-0.084, 0.0185), (-0.073, 0.0198), (-0.064, 0.019), (-0.064, 0.0132)], loc=(0, 0, 0.143), segs=32), "Eyecup", "rubber", c, root)
	P(K().ring([(0.124, 0.0128), (0.124, 0.019), (0.132, 0.019), (0.132, 0.0128)], loc=(0, 0, 0.143), segs=32), "Objective", "black", c, root, 0.0005, 1)
	P(K().picatinny(-0.03, 0.09, 0.1655, 0.019), "SightRail", "black", c, root, 0.0004, 1)
	P(K().lathe([(0.0, 0.0072), (0.008, 0.0072), (0.009, 0.0062)], (0.019, 0.03, 0.143), (0, 0, -90), segs=16), "Windage", "anod", c, root, 0.0005, 1)
	P(K().cyl(0.0126, 0.0012, (0, 0.12, 0.143), (90, 0, 0), segs=32), "OpticGlass", "lens", c, root)
	P(K().sphere(0.0011, (0, 0.1185, 0.143), 8).box((0.0006, 0.0005, 0.006), (0, 0.1185, 0.1375)), "Reticle", "dot", c, root)
	mag = empty(c, root, "Mag_k21")
	curved_mag(c, mag, "polymer", -0.168, -0.102, 0.03, 0.17, 0.02)
	empty(c, root, "Muzzle_k21", (0, 0.378, zb))
	empty(c, root, "Sight_k21", (0, -0.06, 0.143))
	empty(c, root, "Eject_k21", (0.03, -0.128, 0.09))
	empty(c, root, "Action_k21")


def pm45(c, root):
	"""PM-45 submachine gun: rounded receiver, vented polymer handguard, stick magazine, wire stock, reflex sight."""
	zb = 0.07
	rec = P(K().loft_y([(-0.112, 0, zb, rrect(0.032, 0.05, 0.007, 3)), (0.165, 0, zb, rrect(0.032, 0.05, 0.007, 3))]), "Receiver", "gunmetal", c, root, 0.0012, 1)
	cm = K().box((0.012, 0.046, 0.018), (0.0185, 0.045, 0.075))
	cm.box((0.01, 0.1, 0.0045), (-0.0165, 0.105, 0.08))
	cut(rec, cm)
	P(K().ylathe([(0.0, 0.0135), (0.09, 0.0135)], z=0.075, segs=20), "Bolt", "steeldark", c, root)
	P(K().picatinny(-0.09, 0.15, 0.095), "Rail", "black", c, root, 0.0004, 1)
	knob = K().lathe([(0.0, 0.0042), (0.012, 0.0042), (0.014, 0.006), (0.021, 0.006), (0.023, 0.0045)], (-0.013, 0.13, 0.08), (0, 0, 90), segs=16)
	P(knob, "ChargeKnob", "black2", c, root, 0.0005, 1)
	P(K().ylathe([(-0.12, 0.012), (-0.117, 0.0175), (-0.108, 0.0175)], z=zb, segs=24), "EndCap", "black2", c, root, 0.0006, 1)
	fp = [(-0.075, 0.047), (0.148, 0.047), (0.155, 0.084), (0.27, 0.084), (0.276, 0.075), (0.276, 0.048), (0.265, 0.04), (0.168, 0.04),
		  (0.16, 0.026), (0.148, 0.026), (0.14, 0.04), (0.104, 0.042), (0.1, 0.0), (0.05, 0.0), (0.048, 0.036), (-0.06, 0.036), (-0.075, 0.04)]
	fr = P(K().slab(fillet(fp, [0.002, 0.004, 0.006, 0.006, 0.004, 0.004, 0.005, 0.003, 0.004, 0.004, 0.004, 0.003, 0.003, 0.003, 0.003, 0.006, 0.003], 3), 0.034),
		   "Frame", "polymer", c, root, 0.002, 2)
	cm = K().box((0.0235, 0.036, 0.05), (0, 0.075, 0.0))
	for y in (0.183, 0.208, 0.233, 0.258):
		cm.slab(rrect(0.013, 0.024, 0.006, 3, cx=y, cy=0.063), 0.05)
	cut(fr, cm)
	for s in (-1, 1):
		side_insert(c, root, "ForegripTractionStrip", "rubber_fine", s * 0.0168, 0.223, 0.045, 0.080, 0.0063)
		side_insert(c, root, "ReceiverSeam", "black2", s * 0.0159, 0.052, 0.0535, 0.145, 0.0026, 0.0013)
	fasteners(c, root, [(s * 0.017, y, z, 0.0029) for s in (-1, 1) for y, z in ((0.153, 0.055), (0.268, 0.054), (-0.057, 0.043))])
	P(grip_loft(K(), (-0.009, 0.04), 15, 0.12, 0.029, 0.046), "Grip", "polystip", c, root, 0.0, 1)
	P(loop(K(), [(0, 0.048, 0.037), (0, 0.047, 0.012), (0, 0.04, 0.003), (0, 0.012, 0.002), (0, 0.004, 0.01)]), "Guard", "polymer", c, root)
	P(blade(K(), [(0, 0.03, 0.035), (0, 0.034, 0.022), (0, 0.031, 0.01)]), "Trigger", "steel", c, root)
	P(K().ylathe([(0.1, 0.0085), (0.3, 0.0085)], z=zb, segs=20), "Barrel", "steeldark", c, root)
	cmp_ = P(K().ylathe([(0.296, 0.009), (0.298, 0.0115), (0.33, 0.0115), (0.333, 0.0098)], z=zb, segs=24), "Comp", "black", c, root, 0.0008, 1)
	cm = K().cyl(0.0055, 0.05, (0, 0.333, zb), (90, 0, 0), segs=16)
	for y in (0.306, 0.315, 0.324):
		cm.cyl(0.0024, 0.03, (0, y, zb + 0.012), segs=10)
	cm.slab(rrect(0.018, 0.006, 0.002, 2, cx=0.316, cy=zb), 0.04)
	cut(cmp_, cm)
	ws = K()
	for sx in (1, -1):
		ws.sweep([(sx * 0.0135, -0.108, 0.088), (sx * 0.0135, -0.288, 0.088)], gk.oval(0.0075, 0.0075, 10))
		ws.sweep(bezier([(sx * 0.0135, -0.1, 0.05), (sx * 0.0135, -0.2, 0.042), (sx * 0.0135, -0.288, 0.036)], 4), gk.oval(0.0075, 0.0075, 10))
	P(ws, "WireStock", "black2", c, root)
	P(K().slab(fillet([(-0.282, 0.112), (-0.292, 0.112), (-0.292, 0.008), (-0.282, 0.008)], 0.003, 2), 0.04), "ButtPlate", "black2", c, root, 0.0015, 2)
	bp = P(K().slab(fillet([(-0.292, 0.114), (-0.302, 0.112), (-0.302, 0.01), (-0.292, 0.006)], 0.004, 2), 0.042), "ButtPad", "rubber", c, root, 0.002, 2)
	cm = K()
	for i in range(9):
		cm.box((0.06, 0.004, 0.0028), (0, -0.302, 0.018 + 0.011 * i))
	cut(bp, cm)
	P(K().slab(fillet([(-0.12, 0.04), (-0.106, 0.04), (-0.106, 0.098), (-0.12, 0.098)], 0.003, 2), 0.034), "StockHinge", "black2", c, root, 0.0015, 2)
	P(K().torus(0.008, 0.0018, (0, 0.258, 0.034), (0, 90, 0), 16, 6), "SlingLoop", "black2", c, root)
	# Reflex sight.
	P(K().slab(fillet([(-0.005, 0.1018), (0.05, 0.1018), (0.05, 0.108), (-0.005, 0.109)], 0.002, 2), 0.026), "OpticBase", "anod", c, root, 0.001, 1)
	hoop = bezier([(-0.0125, 0.042, 0.106), (-0.0135, 0.042, 0.124), (0, 0.042, 0.133), (0.0135, 0.042, 0.124), (0.0125, 0.042, 0.106)], 5)
	P(K().sweep(hoop, rrect(0.0045, 0.007, 0.0018, 2), up=(0, 1, 0)), "Optic", "anod", c, root)
	P(K().box((0.012, 0.016, 0.008), (0, 0.005, 0.112)), "Emitter", "anod", c, root, 0.0015, 2)
	P(K().box((0.024, 0.0012, 0.022), (0, 0.042, 0.119)), "OpticGlass", "lens", c, root)
	P(K().sphere(0.001, (0, 0.0414, 0.118), 8), "Reticle", "dot", c, root)
	marking(c, root, "PM-45", 0.013, 0.028, 0.07, -0.016, target=rec)
	mag = empty(c, root, "Mag_pm45")
	mb = P(K().slab(fillet([(0.058, 0.0375), (0.092, 0.0375), (0.092, -0.174), (0.058, -0.174)], [0.001, 0.001, 0.003, 0.003], 2), 0.021),
		   "Mag", "black2", c, mag, 0.0015, 2)
	cm = K()
	for i in range(5):
		cm.cyl(0.0018, 0.03, (0, 0.084, -0.03 - 0.024 * i), (0, 90, 0), segs=10)
	cut(mb, cm)
	rb = K()
	for z in (-0.06, -0.11):
		rb.slab(fillet([(0.062, z - 0.002), (0.088, z - 0.002), (0.088, z + 0.002), (0.062, z + 0.002)], 0.0015, 1), 0.0222)
	P(rb, "MagRibs", "black2", c, mag, 0.0006, 1)
	P(K().slab(fillet([(0.055, -0.172), (0.096, -0.172), (0.097, -0.184), (0.054, -0.184)], 0.003, 2), 0.026), "MagPlate", "polymer", c, mag, 0.002, 2)
	P(K().lathe([(0.062, 0.0025), (0.08, 0.0025), (0.088, 0.0018), (0.092, 0.0006)], loc=(0, 0, 0.04), segs=10), "TopRound", "brass", c, mag)
	empty(c, root, "Muzzle_pm45", (0, 0.333, zb))
	empty(c, root, "Sight_pm45", (0, 0.0, 0.118))
	empty(c, root, "Eject_pm45", (0.02, 0.045, 0.078))
	empty(c, root, "Action_pm45")


def cal12(c, root):
	"""Calibre 12 pump shotgun: rounded receiver, vent rib, magazine tube, ribbed pump, ghost ring, side saddle."""
	zb = 0.083
	rs = [(-0.075, 0, 0.0715, rtrap(0.038, 0.031, 0.066, 0.011, 3)), (-0.062, 0, 0.0715, rtrap(0.04, 0.034, 0.072, 0.012, 3)),
		  (0.12, 0, 0.0715, rtrap(0.04, 0.034, 0.072, 0.012, 3)), (0.13, 0, 0.0715, rtrap(0.038, 0.032, 0.068, 0.011, 3))]
	rec = P(K().loft_y(rs, n=28), "Receiver", "gunmetal", c, root, 0.0, 1)
	cm = K().box((0.012, 0.06, 0.024), (0.0225, 0.06, 0.081))
	cm.box((0.026, 0.08, 0.02), (0, 0.07, 0.0355))
	for sx in (1, -1):
		cm.box((0.004, 0.13, 0.0035), (sx * 0.0195, 0.035, 0.097))
		cm.box((0.004, 0.07, 0.0035), (sx * 0.0205, -0.03, 0.06))
	cut(rec, cm)
	P(K().picatinny(-0.068, 0.07, 0.1075, 0.02), "Rail", "black", c, root, 0.0004, 1)
	P(K().slab(fillet([(-0.068, 0.026), (0.075, 0.026), (0.08, 0.04), (-0.068, 0.04)], [0.004, 0.004, 0.002, 0.002], 2), 0.036),
	  "TriggerHousing", "polymer", c, root, 0.0015, 2)
	P(K().box((0.01, 0.052, 0.02), (0.012, 0.06, 0.081)), "BoltFace", "bright", c, root, 0.001, 1)
	P(K().box((0.024, 0.072, 0.003), (0, 0.072, 0.042)), "Elevator", "steeldark", c, root, 0.0008, 1)
	P(K().cyl(0.0045, 0.047, (0, 0.012, 0.042), (0, 90, 0), segs=16), "Safety", "black2", c, root, 0.0008, 1)
	pins = K()
	for y in (0.045, -0.01):
		pins.pin(0.0196, y, 0.046, 0.0028, 0.0016, 1).pin(-0.0196, y, 0.046, 0.0028, 0.0016, -1)
	P(pins, "Pins", "steel", c, root, 0.0004, 1)
	P(K().slab(fillet([(0.05, 0.034), (0.062, 0.034), (0.062, 0.04), (0.05, 0.04)], 0.0015, 1), 0.0025, x=-0.0205), "Release", "black2", c, root, 0.0005, 1)
	# Ghost ring rear sight with protective ears.
	gs = K().slab(fillet([(0.088, 0.105), (0.116, 0.105), (0.114, 0.111), (0.09, 0.111)], 0.002, 2), 0.026)
	for sx in (1, -1):
		gs.slab(fillet([(0.094, 0.108), (0.112, 0.108), (0.109, 0.13), (0.099, 0.13)], [0, 0, 0.003, 0.003], 2), 0.0035, x=sx * 0.0095)
	gs.box((0.004, 0.004, 0.006), (0, 0.1, 0.1125))
	P(gs, "GhostBase", "black", c, root, 0.0008, 1)
	P(K().ring([(0.098, 0.0042), (0.102, 0.0042), (0.102, 0.0072), (0.098, 0.0072)], loc=(0, 0, 0.118), segs=24), "GhostRing", "black", c, root)
	ba = P(K().ylathe([(0.126, 0.0128), (0.134, 0.0118), (0.615, 0.0118), (0.62, 0.011)], z=zb, segs=28), "Barrel", "steeldark", c, root)
	cut(ba, K().cyl(0.0093, 0.04, (0, 0.62, zb), (90, 0, 0), segs=24))
	rib = K().slab(fillet([(0.15, 0.0962), (0.598, 0.0962), (0.6, 0.0992), (0.15, 0.0992)], 0.001, 1), 0.009)
	for i in range(8):
		rib.box((0.0045, 0.006, 0.003), (0, 0.17 + i * 0.06, 0.0948))
	P(rib, "VentRib", "black", c, root, 0.0004, 1)
	P(K().sphere(0.0022, (0, 0.6, 0.1012), 10), "Bead", "fiber", c, root)
	P(K().ylathe([(0.126, 0.011), (0.56, 0.011)], z=0.053, segs=24), "MagTube", "steeldark", c, root)
	P(K().ylathe(ridged(0.556, 0.582, 0.0128, 0.0006, 0.0026) + [(0.584, 0.0105), (0.586, 0.007)], z=0.053, segs=24), "TubeCap", "black", c, root)
	P(K().slab(fillet([(0.528, 0.04), (0.545, 0.04), (0.545, 0.0965), (0.528, 0.0965)], 0.006, 3), 0.018), "BarrelClamp", "black", c, root, 0.0015, 2)
	P(K().torus(0.008, 0.0018, (0, 0.537, 0.034), (0, 90, 0), 16, 6), "SlingLoop", "black", c, root)
	P(K().ylathe([(-0.09, 0.02), (-0.075, 0.02)], z=0.08, segs=24), "StockAdapter", "black", c, root, 0.0008, 1)
	P(K().ylathe([(-0.09, 0.0152), (-0.29, 0.0152), (-0.293, 0.013)], z=0.08, segs=24), "StockTube", "black", c, root)
	sp = [(-0.165, 0.098), (-0.34, 0.112), (-0.34, -0.05), (-0.322, -0.056), (-0.24, 0.03), (-0.18, 0.058), (-0.165, 0.062)]
	st = P(K().slab(fillet(sp, [0.006, 0.008, 0.004, 0.006, 0.02, 0.006, 0.004], 4), 0.042), "Stock", "polymer", c, root, 0.006, 3)
	cm = K().slab(fillet([(-0.255, 0.045), (-0.312, 0.045), (-0.312, -0.02)], 0.006, 3), 0.06)
	cm.slab(fillet([(-0.2, 0.066), (-0.24, 0.066), (-0.24, 0.05), (-0.214, 0.05)], 0.004, 3), 0.06)
	cm.slab(rrect(0.024, 0.0065, 0.003, 2, cx=-0.322, cy=0.095), 0.06)
	cut(st, cm)
	pd = P(K().slab(fillet([(-0.338, 0.113), (-0.354, 0.113), (-0.356, 0.095), (-0.356, -0.046), (-0.352, -0.057), (-0.338, -0.054)], 0.004, 2), 0.046),
		   "ButtPad", "rubber", c, root, 0.003, 2)
	cm = K()
	for i in range(14):
		cm.box((0.06, 0.004, 0.0028), (0, -0.356, -0.04 + 0.011 * i))
	cut(pd, cm)
	P(K().slab(fillet([(-0.17, 0.064), (-0.198, 0.062), (-0.196, 0.056), (-0.17, 0.059)], 0.002, 2), 0.012), "StockLever", "black2", c, root, 0.0008, 1)
	P(grip_loft(K(), (-0.012, 0.042), 18, 0.125, 0.031, 0.048), "Grip", "polystip", c, root, 0.0, 1)
	P(loop(K(), [(0, 0.062, 0.037), (0, 0.061, 0.006), (0, 0.05, -0.004), (0, 0.012, -0.004), (0, 0.004, 0.008)]), "Guard", "black2", c, root)
	P(blade(K(), [(0, 0.034, 0.036), (0, 0.038, 0.022), (0, 0.035, 0.009)]), "Trigger", "steel", c, root)
	P(K().slab(rrect(0.094, 0.036, 0.004, 2, cx=0.027, cy=0.071), 0.006, x=-0.0225), "Saddle", "graphite", c, root, 0.0015, 2)
	fasteners(c, root, [(-0.0255, y, 0.071, 0.0032) for y in (-0.015, 0.069)], "SaddleFasteners")
	hulls = K()
	brass = K()
	for y in (-0.006, 0.016, 0.038, 0.06):
		hulls.lathe([(0.06, 0.0092), (0.098, 0.0092), (0.1, 0.0084)], (-0.034, y, 0.0), (90, 0, 0), segs=16)
		brass.lathe([(0.048, 0.0098), (0.0495, 0.0098), (0.05, 0.0094), (0.061, 0.0094)], (-0.034, y, 0.0), (90, 0, 0), segs=16)
	P(hulls, "SaddleShells", "hull", c, root)
	P(brass, "SaddleBrass", "brass", c, root)
	plate = side_insert(c, root, "ReceiverNameplate", "anod", 0.0186, -0.025, 0.068, 0.064, 0.016, 0.0026)
	marking(c, root, "CALIBRE 12", 0.0083, -0.025, 0.068, 0.0199, right=True, target=plate)
	fasteners(c, root, [(0.0199, y, 0.068, 0.0021) for y in (-0.052, 0.002)], "NameplateScrews")
	act = empty(c, root, "Action_cal12")
	prof = [(0.208, 0.016), (0.212, 0.021), (0.222, 0.021)]
	for i in range(8):
		y0 = 0.222 + i * 0.0158
		prof += [(y0 + 0.008, 0.021), (y0 + 0.0095, 0.0187), (y0 + 0.0143, 0.0187), (y0 + 0.0158, 0.021)]
	prof += [(0.352, 0.021), (0.356, 0.016)]
	P(K().ylathe(prof, z=0.056, segs=28), "Pump", "rubber_fine", c, act)
	bars = K()
	for sx in (1, -1):
		bars.sweep([(sx * 0.011, 0.13, 0.05), (sx * 0.011, 0.215, 0.05)], gk.oval(0.0036, 0.0036, 8))
	P(bars, "ActionBars", "steel", c, act)
	mag = empty(c, root, "Mag_cal12")
	P(K().ylathe([(0.04, 0.0092), (0.087, 0.0092), (0.088, 0.0084)], z=0.06, segs=16), "Shell", "hull", c, mag)
	P(K().ylathe([(0.027, 0.0097), (0.029, 0.0097), (0.0295, 0.0093), (0.041, 0.0093)], z=0.06, segs=16), "ShellBase", "brass", c, mag)
	empty(c, root, "Muzzle_cal12", (0, 0.62, zb))
	empty(c, root, "Sight_cal12", (0, 0.1, 0.118))
	empty(c, root, "Eject_cal12", (0.025, 0.06, 0.085))


def v762(c, root):
	"""Verrou 7.62 bolt-action rifle: shaped walnut stock, cheek riser, fluted barrel, scope, box magazine."""
	zb = 0.082
	tbl = [(-0.43, 0.097, -0.07, 0.04, 0.012), (-0.42, 0.098, -0.071, 0.042, 0.013), (-0.34, 0.096, -0.05, 0.043, 0.014),
		   (-0.25, 0.092, -0.02, 0.042, 0.014), (-0.16, 0.088, 0.008, 0.04, 0.013), (-0.09, 0.085, 0.026, 0.036, 0.012),
		   (-0.05, 0.082, 0.03, 0.036, 0.012), (-0.02, 0.076, 0.03, 0.042, 0.012), (0.03, 0.074, 0.03, 0.045, 0.013),
		   (0.16, 0.074, 0.034, 0.046, 0.015), (0.3, 0.074, 0.039, 0.043, 0.015), (0.335, 0.073, 0.045, 0.04, 0.013),
		   (0.345, 0.071, 0.052, 0.034, 0.009)]
	st = P(K().loft_y([(y, 0, (t + b) / 2, rrect(w, t - b, r, 4)) for y, t, b, w, r in tbl], n=36), "Stock", "wood", c, root, 0.0, 1)
	cm = K().cyl(0.0165, 0.28, (0, 0.23, zb), (90, 0, 0), segs=24)
	cm.box((0.026, 0.07, 0.03), (0, 0.088, 0.026))
	cut(st, cm)
	gtop = (-0.012, 0.036)
	P(grip_loft(K(), gtop, 20, 0.112, 0.034, 0.05, swell=0.05), "Grip", "woodcheck", c, root, 0.0, 1)
	for s in (-1, 1):
		panel = fillet([(0.157, 0.05), (0.275, 0.049), (0.323, 0.059), (0.307, 0.066),
						(0.183, 0.065), (0.144, 0.058)], 0.003, 2)
		P(K().slab(panel, 0.006, x=s * 0.0206), "ForestockCheckering", "woodcheck", c, root, 0.0006, 1)
	ge = grip_end(gtop, 20, 0.112)
	P(K().cyl(0.017, 0.004, (0, ge.y - 0.001, ge.z - 0.001), (20, 0, 0), segs=24), "GripCap", "black", c, root, 0.001, 1)
	rp = [(-0.342, 0.1), (-0.205, 0.096), (-0.2, 0.104), (-0.212, 0.112), (-0.33, 0.115), (-0.345, 0.11)]
	P(K().slab(fillet(rp, 0.004, 3), 0.03), "CheekRiser", "polymer", c, root, 0.003, 2)
	P(K().slab(fillet([(-0.338, 0.11), (-0.327, 0.116), (-0.217, 0.114), (-0.207, 0.108)], 0.002, 2), 0.029),
	  "CheekPad", "rubber_fine", c, root, 0.001, 1)
	P(K().cyl(0.0035, 0.014, (0, -0.31, 0.094), segs=12).cyl(0.0035, 0.014, (0, -0.235, 0.091), segs=12), "RiserPosts", "steel", c, root)
	P(K().lathe([(0.0, 0.0065), (0.006, 0.0065), (0.007, 0.0055)], (0.0145, -0.27, 0.105), (0, 0, -90), segs=16), "RiserKnob", "black", c, root, 0.0005, 1)
	pd = P(K().loft_y([(-0.43, 0, 0.0135, rrect(0.0425, 0.17, 0.013, 4)), (-0.446, 0, 0.0135, rrect(0.0425, 0.168, 0.014, 4))], n=36),
		   "ButtPad", "rubber", c, root, 0.0, 1)
	cm = K()
	for i in range(15):
		cm.box((0.06, 0.004, 0.0028), (0, -0.446, -0.06 + 0.011 * i))
	cut(pd, cm)
	sw = K().cyl(0.004, 0.012, (0, 0.3, 0.034), segs=12).cyl(0.004, 0.012, (0, -0.33, -0.047), (-12, 0, 0), segs=12)
	sw.torus(0.0075, 0.0017, (0, 0.3, 0.025), (0, 90, 0), 16, 6).torus(0.0075, 0.0017, (0, -0.332, -0.056), (0, 90, 0), 16, 6)
	P(sw, "Swivels", "black", c, root)
	rec = P(K().ylathe([(-0.075, 0.0158), (-0.07, 0.018), (0.158, 0.018), (0.162, 0.0162)], z=zb, segs=28), "Receiver", "blued", c, root, 0.0, 1)
	pocket(rec, (0.014, 0.066, 0.016), (0.016, 0.035, 0.09))
	P(K().slab(fillet([(-0.07, 0.096), (0.155, 0.096), (0.155, 0.1), (-0.07, 0.1)], 0.001, 1), 0.016), "RailBase", "black", c, root, 0.0006, 1)
	P(K().picatinny(-0.07, 0.155, 0.0995), "Rail", "black", c, root, 0.0004, 1)
	P(K().slab(fillet([(-0.025, 0.026), (0.135, 0.026), (0.14, 0.032), (-0.03, 0.032)], 0.002, 2), 0.03), "BottomMetal", "blued", c, root, 0.0008, 1)
	P(loop(K(), [(0, 0.06, 0.03), (0, 0.059, 0.005), (0, 0.05, -0.004), (0, 0.012, -0.004), (0, 0.002, 0.012), (0, -0.004, 0.028)]), "Guard", "blued", c, root)
	P(K().slab(fillet([(0.062, 0.02), (0.07, 0.02), (0.07, 0.027), (0.062, 0.027)], 0.0015, 1), 0.01), "MagRelease", "blued", c, root, 0.0005, 1)
	P(blade(K(), [(0, 0.03, 0.03), (0, 0.034, 0.017), (0, 0.031, 0.006)]), "Trigger", "bright", c, root)
	ba = P(K().ylathe([(0.158, 0.0148), (0.2, 0.0145), (0.6, 0.0105)], z=zb, segs=28), "Barrel", "steeldark", c, root, 0.0, 1)

	def r_at(y):
		return 0.0145 + (0.0105 - 0.0145) * (y - 0.2) / 0.4
	cm = K()
	fl = rrect(0.003, 0.0042, 0.0014, 2)
	for i in range(6):
		cm.loft_y([(0.26, r_at(0.26) - 0.0002, 0, fl), (0.5, r_at(0.5) - 0.0002, 0, fl)], m=T((0, 0, zb), (0, 30 + i * 60, 0)))
	cut(ba, cm)
	brake(c, root, 0.598, 0.65, zb)
	# Scope on two rings.
	sp = [(-0.134, 0.0166), (-0.131, 0.0188), (-0.09, 0.0188), (-0.085, 0.0172), (-0.072, 0.0132), (-0.062, 0.0127), (0.12, 0.0127),
		  (0.136, 0.0145), (0.162, 0.0215), (0.204, 0.0225), (0.21, 0.0225), (0.213, 0.021)]
	sc = P(K().lathe(sp, (0, 0, 0.138), segs=36), "Scope", "anod", c, root, 0.0, 1)
	cut(sc, K().cyl(0.0145, 0.016, (0, -0.134, 0.138), (90, 0, 0), segs=32).cyl(0.019, 0.016, (0, 0.213, 0.138), (90, 0, 0), segs=32))
	P(K().loft_y([(0.016, 0, 0.138, rrect(0.031, 0.031, 0.009, 4)), (0.054, 0, 0.138, rrect(0.031, 0.031, 0.009, 4))], n=24), "Saddle", "anod", c, root, 0.0, 1)
	tur = K()
	tur.lathe([(0.012, 0.0112), (0.02, 0.0112), (0.0205, 0.0105)] + ridged(0.0205, 0.031, 0.0102, 0.0006, 0.0018) + [(0.0315, 0.008)], (0, 0.035, 0.138), (90, 0, 0), segs=24)
	tur.lathe([(0.012, 0.0102), (0.018, 0.0102)] + ridged(0.018, 0.027, 0.0095, 0.0006, 0.0018) + [(0.0275, 0.007)], (0, 0.035, 0.138), (0, 0, -90), segs=24)
	tur.lathe([(0.012, 0.009), (0.022, 0.009), (0.0225, 0.007)], (0, 0.035, 0.138), (0, 0, 90), segs=24)
	P(tur, "Turrets", "anod", c, root)
	P(K().ring([(-0.139, 0.0152), (-0.139, 0.0192), (-0.13, 0.0196), (-0.13, 0.0152)], loc=(0, 0, 0.138), segs=32), "Eyecup", "rubber", c, root)
	rings = K()
	for y in (-0.03, 0.1):
		rings.ring([(y - 0.007, 0.0127), (y + 0.007, 0.0127), (y + 0.007, 0.0166), (y - 0.007, 0.0166)], loc=(0, 0, 0.138), segs=32)
		rings.slab(fillet([(y - 0.007, 0.104), (y + 0.007, 0.104), (y + 0.007, 0.126), (y - 0.007, 0.126)], 0.002, 1), 0.022)
		rings.lathe([(0.0, 0.0045), (0.006, 0.0045)], (-0.011, y, 0.11), (0, 0, 90), segs=6)
	P(rings, "Rings", "black", c, root, 0.0006, 1)
	P(K().cyl(0.0145, 0.0012, (0, -0.1275, 0.138), (90, 0, 0), segs=32).cyl(0.019, 0.0012, (0, 0.206, 0.138), (90, 0, 0), segs=32), "Lenses", "lens", c, root)
	plate = side_insert(c, root, "ReceiverNameplate", "blued", 0.01705, 0.109, 0.081, 0.072, 0.013, 0.0030)
	marking(c, root, "V762", 0.0105, 0.109, 0.081, 0.01855, right=True, target=plate)
	fasteners(c, root, [(0.01855, y, 0.081, 0.0023) for y in (0.081, 0.137)], "NameplateScrews")
	act = empty(c, root, "Action_v762")
	P(K().ylathe([(-0.112, 0.011), (0.06, 0.011)], z=zb, segs=20), "Bolt", "bright", c, act)
	P(K().ylathe([(-0.142, 0.006), (-0.139, 0.0135), (-0.114, 0.0135), (-0.11, 0.012)], z=zb, segs=24), "Shroud", "black", c, act, 0.0006, 1)
	hp = bezier([(0.008, -0.075, zb), (0.03, -0.08, zb - 0.008), (0.044, -0.085, zb - 0.026)], 4)
	P(K().sweep(hp, gk.oval(0.0084, 0.0084, 12)), "BoltHandle", "black", c, act)
	kd = (Vector((0.047, -0.086, 0.05)) - Vector((0.044, -0.085, zb - 0.026))).normalized()
	km = Matrix.Translation(Vector((0.047, -0.086, 0.05))) @ kd.to_track_quat("Y", "Z").to_matrix().to_4x4()
	P(K().lathe([(-0.012, 0.0042), (-0.008, 0.0085), (0.0, 0.0108), (0.007, 0.0104), (0.012, 0.007), (0.0135, 0.003)], segs=20, m=km), "Knob", "black", c, act)
	mag = empty(c, root, "Mag_v762")
	P(K().slab(fillet([(0.055, 0.052), (0.121, 0.052), (0.121, 0.004), (0.055, 0.004)], 0.002, 1), 0.024), "Mag", "black", c, mag, 0.001, 1)
	P(K().slab(fillet([(0.052, 0.006), (0.124, 0.006), (0.124, -0.003), (0.052, -0.003)], 0.002, 2), 0.028), "MagPlate", "black2", c, mag, 0.0012, 2)
	P(K().lathe([(0.058, 0.0036), (0.1, 0.0036), (0.112, 0.0026), (0.12, 0.0008)], loc=(0, 0, 0.055), segs=12), "TopRound", "brass", c, mag)
	empty(c, root, "Muzzle_v762", (0, 0.65, zb))
	empty(c, root, "Sight_v762", (0, -0.13, 0.138))
	empty(c, root, "Eject_v762", (0.022, 0.035, 0.092))


def p9(c, root):
	"""P-9 pistol: polymer frame, chamfered slide with cut serrations, glowing sights."""
	zb = 0.068
	act = empty(c, root, "Action_p9")
	section = [(-0.0105, -0.014), (0.0105, -0.014), (0.013, -0.009), (0.013, 0.006), (0.0076, 0.014),
			   (-0.0076, 0.014), (-0.013, 0.006), (-0.013, -0.009)]
	full = fillet(section, 0.0014, 3)
	end = [(x * 0.82, z * 0.88) for x, z in full]
	nose = [(x * 0.91, z * 0.95) for x, z in full]
	sl = K().loft_y([(-0.032, 0, 0.07, end), (-0.027, 0, 0.07, full), (0.144, 0, 0.07, full),
					 (0.174, 0, 0.07, nose), (0.18, 0, 0.07, end)])
	so = P(sl, "Slide", "gunmetal", c, act, 0.0, 1)
	cm = K()
	for sx in (1, -1):
		for i in range(6):
			cm.slab(fillet([(-0.0013, -0.010), (0.0013, -0.010), (0.005, 0.0075), (0.0024, 0.0075)], 0.0007, 2),
					0.0045, x=sx * 0.0138, m=T((0, -0.023 + i * 0.006, 0.070)))
		for i in range(4):
			cm.slab(fillet([(-0.001, -0.008), (0.001, -0.008), (0.0044, 0.0065), (0.0024, 0.0065)], 0.0006, 2),
					0.004, x=sx * 0.0133, m=T((0, 0.125 + i * 0.007, 0.070)))
	cm.box((0.016, 0.034, 0.012), (0.004, 0.064, 0.0855))
	cm.cyl(0.0068, 0.03, (0, 0.18, zb), (90, 0, 0), segs=20)
	cut(so, cm)
	P(K().box((0.012, 0.034, 0.012), (0.0, 0.064, 0.0775)), "Hood", "steeldark", c, act, 0.001, 1)
	bo = P(K().ylathe([(0.09, 0.0066), (0.178, 0.0066)], z=zb, segs=20), "Barrel", "steeldark", c, act)
	cut(bo, K().cyl(0.0045, 0.03, (0, 0.18, zb), (90, 0, 0), segs=16))
	rs = P(K().slab(fillet([(-0.028, 0.083), (-0.014, 0.083), (-0.016, 0.0935), (-0.024, 0.0938), (-0.028, 0.0915)], 0.0015, 2), 0.02), "RearSight", "black", c, act, 0.0005, 1)
	cut(rs, K().box((0.0036, 0.03, 0.006), (0, -0.021, 0.0935)))
	P(K().slab(fillet([(0.158, 0.083), (0.168, 0.083), (0.167, 0.0905), (0.16, 0.0905)], 0.001, 1), 0.0032), "FrontSight", "black", c, act, 0.0004, 1)
	P(K().sphere(0.0011, (0, 0.1595, 0.0882), 8).sphere(0.0011, (0.0055, -0.0285, 0.0905), 8).sphere(0.0011, (-0.0055, -0.0285, 0.0905), 8),
	  "SightDots", "tritium", c, act)
	P(K().slab(fillet([(0.04, 0.074), (0.058, 0.074), (0.058, 0.078), (0.04, 0.078)], 0.001, 1), 0.0015, x=0.0124), "Extractor", "black2", c, act, 0.0004, 1)
	P(K().slab(fillet([(-0.0335, 0.06), (-0.031, 0.06), (-0.031, 0.08), (-0.0335, 0.08)], 0.001, 1), 0.012), "StrikerPlate", "polymer", c, act, 0.0004, 1)
	marking(c, act, "P-9", 0.0115, 0.095, 0.069, -0.013, target=so)
	marking(c, act, "P-9", 0.0115, 0.095, 0.069, 0.013, right=True, target=so)
	fp = [(-0.03, 0.056), (0.168, 0.056), (0.168, 0.043), (0.16, 0.038), (0.066, 0.038), (0.004, 0.036), (-0.025, 0.04), (-0.044, 0.047), (-0.048, 0.053), (-0.04, 0.056)]
	fr = P(K().slab(fillet(fp, [0.001, 0.002, 0.003, 0.003, 0.003, 0.004, 0.006, 0.004, 0.003, 0.002], 3), 0.023), "Frame", "graphite", c, root, 0.0015, 2)
	cm = K()
	for y in (0.112, 0.127, 0.142):
		cm.box((0.03, 0.004, 0.004), (0, y, 0.038))
	for s in (-1, 1):
		cm.slab(fillet([(0.088, 0.047), (0.151, 0.047), (0.158, 0.051), (0.082, 0.051)], 0.0015, 2), 0.004, x=s * 0.0126)
	cut(fr, cm)
	for s in (-1, 1):
		side_insert(c, root, "ThumbIndex", "polystip", s * 0.0111, 0.108, 0.045, 0.034, 0.0045, 0.0024)
	fasteners(c, root, [(s * 0.0114, y, 0.049, r) for s in (-1, 1) for y, r in ((-0.017, 0.0023), (0.074, 0.00165))])
	P(grip_loft(K(), (-0.006, 0.045), 13, 0.127, 0.031, 0.05, swell=0.04, flare=0.05), "Grip", "polystip", c, root, 0.0, 1)
	P(loop(K(), [(0, 0.064, 0.04), (0, 0.067, 0.008), (0, 0.063, 0.002), (0, 0.012, 0.002), (0, 0.003, 0.014)], 0.0055, 0.009), "Guard", "polymer", c, root)
	P(blade(K(), [(0, 0.03, 0.036), (0, 0.034, 0.022), (0, 0.031, 0.01)]), "Trigger", "black2", c, root)
	ctl = K()
	ctl.slab(fillet([(0.03, 0.05), (0.07, 0.05), (0.07, 0.0555), (0.03, 0.0555)], 0.002, 2), 0.002, x=-0.0122)
	ctl.slab(fillet([(0.08, 0.05), (0.09, 0.05), (0.09, 0.054), (0.08, 0.054)], 0.0015, 1), 0.0018, x=-0.0121)
	ctl.pin(-0.0115, 0.008, 0.037, 0.004, 0.003, -1)
	P(ctl, "Controls", "black", c, root, 0.0005, 1)
	mag = empty(c, root, "Mag_p9")
	P(K().box((0.02, 0.03, 0.11), (0, -0.02, -0.018), (-13.1, 0, 0)), "Mag", "black2", c, mag, 0.0015, 2)
	P(K().box((0.026, 0.042, 0.009), (0, -0.034, -0.0795), (-13.1, 0, 0)), "MagPlate", "polymer", c, mag, 0.003, 2)
	P(K().lathe([(-0.017, 0.0045), (-0.004, 0.0045), (0.001, 0.0032), (0.003, 0.0012)], loc=(0, 0, 0.039), segs=12), "TopRound", "brass", c, mag)
	empty(c, root, "Muzzle_p9", (0, 0.18, zb))
	empty(c, root, "Sight_p9", (0, -0.02, 0.0905))
	empty(c, root, "Eject_p9", (0.012, 0.064, 0.088))


def m44(c, root):
	"""Massue .44 revolver: stainless frame, heavy barrel with full underlug and vent rib, fluted swing-out cylinder."""
	zb = 0.08
	cz = 0.0655
	fp = [(-0.052, 0.036), (-0.048, 0.07), (-0.038, 0.092), (-0.022, 0.1), (0.076, 0.1), (0.081, 0.096), (0.081, 0.034),
		  (0.07, 0.028), (0.03, 0.028), (-0.018, 0.026), (-0.03, 0.022)]
	fr = P(K().slab(fillet(fp, [0.004, 0.008, 0.008, 0.004, 0.002, 0.002, 0.002, 0.004, 0.006, 0.006, 0.004], 3), 0.027), "Frame", "stainless", c, root, 0.0015, 2)
	cm = K().slab(rrect(0.07, 0.044, 0.003, 2, cx=0.0225, cy=0.0655), 0.04)
	cm.box((0.0095, 0.03, 0.03), (0, -0.042, 0.097))
	cut(fr, cm)
	P(K().ylathe([(-0.016, 0.0028), (-0.0115, 0.0028)], z=zb, segs=10), "FiringPin", "steel", c, root)
	rsg = P(K().slab(fillet([(-0.022, 0.0995), (-0.004, 0.0995), (-0.004, 0.1075), (-0.022, 0.107)], 0.0015, 1), 0.012), "RearSight", "black", c, root, 0.0005, 1)
	cut(rsg, K().box((0.003, 0.04, 0.006), (0, -0.012, 0.1075)))
	P(K().slab(fillet([(-0.03, 0.06), (-0.014, 0.06), (-0.014, 0.068), (-0.03, 0.068)], 0.002, 1), 0.003, x=-0.0145), "Latch", "steel", c, root, 0.0006, 1)
	scr = K()
	for y, z in ((-0.03, 0.04), (0.01, 0.034), (0.06, 0.036)):
		scr.pin(0.0135, y, z, 0.0025, 0.0012, 1)
	P(scr, "Screws", "steel", c, root, 0.0003, 1)
	ba = P(K().ylathe([(0.075, 0.0112), (0.243, 0.0112), (0.246, 0.0102)], z=zb, segs=28), "Barrel", "stainless", c, root)
	cut(ba, K().cyl(0.0055, 0.03, (0, 0.246, zb), (90, 0, 0), segs=16))
	lug = P(K().slab(fillet([(0.076, 0.08), (0.244, 0.08), (0.246, 0.07), (0.242, 0.052), (0.226, 0.044), (0.09, 0.044), (0.076, 0.049)],
						  [0, 0, 0.004, 0.005, 0.004, 0.003, 0.003], 3), 0.02),
			"Underlug", "stainless", c, root, 0.0029, 2)
	for s in (-1, 1):
		cut(lug, K().slab(fillet([(0.101, 0.052), (0.218, 0.052), (0.231, 0.056), (0.108, 0.056)], 0.0013, 2), 0.004, x=s * 0.0112))
	rib = P(K().slab(fillet([(0.076, 0.09), (0.244, 0.09), (0.244, 0.0975), (0.076, 0.0975)], 0.001, 1), 0.012), "VentRib", "stainless", c, root, 0.0006, 1)
	cm = K()
	for i in range(6):
		cm.slab(rrect(0.012, 0.0042, 0.0015, 2, cx=0.1 + i * 0.022, cy=0.0925), 0.03)
	cut(rib, cm)
	P(K().slab(fillet([(0.222, 0.0975), (0.243, 0.0975), (0.243, 0.1045), (0.236, 0.1045)], 0.001, 1), 0.004), "FrontSight", "stainless", c, root, 0.0004, 1)
	P(K().box((0.0042, 0.005, 0.0025), (0, 0.239, 0.1032)), "SightInsert", "fiber", c, root)
	marking(c, root, "M44", 0.014, 0.16, 0.063, 0.01, right=True, target=lug)
	cut(fr, K().slab(fillet([(-0.041, 0.039), (-0.009, 0.035), (0.068, 0.036), (0.071, 0.038),
							(-0.010, 0.037), (-0.041, 0.041)], 0.0004, 2), 0.0023, x=0.0142))
	fasteners(c, root, [(0.0135, -0.034, 0.053, 0.0028), (0.0135, -0.026, 0.083, 0.0025),
						(0.0135, 0.070, 0.082, 0.0029)], "SideplateScrews")
	P(loop(K(), [(0, 0.045, 0.03), (0, 0.047, 0.012), (0, 0.035, -0.003), (0, 0.0, -0.005), (0, -0.016, 0.008), (0, -0.018, 0.026)], 0.005, 0.009), "Guard", "stainless", c, root)
	P(blade(K(), [(0, 0.018, 0.03), (0, 0.022, 0.016), (0, 0.018, 0.004)]), "Trigger", "bright", c, root)
	P(grip_loft(K(), (-0.022, 0.035), 23, 0.122, 0.035, 0.048, steps=23, n=32, swell=0.08, flare=0.025, rounded_end=True),
	  "Grip", "rubber_fine", c, root, 0.0, 1)
	fasteners(c, root, [(s * 0.0186, -0.046, -0.018, 0.0034) for s in (-1, 1)], "GripMedallions")
	act = empty(c, root, "Action_m44")
	P(K().slab(fillet([(-0.032, 0.07), (-0.038, 0.098), (-0.05, 0.112), (-0.062, 0.118), (-0.064, 0.112), (-0.052, 0.104), (-0.044, 0.088), (-0.04, 0.07)],
						   [0.002, 0.003, 0.004, 0.003, 0.003, 0.004, 0.003, 0.002], 2), 0.008), "Hammer", "bright", c, act, 0.0008, 1)
	mag = empty(c, root, "Mag_m44")
	cy = P(K().ylathe([(-0.0115, 0.0192), (-0.0105, 0.0205), (0.0545, 0.0205), (0.0555, 0.0195)], z=cz, segs=36), "Cylinder", "stainless", c, mag, 0.0, 1)
	cm = K()
	for i in range(6):
		a = i * math.tau / 6
		x, z = 0.0125 * math.sin(a), cz + 0.0125 * math.cos(a)
		cm.cyl(0.0058, 0.02, (x, 0.058, z), (90, 0, 0), segs=16)
		a2 = a + math.tau / 12
		fx, fz = 0.0222 * math.sin(a2), cz + 0.0222 * math.cos(a2)
		cm.lathe([(0.0, 0.0005), (0.002, 0.003), (0.005, 0.0043), (0.039, 0.0043), (0.042, 0.003), (0.044, 0.0005)], (fx, 0.004, fz), segs=12)
	cut(cy, cm)
	noses = K()
	rims = K()
	prim = K()
	for i in range(6):
		a = i * math.tau / 6
		x, z = 0.0125 * math.sin(a), cz + 0.0125 * math.cos(a)
		noses.lathe([(0.042, 0.0054), (0.049, 0.0054), (0.0515, 0.004), (0.053, 0.0015)], (x, 0, z), segs=12)
		rims.ylathe([(-0.0132, 0.0064), (-0.0116, 0.0064)], x=x, z=z, segs=16)
		prim.ylathe([(-0.0136, 0.0022), (-0.0128, 0.0022)], x=x, z=z, segs=10)
	P(noses, "Bullets", "lead", c, mag)
	P(rims, "Rims", "brass", c, mag)
	P(prim, "Primers", "bright", c, mag)
	P(K().ylathe([(-0.0134, 0.0046), (-0.0114, 0.0046)], z=cz, segs=12), "Star", "steel", c, mag)
	P(K().ylathe([(0.055, 0.0034), (0.1, 0.0034), (0.101, 0.0045), (0.108, 0.0045), (0.109, 0.003)], z=cz, segs=12), "EjectorRod", "stainless", c, mag)
	P(K().slab(fillet([(0.054, 0.068), (0.064, 0.068), (0.064, 0.04), (0.054, 0.04)], 0.002, 1), 0.012), "Crane", "stainless", c, mag, 0.0008, 1)
	empty(c, root, "Muzzle_m44", (0, 0.246, zb))
	empty(c, root, "Sight_m44", (0, -0.012, 0.1045))
	empty(c, root, "Action_m44_pivot", (0, -0.035, 0.07))


def casing(c, root):
	"""Spent rifle case along +Y."""
	m = K().ylathe([(-0.0225, 0.0035), (-0.0224, 0.0048), (-0.0212, 0.0048), (-0.0208, 0.0041), (-0.0198, 0.0041), (-0.0193, 0.0048),
					(0.01, 0.0046), (0.0145, 0.0033), (0.0205, 0.0032), (0.0206, 0.0028)], segs=12)
	P(m, "Case", "brass", c, root)


def shell(c, root):
	"""Spent shotgun shell along +Y."""
	P(K().ylathe([(-0.015, 0.0092), (0.045, 0.0092), (0.046, 0.0084)], segs=14), "Hull", "hull", c, root)
	P(K().ylathe([(-0.027, 0.0098), (-0.0255, 0.0098), (-0.025, 0.0094), (-0.014, 0.0094)], segs=14), "Base", "brass", c, root)


# What the first-person animations need (tools/blender/build_fp.py adds the hand placements).
# reload: seconds (as in the game's Catalog), ads_z: line of sight above the grip, zb: bore height, tex: texture size.
WEAPONS = {
	"fa9": {"fn": fa9, "kind": "rifle", "reload": 2.5, "ads_z": 0.139, "zb": 0.078, "tex": 2048},
	"k21": {"fn": k21, "kind": "bullpup", "reload": 2.3, "ads_z": 0.143, "zb": 0.082, "tex": 2048},
	"pm45": {"fn": pm45, "kind": "smg", "reload": 2.1, "ads_z": 0.118, "zb": 0.07, "tex": 2048},
	"cal12": {"fn": cal12, "kind": "shotgun", "reload": 3.4, "ads_z": 0.118, "zb": 0.083, "tex": 2048},
	"v762": {"fn": v762, "kind": "bolt", "reload": 3.0, "ads_z": 0.138, "zb": 0.082, "tex": 2048},
	"p9": {"fn": p9, "kind": "pistol", "reload": 1.7, "ads_z": 0.0905, "zb": 0.068, "tex": 1024},
	"m44": {"fn": m44, "kind": "revolver", "reload": 2.6, "ads_z": 0.1045, "zb": 0.08, "tex": 1024},
}
EXTRAS = [("fx_casing", casing), ("fx_shell", shell)]


def build_one(name, fn, bake=True):
	c = bpy.data.collections.new(name)
	bpy.context.scene.collection.children.link(c)
	root = bpy.data.objects.new(name + "_root", None)
	c.objects.link(root)
	fn(c, root)
	bpy.context.view_layer.update()
	if name.startswith("w_") and bake:
		gk.bake_gun(c, root, WEAPONS[name[2:]]["tex"], TEX)
	else:
		for o in [o for o in c.all_objects if o.type == "MESH"]:
			gk.realize(o)
		gk.clear_cutters()
	bpy.context.view_layer.update()
	return c, root


def export(c):
	vl = bpy.context.view_layer
	vl.active_layer_collection = vl.layer_collection.children[c.name]
	path = os.path.join(OUT, c.name + ".glb")
	cleanup = []
	for obj in c.all_objects:
		if obj.type == "MESH" and obj.data.uv_layers:
			weld = obj.modifiers.new("Export coincident edges", "WELD")
			weld.mode = "CONNECTED"
			weld.merge_threshold = 0.0000001
			cleanup.append((obj, weld))
	cleanup.extend(gk.export_tangents(c.all_objects))
	try:
		bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_active_collection=True, export_apply=True, export_yup=True,
								  export_cameras=False, export_lights=False, export_tangents=True, export_image_format="AUTO")
	finally:
		for obj, modifier in reversed(cleanup):
			obj.modifiers.remove(modifier)
	return path


def preview(built):
	"""One sheet per gun: right side, left three-quarter, and roughly the player's view. Cycles, GPU if any."""
	import numpy as np
	scn = bpy.context.scene
	gk.use_gpu(scn)
	scn.cycles.samples = 64
	scn.cycles.use_denoising = True
	scn.view_settings.view_transform = "Standard"
	scn.view_settings.exposure = 0.6
	world = bpy.data.worlds.new("W")
	world.use_nodes = True
	world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.09, 0.095, 0.1, 1)
	world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
	scn.world = world
	cam_d = bpy.data.cameras.new("Cam")
	cam_d.clip_start = 0.005
	cam = bpy.data.objects.new("Cam", cam_d)
	scn.collection.objects.link(cam)
	scn.camera = cam
	lights = []
	for lname, off, energy, size in (("Key", (1.2, -0.6, 1.0), 45, 1.2), ("Fill", (-1.2, 0.4, 0.5), 15, 1.5), ("Rim", (0.0, 1.5, 1.0), 35, 1.0)):
		ld = bpy.data.lights.new(lname, "AREA")
		ld.energy = energy
		ld.size = size
		lo = bpy.data.objects.new(lname, ld)
		scn.collection.objects.link(lo)
		lights.append((lo, Vector(off), energy))
	w, h = 900, 560
	scn.render.resolution_x, scn.render.resolution_y = w, h
	tmp = os.path.join(BUILD, "_gun.png")
	for c, root in built:
		for o in scn.objects:
			if o.type == "MESH":
				o.hide_render = c not in o.users_collection
		lo_ = Vector((1e9, 1e9, 1e9))
		hi_ = -lo_
		for o in c.all_objects:
			if o.type != "MESH":
				continue
			for corner in o.bound_box:
				p = o.matrix_world @ Vector(corner)
				lo_ = Vector(map(min, lo_, p))
				hi_ = Vector(map(max, hi_, p))
		mid = (lo_ + hi_) / 2
		size = max(hi_.y - lo_.y, hi_.z - lo_.z)
		eye = Vector((0.07, -0.36, 0.25)) if size > 0.5 else Vector((0.035, -0.24, 0.17))
		size = max(hi_.y - lo_.y, (hi_.z - lo_.z) * w / h)
		views = [("ORTHO", mid + Vector((1.0, 0, 0)), size * 1.1, mid),
				 ("PERSP", mid + Vector((-0.55, 0.38, 0.22)).normalized() * size * 1.35, 40, mid),
				 ("PERSP", eye, 30, Vector((0.0, mid.y + size * 0.3, 0.06)))]
		sheet = np.zeros((h * 3, w, 4), dtype=np.float32)
		for i, (kind, loc, val, target) in enumerate(views):
			cam_d.type = kind
			if kind == "ORTHO":
				cam_d.ortho_scale = val
			else:
				cam_d.lens = val
			cam.location = loc
			cam.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
			for lo, off, energy in lights:
				lo.location = mid + off * max(size, 0.4)
				lo.data.energy = energy * max(size, 0.4) ** 2
				lo.rotation_euler = (mid - lo.location).to_track_quat("-Z", "Y").to_euler()
			scn.render.filepath = tmp
			bpy.ops.render.render(write_still=True)
			img = bpy.data.images.load(tmp)
			px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
			bpy.data.images.remove(img)
			sheet[(2 - i) * h:(3 - i) * h] = px
		out = bpy.data.images.new("sheet_" + c.name, w, h * 3, alpha=True)
		out.pixels = sheet.ravel()
		out.filepath_raw = os.path.join(BUILD, "gun_%s.png" % c.name[2:])
		out.file_format = "PNG"
		out.save()
		print("PREVIEW", out.filepath_raw)


def main():
	argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
	want = [a for a in argv if not a.startswith("--")]
	os.makedirs(OUT, exist_ok=True)
	os.makedirs(BUILD, exist_ok=True)
	blend_path = os.path.join(BUILD, "weapons.blend")
	if "--reexport" in argv:
		bpy.ops.wm.open_mainfile(filepath=blend_path)
		for name in [*("w_" + wid for wid in WEAPONS), *(name for name, _ in EXTRAS)]:
			if not want or name in want or name[2:] in want:
				print("REEXPORTED", export(bpy.data.collections[name]), flush=True)
		return
	if "--update-scene" in argv and want:
		bpy.ops.wm.open_mainfile(filepath=blend_path)
		for name in want:
			collection = bpy.data.collections.get(name if name.startswith(("w_", "fx_")) else "w_" + name)
			if collection:
				for obj in list(collection.objects):
					bpy.data.objects.remove(obj, do_unlink=True)
				bpy.data.collections.remove(collection)
	else:
		for o in list(bpy.data.objects):
			bpy.data.objects.remove(o, do_unlink=True)
	materials()
	built = []
	jobs = [("w_" + k, v["fn"]) for k, v in WEAPONS.items()] + EXTRAS
	for name, fn in jobs:
		if want and name not in want and name[2:] not in want:
			continue
		c, root = build_one(name, fn, "--no-bake" not in argv)
		if "--no-export" not in argv:
			path = export(c)
			tris, size, low = bm.stats(c)
			print("WEAPON %-10s %6d tris  %.3f x %.3f x %.3f m  (%d KB)" % (name, tris, size.x, size.y, size.z, os.path.getsize(path) // 1024))
		if name.startswith("w_"):
			built.append((c, root))
	bpy.ops.wm.save_as_mainfile(filepath=blend_path)
	if "--no-preview" not in argv and built:
		preview(built)
	print("WEAPONS DONE", len(built))


if __name__ == "__main__":
	main()
