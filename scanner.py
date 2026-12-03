"""Recursive filesystem scanner with safe error handling and cancellation support."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from logger_config import get_logger

logger = get_logger("scanner")


@dataclass(frozen=True)
class ScannedFile:
    """Represents a single discovered file on disk."""

    name: str
    path: Path
    size: int


@dataclass
class ScanResult:
    """Aggregated outcome of a recursive directory scan."""

    root_path: Path
    files: List[ScannedFile] = field(default_factory=list)
    total_files: int = 0
    total_size: int = 0
    skipped_files: List[Tuple[str, str]] = field(default_factory=list)
    cancelled: bool = False


def validate_directory(folder_path: str | Path) -> Path:
    """Validate that a given path exists and is an accessible directory.

    Args:
        folder_path: Path string or Path object to validate.

    Returns:
        Resolved ``Path`` object pointing to the directory.

    Raises:
        ValueError: If the path is empty.
        FileNotFoundError: If the path does not exist.
        NotADirectoryError: If the path is not a directory.
        PermissionError: If the directory cannot be listed.
    """
    if folder_path is None or str(folder_path).strip() == "":
        raise ValueError("Please select a valid folder path.")

    resolved = Path(folder_path).expanduser().resolve()

    if not resolved.exists():
        raise FileNotFoundError(f"Folder does not exist: {resolved}")
    if not resolved.is_dir():
        raise NotADirectoryError(f"Selected path is not a folder: {resolved}")

    # Verify read/list permission early
    with os.scandir(resolved):
        pass

    return resolved


def scan_directory(
    folder_path: str | Path,
    cancel_event: Optional[threading.Event] = None,
    progress_callback: Optional[Callable[[int, str], None]] = None,
) -> ScanResult:
    """Recursively scan a directory for regular files without modifying anything.

    Uses ``os.scandir`` for efficiency and skips symbolic links to prevent cycles
    and double-counting. Permission errors and unreadable entries are logged and
    recorded in ``ScanResult.skipped_files`` without aborting the scan.

    Args:
        folder_path: Root directory to scan.
        cancel_event: Optional ``threading.Event`` to request cancellation.
        progress_callback: Optional callback receiving ``(file_count, current_path)``.

    Returns:
        A ``ScanResult`` containing discovered files and any skipped entries.
    """
    root = validate_directory(folder_path)
    logger.info("Starting recursive scan in: %s", root)

    result = ScanResult(root_path=root)
    stack: List[Path] = [root]

    while stack:
        if cancel_event is not None and cancel_event.is_set():
            result.cancelled = True
            logger.info("Scan cancelled by user at %d files.", result.total_files)
            break

        current_dir = stack.pop()

        try:
            with os.scandir(current_dir) as entries:
                for entry in entries:
                    if cancel_event is not None and cancel_event.is_set():
                        result.cancelled = True
                        break

                    try:
                        if entry.is_symlink():
                            continue

                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            stat_info = entry.stat(follow_symlinks=False)
                            file_path = Path(entry.path)
                            scanned = ScannedFile(
                                name=entry.name,
                                path=file_path,
                                size=stat_info.st_size,
                            )
                            result.files.append(scanned)
                            result.total_files += 1
                            result.total_size += stat_info.st_size

                            if progress_callback is not None and (
                                result.total_files == 1 or result.total_files % 25 == 0
                            ):
                                progress_callback(result.total_files, str(file_path))
                    except (PermissionError, OSError) as exc:
                        reason = str(exc)
                        result.skipped_files.append((entry.path, reason))
                        logger.warning("Skipped entry '%s': %s", entry.path, reason)
        except (PermissionError, OSError) as exc:
            reason = str(exc)
            result.skipped_files.append((str(current_dir), reason))
            logger.warning("Cannot access directory '%s': %s", current_dir, reason)

    logger.info(
        "Scan finished. Files: %d, Total bytes: %d, Skipped: %d, Cancelled: %s",
        result.total_files,
        result.total_size,
        len(result.skipped_files),
        result.cancelled,
    )
    return result
