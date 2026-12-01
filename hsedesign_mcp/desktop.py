"""Install the standalone DEZIIIGN MCP and launch its bundled stdio servers."""

import asyncio
from collections.abc import MutableMapping
from contextlib import closing
from importlib.metadata import version
import os
from pathlib import Path
import queue
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading

import tomlkit


PACKAGE_NAME = "hsedesign-portfolio-mcp"
LEGACY_GUI_ENVIRONMENT = ("DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR", "XAUTHORITY",
                          "DBUS_SESSION_BUS_ADDRESS", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
                          "XDG_CACHE_HOME", "LOCALAPPDATA", "APPDATA", "SYSTEMROOT")
GUI_ENVIRONMENT = (*LEGACY_GUI_ENVIRONMENT, "PROGRAMFILES", "PROGRAMFILES(X86)",
                   "HSEDESIGN_BROWSER_DATA_DIR")


def runtime_for(executable):
    if sys.platform == "darwin":
        return executable.parent.parent / "Resources" / "runtime"
    return executable.parent / "runtime"


def _runner(gui):
    if sys.platform == "win32":
        return gui.with_name("DEZIIIGN-MCP.exe")
    if sys.platform == "darwin":
        return gui.with_name("DEZIIIGN-MCP")
    return gui


def install_bundle(gui, versions, release):
    """Stage a complete version before publishing its permanent paths to Codex."""
    gui = gui.absolute()
    if sys.platform == "darwin":
        app = gui.parents[2]
        if app.suffix != ".app" or gui.parent != app / "Contents" / "MacOS":
            raise ValueError("Откройте приложение DEZIIIGN.app из комплекта.")
        relative = Path(app.name) / "Contents" / "MacOS" / gui.name
    else:
        relative = Path(gui.name)
    destination = versions / release
    installed = _runner(destination / relative)
    if installed.is_file() and runtime_for(installed).is_dir():
        return installed
    if not _runner(gui).is_file() or not runtime_for(gui).is_dir():
        raise FileNotFoundError("Не хватает файлов приложения. Распакуйте весь архив заново.")

    versions.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".install-", dir=versions) as temp:
        stage = Path(temp) / "app"
        stage.mkdir()
        if sys.platform == "darwin":
            shutil.copytree(app, stage / app.name, symlinks=True)
        else:
            shutil.copy2(gui, stage / gui.name)
            if _runner(gui) != gui:
                shutil.copy2(_runner(gui), stage / _runner(gui).name)
            for name in ("_internal", "runtime"):
                shutil.copytree(gui.parent / name, stage / name, symlinks=True)
        try:
            stage.rename(destination)
        except OSError:
            # Another installer may have finished the identical release first.
            if not installed.is_file() or not runtime_for(installed).is_dir():
                raise
    return installed


def _subtable(parent, key):
    if key not in parent:
        parent[key] = tomlkit.table()
    if not isinstance(parent[key], MutableMapping):
        raise ValueError(f"В конфигурации Codex поле {key} должно быть таблицей.")
    return parent[key]


