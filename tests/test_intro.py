"""Unit tests for the 3D cinematic intro package and graceful fallback logic."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

import main as app_main
from intro import intro_player


class TestIntroModule(unittest.TestCase):
    """Verify intro assets, accessibility checks, and fallback behavior."""

    def test_intro_assets_present_offline(self) -> None:
        intro_dir = Path(intro_player.INTRO_DIR)
        self.assertTrue((intro_dir / "index.html").is_file())
        self.assertTrue((intro_dir / "scene_engine.js").is_file())
        self.assertTrue((intro_dir / "audio.js").is_file())
        self.assertTrue((intro_dir / "vendor" / "three.module.min.js").is_file())
        self.assertTrue((intro_dir / "vendor" / "environments" / "RoomEnvironment.js").is_file())
        self.assertTrue((intro_dir / "vendor" / "postprocessing" / "EffectComposer.js").is_file())
        self.assertTrue((intro_dir / "vendor" / "postprocessing" / "UnrealBloomPass.js").is_file())

    def test_reduced_motion_env_disables_intro(self) -> None:
        with patch.dict(os.environ, {"DUPLICATE_FINDER_REDUCED_MOTION": "1"}):
            self.assertTrue(intro_player.is_reduced_motion_enabled())
            self.assertIsNone(intro_player.launch_intro_subprocess(1200, 800, 0, 0))

    def test_missing_threejs_asset_graceful_fallback(self) -> None:
        with patch.object(intro_player, "INTRO_HTML", Path("/nonexistent/index.html")):
            self.assertFalse(intro_player.is_webgl_intro_available())

    def test_main_should_run_intro_respects_flags(self) -> None:
        original_flag = app_main._INTRO_PLAYED_THIS_SESSION
        try:
            app_main._INTRO_PLAYED_THIS_SESSION = False
            self.assertFalse(app_main._should_run_intro(no_intro_flag=True))

            with patch.dict(os.environ, {"DUPLICATE_FINDER_NO_INTRO": "1"}):
                self.assertFalse(app_main._should_run_intro(no_intro_flag=False))

            app_main._INTRO_PLAYED_THIS_SESSION = True
            self.assertFalse(app_main._should_run_intro(no_intro_flag=False))
        finally:
            app_main._INTRO_PLAYED_THIS_SESSION = original_flag


if __name__ == "__main__":
    unittest.main()
