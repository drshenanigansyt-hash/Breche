"""Generates the game's sound effects as mono 16-bit WAV files in sounds/.

Everything is synthesised here (noise, sines, filters): no recorded or third-party audio.
Usage: python tools/gen_sounds.py [--force]
"""
import math
import os
import random
import struct
import sys
import wave

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sounds")
random.seed(7)


def n_of(sec):
	return int(SR * sec)


def silence(sec):
	return [0.0] * n_of(sec)


def noise(sec):
	return [random.uniform(-1.0, 1.0) for _ in range(n_of(sec))]


def tone(freq, sec, shape="sine", phase=0.0):
	"""freq: number or function of t (seconds)."""
	out = []
	ph = phase
	for i in range(n_of(sec)):
		t = i / SR
		f = freq(t) if callable(freq) else freq
		ph += 2.0 * math.pi * f / SR
		if shape == "sine":
			v = math.sin(ph)
		elif shape == "square":
			v = 1.0 if math.sin(ph) >= 0 else -1.0
		elif shape == "saw":
			v = 2.0 * ((ph / (2.0 * math.pi)) % 1.0) - 1.0
		else:
			v = 2.0 * abs(2.0 * ((ph / (2.0 * math.pi)) % 1.0) - 1.0) - 1.0
		out.append(v)
	return out


def env(x, attack=0.002, decay=0.1, hold=0.0):
	out = []
	a = max(1, n_of(attack))
	h = n_of(hold)
	for i, v in enumerate(x):
		if i < a:
			g = i / a
		elif i < a + h:
			g = 1.0
		else:
			g = math.exp(-(i - a - h) / (SR * decay))
		out.append(v * g)
	return out


def fade(x, sec=0.01):
	n = min(len(x), n_of(sec))
	for i in range(n):
		x[len(x) - 1 - i] *= i / n
	return x


def lowpass(x, cutoff):
	a = math.exp(-2.0 * math.pi * cutoff / SR)
	y, out = 0.0, []
	for v in x:
		y = (1.0 - a) * v + a * y
		out.append(y)
	return out


def highpass(x, cutoff):
	lp = lowpass(x, cutoff)
	return [v - l for v, l in zip(x, lp)]


def bandpass(x, lo, hi):
	return lowpass(highpass(x, lo), hi)


def gain(x, g):
	return [v * g for v in x]


def mix(dst, src, at=0.0, g=1.0):
	start = n_of(at)
	need = start + len(src)
	if need > len(dst):
		dst.extend([0.0] * (need - len(dst)))
	for i, v in enumerate(src):
		dst[start + i] += v * g
	return dst


def room(x, amount=0.25, delays=(0.031, 0.047, 0.067)):
	out = list(x) + [0.0] * n_of(0.35)
	for d in delays:
		k = n_of(d)
		buf = list(out)
		for i in range(k, len(out)):
			buf[i] += buf[i - k] * amount
		out = [a * 0.6 + b * 0.4 for a, b in zip(out, buf)]
	return out


def clip(x, drive=1.0):
	return [math.tanh(v * drive) for v in x]


def normalize(x, peak=0.89):
	m = max(1e-9, max(abs(v) for v in x))
	return [v * peak / m for v in x]


def write(name, x, peak=0.89, force=False):
	path = os.path.join(OUT, name + ".wav")
	if os.path.exists(path) and not force:
		return False
	x = fade(normalize(x, peak), 0.005)
	with wave.open(path, "wb") as w:
		w.setnchannels(1)
		w.setsampwidth(2)
		w.setframerate(SR)
		w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)) for v in x))
	return True


# ---------------------------------------------------------------- recipes

def gunshot(crack_hp, body_lp, body_decay, thump_f, tail, drive=1.6, crack_decay=0.012):
	crack = env(highpass(noise(0.08), crack_hp), 0.0005, crack_decay)
	body = env(lowpass(noise(body_decay * 5), body_lp), 0.001, body_decay)
	thump = env(tone(lambda t: thump_f * (1.0 - min(t, 0.1) * 4.0), 0.25), 0.001, 0.05)
	x = mix([], crack, 0, 1.0)
	mix(x, body, 0, 0.9)
	mix(x, thump, 0, 0.8)
	x = clip(x, drive)
	return room(x, tail)


