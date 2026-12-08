import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "release_sums.py"


class ReleaseSumsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.root = self.workspace / "release"
        self.root.mkdir()

    def run_cli(self, *args, content=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], input=content, capture_output=True, encoding="utf-8",
        )

    def test_manifest_sorts_relative_paths_and_verifies_binary_files(self):
        files = {"app archive.zip": b"\x00\xff", "doc.txt": b"notes"}
        for name, data in files.items():
            (self.root / name).write_bytes(data)
        build = self.run_cli("build", "--root", self.root, "doc.txt", "app archive.zip")

        self.assertEqual(build.returncode, 0, build.stderr)
        self.assertEqual(build.stdout.splitlines(), [
            f"{hashlib.sha256(data).hexdigest()}  {name}" for name, data in files.items()
        ])
        checked = self.run_cli("check", "--root", self.root, "-", content=build.stdout)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertEqual(checked.stdout, "Verified 2 file(s).\n")

    def test_changed_file_causes_verification_failure(self):
        artifact = self.root / "archive"
        artifact.write_bytes(b"version one")
        build = self.run_cli("build", "--root", self.root, "archive")
        self.assertEqual(build.returncode, 0, build.stderr)
        artifact.write_bytes(b"version two")

        checked = self.run_cli("check", "--root", self.root, "-", content=build.stdout)
        self.assertEqual(checked.returncode, 1)
        self.assertIn("SHA-256 mismatch", checked.stderr)

    def test_duplicate_manifest_entries_are_invalid(self):
        line = f"{'f' * 64}  sample.txt\n"
        checked = self.run_cli("check", "--root", self.root, "-", content=line * 2)

        self.assertEqual(checked.returncode, 2)
        self.assertIn("line 2: duplicate release path", checked.stderr)

    def test_file_link_must_resolve_inside_the_root(self):
        outside = self.workspace / "other"
        outside.write_bytes(b"fixture")
        try:
            (self.root / "link").symlink_to(outside)
        except OSError:
            self.skipTest("symlinks are unavailable")

        build = self.run_cli("build", "--root", self.root, "link")
        self.assertEqual(build.returncode, 2)
        self.assertEqual(build.stdout, "")
        self.assertIn("inside the root", build.stderr)

    def test_check_rejects_a_file_passed_as_the_release_directory(self):
        root_file = self.workspace / "file"
        root_file.write_bytes(b"fixture")
        line = f"{'f' * 64}  sample.txt\n"
        checked = self.run_cli("check", "--root", root_file, "-", content=line)

        self.assertEqual(checked.returncode, 2)
        self.assertIn("expected a directory for --root", checked.stderr)
