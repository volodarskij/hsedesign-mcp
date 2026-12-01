"""Exercise both packaged MCP servers over stdio without using any credentials."""
import argparse
import asyncio
from datetime import timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def probe(helper, mode, expected, env, cwd, page_url=None):
    args = StdioServerParameters(command=str(helper), args=[mode], env=env, cwd=cwd)
    async with stdio_client(args) as streams, ClientSession(
        *streams, read_timeout_seconds=timedelta(seconds=180)
    ) as session:
        await session.initialize()
        names = {tool.name for tool in (await session.list_tools()).tools}
        if not expected <= names:
            raise RuntimeError(f"{mode} missing tools: {expected - names}")
        if mode == "--serve":
            guide = await session.call_tool("visual_guide", {})
            if guide.isError or not guide.content:
                raise RuntimeError("Visual guide missing from the package")
        if page_url:
            opened = await session.call_tool("browser_navigate", {"url": page_url})
            if opened.isError:
                raise RuntimeError(f"Browser navigation failed: {opened.content}")
            snapshot = await session.call_tool("browser_snapshot", {})
            if snapshot.isError or not any("DEZIIIGN smoke passed" in getattr(item, "text", "") for item in snapshot.content):
                raise RuntimeError(f"Browser did not display the test page: {snapshot.content}")
            closed = await session.call_tool("browser_close", {})
            if closed.isError:
                raise RuntimeError("Could not close the test browser")
        print(mode, len(names), "tools", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--launch-browser", action="store_true")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if sys.platform == "win32":
        gui = directory / "DEZIIIGN.exe"
        helper = directory / "DEZIIIGN-MCP.exe"
    elif sys.platform == "darwin":
        gui = directory / "Contents/MacOS/DEZIIIGN"
        helper = directory / "Contents/MacOS/DEZIIIGN-MCP"
    else:
        gui = helper = directory / "DEZIIIGN"
    with tempfile.TemporaryDirectory(prefix="hsedesign bundle smoke ") as temp:
        env = {k: v for k, v in os.environ.items() if k not in {"HSEDESIGN_TOKEN", "HSEDESIGN_OAUTH_CLIENT_ID"}}
        env.update(HSEDESIGN_BROWSER_MODE="1", HSEDESIGN_BROWSER_DATA_DIR=str(Path(temp) / "browser"),
                   XDG_CONFIG_HOME=str(Path(temp) / "config"), XDG_CACHE_HOME=str(Path(temp) / "cache"))
        subprocess.run([str(helper), "--self-test"], cwd=temp, env=env, timeout=120, check=True)
        asyncio.run(probe(helper, "--serve", {"visual_guide", "search_tags"}, env, temp))
        tools = {"browser_navigate", "browser_snapshot"}
        if args.launch_browser:
            subprocess.run([str(gui), "--self-test-window"], cwd=temp, env=env, timeout=30, check=True)
            print("Installer window displayed successfully", flush=True)
            site = Path(temp) / "test-page"
            site.mkdir()
            (site / "index.html").write_text("<h1>DEZIIIGN smoke passed</h1>", encoding="utf-8")
            handler = partial(SimpleHTTPRequestHandler, directory=site)
            with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    url = f"http://127.0.0.1:{server.server_port}/"
                    asyncio.run(probe(helper, "--serve-browser", tools, env, temp, url))
                finally:
                    server.shutdown()
                    thread.join()
        else:
            asyncio.run(probe(helper, "--serve-browser", tools, env, temp))


if __name__ == "__main__":
    main()