def click(f=3000.0, dur=0.012, g=1.0):
	x = env(bandpass(noise(0.03), f * 0.6, f * 1.4), 0.0003, dur)
	return gain(mix(x, env(tone(f * 0.8, 0.04), 0.0005, dur * 1.5), 0, 0.4), g)


def clang(freqs, decay=0.4, dur=0.9):
	x = silence(dur)
	for i, f in enumerate(freqs):
		mix(x, env(tone(f, dur), 0.001, decay / (1 + i * 0.4)), 0, 1.0 / (1 + i * 0.5))
	mix(x, env(highpass(noise(0.05), 2000), 0.0005, 0.01), 0, 0.6)
	return x


def thud(f=90.0, decay=0.06):
	x = env(tone(lambda t: f * (1.0 - min(t, 0.08) * 3.0), 0.2), 0.001, decay)
	return mix(x, env(lowpass(noise(0.15), 600), 0.001, decay * 0.7), 0, 0.6)


def whoosh(sec=0.25, lo=400, hi=2500):
	x = bandpass(noise(sec), lo, hi)
	n = len(x)
	return [v * math.sin(math.pi * i / n) ** 2 for i, v in enumerate(x)]


def crumble(sec=0.7, count=26, lp=1800):
	x = silence(sec)
	for _ in range(count):
		at = random.uniform(0, sec * 0.8)
		b = env(lowpass(noise(0.08), random.uniform(lp * 0.5, lp)), 0.001, random.uniform(0.01, 0.04))
		mix(x, b, at, random.uniform(0.3, 1.0) * (1.0 - at / sec))
	return x


def beep(f, sec, shape="sine"):
	return env(tone(f, sec, shape), 0.004, sec * 0.5, sec * 0.4)


def voice(f0, sec, drop=0.3):
	x = tone(lambda t: f0 * (1.0 - drop * t / sec), sec, "saw")
	x = bandpass(x, 200, 1100)
	return env(x, 0.02, sec * 0.4, sec * 0.3)


def arpeggio(freqs, step=0.11, sec=0.5):
	x = silence(step * len(freqs) + sec)
	for i, f in enumerate(freqs):
		note = env(tone(f, sec), 0.01, sec * 0.5)
		mix(note, env(tone(f * 2, sec), 0.01, sec * 0.3), 0, 0.25)
		mix(x, note, i * step, 0.7)
	return room(x, 0.2)


