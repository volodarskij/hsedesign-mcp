"""Exercise both packaged MCP servers over stdio without using any credentials."""
import asyncio
from datetime import timedelta
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def probe(helper, mode, expected, env):
    args = StdioServerParameters(command=str(helper), args=[mode], env=env)
    async with stdio_client(args) as streams, ClientSession(
        *streams, read_timeout_seconds=timedelta(seconds=45)
    ) as session:
        await session.initialize()
        names = {tool.name for tool in (await session.list_tools()).tools}
        if not expected <= names:
            raise RuntimeError(f"{mode} missing tools: {expected - names}")
        if mode == "--serve":
            guide = await session.call_tool("visual_guide", {})
            if guide.isError or not guide.content:
                raise RuntimeError("Visual guide missing from the package")
        print(mode, len(names), "tools", flush=True)


def main():
    directory = Path(sys.argv[1]).resolve()
    if sys.platform == "win32":
        helper = directory / "DEZIIIGN-MCP.exe"
    elif sys.platform == "darwin":
        helper = directory / "Contents/MacOS/DEZIIIGN-MCP"
    else:
        helper = directory / "DEZIIIGN"
    with tempfile.TemporaryDirectory(prefix="hsedesign bundle smoke ") as temp:
        env = {k: v for k, v in os.environ.items() if k not in {"HSEDESIGN_TOKEN", "HSEDESIGN_OAUTH_CLIENT_ID"}}
        env.update(HSEDESIGN_BROWSER_MODE="1", XDG_DATA_HOME=temp, LOCALAPPDATA=temp)
        subprocess.run([str(helper), "--self-test"], cwd=temp, env=env, timeout=90, check=True)
        os.chdir(temp)
        asyncio.run(probe(helper, "--serve", {"visual_guide", "search_tags"}, env))
        asyncio.run(probe(helper, "--serve-browser", {"browser_navigate", "browser_snapshot"}, env))
        # Windows cannot delete the current working directory.
        os.chdir(directory)


if __name__ == "__main__":
    main()
