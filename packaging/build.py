"""Build one self-contained native desktop release on its target OS."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

from hsedesign_mcp.browser_setup import PLAYWRIGHT_MCP_VERSION

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "packaging"
BUILD = ROOT / "build"
DIST = ROOT / "dist"
RELEASES = DIST / "releases"


def run(*args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, **kwargs)


def need(name):
    path = shutil.which(name)
    if not path:
        raise SystemExit(f"Missing build tool: {name}")
    return Path(path).resolve()


def build_runtime(destination):
    stage = BUILD / "staged-runtime"
    stage.mkdir(parents=True, exist_ok=True)
    for name in ("package.json", "package-lock.json"):
        shutil.copy2(PACK / name, stage / name)
    package = json.loads((stage / "package.json").read_text())
    if package["dependencies"]["@playwright/mcp"] != PLAYWRIGHT_MCP_VERSION:
        raise SystemExit("Playwright npm lock and browser_setup version must match.")
    node = need("node")
    run(need("npm"), "ci", "--omit=dev", "--ignore-scripts", "--no-fund", "--no-audit", cwd=stage)
    browsers = stage / "browsers"
    env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(browsers))
    run(node, stage / "node_modules/playwright/cli.js", "install", "--no-shell", "chromium", cwd=stage, env=env)
    browser = Path(subprocess.check_output(
        [str(node), "-e", 'process.stdout.write(require("playwright").chromium.executablePath())'],
        cwd=stage, env=env, text=True,
    ))
    if not browser.is_file():
        raise SystemExit(f"Playwright did not install its expected browser: {browser}")
    executable = browser.relative_to(browsers)
    destination.mkdir()
    shutil.copy2(node, destination / node.name)
    node_licenses = [node.parent / "LICENSE", node.parent.parent / "LICENSE"]
    for candidate in node_licenses:
        if candidate.is_file():
            shutil.copy2(candidate, destination / "NODE-LICENSE.txt")
            break
    else:
        raise SystemExit("Official standalone Node distribution with LICENSE required.")
    shutil.copytree(stage / "node_modules", destination / "node_modules", symlinks=True,
                    ignore=shutil.ignore_patterns(".bin"))
    browser_dir = executable.parts[0]
    (destination / "browsers").mkdir()
    shutil.copytree(browsers / browser_dir, destination / "browsers" / browser_dir, symlinks=True)
    (destination / "browser-path.txt").write_text((Path("browsers") / executable).as_posix() + "\n", encoding="utf-8")


def windows_installer(directory):
    name = "ISCC.exe"
    iscc = shutil.which(name)
    if not iscc:
        iscc = Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6" / name
    run(iscc, f"/DPayloadDir={directory}", f"/DReleaseDir={RELEASES}",
        f"/DAppVersion={version('hsedesign-portfolio-mcp')}", PACK / "windows.iss")


def package(directory):
    RELEASES.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        windows_installer(directory)
    elif sys.platform == "darwin":
        arch = {"arm64": "arm64", "x86_64": "x64"}[platform.machine()]
        # Preserve the inner Chromium helper signatures. Only the enclosing app
        # changed after PyInstaller's original ad-hoc signature was applied.
        run("codesign", "--force", "--sign", "-", directory)
        with tempfile.TemporaryDirectory(dir=BUILD) as temp:
            # hdiutil puts the app directly at the top level of the disk image.
            app = Path(temp) / directory.name
            shutil.move(directory, app)
            try:
                run("hdiutil", "create", "-ov", "-fs", "HFS+", "-volname", "DEZIIIGN MCP",
                    "-srcfolder", temp, "-format", "UDZO", RELEASES / f"HSDesignMCP-macOS-{arch}.dmg")
            finally:
                shutil.move(app, directory)
    else:
        with tarfile.open(RELEASES / "HSDesignMCP-Linux-x64.tar.gz", "w:gz", compresslevel=4) as out:
            out.add(directory, arcname=directory.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-smoke", action="store_true", help="Skip frozen startup tests during development")
    args = parser.parse_args()
    # Fail quickly on Python installations that omit the OS Tk bindings.
    from tkinter import Tcl
    print("Tk", Tcl().eval("info patchlevel"), flush=True)
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", DIST,
        "--workpath", BUILD / "pyinstaller", PACK / "desktop.spec", cwd=ROOT)
    directory = DIST / ("DEZIIIGN.app" if sys.platform == "darwin" else "DEZIIIGN")
    dest = directory / ("Contents/Resources/runtime" if sys.platform == "darwin" else "runtime")
    build_runtime(dest)
    if not args.skip_smoke:
        run(sys.executable, PACK / "smoke.py", directory, cwd=ROOT)
    package(directory)


if __name__ == "__main__":
    main()
