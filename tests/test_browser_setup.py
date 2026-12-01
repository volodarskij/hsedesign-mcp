import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from hsedesign_mcp import browser_setup as setup


class BrowserSetupTests(unittest.TestCase):
    def run_login(self, result, answer=""):
        @asynccontextmanager
        async def streams(*args, **kwargs):
            yield None, None

        calls = []
        fake_session = AsyncMock()

        async def call_tool(name, params):
            calls.append(name)
            return SimpleNamespace(isError=False, content=[SimpleNamespace(text=result)])

        fake_session.call_tool.side_effect = call_tool

        @asynccontextmanager
        async def session(*args, **kwargs):
            yield fake_session

        with patch.object(setup, "stdio_client", streams), patch.object(setup, "ClientSession", session), \
             patch("builtins.input", side_effect=[answer, "q"]), patch("builtins.print"):
            asyncio.run(setup.manual_login(["npx", "test"], {}))
        return calls

    def test_manual_login_checks_visible_site_and_closes_its_instance(self):
        self.assertEqual(self.run_login("### Result\ntrue\n### Ran Playwright code\n..."),
                         ["browser_navigate", "browser_evaluate", "browser_close"])

    def test_rejects_unfinished_or_cancelled_login(self):
        with self.assertRaisesRegex(RuntimeError, "отменена"):
            self.run_login("### Result\nfalse\n")
        with self.assertRaisesRegex(RuntimeError, "отменена"):
            self.run_login("### Result\ntrue\n", answer="q")

    def test_gui_login_can_use_callbacks_without_a_terminal(self):
        class FakeSession:
            async def initialize(self):
                pass

            async def call_tool(self, name, params):
                value = "### Result\ntrue" if name == "browser_evaluate" else ""
                return SimpleNamespace(isError=False, content=[SimpleNamespace(text=value)])

        @asynccontextmanager
        async def streams(*args, **kwargs):
            yield None, None

        @asynccontextmanager
        async def session(*args, **kwargs):
            yield FakeSession()

        prompts = []
        notices = []
        with patch.object(setup, "stdio_client", streams), patch.object(setup, "ClientSession", session), \
             patch("builtins.input", side_effect=AssertionError), patch("builtins.print", side_effect=AssertionError):
            asyncio.run(setup.manual_login(["node"], {},
                        confirm=lambda msg: prompts.append(msg) is None, notify=notices.append))
        self.assertEqual(len(prompts), 1)
        self.assertIn("ВШЭ", notices[0])

    def test_bundle_prefers_installed_browser(self):
        with tempfile.TemporaryDirectory() as temp:
            bundle = Path(temp) / "bundle with spaces"
            node = bundle / ("node.exe" if setup.os.name == "nt" else "node")
            mcp = bundle / "node_modules/@playwright/mcp/cli.js"
            mcp.parent.mkdir(parents=True)
            node.touch()
            mcp.touch()
            profile = Path(temp) / "data/profile"
            with patch.object(setup, "browser_executable", return_value="/system/browser"), \
                 patch.object(setup.subprocess, "run", side_effect=AssertionError):
                command = setup.bundled_browser_command(bundle, profile)
            self.assertEqual(command[:2], [str(node), str(mcp)])
            self.assertEqual(command[command.index("--executable-path") + 1], "/system/browser")
            self.assertEqual(command[command.index("--user-data-dir") + 1], str(profile))
            self.assertTrue(profile.is_dir())

    def test_bundle_fetches_missing_browser_once_and_reuses_versioned_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            node = root / ("node.exe" if setup.os.name == "nt" else "node")
            mcp = root / "node_modules/@playwright/mcp/cli.js"
            cli = root / "node_modules/playwright/cli.js"
            for file in [node, mcp, cli]:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.touch()
            profile = root / "user/profile"
            cache = profile.parent / "engines"
            browser = cache / "chromium-version/chrome"
            downloads = []
            notices = []

            def run(args, **opts):
                self.assertEqual(str(args[0]), str(node))
                self.assertEqual(opts["env"]["PLAYWRIGHT_BROWSERS_PATH"], str(cache))
                if "install" in args:
                    self.assertIn(str(cli), [str(s) for s in args])
                    self.assertIn("--no-shell", args)
                    self.assertIn("chromium", args)
                    downloads.append(True)
                    browser.parent.mkdir(parents=True)
                    browser.touch()
                return SimpleNamespace(stdout=str(browser) + "\n", returncode=0)

            with patch.object(setup, "browser_executable", return_value=None), \
                 patch.object(setup.subprocess, "run", side_effect=run):
                for _ in range(2):
                    command = setup.bundled_browser_command(root, profile, notify=notices.append)
                    self.assertEqual(command[command.index("--executable-path") + 1], str(browser))
            self.assertEqual((len(downloads), len(notices)), (1, 1))

    def test_managed_download_failure_explains_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "cli.js").touch()
            responses = [SimpleNamespace(stdout=str(root / "absent"), returncode=0),
                         SimpleNamespace(returncode=1)]
            with patch.object(setup.subprocess, "run", side_effect=responses), \
                 self.assertRaisesRegex(RuntimeError, "подключение к интернету"):
                setup._managed_browser(root / "node", root, root / "cache", None)

    def test_explicit_browser_data_directory_must_be_absolute(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.dict(setup.os.environ, {"HSEDESIGN_BROWSER_DATA_DIR": temp}):
            self.assertEqual(setup.data_directory(), Path(temp))
        with patch.dict(setup.os.environ, {"HSEDESIGN_BROWSER_DATA_DIR": "relative"}), \
             self.assertRaisesRegex(ValueError, "абсолютный"):
            setup.data_directory()

    def test_incomplete_bundle_fails_before_profile_creation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "сборк"):
                setup.bundled_browser_command(root, root / "profile")
            self.assertFalse((root / "profile").exists())

    def test_windows_launch_does_not_use_shell_for_npx_cmd(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            npx = root / 'npx.cmd'
            script = root / 'node_modules/npm/bin/npx-cli.js'
            script.parent.mkdir(parents=True)
            script.touch()
            self.assertEqual(setup.npx_command('node.exe', str(npx), 'win32'),
                             ['node.exe', str(script)])

    def test_login_confirmation_and_close_precede_registration(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(setup, 'browser_command', return_value=['npx','test']), \
             patch.object(setup, 'data_directory', return_value=Path(temp)), \
             patch.object(setup, 'manual_login', new_callable=AsyncMock) as login, \
             patch.object(setup.subprocess, 'run') as run:
            setup.configure_browser('codex')
            login.assert_awaited_once()
            command = run.call_args.args[0]
            self.assertTrue(command[:4] == ['codex','mcp','add','hsedesign-browser'])
            self.assertEqual(command[command.index('--')+1:], login.await_args.args[0])

    def test_cancelled_login_does_not_register_browser(self):
        with tempfile.TemporaryDirectory() as temp, \
             patch.object(setup, 'browser_command', return_value=['npx', 'test']), \
             patch.object(setup, 'data_directory', return_value=Path(temp)), \
             patch.object(setup, 'manual_login', side_effect=RuntimeError('cancelled')), \
             patch.object(setup.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'cancelled'):
                setup.configure_browser('codex')
            run.assert_not_called()