def configure_codex(config, runner):
    config = config.expanduser().resolve()
    config.parent.mkdir(parents=True, exist_ok=True)
    # Concurrent setup instances must not interleave reads and replacements.
    with closing(sqlite3.connect(config.parent / ".hsedesign-setup.lock.db", timeout=15)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        original = config.read_bytes() if config.exists() else None
        try:
            document = tomlkit.parse((original or b"").decode("utf-8-sig"))
        except (ValueError, tomlkit.exceptions.ParseError) as error:
            raise ValueError(f"Codex не смог бы прочитать {config.name}. Проверьте синтаксис TOML и повторите установку.") from error
        servers = _subtable(document, "mcp_servers")
        for name, argument in (("hsedesign", "--serve"), ("hsedesign-browser", "--serve-browser")):
            entry = _subtable(servers, name)
            # Replace only the connection settings of our own two server entries.
            for field in ("url", "http_headers", "env_http_headers", "bearer_token_env_var",
                          "oauth_resource", "scopes"):
                entry.pop(field, None)
            entry["command"] = str(runner)
            entry["args"] = [argument]
            if entry.get("enabled") is False:
                entry["enabled"] = True
            if name == "hsedesign":
                _subtable(entry, "env")["HSEDESIGN_BROWSER_MODE"] = "1"
            else:
                inherited = entry.get("env_vars", [])
                if not isinstance(inherited, list) or not all(isinstance(item, str) for item in inherited):
                    raise ValueError("В конфигурации hsedesign-browser поле env_vars должно содержать список имён.")
                entry["env_vars"] = list(dict.fromkeys([*inherited, *GUI_ENVIRONMENT]))
                # Migrate desktop-session values persisted by the old CLI installer.
                # A DISPLAY or DBus address from a previous login may be invalid.
                if isinstance(entry.get("env"), MutableMapping):
                    for key in LEGACY_GUI_ENVIRONMENT:
                        entry["env"].pop(key, None)
        updated = tomlkit.dumps(document).encode()
        if original and original.startswith(b"\xef\xbb\xbf"):
            updated = b"\xef\xbb\xbf" + updated
        if original == updated:
            return
        path = None
        try:
            with tempfile.NamedTemporaryFile(dir=config.parent, prefix=".hsedesign-", delete=False) as handle:
                path = Path(handle.name)
                if original is not None:
                    os.chmod(path, stat.S_IMODE(config.stat().st_mode))
                handle.write(updated)
                handle.flush()
                os.fsync(handle.fileno())
            if (config.read_bytes() if config.exists() else None) != original:
                raise RuntimeError("Конфигурация Codex изменилась во время настройки. Повторите подключение.")
            os.replace(path, config)
        finally:
            if path is not None:
                path.unlink(missing_ok=True)


def _self_test(resources):
    node = resources / ("node.exe" if os.name == "nt" else "node")
    cli = resources / "node_modules" / "@playwright" / "mcp" / "cli.js"
    subprocess.run([str(node), str(cli), "--version"], check=True, timeout=30)
    print(f"DEZIIIGN {version(PACKAGE_NAME)}: OK")


def install_window(*, test_window=False):
    import tkinter as tk
    from tkinter import ttk

    from hsedesign_mcp.browser_setup import bundled_browser_command, data_directory, desktop_environment, manual_login

    if test_window:
        print("Creating Tk window", file=sys.stderr, flush=True)
    root = tk.Tk()
    root.title("DEZIIIGN для Codex")
    root.minsize(480, 210)
    panel = ttk.Frame(root, padding=22)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Подключение DEZIIIGN к Codex", font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
    message = tk.StringVar(value=(
        "Для входа нужен интернет. Откроется Chrome, Edge или Chromium в отдельном профиле. "
        "Если подходящего браузера нет, установщик скачает Chromium автоматически."
    ))
    ttk.Label(panel, textvariable=message, wraplength=440, justify="left").pack(anchor="w", pady=16)

    events = queue.Queue()
    cancelled = threading.Event()
    confirm_clicked = threading.Event()
    busy = False
    done = False

    def confirm(text):
        confirm_clicked.clear()
        if cancelled.is_set():
            return False
        events.put(("confirm", text))
        confirm_clicked.wait()
        return not cancelled.is_set()

    def install():
        try:
            runner = install_bundle(Path(sys.executable), data_directory().parent / "versions", version(PACKAGE_NAME))
            if not cancelled.is_set():
                profile = data_directory() / "profile"
                def notify(text):
                    events.put(("status", text))
                command = bundled_browser_command(runtime_for(runner), profile, notify=notify)
                if not cancelled.is_set():
                    asyncio.run(manual_login(command, desktop_environment(), confirm=confirm, notify=notify))
            if not cancelled.is_set():
                config_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
                configure_codex(config_home / "config.toml", runner)
            events.put(("done", "Подключение готово. Перезапустите Codex и откройте новый чат."))
        except Exception as error:
            events.put(("error", str(error) or "Не удалось подключить DEZIIIGN. Повторите попытку."))

    def action():
        nonlocal busy
        if done:
            root.destroy()
        elif busy:
            button.configure(state="disabled")
            message.set("Проверяем вход…")
            confirm_clicked.set()
        else:
            busy = True
            button.configure(state="disabled")
            message.set("Устанавливаем приложение и ищем браузер для входа…")
            threading.Thread(target=install, daemon=True).start()

    def close():
        if busy:
            cancelled.set()
            confirm_clicked.set()
            message.set("Завершаем текущую операцию…")
            button.configure(state="disabled")
        else:
            root.destroy()

    def poll():
        nonlocal busy, done
        while not events.empty():
            kind, text = events.get_nowait()
            if kind in ("done", "error"):
                busy = False
                if cancelled.is_set():
                    root.destroy()
                    return
                done = kind == "done"
                button.configure(text="Готово" if done else "Повторить", state="normal")
            elif kind == "confirm" and not cancelled.is_set():
                button.configure(text="Я вошёл", state="normal")
            if not cancelled.is_set():
                message.set(text)
        root.after(100, poll)

    button = ttk.Button(panel, text="Подключить к Codex", command=action)
    button.pack(anchor="e", side="bottom")
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(100, poll)
    if test_window:
        print("Tk widgets ready", file=sys.stderr, flush=True)
        visible = False

        def check_window():
            nonlocal visible
            if root.winfo_viewable() and button.winfo_viewable():
                visible = True
                root.destroy()
            else:
                root.after(100, check_window)

        # Aqua may have already mapped the root by the time its widgets exist.
        # Inspect the current state from within the normal GUI event loop.
        root.after(100, check_window)
        root.after(15000, root.destroy)
    root.mainloop()
    if test_window:
        if not visible:
            raise RuntimeError("The installer window and its primary button did not become visible")
        print("Installer window visible", file=sys.stderr, flush=True)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    resources = runtime_for(Path(sys.executable))
    if args == ["--serve"]:
        from hsedesign_mcp.server import main as serve
        serve()
    elif args == ["--serve-browser"]:
        from hsedesign_mcp.browser_setup import run_bundled_browser
        return run_bundled_browser(resources)
    elif args == ["--self-test"]:
        _self_test(resources)
    elif args == ["--self-test-window"]:
        install_window(test_window=True)
    elif not args:
        install_window()
    else:
        raise SystemExit("Используйте DEZIIIGN для установки или --self-test для проверки сборки.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
