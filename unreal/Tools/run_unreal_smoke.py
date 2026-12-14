#!/usr/bin/env python3
"""Exécute les tests de match et de menus de Brèche, sans rendu ni son."""

import argparse
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile

MAP = "/Game/Breche/Maps/Pavillon"
REQUIRED = {
    "match": set("spawn door_restore prep_shortcut door_f door_bullet wall_bullet wall_breach reinforce bots_see bots_move bots_shoot ragdoll rounds door_bot".split()),
    "menus": set("menu_main menu_options menu_select menu_round menu_mouse menu_pause menu_resume menu_spectate menu_next_round menu_spectate_reset menu_over menu_quit".split()),
}
MARKER = re.compile(r"(?:^|\bLogBrecheTest:\s+(?:Display:\s+)?)BRECHE_TEST\s+([^\r\n]+)", re.MULTILINE)
REPORT = re.compile(r"([a-z][a-z0-9_]*)\s+(OK|FAIL)(?:\s|$)")
DONE = re.compile(r"done (\d+) checks, (\d+) failed(?:,|$)")


def verify_log(log, suite):
    messages = [m.group(1).strip() for m in MARKER.finditer(log)]
    reports = {}
    summary = None
    started = False
    for message in messages:
        if message.startswith("start,"):
            if started:
                raise ValueError("plusieurs démarrages de test")
            started = True
        report = REPORT.match(message)
        if report:
            name, verdict = report.groups()
            if not started or summary is not None or name in reports:
                raise ValueError(f"contrôle hors séquence ou répété : {name}")
            reports[name] = verdict
        done = DONE.match(message)
        if done:
            if not started or summary is not None:
                raise ValueError("résumé hors séquence ou répété")
            summary = tuple(map(int, done.groups()))
    if summary is None:
        raise ValueError("résumé de fin absent")
    failed = sorted(name for name, result in reports.items() if result == "FAIL")
    if summary != (len(reports), len(failed)):
        raise ValueError("le résumé ne correspond pas au détail du journal")
    if failed:
        raise ValueError("contrôles échoués : " + ", ".join(failed))
    missing = REQUIRED[suite] - reports.keys()
    if missing:
        raise ValueError("contrôles absents : " + ", ".join(sorted(missing)))
    return len(reports)


def run(editor, project, suite, timeout, log_dir):
    stdout_path = log_dir / f"{suite}.stdout.log"
    engine_path = log_dir / f"{suite}.unreal.log"
    cmd = [
        str(editor), str(project), MAP, "-game", "-nullrhi", "-nosound",
        "-unattended", "-stdout", "-FullStdOutLogOutput", "-BrecheTest",
        f"-abslog={engine_path}",
    ]
    if suite == "menus":
        cmd.append("-BrecheMenus")
    with stdout_path.open("wb") as output:
        child = subprocess.run(
            cmd, cwd=project.parent, stdin=subprocess.DEVNULL,
            stdout=output, stderr=subprocess.STDOUT, timeout=timeout, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if child.returncode:
        raise ValueError(f"code de sortie Unreal : {child.returncode}")
    # Prefer the engine's own full journal when available; the stdout stream is
    # useful for cooked builds or launchers which do not produce that journal.
    for path in (engine_path, stdout_path):
        if path.is_file():
            data = path.read_bytes()
            encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
            log = data.decode(encoding, errors="replace")
            if MARKER.search(log):
                return verify_log(log, suite)
    raise ValueError("journal de test absent")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--editor", required=True, type=Path, help="Chemin vers UnrealEditor-Cmd.exe ou UnrealEditor")
    parser.add_argument("--project", type=Path, default=Path(__file__).resolve().parents[1] / "Breche.uproject")
    parser.add_argument("--suite", choices=["all", *REQUIRED], default="all")
    parser.add_argument("--timeout", type=float, default=180, help="Temps maximal par suite, en secondes")
    parser.add_argument("--log-dir", type=Path, default=Path("build/test_logs/unreal"))
    args = parser.parse_args(argv)
    editor, project = args.editor.resolve(), args.project.resolve()
    if not editor.is_file():
        parser.error(f"éditeur introuvable : {editor}")
    if not project.is_file() or project.suffix.lower() != ".uproject":
        parser.error(f"projet Unreal introuvable ou invalide : {project}")
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("--timeout doit être positif et fini")
    directory = args.log_dir.resolve()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        log_dir = Path(tempfile.mkdtemp(prefix="breche-smoke-", dir=directory))
    except OSError as exc:
        print(f"Impossible de créer les journaux : {exc}", file=sys.stderr)
        return 1
    print(f"Journaux : {log_dir}", flush=True)
    failed = False
    for suite in REQUIRED if args.suite == "all" else (args.suite,):
        try:
            count = run(editor, project, suite, args.timeout, log_dir)
            print(f"{suite} : {count} contrôles réussis")
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            failed = True
            print(f"{suite} : ÉCHEC ({exc})", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