def build():
	s = {}
	s["shot_rifle"] = gunshot(2500, 1400, 0.07, 110, 0.32)
	s["shot_smg"] = gunshot(3000, 1800, 0.05, 130, 0.26, drive=1.4)
	s["shot_pistol"] = gunshot(3200, 1600, 0.045, 120, 0.25, drive=1.3, crack_decay=0.008)
	s["shot_shotgun"] = gunshot(1500, 900, 0.12, 80, 0.38, drive=2.2)
	s["shot_heavy"] = gunshot(2000, 1100, 0.11, 70, 0.42, drive=2.0, crack_decay=0.02)
	r = silence(1.3)
	mix(r, click(2200, 0.015), 0.05)
	mix(r, click(1500, 0.02), 0.12, 0.6)
	mix(r, click(2600, 0.012), 0.7)
	mix(r, click(1800, 0.02), 0.74, 0.8)
	mix(r, click(3200, 0.01), 1.12)
	mix(r, click(2400, 0.018), 1.17, 0.9)
	s["reload"] = r
	s["empty_click"] = click(3500, 0.008)
	st = thud(70, 0.035)
	mix(st, env(bandpass(noise(0.08), 900, 3500), 0.003, 0.02), 0.005, 0.35)
	s["step"] = st
	ex = env(lowpass(noise(2.2), 500), 0.002, 0.45)
	mix(ex, env(tone(lambda t: 55 - t * 10, 1.2), 0.002, 0.3), 0, 1.0)
	mix(ex, env(highpass(noise(0.3), 1500), 0.001, 0.05), 0, 0.7)
	mix(ex, crumble(1.6, 40, 2500), 0.15, 0.5)
	s["explosion"] = room(clip(ex, 2.5), 0.3)
	s["debris"] = crumble(0.8, 30, 1600)
	s["chip"] = env(bandpass(noise(0.06), 900, 4000), 0.0005, 0.012)
	wb = env(bandpass(noise(0.1), 500, 3000), 0.0005, 0.02)
	mix(wb, crumble(0.6, 14, 900), 0.02, 0.8)
	mix(wb, thud(150, 0.05), 0, 0.5)
	s["wood_break"] = wb
	s["debris_metal"] = clang([620, 1490, 2310, 3170], 0.35)
	s["ricochet"] = mix(env(tone(lambda t: 3400 - t * 7000, 0.28), 0.001, 0.1), env(highpass(noise(0.05), 3000), 0.0005, 0.01), 0, 0.7)
	rf = clang([210, 520, 1240], 0.25, 0.8)
	mix(rf, clang([260, 640, 1610], 0.25, 0.6), 0.25, 0.9)
	s["reinforce"] = rf
	bc = silence(0.9)
	for i, at in enumerate([0.0, 0.28, 0.55]):
		mix(bc, thud(180 + i * 10, 0.04), at)
		mix(bc, env(bandpass(noise(0.05), 800, 2600), 0.0005, 0.015), at, 0.6)
	s["barricade"] = bc
	s["melee_hit"] = mix(thud(120, 0.06), env(bandpass(noise(0.05), 600, 2500), 0.0005, 0.015), 0, 0.7)
	s["swing"] = whoosh(0.22, 500, 2600)
	eq = click(2000, 0.015)
	mix(eq, click(2800, 0.012), 0.09, 0.9)
	s["equip"] = eq
	vt = whoosh(0.2, 300, 1800)
	mix(vt, thud(90, 0.05), 0.17, 0.9)
	s["vault"] = vt
	s["hurt"] = voice(150, 0.22, 0.25)
	s["death"] = voice(120, 0.55, 0.45)
	s["hitmarker"] = env(tone(2300, 0.05), 0.0005, 0.012)
	s["beep"] = beep(1250, 0.12)
	ps = silence(0.6)
	for i, f in enumerate([800, 1000, 1250]):
		mix(ps, beep(f, 0.09), i * 0.14)
	s["plant_start"] = ps
	s["plant_beep"] = beep(1700, 0.08, "tri")
	al = silence(1.3)
	for i in range(6):
		mix(al, beep(880 if i % 2 == 0 else 660, 0.2, "square"), i * 0.21, 0.5)
	s["alarm"] = lowpass(al, 4000)
	dl = mix(tone(lambda t: 230 + 6 * math.sin(t * 40), 0.5, "saw"), tone(460, 0.5, "tri"), 0, 0.3)
	s["drone_loop"] = env(lowpass(dl, 1500), 0.05, 0.3, 0.2)
	s["ui_click"] = click(2600, 0.008, 0.8)
	s["round_win"] = arpeggio([523.25, 659.25, 783.99, 1046.5])
	s["round_lose"] = arpeggio([392.0, 311.13, 261.63, 196.0], 0.15, 0.7)
	rs = mix(env(tone(196, 0.9, "saw"), 0.05, 0.4, 0.3), env(tone(293.66, 0.9, "saw"), 0.05, 0.4, 0.3), 0.0, 0.7)
	s["round_start"] = room(lowpass(rs, 1200), 0.25)
	th = highpass(noise(1.0), 2500)
	th = [v * (0.4 + 0.2 * math.sin(i / SR * 30)) for i, v in enumerate(th)]
	for _ in range(25):
		mix(th, env(highpass(noise(0.02), 1500), 0.0005, 0.004), random.uniform(0, 0.95), random.uniform(0.6, 1.4))
	s["thermal"] = th
	s["sonar_ping"] = room(env(tone(lambda t: 1900 - t * 400, 0.5), 0.002, 0.12), 0.35)
	wr = silence(0.5)
	for _ in range(9):
		mix(wr, clang([random.uniform(2500, 4200), random.uniform(5000, 6500)], 0.04, 0.12), random.uniform(0, 0.38), random.uniform(0.3, 0.8))
	s["wire"] = wr
	cs = env(noise(0.14), 0.001, 0.05, 0.05)
	mix(cs, click(3000, 0.01), 0.0, 1.2)
	s["camera_switch"] = cs
	# Footsteps by surface (Combatant picks one with House.surface_at).
	sw = thud(105, 0.045)
	mix(sw, env(bandpass(noise(0.12), 300, 1300), 0.002, 0.03), 0.004, 0.5)
	mix(sw, env(bandpass(noise(0.06), 1800, 3200), 0.001, 0.008), 0.012, 0.15)
	s["step_wood"] = sw
	stl = thud(80, 0.025)
	mix(stl, env(bandpass(noise(0.05), 2200, 6500), 0.0004, 0.007), 0.002, 0.75)
	mix(stl, env(bandpass(noise(0.05), 2600, 7000), 0.0004, 0.005), 0.028, 0.35)
	s["step_tile"] = stl
	sc = thud(70, 0.03)
	mix(sc, env(bandpass(noise(0.12), 700, 3200), 0.001, 0.025), 0.003, 0.7)
	for _ in range(6):
		mix(sc, env(highpass(noise(0.01), 3000), 0.0003, 0.003), random.uniform(0.0, 0.06), random.uniform(0.1, 0.3))
	s["step_concrete"] = sc
	sg = env(bandpass(noise(0.22), 1200, 6000), 0.018, 0.06)
	mix(sg, thud(60, 0.03), 0.0, 0.35)
	for _ in range(10):
		mix(sg, env(bandpass(noise(0.015), 2500, 7000), 0.001, 0.004), random.uniform(0.0, 0.15), random.uniform(0.15, 0.4))
	s["step_grass"] = sg
	ld = thud(65, 0.08)
	mix(ld, env(lowpass(noise(0.2), 900), 0.001, 0.05), 0, 0.8)
	mix(ld, env(bandpass(noise(0.1), 800, 3000), 0.001, 0.02), 0.01, 0.4)
	s["land"] = ld
	bf = thud(70, 0.09)
	mix(bf, env(lowpass(noise(0.3), 700), 0.002, 0.08), 0.0, 0.9)
	mix(bf, thud(85, 0.05), 0.16, 0.5)
	s["body_fall"] = bf
	# A bullet passing close: a sharp supersonic crack, then the whine falling away.
	wz = env(highpass(noise(0.03), 4000), 0.0002, 0.004)
	mix(wz, env(tone(lambda t: 5200 - t * 9000, 0.18, "tri"), 0.003, 0.05), 0.004, 0.35)
	mix(wz, env(bandpass(noise(0.2), 1500, 5000), 0.01, 0.05), 0.006, 0.4)
	s["whiz"] = wz
	# Gunshot tails: heard after the shot (played with it). Outside a long rolling echo, inside a short slap.
	to = silence(2.4)
	for i, (at, g) in enumerate([(0.06, 1.0), (0.21, 0.7), (0.43, 0.5), (0.71, 0.35), (1.05, 0.22)]):
		mix(to, env(lowpass(noise(0.9), 900 - i * 120), 0.02, 0.25 + i * 0.05), at, g)
	mix(to, env(tone(lambda t: 60 - t * 8, 1.5), 0.03, 0.4), 0.05, 0.4)
	s["tail_out"] = lowpass(to, 1400)
	ti = silence(0.7)
	for at, g in [(0.012, 1.0), (0.027, 0.8), (0.045, 0.6), (0.07, 0.4)]:
		mix(ti, env(bandpass(noise(0.3), 300, 2400), 0.001, 0.06), at, g)
	s["tail_in"] = ti
	# Doors and props.
	do = env(bandpass(noise(0.5), 600, 2200), 0.05, 0.15, 0.15)
	do = [v * (0.6 + 0.4 * math.sin(i / SR * 70)) for i, v in enumerate(do)]
	mix(do, click(1600, 0.02), 0.0, 0.6)
	s["door_open"] = do
	dc = thud(95, 0.07)
	mix(dc, click(1900, 0.015), 0.01, 0.9)
	mix(dc, env(bandpass(noise(0.1), 500, 1800), 0.001, 0.03), 0.0, 0.6)
	s["door_close"] = dc
	ph = thud(140, 0.04)
	mix(ph, env(bandpass(noise(0.08), 700, 2600), 0.0005, 0.02), 0, 0.6)
	s["prop_hit"] = ph
	# Smoke grenade: pop, then a long hiss that fades.
	sm = click(1200, 0.03)
	hiss = highpass(noise(4.5), 1800)
	hiss = [v * min(1.0, i / (SR * 0.15)) * math.exp(-i / (SR * 2.0)) for i, v in enumerate(hiss)]
	mix(sm, hiss, 0.05, 0.5)
	s["smoke"] = sm
	return s


def main():
	force = "--force" in sys.argv
	os.makedirs(OUT, exist_ok=True)
	made = 0
	for name, data in build().items():
		if write(name, data, force=force):
			made += 1
	print("sons ecrits :", made)


if __name__ == "__main__":
	main()
