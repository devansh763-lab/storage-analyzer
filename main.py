"""Application entry point for Duplicate File Finder & Storage Analyzer."""

from __future__ import annotations

import argparse
import os
import queue
import subprocess
import sys
import threading
from typing import Optional

from gui import DuplicateFinderApp
from intro import is_reduced_motion_enabled, is_webgl_intro_available, launch_intro_subprocess
from logger_config import setup_logging

_INTRO_PLAYED_THIS_SESSION = False


def _compute_centered_geometry(app: DuplicateFinderApp) -> tuple[int, int, int, int]:
    """Compute centered window dimensions fitting the active screen cleanly."""
    screen_w = app.winfo_screenwidth()
    screen_h = app.winfo_screenheight()
    win_w = min(1340, max(1060, screen_w - 48))
    win_h = min(820, max(740, screen_h - 64))
    win_x = max(0, (screen_w - win_w) // 2)
    win_y = max(0, (screen_h - win_h) // 2)
    return win_w, win_h, win_x, win_y


def _fade_in_window(app: DuplicateFinderApp, step: int = 0) -> None:
    """Smoothly fade the pre-loaded dashboard into view after the intro handoff."""
    steps = 8
    alpha = min(1.0, (step + 1) / steps)
    try:
        app.attributes("-alpha", alpha)
    except Exception:
        return
    if step + 1 < steps:
        app.after(28, lambda: _fade_in_window(app, step + 1))


def _reveal_dashboard(app: DuplicateFinderApp, animate: bool = True) -> None:
    if not app.winfo_exists():
        return
    if animate:
        try:
            app.attributes("-alpha", 0.0)
        except Exception:
            animate = False
    app.deiconify()
    app.lift()
    app.focus_force()
    if animate:
        _fade_in_window(app)


def _should_run_intro(no_intro_flag: bool) -> bool:
    if no_intro_flag or _INTRO_PLAYED_THIS_SESSION:
        return False
    if os.environ.get("DUPLICATE_FINDER_NO_INTRO", "").strip() == "1":
        return False
    if is_reduced_motion_enabled():
        return False
    return is_webgl_intro_available()


def main(argv: Optional[list[str]] = None) -> None:
    """Initialize logging, play the once-per-session 3D intro, and launch GUI."""
    global _INTRO_PLAYED_THIS_SESSION

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--no-intro", action="store_true")
    args, _ = parser.parse_known_args(argv)

    logger = setup_logging()
    logger.info("Launching Duplicate File Finder & Storage Analyzer")

    app = DuplicateFinderApp()
    win_w, win_h, win_x, win_y = _compute_centered_geometry(app)
    app.geometry(f"{win_w}x{win_h}+{win_x}+{win_y}")

    intro_proc: Optional[subprocess.Popen[str]] = None
    if _should_run_intro(args.no_intro):
        app.withdraw()
        intro_proc = launch_intro_subprocess(
            width=win_w,
            height=win_h,
            x=win_x,
            y=win_y,
        )
        if intro_proc is not None:
            _INTRO_PLAYED_THIS_SESSION = True

    if intro_proc is None:
        _reveal_dashboard(app, animate=False)
        app.mainloop()
        return

    signal_queue: queue.Queue[str] = queue.Queue()

    def _watch_intro_stdout() -> None:
        try:
            if intro_proc.stdout is not None:
                for line in intro_proc.stdout:
                    cleaned = line.strip()
                    if cleaned in ("INTRO_DONE", "INTRO_FALLBACK"):
                        signal_queue.put(cleaned)
                        break
            intro_proc.wait()
        except Exception:
            pass
        signal_queue.put("PROCESS_EXIT")

    threading.Thread(target=_watch_intro_stdout, daemon=True).start()
    revealed = False

    def _poll_intro() -> None:
        nonlocal revealed
        if revealed:
            return
        try:
            while True:
                sig = signal_queue.get_nowait()
                if sig in ("INTRO_DONE", "INTRO_FALLBACK", "PROCESS_EXIT"):
                    revealed = True
                    _reveal_dashboard(app, animate=(sig == "INTRO_DONE"))
                    return
        except queue.Empty:
            pass

        if intro_proc.poll() is not None:
            revealed = True
            _reveal_dashboard(app, animate=True)
            return

        app.after(40, _poll_intro)

    app.after(40, _poll_intro)
    try:
        app.mainloop()
    finally:
        if intro_proc.poll() is None:
            try:
                intro_proc.terminate()
            except Exception:
                pass


if __name__ == "__main__":
    main()
