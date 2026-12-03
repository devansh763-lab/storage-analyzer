"""Content-based duplicate file detection using size pre-filtering and SHA-256."""

from __future__ import annotations

import hashlib
import threading
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from logger_config import get_logger
from scanner import ScannedFile

logger = get_logger("duplicate_detector")

DEFAULT_CHUNK_SIZE = 64 * 1024  # 64 KB chunks for large files


@dataclass(frozen=True)
class DuplicateGroup:
    """A group of two or more files sharing identical SHA-256 content."""

    group_id: int
    file_hash: str
    file_size: int
    files: List[ScannedFile]

    @property
    def redundant_count(self) -> int:
        """Number of extra copies beyond the single retained copy."""
        return max(0, len(self.files) - 1)

    @property
    def redundant_size(self) -> int:
        """Bytes occupied by redundant copies in this group."""
        return self.redundant_count * self.file_size


def compute_sha256(
    file_path: Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    cancel_event: Optional[threading.Event] = None,
) -> Optional[str]:
    """Compute the SHA-256 hex digest of a file in fixed-size chunks.

    Args:
        file_path: Path to the file to hash.
        chunk_size: Read buffer size in bytes.
        cancel_event: Optional event to abort hashing early.

    Returns:
        Lowercase SHA-256 hex digest string, or ``None`` if cancelled.

    Raises:
        OSError: If the file cannot be opened or read.
    """
    hasher = hashlib.sha256()
    with open(file_path, "rb") as handle:
        while True:
            if cancel_event is not None and cancel_event.is_set():
                return None
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def find_duplicates(
    files: Sequence[ScannedFile],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    cancel_event: Optional[threading.Event] = None,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Tuple[List[DuplicateGroup], List[Tuple[str, str]], bool]:
    """Identify duplicate files by size grouping followed by SHA-256 hashing.

    Files with unique sizes are skipped immediately without disk reads.

    Args:
        files: Sequence of scanned files.
        chunk_size: Chunk size in bytes for SHA-256 computation.
        cancel_event: Optional ``threading.Event`` for cancellation.
        progress_callback: Optional callback receiving
            ``(hashed_so_far, total_candidates, current_file_path)``.

    Returns:
        Tuple of ``(duplicate_groups, skipped_files, cancelled)``.
    """
    size_buckets: Dict[int, List[ScannedFile]] = defaultdict(list)
    for item in files:
        size_buckets[item.size].append(item)

    candidates: List[ScannedFile] = []
    for bucket in size_buckets.values():
        if len(bucket) >= 2:
            candidates.extend(bucket)

    total_candidates = len(candidates)
    logger.info(
        "Duplicate detection: %d total files, %d size-matched candidates to hash.",
        len(files),
        total_candidates,
    )

    hash_buckets: Dict[Tuple[int, str], List[ScannedFile]] = defaultdict(list)
    skipped_files: List[Tuple[str, str]] = []
    cancelled = False

    for index, candidate in enumerate(candidates, start=1):
        if cancel_event is not None and cancel_event.is_set():
            cancelled = True
            logger.info("Hashing cancelled at candidate %d of %d.", index, total_candidates)
            break

        if progress_callback is not None and (
            index == 1 or index == total_candidates or index % 10 == 0
        ):
            progress_callback(index, total_candidates, str(candidate.path))

        try:
            digest = compute_sha256(
                candidate.path,
                chunk_size=chunk_size,
                cancel_event=cancel_event,
            )
            if digest is None:
                cancelled = True
                break
            hash_buckets[(candidate.size, digest)].append(candidate)
        except (PermissionError, OSError) as exc:
            reason = str(exc)
            skipped_files.append((str(candidate.path), reason))
            logger.warning("Failed to hash '%s': %s", candidate.path, reason)

    raw_groups: List[Tuple[str, int, List[ScannedFile]]] = []
    for (file_size, file_hash), matched_files in hash_buckets.items():
        if len(matched_files) >= 2:
            sorted_files = sorted(matched_files, key=lambda f: str(f.path).lower())
            raw_groups.append((file_hash, file_size, sorted_files))

    # Sort groups by recoverable space descending, then file size descending
    raw_groups.sort(
        key=lambda g: (
            -((len(g[2]) - 1) * g[1]),
            -g[1],
            str(g[2][0].path).lower(),
        )
    )

    duplicate_groups = [
        DuplicateGroup(
            group_id=idx,
            file_hash=file_hash,
            file_size=file_size,
            files=matched_files,
        )
        for idx, (file_hash, file_size, matched_files) in enumerate(raw_groups, start=1)
    ]

    logger.info(
        "Duplicate detection complete. Found %d duplicate groups.",
        len(duplicate_groups),
    )
    return duplicate_groups, skipped_files, cancelled
