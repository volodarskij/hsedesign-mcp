import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import tomlkit

from hsedesign_mcp import desktop


class DesktopTests(unittest.TestCase):
    def test_existing_config_and_user_options_survive_repeat_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            config = directory / "config.toml"
            runner = directory / "installed build" / "DEZIIIGN-MCP"
            config.write_text('# my comment\nmodel = "model-name"\n[mcp_servers.other]\ncommand = "keep"\n'
                              '[mcp_servers.hsedesign]\ncommand = "old"\nenabled = false\n'
                              'disabled_tools = ["search_tags"]\n[mcp_servers.hsedesign.env]\n'
                              'CUSTOM_PORTFOLIO = "yes"\n[mcp_servers.hsedesign-browser.env]\n'
                              'HSEDESIGN_BROWSER_DATA_DIR = "/custom/browser"\n', encoding="utf-8")
            desktop.configure_codex(config, runner)
            first = config.read_bytes()
            desktop.configure_codex(config, runner)
            self.assertEqual(config.read_bytes(), first)
            self.assertIn(b"# my comment", first)
            servers = tomlkit.parse(first.decode())["mcp_servers"]
            self.assertEqual(servers["other"]["command"], "keep")
            self.assertTrue(servers["hsedesign"]["enabled"])
            self.assertEqual(servers["hsedesign"]["disabled_tools"], ["search_tags"])
            self.assertEqual(servers["hsedesign"]["env"]["CUSTOM_PORTFOLIO"], "yes")
            self.assertEqual(servers["hsedesign"]["env"]["HSEDESIGN_BROWSER_MODE"], "1")
            self.assertEqual(servers["hsedesign-browser"]["command"], str(runner))
            self.assertEqual(servers["hsedesign-browser"]["args"], ["--serve-browser"])
            browser = servers["hsedesign-browser"]
            for name in ("DISPLAY", "PROGRAMFILES", "PROGRAMFILES(X86)", "HSEDESIGN_BROWSER_DATA_DIR"):
                self.assertIn(name, browser["env_vars"])
            self.assertEqual(browser["env"]["HSEDESIGN_BROWSER_DATA_DIR"], "/custom/browser")

    def test_malformed_config_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.toml"
            config.write_bytes(b"bad = [\n")
            with self.assertRaises(ValueError):
                desktop.configure_codex(config, Path(tmp) / "runner")
            self.assertEqual(config.read_bytes(), b"bad = [\n")

    def test_installs_only_bundle_files_and_reuses_version(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(desktop.sys, "platform", "linux"):
            directory = Path(tmp)
            unpacked = directory / "download"
            unpacked.mkdir()
            source = unpacked / "DEZIIIGN"
            source.write_bytes(b"binary")
            (unpacked / "_internal").mkdir()
            (unpacked / "runtime").mkdir()
            (unpacked / "runtime" / "node").write_bytes(b"node")
            (unpacked / "private.txt").write_text("other")
            versions = directory / "permanent" / "versions"
            installed = desktop.install_bundle(source, versions, "1.0")
            self.assertTrue(installed.is_relative_to(versions))
            self.assertTrue((installed.parent / "runtime/node").is_file())
            self.assertFalse((installed.parent / "private.txt").exists())
            self.assertEqual(desktop.install_bundle(installed, versions, "1.0"), installed)
            upgraded = desktop.install_bundle(source, versions, "2.0")
            self.assertNotEqual(upgraded, installed)
            self.assertTrue(installed.is_file())

    def test_missing_runtime_leaves_no_configured_version(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(desktop.sys, "platform", "linux"):
            root = Path(tmp)
            (root / "DEZIIIGN").touch()
            versions = root / "installed"
            with self.assertRaises((ValueError, FileNotFoundError)):
                desktop.install_bundle(root / "DEZIIIGN", versions, "1.0")
            self.assertFalse((versions / "1.0").exists())

    def test_macos_bundle_preserves_internal_symlinks(self):
        if os.name == "nt":
            self.skipTest("Test uses POSIX app symlinks")
        with tempfile.TemporaryDirectory() as tmp, patch.object(desktop.sys, "platform", "darwin"):
            root = Path(tmp)
            app = root / "DEZIIIGN.app"
            macos = app / "Contents" / "MacOS"
            runtime = app / "Contents" / "Resources" / "runtime"
            runtime.mkdir(parents=True)
            macos.mkdir()
            for exe in ("DEZIIIGN", "DEZIIIGN-MCP"):
                (macos / exe).touch()
            (runtime / "node").touch()
            (runtime / "ref").symlink_to("node")
            installed = desktop.install_bundle(macos / "DEZIIIGN", root / "versions", "1")
            self.assertEqual(installed.name, "DEZIIIGN-MCP")
            self.assertTrue((desktop.runtime_for(installed) / "ref").is_symlink())


if __name__ == "__main__":
    unittest.main()
