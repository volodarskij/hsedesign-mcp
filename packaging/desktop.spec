import sys
from pathlib import Path
from importlib.metadata import version
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH).parent
analysis = Analysis(
    [str(root / "packaging" / "entry.py")],
    pathex=[str(root)],
    datas=collect_data_files("hsedesign_mcp") + copy_metadata("hsedesign-portfolio-mcp") + copy_metadata("mcp"),
    hiddenimports=["tkinter", "tkinter.messagebox", "tkinter.ttk", "hsedesign_mcp.server"],
)
archive = PYZ(analysis.pure)
def launcher(name, console):
    return EXE(
        archive, analysis.scripts, [], exclude_binaries=True,
        name=name, console=console, upx=False,
    )

desktop = launcher("DEZIIIGN", sys.platform not in ("darwin", "win32"))
executables = [desktop]
if sys.platform in ("darwin", "win32"):
    executables.append(launcher("DEZIIIGN-MCP", True))
directory = COLLECT(*executables, analysis.binaries, analysis.datas, upx=False, name="DEZIIIGN")
if sys.platform == "darwin":
    application = BUNDLE(
        directory, name="DEZIIIGN.app", bundle_identifier="io.github.volodarskij.hsedesign-mcp",
        version=version("hsedesign-portfolio-mcp"),
        info_plist={"CFBundleDisplayName": "DEZIIIGN MCP", "NSHighResolutionCapable": True},
    )
