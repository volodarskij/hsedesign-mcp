import unittest
from pathlib import Path
from unittest.mock import patch

from hsedesign_mcp import setup


class SetupTests(unittest.TestCase):
    def test_existing_session_is_reused_and_codex_configured(self):
        with patch.object(setup, 'access_token', return_value='existing'), \
             patch.object(setup, 'account_id') as verify, \
             patch.object(setup, 'device_login') as browser, \
             patch.object(setup.subprocess, 'run') as command:
            setup.configure('codex', '/path with spaces/hsedesign-mcp', Path('/material folder'), 'cli')
        verify.assert_called_once_with('existing')
        browser.assert_not_called()
        command.assert_called_once_with(
            ['codex', 'mcp', 'add', 'hsedesign', '--env', 'HSEDESIGN_MEDIA_ROOT=/material folder',
             '--', '/path with spaces/hsedesign-mcp'], check=True)

    def test_browser_login_runs_before_registration_and_is_checked(self):
        with patch.object(setup, 'access_token', return_value=None), \
             patch.object(setup, 'device_login') as browser, \
             patch.object(setup.subprocess, 'run') as command:
            browser.side_effect = lambda *a, **k: self.assertFalse(command.called)
            setup.configure('codex', '/mcp', Path('/materials'), 'registered-cli')
        browser.assert_called_once_with('registered-cli', setup.SCOPE, verify=setup.account_id)

    def test_first_run_uses_the_browser_without_a_client_id(self):
        with patch.object(setup, 'access_token', return_value=None), \
             patch.object(setup, 'configure_browser') as browser, \
             patch.object(setup.subprocess, 'run') as command:
            setup.configure('codex', '/mcp', Path('/materials'), None)
        browser.assert_called_once_with('codex')
        self.assertIn('HSEDESIGN_BROWSER_MODE=1', command.call_args.args[0])

    def test_cancelled_browser_setup_preserves_native_configuration(self):
        with patch.object(setup, 'access_token') as token, \
             patch.object(setup, 'configure_browser', side_effect=ValueError("Вход отменён")), \
             patch.object(setup.subprocess, 'run') as command, self.assertRaises(ValueError):
            setup.configure('codex', '/mcp', Path('/materials'), 'existing-cli', browser_mode=True)
        token.assert_not_called()
        command.assert_not_called()

    def test_skip_login_does_not_read_or_write_credentials(self):
        with patch.object(setup, 'access_token') as token, \
             patch.object(setup, 'device_login') as browser, \
             patch.object(setup.subprocess, 'run') as command:
            setup.configure('codex', '/mcp', Path('/materials'), None, skip_login=True)
        token.assert_not_called()
        browser.assert_not_called()
        command.assert_called_once()
