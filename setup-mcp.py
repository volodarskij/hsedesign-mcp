"""Install the bundled MCP in a virtual environment and configure Codex."""

from pathlib import Path
import subprocess
import sys
import venv


def main():
    if sys.version_info < (3, 10):
        raise SystemExit("Требуется Python 3.10 или новее.")
    root = Path(__file__).resolve().parent
    environment = root / ".venv"
    builder = venv.EnvBuilder(with_pip=True)
    python = Path(builder.ensure_directories(environment).env_exe)
    if not python.is_file() or not (environment / "pyvenv.cfg").is_file():
        builder.create(environment)
    subprocess.run([str(python), "-m", "pip", "install", str(root)], check=True)
    subprocess.run([str(python), "-m", "hsedesign_mcp.setup", *sys.argv[1:]], check=True)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
