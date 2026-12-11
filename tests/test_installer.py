import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTALL_SH = ROOT / "install.sh"
INSTALL_FISH = ROOT / "install.fish"


class InstallerTests(unittest.TestCase):
    def test_posix_installer_parses_in_common_shells(self):
        for name in ("sh", "dash", "bash", "zsh"):
            shell = shutil.which(name)
            if not shell:
                continue
            with self.subTest(shell=name):
                result = subprocess.run(
                    [shell, "-n", str(INSTALL_SH)], capture_output=True, text=True
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_fish_launcher_parses_when_fish_is_available(self):
        fish = shutil.which("fish")
        if not fish:
            self.skipTest("fish is not installed")
        result = subprocess.run(
            [fish, "-n", str(INSTALL_FISH)], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_shell_startup_files_are_native_and_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary_home:
            home = Path(temporary_home)
            fake_bin = home / "fake-bin"
            fake_bin.mkdir()
            fake_python = fake_bin / "python3"
            fake_python.write_text(
                "#!/bin/sh\n"
                'if [ "${1-}" = "-c" ]; then exit 0; fi\n'
                'if [ "${1-}" = "-m" ] && [ "${2-}" = "venv" ]; then\n'
                '  mkdir -p "$3/bin"\n'
                '  printf \'#!/bin/sh\\nexit 0\\n\' > "$3/bin/python"\n'
                '  printf \'#!/bin/sh\\nexit 0\\n\' > "$3/bin/drafnir"\n'
                '  chmod +x "$3/bin/python" "$3/bin/drafnir"\n'
                '  exit 0\n'
                "fi\n"
                "exit 1\n"
            )
            fake_python.chmod(0o755)
            env = os.environ.copy()
            env["HOME"] = str(home)
            env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", "")

            for shell, expected_files in (
                ("bash", (".bashrc", ".profile")),
                ("zsh", (".zshrc",)),
                ("dash", (".profile",)),
                ("fish", (".config/fish/config.fish",)),
            ):
                with self.subTest(shell=shell):
                    result = subprocess.run(
                        ["sh", str(INSTALL_SH), "--shell", shell],
                        cwd=ROOT,
                        env=env,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    result = subprocess.run(
                        ["sh", str(INSTALL_SH), "--shell", shell],
                        cwd=ROOT,
                        env=env,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)

                    for relative_path in expected_files:
                        config = (home / relative_path).read_text()
                        self.assertEqual(config.count("# >>> Drafnir PATH >>>"), 1)
                        if shell == "fish":
                            self.assertIn('set -gx PATH "$HOME/.local/bin" $PATH', config)
                        else:
                            self.assertIn('export PATH', config)

            self.assertTrue((home / ".local/bin/drafnir").is_symlink())


if __name__ == "__main__":
    unittest.main()
