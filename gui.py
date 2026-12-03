"""Dark Editorial & Swiss-inspired desktop GUI for Duplicate File Finder & Storage Analyzer.

Design System:
- Main Background: #151515
- Panels: #202020
- Secondary Surfaces: #292929
- Main Text: #F2EFE8
- Secondary Text: #A5A29B
- Accent: #F04438

Typography System:
- Display Headings: Georgia (editorial serif)
- General Interface: Inter (fallback: Segoe UI)
- Technical Data & Paths: JetBrains Mono (fallback: Consolas)
"""

from __future__ import annotations

import queue
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional, Tuple

import customtkinter as ctk

from duplicate_detector import DuplicateGroup, find_duplicates
from logger_config import get_logger
from report_generator import export_duplicates_to_csv
from scanner import ScanResult, scan_directory, validate_directory
from storage_analyzer import StorageSummary, analyze_storage, format_bytes

logger = get_logger("gui")

# ----------------------------------------------------------------------
# Dark Editorial Colour System
# ----------------------------------------------------------------------
COLOR_BG = "#151515"              # Main background
COLOR_PANEL = "#202020"           # Elevated panels & cards
COLOR_SURFACE = "#292929"         # Secondary surfaces & inputs
COLOR_SURFACE_HOVER = "#343434"   # Subtle dark hover
COLOR_ROW_ALT = "#242424"         # Alternating ledger row
COLOR_TEXT = "#F2EFE8"            # Main warm off-white text
COLOR_TEXT_MUTED = "#A5A29B"      # Secondary warm grey text
COLOR_TEXT_PATH = "#B9B5AD"       # Crisp readable path tone
COLOR_RULE = "#33322F"            # Hairline structural divider
COLOR_RULE_STRONG = "#4A4843"     # Emphasized border
COLOR_RED = "#F04438"             # Vivid editorial red accent
COLOR_RED_HOVER = "#D63429"
COLOR_RED_TINT = "#331B19"        # Muted dark crimson selection/badge bg

# ----------------------------------------------------------------------
# Font Resolution & Accessible Typography Scale (px in CustomTkinter)
# ----------------------------------------------------------------------
_FONT_SERIF = "Georgia"
_FONT_UI_PREFERRED = "Inter"
_FONT_UI_FALLBACK = "Segoe UI"
_FONT_MONO_PREFERRED = "JetBrains Mono"
_FONT_MONO_FALLBACK = "Consolas"


def _resolve_font_family(preferred: str, fallback: str) -> str:
    """Return preferred font if installed in the OS, otherwise fallback."""
    try:
        available = set(tkfont.families())
        if preferred in available:
            return preferred
        if fallback in available:
            return fallback
    except tk.TclError:
        pass
    return fallback


# Default definitions (refreshed against active Tk root in DuplicateFinderApp)
UI_FONT = _FONT_UI_FALLBACK
MONO_FONT = _FONT_MONO_FALLBACK
SERIF_FONT = _FONT_SERIF

FONT_MASTHEAD = (SERIF_FONT, 32, "bold")         # 30-34 px main heading
FONT_MASTHEAD_ITALIC = (SERIF_FONT, 19, "italic")
FONT_SUMMARY_HEADING = (SERIF_FONT, 17, "bold")  # 15-17 px section heading
FONT_SECTION_HEADING = (MONO_FONT, 15, "bold")   # 15-17 px section heading
FONT_HERO_VALUE = (SERIF_FONT, 32, "bold")       # 28-36 px main statistic
FONT_METRIC_VALUE = (SERIF_FONT, 28, "bold")     # 28-36 px main statistics
FONT_EMPTY_TITLE = (SERIF_FONT, 18, "bold")
FONT_STAT_LABEL = (MONO_FONT, 12, "bold")        # 12-13 px statistic labels
FONT_BUTTON = (UI_FONT, 13, "bold")              # 13-14 px buttons
FONT_BODY = (UI_FONT, 13)                        # 13-14 px general UI & status
FONT_BODY_BOLD = (UI_FONT, 14, "bold")           # 13-14 px filenames
FONT_STATUS = (UI_FONT, 13)                      # 13-14 px status messages
FONT_PATH = (MONO_FONT, 13)                      # 12-13 px file paths & inputs
FONT_HASH = (MONO_FONT, 12)                      # 12-13 px hashes & badges


def _init_typography() -> None:
    """Resolve preferred OS fonts once a Tk root window is active."""
    global UI_FONT, MONO_FONT
    global FONT_SECTION_HEADING, FONT_STAT_LABEL, FONT_BUTTON
    global FONT_BODY, FONT_BODY_BOLD, FONT_STATUS, FONT_PATH, FONT_HASH

    UI_FONT = _resolve_font_family(_FONT_UI_PREFERRED, _FONT_UI_FALLBACK)
    MONO_FONT = _resolve_font_family(_FONT_MONO_PREFERRED, _FONT_MONO_FALLBACK)

    FONT_SECTION_HEADING = (MONO_FONT, 15, "bold")
    FONT_STAT_LABEL = (MONO_FONT, 12, "bold")
    FONT_BUTTON = (UI_FONT, 13, "bold")
    FONT_BODY = (UI_FONT, 13)
    FONT_BODY_BOLD = (UI_FONT, 14, "bold")
    FONT_STATUS = (UI_FONT, 13)
    FONT_PATH = (MONO_FONT, 13)
    FONT_HASH = (MONO_FONT, 12)


