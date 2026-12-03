"""Unit tests for SHA-256 content-based duplicate detection."""

from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path

from duplicate_detector import compute_sha256, find_duplicates
from scanner import scan_directory


class TestDuplicateDetector(unittest.TestCase):
    """Test cases for content-based duplicate file grouping."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_identical_content_different_names(self) -> None:
        payload = b"Red Dead Redemption 2 inspired storage analyzer test payload"
        f1 = self.root / "original.txt"
        f2 = self.root / "renamed_copy.txt"
        f1.write_bytes(payload)
        f2.write_bytes(payload)

        scan_res = scan_directory(self.root)
        groups, skipped, cancelled = find_duplicates(scan_res.files)

        self.assertFalse(cancelled)
        self.assertEqual(skipped, [])
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0].files), 2)
        self.assertEqual(groups[0].file_size, len(payload))
        self.assertEqual({f.name for f in groups[0].files}, {"original.txt", "renamed_copy.txt"})

    def test_different_contents_same_size(self) -> None:
        (self.root / "a.txt").write_bytes(b"AAAA1111")
        (self.root / "b.txt").write_bytes(b"BBBB2222")

        scan_res = scan_directory(self.root)
        groups, _, _ = find_duplicates(scan_res.files)

        self.assertEqual(groups, [])

    def test_different_sizes_never_grouped(self) -> None:
        (self.root / "short.txt").write_bytes(b"abc")
        (self.root / "longer.txt").write_bytes(b"abcdef")

        scan_res = scan_directory(self.root)
        groups, _, _ = find_duplicates(scan_res.files)

        self.assertEqual(groups, [])

    def test_empty_files_grouped_as_duplicates(self) -> None:
        (self.root / "empty1.txt").write_bytes(b"")
        (self.root / "empty2.log").write_bytes(b"")
        (self.root / "nonempty.txt").write_bytes(b"x")

        scan_res = scan_directory(self.root)
        groups, _, _ = find_duplicates(scan_res.files)

        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].file_size, 0)
        self.assertEqual(len(groups[0].files), 2)

    def test_multiple_duplicate_groups_across_nested_folders(self) -> None:
        sub = self.root / "sub" / "deep"
        sub.mkdir(parents=True)

        # Group 1: 3 copies of 200 bytes
        content_a = b"A" * 200
        (self.root / "g1_a.bin").write_bytes(content_a)
        (sub / "g1_b.bin").write_bytes(content_a)
        (self.root / "sub" / "g1_c.bin").write_bytes(content_a)

        # Group 2: 2 copies of 50 bytes
        content_b = b"B" * 50
        (self.root / "g2_a.dat").write_bytes(content_b)
        (sub / "g2_b.dat").write_bytes(content_b)

        # Unique file
        (self.root / "unique.txt").write_bytes(b"unique content")

        scan_res = scan_directory(self.root)
        groups, _, _ = find_duplicates(scan_res.files)

        self.assertEqual(len(groups), 2)
        # Largest recoverable space first: Group 1 (400 B redundant) > Group 2 (50 B redundant)
        self.assertEqual(groups[0].group_id, 1)
        self.assertEqual(len(groups[0].files), 3)
        self.assertEqual(groups[0].redundant_size, 400)

        self.assertEqual(groups[1].group_id, 2)
        self.assertEqual(len(groups[1].files), 2)
        self.assertEqual(groups[1].redundant_size, 50)

    def test_chunked_hashing_large_file(self) -> None:
        # Use a small chunk size to verify multi-chunk reading produces exact SHA-256
        data = b"0123456789ABCDEF" * 512  # 8192 bytes
        f1 = self.root / "big1.bin"
        f2 = self.root / "big2.bin"
        f1.write_bytes(data)
        f2.write_bytes(data)

        digest_small_chunk = compute_sha256(f1, chunk_size=128)
        digest_large_chunk = compute_sha256(f2, chunk_size=4096)

        self.assertIsNotNone(digest_small_chunk)
        self.assertEqual(digest_small_chunk, digest_large_chunk)

        scan_res = scan_directory(self.root)
        groups, _, _ = find_duplicates(scan_res.files, chunk_size=256)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].file_hash, digest_small_chunk)

    def test_hashing_cancellation(self) -> None:
        (self.root / "c1.bin").write_bytes(b"same" * 100)
        (self.root / "c2.bin").write_bytes(b"same" * 100)

        scan_res = scan_directory(self.root)
        cancel_event = threading.Event()
        cancel_event.set()

        groups, _, cancelled = find_duplicates(scan_res.files, cancel_event=cancel_event)
        self.assertTrue(cancelled)
        self.assertEqual(groups, [])


if __name__ == "__main__":
    unittest.main()
