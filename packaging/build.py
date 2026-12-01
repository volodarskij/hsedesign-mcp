"""Build one self-contained native desktop release on its target OS."""
import argparse
from contextlib import contextmanager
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
    destination.mkdir()
    shutil.copy2(node, destination / node.name)
    node_licenses = [node.parent / "LICENSE", node.parent.parent / "LICENSE"]
    for candidate in node_licenses:
        if candidate.is_file():
            shutil.copy2(candidate, destination / "NODE-LICENSE.txt")
            break
    else:
        # Some runner toolcaches only retain the binary. Fetch the exact
        # upstream license for this Node release, including third-party notices.
        from urllib.request import urlopen
        node_tag = subprocess.check_output([str(node), "--version"], text=True).strip()
        with urlopen(f"https://raw.githubusercontent.com/nodejs/node/{node_tag}/LICENSE", timeout=30) as response:
            (destination / "NODE-LICENSE.txt").write_bytes(response.read())
    shutil.copytree(stage / "node_modules", destination / "node_modules", symlinks=True,
                    ignore=shutil.ignore_patterns(".bin"))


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
        return RELEASES / "HSDesignMCP-Windows-x64.exe"
    elif sys.platform == "darwin":
        arch = {"arm64": "arm64", "x86_64": "x64"}[platform.machine()]
        # Re-seal the enclosing app after adding Node and its modules.
        run("codesign", "--force", "--sign", "-", directory)
        asset = RELEASES / f"HSDesignMCP-macOS-{arch}.dmg"
        with tempfile.TemporaryDirectory(dir=BUILD) as temp:
            # hdiutil puts the app directly at the top level of the disk image.
            app = Path(temp) / directory.name
            shutil.move(directory, app)
            try:
                run("hdiutil", "create", "-ov", "-fs", "HFS+", "-volname", "DEZIIIGN MCP",
                    "-srcfolder", temp, "-format", "UDZO", asset)
            finally:
                shutil.move(app, directory)
    else:
        asset = RELEASES / "HSDesignMCP-Linux-x64.tar.gz"
        with tarfile.open(asset, "w:gz", compresslevel=4) as out:
            out.add(directory, arcname=directory.name)
    return asset


@contextmanager
def open_release(asset):
    """Read the actual download using the extraction method for its format."""
    with tempfile.TemporaryDirectory(prefix="hsedesign artifact ") as temp:
        root = Path(temp)
        if sys.platform == "darwin":
            run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", root, asset)
            try:
                yield root / "DEZIIIGN.app"
            finally:
                run("hdiutil", "detach", root)
        else:
            directory = root / "DEZIIIGN"
            if sys.platform == "win32":
                run(asset, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/ExtractTo={directory}")
            else:
                with tarfile.open(asset) as archive:
                    archive.extractall(root, filter="data")
            yield directory


def verify_payload(directory):
    if not directory.is_dir():
        raise RuntimeError(f"Release does not contain the application: {directory}")
    runtime = directory / ("Contents/Resources/runtime" if sys.platform == "darwin" else "runtime")
    for relative in ("NODE-LICENSE.txt", "node_modules/playwright/LICENSE", "node_modules/@playwright/mcp/LICENSE"):
        if not (runtime / relative).is_file():
            raise RuntimeError(f"Missing runtime notice: {relative}")
    for path in directory.rglob("*"):
        lower = path.name.lower()
        if "widevine" in lower or lower in {"browser-path.txt", "chrome", "chrome.exe", "chrome for testing.app"}:
            raise RuntimeError(f"Unexpected browser binary in redistributable: {path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-smoke", action="store_true", help="Skip frozen startup tests during development")
    parser.add_argument("--launch-browser", action="store_true", help="Also launch the native browser during the smoke test")
    args = parser.parse_args()
    # Fail quickly on Python installations that omit the OS Tk bindings.
    from tkinter import Tcl
    print("Tk", Tcl().eval("info patchlevel"), flush=True)
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", DIST,
        "--workpath", BUILD / "pyinstaller", PACK / "desktop.spec", cwd=ROOT)
    directory = DIST / ("DEZIIIGN.app" if sys.platform == "darwin" else "DEZIIIGN")
    dest = directory / ("Contents/Resources/runtime" if sys.platform == "darwin" else "runtime")
    build_runtime(dest)
    asset = package(directory)
    with open_release(asset) as extracted:
        verify_payload(extracted)
        if not args.skip_smoke:
            flags = ["--launch-browser"] if args.launch_browser else []
            run(sys.executable, PACK / "smoke.py", extracted, *flags, cwd=ROOT)
    print(f"Verified {asset.name} ({asset.stat().st_size / 2**20:.1f} MiB)", flush=True)


if __name__ == "__main__":
    main()
