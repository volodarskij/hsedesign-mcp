"""Connect the official Playwright MCP to a separate DEZIIIGN browser profile."""

import asyncio
from datetime import timedelta
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


PLAYWRIGHT_MCP_VERSION = "0.0.86"
SITE = "https://deziiign.com/"
# Require a visible account action after the user returns from university SSO.
# No credentials, storage or account details are returned to the installer.
RETURNED_TO_SITE = r"""() => {
  if (location.origin !== "https://deziiign.com" || location.pathname === "/login/callback")
    return false;
  const lines = (document.body?.innerText || "").split(/\n/).map(line => line.trim());
  return lines.some(line => /^(?:выйти(?: из (?:аккаунта|профиля))?|выход(?: из аккаунта)?|редактировать профиль|log ?out|sign out|edit profile)$/i.test(line));
}"""


def data_directory():
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return base / "hsedesign-mcp" / "browser"


def browser_executable():
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge", "chrome", "msedge"):
        if binary := shutil.which(name):
            return binary
    if sys.platform == "win32":
        roots = [Path(value) for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
                 if (value := os.environ.get(key))]
        paths = ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe",
                 "Chromium/Application/chrome.exe")
    elif sys.platform == "darwin":
        roots = [Path("/Applications"), Path.home() / "Applications"]
        paths = ("Google Chrome.app/Contents/MacOS/Google Chrome",
                 "Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "Chromium.app/Contents/MacOS/Chromium")
    else:
        roots, paths = [], []
    for root in roots:
        for path in paths:
            if (root / path).is_file():
                return str(root / path)
    raise ValueError("Установите Google Chrome, Chromium или Microsoft Edge и повторите настройку.")


def npx_command(node, npx, platform):
    if platform != "win32":
        return [npx]
    # Use the JS entry point directly. A .cmd shim would re-interpret shell metacharacters in paths.
    entry = Path(npx).parent / "node_modules/npm/bin/npx-cli.js"
    if not entry.is_file():
        raise ValueError("Не найден npx-cli.js. Установите Node.js с npm и повторите настройку.")
    return [node, str(entry)]


def browser_command(profile):
    node, npx = shutil.which("node"), shutil.which("npx")
    if not node or not npx:
        raise ValueError("Для браузерного входа установите Node.js 20+ с npm и проверьте PATH.")
    version = subprocess.run([node, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    match = re.match(r"^v(\d+)\.", version)
    if not match or int(match.group(1)) < 20:
        raise ValueError("Для браузерного входа требуется Node.js 20 или новее.")
    return [*npx_command(node, npx, sys.platform), "--yes", f"@playwright/mcp@{PLAYWRIGHT_MCP_VERSION}",
            "--executable-path", browser_executable(), "--user-data-dir", str(profile), "--no-webmcp"]


def desktop_environment():
    # stdio clients use a short allowlist. Pass the GUI session and Node search path to the child.
    keys = ("PATH", "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XAUTHORITY",
            "DBUS_SESSION_BUS_ADDRESS", "LOCALAPPDATA", "APPDATA", "SYSTEMROOT",
            "XDG_CONFIG_HOME", "XDG_CACHE_HOME")
    return {key: os.environ[key] for key in keys if key in os.environ}


async def manual_login(command, environment):
    print("В окне DEZIIIGN нажмите «Вход», выберите ВШЭ и войдите. "
          "Откройте меню своего аккаунта или настройки профиля. Пароль вводится на сайте.", flush=True)
    # Discard browser logs and transient setup artifacts, including auth redirects.
    with tempfile.TemporaryDirectory(prefix="hsedesign-login-") as outputs, open(os.devnull, "w") as log:
        server = StdioServerParameters(command=command[0],
            args=[*command[1:], "--snapshot-mode", "none", "--output-dir", outputs], env=environment)
        error_message = "Не удалось открыть браузер через Playwright MCP. Проверьте npm, доступ к реестру и рабочий стол."
        try:
            async with stdio_client(server, errlog=log) as streams:
                async with ClientSession(*streams, read_timeout_seconds=timedelta(seconds=120)) as session:
                    await session.initialize()
                    opened = await session.call_tool("browser_navigate", {"url": SITE})
                    if opened.isError:
                        raise RuntimeError(error_message)
                    while True:
                        error_message = "Настройка браузера отменена."
                        answer = await asyncio.to_thread(input,
                            "Когда видно «Выход», «Выйти» или «Редактировать профиль», оставьте меню открытым и нажмите Enter. Для отмены введите q: ")
                        if answer.strip():
                            raise ValueError("Настройка отменена.")
                        error_message = "Вход не подтверждён. Откройте меню своего аккаунта на deziiign.com и повторите проверку."
                        check = await session.call_tool("browser_evaluate", {"function": RETURNED_TO_SITE})
                        if check.isError or not any(
                            re.search(r"(?m)^### Result\s*\ntrue\s*(?:\n|$)", getattr(item, "text", ""))
                            for item in check.content
                        ):
                            print(error_message, flush=True)
                            continue
                        break
                    closed = await session.call_tool("browser_close", {})
                    if closed.isError:
                        raise RuntimeError("Не удалось закрыть выделенное окно.")
        except Exception:
            # MCP transports can wrap failures in ExceptionGroup with captured browser details.
            raise RuntimeError(error_message) from None


def configure_browser(codex):
    base = data_directory()
    profile = base / "profile"
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    command = browser_command(profile)
    environment = desktop_environment()
    asyncio.run(manual_login(command, environment))
    env_args = [arg for key, value in environment.items() for arg in ("--env", f"{key}={value}")]
    subprocess.run([codex, "mcp", "add", "hsedesign-browser", *env_args, "--", *command], check=True)
    print("Браузер подключён. В новой сессии Codex откройте DEZIIIGN через hsedesign-browser.")
