"""Tests CLI du lanceur, sans installation d'Unreal."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from run_unreal_smoke import REQUIRED


@unittest.skipIf(os.name == "nt", "Le faux éditeur exécutable utilise un shebang POSIX.")
class SmokeRunnerTest(unittest.TestCase):
    def invoke(self, case, suite="all"):
        with tempfile.TemporaryDirectory(prefix="brèche fake ") as folder:
            root = Path(folder)
            project = root / "Breche.uproject"
            project.write_text("{}", encoding="utf-8")
            fake = root / "Fake UnrealEditor"
            fake.write_text(
                f"#!{sys.executable}\n"
                "import sys, time\n"
                "from pathlib import Path\n"
                f"reports = { {key: sorted(value) for key, value in REQUIRED.items()}!r}\n"
                f"case = {case!r}\n"
                "assert {'-game', '-nullrhi', '-nosound', '-unattended', '-BrecheTest'} <= set(sys.argv)\n"
                "assert Path(sys.argv[1]).is_file() and sys.argv[2] == '/Game/Breche/Maps/Pavillon'\n"
                "if case == 'timeout': time.sleep(10)\n"
                "if case == 'crash': sys.exit(5)\n"
                "names = reports['menus' if '-BrecheMenus' in sys.argv else 'match']\n"
                "if case == 'missing-check': names.pop()\n"
                "lines = ['BRECHE_TEST start, shots: no']\n"
                "statuses = ['FAIL' if case == 'failed' and i == 0 else 'OK' for i in range(len(names))]\n"
                "lines.extend(f'BRECHE_TEST {name} {status} detail' for name, status in zip(names, statuses))\n"
                "failures = statuses.count('FAIL')\n"
                "if case != 'missing-summary': lines.append(f'BRECHE_TEST done {len(names)} checks, {failures} failed, 1 s real')\n"
                "log = '\\n'.join('[2026.12.14-00.00.00:000][  0]LogBrecheTest: Display: ' + line for line in lines)\n"
                "if case == 'success': Path(next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('-abslog='))).write_text(log, encoding='utf-16')\n"
                "else: print(log)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            script = Path(__file__).with_name("run_unreal_smoke.py")
            result = subprocess.run(
                [sys.executable, str(script), "--editor", str(fake), "--project", str(project),
                 "--suite", suite, "--timeout", "0.5" if case == "timeout" else "10",
                 "--log-dir", str(root / "logs")],
                capture_output=True, text=True, timeout=15, check=False,
            )
            self.assertTrue(list((root / "logs").glob("*/match.stdout.log")))
            return result

    def test_runs_both_suites(self):
        result = self.invoke("success")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"match : {len(REQUIRED['match'])}", result.stdout)
        self.assertIn(f"menus : {len(REQUIRED['menus'])}", result.stdout)

    def test_rejects_bad_runs(self):
        for case, message in (
            ("failed", "contrôles échoués"), ("missing-summary", "résumé de fin absent"),
            ("missing-check", "contrôles absents"), ("timeout", "timed out"),
            ("crash", "code de sortie Unreal : 5"),
        ):
            with self.subTest(case=case):
                result = self.invoke(case, "match")
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
