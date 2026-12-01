"""Configure the installed stdio server in a local Codex client."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sysconfig

from .credentials import access_token, device_login, token_login
from .browser_setup import configure_browser
from .site import Site, SiteError

SCOPE = "openid api2.full_access offline_access"


def account_id(token):
    return Site(token)._account_id()


def configure(codex, server, media_root, client, *, skip_login=False, manual_token=False, browser_mode=False):
    if manual_token:
        token_login(verify=account_id)
    elif not skip_login and not browser_mode:
        try:
            token = access_token()
            if token:
                account_id(token)
        except (ValueError, SiteError):
            if not client:
                raise
            token = None
        if not token:
            if client:
                device_login(client, SCOPE, verify=account_id)
            else:
                browser_mode = True

    env_args = ["--env", f"HSEDESIGN_MEDIA_ROOT={media_root}"]
    if browser_mode:
        configure_browser(codex)
        env_args += ["--env", "HSEDESIGN_BROWSER_MODE=1"]
    subprocess.run(
        [codex, "mcp", "add", "hsedesign", *env_args, "--", server],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description="Подключить DEZIIIGN MCP к локальному Codex")
    parser.add_argument("--media-root", default=os.environ.get("HSEDESIGN_MEDIA_ROOT", os.getcwd()),
                        help="Папка материалов (по умолчанию текущая папка)")
    parser.add_argument("--client-id", default=os.environ.get("HSEDESIGN_OAUTH_CLIENT_ID"),
                        help="Публичный OAuth client_id DEZIIIGN с разрешённым Device Flow")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--browser", action="store_true", help="Войти вручную через сайт и работать в его редакторе")
    mode.add_argument("--token", action="store_true", help="Ввести access token вручную")
    mode.add_argument("--skip-login", action="store_true", help="Зарегистрировать MCP без проверки входа")
    args = parser.parse_args()
    codex = shutil.which("codex")
    if not codex:
        parser.error("Команда codex не найдена. Установите Codex CLI и проверьте PATH.")
    server = Path(sysconfig.get_path("scripts")) / ("hsedesign-mcp.exe" if os.name == "nt" else "hsedesign-mcp")
    if not server.is_file():
        parser.error("Не найден установленный сервер hsedesign-mcp.")
    media_root = Path(args.media_root).expanduser().resolve()
    if not media_root.is_dir():
        parser.error(f"Папка материалов не найдена: {media_root}")
    try:
        configure(codex, str(server), media_root, args.client_id,
                  skip_login=args.skip_login, manual_token=args.token, browser_mode=args.browser)
    except (OSError, ValueError, SiteError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
    print("MCP настроен. Откройте новую сессию Codex.")


if __name__ == "__main__":
    main()
