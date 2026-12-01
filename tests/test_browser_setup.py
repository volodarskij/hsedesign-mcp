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
