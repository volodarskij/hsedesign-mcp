import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hsedesign_mcp import credentials as auth


class CredentialsTests(unittest.TestCase):
    def test_device_flow_polls_then_rotates_refresh_token(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"HSEDESIGN_TOKEN": ""}):
            target = Path(temp) / "local" / "token"
            replies = [
                {"device_code":"machine-code", "user_code":"human-code", "verification_uri":"https://auth.mediiia.ru/device", "expires_in":600},
                {"error":"authorization_pending"}, {"error":"slow_down"},
                {"access_token":"first", "refresh_token":"renew", "expires_in":180},
                {"access_token":"next", "refresh_token":"rotated", "expires_in":3600}]
            with patch.object(auth, "token_path", return_value=target), patch.object(auth, "_oauth", side_effect=replies) as send, patch.object(auth.time,"sleep") as sleep, patch("builtins.print"):
                auth.device_login("my-registered-client", "openid offline_access")
                self.assertEqual(auth.access_token(), "first")
                with patch.object(auth.time,"time",return_value=10**11):
                    self.assertEqual(auth.access_token(), "next")
                self.assertEqual(send.call_args.args[1]["refresh_token"], "renew")
                self.assertEqual(json.loads(target.read_text())["refresh_token"], "rotated")
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                self.assertEqual([c.args[0] for c in sleep.call_args_list], [5,5,10])
