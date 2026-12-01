"""Start the frozen application, including diagnostics for the GUI release check."""
import os
import sys


def run():
    from hsedesign_mcp.desktop import main
    return main()


if __name__ == "__main__":
    report = os.environ.get("HSEDESIGN_WINDOW_TEST_REPORT")
    if report:
        from contextlib import redirect_stderr
        import traceback

        with open(report, "x", encoding="utf-8", buffering=1) as log, redirect_stderr(log):
            try:
                if sys.argv[1:] != ["--self-test-window"]:
                    raise ValueError(f"Unexpected arguments passed to GUI: {sys.argv[1:]!r}")
                print("GUI entry reached", file=log)
                status = run()
            except Exception:
                traceback.print_exc(file=log)
                status = 1
        raise SystemExit(status)
    raise SystemExit(run())
