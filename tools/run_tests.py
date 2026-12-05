"""Runs the test modes of tests/runner.tscn without disturbing the desktop.

	python tools/run_tests.py [modes...] [--shots]

Without --shots (the default), Godot runs headless: no window, no sound, no screenshots, only the
game logic and the script errors. With --shots, the window is opened off-screen, without focus and
without sound, so the screenshots in build/screens/ are taken without taking the foreground.
Modes default to all of them. Prints one line per mode and exits with 1 if any mode failed.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GODOT = r"C:\Users\Luffy\Godot\Godot_v4.7.2-stable_win64_console.exe"
MODES = ["nav", "menu", "models", "fps", "play", "play_def", "map", "match"]
LIMIT = 900
# Read by Godot before the window exists (removed after the run): no focus, far off-screen.
OVERRIDE = """[display]

window/size/no_focus=true
window/size/initial_position_type=0
window/size/initial_position=Vector2i(-20000, -20000)
"""


def run(mode, shots, log_dir):
	args = [GODOT, "--audio-driver", "Dummy", "--path", ROOT, "res://tests/runner.tscn", "--", mode]
	kw = {}
	if shots:
		si = subprocess.STARTUPINFO()
		si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
		si.wShowWindow = 4  # SW_SHOWNOACTIVATE
		kw["startupinfo"] = si
	else:
		args.insert(1, "--headless")
	log = os.path.join(log_dir, "test_%s.log" % mode)
	try:
		with open(log, "w", encoding="utf-8", errors="replace") as f:
			code = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, timeout=LIMIT, cwd=ROOT, **kw).returncode
	except subprocess.TimeoutExpired:
		code = -1
	text = open(log, encoding="utf-8", errors="replace").read()
	errors = [l for l in text.splitlines() if re.match(r"\s*(SCRIPT )?ERROR", l)]
	done = "RUNNER DONE" in text
	return code, errors, done, log


def main():
	argv = sys.argv[1:]
	shots = "--shots" in argv
	modes = [a for a in argv if not a.startswith("--")] or MODES
	log_dir = os.path.join(ROOT, "build", "test_logs")
	os.makedirs(log_dir, exist_ok=True)
	override = os.path.join(ROOT, "override.cfg")
	failed = False
	try:
		if shots:
			with open(override, "w", encoding="utf-8", newline="\n") as f:
				f.write(OVERRIDE)
		for mode in modes:
			code, errors, done, log = run(mode, shots, log_dir)
			ok = code == 0 and done and not errors
			failed |= not ok
			print("%-9s %s  exit=%s  errors=%d  (%s)" % (mode, "OK " if ok else "FAIL", code, len(errors), os.path.relpath(log, ROOT)))
			for line in errors[:8]:
				print("    " + line.strip())
			sys.stdout.flush()
	finally:
		if os.path.exists(override):
			os.remove(override)
	sys.exit(1 if failed else 0)


if __name__ == "__main__":
	main()