class SwissProgressBar(tk.Canvas):
    """Lightweight Swiss-style calibrated progress and scanning indicator."""

    def __init__(self, master: tk.Misc, height: int = 32, scale: float = 1.0) -> None:
        scaled_h = max(28, int(round(height * scale)))
        super().__init__(
            master,
            height=scaled_h,
            bg=COLOR_SURFACE,
            highlightthickness=1,
            highlightbackground=COLOR_RULE_STRONG,
            bd=0,
        )
        self._scale = scale
        self._mode = "idle"  # idle | scan | hash | done | cancelled | error
        self._fraction = 0.0
        self._pulse_pos = 0.0
        self._pulse_dir = 1
        self._anim_after_id: Optional[str] = None
        self.bind("<Configure>", lambda _e: self._redraw())

    def set_idle(self) -> None:
        self._stop_anim()
        self._mode = "idle"
        self._fraction = 0.0
        self._redraw()

    def start_indeterminate(self) -> None:
        self._mode = "scan"
        self._pulse_pos = 0.0
        self._pulse_dir = 1
        self._schedule_anim()

    def set_progress(self, fraction: float) -> None:
        self._stop_anim()
        self._mode = "hash"
        self._fraction = max(0.0, min(1.0, fraction))
        self._redraw()

    def set_done(self) -> None:
        self._stop_anim()
        self._mode = "done"
        self._fraction = 1.0
        self._redraw()

    def set_cancelled(self) -> None:
        self._stop_anim()
        self._mode = "cancelled"
        self._redraw()

    def set_error(self) -> None:
        self._stop_anim()
        self._mode = "error"
        self._redraw()

    def _schedule_anim(self) -> None:
        self._stop_anim()
        self._tick_anim()

    def _stop_anim(self) -> None:
        if self._anim_after_id is not None:
            try:
                self.after_cancel(self._anim_after_id)
            except tk.TclError:
                pass
            self._anim_after_id = None

    def _tick_anim(self) -> None:
        if self._mode != "scan":
            return
        self._pulse_pos += 0.032 * self._pulse_dir
        if self._pulse_pos >= 1.0:
            self._pulse_pos = 1.0
            self._pulse_dir = -1
        elif self._pulse_pos <= 0.0:
            self._pulse_pos = 0.0
            self._pulse_dir = 1
        self._redraw()
        self._anim_after_id = self.after(33, self._tick_anim)

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 140)
        h = max(self.winfo_height(), 28)

        if self._mode == "scan":
            bar_w = max(40, int(w * 0.22))
            x0 = int(self._pulse_pos * max(1, w - bar_w))
            self.create_rectangle(x0, 0, x0 + bar_w, h, fill=COLOR_RED, outline="")
        elif self._mode == "hash":
            fill_w = int(w * self._fraction)
            if fill_w > 0:
                self.create_rectangle(0, 0, fill_w, h, fill=COLOR_RED, outline="")
        elif self._mode == "done":
            self.create_rectangle(0, 0, w, h, fill=COLOR_TEXT, outline="")
            self.create_rectangle(w - 10, 0, w, h, fill=COLOR_RED, outline="")
        elif self._mode in ("cancelled", "error"):
            self.create_rectangle(0, 0, 8, h, fill=COLOR_RED, outline="")

        tick_step = 20
        for x in range(tick_step, w, tick_step):
            tick_h = 6 if (x // tick_step) % 4 == 0 else 3
            tick_color = "#C9C5BC" if self._mode == "done" else "#403F3B"
            self.create_line(x, h - tick_h, x, h, fill=tick_color, width=1)

        if self._mode == "idle":
            label, fg = "READY // 00%", COLOR_TEXT_MUTED
        elif self._mode == "scan":
            label, fg = "TRAVERSING FILESYSTEM", COLOR_TEXT
        elif self._mode == "hash":
            pct = int(round(self._fraction * 100))
            label = f"SHA-256 VERIFICATION // {pct:02d}%"
            fg = COLOR_TEXT
        elif self._mode == "done":
            label, fg = "AUDIT COMPLETE // 100%", COLOR_BG
        elif self._mode == "cancelled":
            label, fg = "AUDIT ABORTED", COLOR_RED
        else:
            label, fg = "AUDIT ERROR", COLOR_RED

        px_size = -max(12, int(round(12 * self._scale)))
        self.create_text(
            12,
            h // 2,
            text=label,
            anchor="w",
            font=(MONO_FONT, px_size, "bold"),
            fill=fg,
        )


class StorageRatioBar(tk.Canvas):
    """Proportional horizontal bar contrasting unique vs. redundant storage."""

    def __init__(self, master: tk.Misc, height: int = 10) -> None:
        super().__init__(
            master,
            height=height,
            bg=COLOR_SURFACE,
            highlightthickness=1,
            highlightbackground=COLOR_RULE,
            bd=0,
        )
        self._target_ratio = 0.0
        self._display_ratio = 0.0
        self._anim_id: Optional[str] = None
        self.bind("<Configure>", lambda _e: self._redraw())

    def set_ratio(self, redundant_bytes: int, total_bytes: int, animate: bool = True) -> None:
        ratio = (redundant_bytes / total_bytes) if total_bytes > 0 else 0.0
        self._target_ratio = max(0.0, min(1.0, ratio))
        if not animate:
            self._display_ratio = self._target_ratio
            self._redraw()
            return
        self._animate_step()

    def _animate_step(self) -> None:
        self.stop()
        diff = self._target_ratio - self._display_ratio
        if abs(diff) < 0.01:
            self._display_ratio = self._target_ratio
            self._redraw()
            return
        self._display_ratio += diff * 0.28
        self._redraw()
        self._anim_id = self.after(25, self._animate_step)

    def stop(self) -> None:
        if self._anim_id is not None:
            try:
                self.after_cancel(self._anim_id)
            except tk.TclError:
                pass
            self._anim_id = None

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 60)
        h = max(self.winfo_height(), 8)

        if self._target_ratio == 0.0 and self._display_ratio == 0.0:
            return

        red_w = int(round(w * self._display_ratio))
        unique_w = max(0, w - red_w)
        if unique_w > 0:
            self.create_rectangle(0, 0, unique_w, h, fill=COLOR_TEXT, outline="")
        if red_w > 0:
            self.create_rectangle(unique_w, 0, w, h, fill=COLOR_RED, outline="")


class DuplicateGroupCard(ctk.CTkFrame):
    """Collapsible editorial card displaying one duplicate group and its files."""

    def __init__(
        self,
        master: tk.Misc,
        group: DuplicateGroup,
        root_path: Optional[Path],
        expanded: bool = True,
    ) -> None:
        super().__init__(
            master,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            corner_radius=0,
        )
        self.group = group
        self.root_path = root_path
        self._expanded = expanded
        self._path_labels: List[ctk.CTkLabel] = []

        self.grid_columnconfigure(1, weight=1)

        # Crisp vivid red left editorial marker
        accent = ctk.CTkFrame(self, width=4, fg_color=COLOR_RED, corner_radius=0)
        accent.grid(row=0, column=0, rowspan=2, sticky="ns")

        # Group Header Row
        self.header_frame = ctk.CTkFrame(self, fg_color=COLOR_SURFACE, corner_radius=0)
        self.header_frame.grid(row=0, column=1, sticky="ew")
        self.header_frame.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(
            self.header_frame,
            text=f"GROUP {group.group_id:02d}",
            font=(MONO_FONT, 13, "bold"),
            text_color=COLOR_RED,
            padx=12,
            pady=9,
        ).grid(row=0, column=0, sticky="w")

        meta_text = (
            f"{len(group.files)} matching files  ·  "
            f"{format_bytes(group.file_size)} each  ·  "
            f"{format_bytes(group.redundant_size)} recoverable"
        )
        ctk.CTkLabel(
            self.header_frame,
            text=meta_text,
            font=FONT_BODY_BOLD,
            text_color=COLOR_TEXT,
        ).grid(row=0, column=1, sticky="w", padx=(0, 14))

        short_hash = f"SHA-256 IDENTICAL · {group.file_hash[:12]}…"
        ctk.CTkLabel(
            self.header_frame,
            text=short_hash,
            font=FONT_HASH,
            text_color=COLOR_TEXT_MUTED,
            fg_color=COLOR_PANEL,
            padx=10,
            pady=4,
        ).grid(row=0, column=2, sticky="e", padx=(0, 10))

        self.toggle_btn = ctk.CTkButton(
            self.header_frame,
            text="− Collapse" if self._expanded else "+ Expand",
            width=106,
            height=30,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_PANEL,
            hover_color=COLOR_SURFACE_HOVER,
            text_color=COLOR_TEXT,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            command=self.toggle,
        )
        self.toggle_btn.grid(row=0, column=3, padx=(0, 10), pady=6)

        # Collapsible Body Listing Every Matching File
        self.body_frame = ctk.CTkFrame(self, fg_color=COLOR_PANEL, corner_radius=0)
        self.body_frame.grid_columnconfigure(1, weight=1)

        self._hash_banner = ctk.CTkLabel(
            self.body_frame,
            text=f"VERIFIED IDENTICAL SHA-256 HASH:  {group.file_hash}",
            font=FONT_HASH,
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
            justify="left",
        )
        self._hash_banner.grid(row=0, column=0, columnspan=2, sticky="ew", padx=14, pady=(10, 6))

        row_cursor = 1
        for idx, item in enumerate(group.files, start=1):
            display_path = self._wrap_path(self._format_display_path(item.path), max_chars=96)
            ctk.CTkLabel(
                self.body_frame,
                text=f"{idx:02d}.",
                font=FONT_HASH,
                text_color=COLOR_RED,
                width=32,
                anchor="w",
            ).grid(row=row_cursor, column=0, sticky="nw", padx=(14, 6), pady=(4, 0))

            ctk.CTkLabel(
                self.body_frame,
                text=item.name,
                font=FONT_BODY_BOLD,
                text_color=COLOR_TEXT,
                anchor="w",
            ).grid(row=row_cursor, column=1, sticky="ew", padx=(0, 14), pady=(4, 0))

            path_lbl = ctk.CTkLabel(
                self.body_frame,
                text=display_path,
                font=FONT_PATH,
                text_color=COLOR_TEXT_PATH,
                anchor="w",
                justify="left",
            )
            path_lbl.grid(row=row_cursor + 1, column=1, sticky="ew", padx=(0, 14), pady=(1, 6))
            self._path_labels.append(path_lbl)
            row_cursor += 2

        ctk.CTkFrame(self.body_frame, height=6, fg_color=COLOR_PANEL, corner_radius=0).grid(
            row=row_cursor, column=0
        )

        if self._expanded:
            self.body_frame.grid(row=1, column=1, sticky="ew")

    @staticmethod
    def _wrap_path(path_text: str, max_chars: int = 96) -> str:
        """Break very long paths cleanly at path separators so cards never overflow."""
        if len(path_text) <= max_chars:
            return path_text
        parts = path_text.replace("/", "\\").split("\\")
        lines: List[str] = []
        current = ""
        for part in parts:
            segment = f"{part}\\" if part != parts[-1] else part
            if current and len(current) + len(segment) > max_chars:
                lines.append(current)
                current = "  " + segment
            else:
                current += segment
        if current:
            lines.append(current)
        return "\n".join(lines)

    def _format_display_path(self, path: Path) -> str:
        if self.root_path is not None:
            try:
                rel = path.relative_to(self.root_path)
                return f".\\{rel}"
            except ValueError:
                pass
        return str(path)

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = expanded
        if self._expanded:
            self.body_frame.grid(row=1, column=1, sticky="ew")
            self.toggle_btn.configure(text="− Collapse")
        else:
            self.body_frame.grid_forget()
            self.toggle_btn.configure(text="+ Expand")

    def toggle(self) -> None:
        self.set_expanded(not self._expanded)


