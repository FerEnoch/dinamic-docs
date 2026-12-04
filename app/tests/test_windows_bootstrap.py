"""Git behavior relied on by the standalone Windows bootstrap."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = Path("app/src-tauri/gen/schemas")


@unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(), "Requires a Git checkout")
class WindowsBootstrapTests(unittest.TestCase):
    def test_generated_schemas_do_not_block_a_second_build(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        def git(cwd, *args):
            result = subprocess.run(
                ["git", "-C", str(cwd), "-c", "user.name=Test",
                 "-c", "user.email=test@example.invalid", *args],
                env=env, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stderr, "")
            return result.stdout

        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp)
            git(clone, "init", "-q")
            shutil.copyfile(ROOT / ".gitignore", clone / ".gitignore")
            generated = clone / SCHEMAS
            generated.mkdir(parents=True)
            for name in git(ROOT, "ls-files", "--", SCHEMAS.as_posix()).splitlines():
                shutil.copyfile(ROOT / name, clone / name)
            git(clone, "add", ".")
            git(clone, "commit", "-qm", "Initial checkout")

            (generated / "windows-schema.json").write_text("{}\n", encoding="utf-8")
            (generated / "desktop-schema.json").write_text("{}\n", encoding="utf-8")
            status = ("status", "--porcelain", "--untracked-files=all")
            self.assertEqual(git(clone, *status), "")

            local = clone / "operator.txt"
            local.write_bytes(b"local work\n")
            self.assertEqual(git(clone, *status), "?? operator.txt\n")
            self.assertEqual(local.read_bytes(), b"local work\n")
