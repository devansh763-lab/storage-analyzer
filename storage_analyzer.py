"""Storage consumption and recoverable space calculations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from duplicate_detector import DuplicateGroup
from scanner import ScannedFile


@dataclass(frozen=True)
class StorageSummary:
    """Summary metrics for scanned storage and duplicate overhead."""

    total_files: int
    total_storage_bytes: int
    duplicate_groups_count: int
    total_duplicate_files: int
    redundant_copies_count: int
    redundant_storage_bytes: int
    recoverable_storage_bytes: int
    unique_storage_bytes: int


def analyze_storage(
    scanned_files: Sequence[ScannedFile],
    duplicate_groups: Sequence[DuplicateGroup],
) -> StorageSummary:
    """Compute overall storage consumption and duplicate-file overhead.

    For each duplicate group, one copy is retained as the primary copy and
    the remaining ``(count - 1)`` copies are counted as redundant / recoverable.

    Args:
        scanned_files: All files discovered during the scan.
        duplicate_groups: Detected groups of identical files.

    Returns:
        Populated ``StorageSummary`` dataclass.
    """
    total_files = len(scanned_files)
    total_storage_bytes = sum(f.size for f in scanned_files)

    duplicate_groups_count = len(duplicate_groups)
    total_duplicate_files = sum(len(group.files) for group in duplicate_groups)
    redundant_copies_count = sum(group.redundant_count for group in duplicate_groups)
    redundant_storage_bytes = sum(group.redundant_size for group in duplicate_groups)
    recoverable_storage_bytes = redundant_storage_bytes
    unique_storage_bytes = max(0, total_storage_bytes - redundant_storage_bytes)

    return StorageSummary(
        total_files=total_files,
        total_storage_bytes=total_storage_bytes,
        duplicate_groups_count=duplicate_groups_count,
        total_duplicate_files=total_duplicate_files,
        redundant_copies_count=redundant_copies_count,
        redundant_storage_bytes=redundant_storage_bytes,
        recoverable_storage_bytes=recoverable_storage_bytes,
        unique_storage_bytes=unique_storage_bytes,
    )


def format_bytes(num_bytes: int) -> str:
    """Format a byte count into a human-readable string (KB, MB, GB, TB)."""
    if num_bytes < 0:
        raise ValueError("Byte count cannot be negative.")
    if num_bytes < 1024:
        return f"{num_bytes} B"

    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    value = float(num_bytes)
    unit_index = 0
    while value >= 1024.0 and unit_index < len(units) - 1:
        value /= 1024.0
        unit_index += 1

    return f"{value:.2f} {units[unit_index]}"