class DuplicateFinderApp(ctk.CTk):
    """Main desktop application window with dark editorial Swiss layout."""

    MAX_GROUP_CARDS = 60

    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        _init_typography()

        self._ui_scale = ctk.ScalingTracker.get_widget_scaling(self)
        self.title("Duplicate File Finder & Storage Analyzer")
        self.geometry("1340x900")
        self.minsize(1060, 740)
        self.configure(fg_color=COLOR_BG)

        self._msg_queue: queue.Queue[Tuple[str, Any]] = queue.Queue()
        self._cancel_event: Optional[threading.Event] = None
        self._worker_thread: Optional[threading.Thread] = None
        self._is_scanning = False

        self._scan_result: Optional[ScanResult] = None
        self._duplicate_groups: List[DuplicateGroup] = []
        self._storage_summary: Optional[StorageSummary] = None
        self._skipped_count = 0
        self._last_error: Optional[str] = None
        self._pulse_phase = False
        self._badge_anim_id: Optional[str] = None
        self._group_cards: List[DuplicateGroupCard] = []

        self._metric_vars: Dict[str, tk.StringVar] = {
            "total_files": tk.StringVar(value="0"),
            "total_storage": tk.StringVar(value="0 B"),
            "dup_groups": tk.StringVar(value="0"),
            "dup_files": tk.StringVar(value="0"),
            "redundant_storage": tk.StringVar(value="0 B"),
            "recoverable_storage": tk.StringVar(value="0 B"),
            "skipped_files": tk.StringVar(value="0"),
        }

        self._build_ui()
        self._configure_treeview_style()
        self._bind_shortcuts()
        self._update_action_states()
        self._update_empty_overlay()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(80, self._poll_queue)

    # ------------------------------------------------------------------
    # UI Construction — Dark Editorial Hierarchy
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self._build_header()
        self._build_controls_bar()
        self._build_completion_summary()
        self._build_workspace_panes()
        self._build_footer()

    def _build_header(self) -> None:
        masthead = ctk.CTkFrame(self, fg_color=COLOR_BG, corner_radius=0)
        masthead.grid(row=0, column=0, sticky="ew", padx=26, pady=(18, 0))
        masthead.grid_columnconfigure(0, weight=1)

        top_row = ctk.CTkFrame(masthead, fg_color=COLOR_BG, corner_radius=0)
        top_row.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        top_row.grid_columnconfigure(0, weight=1)

        title_block = ctk.CTkFrame(top_row, fg_color=COLOR_BG, corner_radius=0)
        title_block.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            title_block,
            text="EDITION 02  /  CONTENT-VERIFIED STORAGE AUDIT  /  SHA-256",
            font=FONT_STAT_LABEL,
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(0, 4))

        title_line = ctk.CTkFrame(title_block, fg_color=COLOR_BG, corner_radius=0)
        title_line.pack(anchor="w")

        ctk.CTkLabel(
            title_line,
            text="DUPLICATE FILE FINDER",
            font=FONT_MASTHEAD,
            text_color=COLOR_TEXT,
            anchor="w",
        ).pack(side="left", padx=(0, 14))

        ctk.CTkLabel(
            title_line,
            text="& Storage Analyzer",
            font=FONT_MASTHEAD_ITALIC,
            text_color=COLOR_RED,
            anchor="w",
        ).pack(side="left", pady=(7, 0))

        meta_block = ctk.CTkFrame(top_row, fg_color=COLOR_BG, corner_radius=0)
        meta_block.grid(row=0, column=1, sticky="se", padx=(18, 0))

        self.state_badge = ctk.CTkLabel(
            meta_block,
            text="● IDLE",
            font=FONT_STAT_LABEL,
            text_color=COLOR_TEXT_MUTED,
            fg_color=COLOR_PANEL,
            corner_radius=0,
            padx=12,
            pady=5,
        )
        self.state_badge.pack(anchor="e", pady=(0, 5))

        ctk.CTkLabel(
            meta_block,
            text="READ-ONLY PROTOCOL  ·  64 KB CHUNKS",
            font=FONT_HASH,
            text_color=COLOR_TEXT_MUTED,
            anchor="e",
        ).pack(anchor="e")

        ctk.CTkFrame(masthead, height=2, fg_color=COLOR_RULE_STRONG, corner_radius=0).grid(
            row=1, column=0, sticky="ew"
        )

    def _build_controls_bar(self) -> None:
        strip = ctk.CTkFrame(
            self,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color=COLOR_RULE,
            corner_radius=0,
        )
        strip.grid(row=1, column=0, sticky="ew", padx=26, pady=(12, 10))
        strip.grid_columnconfigure(0, weight=3)
        strip.grid_columnconfigure(2, weight=2)

        # Left: Target Directory & Scan Actions
        left_ctrl = ctk.CTkFrame(strip, fg_color=COLOR_PANEL, corner_radius=0)
        left_ctrl.grid(row=0, column=0, sticky="ew", padx=(16, 14), pady=12)
        left_ctrl.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            left_ctrl,
            text="01  —  TARGET DIRECTORY",
            font=FONT_SECTION_HEADING,
            text_color=COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))

        self.folder_var = tk.StringVar(value="")
        self.folder_entry = ctk.CTkEntry(
            left_ctrl,
            textvariable=self.folder_var,
            placeholder_text="Select or paste directory path to audit...",
            font=FONT_PATH,
            fg_color=COLOR_SURFACE,
            text_color=COLOR_TEXT,
            placeholder_text_color=COLOR_TEXT_MUTED,
            border_color=COLOR_RULE_STRONG,
            border_width=1,
            corner_radius=0,
            height=38,
        )
        self.folder_entry.grid(row=1, column=0, sticky="ew", padx=(0, 8))

        self.browse_btn = ctk.CTkButton(
            left_ctrl,
            text="Browse...",
            width=108,
            height=38,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_SURFACE,
            hover_color=COLOR_SURFACE_HOVER,
            text_color=COLOR_TEXT,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            command=self._on_browse,
        )
        self.browse_btn.grid(row=1, column=1, padx=(0, 8))

        self.scan_btn = ctk.CTkButton(
            left_ctrl,
            text="Run Audit →",
            width=126,
            height=38,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_RED,
            hover_color=COLOR_RED_HOVER,
            text_color=COLOR_TEXT,
            command=self._on_start_scan,
        )
        self.scan_btn.grid(row=1, column=2, padx=(0, 8))

        self.cancel_btn = ctk.CTkButton(
            left_ctrl,
            text="Abort",
            width=82,
            height=38,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_PANEL,
            hover_color=COLOR_RED_TINT,
            text_color=COLOR_RED,
            border_width=1,
            border_color=COLOR_RED,
            command=self._on_cancel_scan,
        )
        self.cancel_btn.grid(row=1, column=3)

        # Vertical Hairline
        ctk.CTkFrame(strip, width=1, fg_color=COLOR_RULE, corner_radius=0).grid(
            row=0, column=1, sticky="ns", pady=10
        )

        # Right: Telemetry & Calibrated Progress
        right_ctrl = ctk.CTkFrame(strip, fg_color=COLOR_PANEL, corner_radius=0)
        right_ctrl.grid(row=0, column=2, sticky="ew", padx=(14, 16), pady=12)
        right_ctrl.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            right_ctrl,
            text="02  —  SCAN TELEMETRY",
            font=FONT_SECTION_HEADING,
            text_color=COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.progress_canvas = SwissProgressBar(right_ctrl, height=32, scale=self._ui_scale)
        self.progress_canvas.grid(row=1, column=0, sticky="ew", pady=(0, 6))

        self.status_var = tk.StringVar(value="Select a directory to begin content verification.")
        self.status_lbl = ctk.CTkLabel(
            right_ctrl,
            textvariable=self.status_var,
            font=FONT_STATUS,
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=420,
        )
        self.status_lbl.grid(row=2, column=0, sticky="ew")
        right_ctrl.bind(
            "<Configure>",
            lambda e: self.status_lbl.configure(wraplength=max(240, e.width - 16)),
        )

    def _build_completion_summary(self) -> None:
        """Prominent Scan Completion Summary section revealed after scan completion."""
        self.summary_panel = ctk.CTkFrame(
            self,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            corner_radius=0,
        )
        self.summary_panel.grid_columnconfigure(0, weight=1)

        # Top vivid red accent rule
        ctk.CTkFrame(self.summary_panel, height=3, fg_color=COLOR_RED, corner_radius=0).grid(
            row=0, column=0, sticky="ew"
        )

        # Summary Header + Storage Ratio Bar
        head = ctk.CTkFrame(self.summary_panel, fg_color=COLOR_PANEL, corner_radius=0)
        head.grid(row=1, column=0, sticky="ew", padx=18, pady=(12, 10))
        head.grid_columnconfigure(0, weight=1)

        title_wrap = ctk.CTkFrame(head, fg_color=COLOR_PANEL, corner_radius=0)
        title_wrap.grid(row=0, column=0, sticky="w")

        title_line = ctk.CTkFrame(title_wrap, fg_color=COLOR_PANEL, corner_radius=0)
        title_line.pack(anchor="w")

        self.summary_heading_var = tk.StringVar(value="SCAN COMPLETED SUCCESSFULLY")
        ctk.CTkLabel(
            title_line,
            text="■",
            font=FONT_STAT_LABEL,
            text_color=COLOR_RED,
        ).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(
            title_line,
            textvariable=self.summary_heading_var,
            font=FONT_SUMMARY_HEADING,
            text_color=COLOR_TEXT,
        ).pack(side="left")

        self.summary_sub_var = tk.StringVar(value="")
        ctk.CTkLabel(
            title_wrap,
            textvariable=self.summary_sub_var,
            font=FONT_HASH,
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).pack(anchor="w", pady=(3, 0))

        ratio_wrap = ctk.CTkFrame(head, fg_color=COLOR_PANEL, corner_radius=0, width=300)
        ratio_wrap.grid(row=0, column=1, sticky="e", padx=(16, 0))
        ratio_wrap.grid_columnconfigure(0, weight=1)

        self.ratio_bar = StorageRatioBar(ratio_wrap, height=10)
        self.ratio_bar.grid(row=0, column=0, sticky="ew", pady=(0, 5))

        self.ratio_caption_var = tk.StringVar(value="Unique vs. redundant byte ratio")
        ctk.CTkLabel(
            ratio_wrap,
            textvariable=self.ratio_caption_var,
            font=FONT_HASH,
            text_color=COLOR_TEXT_MUTED,
            anchor="e",
        ).grid(row=1, column=0, sticky="e")

        # 5-Column Hairline Metrics Grid
        grid_wrap = ctk.CTkFrame(self.summary_panel, fg_color=COLOR_RULE, corner_radius=0)
        grid_wrap.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 14))

        stat_defs = [
            ("FILES SCANNED", "total_files", COLOR_TEXT, FONT_METRIC_VALUE),
            ("DUPLICATE GROUPS", "dup_groups", COLOR_TEXT, FONT_METRIC_VALUE),
            ("DUPLICATE FILES", "dup_files", COLOR_TEXT, FONT_METRIC_VALUE),
            ("RECOVERABLE", "recoverable_storage", COLOR_RED, FONT_HERO_VALUE),
            ("SKIPPED FILES", "skipped_files", COLOR_TEXT_MUTED, FONT_METRIC_VALUE),
        ]

        for idx, (label, key, val_color, val_font) in enumerate(stat_defs):
            grid_wrap.grid_columnconfigure(idx, weight=1, uniform="sumcol")
            cell = ctk.CTkFrame(grid_wrap, fg_color=COLOR_SURFACE, corner_radius=0)
            pad_left = 1 if idx == 0 else 0
            cell.grid(row=0, column=idx, sticky="nsew", padx=(pad_left, 1), pady=1)

            ctk.CTkLabel(
                cell,
                text=label,
                font=FONT_STAT_LABEL,
                text_color=COLOR_TEXT_MUTED,
                anchor="w",
            ).pack(fill="x", padx=12, pady=(10, 2))

            lbl = ctk.CTkLabel(
                cell,
                textvariable=self._metric_vars[key],
                font=val_font,
                text_color=val_color,
                anchor="w",
            )
            lbl.pack(fill="x", padx=12, pady=(0, 10))
            if key == "recoverable_storage":
                self.hero_val_lbl = lbl

        self._summary_visible = False

    def _build_workspace_panes(self) -> None:
        """Vertical PanedWindow stacking Duplicate Group Overview above Detailed Ledger."""
        self.paned = tk.PanedWindow(
            self,
            orient="vertical",
            bg=COLOR_BG,
            sashwidth=7,
            sashrelief="flat",
            bd=0,
            opaqueresize=True,
        )
        self.paned.grid(row=3, column=0, sticky="nsew", padx=26, pady=(2, 10))

        # --- TOP PANE: 03 — DUPLICATE GROUPS OVERVIEW ---
        groups_section = ctk.CTkFrame(
            self.paned,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color=COLOR_RULE,
            corner_radius=0,
        )
        groups_section.grid_columnconfigure(0, weight=1)
        groups_section.grid_rowconfigure(1, weight=1)

        groups_header = ctk.CTkFrame(groups_section, fg_color=COLOR_PANEL, corner_radius=0)
        groups_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 8))
        groups_header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            groups_header,
            text="03  —  DUPLICATE GROUPS",
            font=FONT_SECTION_HEADING,
            text_color=COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=(0, 14))

        self.groups_count_var = tk.StringVar(value="NO GROUPS DETECTED")
        ctk.CTkLabel(
            groups_header,
            textvariable=self.groups_count_var,
            font=FONT_STAT_LABEL,
            text_color=COLOR_RED,
            anchor="w",
        ).grid(row=0, column=1, sticky="w")

        self.expand_all_btn = ctk.CTkButton(
            groups_header,
            text="Expand All",
            width=108,
            height=32,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_SURFACE,
            hover_color=COLOR_SURFACE_HOVER,
            text_color=COLOR_TEXT,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            command=lambda: self._set_all_groups_expanded(True),
        )
        self.expand_all_btn.grid(row=0, column=2, padx=(0, 8))

        self.collapse_all_btn = ctk.CTkButton(
            groups_header,
            text="Collapse All",
            width=114,
            height=32,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_SURFACE,
            hover_color=COLOR_SURFACE_HOVER,
            text_color=COLOR_TEXT,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            command=lambda: self._set_all_groups_expanded(False),
        )
        self.collapse_all_btn.grid(row=0, column=3)

        self.groups_scroll = ctk.CTkScrollableFrame(
            groups_section,
            fg_color=COLOR_BG,
            scrollbar_button_color=COLOR_SURFACE_HOVER,
            scrollbar_button_hover_color=COLOR_RED,
            corner_radius=0,
        )
        self.groups_scroll.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 12))
        self.groups_scroll.grid_columnconfigure(0, weight=1)

        self.groups_empty_var = tk.StringVar(
            value="Run an audit to inspect grouped duplicate files and verified SHA-256 hashes."
        )
        self.groups_empty_lbl = ctk.CTkLabel(
            self.groups_scroll,
            textvariable=self.groups_empty_var,
            font=FONT_STATUS,
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
            justify="left",
        )
        self.groups_empty_lbl.grid(row=0, column=0, sticky="w", padx=12, pady=20)

        # --- BOTTOM PANE: 04 — DETAILED DUPLICATE LEDGER ---
        ledger_section = ctk.CTkFrame(
            self.paned,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color=COLOR_RULE,
            corner_radius=0,
        )
        ledger_section.grid_columnconfigure(0, weight=1)
        ledger_section.grid_rowconfigure(2, weight=1)

        ledger_header = ctk.CTkFrame(ledger_section, fg_color=COLOR_PANEL, corner_radius=0)
        ledger_header.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 8))
        ledger_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            ledger_header,
            text="04  —  DETAILED DUPLICATE LEDGER",
            font=FONT_SECTION_HEADING,
            text_color=COLOR_TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.ledger_count_var = tk.StringVar(value="0 GROUPS  ·  0 ENTRIES")
        ctk.CTkLabel(
            ledger_header,
            textvariable=self.ledger_count_var,
            font=FONT_STAT_LABEL,
            text_color=COLOR_RED,
            anchor="e",
        ).grid(row=0, column=1, sticky="e")

        # Filter & Export Toolbar
        toolbar = ctk.CTkFrame(
            ledger_section,
            fg_color=COLOR_SURFACE,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            corner_radius=0,
        )
        toolbar.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 10))
        toolbar.grid_columnconfigure(0, weight=1)

        self.search_var = tk.StringVar(value="")
        self.search_var.trace_add("write", lambda *_: self._refresh_table())
        self.search_entry = ctk.CTkEntry(
            toolbar,
            textvariable=self.search_var,
            placeholder_text="Search filename, path, or SHA-256 digest (Ctrl+F)...",
            font=FONT_BODY,
            fg_color=COLOR_BG,
            text_color=COLOR_TEXT,
            placeholder_text_color=COLOR_TEXT_MUTED,
            border_color=COLOR_RULE_STRONG,
            border_width=1,
            corner_radius=0,
            height=36,
        )
        self.search_entry.grid(row=0, column=0, padx=(10, 8), pady=8, sticky="ew")

        self.filter_var = tk.StringVar(value="All Sizes")
        self.filter_menu = ctk.CTkOptionMenu(
            toolbar,
            variable=self.filter_var,
            values=[
                "All Sizes",
                "Empty Files (0 B)",
                "Size >= 100 KB",
                "Size >= 1 MB",
                "Size >= 10 MB",
            ],
            width=170,
            height=36,
            corner_radius=0,
            font=FONT_BODY,
            dropdown_font=FONT_BODY,
            fg_color=COLOR_BG,
            button_color=COLOR_RULE_STRONG,
            button_hover_color=COLOR_RED,
            dropdown_fg_color=COLOR_PANEL,
            dropdown_hover_color=COLOR_SURFACE_HOVER,
            dropdown_text_color=COLOR_TEXT,
            text_color=COLOR_TEXT,
            command=lambda _: self._refresh_table(),
        )
        self.filter_menu.grid(row=0, column=1, padx=(0, 8), pady=8)

        self.open_loc_btn = ctk.CTkButton(
            toolbar,
            text="Reveal",
            width=92,
            height=36,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_BG,
            hover_color=COLOR_SURFACE_HOVER,
            text_color=COLOR_TEXT,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            command=self._on_open_selected_location,
        )
        self.open_loc_btn.grid(row=0, column=2, padx=(0, 8), pady=8)

        self.export_btn = ctk.CTkButton(
            toolbar,
            text="Export CSV →",
            width=132,
            height=36,
            corner_radius=0,
            font=FONT_BUTTON,
            fg_color=COLOR_RED,
            hover_color=COLOR_RED_HOVER,
            text_color=COLOR_TEXT,
            command=self._on_export_csv,
        )
        self.export_btn.grid(row=0, column=3, padx=(0, 10), pady=8)

        # Table Container + Contextual Empty/State Overlay
        self.table_container = ctk.CTkFrame(
            ledger_section,
            fg_color=COLOR_BG,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            corner_radius=0,
        )
        self.table_container.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 12))
        self.table_container.grid_columnconfigure(0, weight=1)
        self.table_container.grid_rowconfigure(0, weight=1)

        columns = ("group", "filename", "size", "path", "hash")
        self.tree = ttk.Treeview(
            self.table_container,
            columns=columns,
            show="headings",
            selectmode="browse",
            style="DarkEditorial.Treeview",
        )

        self.tree.heading("group", text="GRP", anchor="center")
        self.tree.heading("filename", text="FILENAME", anchor="w")
        self.tree.heading("size", text="SIZE", anchor="e")
        self.tree.heading("path", text="LOCATION PATH", anchor="w")
        self.tree.heading("hash", text="SHA-256 DIGEST", anchor="w")

        self.tree.column("group", width=72, minwidth=62, stretch=False, anchor="center")
        self.tree.column("filename", width=230, minwidth=140, stretch=False, anchor="w")
        self.tree.column("size", width=115, minwidth=95, stretch=False, anchor="e")
        self.tree.column("path", width=520, minwidth=240, stretch=True, anchor="w")
        self.tree.column("hash", width=235, minwidth=165, stretch=False, anchor="w")

        y_scroll = ttk.Scrollbar(
            self.table_container,
            orient="vertical",
            command=self.tree.yview,
            style="DarkEditorial.Vertical.TScrollbar",
        )
        x_scroll = ttk.Scrollbar(
            self.table_container,
            orient="horizontal",
            command=self.tree.xview,
            style="DarkEditorial.Horizontal.TScrollbar",
        )
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew", padx=(1, 0), pady=(1, 0))
        y_scroll.grid(row=0, column=1, sticky="ns", pady=(1, 0), padx=(0, 1))
        x_scroll.grid(row=1, column=0, sticky="ew", padx=(1, 0), pady=(0, 1))

        self.tree.tag_configure("even", background=COLOR_PANEL, foreground=COLOR_TEXT)
        self.tree.tag_configure("odd", background=COLOR_ROW_ALT, foreground=COLOR_TEXT)
        self.tree.bind("<Double-1>", lambda _e: self._on_open_selected_location())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_action_states())

        # Empty / Scanning / Error Overlay
        self.empty_overlay = ctk.CTkFrame(
            self.table_container,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color=COLOR_RULE_STRONG,
            corner_radius=0,
        )
        self.empty_overlay.grid_columnconfigure(0, weight=1)

        ctk.CTkFrame(self.empty_overlay, height=3, fg_color=COLOR_RED, corner_radius=0).grid(
            row=0, column=0, sticky="ew"
        )

        self.overlay_kicker_var = tk.StringVar(value="INDEX STANDBY")
        ctk.CTkLabel(
            self.empty_overlay,
            textvariable=self.overlay_kicker_var,
            font=FONT_STAT_LABEL,
            text_color=COLOR_RED,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=28, pady=(16, 4))

        self.overlay_title_var = tk.StringVar(value="NO AUDIT EXECUTED YET")
        ctk.CTkLabel(
            self.empty_overlay,
            textvariable=self.overlay_title_var,
            font=FONT_EMPTY_TITLE,
            text_color=COLOR_TEXT,
            anchor="w",
        ).grid(row=2, column=0, sticky="w", padx=28, pady=(0, 6))

        self.overlay_body_var = tk.StringVar(
            value=(
                "Choose a directory above and press Run Audit.\n"
                "Files are filtered by exact byte size first, then verified using chunked SHA-256 hashing."
            )
        )
        ctk.CTkLabel(
            self.empty_overlay,
            textvariable=self.overlay_body_var,
            font=FONT_STATUS,
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
            justify="left",
            wraplength=680,
        ).grid(row=3, column=0, sticky="w", padx=28, pady=(0, 18))

        self.paned.add(groups_section, minsize=185, stretch="always")
        self.paned.add(ledger_section, minsize=220, stretch="always")

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color=COLOR_BG, corner_radius=0)
        footer.grid(row=4, column=0, sticky="ew", padx=26, pady=(0, 14))
        footer.grid_columnconfigure(0, weight=1)

        ctk.CTkFrame(footer, height=1, fg_color=COLOR_RULE_STRONG, corner_radius=0).grid(
            row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8)
        )

        ctk.CTkLabel(
            footer,
            text="SAFETY GUARANTEE: READ-ONLY INSPECTION — NO FILES ARE EVER DELETED, MOVED, OR MODIFIED.",
            font=FONT_HASH,
            text_color=COLOR_TEXT_MUTED,
            anchor="w",
        ).grid(row=1, column=0, sticky="w")

        self.skipped_var = tk.StringVar(value="UNREADABLE / SKIPPED: 0")
        ctk.CTkLabel(
            footer,
            textvariable=self.skipped_var,
            font=FONT_HASH,
            text_color=COLOR_TEXT,
            anchor="e",
        ).grid(row=1, column=1, sticky="e")

    def _configure_treeview_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")

        # Match CustomTkinter widget scaling so Treeview matches UI text legibility
        row_px = -max(13, int(round(14 * self._ui_scale)))
        head_px = -max(12, int(round(13 * self._ui_scale)))
        row_h = max(32, int(round(34 * self._ui_scale)))

        style.configure(
            "DarkEditorial.Treeview",
            background=COLOR_PANEL,
            foreground=COLOR_TEXT,
            fieldbackground=COLOR_PANEL,
            borderwidth=0,
            rowheight=row_h,
            font=(UI_FONT, row_px),
        )
        style.map(
            "DarkEditorial.Treeview",
            background=[("selected", COLOR_RED_TINT)],
            foreground=[("selected", COLOR_TEXT)],
        )
        style.configure(
            "DarkEditorial.Treeview.Heading",
            background=COLOR_SURFACE,
            foreground=COLOR_TEXT,
            relief="flat",
            borderwidth=1,
            padding=(8, 6),
            font=(MONO_FONT, head_px, "bold"),
        )
        style.map(
            "DarkEditorial.Treeview.Heading",
            background=[("active", COLOR_SURFACE_HOVER)],
        )

        for orient in ("Vertical", "Horizontal"):
            style.configure(
                f"DarkEditorial.{orient}.TScrollbar",
                background=COLOR_SURFACE,
                troughcolor=COLOR_BG,
                bordercolor=COLOR_RULE,
                arrowcolor=COLOR_TEXT,
                relief="flat",
            )

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-f>", lambda _e: self.search_entry.focus_set())
        self.folder_entry.bind("<Return>", lambda _e: self._on_start_scan())
        self.search_entry.bind("<Escape>", lambda _e: self.search_var.set(""))

    # ------------------------------------------------------------------
    # Actions & Event Handlers
    # ------------------------------------------------------------------
    def _on_browse(self) -> None:
        initial = self.folder_var.get().strip() or str(Path.home())
        selected = filedialog.askdirectory(
            parent=self,
            title="Select Folder to Analyze",
            initialdir=initial if Path(initial).exists() else str(Path.home()),
        )
        if selected:
            self.folder_var.set(selected)
            self.status_var.set(f"Target queued: {selected}")

    def _on_start_scan(self) -> None:
        if self._is_scanning:
            return

        folder_str = self.folder_var.get().strip()
        try:
            validated_path = validate_directory(folder_str)
        except (ValueError, FileNotFoundError, NotADirectoryError, PermissionError) as exc:
            self._last_error = str(exc)
            self._hide_completion_summary()
            self._update_empty_overlay()
            messagebox.showerror("Invalid Folder", str(exc), parent=self)
            return

        self._last_error = None
        self.folder_var.set(str(validated_path))
        self._reset_results()
        self._hide_completion_summary()

        self._is_scanning = True
        self._cancel_event = threading.Event()
        self._update_action_states()
        self._set_state_badge("SCANNING", COLOR_TEXT, COLOR_RED_TINT, pulse=True)

        self.progress_canvas.start_indeterminate()
        self.status_var.set("Walking directory tree and collecting file metadata...")
        self.groups_empty_var.set("Scanning directory and verifying SHA-256 digests...")
        self._update_empty_overlay()

        self._worker_thread = threading.Thread(
            target=self._run_scan_worker,
            args=(validated_path, self._cancel_event),
            daemon=True,
        )
        self._worker_thread.start()

    def _on_cancel_scan(self) -> None:
        if self._is_scanning and self._cancel_event is not None:
            self._cancel_event.set()
            self.status_var.set("Aborting scan safely...")
            self.cancel_btn.configure(state="disabled")

    def _on_export_csv(self) -> None:
        if not self._duplicate_groups:
            messagebox.showinfo(
                "No Duplicates",
                "There are no duplicate groups to export.",
                parent=self,
            )
            return

        output_path = filedialog.asksaveasfilename(
            parent=self,
            title="Export Duplicate Report",
            defaultextension=".csv",
            initialfile="duplicate_files_report.csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
        )
        if not output_path:
            return

        try:
            saved_path = export_duplicates_to_csv(output_path, self._duplicate_groups)
            messagebox.showinfo(
                "Export Successful",
                f"Duplicate report saved successfully to:\n{saved_path}",
                parent=self,
            )
            self.status_var.set(f"CSV report exported: {saved_path.name}")
        except (ValueError, OSError) as exc:
            logger.exception("Failed to export CSV report")
            messagebox.showerror(
                "Export Failed",
                f"Could not write CSV report:\n{exc}",
                parent=self,
            )

    def _on_open_selected_location(self) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        values = self.tree.item(selection[0], "values")
        if len(values) < 4:
            return
        file_path = Path(values[3])
        if not file_path.exists():
            messagebox.showwarning(
                "File Not Found",
                f"The file no longer exists at:\n{file_path}",
                parent=self,
            )
            return

        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", str(file_path)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(file_path)])
            else:
                subprocess.Popen(["xdg-open", str(file_path.parent)])
        except OSError as exc:
            logger.warning("Could not open folder for '%s': %s", file_path, exc)

    def _on_close(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
        self._stop_badge_pulse()
        self.progress_canvas.set_idle()
        self.ratio_bar.stop()
        self.destroy()

    # ------------------------------------------------------------------
    # Background Worker & Thread-Safe Queue Polling
    # ------------------------------------------------------------------
    def _run_scan_worker(self, target_dir: Path, cancel_event: threading.Event) -> None:
        try:
            def on_scan_progress(count: int, current_path: str) -> None:
                self._msg_queue.put(("scan_progress", (count, current_path)))

            scan_result = scan_directory(
                target_dir,
                cancel_event=cancel_event,
                progress_callback=on_scan_progress,
            )

            if scan_result.cancelled:
                self._msg_queue.put(("cancelled", scan_result))
                return

            self._msg_queue.put(("hash_start", len(scan_result.files)))

            def on_hash_progress(done: int, total: int, current_path: str) -> None:
                self._msg_queue.put(("hash_progress", (done, total, current_path)))

            groups, hash_skipped, hash_cancelled = find_duplicates(
                scan_result.files,
                cancel_event=cancel_event,
                progress_callback=on_hash_progress,
            )

            if hash_cancelled:
                self._msg_queue.put(("cancelled", scan_result))
                return

            summary = analyze_storage(scan_result.files, groups)
            total_skipped = len(scan_result.skipped_files) + len(hash_skipped)

            self._msg_queue.put(
                ("completed", (scan_result, groups, summary, total_skipped))
            )
        except Exception as exc:
            logger.exception("Unexpected error during background scan")
            self._msg_queue.put(("error", str(exc)))

    def _poll_queue(self) -> None:
        try:
            while True:
                msg_type, payload = self._msg_queue.get_nowait()
                self._handle_worker_message(msg_type, payload)
        except queue.Empty:
            pass
        finally:
            self.after(80, self._poll_queue)

    def _handle_worker_message(self, msg_type: str, payload: Any) -> None:
        if msg_type == "scan_progress":
            count, current_path = payload
            short_name = Path(current_path).name
            self.status_var.set(f"Discovered {count:,} files — {short_name}")

        elif msg_type == "hash_start":
            total_files = payload
            self.progress_canvas.set_progress(0.0)
            self.status_var.set(
                f"Indexed {total_files:,} files. Computing SHA-256 signatures..."
            )

        elif msg_type == "hash_progress":
            done, total, current_path = payload
            fraction = done / total if total > 0 else 1.0
            self.progress_canvas.set_progress(fraction)
            short_name = Path(current_path).name
            self.status_var.set(
                f"Verifying candidate {done:,} of {total:,}: {short_name}"
            )

        elif msg_type == "completed":
            scan_result, groups, summary, total_skipped = payload
            self._finish_scan_ui()
            self._scan_result = scan_result
            self._duplicate_groups = groups
            self._storage_summary = summary
            self._skipped_count = total_skipped
            self._last_error = None

            self._apply_summary(scan_result, summary, total_skipped)
            self._show_completion_summary()
            self._refresh_group_cards()
            self._refresh_table()
            self.progress_canvas.set_done()
            self._set_state_badge("COMPLETE", COLOR_BG, COLOR_TEXT, pulse=False)
            self._flash_hero_metric()

            if groups:
                self.status_var.set(
                    f"Audit finished — {summary.duplicate_groups_count:,} duplicate groups "
                    f"({format_bytes(summary.recoverable_storage_bytes)} recoverable)."
                )
            else:
                self.status_var.set(
                    f"Audit finished — {summary.total_files:,} files checked, zero duplicates."
                )

        elif msg_type == "cancelled":
            self._finish_scan_ui()
            self._hide_completion_summary()
            self.progress_canvas.set_cancelled()
            self._set_state_badge("ABORTED", COLOR_RED, COLOR_RED_TINT, pulse=False)
            self.status_var.set("Audit aborted safely by user.")
            self.groups_empty_var.set("Audit was aborted before completion.")
            self._update_empty_overlay()

        elif msg_type == "error":
            self._finish_scan_ui()
            self._hide_completion_summary()
            self._last_error = str(payload)
            self.progress_canvas.set_error()
            self._set_state_badge("ERROR", COLOR_TEXT, COLOR_RED, pulse=False)
            self.status_var.set("Audit failed due to a system error.")
            self.groups_empty_var.set(f"Scan error: {self._last_error}")
            self._update_empty_overlay()
            messagebox.showerror("Scan Error", f"An error occurred:\n{payload}", parent=self)

    def _finish_scan_ui(self) -> None:
        self._is_scanning = False
        self._stop_badge_pulse()
        self._update_action_states()

    # ------------------------------------------------------------------
    # Summary Visibility & Visual Transitions
    # ------------------------------------------------------------------
    def _show_completion_summary(self) -> None:
        if not self._summary_visible:
            self.summary_panel.grid(row=2, column=0, sticky="ew", padx=26, pady=(0, 10))
            self._summary_visible = True

    def _hide_completion_summary(self) -> None:
        if self._summary_visible:
            self.summary_panel.grid_forget()
            self._summary_visible = False

    def _set_state_badge(
        self,
        label: str,
        fg_color: str,
        bg_color: str,
        pulse: bool = False,
    ) -> None:
        self._stop_badge_pulse()
        self.state_badge.configure(text=f"● {label}", text_color=fg_color, fg_color=bg_color)
        if pulse:
            self._pulse_badge(label)

    def _pulse_badge(self, label: str) -> None:
        if not self._is_scanning:
            return
        self._pulse_phase = not self._pulse_phase
        marker = "◉" if self._pulse_phase else "●"
        self.state_badge.configure(text=f"{marker} {label}")
        self._badge_anim_id = self.after(420, lambda: self._pulse_badge(label))

    def _stop_badge_pulse(self) -> None:
        if self._badge_anim_id is not None:
            try:
                self.after_cancel(self._badge_anim_id)
            except tk.TclError:
                pass
            self._badge_anim_id = None

    def _flash_hero_metric(self) -> None:
        self.hero_val_lbl.configure(text_color=COLOR_TEXT)
        self.after(
            180,
            lambda: self.winfo_exists() and self.hero_val_lbl.configure(text_color=COLOR_RED),
        )

    # ------------------------------------------------------------------
    # Data Binding, Group Overview Cards & Filtering
    # ------------------------------------------------------------------
    def _reset_results(self) -> None:
        self._scan_result = None
        self._duplicate_groups = []
        self._storage_summary = None
        self._skipped_count = 0

        self._metric_vars["total_files"].set("0")
        self._metric_vars["total_storage"].set("0 B")
        self._metric_vars["dup_groups"].set("0")
        self._metric_vars["dup_files"].set("0")
        self._metric_vars["redundant_storage"].set("0 B")
        self._metric_vars["recoverable_storage"].set("0 B")
        self._metric_vars["skipped_files"].set("0")
        self.summary_sub_var.set("")
        self.ratio_bar.set_ratio(0, 0, animate=False)
        self.ratio_caption_var.set("Unique vs. redundant byte ratio")
        self.groups_count_var.set("NO GROUPS DETECTED")
        self.ledger_count_var.set("0 GROUPS  ·  0 ENTRIES")
        self.skipped_var.set("UNREADABLE / SKIPPED: 0")

        self._clear_group_cards()
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)
        self._update_empty_overlay()

    def _apply_summary(
        self,
        scan_result: ScanResult,
        summary: StorageSummary,
        skipped_count: int,
    ) -> None:
        self.summary_heading_var.set("SCAN COMPLETED SUCCESSFULLY")
        self.summary_sub_var.set(
            f"TARGET: {scan_result.root_path.name}  ·  "
            f"TOTAL STORAGE: {format_bytes(summary.total_storage_bytes)}"
        )

        self._metric_vars["total_files"].set(f"{summary.total_files:,}")
        self._metric_vars["total_storage"].set(format_bytes(summary.total_storage_bytes))
        self._metric_vars["dup_groups"].set(f"{summary.duplicate_groups_count:,}")
        self._metric_vars["dup_files"].set(f"{summary.total_duplicate_files:,}")
        self._metric_vars["redundant_storage"].set(format_bytes(summary.redundant_storage_bytes))
        self._metric_vars["recoverable_storage"].set(
            format_bytes(summary.recoverable_storage_bytes)
        )
        self._metric_vars["skipped_files"].set(f"{skipped_count:,}")

        self.ratio_bar.set_ratio(
            summary.redundant_storage_bytes,
            summary.total_storage_bytes,
            animate=True,
        )
        pct = (
            (summary.redundant_storage_bytes / summary.total_storage_bytes) * 100.0
            if summary.total_storage_bytes > 0
            else 0.0
        )
        self.ratio_caption_var.set(
            f"{pct:.1f}% redundant  ·  {format_bytes(summary.unique_storage_bytes)} unique"
        )
        self.skipped_var.set(f"UNREADABLE / SKIPPED: {skipped_count:,}")

    def _clear_group_cards(self) -> None:
        for card in self._group_cards:
            card.destroy()
        self._group_cards.clear()

    def _refresh_group_cards(self) -> None:
        self._clear_group_cards()

        if not self._duplicate_groups:
            self.groups_count_var.set("0 DUPLICATE GROUPS")
            self.groups_empty_var.set(
                "Zero duplicate groups found — every scanned file has unique content."
            )
            self.groups_empty_lbl.grid(row=0, column=0, sticky="w", padx=12, pady=20)
            return

        self.groups_empty_lbl.grid_forget()
        total_groups = len(self._duplicate_groups)
        total_files = sum(len(g.files) for g in self._duplicate_groups)

        if total_groups > self.MAX_GROUP_CARDS:
            self.groups_count_var.set(
                f"{total_groups:,} GROUPS ({total_files:,} FILES) — TOP {self.MAX_GROUP_CARDS} SHOWN"
            )
        else:
            self.groups_count_var.set(
                f"{total_groups:,} GROUPS  ·  {total_files:,} IDENTICAL FILES"
            )

        root_path = self._scan_result.root_path if self._scan_result is not None else None
        default_expanded = total_groups <= 6

        for row_idx, group in enumerate(self._duplicate_groups[: self.MAX_GROUP_CARDS]):
            card = DuplicateGroupCard(
                self.groups_scroll,
                group=group,
                root_path=root_path,
                expanded=default_expanded or row_idx < 2,
            )
            card.grid(row=row_idx, column=0, sticky="ew", padx=4, pady=(0, 10))
            self._group_cards.append(card)

    def _set_all_groups_expanded(self, expanded: bool) -> None:
        for card in self._group_cards:
            card.set_expanded(expanded)

    def _refresh_table(self) -> None:
        for row_id in self.tree.get_children():
            self.tree.delete(row_id)

        if not self._duplicate_groups:
            self.ledger_count_var.set("0 GROUPS  ·  0 ENTRIES")
            self._update_action_states()
            self._update_empty_overlay()
            return

        query = self.search_var.get().strip().lower()
        size_filter = self.filter_var.get()

        shown_groups = 0
        shown_entries = 0

        for group in self._duplicate_groups:
            if not self._matches_size_filter(group.file_size, size_filter):
                continue

            matching_files = [
                f
                for f in group.files
                if not query
                or query in f.name.lower()
                or query in str(f.path).lower()
                or query in group.file_hash.lower()
            ]
            if not matching_files:
                continue

            shown_groups += 1
            tag = "even" if group.group_id % 2 == 0 else "odd"
            readable_size = format_bytes(group.file_size)

            for item in matching_files:
                shown_entries += 1
                self.tree.insert(
                    "",
                    "end",
                    values=(
                        f"{group.group_id:02d}",
                        item.name,
                        readable_size,
                        str(item.path),
                        group.file_hash,
                    ),
                    tags=(tag,),
                )

        self.ledger_count_var.set(f"{shown_groups} GROUPS  ·  {shown_entries} ENTRIES")
        self._update_action_states()
        self._update_empty_overlay()

    def _update_empty_overlay(self) -> None:
        has_rows = bool(self.tree.get_children())
        if has_rows:
            self.empty_overlay.place_forget()
            return

        if self._is_scanning:
            self.overlay_kicker_var.set("AUDIT IN PROGRESS")
            self.overlay_title_var.set("ANALYZING FILE SIGNATURES")
            self.overlay_body_var.set(
                "Scanning directory hierarchy and comparing size-matched SHA-256 digests.\n"
                "You may abort safely at any time without affecting files on disk."
            )
        elif self._last_error:
            self.overlay_kicker_var.set("AUDIT HALTED")
            self.overlay_title_var.set("UNABLE TO COMPLETE SCAN")
            self.overlay_body_var.set(self._last_error)
        elif self._scan_result is not None and not self._duplicate_groups:
            self.overlay_kicker_var.set("VERIFICATION COMPLETE")
            self.overlay_title_var.set("ZERO DUPLICATES DETECTED")
            self.overlay_body_var.set(
                f"Inspected {self._scan_result.total_files:,} files "
                f"({format_bytes(self._scan_result.total_size)}). "
                "Every file in the target directory has unique content."
            )
        elif self._duplicate_groups:
            self.overlay_kicker_var.set("FILTER APPLIED")
            self.overlay_title_var.set("NO MATCHING ENTRIES")
            self.overlay_body_var.set(
                "No duplicate rows match your current search query or size threshold.\n"
                "Clear the search field (Esc) or reset the size filter to inspect all groups."
            )
        else:
            self.overlay_kicker_var.set("INDEX STANDBY")
            self.overlay_title_var.set("NO AUDIT EXECUTED YET")
            self.overlay_body_var.set(
                "Choose a directory above and press Run Audit.\n"
                "Files are filtered by exact byte size first, then verified using chunked SHA-256 hashing."
            )

        self.empty_overlay.place(relx=0.5, rely=0.56, anchor="center", relwidth=0.84)
        self.empty_overlay.lift()

    @staticmethod
    def _matches_size_filter(file_size: int, filter_label: str) -> bool:
        if filter_label == "Empty Files (0 B)":
            return file_size == 0
        if filter_label == "Size >= 100 KB":
            return file_size >= 100 * 1024
        if filter_label == "Size >= 1 MB":
            return file_size >= 1024 * 1024
        if filter_label == "Size >= 10 MB":
            return file_size >= 10 * 1024 * 1024
        return True

    def _update_action_states(self) -> None:
        has_groups = bool(self._duplicate_groups)
        if self._is_scanning:
            self.browse_btn.configure(state="disabled")
            self.scan_btn.configure(state="disabled", fg_color=COLOR_SURFACE, text_color=COLOR_TEXT_MUTED)
            self.folder_entry.configure(state="disabled")
            self.cancel_btn.configure(
                state="normal",
                border_color=COLOR_RED,
                text_color=COLOR_RED,
            )
            self.export_btn.configure(state="disabled", fg_color=COLOR_SURFACE, text_color=COLOR_TEXT_MUTED)
            self.open_loc_btn.configure(
                state="disabled",
                border_color=COLOR_RULE,
                text_color=COLOR_TEXT_MUTED,
            )
            self.expand_all_btn.configure(state="disabled")
            self.collapse_all_btn.configure(state="disabled")
        else:
            self.browse_btn.configure(state="normal")
            self.scan_btn.configure(state="normal", fg_color=COLOR_RED, text_color=COLOR_TEXT)
            self.folder_entry.configure(state="normal")
            self.cancel_btn.configure(
                state="disabled",
                border_color=COLOR_RULE,
                text_color=COLOR_TEXT_MUTED,
            )
            if has_groups:
                self.export_btn.configure(
                    state="normal",
                    fg_color=COLOR_RED,
                    text_color=COLOR_TEXT,
                )
                self.expand_all_btn.configure(state="normal")
                self.collapse_all_btn.configure(state="normal")
            else:
                self.export_btn.configure(
                    state="disabled",
                    fg_color=COLOR_SURFACE,
                    text_color=COLOR_TEXT_MUTED,
                )
                self.expand_all_btn.configure(state="disabled")
                self.collapse_all_btn.configure(state="disabled")

            has_selection = bool(self.tree.selection())
            if has_selection:
                self.open_loc_btn.configure(
                    state="normal",
                    border_color=COLOR_TEXT,
                    text_color=COLOR_TEXT,
                )
            else:
                self.open_loc_btn.configure(
                    state="disabled",
                    border_color=COLOR_RULE,
                    text_color=COLOR_TEXT_MUTED,
                )
