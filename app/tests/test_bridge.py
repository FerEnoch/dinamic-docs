import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('proof_tests', ROOT / 'proof/test_adjudicacion.py')
proof_tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proof_tests)


class BridgeTest(proof_tests.AdjudicacionTest):
    def test_bridge_matches_cli_and_revisions(self):
        app_output = self.root / 'app-output'
        for _ in range(2):
            cli = self.run_proof()
            app = subprocess.run([sys.executable, '-B', str(ROOT / 'app/bridge.py'),
                                  str(ROOT / 'proof/run_adjudicacion.py'), str(self.catalog), str(app_output)],
                                 capture_output=True, text=True)
            self.assertEqual((cli.returncode, cli.stderr), (0, ''))
            self.assertEqual((app.returncode, app.stderr), (0, ''))
            self.assertEqual(app.stdout.replace(str(app_output), str(self.output)), cli.stdout)
            self.assertEqual(self.snapshot(), {str(p.relative_to(app_output)): p.read_bytes() if p.is_file() else None
                                                for p in app_output.rglob('*')})

    def test_missing_template_leaves_output_unchanged(self):
        app_output = self.root / 'app-output'
        app_output.mkdir()
        (app_output / 'keep').write_bytes(b'unchanged')
        (self.models / 'informe.odt').unlink()
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'app/bridge.py'),
                                 str(ROOT / 'proof/run_adjudicacion.py'), str(self.catalog), str(app_output)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        self.assertIn('error: informe: falta el archivo', result.stderr)
        self.assertEqual([(p.name, p.read_bytes()) for p in app_output.iterdir()], [('keep', b'unchanged')])


if __name__ == '__main__':
    unittest.main()
