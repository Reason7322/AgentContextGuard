import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agentcontextguard import Refusal
from agentcontextguard.service import UNIT, install, unsafe_roots


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.config = self.home / ".config"
        self.unit = self.config / "systemd" / "user" / UNIT
        self.image = self.home / "My Apps" / "guard.AppImage"
        self.image.parent.mkdir()
        self.image.write_bytes(b"\x7fELF1234AI\x02")
        self.image.chmod(0o700)
        env = patch.dict(os.environ, {"HOME": str(self.home), "APPIMAGE": str(self.image),
                                      "APPDIR": "/tmp/.mount_guard"}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_temporary_refusal_before_any_writes(self):
        with self.assertRaisesRegex(Refusal, "local/bin/AgentContextGuard"):
            install(self.config)
        self.assertFalse(self.config.exists())

    def test_downloads_and_symlink(self):
        downloads = self.home / "Downloads"
        downloads.mkdir()
        target = self.image.rename(downloads / self.image.name)
        self.image.symlink_to(target)
        self.assertIn(downloads, list(unsafe_roots(self.config)))
        with patch("agentcontextguard.service.unsafe_roots", return_value=[downloads]):
            for image in (self.image, target):
                os.environ["APPIMAGE"] = str(image)
                with self.assertRaisesRegex(Refusal, "download location"):
                    install(self.config)
        self.assertFalse(self.unit.exists())

    def test_custom_downloads(self):
        self.config.mkdir()
        (self.config / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/My Apps"\n')
        self.assertIn(self.image.parent, list(unsafe_roots(self.config)))

    def test_install_and_collision(self):
        with patch("agentcontextguard.service.unsafe_roots", return_value=[]):
            with patch("builtins.print"):
                self.assertEqual(install(self.config), 0)
            self.assertIn(f'ExecStart="{self.image}" watch\n', self.unit.read_text())
            self.assertNotIn(".mount_guard", self.unit.read_text())
            self.unit.write_text("existing custom unit")
            with self.assertRaisesRegex(Refusal, "already exists"):
                install(self.config)
            self.assertEqual(self.unit.read_text(), "existing custom unit")

    def test_source_and_unsafe_input(self):
        del os.environ["APPIMAGE"]
        with self.assertRaisesRegex(Refusal, "run from"):
            install(self.config)
        with patch("agentcontextguard.service.unsafe_roots", return_value=[]):
            os.environ["APPIMAGE"] = str(self.image.rename(self.home / 'bad"\nExecStart=x'))
            with self.assertRaisesRegex(Refusal, "unsupported path"):
                install(self.config)
        self.assertFalse(self.unit.exists())
