"""CSV report generation for duplicate file findings."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Sequence

from duplicate_detector import DuplicateGroup
from logger_config import get_logger
from storage_analyzer import format_bytes

logger = get_logger("report_generator")

CSV_HEADERS = [
    "Group Number",
    "Filename",
    "Full Path",
    "File Size (Bytes)",
    "File Size (Readable)",
    "SHA-256 Hash",
]


def export_duplicates_to_csv(
    output_path: str | Path,
    duplicate_groups: Sequence[DuplicateGroup],
) -> Path:
    """Export duplicate file groups to a structured CSV report.

    Args:
        output_path: Destination file path for the CSV report.
        duplicate_groups: Sequence of ``DuplicateGroup`` items to export.

    Returns:
        Resolved ``Path`` to the written CSV file.

    Raises:
        ValueError: If ``output_path`` is empty.
        OSError: If writing the file fails.
    """
    if output_path is None or str(output_path).strip() == "":
        raise ValueError("Output CSV path cannot be empty.")

    target = Path(output_path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    with open(target, mode="w", encoding="utf-8", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(CSV_HEADERS)

        for group in duplicate_groups:
            readable_size = format_bytes(group.file_size)
            for item in group.files:
                writer.writerow(
                    [
                        group.group_id,
                        item.name,
                        str(item.path),
                        item.size,
                        readable_size,
                        group.file_hash,
                    ]
                )

    logger.info(
        "Exported %d duplicate groups to CSV: %s",
        len(duplicate_groups),
        target,
    )
    return target
