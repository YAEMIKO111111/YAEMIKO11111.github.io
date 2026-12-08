import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import mraf_role
import mraf_trial


class WindowsCompatibilityTests(unittest.TestCase):
    def test_command_keeps_task_one_argument_and_native_sandbox_read_only(self):
        task = '仅复算路径中有空格的文件 & "引号"'
        for mode in ("mxc", "elevated"):
            cmd = mraf_role.build_command(r"C:\Program Files\Codex\codex.exe", "请只读",
                                          "gpt-6.2-sol", task, mode)
            self.assertEqual(cmd[1:3], ["-c", f"windows.sandbox={mode}"])
            self.assertEqual(cmd[cmd.index("--sandbox") + 1], "read-only")
            self.assertEqual(cmd[cmd.index("-a") + 1], "never")
            self.assertIn("--ephemeral", cmd)
            self.assertEqual(cmd[-2:], ["--", task])

    def test_selects_only_native_executable_from_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "codex.cmd").touch()
            with patch.dict(os.environ, {"PATH": os.pathsep.join([".", str(folder)])}):
                with self.assertRaises(ValueError):
                    mraf_role.resolve_executable(windows=True)
                with self.assertRaises(ValueError):
                    mraf_role.resolve_executable(str(folder / "codex.cmd"), windows=True)
                exe = folder / "codex.exe"
                exe.touch()
                self.assertEqual(mraf_role.resolve_executable(windows=True), str(exe.resolve()))

    def test_detects_windows_reparse_attribute(self):
        with patch.object(Path, "lstat") as info:
            info.return_value.st_mode = stat.S_IFDIR
            info.return_value.st_file_attributes = stat.FILE_ATTRIBUTE_REPARSE_POINT
            self.assertTrue(mraf_trial.is_link(Path("junction")))

    def test_receipt_bytes_stay_utf8_lf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "交接.json"
            mraf_trial.write_json(path, {"note": "核验"})
            self.assertIn("核验".encode("utf-8"), path.read_bytes())
            self.assertNotIn(b"\r", path.read_bytes())

    def test_do_not_descend_into_unexpected_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "unexpected").mkdir()
            with self.assertRaisesRegex(ValueError, "unexpected directory"):
                mraf_trial.bundle_paths(base)

    def test_disclosure_accepts_utf8_input_without_utf8_locale(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "AI disclosure.jsonl"
            source = mraf_role.ROOT / "evidence" / "ai_use_synthetic.jsonl"
            path.write_bytes(source.read_bytes().replace(b"synthetic", "合成".encode("utf-8")))
            result = subprocess.run([sys.executable, "-X", "utf8=0", str(mraf_role.ROOT / "mraf_cli.py"),
                                     "disclosure", str(path)], capture_output=True,
                                    env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))
