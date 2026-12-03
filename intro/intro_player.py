"""Standalone pywebview player for the 3D cinematic application intro.

Runs in an isolated subprocess so Edge WebView2's WinForms/STA loop never
conflicts with CustomTkinter's Tcl/Tk loop, while keeping startup fast and
falling back gracefully if WebView2 or WebGL is unavailable.
"""

from __future__ import annotations

import argparse
import ctypes
import functools
import http.server
import os
import socketserver
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path
from typing import Optional

from logger_config import get_logger

logger = get_logger("intro")

INTRO_DIR = Path(__file__).resolve().parent
INTRO_HTML = INTRO_DIR / "index.html"
HARD_TIMEOUT_SECONDS = 22.0


def is_reduced_motion_enabled() -> bool:
    """Detect Windows reduced-motion accessibility setting or explicit env opt-out."""
    if os.environ.get("DUPLICATE_FINDER_REDUCED_MOTION", "").strip() == "1":
        return True
    if sys.platform == "win32":
        try:
            SPI_GETCLIENTAREAANIMATION = 0x1042
            enabled = ctypes.c_int(1)
            ok = ctypes.windll.user32.SystemParametersInfoW(
                SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(enabled), 0
            )
            if ok and enabled.value == 0:
                return True
        except Exception:
            pass
    return False


def is_webgl_intro_available() -> bool:
    """Check whether pywebview and local Three.js assets are ready."""
    if not INTRO_HTML.exists():
        return False
    three_file = INTRO_DIR / "vendor" / "three.module.min.js"
    if not three_file.exists():
        return False
    try:
        import webview  # noqa: F401
        return True
    except Exception:
        return False


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Serve static intro assets quietly on localhost."""

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _start_local_asset_server(directory: Path) -> tuple[socketserver.TCPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def run_intro_window(
    width: int = 1340,
    height: int = 800,
    x: Optional[int] = None,
    y: Optional[int] = None,
    recoverable_text: Optional[str] = None,
) -> int:
    """Open the frameless pywebview intro window and block until finished/skipped."""
    if is_reduced_motion_enabled():
        print("INTRO_FALLBACK", flush=True)
        return 0

    if not is_webgl_intro_available():
        print("INTRO_FALLBACK", flush=True)
        return 0

    import webview

    server, port = _start_local_asset_server(INTRO_DIR)
    query = ""
    if recoverable_text:
        query = "?" + urllib.parse.urlencode({"recoverable": recoverable_text})
    url = f"http://127.0.0.1:{port}/index.html{query}"

    window_holder: list[webview.Window] = []
    done_event = threading.Event()
    state_lock = threading.Lock()

    def _emit_once(signal_name: str) -> None:
        with state_lock:
            if done_event.is_set():
                return
            done_event.set()
            print(signal_name, flush=True)
        if window_holder:
            try:
                window_holder[0].destroy()
            except Exception:
                pass

    class IntroApi:
        def mark_ready(self) -> None:
            print("INTRO_READY", flush=True)

        def finish_intro(self) -> None:
            _emit_once("INTRO_DONE")

        def abort_with_fallback(self) -> None:
            _emit_once("INTRO_FALLBACK")

    def safety_watchdog() -> None:
        if not done_event.wait(HARD_TIMEOUT_SECONDS):
            logger.warning("Intro watchdog triggered after %.1fs", HARD_TIMEOUT_SECONDS)
            _emit_once("INTRO_DONE")

    threading.Thread(target=safety_watchdog, daemon=True).start()

    try:
        win = webview.create_window(
            title="Duplicate File Finder & Storage Analyzer",
            url=url,
            width=width,
            height=height,
            x=x,
            y=y,
            frameless=True,
            on_top=True,
            resizable=False,
            background_color="#151515",
            js_api=IntroApi(),
        )
        window_holder.append(win)
        webview.start(debug=False)
    except Exception as exc:
        logger.warning("WebGL intro failed cleanly: %s", exc)
        _emit_once("INTRO_FALLBACK")
        return 1
    finally:
        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass

    _emit_once("INTRO_DONE")
    return 0


def launch_intro_subprocess(
    width: int,
    height: int,
    x: int,
    y: int,
    recoverable_text: Optional[str] = None,
) -> Optional[subprocess.Popen[str]]:
    """Launch the intro player in a separate non-blocking subprocess."""
    if is_reduced_motion_enabled() or not is_webgl_intro_available():
        return None

    project_root = INTRO_DIR.parent
    cmd = [
        sys.executable,
        "-m",
        "intro.intro_player",
        "--width",
        str(width),
        "--height",
        str(height),
        "--x",
        str(x),
        "--y",
        str(y),
    ]
    if recoverable_text:
        cmd.extend(["--recoverable", recoverable_text])

    try:
        return subprocess.Popen(
            cmd,
            cwd=str(project_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except OSError as exc:
        logger.warning("Could not spawn intro subprocess: %s", exc)
        return None


def _parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run 3D cinematic intro.")
    parser.add_argument("--width", type=int, default=1340)
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--x", type=int, default=None)
    parser.add_argument("--y", type=int, default=None)
    parser.add_argument("--recoverable", type=str, default=None)
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    raise SystemExit(
        run_intro_window(
            width=args.width,
            height=args.height,
            x=args.x,
            y=args.y,
            recoverable_text=args.recoverable,
        )
    )
