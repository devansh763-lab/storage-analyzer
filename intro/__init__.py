"""Cinematic 3D intro package for Duplicate File Finder & Storage Analyzer."""

from __future__ import annotations

__all__ = [
    "is_reduced_motion_enabled",
    "is_webgl_intro_available",
    "launch_intro_subprocess",
]


def __getattr__(name: str):
    if name in __all__:
        from intro import intro_player

        return getattr(intro_player, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
