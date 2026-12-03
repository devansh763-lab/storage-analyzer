"""Unit tests for storage analysis calculations and CSV report generation."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from duplicate_detector import find_duplicates
from report_generator import CSV_HEADERS, export_duplicates_to_csv
from scanner import scan_directory
from storage_analyzer import analyze_storage, format_bytes


class TestStorageAnalyzerAndReport(unittest.TestCase):
    """Test cases for storage metrics, byte formatting, and CSV export."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_storage_calculations(self) -> None:
        # Group 1: 3 files x 1000 bytes => 2000 redundant bytes
        (self.root / "a1.bin").write_bytes(b"A" * 1000)
        (self.root / "a2.bin").write_bytes(b"A" * 1000)
        (self.root / "a3.bin").write_bytes(b"A" * 1000)

        # Group 2: 2 files x 500 bytes => 500 redundant bytes
        (self.root / "b1.bin").write_bytes(b"B" * 500)
        (self.root / "b2.bin").write_bytes(b"B" * 500)

        # Unique file: 300 bytes
        (self.root / "unique.bin").write_bytes(b"U" * 300)

        scan_res = scan_directory(self.root)
        groups, _, _ = find_duplicates(scan_res.files)
        summary = analyze_storage(scan_res.files, groups)

        self.assertEqual(summary.total_files, 6)
        self.assertEqual(summary.total_storage_bytes, 4300)
        self.assertEqual(summary.duplicate_groups_count, 2)
        self.assertEqual(summary.total_duplicate_files, 5)
        self.assertEqual(summary.redundant_copies_count, 3)
        self.assertEqual(summary.redundant_storage_bytes, 2500)
        self.assertEqual(summary.recoverable_storage_bytes, 2500)
        self.assertEqual(summary.unique_storage_bytes, 1800)

    def test_format_bytes(self) -> None:
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(1024), "1.00 KB")
        self.assertEqual(format_bytes(1024 * 1024), "1.00 MB")
        self.assertEqual(format_bytes(1024 * 1024 * 1024), "1.00 GB")
        with self.assertRaises(ValueError):
            format_bytes(-1)

    def test_csv_report_generation(self) -> None:
        (self.root / "doc1.txt").write_bytes(b"identical report content")
        (self.root / "doc2.txt").write_bytes(b"identical report content")

        scan_res = scan_directory(self.root)
        groups, _, _ = find_duplicates(scan_res.files)

        csv_path = self.root / "reports" / "duplicates.csv"
        written_path = export_duplicates_to_csv(csv_path, groups)

        self.assertTrue(written_path.exists())

        with open(written_path, mode="r", encoding="utf-8", newline="") as handle:
            rows = list(csv.reader(handle))

        self.assertEqual(rows[0], CSV_HEADERS)
        self.assertEqual(len(rows), 3)  # 1 header + 2 duplicate rows
        self.assertEqual(rows[1][0], "1")
        self.assertEqual(rows[1][3], str(len(b"identical report content")))
        self.assertEqual(rows[1][5], groups[0].file_hash)
        self.assertEqual({rows[1][1], rows[2][1]}, {"doc1.txt", "doc2.txt"})


if __name__ == "__main__":
    unittest.main()
